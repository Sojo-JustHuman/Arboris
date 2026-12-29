"""python -m dal.kod [görev adı]  —  Dal Python'u keşfeder, görevleri çözer ve açıklar.

    python -m dal.kod atlas [--yeniden] [--derlem KLASÖR]   Python atlasını kurar, P1 sınavını çalıştırır;
                                                           derlem verilirse gerçek koddaki kapsamayı ölçer
    python -m dal.kod cumle [--ayrinti]                    örnek verilmeden cümleden program yazma sınavı
    python -m dal.kod acikla DOSYA.py                      bir Python dosyasını satır satır açıklar
    python -m dal.kod harita [AD]                          bir parça ne yapar, kim kullanır, kim sınar

Görev adı verilmezse bütün görevler çözülür ve bir özet yazılır; verilirse o görevin ayrıntılı
açıklaması da yazılır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.birikim, kod.acikla, kod.amac_ogren, kod.atlas, kod.cozucu,
        kod.cumle_sinavi, kod.diller, kod.gorev, kod.gozlem, kod.k0, kod.kapsama, kod.kesif,
        kod.kod_haritasi_cevap, kod.kollu, kod.ogretim, kod.olcum, kod.taslar
    Kullananlar: —
"""

from __future__ import annotations

import sys

from dal.kod.cozucu import coz
from dal.kod.diller import python
from dal.kod.gorev import GOREVLER
from dal.kod.kesif import kesfet


def _atlas(args: list[str]) -> int:
    import time
    from pathlib import Path

    from dal.kod import acikla
    from dal.kod.atlas import katalog, kaydet, kesfet

    if "--yeniden" in args or not acikla.ATLAS_YOLU.exists():
        t = time.time()
        a = kesfet(katalog(), gunluk=print)
        kaydet(a, acikla.ATLAS_YOLU)
        acikla._ATLAS = a
        print(f"Atlas kuruldu: {len(a)} yapı, {sum(k.yoklama for k in a.values()):,} yoklama, "
              f"{time.time() - t:.0f} sn → {acikla.ATLAS_YOLU}")
    a = acikla.atlas()
    tur = {t: sum(1 for k in a.values() if k.tur == t) for t in ("hazır", "metot", "işleç")}
    print(f"Atlasta {len(a)} yapı: {tur['hazır']} hazır fonksiyon, {tur['metot']} metot, {tur['işleç']} işleç; "
          f"{sum(1 for k in a.values() if k.hatalar)} tanesinde hata gözlendi, "
          f"{sum(1 for k in a.values() if k.degistirir)} tanesi yerinde değiştiriyor.")
    s = acikla.sinav(a)
    print(f"\nP1 sınavı ({s['soru']} fonksiyon): kapsama %{100 * float(s['kapsama']):.1f} (ölçüt ≥ %95), "
          f"risk yakalama %{100 * float(s['risk_yakalama']):.1f} (ölçüt ≥ %90), fazla uyarı {s['fazla_uyari']}.")
    if s["kacan"]:
        print("Kaçırılanlar: " + ", ".join(s["kacan"]))  # type: ignore[arg-type]
    if "--derlem" in args:
        from dal.kod.kapsama import olc, rapor

        yol = Path(args[args.index("--derlem") + 1])
        print("\nGerçek kodda kapsama (derlemden):")
        print(rapor(olc(yol, a)))
    return 0


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if args[:1] == ["atlas"]:
        return _atlas(args[1:])
    if args[:1] == ["birikim"]:
        return _birikim()
    if args[:1] == ["k0"]:
        return _k0("--ders" in args)
    if args[:1] == ["olcum"]:
        from dal.kod.olcum import olc, rapor

        ayrinti = "--ayrinti" in args
        sonuclar = olc(lambda s: print(f"{s.durum:10} {s.ad}" + (f"\n{s.kod}" if s.kod else "")) if ayrinti else None)
        print(rapor(sonuclar))
        return 0
    if args[:1] == ["cumle"]:
        from dal.kod import cumle_sinavi

        s = cumle_sinavi.olc()
        for x in s if "--ayrinti" in args else ():
            if x.durum == "yanlış":
                print(f"✗ {x.ad}\n{x.kod}")
        print(cumle_sinavi.rapor(s))
        return 0
    if args[:1] == ["harita"]:
        from dal.kod import kod_haritasi_cevap

        return kod_haritasi_cevap.main(args[1:])
    if args[:1] == ["ogren"]:
        from dal.kod import gozlem

        return gozlem.main(args[1:])
    if args[:1] == ["amac-ogren"]:
        from dal.kod import amac_ogren

        return amac_ogren.main(args[1:])
    if args[:1] == ["kollar"]:
        return _kollar(int(args[1]) if len(args) > 1 else None)
    if args[:1] == ["acikla"] and len(args) == 2:
        from pathlib import Path

        from dal.kod.acikla import kodu_acikla

        print(kodu_acikla(Path(args[1]).read_text(encoding="utf-8")).metin)
        return 0
    dil = python()
    k = kesfet(dil)
    print(f"Keşif: Python'un {len(dil.eylemler)} eyleminden {len(k.anlamlar)}'inin anlamını {k.deneme} denemede buldum.")
    secilen = [g for g in GOREVLER if not args or g.ad in args]
    if args and not secilen:
        print("Böyle bir görev yok. Görevler: " + ", ".join(g.ad for g in GOREVLER))
        return 1
    cozulen = 0
    for g in secilen:
        c = coz(g, dil, k.anlamlar)
        cozulen += c.bulundu and c.dogrulandi
        durum = "çözdüm" if c.bulundu and c.dogrulandi else "çözemedim"
        print(f"- {g.ad}: {durum} ({c.deneme:,} aday, {c.saniye:.1f} sn){' — belirsiz' if c.belirsiz else ''}")
        if args:
            print()
            print(c.aciklama)
            print()
    print(f"Toplam: {cozulen}/{len(secilen)} görev çözüldü ve gerçek Python'da doğrulandı.")
    return 0


def _birikim() -> int:
    """Birikim ölçüsü: aynı görev sırası iki kez çözülür; sıfırdan ve önceki çözümleri parça olarak kullanarak."""
    from dal.core.birikim import Birikim
    from dal.kod.gorev import BIRIKIM_GOREVLERI

    dil = python()
    k = kesfet(dil)
    sira = [*GOREVLER, *BIRIKIM_GOREVLERI]
    kp = Birikim()
    print(f"{'görev':<30}{'sıfırdan':>14}{'birikimli':>14}  kullanılan parçalar")
    top = [0, 0]
    coz_say = [0, 0]
    for g in sira:
        a = coz(g, dil, k.anlamlar)
        b = coz(g, dil, k.anlamlar, birikim=kp)
        for i, c in enumerate((a, b)):
            top[i] += c.deneme
            coz_say[i] += c.bulundu and c.dogrulandi

        def hucre(c: object) -> str:
            return f"{c.deneme:,}" + ("" if c.bulundu and c.dogrulandi else " ✗")  # type: ignore[attr-defined]

        print(f"{g.ad:<30}{hucre(a):>14}{hucre(b):>14}  {', '.join(b.kullanilan_parcalar)}")
    print(f"{'TOPLAM':<30}{top[0]:>14,}{top[1]:>14,}")
    print(f"Çözülen: sıfırdan {coz_say[0]}/{len(sira)}, birikimli {coz_say[1]}/{len(sira)} (✗: çözülemedi).")
    return 0


def _kollar(dusunen: int | None) -> int:
    """Büyük karışık görev seti: sırayla tek kol, basit beyinli kollar, akıllı beyinli kollar."""
    import time

    from dal.core.birikim import Birikim
    from dal.kod.gorev import buyuk_gorev_seti
    from dal.kod.kollu import kollu_coz

    dil = python()
    anlam = kesfet(dil).anlamlar
    sira = buyuk_gorev_seti()
    print(f"{len(sira)} görev (karışık sıra: birleşikler ve çözülemeyenler önce).")
    t = time.perf_counter()
    b1 = Birikim()
    sirali_cozulen = sum(1 for g in sira if (c := coz(g, dil, anlam, birikim=b1)).bulundu and c.dogrulandi)
    print(f"- Sırayla, tek kol: {sirali_cozulen}/{len(sira)} görev, {time.perf_counter() - t:.1f} sn")
    # karşılaştırma için en iyi durum: sırayı bilen biri parçaları önce verirse
    from dal.kod.gorev import BIRIKIM_GOREVLERI, COZULEMEZ, EK_BIRLESIK

    t = time.perf_counter()
    b0 = Birikim()
    iyi = [*GOREVLER, *BIRIKIM_GOREVLERI, *EK_BIRLESIK, *COZULEMEZ]
    iyi_cozulen = sum(1 for g in iyi if (c := coz(g, dil, anlam, birikim=b0)).bulundu and c.dogrulandi)
    print(f"- Sırayla, tek kol, en iyi sıra (parçalar önce; sırayı bilen biri vermiş gibi): {iyi_cozulen}/{len(iyi)} "
          f"görev, {time.perf_counter() - t:.1f} sn")
    for ad, akilli in (("basit beyin", False), ("akıllı beyin", True)):
        t = time.perf_counter()
        beyin, kayit = kollu_coz(sira, dil, anlam, Birikim(), dusunen=dusunen, akilli=akilli)
        sure = time.perf_counter() - t
        bitenler = sorted(k.bitis for k in kayit.values() if k.sonuc is not None and k.sonuc.dogrulandi)
        ort = sum(bitenler) / len(bitenler) if bitenler else 0.0
        yari = bitenler[len(bitenler) // 2] if bitenler else 0.0
        print(f"- Kollar, {ad}: {len(bitenler)}/{len(sira)} görev, {sure:.1f} sn; bir görevin çözülmesi "
              f"ortalama {ort:.1f} sn, görevlerin yarısı {yari:.1f} sn'de bitti")
        print(f"  {beyin.ozet()}")
        sorunlu = [f"{k.ad} ({k.hal}{': ' + k.not_ if k.hal == 'hata' else ''})" for k in kayit.values()
                   if not (k.sonuc is not None and k.sonuc.dogrulandi)]
        print("  Çözülemeyenler: " + ", ".join(sorunlu))
        if akilli:
            print("  Örnek kararlar (neden önce bu kol düşündü):")
            for k in beyin.kararlar[:: max(1, len(beyin.kararlar) // 8)][:8]:
                print(f"  · {k.zaman:5.2f} sn  {k.kol}: {k.neden}")
    return 0


def _k0(ders: bool) -> int:
    """K0 sınavı: örneksiz cümlelerden program. ``--ders``: önce temel kavramlar (geçici hafızaya) öğretilir."""
    from dal.core.birikim import Birikim
    from dal.kod.acikla import atlas
    from dal.kod.k0 import ders_ver, rapor, sinav
    from dal.kod.ogretim import Ogretim
    from dal.kod.taslar import taslari_ekle

    og = Ogretim(Birikim(), taslar=False)
    print(f"Yapı taşları: atlastan {taslari_ekle(og.birikim, atlas())} taş (Python'un hazır yapıları).")
    if ders:
        ogrenilen = ders_ver(og)
        print(f"Dersler: {sum(o for _, o in ogrenilen)}/{len(ogrenilen)} kavram öğrenildi"
              + (" (öğrenilemeyen: " + ", ".join(a for a, o in ogrenilen if not o) + ")"
                 if not all(o for _, o in ogrenilen) else ""))
    sonuclar = sinav(og)
    for s in sonuclar:
        print(f"{'✓' if s.gecti else '✗'} [{s.soru.grup}] {s.soru.cumle} — {s.not_}")
    print(rapor(sonuclar))
    return 0


if __name__ == "__main__":
    sys.exit(main())
