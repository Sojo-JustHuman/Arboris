"""Kullanıcının adlandırdığı değerler: "canım 100 olsun", "paramdan 15 düş", "canavarın canı 0 olursa".

Hangi adların kullanılacağını bilmez, tariften çıkarır: bir sayıyla başlatılan **ve** tarifte yeniden geçen ad bir
değerdir. Aynı adın iki sahibi olabilir ("canım", "canavarın canı"); sahibi belli olmayan söz tahminle birine
bağlanmaz. Türkçe eklerin çözümü burada, işlerin programa dizilmesi ``dal.kod.etkilesim_oku`` içindedir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.metin
    Kullananlar: kod.etkilesim_canta, kod.etkilesim_oku
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from dal.dil.metin import fold, tr_lower

BIRIM = re.compile(r"(?:altin|lira|tl|puan|birim|tane|adet|dolar|euro|kurus|kilo|litre|metre)$")
#: değeri artıran, azaltan, bir sayıya getiren fiiller; yalnız ortada bir değer varsa böyle okunurlar
ARTI = re.compile(r"(?:art[iı]r|arttir|yukselt|cogalt)(?:sin|[iu]r|ip)?$|art(?:sin|ar)?$|ekle(?:sin|r|nsin|yip)?$|kazan(?:sin|ir|dir|dirsin|ayim)?$")
EKSI = re.compile(r"(?:azalt|eksilt|dusur)(?:sin|sun|[iu]r|ip|up)?$|(?:azal|eksil)(?:sin|ir)?$|dus(?:sun|er|up)?$|kaybet(?:sin|tir|tirsin)?$|kaybeder$"
                  r"|harca(?:sin|r|yip)?$|cikar(?:sin|ir)?$|git(?:sin)?$|gider$|indir(?:sin|ir)?$")
ATA = re.compile(r"(?:olsun|sabitle(?:sin|nsin)?|esitle(?:sin)?|yap(?:sin)?|sifirla(?:sin|nsin)?|var|vardir|basla(?:sin|r|yalim|yayim)?)$")
OLUNCA = re.compile(r"(?:ol|bit|tuken|ulas|dus|in|cik|gec|var|kalma|kal)(?:y?[iu]nc[ae]|d[iu]g[iu]nda|t[iu]g[iu]nde|d[iu]g[iu]nde)$")

_AD_DEGIL = re.compile(r"(?:deneme|tahmin|sans|tur|soru|kere|kez|defa|sayi|rakam|cevap|cevab|aras|en|az|cok|fazla|kadar|ile|ve|veya|ya|da|yada"
                       r"|sonra|once|saniye|dakika|eger|toplam|degil|buyuk|kucuk|esit|yuzde|harf|kelime|secenek)$|(?:tahmin|deneme|cevab|sayi|soru|aras)\w*$")
_N_KOK = frozenset("altin benzin urun gun odun ekin yakin insulin vitamin buzun".split())  # noqa: SIM905
_M_KOK = frozenset("adim bolum verim yardim dilim egitim uretim donem tutum yasam sekizim birikim".split())  # noqa: SIM905
_SON_KUME = re.compile(r"(?:[rlnkfs][bcdfgjkpstz]|[aeiou][^aeiou])$")
_HAL = (r"(?:['’]?(?:l[ae]r)?(?:[iu]m[iu]z|[iu]m|m|[iu]n[iu]z|[iu]n|n|l[ae]r[iu]|s[iu]|[iu])?"
        r"(?:n[iu]n|[iu]n|[yn]?[iu]|[yn]?[ae]|n?d[ae]n?|t[ae]n?|yl[ae]|l[ae])?)$")
_SAHIP_DEGIL = frozenset("icin bugun yakin altin butun uzun son gun birden aniden neden hemen dun yarin".split())  # noqa: SIM905
_BEN = frozenset("benim kullanicinin oyuncunun".split())  # noqa: SIM905
_SEN = frozenset("senin sistemin bilgisayarin programin".split())  # noqa: SIM905


@dataclass
class Deger:
    ad: str  # programdaki değişken
    yazi: str  # kullanıcıya gösterilen ad
    bas: float  # başlangıcı
    kokler: tuple[str, ...]
    sahip: str = ""  # "ben" | "sen" | "canavar" | "üyelik" | "" (söylenmemiş)
    nitelikli: bool = False  # sahibi değil niteleyeni: "üyelik ücreti"


def _duz(s: str) -> str:
    return fold(tr_lower(s))


def _sert(k: str) -> str:
    return k[:-1] + {"ğ": "k", "c": "ç", "b": "p", "g": "k"}.get(k[-1], k[-1]) if len(k) > 2 else k


def kokler(asil: str) -> list[str]:
    """"canım" → can, canım; "sağlığı" → sağlık, sağlığı. Hangisinin gerçek ad olduğu yalnız sözden
    bilinmez ("kalem", "kalem"im değil kalem): gösterilen ad için ``Bulucu`` tarifteki kullanıma bakar."""
    a, f = re.sub(r"['’].*$", "", tr_lower(asil)), ""
    f = _duz(a)
    out: list[str] = []
    if re.search(r"[aeıioöuü][mn]$", a) and f not in (_M_KOK if a[-1] == "m" else _N_KOK):
        out = [a[:-1]] if a[-2] in "aeoö" else [a[:-2], a[:-1]]
        out = [k for k in out if len(k) > 2 or a[-1] == "m"]  # "can": "ca" diye bir ad olmaz
    elif re.search(r"[aeıioöuü]s[ıiuü]$", a):
        out = [a[:-2]]
    elif re.search(r"[ıiuü]$", a) and len(a) > 3:
        out = [a[:-1]]
    out = [_sert(k) if k[-1] not in "aeıioöuü" else k for k in out if len(k) > 1]
    if len(out) == 2 and not _SON_KUME.search(_duz(out[0])):  # "enerjim": "enerj" diye bir ad olmaz
        out = out[::-1]
    elif len(out) == 1 and a[-1] in "ıiuü" and a[-2] != "s" and not _SON_KUME.search(_duz(out[0])):
        out = []  # "enerji", "mermi"
    return list(dict.fromkeys([*out, a]))


def ayni_ad(f: str, kok: tuple[str, ...]) -> bool:
    """"canımdan", "canı", "can" ile "canım" aynı ad mı?"""
    for k in kok:
        d = _duz(k)
        yumusak = {d, d[:-1] + {"k": "g", "p": "b", "t": "d"}.get(d[-1], d[-1])}
        if any(re.match(re.escape(y) + _HAL, f) for y in yumusak):
            return True
    return False


def _isaret(asil: str) -> bool:
    """"şu", "şunu": harfleri sadeleşince "su" ile karışır."""
    return tr_lower(asil).startswith("şu") and len(asil) < 6


def sahibi(onceki: str) -> str:
    """Önündeki tamlayan: "benim", "bilgisayarın", "canavarın"."""
    if onceki in _BEN:
        return "ben"
    if onceki in _SEN:
        return "sen"
    m = re.fullmatch(r"(\w{3,}?)n?[iu]n", onceki)
    return m.group(1) if m and onceki not in _SAHIP_DEGIL and not (ATA.match(onceki) or ARTI.match(onceki) or EKSI.match(onceki)) else ""


def _ekten(f: str, kok: tuple[str, ...]) -> str:
    """"canım" benim; "canı" kimin, belli değil."""
    k = min((_duz(x) for x in kok), key=len)
    return "ben" if re.match(re.escape(k[:-1]) + r"\w[iu]?m(?:$|[iu]|[ae]|d[ae])", f) and not f.endswith("m" * 2) else ""


_NITELIK = frozenset("kalan mevcut toplam yeni guncel simdiki".split())  # noqa: SIM905


class Bulucu:
    """Sözlerin içinden değerleri bulur. ``sayi``: sözün sayı karşılığı, ``fiil``: söz bir iş mi bitiriyor, ``bos``: anlamı
    taşımayan sözler (okuyucunun kendi bilgileri; burada yinelenmez)."""

    def __init__(self, s: list[tuple[str, str, str]], sayi: Callable[[str], float | None], fiil: Callable[[str], str],
                 bos: frozenset[str]) -> None:
        self.s, self.sayi, self.fiil, self.bos = s, sayi, fiil, bos
        self.degerler: list[Deger] = []

    def _ad_olur(self, j: int) -> bool:
        if not 0 <= j < len(self.s):
            return False
        t, f, asil = self.s[j]
        if f == "toplam" and j + 2 < len(self.s) and self.sayi(self.s[j + 1][1]) is not None and ATA.match(self.s[j + 2][1]):
            return True  # "toplam 0 olsun": başka yerde bir nitelemedir ("toplam puan"), burada kullanıcının sayacı
        return (t == "soz" and len(f) > 1 and (f not in self.bos or tr_lower(asil) == "su") and self.sayi(f) is None and not _AD_DEGIL.match(f)
                and not self.fiil(f) and not EKSI.match(f) and not ARTI.match(f) and not ATA.match(f)
                and not re.search(r"(?:s[ae]|d[ae]n|nc[ae])$", f))

    def _degisiyor(self, r: int) -> bool:
        """Bu sözün hemen ardında onu değiştiren bir fiil var mı?"""
        for t, f, _ in self.s[r + 1:r + 7]:
            if t == "ayrac":
                return False
            if t == "soz" and (ARTI.match(f) or EKSI.match(f)):
                return True
            if t == "soz" and (self.fiil(f) or re.search(r"s[ae]$", f)):
                return False
        return False

    def bul(self) -> list[Deger]:
        s = self.s
        for i, (t, f, _) in enumerate(s):
            if t != "soz" or f == "bir" or (n := self.sayi(f)) is None:
                continue
            k, dir_ = i + 1, False
            while k < len(s) and s[k][0] == "ek":
                dir_ = dir_ or bool(re.fullmatch(r"[dt][iu]r", s[k][1]))
                if not dir_:
                    break
                k += 1
            if k < len(s) and s[k][0] == "ek":
                continue  # "10'dan …"
            sonraki = self._ad_olur(i + 1) and i + 2 < len(s) and bool(ATA.match(s[i + 2][1])) and not BIRIM.match(s[i + 1][1])
            if not sonraki and k < len(s) and s[k][0] == "soz" and BIRIM.match(s[k][1]) and self._ad_olur(i - 1):
                k += 1
            if sonraki:
                j, k = i + 1, i + 2
            elif self._ad_olur(i - 1):
                j = i - 1
            elif self._ad_olur(i + 1) and i + 2 < len(s) and (ATA.match(s[i + 2][1]) or s[i + 2][1] == "ile"):
                j, k = i + 1, i + 2  # "50 altınım var", "50 altın ile başla"
            elif i > 1 and re.match(r"sayis[iu]", s[i - 1][1]) and self._ad_olur(i - 2):
                j = i - 2  # "gün sayısı 1 olsun"
            else:
                continue
            bitis = s[k][1] if k < len(s) else "."
            guclu = dir_ or bool(ATA.match(bitis)) or (bitis == "ile" and k + 1 < len(s) and s[k + 1][1].startswith("basla"))
            guclu = guclu or self._zincir(j, k)
            zayif = k >= len(s) or s[k][0] == "ayrac" or bitis == "ve" or self._ad_olur(k)
            if not (guclu or zayif):
                continue
            self._ekle(j, i, n, guclu)
        return self.degerler

    def _zincir(self, j: int, k: int) -> bool:
        """"sağlığım 100, enerjim 50 olsun" ya da başlı başına bir cümle: "Sağlığım 100, enerjim 50." """
        s, bas, son = self.s, min(j, k), k
        while son < len(s) and (s[son][0] != "ayrac" or s[son][1] == ",") and not ATA.match(s[son][1]):
            t, f, _ = s[son]
            if not (t == "ayrac" or f == "ve" or f in _BEN or f in _SEN or sahibi(f) or self.sayi(f) is not None or BIRIM.match(f) or self._ad_olur(son)):
                return False
            son += 1
        if son < len(s) and ATA.match(s[son][1]):
            return True
        while bas and s[bas - 1][0] != "ayrac":
            bas -= 1
        return sum(self.sayi(f) is not None for _, f, _ in s[bas:son]) >= 1 and son - bas >= 2 and all(
            self.sayi(f) is not None or self._ad_olur(x) or t == "ayrac" or f in self.bos or BIRIM.match(f)
            for x, (t, f, _) in enumerate(s[bas:son], bas))

    def _ekle(self, j: int, i: int, n: float, guclu: bool) -> None:
        s = self.s
        kok = tuple(kokler(s[j][2]))
        gecen = [r for r, (t, f, asil) in enumerate(s) if r != j and t == "soz" and ayni_ad(f, kok) and not _isaret(asil)]
        degisen = any(self._degisiyor(r) or (r and self.sayi(s[r - 1][1]) is not None and self._degisiyor(r - 1)) for r in gecen)
        if not gecen or not (guclu or degisen) or (s[j][1].startswith("hak") and not degisen):
            return
        if any(self.fiil(next((f for t, f, _ in s[r + 1:r + 3] if f not in self.bos or self.fiil(f)), "")) == "sor" for r in gecen):
            return  # sorulan bir şeyin adı
        on = j - 1 if j < i else i - 1
        sahip = sahibi(s[on][1]) if on >= 0 and s[on][0] == "soz" and (
            s[on][1] in _BEN or s[on][1] in _SEN or self._ad_olur(on)) else ""
        niteleyen = ""
        if not sahip and self._ad_olur(on) and s[on][1] not in _NITELIK and (on == 0 or s[on - 1][0] == "ayrac" or s[on - 1][1] in (
                "ve", "basta", "baslangicta") or ATA.match(s[on - 1][1]) or self.sayi(s[on - 1][1]) is not None):
            sahip = niteleyen = s[on][1]  # "üyelik ücreti", "kasadaki para", "boş yer"
        sahip = sahip or _ekten(s[j][1], kok)
        if any(d.sahip == sahip and ayni_ad(s[j][1], d.kokler) for d in self.degerler):
            return
        yalin = {tr_lower(asil) for r, (t, _, asil) in enumerate(s) if t == "soz" and not (r and sahibi(s[r - 1][1]))}
        yazi = next((k for k in kok[:-1] if k in yalin), kok[-1])  # tarifte yalın geçmiyorsa kullanıcının kendi sözü
        kok = (yazi, *(k for k in kok if k != yazi))
        if sahip == "sen":
            yazi = f"programın {s[j][2]}"
        elif sahip not in ("", "ben") or (sahip == "ben" and s[on][1] in _BEN and s[on][1] != "benim"):
            yazi = f"{tr_lower(s[on][2])} {tr_lower(s[j][2])}"
        self.degerler.append(Deger("", yazi, n, kok, sahip, bool(niteleyen)))

    def hangisi(self, r: int, sahip: str) -> Deger | None:
        """``r``deki söz hangi değer? ``sahip``: önünde söylenen tamlayan."""
        s = self.s
        t, f, asil = s[r]
        if t != "soz" or _isaret(asil) or (r and s[r - 1][1] in ("her", "bu", "hangi") and s[r - 1][0] == "soz"):
            return None
        if re.match(r"alt[iu]?n", f) and r and (s[r - 1][0] == "ek" or s[r - 1][1] in ("veya", "ve")) and re.search(r"[ae]$|d[ae]n?$", f):
            return None  # "0'ın altında"
        uyan = [d for d in self.degerler if ayni_ad(f, d.kokler)]
        if not uyan:
            return None
        sahip = sahip or (_ekten(f, uyan[0].kokler) if len(uyan) > 1 else "")
        if sahip:
            tam = [d for d in uyan if d.sahip == sahip] or [d for d in uyan if not d.sahip or (sahip == "ben" and len(uyan) == 1)]
            return tam[0] if len(tam) == 1 else None
        return uyan[0] if len(uyan) == 1 else None


__all__ = ["ARTI", "ATA", "BIRIM", "EKSI", "OLUNCA", "Bulucu", "Deger", "ayni_ad", "kokler", "sahibi"]
