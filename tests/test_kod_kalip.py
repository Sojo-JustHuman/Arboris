"""Tanınmayan işlem kalıp olarak öğrenilir; sınırı denenerek bulunur, kapalı işlemler giremez."""

import ast

import pytest

from dal.core import degerler as D
from dal.core.birikim import Parca, deger_turu, ortak_tur
from dal.kod import kalip as K
from dal.kod.taslar import tas_calistir, tas_coz, tas_yaz


def _bosalt(s):
    yazi, ic = K.bosalt(ast.parse(s, mode="eval").body)
    return yazi, [ast.unparse(x) for x in ic]


@pytest.mark.parametrize("ifade, yazi, ic", [
    ("a ** 2", "_0 ** 2", ["a"]), ("a ** b", "_0 ** _1", ["a", "b"]), ("(a + 1) ** f(b)", "_0 ** _1", ["a + 1", "f(b)"]),
    ("s.replace(x, '-')", "_0.replace(_1, '-')", ["s", "x"]), ("sorted(a, reverse=b)", "sorted(_0, reverse=_1)", ["a", "b"]),
    ("a[b:c + 1]", "_0[_1:_2]", ["a", "b", "c + 1"]), ("f'{a:>{b}}!'", "f'{_0:>{_1}}!'", ["a", "b"]),
    ("(a, -1, 'x')", "(_0, -1, 'x')", ["a"]), ("a is not None", "_0 is not None", ["a"]), ("{a: 1}", "{_0: 1}", ["a"]), ("a or 'yok'", "_0 or 'yok'", ["a"]),
    ("'{} {ad!r:>4}'.format(a, ad=b)", "'{} {ad!r:>4}'.format(_0, ad=_1)", ["a", "b"]),
])
def test_degisen_yerler_bosalir_sabitler_kalir(ifade, yazi, ic):
    assert _bosalt(ifade) == (yazi, ic)


@pytest.mark.parametrize("ifade", [
    "open(a)", "eval(a)", "__import__('os')", "getattr(a, 'x')", "a.__class__", "a.__len__()", "a.real", "a.format(b)",
    "lambda: a", "[x for x in a]", "a if b else c", "a < b < c", "(yield a)", "max(*a)", "bilinmeyen(a)", "a.b.c",
    "(a, b, c, d, e, f, g, h, i)", "'{0.x}'.format(a)", "'{0[x]}'.format(a)", "'{:{0.x}}'.format(a)", "'{'.format(a)", "'{}'.format_map(a)", "globals()", "(b := a)",
])
def test_kapali_ve_tek_islem_olmayan_giremez(ifade):
    with pytest.raises(K.Kapali):
        K.bosalt(ast.parse(ifade, mode="eval").body)


@pytest.mark.parametrize("yazi", ["__import__('os').getcwd()", "open('x')", "_0 ** _0", "_0 ** (_1 ** _2)", "x0 ** 2", "_1 ** _0"])
def test_hafizadan_gelen_kalip_da_elekten_gecer(yazi):
    with pytest.raises(K.Kapali):
        tas_calistir(f"py|=|{yazi}|0,10000", [1, 1, 1][:yazi.count("_0") + yazi.count("_1")])


def test_verilen_agac_degismez():
    d = ast.parse("(a + 1) ** b", mode="eval").body
    K.bosalt(d)
    assert ast.unparse(d) == "(a + 1) ** b"


@pytest.mark.parametrize("yazi, sinir", [
    ("_0 ** 2", (0, 10_000)), ("_0 ** _1", (1_000, 10_000)), ("1 << _0", (10_000, 10_000)), ("_0 & _1", (0, 10_000)),
    ("_0.replace(_1, _2)", (0, 1_000)), ("(_0, _1)", (0, 10_000)), ("None", (0, 10_000)), ("[0] * _0", (1_000_000, 10_000)), ("' ' * _0", (1_000_000, 10_000)),
])
def test_sinir_denenerek_bulunur(yazi, sinir):
    assert K._sinir(yazi) == sinir


def test_kucuk_bir_deger_buyumeyi_actiysa_gorulur():
    assert K._sinir("pow(_0, _1, _2)")[0] == 1_000  # üçüncüsü None iken sınırsız büyür


@pytest.mark.parametrize("yazi", ["_0.append(_1)", "_0.sort()", "_0.reverse()", "_0.olmayan()", "bytes(_0)", "9 ** 9 ** 9", "_0 * 10000000"])
def test_degistiren_calismayan_ve_hep_buyuyen_ogrenilmez(yazi):
    with pytest.raises(K.Kapali):
        K.adlandir(yazi)


def test_deneme_bilgisayarin_bellegini_doldurmaz(monkeypatch):
    # büyüyen işlemde bir sonraki basamak en çok on katıdır: hiçbir deneme 100 milyon elemana varmaz
    from dal.kod import kum_havuzu as kh
    monkeypatch.setattr(kh, "BELLEK", 10**9)  # sınırdan değil, basamaklardan yakalanmalı
    s = K._dene("[0] * _0", [(0, n, 10) for n in K.SAYILAR if n <= 10**7], 4.0)
    assert s is not None and s[1] == 10**6
    assert all(b <= a * 10 for a, b in zip(K.SAYILAR, K.SAYILAR[1:], strict=False) if a < 10**7)


def test_sure_bitince_onceki_basamak_sinirdir(monkeypatch):
    def dene(yazi, basamaklar, sure):
        return None if len(basamaklar) > 1 or basamaklar[0][1] > 100 else [5, *basamaklar[0][1:]]
    monkeypatch.setattr(K, "_dene", dene)
    K._sinir.cache_clear()
    assert K._sinir("_0 + 0 * _1") == (100, 10_000)
    # süre bitince tek tek denenir; büyüyen basamak da orada durdurur
    monkeypatch.setattr(K, "_dene", lambda y, b, s: None if len(b) > 1 else [5, *(b[0][1:] if b[0][1] < 100 else (0, 0))])
    assert K._sinir("_0 + 2 * _1") == (10, 10_000)
    monkeypatch.setattr(K, "_dene", lambda *a: None)
    assert K._sinir("_0 + 1 * _1") is None
    K._sinir.cache_clear()


def test_sinirin_disi_hata_ici_sonuc():
    ad = "py|=|_0 ** _1|1000,100"
    assert tas_calistir(ad, [2, 1000]) == 2**1000 and tas_calistir(ad, [-1000, 2]) == 10**6
    for a in ([2, 1001], [-1001, 2]):
        with pytest.raises(ValueError):
            tas_calistir(ad, a)
    assert tas_calistir("py|=|_0 ** 2|0,100", [10**15]) == 10**30
    with pytest.raises(ValueError):
        tas_calistir("py|=|_0 ** 2|0,100", [1 << 200_000])
    with pytest.raises(ValueError):
        tas_calistir("py|=|(_0,)|0,100", ["a" * 101])
    with pytest.raises(ValueError):  # addaki sınır büyütülmüş olsa da en uzun dizi değişmez
        tas_calistir("py|=|(_0,)|0,999999", ["a" * 10_001])


@pytest.mark.parametrize("yazi, arg", [("_0.encode()", "a"), ("reversed(_0)", [1]), ("_0 ** 0.5", -4), ("_0.zfill(20000)", "a")])
def test_tanimadigi_ya_da_cok_uzun_deger_hatadir(yazi, arg):
    with pytest.raises(TypeError):
        tas_calistir(f"py|=|{yazi}|0,10000", [arg])


@pytest.mark.parametrize("yazi, args, beklenen", [
    ("_0 ** 2", ["x + 1"], "((x + 1) ** 2)"), ("_0 ** 2", ["-x"], "((-x) ** 2)"), ("(_0, _1)", ["a", "b"], "(a, b)"),
    ("_0.replace('_0', _1)", ["a + b", "c"], "(a + b).replace('_0', c)"), ("f'{_0}'", ["x"], "f'{x}'"), ("_0 | _1", ["a", "b"], "(a | b)"),
])
def test_yazilis(yazi, args, beklenen):
    assert tas_yaz(K.adlandir(yazi), args) == beklenen


def test_ad_cizgi_tasir_ve_insana_gosterilir():
    ad = K.adlandir("_0.replace('|', '|2,3')")
    assert K.kalip_coz(ad)[0] == "_0.replace('|', '|2,3')" and tas_calistir(ad, ["a|b"]) == "a|2,3b"
    assert tas_coz(K.adlandir("_0 | _1")) == (False, "(a | b)")


@pytest.mark.parametrize("v", [
    (1, 2), [1, 2], ((), [()], {"a": (1,)}), {1: "a", (1, 2): [3]}, {1, 2}, frozenset({"a"}), None, True, 2.5, "ş", {"@": 1, "=": [2]}, {"a": 1},
])
def test_deger_turuyle_geri_gelir(v):
    geri = D.oku(D.yaz(v))
    assert geri == v and type(geri) is type(v) and repr(D.oku(D.yaz(v))) == repr(geri)


def test_deger_ayrintilari():
    assert D.yaz([1, "a", None, {"b": 2}]) == '[1, "a", null, {"b": 2}]'  # eski kayıtların yazılışı değişmez
    assert D.yaz(set([0, 8])) == D.yaz(set([8, 0])) and type(D.oku(D.yaz((True,)))[0]) is bool
    assert not D.taninir({1: 2j}) and not D.taninir({2j: 1}) and not D.taninir(2j) and not D.taninir([b"a"]) and D.taninir(((1,), {2: None}))
    with pytest.raises(TypeError):
        D.yaz(2j)
    assert deger_turu((1,)) == "demet" and ortak_tur([(1,), (2, 3)]) == "demet"
    assert Parca("kod", "a", (), [], ornekler=[[[1], (1, 2)]]).bilgi()["examples"] == [[[1], {"@": "tuple", "=": [1, 2]}]]


def test_yuzeyde_kume_hata_sayilir():
    from dal.kod.istek import _python
    from dal.kod.kesif import yorumla
    anlam = _python()[1]
    dondur = next(e for e, k in anlam.items() if k == "dondur")
    govde = [[dondur, ("parca", "py|=|{_0}|0,10", ("sayi", 4))]]
    assert yorumla(govde, anlam) == ("", None, True)
    assert D.oku(yorumla(govde, anlam, turuyle=True)[1]) == {4}
