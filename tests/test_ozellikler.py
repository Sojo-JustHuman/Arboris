"""Özellikler: tek dosyayla eklenen yetenek sohbete ve arayüze kendiliğinden bağlanır, çekirdeği bozamaz."""

from __future__ import annotations

import importlib
import shutil
from argparse import Namespace
from collections.abc import Iterator
from pathlib import Path

import pytest

from dal import ozellikler as oz
from dal.arayuz.sunucu import _Dal
from dal.dil.sohbet import Dal
from dal.ozellikler.saat import OZELLIK as SAAT

KLASOR = Path(oz.__file__).parent


@pytest.fixture
def eklenmis(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Geliştiricinin yaptığı: şablonu ``_`` olmadan kopyalamak. Yanında bir de bozuk dosya var."""
    shutil.copy(KLASOR / "_sablon.py", tmp_path / "deneme_yazi_tura.py")
    (tmp_path / "deneme_bozuk.py").write_text("OZELLIK = 1 / 0\n", encoding="utf-8")
    monkeypatch.setattr(oz, "__path__", [*oz.__path__, str(tmp_path)])
    monkeypatch.setattr(oz, "_BULUNAN", None)
    importlib.invalidate_caches()
    yield tmp_path


def test_hazir_ozellikler_yuklenir_sablon_yuklenmez() -> None:
    assert "saat" in oz.ozellikler() and "yazi-tura" not in oz.ozellikler() and oz.hatalar() == []


def test_tek_dosya_sohbete_ve_sayfaya_baglanir(eklenmis: Path) -> None:
    d = Dal()
    y = d.soyle("yazı tura at")
    assert y.metin in ("Yazı!", "Tura!") and y.anlayan == "ozellik"
    koken = d.soyle("nereden biliyorsun?").metin
    assert "“Yazı tura” özelliği" in koken and "dallarımdan gelmedi" in koken
    for soru in ("özelliklerin neler?", "Özellikler", "hangi özelliklerin var"):
        assert "• Yazı tura: “yazı tura at”" in d.soyle(soru).metin
    assert "flip a coin" in d.soyle("what features do you have?").metin
    assert d.soyle("flip a coin").metin in ("Heads!", "Tails!")
    sayfa = {o["ad"]: o for o in oz.sayfa_listesi()["ozellikler"]}
    assert "<script>" in sayfa["yazi-tura"]["panel"] and sayfa["saat"]["panel"] == ""
    assert any("deneme_bozuk.py" in h and "ZeroDivisionError" in h for h in oz.hatalar())


def test_panel_isi_ve_etiket_sunucudan_gecer(eklenmis: Path) -> None:
    d = _Dal(Namespace(anlama_modeli="yok", soz_modeli="yok", soz_cihaz=None, bilgi="yok", gecici=True,
                       hafiza=""))
    assert any("deneme_bozuk.py" in s for s in d.durum)
    r = d.ozellik_calistir({"ad": "yazi-tura", "islem": "at", "veri": {}, "dil": "en"})
    assert r["sonuc"] in ("Heads", "Tails") and r["yazi"] + r["tura"] == 1
    assert "hata" in d.ozellik_calistir({"ad": "yazi-tura", "islem": "__init__"})
    assert "hata" in d.ozellik_calistir({"ad": "yok", "islem": "at"})
    assert d.soyle("yazı tura at")["ozellik"] == ["Yazı tura", "Coin flip"]
    assert "ozellik" not in d.soyle("3 artı 4 kaç")


def test_ozellik_cekirdegin_cevabini_degistiremez(monkeypatch: pytest.MonkeyPatch) -> None:
    def karis(mesaj: str, b: oz.Baglam) -> str:
        raise RuntimeError("bozuldu") if "patla" in mesaj else AssertionError("anlaşılan mesaj soruldu")

    monkeypatch.setattr(oz, "_BULUNAN", ({"x": oz.Ozellik("x", ("X", "X"), cevapla=karis)}, []))
    d = Dal()
    assert "= 7" in d.soyle("3 artı 4 kaç").metin
    assert d.soyle("merhaba").metin.startswith("Merhaba")
    # sohbet düşmez, hata gizlenmez
    assert "hata verdi: RuntimeError: bozuldu" in d.soyle("patla bakalım şimdi").metin


@pytest.mark.parametrize(("soru", "cevap"), [
    ("22:30'dan 5 saat sonra saat kaç?", "03:30 (ertesi gün)."),
    ("saat 22'den 5 saat sonra kaç", "03:00 (ertesi gün)."),
    ("14:45'ten 1 saat 30 dakika önce", "13:15."),
    ("01:00'den 49 saat önce saat kaç", "00:00 (2 gün önce)."),
    ("what time is it 90 minutes after 14:45?", "16:15."),
    ("5 hours after 22:30", "03:30, 1 day later."),
    ("25:00'ten 1 saat sonra", "25:00 diye bir saat yok; saatler 0 ile 23 arasındadır."),
    ("2 saat önce ne dedin", None), ("14:45", None), ("5 saat sonra gelirim", None),
])
def test_saat_hesabi(soru: str, cevap: str | None) -> None:
    assert SAAT.cevapla is not None
    assert SAAT.cevapla(soru, oz.Baglam("tr", None, {})) == cevap
