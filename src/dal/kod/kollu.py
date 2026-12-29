"""Kod görevlerini kollarla çözmek: her görev bir kol, beyin çekirdeği en umutlu kola verir.

Bir kolun işi dilimlerden oluşur (``ara_dilim``, dilim başına en çok ``DILIM`` aday):

1. Kütüphane, bu kolun son baktığından beri değiştiyse ve işine yarayacak parça varsa önce
   **parça dilimi** (parçalarla kurulan adaylar; kısa ve çoğu zaman en umutlusu).
2. Değilse **taban dilimi**: parçasız aileler, kaldığı yerden.
3. Denenecek bir şey kalmadıysa **uyur**; yalnızca işine yarayacak bir parça gelince uyanır.

Akıllı beyin her dilimde puanlar (``Oncelik``): ``değer × başarı ihtimali / kalan maliyet``.

* **değer**: 1 + bu kolun bulacağı parçanın uyandırabileceği uyuyan kol sayısı (kritik yol).
* **sonraki dilimin başarı ihtimali**: aynı imzalı (girdi türleri → çıktı türü) işler geçmişte kaçıncı
  dilimde çözüldü? "Şimdiye kadar çözülmediyse bir sonraki dilimde çözülme ihtimali" buradan öğrenilir.
  Deneyim yokken taze kollar önde (kısa iş önce): çoğu iş ilk dilimde çözülür; uzun süren arama umut
  kaybeder ve çekirdeği kilitlemez. Parça dilimlerinin başarısı ayrıca öğrenilir.
* **maliyet**: her dilim bir dilimdir; puan dilim başına beklenen kazançtır.

Tahminler (``Tahmin``) deneyimle güncellenir; depo verilirse her imza bir dal olur ve başarı/başarısızlık
o dalın kanıtına yazılır (şeffaf: Dallar'da görünür, yanlış çıkarsa şüpheli olur).

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.birikim, core.branch, core.evidence, core.kollar, core.lifecycle,
        kod.cozucu, kod.diller, kod.gorev
    Kullananlar: kod.__main__
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from dal.core.birikim import Birikim
from dal.core.branch import Branch, BranchKind, Provenance
from dal.core.evidence import Outcome
from dal.core.kollar import Beyin, KolKaydi
from dal.core.lifecycle import State
from dal.kod.cozucu import ALAN, Cozum, _imza, ara_dilim, dogrula, kaydet, parca_secimi
from dal.kod.diller import Dil
from dal.kod.gorev import Gorev

#: Bir dilimde denenen en çok aday: beyin her dilimden sonra çekirdeği yeniden dağıtır
DILIM = 1000


@dataclass
class _Imza:
    cozulen: int = 0
    vazgecilen: int = 0
    dilimler: list[int] = field(default_factory=list)  # taban aramasında çözülenler kaçıncı dilimde çözüldü
    taban_vazgecilen: list[int] = field(default_factory=list)  # çözülemeyenler kaç taban dilimi harcadı
    parca_denenen: int = 0
    parca_basarili: int = 0


@dataclass
class Tahmin:
    """İmza başına öğrenilen tahminler. Depo verilirse her imza bir ``kural`` dalıdır; sonuçlar kanıtına yazılır."""

    store: Any = None
    bolge: str = "birikim/tahmin"
    imzalar: dict[str, _Imza] = field(default_factory=dict)

    def taban_ihtimali(self, imza: str, d: int) -> float:
        """``d`` taban dilimi çözmeden geçtiyse, bir sonrakinde çözülme ihtimali (öğrenilmiş tehlike oranı).
        Önsel: 1/(d+2); taze kol önde, uzun süren arama umut kaybeder."""
        s = self.imzalar.get(imza, _Imza())
        burada = sum(1 for x in s.dilimler if x == d + 1)
        sonra = sum(1 for x in s.dilimler if x >= d + 1) + sum(1 for x in s.taban_vazgecilen if x >= d + 1)
        return (burada + 1 / (d + 2)) / (sonra + 1)

    def parca_ihtimali(self, imza: str) -> float:
        s = self.imzalar.get(imza, _Imza())
        return (s.parca_basarili + 1) / (s.parca_denenen + 2)

    def parca_sonucu(self, imza: str, basarili: bool) -> None:
        s = self.imzalar.setdefault(imza, _Imza())
        s.parca_denenen += 1
        s.parca_basarili += basarili

    def kaydet(self, imza: str, cozuldu: bool, taban_dilimi: int | None) -> None:
        """İş bitti. ``taban_dilimi``: tabanda çözüldüyse kaçıncı dilimde; parçayla çözüldüyse None."""
        s = self.imzalar.setdefault(imza, _Imza())
        if cozuldu:
            s.cozulen += 1
            if taban_dilimi is not None:
                s.dilimler.append(taban_dilimi)
        else:
            s.vazgecilen += 1
            if taban_dilimi is not None:
                s.taban_vazgecilen.append(taban_dilimi)
        if self.store is not None:
            b = self.store.ensure(Branch.create(self.bolge, BranchKind.KURAL, {"tahmin": "imza", "alan": ALAN,
                                                                             "imza": imza}, [],
                                                provenance=Provenance.KESFEDILDI, state=State.ADAY))
            self.store.record(b.id, Outcome.KESIN if cozuldu else Outcome.YANLIS)


@dataclass
class _Kol:
    g: Gorev
    girdi: tuple[str, ...]
    donus: str
    taban_bas: int = 0
    taban_bitti: bool = False
    denenen_parcalar: tuple[str, ...] = ()  # son parça diliminde hangi parçalarla denendi
    dilim: int = 0
    taban_dilim: int = 0
    deneme: int = 0

    @property
    def imza(self) -> str:
        return f"{','.join(self.girdi)}->{self.donus}"


def _ulasilir(girdi: tuple[str, ...], birikim: Birikim) -> set[str]:
    alandaki = list(birikim.alan_parcalari(ALAN).values())
    eldeki = set(girdi) | {"sayi"}
    for _ in range(2):
        eldeki |= {p.donus for p in alandaki if p.girdi_turleri and all(t in eldeki for t in p.girdi_turleri)}
    return eldeki


def kollu_coz(gorevler: list[Gorev], dil: Dil, anlam: dict[str, str], birikim: Birikim, *,
              dusunen: int | None = None, surec: bool = True, akilli: bool = True,
              tahmin: Tahmin | None = None) -> tuple[Beyin, dict[str, KolKaydi]]:
    """Her görev bir kol. ``akilli=False``: basit beyin (sıraya geliş), karşılaştırma için."""
    beyin = Beyin(dusunen) if dusunen else Beyin()
    beyin.surec = surec
    tahmin = tahmin if tahmin is not None else Tahmin(getattr(birikim, "store", None))
    kollar: dict[str, _Kol] = {}

    def secilen(k: _Kol) -> tuple[str, ...]:
        return tuple(p.ad for p in parca_secimi(k.g, birikim, anlam)[0])

    def parca_dilimi_bekliyor(k: _Kol) -> bool:
        """Bu kola yarayan parçalar son denediğinden beri değişti mi? (ilgisiz parça yeniden denetmez)"""
        s = secilen(k)
        return bool(s) and set(s) != set(k.denenen_parcalar)

    def oncelik(ad: str) -> tuple[float, str]:
        k = kollar[ad]
        if parca_dilimi_bekliyor(k):
            p, tur = tahmin.parca_ihtimali(k.imza), "parça dilimi"
        else:
            p, tur = tahmin.taban_ihtimali(k.imza, k.taban_dilim), f"{k.taban_dilim + 1}. taban dilimi"
        uyandiracak = sum(1 for u in beyin.uyuyan_kollar()
                          if u != ad and all(t in _ulasilir(kollar[u].girdi, birikim) for t in k.girdi))
        puan = 10 * (1 + uyandiracak) * p
        return puan, f"{tur}; bu dilimde çözme tahmini %{100 * p:.0f}; {uyandiracak} uyuyan kolu uyandırabilir"

    if akilli:
        beyin.oncelik = oncelik

    def kol_isi(g: Gorev) -> Any:
        girdi, donus = _imza(g)
        k = kollar[g.ad] = _Kol(g, girdi, donus)

        def ise_yarar(p: Any) -> bool:
            return p is not None and p.ad in {x.ad for x in birikim.sec(ALAN, girdi, donus, haric=g.ad)}

        async def isle(ad: str) -> Cozum | None:
            try:
                while True:
                    sirali, parcalar = parca_secimi(g, birikim, anlam)
                    yalniz: tuple[str, ...] = ()
                    if parca_dilimi_bekliyor(k):
                        kaynak, bas = "parca", 0
                        # yalnızca yeni gelen parçaları kullanan adaylar: eskilerle kurulanlar denenmişti
                        yalniz = tuple(p.ad for p in sirali if p.ad not in k.denenen_parcalar) \
                            if k.denenen_parcalar else ()
                        k.denenen_parcalar = tuple(p.ad for p in sirali)
                    elif not k.taban_bitti:
                        kaynak, bas = "taban", k.taban_bas
                    else:
                        await beyin.olay_bekle(ad, "yeni_parca", ise_yarar)
                        continue
                    c = await beyin.dusun(ad, ara_dilim, g, dil, anlam, sirali, parcalar, kaynak, bas, DILIM,
                                          yalniz)
                    k.dilim += 1
                    k.deneme += c.deneme
                    if kaynak == "taban":
                        k.taban_dilim += 1
                        k.taban_bas += c.deneme
                        k.taban_bitti = c.tukendi and not c.bulundu
                    else:
                        tahmin.parca_sonucu(k.imza, c.bulundu)
                    if c.bulundu:
                        c.deneme = k.deneme
                        await beyin.bekle(ad, "kum havuzu", lambda c=c: dogrula(c, dil, anlam))  # type: ignore[misc]
                        yeni = await beyin.yaz(lambda c=c: kaydet(c, dil, anlam, birikim))  # type: ignore[misc]
                        tahmin.kaydet(k.imza, c.dogrulandi, k.taban_dilim if kaynak == "taban" else None)
                        if yeni:
                            beyin.olay("yeni_parca", birikim.bul(ALAN, g.ad))
                        return c
            except BaseException:
                tahmin.kaydet(k.imza, False, k.taban_dilim)
                raise

        return isle

    kayitlar = beyin.yurut({g.ad: kol_isi(g) for g in gorevler})
    return beyin, kayitlar
