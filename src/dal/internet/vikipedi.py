"""Vikipedi'den kaynaklı bilgi: yerel dizinde cevap yoksa, internetli pencerede.

Vikipedi özeti sınanamaz (Arboris onu çalıştırıp doğrulayamaz); bu yüzden **öğrenilmez**, yalnızca başlığı,
son düzenleme tarihi, adresi ve lisansıyla aktarılır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: internet.getir
    Kullananlar: internet.yardimci
"""

from __future__ import annotations

import json
import re
import urllib.parse
from typing import Any

from dal.internet.getir import Getirici

LISANS = "CC BY-SA 4.0"


def ozet(konu: str, dil: str, g: Getirici) -> dict[str, Any] | None:
    """Konuya en uygun maddenin özeti; madde yoksa None. Bağlanamazsa InternetHatasi."""
    dil = "en" if dil == "en" else "tr"
    q = urllib.parse.urlencode(
        {"action": "opensearch", "search": konu, "limit": 1, "namespace": 0, "format": "json"}
    )
    veri, _ = g.getir(f"https://{dil}.wikipedia.org/w/api.php?{q}")
    try:
        bulunan = json.loads(veri)[1]
    except (ValueError, IndexError, TypeError):
        return None
    if not bulunan:
        return None
    baslik = str(bulunan[0])
    veri, _ = g.getir(
        f"https://{dil}.wikipedia.org/api/rest_v1/page/summary/"
        + urllib.parse.quote(baslik.replace(" ", "_"), safe="")
    )
    try:
        s = json.loads(veri)
    except ValueError:
        return None
    if s.get("type") == "disambiguation" or not s.get("extract"):
        return None
    cumleler = re.split(r"(?<=[.!?])\s+", str(s["extract"]).strip())
    return {
        "baslik": s.get("title", baslik),
        "ozet": " ".join(cumleler[:2]),
        "adres": (s.get("content_urls") or {}).get("desktop", {}).get("page")
        or f"https://{dil}.wikipedia.org/wiki/{urllib.parse.quote(baslik.replace(' ', '_'))}",
        "tarih": str(s.get("timestamp", ""))[:10],
        "lisans": LISANS,
    }
