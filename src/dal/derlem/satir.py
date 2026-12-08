"""Derlem satırlarını paragraf listesine çevirir: makale (``paragraflar``) ya da konuşma (``mesajlar``).

Bölücü ve kodlayıcı ikisini aynı biçimde okur; konuşmada her mesaj bir paragraf olur.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: bolucu.hat, onegitim.kodla
"""

from __future__ import annotations

from typing import Any


def paragraflar(satir: dict[str, Any]) -> list[str]:
    if "paragraflar" in satir:
        return [p for p in satir["paragraflar"] if p]
    return [m["metin"] for m in satir.get("mesajlar", []) if m.get("metin")]
