"""Arboris telefona göre yazılmaz: ortak kodda cihaz ya da marka bilgisi olmaz, akış her cihazda aynıdır."""

from __future__ import annotations

import random
import re
from argparse import Namespace
from pathlib import Path

import pytest

from dal.arayuz.sunucu import _Dal
from dal.donanim.kanal import KanalBilgi
from dal.donanim.tasiyici import TaklitTasiyici

DONANIM = Path(__file__).resolve().parents[1] / "src/dal/donanim"
#: Fişler (her biri kendi bağlantısını bilir) ve açıklama/ölçüm dosyaları dışındaki her şey ortak akıldır.
ORTAK = ("kanal", "kesif", "sema", "tolerans", "bekleme", "dal", "gercek", "soz")
OZEL = re.compile(r"adb|android|samsung|galaxy|brightness|dumpsys|esp32|arduino|bleak|pyserial|iphone", re.I)


@pytest.mark.parametrize("ad", ORTAK)
def test_ortak_akil_cihaz_ve_fis_bilmez(ad: str) -> None:
    metin = (DONANIM / f"{ad}.py").read_text(encoding="utf-8")
    assert not OZEL.findall(metin)
    iceri = set(re.findall(r"from dal\.donanim\.(\w+) import", metin))
    assert not iceri & {"kart", "ble"}
    assert "AdbTasiyici" not in metin


class _Rastgele:
    """Adı, aralığı ve kablolaması rastgele bir cihaz. Aralıklar eksi olabilir, 0'ı içermeyebilir."""

    def __init__(self, tohum: int) -> None:
        r = random.Random(tohum)
        araliklar = [(0, 1), (0, 255), (-255, 255), (10, 30), (0, 1023), (5, 6), (-100, 0), (1, 4096), (0, 3)]
        self.bilgi = []
        self.durum: dict[str, int] = {}
        self.bag: dict[str, tuple[str, float]] = {}
        self.r = r
        for i in range(r.randint(2, 4)):
            ad = "".join(r.choice("abcdefghkmnprstvyz") for _ in range(6)) + str(i)
            alt, ust = r.choice(araliklar)
            self.bilgi.append(KanalBilgi(ad, True, True, alt, ust))
            self.durum[ad] = r.randint(alt, ust)
            if r.random() < 0.75:
                s = f"olcum{i}"
                self.bilgi.append(KanalBilgi(s, True, False, -5000, 5000))
                self.bag[s] = (ad, r.choice([-1, 1]) * 800 / (ust - alt))

    def kanallar(self) -> list[KanalBilgi]:
        return self.bilgi

    def oku(self, ad: str) -> int:
        if ad in self.durum:
            return self.durum[ad]
        k, carpan = self.bag[ad]
        return round(self.durum[k] * carpan) + self.r.randint(-3, 3)

    def yaz(self, ad: str, deger: int) -> None:
        b = next(k for k in self.bilgi if k.ad == ad)
        assert b.alt <= deger <= b.ust, (ad, deger)  # tanıtılan aralığın dışına hiç yazılmaz
        self.durum[ad] = deger


def test_rastgele_cihazlarda_bastan_sona(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_donanim_kart import BEKLEYEN, SAAT

    bulunan = toplam = 0
    for tohum in range(8400000, 8400040):
        c = _Rastgele(tohum)
        once = dict(c.durum)
        dal = _Dal(Namespace(anlama_modeli="yok", soz_modeli="yok", soz_cihaz=None, bilgi="yok",
                             gecici=True, hafiza=""))
        monkeypatch.setattr(dal, "donanim_yedek", tmp_path / str(tohum), raising=False)
        monkeypatch.setattr(dal, "BEKLEYEN", BEKLEYEN, raising=False)
        monkeypatch.setattr("dal.donanim.gercek.time.sleep", SAAT.uyu)
        t = TaklitTasiyici(c, cihaz_kimlik=f"c{tohum}")
        monkeypatch.setattr(dal, "_tasiyici_yap", lambda _k="x", t=t: t)
        assert dal.donanim_bagla("baska", f"c{tohum}", "orta")["tamam"]
        r = dal.donanim_gercek_kesfet("dikkatli", list(c.durum))
        assert r["tamam"] and c.durum == once, tohum  # bulduğu gibi bıraktı
        etki = {(e["kaynak"], e["hedef"]) for e in r["etkiler"]}
        gercek = {(k, s) for s, (k, _) in c.bag.items()}
        assert etki <= gercek, tohum  # uydurmadı
        bulunan, toplam = bulunan + len(etki), toplam + len(gercek)
        for k in r["kumanda"]:
            hedef = k["ust"] if k["deger"] != k["ust"] else k["alt"]
            s = dal.soyle(f"{k['ad']} {hedef} yap" if k["bicim"] == "ayar" else
                          f"{k['ad']} {'aç' if hedef == k['ust'] else 'kapat'}", mod="dikkatli")
            assert s.get("donanim") and c.durum[k["ad"]] == hedef, (tohum, k, s["metin"])
    assert bulunan >= 0.9 * toplam > 50, (bulunan, toplam)
