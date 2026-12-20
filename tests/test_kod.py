"""Kod dünyası, ilk parça: kum havuzu ve eylemlerin anlamını deneyerek bulma."""

from __future__ import annotations

from dal.core.store import BranchStore
from dal.kod.diller import PYTHON, Dil, Eylem, dil_kur, python
from dal.kod.kesif import kaydet, kesfet, yorumla
from dal.kod.kum_havuzu import calistir, calistir_toplu


def test_kum_havuzu_gozlem_ve_sure() -> None:
    g = calistir_toplu(["print(2 + 3)", "def f():\n    return [1, True, 'a']", "1/0", "x = ("])
    assert g[0].cikti == "5\n" and g[1].deger == '[1, true, "a"]'
    assert g[2].hata == "ZeroDivisionError" and g[3].hata == "SyntaxError"
    assert calistir("while True:\n    pass", sure=0.5).hata == "SüreAşımı"


def test_dal_python_eylemlerini_deneyerek_bulur() -> None:
    for tohum in (0, 1, 2):  # kimlikler her seferinde farklı karışık
        d = python(tohum)
        r = kesfet(d)
        assert not r.yeni and not r.bulunamayan
        assert all(d.eylemler[e].gizli == k for e, k in r.anlamlar.items())  # hepsi doğru
        assert len(r.anlamlar) == len(d.eylemler) and r.deneme < 100


def test_bilinmeyen_davranis_uydurulmaz() -> None:
    """Kavramlarda olmayan bir eylem (üs alma) hiçbir kavrama zorla eşlenmez: "yeni" diye kaydedilir."""
    d = python(0)
    d.eylemler["E99"] = Eylem("E99", ("ifade", "ifade"), False, "({0} ** {1})", "us")
    r = kesfet(d)
    assert "E99" in r.yeni and "E99" not in r.anlamlar


def test_sablonun_metni_kullanilmaz() -> None:
    """Dal şablon metnine bakarak değil davranışa bakarak bulur: yazılışlar anlamsız adlarla değişse de sonuç aynı."""
    gizli = dict(PYTHON)
    gizli["topla"] = "__import__('operator').add({0}, {1})"
    gizli["carp"] = "__import__('operator').mul({0}, {1})"
    d = dil_kur("python-gizli", gizli, 3)
    r = kesfet(d)
    assert all(d.eylemler[e].gizli == k for e, k in r.anlamlar.items()) and len(r.anlamlar) == len(d.eylemler)


def test_yorumla_ve_kayit() -> None:
    assert yorumla([["Y", ("sayi", 7)]], {"Y": "yazdir"}) == ("7\n", "null", False)
    assert yorumla([["D", ("B", ("sayi", 5), ("sayi", 0))]], {"D": "dondur", "B": "bol_tam"})[2] is True
    store = BranchStore()
    d: Dil = python(0)
    ids = kaydet(store, kesfet(d))
    assert len(ids) == len(d.eylemler)
    assert {store.get(i).knowledge["kavram"] for i in ids} == {e.gizli for e in d.eylemler.values()}


# ------------------------------------------------------------------------------- görev çözme
import pytest  # noqa: E402

from dal.kod.cozucu import coz  # noqa: E402
from dal.kod.gorev import GOREVLER, Gorev  # noqa: E402


@pytest.fixture(scope="module")
def py() -> tuple[Dil, dict[str, str]]:
    d = python(0)
    return d, kesfet(d).anlamlar


def test_butun_gorevler_cozulur_ve_dogrulanir(py: tuple[Dil, dict[str, str]]) -> None:
    d, anlam = py
    for g in GOREVLER:
        c = coz(g, d, anlam)
        assert c.bulundu and c.dogrulandi, g.ad
        assert not c.belirsiz and not c.tutarsiz, (g.ad, c.belirsiz, c.tutarsiz)
    son = coz(next(g for g in GOREVLER if g.ad == "son_eleman"), d, anlam)
    assert "len(x) - 1" in son.kod  # Python'a özgü hile (x[-1], True - 2) değil, dilden bağımsız çözüm


def test_aciklama_ayrintili_ve_durust(py: tuple[Dil, dict[str, str]]) -> None:
    d, anlam = py
    c = coz(next(g for g in GOREVLER if g.ad == "liste_toplami"), d, anlam)
    for bolum in ("**Ne yaptım:**", "**Satır satır:**", "**Kullandığım yapı taşları**", "**Nasıl buldum:**",
                  "**Nasıl doğruladım:**", "**Görevin söylemediği durumlarda", "**Denemediklerim:**"):
        assert bolum in c.aciklama, bolum
    assert "`x = [-3, 7, 0]` → 4" in c.aciklama  # görevin söylemediği girdide davranışını bildiriyor
    assert "Başlangıç değerinin 0 olması rastgele değil" in c.aciklama  # yöntemin gerekçesi örnekten
    assert "Daha basit çözümler neden yetmedi" in c.aciklama  # yanılan adaylar ve hangi örnekte yanıldıkları


def test_belirsiz_ornekleri_soyler(py: tuple[Dil, dict[str, str]]) -> None:
    """Zayıf örnekler: dört örneğe "en büyük eleman" da "ortadaki eleman" da uyar. Dal tahmin etmez, söyler."""
    d, anlam = py
    zayif = Gorev("en_buyuk_zayif", "listedeki en büyük sayı", ("x",),
                  ((([3, 9, 2],), 9), (([5],), 5), (([-4, -1, -7],), -1), (([1, 8, 8],), 8)))
    c = coz(zayif, d, anlam)
    assert c.bulundu and c.belirsiz
    assert "örnekler tek bir programı belirlemiyor" in c.aciklama and "doğru sonucunu söyle" in c.aciklama


def test_bulamayinca_durust_ve_yapici(py: tuple[Dil, dict[str, str]]) -> None:
    d, anlam = py
    zor = Gorev("bir_atla", "önce tek, sonra çift sıradakiler", ("x",),
                ((([1, 2, 3, 4],), [1, 3, 2, 4]), (([5, 6, 7],), [5, 7, 6]), (([3, 1, 4, 1, 5],), [3, 4, 5, 1, 1])))
    c = coz(zor, d, anlam, en_cok=30_000)
    assert not c.bulundu and c.aciklama.startswith("**Bulamadım.**") and "**Sonraki adım:**" in c.aciklama
