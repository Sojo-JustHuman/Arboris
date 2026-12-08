import datetime as dt

from dal.derlem.romanlar import YAZARLAR, dosya_adi, html_metin, telif_dustu_mu


def test_telif_suresi():
    assert telif_dustu_mu(1954, dt.date(2025, 1, 1))
    assert not telif_dustu_mu(1956, dt.date(2026, 12, 31))
    assert telif_dustu_mu(1956, dt.date(2027, 1, 1))
    assert all(telif_dustu_mu(y, dt.date(2026, 1, 1)) for y in YAZARLAR.values())


def test_html_temizligi():
    h = (
        '<div class="ws-header">BAŞLIK</div><p>Merhaba&nbsp; dünya<sup>1</sup>.</p>'
        '<p>İkinci <b>paragraf</b><br>satır</p><table><tr><td>t</td></tr></table>'
        '<span class="mw-editsection">[düzenle]</span>son'
    )
    assert html_metin(h) == "Merhaba dünya.\n\nİkinci paragraf\nsatır\nson"


def test_dosya_adi():
    assert dosya_adi("Kitap/Bölüm: 1?") == "Kitap_Bölüm_ 1_"


def test_yazar_sayfasi_secimi():
    from dal.derlem.romanlar import yazar_sayfasi_sec

    adaylar = [
        {"ns": 6, "title": "Dosya:Ömer Seyfettin.jpg"},
        {"ns": 14, "title": "Kategori:Ömer Seyfettin"},
        {"ns": 100, "title": "Kişi:Ömer Seyfettin"},
    ]
    assert yazar_sayfasi_sec("Ömer Seyfettin", adaylar) == "Kişi:Ömer Seyfettin"
    sait = [{"ns": 6, "title": "Dosya:Sait Faik Abasıyanık heykeli.jpg"},
            {"ns": 100, "title": "Kişi:Sait Faik"}]
    assert yazar_sayfasi_sec("Sait Faik Abasıyanık", sait) == "Kişi:Sait Faik"
    resimler = [{"ns": 6, "title": "Dosya:Halit Ziya Uşaklıgil Mezarı.jpg"}]
    assert yazar_sayfasi_sec("Halit Ziya Uşaklıgil", resimler) is None


def test_kapanmamis_etiket_metni_yutmaz():
    govde = " ".join(["kelime"] * 60)
    h = f'<div class="ws-noexport"><p>başlık bilgisi</div><p>{govde}</p>'
    m = html_metin(h)
    assert "başlık" not in m and m.count("kelime") == 60


def test_suzgec_her_seyi_yutarsa_kaba_metin():
    govde = " ".join(["söz"] * 200)
    h = f'<table><tr><td><p>{govde}</p></td></tr></table>'
    assert html_metin(h).count("söz") == 200


def test_hiz_siniri_cevabi_hata_sayilir(monkeypatch):
    import io
    import json

    import pytest

    from dal.derlem import romanlar

    cevaplar = [{"error": {"code": "ratelimited"}}, {"parse": {"text": "<p>tamam</p>"}}]

    class Yanit(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(romanlar.urllib.request, "urlopen",
                        lambda req, timeout: Yanit(json.dumps(cevaplar.pop(0)).encode()))
    monkeypatch.setattr(romanlar.time, "sleep", lambda s: None)
    assert romanlar.sayfa_metni("X") == "tamam"
    assert not cevaplar

    monkeypatch.setattr(romanlar.urllib.request, "urlopen",
                        lambda req, timeout: Yanit(b'{"error": {"code": "missingtitle"}}'))
    assert romanlar.sayfa_metni("Yok") == ""
    with pytest.raises(RuntimeError):
        monkeypatch.setattr(romanlar.urllib.request, "urlopen",
                            lambda req, timeout: Yanit(b"{}"))
        romanlar.sayfa_metni("Bos")


def test_icindekiler_sayfasi_bolumleri(monkeypatch):
    from dal.derlem import romanlar

    monkeypatch.setattr(romanlar, "_baglantilar", lambda b: [
        "Kuyucaklı Yusuf - 1", "Kuyucaklı Yusuf - 2", "Sabahattin Ali", "Kuyucaklı Yusuf"])
    assert romanlar.eser_bolumleri("Kuyucaklı Yusuf", "İçindekiler") == [
        "Kuyucaklı Yusuf - 1", "Kuyucaklı Yusuf - 2"]
    assert romanlar.eser_bolumleri("Kuyucaklı Yusuf", " ".join(["a"] * 400)) == []
