"""Niyet şeması: bir cümlenin anlamının tek ve kanonik JSON biçimi.

Bu biçim, eğitilecek anlama modelinin **hedef çıktısıdır**. Kural tabanlı anlayıcı, dil modeli
bağlantısı, veri üreteci ve değerlendirme düzeneği hepsi bu şemayı kullanır; böylece farklı
anlayıcılar aynı ölçütle karşılaştırılabilir.

Örnekler::

    {"niyet": "hesap", "islem": "*", "a": 12, "b": 7}
    {"niyet": "hesap", "ifade": "(3+4)*5"}
    {"niyet": "hesap", "islem": "*", "a": "onceki", "b": 3}      # "bunu 3 ile çarp"
    {"niyet": "iddia", "islem": "#", "a": 3, "b": 4, "deger": 15}
    {"niyet": "duzeltme", "deger": 56}
    {"niyet": "kip", "hesap": false, "soru": {"niyet": "hesap", ...}}
    {"niyet": "bilinmiyor"}                                      # alan dışı: tahmin yok

Kanonik biçim: anahtarlar sabit sırada, sayılar tam değerliyse tam sayı. İki niyet ancak
kanonik biçimleri aynıysa aynıdır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.anlama, math.expression
    Kullananlar: dil.degerlendir, dil.etiketle, dil.llm, dil.model.anlayici, dil.model.egit,
        dil.model.onisleme, dil.sohbet, dil.uretec, onegitim.anlama, onegitim.deney
"""

from __future__ import annotations

import json
import math
import re
from typing import Any

from dal.dil.anlama import (
    USER_OP_SYMBOLS,
    Acikla,
    Anlamadim,
    BilgiSor,
    Duzeltme,
    Genelle,
    Guven,
    Hesap,
    Icat,
    Iddia,
    Kimsin,
    Kip,
    KodAcikla,
    KodIste,
    Koken,
    Niyet,
    Onay,
    Selam,
    Tesekkur,
    Unut,
    Veda,
    Yetenek,
)

NIYETLER = ("hesap", "iddia", "duzeltme", "onay", "aciklama", "guven", "koken", "yetenek", "kimsin",
            "selam", "tesekkur", "veda", "kip", "icat", "genelle", "unut", "bilinmiyor")
ISLEMLER = ("+", "-", "*", "/", "^", *USER_OP_SYMBOLS)
ONCEKI = "onceki"
_SIMPLE: dict[str, type] = {"onay": Onay, "koken": Koken, "yetenek": Yetenek, "kimsin": Kimsin,
                            "selam": Selam, "tesekkur": Tesekkur, "veda": Veda, "icat": Icat, "unut": Unut}
_SIMPLE_NAME = {v: k for k, v in _SIMPLE.items()}
_ORDER = ("niyet", "islem", "a", "b", "ifade", "deger", "hesap", "soru")
_IFADE = re.compile(r"^[\d.+\-*/^()]{1,200}$")


def _canon_num(v: Any, onceki: Any = None) -> Any:
    if onceki is not None and v == onceki and not isinstance(v, bool):
        return ONCEKI
    if isinstance(v, float) and v.is_integer() and abs(v) < 2**53:
        return int(v)
    return v


_PREC = {"+": 1, "-": 1, "*": 2, "/": 2, "^": 3}


def ifade_kanonik(text: str) -> str | tuple[str, Any, Any]:
    """İfadenin kanonik yazımı (gereksiz parantez yok). Tek işlem ve iki sayıysa ``(op, a, b)``."""
    from dal.math.expression import Lit, OpNode, parse_expression

    tree = parse_expression(text)

    def lit(v: Any) -> str:
        v = _canon_num(v)
        return f"({v})" if isinstance(v, (int, float)) and v < 0 else repr(v) if isinstance(v, float) else str(v)

    def render(t: Any, parent: int = 0, right: bool = False) -> str:
        if isinstance(t, Lit):
            return lit(t.value)
        p = _PREC[t.op]
        inner = f"{render(t.left, p, False)}{t.op}{render(t.right, p, True)}"
        need = p < parent or (p == parent and (right != (t.op == "^")))
        return f"({inner})" if need else inner

    if isinstance(tree, OpNode) and isinstance(tree.left, Lit) and isinstance(tree.right, Lit):
        return tree.op, _canon_num(tree.left.value), _canon_num(tree.right.value)
    return render(tree)


def niyet_json(n: Niyet, onceki: Any = None) -> dict[str, Any]:
    """Niyetin kanonik biçimi. ``onceki``: "bunu/sonucu" gönderme değeri (o değer ``"onceki"`` yazılır)."""
    def c(v: Any) -> Any:
        return _canon_num(v, onceki)

    d: dict[str, Any]
    if isinstance(n, BilgiSor):
        return {"niyet": "bilgi", "tur": n.tur, "konu": n.konu}
    if isinstance(n, KodIste):
        return {"niyet": "kod", "dil": n.dil, "ornek": len(n.ornekler)}
    if isinstance(n, KodAcikla):
        return {"niyet": "kod_acikla", "ad": n.ad, "satir": n.kaynak.count("\n") + 1 if n.kaynak else 0}
    if isinstance(n, Hesap):
        if n.ifade:
            k = ifade_kanonik(n.ifade)
            d = {"niyet": "hesap", "ifade": k} if isinstance(k, str) else \
                {"niyet": "hesap", "islem": k[0], "a": c(k[1]), "b": c(k[2])}
        else:
            d = {"niyet": "hesap", "islem": n.op, "a": c(n.a), "b": c(n.b)}
    elif isinstance(n, Iddia):
        d = {"niyet": "iddia", "islem": n.op, "a": c(n.a), "b": c(n.b), "deger": c(n.deger)}
    elif isinstance(n, Duzeltme):
        d = {"niyet": "duzeltme"} if n.deger is None else {"niyet": "duzeltme", "deger": _canon_num(n.deger)}
    elif isinstance(n, (Acikla, Guven)):
        d = {"niyet": "aciklama" if isinstance(n, Acikla) else "guven"}
        if n.soru is not None:
            d["soru"] = niyet_json(n.soru, onceki)
    elif isinstance(n, Kip):
        d = {"niyet": "kip", "hesap": n.hesap}
        if n.sonra is not None:
            d["soru"] = niyet_json(n.sonra, onceki)
    elif isinstance(n, Genelle):
        d = {"niyet": "genelle", "islem": n.op} if n.op else {"niyet": "genelle"}
    elif isinstance(n, Anlamadim):
        d = {"niyet": "bilinmiyor"}
    else:
        d = {"niyet": _SIMPLE_NAME[type(n)]}
    return {k: d[k] for k in _ORDER if k in d}


def dumps(n: Niyet | dict[str, Any], onceki: Any = None) -> str:
    d = n if isinstance(n, dict) else niyet_json(n, onceki)
    return json.dumps({k: d[k] for k in _ORDER if k in d}, ensure_ascii=False, separators=(",", ":"))


class SemaHatasi(ValueError):
    pass


def json_niyet(d: Any, *, onceki: Any = None, sayilar: set[float] | None = None) -> Niyet:
    """Şemaya uyan sözlükten niyet; uymazsa ``SemaHatasi``.

    ``sayilar`` verilirse niyetteki her sayı bu kümede olmalı (cümlede geçmeyen sayı uydurulamaz).
    ``"onceki"`` gönderme değeri ``onceki`` ile çözülür; ``onceki`` yoksa hata.
    """
    if not isinstance(d, dict):
        raise SemaHatasi("JSON nesnesi değil")
    extra = set(d) - set(_ORDER)
    if extra:
        raise SemaHatasi(f"izin verilmeyen alanlar: {sorted(extra)}")
    kind = d.get("niyet")
    if kind not in NIYETLER:
        raise SemaHatasi(f"bilinmeyen niyet: {kind!r}")

    def num(v: Any, allow_ref: bool = True) -> Any:
        if v == ONCEKI and allow_ref:
            if onceki is None:
                raise SemaHatasi("önceki bir sonuç yok")
            return onceki
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            raise SemaHatasi(f"sayı değil: {v!r}")
        if sayilar is not None and float(v) not in sayilar and float(-v) not in sayilar:
            raise SemaHatasi(f"{v} cümlede geçmiyor")
        return int(v) if float(v).is_integer() else float(v)

    def op(v: Any) -> str:
        if v not in ISLEMLER:
            raise SemaHatasi(f"bilinmeyen işlem: {v!r}")
        return str(v)

    def sub(v: Any) -> Hesap | None:
        if v is None:
            return None
        got = json_niyet(v, onceki=onceki, sayilar=sayilar)
        if not isinstance(got, Hesap):
            raise SemaHatasi("'soru' bir hesap olmalı")
        return got

    if kind == "hesap":
        if d.get("ifade"):
            ifade = str(d["ifade"]).replace(" ", "")
            if not _IFADE.match(ifade):
                raise SemaHatasi("ifade izin verilmeyen karakter içeriyor")
            for tok in re.findall(r"\d+(?:\.\d+)?", ifade):
                num(float(tok), allow_ref=False)
            return Hesap(ifade=ifade)
        return Hesap(op(d.get("islem")), num(d.get("a")), num(d.get("b")))
    if kind == "iddia":
        return Iddia(op(d.get("islem")), num(d.get("a")), num(d.get("b")), num(d.get("deger"), False))
    if kind == "duzeltme":
        return Duzeltme(None if d.get("deger") is None else num(d["deger"], False))
    if kind == "aciklama":
        return Acikla(sub(d.get("soru")))
    if kind == "guven":
        return Guven(sub(d.get("soru")))
    if kind == "kip":
        if not isinstance(d.get("hesap"), bool):
            raise SemaHatasi("kip için 'hesap' true ya da false olmalı")
        return Kip(bool(d["hesap"]), sub(d.get("soru")))
    if kind == "genelle":
        return Genelle(op(d["islem"]) if d.get("islem") else "")
    if kind == "bilinmiyor":
        return Anlamadim("", "bilinmiyor")
    return _SIMPLE[kind]()  # type: ignore[no-any-return]


def kanonik(d: dict[str, Any], onceki: Any = None) -> dict[str, Any]:
    """Elle yazılmış ya da üretilmiş bir hedefin kanonik biçimi (sayı denetimi yapılmaz)."""
    sentinel = onceki if onceki is not None else _SENTINEL
    return niyet_json(json_niyet(d, onceki=sentinel), onceki=sentinel)


#: "bunu / sonucu" göndermesini ölçerken kullanılan, gerçek sorularda geçmeyecek değer
_SENTINEL = 987_654_321_123
