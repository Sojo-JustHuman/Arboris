import re
import unicodedata
from pathlib import Path

import pytest

from dal.arb.hata import DilHatasi
from dal.arb.kelimeler import HAZIR, KELIMELER, oku_parcalar

KURALLAR = Path(__file__).resolve().parents[2] / "docs" / "ARB_DILI.md"


def anlam(kaynak):
    return [(p.tur, p.deger, p.satir) for p in oku_parcalar(kaynak)]


@pytest.mark.parametrize("sozluk", [KELIMELER, HAZIR], ids=["anahtar", "hazır"])
def test_turkce_ve_ingilizce_ayni_parca(sozluk):
    for turkce, ingilizce in sozluk.items():
        assert anlam(turkce) == anlam(ingilizce), (turkce, ingilizce)
        assert anlam(turkce)[0][1] == turkce


def test_kural_sayfasindaki_tablolar_motorla_ayni():
    metin = KURALLAR.read_text(encoding="utf-8")
    anahtar = metin.split("### Anahtar kelimeler")[1].split("### Hazır fonksiyonlar")[0]
    hazir = metin.split("### Hazır fonksiyonlar")[1].split("### Tür adları")[0]
    satir = re.compile(r"^\| `([^`]+)` \| `([^`]+)` \|", re.M)
    assert dict(satir.findall(anahtar)) == KELIMELER
    assert dict(satir.findall(hazir)) == HAZIR


def test_kural_sayfasindaki_dogru_ornekler_okunur():
    ornekler = re.findall(r"```arb doğru\n(.*?)```", KURALLAR.read_text(encoding="utf-8"), re.S)
    assert len(ornekler) >= 18
    for ornek in ornekler:
        oku_parcalar(ornek)


def test_ayrik_yazilan_turkce_harfler_birlesir():
    ayrik = unicodedata.normalize("NFD", "ığdır = İlk")
    assert anlam(ayrik) == anlam("ığdır = İlk")


def test_windows_satir_sonu():
    assert anlam("a = 1\r\nb = 2\r\n") == anlam("a = 1\nb = 2\n")


def test_buyuk_tam_sayi_kesin_okunur():
    yazim = "1" + "0" * 5000
    assert oku_parcalar(yazim)[0].deger == 10 ** 5000


def test_ondalikli_sayi_64_bit():
    parca = oku_parcalar("2.50")[0]
    assert type(parca.deger) is float and parca.deger == 2.5
    with pytest.raises(DilHatasi) as bilgi:
        oku_parcalar("x = 1" + "0" * 400 + ".0")
    assert (bilgi.value.satir, bilgi.value.sutun) == (1, 5)


@pytest.mark.parametrize("kaynak, isaretler", [
    ("her i 0..<5 içinde:", ["..<", ":"]),
    ("a..b", [".."]),
    ("x += 1", ["+="]), ("x -= 1", ["-="]), ("x *= 2", ["*="]), ("x /= 2", ["/="]),
    ("a // b ** c", ["//", "**"]),
    ("a.süz(_ >= 2).topla()", [".", "(", "_", ">=", ")", ".", "(", ")"]),
    ("[1].topla()", ["[", "]", ".", "(", ")"]),
    ("_x = a_", ["="]),
])
def test_birlesik_isaretler(kaynak, isaretler):
    assert [p.deger for p in oku_parcalar(kaynak) if p.tur == "işaret"] == isaretler


def test_kural_sayfasinda_fonksiyon_basliklarinda_iki_nokta_var():
    ornekler = re.findall(r"```arb doğru\n(.*?)```", KURALLAR.read_text(encoding="utf-8"), re.S)
    basliklar = [s for o in ornekler for s in o.splitlines() if s.startswith(("fonksiyon ", "function "))]
    baslik = re.compile(r"\w+ \w+\([^()]*\)( -> \w+)?:( \S.*)?")  # tek satırlık gövde de olabilir
    assert basliklar and all(baslik.fullmatch(s) for s in basliklar)
    assert not baslik.fullmatch("fonksiyon kare(x: sayı) -> sayı")


def test_belirsiz_iki_dilde_ayni():
    assert anlam("belirsizse: yaz belirsiz_mi(belirsiz)") == anlam("unsure: print is_unknown(unknown)")


def test_ozellik_iki_dilde_ayni():
    assert anlam("özellik: uzunluk(x) > 0") == anlam("property: length(x) > 0")


def test_izin_iki_dilde_ayni():
    assert anlam("izin: internet") == anlam("allow: internet")


def test_noktali_cagri_iki_dilde_ayni():
    assert anlam("a.süz(_ > 1).eşle(_ * 2)") == anlam("a.filter(_ > 1).map(_ * 2)")


def test_hata_alanlari():
    with pytest.raises(DilHatasi) as bilgi:
        oku_parcalar('a = 1\n  b = "x')
    hata = bilgi.value
    assert (hata.tur, hata.satir, hata.sutun, hata.beklenen) == ("yazım", 2, 7, '"')


@pytest.mark.parametrize("kaynak", ["x = !y", "x = 'a'", "x\u00a0= 1", "x = ²", '"a\\', "a . b", "a .b", "a. b", ".topla()", "5.topla()"])
def test_tanimsiz_yazim_dil_hatasi_verir(kaynak):
    with pytest.raises(DilHatasi):
        oku_parcalar(kaynak)
