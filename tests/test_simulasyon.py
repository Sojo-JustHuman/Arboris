"""Simülasyon deneyi 1'in küçük bir sürümü: düzen çalışıyor, ölçüler ve rapor tutarlı."""

from __future__ import annotations

from dal.simulasyon.deney1 import calistir, rapor
from dal.simulasyon.dunyalar import _eldesiz_carpim, basamaklar, dunya, sayi


def test_dunya_kurallari() -> None:
    assert sayi(basamaklar(1234, 7), 7) == 1234
    t = dunya("tasimasiz", 10)
    assert t.dogrulayici().hesapla("+", (58, 67))[0] == 15  # 5+6=11→1, 8+7=15→5
    assert _eldesiz_carpim(10)(12, 13) == 156  # (1·10+2)(1·10+3) basamaklar kipte: 1, 5, 6
    m = dunya("maks", 10)
    assert m.dogrulayici().hesapla("+", (192, 381))[0] == 392
    assert m.dogrulayici().hesapla("*", (192, 381))[0] == 181
    assert m.dogrulayici().hesapla("+", (-1, 3))[0] is None  # yalnızca negatif olmayanlarda tanımlı


def test_kucuk_deney_ve_rapor() -> None:
    olcumler = calistir(1, sure=60, dunyalar=(("standart", 5), ("tasimasiz", 6), ("maks", 4)),
                        gunluk=lambda _: None)
    assert len(olcumler) == 6  # 3 dünya × 2 koşul
    assert all(o.bulunan == ["*", "+"] and set(o.dogruluk.values()) == {1.0} for o in olcumler)
    ayri = {o.dunya: o.deneme for o in olcumler if o.kosul == "ayri"}
    ortak = {o.dunya: o.deneme for o in olcumler if o.kosul == "ortak"}
    ilk = next(o.dunya for o in olcumler if o.kosul == "ortak" and o.konum == 1)
    assert ortak[ilk] == ayri[ilk]  # ilk dünyada iki koşul aynı
    metin, ozet = rapor(olcumler, 1)
    assert "Önceden konan ölçütler" in metin and ozet["h3"] is True
