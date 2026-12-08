"""Eğitilmiş dil modeliyle metin üretmek (gözle denetim için).

    python -m dal.onegitim uret <model.dalm | en_iyi.pt | son.pt> --bolucu bolucu.json "Türkiye'nin başkenti"

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: bolucu.bpe, onegitim.model
    Kullananlar: kodmodel.__main__, onegitim.__main__, onegitim.yokla
"""

from __future__ import annotations

import argparse
from pathlib import Path

import torch

from dal.bolucu.bpe import Bolucu
from dal.onegitim.model import DilAyar, DilModeli, dalm_oku


def yukle(yol: str | Path) -> DilModeli:
    yol = Path(yol)
    if yol.suffix == ".dalm":
        return dalm_oku(yol)[0]
    d = torch.load(yol, map_location="cpu", weights_only=False)
    m = DilModeli(DilAyar(**d["ayar"]))
    m.load_state_dict(d["model"])
    return m


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m dal.onegitim uret")
    ap.add_argument("model")
    ap.add_argument("baslangic", nargs="+")
    ap.add_argument("--bolucu", required=True)
    ap.add_argument("--uzunluk", type=int, default=80)
    ap.add_argument("--sicaklik", type=float, default=0.8)
    ap.add_argument("--ilk-k", type=int, default=40)
    ap.add_argument("--adet", type=int, default=1)
    ap.add_argument("--cihaz", default="auto")
    a = ap.parse_args(argv)
    cihaz = torch.device("cuda" if a.cihaz == "auto" and torch.cuda.is_available() else
                         ("cpu" if a.cihaz == "auto" else a.cihaz))
    model = yukle(a.model).to(cihaz).eval()
    b = Bolucu.yukle(a.bolucu, model.ayar.sozluk)
    metin = " ".join(a.baslangic)
    ids = [1, *b.kodla(metin)]
    for i in range(a.adet):
        yeni = model.uret(ids, a.uzunluk, sicaklik=a.sicaklik, ilk_k=a.ilk_k, dur={1, 2})
        print(f"[{i + 1}] {b.coz(ids[1:] + [t for t in yeni if t > 3]).replace(chr(10) + ' ', chr(10))}\n")
    return 0
