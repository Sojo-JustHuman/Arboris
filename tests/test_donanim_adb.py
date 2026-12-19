"""ADB taşıyıcısı: telefonu bulma, "neden göremiyorum" teşhisi ve gerçek alt süreçle okuma/yazma.

Telefon yerine, adb gibi cevap veren küçük bir sahte program kullanılır; böylece AdbTasiyici'nin gerçek
yolu (alt süreç, çıktı ayrıştırma, ayar okuma/yazma) telefon olmadan sınanır.
"""

from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

import pytest

from dal.donanim import tasiyici as tz
from dal.donanim.gercek import GercekCihaz
from dal.donanim.sema import semayla_kesfet
from dal.donanim.tasiyici import AdbTasiyici, adb_bul, adb_devices_coz, adb_teshis

SAHTE = '''#!{py}
import json, os, sys
a = sys.argv[1:]
durum = os.environ.get("SAHTE_DURUM", "device")
dosya = os.environ["SAHTE_DOSYA"]
try:
    st = json.load(open(dosya))
except Exception:
    st = {{"screen_brightness": 100, "auto_rotate": 1}}
if a[:1] == ["devices"]:
    print("* daemon not running; starting now at tcp:5037")
    print("List of devices attached")
    if durum != "yok":
        print("R58M1 " + durum + " usb:1-2 product:heroltexx model:SM_G930F device:herolte")
    print()
    sys.exit(0)
if a[:1] == ["-s"]:
    a = a[2:]
if a == ["shell", "echo", "1"]:
    print("1"); sys.exit(0)
if a[:3] == ["shell", "settings", "list"]:
    if a[3] == "system":
        for k, v in st.items():
            print(f"{{k}}={{v}}")
        print("ringtone=content://media/x")
    sys.exit(0)
if a[:3] == ["shell", "settings", "get"]:
    print(st.get(a[4], "null")); sys.exit(0)
if len(a) == 2 and a[1].startswith("settings get"):  # birkaç ayar tek çağrıda
    for p in a[1].split("; "):
        print(st.get(p.split()[3], "null"))
    sys.exit(0)
if a[:3] == ["shell", "settings", "put"]:
    st[a[4]] = int(a[5]); json.dump(st, open(dosya, "w")); sys.exit(0)
if a[:2] == ["shell", "dumpsys"]:
    print("Current Battery Service state:")
    print(f"  level: {{80 if st.get('screen_brightness', 0) < 200 else 70}}")
    sys.exit(0)
print("bilinmeyen komut: " + " ".join(a), file=sys.stderr); sys.exit(1)
'''


@pytest.fixture
def sahte_adb(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    yol = tmp_path / "adb"
    yol.write_text(SAHTE.format(py=sys.executable), encoding="utf-8")
    yol.chmod(yol.stat().st_mode | stat.S_IEXEC)
    if os.name == "nt":  # Windows "#!" satırını bilmez: aynı betiği bir .cmd çalıştırır
        betik, yol = yol, tmp_path / "adb.cmd"
        yol.write_text(f'@"{sys.executable}" "{betik}" %*\n', encoding="utf-8")
    monkeypatch.setenv("DAL_ADB", str(yol))
    monkeypatch.setenv("SAHTE_DOSYA", str(tmp_path / "durum.json"))
    return yol


def test_devices_ciktisi_gurultuye_dayanikli() -> None:
    cikti = ("* daemon not running; starting now at tcp:5037\r\n* daemon started successfully\r\n"
             "List of devices attached\r\n"
             "ce02 unauthorized usb:1-1 transport_id:2\r\n"
             "R58M1 device usb:1-2 product:heroltexx model:SM_G930F device:herolte\r\n\r\n")
    assert adb_devices_coz(cikti) == [("ce02", "unauthorized", "ce02"), ("R58M1", "device", "SM G930F")]


def test_adb_yolu_ortam_degiskeninden(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    yol = tmp_path / ("adb.exe" if os.name == "nt" else "adb")
    yol.write_text("x")
    monkeypatch.setenv("DAL_ADB", str(yol))
    assert adb_bul() == str(yol)


def test_adb_bilinen_klasorde_bulunur(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # PATH'te yok ama bilinen bir klasörde (ör. C:\platform-tools) var: yine bulunmalı
    monkeypatch.delenv("DAL_ADB", raising=False)
    monkeypatch.setattr(tz.shutil, "which", lambda _ad: None)
    yol = tmp_path / "platform-tools" / ("adb.exe" if os.name == "nt" else "adb")
    yol.parent.mkdir()
    yol.write_text("x")
    monkeypatch.setattr(tz, "adb_adaylari", lambda: [tmp_path / "yok" / "adb", yol])
    assert adb_bul() == str(yol)


def test_teshis_adb_yok(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("DAL_ADB", raising=False)
    monkeypatch.setattr(tz.shutil, "which", lambda _ad: None)
    monkeypatch.setattr(tz, "adb_adaylari", lambda: [tmp_path / "yok" / "adb"])
    te = adb_teshis()
    assert te["kod"] == "adb_yok" and te["aranan"]


def test_teshis_izin_onaylanmamis(sahte_adb: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SAHTE_DURUM", "unauthorized")
    te = adb_teshis()
    assert te["kod"] == "izin_yok"
    assert te["gorulen"] == [{"seri": "R58M1", "durum": "unauthorized", "model": "SM G930F"}]


def test_teshis_cihaz_gorunmuyor(sahte_adb: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SAHTE_DURUM", "yok")
    assert adb_teshis()["kod"] == "cihaz_yok"


def test_teshis_cevrimdisi(sahte_adb: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SAHTE_DURUM", "offline")
    assert adb_teshis()["kod"] == "cevrimdisi"


def test_telefon_bulunur_ve_salt_okur_kesif_hic_yazmaz(sahte_adb: Path) -> None:
    te = adb_teshis()
    assert te["kod"] == "tamam" and te["adb"] == str(sahte_adb)
    t = AdbTasiyici()
    (c,) = t.cihazlar()
    assert c.kimlik == "R58M1" and c.etiket == "SM G930F"
    t.baglan(c.kimlik)
    g = GercekCihaz(t, ad=c.kimlik, seviye="orta", mod="salt_okur")
    adlar = {k.ad for k in g.kanallar()}
    assert {"screen_brightness", "auto_rotate", "battery.level"} <= adlar
    assert "ringtone" not in adlar  # metin ayarına hiç dokunulmaz
    assert g.onerilenler() == ["screen_brightness"]  # yalnız bu cihazda var olan ve fişin bildiği
    assert g.oku("screen_brightness") == 100 and g.oku("battery.level") == 80
    r = semayla_kesfet(g, guven="salt_okur", izin=lambda k: g.izin_ver(k))
    assert r.testler == [] and g.gunluk() == []  # salt-okur: tek bir yazma yok


def test_baglanmak_kanal_basina_adb_cagrisi_yapmaz(sahte_adb: Path, tmp_path: Path,
                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    """Gerçek telefonda yüzlerce ayar var; her birini ayrı adb çağrısıyla okumak bağlanmayı dakikalarca
    sürdürüyordu. Bütün değerler tablo başına tek çağrıyla alınır."""
    st = {f"ayar_{i}": i % 2 for i in range(300)}
    (tmp_path / "durum.json").write_text(__import__("json").dumps(st), encoding="utf-8")
    t = AdbTasiyici()
    t.baglan("R58M1")
    g = GercekCihaz(t, ad="R58M1", seviye="orta", mod="salt_okur")
    once = t.cagri_sayisi
    degerler = {k.ad: g._guvenli_oku(k.ad) for k in g.kanallar()}
    assert len(degerler) == 301 and degerler["ayar_7"] == 1 and degerler["battery.level"] == 80
    assert t.cagri_sayisi - once <= 4


def test_yazdiktan_sonra_okuma_tazedir(sahte_adb: Path) -> None:
    t = AdbTasiyici()
    t.baglan("R58M1")
    g = GercekCihaz(t, ad="R58M1", seviye="orta", mod="serbest")
    assert g.oku("battery.level") == 80
    g.yaz("screen_brightness", 250)
    assert g.oku("screen_brightness") == 250 and g.oku("battery.level") == 70
    g.geri_yukle()
    assert g.oku("screen_brightness") == 100 and g.oku("battery.level") == 80


def test_ayni_kanali_yeniden_okumak_yeni_tur_baslatir(sahte_adb: Path, tmp_path: Path) -> None:
    """Gürültü ölçümü aynı kanalı arka arkaya okur: ikinci okuma eski görüntüden değil, cihazdan gelmeli."""
    t = AdbTasiyici()
    t.baglan("R58M1")
    g = GercekCihaz(t, ad="R58M1", seviye="sinirli", mod="salt_okur")
    assert g.oku("screen_brightness") == 100
    (tmp_path / "durum.json").write_text('{"screen_brightness": 42, "auto_rotate": 1}', encoding="utf-8")
    assert g.oku("screen_brightness") == 42


def test_bir_deneme_cihazi_iki_kereden_cok_okumaz(sahte_adb: Path) -> None:
    """Her tam okuma gerçek cihazda yaklaşık bir saniye; fazlası keşfi "takılmış" gösteriyordu."""
    from dal.donanim.tolerans import tolerans_kesfi

    t = AdbTasiyici()
    t.baglan("R58M1")
    g = GercekCihaz(t, ad="R58M1", seviye="orta", mod="serbest")
    k = {x.ad: x for x in g.kanallar()}
    taban = {a: g.oku(a) for a in ("screen_brightness", "auto_rotate")}
    g.yaz("auto_rotate", 1)  # yedek alınsın
    once = t.cagri_sayisi
    r = tolerans_kesfi(g, list(k), [k["screen_brightness"]], taban, duragan=set(k),
                       ayarlar=list(taban), butce=20)
    assert r.surme == 20 and (t.cagri_sayisi - once) / r.surme < 11  # 2 yazma + 2 tam okuma (4'er çağrı)


def test_kumanda_butun_telefonu_okumaz(sahte_adb: Path) -> None:
    t = AdbTasiyici()
    t.baglan("R58M1")
    g = GercekCihaz(t, ad="tel", seviye="sinirli", mod="dikkatli")
    g.kumanda("screen_brightness", 120, yan_adlar=[])  # ilk basış yedek de alır
    n = t.cagri_sayisi
    r = g.kumanda("screen_brightness", 60, yan_adlar=["auto_rotate"])
    assert r["deger"] == 60 and r["tuttu"] and r["yan"] == {} and r["ilk"] == 100
    assert t.cagri_sayisi - n == 3  # önce, yaz, sonra
    assert t.oku_az(["screen_brightness; reboot"]) is None  # ayar adı olmayan şey kabuğa gitmez
