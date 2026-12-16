"""Birikimi ölçer: Arboris bir cihazı çözdükten sonra benzer cihazları daha az denemeyle mi çözüyor?

Yalıtılmış (bellekte) bir depoda bir cihaz dizisi sırayla keşfedilir; her cihaz ayrıca hiçbir önbilgi
olmadan da keşfedilir. Böylece aynı cihaz için iki sayı yan yana durur: bilgisiz kaç test, biriktirerek kaç
test. Doğruluk taklit cihazın gizli kablolamasıyla ölçülür. Kullanıcının deposuna (~/.dal) hiçbir şey
yazılmaz.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.store, donanim.dal, donanim.sema, donanim.taklit
    Kullananlar: arayuz.sunucu, donanim.__main__
"""

from __future__ import annotations

from dataclasses import dataclass

from dal.core.store import BranchStore
from dal.donanim.dal import kaydet, onbilgi_bul
from dal.donanim.sema import SemaSonucu, semayla_kesfet
from dal.donanim.taklit import TaklitCihaz, kutu_cihaz

DIZI = (("Kutu A", "A"), ("Kutu A, ikinci birim", "A2"), ("Kutu B, benzer model", "B"))


@dataclass
class Olcum:
    """Bir keşfin ölçümü, gizli gerçeğe göre."""

    test: int  # yapılan deney sayısı (birlikte sürülen kanallar tek deney sayılır)
    dogru: int  # türüyle birlikte doğru çözülen etki
    yanlis: int  # yanlış çözülen etki (olmamalı)
    toplam: int  # cihazdaki gerçek etki sayısı
    geri_alinamaz: int  # cihazda yapılan geri alınamaz değişiklik
    onbilgiden: int  # burada denenmeyip önceki cihazdan doğru bilinen etki

    def sozluk(self) -> dict[str, int]:
        return dict(self.__dict__)


@dataclass
class Satir:
    cihaz: str
    bilgisiz: Olcum
    biriktirerek: Olcum
    kaynak: str | None  # önbilginin geldiği cihaz
    benzerlik: float
    kacinilan: list[str]
    tuttu: list[str]
    tutmadi: list[str]

    def sozluk(self) -> dict[str, object]:
        return {"cihaz": self.cihaz, "bilgisiz": self.bilgisiz.sozluk(),
                "biriktirerek": self.biriktirerek.sozluk(), "kaynak": self.kaynak,
                "benzerlik": self.benzerlik, "kacinilan": self.kacinilan,
                "tuttu": self.tuttu, "tutmadi": self.tutmadi}


def _olc(c: TaklitCihaz, r: SemaSonucu) -> Olcum:
    gercek = c.gercek_baglantilar()
    bulunan = set(r.etkiler())
    onb = {e for e in r.onbilgiden() if e[2] != "sabit"}
    return Olcum(len(r.testler), len(bulunan & gercek), len(bulunan - gercek), len(gercek),
                 len(r.geri_alinamaz), len(onb & gercek))


def olc(dizi: tuple[tuple[str, str], ...] = DIZI) -> list[Satir]:
    """Diziyi sırayla keşfeder; her cihaz için bilgisiz ve biriktirerek keşfi yan yana ölçer."""
    store = BranchStore()  # yalıtılmış: yalnızca bellekte
    out = []
    for ad, model in dizi:
        bilgisiz_cihaz = kutu_cihaz(model)
        bilgisiz = semayla_kesfet(bilgisiz_cihaz)
        c = kutu_cihaz(model)
        ob = onbilgi_bul(store, c)
        r = semayla_kesfet(c, onbilgi=ob)
        kaydet(c, store, ad, r)
        out.append(Satir(ad, _olc(bilgisiz_cihaz, bilgisiz), _olc(c, r),
                         ob.cihaz if ob else None, ob.benzerlik if ob else 0.0,
                         r.kacinilan, r.tuttu, r.tutmadi))
    return out
