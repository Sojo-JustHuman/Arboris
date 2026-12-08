"""Aritmetik ifade ayrıştırıcı: ``10 + 5 + 5`` → ikili işlem ağacı.

Çok adımlı sorular çözüm hattına parça parça girer (tasarım belgesi, bölüm 8):
ağacın her ikili düğümü ayrı bir soru olur. Öncelik sırası: ``^`` (sağdan),
``* /``, ``+ -`` (soldan). Tekli eksi desteklenir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: dil.anlama, dil.sema, dil.sohbet, math, pipeline.pipeline
"""

from __future__ import annotations

import re
from dataclasses import dataclass

MAX_EXPR_LEN = 1000


class ExpressionError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class Lit:
    value: float | int


@dataclass(frozen=True, slots=True)
class OpNode:
    op: str
    left: Lit | OpNode
    right: Lit | OpNode


Tree = Lit | OpNode

_TOK = re.compile(r"\s*(?:(\d+(?:\.\d+)?)|([-+*/^()]))")


def _tokens(text: str) -> list[str]:
    out: list[str] = []
    pos = 0
    text = text.strip()
    while pos < len(text):
        m = _TOK.match(text, pos)
        if m is None or m.end() == pos:
            raise ExpressionError(f"{pos}. karakter anlaşılamadı: {text[pos:pos + 10]!r}")
        out.append(m.group(1) or m.group(2))
        pos = m.end()
    return out


class _P:
    def __init__(self, toks: list[str]) -> None:
        self.t = toks
        self.i = 0

    def peek(self) -> str | None:
        return self.t[self.i] if self.i < len(self.t) else None

    def take(self) -> str:
        tok = self.peek()
        if tok is None:
            raise ExpressionError("ifade erken bitti")
        self.i += 1
        return tok

    def sum(self) -> Tree:
        n = self.prod()
        while self.peek() in ("+", "-"):
            op = self.take()
            n = OpNode(op, n, self.prod())
        return n

    def prod(self) -> Tree:
        n = self.power()
        while self.peek() in ("*", "/"):
            op = self.take()
            n = OpNode(op, n, self.power())
        return n

    def power(self) -> Tree:
        base = self.unary()
        if self.peek() == "^":
            self.take()
            return OpNode("^", base, self.power())
        return base

    def unary(self) -> Tree:
        if self.peek() == "-":
            self.take()
            inner = self.unary()
            if isinstance(inner, Lit):
                return Lit(-inner.value)
            return OpNode("-", Lit(0), inner)
        return self.atom()

    def atom(self) -> Tree:
        tok = self.take()
        if tok == "(":
            n = self.sum()
            if self.take() != ")":
                raise ExpressionError("')' bekleniyordu")
            return n
        if tok[0].isdigit():
            return Lit(float(tok) if "." in tok else int(tok))
        raise ExpressionError(f"beklenmeyen simge: {tok!r}")


def parse_expression(text: str) -> Tree:
    if len(text) > MAX_EXPR_LEN:
        raise ExpressionError("ifade çok uzun")
    p = _P(_tokens(text))
    tree = p.sum()
    if p.peek() is not None:
        raise ExpressionError(f"fazladan simge: {p.peek()!r}")
    return tree
