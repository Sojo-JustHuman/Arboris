"""Her kullanıcı temiz başlar: depoda kimsenin dalı yoktur; hazır gelen bilgi haritada ayrı işaretlenir."""

from __future__ import annotations

import subprocess
from argparse import Namespace
from pathlib import Path

import pytest

from dal.arayuz.sunucu import _Dal

KOK = Path(__file__).resolve().parents[1]


def _dal(yer: Path) -> _Dal:
    return _Dal(Namespace(anlama_modeli="yok", soz_modeli="yok", soz_cihaz=None, bilgi="yok", gecici=False,
                          hafiza=str(yer / "hafiza.jsonl"), konusmalar=str(yer / "k"),
                          belgeler=str(yer / "b.sqlite")))


def test_yeni_kullanicinin_kendi_dali_yoktur_sonra_olusur(tmp_path: Path) -> None:
    dal = _dal(tmp_path)
    dugumler = dal.grafik("hepsi", "")["dugumler"]
    assert dugumler and all(d["hazir"] for d in dugumler) and dal.kullanici_durum()
    dal.soyle("47 çarpı 36 kaç")
    yeni = [d for d in dal.grafik("hepsi", "")["dugumler"] if not d["hazir"]]
    assert len(yeni) == 1 and "1.692" in yeni[0]["anlam"]["baslik"]
    baska = tmp_path / "baska"  # ikinci bir kullanıcı birincinin dalını görmez
    baska.mkdir()
    assert all(d["hazir"] for d in _dal(baska).grafik("hepsi", "")["dugumler"])


def test_depoda_kullanici_verisi_yok() -> None:
    r = subprocess.run(["git", "ls-files"], cwd=KOK, capture_output=True, text=True,
                       encoding="utf-8")
    if r.returncode != 0 or not r.stdout.strip():
        pytest.skip("git deposu değil")
    adlar = {"hafiza.jsonl", "kullanici.json", "internet_ogrenilenler.json", "belgeler.sqlite",
             "ayarlar.json"}
    assert not [s for s in r.stdout.splitlines()
                if Path(s).name in adlar or ".dal/" in s or "konusmalar/" in s]
