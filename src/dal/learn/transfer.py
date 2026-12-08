"""Alanlar arası aktarım: bir bölgede kanıtlanmış yöntemi benzer bir bölgeye taşımak.

Onluk aritmetikte bulunan uzun çarpma planı (``capraz/kaydir/sutun``) ikili ya da
on altılık tabanda da doğrudur; mod 7 aritmetiğinde yanlıştır. Sistem bunu önceden
bilmez. İki aşamalı karar verir:

1. **Özellik imzası.** Her bölgenin küçük tablosundan (rakam olguları) birkaç yapısal
   özellik okunur: değişme, birim eleman, yutan eleman, sonucun rakam aralığından taşması,
   büyüme, ardıl (x + 1). İki bölgenin imzaları yeterince benzemiyorsa aktarım hiç denenmez.
2. **Yerel kanıt.** İmza benzese bile aktarılan dal **aday** doğar ve kaynak bölgedeki
   kanıtını taşımaz: güveni hedef bölgedeki denemelerle sıfırdan kazanılır. Tutmazsa
   (negatif aktarım) yerel kanıtla yasaklanır; kaynak bölgedeki dal etkilenmez.

Aktarılan dalın kökeni ``aktarildi``, ``source_ref``'i kaynak dalın kimliğidir: hangi
bilginin nereden geldiği her zaman izlenebilir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.branch, core.lifecycle, core.store
    Kullananlar: —
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from dal.core.branch import Branch, BranchKind, Provenance
from dal.core.lifecycle import USABLE_STATES, State
from dal.core.store import BranchStore

#: (bölge, işlem, x, y) → dallardan okunan değer ya da None. Hesap yapmaz.
SmallLookup = Callable[[str, str, int, int], Any]

PROPERTIES = ("degisme", "sifir_birim", "bir_birim", "sifir_yutan", "tasma", "buyume", "ardil")
MIN_SIMILARITY = 0.8


def table(lookup: SmallLookup, region: str, op: str, base: int) -> dict[tuple[int, int], float]:
    """Bölgenin ``op`` için dallardan okunabilen rakam sonuçları (0 … base−1)."""
    out: dict[tuple[int, int], float] = {}
    for x in range(base):
        for y in range(base):
            v = lookup(region, op, x, y)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                out[(x, y)] = float(v)
    return out


def signature(lookup: SmallLookup, region: str, op: str, base: int) -> dict[str, bool] | None:
    """Tablodan okunan yapısal özellikler. Tablo eksikse ``None`` (karar verilmez)."""
    t = table(lookup, region, op, base)
    if len(t) < base * base:
        return None
    digits = range(base)
    pos = range(1, base)
    return {
        "degisme": all(t[(x, y)] == t[(y, x)] for x in digits for y in digits),
        "sifir_birim": all(t[(x, 0)] == x for x in digits),
        "bir_birim": all(t[(x, 1)] == x for x in digits),
        "sifir_yutan": all(t[(x, 0)] == 0 for x in digits),
        "tasma": any(v >= base for v in t.values()),
        "buyume": all(t[(x, y)] >= max(x, y) for x in pos for y in pos),
        "ardil": all(t[(x, 1)] == x + 1 for x in digits),
    }


def similarity(a: Mapping[str, bool], b: Mapping[str, bool]) -> float:
    return sum(a[k] == b[k] for k in PROPERTIES) / len(PROPERTIES)


@dataclass(slots=True)
class TransferReport:
    op: str
    source: str
    target: str
    similarity: float | None
    created: list[str] = field(default_factory=list)
    reason: str = ""

    @property
    def transferred(self) -> bool:
        return bool(self.created)


def transfer_methods(store: BranchStore, lookup: SmallLookup, source: str, target: str, op: str, *,
                     source_base: int = 10, target_base: int, force: bool = False,
                     min_similarity: float = MIN_SIMILARITY) -> TransferReport:
    """Kaynak bölgede güvenilen yöntem dallarını hedef bölgeye aday olarak kopyalar.

    ``force=True`` imza kontrolünü atlar (negatif aktarımın yerel kanıtla yakalandığını
    göstermek için); dallar yine aday doğar.
    """
    sig_s = signature(lookup, source, op, source_base)
    sig_t = signature(lookup, target, op, target_base)
    if sig_s is None or sig_t is None:
        return TransferReport(op, source, target, None, reason="tablo eksik: imza çıkarılamadı")
    sim = similarity(sig_s, sig_t)
    rep = TransferReport(op, source, target, sim)
    if sim < min_similarity and not force:
        diff = [k for k in PROPERTIES if sig_s[k] != sig_t[k]]
        rep.reason = f"imza benzemiyor ({sim:.2f}); farklı özellikler: {', '.join(diff)}"
        return rep
    for rule in store.of_kind(source, BranchKind.KURAL):
        kn = rule.knowledge
        if kn.get("op") != op or kn.get("rule") not in ("basamak", "plan"):
            continue
        if rule.state not in USABLE_STATES:
            continue
        knowledge = {**kn, "base": target_base}
        b = Branch.create(target, BranchKind.KURAL, knowledge, [x.expr for x in rule.boundaries],
                          provenance=Provenance.AKTARILDI, state=State.ADAY, source_ref=rule.id)
        if b.id not in store:
            store.put(b)
            rep.created.append(b.id)
    if not rep.created:
        rep.reason = "kaynak bölgede güvenilen yöntem yok"
    return rep
