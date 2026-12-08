"""Tampon uydurmasın: kendi yeteneği hakkında konuşmaz, kaynak göstermez, çeviriyi eski mesajlardan doldurmaz;
yetenek ve sistem soruları tampona gitmeden Arboris'in kendi kaydıyla cevaplanır."""

from __future__ import annotations

from dal.dil.sohbet import Dal
from dal.tampon.katman import _IDDIA, _dayanakli


def test_ceviri_bu_mesaja_dayanmali() -> None:
    assert not _dayanakli("fotosentez nedir", "yok direk aroboris yani senin sisteminden bahsediyorum")
    assert _dayanakli("12 çarpı 7", "şunu bi çarpıverir misin 12 ile 7")


def test_tampon_iddia_ve_kaynak_yazamaz() -> None:
    assert _IDDIA.search("Evet, diferansiyel denklemleri anlayabilirim ve çözebilirim.")
    assert _IDDIA.search("Bu bilgiyi Vikipedi'de bitki yapısı maddesinden alıyorum.")
    assert not _IDDIA.search("Teşekkür ederim, iyiyim! Sen nasılsın?")
    assert not _IDDIA.search("Bunu henüz yapamıyorum ama hesap konusunda yardım edebilirim.")


def test_yetenek_ve_sistem_sorulari_kendi_kaydindan() -> None:
    d = Dal(None)
    y = d.soyle("difreyansiyel denklemler yapabiliyormusun").metin
    assert y.startswith("Hayır, “difreyansiyel denklemler”")
    assert d.soyle("yüzde hesaplama yaparmısın").metin.startswith("Hayır, “yüzde”")
    assert d.soyle("hesap yapabilir misin").metin.startswith("Evet")
    assert d.soyle("peki dallar tam olarak nasıl çalışıyor").metin.startswith("**Dallar, içeriden.**")
    assert d.soyle("yok direk arboris yani senin sisteminden bahsediyorum").metin.startswith("Arboris olarak")
