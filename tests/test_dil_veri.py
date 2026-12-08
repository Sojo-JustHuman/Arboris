"""Anlama modeli altyapısı: şema, Türkçe veri üreteci, ölçüm düzeneği, kayıt ve etiketleme."""

from __future__ import annotations

import json
import random
from pathlib import Path

import pytest

from dal.dil.anlama import Anlamadim, Durum, Hesap, KuralAnlayici
from dal.dil.degerlendir import degerlendir, oku
from dal.dil.etiketle import kisa
from dal.dil.metin import Case, read_digit_number, read_number_words
from dal.dil.sema import SemaHatasi, ifade_kanonik, json_niyet, kanonik, niyet_json
from dal.dil.sohbet import Dal
from dal.dil.uretec import KALIPLAR, aileler_bol, ornek, sayi_yazi, uret, yaz

ROOT = Path(__file__).resolve().parents[1]


# ------------------------------------------------------------------ şema
def test_schema_roundtrip_and_canonical_form() -> None:
    for d in [{"niyet": "hesap", "islem": "*", "a": 12, "b": 7},
              {"niyet": "hesap", "ifade": "(3+4)*5"},
              {"niyet": "iddia", "islem": "#", "a": 3, "b": 4, "deger": 15},
              {"niyet": "kip", "hesap": False, "soru": {"niyet": "hesap", "islem": "+", "a": 1, "b": 2}},
              {"niyet": "duzeltme", "deger": 56}, {"niyet": "bilinmiyor"}, {"niyet": "onay"}]:
        assert kanonik(d) == d
    assert kanonik({"niyet": "hesap", "ifade": "(3)+(4)"}) == {"niyet": "hesap", "islem": "+", "a": 3, "b": 4}
    assert ifade_kanonik("(3)+(4)+(5)") == "3+4+5"
    assert kanonik({"niyet": "hesap", "islem": "*", "a": "onceki", "b": 3}) == \
        {"niyet": "hesap", "islem": "*", "a": "onceki", "b": 3}


def test_schema_rejects_bad_and_invented_numbers() -> None:
    with pytest.raises(SemaHatasi):
        json_niyet({"niyet": "hesap", "islem": "%%", "a": 1, "b": 2})
    with pytest.raises(SemaHatasi):
        json_niyet({"niyet": "hesap", "islem": "+", "a": 1, "b": 2, "cevap": 3})
    with pytest.raises(SemaHatasi):
        json_niyet({"niyet": "hesap", "islem": "+", "a": 1, "b": 99}, sayilar={1.0, 2.0})
    with pytest.raises(SemaHatasi):
        json_niyet({"niyet": "hesap", "islem": "*", "a": "onceki", "b": 2})  # önceki sonuç yok


# ------------------------------------------------------------------ Türkçe üretim
@pytest.mark.parametrize(("n", "case", "bicim", "want"), [
    (7, Case.BELIRTME, "rakam", "7'yi"), (8, Case.BELIRTME, "rakam", "8'i"), (4, Case.BELIRTME, "rakam", "4'ü"),
    (6, Case.YONELME, "rakam", "6'ya"), (1000, Case.AYRILMA, "rakam", "1000'den"),
    (3, Case.BULUNMA, "rakam", "3'te"), (9, Case.TAMLAYAN, "rakam", "9'un"), (7, Case.VASITA, "rakam", "7'yle"),
    (4, Case.BELIRTME, "yazi", "dördü"), (4, Case.YONELME, "yazi", "dörde"), (4, Case.AYRILMA, "yazi", "dörtten"),
    (12, Case.BELIRTME, "yazi", "on ikiyi"), (12, Case.BELIRTME, "bitisik", "onikiyi"),
    (2_000_000, Case.AYRILMA, "rakam", "2000000'dan"), (1500, Case.YALIN, "binlik", "1.500"),
])
def test_suffix_morphology(n: int, case: Case, bicim: str, want: str) -> None:
    assert yaz(n, case, bicim) == want


def test_number_words() -> None:
    assert sayi_yazi(1234) == ["bin", "iki", "yüz", "otuz", "dört"]
    assert sayi_yazi(100) == ["yüz"] and sayi_yazi(1000) == ["bin"] and sayi_yazi(2000) == ["iki", "bin"]
    assert sayi_yazi(1_000_000) == ["bir", "milyon"]


def test_writer_and_reader_agree() -> None:
    """Üretecin yazdığı her sayı okuyucu katmandan aynı değer ve hâlle geri okunmalı."""
    rng = random.Random(0)
    for _ in range(3000):
        n = rng.choice([rng.randint(0, 20), rng.randint(0, 999), rng.randint(1000, 9_999_999)])
        case = rng.choice([Case.YALIN, Case.BELIRTME, Case.YONELME, Case.AYRILMA, Case.BULUNMA, Case.TAMLAYAN])
        bicim = rng.choice(["rakam", "yazi", "bitisik", "binlik"])
        t = yaz(n, case, bicim)
        if bicim in ("rakam", "binlik"):
            assert read_digit_number(t) == (n, case), t
        else:
            got = read_number_words(t.split(), 0)
            assert got is not None and (got.value, got.case, got.words) == (n, case, len(t.split())), t


def test_generated_targets_are_valid_and_families_split() -> None:
    rng = random.Random(1)
    for k in KALIPLAR:
        for _ in range(5):
            _, target = ornek(k, rng)
            assert kanonik(target) == kanonik(kanonik(target))
    train, dev = uret(3000, seed=2)
    held = aileler_bol(KALIPLAR, seed=2)
    assert {r["aile"] for r in dev} <= held
    assert not {r["aile"] for r in train} & held  # geliştirme aileleri eğitimde hiç yok
    assert not {r["metin"] for r in train} & {r["metin"] for r in dev}


def test_no_ambiguous_number_sentences_generated() -> None:
    """Yazıyla yan yana iki sayı ve zamirle karışan "onu/ona" üretilmez."""
    train, dev = uret(6000, seed=3)
    for r in train + dev:
        words = r["metin"].lower().replace("?", "").replace(".", "").split()
        assert not {"onu", "ona", "ondan", "onun"} & set(words) or r["hedef"].get("a") == "onceki" \
            or r["hedef"].get("b") == "onceki" or r["hedef"]["niyet"] != "hesap", r


# ------------------------------------------------------------------ kural anlayıcının deneyle bulunan hataları
@pytest.mark.parametrize(("text", "want"), [
    ("815 / 10 sonucu ne", Hesap("/", 815, 10)),          # "sonucu" bu ifadenin sonucu, gönderme değil
    ("uc yuz on alti carpi iki", Hesap("*", 316, 2)),    # Türkçe karaktersiz
    ("dort / on bir ne eder", Hesap("/", 4, 11)),
])
def test_rule_fixes(text: str, want: Hesap) -> None:
    assert KuralAnlayici().anla(text, Durum(son_deger=42)) == want


@pytest.mark.parametrize("text", ["10 5", "3 ve 4", "(2)(3)"])
def test_adjacent_numbers_are_not_glued(text: str) -> None:
    assert isinstance(KuralAnlayici().anla(text, Durum(son_deger=42)), Anlamadim)


# ------------------------------------------------------------------ ölçüm
class Sabit:
    ad = "sabit"

    def __init__(self, n):  # type: ignore[no-untyped-def]
        self.n = n

    def anla(self, metin, durum):  # type: ignore[no-untyped-def]
        return self.n


def test_scoring_counts_wrong_separately_from_abstain() -> None:
    rows = [{"metin": "12 artı 7", "hedef": {"niyet": "hesap", "islem": "+", "a": 12, "b": 7}},
            {"metin": "bugün hava", "hedef": {"niyet": "bilinmiyor"}}]
    always_unknown = degerlendir(Sabit(Anlamadim("")), rows)
    assert (always_unknown.dogru, always_unknown.cekimser, always_unknown.yanlis) == (1, 1, 0)
    always_add = degerlendir(Sabit(Hesap("+", 12, 7)), rows)
    assert (always_add.dogru, always_add.cekimser, always_add.yanlis) == (1, 0, 1)  # alan dışını hesap sanmak yanlış


def test_hand_written_set_is_valid_and_rule_baseline_never_wrong() -> None:
    rows = oku(ROOT / "veri" / "degerlendirme" / "el_yazisi.jsonl")
    assert len(rows) >= 100
    for r in rows:
        kanonik(r["hedef"])
    res = degerlendir(KuralAnlayici(), rows)
    assert res.yanlis == 0 and res.dogru / res.n > 0.8


# ------------------------------------------------------------------ kayıt ve etiketleme
def test_opt_in_log_of_unclear_sentences(tmp_path: Path) -> None:
    log = tmp_path / "kayit.jsonl"
    d = Dal(kayit=log)
    for m in ("12 artı 7", "peki bunun yarısı?", "bugün hava nasıl"):
        d.soyle(m)
    rows = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()]
    assert [r["metin"] for r in rows] == ["peki bunun yarısı?", "bugün hava nasıl"]
    assert not (tmp_path / "baska").exists()
    assert Dal().kayit is None  # varsayılan kapalı


def test_labeling_shorthand() -> None:
    assert kisa("hesap * 12 7") == {"niyet": "hesap", "islem": "*", "a": 12, "b": 7}
    assert kisa("hesap / onceki 2") == {"niyet": "hesap", "islem": "/", "a": "onceki", "b": 2}
    assert kisa("ifade (3+4)*5") == {"niyet": "hesap", "ifade": "(3+4)*5"}
    assert kisa("duzeltme 56") == {"niyet": "duzeltme", "deger": 56}
    assert kisa("bilinmiyor") == {"niyet": "bilinmiyor"}
    with pytest.raises(SemaHatasi):
        kisa("uydurma")
    assert niyet_json(Hesap("+", 1, 2)) == kisa("hesap + 1 2")
