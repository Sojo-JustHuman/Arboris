"""İnternetten getirme: yalnızca izinli sitelere ve kullanıcının verdiği adrese, her bağlantı kaydedilerek.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: internet
    Kullananlar: arayuz.sunucu, internet.vikipedi, internet.yardimci
"""

from __future__ import annotations

import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dal.internet import IZINLI_SITELER

EN_COK_BAYT = 40 * 2**20  # bir belge en çok 40 MB
ZAMAN_ASIMI = 30.0
KIMLIK = "Arboris (yerel asistan; https://github.com/Sojo-JustHuman/Arboris)"


class InternetHatasi(Exception):
    pass


@dataclass(slots=True)
class Baglanti:
    adres: str
    durum: str  # "tamam", "hata: …", "izin yok"
    bayt: int = 0
    zaman: float = field(default_factory=time.time)

    def sozluk(self) -> dict[str, Any]:
        return {"adres": self.adres, "durum": self.durum, "bayt": self.bayt, "zaman": self.zaman}


class Getirici:
    """``izinli_adresler``: kullanıcının bu mesajda açıkça yazdığı adresler (yalnızca onlar, ek olarak)."""

    def __init__(self, izinli_adresler: tuple[str, ...] = ()) -> None:
        self.izinli_adresler = set(izinli_adresler)
        self.kayit: list[Baglanti] = []

    def izinli_mi(self, adres: str) -> bool:
        u = urllib.parse.urlsplit(adres)
        if u.scheme != "https":
            return False
        return u.hostname in IZINLI_SITELER or adres in self.izinli_adresler

    def getir(self, adres: str, en_cok: int = EN_COK_BAYT) -> tuple[bytes, str]:
        """(içerik, içerik türü). İzin yoksa, bağlanamazsa ya da çok büyükse InternetHatasi."""
        if not self.izinli_mi(adres):
            self.kayit.append(Baglanti(adres, "izin yok"))
            raise InternetHatasi(f"izinli olmayan adres: {adres}")
        istek = urllib.request.Request(adres, headers={"User-Agent": KIMLIK, "Accept-Encoding": "identity"})
        try:
            with urllib.request.urlopen(istek, timeout=ZAMAN_ASIMI) as r:
                son = r.geturl()
                if son != adres and not self.izinli_mi(son):
                    raise InternetHatasi(f"izinli olmayan bir adrese yönlendirdi: {son}")
                veri = r.read(en_cok + 1)
                tur = r.headers.get("Content-Type", "")
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
            self.kayit.append(Baglanti(adres, f"hata: {e}"))
            raise InternetHatasi(f"{adres}: {e}") from e
        except InternetHatasi as e:
            self.kayit.append(Baglanti(adres, f"hata: {e}"))
            raise
        if len(veri) > en_cok:
            self.kayit.append(Baglanti(adres, "hata: çok büyük", len(veri)))
            raise InternetHatasi(f"{adres}: {en_cok // 2**20} MB'tan büyük")
        self.kayit.append(Baglanti(adres, "tamam", len(veri)))
        return veri, tur

    def indir(self, adres: str, hedef: Path, en_cok: int) -> int:
        """Büyük dosyayı belleğe almadan diske indirir (ör. model); bayt sayısını döndürür."""
        if not self.izinli_mi(adres):
            self.kayit.append(Baglanti(adres, "izin yok"))
            raise InternetHatasi(f"izinli olmayan adres: {adres}")
        istek = urllib.request.Request(adres, headers={"User-Agent": KIMLIK, "Accept-Encoding": "identity"})
        n = 0
        try:
            with urllib.request.urlopen(istek, timeout=ZAMAN_ASIMI) as r, hedef.open("wb") as f:
                son = r.geturl()
                if son != adres and urllib.parse.urlsplit(son).scheme != "https":
                    raise InternetHatasi(f"https olmayan bir adrese yönlendirdi: {son}")
                for parca in iter(lambda: r.read(2**20), b""):
                    n += len(parca)
                    if n > en_cok:
                        raise InternetHatasi(f"{adres}: {en_cok // 2**20} MB'tan büyük")
                    f.write(parca)
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
            self.kayit.append(Baglanti(adres, f"hata: {e}", n))
            raise InternetHatasi(f"{adres}: {e}") from e
        except InternetHatasi as e:
            self.kayit.append(Baglanti(adres, f"hata: {e}", n))
            raise
        self.kayit.append(Baglanti(adres, "tamam", n))
        return n
