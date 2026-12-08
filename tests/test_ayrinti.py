"""“Daha detaylı açıkla”: aynı cevap yeniden yapıştırılmaz; konu cümlede de söylenebilir."""

from __future__ import annotations

from dal.dil.sohbet import Dal


def _konus(*mesajlar: str) -> list[str]:
    d = Dal(None)
    return [d.soyle(m).metin for m in mesajlar]


def test_ayni_ayrinti_iki_kez_yapistirilmaz() -> None:
    ilk, a1, a2, py, py2 = _konus("ne yapabiliyorsun", "açıkla", "daha detaylı açıkla", "python", "açıkla")
    assert a1 != ilk and a1.startswith("Biraz daha açayım")
    assert a2 != a1 and "Hangisini daha derin anlatayım" in a2
    assert py.startswith("**Python, içeriden.**")
    assert py2 != py and "tekrar etmeyeyim" in py2
    k = _konus("sen kimsin", "açıkla", "açıkla")
    assert len(set(k)) == 3


def test_konusu_cumlede_soylenmis_ayrinti() -> None:
    assert _konus("ne yapabildiğini açıkla")[0].startswith("Biraz daha açayım")
    assert _konus("python kısmını detaylı anlat")[0].startswith("**Python, içeriden.**")
    assert _konus("hafıza nasıl çalışıyor açıklar mısın")[0].startswith("**Hafıza, içeriden.**")
    # bağlam yokken tek sözcük bölüm sayılmaz; hesap açıklaması bozulmaz
    assert not _konus("hesap")[0].startswith("**Hesap")
    assert "doğrulayıcıyla" in _konus("12 çarpı 7", "hesabı açıkla")[1]
