import pytest

from dal.arb import agac as A
from dal.arb.calistirici import HazirProgram, calistir, hazirla
from dal.arb.degerler import BELIRSIZ, goster, yakin
from dal.arb.hata import DilHatasi


def test_yazilanlar_ekrana_gitmeden_yakalanir(capsys):
    assert calistir('yaz 1\nyaz "iki"\nyaz [doğru, "a"]') == ["1", "iki", '[doğru, "a"]']
    assert capsys.readouterr().out == ""


def test_yazilanlar_istenen_yere_gider():
    gelen = []
    assert calistir("yaz 1\nyaz 2", yaz=gelen.append) == []
    assert gelen == ["1", "2"]


def test_bir_kez_hazirlanan_program_tekrar_calisir():
    program = hazirla("yaz 1 + 2")
    assert program.calistir() == ["3"] == program.calistir()


def test_hazirlanan_program_agaci_yeniden_okumaz():
    program = hazirla("yaz 1")
    agac = A.Program([], [A.Yaz(A.Sabit("tam", 1))])
    hazir = HazirProgram(agac)
    agac.komutlar[0].ifade.deger = 2
    assert hazir.calistir() == program.calistir() == ["1"]


def test_iki_dil_ayni_cikti():
    assert (calistir("yaz doğru\nyaz boş\nyaz belirsiz\nyaz belirsiz_mi(yanlış)")
            == calistir("print true\nprint none\nprint unknown\nprint is_unknown(false)")
            == ["doğru", "boş", "belirsiz", "yanlış"])


def test_hatadan_once_yazilanlar_hatayla_gelir():
    with pytest.raises(DilHatasi) as bilgi:
        calistir('yaz 1\nyaz 2\nyaz 1 + "a"')
    assert bilgi.value.cikti == ["1", "2"]
    assert all(v not in (None, "") for v in bilgi.value.alanlar().values())


def test_henuz_yapilmayan_parca_program_baslamadan_soylenir():
    class Bilinmeyen(A.Dugum):
        pass

    with pytest.raises(DilHatasi) as bilgi:
        HazirProgram(A.Program([], [A.Yaz(A.Sabit("tam", 1)), Bilinmeyen(satir=2)]))
    assert bilgi.value.tur == "eksik" and bilgi.value.satir == 2


def test_izin_isteyen_program_baslamaz():
    with pytest.raises(DilHatasi):
        calistir("izin: dosya\nyaz 1")


@pytest.mark.parametrize("ifade", [
    '5 + "a"', '"a" - belirsiz', "doğru + 1", "boş + belirsiz", '-"a"', "-doğru",
    "belirsiz_mi()", "yakın(1)", 'yakın("a", 1)',
])
def test_yanlis_tur_ve_girdi_sayisi(ifade):
    with pytest.raises(DilHatasi):
        calistir("yaz " + ifade)


def test_sigmayan_ondalik_toplam_hata_verir():
    buyuk = "1" + "0" * 308 + ".0"
    for ifade in (f"{buyuk} + {buyuk}", "1" + "0" * 400 + " + 1.5"):
        with pytest.raises(DilHatasi):
            calistir("yaz " + ifade)


def test_yakin_payi():
    assert yakin(0.1 + 0.2, 0.3) and yakin(0.0, 1e-13) and yakin(1e9, 1e9 + 1)
    assert not yakin(1.0, 1.001) and not yakin(0.0, 1e-11)
    assert yakin(10 ** 400, 10 ** 400 + 1) and not yakin(10 ** 400, 2 * 10 ** 400)


def test_belirsiz_sessizce_dogru_ya_da_yanlis_sayilmaz():
    with pytest.raises(TypeError):
        bool(BELIRSIZ)
    assert goster([BELIRSIZ, None, False, -0.0, 2.0]) == "[belirsiz, boş, yanlış, 0, 2]"


def test_cok_buyuk_tam_sayi_yazilir():
    assert calistir("yaz 1" + "0" * 5000 + " + 1") == ["1" + "0" * 4999 + "1"]
