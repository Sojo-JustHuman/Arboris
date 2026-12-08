"""Bilgi niyeti: derlemde arayıp kaynağıyla cevaplamak; bulamayınca "bilmiyorum"."""

from __future__ import annotations

import gzip
import json
from pathlib import Path

import pytest

from dal.bilgi.cevap import cevapla
from dal.bilgi.dizin import Dizin, anahtar, kok, kur
from dal.bilgi.sinav import rapor_metni, sina, sorular_uret, uydurma_sorular
from dal.bilgi.soru import BilgiSorusu, bilgi_sorusu
from dal.dil.sohbet import Dal

MADDELER = [
    ("Türkiye", ["Türkiye, Anadolu ve Doğu Trakya'da yer alan bir ülkedir.", "Türkiye'nin başkenti Ankara'dır. En kalabalık şehri İstanbul'dur."]),
    ("Ankara", ["Ankara, Türkiye'nin başkenti ve İstanbul'dan sonra en kalabalık ikinci şehridir."]),
    ("Çankaya Köşkü", ["Çankaya Köşkü, Türkiye'nin başkenti Ankara'da 1923-2014 yılları arasında cumhurbaşkanlarının ikamet ettiği komplekstir."]),
    ("Fransa", ["Fransa, Batı Avrupa'da bir ülkedir.", "Fransa'nın başkenti Paris'tir."]),
    ("Paris", ["Paris, Fransa'nın başkenti ve en kalabalık şehridir."]),
    ("Akçakale, Ahlat", ["Akçakale, Bitlis ilinin Ahlat ilçesine bağlı bir köydür."]),
    ("Akçakale, Gümüşhane", ["Akçakale, Gümüşhane ilinin Merkez ilçesine bağlı bir köydür."]),
    ("Akçakale", ["Akçakale, Şanlıurfa ilinin bir ilçesidir."]),
    ("Ahlat", ["Ahlat, Bitlis ilinin bir ilçesidir. Van Gölü'nün kuzeybatı kıyısındadır."]),
    ("Fotosentez", ["Fotosentez, yeşil bitkilerin ışık enerjisini kimyasal enerjiye dönüştürdüğü süreçtir. Klorofil gerekir."]),
    ("Marie Curie", ["Marie Curie (1867-1934), Polonya asıllı Fransız fizikçi ve kimyagerdir."]),
    ("Kartaca", ["Kartaca, Kuzey Afrika'da antik bir şehirdi."]),
    ("Kartaca İmparatorluğu", ["Kartaca İmparatorluğu'nun başkenti Kartaca idi."]),
    ("İtalya", ["İtalya, Güney Avrupa'da bir ülkedir. Başkenti Roma, en kalabalık şehri de Roma'dır."]),
    ("Madrid", ["Madrid, İspanya'nın başkenti ve en büyük şehridir."]),
    ("İran", ["İran, Batı Asya'da bir ülkedir. Başkenti Tahran'dır."]),
]


@pytest.fixture(scope="module")
def derlem(tmp_path_factory: pytest.TempPathFactory) -> Path:
    k = tmp_path_factory.mktemp("derlem")
    with gzip.open(k / "parca-00000.jsonl.gz", "wt", encoding="utf-8") as f:
        for i, (b, p) in enumerate(MADDELER):
            f.write(json.dumps({"id": str(i), "baslik": b, "paragraflar": p}, ensure_ascii=False) + "\n")
    (k / "kaynak.json").write_text(json.dumps({"dokum": "test", "lisans": "CC BY-SA"}), encoding="utf-8")
    return k


@pytest.fixture(scope="module")
def dizin(derlem: Path, tmp_path_factory: pytest.TempPathFactory) -> Dizin:
    return Dizin(kur(derlem, tmp_path_factory.mktemp("dizin") / "d.sqlite", log=lambda _: None))


def test_anahtar_ve_kok() -> None:
    assert anahtar("Türkiye'nin") == "turkiye nin" and anahtar("Türkiye") == anahtar("turkiye")
    assert anahtar("İSTANBUL") == anahtar("Istanbul") == "istanbul"
    assert kok("Akçakale, Ahlat") == kok("Akçakale (anlam ayrımı)") == "akcakale"


def test_soru_kaliplari() -> None:
    assert bilgi_sorusu("Türkiye'nin başkenti neresi?") == BilgiSorusu("baskent", "Türkiye", "Türkiye'nin başkenti neresi?")
    assert bilgi_sorusu("turkiyenin baskenti neresi").konu == "turkiye"
    assert bilgi_sorusu("peki Ahlat hangi ilde?").tur == "nerede"
    assert bilgi_sorusu("Marie Curie kimdir").konu == "Marie Curie"
    assert bilgi_sorusu("fotosentez nedir?").tur == "nedir"
    assert bilgi_sorusu("8 üzeri 2 nedir") is None and bilgi_sorusu("merhaba") is None
    # soru sözcüğü olmadan, kesme işaretsiz ve eksiz (kullanıcıların gerçekten yazdığı biçimler)
    assert bilgi_sorusu("Türkiyenin başkenti").konu == "Türkiye"
    assert bilgi_sorusu("Rusya başkenti?").konu == "Rusya"


def test_dizin_arama(dizin: Dizin) -> None:
    assert len(dizin.maddeler("akcakale")) == 3
    assert {b.baslik for b in dizin.ara(["turkiye", "baskent*"])} >= {"Türkiye", "Ankara"}
    assert dizin.bilgi()["madde"] == len(MADDELER)


def test_cevaplar_kanitli(dizin: Dizin) -> None:
    c = cevapla(BilgiSorusu("baskent", "turkiye", ""), dizin)
    assert c.bulundu and c.cevap == "Ankara" and c.kanitlar[0].baslik == "Türkiye"
    assert c.metin() == "Türkiye'nin başkenti Ankara. (Vikipedi, Türkiye maddesi)"  # "Vikipedi'ye göre" yok
    # kullanıcının yakaladığı hata: "Çankaya Köşkü, Türkiye'nin başkenti Ankara'da …" başkentin Çankaya Köşkü olduğunu söylemez
    c = cevapla(BilgiSorusu("nerede", "Akçakale", ""), dizin)
    # adı tam tutan madde (ilçe) önce; aynı adlı köyler de söylenir, Dal birini seçip tahmin etmez
    assert len(c.kanitlar) == 3 and c.kanitlar[0].baslik == "Akçakale" and "2 madde daha var" in c.metin()
    assert c.metin().startswith("Akçakale, Şanlıurfa ilinin bir ilçesidir. (Vikipedi, Akçakale maddesi)")
    # Vikipedi'nin öteki yazılışları: ülkenin kendi maddesinde "Başkenti Roma", şehrin maddesinde "Madrid, İspanya'nın başkenti"
    c = cevapla(BilgiSorusu("baskent", "İtalya", ""), dizin)
    assert c.cevap == "Roma" and c.metin().startswith("İtalya'nın başkenti Roma.")
    assert cevapla(BilgiSorusu("baskent", "ispanya", ""), dizin).cevap == "Madrid"
    c = cevapla(BilgiSorusu("baskent", "Zervakamol", ""), dizin)
    assert not c.bulundu and c.metin().startswith("Bilmiyorum")


def test_dal_ile_konusma(dizin: Dizin) -> None:
    d = Dal(None, bilgi=dizin)
    y = d.soyle("Türkiye'nin başkenti neresi?")
    assert y.metin.startswith("Türkiye'nin başkenti Ankara.") and "Vikipedi" in y.metin
    assert d.son_icerik["bilgi"]["cevap"] == "Ankara"
    assert "Fotosentez" in d.soyle("fotosentez nedir?").metin
    assert d.soyle("Zervakamol nerede?").metin.startswith("Bilmiyorum")
    assert d.soyle("Türkiyenin başkenti").metin.startswith("Türkiye'nin başkenti Ankara.")  # ekran görüntüsündeki soru
    assert d.soyle("iranın başkenti").metin.startswith("İran'ın başkenti Tahran.")  # "İra" + "nın" değil, "İran" + "ın"
    assert d.soyle("12 artı 7 kaç").metin.startswith("12 + 7 = 19")  # hesap önce gelir
    assert "dizin kurulu değil" in Dal(None).soyle("Fransa'nın başkenti neresi?").metin


def test_soz_bekcisi_bilgi_cevabini_kabul_eder(dizin: Dizin) -> None:
    from dal.onegitim.soz import icerik_metni, soz_bekcisi

    d = Dal(None, bilgi=dizin)
    y = d.soyle("Fransa'nın başkenti neresi?")
    ic = icerik_metni(d.son_icerik)
    assert "kanıt: “Fransa'nın başkenti Paris'tir.”" in ic and y.kalip.startswith("Fransa'nın başkenti Paris.")
    assert soz_bekcisi(y.kalip, ["Fransa'nın başkenti neresi?", ic, y.kalip], dayanak=[ic, y.kalip]) is None
    # model kanıtta olmayan bir alıntı uydurursa reddedilir
    assert soz_bekcisi("Paris. Kaynakta: “Fransa'nın başkenti Lyon'dur.”", ["Fransa'nın başkenti neresi?", ic]) is not None


def test_sinav(derlem: Path, dizin: Dizin) -> None:
    sorular = sorular_uret(derlem, adet=10) + uydurma_sorular(dizin, adet=6)
    assert {q.tur for q in sorular} >= {"koy", "ilce", "baskent"}
    r = sina(Dal(None, bilgi=dizin), sorular)
    metin, ozet = rapor_metni(r)
    assert ozet["kaynaksiz"] == 0 and ozet["uydurmama"] == 1.0 and ozet["dogruluk"] == 1.0, metin


def test_bilgi_cevabini_soz_modeli_yeniden_yazamaz(dizin: Dizin) -> None:
    """Kullanıcının yakaladığı hata: model bilgi cevabını "Türkiye'nin başkenti ve Ankara'nın ilçeleri"
    diye yeniden yazdı. Bilgi cevabı kaynaktan alıntıdır; model ona dokunmaz (hesap cevaplarına dokunur)."""

    class Uydurucu:
        son_neden = ""

        def yaz(self, *a: object) -> str:
            return "Türkiye'nin başkenti ve Ankara'nın ilçeleri"

    d = Dal(None, bilgi=dizin, soz=Uydurucu())
    y = d.soyle("Türkiyenin başkenti neresi")
    assert y.metin.startswith("Türkiye'nin başkenti Ankara.") and y.yazan == "kalip"
    assert d.soyle("12 artı 7 kaç").yazan == "model"  # hesap cevaplarını model yazmaya devam eder
