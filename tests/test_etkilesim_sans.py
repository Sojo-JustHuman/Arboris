"""Şansa bağlı tarifler: her sonuç söylendiği sıklıkta çıkmalı, sohbette de gerçek Python'da da."""

from __future__ import annotations

import builtins
import contextlib
import io
import random
from collections import Counter

import pytest

from dal.dil.sohbet import Dal
from dal.kod.etkilesim import Calisan
from dal.kod.etkilesim_oku import tariften

AVLAN = ("Ne yapacağımı sor. avlan dersem yüzde 40 ihtimalle avladın yaz, değilse kaçtı yaz. "
         "uyu dersem uyudun yaz.")
KAC = 1500

SANS = [
    ("yüzde 50 ihtimalle kazandın yaz, değilse kaybettin yaz", [], {"kazandın": .5, "kaybettin": .5}),
    ("yüzde 30 ihtimalle kazandın, değilse kaybettin yaz", [], {"kazandın": .3, "kaybettin": .7}),
    ("%20 ihtimalle altın yaz, %30 ihtimalle gümüş yaz, kalan ihtimalle taş yaz", [],
     {"altın": .2, "gümüş": .3, "taş": .5}),
    ("yüzde 70 elma, yüzde 20 armut, yüzde 10 muz yaz", [], {"elma": .7, "armut": .2, "muz": .1}),
    ("üçte bir ihtimalle bravo yaz", [], {"bravo": 1 / 3, "": 2 / 3}),
    ("Yüzde 50 ihtimalle A yaz. Yüzde 50 ihtimalle B yaz.", [], {"A": .5, "B": .5}),
    ("Yüzde 20 ihtimalle A yaz. Yüzde 30 ihtimalle B yaz.", [], {"A": .14, "B": .24, "A|B": .06, "": .56}),
    (AVLAN, ["avlan"], {"avladın": .4, "kaçtı": .6}),
    (AVLAN, ["uyu"], {"uyudun": 1}),
    ("Param 50 olsun. Yüzde 40 ihtimalle paramı 20 artır, değilse paramı 10 azalt. Paramı yaz.", [],
     {"Param: 70": .4, "Param: 40": .6}),
    ("3 kere yüzde 50 ihtimalle tık yaz", [], {"": .125, "tık": .375, "tık|tık": .375, "tık|tık|tık": .125}),
    ("Adımı sor, elma, armut ve muzdan rastgele birini yaz", ["A"],
     {"elma": 1 / 3, "armut": 1 / 3, "muz": 1 / 3}),
    ("Çay, sıcak süt ya da sudan rastgele birini yaz", [], {"çay": 1 / 3, "sıcak süt": 1 / 3, "su": 1 / 3}),
    ("Kırmızı, mavi, açık yeşil renklerinden rastgele birini söyle", [],
     {"kırmızı": 1 / 3, "mavi": 1 / 3, "açık yeşil": 1 / 3}),
    ("1 ile 4 arasında rastgele bir sayı yaz", [], {"1": .25, "2": .25, "3": .25, "4": .25}),
]


def _uyar(sayim: Counter[str], beklenen: dict[str, float]) -> bool:
    n = sayim.total()
    return set(sayim) == set(beklenen) and all(abs(sayim[a] / n - p) < .05 for a, p in beklenen.items())


@pytest.mark.parametrize(("tarif", "cevaplar", "beklenen"), SANS)
def test_sonuclar_soylenen_siklikta_cikar(tarif: str, cevaplar: list[str], beklenen: dict[str, float],
                                          monkeypatch: pytest.MonkeyPatch) -> None:
    s = tariften(tarif)
    assert s.program is not None, (s.neden, s.bilinmeyen)
    sohbette: Counter[str] = Counter()
    for i in range(KAC):
        c = Calisan(s.program, random.Random(i * 7919 + 3))
        y = list(c.baslat())
        for x in cevaplar:
            y += c.devam(x)
        assert c.bitti
        sohbette["|".join(y)] += 1
    assert _uyar(sohbette, beklenen), sohbette

    pythonda: Counter[str] = Counter()
    derli = compile(s.kod, "tarif", "exec")
    random.seed(7)
    for _ in range(KAC):
        kalan = iter(cevaplar)
        monkeypatch.setattr(builtins, "input", lambda _="", k=kalan: next(k))
        with contextlib.redirect_stdout(io.StringIO()) as cikti:
            exec(derli, {})
        pythonda["|".join(cikti.getvalue().splitlines())] += 1
    assert _uyar(pythonda, beklenen), pythonda


@pytest.mark.parametrize(("tarif", "neden"), [
    ("yüzde 20 ihtimalle A yaz, yüzde 30 ihtimalle B yaz", "Kalanında ne olacağını"),
    ("yüzde 80 ihtimalle A yaz, yüzde 30 ihtimalle B yaz", "yüzde 100'ü geçemez"),
    ("yüzde 120 ihtimalle A yaz", "en çok yüzde 100"),
    ("yüzde 0 ihtimalle A yaz", "0'dan büyük"),
    ("Hava yüzde 40 ihtimalle bozacak mı bilmiyorum yaz", "ihtimali başa al"),
    ("Ne yapayım diye sor. avlan dersem yüzde 40 ihtimalle avladın yaz. Değilse kaçtı yaz.", "aynı cümlede"),
    ("Kullanıcı taş, kağıt, makastan birini yazsın", ""),
    ("Fiyatı sor, yüzde 20 indirimlisini yaz", "")])
def test_belirsiz_ihtimal_uydurulmaz(tarif: str, neden: str) -> None:
    s = tariften(tarif)
    assert s.program is None and neden in s.neden and (s.neden or s.bilinmeyen)


def test_sohbet_paylari_sayi_degil_ihtimal_diye_anlatir() -> None:
    y = Dal().soyle(AVLAN).metin
    assert "yüzde 40 ihtimalle:" in y and "kalan yüzde 60 ihtimalle:" in y and "sans ≤" not in y
    assert "elma (yüzde 70)" in Dal().soyle("yüzde 70 elma, yüzde 30 armut yaz").metin


@pytest.mark.parametrize("soz", ["yüzde 50 ihtimalle yağmur yağarsa ne olur?", "rastgele bir şey söyle"])
def test_ihtimalden_soz_etmek_tarif_degildir(soz: str) -> None:
    d = Dal()
    d.soyle(soz)
    assert d.etkilesim is None
