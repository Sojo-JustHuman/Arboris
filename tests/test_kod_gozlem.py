# ruff: noqa: B905, RUF007, SIM110 (öğrenilecek fonksiyonlar bilerek düz yazıldı)
"""Bilinmeyen fonksiyonu gözleyerek öğrenme (kod/gozlem.py)."""
import random

import pytest

from dal.arb.dokunus import gozle
from dal.kod import gozlem as G


def _kademe(x):
    if x < 18:
        return 0
    if x < 65:
        return x * 2
    return -1


def _say(liste, k):
    n = 0
    for x in liste:
        if x > k:
            n += 1
    return n


def _var_mi(liste):
    for x in liste:
        if x > 7:
            return True
    return False


def _en_uzun_artis(liste):
    en = 0
    for a, b in zip(liste, liste[1:]):
        if b - a > en:
            en = b - a
    return en


def _etiket(ad, no):
    return f"{ad}@{no}" if ad.startswith("x") else ad.upper()


OGRENILEN = [
    (lambda a, b: (a + b) / 2, 2), (_kademe, 1), (lambda x, a, b: max(a, min(x, b)), 3), (lambda a: ~a & 7, 1),
    (lambda x: sum(x) / len(x), 1), (_say, 2), (max, 1), (sum, 1), (lambda x: max(x) - min(x), 1), (_var_mi, 1),
    (lambda x: [b - a for a, b in zip(x, x[1:])], 1), (lambda x: [a * 2 for a in x if a % 2 == 0], 1),
    (lambda x: x[::-1], 1), (lambda a, b: sum(x * y for x, y in zip(a, b)), 2), (lambda x: x[0] if x else None, 1),
    (lambda x: [i * a for i, a in enumerate(x)], 1), (_en_uzun_artis, 1), (_etiket, 2),
    (lambda s: s.split(".")[-1].lower(), 1), (lambda s: s if s.endswith("/") else s + "/", 1), (lambda x, k: x[-k:] + x[:-k], 2),
]


@pytest.mark.parametrize("f, n", OGRENILEN, ids=map(str, range(len(OGRENILEN))))
def test_izleyerek_ogrenir_ve_gormedigi_girdide_tutar(f, n):
    o = G.ogren(f, n, gozle=gozle)
    assert o.anlasildi and o.nasil == "izleyerek", o.aciklama
    sayi, yanlis = G.tutuyor(f, o.kod, G._girdiler(o.turler, random.Random(99), 200))
    assert yanlis is None and sayi > 60, (yanlis, o.kod)


def test_uzun_listede_de_tutar():
    o = G.ogren(_say, 2, gozle=gozle)
    p = G.calistirilir(o.kod)
    x = [random.Random(4).randint(-1000, 1000) for _ in range(300)]
    assert p(x, 20) == _say(x, 20) and p([], 1) == 0


def test_kod_okunmaz_yalniz_calistirilir():
    class Yalniz:  # kaynağı da kod nesnesi de olmayan bir şey
        def __call__(self, a, b):
            return a * 3 - b
    assert "(x0 * 3) - x1" in G.ogren(Yalniz(), 2, gozle=gozle).kod


def test_anlamadigini_soyler():
    import math
    for f in (math.ceil, math.sin, lambda x: hash(str(x)) % 97):
        o = G.ogren(f, 1, gozle=gozle)
        assert not o.anlasildi and not o.kod and "anlayamadım" in o.aciklama


def test_gorulmeyen_kol_bildirilir():
    def f(x):
        return 1 if abs(x) >= 0 else x  # öbür kola girilemez
    o = G.ogren(f, 1, gozle=gozle)
    assert o.anlasildi and o.gorulmeyen_kol and "öbür durumda" in o.aciklama
    assert not G.ogren(_kademe, 1, gozle=gozle).gorulmeyen_kol


def test_yanlis_program_kabul_edilmez_ve_yanildigi_girdi_ornek_olur():
    sorulan = []

    def ara(adlar, ornekler, sabitler):
        sorulan.append(list(ornekler))
        return "def f(x0):\n    return x0\n"
    o = G.ogren(lambda x: x if x < 90 else 0, 1, ara=ara)
    assert not o.anlasildi and len(sorulan) == 3
    assert len(sorulan[1]) == len(sorulan[0]) + 1 and sorulan[1][-1][0][0] >= 90


def test_izleyici_yoksa_girdi_ciktidan_arar():
    o = G.ogren(lambda a, b: a - b, 2, ara=lambda *_: "def f(x0, x1):\n    return x0 - x1\n")
    assert o.anlasildi and o.nasil == "deneyerek" and "kanıt değil" in o.aciklama


def test_turler():
    r = random.Random(0)
    assert G.turleri_bul(lambda x: x / 2, 1, r) == ("sayı",)
    assert G.turleri_bul(lambda x: list(range(x)), 1, r) == ("tam sayı",)
    assert G.turleri_bul(lambda s, n: s.upper() * n, 2, r) == ("metin", "tam sayı")
    assert G.turleri_bul(lambda x: x.yok, 1, r) == ()
    assert G.ogren(lambda x: x.yok, 1).aciklama.startswith("Anlayamadım")


def test_ayni_turleri_karistirmaz():
    assert G.ayni(1, 1.0) and G.ayni(0.1 + 0.2, 0.3) and G.ayni([1, "a"], [1, "a"])
    assert not G.ayni(1, True) and not G.ayni([1], (1,)) and not G.ayni([1, 2], [1]) and not G.ayni("1", 1)


def test_fonksiyonun_degistirdigi_girdi_bozulmaz():
    def f(x):
        x.append(1)
        return len(x)
    girdi = ([5],)
    assert G.dene(f, girdi) == (True, 2) and girdi == ([5],)


def test_komut(tmp_path, capsys):
    from dal.kod.__main__ import main
    d = tmp_path / "x.py"
    d.write_text("def kat(a):\n    return a * 3\n\ndef cok(a, b, c, d):\n    return a\n", encoding="utf-8")
    assert main(["ogren", str(d)]) == 0
    c = capsys.readouterr().out
    assert "return (x0 * 3)" in c and "== cok" in c and "1, 2 ya da 3" in c
    assert main(["ogren", str(d), "yok"]) == 1 and main(["ogren"]) == 1
