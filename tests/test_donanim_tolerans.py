"""Toleranslı keşif: gerçek ama gürültülü etkiyi görür, olmayanı uydurmaz, emin olmadığına "belirsiz" der."""

from __future__ import annotations

from math import comb

import pytest

from dal.arayuz.dallar import anlam
from dal.core.store import BranchStore
from dal.donanim.dal import kesfet_ve_kaydet, onbilgi_bul
from dal.donanim.kanal import KanalBilgi
from dal.donanim.olcum_zor import olc_zor
from dal.donanim.sema import Hipotez, SemaSonucu, semayla_kesfet, tahmin
from dal.donanim.taklit import TaklitCihaz
from dal.donanim.taklit_zor import ZorCihaz, ZorEtki, ZorSensor, oda_cihazi
from dal.donanim.tolerans import ALFA, _bicim, gereken_deneme


def _cikis(n: int = 3, ust: int = 255) -> list[KanalBilgi]:
    return [KanalBilgi(f"p{i}", okunur=True, yazilir=True, alt=0, ust=ust) for i in range(1, n + 1)]


def _sabitler(r: SemaSonucu) -> set[str]:
    return {s for s, hs in r.sema.items() if len(hs) == 1 and hs[0].sabit()}


# --- sabit: "en altı okur" değil, "hep aynı değeri okur" ---

def test_sabit_orta_deger_de_olabilir() -> None:
    r = semayla_kesfet(ZorCihaz(_cikis(), [ZorSensor("pil", 57)]))
    assert _sabitler(r) == {"pil"} and r.aciklanamayan() == [] and r.etkiler() == []
    sb = KanalBilgi("pil", okunur=True, yazilir=False)
    assert tahmin(Hipotez(None, None), {}, sb, 57) == 57


def test_yazmadan_sabit_denmez() -> None:
    # salt-okurda tek gözlem "hiçbir şey onu değiştirmiyor" demeye yetmez
    r = semayla_kesfet(ZorCihaz(_cikis(), [ZorSensor("pil", 57)]), guven="salt_okur")
    assert r.belirsiz() == ["pil"] and r.etkiler() == [] and r.kanit_surmesi == 0


def test_surulmeyen_kanal_varken_sabit_denmez() -> None:
    r = semayla_kesfet(ZorCihaz(_cikis(), [ZorSensor("pil", 57)]), guven="dikkatli", izin=lambda k: k != "p2")
    assert r.belirsiz() == ["pil"]
    assert {h.kaynak for h in r.sema["pil"] if h.kaynak} == {"p2"}  # yalnızca sürülmeyen kanal şüpheli


def test_yuksek_esikli_etki_sabit_sanilmaz() -> None:
    # 200'den önce kıpırdamaz: küçük değerle sınayıp "sabit" demek yanlış olurdu
    c = ZorCihaz(_cikis(), [ZorSensor("s", 0, (ZorEtki("p2", "esik", 1000, 200),))])
    r = semayla_kesfet(c)
    assert {(k, s) for k, s, _ in r.etkiler()} == {("p2", "s")}


# --- ilişkiler ---

@pytest.mark.parametrize(("bicim", "genlik", "tur"), [
    ("olcekli", 300, "olcekli"), ("olcekli", -300, "olcekli"), ("esik", -80, "esik"),
    ("egri", 200, "artan"), ("egri", -200, "azalan"), ("tepe", 200, "degisiyor")])
def test_bicimler(bicim: str, genlik: int, tur: str) -> None:
    c = ZorCihaz(_cikis(), [ZorSensor("s", 400, (ZorEtki("p2", bicim, genlik, 100),))])
    r = semayla_kesfet(c)
    assert r.etkiler() == [("p2", "s", tur)]
    k = r.kanit("p2", "s")
    assert k is not None and k.sans <= ALFA
    assert k.esik == ((64, 128) if tur == "esik" else None)


def test_gurultulu_ve_kayan_sensorde_etki_gorulur() -> None:
    for davranis in ("gurultu", "kayma"):
        c = ZorCihaz(_cikis(), [ZorSensor("s", 400, (ZorEtki("p2", "olcekli", 90),), davranis, 8)], tohum=3)
        assert {(k, s) for k, s, _ in semayla_kesfet(c).etkiler()} == {("p2", "s")}


def test_bir_sensoru_iki_kanal_surebilir() -> None:
    etkiler = (ZorEtki("p1", "olcekli", 90), ZorEtki("p3", "olcekli", -60))
    c = ZorCihaz(_cikis(), [ZorSensor("s", 400, etkiler)])
    r = semayla_kesfet(c)
    assert {(k, s) for k, s, _ in r.etkiler()} == {("p1", "s"), ("p3", "s")} and r.belirsiz() == []


def test_olcekli_yalniz_ara_degerler_de_tutarsa() -> None:
    sv = [0, 64, 128, 191, 255]
    assert _bicim(sv, [0, 64, 128, 191, 255], 1, 0)[0] == "olcekli"
    # uçlar ve orta doğruda, hesaba katılmamış ara değer değil
    assert _bicim(sv, [0, 20, 128, 191, 255], 1, 0)[0] == "artan"
    assert _bicim(sv, [0, 5, 3, 6, 4], 1, 3)[0] == "degisiyor"  # gürültüden ayrılmıyor: yön bile söylenmez


# --- uydurmama ---

def test_gurultuye_gomulu_etki_belirsiz_kalir() -> None:
    for i in range(20):
        c = ZorCihaz(_cikis(), [ZorSensor("s", 400, (ZorEtki("p1", "olcekli", 3),), "gurultu", 8)], tohum=i)
        r = semayla_kesfet(c)
        assert r.etkiler() == [] and r.belirsiz() == ["s"] and r.oynayan == ["s"]


def test_deneme_sayisi_aday_sayisiyla_artar() -> None:
    for m in (1, 10, 1000, 10**6):
        n = gereken_deneme(m)
        assert m / comb(2 * n, n) <= ALFA
    assert gereken_deneme(1000) > gereken_deneme(1)


def test_tam_aralikta_sicrayan_sensor_birebir_semayi_kandirmaz() -> None:
    # 0 ile en üst değer arasında seyrek sıçrayan sensör "açık/kapalı" etkisine birebir benzer
    for i in range(250):
        ss = [ZorSensor(f"s{j}", 0, (), ("sicrama", "yanip_sonme")[(i + j) % 2], 1000,
                        5 + (i * 7 + j * 13) % 55) for j in range(4)]
        assert semayla_kesfet(ZorCihaz(_cikis(5, 1 if i % 2 else 255), ss, i)).etkiler() == []


def test_zor_cihaz_sinavi() -> None:
    t = olc_zor(50_000, 60)  # geliştirirken bakılmamış tohumlar
    assert t["yanlis"] == t["bicim_yanlis"] == t["sabit_yanlis"] == t["uydurma"] == 0
    assert t["dogru"] >= 0.9 * t["gercek"] and t["sabit_dogru"] == t["sabit"]


# --- geri alınabilirlik de kanıt ister ---

class _Takilan(ZorCihaz):
    def yaz(self, ad: str, deger: int) -> None:
        if ad == "p1" and self._durum["p1"] > 0:
            self.yazma += 1
            return
        super().yaz(ad, deger)


def test_yavas_kayan_sensor_kanallari_suclu_gostermez() -> None:
    c = ZorCihaz(_cikis(), [ZorSensor("kayan", 300, (), "kayma", 1),
                            ZorSensor("s", 0, (ZorEtki("p2", "olcekli", 255),))])
    r = semayla_kesfet(c)
    assert r.geri_alinamaz == [] and "kayan" in r.oynayan
    assert {(k, s) for k, s, _ in r.etkiler()} == {("p2", "s")}


def test_takilan_kanal_gurultuluyken_de_isaretlenir_ve_birakilir() -> None:
    for davranis in ("duragan", "gurultu", "kayma", "gezinme"):
        c = _Takilan(_cikis(), [ZorSensor("a", 300, (ZorEtki("p1", "olcekli", 100),), davranis, 6)], tohum=2)
        surulen = []
        asil = c.yaz

        def yaz(ad: str, deger: int, asil=asil, surulen=surulen) -> None:  # type: ignore[no-untyped-def]
            if ad == "p1" and deger > 0:
                surulen.append(deger)
            asil(ad, deger)

        c.yaz = yaz  # type: ignore[method-assign]
        r = semayla_kesfet(c)
        assert "p1" in r.geri_alinamaz and len(surulen) == 1  # ilk takılmada durdu


def test_kesif_zor_cihazi_geri_birakir_ve_butceyi_asmaz() -> None:
    c = oda_cihazi()
    r = semayla_kesfet(c, tolerans_butce=30)
    assert r.kanit_surmesi <= 30 and all(c.oku(f"p{i}") == 0 for i in range(1, 5))
    r0 = semayla_kesfet(oda_cihazi(), tolerans_butce=0)
    assert r0.etkiler() == [] and r0.kanit_surmesi == 0


def test_sakin_cihazda_kanit_adimi_calismaz() -> None:
    from dal.donanim.taklit import kutu_cihaz, ornek_cihaz

    for c in (ornek_cihaz(), kutu_cihaz("A"), kutu_cihaz("B")):
        r = semayla_kesfet(c)
        assert r.kanit_surmesi == 0 and set(r.etkiler()) == c.gercek_baglantilar()


def test_eksi_bir_okuyan_sensor_gurultu_sanilmaz() -> None:
    class Eksi(TaklitCihaz):
        def oku(self, ad: str) -> int:
            return -1 if ad == "s" else super().oku(ad)

    r = semayla_kesfet(Eksi([*_cikis(), KanalBilgi("s", okunur=True, yazilir=False, alt=-40, ust=100)], []))
    assert _sabitler(r) == {"s"} and r.oynayan == []


# --- dal olarak saklama ---

def test_kanit_dalda_ve_cumlede_gorunur() -> None:
    store = BranchStore()
    dallar = {b.knowledge["hedef"]: b for b in kesfet_ve_kaydet(oda_cihazi(), store, "oda")}
    assert set(dallar) == {"isik", "sicaklik", "akim"}  # kendiliğinden oynayanlar ve sabitler etki olmaz
    b = dallar["akim"]
    assert b.knowledge["kanit"]["deneme"] == b.evidence.exact and b.knowledge["kanit"]["esik"] == [64, 128]
    assert "boş denemenin hiçbirinde" in anlam(store, b, "tr")["cumle"]
    assert "none of the" in anlam(store, b, "en")["cumle"]


def test_toleransli_kart_onbilgi_olur_ve_curuttum_denmez() -> None:
    store = BranchStore()
    kesfet_ve_kaydet(oda_cihazi(), store, "oda")
    ob = onbilgi_bul(store, oda_cihazi())
    assert ob is not None and ob.guvenli == {"p1", "p2", "p3", "p4"}
    r = semayla_kesfet(oda_cihazi(), onbilgi=ob)
    assert {(k, s) for k, s, _ in r.etkiler()} == oda_cihazi().gercek_etkiler() and r.tutmadi == []
    # kaynağı sürülmezse: ne doğrulandı ne çürüdü
    r = semayla_kesfet(oda_cihazi(), onbilgi=ob, guven="dikkatli", izin=lambda k: k != "p1")
    assert "isik" not in r.tutmadi and ("p1", "isik", "olcekli") in r.onbilgiden()
