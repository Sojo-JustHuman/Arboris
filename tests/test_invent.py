"""Yapı taşı icadı: hazır plan olmadan program arama, karşı örnek, kütüphane öğrenme."""

from __future__ import annotations

import random

import pytest

from dal import BranchKind, BranchStore
from dal.core.lifecycle import State
from dal.interfaces import Method, Question
from dal.invent import PROGRAM_RULE, StepSpace, extract, invent, learn_op, library, solve_scan
from dal.invent.dsl import Ctx, Invalid, Step, expr_text, lib_refs, parse_expr, run_program, scan
from dal.math import REGION, MathVerifier, seed_arithmetic
from dal.math.verifier import OPS
from dal.pipeline import Pipeline, PipelineConfig, TableRouter


def digit_table(base: int = 10) -> dict[tuple[str, int, int], int]:
    t = {}
    for x in range(-(base - 1), base):
        for y in range(-(base - 1), base):
            t[("+", x, y)] = x + y
    for x in range(base):
        for y in range(base):
            t[("-", x, y)] = x - y
            t[("*", x, y)] = x * y
    return t


TABLE = digit_table()


@pytest.fixture(scope="module")
def space() -> StepSpace:
    return StepSpace(TABLE)


def test_step_expressions_roundtrip() -> None:
    for text in ["x", "lo(T+(c, lo(x)))", "T+(hi(x), hi(T+(c, lo(x))))", "T*(x, c)"]:
        assert expr_text(parse_expr(text)) == text
    with pytest.raises(ValueError):
        parse_expr("x + c")  # dilin dışında


def test_scan_requires_table_facts_only() -> None:
    def fact(op: str, x: int, y: int) -> int:
        if (op, x, y) not in TABLE:
            raise Invalid("tabloda yok")
        return TABLE[(op, x, y)]
    naive = Step(parse_expr("lo(T+(x, c))"), parse_expr("hi(T+(x, c))"))
    with pytest.raises(Invalid):
        scan(naive, [18, 3], Ctx(fact))  # 18 + 0 tabloda yok: sütun toplamı doğrudan okunamaz


def test_carry_rule_found_from_target_digits(space: StepSpace) -> None:
    rng = random.Random(1)
    cols, targets = [], []
    for _ in range(12):
        a, b = rng.randint(0, 99999), rng.randint(0, 99999)
        da = [int(d) for d in str(a)[::-1]]
        db = [int(d) for d in str(b)[::-1]]
        n = max(len(da), len(db))
        cols.append([(da[i] if i < len(da) else 0) + (db[i] if i < len(db) else 0) for i in range(n)])
        targets.append([int(d) for d in str(a + b)[::-1]])
    step = solve_scan(space, cols, targets)
    assert step is not None
    assert scan(step, [9, 9, 9, 9], Ctx(lambda op, x, y: TABLE[(op, x, y)])) == [9, 9, 9, 9]
    assert scan(step, [18, 9, 9], Ctx(lambda op, x, y: TABLE[(op, x, y)])) == [8, 0, 0, 1]


def learn(op: str, space: StepSpace, lib=None, use_lib: bool = True):  # type: ignore[no-untyped-def]
    rng = random.Random(0)
    f = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b}[op]
    return learn_op(op, f, lambda: (rng.randint(10, 9999), rng.randint(10, 9999)), TABLE, space,
                    lib or {}, use_lib=use_lib)


def check(program, lib, op: str, n: int = 200) -> None:  # type: ignore[no-untyped-def]
    rng = random.Random(42)
    f = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b}[op]
    ctx = lambda: Ctx(lambda o, x, y: TABLE[(o, x, y)], 10, lib)  # noqa: E731
    for _ in range(n):
        a, b = sorted((rng.randint(0, 10**12), rng.randint(0, 10**12)), reverse=True)
        assert run_program(program, a, b, ctx()) == f(a, b)


def test_addition_and_subtraction_invented_with_counterexamples(space: StepSpace) -> None:
    add = learn("+", space)
    assert add.program is not None and add.program[0] == "scan"
    check(add.program, {}, "+")
    sub = learn("-", space)
    assert sub.program is not None
    check(sub.program, {}, "-")  # ödünç alma dahil: 10^12 − 1 gibi sorular
    ctx = Ctx(lambda o, x, y: TABLE[(o, x, y)])
    assert run_program(sub.program, 9000, 1, ctx) == 8999
    with pytest.raises(Invalid):
        run_program(sub.program, 3, 7, Ctx(lambda o, x, y: TABLE[(o, x, y)]))  # negatif cevap yazılamaz


def test_multiplication_needs_invented_parts(space: StepSpace) -> None:
    from dal.invent.dsl import LibFn
    alone = learn("*", space, use_lib=False)
    assert alone.program is None
    add = learn("+", space)
    lib = {}
    for i, (params, body) in enumerate(extract(add.program), 1):
        lib[f"f{i}"] = LibFn(f"f{i}", f"f{i}", params, body, "+")
    mul = learn("*", space, lib)
    assert mul.program is not None and mul.program[0] == "fold"
    check(mul.program, lib, "*", n=50)


@pytest.fixture(scope="module")
def invented() -> tuple[Pipeline, object]:
    store = BranchStore()
    seed_arithmetic(store)
    p = Pipeline(store, MathVerifier(), TableRouter(dict.fromkeys(OPS, REGION)),
                 cfg=PipelineConfig(cool_every=0))
    for a in range(-9, 10):
        for b in range(-9, 10):
            p.solve(Question("", "+", (a, b)))
    for op in "-*/":
        for a in range(10):
            for b in range(10):
                p.solve(Question("", op, (a, b)))

    def probe(op: str, r: random.Random) -> tuple[int, int]:
        if op == "/":
            b = r.randint(2, 99)
            return b * r.randint(10, 999), b
        return r.randint(10, 9999), r.randint(10, 9999)
    rep = invent(p, "+-*/", region=REGION, probe=probe)
    return p, rep


def test_wake_sleep_rounds(invented) -> None:  # type: ignore[no-untyped-def]
    p, rep = invented
    # bulunan program hemen dal olur ve parçaları aynı turda sonraki işleme açılır: çarpma,
    # toplamadan az önce çıkan parçayla ilk turda bulunur
    first = {r.op for r in rep.rounds[0] if r.program is not None}
    assert {"+", "-", "*"} <= first
    lib = library(p.store, REGION)
    mul = p.store.get(rep.programs["*"]).knowledge["program"]
    assert any(lib[f].origin == "+" for f in lib_refs(mul) if f in lib)
    assert "/" not in rep.programs  # dürüst sınır: uzun bölme bu dille kurulamıyor


def test_programs_are_branches_with_dependencies(invented) -> None:  # type: ignore[no-untyped-def]
    p, rep = invented
    lib = library(p.store, REGION)
    mul = p.store.get(rep.programs["*"])
    assert mul.knowledge["rule"] == PROGRAM_RULE and mul.state is State.ADAY
    for part in lib:
        if part in str(mul.knowledge["program"]):
            assert rep.programs["*"] in p.store.dependents(part)
    assert all(b.kind is BranchKind.SOYUTLAMA for b in (p.store.get(f) for f in lib))


def test_invented_programs_answer_offline_after_local_trials(invented) -> None:  # type: ignore[no-untyped-def]
    p, _ = invented
    rng = random.Random(3)
    for _ in range(30):
        op = rng.choice("+-*")
        a, b = sorted((rng.randint(10, 10**6), rng.randint(10, 10**6)), reverse=True)
        p.solve(Question("", op, (a, b)))
    off = Pipeline(p.store, p.verifier, p.router, cfg=PipelineConfig(allow_compute=False, learn=False))
    a, b = 98765432109, 12345678901
    for op, want in (("+", a + b), ("-", a - b), ("*", a * b)):
        ans = off.solve(Question("", op, (a, b)))
        assert ans.method is Method.YONTEM and ans.value == want
    assert off.solve(Question("", "*", (-12, 345))).method is Method.BILMIYORUM
    assert off.solve(Question("", "+", (1.5, 345))).method is Method.BILMIYORUM
