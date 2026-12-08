"""Simülasyon için mini dünyalar: kuralları kodla tanımlı, sayı tabanı ve işlem türü farklı.

Her dünyanın "+" ve "*" adlı iki işlemi vardır, ama anlamları dünyaya göre değişir:

* ``standart``: bildiğimiz toplama ve çarpma (elde ile), yalnızca taban farklı.
* ``tasimasiz``: basamaklar eldesiz toplanır (her basamak taban kipinde); çarpma da eldesiz
  (basamak çarpımları taban kipinde, kaydırılarak eldesiz toplanır).
* ``maks``: "+" basamak basamak büyük olanı, "*" basamak basamak küçük olanı alır.

Dal dünyanın kuralını bilmez: yalnızca tek basamaklı olguları (tabloyu) ve büyük sayılarda
doğrulayıcının cevabını görür; programı icat makinesiyle kendisi bulur. Standart olmayan
dünyalar yalnızca negatif olmayan sayılarda tanımlıdır (sınır: ``a >= 0 and b >= 0``).

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dunya
    Kullananlar: simulasyon.deney1
"""

from __future__ import annotations

import random
from collections.abc import Callable

from dal.dunya import Dunya, Islem

TURLER = ("standart", "tasimasiz", "maks")


def basamaklar(n: int, taban: int) -> list[int]:
    """En düşük basamak başta."""
    out = []
    while n:
        n, r = divmod(n, taban)
        out.append(r)
    return out or [0]


def sayi(ds: list[int], taban: int) -> int:
    return sum(d * taban**i for i, d in enumerate(ds))


def _basamak_basamak(f: Callable[[int, int], int], taban: int) -> Callable[[int, int], int]:
    def g(a: int, b: int) -> int:
        x, y = basamaklar(a, taban), basamaklar(b, taban)
        n = max(len(x), len(y))
        x, y = x + [0] * (n - len(x)), y + [0] * (n - len(y))
        return sayi([f(p, q) for p, q in zip(x, y, strict=True)], taban)
    return g


def _eldesiz_carpim(taban: int) -> Callable[[int, int], int]:
    def g(a: int, b: int) -> int:
        x, y = basamaklar(a, taban), basamaklar(b, taban)
        out = [0] * (len(x) + len(y))
        for i, p in enumerate(x):
            for j, q in enumerate(y):
                out[i + j] = (out[i + j] + p * q) % taban
        return sayi(out, taban)
    return g


def dunya(tur: str, taban: int) -> Dunya:
    ad = f"{tur}-{taban}"
    bolge = f"simulasyon/{ad}"

    def ornek(op: str, r: random.Random) -> tuple[int, int]:
        return r.randint(taban, taban**4), r.randint(taban, taban**4)

    if tur == "standart":
        islem = {"+": Islem("+", lambda a, b: a + b), "*": Islem("*", lambda a, b: a * b),
                 "-": Islem("-", lambda a, b: a - b)}
    elif tur == "tasimasiz":
        sinir = "a >= 0 and b >= 0"
        islem = {"+": Islem("+", _basamak_basamak(lambda p, q: (p + q) % taban, taban), tanimli=sinir),
                 "*": Islem("*", _eldesiz_carpim(taban), tanimli=sinir)}
    elif tur == "maks":
        sinir = "a >= 0 and b >= 0"
        islem = {"+": Islem("+", _basamak_basamak(max, taban), tanimli=sinir),
                 "*": Islem("*", _basamak_basamak(min, taban), tanimli=sinir)}
    else:
        raise ValueError(f"bilinmeyen dünya türü: {tur}")
    return Dunya(ad, bolge, islem, ornek=ornek, taban=taban, aciklama=f"{tur} kurallar, {taban} tabanı")
