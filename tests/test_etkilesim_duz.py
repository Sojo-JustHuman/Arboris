"""Düz tarif: koşul da tekrar da yok; sorar ve tırnaksız söylenen sözü yazar."""

from __future__ import annotations

import os
import subprocess
import sys

import pytest

from dal.dil.sohbet import Dal
from dal.kod.etkilesim import Calisan
from dal.kod.etkilesim_oku import tariften

DUZ = [
    ("Kullanıcıya adını sor, sonra merhaba yaz", ["Akif"], ["merhaba"]),
    ("Adımı sor. Merhaba ve adımı yaz", ["Akif"], ["Merhaba Akif"]),
    ("adımı sor merhaba adımı yaz", ["Akif"], ["merhaba Akif"]),
    ("önce adımı sor sonra soyadımı sor sonra memnun oldum yaz", ["Ali", "Kaya"], ["memnun oldum"]),
    ("Kullanıcının adını sor, iyi günler ve adını yaz", ["Ayşe"], ["iyi günler Ayşe"]),
    ("En sevdiğim yemeği sor. Afiyet olsun yaz.", ["mantı"], ["Afiyet olsun"]),
    ("Benden bir sayı iste, karesini yaz, sonra tamamlandı yaz", ["5"], ["Karesi: 25", "tamamlandı"]),
    ("adımı iste ardından hoşça kal adım yaz", ["Ece"], ["hoşça kal Ece"]),
    ("Doğum günümü sor, nice yıllara yaz", ["3 Mayıs"], ["nice yıllara"]),
    ("Bana bir hayvan sor, ekrana çok tatlı yaz", ["kedi"], ["çok tatlı"]),
    ("Şehrimi sor, şehrimi yaz, görüşürüz yaz", ["Van"], ["Şehrin: Van", "görüşürüz"]),
]


@pytest.mark.parametrize(("tarif", "cevaplar", "beklenen"), DUZ)
def test_duz_tarif_sohbette_ve_pythonda_ayni(tarif: str, cevaplar: list[str], beklenen: list[str]) -> None:
    s = tariften(tarif)
    assert s.program is not None, (s.neden, s.bilinmeyen)
    c = Calisan(s.program)
    yazilan = list(c.baslat())
    for x in cevaplar:
        yazilan += c.devam(x)
    assert c.bitti and yazilan == beklenen
    p = subprocess.run([sys.executable, "-c", s.kod], input="\n".join(cevaplar) + "\n", capture_output=True,
                       encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=30,
                       check=True)
    son = p.stdout
    for b in beklenen:  # input() soruları da aynı satıra yazar
        assert b in son
        son = son.split(b, 1)[1]
    assert not son.strip()


@pytest.mark.parametrize(("tarif", "yer"), [
    ("Bir kelime sor, tersten yaz", "**tersten yaz**"),
    ("Bir kelime sor, büyük harfle yaz", "**büyük harfle yaz**"),
    ("Sayıları sor, alt alta yaz", "**alt alta yaz**"),
    ("Bir şehir sor, nüfusunu yaz", "**nüfusunu yaz**"),
    ("Bir sayı sor, bir şiir yaz", "**bir şiir yaz**")])
def test_nasil_ya_da_neyi_yazacagi_soz_sanilmaz_yeri_sorulur(tarif: str, yer: str) -> None:
    y = Dal().soyle(tarif).metin
    assert "```python" not in y and yer in y


def test_tirnaksiz_yazilan_soz_bildirilir() -> None:
    y = Dal().soyle("Adımı sor, sonra merhaba yaz").metin
    assert "**Olduğu gibi yazdım:** “merhaba”" in y


def test_takildigi_yere_verilen_anlasilmaz_cevap_yazilacak_soz_sanilmaz() -> None:
    d = Dal()
    d.soyle("Bir kelime sor, tersten yaz")
    y = d.soyle("vırt zırt yaz").metin
    assert "tarifin duruyor" in y and "tırnak içine al" in y
    assert 'print("vırt zırt")' in d.soyle('"vırt zırt" yaz').metin


@pytest.mark.parametrize("soz", ["bir sayı sor karesini döndüren program yaz",
                                 "arkadaşıma sor ne istediğini"])
def test_kod_istegi_ve_anlati_duz_tarif_degildir(soz: str) -> None:
    assert not tariften(soz).tarif_mi
