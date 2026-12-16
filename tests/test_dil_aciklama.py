from __future__ import annotations

import re

from dal.dil.aciklama import AYRINTILI, KISA, ORTA
from dal.dil.anlama import Anlamadim, Durum, KuralAnlayici
from dal.dil.sohbet import Dal


def _plan(d: Dal, metin: str) -> tuple[str, list[str], str]:
    y = d.soyle(metin)
    assert y.plan is not None
    return y.plan.uzunluk, y.plan.adimlar, y.metin


def test_basit_sonuc_kisa_kalir() -> None:
    u, adim, metin = _plan(Dal(None), "12 artı 7 kaç")
    assert u == KISA and adim == ["12 + 7 = 19"] and "Ayrıntı" not in metin


def test_cok_adimli_ifade_adimlari_ve_ters_denetim() -> None:
    u, adim, metin = _plan(Dal(None), "(3+4)*5 kaç")
    assert u == ORTA and "3 + 4 = 7" in adim and "7 × 5 = 35" in adim
    assert "tersinden denetim: 35 ÷ 5 = 7" in adim and "Ayrıntı:" in metin


def test_kesirli_ve_tanimsiz_sonuc() -> None:
    d = Dal(None)
    u, adim, _ = _plan(d, "1000 bölü 7")
    assert u == ORTA and any("yuvarlandı" in a for a in adim)
    y = d.soyle("10 bölü 0")
    assert y.plan.uzunluk == ORTA and y.plan.sonraki and "İstersen:" in y.metin


def test_anlamadim_neden_ve_yol_soyler() -> None:
    y = Dal(None).soyle("otobüste 40 yolcu vardı 12si indi")
    assert y.plan.sonraki and "40 artı 12 kaç?" in y.plan.sonraki


def test_anlamadim_genisletir_ve_tercih_kalici() -> None:
    d = Dal(None)
    d.soyle("47 çarpı 36 kaç")
    u, adim, _ = _plan(d, "nasıl yani")
    assert u == AYRINTILI and "tersinden denetim: 1.692 ÷ 36 = 47" in adim
    d.soyle("bundan sonra hep kısa yaz")
    assert d.uzunluk_tercihi == KISA
    assert _plan(d, "1000 bölü 7")[0] == KISA  # tercih yükseltmeyi bastırır
    assert _plan(d, "12 artı 9 ayrıntılı anlat")[0] == AYRINTILI  # açık istek tercihin önünde


def test_kisaca_istegi() -> None:
    assert _plan(Dal(None), "kısaca 1000 bölü 3")[0] == KISA


def test_plan_icerige_ve_soz_girdisine_girer() -> None:
    from dal.onegitim.soz import icerik_metni

    d = Dal(None)
    d.soyle("(3+4)*5 kaç")
    ac = d.son_icerik["aciklama"]
    assert ac["uzunluk"] == ORTA and "çok adımlı ifade" in ac["nedenler"]
    assert "uzunluk orta" in icerik_metni(d.son_icerik) and "adımlar: 3 + 4 = 7" in icerik_metni(d.son_icerik)


def test_oneriler_dalin_gercekten_yapabildigi_seyler() -> None:
    """Yapıcı olumsuz cevap uydurma olmasın: önerilen her örnek cümleyi Dal gerçekten anlamalı."""
    k = KuralAnlayici()
    d = Dal(None)
    oneriler = []
    for metin in ("otobüste 40 yolcu vardı 12si indi", "8 ile 2'yi çarp 5 çıkar", "10 bölü 0",
                  "hesap yapma", "345 çarpı 678"):
        y = d.soyle(metin)
        if y.plan.sonraki:
            oneriler.append(y.plan.sonraki)
    ornekler = [m for o in oneriler for m in re.findall(r"“([^”]+)”", o)]
    assert len(ornekler) >= 4
    for o in ornekler:
        if o.startswith("bunun"):
            continue
        n = k.anla(o, Durum(son_deger=10))
        assert not isinstance(n, Anlamadim), o


def test_uzun_ifade_destan_yazmaz_yapiyi_ozetler() -> None:
    from dal.onegitim.soz import icerik_metni

    d = Dal(None)
    uzun = "5+5+55+" + "+".join(["5"] * 155)
    y = d.soyle(uzun)
    assert "= 840" in y.metin and "(158 terim)" in y.metin
    assert y.plan.adimlar[0] == "158 terimli toplam: 157 tane 5, 1 tane 55"
    assert "gruplayarak denetim: 157 × 5 = 785, 785 + 55 = 840" in y.plan.adimlar
    assert len(y.metin) < 400 and len(icerik_metni(d.son_icerik)) < 600  # destan yok
    # gruplamanın kısaltmadığı yerde ilk ve son adımlar
    y = d.soyle("1+2+3+4+5+6+7+8+9+10 kaç")
    assert any("adım daha" in a for a in y.plan.adimlar) and "45 + 10 = 55" in y.plan.adimlar


def test_uzun_hesabin_aciklamasi_ayni_cumleyi_tekrarlamaz() -> None:
    d = Dal(None)
    d.soyle("5+5+55+" + "+".join(["5"] * 155))
    m = d.soyle("nasıl buldun").metin
    assert m.startswith("Bu 157 adımlı bir hesaptı.") and "gruplayarak denetim" in m
    assert m.count("•") <= 3 and len(m) < 900


def test_yuvarlanmayan_sonuca_yuvarlandi_denmez() -> None:
    d = Dal(None)
    _, adim, _ = _plan(d, "7 bölü 2")
    assert not any("yuvarlandı" in a for a in adim)
    _, adim, metin = _plan(d, "2 üssü -1")
    assert not any("yuvarlandı" in a for a in adim) and "2/-1" not in metin
    _, adim, _ = _plan(d, "3 üssü -1")
    assert any("yuvarlandı; kesir olarak 1/3" in a for a in adim)
    _, adim, _ = _plan(d, "1000 bölü 7")
    assert any("kesir olarak 1.000/7" in a for a in adim)
