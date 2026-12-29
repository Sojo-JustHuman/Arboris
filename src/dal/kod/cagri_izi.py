"""Çağrı izi: testler çalışırken hangi fonksiyonun hangisini gerçekten çağırdığını gözler.

``kod.kod_haritasi`` kodu okuyarak bağlantı çıkarır; bu dosya aynı bağlantıların çalışırken görülüp
görülmediğini kaydeder. Bir pytest eklentisidir, ``python -m dal.kod harita --gozle`` onu kendisi yükler.
Python 3.12'nin izleme arayüzünü kullanır (``sys.monitoring``); ayrı süreçte çalışan kodu göremez.

Çıktı (JSON): ``adlar`` (fonksiyon kimlikleri), ``cagrilar`` ([çağıran, satır, çağrılan, araya kütüphane girdi mi])
ve ``testler`` (test → çalıştırdığı fonksiyonlar); sayılar ``adlar`` içindeki sıradır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: kod.kod_haritasi, kod.kod_haritasi_cevap
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from types import CodeType, FrameType
from typing import Any

KOK = Path(__file__).resolve().parents[3]
CIKTI = "ARBORIS_CAGRI_IZI"  # yazılacak dosyayı taşıyan ortam değişkeni
_ADSIZ = re.compile(r"(\.<locals>)?\.?<(lambda|genexpr|listcomp|dictcomp|setcomp)>")


def modul_adi(yol: Path, kok: Path = KOK) -> str | None:
    """``src/dal/kod/gorev.py`` → ``dal.kod.gorev``; projenin dışındaki dosya için ``None``."""
    for ust in (kok / "src", kok):
        try:
            parca = yol.relative_to(ust).with_suffix("").parts
        except ValueError:
            continue
        if parca and parca[0] in ("dal", "tests"):
            return ".".join(parca[:-1] if parca[-1] == "__init__" else parca)
    return None


class Iz:
    """Bir test koşusunda görülen çağrılar."""

    def __init__(self) -> None:
        self.kimlikler: dict[CodeType, str | None] = {}
        self.moduller: dict[str, str | None] = {}
        self.cagrilar: set[tuple[str, int, str, bool]] = set()
        self.gorulen: set[tuple[CodeType, CodeType, int]] = set()
        self.testler: dict[str, set[str]] = {}
        self.suanki: set[str] = set()

    def kimlik(self, kod: CodeType) -> str | None:
        """Kod nesnesi → ``modül:Sınıf.metot``; adsız fonksiyonlar içinde bulundukları fonksiyona sayılır."""
        if kod not in self.kimlikler:
            dosya = kod.co_filename
            if dosya not in self.moduller:
                self.moduller[dosya] = modul_adi(Path(dosya)) if dosya.endswith(".py") else None
            m = self.moduller[dosya]
            ad = _ADSIZ.sub("", kod.co_qualname).replace(".<locals>", "")
            self.kimlikler[kod] = None if m is None else f"{m}:{'' if ad == '<module>' else ad}"
        return self.kimlikler[kod]

    def basladi(self, kod: CodeType, _yer: int) -> Any:
        """Bir Python fonksiyonu çalışmaya başladı."""
        kim = self.kimlik(kod)
        if kim is None:
            return sys.monitoring.DISABLE  # projenin dışında: bir daha haber verme
        self.suanki.add(kim)
        cerceve: FrameType | None = sys._getframe(1).f_back
        if cerceve is None:
            return None
        anahtar = (kod, cerceve.f_code, cerceve.f_lasti)
        if anahtar in self.gorulen:
            return None
        self.gorulen.add(anahtar)
        dolayli = False
        while cerceve is not None:
            cagiran = self.kimlik(cerceve.f_code)
            if cagiran is not None:
                self.cagrilar.add((cagiran, cerceve.f_lineno or 0, kim, dolayli))
                return None
            dolayli, cerceve = True, cerceve.f_back  # araya kütüphane girdi (ör. sorted(key=...))
        return None

    def yaz(self, yol: Path) -> None:
        adlar = sorted({x for a, _, b, _ in self.cagrilar for x in (a, b)} | {x for t in self.testler.values() for x in t})
        no = {ad: i for i, ad in enumerate(adlar)}
        yol.write_text(json.dumps({
            "adlar": adlar,
            "cagrilar": sorted([no[a], s, no[b], d] for a, s, b, d in self.cagrilar),
            "testler": {t: sorted(no[x] for x in v) for t, v in sorted(self.testler.items())},
        }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


_iz: Iz | None = None


def pytest_configure(config: Any) -> None:
    global _iz
    if not os.environ.get(CIKTI):
        return
    _iz = Iz()
    m = sys.monitoring
    m.use_tool_id(m.PROFILER_ID, "arboris-cagri-izi")
    m.register_callback(m.PROFILER_ID, m.events.PY_START, _iz.basladi)
    m.set_events(m.PROFILER_ID, m.events.PY_START)


def pytest_runtest_logstart(nodeid: str, location: Any) -> None:
    if _iz is not None:
        _iz.suanki = _iz.testler.setdefault(nodeid, set())


def pytest_unconfigure(config: Any) -> None:
    global _iz
    if _iz is None:
        return
    m = sys.monitoring
    m.set_events(m.PROFILER_ID, 0)
    m.free_tool_id(m.PROFILER_ID)
    _iz.yaz(Path(os.environ[CIKTI]))
    _iz = None
