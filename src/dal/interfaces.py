"""Modül sözleşmeleri (tasarım belgesi, bölüm 4 ve 8).

A1 yalnızca dal çekirdeğini (veri modeli + depo) uygular. Çözüm hattının diğer
modülleri A2'de yazılacak; burada onların uyması gereken arayüzler sabitlenir.
Bir modülün iç yapısı değişebilir, bu sözleşmeler değişmeden kalmalıdır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.branch, core.evidence, core.store
    Kullananlar: dil.aciklama, dil.sohbet, dunya, invent.engine, math.verifier,
        pipeline.discovery, pipeline.learner, pipeline.merger, pipeline.pipeline,
        pipeline.router, simulasyon.deney1
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Protocol, runtime_checkable

from dal.core.branch import Branch
from dal.core.evidence import Outcome
from dal.core.store import BranchStore


class Method(StrEnum):
    """Cevabın çözüm hattının hangi adımından çıktığı (bölüm 8)."""

    SINIR = "sinir"  # zorunlu sınır ihlali → tanımsız, hesap yok
    HAFIZA = "hafiza"
    KALIP = "kalip"
    YONTEM = "yontem"  # bir yöntem dalı soruyu bilinen küçük olgulara indirdi
    BIRLESIM = "birlesim"
    OKUMA = "okuma"  # okuyarak doğrulama
    CALISTIRMA = "calistirma"  # korumalı ortamda gerçek hesap
    BILMIYORUM = "bilmiyorum"  # hesaplama kapalıyken dallarla cevaplanamadı (KWIK: ⊥)


@dataclass(frozen=True, slots=True)
class Question:
    region: str
    op: str
    args: tuple[Any, ...]
    context: Mapping[str, object] = field(default_factory=dict)
    want_exact: bool = True


@dataclass(frozen=True, slots=True)
class TraceStep:
    step: str
    detail: str
    branch_ids: tuple[str, ...] = ()


@dataclass(slots=True)
class Answer:
    question: Question
    value: Any
    method: Method
    exact: bool = True
    computed: bool = False
    cost_ns: float = 0.0
    trace: list[TraceStep] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class Verdict:
    outcome: Outcome
    cost_ns: float


@dataclass(frozen=True, slots=True)
class MergeProposal:
    value: Any
    method: str  # "dogrusal", "parcalara_ayirma", "ters_islem", "analoji"
    sources: tuple[str, ...]  # kullanılan dalların kimlikleri
    rule_id: str  # izin veren birleştirme kural dalı


@runtime_checkable
class Router(Protocol):
    """Kapılama: soruya göre açık kalacak bölgeleri seçer, arama yapmaz (bölüm 7)."""

    def select(self, question: Question, k: int = 2) -> Sequence[str]: ...


@runtime_checkable
class Verifier(Protocol):
    """Bir alanın doğrulayıcısı (bölüm 11). Her işlem maliyetini bildirir."""

    def read(self, question: Question) -> Answer | None: ...

    def run(self, question: Question) -> Answer: ...

    def compare(self, predicted: Any, actual: Any, question: Question) -> Verdict: ...


@runtime_checkable
class Merger(Protocol):
    """Komşu dallardan çıkarım önerir; kararı kural dalı verir (bölüm 9)."""

    def propose(self, store: BranchStore, question: Question) -> MergeProposal | None: ...


@runtime_checkable
class Learner(Protocol):
    """Kanıtı işler, aday dal önerir, çelişki çözer (bölüm 10, 12, 13)."""

    def observe(self, store: BranchStore, answer: Answer, verdict: Verdict | None) -> None: ...

    def propose(self, store: BranchStore, answer: Answer) -> Sequence[Branch]: ...


@runtime_checkable
class Pipeline(Protocol):
    """Yedi adımlı çözüm hattı (bölüm 8)."""

    def solve(self, question: Question) -> Answer: ...
