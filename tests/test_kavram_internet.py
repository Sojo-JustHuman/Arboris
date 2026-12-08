"""Sade cümleyle internetten kavram öğrenmek: "en büyüğü bulmayı öğren" → belge → aday → onay → öğrenildi."""

from __future__ import annotations

from typing import Any

from dal.core.birikim import Birikim, Parca
from dal.internet import kavram as kv

SAYFA = """<html><body>
<dl class="py function"><dt class="sig sig-object py" id="max"><span>max</span></dt>
<dd><p>Bir yineleyicinin veya birden fazla parametrenin en büyük elementini döndürür.</p><p>Ek.</p></dd></dl>
<dl class="py function"><dt class="sig sig-object py" id="len"><span>len</span></dt>
<dd><p>Bir objenin uzunluğunu (element sayısını) döndürür.</p></dd></dl>
<dl class="py method"><dt class="sig sig-object py" id="str.upper"><span>upper</span></dt>
<dd><p>Bütün harfleri büyük harfe dönüştürülmüş bir kopyasını döndürür.</p></dd></dl>
<dl class="py function"><dt class="sig sig-object py" id="reversed"><span>reversed</span></dt>
<dd><p>Return a reverse iterator.</p></dd></dl>
</body></html>"""


def _tas(yapi: str, giris: str, donus: str, ornekler: list[Any]) -> Parca:
    from dal.kod.taslar import tas_adi

    ad = tas_adi(yapi, (giris,), yapi == "reversed")
    return Parca("kod", ad, ("g0",), ["__py__", yapi], (giris,), donus, f"Python'un `{yapi}` yapısı", "atlas",
                 ornekler=ornekler)


TASLAR = [_tas("max", "liste", "sayi", [[[[3, 1, 2]], 3], [[[5, 2, 8, 1]], 8]]),
          _tas("len", "liste", "sayi", [[[[3, 1, 2]], 3], [[[]], 0]]),
          _tas("str.upper", "metin", "metin", [[["abc"], "ABC"], [["a"], "A"]]),
          _tas("reversed", "liste", "liste", [[[[1, 2]], [2, 1]], [[[]], []]])]


def test_sade_istekten_kavram() -> None:
    assert kv.kavram_istegi("en büyüğü bulmayı öğren") == "en büyük"
    assert kv.kavram_istegi("listeyi ters çevirmeyi öğren") == "ters"
    assert kv.kavram_istegi("eleman sayısını bulmayı öğrenir misin") == "eleman sayısı"
    assert kv.kavram_istegi("python belgesinden öğren: statistics") is None
    assert kv.kavram_istegi("12 çarpı 7") is None


def test_turkce_belgeden_aday_ve_onayla_ogrenme() -> None:
    from dal.kod.ogretim import Ogretim

    tanimlar = kv.tanimlari_oku(SAYFA)
    assert tanimlar["max"].startswith("Bir yineleyicinin") and "Ek." not in tanimlar["max"]
    aday = kv.adaylar("en büyük", tanimlar, TASLAR)
    assert [t.ad.split("|")[2] for t, _ in aday] == ["max"]  # "büyük harf" değil: "en" de aranır
    assert [t.ad.split("|")[2] for t, _ in kv.adaylar("eleman sayısı", tanimlar, TASLAR)] == ["len"]
    assert kv.adaylar("ters", tanimlar, TASLAR) == []  # çevirisi İngilizce: örnek istenir
    metin = kv.aday_metni(kv.Bekleyen("en büyük", aday))
    assert "**`max`**" in metin and "`[3, 1, 2]` → `3`" in metin and "evet" in metin

    og = Ogretim(Birikim(), taslar=False)
    for t in TASLAR:
        og.birikim.parcalar[(t.alan, t.ad)] = t
    c = og.bagla("en büyük", aday[0][0], "belge")
    assert "`max` demek" in c.metin and "return max(x)" in c.kod
    # artık cümlede kullanılır
    y = og.cevapla("listedeki en büyük sayıyı bul")
    assert y is not None and "max(x)" in y.kod


def test_ana_pencerede_iki_yolu_soyler() -> None:
    from dal.kod.ogretim import Ogretim

    y = Ogretim(Birikim(), taslar=False).cevapla("sıralamayı öğren")
    assert y is not None and "İnternetli sohbette" in y.metin and "sıralama şu demek" in y.metin


def test_internetli_pencerede_istek_onay_ve_red(monkeypatch: Any) -> None:
    """Uçtan uca (internet sahte): istek → aday → "hayır" → örnek ister; yeniden → "evet" → öğrenildi."""
    from dal.internet import yardimci
    from dal.internet.getir import Getirici
    from dal.kod import taslar as taslar_mod
    from dal.kod.ogretim import Ogretim

    adresler: list[str] = []

    def sahte_getir(self: Getirici, adres: str, en_cok: int = 0) -> tuple[bytes, str]:
        adresler.append(adres)
        return SAYFA.encode(), "text/html"

    monkeypatch.setattr(Getirici, "getir", sahte_getir)
    monkeypatch.setattr(taslar_mod, "taslar", lambda atlas: TASLAR)
    monkeypatch.setattr("dal.kod.acikla.atlas", lambda: {})
    monkeypatch.setattr(yardimci, "_TANIMLAR", None)
    monkeypatch.setattr(yardimci, "_BEKLEYEN", None)
    og = Ogretim(Birikim(), taslar=False)
    for t in TASLAR:
        og.birikim.parcalar[(t.alan, t.ad)] = t

    c = yardimci.adim("en büyüğü bulmayı öğren", None, None, lambda *a: {}, ogretim=og)  # type: ignore[arg-type]
    assert c is not None and "**`max`**" in c["metin"]
    assert all(a.startswith("https://docs.python.org/tr/") for a in adresler)
    c = yardimci.adim("hayır", None, None, lambda *a: {}, ogretim=og)  # type: ignore[arg-type]
    assert c is not None and "iki örnekle gösterebilir misin" in c["metin"]
    yardimci.adim("en büyüğü bulmayı öğren", None, None, lambda *a: {}, ogretim=og)  # type: ignore[arg-type]
    c = yardimci.adim("evet", None, None, lambda *a: {}, ogretim=og)  # type: ignore[arg-type]
    assert c is not None and "`max` demek" in c["metin"]
    assert og.bul("en büyük") is not None


def test_yan_yana_birlesim_ve_liste_bicimi_once() -> None:
    """"en büyük ile en küçüğün toplamı": iki kavram aynı girdiye, sonuçları toplanır (sıralı zincir değil).
    Aynı yapının metin ve liste biçimi varsa önce liste biçimi önerilir."""
    from dal.kod.ogretim import Ogretim

    metin_max = _tas("max", "metin", "metin", [[["abc"], "c"], [["a"], "a"]])
    liste_min = _tas("min", "liste", "sayi", [[[[3, 1, 2]], 1], [[[5, 2, 8, 1]], 1]])
    tanimlar = {"max": "en büyük elementini döndürür.", "min": "en küçük elementini döndürür."}
    taslar = [metin_max, *TASLAR, liste_min]
    aday = kv.adaylar("en büyük", tanimlar, taslar)
    assert aday[0][0].girdi_turleri == ("liste",)

    og = Ogretim(Birikim(), taslar=False)
    for t in taslar:
        og.birikim.parcalar[(t.alan, t.ad)] = t
    og.bagla("en büyük", aday[0][0])
    og.bagla("en küçük", kv.adaylar("en küçük", tanimlar, taslar)[0][0])
    c = og.cevapla("bir listedeki en büyük ile en küçüğün toplamını bulan fonksiyon yaz")
    assert c is not None and "return (en_buyuk(x) + en_kucuk(x))" in c.kod
    assert "`[3, 1, 2]` → 4" in c.metin
    c = og.cevapla("en büyük ile en küçüğün farkını ver")
    assert c is not None and "return (en_buyuk(x) - en_kucuk(x))" in c.kod
    # metin biçimiyle öğrenilmiş bir kavram toplamda kullanılamaz: söyler, yeniden öğretmeyi önerir
    og.bagla("en büyük", metin_max)
    c = og.cevapla("en büyük ile en küçüğün toplamını ver")
    assert c is not None and "metin veriyor" in c.metin and c.govde is None


SAYFA_EN = SAYFA.replace("Bir yineleyicinin veya birden fazla parametrenin en büyük elementini döndürür.",
                         "Return the largest item in an iterable.")


class _SahteTampon:
    def __init__(self) -> None:
        self.soruldu: list[str] = []

    def ingilizce_sozcukler(self, kavram: str) -> list[str]:
        self.soruldu.append(kavram)
        return ["reverse"]


def test_turkcede_yoksa_tampon_ingilizce_onerir_onay_sozluge(monkeypatch: Any, tmp_path: Any) -> None:
    """"ters çevirmeyi öğren": Türkçe çeviride reversed İngilizce kalmış → tampon "reverse" önerir → İngilizce
    belgede reversed bulunur → onay → sözlüğe girer; bir dahakine (yeni oturumda bile) tampona sorulmaz."""
    from dal.core.store import BranchStore
    from dal.internet import yardimci
    from dal.internet.getir import Getirici
    from dal.kod import taslar as taslar_mod
    from dal.kod.ogretim import Ogretim

    def sahte_getir(self: Getirici, adres: str, en_cok: int = 0) -> tuple[bytes, str]:
        return (SAYFA if "/tr/" in adres else SAYFA_EN).encode(), "text/html"

    monkeypatch.setattr(Getirici, "getir", sahte_getir)
    monkeypatch.setattr(taslar_mod, "taslar", lambda atlas: TASLAR)
    monkeypatch.setattr("dal.kod.acikla.atlas", lambda: {})

    def yeni_oturum(store: Any) -> Ogretim:
        monkeypatch.setattr(yardimci, "_TANIMLAR", None)
        monkeypatch.setattr(yardimci, "_TANIMLAR_EN", None)
        monkeypatch.setattr(yardimci, "_BEKLEYEN", None)
        og = Ogretim(Birikim(store), taslar=False)
        for t in TASLAR:
            og.birikim.parcalar[(t.alan, t.ad)] = t
        return og

    tampon = _SahteTampon()
    with BranchStore(tmp_path / "h.jsonl") as store:
        og = yeni_oturum(store)
        c = yardimci.adim("listeyi ters çevirmeyi öğren", None, None, lambda *a: {}, ogretim=og,  # type: ignore[arg-type]
                          tampon_al=lambda: tampon)
        assert c is not None and "tampon model “ters” için İngilizce “reverse”" in c["metin"]
        assert "**`reversed`**" in c["metin"] and tampon.soruldu == ["ters"]
        c = yardimci.adim("evet", None, None, lambda *a: {}, ogretim=og)  # type: ignore[arg-type]
        assert c is not None and "`reversed` demek" in c["metin"]
    with BranchStore(tmp_path / "h.jsonl") as store:  # yeni oturum, tampon yok: sözlükten
        og = yeni_oturum(store)
        c = yardimci.adim("ters çevirmeyi öğren", None, None, lambda *a: {}, ogretim=og,  # type: ignore[arg-type]
                          tampon_al=lambda: None)
        assert c is not None and "sözlüğümde “ters” için “reverse” var" in c["metin"]


def test_tampon_yalnizca_arama_sozcugu_verir() -> None:
    from dal.tampon.katman import Tampon

    class _Istemci:
        def __init__(self, cevap: str) -> None:
            self.cevap = cevap

        def sohbet(self, *a: Any, **k: Any) -> str:
            return self.cevap

    assert Tampon(_Istemci('{"sozcukler": ["Reverse", "reversed order"]}')).ingilizce_sozcukler("ters") == [
        "reverse", "reversed order"]
    # cümle, kod ya da biçimsiz cevap arama sözcüğü sayılmaz
    uzun = Tampon(_Istemci('{"sozcukler": ["x[::-1] returns a reversed copy of the list"]}'))
    assert uzun.ingilizce_sozcukler("ters") == []
    assert Tampon(_Istemci("reverse")).ingilizce_sozcukler("ters") == []
