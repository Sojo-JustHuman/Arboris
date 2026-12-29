"""Örnekleri rastlantıyla tutturabilecek program "öğrendim" denmeden sorulur; aday olarak yalnız aramada kalır."""

import itertools
import json

import pytest

from dal.core.birikim import Birikim, Parca
from dal.core.store import BranchStore
from dal.kod import cozucu
from dal.kod import rastlanti as R
from dal.kod.gorev import Gorev
from dal.kod.istek import _python
from dal.kod.ogretim import Ogretim

CIFT = [((x,), x % 2 == 0) for x in (4, 7, 0, 11, 13, 22, 9, 30, 41, 58, 17, 2)]


@pytest.fixture(scope="module")
def dil():
    return _python()


def _coz(dil, ornekler, b=None, ad="yeni", par=("x",)):
    return cozucu.coz(Gorev(ad, ad, par, tuple(ornekler)), *dil, birikim=b)


def test_beklenen_rastlanti():
    hepsi = list(itertools.product(("true", "false"), repeat=5))
    assert R.beklenen(hepsi, ("true",) * 5) == pytest.approx(1.0)  # 32 davranışın biri mutlaka tutar
    assert R.beklenen([("1", "2"), ("3", "4"), ("1", "4")], ("1", "2")) == pytest.approx(3 * 2 / 3 * 1 / 3)
    assert R.beklenen([("1",), ("2",)], ("3",)) == 0.0


def _tablo(sonuclar):
    return lambda p, x: None if (y := sonuclar[p[0]][x[0]]) is None else json.dumps(y)


def test_tart_baska_tur_ve_hatali_adayi_saymaz():
    ornekler = [((0,), True), ((1,), False)]
    calistir = _tablo({"a": [True, False], "b": [True, True], "c": [5, 6], "d": [True, None], "e": [False, True], "f": [True, True]})
    n, yakin = R.tart(ornekler, [[k] for k in "abcdef"], calistir)
    assert n == pytest.approx(3 * 2 / 3 * 1 / 3)  # a, b, e; f'nin davranışı b ile aynı
    assert yakin == [["a"], ["b"]]  # e iki örneği de kaçırıyor
    assert R.tart(ornekler, [["c"]], calistir) == (0.0, [])


def test_tart_sonuc_belliyse_erken_birakir():
    sayac = itertools.count()
    adaylar = ([next(sayac)] for _ in range(R.BAKILAN * 2))
    R.tart([((i,), 10**9 + i) for i in range(4)], adaylar, lambda p, x: str(p[0] * 3 + x[0]))
    assert next(sayac) == R.ERKEN + 1
    sayac = itertools.count()
    R.tart([((i,), True) for i in range(4)], ([next(sayac)] for _ in range(R.BAKILAN * 2)),
           lambda p, x: json.dumps(bool(p[0] >> x[0] & 1)))
    assert next(sayac) == R.BAKILAN  # kanıt belirsizken sonuna kadar bakılır


def test_soru_en_cok_ayiran_girdiyi_secer():
    calistir = _tablo({"biz": [1, 1, 1, None], "p": [1, 2, 3, 4], "q": [1, 1, 4, 5], "r": [1, None, None, 6]})
    assert R.soru(["biz"], [["p"], ["q"], ["r"]], [(0,), (1,), (2,), (3,)], calistir) == ((2,), "1")
    assert R.soru(["biz"], [["p"]], [(3,)], calistir) is None


def test_az_ornekli_evet_hayir_zayif_cok_ornekli_saglam(dil):
    az = _coz(dil, CIFT[:4])
    assert az.bulundu and az.dogrulandi and az.zayif is not None and not az.saglam and az.rastlanti > R.ESIK
    assert "Emin değilim" in az.aciklama and "Sana sorum" in az.aciklama
    cok = _coz(dil, CIFT)
    assert cok.saglam and cok.rastlanti <= R.ESIK


def test_sayi_veren_gorev_bos_yere_uyarilmaz(dil):
    for f in (lambda x: x * x, lambda x: 2 * x + 1, lambda x: x % 7):
        assert _coz(dil, [((x,), f(x)) for x in (3, 8, 12, 20)]).saglam


def test_kollarin_dilimi_de_tartar(dil):
    g = Gorev("yeni", "yeni", ("x",), tuple(CIFT[:4]))
    c = cozucu.ara_dilim(g, *dil, [], {}, "taban", 0, 20_000)
    assert c.bulundu and c.zayif is not None


def test_aday_aramada_kalir_ama_ogrenilmis_sayilmaz(dil, tmp_path):
    yol = tmp_path / "h.jsonl"
    b = Birikim(BranchStore(yol))
    _coz(dil, CIFT[:4], b, "cift_mi")
    p = b.bul("kod", "cift_mi")
    assert p is not None and p.aday and p.kimlik == ""
    assert p in cozucu.parca_secimi(Gorev("z", "z", ("x",), (((4,), True), ((3,), False))), b, dil[1])[0]
    assert Ogretim(b, taslar=False).programlar() == []
    assert Birikim(BranchStore(yol)).bul("kod", "cift_mi") is None  # kalıcı yazılmadı
    _coz(dil, CIFT, b, "cift_mi")  # örnekler yetince sağlamı yazılır
    p = b.bul("kod", "cift_mi")
    assert p is not None and not p.aday and p.kimlik
    assert Birikim(BranchStore(yol)).bul("kod", "cift_mi") is not None


def test_aday_saglam_programin_yerine_gecmez(dil):
    b = Birikim()
    saglam = Parca("kod", "cift_mi", ("x",), [["E0", ("ad", "x")]], ("sayi",), "sayi")
    b.parcalar["kod", "cift_mi"] = saglam
    _coz(dil, CIFT[:4], b, "cift_mi")
    assert b.bul("kod", "cift_mi") is saglam


def test_ayni_govdeli_aday_saglamin_yazilmasini_engellemez():
    b = Birikim()
    b.parcalar["kod", "eski"] = Parca("kod", "eski", ("x",), [["E0", ("ad", "x")]], aday=True)
    yeni = Parca("kod", "yeni", ("x",), [["E0", ("ad", "x")]])
    assert b.ekle(yeni) is yeni


def test_ogretirken_sorar_ornek_gelince_ogrenir():
    o = Ogretim(Birikim())
    def yaz(n): return "çift mi şu demek: " + ", ".join(f"{x[0]} -> {'doğru' if y else 'yanlış'}" for x, y in CIFT[:n])
    c = o.cevapla(yaz(4))
    assert c is not None and "öğrendim demiyorum" in c.metin and "Sana sorum" in c.metin and o.programlar() == []
    c = o.cevapla(yaz(12))
    assert c is not None and c.metin.startswith("Öğrendim") and [p.aciklama for p in o.programlar()] == ["çift mi"]


def test_kanit_belirsizken_erken_birakilmaz():
    def sayili(sonuc, n):
        sayac = itertools.count()
        R.tart([((i,), True) for i in range(n)], ([next(sayac)] for _ in range(R.BAKILAN * 2)), sonuc)
        return next(sayac)
    # 64 farklı davranış ve rastlantı payı 1: bakmaya devam eder
    assert sayili(lambda p, x: json.dumps(bool(p[0] >> x[0] & 1)), 6) == R.BAKILAN
    # payı 0 ama daha yalnız bir davranış görüldü: karar için erken
    assert sayili(lambda p, x: "false", 6) == R.BAKILAN


def test_soruda_hata_veren_rakip_ayiran_sayilmaz():
    calistir = _tablo({"biz": [1, 1], "p": [2, None], "q": [1, None]})
    assert R.soru(["biz"], [["p"], ["q"]], [(0,), (1,)], calistir) == ((0,), "1")


def test_secerek_cozulen_isin_dallari_ayri_tartilmaz(dil):
    """Dalların az örneği kendi uyarısıyla söylenir; hesap makinesi bu yüzden "zayıf" olmaz."""
    ornekler = [((3, "+", 4), 7), ((10, "+", 5), 15), ((9, "-", 4), 5), ((3, "-", 8), -5),
                ((6, "=", 6), True), ((2, "=", 5), False)]
    c = _coz(dil, ornekler, ad="hesap", par=("a", "islem", "b"))
    assert c.secici == "islem" and c.zayif is None and "Dikkat, az örnek" in c.aciklama
