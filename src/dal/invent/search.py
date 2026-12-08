"""Program araması ve kütüphane öğrenme.

İki düzeyli arama:

1. **Adım kuralı araması** (``StepSpace``, ``solve_scan``). ``scan``'ın adım kuralı — her
   sütunda ne yazılacağı, sonrakine ne taşınacağı — ``x`` (sütun değeri), ``c`` (taşınan
   durum), ``lo``, ``hi`` ve tablo okumalarından kurulan küçük ifadelerdir. Bütün ifadeler
   aşağıdan yukarı, gözlemsel denklikle budanarak bir kez numaralandırılır. Kural ararken
   hedef cevabın rakamları kullanılır (tümdengelim): ilk sütunda taşınan durum 0'dır, bu
   yüzden "yaz" ifadesi ilk sütundan elenir; "taşı" ifadesi ise her sütunda bir sonraki
   sütunun yazılabilmesini sağlamalıdır. Elde ve ödünç bu aramanın *sonucudur*, girdisi değil.

2. **Program araması** (``search_program``). Genel liste işlemlerinden (``zip``, ``outer``,
   ``shift``, ``map``, ``fold``) ve kütüphane fonksiyonlarından türüne uygun programlar
   boyut sırasıyla kurulur, örneklerde aynı sonucu veren programlardan yalnızca biri tutulur.
   Her programın sonucu ya doğrudan cevap olarak, ya da bir ``scan`` deliğinin girdisi olarak
   denenir.

**Kütüphane öğrenme** (``extract``). Çözülen bir işin programından yeniden kullanılabilir
parçalar çıkarılır: programın tamamı (iki girdili fonksiyon) ve her ``scan`` alt ağacı (tek
girdili fonksiyon). Sonraki işler bu parçaları ``map``/``fold``/``call`` içinde kullanabilir.
İç içe ``scan`` deliği yoktur: bir adım kuralı yalnızca en dışta, hedef rakamlara karşı
aranabilir. Bu yüzden içinde normalleştirme gereken işler (çarpma gibi) ancak önceden
icat edilmiş bir parçayla çözülebilir. DreamCoder'ın uyanma–uyku döngüsünün en küçük hali.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: invent.dsl
    Kullananlar: invent, invent.engine, simulasyon.deney1
"""

from __future__ import annotations

import itertools
import json
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from dal.invent.dsl import (
    LL_TAGS,
    TABLE_OPS,
    C,
    Ctx,
    Expr,
    Invalid,
    LibFn,
    Program,
    Step,
    X,
    call,
    evaluate,
    expr_size,
    hi,
    lib_refs,
    lo,
    numeral_value,
    parse_expr,
    program_size,
    to_digits,
)

Table = Mapping[tuple[str, int, int], int]


# ================================================================== adım kuralları
@dataclass(slots=True)
class _E:
    expr: Expr
    size: int
    vals: tuple[int | None, ...]


class StepSpace:
    """Adım ifadelerinin evreni: ``(x, c)`` ızgarasında değerleriyle birlikte."""

    def __init__(self, table: Table, base: int = 10, max_size: int = 8, budget: int = 40_000) -> None:
        self.base = base
        # Sütun değerleri: işaretli iki rakamın toplamı ya da iki rakamın çarpımı kadar olabilir
        xs = range(-2 * (base - 1), max((base - 1) ** 2, 2 * (base - 1)) + 1)
        cs = range(-1, base)
        self.grid = [(x, c) for x in xs for c in cs]
        self.index = {p: i for i, p in enumerate(self.grid)}
        self.exprs: list[_E] = []
        seen: set[tuple[int | None, ...]] = set()
        by_size: dict[int, list[_E]] = {}
        t0 = time.perf_counter()

        def add(e: Expr, size: int, vals: tuple[int | None, ...]) -> None:
            if vals in seen or all(v is None for v in vals):
                return
            seen.add(vals)
            item = _E(e, size, vals)
            by_size.setdefault(size, []).append(item)
            self.exprs.append(item)

        add(X, 1, tuple(x for x, _ in self.grid))
        add(C, 1, tuple(c for _, c in self.grid))
        for size in range(2, max_size + 1):
            for item in by_size.get(size - 1, []):
                add(("lo", item.expr), size, tuple(None if v is None else lo(v, base) for v in item.vals))
                add(("hi", item.expr), size, tuple(None if v is None else hi(v, base) for v in item.vals))
            for ls in range(1, size - 1):
                rs = size - 1 - ls
                for op in TABLE_OPS:
                    for a in by_size.get(ls, []):
                        for b in by_size.get(rs, []):
                            vals = tuple(None if u is None or v is None else table.get((op, u, v))
                                         for u, v in zip(a.vals, b.vals, strict=True))
                            add(("T", op, a.expr, b.expr), size, vals)
                            if len(self.exprs) >= budget:
                                self.seconds = time.perf_counter() - t0
                                return
        self.seconds = time.perf_counter() - t0

    @property
    def count(self) -> int:
        return len(self.exprs)


def solve_scan(space: StepSpace, columns: Sequence[Sequence[int]], targets: Sequence[Sequence[int]],
               max_out: int = 6) -> Step | None:
    """Her örnekte ``scan[adım](sütunlar) == hedef rakamlar`` olacak en küçük adım kuralı."""
    if not isinstance(space, StepSpace):  # Rust evreni
        found = space.solve_scan([list(c) for c in columns], [list(t) for t in targets], max_out)
        return None if found is None else Step(parse_expr(found[0]), parse_expr(found[1]))
    pos = space.index
    cases = []
    for xs, ds in zip(columns, targets, strict=True):
        n = max(len(xs), len(ds))
        xs = list(xs) + [0] * (n - len(xs))
        ds = list(ds) + [0] * (n - len(ds))
        if any((x, 0) not in pos for x in xs):
            return None  # sütun değerleri ızgaranın dışında: bu delik bu girdiye uygulanamaz
        cases.append((xs, ds))
    if not cases:
        return None
    firsts = [(pos[(xs[0], 0)], ds[0]) for xs, ds in cases]
    outs = [e for e in space.exprs if e.size <= max_out and all(e.vals[p] == d for p, d in firsts)]
    xs0, ds0 = cases[0]
    for out in outs:
        # İlk örneğin ikinci sütununun yazılabilmesi için gereken taşıma değerleri
        if len(xs0) > 1:
            need = {c for c in range(-1, space.base)
                    if (xs0[1], c) in pos and out.vals[pos[(xs0[1], c)]] == ds0[1]}
            p0 = pos[(xs0[0], 0)]
            carries = [e for e in space.exprs if e.vals[p0] in need]
        else:
            carries = space.exprs
        for carry in carries:
            if _fits(out, carry, cases, pos):
                return Step(out.expr, carry.expr)
    return None


def _fits(out: _E, carry: _E, cases: Sequence[tuple[list[int], list[int]]],
          pos: Mapping[tuple[int, int], int]) -> bool:
    for xs, ds in cases:
        c: int | None = 0
        for x, d in zip(xs, ds, strict=True):
            p = pos.get((x, c))  # type: ignore[arg-type]
            if p is None or out.vals[p] != d:
                return False
            c = carry.vals[p]
            if c is None:
                return False
        if c != 0:
            return False
    return True


# ================================================================== programlar
@dataclass(slots=True)
class Example:
    a: int
    b: int
    target: int


@dataclass(slots=True)
class SearchResult:
    """``stop``: neden durdu — ``bulundu``, ``boyut sınırı``, ``aday bütçesi`` ya da ``süre``;
    ``stop_size`` o andaki boyut. ``new_per_size``: (boyut, yeni L, yeni LL) — gözlemsel olarak
    farklı yeni program sayısı; aramanın daha büyük boyutta hâlâ yeni şey üretip üretmediğini gösterir."""

    program: Program | None
    tried: int = 0
    scan_holes: int = 0
    seconds: float = 0.0
    notes: list[str] = field(default_factory=list)
    stop: str = ""
    stop_size: int = 0
    new_per_size: list[tuple[int, int, int]] = field(default_factory=list)
    backend: str = "python"


def _key(v: Any) -> str:
    return json.dumps(v, separators=(",", ":"))


def search_program(examples: Sequence[Example], table: Table, space: Any,
                   lib: Mapping[str, LibFn], *, base: int = 10, max_size: int = 7,
                   max_scan_arg: int = 5, use_lib: bool = True, max_tried: int | None = None,
                   deadline_s: float = 60.0) -> SearchResult:
    """Örneklerin hepsini doğru çözen en küçük program.

    ``space`` Python ``StepSpace`` ise arama Python'da, Rust evreni ise Rust'ta yapılır; iki
    uygulama aynı sırayla aynı adayları dener ve aynı programı bulur.
    """
    lib = dict(lib) if use_lib else {}
    if not isinstance(space, StepSpace):
        return _search_rust(examples, space, lib, base=base, max_size=max_size, max_scan_arg=max_scan_arg,
                            max_tried=max_tried, deadline_s=deadline_s)
    t0 = time.perf_counter()
    res = SearchResult(None)
    res.stop, res.stop_size = "boyut sınırı", max_size
    unary = [f for f in lib.values() if f.arity == 1]
    binary = [f for f in lib.values() if f.arity == 2]

    def fact(op: str, x: int, y: int) -> int:
        v = table.get((op, x, y))
        if v is None:
            raise Invalid("tabloda yok")
        return v

    envs = [{"A": to_digits(e.a, base), "B": to_digits(e.b, base)} for e in examples]
    targets = [to_digits(e.target, base) for e in examples]

    def run(p: Program) -> tuple[Any, ...] | None:
        out = []
        for env in envs:
            ctx = Ctx(fact, base, lib, budget=20_000)
            try:
                out.append(evaluate(p, env, ctx))
            except (Invalid, KeyError, RecursionError):
                return None
        return tuple(out)

    progs: dict[str, dict[int, list[tuple[Program, tuple[Any, ...]]]]] = {"L": {}, "LL": {}}
    seen: set[str] = set()

    def add(kind: str, p: Program) -> Program | None:
        vals = run(p)
        res.tried += 1
        if vals is None:
            return None
        k = kind + _key(vals)
        if k in seen:
            return None
        seen.add(k)
        progs[kind].setdefault(program_size(p), []).append((p, vals))
        if kind == "L":
            return check(p, vals)
        return None

    def check(p: Program, vals: tuple[Any, ...]) -> Program | None:
        if all(_is_answer(v, t, base) for v, t in zip(vals, targets, strict=True)):
            return p
        if program_size(p) <= max_scan_arg and all(_is_flat(v) for v in vals):
            res.scan_holes += 1
            step = solve_scan(space, vals, targets)
            if step is not None:
                return ["scan", step.to_json(), p]
        return None

    for leaf in (["A"], ["B"]):
        found = add("L", leaf)
        if found:
            res.program = found
            break
    size = 2
    stopped = False
    while res.program is None and size <= max_size and not stopped:
        if time.perf_counter() - t0 > deadline_s:
            res.stop, res.stop_size = "süre", size
            break
        cand: list[tuple[str, Program]] = []
        # tek çocuklu düğümler
        for p, _ in progs["L"].get(size - 1, []):
            cand += [("L", ["call", f.fid, p]) for f in unary]
        for p, _ in progs["LL"].get(size - 1, []):
            cand.append(("LL", ["shift", p]))
            cand += [("LL", ["map", f.fid, p]) for f in unary]
            cand += [("L", ["fold", f.fid, p]) for f in binary]
        # iki çocuklu düğümler
        for ls in range(1, size - 1):
            rs = size - 1 - ls
            for (p, _), (q, _) in itertools.product(progs["L"].get(ls, []), progs["L"].get(rs, [])):
                for op in TABLE_OPS:
                    cand.append(("L", ["zip", op, p, q]))
                    cand.append(("LL", ["outer", op, p, q]))
                cand += [("L", ["call", f.fid, p, q]) for f in binary]
        before = (len(progs["L"].get(size, [])), len(progs["LL"].get(size, [])))
        for kind, p in cand:
            if max_tried is not None and res.tried >= max_tried:
                res.stop, res.stop_size = "aday bütçesi", size
                stopped = True
                break
            found = add(kind, p)
            if found:
                res.program = found
                break
        res.new_per_size.append((size, len(progs["L"].get(size, [])) - before[0],
                                 len(progs["LL"].get(size, [])) - before[1]))
        size += 1
    if res.program is not None:
        res.stop, res.stop_size = "bulundu", 0
    elif res.stop != "boyut sınırı":
        res.notes.append(f"{res.stop} doldu (boyut {res.stop_size})")
    res.seconds = time.perf_counter() - t0
    return res


def _search_rust(examples: Sequence[Example], space: Any, lib: Mapping[str, LibFn], *, base: int,
                 max_size: int, max_scan_arg: int, max_tried: int | None, deadline_s: float) -> SearchResult:
    import dal_invent_rs

    lib_json = json.dumps([{"fid": f.fid, "name": f.name, "params": list(f.params), "body": f.body}
                           for f in _bagimlilik_sirasi(lib)])
    exs = [(to_digits(e.a, base), to_digits(e.b, base), to_digits(e.target, base)) for e in examples]
    prog, tried, holes, secs, (stop, stop_size), _reached, per_size = dal_invent_rs.search_program(
        exs, space, lib_json, max_size=max_size, max_scan_arg=max_scan_arg, max_tried=max_tried,
        deadline_s=deadline_s)
    res = SearchResult(None if prog is None else json.loads(prog), tried, holes, secs,
                       stop=stop, stop_size=stop_size, new_per_size=list(per_size), backend="rust")
    if stop not in ("bulundu", "boyut sınırı"):
        res.notes.append(f"{stop} doldu (boyut {stop_size})")
    return res


def _bagimlilik_sirasi(lib: Mapping[str, LibFn]) -> list[LibFn]:
    """Kütüphane parçaları, her parça kullandığı parçalardan sonra gelecek sırada (Rust arka ucu
    parçaları sırayla okur; ortak kütüphanede dalların depo sırası bunu garanti etmez)."""
    out: list[LibFn] = []
    gorulen: set[str] = set()

    def ekle(fid: str, yol: frozenset[str]) -> None:
        if fid in gorulen or fid not in lib or fid in yol:
            return
        for r in sorted(lib_refs(lib[fid].body)):
            ekle(r, yol | {fid})
        gorulen.add(fid)
        out.append(lib[fid])

    for fid in lib:
        ekle(fid, frozenset())
    return out


def _is_flat(v: Any) -> bool:
    return isinstance(v, list) and all(isinstance(x, int) for x in v)


def _is_answer(v: Any, target: Sequence[int], base: int) -> bool:
    if not _is_flat(v):
        return False
    try:
        return numeral_value(v, base) == numeral_value(list(target), base)
    except Invalid:
        return False


# ================================================================== kütüphane
def extract(program: Program) -> list[tuple[tuple[str, ...], Program]]:
    """Çözümden yeniden kullanılabilir parçalar: bütün program ve her ``scan`` alt ağacı."""
    out: list[tuple[tuple[str, ...], Program]] = []

    def rename(p: Any) -> Any:
        if isinstance(p, list):
            if p == ["A"]:
                return ["X"]
            if p == ["B"]:
                return ["Y"]
            return [rename(x) for x in p]
        return p

    leaves = _leaves(program)
    params = tuple(n for n, leaf in (("X", "A"), ("Y", "B")) if leaf in leaves)
    if params == ("Y",):
        params = ("X",)
        body = _swap_leaf(program, "B", "X")
    else:
        body = rename(program)
    out.append((params, body))

    def walk(p: Any) -> None:
        if not isinstance(p, list):
            return
        if p and p[0] == "scan":
            out.append((("X",), ["scan", p[1], ["X"]]))
        for child in p[1:]:
            walk(child)

    walk(program)
    uniq: dict[str, tuple[tuple[str, ...], Program]] = {}
    for params_, body_ in out:
        uniq.setdefault(_key(body_), (params_, body_))
    return list(uniq.values())


def _leaves(p: Any) -> set[str]:
    if isinstance(p, list):
        if len(p) == 1 and p[0] in ("A", "B"):
            return {p[0]}
        out: set[str] = set()
        for x in p[1:]:
            out |= _leaves(x)
        return out
    return set()


def _swap_leaf(p: Any, old: str, new: str) -> Any:
    if isinstance(p, list):
        if p == [old]:
            return [new]
        return [_swap_leaf(x, old, new) for x in p]
    return p


def table_from(lookup: Callable[[str, int, int], Any], base: int) -> dict[tuple[str, int, int], int]:
    """Hafızadan okunabilen işaretli tek basamaklı olgular (hesap yapılmaz)."""
    out: dict[tuple[str, int, int], int] = {}
    for op in TABLE_OPS:
        for x in range(-(base - 1), base):
            for y in range(-(base - 1), base):
                v = lookup(op, x, y)
                if isinstance(v, (int, float)) and not isinstance(v, bool) and float(v).is_integer():
                    out[(op, x, y)] = int(v)
    return out


__all__ = ["LL_TAGS", "Example", "SearchResult", "StepSpace", "expr_size", "extract", "search_program",
           "solve_scan", "table_from"]


# ================================================================== karşı örnekle güdümlü öğrenme
Oracle = Callable[[int, int], Any]  # gerçek cevap (doğrulayıcı çağrısı)
Prober = Callable[[], tuple[int, int]]


@dataclass(slots=True)
class LearnReport:
    op: str
    program: Program | None
    oracle_calls: int = 0
    rounds: int = 0
    counterexamples: list[tuple[int, int]] = field(default_factory=list)
    tried: int = 0
    seconds: float = 0.0
    notes: list[str] = field(default_factory=list)
    stop: str = ""  # son aramanın durma nedeni
    stop_size: int = 0
    backend: str = ""


def run_on(program: Program, a: int, b: int, table: Table, lib: Mapping[str, LibFn], base: int) -> int | None:
    def fact(op: str, x: int, y: int) -> int:
        v = table.get((op, x, y))
        if v is None:
            raise Invalid("tabloda yok")
        return v
    try:
        ds = evaluate(program, {"A": to_digits(a, base), "B": to_digits(b, base)}, Ctx(fact, base, lib))
        return numeral_value(ds, base) if _is_flat(ds) else None
    except (Invalid, KeyError, RecursionError):
        return None


#: Yakın parçalarla yapılan ilk aramanın en çok aday sayısı; tutmazsa bütün kütüphaneyle aranır
YAKIN_BUTCE = 150
#: Aramaya önce kaç yakın parçayla başlanır
YAKIN_SAYI = 2


def _benzerlik(cikti: Any, hedef: Sequence[int], base: int) -> float:
    """İki basamak dizisinin (en düşük basamak başta) aynı konumda kaç basamağının tuttuğu.

    Çıktıdaki her öğenin son basamağına bakılır: elde taşımayan bir toplama "13" yazdığında
    basamak olarak "3" demiş sayılır; yakınlık elde dışındaki uyumu ölçer."""
    if not _is_flat(cikti):
        return 0.0
    n = max(len(cikti), len(hedef), 1)
    return sum(1 for i in range(min(len(cikti), len(hedef))) if cikti[i] % base == hedef[i]) / n


def yakin_parcalar(examples: Sequence[Example], table: Table, lib: Mapping[str, LibFn], *, base: int,
                   sayi: int = YAKIN_SAYI) -> list[tuple[float, LibFn]]:
    """Kütüphanedeki iki girdili parçalardan, yeni örneklerde hedefe en yakın davrananlar.

    Düşünen katmanın kendi dallarına bakışı: parçanın nasıl yazıldığına değil, ne yaptığına bakılır.
    Her parça örneklerde çalıştırılır; çıktısının basamakları hedefin basamaklarıyla karşılaştırılır.
    Örneğin eldesiz toplama, standart toplamanın örneklerinde elde oluşmayan bütün basamakları
    doğru bulur: yakındır.
    """
    def fact(op: str, x: int, y: int) -> int:
        v = table.get((op, x, y))
        if v is None:
            raise Invalid("tabloda yok")
        return v

    puanlar = []
    for f in lib.values():
        if f.arity != 2:
            continue
        toplam = 0.0
        for e in examples:
            try:
                girdi = (to_digits(e.a, base), to_digits(e.b, base))
                cikti = call(f, girdi, Ctx(fact, base, lib, budget=20_000))
            except (Invalid, KeyError, RecursionError):
                cikti = None
            toplam += _benzerlik(cikti, to_digits(e.target, base), base)
        if toplam > 0:
            puanlar.append((toplam / len(examples), f))
    puanlar.sort(key=lambda p: -p[0])
    return puanlar[:sayi]


def _kapanis(secilen: Sequence[LibFn], lib: Mapping[str, LibFn]) -> dict[str, LibFn]:
    """Seçilen parçalar, aynı çözümden çıkmış kardeş parçaları ve kullandıkları bütün parçalar.

    Kardeşler: bir çözüm birkaç parçaya ayrılır (ör. standart toplama hem iki girdili toplayıcıyı
    hem tek girdili "eldeyi dağıt" parçasını verir); biri yakınsa öbürü de büyük olasılıkla gerekir."""
    out: dict[str, LibFn] = {}
    kokler = {f.origin for f in secilen if f.origin}
    yigin = [f.fid for f in secilen] + [f.fid for f in lib.values() if f.origin in kokler and f.arity == 1]
    while yigin:
        fid = yigin.pop()
        if fid in out or fid not in lib:
            continue
        out[fid] = lib[fid]
        yigin += sorted(lib_refs(lib[fid].body))
    return out


def learn_op(op: str, oracle: Oracle, probe: Prober, table: Table, space: Any,
             lib: Mapping[str, LibFn], *, base: int = 10, n_train: int = 6, n_valid: int = 40,
             max_rounds: int = 6, use_lib: bool = True, max_size: int = 7,
             max_tried: int | None = None, deadline_s: float = 120.0, yakindan: bool = True,
             yerel: Mapping[str, LibFn] | None = None) -> LearnReport:
    """Örneklerden program bul; yeni sorularda sına; yanlış çıkan soruyu eğitime ekle; tekrarla.

    Yalnızca cevabı rakamlarla yazılabilen sorular (negatif olmayan tam sayılar) örnek olur.
    Bulunan program ``n_valid`` yeni soruda hiç yanılmazsa kabul edilir.
    """
    t0 = time.perf_counter()
    rep = LearnReport(op, None)

    def fresh(n: int) -> list[Example]:
        out: list[Example] = []
        attempts = 0
        while len(out) < n and attempts < 20 * n:
            attempts += 1
            a, b = probe()
            y = oracle(a, b)
            rep.oracle_calls += 1
            if isinstance(y, (int, float)) and not isinstance(y, bool) and float(y).is_integer() and y >= 0:
                out.append(Example(a, b, int(y)))
        return out

    train = fresh(n_train)
    if len(train) < 2:
        rep.notes.append("cevabı rakamlarla yazılabilen örnek bulunamadı")
        return rep
    while rep.rounds < max_rounds:
        rep.rounds += 1
        left = deadline_s - (time.perf_counter() - t0)
        res = None
        if use_lib and yakindan and lib:
            # önce yakından: kendi dallarına bak, örneklere en yakın davranan parçalarla dar bir arama
            yakin = yakin_parcalar(train, table, lib, base=base)
            if yakin:
                dar = _kapanis([f for _, f in yakin], lib)
                rep.notes.append("yakın parçalar: " + ", ".join(f"{f.name} (%{p * 100:.0f})"
                                                                 for p, f in yakin))
                res = search_program(train, table, space, dar, base=base, max_size=max_size, use_lib=True,
                                     max_tried=min(YAKIN_BUTCE, max_tried or YAKIN_BUTCE),
                                     deadline_s=max(1.0, left))
                rep.tried += res.tried
                if res.program is None:
                    res = None
        if res is None and use_lib and yerel is not None and len(yerel) < len(lib):
            # yakından olmadıysa önce yalnızca bu dünyanın kendi parçalarıyla: başka dünyalardan kalan
            # parçalar burada işe yaramıyorsa arama alanını büyütmesinler
            res = search_program(train, table, space, yerel, base=base, max_size=max_size, use_lib=True,
                                 max_tried=max_tried, deadline_s=max(1.0, left))
            rep.tried += res.tried
            if res.program is None:
                res = None
        if res is None:
            res = search_program(train, table, space, lib, base=base, max_size=max_size, use_lib=use_lib,
                                 max_tried=max_tried, deadline_s=max(1.0, left))
            rep.tried += res.tried
        rep.notes += res.notes
        rep.stop, rep.stop_size, rep.backend = res.stop, res.stop_size, res.backend
        if res.program is None:
            rep.notes.append(f"{rep.rounds}. turda {len(train)} örneğe uyan program yok")
            break
        bad = None
        for e in fresh(n_valid):
            if run_on(res.program, e.a, e.b, table, lib, base) != e.target:
                bad = e
                break
        if bad is None:
            rep.program = res.program
            break
        rep.counterexamples.append((bad.a, bad.b))
        train.append(bad)
    rep.seconds = time.perf_counter() - t0
    return rep


# ================================================================== arka uç ve önbellek
def rust_available() -> bool:
    try:
        import dal_invent_rs  # noqa: F401
    except ImportError:
        return False
    return True


def space_key(table: Table, base: int, max_size: int, budget: int) -> str:
    """Önbellek anahtarı: tablo içeriği + ayarlar + biçim sürümü. Tablo değişirse anahtar değişir."""
    import hashlib

    items = sorted((op, x, y, v) for (op, x, y), v in table.items())
    raw = json.dumps({"v": 1, "base": base, "max_size": max_size, "budget": budget, "table": items})
    return hashlib.blake2b(raw.encode(), digest_size=16).hexdigest()


def make_space(table: Table, base: int = 10, *, max_size: int = 8, budget: int = 40_000,
               backend: str = "auto", cache_dir: str | None = None) -> Any:
    """Adım ifadesi evreni. ``backend``: ``auto`` (Rust varsa Rust), ``rust`` ya da ``python``.

    ``cache_dir`` verilirse Rust evreni diske yazılır ve aynı tablo için bir dahaki sefer okunur.
    """
    use_rust = backend == "rust" or (backend == "auto" and rust_available())
    if not use_rust:
        return StepSpace(table, base, max_size, budget)
    import os

    import dal_invent_rs

    cells = {k: int(v) for k, v in table.items()}
    if cache_dir is None:
        return dal_invent_rs.RustStepSpace(cells, base, max_size, budget)
    os.makedirs(cache_dir, exist_ok=True)
    key = space_key(table, base, max_size, budget)
    path = os.path.join(cache_dir, f"adim_evreni_{key}.bin")
    sp = dal_invent_rs.RustStepSpace.load(path, key, cells, base)
    if sp is not None:
        return sp
    sp = dal_invent_rs.RustStepSpace(cells, base, max_size, budget)
    tmp = path + ".yazılıyor"
    sp.save(tmp, key)
    os.replace(tmp, path)  # yarım yazılmış dosya asla geçerli görünmesin
    return sp
