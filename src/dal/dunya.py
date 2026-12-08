"""Dünya: alandan bağımsız doğrulayıcı arayüzü (simülasyon kapısının 3. koşulu).

Dal'ın çözüm hattı (``Pipeline``), icat makinesi (``invent``) ve bekçi hiçbir alana bağlı
olmamalı: aritmetik yalnızca bir dünyadır. Bir **dünya**, kuralları kodla tanımlanmış
işlemlerden oluşur:

* her **işlem** bir fonksiyondur (kaç girdisi olduğu ``derece``), tanımlı olduğu yer bir
  sınır ifadesiyle (``tanimli``, ör. ``"b != 0"``) yazılır;
* **eşitlik** ölçütü dünyaya özgüdür (aritmetikte göreli hata, uydurma bir dünyada birebir
  eşitlik);
* **örnek üretici**, deneme sorularını üretir (icat makinesi bunlarla sınar);
* **iddia deseni**, bu dünyada bir sonucun metinde nasıl yazıldığıdır ("a × b = c"); söz
  bekçisi cevaptaki iddiaları bununla bulur.

Bir dünya takılınca doğrulayıcısı (``DunyaDogrulayici``), sınır dalları ve tohumları çıkar;
``kur`` bunları bir çözüm hattına bağlar. Böylece simülasyondaki her mini dünya, aritmetikle
aynı makineden geçer: hafıza, kalıp, yöntem, icat, kanıt ve dalların yaşam döngüsü.

Sınırlar dalların sınır dilinde yazılır (``dal.core.expr``): değişkenler ``a, b, c, …`` ve
``a_tam, b_tam, …`` (tam sayı mı). Dil kasıtlı olarak küçüktür; dünya kuralının kendisi ise
sıradan Python kodudur, çünkü kuralı Dal değil dünya bilir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.branch, core.evidence, core.expr, core.store, interfaces, math.seeds,
        math.verifier, pipeline, pipeline.pipeline
    Kullananlar: onegitim.soz, pipeline.pipeline, simulasyon.deney1, simulasyon.dunyalar
"""

from __future__ import annotations

import random
import re
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from dal.core.branch import Branch, BranchKind, Provenance
from dal.core.evidence import Outcome
from dal.core.expr import EvalError, compile_expr
from dal.interfaces import Answer, Method, Question, TraceStep, Verdict

if TYPE_CHECKING:
    from dal.core.store import BranchStore
    from dal.pipeline.pipeline import Pipeline, PipelineConfig

#: Girdi adları: ilk girdi ``a``, ikinci ``b``… (sınır ifadelerinde ve kalıplarda bu adlar geçer)
ADLAR = "abcdefgh"


def baglam(args: Sequence[Any]) -> dict[str, object]:
    """Sınır ifadelerinin değerlendirildiği bağlam: ``a, b, …`` ve ``a_tam, b_tam, …``."""
    if len(args) > len(ADLAR):
        raise ValueError(f"en çok {len(ADLAR)} girdili işlem desteklenir")
    ctx: dict[str, object] = {}
    for ad, v in zip(ADLAR, args, strict=False):
        ctx[ad] = v
        ctx[f"{ad}_tam"] = tam_mi(v)
    return ctx


def tam_mi(x: object) -> bool:
    if isinstance(x, bool):
        return False
    if isinstance(x, int):
        return True
    return isinstance(x, float) and x.is_integer()


def birebir(tahmin: Any, gercek: Any) -> Outcome:
    """Varsayılan eşitlik: birebir aynı değer (uydurma dünyalarda yaklaşık sonuç yoktur)."""
    return Outcome.KESIN if tahmin == gercek else Outcome.YANLIS


@dataclass(frozen=True, slots=True)
class Islem:
    ad: str
    fn: Callable[..., Any]
    derece: int = 2
    tanimli: str = ""  # sınır ifadesi; boşsa her yerde tanımlı
    sinir_mesaji: str = ""
    maliyet_ns: float = 0.0  # bildirilmiş ek maliyet (pahalı alanları temsil etmek için)

    def __post_init__(self) -> None:
        if self.derece < 1 or self.derece > len(ADLAR):
            raise ValueError(f"{self.ad}: derece 1–{len(ADLAR)} olmalı")
        if self.tanimli:
            compile_expr(self.tanimli)  # sözdizimi hatası dünya kurulurken yakalansın


@dataclass(slots=True)
class Dunya:
    ad: str
    bolge: str
    islemler: Mapping[str, Islem]
    esitlik: Callable[[Any, Any], Outcome] = birebir
    ornek: Callable[[str, random.Random], tuple[Any, ...]] | None = None
    taban: int = 10
    tohumlar: Callable[[str], list[Branch]] | None = None  # bölgeye özgü ek tohum dalları
    iddia_deseni: re.Pattern[str] | None = None
    aciklama: str = ""

    def __post_init__(self) -> None:
        for ad, i in self.islemler.items():
            if ad != i.ad:
                raise ValueError(f"işlem adı uyuşmuyor: {ad!r} ≠ {i.ad!r}")

    @property
    def ops(self) -> tuple[str, ...]:
        return tuple(self.islemler)

    def dogrulayici(self) -> DunyaDogrulayici:
        return DunyaDogrulayici(self)

    def sinir_dallari(self) -> list[Branch]:
        """Her işlemin tanım sınırı bir ``sinir`` dalı olur: hat, sınır dışı soruyu hesaplamadan
        "tanımsız" diye cevaplar (aritmetikteki "payda sıfır olamaz" gibi)."""
        out = []
        for i in self.islemler.values():
            if i.tanimli:
                out.append(Branch.create(self.bolge, BranchKind.SINIR,
                                         {"op": i.ad, "message": i.sinir_mesaji or f"{i.ad} burada tanımsız"},
                                         [i.tanimli], provenance=Provenance.TOHUM))
        return out

    def ornek_uret(self, op: str, rng: random.Random) -> tuple[Any, ...]:
        if self.ornek is not None:
            return self.ornek(op, rng)
        t = self.taban
        return tuple(rng.randint(t, t**4) for _ in range(self.islemler[op].derece))


class DunyaDogrulayici:
    """Bir dünyanın doğrulayıcısı (``dal.interfaces.Verifier``). Her çağrının maliyetini ölçer."""

    def __init__(self, dunya: Dunya) -> None:
        self.dunya = dunya
        self.declared = {op: i.maliyet_ns for op, i in dunya.islemler.items()}
        self._cost_sum = dict.fromkeys(dunya.islemler, 0.0)
        self._cost_n = dict.fromkeys(dunya.islemler, 0)
        self.runs = 0

    @property
    def ops(self) -> tuple[str, ...]:
        return self.dunya.ops

    def estimated_cost(self, op: str) -> float:
        n = self._cost_n.get(op, 0)
        return (self._cost_sum[op] / n if n else 0.0) + self.declared.get(op, 0.0)

    def hesapla(self, op: str, args: Sequence[Any]) -> tuple[Any, str]:
        """(değer, açıklama). Sınır dışı ya da kural hata verirse değer ``None``."""
        i = self.dunya.islemler.get(op)
        if i is None:
            raise ValueError(f"{self.dunya.ad} dünyasında {op!r} işlemi yok")
        if len(args) != i.derece:
            raise ValueError(f"{op} {i.derece} girdi alır, {len(args)} verildi")
        if i.tanimli:
            try:
                ok = compile_expr(i.tanimli).evaluate_bool(baglam(args))
            except EvalError:
                ok = False
            if not ok:
                return None, f"sınır: {i.sinir_mesaji or i.tanimli}"
        try:
            return i.fn(*args), "hesaplandı"
        except (ArithmeticError, ValueError, TypeError):
            return None, "kural bu girdide tanımsız"

    def read(self, question: Question) -> Answer | None:
        return None

    def run(self, question: Question) -> Answer:
        t = time.perf_counter_ns()
        value, neden = self.hesapla(question.op, question.args)
        measured = time.perf_counter_ns() - t
        self._cost_sum[question.op] += measured
        self._cost_n[question.op] += 1
        self.runs += 1
        return Answer(question, value, Method.CALISTIRMA, exact=True, computed=True,
                      cost_ns=measured + self.declared.get(question.op, 0.0),
                      trace=[TraceStep("çalıştırma", f"{neden}: {value!r}")])

    def compare(self, predicted: Any, actual: Any, question: Question) -> Verdict:
        if predicted is None or actual is None:
            return Verdict(Outcome.KESIN if predicted is None and actual is None else Outcome.YANLIS, 0.0)
        return Verdict(self.dunya.esitlik(predicted, actual), 0.0)


@dataclass(slots=True)
class Kurulum:
    dunya: Dunya
    hat: Pipeline
    dogrulayici: DunyaDogrulayici
    tohum_sayisi: int = 0
    notlar: list[str] = field(default_factory=list)


def kur(dunya: Dunya, *, store: BranchStore | None = None, cfg: PipelineConfig | None = None) -> Kurulum:
    """Dünyayı bir çözüm hattına bağlar: sınır dalları ve tohumlar depoya, doğrulayıcı hatta."""
    from dal.core.store import BranchStore
    from dal.pipeline import Pipeline, PipelineConfig, TableRouter

    store = store if store is not None else BranchStore()
    tohum = [*dunya.sinir_dallari(), *(dunya.tohumlar(dunya.bolge) if dunya.tohumlar else [])]
    for b in tohum:
        store.ensure(b)
    dog = dunya.dogrulayici()
    hat = Pipeline(store, dog, TableRouter(dict.fromkeys(dunya.ops, dunya.bolge)),
                   cfg=cfg or PipelineConfig(cool_every=0))
    return Kurulum(dunya, hat, dog, len(tohum))


# ------------------------------------------------------------------ aritmetik: dünyalardan biri

#: "a op b = c" biçiminde bir aritmetik iddiası (sayılar Türkçe biçimde: 1.234,5)
ARITMETIK_IDDIA = re.compile(r"\d[\d.,]*\s*[-+×x*/÷^]\s*\d[\d.,]*\s*=\s*\d[\d.,]*")


def aritmetik() -> Dunya:
    """Dal'ın bildiği aritmetik, bir dünya olarak: ``MathVerifier`` ile birebir aynı cevapları verir."""
    from dal.math.seeds import _GUARDS, REGION, seed_branches
    from dal.math.verifier import OPS, compute, judge

    sinir = {op: (cond, msg) for op, msg, cond in _GUARDS}
    islemler = {}
    for op in OPS:
        cond, msg = sinir.get(op, ("", ""))
        islemler[op] = Islem(op, lambda a, b, _op=op: compute(_op, a, b), 2, cond, msg)
    return Dunya("aritmetik", REGION, islemler, esitlik=judge, tohumlar=seed_branches,
                 iddia_deseni=ARITMETIK_IDDIA, aciklama="dört işlem ve üs alma; gerçek sayılar")
