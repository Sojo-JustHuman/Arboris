"""Ek bileşenler ve topluluk: güvenli model biçimi, uyarı ve etiket, internet bilgisinin paylaşılıp yeniden
sınanması, kurulum düzeni (gerçek indirme yapılmaz)."""

from __future__ import annotations

import json
import struct
import sys
from argparse import Namespace
from pathlib import Path
from typing import Any

import pytest

from dal.dil.model.dosya import SIHIR
from dal.topluluk import ModelHatasi, ToplulukModelleri, denetle


def _dalm(yol: Path, tur: str = "anlama-onegitimli", bozuk: bool = False) -> Path:
    veri = struct.pack("<4f", 1, 2, 3, 4)
    meta = {
        "tur": tur,
        "egitim": {"veri": "örnek", "adim": 10},
        "tensorler": [{"ad": "w", "sekil": [2, 2], "konum": 0, "uzunluk": len(veri)}],
    }
    bas = json.dumps(meta).encode()
    yol.write_bytes(SIHIR + struct.pack("<I", len(bas)) + bas + (veri[:-4] if bozuk else veri))
    return yol


def test_yalnizca_kod_iceremeyen_bicim(tmp_path: Path) -> None:
    b = denetle(_dalm(tmp_path / "m.dalm"))
    assert b["rol"] == "anlama" and b["parametre"] == 4 and b["egitim"] == {"veri": "örnek", "adim": 10}
    assert denetle(_dalm(tmp_path / "s.dalm", "soz-modeli"))["rol"] == "soz"
    pt = tmp_path / "kotu.pt"
    pt.write_bytes(b"\x80\x04pickle")
    with pytest.raises(ModelHatasi, match="kod çalıştırabilir"):
        denetle(pt)
    with pytest.raises(ModelHatasi, match="boyut"):
        denetle(_dalm(tmp_path / "eksik.dalm", bozuk=True))
    with pytest.raises(ModelHatasi, match="desteklenmeyen"):
        denetle(_dalm(tmp_path / "x.dalm", "dil-modeli"))
    duz = tmp_path / "duz.dalm"
    duz.write_bytes(b"merhaba")
    with pytest.raises(ModelHatasi, match="değil"):
        denetle(duz)


def test_ekle_liste_sil(tmp_path: Path) -> None:
    tm = ToplulukModelleri(tmp_path / "topluluk")
    g = tm.gecici_dosya()
    _dalm(g)
    m = tm.ekle(g, "benim model.dalm", "https://ornek.org/m.dalm")
    assert m["id"].startswith("tpl-") and m["rol"] == "anlama" and tm.yol(m).exists() and not g.exists()
    assert [x["id"] for x in tm.liste()] == [m["id"]]
    kotu = tm.gecici_dosya()
    kotu.write_bytes(b"bozuk")
    with pytest.raises(ModelHatasi):
        tm.ekle(kotu, "kotu", "dosya")
    assert not kotu.exists()  # reddedilen dosya bırakılmaz
    g2 = tm.gecici_dosya()
    _dalm(g2)
    with pytest.raises(ModelHatasi, match="kod çalıştırabilir"):  # içerik ne olursa olsun asıl adı .pt
        tm.ekle(g2, "model.pt", "dosya")
    assert tm.sil(m["id"]) and tm.liste() == []


def _dal(tmp_path: Path) -> Any:
    from dal.arayuz.sunucu import _Dal

    return _Dal(
        Namespace(
            anlama_modeli="yok",
            soz_modeli="yok",
            soz_cihaz=None,
            bilgi="yok",
            gecici=False,
            hafiza=str(tmp_path / "h.jsonl"),
            konusmalar=str(tmp_path / "k"),
            belgeler=str(tmp_path / "b.sqlite"),
        )
    )


def test_sunucuda_topluluk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from dal import ayarlar
    from dal.tampon import egitime_uygun

    monkeypatch.setattr(
        ayarlar,
        "varsayilan_depolama",
        lambda: {k: str(tmp_path / "depo" / k) for k in ayarlar.DEPOLAMA_ANAHTARLARI},
    )
    dal = _dal(tmp_path)
    d = dal.topluluk_durum()
    assert d["modeller"] == [] and "doğrulayamıyoruz" in d["uyari"]["tr"]
    g = tmp_path / "gelen.dalm"
    _dalm(g)
    r = dal.topluluk_dosyadan(g, "gelen.dalm")
    assert r["tamam"] and Path(d["klasor"]).name == "topluluk"
    mid = r["model"]["id"]
    # sahte modeli yüklemek başarısız olur (gerçek ağırlık değil): Arboris açık kalır, hata söylenir
    s = dal.topluluk_sec("anlama", mid)
    assert not s["tamam"] and s["secili"]["anlama"] == mid and "anlama" not in s["etkin"]
    assert dal.soyle("47 çarpı 36")["metin"].startswith("47 × 36")
    # etiket: topluluk modeliyle anlaşılan cevap işaretlenir ve eğitim verisine giremez
    dal._topluluk_etkin = {"anlama": {"id": mid, "ad": "gelen"}}
    assert dal._topluluk_etiketi(Namespace(anlayan="topluluk:gelen", yazan="kalip")) == "gelen"
    assert dal._topluluk_etiketi(Namespace(anlayan="kurallar", yazan="kalip")) == ""
    assert not egitime_uygun({"metin": "x", "topluluk_modeli": "gelen"})
    assert dal.topluluk_sec("anlama", None)["secili"]["anlama"] is None
    assert dal.topluluk_sil(mid)["silindi"] is True
    # adresten: yalnızca https
    assert not dal.topluluk_al(None, "", "http://ornek.org/m.dalm")["tamam"]


def test_internet_bilgisi_paylasilir_ve_yeniden_sinanir(tmp_path: Path) -> None:
    from dal.core.store import BranchStore
    from dal.internet.bilgi import WebBilgisi
    from dal.internet.pybelge import Ornek, Tanim
    from dal.katki import ice_al, paket_oku, paket_olustur

    gonderen = WebBilgisi(tmp_path / "g.json")
    t = Tanim(
        "statistics.median",
        "statistics.median(data)",
        "https://docs.python.org/3.13/library/statistics.html",
        [Ornek("median([1, 3, 5])", "3", "3", True), Ornek("median([1, 3, 5, 7])", "4.0", "4.0", True)],
    )
    w = gonderen.ekle([t])[0]
    store = BranchStore(None)
    _, icerik = paket_olustur(store, None, [w["id"]], onay=True, web=gonderen.liste())
    p = paket_oku(icerik.encode())
    assert p["sayilar"]["internet"] == 1
    alan = WebBilgisi(tmp_path / "a.json")
    s = ice_al(BranchStore(None), tmp_path / "anlama", p, alan)
    assert s["internet"] == 1 and alan.bul("median")[0]["ad"] == "statistics.median"
    # biri sonucu değiştirirse: özet tutmaz, paket bütünüyle reddedilir
    bozuk = json.loads(icerik)
    bozuk["internet"][0]["ornekler"][0]["gorulen"] = "99"
    with pytest.raises(Exception, match="değiştirilmiş"):
        paket_oku(json.dumps(bozuk).encode())


def test_internet_bilgisi_tutmazsa_alinmaz(tmp_path: Path) -> None:
    from dal.internet.bilgi import WebBilgisi
    from dal.katki import _internet_sina

    yanlis = {
        "ad": "statistics.median",
        "imza": "statistics.median(data)",
        "adres": "x",
        "ornekler": [{"kod": "median([1, 3, 5])", "gorulen": "99"}],
    }
    assert not _internet_sina(yanlis).sinandi
    assert WebBilgisi(None).ekle([_internet_sina(yanlis)]) == []


def test_bilesen_secimleri_ve_kurulum_duzeni(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from dal import bilesenler

    assert bilesenler.torch_dizini("572.16")[0] == "cu128"
    assert bilesenler.torch_dizini("561.09")[0] == "cu126"
    assert bilesenler.torch_dizini("531.14")[0] == "cu118"
    assert bilesenler.torch_dizini("470.1")[0] == "cpu" and bilesenler.torch_dizini(None)[0] == "cpu"
    monkeypatch.setattr(
        bilesenler, "ekran_karti", lambda: {"ad": "RTX 3070 Ti", "surucu": "572.16", "bellek_mb": 8192}
    )
    monkeypatch.setattr(bilesenler, "torch_durumu", lambda py: {"var": False})
    liste = bilesenler.liste(None, lambda: {"calisiyor": False})
    eg = next(b for b in liste if b["ad"] == "egitim")
    assert eg["torch"] == "cu128" and eg["boyut"] == "~3 GB" and not eg["kurulu"]
    assert any("download.pytorch.org/whl/cu128" in y for y in eg["yerler"])
    # kurulum: tek seferde tek iş, günlük akar, hata sunucuyu düşürmez
    k = bilesenler.Kurulum()
    assert k.baslat("deneme", lambda k: k.komut([sys.executable, "-c", "print('merhaba')"]))
    for _ in range(100):
        if k.durum != "calisiyor":
            break
        import time

        time.sleep(0.05)
    assert k.durum == "bitti" and "merhaba" in k.gunluk
    assert k.baslat("bozuk", lambda k: k.komut([sys.executable, "-c", "raise SystemExit(3)"]))
    for _ in range(100):
        if k.durum != "calisiyor":
            break
        import time

        time.sleep(0.05)
    assert k.durum == "hata" and "çıkış kodu 3" in k.gunluk[-1]
