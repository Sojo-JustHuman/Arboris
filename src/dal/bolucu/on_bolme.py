"""Ön bölme: metni BPE'nin üzerinde çalışacağı ön parçalara ayırır. **Kayıpsızdır.**

Kurallar:

- Metin önce Unicode NFC biçimine getirilir ve başına bir boşluk eklenmiş sayılır.
- Harf dizileri bir ön parça olur. Önünde boşluk varsa başına ``▁`` işareti eklenir
  (``" evlerimizden"`` → ``"▁evlerimizden"``).
- **Rakamlar tek tek** ön parça olur ve hiçbir zaman birleştirilmez: ``2024`` → ``2 0 2 4``.
  Model sayıları basamak basamak görür; aritmetik için bu önemli.
- Boşluk (U+0020) dışındaki her karakter tek başına bir ön parçadır: noktalama, kesme işareti,
  satır sonu, ince boşluk gibi özel boşluklar… ``Türkiye'nin`` → ``▁Türkiye`` ``'`` ``nin``.
  Böylece ``nin`` eki özel adlardan ayrı bir parça olarak öğrenilebilir.
- Art arda birden çok boşluk: sonuncusu ``▁`` işareti olur, öncekiler birer ``" "`` ön parçasıdır.
  Sondaki boşluklar da ``" "`` ön parçalarıdır.
- Metnin kendisinde geçen ``▁`` karakteri ve ``" "`` ön parçaları sözlüğe girmez, bayt yedeğiyle
  yazılır (bkz. ``bpe.py``). Böylece işaret ile gerçek karakter hiçbir zaman karışmaz.

Bir ön parçada ``▁`` işareti yalnızca başta olabilir. Ön parça tam olarak ``"▁"`` ise bu,
boşluksuz yazılmış gerçek bir ``▁`` karakteridir; ``"▁▁"`` ise işaret + gerçek karakterdir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: bolucu.bpe, bolucu.hat
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator

BOSLUK = "▁"  # ▁

# Harf dizisi | tek rakam | boşluk dışında tek karakter. [^\W\d_] = Unicode harf.
_ON = re.compile(r"[^\W\d_]+|\d|[^ ]")


def normalle(metin: str) -> str:
    return unicodedata.normalize("NFC", metin)


def on_parcalar(metin: str) -> Iterator[str]:
    """Normallenmiş metnin ön parçaları (``▁`` işaretleriyle)."""
    son = -1  # metin başında sanal bir boşluk var: ilk ön parça işaret alır
    for m in _ON.finditer(metin):
        bosluk = m.start() - son  # aradaki boşluk sayısı (sanal boşluk dahil)
        if bosluk > 0:
            for _ in range(bosluk - 1):
                yield " "
            yield BOSLUK + m.group()
        else:
            yield m.group()
        son = m.end()
    for _ in range(len(metin) - son if metin else 0):  # sondaki boşluklar (hiç parça yoksa sanal boşluk dahil)
        yield " "


def isaretli_mi(p: str) -> bool:
    """Ön parçanın başındaki ``▁`` bir boşluk işareti mi (metindeki gerçek ``▁`` değil)?"""
    return len(p) >= 2 and p[0] == BOSLUK


def birlestir(on: list[str]) -> str:
    """Ön parçalardan metni geri kurar: işaretler boşluk olur, baştaki sanal boşluk atılır."""
    s = "".join((" " + p[1:]) if isaretli_mi(p) else p for p in on)
    return s[1:]

