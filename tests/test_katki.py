from __future__ import annotations

import json
from pathlib import Path

import pytest

from dal import katki
from dal.core.branch import Branch, BranchKind, Provenance
from dal.core.lifecycle import State
from dal.dil.sohbet import Dal


def _ogret(d: Dal) -> None:
    for a, b in [(3, 4), (5, 6)]:
        bilgi = {"op": "⊕", "args": [a, b], "result": 2 * a + b}
        d.store.put(
            Branch.create("matematik/aritmetik", BranchKind.OLGU, bilgi, provenance=Provenance.KULLANICI)
        )
    d.store.put(
        Branch.create(
            "matematik/aritmetik",
            BranchKind.OLGU,
            {"op": "*", "args": [7, 8], "result": 56},
            provenance=Provenance.KULLANICI,
        )
    )
    d.store.put(
        Branch.create(
            "matematik/aritmetik",
            BranchKind.OLGU,
            {"op": "*", "args": [7, 9], "result": 64},
            provenance=Provenance.KULLANICI,
        )
    )


def test_gonder_ve_al(tmp_path: Path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    gonderen = Dal(tmp_path / "a" / "h.jsonl")
    _ogret(gonderen)
    gonderen.soyle(
        "Bir hesap işi istiyorum. 47 çarpı 36 kaç hesapla, 12 artı 30 kaç bul, "
        "bir de bana güzel bir şiir yaz."
    )
    gonderen.soyle("sil 3")
    gonderen.soyle("evet")
    a = katki.adaylar(gonderen.store, tmp_path / "a" / "anlama")
    assert len(a["dallar"]) == 4 and len(a["duzeltmeler"]) == 1  # hesaplanan rakam tabloları aday değil
    with pytest.raises(katki.KatkiHatasi):  # onaysız paket olmaz
        katki.paket_olustur(gonderen.store, tmp_path / "a" / "anlama", [a["dallar"][0]["id"]], onay=False)
    secilen = [x["id"] for x in a["dallar"]] + ["istek-0"]
    ad, icerik = katki.paket_olustur(
        gonderen.store, tmp_path / "a" / "anlama", secilen, onay=True, takma_ad="A"
    )
    assert ad.endswith(".txt") and "konusmalar" not in icerik
    p = json.loads(icerik)
    assert p["lisans"] == "CC0-1.0" and p["sayilar"] == {"dal": 4, "duzeltme": 1, "sinav": 0}

    alan = Dal(tmp_path / "b" / "h.jsonl")
    once = len(alan.store)
    r = katki.ice_al(alan.store, tmp_path / "b" / "anlama", katki.paket_oku(icerik.encode()))
    assert (
        r["dal"] == 4 and r["dogru"] == 1 and r["yanlis"] == 1 and r["sinanamaz"] == 2 and r["duzeltme"] == 1
    )
    gelen = [alan.store.get(i) for i in alan.store.ids() if alan.store.get(i).region.startswith("katki/")]
    assert len(gelen) == 4 and len(alan.store) == once + 4
    assert all(b.provenance is Provenance.PAKET for b in gelen)
    yanlis = next(b for b in gelen if b.knowledge.get("result") == 64)
    assert yanlis.state is State.YASAK
    # gelen katkı ana hesaplara karışmaz: 7 × 9 yine doğru hesaplanır
    assert alan.soyle("7 çarpı 9 kaç").metin.startswith("7 × 9 = 63")
    assert katki.katkilar(tmp_path / "b" / "anlama")[0]["gonderen"] == "A"
    g = katki.geri_al(alan.store, tmp_path / "b" / "anlama", r["id"])
    assert g["dal"] == 4 and all(alan.store.get(b.id).state is State.ARSIV for b in gelen)
    assert katki.katkilar(tmp_path / "b" / "anlama") == []


def test_bozuk_ve_izinsiz_paketler_reddedilir(tmp_path: Path):
    d = Dal(tmp_path / "h.jsonl")
    _ogret(d)
    ids = [x["id"] for x in katki.adaylar(d.store, None)["dallar"]]
    _, icerik = katki.paket_olustur(d.store, None, ids, onay=True)
    p = json.loads(icerik)
    for degistir in (
        lambda x: x.update(lisans="MIT"),
        lambda x: x.update(tur="baska"),
        lambda x: x["dallar"][0]["knowledge"].update(result=1),
        lambda x: x["dallar"].append({"kind": "virus", "knowledge": {}}),
    ):
        bozuk = json.loads(icerik)
        degistir(bozuk)
        with pytest.raises(katki.KatkiHatasi):
            katki.paket_oku(json.dumps(bozuk).encode())
    with pytest.raises(katki.KatkiHatasi):
        katki.paket_oku(b"\x00\x01 bu json degil")
    with pytest.raises(katki.KatkiHatasi):
        katki.paket_oku(b"x" * (katki.EN_BUYUK + 1))
    assert katki.paket_oku(icerik.encode())["ozet"] == p["ozet"]
