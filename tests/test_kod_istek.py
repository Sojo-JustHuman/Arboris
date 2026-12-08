"""Sohbetten kod istekleri: örnekler ayıklanır, program kurulup doğrulanır; örnek yoksa uydurulmaz."""

from __future__ import annotations

from dal.dil.anlayicilar import hazirla
from dal.dil.sohbet import Dal
from dal.kod.istek import kod_istegi


def test_istek_tanima() -> None:
    k = kod_istegi("bana pythonda bir hesap makinesi yap")
    assert k is not None and k.dil == "Python" and not k.ornekler
    k = kod_istegi("python'da şunu yaz: (3, 4) -> 7; (10, 5) -> 15; (0, 2) -> 2")
    assert k is not None and k.ornekler == (((3, 4), 7), ((10, 5), 15), ((0, 2), 2))
    k = kod_istegi("[1, 2] → 3, [] → 0 için fonksiyon yaz")
    assert k is not None and k.ornekler == ((([1, 2],), 3), (([],), 0))
    k = kod_istegi("f(2)=4, f(3)=6 kodunu yaz")
    assert k is not None and k.ornekler == (((2,), 4), ((3,), 6))
    assert kod_istegi("4 -> doğru, 7 -> yanlış python").ornekler[1] == ((7,), False)  # type: ignore[union-attr]
    assert kod_istegi("rust'ta kod yaz").dil == "Rust"  # type: ignore[union-attr]
    for degil in ("47 çarpı 36 kaç", "Türkiye'nin başkenti neresi", "programı nasıl buldun", "nasıl buldun"):
        assert kod_istegi(degil) is None, degil
    assert kod_istegi("(1, 2) -> 3; 4 -> 5 python").sorun  # type: ignore[union-attr]  # girdi sayısı tutarsız


def test_sohbette_kod() -> None:
    d = Dal(None, anlayicilar=hazirla("yok")[0])
    y = d.soyle("bana pythonda bir hesap makinesi yap")
    assert "uydurmayacağım" in y.metin and "```python" not in y.metin  # örneksiz: dürüst cevap + yol
    y = d.soyle("python'da şunu yaz: (3, 4) -> 7; (10, 5) -> 15; (0, 2) -> 2")
    assert "```python" in y.metin and "return (a + b)" in y.metin and y.bilgi and y.bilgi["bulundu"]
    assert "kum havuzunda" in y.metin  # gerçek Python'da doğrulandı
    y = d.soyle("1 -> 7, 2 -> 1, 3 -> 99, 4 -> 5 python kodu yaz")
    assert y.metin.startswith("**Bulamadım.**") and y.bilgi and not y.bilgi["bulundu"]
    assert d.soyle("12 artı 7 kaç").metin.startswith("12 + 7 = 19")  # hesap etkilenmez


def test_talimat_kodun_sonunda() -> None:
    from dal.kod.istek import acikla_istegi

    kod = "def f(x):\n    return x * 2\n"
    r = acikla_istegi(kod + "\nbu kodu açıkla")
    assert r is not None and r.kaynak.strip() == kod.strip()
    r = acikla_istegi("bu kodu açıkla\n" + kod)
    assert r is not None and r.kaynak.strip() == kod.strip()
    assert acikla_istegi("12 artı 7 kaç") is None
