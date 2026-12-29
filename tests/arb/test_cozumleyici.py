import random
import re
from pathlib import Path

import pytest

from dal.arb import agac as A
from dal.arb.cozumleyici import cozumle
from dal.arb.hata import DilHatasi
from dal.arb.yazici import yaz_program

KOK = Path(__file__).resolve().parents[2]
KURALLAR = (KOK / "docs" / "ARB_DILI.md").read_text(encoding="utf-8")


def ornekler(tur):
    return re.findall(rf"```arb {tur}\n(.*?)```", KURALLAR, re.S)


DOGRU, YANLIS = ornekler("doğru"), ornekler("yanlış")
PROGRAMLAR = sorted((KOK / "tests" / "arb").glob("agac*/*.arb"))


def gidis_donus(kaynak):
    agac = cozumle(kaynak)
    for dil in ("tr", "en"):
        yazi = yaz_program(agac, dil)
        assert cozumle(yazi) == agac, yazi
        assert yaz_program(cozumle(yazi), dil) == yazi


@pytest.mark.parametrize("kaynak", DOGRU, ids=range(len(DOGRU)))
def test_dogru_ornek_okunur_ve_geri_yazilir(kaynak):
    gidis_donus(kaynak)


@pytest.mark.parametrize("kaynak", YANLIS, ids=range(len(YANLIS)))
def test_yanlis_ornek_reddedilir(kaynak):
    assert len(YANLIS) >= 25
    with pytest.raises(DilHatasi) as bilgi:
        cozumle(kaynak)
    assert bilgi.value.satir is not None


@pytest.mark.parametrize("yol", PROGRAMLAR, ids=lambda y: y.stem)
def test_program_gidis_donus(yol):
    gidis_donus(yol.read_text(encoding="utf-8"))


@pytest.mark.parametrize("kisa, uzun", [
    ("kare(x) = x * x", "fonksiyon kare(x):\n    dön x * x"),
    ("kare(x: sayı) -> sayı = x * x", "function kare(x: number) -> number: return x * x"),
    ("eğer n > 5: yaz n", "eğer n > 5:\n    yaz n"),
    ("her n notlar:\n    yaz n", "her n notlar içinde:\n    yaz n"),
    ("yaz notlar.süz(_ > 5).topla()", "yaz topla(süz(notlar, _ > 5))"),
    ("x += 1", "x = x + 1"),
    ("a[0] *= 2", "a[0] = a[0] * 2"),
])
def test_kisa_ve_uzun_yazim_ayni_agac(kisa, uzun):
    assert cozumle(kisa) == cozumle(uzun)


def test_hafta_orneginin_iki_yazimi_ve_iki_dili_ayni_agac():
    oku = lambda ad: cozumle((KOK / "tests" / "arb" / ad).read_text(encoding="utf-8"))
    uzun = oku("agac/hafta_ornegi_uzun.arb")
    assert uzun == oku("agac/hafta_ornegi_kisa.arb")
    assert uzun == cozumle(yaz_program(uzun, "en"))


@pytest.mark.parametrize("tr, en", [
    ("eğer doğru ve değil yanlış: yaz boş\ndeğilse eğer belirsiz: yaz 1\ndeğilse: yaz 2\nbelirsizse: yaz 3",
     "if true and not false: print none\nelse if unknown: print 1\nelse: print 2\nunsure: print 3"),
    ("her i 9..0 adım -3: atla\nx veya y sürece: çık",
     "for i in 9..0 step -3: continue\nwhile x or y: break"),
    ("izin: dosya\nfonksiyon f(a: metin, b: mantık) -> boş:\n    izin: dosya\n    gerekir: b\n    dön",
     "allow: file\nfunction f(a: text, b: bool) -> none:\n    allow: file\n    requires: b\n    return"),
    ("f(x: liste) = x\n    özellik: uzunluk(sonuç) == uzunluk(x)",
     "f(x: list) = x\n    property: length(result) == length(x)"),
])
def test_turkce_ve_ingilizce_ayni_agac(tr, en):
    assert cozumle(tr) == cozumle(en)
    assert yaz_program(cozumle(tr), "en") == yaz_program(cozumle(en), "en")
    assert cozumle(yaz_program(cozumle(en), "tr")) == cozumle(en)


def test_farkli_programlar_farkli_agac():
    assert cozumle("yaz 1") != cozumle("yaz 1.0")
    assert cozumle("yaz 1") != cozumle("yaz doğru")
    assert cozumle("yaz (1 - 2) - 3") == cozumle("yaz 1 - 2 - 3")
    assert cozumle("yaz 1 - (2 - 3)") != cozumle("yaz 1 - 2 - 3")
    assert (cozumle("eğer a:\n    yaz 1\ndeğilse:\n    eğer b: yaz 2")
            != cozumle("eğer a:\n    yaz 1\ndeğilse eğer b:\n    yaz 2"))


def test_agac_okunur_ve_degistirilir():
    agac = cozumle("x = 2\nyaz x * 10\n")
    agac.komutlar[0].ifade.deger = 7
    agac.komutlar[1].ifade.islec = "+"
    agac.komutlar.append(A.Yaz(A.Ad("x")))
    assert yaz_program(agac) == "x = 7\nyaz x + 10\nyaz x\n"


def test_dugumler_satir_ve_sutun_tasir():
    agac = cozumle("x = 1\nyaz x + 2")
    komut = agac.komutlar[1]
    assert (komut.satir, komut.sutun, komut.ifade.satir, komut.ifade.sutun) == (2, 1, 2, 7)


@pytest.mark.parametrize("kaynak, satir", [
    ("yaz 1\n    yaz 2", 2),
    ("eğer x:\n  yaz 1", 2),
    ("eğer x:\n        yaz 1", 2),
    ("eğer x:\nyaz 1", 1),
    ("eğer x:\n    yaz 1\n  yaz 2", 3),
    ("eğer x: yaz 1\n    yaz 2", 2),
    ("x = 1\n\neğer x:\n\n# boş\n", 3),
    ("f(x):\n    dön x", 1),
    ("fonksiyon f(x):\n    gerekir: x\nyaz 1", 1),
    ("fonksiyon f(x):\n  dön x", 2),
])
def test_bozuk_girinti_satiriyla_soylenir(kaynak, satir):
    with pytest.raises(DilHatasi) as bilgi:
        cozumle(kaynak)
    assert bilgi.value.satir == satir, bilgi.value


@pytest.mark.parametrize("kaynak, satir, sutun", [
    ("x = [1,\n2\nyaz x", 1, 5),
    ("yaz 1\nyaz (2 + (3\n)", 2, 5),
    ("yaz 1)", 1, 6),
    ("yaz [1)", 1, 7),
])
def test_parantez_hatasi_yeriyle_soylenir(kaynak, satir, sutun):
    with pytest.raises(DilHatasi) as bilgi:
        cozumle(kaynak)
    assert (bilgi.value.satir, bilgi.value.sutun) == (satir, sutun), bilgi.value


@pytest.mark.parametrize("kaynak", [
    "yaz 1\nf(2)\nf(x) = x", "f(x) = x\nf(x) = x", "eğer a:\n    f(x) = x", "eğer a: f(x) = x",
    "dön 1", "f(x) = x\n    yaz x", "her i 1..3:\n    f(x) = x", "f() = 1\n    özellik: -> 1",
    "f(sonuç) = 1\n    özellik: doğru", "f(a) = a\n    izin: dosya\n    örnek: 1 -> 1",
    "topla(x) = 1", "x = topla", "yaz a.b", "yaz nereden(1)", "yaz süz(_, doğru)",
    "her n:\n    yaz n", "for n notlar: yaz n", "for n in x içinde: yaz n", "her n x in: yaz n",
    "x < 1 while: atla", "f(a, a) = 1", "x: tam = 1", "yaz 1\nizin: dosya", "yaz 1..3",
    "while x: while y: atla", "(x) = 1", "f(x) = x:", "yaz [1,]", "yaz \"{a b}\"", "yaz \"{#}\"",
    "fonksiyon f():\n    yaz 1\n    gerekir: doğru", "her i 1..2:\n    f() = 1",
])
def test_yazim_yanlisi_reddedilir(kaynak):
    with pytest.raises(DilHatasi):
        cozumle(kaynak)


def test_metin_icindeki_bozuk_ifade_satir_ve_sutunla():
    with pytest.raises(DilHatasi) as bilgi:
        cozumle('yaz 1\nyaz "a {2 +} b"')
    assert (bilgi.value.satir, bilgi.value.sutun) == (2, 12)


@pytest.mark.parametrize("kaynak", [
    "yaz " + "(" * 5000 + "1" + ")" * 5000,
    "yaz " + "-" * 5000 + "1",
    "yaz " + "1+" * 5000 + "1",
    "yaz " + "2**" * 5000 + "1",
    "yaz " + "değil " * 5000 + "doğru",
    "yaz a" + ".f()" * 5000,
    "".join(" " * 4 * i + "eğer a:\n" for i in range(500)) + " " * 2000 + "yaz 1",
])
def test_asiri_derinlik_dil_hatasi_verir(kaynak):
    with pytest.raises(DilHatasi) as bilgi:
        cozumle(kaynak)
    assert bilgi.value.satir is not None


def test_sinirdaki_derinlik_geri_yazilir():
    gidis_donus("yaz a" + ".f()" * 99)
    gidis_donus("yaz " + "1 - (" * 99 + "1" + ")" * 99)
    gidis_donus("".join(" " * 4 * i + "eğer a:\n" for i in range(30)) + " " * 120 + "yaz 1")


# --- rastgele ağaçlar: ağaç -> yazı -> ağaç aynı kalır ---

def rastgele_ifade(r, derinlik, alt=False):
    if derinlik <= 0 or r.random() < 0.3:
        secenekler = [
            lambda: A.Sabit("tam", r.randrange(100)),
            lambda: A.Sabit("ondalık", r.choice([0.5, 2.0, 1e-7, 1e22])),
            lambda: A.Sabit("mantık", r.random() < 0.5),
            lambda: A.Sabit("boş", None),
            lambda: A.Ad(r.choice(["a", "İlk", "ığdır", "x_2"])),
            lambda: A.Metin(r.choice([[], ['a"b\\c{d}\n\t#'], ["t: ", A.Ad("a")]])),
        ]
        if alt:
            secenekler.append(lambda: A.BuEleman())
        return r.choice(secenekler)()
    e = lambda: rastgele_ifade(r, derinlik - 1, alt)
    return r.choice([
        lambda: A.Ikili(r.choice(["+", "-", "*", "/", "//", "%", "**", "==", "<", ">=", "ve", "veya"]), e(), e()),
        lambda: A.Tekli(r.choice(["-", "değil"]), e()),
        lambda: A.Liste([e() for _ in range(r.randrange(3))]),
        lambda: A.Sira(e(), e()),
        lambda: A.Cagri("g", [e() for _ in range(r.randrange(3))]),
        lambda: A.Cagri(r.choice(["süz", "eşle"]), [e(), rastgele_ifade(r, derinlik - 1, True)], True),
    ])()


def rastgele_blok(r, derinlik):
    e = lambda: rastgele_ifade(r, 4)
    b = lambda: rastgele_blok(r, derinlik - 1)
    secenekler = [
        lambda: A.Yaz(e()),
        lambda: A.Ata(A.Ad("x"), e(), r.choice([None, "sayı", "boş"])),
        lambda: A.Ata(A.Sira(A.Ad("x"), e()), e()),
        lambda: A.CagriKomutu(A.Cagri("g", [e()])),
    ]
    if derinlik > 0:
        secenekler += [
            lambda: A.Eger([A.Kol(e(), b()) for _ in range(r.randrange(1, 3))],
                           r.choice([None, b()]), r.choice([None, b()])),
            lambda: A.Her("i", r.choice([A.Ad("a"), A.Aralik(A.Sabit("tam", 1), A.Ad("n"), True),
                                         A.Aralik(A.Ad("n"), A.Sabit("tam", 1), False,
                                                  A.Tekli("-", A.Sabit("tam", 2)))]), b()),
            lambda: A.Surece(e(), b()),
        ]
    return [r.choice(secenekler)() for _ in range(r.randrange(1, 4))]


def test_rastgele_agaclar_iki_dilde_geri_okunur():
    r = random.Random(1)
    for _ in range(600):
        agac = A.Program([], rastgele_blok(r, 3))
        for dil in ("tr", "en"):
            yazi = yaz_program(agac, dil)
            assert cozumle(yazi) == agac, yazi


def test_rastgele_yazi_yalniz_dil_hatasi_verir():
    r = random.Random(2)
    parcalar = ["eğer", "her", "for", "in", "yaz", "fonksiyon", "gerekir", "örnek", "izin", "dön",
                "sürece", "değilse", "x", "f", "topla", "1", "2.5", '"a{x}"', "(", ")", "[", "]",
                ":", "=", "+", "-", "*", "**", "..", ".", ",", "->", "_", "#", "\n", "\n    ", " ", " "]
    for _ in range(20000):
        kaynak = "".join(r.choice(parcalar) + r.choice(["", " "]) for _ in range(r.randrange(1, 25)))
        try:
            agac = cozumle(kaynak)
        except DilHatasi as hata:
            assert hata.satir is not None and hata.duzeltme, repr(kaynak)
        else:
            assert cozumle(yaz_program(agac)) == agac, repr(kaynak)
