"""Anlama modeli: harf düzeyinde kodlayıcı–çözücü dönüştürücü.

Mimari elle yazılmıştır: çok başlı dikkat, kodlayıcı ve çözücü katmanları, konum gömmeleri.
PyTorch yalnızca **motor** olarak kullanılır (tensör işlemleri, otomatik türev, doğrusal katman,
katman normalleştirme). Hazır dönüştürücü sınıfları (``nn.Transformer`` vb.) kullanılmaz; böylece
modelin her işlemi burada görülebilir ve ileride PyTorch'suz (Rust) çalıştırıcı aynı hesabı
birebir tekrarlayabilir.

Katman sırası "önce normalleştir" (pre-LN): x + Dikkat(LN(x)), x + İleri(LN(x)). Küçük modellerde
ve kısa eğitimde daha kararlıdır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: dil.model.anlayici, dil.model.egit
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import torch
from torch import Tensor, nn


@dataclass(frozen=True)
class Ayar:
    n_girdi: int  # girdi harf sözlüğü
    n_cikti: int  # çıktı simge sözlüğü
    d: int = 128  # model genişliği
    baslik: int = 4  # dikkat başlığı
    kodlayici: int = 3  # kodlayıcı katmanı
    cozucu: int = 2  # çözücü katmanı
    ileri: int = 384  # ileri besleme genişliği
    max_girdi: int = 192
    max_cikti: int = 48
    birakma: float = 0.1  # dropout

    def sozluk(self) -> dict[str, object]:
        return asdict(self)


class Dikkat(nn.Module):
    """Çok başlı ölçekli nokta çarpımı dikkati: softmax(QKᵀ/√d_k + maske) V."""

    def __init__(self, d: int, baslik: int, birakma: float) -> None:
        super().__init__()
        assert d % baslik == 0
        self.h, self.dk = baslik, d // baslik
        self.q = nn.Linear(d, d)
        self.k = nn.Linear(d, d)
        self.v = nn.Linear(d, d)
        self.o = nn.Linear(d, d)
        self.drop = nn.Dropout(birakma)

    def forward(self, x: Tensor, bellek: Tensor, maske: Tensor | None) -> Tensor:
        """``x``: (B, T, d) sorgular; ``bellek``: (B, S, d) anahtar/değer; ``maske``: True = bakma."""
        b, t, d = x.shape
        s = bellek.shape[1]
        q = self.q(x).view(b, t, self.h, self.dk).transpose(1, 2)
        k = self.k(bellek).view(b, s, self.h, self.dk).transpose(1, 2)
        v = self.v(bellek).view(b, s, self.h, self.dk).transpose(1, 2)
        skor = q @ k.transpose(-1, -2) / math.sqrt(self.dk)  # (B, h, T, S)
        if maske is not None:
            skor = skor.masked_fill(maske, float("-inf"))
        a = self.drop(torch.softmax(skor, dim=-1))
        out = (a @ v).transpose(1, 2).reshape(b, t, d)
        return self.o(out)  # type: ignore[no-any-return]


class Ileri(nn.Module):
    def __init__(self, d: int, genislik: int, birakma: float) -> None:
        super().__init__()
        self.a = nn.Linear(d, genislik)
        self.b = nn.Linear(genislik, d)
        self.drop = nn.Dropout(birakma)

    def forward(self, x: Tensor) -> Tensor:
        return self.b(self.drop(torch.nn.functional.gelu(self.a(x))))  # type: ignore[no-any-return]


class KodlayiciKatman(nn.Module):
    def __init__(self, c: Ayar) -> None:
        super().__init__()
        self.n1, self.n2 = nn.LayerNorm(c.d), nn.LayerNorm(c.d)
        self.dikkat = Dikkat(c.d, c.baslik, c.birakma)
        self.ileri = Ileri(c.d, c.ileri, c.birakma)
        self.drop = nn.Dropout(c.birakma)

    def forward(self, x: Tensor, pad: Tensor) -> Tensor:
        h = self.n1(x)
        x = x + self.drop(self.dikkat(h, h, pad[:, None, None, :]))
        return x + self.drop(self.ileri(self.n2(x)))


class CozucuKatman(nn.Module):
    def __init__(self, c: Ayar) -> None:
        super().__init__()
        self.n1, self.n2, self.n3 = nn.LayerNorm(c.d), nn.LayerNorm(c.d), nn.LayerNorm(c.d)
        self.oz = Dikkat(c.d, c.baslik, c.birakma)
        self.capraz = Dikkat(c.d, c.baslik, c.birakma)
        self.ileri = Ileri(c.d, c.ileri, c.birakma)
        self.drop = nn.Dropout(c.birakma)

    def forward(self, y: Tensor, bellek: Tensor, gelecek: Tensor, pad: Tensor) -> Tensor:
        h = self.n1(y)
        y = y + self.drop(self.oz(h, h, gelecek[None, None, :, :]))
        y = y + self.drop(self.capraz(self.n2(y), bellek, pad[:, None, None, :]))
        return y + self.drop(self.ileri(self.n3(y)))


class AnlamaModeli(nn.Module):
    def __init__(self, c: Ayar) -> None:
        super().__init__()
        self.ayar = c
        self.g_gom = nn.Embedding(c.n_girdi, c.d)
        self.g_konum = nn.Embedding(c.max_girdi, c.d)
        self.c_gom = nn.Embedding(c.n_cikti, c.d)
        self.c_konum = nn.Embedding(c.max_cikti, c.d)
        self.kodlayici = nn.ModuleList(KodlayiciKatman(c) for _ in range(c.kodlayici))
        self.cozucu = nn.ModuleList(CozucuKatman(c) for _ in range(c.cozucu))
        self.k_son = nn.LayerNorm(c.d)
        self.c_son = nn.LayerNorm(c.d)
        self.cikis = nn.Linear(c.d, c.n_cikti)
        self.drop = nn.Dropout(c.birakma)

    def kodla(self, x: Tensor, pad: Tensor) -> Tensor:
        """``x``: (B, S) harf kimlikleri; ``pad``: (B, S) True = dolgu."""
        pos = torch.arange(x.shape[1], device=x.device)
        h = self.drop(self.g_gom(x) * math.sqrt(self.ayar.d) + self.g_konum(pos)[None])
        for katman in self.kodlayici:
            h = katman(h, pad)
        return self.k_son(h)  # type: ignore[no-any-return]

    def coz(self, y: Tensor, bellek: Tensor, pad: Tensor) -> Tensor:
        """``y``: (B, T) önceki çıktı simgeleri → (B, T, n_cikti) logitler."""
        t = y.shape[1]
        pos = torch.arange(t, device=y.device)
        gelecek = torch.triu(torch.ones(t, t, dtype=torch.bool, device=y.device), diagonal=1)
        h = self.drop(self.c_gom(y) * math.sqrt(self.ayar.d) + self.c_konum(pos)[None])
        for katman in self.cozucu:
            h = katman(h, bellek, gelecek, pad)
        return self.cikis(self.c_son(h))  # type: ignore[no-any-return]

    def forward(self, x: Tensor, pad: Tensor, y: Tensor) -> Tensor:
        return self.coz(y, self.kodla(x, pad), pad)

    def parametre_sayisi(self) -> int:
        return sum(p.numel() for p in self.parameters())
