"""Arboris bir mesajı işlerken (kilit tutulurken) eski bir konuşma beklemeden açılır."""

from __future__ import annotations

import threading
import time
from argparse import Namespace
from pathlib import Path


def test_mesaj_islenirken_eski_konusma_acilir(tmp_path: Path) -> None:
    from dal.arayuz.sunucu import _Dal

    dal = _Dal(Namespace(anlama_modeli="yok", soz_modeli="yok", soz_cihaz=None, bilgi="yok", gecici=False,
                         hafiza=str(tmp_path / "h.jsonl"), konusmalar=str(tmp_path / "k"),
                         belgeler=str(tmp_path / "b.sqlite")))
    kid = dal.soyle("12 çarpı 7")["konusma"]
    birak = threading.Event()

    def uzun_mesaj() -> None:  # tampon modelinin uzun süren cevabı gibi
        with dal.kilit:
            birak.wait(5)

    t = threading.Thread(target=uzun_mesaj)
    t.start()
    time.sleep(0.1)
    try:
        bas = time.perf_counter()
        k = dal.getir(kid)
        assert k is not None and k["mesajlar"][0]["metin"] == "12 çarpı 7"
        assert time.perf_counter() - bas < 1.0
    finally:
        birak.set()
        t.join()
