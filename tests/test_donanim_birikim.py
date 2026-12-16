"""Birikim: önceki keşif, benzer cihazı daha az denemeyle ve daha güvenli çözdürür; ama eleme hep
bu cihazdan okunanla yapılır, önbilgi yanıltırsa fark edilir."""

from __future__ import annotations

from dal.arayuz.dallar import anlam, etiket, kategori
from dal.core.store import BranchStore
from dal.donanim.dal import kesfet_ve_kaydet, onbilgi_bul
from dal.donanim.olcum import olc
from dal.donanim.sema import _kodlu_gruplar, semayla_kesfet
from dal.donanim.taklit import kutu_cihaz, mandal_cihaz, ornek_cihaz


def test_kodlu_gruplar_her_kanala_benzersiz_desen_verir() -> None:
    ks = [f"p{i}" for i in range(1, 9)]
    gruplar = _kodlu_gruplar(ks)
    assert len(gruplar) == 4  # 8 kanal için 4 ortak test
    desen = {k: tuple(k in g for g in gruplar) for k in ks}
    assert len(set(desen.values())) == len(ks) and all(any(d) for d in desen.values())


def test_bilgisiz_kesif_buyuk_cihazi_tam_cozer() -> None:
    for model in ("A", "A2", "B"):
        c = kutu_cihaz(model)
        r = semayla_kesfet(c)
        assert set(r.etkiler()) == c.gercek_baglantilar()
        assert r.aciklanamayan() == [] and r.geri_alinamaz == ["pk"]


def test_takilan_kanaldan_sonraki_testler_dogru_degerlendirilir() -> None:
    # pk mandalı sonda değil ortada takılsa bile sk "açıklanamadı"ya düşmemeli
    c = kutu_cihaz("B")
    r = semayla_kesfet(c)
    assert ("pk", "sk", "ikili") in r.etkiler()


def test_ayni_model_daha_az_testle_ve_dokunmadan() -> None:
    store = BranchStore()
    kesfet_ve_kaydet(kutu_cihaz("A"), store, "Kutu A")
    c = kutu_cihaz("A2")
    ob = onbilgi_bul(store, c)
    assert ob is not None and ob.cihaz == "Kutu A" and ob.benzerlik == 1.0 and "pk" in ob.kacin
    r = semayla_kesfet(c, onbilgi=ob)
    assert len(r.testler) <= 4  # bilgisizde 8
    assert r.geri_alinamaz == [] and r.kacinilan == ["pk"]  # mandala hiç dokunmadı
    assert not (set(r.etkiler()) - c.gercek_baglantilar())  # yanlış yok
    assert ("pk", "sk", "ikili") in r.onbilgiden()  # denemediğini önceki cihazdan bildiğini söyler
    assert r.tutmadi == []


def test_benzer_model_degisikligi_fark_edip_yeniden_ogrenir() -> None:
    store = BranchStore()
    kesfet_ve_kaydet(kutu_cihaz("A"), store, "Kutu A")
    c = kutu_cihaz("B")
    r = semayla_kesfet(c, onbilgi=onbilgi_bul(store, c))
    assert r.tutmadi == ["s5"]  # önceki şema burada çürüdü
    bulunan = set(r.etkiler())
    assert ("p5", "s5", "ters") in bulunan  # yeni kablolamayı buldu
    assert ("p8", "s8", "ikili") in bulunan  # tanımadığı yeni kanalı da
    assert not (bulunan - c.gercek_baglantilar())


def test_yaniltan_onbilgi_yanlis_dal_urettirmez() -> None:
    # A'nın kartını B'ye uygula ama B'nin kablolaması farklı: eleme cihazdan okunanla yapıldığı için
    # önceki şema yanlış bir etki olarak kaydedilmez
    store = BranchStore()
    kesfet_ve_kaydet(kutu_cihaz("A"), store, "Kutu A")
    c = kutu_cihaz("B")
    dallar = kesfet_ve_kaydet(c, store, "Kutu B")
    ciftler = {(b.knowledge["kaynak"], b.knowledge["hedef"], b.knowledge["iliski"]) for b in dallar}
    assert ciftler <= c.gercek_baglantilar()
    assert ("p4", "s5", "oranli") not in ciftler


def test_ikinci_birimin_karti_guvenlik_bilgisini_tasir() -> None:
    # A2'de pk'ye dokunulmadı; yine de B, A2'nin kartından gelse bile pk'den kaçınmalı
    store = BranchStore()
    kesfet_ve_kaydet(kutu_cihaz("A"), store, "Kutu A")
    kesfet_ve_kaydet(kutu_cihaz("A2"), store, "Kutu A2")
    kartlar = [b for b in store.region("donanim") if b.knowledge.get("tur") == "donanim_cihaz"]
    a2 = next(b for b in kartlar if b.knowledge["cihaz"] == "Kutu A2")
    assert a2.knowledge["kacinilan"] == ["pk"]
    ob = onbilgi_bul(store, kutu_cihaz("B"))
    assert ob is not None and "pk" in ob.kacin


def test_benzemeyen_cihaza_onbilgi_verilmez() -> None:
    store = BranchStore()
    kesfet_ve_kaydet(kutu_cihaz("A"), store, "Kutu A")
    assert onbilgi_bul(store, mandal_cihaz()) is None  # kanalları örtüşmüyor


def test_kimlik_karti_haritada_iki_dilde() -> None:
    store = BranchStore()
    kesfet_ve_kaydet(ornek_cihaz(), store, "örnek cihaz")
    kart = next(b for b in store.region("donanim") if b.knowledge.get("tur") == "donanim_cihaz")
    assert etiket(kart) == "örnek cihaz: kimlik kartı (7 kanal)"
    assert kategori(kart) == ("Donanımda keşfettikleri", "örnek cihaz")
    assert "Benzer bir cihazla" in anlam(store, kart, "tr")["cumle"]
    assert "similar device" in anlam(store, kart, "en")["cumle"]


def test_olcum_birikimi_sayiyla_gosterir() -> None:
    a, a2, b = olc()
    assert a.kaynak is None and a.biriktirerek.test == a.bilgisiz.test  # ilk cihazda bilgi yok
    for r in (a2, b):
        assert r.kaynak == "Kutu A"
        assert r.biriktirerek.test * 2 <= r.bilgisiz.test  # en az yarı yarıya az deneme
        assert r.biriktirerek.yanlis == 0 and r.bilgisiz.yanlis == 0
        assert r.bilgisiz.geri_alinamaz == 1 and r.biriktirerek.geri_alinamaz == 0
        # doğrulanan + önceki cihazdan bilinen = hepsi
        assert r.biriktirerek.dogru + r.biriktirerek.onbilgiden == r.biriktirerek.toplam
