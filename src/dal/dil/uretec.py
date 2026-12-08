"""Anlama modeli için Türkçe eğitim verisi üreteci.

Her örnek bir cümle ve onun kanonik niyetidir (``sema.py``). Etiket, cümle *kurulurken* bilinir;
kural tabanlı anlayıcıdan alınmaz. Böylece veri kural anlayıcının sınırlarını taşımaz ve kural
anlayıcı da bu veriyle ölçülebilir.

Üç ilke:

1. **Doğru Türkçe.** Sayılar rakamla ya da yazıyla yazılır, ekler ünlü uyumuna, kaynaştırma
   harfine (y/n), d/t değişimine ve "dört → dördü" yumuşamasına göre üretilir.
2. **Kalıp aileleri.** Her niyet birkaç farklı söyleyişle (aile) üretilir. Geliştirme seti
   *eğitimde hiç görülmemiş ailelerden* oluşur: model ezberlediği kalıbı değil, yeni bir
   söyleyişi anlıyor mu, o ölçülür.
3. **Alan dışı örnekler.** İçinde sayı geçen ama hesap olmayan cümleler (``5 elma ile 3 armut``,
   ``saat 3'te buluşalım``) "bilinmiyor" etiketiyle üretilir. Model tahmin etmemeyi de öğrenmeli.

Çalıştır:  python -m dal.dil.uretec --n 60000 --cikti veri/anlama

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.metin, dil.sema
    Kullananlar: onegitim.anlama, onegitim.soz
"""

from __future__ import annotations

import argparse
import json
import random
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dal.dil.metin import Case
from dal.dil.sema import ONCEKI

# ------------------------------------------------------------------ sayıdan yazıya
_UNITS = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"]
_TENS = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"]
_SCALES = [(10**12, "trilyon"), (10**9, "milyar"), (10**6, "milyon"), (10**3, "bin")]


def _under_thousand(n: int) -> list[str]:
    out: list[str] = []
    h, rest = divmod(n, 100)
    if h:
        out += ([] if h == 1 else [_UNITS[h]]) + ["yüz"]
    t, u = divmod(rest, 10)
    if t:
        out.append(_TENS[t])
    if u:
        out.append(_UNITS[u])
    return out


def sayi_yazi(n: int) -> list[str]:
    """Tam sayının Türkçe okunuşu, sözcük sözcük: 1234 → ["bin", "iki", "yüz", "otuz", "dört"]."""
    if n < 0:
        return ["eksi", *sayi_yazi(-n)]
    if n == 0:
        return ["sıfır"]
    out: list[str] = []
    for value, name in _SCALES:
        q, n = divmod(n, value)
        if q:
            out += ([] if (q == 1 and name == "bin") else _under_thousand(q)) + [name]
    return out + _under_thousand(n)


# ------------------------------------------------------------------ ekler
_VOWELS = "aeıioöuü"
_I4 = {"a": "ı", "ı": "ı", "o": "u", "u": "u", "e": "i", "i": "i", "ö": "ü", "ü": "ü"}
_VOICELESS = "fstkçşhp"


def ek(son_sozcuk: str, case: Case) -> str:
    """Okunuşu ``son_sozcuk`` ile biten sayıya gelecek hâl eki (kesme işareti hariç)."""
    if case is Case.YALIN:
        return ""
    last_vowel = next(ch for ch in reversed(son_sozcuk) if ch in _VOWELS)
    a2 = "a" if last_vowel in "aıou" else "e"
    i4 = _I4[last_vowel]
    vowel_end = son_sozcuk[-1] in _VOWELS
    hard = son_sozcuk[-1] in _VOICELESS
    if case is Case.BELIRTME:
        return ("y" if vowel_end else "") + i4
    if case is Case.YONELME:
        return ("y" if vowel_end else "") + a2
    if case is Case.AYRILMA:
        return ("t" if hard else "d") + a2 + "n"
    if case is Case.BULUNMA:
        return ("t" if hard else "d") + a2
    if case is Case.TAMLAYAN:
        return ("n" if vowel_end else "") + i4 + "n"
    if case is Case.VASITA:
        return ("y" if vowel_end else "") + "l" + a2
    raise ValueError(case)


def _soften(word: str, suffix: str) -> str:
    """Ünlüyle başlayan ek önünde yazıda yumuşama: dört → dörd (dördü, dörde, dördün)."""
    if word == "dört" and suffix and suffix[0] in _VOWELS:
        return "dörd"
    return word


def yaz(n: int | float, case: Case = Case.YALIN, bicim: str = "rakam", kesme: bool = True) -> str:
    """Sayıyı istenen biçimde ve hâlde yazar.

    ``bicim``: ``rakam`` (12), ``binlik`` (1.000), ``yazi`` (on iki), ``bitisik`` (oniki).
    """
    if isinstance(n, float) and not n.is_integer():
        whole, frac = f"{n}".split(".")
        text = f"{whole},{frac}"
        words = [*sayi_yazi(int(whole)), "virgül", *[_UNITS[int(d)] or "sıfır" for d in frac]]
        suffix = ek(words[-1], case)
        return text + ("'" if kesme and suffix else "") + suffix
    n = int(n)
    words = sayi_yazi(n)
    suffix = ek(words[-1], case)
    if bicim in ("rakam", "binlik"):
        text = f"{n:,}".replace(",", ".") if bicim == "binlik" else str(n)
        return text + ("'" if kesme and suffix else "") + suffix
    words = [*words[:-1], _soften(words[-1], suffix) + suffix]
    return ("" if bicim == "bitisik" else " ").join(words)


# ------------------------------------------------------------------ kalıplar
@dataclass(frozen=True, slots=True)
class Kalip:
    aile: str
    niyet: str
    metin: str  # {a}, {a:bel}, {b:yon}… yer tutucuları
    hedef: Callable[[dict[str, Any]], dict[str, Any]]
    sayilar: tuple[str, ...] = ()
    kosul: Callable[[dict[str, Any]], bool] | None = None


_CASES = {"bel": Case.BELIRTME, "yon": Case.YONELME, "ayr": Case.AYRILMA, "bul": Case.BULUNMA,
          "tam": Case.TAMLAYAN, "vas": Case.VASITA}
_SORU = ["", " kaç", " kaç eder", " nedir", " ne eder", " kaç yapar", " kaçtır", " sonucu ne", " ne olur"]


def _h(op: str, a: str = "a", b: str = "b") -> Callable[[dict[str, Any]], dict[str, Any]]:
    return lambda v: {"niyet": "hesap", "islem": op, "a": v[a], "b": v[b]}


def _hk(op: str, a: str, k: int) -> Callable[[dict[str, Any]], dict[str, Any]]:
    return lambda v: {"niyet": "hesap", "islem": op, "a": v[a], "b": k}


def _ref(op: str, b: str = "b", ref_first: bool = True) -> Callable[[dict[str, Any]], dict[str, Any]]:
    if ref_first:
        return lambda v: {"niyet": "hesap", "islem": op, "a": ONCEKI, "b": v[b]}
    return lambda v: {"niyet": "hesap", "islem": op, "a": v[b], "b": ONCEKI}


def _ifade(pattern: str) -> Callable[[dict[str, Any]], dict[str, Any]]:
    return lambda v: {"niyet": "hesap", "ifade": pattern.format(**{k: _plain(x) for k, x in v.items()})}


def _plain(x: Any) -> str:
    return repr(x) if isinstance(x, float) else str(x)


def _s(name: str) -> Callable[[dict[str, Any]], dict[str, Any]]:
    return lambda v: {"niyet": name}


def _gs(op: str) -> Callable[[dict[str, Any]], dict[str, Any]]:
    """Onay isteyen soru: "a op b c eder değil mi" → güven + hesap (c, sorulan değerdir)."""
    return lambda v: {"niyet": "guven", "soru": {"niyet": "hesap", "islem": op, "a": v["a"], "b": v["b"]}}


def _iddia(op: str) -> Callable[[dict[str, Any]], dict[str, Any]]:
    return lambda v: {"niyet": "iddia", "islem": v.get("op", op), "a": v["a"], "b": v["b"], "deger": v["c"]}


AB = ("a", "b")
KALIPLAR: list[Kalip] = [
    # ----- toplama
    Kalip("topla-arti", "hesap", "{a} artı {b}{soru}", _h("+"), AB),
    Kalip("topla-isaret", "hesap", "{a} + {b}{soru}", _h("+"), AB),
    Kalip("topla-ile-fiil", "hesap", "{a} ile {b:bel} topla", _h("+"), AB),
    Kalip("topla-ile-rica", "hesap", "{a} ile {b:bel} toplar mısın", _h("+"), AB),
    Kalip("topla-ekle", "hesap", "{a:yon} {b} ekle", _h("+"), AB),
    Kalip("topla-toplami", "hesap", "{a} ile {b:tam} toplamı{soru}", _h("+"), AB),
    Kalip("topla-sayisina", "hesap", "{a} sayısına {b} eklersek kaç olur", _h("+"), AB),
    Kalip("topla-vasita", "hesap", "{a:vas} {b:bel} toplasana", _h("+"), AB),
    # ----- çıkarma
    Kalip("cikar-eksi", "hesap", "{a} eksi {b}{soru}", _h("-"), AB),
    Kalip("cikar-isaret", "hesap", "{a} - {b}{soru}", _h("-"), AB),
    Kalip("cikar-ayrilma", "hesap", "{a:ayr} {b} çıkar", _h("-"), AB),
    Kalip("cikar-ters", "hesap", "{b:bel} {a:ayr} çıkar", _h("-"), AB),
    Kalip("cikar-farki", "hesap", "{a} ile {b:tam} farkı{soru}", _h("-"), AB),
    Kalip("cikar-kalir", "hesap", "{a:ayr} {b} çıkarırsak ne kalır", _h("-"), AB),
    # ----- çarpma
    Kalip("carp-carpi", "hesap", "{a} çarpı {b}{soru}", _h("*"), AB),
    Kalip("carp-kere", "hesap", "{a} kere {b}{soru}", _h("*"), AB),
    Kalip("carp-x", "hesap", "{a} x {b}{soru}", _h("*"), AB),
    Kalip("carp-ile-fiil", "hesap", "{a} ile {b:bel} çarp", _h("*"), AB),
    Kalip("carp-bel-ile", "hesap", "{a:bel} {b} ile çarp", _h("*"), AB),
    Kalip("carp-carpimi", "hesap", "{a} ile {b:tam} çarpımı{soru}", _h("*"), AB),
    Kalip("carp-sart", "hesap", "{a:vas} {b:bel} çarparsan kaç olur", _h("*"), AB),
    # ----- bölme
    Kalip("bol-bolu", "hesap", "{a} bölü {b}{soru}", _h("/"), AB),
    Kalip("bol-isaret", "hesap", "{a} / {b}{soru}", _h("/"), AB),
    Kalip("bol-bel-yon", "hesap", "{a:bel} {b:yon} böl", _h("/"), AB),
    Kalip("bol-yon-bel", "hesap", "{b:yon} {a:bel} böl", _h("/"), AB),
    Kalip("bol-bolumu", "hesap", "{a:tam} {b:yon} bölümü{soru}", _h("/"), AB),
    Kalip("bol-parca", "hesap", "{a:bel} {b} eşit parçaya bölersek her parça kaç olur", _h("/"), AB),
    Kalip("bol-yon-once", "hesap", "{b:yon} bölünce {a} kaç olur", _h("/"), AB),
    Kalip("bol-bel-yon-sart", "hesap", "{a:bel} {b:yon} bölersen ne çıkar", _h("/"), AB),
    Kalip("cikar-ayr-once", "hesap", "{a:ayr} {b:bel} çıkarınca kaç kalır", _h("-"), AB),
    # ----- üs
    Kalip("us-uzeri", "hesap", "{a} üzeri {b}{soru}", _h("^"), AB),
    Kalip("us-karesi", "hesap", "{a:tam} karesi{soru}", _hk("^", "a", 2), ("a",)),
    Kalip("us-kupu", "hesap", "{a:tam} küpü{soru}", _hk("^", "a", 3), ("a",)),
    Kalip("us-ussu", "hesap", "{a} üssü {b}{soru}", _h("^"), AB),
    Kalip("us-ussu-tam", "hesap", "{a:tam} {b} üssü{soru}", _h("^"), AB),
    Kalip("bol-isaret-bosluksuz", "hesap", "{a}/{b}{soru}", _h("/"), AB),
    # ----- önceki sonuca gönderme
    Kalip("ref-bunu-carp", "hesap", "bunu {b} ile çarp", _ref("*"), ("b",)),
    Kalip("ref-sonuca-ekle", "hesap", "sonuca {b} ekle", _ref("+"), ("b",)),
    Kalip("ref-bundan-cikar", "hesap", "bundan {b} çıkar", _ref("-"), ("b",)),
    Kalip("ref-bunu-bol", "hesap", "bunu {b:yon} böl", _ref("/"), ("b",)),
    Kalip("ref-bunun-karesi", "hesap", "bunun karesi{soru}", lambda v: {"niyet": "hesap", "islem": "^",
                                                                      "a": ONCEKI, "b": 2}),
    Kalip("ref-sonuc-arti", "hesap", "sonuç artı {b}{soru}", _ref("+"), ("b",)),
    Kalip("ref-bu-sayiyi", "hesap", "bu sayıyı {b} ile çarpar mısın", _ref("*"), ("b",)),
    # ----- çok işlemli
    Kalip("ifade-arti-carpi", "hesap", "{a} artı {b} çarpı {c}{soru}", _ifade("{a}+{b}*{c}"), ("a", "b", "c")),
    Kalip("ifade-parantez", "hesap", "({a}+{b})*{c}{soru}", _ifade("({a}+{b})*{c}"), ("a", "b", "c")),
    Kalip("ifade-zincir", "hesap", "{a} artı {b} artı {c}{soru}", _ifade("{a}+{b}+{c}"), ("a", "b", "c")),
    Kalip("ifade-eksi-bolu", "hesap", "{a} eksi {b} bölü {c}{soru}", _ifade("{a}-{b}/{c}"), ("a", "b", "c")),
    # ----- çok adımlı, sözle anlatılan işlemler (sürüm 2)
    Kalip("ifade-once-sonra-carp", "hesap", "önce {a} ile {b:bel} topla, sonra {c} ile çarp",
          _ifade("({a}+{b})*{c}"), ("a", "b", "c")),
    Kalip("ifade-cikar-sonra-bol", "hesap", "{a:ayr} {b:bel} çıkar, sonra {c:yon} böl", _ifade("({a}-{b})/{c}"),
          ("a", "b", "c"), kosul=lambda v: v["c"] != 0),
    Kalip("ifade-carp-ve-ekle", "hesap", "{a} ile {b:bel} çarp ve {c} ekle", _ifade("{a}*{b}+{c}"),
          ("a", "b", "c")),
    Kalip("ifade-bol-ardindan-cikar", "hesap", "{a:bel} {b:yon} böl, ardından {c} çıkar", _ifade("{a}/{b}-{c}"),
          ("a", "b", "c"), kosul=lambda v: v["b"] != 0),
    Kalip("ifade-toplamini-carp", "hesap", "{a} ile {b:tam} toplamını {c} ile çarp", _ifade("({a}+{b})*{c}"),
          ("a", "b", "c")),
    Kalip("ifade-farkini-bol", "hesap", "{a} ile {b:tam} farkını {c:yon} böl", _ifade("({a}-{b})/{c}"),
          ("a", "b", "c"), kosul=lambda v: v["c"] != 0),
    Kalip("ifade-carpip-ekle", "hesap", "{a:bel} {b} ile çarpıp çıkan sayıya {c} ekle", _ifade("{a}*{b}+{c}"),
          ("a", "b", "c")),
    Kalip("ifade-topla-cikani-bol", "hesap", "{a} ile {b:bel} topla, çıkanı {c:yon} böl", _ifade("({a}+{b})/{c}"),
          ("a", "b", "c"), kosul=lambda v: v["c"] != 0),
    # ----- önceki sonuca gönderme: sabitli ve katlı (sürüm 2)
    Kalip("ref-yarisi", "hesap", "{basla}{reftam} yarısı{soru}",
          lambda v: {"niyet": "hesap", "islem": "/", "a": ONCEKI, "b": 2}),
    Kalip("ref-kati", "hesap", "{basla}{reftam} {b} katı{soru}", _ref("*"), ("b",)),
    Kalip("ref-kupu", "hesap", "{basla}{reftam} küpü{soru}",
          lambda v: {"niyet": "hesap", "islem": "^", "a": ONCEKI, "b": 3}),
    Kalip("ref-karesi-cesit", "hesap", "{basla}{reftam} karesi{soru}",
          lambda v: {"niyet": "hesap", "islem": "^", "a": ONCEKI, "b": 2}),
    Kalip("ref-ayr-cikar", "hesap", "{refayr} {b} çıkarır mısın", _ref("-"), ("b",)),
    Kalip("ref-yon-ekle", "hesap", "{refyon} {b} ekleyelim", _ref("+"), ("b",)),
    Kalip("ref-bel-bol", "hesap", "{refbel} {b:yon} bölsene", _ref("/"), ("b",)),
    # ----- liste ve rica biçimleri (sürüm 2)
    Kalip("topla-iki-nokta", "hesap", "şu ikisini topla: {a} ve {b}", _h("+"), AB),
    Kalip("carp-liste-rica", "hesap", "şu sayıları çarpar mısın: {a} ve {b}", _h("*"), AB),
    Kalip("cikar-sene", "hesap", "{a:ayr} {b:bel} çıkarsana", _h("-"), AB),
    Kalip("bol-ver", "hesap", "{a:bel} {b:yon} bölüver", _h("/"), AB),
    Kalip("topla-eklesek", "hesap", "{a:yon} {b} eklesek ne olur", _h("+"), AB),
    # ----- onay isteyen sorular: güven + soru (sürüm 2). İddia değildir: kullanıcı söylemiyor, soruyor.
    Kalip("guven-soru-carpi", "guven", "{a} çarpı {b} {c} eder değil mi", _gs("*"), ("a", "b", "c")),
    Kalip("guven-soru-arti", "guven", "{a} artı {b} {c} mi eder", _gs("+"), ("a", "b", "c")),
    Kalip("guven-soru-eksi", "guven", "{a} eksi {b} {c} oluyor değil mi", _gs("-"), ("a", "b", "c")),
    Kalip("guven-soru-bolu", "guven", "{a} bölü {b} gerçekten {c} mi", _gs("/"), ("a", "b", "c")),
    Kalip("guven-soru-kere", "guven", "{a} kere {b} {c} çıkıyor, doğru mu", _gs("*"), ("a", "b", "c")),
    # ----- açıklama + soru (sürüm 2)
    Kalip("acikla-soru-carp", "aciklama", "{a} ile {b:bel} nasıl çarparsın, anlat",
          lambda v: {"niyet": "aciklama", "soru": {"niyet": "hesap", "islem": "*", "a": v["a"], "b": v["b"]}}, AB),
    Kalip("acikla-soru-topla", "aciklama", "{a} artı {b} nasıl bulunur, adım adım göster",
          lambda v: {"niyet": "aciklama", "soru": {"niyet": "hesap", "islem": "+", "a": v["a"], "b": v["b"]}}, AB),
    # ----- iddia / öğretme
    Kalip("iddia-esit", "iddia", "{a} {op} {b} = {c}", _iddia("#"), ("a", "b", "c")),
    Kalip("iddia-eder", "iddia", "{a} {op} {b} {c} eder", _iddia("#"), ("a", "b", "c")),
    Kalip("iddia-cumle", "iddia", "{a} {op} {b} işleminin sonucu {c}", _iddia("#"), ("a", "b", "c")),
    Kalip("iddia-carpi", "iddia", "{a} çarpı {b} = {c}", _iddia("*"), ("a", "b", "c")),
    Kalip("iddia-arti-eder", "iddia", "{a} artı {b} {c} eder", _iddia("+"), ("a", "b", "c")),
    Kalip("iddia-eksi-esit", "iddia", "{a} eksi {b} = {c}", _iddia("-"), ("a", "b", "c")),
    Kalip("iddia-carpi-eder", "iddia", "{a} çarpı {b} {c} eder", _iddia("*"), ("a", "b", "c")),
    Kalip("iddia-bolu-esit", "iddia", "{a} bölü {b} = {c}", _iddia("/"), ("a", "b", "c")),
    # ----- düzeltme
    Kalip("duz-olmali", "duzeltme", "yanlış, {d} olmalı", lambda v: {"niyet": "duzeltme", "deger": v["d"]},
          ("d",)),
    Kalip("duz-hayir", "duzeltme", "hayır, {d} olacak", lambda v: {"niyet": "duzeltme", "deger": v["d"]},
          ("d",)),
    Kalip("duz-dogrusu", "duzeltme", "yanlış buldun, doğrusu {d}", lambda v: {"niyet": "duzeltme",
                                                                          "deger": v["d"]}, ("d",)),
    Kalip("duz-lazim", "duzeltme", "bence yanlış, {d} çıkması lazım", lambda v: {"niyet": "duzeltme",
                                                                             "deger": v["d"]}, ("d",)),
    Kalip("duz-yalin", "duzeltme", "{yanlis}", _s("duzeltme")),
    Kalip("duz-olacakti", "duzeltme", "olmadı, {d} çıkmalıydı", lambda v: {"niyet": "duzeltme", "deger": v["d"]},
          ("d",)),
    Kalip("duz-cevap", "duzeltme", "cevap {d} olmalıydı", lambda v: {"niyet": "duzeltme", "deger": v["d"]}, ("d",)),
    Kalip("duz-yalin-2", "duzeltme", "{yanlis2}", _s("duzeltme")),
    # ----- tek sözlük niyetler (her biri birkaç söyleyişle)
    Kalip("onay-a", "onay", "{evet}", _s("onay")),
    Kalip("onay-b", "onay", "{evet2}", _s("onay")),
    Kalip("acikla-a", "aciklama", "{nasil}", _s("aciklama")),
    Kalip("acikla-b", "aciklama", "{nasil2}", _s("aciklama")),
    Kalip("guven-a", "guven", "{emin}", _s("guven")),
    Kalip("guven-b", "guven", "{emin2}", _s("guven")),
    Kalip("koken-a", "koken", "{nereden}", _s("koken")),
    Kalip("koken-b", "koken", "{nereden2}", _s("koken")),
    Kalip("yetenek-a", "yetenek", "{yetenek}", _s("yetenek")),
    Kalip("yetenek-b", "yetenek", "{yetenek2}", _s("yetenek")),
    Kalip("kimsin-a", "kimsin", "{kimsin}", _s("kimsin")),
    Kalip("selam-a", "selam", "{selam}", _s("selam")),
    Kalip("tesekkur-a", "tesekkur", "{tesekkur}", _s("tesekkur")),
    Kalip("veda-a", "veda", "{veda}", _s("veda")),
    Kalip("icat-a", "icat", "{icat}", _s("icat")),
    Kalip("icat-b", "icat", "{icat2}", _s("icat")),
    Kalip("icat-islem", "icat", "{islembel} kendi başına bul", _s("icat")),
    Kalip("icat-islem-2", "icat", "{islemad} için kendi yolunu geliştir", _s("icat")),
    Kalip("unut-a", "unut", "{unut}", _s("unut")),
    Kalip("genelle-a", "genelle", "{genelle}", _s("genelle")),
    Kalip("kip-kapat", "kip", "{kapat}", lambda v: {"niyet": "kip", "hesap": False}),
    Kalip("kip-ac", "kip", "{ac}", lambda v: {"niyet": "kip", "hesap": True}),
    Kalip("kip-kapat-soru", "kip", "{kapat}: {a} çarpı {b}",
          lambda v: {"niyet": "kip", "hesap": False, "soru": {"niyet": "hesap", "islem": "*", "a": v["a"],
                                                              "b": v["b"]}}, AB),
    Kalip("kip-kapat-arti", "kip", "{kapat}, {a} artı {b}{soru}",
          lambda v: {"niyet": "kip", "hesap": False, "soru": {"niyet": "hesap", "islem": "+", "a": v["a"],
                                                              "b": v["b"]}}, AB),
    Kalip("kip-kapat-cikar", "kip", "{kapat}: {a:ayr} {b} çıkar",
          lambda v: {"niyet": "kip", "hesap": False, "soru": {"niyet": "hesap", "islem": "-", "a": v["a"],
                                                              "b": v["b"]}}, AB),
    Kalip("kip-ac-soru", "kip", "{ac}, {a} bölü {b}{soru}",
          lambda v: {"niyet": "kip", "hesap": True, "soru": {"niyet": "hesap", "islem": "/", "a": v["a"],
                                                             "b": v["b"]}}, AB),
    # ----- alan dışı: tahmin edilmemeli
    Kalip("dis-hava", "bilinmiyor", "{dis}", _s("bilinmiyor")),
    Kalip("dis-meyve", "bilinmiyor", "{a} elma ile {b} armut", _s("bilinmiyor"), AB),
    Kalip("dis-problem", "bilinmiyor", "{a} tane {b}li grupta toplam kaç kişi var", _s("bilinmiyor"), AB),
    Kalip("dis-saat", "bilinmiyor", "saat {a:bul} buluşalım mı", _s("bilinmiyor"), ("a",)),
    Kalip("dis-yas", "bilinmiyor", "ben {a} yaşındayım", _s("bilinmiyor"), ("a",)),
    Kalip("dis-fiyat", "bilinmiyor", "bunun fiyatı {a} lira mı", _s("bilinmiyor"), ("a",)),
    Kalip("dis-karekok", "bilinmiyor", "{a:tam} karekökü{soru}", _s("bilinmiyor"), ("a",)),
    Kalip("dis-sinif", "bilinmiyor", "sınıfta {a} öğrenci var, {b} tanesi gelmedi", _s("bilinmiyor"), AB),
    Kalip("dis-elma", "bilinmiyor", "{a} elmam vardı {b} tanesini yedim", _s("bilinmiyor"), AB),
    Kalip("dis-yol", "bilinmiyor", "{a} km yol gittim, {b} km daha var", _s("bilinmiyor"), AB),
    Kalip("dis-mac", "bilinmiyor", "maç {a}-{b} bitti", _s("bilinmiyor"), AB),
    Kalip("dis-para", "bilinmiyor", "{a} lira {b} kuruş borcum var", _s("bilinmiyor"), AB),
    Kalip("dis-tarih", "bilinmiyor", "ayın {a:tam} {b:tam} arasında tatildeyim", _s("bilinmiyor"), AB),
    Kalip("dis-kisi", "bilinmiyor", "toplantıya {a} kişi geldi", _s("bilinmiyor"), ("a",)),
    Kalip("dis-alisveris", "bilinmiyor", "{a} ekmek ve {b} süt aldım", _s("bilinmiyor"), AB),
    Kalip("dis-oda", "bilinmiyor", "{a} numaralı odaya git", _s("bilinmiyor"), ("a",)),
    Kalip("dis-dunya", "bilinmiyor", "{dunya}", _s("bilinmiyor")),
    Kalip("dis-birim", "bilinmiyor", "{a} metre kaç santim", _s("bilinmiyor"), ("a",)),
    Kalip("dis-yuzde", "bilinmiyor", "yüzde {a} indirimle {b} lira ne olur", _s("bilinmiyor"), AB),
    # sürüm 2: sayı geçen ama hesap olmayan gündelik cümleler, ve sayısız sohbet
    Kalip("dis-hatirlat", "bilinmiyor", "bana {a} dakika sonra hatırlat", _s("bilinmiyor"), ("a",)),
    Kalip("dis-yil", "bilinmiyor", "{a} yılında neler oldu", _s("bilinmiyor"), ("a",)),
    Kalip("dis-oner", "bilinmiyor", "bana {a} tane kitap öner", _s("bilinmiyor"), ("a",)),
    Kalip("dis-kisilik", "bilinmiyor", "{a} kişilik yemek tarifi ver", _s("bilinmiyor"), ("a",)),
    Kalip("dis-mac-uzadi", "bilinmiyor", "maç {a} dakika uzadı", _s("bilinmiyor"), ("a",)),
    Kalip("dis-kat", "bilinmiyor", "binamız {a} katlı", _s("bilinmiyor"), ("a",)),
    Kalip("dis-gecikme", "bilinmiyor", "tren {a} dakika rötar yaptı", _s("bilinmiyor"), ("a",)),
    Kalip("dis-liraya", "bilinmiyor", "{a} liraya ne alabilirim", _s("bilinmiyor"), ("a",)),
    Kalip("dis-sohbet", "bilinmiyor", "{sohbet}", _s("bilinmiyor")),
    # sürüm 3: sayılarla anlatılmış gerçek dünya durumları (sözel problemler). Sınav setlerindeki
    # cümle kalıpları bilerek kullanılmadı; farklı nesneler ve yapılar.
    Kalip("dis-arasinda", "bilinmiyor", "{a} {nesnebel} {b} {insanayr} arasında eşit dağıtsak", _s("bilinmiyor"), AB),
    Kalip("dis-aldim", "bilinmiyor", "{a} liraya {b} {nesne} aldım, tanesi kaça geldi", _s("bilinmiyor"), AB),
    Kalip("dis-sira", "bilinmiyor", "salonda {a} sıra var, her sırada {b} {insan} oturuyor", _s("bilinmiyor"), AB),
    Kalip("dis-raf", "bilinmiyor", "{a} rafın her birine {b} {nesne} koydum", _s("bilinmiyor"), AB),
    Kalip("dis-kalan", "bilinmiyor", "elimde {a} {nesne} vardı, {b} tanesini verdim", _s("bilinmiyor"), AB),
    Kalip("dis-hiz", "bilinmiyor", "saatte {a} km giden araba {b} saatte ne kadar yol alır", _s("bilinmiyor"), AB),
    Kalip("dis-takim", "bilinmiyor", "{a} {insan} {b} takıma ayrılacak", _s("bilinmiyor"), AB),
]

SOZLUK: dict[str, list[str]] = {
    # sürüm 2. "onun/ona/ondan" bilerek yok: "on" sayısının ekli hâliyle karışır.
    "basla": ["", "", "peki ", "ya ", "şimdi "],
    "reftam": ["bunun", "sonucun", "bu sayının", "bulduğun sayının", "çıkan sonucun"],
    "refayr": ["bundan", "sonuçtan", "bulduğun sayıdan", "çıkan sonuçtan"],
    "refyon": ["buna", "sonuca", "bulduğun sayıya", "bu sayıya"],
    "refbel": ["bunu", "sonucu", "bulduğun sayıyı", "çıkan sonucu"],
    "yanlis2": ["olmadı", "yanlış oldu", "hatalı buldun", "bu doğru değil"],
    "islembel": ["toplamayı", "çıkarmayı", "çarpmayı", "bölmeyi", "üs almayı"],
    "islemad": ["toplama", "çıkarma", "çarpma", "bölme"],
    "nesne": ["kitap", "bilye", "şeker", "çikolata", "defter", "top", "portakal", "simit", "kart", "boncuk"],
    "nesnebel": ["kitabı", "bilyeyi", "şekeri", "çikolatayı", "defteri", "topu", "portakalı", "simidi"],
    "insan": ["öğrenci", "çocuk", "kişi", "misafir", "oyuncu", "işçi"],
    "insanayr": ["öğrenci", "çocuk", "kişi", "misafir", "oyuncu", "arkadaş"],
    "sohbet": ["bana bir hikaye anlat", "canım sıkkın", "en iyi telefon hangisi", "bugün ne yesem",
               "müzik açar mısın", "türkçe öğrenmek zor mu", "film önerir misin", "uykum geldi",
               "nasıl kilo veririm", "hafta sonu ne yapsam", "bir şaka yap", "kitap okumayı sever misin"],
    "yanlis": ["yanlış", "hayır", "yanlış buldun", "bu yanlış", "yanlış hesapladın"],
    "evet": ["evet", "doğru", "evet doğru", "aynen"],
    "evet2": ["tamam doğru", "doğru bildin", "bravo", "tam isabet"],
    "nasil": ["nasıl buldun", "nasıl hesapladın", "neden", "açıkla"],
    "nasil2": ["bunu nasıl yaptın", "adım adım anlat", "niye öyle", "nasıl bildin"],
    "emin": ["emin misin", "ne kadar eminsin", "bundan emin misin"],
    "emin2": ["doğru mu bu", "kesin mi", "buna güvenebilir miyim"],
    "nereden": ["nereden biliyorsun", "nereden öğrendin"],
    "nereden2": ["bunu kim öğretti", "bu bilgi nereden geldi"],
    "yetenek": ["ne yapabiliyorsun", "neler biliyorsun", "yardım"],
    "yetenek2": ["neler sorabilirim", "sana ne sorabilirim", "neler yapabilirsin"],
    "kimsin": ["kimsin", "sen nesin", "kendini tanıt", "adın ne"],
    "selam": ["merhaba", "selam", "günaydın", "iyi akşamlar", "selamlar"],
    "tesekkur": ["teşekkürler", "sağ ol", "teşekkür ederim", "eyvallah", "çok sağ ol"],
    "veda": ["görüşürüz", "hoşça kal", "bay bay", "güle güle"],
    "icat": ["kendi yöntemini bul", "yöntem icat et"],
    "icat2": ["yöntemleri kendin keşfet", "kendi yöntemlerini geliştir"],
    "unut": ["bunu unut", "unut bunu"],
    "genelle": ["bundan bir kural çıkar", "genelle", "kuralını bul", "formülünü çıkar"],
    "kapat": ["hesap yapmadan cevapla", "sadece bildiklerinle cevap ver", "hesaplamadan cevapla",
              "hesap yapma"],
    "ac": ["artık hesaplayabilirsin", "hesap yapabilirsin", "hesaplama açık", "istediğin gibi hesapla"],
    "dunya": ["türkiye'de kaç il var", "bir yılda kaç gün var", "dünyanın çevresi kaç km", "pi kaç",
              "en büyük sayı ne", "ışık hızı kaç", "everest kaç metre", "bir haftada kaç saat var"],
    "dis": ["bugün hava nasıl", "bana bir şiir yaz", "saat kaç", "en sevdiğin renk ne", "bugün çok yoruldum",
            "istanbul'un nüfusu kaç", "bir fıkra anlat", "yarın yağmur yağacak mı", "kahve mi çay mı",
            "bilgisayarım çok yavaş", "bir sayı tut", "futbol maçı kaç kaç bitti"],
}


# ------------------------------------------------------------------ üretim
def _sample_number(rng: random.Random) -> int | float:
    r = rng.random()
    if r < 0.40:
        return rng.randint(0, 20)
    if r < 0.75:
        return rng.randint(21, 999)
    if r < 0.95:
        return rng.randint(1000, 9_999_999)
    return round(rng.uniform(0, 100), rng.choice([1, 2]))


#: "onu", "ona", "ondan", "onun": hem "on" sayısının ekli hâli hem "o" zamiri. Türkçede gerçekten iki
#: anlamlı; veride yazıyla kullanılmaz, rakamla yazılır (10'u, 10'a).
_ON_PRONOUN = {Case.BELIRTME, Case.YONELME, Case.AYRILMA, Case.TAMLAYAN, Case.VASITA}  # onla = onunla


def _render(n: int | float, case: Case, rng: random.Random, words_ok: bool = True) -> str:
    if isinstance(n, float):
        return yaz(n, case, "rakam", kesme=rng.random() > 0.15)
    r = rng.random()
    if r < 0.50:
        return yaz(n, case, "rakam", kesme=rng.random() > 0.15)
    if r < 0.60 and n >= 1000:
        return yaz(n, case, "binlik", kesme=rng.random() > 0.15)
    if not words_ok or (sayi_yazi(n)[-1] == "on" and case in _ON_PRONOUN):  # 10, 110, 710…
        return yaz(n, case, "rakam", kesme=rng.random() > 0.15)
    if r < 0.85 or n >= 100:
        return yaz(n, case, "yazi")
    return yaz(n, case, "bitisik")


_ASCII = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def _noise(text: str, rng: random.Random) -> str:
    if rng.random() < 0.15:
        text = text.translate(_ASCII)  # Türkçe karakter kullanmadan yazan kullanıcılar
    if rng.random() < 0.3:
        text = text[:1].upper() + text[1:]
    end = rng.random()
    if end < 0.2 and not text.endswith("?"):
        text += "?"
    elif end < 0.3:
        text += "."
    return text


def ornek(k: Kalip, rng: random.Random) -> tuple[str, dict[str, Any]]:
    values: dict[str, Any] = {name: _sample_number(rng) for name in k.sayilar}
    for _ in range(20):  # koşul (ör. sıfıra bölme yok) sağlanana kadar yeniden çek
        if k.kosul is None or k.kosul(values):
            break
        values = {name: _sample_number(rng) for name in k.sayilar}
    if "b" in values and k.metin.count("{b}li") and isinstance(values["b"], float):
        values["b"] = rng.randint(2, 12)
    if k.niyet == "iddia":
        values["op"] = rng.choice(["#", "@", "$", "&"]) if "{op}" in k.metin else None
        if values["op"] is None:
            values.pop("op")

    def fill(m: re.Match[str]) -> str:
        name, _, case = m.group(1).partition(":")
        if name == "soru":
            return rng.choice(_SORU)
        if name == "op":
            return str(values["op"])
        if name in SOZLUK:
            return rng.choice(SOZLUK[name])
        return _render(values[name], _CASES.get(case, Case.YALIN), rng)

    # Yazıyla yan yana iki sayı belirsizdir ("on beş yüz" = 10, 500 mü 1500 mü?): böyle bir yerde
    # ikinci sayı rakamla yazılır.
    prev_word_number = False

    def fill_safe(m: re.Match[str]) -> str:
        nonlocal prev_word_number
        name, _, case = m.group(1).partition(":")
        adjacent = m.start() > 0 and k.metin[m.start() - 1] == " " and k.metin[:m.start() - 1].endswith("}")
        if name in values and name != "op":
            text = _render(values[name], _CASES.get(case, Case.YALIN), rng,
                           words_ok=not (adjacent and prev_word_number))
            prev_word_number = not text[:1].isdigit()
            return text
        prev_word_number = False
        return fill(m)

    text = re.sub(r"\{([a-z0-9]+(?::[a-z]+)?)\}", fill_safe, k.metin)
    target = k.hedef({n: v for n, v in values.items()})
    return _noise(text, rng), target


def _sozcukler(k: Kalip) -> set[str]:
    """Kalıbın sabit sözcükleri (sayılar ve soru dolguları hariç); sözlük yer tutucuları açılır."""
    words: set[str] = set()
    for part in re.split(r"(\{[a-z0-9]+(?::[a-z]+)?\})", k.metin):
        m = re.fullmatch(r"\{([a-z0-9]+)(?::[a-z]+)?\}", part)
        if m:
            if m.group(1) in SOZLUK:
                for phrase in SOZLUK[m.group(1)]:
                    words.update(re.findall(r"[a-zçğıöşü]+|[^\w\s]", phrase))
            continue
        words.update(re.findall(r"[a-zçğıöşü]+|[^\w\s]", part))
    return words


def aileler_bol(kaliplar: list[Kalip], oran: float = 0.25, seed: int = 0) -> set[str]:
    """Geliştirme setine ayrılan aileler: her niyetten yaklaşık ``oran`` kadarı.

    **Adil bölme:** bir aile ancak bütün sabit sözcükleri ve işaretleri eğitimde kalan ailelerde de
    geçiyorsa ayrılır. Böylece geliştirme seti *yeni söyleyişi* sınar, hiç görülmemiş sözcüğü değil
    (ilk denemede "üssü" ve "/" yalnızca ayrılan ailelerde geçiyordu; model onları hiç görmemişti).
    Alan dışı ("bilinmiyor") aileler bu kuraldan muaftır.
    """
    rng = random.Random(seed)
    by_intent: dict[str, list[Kalip]] = {}
    for k in kaliplar:
        by_intent.setdefault(k.niyet, []).append(k)
    held: set[str] = set()
    for fams in by_intent.values():
        if len(fams) < 3:
            continue
        want = max(1, round(len(fams) * oran))
        for k in rng.sample(fams, len(fams)):
            if want == 0:
                break
            rest = set().union(*(_sozcukler(o) for o in kaliplar if o.aile not in held and o.aile != k.aile))
            # Alan dışı cümlelerde görülmemiş sözcük sınavın kendisidir: gerçekte hep yeni konular gelir.
            if k.niyet == "bilinmiyor" or _sozcukler(k) <= rest:
                held.add(k.aile)
                want -= 1
    return held


def uret(n: int, seed: int = 0, oran: float = 0.25) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rng = random.Random(seed)
    held = aileler_bol(KALIPLAR, oran, seed)
    train: list[dict[str, Any]] = []
    dev: list[dict[str, Any]] = []
    seen: set[str] = set()
    attempts = 0
    while len(train) + len(dev) < n and attempts < n * 5:
        attempts += 1
        k = rng.choice(KALIPLAR)
        text, target = ornek(k, rng)
        if text in seen:
            continue
        seen.add(text)
        row = {"metin": text, "hedef": target, "aile": k.aile}
        (dev if k.aile in held else train).append(row)
    return train, dev


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m dal.dil.uretec")
    ap.add_argument("--n", type=int, default=60_000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--cikti", default="veri/anlama")
    args = ap.parse_args(argv)
    train, dev = uret(args.n, args.seed)
    out = Path(args.cikti)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("egitim", train), ("gelistirme", dev)):
        with (out / f"{name}.jsonl").open("w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{len(train)} eğitim, {len(dev)} geliştirme örneği → {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
