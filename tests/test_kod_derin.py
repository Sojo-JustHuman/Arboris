"""Genel arama (``dal.kod.derin``): bilinen program biçimlerine sığmayan küçük programlar.

Buradaki görevler kod yazma sınavından (``dal.kod.olcum``) alınmamıştır; arama bu alıştırmalarla geliştirildi, sınava
bakılarak değil. Her program, aramanın görmediği yeni girdilerde de sınanır.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from dal.core.birikim import Birikim
from dal.dil.sohbet import Dal
from dal.kod.acikla import atlas
from dal.kod.cozucu import Cozum, ayni_json, coz
from dal.kod.gorev import Gorev, yeni_girdiler
from dal.kod.istek import _python
from dal.kod.kesif import yorumla
from dal.kod.kum_havuzu import calistir_toplu
from dal.kod.taslar import taslari_ekle


def _coz(ad: str, ps: tuple[str, ...], ornekler: list[tuple[tuple[Any, ...], Any]]) -> Cozum:
    dil, anlam = _python()
    b = Birikim()
    taslari_ekle(b, atlas())
    return coz(Gorev(ad, ad, ps, tuple(ornekler)), dil, anlam, birikim=b)


def _yanlislar(c: Cozum, f: Callable[..., Any]) -> list[Any]:
    out = []
    for x in yeni_girdiler([x for x, _ in c.gorev.ornekler], 30, c.gorev.ad):
        try:
            y = f(*x)
        except Exception:  # bu girdide görevin kendisi tanımsız
            continue
        _, deger, hata = yorumla(c.govde or [], _python()[1], dict(zip(c.gorev.parametreler, x, strict=True)), c.parcalar)
        if hata or not ayni_json(deger, json.dumps(y, ensure_ascii=False)):
            out.append((x, y, deger))
    return out


ALISTIRMA: list[tuple[str, tuple[str, ...], Callable[..., Any], list[tuple[Any, ...]]]] = [
    ("esikten_buyukler", ("x", "n"), lambda x, n: [v for v in x if v > n],
     [([3, 9, 6], 5), ([1, 2, 8], 1), ([5, 7, 12, 0], 7)]),
    ("ikiyle_carp", ("x",), lambda x: [2 * v for v in x], [([1, 2, 3],), ([5],), ([0, -4],)]),
    ("ilk_harfler", ("m",), lambda m: "".join(w[0] for w in m.split()), [("ali veli",), ("bir iki uc",), ("zor is",)]),
    ("uclu_sayisi", ("x",), lambda x: sum(v % 3 == 0 for v in x),
     [([3, 4, 9],), ([1, 2],), ([6, 12, 0, 7],), ([3, 3, 3, 3, 8],), ([11, 5, 6],)]),
    ("bolen_sayisi", ("n",), lambda n: sum(n % i == 0 for i in range(1, n + 1)),
     [(1,), (6,), (7,), (12,), (9,), (16,), (10,)]),
    ("bol_sifirli", ("a", "b"), lambda a, b: "hata" if b == 0 else a / b, [(6, 2), (7, 2), (5, 0), (9, 0), (8, 4)]),
    ("ilk_uc", ("x",), lambda x: x[:3], [([4, 5, 6, 7],), ([1, 2],), ([9, 8, 7, 6, 5],)]),
]


@pytest.mark.parametrize(("ad", "ps", "f", "girdiler"), ALISTIRMA, ids=[a[0] for a in ALISTIRMA])
def test_alistirma_yeni_girdide_de_dogru(ad: str, ps: tuple[str, ...], f: Callable[..., Any],
                                         girdiler: list[tuple[Any, ...]]) -> None:
    c = _coz(ad, ps, [(x, f(*x)) for x in girdiler])
    assert c.bulundu and c.dogrulandi and c.aile == "genel arama"
    assert _yanlislar(c, f) == []


def test_yapilar_yorumlandigi_gibi_calisir() -> None:
    """Arboris'in kafasında hesapladığı ile gerçek Python'un verdiği aynı olmalı (yazılış = davranış)."""
    for ad, ps, f, girdiler in ALISTIRMA:
        c = _coz(ad, ps, [(x, f(*x)) for x in girdiler])
        yeni = yeni_girdiler(girdiler, 15, ad)
        gercek = calistir_toplu([_python()[0].yaz(c.govde, ps, x, c.parcalar) for x in yeni])
        for x, g in zip(yeni, gercek, strict=True):
            _, deger, hata = yorumla(c.govde or [], _python()[1], dict(zip(ps, x, strict=True)), c.parcalar)
            assert hata == (g.hata is not None) and (hata or ayni_json(deger, g.deger)), (ad, x)


HESAP = [((6, "+", 2), 8), ((9, "+", 4), 13), ((6, "-", 2), 4), ((9, "-", 4), 5), ((6, "*", 2), 12), ((9, "*", 4), 36)]


def test_hesap_makinesi_kusuratli_boler() -> None:
    c = _coz("hesap", ("a", "op", "b"), [*HESAP, ((6, "/", 2), 3), ((9, "/", 4), 2.25), ((7, "/", 2), 3.5)])
    assert c.saglam and "(a / b)" in c.kod and "//" not in c.kod


def test_hesap_makinesi_sifira_bolmeyi_bilir() -> None:
    c = _coz("hesap", ("a", "op", "b"), [*HESAP, ((6, "/", 2), 3), ((9, "/", 4), 2.25), ((7, "/", 2), 3.5),
                                         ((5, "/", 0), "hata"), ((8, "/", 0), "hata")])
    assert c.bulundu and c.dogrulandi

    def dogru(a: int, op: str, b: int) -> Any:
        return {"+": a + b, "-": a - b, "*": a * b, "/": "hata" if b == 0 else a / b}[op]

    assert _yanlislar(c, dogru) == []


def test_sohbette_hesap_makinesi(tmp_path: Path, kurulu_atlas: Path) -> None:
    d = Dal(tmp_path / "h.jsonl")
    y = d.soyle("hesap makinesi şu demek: (6, +, 2) -> 8, (9, +, 4) -> 13, (6, -, 2) -> 4, (9, -, 4) -> 5, "
                "(6, *, 2) -> 12, (9, *, 4) -> 36, (6, /, 2) -> 3, (9, /, 4) -> 2.25, (7, /, 2) -> 3.5, "
                "(5, /, 0) -> hata, (8, /, 0) -> hata").metin
    assert "Öğrendim" in y and "(b == 0)" in y and "(a / b)" in y and "hata" in y
    assert "(a / b)" in d.soyle("bana hesap makinesi yap").metin


def test_rastlanti_ogrenilmis_sayilmaz(tmp_path: Path, kurulu_atlas: Path) -> None:
    """En sık geçen eleman: elindeki yapılarla yazamaz ama örneklere rastlantıyla uyan bir program vardır. Onu
    "öğrendim" diye kaydetmez; neden emin olmadığını ve neyi bilmek istediğini söyler."""
    ornek = [(([1, 1, 2],), 1), (([3, 4, 4, 9],), 4), (([7],), 7), (([5, 2, 2, 5, 5],), 5), (([8, 1, 8, 0],), 8)]
    c = _coz("en_sik", ("x",), ornek)
    assert not c.saglam
    assert not c.bulundu or (c.zayif is not None and "Emin değilim" in c.aciklama and "Sana sorum" in c.aciklama)
    d = Dal(tmp_path / "h.jsonl")
    y = d.soyle("en sık şu demek: " + ", ".join(f"{x[0]} -> {s}" for x, s in ornek)).metin
    assert "Öğrendim" not in y and "aydetmedim" in y


def test_iki_ornekten_genel_arama_yapilmaz() -> None:
    c = _coz("az", ("x",), [(([3, 1, 2],), [2, 1]), (([4, 9],), [9])])
    assert c.aile != "genel arama"


def test_ornek_yazimi_sessizce_atlanmaz() -> None:
    from dal.kod.istek import okunamayan_degerler
    from dal.kod.ogretim import ornekleri_oku

    assert ornekleri_oku("(5, /, 0) -> hata, (6, /, 2) -> 3") == [((5, "/", 0), "hata"), ((6, "/", 2), 3)]
    assert ornekleri_oku('"Ali" -> "ALİ", “artı” -> Eksi') == [(("Ali",), "ALİ"), (("artı",), "Eksi")]
    assert ornekleri_oku('["elma", "su"] -> ["su"], ["a"] -> []') == [((["elma", "su"],), ["su"]), ((["a"],), [])]
    yarim = "(6, /, 2) -> 3, (5, /, 0) -> sıfıra bölünmez"
    assert okunamayan_degerler(yarim) == ["(5, /, 0) -> sıfıra bölünmez"] and ornekleri_oku(yarim) == []


def test_sohbette_suzme_ogrenilir(tmp_path: Path, kurulu_atlas: Path) -> None:
    d = Dal(tmp_path / "h.jsonl")
    y = d.soyle('uzun kelimeler şu demek: ["elma", "su", "armut"] -> ["elma", "armut"], ["bir", "iki"] -> [], '
                '["ali", "veli", "kırk"] -> ["veli", "kırk"], ["kum", "taşlar"] -> ["taşlar"]').metin
    assert "Öğrendim" in y and "len(v)" in y
