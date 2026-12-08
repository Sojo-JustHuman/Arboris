from hypothesis import given, settings
from hypothesis import strategies as st

from dal import BranchKind, BranchStore, State
from dal.interfaces import Method, Question
from dal.math import REGION, MathVerifier, seed_arithmetic, seed_digit_methods
from dal.math.digits import digits, number, solve
from dal.math.verifier import OPS
from dal.pipeline import Pipeline, PipelineConfig, TableRouter


def table_lookup(op: str, x: int, y: int) -> tuple[int, tuple[str, ...]] | None:
    """Yalnızca 0–9 tablosunu bilen sahte arama: tablo dışı her şey 'yok'."""
    if not (0 <= x <= 9 and 0 <= y <= 9):
        return None
    return (x + y if op == "+" else x * y), ()


def test_digits_roundtrip() -> None:
    assert digits(0) == [0] and digits(4837) == [7, 3, 8, 4]
    assert number(digits(10**15 + 7)) == 10**15 + 7


@settings(max_examples=300)
@given(st.integers(0, 10**12), st.integers(0, 10**12))
def test_add_uses_only_the_table(a: int, b: int) -> None:
    r = solve("+", a, b, table_lookup)
    assert r is not None and r[0] == a + b


@settings(max_examples=200)
@given(st.integers(0, 10**6), st.integers(0, 10**6))
def test_mul_uses_only_the_table(a: int, b: int) -> None:
    r = solve("*", a, b, table_lookup)
    assert r is not None and r[0] == a * b


def test_missing_small_fact_means_no_answer() -> None:
    def partial(op: str, x: int, y: int) -> tuple[int, tuple[str, ...]] | None:
        return None if (x, y) == (8, 9) else table_lookup(op, x, y)
    assert solve("+", 48, 19, partial) is None  # 8+9 gerekli ama bilinmiyor
    assert solve("+", 41, 12, partial) is not None


def learned_pipeline() -> Pipeline:
    s = BranchStore()
    seed_arithmetic(s)
    seed_digit_methods(s)
    p = Pipeline(s, MathVerifier(), TableRouter(dict.fromkeys(OPS, REGION)),
                 cfg=PipelineConfig(cool_every=0))
    for op in "+*":
        for a in range(10):
            for b in range(10):
                p.solve(Question("", op, (a, b)))
    for a, b in [(12, 34), (99, 1), (555, 445), (123, 77), (40, 61)]:
        p.solve(Question("", "+", (a, b)))
        p.solve(Question("", "*", (a, b)))
    return p


def test_method_learns_then_answers_far_outside_training() -> None:
    p = learned_pipeline()
    rules = [b for b in p.store.of_kind(REGION, __import__("dal").BranchKind.KURAL)
             if b.knowledge.get("rule") == "basamak"]
    assert all(r.state is State.ETKIN for r in rules)
    q = Pipeline(p.store, MathVerifier(), p.router, cfg=PipelineConfig(allow_compute=False, learn=False))
    big = 123456789012
    r = q.solve(Question("", "+", (big, 987654321098)))
    assert r.method is Method.YONTEM and r.value == big + 987654321098
    r = q.solve(Question("", "*", (4837, 9921)))
    assert r.method is Method.YONTEM and r.value == 4837 * 9921
    assert q.verifier.runs == 0  # type: ignore[attr-defined]


def test_method_boundary_excludes_negatives_and_decimals() -> None:
    p = learned_pipeline()
    q = Pipeline(p.store, MathVerifier(), p.router, cfg=PipelineConfig(allow_compute=False, learn=False))
    assert q.solve(Question("", "+", (-30, 35))).method is Method.BILMIYORUM
    assert q.solve(Question("", "+", (30.5, 35))).method is Method.BILMIYORUM
    assert q.solve(Question("", "+", (30.0, 35.0))).value == 65  # tam sayı değerli ondalık geçerli


def _corrupt(p: Pipeline) -> str:
    s = p.store
    bad = s.fact(REGION, "+", (8, 9)) or s.fact(REGION, "+", (9, 8))
    assert bad is not None
    bad.knowledge["result"] = 18  # tabloyu boz (doğrusu 17)
    return bad.id


def _add_rule(p: Pipeline):  # type: ignore[no-untyped-def]
    return next(r for r in p.store.of_kind(REGION, BranchKind.KURAL)
                if r.knowledge.get("rule") == "basamak" and r.knowledge["op"] == "+")


def test_dependency_tracking_repairs_the_culprit_not_the_rule() -> None:
    """Denetim yanlış sonuç yakalar → kullanılan olgular yeniden doğrulanır → bozuk olan
    bulunur, yasaklanır ve doğrusu yazılır; kural cezalandırılmaz ama şüpheli olur."""
    p = learned_pipeline()
    bad_id = _corrupt(p)
    audit = Pipeline(p.store, MathVerifier(), p.router, cfg=PipelineConfig(audit_rate=1.0, cool_every=0))
    r = audit.solve(Question("", "+", (18, 9)))
    assert r.value == 27
    repaired = p.store.get(bad_id)  # aynı kimlik: dal doğru doğmuştu, içeriği geri yazıldı
    assert repaired.knowledge["result"] == 17 and repaired.state is State.ETKIN
    assert repaired.evidence.wrong == 1  # bozulma geçmişte kayıtlı
    rule = _add_rule(p)
    assert rule.evidence.wrong == 0
    assert p.store.is_suspect(rule.id) and rule.id in p.store.dependents(bad_id)
    # Şüpheli kural, hesaplama kapalıyken kullanılmaz; açıkken yeniden kanıtlanır.
    off = Pipeline(p.store, MathVerifier(), p.router, cfg=PipelineConfig(allow_compute=False, learn=False))
    assert off.solve(Question("", "+", (123, 456))).method is Method.BILMIYORUM
    for a, b in [(11, 22), (33, 44), (55, 66)]:
        audit.solve(Question("", "+", (a, b)))
    assert not p.store.is_suspect(rule.id)
    assert off.solve(Question("", "+", (123, 456))).value == 579


def test_without_tracking_the_rule_takes_the_blame() -> None:
    p = learned_pipeline()
    _corrupt(p)
    cfg = PipelineConfig(audit_rate=1.0, cool_every=0, track_dependencies=False)
    audit = Pipeline(p.store, MathVerifier(), p.router, cfg=cfg)
    for a, b in [(18, 9), (28, 19)]:
        assert audit.solve(Question("", "+", (a, b))).value == a + b
    assert _add_rule(p).evidence.wrong == 2
    # Bozuk olgu yerinde duruyor: denetimsiz cevaplar yanlış olmaya devam eder.
    blind = Pipeline(p.store, MathVerifier(), p.router,
                     cfg=PipelineConfig(audit_rate=0.0, cool_every=0, track_dependencies=False))
    assert blind.solve(Question("", "+", (38, 29))).value != 67
