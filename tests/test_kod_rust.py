"""Kafada deneme: Rust (dal_kod_rs) ile Python (referans) birebir aynı sonucu verir.

Aynı görevler iki arka uçla çözülür; çözüm, deneme sayısı, aile, yakın adaylar (kodları, kaç örnek
tuttukları, imzaları) ve belirsizlik uyarıları aynı olmalı. Rust'ın birebir yapamadığı adaylar (Python'un
hazır yapıları, i64'ü aşan sayılar) Python'a geri verilir; bunlar da sınanır."""

from __future__ import annotations

from typing import Any

import pytest

from dal.core.birikim import Birikim
from dal.kod import cozucu
from dal.kod.cozucu import coz
from dal.kod.diller import python
from dal.kod.gorev import BIRIKIM_GOREVLERI, COZULEMEZ, EK_BIRLESIK, GOREVLER, Gorev
from dal.kod.kesif import kesfet

pytestmark = pytest.mark.skipif(not cozucu.rust_var(), reason="dal_kod_rs kurulu değil (rust/README.md)")


def _ozet(c: Any) -> tuple[Any, ...]:
    return (c.bulundu, c.dogrulandi, c.kod, c.aile, c.deneme,
            [(y.kod, y.tutan, y.imza, y.girdi, y.bulunan) for y in c.yakinlar], c.belirsiz, c.kullanilan_parcalar)


def _iki_kez(gorevler: list[Gorev], birikimli: bool, monkeypatch: Any, taslar: bool = False) -> None:
    dil = python()
    anlam = kesfet(dil).anlamlar
    sonuc = {}
    for arka in ("python", "rust"):
        monkeypatch.setattr(cozucu, "ARKA_UC", arka)
        b = Birikim() if birikimli else None
        if taslar and b is not None:
            from dal.kod.taslar import taslari_ekle
            from tests.test_taslar_k0 import _kucuk_atlas

            taslari_ekle(b, _kucuk_atlas())
        sonuc[arka] = [_ozet(coz(g, dil, anlam, birikim=b)) for g in gorevler]
    for g, p, r in zip(gorevler, sonuc["python"], sonuc["rust"], strict=True):
        assert p == r, g.ad


def test_bilinen_gorevler_ayni(monkeypatch: Any) -> None:
    _iki_kez(list(GOREVLER), birikimli=False, monkeypatch=monkeypatch)


def test_birikimli_ve_cozulemeyenler_ayni(monkeypatch: Any) -> None:
    # parçalar (kullanıcı parçaları Rust'ta çalışır), yakın adaylar ve tükenen aramalar
    _iki_kez([*GOREVLER, *BIRIKIM_GOREVLERI, *EK_BIRLESIK[:6], *COZULEMEZ[:3]], birikimli=True,
             monkeypatch=monkeypatch)


def test_metin_secerek_ve_hazir_yapilar_ayni(monkeypatch: Any) -> None:
    hesap = Gorev("hesap", "hesap", ("a", "islem", "b"),
                  (((3, "+", 4), 7), ((10, "+", 5), 15), ((9, "-", 5), 4), ((10, "-", 3), 7), ((2, "^", 3), 8),
                   ((3, "^", 2), 9), ((2, "^", 5), 32)))
    metinler = [Gorev("buyut", "büyük harf", ("x",), ((("abc",), "ABC"), (("Dünya",), "DÜNYA"))),
                Gorev("sirala", "sırala", ("x",), ((([3, 1, 2],), [1, 2, 3]), (([9, 4, 6],), [4, 6, 9]))),
                Gorev("dev", "dev sayı", ("x",), (((10**30,), 10**30 + 1), ((5,), 6)))]  # i64'e sığmaz: Python
    _iki_kez([hesap, *metinler], birikimli=True, monkeypatch=monkeypatch, taslar=True)
