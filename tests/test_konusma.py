"""Konuşma hafızası ve seni tanıma: tüm konuşmada arama, sonuçları yeniden kullanma, kullanıcı bilgisi."""

from __future__ import annotations

from argparse import Namespace
from pathlib import Path

from dal.dil.sohbet import Dal
from dal.kullanici import KullaniciBilgisi


def test_konusmanin_tamami_aranir_pencere_yok() -> None:
    d = Dal(None)
    d.soyle("fotosentez nedir")
    for i in range(300):  # uzun bir konuşma: baştaki kaybolmaz
        d.soyle(f"{i} artı 1")
    y = d.soyle("ilk sorduğum neydi").metin
    assert "“fotosentez nedir”" in y
    assert "1. mesajında" in d.soyle("fotosentez hakkında ne demiştin").metin
    assert "“149 artı 1”" in d.soyle("151. mesajım neydi").metin  # 1. mesaj fotosentezdi
    assert "“151. mesajım neydi”" in d.soyle("az önce ne sordum").metin


def test_belirsizse_adaylari_gosterir() -> None:
    d = Dal(None)
    d.soyle("12 çarpı 7")
    d.soyle("12 artı 7")
    y = d.soyle("12 hakkında ne demiştin").metin
    assert "2 yerde geçiyor" in y and "hangisini" in y
    assert "geçmiyor" in d.soyle("mitokondri hakkında ne demiştin").metin


def test_sonuclar_yeniden_kullanilir() -> None:
    d = Dal(None)
    d.soyle("12 çarpı 7")  # 84
    d.soyle("bunu 2 ile çarp")  # 168
    d.soyle("47 çarpı 36")  # 1692
    y = d.soyle("ilk sonucu 2 ile çarp").metin
    assert y.startswith("(1. mesajında bulduğum sonucu kullandım: 12 × 7 = 84)") and "= 168" in y
    assert "168 − 8 = 160" in d.soyle("ikinci sonuçtan 8 çıkar").metin
    assert "sonuç yok" in d.soyle("9. sonucu 3 ile çarp").metin
    assert "26. sonuç" not in d.soyle("17 bölü 26 sonucu ne").metin  # sayı, sıra değildir
    liste = d.soyle("hangi sonuçları bulduk").metin
    assert "12 × 7 = 84" in liste and "47 × 36 = 1.692" in liste


def test_seni_tanir_ve_silinebilir(tmp_path: Path) -> None:
    k = KullaniciBilgisi(tmp_path / "kullanici.json")
    d = Dal(None, kullanici=k)
    assert d.soyle("benim adım akif").metin == "Memnun oldum, Akif!"
    assert d.soyle("selam").metin.startswith("Merhaba Akif!")
    d.soyle("23 yaşındayım")
    d.soyle("istanbulda yaşıyorum")
    assert d.soyle("adım ne").metin.startswith("Adın Akif; bunu bana")
    y = d.soyle("benim hakkımda ne biliyorsun").metin
    assert "Yaşın: 23" in y and "Yaşadığın yer: İstanbul" in y
    # "adım adım" isim değildir
    d.soyle("12 çarpı 7")
    assert "Memnun" not in d.soyle("adım adım açıkla").metin
    # kalıcı: yeni oturumda da hatırlar; silinir; kapatılınca hatırlamaz
    k2 = KullaniciBilgisi(tmp_path / "kullanici.json")
    assert k2.ad == "Akif"
    assert k2.sil(k2.bul("ad")["id"]) and KullaniciBilgisi(tmp_path / "kullanici.json").ad == ""
    k2.ac_kapa(False)
    d2 = Dal(None, kullanici=k2)
    assert d2.soyle("benim adım Ayşe").metin == "Anladım." and k2.bul("ad") is None
    assert "kapatılmış" in d2.soyle("adım ne").metin


def test_sunucuda_konusma_yeniden_acilinca(tmp_path: Path) -> None:
    from dal.arayuz.sunucu import _Dal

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
    c = dal.soyle("12 çarpı 7")
    kid = c["konusma"]
    assert c["olay"]["deger"] == 84
    dal.soyle("benim adım Akif")
    dal.yeni()
    dal.soyle("5 artı 5")  # başka bir konuşma
    # eski konuşmaya dönülünce tamamı yüklenir; sonucu yeniden kullanılabilir
    c = dal.soyle("ilk sonucu 3 ile çarp", kid)
    assert "84 × 3 = 252" in c["metin"]
    assert "“12 çarpı 7”" in dal.soyle("ilk sorduğum neydi", kid)["metin"]
    # ayarlar: hatırladıkları görünür ve silinir
    d = dal.kullanici_durum()
    assert d["acik"] and [b["deger"] for b in d["bilgiler"]] == ["Akif"]
    assert dal.kullanici_ayarla({"hepsini_sil": True})["bilgiler"] == []
    assert dal.kullanici_ayarla({"acik": False})["acik"] is False
