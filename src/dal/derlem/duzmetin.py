"""Düz metin dosyalarından (ör. indirilen romanlar) derlem parçaları kurar.

    python -m dal.derlem.duzmetin D:\\dal\\veri\\romanlar --cikti D:\\dal\\veri\\derlem-romanlar

Her ``.txt`` dosyası bir "makale" olur; boş satırla ayrılmış bloklar paragraftır. Dosyaların yaklaşık
%10'u (en az biri) son parçaya konur ve ölçüme ayrılır, eğitime girmez. Çıktı derlem hattıyla aynı
biçimdedir (``parca-*.jsonl.gz``, ``kaynak.json``): bölücü ve kodlayıcı doğrudan okur. Kaynak klasörde
``kaynak.jsonl`` varsa (romanlar indiricisi yazar) lisans bilgisi oradan alınır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: —
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

PARCA_DOSYA = 200


def paragraflara_bol(metin: str) -> list[str]:
    bloklar = re.split(r"\n\s*\n", metin.replace("\r\n", "\n"))
    return [" ".join(b.split()) for b in bloklar if len(b.split()) >= 3]


def kur(kaynak: Path, cikti: Path) -> dict[str, Any]:
    dosyalar = sorted(p for p in kaynak.rglob("*.txt") if p.is_file())
    if len(dosyalar) < 2:
        raise SystemExit(f"{kaynak}: en az iki .txt dosyası gerekli")
    n_olcum = max(1, len(dosyalar) // 10)
    # ölçüm dosyaları listeye yayılarak seçilir (hep aynı yazar olmasın)
    adim = len(dosyalar) / n_olcum
    olcum = {dosyalar[int(i * adim + adim / 2)] for i in range(n_olcum)}
    egitim = [d for d in dosyalar if d not in olcum]
    cikti.mkdir(parents=True, exist_ok=True)
    for eski in cikti.glob("parca-*.jsonl.gz"):
        eski.unlink()
    gruplar = [egitim[i:i + PARCA_DOSYA] for i in range(0, len(egitim), PARCA_DOSYA)] + [sorted(olcum)]
    sozcuk = 0
    for no, grup in enumerate(gruplar):
        with gzip.open(cikti / f"parca-{no:05d}.jsonl.gz", "wt", encoding="utf-8") as f:
            for d in grup:
                paras = paragraflara_bol(d.read_text(encoding="utf-8", errors="replace"))
                sozcuk += sum(len(p.split()) for p in paras)
                f.write(json.dumps({"id": str(d.relative_to(kaynak)), "baslik": d.stem, "paragraflar": paras},
                                   ensure_ascii=False) + "\n")
    lisanslar: set[str] = set()
    kayit = kaynak / "kaynak.jsonl"
    if kayit.exists():
        for satir in kayit.read_text(encoding="utf-8").splitlines():
            if satir.strip():
                lisanslar.add(str(json.loads(satir).get("lisans", "?")))
    meta = {"kaynak_dosya": str(kaynak), "lisans": ", ".join(sorted(lisanslar)) or "bilinmiyor (kaynak.jsonl yok)",
            "dosya": len(dosyalar), "olcum_dosyasi": len(olcum), "sozcuk": sozcuk,
            "olcum_parcasi": f"parca-{len(gruplar) - 1:05d}.jsonl.gz", "olusturma": time.strftime("%Y-%m-%dT%H:%M:%S")}
    (cikti / "kaynak.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return meta


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m dal.derlem.duzmetin")
    ap.add_argument("kaynak", type=Path)
    ap.add_argument("--cikti", type=Path, required=True)
    a = ap.parse_args(argv)
    m = kur(a.kaynak, a.cikti)
    print(f"{m['dosya']} dosya ({m['olcum_dosyasi']} tanesi ölçüme ayrıldı), {m['sozcuk']:,} sözcük → {a.cikti}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
