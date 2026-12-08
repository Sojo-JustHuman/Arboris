"""Ekran kartına sığan en hızlı eğitim ayarını bulmak ve o ayarla eğitmek.

    python -m dal.onegitim ayar --veri A=0.5 B=0.5 --bolucu bolucu.json --cikti <klasör> --boy b350
    python -m dal.onegitim egit-ayarli --veri … --bolucu … --cikti <klasör> --hedef-jeton 7e9 [--devam]

``ayar`` birkaç kısa deneme yapar: bir geçişteki pencere sayısı (yığın) ve bellek tasarrufu açık/kapalı.
Her denemede birkaç adım eğitir ve hızı ölçer; belleği yetmeyenler elenir, **en hızlı çalışan** seçilir ve
``ayar.json``'a yazılır. Bir adımdaki toplam pencere sayısı (``--pencere``) hep aynı kalır: yalnızca
bellek kullanımı değişir, öğrenme ayarı değişmez. ``egit-ayarli`` bu ayarla ``egit`` komutunu çağırır;
diğer seçenekler olduğu gibi geçirilir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: onegitim.egit
    Kullananlar: onegitim.__main__
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

DENEMELER = [(16, False), (8, False), (4, False), (16, True), (8, True), (4, True), (2, True), (1, True)]


def _g(s: str) -> None:
    print(time.strftime("%H:%M:%S"), s, flush=True)


def ayar(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="python -m dal.onegitim ayar")
    ap.add_argument("--veri", nargs="+", required=True)
    ap.add_argument("--bolucu", required=True)
    ap.add_argument("--cikti", type=Path, required=True)
    ap.add_argument("--boy", default="b350")
    ap.add_argument("--baglam", type=int, default=1024)
    ap.add_argument("--pencere", type=int, default=256, help="bir adımdaki toplam pencere (yığın × birikim)")
    ap.add_argument("--adim", type=int, default=8)
    ap.add_argument("--cihaz", default="auto")
    ap.add_argument("--dene", default=None, help=argparse.SUPPRESS)  # test: "2:0,1:1"
    a = ap.parse_args(argv)
    denemeler = DENEMELER if not a.dene else [(int(y), bool(int(b))) for y, b in (x.split(":") for x in a.dene.split(","))]
    sonuclar = []
    for yigin, bellek in denemeler:
        if yigin > a.pencere:
            continue
        _g(f"deneniyor: {a.boy}, yığın {yigin}, bellek tasarrufu {'açık' if bellek else 'kapalı'}…")
        with tempfile.TemporaryDirectory() as t:
            komut = [sys.executable, "-m", "dal.onegitim", "egit", "--veri", *a.veri, "--bolucu", a.bolucu, "--cikti", t,
                     "--boy", a.boy, "--baglam", str(a.baglam), "--yigin", str(yigin), "--birikim", "2",
                     "--en-cok-adim", str(a.adim), "--dogrulama-araligi", "1000000", "--kaydet-araligi", "1000000",
                     "--dogrulama-pencere", "4", "--cihaz", a.cihaz] + (["--bellek"] if bellek else [])
            r = subprocess.run(komut, capture_output=True, text=True, encoding="utf-8", errors="replace")
        cikti = r.stdout + r.stderr
        hizlar = [float(x.replace(",", "")) for x in re.findall(r"([\d,]+) kimlik/sn", cikti)]
        yetmedi = "out of memory" in cikti.lower() or "OutOfMemoryError" in cikti
        ok = r.returncode == 0 and bool(hizlar)
        d = {"yigin": yigin, "birikim": max(1, a.pencere // yigin), "bellek": bellek, "basarili": ok,
             "bellek_yetmedi": yetmedi, "kimlik_sn": hizlar[-1] if hizlar else None}
        if not ok and not yetmedi:
            d["hata"] = (cikti.strip().splitlines() or ["?"])[-1][:300]
        sonuclar.append(d)
        _g(f"   {'çalıştı: ' + format(hizlar[-1], ',.0f') + ' kimlik/sn' if ok else ('bellek yetmedi' if yetmedi else 'başarısız: ' + d.get('hata', ''))}")
    calisan = [d for d in sonuclar if d["basarili"]]
    secilen = max(calisan, key=lambda d: d["kimlik_sn"]) if calisan else None
    a.cikti.mkdir(parents=True, exist_ok=True)
    (a.cikti / "ayar.json").write_text(json.dumps({"boy": a.boy, "baglam": a.baglam, "pencere": a.pencere,
                                                  "secilen": secilen, "denemeler": sonuclar}, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
    if not secilen:
        _g("Hiçbir ayar çalışmadı; ayrıntı ayar.json'da.")
        return 1
    _g(f"Seçilen: yığın {secilen['yigin']} × birikim {secilen['birikim']}, bellek tasarrufu "
       f"{'açık' if secilen['bellek'] else 'kapalı'}, ~{secilen['kimlik_sn']:,.0f} kimlik/sn.")
    return 0


def egit_ayarli(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="python -m dal.onegitim egit-ayarli")
    ap.add_argument("--cikti", required=True)
    a, geri = ap.parse_known_args(argv)
    yol = Path(a.cikti) / "ayar.json"
    ayar_ = json.loads(yol.read_text(encoding="utf-8"))
    s = ayar_["secilen"]
    if not s:
        raise SystemExit("ayar.json'da çalışan bir ayar yok; önce: python -m dal.onegitim ayar")
    from dal.onegitim.egit import main as egit

    arg = ["--cikti", a.cikti, "--boy", ayar_["boy"], "--baglam", str(ayar_["baglam"]), "--yigin", str(s["yigin"]),
           "--birikim", str(s["birikim"])] + (["--bellek"] if s["bellek"] else [])
    return egit(arg + geri)
