

def test_binlik_sayi_ardindan_liste_virgulu() -> None:
    # Eskiden "8.131.057, 15" → 8131, 57, 15 okunuyordu: yanlış sayıyla hesap demek.
    from dal.dil.anlama import tokenize

    def sayilar(s: str) -> list[object]:
        return [t.value for t in tokenize(s) if t.kind == "num"]

    assert sayilar("şunları çarp: 8.131.057, 15") == [8131057, 15]
    assert sayilar("1.000,5 artı 2") == [1000.5, 2]
    assert sayilar("1.000, 2.000") == [1000, 2000]
    assert sayilar("8.131.057,25 artı 1") == [8131057.25, 1]


def test_kurallar_hicbir_veride_yanlis_yapmaz() -> None:
    """Kuralların sözü: emin değilse "anlamadım" der, asla yanlış anlamaz.

    Yalnızca geliştirme setinde değil, üretilmiş verinin TAMAMINDA ve iki elle yazılmış sette sınanır.
    (Bu sınama yokken çok adımlı cümleler sessizce yanlış hesaplanıyordu: "6 ile 7'yi çarpıp 8 ekle"
    → 6*7*8; "Maç 3-1 bitti" → çıkarma.)
    """
    from pathlib import Path

    from dal.dil.anlama import Durum, KuralAnlayici
    from dal.dil.degerlendir import oku
    from dal.dil.sema import _SENTINEL, kanonik, niyet_json
    from dal.dil.uretec import uret

    k = KuralAnlayici()
    egitim, gelistirme = uret(20_000, 0)
    kok = Path(__file__).resolve().parents[1] / "veri" / "degerlendirme"
    setler = {"eğitim": egitim, "geliştirme": gelistirme,
              "el1": oku(kok / "el_yazisi.jsonl"), "el2": oku(kok / "el_yazisi_2.jsonl")}
    for ad, rows in setler.items():
        yanlis = []
        for r in rows:
            got = niyet_json(k.anla(r["metin"], Durum(son_deger=_SENTINEL)), onceki=_SENTINEL)
            hedef = kanonik(r["hedef"], _SENTINEL)
            if got != hedef and got.get("niyet") != "bilinmiyor":
                yanlis.append((r["metin"], hedef, got))
        assert not yanlis, f"{ad}: kurallar {len(yanlis)} cümlede yanlış anladı, ör. {yanlis[:3]}"


def test_coklu_islem_ve_onay_sorusu() -> None:
    from dal.dil.anlama import Anlamadim, Durum, Guven, Hesap, Kip, KuralAnlayici

    k = KuralAnlayici()
    for m in ("6 ile 7'yi çarpıp 8 ekle", "9 ile 1'in toplamını 2 ile çarp", "Maç 3-1 bitti"):
        assert isinstance(k.anla(m, Durum()), Anlamadim), m
    # binlik sayının kesmesiz eki artık kaybolmuyor; soru düşürülmüyor
    kip = k.anla("hesap yapmadan cevapla: 7.751.309dan on çıkar", Durum())
    assert isinstance(kip, Kip) and kip.sonra == Hesap("-", 7751309, 10)
    g = k.anla("7 çarpı 8 57 eder değil mi", Durum())
    assert isinstance(g, Guven) and g.soru == Hesap("*", 7, 8)
    assert isinstance(k.anla("3, 4 ve 5'i topla", Durum()), Hesap)  # tek fiil, çok sayı: zincir doğru
