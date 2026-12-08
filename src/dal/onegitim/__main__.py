"""``python -m dal.onegitim {kodla, egit, ayar, egit-ayarli, uret, anlama, deney, kur, yokla, soz} …``

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.anlayicilar, onegitim.anlama, onegitim.ayarli, onegitim.deney,
        onegitim.egit, onegitim.kodla, onegitim.soz, onegitim.uret, onegitim.yokla
    Kullananlar: —
"""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    komutlar = {"kodla", "egit", "ayar", "egit-ayarli", "uret", "anlama", "deney", "kur", "yokla", "soz"}
    if not argv or argv[0] not in komutlar:
        print("kullanım: python -m dal.onegitim {" + "|".join(sorted(komutlar)) + "} …  (ayrıntı: <komut> --help)")
        return 2
    komut, geri = argv[0], argv[1:]
    if komut in ("ayar", "egit-ayarli"):
        from dal.onegitim.ayarli import ayar, egit_ayarli

        return ayar(geri) if komut == "ayar" else egit_ayarli(geri)
    if komut == "kodla":
        from dal.onegitim.kodla import kodla

        ap = argparse.ArgumentParser(prog="python -m dal.onegitim kodla")
        ap.add_argument("derlem")
        ap.add_argument("--bolucu", required=True)
        ap.add_argument("--boyut", type=int, default=16_000)
        ap.add_argument("--cikti", required=True)
        ap.add_argument("--isci", type=int, default=None)
        a = ap.parse_args(geri)
        kodla(a.derlem, a.bolucu, a.cikti, boyut=a.boyut, isci=a.isci)
        return 0
    if komut == "soz":
        from dal.onegitim.soz import main as soz

        return soz(geri)
    if komut == "yokla":
        from dal.onegitim.yokla import main as yokla

        return yokla(geri)
    if komut == "kur":
        from dal.dil.anlayicilar import kur, varsayilan_klasor

        ap = argparse.ArgumentParser(prog="python -m dal.onegitim kur",
                                     description="deneyde seçilen uzlaşma modellerini Dal'ın anlama klasörüne kurar")
        ap.add_argument("--klasor", default=None, help="deney klasörü (deney komutunun --klasor'u)")
        ap.add_argument("--soz", default=None, help="eğitilmiş söz modeli (.dalm); Dal'ın söz klasörüne kurulur")
        ap.add_argument("--hedef", default=None, help=f"kurulum klasörü (varsayılan: {varsayilan_klasor()})")
        ap.add_argument("--tur", default="onegitimli", help="hangi türün modelleri (varsayılan: onegitimli)")
        a = ap.parse_args(geri)
        if a.soz:
            from dal.dil.anlayicilar import soz_kur

            yer = soz_kur(a.soz)
            print(f"söz modeli kuruldu → {yer}\nDal artık cevaplarını onunla yazar: python -m dal.dil")
            if not a.klasor:
                return 0
        if not a.klasor:
            ap.error("--klasor ya da --soz gerekli")
        bilgi = kur(a.klasor, a.hedef, a.tur)
        hedef = a.hedef or varsayilan_klasor()
        print(f"kuruldu: {len(bilgi['modeller'])} model (öğrenme oranı {bilgi['ogrenme_orani']:g}) → {hedef}")
        for ad in bilgi["modeller"]:
            print(f"  {ad}")
        print("Dal artık bunları kendiliğinden kullanır: python -m dal.dil")
        return 0
    if komut == "deney":
        from dal.onegitim.deney import main as deney

        return deney(geri)
    if komut == "anlama":
        from dal.onegitim.anlama import main as anlama

        return anlama(geri)
    if komut == "egit":
        from dal.onegitim.egit import main as egit

        return egit(geri)
    from dal.onegitim.uret import main as uret

    return uret(geri)


if __name__ == "__main__":
    sys.exit(main())
