from __future__ import annotations

import random

from dal.dil.ozet import KARAKTER_SINIRI, SATIR_SINIRI, sinirla
from dal.dil.sohbet import Dal


def test_satir_ici_tekrar_ve_benzer_satirlar() -> None:
    assert sinirla("ha " * 40).metin.strip() == "ha ha … (40 kez)"
    m = sinirla("\n".join(f"• {i} + 5 = {i + 5}: hesapladım." for i in range(10, 400, 5))).metin
    assert m.splitlines() == ["• 10 + 5 = 15: hesapladım.", "… (76 benzer satır) …", "• 395 + 5 = 400: hesapladım."]
    kisa = "12 + 7 = 19  (hesapladım)"
    assert sinirla(kisa).metin == kisa and not sinirla(kisa).kisaldi


def test_butce_her_durumda_tutulur_ve_soylenir() -> None:
    uzun = "\n".join(f"satır {i}: " + " ".join(f"sözcük{j}" for j in range(i % 7 + 3)) for i in range(200))
    s = sinirla(uzun)
    assert s.kisaldi and len(s.metin.splitlines()) <= SATIR_SINIRI and "tamamını göster" in s.metin
    s = sinirla(" ".join(f"k{i}" for i in range(2000)))
    assert s.kisaldi and len(s.metin) <= KARAKTER_SINIRI + 80


def test_dal_hicbir_girdide_destan_yazmaz() -> None:
    """Rastgele uzun ve tuhaf girdiler: her cevap bütçe içinde; kısaltılan tam hâli geri verilebilir."""
    rng = random.Random(0)
    d = Dal(None)
    for _ in range(25):
        n = rng.randint(30, 200)
        op = rng.choice(["+", "*", "-"])
        terimler = [str(rng.choice([2, 3, 5, 7, 11, 55])) for _ in range(n if op != "*" else min(n, 40))]
        for metin in (op.join(terimler), " ".join(["ha"] * n), "nasıl buldun", "emin misin"):
            y = d.soyle(metin)
            assert len(y.metin) <= KARAKTER_SINIRI + 120 and len(y.metin.splitlines()) <= SATIR_SINIRI, metin[:40]
    d.soyle("+".join(["5"] * 150))
    assert len(d.soyle("tamamını göster").metin) > 600  # tam hâli saklandı


def test_olagan_cumleler_hic_kisaltilmaz() -> None:
    from dal.dil.uretec import uret

    d = Dal(None)
    egitim, _ = uret(400, 3)
    for r in egitim:
        d.soyle(r["metin"])
        assert not d.son_tam, r["metin"]
