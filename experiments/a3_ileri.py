"""A3 üçüncü deneyi: dört zor adım.

Bölüm 1 — Koşul keşfi
  Basamak yöntemleri (+, ×) **sınırsız** verilir. Sorular karışıktır: pozitif tam sayılar,
  negatifler, ondalıklılar. Yöntem negatif ve ondalık sayıda yanlış sonuç verir. Sistemin
  denemelerinden "yöntem ne zaman doğru?" koşulunu kendisinin bulması beklenir.

Bölüm 2 — Soyutlama
  Sistemin içini bilmediği kara kutu işlemler (a # b, a ~ b, a & b, a $ b) ve formülü
  olmayan karıştırılmış bir işlem (a % b). Yalnızca 0–9 tabloları sorulur; ardından
  hesaplama kapalıyken eğitim aralığının çok dışında (±10^6, ondalıklı) sorular.

Bölüm 3 — Yöntem icadı
  Hiçbir yöntem verilmez: yalnızca 0–9 tabloları. 24 planlık uzaydan toplama, çarpma,
  çıkarma, bölme için yöntem aranır. Çıkarma (ödünç alma) ve bölme dürüst sınırlardır.

Bölüm 4 — Alanlar arası aktarım
  Onluk tabanda bulunan yöntemler ikili, on altılık ve mod 7 bölgelerine aktarılmaya
  çalışılır. Aktarımla ve sıfırdan keşifle gereken doğrulayıcı çağrıları karşılaştırılır.
  Mod 7 negatif kontroldür.

Çalıştır:  python experiments/a3_ileri.py
"""

from __future__ import annotations

import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dal import BranchKind, BranchStore
from dal.core.lifecycle import USABLE_STATES
from dal.interfaces import Method, Question
from dal.learn.transfer import transfer_methods
from dal.math import REGION, MathVerifier, seed_arithmetic
from dal.math.seeds import digit_method_branches
from dal.math.verifier import OPS, RegionalVerifier, modular_verifier
from dal.pipeline import Pipeline, PipelineConfig, TableRouter, discover

OUT: list[str] = []


def say(line: str = "") -> None:
    print(line)
    OUT.append(line)


def offline(p: Pipeline) -> Pipeline:
    return Pipeline(p.store, p.verifier, p.router, cfg=PipelineConfig(allow_compute=False, learn=False))


def tally(p: Pipeline, questions: list[Question], truth) -> tuple[int, int, int]:  # type: ignore[no-untyped-def]
    ok = wrong = unknown = 0
    for q in questions:
        a = p.solve(q)
        if a.method is Method.BILMIYORUM or a.value is None:
            unknown += 1
        elif abs(a.value - truth(q)) <= 1e-9 * max(1.0, abs(truth(q))):
            ok += 1
        else:
            wrong += 1
    return ok, wrong, unknown


# ============================================================ 1. koşul keşfi
def mixed(rng: random.Random) -> float:
    x = rng.random()
    if x < 0.5:
        return rng.randint(10, 999)
    if x < 0.75:
        return -rng.randint(10, 999)
    return rng.randint(10, 999) + 0.5


def truth_cond(op: str, a: float, b: float) -> bool:
    whole = float(a).is_integer() and float(b).is_integer()
    if op == "+":
        return whole and a >= 0 and b >= 0
    return whole and ((a >= 0 and b >= 0) or (a <= 0 and b <= 0))


def part_conditions() -> None:
    say("## 1. Koşul keşfi")
    say()
    say("Basamak yöntemleri sınırsız verildi; 400 karışık soru (yarısı pozitif tam sayı, "
        "çeyreği negatif, çeyreği ondalıklı), keşif oranı 0,3.")
    say()
    say("Tablo, 400 sorudan sonra yaşayan (arşivlenmemiş) dalın sınırını gösterir; bir dal birden çok "
        "kez bölündüyse sınırlar birikir.")
    say()
    say("| tohum | işlem | dalın sınırı | bölünme sayısı | gerçek koşulla uyum (2000 soru) |")
    say("|---|---|---|---|---|")
    found = {"+": 0, "*": 0}
    exact = {"+": 0, "*": 0}
    off_stats = [0, 0, 0]
    for seed in range(6):
        store = BranchStore()
        seed_arithmetic(store)
        for b in digit_method_branches(boundary=False):
            store.ensure(b)
        p = Pipeline(store, MathVerifier(), TableRouter(dict.fromkeys(OPS, REGION)),
                     cfg=PipelineConfig(cool_every=0, seed=seed, explore_rate=0.3))
        for op in "+*":
            for a in range(10):
                for b in range(10):
                    p.solve(Question("", op, (a, b)))
        rng = random.Random(seed)
        for _ in range(400):
            p.solve(Question("", rng.choice("+*"), (mixed(rng), mixed(rng))))
        live = {}
        for r in store.of_kind(REGION, BranchKind.KURAL):
            kn = r.knowledge
            if kn.get("rule") == "basamak" and r.boundaries and r.state.value != "arsiv":
                live.setdefault(kn["op"], []).append(r)
        for op in "+*":
            rules = live.get(op, [])
            if not rules:
                say(f"| {seed} | {op} | — (400 soruda bulunamadı) | | |")
                continue
            # Son durum: arşivlenmemiş en derin (en çok bölünmüş) dal
            r = max(rules, key=lambda x: (len(x.boundaries), x.evidence.n))
            expr = " and ".join(f"({b.expr})" if " or " in b.expr else b.expr for b in r.boundaries)
            r2 = random.Random(99)
            probes = [(mixed(r2) * 3, mixed(r2) * 3) for _ in range(2000)]
            agree = sum(r.is_open(Pipeline.context(Question("", op, pr))).open == truth_cond(op, *pr)
                        for pr in probes) / len(probes)
            found[op] += 1
            exact[op] += agree == 1.0
            say(f"| {seed} | {op} | `{expr}` | {len(r.boundaries)} | %{agree * 100:.1f} |")
        rq = random.Random(1000 + seed)
        qs = [Question("", rq.choice("+*"), (mixed(rq) * 1000, mixed(rq) * 1000)) for _ in range(300)]
        res = tally(offline(p), qs, lambda q: q.args[0] + q.args[1] if q.op == "+" else q.args[0] * q.args[1])
        off_stats = [x + y for x, y in zip(off_stats, res, strict=True)]
    say()
    say(f"Koşul bulunan çalıştırma: + {found['+']}/6, × {found['*']}/6; "
        f"gerçek koşula tam eşit olan: + {exact['+']}/6, × {exact['*']}/6.")
    say(f"Hesaplama kapalıyken 6 × 300 karışık büyük soru: doğru {off_stats[0]}, "
        f"yanlış {off_stats[1]}, bilmiyorum {off_stats[2]}.")
    say()


# ============================================================ 2. soyutlama
BLACK = {
    "#": lambda a, b: a * b + a,
    "~": lambda a, b: (a - b) * (a - b),
    "&": lambda a, b: 2 * a * b - b + 3,
    "$": lambda a, b: abs(a - b),
    "%": lambda a, b: float((int(a) * 7 + int(b) * 13 + int(a) * int(b)) % 10),
}


def part_abstraction() -> None:
    say("## 2. Soyutlama")
    say()
    say("Her kara kutu işlem için yalnızca 0–9 tablosu (100 soru) soruldu. Sonra hesaplama "
        "kapalıyken 200 aralık dışı soru (|a|, |b| ≤ 10^6, yarısı ondalıklı).")
    say()
    say("| işlem | gerçek tanım | bulunan kalıp | eğitimdeki doğrulayıcı çağrısı | "
        "aralık dışı: doğru / yanlış / bilmiyorum | soyutlama kapalı |")
    say("|---|---|---|---|---|---|")
    names = {"#": "a·b + a", "~": "(a − b)²", "&": "2ab − b + 3", "$": "|a − b|",
             "%": "(7a + 13b + ab) mod 10"}
    for op, f in BLACK.items():
        row = []
        for abstract in (True, False):
            ver = MathVerifier(extra_ops={op: f})
            store = BranchStore()
            seed_arithmetic(store)
            p = Pipeline(store, ver, TableRouter(dict.fromkeys(ver.ops, REGION)),
                         cfg=PipelineConfig(cool_every=0, abstract=abstract))
            t0 = time.perf_counter()
            for a in range(10):
                for b in range(10):
                    p.solve(Question("", op, (a, b)))
            elapsed = time.perf_counter() - t0
            calls = ver.runs
            rng = random.Random(7)
            qs = []
            for i in range(200):
                a, b = rng.randint(-10**6, 10**6), rng.randint(-10**6, 10**6)
                if i % 2:
                    a, b = a + 0.25, b - 0.5
                qs.append(Question("", op, (a, b)))
            res = tally(offline(p), qs, lambda q, f=f: f(*q.args))
            formulas = [k for k in store.of_kind(REGION, BranchKind.KALIP)
                        if "formula" in k.knowledge and k.state in USABLE_STATES]
            row.append((formulas, calls, res, elapsed))
        (formulas, calls, res, elapsed), (_, _, res_off, _) = row
        text = "; ".join(f"`{k.knowledge['formula']}`"
                         + (f" (`{k.boundaries[0].expr}`)" if k.boundaries else "")
                         for k in formulas) or "—"
        say(f"| `{op}` | {names[op]} | {text} | {calls} ({elapsed:.1f} sn) | "
            f"{res[0]} / {res[1]} / {res[2]} | {res_off[0]} / {res_off[1]} / {res_off[2]} |")
    say()


# ============================================================ 3. yöntem icadı
def base_pipeline(regions: dict[str, int], verifier) -> Pipeline:  # type: ignore[no-untyped-def]
    store = BranchStore()
    for r in regions:
        seed_arithmetic(store, r)
    p = Pipeline(store, verifier, TableRouter(dict.fromkeys(OPS, REGION)), cfg=PipelineConfig(cool_every=0))
    for r, base in regions.items():
        for op in ("+", "-", "*", "/") if r == REGION else ("+", "*"):
            for a in range(base):
                for b in range(base):
                    p.solve(Question(r, op, (a, b)))
    return p


def probes(seed: int, n: int = 40, hi: int = 9999) -> list[tuple[int, int]]:
    rng = random.Random(seed)
    return [(rng.randint(10, hi), rng.randint(10, hi) if i % 4 else rng.randint(2, 9)) for i in range(n)]


def part_invention() -> None:
    say("## 3. Yöntem icadı")
    say()
    say("Verilen yöntem yok; yalnızca 0–9 tabloları (+, −, ×, ÷). 24 aday plan, işlem başına 40 deneme.")
    say()
    p = base_pipeline({REGION: 10}, MathVerifier())
    say("| işlem | bulunan planlar | elenen | doğrulayıcı çağrısı |")
    say("|---|---|---|---|")
    for op in "+*-/":
        rep = discover(p, op, probes(11))
        found = ", ".join(f"`{c.plan.name}`" for c in rep.found) or "—"
        say(f"| {op} | {found} | {len(rep.banned)} | {rep.verifier_calls} |")
    say()
    rng = random.Random(5)
    ops = {"+": lambda q: q.args[0] + q.args[1], "*": lambda q: q.args[0] * q.args[1],
           "-": lambda q: q.args[0] - q.args[1], "/": lambda q: q.args[0] / q.args[1]}
    say("Hesaplama kapalıyken 12 basamaklı 100'er soru:")
    say()
    say("| işlem | doğru | yanlış | bilmiyorum |")
    say("|---|---|---|---|")
    off = offline(p)
    for op, f in ops.items():
        qs = []
        for _ in range(100):
            a, b = rng.randint(10**11, 10**12), rng.randint(10**11, 10**12)
            if op == "-" and a < b:
                a, b = b, a
            qs.append(Question("", op, (a, b)))
        ok, wrong, unknown = tally(off, qs, f)
        say(f"| {op} | {ok} | {wrong} | {unknown} |")
    say()


# ============================================================ 4. aktarım
BIN, HEX, MOD = "matematik/ikili", "matematik/onaltilik", "matematik/mod7"
BASES = {REGION: 10, BIN: 2, HEX: 16, MOD: 7}


def part_transfer() -> None:
    say("## 4. Alanlar arası aktarım")
    say()
    say("Onluk bölgede yöntemler keşfedildikten sonra (Bölüm 3'teki gibi) hedef bölgelerin yalnızca "
        "rakam tabloları soruldu. Sonra her hedefte 60 büyük soru (+ ve ×, ≤ 10^6) hesaplama açıkken.")
    say()
    say("| hedef | imza benzerliği (+ / ×) | karar | 60 soruda doğrulayıcı çağrısı | "
        "aktarılan dalların çalıştırılması | verilen yanlış | "
        "hesaplama kapalı 100 soru: doğru / yanlış / bilmiyorum |")
    say("|---|---|---|---|---|---|---|")
    for mode in ("aktarım", "zorla"):
        for target in (BIN, HEX, MOD):
            if mode == "zorla" and target != MOD:
                continue
            ver = RegionalVerifier(MathVerifier(), {BIN: MathVerifier(), HEX: MathVerifier(),
                                                   MOD: modular_verifier(7)})
            p = base_pipeline(BASES, ver)
            for op in "+*":
                discover(p, op, probes(11))
            reps = [transfer_methods(p.store, p.small_value, REGION, target, op,
                                     target_base=BASES[target], force=mode == "zorla") for op in "+*"]
            sims = " / ".join(f"{r.similarity:.2f}" for r in reps)
            decision = ("aktarıldı" if all(r.transferred for r in reps) else
                        "reddedildi: " + reps[0].reason.split(";")[1].strip() if ";" in reps[0].reason
                        else reps[0].reason)
            if mode == "zorla":
                decision = "zorla aktarıldı (imza kontrolü atlandı)"
            def truth(q: Question, mod: bool = target == MOD) -> int:
                v = q.args[0] + q.args[1] if q.op == "+" else q.args[0] * q.args[1]
                return v % 7 if mod else v
            c0 = ver.runs_in(target)
            rng = random.Random(3)
            wrong_given = 0
            for _ in range(60):
                q = Question(target, rng.choice("+*"), (rng.randint(BASES[target], 10**6),
                                                        rng.randint(BASES[target], 10**6)))
                a = p.solve(q)
                if a.value is not None and a.value != truth(q):
                    wrong_given += 1
            calls = ver.runs_in(target) - c0
            executions = sum(p.store.get(bid).evidence.n for r in reps for bid in r.created)
            states = sorted({p.store.get(bid).state.value for r in reps for bid in r.created})
            rq = random.Random(4)
            qs = [Question(target, rq.choice("+*"), (rq.randint(10**8, 10**9), rq.randint(10**8, 10**9)))
                  for _ in range(100)]
            ok, wrong, unknown = tally(offline(p), qs, truth)
            say(f"| {target.split('/')[1]}{' (zorla)' if mode == 'zorla' else ''} | {sims} | {decision} | "
                f"{calls} | {executions}{' (' + ', '.join(states) + ')' if states else ''} | "
                f"{wrong_given} | {ok} / {wrong} / {unknown} |")
    say()
    say("Karşılaştırma — aktarım olmadan, hedef bölgede 24 planlık sıfırdan keşif (40 deneme):")
    say()
    say("| hedef | işlem | ilk güvenilir plana kadar deneme (= doğrulayıcı çağrısı) | "
        "o ana kadar aday plan çalıştırması | 40 denemede toplam çalıştırma | bulunan planlar |")
    say("|---|---|---|---|---|---|")
    for target in (BIN, HEX):
        for op in "+*":
            p = base_pipeline({target: BASES[target]}, RegionalVerifier(MathVerifier(), {}))
            first = None
            total = 0
            found: tuple[str, ...] = ()
            for i, pr in enumerate(probes(21, 40, hi=10**6), 1):
                rep = discover(p, op, [pr], region=target, base=BASES[target])
                total += rep.trials
                found = tuple(c.plan.name for c in rep.found)
                if found and first is None:
                    first = (i, total)
            say(f"| {target.split('/')[1]} | {op} | {first[0] if first else '—'} | "
                f"{first[1] if first else '—'} | {total} | {', '.join(found) or '—'} |")
    say()


def main() -> None:
    say("# A3 üçüncü deney: koşul keşfi, soyutlama, yöntem icadı, aktarım")
    say()
    t = time.perf_counter()
    part_conditions()
    part_abstraction()
    part_invention()
    part_transfer()
    say(f"Toplam süre: {time.perf_counter() - t:.0f} sn.")
    (Path(__file__).parent / "sonuclar_a3_ileri.md").write_text("\n".join(OUT) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
