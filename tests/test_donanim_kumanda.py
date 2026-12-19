"""Kumanda: keşifte çalıştığı görülen parçalar düğme olur; basınca yazar, doğrular, öyle bırakır."""

from __future__ import annotations

from pathlib import Path

import pytest

from dal.core.store import BranchStore
from dal.donanim.dal import kaydet, kumanda_kanallari
from dal.donanim.gercek import ErisimHatasi, GercekCihaz, yarim_is_var_mi
from dal.donanim.kanal import KanalBilgi
from dal.donanim.sema import semayla_kesfet
from dal.donanim.taklit_zor import KanalEtkisi, ZorCihaz, ZorSensor
from dal.donanim.tasiyici import TaklitTasiyici

BAS = {"isik": 40, "dugme": 0, "es": 70, "hat": 5}


def _kur(yol: Path | None = None, mod: str = "dikkatli", sinif: type[ZorCihaz] = ZorCihaz,
         capraz: tuple[KanalEtkisi, ...] = ()) -> tuple[ZorCihaz, GercekCihaz]:
    kanallar = [KanalBilgi(ad, okunur=True, yazilir=True, alt=0, ust=1 if ad == "dugme" else 100)
                for ad in BAS]
    c = sinif(kanallar, [], 1, capraz, BAS)
    t = TaklitTasiyici(c, yasam_hatti="hat")
    t.baglan("taklit-1")
    return c, GercekCihaz(t, ad="alet", mod=mod, yedek_yolu=yol)


def _kesfet(g: GercekCihaz, store: BranchStore, izinli: set[str]) -> None:
    r = semayla_kesfet(g, guven=g.mod, izin=lambda k: g.izin_ver(k, izinli), ayarlar_arasi=True)
    kaydet(g, store, g.ad, r)
    g.temiz_kapat()


def test_yalniz_denenip_calisanlar_dugme_olur() -> None:
    class Reddeden(ZorCihaz):
        def yaz(self, ad: str, deger: int) -> None:
            if ad != "es":
                super().yaz(ad, deger)

    _, g = _kur(sinif=Reddeden)
    store = BranchStore()
    assert kumanda_kanallari(store, "alet", g.kanallar()) == []  # denemeden düğme yok
    _kesfet(g, store, {"dugme", "isik", "es"})
    k = {x["ad"]: x["bicim"] for x in kumanda_kanallari(store, "alet", g.kanallar())}
    assert k == {"isik": "ayar", "dugme": "anahtar"}  # yazmayı almayan "es" ve can damarı yok
    assert kumanda_kanallari(store, "başka alet", g.kanallar()) == []


def test_basilan_deger_kalir_ve_geri_yukle_onu_bozmaz(tmp_path: Path) -> None:
    yol = tmp_path / "y.json"
    c, g = _kur(yol, capraz=(KanalEtkisi("isik", "es", "kalici", 20, 60),))
    r = g.kumanda("isik", 999)  # aralığa kısılır
    assert (r["deger"], r["tuttu"], r["ilk"], r["yan"]) == (100, True, 40, {"es": 20})
    assert yarim_is_var_mi(yol) is None  # bilerek yapılan değişiklik "yarım iş" değildir
    assert g.degisenler() == {} and g.geri_yukle() == []
    assert c._durum["isik"] == 100 and g.kumanda("isik", 40)["ilk"] == 40


def test_salt_okur_ve_can_damari_surulmez() -> None:
    c, g = _kur(mod="salt_okur")
    with pytest.raises(ErisimHatasi):
        g.kumanda("isik", 1)
    g.mod = "serbest"
    with pytest.raises(ErisimHatasi):
        g.kumanda("hat", 1)
    assert c.yazma == 0


def test_cihaz_kabul_etmezse_oldu_denmez() -> None:
    class Sagir(ZorCihaz):
        def yaz(self, ad: str, deger: int) -> None:
            pass

    _, g = _kur(sinif=Sagir)
    r = g.kumanda("isik", 90)
    assert r["tuttu"] is False and r["deger"] == 40


def test_yarim_isin_yedegi_kumandayla_kaybolmaz(tmp_path: Path) -> None:
    yol = tmp_path / "y.json"
    c, g = _kur(yol)
    g.yaz("es", 3)  # keşif ortasında çöktü: yedek açık kaldı
    g2 = GercekCihaz(g.tasiyici, ad="alet", mod="dikkatli", yedek_yolu=yol)
    g2.kumanda("isik", 90)
    yarim = yarim_is_var_mi(yol)
    assert yarim is not None and yarim["degerler"]["es"] == 70  # type: ignore[index]
    assert g2.geri_yukle() == ["es"] and c._durum["es"] == 70 and c._durum["isik"] == 90


def test_ayni_baglantida_ikinci_kesif_yine_kurtarilabilir(tmp_path: Path) -> None:
    yol = tmp_path / "y.json"
    _, g = _kur(yol)
    g.yaz("isik", 41)
    g.temiz_kapat()
    g.yaz("isik", 42)
    assert yarim_is_var_mi(yol) is not None


def test_kendiliginden_degisen_sensor_yerinde_degil_sayilmaz() -> None:
    c = ZorCihaz([KanalBilgi("isik", okunur=True, yazilir=True, alt=0, ust=100)],
                 [ZorSensor("sayac", 300, (), "gurultu", 5)], 1, (), {"isik": 40})
    t = TaklitTasiyici(c)
    t.baglan("taklit-1")
    g = GercekCihaz(t, mod="dikkatli")
    for v in (50, 60, 70):
        assert g.kumanda("isik", v)["yan"] == {}  # sensörün oynaması düğmeye bağlanmaz
    assert g.yerinde_olmayanlar() == {}


def test_kesif_istenince_durur_ve_cihaz_yerinde_kalir() -> None:
    for n in range(0, 40, 3):
        c, g = _kur(capraz=(KanalEtkisi("isik", "es", "kalici", 20, 60),))
        kalan = iter(range(n))
        r = semayla_kesfet(g, guven="serbest", izin=g.izin_ver, ayarlar_arasi=True,
                           devam=lambda k=kalan: next(k, None) is not None)  # type: ignore[misc]
        assert len(r.testler) + r.kanit_surmesi <= n and c._durum == BAS
        assert {(k, s) for k, s, _ in r.etkiler()} <= {("isik", "es")}


def test_yarida_durunca_sabit_denmez() -> None:
    sonuclar = set()
    for n in range(0, 18):  # keşif başta 5 boş yazma da yapar
        c = ZorCihaz([KanalBilgi("p1", okunur=True, yazilir=True, alt=0, ust=100)],
                     [ZorSensor("pil", 57)], 1, (), {"p1": 0})
        durdu = []

        def devam(c: ZorCihaz = c, n: int = n, durdu: list[int] = durdu) -> bool:
            if c.yazma >= n:
                durdu.append(1)
            return not durdu

        r = semayla_kesfet(c, devam=devam)
        assert ("pil" in r.belirsiz()) is bool(durdu)
        sonuclar.add(bool(durdu))
    assert sonuclar == {True, False}  # iki durum da gerçekten sınandı
