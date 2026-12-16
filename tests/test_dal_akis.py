"""Canlı dal akışı: yeni dal oluşunca akışa düşer, var olanın güncellenmesi ve açılıştaki yükleme düşmez."""

from __future__ import annotations

from pathlib import Path

from dal import Branch, BranchStore
from dal.dil.sohbet import Dal


def fact(a: int, b: int, op: str = "+") -> Branch:
    return Branch.create("matematik/aritmetik", "olgu", {"op": op, "args": [a, b], "result": a + b})


def test_akis_yeni_dalda_artar_guncellemede_artmaz(tmp_path: Path) -> None:
    s = BranchStore(tmp_path / "d.dallog")
    bas = s.akis_basi()
    b = s.put(fact(5, 8))
    assert s.akis_basi() == bas + 1
    olaylar = s.akis_sonra(bas)
    assert len(olaylar) == 1 and olaylar[0][1] == b.id
    # aynı dalın yeni sürümü (güncelleme) akışa düşmez
    s.put(fact(5, 8))
    assert s.akis_basi() == bas + 1
    # ikinci farklı dal düşer; akis_sonra yalnızca verilen sıradan sonrasını verir
    c = s.put(fact(2, 9))
    assert [i for _, i in s.akis_sonra(bas + 1)] == [c.id]
    assert s.akis_sonra(s.akis_basi()) == []


def test_acilista_yukleme_akisa_dusmez(tmp_path: Path) -> None:
    yol = tmp_path / "d.dallog"
    s0 = BranchStore(yol)
    s0.put(fact(1, 1))
    s0.put(fact(2, 2))
    # yeni süreçte günlük yeniden okununca (replay) akış boş başlamalı: _replay put değil _index kullanır
    s2 = BranchStore(yol)
    assert len(s2) == 2 and s2.akis_basi() == 0 and s2.akis_sonra(0) == []


def test_sunucu_dal_akis_bicimi() -> None:
    d = Dal(None)
    bas = d.store.akis_basi()
    d.soyle("128 artı 56 kaç")  # gerçekten hesaplanıp yazılan bir olgu dalı
    from dal.arayuz.dallar import etiket, kategori

    yeni = []
    for _, bid in d.store.akis_sonra(bas):
        b = d.store.get(bid)
        yeni.append({"etiket": etiket(b), "kategori": kategori(b)[0]})
    assert any("184" in y["etiket"] and y["kategori"] == "Hesapladığı sonuçlar" for y in yeni)


def test_sayfada_panel_var() -> None:
    s = (Path(__file__).resolve().parents[1] / "src/dal/arayuz/sayfa.html").read_text(encoding="utf-8")
    assert 'id="dal-akis"' in s and "function daYokla" in s and "/dal-akis" in s
