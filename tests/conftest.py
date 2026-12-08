from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _anlama_kurulumu_yalitilmis(tmp_path_factory: pytest.TempPathFactory,
                                monkeypatch: pytest.MonkeyPatch) -> Path:
    """Testler bilgisayarda kurulu anlama modellerini (~/.dal/anlama) asla görmesin."""
    k = tmp_path_factory.mktemp("anlama")
    monkeypatch.setenv("DAL_ANLAMA", str(k))
    monkeypatch.setenv("DAL_SOZ", str(tmp_path_factory.mktemp("soz")))
    return k
