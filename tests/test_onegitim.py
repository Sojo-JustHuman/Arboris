from __future__ import annotations

import gzip
import json
import random
from collections import Counter
from pathlib import Path

import pytest

torch = pytest.importorskip("torch")

from dal.bolucu.bpe import Bolucu, egit, temel_alfabe  # noqa: E402
from dal.bolucu.on_bolme import on_parcalar  # noqa: E402
from dal.onegitim.kodla import BOS, SATIR, kodla  # noqa: E402
from dal.onegitim.model import (  # noqa: E402
    DilAyar,
    DilModeli,
    dalm_oku,
    dalm_yaz,
    rope_tablolari,
    rope_uygula,
)

AYAR = DilAyar(sozluk=300, d=32, katman=2, baslik=4, baglam=16)


def test_nedensellik_gelecek_gecmisi_etkilemez() -> None:
    torch.manual_seed(0)
    m = DilModeli(AYAR).eval()
    x = torch.randint(0, 300, (1, 16))
    y = x.clone()
    y[0, 10:] = torch.randint(0, 300, (6,))
    a, _ = m(x)
    b, _ = m(y)
    assert torch.allclose(a[0, :10], b[0, :10], atol=1e-5)
    assert not torch.allclose(a[0, 10:], b[0, 10:], atol=1e-3)


def test_rope_goreli_konum() -> None:
    # RoPE: q·k yalnızca konum farkına bağlıdır
    cos, sin = rope_tablolari(8, 32, 10_000.0)
    q, k = torch.randn(8), torch.randn(8)

    def at(v: torch.Tensor, pos: int) -> torch.Tensor:
        x = torch.zeros(1, 1, 32, 8)
        x[0, 0, pos] = v
        return rope_uygula(x, cos, sin)[0, 0, pos]

    assert torch.allclose(at(q, 5) @ at(k, 2), at(q, 20) @ at(k, 17), atol=1e-5)
    assert torch.allclose(at(q, 7).norm(), q.norm(), atol=1e-5)


def test_kayip_duser_ve_dalm_gidis_donus(tmp_path: Path) -> None:
    torch.manual_seed(0)
    m = DilModeli(AYAR)
    veri = torch.tensor([list(range(i, i + 17)) for i in range(0, 64, 4)]) % 50
    opt = torch.optim.AdamW(m.parameters(), lr=3e-3)
    ilk = None
    for _ in range(60):
        _, k = m(veri[:, :-1], veri[:, 1:])
        assert k is not None
        ilk = ilk if ilk is not None else float(k.detach())
        opt.zero_grad()
        k.backward()
        opt.step()
    assert float(k.detach()) < ilk / 3
    dalm_yaz(m, tmp_path / "m.dalm", {"not": "test"})
    m2, meta = dalm_oku(tmp_path / "m.dalm")
    assert meta["not"] == "test" and meta["ayar"]["d"] == 32
    m.eval()
    m2.eval()
    assert torch.equal(m(veri[:, :-1])[0], m2(veri[:, :-1])[0])
    assert len(m.uret([1, 2, 3], 5, sicaklik=0)) == 5


def _kucuk_derlem(tmp_path: Path) -> tuple[Path, Path]:
    d = tmp_path / "derlem"
    d.mkdir()
    rng = random.Random(0)
    kok = ["ev", "okul", "kitap", "masa", "göz", "yol", "deniz", "köy"]
    ek = ["", "ler", "de", "den", "imiz", "in", "e"]
    for pi in range(3):
        with gzip.open(d / f"parca-{pi:05d}.jsonl.gz", "wt", encoding="utf-8") as f:
            for a in range(60):
                ps = [" ".join(rng.choice(kok) + rng.choice(ek) for _ in range(12)) + "." for _ in range(2)]
                f.write(json.dumps({"id": str(a), "baslik": "t", "paragraflar": ps}, ensure_ascii=False) + "\n")
    c: Counter[str] = Counter()
    for pi in range(2):
        with gzip.open(d / f"parca-{pi:05d}.jsonl.gz", "rt", encoding="utf-8") as f:
            for line in f:
                for p in json.loads(line)["paragraflar"]:
                    c.update(on_parcalar(p))
    k: Counter[str] = Counter("".join(t * n for t, n in c.items()))
    a = temel_alfabe(k, en_az=1)
    b = Bolucu(a, egit(c.items(), a, 40), {"olcum_parcasi": "parca-00002.jsonl.gz"})
    b.kaydet(tmp_path / "bolucu.json")
    return d, tmp_path / "bolucu.json"


def test_kodla(tmp_path: Path) -> None:
    import numpy as np

    d, bol = _kucuk_derlem(tmp_path)
    meta = kodla(d, bol, tmp_path / "k", boyut=Bolucu.yukle(bol).boyut, isci=1, sessiz=True)
    e = np.fromfile(tmp_path / "k" / "egitim.bin", dtype="<u2")
    v = np.fromfile(tmp_path / "k" / "dogrulama.bin", dtype="<u2")
    assert len(e) == meta["egitim"]["kimlik"] and len(v) == meta["dogrulama"]["kimlik"]
    assert meta["dogrulama"]["parca"] == "parca-00002.jsonl.gz"
    assert int((e == BOS).sum()) == 120 and int((v == BOS).sum()) == 60
    # ilk makale geri çözülebilir: <bos> p1 <satır> p2
    b = Bolucu.yukle(bol)
    ilk = list(e[1:list(e[1:]).index(BOS) + 1])
    i = ilk.index(SATIR)
    with gzip.open(d / "parca-00000.jsonl.gz", "rt", encoding="utf-8") as f:
        ps = json.loads(f.readline())["paragraflar"]
    assert b.coz(ilk[:i]) == ps[0] and b.coz(ilk[i + 1:]) == ps[1]


def test_egit_durdur_surdur_kesintisizle_ayni(tmp_path: Path) -> None:
    from dal.onegitim.egit import main

    d, bol = _kucuk_derlem(tmp_path)
    boy = Bolucu.yukle(bol).boyut
    kodla(d, bol, tmp_path / "k", boyut=boy, isci=1, sessiz=True)
    ortak = ["--veri", str(tmp_path / "k"), "--bolucu", str(bol), "--boy", "minik", "--baglam", "16",
             "--yigin", "4", "--birikim", "2", "--isinma", "2", "--en-cok-adim", "8", "--dogrulama-araligi", "4",
             "--kaydet-araligi", "100", "--dogrulama-pencere", "8", "--cihaz", "cpu"]
    assert main([*ortak, "--cikti", str(tmp_path / "a")]) == 0
    assert main([*ortak, "--cikti", str(tmp_path / "b"), "--kes-adim", "3"]) == 0
    assert main([*ortak, "--cikti", str(tmp_path / "b"), "--devam"]) == 0
    a = torch.load(tmp_path / "a" / "son.pt", weights_only=False)
    b = torch.load(tmp_path / "b" / "son.pt", weights_only=False)
    assert a["adim"] == b["adim"] == 8
    for ad in a["model"]:
        assert torch.equal(a["model"][ad], b["model"][ad]), ad
    assert (tmp_path / "a" / "model.dalm").exists()
    m, meta = dalm_oku(tmp_path / "a" / "model.dalm")
    assert meta["bolucu"]["boyut"] == boy and m.ayar.sozluk == boy
    with pytest.raises(SystemExit):  # var olan klasöre --devam olmadan başlanmaz
        main([*ortak, "--cikti", str(tmp_path / "a")])
