"""İcat döngüsü ölçümü: Python referansı, Rust çekirdeği, Rust + diskteki ifade evreni.

Üçü de aynı programları bulur (uyum testleri: tests/test_invent_rust.py); fark yalnızca süredir.

Çalıştır:  python bench/bench_invent.py
"""

from __future__ import annotations

import random
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dal import BranchStore
from dal.interfaces import Question
from dal.invent import invent
from dal.invent.search import Example, make_space, search_program, table_from
from dal.math import REGION, MathVerifier, seed_arithmetic
from dal.math.verifier import OPS
from dal.pipeline import Pipeline, PipelineConfig, TableRouter


def world() -> Pipeline:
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
    return p


def probe(op: str, r: random.Random) -> tuple[int, int]:
    if op == "/":
        b = r.randint(2, 99)
        return b * r.randint(10, 999), b
    return r.randint(10, 9999), r.randint(10, 9999)


def main() -> None:
    cache = tempfile.mkdtemp(prefix="dal_bench_")
    rows = []
    for label, backend, cache_dir in (("Python", "python", None), ("Rust", "rust", None),
                                      ("Rust, evren diskte (1. çalıştırma: yazar)", "rust", cache),
                                      ("Rust, evren diskte (2. çalıştırma: okur)", "rust", cache)):
        p = world()
        rep = invent(p, "+-*/", region=REGION, probe=probe, backend=backend, cache_dir=cache_dir)
        rows.append((label, rep.seconds, rep.step_space_seconds, sorted(rep.programs)))
    print("| arka uç | icat döngüsü | ifade evreni | bulunan |")
    print("|---|---|---|---|")
    for label, secs, space_secs, found in rows:
        print(f"| {label} | {secs:.2f} sn | {space_secs:.2f} sn | {', '.join(found)} |")

    p = world()
    table = table_from(lambda op, x, y: p.small_value(REGION, op, x, y), 10)
    rng = random.Random(0)
    div = []
    while len(div) < 6:
        b = rng.randint(2, 99)
        q = rng.randint(10, 999)
        div.append(Example(b * q, b, q))
    print()
    print("Bulunamayan bir işin (bölme) aramayı sonuna kadar götürmesi:")
    print()
    print("| boyut sınırı | Python | Rust | denenen program |")
    print("|---|---|---|---|")
    py, rs = make_space(table, backend="python"), make_space(table, backend="rust")
    for size in (6, 7, 8, 9):
        cells = []
        tried = 0
        for sp in (py, rs):
            if sp is py and size > 7:
                cells.append("—")
                continue
            t0 = time.perf_counter()
            r = search_program(div, table, sp, {}, max_size=size, deadline_s=3600)
            cells.append(f"{time.perf_counter() - t0:.2f} sn")
            tried = r.tried
        print(f"| {size} | {cells[0]} | {cells[1]} | {tried} |")


if __name__ == "__main__":
    main()
