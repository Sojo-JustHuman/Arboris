"""Yapı taşları: Arboris'in Python'da kendi denemeleriyle öğrendiği hazır yapılar, çözücünün parçası olur.

Atlas (``dal.kod.atlas``) Python'un hazır fonksiyonlarını ve metotlarını Arboris'in kendisi yoklayarak
öğrendiği bilgidir: hangi girdileri kabul ediyor, ne döndürüyor, hangi örnekte ne çıktı. Bu modül o
bilgiyi çözücüye bağlar: her güvenli yapı (``sorted``, ``sum``, ``str.upper``, ``str.split``…) birikime
bir **taş** olarak girer; türleri ve örnekleri atlasın gözlemlerinden gelir, elle yazılmaz.

Çözücü bir taşı kafada çalıştırırken yapının kendisini kullanır (hesap makinesi kullanan bir insan
gibi): anlamını bilmesi örneklerden, çalıştırması dilin kendisinden. Kafada çalıştırmaya yalnızca
**güvenli** yapılar girer: girdiyi değiştirmeyen, dosyaya/ağa dokunmayan, küçük girdiden dev çıktı
üretemeyen yapılar (``str.zfill(10**9)`` gibi bir sayıyla büyüyen yapılar ve ``pow``, ``range`` girmez).
Bu liste bilgi değil güvenlik sınırıdır (kum havuzunun izin listesi gibi). Bulunan program yine
gerçek Python'da, kum havuzunda doğrulanır.

Taşlar birikime kalıcı yazılmaz: atlas zaten saklı, her açılışta oradan kurulur.

Taş adı ``py|<sarma>|<yapı>|<türler>`` biçimindedir; kod yazıcı ve yorumlayıcı adı bu biçimden okur.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.birikim, kod.acikla, kod.atlas, kod.kalip, kod.yapilar
    Kullananlar: internet.yardimci, kod.__main__, kod.aktar, kod.cozucu, kod.cumle, kod.derin,
        kod.diller, kod.gozlem, kod.kesif, kod.ogretim, kod.olcum
"""

from __future__ import annotations

import ast
import builtins
from typing import Any

from dal.core.birikim import Birikim, Parca
from dal.kod.kalip import kalip_calistir, kalip_goster, kalip_mi, kalip_yaz
from dal.kod.yapilar import yapi_mi, yapi_yaz

ONEK = "py|"
#: Atlas türü → çözücü türü (yalnızca çözücünün tanıdığı türler)
_TUR = {"list": "liste", "int": "sayi", "str": "metin", "bool": "mantik", "yineleyici": "liste"}
#: Bir sayı girdisiyle çıktısı sınırsız büyüyebilen ya da yan etkisi olan yapılar: kafada çalıştırılmaz
_GUVENSIZ = {
    "pow", "range", "str.center", "str.ljust", "str.rjust", "str.zfill", "str.expandtabs", "bytes", "bytearray",
    "input", "open", "print", "exec", "eval", "compile", "__import__", "globals", "locals", "vars", "dir", "id",
    "hash", "help", "breakpoint", "memoryview", "object", "type", "super", "setattr", "delattr", "getattr",
    "hasattr", "iter", "next", "callable", "isinstance", "issubclass", "repr", "format", "ascii", "chr", "ord",
    "bin", "oct", "hex", "str.format", "str.format_map", "str.encode", "str.maketrans", "str.translate",
}
#: kafada çalıştırmada bir yapının döndürebileceği en uzun metin/liste
EN_UZUN = 10_000


def tas_adi(yapi: str, turler: tuple[str, ...], sar: bool) -> str:
    return f"{ONEK}{'L' if sar else '-'}|{yapi}|{','.join(turler)}"


def tas_coz(ad: str) -> tuple[bool, str]:
    """Taş adından (listeye sarılır mı, yapı adı)."""
    if kalip_mi(ad):
        return False, kalip_goster(ad)
    _, sar, yapi, _ = ad.split("|", 3)
    return sar == "L", yapi


def tas_mi(ad: str) -> bool:
    return ad.startswith(ONEK)


def _cagrilabilir(yapi: str) -> Any:
    if "." in yapi:
        sahip, metot = yapi.split(".", 1)
        return getattr({"str": str, "list": list}[sahip], metot)
    return getattr(builtins, yapi)


def tas_calistir(ad: str, args: list[Any]) -> Any:
    """Taşı kafada çalıştırır (yalnızca güvenli yapılar taş olabilir). Çok uzun çıktı hata sayılır."""
    if yapi_mi(ad):
        raise ValueError("genel yapılar ağaçla çalışır")  # bkz. dal.kod.yapilar.yapi_calistir
    if kalip_mi(ad):
        return kalip_calistir(ad, args)
    sar, yapi = tas_coz(ad)
    for a in args:
        if isinstance(a, (str, list)) and len(a) > EN_UZUN:
            raise ValueError("girdi çok uzun")
    sonuc = _cagrilabilir(yapi)(*args)
    if sar:
        sonuc = list(sonuc)
    if isinstance(sonuc, (str, list)) and len(sonuc) > EN_UZUN:
        raise ValueError("çıktı çok uzun")
    if isinstance(sonuc, tuple):
        sonuc = list(sonuc)
    return sonuc


def tas_yaz(ad: str, args: list[str]) -> str:
    """Taş çağrısının Python yazılışı: ``sorted(x)``, ``x.upper()``, ``list(reversed(x))``."""
    if yapi_mi(ad):
        return yapi_yaz(ad, args)
    if kalip_mi(ad):
        return kalip_yaz(ad, args)
    sar, yapi = tas_coz(ad)
    if "." in yapi:
        metot = yapi.split(".", 1)[1]
        ic = f"{args[0]}.{metot}({', '.join(args[1:])})"
    else:
        ic = f"{yapi}({', '.join(args)})"
    return f"list({ic})" if sar else ic


def _oku(s: str | None) -> Any:
    try:
        return ast.literal_eval(s) if s is not None else None
    except (ValueError, SyntaxError):
        return None


def _tur(v: Any) -> str:
    if isinstance(v, bool):
        return "mantik"
    if isinstance(v, int):
        return "sayi"
    if isinstance(v, str):
        return "metin"
    if isinstance(v, list):
        return "liste"
    return "?"


def taslar(atlas: dict[str, Any]) -> list[Parca]:
    """Atlastaki güvenli yapılardan taşlar: her (yapı, girdi türleri) için bir taş.

    Atlas hangi yapının hangi türleri kabul ettiğini söyler; dönüş türü ve örnekler için Arboris yapıyı o
    türlerin örnek değerleriyle burada bir kez daha kendisi yoklar (atlas yalnızca birkaç seçilmiş örnek
    saklar). Dönüş türü tek ve bilinen değilse taş olmaz: tahmin yok."""
    from itertools import product

    from dal.kod.atlas import ORNEKLER

    # listeler sayı listesi olarak yoklanır: çözücünün liste görevleri sayı listeleridir; karışık örnekler
    # (sayı ve harf listesi birlikte) dönüş türünü ikiye böler ve yapı hiç taş olamazdı (max: sayı mı, harf mi?)
    degerler = {"liste": [v for v in ORNEKLER["list"] if all(isinstance(x, int) for x in v)] + [[5, 2, 8, 1]],
                "sayi": ORNEKLER["int"], "metin": ORNEKLER["str"]}
    out: list[Parca] = []
    for ad, k in sorted(atlas.items()):
        if ad in _GUVENSIZ or ad.startswith("_") or "__" in ad or k.degistirir or k.hep_none:
            continue
        if k.tur not in ("hazır", "metot") or ("." in ad and ad.split(".")[0] not in ("str", "list")):
            continue
        try:
            f = _cagrilabilir(ad)
        except (AttributeError, KeyError):
            continue
        for imza in k.imzalar:
            if not 1 <= len(imza) <= 2 or not all(t in ("list", "int", "str") for t in imza):
                continue
            turler = tuple(_TUR[t] for t in imza)
            ornekler: list[list[Any]] = []
            donusler: set[str] = set()
            sar = False
            for girdi in list(product(*(degerler[t] for t in turler)))[:60]:
                try:
                    sonuc = f(*[list(g) if isinstance(g, list) else g for g in girdi])
                except Exception:  # bu girdide hata: o örnek sayılmaz
                    continue
                if not isinstance(sonuc, (bool, int, str, list, tuple)) and hasattr(sonuc, "__iter__"):
                    sonuc, sar = list(sonuc), True  # yineleyici: listeye sarılır
                tur = _tur(list(sonuc) if isinstance(sonuc, tuple) else sonuc)
                donusler.add(tur)
                if tur != "?" and len(ornekler) < 5:
                    ornekler.append([list(girdi), sonuc])
            if len(donusler) != 1 or "?" in donusler or len(ornekler) < 2:
                continue
            out.append(Parca("kod", tas_adi(ad, turler, sar), tuple(f"g{i}" for i in range(len(turler))),
                             ["__py__", ad], turler, donusler.pop(), f"Python'un `{ad}` yapısı",
                             "atlas", ornekler=ornekler))
    return out


def taslari_ekle(birikim: Birikim, atlas: dict[str, Any] | None = None) -> int:
    """Atlastaki taşları birikime ekler (kalıcı yazmadan). Eklenen taş sayısını döner."""
    if atlas is None:
        # yalnızca kurulu atlası oku: kurmak saniyeler sürer, sohbetin ilk mesajını bekletmemeli
        # (atlas, Arboris ilk açıldığında arka planda bir kez kurulur: ``acikla.arka_planda_hazirla``)
        from dal.kod.acikla import hazir_atlas

        atlas = hazir_atlas()
        if atlas is None:
            return 0
    n = 0
    for p in taslar(atlas):
        if birikim.bul("kod", p.ad) is None:
            birikim.parcalar[(p.alan, p.ad)] = p  # kalıcı değil: atlas zaten saklı
            n += 1
    if n:
        birikim.surum += 1
    return n
