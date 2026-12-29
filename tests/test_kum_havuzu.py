"""Kum havuzunun geçici klasörü: silinemese de cevap düşmez, geride klasör kalmaz."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from dal.kod import kum_havuzu as kh


def test_klasor_silinir() -> None:
    with kh._gecici_klasor() as k:
        assert os.listdir(k) == [] and k in kh._SILINECEK
        (Path(k) / "a.txt").write_text("x", encoding="utf-8")
    assert not os.path.exists(k) and k not in kh._SILINECEK


def test_arka_planda_denerken_kapatilinca_geride_bir_sey_kalmaz(tmp_path: Path) -> None:
    kod = ("import threading, time\n"
           "from dal.kod import kum_havuzu as kh\n"
           "is_ = lambda: kh.calistir('import time\\ntime.sleep(4)')\n"
           "threading.Thread(target=is_, daemon=True).start()\n"
           "while not kh._CALISAN: time.sleep(0.01)\n"
           "time.sleep(0.3)\n")
    (tmp_path / "gecici").mkdir()
    ortam = {**os.environ, "TEMP": str(tmp_path / "gecici"), "TMP": str(tmp_path / "gecici"),
             "TMPDIR": str(tmp_path / "gecici"), "PYTHONPATH": str(Path(kh.__file__).parents[2])}
    r = subprocess.run([sys.executable, "-c", kod], env=ortam, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and r.stderr == ""
    assert os.listdir(tmp_path / "gecici") == []


def test_klasor_birakilmasa_da_cevap_gelir_kapanista_silinir(monkeypatch: pytest.MonkeyPatch) -> None:
    gercek = shutil.rmtree
    denenen: list[str] = []

    def mesgul(yol: str, **kw: Any) -> None:  # Windows: klasör başka bir süreçte açık
        assert kw == {"ignore_errors": True}
        denenen.append(yol)

    monkeypatch.setattr(shutil, "rmtree", mesgul)
    assert kh.calistir("def f():\n    return 6 * 7").deger == "42"
    assert len(denenen) == 3 and denenen[0] in kh._SILINECEK
    monkeypatch.setattr(shutil, "rmtree", gercek)
    kh._kalanlari_sil()
    assert not os.path.exists(denenen[0]) and denenen[0] not in kh._SILINECEK


def test_bellek_siniri_bilgisayari_korur() -> None:
    kod = ("def f():\n    try:\n        return len(bytearray(700 * 2**20))\n"
           "    except MemoryError:\n        return 'dur'\n")
    g = kh.calistir(kod)
    assert g.deger == '"dur"'
    assert kh.calistir("def f():\n    return len(bytearray(100 * 2**20))\n").deger == str(100 * 2**20)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows'a özgü")
def test_bellek_siniri_konamazsa_kod_calismaz(monkeypatch: pytest.MonkeyPatch) -> None:
    class K:
        def AssignProcessToJobObject(self, *a: Any) -> int:
            return 0
    monkeypatch.setattr(kh, "_bellek_isi", lambda: (K(), 1))
    with pytest.raises(OSError, match="bellek"):
        kh.calistir("def f():\n    return 1\n")
    assert not kh._CALISAN
