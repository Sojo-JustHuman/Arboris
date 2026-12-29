"""gozle(): herhangi bir Python fonksiyonunun girdisine ne yaptığını izler."""
import random

import pytest

from dal.arb import dokunus
from dal.arb.dokunus import gozle


def test_islemlerin_yerleri():
    g = gozle(lambda a, b: (a + b) / 2, [4, 10])
    assert g["sonuc"] == 7.0 and g["sonuc_yer"] == ("dokunuş", 1)
    assert g["dokunuslar"] == [
        {"islem": "+", "sol": 4, "sag": 10, "sonuc": 14, "sol_yer": ("girdi", 0), "sag_yer": ("girdi", 1)},
        {"islem": "/", "sol": 14, "sag": 2, "sonuc": 7.0, "sol_yer": ("dokunuş", 0), "sag_yer": None}]


def test_ters_islem_sirayi_korur():
    (n,) = gozle(lambda a: 10 - a, [4])["dokunuslar"]
    assert (n["sol"], n["sag"], n["sonuc"], n["sol_yer"], n["sag_yer"]) == (10, 4, 6, None, ("girdi", 0))


def test_elemanin_yeri_ve_liste():
    g = gozle(lambda x: [x[1], x[0] * 2, 5], [[3, 8]])
    assert g["sonuc"] == [8, 6, 5] and g["sonuc_yer"] == [("eleman", 0, 1), ("dokunuş", 0), None]


@pytest.mark.parametrize("islev", [
    sorted, sum, max, min, lambda x: sorted(set(x)), lambda x: [a % 3 for a in x if a], lambda x: x[::-1],
    lambda x: sum(x) / len(x), lambda x: {a: abs(-a) for a in x}, lambda x: (x[0], round(x[1] / 7, 1)),
    lambda x: [list(range(int(abs(a)) % 4)) for a in x], lambda x: "-".join(str(a) for a in x), lambda x: divmod(int(x[0]), 3),
])
def test_izlemek_sonucu_ve_girdiyi_degistirmez(islev):
    r = random.Random(3)
    for _ in range(30):
        x = [r.choice([r.randint(-9, 9), r.randint(-9, 9) / 2]) for _ in range(r.randint(2, 6))]
        kopya = list(x)
        g = gozle(islev, [x])
        assert g["sonuc"] == islev(list(kopya)) and x == kopya


def test_hata_oldugu_gibi_yukselir_ve_is_sinirli(monkeypatch):
    with pytest.raises(ZeroDivisionError):
        gozle(lambda a: 1 / a, [0])
    monkeypatch.setattr(dokunus, "EN_COK_DOKUNUS", 10)
    with pytest.raises(dokunus.CokDokunus):
        gozle(lambda a: sum(a + i for i in range(100)), [1])


def test_ic_kopyada_hazir_cagrilar_gorunur():
    g = gozle(lambda x: sum(x) / len(x), [[3, 5]], ic=True)
    assert g["sonuc"] == 4 and [n.get("ad", n["islem"]) for n in g["dokunuslar"]] == ["sum", "len", "/"]
    assert g["dokunuslar"][0]["yerler"] == [("girdi", 0)] and g["dokunuslar"][2]["sag_yer"] == ("dokunuş", 1)


def test_ic_metin_islemleri_gorunur():
    g = gozle(lambda s: s.split("-", maxsplit=1)[-1].upper(), ["ab-cd-e"], ic=True)
    assert g["sonuc"] == "CD-E" and [n["ad"] for n in g["dokunuslar"]] == [".split", "al", ".upper"]
    assert g["dokunuslar"][1]["girdiler"] == [["ab", "cd-e"], -1]


def _karisik(s, n):
    t = "x" + s if s and s[0] == "a" else s[1:] + s[:1]
    if isinstance(n, int) and not isinstance(s, int) and t.startswith(("x", "b")):
        t += str(n) + f"{n:03d}"
    return [t, "-" in s, len(t), int("7") + n, divmod(n, 4), "%s|%d" % (s, n), "/".join([s, t]), s.replace("b", t)]


def _liste(x, k):
    y = list(x)
    y.append(k)
    y[0] = 7
    return x[-k:] + x[:-k], y, tuple(x), sorted(x)[::-1], max(x), k in x, (x or [1])[0], [a for a in x if a & 1], ~0 ^ k


@pytest.mark.parametrize("islev, uret", [
    (_karisik, lambda r: ["".join(r.choice("ab-x") for _ in range(r.randint(0, 5))), r.randint(-9, 9)]),
    (_liste, lambda r: [[r.randint(-5, 5) for _ in range(r.randint(1, 5))], r.randint(0, 5)]),
    (lambda x: (sorted(x, key=lambda a: a.lower()), "".join(x), {a: 1 for a in x}, "ab" in x),
     lambda r: [[r.choice(["ab", "B", "a", ""]) for _ in range(r.randint(0, 5))]]),
])
def test_ic_izlemek_sonucu_degistirmez(islev, uret):
    r = random.Random(5)
    for _ in range(200):
        girdi = uret(r)
        kopya = [list(x) if type(x) is list else x for x in girdi]
        g = gozle(islev, girdi, ic=True)
        assert repr(g["sonuc"]) == repr(islev(*kopya)) and girdi == kopya
