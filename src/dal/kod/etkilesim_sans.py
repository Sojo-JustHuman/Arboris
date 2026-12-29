"""Şansa bağlı işler: "yüzde 50 ihtimalle …, değilse …", "üçte bir ihtimalle", "yüzde 70 elma, yüzde 30 armut".

Pay, tarifte bir **koşul** gibi durur: "yüzde 50 ihtimalle", "6 gelirse" ile aynı yerdedir ve "değilse"si aynı kurallarla
bağlanır. ``Bulucu`` payları tek bir söze çevirir; ``indir`` kurulan programda onları rastgele bir sayıya ve o sayıya bakan
koşullara dönüştürür. Birbirinin yerine geçen paylar **tek** bir çekilişe bakar: "yüzde 30 …, yüzde 30 …, değilse …"
durumlarının ikisi birden olamaz. Toplamı 100 etmeyen ve kalanı söylenmeyen paylarda ne istendiği sorulur.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: kod.cumle, kod.etkilesim
    Kullananlar: kod.etkilesim_cevap, kod.etkilesim_oku
"""

from __future__ import annotations

import re
from collections.abc import Callable
from fractions import Fraction
from math import lcm
from typing import Any

from dal.kod.cumle import Olmaz
from dal.kod.etkilesim import Dugum, dugumler

_IHTIMAL = re.compile(r"(?:ihtimal|olasilik|sans)(?P<ek>l[ae])?$")
_PAYDA = {"ikide": 2, "ucte": 3, "dortte": 4, "beste": 5, "altida": 6, "yedide": 7, "sekizde": 8, "dokuzda": 9, "onda": 10}
_AYIRAN = frozenset(("ve", "veya", "yada", "ya", "da"))


def pay_yaz(p: Fraction) -> str:
    """Payın kullanıcıya gösterilen hâli."""
    y = p * 100
    if y.denominator == 1:
        return f"yüzde {y.numerator}"
    return f"yüzde {float(y):g}".replace(".", ",") if (y * 10).denominator == 1 else f"{p.denominator} durumun {p.numerator} tanesinde,"


class Bulucu:
    """Söz listesindeki payları bulur. ``soz``: söz kuran sınıf, ``sayi``: sözden sayı, ``fiil``: fiilin işi ("yaz", "tut" …)."""

    def __init__(self, sozler: list[Any], soz: Any, sayi: Callable[[str], Any], fiil: Callable[[str], str],
                 kapsa: Callable[[list[Any]], Any], soz_degil: Callable[[str], bool]) -> None:
        self.s, self.soz, self.sayi, self.fiil, self.kapsa, self.soz_degil = sozler, soz, sayi, fiil, kapsa, soz_degil
        self.paylar: dict[str, tuple[Fraction, ...]] = {}  # paylı seçenek sözü → payları

    def cevir(self) -> list[Any]:
        s = self._paylari_bul()
        return self._ortak_fiil(self._payli_secenekler(s)) if any(p.tur == "sans" for p in s) else s

    # ---- "yüzde 50 ihtimalle", "%20 şansla", "3'te 1 ihtimalle", "kalan ihtimalle"
    def _pay(self, i: int) -> tuple[Fraction, int] | None:
        """``i``de başlayan pay ve bittiği yer; ardında "ihtimalle" aranmaz."""
        s = self.s
        if s[i].tur != "soz":
            return None
        if s[i].f == "yuzde" and i + 1 < len(s) and (n := self.sayi(s[i + 1].f)) is not None:
            if i + 2 < len(s) and s[i + 2].tur == "ek":  # "yüzde 20'si"
                return None
            return Fraction(str(n)) / 100, i + 2
        if s[i].f in _PAYDA and i + 1 < len(s) and isinstance(n := self.sayi(s[i + 1].f), int):
            return Fraction(n, _PAYDA[s[i].f]), i + 2
        if i + 2 < len(s) and s[i + 1].tur == "ek" and re.fullmatch(r"[td][ae]", s[i + 1].f) and isinstance(
                b := self.sayi(s[i].f), int) and b > 0 and isinstance(n := self.sayi(s[i + 2].f), int):
            return Fraction(n, b), i + 3
        return None

    def _ihtimal(self, i: int) -> int:
        """``i``de "ihtimalle", "şans ile" duruyorsa bittiği yer, yoksa 0."""
        s = self.s
        if i >= len(s) or s[i].tur != "soz" or (m := _IHTIMAL.match(s[i].f)) is None:
            return 0
        return i + 1 if m.group("ek") else i + 2 if i + 1 < len(s) and s[i + 1].f == "ile" else 0

    def _paylari_bul(self) -> list[Any]:
        s, out, i = self.s, [], 0
        yalin = self._yalin_paylar()
        while i < len(s):
            kalan = i
            while kalan < len(s) and s[kalan].tur == "soz" and s[kalan].f in ("geri", "kalan", "diger", "obur"):
                kalan += 1
            if kalan > i and (son := self._ihtimal(kalan)):  # "kalan ihtimalle"
                out.append(self.soz("soz", "degilse", "değilse", self.kapsa(s[i:son])))
                i = son
                continue
            p = self._pay(kalan) if kalan < len(s) else None
            son = (self._ihtimal(p[1]) or (p[1] if kalan in yalin else 0)) if p else 0
            if p is None or not son:
                out.append(s[i])
                i += 1
                continue
            if not 0 < p[0] <= 1:
                raise Olmaz(f"“{' '.join(x.asil for x in s[i:son])}” olamaz; ihtimal yüzde 0'dan büyük, en çok yüzde 100 olur")
            out.append(self.soz("sans", str(p[0]), " ".join(x.asil for x in s[i:son]), self.kapsa(s[i:son])))
            i = son
        return out

    def _yalin_paylar(self) -> set[int]:
        """"yüzde 70 elma, yüzde 30 armut": "ihtimalle" denmese de aynı cümledeki paylar 100 ediyorsa ihtimaldir."""
        out: set[int] = set()
        cumle: list[tuple[int, Fraction]] = []
        for i in range(len(self.s) + 1):
            if i == len(self.s) or self.s[i].f in (".", "\n", ";", "!", "?"):
                if len(cumle) > 1 and sum(p for _, p in cumle) == 1:
                    out |= {k for k, _ in cumle}
                cumle = []
            elif self.s[i].f == "yuzde" and (p := self._pay(i)) is not None:
                cumle.append((i, p[0]))
        return out

    # ---- "yüzde 70 elma, yüzde 30 armut yaz"
    def _is_mi(self, p: Any) -> str:
        return self.fiil(p.f) if p.tur == "soz" else ""

    def _payli_secenekler(self, s: list[Any]) -> list[Any]:
        out: list[Any] = []
        i = 0
        while i < len(s):
            paylar, adlar, j = [], [], i
            while j < len(s) and s[j].tur == "sans":
                k = j + 1
                while k < len(s) and s[k].tur in ("soz", "tirnak") and not self._is_mi(s[k]) and s[k].f not in (*_AYIRAN, "degilse", "yoksa"):
                    k += 1
                ad = s[j + 1:k]
                if not ad or any(x.tur == "soz" and (self.soz_degil(x.f) or self.sayi(x.f) is not None) for x in ad):
                    break
                paylar.append(Fraction(s[j].f))
                adlar.append(" ".join(x.asil for x in ad))
                j = k
                while k < len(s) and (s[k].f == "," or (s[k].tur == "soz" and s[k].f in _AYIRAN)):
                    k += 1
                if k == j or k >= len(s) or s[k].tur != "sans":
                    break
                j = k
            if len(paylar) > 1 and len(paylar) == len(adlar) and j < len(s) and self._is_mi(s[j]) in ("yaz", "tut"):
                if sum(paylar) != 1:
                    raise Olmaz(f"söylediğin payların toplamı {pay_yaz(sum(paylar, Fraction(0)))}; yüzde 100 olmalı")
                f = "\x00".join(adlar)
                self.paylar[f] = tuple(paylar)
                out.append(self.soz("secenek", f, ", ".join(adlar), self.kapsa(s[i:j])))
                i = j
                continue
            out.append(s[i])
            i += 1
        return out

    def _ortak_fiil(self, s: list[Any]) -> list[Any]:
        """"yüzde 30 ihtimalle kazandın, değilse kaybettin yaz": "yaz" iki söz için de söylenmiştir."""
        out: list[Any] = []
        for i, p in enumerate(s):
            out.append(p)
            if p.tur != "sans":
                continue
            k = i + 1
            while k < len(s) and s[k].tur in ("soz", "tirnak") and not self._is_mi(s[k]) and s[k].f not in ("degilse", "yoksa"):
                k += 1
            d = k + (k < len(s) and s[k].f == ",")
            if k == i + 1 or d >= len(s) or not (s[d].tur == "sans" or s[d].f in ("degilse", "yoksa")):
                continue
            son = next((x for x in s[d:] if (x.tur == "ayrac" and x.f != ",") or self._is_mi(x)), None)
            if son is not None and self._is_mi(son) == "yaz":
                s[k:k] = [self.soz("soz", "yaz", "yaz", s[k - 1].yer)]
        return out


# ---------------------------------------------------------------- koşul → çekiliş

def sansli(k: Dugum) -> bool:
    return bool(k[0] == "sans")


def pay(k: Dugum) -> Fraction:
    return Fraction(k[1])


def indir(govde: list[Dugum], ad: Callable[[str], str]) -> list[Dugum]:
    """``("sans", pay, sıra)`` koşullarını rastgele bir sayıya ve ona bakan koşullara çevirir."""
    if not any(sansli(d) for d in dugumler(govde)):
        return govde
    out: list[Dugum] = []
    for d in govde:
        if d[0] == "eger":
            kollar = [(k, indir(b, ad)) for k, b in d[1]]
            degilse = indir(d[2], ad) if d[2] is not None else None
            if sansli(kollar[0][0]):
                out += _cekilis(kollar, degilse, ad)
            else:
                out.append(("eger", kollar, degilse))
        elif d[0] == "dongu":
            out.append(("dongu", indir(d[1], ad)))
        elif d[0] == "kez":
            out.append((*d[:3], indir(d[3], ad), indir(d[4], ad) if d[4] is not None else None))
        elif d[0] == "aralik":
            out.append((*d[:5], indir(d[5], ad)))
        else:
            out.append(d)
    if any(sansli(d) for d in dugumler(out)):
        raise Olmaz("bir ihtimali başka bir koşulla birlikte okuyamadım; ihtimali ayrı bir cümlede söyler misin?")
    return out


def _cekilis(kollar: list[tuple[Dugum, list[Dugum]]], degilse: list[Dugum] | None, ad: Callable[[str], str]) -> list[Dugum]:
    toplam = sum((pay(k) for k, _ in kollar), Fraction(0))
    if toplam > 1:
        raise Olmaz(f"söylediğin ihtimallerin toplamı {pay_yaz(toplam)}; yüzde 100'ü geçemez")
    if toplam == 1 and degilse is not None:
        raise Olmaz("ihtimallerin toplamı zaten yüzde 100; “değilse”ye hiç sıra gelmez")
    if toplam < 1 and degilse is None and len(kollar) > 1:
        raise Olmaz(f"bu ihtimallerin toplamı {pay_yaz(toplam)}. Kalanında ne olacağını “değilse …” diye söyle; "
                    "birbirinden bağımsızlarsa her birini ayrı cümlede yaz")
    if len(kollar) == 1 and toplam == 1:
        return kollar[0][1]
    payda = lcm(*(pay(k).denominator for k, _ in kollar))
    payda = 100 if 100 % payda == 0 else payda
    a, ust, yeni = ad("sans"), Fraction(0), []
    for k, b in kollar:
        ust += pay(k)
        yeni.append((("<=", ("ad", a), ("sayi", int(ust * payda))), b))
    if toplam == 1:
        degilse = yeni.pop()[1]
    return [("rastgele", a, 1, payda), ("eger", yeni, degilse)]


def anlat(govde: list[Dugum]) -> tuple[set[str], dict[str, str], dict[str, str]]:
    """Çekilişler geri okunur: (çekiliş değişkenleri, koşul → "yüzde 30 ihtimalle", değişken → kalan pay)."""
    payda = {d[1]: d[3] for d in dugumler(govde) if d[0] == "rastgele" and re.fullmatch(r"sans\d*", d[1])}
    kosul: dict[str, str] = {}
    kalan: dict[str, str] = {}
    for d in dugumler(govde):
        if d[0] != "eger" or d[1][0][0][0] != "<=" or d[1][0][0][1][1] not in payda:
            continue
        a, onceki = d[1][0][0][1][1], 0
        for k, _ in d[1]:
            kosul[repr(k)] = f"{pay_yaz(Fraction(k[2][1] - onceki, payda[a]))} ihtimalle"
            onceki = k[2][1]
        kalan[a] = f"kalan {pay_yaz(Fraction(payda[a] - onceki, payda[a]))} ihtimalle"
    return set(payda), kosul, kalan


__all__ = ["Bulucu", "anlat", "indir", "pay", "pay_yaz", "sansli"]
