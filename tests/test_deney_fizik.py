"""G1 fizik: kâşif yalnızca ölçüm tablosunu görür; ilişkisiz veride bir şey "bulmaz"; sayaç şişmez."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from dal.deney import fizik


def _senaryo(ad: str) -> fizik.Senaryo:
    return next(s for s in fizik.DUNYA + fizik.KOR if s.ad == ad)


def test_yasalar_bulunur_ve_yeni_olcumlerde_tutar() -> None:
    for ad, beklenen_degiskenler in (("dusme", {"h"}), ("devre", {"V", "R1", "R2"}), ("carpisma", {"m1", "m2", "v1", "v2"})):
        s = _senaryo(ad)
        y = fizik.kesfet(fizik.olcumler(s, 50, 11), s.hedef)
        assert y is not None and set(y.degiskenler) == beklenen_degiskenler, ad
        hata, _ = fizik.degerlendir(y, fizik.olcumler(s, 200, 12))
        assert hata < fizik.TOLERANS, ad
    s = _senaryo("dusme")
    y = fizik.kesfet(fizik.olcumler(s, 50, 11), s.hedef)
    assert y is not None and y.etkisiz == ["m"]  # düşme hızı kütleye bağlı değil


def test_iliskisiz_veride_yasa_uydurmaz() -> None:
    rng = np.random.default_rng(0)
    tablo = {"a": rng.uniform(1, 10, 50), "b": rng.uniform(1, 10, 50), "c": rng.uniform(1, 10, 50),
             "y": rng.uniform(1, 10, 50)}
    assert fizik.kesfet(tablo, "y") is None


def test_sayac_sismez(tmp_path: Path) -> None:
    import json

    sonuc = fizik.calistir(30, 50, 3, gunluk=lambda s: None, senaryolar=[_senaryo("devre")])
    yol = tmp_path / "yasalar.json"
    fizik.kaydet(sonuc, yol)
    fizik.kaydet(sonuc, yol)
    d = json.loads(yol.read_text(encoding="utf-8"))
    assert list(d) == ["devre"] and d["devre"]["dogrulanma"] == 2
