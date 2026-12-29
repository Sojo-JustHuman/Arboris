"""Keşif: Dal eylemlerin anlamını deneyerek bulur.

Dal her bilinmeyen eylemi, o ana kadar anlamını bulduğu eylemlerle birlikte küçük bir programa
koyar (bir **çerçeve**), kum havuzunda çalıştırır ve gözler. Sonra kendine sorar: "Bu eylem şu
kavram olsaydı ne görürdüm?" Cevabı kendi çekirdek bilgisinden hesaplar (``yorumla``). Bütün
denemelerde gözlemle tutan tek bir kavram kalırsa eylemin anlamı bulunmuştur. Bu bilgi ezber
değildir: hiçbir yerde "E4 toplamadır" yazmaz; Dal bunu kendi deneylerinden çıkarır.

Strateji dilden bağımsızdır: önce kendi başına gözlemlenebilen eylemler (çıktıya yazan, değer
döndüren) bulunur; sonra onlar araç olarak kullanılıp ötekiler sınanır. Hiçbir aday kavrama
uymayan eylem "yeni" diye kaydedilir; Dal onu bilinmeyen davranışıyla yine kullanabilir.

Bulguları öğrenen katman yazar (``kaydet``): her biri, kaç denemeyle doğrulandığını taşıyan bir dal.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.branch, core.degerler, core.evidence, core.lifecycle, kod.cekirdek,
        kod.diller, kod.kum_havuzu, kod.taslar, kod.yapilar
    Kullananlar: dil.sohbet, kod.__main__, kod.aktar, kod.cozucu, kod.cumle, kod.gozlem,
        kod.ilgi, kod.istek, kod.ogretim
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from dal.core import degerler
from dal.core.branch import Branch, BranchKind, Provenance
from dal.core.evidence import Evidence
from dal.core.lifecycle import State
from dal.kod.cekirdek import AD, BLOK, IFADE, KAVRAMLAR
from dal.kod.diller import Dil
from dal.kod.kum_havuzu import Gozlem, calistir_toplu

Iz = tuple[str, str | None, bool]  # (çıktı, döndürülen değer JSON, hata oldu mu)


class _Don(Exception):
    def __init__(self, deger: Any) -> None:
        self.deger = deger


#: Kafada çalıştırmada en çok döngü adımı (iç içe parçalar dahil). Parçalar birleştikçe kimi adaylar
#: dev döngüler kurar (faktöriyelin faktöriyeli gibi); örnekler küçük olduğu için doğru program bu sınıra
#: yaklaşmaz, aşan aday hata vermiş sayılır.
ADIM_SINIRI = 2_000


def yorumla(govde: list[Any], anlam: dict[str, str], girdiler: dict[str, Any] | None = None,
            parcalar: dict[str, Any] | None = None, adim: list[int] | None = None, *, turuyle: bool = False) -> Iz:
    """Dal'ın kendi bilgisi: çekirdek programı, eylemlerin şu anlamları taşıdığını varsayarak çalıştırır.
    ``girdiler``: fonksiyonun parametreleri (ad → değer). ``parcalar``: önceki görevlerden çıkan
    parçalar (ad → ``Parca``); ``("parca", ad, …)`` düğümü o parçanın programını çalıştırır.
    ``turuyle``: sonuç düz JSON yerine türü korunarak yazılır (``core.degerler``)."""
    cikti: list[str] = []
    ortam: dict[str, Any] = dict(girdiler or {})
    kalan = adim if adim is not None else [ADIM_SINIRI]

    def ifade(x: Any) -> Any:
        if x[0] in ("sayi", "metin"):
            return x[1]
        if x[0] == "liste":
            return list(x[1])
        if x[0] == "ad":
            return ortam[x[1]]
        if x[0] == "parca" and x[1].startswith("py|-|:"):  # genel yapı (süzme, dönüştürme…)
            from dal.kod.yapilar import yapi_calistir

            return yapi_calistir(x[1], list(x[2:]), ifade, ortam)
        if x[0] == "parca" and x[1].startswith("py|"):  # Python'un hazır yapısı (atlastan öğrenilmiş taş)
            from dal.kod.taslar import tas_calistir

            return tas_calistir(x[1], [ifade(a) for a in x[2:]])
        if x[0] == "parca":
            p = (parcalar or {})[x[1]]
            _, d, h = yorumla(p.govde, anlam, dict(zip(p.parametreler, (ifade(a) for a in x[2:]), strict=True)),
                              parcalar, kalan, turuyle=True)
            if h or d is None:
                raise ValueError(f"{x[1]} parçası hata verdi")
            return degerler.oku(d)
        k = KAVRAMLAR[anlam[x[0]]]
        assert k.hesap is not None
        return k.hesap(*(ifade(a) for a in x[1:]))

    def blok(b: list[Any]) -> None:
        for d in b:
            k = anlam[d[0]]
            if k == "yazdir":
                cikti.append(f"{ifade(d[1])}\n")
            elif k == "dondur":
                raise _Don(ifade(d[1]))
            elif k == "ata":
                ortam[d[1][1]] = ifade(d[2])
            elif k == "eger":
                if ifade(d[1]):
                    blok(d[2])
            elif k == "dongu":
                n = ifade(d[2])
                if n > kalan[0]:
                    raise RuntimeError("adım sınırı")
                kalan[0] -= max(0, n)
                for i in range(n):
                    ortam[d[1][1]] = i
                    blok(d[3])
            else:
                raise ValueError(f"{k} bir deyim değil")

    try:
        blok(govde)
        deger: Any = None
    except _Don as d:
        deger = d.deger
    except Exception:
        return ("".join(cikti), None, True)
    try:
        return ("".join(cikti), degerler.yaz(deger) if turuyle else json.dumps(deger, ensure_ascii=False), False)
    except (ValueError, TypeError):  # yazılamayan değer (binlerce basamaklı sayı, küme): bu aday hata vermiş sayılır
        return ("".join(cikti), None, True)


def _uyar(cerceveler: list[list[Any]], izler: list[Iz], anlam: dict[str, str]) -> bool:
    """Eylem bu anlamı taşıyor mu? Kavramın tanımlı olduğu her denemede gözlem beklentiyle aynı olmalı.

    Kavramın tanımsız olduğu yerde (çekirdekte hata) dil daha fazlasını yapabilir: Python'da ``[4, 5] * 2``
    listeyi tekrarlar, çekirdeğin çarpması ise yalnızca sayılarla tanımlıdır. Bu, eylemin çarpma olmasını
    engellemez; dil kavramı genişletmiştir. Ama en az bir denemede kavram tanımlı olmalı."""
    tanimli = 0
    for g, iz in zip(cerceveler, izler, strict=True):
        beklenen = yorumla(g, anlam)
        if beklenen[2]:
            continue
        tanimli += 1
        if beklenen != iz:
            return False
    return tanimli > 0


def _iz(g: Gozlem) -> Iz:
    return (g.cikti, g.deger if g.hata is None else None, g.hata is not None)


@dataclass
class KesifRaporu:
    dil: str
    anlamlar: dict[str, str] = field(default_factory=dict)  # eylem → kavram
    yeni: list[str] = field(default_factory=list)  # hiçbir kavrama uymayan eylemler
    bulunamayan: list[str] = field(default_factory=list)  # sınanamadı (gereken araç bulunamadı)
    deneme: int = 0  # kum havuzunda çalıştırılan program sayısı
    turlar: int = 0
    gunluk: list[str] = field(default_factory=list)


def _cerceveler(eid: str, e: Any, bilinen: dict[str, str]) -> list[list[Any]] | None:
    """Bilinmeyen eylemi sınamak için programlar; gereken araç henüz bilinmiyorsa None."""
    ters = {k: e_ for e_, k in bilinen.items()}
    don = ters.get("dondur")
    if e.deyim and e.yuvalar == (IFADE,):
        return [[[eid, ("sayi", 7)]], [[eid, ("metin", "ab")]], [[eid, ("sayi", -3)]]]
    if not e.deyim:
        if don is None:
            return None
        if e.yuvalar == (IFADE, IFADE):
            ciftler = [(7, 3), (2, 5), (4, 4), (0, 6), (9, -2), (-7, 2), (5, 0)]
            liste = [(("liste", [4, 5, 6]), ("sayi", 1)), (("liste", [4, 5, 6]), ("sayi", 2))]
            return ([[[don, (eid, ("sayi", a), ("sayi", b))]] for a, b in ciftler]
                    + [[[don, (eid, a, b)]] for a, b in liste])
        if e.yuvalar == (IFADE,):
            return [[[don, (eid, x)]] for x in (("metin", "abc"), ("metin", ""), ("sayi", 5))]
        return None
    if e.yuvalar == (AD, IFADE):
        if don is None:
            return None
        return [[[eid, ("ad", "x"), ("sayi", 7)], [don, ("ad", "x")]],
                [[eid, ("ad", "y"), ("metin", "ab")], [don, ("ad", "y")]]]
    if e.yuvalar == (IFADE, BLOK):
        esit = ters.get("esit")
        if don is None or esit is None:
            return None
        return [[[eid, (esit, ("sayi", a), ("sayi", b)), [[don, ("sayi", 1)]]], [don, ("sayi", 2)]]
                for a, b in ((1, 1), (1, 2))]
    if e.yuvalar == (AD, IFADE, BLOK):
        ata, topla = ters.get("ata"), ters.get("topla")
        if don is None or ata is None or topla is None:
            return None
        return [[[ata, ("ad", "t"), ("sayi", 0)],
                 [eid, ("ad", "i"), ("sayi", n), [[ata, ("ad", "t"), (topla, ("ad", "t"), ("ad", "i"))]]],
                 [don, ("ad", "t")]] for n in (4, 0, 1)]
    return None


def kesfet(dil: Dil, *, gunluk: Callable[[str], None] | None = None,
           calistirici: Callable[[list[str]], list[Gozlem]] = calistir_toplu) -> KesifRaporu:
    rap = KesifRaporu(dil.ad)
    bilinmeyen = sorted(dil.eylemler, key=lambda k: int(k[1:]))
    while bilinmeyen:
        rap.turlar += 1
        ilerleme = False
        bekleyen: list[tuple[str, list[list[Any]]]] = []
        for eid in bilinmeyen:
            c = _cerceveler(eid, dil.eylemler[eid], rap.anlamlar)
            if c is not None:
                bekleyen.append((eid, c))
        if not bekleyen:
            break
        kodlar = [dil.yaz(g) for _, c in bekleyen for g in c]
        gozlemler = iter(calistirici(kodlar))
        rap.deneme += len(kodlar)
        for eid, c in bekleyen:
            e = dil.eylemler[eid]
            izler = [_iz(next(gozlemler)) for _ in c]
            adaylar = [k.ad for k in KAVRAMLAR.values() if k.yuvalar == e.yuvalar and k.deyim == e.deyim
                       and k.ad not in rap.anlamlar.values()]
            tutan = [k for k in adaylar if _uyar(c, izler, {**rap.anlamlar, eid: k})]
            bilinmeyen.remove(eid)
            ilerleme = True
            if len(tutan) == 1:
                rap.anlamlar[eid] = tutan[0]
                satir = f"{eid} = {tutan[0]} ({len(c)} denemeyle; şablon {e.sablon!r})"
            else:
                rap.yeni.append(eid)
                satir = f"{eid}: hiçbir kavrama uymadı ({len(tutan)} aday tuttu); yeni davranış olarak kaydedildi"
            rap.gunluk.append(satir)
            if gunluk:
                gunluk(satir)
        if not ilerleme:
            break
    rap.bulunamayan = bilinmeyen
    return rap


def kaydet(store: Any, rap: KesifRaporu) -> list[str]:
    """Öğrenen katman: doğrulanmış her eylem anlamı, kaç denemeyle doğrulandığını taşıyan bir dal olur."""
    out = []
    for eid, kavram in rap.anlamlar.items():
        b = store.ensure(Branch.create(f"kod/{rap.dil}", BranchKind.KURAL,
                                       {"rule": "eylem_anlami", "dil": rap.dil, "eylem": eid, "kavram": kavram},
                                       provenance=Provenance.KESFEDILDI, state=State.ETKIN,
                                       evidence=Evidence(exact=1)))
        out.append(b.id)
    return out
