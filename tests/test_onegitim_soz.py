from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import pytest

torch = pytest.importorskip("torch")

from dal.bolucu.bpe import Bolucu, egit, temel_alfabe  # noqa: E402
from dal.bolucu.on_bolme import on_parcalar  # noqa: E402
from dal.dil.ogret import Ogretmen, oturum  # noqa: E402
from dal.dil.sohbet import Dal  # noqa: E402
from dal.onegitim.model import DilAyar, DilModeli, dalm_yaz  # noqa: E402
from dal.onegitim.soz import (  # noqa: E402
    SozKodlayici,
    Yuvalar,
    genislet,
    icerik_metni,
    soz_bekcisi,
    uret,
)

METIN = ("12 artı 7 kaç eder. Sonuç 84'tür, hesapladım ve kesin. Merhaba, nasılsın? Bugün çok yoruldum. "
         "Hafızamda olgu var. Bunu anlayamadım. Görüşürüz. 3.753 ve 0,5 sayıları. 0123456789 ")


def _bolucu() -> Bolucu:
    c = Counter(on_parcalar(METIN * 3))
    k: Counter[str] = Counter("".join(t * n for t, n in c.items()))
    a = temel_alfabe(k, en_az=1)
    return Bolucu(a, egit(c.items(), a, 80))


def test_sayilar_yuvaya_iner_ve_aynen_geri_gelir() -> None:
    kod = SozKodlayici(_bolucu())
    ic = {"niyet": {"niyet": "hesap"}, "cevaplar": [{"soru": "12 * 7", "deger": "84", "yontem": "calistirma",
                                                     "kesin": True}], "olgu_sayisi": 361}
    assert icerik_metni(ic) == "niyet hesap · 12 * 7 = 84 (hesapladım, kesin) · hafızada 361 olgu"
    r = kod.girdi([("merhaba", "Merhaba!")], "12 çarpı 7 kaç", icerik_metni(ic), "12 × 7 = 84", 512)
    assert r is not None
    g, yv = r
    assert yv.yazim == ["12", "7", "84", "361"] and not set(g) & kod.rakamlar  # model hiç rakam görmez
    h = kod.hedef("Sonuç 84'tür, 12 ile 7'yi çarptım.", yv)
    assert h is not None and kod.coz(h[:-1], yv) == "Sonuç 84'tür, 12 ile 7'yi çarptım."
    assert kod.hedef("Sonuç 85.", yv) is None  # girdide olmayan sayı öğretilemez
    yv2 = Yuvalar()
    ids = kod.metin("Toplam 3.753, yarısı 0,5 ve 1.000.000", yv2)
    assert ids is not None and kod.coz(ids, yv2) == "Toplam 3.753, yarısı 0,5 ve 1.000.000"


def test_soz_bekcisi() -> None:
    assert soz_bekcisi("Sonuç seksen dört, bir de iki tane.", ["12 * 7 = 84"]) is None
    assert soz_bekcisi("Sonuç seksen beş.", ["84"]) is not None
    assert soz_bekcisi("  ", []) is not None


def test_model_girdide_olmayan_rakami_yazamaz() -> None:
    kod = SozKodlayici(_bolucu())
    torch.manual_seed(0)
    m = genislet(DilModeli(DilAyar(sozluk=kod.b.boyut, d=32, katman=1, baslik=4, baglam=512)), kod).eval()
    r = kod.girdi([], "12 artı 7", "12 + 7 = 19", "12 + 7 = 19", 512)
    assert r is not None
    for _ in range(3):
        metin, _ = uret(m, kod, r[0], r[1], en_cok=60)
        sayilar = {t for t in "".join(c if c.isdigit() else " " for c in metin).split()}
        assert sayilar <= {"12", "7", "19"}


class _Sahte:
    ad = "sahte söz"
    son_neden = ""

    def __init__(self, cevap: str | None) -> None:
        self.cevap = cevap
        self.cagrilar: list[tuple[Any, ...]] = []

    def yaz(self, onceki: Any, kullanici: str, icerik: Any, kalip: str) -> str | None:
        self.cagrilar.append((list(onceki), kullanici, icerik, kalip))
        if self.cevap is None:
            self.son_neden = "bekçi reddetti"
        return self.cevap


def test_dal_soz_modeliyle_yazar_reddedilince_kaliba_duser() -> None:
    s = _Sahte("Hemen bakıyorum, 19 çıkıyor.")
    d = Dal(None, soz=s)
    y = d.soyle("12 artı 7 kaç")
    assert y.metin == "Hemen bakıyorum, 19 çıkıyor." and y.yazan == "model" and "19" in y.kalip
    _, kullanici, icerik, kalip = s.cagrilar[0]
    assert kullanici == "12 artı 7 kaç" and icerik["cevaplar"][0]["deger"] == "19" and kalip == y.kalip
    d.soyle("merhaba")
    assert s.cagrilar[1][0] == [("12 artı 7 kaç", "Hemen bakıyorum, 19 çıkıyor.")]  # bağlam: gösterilen cevap
    s.cevap = None
    y = d.soyle("12 artı 8 kaç")
    assert y.yazan == "kalip" and y.metin == y.kalip and d.son_soz_nedeni == "bekçi reddetti"
    assert d.yazan_sayac == {"model": 2, "kalip": 1}


def test_ogretme_kalibi_ve_yazani_kaydeder(tmp_path: Path) -> None:
    o = Ogretmen(Dal(None, soz=_Sahte(None)), tmp_path / "s")
    girdi = iter(["12 artı 7 kaç", "d", "On dokuz.", "/durum"])
    cikti: list[str] = []

    def oku(_: str) -> str:
        try:
            return next(girdi)
        except StopIteration:
            raise EOFError from None

    oturum(o, oku, cikti.append)
    r = json.loads(next((tmp_path / "s").glob("*.jsonl")).read_text(encoding="utf-8").splitlines()[0])
    assert r["surum"] == 4 and r["cevabi_yazan"] == "kalip" and "19" in r["kalip"]
    assert r["ideal"] == "On dokuz."
    assert any("[kalıp: bekçi reddetti]" in c for c in cikti) and any("söz modeli yazdı" in c for c in cikti)


def test_soz_egitimi_uctan_uca_ve_kurulum(tmp_path: Path) -> None:
    from dal.dil.anlayicilar import soz_hazirla
    from dal.onegitim.__main__ import main as onegitim
    from dal.onegitim.soz import SozModeli, main

    b = _bolucu()
    b.kaydet(tmp_path / "bolucu.json")
    torch.manual_seed(0)
    taban = DilModeli(DilAyar(sozluk=b.boyut, d=32, katman=1, baslik=4, baglam=512))
    dalm_yaz(taban, tmp_path / "taban.dalm", {"adim": 0})
    # öğretme modunda birkaç konuşma
    for i in range(6):
        o = Ogretmen(Dal(None), tmp_path / "sohbet")
        girdi = iter([f"{i + 2} artı 3 kaç", "d", f"{i + 5} eder.", "merhaba", "d", "Selam, hoş geldin.",
                      "/cik"])
        oturum(o, lambda _, g=girdi: next(g), lambda _: None)  # type: ignore[misc]
    cikti = tmp_path / "soz" / "soz.dalm"
    assert main(["--taban", str(tmp_path / "taban.dalm"), "--bolucu", str(tmp_path / "bolucu.json"),
                 "--veri", str(tmp_path / "sohbet"), "--cikti", str(cikti), "--kalip-ornek", "40",
                 "--adim", "4", "--olcum-araligi", "2", "--cihaz", "cpu"]) == 0
    rapor = (tmp_path / "soz" / "soz-rapor.md").read_text(encoding="utf-8")
    assert "senin istediğin" in rapor and "Bekçiden geçen" in rapor
    sm = SozModeli(cikti, cihaz="cpu")
    d = Dal(None, soz=sm)
    y = d.soyle("12 artı 7 kaç")
    assert y.yazan in ("model", "kalip") and y.metin
    assert onegitim(["kur", "--soz", str(cikti)]) == 0
    soz, satir = soz_hazirla()
    assert soz is not None and "söz modeli" in satir


def test_dizi_ornekleri_dogrusal_ve_agac_gorunumu() -> None:
    from dal.onegitim.soz import dizi_ornekleri

    dizi = {"id": "d1", "sayfa": "Tartışma:Ankara", "konu": "Nüfus", "mesajlar": [
        {"kisi": 1, "girinti": 0, "ust": None, "metin": "Nüfus eski görünüyor."},
        {"kisi": 2, "girinti": 1, "ust": 0, "metin": "Güncelledim."},
        {"kisi": 1, "girinti": 2, "ust": 1, "metin": "Kaynak ekler misin?"},
        {"kisi": 3, "girinti": 1, "ust": 0, "metin": "Bence eski veri de kalsın."}]}
    ornekler = dizi_ornekleri(dizi)
    hedefler = [(o["ideal"], o["kullanici"]) for o in ornekler]
    # son mesaj iki görünümden: doğrusal (önceki mesaja) ve ağaç (cevap verdiği ilk mesaja)
    assert hedefler == [("Güncelledim.", "Nüfus eski görünüyor."), ("Kaynak ekler misin?", "Güncelledim."),
                        ("Bence eski veri de kalsın.", "Kaynak ekler misin?"),
                        ("Bence eski veri de kalsın.", "Nüfus eski görünüyor.")]
    assert ornekler[2]["roller"] == [("k", "Nüfus eski görünüyor."), ("k", "Güncelledim.")]
    assert ornekler[0]["sonraki"] == ["Kaynak ekler misin?", "Bence eski veri de kalsın."]
    assert ornekler[0]["icerik_metni"] == "konu: Nüfus · sayfa: Ankara"


class _Adayli(_Sahte):
    def adaylar(self, onceki: Any, kullanici: str, icerik: Any, kalip: str, k: int = 3) -> list[tuple[str, float]]:
        return [("On dokuz eder.", 2.0), ("19.", 1.0)]


def test_secmeli_ogretme(tmp_path: Path) -> None:
    from dal.dil.ogret import bicim_duzelt
    from dal.onegitim.soz import kayitlari_oku

    assert bicim_duzelt("  iyi geceler  ") == "İyi geceler." and bicim_duzelt("ılık mı?") == "Ilık mı?"
    o = Ogretmen(Dal(None, soz=_Adayli("On dokuz eder.")), tmp_path / "s")
    girdi = iter(["12 artı 7 kaç", "2", "12 artı 8 kaç", "k", "12 artı 9 kaç", "d", "yirmi bir eder",
                  "merhaba", "", "selam", "x"])
    cikti: list[str] = []

    def oku(_: str) -> str:
        try:
            return next(girdi)
        except StopIteration:
            raise EOFError from None

    oturum(o, oku, cikti.append)
    k = [json.loads(x) for x in next((tmp_path / "s").glob("*.jsonl")).read_text(encoding="utf-8").splitlines()]
    assert [r["karar"] for r in k] == ["secim", "kalip_secildi", "duzeltme", "secim"]
    assert k[0]["ideal"] == "19." and k[0]["adaylar"][0] == {"metin": "On dokuz eder.", "puan": 2.0}
    assert "20" in k[1]["ideal"] and k[2]["ideal"] == "Yirmi bir eder." and k[2]["ideal_ham"] == "yirmi bir eder"
    assert k[3]["ideal"] == "On dokuz eder."  # Enter = ilk aday
    assert k[1]["onceki"][0]["cevap"] == "19."  # bağlam seçilenle sürer
    assert o.dal.gecmis[0] == ("12 artı 7 kaç", "19.")
    assert any("bildiklerim:" in c for c in cikti) and any("anlaşılmadı" in c for c in cikti)
    rows = kayitlari_oku(tmp_path / "s")
    assert rows[0]["reddedilen"] == ["On dokuz eder."] and set(rows[1]["reddedilen"]) == {"On dokuz eder.", "19."}


def test_diyalog_ve_uygunlukla_egitim(tmp_path: Path) -> None:
    from dal.derlem.tartisma import hazirla as tartisma_hazirla
    from dal.onegitim.soz import SozModeli, main
    from tests.test_derlem import dokum
    from tests.test_derlem_tartisma import KONUSMA

    sayfalar = [(f"Tartışma:Sayfa{i}", 1, None, KONUSMA.replace("Nüfus", f"Konu{i}").replace("2020", str(1990 + i)))
                for i in range(12)]
    tartisma_hazirla(dokum(tmp_path / "d.xml.bz2", sayfalar), tmp_path / "konusma", isci=1, sessiz=True)
    import gzip as _gz

    from dal.derlem.tartisma import DIZI_PARCA  # noqa: F401  (parça boyu: hepsi tek parçada)
    assert list((tmp_path / "konusma").glob("parca-*.jsonl.gz"))
    # ölçüm parçası olsun diye ikinci bir parça elle eklenir
    with _gz.open(tmp_path / "konusma" / "parca-00001.jsonl.gz", "wt", encoding="utf-8") as f, \
            _gz.open(tmp_path / "konusma" / "parca-00000.jsonl.gz", "rt", encoding="utf-8") as g:
        for satir in list(g)[:3]:
            f.write(satir)
    b = _bolucu()
    b.kaydet(tmp_path / "bolucu.json")
    torch.manual_seed(0)
    taban = DilModeli(DilAyar(sozluk=b.boyut, d=32, katman=1, baslik=4, baglam=512))
    dalm_yaz(taban, tmp_path / "taban.dalm", {"adim": 0})
    cikti = tmp_path / "soz.dalm"
    assert main(["--taban", str(tmp_path / "taban.dalm"), "--bolucu", str(tmp_path / "bolucu.json"),
                 "--veri", str(tmp_path / "yok"), "--cikti", str(cikti), "--kalip-ornek", "20",
                 "--diyalog", str(tmp_path / "konusma"), "--adim", "4", "--olcum-araligi", "2",
                 "--cihaz", "cpu"]) == 0
    rapor = (tmp_path / "soz-rapor.md").read_text(encoding="utf-8")
    assert "Uygunluk" in rapor and "Diyalog" in rapor
    sm = SozModeli(cikti, cihaz="cpu")
    assert sm.uygunluk_var
    ad = sm.adaylar([], "12 artı 7 kaç", {"cevaplar": [{"soru": "12 + 7", "deger": "19"}]}, "12 + 7 = 19", k=3)
    puanlar = [p for _, p in ad]
    assert all(p is not None for p in puanlar) and puanlar == sorted(puanlar, reverse=True)  # type: ignore[type-var]


def test_soz_egitimi_kesilip_surdurulunce_kesintisizle_ayni(tmp_path: Path) -> None:
    from dal.onegitim.soz import main, yukle

    b = _bolucu()
    b.kaydet(tmp_path / "bolucu.json")
    torch.manual_seed(0)
    dalm_yaz(DilModeli(DilAyar(sozluk=b.boyut, d=32, katman=1, baslik=4, baglam=512)), tmp_path / "taban.dalm",
             {"adim": 0})
    ortak = ["--taban", str(tmp_path / "taban.dalm"), "--bolucu", str(tmp_path / "bolucu.json"),
             "--veri", str(tmp_path / "yok"), "--kalip-ornek", "30", "--adim", "6", "--olcum-araligi", "2",
             "--cihaz", "cpu"]
    assert main([*ortak, "--cikti", str(tmp_path / "a" / "soz.dalm")]) == 0
    b_yol = tmp_path / "b" / "soz.dalm"
    assert main([*ortak, "--cikti", str(b_yol), "--kes-adim", "4"]) == 0
    assert (tmp_path / "b" / "soz.devam.pt").exists() and not b_yol.exists()  # kapandı: yalnızca ara kayıt var
    assert main([*ortak, "--cikti", str(b_yol), "--devam"]) == 0
    assert not (tmp_path / "b" / "soz.devam.pt").exists()  # bitince ara kayıt silinir
    ma, _, _ = yukle(tmp_path / "a" / "soz.dalm")
    mb, _, _ = yukle(b_yol)
    for (ad, pa), (_, pb) in zip(ma.state_dict().items(), mb.state_dict().items(), strict=True):
        assert torch.equal(pa, pb), ad


def test_bekci_genel_kanit_kurallari() -> None:
    """Ölçüm raporunda bekçiden geçen kusurlu cevaplar (v31): artık her biri reddedilir."""
    kalip = ("Bunu anlayamadım. Örnek: “on iki çarpı yedi kaç?”, “nasıl buldun?”. "
             "İstersen: hesap sorabilir, “nasıl buldun?” diyebilirsin")
    onceki = "74.085.116 × 15 = 1.111.276.740"
    girdi = ["çıkan sonuçtan 13 çıkarır mısın?", "", kalip, onceki]
    # uydurulmuş öneri: tırnak içindeki söz hiçbir girdide yok
    neden = soz_bekcisi("Bunu anlayamadım. İstersen: “yanlış, 13 kaç??” diyebilirsin.", girdi, dayanak=["", kalip])
    assert neden is not None and "tırnak" in neden
    # sayıları önceki turdan gelen ama bu turda yapılmamış hesap
    neden = soz_bekcisi(f"Bunu anlayamadım. İstersen: {onceki} diyebilirsin", girdi, dayanak=["", kalip])
    assert neden is not None and "hesap" in neden
    assert soz_bekcisi(",,, ve,,...,,", girdi) == "cevabın çoğu noktalama ya da simge"
    assert soz_bekcisi("Bunu anlayamadım, yanlış yanlış yanlış dedin", girdi) == "aynı parçayı art arda yineledi"
    # dayanağı olanlar geçer: kalıptaki öneriler, kullanıcıdan aktarılan söz, bu turun hesabı
    assert soz_bekcisi("Bunu anlayamadım. Örnek: “nasıl buldun?”.", girdi, dayanak=["", kalip]) is None
    assert soz_bekcisi('Bence de "küçürek öykü" olarak anılıyor.', ['"küçürek öykü" denmiyor mu?']) is None
    hesap = "58.773,85 + 8 = 58.781,85  (hesapladım ve hafızama yazdım)"
    assert soz_bekcisi(hesap, ["sonuc arti 8 kac eder", "", hesap], dayanak=["", hesap]) is None


def test_egitim_bitince_olcut_saglanirsa_kendiliginden_kurulur(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Söz modeli aşamasının "bitti" ölçütü: ölçümde bekçiden geçen oran yeterliyse model Dal'a bağlanır."""
    import dal.onegitim.soz as soz
    from dal.dil.anlayicilar import soz_hazirla

    b = _bolucu()
    b.kaydet(tmp_path / "bolucu.json")
    torch.manual_seed(0)
    dalm_yaz(DilModeli(DilAyar(sozluk=b.boyut, d=32, katman=1, baslik=4, baglam=512)), tmp_path / "taban.dalm",
             {"adim": 0})
    ortak = ["--taban", str(tmp_path / "taban.dalm"), "--bolucu", str(tmp_path / "bolucu.json"),
             "--veri", str(tmp_path / "yok"), "--kalip-ornek", "30", "--adim", "2", "--olcum-araligi", "2",
             "--cihaz", "cpu", "--kur-klasoru", str(tmp_path / "kurulu")]
    kurulu = tmp_path / "kurulu" / "soz.dalm"

    monkeypatch.setattr(soz, "KURULUM_ORANI", 1.01)  # sağlanamaz
    assert soz.main([*ortak, "--cikti", str(tmp_path / "a" / "soz.dalm")]) == 0
    assert "Ölçüt sağlanmadı" in (tmp_path / "a" / "soz-rapor.md").read_text(encoding="utf-8")
    assert not kurulu.exists()

    monkeypatch.setattr(soz, "KURULUM_ORANI", 0.0)
    assert soz.main([*ortak, "--cikti", str(tmp_path / "b" / "soz.dalm"), "--kurma"]) == 0
    assert "--kurma" in (tmp_path / "b" / "soz-rapor.md").read_text(encoding="utf-8") and not kurulu.exists()

    assert soz.main([*ortak, "--cikti", str(tmp_path / "c" / "soz.dalm")]) == 0
    assert "model Dal'a kuruldu" in (tmp_path / "c" / "soz-rapor.md").read_text(encoding="utf-8")
    assert kurulu.exists() and "Kurulum" in (tmp_path / "kurulu" / "soz-rapor.md").read_text(encoding="utf-8")
    model, satir = soz_hazirla(str(kurulu), "cpu")
    assert model is not None and "cpu" in satir


def test_bekci_bicim_kurallari_ve_kalip_cevaplari_her_zaman_gecer() -> None:
    """v32 raporunda bekçiden geçen bozuk biçimler artık reddedilir; Dal'ın kendi kalıp cevapları ise hep geçer."""
    from dal.onegitim.soz import icerik_metni, kalip_ornekleri

    girdi = ["nasıl buldun? ne yapabiliyorsun?"]
    assert soz_bekcisi("Örnek: “nasıl buldun?””,” İstersen: işlemi yaz.", girdi) == "tırnak ya da parantez dengesiz"
    assert soz_bekcisi("Örnek: “nasıl buldun?” ( “ne yapabiliyorsun?” İstersen", girdi) == "tırnak ya da parantez dengesiz"
    assert soz_bekcisi("Kişi 21, Kişi", ["x"]) == "cevapta addan başka söz yok"
    assert soz_bekcisi("Kişi 3'ün dediği gibi, bu maddede sorun yok.", ["x"]) is None
    assert soz_bekcisi("Sevindim.", ["x"]) is None
    for k in kalip_ornekleri(600, 1):
        ic = icerik_metni(k["icerik"])
        assert soz_bekcisi(k["kalip"], [k["kullanici"], ic, k["kalip"]], dayanak=[ic, k["kalip"]]) is None, k["kalip"]


def test_alinti_yuvalari_kodu_birebir_tasir() -> None:
    kod = SozKodlayici(_bolucu())
    kalip = ("Kodu açıkladım: `x.sort()` yerinde değiştirir, `IndexError` verebilir.\n"
             "```python\ndef f(x):\n    return sorted(x)[1]  # 2 eleman gerek\n```")
    r = kod.girdi([], "bunu açıkla", "", kalip, 512)
    assert r is not None
    _, yv = r
    assert yv.alinti_yazim[0] == "`x.sort()`" and yv.alinti_yazim[2].startswith("```python")
    assert "2" not in yv.yazim  # kodun içindeki sayılar sayı yuvasına inmez, kodla birlikte taşınır
    hedef = "Dikkat: `IndexError` verebilir. Kod şu:\n" + yv.alinti_yazim[2]
    h = kod.hedef(hedef, yv)
    assert h is not None and kod.coz(h[:-1], yv) == hedef
    assert kod.hedef("Şunu dene: `y.pop()`", yv) is None  # girdide olmayan kod yazılamaz
    eski = SozKodlayici(_bolucu(), alinti=False)  # sürüm 1 modeller eskisi gibi
    assert eski.boyut == kod.boyut - 16 and eski.hedef("Sonuç `x`", Yuvalar()) is not None


def test_bekci_alintilari_korur() -> None:
    blok = "```python\nprint(1)\n```"
    kalip = f"Şunu yazdım:\n{blok}\n`ZeroDivisionError` verebilir."
    assert soz_bekcisi(f"Buyrun:\n{blok}\nDikkat, `ZeroDivisionError` verebilir.", ["yaz", kalip], dayanak=[kalip]) is None
    assert "atladı" in (soz_bekcisi("Buyrun, yazdım.", ["yaz", kalip], dayanak=[kalip]) or "")
    assert "girdide olmayan bir kod" in (soz_bekcisi(f"{blok} `ZeroDivisionError` `os.remove()`", ["yaz", kalip],
                                                      dayanak=[kalip]) or "")
