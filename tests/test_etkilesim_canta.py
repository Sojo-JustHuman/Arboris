"""Çanta ve listeler: koymak, çıkarmak, içine bakmak. Sohbetteki sonuç gerçek Python'dakiyle aynı olmalı."""

from __future__ import annotations

import builtins
import contextlib
import io
import random

import pytest

from dal.dil.sohbet import Dal
from dal.kod.etkilesim import Calisan
from dal.kod.etkilesim_canta import belirtisiz
from dal.kod.etkilesim_oku import tariften

OYUN = ("Canım 50 olsun. Çantamda iksir olsun. Ne yapayım diye sor. "
     "iç dersem çantamda iksir varsa canımı 20 artır ve "
        "iksiri çıkar, yoksa iksirin kalmadı yaz. bak dersem canımı yaz. çık dersem bitir.")
SOR = "Çantam boş olsun. Bana bir eşya sor ve çantama ekle. "

TARIFLER = [
    ("Çantam boş olsun. Çantama iksir ekle. Çantamı yaz.", [], {"Çantam: iksir"}),
    ("Çantam boş olsun. Çantamı yaz.", [], {"Çantam: boş"}),
    ("Çantamda elma, ekmek ve su olsun. Çantamdan ekmeği çıkar. Çantamı yaz.", [], {"Çantam: elma, su"}),
    ("Sırt çantamda harita ve pusula var. Pusulayı sırt çantamdan at. Sırt çantamı yaz.", [],
     {"Sırt çantam: harita"}),
    ("Çantamda can iksiri olsun. Can iksirini çıkar. Çantam boşsa çantan boş yaz.", [], {"çantan boş"}),
    (SOR + "Çantamda kılıç varsa hazırsın yaz, yoksa kılıç bul yaz.", ["KILIÇ"], {"hazırsın"}),
    (SOR + "Çantamda kılıç varsa hazırsın yaz, yoksa kılıç bul yaz.", ["elma"], {"kılıç bul"}),
    ("Çantam boş olsun. 3 kere bir eşya sor ve çantama ekle. Sonunda çantamı yaz.", ["elma", "ip", "taş"],
     {"Çantam: elma, ip, taş"}),
    (OYUN, ["iç", "iç", "bak", "çık"], {"iksirin kalmadı|Canım: 70"}),
    (OYUN, ["dur", "bak", "çık"], {"Canım: 50"}),
    ("Çantamda 3 elma olsun. Bir elma çıkar. Çantamda kaç elma olduğunu yaz.", [], {"Kaç elma: 2"}),
    ("Çantamda 2 iksir ve 1 anahtar olsun. Çantamdaki eşya sayısını yaz.", [], {"Kaç tane: 3"}),
    ("Çantam boş olsun. Çantama 4 taş ekle. Çantamda 3'ten fazla eşya varsa ağır yaz, değilse hafif yaz.",
     [], {"ağır"}),
    ("Çantamda taş, ip ve fener olsun. Çantamdan rastgele birini yaz.", [], {"taş", "ip", "fener"}),
    ("Çantamda elma ve muz olsun. Çantamdan rastgele bir eşya çıkar. Çantamı yaz.", [], {"Çantam: elma",
     "Çantam: muz"}),
    ("Çantam boş olsun. Yüzde 50 ihtimalle çantama altın ekle. Çantam boşsa bulamadın yaz, "
     "değilse buldun yaz.", [],
     {"bulamadın", "buldun"}),
    ("Çantam boş olsun. Çantamda 2 eşya olana kadar bir eşya sor ve çantama ekle. Sonunda çantamı yaz.",
     ["a", "b"],
     {"Çantam: a, b"}),
    ("Çantamda elma olsun. Çantamda elma varsa elma var yaz. Çantamda armut varsa armut var yaz. "
     "Çantamı yaz.", [],
     {"elma var|Çantam: elma"}),
    ("Çantamda ip olsun. Çantamda ip varsa ipi çıkar, çantamda ip yoksa ip ekle. Çantamı yaz.", [],
     {"Çantam: boş"}),
    ("Çantamda elma ve armut olsun. Çantamdakileri alt alta yaz.", [], {"elma|armut"}),
    ("Çantam boş olsun. 2 kere çantama ok ekle. Çantamda 2 ok varsa yeterli yaz, yoksa az yaz.", [],
     {"yeterli"}),
    ("Sayı listem boş olsun. 3 kere bir sayı sor ve sayı listeme ekle. "
     "Sonunda sayı listemdeki sayıların toplamını yaz.",
     ["1", "2", "4"], {"Toplamı: 7"}),
    ("Çantamda ip olsun. Dolabımda süt olsun. Sütü dolabımdan çıkar ve çantama süt ekle. Çantamı yaz. "
     "Dolabımı yaz.", [],
     {"Çantam: ip, süt|Dolabım: boş"}),
    ("Alışveriş listem boş olsun. İsim listem boş olsun. Alışveriş listeme süt ekle. İsim listeme Ali ekle. "
     "Alışveriş listemi yaz. İsim listemi yaz.", [],
     {"Alışveriş listem: süt|İsim listem: Ali"}),
    ("İsim listemde Ali ve Can olsun. Ali'yi isim listemden çıkar. İsim listemi yaz.", [],
     {"İsim listem: Can"}),
    ("Çantam boş olsun. Canavarın çantasında altın olsun. Altını canavarın çantasından çıkar ve "
     "çantama altın ekle. Çantamı yaz. Canavarın çantasını yaz.", [],
     {"Çantam: altın|Canavarın çantası: boş"}),
    ("2 kere tık yaz. Bitti yaz.", [], {"tık|tık|Bitti"}),
]


@pytest.mark.parametrize(("tarif", "cevaplar", "beklenen"), TARIFLER)
def test_sohbette_ve_pythonda_ayni(tarif: str, cevaplar: list[str], beklenen: set[str],
                                   monkeypatch: pytest.MonkeyPatch) -> None:
    s = tariften(tarif)
    assert s.program is not None, (s.neden, s.bilinmeyen)
    sohbette, pythonda = set(), set()
    derli = compile(s.kod, "tarif", "exec")
    for i in range(40):
        c = Calisan(s.program, random.Random(i * 7919 + 3))
        y = list(c.baslat())
        for x in cevaplar:
            y += c.devam(x)
        assert c.bitti
        sohbette.add("|".join(y))
        kalan = iter(cevaplar)
        monkeypatch.setattr(builtins, "input", lambda _="", k=kalan: next(k))
        random.seed(i)
        with contextlib.redirect_stdout(io.StringIO()) as cikti:
            exec(derli, {})
        pythonda.add("|".join(cikti.getvalue().splitlines()))
    assert sohbette == beklenen
    assert pythonda == beklenen


@pytest.mark.parametrize(("tarif", "neden"), [
    ("Çantamda iksir varsa iç yaz, yoksa dur yaz.", "başta ne içeriyor"),
    ("Çantam doluysa yer yok yaz. Çantama taş ekle.", "kaç şey olunca dolu"),
    ("Çantam boş olsun. Çantama elma ya da armut ekle. Çantamı yaz.", "hangisini"),
    ("Çantamda elma ve armut olsun. Çantamda elma ve armut yoksa yok yaz.", "biri eksikse mi"),
    ("Çantam boş olsun. Çantamdan rastgele birini yaz.", "boşken"),
    ("Çantam boş olsun. Çantama ekle. Çantamı yaz.", "neyi ekleyeceğimi"),
    ("Alışveriş listem boş olsun. İsim listem boş olsun. Listeme süt ekle. İsim listemi yaz.",
     "Hangisi"),
    ("Çantam boş olsun. Ne yapayım diye sor. al dersem çantamda ip varsa ip var yaz. Değilse yok yaz.",
     "aynı cümlede")])
def test_belirsizse_sorar(tarif: str, neden: str) -> None:
    s = tariften(tarif)
    assert s.program is None and neden in s.neden


@pytest.mark.parametrize(("soz", "yalin"), [("kılıcı", "kılıç"), ("elmayı", "elma"), ("çayı",
     "çay"), ("suyu", "su"),
                                            ("ekmeği", "ekmek"), ("kitabı", "kitap"), ("feneri",
     "fener"), ("ip", "ip")])
def test_ek_adindan_ayrilir(soz: str, yalin: str) -> None:
    assert belirtisiz(soz) == yalin


def test_sohbette_oynanir_ve_anlatilir() -> None:
    d = Dal()
    y = d.soyle(OYUN).metin
    assert "çantam şunlarla başlar: “iksir”" in y and "çantam içinde “iksir” varsa:" in y
    d.soyle("oyna")
    d.soyle("iç")
    assert "iksirin kalmadı" in d.soyle("iç").metin


@pytest.mark.parametrize("soz", ["çantamda ne var?", "evimde kedi var", "kahveye süt ekle",
     "Türkiye'de kaç il var?"])
def test_gunluk_soz_tarif_degildir(soz: str) -> None:
    d = Dal()
    d.soyle(soz)
    assert d.etkilesim is None
