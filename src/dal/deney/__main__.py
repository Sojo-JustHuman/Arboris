"""python -m dal.deney fizik [--cikti KLASÖR] [--olcum 50] [--sinama 200] [--tohum 1]

Gerçek deneyler. Çıktılar yalnızca verilen klasöre yazılır (varsayılan: ./deney-ciktilari);
Arboris'in hafızasına (~/.dal) yazılmaz.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: deney.fizik
    Kullananlar: —
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m dal.deney")
    ap.add_argument("deney", choices=["fizik"])
    ap.add_argument("--cikti", type=Path, default=Path("deney-ciktilari"))
    ap.add_argument("--olcum", type=int, default=50)
    ap.add_argument("--sinama", type=int, default=200)
    ap.add_argument("--tohum", type=int, default=1)
    a = ap.parse_args(argv)
    from dal.deney import fizik

    def g(s: str) -> None:
        print(time.strftime("%H:%M:%S"), s, flush=True)

    sonuclar = fizik.calistir(a.olcum, a.sinama, a.tohum, g)
    metin = fizik.rapor(sonuclar, a.olcum, a.sinama)
    a.cikti.mkdir(parents=True, exist_ok=True)
    (a.cikti / "fizik-rapor.md").write_text(metin, encoding="utf-8")
    fizik.kaydet(sonuclar, a.cikti / "fizik-yasalari.json")
    print()
    print(metin)
    g(f"Rapor: {a.cikti / 'fizik-rapor.md'}; yasalar: {a.cikti / 'fizik-yasalari.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
