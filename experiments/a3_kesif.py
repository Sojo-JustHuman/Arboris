"""A3 ikinci deneyi: yöntem keşfi ve bağımlılık takibi.

Bölüm 1 — Keşif
  Sistem 0–9 tablolarını (+, ×, ÷) ve toplama yöntemini biliyor. Çarpma yöntemi
  verilmiyor. 16 genel ayrıştırma planı aday olarak üretilir; her biri 40 deneme
  sorusunda (10–999) doğrulayıcıyla karşılaştırılır; yanlışı tekrar eden elenir.
  Ardından doğrulayıcı kapalıyken 2–12 basamaklı çarpmalar sorulur.
  Bölme negatif kontroldür: hiçbir plan doğru değildir, sistem bunu bulmalıdır.

Bölüm 2 — Bozulma
  Keşiften sonra çarpım tablosundaki tek bir olgu bozulur (7 × 8 = 57).
  Sistem 300 çarpma sorusuyla çalışmaya devam eder; soruların %5'i rastgele
  denetlenir. Bağımlılık takibi açıkken ve kapalıyken kaç yanlış cevap
  verildiği karşılaştırılır.

Çalıştır:  python experiments/a3_kesif.py
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dal import BranchStore
from dal.interfaces import Method, Question
from dal.math import REGION, MathVerifier, seed_arithmetic
from dal.math.seeds import digit_method_branches
from dal.math.verifier import OPS
from dal.pipeline import DiscoveryReport, Pipeline, PipelineConfig, TableRouter, discover

ROUTER = TableRouter(dict.fromkeys(OPS, REGION))
SEED = 0


def probes(seed: int, n: int = 40) -> list[tuple[int, int]]:
    rng = random.Random(seed)
    out = []
    for i in range(n):
        a, b = rng.randint(10, 999), rng.randint(10, 999)
        if i % 4 == 0:
            b = rng.randint(2, 9)
        out.append((a, b))
    return out


def learned(track: bool = True) -> tuple[Pipeline, dict[str, DiscoveryReport], int]:
    store = BranchStore()
    seed_arithmetic(store)
    store.ensure(next(b for b in digit_method_branches() if b.knowledge["op"] == "+"))
    ver = MathVerifier()
    p = Pipeline(store, ver, ROUTER,
                 cfg=PipelineConfig(cool_every=0, seed=SEED, track_dependencies=track))
    for op in "+*/":
        for a in range(10):
            for b in range(10):
                p.solve(Question("", op, (a, b)))
    rng = random.Random(SEED)
    for _ in range(10):
        p.solve(Question("", "+", (rng.randint(10, 9999), rng.randint(10, 9999))))
    setup_calls = ver.runs
    reports = {op: discover(p, op, probes(SEED + i)) for i, op in enumerate(("*", "/"))}
    return p, reports, setup_calls


def offline(p: Pipeline) -> Pipeline:
    return Pipeline(p.store, MathVerifier(), ROUTER, cfg=PipelineConfig(allow_compute=False, learn=False))


def part1(lines: list[str]) -> None:
    p, reports, setup = learned()
    lines += ["## Bölüm 1: Keşif", "",
              f"Hazırlık (tablolar ve toplama yönteminin kanıtı): {setup} gerçek hesap.", ""]
    for op, rep in reports.items():
        lines += [f"### '{op}' için 16 aday plan ({rep.probes} deneme sorusu, "
                  f"{rep.verifier_calls} gerçek hesap, {rep.trials} plan denemesi)", "",
                  "| Plan (bölme / konum / birleştirme) | Sonuç | Kesin | Yanlış | Uygulanamadı |",
                  "| --- | --- | --- | --- | --- |"]
        order = {"kararli": 0, "etkin": 1, "aday": 2, "yasak": 3}
        for c in sorted(rep.candidates, key=lambda c: (order[c.state.value], c.plan.name)):
            lines.append(f"| {c.plan.name} | {c.state.value} | {c.exact} | {c.wrong} | "
                         f"{c.not_applicable} |")
        lines.append("")

    off = offline(p)
    rng = random.Random(SEED + 7)
    lines += ["### Keşfedilen yöntemle test (doğrulayıcı kapalı)", "",
              "| İşlem | Test | Kapsam | Doğruluk |", "| --- | --- | --- | --- |"]
    for op in ("*", "/"):
        for d in (2, 4, 8, 12):
            pairs = [(rng.randint(10 ** (d - 1), 10**d - 1), rng.randint(10 ** (d - 1), 10**d - 1))
                     for _ in range(50)]
            answered = correct = 0
            for a, b in pairs:
                r = off.solve(Question("", op, (a, b)))
                if r.method is Method.BILMIYORUM:
                    continue
                answered += 1
                correct += r.value == (a * b if op == "*" else a / b)
            acc = f"{correct / answered:.0%}" if answered else "—"
            lines.append(f"| {op} | {d} basamak | {answered / len(pairs):.0%} | {acc} |")
    lines.append("")


def part2(lines: list[str]) -> None:
    lines += ["## Bölüm 2: Bozulma (7 × 8 = 57)", "",
              "Keşiften sonra çarpım tablosundaki tek bir olgu bozuldu. Sistem 300 çarpma "
              "sorusuyla çalışmaya devam etti; soruların %5'i rastgele denetlendi.", "",
              "| Bağımlılık takibi | Yanlış cevap | İlk tespit (soru no) | Tespitten sonra yanlış | "
              "Ek gerçek hesap |", "| --- | --- | --- | --- | --- |"]
    for track in (False, True):
        p, _, _ = learned(track)
        bad = p.store.fact(REGION, "*", (7, 8)) or p.store.fact(REGION, "*", (8, 7))
        assert bad is not None
        bad.knowledge["result"] = 57
        run = Pipeline(p.store, MathVerifier(), ROUTER,
                       cfg=PipelineConfig(audit_rate=0.05, cool_every=0, seed=SEED + 3,
                                          track_dependencies=track))
        rng = random.Random(SEED + 11)
        wrong = after = 0
        first: int | None = None
        for i in range(300):
            a, b = rng.randint(10, 9999), rng.randint(10, 9999)
            r = run.solve(Question("", "*", (a, b)))
            if r.value != a * b:
                wrong += 1
                if first is not None:
                    after += 1
            if first is None and any(t.step == "denetim" and ("yanlis" in t.detail or "yanlış" in t.detail)
                                     for t in r.trace):
                first = i + 1
        lines.append(f"| {'açık' if track else 'kapalı'} | {wrong} / 300 | "
                     f"{first if first is not None else 'yok'} | {after} | {run.verifier.runs} |")  # type: ignore[attr-defined]
    lines.append("")


def main() -> None:
    lines = ["# A3 ikinci deneyi: yöntem keşfi ve bağımlılık takibi", ""]
    part1(lines)
    part2(lines)
    out = Path(__file__).parent / "sonuclar_a3_kesif.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
