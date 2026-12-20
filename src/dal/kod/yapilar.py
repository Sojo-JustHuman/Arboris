"""Yapılar: çözücünün genel arama (``dal.kod.derin``) için kullandığı küçük dil yapıları.

Her biri Python'un herkesçe bilinen bir yazılışıdır: süzme ``[v for v in x if …]``, dönüştürme
``[… for v in x]``, sayı dizisi ``range(n)``, baştan kesme ``x[:n]``… Programda hazır yapı (taş) gibi
durur: ``("parca", "py|-|:suz|", ("ad", "v"), koşul, liste)``. Böylece kod yazıcı, yorumlayıcı, birikim ve
Rust hızlandırıcısı onları ayrıca öğrenmeden taşır (Rust bilmediği taşı Python'a geri verir).

Anlamları burada, sınırlarıyla yazılıdır: eksi sıra yok, dizi uzunluğu sınırlı, doğru/yanlış sayı değil.
Bulunan her program yine gerçek Python'da doğrulanır; burada bir yanlış olsa orada görünürdü.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: kod.adim, kod.cozucu, kod.cumle, kod.derin, kod.kesif, kod.taslar
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

EN_UZUN_DIZI = 1_000


def _sayi_mi(*xs: Any) -> None:
    if not all(isinstance(x, int) and not isinstance(x, bool) for x in xs):
        raise TypeError("tam sayı gerekir")


def _mantik_mi(*xs: Any) -> None:
    if not all(isinstance(x, bool) for x in xs):
        raise TypeError("doğru/yanlış gerekir")


def _dizi_mi(x: Any) -> None:
    if not isinstance(x, (list, str)):
        raise TypeError("liste ya da metin gerekir")


def _aralik(n: Any) -> list[int]:
    _sayi_mi(n)
    if n > EN_UZUN_DIZI:
        raise ValueError("dizi çok uzun")
    return list(range(n))


def _birden(n: Any) -> list[int]:
    return [i + 1 for i in _aralik(n)]


def _ilk(x: Any, n: Any) -> Any:
    _dizi_mi(x)
    _sayi_mi(n)
    if n < 0:
        raise IndexError("eksi sayıda eleman alınmaz")
    return x[:n]


def _sonrasi(x: Any, n: Any) -> Any:
    _dizi_mi(x)
    _sayi_mi(n)
    if n < 0:
        raise IndexError("eksi sıradan başlanmaz")
    return x[n:]


def _son(x: Any) -> Any:
    _dizi_mi(x)
    return x[-1]


def _ters(x: Any) -> Any:
    _dizi_mi(x)
    return x[::-1]


def _icinde(a: Any, x: Any) -> bool:
    if isinstance(x, str) and not isinstance(a, str):
        raise TypeError("metnin içinde metin aranır")
    _dizi_mi(x)
    return any(type(a) is type(y) and a == y for y in x) if isinstance(x, list) else a in x


def _degil(a: Any) -> bool:
    _mantik_mi(a)
    return not a


def _ve(a: Any, b: Any) -> bool:
    _mantik_mi(a, b)
    return bool(a and b)


def _veya(a: Any, b: Any) -> bool:
    _mantik_mi(a, b)
    return bool(a or b)


def _bitistir(ayrac: Any, x: Any) -> str:
    if not isinstance(ayrac, str) or not isinstance(x, list) or not all(isinstance(y, str) for y in x):
        raise TypeError("metin listesi gerekir")
    return ayrac.join(x)


def _sayiya(x: Any) -> int:
    if not isinstance(x, str) or not x.isascii():
        raise TypeError("metin gerekir")
    return int(x)


def _ekle(x: Any, a: Any) -> list[Any]:
    if not isinstance(x, list):
        raise TypeError("liste gerekir")
    return [*x, a]


#: ad → (yazılış, hesap, açıklama)
YAPILAR: dict[str, tuple[str, Callable[..., Any], str]] = {
    "aralik": ("list(range({0}))", _aralik, "0'dan başlayıp sayıya kadar (o hariç) giden dizi"),
    "birden": ("list(range(1, {0} + 1))", _birden, "1'den sayıya kadar (o dahil) giden dizi"),
    "ilk": ("{0}[:{1}]", _ilk, "baştan verilen sayıda eleman"),
    "sonrasi": ("{0}[{1}:]", _sonrasi, "verilen sıradan sonuna kadar"),
    "son": ("{0}[-1]", _son, "son eleman"),
    "ters": ("{0}[::-1]", _ters, "tersten yazılışı"),
    "icinde": ("({0} in {1})", _icinde, "birincisi ikincisinin içinde mi"),
    "degil": ("(not {0})", _degil, "doğruyu yanlış, yanlışı doğru yapar"),
    "ve": ("({0} and {1})", _ve, "ikisi de doğru mu"),
    "veya": ("({0} or {1})", _veya, "en az biri doğru mu"),
    "bitistir": ("{0}.join({1})", _bitistir, "metinleri araya ayraç koyup birleştirir"),
    "ekle": ("({0} + [{1}])", _ekle, "listenin sonuna bir eleman ekler"),
    "sayiya": ("int({0})", _sayiya, "metindeki tam sayıyı okur"),
}
#: değişken bağlayan yapılar: (değişken, ifade ya da koşul, liste)
BAGLAYAN: dict[str, tuple[str, str]] = {
    "suz": ("[{0} for {0} in {2} if {1}]", "listeden koşulu tutan elemanları alır"),
    "don": ("[{1} for {0} in {2}]", "listenin her elemanına aynı işi yapar"),
}


def yapi_adi(ad: str) -> str:
    return f"py|-|:{ad}|"


def yapi_mi(tas: str) -> bool:
    return tas.startswith("py|-|:")


def _kisa(tas: str) -> str:
    return tas.split("|")[2][1:]


def yapi_yaz(tas: str, args: list[str]) -> str:
    ad = _kisa(tas)
    sablon = BAGLAYAN[ad][0] if ad in BAGLAYAN else YAPILAR[ad][0]
    return sablon.format(*args)


def yapi_anlat(tas: str) -> tuple[str, str]:
    """(örnek yazılış, ne yaptığı)."""
    ad = _kisa(tas)
    if ad in BAGLAYAN:
        return BAGLAYAN[ad][0].format("v", "…", "x"), BAGLAYAN[ad][1]
    return YAPILAR[ad][0].format("x", "n"), YAPILAR[ad][2]


def yapi_calistir(tas: str, args: list[Any], ifade: Callable[[Any], Any], ortam: dict[str, Any]) -> Any:
    """Yapıyı kafada çalıştırır. ``args`` değerlendirilmemiş ağaçlardır; ``ifade`` onları ``ortam``da değerlendirir."""
    ad = _kisa(tas)
    if ad in ("ve", "veya"):  # Python gibi: birincisi sonucu belirliyorsa ikincisine bakılmaz
        a = ifade(args[0])
        _mantik_mi(a)
        if a is (ad == "veya"):
            return a
    if ad not in BAGLAYAN:
        return YAPILAR[ad][1](*(ifade(a) for a in args))
    degisken, ic, liste = args[0][1], args[1], ifade(args[2])
    _dizi_mi(liste)
    if len(liste) > EN_UZUN_DIZI:
        raise ValueError("liste çok uzun")
    yok = object()
    eski = ortam.get(degisken, yok)
    out = []
    try:
        for v in liste:
            ortam[degisken] = v
            s = ifade(ic)
            if ad == "don":
                out.append(s)
            else:
                _mantik_mi(s)
                if s:
                    out.append(v)
    finally:
        if eski is yok:
            ortam.pop(degisken, None)
        else:
            ortam[degisken] = eski
    return out
