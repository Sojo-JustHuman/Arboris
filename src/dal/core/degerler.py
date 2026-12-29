"""Değerleri türüyle yazma: JSON'da ``(1, 2)`` ile ``[1, 2]`` aynı yazılır, burada ayrı kalır.

JSON'un kendi tanıdığı değerler (sayı, metin, doğru/yanlış, boş, liste, adları metin olan sözlük) olduğu
gibi yazılır; eski kayıtlar da aynen okunur. Ötekiler türünün adıyla sarılır: ``{"@": "tuple", "=": [1,
2]}``.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: core.birikim, kod.aktar, kod.ilgi, kod.kalip, kod.kesif
"""

from __future__ import annotations

import json
from typing import Any

_SARILAN = {"tuple": tuple, "set": set, "frozenset": frozenset}
_YALIN = (str, int, float, type(None))  # bool da int'tir


def taninir(v: Any) -> bool:
    """Bu değer türüyle yazılıp geri okunabilir mi?"""
    if isinstance(v, dict):
        return all(taninir(k) and taninir(x) for k, x in v.items())
    if isinstance(v, (list, tuple, set, frozenset)):
        return all(map(taninir, v))
    return type(v) in (*_YALIN, bool)


def sar(v: Any) -> Any:
    """JSON'a hazır hâli."""
    if type(v) in _YALIN or type(v) is bool:
        return v
    if isinstance(v, list):
        return [sar(x) for x in v]
    if isinstance(v, dict):
        if "@" not in v and all(type(k) is str for k in v):  # JSON'un kendi sözlüğü
            return {k: sar(x) for k, x in v.items()}
        return {"@": "dict", "=": [[sar(k), sar(x)] for k, x in v.items()]}
    if isinstance(v, (set, frozenset)):  # sırası olmayanlar hep aynı yazılsın
        sirali = sorted(map(sar, v), key=lambda x: json.dumps(x, ensure_ascii=False))
        return {"@": type(v).__name__, "=": sirali}
    if isinstance(v, tuple):
        return {"@": "tuple", "=": [sar(x) for x in v]}
    raise TypeError(f"yazamadığım tür: {type(v).__name__}")


def ac(v: Any) -> Any:
    if isinstance(v, list):
        return [ac(x) for x in v]
    if isinstance(v, dict) and set(v) == {"@", "="}:
        ic = [ac(x) for x in v["="]]
        return dict(ic) if v["@"] == "dict" else _SARILAN[v["@"]](ic)
    if isinstance(v, dict):
        return {k: ac(x) for k, x in v.items()}
    return v


def yaz(v: Any) -> str:
    return json.dumps(sar(v), ensure_ascii=False)


def oku(s: str) -> Any:
    return ac(json.loads(s))
