"""A5/B1 uzun eğitim altyapısı: çok kaynaklı bölücü ve kodlama, kesintiye dayanıklı çok kaynaklı ön eğitim,
döngünün düzgün durdurması."""

from __future__ import annotations

import gzip
import json
import os
import random
import subprocess
import sys
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")

from dal.bolucu.hat import hazirla  # noqa: E402
from dal.dongu.ilerleme import DURDU_KODU, bildir  # noqa: E402
from dal.onegitim.egit import agirlik_dagit  # noqa: E402
from dal.onegitim.kodla import kodla  # noqa: E402

TR = ["ev", "okul", "kitap", "güneş", "deniz", "ağaç", "yol", "kalem", "çocuk", "şehir"]
EN = ["house", "school", "book", "sun", "sea", "tree", "road", "pen", "child", "city"]


def _derlem(kok: Path, ad: str, sozcukler: list[str], parca: int, konusma: bool = False) -> Path:
    d = kok / ad
    d.mkdir()
    rng = random.Random(ad)
    for p in range(parca):
        with gzip.open(d / f"parca-{p:05d}.jsonl.gz", "wt", encoding="utf-8") as f:
            for i in range(40):
                paras = [" ".join(rng.choice(sozcukler) for _ in range(30)) for _ in range(3)]
                satir = (
                    {"id": f"{p}-{i}", "mesajlar": [{"kisi": 1, "metin": m} for m in paras]}
                    if konusma
                    else {"id": f"{p}-{i}", "baslik": "b", "paragraflar": paras}
                )
                f.write(json.dumps(satir, ensure_ascii=False) + "\n")
    return d


def test_agirlik_dagitimi_tekrar_sinirini_korur() -> None:
    w = agirlik_dagit([100, 10_000, 10_000], [0.5, 0.25, 0.25], toplam=8_000, en_cok_tekrar=4)
    assert abs(sum(w) - 1) < 1e-9
    assert w[0] * 8_000 <= 4 * 100 + 1e-6  # küçük kaynak 4 kereden fazla okunmaz
    assert abs(w[1] - w[2]) < 1e-9  # artan pay eşit ağırlıklılara eşit dağılır


def test_cok_kaynakli_bolucu_kodlama_ve_kesintili_egitim(tmp_path: Path) -> None:
    tr = _derlem(tmp_path, "tr", TR, 3)
    ko = _derlem(tmp_path, "konusma", TR, 2, konusma=True)
    en = _derlem(tmp_path, "en", EN, 4)
    hazirla(
        [tr, ko, f"{en}@2"],
        tmp_path / "bolucu",
        birlestirme=200,
        en_az=1,
        isci=1,
        olcum_paragraf=50,
        boylar=(300,),
        sessiz=True,
    )
    bolucu = tmp_path / "bolucu" / "bolucu.json"
    bilgi = json.loads(bolucu.read_text(encoding="utf-8"))
    assert bilgi["bilgi"]["olcum_parcalari"] == {
        "tr": "parca-00002.jsonl.gz",
        "konusma": "parca-00001.jsonl.gz",
        "en": "parca-00003.jsonl.gz",
    }
    # eğitim: tr 0-1, konuşma 0, en 0-1 (@2 sınırı); ölçüm parçaları eğitime girmez
    assert len(bilgi["bilgi"]["egitim_parcalari"]) == 5

    kimlik = {}
    for ad, d in (("tr", tr), ("ko", ko), ("en", en)):
        kimlik[ad] = tmp_path / "k" / ad
        kodla(d, bolucu, kimlik[ad], boyut=300, isci=1, sessiz=True)
    # İngilizcenin doğrulaması, bölücünün görmediği son parça
    assert (
        json.loads((kimlik["en"] / "kimlikler.json").read_text())["dogrulama"]["parca"]
        == "parca-00003.jsonl.gz"
    )
    assert json.loads((kimlik["ko"] / "kimlikler.json").read_text())["egitim"]["kimlik"] > 0  # konuşma okunur

    cikti = tmp_path / "model"
    dur = tmp_path / "DUR"
    ortam = {
        **os.environ,
        "DAL_DUR": str(dur),
        "DAL_ILERLEME": str(tmp_path / "il.json"),
        "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src"),
    }
    komut = [
        sys.executable,
        "-m",
        "dal.onegitim",
        "egit",
        "--veri",
        f"{kimlik['tr']}=0.5",
        f"{kimlik['ko']}=0.2",
        f"{kimlik['en']}=0.3",
        "--bolucu",
        str(bolucu),
        "--cikti",
        str(cikti),
        "--boy",
        "minik",
        "--baglam",
        "32",
        "--yigin",
        "4",
        "--birikim",
        "1",
        "--hedef-jeton",
        str(40 * 4 * 32),
        "--dogrulama-araligi",
        "10",
        "--dogrulama-pencere",
        "12",
        "--cihaz",
        "cpu",
        "--bellek",
    ]
    # 1) durma işareti: kaydedip DURDU_KODU ile çıkar
    dur.write_text("dur")
    r = subprocess.run(komut, env=ortam, capture_output=True, text=True, timeout=300)
    assert r.returncode == DURDU_KODU, r.stdout + r.stderr
    assert (cikti / "son.pt").exists()
    # 2) sürdür ve bitir
    dur.unlink()
    r = subprocess.run([*komut, "--devam"], env=ortam, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (cikti / "model.dalm").exists()
    olcum = [json.loads(s) for s in (cikti / "olcum.jsonl").read_text().splitlines()]
    assert set(olcum[-1]["kaynaklar"]) == {"tr", "ko", "en"}
    log = (cikti / "egitim.log").read_text(encoding="utf-8")
    assert "kaynak en:" in log and "sürdürülüyor" in log
    il = json.loads((tmp_path / "il.json").read_text(encoding="utf-8"))
    assert il["toplam_adim"] == 40 and "adım" in il["ozet"]


def test_kodla_yarida_kalirsa_biten_parcalari_korur(tmp_path: Path) -> None:
    tr = _derlem(tmp_path, "tr", TR, 3)
    hazirla(
        [tr], tmp_path / "b", birlestirme=100, en_az=1, isci=1, olcum_paragraf=20, boylar=(320,), sessiz=True
    )
    gecici = tmp_path / "k" / "gecici"
    gecici.mkdir(parents=True)
    # önceki çalıştırmadan kalmış "bitti" görünen parça: kodla onu yeniden kodlamaz, olduğu gibi kullanır
    (gecici / "parca-00000.bin").write_bytes(b"\x01\x00\x05\x00")
    (gecici / "parca-00000.json").write_text("[2, 1, 7]")
    meta = kodla(tr, tmp_path / "b" / "bolucu.json", tmp_path / "k", boyut=320, isci=1, sessiz=True)
    assert meta["egitim"]["makale"] == 1 + 40
    assert not gecici.exists()


def test_ilerleme_ortam_yoksa_hicbir_sey_yazmaz(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DAL_ILERLEME", raising=False)
    bildir(50, ozet="x", zorla=True)
    monkeypatch.setenv("DAL_ILERLEME", str(tmp_path / "a" / "i.json"))
    bildir(150, 10, "y", zorla=True)
    assert json.loads((tmp_path / "a" / "i.json").read_text())["yuzde"] == 100


def test_ayar_en_hizli_calisani_secer(tmp_path: Path) -> None:
    tr = _derlem(tmp_path, "tr", TR, 3)
    hazirla(
        [tr], tmp_path / "b", birlestirme=100, en_az=1, isci=1, olcum_paragraf=20, boylar=(320,), sessiz=True
    )
    kodla(tr, tmp_path / "b" / "bolucu.json", tmp_path / "k", boyut=320, isci=1, sessiz=True)
    from dal.onegitim.ayarli import ayar

    assert (
        ayar(
            [
                "--veri",
                str(tmp_path / "k"),
                "--bolucu",
                str(tmp_path / "b" / "bolucu.json"),
                "--cikti",
                str(tmp_path / "m"),
                "--boy",
                "minik",
                "--baglam",
                "32",
                "--pencere",
                "4",
                "--adim",
                "2",
                "--cihaz",
                "cpu",
                "--dene",
                "2:0,1:1",
            ]
        )
        == 0
    )
    a = json.loads((tmp_path / "m" / "ayar.json").read_text())
    assert a["secilen"]["basarili"] and len(a["denemeler"]) == 2
    assert a["secilen"]["yigin"] * a["secilen"]["birikim"] == 4
