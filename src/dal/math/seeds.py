"""Aritmetik bölgesinin tohum dalları (tasarım belgesi, bölüm 10).

Tohumlar tanımdan gelir: zorunlu sınırlar (payda ≠ 0), kalıplar (x + 0 = x)
ve değişme kuralı (a + b = b + a). Başka hiçbir şey öğretilmez; olgular ve
birleştirme kuralları sistemin kendi denemelerinden doğar.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.branch, core.lifecycle, core.store
    Kullananlar: dunya, math, pipeline.discovery
"""

from __future__ import annotations

from dal.core.branch import Branch, BranchKind, Provenance
from dal.core.lifecycle import State
from dal.core.store import BranchStore

REGION = "matematik/aritmetik"

_GUARDS = [
    ("/", "payda sıfır olamaz", "b != 0"),
    ("^", "sıfırın negatif kuvveti tanımsız", "not (a == 0 and b < 0)"),
]

# (işlem, ad, sınır, dönen argüman ya da sabit)
_IDENTITIES: list[tuple[str, str, str, str | float]] = [
    ("+", "x+0=x", "b == 0", "a"),
    ("+", "0+x=x", "a == 0", "b"),
    ("-", "x-0=x", "b == 0", "a"),
    ("-", "x-x=0", "a == b", 0),
    ("*", "x*0=0", "b == 0", 0),
    ("*", "0*x=0", "a == 0", 0),
    ("*", "x*1=x", "b == 1", "a"),
    ("*", "1*x=x", "a == 1", "b"),
    ("/", "x/1=x", "b == 1", "a"),
    ("/", "0/x=0", "a == 0 and b != 0", 0),
    ("^", "x^1=x", "b == 1", "a"),
    ("^", "x^0=1", "b == 0 and a != 0", 1),
]

_COMMUTATIVE = ("+", "*")


def seed_branches(region: str = REGION) -> list[Branch]:
    out: list[Branch] = []
    for op, message, cond in _GUARDS:
        out.append(Branch.create(region, BranchKind.SINIR, {"op": op, "message": message}, [cond],
                                 provenance=Provenance.TOHUM))
    for op, name, cond, result in _IDENTITIES:
        knowledge: dict[str, object] = {"op": op, "name": name}
        knowledge["returns" if isinstance(result, str) else "const"] = result
        out.append(Branch.create(region, BranchKind.KALIP, knowledge, [cond],
                                 provenance=Provenance.TOHUM))
    for op in _COMMUTATIVE:
        out.append(Branch.create(region, BranchKind.KURAL, {"op": op, "rule": "degisme"},
                                 provenance=Provenance.TOHUM))
    return out


def seed_arithmetic(store: BranchStore, region: str = REGION) -> list[Branch]:
    return [store.ensure(b) for b in seed_branches(region)]


#: Basamak yöntemi yalnızca negatif olmayan tam sayılarda geçerli (zorunlu sınır).
DIGIT_BOUNDARY = "a >= 0 and b >= 0 and a_tam and b_tam"


def digit_method_branches(region: str = REGION, *, boundary: bool = True) -> list[Branch]:
    """Basamak yöntemi kuralları. Tohum olarak verilir ama **aday** doğar:
    yöntemin gerçekten doğru olduğu kanıtla, aralık dışındaki sayılarda test edilerek kazanılır.

    ``boundary=False``: sınırı verilmez; koşul keşfinin onu kendisinin bulması beklenir.
    """
    bnds = [DIGIT_BOUNDARY] if boundary else []
    return [Branch.create(region, BranchKind.KURAL, {"op": op, "rule": "basamak", "base": 10},
                          bnds, provenance=Provenance.TOHUM, state=State.ADAY)
            for op in ("+", "*")]


def seed_digit_methods(store: BranchStore, region: str = REGION) -> list[Branch]:
    return [store.ensure(b) for b in digit_method_branches(region)]
