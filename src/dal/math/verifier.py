"""Aritmetik doğrulayıcısı (tasarım belgesi, bölüm 11).

``run`` gerçek hesabı yapar ve maliyetini ölçer. Aritmetik işlemler çok ucuz
olduğu için, pahalı alanları (ispat adımı, simülasyon) temsil etmek üzere
işlem başına *bildirilmiş ek maliyet* tanımlanabilir. Bu ek maliyet yalnızca
muhasebeye girer, gerçekte beklenmez; deney raporlarında her zaman açıkça
belirtilir.

``read`` (okuyarak doğrulama) aritmetikte kalıp dallarıyla örtüşür ve şimdilik
boş döner; ispat ve yazılım doğrulayıcılarında dolacak.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.evidence, interfaces
    Kullananlar: dil.aciklama, dil.sohbet, dunya, katki, math
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable, Mapping
from typing import Any

from dal.core.evidence import Outcome
from dal.interfaces import Answer, Method, Question, TraceStep, Verdict

OPS = ("+", "-", "*", "/", "^")
EXACT_REL = 1e-9
APPROX_REL = 0.02
ZERO_ABS = 1e-12
APPROX_ABS = 1e-3


def compute(op: str, a: float, b: float) -> float | None:
    """Gerçek hesap. Tanımsız sonuç (sıfıra bölme, karmaşık sonuç, taşma) ``None``."""
    if op == "+":
        return a + b
    if op == "-":
        return a - b
    if op == "*":
        return a * b
    if op == "/":
        return None if b == 0 else a / b
    if op == "^":
        if a == 0 and b < 0:
            return None
        # Sonuç kayan noktaya sığmayacaksa hiç hesaplama: tam sayı üssü taşmaz ama 9^999999999
        # gibi bir soru dakikalarca sürer ve belleği doldurur; sonunda zaten tanımsız sayılır.
        if abs(a) > 1 and b > 0 and b * math.log10(abs(a)) > 308.5:
            return None
        try:
            r: float | complex = a**b
            if isinstance(r, complex) or not math.isfinite(r):
                return None
            return float(r)
        except (OverflowError, ZeroDivisionError):
            return None
    raise ValueError(f"bilinmeyen işlem: {op!r}")


BlackBox = Callable[[float, float], float | None]


class MathVerifier:
    """``extra_ops``: sistemin içini bilmediği *kara kutu* işlemler (ör. ``a # b``).

    Doğrulayıcı onları hesaplayabilir ama dallar formülü bilmez; soyutlama deneylerinde
    sistemin formülü olgulardan bulması beklenir.
    """

    def __init__(self, declared_cost_ns: float | Mapping[str, float] = 0.0,
                 extra_ops: Mapping[str, BlackBox] | None = None) -> None:
        self.extra: dict[str, BlackBox] = dict(extra_ops or {})
        ops = (*OPS, *self.extra)
        if isinstance(declared_cost_ns, Mapping):
            self.declared = {op: float(declared_cost_ns.get(op, 0.0)) for op in ops}
        else:
            self.declared = dict.fromkeys(ops, float(declared_cost_ns))
        self._cost_sum: dict[str, float] = dict.fromkeys(ops, 0.0)
        self._cost_n: dict[str, int] = dict.fromkeys(ops, 0)
        self.runs = 0

    @property
    def ops(self) -> tuple[str, ...]:
        return (*OPS, *self.extra)

    def _compute(self, op: str, a: float, b: float) -> float | None:
        f = self.extra.get(op)
        if f is None:
            return compute(op, a, b)
        try:
            return f(a, b)
        except (ArithmeticError, ValueError):
            return None

    def estimated_cost(self, op: str) -> float:
        """Bu işlemi gerçekten hesaplamanın ortalama maliyeti (ns): ölçülen + bildirilen."""
        n = self._cost_n.get(op, 0)
        measured = self._cost_sum[op] / n if n else 0.0
        return measured + self.declared.get(op, 0.0)

    def read(self, question: Question) -> Answer | None:
        return None

    def run(self, question: Question) -> Answer:
        a, b = question.args
        t = time.perf_counter_ns()
        value = self._compute(question.op, a, b)
        measured = time.perf_counter_ns() - t
        self._cost_sum[question.op] += measured
        self._cost_n[question.op] += 1
        self.runs += 1
        cost = measured + self.declared.get(question.op, 0.0)
        return Answer(question, value, Method.CALISTIRMA, exact=True, computed=True, cost_ns=cost,
                      trace=[TraceStep("çalıştırma", f"hesaplandı: {value!r}")])

    def compare(self, predicted: Any, actual: Any, question: Question) -> Verdict:
        return Verdict(judge(predicted, actual), 0.0)


def judge(predicted: Any, actual: Any) -> Outcome:
    if predicted is None or actual is None:
        return Outcome.KESIN if predicted is None and actual is None else Outcome.YANLIS
    err = abs(predicted - actual)
    scale = abs(actual)
    if scale < ZERO_ABS:
        if err <= ZERO_ABS:
            return Outcome.KESIN
        return Outcome.YAKLASIK if err <= APPROX_ABS else Outcome.YANLIS
    rel = err / scale
    if rel <= EXACT_REL:
        return Outcome.KESIN
    return Outcome.YAKLASIK if rel <= APPROX_REL else Outcome.YANLIS


def modular_verifier(m: int, declared_cost_ns: float = 0.0) -> MathVerifier:
    """Mod ``m`` aritmetiği: ``+`` ve ``*`` sonuçları ``m``'ye göre kalandır.

    Aktarım deneylerinde negatif kontroldür: tabloları onluk tablolara benzer görünür
    (değişmeli, 0 birim, 1 birim) ama konumlu gösterim ve elde burada anlamsızdır.
    """
    return MathVerifier(declared_cost_ns, extra_ops={
        "+": lambda a, b: (int(a) + int(b)) % m,
        "*": lambda a, b: (int(a) * int(b)) % m,
    })


class RegionalVerifier:
    """Bölgeye göre doğrulayıcı seçer: aynı işlem simgesi farklı bölgelerde farklı anlam taşır."""

    def __init__(self, default: MathVerifier, by_region: Mapping[str, MathVerifier]) -> None:
        self.default = default
        self.by_region = dict(by_region)
        self.declared = default.declared

    def _pick(self, question: Question) -> MathVerifier:
        return self.by_region.get(question.region, self.default)

    @property
    def runs(self) -> int:
        return self.default.runs + sum(v.runs for v in self.by_region.values())

    def runs_in(self, region: str) -> int:
        return self.by_region[region].runs if region in self.by_region else self.default.runs

    def estimated_cost(self, op: str) -> float:
        return self.default.estimated_cost(op)

    def read(self, question: Question) -> Answer | None:
        return self._pick(question).read(question)

    def run(self, question: Question) -> Answer:
        return self._pick(question).run(question)

    def compare(self, predicted: Any, actual: Any, question: Question) -> Verdict:
        return self._pick(question).compare(predicted, actual, question)
