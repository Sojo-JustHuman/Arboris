"""Uzun işlerin döngüyle konuşması: ilerleme bildirimi, durma isteği, uyku engeli.

Döngü bir işi başlatırken iki ortam değişkeni verir:

* ``DAL_ILERLEME``: işin ilerlemesini yazacağı dosya. ``bildir(yuzde, kalan_sn, ozet, egri=…)`` en çok
  15 saniyede bir yazar (atomik). Arayüzdeki "Arka plan" paneli ve rapor bunu okur.
* ``DAL_DUR``: döngünün durma işareti dosyası. Uzun işler ``dur_istendi()`` ile ona bakar; varsa durumu
  kaydedip ``DURDU_KODU`` ile çıkar (döngü işi "yarıda" sayar, sonra kaldığı yerden sürdürür).

Değişkenler yoksa (iş elle çalıştırıldıysa) hiçbiri bir şey yapmaz.

``uyku_engeli(acik)``: Windows'ta iş sürerken bilgisayarın uykuya geçmesini engeller (ekran yine
kapanabilir). Başka sistemlerde bir şey yapmaz.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: bolucu.hat, derlem.ingilizce, dongu.kuyruk, onegitim.egit, onegitim.kodla
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import Any

DURDU_KODU = 75
ARALIK = 15.0
_son = 0.0


def bildir(yuzde: float | None, kalan_sn: float | None = None, ozet: str = "", *, zorla: bool = False,
           **ek: Any) -> None:
    global _son
    yol = os.environ.get("DAL_ILERLEME")
    if not yol:
        return
    simdi = time.time()
    if not zorla and simdi - _son < ARALIK:
        return
    _son = simdi
    veri = {"yuzde": None if yuzde is None else round(max(0.0, min(100.0, yuzde)), 2),
            "kalan_sn": None if kalan_sn is None else round(kalan_sn), "ozet": ozet, "zaman": simdi, **ek}
    p = Path(yol)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".yaziliyor")
        tmp.write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, p)
    except OSError:
        pass  # ilerleme yazılamadı diye iş durmasın


def dur_istendi() -> bool:
    yol = os.environ.get("DAL_DUR")
    return yol is not None and yol != "" and Path(yol).exists()


def uyku_engeli(acik: bool) -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes

        windll: Any = getattr(ctypes, "windll")  # noqa: B009 — yalnızca Windows'ta var
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if acik else 0))
    except Exception:
        pass
