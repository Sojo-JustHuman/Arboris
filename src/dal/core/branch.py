"""Dal: sistemin tek bilgi birimi (tasarım belgesi, bölüm 5).

    Dal = bilgi + sınırlar + istisnalar + kanıt + durum + kaynak + sürüm

Aynı birim yönlendirme (sınırı tutmayan dal kapanır), doğrulama (kaynak ve
kanıt), unutmadan öğrenme (yeni bilgi = yeni dal) ve paylaşım (sürümlü,
kimlikli kayıt) için kullanılır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.boundary, core.evidence, core.ids, core.lifecycle
    Kullananlar: dal (kök), arayuz.dallar, core.birikim, core.gorunum, core.store, dil.sohbet,
        donanim.dal, dunya, interfaces, internet.kavram, invent.engine, katki, kod.kesif,
        kod.kollu, learn.transfer, math.seeds, pipeline.discovery, pipeline.learner,
        pipeline.merger, pipeline.pipeline
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from dal.core.boundary import Boundary, CheckResult
from dal.core.evidence import Evidence, Outcome
from dal.core.ids import ID_HEX_LEN, content_id, normalize
from dal.core.lifecycle import DEFAULT_CONFIG, LifecycleConfig, State, next_state

FORMAT_VERSION = 1

_REGION_RE = re.compile(r"^[^\W\d_][\w-]*(?:/[^\W\d_][\w-]*)*$")
_ID_RE = re.compile(rf"^[0-9a-f]{{{ID_HEX_LEN}}}$")


class BranchKind(StrEnum):
    OLGU = "olgu"  # tek bir somut sonuç: 5 + 8 = 13
    KALIP = "kalip"  # genel kural: x + 0 = x
    KURAL = "kural"  # başka dalların nasıl kullanılacağı
    SINIR = "sinir"  # bölge düzeyinde zorunlu koşul (ör. payda ≠ 0)
    BIRLESTIRME_KURALI = "birlestirme_kurali"  # komşulardan çıkarım ne zaman güvenli
    SOYUTLAMA = "soyutlama"  # çok sayıda olgudan çıkarılmış kalıp


class Provenance(StrEnum):
    TOHUM = "tohum"
    HESAPLANDI = "hesaplandi"
    BIRLESIM = "birlesim"
    AKTARILDI = "aktarildi"
    SOYUTLANDI = "soyutlandi"
    KESFEDILDI = "kesfedildi"
    PAKET = "paket"
    KULLANICI = "kullanici"  # sohbette kullanıcının öğrettiği bilgi


@dataclass(frozen=True, slots=True)
class OpenResult:
    open: bool
    reason: str | None = None


def _validate_knowledge(kind: BranchKind, k: Mapping[str, Any]) -> None:
    if kind is BranchKind.OLGU:
        missing = {"op", "args", "result"} - set(k)
        if missing:
            raise ValueError(f"olgu dalı şu alanları ister: {sorted(missing)}")
        if not isinstance(k["op"], str) or not k["op"]:
            raise ValueError("olgu.op boş olmayan metin olmalı")
        args = k["args"]
        if not isinstance(args, list) or not args:
            raise ValueError("olgu.args boş olmayan bir liste olmalı")
        for a in args:
            if isinstance(a, bool) or not isinstance(a, (int, float, str)):
                raise ValueError("olgu.args yalnızca sayı ya da metin içerebilir")


@dataclass(slots=True)
class Branch:
    id: str
    region: str
    kind: BranchKind
    knowledge: dict[str, Any]
    boundaries: list[Boundary] = field(default_factory=list)
    exceptions: list[Boundary] = field(default_factory=list)
    embedding: list[float] | None = None
    evidence: Evidence = field(default_factory=Evidence)
    state: State = State.ADAY
    provenance: Provenance = Provenance.HESAPLANDI
    source_ref: str | None = None
    depends_on: list[str] = field(default_factory=list)
    valid_in: dict[str, str] = field(default_factory=dict)
    version: int = FORMAT_VERSION
    signature: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)  # bilinmeyen alanlar korunur

    # --- oluşturma -----------------------------------------------------------
    @classmethod
    def create(
        cls,
        region: str,
        kind: BranchKind | str,
        knowledge: Mapping[str, Any],
        boundaries: Iterable[str | Boundary | Mapping[str, Any]] = (),
        *,
        state: State | None = None,
        provenance: Provenance | str = Provenance.HESAPLANDI,
        **kw: Any,
    ) -> Branch:
        kind = BranchKind(kind)
        provenance = Provenance(provenance)
        know: dict[str, Any] = normalize(dict(knowledge))
        bnds = [Boundary.parse(b) for b in boundaries]
        bid = content_id(region, kind.value, know, [b.canonical for b in bnds])
        if state is None:
            # Tohum dallar tanımdan gelir; doğrudan kullanılabilir ama kanıtla yine izlenir.
            state = State.ETKIN if provenance is Provenance.TOHUM else State.ADAY
        b = cls(id=bid, region=region, kind=kind, knowledge=know, boundaries=bnds,
                state=state, provenance=provenance, **kw)
        b.validate()
        return b

    def validate(self) -> None:
        if not _ID_RE.match(self.id):
            raise ValueError(f"geçersiz dal kimliği: {self.id!r}")
        if not _REGION_RE.match(self.region):
            raise ValueError(f"geçersiz bölge yolu: {self.region!r}")
        if self.version > FORMAT_VERSION:
            raise ValueError(f"dal bu sürümden yeni bir biçimde ({self.version})")
        _validate_knowledge(self.kind, self.knowledge)
        if self.embedding is not None and not all(isinstance(x, float) for x in self.embedding):
            raise ValueError("embedding ondalık sayılardan oluşmalı")
        for b in (*self.boundaries, *self.exceptions):
            b.validate()
        for dep in self.depends_on:
            if not _ID_RE.match(dep):
                raise ValueError(f"geçersiz bağımlılık kimliği: {dep!r}")

    # --- kullanım ---------------------------------------------------------------
    @property
    def symbolic(self) -> bool:
        """Okunabilir bir bilgi gövdesi var mı? Yalnızca vektör taşıyan dal kararlı olamaz."""
        return bool(self.knowledge)

    @property
    def confidence(self) -> float:
        return self.evidence.confidence

    def is_open(self, ctx: Mapping[str, object]) -> OpenResult:
        """Bu dal verilen bağlamda kullanılabilir mi? Sınırlar ve istisnalar sırayla denenir."""
        for b in self.boundaries:
            r: CheckResult = b.check(ctx)
            if not r.holds:
                return OpenResult(False, f"sınır tutmadı: {b.expr}" + (f" ({r.error})" if r.error else ""))
        for e in self.exceptions:
            r = e.check(ctx)
            if r.holds or r.error:
                return OpenResult(False, f"istisna: {e.expr}")
        return OpenResult(True)

    def record(self, outcome: Outcome, cfg: LifecycleConfig = DEFAULT_CONFIG,
               now: float | None = None) -> State:
        """Doğrulayıcının hükmünü kaydeder ve durumu kanıta göre günceller."""
        self.evidence.record(outcome, now)
        self.state = next_state(self.state, self.evidence, cfg, symbolic=self.symbolic)
        return self.state

    def refresh_state(self, cfg: LifecycleConfig = DEFAULT_CONFIG) -> State:
        self.state = next_state(self.state, self.evidence, cfg, symbolic=self.symbolic)
        return self.state

    # --- serileştirme -----------------------------------------------------------
    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {
            "id": self.id,
            "region": self.region,
            "kind": self.kind.value,
            "knowledge": self.knowledge,
            "boundaries": [b.to_dict() for b in self.boundaries],
            "exceptions": [b.to_dict() for b in self.exceptions],
            "evidence": self.evidence.to_dict(),
            "state": self.state.value,
            "provenance": self.provenance.value,
            "version": self.version,
        }
        optional = {
            "embedding": self.embedding,
            "source_ref": self.source_ref,
            "depends_on": self.depends_on or None,
            "valid_in": self.valid_in or None,
            "signature": self.signature,
        }
        d.update({k: v for k, v in optional.items() if v is not None})
        d.update(self.extra)
        return d

    @staticmethod
    def from_dict(d: Mapping[str, Any], *, validate: bool = True) -> Branch:
        """Sözlükten dal kurar.

        ``validate=False`` yalnızca deponun kendi yazdığı günlüğü okurken kullanılır;
        dışarıdan gelen her şey (paket, paylaşım) doğrulanarak okunmalıdır.
        """
        known = set(Branch.__dataclass_fields__) - {"extra"}
        b = Branch(
            id=d["id"],
            region=d["region"],
            kind=BranchKind(d["kind"]),
            knowledge=dict(d["knowledge"]),
            boundaries=[Boundary.from_dict(x) for x in d.get("boundaries", [])],
            exceptions=[Boundary.from_dict(x) for x in d.get("exceptions", [])],
            embedding=d.get("embedding"),
            evidence=Evidence.from_dict(d.get("evidence", {})),
            state=State(d.get("state", "aday")),
            provenance=Provenance(d.get("provenance", "hesaplandi")),
            source_ref=d.get("source_ref"),
            depends_on=list(d.get("depends_on", [])),
            valid_in=dict(d.get("valid_in", {})),
            version=int(d.get("version", 1)),
            signature=d.get("signature"),
            extra={k: v for k, v in d.items() if k not in known},
        )
        if validate:
            b.validate()
        return b
