"""Kod yazma ölçümü: çözücü, 109 görevlik kod sınavını **modelsiz** ne kadar çözüyor?

    python -m dal.kod olcum [--ayrinti]

Her görev yalnızca örnekleriyle verilir (açıklaması okunmaz). Bulunan program, çözücünün **hiç görmediği**
girdilerde sınanır: sınavın girdileri rastgele (ama her çalıştırmada aynı biçimde) değiştirilir, doğru sonuç
başvuru çözümünden gelir. Verilen örneklere uyup yeni girdilerde yanılan program "ezber" sayılır.

Bu görevlere bakılarak çözücüye yapı eklenmez; geliştirme için ayrı alıştırmalar vardır
(``tests/test_kod_derin.py``). Yoksa puan yükselir ama Arboris güçlenmez.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.birikim, kod.acikla, kod.cozucu, kod.gorev, kod.istek, kod.kum_havuzu,
        kod.taslar, kodmodel.gorevler
    Kullananlar: kod.__main__, kod.cumle, kod.cumle_cevap, kod.cumle_sinavi
"""

from __future__ import annotations

import ast
import json
import time
from dataclasses import dataclass
from typing import Any

YENI_GIRDI = 24  # görev başına görülmemiş girdi sayısı


@dataclass
class Sonuc:
    ad: str
    durum: str  # "çözdü" · "ezber" · "bulamadı" · "denenemedi"
    kod: str = ""
    belirsiz: bool = False  # çözücü "kanıtım zayıf" ya da "örnekler tek programı belirlemiyor" diye uyardı mı
    saniye: float = 0.0


def _degerler(x: str) -> tuple[Any, ...]:
    d: tuple[Any, ...] = ast.literal_eval("(" + x + ",)")
    return d


def _duz(v: Any) -> bool:
    """Arboris'in değerleriyle aynen yazılabiliyor mu (sayı, metin, doğru/yanlış, liste, boş)?"""
    if isinstance(v, list):
        return all(_duz(x) for x in v)
    return v is None or isinstance(v, (bool, int, float, str))


def _basvuru(g: Any, girdiler: list[tuple[Any, ...]]) -> list[tuple[bool, Any]]:
    """Başvuru çözümünün sonuçları: (oldu mu, değer)."""
    from dal.kod.kum_havuzu import calistir_toplu

    kodlar = [f"def {g.ad}({g.imza}):\n{g.ref}\n\ndef f():\n    return repr({g.ad}(*{x!r}))\n" for x in girdiler]
    out = []
    for gz in calistir_toplu(kodlar):
        try:
            out.append((True, ast.literal_eval(json.loads(gz.deger or ""))) if gz.hata is None else (False, None))
        except (ValueError, SyntaxError):
            out.append((False, None))
    return out


def _ayni(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_ayni(x, y) for x, y in zip(a, b, strict=True))
    return type(a) is type(b) and bool(a == b)


def gorevi_coz(g: Any, birikim: Any) -> Sonuc:
    from dal.kod.cozucu import coz
    from dal.kod.gorev import Gorev, yeni_girdiler
    from dal.kod.istek import _python
    from dal.kod.kum_havuzu import calistir_toplu

    parametreler = tuple(p.split("=")[0].strip() for p in g.imza.split(","))
    try:
        girdiler = [_degerler(x) for x in (*g.gor, *g.gizli)]
    except (ValueError, SyntaxError):
        return Sonuc(g.ad, "denenemedi")
    sonuclar = _basvuru(g, girdiler)
    if any(len(x) != len(parametreler) or not all(_duz(v) for v in x) for x in girdiler) \
            or not all(ok and _duz(y) for ok, y in sonuclar):
        return Sonuc(g.ad, "denenemedi")
    dil, anlam = _python()
    t = time.perf_counter()
    c = coz(Gorev(g.ad, g.tr, parametreler, tuple((x, y) for x, (_, y) in zip(girdiler, sonuclar, strict=True))),
            dil, anlam, en_cok=60_000, birikim=birikim)
    sn = time.perf_counter() - t
    if not (c.bulundu and c.dogrulandi and c.govde is not None):
        return Sonuc(g.ad, "bulamadı", saniye=sn)
    yeni = yeni_girdiler(girdiler, YENI_GIRDI, g.ad)
    beklenen = [(x, y) for x, (ok, y) in zip(yeni, _basvuru(g, yeni), strict=True) if ok]
    gozlem = calistir_toplu([dil.yaz(c.govde, parametreler, x, c.parcalar) for x, _ in beklenen])
    tam = bool(beklenen) and all(gz.hata is None and gz.deger is not None and _ayni(json.loads(gz.deger), y)
                                 for gz, (_, y) in zip(gozlem, beklenen, strict=True))
    return Sonuc(g.ad, "çözdü" if tam else "ezber", c.kod, bool(c.belirsiz) or c.zayif is not None, sn)


def olc(ilerleme: Any = None) -> list[Sonuc]:
    from dal.core.birikim import Birikim
    from dal.kod.acikla import atlas
    from dal.kod.taslar import taslari_ekle
    from dal.kodmodel.gorevler import GOREVLER

    out = []
    a = atlas()
    for g in GOREVLER:
        birikim = Birikim()  # her görev temiz hafızayla: sıra sonucu değiştirmesin
        taslari_ekle(birikim, a)
        out.append(gorevi_coz(g, birikim))
        if ilerleme is not None:
            ilerleme(out[-1])
    return out


def rapor(sonuclar: list[Sonuc]) -> str:
    n = {d: sum(s.durum == d for s in sonuclar) for d in ("çözdü", "ezber", "bulamadı", "denenemedi")}
    emin = {d: sum(s.durum == d and not s.belirsiz for s in sonuclar) for d in ("çözdü", "ezber")}
    return (f"Modelsiz kod yazma: {n['çözdü']}/{len(sonuclar)} çözdü ({emin['çözdü']} tanesinde kanıtı güçlü) · "
            f"{n['ezber']} ezber (örneklere uydu, yeni girdide yanıldı; {emin['ezber']} tanesinde uyarmadı) · "
            f"{n['bulamadı']} bulamadı · "
            f"{n['denenemedi']} denenemedi · {sum(s.saniye for s in sonuclar):.0f} sn")
