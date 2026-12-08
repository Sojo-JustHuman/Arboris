"""python -m dal.kodmodel <komut>  —  Arboris'in kendi kod modeli (P3).

    bolucu   --derlem D:\\dal\\veri\\kod --cikti D:\\dal\\modeller\\kod\\bolucu.json [--boyut 32000]
    kodla    --derlem D:\\dal\\veri\\kod --bolucu ...\\bolucu.json --cikti D:\\dal\\veri\\kod\\kimlikler
    egit     --veri ...\\kimlikler --bolucu ...\\bolucu.json --cikti D:\\dal\\modeller\\kod [egit seçenekleri]
             (varsayılanlar: --boy buyuk --baglam 1024 --tur 1; diğer her seçenek dal.onegitim egit'e geçer)
    sinav    --model ...\\en_iyi.pt --bolucu ...\\bolucu.json [--k 10] [--rapor dosya.md]
    kirlilik --derlem D:\\dal\\veri\\kod   (sınav görevlerinin açıklamaları derlemde geçiyor mu?)
    ayar     --veri ... --bolucu ... --cikti D:\\dal\\modeller\\kod   ekran kartına sığan en hızlı ayarı dener,
             ayar.json'a yazar (kısa denemeler; bellek yetmezse küçültür)
    egit-ayarli --veri ... --bolucu ... --cikti ... [--devam]   ayar.json'daki ayarla eğitir

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: kodmodel.bolucu, kodmodel.gorevler, kodmodel.kodla, kodmodel.sinav,
        onegitim.egit, onegitim.uret
    Kullananlar: —
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path


def _g(s: str) -> None:
    print(time.strftime("%H:%M:%S"), s, flush=True)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    komut, geri = argv[0], argv[1:]
    if komut == "egit":
        from dal.onegitim.egit import main as egit

        varsayilan = {"--boy": "buyuk", "--baglam": "1024", "--tur": "1"}
        for k, v in varsayilan.items():
            if k not in geri:
                geri += [k, v]
        return egit(geri)
    if komut == "ayar":
        return _ayar(geri)
    if komut == "egit-ayarli":
        return _egit_ayarli(geri)
    ap = argparse.ArgumentParser(prog=f"python -m dal.kodmodel {komut}")
    if komut == "bolucu":
        ap.add_argument("--derlem", type=Path, required=True)
        ap.add_argument("--cikti", type=Path, required=True)
        ap.add_argument("--boyut", type=int, default=32_000)
        ap.add_argument("--karakter", type=int, default=400_000_000, help="eğitimde kullanılacak en çok karakter")
        a = ap.parse_args(geri)
        from dal.kodmodel.bolucu import KodBolucu, egit_derlemden, olc

        b = egit_derlemden(a.derlem, a.boyut, a.karakter, gunluk=_g)
        a.cikti.parent.mkdir(parents=True, exist_ok=True)
        b.kaydet(a.cikti)
        b = KodBolucu.yukle(a.cikti)
        import json

        ornek = [json.loads(s)["metin"] for s, _ in zip((a.derlem / "dogrulama.jsonl").open(encoding="utf-8"), range(300), strict=False)]
        o = olc(b, ornek)
        _g(f"bölücü kaydedildi: {a.cikti} ({b.boyut:,} sözlük). Doğrulama dosyalarında kimlik başına "
           f"{o['karakter/kimlik']:.2f} karakter; kayıpsızlık: {len(ornek) - int(o['bozuk'])}/{len(ornek)} dosya birebir geri çözüldü.")
        return 0
    if komut == "kodla":
        ap.add_argument("--derlem", type=Path, required=True)
        ap.add_argument("--bolucu", type=Path, required=True)
        ap.add_argument("--cikti", type=Path, required=True)
        ap.add_argument("--isci", type=int, default=None)
        a = ap.parse_args(geri)
        from dal.kodmodel.kodla import kodla

        kodla(a.derlem, a.bolucu, a.cikti, a.isci, _g)
        return 0
    if komut == "sinav":
        ap.add_argument("--model", type=Path, required=True)
        ap.add_argument("--bolucu", type=Path, required=True)
        ap.add_argument("--k", type=int, default=10)
        ap.add_argument("--cihaz", default="auto")
        ap.add_argument("--rapor", type=Path, default=None)
        a = ap.parse_args(geri)
        import torch

        from dal.kodmodel.bolucu import KodBolucu
        from dal.kodmodel.sinav import calistir, model_ureteci
        from dal.onegitim.uret import yukle

        cihaz = torch.device("cuda" if a.cihaz == "auto" and torch.cuda.is_available() else
                             ("cpu" if a.cihaz == "auto" else a.cihaz))
        model = yukle(a.model).to(cihaz)
        b = KodBolucu.yukle(a.bolucu)
        _g(f"model {model.parametre_sayisi() / 1e6:.0f}M parametre, {cihaz}; sınav başlıyor")
        r = calistir(model_ureteci(model, b), k=a.k, gunluk=_g)
        print()
        print(r.metin())
        if a.rapor:
            gecen = [x["gorev"] for x in r.ayrinti if x["dogrulamali"]]
            a.rapor.write_text(r.metin() + "\nDoğrulamalı geçen görevler: " + ", ".join(gecen) + "\n", encoding="utf-8")
        return 0
    if komut == "kirlilik":
        ap.add_argument("--derlem", type=Path, required=True)
        a = ap.parse_args(geri)
        from dal.kodmodel.gorevler import GOREVLER
        from dal.kodmodel.sinav import kirlilik

        bulunan = kirlilik(a.derlem, gunluk=_g)
        print(f"\n{len(bulunan)}/{len(GOREVLER)} görevin açıklaması derlemde birebir geçiyor"
              + (": " + ", ".join(f"{ad} ({n})" for ad, n in sorted(bulunan.items())) if bulunan else "."))
        return 0
    print(f"bilinmeyen komut: {komut}\n{__doc__}")
    return 2


#: Denenecek ayarlar, büyükten küçüğe: (model boyu, bir geçişteki pencere, biriktirme). Bir adımdaki
#: toplam pencere sayısı (yigin × birikim) hep 128: öğrenme ayarları değişmesin, yalnızca bellek kullanımı değişsin.
AYARLAR = [("buyuk", 16, 8), ("buyuk", 8, 16), ("buyuk", 4, 32), ("buyuk", 2, 64), ("orta", 4, 32), ("orta", 2, 64)]
BAGLAM = 1024


def _ayar(geri: list[str]) -> int:
    import json
    import re
    import subprocess
    import tempfile

    ap = argparse.ArgumentParser(prog="python -m dal.kodmodel ayar")
    ap.add_argument("--veri", type=Path, required=True)
    ap.add_argument("--bolucu", type=Path, required=True)
    ap.add_argument("--cikti", type=Path, required=True)
    ap.add_argument("--adim", type=int, default=20, help="her denemede kaç adım")
    ap.add_argument("--dene", default=None, help=argparse.SUPPRESS)  # test: "minik:2:1,minik:1:2" ve bağlam 64
    ap.add_argument("--cihaz", default="auto")
    a = ap.parse_args(geri)
    ayarlar = AYARLAR
    baglam = BAGLAM
    if a.dene:
        ayarlar = [(b, int(y), int(k)) for b, y, k in (x.split(":") for x in a.dene.split(","))]
        baglam = 64
    meta = json.loads((a.veri / "kimlikler.json").read_text(encoding="utf-8"))
    toplam_kimlik = meta["egitim"]["kimlik"]
    denemeler = []
    secilen = None
    for boy, yigin, birikim in ayarlar:
        with tempfile.TemporaryDirectory() as t:
            _g(f"deneniyor: {boy}, yığın {yigin} × birikim {birikim}, bağlam {baglam}…")
            r = subprocess.run([sys.executable, "-m", "dal.onegitim", "egit", "--veri", str(a.veri), "--bolucu", str(a.bolucu),
                                "--cikti", t, "--boy", boy, "--baglam", str(baglam), "--yigin", str(yigin), "--cihaz", a.cihaz,
                                "--birikim", str(birikim), "--en-cok-adim", str(a.adim), "--dogrulama-araligi", "100000",
                                "--kaydet-araligi", "100000", "--dogrulama-pencere", "8"],
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            cikti = r.stdout + r.stderr
            hizlar = [float(x.replace(",", "")) for x in re.findall(r"([\d,]+) kimlik/sn", cikti)]
            bellek = "out of memory" in cikti.lower() or "OutOfMemoryError" in cikti
            ok = r.returncode == 0 and bool(hizlar)
            d = {"boy": boy, "yigin": yigin, "birikim": birikim, "basarili": ok, "bellek_yetmedi": bellek,
                 "kimlik_sn": hizlar[-1] if hizlar else None}
            denemeler.append(d)
            if ok:
                d["tahmini_saat"] = round(toplam_kimlik / hizlar[-1] / 3600, 1)
                _g(f"   çalıştı: {hizlar[-1]:,.0f} kimlik/sn → bir tur ~{d['tahmini_saat']} saat")
                secilen = d
                break
            _g("   " + ("ekran kartı belleği yetmedi; küçültüyorum." if bellek else
                        "başarısız: " + (cikti.strip().splitlines() or ["?"])[-1][:200]))
    a.cikti.mkdir(parents=True, exist_ok=True)
    (a.cikti / "ayar.json").write_text(json.dumps({"secilen": secilen, "denemeler": denemeler, "baglam": baglam},
                                                  ensure_ascii=False, indent=1), encoding="utf-8")
    if secilen is None:
        _g("Hiçbir ayar çalışmadı; ayrıntı ayar.json'da.")
        return 1
    _g(f"Seçilen ayar ayar.json'a yazıldı: {secilen['boy']}, yığın {secilen['yigin']} × birikim {secilen['birikim']}.")
    return 0


def _egit_ayarli(geri: list[str]) -> int:
    import json

    ap = argparse.ArgumentParser(prog="python -m dal.kodmodel egit-ayarli")
    ap.add_argument("--veri", required=True)
    ap.add_argument("--bolucu", required=True)
    ap.add_argument("--cikti", required=True)
    ap.add_argument("--tur", default="1")
    ap.add_argument("--devam", action="store_true")
    a = ap.parse_args(geri)
    ayar = json.loads((Path(a.cikti) / "ayar.json").read_text(encoding="utf-8"))
    s = ayar["secilen"]
    if not s:
        raise SystemExit("ayar.json'da çalışan bir ayar yok; önce: python -m dal.kodmodel ayar")
    from dal.onegitim.egit import main as egit

    arg = ["--veri", a.veri, "--bolucu", a.bolucu, "--cikti", a.cikti, "--boy", s["boy"], "--baglam",
           str(ayar.get("baglam", BAGLAM)), "--yigin", str(s["yigin"]), "--birikim", str(s["birikim"]), "--tur", a.tur]
    return egit(arg + (["--devam"] if a.devam else []))


if __name__ == "__main__":
    sys.exit(main())
