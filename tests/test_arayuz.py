"""Yerel arayüz: yalnızca bu bilgisayardan, yalnızca anahtarla konuşulur; sayfa dışarıdan bir şey yüklemez."""

from __future__ import annotations

import json
import re
import threading
import urllib.error
import urllib.request
from argparse import Namespace
from collections.abc import Iterator
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from dal.arayuz.sunucu import ADRES, Konusmalar, _Dal, _sayfa, isleyici


@pytest.fixture(scope="module")
def sunucu() -> Iterator[tuple[str, str]]:
    dal = _Dal(
        Namespace(anlama_modeli="yok", soz_modeli="yok", soz_cihaz=None, bilgi="yok", gecici=True, hafiza="")
    )
    s = ThreadingHTTPServer((ADRES, 0), isleyici(dal, "gizli", 0))
    port = s.server_address[1]
    s.RequestHandlerClass = isleyici(dal, "gizli", port)
    t = threading.Thread(target=s.serve_forever, daemon=True)
    t.start()
    yield f"http://{ADRES}:{port}", "gizli"
    s.shutdown()


def _post(
    url: str, veri: dict[str, str], anahtar: str | None, **basliklar: str
) -> tuple[int, dict[str, object]]:
    h = {"Content-Type": "application/json", **basliklar}
    if anahtar:
        h["X-Dal-Anahtar"] = anahtar
    r = urllib.request.Request(url, json.dumps(veri).encode(), h, method="POST")
    try:
        with urllib.request.urlopen(r) as y:
            return y.status, json.loads(y.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_konusma(sunucu: tuple[str, str]) -> None:
    url, anahtar = sunucu
    kod, c = _post(url + "/soyle", {"metin": "12 artı 7 kaç"}, anahtar)
    assert kod == 200 and str(c["metin"]).startswith("12 + 7 = 19")
    with urllib.request.urlopen(url + "/") as y:
        html = y.read().decode()
        assert anahtar in html and y.headers["Content-Security-Policy"].startswith("default-src 'none'")
        assert "Arboris" in html and "__AD__" not in html


def _get(url: str, anahtar: str | None) -> tuple[int, dict[str, object]]:
    r = urllib.request.Request(url, headers={"X-Dal-Anahtar": anahtar} if anahtar else {})
    try:
        with urllib.request.urlopen(r) as y:
            return y.status, json.loads(y.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_konusma_gecmisi(sunucu: tuple[str, str]) -> None:
    url, anahtar = sunucu
    _post(url + "/yeni", {}, anahtar)
    _, c1 = _post(url + "/soyle", {"metin": "5 artı 5 kaç"}, anahtar)
    _, c2 = _post(url + "/soyle", {"metin": "2 artı 2 kaç", "konusma": str(c1["konusma"])}, anahtar)
    assert c1["konusma"] == c2["konusma"] and c1["baslik"] == "5 artı 5 kaç"
    _post(url + "/yeni", {}, anahtar)
    _, c3 = _post(url + "/soyle", {"metin": "3 artı 3 kaç"}, anahtar)
    assert c3["konusma"] != c1["konusma"]
    kod, lst = _get(url + "/konusmalar", anahtar)
    kimlikler = [k["id"] for k in lst["konusmalar"]]  # type: ignore[union-attr,index]
    assert kod == 200 and kimlikler[0] == c3["konusma"] and c1["konusma"] in kimlikler
    _, k = _get(url + f"/konusma/{c1['konusma']}", anahtar)
    assert [m["metin"] for m in k["mesajlar"]][::2] == ["5 artı 5 kaç", "2 artı 2 kaç"]  # type: ignore[union-attr,index]
    # eski konuşmaya dönüp devam etmek aynı kayda yazar
    _, c4 = _post(url + "/soyle", {"metin": "nasıl buldun", "konusma": str(c1["konusma"])}, anahtar)
    assert c4["konusma"] == c1["konusma"]
    assert (
        _post(url + "/sil", {"id": str(c1["konusma"])}, anahtar)[1]["silindi"] is False
    )  # geçici: dosya yok
    assert _get(url + f"/konusma/{c1['konusma']}", anahtar)[0] == 404
    # veriler anahtarsız okunamaz
    assert _get(url + "/konusmalar", None)[0] == 403 and _get(url + "/durum", None)[0] == 403


def test_konusmalar_diske_yazilir_ve_silinir(tmp_path: Path) -> None:
    k = Konusmalar(tmp_path / "k")
    kid = k.yeni_kimlik()
    k.yaz({"id": kid, "baslik": "deneme", "guncel": 1.0, "mesajlar": [{"rol": "ben", "metin": "merhaba"}]})
    assert (tmp_path / "k" / f"{kid}.json").exists()
    assert Konusmalar(tmp_path / "k").liste()[0]["baslik"] == "deneme"  # yeniden açılınca da durur
    assert k.oku("../../etc/passwd") is None  # klasör dışına çıkılamaz
    assert k.sil(kid) and not (tmp_path / "k" / f"{kid}.json").exists()


def test_yabanci_istekler_reddedilir(sunucu: tuple[str, str]) -> None:
    url, _ = sunucu
    assert _post(url + "/soyle", {"metin": "1 artı 1"}, None)[0] == 403  # anahtarsız
    assert _post(url + "/soyle", {"metin": "1 artı 1"}, "yanlis")[0] == 403
    assert (
        _post(url + "/soyle", {"metin": "1 artı 1"}, "gizli", Origin="https://kotu.site")[0] == 403
    )  # başka site


def test_sayfa_disaridan_hicbir_sey_yuklemez() -> None:
    html = _sayfa().decode()
    assert not re.search(r"""(src|href)\s*=\s*["']?https?://""", html)
    assert "@import" not in html and "googleapis" not in html


def test_kapi_doluysa_acik_mesajla_durur(capsys: pytest.CaptureFixture[str]) -> None:
    import socket

    from dal.arayuz.sunucu import main

    s = socket.socket()
    s.bind((ADRES, 0))
    s.listen()
    try:
        kod = main(
            [
                "--port",
                str(s.getsockname()[1]),
                "--gecici",
                "--acma",
                "--anlama-modeli",
                "yok",
                "--soz-modeli",
                "yok",
                "--bilgi",
                "yok",
            ]
        )
    finally:
        s.close()
    cikti = capsys.readouterr().out
    assert kod == 1 and "kullanımda" in cikti and "Stop-Process -Id $_.OwningProcess -Force }" in cikti


def test_arayuz_dili_kaydedilir_ve_harita_ingilizce(tmp_path: Path) -> None:
    from dal.arayuz.dallar import grafik

    dal = _Dal(
        Namespace(
            anlama_modeli="yok",
            soz_modeli="yok",
            soz_cihaz=None,
            bilgi="yok",
            gecici=False,
            hafiza=str(tmp_path / "h.jsonl"),
            konusmalar=str(tmp_path / "k"),
            belgeler=str(tmp_path / "b.sqlite"),
        )
    )
    assert dal.ayar_oku() == {}  # ilk açılış: dil sorulacak
    assert dal.ayar_yaz({"arayuz_dili": "en", "baska": "x"}) == {"arayuz_dili": "en"}
    assert dal.ayar_yaz({"arayuz_dili": "fr"})["arayuz_dili"] == "en"  # geçersiz değer yok sayılır
    assert json.loads((tmp_path / "ayarlar.json").read_text(encoding="utf-8")) == {"arayuz_dili": "en"}
    g = grafik(dal.dal.store, filtre="hepsi", dil="en")
    basliklar = {d["anlam"]["baslik"] for d in g["dugumler"]}
    assert "No division by zero" in basliklar and "Times 0 is 0" in basliklar
    assert {d["kategori"] for d in g["dugumler"]} >= {"Computed results", "Core rules and limits"}
    html = _sayfa().decode()
    assert 'id="dil-sec"' in html and "Choose your language" in html


def test_depolama_secimi_kaydedilir_baslamis_isin_yeri_kilitli(tmp_path: Path) -> None:
    from dal.ayarlar import depolama
    from dal.dongu.__main__ import plan_a5
    from dal.dongu.kuyruk import Kuyruk

    dal = _Dal(
        Namespace(
            anlama_modeli="yok",
            soz_modeli="yok",
            soz_cihaz=None,
            bilgi="yok",
            gecici=False,
            hafiza=str(tmp_path / "h.jsonl"),
            konusmalar=str(tmp_path / "k"),
            belgeler=str(tmp_path / "b.sqlite"),
        )
    )
    dal._diskler = []
    d0 = dal.depolama_durum()
    assert not d0["secildi"] and set(d0["yerler"]) == {"veri", "hizli", "modeller"}
    k = Kuyruk(tmp_path / "dongu")
    isler, _ = plan_a5(tmp_path / "m", tmp_path / "v", tmp_path / "v" / "kimlik-2dil")
    k.ekle(isler)
    isler = k.oku()
    isler[0].durum, isler[0].deneme = "calisiyor", 1  # İngilizce indirme başladı: veri yeri artık değişemez
    k.yaz(isler)
    r = dal.depolama_kaydet(
        {"veri": str(tmp_path / "baska"), "hizli": str(tmp_path / "ssd"), "modeller": str(tmp_path / "m")}
    )
    assert not r["tamam"] and r["sorunlar"] == {"veri": "kilitli"}
    r = dal.depolama_kaydet(
        {
            "veri": str(depolama(tmp_path / "ayarlar.json")["veri"]),
            "hizli": str(tmp_path / "ssd"),
            "modeller": str(tmp_path / "m"),
        }
    )
    assert r["tamam"] and "kodla_en-viki" in r["guncellenen"]
    kod = next(i for i in k.oku() if i.ad == "kodla_en-viki")
    assert kod.komut[-1] == str(tmp_path / "ssd" / "en-viki")
    assert depolama(tmp_path / "ayarlar.json")["hizli"] == tmp_path / "ssd"
    assert dal.depolama_kaydet({"modeller": "goreli/yol"})["sorunlar"]["modeller"].startswith(
        "tam bir klasör"
    )
    assert dal.ayar_yaz({"arayuz_dili": "en"})["depolama"]["hizli"] == str(
        tmp_path / "ssd"
    )  # dil ayarı depolamayı silmez


def test_belgeden_ogrenme_haritada_ve_silinebilir(tmp_path: Path) -> None:
    from dal.arayuz.dallar import grafik

    dal = _Dal(
        Namespace(
            anlama_modeli="yok",
            soz_modeli="yok",
            soz_cihaz=None,
            bilgi="yok",
            gecici=False,
            hafiza=str(tmp_path / "h.jsonl"),
            konusmalar=str(tmp_path / "k"),
            belgeler=str(tmp_path / "b.sqlite"),
        )
    )
    metin = (
        "Bir fotonun enerjisi E = h f ile verilir. Planck sabiti h = 6,626 × 10−34 J·s.\n\n"
        "Örnek: f = 5,0 × 1014 Hz için E = 3,31 × 10−19 J olur.\n\nMomentum p = m v ile tanımlanır.\n"
    )
    r = dal.belge_ekle("foton.txt", metin.encode(), "acik")
    assert r["tamam"] and r["ogrenme"]["dogrulandi"] == 1 and r["ogrenme"]["sabit"] == 1
    g = grafik(
        dal.dal.store, filtre="hepsi", belgeler=dal.belgeler.liste(), ogrenilenler=dal.belgeler.ogrenilenler()
    )
    og = {d["etiket"]: d for d in g["dugumler"] if d.get("belge_kaynakli")}
    assert (
        og["E = h·f"]["durum"] == "kararli"
        and "kitabın kendi çözümlü örneğiyle" in og["E = h·f"]["anlam"]["cumle"]
    )
    assert "paylaşılabilir" in og["E = h·f"]["anlam"]["cumle"] and og["p = m·v"]["durum"] == "aday"
    g_en = grafik(dal.dal.store, filtre="hepsi", dil="en", ogrenilenler=dal.belgeler.ogrenilenler())
    assert any(d.get("kategori") == "Learned from documents" for d in g_en["dugumler"])
    assert dal.dal_sil(og["p = m·v"]["id"], onay=True)["silindi"]
    assert "p = m·v" not in {o["metin"] for o in dal.belgeler.ogrenilenler()}


def test_kum_havuzu_paketlenmis_hal(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hazır pakette (PyInstaller) ayrı Python yok: kum havuzu paketin kendisini özel bayrakla çağırır."""
    import sys

    from dal.kod import kum_havuzu

    assert kum_havuzu._python() == [sys.executable, "-I", "-c"]
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert kum_havuzu._python() == [sys.executable, kum_havuzu.KUM_BAYRAGI]
    giris = (Path(__file__).resolve().parents[1] / "paket" / "arboris.py").read_text(encoding="utf-8")
    assert f'"{kum_havuzu.KUM_BAYRAGI}"' in giris
