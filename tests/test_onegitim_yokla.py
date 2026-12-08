from __future__ import annotations

import gzip
import json
from collections import Counter
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")

from dal.bolucu.bpe import Bolucu, egit, temel_alfabe  # noqa: E402
from dal.bolucu.on_bolme import on_parcalar  # noqa: E402
from dal.onegitim.model import DilAyar, DilModeli, dalm_yaz  # noqa: E402
from dal.onegitim.yokla import bilgiler, cikar, main  # noqa: E402

ILLER = ["Bitlis", "Van", "Muş", "Ağrı", "Kars", "Rize", "Sinop", "Bolu", "Tokat", "Çorum", "Ordu"]


def _ad(i: int) -> str:
    return "abcdefghij"[i // 10] + "abcdefghij"[i % 10]


def _derlem(kok: Path) -> None:
    kok.mkdir()
    parcalar: list[list[list[str]]] = [[], [], []]
    for i in range(60):
        il = ILLER[i % len(ILLER)]
        ilce = "İlçe" + "abcde"[i % 5]
        parcalar[i % 3].append([f"Köy{_ad(i)}, {il} ilinin {ilce} ilçesine bağlı bir köydür. Nüfusu azdır."])
    for i, il in enumerate(ILLER):
        parcalar[i % 3].append([f"Merkez{i}, {il} ilinin bir ilçesidir. İlçe dağlıktır ve soğuktur."])
    # aynı adlı köy iki ayrı ilde: belirsiz, sorulmamalı
    parcalar[0].append(["Yenice, Van ilinin İlçeb ilçesine bağlı bir köydür."])
    parcalar[1].append(["Yenice, Kars ilinin İlçec ilçesine bağlı bir köydür."])
    for _ in range(5):
        parcalar[0].append(["Fransa'nın başkenti Paris'tir. Ülke büyüktür ve kalabalıktır."])
    parcalar[1].append(["Bugün Fransa'nın başkenti Paris, en büyük şehridir de."])
    parcalar[2].append(["Peru'nun başkenti Lima'dır. Ülke Güney Amerika'dadır ve dağlıktır."])
    for j, ps in enumerate(parcalar):
        with gzip.open(kok / f"parca-{j:05d}.jsonl.gz", "wt", encoding="utf-8") as f:
            for k, p in enumerate(ps):
                f.write(json.dumps({"id": k, "baslik": "x", "paragraflar": p}, ensure_ascii=False) + "\n")


def test_cikarma_ve_kontrol_grubu(tmp_path: Path) -> None:
    _derlem(tmp_path / "d")
    es = cikar(tmp_path / "d", "parca-00002.jsonl.gz", 1, lambda _: None)
    assert len(es["koy"]) == 62 and len(es["ilce"]) == len(ILLER) and len(es["baskent"]) == 7
    og = bilgiler(es, 1000, 1000)
    sorular = {(o.iliski, o.sablon.split(",")[0].split("'")[0]): o for o in og}
    assert ("koy-il", "Yenice") not in sorular  # belirsiz ad atlandı
    assert sorular[("koy-il", "Köy" + _ad(2))].kontrol and not sorular[("koy-il", "Köy" + _ad(0))].kontrol
    bas = {o.cevap: o for o in og if o.iliski == "baskent"}
    assert bas["Paris"].gorulme == 6 and not bas["Paris"].kontrol  # "Bugün Fransa" → Fransa
    assert bas["Lima"].kontrol and bas["Lima"].gorulme == 0
    for o in og:
        assert o.cevap in o.secenekler and len(set(o.secenekler)) == len(o.secenekler)
        assert o.sablon.format(o.cevap).startswith(o.baslangic)


def test_yoklama_uctan_uca(tmp_path: Path) -> None:
    _derlem(tmp_path / "d")
    satir: list[str] = []
    for p in sorted((tmp_path / "d").glob("*.gz")):
        with gzip.open(p, "rt", encoding="utf-8") as f:
            satir += [json.loads(line)["paragraflar"][0] for line in f]
    metin = " ".join(satir)
    c = Counter(on_parcalar(metin))
    k: Counter[str] = Counter("".join(t * n for t, n in c.items()))
    a = temel_alfabe(k, en_az=1)
    b = Bolucu(a, egit(c.items(), a, 50), {"olcum_parcasi": "parca-00002.jsonl.gz"})
    b.kaydet(tmp_path / "bolucu.json")
    torch.manual_seed(0)
    dalm_yaz(DilModeli(DilAyar(sozluk=b.boyut, d=32, katman=1, baslik=4, baglam=128)), tmp_path / "m.dalm",
             {"adim": 0})
    assert main(["--model", str(tmp_path / "m.dalm"), "--bolucu", str(tmp_path / "bolucu.json"),
                 "--derlem", str(tmp_path / "d"), "--klasor", str(tmp_path / "y"), "--isci", "1",
                 "--cihaz", "cpu"]) == 0
    r = (tmp_path / "y" / "yoklama.md").read_text(encoding="utf-8")
    assert "koy-il" in r and "kontrol" in r and "Başkentler" in r
    jl = (tmp_path / "y" / "yoklama.jsonl").read_text(encoding="utf-8")
    satirlar = [json.loads(s) for s in jl.splitlines()]
    assert satirlar and all({"secilen", "secmeli", "uretim", "devam"} <= set(s["sonuc"]) for s in satirlar)
