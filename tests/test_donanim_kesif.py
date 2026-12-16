"""Donanım keşfi (en basit döngü): taklit cihazdaki gerçek etkiyi bulur, tuzakları eler, geri alınır."""

from __future__ import annotations

import pytest

from dal.donanim import (
    GizliBaglanti,
    Kanal,
    KanalBilgi,
    TaklitCihaz,
    basit_cihaz,
    karsilastir,
    kesfet,
)


def test_taklit_cihaz_kanal_arayuzunu_uygular() -> None:
    c = basit_cihaz()
    assert isinstance(c, Kanal)
    assert {k.ad for k in c.kanallar()} == {"p1", "p2", "s1", "s2"}


def test_ikili_baglanti_davranisi() -> None:
    c = basit_cihaz()
    assert c.oku("s1") == 0  # p1 kapalıyken ışık yok
    c.yaz("p1", 10)
    assert c.oku("s1") == 255  # p1 açılınca ışık var (ikili)
    assert c.oku("s2") == 0  # kaynağı yok: tuzak sensör sabit
    c.yaz("p2", 200)
    assert c.oku("s1") == 255 and c.oku("s2") == 0  # p2 bir tuzak, hiçbir şeyi etkilemez
    with pytest.raises(ValueError):
        c.yaz("s1", 5)  # sensör yazılamaz


def test_kesfet_gercek_etkiyi_bulur_tuzaklari_eler() -> None:
    c = basit_cihaz()
    e = kesfet(c)
    assert len(e) == 1
    etki = e[0]
    assert etki.cift() == ("p1", "s1") and etki.deneme == 2
    assert etki.ornek == (63, 0, 255)
    k = karsilastir(e, c.gercek_etkiler())
    assert k["dogru"] == [("p1", "s1")] and k["kacirilan"] == [] and k["yanlis"] == []
    assert k["dogruluk"] == 1.0


def test_kesif_cihazi_geri_birakir() -> None:
    c = basit_cihaz()
    kesfet(c)
    assert c.oku("p1") == 0 and c.oku("p2") == 0  # keşif cihazı kalıcı değiştirmez


def test_oranli_ve_coklu_etki() -> None:
    kanallar = [
        KanalBilgi("a", okunur=False, yazilir=True),  # yazılır ama geri okunamaz (gerçekçi çıkış)
        KanalBilgi("b", okunur=True, yazilir=True),
        KanalBilgi("x", okunur=True, yazilir=False),
        KanalBilgi("y", okunur=True, yazilir=False),
    ]
    c = TaklitCihaz(kanallar, [GizliBaglanti("x", "a", "oranli"), GizliBaglanti("y", "b", "ikili")])
    e = kesfet(c)
    assert {x.cift() for x in e} == {("a", "x"), ("b", "y")}
    k = karsilastir(e, c.gercek_etkiler())
    assert k["dogruluk"] == 1.0 and k["yanlis"] == []
    xetki = next(x for x in e if x.sensor == "x")
    assert xetki.ornek[2] == 63  # oranlı: yazılan 63 sensöre yansıdı


def test_hicbir_etki_yoksa_bos_doner() -> None:
    kanallar = [KanalBilgi("p", okunur=False, yazilir=True), KanalBilgi("s", okunur=True, yazilir=False)]
    c = TaklitCihaz(kanallar, [])  # bağlantı yok
    e = kesfet(c)
    assert e == []
    assert karsilastir(e, c.gercek_etkiler())["dogruluk"] == 1.0  # doğru: etki yok, hiçbiri uydurulmadı
