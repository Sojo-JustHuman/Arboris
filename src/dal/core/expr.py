"""Sınır ifade dili (tasarım belgesi, bölüm 6).

Dil kasıtlı olarak küçüktür:

* sayı, metin ve doğru/yanlış sabitleri
* noktalı değişken adları (``ucgen.dik_acili``)
* aritmetik: ``+ - * /`` ve tekli ``-``
* karşılaştırma: ``== != < <= > >=`` (``≠ ≤ ≥`` de kabul edilir)
* mantık: ``and or not``
* aralık ve küme üyeliği: ``x in [0, 1]``, ``dil in {"python", "rust"}``
* yalnızca beyaz listedeki fonksiyonlar: ``abs min max``

Döngü, atama, öznitelik erişimi ve keyfi fonksiyon çağrısı yoktur. Her ifadenin
kaynak uzunluğu, düğüm sayısı ve derinliği sınırlıdır; böylece bir sınırın
değerlendirilmesi her zaman küçük ve sabit bir sürede biter. Paylaşılan
(güvenilmeyen) dallardaki ifadeler de bu yüzden güvenle değerlendirilebilir.

Bu modülün davranışı Rust çekirdeğinde birebir yeniden yazılacaktır; bu yüzden
anlam kuralları bilinçli olarak katıdır (örtük tür dönüşümü yok).

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: core.boundary, dunya, learn.conditions, pipeline.learner, pipeline.pipeline
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache

MAX_SOURCE_LEN = 512
MAX_NODES = 128
MAX_DEPTH = 32
_FUNCTIONS = frozenset({"abs", "min", "max"})
_KEYWORDS = frozenset({"and", "or", "not", "in", "true", "false"})

Value = float | int | bool | str


class ExprError(ValueError):
    """İfade sözdizimi ya da sınır ihlali (derleme hatası)."""


class EvalError(ValueError):
    """Değerlendirme sırasında oluşan hata (eksik değişken, tür uyuşmazlığı...)."""


# --------------------------------------------------------------------------- AST


@dataclass(frozen=True, slots=True)
class Num:
    value: float | int


@dataclass(frozen=True, slots=True)
class Str:
    value: str


@dataclass(frozen=True, slots=True)
class BoolLit:
    value: bool


@dataclass(frozen=True, slots=True)
class Var:
    path: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Neg:
    operand: Node


@dataclass(frozen=True, slots=True)
class Bin:
    op: str  # + - * /
    left: Node
    right: Node


@dataclass(frozen=True, slots=True)
class Cmp:
    op: str  # == != < <= > >=
    left: Node
    right: Node


@dataclass(frozen=True, slots=True)
class And:
    left: Node
    right: Node


@dataclass(frozen=True, slots=True)
class Or:
    left: Node
    right: Node


@dataclass(frozen=True, slots=True)
class Not:
    operand: Node


@dataclass(frozen=True, slots=True)
class InRange:
    operand: Node
    low: Node
    high: Node


@dataclass(frozen=True, slots=True)
class InSet:
    operand: Node
    members: tuple[Num | Str | BoolLit, ...]


@dataclass(frozen=True, slots=True)
class Call:
    name: str
    args: tuple[Node, ...]


Node = Num | Str | BoolLit | Var | Neg | Bin | Cmp | And | Or | Not | InRange | InSet | Call

# ---------------------------------------------------------------------- lexer

_TOKEN_RE = re.compile(
    r"""
    (?P<ws>\s+)
  | (?P<num>\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)
  | (?P<str>"[^"\\\n]*"|'[^'\\\n]*')
  | (?P<name>[^\W\d]\w*)
  | (?P<op>==|!=|<=|>=|≠|≤|≥|[<>+\-*/()\[\]{},.])
    """,
    re.VERBOSE,
)
_OP_ALIASES = {"≠": "!=", "≤": "<=", "≥": ">="}


@dataclass(frozen=True, slots=True)
class _Tok:
    kind: str  # num str name kw op end
    text: str
    pos: int


def _tokenize(source: str) -> list[_Tok]:
    tokens: list[_Tok] = []
    pos = 0
    while pos < len(source):
        m = _TOKEN_RE.match(source, pos)
        if m is None:
            raise ExprError(f"{pos}. karakterde tanınmayan simge: {source[pos]!r}")
        kind = m.lastgroup
        assert kind is not None
        text = m.group()
        if kind == "name" and text in _KEYWORDS:
            kind = "kw"
        if kind == "op":
            text = _OP_ALIASES.get(text, text)
        if kind != "ws":
            tokens.append(_Tok(kind, text, pos))
        pos = m.end()
    tokens.append(_Tok("end", "", pos))
    return tokens


# --------------------------------------------------------------------- parser


class _Parser:
    def __init__(self, source: str) -> None:
        self.toks = _tokenize(source)
        self.i = 0
        self.nodes = 0
        self.depth = 0

    # yardımcılar ---------------------------------------------------------
    def peek(self) -> _Tok:
        return self.toks[self.i]

    def take(self) -> _Tok:
        tok = self.toks[self.i]
        self.i += 1
        return tok

    def accept(self, kind: str, text: str | None = None) -> _Tok | None:
        tok = self.peek()
        if tok.kind == kind and (text is None or tok.text == text):
            self.i += 1
            return tok
        return None

    def expect(self, kind: str, text: str | None = None) -> _Tok:
        tok = self.accept(kind, text)
        if tok is None:
            got = self.peek()
            want = text or kind
            raise ExprError(f"{got.pos}. karakterde {want!r} bekleniyordu, {got.text!r} bulundu")
        return tok

    def node(self, n: Node) -> Node:
        self.nodes += 1
        if self.nodes > MAX_NODES:
            raise ExprError(f"ifade çok büyük (en fazla {MAX_NODES} düğüm)")
        return n

    def enter(self) -> None:
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise ExprError(f"ifade çok derin (en fazla {MAX_DEPTH} seviye)")

    def leave(self) -> None:
        self.depth -= 1

    # dilbilgisi -----------------------------------------------------------
    def parse(self) -> Node:
        n = self.or_expr()
        if self.peek().kind != "end":
            tok = self.peek()
            raise ExprError(f"{tok.pos}. karakterde beklenmeyen {tok.text!r}")
        return n

    def or_expr(self) -> Node:
        self.enter()
        n = self.and_expr()
        while self.accept("kw", "or"):
            n = self.node(Or(n, self.and_expr()))
        self.leave()
        return n

    def and_expr(self) -> Node:
        n = self.not_expr()
        while self.accept("kw", "and"):
            n = self.node(And(n, self.not_expr()))
        return n

    def not_expr(self) -> Node:
        if self.accept("kw", "not"):
            self.enter()
            n = self.node(Not(self.not_expr()))
            self.leave()
            return n
        return self.comparison()

    def comparison(self) -> Node:
        left = self.arith()
        tok = self.peek()
        if tok.kind == "op" and tok.text in ("==", "!=", "<", "<=", ">", ">="):
            self.take()
            right = self.arith()
            nxt = self.peek()
            if nxt.kind == "op" and nxt.text in ("==", "!=", "<", "<=", ">", ">="):
                raise ExprError("zincirleme karşılaştırma desteklenmez; 'and' kullanın")
            return self.node(Cmp(tok.text, left, right))
        if self.accept("kw", "in"):
            if self.accept("op", "["):
                low = self.arith()
                self.expect("op", ",")
                high = self.arith()
                self.expect("op", "]")
                return self.node(InRange(left, low, high))
            if self.accept("op", "{"):
                members: list[Num | Str | BoolLit] = [self.literal()]
                while self.accept("op", ","):
                    members.append(self.literal())
                self.expect("op", "}")
                return self.node(InSet(left, tuple(members)))
            raise ExprError("'in' sonrasında [alt, üst] ya da {küme} bekleniyordu")
        return left

    def literal(self) -> Num | Str | BoolLit:
        neg = bool(self.accept("op", "-"))
        tok = self.take()
        lit: Num | Str | BoolLit
        if tok.kind == "num":
            lit = Num(_number(tok.text, neg))
        elif neg:
            raise ExprError("'-' yalnızca sayılardan önce gelebilir")
        elif tok.kind == "str":
            lit = Str(tok.text[1:-1])
        elif tok.kind == "kw" and tok.text in ("true", "false"):
            lit = BoolLit(tok.text == "true")
        else:
            raise ExprError(f"{tok.pos}. karakterde küme elemanı sabit olmalı")
        self.node(lit)
        return lit

    def arith(self) -> Node:
        self.enter()
        n = self.term()
        while True:
            tok = self.peek()
            if tok.kind == "op" and tok.text in ("+", "-"):
                self.take()
                n = self.node(Bin(tok.text, n, self.term()))
            else:
                break
        self.leave()
        return n

    def term(self) -> Node:
        n = self.unary()
        while True:
            tok = self.peek()
            if tok.kind == "op" and tok.text in ("*", "/"):
                self.take()
                n = self.node(Bin(tok.text, n, self.unary()))
            else:
                break
        return n

    def unary(self) -> Node:
        if self.accept("op", "-"):
            self.enter()
            n = self.node(Neg(self.unary()))
            self.leave()
            return n
        return self.primary()

    def primary(self) -> Node:
        tok = self.take()
        if tok.kind == "num":
            return self.node(Num(_number(tok.text, False)))
        if tok.kind == "str":
            return self.node(Str(tok.text[1:-1]))
        if tok.kind == "kw" and tok.text in ("true", "false"):
            return self.node(BoolLit(tok.text == "true"))
        if tok.kind == "op" and tok.text == "(":
            n = self.or_expr()
            self.expect("op", ")")
            return n
        if tok.kind == "name":
            if self.peek().kind == "op" and self.peek().text == "(":
                if tok.text not in _FUNCTIONS:
                    raise ExprError(f"fonksiyon çağrısı yasak: {tok.text!r}")
                self.take()
                args = [self.arith()]
                while self.accept("op", ","):
                    args.append(self.arith())
                self.expect("op", ")")
                if tok.text == "abs" and len(args) != 1:
                    raise ExprError("abs tek argüman alır")
                return self.node(Call(tok.text, tuple(args)))
            path = [tok.text]
            while self.accept("op", "."):
                path.append(self.expect("name").text)
            return self.node(Var(tuple(path)))
        raise ExprError(f"{tok.pos}. karakterde beklenmeyen {tok.text or 'ifade sonu'!r}")


def _number(text: str, neg: bool) -> float | int:
    v: float | int = float(text) if any(c in text for c in ".eE") else int(text)
    if isinstance(v, float) and not math.isfinite(v):
        raise ExprError("sonlu olmayan sayı")
    return -v if neg else v


# ----------------------------------------------------------------- evaluator


def _is_num(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _lookup(ctx: Mapping[str, object], path: tuple[str, ...]) -> Value:
    cur: object = ctx
    for part in path:
        if not isinstance(cur, Mapping) or part not in cur:
            raise EvalError(f"tanımsız değişken: {'.'.join(path)}")
        cur = cur[part]
    if isinstance(cur, (bool, int, float, str)):
        return cur
    raise EvalError(f"desteklenmeyen değer türü: {'.'.join(path)}")


def _eval(n: Node, ctx: Mapping[str, object]) -> Value:
    match n:
        case Num(v) | Str(v) | BoolLit(v):
            return v
        case Var(path):
            return _lookup(ctx, path)
        case Neg(x):
            v = _eval(x, ctx)
            if not _is_num(v):
                raise EvalError("'-' yalnızca sayılara uygulanır")
            assert not isinstance(v, str)
            return -v
        case Bin(op, left, right):
            a, b = _eval(left, ctx), _eval(right, ctx)
            if not (_is_num(a) and _is_num(b)):
                raise EvalError(f"'{op}' yalnızca sayılara uygulanır")
            assert isinstance(a, (int, float)) and isinstance(b, (int, float))
            if op == "+":
                return a + b
            if op == "-":
                return a - b
            if op == "*":
                return a * b
            if b == 0:
                raise EvalError("sıfıra bölme")
            return a / b
        case Cmp(op, left, right):
            return _compare(op, _eval(left, ctx), _eval(right, ctx))
        case And(left, right):
            return _as_bool(_eval(left, ctx)) and _as_bool(_eval(right, ctx))
        case Or(left, right):
            return _as_bool(_eval(left, ctx)) or _as_bool(_eval(right, ctx))
        case Not(x):
            return not _as_bool(_eval(x, ctx))
        case InRange(x, low, high):
            v, lo, hi = _eval(x, ctx), _eval(low, ctx), _eval(high, ctx)
            if not (_is_num(v) and _is_num(lo) and _is_num(hi)):
                raise EvalError("aralık kontrolü yalnızca sayılarla yapılır")
            assert isinstance(v, (int, float))
            assert isinstance(lo, (int, float)) and isinstance(hi, (int, float))
            return lo <= v <= hi
        case InSet(x, members):
            v = _eval(x, ctx)
            return any(_compare("==", v, m.value) for m in members)
        case Call(name, args):
            vals = [_eval(a, ctx) for a in args]
            if not all(_is_num(v) for v in vals):
                raise EvalError(f"{name} yalnızca sayı alır")
            nums = [v for v in vals if isinstance(v, (int, float))]
            if name == "abs":
                return abs(nums[0])
            return min(nums) if name == "min" else max(nums)
    raise EvalError(f"bilinmeyen düğüm: {n!r}")  # pragma: no cover


def _as_bool(v: Value) -> bool:
    if not isinstance(v, bool):
        raise EvalError("mantıksal işlem doğru/yanlış değer bekler")
    return v


def _compare(op: str, a: Value, b: Value) -> bool:
    both_num = _is_num(a) and _is_num(b)
    same_kind = both_num or type(a) is type(b)
    if op == "==":
        return same_kind and a == b
    if op == "!=":
        return not (same_kind and a == b)
    if not both_num:
        raise EvalError(f"'{op}' yalnızca sayıları karşılaştırır")
    assert isinstance(a, (int, float)) and isinstance(b, (int, float))
    if op == "<":
        return a < b
    if op == "<=":
        return a <= b
    if op == ">":
        return a > b
    return a >= b


# ------------------------------------------------------------- render / API


def _render(n: Node) -> str:
    match n:
        case Num(v):
            return repr(v)
        case Str(v):
            return '"' + v + '"' if '"' not in v else "'" + v + "'"
        case BoolLit(v):
            return "true" if v else "false"
        case Var(path):
            return ".".join(path)
        case Neg(x):
            return f"(-{_render(x)})"
        case Bin(op, left, right) | Cmp(op, left, right):
            return f"({_render(left)} {op} {_render(right)})"
        case And(left, right):
            return f"({_render(left)} and {_render(right)})"
        case Or(left, right):
            return f"({_render(left)} or {_render(right)})"
        case Not(x):
            return f"(not {_render(x)})"
        case InRange(x, low, high):
            return f"({_render(x)} in [{_render(low)}, {_render(high)}])"
        case InSet(x, members):
            return f"({_render(x)} in {{{', '.join(_render(m) for m in members)}}})"
        case Call(name, args):
            return f"{name}({', '.join(_render(a) for a in args)})"
    raise ExprError(f"bilinmeyen düğüm: {n!r}")  # pragma: no cover


def _variables(n: Node, out: set[str]) -> None:
    match n:
        case Var(path):
            out.add(".".join(path))
        case Neg(x) | Not(x):
            _variables(x, out)
        case Bin(_, a, b) | Cmp(_, a, b) | And(a, b) | Or(a, b):
            _variables(a, out)
            _variables(b, out)
        case InRange(x, lo, hi):
            for c in (x, lo, hi):
                _variables(c, out)
        case InSet(x, _):
            _variables(x, out)
        case Call(_, args):
            for a in args:
                _variables(a, out)
        case _:
            pass


@dataclass(frozen=True, slots=True)
class Expr:
    """Derlenmiş, değişmez bir sınır ifadesi."""

    source: str
    ast: Node
    node_count: int

    def evaluate(self, ctx: Mapping[str, object]) -> Value:
        return _eval(self.ast, ctx)

    def evaluate_bool(self, ctx: Mapping[str, object]) -> bool:
        v = self.evaluate(ctx)
        if not isinstance(v, bool):
            raise EvalError(f"ifade doğru/yanlış değil, {type(v).__name__} döndürdü")
        return v

    def evaluate_number(self, ctx: Mapping[str, object]) -> float:
        v = self.evaluate(ctx)
        if not _is_num(v):
            raise EvalError("ifade sayı döndürmedi")
        assert isinstance(v, (int, float))
        return float(v)

    @property
    def canonical(self) -> str:
        """Biçimden bağımsız, tam parantezli gösterim (kimlik hesabı için)."""
        return _render(self.ast)

    @property
    def variables(self) -> frozenset[str]:
        out: set[str] = set()
        _variables(self.ast, out)
        return frozenset(out)


@lru_cache(maxsize=65536)
def compile_expr(source: str) -> Expr:
    """Kaynağı derler. Aynı kaynak için aynı nesneyi döndürür (önbellekli)."""
    if len(source) > MAX_SOURCE_LEN:
        raise ExprError(f"ifade çok uzun (en fazla {MAX_SOURCE_LEN} karakter)")
    if not source.strip():
        raise ExprError("boş ifade")
    p = _Parser(source)
    ast = p.parse()
    return Expr(source, ast, p.nodes)
