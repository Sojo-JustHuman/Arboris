"""İnternetli sohbet: yalnızca ayrı pencerede, yalnızca bilinen kaynaklara; bak, çalıştır, karşılaştır, öğren.

Gerçek internet kullanılmaz: ``Getirici.getir`` sahte sayfalarla değiştirilir. Ana pencerenin hiçbir koşulda
internete çıkmadığı da sınanır.
"""

from __future__ import annotations

import json
from argparse import Namespace
from pathlib import Path
from typing import Any

import pytest

from dal.internet import getir as getir_modulu
from dal.internet.getir import Baglanti, Getirici, InternetHatasi
from dal.internet.pybelge import KOK, ogren_sayfa, tanimlar

# docs.python.org'un (Sphinx) yapısında küçük bir sayfa: biri tutan, biri belgeyle çelişen, biri bağlam
# isteyen tanım.
SAYFA = """<html><body>
<dl class="py function">
<dt class="sig sig-object py" id="statistics.median">
<span class="sig-prename descclassname"><span class="pre">statistics.</span></span>
<span class="sig-name descname"><span class="pre">median</span></span>
<span class="sig-paren">(</span><em class="sig-param">data</em>
<span class="sig-paren">)</span><a class="headerlink" href="#statistics.median">¶</a></dt>
<dd><p>Return the median.</p>
<div class="highlight"><pre><span class="gp">&gt;&gt;&gt; </span>median([1, 3, 5])
<span class="go">3</span>
<span class="gp">&gt;&gt;&gt; </span>median([1, 3, 5, 7])
<span class="go">4.0</span>
</pre></div></dd></dl>
<dl class="py function">
<dt class="sig sig-object py" id="statistics.mode">statistics.mode(data)</dt>
<dd><div class="highlight"><pre>&gt;&gt;&gt; mode([1, 1, 2, 3, 3, 3, 3, 4])
2
</pre></div></dd></dl>
<dl class="py function">
<dt class="sig sig-object py" id="statistics.pvariance">statistics.pvariance(data)</dt>
<dd><div class="highlight"><pre>&gt;&gt;&gt; pvariance(veri)
1.25
&gt;&gt;&gt; pvariance([1, 2, 3, 4])
1.25
</pre></div></dd></dl>
</body></html>"""


def test_belge_okuma_ve_sinama() -> None:
    ts = {t.ad: t for t in ogren_sayfa(SAYFA, KOK + "statistics.html")}
    assert ts["statistics.median"].imza == "statistics.median(data)"
    assert ts["statistics.median"].sinandi and ts["statistics.median"].tutan == 2
    # belge 2 diyor, Arboris'in çalıştırmasında 3 çıkıyor: çelişen bilgi öğrenilmez
    assert ts["statistics.mode"].celisen == 1 and not ts["statistics.mode"].sinandi
    # "veri" sayfanın başka bir yerinde tanımlı: bağlamı eksik örnek çelişki sayılmaz
    pv = ts["statistics.pvariance"]
    assert pv.tutan == 1 and pv.celisen == 0 and pv.sinandi
    adlar = [t.ad for t in tanimlar(SAYFA, "x")]
    assert adlar == ["statistics.median", "statistics.mode", "statistics.pvariance"]


def test_yan_etkili_modulun_ornegi_calistirilmaz() -> None:
    sayfa = SAYFA.replace("statistics.", "os.")
    ts = ogren_sayfa(sayfa, KOK + "os.html")
    assert all(not t.ornekler and "yan etkisi" in t.calistirilmayan for t in ts)
    tehlikeli = SAYFA.replace("median([1, 3, 5])\n", "open('x', 'w').write('1')\n")
    t = ogren_sayfa(tehlikeli, "x", "median")[0]
    assert all("open" not in o.kod for o in t.ornekler)


def test_getirici_yalnizca_izinli_yerlere() -> None:
    g = Getirici(("https://ornek.org/kitap.pdf",))
    assert g.izinli_mi("https://docs.python.org/3.13/library/re.html")
    assert g.izinli_mi("https://tr.wikipedia.org/w/api.php?x=1")
    assert g.izinli_mi("https://ornek.org/kitap.pdf")  # kullanıcının yazdığı adres
    assert not g.izinli_mi("https://ornek.org/baska.pdf")
    assert not g.izinli_mi("http://docs.python.org/3/library/re.html")  # yalnızca https
    assert not g.izinli_mi("https://kotu.example.com/")
    with pytest.raises(InternetHatasi):
        g.getir("https://kotu.example.com/")
    assert g.kayit[-1].durum == "izin yok"


@pytest.fixture
def sahte_internet(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Getirici'nin bağlandığı adresler buraya yazılır; içerik sahte sayfalardan gelir."""
    gidilen: list[str] = []
    sayfalar: dict[str, bytes] = {
        KOK + "statistics.html": SAYFA.encode(),
        "https://ornek.org/kitap.txt": "Işığın hızı sabittir. c = 3e8 m/s.".encode(),
    }

    def getir(self: Getirici, adres: str, en_cok: int = 0) -> tuple[bytes, str]:
        if not self.izinli_mi(adres):
            raise InternetHatasi("izin yok")
        gidilen.append(adres)
        if "wikipedia.org/w/api.php" in adres:
            veri = json.dumps(["mitokondri", ["Mitokondri"], [""], [""]]).encode()
        elif "wikipedia.org/api/rest_v1/page/summary/" in adres:
            veri = json.dumps(
                {
                    "title": "Mitokondri",
                    "extract": "Mitokondri, hücrenin enerji üreten organelidir. İkinci cümle. Üçüncü.",
                    "timestamp": "2025-03-01T00:00:00Z",
                    "content_urls": {"desktop": {"page": "https://tr.wikipedia.org/wiki/Mitokondri"}},
                }
            ).encode()
        elif adres in sayfalar:
            veri = sayfalar[adres]
        else:
            raise InternetHatasi(f"{adres}: 404")
        self.kayit.append(Baglanti(adres, "tamam", len(veri)))
        return veri, "text/plain"

    monkeypatch.setattr(getir_modulu.Getirici, "getir", getir)
    return gidilen


def _dal(tmp_path: Path) -> Any:
    from dal.arayuz.sunucu import _Dal

    return _Dal(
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


def test_ana_pencere_internete_cikmaz(tmp_path: Path, sahte_internet: list[str]) -> None:
    dal = _dal(tmp_path)
    for m in (
        "mitokondri nedir",
        "statistics.median ne yapar",
        "python belgesinden öğren: statistics",
        "şunu öğren https://ornek.org/kitap.txt",
    ):
        c = dal.soyle(m)
        assert "internet" not in c, m
    assert sahte_internet == []


def test_internetli_pencere(tmp_path: Path, sahte_internet: list[str]) -> None:
    dal = _dal(tmp_path)
    dal.yeni(internet=True)
    c = dal.soyle("python belgesinden öğren: statistics")
    assert c["internet"]["tur"] == "pybelge"
    assert c["internet"]["baglantilar"][0]["adres"] == KOK + "statistics.html"
    assert "`statistics.median`" in c["metin"] and "belgeyle çelişti (1):** `statistics.mode`" in c["metin"]
    assert dal.konusmalar.liste()[0]["internet"] is True

    # bilgi sorusu: yerel dizin yok → Vikipedi, kaynağıyla; öğrenilmez
    c = dal.soyle("mitokondri nedir")
    assert c["internet"]["tur"] == "vikipedi" and "hücrenin enerji üreten organelidir" in c["metin"]
    assert "Üçüncü" not in c["metin"] and "öğrenmedim" in c["metin"]
    # kaynak metne yazılmaz; cevabın üstündeki satırda görünür (lisans ve tarihiyle)
    assert "Kaynak" not in c["metin"] and "wikipedia.org/wiki" not in c["metin"]
    assert c["internet"]["kaynaklar"] == [
        {
            "adres": "https://tr.wikipedia.org/wiki/Mitokondri",
            "lisans": "CC BY-SA 4.0",
            "tarih": "2025-03-01",
            "tur": "duzenleme",
        }
    ]

    # kullanıcının verdiği adres: yalnızca o indirilir, belge hattına girer
    c = dal.soyle("şu kitabı öğren https://ornek.org/kitap.txt (açık lisanslı)")
    assert c["internet"]["tur"] == "adres" and "kitap.txt" in c["metin"]
    assert any(b["ad"] == "kitap.txt" for b in dal.belgeler.liste())

    # öğrendiği şey kalır: ana pencerede, internetsiz
    once = len(sahte_internet)
    dal.yeni()
    c = dal.soyle("statistics.median ne yapar")
    assert c["internet"]["tur"] == "ogrenilmis" and "`median([1, 3, 5])` → `3`" in c["metin"]
    assert "Kaynak" not in c["metin"] and c["internet"]["kaynaklar"][0]["adres"].endswith(
        "#statistics.median"
    )
    assert dal.soyle("median ne yapar")["internet"]["tur"] == "ogrenilmis"  # kısa adla da
    assert len(sahte_internet) == once
    harita = dal.grafik("hepsi", "")
    web = [d for d in harita["dugumler"] if d["id"].startswith("web-")]
    assert {d["etiket"] for d in web} == {"statistics.median", "statistics.pvariance"}
    assert dal.dal_sil(web[0]["id"], True)["silindi"] is True


def test_baglanamayinca_durust(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def kapali(self: Getirici, adres: str, en_cok: int = 0) -> tuple[bytes, str]:
        raise InternetHatasi("ağa ulaşılamıyor")

    monkeypatch.setattr(getir_modulu.Getirici, "getir", kapali)
    dal = _dal(tmp_path)
    dal.yeni(internet=True)
    c = dal.soyle("python belgesinden öğren: statistics")
    assert c["internet"]["tur"] == "hata" and "İnternete bağlanamadım" in c["metin"]
