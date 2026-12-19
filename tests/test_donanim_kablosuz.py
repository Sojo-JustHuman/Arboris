"""Android'e Wi-Fi'dan bağlanma: ağ kapısı açık unutulmaz, yalnız yerel ağ kabul edilir, kimlik karışmaz."""

from __future__ import annotations

from argparse import Namespace
from pathlib import Path

import pytest

from dal.arayuz.sunucu import _Dal
from dal.donanim import kablosuz as kz
from dal.donanim.tasiyici import AdbTasiyici, TasiyiciHatasi, agdan_mi

ROTA = ("10.44.0.0/16 dev rmnet_data0 proto kernel scope link src 10.44.3.2\n"
        "10.8.0.0/24 dev tun0 proto kernel scope link src 10.8.0.2\n"
        "192.168.1.0/24 dev wlan0  proto kernel  scope link  src 192.168.1.20 \n")


class Telefon(AdbTasiyici):
    """adb sunucusu ile cihazın birlikte taklidi: kapı, izin ve ağ ayrı ayrı bozulabilir."""

    def __init__(self, *, rota: str = ROTA, ulasilir: bool = True, izinli: bool = True, usb: bool = True,
                 mdns: bool = True, gecikme: int = 2, usb_geri: bool = True) -> None:
        super().__init__(adb="yok")
        self.rota, self.ulasilir, self.izinli, self.usb, self.mdns = rota, ulasilir, izinli, usb, mdns
        self.gecikme, self.usb_geri = gecikme, usb_geri  # kapı açılınca bağlanmaya kadar geçen deneme
        self.kapi = 0
        self.tls = False
        self.bagli: list[str] = []
        self.ayar = {"screen_brightness": 100, "wifi_sleep_policy": 2, "airplane_mode_on": 0,
                     "adb_enabled": 1}
        self.komutlar: list[tuple[str, ...]] = []

    def _calistir(self, *a: str) -> str:
        self.komutlar.append(a)
        if a[0] == "devices":
            d = "device" if self.izinli else "unauthorized"
            return ("List of devices attached\n" + ("R1 device model:Alet\n" if self.usb else "")
                    + "".join(f"{s} {d} model:Alet\n" for s in self.bagli))
        if a[0] == "connect":
            self.gecikme -= 1
            acik = (a[1] == "192.168.1.20:37999" and self.tls) or (a[1].endswith(":5555") and self.kapi)
            if not (acik and self.ulasilir and self.gecikme < 0):
                return f"failed to connect to {a[1]}"  # gerçek adb gibi: hata kodu 0
            self.bagli = [a[1]]
            return f"connected to {a[1]}"
        if a[0] == "disconnect":
            self.bagli = [s for s in self.bagli if s != a[1]]
            return ""
        if a[0] == "pair":
            self.tls = a[2] == "123456"
            return f"Successfully paired to {a[1]}" if self.tls else "Failed: Wrong password"
        if a[0] == "mdns":
            if not self.mdns:
                raise TasiyiciHatasi("unknown command mdns")
            return ("List of discovered mdns services\nadb-R9-x\t_adb-tls-connect._tcp\t192.168.1.77:40000\n"
                    "adb-R1-y\t_adb-tls-connect._tcp\t192.168.1.20:37999\n")
        assert a[0] == "-s" and (a[1] in self.bagli or (a[1] == "R1" and self.usb))
        if a[2:] == ("shell", "ip", "route"):
            return self.rota
        if a[2] == "tcpip":
            self.kapi = int(a[3])
            return "restarting in TCP mode"
        if a[2] == "usb":
            if not self.usb_geri:
                raise TasiyiciHatasi("device not found")
            self.kapi = 0
            return "restarting in USB mode"
        if a[2:4] == ("shell", "getprop"):
            return f"{self.kapi or ''}\n" if a[4].endswith("port") else "R1\n"
        if a[2:] == ("shell", "echo", "1"):
            return "1"
        if a[2:5] == ("shell", "settings", "list"):
            return "".join(f"{k}={v}\n" for k, v in self.ayar.items()) if a[5] == "global" else ""
        return ""


def _uyuma(_s: float) -> None: ...


def test_adres_yalniz_yerel_ag() -> None:
    assert kz.adres_coz(" 192.168.1.20 ") == "192.168.1.20:5555"
    assert kz.adres_coz("10.0.0.5:37011") == "10.0.0.5:37011"
    for kotu in ("8.8.8.8", "8.8.8.8:5555", "127.0.0.1:5555", "0.0.0.0", "ornek.com:5555", "192.168.1.20:0",
                 "192.168.1.20:99999", "192.168.1.20:abc", "-s:5", "", "192.168.1.20; rm"):
        with pytest.raises(kz.AgHatasi):
            kz.adres_coz(kotu)


def test_mobil_veri_ve_vpn_adresi_secilmez() -> None:
    assert kz.yerel_ip(ROTA) == "192.168.1.20"
    assert kz.yerel_ip("\n".join(ROTA.splitlines()[:2])) is None
    assert kz.yerel_ip("10.0.0.0/8 dev eth0 src 10.0.0.9") == "10.0.0.9" and kz.yerel_ip("") is None


def test_agdan_mi() -> None:
    assert agdan_mi("192.168.1.20:5555") and agdan_mi("adb-R1-y._adb-tls-connect._tcp")
    assert not any(agdan_mi(s) for s in ("R58M1", "ce0217123", "emulator-5554"))


def test_gec_ve_kapat_kapiyi_acik_birakmaz() -> None:
    t = Telefon()
    yeni = kz.gec(t, "R1", _uyuma)
    assert yeni == "192.168.1.20:5555" and t.kapi == 5555
    assert kz.kapat(t, yeni) and t.kapi == 0 and t.bagli == []


def test_ulasilamazsa_kapi_geri_kapanir() -> None:
    t = Telefon(ulasilir=False)
    with pytest.raises(kz.AgHatasi) as e:
        kz.gec(t, "R1", _uyuma)
    assert e.value.kod == "ag_ulasilamadi" and t.kapi == 0
    t = Telefon(ulasilir=False, usb_geri=False)  # kapatılamadıysa gizlenmez
    with pytest.raises(kz.AgHatasi) as e:
        kz.gec(t, "R1", _uyuma)
    assert e.value.kod == "ag_acik_kaldi"


def test_ag_yoksa_kapi_hic_acilmaz_izin_bekleniyorsa_soylenir() -> None:
    t = Telefon(rota="")
    with pytest.raises(kz.AgHatasi) as e:
        kz.gec(t, "R1", _uyuma)
    assert e.value.kod == "ag_ip_yok" and not any("tcpip" in k for k in t.komutlar)
    with pytest.raises(kz.AgHatasi) as e:
        kz.gec(Telefon(izinli=False), "R1", _uyuma)
    assert e.value.kod == "ag_izin"


def test_eslestirme_kodu() -> None:
    t = Telefon(usb=False)
    assert kz.esle(t, "192.168.1.20:41234", "123 456", _uyuma) == "192.168.1.20:37999"
    assert not kz.kapat(t, "192.168.1.20:37999")  # kablosuz hata ayıklamayı yalnız kullanıcı kapatır
    assert kz.esle(Telefon(usb=False, mdns=False), "192.168.1.20:41234", "123456", _uyuma) is None
    for adres, kod, beklenen in (("192.168.1.20:41234", "999999", "ag_eslesmedi"),
                                 ("192.168.1.20:41234", "12", "ag_kod"),
                                 ("192.168.1.20", "123456", "ag_adres")):
        with pytest.raises(kz.AgHatasi) as e:
            kz.esle(Telefon(usb=False), adres, kod, _uyuma)
        assert e.value.kod == beklenen


def test_wifi_dayken_ag_ayarlari_can_damaridir_ve_kimlik_kalicidir(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(kz.time, "sleep", _uyuma)
    dal = _Dal(Namespace(anlama_modeli="yok", soz_modeli="yok", soz_cihaz=None, bilgi="yok", gecici=True,
                         hafiza=""))
    dal.donanim_yedek = tmp_path
    tel = Telefon()
    monkeypatch.setattr(dal, "_tasiyici_yap", lambda kaynak="adb": tel)
    b = dal.donanim_bagla("adb", "R1", "orta")
    assert b["yasam_hatti"] == ["adb_enabled"] and dal._gercek.ad == "R1"
    r = dal.donanim_ag("gec", "R1")
    assert r["tamam"] and r["kimlik"] == "192.168.1.20:5555"
    c = {x["kimlik"]: x["ag"] for x in dal.donanim_cihazlar("adb")["cihazlar"]}
    assert c == {"R1": False, "192.168.1.20:5555": True}
    b = dal.donanim_bagla("adb", r["kimlik"], "orta")
    assert set(b["yasam_hatti"]) == {"adb_enabled", "wifi_sleep_policy", "airplane_mode_on"}
    assert dal._gercek.ad == "R1"  # kablodaki yedek, dal ve düğmeler Wi-Fi'da da aynı cihazın
    assert dal.donanim_ag("baglan", "8.8.8.8") == {"tamam": False, "kod": "ag_adres", "hata": "ag_adres"}
    assert dal.donanim_ag("kapat", r["kimlik"]) == {"tamam": True, "kapandi": True} and tel.kapi == 0
    with dal.donanim_kilit:
        assert not dal.donanim_ag("gec", "R1")["tamam"]
