"""Rehber (docs/REHBER.md) eskimesin: andığı dosyalar var olmalı, içindeki örnek yazdığı sonucu vermeli."""

from __future__ import annotations

import contextlib
import io
import re
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[1]
METIN = (KOK / "docs" / "REHBER.md").read_text(encoding="utf-8").replace("\r\n", "\n")
TR, EN = METIN.split("\n---\n")


@pytest.mark.parametrize("bolum", [TR, EN], ids=["tr", "en"])
def test_yollar_var(bolum: str) -> None:
    yollar = set(re.findall(r"\b[\w/]+\.(?:py|html)\b", bolum))
    assert len(yollar) > 20
    for y in yollar:
        kok = KOK if y.startswith("tests/") else KOK / "src" / "dal"
        assert (kok / y).is_file(), y


@pytest.mark.parametrize("bolum", [TR, EN], ids=["tr", "en"])
def test_ornek_calisir(bolum: str) -> None:
    m = re.search(r"```python\n(.*?)```\n\n```text\n(.*?)```", bolum, re.S)
    assert m is not None
    cikti = io.StringIO()
    with contextlib.redirect_stdout(cikti):
        exec(compile(m[1], "REHBER.md", "exec"), {"__name__": "rehber"})
    assert cikti.getvalue() == m[2]


def test_iki_dil_ayni_yollari_anlatir() -> None:
    def tablo(s: str) -> list[list[str]]:
        return [re.findall(r"`([^`]+)`", x) for x in s.splitlines() if "`tests/" in x and "|" in x]

    assert tablo(TR) == tablo(EN) and len(tablo(TR)) == 11
