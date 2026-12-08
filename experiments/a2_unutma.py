"""A2 kapı deneyi: sıralı öğrenmede unutma ve genelleme.

Görevler sırayla öğrenilir: toplama → çarpma → bölme. Her aşamadan sonra o ana
kadar görülen tüm görevler üç test setiyle ölçülür:

* görülen   : eğitimde hesaplanmış tam sayı çiftleri (ezber)
* ara değer : bir argümanı eğitim aralığında ama görülmemiş (x.5) olan çiftler
* dış değer : eğitim aralığının tamamen dışındaki çiftler (25–40)

Karşılaştırılanlar:

* Dal      : test sırasında doğrulayıcı kapalı. Dallar cevap veremezse
             "bilmiyorum" der (tahmin etmez). Kapsam ve doğruluk ayrı raporlanır.
* YSA-sıralı: küçük bir sinir ağı, her görevde yalnızca o görevin verisiyle
             eğitilir (klasik sürekli öğrenme; unutmaya açık).
* YSA-tekrar: aynı ağ, her aşamada o ana kadarki tüm verilerle yeniden eğitilir
             (geçmişi saklayan, unutmayan bir üst sınır).

Doğruluk ölçütü herkes için aynı: göreli hata ≤ %2 (YSA kesin sonuç üretemez).
Dal'ın kesin cevap oranı ayrıca verilir.

Çalıştır:  python experiments/a2_unutma.py
"""

from __future__ import annotations

import itertools
import random
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dal import BranchKind, BranchStore, Outcome
from dal.interfaces import Method, Question
from dal.math import REGION, MathVerifier, seed_arithmetic
from dal.math.verifier import OPS, compute, judge
from dal.pipeline import Pipeline, PipelineConfig, TableRouter

TASKS = ["+", "*", "/"]
SEED = 0
Pair = tuple[float, float]


# ----------------------------------------------------------------- veri setleri
@dataclass
class TaskData:
    op: str
    train: list[Pair]
    probes: list[Pair]
    tests: dict[str, list[Pair]]


def make_task(op: str, rng: random.Random) -> TaskData:
    grid = [(float(a), float(b)) for a in range(0, 21) for b in range(1, 21)]
    half = [x + 0.5 for x in range(0, 20)]
    ints = [float(x) for x in range(1, 21)]
    probe_pool = [(a, b) for a in ints for b in half] + [(a, b) for a in half for b in ints]
    rng.shuffle(probe_pool)
    probes, rest = probe_pool[:40], probe_pool[40:]
    interp = rest[:100]
    extrap = [(float(rng.randint(25, 40)), float(rng.randint(25, 40))) for _ in range(100)]
    return TaskData(op, grid, probes, {
        "görülen": rng.sample(grid, 100),
        "ara değer": interp,
        "dış değer": extrap,
    })


def correct(pred: float | None, op: str, a: float, b: float) -> bool:
    return judge(pred, compute(op, a, b)) in (Outcome.KESIN, Outcome.YAKLASIK)


# ---------------------------------------------------------------- sinir ağı
class MLP:
    """5 → 64 → 64 → 1, tanh, Adam. Girdi: a/20, b/20, işlem one-hot."""

    def __init__(self, seed: int) -> None:
        g = np.random.default_rng(seed)
        sizes = [5, 64, 64, 1]
        self.W = [g.normal(0, np.sqrt(1 / i), (i, o)) for i, o in itertools.pairwise(sizes)]
        self.b = [np.zeros(o) for o in sizes[1:]]
        self.m = [np.zeros_like(p) for p in self.W + self.b]
        self.v = [np.zeros_like(p) for p in self.W + self.b]
        self.t = 0

    SCALE: ClassVar[dict[str, float]] = {"+": 40.0, "*": 400.0, "/": 20.0}

    @staticmethod
    def features(op: str, pairs: list[Pair]) -> np.ndarray:
        x = np.zeros((len(pairs), 5))
        x[:, 0] = [a / 20 for a, _ in pairs]
        x[:, 1] = [b / 20 for _, b in pairs]
        x[:, 2 + TASKS.index(op)] = 1.0
        return x

    def forward(self, x: np.ndarray) -> tuple[np.ndarray, list[np.ndarray]]:
        acts = [x]
        for i, (w, b) in enumerate(zip(self.W, self.b, strict=False)):
            z = acts[-1] @ w + b
            acts.append(np.tanh(z) if i < len(self.W) - 1 else z)
        return acts[-1], acts

    def fit(self, data: list[tuple[str, list[Pair]]], steps: int = 4000, lr: float = 3e-3) -> None:
        xs, ys = [], []
        for op, pairs in data:
            xs.append(self.features(op, pairs))
            ys.append(np.array([[compute(op, a, b) / self.SCALE[op]] for a, b in pairs]))
        x, y = np.vstack(xs), np.vstack(ys)
        for _ in range(steps):
            out, acts = self.forward(x)
            grad = 2 * (out - y) / len(x)
            gw, gb = [], []
            for i in reversed(range(len(self.W))):
                gw.insert(0, acts[i].T @ grad)
                gb.insert(0, grad.sum(0))
                if i:
                    grad = (grad @ self.W[i].T) * (1 - acts[i] ** 2)
            self.t += 1
            for j, (p, g) in enumerate(zip(self.W + self.b, gw + gb, strict=False)):
                self.m[j] = 0.9 * self.m[j] + 0.1 * g
                self.v[j] = 0.999 * self.v[j] + 0.001 * g * g
                mh = self.m[j] / (1 - 0.9**self.t)
                vh = self.v[j] / (1 - 0.999**self.t)
                p -= lr * mh / (np.sqrt(vh) + 1e-8)

    def predict(self, op: str, pairs: list[Pair]) -> list[float]:
        out, _ = self.forward(self.features(op, pairs))
        return [float(v) * self.SCALE[op] for v in out[:, 0]]


def nn_accuracy(net: MLP, op: str, pairs: list[Pair]) -> float:
    preds = net.predict(op, pairs)
    return float(np.mean([correct(p, op, a, b) for p, (a, b) in zip(preds, pairs, strict=True)]))


# ---------------------------------------------------------------------- Dal
@dataclass
class DalScore:
    coverage: float
    acc_answered: float
    acc_overall: float
    exact_share: float


def dal_eval(store: BranchStore, op: str, pairs: list[Pair]) -> DalScore:
    p = Pipeline(store, MathVerifier(), TableRouter(dict.fromkeys(OPS, REGION)),
                 cfg=PipelineConfig(allow_compute=False, learn=False))
    answered = ok = exact = 0
    for a, b in pairs:
        r = p.solve(Question("", op, (a, b)))
        if r.method is Method.BILMIYORUM:
            continue
        answered += 1
        if correct(r.value, op, a, b):
            ok += 1
            exact += judge(r.value, compute(op, a, b)) is Outcome.KESIN
    n = len(pairs)
    return DalScore(answered / n, ok / answered if answered else float("nan"), ok / n,
                    exact / ok if ok else float("nan"))


# ------------------------------------------------------------------- deney
def main() -> None:
    rng = random.Random(SEED)
    tasks = [make_task(op, rng) for op in TASKS]

    store = BranchStore()
    seed_arithmetic(store)
    verifier = MathVerifier()
    learn = Pipeline(store, verifier, TableRouter(dict.fromkeys(OPS, REGION)),
                     cfg=PipelineConfig(cool_every=0, seed=SEED))
    seq, rep = MLP(SEED), MLP(SEED)

    lines = ["# A2 kapı deneyi: sıralı öğrenmede unutma ve genelleme", "",
             "Doğruluk ölçütü: göreli hata ≤ %2. Dal test sırasında doğrulayıcıyı kullanamaz; "
             "cevap veremediğinde \"bilmiyorum\" der. *Kapsam* = cevap verilen oran, "
             "*doğruluk (genel)* = bilmiyorum'lar yanlış sayılarak.", ""]
    history: dict[tuple[str, str], list[float]] = {}

    for stage, task in enumerate(tasks, 1):
        runs0, q0 = verifier.runs, learn.answers
        for a, b in task.train + task.probes:
            learn.solve(Question("", task.op, (a, b)))
        probe_runs = verifier.runs - runs0
        seq.fit([(task.op, task.train)])
        rep_net = MLP(SEED)
        rep_net.fit([(t.op, t.train) for t in tasks[:stage]])
        rep = rep_net

        lines += [f"## Aşama {stage}: '{task.op}' öğrenildi "
                  f"({learn.answers - q0} soru, {probe_runs} gerçek hesap)", "",
                  "| Görev | Test | YSA-sıralı | YSA-tekrar | Dal kapsam | Dal doğruluk (cevaplananlar) "
                  "| Dal doğruluk (genel) | Dal kesin oranı |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- |"]
        for t in tasks[:stage]:
            for name, pairs in t.tests.items():
                s_acc, r_acc = nn_accuracy(seq, t.op, pairs), nn_accuracy(rep, t.op, pairs)
                d = dal_eval(store, t.op, pairs)
                history.setdefault((t.op, name), []).append(d.acc_overall)
                lines.append(
                    f"| {t.op} | {name} | {s_acc:.0%} | {r_acc:.0%} | {d.coverage:.0%} | "
                    f"{'—' if d.acc_answered != d.acc_answered else f'{d.acc_answered:.0%}'} | "
                    f"{d.acc_overall:.0%} | "
                    f"{'—' if d.exact_share != d.exact_share else f'{d.exact_share:.0%}'} |")
        lines.append("")

    forgot = {k: v for k, v in history.items() if len(v) > 1 and min(v[1:]) < v[0]}
    lines += ["## Unutma kontrolü", "",
              "Dal'ın ilk ölçümden sonra herhangi bir görev/test setinde doğruluğu düştü mü: "
              + ("**hayır, hiçbir düşüş yok.**" if not forgot else f"evet: {forgot}"), ""]
    rules = store.of_kind(REGION, BranchKind.BIRLESTIRME_KURALI)
    lines += ["## Öğrenilen birleştirme kuralları", "",
              "| İşlem | Eksen | Durum | Kesin | Yaklaşık | Yanlış |",
              "| --- | --- | --- | --- | --- | --- |"]
    for r in sorted(rules, key=lambda r: (r.knowledge["op"], r.knowledge["axis"])):
        e = r.evidence
        lines.append(f"| {r.knowledge['op']} | {r.knowledge['axis']} | {r.state.value} | "
                     f"{e.exact} | {e.approx} | {e.wrong} |")
    out = Path(__file__).parent / "sonuclar_a2.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
