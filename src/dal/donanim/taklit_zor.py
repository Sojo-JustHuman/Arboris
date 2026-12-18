"""Zor taklit cihazlar: gerçek cihazların yaptığı şeyleri yapan, gizli kablolaması bilinen yazılım cihazları.

``taklit.py``deki cihazlarda sensör ya tam üst değere çıkar ya da yazılanı aynen okur. Gerçek cihazda
sensörün ölçeği farklıdır, etki bir eşikten sonra başlar, değer gürültülüdür ve hiçbir şey yapılmasa da
kendiliğinden kayar ya da yanıp söner. Buradaki cihazlar keşfi iki yönden sınar: gerçek etkiyi görüyor mu,
**olmayan etkiyi uyduruyor mu**. Doğru cevap bilinir ama akla söylenmez.

Etki biçimleri (sensörün durgun değeri ``taban``, oynama genliği ``genlik``; genlik eksi olabilir):
    "olcekli"  — kaynakla doğru orantılı, kendi ölçeğinde.
    "esik"     — kaynak ``esik`` değerine ulaşınca sıçrar.
    "egri"     — önce hızlı, sonra yavaş artar (karekök); orantılı değildir.
    "tepe"     — ortada en yüksek, iki uçta durgun; tek yönlü değildir.
Kendiliğinden davranışlar: "duragan", "gurultu", "kayma" (hep aynı yöne), "gezinme" (rastgele yürüyüş),
"yanip_sonme" (düzenli, her n okumada bir), "sicrama" (rastgele anlarda iki değer arasında).

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: donanim.kanal
    Kullananlar: arayuz.sunucu, donanim.__main__, donanim.olcum_zor
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from dal.donanim.kanal import KanalBilgi

BICIMLER = ("olcekli", "esik", "egri", "tepe")
DAVRANISLAR = ("duragan", "gurultu", "kayma", "gezinme", "yanip_sonme", "sicrama")


@dataclass(frozen=True)
class ZorEtki:
    """Gizli kablolama: ``kaynak`` sürülünce sensör ``genlik`` kadar oynar."""

    kaynak: str
    bicim: str
    genlik: int
    esik: int = 128


@dataclass
class ZorSensor:
    """Bir sensör: durgun değeri, onu süren (sıfır ya da daha çok) kaynak ve kendiliğinden davranışı."""

    ad: str
    taban: int
    etkiler: tuple[ZorEtki, ...] = ()
    davranis: str = "duragan"
    buyukluk: int = 0  # gürültünün / kaymanın / sıçramanın büyüklüğü
    donem: int = 5  # "yanip_sonme": kaç okumada bir değişir
    _ic: float = field(default=0.0, repr=False)
    _sayac: int = field(default=0, repr=False)


class ZorCihaz:
    """Kanal arayüzünü uygulayan zor cihaz. Kendiliğinden değişim okuma sayısıyla ilerler (zamanın yerine)."""

    def __init__(self, cikislar: list[KanalBilgi], sensorler: list[ZorSensor], tohum: int = 0) -> None:
        self._cikis = {k.ad: k for k in cikislar}
        self._sensor = {s.ad: s for s in sensorler}
        self._durum = {k.ad: k.alt for k in cikislar}
        self._rast = random.Random(tohum)
        self.yazma = 0

    def kanallar(self) -> list[KanalBilgi]:
        return list(self._cikis.values()) + [KanalBilgi(s, okunur=True, yazilir=False, alt=0, ust=1000)
                                             for s in self._sensor]

    def yaz(self, ad: str, deger: int) -> None:
        k = self._cikis[ad]
        self.yazma += 1
        self._durum[ad] = max(k.alt, min(k.ust, int(deger)))

    def oku(self, ad: str) -> int:
        if ad in self._durum:
            return self._durum[ad]
        s = self._sensor[ad]
        d = s.taban + sum(self._etki(e) for e in s.etkiler) + self._kendiliginden(s)
        return max(0, min(1000, round(d)))

    def _etki(self, e: ZorEtki) -> float:
        k, v = self._cikis[e.kaynak], self._durum[e.kaynak]
        x = (v - k.alt) / max(1, k.ust - k.alt)
        if e.bicim == "olcekli":
            return e.genlik * x
        if e.bicim == "esik":
            return e.genlik if v >= e.esik else 0.0
        if e.bicim == "egri":
            return e.genlik * math.sqrt(x)
        if e.bicim == "tepe":
            return e.genlik * 4 * x * (1 - x)
        raise ValueError(f"bilinmeyen biçim: {e.bicim}")

    def _kendiliginden(self, s: ZorSensor) -> float:
        s._sayac += 1
        b = s.buyukluk
        if s.davranis == "gurultu":
            return self._rast.randint(-b, b)
        if s.davranis == "kayma":
            s._ic += b / 20
            return s._ic
        if s.davranis == "gezinme":
            s._ic = max(-300.0, min(300.0, s._ic + self._rast.randint(-b, b)))
            return s._ic
        if s.davranis == "yanip_sonme":
            return b if (s._sayac // max(1, s.donem)) % 2 else 0
        if s.davranis == "sicrama":
            if self._rast.random() < 1 / max(2, s.donem * 2):
                s._ic = b - s._ic
            return s._ic
        return 0.0

    def gercek_etkiler(self) -> set[tuple[str, str]]:
        """Gizli gerçek: (kaynak, sensör). Yalnızca ölçüm içindir."""
        return {(e.kaynak, s.ad) for s in self._sensor.values() for e in s.etkiler}

    def gercek_bicim(self, kaynak: str, sensor: str) -> str | None:
        """Gizli etkinin biçimi (ölçüm için)."""
        return next((e.bicim for e in self._sensor[sensor].etkiler if e.kaynak == kaynak), None)

    def gercek_yon(self, kaynak: str, sensor: str) -> int:
        e = next(e for e in self._sensor[sensor].etkiler if e.kaynak == kaynak)
        return 1 if e.genlik > 0 else -1

    def sabitler(self) -> set[str]:
        """Gerçekten hiç kıpırdamayan sensörler."""
        return {s.ad for s in self._sensor.values() if not s.etkiler and s.davranis == "duragan"}


def rastgele_cihaz(tohum: int, *, etkili: bool = True, cikis: int = 5, sensor: int = 8) -> ZorCihaz:
    """Tohumdan rastgele bir zor cihaz. ``etkili=False``: hiçbir çıkış hiçbir şeyi etkilemez (uydurma sınavı);
    sensörler yine gürültülü, kayan, yanıp sönen olabilir."""
    r = random.Random(f"zor-{tohum}-{etkili}")
    cikislar = [KanalBilgi(f"p{i}", okunur=True, yazilir=True, alt=0, ust=r.choice((1, 100, 255, 255)))
                for i in range(1, cikis + 1)]
    sensorler = []
    for j in range(1, sensor + 1):
        davranis = r.choice(DAVRANISLAR if not etkili or j % 2 else ("duragan", "gurultu", "kayma"))
        buyukluk = r.randint(1, 8) if davranis != "duragan" else 0
        if davranis in ("yanip_sonme", "sicrama"):
            buyukluk = r.choice((1, 20, 200))
        etkiler = []
        if etkili and j % 2 == 0:  # yarısı etkili, yarısı tuzak
            for k in r.sample(cikislar, r.choice((1, 1, 1, 2))):
                bicim = r.choice(BICIMLER if k.ust > 1 else ("olcekli", "esik"))
                etkiler.append(ZorEtki(k.ad, bicim, r.choice((-1, 1)) * r.randint(15, 200),
                                       r.randint(1, k.ust)))
        sensorler.append(ZorSensor(f"s{j}", r.randint(250, 600), tuple(etkiler), davranis, buyukluk,
                                   r.randint(1, 12)))
    return ZorCihaz(cikislar, sensorler, tohum=tohum)


def oda_cihazi() -> ZorCihaz:
    """Panelde ve gösteride kullanılan, gerçeğe yakın cihaz: parlaklık ışık ölçerini kendi ölçeğinde sürer,
    ısıtıcı gürültülü sıcaklığı yükseltir, fan bir eşikten sonra akımı düşürür; pil sabit durur, sayaç
    kendiliğinden kayar, bir gösterge kendiliğinden yanıp söner."""
    return ZorCihaz(
        [KanalBilgi(a, okunur=True, yazilir=True, alt=0, ust=u) for a, u in
         (("p1", 255), ("p2", 100), ("p3", 255), ("p4", 1))],
        [ZorSensor("isik", 120, (ZorEtki("p1", "olcekli", 600),)),
         ZorSensor("sicaklik", 240, (ZorEtki("p2", "egri", 60),), "gurultu", 4),
         ZorSensor("akim", 500, (ZorEtki("p3", "esik", -80, 100),)),
         ZorSensor("pil", 57), ZorSensor("sayac", 100, (), "kayma", 8),
         ZorSensor("gosterge", 300, (), "yanip_sonme", 200, 5)], tohum=1)
