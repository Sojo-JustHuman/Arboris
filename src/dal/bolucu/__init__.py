"""Kendi Türkçe sözcük bölücümüz (bayt yedekli BPE). Hazır kütüphane kullanılmaz.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: bolucu.bpe
    Kullananlar: —
"""

from dal.bolucu.bpe import Bolucu

__all__ = ["Bolucu"]
