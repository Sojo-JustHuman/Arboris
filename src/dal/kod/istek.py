"""Sohbetten gelen kod istekleri: "python'da şunu yaz: 3 -> 9, 5 -> 25".

Arboris programı cümleden değil **örneklerden** kurar (``dal.kod.cozucu``). Bu modül iki şey yapar:

1. Cümlenin bir kod isteği olup olmadığını tanır (dil adı ya da "kod/program/fonksiyon" + "yaz/yap…").
2. Cümledeki girdi → çıktı örneklerini ayıklar: ``3 -> 9``, ``(3, 8) -> 11``, ``[1, 2] → 3``,
   ``f(3) = 9``. Değerler: tam sayı, ondalıklı sayı, sayı ya da metin listesi, doğru/yanlış, tırnaklı metin;
   sonuçta tek kelime tırnaksız da okunur: ``(5, /, 0) -> hata``. Okunamayan örnek atlanmaz, söylenir.

Örnek yoksa istek yine tanınır; sohbet katmanı neyi yapamadığını ve nasıl ilerlenebileceğini söyler
("yapamam" son cevap değildir). Keşif sonucu süreç boyunca bir kez hesaplanıp saklanır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.metin, kod.atlas, kod.cozucu, kod.diller, kod.gorev, kod.kesif
    Kullananlar: dil.sohbet, kod.aktar, kod.cumle, kod.etkilesim, kod.etkilesim_oku, kod.k0,
        kod.ogretim, kod.olcum
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from dal.dil.metin import fold

_DILLER = {"python": "Python", "pyton": "Python", "rust": "Rust", "javascript": "JavaScript", "js": "JavaScript",
           "java": "Java", "c++": "C++", "c#": "C#", "go": "Go", "golang": "Go", "php": "PHP", "kotlin": "Kotlin",
           "swift": "Swift", "typescript": "TypeScript", "ruby": "Ruby", "c": "C"}
_KOD_SOZ = re.compile(r"\b(kod\w*|program\w*|fonksiyon\w*|betik\w*|script\w*|uygulama\w*|yazilim\w*|"
                     r"function\w*|code\b|app\b|calculator)")
_EYLEM = re.compile(r"\b(yaz|yap|olustur|kur|hazirla|gelistir|cikar|ver|lazim|gerek|ister|write|make|create|build|"
                    r"generate|give|implement|need|want)\w*")
# uzun adlar Türkçe ekle de tanınır ("pythonda", "rust'ta"); kısa adlar ("go", "c") yalnızca tek başına ya da kesme işaretiyle
_DIL = re.compile(r"(?<![\w+#])(?:(python|pyton|rust|javascript|typescript|golang|kotlin|swift|ruby|php|java)\w*"
                  r"|(js|go|c\+\+|c#|c)(?=['’]|\s|$)(?!\s*(?:->|→)))")

# değerler: liste, tam sayı, doğru/yanlış, tırnaklı metin ya da tek başına bir işlem işareti ("+", "×"…)
_DEGER = r"(?:\[[^\[\]]*\]|-?\d+(?:\.\d+)?|dogru|yanlis|true|false|\"[^\"]*\"|'[^']*'|“[^”]*”|[+*/×÷^%−]|-(?!\d))"
_SOL = rf"(?:\((?:\s*{_DEGER}\s*,?)+\)|{_DEGER})"
# sonuçta Türkçe ondalık virgülü de okunur ("-> 2,5"); "9,5 -> 25" gibi bir sonraki örneğin başı değilse
_SAG = rf"(?:-?\d+,\d+(?!\d|\s*(?:->|→|=>|⇒))|{_DEGER}|[^\W\d_]+(?=\s*(?:[,;.\n]|$)))"
_OK = re.compile(r"->|→|=>|⇒")
_ORNEK = re.compile(rf"(?<![\w\].])({_SOL})\s*(?:->|→|=>|⇒)\s*({_SAG})")
_FONK = re.compile(rf"\b[a-z_]\w*\s*(\((?:\s*{_DEGER}\s*,?)*\))\s*={{1,2}}\s*({_SAG})")


@dataclass(frozen=True)
class KodIstegi:
    metin: str
    dil: str  # "Python" ya da istenen başka dil; "" belirtilmemiş
    ornekler: tuple[tuple[tuple[Any, ...], Any], ...]
    sorun: str = ""  # örnekler okunduysa ama kullanılamıyorsa nedeni


def _deger(s: str) -> Any:
    s = s.strip()
    if fold(s) in ("dogru", "true"):
        return True
    if fold(s) in ("yanlis", "false"):
        return False
    if s.startswith("["):
        ic = s[1:-1].strip()
        return [_tirnakli(x) if x.strip()[:1] in _TIRNAK else _sayi(x) for x in _ELEMAN.findall(ic)] if ic else []
    if len(s) >= 2 and s[0] in _TIRNAK:
        return _tirnakli(s)
    if s.isalpha():
        return s  # sonuçta tırnaksız tek kelime: "-> hata"
    if s in ("+", "-", "*", "/", "×", "÷", "^", "%", "−"):
        return s  # işlem işareti: metin olarak (programda "eğer işlem '+' ise" diye seçilir)
    return _sayi(s)


_TIRNAK = ("\"", "'", "“")
_ELEMAN = re.compile(r"\s*(?:\"[^\"]*\"|'[^']*'|“[^”]*”)\s*(?=,|$)|[^,]+")


def _tirnakli(s: str) -> str:
    s = s.strip()
    if len(s) < 2 or s[-1] != ("”" if s[0] == "“" else s[0]):
        raise ValueError(s)
    return s[1:-1]


def _sayi(s: str) -> int | float:
    """Tam sayı ya da ondalıklı sayı ("2.5", "2,5"); okunamazsa ValueError (sessizce kesilmez)."""
    s = s.strip()
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if re.fullmatch(r"-?\d+[.,]\d+", s):
        return float(s.replace(",", "."))
    raise ValueError(s)


def _girdi(s: str) -> tuple[Any, ...]:
    s = s.strip()
    if s.startswith("("):
        return tuple(_deger(m) for m in re.findall(_DEGER, s[1:-1], re.IGNORECASE))
    return (_deger(s),)


def okunamayan_degerler(metin: str) -> list[str]:
    """Örneklerde Arboris'in okuyamadığı değerler ("[a, b]" gibi); hepsi okunabiliyorsa boş liste."""
    out: list[str] = []
    alanlar: list[tuple[int, int]] = []
    for bas, son, sol, sag in _eslesmeler(metin):
        alanlar.append((bas, son))
        try:
            _girdi(sol), _deger(sag)
        except ValueError:
            out.append(metin[bas:son].strip())
    # okuduklarımın arasında okuyamadığım bir "… -> …" varsa atlanmaz: eksik örnekle kurulan program yanıltır
    for ok in _OK.finditer(metin) if alanlar else ():
        if not any(b <= ok.start() < s for b, s in alanlar):
            once = max([s for _, s in alanlar if s <= ok.start()] + [metin.rfind("\n", 0, ok.start()) + 1, ok.start() - 30])
            devam = re.split(r"[,;\n]", metin[ok.end():ok.end() + 30])[0]
            out.append((metin[once:ok.end()] + devam).strip(" ,;"))
    return list(dict.fromkeys(out))


def _eslesmeler(metin: str) -> list[tuple[int, int, str, str]]:
    """Cümledeki "girdi -> sonuç" yazımları: (baş, son, girdi, sonuç). Aranan sadeleştirilmiş metindir ama değerler
    yazıldığı gibi alınır: "Ali" küçülmez, "artı" "arti" olmaz."""
    f = fold(metin)
    asil = metin if len(metin) == len(f) else f
    return [(*m.span(), asil[m.start(1):m.end(1)], asil[m.start(2):m.end(2)])
            for m in (*_FONK.finditer(f), *_ORNEK.finditer(f))]


def okunamayan_sorunu(kotu: list[str]) -> str:
    """Okunamayan değerler için kullanıcıya söylenecek neden (Türkçe)."""
    if not kotu:
        return ""
    goster = ", ".join(f"`{d}`" for d in kotu[:4]) + (" …" if len(kotu) > 4 else "")
    return (f"şu örnekleri okuyamadım: {goster}. Tam sayı, ondalıklı sayı (2.5), sayı ya da tırnaklı metin listesi, "
            "doğru/yanlış ya da tırnaklı metin kullan")


def _ornekleri_ayikla(metin: str) -> list[tuple[tuple[Any, ...], Any]]:
    out: list[tuple[tuple[Any, ...], Any]] = []
    for _, _, sol, sag in _eslesmeler(metin):
        try:
            out.append((_girdi(sol), _deger(sag)))
        except ValueError:
            continue
    return ondalik_esitle(out)


def ondalik_esitle(ornekler: list[tuple[tuple[Any, ...], Any]]) -> list[tuple[tuple[Any, ...], Any]]:
    """Sonuçlardan biri ondalıklıysa hepsi ondalıklı sayılır: "[2, 4] -> 3, [1, 2] -> 1.5" ortalamadır, 3 de 3.0'dır."""
    if any(isinstance(y, float) for _, y in ornekler):
        return [(x, float(y) if isinstance(y, int) and not isinstance(y, bool) else y) for x, y in ornekler]
    return list(ornekler)


def kod_istegi(metin: str) -> KodIstegi | None:
    f = fold(metin)
    dil_m = _DIL.search(f)
    kotu = okunamayan_degerler(metin)
    ornekler = _ornekleri_ayikla(metin)
    kod_sozu = bool(_KOD_SOZ.search(f))
    if not (dil_m or kod_sozu or "hesap makinesi" in f or "calculator" in f):
        return None
    if not (_EYLEM.search(f) or ornekler or kotu):
        return None
    ad = (dil_m.group(1) or dil_m.group(2)) if dil_m else ""
    if ad == "java" and dil_m and dil_m.group(0).startswith("javascript"):
        ad = "javascript"
    dil = _DILLER.get(ad, ad)
    sorun = okunamayan_sorunu(kotu)
    if kotu:
        ornekler = []  # yarım okunmuş örneklerle program kurulmaz
    elif ornekler:
        if len({len(x) for x, _ in ornekler}) > 1:
            sorun = "örneklerin girdi sayıları farklı (biri tek, biri iki girdili gibi)"
        elif len(ornekler) < 2:
            sorun = "tek örnekten güvenilir bir program çıkaramam; en az iki-üç örnek gerekir"
    return KodIstegi(metin, dil, tuple(ornekler), sorun)


@lru_cache(maxsize=1)
def _python() -> tuple[Any, dict[str, str]]:
    from dal.kod.diller import python
    from dal.kod.kesif import kesfet

    d = python()
    return d, kesfet(d).anlamlar


#: Sohbette bir istekte denenecek en çok aday (bekleme birkaç saniyeyi geçmesin)
SOHBET_ADAY = 150_000


def coz_istek(ornekler: tuple[tuple[tuple[Any, ...], Any], ...]) -> Any:
    """Örneklerden program kurar; ``dal.kod.cozucu.Cozum`` döner (açıklaması dolu)."""
    from dal.kod.cozucu import coz
    from dal.kod.gorev import Gorev

    dil, anlam = _python()
    n = len(ornekler[0][0])
    adlar = ("x",) if n == 1 else tuple("abcdef"[:n])
    g = Gorev("istek", "verdiğin örnekler", adlar, ornekler)
    return coz(g, dil, anlam, en_cok=SOHBET_ADAY)


_KOD_BLOGU = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.S | re.I)
_ACIKLA = re.compile(r"\b(acikla|ne yap|ne ise yar|anlat|incele|nasil calis|hata ver|kontrol et|ne demek|nedir)\w*")
_NE_YAPAR = re.compile(r"[`'\"]?([A-Za-z_][\w.]*|[+\-*/%]{1,2}|\[\])(?:\(\))?[`'\"]?(?:['’]\w+)?\s+"
                       r"(?:ne yapar|ne ise yarar|nedir|ne demek|nasil calisir)\b")


@dataclass(frozen=True)
class AciklaIstegi:
    kaynak: str = ""  # açıklanacak kod
    ad: str = ""  # açıklanacak tek yapı ("split", "str.split", "sorted")


def _kod_mu(s: str) -> bool:
    import ast

    if "\n" not in s.strip() and not re.search(r"\bdef |\breturn\b|=", s):
        return False
    try:
        ast.parse(s)
        return True
    except SyntaxError:
        return False


def acikla_istegi(metin: str, bilinen_adlar: Callable[[], frozenset[str] | set[str]] | None = None) -> AciklaIstegi | None:
    """"Bu kodu açıkla ```...```", "split ne yapar", "python'da sorted nedir" gibi istekler.
    ``bilinen_adlar`` atlastaki adları verir (yalnızca gerektiğinde çağrılır)."""
    m = _KOD_BLOGU.search(metin)
    if m and _kod_mu(m.group(1)):
        return AciklaIstegi(kaynak=m.group(1).strip("\n"))
    f = fold(metin)
    satirlar = metin.split("\n", 1)
    if len(satirlar) == 2 and _ACIKLA.search(fold(satirlar[0])) and _kod_mu(satirlar[1]):
        return AciklaIstegi(kaynak=satirlar[1].strip("\n"))
    # talimat sonda: "<kod>\nbu kodu açıkla" (son bir-iki satır talimat, üstü kod)
    tum = metin.rstrip().split("\n")
    for k in (1, 2):
        if len(tum) > k + 1:
            talimat, kod = " ".join(tum[-k:]), "\n".join(tum[:-k])
            if _ACIKLA.search(fold(talimat)) and not _kod_mu(talimat) and _kod_mu(kod):
                return AciklaIstegi(kaynak=kod.strip("\n"))
    n = _NE_YAPAR.search(metin.replace("İ", "i").lower()) or _NE_YAPAR.search(f)
    if n:
        ad = n.group(1)
        adlar = (bilinen_adlar or katalog_adlari)()
        if ad in adlar or any(x.endswith("." + ad) for x in adlar):
            return AciklaIstegi(ad=ad)
    return None


@lru_cache(maxsize=1)
def katalog_adlari() -> frozenset[str]:
    """Atlasın kapsayacağı adlar; dile tek bir yoklamayla sorulur (atlasın tamamını kurmadan)."""
    from dal.kod.atlas import katalog

    try:
        return frozenset(ad for ad, _, _ in katalog())
    except RuntimeError:
        return frozenset()
