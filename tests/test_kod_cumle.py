"""Cümleden program: örneksiz kurma, bilinmeyen sözcükte uydurmama, onayla saklama, tampon tarifi."""

from __future__ import annotations

from argparse import Namespace
from pathlib import Path
from typing import Any

import pytest

from dal.kod.cumle import calistir, cumleden, tariften

L = [[3, 9, 2], [5], [-4, -1, 8], [2, 4, 6, 1, 4]]


def _dogru(cumle: str, f: Any, girdiler: list[Any]) -> None:
    y = cumleden(cumle)
    assert y.program is not None, (cumle, y.bilinmeyen, y.neden)
    for x in girdiler:
        x = x if isinstance(x, tuple) else (x,)
        assert calistir(y.program, x) == (True, f(*x)), (cumle, x, y.kod)


@pytest.mark.parametrize(("cumle", "f", "girdiler"), [
    ("listedeki en küçük sayının iki katını veren program yaz", lambda x: min(x) * 2, L),
    ("listedeki sayıların çarpımı ile toplamının farkını bulan program yaz",
     lambda x: __import__("math").prod(x) - sum(x), L),
    ("her sayıya 2 ekleyen program yaz", lambda x: [v + 2 for v in x], L),
    ("listedeki çift veya 5'ten büyük sayıları listeleyen program yaz",
     lambda x: [v for v in x if v % 2 == 0 or v > 5], L),
    ("listedeki çift olmayan sayıların sayısını bulan program yaz", lambda x: sum(v % 2 for v in x), L),
    ("listedeki 3'e bölünen sayıları silen program yaz", lambda x: [v for v in x if v % 3], L),
    ("listede negatif sayı var mı diye bakan program yaz", lambda x: min(x) < 0, L),
    ("listedeki sayıları büyükten küçüğe sırala ve ilk 3 sayıyı ver, python", lambda x: sorted(x)[::-1][:3], L),
    ("1'den n'e kadar olan tek sayıların karelerinin toplamını bulan program yaz",
     lambda n: sum(v * v for v in range(1, n + 1, 2)), [1, 4, 9]),
    ("bir sayının 7'ye bölünüp bölünmediğini söyleyen program yaz", lambda n: n % 7 == 0, [14, 15, 0]),
    ("bir metindeki harf sayısını bulan program yaz", len, ["kalem", "a"]),
    ("yazıda kaç kelime var, bulan program yaz", lambda s: len(s.split()), ["bir iki üç", "tek"]),
    ("cümledeki 3 harften uzun kelimeleri listeleyen program yaz",
     lambda s: [k for k in s.split() if len(k) > 3], ["ev araba göl kalem"]),
    ("iki sayının en büyük ortak bölenini bulan program yaz", __import__("math").gcd, [(12, 18), (0, 5), (7, 3)]),
    ("a ile b'nin toplamının karesini veren program yaz", lambda a, b: (a + b) ** 2, [(1, 2), (-3, 1)]),
    ("n'in karesi ile m'nin karesinin toplamını bulan program yaz", lambda n, m: n * n + m * m, [(1, 2), (3, 4)]),
    ("sayı 3'e bölünüyorsa Fizz, 5'e bölünüyorsa Buzz, değilse sayının kendisini veren program yaz",
     lambda n: "Fizz" if n % 3 == 0 else "Buzz" if n % 5 == 0 else n, [3, 5, 15, 7]),
    ("sayı 10'dan büyükse \"çok\", değilse \"az\" yazan program yaz", lambda n: "çok" if n > 10 else "az", [10, 11]),
])
def test_cumleden_program(cumle: str, f: Any, girdiler: list[Any]) -> None:
    _dogru(cumle, f, girdiler)


@pytest.mark.parametrize(("cumle", "sozcuk"), [
    ("listedeki en uzun zikzak seriyi bulan program yaz", "zikzak"),
    ("bir kitabı özetleyen program yaz", "kitabı"),
    ("listedeki çift sayıların medyanını bulan program yaz", "medyanını"),
])
def test_bilmedigi_sozcukte_uydurmaz(cumle: str, sozcuk: str) -> None:
    y = cumleden(cumle)
    assert y.program is None and sozcuk in y.bilinmeyen


@pytest.mark.parametrize("cumle", [
    "sayı 10'dan büyükse çok yazan program yaz",  # değilse ne olacak?
    "listedeki sayıların toplamı ile çarpımını bulan program yaz",  # iki değerle ne yapılacak?
    "bir program yaz", "bir sayıyı bulan program yaz"])
def test_eksik_cumlede_uydurmaz(cumle: str) -> None:
    assert cumleden(cumle).program is None


HESAP = {"girdiler": {"a": "sayı", "b": "sayı", "islem": "işaret"},
         "kurallar": [["islem +", "a + b"], ["islem -", "a - b"], ["islem *", "a * b"], ["islem /", "a / b"],
                      ["değilse", "bilinmeyen işlem"]]}


def test_tariften_program() -> None:
    y = tariften(HESAP)
    assert y.program is not None
    assert calistir(y.program, (6, 3, "/")) == (True, 2.0) and calistir(y.program, (6, 3, "-")) == (True, 3)
    assert calistir(y.program, (6, 3, "?")) == (True, "bilinmeyen işlem")
    y = tariften({"girdiler": {"a": "sayı"}, "kurallar": [["a % 4 == 0 ve a % 100 != 0", "evet"], ["değilse", "hayır"]]})
    assert y.program is not None and calistir(y.program, (1900,)) == (True, "hayır")
    for bozuk in ({}, {"girdiler": {"a": "sayı"}, "kurallar": []}, {"girdiler": {"a": "ağaç"}, "kurallar": [["", "a"]]},
                  {"girdiler": {"a": "sayı"}, "kurallar": ["a"]},
                  {"girdiler": {"a": "sayı"}, "kurallar": [["", "__import__('os')"]]}):
        assert tariften(bozuk).program is None


def _sunucu(tmp: Path) -> Any:
    from dal.arayuz.sunucu import _Dal

    return _Dal(Namespace(anlama_modeli="yok", soz_modeli="yok", soz_cihaz=None, bilgi="yok", gecici=False,
                          hafiza=str(tmp / "h.jsonl"), konusmalar=str(tmp / "k"), belgeler=str(tmp / "b.sqlite")))


def test_sohbette_onayla_saklanir(tmp_path: Path) -> None:
    d = _sunucu(tmp_path).dal
    assert "```python" in d.soyle("listedeki çift sayıların çarpımını bulan program yaz").metin
    assert not d.ogretim.programlar()  # onaysız hiçbir şey saklanmaz
    assert "adı … olsun" in d.soyle("doğru").metin and not d.ogretim.programlar()
    assert "Sakladım" in d.soyle("adı çiftlerin çarpımı olsun").metin
    y = _sunucu(tmp_path).dal.soyle("bana çiftlerin çarpımı yap")  # yeniden açılınca da durur
    assert "hepsini_carp" in y.metin and "senin onayınla" in y.metin


def test_ingilizce_istek_turkce_okunmaz(tmp_path: Path) -> None:
    d = _sunucu(tmp_path).dal
    for s in ("make me a calculator in python", "write a program that finds the largest number in a list"):
        y = d.soyle(s)
        assert "bilmiyorum" not in y.metin and not (y.bilgi or {}).get("tarif_konu"), s


def test_sohbette_duzeltme(tmp_path: Path) -> None:
    d = _sunucu(tmp_path).dal
    d.soyle("iki sayının farkını bulan program yaz")
    assert "örnek daha" in d.soyle("yanlış, (3, 8) -> 11").metin
    y = d.soyle("(9, 2) -> 11, (4, 4) -> 8, (1, 6) -> 7")
    assert "a + b" in y.metin and not d.ogretim.programlar()


class _Istemci:
    model = "sahte"


class _Tampon:
    istemci = _Istemci()

    def __init__(self) -> None:
        self.soruldu: list[str] = []

    def tarif(self, konu: str) -> dict[str, Any] | None:
        self.soruldu.append(konu)
        return HESAP if konu == "hesap makinesi" else None


def test_tampon_tarif_eder_arboris_yazar(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    s, t = _sunucu(tmp_path), _Tampon()
    monkeypatch.setattr(s, "_tampon", lambda: t)
    c = s._sohbet("bana hesap makinesi yap", None)
    assert c["tampon"]["tarif"] == "hesap makinesi" and "def f(a, b, islem)" in c["metin"]
    assert "tampon model" in c["metin"] and not s.dal.ogretim.programlar()
    assert not (tmp_path / "tampon_tarifleri.json").exists()  # varsayılan: tarif saklanmaz
    assert "Sakladım" in s._sohbet("doğru", None)["metin"]
    c = s._sohbet("bana hesap makinesi yap", None)  # artık tampona gerek yok
    assert t.soruldu == ["hesap makinesi"] and "hesap_makinesi" in c["metin"] and "tampon model tarif" in c["metin"]
    assert "veremedi" in s._sohbet("bana uçan halı programı yap", None)["metin"]


def test_tarif_saklamak_secime_bagli(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    s, t = _sunucu(tmp_path), _Tampon()
    s.ayar_yolu = tmp_path / "ayarlar.json"
    monkeypatch.setattr(s, "_tampon", lambda: t)
    assert s.tampon_ayarla({"tarif_sakla": True})["tarif_sakla"]
    s._sohbet("bana hesap makinesi yap", None)
    assert (tmp_path / "tampon_tarifleri.json").exists() and not s.dal.ogretim.programlar()
    c = s._sohbet("bana hesap makinesi yap", None)
    assert c["tampon"]["sakli"] and len(t.soruldu) == 1
    assert s.tampon_ayarla({"tarifleri_sil": True})["tarif_sayisi"] == 0
