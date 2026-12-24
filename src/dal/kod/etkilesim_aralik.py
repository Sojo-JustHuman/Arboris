"""Bir sayı aralığını dolaşan tarifler: "1'den 100'e kadar 3'e bölünen sayıları yaz", "10'dan 0'a kadar geriye say".

Aralığın kendisi (nereden, nereye, kaçar kaçar) tek bir "aralik" sözüne çevrilir. Aralıktaki sayıların bir bölümünden
söz eden söyleyişler ("çiftleri “çift” yaz", "3'e bölünen sayıların karesini yaz") okuyucunun zaten bildiği koşul
kalıbına döner: "çift ise “çift” yaz", "3'e bölünür ise sayının karesini yaz". Hangi sayılarla ne yapılacağını hep
tarif söyler; burada yalnızca Türkçenin aralık söyleyişleri vardır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: kod.etkilesim_oku
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any

_HARF = {"i": "ı", "u": "ü"}
_ISER = {"birer": 1, "ikiser": 2, "ucer": 3, "dorder": 4, "beser": 5, "altisar": 6, "yediser": 7, "sekizer": 8, "dokuzar": 9,
         "onar": 10, "yirmiser": 20, "yuzer": 100}
_ONLUK = {"yirmi": 20, "otuz": 30, "kirk": 40, "elli": 50, "altmis": 60, "yetmis": 70, "seksen": 80, "doksan": 90, "yuz": 100,
          "bin": 1000}
_CUMLE_SONU = frozenset(".;\n!?:")
_SAY = re.compile(r"say(?:sin|ar|ip|an|alim|dir|dirsin)?$|dolas(?:sin|ir|ip)?$|gez(?:sin|er|ip)?$|ilerle(?:sin|r|yip)?$")
_KADAR = ("kadar", "dek", "degin")
_ULAC = re.compile(r"(?:[ae]n[ae]|[iu]nc[ae]y[ae])$")  # "bilene", "oluncaya": aralık değil, bitiş
_GERI = frozenset(("geri", "geriye", "tersten", "azalarak"))
_DURUM = r"(?P<d>i|in|d[ae]n|d[ae]|[ae])?"
_AD = re.compile(rf"(?:sayi|rakam)l[ae]r{_DURUM}$")
_ORTAC = re.compile(rf"(?P<k>\w+?[ae]n)l[ae]r{_DURUM}$")
_SIFAT = re.compile(rf"(?P<k>cift|tek|buyuk|kucuk|asal|negatif|pozitif|esit)l[ae]r{_DURUM}$")
_KAT = re.compile(r"(?P<k>kati|kat)lari(?:n?(?P<d>i|in|d[ae]n|d[ae]|[ae]))?$")
_KALAN = re.compile(rf"(?:kalan|diger|obur|oteki)l[ae]r(?:i|in)?(?:n?{_DURUM})$|gerisi(?:n(?P<d2>i|in))?$")
_HER = re.compile(r"(?:sayi|rakam)(?P<d>yi|nin|ya|da|dan)?$")
_ISTISNA = frozenset(("ama", "fakat", "ancak"))
_SUS = frozenset(("sirayla", "sirasiyla", "butun", "tum", "dahil", "arasindan", "icinden"))

BOLUNUR = re.compile(r"bolun(?P<olumsuz>m[ae]z|m[ae]yen|muyor|em[ae]z|em[ae]yen|emiyor)$|kati$|bolun(?:en|ur|uyor|ebilen|ebilir|ebiliyor)$")


class Anlasilmadi(Exception):
    """Aralık belli ama bir yanı söylenmemiş; mesajı kullanıcıya gösterilir."""


@dataclass
class Aralik:
    bas: list[Any]  # nereden (sözler); boşsa 1
    son: list[Any]
    adim: int = 1
    geri: bool = False
    yalin: bool = False  # "say", "her sayı için": ne yapılacağı ayrıca söylenir
    isim: str = ""  # "her ay için": sıradaki sayıya kullanıcının verdiği ad
    her: bool = False  # "her sayı için …": bu cümledeki işler her sayıda yapılır
    yer: tuple[int, int] | None = None
    parca: list[Any] = field(default_factory=list)


@dataclass
class _Grup:
    """"3'e bölünen sayıların": hangi sayılar (koşulun sözleri) ve hangi durumda."""

    a: int
    b: int
    kosul: list[Any]
    durum: str
    kalan: bool = False


class Cevirici:
    """Sözleri dolaşır; bulduğu aralıkları ``araliklar``a koyar. ``toplu``: "toplamını", "en büyüğünü" gibi bütün
    sayılardan tek bir sonuç çıkaran söz mü?"""

    def __init__(self, s: list[Any], soz: Callable[..., Any], sayi: Callable[[str], float | None], fiil: Callable[[str], str],
                 toplu: Callable[[str], bool], bos: frozenset[str]) -> None:
        self.s, self.soz, self.sayi, self.fiil, self.toplu, self.bos = s, soz, sayi, fiil, toplu, bos
        self.araliklar: dict[str, Aralik] = {}

    def cevir(self) -> list[Any]:
        out: list[Any] = []
        cumle: list[Any] = []
        bitti = False
        for p in [*self.s, None]:
            if p is None or (p.tur == "ayrac" and p.f in _CUMLE_SONU):
                yeni = self._cumle(cumle)
                if yeni is cumle and self.araliklar and not bitti:  # "… say. 7'ye bölünenlerde “bom” yaz."
                    bitti = any(x.tur == "soz" and re.match(r"sonunda|bitince|bittiginde|bittikten", x.f) for x in cumle)
                    if not bitti and (gruplar := self._gruplar(cumle)):
                        yeni = self._islere(cumle, gruplar)
                out += yeni
                if p is not None:
                    out.append(p)
                cumle = []
            else:
                cumle.append(p)
        return out

    # ---------------------------------------------------------------- aralığı bulmak
    def _duzle(self, c: list[Any]) -> list[Any]:
        """"1 den 40 a kadar", "ekrana bas": yazılışı başka, anlamı aynı."""
        if any(p.tur == "soz" and p.f in _KADAR for p in c):
            c = [self.soz("ek", p.f, p.asil, p.yer) if i and p.tur == "soz" and re.fullmatch(r"[dt][ae]n|y?[ae]", p.f) and self.sayi(
                c[i - 1].f) is not None and not (p.f == "ya" and i + 1 < len(c) and c[i + 1].f == "da") else p for i, p in enumerate(c)]
        return [self.soz("soz", "yaz", p.asil, p.yer) if i and p.tur == "soz" and p.f in ("bas", "bastir") and c[i - 1].f == "ekrana"
                else p for i, p in enumerate(c)]

    def _cumle(self, c: list[Any]) -> list[Any]:
        asil, c = c, self._duzle(c)
        for i, p in enumerate(c):
            eksiz = p.tur == "ek" and not any(x.f in _KADAR for x in c[i + 1:i + 4]) and any(x.tur == "soz" and (_SAY.match(x.f) or x.f.startswith("geri")) for x in c[i + 1:i + 3])
            if p.tur != "soz" and not eksiz:
                continue
            bulunan = self._kadar(c, i + 1) if eksiz else self._kadar(c, i) if p.f in _KADAR else self._arasi(c, i) if p.f.startswith("arasi") else (
                self._geriye(c, i) if p.f == "geriye" else None)
            if bulunan is None:
                continue
            ar, a, b = bulunan
            if eksiz:  # "10'dan 1'e geri say"
                b -= 1
                if not ar.bas:
                    continue
            sol, sag = c[:a], c[b:]
            if not self._dolasma_mi(ar, sol, sag, p.f in _KADAR):
                continue
            if ar.son and ar.son[0].asil == "ona" and (not ar.bas or ar.bas[0].asil.isdigit()):
                raise Anlasilmadi("“ona kadar” derken 10'u mu, sorduğum sayıyı mı kastettiğini bilemedim (ör. “10'a kadar” ya da “o sayıya kadar”)")
            if not ar.son:
                raise Anlasilmadi("geriye sayarken nerede duracağımı söylemedin (ör. “10'dan 0'a kadar geriye say”)")
            y = [x.yer for x in c[a:b] if x.yer is not None]
            ar.yer = (min(k for k, _ in y), max(k for _, k in y)) if y else None
            ar.parca = c[a:b]
            if p.f.startswith("arasindakiler"):  # "1 ile 9 arasındakileri yaz"
                f = "sayilar" + p.f[len("arasindakiler"):]
                sag = [self.soz("soz", f, "sayılar" + p.asil[len("arasındakiler"):], p.yer), *sag]
            kes = max((k + 1 for k, x in enumerate(sol) if x.tur == "ayrac" or (x.tur == "soz" and self._is_mi(x))), default=0)
            if any(self._grup_sozu(x) for x in sol[kes:]) or (kes == len(sol) and not any(
                    x.tur != "ayrac" for x in sag) and any(self._grup_sozu(x) for x in sol)):
                kes = kes if kes < len(sol) else 0  # "sayıları 1'den 10'a kadar yaz", "çift sayıları yaz 1'den 20'ye kadar"
                sol, sag = sol[:kes], [*sol[kes:], *sag]
            ad = f"aralik{len(self.araliklar) + 1}"
            self.araliklar[ad] = ar
            return [*sol, self.soz("aralik", ad, " ".join(x.asil for x in c[a:b]), ar.yer), *self._gerisi(ar, sag)]
        return asil

    def _sayi_eki(self, c: list[Any], j: int, ek: str) -> tuple[list[Any], int] | None:
        """``j``de biten "100'e" ya da "yüze" → (sayı sözü, başladığı yer)."""
        if j >= 1 and c[j].tur == "ek" and re.fullmatch(ek, c[j].f) and self.sayi(c[j - 1].f) is not None:
            return [c[j - 1]], j - 1
        if j >= 0 and c[j].tur == "soz" and (n := next((v for b in range(2, len(c[j].f)) if re.fullmatch(
                ek, c[j].f[b:]) and (v := self._sozle(c[j].f[:b])) is not None), None)) is not None:
            if j and c[j - 1].tur == "soz" and (onluk := _ONLUK.get(c[j - 1].f)) is not None:  # "yirmi beşe"
                n, j = n + onluk if n < onluk else n * 0 + onluk + n, j - 1
            if j and c[j - 1].tur == "soz" and self._sozle(c[j - 1].f) is not None:
                raise Anlasilmadi("bu sayıyı okuyamadım; rakamla yazar mısın? (ör. “1'den 125'e kadar”)")
            return [self.soz("soz", str(n), c[j].asil, c[j].yer)], j
        return None

    def _sozle(self, f: str) -> int | None:
        n = _ONLUK.get(f, self.sayi(f))
        return n if isinstance(n, int) and not f.isdigit() else None

    def _kadar(self, c: list[Any], k: int) -> tuple[Aralik, int, int] | None:
        """"1'den 100'e kadar", "10'a kadar", "1'den o sayıya kadar"."""
        ar = Aralik([], [])
        son = self._sayi_eki(c, k - 1, r"[yn]?[ae]")
        if son is not None:
            ar.son, j = son
        else:
            if k < 1 or c[k - 1].tur != "soz" or not re.search(r"[ae]$", c[k - 1].f) or _ULAC.search(c[k - 1].f) or c[k - 1].f in (
                    "ne", "bu"):
                return None
            j = k - 1
            while j and k - j < 5 and c[j - 1].tur == "soz" and not re.search(r"[dt][ae]n$", c[j - 1].f) and not self._is_mi(c[j - 1]) \
                    and c[j - 1].f not in _GERI:
                j -= 1
            ar.son = c[j:k]
        while j and c[j - 1].f in ("geriye", "geri", "dogru", "baslayip", "baslayarak"):
            ar.geri = ar.geri or c[j - 1].f.startswith("geri")
            j -= 1
        bas = self._sayi_eki(c, j - 1, r"[dt][ae]n")
        if bas is not None:
            ar.bas, j = bas
        elif j and c[j - 1].tur == "soz" and re.search(r"\w{2}[dt][ae]n$", c[j - 1].f) and c[j - 1].f not in (
                "neden", "birden", "benden", "sonradan", "bastan", "ondan", "sizden"):
            i = j - 1
            while i and c[i - 1].tur == "soz" and j - i < 4 and not self._is_mi(c[i - 1]) and (
                    c[i - 1].f in ("o", "bu", "ilk") or c[i - 1].f not in self.bos):
                i -= 1
            ar.bas, j = c[i:j], i
        return ar, j, k + 1

    def _arasi(self, c: list[Any], k: int) -> tuple[Aralik, int, int] | None:
        """"1 ile 100 arasındaki"."""
        if not re.fullmatch(r"arasi(?:nda(?:ki(?:l[ae]r\w*)?)?)?", c[k].f):
            return None
        j = k - 1
        uclar: list[list[Any]] = []
        for _ in range(2):
            if j >= 0 and c[j].tur == "ek":
                j -= 1
            if j < 0 or c[j].tur != "soz":
                return None
            son = j
            if self.sayi(c[j].f) is None:
                while j and son - j < 2 and c[j - 1].tur == "soz" and c[j - 1].f not in ("ile", "ve") and not self._is_mi(c[j - 1]):
                    j -= 1
            uclar.append(c[j:son + 1])
            j -= 1
            if len(uclar) == 1:
                if j >= 0 and c[j].tur == "soz" and c[j].f in ("ile", "ve"):
                    j -= 1
                elif not (j >= 0 and c[j].tur == "ek" and re.fullmatch(r"y?l[ae]", c[j].f)):
                    return None
        return Aralik(uclar[1], uclar[0]), j + 1, k + 1

    def _geriye(self, c: list[Any], k: int) -> tuple[Aralik, int, int] | None:
        """"10'dan geriye say": nerede duracağı söylenmemiş."""
        bas = self._sayi_eki(c, k - 1, r"[dt][ae]n")
        if bas is None or any(p.f in _KADAR for p in c[k:]):
            return None
        return Aralik(bas[0], [], geri=True), bas[1], k + 1

    def _is_mi(self, p: Any) -> bool:
        return p.tur == "soz" and (self.fiil(p.f) in ("yaz", "sor", "tut", "topla", "bitir", "arti", "eksi") or bool(_SAY.match(p.f)))

    def _grup_sozu(self, p: Any) -> bool:
        return p.tur == "soz" and any(k.match(p.f) for k in (_AD, _ORTAC, _SIFAT, _KALAN, _KAT))

    def _adlari(self, p: Any) -> str | None:
        m = re.fullmatch(r"\w{2,}l[ae]r(i|in)", p.f) if p.tur == "soz" and not self._grup_sozu(p) else None
        return None if m is None else "sayıları" if m.group(1) == "i" else "sayıların"

    def _adli_grup(self, onceki: Any, p: Any) -> bool:
        """"4'e bölünen yılları": sıfatın ardındaki çoğul ad, sayıların tarifteki adıdır."""
        return self._adlari(p) is not None and bool(re.match(r"(?:olan|cift|tek|asal)$", onceki.f) or BOLUNUR.match(onceki.f))

    def _dolasma_mi(self, ar: Aralik, sol: list[Any], sag: list[Any], kadar: bool) -> bool:
        """"1'den 100'e kadar" bir sayı tutmanın aralığı da olabilir; dolaşma olduğunu cümlenin kalanı söyler."""
        hepsi = [p for p in [*sol, *sag] if p.tur == "soz"]
        if sag and _SAY.match(sag[0].f):
            return True
        if any(self.fiil(p.f) == "tut" or p.f in ("rastgele", "rasgele") for p in hepsi):
            return False
        ic = [p for p in sag if p.tur != "ayrac"]
        ilk_is = next((self.fiil(p.f) for p in ic if self._is_mi(p)), "")
        if any(p.tur == "soz" and _SAY.match(p.f) for p in ic[:6]) or (ic and ic[0].f == "her") or any(
                a.f == "her" and (_HER.match(b.f) or b.f == "bir") for a, b in pairwise(ic)):
            return True
        if any(self._grup_sozu(p) for p in [*sol, *sag]) or any(self._adli_grup(a, b) for a, b in pairwise(ic)):
            return ilk_is not in ("sor", "arti", "eksi")
        if not kadar or not ar.bas:
            return False
        if ic and ilk_is == "yaz" and self._adlari(next((p for p in ic if p.f != "olan"), ic[0])):
            return True
        if ic and ic[0].f == "sayi" and any(re.search(r"s[ae]$|^ise$", p.f) for p in ic):  # "1'den 20'ye kadar sayı 5'ten küçükse"
            return True
        if any(p.f in _ISER or (p.tur == "ek" and re.fullmatch(r"s?[ae]r", p.f)) for p in ic):  # "20'şer azalarak yaz"
            return True
        kac = any(p.f == "kac" for p in ic)
        return (not ic and not sol) or (bool(ic) and (kac or [p.f for p in ic if self.fiil(p.f) != "yaz"] in ([], ["sayi"])))

    # ---------------------------------------------------------------- aralıktaki sayılarla ne yapılacağı
    def _gerisi(self, ar: Aralik, r: list[Any]) -> list[Any]:
        r = [self.soz("istisna", "istisna", "", p.yer) if p.tur == "soz" and p.f in _ISTISNA else p for p in self._isleri(ar, r)]
        return r

    def _isleri(self, ar: Aralik, r: list[Any]) -> list[Any]:
        r = self._bicim(ar, r)
        if r and (m := self._adlari(r[0])) is not None:  # "yılları yaz": sayıların tarifteki adı
            r = [self._yeni(m, r[0]), *r[1:]]
        if any(p.f == "kac" for p in r):
            r = self._kac_tane(r)
        gruplar = self._gruplar(r)
        dolu = [p for p in r if p.tur != "ayrac"]
        if not gruplar or (gruplar[0].durum in ("", "da") and not gruplar[0].kosul and not gruplar[0].kalan):
            if gruplar:  # "sayılar için …", "her sayıda …"
                ar.her = True
                r = r[gruplar[0].b:]
                gruplar = []
            elif dolu and all(p.f == "sayi" or self.fiil(p.f) == "yaz" for p in dolu):  # "1'den 10'a kadar yaz"
                return [self._yeni("sayıyı", dolu[0]), self._yeni("yaz", dolu[0])]
            if len(r) > 1 and r[0].f == "her" and r[1].tur == "soz":  # "her ay için"
                n = 2 if r[1].f == "bir" and len(r) > 2 else 1
                ar.isim, ar.her = "" if _HER.match(r[n].f) else r[n].f, True
                r = r[n + 1:]
            ar.yalin = True
            while r and (r[0].tur == "ayrac" or r[0].f in ("icin", "ve", "sonra", "ayri")):
                r = r[1:]
            return r
        return self._islere(r, gruplar)

    def _islere(self, r: list[Any], gruplar: list[_Grup]) -> list[Any]:
        """Grupların her biri bir koşul ve iş olur; aralarındaki öbür işler yerinde kalır."""
        out: list[Any] = r[:gruplar[0].a]
        while out and (out[-1].tur == "ayrac" or out[-1].f in _ISTISNA):
            out.pop()
        istisna = False
        for i, g in enumerate(gruplar):
            son = gruplar[i + 1].a if i + 1 < len(gruplar) else len(r)
            fiilli = any(p.tur == "soz" and self.fiil(p.f) in ("yaz", "de") for p in r[g.b:])
            istisna = istisna or bool(g.a and r[g.a - 1].f in _ISTISNA)  # "… ama 3'ün katlarında …, 5'in katlarında …"
            if istisna or (g.b < len(r) and r[g.b].f == "yerine"):
                out.append(self.soz("istisna", "istisna", "", r[g.b - 1].yer))
            ic = r[g.b:son]
            while ic and ic[-1].f in _ISTISNA:
                ic = ic[:-1]
            out += self._grubun_isi(g, ic, i + 1 == len(gruplar), fiilli)
        return out

    def _yeni(self, asil: str, on: Any) -> Any:
        f = asil.translate(str.maketrans("çğıöşü", "cgiosu"))
        return self.soz("soz", f, asil, on.yer)

    def _bicim(self, ar: Aralik, r: list[Any]) -> list[Any]:
        """Kaçar kaçar, hangi yönde: bunları aralığa yazar, sözden çıkarır."""
        out: list[Any] = []
        i = 0
        while i < len(r):
            p = r[i]
            n = _ISER.get(p.f) if p.tur == "soz" else None
            boy = 1
            if n is None and p.tur == "soz" and i + 1 < len(r) and r[i + 1].tur == "ek" and re.fullmatch(r"s?[ae]r", r[i + 1].f):
                n, boy = self.sayi(p.f), 2  # type: ignore[assignment]
            if n is not None:
                if not isinstance(n, int) or n < 1:
                    raise Anlasilmadi("kaçar kaçar ilerleyeceğimi anlayamadım (ör. “ikişer ikişer”)")
                ar.adim = n
                i += boy
                while i < len(r) and (r[i].f == p.f or r[i].tur == "ek" or re.match(r"atla[ty]|art(?:arak|ir)|azal|ara(?:yla|likla)", r[i].f)):
                    ar.geri = ar.geri or r[i].f.startswith("azal")
                    i += 1
                continue
            sonraki = r[i + 1].f if i + 1 < len(r) else ""
            if p.tur == "soz" and p.f in _GERI and not (p.f == "geri" and sonraki.startswith("kalan")):
                ar.geri = True
                i += 1 + (sonraki == "dogru")
                continue
            if p.f == "buyukten" and sonraki == "kucuge":
                ar.geri = True
                i += 2
                continue
            if p.f == "geri" and sonraki.startswith("kalan"):
                i += 1
                continue
            if (p.f in ("tek", "teker", "satir") and sonraki == p.f) or (p.f == "alt" and sonraki == "alta") or (p.f == "kucukten" and sonraki == "buyuge"):
                i += 2
                continue
            if re.match(r"hesapla|bulup$|bul$", p.f) and out and (sonraki == "ve" or self.fiil(sonraki) == "yaz"):
                i += 1 + (sonraki == "ve")  # "ortalamasını hesapla ve yaz"
                continue
            if p.tur == "soz" and (p.f in _SUS or (p.f in ("dogal", "tam") and re.match(r"sayi", sonraki)) or (p.f == "olan" and not out)):
                i += 1
                continue
            if p.tur == "soz" and _SAY.match(p.f) and not any(self._grup_sozu(x) for x in out):
                i += 1
                continue
            out.append(p)
            i += 1
        return out

    def _kac_tane(self, r: list[Any]) -> list[Any]:
        """"kaç tane 3'e bölünen sayı var yaz" → "3'e bölünen sayıların kaç tane olduğunu yaz"."""
        k = next(i for i, p in enumerate(r) if p.f == "kac")
        j = next((i for i in range(k + 1, len(r)) if re.fullmatch(r"sayi|" + _AD.pattern, r[i].f)), None)
        if j is None or any(self._grup_sozu(p) for p in r[:k]):
            return r
        bas = k + 1 + (k + 1 < len(r) and r[k + 1].f in ("tane", "adet"))
        kalan = [p for p in r[j + 1:] if p.f not in ("var", "oldugunu", "bulundugunu")]
        yaz = [] if any(self.fiil(p.f) == "yaz" for p in kalan) else [self._yeni("yaz", r[j])]
        return [*r[:k], *r[bas:j], self._yeni("sayıların", r[j]), *(self._yeni(x, r[k]) for x in ("kaç", "tane", "olduğunu")),
                *(p for p in kalan if not _SAY.match(p.f)), *yaz]

    def _gruplar(self, r: list[Any]) -> list[_Grup]:
        out: list[_Grup] = []
        sinir = 0  # bu grubun koşulu en erken nerede başlayabilir
        her = -1
        for i, p in enumerate(r):
            if p.tur == "tirnak" or self._is_mi(p) or (p.tur == "ayrac" and not (
                    0 < i < len(r) - 1 and r[i - 1].tur == "ek" and self.sayi(r[i + 1].f) is not None)):
                sinir = i + 1
                continue
            if p.tur != "soz":
                continue
            if p.f == "her":
                her = i
            m: re.Match[str] | None = None
            kok: list[Any] = []
            tekil = _HER.match(p.f) if her >= sinir and not any(
                x.f in ("icin", "seferinde", "turda", "defasinda") for x in r[her:i]) else None
            if _KALAN.match(p.f):
                m = _KALAN.match(p.f)
            elif (m := _AD.match(p.f) or tekil) is None and (m := _KAT.match(p.f) or _ORTAC.match(p.f) or _SIFAT.match(p.f)) is not None:
                n = len(m.group("k"))
                kok = [self._yeni("katı", p) if _KAT.match(p.f) else self.soz("soz", p.f[:n], p.asil[:n], p.yer)]
            if m is None and i > sinir and self._adli_grup(r[i - 1], p):
                m = _AD.match("sayilari" if p.f.endswith("i") else "sayilarin")
            if m is None:
                continue
            d = (m.group("d") or (m.groupdict().get("d2") or "")).replace("yi", "i").replace("nin", "in")
            a = sinir
            while a < i and r[a].f in ("ve", "ise", "da", "sonra", "her", "bir", *_ISTISNA):
                a += 1
            if _KALAN.match(p.f):
                out.append(_Grup(a, i + 1, r[a:i], d, True))
            elif d.startswith("d") and d.endswith("n") and not kok and a == i:  # "sayılardan 3'e bölünenleri"
                if not out:
                    out.append(_Grup(a, i + 1, [], "at"))
            else:
                out.append(_Grup(a, i + 1, [*r[a:i], *kok], "da" if d in ("da", "de") else d))
            sinir = i + 1
        atilan = [g for g in out if g.durum == "at"]
        if atilan and len(out) > 1:
            out = [g for g in out if g.durum != "at"]
            out[0].a = min(out[0].a, atilan[0].a)
        return out

    def _kosul(self, g: _Grup) -> list[Any]:
        """Grubun hangi sayılar olduğu, koşul olarak: "3'e bölünen" → "3'e bölünür ise"."""
        if g.kalan:
            return [self._yeni("değilse", self.s[0])]
        k: list[Any] = []
        for i, p in enumerate(g.kosul):  # "2'ye bölünüp 3'e bölünmeyen", "2'ye bölünen ama 3'e bölünmeyen"
            if i + 1 < len(g.kosul) and p.f != "kati" and (p.f == "bolunup" or BOLUNUR.match(p.f)):
                k.append(self._yeni("bölünmez" if (m := BOLUNUR.match(p.f)) and m.group("olumsuz") else "bölünür", p))
                if p.f == "bolunup" or g.kosul[i + 1].f not in ("ve", "veya", "ya", "olan", *_ISTISNA):  # "8'e bölünmeyen çift"
                    k.append(self._yeni("ve", p))
            else:
                k.append(self._yeni("ve", p) if p.f in _ISTISNA else p)
        if k and k[-1].f == "olan":
            k.pop()
        elif k and k[-1].f == "olmayan":  # "asal olanlara …, olmayanlara …"
            if not any(p.f not in self.bos for p in k[:-1]):
                return [self._yeni("değilse", k[-1])]
            k[-1] = self._yeni("değil", k[-1])
        if not [p for p in k if p.f not in self.bos and p.f not in ("sadece", "yalniz", "yalnizca")]:
            return []
        if (m := BOLUNUR.match(k[-1].f)) is not None and k[-1].f != "kati":
            k[-1] = self.soz("soz", "bolunmez" if m.group("olumsuz") else "bolunur", "bölünmez" if m.group("olumsuz") else "bölünür",
                             k[-1].yer)
        return [*k, self._yeni("ise", k[-1])]

    def _grubun_isi(self, g: _Grup, ic: list[Any], sonuncu: bool, fiilli: bool) -> list[Any]:
        """Grubun koşulu ve o sayılarla yapılacak iş: yazılacak söz, sayının kendisi ya da hepsinden çıkan tek sonuç."""
        kos = self._kosul(g)
        on = (g.kosul or ic or self.s)[-1]
        if ic and ic[0].f == "yerine":
            g.durum = ""
        while ic and (ic[0].f in ("icin", "yerine") or (ic[0].tur == "ayrac" and g.durum != "i")):
            ic = ic[1:]
        yer = next((i for i, p in enumerate(ic) if self._is_mi(p)), None)
        soz = ic[:yer] if yer is not None else list(ic)
        while soz and soz[-1].tur == "ayrac":
            soz.pop()
        kalan = ic[yer:] if yer is not None else []
        if yer is not None and _SAY.match(ic[yer].f):
            raise Anlasilmadi("“say” dedin; bu sayıları tek tek yazayım mı, kaç tane olduklarını mı söyleyeyim? (ör. “… sayıları yaz” ya da "
                              "“… sayıların kaç tane olduğunu yaz”)")
        dolu = [p for p in soz if p.tur == "tirnak" or p.f not in self.bos]
        t = " ".join(p.f for p in dolu)
        biriktir = [*kos, self.soz("biriktir", "biriktir", "", on.yer), self._yeni("bitince", on)]
        if g.durum in ("i", "") and kalan and self.fiil(kalan[0].f) == "topla" and not dolu:
            kalan = [self._yeni("toplamı", p) if re.match(r"sonuc|toplam", p.f) else p for p in kalan[1:]]
            if kalan and not any(p.tur != "ayrac" and p.f not in self.bos and self.fiil(p.f) != "yaz" for p in kalan):
                kalan = [self._yeni("toplamı", on), *(p for p in kalan if p.f != "ve")]
            return [*biriktir, *(p for i, p in enumerate(kalan) if i or p.f != "ve")]
        if not kalan and not fiilli and any(p.tur == "soz" for p in dolu):
            return [*kos, *soz]  # ne yapılacağını bildiren bir fiil yok: okuyucu takıldığı sözü söyler
        if g.durum == "in" and t and self.toplu(t):
            if dolu[0].f == "kac":
                soz = [self._yeni("eleman", dolu[0]), self._yeni("sayısını", dolu[0])]
            return [*biriktir, *soz, *(kalan or [self._yeni("yaz", on)])]
        nesne: list[Any] = []
        if g.durum == "in":
            nesne = [self._yeni("sayının", on)]
        elif re.fullmatch(r"(?:oldugu gibi|aynen|kendis[iu](?:ni)?|kendileri(?:ni)?|sayi(?:nin)? kendisi(?:ni)?)", " ".join(
                p.f for p in soz if p.f != "olarak")):
            nesne, soz = [self._yeni("sayıyı", on)], []
        elif (not dolu and (g.durum == "i" or not kos)) or (g.durum == "i" and soz and soz[0].f == "ve" and all(p.tur == "soz" for p in dolu)):
            nesne = [self._yeni("sayıyı", on)]
        soz = [self._tekil(p) for p in soz]
        return [*kos, *nesne, *soz, *(kalan or [self._yeni("yaz", on)]), *([] if sonuncu else [self.soz("ayrac", ",", ",")])]

    def _tekil(self, p: Any) -> Any:
        """"karelerini" → "karesini": her sayıda bir tane yazılır."""
        m = re.fullmatch(r"(\w{2,}?)(?:lar[ıi]|leri)(n[ıi])?", p.asil.lower()) if p.tur == "soz" else None
        if m is None:
            return p
        k = m.group(1)
        unlu = next((h for h in reversed(k) if h in "aeıioöuü"), "i")
        u = {"a": "ı", "ı": "ı", "e": "i", "i": "i", "o": "u", "u": "u", "ö": "ü", "ü": "ü"}[unlu]
        return self._yeni(f"{k}{'s' if k[-1] in 'aeıioöuü' else ''}{u}n{u}", p)


def bolenler(g: list[Any], sayi: Callable[[str], float | None]) -> tuple[list[tuple[Any, Any]], str, list[Any]] | None:
    """"sayı sadece 3'e ve 5'e tam" → ([(3, e), (5, e)], bağ, öndeki sözler). Bağ: "ve", "veya", "hepsi", "hicbiri", "biri".
    Sayı ya da "ikisine de" yoksa None."""
    out: list[tuple[Any, Any]] = []
    bag, i, ek = "ve", len(g), None
    while i:
        p = g[i - 1]
        if p.tur == "ek":
            ek = p
        elif p.tur == "soz" and sayi(p.f) is not None and p.f != "bir":
            out.insert(0, (p, ek))
        elif m := re.fullmatch(r"(ikisi|ucu|hepsi|hicbiri(?:si)?|biri(?:si)?|herhangi)(?:n[ae]|n[iu]n)?", p.f):
            bag = {"hicbirisi": "hicbiri", "birisi": "biri", "herhangi": "biri"}.get(m.group(1), m.group(1))
        elif p.f in ("veya", "yada", "ya"):
            bag = "veya"
        elif not (p.tur == "ayrac" or p.f in ("ile", "ve", "da", "de", "hem", "tam", "kalansiz", "birden", "her", "ayni", "anda", "olarak")):
            break
        i -= 1
    while i < len(g) and out and g[i].f in ("ve", "da", "de"):
        i += 1
    return (out, bag, g[:i]) if out or bag not in ("ve", "veya") else None


__all__ = ["BOLUNUR", "Anlasilmadi", "Aralik", "Cevirici", "bolenler"]
