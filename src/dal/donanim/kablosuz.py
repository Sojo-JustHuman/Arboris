"""Android cihaza Wi-Fi'dan bağlanma: ADB fişinin kablosuz hâli. Marka ve model bilmez.

İki yol vardır, ikisi de Android'in kendi yoludur:
    kabloyla (her sürüm)   — cihaz takılıyken ağ kapısı açılır (``gec``), sonra kablo çıkarılabilir. Cihaz
                             yeniden başlayınca kapı kapanır. İşi bitince ``kapat`` kapıyı da kapatır.
    kodla (Android 11+)    — cihazın ayarlarındaki "Kablosuz hata ayıklama" eşleştirme kodu verir (``esle``).

Güvenlik: yalnızca yerel ağdaki adreslere bağlanılır; internetteki bir adres kabul edilmez. Kapı açılıp
cihaza ulaşılamazsa açık bırakılmaz. Hiçbiri kendiliğinden yapılmaz; hepsi kullanıcının düğmesidir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: donanim.tasiyici
    Kullananlar: arayuz.sunucu
"""

from __future__ import annotations

import ipaddress
import re
import time
from collections.abc import Callable

from dal.donanim.tasiyici import AdbTasiyici, TasiyiciHatasi, agdan_mi

KAPI = 5555  # adb'nin alışılmış ağ kapısı
DENEME = 8  # kapı açılınca cihazdaki adb yeniden başlar: bağlanmak birkaç saniye sürebilir

#: yerel ağ olmayan arayüzler (mobil veri, VPN, sanal); mobil veri de 10.x gibi "özel" adres alabilir
_YEREL_DEGIL = re.compile(r"^(rmnet|ccmni|pdp|wwan|tun|tap|ppp|dummy|lo|p2p|v4-|clat)")


class AgHatasi(TasiyiciHatasi):
    """``kod``: panelin kullanıcıya ne yapacağını söylemesi için."""

    def __init__(self, kod: str, ayrinti: str = "") -> None:
        super().__init__(ayrinti or kod)
        self.kod = kod


def adres_coz(metin: str, kapi: int | None = KAPI) -> str:
    """"192.168.1.20" ya da "192.168.1.20:37011" → "ip:kapı". Yerel ağda değilse ``AgHatasi``."""
    ip, ayrac, k = metin.strip().partition(":")
    try:
        a = ipaddress.IPv4Address(ip)
        no = int(k) if ayrac else kapi
    except ValueError as e:
        raise AgHatasi("ag_adres") from e
    if no is None or not 0 < no < 65536 or not a.is_private or a.is_loopback or a.is_unspecified:
        raise AgHatasi("ag_adres")
    return f"{a}:{no}"


def yerel_ip(rota: str) -> str | None:
    """``ip route`` çıktısından cihazın yerel ağdaki adresi; Wi-Fi önce, yoksa kablolu ağ."""
    aday = []
    for satir in rota.splitlines():
        m = re.search(r"\bdev (\S+).*\bsrc (\d+\.\d+\.\d+\.\d+)", satir)
        if m is None or _YEREL_DEGIL.match(m[1]):
            continue
        try:
            adres_coz(m[2])
        except AgHatasi:
            continue
        aday.append((not m[1].startswith("wl"), m[2]))
    return min(aday)[1] if aday else None


def _bekle_baglan(t: AdbTasiyici, adres: str, uyu: Callable[[float], None]) -> str:
    """Bağlanır; cihaz "izin ver" penceresini gösteriyorsa kodu ``ag_izin`` olur."""
    durum = ""
    for i in range(DENEME):
        if i:
            uyu(1.0)
        _sessiz(t, "connect", adres)  # başarısızken de 0 ile çıkabilir: sonuç cihaz listesinden anlaşılır
        t.cihazlar()
        durum = next((d for s, d, _ in t.son_tarama if s == adres), "")
        if durum == "device":
            return adres
    if durum == "unauthorized":
        raise AgHatasi("ag_izin")
    _sessiz(t, "disconnect", adres)
    raise AgHatasi("ag_ulasilamadi")


def gec(t: AdbTasiyici, seri: str, uyu: Callable[[float], None] = time.sleep) -> str:
    """Kabloyla takılı cihazı Wi-Fi'a geçirir; yeni kimliğini ("ip:kapı") verir."""
    if agdan_mi(seri):
        return seri
    ip = yerel_ip(t._calistir("-s", seri, "shell", "ip", "route"))
    if ip is None:
        raise AgHatasi("ag_ip_yok")
    adres = f"{ip}:{KAPI}"
    t._calistir("-s", seri, "tcpip", str(KAPI))
    try:
        return _bekle_baglan(t, adres, uyu)
    except AgHatasi as e:
        if e.kod != "ag_izin":  # izin bekliyorsa kullanıcı onaylayıp yeniden tarar; yoksa kapı açık kalmaz
            for i in range(DENEME):  # cihazdaki adb yeniden başlarken kablo birkaç saniye görünmeyebilir
                if i:
                    uyu(1.0)
                if _sessiz(t, "-s", seri, "usb"):
                    break
            else:
                raise AgHatasi("ag_acik_kaldi") from e
        raise


def esle(t: AdbTasiyici, adres: str, kod: str, uyu: Callable[[float], None] = time.sleep) -> str | None:
    """Android 11+: eşleştirme adresi ve 6 haneli kodla eşleşir, sonra bağlanır. Bağlantı kapısı başka bir
    sayıdır; adb onu ağda bulamazsa None döner ve kullanıcıdan istenir."""
    tam, kod = adres_coz(adres, None), re.sub(r"\s", "", kod)
    if not re.fullmatch(r"[0-9]{6}", kod):
        raise AgHatasi("ag_kod")
    try:
        cikti = t._calistir("pair", tam, kod)
    except TasiyiciHatasi as e:
        raise AgHatasi("ag_eslesmedi") from e
    if "successfully paired" not in cikti.lower():
        raise AgHatasi("ag_eslesmedi")
    ip = tam.partition(":")[0]
    for i in range(4):
        if i:
            uyu(1.0)
        try:
            duyurular = t._calistir("mdns", "services")
        except TasiyiciHatasi:
            break  # bu adb ağda arama yapamıyor
        for satir in duyurular.splitlines():
            m = re.search(r"_adb-tls-connect\S*\s+(\d+\.\d+\.\d+\.\d+:\d+)", satir)
            if m and m[1].partition(":")[0] == ip:
                return _bekle_baglan(t, adres_coz(m[1]), uyu)
    return None


def baglan(t: AdbTasiyici, adres: str, uyu: Callable[[float], None] = time.sleep) -> str:
    """Daha önce izin verilmiş ya da eşleşmiş cihaza adresiyle bağlanır."""
    return _bekle_baglan(t, adres_coz(adres), uyu)


def kapat(t: AdbTasiyici, seri: str) -> bool:
    """Wi-Fi bağlantısını bırakır. Kapı kabloyla açıldıysa (``tcpip``) cihazda da kapatır ve True döner;
    "Kablosuz hata ayıklama" ayarını ise yalnızca kullanıcı cihazdan kapatabilir (False)."""
    if not agdan_mi(seri):
        raise AgHatasi("ag_adres")
    try:
        acik = t._calistir("-s", seri, "shell", "getprop", "service.adb.tcp.port").strip()
        if acik.isdigit() and int(acik) > 0:
            t._calistir("-s", seri, "usb")
            return True
        return False
    except TasiyiciHatasi as e:
        raise AgHatasi("ag_acik_kaldi") from e
    finally:
        _sessiz(t, "disconnect", seri)


def _sessiz(t: AdbTasiyici, *komut: str) -> bool:
    try:
        t._calistir(*komut)
    except TasiyiciHatasi:
        return False
    return True
