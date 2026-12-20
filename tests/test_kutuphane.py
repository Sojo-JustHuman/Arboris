"""Birikim: çözülen görevler parça olur; sonraki görevler onlarla daha az denemede çözülür."""

from __future__ import annotations

from dal.core.birikim import Birikim
from dal.kod.cozucu import coz
from dal.kod.diller import python
from dal.kod.gorev import BIRIKIM_GOREVLERI, GOREVLER
from dal.kod.kesif import kesfet


def test_parcalar_sonraki_gorevi_kolaylastirir() -> None:
    dil = python()
    anlam = kesfet(dil).anlamlar
    gorev = {g.ad: g for g in (*GOREVLER, *BIRIKIM_GOREVLERI)}
    kp = Birikim()
    for ad in ("kare", "eleman_sayisi", "liste_toplami", "cift_mi", "cift_sayisi"):
        assert coz(gorev[ad], dil, anlam, birikim=kp).dogrulandi
    assert set(kp.alan_parcalari("kod")) == {
        "kare",
        "eleman_sayisi",
        "liste_toplami",
        "cift_mi",
        "cift_sayisi",
    }

    # parçasız: bilinen biçimlere sığmaz, ancak genel aramayla ve çok daha fazla denemeyle bulunur
    parcasiz = coz(gorev["ortalama"], dil, anlam)
    assert parcasiz.aile == "genel arama" and parcasiz.deneme > 50_000
    # parçalarla: kısa program, gerçek Python'da doğrulanmış; parçalar kodun başında kendi fonksiyonları
    c = coz(gorev["ortalama"], dil, anlam, birikim=kp)
    assert c.dogrulandi and c.deneme < 1000
    assert c.kullanilan_parcalar == ["liste_toplami", "eleman_sayisi"]
    assert "def liste_toplami(x):" in c.kod and "return (liste_toplami(x) // eleman_sayisi(x))" in c.kod
    assert "Kullandığım parçalar" in c.aciklama

    # en basit birleşim önce: rastlantıyla uyan programlar değil, gerçek parçalar
    c = coz(gorev["cift_sayisi_cift_mi"], dil, anlam, birikim=kp)
    assert c.dogrulandi and c.kullanilan_parcalar == ["cift_mi", "cift_sayisi"] and c.deneme < 200
    assert kp.bul("kod", "liste_toplami").kullanim >= 1  # type: ignore[union-attr]


def test_cekirdek_alani_tanimaz_baska_bir_alanda_da_isler(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """Birikim çekirdeği kodu bilmez: metin dönüştüren uydurma bir alan da aynı mekanizmayla güçlenir;
    parçalar depoda kalıcıdır, kullanıldıkça kanıt kazanır."""
    from dal.core.birikim import CAGRI, Islem, Parca
    from dal.core.store import BranchStore

    def calistir(e, x, parcalar):  # type: ignore[no-untyped-def]
        if e == ("ad", "s"):
            return x
        if e[0] == CAGRI:
            ic = calistir(e[2], x, parcalar)
            return {"ters": lambda v: v[::-1], "buyut": str.upper, "ilk": lambda v: v[:1]}[e[1]](ic)
        if e[0] == "birlestir":
            return calistir(e[1], x, parcalar) + calistir(e[2], x, parcalar)
        raise ValueError(e)

    yol = tmp_path / "h.jsonl"
    with BranchStore(yol) as store:
        b = Birikim(store)
        for ad in ("ters", "buyut", "ilk"):
            b.ekle(Parca("metin", ad, ("s",), [ad], ("metin",), "metin", kaynak=ad))
        ornekler = [("abc", "CBAabc"), ("xy", "YXxy")]
        sec = b.sec("metin", ("metin",), "metin")
        bulunan = None
        for n, e in enumerate(
            Birikim.adaylar(
                sec,
                {"metin": [("ad", "s")]},
                [Islem("birlestir", ("metin", "metin"), "metin")],
                "metin",
                cagri=lambda p, a: (CAGRI, p.ad, *a),
                birlestir=lambda op, a, c: (op.ad, a, c),
            ),
            1,
        ):
            if all(calistir(e, x, None) == y for x, y in ornekler):
                bulunan = (n, e)
                break
        assert bulunan is not None and bulunan[1] == (
            "birlestir",
            (CAGRI, "buyut", (CAGRI, "ters", ("ad", "s"))),
            ("ad", "s"),
        )
        b.ise_yaradi("metin", ["buyut", "ters"], "metin->metin")
    # kalıcı: yeniden açılınca parçalar ve kanıtları yerinde; işe yarayan önce sıralanır
    with BranchStore(yol) as store:
        b2 = Birikim(store)
        assert set(b2.alan_parcalari("metin")) == {"ters", "buyut", "ilk"}
        assert b2.bul("metin", "buyut").kullanim == 1  # type: ignore[union-attr]
        assert [p.ad for p in b2.sec("metin", ("metin",), "metin")][:2] in (
            ["buyut", "ters"],
            ["ters", "buyut"],
        )
