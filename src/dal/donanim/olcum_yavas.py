"""Geç görünen etkilerin ölçümü: rastgele zor cihazların sensörleri sanal saatle geciktirilir.

    python -m dal.donanim.olcum_yavas [cihaz sayısı] [ilk tohum]

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: donanim.bekleme, donanim.kanal, donanim.sema, donanim.taklit_zor
    Kullananlar: —
"""

from __future__ import annotations

import math
import random
import sys
from functools import partial

from dal.donanim.bekleme import BekleyenKanal
from dal.donanim.kanal import KanalBilgi
from dal.donanim.sema import semayla_kesfet
from dal.donanim.taklit_zor import ZorCihaz, rastgele_cihaz

OKUMA = 0.002  # bir okuma ya da yazmanın sanal süresi (saniye)


class GecikmeliCihaz:
    """Bir zor cihazın sensörleri, etkiye kendi zaman sabitleriyle yavaş yavaş varır."""

    def __init__(self, cihaz: ZorCihaz, tau_ust: float, rast: random.Random) -> None:
        self.cihaz, self.t = cihaz, 0.0
        self.tau = {s: math.exp(rast.uniform(math.log(0.01), math.log(tau_ust))) for s in cihaz._sensor}
        self._x, self._an = self._hedef(), 0.0

    def simdi(self) -> float:
        return self.t

    def uyu(self, s: float) -> None:
        self.t += max(0.0, s)

    def _hedef(self) -> dict[str, float]:
        return {ad: sum(self.cihaz._etki(e) for e in s.etkiler) for ad, s in self.cihaz._sensor.items()}

    def _ilerlet(self) -> None:
        self.t += OKUMA
        for ad, h in self._hedef().items():
            self._x[ad] = h + (self._x[ad] - h) * math.exp((self._an - self.t) / self.tau[ad])
        self._an = self.t

    def kanallar(self) -> list[KanalBilgi]:
        return self.cihaz.kanallar()

    def yaz(self, ad: str, deger: int) -> None:
        self._ilerlet()
        self.cihaz.yaz(ad, deger)

    def oku(self, ad: str) -> int:
        self._ilerlet()
        s = self.cihaz._sensor.get(ad)
        if s is None:
            return self.cihaz.oku(ad)
        return max(0, min(1000, round(s.taban + self._x[ad] + self.cihaz._kendiliginden(s))))


def olc(adet: int, tohum: int, *, etkili: bool, tau_ust: float, bekle: bool) -> dict[str, float]:
    o = {"etki": 0, "bulunan": 0, "yanlis": 0, "yerinde_degil": 0, "saniye": 0.0}
    for i in range(adet):
        zor = rastgele_cihaz(tohum + i, etkili=etkili)
        c = GecikmeliCihaz(zor, tau_ust, random.Random(i))
        once = dict(zor._durum)
        sar = partial(BekleyenKanal, saat=c.simdi, uyu=c.uyu) if bekle else None
        r = semayla_kesfet(c, ayarlar_arasi=True, tohum=i, bekleyen=sar)
        gercek, bulunan = zor.gercek_etkiler(), {(a, s) for a, s, _ in r.etkiler()}
        o["etki"] += len(gercek)
        o["bulunan"] += len(gercek & bulunan)
        o["yanlis"] += len(bulunan - gercek)
        o["yerinde_degil"] += zor._durum != once
        o["saniye"] += c.t / adet
    return o


if __name__ == "__main__":
    adet = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    tohum = int(sys.argv[2]) if len(sys.argv) > 2 else 8_000_000
    for etkili in (True, False):
        for tau in (0.011, 0.5, 2.0):
            for bekle in (False, True):
                o = olc(adet, tohum, etkili=etkili, tau_ust=tau, bekle=bekle)
                print(f"etkili={etkili} gecikme<={tau} bekle={bekle}: {o['bulunan']}/{o['etki']} "
                      f"yanlış={o['yanlis']} yerinde değil={o['yerinde_degil']} cihaz başına "
                      f"{o['saniye']:.0f} sn")
