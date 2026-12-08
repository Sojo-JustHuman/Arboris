"""Koşul keşfi: karışık sonuçlu bir kuralın hangi koşulda doğru olduğunu bulmak."""

from __future__ import annotations

import random

from dal import BranchStore
from dal.core.lifecycle import State
from dal.interfaces import Question
from dal.learn.conditions import Example, find_condition, holds, validate
from dal.math import REGION, MathVerifier, seed_arithmetic
from dal.math.seeds import digit_method_branches
from dal.math.verifier import OPS
from dal.pipeline import Pipeline, PipelineConfig, TableRouter

VARS = ["a", "b", "a_tam", "b_tam"]


def ctx(a: float, b: float) -> dict[str, object]:
    return {"a": a, "b": b, "a_tam": float(a).is_integer(), "b_tam": float(b).is_integer()}


def sample(rng: random.Random) -> tuple[float, float]:
    def num() -> float:
        x = rng.random()
        if x < 0.5:
            return rng.randint(1, 500)
        if x < 0.75:
            return -rng.randint(1, 500)
        return rng.randint(1, 500) + 0.5
    return num(), num()


def truth_add(a: float, b: float) -> bool:
    return a >= 0 and b >= 0 and float(a).is_integer() and float(b).is_integer()


def truth_mul(a: float, b: float) -> bool:
    whole = float(a).is_integer() and float(b).is_integer()
    return whole and ((a >= 0 and b >= 0) or (a <= 0 and b <= 0))


def examples(truth, seed: int, n: int) -> list[Example]:  # type: ignore[no-untyped-def]
    rng = random.Random(seed)
    return [Example(ctx(a, b), truth(a, b)) for a, b in (sample(rng) for _ in range(n))]


def agrees(expr: str, truth, seed: int = 99, n: int = 2000) -> bool:  # type: ignore[no-untyped-def]
    rng = random.Random(seed)
    return all(holds(expr, ctx(a, b)) == truth(a, b) for a, b in (sample(rng) for _ in range(n)))


def test_conjunction_recovered_without_spurious_thresholds() -> None:
    for seed in range(5):
        ex = examples(truth_add, seed, 120)
        cond = find_condition(ex[:90], VARS)
        assert cond is not None
        assert validate(cond, ex[90:])
        assert agrees(cond.expr, truth_add), cond.expr
        assert all(not a.split()[-1].replace(".", "").isdigit() or a.endswith(" 0") for a in cond.atoms)


def test_disjunction_for_sign_rule() -> None:
    found = 0
    for seed in range(5):
        ex = examples(truth_mul, seed, 200)
        cond = find_condition(ex, VARS)
        if cond is not None and agrees(cond.expr, truth_mul):
            found += 1
    assert found >= 4


def test_random_labels_yield_no_trusted_condition() -> None:
    rng = random.Random(3)
    ex = [Example(ctx(a, b), rng.random() < 0.5) for a, b in (sample(rng) for _ in range(160))]
    cond = find_condition(ex[:120], VARS)
    assert cond is None or not validate(cond, ex[120:])


def test_no_condition_when_outcomes_are_uniform() -> None:
    ex = [Example(ctx(i, i), True) for i in range(20)]
    assert find_condition(ex, VARS) is None


def test_pipeline_splits_boundaryless_method() -> None:
    """Sınırsız verilen basamak yöntemi, denemelerden kendi sınırını yeniden bulur."""
    store = BranchStore()
    seed_arithmetic(store)
    for b in digit_method_branches(boundary=False):
        store.ensure(b)
    p = Pipeline(store, MathVerifier(), TableRouter(dict.fromkeys(OPS, REGION)),
                 cfg=PipelineConfig(cool_every=0, seed=0, explore_rate=0.3))
    for op in "+*":
        for a in range(10):
            for b in range(10):
                p.solve(Question("", op, (a, b)))
    rng = random.Random(0)
    for _ in range(400):
        a, b = sample(rng)
        p.solve(Question("", rng.choice("+*"), (a, b)))
    splits = {store.get(parent).knowledge["op"]: (child, cond) for parent, child, cond in p.learner.splits}
    assert "+" in splits
    child, cond = splits["+"]
    assert agrees(cond.expr, truth_add), cond.expr
    assert store.get(child).state in (State.ADAY, State.ETKIN, State.KARARLI)
