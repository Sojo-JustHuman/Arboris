"""Donanım parçaları (bleak, pyserial) panelden, her işletim sisteminde aynı yolla kurulur."""

from __future__ import annotations

import sys
import time
import tomllib
from argparse import Namespace
from pathlib import Path

import pytest

from dal import bilesenler
from dal.arayuz.sunucu import _Dal
from dal.bilesenler import DONANIM_PARCALARI, Kurulum, donanim_parcasi_kur

KOK = Path(__file__).resolve().parents[1]


def _bekle(k: Kurulum) -> dict[str, object]:
    for _ in range(200):
        if k.durum != "calisiyor":
            break
        time.sleep(0.02)
    return k.ozet()


def test_surumler_pyproject_ile_ayni() -> None:
    proje = tomllib.loads((KOK / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    ek = proje["optional-dependencies"]
    assert {ad: [p] for ad, (p, _) in DONANIM_PARCALARI.items()} == {ad: ek[ad] for ad in DONANIM_PARCALARI}


def test_kur_dugmesi_yalniz_bilinen_parcayi_bu_pythona_kurar(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    komutlar: list[list[str]] = []
    monkeypatch.setattr(Kurulum, "komut", lambda self, k, ortam=None: komutlar.append(k))
    monkeypatch.setattr(bilesenler, "_sistem_yonetiyor", lambda: False)
    dal = _Dal(Namespace(anlama_modeli="yok", soz_modeli="yok", soz_cihaz=None, bilgi="yok",
                         gecici=True, hafiza=""))
    assert not dal.donanim_parca_kur("torch --index-url http://kotu")["tamam"] and not komutlar
    for ad, (paket, _) in DONANIM_PARCALARI.items():
        assert dal.donanim_parca_kur(ad)["tamam"]
        assert _bekle(dal.kurulum)["durum"] == "bitti"
        k = komutlar.pop()
        assert k[:4] == [sys.executable, "-m", "pip", "install"] and k[-1] == paket


def test_sistemin_pythonu_ve_hazir_paket_zorlanmaz(monkeypatch: pytest.MonkeyPatch) -> None:
    def olmaz(self: Kurulum, k: list[str], ortam: object = None) -> None:
        raise AssertionError("pip çalışmamalıydı")

    monkeypatch.setattr(Kurulum, "komut", olmaz)
    monkeypatch.setattr(bilesenler, "_sistem_yonetiyor", lambda: True)
    with pytest.raises(RuntimeError, match="python3-bleak"):
        donanim_parcasi_kur(Kurulum(), "ble")
    monkeypatch.setattr(bilesenler, "paketli_mi", lambda: True)
    with pytest.raises(RuntimeError, match="yeni sürüm"):
        donanim_parcasi_kur(Kurulum(), "kart")


def test_sistem_isareti(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bilesenler.sysconfig, "get_path", lambda ad: str(tmp_path))
    monkeypatch.setattr(sys, "prefix", sys.base_prefix)
    assert not bilesenler._sistem_yonetiyor()
    (tmp_path / "EXTERNALLY-MANAGED").write_text("", encoding="utf-8")
    assert bilesenler._sistem_yonetiyor()
    monkeypatch.setattr(sys, "prefix", str(tmp_path))  # sanal ortam: serbest
    assert not bilesenler._sistem_yonetiyor()
