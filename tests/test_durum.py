"""Zamanla değişen durumlar.

Sonradan yazılan bir olay ("taşındım") eskisini kesin söyletmez, eskisi de silinmez."""

from __future__ import annotations

from argparse import Namespace
from pathlib import Path
from typing import Any

import pytest

from dal.dil.durum import CALISMA, YASAMA, oku, yalin_yer


def _sunucu(tmp: Path) -> Any:
    from dal.arayuz.sunucu import _Dal

    return _Dal(Namespace(anlama_modeli="yok", soz_modeli="yok", soz_cihaz=None, bilgi="yok", gecici=False,
                          hafiza=str(tmp / "h.jsonl"), konusmalar=str(tmp / "k"),
                          belgeler=str(tmp / "b.sqlite")))


@pytest.mark.parametrize(("once", "sonra", "soru", "beklenen"), [
    ("I live in Ankara", "I moved to Izmir", "where do I live?", "you moved to Izmir"),
    ("I live in Ankara", "I left Ankara and moved to Izmir", "where do I live?", "moved to Izmir"),
    ("I live in Ankara", "We relocated from Ankara to New York", "where do I live?", "to New York"),
    ("I live in Ankara", "Big news: we moved to Izmir", "where do we live?", "moved to Izmir"),
    ("my city is Ankara", "I moved to Izmir", "what is my city?", "you moved to Izmir"),
    ("We live in Ankara", "Since Monday I'm living in Izmir", "where do I live?", "you're living in Izmir"),
    ("I live in Ankara", "I left Ankara", "where do I live?", "I'm not sure"),
    ("I live in Ankara", "I'm moving to Izmir next month", "where do I live?", "I'm not sure"),
    ("I live in Ankara", "I moved to a new house", "where do I live?", "I'm not sure"),
    ("I live in Ankara", "I moved to Izmir in 2015", "where do I live?", "I'm not sure"),
    ("I live in Ankara", "My brother moved to Izmir", "where do I live?", "you live in Ankara"),
    ("I live in Ankara", "I moved the sofa to the kitchen", "where do I live?", "you live in Ankara"),
    ("I live in Ankara", "I left the party early", "where do I live?", "you live in Ankara"),
    ("I work at Acme", "I joined Globex", "where do I work?", "you joined Globex"),
    ("I work at Acme", "I quit my job", "where do I work?", "I'm not sure"),
    ("Ankara'da yaşıyorum", "İzmir'e taşındım", "nerede yaşıyorum?", "Yaşadığın yer İzmir"),
    ("Ankara'da yaşıyorum", "Ankara'dan İzmir'e taşındık", "nerede yaşıyorum?", "Yaşadığın yer İzmir"),
    ("Ankara'da yaşıyorum", "Ankara'dan ayrıldım", "nerede yaşıyorum?", "Emin değilim"),
    ("Ankara'da yaşıyorum", "toplantıdan erken ayrıldım", "nerede yaşıyorum?", "Yaşadığın yer Ankara"),
    ("Ankara'da yaşıyorum", "yeni bir eve taşındım", "nerede yaşıyorum?", "Emin değilim"),
    ("Ankara'da yaşıyorum", "kardeşim İzmir'e taşındı", "nerede yaşıyorum?", "Yaşadığın yer Ankara"),
    ("Vestel'de çalışıyorum", "Arçelik'te işe başladım", "nerede çalışıyorum?", "Arçelik'te işe başladın"),
    ("Vestel'de çalışıyorum", "işten ayrıldım", "nerede çalışıyorum?", "emin değilim")])
def test_sonraki_olay_eskisini_degistirir(tmp_path: Path, once: str, sonra: str, soru: str,
                                             beklenen: str) -> None:
    d = _sunucu(tmp_path)
    d.soyle(once)
    d.yeni()
    d.soyle(sonra)
    d = _sunucu(tmp_path)  # program kapanıp açıldı
    assert beklenen in d.soyle(soru)["metin"].split("\n")[0].split(" (")[0]


@pytest.mark.parametrize(("once", "sonra", "soru"), [
    ("I live in Ankara", "I moved to Izmir", "What did I say about where I live?"),
    ("Ankara'da yaşıyorum", "İzmir'e taşındım", "nerede yaşadığım hakkında ne demiştim?")])
def test_eskisi_silinmez_yenisi_once_gelir(tmp_path: Path, once: str, sonra: str, soru: str) -> None:
    d = _sunucu(tmp_path)
    d.soyle(once)
    d.soyle(sonra)
    c = d.soyle(soru)["metin"]
    assert c.index(sonra) < c.index(once)


def test_yeniden_yazilinca_kuskusu_kalkar(tmp_path: Path) -> None:
    d = _sunucu(tmp_path)
    for s in ("I live in Ankara", "I'm moving to Izmir", "I live in Izmir"):
        d.soyle(s)
    assert "you live in Izmir" in d.soyle("where do I live?")["metin"].split("\n")[0]
    for s in ("Ankara'da yaşıyorum", "Ankara'dan ayrıldım"):
        d.soyle(s)
    assert "sonra “Ankara'dan ayrıldım” yazdın" in d.soyle("hakkımda ne biliyorsun")["metin"]
    d.soyle("Bursa'da yaşıyorum")
    assert d.soyle("nerede yaşıyorum?")["metin"].startswith("Yaşadığın yer Bursa")


@pytest.mark.parametrize("cumle", ["I wish I lived in Paris", "She said she moved to Paris",
                                   "maybe we moved too early",
                                   "belki İzmir'e taşınırım", "Did I move to Izmir?",
                                   "annem İzmir'e taşındı"])
def test_dilek_kusku_ve_baskasi_sayilmaz(cumle: str) -> None:
    assert oku(cumle) == []


def test_yer_ekinden_ayrilir() -> None:
    for s, yer in (("İzmir'e taşındım", "İzmir"), ("Izmire taşındım", "Izmir"), ("Hataya taşındım", ""),
                   ("Sonunda İzmir'e taşındım", "İzmir"), ("New York'a taşındım", ""),
                   ("geçen ay New York'a taşındım", "New York")):
        assert yalin_yer(oku(s, YASAMA)[0]) == yer
    assert oku("Türk Telekom'da çalışıyorum", CALISMA)[0].yer == "Türk Telekom'da"
