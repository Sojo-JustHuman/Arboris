"""İçi görünmeyen bir fonksiyonun girdisine ne yaptığını izler.

Sayılar "casus" ile değiştirilir: sayı gibi davranır, kendisine yapılan her işlemi not alır.
gozle() dilin hazır fonksiyonlarında da herhangi bir Python fonksiyonunda da çalışır.

Her değerin yeri de yazılır, böylece sonucun hangi işlemlerden çıktığı izlenebilir:
    ("girdi", i)        i. girdinin kendisi
    ("eleman", i, j)    i. girdideki listenin j. elemanı
    ("dokunuş", k)      k. dokunuşun sonucu
    ("parça", k, j)     k. dokunuşun verdiği listenin j. elemanı
    None                izi olmayan değer (sabit ya da izi kaybolmuş)

ic=True ile fonksiyon ayrı bir yere kopyalanır ve oradaki hazır çağrılar (len, sorted, str...) ile
metin işlemleri (upper, split, dilimleme...) de not alınır. Kopyanın kodu okunmaz, yalnız çalıştırılır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: arb.degerler
    Kullananlar: arb.yol, kod.gozlem
"""
import builtins
import operator
import types

from .degerler import sayi_mi

EN_COK_DOKUNUS = 5000


class CokDokunus(Exception):
    """Fonksiyon izlenemeyecek kadar çok iş yaptı."""


class Casus:
    __slots__ = ("deger", "yer", "notlar")

    def __init__(self, deger, yer, notlar):
        self.deger = deger
        self.yer = yer
        self.notlar = notlar

    def __hash__(self):
        return hash(self.deger)

    def __repr__(self):
        return repr(self.deger)

    def __format__(self, bicim):
        return format(self.deger, bicim)

    def __divmod__(self, oteki):
        return self // oteki, self % oteki

    def __rdivmod__(self, oteki):
        return oteki // self, oteki % self

    def _cevir(self, islem, ad):
        """Python düz sayı ister; değer verilir ama izi burada kaybolur."""
        _not(self.notlar, {"islem": ad, "sol": self.deger, "sol_yer": self.yer})
        return islem(self.deger)

    def __index__(self):
        return self._cevir(operator.index, "düz sayı")

    def __int__(self):
        return self._cevir(int, "düz sayı")

    def __float__(self):
        return self._cevir(float, "düz sayı")

    def __round__(self, basamak=None):
        return self._cevir(lambda x: round(x, basamak), "yuvarla")

    def __bool__(self):
        return bool(self != 0)


def ham(x):
    """Casusları çıkarıp düz değeri verir."""
    if isinstance(x, Casus):
        return x.deger
    if type(x) is CasusMetin:
        return str.__str__(x)
    if type(x) is slice:
        return slice(ham(x.start), ham(x.stop), ham(x.step))
    if type(x) is tuple:
        return tuple(map(ham, x))
    if type(x) in (list, CasusListe):
        return [ham(y) for y in list.__iter__(x)]
    if type(x) is dict:
        return {ham(k): ham(v) for k, v in x.items()}
    if type(x) in (set, frozenset):
        return type(x)(map(ham, x))
    return x


def yer(x):
    if isinstance(x, (Casus, CasusMetin)):
        return x.yer
    if type(x) is CasusListe and x.yer is not None:
        return x.yer
    if type(x) is tuple:
        return [yer(y) for y in x]
    if type(x) in (list, CasusListe):
        return [yer(y) for y in list.__iter__(x)]
    return None


def _not(notlar, n):
    if len(notlar) >= EN_COK_DOKUNUS:
        raise CokDokunus
    notlar.append(n)


def _ikili(metot, islec, islem, ters=False):
    def dokun(self, oteki):
        if not isinstance(oteki, Casus) and not (type(oteki) in (int, float, bool)):
            return NotImplemented
        a, b = (oteki, self) if ters else (self, oteki)
        sonuc = islem(ham(a), ham(b))
        _not(self.notlar, {"islem": islec, "sol": ham(a), "sag": ham(b), "sonuc": sonuc,
                           "sol_yer": yer(a), "sag_yer": yer(b)})
        if type(sonuc) is bool:  # karşılaştırmanın sonucu Python'a gerçek doğru/yanlış olarak döner
            return sonuc
        return Casus(sonuc, ("dokunuş", len(self.notlar) - 1), self.notlar)
    setattr(Casus, metot, dokun)


def _tekli(metot, ad, islem):
    def dokun(self):
        sonuc = islem(self.deger)
        _not(self.notlar, {"islem": ad, "sol": self.deger, "sonuc": sonuc, "sol_yer": self.yer})
        return Casus(sonuc, ("dokunuş", len(self.notlar) - 1), self.notlar)
    setattr(Casus, metot, dokun)


for _ad, _islec in (("lt", "<"), ("gt", ">"), ("le", "<="), ("ge", ">="), ("eq", "=="), ("ne", "!=")):
    _ikili(f"__{_ad}__", _islec, getattr(operator, _ad))
for _ad, _islec in (("add", "+"), ("sub", "-"), ("mul", "*"), ("truediv", "/"), ("floordiv", "//"),
                    ("mod", "%"), ("pow", "**"), ("and", "&"), ("or", "|"), ("xor", "^"),
                    ("lshift", "<<"), ("rshift", ">>")):
    _ikili(f"__{_ad}__", _islec, getattr(operator, _ad, None) or getattr(operator, _ad + "_"))
    _ikili(f"__r{_ad}__", _islec, getattr(operator, _ad, None) or getattr(operator, _ad + "_"), ters=True)
_tekli("__neg__", "eksi", operator.neg)
_tekli("__abs__", "mutlak", abs)
_tekli("__invert__", "bit tersi", operator.invert)


def _sar(x, notlar, y):
    """Bir dokunuşun sonucunu, yeri y olan casusa çevirir."""
    if sayi_mi(x):
        return Casus(x, y, notlar)
    if type(x) is str:
        return CasusMetin(x, y, notlar)
    if type(x) in (list, tuple):
        ogeler = [_sar(z, notlar, ("parça", y[1], j)) for j, z in enumerate(x)]
        return CasusListe(ogeler, None, notlar, y) if type(x) is list else tuple(ogeler)
    return x


def _cagri(notlar, ad, islem, girdiler):
    """islem'i düz değerlerle çalıştırır ve tek bir dokunuş olarak yazar."""
    duz = [ham(g) for g in girdiler]
    yerler = [yer(g) for g in girdiler]
    sonuc = islem(*duz)
    _not(notlar, {"islem": "çağrı", "ad": ad, "girdiler": duz, "yerler": yerler, "sonuc": ham(sonuc)})
    return _sar(sonuc, notlar, ("dokunuş", len(notlar) - 1))


def _dilim_ya_da_al(x, i):
    if type(i) is slice:
        return _cagri(x.notlar, "dilim", lambda a, b, c, d: a[b:c:d], [x, i.start, i.stop, i.step])
    return _cagri(x.notlar, "al", lambda a, b: a[b], [x, i])


class CasusMetin(str):
    """Metin gibi davranır; kendisine uygulanan işlemleri not alır."""

    def __new__(cls, deger, yer, notlar):
        x = super().__new__(cls, deger)
        x.yer = yer
        x.notlar = notlar
        return x

    __hash__ = str.__hash__

    def __iter__(self):
        if self.yer is None or self.yer[0] != "girdi":
            return super().__iter__()
        return iter([CasusMetin(x, ("eleman", self.yer[1], j), self.notlar) for j, x in enumerate(str.__iter__(self))])

    def __getitem__(self, i):
        return _dilim_ya_da_al(self, i)

    def __contains__(self, oteki):
        return _cagri(self.notlar, "içinde", lambda a, b: b in a, [self, oteki])

    def __bool__(self):
        return _cagri(self.notlar, "bool", bool, [self])


def _metin_ikili(metot, islec, islem, ters=False):
    def dokun(self, oteki):
        if not isinstance(oteki, str):
            return NotImplemented
        a, b = (oteki, self) if ters else (self, oteki)
        sonuc = islem(ham(a), ham(b))
        _not(self.notlar, {"islem": islec, "sol": ham(a), "sag": ham(b), "sonuc": sonuc,
                           "sol_yer": yer(a), "sag_yer": yer(b)})
        return _sar(sonuc, self.notlar, ("dokunuş", len(self.notlar) - 1))
    setattr(CasusMetin, metot, dokun)


for _ad, _islec in (("lt", "<"), ("gt", ">"), ("le", "<="), ("ge", ">="), ("eq", "=="), ("ne", "!="), ("add", "+")):
    _metin_ikili(f"__{_ad}__", _islec, getattr(operator, _ad))
_metin_ikili("__radd__", "+", operator.add, ters=True)


def _metin_metodu(ad):
    islem = getattr(str, ad)

    def metot(self, *girdiler, **adli):
        if adli:  # adlı girdi (maxsplit=1) sıradaki yerine konur
            girdiler = (*girdiler, *adli.values()) if ad in ("split", "rsplit") and "sep" not in adli and girdiler \
                else girdiler
            if ad not in ("split", "rsplit") or len(girdiler) != 2:
                return islem(ham(self), *map(ham, girdiler), **adli)
        return _cagri(self.notlar, "." + ad, islem, [self, *girdiler])
    setattr(CasusMetin, ad, metot)


for _ad in dir(str):
    if not _ad.startswith("_") and _ad not in ("maketrans", "format", "format_map"):
        _metin_metodu(_ad)


class CasusListe(list):
    """Gezildiğini ve uzunluğuna bakıldığını not alan liste. y: bütün listenin yeri (değişince silinir)."""

    def __init__(self, ogeler, i, notlar, y=None):
        super().__init__(Casus(x, ("eleman", i, j), notlar) if sayi_mi(x) else x for j, x in enumerate(ogeler))
        self.notlar = notlar
        self.yer = y

    def __iter__(self):
        if self.yer is None:
            _not(self.notlar, {"islem": "gez"})
        return super().__iter__()

    def __len__(self):
        _not(self.notlar, {"islem": "uzunluk"})
        return super().__len__()

    def __getitem__(self, i):
        if self.yer is None:
            return super().__getitem__(i)
        return _dilim_ya_da_al(self, i)

    def __add__(self, oteki):
        if self.yer is None or yer(oteki) is None or type(oteki) not in (list, CasusListe):
            return [*list.__iter__(self), *oteki]
        return _cagri(self.notlar, "birleştir", operator.add, [self, oteki])

    def __bool__(self):
        if self.yer is None:
            return len(self) > 0
        return _cagri(self.notlar, "bool", bool, [self])


def _liste_sorusu(metot, ad, islem):
    def sor(self, *girdiler):
        if self.yer is None or not all(yer(g) or type(g) in (int, float, str, bool, list) for g in girdiler):
            return getattr(list, metot)(self, *girdiler)
        if metot in ("__eq__", "__ne__"):
            sol, sag = ham(self), ham(girdiler[0])
            _not(self.notlar, {"islem": ad, "sol": sol, "sag": sag, "sonuc": islem(sol, sag),
                               "sol_yer": yer(self), "sag_yer": yer(girdiler[0])})
            return islem(sol, sag)
        return _cagri(self.notlar, ad, islem, [self, *girdiler])
    setattr(CasusListe, metot, sor)


for _metot, _ad, _islem in (("count", ".count", list.count), ("index", ".index", list.index),
                            ("__eq__", "==", operator.eq), ("__ne__", "!=", operator.ne),
                            ("__contains__", "içinde", lambda a, b: b in a)):
    _liste_sorusu(_metot, _ad, _islem)


def _degistiren(ad):
    islem = getattr(list, ad)

    def metot(self, *girdiler, **adli):
        self.yer = None  # artık girdideki liste değil; elemanlarının yeri durur
        return islem(self, *girdiler, **adli)
    setattr(CasusListe, ad, metot)


for _ad in ("append", "extend", "insert", "pop", "remove", "reverse", "sort", "clear", "__setitem__", "__delitem__",
            "__iadd__", "__imul__"):
    _degistiren(_ad)

GORUNEN_HAZIRLAR = ("len", "sorted", "sum", "min", "max", "str", "int", "float", "round", "ord", "chr", "list", "tuple",
                    "any", "all")
CASUSLAR = (Casus, CasusMetin, CasusListe)


def _hazir(ad, notlar):
    asil = getattr(builtins, ad)

    def cagir(*girdiler, **adli):
        izli = any(isinstance(g, CASUSLAR) for g in girdiler)
        duz = all(isinstance(g, CASUSLAR) or type(g) in (int, float, str, bool, list, tuple) for g in girdiler)
        if adli or not izli or not duz:
            return asil(*girdiler, **adli)
        return _cagri(notlar, ad, asil, girdiler)
    return cagir


class _TurYerine(type):
    """isinstance(x, int) kopyada da çalışsın: tür adı hem çağrılır hem tür olarak sorulur."""

    def __instancecheck__(cls, x):
        return isinstance(ham(x), cls.asil)

    def __call__(cls, *girdiler, **adli):
        return cls.cagir(*girdiler, **adli)


def _kopyala(islev, notlar):
    """Aynı kodun, hazır çağrıları not alan kopyası. Python fonksiyonu değilse kendisi."""
    if type(islev) is not types.FunctionType:
        return islev
    yeni = {}
    for ad in GORUNEN_HAZIRLAR:
        cagir = _hazir(ad, notlar)
        asil = getattr(builtins, ad)
        yeni[ad] = _TurYerine(ad, (), {"asil": asil, "cagir": staticmethod(cagir)}) if isinstance(asil, type) else cagir
    ortam = {**islev.__globals__, **{ad: x for ad, x in yeni.items() if ad not in islev.__globals__}}
    kopya = types.FunctionType(islev.__code__, ortam, islev.__name__, islev.__defaults__, islev.__closure__)
    kopya.__kwdefaults__ = islev.__kwdefaults__
    return kopya


def gozle(islev, degerler, ic=False):
    """islev'i izlenen girdilerle çalıştırır. Girdiler değişmez; islev'in hatası olduğu gibi yükselir."""
    notlar = []

    def sar(x, i):
        if type(x) is list:
            if ic:
                x = [CasusMetin(y, ("eleman", i, j), notlar) if type(y) is str else y for j, y in enumerate(x)]
            return CasusListe(x, i, notlar, ("girdi", i) if ic else None)
        if type(x) is str and ic:
            return CasusMetin(x, ("girdi", i), notlar)
        return Casus(x, ("girdi", i), notlar) if sayi_mi(x) else x
    girdiler = [sar(x, i) for i, x in enumerate(degerler)]
    cikti = (_kopyala(islev, notlar) if ic else islev)(*girdiler)
    return {"girdiler": list(degerler), "sonuc": ham(cikti), "sonuc_yer": yer(cikti), "dokunuslar": notlar}
