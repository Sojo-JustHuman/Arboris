"""Yalnız çözücülü dil modeli (GPT tarzı), elle yazılmış. PyTorch yalnızca motordur.

Bileşenler, yaygın ve doğruluğu iyi bilinen seçimlerdir:

- **RMSNorm**, katman öncesi (pre-norm) yerleşimle.
- **RoPE** (döner konum kodlaması): konum, sorgu/anahtar vektörlerinin çiftler halinde
  döndürülmesiyle verilir; öğrenilen konum tablosu yoktur.
- **Nedensel öz-dikkat**: her konum yalnızca kendisine ve öncesine bakar. Hesap
  ``scaled_dot_product_attention`` ile yapılır (GPU'da hızlı çekirdek seçilir); maskenin
  doğruluğu testlerle ayrıca denetlenir.
- **SwiGLU** ileri katman.
- **Bağlı gömme**: girişteki parça tablosu çıkışta da kullanılır.

Ağırlıklar ``.dalm`` dosyasına (bizim biçimimiz) yazılabilir ve oradan okunabilir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.model.dosya
    Kullananlar: onegitim.anlama, onegitim.egit, onegitim.soz, onegitim.uret
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import torch
import torch.nn.functional as F
from torch import Tensor, nn

from dal.dil.model import dosya


@dataclass
class DilAyar:
    sozluk: int = 16_000
    d: int = 640
    katman: int = 10
    baslik: int = 10
    baglam: int = 512
    birakma: float = 0.0
    rope_taban: float = 10_000.0

    @property
    def ileri(self) -> int:
        """SwiGLU gizli genişliği: 8/3·d, 64'ün katına yuvarlanmış."""
        return int(math.ceil(8 * self.d / 3 / 64) * 64)

    def sozlukten(self) -> dict[str, Any]:
        return asdict(self)


HAZIR: dict[str, dict[str, int]] = {
    # ad: (d, katman, başlık) — 16k sözlükle yaklaşık parametre sayıları yorumda
    "minik": {"d": 128, "katman": 2, "baslik": 4},     # test ve deneme için (~2,5M)
    "kucuk": {"d": 384, "katman": 6, "baslik": 6},     # ~17M
    "orta": {"d": 640, "katman": 10, "baslik": 10},    # ~60M
    "buyuk": {"d": 768, "katman": 14, "baslik": 12},   # ~110M
    "b350": {"d": 1024, "katman": 24, "baslik": 16},   # ~340M (32k sözlükle); 8 GB kartta bellek tasarrufuyla
}


class RMSNorm(nn.Module):
    def __init__(self, d: int, eps: float = 1e-6) -> None:
        super().__init__()
        self.eps = eps
        self.agirlik = nn.Parameter(torch.ones(d))

    def forward(self, x: Tensor) -> Tensor:
        x32 = x.float()
        y = x32 * torch.rsqrt(x32.pow(2).mean(-1, keepdim=True) + self.eps)
        return (y * self.agirlik.float()).type_as(x)


def rope_tablolari(baslik_boyu: int, uzunluk: int, taban: float) -> tuple[Tensor, Tensor]:
    frek = 1.0 / (taban ** (torch.arange(0, baslik_boyu, 2, dtype=torch.float64) / baslik_boyu))
    aci = torch.outer(torch.arange(uzunluk, dtype=torch.float64), frek)  # (T, hd/2)
    return aci.cos().float(), aci.sin().float()


def rope_uygula(x: Tensor, cos: Tensor, sin: Tensor) -> Tensor:
    """x: (B, H, T, hd). Çift/tek boyut çiftleri açıyla döndürülür."""
    x1, x2 = x[..., 0::2], x[..., 1::2]
    c, s = cos[: x.shape[-2]].to(x.dtype), sin[: x.shape[-2]].to(x.dtype)
    y1 = x1 * c - x2 * s
    y2 = x1 * s + x2 * c
    return torch.stack((y1, y2), dim=-1).flatten(-2)


class Dikkat(nn.Module):
    def __init__(self, c: DilAyar) -> None:
        super().__init__()
        if c.d % c.baslik:
            raise ValueError("d, başlık sayısına bölünmeli")
        self.h = c.baslik
        self.hd = c.d // c.baslik
        self.qkv = nn.Linear(c.d, 3 * c.d, bias=False)
        self.cikis = nn.Linear(c.d, c.d, bias=False)
        self.birakma = c.birakma

    def forward(self, x: Tensor, cos: Tensor, sin: Tensor) -> Tensor:
        b, t, d = x.shape
        q, k, v = self.qkv(x).view(b, t, 3, self.h, self.hd).permute(2, 0, 3, 1, 4)
        q, k = rope_uygula(q, cos, sin), rope_uygula(k, cos, sin)
        y = F.scaled_dot_product_attention(q, k, v, is_causal=True,
                                           dropout_p=self.birakma if self.training else 0.0)
        return self.cikis(y.transpose(1, 2).reshape(b, t, d))


class Ileri(nn.Module):
    def __init__(self, c: DilAyar) -> None:
        super().__init__()
        self.kapi = nn.Linear(c.d, c.ileri, bias=False)
        self.yukari = nn.Linear(c.d, c.ileri, bias=False)
        self.asagi = nn.Linear(c.ileri, c.d, bias=False)

    def forward(self, x: Tensor) -> Tensor:
        return self.asagi(F.silu(self.kapi(x)) * self.yukari(x))


class Blok(nn.Module):
    def __init__(self, c: DilAyar) -> None:
        super().__init__()
        self.n1 = RMSNorm(c.d)
        self.dikkat = Dikkat(c)
        self.n2 = RMSNorm(c.d)
        self.ileri = Ileri(c)
        self.dr = nn.Dropout(c.birakma)

    def forward(self, x: Tensor, cos: Tensor, sin: Tensor) -> Tensor:
        x = x + self.dr(self.dikkat(self.n1(x), cos, sin))
        return x + self.dr(self.ileri(self.n2(x)))


class DilModeli(nn.Module):
    def __init__(self, c: DilAyar) -> None:
        super().__init__()
        self.ayar = c
        self.gomme = nn.Embedding(c.sozluk, c.d)
        self.bloklar = nn.ModuleList(Blok(c) for _ in range(c.katman))
        self.son = RMSNorm(c.d)
        cos, sin = rope_tablolari(c.d // c.baslik, c.baglam, c.rope_taban)
        self.register_buffer("cos", cos, persistent=False)
        self.register_buffer("sin", sin, persistent=False)
        #: Eğitimde blok ara sonuçlarını saklamak yerine geri yayılımda yeniden hesapla: belleği
        #: katman sayısıyla orantılı azaltır, hızı ~%30 düşürür. Büyük modeli 8 GB karta sığdırmak için.
        self.bellek_tasarrufu = False
        self._baslangic()

    def _baslangic(self) -> None:
        artik = 0.02 / math.sqrt(2 * self.ayar.katman)  # artık yola eklenen çıkışlar küçük başlar
        for ad, p in self.named_parameters():
            if p.dim() == 2:
                std = artik if ad.endswith(("cikis.weight", "asagi.weight")) else 0.02
                nn.init.normal_(p, 0.0, std)

    def gizli(self, x: Tensor) -> Tensor:
        """Son katmanın (normlanmış) gizli durumları: (yığın, uzunluk, d)."""
        if x.shape[1] > self.ayar.baglam:
            raise ValueError(f"dizi bağlamdan uzun: {x.shape[1]} > {self.ayar.baglam}")
        cos, sin = self.cos, self.sin
        assert isinstance(cos, Tensor) and isinstance(sin, Tensor)
        h = self.gomme(x)
        for blok in self.bloklar:
            if self.bellek_tasarrufu and self.training and torch.is_grad_enabled():
                from torch.utils.checkpoint import checkpoint

                h = checkpoint(blok, h, cos, sin, use_reentrant=False)
            else:
                h = blok(h, cos, sin)
        return self.son(h)

    def forward(self, x: Tensor, hedef: Tensor | None = None) -> tuple[Tensor, Tensor | None]:
        h = self.gizli(x)
        logit = h @ self.gomme.weight.T  # bağlı gömme
        kayip = None
        if hedef is not None:
            kayip = F.cross_entropy(logit.float().view(-1, logit.size(-1)), hedef.reshape(-1))
        return logit, kayip

    def parametre_sayisi(self) -> int:
        return sum(p.numel() for p in self.parameters())

    @torch.no_grad()
    def uret(self, kimlikler: list[int], n: int, *, sicaklik: float = 0.8, ilk_k: int = 40,
             dur: set[int] | None = None, uretec: torch.Generator | None = None) -> list[int]:
        """Basit örnekleme (önbelleksiz; kısa örnekler için yeterli)."""
        cihaz = self.gomme.weight.device
        x = torch.tensor([kimlikler], dtype=torch.long, device=cihaz)
        out: list[int] = []
        for _ in range(n):
            logit, _ = self(x[:, -self.ayar.baglam:])
            son = logit[0, -1].float()
            if sicaklik <= 0:
                yeni = int(son.argmax())
            else:
                son = son / sicaklik
                if ilk_k:
                    esik = torch.topk(son, min(ilk_k, son.numel())).values[-1]
                    son = son.masked_fill(son < esik, float("-inf"))
                yeni = int(torch.multinomial(torch.softmax(son, -1).cpu(), 1, generator=uretec))
            out.append(yeni)
            if dur and yeni in dur:
                break
            x = torch.cat([x, torch.tensor([[yeni]], device=cihaz)], dim=1)
        return out


# ------------------------------------------------------------------------------- .dalm okuma/yazma


def dalm_yaz(model: DilModeli, yol: str | Path, ustbilgi: dict[str, Any]) -> None:
    meta = {"tur": "dil-modeli", "ayar": model.ayar.sozlukten(), **ustbilgi}
    tens = []
    for ad, p in model.state_dict().items():
        t = p.detach().float().cpu().contiguous()
        tens.append((ad, list(t.shape), t.numpy().astype("<f4").tobytes()))
    dosya.yaz(yol, meta, tens)


def dalm_oku(yol: str | Path) -> tuple[DilModeli, dict[str, Any]]:
    meta, tens = dosya.oku(yol)
    if meta.get("tur") != "dil-modeli":
        raise ValueError(f"{yol}: dil modeli dosyası değil")
    model = DilModeli(DilAyar(**meta["ayar"]))
    durum = {ad: torch.frombuffer(v, dtype=torch.float32).clone().view(sekil) for ad, (sekil, v) in tens.items()}
    model.load_state_dict(durum)
    return model, meta
