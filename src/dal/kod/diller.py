"""Dillerin eylem katalogları. Dal eylemleri isimsiz kutular olarak görür.

Her eylemin bir kimliği (``E1``, ``E2``…), yuva türleri ve deyim mi ifade mi olduğu bilgisi vardır;
bunlar bir formdaki boşluklar gibidir, Dal'a görünür. Eylemin hangi kavram olduğu (``gizli``) Dal'a
gösterilmez: yalnızca kodu yazmak (``yaz``) ve testlerde doğrulamak için tutulur. Kimlikler
karıştırılır, sıradan anlam çıkarılamaz.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.birikim, kod.cekirdek, kod.taslar
    Kullananlar: kod.__main__, kod.cozucu, kod.gozlem, kod.istek, kod.kesif, kod.kollu
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from typing import Any

from dal.kod.cekirdek import KAVRAMLAR, SONRADAN, Kavram

#: Python'da her kavramın yazılışı. Yer tutucular yuva sırasıyla {0}, {1}, …; bloklar girintilenir.
PYTHON = {
    "topla": "({0} + {1})", "cikar": "({0} - {1})", "carp": "({0} * {1})", "bol_tam": "({0} // {1})",
    "kalan": "({0} % {1})", "esit": "({0} == {1})", "kucuk": "({0} < {1})", "uzunluk": "len({0})",
    "indeks": "{0}[{1}]", "bol": "({0} / {1})",
    "yazdir": "print({0})", "dondur": "return {0}", "ata": "{0} = {1}",
    "eger": "if {0}:\n{1}", "dongu": "for {0} in range({1}):\n{2}",
}


@dataclass(frozen=True, slots=True)
class Eylem:
    kimlik: str
    yuvalar: tuple[str, ...]
    deyim: bool
    sablon: str  # dilin yazılışı (Dal'a görünür metin; anlamı değil)
    gizli: str = field(repr=False, compare=False, default="")  # gerçek kavram: Dal'a verilmez


@dataclass
class Dil:
    ad: str
    eylemler: dict[str, Eylem]

    def yaz(self, govde: list[Any], parametreler: tuple[str, ...] = (), girdi: tuple[Any, ...] | None = None,
            parcalar: dict[str, Any] | None = None) -> str:
        """Çekirdek ağacını (düğüm başı eylem kimliği) bu dilde bir ``f(...)`` fonksiyonu olarak yazar.
        ``girdi`` verilirse kum havuzu fonksiyonu bu değerlerle çağırır. Programda kütüphane parçası
        geçiyorsa parçalar (ve onların kullandıkları) ``f``'den önce kendi fonksiyonları olarak yazılır."""
        satirlar = [*self._parca_tanimlari(govde, parcalar or {}),
                    f"def f({', '.join(parametreler)}):", *self._blok(govde, 1)]
        if girdi is not None:
            satirlar.append(f"__girdi__ = {list(girdi)!r}")
        return "\n".join(satirlar) + "\n"

    def _parca_tanimlari(self, govde: Any, parcalar: dict[str, Any]) -> list[str]:
        from dal.core.birikim import cagrilan_parcalar as kullanilan_parcalar

        sira: list[str] = []

        def ekle(ad: str) -> None:
            if ad in sira or ad.startswith("py|"):  # hazır yapılar tanımlanmaz, doğrudan çağrılır
                return
            for alt in kullanilan_parcalar(parcalar[ad].govde):
                ekle(alt)
            sira.append(ad)

        for ad in kullanilan_parcalar(govde):
            ekle(ad)
        out: list[str] = []
        for ad in sira:
            p = parcalar[ad]
            out += [f"def {ad}({', '.join(p.parametreler)}):", *self._blok(p.govde, 1), ""]
        return out

    def _blok(self, govde: list[Any], girinti: int) -> list[str]:
        if not govde:
            return ["    " * girinti + "pass"]
        out: list[str] = []
        for d in govde:
            out += ["    " * girinti + s for s in self._deyim(d, girinti).split("\n")]
        return out

    def _deyim(self, d: Any, girinti: int) -> str:
        e = self.eylemler[d[0]]
        parcalar = []
        for tur, x in zip(e.yuvalar, d[1:], strict=True):
            if tur == "blok":
                parcalar.append("\n".join(s[4 * girinti:] for s in self._blok(x, girinti + 1)))
            else:
                parcalar.append(self._ifade(x))
        return e.sablon.format(*parcalar)

    def _ifade(self, x: Any) -> str:
        bas = x[0]
        if bas == "sayi":
            return str(x[1])
        if bas == "metin":
            return json.dumps(x[1], ensure_ascii=False)
        if bas == "liste":
            return repr(list(x[1]))
        if bas == "ad":
            return str(x[1])
        if bas == "parca":  # birikim çekirdeğinin çağrı düğümü
            if x[1].startswith("py|"):  # Python'un hazır yapısı: sorted(x), x.upper()
                from dal.kod.taslar import tas_yaz

                return tas_yaz(x[1], [self._ifade(a) for a in x[2:]])
            return f"{x[1]}({', '.join(self._ifade(a) for a in x[2:])})"
        e = self.eylemler[bas]
        return e.sablon.format(*(self._ifade(a) for a in x[1:]))


def dil_kur(ad: str, sablonlar: dict[str, str], tohum: int = 0) -> Dil:
    kavramlar: list[Kavram] = [k for k in KAVRAMLAR.values() if k.ad not in SONRADAN]
    random.Random(tohum).shuffle(kavramlar)
    # sonradan eklenenler sona: eski kimlikler (E1…E14) değişmez, öğrenilmiş programlar aynı kalır
    kavramlar += [KAVRAMLAR[a] for a in SONRADAN]
    kavramlar = [k for k in kavramlar if k.ad in sablonlar]
    eylemler = {}
    for i, k in enumerate(kavramlar, 1):
        kim = f"E{i}"
        eylemler[kim] = Eylem(kim, k.yuvalar, k.deyim, sablonlar[k.ad], k.ad)
    return Dil(ad, eylemler)


def python(tohum: int = 0) -> Dil:
    return dil_kur("python", PYTHON, tohum)
