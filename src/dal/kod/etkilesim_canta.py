"""İçine bir şey konan, çıkarılan, sayılan listeler: "çantam boş olsun", "çantama iksir ekle", "çantamda iksir varsa".

Listenin adını sözlükten değil tarifteki **kullanılışından** çıkarır: "… boş olsun" denen, içine sayı olmayan bir şey eklenen ya
da "…da … varsa" diye bakılan ad bir listedir; çanta da olur, dolap, sepet, isim listesi de. ``Bulucu`` önce adları
işaretler (``adlari_bul``), sonra listeyle ilgili her sözü tek bir işe çevirir (``isleri_bul``). İçindekilerin adı Türkçe
ekinden ayrılır: "kılıcı çıkar" ile "kılıç ekle" aynı şeydir. Neyin kastedildiği belli değilse tahmin edilmez, sorulur.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.metin, kod.cumle, kod.etkilesim, kod.etkilesim_deger
    Kullananlar: kod.etkilesim_oku
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

from dal.dil.metin import fold, tr_lower
from dal.kod import etkilesim_deger as dg
from dal.kod.cumle import Olmaz
from dal.kod.etkilesim import Dugum, dugumler

_KIP = r"(?:s[iu]n|ns[iu]n|[iu]ls[iu]n|[aeiu]?r|y?[iu]p|elim|alim)?$"
_EKLE = re.compile(r"(?:ekle|yerlestir|kaydet|koy|sok|at|al|yaz)" + _KIP)
_EKLE_ACIK = re.compile(r"(?:ekle|yerlestir|kaydet|koy|sok)" + _KIP)  # listeyi tanıtan: "at", "al", "yaz" başka işlerde de geçer
_CIKAR = re.compile(r"(?:cikar|cikart|sil|kaldir|eksilt|at|al)" + _KIP)
_CIKAR_ACIK = re.compile(r"(?:cikar|cikart|sil|kaldir|eksilt)" + _KIP)
_BOSALT = re.compile(r"(?:bosalt|temizle|sifirla)" + _KIP)
_VAR = re.compile(r"(?:vars[ae]|varken|bulunuyors[ae]|bulunurs[ae]|olurs[ae]|olunca|oldugunda)$")
_YOK = re.compile(r"(?:yoks[ae]|yokken|bulunmuyors[ae]|bulunmazs[ae]|olmazs[ae]|kalmazs[ae]|kalmayinca)$")
_OLANA = re.compile(r"(?:olana|oluncaya|bulunana)$")
_BOSSA = re.compile(r"bos(?:s[ae]|al[iu]rs[ae]|al[iu]nca|ald[iu]ys[ae]|ken)$")
_DOLU = re.compile(r"dolu(?:ys[ae])?$|dol(?:ars[ae]|unca|ana|duys[ae])$")
_DERSE = re.compile(r"(?:der|yazar|secer|girer|soyler)s[ae]\w{0,3}$|deyince$|diyince$|diye$")
#: içindekilerin adı değil, "içindeki şey" demek olan sözler
_GENEL = re.compile(r"(?:esya|sey|oge|eleman|urun|parca|nesne|madde|kelime|isim|ism|icerik|icerig)(?:l[ae]r)?"
                    r"(?:[iu]m|[iu]n|s?[iu])?(?:n?[iu]|y[iu]|n[iu]n|d[ae]n|nd[ae]n)?$")
_ICI = re.compile(r"(?:icindeki(?:l[ae]r)?(?:[iu]|n[iu])?|icini|icindekiler\w*|tamamini|hepsini|butun|tum|her|iceriğini|icerigini|olan(?:l[ae]r)?[iu]?)$")
_ONEMSIZ = frozenset(["bir", "tane", "adet", "de", "da", "bana", "hemen", "yeni", "tekrar", "artik", "simdi", "sonra", "ardindan", "once", "ve", "kullaniciya", "ekrana", "basta", "baslangicta", "ayrica", "eger", "bu", "o", "iste", "daha", "her", "kendi"])
_AYIRAN = frozenset("ve ile ya da yada veya veyahut hem ne".split())  # noqa: SIM905
_IYELIK = r"(?:l[ae]r)?(?:[iu]m[iu]z|[iu]m|m|[iu]n[iu]z|[iu]n|n|s[iu]|[iu])?"
_HALLER = (("daysa", r"n?[dt][ae]ys[ae]"), ("daki", r"n?[dt][ae]ki(?:l[ae]r)?(?:n?[iu]|nd[ae]n|d[ae]n|n[iu]n)?"), ("dan", r"n?[dt][ae]n"),
           ("da", r"n?[dt][ae]"), ("in", r"n?[iu]n"), ("a", r"[yn]?[ae]"), ("yalin", r"(?:[yn]?[iu])?"))
_VERILEN = re.compile(r"(?:girdig|yazdig|soyledig|verdig|istedig|sectig|buldug|dedig|cevab|cevap)\w*$")
EN_COK = 50  # bir seferde en çok bu kadar şey konur


def _duz(s: str) -> str:
    return fold(tr_lower(s))


@dataclass
class Liste:
    ad: str  # programdaki değişken (okuyucu verir)
    yazi: str  # kullanıcının ona verdiği ad
    kokler: tuple[str, ...]
    niteleyen: str = ""  # "alışveriş listem"
    basladi: bool = False  # tarifte başta ne olduğu söylendi


@dataclass
class Islem:
    """Listeyle ilgili tek bir iş, koşul ya da değer."""

    tur: str  # "ekle" | "cikar" | "bosalt" | "basla" | "kosul" | "deger"
    liste: int
    parcalar: list[tuple[int, list[Any]]] = field(default_factory=list)  # (kaç tane, sözler)
    bag: str = "ve"
    olumsuz: bool = False
    oran: tuple[str, int] | None = None  # içindekilerin sayısına bakılıyorsa: (">=", 3)
    kip: str = ""  # değerde: "hepsi" | "altalta" | "boy" | "kac" | "rastgele" | "islev"
    belirtili: bool = False  # "kılıcı": ekinden ayrılmalı


class Bulucu:
    """``sayi``: sözden sayı, ``fiil``: fiilin işi, ``biten``: söz bir işi ya da koşulu bitiriyor mu, ``kapsa``: sözlerin yeri."""

    def __init__(self, soz: Any, sayi: Callable[[str], Any], fiil: Callable[[str], str], biten: Callable[[str], bool],
                 kapsa: Callable[[list[Any]], Any], bos: frozenset[str]) -> None:
        self.soz, self.sayi, self.fiil, self.biten, self.kapsa, self.bos = soz, sayi, fiil, biten, kapsa, bos
        self.listeler: list[Liste] = []
        self.islemler: list[Islem] = []
        self.bilinen: list[str] = []  # listeye konduğu yalın hâliyle söylenenler: "iksir", "can iksiri"
        self._ilkler: set[int] = set()  # cümle başındaki sözler: büyük harfi ad olduğundan değildir
        self._asil: dict[int, list[Any]] = {}  # adı işaretlenen söz → asıl sözler
        self._hal: dict[int, tuple[int, str]] = {}  # adı işaretlenen söz → (liste, hâli)

    # ---------------------------------------------------------------- adlar
    def _hali(self, f: str, kokler: tuple[str, ...]) -> str:
        """"çantamdaki" → "daki"; başka bir sözse ""."""
        for k in kokler:
            d = _duz(k)
            for y in {d, d[:-1] + {"k": "g", "p": "b", "t": "d"}.get(d[-1], d[-1])}:
                if not f.startswith(y):
                    continue
                for ad, ek in _HALLER:
                    if re.fullmatch(_IYELIK + ek, f[len(y):]):
                        return ad
        return ""

    def _ad_olur(self, p: Any) -> bool:
        return bool(p.tur == "soz" and len(p.f) > 2 and p.f not in self.bos and p.f not in _ONEMSIZ and p.f not in _AYIRAN and self.sayi(p.f) is None
                    and not self.fiil(p.f) and not self.biten(p.f) and not _GENEL.match(p.f) and not _ICI.match(p.f)
                    and not re.match(r"bos|dolu|toplam|puan|skor|hak|deneme|rastgele|kac$|yuzde|ihtimal", p.f))

    def _niteler(self, p: Any) -> bool:
        """"isim listem", "sırt çantam": adın önündeki söz."""
        return self._ad_olur(p) or bool(p.tur == "soz" and re.fullmatch(r"isim|kelime|esya|urun", p.f))

    def _niteleyen_mi(self, s: list[Any], k: int, hal: str) -> bool:
        """Adın önündeki söz onun parçası mı? "isim listem boş" evet; "elmayı çantama ekle", "elma çantamda yoksa" hayır."""
        if not k or not self._niteler(s[k - 1]):
            return False
        if hal == "yalin" or dg.sahibi(s[k - 1].f):
            return True
        ileri = [p for _, p in self._ileride(s, k)]
        return hal == "da" and bool(ileri) and self._icerik_mi(ileri[:1]) and not self.biten(ileri[0].f) and not self.fiil(ileri[0].f)

    def _ileride(self, s: list[Any], j: int) -> Iterator[tuple[int, Any]]:
        """``j``den sonra aynı cümledeki sözler."""
        for k in range(j + 1, len(s)):
            if s[k].tur in ("sans", "istisna") or (s[k].tur == "ayrac" and s[k].f != ","):
                return
            yield k, s[k]

    def _icerik_mi(self, g: list[Any]) -> bool:
        """Sayıdan başka bir şey var mı: "10 altın" bir değerin artışı da olabilir, "iksir" olamaz."""
        dolu = [p for p in g if p.tur != "ayrac" and p.f not in _AYIRAN and p.f not in _ONEMSIZ]
        return bool(dolu) and not any(p.tur in ("ek", "sans") or self.sayi(p.f) is not None for p in dolu)

    def _kullanim(self, s: list[Any], j: int, hal: str) -> str:
        """Bu ad burada bir liste gibi mi kullanılmış? "boş" (kesin), "ekle", "bak", "cikar" ya da ""."""
        ileri = [(k, p) for k, p in self._ileride(s, j) if hal != "yalin" or p.f not in ("basta", "baslangicta", "simdi", "artik")]
        f1 = ileri[0][1].f if ileri else ""
        f2 = ileri[1][1].f if len(ileri) > 1 else ""
        if hal == "yalin" and f1 == "bos" and (not f2 or f2 in (",", "ve", "ile", "degilse", "ise") or dg.ATA.match(f2) or _OLANA.match(f2)
                                               or re.match(r"olurs[ae]|basla", f2)):
            return "bos"
        if hal == "yalin" and (_BOSSA.match(f1) or re.match(r"bosalt|bosalana", f1)):
            return "bos"
        if hal == "yalin" and _DOLU.match(f1):
            return "bak"
        once = [p.f for p in s[max(0, j - 2):j]]
        if hal == "yalin" and "bos" in once and (dg.ATA.match(f1) or f1 in ("ile", "olustur", "tut", "yap") or not f1) and (once[-1] in ("bos", "bir")):
            return "bos"
        if hal in ("a", "dan", "da"):
            for n, (k, p) in enumerate(ileri):
                ic = [x for _, x in ileri[:n]]
                if hal == "a" and _EKLE_ACIK.match(p.f):
                    b = j
                    while b and s[b - 1].tur != "ayrac" and not self.biten(s[b - 1].f) and not self.fiil(s[b - 1].f):
                        b -= 1
                    return "ekle" if self._icerik_mi(ic) or (not ic and not any(self.sayi(x.f) is not None for x in s[b:j])) else ""
                if hal == "dan" and (_CIKAR.match(p.f) or p.f in ("rastgele", "rasgele")):
                    return "" if any(self.sayi(x.f) is not None for x in ic) else "cikar"
                if hal == "da" and (_VAR.match(p.f) or _YOK.match(p.f) or _OLANA.match(p.f) or p.f in ("var", "olsun", "bulunsun", "ne", "neler", "kac")):
                    if k + 1 < len(s) and re.match(r"m[iu]", s[k + 1].f):
                        return ""
                    sayili = any(self.sayi(x.f) is not None for x in ic)
                    adli = any(_GENEL.match(x.f) for x in ic)
                    return "bak" if (self._icerik_mi(ic) or (sayili and adli) or p.f in ("ne", "neler", "kac")) else "sayili" if sayili else ""
                if self.fiil(p.f) or self.biten(p.f):
                    break
        return "bak" if hal in ("daki", "daysa") else ""

    def adlari_bul(self, s: list[Any]) -> list[Any]:
        """Liste adlarını bulur ve geçtikleri her yeri tek bir "cad" sözüyle işaretler."""
        denenen: set[str] = set()
        for p in s:
            if not self._ad_olur(p) or any(self._hali(p.f, x.kokler) for x in self.listeler):
                continue
            kok = tuple(sorted({*self._kokler(p.asil)}, key=len))
            if kok[0] in denenen:
                continue
            kul = []
            for k, q in enumerate(s):
                if self._ad_olur(q) and (h := self._hali(q.f, kok)):
                    kul.append((k, h, self._kullanim(s, k, h)))
            tur = [u for _, _, u in kul if u]
            kesin = "bos" in tur
            bakilan = tur == ["bak"] and any(h == "da" and any(_VAR.match(p.f) or _YOK.match(p.f) for _, p in self._ileride(s, k)) for k, h, u in kul if u)
            if not kesin and not bakilan and not (len(tur) > 1 and ("ekle" in tur or "bak" in tur) and not ("ekle" not in tur and set(tur) <= {"sayili", "cikar"})):
                denenen.add(kok[0])
                continue
            if any(k + 1 < len(s) and self.sayi(s[k + 1].f) is not None and h == "yalin" for k, h, _ in kul):
                continue  # "param 50": bir değer
            niteleyenler = {s[k - 1].f for k, h, u in kul if u and self._niteleyen_mi(s, k, h)}
            sahipsiz = any(u and not (k and s[k - 1].f in niteleyenler) for k, _, u in kul)
            gruplar = sorted(niteleyenler) if niteleyenler else [""]
            if any(dg.sahibi(x) for x in niteleyenler) and sahipsiz:
                gruplar.append("")  # "canavarın çantası" ile "çantam" ayrı listelerdir
            for nit in gruplar:
                bu = [(k, h) for k, h, _ in kul if not nit or (k and s[k - 1].f == nit)]
                if not nit and niteleyenler:
                    bu = [(k, h) for k, h, _ in kul if not (k and s[k - 1].f in niteleyenler)]
                ilk = next((k for k, h in bu if h == "yalin"), None)
                yazi = self._yalin(s[ilk].asil) if ilk is not None and not re.search(r"[ıiuü]$", self._yalin(s[ilk].asil)) else ""
                yazi = yazi or next((x for k, h in bu if (x := self._halsiz(s[k].asil, h))), kok[0])
                if nit:
                    yazi = f"{tr_lower(next(s[k - 1].asil for k, _ in bu))} {yazi}"
                self.listeler.append(Liste("", yazi, kok, nit))
        if not self.listeler:
            return s
        out: list[Any] = []
        for p in s:
            uyan = [(i, h) for i, x in enumerate(self.listeler) if self._ad_isareti(p) and (h := self._hali(p.f, x.kokler))]
            if not uyan:
                out.append(p)
                continue
            onceki = out[-1].f if out else ""
            nitelikli = [(i, h) for i, h in uyan if self.listeler[i].niteleyen and self.listeler[i].niteleyen == onceki]
            yalin = nitelikli or [(i, h) for i, h in uyan if not self.listeler[i].niteleyen] or uyan
            if len(yalin) > 1:
                adlar = " mi, ".join(f"“{self.listeler[i].yazi}”" for i, _ in yalin)
                raise Olmaz(f"“{p.asil}” dedin; {adlar} mi, anlayamadım. Hangisi olduğunu başına yaz")
            i, h = yalin[0]
            eski = [out.pop(), p] if nitelikli else [p]
            yeni = self.soz("cad", f"\x01{len(self._hal)}", " ".join(x.asil for x in eski), self.kapsa(eski))
            self._hal[len(self._hal)] = (i, h)
            self._asil[len(self._asil)] = eski
            out.append(yeni)
        return out

    def _ad_isareti(self, p: Any) -> bool:
        return bool(p.tur == "soz" and p.f not in self.bos)

    @staticmethod
    def _kokler(asil: str) -> set[str]:
        """"çantamdaki" → çanta; hâl ekleri atılmış olası kökler."""
        a = re.sub(r"['’].*$", "", tr_lower(asil))
        adaylar = {a}
        for ek in (r"n?[dt][ae]ys[ae]$", r"n?[dt][ae]ki(?:l[ae]r)?(?:n?[ıiuü]|nd[ae]n)?$", r"n?[dt][ae]n?$", r"[yn]?[ae]$", r"n?[ıiuü]n$", r"[yn]?[ıiuü]$"):
            k = re.sub(ek, "", a)
            if len(k) > 2 and k != a and re.search(r"[mn]$|s?[ıiuü]$", k):  # "çantam-a", "listesi-ne"
                adaylar = {k}
                break
        kok: set[str] = set()
        for k in adaylar:
            hepsi = [x for x in dg.kokler(k) if len(x) > 2]
            kok |= {hepsi[0]} if len(hepsi) == 1 else set(hepsi[:-1]) or {k}
        return kok

    @staticmethod
    def _yalin(asil: str) -> str:
        """"çantamı" → "çantam"."""
        a = tr_lower(asil)
        return re.sub(r"(?<=[ıiuüaeoö]m)[ıiuü]$|(?<=[ıiuü]n)[ıiuü]$|(?<=s[ıiuü])n[ıiuü]$|(?<=[aeıioöuü])y[ıiuü]$", "", a)

    @classmethod
    def _halsiz(cls, asil: str, hal: str) -> str:
        a = tr_lower(asil)
        ek = {"da": r"n?[dt][ae]$", "dan": r"n?[dt][ae]n$", "a": r"[yn]?[ae]$", "daki": r"n?[dt][ae]ki\w*$", "daysa": r"n?[dt][ae]ys[ae]$",
              "in": r"n?[ıiuü]n$"}.get(hal)
        return re.sub(ek, "", a) if ek else cls._yalin(a)

    # ---------------------------------------------------------------- işler
    def isleri_bul(self, s: list[Any]) -> list[Any]:
        if not self.listeler:
            return s
        self._ilkler = {id(p) for i, p in enumerate(s) if not i or s[i - 1].f in (".", "!", "?", "\n", ":", ";")}
        self._oku(s)  # önce içine konanların yalın adları öğrenilir: "kılıcı çıkar", "kılıç ekle"den önce de geçebilir
        self.islemler = []
        for x in self.listeler:
            x.basladi = False
        out: list[Any] = []
        for p in self._oku(s):
            out += self._asil[int(p.f[1:])] if p.tur == "cad" else [p]  # iş çıkmayan yerde olduğu gibi kalır
        return out

    def _oku(self, s: list[Any]) -> list[Any]:
        out: list[Any] = []
        bas = 0  # içinde bulunduğum işin out'taki başı
        kosul = False  # bu cümlede bir koşul geçti mi
        son_liste = -1  # bu cümlede sözü edilen son liste
        for i, p in enumerate(s):
            sonraki = s[i + 1] if i + 1 < len(s) else None
            if self._soruda(s, i):
                out.append(p)
                bas = len(out)
                continue
            y = self._bas(out[bas:], p, sonraki, kosul, son_liste)
            if y is not None:
                kalan, yeni, yuttu = y
                out[bas:] = [*kalan, *yeni]
                if yeni:
                    son_liste = self.islemler[int(yeni[-1].f[1:])].liste
                    kosul = kosul or yeni[-1].tur == "ckosul"
                if not yuttu:
                    out.append(p)
                if not yeni or yeni[-1].tur != "canta" or self.fiil(p.f) or self.biten(p.f):
                    bas = len(out)
            else:
                out.append(p)
                if p.tur in ("sans", "istisna", "aralik") or (p.tur == "ayrac" and p.f != ",") or (
                        p.tur == "soz" and p.f != "var" and (self.biten(p.f) or self.fiil(p.f) or p.f in ("sonra", "eger", "degilse"))
                        and not (sonraki is not None and p.f == "ise")):
                    bas = len(out)
            if p.tur == "sans" or (p.tur == "soz" and self.biten(p.f)):
                kosul = True
            if p.tur == "ayrac" and p.f in ".;!?\n":
                kosul, son_liste = False, -1
        return out

    @staticmethod
    def _soruda(s: list[Any], i: int) -> bool:
        """"çantana ne koyayım diye sor": sorunun içindeki söz bir iş değildir."""
        for j in range(i, len(s) - 1):
            if s[j].tur == "ayrac":
                return False
            if s[j].f == "diye":
                return bool(re.match(r"sor|iste", s[j + 1].f))
        return False

    def _yeni(self, x: Islem, tur: str, kaynak: list[Any]) -> Any:
        self.islemler.append(x)
        return self.soz(tur, f"\x02{len(self.islemler) - 1}", " ".join(p.asil for p in kaynak if p.f != ","), self.kapsa(kaynak))

    def _bas(self, g: list[Any], p: Any, sonraki: Any, kosul: bool, son_liste: int) -> tuple[list[Any], list[Any], bool] | None:
        """``p`` bir liste işini bitiriyorsa: (dokunmadığım sözler, yerine geçenler, ``p`` de yutuldu mu)."""
        f = p.f
        if p.tur == "cad":
            liste, hal = self._hal[int(f[1:])]
            if hal == "daysa" and self._dolu(g):  # "iksir çantamdaysa"
                a = self._on(g)
                return g[:a], [self._yeni(self._bakis(liste, g[a:], False), "ckosul", [*g[a:], p])], True
            return None
        if p.tur == "ayrac":  # "çantam boş."
            k = self._yeri(g)
            if k is not None and self._hal[int(g[k].f[1:])][1] == "yalin" and [x.f for x in self._dolu(g[k + 1:])] == ["bos"]:
                return [*g[:k]], [self._basla(self._hal[int(g[k].f[1:])][0], [], g[k:], kosul)], False
            return None
        if p.tur != "soz" or (sonraki is not None and (_DERSE.match(sonraki.f) or (p.f == "var" and self.fiil(sonraki.f) == "yaz"))):
            return None
        k = self._yeri(g)
        if k is None:
            return self._adsiz(g, p, son_liste)
        liste, hal = self._hal[int(g[k].f[1:])]
        once, sonra = g[:k], g[k + 1:]
        ds = [x for x in self._dolu(sonra) if x.f != "eger"]
        soru = any(x.f in ("kac", "ne", "neler", "hangi") for x in ds)
        # ---- koşullar
        kadar = _OLANA.match(f) or re.match(r"(?:bosalana|dolana)$", f)
        tur = "ckadar" if kadar else "ckosul"
        if hal == "yalin" and (_BOSSA.match(f) or f == "bosalana") and not ds:
            return once, [self._yeni(Islem("kosul", liste, oran=("==", 0)), tur, [g[k], p])], True
        if (hal == "yalin" and not kosul and _DOLU.match(f)) or (hal == "yalin" and _DOLU.match(f) and not ds):
            y = self.listeler[liste].yazi
            raise Olmaz(f"“{y}” kaç şey olunca dolu sayılır, söylemedin (ör. “5 eşya varsa” de)")
        if hal == "yalin" and [x.f for x in ds] == ["bos"] and (f in ("ise", "degilse") or _VAR.match(f) or _YOK.match(f) or kadar):
            ters = f == "degilse" or bool(_YOK.match(f))
            return once, [self._yeni(Islem("kosul", liste, oran=("!=" if ters else "==", 0)), tur, [*g[k:], p])], True
        if hal in ("da", "daki") and not soru and (_VAR.match(f) or _YOK.match(f) or kadar or (f == "degilse" and not ds)):
            ters = bool(_YOK.match(f)) or f == "degilse"
            if ds:
                return once, [self._yeni(self._bakis(liste, sonra, ters), tur, [*g[k:], p])], True
            a = self._on(once)
            if self._dolu(once[a:]):  # "iksir çantamda yoksa"
                return once[:a], [self._yeni(self._bakis(liste, once[a:], ters), tur, [*g[a:], p])], True
            return None
        # ---- başta ne var
        if hal == "yalin" and [x.f for x in ds] == ["bos"] and (dg.ATA.match(f) or f == "ve"):
            return once, [self._basla(liste, [], [*g[k:], p], kosul)], f != "ve"
        if hal == "yalin" and dg.ATA.match(f) and [x.f for x in self._dolu(once)][-1:] == ["bos"]:  # "boş bir çantam olsun"
            a = max(i for i, x in enumerate(once) if x.f == "bos")
            return once[:a], [self._basla(liste, [], [*g[a:], p], kosul)], True
        if hal == "yalin" and re.match(r"basla|olus", f) and ds and (ds[-1].f == "ile" or re.search(r"[dt][ae]n$|l[ae]$", ds[-1].f)):
            ic = [x for x in sonra if not (x is ds[-1] and x.f == "ile")]
            if ds[-1].f != "ile":
                y = re.sub(r"(?:[dt][ae]n|y?l[ae])$", "", tr_lower(ds[-1].asil))
                ic = [self.soz("soz", _duz(y), y, x.yer) if x is ds[-1] else x for x in ic]
            return once, [self._basla(liste, ic, [*g[k:], p], kosul)], True
        if hal == "da" and ds and not soru and re.match(r"(?:olsun|var|vardir|bulunsun|bulunur)$", f) and not (
                sonraki is not None and re.match(r"m[iu]", sonraki.f)):
            return once, [self._basla(liste, sonra, [*g[k:], p], kosul)], True
        # ---- koy, çıkar, boşalt
        if hal in ("yalin", "in") and _BOSALT.match(f) and all(_ICI.match(x.f) for x in ds):
            return once, [self._yeni(Islem("bosalt", liste), "cis", [*g[k:], p])], True
        if hal in ("daki", "dan") and (_CIKAR.match(f) or _BOSALT.match(f)) and ds and all(
                _ICI.match(x.f) or _GENEL.match(x.f) for x in ds) and any(_ICI.match(x.f) for x in ds):
            return once, [self._yeni(Islem("bosalt", liste), "cis", [*g[k:], p])], True
        if hal == "dan" and any(x.f in ("rastgele", "rasgele") for x in ds) and (
                _CIKAR.match(f) or self.fiil(f) in ("yaz", "tut")) and all(
                x.f in ("rastgele", "rasgele", "birini", "birisini", "tanesini") or _GENEL.match(x.f) for x in ds):
            if self.fiil(f) in ("yaz", "tut"):
                return once, [self._yeni(Islem("deger", liste, kip="rastgele"), "canta", g[k:])], False
            return once, [self._yeni(Islem("cikar", liste, kip="rastgele"), "cis", [*g[k:], p])], True
        if (hal == "a" and _EKLE.match(f)) or (hal in ("dan", "daki") and _CIKAR.match(f)):
            tur2 = "ekle" if hal == "a" else "cikar"
            a = k if ds else self._on(once)
            ic, bel = (sonra, tur2 == "cikar") if ds else (once[a:], True)
            parcalar, bag = self._parcala(ic)
            if bag == "veya":
                raise Olmaz(f"“{' '.join(x.asil for x in ic if x.tur != 'ayrac')}”: hangisini, anlayamadım; şansa bağlıysa “rastgele birini” de")
            if tur2 == "ekle" and ds:
                self._ogren(parcalar)
            return g[:a], [self._yeni(Islem(tur2, liste, parcalar, belirtili=bel), "cis", [*g[a:], p])], True
        # ---- değerler
        if self.fiil(f) or self.biten(f) or (kadar and not ds):
            ds2 = self._deger_sozu(liste, hal, sonra, self.fiil(f) in ("yaz", "tut"))
            if ds2 is not None:
                x, son = ds2
                return [*once, self._yeni(x, "canta", g[k:k + 1 + son]), *sonra[son:]], [], False
        return None

    def _yeri(self, g: list[Any]) -> int | None:
        return max((i for i, x in enumerate(g) if x.tur == "cad"), default=None)

    def _dolu(self, g: list[Any]) -> list[Any]:
        return [x for x in g if x.tur not in ("ayrac", "ek") and (x.f not in _ONEMSIZ or tr_lower(x.asil) == "o")]

    @staticmethod
    def _on(g: list[Any]) -> int:
        """İçindekilerin başladığı yer: "3 kere elmayı …", ", ve iksiri …"."""
        a = max((i + 1 for i, x in enumerate(g) if x.f in ("kere", "kez", "defa")), default=0)
        while a < len(g) and (g[a].tur == "ayrac" or g[a].f in ("ve", "sonra", "ardindan", "eger", "de", "da")):
            a += 1
        return a

    def _adsiz(self, g: list[Any], p: Any, son_liste: int) -> tuple[list[Any], list[Any], bool] | None:
        """Listenin adı söylenmeden: "iksiri çıkar", "anahtarım varsa". Yalnız bildiğim bir şeyse ve hangi liste belliyse."""
        f = p.f
        a = self._on(g)
        ic = g[a:]
        d = self._dolu(ic)
        liste = son_liste if son_liste >= 0 else 0 if len(self.listeler) == 1 else -1
        if not d or liste < 0 or any(x.tur not in ("soz", "tirnak") for x in d):
            return None
        if self.fiil(f) == "yaz" and d[0].f == "kac":  # "kaç iksirim var yaz"
            kalan = [x for x in d[1:] if not re.match(r"var|oldugunu|kald", x.f)]
            if kalan and self._bilinen_mi(kalan):
                return g[:a], [self._yeni(Islem("deger", liste, [(1, kalan)], kip="kac"), "canta", ic)], False
            return None
        kosul = _VAR.match(f) or _YOK.match(f)
        if not (kosul or _CIKAR_ACIK.match(f) or (_EKLE_ACIK.match(f) and son_liste >= 0)):
            return None
        parcalar, bag = self._parcala(ic)
        bilinen = bool(parcalar) and all(self._bilinen_mi(x) for _, x in parcalar)
        if not bilinen and not (kosul and son_liste >= 0 and self._icerik_mi(ic)):
            return None
        if kosul:
            return g[:a], [self._yeni(self._bakis(liste, ic, bool(_YOK.match(f))), "ckosul", [*ic, p])], True
        tur = "ekle" if _EKLE_ACIK.match(f) else "cikar"
        return g[:a], [self._yeni(Islem(tur, liste, parcalar, bag, belirtili=True), "cis", [*ic, p])], True

    def _basla(self, liste: int, ic: list[Any], kaynak: list[Any], kosul: bool) -> Any:
        parcalar, bag = self._parcala(ic)
        if bag == "veya":
            raise Olmaz(f"“{' '.join(x.asil for x in kaynak if x.tur != 'ayrac')}”: başta hangisi var, anlayamadım")
        self._ogren(parcalar)
        x = self.listeler[liste]
        if kosul or x.basladi:  # "evet dersem çantamda kılıç olsun": başlangıç değil
            return self._yeni(Islem("ekle" if parcalar else "bosalt", liste, parcalar), "cis", kaynak)
        x.basladi = True
        return self._yeni(Islem("basla", liste, parcalar), "cis", kaynak)

    def _parcala(self, ic: list[Any]) -> tuple[list[tuple[int, list[Any]]], str]:
        """"2 iksir, sihirli kılıç ve elma" → [(2, iksir), (1, sihirli kılıç), (1, elma)]."""
        out: list[tuple[int, list[Any]]] = []
        bag, kac = "ve", 1
        soz: list[Any] = []
        def bitir() -> None:
            nonlocal kac, soz
            if soz:
                out.append((kac, soz))
            kac, soz = 1, []
        for i, p in enumerate(ic):
            if p.tur == "ayrac" or (p.tur == "soz" and p.f in _AYIRAN):
                bitir()
                if p.f in ("ya", "yada", "veya", "veyahut"):
                    bag = "veya"
                elif p.f == "ne":
                    bag = "ne"
            elif p.tur == "ek":
                continue
            elif p.tur == "soz" and not soz and p.f != "bir" and isinstance(n := self.sayi(p.f), int) and i + 1 < len(ic) and ic[i + 1].tur != "ayrac":
                if not 1 <= n <= EN_COK:
                    raise Olmaz(f"bir seferde en az 1, en çok {EN_COK} tane koyabilirim")
                kac = n
            elif not (p.tur == "soz" and p.f in _ONEMSIZ and not (tr_lower(p.asil) == "o" or soz)):
                soz.append(p)
        bitir()
        return out, bag

    def _bakis(self, liste: int, ic: list[Any], olumsuz: bool) -> Islem:
        """"iksir (varsa)", "3 eşya", "2'den fazla eşya", "hiçbir şey"."""
        d = self._dolu(ic)
        yazi = " ".join(x.asil for x in ic if x.tur != "ayrac")
        x = Islem("kosul", liste, olumsuz=olumsuz)
        if all(_GENEL.match(p.f) or p.f in ("hic", "hicbir", "bos") for p in d):
            if len(d) == 1 and _GENEL.match(d[0].f) and any(p.f in ("o", "bu") for p in ic):
                x.parcalar = [(1, d)]  # "o eşya yoksa"
                return x
            x.oran = ("==" if olumsuz else ">", 0)
            return x
        n = next((v for p in d if p.tur == "soz" and isinstance(v := self.sayi(p.f), int)), None)
        kiyas = next((p.f for p in d if p.f in ("az", "fazla", "cok", "en", "tam")), "")
        if n is not None:
            sozler = [p.f for p in d]
            if "en" in sozler:
                op = ">=" if "az" in sozler else "<="
            else:
                op = {"fazla": ">", "cok": ">", "az": "<", "tam": "=="}.get(kiyas, ">=")
            kalan = [p for p in d if self.sayi(p.f) is None and p.f not in ("az", "fazla", "cok", "en", "tam")]
            if olumsuz:
                op = {">=": "<", "<": ">=", ">": "<=", "<=": ">", "==": "!="}[op]
            x.oran, x.olumsuz = (op, n), False
            if kalan and not all(_GENEL.match(p.f) for p in kalan):
                x.parcalar = [(1, kalan)]
            return x
        x.parcalar, x.bag = self._parcala(ic)
        if not x.parcalar:
            raise Olmaz(f"“{yazi}” koşulunu anlayamadım")
        if x.bag == "ne":
            x.bag, x.olumsuz = "ve", True
        elif olumsuz and x.bag == "ve" and len(x.parcalar) > 1:
            a = " ".join(p.asil for p in x.parcalar[0][1])
            raise Olmaz(f"“{yazi}” yoksa: hiçbiri yoksa mı, biri eksikse mi? Hiçbiriyse “ne {a} ne … varsa”, biri eksikse “{a} ya da … yoksa” de")
        return x

    def _deger_sozu(self, liste: int, hal: str, sonra: list[Any], yaz: bool) -> tuple[Islem, int] | None:
        """Liste adıyla başlayan değer ve kaç söz tuttuğu: "çantamı", "çantamdaki eşya sayısını", "çantamda kaç eşya olduğunu"."""
        son = next((i for i, x in enumerate(sonra) if x.tur == "ayrac" or x.f == "ve" or x.tur in ("cad", "tirnak")), len(sonra))
        g = [x for x in sonra[:son] if x.tur != "ek"]
        f = [x.f for x in g if x.f not in ("bana", "ekrana", "tane", "tum", "butun", "simdi")]
        if hal in ("da", "daki", "in") and f and (f[0] == "kac" or re.match(r"sayis[iu]", f[-1])):
            konu = [x for x in g if x.f != "kac" and not re.match(r"sayis[iu]|var|oldugu|kald|bulundug|tane$|icinde", x.f)]
            if all(_GENEL.match(x.f) for x in konu):
                return Islem("deger", liste, kip="boy"), son
            return Islem("deger", liste, [(1, konu)], kip="kac"), son
        if not yaz:
            return None
        alt = f[-2:] in (["alt", "alta"], ["tek", "tek"], ["satir", "satir"])
        f = f[:-2] if alt else f
        kip = "altalta" if alt else "hepsi"
        if hal == "yalin" and not f:
            return Islem("deger", liste, kip=kip), son
        if hal in ("in", "yalin", "daki") and all(_ICI.match(x) or _GENEL.match(x) or x == "ne" or re.match(r"var|oldugu", x) for x in f):
            return Islem("deger", liste, kip="altalta" if "her" in f and f[-1] != "sey" and any(re.match(r"esya|urun|oge|eleman", x) for x in f) else kip), son
        if hal == "da" and f and all(_ICI.match(x) or _GENEL.match(x) or re.match(r"(?:ne|neler|hangi|var|vars[ae])$|oldugu|bulundug|kald", x) for x in f):
            return Islem("deger", liste, kip=kip), son
        if hal in ("in", "daki") and f:
            return Islem("deger", liste, [(1, g)], kip="islev"), son
        return None

    # ---------------------------------------------------------------- içindekilerin adı
    def _ogren(self, parcalar: list[tuple[int, list[Any]]]) -> None:
        for _, g in parcalar:
            if all(p.tur in ("soz", "tirnak") for p in g) and not any(_GENEL.match(p.f) or _VERILEN.match(p.f) for p in g):
                y = " ".join(self._yazilisi(p) for p in g)
                if y not in self.bilinen:
                    self.bilinen.append(y)

    def _yazilisi(self, p: Any) -> str:
        """"Ali" özel addır, büyük kalır; cümle başındaki "İksir" ise iksirdir."""
        if p.tur == "tirnak":
            return str(p.asil)
        a = re.sub(r"['’].*$", "", p.asil)
        return tr_lower(a) if id(p) in self._ilkler else a

    def _esi(self, g: list[Any]) -> str:
        """Bildiklerimden hangisi: "kılıcı", "kılıcım" → "kılıç"."""
        soz = [_duz(self._yazilisi(p)) for p in g]
        for b in self.bilinen:
            if _duz(b).split() == soz:
                return b
        for b in self.bilinen:
            k = _duz(b).split()
            if len(k) == len(soz) and k[:-1] == soz[:-1]:
                d = k[-1]
                if any(re.fullmatch(re.escape(y) + r"(?:(?:[iu]m|m|[iu]n|n)?(?:[yn]?[iu])?)", soz[-1]) for y in (
                        d, d[:-1] + {"k": "g", "p": "b", "t": "d"}.get(d[-1], d[-1]))):
                    return b
        return ""

    def _bilinen_mi(self, g: list[Any]) -> bool:
        return bool(self._esi(g))

    def adi(self, g: list[Any], belirtili: bool) -> str:
        """İçine konan şeyin programdaki adı."""
        if len(g) == 1 and g[0].tur == "tirnak":
            return str(g[0].asil)
        if y := self._esi(g):
            return y
        asil = [self._yazilisi(p) for p in g]
        ekli = belirtili and "'" not in g[-1].asil and "’" not in g[-1].asil
        return " ".join([*asil[:-1], belirtisiz(asil[-1], len(asil) > 1) if ekli else asil[-1]])


def belirtisiz(a: str, tamlama: bool = False) -> str:
    """"kılıcı" → "kılıç", "elmayı" → "elma", "iksirini" → "iksiri" ("can iksirini")."""
    if tamlama and re.search(r"[ıiuü]n[ıiuü]$", a):
        return a[:-2]
    if a == "suyu":
        return "su"
    if re.search(r"[aeıioöuü]y[ıiuü]$", a) and len(a) > 4:
        return a[:-2]
    if not re.search(r"[^aeıioöuü][ıiuü]$", a) or len(a) < 4:
        return a
    k = a[:-1]
    return k[:-1] + {"ğ": "k", "c": "ç", "b": "p"}.get(k[-1], k[-1])


# ---------------------------------------------------------------- işler → program düğümleri

def _sozunden(o: Any, b: Bulucu, x: Islem, g: list[Any], cikar: bool = False) -> tuple[list[Dugum], Dugum]:
    """İçindekinin değeri: tarifte adı geçen şey, sorduğum cevap ya da rastgele seçilen. (önce yapılacaklar, değer)"""
    sec = next((p for p in g if p.tur == "secenek"), None)
    if sec is not None:
        if len(g) > 1 or cikar:
            raise Olmaz(f"“{' '.join(p.asil for p in g)}” ile neyi kastettiğini anlayamadım")
        d = o._tut([sec])[0].veri
        return [d], ("ad", d[1])
    if not b._bilinen_mi(g) and (ad := verilen(o, g)):
        return [], ("ad", ad)
    if any(p.tur not in ("soz", "tirnak") for p in g) or _GENEL.match(g[-1].f) or any(p.tur == "soz" and _VERILEN.match(p.f) for p in g):
        raise Olmaz(f"“{' '.join(p.asil for p in g)}” hangisi, anlayamadım; önce sorulan bir şeyse sorusunu ondan önce söyle")
    return [], ("metin", b.adi(g, x.belirtili))


def verilen(o: Any, g: list[Any]) -> str:
    """"yazdığım şey", "cevabım", "onu", "eşyayı", "adımı": sorduğum ya da seçtiğim şeyin değişkeni."""
    d = [p for p in g if p.tur == "soz" and p.f not in _ONEMSIZ - {"o"}]
    f = [p.f for p in d]
    if any(p.tur == "tirnak" for p in g):
        return ""
    if not f or f in (["o"], ["onu"], ["bunu"], ["sunu"], ["ondan"]):
        return str(o.son_alinan)
    if f[0] == "o" or f[0] in ("bu", "ayni"):
        f = f[1:]
    if re.match(r"sectigin|secilen|cikan|tuttugun", f[0]):
        return str(o.tutulan[-1][0]) if o.tutulan else ""
    t = " ".join(f)
    for ad, kok in reversed(o.sorulan):
        if any(_ayni(t, k) for k in {kok, kok.split()[-1]}):
            return str(ad)
    if _VERILEN.match(f[0]) or (len(f) == 1 and _GENEL.match(f[0])):
        return str(o.son_alinan)
    return ""


def _ayni(soz: str, kok: str) -> bool:
    y = {kok, kok[:-1] + {"k": "g", "p": "b", "t": "d"}.get(kok[-1], kok[-1])}
    return any(re.fullmatch(re.escape(k) + r"(?:[iu]m|m|[iu]n|n|s[iu]|[iu])?(?:[yn]?[iu])?", soz) for k in y)


def isle(o: Any, b: Bulucu, x: Islem) -> list[tuple[str, Any]]:
    """Liste işinin okuyucudaki karşılığı: (iş türü, verisi)."""
    ad = b.listeler[x.liste].ad
    if x.tur == "bosalt":
        return [("deger", (ad, "bosalt", None))]
    if x.kip == "rastgele":  # "çantamdan rastgele bir eşya çıkar"
        s = o._ad("secilen")
        o.tutulan.append((s, "metin", "seçtiğim"))
        o.son_alinan = s
        return [("deger", (ad, "cikar", ("ad", s), ("listeden", s, ad)))]
    parcalar = x.parcalar
    if not parcalar and x.tur != "basla":
        parcalar = [(1, [])]
    out: list[tuple[str, Any]] = []
    icerik: list[Dugum] = []
    for kac, g in parcalar:
        if not g and not o.son_alinan:
            raise Olmaz(f"“{b.listeler[x.liste].yazi}”: neyi {'ekleyeceğimi' if x.tur == 'ekle' else 'çıkaracağımı'} söylemedin")
        once, v = _sozunden(o, b, x, g, x.tur == "cikar")
        icerik += [v] * kac
        if x.tur != "basla":
            out += [("deger", (ad, x.tur, v, *(once if i == 0 else []))) for i in range(kac)]
    if x.tur == "basla":
        if any(v[0] == "ad" for v in icerik):
            raise Olmaz(f"“{b.listeler[x.liste].yazi}” başta ne olsun, anlayamadım (ör. “boş olsun”)")
        return [("deger", (ad, "=", ("liste", icerik)))]
    return out


def kosula(o: Any, b: Bulucu, x: Islem) -> Dugum:
    lst: Dugum = ("ad", b.listeler[x.liste].ad)
    if x.oran is not None:
        ne: Dugum = ("boy", lst) if not x.parcalar else ("kac", lst, _sozunden(o, b, x, x.parcalar[0][1], True)[1])
        return (x.oran[0], ne, ("sayi", x.oran[1]))
    k: Dugum | None = None
    bag = x.bag if x.bag == "veya" else "ve"
    for kac, g in x.parcalar:
        v = _sozunden(o, b, x, g, True)[1]
        y: Dugum = ("icinde", lst, v) if kac == 1 else (">=", ("kac", lst, v), ("sayi", kac))
        if x.olumsuz:
            y = ("degil", y)
        k = y if k is None else (bag, k, y)
    assert k is not None
    return k


def degere(o: Any, b: Bulucu, x: Islem) -> Dugum:
    ad = b.listeler[x.liste].ad
    lst: Dugum = ("ad", ad)
    if x.kip == "boy":
        return ("boy", lst)
    if x.kip == "kac":
        return ("kac", lst, _sozunden(o, b, x, x.parcalar[0][1], True)[1])
    if x.kip == "rastgele":
        s = o._ad("secilen")
        o.tutulan.append((s, "metin", "seçtiğim"))
        o.son_alinan = s
        return ("listeden", s, ad)
    if x.kip == "islev":  # "listedeki sayıların toplamını"
        soz = " ".join(tr_lower(p.asil) for p in x.parcalar[0][1])
        v = o._listeden(ad, re.sub(r"^(?:sayi|say[ıi])\w* ", "", _duz(soz)))
        if v is None:
            o.bilinmeyen += [p.asil for p in x.parcalar[0][1]]
            raise Olmaz(f"“{b.listeler[x.liste].yazi}” içindekilerin “{soz}” ne demek, anlayamadım")
        if o._turu(v) == "sayi":
            o._sayi_yap(*(a for a, _ in o.sorulan))
        return v
    return ("altalta" if x.kip == "altalta" else "birles", lst)


def etiket(b: Bulucu, x: Islem) -> str:
    """Yazılan değerin başlığı."""
    y = b.listeler[x.liste].yazi
    if x.kip == "boy":
        return "Kaç tane:"
    if x.kip == "kac":
        return f"Kaç {b.adi(x.parcalar[0][1], False)}:"
    if x.kip == "rastgele":
        return "Seçtiğim:"
    if x.kip == "islev":
        s = belirtisiz(tr_lower(x.parcalar[0][1][-1].asil), True)
        return s[:1].replace("i", "İ").upper() + s[1:] + ":"
    return y[:1].replace("i", "İ").upper() + y[1:] + ":"


def listeli(k: Dugum) -> bool:
    """Koşul bir listenin içine mi bakıyor?"""
    return any(d[0] in ("icinde", "boy", "kac") for d in dugumler(k))


def ayrik(a: Dugum, b: Dugum) -> bool:
    """İki liste koşulu birlikte tutabilir mi? "iksir varsa …, kılıç varsa …" evet; "iksir varsa …, iksir yoksa …" hayır."""
    def yalin(k: Dugum) -> Dugum:
        return k[1] if k[0] == "degil" else k
    if yalin(a) == yalin(b):
        return False
    return not (yalin(a)[0] in _KIYAS and yalin(b)[0] in _KIYAS and yalin(a)[1] == yalin(b)[1]) and not any(
        k[0] == "==" and k[1][0] == "boy" for k in (a, b))


_KIYAS = ("==", "!=", "<", ">", "<=", ">=")

__all__ = ["Bulucu", "Islem", "Liste", "ayrik", "belirtisiz", "degere", "etiket", "isle", "kosula", "listeli", "verilen"]
