"""python -m dal.bilgi dizin --derlem KLASÖR   |   python -m dal.bilgi sina --derlem KLASÖR

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: bilgi.dizin, bilgi.sinav, dil.sohbet
    Kullananlar: —
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from dal.bilgi.dizin import Dizin, dizin_yolu, kur
from dal.bilgi.sinav import rapor_metni, sina, sorular_uret, uydurma_sorular


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m dal.bilgi")
    alt = ap.add_subparsers(dest="komut", required=True)
    d = alt.add_parser("dizin", help="derlemden yerel arama dizini kur")
    d.add_argument("--derlem", required=True)
    d.add_argument("--cikti", default=None, help=f"varsayılan: {dizin_yolu()}")
    d.add_argument("--paragraf", type=int, default=3, help="maddenin dizine giren ilk paragraf sayısı")
    s = alt.add_parser("sina", help="derlemden otomatik bilgi sınavı")
    s.add_argument("--derlem", required=True)
    s.add_argument("--dizin", default=None)
    s.add_argument("--adet", type=int, default=100, help="her türden soru sayısı")
    s.add_argument("--parca", type=int, default=20, help="soruların çıkarıldığı derlem parçası sayısı")
    s.add_argument("--cikti", default="bilgi-sinavi")
    a = ap.parse_args(argv)
    if a.komut == "dizin":
        kur(a.derlem, a.cikti, paragraf=a.paragraf)
        return 0
    from dal.dil.sohbet import Dal

    dizin = Dizin(a.dizin or dizin_yolu())
    sorular = sorular_uret(Path(a.derlem), adet=a.adet, parca_sayisi=a.parca) + uydurma_sorular(dizin, adet=30)
    r = sina(Dal(None, bilgi=dizin), sorular)
    metin, ozet = rapor_metni(r)
    Path(a.cikti + ".md").write_text(metin, encoding="utf-8")
    Path(a.cikti + ".json").write_text(json.dumps(ozet, ensure_ascii=False, indent=1), encoding="utf-8")
    print(metin)
    return 0


if __name__ == "__main__":
    sys.exit(main())
