"""Soyutlama: olgulardan formül kalıbı çıkarmak ve aralık dışına genellemek."""

from __future__ import annotations

import random
from dataclasses import replace

from dal import BranchKind, BranchStore
from dal.core.expr import compile_expr
from dal.core.lifecycle import State
from dal.interfaces import Method, Question
from dal.learn.synthesis import synthesize, synthesize_pieces
from dal.math import REGION, MathVerifier, seed_arithmetic
from dal.pipeline import Pipeline, PipelineConfig, TableRouter

BLACK_BOX = {
    "#": lambda a, b: a * b + a,
    "~": lambda a, b: (a - b) * (a - b),
    "&": lambda a, b: 2 * a * b - b + 3,
}


def points(f, n: int = 24, seed: int = 0):  # type: ignore[no-untyped-def]
    grid = [({"a": a, "b": b}, float(f(a, b))) for a in range(10) for b in range(10)]
    return random.Random(seed).sample(grid, n)


def test_formulas_found_and_extrapolate() -> None:
    for f in BLACK_BOX.values():
        expr = synthesize(points(f))
        assert expr is not None
        e = compile_expr(expr)
        for a, b in [(123456, -789), (-5.5, 1e6), (0, 0)]:
            assert e.evaluate_number({"a": a, "b": b}) == f(a, b)


def test_piecewise_formula_with_condition() -> None:
    pieces = synthesize_pieces(points(lambda a, b: abs(a - b), n=30))
    assert len(pieces) == 2
    for a, b in [(1000, -3), (-3, 1000), (7, 7)]:
        p = next(p for p in pieces if compile_expr(p.condition).evaluate_bool({"a": a, "b": b}))
        assert compile_expr(p.formula).evaluate_number({"a": a, "b": b}) == abs(a - b)


def test_no_formula_for_unexplainable_op() -> None:
    def scramble(a: float, b: float) -> float:
        return float((int(a) * 7 + int(b) * 13 + int(a) * int(b)) % 10)
    assert synthesize(points(scramble)) is None
    assert synthesize_pieces(points(scramble)) == []


def make(**ops):  # type: ignore[no-untyped-def]
    ver = MathVerifier(extra_ops=ops)
    store = BranchStore()
    seed_arithmetic(store)
    return Pipeline(store, ver, TableRouter(dict.fromkeys(ver.ops, REGION)),
                    cfg=PipelineConfig(cool_every=0))


def formula_branches(p: Pipeline, op: str) -> list:  # type: ignore[type-arg]
    return [k for k in p.store.of_kind(REGION, BranchKind.KALIP)
            if k.knowledge.get("op") == op and "formula" in k.knowledge]


def test_pipeline_learns_black_box_and_answers_outside_range() -> None:
    p = make(**{"#": BLACK_BOX["#"]})
    for a in range(10):
        for b in range(10):
            p.solve(Question("", "#", (a, b)))
    [k] = formula_branches(p, "#")
    assert k.knowledge["formula"] == "a + a * b"
    assert k.state in (State.ETKIN, State.KARARLI)
    p.cfg = replace(p.cfg, allow_compute=False)
    ans = p.solve(Question("", "#", (123456, -78901)))
    assert ans.method is Method.KALIP and ans.value == BLACK_BOX["#"](123456, -78901)


def test_pipeline_writes_nothing_for_scrambled_op_and_primitives() -> None:
    p = make(**{"%": lambda a, b: float((int(a) * 7 + int(b) * 13 + int(a) * int(b)) % 10)})
    for op in ("%", "*"):
        for a in range(10):
            for b in range(10):
                p.solve(Question("", op, (a, b)))
    assert formula_branches(p, "%") == []
    assert formula_branches(p, "*") == []  # ilkel işlem: a * b kalıbı çarpmayı açıklamaz


def test_one_row_of_facts_is_not_generalized() -> None:
    """0#0 … 0#15: hep a = 0. ``a`` formülü bu olgulara uyar ama genelleme yapılmamalı."""
    p = make(**{"#": BLACK_BOX["#"]})
    for b in range(16):
        p.solve(Question("", "#", (0, b)))
    assert formula_branches(p, "#") == []
