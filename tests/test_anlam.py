"""Konuşmadan anlam çıkarma (``dal.dil.anlam``) ve tamponun giydirmesi: söylenmeyen hiçbir şey eklenmez."""

from __future__ import annotations

import time
from argparse import Namespace
from pathlib import Path
from typing import Any

import pytest

from dal.dil.hatira import Hatiralar
from dal.kod.cumle_cevap import buyuk_is
from dal.tampon.katman import Tampon, giydirme_uygun


def _hafiza(*kayitlar: tuple[float, str]) -> Hatiralar:
    h = Hatiralar()
    for i, (zaman, metin) in enumerate(kayitlar):
        h.ekle({"id": f"k{i:03}", "baslik": "x", "olusturma": zaman, "guncel": zaman,
                "mesajlar": [{"rol": "ben", "metin": metin, "zaman": zaman}, {"rol": "o", "metin": "tamam"}]})
    return h


def _anlam(metin: str, soru: str) -> tuple[str, ...]:
    c = _hafiza((1.75e9, metin)).yanit(soru, soru.startswith(("what", "where")))
    return c.anlamlar if c is not None else ()


@pytest.mark.parametrize(("metin", "soru", "beklenen"), [
    ("kedimin adı Pamuk, çok tatlıdır", "kedimin adı ne", "kedinin adı Pamuk"),
    ("patronumun ismi Dr. Ali Kaya", "patronumun adı ne", "patronunun ismi Dr. Ali Kaya"),
    ("kızımın adı Meryem, oğlumun adı Can", "oğlumun adı ne", "oğlunun adı Can"),
    ("köpeğimin adı Karabaş değil, Zeytin", "köpeğimin adı ne", "köpeğinin adı Zeytin"),
    ("en sevdiğim yemekler mantı, baklava ve künefe", "en sevdiğim yemekler neler",
     "en sevdiğin yemekler mantı, baklava ve künefe"),
    ("en sevdiğim futbol takımı Göztepe", "en sevdiğim futbol takımı ne",
        "en sevdiğin futbol takımı Göztepe"),
    ("annemin doğum günü 5 mayıs", "annemin doğum günü ne zaman", "annenin doğum günü 5 mayıs"),
    ("İzmir'de yaşıyorum ve öğretmenim", "nerede yaşıyorum", "İzmir'de yaşıyorsun"),
    ("iki kardeşim var", "kaç kardeşim var", "iki kardeşin var"),
    ("my cat's name is Pamuk and she is lovely", "what is my cat's name?", "your cat's name is Pamuk"),
    ("I live in Izmir", "where do I live", "you live in Izmir")])
def test_anlam_cikar(metin: str, soru: str, beklenen: str) -> None:
    assert _anlam(metin, soru) == (beklenen,)


@pytest.mark.parametrize(("metin", "soru"), [
    ("sanırım kedimin adı Pamuk", "kedimin adı ne"), ("keşke kedimin adı Pamuk olsa", "kedimin adı ne"),
    ("kedimin adı Pamuk değil", "kedimin adı ne"), ("kedimin adını değiştirdim", "kedimin adı ne"),
    ("Ali kedimin adı Duman sanıyor", "kedimin adı ne"),
    ("kardeşimin kedisinin adı Boncuk", "kedimin adı ne"),
    ("babam \"kedimin adı Duman\" diye yazmış", "kedimin adı ne"), ("kedimin adı Pamuk'tu", "kedimin adı ne"),
    ("arabamın rengi soldu", "arabamın rengi ne"), ("şifrem çok uzun", "şifrem ne"),
    ("eskiden İzmir'de yaşıyordum", "nerede yaşıyorum"), ("kızım İzmir'de yaşıyor", "nerede yaşıyorum"),
    ("henüz karar vermedik", "neye karar verdik"), ("my cat's name is not Rex", "what is my cat's name")])
def test_emin_degilse_anlam_cikarmaz(metin: str, soru: str) -> None:
    assert _anlam(metin, soru) == ()


def test_kanit_altta_ve_degisen_bilgi_gorunur() -> None:
    h = _hafiza((1.70e9, "en sevdiğim renk yeşil"), (1.75e9, "artık en sevdiğim renk mavi"))
    c = h.yanit("en sevdiğim renk ne")
    assert c is not None and c.metin.startswith("Yazdığına göre en sevdiğin renk mavi. (Daha önce")
    assert "“artık en sevdiğim renk mavi”" in c.metin and "yeşil" in c.metin
    # sonradan çözemediğim bir değişiklik yazılmışsa eskisi kesin söylenmez
    h = _hafiza((1.70e9, "en sevdiğim renk yeşil"), (1.75e9, "en sevdiğim renk değişti, mor oldu"))
    c = h.yanit("en sevdiğim renk ne")
    assert c is not None and not c.anlamlar and "mor" in c.metin


def test_yarin_yazildigi_gunle_soylenir() -> None:
    c = _hafiza((1.75e9, "toplantım yarın saat 10'da")).yanit("toplantım ne zaman")
    gun = time.strftime("%d.%m.%Y", time.localtime(1.75e9))
    assert c is not None and c.metin.startswith(f"{gun} tarihinde yazdığına göre toplantın yarın saat 10'da.")


def test_kararlar_zaman_araligiyla() -> None:
    simdi = time.time()
    h = _hafiza((simdi - 40 * 86400, "yayını ertelemeye karar verdik"),
    (simdi - 7 * 86400, "logoyu zeytin yapmaya karar verdim"),
                (simdi - 5, "henüz karar vermedik"))
    c = h.yanit("geçen hafta neye karar vermiştik")
    assert c is not None and "Logoyu zeytin yapmaya karar verdin" in c.metin and "ertelemeye" not in c.metin
    c = h.yanit("neye karar vermiştik")
    assert c is not None and len(c.anlamlar) == 2 and "henüz" not in c.metin
    c = h.yanit("logo konusunda ne karar verdik")
    assert c is not None and c.anlamlar == ("logoyu zeytin yapmaya karar verdin",)
    c = h.yanit("bugün neye karar verdik")
    assert c is not None and "bulamadım" in c.metin


def test_bir_konuda_bilinenler() -> None:
    h = _hafiza((1.70e9, "kedimin adı Pamuk"), (1.71e9, "kedim balığı çok seviyor. Dün yağmur yağdı."))
    c = h.yanit("kedim hakkında ne biliyorsun")
    assert c is not None and c.anlamlar == ("kedin balığı çok seviyor",
        "kedinin adı Pamuk") and "yağmur" not in c.metin
    assert h.yanit("fotosentez hakkında ne biliyorsun") is None


# ------------------------------------------------------------------------------------------- giydirme
_A = ("kedin balığı çok seviyor", "kedinin adı Pamuk", "kedin 3 kilo")


@pytest.mark.parametrize(("yazi", "uygun"), [
    ("Kedinin adı Pamuk ve kedin 3 kilo. Ayrıca kedin balığı çok seviyor.", True),
    ("Pamuk adındaki kedin 3 kilo ve balığı çok seviyor.", True),
    ("Kedinin adı Pamuk ve kedin 4 kilo. Ayrıca kedin balığı çok seviyor.", False),  # sayı
    ("Kedinin adı Pamuk ve kedin 3 kilo. Ayrıca sevimli kedin balığı çok seviyor.", False),  # yeni söz
    ("Kedinin adı Pamuk ve kedin 3 kilo. Ayrıca kedin balığı hiç sevmiyor.", False),  # tersi
    ("Kedinin adı Pamuk ve kedin 3 kilo.", False),  # eksik
    ("Kedimin adı Pamuk ve kedim 3 kilo. Ayrıca kedim balığı çok seviyor.", False)])  # kendi ağzından
def test_giydirme_bekcisi(yazi: str, uygun: bool) -> None:
    assert giydirme_uygun(yazi, _A, "kedim hakkında ne biliyorsun") is uygun


class _Istemci:
    model = "sahte"

    def __init__(self, *cevaplar: str) -> None:
        self.cevaplar = list(cevaplar)

    def sohbet(self, *_: Any, **__: Any) -> str:
        return self.cevaplar.pop(0)


@pytest.mark.parametrize(("yazi", "giydirildi"), [
    ("Kedinin adı Pamuk ve kedin balığı çok seviyor.", True),
    ("Kedinin adı Pamuk, rengi beyaz ve balığı çok seviyor.", False)])
def test_sunucuda_kanit_altta_kalir(tmp_path: Path, yazi: str, giydirildi: bool) -> None:
    from dal.arayuz.sunucu import _Dal

    d = _Dal(Namespace(anlama_modeli="yok", soz_modeli="yok", soz_cihaz=None, bilgi="yok", gecici=False,
                       hafiza=str(tmp_path / "h.jsonl"), konusmalar=str(tmp_path / "k"),
                           belgeler=str(tmp_path / "b.sqlite")))
    d._tampon = lambda: None
    d.soyle("kedimin adı Pamuk")
    d.soyle("kedim balığı çok seviyor")
    d.yeni()
    d._tampon = lambda: Tampon(_Istemci(yazi, yazi))  # type: ignore[arg-type]
    c = d.soyle("kedim hakkında ne biliyorsun")
    assert c["metin"].startswith(yazi) is giydirildi and "beyaz" not in c["metin"]
    assert "“kedimin adı Pamuk”" in c["metin"] and c["hafiza"] is True
    assert bool(c.get("tampon")) is giydirildi


def test_oyun_istegi_taninir() -> None:
    for s in ("sayı tahmini oyunu yap", "bana yılan oyunu yazar mısın?", "e-ticaret sitesi yap",
        "make a snake game"):
        assert buyuk_is(s), s
    for s in ("oyun oynayalım", "oyun nedir", "robot yap", "hesap makinesi yap", "bu oyunu kim yaptı"):
        assert buyuk_is(s) is None, s
