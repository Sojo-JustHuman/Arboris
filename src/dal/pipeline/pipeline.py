"""Yedi adımlı çözüm hattı (tasarım belgesi, bölüm 8).

    1. yönlendirme  2. sınır  3. hafıza  4. kalıp ve kural  5. birleştirme
    6. okuyarak doğrulama  7. korumalı ortamda çalıştırma

Soru, cevabı bulan ilk ucuz adımda hattan çıkar. Her adım ize yazılır.
``allow_compute=False`` iken 6. ve 7. adımlar kapalıdır; dallar cevap
veremezse sistem tahmin etmez, "bilmiyorum" der (KWIK).

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.branch, core.evidence, core.expr, core.lifecycle, core.store, dunya,
        interfaces, invent.dsl, invent.engine, math.digits, math.expression, math.plans,
        pipeline.learner, pipeline.merger, pipeline.router
    Kullananlar: dil.sohbet, dunya, invent.engine, pipeline, pipeline.discovery
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from typing import Any

from dal.core.branch import Branch, BranchKind
from dal.core.evidence import Outcome
from dal.core.expr import EvalError, compile_expr
from dal.core.lifecycle import DEFAULT_CONFIG, USABLE_STATES, LifecycleConfig, State
from dal.core.store import BranchStore, Tier
from dal.interfaces import Answer, Method, Question, TraceStep, Verifier
from dal.invent import dsl as invent_dsl
from dal.invent import engine as invent_engine
from dal.invent.engine import PROGRAM_RULE
from dal.math import digits, plans
from dal.math.expression import Lit, OpNode, parse_expression
from dal.pipeline.learner import ABSTRACT_MIN_TRIALS, LEARNED_KEY, EvidenceLearner
from dal.pipeline.merger import LinearMerger
from dal.pipeline.router import TableRouter

EXACT_SHARE = 0.99  # bir kuralın "kesin" sayılması için başarılarının kesin olma oranı


def strict(outcome: Outcome, rule: Branch) -> Outcome:
    """Kesin olduğunu iddia eden yöntemlerde (basamak, plan) "yaklaşık" başarısızlıktır.

    Doğrulayıcının %2 toleransı ara değer kuralları içindir. Bir tam sayı yöntemi
    36.493.480 yerine 36.483.480 bulursa bu "yakın" değil, bozuk bir parçanın işaretidir.
    """
    exact_claim = rule.knowledge.get("rule") in METHOD_RULES or "formula" in rule.knowledge
    if outcome is Outcome.YAKLASIK and exact_claim:
        return Outcome.YANLIS
    return outcome


METHOD_RULES = ("basamak", "plan", "program")


def _formula_value(formula: str, ctx: dict[str, object]) -> Any:
    """Formül kalıbının değeri; tam sayı girdilerde tam sayı sonuç tam sayı olarak döner."""
    try:
        v = compile_expr(formula).evaluate_number(ctx)
    except EvalError:
        return None
    if v.is_integer() and ctx.get("a_tam") and ctx.get("b_tam") and abs(v) < 2**53:
        return int(v)
    return v


@dataclass(frozen=True, slots=True)
class PipelineConfig:
    allow_compute: bool = True  # 6–7. adımlar (doğrulayıcı) açık mı
    learn: bool = True  # aday kurallar denensin ve kanıt yazılsın mı
    allow_approx: bool = False  # yalnızca yaklaşık güvenilen kurallar kullanılabilir mi
    audit_rate: float = 0.01  # güvenli kuralların rastgele denetlenme oranı
    cool_every: int = 1000  # kaç cevapta bir net fayda kontrolü yapılır
    seed: int = 0
    track_dependencies: bool = True  # bağımlılık takibi, hata teşhisi ve şüphe yayılımı
    explore_rate: float = 0.1  # yasaklı kuralların öğrenirken yeniden denenme oranı (koşul keşfi için)
    abstract: bool = True  # ilkel olmayan işlemlerin olgularından formül kalıbı çıkarılsın mı
    lifecycle: LifecycleConfig = field(default_factory=lambda: DEFAULT_CONFIG)


@dataclass(slots=True)
class ExpressionAnswer:
    text: str
    value: Any
    steps: list[Answer]

    @property
    def computed_steps(self) -> int:
        return sum(1 for s in self.steps if s.computed)


class Pipeline:
    def __init__(self, store: BranchStore, verifier: Verifier, router: TableRouter,
                 merger: LinearMerger | None = None, learner: EvidenceLearner | None = None,
                 cfg: PipelineConfig | None = None) -> None:
        self.store = store
        self.verifier = verifier
        self.router = router
        self.cfg = cfg or PipelineConfig()
        self.merger = merger or LinearMerger()
        self.learner = learner or EvidenceLearner(self.cfg.lifecycle)
        self._rng = random.Random(self.cfg.seed)
        self.answers = 0
        self.by_method: dict[Method, int] = dict.fromkeys(Method, 0)

    # ------------------------------------------------------------------ yardımcı
    def _usable(self, state: State) -> bool:
        return state in USABLE_STATES

    def _saved(self, op: str) -> float:
        est = getattr(self.verifier, "estimated_cost", None)
        return float(est(op)) if callable(est) else 0.0

    def _finish(self, ans: Answer, t0: int, used: tuple[str, ...] = ()) -> Answer:
        elapsed = time.perf_counter_ns() - t0
        if not ans.computed:
            ans.cost_ns = elapsed
            if used and self.cfg.learn:
                self.learner.credit(self.store, used, elapsed, self._saved(ans.question.op))
        else:
            declared = getattr(self.verifier, "declared", {})
            ans.cost_ns = elapsed + float(declared.get(ans.question.op, 0.0))
        self.answers += 1
        self.by_method[ans.method] += 1
        if self.cfg.learn and self.cfg.cool_every and self.answers % self.cfg.cool_every == 0:
            for bid in self.store.cool_low_utility(self.cfg.lifecycle):
                ans.trace.append(TraceStep("net fayda", "dal soğuk katmana indi (net fayda negatif)",
                                           (bid,)))
        return ans

    @staticmethod
    def context(q: Question) -> dict[str, object]:
        """Sınırların değerlendirildiği bağlam. Girdi sayısı işleme bağlıdır (``dal.dunya.baglam``):
        ``a, b, …`` ve ``a_tam, b_tam, …``; hat hiçbir alana özgü değildir."""
        from dal.dunya import baglam

        return {**baglam(q.args), "op": q.op, **q.context}

    def _commutative(self, region: str, op: str) -> bool:
        return any(r.knowledge.get("op") == op and r.knowledge.get("rule") == "degisme"
                   and self._usable(r.state) for r in self.store.of_kind(region, BranchKind.KURAL))

    def _from_branches(self, q: Question, ctx: dict[str, object]
                       ) -> tuple[Any, tuple[str, ...], Method, tuple[str, str]] | None:
        """3. ve 4a. adımlar: yalnızca hazır dallardan (hafıza, kalıp, değişme) cevap.
        Hesap, birleştirme ya da yöntem kullanmaz; yöntemlerin küçük olgu aramaları da bunu kullanır."""
        f = self.store.fact(q.region, q.op, q.args)
        if f is not None and self.store.tier_of(f.id) is Tier.SICAK and self._usable(f.state):
            return f.knowledge["result"], (f.id,), Method.HAFIZA, ("hafıza", "olgu bulundu")
        for k in self.store.of_kind(q.region, BranchKind.KALIP):
            if k.knowledge.get("op") == q.op and self._usable(k.state) and k.is_open(ctx).open:
                kn = k.knowledge
                if "formula" in kn:
                    if not self._formula_trusted(k):
                        continue
                    value = _formula_value(kn["formula"], ctx)
                    if value is None:
                        continue
                else:
                    value = ctx[kn["returns"]] if "returns" in kn else kn["const"]
                return value, (k.id,), Method.KALIP, ("kalıp", str(kn.get("name", "")))
        if len(q.args) != 2:  # değişme yalnızca iki girdili işlemlerde anlamlı
            return None
        a, b = q.args
        for rule in self.store.of_kind(q.region, BranchKind.KURAL):
            kn = rule.knowledge
            if kn.get("op") == q.op and kn.get("rule") == "degisme" and self._usable(rule.state):
                rev = self.store.fact(q.region, q.op, (b, a))
                if rev is not None and self.store.tier_of(rev.id) is Tier.SICAK and self._usable(rev.state):
                    return (rev.knowledge["result"], (rule.id, rev.id), Method.KALIP,
                            ("kural", f"değişme: {b}{q.op}{a} biliniyor"))
        return None

    def small_value(self, region: str, op: str, x: Any, y: Any) -> Any:
        """Yalnızca hazır dallardan (hafıza, kalıp, değişme) okunan değer; yoksa None. Hesap yapmaz."""
        sub = Question(region, op, (x, y))
        hit = self._from_branches(sub, self.context(sub))
        return None if hit is None else hit[0]

    def _small_lookup(self, region: str) -> digits.Lookup:
        def lookup(op: str, x: int, y: int) -> tuple[Any, tuple[str, ...]] | None:
            sub = Question(region, op, (x, y))
            hit = self._from_branches(sub, self.context(sub))
            if hit is None:
                return None
            return hit[0], hit[1]
        return lookup

    def _run(self, q: Question, trace: list[TraceStep]) -> Answer:
        ans = self.verifier.run(q)
        ans.trace = trace + ans.trace
        if self.cfg.learn:
            fact = self.learner.remember(self.store, q, ans.value)
            ans.trace.append(TraceStep("hafızaya yazıldı", "yeni olgu dalı", (fact.id,)))
            if self.cfg.abstract and self.learner.due_for_abstraction(self.store, q.region, q.op):
                found = self.learner.abstract(self.store, q.region, q.op)
                if found:
                    names = "; ".join(b.knowledge["formula"] + (f" ({b.boundaries[0].expr})"
                                                                 if b.boundaries else "") for b in found)
                    ans.trace.append(TraceStep("soyutlama", f"olgulardan kalıp çıkarıldı: {names}",
                                               tuple(b.id for b in found)))
        return ans

    # ------------------------------------------------------------------ çözüm
    def solve(self, question: Question) -> Answer:
        t0 = time.perf_counter_ns()
        trace: list[TraceStep] = []

        # 1. Yönlendirme
        regions = self.router.select(question)
        if not regions:
            trace.append(TraceStep("yönlendirme", f"'{question.op}' için bölge yok"))
            return self._finish(Answer(question, None, Method.BILMIYORUM, trace=trace), t0)
        q = Question(regions[0], question.op, tuple(question.args), question.context,
                     question.want_exact)
        trace.append(TraceStep("yönlendirme", f"bölge: {q.region}"))
        ctx = self.context(q)

        # 2. Zorunlu sınırlar
        for g in self.store.of_kind(q.region, BranchKind.SINIR):
            if g.knowledge.get("op") == q.op and self._usable(g.state):
                r = g.is_open(ctx)
                if not r.open:
                    trace.append(TraceStep("sınır", f"{g.knowledge['message']} ({r.reason})", (g.id,)))
                    return self._finish(Answer(q, None, Method.SINIR, trace=trace), t0, (g.id,))

        # 3. Hafıza  4a. Kalıp ve değişme kuralı
        hit = self._from_branches(q, ctx)
        if hit is not None:
            value, ids, method, detail = hit
            trace.append(TraceStep(detail[0], detail[1], ids))
            return self._finish(Answer(q, value, method, trace=trace), t0, ids)
        commutative = self._commutative(q.region, q.op)

        # 4b. Yöntem dalları (verilen basamak yöntemi ya da keşfedilmiş plan):
        #     soruyu bilinen küçük olgulara indirir
        for rule in self._method_rules(q.region, q.op) if len(q.args) == 2 else ():
            if not rule.is_open(ctx).open:
                continue
            if rule.state is State.YASAK and not self._explore(rule.state):
                continue
            res = self.method_value(rule, q.args[0], q.args[1])
            if isinstance(res, str):
                trace.append(TraceStep("yöntem", res, (rule.id,)))
                continue
            value, work = res
            label = rule.knowledge.get("rule")
            steps = [TraceStep("yöntem adımı", s) for s in work.steps[:12]]
            used = tuple(dict.fromkeys(work.used))
            if self._trusted(rule.id):
                if self.cfg.allow_compute and self._rng.random() < self.cfg.audit_rate:
                    return self._trial(q, value, rule.id, trace + steps, "denetim", used)
                if self.cfg.learn and self.cfg.track_dependencies:
                    self.store.link(rule.id, used)
                trace += steps
                trace.append(TraceStep(
                    "yöntem", f"{label}: {work.lookups} küçük olgu kullanıldı, sonuç {value}",
                    (rule.id,)))
                return self._finish(Answer(q, value, Method.YONTEM, trace=trace), t0, (rule.id,))
            if self.cfg.learn and self.cfg.allow_compute:
                kind = ("keşif" if rule.state is State.YASAK else
                        "yeniden kanıtlama" if self.store.is_suspect(rule.id) else "deneme")
                return self._trial(q, value, rule.id, trace + steps, kind, used)
            trace.append(TraceStep("yöntem", "yöntem henüz kanıtlanmadı ya da şüpheli", (rule.id,)))

        # 4c. Soyutlanmış (henüz kanıtlanmamış) formül kalıpları: dene ve kanıt topla
        if self.cfg.learn and self.cfg.allow_compute:
            for k in self.store.of_kind(q.region, BranchKind.KALIP):
                kn = k.knowledge
                if kn.get("op") != q.op or "formula" not in kn or self._formula_trusted(k):
                    continue
                if k.state is State.ARSIV or (k.state is State.YASAK and not self._explore(k.state)):
                    continue
                if not k.is_open(ctx).open:
                    continue
                value = _formula_value(kn["formula"], ctx)
                if value is not None:
                    return self._trial(q, value, k.id, trace, "kalıp denemesi")

        # 5. Birleştirme
        for prop in self.merger.proposals(self.store, q, commutative=commutative, ctx=ctx):
            rule = self.store.get(prop.rule_id)
            ev = rule.evidence
            name = f"ekseni {rule.knowledge['axis']}"
            if rule.state in (State.YASAK, State.ARSIV):
                if self._explore(rule.state):
                    return self._trial(q, prop.value, rule.id, trace, "keşif", prop.sources)
                trace.append(TraceStep("birleştirme", f"{name}: kural yasak, atlandı", (rule.id,)))
                continue
            if self._trusted(rule.id):
                exact_rule = ev.exactness >= EXACT_SHARE
                if exact_rule or self.cfg.allow_approx or not q.want_exact:
                    if self.cfg.allow_compute and self._rng.random() < self.cfg.audit_rate:
                        return self._trial(q, prop.value, rule.id, trace, "denetim", prop.sources)
                    if self.cfg.learn and self.cfg.track_dependencies:
                        self.store.link(rule.id, prop.sources)
                    trace.append(TraceStep(
                        "birleştirme",
                        f"{name}: {'kesin' if exact_rule else 'yaklaşık'} kural, tahmin {prop.value!r}",
                        (rule.id, *prop.sources)))
                    return self._finish(Answer(q, prop.value, Method.BIRLESIM, exact=exact_rule,
                                               trace=trace), t0, (rule.id,))
                trace.append(TraceStep("birleştirme", f"{name}: kural yalnızca yaklaşık, kesin istendi",
                                       (rule.id,)))
                continue
            # aday ya da şüpheli kural: hesaplama açıksa dene ve kanıt topla
            if self.cfg.learn and self.cfg.allow_compute:
                return self._trial(q, prop.value, rule.id, trace, "deneme", prop.sources)
            trace.append(TraceStep("birleştirme", f"{name}: kural henüz kanıtlanmadı", (rule.id,)))

        # 6. Okuyarak doğrulama  7. Çalıştırma
        if not self.cfg.allow_compute:
            trace.append(TraceStep("bilmiyorum", "dallar cevap veremedi, hesaplama kapalı"))
            return self._finish(Answer(q, None, Method.BILMIYORUM, exact=False, trace=trace), t0)
        read = self.verifier.read(q)
        if read is not None:
            read.trace = trace + read.trace
            return self._finish(read, t0)
        return self._finish(self._run(q, trace), t0)

    def _trial(self, q: Question, predicted: Any, rule_id: str, trace: list[TraceStep],
               kind: str, used: tuple[str, ...] = ()) -> Answer:
        """Kuralın önerisini gerçek hesapla karşılaştırır ve kanıt yazar.

        Bağımlılık takibi açıkken yanlış bir sonuçta önce *sorumlu* aranır: kuralın
        kullandığı küçük olgular yeniden doğrulanır. Bozuk olgu bulunursa onarılır, ona
        dayanan dallar şüpheli işaretlenir ve kural cezalandırılmaz (hata onda değildi).
        """
        t0 = time.perf_counter_ns()
        ans = self._run(q, trace)
        outcome = strict(self.verifier.compare(predicted, ans.value, q).outcome, self.store.get(rule_id))
        track = self.cfg.track_dependencies
        if track and used:
            self.store.link(rule_id, used)
        before = self.store.get(rule_id).state
        if outcome is Outcome.YANLIS and track and used:
            culprits = self.diagnose(used)
            if culprits:
                marked: list[str] = []
                for bad in culprits:
                    marked += self.store.invalidate(bad)
                ans.trace.append(TraceStep(
                    kind, f"tahmin {predicted!r}, gerçek {ans.value!r} → yanlış; sorumlu "
                          f"{len(culprits)} bozuk olgu bulundu ve onarıldı; {len(marked)} bağımlı dal "
                          "şüpheli işaretlendi", (rule_id, *culprits)))
                return self._finish(ans, t0)
        after = self.learner.judge(self.store, rule_id, outcome)
        child = self.learner.observe_trial(self.store, rule_id, self.context(q), outcome)
        note = ""
        if outcome is Outcome.KESIN and self.store.is_suspect(rule_id):
            left = self.store.prove(rule_id)
            note = "; şüphe kalktı" if left == 0 else f"; temize çıkmak için {left} doğrulama kaldı"
        ans.trace.append(TraceStep(
            kind, f"tahmin {predicted!r}, gerçek {ans.value!r} → {outcome.value}; "
                  f"kural {before.value} → {after.value}{note}", (rule_id,)))
        if child is not None:
            ans.trace.append(TraceStep(
                "koşul keşfi", f"ayıran koşul bulundu: {child.boundaries[-1].expr}; kural bölündü "
                               f"(yeni dal: {child.state.value})", (rule_id, child.id)))
        return self._finish(ans, t0)

    # ------------------------------------------------------------ bağımlılık
    def diagnose(self, used: tuple[str, ...]) -> list[str]:
        """Kullanılan olguları yeniden doğrular; bozuk olanları yasaklar, doğrusunu yazar."""
        culprits: list[str] = []
        for bid in dict.fromkeys(used):
            if bid not in self.store:
                continue
            b = self.store.get(bid)
            if b.kind is not BranchKind.OLGU:
                continue
            sub = Question(b.region, b.knowledge["op"], tuple(b.knowledge["args"]))
            actual = self.verifier.run(sub).value
            if self.verifier.compare(b.knowledge["result"], actual, sub).outcome is Outcome.KESIN:
                continue
            culprits.append(bid)
            self.store.record(bid, Outcome.YANLIS, self.cfg.lifecycle)
            fixed = self.learner.fact_branch(sub, actual)
            if fixed.id == bid:
                # Kimlik doğum içeriğinden gelir: dal doğruyken doğmuş, sonradan bozulmuş.
                # İçeriği doğum haline geri yaz; yanlış kanıtı geçmişte kalır.
                b.knowledge = fixed.knowledge
                b.state = State.ETKIN
                self.store.put(b, self.store.tier_of(bid))
            else:
                self.store.set_state(bid, State.YASAK)
                self.store.ensure(fixed)
        return culprits

    # --------------------------------------------------------------- yöntemler
    def _trusted(self, bid: str) -> bool:
        """Kullanılabilir durumda ve (takip açıksa) şüpheli değil."""
        b = self.store.get(bid)
        if not self._usable(b.state):
            return False
        if b.extra.get(LEARNED_KEY) and (b.evidence.exact < ABSTRACT_MIN_TRIALS or b.evidence.wrong):
            # Deneme süresi: az örnekten öğrenilen dal yeni sorularda kanıtlanmalı. Tek bir yanlış
            # (sorumlusu bozuk bir olgu değilse) koşulun eksik olduğunu gösterir: dal denenmeye
            # devam eder, gözlem biriktirir ve gerekirse yeniden bölünür.
            return False
        return not (self.cfg.track_dependencies and self.store.is_suspect(bid))

    def _formula_trusted(self, k: Branch) -> bool:
        return self._trusted(k.id) and k.evidence.exact >= ABSTRACT_MIN_TRIALS  # eski kayıtlar için

    def _explore(self, state: State) -> bool:
        """Yasaklı bir kuralı öğrenirken nadiren yeniden dene: koşul keşfi karşı örnek ister."""
        return (state is State.YASAK and self.cfg.learn and self.cfg.allow_compute
                and self._rng.random() < self.cfg.explore_rate)

    def _method_rules(self, region: str, op: str) -> list[Branch]:
        rules = [r for r in self.store.of_kind(region, BranchKind.KURAL)
                 if r.knowledge.get("op") == op and r.knowledge.get("rule") in METHOD_RULES
                 and r.state is not State.ARSIV]
        # Önce güvenilenler, sonra en çok kanıtı olanlar; verilen yöntem keşfedilenden önce.
        return sorted(rules, key=lambda r: (not self._trusted(r.id), -r.evidence.exact,
                                            r.knowledge["rule"] != "basamak", r.id))

    def _add_method_ok(self, region: str) -> bool:
        """Güvenilir bir toplama yöntemi var mı: verilen basamak yöntemi ya da keşfedilmiş plan."""
        return any(r.knowledge.get("op") == "+" and r.knowledge.get("rule") in METHOD_RULES
                   and self._trusted(r.id) for r in self.store.of_kind(region, BranchKind.KURAL))

    def method_value(self, rule: Branch, a: Any, b: Any) -> tuple[Any, digits.Work] | str:
        """Yöntemi uygular. Uygulanamazsa nedeni (metin) döner.

        Yöntemler sayının basamak gösterimine bakar; işaret ve ondalık kısım gösterimde
        yoktur. Sınırı olmayan bir yöntem negatif ya da ondalık sayıya uygulanırsa bu yüzden
        yanlış sonuç üretir: koşul keşfi sınırı tam da bu yanlışlardan bulur.
        """
        kn = rule.knowledge
        base = int(kn.get("base", 10))
        lookup = self._small_lookup(rule.region)
        if kn["rule"] == PROGRAM_RULE:
            return self._program_value(rule, a, b, lookup, base)
        a, b = abs(int(a)), abs(int(b))
        if kn["rule"] == "basamak":
            res = digits.solve(kn["op"], a, b, lookup, base)
            return res if res is not None else "gereken küçük bir olgu dallarda yok"
        plan = plans.Plan.from_knowledge(kn)
        if plan.combine == "topla" and not self._add_method_ok(rule.region):
            return "birleştirmek için güvenilir bir toplama yöntemi yok"
        work = digits.Work(lookup, base)
        try:
            value = plans.run_plan(plan, kn["op"], a, b, work)
        except digits.Missing:
            return "gereken küçük bir olgu dallarda yok"
        except plans.NotApplicable as e:
            return f"plan uygulanamaz: {e}"
        work.steps.append(f"plan {plan.name}: {work.lookups} küçük olgu")
        return value, work

    def _program_value(self, rule: Branch, a: Any, b: Any, lookup: digits.Lookup,
                       base: int) -> tuple[Any, digits.Work] | str:
        """İcat edilmiş programı çalıştırır. Kullandığı her olgu ve kütüphane parçası kaydedilir."""
        work = digits.Work(lookup, base)
        lib = invent_engine.library(self.store, rule.knowledge.get("kutuphane", rule.region))
        missing = [f for f in invent_dsl.lib_refs(rule.knowledge["program"]) if f not in lib]
        if missing:
            return "programın kullandığı bir parça artık güvenilir değil"
        used_parts: set[str] = set()

        def fact(op: str, x: int, y: int) -> int:
            return int(work.fact(op, x, y))

        ctx = invent_dsl.Ctx(fact, base, lib)
        try:
            value = invent_dsl.run_program(rule.knowledge["program"], a, b, ctx)
        except digits.Missing:
            return "gereken küçük bir olgu dallarda yok"
        except invent_dsl.Invalid as e:
            return f"program uygulanamaz: {e}"
        used_parts |= invent_dsl.lib_refs(rule.knowledge["program"])
        for f in list(used_parts):
            used_parts |= invent_dsl.lib_refs(lib[f].body)
        work.used.extend(sorted(used_parts))
        work.steps.append(f"program: {work.lookups} küçük olgu, {len(used_parts)} parça")
        return value, work

    # ------------------------------------------------------------- çok adımlı
    def solve_expression(self, text: str, region: str = "") -> ExpressionAnswer:
        steps: list[Answer] = []

        def walk(node: Lit | OpNode) -> Any:
            if isinstance(node, Lit):
                return node.value
            left, right = walk(node.left), walk(node.right)
            if left is None or right is None:
                return None
            ans = self.solve(Question(region, node.op, (left, right)))
            steps.append(ans)
            return ans.value

        return ExpressionAnswer(text, walk(parse_expression(text)), steps)
