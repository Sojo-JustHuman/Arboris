"""Adım adım arama: listede (ya da 0'dan n'e) gezerken bir durumu güncelleyen programları arar.

``dal.kod.derin`` her elemana tek başına bakar. "En uzun artan seri", "en kârlı alış satış", Fibonacci gibi işlerde
ise sonuç, o ana kadar ne olduğuna bağlıdır. Burada tek bir genel biçim aranır; işlerin adı bilinmez:

    t = başlangıç
    for i in …:
        s = öteki          (ör. 1: seri bozulunca baştan)
        if koşul:          (eleman, bir önceki eleman, sıra ve t ile kurulur)
            s = ileri      (ör. t + 1)
        t = s

Sonuç, durumun son değeri, gezerken aldığı en büyük ya da en küçük değer, toplamı ya da bütün değerleri olabilir.
Eleman ile durumun farkı da izlenebilir (bugünkü fiyat eksi o ana kadarki en ucuz).

Örnekler tek tek denenir; iki örnekte yanılan aday hemen bırakılır. Uydurmaya karşı ``derin`` ile aynı sınırlar:
programın boyu örneklerin taşıdığı bilgiyi aşamaz, kanıt zayıfsa söylenir, örneklere uyan başka programlar da verilir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.birikim, kod.derin, kod.gorev, kod.yapilar
    Kullananlar: kod.cozucu
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

from dal.core.birikim import Parca
from dal.kod.derin import (
    HATA,
    Bulgu,
    DerinSonuc,
    Ifade,
    _Banka,
    _icerir,
    _islemler,
    _tip,
    _tipler,
    _yaprak,
    anahtar,
    en_uzun_program,
)
from dal.kod.gorev import Gorev
from dal.kod.yapilar import yapi_adi

EN_COK_DENEME = 700_000  # asıl sınır budur: sonuç bilgisayarın hızına göre değişmesin
SURE = 120.0  # saniye; yalnızca çok yavaş bilgisayarda takılıp kalmamak için
EN_UZUN_GEZI = 80  # bir örnekte en çok adım
EN_COK_KOSUL = 400
EN_BUYUK = 14
_SINIR = 10**12

Adim = Callable[[Any, Any, int], Any]  # (durum, önceki durum, yer) → yeni durum
Degerler = tuple[Any, ...]  # her yerdeki değer


def _deger(a: Degerler) -> Adim:
    return lambda t, w, k: a[k]


def _arti(a: Degerler) -> Adim:
    return lambda t, w, k: t + a[k]


def _one(a: Degerler) -> Adim:
    return lambda t, w, k: a[k] + t


def _ters_eksi(a: Degerler) -> Adim:
    return lambda t, w, k: a[k] - t


def _eksi(a: Degerler) -> Adim:
    return lambda t, w, k: t - a[k]


def _carpi(a: Degerler) -> Adim:
    return lambda t, w, k: t * a[k]


def _carp_ekle(a: Degerler, b: Degerler) -> Adim:
    return lambda t, w, k: t * a[k] + b[k]


def _kucuk(a: Degerler) -> Adim:
    return lambda t, w, k: t < a[k]


def _buyuk(a: Degerler) -> Adim:
    return lambda t, w, k: a[k] < t


def _esit(a: Degerler) -> Adim:
    return lambda t, w, k: t == a[k]


def _eskiyle(g: Adim) -> Adim:
    return lambda t, w, k: g(t, w, k) + w


@dataclass(slots=True)
class _Is:
    """Bir adım ifadesi: ``t`` (durum), ``w`` (bir önceki durum) ve yerin kendisinden hesaplanan değer."""

    agac: Any
    boy: int
    f: Adim
    t_li: bool


@dataclass(slots=True)
class _Aday:
    boy: int
    ilk_agac: Any
    ilk: list[Any]
    ileri: _Is
    oteki: _Is | None = None
    kosul_agac: Any = None
    maske: list[bool] | None = None
    kosul: Adim | None = None
    eski: int | None = None  # bir önceki durumun ilk değeri (Fibonacci: son ikisinin toplamı)


def _k(agac: Any, deg: dict[str, Any]) -> Any:
    """Ağaçtaki değişkenleri yerlerine yazar."""
    if not isinstance(agac, tuple) or not agac or agac[0] in ("sayi", "metin"):
        return agac
    if len(agac) == 2 and agac[0] == "ad" and agac[1] in deg:
        return deg[agac[1]]
    return tuple(_k(a, deg) for a in agac)


def _sabitli(agac: Any) -> bool:
    if not isinstance(agac, tuple) or not agac:
        return False
    return bool(agac[1] != 0) if agac[0] == "sayi" else any(_sabitli(a) for a in agac)


def _y(ad: str, *a: Any) -> Any:
    return ("parca", yapi_adi(ad), *a)


_T, _W, _S, _I, _L, _M = (("ad", a) for a in ("t", "w", "s", "i", "y", "m"))


class _Gezi:
    """Bir parametrenin üzerinde gezme: liste, metin ya da 0'dan n'e sayaç."""

    def __init__(self, g: Gorev, p: int, ters: dict[str, str]) -> None:
        self.g, self.ters, self.p = g, ters, p
        girdiler = [x[p] for x, _ in g.ornekler]
        self.sayac = isinstance(girdiler[0], int)
        ad = ("ad", g.parametreler[p])
        self.uzunluk: Any = ad if self.sayac else (ters["uzunluk"], ad)
        self.deg: dict[str, Any] = {} if self.sayac else {
            "v": (ters["indeks"], ad, _I), "u": (ters["indeks"], ad, (ters["cikar"], _I, ("sayi", 1)))}
        self.aralik: list[range] = []
        yerler: list[tuple[int, int]] = []
        for n, x in enumerate(girdiler):
            m = max(0, x) if self.sayac else len(x)
            self.aralik.append(range(len(yerler), len(yerler) + m))
            if m > EN_UZUN_GEZI:
                break
            yerler += [(n, i) for i in range(m)]
        self.gecerli = len(yerler) >= 2 and all(len(r) <= EN_UZUN_GEZI for r in self.aralik)
        if not self.gecerli:
            return
        banka = _Banka(_islemler(ters, [], self._yok), 4_000)
        ilk = [i == 0 for _, i in yerler]
        if not self.sayac:
            v = tuple(girdiler[a][i] for a, i in yerler)
            u = tuple(HATA if b else girdiler[a][i - 1] for (a, i), b in zip(yerler, ilk, strict=True))
            banka.ekle(Ifade(("ad", "v"), 1, _tipler(v), v))
            banka.ekle(Ifade(("ad", "u"), 1, _tipler(u), u, False))
        banka.ekle(Ifade(_I, 1, "sayi", tuple(i for _, i in yerler)))
        for j, q in enumerate(g.parametreler):
            if j == p:
                continue
            q_v = tuple(g.ornekler[a][0][j] for a, _ in yerler)
            banka.ekle(Ifade(("ad", q), 1, _tipler(q_v), q_v))
            if all(isinstance(x[j], (list, str)) and len(x[j]) >= len(r)
                   for (x, _), r in zip(g.ornekler, self.aralik, strict=True)):
                e_v = tuple(g.ornekler[a][0][j][i] for a, i in yerler)
                banka.ekle(Ifade((ters["indeks"], ("ad", q), _I), 1, _tipler(e_v), e_v))
        for s in self._sabitler():
            banka.ekle(_yaprak(s, len(yerler), 1 if s in (0, 1, 2, "", " ") else 2))
        for boy in range(2, 6):
            for e in banka.kur(boy):
                banka.ekle(e)
        hepsi = sorted(banka.gorulen.values(), key=lambda e: e.boy)
        #: her yerde tanımlı küçük değerler, türüyle
        self.degerler = {t: [e for e in hepsi if e.tip == t and e.temiz and e.boy <= 3]
                         for t in ("sayi", "ondalik", "metin")}
        self.kosullar = self._kosul(hepsi, ilk)

    @staticmethod
    def _yok(p: Parca, args: list[Any]) -> Any:
        raise ValueError(p.ad)

    def _sabitler(self) -> list[Any]:
        out: list[Any] = [0, 1, 2, 3, 10]
        harf: dict[str, int] = {}  # metinlerde en sık geçen işaretler ("(" gibi)
        for x, _ in self.g.ornekler:
            for v in x:
                for h in set(v) if isinstance(v, str) else ():
                    harf[h] = harf.get(h, 0) + 1
        if harf:
            out += ["", " ", *(h for h in sorted(harf, key=lambda h: (h.isalnum(), -harf[h], h))[:4] if h != " ")]
        out += [s for s in getattr(self.g, "sabitler", ()) if not isinstance(s, (bool, list)) and s not in out]
        return out

    def _kosul(self, hepsi: list[Ifade], ilk: list[bool]) -> list[tuple[int, Any, list[bool]]]:
        """Durumdan bağımsız koşullar: (boy, ağaç, yer yer doğru mu). Önceki eleman ilk yerde yoktur: koşul orada
        tutmaz; tersi orada tutar."""
        gorulen: set[tuple[bool, ...]] = set()
        out: list[tuple[int, Any, list[bool]]] = []
        for e in hepsi:
            if e.tip != "mantik" or any(v is HATA and not i for v, i in zip(e.vals, ilk, strict=True)):
                continue
            onceki = _icerir(e.agac, "u")
            # iki elemanı ya da elemanla sıfırı karşılaştırmak sıradandır; "eleman 1 mi", "eleman sırasından küçük mü" değil
            ozel = _sabitli(e.agac) or (_icerir(e.agac, "i") and (onceki or _icerir(e.agac, "v")))
            m = [v is True and not (onceki and i) for v, i in zip(e.vals, ilk, strict=True)]
            agac = _y("ve", (self.ters["kucuk"], ("sayi", 0), _I), e.agac) if onceki else e.agac
            for boy, a, d in ((e.boy + ozel, agac, m), (e.boy + ozel + 1, _y("degil", agac), [not x for x in m])):
                k = tuple(d)
                if k not in gorulen and any(d) and not all(d):
                    gorulen.add(k)
                    out.append((boy, a, d))
        return sorted(out, key=lambda x: x[0])[:EN_COK_KOSUL]

    # ---- durumu kullanan ifadeler
    def isler(self, tip: str) -> list[_Is]:
        """Durumun yeni değeri olabilecek ifadeler, kısadan uzuna. Durum da değerler de ``tip`` türünde."""
        e = self.ters
        out = [_Is(_T, 1, lambda t, w, k: t, True)]
        degerler = self.degerler[tip] + (self.degerler["sayi"] if tip == "ondalik" else [])
        for d in degerler:
            a, boy = d.vals, d.boy
            out.append(_Is(d.agac, boy, _deger(a), False))
            if d.agac in (("sayi", 0), ("metin", "")):
                continue
            out.append(_Is((e["topla"], _T, d.agac), boy + 2, _arti(a), True))
            if tip == "metin":
                out.append(_Is((e["topla"], d.agac, _T), boy + 2, _one(a), True))
                continue
            # "değer eksi durum" işaret değiştirmekte işe yarar ama seyrektir: bir düğüm fazla sayılır
            out.append(_Is((e["cikar"], d.agac, _T), boy + 3, _ters_eksi(a), True))
            out.append(_Is((e["cikar"], _T, d.agac), boy + 2, _eksi(a), True))
            if d.agac != ("sayi", 1):
                out.append(_Is((e["carp"], _T, d.agac), boy + 2, _carpi(a), True))
        if tip == "sayi":  # t * 10 + rakam gibi iki işlemli güncelleme
            kucuk = [d for d in degerler if d.boy <= 2]
            for c in kucuk:
                for d in kucuk:
                    if c.agac in (("sayi", 0), ("sayi", 1)) or d.agac == ("sayi", 0):
                        continue
                    out.append(_Is((e["topla"], (e["carp"], _T, c.agac), d.agac), c.boy + d.boy + 3,
                                   _carp_ekle(c.vals, d.vals), True))
        return sorted(out, key=lambda x: x.boy)

    def t_kosullari(self, tip: str) -> list[tuple[int, Any, Adim]]:
        e = self.ters
        out: list[tuple[int, Any, Adim]] = []
        for d in self.degerler[tip]:
            a, b = d.vals, d.boy + 2
            if tip != "metin":
                out.append((b, (e["kucuk"], _T, d.agac), _kucuk(a)))
                out.append((b, (e["kucuk"], d.agac, _T), _buyuk(a)))
            out.append((b, (e["esit"], _T, d.agac), _esit(a)))
        return out

    def baslangiclar(self, tip: str) -> list[tuple[int, Any, list[Any]]]:
        """Durumun ilk değeri: küçük sabit, ilk eleman ya da bir girdi."""
        n = len(self.g.ornekler)
        out: list[tuple[int, Any, list[Any]]] = [(0, ("metin", ""), [""] * n)] if tip == "metin" else \
            [(0, ("sayi", s), [s] * n) for s in (0, 1)]
        for j, q in enumerate(self.g.parametreler):
            d = [x[j] for x, _ in self.g.ornekler]
            if _tipler(tuple(d)) == tip:
                out.append((1, ("ad", q), d))
        if not self.sayac and tip != "metin":
            x0 = [x[self.p][0] if x[self.p] else HATA for x, _ in self.g.ornekler]
            if _tipler(tuple(x0)) == tip:
                out.append((1, (self.ters["indeks"], ("ad", self.g.parametreler[self.p]), ("sayi", 0)), x0))
        return out


class _AdimAra:
    def __init__(self, g: Gorev, ters: dict[str, str]) -> None:
        self.g, self.ters = g, ters
        self.n = len(g.ornekler)
        self.hedef = [anahtar(y) for _, y in g.ornekler]
        self.htip = _tipler(tuple(y for _, y in g.ornekler))
        self.geziler = []
        for p in range(len(g.parametreler)):
            if _tipler(tuple(x[p] for x, _ in g.ornekler)) in ("liste", "metin", "sayi"):
                z = _Gezi(g, p, ters)
                if z.gecerli:
                    self.geziler.append(z)
        self.s = DerinSonuc()
        self.yakin: list[tuple[int, int, Callable[[], list[Any]]]] = []  # (boy, yanıldığı örnek, gövde)
        self.bitis = time.perf_counter() + SURE
        self.azami = min(EN_BUYUK, en_uzun_program(g) + 1)

    # ---- adaylar
    def _adaylar(self, z: _Gezi, tip: str, boy: int) -> Iterator[_Aday]:
        isler = z.isler(tip)
        tli = [i for i in isler if i.t_li and i.boy > 1]
        kosullar: list[tuple[int, Any, list[bool] | None, Adim | None]] = [
            *((kb, ka, m, None) for kb, ka, m in z.kosullar), *((kb, ka, None, kf) for kb, ka, kf in z.t_kosullari(tip))]
        boylar: dict[int, list[_Is]] = {}
        for i in isler:
            boylar.setdefault(i.boy, []).append(i)
        for bb, ba, b in z.baslangiclar(tip):
            kalan = boy - bb
            for f in tli:
                if f.boy == kalan:
                    yield _Aday(boy, ba, b, f)
            if tip == "sayi":  # son iki durumdan yenisi
                for eski in (0, 1):
                    if kalan == 4:
                        yield _Aday(boy, ba, b, _Is((self.ters["topla"], _T, _W), 3, lambda t, w, k: t + w, True),
                                    eski=eski)
                    for f in tli:
                        if f.boy + 3 == kalan and f.agac[0] == self.ters["carp"]:
                            yield _Aday(boy, ba, b, _Is((self.ters["topla"], f.agac, _W), f.boy + 2,
                                                        _eskiyle(f.f), True), eski=eski)
            for kb, ka, m, kf in kosullar:
                for fb in range(1, kalan - kb):
                    for f in boylar.get(fb, ()):
                        if f.agac == _T and m is not None:
                            continue  # koşulun tersiyle aynı program zaten var
                        for o in boylar.get(kalan - kb - fb, ()):
                            if o.agac != f.agac and (f.t_li or o.t_li or kf is not None):
                                yield _Aday(boy, ba, b, f, o, ka, m, kf)

    # ---- deneme
    def _gez(self, a: _Aday, n: int, r: range) -> tuple[list[Any], Any]:
        """Durumun her adımdaki değeri ve sonuncusu; hesaplanamazsa son değer HATA."""
        t: Any = a.ilk[n]
        if t is HATA:
            return [], HATA
        f, o, m, kf, w = a.ileri.f, a.oteki.f if a.oteki else None, a.maske, a.kosul, a.eski
        iz: list[Any] = []
        try:
            if o is None:
                for k in r:
                    t, w = f(t, w, k), t
                    iz.append(t)
            elif m is not None:
                for k in r:
                    t = f(t, w, k) if m[k] else o(t, w, k)
                    iz.append(t)
            elif kf is not None:
                for k in r:
                    t = f(t, w, k) if kf(t, w, k) else o(t, w, k)
                    iz.append(t)
        except (TypeError, ValueError, OverflowError):
            return iz, HATA
        return iz, HATA if isinstance(t, (int, float)) and abs(t) > _SINIR else t

    def _dene(self, z: _Gezi, a: _Aday, sonlar: list[str]) -> None:
        self.s.deneme += 1
        kalan = dict.fromkeys(sonlar, -1)  # bitiş → yanıldığı tek örnek (-1: yok)
        for n, r in enumerate(z.aralik):
            iz, t = self._gez(a, n, r)
            for x in sonlar:
                if x not in kalan:
                    continue
                d = HATA if t is HATA else _bitir(x, iz, t, self.g.ornekler[n][0][z.p])
                if d is HATA or anahtar(d) != self.hedef[n]:
                    if kalan[x] != -1:
                        del kalan[x]
                    else:
                        kalan[x] = n
            if not kalan:
                return
        for x, yan in kalan.items():
            boy = a.boy + (0 if x in ("son", "hepsi") else 3 if x[0] == "f" or x == "denge" else 1)
            if yan == -1:
                if len(self.s.bulunan) < 40:
                    self.s.bulunan.append(Bulgu(self._yaz(z, a, x), boy))
            elif len(self.yakin) < 4_000:
                self.yakin.append((boy, yan, lambda x=x: self._yaz(z, a, x)))  # type: ignore[misc]

    def _yaz(self, z: _Gezi, a: _Aday, x: str) -> list[Any]:
        e, deg = self.ters, z.deg
        ileri = _k(a.ileri.agac, deg)
        ic: list[Any]
        if a.oteki is None:
            ic = [[e["ata"], _T, ileri]] if a.eski is None else \
                [[e["ata"], _S, ileri], [e["ata"], _W, _T], [e["ata"], _T, _S]]
        else:
            kosul, oteki = _k(a.kosul_agac, deg), _k(a.oteki.agac, deg)
            ic = [[e["eger"], kosul, [[e["ata"], _T, ileri]]]] if a.oteki.agac == _T else \
                [[e["ata"], _S, oteki], [e["eger"], kosul, [[e["ata"], _S, ileri]]], [e["ata"], _T, _S]]
        bas: list[Any] = [[e["ata"], _T, a.ilk_agac]]
        if a.eski is not None:
            bas.append([e["ata"], _W, ("sayi", a.eski)])
        izlenen: Any = _T
        if x[0] == "f":
            izlenen = (e["cikar"], deg["v"], _T)
            x = x[2:]
        dongu = [e["dongu"], _I, z.uzunluk, ic]
        don: Any = _T
        if x in ("son", "sifir"):
            don = _T if x == "son" else (e["esit"], _T, ("sayi", 0))
        elif x in ("enb0", "enb", "enk"):  # en büyüğü ya da en küçüğü; hiç adım yoksa 0
            bas.append([e["ata"], _M, ("sayi", 0)])
            if izlenen != _T:
                ic.append([e["ata"], _S, izlenen])
                izlenen = _S
            gecti = (e["kucuk"], izlenen, _M) if x == "enk" else (e["kucuk"], _M, izlenen)
            if x != "enb0":  # ilk değer ne olursa olsun alınır (hepsi eksi olabilir)
                gecti = _y("veya", (e["esit"], _I, ("sayi", 0)), gecti)
            ic.append([e["eger"], gecti, [[e["ata"], _M, izlenen]]])
            don = _M
        elif x == "topla":
            bas.append([e["ata"], _M, ("sayi", 0)])
            ic.append([e["ata"], _M, (e["topla"], _M, izlenen)])
            don = _M
        elif x == "denge":  # sonunda sıfır ve hiç sıfırın altına düşmemiş
            bas.append([e["ata"], _M, ("sayi", 0)])
            ic.append([e["eger"], (e["kucuk"], _T, _M), [[e["ata"], _M, _T]]])
            don = _y("ve", (e["esit"], _T, ("sayi", 0)), (e["esit"], _M, ("sayi", 0)))
        else:
            bas.append([e["ata"], _L, ("liste", [])])
            ic.append([e["ata"], _L, _y("ekle", _L, izlenen)])
            don = _L
        return [*bas, dongu, [e["dondur"], don]]

    # ---- seçerek biriktirme: önceki elemana, sıraya ya da "daha önce alındı mı"ya bakarak
    def _topla_liste(self, z: _Gezi) -> None:
        e, metin = self.ters, self.htip == "metin"
        yeni = _y("degil", _y("icinde", ("ad", "q"), _L))
        secenek: list[tuple[int, Any, list[bool] | None]] = [(2, yeni, None), *z.kosullar]
        for o in (d for t in ("sayi", "metin", "ondalik") for d in z.degerler[t]):
            if o.agac[0] in ("sayi", "metin") or (metin and o.tip != "metin"):
                continue
            for kb, ka, m in secenek:
                boy = kb + o.boy + 2
                if boy > self.azami:
                    continue
                self.s.deneme += 1
                yan = -1
                for n, r in enumerate(z.aralik):
                    y: list[Any] = []
                    for k in r:
                        if m[k] if m is not None else o.vals[k] not in y:
                            y.append(o.vals[k])
                    if anahtar("".join(y) if metin else y) != self.hedef[n]:
                        if yan != -1:
                            break
                        yan = n
                else:
                    kosul = _k(_k(ka, {"q": o.agac}), z.deg)
                    al = [[e["ata"], _L, _y("ekle", _L, _k(o.agac, z.deg))]]
                    govde = [[e["ata"], _L, ("liste", [])], [e["dongu"], _I, z.uzunluk, [[e["eger"], kosul, al]]],
                             [e["dondur"], _y("bitistir", ("metin", ""), _L) if metin else _L]]
                    if yan == -1:
                        self.s.bulunan.append(Bulgu(govde, boy))
                    else:
                        self.yakin.append((boy, yan, lambda g=govde: g))  # type: ignore[misc]

    def kos(self) -> DerinSonuc:
        isler: list[tuple[_Gezi, str, list[str]]] = []
        for z in self.geziler:
            if self.htip in ("liste", "metin"):
                self._topla_liste(z)
            if self.htip in ("sayi", "ondalik"):
                sonlar = ["son", "enb0", "topla", "enb", "enk"]
                if not z.sayac and any(d.agac == ("ad", "v") for d in z.degerler["sayi"]):
                    sonlar += ["f-enb0", "f-enb"]
                isler.append((z, self.htip, sonlar))
            elif self.htip == "mantik":
                isler.append((z, "sayi", ["sifir", "denge"]))
            elif self.htip == "metin":
                isler.append((z, "metin", ["son"]))
            elif self.htip == "liste":
                ic = {_tip(v) for _, y in self.g.ornekler for v in y}
                if len(ic) == 1 and (t := ic.pop()) in ("sayi", "metin"):
                    isler.append((z, t, ["hepsi"]))
        for boy in range(3, self.azami + 1):
            en = min((b.boy for b in self.s.bulunan), default=99)
            if boy > en + 1 or self._bitti():
                break
            for z, tip, sonlar in isler:
                for j, a in enumerate(self._adaylar(z, tip, boy)):
                    if j % 512 == 0 and self._bitti():
                        break
                    self._dene(z, a, sonlar)
        self.s.bulunan = sorted((b for b in self.s.bulunan if b.boy <= self.azami), key=lambda b: b.boy)
        if self.s.bulunan:
            en = self.s.bulunan[0].boy
            self.s.zayif = len({yan for boy, yan, _ in self.yakin if boy <= en}) * 5 >= self.n * 2
            yakin = sorted((y for y in self.yakin if y[0] <= en + 1), key=lambda y: y[0])[:20]
            self.s.yakinlar = [yaz() for _, _, yaz in yakin]
        return self.s

    def _bitti(self) -> bool:
        return time.perf_counter() > self.bitis or self.s.deneme > EN_COK_DENEME


def _bitir(x: str, iz: list[Any], t: Any, girdi: Any) -> Any:
    if x == "son":
        return t
    if x == "sifir":
        return t == 0
    if x == "hepsi":
        return iz
    if x == "topla":
        return sum(iz)
    if x == "denge":
        return t == 0 and min(iz, default=0) >= 0
    if x[0] == "f":
        iz = [a - b for a, b in zip(girdi, iz, strict=True)]
        x = x[2:]
    if x == "enb0":
        return max(0, max(iz, default=0))
    return max(iz, default=0) if x == "enb" else min(iz, default=0)


def adim_ara(g: Gorev, ters: dict[str, str]) -> DerinSonuc:
    """``derin_ara`` ile aynı sonuç biçimi. ``ters``: kavram → eylem kimliği."""
    gerek = ("dondur", "ata", "dongu", "eger", "topla", "cikar", "carp", "kucuk", "esit", "indeks", "uzunluk")
    if len(g.ornekler) < 4 or any(k not in ters for k in gerek):
        return DerinSonuc()
    return _AdimAra(g, ters).kos()
