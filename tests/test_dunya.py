"""Alandan bağımsız doğrulayıcı (simülasyon kapısının 3. koşulu).

Aritmetik yalnızca dünyalardan biri: uydurma dünyalar da aynı hattan, aynı icat makinesinden
ve aynı bekçiden geçer.
"""

from __future__ import annotations

import random
import re

import pytest

from dal import BranchStore
from dal.core.evidence import Outcome
from dal.dunya import Dunya, DunyaDogrulayici, Islem, aritmetik, kur
from dal.interfaces import Method, Question, Verifier
from dal.math import REGION, MathVerifier, seed_arithmetic
from dal.math.verifier import OPS
from dal.onegitim.soz import soz_bekcisi
from dal.pipeline import Pipeline, PipelineConfig, TableRouter


def _mod_ters(a: int, b: int) -> int:
    return a * pow(b, -1, 7) % 7


def yedili_saat() -> Dunya:
    """Uydurma bir dünya: 7 saatlik kadran. Bölme yalnızca sıfır dışında tanımlı; tek girdili işlem var."""
    return Dunya("yedili saat", "simulasyon/saat", {
        "⊕": Islem("⊕", lambda a, b: (a + b) % 7),
        "⊘": Islem("⊘", _mod_ters, tanimli="b != 0", sinir_mesaji="sıfıra bölünmez"),
        "geri": Islem("geri", lambda a: (-a) % 7, derece=1),
    }, ornek=lambda op, r: tuple(r.randint(0, 6) for _ in range(1 if op == "geri" else 2)),
        iddia_deseni=re.compile(r"\d\s*[⊕⊘]\s*\d\s*=\s*\d"))


def test_dogrulayici_sozlesmeye_uyar() -> None:
    assert isinstance(DunyaDogrulayici(yedili_saat()), Verifier)
    assert isinstance(DunyaDogrulayici(aritmetik()), Verifier)


def test_aritmetik_dunyasi_mathverifier_ile_birebir_ayni() -> None:
    eski, yeni = MathVerifier(), aritmetik().dogrulayici()
    rng = random.Random(0)
    sorular = [Question(REGION, op, (rng.choice([0, 1, -3, 7, 2.5, 1e6, -0.5]), rng.choice([0, 1, -2, 3, 0.5, 400])))
               for op in OPS for _ in range(60)]
    sorular += [Question(REGION, "/", (5, 0)), Question(REGION, "^", (0, -1)), Question(REGION, "^", (9, 999999))]
    for q in sorular:
        a, b = eski.run(q).value, yeni.run(q).value
        assert a == b or (a is not None and b is not None and abs(a - b) <= 1e-12 * max(1, abs(a))), q
        assert eski.compare(a, b, q).outcome is yeni.compare(a, b, q).outcome is Outcome.KESIN
    assert yeni.compare(100, 101, sorular[0]).outcome is Outcome.YAKLASIK  # aritmetiğin kendi eşitliği


def test_aritmetik_hatti_dunyadan_kurulunca_ayni_cevaplari_verir() -> None:
    store = BranchStore()
    seed_arithmetic(store)
    eski = Pipeline(store, MathVerifier(), TableRouter(dict.fromkeys(OPS, REGION)), cfg=PipelineConfig(cool_every=0))
    yeni = kur(aritmetik()).hat
    for metin in [("+", (12, 7)), ("/", (5, 0)), ("*", (8, 0)), ("^", (2, 10)), ("+", (12, 7)), ("-", (3, 3))]:
        a, b = eski.solve(Question("", *metin)), yeni.solve(Question("", *metin))
        assert (a.value, a.method) == (b.value, b.method), metin


def test_uydurma_dunya_ayni_hattan_gecer() -> None:
    k = kur(yedili_saat())
    hat, dog = k.hat, k.dogrulayici
    assert k.tohum_sayisi == 1  # bölmenin tanım sınırı bir sınır dalı oldu
    ilk = hat.solve(Question("", "⊕", (5, 4)))
    assert ilk.value == 2 and ilk.method is Method.CALISTIRMA
    ikinci = hat.solve(Question("", "⊕", (5, 4)))
    assert ikinci.value == 2 and ikinci.method is Method.HAFIZA  # dünyanın olgusu hafızaya yazıldı
    calisma = dog.runs
    sinir = hat.solve(Question("", "⊘", (3, 0)))
    assert sinir.value is None and sinir.method is Method.SINIR and dog.runs == calisma  # hesaplamadan
    assert hat.solve(Question("", "⊘", (3, 5))).value == 2  # 2·5 = 10 ≡ 3 (mod 7)
    assert hat.solve(Question("", "geri", (3,))).value == 4  # tek girdili işlem


def test_sayi_olmayan_dunya() -> None:
    """Değerler sayı olmak zorunda değil: sözcüklerle çalışan bir dünya."""
    d = Dunya("sözcük", "simulasyon/sozcuk", {
        "ekle": Islem("ekle", lambda a, b: a + b),
        "ters": Islem("ters", lambda a: a[::-1], derece=1),
    })
    hat = kur(d).hat
    assert hat.solve(Question("", "ekle", ("dal", "lar"))).value == "dallar"
    assert hat.solve(Question("", "ters", ("kayak",))).method is Method.CALISTIRMA
    assert hat.solve(Question("", "ters", ("kayak",))).method is Method.HAFIZA


def test_hatali_kural_ve_yanlis_girdi() -> None:
    d = Dunya("kırık", "simulasyon/kirik", {"böl": Islem("böl", lambda a, b: a // b)})
    dog = d.dogrulayici()
    assert dog.run(Question(d.bolge, "böl", (4, 0))).value is None  # kural hata verdi → tanımsız
    with pytest.raises(ValueError):
        dog.run(Question(d.bolge, "böl", (4,)))
    with pytest.raises(ValueError):
        dog.run(Question(d.bolge, "yok", (1, 2)))
    with pytest.raises(ValueError):
        Islem("x", lambda a: a, tanimli="a ==")  # bozuk sınır dünya kurulurken yakalanır


def test_icat_makinesi_uydurma_dunyada_calisir() -> None:
    """Yedilik dünyada toplama: icat makinesi elde kuralını 7 tabanında kendisi bulur."""
    from dal.invent import invent

    yedilik = Dunya("yedilik", "simulasyon/yedilik", {
        "+": Islem("+", lambda a, b: a + b),
        "-": Islem("-", lambda a, b: a - b),
        "*": Islem("*", lambda a, b: a * b),
    }, taban=7)
    hat = kur(yedilik).hat
    for a in range(-6, 7):
        for b in range(-6, 7):
            hat.solve(Question("", "+", (a, b)))
    rep = invent(hat, "+", region=yedilik.bolge, base=7, probe=lambda op, r: yedilik.ornek_uret(op, r),
                 backend="python", deadline_s=60)
    assert "+" in rep.programs and rep.rounds[0][0].program is not None
    # program aday doğar: diğer yöntemler gibi denemelerle (doğrulayıcıya karşı) güven kazanır
    rng = random.Random(1)
    for _ in range(40):
        hat.solve(Question("", "+", yedilik.ornek_uret("+", rng)))
    hat.cfg = PipelineConfig(cool_every=0, allow_compute=False)  # artık hesap yok: yalnızca dallar
    for a, b in [(1234, 5678), (342, 6), (98765, 4321)]:
        cevap = hat.solve(Question("", "+", (a, b)))
        assert cevap.value == a + b and cevap.method is Method.YONTEM, (a, b, cevap.trace[-1])


def test_bekci_dunyanin_iddia_desenini_kullanir() -> None:
    d = yedili_saat()
    assert d.iddia_deseni is not None
    girdi = ["5 ⊕ 4 kaç", "5 ⊕ 4 = 2"]
    assert soz_bekcisi("Sonuç: 5 ⊕ 4 = 2.", girdi, dayanak=girdi[1:], iddia_desenleri=[d.iddia_deseni]) is None
    neden = soz_bekcisi("Ayrıca 6 ⊕ 6 = 5 olur.", girdi, dayanak=girdi[1:], iddia_desenleri=[d.iddia_deseni])
    assert neden is not None and "yapılmamış" in neden


def test_dusunen_katman_dallari_yalnizca_okur() -> None:
    """Mimari ilke: Dal dallarını görür ama değiştiremez. Görünümde yazma yolu yoktur; dönen dallar kopyadır."""
    from dal.core.gorunum import SaltOkunur

    k = kur(yedili_saat())
    k.hat.solve(Question("", "⊕", (5, 4)))
    okur = SaltOkunur(k.hat.store)
    for yazma in ("ensure", "put", "link", "remove", "update"):
        assert not hasattr(okur, yazma), yazma
    olgu = okur.fact("simulasyon/saat", "⊕", (5, 4))
    assert olgu is not None and olgu.knowledge["result"] == 2
    olgu.knowledge["result"] = 3  # kopyayı değiştirmek depoya geçmez
    assert k.hat.store.fact("simulasyon/saat", "⊕", (5, 4)).knowledge["result"] == 2


def test_yakin_parca_davranisla_bulunur() -> None:
    """Standart toplamanın örneklerinde eldesiz toplayıcı, elde dışındaki basamakları doğru bulur: yakındır."""
    from dal.invent.dsl import LibFn
    from dal.invent.search import Example, table_from, yakin_parcalar

    tablo = table_from(lambda op, x, y: {"+": x + y, "-": x - y, "*": x * y}[op], 10)
    eldesiz = LibFn("e", "f1", ("X", "Y"), ["zip", "+", ["X"], ["Y"]], "+")
    alakasiz = LibFn("a", "f2", ("X", "Y"), ["zip", "*", ["X"], ["Y"]], "*")
    ornekler = [Example(a, b, a + b) for a, b in [(1234, 4321), (5012, 3041), (707, 191), (6000, 3999)]]
    yakin = yakin_parcalar(ornekler, tablo, {"e": eldesiz, "a": alakasiz}, base=10)
    assert yakin[0][1].fid == "e" and yakin[0][0] > 0.9
