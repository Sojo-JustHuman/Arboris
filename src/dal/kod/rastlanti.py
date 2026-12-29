"""Örneklere rastlantıyla kaç program uyardı? Bulunan programın kanıtı buna göre tartılır.

"Evet/hayır" sorusunda 5 örneğin yalnız 32 farklı cevabı vardır; binlerce program denenince biri mutlaka tutar.
Sayı veren görevde ise aynı 5 örneği rastlantıyla tutturmak çok zordur. Fark burada elle yazılmaz, ölçülür: arama
adaylarının bir bölümü örneklerde çalıştırılır, sonucu görevinkiyle aynı türden olan farklı davranışlar sayılır ve
her örneği ayrı ayrı tutanların oranından, hepsini birden rastlantıyla tutması beklenen davranış sayısı çıkar.

Sayı yüksekse çözüm "zayıf"tır: yanlış demek değildir, örnekler onu seçmeye yetmiyor demektir. O zaman tahmin
edilmez; örnekleri tutan ya da biriyle kaçıran programların en çok ayrıştığı girdi sorulur.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.birikim
    Kullananlar: kod.cozucu
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from itertools import islice
from typing import Any

from dal.core.birikim import deger_turu

#: tartmak için çalıştırılan en çok aday; sonuç belliyse ``ERKEN`` adayda bırakılır
BAKILAN = 4_000
ERKEN = 500
#: rastlantıyla tutması beklenen davranış sayısı bundan çoksa kanıt zayıftır (ölçülen boşluk: 0,08 ile 0,48 arası)
ESIK = 0.25
#: soru seçerken karşılaştırılan en çok rakip
RAKIP = 40

Davranis = tuple[str, ...]
Calistir = Callable[[list[Any], tuple[Any, ...]], str | None]  # (program, girdi) → sonucun JSON'u, hata verirse None


def beklenen(davranislar: Iterable[Davranis], hedef: Davranis) -> float:
    """Her örneği ayrı ayrı tutanların oranı çarpılır: davranışlar arasında hepsini rastlantıyla tutacak kaç tane beklenir."""
    d = list(davranislar)
    n = float(len(d))
    for i, h in enumerate(hedef):
        n *= sum(x[i] == h for x in d) / len(d)
    return n


def tart(ornekler: Sequence[tuple[tuple[Any, ...], Any]], adaylar: Iterable[list[Any]], calistir: Calistir
         ) -> tuple[float, list[list[Any]]]:
    """(rastlantıyla tutması beklenen davranış sayısı, örnekleri tutan ya da birini kaçıran farklı programlar)."""
    hedef = tuple(json.dumps(y, ensure_ascii=False) for _, y in ornekler)
    turler = [deger_turu(y) for _, y in ornekler]
    gorulen: dict[Davranis, list[Any]] = {}
    for i, govde in enumerate(islice(adaylar, BAKILAN)):
        if i == ERKEN and len(gorulen) >= 50 and beklenen(gorulen, hedef) < ESIK / 3:
            break
        davranis: list[str] = []
        for (x, _), tur in zip(ornekler, turler, strict=True):
            sonuc = calistir(govde, x)
            if sonuc is None or deger_turu(json.loads(sonuc)) != tur:
                break  # başka türden sonuç veren aday bu göreve hiç uymaz, rastlantı payına girmez
            davranis.append(sonuc)
        else:
            gorulen.setdefault(tuple(davranis), govde)
    if not gorulen:
        return 0.0, []
    yakin = [g for d, g in gorulen.items() if sum(a != b for a, b in zip(d, hedef, strict=True)) <= 1]
    return beklenen(gorulen, hedef), yakin[:RAKIP]


def soru(govde: list[Any], yakin: Sequence[list[Any]], girdiler: Sequence[tuple[Any, ...]], calistir: Calistir
         ) -> tuple[tuple[Any, ...], str] | None:
    """Cevabı en çok rakibi eleyecek girdi ve bizim programın ona verdiği sonuç."""
    en: tuple[int, int, str] | None = None
    for i, x in enumerate(girdiler):
        bizim = calistir(govde, x)
        if bizim is None:
            continue
        sonuclar = Counter(calistir(r, x) for r in yakin)
        ayiran = len(yakin) - sonuclar[bizim] - sonuclar[None]
        if en is None or ayiran > en[0]:
            en = (ayiran, i, bizim)
    return None if en is None else (girdiler[en[1]], en[2])
