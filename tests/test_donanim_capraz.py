"""Kanalların birbirini etkilediği cihazlar: etki görülür, uydurulmaz ve cihaz bulunduğu hâlde bırakılır."""

from __future__ import annotations

import pytest

from dal.donanim.kanal import KanalBilgi
from dal.donanim.olcum_zor import olc_capraz
from dal.donanim.sema import SemaSonucu, semayla_kesfet
from dal.donanim.taklit_zor import KanalEtkisi, ZorCihaz, ZorEtki, ZorSensor


def _kanallar(n: int = 3) -> list[KanalBilgi]:
    return [KanalBilgi(f"p{i}", okunur=True, yazilir=True, alt=0, ust=100) for i in range(1, n + 1)]


BASLANGIC = {"p1": 10, "p2": 50, "p3": 70}


def _ciftler(r: SemaSonucu) -> set[tuple[str, str]]:
    return {(k, s) for k, s, _ in r.etkiler()}


@pytest.mark.parametrize("tur", ["canli", "kalici"])
def test_kanalin_kanala_etkisi_bulunur_ve_yerine_konur(tur: str) -> None:
    c = ZorCihaz(_kanallar(), [], 1, (KanalEtkisi("p1", "p3", tur, 20, 40),), BASLANGIC)
    r = semayla_kesfet(c, ayarlar_arasi=True)
    assert _ciftler(r) == {("p1", "p3")} and r.geri_alinamaz == []
    assert c._durum == BASLANGIC  # kalıcı değişen öbür kanal da eski değerinde
    kanit = r.kanit("p1", "p3")
    assert kanit is not None and kanit.once == 70


def test_kendi_yankisi_etki_sayilmaz() -> None:
    r = semayla_kesfet(ZorCihaz(_kanallar(), [], 1, (), BASLANGIC), ayarlar_arasi=True)
    assert r.etkiler() == [] and r.belirsiz() == []


def test_salt_okur_hic_yazmaz() -> None:
    c = ZorCihaz(_kanallar(), [ZorSensor("s", 300)], 1, (), BASLANGIC)
    semayla_kesfet(c, guven="salt_okur", ayarlar_arasi=True)
    assert c.yazma == 0


def test_dikkatli_modda_izinsiz_kanal_surulmez_ama_bozduysak_duzeltilir() -> None:
    class Izleyen(ZorCihaz):
        yazilan: set[tuple[str, int]]

        def yaz(self, ad: str, deger: int) -> None:
            self.__dict__.setdefault("yazilan", set()).add((ad, deger))
            super().yaz(ad, deger)

    c = Izleyen(_kanallar(), [], 1, (KanalEtkisi("p1", "p3", "kalici", 20, 40),), BASLANGIC)
    r = semayla_kesfet(c, guven="dikkatli", izin=lambda k: k == "p1", ayarlar_arasi=True)
    assert ("p1", "p3") in _ciftler(r) and c._durum == BASLANGIC
    assert {y for y in c.yazilan if y[0] != "p1"} == {("p3", 70)}  # yalnızca asıl değeri geri kondu


def test_yazmayi_kabul_etmeyen_kanal_surdum_sayilmaz() -> None:
    class Reddeden(ZorCihaz):
        def yaz(self, ad: str, deger: int) -> None:
            if ad != "p2":
                super().yaz(ad, deger)

    c = Reddeden(_kanallar(), [ZorSensor("s", 300, (ZorEtki("p2", "olcekli", 100),))], 1, (), BASLANGIC)
    r = semayla_kesfet(c, ayarlar_arasi=True)
    assert r.tutmayan == ["p2"] and "p2" in r.surulmeyen
    assert "s" in r.belirsiz() and r.geri_alinamaz == []  # "sabit" denmedi


def test_kendiliginden_oynayan_kanal_surulmez_ve_kimse_suclanmaz() -> None:
    class Oynayan(ZorCihaz):
        n = 0

        def oku(self, ad: str) -> int:
            if ad == "p2":
                self.n += 1
                return 50 + self.n // 7
            return super().oku(ad)

    c = Oynayan(_kanallar(), [], 1, (KanalEtkisi("p1", "p3", "kalici", 20, 40),), BASLANGIC)
    r = semayla_kesfet(c, ayarlar_arasi=True)
    assert _ciftler(r) == {("p1", "p3")} and r.geri_alinamaz == []
    assert "p2" in r.oynayan and (c._durum["p1"], c._durum["p3"]) == (10, 70)


def test_deneme_sirasinda_hata_olsa_da_surulen_kanal_geri_konur() -> None:
    class Kopan(ZorCihaz):
        def oku(self, ad: str) -> int:
            if ad == "s" and self._durum["p1"] != 10:
                raise RuntimeError("okunamadı")
            return super().oku(ad)

    c = Kopan(_kanallar(1), [ZorSensor("s", 300)], 1, (), {"p1": 10})
    with pytest.raises(RuntimeError):
        semayla_kesfet(c)
    assert c._durum == {"p1": 10}


def test_dar_butcede_bulunan_aday_kanitlanir() -> None:
    # çok kanal, az sürme: tarama bütçeyi yiyip bitirmez, göze çarpan etki yine kanıtlanır
    c = ZorCihaz(_kanallar(40), [], 1, (KanalEtkisi("p1", "p3", "canli", 20, 40),),
                 {f"p{i}": 10 for i in range(1, 41)})
    r = semayla_kesfet(c, ayarlar_arasi=True, tolerans_butce=60)
    assert _ciftler(r) == {("p1", "p3")} and r.kanit_surmesi <= 60 and not r.ayarlar_tarandi


def test_rastgele_turden_cihazlar_sinavi() -> None:
    t = olc_capraz(50000, 60, ayarlar_arasi=True, tolerans_butce=1500)
    assert t["yanlis"] == t["uydurma"] == t["geri_birakmadi"] == 0
    assert t["kanal_dogru"] >= 0.97 * t["kanal_gercek"] and t["sensor_dogru"] >= 0.9 * t["sensor_gercek"]
