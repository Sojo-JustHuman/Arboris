"""A4 sınavının sınıflandırıcısı. Sınav verisi burada kullanılmaz (yalnızca ölçüm içindir)."""

from __future__ import annotations

from dal.dil.a4_sinavi import ANLAMADI, CEVAPLADI, SORDU, YAPAMADI, siniflandir, soru_var_mi


def test_tirnak_ve_kod_icindeki_soru_sayilmaz() -> None:
    assert not soru_var_mi("Anlayamadım. Örnek: “on iki çarpı yedi kaç?”, “ne yapabiliyorsun?”")
    assert not soru_var_mi("```python\nx = a if b else c  # ?\n```")
    assert soru_var_mi("Hangi sayının karesini istiyorsun?")
    assert soru_var_mi("Anladıklarım şunlar: … Doğru mu?")


def test_uc_sinif() -> None:
    assert siniflandir("Neyin alanını hesaplayayım?", anlamadi=True) == SORDU
    assert siniflandir("Bunu anlayamadım.", anlamadi=True) == ANLAMADI
    assert siniflandir("2 + 3 × 4 = 14", anlamadi=False) == CEVAPLADI
    assert siniflandir("Örnek olmadan yazamam.", anlamadi=False, sonuc_verdi=False) == YAPAMADI
