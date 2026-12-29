"""Kod görevleri: açıklamayla değil örnekle verilir ("bu girdiye bu çıktı").

Açıklama metni yalnızca insan içindir; Dal programı örneklerden kurar. Görev seti donduruldukça
(``SURUM``) günlük ölçüm aynı görevlerle yapılır; görev eklemek yeni sürüm demektir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: kod.__main__, kod.adim, kod.cozucu, kod.derin, kod.gozlem, kod.ilgi, kod.istek,
        kod.kollu, kod.ogretim, kod.olcum
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

SURUM = 1


@dataclass(frozen=True)
class Gorev:
    ad: str
    aciklama: str
    parametreler: tuple[str, ...]
    ornekler: tuple[tuple[tuple[Any, ...], Any], ...]  # ((girdiler), beklenen)
    zorluk: int = 1
    etiketler: tuple[str, ...] = field(default=())
    #: görevi isteyenin andığı değerler ("5'ten büyükler" → 5): genel arama bunları sabit olarak dener
    sabitler: tuple[Any, ...] = ()


def degistir(v: Any, r: random.Random) -> Any:
    """Bir girdinin aynı türden, biraz farklı hâli (programı görmediği girdilerde sınamak için)."""
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, int):
        return r.choice((v, v + r.randint(1, 9), max(0, v - r.randint(1, 5)) if v >= 0 else v - r.randint(1, 5)))
    if isinstance(v, float):
        return v + r.randint(-3, 3)
    if isinstance(v, str):
        if len(v) < 2:
            return v
        i = r.randrange(len(v))
        return r.choice((v, v[:i] + v[i + 1:], v + v[i], v[i:] + v[:i]))
    if isinstance(v, list):
        y = [degistir(x, r) for x in v]
        if y and r.random() < 0.4:
            y.pop(r.randrange(len(y)))
        elif y and r.random() < 0.5:
            y.insert(r.randrange(len(y) + 1), r.choice(y))
        return y
    return v


def yeni_girdiler(girdiler: list[tuple[Any, ...]], adet: int, tohum: str = "") -> list[tuple[Any, ...]]:
    """Verilen girdilere benzeyen ama onlardan farklı girdiler; aynı görev için hep aynıları."""
    r = random.Random(tohum)
    out: list[tuple[Any, ...]] = []
    gorulen = {repr(x) for x in girdiler}
    for _ in range(adet * 8):
        x = tuple(degistir(v, r) for v in r.choice(girdiler))
        if repr(x) not in gorulen:
            gorulen.add(repr(x))
            out.append(x)
        if len(out) == adet:
            break
    return out


def _g(ad: str, aciklama: str, params: str, ornekler: list[tuple[Any, Any]], zorluk: int = 1) -> Gorev:
    ps = tuple(params.split())
    return Gorev(ad, aciklama, ps, tuple(((x if isinstance(x, tuple) else (x,)), y) for x, y in ornekler), zorluk)


GOREVLER: tuple[Gorev, ...] = (
    _g("kare", "sayının karesi", "x", [(3, 9), (5, 25), (-2, 4), (0, 0)]),
    _g("iki_kati_arti_bir", "sayının iki katının bir fazlası", "x", [(1, 3), (4, 9), (0, 1), (-3, -5)]),
    _g("ilk_eleman", "listenin ilk elemanı", "x", [([4, 5, 6], 4), ([9], 9), ([2, 1], 2)]),
    _g("son_eleman", "listenin son elemanı", "x", [([4, 5, 6], 6), ([9], 9), ([2, 1], 1)], 2),
    _g("eleman_sayisi", "listede kaç eleman var", "x", [([4, 5, 6], 3), ([], 0), ([7], 1)]),
    _g("cift_mi", "sayı çift mi", "x", [(4, True), (7, False), (0, True), (11, False)]),
    _g("buyugu", "iki sayıdan büyük olanı", "a b", [((3, 8), 8), ((9, 2), 9), ((5, 5), 5), ((-1, -4), -1), ((10, 4), 10)], 2),
    _g("mutlak", "sayının mutlak değeri", "x", [(3, 3), (-4, 4), (0, 0), (-10, 10), (1, 1), (-1, 1)], 2),
    _g("liste_toplami", "listedeki sayıların toplamı", "x", [([1, 2, 3], 6), ([5], 5), ([], 0), ([-2, 7], 5)], 3),
    _g("liste_carpimi", "listedeki sayıların çarpımı", "x", [([2, 3, 4], 24), ([5], 5), ([], 1), ([-1, 6], -6)], 3),
    _g("bir_n_toplami", "1'den n'ye kadar sayıların toplamı", "n", [(3, 6), (1, 1), (5, 15), (0, 0)], 3),
    _g("faktoriyel", "n faktöriyel", "n", [(3, 6), (0, 1), (4, 24), (1, 1)], 3),
    _g("en_buyuk", "listedeki en büyük sayı", "x", [([3, 9, 2], 9), ([5], 5), ([-4, -1, -7], -1), ([1, 8, 8], 8),
                                                     ([7, -3, 0, 2], 7), ([1, 2, 3, 9, 4], 9)], 4),
    _g("cift_sayisi", "listede kaç çift sayı var", "x", [([1, 2, 4], 2), ([], 0), ([3, 5], 0), ([6, 8, 10, 1], 3)], 4),
)

#: Birikim ölçüsü için: her biri yukarıdaki görevlerden ikisinin ya da üçünün birleşimi. Sıfırdan
#: aranınca çoğu aranan biçimlerin hiçbirine sığmaz; önceki çözümler parça olunca kısa programlardır.
BIRIKIM_GOREVLERI: tuple[Gorev, ...] = (
    _g("ortalama", "listedeki sayıların ortalaması (tam bölme)", "x",
       [([2, 4, 6], 4), ([5], 5), ([1, 2, 3, 6], 3), ([10, 20], 15)], 5),
    _g("toplamin_karesi", "listedeki sayıların toplamının karesi", "x",
       [([1, 2], 9), ([4], 16), ([], 0), ([2, 3, -1], 16)], 5),
    _g("en_buyugun_iki_kati_arti_bir", "listedeki en büyük sayının iki katının bir fazlası", "x",
       [([3, 9, 2], 19), ([5], 11), ([-4, -1], -1), ([1, 8, 8], 17)], 5),
    _g("cift_sayisi_cift_mi", "listedeki çift sayıların sayısı çift mi", "x",
       [([1, 2, 4], True), ([2], False), ([3, 5], True), ([6, 8, 10, 1], False)], 5),
    _g("siralama_sayisi", "listedeki elemanların kaç farklı sırayla dizilebileceği", "x",
       [([4, 5, 6], 6), ([], 1), ([7], 1), ([1, 2, 3, 4], 24)], 5),
    _g("carpim_eksi_toplam", "listedeki sayıların çarpımı ile toplamının farkı", "x",
       [([2, 3], 1), ([5], 0), ([1, 2, 3], 0), ([3, 4], 5)], 5),
)


def _uret(ad: str, aciklama: str, f: Any, girdiler: list[Any], zorluk: int = 6) -> Gorev:
    return _g(ad, aciklama, "x", [(x, f(x)) for x in girdiler], zorluk)


_L = [[3, 9, 2], [5], [-4, -1, -7], [1, 8, 8], [2, 4, 6, 1]]
_N = [2, 3, 4, 9, 11, 1, 6]


def _asal(n: int) -> bool:
    return n > 1 and all(n % d for d in range(2, n))


def _fib(n: int) -> int:
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a


#: Kollar ve beyin için büyük, karışık görev seti: 20 bilinen görev, 17 birleşik görev ve bugünkü
#: yapılarla çözülemeyen 7 görev (umutsuz aramalar çekirdeği kilitlememeli).
EK_BIRLESIK: tuple[Gorev, ...] = (
    _uret("en_buyugun_karesi", "en büyük sayının karesi", lambda x: max(x) ** 2, _L),
    _uret("eleman_sayisinin_karesi", "eleman sayısının karesi", lambda x: len(x) ** 2, _L),
    _uret("toplamin_iki_kati_arti_bir", "toplamın iki katının bir fazlası", lambda x: 2 * sum(x) + 1, _L),
    _uret("toplamin_mutlagi", "toplamın mutlak değeri", lambda x: abs(sum(x)), _L),
    _uret("en_buyugun_mutlagi", "en büyük sayının mutlak değeri", lambda x: abs(max(x)), _L),
    _uret("uzunluga_kadar_toplam", "1'den eleman sayısına kadar toplam", lambda x: len(x) * (len(x) + 1) // 2, _L),
    _uret("toplam_cift_mi", "toplam çift mi", lambda x: sum(x) % 2 == 0, _L),
    _uret("en_buyuk_cift_mi", "en büyük sayı çift mi", lambda x: max(x) % 2 == 0, _L),
    _uret("uzunluk_cift_mi", "eleman sayısı çift mi", lambda x: len(x) % 2 == 0, _L),
    _uret("toplam_arti_en_buyuk", "toplam ile en büyüğün toplamı", lambda x: sum(x) + max(x), _L),
    _uret("toplam_carpi_uzunluk", "toplam ile eleman sayısının çarpımı", lambda x: sum(x) * len(x), _L),
    _uret("en_buyuk_eksi_toplam", "en büyükten toplamın çıkarılması", lambda x: max(x) - sum(x), _L),
    _uret("cift_sayisi_arti_bir", "çift sayıların sayısının bir fazlası", lambda x: sum(v % 2 == 0 for v in x) + 1, _L),
    _uret("son_elemanin_karesi", "son elemanın karesi", lambda x: x[-1] ** 2, _L),
    _uret("ilk_arti_son", "ilk ve son elemanın toplamı", lambda x: x[0] + x[-1], _L),
    _uret("ilk_carpi_son", "ilk ve son elemanın çarpımı", lambda x: x[0] * x[-1], _L),
    _uret("faktoriyelin_iki_kati", "n faktöriyelin iki katı", lambda n: 2 * __import__("math").factorial(n),
          [0, 1, 3, 4]),
)
COZULEMEZ: tuple[Gorev, ...] = (
    _uret("asal_mi", "sayı asal mı", _asal, _N),
    _uret("fibonacci", "n. Fibonacci sayısı", _fib, [0, 1, 2, 5, 7, 10]),
    _uret("basamak_toplami", "sayının basamakları toplamı", lambda n: sum(map(int, str(n))), [12, 5, 309, 77, 1000]),
    _uret("ikinci_en_buyuk", "listedeki ikinci en büyük sayı", lambda x: sorted(x)[-2],
          [[3, 9, 2], [5, 1], [-4, -1, -7], [1, 8, 7], [2, 4, 6, 1]]),
    _uret("sirali_mi", "liste küçükten büyüğe sıralı mı", lambda x: x == sorted(x),
          [[1, 2, 3], [3, 1], [5], [2, 2, 4], [4, 6, 5]]),
    _uret("tek_sayilarin_toplami", "listedeki tek sayıların toplamı", lambda x: sum(v for v in x if v % 2), _L),
    _uret("tekrar_var_mi", "listede aynı sayı iki kez geçiyor mu", lambda x: len(set(x)) < len(x), _L),
)


def buyuk_gorev_seti() -> list[Gorev]:
    """Karışık sıra: birleşikler ve çözülemezler önce, parçaları sonra (sırayla çözen için en kötü durum)."""
    return [*COZULEMEZ, *BIRIKIM_GOREVLERI, *EK_BIRLESIK, *GOREVLER]
