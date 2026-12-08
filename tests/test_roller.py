"""Eklerden anlamak (dal.dil.roller): görülmemiş söyleyişler mantıkla çözülür; belirsizlerde tahmin yok."""

from __future__ import annotations

import pytest

from dal.dil.sohbet import Dal
from dal.tampon.katman import anlamadi_mi

# Çekirdeğin kurallarına ve tampona bakılmadan yazılmış söyleyişler. Beklenen: sonuç ya da RED (tahmin etmez).
# Önceki sonuca dönen cümlelerden önce önceki sonuç 10'dur.
ORNEKLER = [
    ("12 ile 8'i hemen toplayıver", "20"),
    ("şunu bir de ikiyle çarp bakalım ne çıkıyor", "20"),
    ("hadi 120'den 45'i çıkarıver", "75"),
    ("şu 90'ı 3'e bölüver bakayım", "30"),
    ("yirmi beşi dörtle çarpar mısın acaba", "100"),
    ("bi 7'nin karesini alıver", "49"),
    ("şimdi bunu 5'e bölsene", "2"),
    ("bundan 9 çıkarsana", "1"),
    ("buna bir de 12 ekleyiver", "22"),
    ("ikiyle çarp", "20"),
    ("5'e böl", "2"),
    ("şimdi 15 ile 4'ü çarpsana", "60"),
    ("hemen 100'ü 8'e bölüver", "12,5"),
    ("1000'den 1'i çıkarsana bi", "999"),
    ("6 ile 7'yi bir topla", "13"),
    ("acil 33 ile 3'ü toplasana ya", "36"),
    ("11'in küpünü alıver", "1.331"),
    ("pardon 81'i 9'a böl", "9"),
    ("hadi şu 4 ile 5'i çarpalım", "20"),
    ("1.000 ile 250'yi toplayalım", "1.250"),
    # RED beklenenler: problem metni, olumsuzluk, birden çok işlem, işlemi değiştiren sözcük, eksik işlenen
    ("3 elma ile 5 armudu topla", "RED"),
    ("47'yi 36 ile çarpma", "RED"),
    ("7'yi 8 ile çarpıp 3 ekle", "59"),  # zincir: adım adım
    ("5 tane kalemi 3 ile çarp", "RED"),
    ("bunun yarısını 3 ile çarp", "RED"),
    ("100'ün yüzde 20'sini çıkar", "RED"),
    ("eğer 5'i 2 ile çarparsam ne olur", "RED"),
    ("çarpmadan önce 4 ile 5'i topla", "RED"),
    ("12 kişiye 3 pizza böl", "RED"),
    ("4 ile 5'i çarpmayın", "RED"),
]


@pytest.mark.parametrize(("cumle", "beklenen"), ORNEKLER)
def test_eklerden_anlama(cumle: str, beklenen: str) -> None:
    d = Dal(None)
    d.soyle("10 artı 0")
    y = d.soyle(cumle)
    if beklenen == "RED":
        assert anlamadi_mi(y), y.metin
    else:
        assert not anlamadi_mi(y) and f"= {beklenen}" in y.metin, y.metin


def test_katilmayan_sozcukler_acikca_soylenir() -> None:
    d = Dal(None)
    d.soyle("10 artı 0")
    y = d.soyle("şunu bir de ikiyle çarp bakalım ne çıkıyor")
    assert y.metin.startswith("(Şöyle anladım: 10 × 2; hesaba katmadığım sözcükler: “bir de”, “çıkıyor”)")
    y = d.soyle("5'e böl")
    assert "önceki sonucu kullandım" in y.metin and "= 4" in y.metin


def test_fiilden_onceki_bir_sayi_degil() -> None:
    # eski hata: "6 ile 7'yi bir topla" = 6 + 7 + 1 = 14
    d = Dal(None)
    assert "6 + 7 = 13" in d.soyle("6 ile 7'yi bir topla").metin
    assert "20 − 5 = 15" in d.soyle("20'den 5'i bir çıkar").metin


def test_daha_detayli_aciklama_son_cevaba_gore() -> None:
    """"daha detaylı açıkla" yalnızca hesaptan sonra değil: son cevabın türüne göre açar."""
    d = Dal(None)
    assert "Henüz açıklayabileceğim bir cevabım yok" in d.soyle("daha detaylı açıkla").metin
    d.soyle("ne yapabiliyorsun")
    y = d.soyle("daha detaylı açıkla")
    assert y.metin.startswith("Biraz daha açayım") and "Sınırım" in y.metin
    # ikinci kez: aynı metin yapıştırılmaz, bölümler sunulur
    assert "Hangisini daha derin anlatayım" in d.soyle("biraz daha açar mısın").metin
    d.soyle("kimsin")
    assert "üç şeye dikkat ederim" in d.soyle("biraz daha anlat").metin
    d.soyle("47 çarpı 36")
    assert "doğrulayıcıyla" in d.soyle("daha detaylı açıkla").metin  # hesaptan sonra eskisi gibi
