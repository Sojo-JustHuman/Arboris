"""Döngü: işler bağımlılık sırasıyla çalışır, hata veren yeniden denenir, bitmiş iş tekrar çalışmaz."""

from __future__ import annotations

from pathlib import Path

import pytest

from dal.dongu.kuyruk import BASARISIZ, BITTI, Calistirici, Is, Kuyruk, rapor


def test_sira_yeniden_deneme_ve_rapor(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    paket = tmp_path / "paket"
    paket.mkdir()
    sayac = tmp_path / "sayac"
    (paket / "dongu_test_a.py").write_text(f"open(r'{tmp_path / 'a'}', 'w').write('a')\n", encoding="utf-8")
    # b ilk denemede hata verir, ikinci denemede (--devam ile) başarır
    (paket / "dongu_test_b.py").write_text(
        "import sys, pathlib\n"
        f"p = pathlib.Path(r'{sayac}')\n"
        "n = int(p.read_text()) if p.exists() else 0\n"
        "p.write_text(str(n + 1))\n"
        "assert (n >= 1 and '--devam' in sys.argv), 'ilk deneme'\n"
        f"assert pathlib.Path(r'{tmp_path / 'a'}').exists()\n",
        encoding="utf-8",
    )
    (paket / "dongu_test_c.py").write_text("raise SystemExit(3)\n", encoding="utf-8")
    import os

    monkeypatch.setenv("PYTHONPATH", str(paket) + os.pathsep + os.environ.get("PYTHONPATH", ""))
    k = Kuyruk(tmp_path / "dongu")
    k.ekle(
        [
            Is("b", "ikinci", ["dongu_test_b"], "cpu", ["a"], devam="--devam"),
            Is("a", "birinci", ["dongu_test_a"], "gpu"),
            Is("c", "hep başarısız", ["dongu_test_c"], "gpu", ["a"]),
            Is("d", "c'ye bağlı", ["dongu_test_a"], "cpu", ["c"]),
        ]
    )
    assert k.ekle([Is("a", "tekrar", ["x"])]) == []  # aynı ad iki kez eklenmez
    Calistirici(k, Path.cwd(), lambda s: None, bekleme=0.05).calistir(sonsuz=False)
    durum = {i.ad: i for i in k.oku()}
    assert durum["a"].durum == BITTI and durum["b"].durum == BITTI and durum["b"].deneme == 2
    assert durum["c"].durum == BASARISIZ and durum["c"].deneme == 3 and durum["d"].durum == "bekliyor"
    r = rapor(k, k.oku())
    assert "Başarısız: c" in r and "başlayamayacak işler" in r and "d" in r
    # bitmiş iş yeniden başlatılınca tekrar çalışmaz
    (tmp_path / "a").unlink()
    Calistirici(k, Path.cwd(), lambda s: None, bekleme=0.05).calistir(sonsuz=False)
    assert not (tmp_path / "a").exists()


def test_atla_eger_var(tmp_path: Path) -> None:
    hazir = tmp_path / "hazir.json"
    hazir.write_text("{}", encoding="utf-8")
    k = Kuyruk(tmp_path / "d")
    k.ekle([Is("x", "zaten yapılmış", ["olmayan_modul_xyz"], atla_eger_var=str(hazir))])
    Calistirici(k, Path.cwd(), lambda s: None, bekleme=0.05).calistir(sonsuz=False)
    i = k.oku()[0]
    assert i.durum == BITTI and "zaten var" in i.not_


def test_plan_p3_yollari(tmp_path: Path) -> None:
    from dal.dongu.__main__ import plan_p3

    (tmp_path / "m" / "onegitim" / "kosu1").mkdir(parents=True)
    (tmp_path / "m" / "onegitim" / "kosu1" / "model.dalm").write_bytes(b"x")
    (tmp_path / "m" / "bolucu").mkdir(parents=True)
    (tmp_path / "m" / "bolucu" / "bolucu.json").write_text("{}", encoding="utf-8")
    isler, notlar = plan_p3(tmp_path / "m", tmp_path / "v", None, None)
    adlar = [i.ad for i in isler]
    assert adlar == [
        "soz_egitimi",
        "kod_bolucu",
        "kod_kodla",
        "kod_ayar",
        "kod_egitimi",
        "kod_sinavi",
        "denetim",
    ]
    assert any("kod derlemi yok" in n for n in notlar)
    assert isler[0].tur == "gpu" and isler[1].tur == "cpu" and isler[4].devam == "--devam"


def test_durma_isareti_isin_kaydedip_cikmasini_bekler(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import os
    import time

    from dal.dongu.kuyruk import YARIDA

    paket = tmp_path / "paket"
    paket.mkdir()
    (paket / "dongu_test_uzun.py").write_text(
        "import os, pathlib, sys, time, json\n"
        "from dal.dongu.ilerleme import bildir, dur_istendi, DURDU_KODU\n"
        "bildir(12.5, 60, 'yarı yolda', zorla=True)\n"
        "while not dur_istendi():\n    time.sleep(0.05)\n"
        f"pathlib.Path(r'{tmp_path / 'kaydedildi'}').write_text('1')\n"
        "sys.exit(DURDU_KODU)\n",
        encoding="utf-8",
    )
    import dal

    # alt süreç dal'ı bulabilsin: paket kurulu olmasa da (yalnızca pytest'in pythonpath ayarıyla çalışılırken)
    kaynak = str(Path(dal.__file__).resolve().parents[1])
    monkeypatch.setenv("PYTHONPATH", os.pathsep.join([str(paket), kaynak, os.environ.get("PYTHONPATH", "")]))
    k = Kuyruk(tmp_path / "dongu")
    k.ekle([Is("uzun", "uzun iş", ["dongu_test_uzun"], "gpu", devam="--devam")])
    c = Calistirici(k, Path.cwd(), lambda s: None, bekleme=0.05)
    c.tur()
    son = time.time() + 30
    while k.ilerleme("uzun") is None and time.time() < son:
        time.sleep(0.1)
    assert (k.ilerleme("uzun") or {}).get("yuzde") == 12.5
    assert "%12.5" in rapor(k, k.oku())
    k.dur_dosyasi.write_text("dur")
    c.tur()
    i = k.oku()[0]
    assert (tmp_path / "kaydedildi").exists()
    assert i.durum == YARIDA and i.deneme == 0 and "kaydedip" in i.not_


def test_plan_degisince_baslamamis_isler_guncellenir(tmp_path: Path) -> None:
    from dal.dongu.kuyruk import BITTI

    k = Kuyruk(tmp_path / "d")
    k.ekle([Is("a", "ilk", ["x", "D:/eski"]), Is("b", "ilk", ["y", "D:/eski"])])
    isler = k.oku()
    isler[0].durum = BITTI
    k.yaz(isler)
    eklenen, guncellenen = k.ekle_ve_guncelle(
        [Is("a", "yeni", ["x", "C:/yeni"]), Is("b", "yeni", ["y", "C:/yeni"]), Is("c", "yeni", ["z"])]
    )
    durum = {i.ad: i for i in k.oku()}
    assert eklenen == ["c"] and guncellenen == ["b"]
    assert durum["a"].komut == ["x", "D:/eski"]  # bitmiş işe dokunulmaz
    assert durum["b"].komut == ["y", "C:/yeni"]


def test_kodlanmis_veri_yeri_elle_secilebilir(tmp_path: Path) -> None:
    from dal.dongu.__main__ import kimlik_klasoru, plan_a5

    assert kimlik_klasoru(tmp_path / "veri", tmp_path / "ssd")[0] == tmp_path / "ssd"
    isler, _ = plan_a5(tmp_path / "m", tmp_path / "veri", tmp_path / "ssd")
    kod = next(i for i in isler if i.ad == "kodla_en-viki")
    assert str(tmp_path / "ssd" / "en-viki") in kod.komut
    egit = next(i for i in isler if i.ad == "a5_onegitim")
    assert any(a.startswith(str(tmp_path / "ssd")) for a in egit.komut)


def test_durma_isaretiyle_dongu_kapanir(tmp_path: Path) -> None:
    import threading

    k = Kuyruk(tmp_path / "d")
    k.ekle([Is("a", "iş", ["x"])])
    c = Calistirici(k, Path.cwd(), lambda s: None, bekleme=0.05)
    k.dur_dosyasi.write_text("dur")
    t = threading.Thread(target=c.calistir, daemon=True)
    t.start()
    t.join(10)
    assert not t.is_alive()  # sonsuz döngü bile durma işaretinde kapanır (dur --bekle bunu bekler)
