"""python -m dal.donanim  —  Dal bilmediği bir taklit cihazı çoklu şemayla keşfeder.

Gerçek donanım olmadan, bir taklit cihaz üzerinde keşif aklını gösterir: cihazın kanallarını okur,
her sensör için birçok aday açıklama (hipotez) tutar, adayların en çok ayrıştığı testi seçer, gerçek
cihazdan okuyup yanlış şemaları eler. Sonunda her etkiyi türüyle (ikili/oranlı/ters) çıkarır ve gizli
gerçekle karşılaştırıp doğruluğu yazar. Son bölüm birikimi ölçer: benzer cihazlar, önceki keşfin bilgisiyle
kaç denemede çözülüyor, bilgisiz keşifle yan yana.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: donanim.olcum, donanim.sema, donanim.taklit, donanim.taklit_zor,
        donanim.tasiyici
    Kullananlar: —
"""

from __future__ import annotations

import sys
from typing import cast

from dal.donanim.olcum import olc
from dal.donanim.sema import semayla_kesfet
from dal.donanim.taklit import mandal_cihaz, ornek_cihaz
from dal.donanim.taklit_zor import oda_cihazi

_TUR = {"ikili": "açık/kapalı", "oranli": "oranlı (değeri izler)", "ters": "ters (kapalıyken yanar)",
        "olcekli": "kendi ölçeğinde orantılı", "esik": "eşikte değişiyor", "artan": "artırıyor",
        "azalan": "azaltıyor", "degisiyor": "değiştiriyor, biçimi belli değil"}


_TESHIS = {
    "adb_yok": ("ADB bulunamadı.", ["Android platform araçlarını (SDK Platform-Tools for Windows) indir.",
                                    "Zip'i C:\\platform-tools klasörüne aç; Arboris orayı kendisi bulur."]),
    "cihaz_yok": ("ADB çalışıyor ama hiçbir cihaz görünmüyor.",
                  ["Telefonda Ayarlar > Geliştirici seçenekleri > USB hata ayıklama açık olsun.",
                   "Samsung için 'Samsung USB Driver for Mobile Phones' kurulu olsun.",
                   "Kablo veri taşısın (yalnızca şarj kablosu olmaz); başka kablo/giriş dene.",
                   "Telefonun kilidini aç; USB modunu 'Dosya aktarımı' yap."]),
    "izin_yok": ("Telefon görünüyor ama bu bilgisayara izin verilmemiş.",
                 ["Telefonun ekranındaki 'USB hata ayıklamaya izin verilsin mi?' penceresinde",
                  "'Bu bilgisayara her zaman izin ver'i işaretleyip İzin ver'e bas."]),
    "cevrimdisi": ("Telefon görünüyor ama çevrimdışı.", ["Kabloyu çıkarıp tak, kilidi aç, yeniden dene."]),
    "hata": ("ADB hata verdi.", ["Kabloyu çıkarıp tak, kilidi aç, yeniden dene."]),
    "tamam": ("Cihaz hazır: Arboris'te Donanım > Gerçek cihaz > Cihazları tara.", []),
}


def adb_kontrol() -> int:
    """Telefon görünüyor mu, görünmüyorsa neden? (kısayol: 17-ADB-Kontrol.cmd)"""
    from dal.donanim.tasiyici import adb_teshis

    te = adb_teshis()
    baslik, adimlar = _TESHIS.get(str(te["kod"]), ("?", []))
    print("ADB kontrolü")
    print("=" * 40)
    if te.get("adb"):
        print(f"Kullanılan ADB: {te['adb']}")
    for g in cast("list[dict[str, str]]", te.get("gorulen") or []):
        print(f"Görülen cihaz: {g['model']}  ({g['seri']}, durum: {g['durum']})")
    if te.get("ayrinti"):
        print(f"Ayrıntı: {te['ayrinti']}")
    print()
    print(baslik)
    for i, a in enumerate(adimlar, start=1):
        print(f"  {i}. {a}")
    if te["kod"] == "adb_yok":
        print("\nAradığım yerler:")
        for a in cast("list[str]", te.get("aranan") or []):
            print(f"  {a}")
    return 0 if te["kod"] == "tamam" else 1


def main(argv: list[str] | None = None) -> int:
    if argv and argv[0] == "adb":
        return adb_kontrol()
    c = ornek_cihaz()
    bilgiler = c.kanallar()
    print("Cihaz tanıtıyor (anlamları bilinmiyor):")
    for k in bilgiler:
        yon = "oku/yaz" if k.okunur and k.yazilir else "yaz" if k.yazilir else "oku"
        print(f"  {k.ad}: {yon}, aralık {k.alt}–{k.ust}")

    yazilir = [k.ad for k in bilgiler if k.yazilir]
    aday_say = 1 + len(yazilir) * 3  # sabit + (kanal × ikili/oranlı/ters)
    print(f"\nHer sensör için {aday_say} aday açıklama kuruyorum, ayrıştıkları yeri sınıyorum "
          f"(durgun hâli oku → en bölücü testi seç → yanlış şemayı ele → geri al)…\n")

    r = semayla_kesfet(c)
    print(f"{len(r.testler)} test yaptım: " + ", ".join(f"{k}={v}" for k, v in r.testler) + "\n")
    for kaynak, s, tur in r.etkiler():
        print(f"  {kaynak} → {s}: {_TUR.get(tur, tur)}")
    for s in r.belirsiz():
        print(f"  {s}: belirsiz, şemalar hâlâ ayrışıyor ({len(r.sema[s])} aday)")
    for s in r.aciklanamayan():
        print(f"  {s}: açıklayamadım (bildiğim türlerin dışında)")

    gercek = c.gercek_baglantilar()
    dogru = set(r.etkiler()) & gercek
    n = len(gercek)
    print(f"\nDoğruluk: {len(dogru) / n:.0%}  (tür dahil doğru: {len(dogru)}/{n}, "
          f"belirsiz: {len(r.belirsiz())}, yanlış: {len(set(r.etkiler()) - gercek)})")

    # Güvenlik: geri alınamaz bir kanalı olan cihaz. Keşif eski hâline döndüremediğini görüp işaretlemeli.
    print("\n— Güvenlik —")
    m = mandal_cihaz()
    rs = semayla_kesfet(m)  # serbest: sürer ama geri alamadığını fark eder
    for kaynak, s, tur in rs.etkiler():
        uyari = "  ⚠ geri alınamaz (sürünce eski hâline dönmedi)" if kaynak in rs.geri_alinamaz else ""
        print(f"  serbest: {kaynak} → {s} ({_TUR.get(tur, tur)}){uyari}")
    rd = semayla_kesfet(mandal_cihaz(), guven="dikkatli", izin=lambda k: k == "p1")
    print(f"  dikkatli: yalnızca izin verilen kanalı sürdüm; sürmediğim: {', '.join(rd.izin_yok) or '—'}; "
          f"belirsiz kalan: {', '.join(rd.belirsiz()) or '—'}")
    ro = semayla_kesfet(mandal_cihaz(), guven="salt_okur")
    print(f"  salt-okur: hiçbir kanala yazmadım ({len(ro.testler)} test); yalnızca gözledim.")
    gercege_yakin()
    birikim()
    return 0


def gercege_yakin() -> None:
    """Gürültülü, ölçeği farklı, kendiliğinden oynayan sensörler: yalnızca kanıtlanan etki söylenir."""
    print("\n— Gerçeğe yakın cihaz —")
    c = oda_cihazi()
    r = semayla_kesfet(c)
    for kaynak, s, tur in r.etkiler():
        k = r.kanit(kaynak, s)
        dayanak = "" if k is None else (
            f"; {k.deger} yazınca {k.once:g} → {k.sonra:g}, {k.deneme} gerçek denemenin hepsinde, "
            f"{k.bos} boş denemenin hiçbirinde")
        print(f"  {kaynak} → {s}: {_TUR.get(tur, tur)}{dayanak}")
    for s, hs in r.sema.items():
        if len(hs) == 1 and hs[0].sabit():
            print(f"  {s}: sabit ({c.oku(s)})")
    for s in r.belirsiz():
        neden = ", kendiliğinden oynuyor; hiçbir kanala bağlayamadım" if s in r.oynayan else ""
        print(f"  {s}: belirsiz{neden}")
    gercek = c.gercek_etkiler()
    bulunan = {(k, s) for k, s, _ in r.etkiler()}
    print(f"  Gizli gerçeğe göre: {len(bulunan & gercek)}/{len(gercek)} etki bulundu, "
          f"uydurulan {len(bulunan - gercek)}.")


def birikim() -> None:
    """Birikim ölçümü: her cihaz bir kez bilgisiz, bir kez önceki keşiflerin bilgisiyle çözülür."""
    print("\n— Birikim —")
    print("Aynı cihaz iki kez çözülüyor: bilgisiz (ilk kez görüyormuş gibi) ve önceki keşiflerin "
          "bilgisiyle.\n")
    print(f"  {'cihaz':<22}{'bilgisiz':>18}{'biriktirerek':>22}")
    for r in olc():
        a, b = r.bilgisiz, r.biriktirerek
        sol = f"{a.test} test, {a.dogru}/{a.toplam}"
        sag = f"{b.test} test, {b.dogru}/{b.toplam}" + (f" +{b.onbilgiden}" if b.onbilgiden else "")
        print(f"  {r.cihaz:<22}{sol:>18}{sag:>22}")
        if r.kaynak:
            print(f"      önbilgi: “{r.kaynak}” (benzerlik {r.benzerlik:.0%}); "
                  f"burada doğrulanan önceki şema: {len(r.tuttu)} sensör"
                  + (f"; çürüyen ve yeniden öğrenilen: {', '.join(r.tutmadi)}" if r.tutmadi else ""))
        if a.geri_alinamaz or b.geri_alinamaz or r.kacinilan:
            print(f"      geri alınamaz değişiklik: bilgisiz {a.geri_alinamaz}, "
                  f"biriktirerek {b.geri_alinamaz}"
                  + (f" (dokunmadı: {', '.join(r.kacinilan)})" if r.kacinilan else ""))
    print("\n  x/y: türüyle doğru çözülen etki / gerçek etki.  "
          "+n: burada denenmedi, önceki cihazdan doğru biliniyor.")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
