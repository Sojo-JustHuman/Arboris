from __future__ import annotations

import base64
import io
import zipfile
from pathlib import Path

import pytest

from dal.arayuz.dallar import etiket, grafik, sil
from dal.bilgi.belgeler import BelgeHatasi, Belgeler, metin_cikar, paragraflar
from dal.core.branch import Branch, BranchKind, Provenance
from dal.core.lifecycle import State
from dal.core.store import BranchStore


def _docx(metin: str) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        govde = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in metin.split("\n\n"))
        xml = f'<?xml version="1.0"?><w:document><w:body>{govde}</w:body></w:document>'
        z.writestr("word/document.xml", xml)
    return b.getvalue()


def test_metin_turleri():
    assert "Merhaba" in metin_cikar("a.txt", "Merhaba dünya".encode())
    assert "İkinci" in metin_cikar("a.docx", _docx("Birinci paragraf.\n\nİkinci paragraf."))
    h = metin_cikar("a.html", b"<html><script>x=1</script><p>Bir</p><p>&ccedil;ay</p></html>")
    assert "Bir" in h and "çay" in h and "x=1" not in h
    with pytest.raises(BelgeHatasi):
        metin_cikar("resim.png", b"\x89PNG")


def test_paragraflar_tireleme_ve_bolme():
    p = paragraflar("Satır sonu tire-\nlemesi birleşir.\n\nİkinci paragraf.\n\n\n")
    assert p == ["Satır sonu tirelemesi birleşir.", "İkinci paragraf."]
    uzun = paragraflar(" ".join(["Uzun bir cümle burada."] * 100))
    assert len(uzun) > 1 and all(len(x) <= 900 for x in uzun)


def test_belgeler_ekle_ara_sil(tmp_path: Path):
    k = Belgeler(tmp_path / "b.sqlite")
    veri = ("Giriş.\n\nFotosentez bitkilerin ışıkla besin üretmesidir. Klorofil gerekir.\n\n"
            "Başka bir konu.").encode()
    r = k.ekle("biyoloji.txt", veri)
    assert r["yeni"] and r["paragraf"] == 3
    assert k.ekle("kopya.txt", veri)["yeni"] is False  # aynı içerik iki kez eklenmez
    b = k.ara("fotosentez")
    assert b and b[0].belge == "biyoloji.txt" and b[0].paragraf == 2 and b[0].cumle.startswith("Fotosentez")
    assert k.ara("klorofil")[0].cumle == "Klorofil gerekir."
    assert k.sil(r["id"]) and k.ara("fotosentez") == [] and k.liste() == []


def _dal(store: BranchStore, op: str, a: int, b: int, sonuc: int, koken: Provenance) -> Branch:
    return store.put(Branch.create("aritmetik", BranchKind.OLGU, {"op": op, "args": [a, b], "result": sonuc},
                                   provenance=koken))


def test_grafik_ve_silme():
    s = BranchStore()
    tohum = _dal(s, "+", 1, 1, 2, Provenance.HESAPLANDI)
    ogretilen = _dal(s, "⊕", 3, 4, 10, Provenance.KULLANICI)
    kullanan = _dal(s, "⊕", 5, 6, 14, Provenance.KULLANICI)
    s.link(kullanan.id, [ogretilen.id])
    assert etiket(ogretilen) == "3 ⊕ 4 = 10"

    g = grafik(s, belgeler=[{"id": "belge-1", "ad": "not.pdf", "paragraf": 3, "sozcuk": 40, "boyut": 100}])
    ids = {d["id"] for d in g["dugumler"]}
    assert ogretilen.id in ids and kullanan.id in ids and tohum.id not in ids and "belge-1" in ids
    assert {"kaynak": kullanan.id, "hedef": ogretilen.id} in g["baglar"]
    assert tohum.id in {d["id"] for d in grafik(s, filtre="hepsi")["dugumler"]}
    assert [d["id"] for d in grafik(s, ara="3 ⊕")["dugumler"]] == [ogretilen.id]

    on = sil(s, ogretilen.id)
    assert on["onay_gerek"] and on["bagimli"] == 1 and ogretilen.id in s  # onaysız silmez
    r = sil(s, ogretilen.id, onay=True)
    assert r["silindi"] and r["supheli"] == 1 and s.is_suspect(kullanan.id)
    assert s.get(ogretilen.id).state is State.ARSIV  # arşivde: kullanılmaz, haritadan kalkar
    assert ogretilen.id not in {d["id"] for d in grafik(s)["dugumler"]}
    assert sil(s, ogretilen.id, onay=True)["silindi"] is False
    s.put(Branch.create("aritmetik", BranchKind.OLGU, {"op": "⊕", "args": [3, 4], "result": 10},
                        provenance=Provenance.KULLANICI))  # yeniden öğretilince geri gelir, çökme yok
    assert s.get(ogretilen.id).state is not State.ARSIV
    temel = s.put(Branch.create("aritmetik", BranchKind.SINIR, {"op": "/", "message": "payda sıfır olamaz"},
                                provenance=Provenance.TOHUM))
    assert "temel" in sil(s, temel.id, onay=True)["hata"]


def test_sohbet_belgelerden_cevaplar(tmp_path: Path):
    from dal.dil.sohbet import Dal

    k = Belgeler(tmp_path / "b.sqlite")
    k.ekle("tekne.md", "Tekne notları.\n\nPruva teknenin ön kısmıdır.".encode())
    d = Dal(belgeler=k)
    y = d.soyle("pruva nedir")
    assert "Pruva teknenin ön kısmıdır." in y.metin and "tekne.md, paragraf 2" in y.metin


def test_sunucu_dallar_ve_belge(tmp_path: Path):
    import json
    import threading
    import urllib.request
    from argparse import Namespace
    from http.server import ThreadingHTTPServer

    from dal.arayuz.sunucu import ADRES, _Dal, isleyici

    dal = _Dal(Namespace(anlama_modeli="yok", soz_modeli="yok", soz_cihaz=None, bilgi="yok", gecici=True,
                         hafiza=""))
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
        assert get("/dallar?filtre=hepsi")["toplam_dal"] > 100  # rakam tabloları
        b64 = base64.b64encode("Arboris yerel çalışır.".encode()).decode()
        r = post("/belge", {"ad": "not.txt", "veri": b64})
        assert r["tamam"] and r["paragraf"] == 1
        png = base64.b64encode(b"\x89PNG").decode()
        assert post("/belge", {"ad": "x.png", "veri": png})["tamam"] is False
        g = get("/dallar")
        belge = next(d for d in g["dugumler"] if d["tur"] == "belge")
        assert post("/dal-sil", {"id": belge["id"]})["onay_gerek"]
        assert post("/dal-sil", {"id": belge["id"], "onay": True})["silindi"]
        assert not [d for d in get("/dallar")["dugumler"] if d["tur"] == "belge"]
    finally:
        s.shutdown()


def test_dallar_gundelik_dille_anlatilir():
    from dal.arayuz.dallar import anlam
    from dal.dil.sohbet import Dal

    d = Dal()
    dugumler = {x["anlam"]["baslik"]: x for x in grafik(d.store)["dugumler"]}
    assert "0 ile çarpınca 0" in dugumler and "Sıfıra bölünmez" in dugumler
    assert "Toplamada sıra önemsiz" in dugumler
    assert "temel bilgi" in dugumler["Sıfıra bölünmez"]["anlam"]["guven"]
    s = BranchStore()
    b = _dal(s, "⊕", 3, 4, 10, Provenance.KULLANICI)
    a = anlam(s, b)
    assert a["baslik"] == "3 ⊕ 4 = 10" and a["cumle"].startswith("Sen öğrettin")
    assert a["koken"] == "Bunu sen öğrettin."
    h = _dal(s, "*", 47, 36, 1692, Provenance.HESAPLANDI)
    assert anlam(s, h)["baslik"] == "47 × 36 = 1.692"
