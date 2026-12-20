"""Genel arama: küçük ifadelerden büyüklerini kurar, aynı işi görenlerden yalnızca en kısasını tutar.

``dal.kod.cozucu`` önce bilinen program biçimlerini dener (tek satır, koşul, döngü). Onlar yetmezse burası
çalışır. Biçim listesi yoktur; tek fikir şudur:

1. **Kur ve ele.** Girdiler ve birkaç sabitle başlar, işlemlerle birleştirip boy boy büyütür. İki ifade bütün
   örneklerde aynı sonucu veriyorsa kısası tutulur: arama, yazılış sayısıyla değil **farklı davranış** sayısıyla
   büyür.
2. **Elemanlara in.** Eldeki her liste için aynı arama bir kez de "listenin bir elemanı v olsa" diye yapılır.
   Bulunan her ifade bir dönüştürme (``[v * 2 for v in x]``), her koşul bir süzme (``[v for v in x if v > 5]``)
   olur ve bunlar yeniden birleştirilir (süz, sonra say).
3. **Durumlara ayır.** Tek ifade yetmiyorsa örnekleri bir koşulla ikiye böler ve her yanı ayrı çözer ("b sıfırsa
   hata, değilse a / b"). Bir yanda tek örnek kalıyorsa o yol kapalıdır: tek örnekten kural çıkmaz.

Uydurmaya karşı: programın boyu örnek sayısıyla sınırlıdır (az örneğe uzun program uydurulabilir), ve örneklere
uyan **başka** kısa programlar da toplanır; yeni girdilerde farklı davranıyorlarsa çözücü bunu söyler.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.birikim, kod.cekirdek, kod.gorev, kod.taslar, kod.yapilar
    Kullananlar: kod.adim, kod.cozucu
"""

from __future__ import annotations

import operator
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from itertools import product
from math import log2
from typing import Any

from dal.core.birikim import Parca
from dal.kod.cekirdek import KAVRAMLAR
from dal.kod.gorev import Gorev
from dal.kod.taslar import _cagrilabilir
from dal.kod.yapilar import YAPILAR, yapi_adi, yapi_mi

DIS_BUTCE = 80_000  # dışarıda denenen birleşim
BITIRME_BUTCESI = 60_000  # elemanlardan gelen listeleri sonuca bağlamak için denenen birleşim
RAKIP_BUTCE = 20_000  # çözüm bulunduktan sonra, örneklere uyan başka program aramak için
IC_BUTCE = 5_000  # bir listenin elemanları için denenen birleşim
EN_COK_LISTE = 24  # elemanlarına inilen liste sayısı
EN_COK_ELEMAN = 120
EN_AZ_ORNEK = 3  # iki örneğe uyan program çok fazladır: genel arama onlardan birini seçmeye kalkışmaz
EN_BUYUK = 9  # en büyük ifade (düğüm; az kullanılan yapılar ve büyük sabitler iki sayılır)
IC_EN_BUYUK = 6
_SAYI_SINIRI = 10**12
_UZUNLUK_SINIRI = 400


class _Hata:
    def __repr__(self) -> str:
        return "hata"


HATA = _Hata()


def anahtar(v: Any) -> Any:
    """Değerin, türünü de ayırt eden karşılaştırma anahtarı (True ≠ 1, 1 ≠ 1.0)."""
    if v is HATA:
        return "!"
    if isinstance(v, bool):
        return ("b", v)
    if isinstance(v, float):
        return ("f", v)
    if isinstance(v, (list, tuple)):
        return ("l", tuple(anahtar(x) for x in v))
    return v


def _tip(v: Any) -> str:
    if isinstance(v, bool):
        return "mantik"
    if isinstance(v, int):
        return "sayi"
    if isinstance(v, float):
        return "ondalik"
    if isinstance(v, str):
        return "metin"
    if isinstance(v, (list, tuple)):
        return "liste"
    return "yok"


_TIP = {bool: "mantik", int: "sayi", float: "ondalik", str: "metin", list: "liste", tuple: "liste", type(None): "yok"}


def _tipler(vals: tuple[Any, ...]) -> str:
    """Değerlerin ortak türü; karışıksa "?" (hatalar sayılmaz)."""
    turler = set(map(type, vals))
    if len(turler) == 1:
        return _TIP.get(turler.pop(), "?")
    t = {_tip(v) for v in vals if v is not HATA}
    if len(t) == 1:
        return t.pop()
    return "ondalik" if t == {"sayi", "ondalik"} else "?"


def _buyuk_mu(v: Any) -> bool:
    if isinstance(v, (int, float)):
        return abs(v) > _SAYI_SINIRI
    return isinstance(v, (str, list)) and len(v) > _UZUNLUK_SINIRI


@dataclass(slots=True)
class Ifade:
    agac: Any
    boy: int
    tip: str
    vals: tuple[Any, ...]
    temiz: bool = True  # hiçbir girdide hata vermiyor


@dataclass(frozen=True, slots=True)
class _Islem:
    kur: Callable[..., Any]
    hesap: Callable[..., Any]
    turler: tuple[str, ...]
    degismeli: bool = False
    bedel: int = 1
    donus: str = ""  # sonucun türü


@dataclass
class Bulgu:
    govde: list[Any]
    boy: int


@dataclass
class DerinSonuc:
    bulunan: list[Bulgu] = field(default_factory=list)  # en kısası başta; ötekiler aynı örneklere uyan rakipler
    deneme: int = 0
    #: kanıt zayıf mı: örneklerin çoğu için, o örnek olmasa aynı boyda ya da daha kısa başka bir program yeterdi.
    #: O zaman hepsine uyan bir programın bulunması şans eseri olabilir.
    zayif: bool = False
    yakinlar: list[list[Any]] = field(default_factory=list)  # tek örnekte yanılan programlar (ayırt edici soru için)


#: türleri bankada zaten ayrılmış değerler için çekirdeğin sayı işlemleri (tür denetimi gerekmez, hızlıdır)
_HIZLI: dict[str, Callable[..., Any]] = {
    "topla": operator.add, "cikar": operator.sub, "carp": operator.mul, "bol_tam": operator.floordiv,
    "kalan": operator.mod, "bol": operator.truediv, "kucuk": operator.lt, "esit": operator.eq}
#: çekirdek işlemler ve aldıkları türler
_CEKIRDEK: tuple[tuple[str, tuple[tuple[str, str], ...], bool], ...] = (
    ("topla", (("sayi", "sayi"), ("ondalik", "sayi"), ("ondalik", "ondalik")), True),
    ("topla", (("metin", "metin"), ("liste", "liste")), False),
    ("cikar", (("sayi", "sayi"), ("ondalik", "sayi"), ("sayi", "ondalik"), ("ondalik", "ondalik")), False),
    ("carp", (("sayi", "sayi"), ("ondalik", "sayi"), ("ondalik", "ondalik")), True),
    ("bol_tam", (("sayi", "sayi"),), False),
    ("kalan", (("sayi", "sayi"),), False),
    ("bol", (("sayi", "sayi"), ("ondalik", "sayi"), ("sayi", "ondalik"), ("ondalik", "ondalik")), False),
    ("esit", (("sayi", "sayi"), ("metin", "metin"), ("liste", "liste")), True),
    ("kucuk", (("sayi", "sayi"), ("ondalik", "sayi"), ("sayi", "ondalik"), ("ondalik", "ondalik")), False),
    ("indeks", (("liste", "sayi"), ("metin", "sayi")), False),
)
_YAPI_TURLERI: dict[str, tuple[tuple[str, ...], ...]] = {
    "aralik": (("sayi",),), "birden": (("sayi",),), "ilk": (("liste", "sayi"), ("metin", "sayi")),
    "sonrasi": (("liste", "sayi"), ("metin", "sayi")), "son": (("liste",), ("metin",)),
    "ters": (("liste",), ("metin",)),
    "icinde": (("sayi", "liste"), ("metin", "liste"), ("metin", "metin")),
    "degil": (("mantik",),), "ve": (("mantik", "mantik"),), "veya": (("mantik", "mantik"),),
    "bitistir": (("metin", "liste"),), "sayiya": (("metin",),),
}
#: aynı işi gören ya da sırası belirsiz taşlar aramaya girmez (``set`` sırası her çalıştırmada değişebilir)
_GEREKSIZ_TAS = {"set", "tuple", "list", "list.copy", "str.casefold", "reversed", "bool", "enumerate", "zip", "divmod",
                 "str.index", "str.rindex", "str.rsplit", "str.isascii", "str.isprintable", "str.isidentifier",
                 "str.isdecimal", "str.isnumeric", "str.partition", "str.rpartition", "str.istitle", "str.rfind",
                 "str.splitlines", "str.join", "round", "any", "all"}


_YAPI_DONUSU = {"aralik": "liste", "birden": "liste", "icinde": "mantik", "degil": "mantik", "ve": "mantik",
                "veya": "mantik", "bitistir": "metin", "sayiya": "sayi"}  # ötekiler girdisinin türünü verir
#: programlarda en sık kullanılan hazır yapılar; ötekiler aramada iki düğüm sayılır (önce sık kullanılan denenir)
_SIK_TAS = {"len", "sum", "max", "min", "sorted", "abs", "str", "str.split", "str.upper", "str.lower", "str.count"}
#: aramada iki düğüm sayılan küçük sayılar (0, 1, 2 tek düğümdür)
_ORTA_SABITLER = (3, 4, 5, 6, 7, 8, 9, 10, 12, 24, 60, 100)


def _yapi_kur(ad: str) -> Callable[..., Any]:
    tam_ad = yapi_adi(ad)
    return lambda *a: ("parca", tam_ad, *a)


def _islemler(ters: dict[str, str], taslar: list[Parca], calistir: Callable[[Parca, list[Any]], Any]) -> list[_Islem]:
    out: list[_Islem] = []
    for ad, imzalar, degismeli in _CEKIRDEK:
        if ad not in ters:
            continue
        hesap = _HIZLI.get(ad) or KAVRAMLAR[ad].hesap
        assert hesap is not None
        for t in imzalar:
            donus = "mantik" if ad in ("esit", "kucuk") else "ondalik" if ad == "bol" or "ondalik" in t else t[0]
            out.append(_Islem(lambda a, b, e=ters[ad]: (e, a, b), hesap, t, degismeli and t[0] == t[1],
                              donus="?" if ad == "indeks" and t[0] == "liste" else donus))
    for ad, yapi_imzalari in _YAPI_TURLERI.items():
        for ti in yapi_imzalari:
            out.append(_Islem(_yapi_kur(ad), YAPILAR[ad][1], ti, ad in ("ve", "veya"),
                              donus="?" if ad == "son" and ti[0] == "liste" else _YAPI_DONUSU.get(ad, ti[0])))
    for p in taslar:
        if not 1 <= len(p.girdi_turleri) <= 2 or "?" in p.girdi_turleri or yapi_mi(p.ad):
            continue
        if p.ad.startswith("py|"):
            yapi = p.ad.split("|")[2]
            if yapi in _GEREKSIZ_TAS or (yapi == "int" and p.girdi_turleri != ("metin",)):
                continue
            bedel = 1 if yapi in _SIK_TAS else 2
            if not p.ad.startswith("py|L|"):  # yineleyici dönmeyen yapı doğrudan çağrılır
                out.append(_Islem(lambda *a, n=p.ad: ("parca", n, *a), _cagrilabilir(yapi), p.girdi_turleri,
                                  bedel=bedel, donus=p.donus))
                continue
        else:
            bedel = 1  # öğrenilmiş kavram
        out.append(_Islem(lambda *a, n=p.ad: ("parca", n, *a), lambda *a, q=p: calistir(q, list(a)), p.girdi_turleri,
                          bedel=bedel, donus=p.donus))
    return out


class _Banka:
    """Bir bağlamda (görevin örnekleri ya da bir listenin elemanları) kurulan, davranışı birbirinden farklı ifadeler."""

    def __init__(self, islemler: list[_Islem], butce: int) -> None:
        self.islemler = islemler
        self.butce = butce
        self.deneme = 0
        self.gorulen: dict[Any, Ifade] = {}
        self.boylar: dict[int, dict[str, list[Ifade]]] = {}

    def ekle(self, e: Ifade) -> bool:
        if e.tip == "?" or not any(v is not HATA for v in e.vals):
            return False
        k = (e.tip, repr(e.vals) if e.tip in ("liste", "ondalik") else e.vals)
        if k in self.gorulen:
            return False
        self.gorulen[k] = e
        self.boylar.setdefault(e.boy, {}).setdefault(e.tip, []).append(e)
        return True

    def kur(self, boy: int) -> Iterator[Ifade]:
        """``boy`` düğümlü yeni ifadeler; bankaya eklenmeden önce de verilir (eşdeğerleri de rakip olabilir)."""
        for op in self.islemler:
            if len(op.turler) == 1:
                for a in list(self.boylar.get(boy - op.bedel, {}).get(op.turler[0], ())):
                    if self.deneme >= self.butce:
                        return
                    if a.agac[0] in ("sayi", "metin"):
                        continue
                    yield self._uygula(op, (a,), boy)
                continue
            kalan = boy - op.bedel
            for ba in range(1, kalan):
                sol = self.boylar.get(ba, {}).get(op.turler[0], ())
                sag = self.boylar.get(kalan - ba, {}).get(op.turler[1], ())
                if op.degismeli and ba > kalan - ba:
                    continue
                for a, b in product(list(sol), list(sag)):
                    if self.deneme >= self.butce:
                        return
                    if a.agac[0] in ("sayi", "metin") and b.agac[0] in ("sayi", "metin"):
                        continue  # iki sabitin birleşimi yeni bir şey söylemez
                    yield self._uygula(op, (a, b), boy)

    def _uygula(self, op: _Islem, args: tuple[Ifade, ...], boy: int) -> Ifade:
        self.deneme += 1
        if all(a.temiz for a in args):  # hızlı yol: hiçbir girdide hata yok
            try:
                t = tuple(map(op.hesap, *(a.vals for a in args)))
                tip = _tipler(t)
                buyuk = (max(t) > _SAYI_SINIRI or min(t) < -_SAYI_SINIRI) if tip == "sayi" else \
                    tip != "mantik" and any(map(_buyuk_mu, t))
                if not buyuk:
                    return Ifade(op.kur(*(a.agac for a in args)), boy, tip, t)
            except Exception:  # bir girdide tanımsız: aşağıda girdi girdi bakılır
                pass
        vals = []
        for xs in zip(*(a.vals for a in args), strict=True):
            if HATA in xs:
                vals.append(HATA)
                continue
            try:
                v = op.hesap(*xs)
                vals.append(HATA if _buyuk_mu(v) else v)
            except Exception:
                vals.append(HATA)
        t = tuple(vals)
        return Ifade(op.kur(*(a.agac for a in args)), boy, _tipler(t), t, HATA not in t)


def _icerir(agac: Any, ad: str) -> bool:
    if isinstance(agac, (tuple, list)):
        return (len(agac) == 2 and agac[0] == "ad" and agac[1] == ad) or any(_icerir(a, ad) for a in agac)
    return False


def _sabitler(g: Gorev) -> list[Any]:
    """0, 1, 2; görevin söylediği sabitler; sonuçlarda en az iki kez geçen değerler ("hata", -1, boş)."""
    out: list[Any] = [0, 1, 2, *getattr(g, "sabitler", ())]
    sonuclar = [y for _, y in g.ornekler if not isinstance(y, (list, float))]
    sayim: dict[Any, int] = {}
    for y in sonuclar:
        sayim[anahtar(y)] = sayim.get(anahtar(y), 0) + 1
    for y in sonuclar:
        if sayim[anahtar(y)] >= 2:
            out.append(y)
    if any(isinstance(v, str) for x, _ in g.ornekler for v in x) or any(isinstance(y, str) for _, y in g.ornekler):
        out += ["", " "]
    tek: list[Any] = []
    for v in out:
        if all(anahtar(v) != anahtar(t) for t in tek):
            tek.append(v)
    return tek[:12]


def _yaprak(v: Any, n: int, boy: int = 1) -> Ifade:
    return Ifade(("metin" if isinstance(v, str) else "sayi", v), boy, _tip(v), (v,) * n)


def en_uzun_program(g: Gorev) -> int:
    """Örneklerin taşıdığı bilgiye göre izin verilen program boyu. Dört tane doğru/yanlış, uzun bir programı
    seçmeye yetmez (binlercesi uyar); dört liste yeter."""
    sonuclar = [y for _, y in g.ornekler]
    farkli = len({repr(y) for y in sonuclar})

    def bilgi(v: Any) -> float:
        if isinstance(v, bool) or v is None:
            return 1.0
        if isinstance(v, (list, tuple)):
            return 1.0 + sum(bilgi(x) for x in v)
        if isinstance(v, str):
            return 1.0 + min(len(v), 12)
        return 4.0

    toplam = sum(bilgi(y) for y in sonuclar)
    if farkli <= 3 and farkli < len(sonuclar):  # birkaç değerden birini seçmek az bilgidir
        toplam = min(toplam, (1.0 + log2(farkli)) * len(sonuclar))
    return min(EN_BUYUK + 4, 3 + int(toplam / 2))


class _Arama:
    def __init__(self, g: Gorev, ters: dict[str, str], taslar: list[Parca],
                 calistir: Callable[[Parca, list[Any]], Any]) -> None:
        self.g, self.ters = g, ters
        self.n = len(g.ornekler)
        self.islemler = _islemler(ters, taslar, calistir)
        self.sabitler = _sabitler(g)
        sonuclar = [y for _, y in g.ornekler]
        self.hedef_tipleri = {_tip(y) for y in sonuclar}
        self.karisik = {_tip(y) for y in sonuclar} >= {"sayi", "ondalik"}
        self.hedef = tuple(self._es(y) for y in sonuclar)
        self.banka = _Banka(self.islemler, DIS_BUTCE)
        self.ic_deneme = 0
        self.bitirme = 0
        self.yapraklar: dict[str, list[Ifade]] = {}
        self.bekleyen: dict[int, list[Ifade]] = {}  # elemanlardan gelen ifadeler, girecekleri boyda
        self.inilen: set[Any] = set()

    def _es(self, v: Any) -> Any:
        """Sonuçlar karışıksa (3 ve 2.5) sayılar değerine göre karşılaştırılır: 3 ile 3.0 aynıdır."""
        if self.karisik and isinstance(v, (int, float)) and not isinstance(v, bool):
            return ("f", float(v))
        return anahtar(v)

    def tutan(self, e: Ifade) -> int:
        """Doğru bildiği örnekler (bit maskesi)."""
        if e.tip not in self.hedef_tipleri and not (self.karisik and e.tip in ("sayi", "ondalik")):
            return 0
        m = 0
        for i, v in enumerate(e.vals):
            if v is not HATA and self._es(v) == self.hedef[i]:
                m |= 1 << i
        return m

    # ---- elemanlara inmek
    def _elemanlara_in(self, liste: Ifade) -> None:
        if not liste.temiz or len(self.inilen) >= EN_COK_LISTE:
            return
        k = anahtar(liste.vals)
        if k in self.inilen:
            return
        yerler = [(i, v) for i, x in enumerate(liste.vals) for v in x]
        if not 2 <= len(yerler) <= EN_COK_ELEMAN or _tipler(tuple(v for _, v in yerler)) == "?":
            return
        self.inilen.add(k)
        b = _Banka(self.islemler, IC_BUTCE)
        v_vals = tuple(v for _, v in yerler)
        deg = ("ad", "v")
        b.ekle(Ifade(deg, 1, _tipler(v_vals), v_vals))
        for j, p in enumerate(self.g.parametreler):
            vals = tuple(self.g.ornekler[i][0][j] for i, _ in yerler)
            b.ekle(Ifade(("ad", p), 1, _tipler(vals), vals))
        for s in self.sabitler:
            b.ekle(_yaprak(s, len(yerler)))
        for s in _ORTA_SABITLER:
            b.ekle(_yaprak(s, len(yerler), 2))
        for boy in range(2, IC_EN_BUYUK + 1):
            for e in b.kur(boy):
                if b.ekle(e) and e.temiz and _icerir(e.agac, "v"):
                    self._listeye_cevir(liste, e, yerler)
        self.ic_deneme += b.deneme

    def _listeye_cevir(self, liste: Ifade, e: Ifade, yerler: list[tuple[int, Any]]) -> None:
        out: list[list[Any]] = [[] for _ in range(self.n)]
        boy = liste.boy + e.boy + 1
        don = Ifade(("parca", yapi_adi("don"), ("ad", "v"), e.agac, liste.agac), boy, "liste", ())
        for (i, _), s in zip(yerler, e.vals, strict=True):
            out[i].append(s)
        don.vals = tuple(out)
        self.bekleyen.setdefault(boy, []).append(don)
        if e.tip == "mantik":
            suz: list[list[Any]] = [[] for _ in range(self.n)]
            for (i, v), s in zip(yerler, e.vals, strict=True):
                if s:
                    suz[i].append(v)
            self.bekleyen.setdefault(boy, []).append(
                Ifade(("parca", yapi_adi("suz"), ("ad", "v"), e.agac, liste.agac), boy, "liste", tuple(suz)))

    # ---- durumlara ayırmak
    def _bol(self, maske: int, derinlik: int, en_az: int, degerler: list[tuple[int, Ifade]],
             kosullar: list[tuple[int, int, Ifade]], bellek: dict[tuple[int, int], Any]) -> tuple[int, Any] | None:
        """``maske``deki örnekleri çözen en kısa (boy, ağaç): bir ifade ya da ("eger", koşul, doğruysa, değilse)."""
        a = (maske, derinlik)
        if a in bellek:
            sakli: tuple[int, Any] | None = bellek[a]
            return sakli
        en: tuple[int, Any] | None = next(((e.boy, e.agac) for m, e in degerler if m & maske == maske), None)
        if en is None and derinlik > 0:
            for dogru, gecerli, k in kosullar:
                t = dogru & maske
                y = maske & ~t
                if gecerli & maske != maske or t.bit_count() < en_az or y.bit_count() < en_az:
                    continue
                if en is not None and k.boy + 3 >= en[0]:
                    break  # koşullar kısadan uzuna sıralı: daha iyisi gelmez
                bt = self._bol(t, derinlik - 1, en_az, degerler, kosullar, bellek)
                if bt is None:
                    continue
                by = self._bol(y, derinlik - 1, en_az, degerler, kosullar, bellek)
                if by is not None and (en is None or k.boy + bt[0] + by[0] + 1 < en[0]):
                    en = (k.boy + bt[0] + by[0] + 1, ("eger", k.agac, bt[1], by[1]))
        bellek[a] = en
        return en

    def _deyimler(self, a: Any) -> list[Any]:
        if a[0] != "eger":
            return [[self.ters["dondur"], a]]
        return [[self.ters["eger"], a[1], self._deyimler(a[2])], *self._deyimler(a[3])]

    def _kosullu(self, sinir: int, s: DerinSonuc) -> list[Bulgu]:
        if "eger" not in self.ters or self.n < 4:
            return []
        en_kisa: dict[int, Ifade] = {}
        kosul: dict[tuple[int, int], Ifade] = {}
        for e in sorted(self.banka.gorulen.values(), key=lambda e: e.boy):
            m = self.tutan(e)
            if m.bit_count() >= 2:
                en_kisa.setdefault(m, e)
            if e.tip == "mantik" and e.boy <= 5:
                d = sum(1 << i for i, v in enumerate(e.vals) if v is True)
                gecerli = sum(1 << i for i, v in enumerate(e.vals) if v is not HATA)
                kosul.setdefault((d, gecerli), e)
        tam = (1 << self.n) - 1
        hepsi = 0
        for m in en_kisa:
            hepsi |= m
        if hepsi != tam:
            return []
        degerler = sorted(en_kisa.items(), key=lambda x: x[1].boy)
        kosullar = [(d, gec, e) for (d, gec), e in kosul.items()][:1500]
        for derinlik in (1, 2, 3):
            en = self._bol(tam, derinlik, 2, degerler, kosullar, {})
            if en is None:
                continue
            if en[0] > sinir:
                return []
            # bir örnek çıkınca daha kısa bir program yetiyor mu? Yetiyorsa programın bir parçası yalnız ona dayanıyor
            bellek: dict[tuple[int, int], Any] = {}
            yuk = 0
            for i in range(self.n):
                b = self._bol(tam & ~(1 << i), derinlik, 1, degerler, kosullar, bellek)
                yuk += b is not None and b[0] < en[0]
            s.zayif = yuk * 5 >= self.n * 2
            return [Bulgu(self._deyimler(en[1]), en[0])]
        return []

    # ---- bütün arama
    def kos(self) -> DerinSonuc:
        s = DerinSonuc()
        tam = (1 << self.n) - 1
        sinir = en_uzun_program(self.g)
        for j, p in enumerate(self.g.parametreler):
            vals = tuple(x[j] for x, _ in self.g.ornekler)
            self._al(Ifade(("ad", p), 1, _tipler(vals), vals), s, tam)
        for v in self.sabitler:
            self._al(_yaprak(v, self.n), s, tam)
        for v in _ORTA_SABITLER:
            self._al(_yaprak(v, self.n, 2), s, tam)
        for boy in range(2, EN_BUYUK + 5):
            if (s.bulunan and boy > s.bulunan[0].boy + 1) or boy > sinir:
                break
            if not s.bulunan and boy in (6, 8):  # bu boya kadar sığan durumlara ayırma, daha uzun tek ifadeden önce gelir
                s.bulunan = self._kosullu(min(sinir, boy + 1), s)
                if s.bulunan:
                    break
            for e in self.bekleyen.pop(boy, []):
                if self._al(e, s, tam):
                    self._bitir(e)
            if boy <= EN_BUYUK:
                for e in self.banka.kur(boy):
                    self._al(e, s, tam)
        s.deneme = self.banka.deneme + self.ic_deneme + self.bitirme
        if not s.bulunan:
            s.bulunan = self._kosullu(sinir, s)
        if s.bulunan and len(s.bulunan[0].govde) == 1:
            self._kaniti_tart(s, tam)
        return s

    def _kaniti_tart(self, s: DerinSonuc, tam: int) -> None:
        kisa, hepsi = 0, 0  # hangi örnekler için "o olmasa başkası da olurdu"
        yakin: list[Ifade] = []
        for e in self.banka.gorulen.values():
            m = tam & ~self.tutan(e)
            if m and m & (m - 1) == 0:
                hepsi |= m
                kisa |= m if e.boy <= s.bulunan[0].boy else 0
                yakin.append(e)
        az_degerli = len({repr(y) for _, y in self.g.ornekler}) <= 2
        s.zayif = kisa.bit_count() * 5 >= self.n * 2 or hepsi.bit_count() * 4 >= self.n * (2 if az_degerli else 3)
        s.yakinlar = [[[self.ters["dondur"], e.agac]] for e in sorted(yakin, key=lambda e: e.boy)[:20]]

    def _al(self, e: Ifade, s: DerinSonuc, tam: int) -> bool:
        """İfade sonucu veriyorsa yazar, yeniyse bankaya alır (True)."""
        if e.tip != "?" and self.tutan(e) == tam and len(s.bulunan) < 60 \
                and any(_icerir(e.agac, p) for p in self.g.parametreler):
            if not s.bulunan:  # bundan sonrası yalnızca rakip aramaktır: kısa tutulur
                self.banka.butce = min(self.banka.butce, self.banka.deneme + RAKIP_BUTCE)
            s.bulunan.append(Bulgu([[self.ters["dondur"], e.agac]], e.boy))
            s.bulunan.sort(key=lambda b: b.boy)
        if not self.banka.ekle(e):
            return False
        if e.boy == 1:
            self.yapraklar.setdefault(e.tip, []).append(e)
        if not s.bulunan and (e.tip == "liste" or (e.tip == "metin" and e.boy <= 2 and e.agac[0] != "metin")):
            self._elemanlara_in(e)
        return True

    def _bitir(self, e: Ifade) -> None:
        """Elemanlardan gelen listeyi (süzülmüş, dönüştürülmüş) sonucun türüne götüren tek adımlar: say, topla,
        birleştir, sırala… Genel büyütmeyi beklemez; sonuçlar kendi boylarında sıraya girer."""
        for op in self.islemler:
            if op.donus != "?" and op.donus not in self.hedef_tipleri and not (self.karisik and op.donus == "sayi"):
                continue
            if op.turler == ("liste",):
                secenekler: list[tuple[Ifade, ...]] = [(e,)]
            elif len(op.turler) == 2 and op.turler[1] == "liste" and op.turler[0] != "liste":
                secenekler = [(y, e) for y in self.yapraklar.get(op.turler[0], ())]
            elif len(op.turler) == 2 and op.turler[0] == "liste" and op.turler[1] != "liste":
                secenekler = [(e, y) for y in self.yapraklar.get(op.turler[1], ())]
            else:
                continue
            for args in secenekler:
                if self.bitirme >= BITIRME_BUTCESI:
                    return
                self.bitirme += 1
                boy = sum(a.boy for a in args) + op.bedel
                yeni = self.banka._uygula(op, args, boy)
                self.banka.deneme -= 1
                self.bekleyen.setdefault(boy, []).append(yeni)


def derin_ara(g: Gorev, ters: dict[str, str], taslar: list[Parca],
              calistir: Callable[[Parca, list[Any]], Any]) -> DerinSonuc:
    """``ters``: kavram → eylem kimliği. ``taslar``: kullanılabilecek hazır yapılar ve öğrenilmiş parçalar."""
    if "dondur" not in ters or len(g.ornekler) < EN_AZ_ORNEK:
        return DerinSonuc()
    return _Arama(g, ters, taslar, calistir).kos()
