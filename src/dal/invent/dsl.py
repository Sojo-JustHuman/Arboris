"""Yapı taşı icadının dili: genel liste işlemleri + rakam gösterimi + hafızadaki tablolar.

A3'te sistem 24 *hazır* plan arasından seçim yapıyordu (eşleşme × konum × birleştirme; hepsi
elle yazılmıştı). Burada hazır plan yoktur. Verilen yalnızca şunlardır:

* **Gösterim.** Bir sayı rakam listesidir (en düşük basamak önce). ``lo(v)`` ve ``hi(v)``
  küçük bir sayının son rakamını ve geri kalanını okur (``v = hi·taban + lo``, ``0 ≤ lo <
  taban``; negatif küçük sayılar için de: −4 = −1·10 + 6). Bu bir yöntem değil, sayıyı
  *yazma biçimidir*.
* **Hafıza.** ``T op (x, y)``: tek basamaklı (işaretli) iki sayının sonucu, yalnızca
  dallarda varsa. Sistem hesap yapmaz, tablodan okur.
* **Genel liste işlemleri** (fonksiyonel programlamanın sıradan araçları; aritmetiğe özgü
  değiller): ``zip`` (iki listeyi eş konumlarda birleştir), ``outer`` (her elemanı her
  elemanla birleştir, satır satır), ``shift`` (j. satırın başına j tane 0), ``map`` (her
  satıra bir fonksiyon), ``fold`` (satırları bir ikili fonksiyonla tek listeye indir),
  ``scan`` (listeyi soldan sağa bir *durum* taşıyarak dolaş; liste bitince durum sıfırlanana
  kadar 0 sütunlarıyla devam et).

``scan``'ın adım kuralı — her sütunda ne yazılacağı ve bir sonrakine ne taşınacağı —
verilmez: sistem onu küçük ifadeler arasından **arar**. Elde ve ödünç burada icat edilir.
Bulunan programlardan çıkarılan parçalar (``lib``) sonraki aramaların yapı taşı olur.

Programlar JSON uyumlu listelerdir; dallarda bu biçimde saklanır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: invent, invent.engine, invent.search, pipeline.pipeline
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

# ------------------------------------------------------------------ adım ifadeleri
# İfade ağacı: ("x",) | ("c",) | ("lo", e) | ("hi", e) | ("T", op, e1, e2)
Expr = tuple[Any, ...]
X: Expr = ("x",)
C: Expr = ("c",)
TABLE_OPS = ("+", "-", "*")


class Invalid(Exception):
    """Program bu girdide tanımsız: tabloda olmayan bir olgu, geçersiz rakam, bitmeyen tarama."""


def expr_text(e: Expr) -> str:
    tag = e[0]
    if tag in ("x", "c"):
        return str(tag)
    if tag in ("lo", "hi"):
        return f"{tag}({expr_text(e[1])})"
    return f"T{e[1]}({expr_text(e[2])}, {expr_text(e[3])})"


def expr_size(e: Expr) -> int:
    tag = e[0]
    if tag in ("x", "c"):
        return 1
    if tag in ("lo", "hi"):
        return 1 + expr_size(e[1])
    return 1 + expr_size(e[2]) + expr_size(e[3])


def parse_expr(text: str) -> Expr:
    """``expr_text``'in tersi. Yalnızca bu dilin ifadelerini kabul eder."""
    s = text.replace(" ", "")
    pos = 0

    def walk() -> Expr:
        nonlocal pos
        if s.startswith("x", pos) and not s.startswith("x(", pos):
            pos += 1
            return X
        if s.startswith("c", pos):
            pos += 1
            return C
        for tag in ("lo", "hi"):
            if s.startswith(tag + "(", pos):
                pos += len(tag) + 1
                inner = walk()
                expect(")")
                return (tag, inner)
        if s.startswith("T", pos) and pos + 2 < len(s) and s[pos + 1] in TABLE_OPS and s[pos + 2] == "(":
            op = s[pos + 1]
            pos += 3
            a = walk()
            expect(",")
            b = walk()
            expect(")")
            return ("T", op, a, b)
        raise ValueError(f"adım ifadesi okunamadı: {text!r} (konum {pos})")

    def expect(ch: str) -> None:
        nonlocal pos
        if not s.startswith(ch, pos):
            raise ValueError(f"adım ifadesi okunamadı: {text!r} ({ch!r} bekleniyordu)")
        pos += 1

    e = walk()
    if pos != len(s):
        raise ValueError(f"adım ifadesi okunamadı: {text!r} (fazla karakter)")
    return e


Fact = Callable[[str, int, int], int]


def lo(v: int, base: int) -> int:
    return v % base


def hi(v: int, base: int) -> int:
    return v // base


def eval_expr(e: Expr, x: int, c: int, fact: Fact, base: int) -> int:
    tag = e[0]
    if tag == "x":
        return x
    if tag == "c":
        return c
    if tag == "lo":
        return lo(eval_expr(e[1], x, c, fact, base), base)
    if tag == "hi":
        return hi(eval_expr(e[1], x, c, fact, base), base)
    a = eval_expr(e[2], x, c, fact, base)
    b = eval_expr(e[3], x, c, fact, base)
    return fact(e[1], a, b)


@dataclass(frozen=True, slots=True)
class Step:
    """``scan``'ın adım kuralı: bu sütuna ne yazılır, sonrakine ne taşınır."""

    out: Expr
    carry: Expr

    @property
    def text(self) -> str:
        return f"yaz {expr_text(self.out)}; taşı {expr_text(self.carry)}"

    def to_json(self) -> dict[str, str]:
        return {"out": expr_text(self.out), "carry": expr_text(self.carry)}

    @staticmethod
    def from_json(d: Mapping[str, str]) -> Step:
        return _step(d["out"], d["carry"])


@lru_cache(maxsize=4096)
def _step(out: str, carry: str) -> Step:
    return Step(parse_expr(out), parse_expr(carry))


# ------------------------------------------------------------------ programlar
# Liste programı (tür L): ["A"] | ["B"] | ["X"] | ["Y"] | ["zip", op, L, L] | ["scan", step, L]
#   | ["call", fid, L] | ["call", fid, L, L] | ["fold", fid, LL]
# Satır listesi programı (tür LL): ["outer", op, L, L] | ["shift", LL] | ["map", fid, LL]
Program = list[Any]
LL_TAGS = ("outer", "shift", "map")


@dataclass(slots=True)
class LibFn:
    """Kütüphane fonksiyonu: bulunan bir programdan çıkarılmış, yeniden kullanılabilir parça."""

    fid: str
    name: str
    params: tuple[str, ...]  # ("X",) ya da ("X", "Y")
    body: Program
    origin: str = ""  # hangi işin çözümünden çıkarıldığı

    @property
    def arity(self) -> int:
        return len(self.params)


@dataclass(slots=True)
class Ctx:
    """Değerlendirme bağlamı. ``fact`` tablo okur ve hangi olguların kullanıldığını kaydeder."""

    fact: Fact
    base: int = 10
    lib: Mapping[str, LibFn] = field(default_factory=dict)
    max_len: int = 64
    budget: int = 200_000
    steps: int = 0

    def tick(self, n: int = 1) -> None:
        self.steps += n
        if self.steps > self.budget:
            raise Invalid("işlem bütçesi aşıldı")


def evaluate(p: Program, env: Mapping[str, Any], ctx: Ctx) -> Any:
    tag = p[0]
    if tag in ("A", "B", "X", "Y"):
        return env[tag]
    if tag == "zip":
        xs, ys = evaluate(p[2], env, ctx), evaluate(p[3], env, ctx)
        n = max(len(xs), len(ys))
        ctx.tick(n)
        return [ctx.fact(p[1], xs[i] if i < len(xs) else 0, ys[i] if i < len(ys) else 0)
                for i in range(n)]
    if tag == "scan":
        return scan(Step.from_json(p[1]) if isinstance(p[1], Mapping) else p[1],
                    evaluate(p[2], env, ctx), ctx)
    if tag == "outer":
        xs, ys = evaluate(p[2], env, ctx), evaluate(p[3], env, ctx)
        ctx.tick(len(xs) * len(ys))
        return [[ctx.fact(p[1], x, y) for x in xs] for y in ys]
    if tag == "shift":
        rows = evaluate(p[1], env, ctx)
        return [[0] * j + list(r) for j, r in enumerate(rows)]
    if tag == "map":
        f = ctx.lib[p[1]]
        return [call(f, (r,), ctx) for r in evaluate(p[2], env, ctx)]
    if tag == "fold":
        f = ctx.lib[p[1]]
        rows = evaluate(p[2], env, ctx)
        if not rows:
            return [0]
        acc = rows[0]
        for r in rows[1:]:
            acc = call(f, (acc, r), ctx)
        return acc
    if tag == "call":
        f = ctx.lib[p[1]]
        return call(f, tuple(evaluate(a, env, ctx) for a in p[2:]), ctx)
    raise Invalid(f"bilinmeyen düğüm: {tag}")


def call(f: LibFn, args: Sequence[Any], ctx: Ctx) -> Any:
    if len(args) != f.arity:
        raise Invalid(f"{f.name}: {f.arity} girdi bekler")
    return evaluate(f.body, dict(zip(f.params, args, strict=True)), ctx)


def scan(step: Step, xs: Sequence[int], ctx: Ctx) -> list[int]:
    out: list[int] = []
    c = 0
    i = 0
    while i < len(xs) or c != 0:
        if len(out) >= ctx.max_len:
            raise Invalid("tarama bitmiyor")
        x = xs[i] if i < len(xs) else 0
        ctx.tick()
        o = eval_expr(step.out, x, c, ctx.fact, ctx.base)
        c = eval_expr(step.carry, x, c, ctx.fact, ctx.base)
        out.append(o)
        i += 1
    return out


def numeral_value(ds: Sequence[int], base: int) -> int:
    """Geçerli bir rakam listesinin değeri; her rakam 0 … taban−1 olmalı."""
    if not ds or any(not isinstance(d, int) or not 0 <= d < base for d in ds):
        raise Invalid("geçerli bir sayı yazımı değil")
    return sum(d * base**i for i, d in enumerate(ds))


def to_digits(n: int, base: int) -> list[int]:
    if n < 0:
        raise Invalid("negatif sayının rakam yazımı yok")
    out = []
    while True:
        n, d = divmod(n, base)
        out.append(d)
        if n == 0:
            return out


def run_program(p: Program, a: Any, b: Any, ctx: Ctx) -> int:
    """Programı iki sayıya uygular; sonuç geçerli bir rakam listesi olmalı.

    Girdi rakamlarla yazılamıyorsa (negatif, ondalıklı) program *uygulanamaz*: yanlış bir
    cevap üretmek yerine ``Invalid`` yükselir. Sınırı bu yüzden elle vermeye gerek yoktur.
    """
    for v in (a, b):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not float(v).is_integer() or v < 0:
            raise Invalid("girdi rakamlarla yazılamıyor (negatif ya da ondalıklı)")
    a, b = int(a), int(b)
    ds = evaluate(p, {"A": to_digits(a, ctx.base), "B": to_digits(b, ctx.base)}, ctx)
    if not isinstance(ds, list) or (ds and isinstance(ds[0], list)):
        raise Invalid("program bir sayı üretmedi")
    return numeral_value(ds, ctx.base)


def program_text(p: Program, lib: Mapping[str, LibFn] | None = None) -> str:
    lib = lib or {}
    tag = p[0]
    if tag in ("A", "B", "X", "Y"):
        return str(tag)
    if tag == "zip":
        return f"zip[T{p[1]}]({program_text(p[2], lib)}, {program_text(p[3], lib)})"
    if tag == "outer":
        return f"outer[T{p[1]}]({program_text(p[2], lib)}, {program_text(p[3], lib)})"
    if tag == "scan":
        step = Step.from_json(p[1]) if isinstance(p[1], Mapping) else p[1]
        return f"scan[{step.text}]({program_text(p[2], lib)})"
    if tag == "shift":
        return f"shift({program_text(p[1], lib)})"
    name = lib[p[1]].name if p[1] in lib else p[1]
    if tag in ("map", "fold"):
        return f"{tag}[{name}]({program_text(p[2], lib)})"
    return f"{name}({', '.join(program_text(a, lib) for a in p[2:])})"


def program_size(p: Program) -> int:
    tag = p[0]
    if tag in ("A", "B", "X", "Y"):
        return 1
    if tag in ("zip", "outer"):
        return 1 + program_size(p[2]) + program_size(p[3])
    if tag in ("scan", "map", "fold"):
        return 1 + program_size(p[2])
    if tag == "shift":
        return 1 + program_size(p[1])
    return 1 + sum(program_size(a) for a in p[2:])


def lib_refs(p: Program) -> set[str]:
    """Programın (doğrudan) kullandığı kütüphane fonksiyonları."""
    tag = p[0]
    out: set[str] = set()
    if tag in ("map", "fold", "call"):
        out.add(p[1])
    for child in p[1:]:
        if isinstance(child, list):
            out |= lib_refs(child)
    return out
