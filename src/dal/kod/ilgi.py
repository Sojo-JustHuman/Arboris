"""Hafızadaki hangi dallar bu görev için açılır? Ötekiler kapalıdır: arama için o görevde yokmuş gibidirler.

Hafıza büyüdükçe her görevde bütün programları denemek hem yavaşlatır hem de işe yarayacak denemelerin
sırasını kapatır. Burada her program görevin **kendi girdilerinde** birkaç kez çalıştırılır ve çıkanın istenen
sonuçla bir bağı var mı diye bakılır. En bağlı ``ACIK_DAL`` tanesi açılır; böylece aramanın yükü hafızanın
büyüklüğüne değil, açık dal sayısına bağlı kalır.

Bir dalı üç şey açar:

* **Adı geçmesi:** görevin adında ya da açıklamasında o program söyleniyorsa.
* **Daha önce işe yaraması:** aynı türden bir görevin doğrulanmış çözümünde kullanıldıysa (strateji hafızası).
* **İzi:** çıktısı sonuçla birlikte artıp azalıyorsa, sonucun içinde geçiyorsa ya da sonuçla arasındaki fark
  veya oran bilinen başka bir değerse.
* **Zincir:** çıktısı başka bir programa verilince tam sonuç çıkıyorsa ("toplam çift mi": toplam tek başına ilgisiz
  görünür). İki halka birlikte açılır.

Bu bir karar değil, nereye bakılacağıdır: açılan dalla kurulan program yine bütün örneklerden ve doğrulamadan
geçer. Python'un hazır yapıları (``py|…``) hafıza değil dilin kendisidir; onlar hep açıktır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.birikim, core.degerler, kod.gorev, kod.kesif
    Kullananlar: kod.cozucu
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator, Mapping, Sequence
from itertools import islice, product
from typing import Any

from dal.core.birikim import Birikim, Parca, ortak_tur
from dal.core.degerler import oku
from dal.kod.gorev import Gorev
from dal.kod.kesif import yorumla

#: bir görevde açılan en çok öğrenilmiş program; hafıza bundan küçükse hepsi açıktır
ACIK_DAL = 12
#: bakılan örnek sayısı ve bir programa verilen farklı girdi dizilişi
BAKILAN_ORNEK = 8
DIZILIS = 6
#: bir programın tek denemede atabileceği adım (uzun süren program burada bırakılır)
BAKIS_ADIMI = 2_000

#: iki halkalı zincirde denenen en çok ikili ve son halka olabilecek program: hafıza büyüse de bakış büyümez
ZINCIR = 3_000
SON_HALKA = 24
ZINCIR_PUANI = 1.9  # tek başına sonucu verenin (2) altında, tek işlemle bağlanandan (1.5) üstte

#: bundan büyük sayılara bakılmaz (bölme ve ondalığa çevirme taşar)
BUYUK = 10**12

_Iz = tuple[Any, ...]


def ogrenilmis(p: Parca) -> bool:
    """Hafızaya sonradan giren program mı (dilin hazır yapısı değil)?"""
    return not p.ad.startswith("py|")


def _sayilar(iz: _Iz) -> list[tuple[float, ...]]:
    """Bir izin sayıyla karşılaştırılabilen yüzleri: sayının kendisi; metnin boyu; listenin boyu, toplamı, uçları."""
    if any(v is None for v in iz):
        return []
    if all(isinstance(v, (bool, int, float)) for v in iz):
        return [tuple(iz)]
    if all(isinstance(v, str) for v in iz):
        return [tuple(len(v) for v in iz)]
    if all(isinstance(v, list) for v in iz):
        yuzler: list[tuple[float, ...]] = [tuple(len(v) for v in iz)]
        if all(isinstance(x, (bool, int, float)) for v in iz for x in v):
            yuzler += [tuple(sum(v) for v in iz), tuple(max(v, default=0) for v in iz),
                       tuple(min(v, default=0) for v in iz)]
        return yuzler
    return []


def _birlikte(a: Sequence[float], b: Sequence[float]) -> float:
    """İkisi birlikte artıp azalıyor mu: 1 tam bağlı, 0 bağsız (ters yönde gitmek de bağdır)."""
    toplam = cift = 0
    for i in range(len(a)):
        for j in range(i):
            x, y = a[i] - a[j], b[i] - b[j]
            if x or y:
                cift += 1
                toplam += (x > 0) == (y > 0) and (x < 0) == (y < 0)
                toplam -= (x > 0 > y) or (x < 0 < y)
    return abs(toplam) / cift if cift else 0.0


def _icerik(a: Any, b: Any) -> float:
    """Metin ya da listelerde ortak parça oranı (küçüğün ne kadarı ötekinde var)."""
    if type(a) is not type(b) or not isinstance(a, (str, list)) or not a or not b:
        return 0.0
    kucuk, buyuk = sorted(([json.dumps(x) for x in y] for y in (a, b)), key=len)
    kalan = list(buyuk)
    ortak = 0
    for x in kucuk:
        if x in kalan:
            kalan.remove(x)
            ortak += 1
    return ortak / len(buyuk)


def _yakin(iz: _Iz) -> tuple[float, ...] | None:
    """Sayıları karşılaştırmak için: ondalıklı hesapta son basamaklar tutmayabilir (58.6 - 28 tam 30.6 etmez)."""
    if not all(isinstance(v, (int, float)) and abs(v) <= BUYUK for v in iz):
        return None
    return tuple(round(float(v), 6) + 0.0 for v in iz)


def _kalanlar(iz: _Iz, hedef: _Iz) -> list[_Iz]:
    """Sonuç bu izden tek işlemle çıkıyorsa öteki yarısı ne olmalı: fark ve oran."""
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) <= BUYUK for v in (*iz, *hedef)):
        return []
    out: list[_Iz] = [tuple(h - v for v, h in zip(iz, hedef, strict=True)),
                      tuple(v - h for v, h in zip(iz, hedef, strict=True))]
    if all(iz):
        out.append(tuple(h / v for v, h in zip(iz, hedef, strict=True)))
    if all(hedef):
        out.append(tuple(v / h for v, h in zip(iz, hedef, strict=True)))
    return out


def _bag(iz: _Iz, hedef: _Iz) -> float:
    if iz == hedef:
        return 2.0
    en = max((_birlikte(a, b) for a in _sayilar(iz) for b in _sayilar(hedef)), default=0.0)
    return max(en, sum(map(_icerik, iz, hedef)) / len(hedef))


def _adi_geciyor(p: Parca, metin: str) -> bool:
    sozler = [s for s in p.ad.replace("_", " ").casefold().split() if len(s) > 2]
    eldeki = metin.replace("_", " ").casefold().split()
    return bool(sozler) and all(any(e.startswith(s[:5]) for e in eldeki) for s in sozler)


def _izler(p: Parca, kaynaklar: Mapping[str, list[_Iz]], elemanlar: Mapping[str, list[_Iz]],
           calistir: Callable[[Parca, list[Any]], Any]) -> list[_Iz]:
    """Programın görev girdilerindeki çıktıları; tek girdilisi listelerin elemanlarında da denenir."""
    def dene(args: Sequence[Any]) -> Any:
        try:
            return calistir(p, list(args))
        except Exception:  # bu girdide tanımsız
            return None

    out = [tuple(dene(x) for x in zip(*secim, strict=True))
           for secim in islice(product(*(kaynaklar.get(t, []) for t in p.girdi_turleri)), DIZILIS)]
    if len(p.girdi_turleri) == 1:
        for liste in elemanlar.get(p.girdi_turleri[0], []):
            ic = [[dene((v,)) for v in x] for x in liste]
            if p.donus == "mantik":  # koşul: geçen elemanlar
                out.append(tuple([v for v, k in zip(x, y, strict=True) if k] for x, y in zip(liste, ic, strict=True)))
            else:
                out.append(tuple(ic))
    return out


def ilgi_puanlari(g: Gorev, parcalar: Mapping[str, Parca], adaylar: Sequence[Parca], anlam: dict[str, str]) -> dict[str, float]:
    """Her program için görevle bağı (yüksek olan önce açılır)."""
    ornekler = g.ornekler[:BAKILAN_ORNEK]
    hedef = tuple(y for _, y in ornekler)
    kaynaklar: dict[str, list[_Iz]] = {}
    elemanlar: dict[str, list[_Iz]] = {}
    for j in range(len(g.parametreler)):
        iz = tuple(x[j] for x, _ in ornekler)
        tur = ortak_tur(iz)
        kaynaklar.setdefault(tur, []).append(iz)
        if tur == "liste":
            elemanlar.setdefault(ortak_tur([v for x in iz for v in x]), []).append(iz)
    sabitler = [(n,) * len(ornekler) for n in (0, 1, 2)]
    hepsi = dict(parcalar)

    def calistir(p: Parca, args: list[Any]) -> Any:
        _, deger, hata = yorumla(p.govde, anlam, dict(zip(p.parametreler, args, strict=True)), hepsi, [BAKIS_ADIMI],
                                 turuyle=True)
        return None if hata or deger is None else oku(deger)

    izler = {p.ad: _izler(p, kaynaklar, elemanlar, calistir) for p in adaylar}
    bilinen = {_yakin(iz) for grup in ([*kaynaklar.get("sayi", []), *kaynaklar.get("ondalik", []), *sabitler], *izler.values())
               for iz in grup} - {None}
    puan: dict[str, float] = {}
    for ad, liste in izler.items():
        en = 0.0
        for iz in liste:
            if None in iz and all(v is None for v in iz):
                continue
            en = max(en, _bag(iz, hedef))
            if en < 1.5 and len(set(map(repr, iz))) > 1 and any(
                    _yakin(k) in bilinen for k in _kalanlar(iz, hedef)):
                en = 1.5
        puan[ad] = en
    for ilk, son in _zincirler(izler, hedef, adaylar, puan, calistir):
        puan[ilk], puan[son] = max(puan[ilk], ZINCIR_PUANI), max(puan[son], ZINCIR_PUANI)
    return puan


def _zincirler(izler: Mapping[str, list[_Iz]], hedef: _Iz, adaylar: Sequence[Parca], puan: Mapping[str, float],
               calistir: Callable[[Parca, list[Any]], Any]) -> Iterator[tuple[str, str]]:
    """``son(ilk(girdi))`` bütün örneklerde tam sonucu veriyorsa (ilk, son). İlk uymayan örnekte bırakılır."""
    tur = ortak_tur(hedef)
    sonlar = sorted((p for p in adaylar if len(p.girdi_turleri) == 1 and p.donus == tur),
                    key=lambda p: (-p.kullanim, -puan[p.ad], p.ad))[:SON_HALKA]
    kaynaklar = [(ad, iz, ortak_tur(iz)) for ad in sorted(izler, key=lambda a: (-puan[a], a)) for iz in izler[ad]
                 if len(set(map(repr, iz))) > 1]
    ikililer = ((ad, iz, q) for ad, iz, t in kaynaklar for q in sonlar if q.girdi_turleri[0] == t and q.ad != ad)
    for ad, iz, q in islice(ikililer, ZINCIR):
        if all(_ayni(calistir(q, [v]), h) for v, h in zip(iz, hedef, strict=True)):
            yield ad, q.ad


def _ayni(a: Any, b: Any) -> bool:
    x, y = _yakin((a,)), _yakin((b,))
    return type(a) is type(b) and a == b if x is None or y is None or bool in (type(a), type(b)) else x == y


def acik_dallar(g: Gorev, birikim: Birikim, alan: str, anlam: dict[str, str], imza: str) -> frozenset[str]:
    """Bu görevde açık olan öğrenilmiş programların adları."""
    parcalar = birikim.alan_parcalari(alan)
    parcalar.pop(g.ad, None)
    adaylar = [p for p in parcalar.values() if ogrenilmis(p)]
    if len(adaylar) <= ACIK_DAL:
        return frozenset(p.ad for p in adaylar)
    sayac: Mapping[str, int] = birikim.strateji.get(imza, {})
    anahtar = (birikim.surum, g.ad, g.aciklama, repr(g.ornekler), tuple(sorted(a for a, n in sayac.items() if n)))
    if anahtar in birikim.acik:
        return birikim.acik[anahtar]
    metin = f"{g.ad} {g.aciklama}"
    puan = ilgi_puanlari(g, parcalar, adaylar, anlam)
    sirali = sorted(adaylar, key=lambda p: (not _adi_geciyor(p, metin), not sayac.get(p.ad), -puan[p.ad],
                                            len(p.parametreler), p.ad))
    if len(birikim.acik) > 256:
        birikim.acik.clear()
    acik = birikim.acik[anahtar] = frozenset(p.ad for p in sirali[:ACIK_DAL])
    return acik
