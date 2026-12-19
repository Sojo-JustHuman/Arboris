"""Bluetooth fişi: BLE cihazı kendi tanıttığı kadarıyla kanal olur; geri konamayana, tehlikeliye yazılmaz."""

from __future__ import annotations

import asyncio
import random
import types
from argparse import Namespace
from functools import partial
from pathlib import Path

import pytest
from test_donanim_kart import BEKLEYEN, SAAT

from dal.arayuz.sunucu import _Dal
from dal.donanim import ble
from dal.donanim.ble import (
    BleakYolu,
    BleTasiyici,
    Ozellik,
    SahteBleCihaz,
    SahteBleYolu,
    SahteOzellik,
    kisa,
    sahte_ble_kart,
    sahte_lamba,
    std,
)
from dal.donanim.gercek import GercekCihaz
from dal.donanim.kart import SahteKart
from dal.donanim.sema import semayla_kesfet
from dal.donanim.tasiyici import Tasiyici, TasiyiciHatasi


def _bagla(c: SahteBleCihaz, parca: int = 20) -> tuple[BleTasiyici, SahteBleYolu]:
    yol = SahteBleYolu([c], parca)
    t = BleTasiyici(yol, bildirim_bekle=0.05, kart_bekle=0.05)
    t.baglan(c.kimlik)
    return t, yol


def _kesfet(t: BleTasiyici) -> tuple[set[tuple[str, str]], GercekCihaz]:
    g = GercekCihaz(t, ad="ble", seviye="orta", mod="serbest")
    r = semayla_kesfet(g, guven="serbest", izin=g.izin_ver, ayarlar_arasi=True, tolerans_butce=160,
                       bekleyen=BEKLEYEN)
    ad = {k: v[0] for k, v in t.etiketler().items()}
    return {(ad.get(k, k), ad.get(s, s)) for k, s, _ in r.etkiler()}, g


def test_kendini_tarif_eden_cihaz() -> None:
    c = sahte_lamba()
    t, _ = _bagla(c)
    assert isinstance(t, Tasiyici)
    k = {t.etiketler().get(b.ad, (b.ad,))[0]: b for b in t.kanal_bilgileri("orta")}
    assert (k["Lamba"].alt, k["Lamba"].ust, k["Lamba"].yazilir) == (0, 100, True)  # aralığı cihaz söyledi
    assert (k["Fan"].ust, k["Işık sensörü"].yazilir, k["Pil düzeyi"].yazilir) == (1, False, False)
    assert "Akım ölçer" in k and ("Komut", "yazılıyor ama okunamıyor: eski hâline konamaz") in t.atlanan
    once = dict(c.durum)
    etki, _ = _kesfet(t)
    assert etki == {("Lamba", "Işık sensörü"), ("Fan", "Akım ölçer")} and c.durum == once
    assert {t_ for t_, _ in c.yazilan} == {11, 14}  # ad, yazılım güncelleme ve "Komut"a hiç yazılmadı


def _olc(d: dict[str, int], ad: str, ust: int, r: random.Random) -> bytes:
    return (500 + 900 * d[ad] // ust + r.randint(-3, 3)).to_bytes(2, "little")


def test_tanimadigi_cihazda_dar_ve_geri_alinir() -> None:
    """Adı, biçimi, aralığı söylenmeyen rastgele cihazlar; aralarında şifre isteyen ve metin tutanlar."""
    for tohum in range(8500000, 8500030):
        r = random.Random(tohum)
        d: dict[str, int] = {}
        oz, gercek, sinir, t_no = [], set(), {}, 10
        for i in range(r.randint(1, 3)):
            boy, ilk = r.choice([(1, 0), (1, 1), (1, 40), (2, 120), (2, 900)])
            d[f"p{i}"], u = ilk, f"{r.getrandbits(32):08x}-aaaa-bbbb-cccc-0123456789ab"
            h = f"{r.getrandbits(32):08x}-aaaa-bbbb-cccc-0123456789ab"
            ust = 1 if boy == 1 and ilk < 2 else max(255, ilk)
            sinir[t_no] = (boy, ust)
            oku, al = ble._sayi(d, f"p{i}", boy)
            yaz = r.choice(["write", "write-without-response"])
            oz.append(SahteOzellik(Ozellik(t_no, u, h, frozenset({"read", yaz})), oku, al))
            su = f"{r.getrandbits(32):08x}-aaaa-bbbb-cccc-0123456789ab"
            oz.append(SahteOzellik(
                Ozellik(t_no + 1, su, h, frozenset({r.choice(["read", "notify"])})),
                partial(_olc, d, f"p{i}", ust, r)))
            gercek.add((f"{h[:8]}_{u[:8]}", f"{h[:8]}_{su[:8]}"))
            t_no += 2
        oy = frozenset({"read", "write"})
        oz += [SahteOzellik(Ozellik(90, std("2a00"), std("1800"), oy), lambda: b"\x01"),
               SahteOzellik(Ozellik(91, std("fff1"), std("fff0"), oy)),  # eşleşme ister
               SahteOzellik(Ozellik(92, std("fff2"), std("fff0"), oy), lambda: b"merhaba"),
               SahteOzellik(Ozellik(93, std("fff3"), std("fff0"), oy, "OTA update"), lambda: b"\x00")]
        c, once = SahteBleCihaz("x", "", oz, d), dict(d)
        t, _ = _bagla(c)
        etki, _ = _kesfet(t)
        assert etki == gercek and d == once, tohum
        for no, veri in c.yazilan:
            boy, ust = sinir[no]  # tehlikeli ya da okunamayan özelliğe yazılmışsa KeyError
            assert len(veri) == boy and int.from_bytes(veri, "little") <= ust


def test_kart_dili_bluetooth_ustunden() -> None:
    kart = SahteKart(0, SAAT.simdi)
    for parca in (20, 180):
        c = sahte_ble_kart(kart)
        t, _ = _bagla(c, parca)
        assert "led" in [k.ad for k in t.kanal_bilgileri("orta")] and t.hafif_kanallar() == ["led"]
        etki, g = _kesfet(t)
        assert etki == {("Lamba", "Işık sensörü"), ("Motor", "Akım ölçer"), ("Servo açısı", "Açı ölçer"),
                        ("Isıtıcı", "Sıcaklık sensörü")}
        assert g.kumanda("led", 200)["tuttu"] and kart.durum["led"] == 200
        assert max(len(v) for _, v in c.yazilan) <= parca
        g.kumanda("led", 40)


def test_seri_hatti_olan_yabanci_cihaz_kart_sanilmaz() -> None:
    c = sahte_ble_kart(SahteKart(0, SAAT.simdi))
    c.ozellikler[0].al = None  # yazılanı yutan, kart dili bilmeyen cihaz
    c.ozellikler.append(SahteOzellik(Ozellik(30, std("2a19"), std("180f"), frozenset({"read"})),
                                     lambda: b"\x32"))
    t, _ = _bagla(c)
    assert [k.ad for k in t.kanal_bilgileri("orta")] == ["battery_level_180f"]
    assert t.oku("battery_level_180f") == 50


def test_kopunca_soylenir() -> None:
    for c in (sahte_lamba(), sahte_ble_kart(SahteKart(0, SAAT.simdi))):
        t, yol = _bagla(c)
        ad = next(k.ad for k in t.kanal_bilgileri("orta") if k.yazilir)
        yol.menzilde = False
        with pytest.raises(TasiyiciHatasi):
            t.oku(ad)
        with pytest.raises(TasiyiciHatasi):
            t.yaz(ad, 1)
        assert not t.canli()
        with pytest.raises(TasiyiciHatasi, match="bağlanamadım"):
            t.baglan(c.kimlik)


def test_panelden_ve_sohbetten(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dal = _Dal(Namespace(anlama_modeli="yok", soz_modeli="yok", soz_cihaz=None, bilgi="yok", gecici=True,
                         hafiza=""))
    monkeypatch.setattr(dal, "donanim_yedek", tmp_path, raising=False)
    monkeypatch.setattr(dal, "BEKLEYEN", BEKLEYEN, raising=False)
    monkeypatch.setattr("dal.donanim.gercek.time.sleep", SAAT.uyu)
    assert len(dal.donanim_cihazlar("sahte_ble")["cihazlar"]) == 2
    b = dal.donanim_bagla("sahte_ble", "SAHTE-LAMBA", "orta")
    ad = {k["etiket"][0]: k["ad"] for k in b["kanallar"] if k["etiket"]}
    assert b["tamam"] and b["atlanan"]
    assert dal.donanim_gercek_kesfet("dikkatli", [ad["Lamba"], ad["Fan"]])["tamam"]
    c = dal.soyle("lambayı 80 yap ve fanı çalıştır", mod="dikkatli")
    assert dal._sahte_ble[0].durum == {"isik": 80, "fan": 1} and "Işık sensörü" in c["metin"]

    def yok() -> object:
        raise TasiyiciHatasi("bleak kurulu değil")

    monkeypatch.setattr(ble, "_bleak", yok)
    monkeypatch.setattr(ble, "_YOL", None)
    assert dal.donanim_cihazlar("ble")["teshis"]["kod"] == "bleak_yok"


def test_bleak_yolu_sahte_kitaplikla(monkeypatch: pytest.MonkeyPatch) -> None:
    """``bleak``in kendisi kurulu değilken: kullanılan sözler onun belgelerindeki imzalarla taklit edilir."""
    yazilan = []

    class Istemci:
        mtu_size = 103

        def __init__(self, cihaz: object) -> None:
            self.is_connected = False
            c = Namespace(handle=7, uuid=std("2a56"), properties=["read", "write", "notify"],
                          descriptors=[Namespace(uuid=std("2901"), handle=9),
                                       Namespace(uuid=std("2902"), handle=10)])
            self.services = [Namespace(uuid=std("1815"), characteristics=[c])]

        async def connect(self) -> None:
            self.is_connected = True

        async def disconnect(self) -> None:
            self.is_connected = False

        async def read_gatt_descriptor(self, no: int) -> bytearray:
            return bytearray(b"Lamba\0")

        async def read_gatt_char(self, no: int) -> bytearray:
            await asyncio.sleep(0)
            return bytearray(b"\x01")

        async def write_gatt_char(self, no: int, veri: bytes, response: bool) -> None:
            if veri == b"\x00":
                raise RuntimeError("cihaz reddetti")
            yazilan.append((no, veri, response))

        async def start_notify(self, no: int, gelen: object) -> None: ...

    class Tarayici:
        @staticmethod
        async def discover(timeout: float, return_adv: bool) -> dict[str, object]:
            return {"AA": (Namespace(name=None), Namespace(local_name=None, rssi=-30)),
                    "BB": (Namespace(name="Lamba\x07"), Namespace(local_name=None, rssi=-80))}

    sahte = types.SimpleNamespace(BleakClient=Istemci, BleakScanner=Tarayici)
    monkeypatch.setattr(ble, "_bleak", lambda: sahte)
    yol = BleakYolu(tarama=0.01)
    t = BleTasiyici(yol, bildirim_bekle=0.01)
    assert [(c.kimlik, c.etiket) for c in t.cihazlar()] == [("BB", "Lamba"), ("AA", "")]
    t.baglan("BB")
    ad = t.kanal_bilgileri("orta")[0].ad
    assert yol.parca == 100 and t.etiketler()[ad] == ("Lamba", "Lamba") and t.oku(ad) == 1
    t.yaz(ad, 1)
    assert yazilan == [(7, b"\x01", True)]
    with pytest.raises(TasiyiciHatasi, match="reddetti"):
        t.yaz(ad, 0)
    t.kapat()
    assert not t.canli() and kisa(std("2a56")) == "2a56"


def test_yalniz_yazinca_bildiren_sensor_takilma_sayilmaz() -> None:
    """Gürültüsü ancak yazınca görünen sensör parçayı "geri alınamaz" yapmaz; takılan yine görülür."""
    from dal.donanim.tolerans import takildi

    class C:
        def __init__(self, kayma: int) -> None:
            self.r, self.v, self.kayma = random.Random(1), 503, kayma

        def kanallar(self) -> list[object]:
            return []

        def oku(self, ad: str) -> int:
            return 0 if ad == "k" else self.v

        def yaz(self, ad: str, deger: int) -> None:
            self.v = 500 + self.kayma + self.r.randint(-3, 3)

    for kayma, beklenen in ((0, False), (400, True)):
        c = C(kayma)
        c.yaz("k", 0)
        assert takildi(c, ["k"], {"k": 0}, {"s": 503 if c.v != 503 else 498}, {"k"}, set()) is beklenen


@pytest.mark.parametrize("neden, kod", [
    ("POWERED_OFF", "ble_acik_degil"), ("NO_BLUETOOTH", "ble_donanim_yok"),
    ("DENIED_BY_USER", "ble_izin_yok"),
    ("", "ble_kapali")])
def test_bluetooth_kullanilamiyorsa_nedeni_soylenir(
        neden: str, kod: str, monkeypatch: pytest.MonkeyPatch) -> None:
    class Yok(Exception):
        reason = Namespace(name=neden)

    class Tarayici:
        @staticmethod
        async def discover(timeout: float, return_adv: bool) -> dict[str, object]:
            raise Yok("radio", neden)

    monkeypatch.setattr(ble, "_bleak", lambda: types.SimpleNamespace(BleakScanner=Tarayici))
    monkeypatch.setattr(ble, "_YOL", None)
    te = ble.ble_teshis()
    assert te["kod"] == kod and te["ayrinti"] == "Bluetooth taranamadı: radio"
