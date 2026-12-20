"""Özellikler: Arboris'e tek dosyayla yeni bir yetenek eklemek.

Bu klasöre konan her ``.py`` dosyası, içinde ``OZELLIK`` adlı bir ``Ozellik`` varsa açılışta bulunur; sohbetin
ve arayüzün büyük dosyalarına dokunmak gerekmez. Adı ``_`` ile başlayan dosyalar yüklenmez: ``_sablon.py``
kopyalanıp başlanacak çalışan bir örnektir.

Bir özellik üç şey verebilir, üçü de isteğe bağlı:

* ``cevapla(mesaj, b)``: sohbette cevap. Yalnızca Arboris'in kendisi anlamadığında sorulur; bu yüzden bir
  özellik var olan davranışı bozamaz. Mesaj kendisine ait değilse ``None`` döner.
* ``islemler``: sayfanın çağırabileceği işler (``cagir("at", {...})``).
* ``panel``: HTML. Verilirse sol menüye düğmesi gelir ve kendi penceresinde açılır.

Özelliğin cevabı bir dal **değildir**: kanıtı sayılmaz, sohbette hangi özellikten geldiği yazılır ve "nereden
biliyorsun" sorusuna da bu söylenir. Bir özellik bozuksa Arboris onsuz açılır ve nedenini söyler.

English: drop one ``.py`` file that defines ``OZELLIK`` in this folder and Arboris picks it up at start: a
chat answer (asked only when Arboris itself did not understand), actions for the page, and a panel with its
own menu button. All three are optional. Files starting with ``_`` are skipped; copy ``_sablon.py`` to begin.
An answer from a feature is labelled with its name and never counted as proven knowledge.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: arayuz.sunucu, dil.sohbet, ozellikler._sablon, ozellikler.saat
"""

from __future__ import annotations

import importlib
import pkgutil
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class Baglam:
    """Özelliğe verilenler: konuşmanın dili, Arboris'in kendisi ve özelliğin bu konuşmadaki defteri."""

    dil: str  # "tr" | "en"
    dal: Any  # dal.dil.sohbet.Dal
    bellek: dict[str, Any]  # yalnızca bu özelliğin; konuşma bitince silinir


@dataclass(frozen=True, slots=True)
class Ozellik:
    ad: str  # kısa kimlik: küçük harf, rakam, "-"
    baslik: tuple[str, str]  # (Türkçe, İngilizce)
    ornek: tuple[str, str] = ("", "")  # "özelliklerin neler" listesinde gösterilecek cümle
    cevapla: Callable[[str, Baglam], str | None] | None = None
    islemler: Mapping[str, Callable[[dict[str, Any], Baglam], dict[str, Any]]] = field(default_factory=dict)
    panel: str = ""

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[a-z0-9-]+", self.ad):
            raise ValueError(f"özellik adı küçük harf (a-z), rakam ve '-' olabilir: {self.ad!r}")

    def adi(self, dil: str) -> str:
        return self.baslik[1 if dil == "en" else 0]


_BULUNAN: tuple[dict[str, Ozellik], list[str]] | None = None


def _bul() -> tuple[dict[str, Ozellik], list[str]]:
    global _BULUNAN
    if _BULUNAN is None:
        bulunan: dict[str, Ozellik] = {}
        hatalar: list[str] = []
        for m in sorted(pkgutil.iter_modules(__path__), key=lambda m: m.name):
            if m.name.startswith("_"):
                continue
            try:
                o = getattr(importlib.import_module(f"{__name__}.{m.name}"), "OZELLIK", None)
                if not isinstance(o, Ozellik):
                    raise TypeError("OZELLIK = Ozellik(...) bulunamadı")
                if o.ad in bulunan:
                    raise ValueError(f"“{o.ad}” adında başka bir özellik var")
                bulunan[o.ad] = o
            except Exception as e:  # bozuk bir özellik Arboris'in açılmasını engellemez
                hatalar.append(f"{m.name}.py yüklenemedi: {type(e).__name__}: {e}")
        _BULUNAN = (bulunan, hatalar)
    return _BULUNAN


def ozellikler() -> dict[str, Ozellik]:
    return _bul()[0]


def hatalar() -> list[str]:
    """Yüklenemeyen özellikler ve nedenleri."""
    return list(_bul()[1])


def baglam(o: Ozellik, dal: Any, dil: str) -> Baglam:
    return Baglam(dil, dal, dal.ozellik_bellegi.setdefault(o.ad, {}))


def sor(metin: str, dal: Any, dil: str) -> tuple[Ozellik, str] | None:
    """Mesajı özelliklere sırayla (dosya adına göre) sorar; ilk cevap verenin cevabı."""
    for o in ozellikler().values():
        if o.cevapla is None:
            continue
        try:
            c = o.cevapla(metin, baglam(o, dal, dil))
        except Exception as e:  # özellik çökerse sohbet sürer; hata gizlenmez
            hata = f"{type(e).__name__}: {e}"
            c = (f"The “{o.adi(dil)}” feature failed: {hata}" if dil == "en" else
                 f"“{o.adi(dil)}” özelliği hata verdi: {hata}")
        if c:
            return o, c
    return None


def koken(o: Ozellik, dil: str) -> str:
    dosya = f"src/{__name__.replace('.', '/')}"
    return (f"That answer came from the “{o.adi(dil)}” feature (code in {dosya}), not from one of my "
            "branches. I have no evidence count for it." if dil == "en" else
            f"O cevabı “{o.adi(dil)}” özelliği verdi (kodu {dosya} klasöründe); dallarımdan gelmedi. "
            "Bu yüzden onun için kanıt sayım yok.")


LISTE_SORUSU = re.compile(r"(hangi |ek )?özellik(ler(in)?)?( (neler|ne|var|var mı))?\W*$"
                          r"|(what |which )?features( do you have)?\W*$", re.IGNORECASE)


def liste(dil: str) -> str:
    """"özelliklerin neler?": "ne yapabiliyorsun" listesinden ayrıdır, o liste özellik eklendikçe uzamasın."""
    i = 1 if dil == "en" else 0
    oge = [f"• {o.baslik[i]}" + (f": “{o.ornek[i]}”" if o.ornek[i] else "") for o in ozellikler().values()]
    if not oge:
        return "No extra features are installed." if i else "Ekli bir özellik yok."
    return "\n".join(["Extra features installed:" if i else "Ekli özelliklerim:", *oge])


def sayfa_listesi() -> dict[str, Any]:
    """Arayüzün kendine ekleyeceği paneller."""
    return {"ozellikler": [{"ad": o.ad, "baslik": list(o.baslik), "panel": o.panel}
                           for o in ozellikler().values()]}


def calistir(ad: str, islem: str, veri: dict[str, Any], dal: Any, dil: str) -> dict[str, Any]:
    """Panelden gelen iş."""
    o = ozellikler().get(ad)
    f = o.islemler.get(islem) if o is not None else None
    if o is None or f is None:
        return {"hata": f"“{ad}” özelliğinde “{islem}” diye bir iş yok"}
    try:
        return f(veri, baglam(o, dal, dil))
    except Exception as e:
        return {"hata": f"{type(e).__name__}: {e}"}
