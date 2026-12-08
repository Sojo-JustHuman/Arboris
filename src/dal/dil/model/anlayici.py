"""Öğrenilmiş anlayıcı: eğitilmiş anlama modeliyle cümleden niyet.

Güvenlik katmanları:

1. Sayılar modele hiç verilmez (yer tutucu); model yalnızca cümlede bulunan sayılara başvurabilir.
2. Çözme dilbilgisiyle kısıtlıdır; çıktı her zaman şemaya uyar.
3. Model her simgeye bir olasılık verir; seçilen simgelerin **en düşük** olasılığı güvendir.
   Güven eşiğin altındaysa cevap "bilinmiyor"dur (eşik geliştirme setinde ayarlanır, dosyada yazılı).
4. Ortaya çıkan niyet yine şema denetiminden geçer (``sema.json_niyet``).

Şimdilik çalıştırmak için PyTorch gerekir; ağırlıklar kendi ``.dalm`` biçimimizdedir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.anlama, dil.model.ag, dil.model.dosya, dil.model.onisleme, dil.sema
    Kullananlar: dil.anlayicilar, dil.model.egit
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from dal.dil.anlama import Anlamadim, Durum, Niyet
from dal.dil.model.onisleme import BOS, EOS, PAD, Dilbilgisi, geri, girdi
from dal.dil.sema import SemaHatasi, json_niyet


def yukle(yol: str | Path) -> tuple[Any, dict[str, Any]]:
    """``.dalm`` dosyasından PyTorch modeli ve üstbilgi."""
    import torch

    from dal.dil.model.ag import AnlamaModeli, Ayar
    from dal.dil.model.dosya import oku

    meta, tensors = oku(yol)
    model = AnlamaModeli(Ayar(**meta["ayar"]))
    state = {ad: torch.tensor(list(arr), dtype=torch.float32).view(*sekil) for ad, (sekil, arr) in tensors.items()}
    model.load_state_dict(state)
    model.eval()
    return model, meta


def kodla_girdi(metin: str, harfler: dict[str, int], max_len: int) -> list[int]:
    unk = harfler["<?>"]
    return [harfler.get(ch, unk) for ch in metin[: max_len]]


def coz(model: Any, metinler: list[str], sayilar: list[tuple[Any, ...]], harfler: dict[str, int],
        simgeler: list[str]) -> list[tuple[list[str], float]]:
    """Kısıtlı açgözlü çözme. Her cümle için (simge dizisi, güven)."""
    import torch

    c = model.ayar
    idx = {s: i for i, s in enumerate(simgeler)}
    xs = [kodla_girdi(m, harfler, c.max_girdi) or [harfler["<?>"]] for m in metinler]
    n = max(len(x) for x in xs)
    x = torch.full((len(xs), n), harfler[PAD], dtype=torch.long)
    for i, row in enumerate(xs):
        x[i, : len(row)] = torch.tensor(row)
    pad = x == harfler[PAD]
    out: list[list[str]] = [[] for _ in xs]
    conf = [1.0] * len(xs)
    done = [False] * len(xs)
    grammars = [Dilbilgisi(len(s)) for s in sayilar]
    with torch.no_grad():
        mem = model.kodla(x, pad)
        y = torch.full((len(xs), 1), idx[BOS], dtype=torch.long)
        for _ in range(c.max_cikti - 1):
            logits = model.coz(y, mem, pad)[:, -1]
            probs = torch.softmax(logits, dim=-1)
            nxt = []
            for i in range(len(xs)):
                if done[i]:
                    nxt.append(idx[PAD])
                    continue
                allowed = grammars[i].izinli(out[i])
                mask = torch.full((len(simgeler),), float("-inf"))
                mask[[idx[a] for a in allowed]] = 0.0
                j = int(torch.argmax(logits[i] + mask))
                conf[i] = min(conf[i], float(probs[i, j]))
                tok = simgeler[j]
                if tok == EOS:
                    done[i] = True
                else:
                    out[i].append(tok)
                nxt.append(j)
            if all(done):
                break
            y = torch.cat([y, torch.tensor(nxt)[:, None]], dim=1)
    return [(o, cf if d else 0.0) for o, cf, d in zip(out, conf, done, strict=True)]


class OgrenilmisAnlayici:
    """Eğitilmiş modelle anlayan anlayıcı (``Anlayici`` protokolü)."""

    ad = "öğrenilmiş model"

    def __init__(self, yol: str | Path, esik: float | None = None) -> None:
        self.model, self.meta = yukle(yol)
        self.harfler = {ch: i for i, ch in enumerate(self.meta["girdi_sozluk"])}
        self.simgeler = list(self.meta["cikti_sozluk"])
        self.esik = float(self.meta.get("esik", 0.5)) if esik is None else esik

    def tahmin(self, metinler: list[str]) -> list[tuple[dict[str, Any] | None, float, Any]]:
        """Toplu tahmin: (niyet sözlüğü ya da None, güven, girdi)."""
        gs = [girdi(m) for m in metinler]
        res = coz(self.model, [g.metin for g in gs], [g.sayilar for g in gs], self.harfler, self.simgeler)
        out = []
        for g, (toks, cf) in zip(gs, res, strict=True):
            try:
                d = geri(toks, g.sayilar) if toks else None
            except (ValueError, IndexError):
                d = None
            out.append((d, cf, g))
        return out

    def anla(self, metin: str, durum: Durum) -> Niyet:
        (d, cf, _), = self.tahmin([metin])
        if d is None:
            return Anlamadim(metin, "model geçerli bir niyet üretemedi")
        if cf < self.esik:
            return Anlamadim(metin, f"modelin güveni eşiğin altında (%{cf * 100:.1f} < %{self.esik * 100:.1f})")
        try:
            got = json_niyet(d, onceki=durum.son_deger)
        except SemaHatasi as e:
            return Anlamadim(metin, f"modelin niyeti geçersiz: {e}")
        if isinstance(got, Anlamadim):
            return Anlamadim(metin, "model bunun alan dışı olduğunu söylüyor")
        return got
