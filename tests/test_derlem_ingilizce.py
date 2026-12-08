from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest

from dal.derlem import ingilizce as en


def test_vikipedi_ve_gutenberg_temizligi():
    v = ("Ankara is the capital of Turkey and its second largest city by population.\n\nHistory\n\n"
         "The area has been settled since the Bronze Age, with many civilizations living here.\n\n"
         "References\n\nSome reference text that should never be included in the corpus at all.")
    p = en.vikipedi_paragraflar(v)
    assert len(p) == 2 and "References" not in " ".join(p) and "History" not in p
    gut = ("Title: A Tale\nProduced by Someone\n*** START OF THE PROJECT GUTENBERG EBOOK A TALE ***\n\n"
           "CHAPTER I\n\nIt was the best of times, it was\nthe worst of times, it was the age.\n\n"
           "*** END OF THE PROJECT GUTENBERG EBOOK A TALE ***\nLicense text that must be removed here.")
    assert en.gutenberg_paragraflar(gut) == ["It was the best of times, it was the worst of times, it was the age."]


def test_tekrar_suzgeci():
    s = en.Gorulen(bit=1 << 20)
    assert not s.gor("Bir paragraf.") and s.gor("bir   PARAGRAF.") and not s.gor("Başka bir paragraf.")


def test_hazirla_parquetten_turkce_derlem_bicimine(tmp_path: Path):
    pa = pytest.importorskip("pyarrow")
    import pyarrow.parquet as pq

    ham = tmp_path / "ham" / "vikipedi" / "data" / "20220301.en"
    ham.mkdir(parents=True)
    metin = "Python is a high-level programming language created by Guido van Rossum in 1991."
    pq.write_table(pa.table({"id": ["1", "2"], "title": ["Python", "Kopya"], "text": [metin, metin]}),
                   ham / "train-00000-of-00041.parquet")
    meta = en.hazirla("vikipedi", tmp_path / "ham", tmp_path / "derlem")
    assert meta["belge"] == 1 and meta["tekrar"] == 1 and meta["dil"] == "en"
    with gzip.open(tmp_path / "derlem" / "parca-00000.jsonl.gz", "rt", encoding="utf-8") as f:
        satir = json.loads(f.readline())
    assert satir == {"id": "vikipedi-1", "baslik": "Python", "paragraflar": [metin]}
    assert json.loads((tmp_path / "derlem" / "kaynak.json").read_text())["lisans"].startswith("CC BY-SA")


def test_dongu_ingilizce_plani(tmp_path: Path):
    from dal.dongu.__main__ import plan_ingilizce

    isler, _ = plan_ingilizce(tmp_path)
    assert [i.ad for i in isler] == ["en_vikipedi_indir", "en_vikipedi_hazirla", "en_gutenberg_indir",
                                     "en_gutenberg_hazirla"]
    assert isler[1].bagimli == ["en_vikipedi_indir"]
