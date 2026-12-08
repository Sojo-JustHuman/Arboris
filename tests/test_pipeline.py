from dal import BranchStore, State, Tier
from dal.interfaces import Method, Question
from dal.math import REGION, MathVerifier, parse_expression, seed_arithmetic
from dal.math.expression import ExpressionError, Lit, OpNode
from dal.math.verifier import OPS, judge
from dal.pipeline import Pipeline, PipelineConfig, TableRouter, merge_rule


def make(cfg: PipelineConfig | None = None, cost: float = 0.0,
         store: BranchStore | None = None) -> Pipeline:
    s = store or BranchStore()
    seed_arithmetic(s)
    return Pipeline(s, MathVerifier(cost), TableRouter(dict.fromkeys(OPS, REGION)), cfg=cfg)


def ask(p: Pipeline, op: str, a: float, b: float, **kw: object):  # type: ignore[no-untyped-def]
    return p.solve(Question("", op, (a, b), **kw))  # type: ignore[arg-type]


def rule_state(p: Pipeline, op: str, axis: int) -> State:
    return p.store.get(merge_rule(REGION, op, axis).id).state


def test_guard_identity_commute_memory() -> None:
    p = make()
    assert ask(p, "/", 3, 0).method is Method.SINIR
    assert ask(p, "^", 0, -1).method is Method.SINIR
    r = ask(p, "*", 7, 0)
    assert r.method is Method.KALIP and r.value == 0 and not r.computed
    assert ask(p, "+", 5, 2).method is Method.CALISTIRMA
    assert ask(p, "+", 5, 2).method is Method.HAFIZA
    r = ask(p, "+", 2, 5)
    assert r.method is Method.KALIP and r.value == 7
    assert ask(p, "-", 2, 5).method is Method.CALISTIRMA  # çıkarmada değişme yok


def test_linear_rule_is_learned_then_used_without_compute() -> None:
    p = make()
    for x in range(1, 6):
        ask(p, "+", 5, x)
    for x in (1.5, 2.5, 3.5):
        assert ask(p, "+", 5, x).computed  # aday kural: dene ve doğrula
    assert rule_state(p, "+", 1) is State.ETKIN
    runs = p.verifier.runs  # type: ignore[attr-defined]
    r = ask(p, "+", 5, 2.25)
    assert r.method is Method.BIRLESIM and r.value == 7.25 and r.exact
    assert p.verifier.runs == runs  # type: ignore[attr-defined]


def test_rules_are_per_axis_division() -> None:
    """Bölme payda sabitken doğrusal, pay sabitken değil: aynı işlem için iki ayrı kural."""
    p = make()
    for b in (2, 4, 8):
        ask(p, "/", 1, b)
    ask(p, "/", 1, 3)
    assert rule_state(p, "/", 1) is State.ADAY  # ilk hata: nötr
    ask(p, "/", 1, 6)
    assert rule_state(p, "/", 1) is State.YASAK
    for a in range(1, 6):
        ask(p, "/", a, 4)
    for a in (1.5, 2.5, 3.5):
        ask(p, "/", a, 4)
    assert rule_state(p, "/", 0) is State.ETKIN
    r = ask(p, "/", 4.5, 4)
    assert r.method is Method.BIRLESIM and abs(r.value - 1.125) < 1e-12


def test_approximate_rule_needs_permission() -> None:
    # Soyutlama kapalı: açıkken sistem a^2 = a * a kalıbını bulur ve birleştirmeye gerek kalmaz
    p = make(PipelineConfig(abstract=False))
    for a in range(4, 10):
        ask(p, "^", a, 2)
    for a in (4.5, 5.5, 6.5):
        ask(p, "^", a, 2)
    rule = p.store.get(merge_rule(REGION, "^", 0).id)
    assert rule.state is State.ETKIN and rule.evidence.exactness == 0
    assert ask(p, "^", 7.5, 2).method is Method.CALISTIRMA  # kesin istendi
    r = ask(p, "^", 8.5, 2, want_exact=False)
    assert r.method is Method.BIRLESIM and not r.exact and abs(r.value - 72.5) < 1e-9


def test_no_compute_means_abstain_not_guess() -> None:
    p = make()
    for x in range(1, 6):
        ask(p, "+", 5, x)
    q = make(PipelineConfig(allow_compute=False, learn=False), store=p.store)
    assert ask(q, "+", 5, 3).method is Method.HAFIZA
    r = ask(q, "+", 50, 3)
    assert r.method is Method.BILMIYORUM and r.value is None
    assert ask(q, "+", 5, 2.5).method is Method.BILMIYORUM  # kural henüz kanıtlanmadı


def test_audit_rechecks_safe_rules() -> None:
    p = make()
    for x in range(1, 6):
        ask(p, "+", 5, x)
    for x in (1.5, 2.5, 3.5):
        ask(p, "+", 5, x)
    audited = make(PipelineConfig(audit_rate=1.0), store=p.store)
    r = ask(audited, "+", 5, 4.25)
    assert r.computed and any(t.step == "denetim" for t in r.trace)


def test_expression_decomposition_reuses_parts() -> None:
    p = make()
    first = p.solve_expression("10 + 5 + 5")
    assert first.value == 20 and first.computed_steps == 2
    again = p.solve_expression("10+5+5")
    assert again.value == 20 and again.computed_steps == 0
    assert p.solve_expression("2 ^ 3 ^ 2").value == 512  # sağdan birleşir
    assert p.solve_expression("(1 + 2) * -3").value == -9
    assert p.solve_expression("4 / (2 - 2)").value is None


def test_parse_errors() -> None:
    assert parse_expression("1+2") == OpNode("+", Lit(1), Lit(2))
    for bad in ("1 +", "(1", "a+1", "1 2"):
        try:
            parse_expression(bad)
        except ExpressionError:
            continue
        raise AssertionError(bad)


def test_net_utility_cools_cheap_facts_keeps_expensive() -> None:
    cfg = PipelineConfig(cool_every=50)
    cheap, costly = make(cfg, cost=0.0), make(cfg, cost=1e6)
    for p in (cheap, costly):
        ask(p, "+", 1, 1)
        for _ in range(60):
            ask(p, "+", 1, 1)
    f_cheap = cheap.store.fact(REGION, "+", (1, 1))
    f_costly = costly.store.fact(REGION, "+", (1, 1))
    assert f_cheap is not None and cheap.store.tier_of(f_cheap.id) is Tier.SOGUK
    assert f_costly is not None and costly.store.tier_of(f_costly.id) is Tier.SICAK
    # Soğuğa inen olgu artık hafızadan cevap vermez; hesaplamak daha ucuz.
    assert ask(cheap, "+", 1, 1).method is Method.CALISTIRMA


def test_judge() -> None:
    from dal import Outcome
    assert judge(None, None) is Outcome.KESIN
    assert judge(1.0, None) is Outcome.YANLIS
    assert judge(72.5, 72.25) is Outcome.YAKLASIK
    assert judge(0.375, 1 / 3) is Outcome.YANLIS
    assert judge(0.0, 0.0) is Outcome.KESIN


def test_merge_uses_mirrored_facts_for_commutative_ops() -> None:
    """(18, 1) hiç hesaplanmadıysa ((1, 18) değişmeyle cevaplandıysa) komşu yine bulunur."""
    p = make()
    for a in (1, 2, 3, 4, 5):
        ask(p, "+", 1, a)  # yalnızca (1, a) olguları var
    for b in (1.5, 2.5, 3.5):
        ask(p, "+", 1, b)
    r = ask(make(PipelineConfig(allow_compute=False, learn=False), store=p.store), "+", 4.5, 1)
    assert r.method is Method.BIRLESIM and r.value == 5.5
