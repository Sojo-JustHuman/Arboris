"""Ondalıklı sayılar ve gerçek bölme: "2.5" okunur (kesilmez), "/" keşifte bulunur, ortalama öğrenilir."""

from __future__ import annotations

from pathlib import Path

from dal.dil.sohbet import Dal
from dal.kod.diller import python
from dal.kod.istek import coz_istek, kod_istegi, okunamayan_degerler
from dal.kod.kesif import kesfet, yorumla
from dal.kod.ogretim import ornekleri_oku

ORT = "ortalama şu demek: [2, 4] -> 3.0, [10, 20, 30] -> 20.0, [1, 2, 3, 4] -> 2.5"


def test_ondalik_okunur_kesilmez() -> None:
    assert ornekleri_oku(ORT) == [(([2, 4],), 3.0), (([10, 20, 30],), 20.0), (([1, 2, 3, 4],), 2.5)]
    # sonuçlardan biri ondalıklıysa tam sayılar da ondalıklı sayılır (3 → 3.0); Türkçe virgül de olur
    assert ornekleri_oku("o şu demek: [2, 4] -> 3, [1, 2] -> 1,5") == [(([2, 4],), 3.0), (([1, 2],), 1.5)]
    assert ornekleri_oku("o şu demek: [1.5, 2] -> 3.5, [2, 2] -> 4") == [(([1.5, 2],), 3.5), (([2, 2],), 4.0)]
    # iki girdili örnekler, listeler, sürüm numaraları ve virgülsüz yazılmış örnek dizileri karışmaz
    k = kod_istegi("python 3.12 ile yaz: 3 -> 9,5 -> 25, 2 -> 4")
    assert k is not None and k.ornekler == (((3,), 9), ((5,), 25), ((2,), 4))
    assert okunamayan_degerler("python'da yaz: (3,8) -> 11, (10, 4) -> 14, [4,5] -> 9") == []
    assert okunamayan_degerler("python'da yaz: [a, b] -> 3, [2, 2] -> 4") == ["[a, b] -> 3"]


def test_gercek_bolme_kesifte_bulunur_eski_kimlikler_degismez() -> None:
    d = python()
    r = kesfet(d)
    assert r.anlamlar["E15"] == "bol" and d.eylemler["E15"].sablon == "({0} / {1})"
    # sonradan eklenen kavram eski kimlikleri kaydırmaz: öğrenilmiş programlar aynı kalır
    assert r.anlamlar["E7"] == "bol_tam" and r.anlamlar["E2"] == "dondur" and r.anlamlar["E11"] == "topla"
    assert yorumla([["D", ("B", ("sayi", 7), ("sayi", 2))]], {"D": "dondur", "B": "bol"})[1] == "3.5"
    assert yorumla([["D", ("B", ("sayi", 7), ("sayi", 0))]], {"D": "dondur", "B": "bol"})[2] is True
    assert yorumla([["D", ("B", ("sayi", 2.5), ("sayi", 1))]], {"D": "dondur", "B": "topla"})[1] == "3.5"
    assert yorumla([["D", ("B", ("sayi", 2.5), ("sayi", 1))]], {"D": "dondur", "B": "kalan"})[2] is True


def test_ortalama_ornekten_bulunur() -> None:
    k = kod_istegi("python'da yaz: [2, 4] -> 3, [10, 20, 30] -> 20, [1, 2, 3, 4] -> 2.5")
    assert k is not None
    c = coz_istek(k.ornekler)
    assert c.bulundu and c.dogrulandi and "/ len(x)" in c.kod and "ortalamayı verir" in c.aciklama
    y = coz_istek(kod_istegi("python'da yaz: 7 -> 3.5, 3 -> 1.5, 10 -> 5.0").ornekler)
    assert y.dogrulandi and "(x / 2)" in y.kod


def test_sohbette_ortalama_ogrenilir(tmp_path: Path, kurulu_atlas: Path) -> None:
    d = Dal(tmp_path / "h.jsonl")
    y = d.soyle(ORT).metin
    assert "Öğrendim" in y and "sum(x) / len(x)" in y
    assert "sum(x) / len(x)" in d.soyle("bana ortalama yap").metin


def test_okunamayan_deger_soylenir(tmp_path: Path) -> None:
    d = Dal(tmp_path / "h.jsonl")
    y = d.soyle("toplam şu demek: [a, b] -> 3, [1, 2] -> 3").metin
    assert "okuyamadım" in y and "öğrenmedim" in y


def test_ayni_ornekle_genisletildi_denmez(tmp_path: Path) -> None:
    d = Dal(tmp_path / "h.jsonl")
    d.soyle("ikiyle çarp şu demek: 3 -> 6, 5 -> 10, 7 -> 14")
    y = d.soyle("ikiyle çarp programına ekle: 3 -> 6").metin
    assert "zaten vardı" in y and "Genişlettim" not in y


def test_programdan_sonra_yanlis_duzeltmedir(tmp_path: Path, kurulu_atlas: Path) -> None:
    d = Dal(tmp_path / "h.jsonl")
    d.soyle("ortalama şu demek: [2, 4] -> 3, [10, 20, 30] -> 20, [1, 3] -> 2")  # tam sayılarla: // bulunur
    y = d.soyle("yanlış, [1, 2, 3, 4] -> 2.5").metin
    assert "Haklısın" in y and "için 2 (sen 2.5 dedin)" in y and "sum(x) / len(x)" in y
    assert "sum(x) / len(x)" in d.soyle("bana ortalama yap").metin  # düzeltilmiş hâli kalıcı
    # örneksiz itiraz: örnek ister, sonraki mesajdaki örnek düzeltme sayılır
    assert "örnekle söyler misin" in d.soyle("yanlış").metin
    assert "zaten senin dediğini veriyor" in d.soyle("[1, 2] -> 1.5").metin


def test_adsiz_program_duzeltilir_ve_hesap_karismaz(tmp_path: Path) -> None:
    d = Dal(tmp_path / "h.jsonl")
    assert "(x + x)" in d.soyle("python'da yaz: 2 -> 4, 3 -> 6, 5 -> 10").metin
    y = d.soyle("yanlış, 3 -> 9").metin
    assert "`3` için 6 (sen 9 dedin)" in y and "Eski örneğimi (3 -> 6)" in y
    assert "Emin değilim" in y and "yeniden kurdum" not in y  # 2->4, 3->9, 5->10: uyan program rastlantı
    y2 = d.soyle("yanlış, 5 -> 25").metin
    assert "(x * x)" in y2 and "yeniden kurdum" in y2
    # program dışında "yanlış" eskisi gibi hesap düzeltmesidir
    d.soyle("5 kere 4 kaç")
    assert "yeniden kurdum" not in d.soyle("yanlış, 21 olmalı").metin
