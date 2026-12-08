"""Ayrıştırma planları: yöntem keşfinin arama uzayı.

Bir plan, ``op(a, b)`` sorusunu sayıların basamak gösterimini kullanarak küçük
(tek basamaklı) sorulara indirir ve sonuçları birleştirir. Plan üç seçimden
oluşur; bunlar aritmetiğe özgü değil, "bir bütünü parçalarına ayırıp
birleştirme"nin genel biçimleridir:

* ``split``   — parçalar nasıl eşleşir?
    - ``hizali`` : aynı konumdaki parçalar (a_i ile b_i)
    - ``capraz`` : her parça her parçayla (a_i ile b_j)
    - ``sol``    : yalnızca a parçalanır, b bütün kalır (b tek basamaklı olmalı)
    - ``sag``    : yalnızca b parçalanır, a bütün kalır (a tek basamaklı olmalı)
* ``shift``   — parça sonucu konumuna yazılır mı (``kaydir``: ×10^konum) yoksa olduğu gibi mi
  (``kaydirma``)?
* ``combine`` — parça sonuçları nasıl birleşir?
    - ``topla`` : güvenilir bir toplama yöntemiyle (başka bir yöntem dalını çağırır)
    - ``carp``  : yalnızca tek basamaklı parçalar için çarpım tablosuyla
    - ``sutun`` : parça sonuçlarının rakamları konumlarındaki sütunlara yazılır; her sütun
      yalnızca **tek basamaklı toplama tablosu** ile ikişer ikişer indirgenir, iki basamaklı
      çıkan sonucun onlar rakamı bir üst sütuna geçer. Bu, konumlu gösterimin kendisidir
      (bir sütunda 10 birim = üst sütunda 1 birim); hiçbir yöntem dalına dayanmaz.
      Böylece toplama yönteminin kendisi de *verilmeden* bulunabilir.

4 × 2 × 3 = 24 aday plan vardır. Hangilerinin hangi işlem için doğru olduğu
sisteme söylenmez; keşif sırasında doğrulayıcıyla denenerek bulunur.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: math.digits
    Kullananlar: pipeline.discovery, pipeline.pipeline
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import product
from typing import Any

from dal.math.digits import Work, digits, number

SPLITS = ("hizali", "capraz", "sol", "sag")
SHIFTS = ("kaydir", "kaydirma")
COMBINES = ("topla", "carp", "sutun")


class NotApplicable(Exception):
    """Plan bu soruya uygulanamaz (ör. tam sayı olmayan parça sonucu, tek basamak şartı)."""


@dataclass(frozen=True, slots=True)
class Plan:
    split: str
    shift: str
    combine: str

    @property
    def name(self) -> str:
        return f"{self.split}/{self.shift}/{self.combine}"

    def knowledge(self, op: str, base: int = 10) -> dict[str, Any]:
        k: dict[str, Any] = {"op": op, "rule": "plan", "split": self.split, "shift": self.shift,
                             "combine": self.combine}
        if base != 10:
            k["base"] = base
        return k

    @staticmethod
    def from_knowledge(k: dict[str, Any]) -> Plan:
        return Plan(k["split"], k["shift"], k["combine"])


ALL_PLANS = tuple(Plan(*p) for p in product(SPLITS, SHIFTS, COMBINES))


def _small(work: Work, op: str, x: int, y: int) -> int:
    v: Any = work.fact(op, x, y)
    if v is None or isinstance(v, bool):
        raise NotApplicable(f"{x}{op}{y} tanımsız")
    if isinstance(v, float):
        if not v.is_integer():
            raise NotApplicable(f"{x}{op}{y} tam sayı değil")
        v = int(v)
    if v < 0:
        raise NotApplicable(f"{x}{op}{y} negatif")
    return int(v)


def run_plan(plan: Plan, op: str, a: int, b: int, work: Work) -> int:
    """Planı uygular. Küçük olgu eksikse ``digits.Missing``, uygulanamıyorsa ``NotApplicable``."""
    B = work.base
    da, db = digits(a, B), digits(b, B)
    terms: list[tuple[int, int]] = []
    if plan.split == "hizali":
        for i in range(max(len(da), len(db))):
            x = da[i] if i < len(da) else 0
            y = db[i] if i < len(db) else 0
            terms.append((_small(work, op, x, y), i))
    elif plan.split == "capraz":
        for i, x in enumerate(da):
            for j, y in enumerate(db):
                terms.append((_small(work, op, x, y), i + j))
    elif plan.split == "sol":
        if b >= B:
            raise NotApplicable("sol bölme: b tek basamaklı olmalı")
        terms = [(_small(work, op, x, b), i) for i, x in enumerate(da)]
    elif plan.split == "sag":
        if a >= B:
            raise NotApplicable("sağ bölme: a tek basamaklı olmalı")
        terms = [(_small(work, op, a, y), j) for j, y in enumerate(db)]
    else:  # pragma: no cover
        raise ValueError(plan.split)

    if plan.combine == "sutun":
        return columns(work, [(v, k if plan.shift == "kaydir" else 0) for v, k in terms])
    values = [number([0] * k + digits(v, B), B) if plan.shift == "kaydir" else v for v, k in terms]
    if plan.combine == "topla":
        total = values[0]
        for v in values[1:]:
            total = work.add(total, v, note=False)
        return total
    total = values[0]
    for v in values[1:]:
        if total >= B or v >= B:
            raise NotApplicable("çarparak birleştirme yalnızca tek basamaklı parçalarla")
        total = _small(work, "*", total, v)
    return total


def columns(work: Work, terms: list[tuple[int, int]]) -> int:
    """Sütun birleştirmesi: ``(değer, konum)`` parçalarını yalnızca rakam toplamalarıyla toplar.

    Her parçanın rakamları ``konum``'dan başlayarak sütunlara dağıtılır. Bir sütunda birden
    çok rakam varken ikisi alınır, toplamları tablodan okunur; birler rakamı sütuna geri
    döner, onlar rakamı (varsa) bir üst sütuna geçer. Her sütunda tek rakam kalınca sayı
    yazılır.
    """
    B = work.base
    cols: dict[int, list[int]] = {}
    for v, k in terms:
        for t, d in enumerate(digits(v, B)):
            if d:
                cols.setdefault(k + t, []).append(d)
    out: list[int] = []
    k = 0
    while cols:
        col = cols.pop(k, [])
        while len(col) > 1:
            s = _small(work, "+", col.pop(), col.pop())
            ds = digits(s, B)
            if len(ds) > 2:
                raise NotApplicable("rakam toplamı iki basamağı aştı")
            col.append(ds[0])
            if len(ds) == 2:
                cols.setdefault(k + 1, []).append(ds[1])
        out.append(col[0] if col else 0)
        k += 1
    while len(out) > 1 and out[-1] == 0:
        out.pop()
    return number(out, B) if out else 0
