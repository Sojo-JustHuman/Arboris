"""Değişken, hesap, mantık, metin, eğer ve fonksiyonlar (görev 7–11, 17, 18)."""
import itertools
import random

import pytest

from dal.arb import calistirici
from dal.arb.calistirici import calistir, hazirla
from dal.arb.hata import DilHatasi


def tek(kaynak):
    (satir,) = calistir(kaynak)
    return satir


def hatasi(kaynak):
    with pytest.raises(DilHatasi) as bilgi:
        calistir(kaynak)
    assert all(v not in (None, "") for v in bilgi.value.alanlar().values()), bilgi.value.alanlar()
    return bilgi.value


@pytest.mark.parametrize("ifade, sonuc", [
    ("2 + 3 * 4", "14"), ("(2 + 3) * 4", "20"), ("2 ** 3 ** 2", "512"), ("-2 ** 2", "-4"), ("2 ** -1", "0.5"),
    ("6 / 3", "2"), ("7 / 2", "3.5"), ("-7 // 2", "-4"), ("-7 % 3", "2"), ("7 % -3", "-2"),
    ("10 - 3 - 2", "5"), ("100000000000000000000 / 10", "10000000000000000000"),
    ('"a" + "b"', "ab"), ('"iki" + belirsiz', "belirsiz"), ("belirsiz * 0", "belirsiz"),
    ("1 < 2", "doğru"), ("2 <= 2", "doğru"), ("3 > 4", "yanlış"), ("3 >= 4", "yanlış"), ("belirsiz < 1", "belirsiz"),
    ("1 == doğru", "yanlış"), ("1 == 1.0", "doğru"), ('"1" != 1', "doğru"), ("boş == boş", "doğru"),
    ("[1, belirsiz] == [2, 5]", "yanlış"), ("[1, belirsiz] == [1, 5]", "belirsiz"), ("[1] == [1, belirsiz]", "yanlış"),
    ("[1, [2]] == [1, [2.0]]", "doğru"), ("uzunluk([1, belirsiz])", "2"), ('uzunluk("ığdır")', "5"),
    ("topla([1, 2.5])", "3.5"), ("topla([])", "0"), ("topla([1, belirsiz])", "belirsiz"),
    ("ekle([1], belirsiz)", "[1, belirsiz]"), ("sırala([3, -1, 2.5])", "[-1, 2.5, 3]"), ("sırala([])", "[]"),
    ("sırala([2, belirsiz])", "belirsiz"), ('büyük_harf("ışık izi")', "IŞIK İZİ"), ('küçük_harf("IŞIK İZİ")', "ışık izi"),
    ("[4, 5, 6][2.0]", "6"), ("[[1, 2], 3][0][1]", "2"),
])
def test_deger(ifade, sonuc):
    assert tek("yaz " + ifade) == sonuc


@pytest.mark.parametrize("ifade", [
    "1 / 0", "1 // 0", "1 % 0", "0 ** -1", "(-8) ** 0.5", "10 ** 10 ** 10", "10.0 ** 400", '1 < "a"', '"a" < "b"',
    "1 ve doğru", "doğru ve 1", "değil 1", "topla(5)", 'topla(["a"])', 'sırala(["b", "a"])', "[1][1]", "[1][-1]",
    "[1][0.5]", "[1][belirsiz]", "5[0]", "uzunluk(5)", "büyük_harf(5)", "uzunluk([1], 2)", "ekle(1, 2)",
])
def test_hata(ifade):
    assert hatasi("yaz " + ifade).satir == 1


def test_mantigin_butun_eslesmeleri():
    bilinen = {"doğru": True, "yanlış": False}
    for a, b in itertools.product(("doğru", "yanlış", "belirsiz"), repeat=2):
        for islec, islem in (("ve", all), ("veya", any)):
            # Belirsizin yerine iki değeri de koy: sonuç hep aynıysa bilinir.
            olasi = {islem((x, y)) for x in ([bilinen[a]] if a in bilinen else [True, False])
                     for y in ([bilinen[b]] if b in bilinen else [True, False])}
            beklenen = "belirsiz" if len(olasi) == 2 else "doğru" if olasi == {True} else "yanlış"
            assert tek(f"yaz {a} {islec} {b}") == beklenen, (a, islec, b)
    assert calistir("yaz değil doğru\nyaz değil yanlış\nyaz değil belirsiz") == ["yanlış", "doğru", "belirsiz"]


def test_gereksiz_yan_calismaz():
    assert calistir("yaz yanlış ve 1 / 0 == 1\nyaz doğru veya 1 / 0 == 1") == ["yanlış", "doğru"]


def rastgele(r, derinlik):
    if derinlik == 0 or r.random() < 0.2:
        return str(r.randint(0, 9))
    a, b = rastgele(r, derinlik - 1), rastgele(r, derinlik - 1)
    return r.choice([f"({a} {r.choice(['+', '-', '*', '//', '%'])} {b})", f"-({a})", f"{a} + {b} * {a}"])


def test_rastgele_hesap_python_ile_ayni():
    r, denenen = random.Random(1), 0
    for _ in range(600):
        ifade = rastgele(r, 4)
        try:
            beklenen = str(eval(ifade))
        except ZeroDivisionError:
            hatasi("yaz " + ifade)
            continue
        assert tek("yaz " + ifade) == beklenen, ifade
        assert tek(f"yaz yol({ifade})").rpartition(" = ")[2] == beklenen, ifade  # yol da aynı sonuca varır
        denenen += 1
    assert denenen > 200


def test_degisken():
    assert calistir('x = 5\nx += 1\nx -= 2\nx *= 6\nx /= 8\nyaz x\nad: metin = "Ada"\nad = belirsiz\nyaz ad') == ["3", "belirsiz"]
    assert "sayaç" in hatasi("sayaç = 1\nyaz sayac").duzeltme
    assert hatasi("x += 1").tur == "ad"
    assert hatasi('x: sayı = 1\nx = "a"').satir == 2
    assert hatasi("x: sayı = 1\nx: metin = belirsiz").satir == 2


def test_eger_kollari():
    kaynak = ("eğer x > 9: yaz 1\ndeğilse eğer x > 5: yaz 2\ndeğilse: yaz 3\nbelirsizse: yaz 4")
    assert [tek(f"x = {x}\n{kaynak}") for x in ("10", "6", "0", "belirsiz")] == ["1", "2", "3", "4"]
    assert calistir("eğer yanlış: yaz 1") == []
    assert hatasi("eğer belirsiz: yaz 1\ndeğilse: yaz 2").cikti == []
    assert hatasi("eğer 1: yaz 1").tur == "tür"


def test_fonksiyon():
    assert calistir("""
fakt(n) = n
fonksiyon fak(n: sayı) -> sayı:
    eğer n <= 1: dön 1
    dön n * fak(n - 1)
fonksiyon selam(ad):
    yaz "merhaba {ad}"
x = 1
fonksiyon değiştir(x):
    x = x + 1
    dön x
yaz fak(5)
selam("Ada")
yaz selam("Can")
yaz değiştir(7) + x
""") == ["120", "merhaba Ada", "merhaba Can", "boş", "9"]


@pytest.mark.parametrize("kaynak, tur", [
    ("f(1)\nf(x) = x", "yazım"), ("f(x) = x\nyaz f()", "girdi"), ("f(x) = x\nyaz f(1, 2)", "girdi"),
    ("f(x: sayı) = x\nyaz f(\"a\")", "tür"), ("f(x) -> sayı = \"a\"\nyaz f(1)", "tür"),
    ("y = 1\nf(x) = x + y\nyaz f(1)", "ad"), ("f(x) = f(x)\nyaz f(1)", "sınır"), ("f(x) = x\nf(x) = 2", "yazım"),
    ("f(x) = x\n    gerekir: x > 0\nyaz f(0)", "şart"), ("f(x) = x\n    gerekir: x > 0\nyaz f(belirsiz)", "şart"),
    ("f(x) = x\n    örnek: 2 -> 3", "örnek"), ("f(x) = x\n    örnek: 1 -> doğru", "örnek"),
])
def test_fonksiyon_hatasi(kaynak, tur):
    assert hatasi(kaynak).tur == tur


def test_ornek_tanimlanirken_sessizce_calisir():
    assert calistir("fonksiyon f(x):\n    örnek: 0.1 -> 0.3\n    yaz x\n    dön x + 0.2\nyaz f(1)") == ["1", "1.2"]


def test_adim_siniri(monkeypatch):
    monkeypatch.setattr(calistirici, "ADIM_SINIRI", 500)
    kaynak = "fonksiyon fib(n):\n    eğer n < 2: dön n\n    dön fib(n - 1) + fib(n - 2)\nyaz fib({})"
    assert calistir(kaynak.replace("{}", "8")) == ["21"]
    assert hatasi(kaynak.replace("{}", "30")).tur == "sınır"


def test_program_tekrar_calisinca_bastan_baslar():
    program = hazirla("f(x) = x\nx = 1\nx += 1\nyaz x")
    assert program.calistir() == program.calistir() == ["2"]
