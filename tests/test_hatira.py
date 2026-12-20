"""Bütün konuşmaların hafızası (``dal.dil.hatira``) ve kesintiye dayanıklı kayıt (``dal.core.store``)."""

from __future__ import annotations

import json
import os
import time
from argparse import Namespace
from pathlib import Path
from typing import Any

import pytest

from dal.core.store import BranchStore
from dal.dil.hatira import Hatiralar, bildirim_mi, kendine_dair_mi, konu
from dal.dil.sohbet import Dal


def _sunucu(tmp: Path) -> Any:
    from dal.arayuz.sunucu import _Dal

    return _Dal(Namespace(anlama_modeli="yok", soz_modeli="yok", soz_cihaz=None, bilgi="yok",
                          gecici=False, hafiza=str(tmp / "h.jsonl"),
                          konusmalar=str(tmp / "k"), belgeler=str(tmp / "b.sqlite")))


def _konusma(kid: str, zaman: float, *mesajlar: str) -> dict[str, Any]:
    return {"id": kid, "baslik": mesajlar[0][:40], "olusturma": zaman, "guncel": zaman, "internet": False,
            "mesajlar": [{"rol": "ben" if i % 2 == 0 else "o", "metin": m} for i, m in enumerate(mesajlar)]}


def test_baska_konusmada_soylenen_hatirlanir(tmp_path: Path) -> None:
    d = _sunucu(tmp_path)
    assert "konuşmamıza yazdım" in d.soyle("en sevdiğim renk yeşil")["metin"]
    d.soyle("kedimin adı Pamuk, çok tatlıdır")
    d.yeni()
    d.soyle("5 kere 4 kaç")
    d = _sunucu(tmp_path)  # program kapanıp açıldı
    bugun = time.strftime("%d.%m.%Y")
    c = d.soyle("en sevdiğim renk ne?")["metin"]
    assert "en sevdiğim renk yeşil" in c and bugun in c
    assert "Pamuk" in d.soyle("kedimin adı neydi")["metin"]
    assert "Pamuk" in d.soyle("kedim hakkında ne demiştim")["metin"]
    assert "bulamadım" in d.soyle("köpeğim hakkında ne demiştim")["metin"]
    assert "anlayamadım" in d.soyle("en sevdiğim yemek ne")["metin"]  # rengi gösterip geçiştirmez


def test_degisen_bilgide_yenisi_once(tmp_path: Path) -> None:
    h = Hatiralar()
    h.ekle(_konusma("20250101-000000-aaaaaa", 1735700000, "en sevdiğim renk yeşil", "tamam"))
    h.ekle(_konusma("20250601-000000-bbbbbb", 1748800000, "artık en sevdiğim renk mavi", "tamam"))
    h.ekle(_konusma("20250701-000000-cccccc", 1751400000, "sevdiğim renk değişti, mor oldu", "tamam"))
    c = h.cevapla("en sevdiğim renk ne")
    assert c is not None and c.index("mavi") < c.index("yeşil") and "mor" in c and "başka yerler" in c


def test_yan_yana_gecen_daginik_gecenden_once() -> None:
    """Aynı sözcükler sonradan ilgisiz cümlelerde geçse de asıl söz bulunur."""
    h = Hatiralar()
    h.ekle(_konusma("20250101-000000-aaaaaa", 1735700000, "en sevdiğim renk yeşil", "tamam",
                    "kedimin adı Pamuk", "tamam"))
    for i in range(50):
        h.ekle(_konusma(f"20250601-000000-{i:06x}", 1748800000 + i,
                        "sevdiğim bir arkadaş eve yeni aldığı duvar için renk seçti",
                        "tamam", "komşunun kedi maması bitmiş, adı aklımda değil", "tamam"))
    c, k = h.cevapla("en sevdiğim renk ne"), h.cevapla("kedimin adı ne")
    assert c is not None and "yeşil" in c and "duvar" not in c
    assert k is not None and "Pamuk" in k and "komşu" not in k


def test_silinen_konusma_hatirlanmaz(tmp_path: Path) -> None:
    d = _sunucu(tmp_path)
    kid = d.soyle("arabamın plakası zxqw42")["konusma"]
    assert "zxqw42" in d.soyle("arabamın plakası ne")["metin"]
    assert d.sil(kid)
    assert "zxqw42" not in d.soyle("arabamın plakası ne")["metin"]
    d.konusmalar.hatira.kapat()
    for p in (tmp_path / "k").iterdir():
        assert b"zxqw42" not in p.read_bytes(), p.name


def test_dizin_dosyalardan_yeniden_kurulur(tmp_path: Path) -> None:
    d = _sunucu(tmp_path)
    d.soyle("doktor randevum salı günü")
    d.konusmalar.hatira.kapat()
    for bozuk in (b"\0" * 5000, None):
        for p in (tmp_path / "k").glob("dizin.sqlite*"):
            p.unlink()
        if bozuk is not None:
            (tmp_path / "k" / "dizin.sqlite").write_bytes(b"bozuk" + bozuk)
        d = _sunucu(tmp_path)
        assert "salı günü" in d.soyle("doktor randevum ne zamandı")["metin"]
        d.konusmalar.hatira.kapat()


def test_hatirlama_kapaliysa_kendiliginden_soylenmez(tmp_path: Path) -> None:
    d = _sunucu(tmp_path)
    d.soyle("en sevdiğim renk yeşil")
    d.kullanici.ac_kapa(False)
    assert "yeşil" not in d.soyle("en sevdiğim renk ne")["metin"]


@pytest.mark.parametrize(("cumle", "beklenen"), [
    ("en sevdiğim renk ne", True), ("kedimin adı ne?", True), ("arabamın plakası kaç", True),
    ("doktor randevum ne zaman", True), ("what is my cat's name", True), ("bunu nasıl yaptım", False),
    ("fotosentez nedir", False), ("5 kere 4 kaç", False), ("toplam kaç", False),
    ("bugün çok yoruldum", False)])
def test_kendine_dair_soru(cumle: str, beklenen: bool) -> None:
    assert kendine_dair_mi(cumle) is beklenen


def test_bildirim_ve_konu() -> None:
    assert bildirim_mi("en sevdiğim renk yeşil") and bildirim_mi("my cat is called Pamuk")
    assert not bildirim_mi("bugün çok yoruldum") and not bildirim_mi("en sevdiğim renk ne")
    assert konu("sana kedimin adını söylemiş miydim?") == "kedimin adini"
    assert konu("what did I say about the trip?") == "the trip"
    assert konu("fotosentez nedir") is None


def test_ingilizce_ve_yumusama() -> None:
    h = Hatiralar()
    h.ekle(_konusma("20250101-000000-aaaaaa", 1735700000, "my favorite color is green", "ok",
                    "rengim yok, köpeğim var", "ok"))
    c = h.cevapla("what is my favorite color?", en=True)
    assert c is not None and "you wrote" in c and "green" in c
    assert [b.metin for b in h.bul("köpek")] == ["rengim yok, köpeğim var"]


def test_liste_dizinden_gelir_ve_icinde_aranir(tmp_path: Path) -> None:
    from dal.arayuz.sunucu import Konusmalar

    k = Konusmalar(tmp_path / "k")
    for i in range(320):
        k.yaz(_konusma(f"20250101-000000-{i:06x}", 1735700000 + i, f"konuşma {i}",
                        "çok eski bir zürafa" if i == 3 else "tamam"))
    assert len(k.liste()) == 300 and k.liste()[0]["baslik"] == "konuşma 319"
    assert [x["baslik"] for x in k.liste("zürafa")] == ["konuşma 3"]


# ------------------------------------------------------------------------------------------- hafıza dosyası
def _ogretilmis(p: Path) -> bytes:
    d = Dal(p)
    d.soyle("iki katı şu demek: 3 -> 6, 5 -> 10, 7 -> 14")
    d.store.close()
    Dal(p).store.close()  # açılış yedeği
    return p.read_bytes()


@pytest.mark.parametrize("nasil", ["sonu sifir", "ortasi bozuk", "hepsi sifir", "bos"])
def test_bozulan_hafiza_yedekten_tamamlanir(tmp_path: Path, nasil: str) -> None:
    p = tmp_path / "h.jsonl"
    v = _ogretilmis(p)
    n = len(BranchStore(p))
    y = len(v) // 2
    p.write_bytes({"sonu sifir": v[:-900] + b"\0" * 900, "ortasi bozuk": v[:y] + b"\0" * 700 + v[y + 700:],
                   "hepsi sifir": b"\0" * len(v), "bos": b""}[nasil])
    d = Dal(p)
    assert len(d.store) == n and "yedekten geri geldi" in d.onarim_notu
    assert "öğrenmiştim" in d.soyle("bana iki katı yap").metin
    assert len(list(tmp_path.glob("h.jsonl.bozuk-*"))) == 1  # bozuk dosya silinmez
    d.store.close()
    assert (tmp_path / "h.jsonl.yedek1").read_bytes() == v  # bozuk dosya sağlam yedeğin yerini almadı
    assert Dal(p).onarim_notu == ""  # ikinci açılış temiz


def test_silinen_dal_onarimda_geri_gelmez(tmp_path: Path) -> None:
    p = tmp_path / "h.jsonl"
    _ogretilmis(p)
    s = BranchStore(p)
    bid = s.ids()[0]
    s.delete(bid, "kullanıcı istedi")
    s.close()
    p.write_bytes(p.read_bytes() + b"\0" * 50)
    s = BranchStore(p, yedekle=True)
    assert s.onarim and bid not in s


def test_onarim_sohbette_bir_kez_soylenir(tmp_path: Path) -> None:
    _sunucu(tmp_path).dal.store.close()
    p = tmp_path / "h.jsonl"
    p.write_bytes(p.read_bytes()[:-300] + b"\0" * 300)
    d = _sunucu(tmp_path)
    assert "bozulmuştu" in d.soyle("2 artı 2 kaç")["metin"]
    assert "bozulmuştu" not in d.soyle("3 artı 2 kaç")["metin"]


def test_ogrenilen_cevaptan_once_diske_iner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    d = Dal(tmp_path / "h.jsonl")
    inen: list[int] = []
    asil = os.fsync
    monkeypatch.setattr(os, "fsync", lambda fd: (inen.append(fd), asil(fd))[1])
    d.soyle("5123 artı 771 kaç")
    assert len(inen) == 1 and not d.store._kirli
    satir = (tmp_path / "h.jsonl").read_text(encoding="utf-8").splitlines()[-1]
    assert isinstance(json.loads(satir), dict)
