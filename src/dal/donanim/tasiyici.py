"""Taşıyıcı: donanıma giden fişin dili. Keşif aklı buna değil, hep ``Kanal``a konuşur.

Bir cihaza bir şey söyleyebilmek için önce takıldığı fişin dilini konuşmak gerekir: USB seri hattın,
Bluetooth'un, telefonların USB hata ayıklama hattının (ADB) kendi genel yolu. Bu **cihaz bilgisi değil,
kablonun bilgisidir**; o fişe takılan her alet için aynıdır. Taşıyıcı tam da bunu yapar: takılı cihazları
listeler, birine bağlanır, o cihazın tanıttığı kanalları (adsız; anlamları bilinmez) sayar, okur, yazar.

Erişim seviyesi (``seviye``) taşıyıcının bilgisidir, çünkü neyin kanal olacağına fişin imkânları karar verir:
    "sinirli" — yalnızca fişin sunduğu ayar değerleri (anahtar = değer). Hepsi geri alınabilir.
    "orta"    — ek olarak sistem durum dökümleri okunur kanal olur (sensör, pil, servis). Yazılan yine
                yalnızca ayarlardır (geri alınabilir).
    "tam"     — fişin, kullanıcının yetkisiyle açtığı her şey: olay/komut kanalları. Burada geri alınamaz
                şeyler olabilir; güvenlik zarfı (``GercekCihaz``) bunu dikkatle karşılar.

Can damarı (``yasam_hatti``): fişin, yazılınca kendi bağlantısını kesecek kanal(lar)ı. Bu da cihazın değil
fişin bilgisidir; güvenlik zarfı bu kanallara hiç dokunmaz.

Hafif kanallar (``hafif_kanallar``): fişin, denenmesi zararsız ve geri alınabilir bildiği kanallar. Yalnızca
kullanıcıya tek tıkla seçim önerir; keşif aklına bir şey söylemez ve kendiliğinden hiçbir şeyi açmaz.
Okunur adlar (``etiketler``) da fişin bilgisidir ve yalnızca kumanda düğmelerinin üstünde görünür.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: donanim.kanal
    Kullananlar: arayuz.sunucu, donanim.__main__, donanim.ble, donanim.gercek, donanim.kablosuz,
        donanim.kart
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar, Protocol, runtime_checkable

from dal.donanim.kanal import KanalBilgi

TABLOLAR = ("system", "secure", "global")
SEVIYELER = ("sinirli", "orta", "tam")
_SEVIYE_SIRA = {s: i for i, s in enumerate(SEVIYELER)}


@dataclass(frozen=True)
class CihazKimlik:
    """Takılı bir fiziksel cihazın tanıtımı: fişin verdiği kimlik ve okunur bir etiket."""

    kimlik: str
    etiket: str


class TasiyiciHatasi(RuntimeError):
    """Fiş düzeyinde bir sorun: bağlantı yok, cihaz yanıt vermiyor, komut başarısız."""


@runtime_checkable
class Tasiyici(Protocol):
    """Fişin dili. Keşif aklı bunu doğrudan görmez; ``GercekCihaz`` bunu güvenli bir ``Kanal``a çevirir."""

    def cihazlar(self) -> list[CihazKimlik]:
        """Fişe takılı fiziksel cihazlar."""
        ...

    def baglan(self, kimlik: str) -> None:
        """Verilen kimlikteki cihaza bağlanır (sonraki okuma/yazmalar ona gider)."""
        ...

    def kanal_bilgileri(self, seviye: str) -> list[KanalBilgi]:
        """Bu erişim seviyesinde cihazın tanıttığı kanallar (anlamları bilinmez)."""
        ...

    def yasam_hatti(self) -> list[str]:
        """Yazılınca bağlantıyı kesecek kanallar: fiş bilir, keşif bunlara hiç dokunmamalı."""
        ...

    def hafif_kanallar(self) -> list[str]:
        """Denenmesi zararsız ve geri alınabilir bilinen kanallar; fiş bilmiyorsa boş (seçim önerisi)."""
        ...

    def etiketler(self) -> dict[str, tuple[str, str]]:
        """Fişin bildiği okunur adlar: kanal -> (Türkçe, İngilizce). Bilinmeyen kanal yer almaz."""
        ...

    def oku(self, ad: str) -> int:
        """``ad`` kanalının o anki değeri."""
        ...

    def yaz(self, ad: str, deger: int) -> None:
        """``ad`` kanalına ``deger`` yazar."""
        ...

    def son_okunan(self, ad: str) -> int | None:
        """Son yazmadan sonra zaten okunmuşsa o değer (cihaza sormadan); yoksa None."""
        ...

    def canli(self) -> bool:
        """Bağlantı hâlâ ayakta mı?"""
        ...

    def kapat(self) -> None:
        """Bağlantıyı bırakır."""
        ...


class TaklitTasiyici:
    """Gerçek fiş gelmeden güvenlik zarfını ve paneli sınamak için: bir ``Kanal``ı fiş gibi sunan taşıyıcı.

    İçteki cihazın kanallarını erişim seviyesine göre süzer, bir can damarı kanalı taşır (yazılınca bağlantı
    kopar), ve istenirse bağlantının kopmasını taklit eder. Böylece kopan bağlantı ve yarıda çökme durumları
    gerçek telefon olmadan sınanır."""

    def __init__(self, cihaz: object, *, seviye_kanallari: dict[str, list[str]] | None = None,
                 yasam_hatti: str | None = None, cihaz_kimlik: str = "taklit-1",
                 etiket: str = "taklit cihaz", hafif: tuple[str, ...] = (),
                 etiketler: dict[str, tuple[str, str]] | None = None) -> None:
        # cihaz: Kanal arayüzü (kanallar/oku/yaz) olan herhangi bir nesne (ör. TaklitCihaz)
        self._cihaz = cihaz
        self._kimlik = CihazKimlik(cihaz_kimlik, etiket)
        self._bagli = False
        self._canli = True
        self._yasam = yasam_hatti
        self._hafif = hafif
        self._etiketler = etiketler or {}
        tum = [k.ad for k in cihaz.kanallar()]  # type: ignore[attr-defined]
        # hangi kanal hangi seviyede görünür? verilmezse hepsi en düşük seviyede görünür
        self._seviye_kanallari = seviye_kanallari or {"sinirli": tum}

    def cihazlar(self) -> list[CihazKimlik]:
        return [self._kimlik]

    def baglan(self, kimlik: str) -> None:
        if kimlik != self._kimlik.kimlik:
            raise TasiyiciHatasi(f"bilinmeyen cihaz: {kimlik}")
        self._bagli = True
        self._canli = True

    def _gorunur(self, seviye: str) -> set[str]:
        s = _SEVIYE_SIRA.get(seviye, 0)
        return {ad for sv, adlar in self._seviye_kanallari.items()
                for ad in adlar if _SEVIYE_SIRA.get(sv, 99) <= s}

    def kanal_bilgileri(self, seviye: str) -> list[KanalBilgi]:
        gor = self._gorunur(seviye)
        return [k for k in self._cihaz.kanallar() if k.ad in gor]  # type: ignore[attr-defined]

    def yasam_hatti(self) -> list[str]:
        return [self._yasam] if self._yasam else []

    def hafif_kanallar(self) -> list[str]:
        return list(self._hafif)

    def etiketler(self) -> dict[str, tuple[str, str]]:
        return dict(self._etiketler)

    def _bagli_mi(self) -> None:
        if not self._bagli or not self._canli:
            raise TasiyiciHatasi("bağlantı yok")

    def oku(self, ad: str) -> int:
        self._bagli_mi()
        return int(self._cihaz.oku(ad))  # type: ignore[attr-defined]

    def yaz(self, ad: str, deger: int) -> None:
        self._bagli_mi()
        if ad == self._yasam and int(deger) > 0:
            self._canli = False  # can damarına yazıldı: bağlantı koptu (taklit)
            raise TasiyiciHatasi("can damarına yazıldı: bağlantı koptu")
        self._cihaz.yaz(ad, int(deger))  # type: ignore[attr-defined]

    def son_okunan(self, ad: str) -> int | None:
        return None

    def canli(self) -> bool:
        return self._bagli and self._canli

    def kapat(self) -> None:
        self._bagli = False

    def kopar(self) -> None:
        """Testlerde: bağlantıyı dışarıdan kopar (telefon çekildi, uyku, kablo düştü)."""
        self._canli = False


@dataclass
class AdbTasiyici:
    """Gerçek cihaz: USB hata ayıklama hattı (ADB) üzerinden. Cihaza özel hiçbir şey bilmez; yalnızca fişin
    genel yolunu kullanır. Burada telefon olmadan sınanamaz; en iyi çaba olarak yazılmıştır.

    Kanallar:
        "sinirli" — ``settings list`` çıktısındaki sayısal, yazılabilir ayarlar (geri alınabilir).
        "orta"    — ek olarak ``dumpsys`` dökümlerinden ayrıştırılan sayısal, okunur değerler (sensör gibi).
        "tam"     — ek olarak ``input``/kabuk olay kanalları (yaz-only; geri alınamaz olabilir).
    Kanallar elle yazılmaz; hepsi cihazın kendi döküm ve ayar listesinden gelir. Elle bilinen yalnızca iki
    kısa liste var: can damarı (dokunulmaz) ve hafif ayarlar (seçim önerisi).
    """

    #: Bu fişe takılan her cihazda aynı anlama gelen görünüm/titreşim/tuş sesi ayarları. Ses düzeyi, ekran
    #: kapanma süresi, bağlantı ve güvenlik ayarları bilerek yok.
    HAFIF: ClassVar[dict[str, tuple[str, str]]] = {
        "screen_brightness": ("Ekran parlaklığı", "Screen brightness"),
        "screen_brightness_mode": ("Otomatik parlaklık", "Automatic brightness"),
        "accelerometer_rotation": ("Ekranı otomatik döndürme", "Auto-rotate screen"),
        "haptic_feedback_enabled": ("Dokunma titreşimi", "Touch vibration"),
        "sound_effects_enabled": ("Dokunma sesi", "Touch sounds"),
        "dtmf_tone": ("Tuş takımı sesi", "Dial pad tones"),
        "lockscreen_sounds_enabled": ("Kilit sesi", "Lock sound"),
        "vibrate_when_ringing": ("Çalarken titreşim", "Vibrate when ringing"),
    }

    adb: str = ""  # boşsa _adb_bul() arar
    zaman_asimi: float = 20.0  # ilk çağrıda adb kendi arka plan sürecini başlatır; birkaç saniye sürebilir
    _seri: str = ""
    kalici_kimlik: str = ""  # bağlı cihazın kablodan da Wi-Fi'dan da aynı kalan kimliği
    # son "adb devices" taramasında görülen her şey: (seri, durum, model);
    # durum: device / unauthorized / offline …
    son_tarama: list[tuple[str, str, str]] = field(default_factory=list)
    _bilgi: dict[str, KanalBilgi] = field(default_factory=dict)
    # ayar adı -> settings tablosu (system/secure/global)
    _tablolar: dict[str, str] = field(default_factory=dict)
    # Anlık görüntü: bütün kanalların değeri tek seferde (settings list + dumpsys; 3-4 adb çağrısı).
    # Her kanalı ayrı ayrı sormak yüzlerce alt süreç demektir (Windows'ta her biri ~0,2 sn): bağlanmak
    # ve keşif dakikalar sürer. Görüntü bir yazmadan sonra ya da aynı kanal ikinci kez sorulunca (yeni
    # bir okuma turu, ör. gürültü ölçümü) yenilenir; hiçbir okuma cihazın değişmiş hâlini kaçırmaz.
    _anlik: dict[str, int] | None = None
    _verilen: set[str] = field(default_factory=set)
    cagri_sayisi: int = 0  # kaç adb alt süreci çalıştı (ölçüm ve testler için)

    def _yol(self) -> str:
        if not self.adb:
            bulunan = adb_bul()
            if bulunan is None:
                raise TasiyiciHatasi("adb bulunamadı: Android platform araçları kurulu değil")
            self.adb = bulunan
        return self.adb

    def _calistir(self, *args: str) -> str:
        adb = self._yol()
        self.cagri_sayisi += 1
        try:
            cp = subprocess.run([adb, *args], capture_output=True, text=True,
                                timeout=self.zaman_asimi, encoding="utf-8", errors="replace")
        except (subprocess.TimeoutExpired, OSError) as e:
            raise TasiyiciHatasi(f"adb çalışmadı: {e}") from e
        if cp.returncode != 0:
            raise TasiyiciHatasi(f"adb hata: {cp.stderr.strip() or cp.stdout.strip()}")
        return cp.stdout

    def cihazlar(self) -> list[CihazKimlik]:
        """Kullanılabilir ("device" durumundaki) cihazlar. Görülen her şey (yetkisiz, çevrimdışı dahil)
        ``son_tarama``ya yazılır; böylece "neden bulamadım" sorusu cevapsız kalmaz."""
        self.son_tarama = adb_devices_coz(self._calistir("devices", "-l"))
        return [CihazKimlik(seri, model) for seri, durum, model in self.son_tarama if durum == "device"]

    def _ab(self, *args: str) -> str:
        return self._calistir("-s", self._seri, *args) if self._seri else self._calistir(*args)

    def baglan(self, kimlik: str) -> None:
        self._seri = kimlik
        self._anlik = None
        self._ab("shell", "echo", "1")  # erişilebilir mi?
        self.kalici_kimlik = kimlik
        if agdan_mi(kimlik):
            # ağ adresi yarın başka cihazın olabilir: yedek ve dallar cihazın değişmeyen numarasına bağlanır
            no = self._ab("shell", "getprop", "ro.serialno").strip()
            if no and no != "unknown":
                self.kalici_kimlik = no

    def kanal_bilgileri(self, seviye: str) -> list[KanalBilgi]:
        self._bilgi.clear()
        self._tablolar.clear()
        self._anlik = None
        for tablo, cikti in self._listeler(list(TABLOLAR)).items():
            for satir in cikti.splitlines():
                if "=" not in satir:
                    continue
                ad, _, ham = satir.partition("=")
                ad, ham = ad.strip(), ham.strip()
                if not ad or not _tamsayi_mi(ham):
                    continue  # yalnızca sayısal ayarlar; metin ayarlarına dokunulmaz
                deger = int(ham)
                ust = 1 if deger in (0, 1) else max(255, deger)
                self._bilgi[ad] = KanalBilgi(ad, okunur=True, yazilir=True, alt=0, ust=ust)
                self._tablolar[ad] = tablo
        if _SEVIYE_SIRA.get(seviye, 0) >= _SEVIYE_SIRA["orta"]:
            self._dumpsys_kanallari()
        return list(self._bilgi.values())

    def _dumpsys_kanallari(self) -> None:
        """dumpsys battery gibi dökümlerden sayısal, okunur kanallar (yazılmaz: sensör gibi)."""
        for konu in ("battery",):
            try:
                out = self._ab("shell", "dumpsys", konu)
            except TasiyiciHatasi:
                continue
            for satir in out.splitlines():
                if ":" not in satir:
                    continue
                ad, _, ham = satir.partition(":")
                ad, ham = ad.strip(), ham.strip()
                if ad and _tamsayi_mi(ham):
                    anahtar = f"{konu}.{ad}"
                    self._bilgi[anahtar] = KanalBilgi(anahtar, okunur=True, yazilir=False,
                                                      alt=0, ust=max(255, int(ham)))

    def yasam_hatti(self) -> list[str]:
        # ADB'yi kapatan ayarlar: yazılırsa bağlantı gider. Fişin bilgisi; keşif bunlara dokunmaz.
        # Wi-Fi'dan bağlıyken ağı etkileyebilecek her ayar da can damarıdır.
        sabit = {"adb_enabled", "adb_wifi_enabled", "development_settings_enabled"}
        agda = agdan_mi(self._seri)
        return [a for a in self._bilgi
                if a in sabit or (agda and a in self._tablolar and _AG_AYARI.search(a))]

    def _listeler(self, tablolar: list[str]) -> dict[str, str]:
        """Ayar tabloları, hepsi **aynı anda** istenerek. Cihazda her liste yeni bir süreç açar (yaklaşık bir
        saniye); sırayla istemek süreyi tablo sayısı kadar katlıyordu."""
        if not tablolar:
            return {}
        with ThreadPoolExecutor(len(tablolar)) as ex:
            return dict(zip(tablolar, ex.map(lambda t: self._ab("shell", "settings", "list", t), tablolar),
                            strict=True))

    def hafif_kanallar(self) -> list[str]:
        return [a for a in self.HAFIF if self._tablolar.get(a) == "system"]

    def etiketler(self) -> dict[str, tuple[str, str]]:
        return {a: self.HAFIF[a] for a in self.hafif_kanallar()}

    def _anlik_al(self) -> dict[str, int]:
        """Bütün bilinen kanalların şu anki değeri, tablo ve döküm başına tek çağrıyla."""
        d: dict[str, int] = {}
        listeler = self._listeler([t for t in TABLOLAR if t in set(self._tablolar.values())])
        for tablo, cikti in listeler.items():
            for satir in cikti.splitlines():
                ad, _, ham = satir.partition("=")
                ad, ham = ad.strip(), ham.strip()
                if ad and self._tablolar.get(ad) == tablo and _tamsayi_mi(ham):
                    d[ad] = int(ham)
        for konu in sorted({a.partition(".")[0] for a in self._bilgi if "." in a}):
            try:
                out = self._ab("shell", "dumpsys", konu)
            except TasiyiciHatasi:
                continue
            for satir in out.splitlines():
                a, _, ham = satir.partition(":")
                anahtar = f"{konu}.{a.strip()}"
                if anahtar in self._bilgi and _tamsayi_mi(ham.strip()):
                    d.setdefault(anahtar, int(ham.strip()))  # tek tek okumadaki gibi: ilk eşleşen
        return d

    def oku(self, ad: str) -> int:
        b = self._bilgi.get(ad)
        if b is None:
            raise TasiyiciHatasi(f"bilinmeyen kanal: {ad}")
        if self._anlik is None or ad in self._verilen:  # ilk okuma ya da yeni bir okuma turu
            self._anlik, self._verilen = self._anlik_al(), set()
        if ad in self._anlik:
            self._verilen.add(ad)
            return self._anlik[ad]
        if "." in ad:  # dumpsys kanalı
            konu, _, alan = ad.partition(".")
            for satir in self._ab("shell", "dumpsys", konu).splitlines():
                a, _, ham = satir.partition(":")
                if a.strip() == alan and _tamsayi_mi(ham.strip()):
                    return int(ham.strip())
            raise TasiyiciHatasi(f"okunamadı: {ad}")
        tablo = self._tablolar.get(ad, "system")
        return int(self._ab("shell", "settings", "get", tablo, ad).strip())

    def son_okunan(self, ad: str) -> int | None:
        return None if self._anlik is None else self._anlik.get(ad)

    def oku_az(self, adlar: Sequence[str]) -> dict[str, int | None] | None:
        """Birkaç ayarın taze değeri tek çağrıyla, bütün cihazı okumadan. Uygun değilse None (tam okuma
        daha hızlıdır ya da istenen bir ayar değildir)."""
        if not 0 < len(adlar) <= 3 or any(a not in self._tablolar or not _DUZ_AD.fullmatch(a) for a in adlar):
            return None
        komut = "; ".join(f"settings get {self._tablolar[a]} {a}" for a in adlar)
        satirlar = [s.strip() for s in self._ab("shell", komut).splitlines() if s.strip()]
        if len(satirlar) != len(adlar):
            return None
        return {a: int(s) if _tamsayi_mi(s) else None for a, s in zip(adlar, satirlar, strict=True)}

    def yaz(self, ad: str, deger: int) -> None:
        b = self._bilgi.get(ad)
        if b is None or not b.yazilir:
            raise TasiyiciHatasi(f"yazılamaz kanal: {ad}")
        tablo = self._tablolar.get(ad, "system")
        self._anlik = None  # cihaz değişti: sonraki okuma taze görüntü alır
        self._ab("shell", "settings", "put", tablo, ad, str(int(deger)))

    def canli(self) -> bool:
        try:
            return "1" in self._ab("shell", "echo", "1")
        except TasiyiciHatasi:
            return False

    def kapat(self) -> None:
        self._seri = ""


def agdan_mi(seri: str) -> bool:
    """Bu kimlik kabloyla değil ağdan bağlı bir cihazın mı ("ip:kapı" ya da adb'nin ağda bulduğu ad)?"""
    return re.fullmatch(r"[\d.]+:\d+|.+\._adb(-tls-connect)?\._tcp\.?", seri) is not None


def adb_devices_coz(cikti: str) -> list[tuple[str, str, str]]:
    """``adb devices -l`` çıktısını (seri, durum, model) listesine çevirir. Başlık satırını ve adb'nin kendi
    arka plan süreci iletilerini ("* daemon …") yok sayar; Windows satır sonlarına dayanıklıdır."""
    out = []
    for satir in cikti.splitlines():
        satir = satir.strip()
        if not satir or satir.startswith("*") or satir.lower().startswith("list of devices"):
            continue
        parca = satir.split()
        if len(parca) < 2:
            continue
        seri, durum = parca[0], parca[1]
        model = next((p.split(":", 1)[1] for p in parca[2:] if p.startswith("model:")), "")
        out.append((seri, durum, (model or seri).replace("_", " ")))
    return out


def adb_adaylari() -> list[Path]:
    """adb'nin aranacağı yerler, sırayla. DAL_ADB ortam değişkeni her şeyden önce gelir."""
    aday: list[Path] = []
    if os.environ.get("DAL_ADB"):
        aday.append(Path(os.environ["DAL_ADB"]))
    ad = "adb.exe" if os.name == "nt" else "adb"
    ev = Path.home()
    kokler = [Path("C:/platform-tools"), Path("D:/platform-tools"), Path("D:/dal/platform-tools"),
              ev / "platform-tools", ev / "Downloads" / "platform-tools",
              ev / "İndirilenler" / "platform-tools",
              ev / "Desktop" / "platform-tools", ev / "Masaüstü" / "platform-tools"]
    if os.environ.get("LOCALAPPDATA"):
        kokler.append(Path(os.environ["LOCALAPPDATA"]) / "Android" / "Sdk" / "platform-tools")
    if os.environ.get("ANDROID_HOME"):
        kokler.append(Path(os.environ["ANDROID_HOME"]) / "platform-tools")
    kokler += [ev / "Android" / "Sdk" / "platform-tools",
               ev / "Library" / "Android" / "sdk" / "platform-tools"]
    # platform-tools zip'i bazen iç içe açılır: …\platform-tools\platform-tools\adb.exe
    for k in kokler:
        aday += [k / ad, k / "platform-tools" / ad]
    return aday


def adb_bul() -> str | None:
    """adb'yi önce PATH'te, sonra bilinen klasörlerde arar. Bulamazsa None."""
    for a in adb_adaylari()[:1]:  # DAL_ADB verilmişse önce o
        if a.is_file():
            return str(a)
    yol = shutil.which("adb")
    if yol:
        return yol
    for a in adb_adaylari():
        if a.is_file():
            return str(a)
    return None


def adb_teshis(tasiyici: AdbTasiyici | None = None) -> dict[str, object]:
    """"Telefonu neden göremiyorum?" sorusunun cevabı. ``kod``:
        adb_yok    — adb bulunamadı (aranan yerler ``aranan``da)
        hata       — adb çalıştı ama hata verdi (``ayrinti``)
        cihaz_yok  — adb çalışıyor, hiçbir cihaz görünmüyor (sürücü / kablo / USB hata ayıklama)
        izin_yok   — cihaz var ama bu bilgisayara izin verilmemiş (telefondaki pencere)
        cevrimdisi — cihaz var ama çevrimdışı
        tamam      — en az bir cihaz kullanılabilir
    """
    t = tasiyici or AdbTasiyici()
    yol = t.adb or adb_bul()
    if yol is None:
        return {"kod": "adb_yok", "aranan": [str(a) for a in adb_adaylari()]}
    t.adb = yol
    try:
        t.cihazlar()
    except TasiyiciHatasi as e:
        return {"kod": "hata", "adb": yol, "ayrinti": str(e)}
    goruler = [{"seri": s, "durum": d, "model": m} for s, d, m in t.son_tarama]
    durumlar = {d for _, d, _ in t.son_tarama}
    if "device" in durumlar:
        kod = "tamam"
    elif "unauthorized" in durumlar:
        kod = "izin_yok"
    elif durumlar & {"offline", "connecting", "authorizing"}:
        kod = "cevrimdisi"
    elif durumlar:
        kod = "hata"
    else:
        kod = "cihaz_yok"
    return {"kod": kod, "adb": yol, "gorulen": goruler}


#: ağ bağlantısını kesebilecek ayar adları (her Android'de aynı kökler)
_AG_AYARI = re.compile(r"wifi|wlan|airplane|network|low_power|power_sav|battery_sav|vpn|proxy|tether|hotspot|"
                       r"ethernet|captive|_dns|dhcp", re.I)

#: kabuk komutuna olduğu gibi yazılabilecek ayar adı
_DUZ_AD = re.compile(r"[A-Za-z0-9_.]+")


def _tamsayi_mi(s: str) -> bool:
    try:
        int(s)
    except (TypeError, ValueError):
        return False
    return True
