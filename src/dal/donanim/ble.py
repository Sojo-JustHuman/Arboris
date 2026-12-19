"""Bluetooth fişi (düşük enerjili Bluetooth, BLE): herhangi bir BLE cihazı ve onun sahtesi.

BLE'nin ortak dili GATT'tır: cihaz, içindeki değerleri numaralı "özellik"ler olarak kendisi tanıtır ve her
birinin okunur mu, yazılır mı olduğunu söyler. Bu fiş yalnızca o dili bilir; marka, model, uygulama bilmez.

    okunan özellik              -> okunur kanal (sensör)
    okunan ve yazılan özellik   -> sürülebilir kanal
    yalnızca bildiren özellik   -> bildirdiği son değer okunur kanal olur
    yalnızca yazılan özellik    -> kanal **olmaz**: önceki değeri bilinemez, geri konamaz

Cihaz kendini tarif ediyorsa (standardın "kullanıcı açıklaması", "biçim" ve "geçerli aralık" ekleri) ad,
sayı biçimi ve aralık oradan gelir. Etmiyorsa değer işaretsiz tam sayı sayılır ve dar bir aralık kullanılır.
Yazılım güncelleme, bağlantı ayarı ve ilaç/şeker pompası gibi sağlık hizmetlerine hiç yazılmaz. Eşleşme ya
da şifre isteyen özellik zorlanmaz, atlanır.

Arboris'in kart dilini konuşan bir kart (``kart.py``), BLE'nin yaygın "seri hat" hizmetiyle kablosuz da
bağlanır; o zaman kanallarını kart dilinde kendisi tanıtır.

Gerçek Bluetooth için isteğe bağlı ``bleak`` gerekir. Gerçek bir cihazda henüz denenmedi.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: donanim.kanal, donanim.kart, donanim.tasiyici
    Kullananlar: arayuz.sunucu
"""

from __future__ import annotations

import asyncio
import contextlib
import importlib
import queue
import random
import re
import threading
import time
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field
from functools import partial
from typing import Any, Protocol

from dal.donanim.kanal import KanalBilgi
from dal.donanim.kart import KartTasiyici, SahteKart
from dal.donanim.tasiyici import CihazKimlik, TasiyiciHatasi

_TABAN = "-0000-1000-8000-00805f9b34fb"
SERI_HAT = "6e400001-b5a3-f393-e0a9-e50e24dcca9e"  # yaygın BLE seri hat hizmeti
SERI_YAZ = "6e400002-b5a3-f393-e0a9-e50e24dcca9e"
SERI_OKU = "6e400003-b5a3-f393-e0a9-e50e24dcca9e"

#: Bluetooth standardının ortak adları (her üreticide aynı): kısa numara -> (Türkçe, İngilizce, işaretli mi)
STANDART: dict[str, tuple[str, str, bool]] = {
    "2a19": ("Pil düzeyi", "Battery level", False),
    "2a6e": ("Sıcaklık", "Temperature", True),
    "2a6f": ("Nem", "Humidity", False),
    "2a6d": ("Basınç", "Pressure", False),
    "2a06": ("Uyarı düzeyi", "Alert level", False),
    "2a56": ("Dijital", "Digital", False),
    "2a58": ("Analog", "Analog", False),
}
#: Hiç yazılmayan hizmetler: bağlantı ayarı, kimlik, yazılım güncelleme (yarım kalırsa cihaz açılmaz), sağlık.
YAZILMAZ = frozenset({"1800", "1801", "180a", "fe59", "00001530", "1d14d6ee", "f000ffc0", "8018", "8d53dc1d",
                      "1808", "181f", "183a"})
_TEHLIKELI_AD = re.compile(r"dfu|ota\b|firmware|bootload|factory|reset|update|unlock|password|passkey", re.I)
#: Standardın biçim ekindeki tam sayı türleri: tür -> (bayt, işaretli)
_BICIM = {1: (1, False), 4: (1, False), 6: (2, False), 8: (4, False), 0x0C: (1, True), 0x0E: (2, True),
          0x10: (4, True)}


class BleHatasi(OSError):
    """Bluetooth yolunda sorun: bağlantı koptu, süre doldu ya da cihaz izin vermedi."""


@dataclass(frozen=True)
class Ozellik:
    """Cihazın tanıttığı bir GATT özelliği.
    ``yetki``: read | write | write-without-response | notify | indicate."""

    tutamac: int
    uuid: str
    hizmet: str
    yetki: frozenset[str]
    aciklama: str = ""
    bicim: bytes = b""  # 0x2904
    aralik: bytes = b""  # 0x2906


class BleYolu(Protocol):
    """Bluetooth'un kendisi: gerçek radyo ya da sahtesi. Sorunlar ``BleHatasi`` olarak gelir."""

    parca: int  # bir seferde gönderilebilen en çok bayt

    def tara(self) -> list[CihazKimlik]: ...

    def baglan(self, kimlik: str) -> list[Ozellik]: ...

    def oku(self, tutamac: int) -> bytes: ...

    def yaz(self, tutamac: int, veri: bytes, cevapli: bool) -> None: ...

    def dinle(self, tutamac: int, gelen: Callable[[bytes], None]) -> None: ...

    def bagli(self) -> bool: ...

    def kapat(self) -> None: ...


def kisa(uuid: str) -> str:
    """Standart numaranın dört hanesi; üreticinin kendi numarasında ilk sekiz hane."""
    u = uuid.lower()
    return u[4:8] if u.startswith("0000") and u.endswith(_TABAN) else u[:8]


class _BleHat:
    """Kart dili için BLE seri hattı. Uzun satır, bağlantının izin verdiği boyda parçalara bölünür."""

    def __init__(self, yol: BleYolu, yaz: Ozellik, oku: Ozellik) -> None:
        self._yol, self._yaz = yol, yaz
        self._gelen: queue.SimpleQueue[bytes] = queue.SimpleQueue()
        yol.dinle(oku.tutamac, self._gelen.put)

    def gonder(self, veri: bytes) -> None:
        for i in range(0, len(veri), self._yol.parca):
            self._yol.yaz(self._yaz.tutamac, veri[i : i + self._yol.parca], "write" in self._yaz.yetki)

    def al(self, sure: float) -> bytes:
        try:
            return self._gelen.get(timeout=max(0.0, sure))
        except queue.Empty:
            if not self._yol.bagli():
                raise BleHatasi("Bluetooth bağlantısı koptu") from None
            return b""

    def kapat(self) -> None:
        pass  # yolu BleTasiyici kapatır


@dataclass
class _Kanal:
    oz: Ozellik
    boy: int
    isaretli: bool
    bilgi: KanalBilgi


class BleTasiyici:
    """Herhangi bir BLE cihazını kanallara çeviren fiş. Cihazı tanımaz; ne tanıttıysa onu sunar."""

    BILDIRIM_BEKLE = 1.5  # yalnızca bildiren sensörlerin ilk değerini bekleme süresi (saniye)

    def __init__(self, yol: BleYolu, *, bildirim_bekle: float | None = None, kart_bekle: float = 1.0) -> None:
        self._yol = yol
        self._bildirim_bekle = self.BILDIRIM_BEKLE if bildirim_bekle is None else bildirim_bekle
        self._kart_bekle = kart_bekle
        self._kart: KartTasiyici | None = None
        self._kanal: dict[str, _Kanal] = {}
        self._etiket: dict[str, tuple[str, str]] = {}
        self._bildirilen: dict[int, bytes] = {}
        self._son: dict[str, int] = {}
        self.atlanan: list[tuple[str, str]] = []  # (özellik, neden): neyin neden kanal olmadığı

    def cihazlar(self) -> list[CihazKimlik]:
        try:
            return self._yol.tara()
        except OSError as e:
            raise TasiyiciHatasi(f"Bluetooth taranamadı: {e}") from e

    def baglan(self, kimlik: str) -> None:
        self.kapat()
        try:
            ozellikler = self._yol.baglan(kimlik)
            hat = {o.uuid.lower(): o for o in ozellikler if o.hizmet.lower() == SERI_HAT}
            yaz, oku = hat.get(SERI_YAZ), hat.get(SERI_OKU)
            if yaz is not None and oku is not None and self._karta_baglan(kimlik, yaz, oku):
                return
            self._tanit(ozellikler)
        except (OSError, TasiyiciHatasi) as e:
            self.kapat()
            raise TasiyiciHatasi(f"Bluetooth ile bağlanamadım: {e}") from e

    def _karta_baglan(self, kimlik: str, yaz: Ozellik, oku: Ozellik) -> bool:
        kart = KartTasiyici(lambda: [], lambda _: _BleHat(self._yol, yaz, oku), bekleme=self._kart_bekle)
        try:
            kart.baglan(kimlik)
        except TasiyiciHatasi:
            if not self._yol.bagli():
                raise
            return False  # seri hattı var ama kart dilini konuşmuyor: sıradan bir BLE cihazı
        self._kart = kart
        return True

    # --- cihazın tanıttıklarını kanala çevirme ---

    def _tanit(self, ozellikler: list[Ozellik]) -> None:
        bildiren = [o for o in ozellikler if o.yetki & {"notify", "indicate"} and "read" not in o.yetki]
        dinlenen = 0
        for o in bildiren:
            try:
                self._yol.dinle(o.tutamac, partial(self._bildir, o.tutamac))
                dinlenen += 1
            except OSError as e:
                if not self._yol.bagli():
                    raise
                self.atlanan.append((kisa(o.uuid), str(e)))
        son = time.monotonic() + self._bildirim_bekle
        while len(self._bildirilen) < dinlenen and time.monotonic() < son:
            time.sleep(0.02)
        for o in ozellikler:
            neden = self._kanal_yap(o)
            if neden:
                self.atlanan.append((o.aciklama or kisa(o.uuid), neden))

    def _bildir(self, tutamac: int, veri: bytes) -> None:
        self._bildirilen[tutamac] = veri

    def _kanal_yap(self, o: Ozellik) -> str:
        """Özelliği kanala çevirir; çevrilemiyorsa nedenini verir."""
        if "read" in o.yetki:
            try:
                ham = self._yol.oku(o.tutamac)
            except OSError as e:
                if not self._yol.bagli():
                    raise
                return f"okunamadı ({e})"  # izin ya da eşleşme istiyor: zorlanmaz
        elif o.tutamac in self._bildirilen:
            ham = self._bildirilen[o.tutamac]
        elif o.yetki & {"notify", "indicate"}:
            return "henüz değer bildirmedi"
        else:
            return "yazılıyor ama okunamıyor: eski hâline konamaz"
        standart = STANDART.get(kisa(o.uuid))
        if len(o.bicim) >= 1 and o.bicim[0] not in _BICIM:
            return "tam sayı değil"
        boy, isaretli = _BICIM[o.bicim[0]] if o.bicim else (len(ham), standart is not None and standart[2])
        if boy != len(ham) or boy not in (1, 2, 4):
            return f"sayı değil ({len(ham)} bayt)"
        deger = int.from_bytes(ham, "little", signed=isaretli)
        yazilir = ("read" in o.yetki and bool(o.yetki & {"write", "write-without-response"})
                   and kisa(o.hizmet) not in YAZILMAZ and not _TEHLIKELI_AD.search(o.aciklama)
                   and (boy < 4 or bool(o.aralik)))
        alt, ust = self._aralik(o, boy, isaretli, deger, yazilir)
        if not alt < ust:
            return "geçerli aralığı boş"
        ad = self._ad(o, standart)
        bilgi = KanalBilgi(ad, okunur=True, yazilir=yazilir, alt=alt, ust=ust)
        self._kanal[ad] = _Kanal(o, boy, isaretli, bilgi)
        etiket = _temiz(o.aciklama)
        if etiket:
            self._etiket[ad] = (etiket, etiket)
        elif standart is not None:
            self._etiket[ad] = standart[:2]
        return ""

    @staticmethod
    def _aralik(o: Ozellik, boy: int, isaretli: bool, deger: int, yazilir: bool) -> tuple[int, int]:
        if len(o.aralik) == 2 * boy:  # cihaz kendi geçerli aralığını söylüyor
            return (int.from_bytes(o.aralik[:boy], "little", signed=isaretli),
                    int.from_bytes(o.aralik[boy:], "little", signed=isaretli))
        if o.bicim[:1] == b"\x01":
            return 0, 1
        if not yazilir:
            n = 8 * boy
            return (-(1 << (n - 1)), (1 << (n - 1)) - 1) if isaretli else (0, (1 << n) - 1)
        if not isaretli and boy == 1 and deger in (0, 1):
            return 0, 1  # daha fazlasını bilmiyoruz: gördüğümüzün dışına çıkma
        tavan = max(127 if isaretli else 255, abs(deger))
        return (-tavan if isaretli else 0), tavan

    def _ad(self, o: Ozellik, standart: tuple[str, str, bool] | None) -> str:
        """Her bağlantıda aynı kalan ad: öğrenilenler bu ada bağlıdır. Tutamaç değil, numara kullanılır."""
        kok = f"{kisa(o.hizmet)}_{kisa(o.uuid)}" if standart is None else (
            re.sub(r"\W+", "_", standart[1].lower()) + f"_{kisa(o.hizmet)}")
        ad, n = kok, 1
        while ad in self._kanal:
            n += 1
            ad = f"{kok}_{n}"
        return ad

    # --- Tasiyici arayüzü ---

    def kanal_bilgileri(self, seviye: str) -> list[KanalBilgi]:
        if self._kart is not None:
            return self._kart.kanal_bilgileri(seviye)
        return [k.bilgi for k in self._kanal.values()]

    def yasam_hatti(self) -> list[str]:
        return []  # bağlantıyı kesebilecek hizmetler zaten yazılır kanal olmaz

    def hafif_kanallar(self) -> list[str]:
        # GATT zararsızlık bilgisi taşımaz: öneri yok, kullanıcı seçer
        return self._kart.hafif_kanallar() if self._kart is not None else []

    def etiketler(self) -> dict[str, tuple[str, str]]:
        return self._kart.etiketler() if self._kart is not None else dict(self._etiket)

    def oku(self, ad: str) -> int:
        if self._kart is not None:
            return self._kart.oku(ad)
        k = self._kanal.get(ad)
        if k is None:
            raise TasiyiciHatasi(f"bilinmeyen kanal: {ad}")
        try:
            ham = self._yol.oku(k.oz.tutamac) if "read" in k.oz.yetki else self._bildirilen[k.oz.tutamac]
            if "read" not in k.oz.yetki and not self._yol.bagli():
                raise BleHatasi("bağlantı koptu")  # son bildirilen değer artık geçmişten kalma
        except OSError as e:
            raise TasiyiciHatasi(f"Bluetooth'tan okunamadı: {e}") from e
        if len(ham) != k.boy:
            raise TasiyiciHatasi(f"değerin biçimi değişti: {ad}")
        self._son[ad] = int.from_bytes(ham, "little", signed=k.isaretli)
        return self._son[ad]

    def son_okunan(self, ad: str) -> int | None:
        return self._kart.son_okunan(ad) if self._kart is not None else self._son.get(ad)

    def yaz(self, ad: str, deger: int) -> None:
        if self._kart is not None:
            self._kart.yaz(ad, deger)
            return
        k = self._kanal.get(ad)
        if k is None or not k.bilgi.yazilir or not k.bilgi.alt <= int(deger) <= k.bilgi.ust:
            raise TasiyiciHatasi(f"yazılamaz kanal ya da değer: {ad}")
        self._son.clear()  # cihaz değişti: eski okumalar geçersiz
        try:
            self._yol.yaz(k.oz.tutamac, int(deger).to_bytes(k.boy, "little", signed=k.isaretli),
                          "write" in k.oz.yetki)
        except OSError as e:
            raise TasiyiciHatasi(f"Bluetooth'a yazılamadı: {e}") from e

    def canli(self) -> bool:
        return self._yol.bagli()

    def kapat(self) -> None:
        self._kart = None
        self._yol.kapat()
        self._kanal, self._etiket, self._bildirilen, self._son, self.atlanan = {}, {}, {}, {}, []


def _temiz(s: str) -> str:
    """Cihazın verdiği ad ekranda görünecek: denetim karakterleri atılır, kısaltılır."""
    return " ".join("".join(c if c.isprintable() else " " for c in s).split())[:40]


# --- gerçek Bluetooth (isteğe bağlı bleak) ---

def _bleak() -> Any:
    try:
        return importlib.import_module("bleak")
    except ImportError as e:
        raise TasiyiciHatasi("Bluetooth için ek parça (bleak) kurulu değil") from e


class BleakYolu:
    """Bilgisayarın Bluetooth'u. ``bleak`` eşzamansız çalışır; kendi iş parçacığında koşar, burası bekler."""

    SURE = 15.0

    def __init__(self, tarama: float = 6.0) -> None:
        self._bleak = _bleak()
        self._tarama = tarama
        self._istemci: Any = None
        self._gorulen: dict[str, Any] = {}
        self.parca = 20
        self._dongu = asyncio.new_event_loop()
        threading.Thread(target=self._dongu.run_forever, daemon=True, name="ble").start()

    def _kos(self, is_: Coroutine[Any, Any, Any], sure: float | None = None) -> Any:
        gelecek = asyncio.run_coroutine_threadsafe(is_, self._dongu)
        try:
            return gelecek.result(sure or self.SURE)
        except TimeoutError as e:
            gelecek.cancel()
            raise BleHatasi("cihaz cevap vermedi") from e
        except OSError as e:
            raise BleHatasi(str(e)) from e
        except Exception as e:  # bleak'in kendi hata türleri işletim sistemine göre değişir
            # Bluetooth hiç kullanılamıyorsa e.args = (açıklama, neden)
            raise BleHatasi(str(e.args[0]) if e.args else type(e).__name__) from e

    def tara(self) -> list[CihazKimlik]:
        async def is_() -> Any:
            return await self._bleak.BleakScanner.discover(timeout=self._tarama, return_adv=True)

        bulunan = self._kos(is_(), self._tarama + self.SURE)
        self._gorulen = {adres: cihaz for adres, (cihaz, _) in bulunan.items()}
        # adı olanlar önce, yakın olan önce
        sirali = sorted((not (ilan.local_name or cihaz.name), -ilan.rssi, adres,
                         _temiz(ilan.local_name or cihaz.name or ""))
                        for adres, (cihaz, ilan) in bulunan.items())
        return [CihazKimlik(adres, ad) for _, _, adres, ad in sirali]

    def baglan(self, kimlik: str) -> list[Ozellik]:
        async def is_() -> list[Ozellik]:
            istemci = self._bleak.BleakClient(self._gorulen.get(kimlik, kimlik))
            await istemci.connect()
            self._istemci = istemci
            out = []
            for h in istemci.services:
                for c in h.characteristics:
                    ek = {}
                    for d in c.descriptors:
                        if kisa(d.uuid) in {"2901", "2904", "2906"}:
                            try:
                                ek[kisa(d.uuid)] = bytes(await istemci.read_gatt_descriptor(d.handle))
                            except Exception:  # açıklama okunamazsa cihaz yine kullanılır
                                continue
                    out.append(Ozellik(c.handle, str(c.uuid).lower(), str(h.uuid).lower(),
                                       frozenset(c.properties),
                                       ek.get("2901", b"").decode("utf-8", "replace").strip("\0"),
                                       ek.get("2904", b""), ek.get("2906", b"")))
            self.parca = max(20, int(getattr(istemci, "mtu_size", 23)) - 3)
            return out

        return list(self._kos(is_(), 40.0))

    def _acik(self) -> Any:
        if self._istemci is None or not self._istemci.is_connected:
            raise BleHatasi("bağlantı yok")
        return self._istemci

    def oku(self, tutamac: int) -> bytes:
        return bytes(self._kos(self._acik().read_gatt_char(tutamac)))

    def yaz(self, tutamac: int, veri: bytes, cevapli: bool) -> None:
        self._kos(self._acik().write_gatt_char(tutamac, veri, response=cevapli))

    def dinle(self, tutamac: int, gelen: Callable[[bytes], None]) -> None:
        self._kos(self._acik().start_notify(tutamac, lambda _, veri: gelen(bytes(veri))))

    def bagli(self) -> bool:
        return self._istemci is not None and bool(self._istemci.is_connected)

    def kapat(self) -> None:
        istemci, self._istemci = self._istemci, None
        if istemci is not None:
            with contextlib.suppress(BleHatasi):
                self._kos(istemci.disconnect())


_YOL: BleakYolu | None = None


def ble_tasiyici() -> BleTasiyici:
    """Bilgisayarın Bluetooth'u. Taramada görülen cihazlar bağlanırken de bilinsin diye yol ortaktır."""
    global _YOL
    if _YOL is None:
        _YOL = BleakYolu()
    return BleTasiyici(_YOL)


def _neden(e: BaseException | None) -> str:
    """Bluetooth neden kullanılamıyor? ``bleak``in bildirdiği neden, hatanın kaynak zincirinden."""
    while e is not None:
        ad = str(getattr(getattr(e, "reason", None), "name", ""))
        if ad == "POWERED_OFF":
            return "ble_acik_degil"
        if ad in {"NO_BLUETOOTH", "NO_BLE_CENTRAL_ROLE"}:
            return "ble_donanim_yok"
        if ad.startswith("DENIED"):
            return "ble_izin_yok"
        e = e.__cause__
    return "ble_kapali"


def ble_teshis() -> dict[str, object]:
    """Çevredeki BLE cihazları; yoksa neden: ek parça yok, Bluetooth kapalı ya da kimse görünmüyor."""
    try:
        t = ble_tasiyici()
    except TasiyiciHatasi:
        return {"kod": "bleak_yok", "gorulen": []}
    try:
        g = [{"seri": c.kimlik, "durum": "device", "model": c.etiket or "?"} for c in t.cihazlar()]
    except TasiyiciHatasi as e:
        return {"kod": _neden(e), "ayrinti": str(e), "gorulen": []}
    return {"kod": "tamam" if g else "ble_yok", "gorulen": g}


# --- sahte Bluetooth: elde cihaz yokken denemek ve sınamak için ---

@dataclass
class SahteOzellik:
    """``deger``: durumdan baytları üretir; ``al``: yazılanı duruma işler (kabul etmezse yok sayar)."""

    oz: Ozellik
    deger: Callable[[], bytes] | None = None
    al: Callable[[bytes], None] | None = None


@dataclass
class SahteBleCihaz:
    kimlik: str
    etiket: str
    ozellikler: list[SahteOzellik]
    durum: dict[str, int] = field(default_factory=dict)
    yazilan: list[tuple[int, bytes]] = field(default_factory=list)


class SahteBleYolu:
    """Radyonun sahtesi: gerçek yolla aynı sözleri söyler, aynı yerde aynı hatayı verir."""

    def __init__(self, cihazlar: list[SahteBleCihaz], parca: int = 20) -> None:
        self._cihazlar = {c.kimlik: c for c in cihazlar}
        self.parca, self.menzilde = parca, True
        self._acik: SahteBleCihaz | None = None
        self._dinleyen: dict[int, Callable[[bytes], None]] = {}

    def tara(self) -> list[CihazKimlik]:
        return [CihazKimlik(c.kimlik, c.etiket) for c in self._cihazlar.values()] if self.menzilde else []

    def baglan(self, kimlik: str) -> list[Ozellik]:
        if not self.menzilde or kimlik not in self._cihazlar:
            raise BleHatasi("cihaz görünmüyor")
        self._acik = self._cihazlar[kimlik]
        return [o.oz for o in self._acik.ozellikler]

    def _bul(self, tutamac: int, yetki: set[str]) -> SahteOzellik:
        if not self.bagli() or self._acik is None:
            raise BleHatasi("bağlantı koptu")
        o = next(o for o in self._acik.ozellikler if o.oz.tutamac == tutamac)
        if not o.oz.yetki & yetki:
            raise BleHatasi("izin yok")
        return o

    def oku(self, tutamac: int) -> bytes:
        o = self._bul(tutamac, {"read"})
        if o.deger is None:
            raise BleHatasi("eşleşme gerekiyor")
        return o.deger()

    def yaz(self, tutamac: int, veri: bytes, cevapli: bool) -> None:
        o = self._bul(tutamac, {"write" if cevapli else "write-without-response"})
        if len(veri) > self.parca:
            raise BleHatasi("parça çok büyük")
        assert self._acik is not None
        self._acik.yazilan.append((tutamac, veri))
        if o.al is not None:
            o.al(veri)
        self.bildir()

    def dinle(self, tutamac: int, gelen: Callable[[bytes], None]) -> None:
        self._bul(tutamac, {"notify", "indicate"})
        self._dinleyen[tutamac] = gelen
        self.bildir()

    def bildir(self) -> None:
        for o in self._acik.ozellikler if self._acik is not None else []:
            while o.oz.tutamac in self._dinleyen and o.deger is not None and (veri := o.deger()):
                self._dinleyen[o.oz.tutamac](veri)
                if o.oz.uuid != SERI_OKU:  # seri hatta cevap birden çok parça sürebilir
                    break

    def bagli(self) -> bool:
        return self._acik is not None and self.menzilde

    def kapat(self) -> None:
        self._acik = None
        self._dinleyen.clear()


def std(no: str) -> str:
    return f"0000{no}{_TABAN}"


def _sayi(d: dict[str, int], ad: str, boy: int) -> tuple[Callable[[], bytes], Callable[[bytes], None]]:
    def al(veri: bytes) -> None:
        if len(veri) == boy:
            d[ad] = int.from_bytes(veri, "little")

    return lambda: d[ad].to_bytes(boy, "little"), al


def sahte_lamba(tohum: int = 0) -> SahteBleCihaz:
    """Kendini standartça tarif eden bir lamba; yanında dokunulmaması gereken özellikler de var."""
    d = {"isik": 30, "fan": 0}
    r = random.Random(tohum)
    u8, u16 = b"\x04" + bytes(6), b"\x06" + bytes(6)
    oku, al = _sayi(d, "isik", 1)
    foku, fal = _sayi(d, "fan", 1)
    ozel = "a1b2{:04x}-1234-4abc-8def-001122334455"
    o = [
        SahteOzellik(Ozellik(3, std("2a00"), std("1800"), frozenset({"read", "write"})), lambda: b"L"),
        SahteOzellik(Ozellik(11, ozel.format(2), ozel.format(1), frozenset({"read", "write"}), "Lamba", u8,
                             bytes([0, 100])), oku, al),
        SahteOzellik(Ozellik(14, ozel.format(3), ozel.format(1), frozenset({"read", "write"}), "Fan",
                             b"\x01" + bytes(6)), foku, fal),
        SahteOzellik(Ozellik(17, ozel.format(4), ozel.format(1), frozenset({"read", "notify"}),
                             "Işık sensörü", u16),
                     lambda: (200 + 6 * d["isik"] + r.randint(-3, 3)).to_bytes(2, "little")),
        SahteOzellik(Ozellik(20, ozel.format(5), ozel.format(1), frozenset({"notify"}), "Akım ölçer", u16),
                     lambda: (90 + 400 * d["fan"] + r.randint(-3, 3)).to_bytes(2, "little")),
        SahteOzellik(Ozellik(23, std("2a19"), std("180f"), frozenset({"read"})), lambda: b"\x57"),
        SahteOzellik(Ozellik(26, ozel.format(6), ozel.format(1), frozenset({"write"}), "Komut")),
        SahteOzellik(Ozellik(29, std("2a3f"), std("fe59"), frozenset({"read", "write"})), lambda: b"\x00"),
    ]
    return SahteBleCihaz("SAHTE-LAMBA", "Sahte Bluetooth lamba", o, d)


def sahte_ble_kart(kart: SahteKart) -> SahteBleCihaz:
    """Kart dilini BLE seri hattından konuşan kart (kablosuz ESP32 gibi)."""
    bekleyen: list[bytes] = []

    def ver() -> bytes:
        return bekleyen.pop(0) if bekleyen else b""

    def al(veri: bytes) -> None:
        cevap = kart.al(veri)
        bekleyen.extend(cevap[i : i + 20] for i in range(0, len(cevap), 20))

    return SahteBleCihaz("SAHTE-BLE-KART", "Sahte Bluetooth kart", [
        SahteOzellik(Ozellik(5, SERI_YAZ, SERI_HAT, frozenset({"write-without-response"})), None, al),
        SahteOzellik(Ozellik(8, SERI_OKU, SERI_HAT, frozenset({"notify"})), ver)], kart.durum)


def sahte_ble_tasiyici(cihazlar: list[SahteBleCihaz]) -> BleTasiyici:
    return BleTasiyici(SahteBleYolu(cihazlar), bildirim_bekle=0.2)
