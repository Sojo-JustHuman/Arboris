"""Kod haritası: Arboris kendi kodunu okur; hangi parça ne yapar, kimi kullanır, kim onu kullanır, kim sınar.

``dal.harita`` dosyaları birbirine bağlar; burası fonksiyonları, metotları ve sınıfları. Kod çalıştırılmaz, okunur.
Bir bağlantı üç kanıttan biriyle durur:

* **kesin**: adın nereye gittiği içe aktarmalardan, tanımlardan ve yazılı tiplerden izlenebildi.
* **olası**: ``x.ad()`` yazıyor, ``x``'in türü izlenemedi; o adda metodu olan sınıflar aday sayılır.
* **görüldü**: testler çalışırken gerçekten çağrıldı (``kod.cagri_izi``); kodda izlenemese de doğrudur.

Haritada görünmeyen bağlantı "yok" demek değildir: ``getattr`` gibi yollar yalnız çalışırken belli olur. Bu yüzden
cevap "kullanan bulunamadı" der, "kullanan yok" demez.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: kod.cagri_izi
    Kullananlar: kod.kod_haritasi_cevap
"""

from __future__ import annotations

import ast
import builtins
import json
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

from dal.kod.cagri_izi import KOK, modul_adi

KESIN, OLASI, GORULDU = "kesin", "olası", "görüldü"
_TEK = frozenset({"Optional", "Final", "ClassVar", "Annotated", "Required", "NotRequired"})
_SOZLUK = frozenset({"dict", "Mapping", "MutableMapping", "defaultdict", "OrderedDict", "Counter"})
_SIRA = frozenset({"list", "List", "Sequence", "Iterable", "Iterator", "Collection", "set", "frozenset", "deque",
                   "Generator", "MutableSequence"})
_AYNI = frozenset({"sorted", "list", "reversed", "set", "frozenset", "iter", "filter"})  # içindekini değiştirmeyenler
_HAZIR_METOT = frozenset(ad for t in (str, bytes, list, dict, set, int, float, tuple) for ad in dir(t))
_YAPICI = ("__init__", "__post_init__", "__new__")


@dataclass(frozen=True, slots=True)
class Parca:
    """Haritadaki bir parça: fonksiyon, metot, sınıf ya da dosyanın kendisi."""

    kimlik: str
    tur: str  # "fonksiyon" | "sınıf" | "dosya"
    dosya: str
    bas: int
    son: int
    imza: str
    aciklama: str

    @property
    def test(self) -> bool:
        return self.kimlik.startswith("tests")


@dataclass(frozen=True, slots=True)
class Bag:
    """``kimden`` parçası ``satir`` satırında ``kime`` parçasını kullanıyor."""

    kimden: str
    kime: str
    satir: int
    kanit: str


@dataclass(frozen=True, slots=True)
class Tip:
    """Bir değerin izlenebilen türü: hangi sınıflar olabilir, içinde ne taşır."""

    siniflar: tuple[str, ...] = ()
    icinde: Tip | None = None  # listede eleman, sözlükte anahtar
    deger: Tip | None = None  # sözlükte değer
    uyeler: tuple[Tip | None, ...] = ()  # demette sıradakiler
    belli: bool = False  # Arboris sınıfı değil ama bilinen bir tür (str, Path…): adı benzeyene bağlanmaz


@dataclass(frozen=True, slots=True)
class Varlik:
    """Bir adın gösterdiği şey."""

    tur: str  # "modül" | "parça" | "sınıf" | "nesne" | "dış"
    ad: str = ""
    tip: Tip | None = None


DIS = Varlik("dış")
BELLI = Tip(belli=True)


@dataclass
class _Modul:
    ad: str
    dosya: str
    agac: ast.Module
    paket: str
    adlar: dict[str, Varlik] = field(default_factory=dict)


@dataclass
class _Sinif:
    kimlik: str
    dugum: ast.ClassDef
    modul: _Modul
    metotlar: dict[str, str] = field(default_factory=dict)
    alanlar: dict[str, Tip | None] = field(default_factory=dict)
    ustler: list[str] = field(default_factory=list)


_Fonk = ast.FunctionDef | ast.AsyncFunctionDef


@dataclass
class _Islev:
    kimlik: str
    dugum: _Fonk
    modul: _Modul
    sinif: str | None
    dis: _Islev | None
    adlar: dict[str, Varlik] = field(default_factory=dict)


def _birlestir(a: Tip | None, b: Tip | None) -> Tip | None:
    if a is None or b is None or a == b:
        return a or b
    return Tip(tuple(dict.fromkeys((*a.siniflar, *b.siniflar))), _birlestir(a.icinde, b.icinde),
               _birlestir(a.deger, b.deger), a.uyeler or b.uyeler, a.belli or b.belli)


def _bas(d: _Fonk | ast.ClassDef) -> int:
    return min([d.lineno, *(s.lineno for s in d.decorator_list)])


def _govde(d: ast.AST) -> Iterator[ast.AST]:
    """Parçanın kendi gövdesi: içindeki fonksiyon ve sınıfların gövdesine girmez."""
    yigin = list(ast.iter_child_nodes(d))
    while yigin:
        x = yigin.pop()
        if isinstance(x, _Fonk):  # süsler, varsayılan değerler ve tipler dıştaki parçaya aittir
            yigin.extend([*x.decorator_list, *x.args.defaults, *(k for k in x.args.kw_defaults if k)])
            continue
        if isinstance(x, ast.ClassDef):
            yigin.extend([*x.decorator_list, *x.bases])
            continue
        yield x
        yigin.extend(ast.iter_child_nodes(x))


class KodHaritasi:
    """Bir projenin parçaları ve aralarındaki bağlantılar."""

    def __init__(self) -> None:
        self.parcalar: dict[str, Parca] = {}
        self.baglar: list[Bag] = []
        self.testler: dict[str, list[str]] = {}  # gözlemden: test → çalıştırdığı parçalar
        self._ileri: dict[str, list[Bag]] = {}
        self._geri: dict[str, list[Bag]] = {}
        self._sinayan: dict[str, list[str]] = {}

    def bagla(self, baglar: Iterable[Bag]) -> None:
        """Bağlantıları ekler; aynı ikili için en güçlü kanıt öne geçer, zayıfı saklanmaz."""
        guc = {KESIN: 2, GORULDU: 2, OLASI: 1}
        hepsi = {(b.kimden, b.kime, b.satir, b.kanit): b for b in (*self.baglar, *baglar)}
        en: dict[tuple[str, str], int] = {}
        for b in hepsi.values():
            en[b.kimden, b.kime] = max(en.get((b.kimden, b.kime), 0), guc[b.kanit])
        self.baglar = sorted((b for b in hepsi.values() if guc[b.kanit] == en[b.kimden, b.kime]),
                             key=lambda b: (b.kimden, b.satir, b.kime, b.kanit))
        self._ileri, self._geri = {}, {}
        for b in self.baglar:
            self._ileri.setdefault(b.kimden, []).append(b)
            self._geri.setdefault(b.kime, []).append(b)

    def kullandiklari(self, kimlik: str) -> list[Bag]:
        return self._ileri.get(kimlik, [])

    def kullananlar(self, kimlik: str) -> list[Bag]:
        return self._geri.get(kimlik, [])

    def sinayanlar(self, kimlik: str) -> list[str]:
        """Bu parçayı çalıştırdığı görülen testler (``gozlem_ekle`` sonrası)."""
        if not self._sinayan:
            for t, liste in self.testler.items():
                for k in liste:
                    self._sinayan.setdefault(k, []).append(t)
        return self._sinayan.get(kimlik, [])

    def etkilenenler(self, kimlik: str) -> set[str]:
        """Bu parça değişirse dolaylı olarak etkilenebilecek parçalar (testler hariç)."""
        gorulen: set[str] = set()
        yigin = [kimlik]
        while yigin:
            for b in self.kullananlar(yigin.pop()):
                if b.kimden not in gorulen and not b.kimden.startswith("tests"):
                    gorulen.add(b.kimden)
                    yigin.append(b.kimden)
        return gorulen - {kimlik}

    def bul(self, ad: str) -> list[Parca]:
        """Tam kimlik, ``Sınıf.metot`` ya da yalnız ad. Birden çok uyan varsa hepsi döner."""
        if ad in self.parcalar:
            return [self.parcalar[ad]]
        if f"dal.{ad}" in self.parcalar:
            return [self.parcalar[f"dal.{ad}"]]
        uyan = [p for k, p in self.parcalar.items()
                if p.tur != "dosya" and f".{k.partition(':')[2]}".endswith(f".{ad}")]
        return [p for p in uyan if not p.test] or uyan

    def gozlem_ekle(self, *yollar: Path) -> int:
        """Çağrı izlerini ekler; eklenen bağlantı sayısını verir. Kodda artık olmayan parçalar atlanır."""
        yeni: set[Bag] = set()
        for yol in yollar:
            d = json.loads(yol.read_text(encoding="utf-8"))
            adlar = d["adlar"]
            for a, satir, b, _ in d["cagrilar"]:
                if adlar[a] in self.parcalar and adlar[b] in self.parcalar and adlar[a] != adlar[b]:
                    yeni.add(Bag(adlar[a], adlar[b], satir, GORULDU))
            for t, liste in d["testler"].items():
                self.testler[t] = [adlar[i] for i in liste if adlar[i] in self.parcalar]
        self._sinayan = {}
        self.bagla(yeni)
        return len(yeni)


class _Okuyucu:
    """Kaynak dosyalardan haritayı kurar."""

    def __init__(self, kok: Path) -> None:
        self.kok = kok
        self.moduller: dict[str, _Modul] = {}
        self.siniflar: dict[str, _Sinif] = {}
        self.islevler: dict[str, _Islev] = {}
        self.metot_adlari: dict[str, list[str]] = {}
        self.alt_siniflar: dict[str, list[str]] = {}
        self.h = KodHaritasi()
        self._donus: dict[str, Tip | None] = {}
        self._tablolar: dict[str, dict[str, list[str]]] = {}

    # --- 1. tanımlar ---------------------------------------------------------------------------------

    def oku(self) -> KodHaritasi:
        for klasor in (self.kok / "src" / "dal", self.kok / "tests"):
            for yol in sorted(klasor.rglob("*.py")):
                ad = modul_adi(yol, self.kok)
                if ad is not None:
                    self._modul(ad, yol)
        for m in self.moduller.values():
            self._tanimlar(m, m.agac.body, "", None, None)
        for m in self.moduller.values():
            self._ice_aktar(m, _govde(m.agac), m.adlar)
        for s in self.siniflar.values():
            for u in s.dugum.bases:
                v = self._varlik(u.value if isinstance(u, ast.Subscript) else u, s.modul, None)
                if v is not None and v.tur == "sınıf":
                    s.ustler.append(v.ad)
                    self.alt_siniflar.setdefault(v.ad, []).append(s.kimlik)
        self._sozlesmeler()
        for _ in range(2):  # bir dosyanın adları ötekinin tiplerine bağlı olabilir
            self._donus.clear()
            for m in self.moduller.values():
                self._atamalar(m.agac, m, None, m.adlar)
            for s in self.siniflar.values():
                self._alanlar(s)
            for f in self.islevler.values():
                self._yerel(f)
        self.h.bagla(self._baglar())
        return self.h

    def _sozlesmeler(self) -> None:
        """``Protocol``: metotlarının hepsini yazan her sınıf, adını anmadan da onun yerine geçebilir."""
        for k, s in self.siniflar.items():
            istenen = {ad for ad in s.metotlar if ad != "__init__"}
            if not istenen or not any(_ad(b.value if isinstance(b, ast.Subscript) else b).endswith("Protocol") for b in s.dugum.bases):
                continue
            for k2 in self.siniflar:
                if k2 != k and k not in self._soy(k2) and all(self._metot(k2, ad) is not None for ad in istenen):
                    self.alt_siniflar.setdefault(k, []).append(k2)

    def _modul(self, ad: str, yol: Path) -> None:
        kaynak = yol.read_text(encoding="utf-8")
        agac = ast.parse(kaynak)
        dosya = yol.relative_to(self.kok).as_posix()
        self.moduller[ad] = _Modul(ad, dosya, agac, ad if yol.name == "__init__.py" else ad.rpartition(".")[0])
        self.h.parcalar[f"{ad}:"] = Parca(f"{ad}:", "dosya", dosya, 1, kaynak.count("\n") + 1, "", _ilk_satir(agac))

    def _tanimlar(self, m: _Modul, govde: Iterable[ast.AST], onek: str, sinif: str | None, dis: _Islev | None) -> None:
        for d in govde:
            if isinstance(d, _Fonk):
                k = f"{m.ad}:{onek}{d.name}"
                if k in self.islevler and any(_ad(s).endswith((".setter", "overload")) for s in d.decorator_list):
                    continue
                f = _Islev(k, d, m, sinif, dis)
                self.islevler[k] = f
                self._parca(k, "fonksiyon", m, d)
                if sinif is not None:
                    self.siniflar[sinif].metotlar[d.name] = k
                    self.metot_adlari.setdefault(d.name, []).append(k)
                else:
                    (dis.adlar if dis is not None else m.adlar)[d.name] = Varlik("parça", k)
                self._tanimlar(m, d.body, f"{onek}{d.name}.", None, f)
            elif isinstance(d, ast.ClassDef):
                k = f"{m.ad}:{onek}{d.name}"
                self.siniflar[k] = _Sinif(k, d, m)
                self._parca(k, "sınıf", m, d)
                (dis.adlar if dis is not None else m.adlar)[d.name] = Varlik("sınıf", k)
                self._tanimlar(m, d.body, f"{onek}{d.name}.", k, None)
            elif isinstance(d, ast.If | ast.Try | ast.With | ast.For | ast.While | ast.ExceptHandler):
                self._tanimlar(m, ast.iter_child_nodes(d), onek, sinif, dis)

    def _parca(self, k: str, tur: str, m: _Modul, d: _Fonk | ast.ClassDef) -> None:
        if isinstance(d, ast.ClassDef):
            imza = f"class {d.name}({', '.join(ast.unparse(b) for b in d.bases)})" if d.bases else f"class {d.name}"
        else:
            imza = f"{d.name}({ast.unparse(d.args)})" + (f" -> {ast.unparse(d.returns)}" if d.returns else "")
        self.h.parcalar[k] = Parca(k, tur, m.dosya, _bas(d), d.end_lineno or d.lineno, imza, _ilk_satir(d))

    def _ice_aktar(self, m: _Modul, dugumler: Iterable[ast.AST], adlar: dict[str, Varlik]) -> None:
        for d in dugumler:
            if isinstance(d, ast.Import):
                for a in d.names:
                    tam = a.name if a.asname else a.name.partition(".")[0]
                    adlar.setdefault(a.asname or tam, Varlik("modül", tam) if tam in self.moduller else DIS)
            elif isinstance(d, ast.ImportFrom):
                taban = d.module or ""
                if d.level:
                    ust = m.paket.rsplit(".", d.level - 1)[0] if d.level > 1 else m.paket
                    taban = f"{ust}.{d.module}" if d.module else ust
                for a in d.names:
                    adlar[a.asname or a.name] = Varlik("aktarılan", f"{taban}:{a.name}")

    # --- 2. adlar ve tipler --------------------------------------------------------------------------

    def _ac(self, v: Varlik | None, derinlik: int = 0) -> Varlik | None:
        """``from a import b`` zincirini tanıma kadar izler."""
        if v is None or v.tur != "aktarılan":
            return v
        taban, _, ad = v.ad.partition(":")
        if f"{taban}.{ad}" in self.moduller and (taban not in self.moduller or ad not in self.moduller[taban].adlar):
            return Varlik("modül", f"{taban}.{ad}")
        if taban not in self.moduller or derinlik > 8:
            return DIS
        return self._ac(self.moduller[taban].adlar.get(ad), derinlik + 1)

    def _ad_bul(self, ad: str, m: _Modul, f: _Islev | None) -> Varlik | None:
        while f is not None:
            if ad in f.adlar:
                return self._ac(f.adlar[ad])
            f = f.dis
        if ad in m.adlar:
            return self._ac(m.adlar[ad])
        return DIS if hasattr(builtins, ad) else None

    def _soy(self, k: str) -> list[str]:
        out: list[str] = []
        yigin = [k]
        while yigin:
            x = yigin.pop(0)
            if x not in out:
                out.append(x)
                yigin.extend(self.siniflar[x].ustler)
        return out

    def _metot(self, sinif: str, ad: str) -> str | None:
        return next((self.siniflar[s].metotlar[ad] for s in self._soy(sinif) if ad in self.siniflar[s].metotlar), None)

    def _yazili_tip(self, d: ast.AST | None, m: _Modul, f: _Islev | None) -> Tip | None:
        """Kodda yazan tip (``list[Gorev] | None``) → ``Tip``."""
        if d is None:
            return None
        if isinstance(d, ast.Constant):
            if not isinstance(d.value, str):
                return None
            try:
                return self._yazili_tip(ast.parse(d.value, mode="eval").body, m, f)
            except SyntaxError:
                return None
        if isinstance(d, ast.BinOp):
            return _birlestir(self._yazili_tip(d.left, m, f), self._yazili_tip(d.right, m, f))
        if isinstance(d, ast.Subscript):
            ad = _ad(d.value).rpartition(".")[2]
            ic = list(d.slice.elts) if isinstance(d.slice, ast.Tuple) else [d.slice]
            t = [self._yazili_tip(x, m, f) for x in ic]
            if ad in _TEK:
                return t[0]
            if ad in ("Union", "Literal"):
                return t[0] if len(t) == 1 else _birlestir(t[0], t[1])
            if ad in _SOZLUK:
                return Tip(icinde=t[0], deger=t[1] if len(t) > 1 else None, belli=True)
            if ad in _SIRA:
                return Tip(icinde=t[0], belli=True)
            if ad == "tuple":
                if len(ic) == 2 and isinstance(ic[1], ast.Constant) and ic[1].value is Ellipsis:
                    return Tip(icinde=t[0], belli=True)
                return Tip(uyeler=tuple(t), belli=True)
            return self._yazili_tip(d.value, m, f)
        v = self._varlik(d, m, f)
        if v is None or _ad(d) in ("Any", "object"):
            return None
        if v.tur == "nesne":  # tip takma adı: Adimlar = tuple[Adim, ...]
            return v.tip
        return Tip((v.ad,)) if v.tur == "sınıf" else BELLI if v.tur == "dış" else None

    def _varlik(self, d: ast.AST, m: _Modul, f: _Islev | None) -> Varlik | None:
        """İfadenin gösterdiği şey; izlenemiyorsa ``None``."""
        if isinstance(d, ast.Name):
            return self._ad_bul(d.id, m, f)
        if isinstance(d, ast.Attribute):
            s = self._varlik(d.value, m, f)
            if s is not None and s.tur == "modül":
                alt = f"{s.ad}.{d.attr}"
                return self._ac(self.moduller[s.ad].adlar.get(d.attr)) or (Varlik("modül", alt) if alt in self.moduller else None)
            if s is not None and s.tur == "dış":
                return DIS
            siniflar = (s.ad,) if s is not None and s.tur == "sınıf" else ()
            t = s.tip if s is not None and s.tur == "nesne" else self._tip(d.value, m, f) if s is None else None
            for k in siniflar or (t.siniflar if t is not None else ()):
                metot = self._metot(k, d.attr)
                if metot is not None:
                    if any(_ad(x).endswith("property") for x in self.islevler[metot].dugum.decorator_list):
                        return Varlik("nesne", metot, self._donen(metot))
                    return Varlik("parça", metot)
                for u in self._soy(k):
                    if self.siniflar[u].alanlar.get(d.attr) is not None:
                        return Varlik("nesne", "", self.siniflar[u].alanlar[d.attr])
            return DIS if t is not None and t.belli and not t.siniflar else None
        t = self._tip(d, m, f)
        return Varlik("nesne", "", t) if t is not None else None

    def _donen(self, kimlik: str) -> Tip | None:
        """Bir fonksiyonun döndürdüğü tür: yazılı tipten; tip yazılmamışsa ``return`` ifadelerinden."""
        if kimlik not in self._donus:
            f = self.islevler[kimlik]
            self._donus[kimlik] = None  # kendini çağıran fonksiyon burada durur
            if f.dugum.returns is not None:
                self._donus[kimlik] = self._yazili_tip(f.dugum.returns, f.modul, f)
            else:
                t: Tip | None = None
                for x in _govde(f.dugum):
                    if isinstance(x, ast.Return):
                        t = _birlestir(t, self._tip(x.value, f.modul, f))
                self._donus[kimlik] = t
        return self._donus[kimlik]

    def _tip(self, d: ast.AST | None, m: _Modul, f: _Islev | None) -> Tip | None:
        """Bir ifadenin değerinin türü."""
        if isinstance(d, ast.Name | ast.Attribute):
            v = self._varlik(d, m, f)
            return v.tip if v is not None and v.tur == "nesne" else None
        if isinstance(d, ast.Call):
            return self._cagri_tipi(d, m, f)
        if isinstance(d, ast.Constant | ast.JoinedStr | ast.Compare):
            return None if isinstance(d, ast.Constant) and d.value is None else BELLI
        if isinstance(d, ast.BoolOp):
            t: Tip | None = None
            for x in d.values:
                t = _birlestir(t, self._tip(x, m, f))
            return t
        if isinstance(d, ast.IfExp):
            return _birlestir(self._tip(d.body, m, f), self._tip(d.orelse, m, f))
        if isinstance(d, ast.NamedExpr | ast.Await | ast.Starred):
            return self._tip(d.value, m, f)
        if isinstance(d, ast.List | ast.Set) or (isinstance(d, ast.Tuple) and any(isinstance(x, ast.Starred) for x in d.elts)):
            e: Tip | None = None
            for x in d.elts:
                e = _birlestir(e, self._eleman(self._tip(x.value, m, f)) if isinstance(x, ast.Starred) else self._tip(x, m, f))
            return Tip(icinde=e, belli=True)
        if isinstance(d, ast.ListComp | ast.SetComp | ast.GeneratorExp):
            return Tip(icinde=self._tip(d.elt, m, f), belli=True)
        if isinstance(d, ast.Dict):
            return Tip(icinde=BELLI, deger=self._tip(d.values[0], m, f) if d.values else None, belli=True)
        if isinstance(d, ast.DictComp):
            return Tip(icinde=self._tip(d.key, m, f), deger=self._tip(d.value, m, f), belli=True)
        if isinstance(d, ast.Tuple):
            return Tip(uyeler=tuple(self._tip(x, m, f) for x in d.elts), belli=True)
        if isinstance(d, ast.Subscript):
            t = self._tip(d.value, m, f)
            if t is None:
                return None
            if isinstance(d.slice, ast.Slice):
                return t
            if t.uyeler and isinstance(d.slice, ast.Constant) and isinstance(d.slice.value, int):
                return t.uyeler[d.slice.value] if -len(t.uyeler) <= d.slice.value < len(t.uyeler) else None
            if t.siniflar:
                g = self._metot(t.siniflar[0], "__getitem__")
                return self._donen(g) if g is not None else None
            return t.deger or t.icinde
        return None

    def _cagri_tipi(self, d: ast.Call, m: _Modul, f: _Islev | None) -> Tip | None:
        if isinstance(d.func, ast.Name) and d.args:
            ad = d.func.id
            if ad in _AYNI:
                return Tip(icinde=self._eleman(self._tip(d.args[-1 if ad == "filter" else 0], m, f)), belli=True)
            if ad in ("next", "max", "min"):
                return self._eleman(self._tip(d.args[0], m, f))
            if ad == "enumerate":
                return Tip(icinde=Tip(uyeler=(BELLI, self._eleman(self._tip(d.args[0], m, f))), belli=True), belli=True)
            if ad == "zip":
                return Tip(icinde=Tip(uyeler=tuple(self._eleman(self._tip(x, m, f)) for x in d.args), belli=True), belli=True)
            if ad == "replace":
                return self._tip(d.args[0], m, f)
        v = self._varlik(d.func, m, f)
        if v is not None and v.tur == "sınıf":
            return Tip((v.ad,))
        if v is not None and v.tur == "parça":
            t = self._donen(v.ad)
            if t is None and isinstance(d.func, ast.Attribute) and _ad(self.islevler[v.ad].dugum.returns) == "Self":
                return self._tip(d.func.value, m, f)
            return t
        if isinstance(d.func, ast.Attribute):
            t = self._tip(d.func.value, m, f)
            if t is not None and not t.siniflar:
                ad = d.func.attr
                if ad == "items":
                    return Tip(icinde=Tip(uyeler=(t.icinde, t.deger), belli=True), belli=True)
                if ad == "values":
                    return Tip(icinde=t.deger, belli=True)
                if ad in ("get", "setdefault", "pop", "popleft"):
                    return t.deger or t.icinde
                if ad in ("copy", "union", "keys", "difference", "intersection"):
                    return t
        return BELLI if v is not None and v.tur == "dış" and isinstance(d.func, ast.Name) else None

    def _eleman(self, t: Tip | None) -> Tip | None:
        if t is None:
            return None
        if t.siniflar:
            y = self._metot(t.siniflar[0], "__iter__")
            return self._eleman(self._donen(y)) if y is not None else None
        if t.uyeler:
            e: Tip | None = None
            for u in t.uyeler:
                e = _birlestir(e, u)
            return e
        return t.icinde

    # --- 3. atamalar ---------------------------------------------------------------------------------

    def _hedefe(self, hedef: ast.AST, t: Tip | None, adlar: dict[str, Varlik]) -> None:
        if isinstance(hedef, ast.Name):
            eski = adlar.get(hedef.id)
            if eski is not None and eski.tur != "nesne":
                return
            adlar[hedef.id] = Varlik("nesne", "", _birlestir(eski.tip if eski else None, t))
        elif isinstance(hedef, ast.Tuple | ast.List):
            for i, h in enumerate(hedef.elts):
                self._hedefe(h, (t.uyeler[i] if i < len(t.uyeler) else None) if t and t.uyeler else self._eleman(t), adlar)

    def _atamalar(self, kok: ast.AST, m: _Modul, f: _Islev | None, adlar: dict[str, Varlik]) -> None:
        for d in sorted((x for x in _govde(kok) if hasattr(x, "lineno") or isinstance(x, ast.comprehension)),
                        key=lambda x: getattr(x, "lineno", None) or x.target.lineno):  # type: ignore[attr-defined]
            if isinstance(d, ast.Assign):
                v = self._varlik(d.value, m, f) if isinstance(d.value, ast.Name | ast.Attribute) else None
                for h in d.targets:
                    if v is not None and v.tur in ("parça", "sınıf") and isinstance(h, ast.Name) and h.id not in adlar:
                        adlar[h.id] = v  # başka adla anma: oku = okuyucu.oku
                    elif isinstance(d.value, ast.Subscript | ast.BinOp) and m.adlar is adlar and isinstance(h, ast.Name):
                        self._hedefe(h, self._yazili_tip(d.value, m, f) or self._tip(d.value, m, f), adlar)
                    else:
                        self._hedefe(h, self._tip(d.value, m, f), adlar)
            elif isinstance(d, ast.AnnAssign):
                self._hedefe(d.target, self._yazili_tip(d.annotation, m, f), adlar)
            elif isinstance(d, ast.NamedExpr):
                self._hedefe(d.target, self._tip(d.value, m, f), adlar)
            elif isinstance(d, ast.For | ast.AsyncFor | ast.comprehension):
                self._hedefe(d.target, self._eleman(self._tip(d.iter, m, f)), adlar)
            elif isinstance(d, ast.With | ast.AsyncWith):
                for w in d.items:
                    if w.optional_vars is not None:
                        t = self._tip(w.context_expr, m, f)
                        g = self._metot(t.siniflar[0], "__enter__") if t is not None and t.siniflar else None
                        donen = self._donen(g) if g is not None else None
                        self._hedefe(w.optional_vars, donen or self._eleman(t) or t, adlar)

    def _yerel(self, f: _Islev) -> None:
        a = f.dugum.args
        hepsi = [*a.posonlyargs, *a.args, *a.kwonlyargs]
        ilk = hepsi[0].arg if hepsi and f.sinif is not None else None
        sabit = any(_ad(s) == "staticmethod" for s in f.dugum.decorator_list)
        for i, p in enumerate(hepsi):
            t = self._yazili_tip(p.annotation, f.modul, f.dis)
            if i == 0 and ilk is not None and f.sinif is not None and not sabit:
                t = Tip((f.sinif,))
            if t is None and f.modul.ad.startswith("tests"):  # test hazırlığı (fixture) adıyla gelir
                v = f.modul.adlar.get(p.arg)
                if v is None and "tests.conftest" in self.moduller:
                    v = self.moduller["tests.conftest"].adlar.get(p.arg)
                t = self._donen(v.ad) if v is not None and v.tur == "parça" else None
            sinifi = i == 0 and f.sinif is not None and any(_ad(s) == "classmethod" for s in f.dugum.decorator_list)
            f.adlar[p.arg] = Varlik("sınıf", f.sinif or "") if sinifi else Varlik("nesne", "", t)
        for y in (a.vararg, a.kwarg):
            if y is not None:
                f.adlar[y.arg] = Varlik("nesne", "", Tip(icinde=self._yazili_tip(y.annotation, f.modul, f.dis), belli=True))
        self._ice_aktar(f.modul, _govde(f.dugum), f.adlar)
        self._atamalar(f.dugum, f.modul, f, f.adlar)

    def _alanlar(self, s: _Sinif) -> None:
        for d in s.dugum.body:
            if isinstance(d, ast.AnnAssign) and isinstance(d.target, ast.Name):
                s.alanlar[d.target.id] = self._yazili_tip(d.annotation, s.modul, None)
        for k in s.metotlar.values():
            f = self.islevler[k]
            for x in _govde(f.dugum):
                hedefler = x.targets if isinstance(x, ast.Assign) else [x.target] if isinstance(x, ast.AnnAssign) else []
                for h in hedefler:
                    if isinstance(h, ast.Attribute) and isinstance(h.value, ast.Name) and h.value.id == "self":
                        t = (self._yazili_tip(x.annotation, s.modul, f) if isinstance(x, ast.AnnAssign)
                             else self._tip(x.value, s.modul, f) if isinstance(x, ast.Assign) else None)
                        s.alanlar[h.attr] = _birlestir(s.alanlar.get(h.attr), t)

    # --- 4. bağlantılar ------------------------------------------------------------------------------

    def _baglar(self) -> Iterator[Bag]:
        for m in self.moduller.values():
            yield from self._parca_baglari(f"{m.ad}:", m.agac, m, None)
        for s in self.siniflar.values():
            yield from self._parca_baglari(s.kimlik, s.dugum, s.modul, None)
        for f in self.islevler.values():
            yield from self._parca_baglari(f.kimlik, f.dugum, f.modul, f)
            if f.modul.ad.startswith("tests"):
                for p in f.dugum.args.args:
                    v = f.modul.adlar.get(p.arg) or self.moduller.get("tests.conftest", f.modul).adlar.get(p.arg)
                    if v is not None and v.tur == "parça" and v.ad != f.kimlik:
                        yield Bag(f.kimlik, v.ad, f.dugum.lineno, KESIN)

    def _parca_baglari(self, kim: str, kok: ast.AST, m: _Modul, f: _Islev | None) -> Iterator[Bag]:
        for d in _govde(kok):
            if isinstance(d, ast.Name) and isinstance(d.ctx, ast.Load):
                v = self._varlik(d, m, f)
                yield from self._hedef_baglari(kim, d.lineno, v)
                if f is not None and (v is None or v.tur == "nesne"):
                    yield from self._tablo_baglari(kim, d, m, f)
            elif isinstance(d, ast.Attribute):
                v = self._varlik(d, m, f)
                satir = d.end_lineno or d.lineno
                if v is not None:
                    yield from self._hedef_baglari(kim, satir, v)
                elif isinstance(d.ctx, ast.Load) and d.attr not in _HAZIR_METOT:
                    for k in self.metot_adlari.get(d.attr, ()):
                        if k != kim and (kim.startswith("tests") or not k.startswith("tests")):
                            yield Bag(kim, k, satir, OLASI)
            elif isinstance(d, ast.withitem):
                yield from self._gizli(kim, d.context_expr, ("__enter__", "__exit__"), m, f)
            elif isinstance(d, ast.For | ast.comprehension):
                yield from self._gizli(kim, d.iter, ("__iter__",), m, f)
            elif isinstance(d, ast.Subscript):
                yield from self._gizli(kim, d.value, ("__getitem__",) if isinstance(d.ctx, ast.Load) else ("__setitem__",), m, f)
            elif isinstance(d, ast.Compare):
                for islec, sag in zip(d.ops, d.comparators, strict=True):
                    if isinstance(islec, ast.In | ast.NotIn):
                        yield from self._gizli(kim, sag, ("__contains__",), m, f)
            elif isinstance(d, ast.Call) and isinstance(d.func, ast.Name) and d.func.id in ("len", "str", "repr", "bool") and d.args:
                yield from self._gizli(kim, d.args[0], (f"__{d.func.id}__",), m, f)
            elif isinstance(d, ast.Call):
                yield from self._gizli(kim, d.func, ("__call__",), m, f)

    def _tablo_baglari(self, kim: str, d: ast.Name, m: _Modul, f: _Islev) -> Iterator[Bag]:
        """``TABLO = {"son": _son}`` gibi bir tabloyu kullanan, içindeki fonksiyonları çağırıyor olabilir."""
        dis: _Islev | None = f
        while dis is not None:
            if d.id in dis.adlar and dis.adlar[d.id].tur != "aktarılan":
                return
            dis = dis.dis
        aktarilan = m.adlar.get(d.id)
        if aktarilan is not None and aktarilan.tur == "aktarılan":  # tablo başka dosyadan geliyor
            taban, _, ad = aktarilan.ad.partition(":")
            tablo = self._tablo(self.moduller[taban], ad) if taban in self.moduller else []
        else:
            tablo = self._tablo(m, d.id)
        for k in tablo:
            if k != kim:
                yield Bag(kim, k, d.lineno, OLASI)

    def _tablo(self, m: _Modul, ad: str) -> list[str]:
        """Dosyanın en dışında bir ada konmuş değerin içinde adı geçen fonksiyonlar."""
        if m.ad not in self._tablolar:
            tablo: dict[str, list[str]] = {}
            for x in m.agac.body:
                hedefler = x.targets if isinstance(x, ast.Assign) else [x.target] if isinstance(x, ast.AnnAssign) else []
                deger = x.value if isinstance(x, ast.Assign | ast.AnnAssign) else None
                adlar = [h.id for h in hedefler if isinstance(h, ast.Name)]
                if not adlar or deger is None:
                    continue
                for y in ast.walk(deger):
                    v = self._varlik(y, m, None) if isinstance(y, ast.Name | ast.Attribute) else None
                    if v is not None and v.tur == "parça":
                        for a in adlar:
                            tablo.setdefault(a, []).append(v.ad)
            self._tablolar[m.ad] = tablo
        return self._tablolar[m.ad].get(ad, [])

    def _gizli(self, kim: str, d: ast.expr, metotlar: tuple[str, ...], m: _Modul, f: _Islev | None) -> Iterator[Bag]:
        """Adı yazılmadan çalışan metotlar: ``with``, ``for``, ``x[...]``, ``len(x)``, ``x(...)``."""
        t = self._tip(d, m, f)
        for k in t.siniflar if t is not None else ():
            for ad in metotlar:
                metot = self._metot(k, ad)
                if metot is not None and metot != kim:
                    yield Bag(kim, metot, d.lineno, KESIN)

    def _hedef_baglari(self, kim: str, satir: int, v: Varlik | None) -> Iterator[Bag]:
        if v is None or not v.ad or v.tur not in ("parça", "sınıf", "nesne") or v.ad == kim:
            return
        yield Bag(kim, v.ad, satir, KESIN)
        if v.tur == "sınıf":
            for ad in _YAPICI:
                metot = self._metot(v.ad, ad)
                if metot is not None and metot != kim:
                    yield Bag(kim, metot, satir, KESIN)
        elif (sinif := self.islevler[v.ad].sinif) is not None:  # alt sınıf bu metodu yeniden yazmış olabilir
            yigin = list(self.alt_siniflar.get(sinif, ()))
            bakilan = {sinif}  # iki sözleşme birbirinin yerine geçebilir; dönüp durulmasın
            while yigin:
                alt = yigin.pop()
                if alt in bakilan:
                    continue
                bakilan.add(alt)
                yigin.extend(self.alt_siniflar.get(alt, ()))
                metot = self.siniflar[alt].metotlar.get(self.islevler[v.ad].dugum.name)
                if metot is not None and metot != kim:
                    yield Bag(kim, metot, satir, OLASI)


def _ad(d: ast.AST | None) -> str:
    """``a.b.c`` ifadesinin yazısı; çağrıysa çağrılanın adı."""
    if isinstance(d, ast.Name):
        return d.id
    if isinstance(d, ast.Attribute):
        return f"{_ad(d.value)}.{d.attr}"
    return _ad(d.func) if isinstance(d, ast.Call) else ""


def _ilk_satir(d: ast.Module | ast.ClassDef | _Fonk) -> str:
    yazi = (ast.get_docstring(d) or "").strip()
    return yazi.splitlines()[0] if yazi else ""


def oku(kok: Path = KOK) -> KodHaritasi:
    """Projenin haritasını kaynak koddan kurar."""
    return _Okuyucu(kok).oku()
