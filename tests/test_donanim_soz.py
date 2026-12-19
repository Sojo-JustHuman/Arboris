"""Cihazı konuşarak yönetmek: açık söz yapılır, belirsiz söz sorulur, anlaşılmayan söz cihaza dokunmaz."""

from __future__ import annotations

import json
from argparse import Namespace
from pathlib import Path

import pytest

from dal.arayuz.sunucu import _Dal
from dal.donanim.kart import SahteKart
from dal.donanim.soz import DonanimSozu, Parca, Red, Soru, coz

KOK = Path(__file__).resolve().parents[1]
KART = [
    Parca("led", 0, 255, "dugme", ("Lamba", "Lamp"), ("isik",)),
    Parca("motor", 0, 1, "dugme", ("Motor", "Motor"), ("akim",)),
    Parca("servo", 0, 180, "dugme", ("Servo açısı", "Servo angle"), ("aci",)),
    Parca("isitici", 0, 1, "dugme", ("Isıtıcı", "Heater"), ("sicaklik",)),
    Parca("sicaklik", 0, 1023, "sensor", ("Sıcaklık sensörü", "Temperature sensor")),
    Parca("isik", 0, 1023, "sensor", ("Işık sensörü", "Light sensor")),
]
TELEFON = [
    Parca("screen_brightness", 0, 255, "dugme", ("Ekran parlaklığı", "Screen brightness")),
    Parca("screen_brightness_mode", 0, 1, "dugme", ("Otomatik parlaklık", "Automatic brightness")),
    Parca("sound_effects_enabled", 0, 1, "denenmedi", ("Dokunma sesi", "Touch sounds")),
]


def _kisa(metin: str, parcalar: list[Parca] = KART) -> object:
    r = coz(metin, parcalar)
    if isinstance(r, list):
        return [(i.parca.ad, i.is_, i.deger if i.oran is None else i.oran) for i in r]
    return None if r is None else type(r)


@pytest.mark.parametrize(("metin", "beklenen"), [
    ("lambayı aç", [("led", "ac", None)]), ("IŞIĞI AÇ", [("led", "ac", None)]),
    ("isigi ac", [("led", "ac", None)]),
    ("lambayı kapatır mısın", [("led", "kapat", None)]), ("lambayı biraz kıs", [("led", "azalt", 0.1)]),
    ("lambayı yüz elliye getir", [("led", "koy", 150)]), ("lambayı %50 yap", [("led", "koy", 0.5)]),
    ("lambayı 20 artır", [("led", "artir", 20)]), ("lambayı en düşüğe getir", [("led", "koy", 0.0)]),
    ("servoyu 120 dereceye getir", [("servo", "koy", 120)]),
    ("lambayı aç ve motoru durdur", [("led", "ac", None), ("motor", "kapat", None)]),
    ("lambayı ve motoru kapat", [("led", "kapat", None), ("motor", "kapat", None)]),
    ("sıcaklık kaç", [("sicaklik", "oku", None)]), ("motor çalışıyor mu", [("motor", "oku", None)]),
    ("turn off the lamp", [("led", "kapat", None)]), ("set the lamp to 100", [("led", "koy", 100)]),
])
def test_acik_soz_anlasilir(metin: str, beklenen: object) -> None:
    assert _kisa(metin) == beklenen


@pytest.mark.parametrize("metin", [
    "lambayı açma", "lambayı sakın açma", "5 dakika sonra lambayı kapat", "lambayı 5 dakika aç",
    "eski lambayı aç",
    "hava karanlık olursa lambayı aç", "lambayı açma ama motoru durdur", "lambayı kapatmazsan aç",
    "lambayı -5 artır",
    "lambayı 0,5 yap", "lambayı 2 3 yap", "lambayı açınca motoru durdur", "lambayı aç, sonra kapat",
    "lamba ışığı açar", "ışık sensörünü 5 yap", "don't turn on the lamp", "lambayı aç lambayı kapat"])
def test_tam_anlasilmayan_soz_yapilmaz(metin: str) -> None:
    assert _kisa(metin) is Red


@pytest.mark.parametrize("metin", ["kapat", "hepsini kapat", "servoyu aç", "motoru artır", "sıcaklığı artır"])
def test_belirsiz_soz_sorulur(metin: str) -> None:
    assert _kisa(metin) is Soru


def test_telefonda_benzer_adlar() -> None:
    assert _kisa("parlaklığı kıs", TELEFON) == [("screen_brightness", "azalt", 0.2)]
    assert _kisa("otomatik parlaklığı kapat", TELEFON) == [("screen_brightness_mode", "kapat", None)]
    assert _kisa("parlaklığı kapat", TELEFON) is Red  # iki parça uyuyor: tahmin edilmez
    assert _kisa("dokunma sesini kapat", TELEFON) is Red  # keşifte denenmemiş parça


def test_siradan_sohbet_cihaza_gitmez() -> None:
    n = 0
    for f in (KOK / "veri/degerlendirme").glob("el_yazisi*.jsonl"):
        for s in f.read_text(encoding="utf-8").splitlines():
            if s.startswith("{"):
                metin = str(json.loads(s)["metin"])
                n += 1
                assert coz(metin, KART) is None and coz(metin, TELEFON) is None, metin
    assert n > 200
    for metin in ("motor nedir", "lamba nasıl çalışır", "motor kapağı nasıl açılır",
                  "lamba ile ilgili bir yazı yap",
                  "evet", "yap", "geri al", "başla"):
        assert coz(metin, KART) is None, metin


class _Cihaz:
    def __init__(self) -> None:
        self.d = {"led": 40, "motor": 0, "servo": 90, "isitici": 0, "sicaklik": 220, "isik": 230}
        self.yazilan: list[tuple[str, int]] = []
        self.an = 0.0
        self.s = DonanimSozu(self.d.get, self.sur, lambda: self.an)

    def sur(self, ad: str, v: int) -> dict[str, object]:
        self.d[ad] = v
        self.yazilan.append((ad, v))
        return {"tamam": True, "tuttu": True, "istenen": v, "deger": v, "olculen": {}, "yan": {}}

    def de(self, metin: str, yazilir: bool = True) -> str | None:
        return self.s.yanitla(metin, KART, yazilir)[0]


def test_konusma_surer() -> None:
    c = _Cihaz()
    c.de("lambayı kıs")
    assert c.d["led"] == 0 and c.yazilan == [("led", 0)]
    c.de("lambayı aç")
    assert c.d["led"] == 40  # en son açıkkenki değer
    assert "zaten açık" in str(c.de("lambayı aç"))
    c.de("lambayı 100 yap")
    c.de("biraz artır")
    assert c.d["led"] == 126
    c.de("biraz daha")
    assert c.d["led"] == 152
    c.de("geri al")
    assert c.d["led"] == 126
    n = len(c.yazilan)
    assert "0–255" in str(c.de("lambayı 300 yap")) and "ters yöne" in str(c.de("lambayı 200'e indir"))
    assert len(c.yazilan) == n
    assert "dokunmadım" in str(c.de("hayır")) and len(c.yazilan) == n


def test_telefon_gibi_olmayan_parcalar() -> None:
    """Aralık 0'dan başlamak zorunda değil: iki yöne dönen motor, 10–30 arası ısıtıcı, 5/6 anahtar."""
    d = {"m": -100, "i": 20, "r": 6, "f": 0}
    parcalar = [Parca("m", -255, 255, "dugme", ("Motor", "Motor")),
                Parca("i", 10, 30, "dugme", ("Isıtıcı", "Heater")),
                Parca("r", 5, 6, "dugme", ("Röle", "Relay")), Parca("f", 0, 255, "dugme", ("Fan", "Fan"))]

    def sur(ad: str, v: int) -> dict[str, object]:
        d[ad] = v
        return {"tamam": True, "tuttu": True, "istenen": v, "deger": v, "olculen": {}, "yan": {}}

    s = DonanimSozu(d.get, sur)

    def de(metin: str) -> str:
        return str(s.yanitla(metin, parcalar, True)[0])

    de("motoru kıs")
    assert d["m"] == -49  # yavaşladı, yönü değişmedi
    de("motoru kıs")
    assert d["m"] == 0
    de("motoru çalıştır")
    assert d["m"] == -49  # en son döndüğü gibi
    de("motoru durdur")
    assert d["m"] == 0  # -255 (tam hız geri) değil
    de("motoru -100 yap")
    assert d["m"] == -100 and "olmaz" in de("fanı -5 yap") and "kaç olsun" in de("motoru yarıya getir")
    assert "ne kadar açayım" in de("fanı çalıştır") and d["f"] == 0  # sormadan sonuna kadar açmaz
    de("80")
    assert d["f"] == 80
    assert "kaç olsun" in de("ısıtıcıyı kapat") and d["i"] == 20  # 10 "kapalı" demek değil
    de("röleyi kapat")
    assert d["r"] == 5


def test_soru_ve_cevap() -> None:
    c = _Cihaz()
    assert "Isıtıcı: açayım mı" in str(c.de("sıcaklığı artır")) and not c.yazilan
    c.de("evet")
    assert c.yazilan == [("isitici", 1)]
    assert "kaç olsun" in str(c.de("servoyu ayarla"))
    c.de("120")
    assert c.d["servo"] == 120
    assert c.de("merhaba") is None and "Hangisini" in str(c.de("kapat"))
    c.de("ısıtıcıyı")
    assert c.d["isitici"] == 0
    c.de("hepsini kapat")
    assert c.d["led"] == 40
    assert c.de("bugün hava nasıl") is None and c.de("evet") is None  # araya söz girdi: evet cihaza gitmez
    c.de("hepsini kapat")
    c.an += 1000
    assert c.de("evet") is None and c.d["led"] == 40  # eski soru unutulur


def test_salt_okurda_okur_ama_yazmaz() -> None:
    c = _Cihaz()
    assert "Salt-okur" in str(c.de("lambayı kapat", False)) and not c.yazilan
    assert "40" in str(c.de("lamba açık mı", False)) and "ham değeri" in str(c.de("sıcaklık kaç", False))


def test_sohbet_penceresinden_karta(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from test_donanim_kart import BEKLEYEN, DURUM, SAAT

    dal = _Dal(Namespace(anlama_modeli="yok", soz_modeli="yok", soz_cihaz=None, bilgi="yok", gecici=True,
                         hafiza=""))
    monkeypatch.setattr(dal, "donanim_yedek", tmp_path, raising=False)
    monkeypatch.setattr(dal, "BEKLEYEN", BEKLEYEN, raising=False)
    monkeypatch.setattr("dal.donanim.gercek.time.sleep", SAAT.uyu)
    assert "donanim" not in dal.soyle("lambayı aç")  # bağlı cihaz yok: sıradan sohbet
    kimlik = dal.donanim_cihazlar("sahte_kart")["cihazlar"][0]["kimlik"]
    kart = dal._sahte_kart = SahteKart(0, SAAT.simdi)
    dal.donanim_bagla("sahte_kart", kimlik, "orta")
    assert "henüz denemedim" in dal.soyle("lambayı kapat", mod="dikkatli")["metin"]
    assert dal.donanim_gercek_kesfet("dikkatli", ["led", "motor"])["tamam"] and kart.durum == DURUM
    assert "Salt-okur" in dal.soyle("lambayı kapat", mod="salt_okur")["metin"] and kart.durum == DURUM
    c = dal.soyle("lambayı 200 yap ve motoru çalıştır", mod="dikkatli")
    assert c["donanim"] and kart.durum == DURUM | {"led": 200, "motor": 1} and "Işık sensörü" in c["metin"]
    assert {k["ad"]: k["deger"] for k in c["kumanda"]} == {"led": 200, "motor": 1}
    assert "hangi" not in dal.soyle("geri al", c["konusma"], "dikkatli")["metin"] and kart.durum == DURUM
    assert "feneri" in dal.soyle("feneri aç", c["konusma"], "dikkatli")["metin"]
    assert "1.692" in dal.soyle("47 çarpı 36 kaç", c["konusma"], "dikkatli")["metin"]
    assert kart.durum == DURUM
    g = dal.getir(c["konusma"])
    assert dal.acik is not None and len(dal.acik["mesajlar"]) >= 8 and (g is None or g["mesajlar"])
    dal._donanim_is = {"calisiyor": True, "dur": False}
    assert "sürüyor" in dal.soyle("lambayı aç", mod="dikkatli")["metin"] and kart.durum == DURUM
