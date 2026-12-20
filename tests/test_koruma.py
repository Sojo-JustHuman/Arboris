"""Koruma: hafıza açılışta yedeklenir; başka programların yazdığı satırlar silinmez, karantinaya ayrılır."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dal.core.branch import Branch
from dal.core.store import BranchStore, CorruptLogError


def _gunluk(p: Path) -> None:
    BranchStore(p)._fh.close()  # type: ignore[union-attr]  # yalnızca başlık


def test_yabanci_satirlar_karantinaya(tmp_path: Path) -> None:
    p = tmp_path / "hafiza.jsonl"
    _gunluk(p)
    yabanci = json.dumps({"tur": "python_uzman_kisayol", "name": "x"}) + "\n"
    with open(p, "a", encoding="utf-8") as f:
        f.write(yabanci * 3)
    s = BranchStore(p, yedekle=True)
    assert s.karantina == 3 and s.karantina_yolu is not None
    assert s.karantina_yolu.read_text(encoding="utf-8") == yabanci * 3
    assert "python_uzman_kisayol" not in p.read_text(encoding="utf-8")
    assert (tmp_path / "hafiza.jsonl.yedek1").exists()  # yedek, temizlikten önce alındı
    assert "python_uzman_kisayol" in (tmp_path / "hafiza.jsonl.yedek1").read_text(encoding="utf-8")
    s._fh.close()  # type: ignore[union-attr]
    assert BranchStore(p).karantina == 0  # ikinci açılışta temiz


def test_baska_programin_dosyasina_dokunulmaz(tmp_path: Path) -> None:
    p = tmp_path / "hafiza.jsonl"
    icerik = json.dumps({"tur": "x"}) + "\n"
    p.write_text(icerik, encoding="utf-8")
    with pytest.raises(CorruptLogError, match="dal günlüğü değil"):
        BranchStore(p)
    assert p.read_text(encoding="utf-8") == icerik
    assert not (tmp_path / "hafiza.jsonl.karantina.jsonl").exists()


def test_gercek_bozulma_gizlenmez(tmp_path: Path) -> None:
    p = tmp_path / "hafiza.jsonl"
    _gunluk(p)
    with open(p, "a", encoding="utf-8") as f:
        f.write("bu json değil\n" + json.dumps({"op": "put", "b": {}}) + "\n")
    with pytest.raises(CorruptLogError):
        BranchStore(p)


def test_yedek_dondurme(tmp_path: Path) -> None:
    p = tmp_path / "hafiza.jsonl"
    _gunluk(p)
    for i in range(5):
        s = BranchStore(p, yedekle=True)
        s.put(Branch.create("deneme", "olgu", {"op": "+", "args": [i, 1], "result": i + 1}))
        s.close()
    onceki = (tmp_path / "hafiza.jsonl.yedek2").read_bytes()
    for _ in range(4):  # hafıza değişmediyse aynı kopya eski yedeklerin yerini almaz
        BranchStore(p, yedekle=True).close()
    assert (tmp_path / "hafiza.jsonl.yedek3").read_bytes() == onceki
    beklenen = [f"hafiza.jsonl.yedek{i}" for i in (1, 2, 3)]
    assert sorted(x.name for x in tmp_path.glob("*.yedek*")) == beklenen
