"""Hafıza büyüse de görev yalnız ilgili dalları açar; ötekiler o görevde yokmuş gibidir."""

import pytest

from dal.core.birikim import Birikim, Parca
from dal.kod import cozucu, ilgi
from dal.kod.gorev import BIRIKIM_GOREVLERI, Gorev
from dal.kod.istek import _python

ALAN = "kod"


@pytest.fixture(scope="module")
def dil():
    return _python()


@pytest.fixture(scope="module")
def k(dil):
    return cozucu._Kurucu(dil[1])


def _parca(k, ad, ifade, turler=("sayi",), donus="sayi"):
    return Parca(ALAN, ad, tuple("abc"[:len(turler)]), [k.d("dondur", ifade)], turler, donus)


def _kalabalik(k, n=40):
    """Hiçbiri karesiyle ilgili olmayan, davranışı birbirinden farklı programlar."""
    a = ("ad", "a")
    return [_parca(k, f"dolgu {i}", k.i("kalan", k.i("carp", a, ("sayi", 7 + i)), ("sayi", 11 + i % 5))) for i in range(n)]


def _hafiza(*parcalar):
    b = Birikim()
    for p in parcalar:
        b.parcalar[ALAN, p.ad] = p
    return b


def _gorev(ornekler, par=("x",), ad="yeni", aciklama="yeni"):
    return Gorev(ad, aciklama, par, tuple(ornekler))


def _acik(g, b, anlam):
    return ilgi.acik_dallar(g, b, ALAN, anlam, cozucu._imza_yazisi(g))


KARE_ARTI = [((x,), x * x + 5) for x in (3, 9, 4, 12, 7, 1, 10, 6)]


def test_kucuk_hafizada_hepsi_acik(dil, k):
    p = _kalabalik(k, ilgi.ACIK_DAL)
    assert _acik(_gorev(KARE_ARTI), _hafiza(*p), dil[1]) == {x.ad for x in p}


def test_buyuk_hafizada_ilgili_acilir_gerisi_kapanir(dil, k):
    kare = _parca(k, "zz", k.i("carp", ("ad", "a"), ("ad", "a")))
    acik = _acik(_gorev(KARE_ARTI), _hafiza(*_kalabalik(k), kare), dil[1])
    assert "zz" in acik and len(acik) == ilgi.ACIK_DAL


def test_kapali_dal_aramaya_hic_girmez(dil, k, monkeypatch):
    """Ne kısa aramaya ne uzun aramaya: denenecek listede yoktur."""
    b, g = _hafiza(*_kalabalik(k)), _gorev(KARE_ARTI)
    acik = _acik(g, b, dil[1])
    sirali, hepsi = cozucu.parca_secimi(g, b, dil[1])
    assert {p.ad for p in sirali} == acik and len(hepsi) == 40  # iç içe programlar çalışabilsin diye hepsi elde
    gelen = []
    monkeypatch.setattr("dal.kod.derin.derin_ara", lambda g, t, taslar, c: gelen.extend(taslar) or _bos())
    monkeypatch.setattr("dal.kod.adim.adim_ara", lambda g, t: _bos())
    hazir = _parca(k, "py|-|abs|sayi", ("ad", "a"))
    b.parcalar[ALAN, hazir.ad] = hazir
    cozucu._genel_ara(cozucu.Cozum(g, False), *dil, b)
    assert hazir in gelen  # dilin hazır yapıları hep açık
    assert {p.ad for p in gelen if ilgi.ogrenilmis(p)} == acik


def _bos():
    from dal.kod.derin import DerinSonuc
    return DerinSonuc()


def test_adi_gecen_dal_acilir(dil, k):
    p = _parca(k, "zamlı_fiyat", ("sayi", 1))  # davranışı hiç bağlı değil
    b = _hafiza(*_kalabalik(k), p)
    assert "zamlı_fiyat" not in _acik(_gorev(KARE_ARTI), b, dil[1])
    assert "zamlı_fiyat" in _acik(_gorev(KARE_ARTI, aciklama="Zamlı fiyatını bul"), b, dil[1])
    assert "zamlı_fiyat" not in _acik(_gorev(KARE_ARTI, aciklama="fiyatını bul"), b, dil[1])  # adın yarısı yetmez


def test_ayni_tur_iste_ise_yarayan_dal_acilir(dil, k):
    b, g = _hafiza(*_kalabalik(k), _parca(k, "zz", ("sayi", 1))), _gorev(KARE_ARTI)
    assert "zz" not in _acik(g, b, dil[1])
    b.ise_yaradi(ALAN, ["zz"], cozucu._imza_yazisi(g))
    assert "zz" in _acik(g, b, dil[1])


def test_yeni_dal_eklenince_yeniden_bakilir(dil, k):
    b, g = _hafiza(*_kalabalik(k)), _gorev(KARE_ARTI)
    _acik(g, b, dil[1])
    b.ekle(_parca(k, "zz", k.i("carp", ("ad", "a"), ("ad", "a"))))
    assert "zz" in _acik(g, b, dil[1])


def test_ayni_soruda_ikinci_kez_calistirilmaz(dil, k, monkeypatch):
    b, g = _hafiza(*_kalabalik(k)), _gorev(KARE_ARTI)
    ilk = _acik(g, b, dil[1])
    monkeypatch.setattr(ilgi, "ilgi_puanlari", lambda *a: pytest.fail("yeniden baktı"))
    assert _acik(g, b, dil[1]) == ilk


def test_gorevin_kendisi_sayilmaz(dil, k):
    kare = _parca(k, "yeni", k.i("carp", ("ad", "a"), ("ad", "a")))
    assert "yeni" not in _acik(_gorev(KARE_ARTI), _hafiza(*_kalabalik(k), kare), dil[1])


def test_dilin_hazir_yapilari_hafiza_sayilmaz(dil, k):
    hazir = [_parca(k, f"py|-|h{i}|sayi", ("ad", "a")) for i in range(30)]
    b = _hafiza(*hazir, *_kalabalik(k, 3))
    assert len(_acik(_gorev(KARE_ARTI), b, dil[1])) == 3
    assert len(cozucu.parca_secimi(_gorev(KARE_ARTI), b, dil[1])[0]) == 33


def _puan(dil, g, *p):
    return ilgi.ilgi_puanlari(g, {x.ad: x for x in p}, p, dil[1])


def test_elemanda_ve_suzmede_bag_gorulur(dil, k):
    a = ("ad", "a")
    cift = _parca(k, "çift mi", k.i("esit", k.i("kalan", a, ("sayi", 2)), ("sayi", 0)), donus="mantik")
    kat = _parca(k, "kat", k.i("carp", a, ("sayi", 3)))
    x = [[1, 2, 3], [4, 6, 9], [5, 8], [10, 7, 2]]
    assert _puan(dil, _gorev([((v,), [e for e in v if e % 2 == 0]) for v in x]), cift)["çift mi"] == 2
    assert _puan(dil, _gorev([((v,), [e * 3 for e in v]) for v in x]), kat)["kat"] == 2


def test_oteki_yarisi_bilinen_dal_acilir(dil, k):
    """Sonuç, programın çıktısı ile başka bir girdinin toplamı, farkı, çarpımı ya da bölümüyse."""
    p = _parca(k, "z", k.i("kalan", ("ad", "a"), ("sayi", 5)))
    xs = [(3, 90), (9, 4), (6, 55), (12, 7), (11, 31)]
    for f in (lambda q, y: q + y, lambda q, y: q - y, lambda q, y: q * y, lambda q, y: q / y):
        assert _puan(dil, _gorev([((x, y), f(x % 5, y)) for x, y in xs], ("x", "y")), p)["z"] >= 1.5
    assert _puan(dil, _gorev([((x, y), h) for (x, y), h in zip(xs, (8, 1, 9, 2, 5), strict=True)], ("x", "y")), p)["z"] < 1


def test_yuvarlama_farki_bagi_gizlemez(dil, k):
    p = _parca(k, "z", k.i("bol", k.i("kalan", ("ad", "a"), ("sayi", 5)), ("sayi", 7)), donus="ondalik")
    ornekler = [((x, y), x % 5 / 7 + y) for x, y in [(3, 0.1), (9, 0.7), (6, 1.1), (12, 0.3), (11, 2.9), (13, 0.2)]]
    assert any(z - y != x % 5 / 7 for (x, y), z in ornekler) and any(z - x % 5 / 7 != y for (x, y), z in ornekler)
    assert _puan(dil, _gorev(ornekler, ("x", "y")), p)["z"] >= 1.5


def test_hep_ayni_sonucu_veren_dal_bagli_sayilmaz(dil, k):
    ornekler = [((x, y), y + 1) for x, y in [(3, 90), (9, 4), (6, 55), (12, 7)]]
    assert _puan(dil, _gorev(ornekler, ("x", "y")), _parca(k, "z", ("sayi", 1)))["z"] < 1


def test_hata_sifir_sayilmaz(dil, k):
    p = _parca(k, "z", k.i("bol_tam", ("sayi", 60), ("ad", "a")))
    g = _gorev([((x,), 60 // x if x else 0) for x in (0, 3, 5, 10)])
    assert _puan(dil, g, p)["z"] < 2


def test_ondalikli_girdi_de_bilinen_degerdir(dil, k):
    p = _parca(k, "z", k.i("kalan", ("ad", "a"), ("sayi", 5)))
    ornekler = [((x, y), x % 5 + y) for x, y in [(3, 90.5), (9, 4.25), (6, 55.5), (12, 7.75), (11, 31.5)]]
    assert _puan(dil, _gorev(ornekler, ("x", "y")), p)["z"] >= 1.5


def test_dev_sayi_cokertmez(dil, k):
    a = ("ad", "a")
    for _ in range(9):  # 7 ** 512: ondalığa sığmaz
        a = k.i("carp", a, a)
    assert _puan(dil, _gorev(KARE_ARTI), _parca(k, "z", a))["z"] <= 1


def test_hata_veren_dal_acilmaz(dil, k):
    p = _parca(k, "z", k.i("bol_tam", ("ad", "a"), ("sayi", 0)))
    assert _puan(dil, _gorev(KARE_ARTI), p)["z"] == 0


def test_birlikte_artan_ters_giden_ve_bagsiz():
    assert ilgi._birlikte((1, 2, 3), (10, 20, 30)) == ilgi._birlikte((1, 2, 3), (9, 8, 7)) == 1
    assert ilgi._birlikte((1, 2, 3, 4), (1, 9, 0, 5)) < 0.5
    assert ilgi._birlikte((1, 1), (2, 2)) == 0
    assert 0 < ilgi._birlikte((1, 1, 2), (1, 2, 3)) < 1  # eşitken sonucun değişmesi bağı zayıflatır


def test_ortak_icerik():
    assert ilgi._icerik("abc", "cba") == 1 and ilgi._icerik("ab", "abcd") == 0.5
    assert ilgi._icerik("aa", "ab") == 0.5  # bir harf iki kez sayılmaz
    assert ilgi._icerik("ab", ["a", "b"]) == 0 and ilgi._icerik("", "a") == 0


def test_kalabalik_hafiza_hazir_yapilarin_yerini_kapmaz(dil, k):
    """Hafızadan açılan dallar deneme hakkını doldurup dilin hazır yapılarını dışarıda bırakmaz."""
    from dal.kod.acikla import atlas
    from dal.kod.taslar import taslari_ekle
    b = _hafiza()
    taslari_ekle(b, atlas())
    bos = Birikim(parcalar=dict(b.parcalar))
    for i in range(40):
        b.parcalar[ALAN, f"dolgu {i}"] = _parca(k, f"dolgu {i}", k.i("topla", k.i("indeks", ("ad", "a"), ("sayi", i % 2)), ("sayi", i)), ("liste",))
    g = next(x for x in BIRIKIM_GOREVLERI if x.ad == "ortalama")

    def adaylar(h):
        sirali, _ = cozucu.parca_secimi(g, h, dil[1])
        turler = {p: cozucu._tur([o[0][j] for o in g.ornekler]) for j, p in enumerate(g.parametreler)}
        return [repr(a) for a in cozucu._parca_adaylari(g, k, sirali, turler)]

    yalin, kalabalik = adaylar(bos), adaylar(b)
    assert any("dolgu" in a for a in kalabalik) and set(yalin) <= set(kalabalik)
    assert len(kalabalik) == len(set(kalabalik)) <= 2 * len(yalin)


def _toplam_ve_cift(k):
    a = ("ad", "a")
    toplam = _parca(k, "zz_toplam", ("parca", "py|-|sum|liste", a), ("liste",))
    cift = _parca(k, "zz_cift", k.i("esit", k.i("kalan", a, ("sayi", 2)), ("sayi", 0)), donus="mantik")
    return toplam, cift


CIFT_TOPLAM = [((x,), sum(x) % 2 == 0) for x in ([3, 9, 2], [5], [-4, -1, -7], [1, 8, 8], [2, 2], [7, 1, 1], [4, 9], [6])]


def test_iki_halkali_zincir_birlikte_acilir(dil, k):
    """Toplam, "toplam çift mi" sorusuyla tek başına ilgisiz görünür; ikisi arka arkaya sonucu verir."""
    dolgu = [_parca(k, f"dolgu {i}", k.i("carp", k.i("uzunluk", ("ad", "a")), ("sayi", 2 * i + 3)), ("liste",)) for i in range(40)]
    b, g = _hafiza(*dolgu, *_toplam_ve_cift(k)), _gorev(CIFT_TOPLAM)
    assert {"zz_toplam", "zz_cift"} <= _acik(g, b, dil[1])
    c = cozucu.coz(g, *dil, birikim=b)
    assert c.dogrulandi and set(c.kullanilan_parcalar) >= {"zz_toplam", "zz_cift"}


def test_zincir_her_ornekte_tutmazsa_sayilmaz(dil, k):
    toplam, cift = _toplam_ve_cift(k)
    bozuk = [*CIFT_TOPLAM[:-1], (CIFT_TOPLAM[-1][0], not CIFT_TOPLAM[-1][1])]
    b = _hafiza(toplam, cift)
    puan = ilgi.ilgi_puanlari(_gorev(bozuk), b.alan_parcalari(ALAN), [toplam, cift], dil[1])
    assert max(puan.values()) < ilgi.ZINCIR_PUANI
    puan = ilgi.ilgi_puanlari(_gorev(CIFT_TOPLAM), b.alan_parcalari(ALAN), [toplam, cift], dil[1])
    assert puan == {"zz_toplam": ilgi.ZINCIR_PUANI, "zz_cift": ilgi.ZINCIR_PUANI}


def test_zincir_denemesi_hafizayla_buyumez(dil, k, monkeypatch):
    a = ("ad", "a")
    b = _hafiza(*[_parca(k, f"p{i}", k.i("topla", k.i("carp", a, ("sayi", i + 2)), ("sayi", i))) for i in range(120)])
    asil, sayac = ilgi.yorumla, []
    monkeypatch.setattr(ilgi, "ZINCIR", 200)
    monkeypatch.setattr(ilgi, "yorumla", lambda *x, **y: sayac.append(1) or asil(*x, **y))
    g = _gorev([((x,), 10**6 + x * x) for x in range(3, 11)])
    ilgi.ilgi_puanlari(g, b.alan_parcalari(ALAN), list(b.parcalar.values()), dil[1])
    assert len(sayac) <= 120 * ilgi.BAKILAN_ORNEK + ilgi.ZINCIR  # ilk örnekte tutmayan orada bırakılır


def test_birden_cok_deger_veren_program_acilir(dil, k):
    a = ("ad", "a")
    demet = _parca(k, "zz ikili", ("parca", "py|=|(_0, _1)|0,10000", a, k.i("carp", a, a)), donus="demet")
    g = _gorev([((x,), (x, x * x)) for x in range(3, 11)])
    b = _hafiza(*_kalabalik(k), demet)
    assert "zz ikili" in _acik(g, b, dil[1])
    assert ilgi.ilgi_puanlari(g, b.alan_parcalari(ALAN), [demet], dil[1])["zz ikili"] == 2.0


@pytest.mark.parametrize("x, y, ayni", [(0.1 + 0.2, 0.3, True), (3, 3.0, True), (True, 1, False), ("a", "a", True), ([1], (1,), False), (4, 5, False)])
def test_zincir_sonucu_karsilastirma(x, y, ayni):
    assert ilgi._ayni(x, y) is ayni
