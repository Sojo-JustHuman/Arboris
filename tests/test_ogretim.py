"""Örnekle öğretme: hesap makinesi örneklerden kurulur, adıyla hatırlanır, yeni örnekle genişletilir."""

from __future__ import annotations

from pathlib import Path

from dal.dil.sohbet import Dal
from dal.kod.cozucu import coz
from dal.kod.gorev import Gorev
from dal.kod.istek import _python, kod_istegi

HESAP = ("hesap makinesi şu demek: (3, +, 4) -> 7, (10, +, 5) -> 15, (9, -, 5) -> 4, (10, -, 3) -> 7, "
         "(6, *, 2) -> 12, (3, *, 5) -> 15")


def test_islem_isaretleri_okunur_ve_secerek_cozulur() -> None:
    k = kod_istegi("python'da yaz: (3, +, 4) -> 7, (10, +, 5) -> 15, (9, -, 5) -> 4, (10, -, 3) -> 7")
    assert k is not None and k.ornekler[0] == ((3, "+", 4), 7)
    dil, anlam = _python()
    c = coz(Gorev("h", "hesap", ("a", "islem", "b"), k.ornekler), dil, anlam)
    assert c.dogrulandi and c.aile == "seçerek" and c.deneme < 1000
    assert 'if (islem == "+"):' in c.kod and "return (a - b)" in c.kod
    # sayıyla kodlanmış işlem de: önce düz arama, olmazsa az değerli girdiye göre ayırma
    k2 = kod_istegi("python'da yaz: (3, 1, 4) -> 7, (10, 1, 5) -> 15, (9, 2, 5) -> 4, (10, 2, 3) -> 7")
    assert k2 is not None
    c2 = coz(Gorev("h2", "hesap", ("a", "islem", "b"), k2.ornekler), dil, anlam)
    assert c2.dogrulandi and "if (islem == 1):" in c2.kod


def test_tek_ornekli_dal_tahmin_edilmez() -> None:
    k = kod_istegi("python'da yaz: (3, +, 4) -> 7, (10, +, 5) -> 15, (6, *, 2) -> 12")
    assert k is not None
    dil, anlam = _python()
    c = coz(Gorev("h", "hesap", ("a", "islem", "b"), k.ornekler), dil, anlam)
    assert not c.bulundu and "Yarısını buldum" in c.aciklama and "islem = '*'`: **eksik**" in c.aciklama


def test_ogret_hatirla_genislet_ve_kalici(tmp_path: Path) -> None:
    yol = tmp_path / "h.jsonl"
    d = Dal(yol)
    assert "Bana örnekle öğretebilirsin" in d.soyle("bana hesap makinesi yap").metin
    y = d.soyle(HESAP).metin
    assert y.startswith("Öğrendim: “hesap makinesi”") and "def hesap_makinesi(a, islem, b):" in y
    y = d.soyle("bana hesap makinesi yap").metin
    assert "6 örneğinle öğrenmiştim" in y and "return (a * b)" in y
    # iki örnekle üs: daha basit bir program da uyar (a*b + a); uyarır, üçüncü örnekle düzelir
    y = d.soyle("hesap makinesi programına üs alma ekle: (2, ^, 3) -> 8, (3, ^, 2) -> 9").metin
    assert y.startswith("Genişlettim") and "Dikkat, az örnek" in y
    y = d.soyle("hesap makinesi programına üs alma ekle: (2, ^, 5) -> 32").metin
    assert "t = (t * a)" in y and "eski 8 örneğin hiçbiri bozulmadı" in y
    d.store.close()
    # yeniden açılınca: en son öğrendiği (eskileri arşivde)
    y = Dal(yol).soyle("hesap makinesini yaz").metin
    assert "9 örneğinle" in y and "t = (t * a)" in y
