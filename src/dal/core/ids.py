"""İçerikten türetilen dal kimlikleri (tasarım belgesi, bölüm 5).

Kimlik dalın *doğduğu andaki* içeriğinden hesaplanır: bölge, tür, bilgi ve
tohum sınırları. Sonradan öğrenilen istisnalar ve kanıt kimliği değiştirmez.
Aynı bilgiyi aynı sınırlarla söyleyen iki dal, farklı bilgisayarlarda bile
aynı kimliği alır; birleştirildiklerinde tekrar oluşmaz.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: core.branch
"""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any

ID_HEX_LEN = 32  # 128 bit


def normalize(obj: Any) -> Any:
    """JSON için kanonik biçim: tam sayı değerli ondalıklar tam sayı olur, sonsuzluk reddedilir."""
    if isinstance(obj, bool) or obj is None or isinstance(obj, (int, str)):
        return obj
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise ValueError("dal içeriğinde NaN ya da sonsuz değer olamaz")
        return int(obj) if obj.is_integer() and abs(obj) < 2**53 else obj
    if isinstance(obj, (list, tuple)):
        return [normalize(x) for x in obj]
    if isinstance(obj, dict):
        if not all(isinstance(k, str) for k in obj):
            raise ValueError("sözlük anahtarları metin olmalı")
        return {k: normalize(v) for k, v in obj.items()}
    raise TypeError(f"dal içeriğinde desteklenmeyen tür: {type(obj).__name__}")


def canonical_json(obj: Any) -> str:
    return json.dumps(
        normalize(obj), sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )


def content_id(region: str, kind: str, knowledge: Any, boundaries: list[Any]) -> str:
    payload = canonical_json(
        {"region": region, "kind": kind, "knowledge": knowledge, "boundaries": boundaries}
    )
    return hashlib.blake2b(payload.encode("utf-8"), digest_size=ID_HEX_LEN // 2).hexdigest()
