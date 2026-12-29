"""Kod haritası: adlar tanıma kadar izlenir, izlenemeyen bağlantı kesin denmez, gözlem gerçeği ekler."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from dal.kod import kod_haritasi_cevap as cevap
from dal.kod.cagri_izi import KOK, modul_adi
from dal.kod.kod_haritasi import GORULDU, KESIN, OLASI, KodHaritasi, oku

PROJE = {
    "src/dal/__init__.py": "",
    "src/dal/hayvan.py": '''"""Hayvanlar."""
from dataclasses import dataclass


class Hayvan:
    """Bir hayvan."""

    def ses(self) -> str:
        return ""

    def konus(self) -> str:
        """Sesini iki kez çıkarır."""
        return self.ses() * 2


class Kedi(Hayvan):
    def ses(self) -> str:
        return "miyav"


@dataclass
class Ev:
    kedi: Kedi
    ad: str

    @property
    def ses_duzeyi(self) -> int:
        return len(self.kedi.konus())


def sahiplen(ad: str) -> Ev:
    return Ev(Kedi(), ad)
''',
    "src/dal/is_.py": '''from __future__ import annotations

from dal import hayvan as h
from dal.hayvan import Ev, sahiplen as al


def dolas(evler: list[Ev]) -> list[str]:
    return [e.kedi.ses() for e in evler]


def bilinmeyen(x):
    return x.konus()


def yazi(s: str) -> str:
    return s.strip()


def dis():
    def ic():
        return al("a")
    return ic().ses_duzeyi


TABLO = {"dolas": dolas}


def tekrar():
    e = h.sahiplen("b")
    with open("a") as d:
        d.read()
    return e.kedi


def kullanilmayan():
    return 1
''',
    "src/dal/sozlesme.py": '''from typing import Protocol


class Okur(Protocol):
    def oku(self) -> str: ...


class Dinler(Protocol):
    def oku(self) -> str: ...


class Dosya:
    def __init__(self, ad: str) -> None:
        self.ad = ad

    @classmethod
    def ac(cls, ad: str) -> "Dosya":
        d = cls(ad)
        d.denetle()
        return d

    def denetle(self) -> None:
        pass

    def oku(self) -> str:
        return self.ad

    def __contains__(self, x: str) -> bool:
        return x in self.ad


def kullan(o: Okur) -> str:
    return o.oku()


def ara(d: Dosya) -> bool:
    return "a" in d


def _son(x):
    return x[-1]


YAPILAR = {"son": _son}


def calistir(ad: str, x):
    return YAPILAR[ad](x)
''',
    "src/dal/uzak.py": '''from dal.sozlesme import YAPILAR


def uzaktan(ad: str, x):
    return YAPILAR[ad](x)
''',
    "tests/test_is.py": '''from dal.is_ import dis


def test_dis():
    assert dis() == 10
''',
}


@pytest.fixture
def proje(tmp_path: Path) -> Path:
    for ad, metin in PROJE.items():
        (tmp_path / ad).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / ad).write_text(metin, encoding="utf-8")
    return tmp_path


@pytest.fixture
def h(proje: Path) -> KodHaritasi:
    return oku(proje)


def _baglar(h: KodHaritasi, kim: str) -> dict[str, str]:
    return {b.kime.removeprefix("dal."): b.kanit for b in h.kullandiklari(f"dal.{kim}")}


TIP_YOLLARI = {  # hepsinde sonunda bir Kedi'nin sesi istenir; tip değişik yollardan taşınır
    "k: Kedi | None": "k.ses()",
    "k: Union[Kedi, None]": "k.ses()",
    "ks: list[Kedi]": "ks[1:][0].ses()",
    "ks: dict[str, Kedi]": "[x.ses() for x in ks.values()]",
    "ks: dict[int, Kedi]": "[x.ses() for _, x in ks.items()]",
    "ks: Mapping[str, Kedi]": "ks.get('a').ses()",
    "ks: set[Kedi]": "[x.ses() for x in ks.copy()]",
    "ks: list[Kedi] ": "[x.ses() for x in filter(None, ks)]",
    " ks: list[Kedi]": "[x.ses() for x in sorted(ks)]",
    " ks: list[Kedi] ": "[x.ses() for _, x in enumerate(ks)]",
    "ks: list[Kedi], a": "[x.ses() for _, x in zip(a, ks)]",
    "ks: list[Kedi],  a": "max(ks, key=a).ses()",
    "ks: list[Kedi], b": "[*ks][0].ses()",
    "ks: list[Kedi], c": "{1: x for x in ks}[c].ses()",
    "ks: list[Kedi], d": "[x for x in ks][d].ses()",
    "k: Kedi, e": "(k if e else None).ses()",
    "k: Kedi, f": "(k or f).ses()",
    "k: Kedi, g": "(g, k)[1].ses()",
    "k: Kedi, i": "replace(k, a=i).ses()",
    "k: Kedi, j": "[(m := k), m.ses()]",
    "k: 'Kedi'": "k.ses()",
    "k: tuple[int, Kedi]": "k[1].ses()",
    "k: tuple[Kedi, ...]": "k[5].ses()",
}


def test_tip_her_yoldan_tasinir(tmp_path: Path) -> None:
    kaynak = "from collections.abc import Mapping\nfrom dataclasses import replace\nfrom typing import Union\nfrom dal.hayvan import Kedi\n"
    for n, (girdi, ifade) in enumerate(TIP_YOLLARI.items()):
        kaynak += f"\n\ndef f{n}({girdi.strip()}):\n    return {ifade}\n"
    for ad, metin in {"src/dal/__init__.py": "", "src/dal/hayvan.py": PROJE["src/dal/hayvan.py"], "src/dal/yol.py": kaynak}.items():
        (tmp_path / ad).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / ad).write_text(metin, encoding="utf-8")
    h = oku(tmp_path)
    kacan = [ifade for n, ifade in enumerate(TIP_YOLLARI.values()) if _baglar(h, f"yol:f{n}").get("hayvan:Kedi.ses") != KESIN]
    assert kacan == []


def test_test_hazirligi_ve_dis_metot(tmp_path: Path) -> None:
    dosyalar = {
        "src/dal/hayvan.py": PROJE["src/dal/hayvan.py"],
        "src/dal/dis.py": "def f(x):\n    y = [1, 2]\n    return str(x).ses(), y.ses()\n",
        "tests/conftest.py": "from dal.hayvan import Kedi\n\n\ndef kedi() -> Kedi:\n    return Kedi()\n",
        "tests/test_a.py": "def test_a(kedi):\n    kedi.ses()\n",
    }
    for ad, metin in dosyalar.items():
        (tmp_path / ad).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / ad).write_text(metin, encoding="utf-8")
    h = oku(tmp_path)
    assert _baglar(h, "dis:f") == {}  # Python'un kendi türünde bizim metodumuz olamaz
    b = {x.kime: x.kanit for x in h.kullandiklari("tests.test_a:test_a")}
    assert b == {"tests.conftest:kedi": KESIN, "dal.hayvan:Kedi.ses": KESIN}


def test_yazili_tipten_dongu_degiskenine_ve_alana_iner(h: KodHaritasi) -> None:
    assert _baglar(h, "is_:dolas")["hayvan:Kedi.ses"] == KESIN


def test_baska_adla_aktarilan_ve_ic_fonksiyon(h: KodHaritasi) -> None:
    assert _baglar(h, "is_:dis.ic") == {"hayvan:sahiplen": KESIN}
    assert _baglar(h, "is_:dis") == {"is_:dis.ic": KESIN, "hayvan:Ev.ses_duzeyi": KESIN}  # parantezsiz çalışan özellik
    assert _baglar(h, "is_:tekrar") == {"hayvan:sahiplen": KESIN}


def test_miras_kesin_alt_sinifin_yazdigi_olasi(h: KodHaritasi) -> None:
    assert _baglar(h, "hayvan:Hayvan.konus") == {"hayvan:Hayvan.ses": KESIN, "hayvan:Kedi.ses": OLASI}
    assert _baglar(h, "hayvan:Ev.ses_duzeyi") == {"hayvan:Hayvan.konus": KESIN}


def test_turu_izlenemeyen_kesin_denmez_metin_metodu_karismaz(h: KodHaritasi) -> None:
    assert _baglar(h, "is_:bilinmeyen") == {"hayvan:Hayvan.konus": OLASI}
    assert _baglar(h, "is_:yazi") == {}


def test_tabloya_konan_fonksiyon_kullaniliyor_sayilir(h: KodHaritasi) -> None:
    assert [b.kimden for b in h.kullananlar("dal.is_:dolas")] == ["dal.is_:"]


def test_sozlesmeye_uyan_sinif_olasi_sayilir_donguye_girmez(h: KodHaritasi) -> None:
    b = _baglar(h, "sozlesme:kullan")
    assert b["sozlesme:Okur.oku"] == KESIN and b["sozlesme:Dosya.oku"] == OLASI


def test_tablodan_cagrilan_olasi_baska_dosyadan_da(h: KodHaritasi) -> None:
    assert _baglar(h, "sozlesme:calistir") == {"sozlesme:_son": OLASI}
    assert _baglar(h, "uzak:uzaktan") == {"sozlesme:_son": OLASI}


def test_sinif_metodunda_kurulan_nesne_ve_icinde_sorusu(h: KodHaritasi) -> None:
    b = _baglar(h, "sozlesme:Dosya.ac")
    assert b["sozlesme:Dosya.denetle"] == KESIN and b["sozlesme:Dosya.__init__"] == KESIN
    assert _baglar(h, "sozlesme:ara")["sozlesme:Dosya.__contains__"] == KESIN


def test_olcum_gozlemi_kodla_karsilastirir(proje: Path) -> None:
    (proje / cevap.IZ_KLASORU).mkdir()
    (proje / cevap.IZ_KLASORU / "kol1.json").write_text(json.dumps({
        "adlar": ["dal.is_:bilinmeyen", "dal.hayvan:Hayvan.konus", "dal.is_:yazi", "dal.is_:dis", "dal.is_:dis.ic",
                  "dal.hayvan:Kedi"],
        "cagrilar": [[0, 1, 1, False], [0, 1, 2, False], [3, 1, 4, False], [3, 1, 5, False]], "testler": {}}), encoding="utf-8")
    assert cevap.olc(proje) == {"görülen": 3, KESIN: 1, OLASI: 1, "bilinmiyor": 1}  # sınıfın tanımlanması çağrı değildir


def test_etki_dolayli_kullananlara_yayilir_testleri_saymaz(h: KodHaritasi) -> None:
    assert h.etkilenenler("dal.hayvan:sahiplen") == {"dal.is_:dis.ic", "dal.is_:dis", "dal.is_:tekrar"}


def test_ad_bulma_ve_cevap_kullanan_yok_demez(h: KodHaritasi) -> None:
    assert [p.kimlik for p in h.bul("ses")] == ["dal.hayvan:Hayvan.ses", "dal.hayvan:Kedi.ses"]
    assert [p.kimlik for p in h.bul("Kedi.ses")] == ["dal.hayvan:Kedi.ses"] and h.bul("yok_boyle") == []
    y = cevap.anlat(h, h.bul("kullanilmayan")[0])
    assert "Kullananlar: bulunamadı" in y and "yok demek değildir" in y and "gözlem yok" in y
    assert "Ne yapar: Sesini iki kez çıkarır." in cevap.anlat(h, h.bul("konus")[0])


def test_gozlem_izlenemeyeni_ekler_silineni_atlar(h: KodHaritasi, tmp_path: Path) -> None:
    iz = tmp_path / "iz.json"
    iz.write_text(json.dumps({
        "adlar": ["dal.is_:kullanilmayan", "dal.is_:yazi", "dal.is_:silinmis", "dal.is_:dis"],
        "cagrilar": [[0, 3, 1, False], [0, 3, 2, False]], "testler": {"t::bir": [0, 2]}}), encoding="utf-8")
    assert h.gozlem_ekle(iz) == 1
    assert _baglar(h, "is_:kullanilmayan") == {"is_:yazi": GORULDU}
    assert h.sinayanlar("dal.is_:kullanilmayan") == ["t::bir"] and h.sinayanlar("dal.is_:dis") == []


@pytest.mark.skipif(sys.version_info < (3, 12), reason="gözlem Python 3.12 ister")
def test_iz_gercek_kosuda_calisani_gorur(tmp_path: Path) -> None:
    """Eklenti gerçek bir test koşusuna takılır; görülen çağrılar koda uyar."""
    cikti = tmp_path / "iz.json"
    s = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "dal.kod.cagri_izi",
                        "tests/test_expr.py"], cwd=KOK, capture_output=True, text=True, encoding="utf-8",
                       env={**os.environ, "PYTHONPATH": str(KOK / "src"), "ARBORIS_CAGRI_IZI": str(cikti)})
    assert s.returncode == 0, s.stdout[-800:]
    d = json.loads(cikti.read_text(encoding="utf-8"))
    assert d["testler"] and all(t.startswith("tests/test_expr.py::") for t in d["testler"])
    assert any(ad.startswith("dal.core.expr:") for ad in d["adlar"])


def test_kendi_kodu(tmp_path: Path) -> None:
    """Arboris'in kendi kodunda: dosya adı kimliğe döner, bilinen bir bağlantı bulunur."""
    assert modul_adi(KOK / "src/dal/kod/gorev.py") == "dal.kod.gorev" and modul_adi(tmp_path / "a.py") is None
    h = oku()
    assert "dal.kod.cozucu:coz" in {b.kimden for b in h.kullananlar("dal.kod.cozucu:dogrula") if b.kanit == KESIN}
    assert all(b.kimden in h.parcalar and b.kime in h.parcalar for b in h.baglar)
