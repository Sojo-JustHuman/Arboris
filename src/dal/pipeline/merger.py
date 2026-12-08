"""Doğrusal ara değerle birleştirme (bölüm 9).

Bilinmeyen ``op(a, b)`` için, bir argüman sabitken diğerinin iki yanındaki
komşu olgulardan doğrusal ara değer önerilir. Her (bölge, işlem, yöntem, eksen)
için ayrı bir birleştirme kural dalı vardır: aynı işlem bir eksende doğrusal
(``a / 4``, payda sabit), diğerinde değildir (``4 / b``). Kural dalları önerinin
kullanılıp kullanılamayacağına kanıtla karar verir; birleştirici karar vermez.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.branch, core.lifecycle, core.store, interfaces
    Kullananlar: pipeline, pipeline.pipeline
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any

from dal.core.branch import Branch, BranchKind, Provenance
from dal.core.lifecycle import USABLE_STATES, State
from dal.core.store import BranchStore
from dal.interfaces import MergeProposal, Question

METHOD = "dogrusal"


def merge_rule(region: str, op: str, axis: int, method: str = METHOD) -> Branch:
    """Kural dalının doğum hali. Kimlik içerikten gelir; depoda varsa o kullanılır."""
    return Branch.create(region, BranchKind.BIRLESTIRME_KURALI,
                         {"op": op, "method": method, "axis": axis},
                         provenance=Provenance.HESAPLANDI)


def rule_for(store: BranchStore, region: str, op: str, axis: int,
             ctx: Mapping[str, object]) -> Branch | None:
    """Bu bağlamda geçerli birleştirme kuralı.

    Koşul keşfi bir kuralı bölebilir: ebeveyn arşivlenir, çocuk yeni bir sınır taşır.
    Bu yüzden kural kimlikle değil, bilgisi ve sınırları üzerinden bulunur. Hiç kural
    yoksa aday doğar; kurallar var ama hiçbiri burada açık değilse öneri yapılmaz.
    """
    matches = [r for r in store.of_kind(region, BranchKind.BIRLESTIRME_KURALI)
               if r.knowledge.get("op") == op and r.knowledge.get("axis") == axis
               and r.knowledge.get("method") == METHOD]
    if not matches:
        return store.ensure(merge_rule(region, op, axis))
    live = [r for r in matches if r.state is not State.ARSIV and r.is_open(ctx).open]
    if not live:
        return None
    return max(live, key=lambda r: (r.state in USABLE_STATES, r.evidence.n, r.id))


class LinearMerger:
    def __init__(self, axes: tuple[int, ...] = (1, 0)) -> None:
        self.axes = axes

    def proposals(self, store: BranchStore, question: Question, *,
                  commutative: bool = False,
                  ctx: Mapping[str, object] | None = None) -> Iterator[MergeProposal]:
        """Eksen başına bir öneri. İşlem değişmeliyse olgular ters sırada da aranır:
        ``(18, 1)`` hiç hesaplanmamış olabilir çünkü ``(1, 18)`` değişme kuralıyla cevaplandı."""
        if ctx is None:
            ctx = {"a": question.args[0], "b": question.args[1]} if len(question.args) == 2 else {}
        yield from self._along(store, question, question.args, ctx)
        if commutative and len(question.args) == 2:
            yield from self._along(store, question, (question.args[1], question.args[0]), ctx)

    def _along(self, store: BranchStore, question: Question,
               args: tuple[Any, ...], ctx: Mapping[str, object]) -> Iterator[MergeProposal]:
        for axis in self.axes:
            if axis >= len(args) or isinstance(args[axis], str):
                continue
            n = store.neighbors(question.region, question.op, args, axis)
            if n.low is None or n.high is None:
                continue
            x0, y0 = n.low.knowledge["args"][axis], n.low.knowledge["result"]
            x1, y1 = n.high.knowledge["args"][axis], n.high.knowledge["result"]
            value = y0 + (y1 - y0) * (args[axis] - x0) / (x1 - x0)
            rule = rule_for(store, question.region, question.op, axis, ctx)
            if rule is not None:
                yield MergeProposal(value, METHOD, (n.low.id, n.high.id), rule.id)

    def propose(self, store: BranchStore, question: Question) -> MergeProposal | None:
        return next(self.proposals(store, question), None)
