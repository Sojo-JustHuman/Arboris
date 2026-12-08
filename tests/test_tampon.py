"""Tampon model: sahte bir yerel Ollama sunucusuyla, gerçek model indirmeden."""

from __future__ import annotations

import json
import threading
from argparse import Namespace
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from dal.tampon import egitime_uygun
from dal.tampon.istemci import VARSAYILAN_MODEL, OllamaIstemci, TamponHatasi
from dal.tampon.katman import Tampon

# Arboris'in kendi başına (kurallar ve eklerden çözümleme) anlayamadığı uydurma bir fiil biçimi: "çarpıştır".
CEVIRILER = {"47'yi 36 ile çarpıştır bi": "47 çarpı 36 kaç", "peki 12'yle çarpıştırsak": "bunu 12 ile çarp"}


@pytest.fixture()
def sahte_ollama() -> Iterator[tuple[str, list[dict[str, Any]]]]:
    istekler: list[dict[str, Any]] = []
    sohbet_cevaplari = [
        "Anlıyorum, uzun bir gün olmuş. Biraz dinlenmek iyi gelir; istersen sonra bir şeye birlikte bakalım."
    ]

    class Isleyici(BaseHTTPRequestHandler):
        def log_message(self, *a: Any) -> None:
            pass

        def _yanit(self, veri: Any) -> None:
            b = json.dumps(veri).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self) -> None:
            self._yanit({"models": [{"name": VARSAYILAN_MODEL}]})

        def do_POST(self) -> None:
            v = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            istekler.append(v)
            son = v["messages"][-1]["content"]
            if v.get("format") == "json":
                c = CEVIRILER.get(son)
                icerik = json.dumps({"tur": "arboris", "istek": c} if c else {"tur": "sohbet"})
            elif "nüfusu" in son:
                icerik = (
                    "Ankara'nın nüfusu 5 milyondur."
                    if not any("UYARI" in m["content"] for m in v["messages"])
                    else "Ankara'nın nüfusu 5 milyon civarında."
                )
            else:
                icerik = sohbet_cevaplari[0]
            self._yanit({"message": {"role": "assistant", "content": icerik}})

    s = ThreadingHTTPServer(("127.0.0.1", 0), Isleyici)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{s.server_address[1]}", istekler
    s.shutdown()


def test_yalnizca_yerel_adres() -> None:
    with pytest.raises(TamponHatasi):
        OllamaIstemci(adres="https://ornek.com:11434")


def test_ceviri_sohbet_ve_bilgi_vermeme(sahte_ollama: tuple[str, list[dict[str, Any]]]) -> None:
    adres, istekler = sahte_ollama
    ist = OllamaIstemci(adres=adres)
    assert ist.durum() == {"calisiyor": True, "model_var": True, "modeller": [VARSAYILAN_MODEL]}
    t = Tampon(ist)
    assert t.cevir("peki 12'yle çarpıştırsak", []) == "bunu 12 ile çarp"
    assert t.cevir("bugün çok yoruldum", []) is None
    assert istekler[-1]["options"]["num_gpu"] == 0 and istekler[-1]["think"] is False  # işlemcide, düşünmeden
    assert "dinlenmek" in t.sohbet("bugün çok yoruldum", [])
    # kullanıcının söylemediği bir sayı: bir kez daha denenir, yine varsa dürüst "bilmiyorum"
    assert t.sohbet("Ankara'nın nüfusu ne kadar", []).startswith("Bunu henüz bilmiyorum")


def test_ulasilamayan_tampon() -> None:
    assert OllamaIstemci(adres="http://127.0.0.1:9").durum()["calisiyor"] is False


def test_egitim_verisi_disi() -> None:
    assert not egitime_uygun({"rol": "o", "yazan": "tampon", "metin": "x"})
    assert not egitime_uygun({"rol": "o", "tampon": {"anlama": "bunu 12 ile çarp"}, "metin": "y"})
    assert egitime_uygun({"rol": "o", "yazan": "", "metin": "z"})


def test_sunucuda_tampon(
    tmp_path: Path, sahte_ollama: tuple[str, list[dict[str, Any]]], monkeypatch: pytest.MonkeyPatch
) -> None:
    from dal.arayuz.sunucu import _Dal
    from dal.tampon import istemci

    adres, _ = sahte_ollama
    monkeypatch.setattr(istemci, "VARSAYILAN_ADRES", adres)
    monkeypatch.setattr(
        istemci.OllamaIstemci.__init__, "__defaults__", (VARSAYILAN_MODEL, adres, True, 180.0)
    )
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
    # kapalıyken eskisi gibi
    assert "anlayamadım" in dal.soyle("bugün çok yoruldum")["metin"]
    assert dal.tampon_ayarla({"acik": True})["acik"] is True
    c = dal.soyle("bugün çok yoruldum")
    assert c["yazan"] == "tampon" and "dinlenmek" in c["metin"]
    c = dal.soyle("47'yi 36 ile çarpıştır bi")
    assert "1.692" in c["metin"] and c["tampon"]["anlama"] == "47 çarpı 36 kaç"
    # öğrenilen yalnızca "-ıştır" eki: "bi"yi Arboris zaten eklerden çözümlerken hesaba katmıyor
    assert [k[0] for k in c["tampon"]["ogrenilen"]] == [
        "“-ıştır” eki (ünlü uyumuyla her biçimi) kökün anlamını değiştirmiyor"
    ]
    c = dal.soyle("peki 12'yle çarpıştırsak")
    assert "20.304" in c["metin"]
    kayit = tmp_path / "anlasilmayan.jsonl"
    if kayit.exists():  # çeviriler Arboris'in kayıtlarına yazılmaz; kullanıcının asıl cümlesi yazılır
        icerik = kayit.read_text(encoding="utf-8")
        assert "bunu 12 ile çarp" not in icerik
    assert dal.soyle("47 çarpı 2 kaç")["metin"].startswith(
        "47 × 2 = 94"
    )  # çekirdek anlıyorsa tampon karışmaz
    # eklerden çözülebilen söyleyiş tampona hiç gitmez
    c = dal.soyle("peki 12 ile çarparsak")
    assert "tampon" not in c and c["yazan"] == "" and "Şöyle anladım: 94 × 12" in c["metin"]

    # Tampondan öğrenilen kural, ezber değil: tampon kapalıyken hiç görülmemiş bir cümlede (bölme, başka
    # sayılar, ünlü uyumuyla "-üştür") Arboris kendisi anlar.
    assert dal.tampon_durum()["kural_sayisi"] >= 1
    dal.tampon_ayarla({"acik": False})
    c = dal.soyle("80'i 4'e bölüştür bi")
    assert "= 20" in c["metin"] and c["kural"]["anlama"] == "80'i 4'e böl bi" and c["yazan"] == ""
    assert not egitime_uygun(c)
    harita = dal.grafik("hepsi", "")
    kat = "Tampondan öğrenilen kurallar"
    assert any(d["id"].startswith("krl-") and d["kategori"] == kat for d in harita["dugumler"])
    # hemen ardından "yanlış": kurala hata yazılır; hatası başarısına yetişince şüpheli olur, kullanılmaz
    c = dal.soyle("yanlış")
    assert c.get("kural_yanlis") is True
    assert (tmp_path / "tampon_kurallari.json").exists()
    assert dal.tampon_ayarla({"kurallari_sil": True})["silinen"] >= 1
    assert dal.tampon_durum()["kural_sayisi"] == 0


def test_kural_ogrenme_ezber_degil() -> None:
    from dal.dil.sohbet import Dal
    from dal.tampon.katman import anlamadi_mi
    from dal.tampon.kurallar import Kurallar, aciklama, adaylar

    d = Dal(None)

    def deneme(s: str) -> Any:
        y = d.soyle(s)
        return None if anlamadi_mi(y) else y

    k = Kurallar(None)
    # "ile" bir işlev sözcüğü: başka bir şeye eşlenmez (yanlış genelleme olurdu)
    assert all(a["desen"] != "ile" for a in adaylar("50 ile 3'ü çarpıver", "50 çarpı 3 kaç"))
    ogr = k.ogren("50 ile 3'ü çarpıver", "50 çarpı 3 kaç", d.soyle("50 çarpı 3 kaç"), deneme)
    assert [a["tur"] for a in ogr] == ["ek"] and "-ıver" in aciklama(ogr[0])
    ogr = k.ogren("fotosentezi anlat", "fotosentez nedir", d.soyle("fotosentez nedir"), deneme)
    assert {a["tur"] for a in ogr} == {"ek", "es"}
    # hiç görülmemiş cümleler: başka işlem, başka sözcük, kaynaştırma harfi (hücre-y-i)
    sonuc = k.anla("20'yi 4'e bölüver", deneme)
    assert sonuc is not None and sonuc[1] == "20'yi 4'e böl" and "= 5" in sonuc[0].metin
    sonuc = k.anla("hücreyi anlat", deneme)
    assert sonuc is not None and sonuc[1] == "hücre nedir"
    # çeviri cümlenin söylediğinden başka bir cevap veriyorsa hiçbir şey öğrenilmez (ezber yedeği yok)
    assert k.ogren("47'yi 36 ile çarpsana bi", "47 çarpı 35 kaç", d.soyle("47 çarpı 35 kaç"), deneme) == []
    # "yanlış": hata yazılır; hatası başarısına yetişen kural şüpheli olur ve uygulanmaz
    es = next(a for a in k.liste() if a["tur"] == "es")
    k.yanlis([es["id"]]), k.yanlis([es["id"]])
    assert es["durum"] == "supheli" and k.anla("mitokondriyi anlat", deneme) is None


def test_duz_yanitlar_tampona_gitmez() -> None:
    from dal.dil.anlama import Anlamadim
    from dal.dil.sohbet import Yanit
    from dal.tampon.katman import anlamadi_mi

    assert anlamadi_mi(Yanit("Bunu anlayamadım. Şimdilik …", Anlamadim("x")))
    # "anladıklarım" listesi ve belgeden formül cevabı da Anlamadim niyetiyle döner ama anlaşılmıştır
    assert not anlamadi_mi(Yanit("Anladıklarım:\n1. …", Anlamadim("x", "uzun istek: onay bekleniyor")))
    assert not anlamadi_mi(Yanit("Enerji ≈ 3,31 × 10⁻¹⁹ J.", Anlamadim("x", "belgeden öğrenilmiş formül")))


def test_dusunce_metni_cevap_sayilmaz() -> None:
    from dal.tampon.istemci import dusunceyi_ayikla

    # Kullanıcının gördüğü gerçek hata: düşünen model, etiketsiz İngilizce akıl yürütme döndürdü.
    sizinti = (
        'Okay, the user asked "nasılsın" again. Let me check the rules.\n'
        "First, the user is speaking Turkish, so I need to respond in Turkish."
    )
    assert dusunceyi_ayikla(sizinti) == ""
    assert (
        dusunceyi_ayikla("<think>kullanıcı selam verdi</think>\n\nİyiyim, sen nasılsın?")
        == "İyiyim, sen nasılsın?"
    )
    assert dusunceyi_ayikla("kullanıcı selam verdi\n</think>\nİyiyim!") == "İyiyim!"
    assert dusunceyi_ayikla("İyiyim, sağ ol. Sen nasılsın?") == "İyiyim, sağ ol. Sen nasılsın?"
    assert dusunceyi_ayikla("Okay, harika bir gün!") == "Okay, harika bir gün!"  # kullanıcıdan söz etmiyor


def test_dusunen_model_hata_verir_eski_ad_yenilenir() -> None:
    from dal.tampon.istemci import model_sec

    assert model_sec("qwen3:4b") == VARSAYILAN_MODEL and model_sec(None) == VARSAYILAN_MODEL
    assert model_sec("benim-modelim:1b") == "benim-modelim:1b"
    assert "thinking" not in VARSAYILAN_MODEL and "instruct" in VARSAYILAN_MODEL

    class Dusunen(BaseHTTPRequestHandler):
        def log_message(self, *a: Any) -> None:
            pass

        def do_POST(self) -> None:
            self.rfile.read(int(self.headers["Content-Length"]))
            b = json.dumps({"message": {"content": "Okay, the user said hi. Let me think."}}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

    s = ThreadingHTTPServer(("127.0.0.1", 0), Dusunen)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    try:
        with pytest.raises(TamponHatasi, match="düşünce"):
            OllamaIstemci(adres=f"http://127.0.0.1:{s.server_address[1]}").sohbet(
                [{"role": "user", "content": "selam"}]
            )
    finally:
        s.shutdown()


def test_ceviri_sayi_uyduramaz(monkeypatch: pytest.MonkeyPatch) -> None:
    from dal.tampon.katman import Tampon

    class Sahte:
        model = "sahte"

        def __init__(self, cevap: str) -> None:
            self.cevap = cevap

        def sohbet(self, *a: Any, **k: Any) -> str:
            return self.cevap

    uydurma = json.dumps({"tur": "arboris", "istek": "python'da şunu yaz: 2, 3 -> 5; 10, 4 -> 14"})
    assert Tampon(Sahte(uydurma)).cevir("bana hesap makinesi yap", []) is None  # type: ignore[arg-type]
    yerinde = json.dumps({"tur": "arboris", "istek": "47 çarpı 36 kaç"})
    assert Tampon(Sahte(yerinde)).cevir("47'yi 36 ile çarpıştır", []) == "47 çarpı 36 kaç"  # type: ignore[arg-type]
    # önceki mesajlarında yazdığın sayı kullanılabilir
    gecmis = [{"rol": "ben", "metin": "47 dedim"}]
    assert Tampon(Sahte(yerinde)).cevir("onu 36'yla çarpıştır", gecmis) == "47 çarpı 36 kaç"  # type: ignore[arg-type]
