from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")

from dal.bolucu.bpe import Bolucu, egit, temel_alfabe  # noqa: E402
from dal.bolucu.on_bolme import on_parcalar  # noqa: E402
from dal.dil.anlama import Anlamadim, Durum  # noqa: E402
from dal.dil.model.onisleme import SLOTS, dogrusal  # noqa: E402
from dal.dil.sema import kanonik  # noqa: E402
from dal.onegitim.anlama import (  # noqa: E402
    AYIR,
    TUR,
    Kodlayici,
    OnEgitimliAnlayici,
    coz,
    dosya_turu,
    genislet,
    girdi_dogal,
    kaydet,
    yukle,
)
from dal.onegitim.model import DilAyar, DilModeli, dalm_yaz  # noqa: E402

METIN = ("12 artı 7 kaç eder. 45'e 38 eklersen kaç olur? Dördü beşle çarp. Merhaba, teşekkür ederim. "
         "Bin iki yüz otuz dördü üçe böl. Hesapla, açıkla, nasıl buldun, emin misin, görüşürüz. 0123456789")


def _bolucu() -> Bolucu:
    c = Counter(on_parcalar(METIN * 3))
    k: Counter[str] = Counter("".join(t * n for t, n in c.items()))
    a = temel_alfabe(k, en_az=1)
    return Bolucu(a, egit(c.items(), a, 60))


def test_girdi_sayilari_yer_tutucuya_indirir() -> None:
    assert girdi_dogal("12 artı 7 kaç") == ("0 artı 0 kaç", (12, 7))
    assert girdi_dogal("Dördü beşle çarp") == ("0'ü 0'le çarp", (4, 5))
    kod = Kodlayici(_bolucu())
    ids, sayilar = kod.girdi("45'e 38 eklersen kaç olur")  # type: ignore[misc]
    assert sayilar == (45, 38)
    yuvalar = [kod.id_simge[i] for i in ids if i in kod.id_simge]
    assert yuvalar == ["s1", "s2"] and kod.sifir not in ids
    d = kod.dizi(ids, ["hesap", "+", "s1", "s2"])
    assert d[0] == 1 and kod.id_simge[d[len(ids) + 1]] == AYIR and kod.id_simge[d[-1]] == "<son>"


def test_genisletme_taban_agirliklari_korur_ve_anlamli_baslatir() -> None:
    b = _bolucu()
    kod = Kodlayici(b)
    torch.manual_seed(0)
    taban = DilModeli(DilAyar(sozluk=b.boyut, d=32, katman=1, baslik=4, baglam=64))
    m = genislet(taban, kod)
    assert m.ayar.sozluk == kod.boyut
    assert torch.equal(m.gomme.weight[: b.boyut], taban.gomme.weight)
    assert torch.equal(m.bloklar[0].dikkat.qkv.weight, taban.bloklar[0].dikkat.qkv.weight)
    selam = kod.simge_id["selam"]
    beklenen = taban.gomme.weight[b.kodla("merhaba")].mean(0)
    assert torch.allclose(m.gomme.weight[selam], beklenen)
    assert not torch.equal(m.gomme.weight[kod.simge_id["s1"]], m.gomme.weight[kod.simge_id["s2"]])


def _egitilmis(kod: Kodlayici) -> DilModeli:
    torch.manual_seed(0)
    m = genislet(DilModeli(DilAyar(sozluk=kod.b.boyut, d=32, katman=2, baslik=4, baglam=64)), kod)
    ornek = [("12 artı 7 kaç", {"niyet": "hesap", "islem": "+", "a": 12, "b": 7}),
             ("merhaba", {"niyet": "selam"})]
    seqs = []
    for metin, hedef in ornek:
        ids, s = kod.girdi(metin)  # type: ignore[misc]
        seqs.append((kod.dizi(ids, dogrusal(kanonik(hedef), s)), len(ids) + 2))
    opt = torch.optim.AdamW(m.parameters(), lr=3e-3)
    for _ in range(150):
        for seq, st in seqs:
            x = torch.tensor([seq[:-1]])
            y = torch.tensor([seq[1:]])
            y[0, : st - 1] = -100
            logit, _ = m(x)
            loss = torch.nn.functional.cross_entropy(logit.view(-1, logit.size(-1)), y.view(-1), ignore_index=-100)
            opt.zero_grad()
            loss.backward()
            opt.step()
    return m


def test_kisitli_cozme_ve_anlayici(tmp_path: Path) -> None:
    kod = Kodlayici(_bolucu())
    m = _egitilmis(kod)
    (toks, cf), (toks2, _) = coz(m, kod, [kod.girdi("12 artı 7 kaç"), kod.girdi("merhaba")])  # type: ignore[list-item]
    assert toks == ["hesap", "+", "s1", "s2"] and toks2 == ["selam"] and 0 < cf <= 1
    # çözme dilbilgisi: sayısız cümlede hiçbir yuvaya başvurulamaz
    (t3, _), = coz(m, kod, [kod.girdi("bugün hava nasıl")])  # type: ignore[list-item]
    assert not set(t3) & set(SLOTS)

    yol = tmp_path / "a.dalm"
    kaydet(m, kod, yol, {"esik": 0.0, "egitim": {"adim": 1}})
    assert dosya_turu(yol) == TUR
    _, kod2, meta = yukle(yol)
    assert kod2.b.birlestirmeler == kod.b.birlestirmeler and meta["esik"] == 0.0
    an = OnEgitimliAnlayici(yol)
    n = an.anla("12 artı 7 kaç", Durum())
    assert type(n).__name__ == "Hesap" and (n.op, n.a, n.b) == ("+", 12, 7)  # type: ignore[attr-defined]
    an.esik = 1.01
    assert isinstance(an.anla("12 artı 7 kaç", Durum()), Anlamadim)


def test_dal_sohbetine_baglanir(tmp_path: Path) -> None:
    from dal.dil.__main__ import main

    kod = Kodlayici(_bolucu())
    yol = tmp_path / "a.dalm"
    kaydet(_egitilmis(kod), kod, yol, {"esik": 0.0, "egitim": {"adim": 1}})
    import builtins

    girdiler = iter(["görüşürüz"])
    eski = builtins.input
    builtins.input = lambda _="": next(girdiler)  # type: ignore[assignment]
    try:
        assert main(["--gecici", "--anlama-modeli", str(yol)]) == 0
    finally:
        builtins.input = eski


def test_dal_kurulu_modeli_kendiliginden_yukler(tmp_path: Path, _anlama_kurulumu_yalitilmis: Path,
                                                 capsys: pytest.CaptureFixture[str]) -> None:
    import builtins

    from dal.dil.__main__ import main

    kod = Kodlayici(_bolucu())
    m = _egitilmis(kod)
    hedef = _anlama_kurulumu_yalitilmis
    for ad in ("a", "b"):
        kaydet(m, kod, hedef / f"{ad}.dalm", {"esik": 0.0, "egitim": {"adim": 1}})
    (hedef / "kurulum.json").write_text(json.dumps({"bicim": "dal-anlama-kurulumu", "surum": 1,
                                                     "modeller": ["a.dalm", "b.dalm"]}), encoding="utf-8")
    girdiler = iter(["12 artı 7 kaç", "görüşürüz"])
    eski = builtins.input
    builtins.input = lambda _="": next(girdiler)  # type: ignore[assignment]
    try:
        assert main(["--gecici"]) == 0
    finally:
        builtins.input = eski
    out = capsys.readouterr().out
    assert "2 modelin uzlaşması" in out and "19" in out
    # kurulum varken bile 'yok' yalnızca kuralları kullanır
    girdiler = iter(["görüşürüz"])
    builtins.input = lambda _="": next(girdiler)  # type: ignore[assignment]
    try:
        assert main(["--gecici", "--anlama-modeli", "yok"]) == 0
    finally:
        builtins.input = eski
    assert "yalnızca kurallar" in capsys.readouterr().out


def test_ince_ayar_komutu_uctan_uca(tmp_path: Path) -> None:
    from dal.dil.uretec import uret
    from dal.onegitim.anlama import main

    b = _bolucu()
    b.kaydet(tmp_path / "bolucu.json")
    torch.manual_seed(0)
    dalm_yaz(DilModeli(DilAyar(sozluk=b.boyut, d=32, katman=1, baslik=4, baglam=128)), tmp_path / "taban.dalm",
             {"adim": 0})
    veri = tmp_path / "veri"
    veri.mkdir()
    egitim, gel = uret(400, 0)
    for ad, rows in (("egitim", egitim), ("gelistirme", gel[:200])):
        (veri / f"{ad}.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    for ek in ([], ["--rastgele"]):
        out = tmp_path / f"a{len(ek)}.dalm"
        assert main(["--taban", str(tmp_path / "taban.dalm"), "--bolucu", str(tmp_path / "bolucu.json"),
                     "--veri", str(veri), "--cikti", str(out), "--adim", "6", "--yigin", "16",
                     "--olcum-araligi", "3", "--cihaz", "cpu", *ek]) == 0
        _, _, meta = yukle(out)
        assert meta["egitim"]["adim"] == 6 and meta["egitim"]["rastgele_baslangic"] == bool(ek)
        assert (meta["taban"] is None) == bool(ek)


def test_uzlasma_anlayici(tmp_path: Path) -> None:
    from dal.onegitim.anlama import UzlasmaAnlayici

    kod = Kodlayici(_bolucu())
    m = _egitilmis(kod)
    for ad in ("a", "b"):
        kaydet(m, kod, tmp_path / f"{ad}.dalm", {"esik": 0.0, "egitim": {"adim": 1}})
    u = UzlasmaAnlayici([tmp_path / "a.dalm", tmp_path / "b.dalm"])
    n = u.anla("12 artı 7 kaç", Durum())
    assert type(n).__name__ == "Hesap"
    # farklı düşünen bir model eklenince uzlaşma bozulur
    torch.manual_seed(5)
    baska = genislet(DilModeli(DilAyar(sozluk=kod.b.boyut, d=32, katman=2, baslik=4, baglam=64)), kod)
    kaydet(baska, kod, tmp_path / "c.dalm", {"esik": 0.0, "egitim": {"adim": 1}})
    u2 = UzlasmaAnlayici([tmp_path / "a.dalm", tmp_path / "c.dalm"])
    d, = u2.tahmin(["12 artı 7 kaç"])
    tek = OnEgitimliAnlayici(tmp_path / "c.dalm").tahmin(["12 artı 7 kaç"])[0][0]
    assert (d is None) == (tek != {"niyet": "hesap", "islem": "+", "a": 12, "b": 7})


def test_deney_uctan_uca_ve_surdurme(tmp_path: Path) -> None:
    from dal.dil.uretec import uret
    from dal.onegitim.deney import main

    b = _bolucu()
    b.kaydet(tmp_path / "bolucu.json")
    torch.manual_seed(0)
    dalm_yaz(DilModeli(DilAyar(sozluk=b.boyut, d=32, katman=1, baslik=4, baglam=128)), tmp_path / "taban.dalm",
             {"adim": 0})
    veri = tmp_path / "veri"
    veri.mkdir()
    egitim, gel = uret(300, 0)
    for ad, rows in (("egitim", egitim), ("gelistirme", gel[:120])):
        (veri / f"{ad}.jsonl").write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    argv = ["--taban", str(tmp_path / "taban.dalm"), "--bolucu", str(tmp_path / "bolucu.json"), "--veri", str(veri),
            "--klasor", str(tmp_path / "d"), "--lr-onegitimli", "1e-4,3e-4", "--lr-rastgele", "6e-4",
            "--tohum-sayisi", "2", "--adim", "3", "--olcum-araligi", "3", "--gelistirme-siniri", "40", "--cihaz", "cpu"]
    assert main(argv) == 0
    modeller = sorted(p.name for p in (tmp_path / "d").glob("*.dalm"))
    assert len(modeller) == 2 + 1 + 1 + 1  # tarama 3 + her türe 1 ek tohum
    rapor = (tmp_path / "d" / "deney.md").read_text(encoding="utf-8")
    assert "onegitimli-uzlaşma" in rapor and "rastgele-uzlaşma-eşikli" in rapor and "kuralların anlamadığı" in rapor and "Elle yazılmış set 2" in rapor and "Elle yazılmış set 1" in rapor
    zaman = {p.name: p.stat().st_mtime for p in (tmp_path / "d").glob("*.dalm")}
    assert main(argv) == 0  # sürdürme: hiçbir model yeniden eğitilmez
    assert zaman == {p.name: p.stat().st_mtime for p in (tmp_path / "d").glob("*.dalm")}

    # seçim dosyası ve eski deneyler için yeniden seçim aynı modelleri verir
    from dal.onegitim.deney import SECIM_DOSYASI, secilen_modeller

    lr, yollar = secilen_modeller(tmp_path / "d")
    assert len(yollar) == 2 and all(p.exists() for p in yollar) and all(f"lr{lr:g}-" in p.name for p in yollar)
    (tmp_path / "d" / SECIM_DOSYASI).unlink()
    assert secilen_modeller(tmp_path / "d") == (lr, yollar)

    # kurulum: Dal açılışta kurulu uzlaşmayı kendiliğinden yükler
    from dal.dil.anlayicilar import KURULUM, hazirla, kur
    from dal.onegitim.__main__ import main as onegitim
    from dal.onegitim.anlama import UzlasmaAnlayici

    hedef = tmp_path / "kurulum"
    assert onegitim(["kur", "--klasor", str(tmp_path / "d"), "--hedef", str(hedef)]) == 0
    assert sorted(p.name for p in hedef.glob("*.dalm")) == sorted(p.name for p in yollar)
    assert (hedef / KURULUM).exists() and (hedef / "deney.md").exists()
    anlayicilar, satir = hazirla("otomatik", hedef)
    assert [type(a).__name__ for a in anlayicilar] == ["KuralAnlayici", "UzlasmaAnlayici"] and "uzlaşma" in satir
    assert isinstance(anlayicilar[1], UzlasmaAnlayici) and len(anlayicilar[1].modeller) == 2
    anlayicilar, satir = hazirla("yok", hedef)
    assert len(anlayicilar) == 1 and "yalnızca kurallar" in satir
    # yeniden kurulum eski modelleri temizler, başka dosyalara dokunmaz
    (hedef / "notum.txt").write_text("x", encoding="utf-8")
    eski = hedef / yollar[0].name
    import json as _json
    bilgi = _json.loads((hedef / KURULUM).read_text(encoding="utf-8"))
    bilgi["modeller"].append("eski-model.dalm")
    (hedef / "eski-model.dalm").write_bytes(b"")
    (hedef / KURULUM).write_text(_json.dumps(bilgi), encoding="utf-8")
    kur(tmp_path / "d", hedef)
    assert eski.exists() and not (hedef / "eski-model.dalm").exists() and (hedef / "notum.txt").exists()


def test_deney_zincir_alan_disinda_kuralin_anlamadimi_gecerli() -> None:
    from dal.onegitim.deney import CEKIMSER, DOGRU, YANLIS, olc

    rows = [{"metin": "bugün hava nasıl", "hedef": {"niyet": "bilinmiyor"}},
            {"metin": "x", "hedef": {"niyet": "selam"}},
            {"metin": "y", "hedef": {"niyet": "selam"}}]
    kurallar = [{"niyet": "bilinmiyor"}, {"niyet": "bilinmiyor"}, {"niyet": "bilinmiyor"}]
    tahmin = [(None, 0.0), ({"niyet": "selam"}, 0.99), ({"niyet": "veda"}, 0.99)]
    o = olc(tahmin, 0.5, rows, kurallar)
    assert o.zincir == [DOGRU, DOGRU, YANLIS]
    assert o.ham == [CEKIMSER, DOGRU, YANLIS]
    o2 = olc(tahmin, 0.999, rows, kurallar)
    assert o2.zincir == [DOGRU, CEKIMSER, CEKIMSER]


def test_sozel_problem_bekcisi() -> None:
    from dal.dil.anlama import sozel_problem_mi
    from dal.onegitim.anlama import bekci

    for m in ("4 kişiye 3 pizza nasıl paylaştırılır", "3 kalem 12 lira", "6'şar kişilik gruplar",
              "maçı 3-1 kazandık", "yüzde 20 indirim", "her birinde 5 elma"):
        assert sozel_problem_mi(m), m
    for m in ("807391'i yüzden çıkar", "günaydın", "toplamayı kendi başına bul", "12 artı 7 kaç",
              "bunun yarısı ne", "8 çarpı 9 72 eder değil mi"):
        assert not sozel_problem_mi(m), m
    h = {"niyet": "hesap", "islem": "/", "a": 4, "b": 3}
    assert bekci(h, "4 kişiye 3 pizza nasıl paylaştırılır") == {"niyet": "bilinmiyor"}
    assert bekci(h, "4'ü 3'e böl") == h
    assert bekci({"niyet": "selam"}, "günaydın, 5 kişiyiz") == {"niyet": "selam"}  # hesap yoksa dokunmaz


def test_bekci_uretilmis_veride_yanlis_alarm_vermez() -> None:
    from dal.dil.anlama import sozel_problem_mi
    from dal.dil.uretec import uret

    egitim, gel = uret(20_000, 0)
    alarm = [r["metin"] for r in egitim + gel if r["hedef"]["niyet"] != "bilinmiyor" and sozel_problem_mi(r["metin"])]
    assert not alarm, alarm[:5]


def test_islem_tutarliligi_bekcisi() -> None:
    from dal.dil.anlama import islem_tutarli_mi
    from dal.onegitim.anlama import bekci, bekci_nedeni

    m = "önce 8 ile 2'yi çarp, sonra 5 çıkar"
    assert bekci({"niyet": "hesap", "ifade": "8*2*5"}, m) == {"niyet": "bilinmiyor"}
    assert bekci({"niyet": "hesap", "ifade": "8*2-5"}, m) == {"niyet": "hesap", "ifade": "8*2-5"}
    assert "uyuşmuyor" in (bekci_nedeni({"niyet": "hesap", "islem": "/", "a": 3, "b": 4}, "3'ün 4. kuvveti ne") or "")
    assert islem_tutarli_mi("705'i 20 ile çarpıp çıkan sayıya 5 ekle", {"niyet": "hesap", "ifade": "705*20+5"})
    assert islem_tutarli_mi("bunun yarısı ne", {"niyet": "hesap", "islem": "/", "a": "onceki", "b": 2})
    assert islem_tutarli_mi("merhaba", {"niyet": "selam"})


def test_islem_bekcisi_uretilmis_veride_yanlis_alarm_vermez() -> None:
    from dal.dil.anlama import islem_tutarli_mi
    from dal.dil.sema import kanonik
    from dal.dil.uretec import uret

    egitim, gel = uret(20_000, 0)
    alarm = [r["metin"] for r in egitim + gel if not islem_tutarli_mi(r["metin"], kanonik(r["hedef"]))]
    assert not alarm, alarm[:5]
