"""Güvenlik katmanı: önce oku, sürmeden önce izin, geri alınabildiğini gör; cihaz başına güven ayarı."""

from __future__ import annotations

from dal.core.store import BranchStore
from dal.donanim.dal import kesfet_ve_kaydet
from dal.donanim.sema import semayla_kesfet
from dal.donanim.taklit import mandal_cihaz, ornek_cihaz


def test_serbest_geri_alinamazi_isaretler_ama_bulur() -> None:
    r = semayla_kesfet(mandal_cihaz())  # serbest
    assert ("pm", "sm", "ikili") in r.etkiler()  # etkiyi yine bulur
    assert r.geri_alinamaz == ["pm"]  # ama geri alamadığını fark eder
    assert ("p1", "s1", "ikili") in r.etkiler() and "p1" not in r.geri_alinamaz


def test_dikkatli_izinsiz_kanali_surmez() -> None:
    sorulan = []

    def izin(k: str) -> bool:
        sorulan.append(k)
        return k == "p1"  # yalnızca p1'e izin ver

    r = semayla_kesfet(mandal_cihaz(), guven="dikkatli", izin=izin)
    assert set(sorulan) == {"p1", "pm"}  # her yazılır kanal için izin soruldu
    assert r.izin_yok == ["pm"] and "sm" in r.belirsiz()  # sürülmeyenin sensörü belirsiz kalır
    assert r.etkiler() == [("p1", "s1", "ikili")]


def test_dikkatli_izin_yoksa_hic_surmez() -> None:
    r = semayla_kesfet(ornek_cihaz(), guven="dikkatli")  # izin callback'i yok: soracak kimse yok
    assert r.testler == [] and r.etkiler() == []
    assert set(r.izin_yok) == {"p1", "p2", "p3"}


def test_salt_okur_hic_yazmaz() -> None:
    c = ornek_cihaz()
    r = semayla_kesfet(c, guven="salt_okur")
    assert r.testler == [] and r.etkiler() == []
    assert c.oku("s1") == 0  # cihaza dokunulmadı


def test_geri_alinabilir_kanal_isaretlenmez() -> None:
    r = semayla_kesfet(ornek_cihaz())  # hepsi geri alınabilir
    assert r.geri_alinamaz == []


def test_kaydedilen_dalda_geri_alinamaz_isareti() -> None:
    store = BranchStore()
    dallar = kesfet_ve_kaydet(mandal_cihaz(), store, "mandal kutusu")
    isaret = {b.knowledge["kaynak"]: b.knowledge["geri_alinamaz"] for b in dallar}
    assert isaret == {"p1": False, "pm": True}
