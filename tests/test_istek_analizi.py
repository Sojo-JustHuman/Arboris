from __future__ import annotations

import json
from pathlib import Path

from dal.dil.istek_analizi import cevap_oku, cozumle, sadelestir, uzun_istek_mi
from dal.dil.sohbet import Dal

TEKNE = ("Tekneciğim için denizde kullanacağım bir program istiyorum. İnternetsiz çalışsın, "
         "rotamı kaydetsin ve hızımı göstersin. Bir de yakıt bitmeden uyarsın, güzel bir ekranı olsun.")


def test_uzun_istek_maddelere_ayrilir():
    assert uzun_istek_mi(TEKNE)
    a = cozumle(TEKNE)
    assert a.amac is not None and "program istiyorum" in a.amac.metin
    beklenen = ["İnternetsiz çalışsın", "Rotamı kaydetsin", "Hızımı göstersin", "Yakıt bitmeden uyarsın",
                "Güzel bir ekranı olsun"]
    assert [m.metin for m in a.istekler] == beklenen
    assert any("güzel bir" in b for b in a.belirsizler)


def test_kisa_ve_kod_mesajlari_ayrilmaz():
    assert not uzun_istek_mi("47 çarpı 36 kaç")
    assert not uzun_istek_mi("```python\ndef f(x):\n    return x\n```\nbunu açıkla ve neden böyle "
                             "yazıldığını söyle, hata var mı bak, daha kısa yazılabilir mi göster")
    kod = "def f(x):\n    return x * 2\nfor i in range(3):\n    print(f(i))\n" + "bunu açıkla " * 10
    assert not uzun_istek_mi(kod)


def test_cevaplar():
    assert cevap_oku("evet").tur == "onay" and cevap_oku("Doğru, başla.").tur == "onay"
    assert (c := cevap_oku("2: rotayı her dakika kaydetsin")).tur == "duzelt" and c.no == 2
    assert cevap_oku("sil 3").no == 3 and cevap_oku("3 sil").tur == "sil"
    assert cevap_oku("ekle: gece modu olsun").metin == "gece modu olsun"
    assert cevap_oku("hayır").tur == "hayir" and cevap_oku("Türkiye'nin başkenti neresi").tur == "baska"
    assert sadelestir("47 çarpı 36 kaç hesapla") == "47 çarpı 36 kaç"
    assert sadelestir("bana Türkiye'nin başkenti neresi söyle") == "Türkiye'nin başkenti neresi"


def test_sohbette_anladiklarim_duzeltme_ve_teslim_raporu(tmp_path: Path):
    d = Dal(tmp_path / "hafiza.jsonl")
    m = ("Bir hesap işi istiyorum. 47 çarpı 36 kaç hesapla, 12 artı 30 kaç bul, "
         "bir de bana güzel bir şiir yaz. Sonuçları da göstersin.")
    y = d.soyle(m)
    assert "anladıklarımı" in y.metin and "1. 47 çarpı 36 kaç hesapla" in y.metin
    y = d.soyle("sil 4")
    assert "Sonuçları" not in y.metin and "Düzelttim" in y.metin
    y = d.soyle("evet")
    assert "Teslim raporu:** 3 istekten 2 tanesini yaptım" in y.metin
    assert "✓ 47 çarpı 36 kaç hesapla" in y.metin and "1.692" in y.metin
    assert "✓ 12 artı 30 kaç bul" in y.metin
    assert "✗ Bana güzel bir şiir yaz" in y.metin
    assert d.bekleyen_istek is None
    satirlar = (tmp_path / "anlama" / "istekler.jsonl").read_text(encoding="utf-8").splitlines()
    kayit = [json.loads(s) for s in satirlar]
    assert kayit[0]["sonuc"] == "onaylandi"
    assert kayit[0]["duzeltmeler"] == [{"tur": "sil", "no": 4, "metin": ""}]
    assert kayit[0]["yapilan"] == 2 and kayit[0]["toplam"] == 3


def test_baska_mesaj_bekleyen_istegi_birakir():
    d = Dal()
    d.soyle(TEKNE)
    assert d.bekleyen_istek is not None
    assert d.soyle("12 artı 7 kaç").metin.startswith("12 + 7 = 19")
    assert d.bekleyen_istek is None


def test_fizik_motoru_istegi_dogru_maddelenir() -> None:
    """Kullanıcının gerçek mesajı: parantez içi bölünmez, ortak eylem ayrılmaz, kısıt koşul olur."""
    from dal.dil.istek_analizi import cozumle

    m = ("Python'da sıfırdan basit bir fizik motoru (yerçekimi ve çarpışma algılama olan) yazmak istiyorum. "
         "Bana önce sadece mimariyi ve kullanmam gereken matematiksel formülleri özetle, henüz kod yazma.")
    a = cozumle(m)
    assert [x.metin for x in a.istekler] == [
        "Python'da sıfırdan basit bir fizik motoru (yerçekimi ve çarpışma algılama olan) yazmak istiyorum",
        "Bana önce sadece mimariyi ve kullanmam gereken matematiksel formülleri özetle"]
    assert [x.metin for x in a.kosullar] == ["Henüz kod yazma"]


def test_iki_kez_yapistirilan_istek_tekrar_etmez() -> None:
    from dal.dil.istek_analizi import cozumle

    m = ("Bir not defteri programı istiyorum, internetsiz çalışsın, notları kaydetsin, "
         "bir de arama yapabilsin.")
    tek, cift = cozumle(m), cozumle(m + m)
    assert [x.metin for x in cift.maddeler] == [x.metin for x in tek.maddeler]
