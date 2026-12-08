"""A3 dördüncü deneyi: yapı taşlarını sistemin kendisinin icat etmesi.

Önceki deneylerde sistem 24 *elle yazılmış* plan arasından seçim yapıyordu. Burada hazır plan,
verilen yöntem, elde ya da ödünç kavramı yoktur. Verilen yalnızca:

* işaretli tek basamaklı toplama tablosu (−9 … 9), 0–9 çıkarma ve çarpma tabloları (olgular);
* sayının rakam gösterimi (``lo``/``hi``: son rakam ve geri kalan);
* genel liste işlemleri: zip, outer, shift, map, fold, scan.

Bölüm 1 — İcat (onluk taban): uyanma–uyku döngüsü; hangi işlemin önce çözüleceği verilmez.
Bölüm 2 — Kütüphane kapalıyken aynı arama (parçaların gerekli olup olmadığı).
Bölüm 3 — Hesaplama kapalıyken 12 basamaklı sorular.
Bölüm 4 — Aynı dil, başka tabanlar (ikili, on altılık) ve negatif kontrol (mod 7), sıfırdan.

Çalıştır:  python experiments/a3_icat.py
"""

from __future__ import annotations

import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dal import BranchKind, BranchStore
from dal.interfaces import Method, Question
from dal.invent import InventReport, invent
from dal.math import REGION, MathVerifier, seed_arithmetic
from dal.math.verifier import OPS, RegionalVerifier, modular_verifier
from dal.pipeline import Pipeline, PipelineConfig, TableRouter

OUT: list[str] = []
BIN, HEX, MOD = "matematik/ikili", "matematik/onaltilik", "matematik/mod7"


def say(line: str = "") -> None:
    print(line)
    OUT.append(line)


def world(region: str, base: int, verifier) -> Pipeline:  # type: ignore[no-untyped-def]
    store = BranchStore()
    seed_arithmetic(store, region)
    p = Pipeline(store, verifier, TableRouter(dict.fromkeys(OPS, REGION)), cfg=PipelineConfig(cool_every=0))
    for a in range(-(base - 1), base):
        for b in range(-(base - 1), base):
            p.solve(Question(region, "+", (a, b)))
    for op in "-*/":
        for a in range(base):
            for b in range(base):
                p.solve(Question(region, op, (a, b)))
    return p


def probe_for(base: int):  # type: ignore[no-untyped-def]
    def probe(op: str, r: random.Random) -> tuple[int, int]:
        if op == "/":  # cevap rakamlarla yazılabilsin diye tam bölünen sorular
            b = r.randint(2, base**2)
            return b * r.randint(base, base**3), b
        return r.randint(base, base**4), r.randint(base, base**4)
    return probe


def rounds_table(rep: InventReport) -> None:
    say("| tur | işlem | sonuç | doğrulayıcı çağrısı | karşı örnek | denenen program |")
    say("|---|---|---|---|---|---|")
    for i, reports in enumerate(rep.rounds, 1):
        for r in reports:
            status = "bulundu" if r.program is not None else "bulunamadı"
            say(f"| {i} | {r.op} | {status} | {r.oracle_calls} | {len(r.counterexamples)} | {r.tried} |")
    say()


def part_invent() -> Pipeline:
    say("## 1. İcat: onluk taban")
    say()
    p = world(REGION, 10, MathVerifier())
    t0 = time.perf_counter()
    rep = invent(p, "+-*/", region=REGION, probe=probe_for(10))
    say(f"Arka uç: {rep.backend}. Adım ifadesi evreni: {rep.step_space} farklı ifade "
        f"({rep.step_space_seconds:.2f} sn). "
        f"Toplam süre {time.perf_counter() - t0:.1f} sn, {rep.oracle_calls} doğrulayıcı çağrısı.")
    say()
    rounds_table(rep)
    say("Bulunan programlar ve icat edilen parçalar:")
    say()
    say("```")
    for line in rep.text(p.store, REGION):
        say(line)
    say("```")
    say()
    return p


def part_ablation() -> None:
    say("## 2. Kütüphane kapalı")
    say()
    say("Aynı arama, ama çözülen işlerden parça çıkarılmıyor (her iş yalnızca temel dille).")
    say()
    p = world(REGION, 10, MathVerifier())
    rep = invent(p, "+-*/", region=REGION, probe=probe_for(10), use_lib=False)
    rounds_table(rep)
    say("Bulunan: " + (", ".join(sorted(rep.programs)) or "—"))
    say()


def accuracy(p: Pipeline, region: str, base: int, truth, ops: str = "+-*/") -> None:  # type: ignore[no-untyped-def]
    off = Pipeline(p.store, p.verifier, p.router, cfg=PipelineConfig(allow_compute=False, learn=False))
    rng = random.Random(11)
    say("| soru türü | doğru | yanlış | bilmiyorum |")
    say("|---|---|---|---|")
    kinds = []
    for op in ops:
        kinds.append((op, False))
        if op == "-":
            kinds.append((op, True))
    for op, swap in kinds:
        ok = wrong = unknown = 0
        for _ in range(100):
            a, b = rng.randint(base**11, base**12), rng.randint(base**11, base**12)
            if op == "-":
                a, b = (min(a, b), max(a, b)) if swap else (max(a, b), min(a, b))
            if op == "/":
                b = rng.randint(2, base**3)
                a = b * rng.randint(base**8, base**9)
            ans = off.solve(Question(region, op, (a, b)))
            if ans.method is Method.BILMIYORUM or ans.value is None:
                unknown += 1
            elif ans.value == truth(op, a, b):
                ok += 1
            else:
                wrong += 1
        label = {"+": "toplama", "-": "çıkarma (a ≥ b)", "*": "çarpma", "/": "bölme (tam bölünen)"}[op]
        if swap:
            label = "çıkarma (a < b, cevap negatif)"
        say(f"| {label} | {ok} | {wrong} | {unknown} |")
    say()


def plain(op: str, a: int, b: int) -> float:
    return {"+": a + b, "-": a - b, "*": a * b, "/": a / b}[op]


def part_offline(p: Pipeline) -> None:
    say("## 3. Hesaplama kapalı: 12 basamaklı sorular")
    say()
    say("Bulunan programlar önce 30 sıradan soruda (hesaplama açık) dal olarak sınandı.")
    say()
    rng = random.Random(9)
    for _ in range(30):
        op = rng.choice("+-*")
        a, b = sorted((rng.randint(10, 10**6), rng.randint(10, 10**6)), reverse=True)
        p.solve(Question(REGION, op, (a, b)))
    states = [(r.knowledge["op"], r.state.value, r.evidence.exact, r.evidence.wrong)
              for r in p.store.of_kind(REGION, BranchKind.KURAL) if r.knowledge.get("rule") == "program"]
    say("Program dalları: " + "; ".join(f"{op} {st} ({ex} kesin, {wr} yanlış)"
                                         for op, st, ex, wr in sorted(states)))
    say()
    accuracy(p, REGION, 10, plain)


def part_bases() -> None:
    say("## 4. Aynı dil, başka bölgeler (sıfırdan, aktarım yok)")
    say()
    say("Mod 7 doğrulayıcısı yalnızca + ve × işlemlerini mod 7'ye çevirir; çıkarma orada sıradan "
        "çıkarmadır (7 tabanında yazılmış).")
    say()
    say("| bölge | bulunan | doğrulayıcı çağrısı | süre | "
        "hesap kapalı 12 basamaklı +, −, ×: doğru / yanlış / bilmiyorum |")
    say("|---|---|---|---|---|")
    regions = ((BIN, 2, MathVerifier()), (HEX, 16, MathVerifier()), (MOD, 7, modular_verifier(7)))
    for region, base, ver in regions:
        rv = RegionalVerifier(MathVerifier(), {region: ver})
        p = world(region, base, rv)
        t0 = time.perf_counter()
        rep = invent(p, "+-*", region=region, base=base, probe=probe_for(base))
        secs = time.perf_counter() - t0
        rt = random.Random(9)
        for _ in range(30):  # dal olarak sınanma (hesaplama açık)
            op = rt.choice("+-*")
            a, b = sorted((rt.randint(base, base**5), rt.randint(base, base**5)), reverse=True)
            p.solve(Question(region, op, (a, b)))

        def truth(op: str, a: int, b: int, mod: bool = region == MOD) -> int:
            v = int(plain(op, a, b))
            return v % 7 if mod and op in "+*" else v  # mod 7'de çıkarma sıradan çıkarmadır

        off = Pipeline(p.store, rv, p.router, cfg=PipelineConfig(allow_compute=False, learn=False))
        rng = random.Random(5)
        ok = wrong = unknown = 0
        for _ in range(60):
            op = rng.choice("+-*")
            a, b = sorted((rng.randint(base**11, base**12), rng.randint(base**11, base**12)), reverse=True)
            ans = off.solve(Question(region, op, (a, b)))
            if ans.method is Method.BILMIYORUM or ans.value is None:
                unknown += 1
            elif ans.value == truth(op, a, b):
                ok += 1
            else:
                wrong += 1
        say(f"| {region.split('/')[1]} | {', '.join(sorted(rep.programs)) or '—'} | {rep.oracle_calls} | "
            f"{secs:.1f} sn | {ok} / {wrong} / {unknown} |")
    say()


def main() -> None:
    say("# A3 dördüncü deney: yapı taşlarının icadı")
    say()
    t = time.perf_counter()
    p = part_invent()
    part_ablation()
    part_offline(p)
    part_bases()
    say(f"Toplam süre: {time.perf_counter() - t:.0f} sn.")
    (Path(__file__).parent / "sonuclar_a3_icat.md").write_text("\n".join(OUT) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
