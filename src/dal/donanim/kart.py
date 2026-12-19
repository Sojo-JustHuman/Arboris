"""Kart fişi: kullanıcının kendi yaptığı cihaz (ESP32, Arduino ve benzeri) ve onun sahtesi.

Kartın içinde küçük bir yazılım durur (``kartlar/arboris_kart``) ve parçalarını kendisi tanıtır: hangi
kanal var, okunur mu yazılır mı, hangi aralıkta. Arboris kartı önceden bilmez; yalnızca aşağıdaki
dili konuşur.

Kart dili, satır satır düz metin. Her satır ``<no> <söz>*<XXXX>``: ``no`` sorunun numarasıdır (cevap aynı
numarayla döner, geciken eski cevap karışmaz), ``XXXX`` satırın sağlamasıdır (CRC-16; bozulan satır atılır,
soru yinelenir; yolda bozulmuş bir komut yanlış parçayı çalıştırmaz):

    TANI        -> KART <sürüm> <kimlik> <kanal sayısı> <kartın adı>
    K <i>       -> K <i> <ad> <r|w|rw> <alt> <üst> <hafif 0/1> <okunur ad>
    OKU         -> D <değer0> <değer1> …   (okunamayan kanal: -)
    YAZ <i> <d> -> T <i> <kartın uyguladığı değer>
    yanlış söz  -> H <neden>

Küçük kartların alma belleği dardır (çoğunda 64 bayt); bu yüzden satır **parça parça** gönderilir ve
kart parçaları satır sonuna kadar biriktirip birleştirir. ``YAZ`` yinelenebilir: aynı değeri iki kez
yazmak bir şeyi bozmaz.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: donanim.kanal, donanim.tasiyici
    Kullananlar: arayuz.sunucu, donanim.ble
"""

from __future__ import annotations

import importlib
import math
import random
import time
from collections.abc import Callable
from typing import Any, Protocol

from dal.donanim.kanal import KanalBilgi
from dal.donanim.tasiyici import CihazKimlik, TasiyiciHatasi

PARCA = 32  # bir seferde gönderilen en çok bayt
SATIR_EN_COK = 96  # kartın biriktireceği en uzun satır
HIZ = 115200


def saglama(govde: bytes) -> int:
    """CRC-16/CCITT-FALSE: kart yazılımındaki ``saglama`` ile aynı."""
    x = 0xFFFF
    for b in govde:
        x ^= b << 8
        for _ in range(8):
            x = ((x << 1) ^ 0x1021 if x & 0x8000 else x << 1) & 0xFFFF
    return x


def satir_yap(no: int, soz: str) -> bytes:
    govde = f"{no} {soz}".encode()
    return govde + b"*%04X\n" % saglama(govde)


def satir_coz(satir: bytes) -> tuple[int, str] | None:
    """Sağlaması tutan satırı (no, söz) olarak verir; bozuk ya da yabancı satırda None."""
    govde, ayrac, xx = satir.strip().rpartition(b"*")
    try:
        if not ayrac or len(xx) != 4 or int(xx, 16) != saglama(govde):
            return None
        no, _, soz = govde.decode("utf-8").partition(" ")
        return int(no), soz
    except ValueError:  # UnicodeDecodeError da bir ValueError'dır
        return None


class Hat(Protocol):
    """İki yönlü bayt yolu: seri port, sahte kart, ileride Bluetooth."""

    def gonder(self, veri: bytes) -> None: ...

    def al(self, sure: float) -> bytes:
        """En çok ``sure`` saniye bekleyip gelmiş baytları verir (yoksa boş)."""
        ...

    def kapat(self) -> None: ...


class KartTasiyici:
    """Kart dilini konuşan fiş. ``ac(kimlik)`` hattı açar; gerisi her kartta aynıdır."""

    def __init__(self, listele: Callable[[], list[CihazKimlik]], ac: Callable[[str], Hat],
                 *, bekleme: float = 1.0, deneme: int = 4) -> None:
        self._listele, self._ac = listele, ac
        self.bekleme, self.deneme = bekleme, deneme
        self._hat: Hat | None = None
        self._koptu = False
        self._no = 0
        self._gelen = b""
        self._kanal: list[KanalBilgi] = []
        self._sira: dict[str, int] = {}
        self._hafif: list[str] = []
        self._etiket: dict[str, tuple[str, str]] = {}
        self._anlik: dict[str, int] | None = None
        self._verilen: set[str] = set()
        self.kart_adi = ""

    def cihazlar(self) -> list[CihazKimlik]:
        return self._listele()

    def _sor(self, soz: str, bekle: str) -> list[str]:
        """Soruyu gönderir, numarası ve başı tutan cevabın kalan sözcüklerini verir; gelmezse yineler."""
        if self._hat is None:
            raise TasiyiciHatasi("kart bağlantısı koptu" if self._koptu else "karta bağlı değil")
        self._no = self._no % 999 + 1
        satir = satir_yap(self._no, soz)
        red = ""
        try:
            for _ in range(self.deneme):
                for i in range(0, len(satir), PARCA):  # parça parça; kart satır sonunda birleştirir
                    self._hat.gonder(satir[i:i + PARCA])
                son = time.monotonic() + self.bekleme
                while (kalan := son - time.monotonic()) > 0:
                    self._gelen += self._hat.al(kalan)
                    *satirlar, self._gelen = self._gelen.split(b"\n")
                    for s in satirlar:
                        c = satir_coz(s)
                        if c is None or c[0] != self._no:
                            continue
                        bas, _, gerisi = c[1].partition(" ")
                        if bas == bekle:
                            return gerisi.split(" ")
                        if bas == "H":
                            red = gerisi or "?"
                            son = 0.0  # yolda bozulmuş olabilir: bir kez daha sor
        except OSError as e:
            self._hat, self._koptu = None, True
            raise TasiyiciHatasi(f"kart bağlantısı koptu: {e}") from e
        if red:
            raise TasiyiciHatasi(f"kart kabul etmedi: {red}")
        raise TasiyiciHatasi("kart cevap vermiyor")

    def baglan(self, kimlik: str) -> None:
        self.kapat()
        try:
            self._hat = self._ac(kimlik)
        except OSError as e:
            raise TasiyiciHatasi(f"kart açılamadı: {e}") from e
        try:
            self._tanis()
        except (ValueError, IndexError) as e:
            self.kapat()
            raise TasiyiciHatasi(f"kartın tanıtımı anlaşılmadı: {e}") from e
        except TasiyiciHatasi:
            self.kapat()
            raise

    def _tanis(self) -> None:
        surum, _, adet, *ad = self._sor("TANI", "KART")
        if surum != "1":
            raise TasiyiciHatasi(f"kartın yazılımı başka sürüm: {surum}")
        self.kart_adi = " ".join(ad)
        self._kanal, self._sira, self._hafif, self._etiket = [], {}, [], {}
        for i in range(int(adet)):
            no, kanal, yon, alt, ust, hafif, *etiket = self._sor(f"K {i}", "K")
            if int(no) != i or kanal in self._sira or yon not in ("r", "w", "rw") or int(alt) >= int(ust):
                raise TasiyiciHatasi(f"kartın {i}. kanalı yanlış tanımlanmış: {kanal}")
            self._kanal.append(KanalBilgi(kanal, okunur="r" in yon, yazilir="w" in yon,
                                          alt=int(alt), ust=int(ust)))
            self._sira[kanal] = i
            if hafif == "1":
                self._hafif.append(kanal)
            if any(etiket):
                self._etiket[kanal] = (" ".join(etiket), " ".join(etiket))
        self._anlik = None

    def kanal_bilgileri(self, seviye: str) -> list[KanalBilgi]:
        return list(self._kanal)

    def yasam_hatti(self) -> list[str]:
        return []  # kartın bağlantısı bir kanal değildir; hiçbir yazma onu kesemez

    def hafif_kanallar(self) -> list[str]:
        return list(self._hafif)

    def etiketler(self) -> dict[str, tuple[str, str]]:
        return dict(self._etiket)

    def oku(self, ad: str) -> int:
        if ad not in self._sira:
            raise TasiyiciHatasi(f"bilinmeyen kanal: {ad}")
        if self._anlik is None or ad in self._verilen:  # ilk okuma ya da yeni bir okuma turu
            d = self._sor("OKU", "D")
            if len(d) != len(self._kanal):
                raise TasiyiciHatasi("kart eksik değer verdi")
            self._anlik = {k.ad: int(x) for k, x in zip(self._kanal, d, strict=True) if x != "-"}
            self._verilen = set()
        self._verilen.add(ad)
        if ad not in self._anlik:
            raise TasiyiciHatasi(f"okunamaz kanal: {ad}")
        return self._anlik[ad]

    def son_okunan(self, ad: str) -> int | None:
        return None if self._anlik is None else self._anlik.get(ad)

    def yaz(self, ad: str, deger: int) -> None:
        b = next((k for k in self._kanal if k.ad == ad), None)
        if b is None or not b.yazilir:
            raise TasiyiciHatasi(f"yazılamaz kanal: {ad}")
        self._anlik = None
        self._sor(f"YAZ {self._sira[ad]} {int(deger)}", "T")

    def canli(self) -> bool:
        try:
            self._sor("TANI", "KART")
            return True
        except TasiyiciHatasi:
            return False

    def kapat(self) -> None:
        if self._hat is not None:
            self._hat.kapat()
        self._hat, self._gelen, self._anlik, self._koptu = None, b"", None, False


# --- gerçek kart: USB seri port (isteğe bağlı pyserial) ---

def _pyserial() -> Any:
    try:
        importlib.import_module("serial.tools.list_ports")
        return importlib.import_module("serial")
    except ImportError as e:
        raise TasiyiciHatasi("pyserial kurulu değil") from e


def seri_portlar() -> list[CihazKimlik]:
    """USB'den takılı seri portlar. Hangisinin Arboris yazılımı taşıdığı bağlanınca anlaşılır."""
    return [CihazKimlik(str(p.device), str(p.description or p.device))
            for p in _pyserial().tools.list_ports.comports() if p.vid is not None]


class SeriHat:
    def __init__(self, port: str) -> None:
        self._p = _pyserial().Serial(port, HIZ, timeout=0.05, write_timeout=2)
        time.sleep(2)  # birçok kart port açılınca yeniden başlar

    def gonder(self, veri: bytes) -> None:
        self._p.write(veri)
        self._p.flush()

    def al(self, sure: float) -> bytes:
        self._p.timeout = min(sure, 0.2)
        return bytes(self._p.read(max(1, self._p.in_waiting)))

    def kapat(self) -> None:
        self._p.close()


def kart_tasiyici() -> KartTasiyici:
    return KartTasiyici(seri_portlar, lambda k: SeriHat(k))


def kart_teshis() -> dict[str, object]:
    """Takılı kartlar ya da neden görünmedikleri: pyserial_yok / kart_yok / tamam."""
    try:
        portlar = seri_portlar()
    except TasiyiciHatasi:
        return {"kod": "pyserial_yok", "gorulen": []}
    return {"kod": "tamam" if portlar else "kart_yok",
            "gorulen": [{"seri": p.kimlik, "durum": "device", "model": p.etiket} for p in portlar]}


# --- sahte kart: elde kart yokken aynı dili konuşan benzetim ---

class SahteKart:
    """Üzerinde lamba, motor, servo ve ısıtıcı; karşılarında ışık, akım, açı ve sıcaklık ölçen sensörler olan
    bir kart. Isıtıcı yavaştır: sıcaklık hedefine saniyenin kesirlerinde değil, yavaş yavaş varır.

    Yalnızca bayt alır ve bayt verir; Arboris'e gerçek kartın vereceğinden fazlasını söylemez. Alma belleği
    gerçek kartlardaki gibi dardır: okunmadan taşan bayt kaybolur."""

    KIMLIK = "sahte-kart"
    BELLEK = 64

    ISINMA = 0.3  # sıcaklığın zaman sabiti (saniye)

    def __init__(self, tohum: int = 0, saat: Callable[[], float] = time.monotonic) -> None:
        self.kanallar = [
            ("led", "rw", 0, 255, 1, "Lamba"), ("motor", "rw", 0, 1, 0, "Motor"),
            ("servo", "rw", 0, 180, 0, "Servo açısı"), ("isitici", "rw", 0, 1, 0, "Isıtıcı"),
            ("sicaklik", "r", 0, 1023, 0, "Sıcaklık sensörü"), ("isik", "r", 0, 1023, 0, "Işık sensörü"),
            ("akim", "r", 0, 1023, 0, "Akım ölçer"), ("aci", "r", 0, 1023, 0, "Açı ölçer"),
            ("dugme", "r", 0, 1, 0, "Düğme"),
        ]
        self.durum = {"led": 40, "motor": 0, "servo": 90, "isitici": 0}
        self._saat, self._isi, self._isi_an = saat, 0.0, saat()
        self._rast = random.Random(tohum)
        self._birikim = b""

    def _isin(self) -> float:
        an = self._saat()
        hedef = 250.0 * self.durum["isitici"]
        self._isi = hedef + (self._isi - hedef) * math.exp((self._isi_an - an) / self.ISINMA)
        self._isi_an = an
        return self._isi

    def _oku(self, ad: str) -> int:
        if ad in self.durum:
            return self.durum[ad]
        gurultu = self._rast.randint(-3, 3)
        return {"isik": 110 + self.durum["led"] * 3 + gurultu,
                "sicaklik": round(220 + self._isin()) + gurultu // 2,
                "akim": 60 + 340 * self.durum["motor"] + gurultu,
                "aci": 100 + self.durum["servo"] * 4 + gurultu, "dugme": 0}[ad]

    def al(self, veri: bytes) -> bytes:
        """Gelen parçayı biriktirir; tamamlanan her satıra cevap verir."""
        self._birikim += veri[:self.BELLEK]
        *satirlar, self._birikim = self._birikim.split(b"\n")
        if len(self._birikim) > SATIR_EN_COK:
            self._birikim = b""
        cevap = b""
        for s in satirlar:
            c = satir_coz(s) if len(s) <= SATIR_EN_COK else None
            if c is not None:
                cevap += satir_yap(c[0], self._cevap(c[1].split(" ")))
        return cevap

    def _cevap(self, s: list[str]) -> str:
        try:
            if s == ["TANI"]:
                return f"KART 1 {self.KIMLIK} {len(self.kanallar)} Sahte kart"
            if s == ["OKU"]:
                return "D " + " ".join(str(self._oku(k[0])) for k in self.kanallar)
            if s[0] == "K" and len(s) == 2 and 0 <= int(s[1]) < len(self.kanallar):
                return f"K {int(s[1])} " + " ".join(str(x) for x in self.kanallar[int(s[1])])
            if s[0] == "YAZ" and len(s) == 3 and 0 <= int(s[1]) < len(self.kanallar):
                ad, yon, alt, ust, *_ = self.kanallar[int(s[1])]
                if "w" not in yon:
                    return "H yazilamaz"
                self._isin()  # o ana kadarki ısınma eski değerle
                self.durum[ad] = max(alt, min(ust, int(s[2])))
                return f"T {int(s[1])} {self.durum[ad]}"
        except ValueError:
            pass
        return "H anlamadim"


class SahteHat:
    """Sahte karta giden kablo. ``bozulma``: her baytın yolda bozulma ya da kaybolma olasılığı."""

    def __init__(self, kart: SahteKart, *, bozulma: float = 0.0, tohum: int = 0) -> None:
        self.kart, self.bozulma, self.takili = kart, bozulma, True
        self.parcalar: list[int] = []  # gönderilen parçaların boyu
        self._rast = random.Random(tohum)
        self._cikan = b""

    def _yol(self, veri: bytes) -> bytes:
        if not self.bozulma:
            return veri
        out = bytearray()
        for b in veri:
            if self._rast.random() < self.bozulma:
                if self._rast.random() < 0.5:
                    continue
                b ^= 1 << self._rast.randrange(8)
            out.append(b)
        return bytes(out)

    def gonder(self, veri: bytes) -> None:
        if not self.takili:
            raise OSError("kablo çıktı")
        self.parcalar.append(len(veri))
        self._cikan += self._yol(self.kart.al(self._yol(veri)))

    def al(self, sure: float) -> bytes:
        if not self.takili:
            raise OSError("kablo çıktı")
        if not self._cikan:
            time.sleep(min(sure, 0.005))
        veri, self._cikan = self._cikan, b""
        return veri

    def kapat(self) -> None:
        self._cikan = b""


def sahte_kart_tasiyici(kart: SahteKart) -> KartTasiyici:
    return KartTasiyici(lambda: [CihazKimlik(SahteKart.KIMLIK, "Sahte kart")], lambda _: SahteHat(kart))
