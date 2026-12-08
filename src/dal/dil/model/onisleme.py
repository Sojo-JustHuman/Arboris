"""Öğrenilmiş anlayıcının girdi ve çıktı dili. PyTorch gerektirmez.

**Girdi.** Cümledeki sayılar kurallarla (doğrulanmış okuyucu: ``anlama.tokenize``) bulunur ve
yer tutucuya çevrilir; ek korunur, çünkü işlenenin rolünü ek taşır::

    "1000'den bir çıkar"        →  "§1'den §2 cikar"      sayılar: [1000, 1]
    "bin iki yüz otuz dördü"   →  "§1'u"                 sayılar: [1234]

Metin Türkçe karaktersiz biçime indirilir (``fold``). Model sayıları hiç görmez, yalnızca
*hangi sayının hangi rolde olduğunu* söyler. Bu yüzden yapısı gereği sayı uyduramaz.

**Çıktı.** Niyetin kısa bir simge dizisi::

    hesap * s1 s2              {"niyet":"hesap","islem":"*","a":<1.sayı>,"b":<2.sayı>}
    hesap / onceki k2          "peki bunun yarısı?"  (k2, k3: karesi/küpü/yarısı için sabitler)
    ifade ( s1 + s2 ) * s3     çok işlemli hesap
    iddia # s1 s2 s3           kip false hesap * s1 s2       duzeltme s1       bilinmiyor

**Kısıtlı çözme.** ``Dilbilgisi.izinli`` her adımda geçerli bir sonraki simge kümesi verir;
model yalnızca bunlar arasından seçer. Çıktı her zaman şemaya uyar ve yalnızca cümlede gerçekten
bulunan sayılara başvurur.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.anlama, dil.metin, dil.sema
    Kullananlar: dil.model.anlayici, dil.model.egit, onegitim.anlama
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from dal.dil.anlama import USER_OP_SYMBOLS, ayir, tokenize
from dal.dil.metin import fold
from dal.dil.sema import NIYETLER, ONCEKI, ifade_kanonik

SLOT_MAX = 8
BOS, EOS, PAD = "<bas>", "<son>", "<bos>"
OPS = ("+", "-", "*", "/", "^")
USER_OPS = tuple(USER_OP_SYMBOLS)
SABITLER = {"k2": 2, "k3": 3}
SLOTS = tuple(f"s{i}" for i in range(1, SLOT_MAX + 1))
OPERAND = (*SLOTS, ONCEKI, *SABITLER)
_SIMPLE = ("onay", "koken", "yetenek", "kimsin", "selam", "tesekkur", "veda", "icat", "unut", "bilinmiyor")
CIKTI_SOZLUK: tuple[str, ...] = (PAD, BOS, EOS, *NIYETLER, "ifade", *OPS, *USER_OPS, *OPERAND, "(", ")",
                                 "true", "false")
MAX_OUT = 40


# ------------------------------------------------------------------ girdi
@dataclass(frozen=True, slots=True)
class Girdi:
    metin: str  # yer tutuculu, Türkçe karaktersiz
    sayilar: tuple[Any, ...]


def girdi(metin: str) -> Girdi:
    low = ayir(metin)  # tokenize'ın konumları bu metne göredir
    nums = [t for t in tokenize(metin) if t.kind == "num" and t.start >= 0][:SLOT_MAX]
    out: list[str] = []
    pos = 0
    for k, t in enumerate(nums, 1):
        out.append(fold(low[pos:t.start]))
        span = fold(low[t.start:t.end])
        suffix = _suffix(span)
        out.append(f"§{k}" + (f"'{suffix}" if suffix else ""))
        pos = t.end
    out.append(fold(low[pos:]))
    return Girdi(" ".join("".join(out).split()), tuple(t.value for t in nums))


def _suffix(span: str) -> str:
    """Sayının aldığı ek: "1000'den" → "den", "dordu" → "u", "on iki" → ""."""
    from dal.dil.metin import _segment

    if span[:1].isdigit():
        i = 0
        while i < len(span) and (span[i].isdigit() or span[i] in ".,"):
            i += 1
        return span[i:].lstrip("'’")
    last = span.split()[-1]
    seg = _segment(last)
    return seg[1].lstrip("'’") if seg else ""


# ------------------------------------------------------------------ çıktı: niyet ↔ simge dizisi
class Uyusmaz(ValueError):
    """Hedef niyet bu girdinin sayılarıyla ifade edilemiyor (ör. sayı cümlede yok)."""


def dogrusal(hedef: dict[str, Any], sayilar: tuple[Any, ...]) -> list[str]:
    """Hedef niyeti simge dizisine çevirir; sayılar yer tutucularla eşlenir."""
    used: set[int] = set()

    def operand(v: Any) -> str:
        if v == ONCEKI:
            return ONCEKI
        for i, x in enumerate(sayilar):
            if i not in used and x == v and not isinstance(x, bool):
                used.add(i)
                return SLOTS[i]
        for name, c in SABITLER.items():
            if v == c:
                return name
        raise Uyusmaz(f"{v} cümledeki sayılarda yok")

    def hesap(d: dict[str, Any]) -> list[str]:
        if "ifade" in d:
            k = ifade_kanonik(d["ifade"])
            if not isinstance(k, str):
                return ["hesap", k[0], operand(k[1]), operand(k[2])]
            return ["ifade", *_ifade_tokens(k, operand)]
        return ["hesap", d["islem"], operand(d["a"]), operand(d["b"])]

    kind = hedef["niyet"]
    if kind == "hesap":
        return hesap(hedef)
    if kind == "iddia":
        return ["iddia", hedef["islem"], operand(hedef["a"]), operand(hedef["b"]), operand(hedef["deger"])]
    if kind == "duzeltme":
        return ["duzeltme"] + ([operand(hedef["deger"])] if "deger" in hedef else [])
    if kind in ("aciklama", "guven"):
        return [kind] + (hesap(hedef["soru"]) if "soru" in hedef else [])
    if kind == "kip":
        return ["kip", "true" if hedef["hesap"] else "false"] + (hesap(hedef["soru"]) if "soru" in hedef else [])
    if kind == "genelle":
        return ["genelle"] + ([hedef["islem"]] if "islem" in hedef else [])
    return [kind]


def _ifade_tokens(text: str, operand: Any) -> list[str]:
    out: list[str] = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch in "()+*/^":
            out.append(ch)
            i += 1
        elif ch == "-" and (not out or out[-1] in ("(", *OPS)):
            j = i + 1
            while j < len(text) and (text[j].isdigit() or text[j] == "."):
                j += 1
            out.append(operand(_num(text[i:j])))
            i = j
        elif ch == "-":
            out.append("-")
            i += 1
        else:
            j = i
            while j < len(text) and (text[j].isdigit() or text[j] == "."):
                j += 1
            out.append(operand(_num(text[i:j])))
            i = j
    return out


def _num(s: str) -> int | float:
    v = float(s)
    return int(v) if v.is_integer() and "." not in s else v


def geri(simgeler: list[str], sayilar: tuple[Any, ...]) -> dict[str, Any]:
    """Simge dizisinden niyet sözlüğü (``"onceki"`` olduğu gibi kalır)."""
    it = iter(simgeler)

    def val(tok: str) -> Any:
        if tok == ONCEKI:
            return ONCEKI
        if tok in SABITLER:
            return SABITLER[tok]
        return sayilar[SLOTS.index(tok)]

    def hesap(first: str, rest: list[str]) -> dict[str, Any]:
        if first == "ifade":
            parts = []
            for t in rest:
                if t in OPERAND:
                    v = val(t)
                    if v == ONCEKI:
                        raise ValueError("ifade içinde gönderme desteklenmiyor")
                    parts.append(f"({v})" if isinstance(v, (int, float)) and v < 0 else str(v))
                else:
                    parts.append(t)
            return {"niyet": "hesap", "ifade": "".join(parts)}
        return {"niyet": "hesap", "islem": rest[0], "a": val(rest[1]), "b": val(rest[2])}

    toks = list(it)
    kind = toks[0]
    if kind in ("hesap", "ifade"):
        return hesap(kind, toks[1:])
    if kind == "iddia":
        return {"niyet": "iddia", "islem": toks[1], "a": val(toks[2]), "b": val(toks[3]), "deger": val(toks[4])}
    if kind == "duzeltme":
        return {"niyet": "duzeltme", **({"deger": val(toks[1])} if len(toks) > 1 else {})}
    if kind in ("aciklama", "guven"):
        return {"niyet": kind, **({"soru": hesap(toks[1], toks[2:])} if len(toks) > 1 else {})}
    if kind == "kip":
        d: dict[str, Any] = {"niyet": "kip", "hesap": toks[1] == "true"}
        if len(toks) > 2:
            d["soru"] = hesap(toks[2], toks[3:])
        return d
    if kind == "genelle":
        return {"niyet": "genelle", **({"islem": toks[1]} if len(toks) > 1 else {})}
    return {"niyet": kind}


# ------------------------------------------------------------------ kısıtlı çözme
class Dilbilgisi:
    """Geçerli simge dizilerinin dilbilgisi. ``izinli(önek)``: sıradaki geçerli simgeler."""

    def __init__(self, n_sayi: int) -> None:
        self.operands = (*SLOTS[: n_sayi], ONCEKI, *SABITLER)

    def izinli(self, p: list[str]) -> set[str]:
        if not p:
            return {*(n for n in NIYETLER if n != "hesap"), "hesap", "ifade"}
        kind = p[0]
        if kind in _SIMPLE:
            return {EOS}
        if kind in ("hesap", "ifade"):
            return self._hesap(p)
        if kind == "iddia":
            if len(p) == 1:
                return {*OPS, *USER_OPS}
            return set(self.operands) - {ONCEKI} if len(p) < 5 else {EOS}
        if kind == "duzeltme":
            return ({*SLOTS[: len(self.operands) - 3], EOS}) if len(p) == 1 else {EOS}
        if kind == "genelle":
            return {*USER_OPS, EOS} if len(p) == 1 else {EOS}
        if kind in ("aciklama", "guven"):
            if len(p) == 1:
                return {"hesap", "ifade", EOS}
            return self._hesap(p[1:])
        if kind == "kip":
            if len(p) == 1:
                return {"true", "false"}
            if len(p) == 2:
                return {"hesap", "ifade", EOS}
            return self._hesap(p[2:])
        return {EOS}

    def _hesap(self, p: list[str]) -> set[str]:
        if p[0] == "hesap":
            if len(p) == 1:
                return {*OPS, *USER_OPS}
            if len(p) < 4:
                return set(self.operands)
            return {EOS}
        # ifade: dengeli parantez, işlenen ve işleç sırası
        body = p[1:]
        if len(body) >= MAX_OUT - 3:
            return {EOS} if _complete(body) else {")"} if _depth(body) > 0 else {EOS}
        nums = set(self.operands) - {ONCEKI}
        if not body or body[-1] in ("(", *OPS):
            return nums | {"("}
        allowed = set(OPS)
        if _depth(body) > 0:
            allowed.add(")")
        elif sum(1 for t in body if t in OPS) >= 2:
            allowed.add(EOS)  # tek işlemli ifade "hesap" biçimiyle yazılır
        return allowed


def _depth(body: list[str]) -> int:
    return body.count("(") - body.count(")")


def _complete(body: list[str]) -> bool:
    return bool(body) and body[-1] not in ("(", *OPS) and _depth(body) == 0


__all__ = ["BOS", "CIKTI_SOZLUK", "EOS", "PAD", "Dilbilgisi", "Girdi", "Uyusmaz", "dogrusal", "geri", "girdi"]
