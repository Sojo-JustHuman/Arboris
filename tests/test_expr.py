import contextlib

import pytest
from hypothesis import given
from hypothesis import strategies as st

from dal.core.expr import MAX_NODES, MAX_SOURCE_LEN, EvalError, ExprError, compile_expr


@pytest.mark.parametrize(
    ("src", "ctx", "expected"),
    [
        ("b != 0", {"b": 3}, True),
        ("b ≠ 0", {"b": 0}, False),
        ("x in [1, 2]", {"x": 1.5}, True),
        ("x in [1, 2]", {"x": 2.5}, False),
        ('dil in {"python", "rust"}', {"dil": "rust"}, True),
        ("u.dik == true", {"u": {"dik": True}}, True),
        ("abs(x - 4) <= 0.5", {"x": 4.4}, True),
        ("not (a > 1) or b <= 2", {"a": 5, "b": 2}, True),
        ("max(a, b, 3) == 7", {"a": 7, "b": 1}, True),
        ("-x < 0", {"x": 2}, True),
        ("a ≥ 4 and a ≤ 9", {"a": 4}, True),
    ],
)
def test_evaluate(src: str, ctx: dict[str, object], expected: bool) -> None:
    assert compile_expr(src).evaluate_bool(ctx) is expected


@pytest.mark.parametrize(
    "src",
    [
        '__import__("os")',
        "open(1)",
        "a.b()",
        "x < y < z",
        "1 +",
        "",
        "x in 3",
        "x = 1",
        "lambda: 1",
        "x[0]",
        "a; b",
    ],
)
def test_rejects_unsafe_or_invalid(src: str) -> None:
    with pytest.raises(ExprError):
        compile_expr(src)


def test_size_limits() -> None:
    with pytest.raises(ExprError):
        compile_expr("x" * (MAX_SOURCE_LEN + 1))
    big = " + ".join(["1"] * (MAX_NODES + 1))
    with pytest.raises(ExprError):
        compile_expr(big)
    with pytest.raises(ExprError):
        compile_expr("(" * 40 + "1" + ")" * 40)


@pytest.mark.parametrize(
    ("src", "ctx"),
    [
        ("x / 0 > 1", {"x": 1}),
        ("y > 1", {}),
        ('x + "a" == 1', {"x": 1}),
        ("x and true", {"x": 1}),
        ('s < "b"', {"s": "a"}),
    ],
)
def test_eval_errors(src: str, ctx: dict[str, object]) -> None:
    with pytest.raises(EvalError):
        compile_expr(src).evaluate(ctx)


def test_strict_types() -> None:
    # Örtük tür dönüşümü yok: 1 doğru/yanlışa eşit değildir.
    assert compile_expr("1 == true").evaluate({}) is False
    assert compile_expr('1 != "1"').evaluate({}) is True


def test_canonical_ignores_formatting() -> None:
    a = compile_expr("b!=0 and  x<=1")
    b = compile_expr("(b ≠ 0) and (x ≤ 1)")
    assert a.canonical == b.canonical
    assert a.variables == {"b", "x"}


@given(st.integers(-1000, 1000), st.integers(-1000, 1000))
def test_arithmetic_matches_python(a: int, b: int) -> None:
    e = compile_expr("a * 2 - b")
    assert e.evaluate({"a": a, "b": b}) == a * 2 - b
    assert compile_expr("a < b").evaluate({"a": a, "b": b}) == (a < b)


@given(st.text(max_size=60))
def test_never_crashes_on_garbage(src: str) -> None:
    try:
        e = compile_expr(src)
    except ExprError:
        return
    with contextlib.suppress(EvalError):
        e.evaluate({})
