"""Koşul keşfi (tasarım belgesi, bölüm 12).

Bir kural bazı örneklerde doğru, bazılarında yanlış çıkıyorsa sistem "hangisi
doğru?" diye sormaz; **"bu iki grubu ayıran, henüz bilmediğim koşul ne?"** diye
sorar. Koşul, sınır ifade dilinde aranır; böylece bulunan koşul doğrudan dalın
yeni sınırı olur, okunabilir ve paylaşılabilir.

Arama:

1. Bağlamdaki değişkenlerden atomlar üretilir: sayısal eşikler (``a >= 3.5``),
   değişken karşılaştırmaları (``a >= b``, ``a == b``), doğru/yanlış testleri
   (``a_tam == true``). Eşikler gözlenen değerlerin orta noktalarıdır.
2. Yalnızca **tüm doğru örneklerde tutan** atomlar aday olur.
3. Açgözlü birleştirme: kalan yanlış örneklerden en çoğunu dışlayan atom ``and``
   ile eklenir; yanlış örnek kalmayınca durulur (klasik kapsama araması).
4. **Genelleştirme.** Açgözlü arama dar eşikler seçer (az örnekte ``b >= 10.5`` gibi
   tesadüfi bir açıklama). Bu yüzden her eşik, koşul hâlâ tüm yanlışları dışlarken
   gidebildiği en gevşek değere çekilir ve o aralıktaki en basit sayı (tercihen 0)
   seçilir. Gereksiz kalan atom atılır. Bu, "tutarlı hipotezlerin en geneli" ilkesidir.
5. Koşul, aramada kullanılmamış örneklerle doğrulanır; tutmazsa reddedilir.

Atomların doğruluk değerleri bit dizileri olarak tutulur; arama binlerce atomda
milisaniyeler sürer.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.expr
    Kullananlar: learn.synthesis, pipeline.learner
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from dal.core.expr import EvalError, compile_expr

MAX_THRESHOLDS = 24


@dataclass(frozen=True, slots=True)
class Example:
    ctx: Mapping[str, object]
    ok: bool


@dataclass(frozen=True, slots=True)
class Condition:
    expr: str
    atoms: tuple[str, ...]
    positives: int
    negatives: int


def _fmt(x: float) -> str:
    return repr(int(x)) if float(x).is_integer() else repr(round(float(x), 6))


def candidate_atoms(examples: Sequence[Example], variables: Sequence[str]) -> list[str]:
    atoms: list[str] = []
    numeric: list[str] = []
    for v in variables:
        vals = [e.ctx.get(v) for e in examples]
        if all(isinstance(x, bool) for x in vals):
            atoms += [f"{v} == true", f"{v} == false"]
            continue
        nums = sorted({float(x) for x in vals if isinstance(x, (int, float)) and not isinstance(x, bool)})
        if len(nums) < 2:
            continue
        numeric.append(v)
        mids = [(lo + hi) / 2 for lo, hi in itertools.pairwise(nums)]
        if len(mids) > MAX_THRESHOLDS:
            step = len(mids) / MAX_THRESHOLDS
            mids = [mids[int(i * step)] for i in range(MAX_THRESHOLDS)]
        for m in mids:
            atoms += [f"{v} >= {_fmt(m)}", f"{v} <= {_fmt(m)}"]
        atoms += [f"{v} >= 0", f"{v} <= 0", f"{v} != 0"]
    for i, x in enumerate(numeric):
        for y in numeric[i + 1:]:
            atoms += [f"{x} >= {y}", f"{x} <= {y}", f"{x} == {y}", f"{x} != {y}"]
    return atoms


def _bits(atom: str, examples: Sequence[Example]) -> int:
    e = compile_expr(atom)
    out = 0
    for i, ex in enumerate(examples):
        try:
            if e.evaluate_bool(ex.ctx):
                out |= 1 << i
        except EvalError:
            pass
    return out


def _parse_threshold(atom: str) -> tuple[str, str, float] | None:
    parts = atom.split(" ")
    if len(parts) == 3 and parts[1] in (">=", "<="):
        try:
            return parts[0], parts[1], float(parts[2])
        except ValueError:
            return None
    return None


def _simplest(lo_excl: float, hi_incl: float) -> float:
    """``lo < x <= hi`` aralığındaki en basit sayı: 0, sonra sıfıra en yakın tam sayı."""
    if lo_excl < 0 <= hi_incl:
        return 0.0
    cand = math.floor(lo_excl) + 1 if lo_excl >= 0 else math.ceil(hi_incl)
    if lo_excl < cand <= hi_incl:
        return float(cand)
    return (lo_excl + hi_incl) / 2


def _generalize(chosen: list[str], examples: Sequence[Example], pos: int, neg: int) -> list[str]:
    out = list(chosen)
    for idx in range(len(out)):
        others = (1 << len(examples)) - 1
        for j, a in enumerate(out):
            if j != idx and a:
                others &= _bits(a, examples)
        must_exclude = neg & others  # bu atom olmasa geçecek yanlış örnekler
        if not must_exclude:
            out[idx] = ""  # gereksiz
            continue
        parsed = _parse_threshold(out[idx])
        if parsed is None:
            continue
        var, op, _ = parsed
        vals_neg = [float(examples[i].ctx[var]) for i in range(len(examples))  # type: ignore[arg-type]
                    if must_exclude >> i & 1]
        vals_pos = [float(examples[i].ctx[var]) for i in range(len(examples))  # type: ignore[arg-type]
                    if pos >> i & 1]
        if op == ">=":
            t = _simplest(max(vals_neg), min(vals_pos))
        else:
            t = -_simplest(-min(vals_neg), -max(vals_pos))
        out[idx] = f"{var} {op} {_fmt(t)}"
    return [a for a in out if a]


def _tier(atom: str) -> int:
    """Atomun basitlik düzeyi: 0 doğru/yanlış testi ya da 0 eşiği; 1 iki değişkenin
    karşılaştırılması; 2 veriden seçilmiş eşik."""
    parts = atom.split(" ")
    if parts[-1] in ("true", "false", "0"):
        return 0
    return 1 if not _is_number(parts[-1]) else 2


def _close(atoms: list[str], examples: Sequence[Example], covered: int, table: dict[str, int]) -> list[str]:
    """Dalın kapsadığı doğruların hepsinde sağlanan tür testlerini (``x == true``) ekler.

    Occam basit açıklamayı seçer ama sınır güvenlik içindir: veride hiç ondalıklı yanlış
    örnek görülmediği için düşen bir ``tam`` testi, ilk ondalıklı soruda yanlış cevap
    demektir. Tür testleri doğruları daraltmaz, yalnızca görülmemiş türleri dışarıda tutar.
    """
    out = list(atoms)
    for a, bits in table.items():
        if a.endswith("== true") and a not in out and covered & bits == covered:
            out.append(a)
    return out


def _is_number(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True


def _gain(a: str, table: dict[str, int], cov_p: int, cov_n: int) -> tuple[float, int]:
    """FOIL kazancı: doğruları koruyup yanlışları ayıklayan atom öne geçer."""
    p0, n0 = bin(cov_p).count("1"), bin(cov_n).count("1")
    bits = table[a]
    p1 = bin(cov_p & bits).count("1")
    n1 = bin(cov_n & bits).count("1")
    gain = p1 * (math.log2(p1 / (p1 + n1)) - math.log2(p0 / (p0 + n0)))
    return (round(gain, 9), -len(a))


def _useful(table: dict[str, int], cov_p: int, cov_n: int) -> list[str]:
    return [a for a in table if cov_n & ~table[a] and cov_p & table[a]]


def _greedy(pos: int, neg: int, table: dict[str, int], max_atoms: int,
            first: str | None) -> tuple[list[str], int] | None:
    chosen: list[str] = []
    cov_p, cov_n = pos, neg
    while cov_n and len(chosen) < max_atoms:
        if first is not None and not chosen:
            best = first
        else:
            useful = _useful(table, cov_p, cov_n)
            if not useful:
                return None
            p_, n_ = cov_p, cov_n
            best = max(useful, key=lambda a: _gain(a, table, p_, n_))
        chosen.append(best)
        cov_p &= table[best]
        cov_n &= table[best]
    if cov_n or not cov_p:
        return None
    return chosen, cov_p


def _clause(pos: int, neg: int, table: dict[str, int], max_atoms: int,
            restarts: int = 6) -> tuple[list[str], int] | None:
    """Hiç yanlış örnek içermeyen, olabildiğince çok doğru örneği kapsayan bir ``and`` zinciri.

    Açgözlü arama ilk seçimde yanılabilir (en çok yanlışı eleyen atom, doğruların yarısını
    da kaybettirebilir). Bu yüzden en iyi birkaç ilk atomla yeniden başlanır ve en çok
    doğruyu kapsayan (eşitlikte en kısa) zincir seçilir.
    """
    useful = _useful(table, pos, neg)
    firsts = sorted(useful, key=lambda a: _gain(a, table, pos, neg), reverse=True)[:restarts]
    best: tuple[list[str], int] | None = None
    for first in firsts:
        found = _greedy(pos, neg, table, max_atoms, first)
        if found is None:
            continue
        if best is None or (bin(found[1]).count("1"), -len(found[0])) > (bin(best[1]).count("1"),
                                                                           -len(best[0])):
            best = found
    return best


def _search(examples: Sequence[Example], table: dict[str, int], max_atoms: int,
            max_clauses: int) -> list[list[str]] | None:
    pos = sum(1 << i for i, e in enumerate(examples) if e.ok)
    neg = sum(1 << i for i, e in enumerate(examples) if not e.ok)
    clauses: list[list[str]] = []
    remaining = pos
    while remaining and len(clauses) < max_clauses:
        found = _clause(remaining, neg, table, max_atoms)
        if found is None:
            return None
        atoms, covered = found
        clauses.append(_close(_generalize(atoms, examples, covered, neg), examples, covered, table))
        remaining &= ~covered
    if remaining:
        return None
    # Başka dalların zaten açıkladığı örnekleri açıklayan dal gereksizdir; birkaç tesadüfi
    # örneği tek başına açıklayan dal ise ezberdir, koşul değil.
    floor = max(3, bin(pos).count("1") // 10)
    cover = [_bits(" and ".join(c), examples) & pos for c in clauses]
    keep = list(range(len(clauses)))
    for i in sorted(keep, key=lambda k: bin(cover[k]).count("1")):
        rest = 0
        for j in keep:
            if j != i:
                rest |= cover[j]
        unique = cover[i] & ~rest
        if not unique:
            keep.remove(i)
        elif bin(unique).count("1") < floor and len(keep) > 1:
            return None
    return [clauses[i] for i in keep]


def find_condition(examples: Sequence[Example], variables: Sequence[str],
                   max_atoms: int = 4, max_clauses: int = 2) -> Condition | None:
    """Doğruları kapsayan, yanlışların hiçbirini kapsamayan en basit koşul.

    Koşul en fazla ``max_clauses`` ``and`` zincirinin ``or``'udur (ör. çarpmada işaret:
    iki sayı da negatif değil *ya da* ikisi de pozitif değil). Önce yalnızca en basit
    atomlarla (doğru/yanlış testleri, 0 eşikleri) aranır; bulunamazsa değişken
    karşılaştırmaları, en son veriden seçilmiş eşikler eklenir.
    Occam'ın usturası: basit açıklama varken tesadüfi eşik seçilmez.
    """
    pos = sum(1 << i for i, e in enumerate(examples) if e.ok)
    neg = sum(1 << i for i, e in enumerate(examples) if not e.ok)
    if not pos or not neg:
        return None
    full = {a: _bits(a, examples) for a in candidate_atoms(examples, variables)}
    tiers = [{a: b for a, b in full.items() if _tier(a) <= t} for t in (0, 1, 2)]
    for table in tiers:
        clauses = _search(examples, table, max_atoms, max_clauses)
        if clauses is None:
            continue
        parts = [" and ".join(c) for c in clauses]
        expr = parts[0] if len(parts) == 1 else " or ".join(f"({p})" for p in parts)
        check = _bits(expr, examples)
        if check & pos == pos and not check & neg:
            atoms = tuple(a for c in clauses for a in c)
            return Condition(expr, atoms, bin(pos).count("1"), bin(neg).count("1"))
    return None


def holds(expr: str, ctx: Mapping[str, object]) -> bool:
    try:
        return compile_expr(expr).evaluate_bool(ctx)
    except EvalError:
        return False


def validate(cond: Condition, held_out: Sequence[Example]) -> bool:
    """Ayrılmış örneklerde koşul doğruları kapsamalı, yanlışları dışlamalı."""
    return all(holds(cond.expr, e.ctx) == e.ok for e in held_out)
