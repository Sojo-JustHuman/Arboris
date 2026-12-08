"""Yöntem keşfi: üret → dene → kısıtla (Popper tarzı).

Sisteme hangi ayrıştırma planının hangi işlem için doğru olduğu söylenmez.
Keşif şöyle işler:

1. **Üret.** Genel plan uzayındaki her plan (``plans.ALL_PLANS``, 16 aday) için bir
   aday yöntem dalı oluşturulur.
2. **Dene.** Her deneme sorusu bir kez gerçekten hesaplanır (tek doğrulayıcı çağrısı).
   Uygulanabilen her aday aynı soruyu kendi planıyla, yalnızca küçük olgulardan çözer;
   sonuç gerçek hesapla karşılaştırılır ve adayın kanıtına yazılır.
3. **Kısıtla.** Yanlışı tekrarlanan aday yasaklanır (kullanıcının kuralı: ilk hata nötr,
   tekrar eden hata −1) ve bir daha denenmez. Böylece arama daralır.

Keşfedilen plan sıradan bir yöntem dalıdır: sınırı, kanıtı, yaşam döngüsü ve
bağımlılıkları vardır; denetlenir, bozulursa şüpheli işaretlenir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.branch, core.lifecycle, interfaces, math.plans, math.seeds,
        pipeline.pipeline
    Kullananlar: pipeline
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from dal.core.branch import Branch, BranchKind, Provenance
from dal.core.lifecycle import USABLE_STATES, State
from dal.interfaces import Question
from dal.math.plans import ALL_PLANS, Plan
from dal.math.seeds import DIGIT_BOUNDARY, REGION
from dal.pipeline.pipeline import Pipeline, strict


def plan_branch(op: str, plan: Plan, region: str = REGION, base: int = 10) -> Branch:
    return Branch.create(region, BranchKind.KURAL, plan.knowledge(op, base), [DIGIT_BOUNDARY],
                         provenance=Provenance.KESFEDILDI, state=State.ADAY)


@dataclass(frozen=True, slots=True)
class CandidateReport:
    plan: Plan
    rule_id: str
    state: State
    exact: int
    wrong: int
    not_applicable: int
    avg_lookups: float


@dataclass(frozen=True, slots=True)
class DiscoveryReport:
    op: str
    probes: int
    verifier_calls: int
    trials: int
    candidates: tuple[CandidateReport, ...]

    @property
    def found(self) -> tuple[CandidateReport, ...]:
        return tuple(c for c in self.candidates if c.state in USABLE_STATES)

    @property
    def banned(self) -> tuple[CandidateReport, ...]:
        return tuple(c for c in self.candidates if c.state is State.YASAK)


def discover(pipeline: Pipeline, op: str, probes: Sequence[tuple[int, int]],
             region: str = REGION, candidates: Sequence[Plan] = ALL_PLANS,
             base: int = 10) -> DiscoveryReport:
    store, verifier = pipeline.store, pipeline.verifier
    rules = [store.ensure(plan_branch(op, p, region, base)).id for p in candidates]
    not_applicable: Counter[str] = Counter()
    lookups: Counter[str] = Counter()
    calls0 = getattr(verifier, "runs", 0)
    trials = 0
    for a, b in probes:
        q = Question(region, op, (a, b))
        actual = verifier.run(q).value
        for rid in rules:
            rule = store.get(rid)
            if rule.state in (State.YASAK, State.ARSIV):
                continue  # kısıtla: elenen (ya da bölünen) aday bir daha denenmez
            res = pipeline.method_value(rule, a, b)
            if isinstance(res, str):
                not_applicable[rid] += 1
                continue
            value, work = res
            trials += 1
            lookups[rid] += work.lookups
            outcome = strict(verifier.compare(value, actual, q).outcome, rule)
            store.record(rid, outcome, pipeline.cfg.lifecycle)
            pipeline.learner.observe_trial(store, rid, pipeline.context(q), outcome)
            if pipeline.cfg.track_dependencies:
                store.link(rid, tuple(dict.fromkeys(work.used)))
    reports = []
    for p, rid in zip(candidates, rules, strict=True):
        r = store.get(rid)
        tried = r.evidence.n
        reports.append(CandidateReport(p, rid, r.state, r.evidence.exact, r.evidence.wrong,
                                       not_applicable[rid], lookups[rid] / tried if tried else 0.0))
    return DiscoveryReport(op, len(probes), getattr(verifier, "runs", 0) - calls0, trials,
                           tuple(reports))
