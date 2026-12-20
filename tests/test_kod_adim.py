"""Adım adım arama: gezerken bir durumu güncelleyen programlar örneklerden bulunur, rastgele sonuçlara program uydurulmaz."""

from __future__ import annotations

import json
import random
from itertools import groupby
from typing import Any

import pytest

from dal.core.birikim import Birikim
from dal.kod.cozucu import coz
from dal.kod.gorev import Gorev, yeni_girdiler
from dal.kod.istek import _python
from dal.kod.kesif import yorumla


def _seri(x: Any) -> int:
    b = c = 0
    for i in range(len(x)):
        c = c + 1 if i and x[i - 1] < x[i] else 1
        b = max(b, c)
    return b


def _ardisik(x: list[int]) -> int:
    return max(sum(x[i:j]) for i in range(len(x)) for j in range(i + 1, len(x) + 1))


def _fib(n: int) -> int:
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


def _coz(f: Any, girdiler: list[Any], ad: str = "x") -> Any:
    dil, anlam = _python()
    g = Gorev("deneme", "deneme", (ad,), tuple(((x,), f(x)) for x in girdiler))
    return coz(g, dil, anlam, en_cok=20_000, birikim=Birikim())


SERI = [[1, 2, 3, 1, 2], [5, 4, 3], [], [1, 3, 5, 7, 2, 9], [4], [2, 2, 3, 1, 5, 6, 8], [9, 1, 2, 2, 3, 4, 8, 9, 0],
        [3, 3, 3], [1, 2], [6, 7, 8, 9, 1, 2, 3]]


@pytest.mark.parametrize(("f", "girdiler"), [
    (_seri, SERI),
    (_ardisik, [[1, -2, 3, 4, -1], [-3, -1, -2], [5], [2, -1, 2, -5, 4], [-2, 1, -3, 4, -1, 2, 1, -5, 4], [8, -9, 3]]),
    (_fib, [0, 1, 2, 3, 5, 7, 10]),
    (lambda x: [k for k, _ in groupby(x)], [[1, 1, 2, 2, 1], [3], [], [4, 4, 4], [1, 2, 3, 3]]),
    (lambda x: list(dict.fromkeys(x)), [[3, 1, 3, 2, 1], [5], [], [2, 2, 9], [7, 1, 7, 4]]),
], ids=["artan seri", "ardışık toplam", "fibonacci", "komşu tekrar", "ilk görülme"])
def test_durumlu_program_bulunur(f: Any, girdiler: list[Any]) -> None:
    c = _coz(f, girdiler)
    assert c.bulundu and c.dogrulandi and c.aile == "adım adım" and not c.tutarsiz, c.kod
    _, anlam = _python()
    for (x,) in yeni_girdiler([(g,) for g in girdiler], 25, "t"):
        if not x and f is _ardisik:
            continue
        _, d, h = yorumla(c.govde, anlam, {"x": x}, c.parcalar)
        assert not h and d is not None and json.loads(d) == f(x), (x, c.kod)


def test_rastgele_sonuclara_guvenmez() -> None:
    """Kuralı olmayan örneklerde ya bulamaz ya da kanıtının zayıf olduğunu söyler; öğrenilmiş sayılmaz."""
    r = random.Random(3)
    for _ in range(1):
        sonuc = [r.randint(0, 9) for _ in range(6)]
        girdiler = [[r.randint(0, 9) for _ in range(5)] for _ in range(6)]
        c = _coz(lambda x, g=girdiler, s=sonuc: s[g.index(x)], girdiler)
        assert not c.saglam, c.kod


def test_ve_python_gibi_kisa_keser() -> None:
    from dal.kod.cumle import K, S, Y, _eylemler

    _, anlam = _python()
    bos = ("liste", [])
    govde = [[_eylemler()["dondur"], Y("ve", K("kucuk", S(0), S(0)), K("esit", K("indeks", bos, S(0)), S(1)))]]
    assert yorumla(govde, anlam)[1:] == ("false", False)
