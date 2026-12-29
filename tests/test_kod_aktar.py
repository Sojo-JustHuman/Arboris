"""İzleyerek öğrenilen program var olan hafızaya yazılır, adıyla istenir ve yeni görevde parça olur."""

import pytest

from dal.core.birikim import Birikim
from dal.core.store import BranchStore
from dal.kod import aktar as K
from dal.kod import gozlem as G
from dal.kod.diller import python
from dal.kod.ogretim import Ogretim

SAYI, SAYILAR, METIN = ("sayı",), ("sayılar",), ("metin",)


@pytest.fixture(scope="module")
def taslar():
    from dal.kod.acikla import atlas
    from dal.kod.taslar import taslari_ekle
    b = Birikim()
    taslari_ekle(b, atlas())
    return dict(b.parcalar)


@pytest.fixture
def b(taslar):
    return Birikim(parcalar=dict(taslar))


def _aktar(b, kod, turler, ad="deneme işi", f=None):
    return K.aktar(f or G.calistirilir(kod), G.Ogrenilen(True, turler, kod), ad, b)


@pytest.mark.parametrize("ic, turler", [
    ("return x0 * 3 - 1", SAYI), ("return -x0", SAYI), ("return x0 // 4 + x0 % 3", SAYI), ("return x0 / 2", SAYI),
    ("return x0 >= 3 and not x0 == 7", SAYI), ("return x0 <= 3 or x0 != 7", SAYI), ("return x0 > 2 and x0 < 9 and x0 != 4", SAYI),
    ("return x0[1:]", METIN), ("return x0[:2]", METIN), ("return x0[1:3]", METIN), ("return x0[::-1]", METIN),
    ("return x0[-1]", SAYILAR), ("return x0[0]", SAYILAR), ("return x0 + [1]", SAYILAR), ("return 'a' in x0", METIN),
    ("return 'a' not in x0", METIN), ("return x0.upper() + '!'", METIN), ("return max(x0) - min(x0)", SAYILAR),
    ("return len(x0)", METIN), ("return True", SAYI), ("return x0 * -3", SAYI), ("return x0 % 3 >= 1", SAYI), ("return x0 % 3 <= 1", SAYI),
])
def test_ceviri_ayni_isi_yapar(b, ic, turler):
    a = _aktar(b, f"def f(x0):\n    {ic}\n", turler)
    assert a.parca is not None, a.neden
    assert a.parca.kaynak == "izleme" and b.bul("kod", "deneme_isi") is a.parca


@pytest.mark.parametrize("govde", [
    "    if x0 > 3:\n        return 1\n    else:\n        return 2\n",
    "    if x0 > 3:\n        x0 = 0\n    else:\n        x0 = x0 + 10\n    return x0\n",  # koşul bir kez bakılır
    "    if x0 > 3:\n        x0 = x0\n    else:\n        x0 = x0 + 10\n    return x0\n",
    "    if x0 > 3:\n        x0 = x0 * 2\n    return x0\n",
])
def test_degilse_kolu(b, govde):
    assert _aktar(b, "def f(x0):\n" + govde, SAYI).parca is not None


def test_dongu_ilk_elemani_gercekten_atlar(b):
    kod = "def f(x0):\n    a = 0\n    for i in range(1, len(x0)):\n        a = a + x0[i]\n    return a\n"
    assert _aktar(b, kod, SAYILAR).parca is not None


def test_dongu_ilk_elemanla_baslar(b):
    kod = ("def f(x0):\n    boy = len(x0)\n    if boy == 0:\n        raise ValueError\n    a = x0[0]\n"
           "    for i in range(1, boy):\n        if x0[i] > a:\n            a = x0[i]\n        else:\n            a = a\n    return a\n")
    assert _aktar(b, kod, SAYILAR).parca is not None


@pytest.mark.parametrize("ic", ["return open(x0)", "return bilinmeyen(x0)", "return x0.real", "while True:\n        return 1"])
def test_karsiligi_olmayan_yapi_saklanmaz(b, ic):
    once = dict(b.parcalar)
    a = _aktar(b, f"def f(x0):\n    {ic}\n", SAYI)
    assert a.parca is None and "karşılığı olmayan" in a.neden and b.parcalar == once


def test_asil_fonksiyonla_ayni_degilse_saklanmaz(b):
    a = _aktar(b, "def f(x0):\n    return x0 + 1\n", SAYI, f=lambda x: x + 1 if x < 9 else 0)
    assert a.parca is None and "aynı sonucu vermedi" in a.neden and b.bul("kod", "deneme_isi") is None


def test_karsilastiracak_girdi_yoksa_saklanmaz(b):
    a = _aktar(b, "def f(x0):\n    return x0[90]\n", METIN)
    assert a.parca is None and "yeterli girdi" in a.neden


def test_biri_hata_verirken_oburu_veriyorsa_saklanmaz(b):
    # x0[2] kısa metinde hata verir; asıl fonksiyon vermiyor
    assert _aktar(b, "def f(x0):\n    return x0[2]\n", METIN, f=lambda x: x[2] if len(x) > 2 else "").parca is None


def test_tam_sayi_siniri_soylenir(b):
    a = _aktar(b, "def f(x0):\n    return x0 + 4\n", SAYI, f=lambda x: x + 4 if type(x) is int else 0)
    assert a.parca is not None and a.tam_sayi
    assert not _aktar(b, "def f(x0):\n    return x0 + 5\n", SAYI, "başka iş").tam_sayi


@pytest.mark.parametrize("ic, turler", [
    ("return x0 // 4 + x0 % 3", SAYI), ("return x0[-3:]", METIN), ("return 'ad: %s' % x0", SAYI), ("return x0 or 'yok'", METIN),
    ("return not x0", METIN), ("return x0[:-2] + '!'", METIN), ("return '<{}>'.format(x0)", SAYI),
])
def test_bildigi_karsilik_dar_gelirse_yeniden_ogrenir(b, ic, turler):
    a = _aktar(b, f"def f(x0):\n    {ic}\n", turler)
    assert a.parca is not None and not a.tam_sayi and "py|=|" in str(a.parca.govde), a.neden


def test_cok_degerli_yazi(b):
    kod = "def f(x0, x1, x2):\n    return '%s-%s-%s' % (x0, x1, x2)\n"
    a = _aktar(b, kod, ("sayı",) * 3)
    assert a.parca is not None, a.neden


def test_bildigi_karsilik_yetiyorsa_onu_kullanir(b):
    p = _aktar(b, "def f(x0):\n    return len(x0) * 3\n", METIN).parca
    assert p is not None and "py|=|" not in str(p.govde)


def test_ad_ve_ayni_program(b):
    kod = "def f(x0):\n    return x0 + 4\n"
    assert _aktar(b, kod, SAYI, "a").parca is None
    ilk = _aktar(b, kod, SAYI, "dört ekleme").parca
    assert ilk is not None
    a = _aktar(b, kod, SAYI, "öbür ad")
    assert a.parca is None and "“dört ekleme” adıyla zaten biliyorum" in a.neden
    a = _aktar(b, "def f(x0):\n    return x0 + 5\n", SAYI, "dört ekleme")
    assert a.parca is None and "zaten var" in a.neden and b.bul("kod", ilk.ad) is ilk
    assert K.aktar(abs, G.Ogrenilen(False), "bir iş", b).neden == "fonksiyonu anlayamadım"


def test_ornekler_birbirinden_farkli(b):
    p = _aktar(b, "def f(x0):\n    boy = len(x0)\n    a = 0\n    for i in range(0, boy):\n        if x0[i] > 5:\n"
                  "            a = a + x0[i]\n    return a\n", SAYILAR).parca
    assert p is not None and len({repr(y) for _, y in p.ornekler}) >= 4


def test_yeniden_acinca_hatirlar_ve_birlestirir(tmp_path, taslar):
    yol = tmp_path / "h.jsonl"
    b = Birikim(BranchStore(yol))
    b.parcalar.update(taslar)
    assert _aktar(b, "def f(x0):\n    return x0 * 120 // 100\n", SAYI, "zamlı fiyat").parca
    assert _aktar(b, "def f(x0):\n    return max(x0) - min(x0)\n", SAYILAR, "puan farkı").parca
    del b
    o = Ogretim(Birikim(BranchStore(yol)))
    c = o.cevapla("bana zamlı fiyat yap")
    assert c is not None and "* 120" in c.kod and "izleyerek öğrenmiştim" in c.metin and "senin" not in c.metin.split("```")[0]
    assert "Denemelerim:" in c.metin
    c = o.cevapla("listenin puan farkını bulup zamlı fiyatını hesaplayan program yaz")
    assert c is not None and "zamli_fiyat(puan_farki(x))" in c.kod


def test_yeni_gorevde_parca_olur(b):
    from dal.kod.cozucu import coz
    from dal.kod.gorev import Gorev
    from dal.kod.istek import _python

    def asil(x):
        return (x * 7 + 3) % 11 * 5 + x // 2

    p = _aktar(b, "def f(x0):\n    return ((x0 * 7 + 3) % 11) * 5 + x0 // 2\n", SAYI, "karışık hesap").parca
    assert p is not None
    g = Gorev("yeni", "yeni", ("n",), tuple(((x,), asil(x) + 1) for x in (0, 3, 8, 12, 20, 31, 45, 57)))
    dil, anlam = _python()
    c = coz(g, dil, anlam, birikim=b)
    assert c.bulundu and c.dogrulandi and p.ad in c.kullanilan_parcalar


def test_komut_saklar_ve_acik_hafizaya_dokunmaz(tmp_path, monkeypatch, capsys):
    from dal.kod.__main__ import main
    monkeypatch.setattr(G.Path, "home", lambda: tmp_path)
    d = tmp_path / "x.py"
    d.write_text("def kat(a):\n    return a * 3\n", encoding="utf-8")
    yol = tmp_path / ".dal" / "hafiza.jsonl"
    assert main(["ogren", str(d), "kat"]) == 0 and not yol.exists()  # istenmeden yazılmaz
    assert main(["ogren", str(d), "--sakla", "üç katı"]) == 1 and main(["ogren", str(d), "kat", "--sakla"]) == 1
    assert main(["ogren", str(d), "kat", "--sakla", "üç", "katı"]) == 0
    assert "Hafızama yazdım: “üç katı”" in capsys.readouterr().out
    assert Birikim(BranchStore(yol)).bul("kod", "uc_kati") is not None
    monkeypatch.setattr(G, "_acik_mi", lambda _: True)
    assert main(["ogren", str(d), "kat", "--sakla", "başka"]) == 0
    assert "önce onu kapat" in capsys.readouterr().out.lower()


def test_acik_dosya_anlasilir(tmp_path):
    import sys
    yol = tmp_path / "h.jsonl"
    assert not G._acik_mi(yol)
    yol.write_text("x", encoding="utf-8")
    assert not G._acik_mi(yol) and yol.read_text(encoding="utf-8") == "x"
    if sys.platform == "win32":
        with yol.open("a"):
            assert G._acik_mi(yol)


@pytest.mark.parametrize("ic, turler", [
    ("return x0 ** 2 + 1", SAYI), ("return (x0, x0 + 1)", SAYI), ("return [x0, 7, x0 & 3]", SAYI), ("return x0 ^ 5 | 8", ("tam sayı",)),
    ("return x0.replace('a', '|').replace('b', '¦')", METIN), ("return None", SAYI), ("return f'<{x0:>4}>{x0!r}'", METIN),
    ("return x0.rsplit('_', 1)[-1]", METIN), ("return x0 is None", SAYI), ("return ord(x0[0])", METIN), ("return {'boy': len(x0)}", METIN),
    ("return {x0, 1}", SAYI), ("return round(x0, ndigits=1)", SAYI), ("return x0[1:-1:2]", METIN), ("return (x0, 2)[0] * 3", SAYI),
    ("return (x0, 2) + (3,)", SAYI), ("return len((x0, 2)[1:])", SAYI), ("return -(x0 ** 2)", SAYI), ("return divmod(x0, 3)", SAYI), ("return (-x0) ** 2", SAYI),
])
def test_hic_tanitilmamis_islem_saklanir_ve_ayni_isi_yapar(b, ic, turler):
    kod = f"def f(x0):\n    {ic}\n"
    a = _aktar(b, kod, turler)
    assert a.parca is not None, a.neden
    yazilan = G.calistirilir(python().yaz(a.parca.govde, a.parca.parametreler))
    asil = G.calistirilir(kod)
    for x in ("ab_ca", "") if turler == METIN else (3, -4):
        (o1, y1), (o2, y2) = G.dene(asil, (x,)), G.dene(yazilan, (x,))
        assert o1 == o2 and G.ayni(y1, y2)


def test_ic_ice_islemler_bir_kez_cevrilir(b):
    ic = "x0" + "".join(f".replace('{i}', '-')" for i in range(25))  # iki kez çevrilse 2**25 çeviri ederdi
    a = _aktar(b, f"def f(x0):\n    return {ic}\n", METIN)
    assert a.parca is not None


def test_demet_yeniden_acinca_demet_kalir(tmp_path, taslar):
    yol = tmp_path / "h.jsonl"
    b = Birikim(BranchStore(yol))
    b.parcalar.update(taslar)
    p = _aktar(b, "def f(x0):\n    return (min(x0), max(x0) ** 2)\n", SAYILAR, "uçları").parca
    assert p is not None and p.donus == "demet"
    del b
    yeni = Ogretim(Birikim(BranchStore(yol)))
    q = yeni.birikim.bul("kod", p.ad)
    assert q is not None and q.ornekler == p.ornekler and all(type(y) is tuple for _, y in q.ornekler)
    c = yeni.cevapla("bana uçları yap")
    assert c is not None and "max(x0) ** 2" in c.kod and "(" in c.metin.split("Denemelerim:")[1]


def test_cagrilan_programin_demeti_bozulmaz(b):
    from dal.kod.istek import _python
    from dal.kod.kesif import yorumla
    p = _aktar(b, "def f(x0):\n    return (x0, 1)\n", SAYI, "ikili yap").parca
    dondur = p.govde[0][0]
    govde = [[dondur, ("parca", "py|=|_0 == (4, 1)|0,10", ("parca", p.ad, ("sayi", 4)))]]
    assert yorumla(govde, _python()[1], {}, b.alan_parcalari("kod"))[1] == "true"
