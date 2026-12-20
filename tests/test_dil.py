"""Türkçe konuşma katmanı: sayılar, anlama, sohbet akışları, kalıcı hafıza, dil modeli bağlantısı."""

from __future__ import annotations

import json
import random
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from dal.dil.anlama import (
    Acikla,
    Anlamadim,
    Durum,
    Duzeltme,
    Genelle,
    Guven,
    Hesap,
    Icat,
    Iddia,
    Kip,
    Koken,
    KuralAnlayici,
    Onay,
    Yetenek,
)
from dal.dil.llm import ModelAnlayici, ollama
from dal.dil.metin import Case, fmt_number, read_digit_number, read_number_words
from dal.dil.sohbet import Dal
from dal.interfaces import Method
from dal.math import REGION


# ------------------------------------------------------------------ sayılar
@pytest.mark.parametrize(("text", "value", "case"), [
    ("bin iki yüz otuz dört", 1234, Case.YALIN),
    ("onbeş", 15, Case.YALIN),
    ("ikibin", 2000, Case.YALIN),
    ("yediyi", 7, Case.BELIRTME),
    ("dördü", 4, Case.BELIRTME),
    ("sekize", 8, Case.YONELME),
    ("üçten", 3, Case.AYRILMA),
    ("bir milyon üç yüz bin", 1_300_000, Case.YALIN),
    ("on bir bin yüz on bir", 11_111, Case.YALIN),
    ("üç virgül beş", 3.5, Case.YALIN),
])
def test_number_words(text: str, value: float, case: Case) -> None:
    got = read_number_words(text.split(), 0)
    assert got is not None and got.value == value and got.case is case and got.words == len(text.split())


def test_number_words_reject_ungrammatical() -> None:
    assert read_number_words(["iki", "iki"], 0).words == 1  # type: ignore[union-attr]
    assert read_number_words(["bin", "bin"], 0).words == 1  # type: ignore[union-attr]
    assert read_number_words(["elma"], 0) is None


@pytest.mark.parametrize(("tok", "value", "case"), [
    ("12'ye", 12, Case.YONELME), ("1.000.000", 1_000_000, Case.YALIN), ("3,5", 3.5, Case.YALIN),
    ("1000'den", 1000, Case.AYRILMA), ("48'i", 48, Case.BELIRTME), ("1.500", 1500, Case.YALIN),
])
def test_digit_numbers(tok: str, value: float, case: Case) -> None:
    assert read_digit_number(tok) == (value, case)


def test_turkish_formatting() -> None:
    assert fmt_number(1234567) == "1.234.567"
    assert fmt_number(-1000) == "-1.000"
    assert fmt_number(3.5) == "3,5"
    assert fmt_number(2.0) == "2"
    assert fmt_number(10 / 3) == "3,333333333"


# ------------------------------------------------------------------ anlama
SENTENCES = [
    ("12 artı 7 kaç?", Hesap("+", 12, 7)),
    ("on iki çarpı yedi kaç eder", Hesap("*", 12, 7)),
    ("yüz bölü dört", Hesap("/", 100, 4)),
    ("2 üzeri 10", Hesap("^", 2, 10)),
    ("3 + 4 * 5", Hesap(ifade="3+4*5")),
    ("12 ile 7'yi topla", Hesap("+", 12, 7)),
    ("1000'den 1 çıkar", Hesap("-", 1000, 1)),
    ("1'i 1000'den çıkar", Hesap("-", 1000, 1)),
    ("48'i 6'ya böl", Hesap("/", 48, 6)),
    ("6'ya 48'i böl", Hesap("/", 48, 6)),
    ("on beşten üç çıkar", Hesap("-", 15, 3)),
    ("yedi ile sekizi çarp", Hesap("*", 7, 8)),
    ("5 ile 8'in çarpımı", Hesap("*", 5, 8)),
    ("9'un karesi", Hesap("^", 9, 2)),
    ("bunu 3 ile çarp", Hesap("*", 42, 3)),
    ("sonuca 8 ekle", Hesap("+", 42, 8)),
    ("bu sayının karesi", Hesap("^", 42, 2)),
    ("nasıl buldun?", Acikla()),
    ("emin misin?", Guven()),
    ("3 artı 4 doğru mu?", Guven(Hesap("+", 3, 4))),
    ("nereden biliyorsun", Koken()),
    ("ne yapabiliyorsun", Yetenek()),
    ("yanlış, 56 olmalı", Duzeltme(56)),
    ("evet doğru", Onay()),
    ("3 # 4 = 15", Iddia("#", 3, 4, 15)),
    ("2 # 5 10 eder", Iddia("#", 2, 5, 10)),
    ("7 çarpı 8 = 57", Iddia("*", 7, 8, 57)),
    ("hesap yapmadan cevapla: 123 çarpı 456", Kip(False, Hesap("*", 123, 456))),
    ("hesap yapmadan cevapla: 9000'den 1 çıkar", Kip(False, Hesap("-", 9000, 1))),
    ("kendi yöntemini bul", Icat()),
    ("bundan bir kural çıkar", Genelle()),
]


@pytest.mark.parametrize(("text", "want"), SENTENCES)
def test_understanding(text: str, want: object) -> None:
    assert KuralAnlayici().anla(text, Durum(son_deger=42)) == want


@pytest.mark.parametrize("text", ["bugün hava nasıl", "5 elma ile 3 armut", "karekök 16", "",
                                  "on iki tane yedili grupta toplam kaç kişi var",
                                  "şu iki sayıyı topla: 12 ve 7"])
def test_does_not_guess(text: str) -> None:
    assert isinstance(KuralAnlayici().anla(text, Durum()), Anlamadim)


def test_reference_without_previous_answer() -> None:
    got = KuralAnlayici().anla("bunu 3 ile çarp", Durum())
    assert isinstance(got, Anlamadim) and "önce" in got.neden
    # tek terimli işlemler de ("bunun karesi") aynı genel kurala uyar: eskiden "None ^ 2 tanımsız" derdi
    for s in ("Bunun karesi nedir?", "bunun küpü", "sonucun karesi kaç"):
        got = KuralAnlayici().anla(s, Durum())
        assert isinstance(got, Anlamadim) and "önce" in got.neden, s
    assert "None" not in Dal().soyle("Bunun karesi nedir?").metin


# ------------------------------------------------------------------ sohbet
def test_compute_remember_explain() -> None:
    d = Dal()
    assert d.soyle("12 artı 7 kaç?").metin.startswith("12 + 7 = 19")
    assert "doğrudan hesapladım" in d.soyle("nasıl buldun?").metin
    y = d.soyle("on iki artı yedi")
    assert y.cevaplar[0].method is Method.HAFIZA and "(hafızadan)" in y.metin
    assert "hafızamda vardı" in d.soyle("nasıl buldun").metin
    assert d.soyle("bunu 3 ile çarp").metin.startswith("19 × 3 = 57")
    assert "tanımsız" in d.soyle("5 bölü 0").metin


def test_user_claim_is_checked_not_believed() -> None:
    d = Dal()
    assert "Bence değil" in d.soyle("7 çarpı 8 = 57").metin
    assert "Evet, doğru" in d.soyle("7 çarpı 8 = 56").metin
    d.soyle("12 çarpı 7")
    assert "Benim cevabım doğru" in d.soyle("yanlış, 85 olmalı").metin


def invented_dal() -> Dal:
    d = Dal()
    assert "buldum" in d.soyle("kendi yöntemini bul").metin
    rng = random.Random(1)
    for _ in range(10):
        d.soyle(f"{rng.randint(100, 9999)} çarpı {rng.randint(100, 9999)}")
        a, b = sorted((rng.randint(100, 9999), rng.randint(100, 9999)), reverse=True)
        d.soyle(f"{a} eksi {b}")
    return d


def test_offline_answers_with_invented_method_and_explains_it() -> None:
    d = invented_dal()
    d.soyle("hesap yapmadan cevapla")
    y = d.soyle("98765 çarpı 4321")
    assert y.cevaplar[0].method is Method.YONTEM and "426.763.565" in y.metin
    assert "kendi icat ettiğim çarpma yöntemi" in d.soyle("nasıl buldun").metin
    assert "kendi icat ettiğim" in d.soyle("nereden biliyorsun").metin
    assert "kez doğru" in d.soyle("emin misin").metin
    assert "bilmiyorum" in d.soyle("1000 bölü 7").metin


def test_correction_finds_corrupted_fact_not_the_method() -> None:
    d = invented_dal()
    f = d.store.fact(REGION, "*", (7, 8))
    assert f is not None
    kn = dict(f.knowledge)
    kn["result"] = 57
    f.knowledge = kn
    d.store.put(f)
    d.soyle("hesap yapmadan cevapla")
    assert "547" in d.soyle("78 çarpı 7").metin  # bozuk olgu yüzünden yanlış
    y = d.soyle("yanlış, 546 olmalı")
    assert "bozuk bir olgudaydı" in y.metin and "7 × 8 = 57" in y.metin
    assert d.store.fact(REGION, "*", (7, 8)).knowledge["result"] == 56  # type: ignore[union-attr]
    assert "546" in d.soyle("78 çarpı 7").metin


def test_unproven_method_is_named_honestly_when_offline() -> None:
    d = Dal()
    d.soyle("kendi yöntemini bul")
    d.soyle("hesap yapmadan cevapla")
    y = d.soyle("9000'den 1 çıkar")
    assert "çıkarma yöntemi var ama henüz yeterince sınanmadı" in y.metin


def test_user_defined_operation_teach_generalize_confirm() -> None:
    d = Dal()
    for t in ("3 # 4 = 15", "2 # 5 = 12", "5 # 6 = 35", "4 # 2 = 12"):
        assert "öğrendim" in d.soyle(t).metin
    y = d.soyle("6 # 3 = 24")
    assert "a + a × b" in y.metin and "Doğru mu?" in y.metin
    assert "kaydettim" in d.soyle("evet").metin
    y = d.soyle("8 # 2 kaç")
    assert "Tahminim" in y.metin and "24" in y.metin
    assert "tahmin" in d.soyle("nasıl buldun").metin
    d.soyle("evet doğru")
    d.soyle("9 # 9 kaç")
    d.soyle("evet")
    y = d.soyle("10 # 3 kaç")
    assert "Tahminim" not in y.metin and "40" in y.metin  # yeterince onaylandı


def test_user_operation_wrong_rule_is_dropped() -> None:
    d = Dal()
    for t in ("1 @ 1 = 2", "2 @ 3 = 5", "4 @ 1 = 5", "3 @ 3 = 6", "5 @ 2 = 7"):
        d.soyle(t)
    assert "Tahminim" in d.soyle("7 @ 9 kaç").metin
    y = d.soyle("hayır, 100 olmalı")
    assert "yanlışmış" in y.metin
    assert "bilmiyorum" in d.soyle("6 @ 6 kaç").metin


def test_unknown_user_operation_asks_and_learns_from_bare_number() -> None:
    d = Dal()
    assert "Kaç eder?" in d.soyle("5 $ 6 kaç").metin
    assert "öğrendim: 5 $ 6 = 11" in d.soyle("11").metin
    assert "11" in d.soyle("5 $ 6").metin


def test_memory_persists_between_sessions(tmp_path) -> None:  # type: ignore[no-untyped-def]
    path = tmp_path / "hafiza.jsonl"
    d = Dal(path)
    d.soyle("123 çarpı 456")
    for t in ("3 # 4 = 15", "2 # 5 = 12"):
        d.soyle(t)
    del d
    d2 = Dal(path)
    y = d2.soyle("123 çarpı 456")
    assert y.cevaplar[0].method is Method.HAFIZA
    assert "15" in d2.soyle("3 # 4 kaç").metin
    assert "#" in d2.soyle("ne yapabiliyorsun").metin


def test_does_not_pretend_to_understand() -> None:
    y = Dal().soyle("bugün hava nasıl")
    assert y.metin.startswith("Bunu anlayamadım")


# ------------------------------------------------------------------ dil modeli
def fake(reply: dict) -> ModelAnlayici:  # type: ignore[type-arg]
    return ModelAnlayici(lambda prompt: json.dumps(reply))


def test_model_intent_is_validated() -> None:
    d = Durum(son_deger=10)
    assert fake({"niyet": "hesap", "islem": "*", "a": 12, "b": 7}).anla("on iki ile yediyi çarpar mısın", d) \
        == Hesap("*", 12, 7)
    assert fake({"niyet": "hesap", "islem": "/", "a": "onceki", "b": 2}).anla("öncekinin 2'de biri", d) \
        == Hesap("/", 10, 2)
    # uydurma sayı: cümlede 13 yok
    assert isinstance(fake({"niyet": "hesap", "islem": "*", "a": 13, "b": 7}).anla("on iki kere yedi", d),
                      Anlamadim)
    # şema dışı alan ve kötü ifade
    assert isinstance(fake({"niyet": "hesap", "islem": "+", "a": 1, "b": 2, "cevap": 3}).anla("1 2", d),
                      Anlamadim)
    assert isinstance(fake({"niyet": "hesap", "ifade": "__import__('os')"}).anla("x", d), Anlamadim)
    assert isinstance(ModelAnlayici(lambda p: "kusura bakma").anla("x", d), Anlamadim)


def test_model_never_answers_dal_does() -> None:
    model = fake({"niyet": "hesap", "islem": "*", "a": 12, "b": 7})
    d = Dal(anlayicilar=[KuralAnlayici(), model])
    y = d.soyle("on iki tane yedili grupta toplam kaç kişi var")  # kurallar bunu anlamaz
    assert y.anlayan == "dil modeli"
    assert y.metin.startswith("(Şöyle anladım: 12 × 7)") and "= 84" in y.metin


def test_ollama_client_against_local_stub() -> None:
    seen: list[dict] = []  # type: ignore[type-arg]

    class H(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append(body)
            out = json.dumps({"response": json.dumps({"niyet": "aciklama"})}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a: object) -> None:
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        an = ModelAnlayici(ollama("deneme", f"http://127.0.0.1:{srv.server_port}"))
        assert an.anla("bunu bana bir anlatsana", Durum()) == Acikla()
        assert seen[0]["model"] == "deneme" and seen[0]["format"] == "json" and not seen[0]["stream"]
    finally:
        srv.shutdown()
    dead = ModelAnlayici(ollama("deneme", "http://127.0.0.1:9", timeout=0.5))
    assert isinstance(dead.anla("x", Durum()), Anlamadim)


def test_kimse_anlamazsa_ilk_dolu_neden_gosterilir() -> None:
    from dal.dil.anlama import Anlamadim, KuralAnlayici

    class Bekci:
        ad = "bekçi"

        def anla(self, metin: str, durum: object) -> Anlamadim:
            return Anlamadim(metin, "gerçek dünya durumu gibi; alanım dışında")

    dal = Dal(None, anlayicilar=[KuralAnlayici(), Bekci()])
    # kurallar neden veremiyor → modelin nedeni
    y = dal.soyle("otobüste 40 yolcu vardı, 12'si indi")
    assert "alanım dışında" in y.metin
    # kuralların özgül nedeni önce gelir
    y = dal.soyle("8 ile 2'yi çarp 5 çıkar")  # bağlaçsız: sıra güvenle çıkmaz ("sonra" ile zincir olur)
    assert "birden çok işlem" in y.metin and "alanım dışında" not in y.metin


def test_cok_buyuk_us_cokertmez_ve_nedenini_soyler() -> None:
    from dal.math.verifier import compute

    assert compute("^", 98765, 4321) is None and compute("^", 9, 999_999_999) is None
    assert compute("^", 10, 308) == 1e308 and compute("^", -2, 3) == -8.0
    y = Dal(None).soyle("98765 üssü 4321 kaç")
    assert "basamaklı" in y.metin and "sınırımı" in y.metin


def test_veda_sohbeti_bitirir() -> None:
    d = Dal()
    assert not d.soyle("merhaba").bitti
    assert d.soyle("görüşürüz").bitti
