"""Cümleden program sınavı: örnek verilmeden, yalnızca cümleyle istenen programların kaçı doğru yazılıyor?

    python -m dal.kod cumle [--ayrinti]

İki küme var: kullanıcının yazacağı gibi yazılmış 40 cümle (``CUMLELER``) ve 109 görevlik kod sınavının Türkçe
açıklamaları. İkisi de **yalnızca ölçüm içindir**: sözlüğe (``dal.kod.cumle``) bunlara bakılarak sözcük eklenmez;
geliştirme cümleleri ``tests/test_kod_cumle.py`` içindedir. 40 cümleyi sözlüğü yazan kişi yazdı, bu yüzden o puan
iyimserdir; asıl ölçü 109 görevdir (açıklamaları çok önce, başka bir iş için yazılmıştı).

Bir program, başvuru çözümüyle bütün sınama girdilerinde aynı sonucu verirse doğru sayılır. Yanlış program,
"anlamadım" demekten kötüdür; bu yüzden ayrı sayılır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: kod.cumle, kod.olcum, kodmodel.gorevler
    Kullananlar: kod.__main__
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

_L = [[3, 9, 2], [5], [-4, -1, -7], [1, 8, 8], [2, 4, 6, 1], [10, 3, 7, 12, 5, 5]]
_N = [1, 2, 3, 4, 7, 9, 12, 15, 30]
_CIFT = [(3, 8), (9, 2), (5, 5), (12, 4), (7, 3)]
_M = ["kalem", "Ata", "a", "bir iki üç", "Elma ve Armut"]
_ML = [["elma", "kiraz", "nar"], ["a"], ["uzun", "kısa", "ortanca", "el"]]


def _asal(n: int) -> bool:
    return n > 1 and all(n % d for d in range(2, n))


def _seri(x: list[int]) -> int:
    en = k = 1
    for a, b in pairwise(x):
        k = k + 1 if b > a else 1
        en = max(en, k)
    return en


#: (cümle, başvuru, girdiler)
CUMLELER: list[tuple[str, Callable[..., Any], list[Any]]] = [
    ("bir listedeki en büyük sayıyı bulan program yaz", max, _L),
    ("listedeki çift sayıların toplamını bulan fonksiyon yaz", lambda x: sum(v for v in x if v % 2 == 0), _L),
    ("bir metni ters çeviren program yaz", lambda s: s[::-1], _M),
    ("5'ten büyük sayıları sayan program yaz", lambda x: sum(v > 5 for v in x), _L),
    ("bir sayının asal olup olmadığını bulan program yaz", _asal, _N),
    ("listedeki sayıların karelerinin toplamını bulan program yaz", lambda x: sum(v * v for v in x), _L),
    ("listedeki en uzun artan seriyi bulan program yaz", _seri, _L),
    ("bana iki sayıyı toplayan bir program yap", lambda a, b: a + b, _CIFT),
    ("bir sayının tek mi çift mi olduğunu söyleyen program yaz", lambda n: "tek" if n % 2 else "çift", _N),
    ("listeyi küçükten büyüğe sıralayan program yazar mısın", sorted, _L),
    ("listeyi büyükten küçüğe sırala, python kodu yaz", lambda x: sorted(x, reverse=True), _L),
    ("verilen sayının faktöriyelini hesaplayan bir kod yaz", math.factorial, [0, 1, 3, 5, 6]),
    ("listenin ortalamasını hesaplayan program lazım", lambda x: sum(x) / len(x), _L),
    ("bir kelimede kaç tane a harfi olduğunu sayan program yaz", lambda s: s.count("a"), _M),
    ("üç sayıdan en küçüğünü bulan program yaz", lambda a, b, c: min(a, b, c), [(3, 1, 2), (5, 5, 9), (-1, 4, -8)]),
    ("metindeki bütün harfleri büyük harfe çeviren fonksiyon yaz", lambda s: s.upper(), _M),
    ("listedeki negatif sayıları çıkaran program yaz", lambda x: [v for v in x if v >= 0], _L),
    ("listedeki tekrar eden elemanları silen program yaz", lambda x: list(dict.fromkeys(x)), _L),
    ("1'den n'e kadar olan sayıların toplamını bulan program yaz", lambda n: n * (n + 1) // 2, _N),
    ("bir cümlede kaç kelime olduğunu bulan program yaz", lambda s: len(s.split()), _M),
    ("bir sayının basamaklarını toplayan program yaz", lambda n: sum(map(int, str(n))), [5, 12, 309, 1000]),
    ("iki sayının farkının karesini veren program yaz", lambda a, b: (a - b) ** 2, _CIFT),
    ("dikdörtgenin alanını hesaplayan program yaz", lambda a, b: a * b, _CIFT),
    ("listedeki ilk ve son elemanın toplamını veren program yaz", lambda x: x[0] + x[-1], _L),
    ("listedeki her sayıyı 3 ile çarpan program yaz", lambda x: [v * 3 for v in x], _L),
    ("bir listede verilen sayı var mı diye bakan program yaz", lambda x, n: n in x, [(v, 5) for v in _L]),
    ("kelimenin palindrom olup olmadığını kontrol eden program yaz", lambda s: s == s[::-1], ["kazak", "ata", "kalem"]),
    ("iki sayıdan büyük olanı döndüren fonksiyon yaz", max, _CIFT),
    ("listedeki en büyük ve en küçük sayının farkını bulan program yaz", lambda x: max(x) - min(x), _L),
    ("sayı 3'e ve 5'e bölünüyorsa doğru, değilse yanlış veren program yaz", lambda n: n % 15 == 0, _N),
    ("listedeki kelimelerin en uzununu bulan program yaz", lambda x: max(x, key=len), _ML),
    ("bir metindeki sesli harfleri sayan program yaz", lambda s: sum(c in "aeıioöuüAEIİOÖUÜ" for c in s), _M),
    ("girilen sayıya kadar olan çift sayıları listeleyen program yaz",
     lambda n: [v for v in range(1, n + 1) if v % 2 == 0], _N),
    ("listedeki 10'dan küçük tek sayıların karelerini listeleyen program yaz",
     lambda x: [v * v for v in x if v < 10 and v % 2], _L),
    ("bir sayının mutlak değerini bulan program yaz", abs, [3, -4, 0]),
    ("listenin eleman sayısını veren program yaz", len, _L),
    ("iki listeyi birleştiren program yaz", lambda a, b: a + b, [([1, 2], [3]), ([], [4]), ([5], [])]),
    ("sayı pozitifse 1, negatifse -1, sıfırsa 0 veren program yaz", lambda n: (n > 0) - (n < 0), [3, -4, 0]),
    ("bir sayının bölenlerini listeleyen program yaz", lambda n: [d for d in range(1, n + 1) if n % d == 0], _N),
    ("listedeki ikinci en büyük sayıyı bulan program yaz", lambda x: sorted(x)[-2], [v for v in _L if len(v) > 1]),
]


@dataclass(frozen=True)
class Sonuc:
    kume: str
    ad: str
    durum: str  # "doğru" · "yanlış" · "anlamadı"
    kod: str = ""


def _hep_ayni(p: Any, girdiler: list[tuple[Any, ...]], beklenen: list[Any]) -> bool:
    from dal.kod.cumle import calistir
    from dal.kod.olcum import _ayni

    return bool(girdiler) and all(
        tamam and _ayni(v, b)
        for x, b in zip(girdiler, beklenen, strict=True) for tamam, v in [calistir(p, x)])


def olc() -> list[Sonuc]:
    from dal.kod.cumle import cumleden
    from dal.kod.olcum import _basvuru, _degerler, _duz
    from dal.kodmodel.gorevler import GOREVLER

    out = []
    for cumle, f, ham in CUMLELER:
        y = cumleden(cumle)
        if y.program is None:
            out.append(Sonuc("cümle", cumle, "anlamadı"))
            continue
        girdiler = [x if isinstance(x, tuple) else (x,) for x in ham]
        tamam = _hep_ayni(y.program, girdiler, [f(*x) for x in girdiler])
        out.append(Sonuc("cümle", cumle, "doğru" if tamam else "yanlış", y.kod))
    for g in GOREVLER:
        y = cumleden("python'da şu programı yaz: " + g.tr)
        if y.program is None:
            out.append(Sonuc("görev", g.ad, "anlamadı"))
            continue
        try:
            xs = [_degerler(x) for x in (*g.gor, *g.gizli)]
        except (ValueError, SyntaxError):
            xs = []
        ciftler = [(x, v) for x, (ok, v) in zip(xs, _basvuru(g, xs), strict=True) if ok and _duz(v)] if xs else []
        tamam = _hep_ayni(y.program, [x for x, _ in ciftler], [v for _, v in ciftler])
        out.append(Sonuc("görev", g.ad, "doğru" if tamam else "yanlış", y.kod))
    return out


def rapor(sonuclar: list[Sonuc]) -> str:
    satirlar = []
    for kume in ("cümle", "görev"):
        s = [x.durum for x in sonuclar if x.kume == kume]
        satirlar.append(f"{kume}: {s.count('doğru')}/{len(s)} doğru · {s.count('yanlış')} yanlış · "
                        f"{s.count('anlamadı')} anlamadı (söyledi)")
    return "\n".join(satirlar)
