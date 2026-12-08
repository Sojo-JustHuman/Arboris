"""Sınırlar ve istisnalar (tasarım belgesi, bölüm 6).

* Sınır: dalın geçerli olması için mutlaka sağlanması gereken koşul.
  Tutmazsa dal bu soru için kapanır.
* İstisna: aynı dili kullanır ama anlamı terstir; tutarsa dal kapanır.

Değerlendirme hatası (eksik değişken, tür uyuşmazlığı) her zaman güvenli tarafa
yorumlanır: sınır "tutmuyor" sayılır, istisna "tutuyor" sayılır. İkisinde de
dal kapanır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.evidence, core.expr
    Kullananlar: dal (kök), core.branch
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from dal.core.evidence import Evidence
from dal.core.expr import EvalError, Expr, compile_expr


class BoundaryKind(StrEnum):
    KESIN = "kesin"  # ifade doğru/yanlış döndürür
    KADEMELI = "kademeli"  # ifade bir hata tahmini (sayı) döndürür; tolerans altındaysa tutar


class BoundarySource(StrEnum):
    TOHUM = "tohum"  # tanımdan gelir, güvenilir
    DENEYIM = "deneyim"  # sistem öğrendi; kendi kanıtını taşır


@dataclass(frozen=True, slots=True)
class CheckResult:
    holds: bool
    margin: float | None = None  # kademeli sınırda tolerans − değer
    error: str | None = None


@dataclass(slots=True)
class Boundary:
    expr: str
    kind: BoundaryKind = BoundaryKind.KESIN
    tolerance: float | None = None
    source: BoundarySource = BoundarySource.TOHUM
    evidence: Evidence | None = field(default=None)

    def __post_init__(self) -> None:
        self.validate()

    @property
    def compiled(self) -> Expr:
        return compile_expr(self.expr)

    def validate(self) -> None:
        self.compiled  # derleme hatası burada yükselir  # noqa: B018
        if self.kind is BoundaryKind.KADEMELI:
            if self.tolerance is None or self.tolerance < 0:
                raise ValueError("kademeli sınır negatif olmayan bir tolerans ister")
        elif self.tolerance is not None:
            raise ValueError("kesin sınır tolerans almaz")
        if self.source is BoundarySource.DENEYIM and self.evidence is None:
            self.evidence = Evidence()

    def check(self, ctx: Mapping[str, object]) -> CheckResult:
        try:
            if self.kind is BoundaryKind.KESIN:
                return CheckResult(self.compiled.evaluate_bool(ctx))
            assert self.tolerance is not None
            value = self.compiled.evaluate_number(ctx)
            return CheckResult(value <= self.tolerance, margin=self.tolerance - value)
        except EvalError as e:
            return CheckResult(False, error=str(e))

    @property
    def canonical(self) -> list[Any]:
        """Kimlik hesabına giren, biçimden bağımsız gösterim."""
        return [self.compiled.canonical, self.kind.value, self.tolerance]

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"expr": self.expr, "kind": self.kind.value, "source": self.source.value}
        if self.tolerance is not None:
            d["tolerance"] = self.tolerance
        if self.evidence is not None:
            d["evidence"] = self.evidence.to_dict()
        return d

    @staticmethod
    def from_dict(d: Mapping[str, Any]) -> Boundary:
        ev = d.get("evidence")
        return Boundary(
            expr=d["expr"],
            kind=BoundaryKind(d.get("kind", "kesin")),
            tolerance=d.get("tolerance"),
            source=BoundarySource(d.get("source", "tohum")),
            evidence=Evidence.from_dict(ev) if ev is not None else None,
        )

    @staticmethod
    def parse(item: str | Boundary | Mapping[str, Any]) -> Boundary:
        """Kolaylık: düz metin ifadeyi kesin, tohum kaynaklı sınıra çevirir."""
        if isinstance(item, Boundary):
            return item
        if isinstance(item, str):
            return Boundary(item)
        return Boundary.from_dict(item)
