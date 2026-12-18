"""Gerçek cihaz yolu: taşıyıcı (fiş) + güvenlik zarfı. Telefon olmadan, taklit taşıyıcıyla sınanır.

Burada "başkasının cihazı gitmesin" sözünü tutan kuralların hepsi denetlenir: erişim seviyeleri, yazma
modları, can damarına dokunmama, yedek/geri yükleme, kopan bağlantı, yarıda çökme kurtarma.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from dal.donanim.gercek import (
    GercekCihaz,
    yarim_is_var_mi,
    yedekten_geri_yukle,
)
from dal.donanim.kanal import KanalBilgi
from dal.donanim.sema import semayla_kesfet
from dal.donanim.taklit import GizliBaglanti, TaklitCihaz
from dal.donanim.tasiyici import AdbTasiyici, TaklitTasiyici, TasiyiciHatasi

SEV = {"sinirli": ["ayar1", "ayar2", "baglanti"], "orta": ["olcum1", "olcum2"]}


def _tasiyici() -> TaklitTasiyici:
    kanallar = [KanalBilgi("ayar1", okunur=True, yazilir=True, alt=0, ust=1),
                KanalBilgi("ayar2", okunur=True, yazilir=True, alt=0, ust=255),
                KanalBilgi("baglanti", okunur=True, yazilir=True, alt=0, ust=1),
                KanalBilgi("olcum1", okunur=True, yazilir=False, alt=0, ust=1),
                KanalBilgi("olcum2", okunur=True, yazilir=False, alt=0, ust=255)]
    bag = [GizliBaglanti("olcum1", "ayar1", "ikili"), GizliBaglanti("olcum2", "ayar2", "oranli")]
    t = TaklitTasiyici(TaklitCihaz(kanallar, bag), seviye_kanallari=SEV, yasam_hatti="baglanti")
    t.baglan("taklit-1")
    return t


def _cihaz(seviye: str = "orta", mod: str = "salt_okur", yol: Path | None = None) -> GercekCihaz:
    return GercekCihaz(_tasiyici(), ad="taklit-1", seviye=seviye, mod=mod, yedek_yolu=yol)


def test_seviye_hangi_kanallari_acar() -> None:
    assert {k.ad for k in _cihaz("sinirli").kanallar()} == {"ayar1", "ayar2", "baglanti"}
    assert {k.ad for k in _cihaz("orta").kanallar()} == {"ayar1", "ayar2", "baglanti", "olcum1", "olcum2"}


def test_salt_okur_hic_yazmaz() -> None:
    g = _cihaz(mod="salt_okur")
    r = semayla_kesfet(g, guven=g.mod, izin=lambda k: g.izin_ver(k))
    assert r.testler == [] and g.gunluk() == []  # tek bir yazma bile yok
    assert r.etkiler() == []  # yazmadan etki çözülemez


def test_dikkatli_yalnizca_onaylananlari_surer() -> None:
    g = _cihaz(mod="dikkatli")
    onay = {"ayar1"}
    r = semayla_kesfet(g, guven=g.mod, izin=lambda k: g.izin_ver(k, onay))
    assert ("ayar1", "olcum1", "ikili") in r.etkiler()
    assert "olcum2" in r.belirsiz()  # ayar2 sürülmedi: onun sensörü belirsiz
    yazilan = {y["kanal"] for y in g.gunluk() if not y["korundu"]}
    assert yazilan <= {"ayar1"}  # yalnızca onaylanan kanala yazıldı


def test_serbest_can_damarina_dokunmaz() -> None:
    g = _cihaz(mod="serbest")
    r = semayla_kesfet(g, guven=g.mod, izin=lambda k: g.izin_ver(k), ayarlar_arasi=True)
    assert "baglanti" in r.tutmayan and "baglanti" in r.surulmeyen  # sürdüm sanmadı
    assert set(r.etkiler()) == {("ayar1", "olcum1", "ikili"), ("ayar2", "olcum2", "oranli")}
    assert not g.baglanti_koptu_mu()  # bağlantı kopmadı
    korunan = [y for y in g.gunluk() if y["korundu"]]
    assert korunan and all(y["kanal"] == "baglanti" for y in korunan)  # can damarı hep korundu
    assert all(y["kanal"] != "baglanti" or y["korundu"] for y in g.gunluk())  # hiç yazılmadı


def test_izin_ver_can_damarini_her_modda_reddeder() -> None:
    g = _cihaz(mod="serbest")
    assert g.izin_ver("baglanti") is False
    assert "baglanti" not in g.surulebilenler()


def test_yedek_al_ve_geri_yukle(tmp_path: Path) -> None:
    yol = tmp_path / "y.json"
    g = _cihaz(mod="serbest", yol=yol)
    g.yaz("ayar1", 1)
    g.yaz("ayar2", 200)
    assert g.degisenler()  # yedeğe göre değişti
    geri = g.geri_yukle()
    assert set(geri) == {"ayar1", "ayar2"} and g.degisenler() == {}  # her şey yerinde
    assert yol.exists()  # yedek dosyası yazıldı


def test_kesif_sonrasi_her_sey_yerine_doner() -> None:
    g = _cihaz(mod="serbest")
    semayla_kesfet(g, guven=g.mod, izin=lambda k: g.izin_ver(k))
    assert g.degisenler() == {}  # keşif kendi yazdıklarını geri aldı


def test_kopan_baglanti_yakalanir() -> None:
    t = _tasiyici()
    g = GercekCihaz(t, ad="taklit-1", seviye="orta", mod="serbest")
    t.kopar()
    with pytest.raises(TasiyiciHatasi):
        semayla_kesfet(g, guven=g.mod, izin=lambda k: g.izin_ver(k))
    assert g.baglanti_koptu_mu()


def test_temiz_kapanis_yarim_is_birakmaz(tmp_path: Path) -> None:
    yol = tmp_path / "y.json"
    g = _cihaz(mod="serbest", yol=yol)
    g.yaz("ayar1", 1)
    assert yarim_is_var_mi(yol)  # yazdı, henüz kapatmadı: açık
    g.geri_yukle()
    g.temiz_kapat()
    assert yarim_is_var_mi(yol) is None  # temiz kapandı: yarım iş yok


def test_cokme_sonrasi_yarim_is_geri_yuklenir(tmp_path: Path) -> None:
    yol = tmp_path / "y.json"
    g = _cihaz(mod="serbest", yol=yol)
    g.yaz("ayar1", 1)
    g.yaz("ayar2", 200)  # temiz_kapat yok: çökmeyi taklit
    yarim = yarim_is_var_mi(yol)
    assert yarim and yarim["acik"] is True
    yeni_tasiyici = _tasiyici()  # yeniden bağlanma
    geri = yedekten_geri_yukle(yeni_tasiyici, yarim)
    assert set(geri) >= {"ayar1", "ayar2"}
    assert yeni_tasiyici.oku("ayar1") == 0 and yeni_tasiyici.oku("ayar2") == 0  # eski hâline döndü


def test_geri_yukleme_sensore_yazmaya_calismaz(tmp_path: Path) -> None:
    yol = tmp_path / "y.json"
    g = _cihaz(mod="serbest", yol=yol)
    g.yaz("ayar1", 1)
    veri = json.loads(yol.read_text(encoding="utf-8"))
    # sensör yedekte ama yazılabilir değil
    assert "olcum1" in veri["degerler"] and "olcum1" not in veri["yazilabilir"]
    geri = yedekten_geri_yukle(_tasiyici(), veri)
    assert "olcum1" not in geri and "olcum2" not in geri  # sensöre geri yazma denenmez


def test_adb_cihaz_listesi_cozumlenir(monkeypatch: pytest.MonkeyPatch) -> None:
    cikti = ("List of devices attached\n"
             "R58M1234  device usb:1 product:dream model:SM_G930F device:dreamlte\n"
             "emulator-5554 offline\n")
    t = AdbTasiyici()
    monkeypatch.setattr(t, "_calistir", lambda *a: cikti)
    cihazlar = t.cihazlar()
    assert len(cihazlar) == 1  # yalnızca "device" olan; "offline" sayılmaz
    assert cihazlar[0].kimlik == "R58M1234" and "SM G930F" in cihazlar[0].etiket


def test_onerilen_kanallar_fisten_gelir_ama_izin_vermez() -> None:
    from dal.donanim.kanal import KanalBilgi
    from dal.donanim.taklit_zor import ZorCihaz, ZorSensor

    c = ZorCihaz([KanalBilgi(f"p{i}", okunur=True, yazilir=True, alt=0, ust=9) for i in (1, 2, 3)],
                 [ZorSensor("s", 5)])
    t = TaklitTasiyici(c, yasam_hatti="p3", hafif=("p1", "p3", "s", "yok"))
    t.baglan("taklit-1")
    g = GercekCihaz(t, mod="dikkatli")
    assert g.onerilenler() == ["p1"]  # can damarı, sensör ve olmayan kanal önerilmez
    assert not g.izin_ver("p1")  # öneri izin değildir: kullanıcı seçmeden sürülmez
