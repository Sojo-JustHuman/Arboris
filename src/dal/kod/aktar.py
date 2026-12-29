"""Aktarma: izleyerek bulunan programı Arboris'in hafızasındaki program biçimine çevirir.

Yeni bir hafıza kurulmaz. Örnekle öğretilen programların durduğu birikim (``kod.ogretim``) kullanılır; oraya
giren program adıyla istenir, cümlede başka programlarla birleştirilir ve çözücüye yapı taşı olur.

Bulunan program Python yazısıdır, hafızadaki ise kavram ağacıdır (``kod.cekirdek``). Karşılığı olmayan bir işlem
kalıp olarak öğrenilir (``kod.kalip``); o da olmuyorsa yaklaşık çeviri yapılmaz, saklanmaz. Çeviri de asıl fonksiyonla yeni girdilerde yeniden karşılaştırılır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.birikim, core.degerler, kod.cumle, kod.gozlem, kod.istek, kod.kalip,
        kod.kesif, kod.ogretim, kod.taslar
    Kullananlar: kod.gozlem
"""

from __future__ import annotations

import ast
import random
import time
from collections.abc import Callable
from contextlib import suppress
from dataclasses import dataclass
from typing import Any

from dal.core.birikim import Birikim, Parca, ortak_tur
from dal.core.degerler import oku
from dal.kod.cumle import AD, Dugum, K, M, S, Y, _eylemler
from dal.kod.gozlem import DENEME, Ogrenilen, _girdiler, ayni, dene
from dal.kod.kalip import Kapali, adlandir, bosalt

KAYNAK = "izleme"
_IKILI = {ast.Add: "topla", ast.Sub: "cikar", ast.Mult: "carp", ast.Div: "bol", ast.FloorDiv: "bol_tam", ast.Mod: "kalan"}
_TUR = {"sayı": "sayi", "tam sayı": "sayi", "sayılar": "liste", "tam sayılar": "liste", "metin": "metin", "metinler": "liste"}


@dataclass
class Aktarma:
    parca: Parca | None = None
    neden: str = ""  # saklanmadıysa
    tam_sayi: bool = False  # çekirdekte tam bölme ve kalan yalnız tam sayıyla tanımlı: orada denendi


class Cevrilmez(Exception):
    """Hafızadaki biçimde karşılığı olmayan yapı."""


class _Taninmadi(Exception):
    """Bu düğümün hazır karşılığı yok (içindekilere daha bakılmadı)."""


class _Cevirici:
    def __init__(self, taslar: dict[str, str], yeniden: bool = False) -> None:
        self.taslar = taslar  # hazır yapı (``max``, ``str.upper``) → birikimdeki taşın adı
        self.yeniden = yeniden  # hazır karşılıklar dar geldi: işlemler baştan, kalıp olarak öğrenilir
        self.gecici = 0

    def ifade(self, d: ast.expr) -> Dugum:
        yollar = (self.hazir, self.kalip)
        yalin = isinstance(d, ast.Name | ast.Constant)
        for yol in reversed(yollar) if self.yeniden and not yalin else yollar:
            with suppress(_Taninmadi):
                return yol(d)
        raise Cevrilmez(ast.unparse(d))

    def kalip(self, d: ast.expr) -> Dugum:
        try:
            yazi, ic = bosalt(d)
            ad = adlandir(yazi)
        except Kapali:
            raise _Taninmadi from None
        return ("parca", ad, *map(self.ifade, ic))

    def hazir(self, d: ast.expr) -> Dugum:
        """Hafızada hazır karşılığı olan yapı. Karşılık yoksa içindekiler çevrilmeden ``_Taninmadi``: yoksa iç içe
        işlemlerde her kat iki kez çevrilir, süre katlanarak büyürdü."""
        match d:
            case ast.Name(id=ad):
                return AD(ad)
            case ast.Constant(value=str(v)):
                return M(v)
            case ast.Constant(value=bool(v)):
                return K("esit", S(0), S(0 if v else 1))
            case ast.Constant(value=int() | float() as v):
                return S(v)
            case ast.UnaryOp(op=ast.USub(), operand=ast.Constant(value=int() | float() as v)):
                return S(-v)
            case ast.UnaryOp(op=ast.USub(), operand=x):
                return K("cikar", S(0), self.ifade(x))
            case ast.UnaryOp(op=ast.Not(), operand=x):
                return Y("degil", self.ifade(x))
            case ast.List(elts=[]):
                return ("liste", [])
            case ast.BinOp(left=a, op=ast.Add(), right=ast.List(elts=[b])):
                return Y("ekle", self.ifade(a), self.ifade(b))
            case ast.BinOp(left=a, op=op, right=b) if type(op) in _IKILI:
                return K(_IKILI[type(op)], self.ifade(a), self.ifade(b))
            case ast.BoolOp(op=op, values=[ilk, *kalan]):
                s = self.ifade(ilk)
                for x in kalan:
                    s = Y("ve" if isinstance(op, ast.And) else "veya", s, self.ifade(x))
                return s
            case ast.Compare(left=a, ops=[op], comparators=[b]):
                return self.karsilastir(a, op, b)
            case ast.Subscript(value=x, slice=ast.Slice(lower=a, upper=b, step=None)):
                s = self.ifade(x)
                s = Y("ilk", s, self.ifade(b)) if b is not None else s
                return Y("sonrasi", s, self.ifade(a)) if a is not None else s
            case ast.Subscript(value=x, slice=ast.Slice(lower=None, upper=None, step=ast.UnaryOp(
                    op=ast.USub(), operand=ast.Constant(value=1)))):
                return Y("ters", self.ifade(x))
            case ast.Subscript(value=x, slice=ast.UnaryOp(op=ast.USub(), operand=ast.Constant(value=1))):
                return Y("son", self.ifade(x))
            case ast.Subscript(value=x, slice=ast.expr() as i) if not isinstance(i, ast.Slice):
                return K("indeks", self.ifade(x), self.ifade(i))
            case ast.Call(func=ast.Name(id="len"), args=[x], keywords=[]):
                return K("uzunluk", self.ifade(x))
            case ast.Call(func=ast.Name(id=ad), args=g, keywords=[]):
                return self.tas(ad, g)
            case ast.Call(func=ast.Attribute(value=x, attr=ad), args=g, keywords=[]):
                return self.tas("." + ad, [x, *g])
        raise _Taninmadi

    def tas(self, ad: str, g: list[ast.expr]) -> Dugum:
        t = self.taslar.get(f"{ad}/{len(g)}")
        if t is None:
            raise _Taninmadi
        return ("parca", t, *map(self.ifade, g))

    def karsilastir(self, sol: ast.expr, op: ast.cmpop, sag: ast.expr) -> Dugum:
        if isinstance(op, ast.Is | ast.IsNot):
            raise _Taninmadi
        a, b = self.ifade(sol), self.ifade(sag)
        match op:
            case ast.Lt():
                return K("kucuk", a, b)
            case ast.Gt():
                return K("kucuk", b, a)
            case ast.LtE():
                return Y("degil", K("kucuk", b, a))
            case ast.GtE():
                return Y("degil", K("kucuk", a, b))
            case ast.Eq():
                return K("esit", a, b)
            case ast.NotEq():
                return Y("degil", K("esit", a, b))
            case ast.In():
                return Y("icinde", a, b)
            case ast.NotIn():
                return Y("degil", Y("icinde", a, b))
        raise _Taninmadi

    def blok(self, satirlar: list[ast.stmt]) -> list[Any]:
        e, cikti = _eylemler(), list[Any]()
        for d in satirlar:
            match d:
                case ast.Return(value=ast.expr() as v):
                    cikti.append([e["dondur"], self.ifade(v)])
                case ast.Assign(targets=[ast.Name(id=ad)], value=v):
                    if not (isinstance(v, ast.Name) and v.id == ad):  # ``a = a`` bir şey yapmaz
                        cikti.append([e["ata"], AD(ad), self.ifade(v)])
                case ast.If(body=[ast.Raise()], orelse=[]):
                    pass  # boş listede hata: ardından gelen adım zaten hata verir, karşılaştırma bunu sınar
                case ast.If(test=k, body=evet, orelse=hayir):
                    cikti += self.eger(self.ifade(k), self.blok(evet), self.blok(hayir))
                case ast.For(target=ast.Name(id=i), iter=ast.Call(func=ast.Name(id="range"), args=[a, b]), body=ic, orelse=[]):
                    cikti += self.dongu(i, a, self.ifade(b), self.blok(ic))
                case _:
                    raise Cevrilmez(ast.unparse(d))
        return cikti

    def yeni(self) -> Dugum:
        self.gecici += 1
        return AD(f"g{self.gecici}")

    def eger(self, k: Any, evet: list[Any], hayir: list[Any]) -> list[Any]:
        """Hafızada "değilse" yok. Evet kolu dönüyorsa devamı zaten "değilse"dir; dönmüyorsa koşul bir kez tutulur."""
        e = _eylemler()
        if not evet:
            return [[e["eger"], Y("degil", k), hayir]] if hayir else []
        if not hayir:
            return [[e["eger"], k, evet]]
        if evet[-1][0] == e["dondur"]:
            return [[e["eger"], k, evet], *hayir]
        g = self.yeni()
        return [[e["ata"], g, k], [e["eger"], g, evet], [e["eger"], Y("degil", g), hayir]]

    def dongu(self, i: str, bas: ast.expr, son: Any, ic: list[Any]) -> list[Any]:
        e = _eylemler()
        if isinstance(bas, ast.Constant) and bas.value == 0:
            return [[e["dongu"], AD(i), son, ic]]
        g, b = self.yeni(), self.ifade(bas)
        return [[e["dongu"], g, K("cikar", son, b), [[e["ata"], AD(i), K("topla", g, b)], *ic]]]


def tas_sozlugu(birikim: Birikim) -> dict[str, str]:
    """Birikimdeki hazır yapılar: ``max/1`` → taşın adı. Taşın türü yalnız aramada kullanılır, hesabı değiştirmez."""
    from dal.kod.taslar import tas_coz, tas_mi

    s: dict[str, str] = {}
    for p in birikim.alan_parcalari("kod").values():
        if tas_mi(p.ad) and not p.ad.startswith("py|-|:"):
            sar, yapi = tas_coz(p.ad)
            if not sar:
                kisa = "." + yapi.partition(".")[2] if "." in yapi else yapi
                s.setdefault(f"{kisa}/{len(p.parametreler)}", p.ad)
    return s


def cevir(kod: str, taslar: dict[str, str], yeniden: bool = False) -> tuple[tuple[str, ...], list[Any]]:
    """Bulunan programın (``def f(x0, …)``) girdi adları ve kavram ağacı. Çevrilemiyorsa ``Cevrilmez``."""
    f = ast.parse(kod).body[0]
    if not isinstance(f, ast.FunctionDef):
        raise Cevrilmez("fonksiyon değil")
    return tuple(a.arg for a in f.args.args), _Cevirici(taslar, yeniden).blok(f.body)


def aktar(f: Callable[..., Any], o: Ogrenilen, ad: str, birikim: Birikim, tohum: int = 7) -> Aktarma:
    """Öğrenilen programı ``ad``ıyla hafızaya yazar. Yazamazsa nedenini söyler; o zaman hafıza değişmez."""
    from dal.kod.ogretim import ad_kimligi

    ad = " ".join(ad.split())
    if not o.anlasildi:
        return Aktarma(neden="fonksiyonu anlayamadım")
    if sum(c.isalpha() for c in ad) < 3:
        return Aktarma(neden="en az üç harfli bir ad gerekli")
    if (var := birikim.bul("kod", ad_kimligi(ad))) is not None and not var.aday:
        return Aktarma(neden=f"“{ad}” adında bir program zaten var; başka bir ad ver")
    tam = tuple({"sayı": "tam sayı", "sayılar": "tam sayılar"}.get(t, t) for t in o.turler)
    taslar, ilk_fark = tas_sozlugu(birikim), ""
    # Hafızadaki karşılık Python'unkinden dar olabilir (eksi sıra yok, kalan yalnız tam sayıyla). O zaman sonuçlar
    # tutmaz; aynı işlemler bir de kalıp olarak öğrenilip denenir. Yalnız tam sayıyla tutmak en son çaredir.
    for turler, yeniden in ((o.turler, False), (o.turler, True), (tam, False), (tam, True)):
        try:
            parametreler, govde = cevir(o.kod, taslar, yeniden)
        except Cevrilmez as h:
            return Aktarma(neden=f"programda hafızamda karşılığı olmayan bir yapı var: `{h}`")
        fark, ornekler = _karsilastir(f, parametreler, govde, turler, birikim, tohum)
        if not fark:
            break
        ilk_fark = ilk_fark or fark
    tam_sayi = turler != o.turler
    if fark:
        return Aktarma(neden=f"hafızaya çevirince {ilk_fark} için aynı sonucu vermedi")
    if len(ornekler) < DENEME // 4:
        return Aktarma(neden="karşılaştıracak yeterli girdi bulamadım")
    # sonucun türü tam sayılı girdilerden okunur: ondalıklı girdi "sayı" veren programı karışık gösterir
    tamlar = [y for x, y in ornekler if not any(isinstance(v, float) for a in x for v in (a if isinstance(a, list) else [a]))]
    p = Parca("kod", ad_kimligi(ad), parametreler, govde, tuple(_TUR[t] for t in o.turler), ortak_tur(tamlar), ad, KAYNAK,
              ornekler=_ornek_sec(ornekler), tarih=time.time())
    yazilan = birikim.ekle(p)
    if yazilan is not p:
        return Aktarma(neden=f"aynı programı “{yazilan.aciklama or yazilan.ad}” adıyla zaten biliyorum")
    return Aktarma(p, tam_sayi=tam_sayi)


def _ornek_sec(ornekler: list[tuple[list[Any], Any]], adet: int = 6) -> list[list[Any]]:
    """Kullanıcıya gösterilecek örnekler: sonucu birbirinden farklı olanlar önce, onların içinde kısalar."""
    sirali = sorted(ornekler, key=lambda x: ("." in repr(x[0]), len(repr(x[0]))))
    secilen: list[list[Any]] = []
    for farkli in (True, False):
        for x, y in sirali:
            if len(secilen) < adet and [x, y] not in secilen and not (farkli and any(repr(y) == repr(s) for _, s in secilen)):
                secilen.append([x, y])
    return secilen


def _karsilastir(f: Callable[..., Any], parametreler: tuple[str, ...], govde: list[Any], turler: tuple[str, ...],
                 birikim: Birikim, tohum: int) -> tuple[str, list[tuple[list[Any], Any]]]:
    """(uymayan ilk girdi ya da boş, uyan örnekler). Biri hata verirken öbürü sonuç veriyorsa da uymuyordur."""
    from dal.kod.istek import _python
    from dal.kod.kesif import yorumla

    anlam, parcalar = _python()[1], birikim.alan_parcalari("kod")
    ornekler: list[tuple[list[Any], Any]] = []
    for g in _girdiler(turler, random.Random(tohum), DENEME):
        oldu, beklenen = dene(f, g)
        _, yazi, hata = yorumla(govde, anlam, dict(zip(parametreler, g, strict=True)), parcalar, turuyle=True)
        if oldu == (hata or yazi is None) or (oldu and not ayni(oku(yazi or "null"), beklenen)):
            return ", ".join(map(repr, g)), []
        if oldu:
            ornekler.append((list(g), beklenen))
    return "", ornekler
