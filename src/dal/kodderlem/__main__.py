"""python -m dal.kodderlem {indir,kur,hepsi}  —  Arboris'in kod modeli için kod derlemi.

    indir  --ham KLASOR [--gb 5]              The Stack Python bölümünü indirir (kaldığı yerden sürer)
    kur    --ham KLASOR --cikti KLASOR         stdlib + indirilenleri süzer, parçalara yazar, rapor çıkarır
           [--klasor PROJELER] [--agirlik 3]    senin seçtiğin projeler de girer (lisansı izin veriyorsa)
    hepsi  --ham KLASOR --cikti KLASOR [--gb]  ikisi art arda

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: kodderlem.derle, kodderlem.indir
    Kullananlar: —
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path


def _gunluk(s: str) -> None:
    print(time.strftime("%H:%M:%S"), s, flush=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m dal.kodderlem", description="Kod derlemi (yalnızca insan yazımı, açık lisanslı Python)")
    ap.add_argument("komut", choices=["indir", "kur", "hepsi"])
    ap.add_argument("--ham", type=Path, required=True, help="indirilen dosyaların klasörü")
    ap.add_argument("--cikti", type=Path, help="derlemin yazılacağı klasör")
    ap.add_argument("--gb", type=float, default=5.0, help="en çok kaç GB indirilsin (varsayılan 5: ~3 milyar jeton, ilk model için yeter)")
    ap.add_argument("--stdlib-yok", action="store_true", help="bu bilgisayardaki standart kütüphaneyi katma")
    ap.add_argument("--klasor", type=Path, action="append", default=[],
                    help="senin seçtiğin projeler (tek proje ya da projeler klasörü); birden çok kez verilebilir")
    ap.add_argument("--agirlik", type=int, default=3, help="seçilen projeler eğitimde kaç kat ağırlıkla görülsün (varsayılan 3)")
    ap.add_argument("--kendi-kodum", action="store_true",
                    help="--klasor'daki lisans dosyası olmayan kod benim kendi kodum, derleme girsin")
    a = ap.parse_args(argv)
    if a.komut in ("kur", "hepsi") and a.cikti is None:
        ap.error("--cikti gerekli")
    if a.komut in ("indir", "hepsi"):
        from dal.kodderlem.indir import indir

        indir(a.ham, a.gb, _gunluk)
        _gunluk("İndirme bitti.")
    if a.komut in ("kur", "hepsi"):
        from dal.kodderlem.derle import Rapor, klasor_dosyalari, kur, stack_dosyalari, stdlib_dosyalari

        rapor = Rapor()
        kaynaklar = [] if a.stdlib_yok else [stdlib_dosyalari()]
        for k in a.klasor:
            kaynaklar.append(klasor_dosyalari(k, a.agirlik, a.kendi_kodum, rapor.atlanan_projeler))
        if a.ham.exists():
            kaynaklar.append(stack_dosyalari(a.ham))
        _gunluk("Derlem kuruluyor…")
        r = kur(kaynaklar, a.cikti, _gunluk, rapor)
        print()
        print(r.metin())
        _gunluk(f"Rapor: {a.cikti / 'kod-derlem-rapor.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
