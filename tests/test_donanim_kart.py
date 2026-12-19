"""Kart fişi: sahte kart ve bilgisayarda derlenen gerçek kart yazılımı aynı dili konuşur,
Arboris ikisini de çözer."""

from __future__ import annotations

import queue
import shutil
import subprocess
import threading
from argparse import Namespace
from functools import partial
from pathlib import Path

import pytest

from dal.arayuz.sunucu import _Dal
from dal.donanim.bekleme import BekleyenKanal
from dal.donanim.gercek import GercekCihaz, yarim_is_var_mi
from dal.donanim.kart import PARCA, KartTasiyici, SahteHat, SahteKart, saglama, satir_coz, satir_yap
from dal.donanim.sema import SemaSonucu, semayla_kesfet
from dal.donanim.tasiyici import CihazKimlik, TasiyiciHatasi

KOK = Path(__file__).resolve().parents[1]
GERCEK = {("led", "isik"), ("motor", "akim"), ("servo", "aci"), ("isitici", "sicaklik")}
DURUM = {"led": 40, "motor": 0, "servo": 90, "isitici": 0}


class _Saat:
    """Sanal saat: bekleme testte gerçek zaman harcamaz."""

    def __init__(self) -> None:
        self.t = 0.0

    def simdi(self) -> float:
        return self.t

    def uyu(self, s: float) -> None:
        self.t += s


SAAT = _Saat()
BEKLEYEN = partial(BekleyenKanal, saat=SAAT.simdi, uyu=SAAT.uyu)


def _kur(bozulma: float = 0.0, tohum: int = 0,
         yol: Path | None = None) -> tuple[SahteKart, SahteHat, GercekCihaz]:
    kart = SahteKart(tohum, SAAT.simdi)
    hat = SahteHat(kart, bozulma=bozulma, tohum=tohum)
    t = KartTasiyici(lambda: [], lambda _: hat, bekleme=0.02 if bozulma else 0.5, deneme=40 if bozulma else 4)
    t.baglan("x")
    return kart, hat, GercekCihaz(t, ad="kart", seviye="orta", mod="serbest", yedek_yolu=yol)


def _kesfet(g: GercekCihaz) -> SemaSonucu:
    return semayla_kesfet(g, guven="serbest", izin=g.izin_ver, ayarlar_arasi=True, tolerans_butce=120,
                          bekleyen=BEKLEYEN)


def test_satir_saglamasi() -> None:
    assert saglama(b"123456789") == 0x29B1  # CRC-16/CCITT-FALSE'ın bilinen sınama değeri
    s = satir_yap(7, "YAZ 1 200")
    assert satir_coz(s) == (7, "YAZ 1 200")
    for i in range(len(s) - 1):
        for bit in range(8):  # tek bitlik hiçbir bozulma kabul edilmez
            b = bytearray(s)
            b[i] ^= 1 << bit
            c = satir_coz(bytes(b))
            assert c is None or c == (7, "YAZ 1 200")  # (yalnız sağlamanın büyük/küçük harfi değişebilir)
    assert satir_coz(b"rst:0x1 boot") is None


def test_sahte_kart_cozulur_ve_yerinde_birakilir() -> None:
    for tohum in range(5):
        kart, _, g = _kur(tohum=tohum)
        once = dict(kart.durum)
        r = _kesfet(g)
        assert {(k, s) for k, s, _ in r.etkiler()} == GERCEK and kart.durum == once
        assert r.geri_alinamaz == []
    assert g.onerilenler() == ["led"] and g.tasiyici.etiketler()["led"][0] == "Lamba"


def test_komut_parcali_gider_kartta_birlesir() -> None:
    kart, hat, g = _kur()
    uzun = satir_yap(1, "TANI" + " " * 60)
    assert len(uzun) > 2 * PARCA
    cevap = b"".join(kart.al(uzun[i:i + PARCA]) for i in range(0, len(uzun), PARCA))
    assert satir_coz(cevap) == (1, "H anlamadim")  # bütün satır tek söz olarak ulaştı, sağlaması tuttu
    g.yaz("servo", 120)
    assert kart.durum["servo"] == 120 and max(hat.parcalar) <= PARCA


def test_gurultulu_kabloda_yanlis_is_yapilmaz() -> None:
    kart, _, g = _kur(bozulma=0.01, tohum=3)
    r = _kesfet(g)
    assert {(k, s) for k, s, _ in r.etkiler()} == GERCEK
    assert kart.durum == DURUM


def test_kablo_cikinca_soylenir_ve_sonra_geri_yuklenir(tmp_path: Path) -> None:
    yol = tmp_path / "y.json"
    kart, hat, g = _kur(yol=yol)
    g.yaz("led", 200)
    hat.takili = False
    with pytest.raises(TasiyiciHatasi, match="koptu"):
        g.yaz("led", 0)
    assert g.baglanti_koptu_mu() and yarim_is_var_mi(yol) is not None
    hat.takili = True
    g.tasiyici.baglan("x")
    assert g.geri_yukle() == ["led"] and kart.durum["led"] == 40


def test_sensore_yazilmaz_ve_yabanci_cihaz_kart_sanilmaz() -> None:
    _, _, g = _kur()
    with pytest.raises(TasiyiciHatasi):
        g.yaz("isik", 1)

    class Yabanci(SahteHat):
        def gonder(self, veri: bytes) -> None:
            self._cikan += b"boot ok\r\nOK\r\n"

    t = KartTasiyici(lambda: [], lambda _: Yabanci(SahteKart()), bekleme=0.02, deneme=2)
    with pytest.raises(TasiyiciHatasi, match="cevap vermiyor"):
        t.baglan("x")


def test_panelde_bastan_sona(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    dal = _Dal(Namespace(anlama_modeli="yok", soz_modeli="yok", soz_cihaz=None, bilgi="yok", gecici=True,
                         hafiza=""))
    monkeypatch.setattr(dal, "donanim_yedek", tmp_path, raising=False)
    kimlik = dal.donanim_cihazlar("sahte_kart")["cihazlar"][0]["kimlik"]
    monkeypatch.setattr(dal, "BEKLEYEN", BEKLEYEN, raising=False)
    monkeypatch.setattr("dal.donanim.gercek.time.sleep", SAAT.uyu)
    dal._sahte_kart = SahteKart(0, SAAT.simdi)
    r = dal.donanim_bagla("sahte_kart", kimlik, "orta")
    assert r["tamam"] and r["onerilen"] == ["led"]
    assert not dal.donanim_kumanda("led", 200, "dikkatli")["tamam"]  # denenmemiş parça sürülmez
    assert dal.donanim_gercek_kesfet("dikkatli", ["led", "motor", "isitici"])["tamam"]
    k = dal.donanim_kumanda("led", 200, "dikkatli")
    once, sonra = k["olculen"]["isik"]
    assert k["tamam"] and sonra - once > 400 and "isik" not in k["yan"]  # ışığın arttığını ölçtü
    once, sonra = dal.donanim_kumanda("isitici", 1, "dikkatli")["olculen"]["sicaklik"]
    assert sonra - once > 200  # ısınmasını bekleyip ölçtü
    assert dal._sahte_kart.durum == DURUM | {"led": 200, "isitici": 1}

    def yok() -> object:
        raise TasiyiciHatasi("pyserial kurulu değil")

    monkeypatch.setattr("dal.donanim.kart._pyserial", yok)
    assert dal.donanim_cihazlar("kart")["teshis"]["kod"] == "pyserial_yok"


class _ProgramHat:
    """Bilgisayarda derlenmiş kart yazılımına giden boru."""

    def __init__(self, program: Path) -> None:
        self.p = subprocess.Popen([str(program)], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.q: queue.Queue[bytes] = queue.Queue()
        threading.Thread(target=self._oku, daemon=True).start()

    def _oku(self) -> None:
        assert self.p.stdout is not None
        for s in self.p.stdout:
            self.q.put(s)

    def gonder(self, veri: bytes) -> None:
        assert self.p.stdin is not None
        self.p.stdin.write(veri)
        self.p.stdin.flush()

    def al(self, sure: float) -> bytes:
        try:
            return self.q.get(timeout=max(sure, 0.001))
        except queue.Empty:
            return b""

    def kapat(self) -> None:
        self.p.communicate(timeout=10)


@pytest.mark.skipif(shutil.which("g++") is None, reason="C++ derleyicisi yok")
@pytest.mark.parametrize("secenek", [[], ["-DESP32"], ["-DESP32", "-DKABLOSUZ=1"]])  # Uno, ESP32, kablosuz
def test_gercek_kart_yazilimi_derlenir_ve_cozulur(tmp_path: Path, secenek: list[str]) -> None:
    program = tmp_path / "kart.exe"
    for ek in ([*secenek, "-static", "-o", str(program)],):
        derle = subprocess.run(["g++", "-std=c++11", "-Wall", "-Wextra", "-Werror", "-I",
                                str(KOK / "tests/kart_sahte"), "-x", "c++",
                                str(KOK / "kartlar/arboris_kart/arboris_kart.ino"), *ek],
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
        assert derle.returncode == 0, derle.stderr
    hat = _ProgramHat(program)
    t = KartTasiyici(lambda: [CihazKimlik("x", "x")], lambda _: hat, bekleme=2)
    try:
        t.baglan("x")
        assert t.kart_adi == "Benim kartim" and t.hafif_kanallar() == ["led"]
        hat.gonder(b"bozuk satir\n" + b"x" * 300 + b"\n" + satir_yap(5, "YAZ 0 77")[:-3] + b"00\n")
        g = GercekCihaz(t, ad="kart", seviye="orta", mod="serbest")
        assert g.oku("led") == 0  # bozuk komut lambaya dokunmadı, uzun satır kartı bozmadı
        with pytest.raises(TasiyiciHatasi, match="yazilamaz"):
            t._sor("YAZ 2 5", "T")
        with pytest.raises(TasiyiciHatasi, match="anlamadim"):
            t._sor("YAZ 9 5", "T")
        r = _kesfet(g)
        assert {(k, s) for k, s, _ in r.etkiler()} == {("led", "isik")}
        assert g.degisenler().keys() <= {"isik"}
        assert g.kumanda("led", 999)["deger"] == 255
    finally:
        t.kapat()
