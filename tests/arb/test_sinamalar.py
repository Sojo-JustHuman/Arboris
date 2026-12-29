from pathlib import Path

import pytest

from kosucu import bul, denetle, sahipsizler

DIZIN = Path(__file__).resolve().parent


@pytest.mark.parametrize("arb", bul(DIZIN), ids=lambda y: str(y.relative_to(DIZIN)))
def test_arb(arb):
    farklar = denetle(arb)
    assert not farklar, "\n".join(farklar)


def test_sahipsiz_beklenen_dosyasi_yok():
    assert sahipsizler(DIZIN) == []


def yaz(dizin, ad, metin):
    yol = dizin / ad
    yol.write_text(metin, encoding="utf-8")
    return yol


def test_dogru_sinama_gecer(tmp_path):
    arb = yaz(tmp_path, "a.arb", "# yalnız açıklama\n")
    yaz(tmp_path, "a.beklenen", "")
    assert denetle(arb) == []


def test_bozuk_beklenen_cikti_yakalanir(tmp_path):
    arb = yaz(tmp_path, "a.arb", "# yalnız açıklama\n")
    yaz(tmp_path, "a.beklenen", "olmayan satır\n")
    assert denetle(arb) != []


def test_beklenen_hata_cikmazsa_yakalanir(tmp_path):
    arb = yaz(tmp_path, "a.arb", "\n")
    yaz(tmp_path, "a.beklenen", "")
    yaz(tmp_path, "a.hata", "Hata\n")
    assert denetle(arb) != []


def test_beklenen_dosyasi_olmayan_sinama_yakalanir(tmp_path):
    arb = yaz(tmp_path, "a.arb", "\n")
    assert denetle(arb) != []


def test_sahipsiz_dosya_yakalanir(tmp_path):
    yol = yaz(tmp_path, "a.beklenen", "")
    assert sahipsizler(tmp_path) == [yol]
