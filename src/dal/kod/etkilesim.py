"""Kullanıcıyla konuşan program: soru soran, rastgele sayı tutan, bir şey olana kadar süren küçük programlar.

Bu dosya yalnızca **araçlardır**: bir programın hangi adımlardan oluşabileceği, bu adımların nasıl çalıştığı ve
Python'da nasıl yazıldığı. Hiçbir oyunun ne olduğunu bilmez; onu kullanıcı anlatır (``dal.kod.etkilesim_oku``).

Adımlar (düğümler):

* ``("sor", ad, soru, tür, dur)``: soru sorar, cevabı ``ad``a koyar (``dur``: bu söz yazılırsa cevap ``None`` olur)
* ``("rastgele", ad, alt, üst)``, ``("sec", ad, [metinler], paylar?)``, ``("ata", ad, ifade)``, ``("ekle", liste, ifade)``
* ``("yaz", [ifadeler])``, ``("eger", [(koşul, blok)], değilse)``, ``("dur",)``, ``("tekrar",)`` (başa dön)
* ``("cikar", liste, ifade)``, ``("listeden", ad, liste)`` (rastgele biri), ``("gez", ad, liste, blok)`` (içindekiler sırayla)
* ``("dongu", blok)``, ``("kez", n, sayaç, blok, bitince)``, ``("aralik", ad, baş, son, adım, blok)`` (son da içinde)

İki ayrı yerde çalışır ve aynı sonucu vermek zorundadır: buradaki yorumlayıcıda (sohbette oynarken) ve gerçek
Python'da (kum havuzunda sınanırken).

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: kod.cumle, kod.istek, kod.kum_havuzu
    Kullananlar: kod.etkilesim_canta, kod.etkilesim_cevap, kod.etkilesim_oku, kod.etkilesim_sans
"""

from __future__ import annotations

import json
import math
import random
import re
from collections import Counter
from collections.abc import Callable, Generator, Iterator
from dataclasses import dataclass, field
from typing import Any

from dal.kod.cumle import Program, calistir

Dugum = Any
EN_COK_ADIM = 20_000  # bir turda (iki soru arasında) çalıştırılacak en çok adım: sonsuz döngü Arboris'i kilitlemesin
SAYISIZ = "Bir sayı yaz."


@dataclass
class Etkilesim:
    """Tariften kurulan program."""

    govde: list[Dugum]
    islevler: dict[str, Program] = field(default_factory=dict)  # program içinde çağrılan küçük fonksiyonlar
    adimlar: list[str] = field(default_factory=list)  # tariften ne anlaşıldığı
    adlar: dict[str, str] = field(default_factory=dict)  # değişken → kullanıcının ona verdiği ad ("canavar_can" → "canavarın canı")


class Calismadi(Exception):
    """Program bir girdide hata verdi (sıfıra bölme, boş listenin en büyüğü…)."""


class CokUzun(Calismadi):
    """Girilen sayı aralığı burada çalıştırmak için çok uzun; programın kendisi yanlış değil."""


class _Dur(Exception):
    pass


class _Tekrar(Exception):
    """Döngünün başına dön."""


def sayi_oku(s: str) -> int | float | None:
    """Yazılan programdaki ``sayi_sor`` ile aynı kural: "7", "-3", "2,5"."""
    s = s.strip().replace(",", ".")
    if re.fullmatch(r"[+-]?[0-9]+", s):
        return int(s)
    return float(s) if re.fullmatch(r"[+-]?[0-9]+\.[0-9]+", s) else None


def kucuk(s: str) -> str:
    return s.replace("İ", "i").replace("I", "ı").lower()


def _metne(v: Any) -> str:
    return str(v)


def _katla(v: Any) -> str:
    """Listedeki bir şeyi ararken büyük küçük harfe bakılmaz."""
    return kucuk(str(v))


def _agirlik(paylar: Any) -> list[int]:
    """Kesirli payların tam sayı karşılığı: 1/2, 3/10, 1/5 → 50, 30, 20."""
    payda = math.lcm(*(p.denominator for p in paylar))
    payda = 100 if 100 % payda == 0 else payda
    return [int(p * payda) for p in paylar]


def _aralik(bas: Any, son: Any, adim: int) -> range:
    return range(int(bas), int(son) + (1 if adim > 0 else -1), adim)


# ---------------------------------------------------------------- çalıştırma

class Calisan:
    """Programı adım adım çalıştırır. ``devam(cevap)`` bir sonraki soruya kadar yazdıklarını döner."""

    def __init__(self, e: Etkilesim, rastgele: random.Random | None = None) -> None:
        self.e = e
        self.r = rastgele or random.Random()
        self.ortam: dict[str, Any] = {}
        self.gezilen: Counter[int] = Counter()  # hangi blok kaç kez çalıştı
        self.rastgeleler: list[Any] = []
        self.soru: tuple[str, str, str | None, str] | None = None  # (ad, tür, dur sözü, soru yazısı)
        self.bitti = False
        self._n = 0
        self._akis = self._calistir()

    def baslat(self) -> list[str]:
        return self._ilerle(None)

    def devam(self, cevap: str) -> list[str]:
        return self._ilerle(cevap)

    def _ilerle(self, cevap: str | None) -> list[str]:
        self._n = 0
        out: list[str] = []
        try:
            olay = self._akis.send(cevap)  # type: ignore[arg-type]
            while olay[0] == "yaz":
                out.append(olay[1])
                olay = next(self._akis)
            self.soru = olay[1]
        except StopIteration:
            self.bitti, self.soru = True, None
        return out

    def _calistir(self) -> Generator[tuple[str, Any], str, None]:
        yield from self._blok(self.e.govde)

    def _blok(self, b: list[Dugum]) -> Generator[tuple[str, Any], str, None]:
        self.gezilen[id(b)] += 1
        for d in b:
            yield from self._deyim(d)

    def _say(self) -> None:
        self._n += 1
        if self._n > EN_COK_ADIM:
            raise Calismadi("hiç soru sormadan sonsuza kadar dönüyor")

    def _deyim(self, d: Dugum) -> Generator[tuple[str, Any], str, None]:
        self._say()
        o, t = self.ortam, d[0]
        if t == "sor":
            _, ad, soru, tur, dur = d
            yazi = " ".join(_metne(self.deger(s)) for s in soru)
            while True:
                cevap = (yield "sor", (ad, tur, dur, yazi)).strip()
                if dur is not None and kucuk(cevap) == dur:
                    o[ad] = None
                    break
                if tur == "metin":
                    o[ad] = cevap
                    break
                n = sayi_oku(cevap)
                if n is not None:
                    o[ad] = n
                    break
                yield "yaz", SAYISIZ
        elif t == "rastgele":
            o[d[1]] = self.r.randint(d[2], d[3])
            self.rastgeleler.append(o[d[1]])
        elif t == "sec":
            o[d[1]] = self.r.choices(d[2], _agirlik(d[3]))[0] if len(d) > 3 else self.r.choice(d[2])
            self.rastgeleler.append(o[d[1]])
        elif t == "ata":
            o[d[1]] = self.deger(d[2])
        elif t == "ekle":
            o[d[1]].append(self.deger(d[2]))
        elif t == "cikar":
            v = _katla(self.deger(d[2]))
            yer = next((i for i, x in enumerate(o[d[1]]) if _katla(x) == v), None)
            if yer is not None:
                del o[d[1]][yer]
        elif t == "listeden":
            if not o[d[2]]:
                raise Calismadi(f"“{self.e.adlar.get(d[2], d[2])}” boşken içinden birini seçemem; boşsa ne yapacağımı söyle")
            o[d[1]] = self.r.choice(o[d[2]])
            self.rastgeleler.append(o[d[1]])
        elif t == "gez":
            for x in list(o[d[2]]):
                self._say()
                o[d[1]] = x
                yield from self._blok(d[3])
        elif t == "yaz":
            yield "yaz", " ".join(_metne(self.deger(x)) for x in d[1])
        elif t == "eger":
            for kosul, blok in d[1]:
                if self.deger(kosul):
                    yield from self._blok(blok)
                    return
            if d[2] is not None:
                yield from self._blok(d[2])
        elif t == "dur":
            raise _Dur
        elif t == "tekrar":
            raise _Tekrar
        elif t == "dongu":
            while True:
                try:
                    yield from self._blok(d[1])
                except _Dur:
                    return
                except _Tekrar:
                    pass
                self._say()
        elif t == "aralik":
            sayilar = _aralik(self.deger(d[2]), self.deger(d[3]), d[4])
            if len(sayilar) > EN_COK_ADIM // 2:
                raise CokUzun(f"{len(sayilar)} sayıya burada bakamam; programı kendi bilgisayarında çalıştırabilirsin")
            for i in sayilar:
                o[d[1]] = i
                try:
                    yield from self._blok(d[5])
                except _Dur:
                    return
                except _Tekrar:
                    pass
        elif t == "kez":
            for i in range(1, d[1] + 1):
                o[d[2]] = i
                try:
                    yield from self._blok(d[3])
                except _Dur:
                    return
                except _Tekrar:
                    pass
                self._say()
            if d[4] is not None:
                yield from self._blok(d[4])

    def deger(self, x: Dugum) -> Any:
        try:
            return self._deger(x)
        except (ArithmeticError, TypeError, ValueError) as h:
            raise Calismadi(type(h).__name__) from h

    def _deger(self, x: Dugum) -> Any:
        t = x[0]
        if t in ("sayi", "metin"):
            return x[1]
        if t == "ad":
            return self.ortam[x[1]]
        if t == "liste":
            return [self._deger(a) for a in x[1]]
        if t == "fn":
            tamam, v = calistir(self.e.islevler[x[1]], (self._deger(x[2]),))
            if not tamam:
                raise Calismadi(f"{x[1]} hata verdi")
            return v
        if t == "ve":
            return bool(self._deger(x[1]) and self._deger(x[2]))
        if t == "veya":
            return bool(self._deger(x[1]) or self._deger(x[2]))
        if t == "degil":
            return not self._deger(x[1])
        if t == "yok":
            return self._deger(x[1]) is None
        if t == "yuv":
            return round(self._deger(x[1]), 2)
        if t == "boy":
            return len(self._deger(x[1]))
        if t == "birles":
            return ", ".join(map(_metne, self._deger(x[1]))) or "boş"
        if t in ("icinde", "kac"):
            v = _katla(self._deger(x[2]))
            n = sum(_katla(y) == v for y in self._deger(x[1]))
            return n if t == "kac" else n > 0
        a, b = self._deger(x[1]), self._deger(x[2])
        if t in ("==", "!=") and isinstance(a, str) and isinstance(b, str):
            a, b = kucuk(a), kucuk(b)
        return _ISLEM[t](a, b)


_ISLEM: dict[str, Callable[[Any, Any], Any]] = {
    "+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b, "/": lambda a, b: a / b,
    "==": lambda a, b: a == b, "!=": lambda a, b: a != b, "<": lambda a, b: a < b, ">": lambda a, b: a > b,
    "<=": lambda a, b: a <= b, ">=": lambda a, b: a >= b,
}


# ---------------------------------------------------------------- Python'da yazma

_SAYI_SOR = '''def sayi_sor(soru):
    while True:
        cevap = input(soru).strip().replace(",", ".")
        if re.fullmatch(r"[+-]?[0-9]+", cevap):
            return int(cevap)
        if re.fullmatch(r"[+-]?[0-9]+\\.[0-9]+", cevap):
            return float(cevap)
        print("Bir sayı yaz.")
'''
_SAYI_SOR_DUR = '''def sayi_sor(soru, dur=None):
    while True:
        cevap = input(soru).strip().replace(",", ".")
        if dur is not None and kucuk(cevap) == dur:
            return None
        if re.fullmatch(r"[+-]?[0-9]+", cevap):
            return int(cevap)
        if re.fullmatch(r"[+-]?[0-9]+\\.[0-9]+", cevap):
            return float(cevap)
        print("Bir sayı yaz.")
'''
_KUCUK = '''def kucuk(metin):
    return metin.replace("İ", "i").replace("I", "ı").lower()
'''


_KAC_TANE = '''def kac_tane(liste, aranan):
    return sum(kucuk(str(x)) == kucuk(str(aranan)) for x in liste)
'''
_CIKAR = '''def cikar(liste, aranan):
    for i, x in enumerate(liste):
        if kucuk(str(x)) == kucuk(str(aranan)):
            del liste[i]
            return
'''


def dugumler(x: Any) -> Iterator[Dugum]:
    """Programdaki bütün düğümler."""
    if isinstance(x, tuple) and x and isinstance(x[0], str):
        yield x
    if isinstance(x, (tuple, list)):
        for y in x:
            yield from dugumler(y)


def _metin_mi(x: Dugum, metinler: set[str]) -> bool:
    return bool(x[0] == "metin" or (x[0] == "ad" and x[1] in metinler))


def _kucuk_metin(x: Dugum) -> bool:
    return bool(x[0] == "metin" and kucuk(x[1]) == x[1])


class _Yazar:
    def __init__(self, e: Etkilesim) -> None:
        self.e = e
        hepsi = list(dugumler(e.govde))
        self.metinler = ({d[1] for d in hepsi if d[0] == "sor" and d[3] == "metin"}
                         | {d[1] for d in hepsi if d[0] == "sec"})
        self.sorular = [d for d in hepsi if d[0] == "sor"]
        self.kucuk = any(d[4] is not None for d in self.sorular) or any(
            d[0] in ("==", "!=") and (_metin_mi(d[1], self.metinler) or _metin_mi(d[2], self.metinler)) for d in hepsi)
        self.rastgele = any(d[0] in ("rastgele", "sec", "listeden") for d in hepsi)
        self.metinler |= {d[1] for d in hepsi if d[0] in ("listeden", "gez")}
        # içine yalnız tarifte küçük harfle yazılmış sözler konan listede harf büyüklüğüne bakmak gerekmez
        konan = [(d[1], d[2]) for d in hepsi if d[0] == "ekle"] + [
            (d[1], v) for d in hepsi if d[0] == "ata" and d[2][0] == "liste" for v in d[2][1]]
        self.sabit = {a for a, _ in konan} | {d[1] for d in hepsi if d[0] == "ata" and d[2][0] == "liste"}
        self.sabit -= {a for a, v in konan if not _kucuk_metin(v)}
        self.metinli = {a for a in {d[1] for d in hepsi if d[0] == "ata" and d[2][0] == "liste"} if all(
            v[0] == "metin" or (v[0] == "ad" and v[1] in self.metinler) for b, v in konan if b == a)}
        aranan = [(d[1][1], d[2]) for d in hepsi if d[0] in ("icinde", "kac")]
        cikan = [(d[1], d[2]) for d in hepsi if d[0] == "cikar"]
        self.kac_tane = any(not self._sade(a, v) for a, v in aranan)
        self.cikar = any(not self._sade(a, v) for a, v in cikan)
        self.kucuk = self.kucuk or self.kac_tane or self.cikar
        self.kesin: set[int] = set()  # içinde olduğu az önce sınanmış çıkarmalar

    def _sade(self, liste: str, v: Dugum) -> bool:
        """"iksir" in canta demek yeterli mi?"""
        return liste in self.sabit and _kucuk_metin(v)

    def yaz(self) -> str:
        from dal.kod.istek import _python

        sayisal = [d for d in self.sorular if d[3] == "sayi"]
        durlu = any(d[4] is not None for d in sayisal)
        ust = [*(["import random"] if self.rastgele else []), *(["import re"] if sayisal else [])]
        parcalar = ["\n".join(ust) + "\n"] if ust else []
        if self.kucuk:
            parcalar.append(_KUCUK)
        if sayisal:
            parcalar.append(_SAYI_SOR_DUR if durlu else _SAYI_SOR)
        if self.kac_tane:
            parcalar.append(_KAC_TANE)
        if self.cikar:
            parcalar.append(_CIKAR)
        dil, _ = _python()
        for ad, p in self.e.islevler.items():
            kod = re.sub(r"^def f\(", f"def {ad}(", dil.yaz(p.govde, p.parametreler, parcalar=p.parcalar), flags=re.M)
            for tanim in re.split(r"\n\n(?=def )", kod.strip()):
                if tanim + "\n" not in parcalar:
                    parcalar.append(tanim + "\n")
        parcalar.append("\n".join(self._blok(self.e.govde, 0)) + "\n")
        return "\n".join(parcalar)

    def _blok(self, b: list[Dugum], g: int) -> list[str]:
        out = [s for d in b for s in self._deyim(d, g)]
        return out or ["    " * g + "pass"]

    def _deyim(self, d: Dugum, g: int) -> list[str]:
        b, t = "    " * g, d[0]
        if t == "sor":
            _, ad, soru, tur, dur = d
            yazi = self._soru(soru)
            if tur == "sayi":
                return [f"{b}{ad} = sayi_sor({yazi}{', ' + _t(dur) if dur is not None else ''})"]
            return [f"{b}{ad} = input({yazi}).strip()"]
        if t == "rastgele":
            return [f"{b}{d[1]} = random.randint({d[2]}, {d[3]})"]
        if t == "sec":
            liste = f"[{', '.join(_t(m) for m in d[2])}]"
            return [f"{b}{d[1]} = random.choices({liste}, weights={_agirlik(d[3])})[0]" if len(d) > 3 else f"{b}{d[1]} = random.choice({liste})"]
        if t == "ata":
            v = d[2]
            if v[0] == "+" and v[1] == ("ad", d[1]):
                return [f"{b}{d[1]} += {self._ifade(v[2])}"]
            if v[0] == "-" and v[1] == ("ad", d[1]):
                return [f"{b}{d[1]} -= {self._ifade(v[2])}"]
            return [f"{b}{d[1]} = {self._ifade(v)}"]
        if t == "ekle":
            return [f"{b}{d[1]}.append({self._ifade(d[2])})"]
        if t == "cikar":
            if not self._sade(d[1], d[2]):
                return [f"{b}cikar({d[1]}, {self._ifade(d[2])})"]
            al = f"{d[1]}.remove({self._ifade(d[2])})"
            return [b + al] if id(d) in self.kesin else [f"{b}if {self._ifade(d[2])} in {d[1]}:", f"{b}    {al}"]
        if t == "listeden":
            return [f"{b}{d[1]} = random.choice({d[2]})"]
        if t == "gez":
            return [f"{b}for {d[1]} in list({d[2]}):", *self._blok(d[3], g + 1)]
        if t == "yaz":
            return [f"{b}print({', '.join(self._kosul(x) for x in d[1])})"]
        if t == "eger":
            out: list[str] = []
            for i, (kosul, blok) in enumerate(d[1]):
                if kosul[0] == "icinde":
                    ilk = next((x for x in blok if x[0] != "yaz" and kosul[1][1] in (x[1], x[-1])), None)
                    if ilk is not None and ilk[0] == "cikar" and ilk[2] == kosul[2]:
                        self.kesin.add(id(ilk))
                out += [f"{b}{'elif' if i else 'if'} {self._kosul(kosul)}:", *self._blok(blok, g + 1)]
            return out if d[2] is None else [*out, f"{b}else:", *self._blok(d[2], g + 1)]
        if t == "dur":
            return [f"{b}break"]
        if t == "tekrar":
            return [f"{b}continue"]
        if t == "dongu":
            return [f"{b}while True:", *self._blok(d[1], g + 1)]
        if t == "aralik":
            bas, son = (str(x[1]) if x[0] == "sayi" else f"int({self._kosul(x)})" for x in (d[2], d[3]))
            yon = 1 if d[4] > 0 else -1
            son = str(d[3][1] + yon) if d[3][0] == "sayi" else f"{son} {'+' if yon > 0 else '-'} 1"
            return [f"{b}for {d[1]} in range({bas}, {son}{'' if d[4] == 1 else f', {d[4]}'}):", *self._blok(d[5], g + 1)]
        out = [f"{b}for {d[2]} in range(1, {d[1] + 1}):", *self._blok(d[3], g + 1)]
        return out if d[4] is None else [*out, f"{b}else:", *self._blok(d[4], g + 1)]

    def _soru(self, soru: list[Dugum]) -> str:
        if all(s[0] in ("metin", "sayi") for s in soru):
            return _t(" ".join(str(s[1]) for s in soru) + " ")
        ic = " ".join(s[1].replace("{", "{{").replace("}", "}}") if s[0] == "metin" else "{" + self._ifade(s) + "}" for s in soru)
        return "f" + _t(ic + " ")

    def _kosul(self, x: Dugum) -> str:
        s = self._ifade(x)
        return s[1:-1] if s.startswith("(") and (x[0] in _ISLEM or x[0] in ("ve", "veya", "degil", "yok", "icinde")) else s

    def _ifade(self, x: Dugum) -> str:
        t = x[0]
        if t == "metin":
            return _t(x[1])
        if t == "sayi":
            return str(x[1])
        if t == "ad":
            return str(x[1])
        if t == "liste":
            return "[" + ", ".join(self._ifade(a) for a in x[1]) + "]"
        if t == "fn":
            return f"{x[1]}({self._ifade(x[2])})"
        if t in ("ve", "veya"):
            return f"({self._ifade(x[1])} {'and' if t == 've' else 'or'} {self._ifade(x[2])})"
        if t == "boy":
            return f"len({self._ifade(x[1])})"
        if t == "birles":
            ic = self._ifade(x[1])
            return f'", ".join({ic if x[1][1] in self.metinli else f"map(str, {ic})"}) or "boş"'
        if t in ("icinde", "kac"):
            sade = self._sade(x[1][1], x[2])
            if t == "kac":
                return f"{x[1][1]}.count({self._ifade(x[2])})" if sade else f"kac_tane({x[1][1]}, {self._ifade(x[2])})"
            return f"({self._ifade(x[2])} in {x[1][1]})" if sade else f"(kac_tane({x[1][1]}, {self._ifade(x[2])}) > 0)"
        if t == "degil" and x[1][0] == "icinde":
            sade = self._sade(x[1][1][1], x[1][2])
            return f"({self._ifade(x[1][2])} not in {x[1][1][1]})" if sade else f"(kac_tane({x[1][1][1]}, {self._ifade(x[1][2])}) == 0)"
        if t == "degil":
            return f"(not {self._ifade(x[1])})"
        if t == "yuv":
            return f"round({self._kosul(x[1])}, 2)"
        if t == "yok":
            return f"({self._ifade(x[1])} is None)"
        a, b = (self._yan(x[1]), self._yan(x[2])) if t in ("==", "!=") and (
            _metin_mi(x[1], self.metinler) or _metin_mi(x[2], self.metinler)) else (self._ifade(x[1]), self._ifade(x[2]))
        return f"({a} {t} {b})"

    def _yan(self, x: Dugum) -> str:
        return _t(kucuk(x[1])) if x[0] == "metin" else f"kucuk({self._ifade(x)})"


def _t(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


def python_yaz(e: Etkilesim) -> str:
    """Programın Python hâli (bilgisayarda tek başına çalışır)."""
    return _Yazar(e).yaz()


# ---------------------------------------------------------------- kendi kendine oynama

@dataclass
class Oyun:
    """Bir deneme: neler yazıldı, neler soruldu, ne cevap verildi."""

    satirlar: list[tuple[str, str]] = field(default_factory=list)  # ("program" | "ben", yazı)
    cevaplar: list[str] = field(default_factory=list)
    rastgeleler: list[Any] = field(default_factory=list)
    gezilen: set[int] = field(default_factory=set)
    bitti: bool = False
    hata: str = ""

    @property
    def cikti(self) -> str:
        """Gerçek Python'un yazması beklenen (sorular kendi satırında, cevaplar görünmez)."""
        return "".join(s + "\n" for k, s in self.satirlar if k == "program")


def _adaylar(c: Calisan, e: Etkilesim, r: random.Random) -> list[str]:
    """Oyuncunun yazabileceği şeyler: programdaki sabitler ve o anki değerler, bir altı ve bir üstü. Oyuncu
    programın içini görür; amaç kazanmak değil, her durumu denemektir."""
    assert c.soru is not None
    _, tur, dur, _ = c.soru
    out: list[str] = [dur] if dur is not None else []
    degerler = [v for v in c.ortam.values() if v is not None and not isinstance(v, list)]
    hepsi = list(dugumler(e.govde))
    if tur == "metin":
        out += [x[1] for d in hepsi if d[0] in ("icinde", "kac", "ekle", "cikar") for x in d[1:] if x[0] == "metin"]
        out += [x[1] for d in hepsi if d[0] in ("==", "!=") for x in d[1:] if x[0] == "metin"]
        out += [m for d in hepsi if d[0] == "sec" for m in d[2]] + ["merhaba", "kazak", "Ayşe"]
        return [*out, *(v for v in degerler if isinstance(v, str))]
    sayilar: list[Any] = [v for v in degerler if isinstance(v, (int, float)) and not isinstance(v, bool)]
    sayilar += [d[1] for d in hepsi if d[0] == "sayi"] + [n for p in e.islevler.values() for n in p.sabitler
                                                          if isinstance(n, (int, float))]
    for d in hepsi:  # hesap sorusunun doğru cevabı
        if d[0] in ("+", "-", "*", "/", "fn"):
            try:
                v = c.deger(d)
            except (Calismadi, KeyError):
                continue
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                sayilar.append(v)
    genis = [n + k for n in sayilar if abs(n) <= 10**6 for k in (0, 1, -1)] + [r.randint(-3, 30), r.randint(1, 100), 2, 7]
    return out + [f"{n:.6f}".rstrip("0").rstrip(".") if isinstance(n, float) else str(n) for n in genis]


def oyna(e: Etkilesim, tohum: int, en_cok: int = 60, inatci: bool = False) -> Oyun:
    """Programı kendi kendine baştan sona oynar. ``inatci``: aynı soruya çoğu kez aynı cevabı verir; artıp azalan bir değer
    ancak öyle sınırına varır."""
    onceki: dict[str, str] = {}
    r = random.Random(tohum)
    c, o = Calisan(e, random.Random(tohum + 1)), Oyun()
    try:
        o.satirlar += [("program", s) for s in c.baslat()]
        while not c.bitti and len(o.cevaplar) < en_cok:
            assert c.soru is not None
            cevap = onceki.get(c.soru[0], "") if inatci and r.random() < 0.9 else ""
            cevap = onceki[c.soru[0]] = cevap or r.choice(_adaylar(c, e, r))
            o.satirlar += [("program", c.soru[3]), ("ben", cevap)]
            o.cevaplar.append(cevap)
            o.satirlar += [("program", s) for s in c.devam(cevap)]
    except CokUzun:
        pass  # uzun aralık programın yanlışı değildir; bu deneme sayılmaz
    except Calismadi as h:
        o.hata = str(h)
    o.bitti, o.gezilen, o.rastgeleler = c.bitti, set(c.gezilen), c.rastgeleler
    return o


_DENE = '''import random
_cevaplar = iter({cevaplar!r})
_sayilar = iter({sayilar!r})
random.randint = lambda a, b: next(_sayilar)
random.choice = lambda s: next(_sayilar)
random.choices = lambda s, weights=None: [next(_sayilar)]
def input(soru=""):
    print(soru.rstrip() if soru.strip() else soru)
    return next(_cevaplar)
'''


@dataclass
class Sinama:
    """Kendi kendine oynamanın sonucu."""

    oyunlar: list[Oyun] = field(default_factory=list)
    hata: str = ""  # doluysa program verilmez
    gorulmeyen: list[Any] = field(default_factory=list)  # hiçbir oyunda çalışmayan koşullar

    @property
    def biten(self) -> list[Oyun]:
        return [o for o in self.oyunlar if o.bitti and not o.hata]


def sina(e: Etkilesim, kac: int = 60) -> Sinama:
    """Programı ``kac`` kez kendi kendine oynar; sonra oyunları gerçek Python'da aynı cevaplarla tekrarlar."""
    from dal.kod.kum_havuzu import calistir_toplu

    if not any(d[0] in ("sor", "rastgele", "sec", "listeden") for d in dugumler(e.govde)):
        kac = 1  # soru da şans da yok: her çalıştırma aynıdır
    s = Sinama([oyna(e, i) for i in range(kac)])
    if e.adlar and kac > 1:
        s.oyunlar += [oyna(e, kac + i, 200, inatci=True) for i in range(20)]
        if not s.biten:  # 1000'den 10'ar 10'ar inmek uzun sürer
            s.oyunlar += [oyna(e, kac + 20 + i, 2000, inatci=True) for i in range(6)]
    hatali = next((o for o in s.oyunlar if o.hata), None)
    if hatali is not None:
        s.hata = hatali.hata if "boşken" in hatali.hata else f"kendi denememde hata verdi ({hatali.hata}); yazdığım son cevap: “{(hatali.cevaplar or [''])[-1]}”"
        return s
    if not s.biten:
        s.hata = "programı kaç kez denediysem hiç bitmedi; nasıl biteceğini söyler misin?"
        return s
    gezilen: set[int] = set().union(*(o.gezilen for o in s.oyunlar))
    s.gorulmeyen = [k for d in dugumler(e.govde) if d[0] == "eger" for k, blok in d[1] if id(blok) not in gezilen]
    kod = python_yaz(e)
    secilen = sorted(s.biten, key=lambda o: -len(o.gezilen))[:4] + s.biten[:6]
    gozlem = calistir_toplu([_DENE.format(cevaplar=o.cevaplar, sayilar=o.rastgeleler) + kod for o in secilen])
    for o, g in zip(secilen, gozlem, strict=True):
        if g.hata is not None or [x.rstrip() for x in g.cikti.split("\n")] != [x.rstrip() for x in o.cikti.split("\n")]:
            s.hata = "yazdığım program gerçek Python'da beklediğim gibi davranmadı" + (f" ({g.hata})" if g.hata else "")
            return s
    return s


def kapsanmayan(e: Etkilesim) -> list[str]:
    """İki seçimin karşılaştırıldığı programda ne olacağı söylenmemiş durumlar: "sen “taş”, ben “makas”"."""
    hepsi = list(dugumler(e.govde))
    sec = [d for d in hepsi if d[0] == "sec"]
    sor = [d for d in hepsi if d[0] == "sor" and d[3] == "metin"]
    if len(sec) != 1 or len(sor) != 1:
        return []
    kollar = [d for d in hepsi if d[0] == "eger"]
    if not kollar or any(d[2] is not None for d in kollar) or any(
            x[0] == "ad" and x[1] not in (sec[0][1], sor[0][1]) for d in kollar for k, _ in d[1] for x in dugumler(k)):
        return []
    c, out = Calisan(e), []
    for ben in sec[0][2]:
        for sen in sec[0][2]:
            c.ortam = {sor[0][1]: ben, sec[0][1]: sen}
            if not any(c.deger(k) for d in kollar for k, _ in d[1]):
                out.append(f"sen “{ben}”, ben “{sen}”")
    return out


def ornek_oyun(s: Sinama) -> Oyun:
    """Gösterilecek deneme: en çok durumu gören, kısa bir oyun."""
    return min(s.biten, key=lambda o: (-len(o.gezilen), abs(len(o.cevaplar) - 4)))
