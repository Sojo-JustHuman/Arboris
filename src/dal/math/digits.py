"""Basamak yöntemi: büyük sayıları rakam tablolarına indirerek toplama ve çarpma.

Kullanıcının önerisi: sisteme her sayıyı değil, **yapı taşlarını** (0–9 rakam
tabloları) ve **birleştirme yolunu** (basamak basamak işlem, elde taşıma)
öğretmek. Böylece hiç görülmemiş, eğitim aralığının çok dışındaki sayılar da
yalnızca bilinen küçük olgulara inerek cevaplanır.

Yöntem kendi başına hesap yapmaz. Her rakam işlemini dışarıdan verilen
``lookup`` ile dallardan sorar (hafıza, kalıp, değişme kuralı). Aranan küçük
olgu yoksa yöntem vazgeçer (``None``). Kullandığı tek "bilgi dışı" işlem sayıyı
basamaklarına ayırmak ve basamakları yerine yazmaktır; bu, onluk sayı
sisteminin gösterimidir, hesap değildir.

Çarpma, toplamayı kullanır: kısmi çarpımlar ve eldeler toplama yöntemiyle
birleştirilir. Bir yöntemin başka bir yöntemi çağırması, dalların birleşerek
yeni yetenek oluşturmasının ilk örneğidir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: math.plans, pipeline.pipeline
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

#: (işlem, x, y) → (değer, kullanılan dal kimlikleri) ya da yoksa None.
#: Değer olduğu gibi döner (ör. 3.5 ya da None); tür denetimi kullanan yöntemin işidir.
Lookup = Callable[[str, int, int], "tuple[Any, tuple[str, ...]] | None"]


class Missing(Exception):
    """Gerekli bir küçük olgu dallarda yok."""


def digits(n: int, base: int = 10) -> list[int]:
    """``base`` tabanında basamaklar, en düşük basamak önce. 0 → [0]."""
    if n < 0:
        raise ValueError("basamak yöntemi negatif sayı almaz")
    if base < 2:
        raise ValueError("taban en az 2 olmalı")
    out = []
    while True:
        n, d = divmod(n, base)
        out.append(d)
        if n == 0:
            return out


def number(ds: list[int], base: int = 10) -> int:
    """Basamakları (en düşük önce) sayıya yazar."""
    return sum(d * base**i for i, d in enumerate(ds))


@dataclass(slots=True)
class Work:
    lookup: Lookup
    base: int = 10
    used: list[str] = field(default_factory=list)
    steps: list[str] = field(default_factory=list)
    lookups: int = 0

    def fact(self, op: str, x: int, y: int) -> Any:
        self.lookups += 1
        r = self.lookup(op, x, y)
        if r is None:
            raise Missing(f"{x} {op} {y}")
        value, ids = r
        self.used.extend(ids)
        return value

    # ---------------------------------------------------------------- toplama
    def add(self, a: int, b: int, note: bool = True) -> int:
        B = self.base
        da, db = digits(a, B), digits(b, B)
        out: list[int] = []
        carry = 0
        for i in range(max(len(da), len(db))):
            x = da[i] if i < len(da) else 0
            y = db[i] if i < len(db) else 0
            s = self.fact("+", x, y)
            desc = f"{x}+{y}={s}"
            if carry:
                tens, unit = divmod(s, B)
                unit = self.fact("+", unit, 1)  # elde: birler basamağına 1 ekle
                s = tens * B + unit
                desc += f", elde ile {s}"
            out.append(s % B)
            carry = s // B
            if note:
                self.steps.append(f"{i + 1}. basamak: {desc} → yaz {s % B}"
                                  + (", elde 1" if carry else ""))
        if carry:
            out.append(carry)
        return number(out, B)

    # ---------------------------------------------------------------- çarpma
    def mul(self, a: int, b: int) -> int:
        B = self.base
        da = digits(a, B)
        total = 0
        for i, y in enumerate(digits(b, B)):
            part: list[int] = [0] * i  # basamak kaydırma: yerine yazmak
            carry = 0
            for x in da:
                p = self.fact("*", x, y)
                if carry:
                    p = self.add(p, carry, note=False)
                part.append(p % B)
                carry = p // B
            if carry:
                part.extend(digits(carry, B))
            partial = number(part, B)
            self.steps.append(f"kısmi çarpım {a}×{y} (basamak {i + 1}) = {partial}")
            total = self.add(total, partial, note=False)
        return total


def solve(op: str, a: int, b: int, lookup: Lookup, base: int = 10) -> tuple[int, Work] | None:
    """Yöntemi uygular. Gerekli bir küçük olgu eksikse None döner."""
    w = Work(lookup, base)
    try:
        if op == "+":
            return w.add(a, b), w
        if op == "*":
            return w.mul(a, b), w
    except Missing:
        return None
    raise ValueError(f"basamak yöntemi bu işlemi bilmiyor: {op!r}")
