"""Kullanıcının tarifinden kurulan, soru soran programlar."""

from __future__ import annotations

import pytest

from dal.dil.sohbet import Dal
from dal.kod.etkilesim_oku import tariften

TAHMIN = ('1 ile 10 arasında bir sayı tut. Bana tahminimi sor. '
          'Tahminim büyükse "daha küçük" de, küçükse "daha büyük" de. '
          'Bilene kadar sürsün.')


@pytest.mark.parametrize(("tarif", "parcalar"), [
    (TAHMIN, ["random.randint(1, 10)", "while True:", "if tahmin == tutulan:"]),
    ('Adımı sor, "Selam" ve adımı yaz.', ['input("Adın: ")', 'print("Selam", ad)']),
    ("Bana iki sayı sor ve toplamlarını söyle, \"bitir\" yazana kadar tekrar et.",
     ["sayi + sayi2", '"bitir"']),
    ('1-10 arası bir sayı tut, tahminimi sor. Bilirsem "bildin" de.', ["random.randint(1, 10)"]),
    ("1'den 100'e kadar rastgele bir sayı seç. Tahminimi sor. 7 hakkım olsun. "
     "Bilirsem \"oldu\" de. Hakkım biterse sayıyı söyle.",
     ["randint(1, 100)", "range(1, 8)", 'print("Tuttuğum sayı:", tutulan)']),
    ('Şifremi sor. Şifre 1234 ise "açıldı" de, değilse "hatalı" de. Doğru girene kadar tekrar et.',
     ["sifre == 1234", "break"]),
    ("Sayı iste, 0 girilene kadar topla, sonra toplamı yaz.", ["if sayi == 0:", "girilenler.append(sayi)"]),
    ('Rengimi sor, mavi dersem "deniz" de, başka bir renk dersem "güzel" de.', ['== "mavi"', "else:"]),
    ('"kırmızı", "mavi" ve "yeşil" renklerinden birini tut. Rengi sor. Doğruysa "bildin" yaz. 3 hakkım var. '
     "Hakkım bitince rengi söyle.", ['["kırmızı", "mavi", "yeşil"]', "secilen)"]),
    ("Bir sayı sor, asalsa \"asal\" de, değilse \"değil\" de, "
     "sonra başka sayı ister misin diye sor, hayır dersem bitir.",
     ['"Başka sayı ister misin? "', '== "hayır"']),
])
def test_tariften_program(tarif: str, parcalar: list[str]) -> None:
    s = tariften(tarif)
    assert s.program is not None, (s.neden, s.bilinmeyen)
    for p in parcalar:
        assert p in s.kod, s.kod
    assert s.sinama is not None and not s.sinama.hata


@pytest.mark.parametrize("tarif", [
    "Ekrana yılan çiz, ok tuşlarıyla hareket etsin.",
    "Bir kelime sor ve harflerini tersten yaz.",
    '1 ile 100 arasında sayı seç. Tahminimi sor. Uzaksa "soğuk", yakınsa "sıcak" de. Bilene kadar sürsün.',
    "Fiyatı sor, yüzde 20 indirimlisini söyle.",
    "Bir kelime tut, harflerini sor, bilene kadar devam et.",
])
def test_anlamadigi_soz_varsa_program_yazmaz(tarif: str) -> None:
    s = tariften(tarif)
    assert s.program is None and not s.kod and (s.neden or s.bilinmeyen)


@pytest.fixture
def dal() -> Dal:
    return Dal()


def test_tarif_yoksa_oyunu_bilmez_sorar(dal: Dal) -> None:
    y = dal.soyle("sayı tahmin oyunu yap").metin
    assert "“sayı tahmin oyunu” nasıl bir şey bilmiyorum" in y and "```" not in y
    assert "1.692" in dal.soyle("47 çarpı 36 kaç").metin  # araya giren söz olağan yolundan gider
    assert "```python" in dal.soyle(TAHMIN).metin


def test_duzelt_oyna_sakla(dal: Dal) -> None:
    dal.soyle("sayı tahmin oyunu yap")
    dal.soyle(TAHMIN)
    y = dal.soyle('şunu da ekle: bilince "tebrikler" de ve kaç denemede bildiğimi söyle').metin
    assert 'print("tebrikler")' in y and "deneme += 1" in y
    assert "random.randint(1, 3)" in dal.soyle("10 yerine 3 olsun").metin
    assert "geçmiyor" in dal.soyle("kırk yerine elli olsun").metin
    assert "**Tahminin:**" in dal.soyle("oyna").metin
    assert "Bir sayı yaz." in dal.soyle("abc").metin
    cevaplar = [dal.soyle(str(n)).metin for n in (1, 2, 3) if dal.etkilesim.calisan is not None]
    assert "tebrikler" in cevaplar[-1] and f"Deneme sayısı: {len(cevaplar)}" in cevaplar[-1]
    assert "Sakladım: “sayı tahmin oyunu”" in dal.soyle("doğru").metin
    dal.soyle("47 çarpı 36 kaç")
    assert "sen tarif etmiştin" in dal.soyle("sayı tahmin oyunu yap").metin
    assert "**Tahminin:**" in dal.soyle("sayı tahmin oyununu oynayalım").metin
    assert "Bıraktım" in dal.soyle("bırak").metin


@pytest.mark.parametrize("soz", ["bana bir fıkra anlat", "dün kasiyer bana kart sordu", "oyna",
                                 "arkadaşıma ne sormalıyım", "iki sayının toplamını bulan program yaz"])
def test_baska_sozlere_karismaz(dal: Dal, soz: str) -> None:
    y = dal.soyle(soz)
    assert not (y.bilgi or {}).get("etkilesim") and dal.etkilesim is None
