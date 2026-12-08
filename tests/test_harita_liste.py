"""Dal haritası: hesap sonuçları (toplama, çıkarma…) haritayı uzatmaz, sağdaki listede gösterilir."""

from __future__ import annotations

from pathlib import Path

import dal.arayuz.dallar as dallar
from dal.dil.sohbet import Dal


def test_hesap_sonuclari_yigin_ve_ayri_sinir(tmp_path: Path, monkeypatch) -> None:
    d = Dal(tmp_path / "h.jsonl")
    for i in range(12):
        d.soyle(f"{100 + i} eksi {i + 1} kaç")
    g = dallar.grafik(d.store, filtre="hepsi")
    cik = [x for x in g["dugumler"] if x["grup"] == "çıkarma"]
    assert len(cik) >= 12 and all(x["yigin"] for x in cik)
    assert not any(x["yigin"] for x in g["dugumler"] if x["kategori"] == "Genel kurallar")
    # haritadaki sınır hesap sonuçlarını kesmez; onların kendi (geniş) sınırı var
    monkeypatch.setattr(dallar, "EN_COK", 3)
    g2 = dallar.grafik(d.store, filtre="hepsi")
    assert g2["kesildi"] and len([x for x in g2["dugumler"] if x["grup"] == "çıkarma"]) == len(cik)
    assert len([x for x in g2["dugumler"] if not x["yigin"]]) == 3


def test_sayfada_liste_var() -> None:
    s = (Path(dallar.__file__).parent / "sayfa.html").read_text(encoding="utf-8")
    assert "function hListeAc" in s and "H_SINIR = 30" in s and "h-liste-ara" in s
