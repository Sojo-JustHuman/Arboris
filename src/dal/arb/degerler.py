"""Dilin değerleri ve yazıya dökülmeleri.

sayı: int ya da float · metin: str · mantık: bool · boş: None · liste: list
belirsiz: BELIRSIZ (tek nesne)

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: arb.yazici
    Kullananlar: arb.calistirici, arb.dokunus, arb.islemler, arb.yol
"""
import math
from fractions import Fraction

from .yazici import metin_kacisi, sayi_yazimi


class _Belirsiz:
    __slots__ = ()

    def __repr__(self):
        return "belirsiz"

    def __bool__(self):  # hiçbir yerde sessizce doğru ya da yanlış sayılmaz
        raise TypeError("belirsiz, doğru ya da yanlış sayılamaz")


BELIRSIZ = _Belirsiz()


def sayi_mi(deger):
    return type(deger) is int or type(deger) is float  # bool sayı değildir


def tur_adi(deger):
    if deger is BELIRSIZ:
        return "belirsiz"
    if deger is None:
        return "boş"
    return {int: "sayı", float: "sayı", bool: "mantık", str: "metin", list: "liste"}[type(deger)]


def goster(deger):
    """Liste içindeki gibi: metinler tırnaklı."""
    if type(deger) is str:
        return '"' + metin_kacisi(deger) + '"'
    if deger is BELIRSIZ:
        return "belirsiz"
    if deger is None:
        return "boş"
    if type(deger) is bool:
        return "doğru" if deger else "yanlış"
    if type(deger) is list:
        return "[" + ", ".join(map(goster, deger)) + "]"
    if type(deger) is float:
        return "0" if deger == 0 else sayi_yazimi(deger).removesuffix(".0")
    return sayi_yazimi(deger)


def yazi(deger):
    """"yaz" satırının bastığı yazı: metin olduğu gibi."""
    return deger if type(deger) is str else goster(deger)


def yakin(a, b):
    """Fark, büyük olanın milyarda birini ya da 0.000000000001'i aşmıyor mu?"""
    try:
        return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)
    except OverflowError:  # ondalıklı sayıya sığmayan tam sayılar: kesin hesap
        a, b = Fraction(a), Fraction(b)
        return abs(a - b) <= max(max(abs(a), abs(b)) / 10 ** 9, Fraction(1, 10 ** 12))
