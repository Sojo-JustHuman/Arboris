"""A3 ilk deneyi: yapı taşları + birleştirme yolu ile aralık dışına genelleme.

Soru: Sisteme yalnızca 0–9 rakam tablolarını ve basamak yöntemini verirsek,
hiç görmediği ve eğitim aralığının çok dışındaki sayıları (12 basamağa kadar),
doğrulayıcıyı hiç kullanmadan doğru cevaplayabilir mi?

Karşılaştırma: aynı eğitimi alan ama basamak yöntemi olmayan A2 sistemi.

Aşamalar
  1. Tablo     : 0–9 için toplama ve çarpma tabloları (doğrulayıcı hesaplar, olgu olur).
  2. Kanıt     : basamak yöntemi aday doğar; 10–9999 arası sayılarda denenir ve
                 doğrulayıcıyla karşılaştırılarak kanıt toplar (denetim oranı %20).
  3. Test      : doğrulayıcı kapalı. Dallar cevap veremezse "bilmiyorum".

Çalıştır:  python experiments/a3_basamak.py
"""

from __future__ import annotations

import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dal import BranchKind, BranchStore
from dal.interfaces import Method, Question
from dal.math import REGION, MathVerifier, seed_arithmetic, seed_digit_methods
from dal.math import digits as dg
from dal.math.verifier import OPS
from dal.pipeline import Pipeline, PipelineConfig, TableRouter

SEED = 0
ROUTER = TableRouter(dict.fromkeys(OPS, REGION))


def build(with_methods: bool) -> tuple[Pipeline, MathVerifier, dict[str, int]]:
    store = BranchStore()
    seed_arithmetic(store)
    if with_methods:
        seed_digit_methods(store)
    ver = MathVerifier()
    p = Pipeline(store, ver, ROUTER, cfg=PipelineConfig(cool_every=0, audit_rate=0.2, seed=SEED))
    for op in "+*":
        for a in range(10):
            for b in range(10):
                p.solve(Question("", op, (a, b)))
    table_runs = ver.runs
    rng = random.Random(SEED)
    for _ in range(60):
        for op in "+*":
            p.solve(Question("", op, (rng.randint(10, 9999), rng.randint(10, 9999))))
    return p, ver, {"tablo": table_runs, "kanit": ver.runs - table_runs}


def test_sets(rng: random.Random) -> dict[str, list[tuple[float, float]]]:
    def pairs(lo: int, hi: int, n: int = 100) -> list[tuple[float, float]]:
        return [(rng.randint(lo, hi), rng.randint(lo, hi)) for _ in range(n)]
    return {
        "2 basamak": pairs(10, 99),
        "4 basamak": pairs(1000, 9999),
        "8 basamak": pairs(10**7, 10**8 - 1),
        "12 basamak": pairs(10**11, 10**12 - 1),
        "negatif / ondalık (sınır dışı)": [(-rng.randint(1, 99), rng.randint(1, 99)) for _ in range(25)]
        + [(rng.randint(1, 99) + 0.5, rng.randint(1, 99)) for _ in range(25)],
    }


def evaluate(p: Pipeline, op: str, pairs: list[tuple[float, float]]) -> dict[str, float]:
    q = Pipeline(p.store, MathVerifier(), ROUTER, cfg=PipelineConfig(allow_compute=False, learn=False))
    answered = correct = 0
    lookups: list[int] = []
    t = time.perf_counter()
    for a, b in pairs:
        r = q.solve(Question("", op, (a, b)))
        if r.method is Method.BILMIYORUM:
            continue
        answered += 1
        truth = a + b if op == "+" else a * b
        correct += r.value == truth
        if r.method is Method.YONTEM:
            res = dg.solve(op, int(a), int(b), q._small_lookup(REGION))
            if res is not None:
                lookups.append(res[1].lookups)
    elapsed = time.perf_counter() - t
    n = len(pairs)
    return {"kapsam": answered / n, "dogruluk": correct / answered if answered else float("nan"),
            "olgu": sum(lookups) / len(lookups) if lookups else 0.0,
            "ms": 1000 * elapsed / n, "verifier": q.verifier.runs}  # type: ignore[attr-defined]


def pct(x: float) -> str:
    return "—" if x != x else f"{x:.0%}"


def main() -> None:
    a2, _, a2_runs = build(with_methods=False)
    a3, _, a3_runs = build(with_methods=True)
    tests = test_sets(random.Random(SEED + 1))

    lines = ["# A3 ilk deneyi: yapı taşları + basamak yöntemi", "",
             "Test sırasında doğrulayıcı kapalı. *Kapsam*: cevap verilen oran. *Doğruluk*: cevap "
             "verilenler içinde tam doğru olanlar (yaklaşık değil, birebir).", "",
             "## Eğitim", "",
             "| Sistem | Tablo aşamasında gerçek hesap | Kanıt aşamasında gerçek hesap (120 soru) "
             "| Saklanan olgu |",
             "| --- | --- | --- | --- |"]
    for name, p, runs in (("A2 (yöntem yok)", a2, a2_runs), ("A3 (basamak yöntemi)", a3, a3_runs)):
        facts = len(list(p.store.region(REGION, kind=BranchKind.OLGU)))
        lines.append(f"| {name} | {runs['tablo']} / 200 | {runs['kanit']} / 120 | {facts} |")
    lines.append("")

    for op, title in (("+", "Toplama"), ("*", "Çarpma")):
        lines += [f"## {title}", "",
                  "| Test | A2 kapsam | A3 kapsam | A3 doğruluk | Soru başına küçük olgu | "
                  "Soru başına süre | Doğrulayıcı çağrısı |",
                  "| --- | --- | --- | --- | --- | --- | --- |"]
        for name, pairs in tests.items():
            r2, r3 = evaluate(a2, op, pairs), evaluate(a3, op, pairs)
            lines.append(f"| {name} | {pct(r2['kapsam'])} | {pct(r3['kapsam'])} | "
                         f"{pct(r3['dogruluk'])} | {r3['olgu']:.0f} | {r3['ms']:.2f} ms | "
                         f"{int(r3['verifier'])} |")
        lines.append("")

    lines += ["## Yöntem kurallarının kanıtı", "", "| Kural | Durum | Kesin | Yanlış | Kullanım |",
              "| --- | --- | --- | --- | --- |"]
    for r in a3.store.of_kind(REGION, BranchKind.KURAL):
        if r.knowledge.get("rule") == "basamak":
            e = r.evidence
            lines.append(f"| basamak {r.knowledge['op']} | {r.state.value} | {e.exact} | {e.wrong} | "
                         f"{e.uses} |")
    lines.append("")

    t = time.perf_counter()
    for a, b in tests["12 basamak"] * 100:
        _ = a * b
    direct_ms = 1000 * (time.perf_counter() - t) / (100 * len(tests["12 basamak"]))
    lines += ["## Hız notu", "",
              f"12 basamaklı çarpmayı Python'un kendi işlemiyle yapmak soru başına {direct_ms:.5f} ms "
              "sürüyor. Basamak yöntemi çok daha yavaş: bu deney hız değil genelleme içindir. Kazanç, "
              "aynı yapının hesaplaması pahalı alanlara taşınmasıyla gelecek.", ""]
    out = Path(__file__).parent / "sonuclar_a3.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
