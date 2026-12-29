"""yol, nereden ve dokunuş."""
import pytest

from dal.arb.calistirici import calistir, hazirla
from dal.arb.hata import DilHatasi


def tek(kaynak):
    (satir,) = calistir(kaynak)
    return satir


@pytest.mark.parametrize("kaynak, yol", [
    ("x = 5\ny = x * 2 + 1\nyaz yol(y)", "y = x * 2 + 1 = 5 * 2 + 1 = 10 + 1 = 11"),
    ("x = 5\nyaz yol(x)", "x = 5"),
    ("x = 5\ny = x\nyaz yol(y)", "y = x = 5"),
    ("x = 5\nx += 1\nyaz yol(x)", "x = x + 1 = 5 + 1 = 6"),
    ("f(a, b) = (a + b) / 2\nyaz yol(f(4, 10))", "f(4, 10) = (4 + 10) / 2 = 14 / 2 = 7"),
    ("x = 4\nf(a) = a + 1\nyaz yol(f(x) * 2)", "f(x) * 2 = f(4) * 2 = (4 + 1) * 2 = 5 * 2 = 10"),
    ("yas = 18\nyaz yol(yas > 18)", "yas > 18 = 18 > 18 = yanlış"),
    ("x = 0\nyaz yol(x > 1 ve 1 / x > 0)", "x > 1 ve 1 / x > 0 = 0 > 1 ve 1 / 0 > 0 = yanlış ve 1 / 0 > 0 = yanlış"),
    ("x = -2\nyaz yol(x ** 2 - x)", "x ** 2 - x = (-2) ** 2 - -2 = 4 - -2 = 6"),
    ('ad = "Ada"\nyaz yol("{ad}!")', '"{ad}!" = "{Ada}!" = "Ada!"'),
    ("yaz yol(belirsiz + 5)", "belirsiz + 5 = belirsiz"),
    ("yaz yol(sırala([2, 1])[0])", "sırala([2, 1])[0] = [1, 2][0] = 1"),
    ("yaz yol(2.0 * 3)", "2.0 * 3 = 2 * 3 = 6"),
])
def test_yol(kaynak, yol):
    assert tek(kaynak) == yol


def test_yol_onceki_atamalari_da_sirayla_verir():
    assert tek("a = 2\nb = a + 1\nc = b * b\nb = 100\nyaz yol(c)") == (
        "b = a + 1 = 2 + 1 = 3\nc = b * b = 3 * 3 = 9")


def test_yol_girilen_dali_gosterir():
    kaynak = "eğer yas > 65: ü = 0\ndeğilse eğer yas >= 18: ü = 10 + 5\ndeğilse: ü = 3\nyaz yol(ü)"
    assert tek("yas = 18\n" + kaynak) == (
        "eğer yas > 65 = 18 > 65 = yanlış\ndeğilse eğer yas >= 18 = 18 >= 18 = doğru\nü = 10 + 5 = 15")
    # Kol bittikten sonraki atama o koşula bağlı değildir.
    assert tek("yas = 70\neğer yas > 65: ü = 0\ns = 1 + 1\nyaz yol(s)") == "s = 1 + 1 = 2"


def test_uzun_govdeli_fonksiyonun_icini_gosterir():
    assert tek("fonksiyon f(n):\n    t = n + 1\n    eğer t > 2: dön t * t\n    dön 0\nyaz yol(f(2))") == (
        "f(2) = 9\n    t = n + 1 = 2 + 1 = 3\n    eğer t > 2 = 3 > 2 = doğru\n    dön t * t = 3 * 3 = 9")


def test_iki_cagrinin_adimlari_karismaz():
    assert tek("fonksiyon f(n):\n    eğer n < 0: dön -n\n    dön n\nyaz yol(f(-7) + f(3))") == (
        "f(-7) + f(3) = 7 + 3 = 10\n    f(-7):\n    eğer n < 0 = -7 < 0 = doğru\n    dön -n = -(-7) = 7\n"
        "    f(3):\n    eğer n < 0 = 3 < 0 = yanlış\n    dön n = 3")


def test_yol_ekrana_yazdirmaz_ve_sonucu_degistirmez():
    kaynak = "fonksiyon f(n):\n    yaz n\n    dön n * 2\nx = f(3)\n"
    assert calistir(kaynak + "yaz x") == ["3", "6"]
    assert calistir(kaynak + "y = yol(x)\nyaz x") == ["3", "6"]


def test_yolun_yolu_cikarilmaz_ama_sonuc_dogrudur():
    assert tek("x = 1 + 1\nyaz yol(uzunluk(yol(x)))").splitlines()[-1] == "uzunluk(yol(x)) = 13"
    assert tek("f(a) = uzunluk(yol(a))\nyaz yol(f(5) + 1)") == (
        "f(5) + 1 = 5 + 1 = 6\n    dön uzunluk(yol(a)) = 5")


def test_uzun_yol_kesilir_ve_soylenir():
    kaynak = "fonksiyon f(n):\n" + "    n = n + 1\n" * 50 + "    dön n\nyaz yol(f(0))"
    gozlem = []
    yazi, = calistir(kaynak, gozlem=gozlem)
    assert len(yazi.splitlines()) == 41 and yazi.endswith("(yolun kalanı yazılmadı)") and gozlem[0]["kesildi"]
    uzun = tek("a = [" + ", ".join(["1111"] * 60) + "]\nyaz yol(topla(a) + 1)")
    assert uzun == "topla(a) + 1 = ... = 66661"


def test_derindeki_cagri_acilmazsa_soylenir():
    kaynak = "fonksiyon f(n):\n    eğer n < 1: dön 0\n    dön f(n - 1) + 1\nyaz yol(f({}))"
    assert "..." not in tek(kaynak.replace("{}", "2"))
    assert tek(kaynak.replace("{}", "9")).endswith("... (daha derindeki 1 çağrının içi açılmadı)")


def test_yol_hazir_alanlarla_da_gelir():
    gozlem = []
    calistir("x = 5\ny = x + 1\nz = yol(y)", gozlem=gozlem)
    assert gozlem == [{"tur": "yol", "satir": 3, "ifade": "y", "sonuc": 6, "kesildi": False, "acilmayan": 0, "satirlar": [
        {"derinlik": 0, "tur": "ata", "ad": "y", "asamalar": ["x + 1", "5 + 1", "6"]}]}]


def test_yol_yoksa_kayit_tutulmaz():
    assert not hazirla("x = 5\ny = x + 1").izli and hazirla("x = 5\nyaz path(x)").izli


def test_nereden():
    kaynak = "x = 5\ny: sayı = x + 1\ny += 2\nyaz nereden(y)"
    assert tek(kaynak) == "y = 8 (satır 3: y + 2; y = 6, satır 2)"
    assert tek("a = belirsiz\nb = a + 1\nc = b * 2\nyaz nereden(c)") == (
        "c = belirsiz (satır 3: b * 2; b = belirsiz, satır 2; belirsizlik satır 1'den geliyor)")
    assert calistir("fonksiyon f(a):\n    yaz nereden(a)\nf(3)") == ["a = 3 (f fonksiyonunun girdisi)"]


@pytest.mark.parametrize("cagri, dokunus", [
    ("sırala([3, 1, 2])", ["sırala([3, 1, 2]) = [1, 2, 3]", "elemanları baştan sona gezdi",
                           "1 < 3 = doğru", "2 < 1 = yanlış", "2 < 3 = doğru", "2 < 1 = yanlış"]),
    ("topla([3, 1.5])", ["topla([3, 1.5]) = 4.5", "elemanları baştan sona gezdi", "0 + 3 = 3", "3 + 1.5 = 4.5"]),
    ("uzunluk([7, 8])", ["uzunluk([7, 8]) = 2", "uzunluğuna baktı"]),
    ("ekle([1], 2)", ["ekle([1], 2) = [1, 2]", "elemanları baştan sona gezdi"]),
    ('büyük_harf("ali")', ['büyük_harf("ali") = "ALİ"', "dokunuş görünmüyor; yalnız girdi ve çıktı biliniyor"]),
    ("topla([1, belirsiz])", ["topla([1, belirsiz]) = belirsiz", "girdi belirsiz olduğu için çalıştırılmadı"]),
])
def test_dokunus(cagri, dokunus):
    assert [s.strip() for s in tek(f"yaz dokunuş({cagri})").splitlines()] == dokunus


def test_dokunus_alanlari_ve_siniri():
    gozlem = []
    yazi, = calistir(f"yaz dokunuş(topla({list(range(100))}))", gozlem=gozlem)
    assert yazi.endswith("... ve 61 dokunuş daha")
    (kayit,) = gozlem
    assert kayit["ad"] == "topla" and kayit["sonuc"] == 4950 and len(kayit["dokunuslar"]) == 101
    assert kayit["dokunuslar"][:2] == [{"islem": "gez"}, {
        "islem": "+", "sol": 0, "sag": 0, "sonuc": 0, "sol_yer": None, "sag_yer": ("eleman", 0, 0)}]


@pytest.mark.parametrize("ifade", ["dokunuş(5)", "dokunuş(f(1))", "yol()", "yol(1, 2)", "yol(yok)", "yol(1 / 0)",
                                   'dokunuş(topla(["a"]))', "dokunuş(yol(1))"])
def test_yanlis_kullanim(ifade):
    with pytest.raises(DilHatasi) as bilgi:
        calistir("f(x) = x\nyaz " + ifade)
    assert bilgi.value.satir == 2


def test_iki_dil():
    assert (calistir("x = 1 + 1\nprint path(x)\nprint touches(sort([2, 1]))")
            == calistir("x = 1 + 1\nyaz yol(x)\nyaz dokunuş(sırala([2, 1]))"))
