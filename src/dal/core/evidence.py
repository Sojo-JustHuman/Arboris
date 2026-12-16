"""Kanıt sayaçları ve onlardan türetilen güven (tasarım belgesi, bölüm 5, 10, 13).

Güven hiçbir zaman elle yazılmaz; her zaman bu sayaçlardan yeniden hesaplanır.
Böylece paylaşılan bir dalın güveni elle şişirilemez: alıcı taraf sayaçları
kendi doğrulamasıyla yeniden üretir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: dal (kök), core.birikim, core.boundary, core.branch, core.lifecycle,
        core.store, dil.sohbet, donanim.dal, dunya, interfaces, internet.kavram, kod.kesif,
        kod.kollu, math.verifier, pipeline.learner, pipeline.pipeline
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any


class Outcome(StrEnum):
    """Bir dalın bir kullanımında doğrulayıcının verdiği hüküm."""

    KESIN = "kesin"
    YAKLASIK = "yaklasik"
    YANLIS = "yanlis"


def _wilson(successes: float, n: float, z: float) -> tuple[float, float]:
    """Wilson skor aralığı. n = 0 ise tam belirsizlik: (0, 1)."""
    if n <= 0:
        return 0.0, 1.0
    p = successes / n
    z2 = z * z
    denom = 1 + z2 / n
    center = p + z2 / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))
    return max(0.0, (center - half) / denom), min(1.0, (center + half) / denom)


@dataclass(slots=True)
class Evidence:
    exact: int = 0
    approx: int = 0
    wrong: int = 0
    uses: int = 0
    last_seen: float | None = None
    match_cost_ns: float = 0.0
    saved_cost_ns: float = 0.0

    # --- kayıt -------------------------------------------------------------
    def record(self, outcome: Outcome, now: float | None = None) -> None:
        if outcome is Outcome.KESIN:
            self.exact += 1
        elif outcome is Outcome.YAKLASIK:
            self.approx += 1
        else:
            self.wrong += 1
        if now is not None:
            self.last_seen = now

    def record_use(self, match_cost_ns: float, saved_cost_ns: float, now: float | None = None) -> None:
        """Dal bir soruyu cevaplamak için denendi: eşleştirme maliyeti ve kazanılan hesap."""
        if match_cost_ns < 0 or saved_cost_ns < 0:
            raise ValueError("maliyetler negatif olamaz")
        self.uses += 1
        self.match_cost_ns += match_cost_ns
        self.saved_cost_ns += saved_cost_ns
        if now is not None:
            self.last_seen = now

    def merge(self, other: Evidence) -> Evidence:
        """İki bağımsız kanıt kaynağını birleştirir (ör. farklı makinelerden)."""
        seen = [t for t in (self.last_seen, other.last_seen) if t is not None]
        return Evidence(
            exact=self.exact + other.exact,
            approx=self.approx + other.approx,
            wrong=self.wrong + other.wrong,
            uses=self.uses + other.uses,
            last_seen=max(seen) if seen else None,
            match_cost_ns=self.match_cost_ns + other.match_cost_ns,
            saved_cost_ns=self.saved_cost_ns + other.saved_cost_ns,
        )

    # --- türetilmiş değerler --------------------------------------------------
    @property
    def n(self) -> int:
        """Doğrulanmış deneme sayısı."""
        return self.exact + self.approx + self.wrong

    @property
    def successes(self) -> int:
        return self.exact + self.approx

    @property
    def mean_success(self) -> float:
        """Laplace düzeltmeli başarı oranı; hiç kanıt yokken 0.5."""
        return (self.successes + 1) / (self.n + 2)

    def interval(self, z: float = 1.96) -> tuple[float, float]:
        """Başarı oranı için Wilson aralığı (alt, üst)."""
        return _wilson(self.successes, self.n, z)

    @property
    def exactness(self) -> float:
        """Başarılı sonuçların ne kadarı kesin? Kanıt yoksa 0."""
        return self.exact / self.successes if self.successes else 0.0

    @property
    def confidence(self) -> float:
        """−1 (kesin yanlış) ile +1 (kesin doğru) arası güven; kanıt yokken 0."""
        return 2.0 * self.mean_success - 1.0

    @property
    def net_utility_ns(self) -> float:
        """Kazandırılan hesap − eşleştirme maliyeti. Negatifse dal sistemi yavaşlatıyor."""
        return self.saved_cost_ns - self.match_cost_ns

    # --- serileştirme ---------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @staticmethod
    def from_dict(d: dict[str, Any]) -> Evidence:
        return Evidence(**{k: d[k] for k in Evidence.__dataclass_fields__ if k in d})
