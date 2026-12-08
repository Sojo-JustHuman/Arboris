"""Öğrenilmiş anlayıcının altyapısı: ön işleme, çıktı dili, kısıtlı çözme, dosya biçimi, model.

PyTorch kurulu değilse modelle ilgili testler atlanır; ön işleme ve dosya biçimi testleri her zaman çalışır.
"""

from __future__ import annotations

import array
import random
from pathlib import Path

import pytest

from dal.dil.degerlendir import oku
from dal.dil.model.dosya import oku as dalm_oku
from dal.dil.model.dosya import yaz as dalm_yaz
from dal.dil.model.onisleme import EOS, Dilbilgisi, Uyusmaz, dogrusal, geri, girdi
from dal.dil.sema import kanonik

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(("text", "metin", "sayilar"), [
    ("1000'den bir çıkar", "§1'den §2 cikar", (1000, 1)),
    ("Bin iki yüz otuz dördü 12'ye böl", "§1'u §2'ye bol", (1234, 12)),
    ("peki bunun yarısı?", "peki bunun yarisi?", ()),
    ("7x8", "§1 x §2", (7, 8)),
    ("uc yuz on alti carpi iki", "§1 carpi §2", (316, 2)),
])
def test_numbers_become_placeholders(text: str, metin: str, sayilar: tuple[int, ...]) -> None:
    g = girdi(text)
    assert (g.metin, g.sayilar) == (metin, sayilar)


def test_linearization_roundtrip_on_all_data() -> None:
    rows = oku(ROOT / "veri" / "degerlendirme" / "el_yazisi.jsonl")
    rng = random.Random(0)
    from dal.dil.uretec import uret
    train, dev = uret(2000, seed=5)
    for r in rows + rng.sample(train + dev, 1500):
        g = girdi(r["metin"])
        h = kanonik(r["hedef"])
        toks = dogrusal(h, g.sayilar)
        assert kanonik(geri(toks, g.sayilar)) == h
        gram = Dilbilgisi(len(g.sayilar))
        for i, t in enumerate([*toks, EOS]):
            assert t in gram.izinli(toks[:i]), (r["metin"], toks, i)


def test_target_number_must_be_in_sentence() -> None:
    with pytest.raises(Uyusmaz):
        dogrusal({"niyet": "hesap", "islem": "+", "a": 12, "b": 99}, (12, 7))
    # karesi / yarısı için 2 ve 3 sabitleri cümlede olmasa da kullanılabilir
    assert dogrusal({"niyet": "hesap", "islem": "/", "a": "onceki", "b": 2}, ()) == ["hesap", "/", "onceki", "k2"]


def test_grammar_never_offers_missing_slots() -> None:
    g = Dilbilgisi(2)
    assert "s3" not in g.izinli(["hesap", "+"])
    assert {"s1", "s2", "onceki"} <= g.izinli(["hesap", "+"])
    assert g.izinli(["hesap", "+", "s1", "s2"]) == {EOS}
    assert EOS not in g.izinli(["ifade", "(", "s1", "+", "s2"])  # parantez kapanmadan bitmez


def test_dalm_file_roundtrip(tmp_path: Path) -> None:
    w = array.array("f", [1.5, -2.0, 3.25, 0.0, 7.0, 8.5])
    dalm_yaz(tmp_path / "m.dalm", {"surum": 1, "not": "deneme"}, [("a", [2, 3], w.tobytes())])
    meta, tensors = dalm_oku(tmp_path / "m.dalm")
    assert meta["not"] == "deneme"
    shape, arr = tensors["a"]
    assert shape == [2, 3] and list(arr) == list(w)
    (tmp_path / "bozuk.dalm").write_bytes(b"baska bir sey")
    with pytest.raises(ValueError):
        dalm_oku(tmp_path / "bozuk.dalm")


torch = pytest.importorskip("torch")


def test_model_trains_to_overfit_a_tiny_set(tmp_path: Path) -> None:
    """Küçük bir sette eğitim kaybı düşmeli ve model ezberleyebilmeli (hattın uçtan uca çalıştığının kanıtı)."""
    from dal.dil.model.ag import AnlamaModeli, Ayar
    from dal.dil.model.anlayici import coz, kodla_girdi
    from dal.dil.model.onisleme import BOS, CIKTI_SOZLUK, PAD

    torch.manual_seed(0)
    rows = [("12 artı 7", {"niyet": "hesap", "islem": "+", "a": 12, "b": 7}),
            ("12 çarpı 7", {"niyet": "hesap", "islem": "*", "a": 12, "b": 7}),
            ("nasıl buldun", {"niyet": "aciklama"}),
            ("bugün hava nasıl", {"niyet": "bilinmiyor"})]
    items = []
    for m, h in rows:
        g = girdi(m)
        items.append((g.metin, dogrusal(h, g.sayilar), g.sayilar, h))
    chars = sorted({ch for m, *_ in items for ch in m})
    harfler = {ch: i for i, ch in enumerate([PAD, "<?>", *chars])}
    simgeler = list(CIKTI_SOZLUK)
    sidx = {s: i for i, s in enumerate(simgeler)}
    model = AnlamaModeli(Ayar(len(harfler), len(simgeler), d=32, baslik=2, kodlayici=1, cozucu=1, ileri=64,
                              birakma=0.0))
    opt = torch.optim.Adam(model.parameters(), lr=3e-3)
    xs = [kodla_girdi(m, harfler, 64) for m, *_ in items]
    ys = [[sidx[BOS], *[sidx[t] for t in toks], sidx["<son>"]] for _, toks, *_ in items]
    x = torch.full((4, max(map(len, xs))), harfler[PAD])
    y = torch.full((4, max(map(len, ys))), sidx[PAD])
    for i, (a, b) in enumerate(zip(xs, ys, strict=True)):
        x[i, : len(a)] = torch.tensor(a)
        y[i, : len(b)] = torch.tensor(b)
    pad = x == harfler[PAD]
    first = None
    for _ in range(300):
        logits = model(x, pad, y[:, :-1])
        loss = torch.nn.functional.cross_entropy(logits.reshape(-1, logits.shape[-1]), y[:, 1:].reshape(-1),
                                                 ignore_index=sidx[PAD])
        first = first if first is not None else loss.item()
        opt.zero_grad()
        loss.backward()
        opt.step()
    assert loss.item() < first / 10
    model.eval()
    preds = coz(model, [m for m, *_ in items], [s for _, _, s, _ in items], {**harfler}, simgeler)
    for (_, _, s, h), (p, conf) in zip(items, preds, strict=True):
        assert kanonik(geri(p, s)) == kanonik(h) and conf > 0.5


def test_trained_model_file_if_present() -> None:
    """Eğitilmiş model dosyası varsa: elle yazılmış sette kurallardan fazla yanlış yapmamalı."""
    path = ROOT / "modeller" / "anlama.dalm"
    if not path.exists():
        pytest.skip("modeller/anlama.dalm yok (eğitmek için: python -m dal.dil.model.egit)")
    from dal.dil.degerlendir import degerlendir
    from dal.dil.model.anlayici import OgrenilmisAnlayici
    rows = oku(ROOT / "veri" / "degerlendirme" / "el_yazisi.jsonl")
    res = degerlendir(OgrenilmisAnlayici(path), rows)
    assert res.yanlis <= 2, res.ozet()
