"""Rust çekirdeği ile Python referansının birebir uyumu.

Rust modülü (``dal_invent_rs``) derlenmemişse bu testler atlanır; Python uygulaması tek başına
çalışmaya devam eder. Derlemek için: ``maturin build --release -m rust/dal-invent-py/Cargo.toml``.
"""

from __future__ import annotations

import random

import pytest

from dal.invent.dsl import LibFn, expr_text
from dal.invent.search import (
    Example,
    StepSpace,
    extract,
    make_space,
    search_program,
    solve_scan,
    space_key,
)

R = pytest.importorskip("dal_invent_rs")


def table(base: int, mod: int | None = None) -> dict[tuple[str, int, int], int]:
    t = {}
    for x in range(-(base - 1), base):
        for y in range(-(base - 1), base):
            t[("+", x, y)] = (x + y) % mod if mod else x + y
    for x in range(base):
        for y in range(base):
            t[("-", x, y)] = x - y
            t[("*", x, y)] = (x * y) % mod if mod else x * y
    return t


def digits(n: int, base: int) -> list[int]:
    out = []
    while True:
        n, d = divmod(n, base)
        out.append(d)
        if n == 0:
            return out


@pytest.mark.parametrize(("base", "mod"), [(10, None), (2, None), (16, None), (7, 7)])
def test_same_expressions_in_same_order(base: int, mod: int | None) -> None:
    t = table(base, mod)
    py = StepSpace(t, base)
    rs = R.RustStepSpace(t, base)
    assert rs.texts() == [(expr_text(e.expr), e.size) for e in py.exprs]


def test_same_budget_cutoff() -> None:
    t = table(10)
    py = StepSpace(t, 10, budget=3000)
    rs = R.RustStepSpace(t, 10, 8, 3000)
    # Bütçe yalnızca iki çocuklu ifadelerde denetlenir (tek çocuklular bir boyutta topluca eklenir);
    # bu yüzden sınır biraz aşılabilir. Önemli olan iki uygulamanın aynı yerde durması.
    assert len(rs) == len(py.exprs) >= 3000
    assert rs.texts() == [(expr_text(e.expr), e.size) for e in py.exprs]


@pytest.mark.parametrize("base", [10, 2, 16])
def test_same_scan_rules(base: int) -> None:
    t = table(base)
    py, rs = StepSpace(t, base), R.RustStepSpace(t, base)
    rng = random.Random(base)
    for op in "+-*":
        for _ in range(10):
            cols, tg = [], []
            for _ in range(rng.randint(1, 7)):
                a, b = sorted((rng.randint(0, base**5), rng.randint(0, base**5)), reverse=True)
                da, db = digits(a, base), digits(b, base)
                n = max(len(da), len(db))
                da += [0] * (n - len(da))
                db += [0] * (n - len(db))
                f = {"+": lambda u, v: u + v, "-": lambda u, v: u - v, "*": lambda u, v: u * v}[op]
                cols.append([f(u, v) for u, v in zip(da, db, strict=True)])
                tg.append(digits(f(a, b) if op != "*" else a + b, base))
            s1 = solve_scan(py, cols, tg)
            want = None if s1 is None else (expr_text(s1.out), expr_text(s1.carry))
            assert rs.solve_scan(cols, tg) == want


def examples(op: str, seed: int, n: int = 6) -> list[Example]:
    rng = random.Random(seed)
    f = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b}[op]
    out = []
    while len(out) < n:
        a, b = rng.randint(10, 9999), rng.randint(10, 9999)
        if f(a, b) >= 0:
            out.append(Example(a, b, f(a, b)))
    return out


def lib_from(program: list) -> dict[str, LibFn]:  # type: ignore[type-arg]
    lib = {}
    for i, (params, body) in enumerate(extract(program), 1):
        lib[f"f{i}"] = LibFn(f"f{i}", f"f{i}", params, body, "+")
    return lib


def compare(exs, t, py_space, rs_space, lib, **kw):  # type: ignore[no-untyped-def]
    a = search_program(exs, t, py_space, lib, **kw)
    b = search_program(exs, t, rs_space, lib, **kw)
    assert b.backend == "rust" and a.backend == "python"
    assert (a.program, a.tried, a.scan_holes, a.stop, a.stop_size, a.new_per_size) == \
           (b.program, b.tried, b.scan_holes, b.stop, b.stop_size, b.new_per_size)
    return a


def test_same_programs_counters_and_stops() -> None:
    t = table(10)
    py, rs = StepSpace(t, 10), R.RustStepSpace(t, 10)
    for seed in range(4):
        for op in "+-*":
            compare(examples(op, seed), t, py, rs, {})
    compare(examples("+", 0, 12), t, py, rs, {})
    # Karşı örnekle doğrulanmış toplama programı (test_invent'te bulunanla aynı)
    add = ["scan", {"out": "lo(T+(c, lo(x)))", "carry": "T+(hi(x), hi(T+(c, lo(x))))"},
           ["zip", "+", ["A"], ["B"]]]
    lib = lib_from(add)
    for seed in range(3):
        r = compare(examples("*", seed), t, py, rs, lib)
        assert r.program is not None and r.program[0] == "fold"


def test_same_budget_stop() -> None:
    t = table(10)
    py, rs = StepSpace(t, 10), R.RustStepSpace(t, 10)
    r = compare(examples("*", 1), t, py, rs, {}, max_tried=500)
    assert r.stop == "aday bütçesi" and r.tried == 500 and r.program is None


def test_space_cache_roundtrip_and_invalidation(tmp_path) -> None:  # type: ignore[no-untyped-def]
    t = table(10)
    first = make_space(t, 10, backend="rust", cache_dir=str(tmp_path))
    files = list(tmp_path.iterdir())
    assert len(files) == 1
    again = make_space(t, 10, backend="rust", cache_dir=str(tmp_path))
    assert again.texts() == first.texts() and again.seconds == first.seconds  # diskten okundu
    # Tablo değişince anahtar değişir: eski dosya kullanılmaz
    t2 = dict(t)
    t2[("*", 7, 8)] = 57
    assert space_key(t2, 10, 8, 40_000) != space_key(t, 10, 8, 40_000)
    make_space(t2, 10, backend="rust", cache_dir=str(tmp_path))
    assert len(list(tmp_path.iterdir())) == 2
    # Bozuk dosya: okunmaz, yeniden kurulur
    files[0].write_bytes(b"bozuk")
    rebuilt = make_space(t, 10, backend="rust", cache_dir=str(tmp_path))
    assert rebuilt.texts() == first.texts()


def test_invent_same_result_with_both_backends() -> None:
    from dal import BranchStore
    from dal.interfaces import Question
    from dal.invent import invent
    from dal.math import REGION, MathVerifier, seed_arithmetic
    from dal.math.verifier import OPS
    from dal.pipeline import Pipeline, PipelineConfig, TableRouter

    results = []
    for backend in ("python", "rust"):
        store = BranchStore()
        seed_arithmetic(store)
        p = Pipeline(store, MathVerifier(), TableRouter(dict.fromkeys(OPS, REGION)),
                     cfg=PipelineConfig(cool_every=0))
        for a in range(-9, 10):
            for b in range(-9, 10):
                p.solve(Question("", "+", (a, b)))
        for op in "-*":
            for a in range(10):
                for b in range(10):
                    p.solve(Question("", op, (a, b)))
        rep = invent(p, "+-*", region=REGION, backend=backend)
        assert rep.backend == backend
        results.append((rep.text(store, REGION), rep.oracle_calls,
                        [[(r.op, r.program, r.tried) for r in rnd] for rnd in rep.rounds]))
    assert results[0] == results[1]
