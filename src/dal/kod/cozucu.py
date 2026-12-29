"""Görev çözücü: Dal programı örneklerden kurar, gerçek dilde doğrular ve ne yaptığını ayrıntılı açıklar.

Üç adım:

1. **Kafasında arar.** Anlamını keşifte bulduğu eylemlerle aday programlar kurar; önce en basit
   biçimler (tek satır), sonra koşul, sonra döngü. Her adayı kendi bilgisiyle (``yorumla``)
   örneklerde çalıştırır. Bu hızlıdır ve kum havuzu gerektirmez.
2. **Gerçekte dener.** Bulduğu programı gerçek dilde yazar ve kum havuzunda bütün örneklerle
   çalıştırır. Ayrıca görevin hiç söylemediği uç durumları (boş liste, sıfır, eksi sayı) dener ve
   programın orada ne yaptığını gözler. Uç durumların doğru olup olmadığını bilemez (görev
   söylemiyor); yalnızca davranışı bildirir.
3. **Açıklar.** Açıklama süslü bir metin değil, yapılanların kaydıdır: program, satır satır ne
   yaptığı, kullandığı yapı taşlarının anlamı (keşifte kendisinin bulduğu), neden daha basit bir
   çözümün yetmediği (yanılan adaylar ve hangi örnekte yanıldıkları), nasıl doğrulandığı, uç
   durumlardaki davranışı ve **denemediği** şeyler.

Bulamazsa da açıklar: kaç aday denediğini, en yakın adayın nerede yanıldığını ve yapılabilecek
sonraki adımı ("yapamam" son cevap değildir).

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.birikim, kod.acikla, kod.adim, kod.cekirdek, kod.derin, kod.diller,
        kod.gorev, kod.ilgi, kod.kesif, kod.kum_havuzu, kod.rastlanti, kod.taslar, kod.yapilar
    Kullananlar: dil.sohbet, kod.__main__, kod.cumle_cevap, kod.gozlem, kod.istek, kod.k0,
        kod.kollu, kod.ogretim, kod.olcum
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import lru_cache
from itertools import chain, islice
from typing import Any

from dal.core.birikim import CAGRI, Birikim, Islem, Parca, ortak_tur
from dal.core.birikim import cagrilan_parcalar as kullanilan_parcalar
from dal.kod import rastlanti
from dal.kod.cekirdek import ANLAMLAR
from dal.kod.diller import Dil
from dal.kod.gorev import Gorev, yeni_girdiler
from dal.kod.ilgi import acik_dallar, ogrenilmis
from dal.kod.kesif import yorumla
from dal.kod.kum_havuzu import calistir_toplu
from dal.kod.yapilar import yapi_anlat, yapi_mi

EN_COK_ADAY = 400_000
#: Çözüm bulunduktan sonra örneklere uyan başka programlar için bakılan aday sayısı (belirsizlik denetimi)
BELIRSIZLIK_BUTCESI = 40_000
#: genel aramada öğrenilmiş bir kavramın bir çağrıda yapabileceği en çok döngü adımı
KAVRAM_ADIMI = 200


@dataclass
class YakinAday:
    kod: str
    girdi: tuple[Any, ...]
    beklenen: Any
    bulunan: Any  # None: hata verdi
    tutan: int
    toplam: int
    imza: tuple[str, ...] = ()  # örneklerdeki sonuçları: aynı davranan yakın adaylar bir kez anlatılır


@dataclass
class Cozum:
    gorev: Gorev
    bulundu: bool
    govde: list[Any] | None = None
    kod: str = ""
    aile: str = ""
    deneme: int = 0  # kafada denenen aday sayısı
    saniye: float = 0.0
    yakinlar: list[YakinAday] = field(default_factory=list)
    dogrulandi: bool = False
    uc_durumlar: list[tuple[tuple[Any, ...], str]] = field(default_factory=list)  # (girdi, gözlem)
    tutarsiz: list[str] = field(default_factory=list)  # kafadaki beklenti ile gerçek dilin ayrıldığı yerler
    #: örneklere uyan ama başka girdilerde farklı davranan programlar: (kod, girdi, bizimkinin sonucu, onun sonucu)
    belirsiz: list[tuple[str, tuple[Any, ...], str, str]] = field(default_factory=list)
    #: kanıt zayıfsa (örnekler programı seçmeye yetmiyor) sorulacak girdi ve bu programın ona verdiği sonuç
    zayif: tuple[tuple[Any, ...], str] | None = None
    #: örneklere rastlantıyla uyması beklenen program sayısı (``kod.rastlanti``; yalnız kısa aramada ölçülür)
    rastlanti: float = 0.0
    aciklama: str = ""
    #: aramada kullanılabilen kütüphane parçaları (ad → Parca) ve çözümde gerçekten kullanılanlar
    parcalar: dict[str, Parca] = field(default_factory=dict)
    kullanilan_parcalar: list[str] = field(default_factory=list)
    aile_ilk: dict[str, int] = field(default_factory=dict)  # her aile kaçıncı adayda başladı
    tukendi: bool = False  # (dilimli aramada) bu kaynakta denenecek aday kalmadı
    #: seçerek çözüldüyse: hangi girdiye göre seçildi ve her değer için bulunan alt çözüm
    secici: str = ""
    dallar: list[tuple[Any, Cozum]] = field(default_factory=list)
    eksik_dallar: list[tuple[Any, str]] = field(default_factory=list)  # (değer, neden) çözülemeyen ya da az örnekli


    @property
    def saglam(self) -> bool:
        """Bulundu, gerçek dilde doğrulandı ve örnekler bu programı seçmeye yetiyor: öğrenilebilir."""
        return self.bulundu and self.dogrulandi and self.zayif is None


def _tur(degerler: list[Any]) -> str:
    if all(isinstance(v, list) for v in degerler):
        return "liste"
    if all(isinstance(v, bool) for v in degerler):
        return "mantik"
    if all(isinstance(v, int) and not isinstance(v, bool) for v in degerler):
        return "sayi"
    if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in degerler):
        return "ondalik"
    if all(isinstance(v, str) for v in degerler):
        return "metin"
    return "diger"


class _Kurucu:
    """Bilinen eylemlerle çekirdek ağaçları kurar (kavram adından eylem kimliğine)."""

    def __init__(self, anlam: dict[str, str]) -> None:
        self.ters = {k: e for e, k in anlam.items()}

    def var(self, *kavramlar: str) -> bool:
        return all(k in self.ters for k in kavramlar)

    def i(self, kavram: str, *args: Any) -> tuple[Any, ...]:
        return (self.ters[kavram], *args)

    def d(self, kavram: str, *args: Any) -> list[Any]:
        return [self.ters[kavram], *args]


#: kod alanının iki ifadeyi birleştiren işlemleri, türleriyle (birikim çekirdeği türe göre kurar)
_ISLEMLER = (Islem("topla", ("sayi", "sayi"), "sayi", True), Islem("carp", ("sayi", "sayi"), "sayi", True),
             Islem("cikar", ("sayi", "sayi"), "sayi"), Islem("bol_tam", ("sayi", "sayi"), "sayi"),
             Islem("kalan", ("sayi", "sayi"), "sayi"), Islem("esit", ("sayi", "sayi"), "mantik", True),
             Islem("kucuk", ("sayi", "sayi"), "mantik"), Islem("bol", ("sayi", "sayi"), "ondalik"))


def _imza(g: Gorev) -> tuple[tuple[str, ...], str]:
    girdi = tuple(ortak_tur([o[0][j] for o in g.ornekler]) for j in range(len(g.parametreler)))
    return girdi, ortak_tur([o[1] for o in g.ornekler])


def _imza_yazisi(g: Gorev) -> str:
    girdi, donus = _imza(g)
    return f"{','.join(girdi)}->{donus}"


def _parca_adaylari(g: Gorev, k: _Kurucu, parcalar: list[Parca], turler: dict[str, str],
                    zorunlu: set[str] | None = None) -> Iterator[tuple[str, list[Any]]]:
    """Önce önceki görevlerden çıkan parçalarla kurulan adaylar (birikim çekirdeği kurar, en basitten)."""
    sabitler: list[Any] = [("sayi", 1), ("sayi", 2)]
    yapraklar: dict[str, list[Any]] = {"_sabit": sabitler}
    for p, tur in turler.items():
        yapraklar.setdefault(tur, []).append(("ad", p))
    yapraklar.setdefault("sayi", []).extend(sabitler)
    _, hedef = _imza(g)
    islemler = [op for op in _ISLEMLER if k.var(op.ad)]
    hazirlar = [p for p in parcalar if not ogrenilmis(p)]
    gorulen: set[str] = set()
    # ikinci tur yalnız dilin hazır yapılarıyla: hafızadan açılan dallar bütçeyi doldurup onları dışarıda bırakmasın
    for secilen in (parcalar, hazirlar) if len(hazirlar) < len(parcalar) else (parcalar,):
        for e in Birikim.adaylar(secilen, yapraklar, islemler, hedef, zorunlu=zorunlu,
                                 cagri=lambda p, args: (CAGRI, p.ad, *args),
                                 birlestir=lambda op, a, b: k.i(op.ad, a, b)):
            if (yazi := repr(e)) not in gorulen:
                gorulen.add(yazi)
                yield "parçalarla", [k.d("dondur", e)]


def _adaylar(g: Gorev, k: _Kurucu, parcalar: list[Parca] | None = None,
             zorunlu: set[str] | None = None) -> Iterator[tuple[str, list[Any]]]:
    turler = {p: _tur([o[0][j] for o in g.ornekler]) for j, p in enumerate(g.parametreler)}
    listeler = [p for p, t in turler.items() if t == "liste"]
    sayilar = [p for p, t in turler.items() if t == "sayi"]
    # ondalıklı girdiler: tam sayı isteyen işlemlere (tam bölme, kalan, sıra, döngü sayısı) girmez
    sabitler = [("sayi", 0), ("sayi", 1), ("sayi", 2)]
    yapraklar: list[Any] = [("ad", p) for p in g.parametreler] + sabitler
    ikili = [x for x in ("topla", "cikar", "carp", "bol_tam", "kalan", "esit", "kucuk", "indeks", "bol") if k.var(x)]
    don = "dondur"
    if not k.var(don):
        return

    def sabit_mi(e: Any) -> bool:
        return bool(e[0] == "sayi")

    def bos(op: str, a: Any, b: Any) -> bool:
        """Anlamsız birleşimler: iki sabit, ya da aynı şeyle karşılaştırma/çıkarma/bölme (x == x, x - x).
        Bunlar yalnızca sabit üretir; sabiti doğrudan yazmak daha dürüsttür (Python'a özgü hileleri önler)."""
        return (sabit_mi(a) and sabit_mi(b)) or (a == b and op not in ("topla", "carp"))

    d1: list[Any] = []
    for op in ikili:
        for a in yapraklar:
            for b in yapraklar:
                if not bos(op, a, b):
                    d1.append(k.i(op, a, b))
    if k.var("uzunluk"):
        d1 += [k.i("uzunluk", ("ad", p)) for p in listeler]

    # A: tek satır — return <ifade>, en basitten
    for e in yapraklar + d1:
        yield "tek satır", [k.d(don, e)]
    # En basit tek satırlardan (x, a + b) hemen sonra parçalarla kurulanlar: parça ne kadar kullanışlı
    # olursa olsun, ona gerek olmayan daha basit bir program önce denenir (abs(a) + b değil, a + b)
    if parcalar:
        yield from _parca_adaylari(g, k, parcalar, turler, zorunlu)
    for op in ikili:
        for a in d1:
            for b in yapraklar:
                if a != b:
                    yield "tek satır", [k.d(don, k.i(op, a, b))]
                    yield "tek satır", [k.d(don, k.i(op, b, a))]
    if k.var("indeks"):  # listenin hesaplanmış sıradaki elemanı (ör. son eleman)
        for p in listeler:
            for op in ikili:
                for a in d1:
                    for b in yapraklar:
                        yield "tek satır", [k.d(don, k.i("indeks", ("ad", p), k.i(op, a, b)))]

    # B: koşul — if <karşılaştırma>: return X ; return Y
    if k.var("eger"):
        kosullar = [k.i(op, a, b) for op in ("kucuk", "esit") if k.var(op)
                    for a in yapraklar for b in yapraklar if a != b and not (sabit_mi(a) and sabit_mi(b))]
        degerler = yapraklar + d1
        for c in kosullar:
            for x in degerler:
                for y in yapraklar:
                    yield "koşul", [k.d("eger", c, [k.d(don, x)]), k.d(don, y)]
                    if x not in yapraklar:
                        yield "koşul", [k.d("eger", c, [k.d(don, y)]), k.d(don, x)]

    # C: biriktiren döngü — t = c0; for i in range(N): t = t OP X; return t
    if k.var("ata", "dongu"):
        t, i_ = ("ad", "t"), ("ad", "i")
        sayilar_n: list[Any] = [("ad", p) for p in sayilar]
        if k.var("topla"):
            sayilar_n += [k.i("topla", ("ad", p), ("sayi", 1)) for p in sayilar]
        if k.var("uzunluk"):
            sayilar_n += [k.i("uzunluk", ("ad", p)) for p in listeler]
        xler: list[Any] = [i_, ("sayi", 1), *(("ad", p) for p in sayilar)]  # t * a: üs alma
        if k.var("topla"):
            xler.append(k.i("topla", i_, ("sayi", 1)))
        if k.var("indeks"):
            xler += [k.i("indeks", ("ad", p), i_) for p in listeler]
        for c0 in (("sayi", 0), ("sayi", 1)):
            for n in sayilar_n:
                for op in ("topla", "carp", "cikar"):
                    if not k.var(op):
                        continue
                    for x in xler:
                        yield "döngü", [k.d("ata", t, c0), k.d("dongu", i_, n, [k.d("ata", t, k.i(op, t, x))]), k.d(don, t)]
        # sonuçlar ondalıklıysa: biriktir, sonra böl (ortalama: toplamı eleman sayısına böl)
        if k.var("bol") and _tur([o[1] for o in g.ornekler]) == "ondalik":
            for c0 in (("sayi", 0), ("sayi", 1)):
                for n in sayilar_n:
                    for op in ("topla", "carp"):
                        if not k.var(op):
                            continue
                        for x in xler:
                            dongu = k.d("dongu", i_, n, [k.d("ata", t, k.i(op, t, x))])
                            for bolen in sayilar_n:
                                yield "döngü", [k.d("ata", t, c0), dongu, k.d(don, k.i("bol", t, bolen))]

        # D: koşullu döngü — en büyük, sayma, süzme
        if k.var("eger", "indeks", "uzunluk"):
            for p in listeler:
                xi = k.i("indeks", ("ad", p), i_)
                kos = [k.i("kucuk", t, xi), k.i("kucuk", xi, t), k.i("kucuk", xi, ("sayi", 0)), k.i("kucuk", ("sayi", 0), xi)]
                if k.var("esit", "kalan"):
                    kos.append(k.i("esit", k.i("kalan", xi, ("sayi", 2)), ("sayi", 0)))
                vler: list[Any] = [xi]
                if k.var("topla"):
                    vler += [k.i("topla", t, ("sayi", 1)), k.i("topla", t, xi)]
                for t0 in (("sayi", 0), k.i("indeks", ("ad", p), ("sayi", 0))):
                    for c in kos:
                        for v in vler:
                            yield "koşullu döngü", [k.d("ata", t, t0),
                                                    k.d("dongu", i_, k.i("uzunluk", ("ad", p)), [k.d("eger", c, [k.d("ata", t, v)])]),
                                                    k.d(don, t)]


def _oku_json(s: str | None) -> Any:
    try:
        return json.loads(s) if s is not None else None
    except ValueError:
        return s


def ayni_json(a: str | None, b: str | None) -> bool:
    """İki JSON metni aynı değeri mi gösteriyor? Kum havuzu Türkçe harfleri kaçışlı yazar ("\\u00fc"),
    Arboris kaçışsız; metin olarak karşılaştırmak "ü" içeren her sonucu yanlış sayardı."""
    return a == b or (a is not None and b is not None and _es(_oku_json(a)) == _es(_oku_json(b)))


def _es(v: Any) -> Any:
    """Karşılaştırma biçimi: 3 ile 3.0 aynı sayıdır, doğru ile 1 aynı şey değildir."""
    if isinstance(v, bool):
        return ("mantik", v)
    return [_es(x) for x in v] if isinstance(v, list) else v


def _json(v: Any) -> str:
    return json.dumps(v, ensure_ascii=False)


def _uc_girdiler(g: Gorev) -> list[tuple[Any, ...]]:
    """Görevin söylemediği uç durumlar: her parametre için bir kez, ötekiler ilk örnekteki gibi."""
    temel = list(g.ornekler[0][0])
    gorulen = {tuple(json.dumps(x) for x in o[0]) for o in g.ornekler}
    out = []
    for j, p in enumerate(g.parametreler):
        t = _tur([o[0][j] for o in g.ornekler])
        uclar: list[Any] = ([[], [5], [-3, 7, 0], [7, -3, 0, 2], [2, 9, 4, 1, 8]] if t == "liste"
                            else [0, 1, -4, 100, 7] if t == "sayi" else ["?"] if t == "metin" else [])
        for u in uclar:
            x = list(temel)
            x[j] = u
            if tuple(json.dumps(v) for v in x) not in gorulen:
                out.append(tuple(x))
        del p
    return out


#: birikim çekirdeğinde bu alanın adı
ALAN = "kod"


def _secici_adaylari(g: Gorev, yalniz_metin: bool) -> list[int]:
    """Örnekleri gruplara ayırabilecek girdiler: metin (işlem işareti gibi) ya da az sayıda farklı değeri olan sayı."""
    out = []
    for j in range(len(g.parametreler)):
        degerler = [o[0][j] for o in g.ornekler]
        tur = _tur(degerler)
        farkli = list(dict.fromkeys(repr(v) for v in degerler))  # listeler sözlük anahtarı olamaz
        metin_secici = tur == "metin" and len(farkli) >= 2
        sayi_secici = not yalniz_metin and tur == "sayi" and 2 <= len(farkli) <= 6 and len(farkli) < len(degerler)
        if metin_secici or sayi_secici:
            out.append(j)
    # en az farklı değeri olan önce: işlem kodu gibi girdiler birkaç değer alır, işlenen sayılar çok değer
    return sorted(out, key=lambda j: len({repr(o[0][j]) for o in g.ornekler}))


def _sayi_turu(ornekler: list[tuple[tuple[Any, ...], Any]]) -> list[tuple[tuple[Any, ...], Any]]:
    """Bir dalın sonuçlarını tek sayı türüne getirir. Bölme dalında 6 / 2 = 3 ile 9 / 4 = 2.25 yan yana durur: 3 de
    3.0'dır. Toplama dalında ise, öteki dallar yüzünden 8.0 yazılmış olan sonuç yine 8'dir."""
    ys = [y for _, y in ornekler]
    if any(isinstance(y, float) for y in ys):
        tam = all(isinstance(v, int) for x, _ in ornekler for v in x) and all(
            not isinstance(y, float) or y.is_integer() for y in ys)
        return [(x, (int(y) if tam else float(y)) if isinstance(y, (int, float)) and not isinstance(y, bool) else y)
                for x, y in ornekler]
    return ornekler


@lru_cache(maxsize=1)
def _atlas_taslari() -> tuple[Parca, ...]:
    from dal.kod.acikla import hazir_atlas
    from dal.kod.taslar import taslar

    return tuple(taslar(hazir_atlas() or {}))


def _genel_ara(c: Cozum, dil: Dil, anlam: dict[str, str], birikim: Birikim | None) -> Cozum:
    """Bilinen program biçimleri yetmeyince genel arama (``dal.kod.derin``). Bulamazsa ``c`` olduğu gibi döner
    (yakın adayları açıklamada işe yarar). Rakip programlar yeni girdilerde karşılaştırılır; farklı
    davranıyorlarsa örnekler yetmiyor demektir ve bu söylenir."""
    from dal.kod.adim import adim_ara
    from dal.kod.derin import derin_ara

    g = c.gorev
    t0 = time.perf_counter()
    parcalar = dict(birikim.alan_parcalari(ALAN)) if birikim is not None else {}
    parcalar.pop(g.ad, None)
    acik = acik_dallar(g, birikim, ALAN, anlam, _imza_yazisi(g)) if birikim is not None else frozenset()
    if not any(a.startswith("py|") for a in parcalar):
        if hazir_mi := _atlas_taslari():
            parcalar.update({p.ad: p for p in hazir_mi})
        else:
            _atlas_taslari.cache_clear()  # atlas henüz kurulmamış: sonraki soruda yeniden bakılsın

    bellek: dict[tuple[str, str], tuple[str | None, bool]] = {}  # öğrenilmiş kavram aynı girdide hep aynı sonucu verir

    def calistir(p: Parca, args: list[Any]) -> Any:
        k = (p.ad, repr(args))
        if k not in bellek:
            bellek[k] = yorumla(p.govde, anlam, dict(zip(p.parametreler, args, strict=True)), parcalar, [KAVRAM_ADIMI])[1:]
        deger, hata = bellek[k]
        if hata or deger is None:
            raise ValueError(p.ad)
        return json.loads(deger)

    s = derin_ara(g, _Kurucu(anlam).ters, [p for p in parcalar.values() if p.ad in acik or not ogrenilmis(p)], calistir)
    aile = "genel arama"
    if not s.bulunan or s.zayif or len(s.bulunan[0].govde) > 1:
        # elemanlara tek tek bakmak yetmedi, kanıtı zayıf ya da örnekleri ayrı ayrı kurallara böldü: durumu adım adım izle
        a = adim_ara(g, _Kurucu(anlam).ters)
        a.deneme += s.deneme
        bolunmus = bool(s.bulunan) and len(s.bulunan[0].govde) > 1
        if a.bulunan and (not s.bulunan or (a.bulunan[0].boy <= s.bulunan[0].boy if bolunmus else
                                            not a.zayif or a.bulunan[0].boy + 2 <= s.bulunan[0].boy)):
            # (tek ifadelik bir program varken döngünün gizli yükü de sayılır: iki düğüm)
            s, aile = a, "adım adım"
        else:
            s.deneme = a.deneme
    c.deneme += s.deneme
    c.saniye += time.perf_counter() - t0
    if not s.bulunan:
        return c
    en = s.bulunan[0]
    y = Cozum(g, True, govde=en.govde, aile=aile, deneme=c.deneme, yakinlar=c.yakinlar, aile_ilk=c.aile_ilk)
    y.parcalar = parcalar
    y.kod = dil.yaz(en.govde, g.parametreler, parcalar=parcalar)
    girdiler = [*_uc_girdiler(g), *yeni_girdiler([x for x, _ in g.ornekler], 30, g.ad)]

    def davranis(govde: list[Any]) -> list[str]:
        izler = (yorumla(govde, anlam, dict(zip(g.parametreler, x, strict=True)), parcalar) for x in girdiler)
        return ["hata" if hata else str(deger) for _, deger, hata in izler]

    bizim = davranis(en.govde)
    for rakip in s.bulunan[1:]:
        if len(y.belirsiz) >= 2 or rakip.boy > en.boy + 1:
            break
        fark = [(x, a, b) for x, a, b in zip(girdiler, bizim, davranis(rakip.govde), strict=True)
                if a != b and not ayni_json(a, b)]
        fark.sort(key=lambda f: "hata" in f[1:])  # iki ayrı sonuç, bir yanın hata vermesinden daha açıklayıcıdır
        if fark:
            y.belirsiz.append((dil.yaz(rakip.govde, g.parametreler, parcalar=parcalar), *fark[0]))
    if s.zayif:
        # en çok programın bizimkinden ayrıldığı girdi: cevabı en çok şeyi eleyecek soru
        oteki = [davranis(p) for p in [b.govde for b in s.bulunan[1:8]] + s.yakinlar[:12]]
        ayiran = [sum(o[i] != b for o in oteki) if b != "hata" else -1 for i, b in enumerate(bizim)]
        i = max(range(len(girdiler)), key=lambda j: ayiran[j])
        y.zayif = (girdiler[i], bizim[i])
    y.saniye = c.saniye
    return y


def secerek_coz(g: Gorev, dil: Dil, anlam: dict[str, str], *, birikim: Birikim | None = None,
                yalniz_metin: bool = False, en_cok: int = 60_000) -> Cozum | None:
    """Böl ve çöz: örnekleri bir girdinin değerine göre gruplara ayırır (hesap makinesinde işlem işareti),
    her grup için ayrı program bulur ve hepsini “eğer işlem '+' ise …” zinciriyle birleştirir.

    Her grup küçük bir görevdir; birikim varsa parçalarla aranır (topla, çarp… zaten biliniyorsa hemen
    bulunur). Bir grupta tek örnek varsa o dalda program örneklerden belirlenemez: tahmin etmez,
    hangi değer için daha çok örnek gerektiğini söyler."""
    k = _Kurucu(anlam)
    if not k.var("eger", "esit", "dondur"):
        return None
    en_iyi: Cozum | None = None  # bütün dalları bulunamayan en iyi gruplama (en çok dalı bulunan)
    for j in _secici_adaylari(g, yalniz_metin):
        ad = g.parametreler[j]
        diger = tuple(p for i, p in enumerate(g.parametreler) if i != j)
        degerler = list(dict.fromkeys(o[0][j] for o in g.ornekler))
        c = Cozum(g, False, aile="seçerek", secici=ad)
        t0 = time.perf_counter()
        for v in degerler:
            alt_ornekler = [(tuple(x for i, x in enumerate(o[0]) if i != j), o[1]) for o in g.ornekler if o[0][j] == v]
            alt_ornekler = _sayi_turu(alt_ornekler)
            if len(alt_ornekler) < 2:
                c.eksik_dallar.append((v, "tek örnek var; bu dalın ne yaptığı tek örnekten belirlenemez"))
                continue
            alt = Gorev(f"_{g.ad}_dal", f"{ad} = {v!r} olduğunda", diger, tuple(alt_ornekler))
            sirali, parcalar = parca_secimi(alt, birikim, anlam)
            ac = ara(alt, dil, anlam, en_cok, sirali, parcalar, tart=False)  # dalın az örneği ayrıca söylenir
            if not ac.bulundu:
                ac = _genel_ara(ac, dil, anlam, birikim)
            c.deneme += ac.deneme
            c.parcalar.update(ac.parcalar)
            if ac.zayif is not None and c.zayif is None:
                x, sonuc_ = ac.zayif
                c.zayif = (tuple([*x[:j], v, *x[j:]]), sonuc_)
            if not ac.bulundu or ac.govde is None:
                c.eksik_dallar.append((v, f"{ac.deneme:,} aday denedim, bulamadım"))
                continue
            c.dallar.append((v, ac))
            for kod, x, a, b in ac.belirsiz:
                c.belirsiz.append((kod, tuple([*x[:j], v, *x[j:]]), a, b))
        if c.eksik_dallar or len(c.dallar) < 2:
            c.saniye = time.perf_counter() - t0
            if en_iyi is None or len(c.dallar) > len(en_iyi.dallar):
                en_iyi = c  # bu gruplama tam tutmadı; başka bir girdiye göre ayırmayı da dene
            continue
        tur_adi = "metin" if isinstance(degerler[0], str) else "sayi"
        govde: list[Any] = [k.d("eger", k.i("esit", ("ad", ad), (tur_adi, v)), ac.govde) for v, ac in c.dallar[:-1]]
        govde += c.dallar[-1][1].govde or []
        ornekler = [(dict(zip(g.parametreler, x, strict=True)), _json(y)) for x, y in g.ornekler]
        sonuc = [(yorumla(govde, anlam, girdi, c.parcalar), beklenen) for girdi, beklenen in ornekler]
        if all(not hata and ayni_json(deger, beklenen) for (_, deger, hata), beklenen in sonuc):
            c.bulundu, c.govde = True, govde
            c.kod = dil.yaz(govde, g.parametreler, parcalar=c.parcalar)
        c.saniye = time.perf_counter() - t0
        return c
    return en_iyi if en_iyi is not None and en_iyi.dallar else None


def coz(g: Gorev, dil: Dil, anlam: dict[str, str], *, en_cok: int = EN_COK_ADAY,
        birikim: Birikim | None = None) -> Cozum:
    """``birikim`` verilirse arama önce önceki görevlerin parçalarıyla başlar; çözüm gerçek dilde
    doğrulanırsa kendisi de parça olarak eklenir ve kullandığı parçaların kanıtı artar.

    Üç bölümdür; kollar onları ayrı ayrı yürütür: ``ara`` (düşünme), ``dogrula`` (kum havuzunda
    bekleme), ``kaydet`` (hafızaya yazma)."""
    # işlem işareti gibi bir metin girdisi varsa önce ona göre ayır: tek bir ifade metinle hesap yapamaz
    c = secerek_coz(g, dil, anlam, birikim=birikim, yalniz_metin=True) \
        if _secici_adaylari(g, yalniz_metin=True) else None
    if c is None:
        sirali, parcalar = parca_secimi(g, birikim, anlam)
        c = ara(g, dil, anlam, en_cok, sirali, parcalar)
        if not c.bulundu and _secici_adaylari(g, yalniz_metin=False):  # işlem bir sayıyla kodlanmış olabilir
            s = secerek_coz(g, dil, anlam, birikim=birikim)
            if s is not None and (s.bulundu or s.dallar):
                s.deneme += c.deneme
                c = s
    if not c.bulundu:  # bilinen biçimler yetmedi: genel arama
        c = _genel_ara(c, dil, anlam, birikim)
    dogrula(c, dil, anlam)
    kaydet(c, dil, anlam, birikim)
    return c


def parca_secimi(g: Gorev, birikim: Birikim | None, anlam: dict[str, str]) -> tuple[list[Parca], dict[str, Parca]]:
    """Denenecek parçalar (sırasıyla; hafızadan yalnız bu göreve açılan dallar, ``kod.ilgi``) ve çalıştırmak için
    gereken bütün parçalar (iç içe olanlar dahil)."""
    if birikim is None:
        return [], {}
    girdi_turleri, donus = _imza(g)
    parcalar = birikim.alan_parcalari(ALAN)
    parcalar.pop(g.ad, None)
    acik = acik_dallar(g, birikim, ALAN, anlam, _imza_yazisi(g))
    return [p for p in birikim.sec(ALAN, girdi_turleri, donus, haric=g.ad) if p.ad in acik or not ogrenilmis(p)], parcalar


def ara(g: Gorev, dil: Dil, anlam: dict[str, str], en_cok: int, sirali: list[Parca],
        parcalar: dict[str, Parca], *, tart: bool = True) -> Cozum:
    """Yalnızca düşünme: adayları kafada çalıştırır, belirsizliğe bakar. Kum havuzuna dokunmaz;
    ayrı bir süreçte çalışabilir."""
    t0 = time.perf_counter()
    k = _Kurucu(anlam)
    c = Cozum(g, False)
    c.parcalar = dict(parcalar)
    ornekler = [(dict(zip(g.parametreler, x, strict=True)), _json(y)) for x, y in g.ornekler]
    aile_ilk: dict[str, int] = {}
    uretec: Iterator[tuple[str, list[Any]]] = _adaylar(g, k, sirali)
    hz = _toplu_hazirlik(c, ornekler, anlam)
    if hz is None:
        for aile, govde in uretec:
            c.deneme += 1
            aile_ilk.setdefault(aile, c.deneme)
            if _dene(c, aile, govde, ornekler, dil, anlam):
                break
            if c.deneme >= en_cok:
                break
    else:  # Rust: adaylar partiler hâlinde, aynı sırayla ve aynı kurallarla denenir
        boy = 64  # küçük başlar: çoğu görev ilk adaylarda çözülür, binlercesini boşuna üretmeyelim
        while c.deneme < en_cok:
            parti = list(islice(uretec, min(boy, en_cok - c.deneme)))
            boy = min(PARTI, boy * 4)
            if not parti:
                break
            bulunan, islenen = _dene_parti(c, parti, ornekler, dil, anlam, hz)
            for aile, _ in parti[:islenen]:
                c.deneme += 1
                aile_ilk.setdefault(aile, c.deneme)
            if bulunan is not None:
                c.bulundu, c.aile, c.govde = True, parti[bulunan][0], parti[bulunan][1]
                uretec = chain(parti[bulunan + 1:], uretec)  # belirsizlik araması kaldığı yerden sürer
                break
    if c.bulundu and c.govde is not None:
        _belirsizlik(c, uretec, dil, anlam, ornekler)
        if tart:
            _rastlanti(c, anlam, sirali)
        c.kod = dil.yaz(c.govde, g.parametreler, parcalar=c.parcalar)
    c.aile_ilk = aile_ilk
    c.saniye = time.perf_counter() - t0
    return c


#: süreç başına aday listeleri (dilimli arama için); anahtar: görev, kaynak, parça adları, anlamlar
_ADAY_ONBELLEGI: dict[tuple[Any, ...], list[tuple[str, list[Any]]]] = {}


def ara_dilim(g: Gorev, dil: Dil, anlam: dict[str, str], sirali: list[Parca], parcalar: dict[str, Parca],
              kaynak: str, baslangic: int, adet: int, yalniz: tuple[str, ...] = ()) -> Cozum:
    """Aramanın bir dilimi: ``kaynak`` "parca" (yalnızca parçalarla kurulan adaylar) ya da "taban"
    (parçasız aileler); ``baslangic``'tan itibaren en çok ``adet`` aday. Kollar aramayı böyle dilimler:
    her dilimden sonra beyin, çekirdeği bu kola mı yoksa daha umutlu birine mi vereceğine karar verir.
    Aday kalmadıysa ``tukendi``. ``yalniz`` verilirse (parça dilimi) yalnızca bu parçalardan en az birini
    kullanan adaylar denenir: öncekilerle kurulanlar zaten denenmişti."""
    t0 = time.perf_counter()
    k = _Kurucu(anlam)
    c = Cozum(g, False)
    c.parcalar = dict(parcalar)
    ornekler = [(dict(zip(g.parametreler, x, strict=True)), _json(y)) for x, y in g.ornekler]
    # Aday listesi süreç başına bir kez kurulur ve saklanır: sonraki dilimler baştan saymadan kaldığı yerden alır
    # taban adayları kütüphaneye bağlı değildir: anahtarda parçalar yalnızca parça diliminde yer alır
    anahtar = (g.ad, json.dumps(g.ornekler, default=str), kaynak,
               tuple(p.ad for p in sirali) if kaynak == "parca" else (), yalniz, tuple(sorted(anlam.items())))
    liste = _ADAY_ONBELLEGI.get(anahtar)
    if liste is None:
        # yalnızca yeni parçalar isteniyorsa çekirdek yalnızca onları kullanan adayları kurar
        kaynagi: Iterator[tuple[str, list[Any]]] = (
            (a for a in _adaylar(g, k, sirali, set(yalniz) if yalniz else None) if a[0] == "parçalarla")
            if kaynak == "parca" else _adaylar(g, k))
        liste = list(islice(kaynagi, EN_COK_ADAY))
        if len(_ADAY_ONBELLEGI) > 64:
            _ADAY_ONBELLEGI.clear()
        _ADAY_ONBELLEGI[anahtar] = liste
    son = min(len(liste), baslangic + adet)
    hz = _toplu_hazirlik(c, ornekler, anlam)
    if hz is None:
        for i in range(baslangic, son):
            aile, govde = liste[i]
            c.deneme += 1
            c.aile_ilk.setdefault(aile, i + 1)
            if _dene(c, aile, govde, ornekler, dil, anlam):
                break
    else:
        parti = liste[baslangic:son]
        bulunan, islenen = _dene_parti(c, parti, ornekler, dil, anlam, hz)
        for n, (aile, _) in enumerate(parti[:islenen]):
            c.deneme += 1
            c.aile_ilk.setdefault(aile, baslangic + n + 1)
        if bulunan is not None:
            c.bulundu, c.aile, c.govde = True, parti[bulunan][0], parti[bulunan][1]
    c.tukendi = not c.bulundu and son >= len(liste)
    if c.bulundu and c.govde is not None:
        _belirsizlik(c, iter(liste[baslangic + c.deneme:]), dil, anlam, ornekler)
        _rastlanti(c, anlam, sirali)
        c.kod = dil.yaz(c.govde, g.parametreler, parcalar=c.parcalar)
    c.saniye = time.perf_counter() - t0
    return c


#: Adayları kafada denemenin arka ucu: "auto" (Rust modülü ``dal_kod_rs`` kuruluysa onu), "rust" ya da "python".
#: Python sürümü referanstır; Rust onunla aynı sonucu verir (tests/test_kod_rust.py).
ARKA_UC = os.environ.get("DAL_KOD_ARKA_UC", "auto")
#: Rust'a bir seferde gönderilen aday sayısı (çözüm erken bulunursa gerisi üretilmez bile)
PARTI = 4096
_I64 = 2**63


def rust_var() -> bool:
    try:
        import dal_kod_rs  # noqa: F401
    except ImportError:
        return False
    return True


@dataclass
class _Hazirlik:
    anlam: str
    ornekler: str
    parcalar: str
    python_e: list[str] = field(default_factory=list)  # Python'un değerlendireceği eylemler


def _sigar(v: Any) -> bool:
    """Değer Rust'ın tam sayılarına (i64) sığıyor mu? Python'un sınırsız tam sayıları sığmayabilir."""
    if isinstance(v, bool) or v is None or isinstance(v, str):
        return True
    if isinstance(v, int):
        return -_I64 <= v < _I64
    if isinstance(v, (list, tuple)):
        return all(_sigar(x) for x in v)
    return False


#: Rust yorumlayıcısının bilmediği kavramlar (ondalıklı sonuç veren gerçek bölme). Bunları içeren adaylar Rust'a
#: "Python'un hazır yapısı" diye gider; Rust onları geri verir, Python değerlendirir. Böylece eski Rust
#: modülleriyle de sonuç aynıdır.
_PYTHON_KAVRAMLAR = ("bol",)


def _python_e_cevir(js: str, eylemler: list[str]) -> str:
    for e in eylemler:
        js = js.replace(f'["{e}", ', '["parca", "py|' + e + '", ')
    return js


def _toplu_hazirlik(c: Cozum, ornekler: list[tuple[dict[str, Any], str]], anlam: dict[str, str]) -> _Hazirlik | None:
    """Rust ile toplu deneme mümkünse hazırlık (JSON'lar); değilse (modül yok, örnek sığmıyor) None."""
    if ARKA_UC == "python" or (ARKA_UC == "auto" and not rust_var()):
        return None
    if not all(_sigar(list(g.values())) for g, _ in ornekler):
        return None
    try:
        parcalar = {ad: [list(p.parametreler), p.govde] for ad, p in c.parcalar.items() if not ad.startswith("py|")}
        python_e = [e for e, k in anlam.items() if k in _PYTHON_KAVRAMLAR]
        return _Hazirlik(json.dumps(anlam), json.dumps([[g, b] for g, b in ornekler], ensure_ascii=False),
                         _python_e_cevir(json.dumps(parcalar, ensure_ascii=False), python_e), python_e)
    except (TypeError, ValueError):
        return None


def _dene_parti(c: Cozum, parti: list[tuple[str, list[Any]]], ornekler: list[tuple[dict[str, Any], str]],
                dil: Dil, anlam: dict[str, str], hz: _Hazirlik) -> tuple[int | None, int]:
    """Bir parti adayı Rust'la, ``_dene`` ile aynı kurallarla dener. Rust'ın birebir yapamadığı adaylar (Python'un
    büyük sayıları, hazır yapıları) geri verilir ve burada ``_dene`` ile, sıra sırasına göre değerlendirilir.
    Dönüş: (çözümün partideki sırası ya da None, işlenen aday sayısı)."""
    import dal_kod_rs

    from dal.kod.kesif import ADIM_SINIRI

    g = c.gorev
    bulunan, geriler, yakinlar = dal_kod_rs.dene_toplu(
        _python_e_cevir(json.dumps([gv for _, gv in parti], ensure_ascii=False), hz.python_e), hz.anlam, hz.ornekler, hz.parcalar,
        ADIM_SINIRI, len(c.yakinlar) < 3)
    # olaylar aday sırasıyla: Rust'ın yakın kayıtları ve Python'a geri verilen adaylar
    olaylar: list[tuple[int, Any]] = sorted([(y[0], y) for y in yakinlar] + [(k, None) for k in geriler],
                                            key=lambda o: o[0])
    for j, y in olaylar:
        if y is None:
            if _dene(c, parti[j][0], parti[j][1], ornekler, dil, anlam):
                return j, j + 1
            continue
        _, tutan, imza, ilk, deger = y
        if len(c.yakinlar) < 3 and all(x.imza != tuple(imza) for x in c.yakinlar):
            ham, ham_beklenen = g.ornekler[ilk]
            c.yakinlar.append(YakinAday(dil.yaz(parti[j][1], g.parametreler, parcalar=c.parcalar), ham,
                                        ham_beklenen, json.loads(deger) if deger is not None else None,
                                        tutan, len(ornekler), tuple(imza)))
    if bulunan >= 0:
        return bulunan, bulunan + 1
    return None, len(parti)


def _dene(c: Cozum, aile: str, govde: list[Any], ornekler: list[tuple[dict[str, Any], str]], dil: Dil,
          anlam: dict[str, str]) -> bool:
    """Adayı kafada bütün örneklerde çalıştırır. Hepsini tutturursa çözüm olarak kaydeder (True)."""
    g = c.gorev
    tutan, ilk_yanlis = 0, None
    imza: list[str] = []
    yanlis = 0
    for (girdi, beklenen), (ham, ham_beklenen) in zip(ornekler, g.ornekler, strict=True):
        _, deger, hata = yorumla(govde, anlam, girdi, c.parcalar)
        imza.append("hata" if hata else str(deger))
        if not hata and deger == beklenen:
            tutan += 1
        else:
            yanlis += 1
            if ilk_yanlis is None:
                ilk_yanlis = (ham, json.loads(deger) if deger is not None else None, ham_beklenen)
            if yanlis * 2 > len(ornekler):
                return False  # ne çözüm ne yakın aday olabilir: kalan örnekleri çalıştırmaya gerek yok
    if tutan == len(ornekler):
        c.bulundu, c.govde, c.aile = True, govde, aile
        return True
    if ilk_yanlis is not None and tutan >= 1 and len(c.yakinlar) < 3 and tutan * 2 >= len(ornekler) \
            and all(y.imza != tuple(imza) for y in c.yakinlar):
        c.yakinlar.append(YakinAday(dil.yaz(govde, g.parametreler, parcalar=c.parcalar), ilk_yanlis[0],
                                    ilk_yanlis[2], ilk_yanlis[1], tutan, len(ornekler), tuple(imza)))
    return False


def dogrula(c: Cozum, dil: Dil, anlam: dict[str, str]) -> None:
    """Bulunan programı gerçek dilde (kum havuzunda) çalıştırır: bekleme işidir."""
    if c.bulundu and c.govde is not None:
        _dogrula(c, dil, anlam)


def kaydet(c: Cozum, dil: Dil, anlam: dict[str, str], birikim: Birikim | None) -> bool:
    """Açıklamayı yazar; doğrulanmış çözümü birikime ekler. Yeni parça eklendiyse True."""
    g = c.gorev
    yeni = False
    if c.bulundu and c.govde is not None:
        c.kullanilan_parcalar = kullanilan_parcalar(c.govde)
        if birikim is not None and c.saglam:
            girdi_turleri, donus = _imza(g)
            birikim.ise_yaradi(ALAN, c.kullanilan_parcalar, f"{','.join(girdi_turleri)}->{donus}")
            if donus == "?" and len({type(y) for _, y in g.ornekler}) > 1:
                donus = "karisik"  # sonucu bazen sayı bazen metin ("hata"): saklanır ama başka kavrama bağlanmaz
            if "?" not in girdi_turleri and donus != "?" and g.ad and not g.ad.startswith("_"):
                once = birikim.surum
                birikim.degistir(Parca(ALAN, g.ad, tuple(g.parametreler), c.govde, girdi_turleri, donus, g.aciklama,
                                       g.ad, ornekler=[[list(x), y] for x, y in g.ornekler], tarih=time.time()),
                                 bagimliliklar=c.kullanilan_parcalar)
                yeni = birikim.surum != once
        elif birikim is not None and c.dogrulandi and c.rastlanti > rastlanti.ESIK:
            yeni = _aday_tut(c, birikim)
    c.aciklama = aciklama(c, dil, anlam, c.aile_ilk)
    return yeni


def _aday_tut(c: Cozum, birikim: Birikim) -> bool:
    """Kanıtı zayıf program öğrenilmiş sayılmaz ama arama için aday olarak elde kalır: üstüne kurulan program kendi
    örnekleriyle ayrıca tartılır. Kalıcı yazılmaz; sağlam bir programın yerine geçmez."""
    g = c.gorev
    (girdi_turleri, donus), var = _imza(g), birikim.bul(ALAN, g.ad)
    if "?" in girdi_turleri or donus == "?" or not g.ad or g.ad.startswith("_") or (var is not None and not var.aday):
        return False
    birikim.parcalar[(ALAN, g.ad)] = Parca(ALAN, g.ad, tuple(g.parametreler), c.govde, girdi_turleri, donus, g.aciklama,
                                           g.ad, ornekler=[[list(x), y] for x, y in g.ornekler], aday=True)
    birikim.surum += 1
    return True


def boyut(x: Any) -> int:
    """Programın büyüklüğü (düğüm sayısı): belirsizlikte yalnızca en az bizimki kadar basit rakipler sayılır."""
    if isinstance(x, (list, tuple)):
        return 1 + sum(boyut(y) for y in x[1:] if isinstance(y, (list, tuple))) if x and isinstance(x[0], str) \
            else sum(boyut(y) for y in x)
    return 0


def _rastlanti(c: Cozum, anlam: dict[str, str], sirali: list[Parca]) -> None:
    """Örnekler bu programı seçmeye yetiyor mu? Yetmiyorsa çözüm "zayıf" olur ve sorulacak girdi seçilir."""
    g, govde = c.gorev, c.govde
    assert govde is not None

    def calistir(gv: list[Any], x: tuple[Any, ...]) -> str | None:
        _, deger, hata = yorumla(gv, anlam, dict(zip(g.parametreler, x, strict=True)), c.parcalar)
        return None if hata else deger

    c.rastlanti, yakin = rastlanti.tart(g.ornekler, (a for _, a in _adaylar(g, _Kurucu(anlam), sirali)), calistir)
    if c.rastlanti > rastlanti.ESIK:
        girdiler = [*_uc_girdiler(g), *yeni_girdiler([x for x, _ in g.ornekler], 30, g.ad)]
        c.zayif = rastlanti.soru(govde, yakin, girdiler, calistir)


def _belirsizlik(c: Cozum, uretec: Iterator[tuple[str, list[Any]]], dil: Dil, anlam: dict[str, str],
                 ornekler: list[tuple[dict[str, Any], str]]) -> None:
    """Örneklere uyan başka programlar var mı ve görevin söylemediği girdilerde farklı mı davranıyorlar?

    Örnekler bir programı her zaman tek başına belirlemez: "en büyük eleman" için verilen dört örneğe
    "ortadaki eleman" programı da uyabilir. Dal böyle bir durumda tahmin etmez; ayırt eden girdiyi
    ve iki sonucu söyler, kullanıcıya hangisinin doğru olduğunu sorar."""
    g, govde = c.gorev, c.govde
    assert govde is not None
    uclar = _uc_girdiler(g)

    def davranis(gv: list[Any]) -> list[str]:
        out = []
        for x in uclar:
            _, d, h = yorumla(gv, anlam, dict(zip(g.parametreler, x, strict=True)), c.parcalar)
            out.append("hata" if h else str(d))
        return out

    bizim = davranis(govde)
    sinir = boyut(govde) + 1  # çok daha karmaşık rakipler ("x 1 ise 0 döndür, değilse x*x") sayılmaz: en basit açıklama önce

    def ekle(aday: list[Any]) -> None:
        onun = davranis(aday)
        for x, a, b in zip(uclar, bizim, onun, strict=True):
            if a != b:
                kod = dil.yaz(aday, g.parametreler, parcalar=c.parcalar)
                if all(kod != k for k, *_ in c.belirsiz):
                    c.belirsiz.append((kod, x, a, b))
                break

    hz = _toplu_hazirlik(c, ornekler, anlam)
    if hz is not None:  # Rust: örnekleri tutturan küçük adayları süzer; davranış karşılaştırması burada
        import dal_kod_rs

        from dal.kod.kesif import ADIM_SINIRI

        n = 0
        while n < BELIRSIZLIK_BUTCESI and len(c.belirsiz) < 2:
            parti = [a for _, a in islice(uretec, min(8192, BELIRSIZLIK_BUTCESI - n))]
            if not parti:
                break
            tutan, geriler = dal_kod_rs.eslesen_adaylar(json.dumps(parti, ensure_ascii=False), hz.anlam,
                                                        hz.ornekler, hz.parcalar, ADIM_SINIRI, sinir)
            geri = set(geriler)
            for i in sorted(set(tutan) | geri):
                if len(c.belirsiz) >= 2:
                    break
                aday = parti[i]
                if i in geri and not all(yorumla(aday, anlam, girdi, c.parcalar)[1:] == (beklenen, False)
                                         for girdi, beklenen in ornekler):
                    continue
                ekle(aday)
            n += len(parti)
        return
    for n, (_, aday) in enumerate(uretec):
        if n >= BELIRSIZLIK_BUTCESI or len(c.belirsiz) >= 2:
            break
        if boyut(aday) > sinir or not all(yorumla(aday, anlam, girdi, c.parcalar)[1:] == (beklenen, False)
                                          for girdi, beklenen in ornekler):
            continue
        ekle(aday)


def _dogrula(c: Cozum, dil: Dil, anlam: dict[str, str]) -> None:
    g, govde = c.gorev, c.govde
    assert govde is not None
    uclar = _uc_girdiler(g)
    girdiler = [x for x, _ in g.ornekler] + uclar
    gozlemler = calistir_toplu([dil.yaz(govde, g.parametreler, x, c.parcalar) for x in girdiler])
    n = len(g.ornekler)
    c.dogrulandi = all(gz.hata is None and ayni_json(gz.deger, _json(y))
                       for gz, (_, y) in zip(gozlemler[:n], g.ornekler, strict=True))
    for x, gz in zip(uclar, gozlemler[n:], strict=True):
        _, kafa, kafa_hata = yorumla(govde, anlam, dict(zip(g.parametreler, x, strict=True)), c.parcalar)
        gercek = f"hata ({gz.hata})" if gz.hata else _json(_oku_json(gz.deger)) if gz.deger else "null"
        if len(gercek) > 60:
            gercek = f"{gercek[:20]}… ({len(gercek)} basamak)" if gercek.isdigit() else gercek[:57] + "…"
        c.uc_durumlar.append((x, gercek))
        if (gz.hata is not None) != kafa_hata or (gz.hata is None and not ayni_json(gz.deger, kafa)):
            c.tutarsiz.append(f"{_girdi_metni(g, x)}: kendi beklentim {'hata' if kafa_hata else kafa}, Python {gercek}")


def _girdi_metni(g: Gorev, x: tuple[Any, ...]) -> str:
    return ", ".join(f"{p} = {v!r}" for p, v in zip(g.parametreler, x, strict=True))


def _kullanilan(govde: Any, anlam: dict[str, str]) -> list[str]:
    out: list[str] = []

    def gez(x: Any) -> None:
        if isinstance(x, (list, tuple)) and x and isinstance(x[0], str):
            if x[0] in anlam and anlam[x[0]] not in out:
                out.append(anlam[x[0]])
            for y in x[1:]:
                gez(y)
        elif isinstance(x, list):
            for y in x:
                gez(y)

    gez(govde)
    return out


def _satirlar(govde: list[Any], dil: Dil, anlam: dict[str, str], girinti: int = 0) -> list[str]:
    out = []
    for d in govde:
        kav = anlam[d[0]]
        ilk = dil._deyim(d, 1).split("\n")[0].strip()
        if kav == "ata":
            ne = f"`{d[1][1]}` değişkenine `{dil._ifade(d[2])}` değerini yazar"
        elif kav == "dongu":
            ne = (f"`{d[1][1]}` sayacı 0'dan başlayıp `{dil._ifade(d[2])}` değerine kadar (o hariç) sayarken içindeki "
                  "satırları tekrarlar")
        elif kav == "eger":
            ne = f"`{dil._ifade(d[1])}` doğruysa içindeki satırı çalıştırır"
        elif kav == "dondur":
            ne = f"sonuç olarak `{dil._ifade(d[1])}` değerini verir ve fonksiyonu bitirir"
        else:
            ne = ANLAMLAR.get(kav, kav)
        out.append(f"{'  ' * girinti}- `{ilk}`: {ne}.")
        for alt in d[1:]:
            if isinstance(alt, list):
                out += _satirlar(alt, dil, anlam, girinti + 1)
    return out


def aciklama(c: Cozum, dil: Dil, anlam: dict[str, str], aile_ilk: dict[str, int] | None = None) -> str:
    g = c.gorev
    s: list[str] = []
    if not c.bulundu and c.aile == "seçerek":
        s.append(f"**Yarısını buldum.** Örnekleri `{c.secici}` girdisine göre ayırdım ve her değer için ayrı bir "
                 "program aradım:")
        for v, ac in c.dallar:
            s.append(f"- `{c.secici} = {v!r}`: buldum → `{_tek_satir(ac, dil)}`")
        for v, sebep in c.eksik_dallar:
            s.append(f"- `{c.secici} = {v!r}`: **eksik** ({sebep})")
        s.append("**Sonraki adım:** eksik dallar için en az iki örnek daha ver (örneklerin girdileri farklı olsun). "
                 "Tek örnekten bir dalın ne yaptığını tahmin etmem; tahmin edersem yanlış öğrenebilirim.")
        return "\n\n".join(s[:1]) + "\n" + "\n".join(s[1:-1]) + "\n\n" + s[-1]
    if not c.bulundu:
        s.append(f"**Bulamadım.** “{g.aciklama}” için {c.deneme:,} aday program denedim; hiçbiri bütün örnekleri tutturmadı.")
        if c.yakinlar:
            y = c.yakinlar[-1]
            s.append(f"En yakın aday {y.tutan}/{y.toplam} örneği tutturdu ama `{_girdi_metni(g, y.girdi)}` için "
                     f"{'hata verdi' if y.bulunan is None else repr(y.bulunan)} buldu (beklenen {y.beklenen!r}):\n```python\n{y.kod}```")
        s.append("**Sonraki adım:** bu görev büyük ihtimalle henüz bilmediğim bir yapı istiyor (iç içe döngü ya da yeni bir "
                 "yapı taşı). İstersen: görevi daha küçük parçalara bölebilir, bir örnek daha verebilir ya da çözümü bana "
                 "gösterebilirsin; gösterdiğin çözümü de önce doğrularım.")
        return "\n\n".join(s)
    if c.zayif is not None:
        s.append("**Emin değilim:** örneklerine uyan bir program buldum ama doğru program olduğunu söylemiyorum; "
                 "nedeni ve sana sorum aşağıda.")
    s.append(f"**Ne yaptım:** “{g.aciklama}” için şu programı yazdım:\n```python\n{c.kod}```")
    s.append("**Satır satır:**\n" + "\n".join(_satirlar(c.govde or [], dil, anlam)))
    rol = _yontem(c, anlam)
    if rol:
        s.append("**Yöntem:** " + rol)
    az = [(v, ac) for v, ac in c.dallar if len(ac.gorev.ornekler) == 2]
    if az:
        s.append("**Dikkat, az örnek:** şu dalları yalnızca iki örnekle buldum. İki örneğe birden çok program uyabilir; "
                 "en basitini seçtim ama yanlış olabilir:\n"
                 + "\n".join(f"- `{c.secici} = {v!r}` → `{_tek_satir(ac, dil)}`" for v, ac in az)
                 + "\nEmin olmak için bu dallara birer örnek daha ver (girdileri öncekilerden farklı olsun).")
    if c.kullanilan_parcalar:
        satirlar = []
        for a in c.kullanilan_parcalar:
            p = c.parcalar.get(a)
            if yapi_mi(a):
                yazilis, ne = yapi_anlat(a)
                satirlar.append(f"- `{yazilis}`: {ne}")
            elif a.startswith("py|"):
                from dal.kod.taslar import tas_coz

                ornek = ""
                if p is not None and p.ornekler:
                    x, y = p.ornekler[0]
                    ornek = f"; ör. {', '.join(repr(v) for v in x)} → {y!r}"
                satirlar.append(f"- `{tas_coz(a)[1]}`: Python'un hazır yapısı; ne yaptığını kendi denemelerimle "
                                f"öğrenmiştim{ornek}")
            elif p is not None:
                satirlar.append(f"- `{a}({', '.join(p.parametreler)})`: {p.aciklama}")
        s.append("**Kullandığım parçalar** (daha önce öğrenip doğruladıklarım; bu yüzden aramaya onlarla "
                 "başladım):\n" + "\n".join(satirlar))
    kul = [k for k in _kullanilan(c.govde, anlam) if k not in ("dondur",)]
    if kul:
        s.append("**Kullandığım yapı taşları** (anlamlarını Python'da kendim deneyerek bulmuştum):\n"
                 + "\n".join(f"- `{_yazilis(dil, anlam, k)}`: {ANLAMLAR[k]}" for k in kul))
    neden = [("Aradığım sırayla: önce bildiğim parçalarla kurulan programlar, sonra tek satırlık çözümler, sonra "
              "koşullu, sonra döngülü programlar. " if c.parcalar else
              "Aradığım sırayla: önce tek satırlık çözümler, sonra koşullu, sonra döngülü programlar. ")
             + (f"Her dalı ayrı aradım; hepsi için toplam {c.deneme:,} aday denedim." if c.aile == "seçerek"
                else f"Bilinen biçimler yetmeyince küçük ifadelerden büyüklerini kurarak genel arama yaptım; toplam "
                f"{c.deneme:,} birleşim denedim, bütün örnekleri tutan en kısasını seçtim." if c.aile == "genel arama"
                else "Elemanlara tek tek bakmak yetmedi; gezerken bir durumu adım adım güncelleyen programları aradım. "
                f"Toplam {c.deneme:,} birleşim denedim, bütün örnekleri tutan en kısasını seçtim."
                if c.aile == "adım adım"
                else f"Bu çözüm {c.deneme:,}. adaydı ({c.aile} ailesinden).")]
    if c.yakinlar:
        neden.append("Daha basit çözümler neden yetmedi:")
        for y in c.yakinlar:
            ilk = " ; ".join(sat.strip() for sat in y.kod.strip().splitlines()[1:])
            neden.append(f"- `{ilk}` {y.tutan}/{y.toplam} örneği tutturdu ama "
                         f"`{_girdi_metni(g, y.girdi)}` için {'hata verdi' if y.bulunan is None else repr(y.bulunan)} "
                         f"buldu; beklenen {y.beklenen!r}.")
    s.append("**Nasıl buldum:** " + "\n".join(neden))
    dog = (f"Görevdeki {len(g.ornekler)} örneğin hepsini gerçek Python'da (kum havuzunda) çalıştırdım: "
           + ("hepsi tuttu." if c.dogrulandi else "**bazıları tutmadı**; bu çözüme güvenme."))
    if c.tutarsiz:
        dog += "\n\n**Dikkat:** bazı girdilerde kendi beklentimle Python farklı davrandı:\n" + "\n".join(f"- {t}" for t in c.tutarsiz)
    s.append("**Nasıl doğruladım:** " + dog)
    if c.zayif is not None:
        s.append("**Kanıtım zayıf:** örneklerin çoğu için, o örnek olmasaydı başka programlar da yeterdi. Bu program "
                 "örneklere rastlantıyla uyuyor olabilir; bu yüzden onu bildiğim bir şey saymıyorum.\n**Sana sorum:** "
                 f"`{_girdi_metni(g, c.zayif[0])}` için doğru sonuç ne olmalı? Benim programım {c.zayif[1]} veriyor.")
    if c.belirsiz:
        sat = ["**Dikkat: örnekler tek bir programı belirlemiyor.** Örneklerin hepsine uyan ama başka girdilerde "
               "benimkinden farklı sonuç veren program(lar) da buldum:"]
        for kod, x, a, b in c.belirsiz:
            sat.append(f"```python\n{kod}```\n`{_girdi_metni(g, x)}` için benim programım {a}, bu program {b} veriyor.")
        sat.append("Hangisinin doğru olduğunu örneklerden çıkaramam; en basit olanı seçtim ama tahmin etmiş olurum. "
                   "İstersen: bu girdinin doğru sonucunu söyle, ona göre doğru programı bulayım.")
        s.append("\n".join(sat))
    if c.uc_durumlar:
        s.append("**Görevin söylemediği durumlarda ne yapıyor** (doğru olup olmadığını görev söylemiyor, yalnızca davranışı "
                 "bildiriyorum):\n" + "\n".join(f"- `{_girdi_metni(g, x)}` → {gz}" for x, gz in c.uc_durumlar))
    s.append("**Denemediklerim:** çok büyük girdiler (hız ve bellek), yanlış türde girdiler (ör. sayı yerine metin) ve "
             "örneklerdekinden farklı türde elemanlar.")
    return "\n\n".join(s)


def _tek_satir(c: Cozum, dil: Dil) -> str:
    """Bir alt çözümün gövdesini tek satırda gösterir (``return a + b``; çok satırlıysa ``;`` ile)."""
    if not c.govde:
        return ""
    satirlar = dil._blok(c.govde, 0)
    return " ; ".join(s.strip() for s in satirlar)


def _yontem(c: Cozum, anlam: dict[str, str]) -> str:
    """Programın yapısından çıkan yöntem notu (aileye göre); örneklerle desteklenen gerekçeleriyle."""
    g, govde = c.gorev, c.govde or []
    if c.aile == "seçerek":
        return (f"Böl ve çöz: örnekleri `{c.secici}` girdisinin değerine göre {len(c.dallar)} gruba ayırdım ve her "
                "grup için ayrı, küçük bir program buldum; sonra hepsini “eğer … ise” zinciriyle birleştirdim. Son "
                "dalın koşulu yazılmaz: örneklerde görülmeyen bir değer gelirse o dal çalışır (aşağıda “görevin "
                "söylemediği durumlar”da görünüyor).")
    if c.aile in ("döngü", "koşullu döngü") and len(govde) == 3:
        bas = govde[0][2]
        bas_metin = str(bas[1]) if bas[0] == "sayi" else "listenin ilk elemanı"
        ic = govde[1][3][0]
        islem = anlam.get(ic[2][0], "") if anlam.get(ic[0]) == "ata" else ""
        ne = {"topla": "ekleyerek", "carp": "çarparak", "cikar": "çıkararak"}.get(islem, "güncelleyerek")
        kosul = " yalnızca koşul tutan elemanlarda" if c.aile == "koşullu döngü" else ""
        son = govde[2][1]
        sonra = ("sonunda `t` sonuç oluyor." if son == ("ad", "t") or son == ["ad", "t"] else
                 "sonunda `t` bölünüyor ve sonuç bu bölüm oluyor (ör. toplamı eleman sayısına bölmek ortalamayı verir)."
                 if anlam.get(son[0]) == "bol" else "sonunda `t`'den hesaplanan değer sonuç oluyor.")
        not_ = f"`t` bir biriktirici: {bas_metin} ile başlıyor, döngü her turda{kosul} onu {ne} güncelliyor, {sonra}"
        bos = [o for o in g.ornekler if any(v in ([], 0) for v in o[0])]
        if bos and bas[0] == "sayi":
            not_ += (f" Başlangıç değerinin {bas_metin} olması rastgele değil: `{_girdi_metni(g, bos[0][0])}` örneğinde döngü "
                     f"hiç dönmüyor ve sonuç doğrudan başlangıç değeri oluyor; beklenen de {bos[0][1]!r}.")
        return not_
    if c.aile == "adım adım":
        return ("Baştan sona bir kez geziyorum ve o ana kadar ne olduğunu bir değişkende tutuyorum; her adımda "
                "güncelliyorum, sonuç onun gezerken aldığı değerlerden çıkıyor.")
    if c.aile == "genel arama" and len(govde) > 1:
        return ("Durumlara ayırdım: koşul doğruysa ilk `return`, değilse sonraki satırlar çalışıyor. Her durum için en az "
                "iki örnek vardı; tek örnekten kural çıkarmam.")
    if c.aile == "koşul":
        return "İki durumu ayırıyorum: koşul doğruysa ilk `return`, değilse ikinci `return` çalışıyor."
    return ""


def _yazilis(dil: Dil, anlam: dict[str, str], kavram: str) -> str:
    eid = next(e for e, k in anlam.items() if k == kavram)
    return dil.eylemler[eid].sablon.replace("{0}", "a").replace("{1}", "b").replace("{2}", "…").split("\n")[0]
