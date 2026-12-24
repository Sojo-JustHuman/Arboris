"""Kullanıcının adlandırdığı, artıp azalan değerler: adlar koddan değil tariften çıkar."""

from __future__ import annotations

import random

import pytest

from dal.dil.sohbet import Dal
from dal.kod.etkilesim import Calisan
from dal.kod.etkilesim_deger import ayni_ad, kokler
from dal.kod.etkilesim_oku import tariften


def oyna(tarif: str, *cevaplar: str) -> tuple[list[str], bool]:
    s = tariften(tarif)
    assert s.program is not None, s.neden
    c = Calisan(s.program, random.Random(1))
    out = list(c.baslat())
    for x in cevaplar:
        out += c.devam(x)
    return out, c.bitti


@pytest.mark.parametrize(("tarif", "cevaplar", "yazilan"), [
    ("Bütçem 1000 olsun. Bana harcamamı sor. Bütçemi harcamam kadar azalt. Bütçemi yaz. "
     'Bütçem biterse "para bitti" yaz ve bitir.', ["400", "700"],
     ["Bütçem: 600", "Bütçem: -100", "para bitti"]),
    ("stok 20 adet olsun kaç tane satıldığını sor stoktan o kadar düş kalan stoku yaz "
     "stok 5'in altına düşerse "
     "sipariş ver yaz ve bitir", ["15", "1"], ["Stok: 5", "Stok: 4", "sipariş ver"]),
    ('Su 0 olsun. İçtiğim bardak sayısını sor. Suyu o kadar artır. Su 8 olursa "tamam" '
     'yaz ve bitir.', ["5", "4"], ["tamam"]),
    ("asansörün katı 0 olsun, yukarı mı aşağı mı diye sor, yukarı dersem katı 1 artır, "
     "aşağı dersem katı 1 azalt, "
     "katı yaz, dur dersem bitir", ["yukarı", "aşağı", "dur"], ["Asansörün katı: 1", "Asansörün katı: 0"]),
    ("paketim 10 olsun kaç gb kullandığımı sor paketimden o kadar düş paketim 2'den az kalırsa azaldı yaz "
     "paketim biterse bitti yaz ve bitir", ["9", "1"], ["azaldı", "azaldı", "bitti"]),
    ("harçlığım 200 lira olsun ne kadar harcadığımı sor harçlığımdan düş harçlığımı yaz "
     "harçlığım bitince bitti yaz ve bitir",
     ["50", "150"], ["Harçlığım: 150", "Harçlığım: 0", "bitti"]),
    ("kilom 80 olsun, kaç kilo verdiğimi sor, kilomu o kadar azalt, kilomu yaz, 70'in "
     "altına inersem bravo yaz ve bitir",
     ["5", "6"], ["Kilo: 75", "Kilo: 69", "bravo"]),
])
def test_deger_degisir(tarif: str, cevaplar: list[str], yazilan: list[str]) -> None:
    assert oyna(tarif, *cevaplar) == (yazilan, True)


def test_ayni_adin_iki_sahibi() -> None:
    out, bitti = oyna("canım 10, canavarın canı 20 olsun. Bana vur ya da kaç iste. vur "
                      "dersem canavarın canını 10 azalt ve canımı "
                      '4 azalt. Canımı yaz. canavarın canı biterse "kazandın" yaz ve '
                      'bitir. canım biterse "öldün" yaz ve bitir.',
                      "vur", "vur")
    assert bitti and out == ["Canım: 6", "Canım: 2", "kazandın"]


def test_ortak_is_son_dala_yazilmaz() -> None:
    """Noktasız tarifte her dalın ardından gelen yazma, son koşulun içinde kalmaz."""
    out, _ = oyna("gün 1 olsun param 50 olsun bana çalış ya da dinlen iste çalış dersem "
                  "paramı 20 artır dinlen dersem paramı 10 "
                  "azalt günü 1 artır günü ve paramı yaz gün 7 olursa bitti yaz ve bitir", "çalış", "dinlen")
    assert out == ["Gün: 2 Param: 70", "Gün: 3 Param: 60"]


def test_baslangici_soylenmeyen_deger_uydurulmaz() -> None:
    s = tariften("tahminimi sor moralimi 5 azalt moralimi yaz")
    assert s.program is None and "başta kaç" in s.neden


def test_ne_kadar_soylenmezse_uydurulmaz() -> None:
    s = tariften("param 50 olsun adımı sor paramdan düş paramı yaz")
    assert s.program is None and "ne kadar" in s.neden


def test_yerine_sozunun_sonundaki_is_atilmaz() -> None:
    d = Dal()
    d.soyle("bir uygulama yap")
    assert "```python" in d.soyle("Adımı sor ve adımı yaz.").metin
    y = d.soyle("adımı sor ve adımı yaz yerine yaşımı sor ve yaşımı yaz").metin
    assert "yazarım: “Yaşın:” cevabın" in y or "yaşın" in y.lower()


def test_yavas_degisen_deger_de_biter() -> None:
    s = tariften("borç 1000 olsun borcu 5 azalt borcu yaz borç bitene kadar devam et")
    assert s.program is not None, s.neden


@pytest.mark.parametrize(("bir", "iki", "ayni"), [
    ("canım", "canimdan", True), ("sağlığı", "sagligini", True), ("altın", "altinda", True),
    ("param", "parti", False),
    ("canım", "canavar", False), ("su", "suyu", True)])
def test_ekli_ad(bir: str, iki: str, ayni: bool) -> None:
    assert ayni_ad(iki, tuple(kokler(bir))) is ayni


def test_sohbetten_kurulur_ve_anlatilir(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("DAL_EV", str(tmp_path))
    d = Dal()
    d.soyle("bir uygulama yap")
    y = d.soyle("Üyelik ücreti 200 olsun. Yaşımı sor. 18'den küçükse ücreti 50 azalt. Ücreti yaz.").metin
    assert "üyelik ücreti 200 ile başlar" in y and "üyelik ücreti 50 azalır" in y and "```python" in y
