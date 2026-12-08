"""Kollar: tek akıl, aynı anda birçok iş. Bekleyen kol kapanır, yer kaplamaz.

Başka sistemler birden çok yapay zekâyı birbirine bağlar; her biri ayrı akıldır, birbirine metinle
bilgi taşır. Burada akıl tektir: bütün kollar aynı hafızayı, aynı birikimi ve aynı kanıt sistemini
kullanır. Bir kolun bulduğunu öteki kol, kimse ona anlatmadan, bir sonraki adımında kullanır.

Bir kol üç hâlden birindedir:

* **düşünüyor**: işlemci gerektiren iş (arama, hesap). Aynı anda düşünen kol sayısı çekirdek
  sayısıyla sınırlıdır (``dusunen``); fazlası sırada bekler.
* **bekliyor**: dışarıdan bir sonuç (kum havuzunda çalışan kod, internet, tampon modeli). Bekleyen
  kol hiçbir işlemci kullanmaz; o sırada başka bir kol düşünür.
* **uyuyor**: bir olay (``olay_bekle("yeni_parca", kosul)``). Örneğin bir kol, işini çözmek için henüz
  var olmayan bir parçaya ihtiyaç duyuyorsa uyur; başka bir kol **işine yarayacak** bir parça bulunca
  (``kosul`` gelen veriye bakar) uyanır ve yeniden dener. İşine yaramayan parça onu boşuna uyandırmaz.
  Uyuyan bütün kollar ve başka hiçbir iş kalmadıysa uyandıracak bir şey de yoktur: kollar
  ``Uyandiracak yok`` ile uyanır ve vazgeçer (kilitlenme olmaz).

**Beyin** çekirdeği kime vereceğine karar verir. Basit beyin (``oncelik=None``) sıraya geliş
düzenine göre verir. Akıllı beyin alanın verdiği ``oncelik(kol) → (puan, neden)`` ile en yüksek puanlı
isteği seçer; uzun süre sırada kalan kolun puanı yaşlandıkça artar (``yaslanma``), kimse sonsuza kadar
aç kalmaz. Kollar işlerini dilimlere böldüğü için (her ``dusun`` bir dilim) umutsuz bir arama çekirdeği
kilitlemez: her dilimden sonra yeniden sıraya girer. Her kararın nedeni ``kararlar``'da durur.

Hafızaya yazmak tek kapıdan yapılır (``yaz``): kollar aynı anda düşünür ama sırayla yazar; hafıza
dosyası bozulmaz.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: kod.kollu
"""

from __future__ import annotations

import asyncio
import os
import time
from collections.abc import Awaitable, Callable, Coroutine
from concurrent.futures import Executor, ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, TypeVar

T = TypeVar("T")


def _olcerek(is_: Callable[..., Any], *args: Any) -> tuple[Any, float]:
    """İşi çalıştırır ve yalnızca çalışma süresini ölçer (sırada beklemek düşünme sayılmaz)."""
    t = time.perf_counter()
    return is_(*args), time.perf_counter() - t


def varsayilan_dusunen() -> int:
    """Aynı anda düşünecek kol sayısı: çekirdeklerin yarısı (en az 1, en çok 6); arayüz için pay kalsın."""
    return max(1, min(6, (os.cpu_count() or 2) // 2))


class UyandiracakYok(Exception):
    """Kol bir olayı bekliyordu ama olayı tetikleyebilecek başka kol kalmadı."""


@dataclass
class KolKaydi:
    ad: str
    hal: str = "sırada"  # sırada · düşünüyor · bekliyor · uyuyor · bitti · vazgeçti · hata
    dusunme: float = 0.0
    sirada: float = 0.0  # düşünmek için boş çekirdek beklediği süre
    dilim: int = 0  # kaç kez düşündü
    bitis: float = 0.0  # başlangıçtan kaç saniye sonra bitti
    bekleme: float = 0.0
    uyuma: float = 0.0
    uyanma: int = 0
    not_: str = ""
    sonuc: Any = None


@dataclass
class _Istek:
    kol: str
    hazir: asyncio.Future[None]
    zaman: float


@dataclass
class _Uyuyan:
    kol: str
    olay: str
    kosul: Callable[[Any], bool] | None
    uyandir: asyncio.Event


@dataclass
class Karar:
    zaman: float
    kol: str
    puan: float
    neden: str
    bekleyen: int  # o an sırada kaç istek vardı


@dataclass
class Beyin:
    """Kolları yürüten tek akıl. ``surec=True``: düşünme ayrı süreçlerde (gerçek paralellik);
    ``False``: iş parçacıklarında (testler ve küçük işler için)."""

    dusunen: int = field(default_factory=varsayilan_dusunen)
    surec: bool = True
    kollar: dict[str, KolKaydi] = field(default_factory=dict)
    #: None: basit beyin (sıraya geliş). Verilirse: kol → (puan, neden); en yüksek puan önce düşünür
    oncelik: Callable[[str], tuple[float, str]] | None = None
    yaslanma: float = 1.0  # sırada geçen her saniye puana eklenen
    kararlar: list[Karar] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._havuz: Executor | None = None
        self._kapi = asyncio.Lock()
        self._sira: list[_Istek] = []
        self._uyuyanlar: list[_Uyuyan] = []
        self._bos = self.dusunen
        self._canli = 0
        self._t0 = time.perf_counter()

    def uyuyan_kollar(self) -> list[str]:
        return [u.kol for u in self._uyuyanlar]

    def _dagit(self) -> None:
        """Boş çekirdek oldukça sıradaki en öncelikli isteğe ver."""
        while self._bos > 0 and self._sira:
            simdi = time.perf_counter()
            if self.oncelik is None:
                secilen, puan, neden = self._sira[0], 0.0, "sıraya geliş"
            else:
                adaylar = []
                for ist in self._sira:
                    try:
                        p, n = self.oncelik(ist.kol)
                    except Exception as h:  # puanlayamamak kolu durdurmaz; yalnızca öne almaz
                        p, n = 0.0, f"puanlanamadı ({type(h).__name__})"
                    yas = (simdi - ist.zaman) * self.yaslanma
                    adaylar.append((p + yas, f"{n}; sırada {simdi - ist.zaman:.1f} sn", ist))
                puan, neden, secilen = max(adaylar, key=lambda a: a[0])
            self._sira.remove(secilen)
            self._bos -= 1
            self.kararlar.append(Karar(simdi - self._t0, secilen.kol, puan, neden, len(self._sira) + 1))
            if not secilen.hazir.done():
                secilen.hazir.set_result(None)

    # ---- kolların kullandıkları
    async def dusun(self, kol: str, is_: Callable[..., T], *args: Any) -> T:
        """İşlemci gerektiren iş: düşünen kol sayısı sınırlıdır."""
        k = self.kollar[kol]
        k.hal = "sırada"
        dongu = asyncio.get_running_loop()
        t = time.perf_counter()
        ist = _Istek(kol, dongu.create_future(), t)
        self._sira.append(ist)
        self._dagit()
        await ist.hazir
        k.sirada += time.perf_counter() - t
        k.hal = "düşünüyor"
        assert self._havuz is not None
        try:
            sonuc, sure = await dongu.run_in_executor(self._havuz, _olcerek, is_, *args)
        finally:
            self._bos += 1
            self._dagit()
        k.dusunme += sure
        k.dilim += 1
        return sonuc  # type: ignore[no-any-return]

    async def bekle(self, kol: str, ne: str, is_: Awaitable[T] | Callable[[], T]) -> T:
        """Dışarıdan sonuç beklemek: bu sırada kol işlemci kullanmaz. ``is_`` bir bekleme nesnesi
        ya da engelleyen bir fonksiyon olabilir (fonksiyon ayrı bir iş parçacığında bekletilir)."""
        k = self.kollar[kol]
        k.hal, k.not_ = "bekliyor", ne
        t = time.perf_counter()
        try:
            if callable(is_):
                return await asyncio.to_thread(is_)
            return await is_
        finally:
            k.bekleme += time.perf_counter() - t

    async def olay_bekle(self, kol: str, olay: str, kosul: Callable[[Any], bool] | None = None) -> Any:
        """Olay gerçekleşene kadar uyu; ``kosul`` verilirse yalnızca olayın verisi koşulu tutunca uyan.
        Uyandıran veriyi döner. Uyandıracak kimse kalmamışsa ``UyandiracakYok``."""
        k = self.kollar[kol]
        u = _Uyuyan(kol, olay, kosul, asyncio.Event())
        k.hal, k.not_ = "uyuyor", olay
        self._uyuyanlar.append(u)
        t = time.perf_counter()
        try:
            self._kilit_denetle()
            await u.uyandir.wait()
            if getattr(u.uyandir, "_kimse_yok", False):
                raise UyandiracakYok(olay)
            k.uyanma += 1
            return getattr(u.uyandir, "_veri", None)
        finally:
            if u in self._uyuyanlar:
                self._uyuyanlar.remove(u)
            k.uyuma += time.perf_counter() - t

    def olay(self, olay: str, veri: Any = None) -> int:
        """Olayı bekleyen ve koşulu tutan kolları uyandırır; kaç kol uyandığını döner."""
        n = 0
        for u in list(self._uyuyanlar):
            if u.olay == olay and (u.kosul is None or u.kosul(veri)):
                u.uyandir._veri = veri  # type: ignore[attr-defined]
                u.uyandir.set()
                self._uyuyanlar.remove(u)
                n += 1
        return n

    async def yaz(self, is_: Callable[[], T]) -> T:
        """Hafızaya yazmak tek kapıdan: kollar sırayla yazar."""
        async with self._kapi:
            return is_()

    # ---- yürütme
    def _kilit_denetle(self) -> None:
        """Canlı kolların hepsi uyuyorsa kimse onları uyandıramaz: hepsini vazgeçmek üzere uyandır."""
        if self._canli and len(self._uyuyanlar) >= self._canli:
            for u in self._uyuyanlar:
                u.uyandir._kimse_yok = True  # type: ignore[attr-defined]
                u.uyandir.set()
            self._uyuyanlar.clear()

    async def _kol(self, ad: str, govde: Callable[[str], Coroutine[Any, Any, Any]]) -> None:
        k = self.kollar[ad]
        try:
            k.sonuc = await govde(ad)
            k.hal = "bitti"
            k.bitis = time.perf_counter() - self._t0
        except UyandiracakYok as u:
            k.hal, k.not_ = "vazgeçti", f"“{u}” olayını bekledi; tetikleyecek kol kalmadı"
        except Exception as h:  # bir kolun hatası ötekileri durdurmaz
            k.hal, k.not_ = "hata", f"{type(h).__name__}: {h}"
        finally:
            self._canli -= 1
            self._kilit_denetle()

    async def _yurut(
        self, isler: dict[str, Callable[[str], Coroutine[Any, Any, Any]]]
    ) -> dict[str, KolKaydi]:
        self._kapi = asyncio.Lock()
        self._sira, self._uyuyanlar, self._bos = [], [], self.dusunen
        self._t0 = time.perf_counter()
        self.kararlar = []
        for ad in isler:
            self.kollar[ad] = KolKaydi(ad)
        self._canli = len(isler)
        await asyncio.gather(*(self._kol(ad, g) for ad, g in isler.items()))
        return self.kollar

    def yurut(self, isler: dict[str, Callable[[str], Coroutine[Any, Any, Any]]]) -> dict[str, KolKaydi]:
        """Her iş bir kol olur; hepsi bitince kayıtlar döner."""
        havuz_turu = ProcessPoolExecutor if self.surec else ThreadPoolExecutor
        with havuz_turu(max_workers=self.dusunen) as havuz:
            self._havuz = havuz
            try:
                return asyncio.run(self._yurut(isler))
            finally:
                self._havuz = None

    def ozet(self) -> str:
        ks = list(self.kollar.values())
        hal: dict[str, int] = {}
        for k in ks:
            hal[k.hal] = hal.get(k.hal, 0) + 1
        return (
            f"{len(ks)} kol, aynı anda en çok {self.dusunen} düşünen; "
            + ", ".join(f"{n} {h}" for h, n in hal.items())
            + f". Toplam düşünme {sum(k.dusunme for k in ks):.2f} sn, "
            f"sırada {sum(k.sirada for k in ks):.2f} sn, "
            f"bekleme {sum(k.bekleme for k in ks):.2f} sn, "
            f"uyuma {sum(k.uyuma for k in ks):.2f} sn, uyanma {sum(k.uyanma for k in ks)}."
        )
