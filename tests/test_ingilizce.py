from __future__ import annotations

from dal.dil import ingilizce as en
from dal.dil.anlama import Acikla, BilgiSor, Hesap, Selam
from dal.dil.anlama_sinavi import ozet_metni
from dal.dil.sohbet import Dal


def test_dil_tahmini():
    assert en.dil_tahmini("what is 47 times 36") == "en"
    assert en.dil_tahmini("47 çarpı 36 kaç") == "tr"
    assert en.dil_tahmini("nasil buldun") == "tr"
    assert en.dil_tahmini("47*36", onceki="en") == "en" and en.dil_tahmini("47*36") == "tr"


def test_ingilizce_niyetler():
    assert en.niyet("What is 47 times 36?") == Hesap("*", 47, 36)
    assert en.niyet("subtract 3 from 10") == Hesap("-", 10, 3)
    assert en.niyet("divide 10 by 4") == Hesap("/", 10, 4)
    assert en.niyet("twelve plus seven") == Hesap("+", 12, 7)
    assert en.niyet("5 squared") == Hesap("^", 5, 2)
    assert en.niyet("how did you find it") == Acikla(None)
    assert en.niyet("Hello there") == Selam()
    assert en.niyet("what is photosynthesis") == BilgiSor("nedir", "photosynthesis", ())
    assert en.niyet("the weather is nice") is None
    assert en.sayi_yaz(1692) == "1,692" and en.sayi_yaz(2.5) == "2.5"


def test_ingilizce_sohbet():
    d = Dal()
    assert d.soyle("what is 47 times 36").metin == "47 × 36 = 1,692  (computed and saved to memory)"
    assert d.soyle("how did you find it").metin.startswith("I computed it directly")
    assert d.soyle("divide 10 by 0").metin == "10 ÷ 0 is undefined: the divisor can't be zero."
    assert "def f(x)" in d.soyle("write a python function: 3 -> 9, 5 -> 25, -2 -> 4").metin
    assert "can't write programs from a description" in d.soyle("make me a calculator in python").metin
    assert d.soyle("47 çarpı 36 kaç").metin.startswith("47 × 36 = 1.692")  # Türkçeye dönünce Türkçe


def test_ingilizce_uzun_istek_ve_teslim_raporu():
    d = Dal()
    y = d.soyle("I want a calculator helper. Calculate 47 times 36, then work out 12 plus 30, "
                "and also write me a nice poem about numbers.")
    assert "**Requested:**" in y.metin and "1. Calculate 47 times 36" in y.metin
    assert "“nice”" in y.metin
    y = d.soyle("yes")
    assert y.metin.startswith("**Delivery report:** I did 2 of 3 requested items")
    assert "✓ Calculate 47 times 36" in y.metin and "1,692" in y.metin and "✗ Write me a nice poem" in y.metin


def test_anlama_sinavi_ingilizce_anlar():
    d = Dal()
    assert ozet_metni(d.anla_yalniz("what is 47 times 36")) == "hesap: 47 × 36"
    assert ozet_metni(d.anla_yalniz("the weather is nice today")) == "anlamadım"
