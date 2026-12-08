from __future__ import annotations

import gzip
import json
import random
from collections import Counter
from itertools import pairwise
from pathlib import Path

import pytest

from dal.bolucu.bpe import BAYT0, TEMEL0, Bolucu, egit, temel_alfabe
from dal.bolucu.hat import _sinirlar, bicimbirim_listesi, hazirla, sinir_uyumu
from dal.bolucu.on_bolme import BOSLUK, birlestir, on_parcalar

METIN = ("Evlerimizden çıktık. Türkiye'nin başkenti Ankara'dır; 1923'ten beri öyle. "
         "Evlerde, evlerden, evimize döndük. Öğrenciler evlerine gittiler.")


def _egitilmis(metin: str = METIN * 5, n: int = 80) -> Bolucu:
    c = Counter(on_parcalar(metin))
    k: Counter[str] = Counter()
    for t, m in c.items():
        for ch in t:
            k[ch] += m
    a = temel_alfabe(k, en_az=1)
    return Bolucu(a, egit(c.items(), a, n))


def test_on_bolme() -> None:
    p = list(on_parcalar("Türkiye'nin 2024 yılı, (iyi)."))
    assert p == [BOSLUK + "Türkiye", "'", "nin", BOSLUK + "2", "0", "2", "4", BOSLUK + "yılı", ",",
                 BOSLUK + "(", "iyi", ")", "."]
    assert birlestir(p) == "Türkiye'nin 2024 yılı, (iyi)."


def _rastgele_metin(rng: random.Random) -> str:
    parcalar = ["ev", "ler", " ", "  ", "   ", "\u2009", "\u202f", "\u3000", "\n", "\t", BOSLUK, BOSLUK * 2,
                "1923", "'", ".", ",", "😀", "日本", "ç", "İ", "\u0301", "<pad>", "x = 3"]
    return "".join(rng.choice(parcalar) for _ in range(rng.randint(0, 14)))


@pytest.mark.parametrize("tohum", range(5))
def test_on_bolme_ve_bolucu_kayipsiz(tohum: int) -> None:
    from dal.bolucu.on_bolme import normalle

    rng = random.Random(tohum)
    b = _egitilmis()
    for _ in range(400):
        m = normalle(_rastgele_metin(rng))
        assert birlestir(list(on_parcalar(m))) == m, repr(m)
        assert b.coz(b.kodla(m)) == m, repr(m)
    for m in ["", " ", "  ", " a", "a ", "a  b", "\na", " \na", BOSLUK, " " + BOSLUK + " ", "a\u2009b"]:
        assert b.coz(b.kodla(m)) == m, repr(m)


def test_gercek_isaret_karakteri_sozluge_girmez() -> None:
    b = _egitilmis()
    ids = b.kodla("a\u2581b")  # metindeki gerçek ▁
    assert [b.parcalar[i] for i in ids if i < TEMEL0] == ["<0xE2>", "<0x96>", "<0x81>"]


def _saf_bpe(turler: list[tuple[str, int]], alfabe: list[str], n: int) -> list[tuple[str, str]]:
    """Doğrudan tanım: her adımda tüm çiftleri yeniden say, en sığını (eşitlikte en küçük kimlik) birleştir."""
    sem = {ch: i for i, ch in enumerate(alfabe)}
    metin = list(alfabe)
    atom = {i for ch, i in sem.items() if ch.isdigit()}
    ws = [[sem.get(ch, -1) for ch in w] for w, _ in turler]
    fs = [f for _, f in turler]
    out = []
    for _ in range(n):
        say: Counter[tuple[int, int]] = Counter()
        for w, f in zip(ws, fs, strict=True):
            for a, b in pairwise(w):
                if a >= 0 and b >= 0 and a not in atom and b not in atom:
                    say[(a, b)] += f
        if not say:
            break
        (a, b), _c = min(say.items(), key=lambda kv: (-kv[1], kv[0]))
        yeni = len(metin)
        metin.append(metin[a] + metin[b])
        out.append((metin[a], metin[b]))
        for w in ws:
            i = 0
            while i < len(w) - 1:
                if w[i] == a and w[i + 1] == b:
                    w[i:i + 2] = [yeni]
                i += 1
    return out


@pytest.mark.parametrize("tohum", [0, 1, 2])
def test_artimli_egitim_saf_tanimla_ayni(tohum: int) -> None:
    rng = random.Random(tohum)
    harf = "aaabeeklmnrsıiü"
    turler = {}
    for _ in range(300):
        w = BOSLUK + "".join(rng.choice(harf) for _ in range(rng.randint(1, 9)))
        if rng.random() < 0.2:
            w += rng.choice("0123")  # rakamlar atomik
        if rng.random() < 0.05:
            w += "日"  # alfabe dışı
        turler[w] = rng.randint(1, 50)
    items = sorted(turler.items())
    alfabe = sorted(set("".join(turler)) - {"日"})
    assert egit(items, alfabe, 120) == _saf_bpe(items, alfabe, 120)


def test_gidis_donus_ve_bayt_yedegi() -> None:
    b = _egitilmis()
    for s in [METIN, "日本語 ve Ελληνικά karışık 😀 metin.", "<pad> <bos> yazısı özel değil", "x = 3, y = 12'ye"]:
        assert b.coz(b.kodla(s)) == s
    ids = b.kodla("😀")  # "▁" + 4 bayt
    assert b.parcalar[ids[0]] == BOSLUK and len(ids) == 5
    assert all(BAYT0 <= i < TEMEL0 for i in ids[1:])
    assert 0 not in b.kodla("<pad>") and 1 not in b.kodla("<bos>")


def test_rakamlar_hic_birlesmez() -> None:
    b = _egitilmis("1923 1923 1923 2024 2024 " * 50 + METIN)
    assert b.parcala("1923") == [BOSLUK, "1", "9", "2", "3"]
    assert all(not any(c.isdigit() for c in s + g) for s, g in b.birlestirmeler)


def test_kucuk_sozluk_az_birlesmeli_egitimle_ayni() -> None:
    c = Counter(on_parcalar(METIN * 5))
    k: Counter[str] = Counter("".join(t * m for t, m in c.items()))
    a = temel_alfabe(k, en_az=1)
    buyuk = Bolucu(a, egit(c.items(), a, 80), boyut=TEMEL0 + len(a) + 30)
    kucuk = Bolucu(a, egit(c.items(), a, 30))
    assert buyuk.birlestirmeler == kucuk.birlestirmeler
    assert buyuk.kodla(METIN) == kucuk.kodla(METIN)


def test_kaydet_yukle(tmp_path: Path) -> None:
    b = _egitilmis()
    b.kaydet(tmp_path / "b.json")
    c = Bolucu.yukle(tmp_path / "b.json")
    assert c.parcalar == b.parcalar and c.kodla(METIN) == b.kodla(METIN)
    (tmp_path / "x.json").write_text('{"bicim": "baska"}', encoding="utf-8")
    with pytest.raises(ValueError):
        Bolucu.yukle(tmp_path / "x.json")


def test_sinir_uyumu() -> None:
    assert _sinirlar(["ev", "ler", "den"]) == {2, 5}
    b = _egitilmis()
    u = sinir_uyumu(b, [["ev", "ler", "imiz", "den"]])
    assert 0.0 <= u["f1"] <= 1.0 and u["sozcuk"] == 1
    assert len(bicimbirim_listesi()) >= 100


def test_hat_uctan_uca(tmp_path: Path) -> None:
    d = tmp_path / "derlem"
    d.mkdir()
    rng = random.Random(0)
    kok = ["ev", "okul", "kitap", "masa", "göz", "yol", "deniz", "köy"]
    ek = ["", "ler", "de", "den", "imiz", "in", "e"]
    for pi in range(3):
        with gzip.open(d / f"parca-{pi:05d}.jsonl.gz", "wt", encoding="utf-8") as f:
            for a in range(40):
                ps = [" ".join(rng.choice(kok) + rng.choice(ek) for _ in range(12)) + "." for _ in range(3)]
                f.write(json.dumps({"id": str(a), "baslik": "t", "paragraflar": ps}, ensure_ascii=False) + "\n")
    (d / "kaynak.json").write_text(json.dumps({"kaynak_dosya": "deneme", "hat_surumu": 3}), encoding="utf-8")
    out = tmp_path / "b"
    s = hazirla(d, out, birlestirme=200, en_az=1, isci=1, boylar=(300, 400), sessiz=True)
    assert (out / "bolucu.json").exists() and (out / "sayim.tsv.gz").exists()
    r = (out / "rapor.md").read_text(encoding="utf-8")
    assert "| 300 |" in r and "deneme" in r
    for _boy, m, _u, _ in s["sonuclar"]:
        assert m["gidis_donus_hata"] == 0
    b = Bolucu.yukle(out / "bolucu.json")
    assert b.bilgi["olcum_parcasi"] == "parca-00002.jsonl.gz"
    assert "parca-00002.jsonl.gz" not in b.bilgi["egitim_parcalari"]
