"""İcat döngüsü: işleri dene, çözülenlerden parça çıkar, kalanları yeni parçalarla yeniden dene.

Uyanma: her çözülmemiş işlem için ``learn_op`` (örnek → program → yeni sorularda sına →
karşı örnek → tekrar). Uyku: çözülen programlardan kütüphane parçaları çıkarılır. Bir turda
yeni bir şey çözülmezse döngü durur. Hangi işin önce çözüleceği verilmez; zor iş, gereken
parça icat edilene kadar bekler.

Her şey dal olarak yazılır:

* kütüphane parçası → ``soyutlama`` dalı (kökeni ``kesfedildi``), bilgisi gövde programı;
* işlem programı → ``kural`` dalı (``rule = "program"``), **aday** doğar ve boru hattında
  diğer yöntemler gibi denemelerle güven kazanır;
* program → kullandığı parçalar bağımlılık olarak kaydedilir: bir parça bozulursa ona dayanan
  her program şüpheli olur (A3'ün bağımlılık takibi).

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.birikim, core.branch, core.gorunum, core.lifecycle, interfaces,
        invent.dsl, invent.search, pipeline.pipeline
    Kullananlar: invent, pipeline.pipeline
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from dal.core.birikim import Parca, depodaki_parcalar, parca_dali
from dal.core.branch import Branch, BranchKind, Provenance
from dal.core.lifecycle import State
from dal.interfaces import Question
from dal.invent.dsl import LibFn, Program, lib_refs, program_text
from dal.invent.search import LearnReport, extract, learn_op, make_space, table_from

if TYPE_CHECKING:
    from dal.pipeline.pipeline import Pipeline

PROGRAM_RULE = "program"


#: birikim çekirdeğinde bu alanın adı (parçalar yine aritmetik bölgesinde durur)
ALAN = "aritmetik"


def library(store: Any, region: str) -> dict[str, LibFn]:
    """Bölgenin kullanılabilir kütüphane parçaları (yasaklı ve arşivlenmiş olanlar hariç).
    Saklama biçimi birikim çekirdeğinindir (``dal.core.birikim``); her alanla aynı."""
    return {p.kimlik: LibFn(p.kimlik, p.ad, p.parametreler, p.govde, p.kaynak)
            for p in depodaki_parcalar(store, region, ALAN)}


@dataclass(slots=True)
class InventReport:
    rounds: list[list[LearnReport]] = field(default_factory=list)
    programs: dict[str, str] = field(default_factory=dict)  # işlem → kural dalı kimliği
    parts: list[str] = field(default_factory=list)  # kütüphane dalı kimlikleri
    oracle_calls: int = 0
    step_space: int = 0
    step_space_seconds: float = 0.0
    backend: str = ""
    seconds: float = 0.0

    def text(self, store: Any, region: str, kutuphane: str | None = None) -> list[str]:
        lib = library(store, kutuphane or region)
        lines = []
        for op, bid in self.programs.items():
            lines.append(f"{op}: {program_text(store.get(bid).knowledge['program'], lib)}")
        for pid in self.parts:
            f = lib.get(pid)
            if f is not None:
                lines.append(f"{f.name}({', '.join(f.params)}) = {program_text(f.body, lib)}  [{f.origin}]")
        return lines


def invent(pipeline: Pipeline, ops: str, *, region: str, base: int = 10,
           probe: Callable[[str, random.Random], tuple[int, int]] | None = None,
           seed: int = 0, max_rounds: int = 4, use_lib: bool = True,
           n_valid: int = 40, deadline_s: float = 120.0, max_size: int = 7,
           max_tried: int | None = None, backend: str = "auto",
           cache_dir: str | None = None, kutuphane: str | None = None,
           yakindan: bool = True) -> InventReport:
    """``kutuphane``: kütüphane parçalarının okunup yazıldığı bölge (varsayılan: ``region``). Birkaç
    dünya aynı kütüphane bölgesini paylaşırsa, bir dünyada icat edilen parçalar ötekilerde de
    kullanılır (simülasyon deneyi: öğrenmeyi öğrenme).

    ``yakindan``: her aramada önce kütüphanedeki parçalara bakılır; yeni örneklerde hedefe en yakın
    davranan parçalarla dar bir arama yapılır, tutmazsa bütün kütüphaneyle aranır.

    Katmanlar: arama (düşünen katman) depoyu yalnızca salt okunur görünümle okur. Dalları bu
    fonksiyonun kayıt adımı (öğrenen katman) yazar, yalnızca doğrulanmış programlar için.

    ``max_size`` ve ``max_tried`` arama sınırlarıdır: aramanın hangisinde durduğu her
    ``LearnReport``'ta yazar (``bulundu`` / ``boyut sınırı`` / ``aday bütçesi`` / ``süre``).
    ``backend``: ``auto`` (derlenmiş Rust modülü varsa onu kullanır), ``rust`` ya da ``python``.
    """
    import time

    t0 = time.perf_counter()
    from dal.core.gorunum import SaltOkunur

    store, verifier = pipeline.store, pipeline.verifier
    okur = SaltOkunur(store)  # düşünen katman yalnızca okur
    rng = random.Random(seed)
    probe = probe or (lambda op, r: (r.randint(base, base**4), r.randint(base, base**4)))
    table = table_from(lambda op, x, y: pipeline.small_value(region, op, x, y), base)
    space = make_space(table, base, backend=backend, cache_dir=cache_dir)
    rep = InventReport(step_space=space.count, step_space_seconds=space.seconds,
                       backend="python" if type(space).__name__ == "StepSpace" else "rust")

    def oracle_for(op: str) -> Callable[[int, int], Any]:
        def oracle(a: int, b: int) -> Any:
            rep.oracle_calls += 1
            return verifier.run(Question(region, op, (a, b))).value
        return oracle

    kut = kutuphane or region
    unsolved = [op for op in ops]
    for _ in range(max_rounds):
        reports: list[LearnReport] = []
        solved_now = 0
        for op in list(unsolved):
            # her işlemden önce kütüphane yeniden okunur: aynı turda az önce bulunan parçalar da görünür
            lib = library(okur, kut) if use_lib else {}
            # bu dünyada (bölgede) icat edilmiş parçalar; ortak kütüphanede ötekiler başka dünyalardan
            yerel = ({fid: f for fid, f in lib.items() if _parca_bolgesi(okur, fid) == region}
                     if kut != region else None)
            r = learn_op(op, oracle_for(op), _prober(probe, op, rng), table, space, lib,
                         base=base, use_lib=use_lib, n_valid=n_valid, deadline_s=deadline_s,
                         max_size=max_size, max_tried=max_tried, yakindan=yakindan, yerel=yerel)
            reports.append(r)
            if r.program is None:
                continue
            # öğrenen katman: doğrulanmış program (n_valid yeni soruda hiç yanılmadı) hemen dal olur
            rule = _program_branch(store, region, op, r.program, base, kut)
            rep.programs[op] = rule.id
            unsolved.remove(op)
            solved_now += 1
            if use_lib:
                rep.parts += _add_parts(store, kut, op, r.program, rule.id)
        rep.rounds.append(reports)
        if not solved_now or not unsolved:
            break
    rep.seconds = time.perf_counter() - t0
    return rep


def _parca_bolgesi(okur: Any, fid: str) -> str | None:
    """Kütüphane parçasının çıktığı programın bölgesi (parçanın hangi dünyada icat edildiği)."""
    kaynak = okur.get(fid).source_ref
    return okur.get(kaynak).region if kaynak and kaynak in okur else None


def _prober(probe: Callable[[str, random.Random], tuple[int, int]], op: str,
            rng: random.Random) -> Callable[[], tuple[int, int]]:
    return lambda: probe(op, rng)


def _program_branch(store: Any, region: str, op: str, program: Program, base: int,
                    kutuphane: str | None = None) -> Branch:
    kn: dict[str, Any] = {"op": op, "rule": PROGRAM_RULE, "program": program}
    if base != 10:
        kn["base"] = base
    if kutuphane and kutuphane != region:
        kn["kutuphane"] = kutuphane  # programın çağırdığı parçalar ortak kütüphanede
    b: Branch = store.ensure(Branch.create(region, BranchKind.KURAL, kn, [],
                                           provenance=Provenance.KESFEDILDI, state=State.ADAY))
    refs = sorted(lib_refs(program))
    if refs:
        store.link(b.id, refs)
    return b


def _add_parts(store: Any, region: str, op: str, program: Program, rule_id: str) -> list[str]:
    existing = {_body_key(f.body) for f in library(store, region).values()}
    n = sum(1 for _ in store.of_kind(region, BranchKind.SOYUTLAMA))
    out = []
    for params, body in extract(program):
        if _body_key(body) in existing:
            continue
        n += 1
        b = parca_dali(store, region, Parca(ALAN, f"f{n}", tuple(params), body, kaynak=op),
                       kaynak_dal=rule_id, bagimliliklar=sorted(lib_refs(body)))
        existing.add(_body_key(body))
        out.append(b.id)
    return out


def _body_key(body: Program) -> str:
    import json
    return json.dumps(body, sort_keys=True)
