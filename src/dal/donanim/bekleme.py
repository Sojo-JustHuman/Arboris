"""Beklemeyi öğrenmek: etki hemen görünmeyebilir (ısıtıcı yavaş ısınır, motor yavaş hızlanır).

``BekleyenKanal`` cihazın önüne geçer; aklın geri kalanı zamandan habersiz kalır. Bir kanala ilk kez yeni
bir değer yazıldığında sensörler bir süre izlenir ve **tepkinin ne zaman oturduğu ölçülür**. O kanala
sonraki her yazmadan sonra, ilk okumadan önce o kadar beklenir. Kendi başına dolaşan sensör yavaş tepki
sanılmasın diye, kanal eski değerine alınınca sensörün de ters yöne ve benzer miktarda dönmesi aranır.

Uydurmaya kapı açmaz: süre kanala bağlıdır, denemenin gerçek mi boş mu olduğuna değil. Boş denemeli kanıt
başlamadan önce o değer taramada görülmüştür, yani kanıt boyunca bekleme değişmez. Yanlış ölçülen bir süre
yalnızca zaman kaybettirir ya da etkiyi kaçırtır; olmayan etkiyi var göstermez.

Sınırı: en çok ``pencere`` saniye bakılır. Daha geç görünen etki kaçar; bu yüzden pencere sonuçla birlikte
söylenir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: donanim.kanal
    Kullananlar: arayuz.sunucu, donanim.olcum_yavas, donanim.sema
"""

from __future__ import annotations

import time
from collections.abc import Callable
from statistics import median

from dal.donanim.kanal import Kanal, KanalBilgi

EN_COK = 8.0  # tek bakışta en çok bu kadar saniye
BUTCE = 120.0  # bütün ölçümlerin toplamı (saniye)
DEGER = 3  # kanal başına tepkisi izlenen değer (dinlenmeye dönüş ayrıca izlenir)

Iz = list[tuple[float, dict[str, int]]]


def oturma(iz: Iz, sensor: str, pencere: float, once: int) -> tuple[float, float]:
    """(değişim, oturma anı). Değişim: ``once``dan son düzeye fark
    (son üçte birdeki oynamadan büyük değilse 0).
    Oturma anı: o düzeye ilk varış; ilk okumada oradaysa 0."""
    kuyruk = [d[sensor] for t, d in iz if t >= pencere * 2 / 3] or [iz[-1][1][sensor]]
    son = median(kuyruk)
    bant = max(abs(x - son) for x in kuyruk)
    if abs(son - once) <= bant:
        return 0.0, 0.0
    i, t = next((i, t) for i, (t, d) in enumerate(iz) if abs(d[sensor] - son) <= bant)
    return son - once, t if i else 0.0


class BekleyenKanal:
    """Bir cihazı sarar: yazdıktan sonra, o kanalın ölçülen gecikmesi kadar bekleyip okur."""

    def __init__(self, cihaz: Kanal, surulecek: int, *, en_cok: float = EN_COK, butce: float = BUTCE,
                 saat: Callable[[], float] = time.monotonic,
                 uyu: Callable[[float], None] = time.sleep) -> None:
        self.cihaz, self._saat, self._uyu = cihaz, saat, uyu
        self.pencere = min(en_cok, butce / ((DEGER + 1) * max(1, surulecek) + 1))
        self.gecikme: dict[str, float] = {}
        self._izlenen = [k.ad for k in cihaz.kanallar() if k.okunur]
        self._taban: dict[str, int | None] = {}  # kanalın ilk yazmadan önceki değeri
        self._son: dict[str, int | None] = {}
        self._gorulen: dict[str, set[int]] = {}
        self._aday: dict[str, dict[str, tuple[float, float]]] = {}  # sürünce değişen: dönüşte onaylanacak
        self._bakilacak: dict[str, bool] = {}  # tepkisi izlenecek kanal: bu bir dönüş mü
        self._once: dict[str, int] = {}  # yazmadan hemen önceki değerler
        self._hazir = 0.0
        # dokunmadan bir bakış: kendiliğinden kayan sensörün "oturma anı" gecikme ölçüsü olamaz. Kayma uzun
        # sürer; ilk okumanın gürültüyle bandın dışına düşmesi kayma değildir
        self._once = {s: cihaz.oku(s) for s in self._izlenen}
        self._kayan = {s for s, (_, t) in self._izle().items() if t > self.pencere / 4}

    def kanallar(self) -> list[KanalBilgi]:
        return self.cihaz.kanallar()

    def _izle(self) -> dict[str, tuple[float, float]]:
        """Pencere boyunca okur (başta sık, sonra seyrek); her sensörün değişimi ve oturma anı."""
        bas, adim = self._saat(), 0.002
        iz: Iz = []
        while True:
            t = self._saat() - bas
            iz.append((t, {s: self.cihaz.oku(s) for s in self._izlenen}))
            if t >= self.pencere - 1e-6:  # yuvarlama payı: saat pencereye tam varmayabilir
                return {s: oturma(iz, s, self.pencere, self._once[s]) for s in self._izlenen}
            self._uyu(min(adim, self.pencere - t))
            adim = min(adim * 1.4, self.pencere / 25)

    def _izlensin_mi(self, ad: str, deger: int) -> bool:
        if deger == self._son[ad]:
            return False
        gorulen = self._gorulen.setdefault(ad, set())
        if deger == self._taban[ad]:
            return deger not in gorulen or any(t > 0 for _, t in self._aday.get(ad, {}).values())
        return deger not in gorulen and len(gorulen - {self._taban[ad]}) < DEGER

    def yaz(self, ad: str, deger: int) -> None:
        if ad not in self._son:
            self._taban[ad] = self._son[ad] = self.cihaz.oku(ad) if ad in self._izlenen else None
        if self._izlensin_mi(ad, deger):
            self._gorulen[ad].add(deger)
            if not self._bakilacak:
                self._once = {s: self.cihaz.oku(s) for s in self._izlenen}
            self._bakilacak[ad] = deger == self._taban[ad]
        self.cihaz.yaz(ad, deger)
        self._son[ad] = deger
        self._hazir = max(self._hazir, self._saat() + self.gecikme.get(ad, 0.0))

    def _gecikme_olc(self) -> None:
        yazilan, self._bakilacak = self._bakilacak, {}
        olcum = {s: x for s, x in self._izle().items() if s not in yazilan and s not in self._kayan and x[0]}
        for k, donus in yazilan.items():
            if not donus:
                self._aday[k] = olcum
                continue
            for s, (gidis, t) in self._aday.pop(k, {}).items():
                geri, t2 = olcum.get(s, (0.0, 0.0))
                if geri * gidis < 0 and abs(gidis) / 2 <= abs(geri) <= 2 * abs(gidis):
                    self.gecikme[k] = max(self.gecikme.get(k, 0.0), min(self.pencere, 1.5 * max(t, t2)))

    def oku(self, ad: str) -> int:
        if self._bakilacak:
            self._gecikme_olc()
        kalan = self._hazir - self._saat()
        if kalan > 0:
            self._uyu(kalan)
        return self.cihaz.oku(ad)

    def uzun_bekle(self) -> None:
        """Cihaz eski hâline dönmemiş görünüyor: "takıldı" demeden önce bir pencere daha bekle."""
        self._uyu(self.pencere)
