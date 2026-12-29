"""Kalıp: Arboris'in hafızasında karşılığı olmayan bir işlemi kendi başına öğrenmesi.

``x ** 2`` gibi tanınmayan bir işlem görülünce içindeki değişen yerler boşaltılır: ``_0 ** 2``. Bu kalıp programda
hazır yapı (taş) gibi durur ve hesabını Python yapar. Hangi işlemin geldiği hiçbir yerde yazılı değildir; yarın başka
bir işlem gelirse aynı yoldan girer. Çevrilen programın doğruluğuna yine asıl fonksiyonla karşılaştırma karar verir.

Bir işlemin nereye kadar güvenli olduğu da elle yazılmaz: kalıp kum havuzunda giderek büyüyen girdilerle denenir,
sonucun büyüdüğü ya da sürenin bittiği yerden önceki basamak sınır olur ve kalıbın adında taşınır:
``py|=|<kalıp>|<en büyük sayı>,<en uzun dizi>`` (sayıda 0: denenen en büyük sayıda da büyümedi).

Kapalı olanlar bilgi değil güvenlik sınırıdır (``atlas.DISARIDA`` gibi): dışarıyla konuşan ve kod çalıştıran adlar,
alt çizgiyle başlayan metotlar, girdisini değiştiren işlemler. Hafızadan gelen kalıp da çalışmadan önce aynı elekten geçer.

Değerlerin türüyle saklanması: ``dal.core.degerler``.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.degerler, kod.atlas, kod.kum_havuzu
    Kullananlar: kod.aktar, kod.taslar
"""

from __future__ import annotations

import ast
import builtins
import json
from collections.abc import Callable
from functools import lru_cache
from string import Formatter
from typing import Any

from dal.core.degerler import taninir
from dal.kod.atlas import DISARIDA

ONEK = "py|=|"
#: atlasın "deneyle öğrenilemez" ya da gereksiz diye bıraktığı ama yalnızca hesap yapan adlar
_YALNIZ_HESAP = {"ascii", "bin", "chr", "hex", "oct", "ord"}
_KAPALI_METOT = {"format", "format_map"}  # yazının içinden nesnelerin iç alanlarına ulaşabilir: bkz. ``_duz_yazi``
#: ``a or b``: ikisi de hesaplanır; Python'un bakmayacağı yer hata verirse sonuç yanlış olmaz, hata sayılır
_KOK = (ast.BinOp, ast.UnaryOp, ast.Compare, ast.Call, ast.Tuple, ast.List, ast.Set, ast.Dict, ast.Constant,
        ast.Subscript, ast.JoinedStr, ast.BoolOp)
#: kendisi değer olmayan, içindekine bakılan düğümler
_ZARF = (ast.keyword, ast.Slice, ast.FormattedValue)
EN_COK_BOSLUK = 8
#: basamaklar onar onar çıkar: büyüyen işlem bir sonraki adımda belleği doldurmadan yakalanır. 10**7'de de büyümeyen
#: işlem sayıyla orantılı büyümüyordur; ondan sonra atlanabilir.
SAYILAR = (10, 100, 1_000, 10_000, 100_000, 10**6, 10**7, 10**9, 10**12)
DIZILER = (10, 100, 1_000, 10_000)
#: denemede bundan büyük sonuç "büyüyor" demektir: sayıda ikilik basamak, dizide eleman
EN_BUYUK, EN_UZUN = 100_000, 2_000_000


class Kapali(Exception):
    """Kalıp yapılmayan ya da güvenli sınırı bulunamayan işlem."""


def kalip_mi(ad: str) -> bool:
    return ad.startswith(ONEK)


def _duz_yazi(f: ast.Attribute) -> bool:
    """``'{} {ad}'.format``: yazı belli ve yalnız verilen değerleri yerine koyuyor (``{0.x}`` ya da ``{0[x]}`` yok)."""
    if f.attr != "format" or not isinstance(f.value, ast.Constant) or not isinstance(f.value.value, str):
        return False
    try:
        yerler = [(alan or "", bicim or "") for _, alan, bicim, _ in Formatter().parse(f.value.value)]
    except ValueError:
        return False
    return all((not alan or alan.isalnum()) and "{" not in bicim for alan, bicim in yerler)


def bosalt(d: ast.expr) -> tuple[str, list[ast.expr]]:
    """(kalıbın yazısı, boşaltılan yerlerdeki ifadeler). Sabitler kalıpta kalır: ``x ** 2`` ile ``x ** y`` aynı
    hızla büyümez."""
    if not isinstance(d, _KOK) or (isinstance(d, ast.Compare) and len(d.ops) != 1):
        raise Kapali(ast.unparse(d))
    kok = ast.parse(ast.unparse(d), mode="eval").body  # verilen ağaç değişmesin
    cikan: list[ast.expr] = []

    def bosluk(x: ast.expr) -> ast.expr:
        try:
            ast.literal_eval(x)
            return x
        except (ValueError, TypeError, SyntaxError):
            cikan.append(x)
            return ast.Name(f"_{len(cikan) - 1}", ast.Load())

    def ic(x: ast.AST, ust: ast.AST) -> ast.AST:
        if isinstance(x, _ZARF) or (isinstance(x, ast.JoinedStr) and isinstance(ust, ast.FormattedValue)):
            return gez(x)
        if isinstance(x, ast.Starred):
            raise Kapali(ast.unparse(x))
        return bosluk(x) if isinstance(x, ast.expr) else x

    def gez(x: ast.AST) -> ast.AST:
        for alan, deger in ast.iter_fields(x):
            if isinstance(deger, list):
                setattr(x, alan, [ic(y, x) if isinstance(y, ast.AST) else y for y in deger])
            elif isinstance(deger, ast.AST):
                setattr(x, alan, ic(deger, x))
        return x

    if isinstance(kok, ast.Call):
        f = kok.func
        if isinstance(f, ast.Attribute) and not f.attr.startswith("_") and (
                f.attr not in _KAPALI_METOT or _duz_yazi(f)):
            f.value = bosluk(f.value)
        elif not (isinstance(f, ast.Name) and callable(getattr(builtins, f.id, None)) and not f.id.startswith("_")
                  and f.id not in DISARIDA - _YALNIZ_HESAP):
            raise Kapali(ast.unparse(f))
        kok.args = [ic(x, kok) for x in kok.args]  # type: ignore[misc]
        for k in kok.keywords:
            gez(k)
    else:
        gez(kok)
    if len(cikan) > EN_COK_BOSLUK:
        raise Kapali("çok parçalı bir işlem")
    return ast.unparse(kok), cikan


def adlandir(yazi: str) -> str:
    """Kalıbın hafızadaki adı; sınırı burada denenerek bulunur. Güvenli sınırı yoksa ``Kapali``."""
    s = _sinir(yazi)
    if s is None:
        raise Kapali(yazi)
    return f"{ONEK}{yazi}|{s[0]},{s[1]}"


def kalip_coz(ad: str) -> tuple[str, int, int]:
    """Addan (kalıbın yazısı, en büyük sayı, en uzun dizi)."""
    yazi, sinir = ad[len(ONEK):].rsplit("|", 1)
    sayi, dizi = sinir.split(",")
    return yazi, int(sayi), int(dizi)


@lru_cache(maxsize=1024)
def _derle(ad: str) -> tuple[Callable[..., Any], int, int]:
    yazi, sayi, dizi = kalip_coz(ad)
    d = ast.parse(yazi, mode="eval").body
    if bosalt(d)[0] != yazi:  # tek işlem değil ya da boşluk dışında bir ad var
        raise Kapali(yazi)
    n = len(bosalt(d)[1])
    f: Callable[..., Any] = eval(compile(f"lambda {', '.join(f'_{i}' for i in range(n))}: {yazi}", "<kalıp>", "eval"))
    return f, sayi, min(dizi, DIZILER[-1])


def kalip_calistir(ad: str, args: list[Any]) -> Any:
    """Kalıbı denendiği sınırın içinde çalıştırır; dışında kalan girdi hata sayılır."""
    f, sayi, dizi = _derle(ad)
    for a in args:
        if isinstance(a, int) and (abs(a) > sayi if sayi else a.bit_length() > EN_BUYUK):
            raise ValueError("denediğim sınırın dışında")
        if isinstance(a, (str, list, tuple, set, dict)) and len(a) > dizi:
            raise ValueError("denediğim sınırın dışında")
    sonuc = f(*args)
    if not taninir(sonuc) or (isinstance(sonuc, (str, list, tuple, set, dict)) and len(sonuc) > DIZILER[-1]):
        raise TypeError("tanımadığım ya da çok uzun bir değer")
    return sonuc


def kalip_yaz(ad: str, args: list[str]) -> str:
    """Kalıbın Python yazılışı; öncelik parantezleri ağaçtan gelir."""
    class Doldur(ast.NodeTransformer):
        def visit_Name(self, x: ast.Name) -> ast.expr:
            return ast.parse(args[int(x.id[1:])], mode="eval").body if x.id[1:].isdigit() and x.id[0] == "_" else x

    d = Doldur().visit(ast.parse(kalip_coz(ad)[0], mode="eval").body)
    return f"({ast.unparse(d)})" if isinstance(d, (ast.BinOp, ast.UnaryOp, ast.Compare, ast.BoolOp)) else ast.unparse(d)


def kalip_goster(ad: str) -> str:
    """İnsana gösterilen hâli: ``a ** 2``."""
    return kalip_yaz(ad, list("abcdefgh"))


# --- sınırı deneyerek bulma ---

_DENEME = '''
def f():
    import itertools
    def boy(v):
        if isinstance(v, (bool, float)) or v is None: return 1
        if isinstance(v, int): return v.bit_length() * {oran}
        if isinstance(v, str): return len(v)
        if isinstance(v, dict): return sum(boy(k) + boy(x) for k, x in v.items())
        if isinstance(v, (list, tuple, set)): return len(v) if len(v) > {en} else len(v) + sum(map(boy, v))
        return -1
    g = lambda {adlar}: {kalip}
    calisan, son = 0, [0, 0]
    for hangi, n, m in {basamaklar}:
        tek = [n, -n, 0, 1, None, "a", "", "a" * m, [1] * m, ["a"] * m]
        if not calisan:  # ilk basamakta türlerin hepsi; büyümeyi yukarıdakiler gösterir
            tek += [1.5, "7" * m, [], [2, 1, 3], [[1]] * 2, *((1,) * k for k in range(1, 7))]
        if {bosluk} > 3:
            secimler = [[x] * {bosluk} for x in tek]
        else:
            secimler = itertools.product(tek, repeat={bosluk})
        for s in secimler:
            s = [list(x) if isinstance(x, list) else x for x in s]
            once = repr(s)
            try:
                v = g(*s)
            except MemoryError:
                return [calisan, *son]
            except Exception:
                continue
            finally:
                if repr(s) != once: return ["değiştirir", 0, 0]
            if boy(v) < 0: continue
            if boy(v) > {en}: return [calisan, *son]
            calisan += 1
        son[hangi] = n if hangi == 0 else m
    return [calisan, *son]
'''


def _dene(yazi: str, basamaklar: list[tuple[int, int, int]], sure: float) -> list[Any] | None:
    from dal.kod.kum_havuzu import calistir

    n = len({x.id for x in ast.walk(ast.parse(yazi, mode="eval")) if isinstance(x, ast.Name) and x.id[0] == "_"})
    kod = _DENEME
    for ad, v in (("adlar", ", ".join(f"_{i}" for i in range(n))), ("basamaklar", repr(basamaklar)), ("bosluk", str(n)),
                  ("oran", str(EN_UZUN // EN_BUYUK)), ("en", str(EN_UZUN)), ("kalip", yazi)):  # kalıp en son: içinde { olabilir
        kod = kod.replace("{" + ad + "}", v)
    g = calistir(kod, sure=sure)
    s: list[Any] | None = json.loads(g.deger) if g.deger and not g.hata else None
    return s


@lru_cache(maxsize=1024)
def _sinir(yazi: str) -> tuple[int, int] | None:
    """(en büyük sayı, en uzun dizi) ya da None: hiç çalışmadı, girdisini değiştiriyor ya da en küçükte bile büyüyor."""
    sinir: list[int] = []
    for hangi, basamaklar in enumerate((SAYILAR, DIZILER)):
        plan = [(hangi, n, 10) if hangi == 0 else (hangi, 10, n) for n in basamaklar]
        s = _dene(yazi, plan, 4.0)
        if s is None:  # süre bitti: hangi basamakta olduğu tek tek denenerek bulunur
            son, calisan = 0, 0
            for b in plan:
                t = _dene(yazi, [b], 1.5)
                if t is None or isinstance(t[0], str) or not t[1 + hangi]:
                    break
                son, calisan = b[1 + hangi], calisan + t[0]
            s = [calisan, son, son]
        if isinstance(s[0], str) or not s[0] or not s[1 + hangi]:
            return None
        sinir.append(s[1 + hangi])
    return (0 if sinir[0] == SAYILAR[-1] else sinir[0]), sinir[1]
