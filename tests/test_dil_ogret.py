from __future__ import annotations

import json
from pathlib import Path

from dal.dil.ogret import Ogretmen, oturum
from dal.dil.sohbet import Dal


def _calistir(tmp_path: Path, girdiler: list[str]) -> tuple[Ogretmen, list[str]]:
    o = Ogretmen(Dal(None), tmp_path / "sohbet")
    it = iter(girdiler)
    cikti: list[str] = []

    def oku(_: str) -> str:
        try:
            return next(it)
        except StopIteration:
            raise EOFError from None

    oturum(o, oku, cikti.append)
    return o, cikti


def _kayitlar(o: Ogretmen) -> list[dict[str, object]]:
    return [json.loads(x) for p in sorted(o.klasor.glob("*.jsonl")) for x in p.read_text(encoding="utf-8").splitlines()]


def test_onay_duzeltme_gec_ve_baglam(tmp_path: Path) -> None:
    o, cikti = _calistir(tmp_path, [
        "merhaba", "",                                   # onay
        "bugün hava nasıl", "d", "Bilmiyorum, hava durumuna bakamıyorum.",  # düzeltme
        "12 artı 7", "a",                                 # kaydetmeden geç
        "/durum",
    ])
    k = _kayitlar(o)
    assert [r["karar"] for r in k] == ["onay", "duzeltme"]
    assert k[0]["ideal"] == k[0]["dal_cevabi"] and k[0]["yazan"] == "kullanici"
    assert k[1]["ideal"] == "Bilmiyorum, hava durumuna bakamıyorum."
    assert k[1]["onceki"] == [{"kullanici": "merhaba", "cevap": k[0]["ideal"]}]
    assert k[0]["konusma"] == k[1]["konusma"] and k[1]["tur"] == 1
    assert k[1]["anlama"]["anlayan"] in ("kurallar", "")
    assert any("toplam 2 tur, 1 konuşma; 1 onay, 0 seçim, 0 kalıp, 1 düzeltme" in c for c in cikti)


def test_geri_al_ve_yeni_konusma(tmp_path: Path) -> None:
    o, _ = _calistir(tmp_path, ["merhaba", "", "/geri", "selam", "", "/yeni", "teşekkürler", ""])
    k = _kayitlar(o)
    assert [r["kullanici"] for r in k] == ["selam", "teşekkürler"]
    assert k[0]["konusma"] != k[1]["konusma"] and k[1]["onceki"] == []


def test_ilk_kayit_geri_alininca_dosya_kalmaz(tmp_path: Path) -> None:
    o, _ = _calistir(tmp_path, ["merhaba", "", "/geri"])
    assert list(o.klasor.glob("*.jsonl")) == []


def test_her_tura_icerik_kaydedilir(tmp_path: Path) -> None:
    o, _ = _calistir(tmp_path, ["12 çarpı 7 kaç", "", "bunu 2 ile böl", "", "bugün çok yoruldum", "d", "Geçmiş olsun."])
    k = _kayitlar(o)
    assert all(r["surum"] == 4 and isinstance(r["icerik"], dict) and r["icerik"] for r in k)
    ic = k[0]["icerik"]
    assert ic["cevaplar"][0]["soru"] == "12 * 7" and ic["cevaplar"][0]["deger"] == "84"  # type: ignore[index]
    assert k[1]["icerik"]["son_hesap"]["deger"] == "42"  # type: ignore[index]
    assert "anlamadim" in k[2]["icerik"] and k[2]["ideal"] == "Geçmiş olsun."  # type: ignore[operator]
    assert isinstance(ic["olgu_sayisi"], int)  # type: ignore[index]


def test_icerik_uretilmis_konusmalarda_hic_bos_kalmaz() -> None:
    from dal.dil.uretec import uret

    d = Dal(None)
    egitim, _ = uret(300, 5)
    for r in egitim:
        d.soyle(r["metin"])
        assert d.son_icerik and json.dumps(d.son_icerik, ensure_ascii=False)
