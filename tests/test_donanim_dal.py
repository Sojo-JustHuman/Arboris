"""Keşfedilen donanım etkileri kanıtlı dal olur: haritaya, canlı akışa ve kanıt sistemine girer."""

from __future__ import annotations

from pathlib import Path

from dal.arayuz.dallar import anlam, etiket, grafik, kategori
from dal.core.branch import BranchKind, Provenance
from dal.core.store import BranchStore
from dal.donanim.dal import etki_dali, kesfet_ve_kaydet
from dal.donanim.taklit import ornek_cihaz


def test_etki_dali_bicimi() -> None:
    b = etki_dali("deneme kutusu", "p1", "s1", "ikili", 3, (63, 0, 255))
    assert b.kind is BranchKind.KALIP and b.provenance is Provenance.KESFEDILDI
    assert b.region == "donanim/deneme-kutusu"  # bölge adı güvenli hâle getirilir
    assert b.knowledge["tur"] == "donanim_etki" and b.knowledge["kaynak"] == "p1"
    assert b.evidence.exact == 3
    assert etiket(b) == "p1 → s1 (açık/kapalı)"
    assert kategori(b) == ("Donanımda keşfettikleri", "deneme kutusu")


def test_kaydet_dallari_depoya_ve_canli_akisa_yazar() -> None:
    store = BranchStore()
    bas = store.akis_basi()
    dallar = kesfet_ve_kaydet(ornek_cihaz(), store, "örnek cihaz")
    assert len(dallar) == 3
    ciftler = {(b.knowledge["kaynak"], b.knowledge["hedef"], b.knowledge["iliski"]) for b in dallar}
    assert ciftler == ornek_cihaz().gercek_baglantilar()  # kaynak, hedef, tür doğru
    assert all(b.evidence.exact >= 2 for b in dallar)  # en az durgun hâl + bir test doğruladı
    assert len(store.akis_sonra(bas)) == 4  # 3 etki + cihazın kimlik kartı; canlı panelde oluşurken görünür


def test_ikinci_kez_eklenmez() -> None:
    store = BranchStore()
    kesfet_ve_kaydet(ornek_cihaz(), store, "örnek cihaz")
    bas = store.akis_basi()
    kesfet_ve_kaydet(ornek_cihaz(), store, "örnek cihaz")  # aynı cihaz, aynı bilgi
    assert store.akis_sonra(bas) == []  # yeni dal yok, akış tetiklenmez


def test_haritada_iki_dilde_gorunur() -> None:
    store = BranchStore()
    kesfet_ve_kaydet(ornek_cihaz(), store, "örnek cihaz")
    for dil, kat in (("tr", "Donanımda keşfettikleri"), ("en", "Discovered in hardware")):
        g = grafik(store, filtre="hepsi", dil=dil)
        ns = [x for x in g["dugumler"] if x["grup"] == "örnek cihaz"]
        assert len(ns) == 4 and all(x["kategori"] == kat for x in ns)  # 3 etki + kimlik kartı
        assert set(ns[0]["anlam"]) >= {"baslik", "cumle", "koken", "durum", "guven", "bag"}


def test_anlam_deneyerek_buldugunu_soyler() -> None:
    store = BranchStore()
    b = kesfet_ve_kaydet(ornek_cihaz(), store, "örnek cihaz")[0]
    assert "Deneyerek buldu" in anlam(store, b, "tr")["cumle"]
    assert "deneyerek buldu" in anlam(store, b, "tr")["koken"]
    assert "Found by experiment" in anlam(store, b, "en")["cumle"]


def test_sayfa_ve_sunucu_baglantisi() -> None:
    kok = Path(__file__).resolve().parents[1]
    sayfa = (kok / "src/dal/arayuz/sayfa.html").read_text(encoding="utf-8")
    assert 'id="donanim-dugme"' in sayfa and 'id="donanim"' in sayfa and "/donanim-kesfet" in sayfa
    assert "function donCiz" in sayfa and 'class="don-iz"' in sayfa
    assert 'id="da-dene"' not in sayfa and "/donanim-dene" not in sayfa  # kaldırıldı
    sunucu = (kok / "src/dal/arayuz/sunucu.py").read_text(encoding="utf-8")
    assert "def donanim_kesfet" in sunucu and '"/donanim-kesfet"' in sunucu
    assert "def donanim_dene" not in sunucu  # "keşif dene" düğmesiyle birlikte kaldırıldı
