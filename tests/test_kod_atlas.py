"""P1: Python atlası ve kod açıklama. Atlas her test oturumunda bir kez, gerçek Python'da kurulur."""

from __future__ import annotations

from pathlib import Path

import pytest

from dal.kod import acikla
from dal.kod.atlas import Kavram, aciklama, katalog, kaydet, kesfet, yukle


@pytest.fixture(scope="module")
def atlas(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Kavram]:
    a = kesfet(katalog())
    yol = tmp_path_factory.mktemp("atlas") / "atlas.json"
    kaydet(a, yol)
    b = yukle(yol)
    assert b is not None and set(b) == set(a)
    acikla._ATLAS = b  # sohbet testleri de bunu kullansın (diske ~/.dal yazılmasın)
    return b


def test_katalog_dilden_gelir() -> None:
    adlar = {ad for ad, _, _ in katalog()}
    assert {"len", "sorted", "str.split", "list.sort", "dict.get", "+", "[]"} <= adlar
    assert not {"open", "eval", "exec", "input"} & adlar  # dışarıyla konuşan ya da kod çalıştıranlar yoklanmaz


def test_gozlemler(atlas: dict[str, Kavram]) -> None:
    sort = atlas["list.sort"]
    assert sort.degistirir and sort.hep_none and any(g.sonra == "[1, 2, 3]" for g in sort.ornekler)
    assert "IndexError" in atlas["list.pop"].hatalar and atlas["list.pop"].degistirir
    assert "ZeroDivisionError" in atlas["/"].hatalar
    assert {"IndexError", "KeyError"} <= set(atlas["[]"].hatalar)
    assert "ValueError" in atlas["str.index"].hatalar and "ValueError" not in atlas["str.find"].hatalar
    up = atlas["str.upper"]
    assert {"türü korur", "uzunluğu korur", "iki kez uygulamak bir kez uygulamakla aynı"} <= set(up.ozellikler)
    assert "iki kez uygulanınca başa döner" in atlas["str.swapcase"].ozellikler
    assert any("str.casefold" in o for o in atlas["str.lower"].ozellikler)
    assert not atlas["str.upper"].degistirir  # metinler değişmez
    assert ["str"] in atlas["len"].imzalar and ["int"] not in atlas["len"].imzalar
    m = aciklama(atlas["list.sort"])
    assert "Yerinde değiştirir" in m and "None" in m


def test_kod_aciklama(atlas: dict[str, Kavram]) -> None:
    k = acikla.kodu_acikla("x = [3, 1]\nx = x.sort()\nprint(x[0])\ny = len(5)\nz = ozel(1)\n", atlas)
    assert "`x` artık `None` olur" in k.metin
    assert any(h == "TypeError" and n == 3 for n, _, h in k.riskler)  # None[0]
    assert any(h == "TypeError" and n == 4 for n, _, h in k.riskler)  # len(5)
    assert "ozel(1)" in k.bilinmeyen and "tahmin etmeyeceğim" in k.metin
    k = acikla.kodu_acikla("def f(s):\n    return s.split(',')\n", atlas)
    assert not k.riskler  # split(',') boş ayraç değil: ValueError gözlenmemiş
    k = acikla.kodu_acikla("def f(l):\n    return sorted(l)[1]\n", atlas)
    assert {h for _, _, h in k.riskler} == {"IndexError"}  # sorted liste döndürür: KeyError olamaz


def test_p1_sinavi(atlas: dict[str, Kavram]) -> None:
    s = acikla.sinav(atlas)
    assert float(s["kapsama"]) >= 0.95 and float(s["risk_yakalama"]) >= 0.90


def test_sohbette_aciklama(atlas: dict[str, Kavram]) -> None:
    from dal.dil.anlayicilar import hazirla
    from dal.dil.sohbet import Dal

    d = Dal(None, anlayicilar=hazirla("yok")[0])
    assert d.soyle("list.sort ne yapar").metin.startswith("**`list.sort`**")
    assert "`str.split`" in d.soyle("split ne yapar").metin
    y = d.soyle("şunu açıkla:\ndef ikinci(liste):\n    return sorted(liste)[1]")
    assert "IndexError" in y.metin and "ayrıntılı açıkla" in y.metin  # kısa anlatım: riskler önde
    assert "Çalıştırıp denedim" in y.metin  # ne yaptığını kodu gerçekten çalıştırarak söyler
    y = d.soyle("ayrıntılı açıkla:\ndef ikinci(liste):\n    return sorted(liste)[1]")
    assert "satır satır" in y.metin
    y = d.soyle("açıkla:\nimport os\ndef sil(p):\n    os.remove(p)")
    assert "çalıştırmadım" in y.metin and "`os.remove(p)`" in y.metin  # tehlikeli kod çalıştırılmaz, uydurulmaz
    assert "fotosentez" in d.soyle("fotosentez nedir").metin  # bilgi sorusu kod sanılmaz
    assert d.soyle("12 artı 7 kaç").metin.startswith("12 + 7 = 19")


def test_kapsama(atlas: dict[str, Kavram], tmp_path: Path) -> None:
    import json

    from dal.kod.kapsama import olc

    kod = "import os\ndef f(x):\n    return len(x) + g(x)\ndef g(x):\n    return os.path.join(x, 'a')\n"
    (tmp_path / "parca-00000.jsonl").write_text(json.dumps({"metin": kod}) + "\n", encoding="utf-8")
    s = olc(tmp_path, atlas)
    assert s["cagri"] == 3 and s["oranlar"]["atlas"] == pytest.approx(1 / 3) and s["moduller"][0][0] == "os"
