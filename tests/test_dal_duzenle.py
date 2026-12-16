"""Belgeden öğrenilenleri kullanıcının düzeltmesi: yeniden sınanır, yeniden öğrenmede kaybolmaz."""

from __future__ import annotations

from pathlib import Path

from dal.arayuz.dallar import grafik
from dal.bilgi.belgeler import Belgeler
from dal.core.store import BranchStore

METIN = ("Bir fotonun enerjisi E = h f ile verilir. Planck sabiti h = 6,626 × 10−34 J·s.\n\n"
         "Örnek: f = 5,0 × 1014 Hz için E = 3,31 × 10−19 J olur.\n\nMomentum p = m v ile tanımlanır.\n")


def _kur(tmp_path: Path) -> tuple[Belgeler, str]:
    b = Belgeler(tmp_path / "b.sqlite")
    r = b.ekle("foton.txt", METIN.encode(), "acik")
    b.ogren(r["id"])
    return b, r["id"]


def test_duzelt_sina_yeniden_ogrenmede_kalir_geri_al(tmp_path: Path) -> None:
    b, bid = _kur(tmp_path)
    p = next(o for o in b.ogrenilenler() if o["metin"].startswith("p ="))
    # yanlış yazım: açık hata, hiçbir şey değişmez
    r = b.duzenle(p["id"], "formul", "p = m v")
    assert not r["tamam"] and "çarpım için" in r["hata"]
    # düzeltilen formül kitabın aynı yerindeki örnekle sınanır
    e = next(o for o in b.ogrenilenler() if o["metin"].startswith("E ="))
    r = b.duzenle(e["id"], "formul", "E = 2*h*f")
    assert r["tamam"] and r["durum"] == "supheli" and r["kitaptan"] == e["metin"]
    r = b.duzenle(e["id"], "formul", "E = h*f")
    assert r["tamam"] and r["durum"] == "dogrulandi"
    # belge yeniden öğrenilince (tablo baştan dolar) düzeltme kalır; düzeltme paylaşılmaz
    b.ogren(bid)
    d = next(o for o in b.ogrenilenler() if o["id"] == e["id"])
    assert d["duzeltildi"] and d["metin"] == "E = h·f" and not d["paylasilir"]
    assert b.duzeltme_geri_al(e["id"])
    assert not next(o for o in b.ogrenilenler() if o["id"] == e["id"]).get("duzeltildi")


def test_sabite_cevir_ve_silinen_geri_gelmez(tmp_path: Path) -> None:
    b, bid = _kur(tmp_path)
    p = next(o for o in b.ogrenilenler() if o["metin"].startswith("p ="))
    r = b.duzenle(p["id"], "sabit", "c = 3 × 10^8 m/s")
    assert r["tamam"] and r["tur"] == "sabit"
    assert b.duzenle(p["id"], "sabit", "c hızdır")["tamam"] is False
    h = next(o for o in b.ogrenilenler() if o["tur"] == "sabit" and o["metin"].startswith("h ="))
    assert b.ogrenilen_sil(h["id"])
    b.ogren(bid)
    assert all(o["id"] != h["id"] for o in b.ogrenilenler())  # yeniden öğrenmede geri gelmez


def test_haritada_duzeltme_gorunur(tmp_path: Path) -> None:
    b, _ = _kur(tmp_path)
    e = next(o for o in b.ogrenilenler() if o["metin"].startswith("E ="))
    b.duzenle(e["id"], "formul", "E = h*f")
    g = grafik(BranchStore(), filtre="hepsi", ogrenilenler=b.ogrenilenler())
    d = next(x for x in g["dugumler"] if x["id"] == e["id"])
    assert d["duzeltildi"] and d["kitaptan"] == e["metin"] and "Bunu sen düzelttin" in d["anlam"]["cumle"]
    assert d["anlam"]["koken"].startswith("Senin düzeltmen")
