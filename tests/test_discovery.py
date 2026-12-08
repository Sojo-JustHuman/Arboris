import random

from dal import BranchStore, State
from dal.interfaces import Method, Question
from dal.math import REGION, MathVerifier, seed_arithmetic
from dal.math.digits import Work
from dal.math.plans import ALL_PLANS, NotApplicable, Plan, run_plan
from dal.math.seeds import digit_method_branches
from dal.math.verifier import OPS
from dal.pipeline import Pipeline, PipelineConfig, TableRouter, discover


def table(op: str, x: int, y: int):  # type: ignore[no-untyped-def]
    if not (0 <= x <= 9 and 0 <= y <= 9):
        return None
    return {"+": x + y, "*": x * y, "/": (x / y if y else None)}[op], ()


def test_plan_space_and_executor() -> None:
    assert len(ALL_PLANS) == 24 and len({p.name for p in ALL_PLANS}) == 24
    long_mul = Plan("capraz", "kaydir", "topla")
    assert run_plan(long_mul, "*", 4837, 9921, Work(table)) == 4837 * 9921
    # Hizalı plan toplama için doğrudur (sütun toplamı), çarpma için yanlıştır.
    assert run_plan(Plan("hizali", "kaydir", "topla"), "+", 4837, 9921, Work(table)) == 4837 + 9921
    assert run_plan(Plan("hizali", "kaydir", "topla"), "*", 4837, 9921, Work(table)) != 4837 * 9921
    assert run_plan(Plan("sol", "kaydir", "topla"), "*", 4837, 7, Work(table)) == 4837 * 7
    try:
        run_plan(Plan("sol", "kaydir", "topla"), "*", 48, 37, Work(table))
    except NotApplicable:
        pass
    else:
        raise AssertionError("sol bölme b çok basamaklıyken uygulanmamalı")
    try:
        run_plan(long_mul, "/", 7, 2, Work(table))  # 7/2 = 3.5 tam sayı değil
    except NotApplicable:
        pass
    else:
        raise AssertionError


def base(with_add_method: bool = True) -> Pipeline:
    s = BranchStore()
    seed_arithmetic(s)
    if with_add_method:
        s.ensure(next(b for b in digit_method_branches() if b.knowledge["op"] == "+"))
    p = Pipeline(s, MathVerifier(), TableRouter(dict.fromkeys(OPS, REGION)),
                 cfg=PipelineConfig(cool_every=0))
    for op in "+*/":
        for a in range(10):
            for b in range(10):
                p.solve(Question("", op, (a, b)))
    rng = random.Random(1)
    for _ in range(6):
        p.solve(Question("", "+", (rng.randint(10, 9999), rng.randint(10, 9999))))
    return p


def probes(seed: int, n: int = 40) -> list[tuple[int, int]]:
    rng = random.Random(seed)
    out = []
    for i in range(n):
        a, b = rng.randint(10, 999), rng.randint(10, 999)
        if i % 4 == 0:
            b = rng.randint(2, 9)  # bazı sorularda tek basamaklı işlenen
        out.append((a, b))
    return out


def test_discovers_long_multiplication_and_bans_wrong_plans() -> None:
    p = base()
    rep = discover(p, "*", probes(0))
    found = {c.plan.name for c in rep.found}
    assert "capraz/kaydir/topla" in found
    assert found <= {"capraz/kaydir/topla", "sol/kaydir/topla", "capraz/kaydir/sutun", "sol/kaydir/sutun"}
    banned = {c.plan.name for c in rep.banned}
    assert {"hizali/kaydir/topla", "capraz/kaydirma/topla", "hizali/kaydirma/topla"} <= banned
    assert rep.verifier_calls == 40  # deneme başına tek gerçek hesap
    off = Pipeline(p.store, MathVerifier(), p.router, cfg=PipelineConfig(allow_compute=False, learn=False))
    a, b = 123456789012, 987654321098
    r = off.solve(Question("", "*", (a, b)))
    assert r.method is Method.YONTEM and r.value == a * b
    assert off.verifier.runs == 0  # type: ignore[attr-defined]


def test_division_negative_control_finds_nothing() -> None:
    p = base()
    rep = discover(p, "/", probes(2))
    assert rep.found == ()
    off = Pipeline(p.store, MathVerifier(), p.router, cfg=PipelineConfig(allow_compute=False, learn=False))
    assert off.solve(Question("", "/", (1234, 56))).method is Method.BILMIYORUM


def test_plans_need_a_trusted_addition_method() -> None:
    p = base(with_add_method=False)
    rep = discover(p, "*", probes(0, 10))
    adding = [c for c in rep.candidates if c.plan.combine == "topla"]
    assert all(c.state is State.ADAY and c.exact == c.wrong == 0 for c in adding)
    assert all(c.not_applicable == 10 for c in adding)


def test_column_plan_runs_on_digit_tables_alone() -> None:
    """Sütun birleştirmesi yalnızca tek basamaklı toplama tablosunu kullanır."""
    seen: set[tuple[str, int, int]] = set()

    def spy(op: str, x: int, y: int):  # type: ignore[no-untyped-def]
        seen.add((op, x, y))
        return table(op, x, y)

    a, b = 98765, 43219
    assert run_plan(Plan("hizali", "kaydir", "sutun"), "+", a, b, Work(spy)) == a + b
    assert run_plan(Plan("capraz", "kaydir", "sutun"), "*", a, b, Work(spy)) == a * b
    assert all(x <= 9 and y <= 9 for _, x, y in seen)


def test_addition_and_multiplication_invented_without_any_given_method() -> None:
    """Hiçbir yöntem verilmez: yalnızca 0–9 tabloları. Toplama da çarpma da plan uzayından bulunur."""
    p = base(with_add_method=False)
    found = {op: {c.plan.name for c in discover(p, op, probes(5)).found} for op in "+*"}
    assert "hizali/kaydir/sutun" in found["+"]
    assert "capraz/kaydir/sutun" in found["*"]
    off = Pipeline(p.store, MathVerifier(), p.router, cfg=PipelineConfig(allow_compute=False, learn=False))
    a, b = 987654321987, 123456789999
    assert off.solve(Question("", "+", (a, b))).value == a + b
    assert off.solve(Question("", "*", (a, b))).value == a * b


def test_subtraction_only_borrow_free() -> None:
    """Dürüst sınır: ödünç alma (borç) plan uzayında yok. Hizalı plan yalnızca her basamağı
    büyük olan çıkarmalarda uygulanabilir; 9000 − 1 gibi sorularda sistem 'bilmiyorum' der."""
    p = base(with_add_method=False)
    for a in range(10):
        for b in range(10):
            p.solve(Question("", "-", (a, b)))
    discover(p, "-", probes(6))
    off = Pipeline(p.store, MathVerifier(), p.router, cfg=PipelineConfig(allow_compute=False, learn=False))
    assert off.solve(Question("", "-", (9876, 1234))).value == 8642
    assert off.solve(Question("", "-", (9000, 1))).method is Method.BILMIYORUM


def test_tiny_relative_error_in_exact_method_is_caught() -> None:
    """7×8=57 büyük bir çarpımda %0,03'lük fark yaratır; kesin yöntemde bu 'yaklaşık' değil, hatadır."""
    p = base()
    discover(p, "*", probes(0))
    bad = p.store.fact(REGION, "*", (7, 8)) or p.store.fact(REGION, "*", (8, 7))
    assert bad is not None
    bad.knowledge["result"] = 57
    audit = Pipeline(p.store, MathVerifier(), p.router, cfg=PipelineConfig(audit_rate=1.0, cool_every=0))
    a, b = 4878, 7481  # 8×7 içerir
    r = audit.solve(Question("", "*", (a, b)))
    assert r.value == a * b
    assert any("sorumlu" in t.detail for t in r.trace)
    assert p.store.get(bad.id).knowledge["result"] == 56
