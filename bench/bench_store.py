"""Dal çekirdeği ölçümleri.

Çalıştır:  python bench/bench_store.py [N]

Ölçülenler: ekleme hızı (bellek ve disk), tam eşleşme ve komşu arama hızı,
sınır kontrolü hızı, açılışta günlüğü yeniden okuma süresi, sıkıştırma süresi,
dal başına bellek. Ayrıca fayda problemini görünür kılmak için "dalı bulmak"
ile "doğrudan hesaplamak" karşılaştırılır.

Bu sayılar Python sürümünün tabanıdır; Rust çekirdeği aynı betikle ölçülecek.
"""

from __future__ import annotations

import gc
import platform
import random
import resource
import sys
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dal import Branch, BranchStore

REGION = "matematik/aritmetik"


def make_facts(n: int, seed: int = 0) -> list[Branch]:
    rng = random.Random(seed)
    side = int(n**0.5) + 1
    pairs = rng.sample(range(side * side), n)
    out = []
    for p in pairs:
        a, b = p // side, p % side
        out.append(Branch.create(REGION, "olgu", {"op": "+", "args": [a, b], "result": a + b},
                                 ["args_ok == true"]))
    return out


def rate(fn: Callable[[], object], reps: int) -> float:
    t = time.perf_counter()
    for _ in range(reps):
        fn()
    return reps / (time.perf_counter() - t)


def rss_mb() -> float:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


def bench_memory(n: int, facts: list[Branch], base: float,
             row: Callable[[str, str], None]) -> None:
    mem = BranchStore()
    t = time.perf_counter()
    for f in facts:
        mem.put(f)
    row("Ekleme, bellek içi depo", f"{n / (time.perf_counter() - t):,.0f} dal/sn")
    per_branch = (rss_mb() - base) * 1e6 / n
    row("Dal başına bellek (dal nesnesi + dizinler, yaklaşık)", f"{per_branch:,.0f} bayt")

    side = int(n**0.5) + 1
    rng = random.Random(1)
    qs = [(rng.randrange(side), rng.randrange(side)) for _ in range(20000)]
    it = iter(qs * 50)
    row("Tam eşleşme araması", f"{rate(lambda: mem.fact(REGION, '+', next(it)), 200000):,.0f} sorgu/sn")
    it = iter(qs * 50)
    row("Komşu araması (O(log n))",
        f"{rate(lambda: mem.neighbors(REGION, '+', (next(it)[0], 0.5), 1), 200000):,.0f} sorgu/sn")

    sample = facts[: min(1000, n)]
    ctx = {"args_ok": True}
    it2 = iter(sample * 200)
    row("Sınır kontrolü (dal başına 1 sınır)",
        f"{rate(lambda: next(it2).is_open(ctx), 200000):,.0f} kontrol/sn")

    # Fayda problemi: ucuz bir işlem için dalı bulmak, hesaplamaktan pahalı mı?
    it = iter(qs * 50)
    lookup = rate(lambda: mem.fact(REGION, "+", next(it)), 200000)
    it = iter(qs * 50)

    def compute() -> int:
        a, b = next(it)
        return a + b

    direct = rate(compute, 200000)
    row("Karşılaştırma: a + b'yi doğrudan hesaplamak", f"{direct:,.0f} işlem/sn")
    row("  → toplamada dal aramak hesaplamaktan kaç kat yavaş", f"{direct / lookup:,.1f}×")


def main(n: int) -> None:
    rows: list[tuple[str, str]] = []

    def row(name: str, value: str) -> None:
        rows.append((name, value))
        print(f"{name:<52} {value}", flush=True)

    gc.collect()
    base = rss_mb()
    t = time.perf_counter()
    facts = make_facts(n)
    row(f"{n:,} olgu dalı oluşturma (kimlik hesabı dahil)", f"{n / (time.perf_counter() - t):,.0f} dal/sn")

    bench_memory(n, facts, base, row)
    gc.collect()

    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "bench.dallog"
        disk = BranchStore(path)
        t = time.perf_counter()
        for f in facts:
            disk.put(f)
        row("Ekleme, disk depo (günlüğe yazarak, fsync yok)", f"{n / (time.perf_counter() - t):,.0f} dal/sn")
        for f in facts[: n // 10]:
            disk.record_use(f.id, 100, 200)
        disk.close()
        del disk, facts
        gc.collect()
        size = path.stat().st_size
        row("Günlük boyutu (+%10 kanıt kaydı)", f"{size / 1e6:,.1f} MB ({size / n:,.0f} bayt/dal)")
        t = time.perf_counter()
        disk = BranchStore(path)
        row("Bellek tepe değeri (süreç)", f"{rss_mb():,.0f} MB")
        row("Açılışta günlüğü yeniden okuma", f"{time.perf_counter() - t:,.2f} sn")
        t = time.perf_counter()
        disk.compact()
        row("Sıkıştırma", f"{time.perf_counter() - t:,.2f} sn")
        disk.close()

    print()
    print(f"Python {platform.python_version()}, {platform.machine()}, n = {n:,}")
    out = Path(__file__).parent / "out"
    out.mkdir(exist_ok=True)
    lines = [f"# Ölçüm: n = {n:,}", "",
             f"Python {platform.python_version()}, {platform.machine()}", "",
             "| Ölçüm | Sonuç |", "| --- | --- |"]
    lines += [f"| {a} | {b} |" for a, b in rows]
    (out / f"results_{n}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 200_000)
