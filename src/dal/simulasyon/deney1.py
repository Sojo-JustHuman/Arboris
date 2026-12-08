"""Simülasyon deneyi 1: öğrenmeyi öğrenme.

Soru: Dal, art arda gelen dünyalarda her yeni dünyayı öncekilerden daha az denemeyle öğreniyor mu?

Düzen (sonuçlar görülmeden yazıldı):

* Dokuz dünya: üç tür (standart, eldesiz, basamak basamak en büyük/en küçük) × üç taban. Her
  dünyada Dal'ın öğrenmesi gereken iki işlem var ("+" ve "*"); Dal kuralları bilmez, yalnızca tek
  basamaklı olguları ve doğrulayıcının büyük sayılardaki cevaplarını görür, programı icat eder.
* Dünyalar birkaç rastgele sırayla gezilir (sıranın etkisini ayırmak için).
* İki koşul:
    - **ortak:** bütün dünyalar tek bir kütüphaneyi paylaşır; bir dünyada icat edilen parçalar
      sonrakilerde kullanılabilir.
    - **ayrı (kontrol):** her dünya sıfırdan başlar; hiç dünya görmemiş bir Dal.
* Ölçüler: denenen aday program sayısı (asıl ölçü; makineden bağımsız), doğrulayıcı çağrısı,
  süre, ve bulunan programların hiç görülmemiş 100 büyük soruda doğruluğu.

Önceden konan ölçütler:

* **H1 (aktarım):** ortak koşulda 2.–9. dünyaların toplam denemesi, ayrı koşulun en çok yarısı.
* **H2 (farklı kurala aktarım, asıl iddia):** ortak koşulda, türü ilk kez görülen dünyalar da
  (yani daha önce aynı kuralı hiç görmemişken) ayrı koşuldan daha ucuza öğrenilir.
* **H3 (doğruluk):** iki koşulda da bulunan programlar görülmemiş sorularda %100 doğrudur.

Bu deney yapı taşı aktarımını sınar (bir dünyada icat edilen parçanın başka dünyada kullanılması).
Arama stratejisinin kendisinin öğrenilmesi bu deneyin kapsamı dışında.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.store, dunya, interfaces, invent, invent.search, simulasyon.dunyalar
    Kullananlar: simulasyon.__main__
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from dal.core.store import BranchStore
from dal.dunya import Dunya, kur
from dal.interfaces import Question
from dal.invent import invent, library
from dal.invent.search import run_on, table_from
from dal.simulasyon.dunyalar import dunya

DUNYALAR = (("standart", 5), ("standart", 9), ("standart", 12),
            ("tasimasiz", 6), ("tasimasiz", 8), ("tasimasiz", 11),
            ("maks", 4), ("maks", 7), ("maks", 13))
ISLEMLER = "+*"
ORTAK_KUTUPHANE = "simulasyon/ortak-kutuphane"


@dataclass
class Olcum:
    sira: int  # sıra tohumu
    kosul: str  # "ortak" ya da "ayri"
    konum: int  # dünyanın bu sıradaki yeri (1'den)
    dunya: str
    tur: str
    tur_ilk: bool  # bu tür bu sırada ilk kez mi görülüyor
    deneme: int = 0
    dogrulayici: int = 0
    saniye: float = 0.0
    bulunan: list[str] = field(default_factory=list)
    dogruluk: dict[str, float] = field(default_factory=dict)
    kutuphane: int = 0  # deneyden sonra kütüphanedeki parça sayısı


def _olgular(hat: Any, d: Dunya) -> None:
    """Tek basamaklı olgular: Dal'ın dünyadan bildiği tek şey (hafızaya yazılır)."""
    t = d.taban
    for op in d.ops:
        for a in range(-(t - 1), t):
            for b in range(-(t - 1), t):
                hat.solve(Question("", op, (a, b)))


def ogren(d: Dunya, store: BranchStore, kutuphane: str | None, *, tohum: int, sure: float,
          arka: str = "auto") -> tuple[Olcum, Any]:
    k = kur(d, store=store)
    hat = k.hat
    _olgular(hat, d)
    t0 = time.perf_counter()
    rep = invent(hat, ISLEMLER, region=d.bolge, base=d.taban, probe=lambda op, r: d.ornek_uret(op, r),
                 seed=tohum, deadline_s=sure, backend=arka, kutuphane=kutuphane)
    o = Olcum(0, "", 0, d.ad, d.ad.split("-")[0], False,
              deneme=sum(r.tried for tur in rep.rounds for r in tur), dogrulayici=rep.oracle_calls,
              saniye=time.perf_counter() - t0, bulunan=sorted(rep.programs))
    # görülmemiş büyük sorularda doğruluk (programı doğrudan çalıştırarak)
    tablo = table_from(lambda op, x, y: hat.small_value(d.bolge, op, x, y), d.taban)
    lib = library(store, kutuphane or d.bolge)
    rng = random.Random(10_000 + tohum)
    dog = k.dogrulayici
    for op, bid in rep.programs.items():
        prog = store.get(bid).knowledge["program"]
        dogru = 0
        for _ in range(100):
            a, b = rng.randint(d.taban**3, d.taban**7), rng.randint(d.taban**3, d.taban**7)
            dogru += run_on(prog, a, b, tablo, lib, d.taban) == dog.hesapla(op, (a, b))[0]
        o.dogruluk[op] = dogru / 100
    o.kutuphane = len(lib)
    return o, rep


def calistir(siralar: int = 20, *, sure: float = 120.0, arka: str = "auto",
             dunyalar: tuple[tuple[str, int], ...] = DUNYALAR, gunluk: Any = print) -> list[Olcum]:
    olcumler: list[Olcum] = []
    for s in range(siralar):
        sira = list(dunyalar)
        random.Random(s).shuffle(sira)
        for kosul in ("ortak", "ayri"):
            ortak_store = BranchStore()
            gorulen: set[str] = set()
            for i, (tur, taban) in enumerate(sira, 1):
                d = dunya(tur, taban)
                store = ortak_store if kosul == "ortak" else BranchStore()
                o, _ = ogren(d, store, ORTAK_KUTUPHANE if kosul == "ortak" else None, tohum=s, sure=sure,
                             arka=arka)
                o.sira, o.kosul, o.konum, o.tur_ilk = s, kosul, i, tur not in gorulen
                gorulen.add(tur)
                olcumler.append(o)
                gunluk(f"sıra {s} {kosul:5} {i}. {d.ad:12} deneme {o.deneme:6}  bulunan {''.join(o.bulunan) or '-':2}  "
                       f"doğruluk {o.dogruluk}  kütüphane {o.kutuphane}")
    return olcumler


# ------------------------------------------------------------------------------------ rapor
def _ort(xs: list[float]) -> float:
    return statistics.mean(xs) if xs else float("nan")


def rapor(olcumler: list[Olcum], siralar: int) -> tuple[str, dict[str, Any]]:
    def sec(**k: Any) -> list[Olcum]:
        return [o for o in olcumler if all(getattr(o, a) == v for a, v in k.items())]

    n = max(o.konum for o in olcumler)
    sat = ["# Simülasyon deneyi 1: öğrenmeyi öğrenme", "",
           f"{len({o.dunya for o in olcumler})} dünya, {siralar} rastgele sıra, iki koşul (ortak kütüphane / "
           "ayrı: her dünya sıfırdan). Asıl ölçü: bir dünyanın iki işlemini öğrenene kadar denenen aday "
           "program sayısı.", ""]

    # konuma göre eğri
    sat += ["## Konuma göre deneme (sıraların ortalaması)", "",
            "| dünya sırası | ortak | ayrı | oran (ortak / ayrı) |", "|---|---|---|---|"]
    egri = []
    for k in range(1, n + 1):
        ort_o = _ort([o.deneme for o in sec(kosul="ortak", konum=k)])
        ort_a = _ort([o.deneme for o in sec(kosul="ayri", konum=k)])
        egri.append((k, ort_o, ort_a))
        sat.append(f"| {k} | {ort_o:.0f} | {ort_a:.0f} | {ort_o / ort_a:.2f} |")
    sat.append("")

    # H1
    o2 = sum(o.deneme for o in sec(kosul="ortak") if o.konum >= 2)
    a2 = sum(o.deneme for o in sec(kosul="ayri") if o.konum >= 2)
    h1 = o2 <= 0.5 * a2
    # H2: türü ilk kez görülen dünyalar (konum ≥ 2), aynı dünyanın ayrı koşuldaki maliyetiyle eşleştirilir
    ciftler = []
    for o in sec(kosul="ortak"):
        if o.tur_ilk and o.konum >= 2:
            karsi = next(x for x in sec(kosul="ayri", sira=o.sira) if x.dunya == o.dunya)
            ciftler.append((o, karsi))
    h2_o, h2_a = sum(o.deneme for o, _ in ciftler), sum(b.deneme for _, b in ciftler)
    h2 = bool(ciftler) and h2_o < h2_a
    # aynı tür daha önce görülmüş dünyalar
    tekrar = [(o, next(x for x in sec(kosul="ayri", sira=o.sira) if x.dunya == o.dunya))
              for o in sec(kosul="ortak") if not o.tur_ilk]
    t_o, t_a = sum(o.deneme for o, _ in tekrar), sum(b.deneme for _, b in tekrar)
    # H3
    dogruluklar = [v for o in olcumler for v in o.dogruluk.values()]
    eksik = sum(len(ISLEMLER) - len(o.bulunan) for o in olcumler)
    h3 = all(v == 1.0 for v in dogruluklar) and eksik == 0

    def evet(x: bool) -> str:
        return "**tuttu**" if x else "**tutmadı**"

    sat += ["## Önceden konan ölçütler", "",
            f"- **H1 (aktarım):** 2.–9. dünyalarda toplam deneme ortak {o2}, ayrı {a2} "
            f"(oran {o2 / a2:.2f}; ölçüt ≤ 0,50): {evet(h1)}.",
            f"- **H2 (farklı kurala aktarım):** türü ilk kez görülen {len(ciftler)} dünyada ortak {h2_o}, "
            f"ayrı {h2_a} (oran {h2_o / h2_a if h2_a else float('nan'):.2f}; ölçüt < 1): {evet(h2)}.",
            f"- **H3 (doğruluk):** {len(dogruluklar)} programın görülmemiş 100'er soruda en düşük doğruluğu "
            f"%{min(dogruluklar, default=0) * 100:.0f}, bulunamayan işlem {eksik}: {evet(h3)}.",
            "", f"Aynı türün daha önce görüldüğü dünyalarda: ortak {t_o}, ayrı {t_a} "
            f"(oran {t_o / t_a if t_a else float('nan'):.2f}).", ""]

    # türü ilk kez görülen dünyalar tek tek: hangi kural hangi geçmişten yararlanıyor
    sat += ["## Türü ilk kez görülen dünyalar (H2'nin ayrıntısı)", "",
            "| sıra | konum | dünya | daha önce görülen türler | ortak deneme | ayrı deneme |", "|---|---|---|---|---|---|"]
    for o, b in sorted(ciftler, key=lambda c: (c[0].tur, c[0].sira)):
        onceki = sorted({x.tur for x in sec(kosul="ortak", sira=o.sira) if x.konum < o.konum})
        sat.append(f"| {o.sira} | {o.konum} | {o.dunya} | {', '.join(onceki)} | {o.deneme} | {b.deneme} |")
    sat += ["", "| tür | ilk kez görüldüğünde ortak / ayrı (toplam) |", "|---|---|"]
    for tur in sorted({o.tur for o, _ in ciftler}):
        top_o = sum(o.deneme for o, _ in ciftler if o.tur == tur)
        top_a = sum(x.deneme for o, x in ciftler if o.tur == tur)
        sat.append(f"| {tur} | {top_o} / {top_a} = {top_o / top_a:.2f} |")
    sat.append("")

    # dünya bazında
    sat += ["## Dünya bazında (sıraların ortalaması)", "",
            "| dünya | ortak deneme | ayrı deneme | ortakta türü ilk görülen sıra sayısı |", "|---|---|---|---|"]
    for ad in sorted({o.dunya for o in olcumler}):
        ort_o = _ort([o.deneme for o in sec(kosul="ortak", dunya=ad)])
        ort_a = _ort([o.deneme for o in sec(kosul="ayri", dunya=ad)])
        ilk = sum(o.tur_ilk for o in sec(kosul="ortak", dunya=ad))
        sat.append(f"| {ad} | {ort_o:.0f} | {ort_a:.0f} | {ilk}/{siralar} |")
    son_kut = _ort([o.kutuphane for o in sec(kosul="ortak", konum=n)])
    sat += ["", f"Ortak kütüphanenin son büyüklüğü: ortalama {son_kut:.0f} parça. "
            f"Toplam süre: {sum(o.saniye for o in olcumler):.0f} sn.", ""]
    ozet = {"h1": h1, "h2": h2, "h3": h3, "egri": egri, "h1_oran": o2 / a2 if a2 else None,
            "h2_oran": h2_o / h2_a if h2_a else None}
    return "\n".join(sat), ozet


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m dal.simulasyon", description=__doc__.splitlines()[0])
    ap.add_argument("--siralar", type=int, default=20)
    ap.add_argument("--sure", type=float, default=120.0, help="işlem başına arama süresi sınırı (sn)")
    ap.add_argument("--arka", default="auto", help="icat makinesi arka ucu: auto, rust ya da python")
    ap.add_argument("--cikti", default="sonuclar_simulasyon1")
    a = ap.parse_args(argv)
    olcumler = calistir(a.siralar, sure=a.sure, arka=a.arka)
    metin, ozet = rapor(olcumler, a.siralar)
    Path(a.cikti + ".md").write_text(metin, encoding="utf-8")
    Path(a.cikti + ".json").write_text(json.dumps({"ozet": ozet, "olcumler": [asdict(o) for o in olcumler]},
                                                  ensure_ascii=False, indent=1), encoding="utf-8")
    print(metin)
    return 0
