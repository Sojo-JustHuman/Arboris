"""Çok adımlı hesap: sıralı adımlar ayrı anlaşılır, ayrı doğrulanır; anlaşılmayan adımda tahmin yok."""

from __future__ import annotations

from dal.dil.sohbet import Dal
from dal.dil.zincir import bol, tekli


def test_bolme() -> None:
    assert bol("47'yi 36 ile çarp, sonra 12 ekle") == ["47'yi 36 ile çarp", "12 ekle"]
    assert bol("47'yi 36 ile çarpıp 12 ekle ardından 4'e böl") == ["47'yi 36 ile çarp", "12 ekle", "4'e böl"]
    assert bol("5'i 3 ile çarp, karesini alıp 10 çıkar") == ["5'i 3 ile çarp", "bunun karesi", "10 çıkar"]
    # tek işlem, sayı listesi, hesap olmayan cümle: zincir değil
    assert bol("önce 8 ile 2'yi çarp, sonra 5 çıkar") == ["8 ile 2'yi çarp", "5 çıkar"]
    assert bol("12 çarpı 7") is None
    assert bol("3, 4 ve 5'i topla") is None
    assert bol("fotosentez nedir sonra anlat") is None
    assert tekli("yarısı kaç") == "bunu 2'ye böl" and tekli("iki katını al") == "bunu 2 ile çarp"


def test_adim_adim_hesap_ve_aciklamasi() -> None:
    d = Dal(None)
    y = d.soyle("47'yi 36 ile çarpıp 12 ekle ardından 4'e böl").metin
    assert "1. 47 × 36 = 1.692" in y and "2. 1.692 + 12 = 1.704" in y and "Sonuç: **426**" in y
    assert "3 adımda yaptım" in d.soyle("nasıl buldun").metin
    assert "((47 × 36) + 12) ÷ 4 = 426" in d.soyle("hangi sonuçları bulduk").metin
    assert "426 × 2 = 852" in d.soyle("ilk sonucu 2 ile çarp").metin
    assert "852 ÷ 2 = 426" in d.soyle("yarısı kaç").metin


def test_anlasilmayan_adimda_tahmin_yok() -> None:
    d = Dal(None)
    y = d.soyle("3'ü 4 ile çarp sonra fotosentezi ekle").metin
    assert "2. adımı (“fotosentezi ekle”) anlayamadım" in y and "1. 3 × 4 = 12" in y
