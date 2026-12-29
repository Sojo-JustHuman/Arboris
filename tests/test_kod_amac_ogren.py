"""Adı belli fonksiyonlardan amaç öğrenme ve çevreyle birleştirme (kod/amac_ogren.py)."""
import ast

import pytest

from dal.kod import amac as A
from dal.kod import amac_ogren as O


def paket(kok, ad, i):
    """Toplayan işlevlere hep 'topla', en büyüğü bulanlara 'zirve' denen küçük bir paket."""
    k = kok / ad
    k.mkdir()
    (k / "__init__.py").write_text("", encoding="utf-8")
    (k / "arac.py").write_text("\n".join(
        f"def topla_{ad}{chr(97 + j)}{ad}(p):\n    t = 0\n    for q in p:\n        t += q\n    return t\n"
        f"def zirve_{ad}{chr(97 + j)}{ad}(p):\n    e = p[0]\n    for q in p:\n        if q > e:\n            e = q\n    return e\n"
        for j in range(6)), encoding="utf-8")
    (k / "kullan.py").write_text("from .arac import *\nfrom .arac import " + ", ".join(
        f"topla_{ad}{chr(97 + j)}{ad}" for j in range(6)) + "\n" + "\n".join(
        f"def is{j}(veri):\n    sonuc = topla_{ad}{chr(97 + j)}{ad}(veri)\n    return sonuc\n" for j in range(6)), encoding="utf-8")
    return k


@pytest.fixture(scope="module")
def satirlar(tmp_path_factory):
    kok = tmp_path_factory.mktemp("paketler")
    return [x for i, ad in enumerate(("aa", "bb", "cc", "dd", "ee", "ff")) for x in O.oku(paket(kok, ad, i))]


@pytest.fixture(scope="module")
def bilgi(satirlar):
    return O.ogren(satirlar)


def fonk(kaynak):
    return ast.parse(kaynak).body[0]


TOPLAR = "def gizem(m):\n    s = 0\n    for y in m:\n        s += y\n    return s\n"
BULUR = "def gizem(m):\n    b = m[0]\n    for y in m:\n        if y > b:\n            b = y\n    return b\n"


def test_ozellikler_ad_ve_aciklama_sizdirmaz():
    o = O.ozellikler(fonk('def kdv_ekle(tutar):\n    "kdv ekler"\n    kdv_ekle_sonucu = round(tutar * 1.2)\n'
                          '    return kdv_ekle_sonucu\n'))
    assert {"girdi:tutar", "çağrı:round", "iş:round", "işlem:Mult", "sabit:1.2", "dönen:Name"} <= o
    assert not any("kdv" in x or "ekle" in x for x in o)


def test_oku_cagrilari_ve_adi_ayirir(satirlar):
    x = next(x for x in satirlar if x.ad.startswith("topla_aa"))
    y = next(x for x in satirlar if x.ad.startswith("zirve_aa"))
    assert x.cagri == 1 and ("sonucun adı", "sonuc") in x.kanitlar and ("verilen", "veri") in x.kanitlar
    assert y.cagri == 0 and ("dosya adı", "arac") in y.kanitlar
    assert x.paket == "aa" and x.yer == "aa/arac.py" and "topla" in x.adlar
    assert not any("topla" in ad for _, ad in x.kanitlar)


def test_yapidan_ad_ogrenir(tmp_path, bilgi):
    """Adı ve çevresi hiçbir şey söylemeyen fonksiyona yalnız yapısından doğru sözcük."""
    (tmp_path / "z.py").write_text(TOPLAR + BULUR.replace("gizem", "gizem2"), encoding="utf-8")
    p = A.Proje(tmp_path)
    for f, dogru in zip(p.agac(tmp_path / "z.py").body, ("topla", "zirve"), strict=True):
        s = bilgi.yapidan(O.satir(p, tmp_path / "z.py", f, [], 0))
        assert max(s, key=s.get) == dogru


def test_iki_paketten_azinda_gecen_sozcuk_ogrenilmez(satirlar, bilgi):
    assert {"topla", "zirve"} <= set(bilgi.siklik)
    b = O.Bilgi()
    O._say([x for x in satirlar if x.paket == "aa"], b)
    assert b.siklik == {} and b.baglar == {}


def test_tutar():
    assert O.tutar("merged", ["merge"]) and O.tutar("ortalama", ["ortalaması"]) and O.tutar("ad", ["ad"])
    assert not O.tutar("is", ["isim"]) and not O.tutar("sort", ["sorted"]) and not O.tutar("toplam", ["zirve"])


def test_sira_ve_oran(bilgi):
    x = O.Satir("g", [("sonucun adı", "borc")], {"işlem:Add"}, {"borc": 2.0}, 1)
    s = bilgi.sirala(x)
    assert abs(sum(p for _, p in s) - 1) < 1e-9 and [p for _, p in s] == sorted((p for _, p in s), reverse=True)
    b = O.Bilgi(oranlar={"True": [(0.4, 0.2), (0.9, 0.7)]}, esik={"True": 0.8})
    assert [b.soyler(x, [("a", g)]) for g in (0.7, 0.8, 0.9)] == [False, True, True]
    assert [b.oran(x, [("a", g)]) for g in (0.3, 0.4, 0.8, 1.0)] == [0.2, 0.2, 0.7, 0.7]
    x.cagri = 0
    assert b.oran(x, [("a", 0.3)]) == 0.0 and not b.soyler(x, [("a", 1.0)])
    assert O.Bilgi().sirala(O.Satir("g", [], set(), {}, 0)) == []


def test_tutma_orani_guvenle_azalmaz(bilgi):
    for d in bilgi.oranlar.values():
        assert [o for _, o in d] == sorted(o for _, o in d) and [s for s, _ in d] == sorted(s for s, _ in d)


def test_dengeli():
    import random
    s = [O.Satir(f"a{i}", [], set(), {}, 0, paket="buyuk") for i in range(50)] + [O.Satir("b", [], set(), {}, 0, paket="k")]
    d = O._dengeli(s, random.Random(0), 5)
    assert len(d) == 6 and sum(x.paket == "k" for x in d) == 1


def test_kaydet_ac(tmp_path, bilgi):
    yol = tmp_path / "a" / "b.json"
    bilgi.yaz(yol)
    b = O.Bilgi.ac(yol)
    x = O.Satir("g", [("sonucun adı", "borc")], {"işlem:Add"}, {"borc": 2.0}, 1)
    assert b.sirala(x) == bilgi.sirala(x) and b.oran(x, b.sirala(x)) == bilgi.oran(x, bilgi.sirala(x))
    assert O.Bilgi.ac(tmp_path / "yok.json") is None
    yol.write_text('{"surum": 1}', encoding="utf-8")
    assert O.Bilgi.ac(yol) is None
    yol.write_text("bozuk", encoding="utf-8")
    assert O.Bilgi.ac(yol) is None


def cikar(tmp_path, oranlar, esik, kullanan="from h import gizem\nsonuc = gizem(odemeler)\n"):
    (tmp_path / "h.py").write_text(TOPLAR, encoding="utf-8")
    (tmp_path / "k.py").write_text(kullanan, encoding="utf-8")

    class Sabit(O.Bilgi):
        def sirala(self, x):
            return [("topla", 0.5), ("odemeler", 0.3), ("sonuc", 0.1), ("dolgu", 0.1)]
    b = Sabit(siklik={"topla": -1.0}, baglar={"işlem:Add": {"topla": 2.0}}, oranlar=oranlar,
              esik={"True": esik})
    return A.cikar(A.Proje(tmp_path), tmp_path / "h.py", "gizem", b)


def test_birlesim_kanitiyla_yazilir(tmp_path):
    a = cikar(tmp_path, {"True": [(1.0, 0.6)]}, 0.8)
    assert a.guven == A.OGRENILEN and a.oran == 0.6 and a.ad == "odemeler"
    assert "öne çıkan sözcükler: topla, odemeler, sonuc" in a.aciklama and "100'de 60" in a.aciklama
    assert f"{A.YAPI}: `topla`" in a.aciklama and "verilen: `odemeler` (k.py:2)" in a.aciklama


def test_dusuk_guvende_belirsiz(tmp_path):
    a = cikar(tmp_path, {"True": [(1.0, 0.2)]}, 0.95)
    assert a.guven == A.BELIRSIZ and "belirsiz, emin değilim" in a.aciklama and "en yakın tahminim: odemeler" in a.aciklama and "100'de 20" in a.aciklama and "topla" in a.aciklama


def test_komut(tmp_path, monkeypatch, capsys, satirlar):
    from dal.kod.__main__ import main
    monkeypatch.setattr(O, "varsayilan", lambda: tmp_path / "ev" / "o.json")
    assert main(["amac-ogren", str(tmp_path / "yok")]) == 2 and "Bulunamadı" in capsys.readouterr().out
    monkeypatch.setattr(O, "topla", lambda yollar: iter([]))
    assert main(["amac-ogren", str(tmp_path)]) == 1 and not (tmp_path / "ev").exists()
    monkeypatch.setattr(O, "topla", lambda yollar: iter([satirlar]))
    monkeypatch.setattr(O, "isci_sayisi", lambda: 1)
    assert main(["amac-ogren", str(tmp_path)]) == 0 and "öğrendim" in capsys.readouterr().out
    assert O.Bilgi.ac(tmp_path / "ev" / "o.json").fonksiyon == len(satirlar)


def test_topla_bozuk_pakette_durmaz(tmp_path):
    k = paket(tmp_path, "gg", 0)
    (k / "bozuk.py").write_text("def (:\n", encoding="utf-8")
    (s, ) = O.topla([k], 1)
    assert len(s) == 18


def test_varsayilan_yer_denetimde_bilinir():
    from dal import denetim
    y = O.varsayilan()
    assert y.parts[-3:] == (".dal", "amac", "ogrenilen.json") and "amac" in denetim.BILINEN


def test_ozellikte_cagri_ve_yazi():
    o = O.ozellikler(fonk("def vergi(p, self, *, oran):\n    s.vergi_yaz(p)\n    k.kes(p)\n    bol('vergi')\n    ac('kısa')\n"
                          "    ac('çok uzun bir yazı')\n    return True\n"))
    assert {"çağrı:.kes", "çağrı:bol", "yazı:kısa", "girdi:oran", "girdi_sayisi:2", "dönen:bool"} <= o
    assert not any("vergi" in x or "uzun" in x or "sabit" in x for x in o)


def test_oku_neyi_almaz(tmp_path):
    (tmp_path / "m.py").write_text(
        "def x(a):\n    return a\ndef test_borc(a):\n    return a\ndef __getattr__(a):\n    return a\n"
        "def kisa(a):\n    return a\ndef uzun(a):\n" + "    a += 1\n" * 90
        + "def kendini(a):\n    return kendini(a)\n", encoding="utf-8")
    (tmp_path / "n.py").write_text("import m\nfrom m import kisa as k\ntutar = m.kisa(1)\nbedel = k(2)\nbaska.kisa(borc)\n",
                                   encoding="utf-8")
    s = {x.ad: x for x in O.oku(tmp_path)}
    assert set(s) == {"kisa", "kendini"} and s["kendini"].cagri == 0 and s["kisa"].cagri == 2
    assert {ad for k, ad in s["kisa"].kanitlar if k == "sonucun adı"} == {"tutar", "bedel"}
    assert O.oku(tmp_path / "m.py")[0].yer == "m.py"


def test_aday_olculeri():
    """Ağın hangi girdisinin neye karşılık geldiği sabittir; kayma bütün tahminleri bozar."""
    b = O.Bilgi(siklik={"topla": -1.0, "bul": -2.0}, baglar={"işlem:Add": {"topla": 3.0, "bul": 1.0}, "ç:borc": {"bul": 0.5}})
    x = O.Satir("g", [("sonucun adı", "borc_topla"), ("sonucun adı", "xy"), ("çağıran", "topla"), ("verilen", "borc")],
                {"işlem:Add"}, {"topla": 2.0, "borc": 4.0}, 1, yaygin={"topla": 0.099, "borc": 0.999})
    a, n = b.adaylar(x), len(O.KAYNAKLAR)
    assert set(a) == {"topla", "bul", "borc", "xy"} and all(len(v) == O.OLCU for v in a.values())
    t, bul, borc = a["topla"], a["bul"], a["borc"]
    assert t[n:2 * n] == [float(k in ("sonucun adı", "çağıran")) for k in O.KAYNAKLAR]
    assert t[2 * n:2 * n + 9] == [2.0, 2.0, -0.2, 0.0, 0.2, 1.0, 1.0, 1.0, 1.0]
    assert bul[2 * n:2 * n + 9] == [0.0, 0.0, -0.4, -0.5, -0.05, 1.0, 1.0, 0.0, 0.0]
    assert borc[2 * n:2 * n + 9] == [4.0, 2.0, -2.0, -3.0, 0.0, 0.0, 0.0, 1.0, 0.0]
    assert t[2 * n + 9] == pytest.approx(0.4605, abs=1e-3) and borc[2 * n + 9] == 0.0
    # sonucun adında: iki addan birinde, o adın sonunda, adın yarısı, tek çeşit
    assert t[2 * n + 10:2 * n + 14] == [0.5, 0.5, 0.25, 0.25] and borc[2 * n + 10:2 * n + 14] == [0.5, 0.0, 0.25, 0.25]
    assert t[2 * n + 14:2 * n + 18] == [1.0, 1.0, 1.0, 0.25] and t[2 * n + 18:2 * n + 22] == [0.0] * 4
    assert t[2 * n + 22] == 0.5 and t[2 * n + 23] == pytest.approx(0.2310, abs=1e-3)
    assert bul[2 * n + 24:] == [0.1, 0.0, 0.0, 0.0, 0.2, pytest.approx(-0.4)] and t[2 * n + 28:] == [0.6, 0.0]


def test_ag_tutan_kaniti_ogrenir():
    s = [O.Satir("borc", [("sonucun adı", "borc"), ("çağıran", "yanlis")], set(), {}, 1) for _ in range(64)]
    s.append(O.Satir("yok", [("çağıran", "baska")], set(), {}, 1))  # doğru sözcüğü hiç görünmeyen örnek sayılmaz
    b = O.Bilgi()
    o = O._ornekler(s, b)
    assert len(o) == 64 and all(sum(t for _, t in x) == 1 for x in o)
    b.ag = O._agi_egit(o, tur=60)
    sira = b.sirala(O.Satir("?", [("çağıran", "alma"), ("sonucun adı", "dogru")], set(), {}, 1))
    assert sira[0][0] == "dogru" and sira[0][1] > 0.8
    assert O._agi_egit(o, tur=2) == O._agi_egit(o, tur=2)  # aynı veriden hep aynı ağ


def test_ag_hesabi():
    ag = O.Ag([1.0, 0.0], [2.0, 1.0], [[1.0, -1.0], [0.0, 3.0]], [0.5, 0.0], [2.0, 10.0])
    assert ag.olcekle([2.0, 1.0]) == [2.0, 1.0] and ag.gizli([2.0, 1.0]) == [2.5, 1.0]
    assert ag.puan([2.0, 1.0]) == 15.0 and ag.puan([2.0, 0.0]) == 5.0  # eksi çıkan gizli birim susar


def test_yayginlik_ve_kumeler():
    s = [O.Satir(f"a{i}", [("çağıran", "test_x1"), ("dosya adı", "arac")] + [("verilen", "borc")] * (i == 0), set(), {}, 1,
                 paket=f"p{i % 4}") for i in range(8)]
    assert O.yayginlik(s) == {"test": 1.0, "borc": 0.125}
    k = O._kumele(s, 3)
    assert sum(map(len, k)) == 8 and all(k)
    assert not any({x.paket for x in k[i]} & {x.paket for x in k[j]} for i, j in ((0, 1), (0, 2), (1, 2)))


def test_alistirma_sinirli(monkeypatch):
    import random
    monkeypatch.setattr(O, "EN_COK_ALISTIRMA", 5)
    assert len(O._sinirla(list(range(9)), random.Random(0))) == 5 and O._sinirla([1, 2], random.Random(0)) == [1, 2]


def test_esik():
    iyi, kotu = [(0.8 + i / 1000, True) for i in range(100)], [(0.5 + i / 1000, False) for i in range(100)]
    e = O._esik(kotu + iyi)
    ust = [t for g, t in kotu + iyi if g >= e]
    assert 0.5 < e < 0.8 and O.HEDEF < sum(ust) / len(ust) < 0.9  # hedefi tutan en düşük güven
    assert O._esik(sorted(iyi[:30])) == 2.0  # az örnekle söz verilmez
    assert O._esik([(0.1 + i / 1000, i % 5 != 0) for i in range(100)]) == 2.0  # tam sınırda pay kalmaz


def test_guven_gosterilmeyen_paketlerde_olculur(satirlar, monkeypatch):
    gorulen = []
    capraz, denetle = O._capraz, O._denetle

    def izle(s, n):
        gorulen.append({x.paket for x in s})
        return capraz(s, n)

    def bak(s, b):
        assert not {x.paket for x in s} & gorulen[-1]
        return denetle(s, b)
    monkeypatch.setattr(O, "_capraz", izle)
    monkeypatch.setattr(O, "_denetle", bak)
    b = O.ogren(satirlar)
    assert [len(p) for p in gorulen] == [4, 4, 4, 6] and b.paket == 6 and b.fonksiyon == len(satirlar)


def test_iki_bilgi_tek_cumlede():
    a = A.Amac(kanitlar=[A.Kanit("verilen", "sicakliklar", "k:1"), A.Kanit("sonucun adı", "en_sicak", "k:1")])
    assert A.birlikte(a, "max") == "İkisi birlikte: `sicakliklar` için `max` işini yapıyor, çıkana `en_sicak` deniyor."
    a.kanitlar.pop()
    assert A.birlikte(a, "max").endswith("işini yapıyor.") and A.birlikte(a, "") == "" and A.birlikte(A.Amac(), "max") == ""


def test_oranlar_ayri_ve_eksiksiz():
    """Çağrılan ve çağrılmayanlar karışmaz; son dilim artanları da alır."""
    b = O.Bilgi()
    O._oranla([(True, i / 13, i >= 6) for i in range(12)] + [(False, 0.5, False)] * 5, b)
    assert b.oranlar["True"][-1] == (11 / 13, 1.0) and b.oranlar["True"][0][1] == 0.0
    assert {o for _, o in b.oranlar["False"]} == {0.0} and b.esik == {"True": 2.0, "False": 2.0}


def test_kurulu_paketler():
    y = O.paketler()
    assert "json" in {p.name for p in y} and "pytest" in {p.name for p in y}
    assert not any(p.name.startswith("__") or "-info" in p.name or p.name == "site-packages" for p in y)
    assert all(p.is_dir() for p in y)
