"""Bir sayı aralığını dolaşan tarifler: "1'den 100'e kadar 3'e bölünen sayıları yaz"."""

from __future__ import annotations

import random

import pytest

from dal.dil.sohbet import Dal
from dal.kod.etkilesim import Calisan, Calismadi
from dal.kod.etkilesim_oku import tariften
from dal.kod.kum_havuzu import calistir


def yaz(tarif: str, *cevaplar: str) -> list[str]:
    s = tariften(tarif)
    assert s.program is not None, (tarif, s.neden, s.bilinmeyen)
    c = Calisan(s.program, random.Random(1))
    out = c.baslat()
    for x in cevaplar:
        out += c.devam(x)
    assert c.bitti
    if not cevaplar:  # gerçek Python da aynısını yazar
        assert calistir(s.kod).cikti.split("\n")[:-1] == out
    return out


def dizi(*a: int) -> list[str]:
    return [str(i) for i in range(*a)]


FIZZ = ["FizzBuzz" if i % 15 == 0 else "Fizz" if i % 3 == 0 else "Buzz" if i % 5 == 0 else str(i) for i
 in range(1, 101)]


@pytest.mark.parametrize("tarif", [
    "1'den 100'e kadar sayılardan 3'e ve 5'e tam bölünenleri 'FizzBuzz', sadece 3'e bölünenleri 'Fizz', "
        "sadece 5'e "
    "bölünenleri 'Buzz', ikisine de bölünmeyenleri sayı olarak yazdır.",
    "1'den 100'e kadar say. Sayı 3'e ve 5'e bölünürse \"FizzBuzz\" yaz. Sadece 3'e bölünürse \"Fizz\" "
        "yaz. Sadece 5'e "
    "bölünürse \"Buzz\" yaz. Hiçbirine bölünmezse sayıyı yaz.",
    "1'den 100'e kadar say. Sayı 3'e bölünürse \"Fizz\" yaz. 5'e bölünürse \"Buzz\" yaz. İkisine de "
        "bölünürse \"FizzBuzz\" "
    "yaz. Hiçbirine bölünmezse sayıyı yaz.",
    "1'den 100'e kadar sayıları yaz ama 3'ün katlarında \"Fizz\", 5'in katlarında \"Buzz\", ikisinin de "
        "katı olanlarda "
    "\"FizzBuzz\" yaz",
])
def test_ayni_is_dort_ayri_soyleyis(tarif: str) -> None:
    assert yaz(tarif) == FIZZ


@pytest.mark.parametrize(("tarif", "yazilan"), [
    ("1'den 50'ye kadar çift sayıları yaz", dizi(2, 51, 2)),
    ("çift sayıları yaz 1'den 20'ye kadar", dizi(2, 21, 2)),
    ("20'den 1'e kadar tek sayıları yaz", dizi(19, 0, -2)),
    ("10'dan 0'a kadar geriye say. Bitince \"ateş\" yaz.", [*dizi(10, -1, -1), "ateş"]),
    ("90'dan 100'e kadar olan sayıları tersten yaz", dizi(100, 89, -1)),
    ("0'dan 50'ye kadar beşer beşer say", dizi(0, 51, 5)),
    ("birden yirmi beşe kadar 3'er 3'er say", dizi(1, 26, 3)),
    ("yirmiden ona kadar geriye doğru say", dizi(20, 9, -1)),
    ("1 ile 20 arasındaki sayıların karesini yaz", [str(i * i) for i in range(1, 21)]),
    ("1'den 10'a kadar say ve her sayının 7 ile çarpımını yaz", dizi(7, 71, 7)),
    ("1'den 3'e kadar sayıları ve karelerini yaz", ["1 1", "2 4", "3 9"]),
    ("1'den 20'ye kadar say, 13'ü atla", [i for i in dizi(1, 21) if i != "13"]),
    ("1'den 100'e kadar say ama 5'e gelince bitir", dizi(1, 5)),
    ("1'den 100'e kadar olan sayıların toplamını yaz", ["Toplamı: 5050"]),
    ("1'den 10'a kadar sayıları topla ve sonucu yaz", ["Toplam: 55"]),
    ("1'den 100'e kadar 7'ye bölünen kaç tane sayı var yaz", ["Kaç tane: 14"]),
    ("1'den 30'a kadar olan sayılardan 2'ye bölünüp 3'e bölünmeyenleri yaz",
     [str(i) for i in range(1, 31) if i % 2 == 0 and i % 3]),
    ("1 ile 100 arasındaki sayılardan hem çift hem 9'a bölünenleri yaz", dizi(18, 101, 18)),
    ("1'den 10'a kadar sayıları yaz. Sonra \"bitti\" yaz.", [*dizi(1, 11), "bitti"]),
    ("1 den 40 a kadar 8 e bölünen sayıları ekrana bas", dizi(8, 41, 8)),
    ("200'den 100'e kadar 20'şer azalarak yaz", dizi(200, 99, -20)),
    ("1'den 3'e kadar her sayı için \"merhaba\" yaz", ["merhaba"] * 3),
    ("2000'den 2030'a kadar 4'e bölünen yılları yaz", dizi(2000, 2031, 4)),
    ("toplam 0 olsun. 1'den 10'a kadar say. sayı çiftse toplama sayıyı ekle. bitince toplamı yaz",
     ["Toplam: 30"]),
    ("1'den 6'ya kadar 2'nin katları için \"iki\", 3'ün katları için \"üç\" yaz", ["iki", "üç", "iki",
     "iki", "üç"]),
])
def test_aralik(tarif: str, yazilan: list[str]) -> None:
    assert yaz(tarif) == yazilan


@pytest.mark.parametrize(("tarif", "cevaplar", "yazilan"), [
    ("bana bir sayı sor. 1'den o sayıya kadar say. sayı çiftse \"çift\" yaz, değilse \"tek\" yaz",
     ["3"], ["tek", "çift", "tek"]),
    ("iki sayı sor. birinciden ikinciye kadar olan çift sayıları yaz", ["3", "8"], ["4", "6", "8"]),
    ("bana bir sayı sor. o sayıdan 0'a kadar geriye say", ["2"], ["2", "1", "0"]),
    ("1'den 2'ye kadar her ay için ne kadar kazandığımı sor, sonunda toplamını yaz", ["10", "5"],
     ["Toplamı: 15"]),
    ("kaç tur olacağını sor. 1'den o sayıya kadar her turda bir kelime sor ve kelimenin tersini yaz",
     ["1", "elma"],
     ["Kelimenin tersi: amle"]),
])
def test_sorulu_aralik(tarif: str, cevaplar: list[str], yazilan: list[str]) -> None:
    assert yaz(tarif, *cevaplar) == yazilan


@pytest.mark.parametrize(("tarif", "neden"), [
    ("10'dan geriye say", "nerede duracağımı"),
    ("1'den 5'e kadar say. \"merhaba\" yaz", "her sayıda mı"),
    ("1'den 100'e kadar 11'e bölünen sayıları say", "kaç tane"),
    ("bir sayı sor. 1'den ona kadar say", "10'u mu"),
    ("1'den 900000'e kadar sayıları yaz", "çok uzun"),
    ("1'den 9'a kadar say. sayı 3'e bölünürse \"a\" yaz. ikisine de bölünürse \"b\" yaz", "bölen saydın"),
])
def test_belirsizse_sorar(tarif: str, neden: str) -> None:
    s = tariften(tarif)
    assert s.program is None and neden in s.neden


def test_uzun_aralik_oyunu_kilitlemez() -> None:
    s = tariften("bana bir sayı sor. 1'den o sayıya kadar sayıları yaz")
    assert s.program is not None
    c = Calisan(s.program)
    c.baslat()
    with pytest.raises(Calismadi, match="burada bakamam"):
        c.devam("99999999")


def test_aralikta_sayi_tutmak_dolasmak_degildir() -> None:
    s = tariften("1'den 100'e kadar bir sayı tut. Tahminimi sor. Büyükse \"küçült\" yaz, küçükse "
        "\"büyüt\" yaz. Bilene kadar sürsün.")
    assert s.program is not None and "random.randint(1, 100)" in s.kod and "range(" not in s.kod


def test_sohbetten(tmp_path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setenv("DAL_EV", str(tmp_path))
    d = Dal()
    y = d.soyle("1'den 100'e kadar 3'e bölünen sayıları yazdır").metin
    assert "sayı 3 ile tam bölünüyorsa" in y and "```python" in y and "gerçek Python'da da aynı" in y
    assert "\n99\n" in d.soyle("çalıştır").metin
    assert "```python" not in Dal().soyle("1'den 100'e kadar olan sayıların toplamı kaç?").metin
