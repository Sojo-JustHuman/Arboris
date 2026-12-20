from __future__ import annotations

import json
from pathlib import Path

from dal.dil.anlama_sinavi import Sinav, ozet_metni
from dal.dil.sohbet import Dal


def _konusma(klasor: Path, ad: str, mesajlar: list[str]) -> None:
    klasor.mkdir(parents=True, exist_ok=True)
    m = []
    for x in mesajlar:
        m += [{"rol": "ben", "metin": x}, {"rol": "o", "metin": "…"}]
    (klasor / f"{ad}.json").write_text(json.dumps({"id": ad, "mesajlar": m}), encoding="utf-8")


def test_anla_yalniz_yapmadan_anlar(tmp_path: Path):
    d = Dal(tmp_path / "h.jsonl")
    once = len(d.store)
    assert ozet_metni(d.anla_yalniz("47 çarpı 36 kaç")) == "hesap: 47 × 36"
    assert len(d.store) == once  # hesaplamadı, hafızaya yazmadı
    assert ozet_metni(d.anla_yalniz("fotosentez nedir")) == "bilgi sorusu: “fotosentez” (nedir)"
    assert ozet_metni(d.anla_yalniz("bugün hava nasıl olacak")) == "anlamadım"
    assert ozet_metni(d.anla_yalniz("pythonda hesap makinesi yap")).startswith("kod yazma isteği (Python")


def test_sinav_toplar_etiketler_ve_puanlar(tmp_path: Path):
    k = tmp_path / "konusmalar"
    _konusma(k, "a", ["47 çarpı 36 kaç", "evet", "bugün hava nasıl olacak", "47 çarpı 36 kaç"])
    _konusma(k, "b", ["fotosentez nedir", "5"])
    s = Sinav(tmp_path / "anlama")
    assert s.topla(k) == 3 and s.topla(k) == 0  # "evet" ve "5" alınmaz; tekrar eden eklenmez
    anlamalar = {"47 çarpı 36 kaç": "hesap: 47 × 36", "bugün hava nasıl olacak": "anlamadım",
                 "fotosentez nedir": "bilgi sorusu"}
    d = s.durum(anlamalar.__getitem__)
    assert d["puan"] is None and d["sayi"]["bekliyor"] == 3
    hesap = next(x for x in d["sorular"] if x["metin"].startswith("47"))
    hava = next(x for x in d["sorular"] if x["metin"].startswith("bugün"))
    s.etiketle(hesap["id"], True, hesap["simdi"])
    s.etiketle(hava["id"], False, hava["simdi"], "yarın yağmur var mı diye soruyorum")
    d = s.durum(anlamalar.__getitem__)
    assert d["puan"] == 50 and d["sayi"] == {"dogru": 1, "yanlis": 1, "degisti": 0, "bekliyor": 1}
    assert d["gecmis"][-1]["puan"] == 50
    # Arboris hava sorusunu artık farklı anlıyorsa eski "yanlış" işareti geçmez
    anlamalar["bugün hava nasıl olacak"] = "bilgi sorusu: hava"
    d = Sinav(tmp_path / "anlama").durum(anlamalar.__getitem__)
    assert d["sayi"]["degisti"] == 1 and d["puan"] == 100
    kayit = json.loads((tmp_path / "anlama" / "sinav.json").read_text(encoding="utf-8"))
    assert any(x["etiket"] and x["etiket"]["kastettigim"].startswith("yarın") for x in kayit["sorular"])


def test_sunucu_anlama_uclari(tmp_path: Path):
    import threading
    import urllib.request
    from argparse import Namespace
    from http.server import ThreadingHTTPServer

    from dal.arayuz.sunucu import ADRES, _Dal, isleyici

    dal = _Dal(Namespace(anlama_modeli="yok", soz_modeli="yok", soz_cihaz=None, bilgi="yok", gecici=False,
                         hafiza=str(tmp_path / "h.jsonl"), konusmalar=str(tmp_path / "k"),
                         belgeler=str(tmp_path / "b.sqlite")))
    dal.soyle("47 çarpı 36 kaç")
    s = ThreadingHTTPServer((ADRES, 0), isleyici(dal, "gizli", 0))
    port = s.server_address[1]
    s.RequestHandlerClass = isleyici(dal, "gizli", port)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    url, h = f"http://{ADRES}:{port}", {"X-Dal-Anahtar": "gizli", "Content-Type": "application/json"}

    def post(yol: str, veri: dict) -> dict:
        r = urllib.request.Request(url + yol, json.dumps(veri).encode(), h, method="POST")
        with urllib.request.urlopen(r) as y:
            return json.loads(y.read())

    def get(yol: str) -> dict:
        with urllib.request.urlopen(urllib.request.Request(url + yol, headers=h)) as y:
            return json.loads(y.read())

    try:
        assert post("/anlama-topla", {})["yeni"] == 1
        q = get("/anlama")["sorular"][0]
        assert q["simdi"] == "hesap: 47 × 36" and q["durum"] == "bekliyor"
        assert post("/anlama-etiket", {"id": q["id"], "dogru": True})["tamam"]
        assert get("/anlama")["puan"] == 100
        assert (tmp_path / "anlama" / "sinav.json").exists()
    finally:
        s.shutdown()


def test_ogretilen_program_sinavda_da_anlasilir(tmp_path: Path) -> None:
    """Sohbette "bunu bana öğretmiştin" denen şeye sınavda "anlamadım" denmez; sınav hiçbir şey kaydetmez."""
    from argparse import Namespace

    from dal.arayuz.sunucu import _Dal

    d = _Dal(Namespace(anlama_modeli="yok", soz_modeli="yok", soz_cihaz=None, bilgi="yok", gecici=False,
                       hafiza=str(tmp_path / "h.jsonl"), konusmalar=str(tmp_path / "k"),
                       belgeler=str(tmp_path / "b.sqlite")))
    ogret = "üç katı şu demek: 3 -> 9, 5 -> 15, 4 -> 12"
    assert d._anla("bana üç katı yap") == "anlamadım"
    assert d._anla(ogret) == "bana örnekle bir program öğretiyorsun: “üç katı” (3 örnek)"
    assert d.dal.ogretim.programlar() == []  # sınav öğrenmez
    d.soyle(ogret)
    boy = (tmp_path / "h.jsonl").read_bytes()
    assert d._anla("bana üç katı yap") == "bana öğrettiğin programı istiyorsun: “üç katı”"
    assert d._anla("kedimin adı neydi") == "daha önce yazdığın bir şeyi soruyorsun"
    assert d._anla("en sevdiğim renk yeşil") == "kendinle ilgili bir şey anlatıyorsun"
    assert d._anla("sayı tahmini oyunu yap").startswith("kullanıcıyla konuşan bir program")
    assert (tmp_path / "h.jsonl").read_bytes() == boy
