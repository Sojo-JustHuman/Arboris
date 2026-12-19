"""Geç görünen etki: gecikme ölçülür, o kadar beklenir; kendiliğinden oynayan sensör gecikme sanılmaz."""

from __future__ import annotations

import math
import random
from functools import partial

from dal.donanim.bekleme import BekleyenKanal
from dal.donanim.kanal import KanalBilgi
from dal.donanim.sema import SemaSonucu, semayla_kesfet


class Yavas:
    """``isi``, ``isitici``yi ``tau`` saniyelik gecikmeyle izler. ``kayan`` hiçbir şeye bağlı değildir."""

    def __init__(self, tau: float, etkili: bool = True, kalici: bool = False, tohum: int = 0) -> None:
        self.t, self.tau, self.etkili, self.kalici = 0.0, tau, etkili, kalici
        self.rast = random.Random(tohum)
        self.durum = {"isitici": 0, "lamba": 0}
        self.x, self.an, self.gezen = 0.0, 0.0, 500

    def simdi(self) -> float:
        return self.t

    def uyu(self, s: float) -> None:
        self.t += s

    def kanallar(self) -> list[KanalBilgi]:
        return [KanalBilgi(k, True, True, 0, 100) for k in self.durum] + [
            KanalBilgi(s, True, False, 0, 1000) for s in ("isi", "isik", "gezen")]

    def _ilerlet(self) -> None:
        hedef = 4.0 * self.durum["isitici"] if self.etkili else 0.0
        if not (self.kalici and hedef < self.x):
            self.x = hedef + (self.x - hedef) * math.exp((self.an - self.t) / self.tau)
        self.an = self.t

    def yaz(self, ad: str, deger: int) -> None:
        self._ilerlet()
        self.durum[ad] = deger

    def oku(self, ad: str) -> int:
        self.t += 0.001
        self._ilerlet()
        if ad == "isi":
            return round(200 + self.x)
        if ad == "isik":
            return 10 + 5 * self.durum["lamba"]
        if ad == "gezen":
            self.gezen = max(100, min(900, self.gezen + self.rast.randint(-3, 3)))
            return self.gezen
        return self.durum[ad]


def _kesfet(c: Yavas, bekle: bool = True) -> SemaSonucu:
    return semayla_kesfet(c, ayarlar_arasi=True,
                          bekleyen=partial(BekleyenKanal, saat=c.simdi, uyu=c.uyu) if bekle else None)


def test_yavas_etki_ancak_bekleyince_bulunur() -> None:
    hepsi = {("isitici", "isi"), ("lamba", "isik")}
    assert {(a, s) for a, s, _ in _kesfet(Yavas(0.5), bekle=False).etkiler()} != hepsi
    for tau in (0.01, 0.1, 0.5):
        c = Yavas(tau)
        r = _kesfet(c)
        assert {(a, s) for a, s, _ in r.etkiler()} == hepsi and r.geri_alinamaz == []
        assert c.durum == {"isitici": 0, "lamba": 0}
        assert r.gecikme["isitici"] >= 3 * tau and r.gecikme.get("lamba", 0) < 0.5  # yalnız yavaş bekletir


def test_olmayan_etki_beklemeyle_uydurulmaz() -> None:
    for tohum in range(20):
        r = _kesfet(Yavas(0.5, etkili=False, tohum=tohum))
        assert {(a, s) for a, s, _ in r.etkiler()} == {("lamba", "isik")}


def test_donmeyen_parca_beklense_de_geri_alinamaz_sayilir() -> None:
    assert "isitici" in _kesfet(Yavas(0.2, kalici=True)).geri_alinamaz
