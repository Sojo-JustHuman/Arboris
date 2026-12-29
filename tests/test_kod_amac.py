"""Fonksiyonun ne işe yaradığını çevresinden çıkarma (kod/amac.py)."""
import pytest

from dal.kod import amac as A
from dal.kod import gozlem as G


@pytest.fixture
def proje(tmp_path):
    def kur(tanim, **dosyalar):
        (tmp_path / "hesap.py").write_text(tanim, encoding="utf-8")
        for ad, yazi in dosyalar.items():
            (tmp_path / f"{ad}.py").write_text(yazi, encoding="utf-8")
        return A.Proje(tmp_path), tmp_path / "hesap.py"
    return kur


IKI = "def g1(a, b):\n    return (a + b) / 2\n\ndef g2(a, b):\n    return (a + b) / 2\n"


def test_ayni_kodun_amacini_cevresi_ayirir(proje):
    p, d = proje(IKI, karne="from hesap import g1\ndef karne(s1, s2):\n    not_ortalamasi = g1(s1, s2)\n",
                 cizim="import hesap\ndef ciz(sol, sag):\n    ortaNokta = hesap.g2(sol, sag)\n")
    a, b = A.cikar(p, d, "g1"), A.cikar(p, d, "g2")
    assert a.ad == "not_ortalamasi" and b.ad == "ortaNokta" and a.guven == A.ZAYIF
    assert "not ortalamasi" in a.aciklama and "karne.py:3" in a.aciklama and "orta nokta" in b.aciklama


def test_cagri_yoksa_belirsiz(proje):
    p, d = proje(IKI)
    a = A.cikar(p, d, "g1")
    assert a.guven == A.BELIRSIZ and a.cagri == 0 and "belirsiz" in a.aciklama and "bulamadım" in a.aciklama
    assert A.cikar(p, d, "yok").guven == A.BELIRSIZ


def test_cevresi_bir_sey_soylemiyorsa_belirsiz(proje):
    p, d = proje("def g(a):\n    return a\n", k="from hesap import g\nx = g(1)\n")
    a = A.cikar(p, d, "g")
    assert a.cagri == 1 and a.guven == A.BELIRSIZ and "1 yerde" in a.aciklama


def test_baska_dosyadaki_ayni_ad_karismaz(proje):
    p, d = proje("def g(a):\n    return a\n", k="def g(a):\n    return a\nyanlis_yer = g(1)\n",
                 m="from baska import g\nyanlis_modul = g(1)\n", n="from hesap import g as h\ndogru_yer = h(1)\n")
    a = A.cikar(p, d, "g")
    assert a.cagri == 1 and a.ad == "dogru_yer"


def test_adin_kendisi_kanit_sayilmaz(proje):
    p, d = proje("def faiz_bul(a, b):\n    return faiz_bul(a, b)\n",
                 t="from hesap import faiz_bul\ndef test_faiz_bul():\n    faiz_bul_sonucu = faiz_bul(1, 2)\n")
    a = A.cikar(p, d, "faiz_bul")
    assert a.cagri == 1 and a.guven == A.BELIRSIZ and not a.kanitlar


def test_iki_ayri_kaynak(proje):
    p, d = proje("def g(a):\n    return a\n", k="from hesap import g\ndef kargo_ucreti(x):\n    ucret_kargo = g(x)\n")
    assert A.cikar(p, d, "g").guven == A.GUCLU
    # verilenin adı ile girdinin adı aynı sözdür, iki kaynak sayılmaz
    p, d = proje("def g(agirlik):\n    return agirlik\n", k="from hesap import g\ng(agirlik)\n")
    assert A.cikar(p, d, "g").guven == A.ZAYIF


@pytest.mark.parametrize("satir, ad", [
    ("indirim: float = g(1)", "indirim"), ("self.indirim = g(1)", "indirim"), ("d['indirim'] = g(1)", "indirim"),
    ("yaz(indirim=g(1))", "indirim"), ("d = {'indirim': g(1)}", "indirim"), ("indirim = round(g(1))", "round"),
    ("(indirim := g(1))", "indirim"), ("indirim += g(1)", "indirim"),
])
def test_sonucun_adi(proje, satir, ad):
    p, d = proje("def g(a):\n    return a\n", k=f"from hesap import g\n{satir}\n")
    adlar = [k.ad for k in A.cikar(p, d, "g").kanitlar if k.kaynak == "sonucun adı"]
    assert adlar == ([ad] if ad == "indirim" else [])


def test_kullanim(proje):
    p, d = proje("def g(a):\n    return a\n", k=(
        "from hesap import g\nif g(yas) > 18:\n    pass\nif g(yas):\n    pass\nprint('Toplam borç:', g(yas))\n"
        "def f():\n    return g(yas)\ny = f'{g(yas)} lira'\n"))
    a = A.cikar(p, d, "g")
    assert a.cagri == 5 and len(a.kullanim) == 5 and a.kullanim[0] == "`sonuç > 18` diye karşılaştırılıyor"
    assert {k.ad for k in a.kanitlar if k.kaynak == "sonucun yanındaki yazı"} == {"Toplam borç:", " lira"}


def test_her_yerde_gecen_sozcuk_az_soyler(proje):
    p, _ = proje("def g(a):\n    return a\n", k="from hesap import g\nveri = g(kdv)\n",
                 **{f"m{i}": "veri = 1\n" for i in range(9)})
    assert p.deger("veri") < p.deger("kdv")


def test_sozcuk():
    assert A.sozcuk("not_ortalamasi") == ["not", "ortalamasi"] and A.sozcuk("enBuyukGün2") == ["en", "buyuk", "gün"]
    assert A.sozcuk("x") == [] and A.sozcuk("__init__") == ["init"]


def test_bozuk_dosya_durdurmaz(proje):
    p, d = proje("def g(a):\n    return a\n", k="from hesap import g\ndef (:\n", n="from hesap import g\nborc = g(1)\n")
    assert A.cikar(p, d, "g").ad == "borc"


def test_hazir_benzeri():
    def en_buyuk(x):
        en = x[0]
        for a in x:
            if a > en:
                en = a
        return en
    assert G.benzeri(en_buyuk, G.Ogrenilen(True, ("sayılar",))) == "max"
    assert G.benzeri(lambda x: sum(x) / len(x), G.Ogrenilen(True, ("sayılar",))).startswith("statistics.")
    assert G.benzeri(lambda x: sum(x) + 1, G.Ogrenilen(True, ("sayılar",))) == ""
    assert G.benzeri(lambda x: 5, G.Ogrenilen(True, ("sayılar",))) == ""


def test_komut_amaci_da_yazar(tmp_path, capsys, monkeypatch):
    from dal.kod import amac_ogren
    from dal.kod.__main__ import main
    monkeypatch.setattr(amac_ogren, "varsayilan", lambda: tmp_path / "yok.json")  # bu bilgisayarda öğrenilen karışmasın
    (tmp_path / "h.py").write_text("def g(a, b):\n    return a * b\n", encoding="utf-8")
    (tmp_path / "k.py").write_text("from h import g\nalan = g(en, boy)\n", encoding="utf-8")
    assert main(["ogren", str(tmp_path / "h.py")]) == 0
    c = capsys.readouterr().out
    assert "Ne işe yaradığı (tek kaynaklı tahmin): alan." in c and "k.py:2" in c and "amac-ogren" in c
