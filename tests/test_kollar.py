"""Kollar: tek akıl, aynı anda birçok iş; bekleyen kol yer kaplamaz, uyuyan kol olayla uyanır."""

from __future__ import annotations

import asyncio
import time

from dal.core.kollar import Beyin


def _uyu(sn: float) -> str:
    time.sleep(sn)
    return "tamam"


def test_bekleyen_kol_dusunen_yerini_kaplamaz() -> None:
    beyin = Beyin(dusunen=1, surec=False)

    async def bekleyen(ad: str) -> str:
        return await beyin.bekle(ad, "dış iş", asyncio.sleep(0.4, "geldi"))

    async def dusunen(ad: str) -> str:
        return await beyin.dusun(ad, _uyu, 0.4)

    t = time.perf_counter()
    k = beyin.yurut({"a": bekleyen, "b": dusunen})
    assert time.perf_counter() - t < 0.75  # sırayla olsaydı 0.8 sn
    assert k["a"].sonuc == "geldi" and k["b"].sonuc == "tamam"
    assert k["a"].dusunme == 0 and k["a"].bekleme >= 0.35 and k["b"].dusunme >= 0.35


def test_uyuyan_kol_olayla_uyanir_ve_kilitlenme_olmaz() -> None:
    beyin = Beyin(dusunen=1, surec=False)
    kutu: list[str] = []

    async def bekleyen(ad: str) -> str:
        while "parça" not in kutu:
            await beyin.olay_bekle(ad, "yeni_parca")
        return "parçayla çözdüm"

    async def bulan(ad: str) -> None:
        await beyin.dusun(ad, _uyu, 0.1)
        await beyin.yaz(lambda: kutu.append("parça"))
        beyin.olay("yeni_parca")

    async def umutsuz(ad: str) -> None:
        await beyin.olay_bekle(ad, "hiç_gelmeyecek")

    k = beyin.yurut({"a": bekleyen, "b": bulan, "c": umutsuz})
    assert k["a"].hal == "bitti" and k["a"].uyanma == 1
    assert k["c"].hal == "vazgeçti" and "tetikleyecek kol kalmadı" in k["c"].not_


def test_kod_gorevleri_kollarla_sirasiz_da_cozulur() -> None:
    """Birleşik görevler parçalarından önce verilse de: kollar parçayı bekler, bulununca uyanır."""
    from dal.core.birikim import Birikim
    from dal.kod.diller import python
    from dal.kod.gorev import BIRIKIM_GOREVLERI, GOREVLER
    from dal.kod.kesif import kesfet
    from dal.kod.kollu import kollu_coz

    dil = python()
    gorev = {g.ad: g for g in (*GOREVLER, *BIRIKIM_GOREVLERI)}
    sira = [gorev[a] for a in ("toplamin_karesi", "kare", "liste_toplami")]
    beyin, k = kollu_coz(sira, dil, kesfet(dil).anlamlar, Birikim(), dusunen=2, surec=False)
    assert all(x.sonuc is not None and x.sonuc.dogrulandi for x in k.values()), beyin.ozet()
    assert k["toplamin_karesi"].sonuc.kullanilan_parcalar == ["kare", "liste_toplami"]


def test_akilli_beyin_cekirdegi_en_yuksek_puanliya_verir_ve_nedenini_yazar() -> None:
    puan = {"kapici": 99.0, "a": 1.0, "b": 9.0, "c": 5.0}
    beyin = Beyin(dusunen=1, surec=False, oncelik=lambda k: (puan[k], f"puan {puan[k]}"), yaslanma=0.0)
    sira: list[str] = []

    async def kol(ad: str) -> None:
        await beyin.dusun(ad, _uyu, 0.01)
        sira.append(ad)

    async def kapici(ad: str) -> None:  # ilk çekirdeği tutar; ötekiler sırada birikir
        await beyin.dusun(ad, _uyu, 0.15)

    beyin.yurut({"kapici": kapici, "a": kol, "b": kol, "c": kol})
    assert sira == ["b", "c", "a"]
    assert any(k.kol == "b" and "puan 9.0" in k.neden for k in beyin.kararlar)


def test_kosullu_uyku_ise_yaramayan_olayla_uyanmaz() -> None:
    beyin = Beyin(dusunen=1, surec=False)

    async def bekleyen(ad: str) -> object:
        return await beyin.olay_bekle(ad, "yeni_parca", lambda p: p == "işe yarar")

    async def ureten(ad: str) -> None:
        await beyin.dusun(ad, _uyu, 0.05)
        assert beyin.olay("yeni_parca", "ilgisiz") == 0
        await beyin.dusun(ad, _uyu, 0.05)
        assert beyin.olay("yeni_parca", "işe yarar") == 1

    k = beyin.yurut({"a": bekleyen, "b": ureten})
    assert k["a"].sonuc == "işe yarar" and k["a"].uyanma == 1
