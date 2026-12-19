"""Uygulama penceresi: kapanınca Arboris de kapanır, açılamazsa tarayıcıya düşer, süren iş yarım kalmaz."""

from __future__ import annotations

import subprocess
import sys
import threading
import time
from argparse import Namespace
from pathlib import Path
from typing import Any

import pytest

from dal.arayuz import pencere, sunucu
from dal.arayuz.sunucu import _Dal, _pencerede_ac


class _Sahte:
    def __init__(self) -> None:
        self.kapandi = threading.Event()

    def shutdown(self) -> None:
        self.kapandi.set()


class _Surec:
    def __init__(self) -> None:
        self.bitti = threading.Event()

    def wait(self) -> int:
        self.bitti.wait(10)
        return 0


@pytest.fixture
def dal() -> _Dal:
    return _Dal(Namespace(anlama_modeli="yok", soz_modeli="yok", soz_cihaz=None, bilgi="yok", gecici=True,
                          hafiza=""))


@pytest.fixture
def acilan(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    liste: list[str] = []
    monkeypatch.setattr(sunucu.webbrowser, "open", liste.append)
    return liste


def test_adaylar_her_sistemde(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PROGRAMFILES", "P")
    assert pencere.tarayici_adaylari("win32")[0].name == "msedge.exe"
    assert all("Contents" in p.parts for p in pencere.tarayici_adaylari("darwin"))
    monkeypatch.setattr(pencere.shutil, "which", lambda a: "/usr/bin/chromium" if a == "chromium" else None)
    assert pencere.tarayici_adaylari("linux") == [Path("/usr/bin/chromium")]


def test_komut_ayri_profille_acar(tmp_path: Path) -> None:
    k = pencere.komut(Path("edge"), "http://127.0.0.1:1/", tmp_path / "pencere")
    assert "--app=http://127.0.0.1:1/" in k and f"--user-data-dir={tmp_path / 'pencere'}" in k


def test_uygun_tarayici_yoksa_sekmede_acilir(dal: _Dal, acilan: list[str], tmp_path: Path,
                                            monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pencere, "tarayici_adaylari", lambda: [tmp_path / "yok.exe"])
    s: Any = _Sahte()
    _pencerede_ac(dal, s, "adres", tmp_path / "p", False)
    assert acilan == ["adres"] and not s.kapandi.is_set()
    _pencerede_ac(dal, s, "adres2", tmp_path / "p", True)  # --tarayici
    assert acilan == ["adres", "adres2"]


@pytest.mark.parametrize("sayfa_acildi", [False, True])
def test_pencere_hemen_kapanirsa_arboris_acik_kalir(sayfa_acildi: bool, dal: _Dal, acilan: list[str],
                                                    tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    asil = time.sleep
    monkeypatch.setattr(sunucu.time, "sleep", lambda s: asil(0))
    monkeypatch.setattr(pencere, "pencere_ac", lambda *a: subprocess.Popen([sys.executable, "-c", ""]))
    dal.sayfa_acildi = sayfa_acildi
    s: Any = _Sahte()
    _pencerede_ac(dal, s, "adres", tmp_path / "p", False)
    for t in threading.enumerate():
        if t.name == "pencere":
            t.join(10)
    assert acilan == ([] if sayfa_acildi else ["adres"]) and not s.kapandi.is_set()
