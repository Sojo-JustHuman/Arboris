"""Belgeden öğrenme: formül ve sabit çıkarma, kitabın örnekleriyle sınama, paylaşılabilirlik."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from dal.bilgi.belgeler import Belgeler
from dal.bilgi.ogren import _ifadeye, atamalar, birim_coz, cikar, guzel

KITAP = """6. Fotonlar

Bir fotonun enerjisi E = h f ile verilir. Burada Planck sabiti h = 6,626 × 10−34 J·s ve f frekanstır.

Örnek 6.1: Frekansı f = 5,0 × 1014 Hz olan bir fotonun enerjisi nedir?

Çözüm: E = 6,626 × 10−34 J·s × 5,0 × 1014 Hz, yani E = 3,31 × 10−19 J olur.

Kinetik enerji K = ½mv² şeklindedir. m = 2 kg ve v = 3 m/s için K = 9 J bulunur.

Momentum p = m v ile tanımlanır.

Yanlış okunmuş bir formül: P = m v^2 ise; m = 2 kg, v = 3 m/s için P = 6 kg m/s.

Birimi tutmayan: F = m v, m = 2 kg, v = 3 m/s, F = 6 N.

The de Broglie wavelength is λ = h/p, where p is momentum. For p = 1.0e-24 kg m/s we get λ = 6.6e-10 m.
"""


def test_birimler_ve_sayilar() -> None:
    assert birim_coz("J·s") == (1.0, (1, 2, -1, 0, 0))
    assert birim_coz("m/s²") == (1.0, (0, 1, -2, 0, 0))
    olcek, boyut = birim_coz("keV")  # type: ignore[misc]
    assert boyut == (1, 2, -2, 0, 0) and abs(olcek - 1.602176634e-16) < 1e-25
    assert birim_coz("olan") is None
    d = {x.sembol: x for x in atamalar("h = 6,626 × 10−34 J·s ve f = 5,0 × 1014 Hz olan, n = 3 tane")}
    assert d["h"].si == pytest.approx(6.626e-34) and d["h"].metin == "h = 6,626 × 10−34 J·s"
    assert d["f"].si == pytest.approx(5e14)  # PDF'te üst simge kaybolmuş "× 1014"
    assert d["n"].boyut == (0, 0, 0, 0, 0)


def test_formul_yazimlari() -> None:
    assert _ifadeye("hf") == "h * f"
    assert _ifadeye("½mv²") == "( 1 / 2 ) * m * v ** 2"
    assert _ifadeye("√(2 g h)") == "sqrt ( 2 * g * h )"
    assert _ifadeye("k q1 q2 / r^2") == "k * q1 * q2 / r ** 2"
    assert _ifadeye("bir sayının karesi") is None
    assert guzel("( 1 / 2 ) * m * v ** 2") == "(1/2)·m·v²"


def test_kitabin_ornegiyle_sinama() -> None:
    from dal.bilgi.belgeler import paragraflar

    sonuc = {o.metin: o for o in cikar(enumerate(paragraflar(KITAP), 1))}
    assert sonuc["E = h·f"].durum == "dogrulandi"
    ornek = sonuc["E = h·f"].veri["ornek"]
    assert ornek["arboris_hesabi"] == pytest.approx(3.313e-19) and ornek["birim_tutuyor"] is True
    assert set(ornek["degerler"]) == {"h", "f"}
    assert sonuc["K = (1/2)·m·v²"].durum == "dogrulandi"
    assert sonuc["λ = h/p"].durum == "dogrulandi"  # İngilizce metin, h başka paragraftan (sabit)
    assert sonuc["p = m·v"].durum == "sinanmadi"  # yakında örnek yok
    assert sonuc["P = m·v²"].durum == "supheli"  # örnekle tutmadı
    assert sonuc["F = m·v"].durum == "supheli" and sonuc["F = m·v"].veri["ornek"]["birim_tutuyor"] is False
    sabitler = [o for o in sonuc.values() if o.tur == "sabit"]
    assert [s.veri["sembol"] for s in sabitler] == ["h"]


def test_kutuphane_kaynak_turu_ve_paylasim(tmp_path: Path) -> None:
    b = Belgeler(tmp_path / "b.sqlite")
    r = b.ekle("foton.txt", KITAP.encode(), "yasal")
    ozet = b.ogren(r["id"])
    assert ozet["dogrulandi"] == 3 and ozet["supheli"] == 2 and ozet["sabit"] == 1
    og = {o["metin"]: o for o in b.ogrenilenler()}
    assert og["E = h·f"]["paylasilir"] and not og["p = m·v"]["paylasilir"]  # yalnızca doğrulananlar
    r2 = b.ekle("baska.txt", KITAP.replace("6. Fotonlar", "Kopya").encode())  # kaynak belirtilmedi
    b.ogren(r2["id"])
    assert not any(o["paylasilir"] for o in b.ogrenilenler() if o["belge"] == r2["id"])
    assert b.ogrenilen_sil(og["F = m·v"]["id"])
    b.sil(r["id"])
    assert all(o["belge"] != r["id"] for o in b.ogrenilenler())


def test_eski_kutuphane_yukseltilir(tmp_path: Path) -> None:
    yol = tmp_path / "eski.sqlite"
    db = sqlite3.connect(yol)
    db.executescript("""CREATE TABLE belge(id TEXT PRIMARY KEY, ad TEXT, tur TEXT, boyut INTEGER,
                        paragraf INTEGER,
                        sozcuk INTEGER, eklendi REAL);
                        INSERT INTO belge VALUES ('belge-x', 'eski.txt', '.txt', 1, 0, 0, 0);""")
    db.commit()
    db.close()
    b = Belgeler(yol)
    assert b.liste()[0]["kaynak_turu"] == "bilinmiyor" and b.ogrenilmemisler() == ["belge-x"]


def test_sohbette_belgeden_formulle_cevap(tmp_path: Path) -> None:
    from dal.dil.sohbet import Dal

    b = Belgeler(tmp_path / "b.sqlite")
    r = b.ekle("foton.txt", KITAP.encode(), "acik")
    b.ogren(r["id"])
    d = Dal(None, belgeler=b)
    y = d.soyle("fotonun enerjisi nasıl hesaplanır").metin
    assert "E = h·f" in y and "f: frekans" in y and "Planck sabiti" in y and "f = …" in y
    y = d.soyle("frekansı 5 × 10^14 Hz olan fotonun enerjisi kaç").metin
    assert y.startswith("Enerji ≈ 3,31 × 10⁻¹⁹ J") and "f = 5 × 10^14 Hz (senin verdiğin)" in y
    assert "belgedeki sabit" in y and "doğrulamıştım" in y
    assert "doğrulayamadım" in d.soyle("momentum nasıl hesaplanır").metin  # doğrulanmamış formülle hesap yok
    y = d.soyle("what is the de broglie wavelength for p = 2e-24 kg m/s").metin
    assert y.startswith("Wavelength ≈ 3.31 × 10⁻¹⁰ m")
    assert d.soyle("47 çarpı 36 kaç").metin.startswith("47 × 36 = 1.692")  # sıradan hesap etkilenmez
