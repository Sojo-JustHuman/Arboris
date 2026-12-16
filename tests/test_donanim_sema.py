"""Çoklu şema keşfi: aday hipotezler kurulur, ayrıştıkları test seçilir, yanlış şema elenir; tür bulunur."""

from __future__ import annotations

from dal.donanim.sema import Hipotez, SemaSonucu, semayla_kesfet, tahmin
from dal.donanim.taklit import KanalBilgi, basit_cihaz, ornek_cihaz


def test_tahmin_turlere_gore() -> None:
    sb = KanalBilgi("s", okunur=True, yazilir=False, alt=0, ust=255)
    assert tahmin(Hipotez(None, None), {"p": 9}, sb) == 0  # sabit
    assert tahmin(Hipotez("p", "ikili"), {"p": 9}, sb) == 255
    assert tahmin(Hipotez("p", "ikili"), {"p": 0}, sb) == 0
    assert tahmin(Hipotez("p", "oranli"), {"p": 40}, sb) == 40
    assert tahmin(Hipotez("p", "ters"), {"p": 0}, sb) == 255
    assert tahmin(Hipotez("p", "ters"), {"p": 9}, sb) == 0


def test_sema_turu_de_cozer_tuzaklari_eler() -> None:
    c = ornek_cihaz()
    r = semayla_kesfet(c)
    assert set(r.etkiler()) == c.gercek_baglantilar()  # kaynak, sensör VE tür doğru
    assert r.belirsiz() == [] and r.aciklanamayan() == []
    # yazılır kanallar (p1,p2,p3) sensör sayılmaz; s4 sabit tuzak etki vermez
    assert all(s in ("s1", "s2", "s3", "s4") for s in r.sema)
    assert r.sema["s4"] == [Hipotez(None, None)]


def test_az_denemeyle_cozer() -> None:
    c = ornek_cihaz()
    r = semayla_kesfet(c)
    # üç gerçek etki + tuzaklar, kanal başına bir bölücü test yeter: bütçeden (40) çok az
    assert len(r.testler) <= 4


def test_butce_sifir_belirsiz_birakir() -> None:
    c = basit_cihaz()
    r = semayla_kesfet(c, butce=0)  # hiç test yok: durgun hâl dışında eleme olmaz
    # s1 durgunken 0; sabit ve (p*, ikili/oranli) hâlâ ayakta -> belirsiz, uydurma etki yok
    assert "s1" in r.belirsiz() and r.etkiler() == []


def test_sonuc_siniflandirmasi() -> None:
    bos = SemaSonucu({"s1": [], "s2": [Hipotez("p", "ikili")],
                      "s3": [Hipotez(None, None), Hipotez("p", "ters")]})
    assert bos.aciklanamayan() == ["s1"]
    assert bos.etkiler() == [("p", "s2", "ikili")]
    assert bos.belirsiz() == ["s3"]


def test_kesif_cihazi_geri_birakir() -> None:
    c = ornek_cihaz()
    semayla_kesfet(c)
    assert all(c.oku(k) == 0 for k in ("p1", "p2", "p3"))


def test_iz_adaylarin_daralmasini_gosterir() -> None:
    r = semayla_kesfet(ornek_cihaz())
    assert r.iz[0]["adim"] == "başlangıç"
    assert all(n == 10 for n in r.iz[0]["kalan"].values())  # her sensör 10 adayla başlar
    assert r.iz[1]["adim"] == "durgun hâl"
    assert all(n == 1 for n in r.iz[-1]["kalan"].values())  # sonunda her sensör çözülür (tek aday)
    # her adımda aday sayısı artmaz (eleme tek yönlü)
    for i in range(1, len(r.iz)):
        onceki, sonra = r.iz[i - 1], r.iz[i]
        assert all(sonra["kalan"][s] <= onceki["kalan"][s] for s in sonra["kalan"])
