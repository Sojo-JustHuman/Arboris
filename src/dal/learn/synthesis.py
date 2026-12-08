"""Soyutlama: biriken olgulardan kalıp (formül) çıkarmak.

A2'nin dürüst sonucu: ara değer birleştirmesi bilinen aralığın *dışına* çıkamaz.
Olgular ``2#3=8, 4#5=24, 7#2=56 ...`` diye birikirken bunları tek tek saklamak ya da
komşulardan tahmin etmek yerine, hepsini açıklayan en küçük ifade aranır
(``a*b + a``). Bulunan ifade güvenli ifade dilinde yazılır, bir **aday kalıp dalı**
olur ve aralık dışındaki sorularda doğrulayıcıyla sınanarak güven kazanır.

Arama, aşağıdan yukarı numaralandırmadır (bottom-up enumerative synthesis):

* yapraklar: değişkenler (``a``, ``b``) ve küçük sabitler (1, 2, 3);
* işlemler: ``+ - *`` — ifade dilinin kendi ilkelleri;
* boyut sırasıyla ilerlenir, bu yüzden bulunan ilk ifade en küçüğüdür (Occam);
* **gözlemsel denklik budaması**: örnek noktalarda aynı değerleri veren iki ifade
  arama için aynıdır, yalnızca ilki tutulur. Arama alanını üstel olmaktan kurtaran budur.

Hiçbir tek ifade bütün olguları açıklamıyorsa **koşullu kalıp** aranır: olguların bir
kısmını açıklayan ifade ile bu kısmı ayıran koşul (``koşul keşfi``) birlikte bulunur.
Örneğin ``a $ b`` için ``a - b`` (``a >= b`` iken) ve ``b - a`` (``a <= b`` iken).

İfade dilinin kendi ilkelleri (``+ - * /``) için formül aranmaz: ``a * b`` kalıbı
çarpmayı açıklamaz, yalnızca ana makinenin çarpmasına devreder. Soyutlama, ilkellerin
*ötesindeki* işlemler içindir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: learn.conditions
    Kullananlar: dil.sohbet, pipeline.learner
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from dal.learn.conditions import Example, find_condition

PRIMITIVE_OPS = frozenset({"+", "-", "*", "/"})
_OPS = ("+", "-", "*")
_PREC = {"+": 1, "-": 1, "*": 2}

Point = tuple[Mapping[str, object], float]


@dataclass(frozen=True, slots=True)
class _Term:
    text: str
    prec: int  # 3: yaprak
    size: int
    values: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class Piece:
    """Bir kalıp parçası: ``formula``, ``condition`` sağlandığında (boşsa her zaman)."""

    formula: str
    condition: str
    covers: int


def _wrap(t: _Term, need: int, right: bool) -> str:
    return f"({t.text})" if t.prec < need or (right and t.prec == need) else t.text


def _combine(op: str, x: _Term, y: _Term) -> _Term | None:
    vals = []
    for p, q in zip(x.values, y.values, strict=True):
        v = p + q if op == "+" else p - q if op == "-" else p * q
        if not math.isfinite(v) or abs(v) > 1e15:
            return None
        vals.append(v)
    prec = _PREC[op]
    text = f"{_wrap(x, prec, False)} {op} {_wrap(y, prec, op == '-')}"
    return _Term(text, prec, x.size + y.size + 1, tuple(vals))


def _key(values: Sequence[float]) -> tuple[float, ...]:
    return tuple(round(v, 9) for v in values)


def enumerate_terms(points: Sequence[Point], variables: Sequence[str],
                    consts: Sequence[float] = (1, 2, 3), max_size: int = 9,
                    budget: int = 60_000) -> list[_Term]:
    """Gözlemsel olarak birbirinden farklı bütün ifadeler, boyut sırasıyla."""
    by_size: dict[int, list[_Term]] = {1: []}
    seen: set[tuple[float, ...]] = set()
    out: list[_Term] = []

    def add(t: _Term) -> None:
        k = _key(t.values)
        if k in seen:
            return
        seen.add(k)
        by_size.setdefault(t.size, []).append(t)
        out.append(t)

    for v in variables:
        add(_Term(v, 3, 1, tuple(float(p[0][v]) for p in points)))  # type: ignore[arg-type]
    for c in consts:
        add(_Term(_fmt(c), 3, 1, tuple(float(c) for _ in points)))
    for size in range(3, max_size + 1, 2):
        for ls in range(1, size - 1, 2):
            rs = size - 1 - ls
            for op in _OPS:
                if op in ("+", "*") and ls > rs:
                    continue  # değişmeli işlemde (büyük, küçük) sırası (küçük, büyük) ile aynı
                for x in by_size.get(ls, ()):
                    for y in by_size.get(rs, ()):
                        t = _combine(op, x, y)
                        if t is not None:
                            add(t)
                        if len(out) >= budget:
                            return out
    return out


def _fmt(c: float) -> str:
    return str(int(c)) if float(c).is_integer() else repr(float(c))


def synthesize(points: Sequence[Point], variables: Sequence[str] = ("a", "b"),
               max_size: int = 9, budget: int = 60_000) -> str | None:
    """Bütün noktaları tam olarak açıklayan en küçük ifade."""
    if not points:
        return None
    target = _key([p[1] for p in points])
    for t in enumerate_terms(points, variables, max_size=max_size, budget=budget):
        if _key(t.values) == target:
            return t.text
    return None


def synthesize_pieces(points: Sequence[Point], variables: Sequence[str] = ("a", "b"),
                      cond_vars: Sequence[str] | None = None, max_pieces: int = 3,
                      min_cover: int = 4, max_size: int = 9,
                      budget: int = 60_000) -> list[Piece]:
    """Tek ifade, yoksa koşullu parçalar. Hiçbir şey bulunamazsa boş liste.

    Her parça için: kalan noktaların en çoğunu açıklayan ifade seçilir, sonra bu ifadenin
    *doğru olduğu* noktaları *yanlış olduğu* noktalardan ayıran koşul aranır. Koşul
    bulunamazsa parça kabul edilmez: açıklanamayan bir uyum tesadüftür.
    """
    if len(points) < min_cover:
        return []
    terms = enumerate_terms(points, variables, max_size=max_size, budget=budget)
    target = [p[1] for p in points]
    for t in terms:
        if _key(t.values) == _key(target):
            return [Piece(t.text, "", len(points))]
    cvars = list(cond_vars or variables)
    masks = []
    for t in terms:
        m = 0
        for i, (v, y) in enumerate(zip(t.values, target, strict=True)):
            if abs(v - y) <= 1e-9 * max(1.0, abs(y)):
                m |= 1 << i
        masks.append(m)
    pieces: list[Piece] = []
    remaining = (1 << len(points)) - 1
    while remaining and len(pieces) < max_pieces:
        order = sorted(range(len(terms)), key=lambda k: (-bin(masks[k] & remaining).count("1"),
                                                         terms[k].size))
        placed = False
        for k in order[:20]:
            cover = masks[k] & remaining
            if bin(cover).count("1") < min_cover:
                break
            # Ayıran koşul: bu ifadenin doğru olduğu bütün noktalar ve yanlış olduğu noktalar
            examples = [Example(dict(p[0]), bool(masks[k] >> i & 1)) for i, p in enumerate(points)]
            cond = find_condition(examples, cvars)
            if cond is None:
                continue
            pieces.append(Piece(terms[k].text, cond.expr, bin(masks[k]).count("1")))
            remaining &= ~masks[k]
            placed = True
            break
        if not placed:
            break
    return pieces if not remaining else []
