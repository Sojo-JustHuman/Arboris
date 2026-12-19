"""Yapı taşları ve K0: Python'un hazır yapıları (atlastan) çözücünün parçası olur; öğretilen kavramlar
örneksiz cümlelerde birleştirilir."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from dal.core.birikim import Birikim
from dal.kod.ogretim import Ogretim


@lru_cache(maxsize=1)
def _kucuk_atlas() -> dict[str, Any]:
    from dal.kod.atlas import kesfet

    hedef = [("sorted", "hazır", ""), ("reversed", "hazır", ""), ("sum", "hazır", ""), ("len", "hazır", ""),
             ("str.upper", "metot", "str"), ("str.split", "metot", "str"), ("pow", "hazır", "")]
    return kesfet(hedef)


def _ogretim() -> Ogretim:
    from dal.kod.taslar import taslari_ekle

    og = Ogretim(Birikim(), taslar=False)
    assert taslari_ekle(og.birikim, _kucuk_atlas()) >= 5
    return og


def test_taslar_atlastan_ve_guvenli() -> None:
    from dal.kod.taslar import tas_calistir, tas_yaz, taslar

    adlar = {p.ad.split("|")[2] for p in taslar(_kucuk_atlas())}
    assert {"sorted", "reversed", "sum", "str.upper", "str.split"} <= adlar
    assert "pow" not in adlar  # küçük girdiden dev çıktı: kafada çalıştırılmaz
    ters = next(p for p in taslar(_kucuk_atlas())
                if p.ad.split("|")[2] == "reversed" and p.girdi_turleri == ("liste",))
    assert ters.donus == "liste" and tas_calistir(ters.ad, [[1, 2, 3]]) == [3, 2, 1]
    assert tas_yaz(ters.ad, ["x"]) == "list(reversed(x))"


def test_taslarla_cozucu_kisa_programlar_bulur() -> None:
    og = _ogretim()
    c = og.ogret("sırala", [(([3, 1, 2],), [1, 2, 3]), (([9, 4, 6],), [4, 6, 9]), (([],), [])])
    assert c.cozum is not None and c.cozum.deneme < 100 and "return sorted(x)" in c.kod
    c = og.ogret("büyük harf", [(("abc",),"ABC"), (("Dünya",), "DÜNYA"), (("x y",), "X Y")])
    assert c.cozum is not None and c.cozum.dogrulandi  # "ü" doğrulamayı bozmaz (kaçışlı JSON)


def test_orneksiz_cumlede_kavramlar_birlesir_k0() -> None:
    from dal.kod.k0 import SORULAR, sinav

    og = _ogretim()
    og.ogret("sırala", [(([3, 1, 2],), [1, 2, 3]), (([9, 4, 6],), [4, 6, 9]), (([],), [])])
    og.ogret("ters", [(([1, 2, 3],), [3, 2, 1]), (([5, 7],), [7, 5]), (([],), [])])
    og.ogret("toplam", [(([1, 2, 3],), 6), (([5],), 5), (([],), 0)])
    og.ogret("kare", [((3,), 9), ((5,), 25), ((-2,), 4), ((0,), 0)])
    og.ogret("eleman sayısı", [(([4, 5, 6],), 3), (([],), 0), (([7],), 1)])
    c = og.cevapla("listeyi sırala sonra ters çevir")
    assert c is not None and "return ters(sirala(x))" in c.kod and "return list(reversed(x))" in c.kod
    sonuc = {s.soru.cumle: s.gecti for s in sinav(og)}
    assert sonuc["listeyi sırala sonra ters çevir"] and sonuc["sayıların toplamının karesini al"]
    assert sonuc["listede kaç eleman var"]  # "kaç X" = "X sayısı"
    assert not sonuc["listeden 5'ten büyük sayıları süz"]  # bugün beklenmeyen
    assert len(sonuc) == len(SORULAR)


def test_mastarla_ogretilen_kavram_cumlede_taninir() -> None:
    og = _ogretim()
    og.ogret("sıralamak", [(([3, 1, 2],), [1, 2, 3]), (([9, 4, 6],), [4, 6, 9]), (([],), [])])
    og.ogret("ters çevirmek", [(([1, 2, 3],), [3, 2, 1]), (([5, 7],), [7, 5]), (([],), [])])
    c = og.cevapla("listeyi sırala")
    assert c is not None and "return sorted(x)" in c.kod
    c = og.cevapla("listeyi sırala sonra ters çevir")
    assert c is not None and "ters_cevirmek(siralamak(x))" in c.kod


def test_bilinmeyen_adim_sessizce_atlanmaz() -> None:
    og = _ogretim()
    og.ogret("sırala", [(([3, 1, 2],), [1, 2, 3]), (([9, 4, 6],), [4, 6, 9]), (([],), [])])
    for cumle, bilinmeyen in (("listeyi sırala sonra ters çevir", "ters çevir"),
                              ("listeyi sırala ve tekrarları kaldır", "tekrarları kaldır"),
                              ("listeyi sıralayıp ilk elemanını ver", "ilk elemanını")):
        c = og.cevapla(cumle)
        assert c is not None and not c.kod, cumle
        assert "henüz bilmiyorum" in c.metin and f"“{bilinmeyen}”" in c.metin, c.metin
    # tek adımlı istekte eskisi gibi programı verir
    for cumle in ("listeyi sırala", "listeyi sıralar mısın", "bana sırala yap"):
        c = og.cevapla(cumle)
        assert c is not None and "return sorted(x)" in c.kod, cumle
