"""Sınır ifade dili için uyum (conformance) test vektörleri üretir.

Python sürümü referanstır: her vektör bir kaynak, bir bağlam ve Python'un
verdiği sonucu (değer, derleme hatası ya da değerlendirme hatası) içerir.
Rust sürümü bu dosyadaki her vektörde aynı sonucu vermelidir.

Çalıştır:  python tools/export_conformance.py > rust/dal-expr/tests/vectors.json
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dal.core.expr import EvalError, ExprError, compile_expr

HAND_WRITTEN: list[tuple[str, dict[str, Any]]] = [
    ("b != 0", {"b": 3}), ("b ≠ 0", {"b": 0}), ("x in [1, 2]", {"x": 1.5}),
    ("x in [1, 2]", {"x": 2.5}), ('dil in {"python", "rust"}', {"dil": "rust"}),
    ("u.dik == true", {"u": {"dik": True}}), ("abs(x - 4) <= 0.5", {"x": 4.4}),
    ("not (a > 1) or b <= 2", {"a": 5, "b": 2}), ("max(a, b, 3) == 7", {"a": 7, "b": 1}),
    ("-x < 0", {"x": 2}), ("a ≥ 4 and a ≤ 9", {"a": 4}), ("1 == true", {}),
    ('1 != "1"', {}), ("x / 0 > 1", {"x": 1}), ("y > 1", {}), ('x + "a" == 1', {"x": 1}),
    ("x and true", {"x": 1}), ('s < "b"', {"s": "a"}), ('__import__("os")', {}),
    ("open(1)", {}), ("a.b()", {}), ("x < y < z", {}), ("1 +", {}), ("", {}), ("x in 3", {}),
    ("x = 1", {}), ("x[0]", {}), ("a; b", {}), ("2 * 3 + 4", {}), ("2 * (3 + 4)", {}),
    ("10 / 4", {}), ("7 - 2 - 1", {}), ("1e3 > 999", {}), ("abs(-2.5)", {}),
    ("min(3)", {}), ("abs(1, 2)", {}), ("x in {1, -2, 3.5}", {"x": -2}),
    ('"a" in {"a"}', {}), ("not not true", {}), ("true and false or true", {}),
    ("(" * 40 + "1" + ")" * 40, {}), (" + ".join(["1"] * 129), {}),
    ("x" * 513, {}), ("a.b.c > 0", {"a": {"b": {"c": 1}}}), ("a.b > 0", {"a": 1}),
]

VARS = ["a", "b", "c"]


def rand_arith(rng: random.Random, depth: int) -> str:
    if depth == 0 or rng.random() < 0.3:
        return rng.choice([str(rng.randint(0, 9)), f"{rng.randint(0, 9)}.5", rng.choice(VARS)])
    kind = rng.random()
    if kind < 0.6:
        op = rng.choice(["+", "-", "*", "/"])
        return f"({rand_arith(rng, depth - 1)} {op} {rand_arith(rng, depth - 1)})"
    if kind < 0.8:
        return f"-{rand_arith(rng, depth - 1)}"
    f = rng.choice(["abs", "min", "max"])
    n = 1 if f == "abs" else rng.randint(1, 3)
    return f"{f}({', '.join(rand_arith(rng, depth - 1) for _ in range(n))})"


def rand_bool(rng: random.Random, depth: int) -> str:
    r = rng.random()
    if depth == 0 or r < 0.4:
        op = rng.choice(["==", "!=", "<", "<=", ">", ">="])
        return f"{rand_arith(rng, 2)} {op} {rand_arith(rng, 2)}"
    if r < 0.6:
        return f"{rand_arith(rng, 2)} in [{rand_arith(rng, 1)}, {rand_arith(rng, 1)}]"
    if r < 0.75:
        return f"not ({rand_bool(rng, depth - 1)})"
    op = rng.choice(["and", "or"])
    return f"({rand_bool(rng, depth - 1)}) {op} ({rand_bool(rng, depth - 1)})"


def result(src: str, ctx: dict[str, Any]) -> dict[str, Any]:
    try:
        e = compile_expr(src)
    except ExprError:
        return {"compile_error": True}
    try:
        v = e.evaluate(ctx)
    except EvalError:
        return {"compile_error": False, "eval_error": True, "canonical": e.canonical}
    return {"compile_error": False, "eval_error": False, "value": v, "canonical": e.canonical}


def main() -> None:
    rng = random.Random(42)
    cases = list(HAND_WRITTEN)
    for _ in range(400):
        ctx = {v: rng.choice([rng.randint(-5, 5), rng.randint(-5, 5) + 0.25]) for v in VARS}
        src = rand_bool(rng, 3) if rng.random() < 0.7 else rand_arith(rng, 4)
        cases.append((src, ctx))
    vectors = [{"source": s, "context": c, "expect": result(s, c)} for s, c in cases]
    json.dump({"generator": "dal tools/export_conformance.py", "count": len(vectors),
               "vectors": vectors}, sys.stdout, ensure_ascii=False, indent=1)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
