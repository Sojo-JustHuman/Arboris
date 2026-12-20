"""Arboris'i yeni kurmuş biri: hazır Python yapıları (atlas) ilk açılışta arka planda kurulur."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

import pytest

from dal.dil.sohbet import Dal
from dal.kod import acikla
from dal.kod.atlas import Kavram, kesfet

TAM_SAYILI = "ortalama şu demek: [2, 4] -> 3, [10, 20, 30] -> 20, [1, 3] -> 2"
HEDEFLER = [("len", "hazır", ""), ("sum", "hazır", "")]


@pytest.fixture
def yeni_kurulum(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    yol = tmp_path / "ev" / "atlas.json"
    monkeypatch.setattr(acikla, "ATLAS_YOLU", yol)
    monkeypatch.setattr(acikla, "_ATLAS", None)
    monkeypatch.setattr(acikla, "_HAZIRLIK", None)
    monkeypatch.setattr(acikla, "katalog", lambda: HEDEFLER)
    return yol


def test_testler_gercek_kullanici_klasorunu_kullanmaz() -> None:
    from conftest import GERCEK_EV, TEST_EVI

    assert Path.home() == TEST_EVI != GERCEK_EV
    assert acikla.ATLAS_YOLU.is_relative_to(TEST_EVI)


def test_kurulum_surerken_ogretilen_program_da_ogrenilir(yeni_kurulum: Path, tmp_path: Path,
                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    basla = threading.Event()

    def yavas(hedefler: Any) -> dict[str, Kavram]:
        basla.wait(20)
        return kesfet(hedefler)

    monkeypatch.setattr(acikla, "kesfet", yavas)
    acikla.arka_planda_hazirla()
    d = Dal(tmp_path / "h.jsonl")
    d.soyle("merhaba")  # sohbet kurulumu beklemez
    assert not yeni_kurulum.exists()
    threading.Timer(0.3, basla.set).start()
    y = d.soyle(TAM_SAYILI).metin
    assert "Öğrendim" in y and "sum(x) // len(x)" in y
    assert set(json.loads(yeni_kurulum.read_text(encoding="utf-8"))["kavramlar"]) == {"len", "sum"}


def test_gecici_oturum_diske_yazmaz_bozuk_dosya_acilisi_bozmaz(yeni_kurulum: Path) -> None:
    acikla.arka_planda_hazirla(sakla=False)
    acikla.hazirligi_bekle(30)
    assert acikla.hazir_atlas() is not None and not yeni_kurulum.exists()
    yeni_kurulum.parent.mkdir(parents=True)
    yeni_kurulum.write_text("{yarım", encoding="utf-8")
    acikla._ATLAS = None
    assert acikla.hazir_atlas() is None and set(acikla.atlas()) == {"len", "sum"}
    assert acikla.hazir_atlas() is not None
