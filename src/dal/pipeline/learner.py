"""Kanıtı işleyen öğrenici (bölüm 10).

* Doğrulayıcının hesapladığı sonuç yeni bir olgu dalı olur. Doğrulayıcıdan
  geldiği için doğrudan etkin durumda ve bir kesin kanıtla doğar.
* Birleştirme denemelerinin ve denetimlerin hükmü ilgili kural dalına yazılır;
  kural dalının durumu (aday → etkin → kararlı / yasak) kanıttan türetilir.
* Bir dal cevap verdiğinde eşleştirme maliyeti ve kazandırdığı hesap net fayda
  sayacına yazılır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.branch, core.evidence, core.expr, core.lifecycle, core.store,
        interfaces, learn.conditions, learn.synthesis
    Kullananlar: pipeline, pipeline.pipeline
"""

from __future__ import annotations

import random
from collections import defaultdict, deque
from collections.abc import Mapping, Sequence
from typing import Any

from dal.core.branch import Branch, BranchKind, Provenance
from dal.core.evidence import Evidence, Outcome
from dal.core.expr import EvalError, compile_expr
from dal.core.lifecycle import DEFAULT_CONFIG, LifecycleConfig, State
from dal.core.store import BranchStore
from dal.interfaces import Answer, Method, Question, Verdict
from dal.learn.conditions import Condition, Example, find_condition, holds, validate
from dal.learn.synthesis import PRIMITIVE_OPS, Piece, synthesize_pieces

MAX_OBSERVATIONS = 400
ABSTRACT_SAMPLE = 24  # formül aramasında kullanılan olgu sayısı (gerisi doğrulama için)
ABSTRACT_MIN_FACTS = 16
ABSTRACT_MIN_DISTINCT = 3  # her değişkenin en az bu kadar farklı değeri görülmüş olmalı
#: Soyutlanmış kalıp güvenilmeden önce kaç *yeni* soruda doğru çıkmalı. Genel yaşam döngüsü
#: eşiği (3) burada yetmez: 0#0..0#7 olgularından çıkan ``a`` formülü sonraki 0#8, 0#9, 1#0
#: sorularında da tutar. Az sayıda olgudan genelleme yapan dal daha çok kanıt ister.
ABSTRACT_MIN_TRIALS = 8
#: Öğrenilmiş (koşulu keşfedilmiş) dalları işaretleyen alan; deneme süresi kuralı bunlara da uygulanır.
LEARNED_KEY = "ogrenildi"


class EvidenceLearner:
    def __init__(self, cfg: LifecycleConfig = DEFAULT_CONFIG, *, discover_conditions: bool = True) -> None:
        self.cfg = cfg
        self.discover_conditions = discover_conditions
        # Kural başına son denemeler: bağlam + sonuç. Koşul keşfinin hammaddesi.
        self.observations: dict[str, deque[tuple[dict[str, object], Outcome]]] = defaultdict(
            lambda: deque(maxlen=MAX_OBSERVATIONS))
        self.splits: list[tuple[str, str, Condition]] = []  # (ebeveyn, çocuk, koşul)
        self.fact_counts: dict[tuple[str, str], int] = defaultdict(int)
        self.abstractions: list[tuple[str, list[Piece]]] = []  # (işlem, bulunan parçalar)

    # ---------------------------------------------------------------- koşul keşfi
    def observe_trial(self, store: BranchStore, rule_id: str, ctx: Mapping[str, object],
                      outcome: Outcome) -> Branch | None:
        """Denemeyi kaydeder; kuralın sonuçları karışıksa ayıran koşulu arar ve kuralı böler."""
        obs = self.observations[rule_id]
        obs.append((dict(ctx), outcome))
        if not self.discover_conditions:
            return None
        ok = sum(1 for _, o in obs if o is not Outcome.YANLIS)
        bad = len(obs) - ok
        if ok < 8 or bad < 4 or len(obs) < 24 or len(obs) % 4:
            return None
        return self.try_split(store, rule_id)

    def try_split(self, store: BranchStore, rule_id: str) -> Branch | None:
        rule = store.get(rule_id)
        obs = list(self.observations[rule_id])
        examples = [Example(c, o is not Outcome.YANLIS) for c, o in obs]
        # Ayrılan pay her denemede kayar: tek bir şanssız bölünme (ör. nadir bir durumun bütün
        # örnekleri ayrılan payda) koşulun bulunmasını kalıcı olarak engellemesin.
        fold = (len(examples) // 4) % 4
        held = examples[fold::4]
        train = [e for i, e in enumerate(examples) if i % 4 != fold]
        variables = [k for k, v in obs[0][0].items() if not isinstance(v, str)]
        cond = find_condition(train, variables)
        if cond is None or not validate(cond, held):
            return None
        # Çocuk dal yalnızca *ayrılan paydaki* (koşulu bulurken görülmemiş) örneklerin
        # kanıtıyla doğar; eğitim örnekleri kendi kendini doğrulamasın. Ayrıca deneme
        # süresindedir: yeni sorularda yeterince kesin sonuç vermeden güvenilmez.
        ev = Evidence()
        for e in held:
            if holds(cond.expr, e.ctx):
                ev.record(Outcome.KESIN if e.ok else Outcome.YANLIS)
        child = Branch.create(rule.region, rule.kind, rule.knowledge,
                              [*rule.boundaries, cond.expr], provenance=rule.provenance,
                              state=State.ADAY, evidence=ev, source_ref=rule.id,
                              extra={LEARNED_KEY: "kosul"})
        if child.id in store:
            return None
        child.refresh_state(self.cfg)
        store.put(child)
        store.set_state(rule.id, State.ARSIV)
        self.observations[child.id].extend((c, o) for c, o in obs if holds(cond.expr, c))
        self.splits.append((rule.id, child.id, cond))
        return child

    @staticmethod
    def fact_branch(question: Question, value: Any) -> Branch:
        return Branch.create(question.region, BranchKind.OLGU,
                             {"op": question.op, "args": list(question.args), "result": value},
                             provenance=Provenance.HESAPLANDI, state=State.ETKIN,
                             evidence=Evidence(exact=1))

    def remember(self, store: BranchStore, question: Question, value: Any) -> Branch:
        fact = self.fact_branch(question, value)
        if fact.id not in store:
            self.fact_counts[(question.region, question.op)] += 1
        return store.ensure(fact)

    # ---------------------------------------------------------------- soyutlama
    def due_for_abstraction(self, store: BranchStore, region: str, op: str) -> bool:
        """Olgu sayısı 8, 16, 32... olduğunda ve işlemin canlı bir formül kalıbı yokken."""
        if op in PRIMITIVE_OPS:
            return False
        n = self.fact_counts[(region, op)]
        if n < ABSTRACT_MIN_FACTS or n & (n - 1):
            return False
        return not any(k.knowledge.get("op") == op and "formula" in k.knowledge
                       and k.state not in (State.YASAK, State.ARSIV)
                       for k in store.of_kind(region, BranchKind.KALIP))

    def abstract(self, store: BranchStore, region: str, op: str) -> list[Branch]:
        """İşlemin olgularından formül (gerekirse koşullu parçalar) çıkarır; aday kalıp dalları yazar.

        Formül olguların bir örnekleminden bulunur, sonra *bütün* olgularla sınanır;
        tutmazsa hiçbir dal yazılmaz. Yazılan dallar aday doğar: güveni, hiç görmediği
        (ör. aralık dışı) sorularda doğrulayıcıyla karşılaştırılarak kazanılır.
        """
        facts = [b for b in store.region(region)
                 if b.kind is BranchKind.OLGU and b.knowledge.get("op") == op
                 and b.state in (State.ETKIN, State.KARARLI) and b.knowledge.get("result") is not None]
        points = []
        for f in facts:
            args, r = f.knowledge["args"], f.knowledge["result"]
            if len(args) != 2 or isinstance(r, bool) or not isinstance(r, (int, float)):
                continue  # formül sentezi iki girdili sayısal işlemler için; başka dünyalarda atlanır
            x, y = args
            if isinstance(x, (int, float)) and isinstance(y, (int, float)):
                ctx = {"a": x, "b": y, "a_tam": float(x).is_integer(), "b_tam": float(y).is_integer()}
                points.append((ctx, float(f.knowledge["result"])))
        if len(points) < ABSTRACT_MIN_FACTS:
            return []
        if min(len({c[v] for c, _ in points}) for v in ("a", "b")) < ABSTRACT_MIN_DISTINCT:
            return []  # tek bir satırdan (ör. hep a = 0) genelleme yapılmaz
        rng = random.Random(len(points))
        sample = rng.sample(points, min(ABSTRACT_SAMPLE, len(points)))
        pieces = synthesize_pieces(sample, ("a", "b"))
        if not pieces or not all(_explains(pieces, c, y) for c, y in points):
            return []
        out = []
        for p in pieces:
            b = Branch.create(region, BranchKind.KALIP,
                              {"op": op, "name": f"{op}: {p.formula}", "formula": p.formula},
                              [p.condition] if p.condition else [], provenance=Provenance.SOYUTLANDI,
                              state=State.ADAY, extra={LEARNED_KEY: "soyutlama"})
            out.append(store.ensure(b))
        self.abstractions.append((op, pieces))
        return out

    def judge(self, store: BranchStore, branch_id: str, outcome: Outcome) -> State:
        return store.record(branch_id, outcome, self.cfg)

    def credit(self, store: BranchStore, branch_ids: Sequence[str], match_cost_ns: float,
               saved_cost_ns: float) -> None:
        for bid in branch_ids:
            store.record_use(bid, match_cost_ns, saved_cost_ns)

    # Learner protokolü --------------------------------------------------------
    def observe(self, store: BranchStore, answer: Answer, verdict: Verdict | None) -> None:
        if answer.method is Method.CALISTIRMA:
            self.remember(store, answer.question, answer.value)

    def propose(self, store: BranchStore, answer: Answer) -> Sequence[Branch]:
        return []  # aday kalıp ve sınır üretimi A3'te


def _explains(pieces: Sequence[Piece], ctx: Mapping[str, object], y: float) -> bool:
    for p in pieces:
        if p.condition and not holds(p.condition, ctx):
            continue
        try:
            v = compile_expr(p.formula).evaluate_number(ctx)
        except EvalError:
            return False
        return abs(v - y) <= 1e-9 * max(1.0, abs(y))
    return False
