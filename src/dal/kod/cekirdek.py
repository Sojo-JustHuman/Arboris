"""Ortak çekirdek: dilden bağımsız kavramlar ve Dal'ın onlar hakkındaki kendi bilgisi.

Bir **kavram**, Dal'ın bildiği bir iştir: iki sayıyı toplamak, bir değeri çıktıya yazmak, bir
değeri döndürmek. Kavramın yuvaları vardır (``ifade``, ``ad``, ``blok``) ve Dal, kavramın bir
gözlemde ne üreteceğini kendi bilgisinden söyleyebilir (``beklenen``). Diller kavramları farklı
yazar; Dal hangi yazılışın hangi kavram olduğunu deneyerek bulur (``dal.kod.kesif``).

Programlar çekirdekte ağaç olarak durur: ``("kavram", yuva1, yuva2, …)``. Yapraklar:
``("sayi", 7)``, ``("metin", "abc")``, ``("liste", [1, 2])``, ``("ad", "x")``. Bloklar ağaç listesidir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: kod.cozucu, kod.derin, kod.diller, kod.kesif
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

IFADE, AD, BLOK = "ifade", "ad", "blok"


@dataclass(frozen=True, slots=True)
class Kavram:
    ad: str
    yuvalar: tuple[str, ...]
    deyim: bool  # True: kendi başına bir satır (yazdır, döndür, ata…); False: değer üreten ifade
    hesap: Callable[..., Any] | None = None  # ifadeler için Dal'ın beklediği değer


def _tam(*xs: Any) -> None:
    """Dal'ın çekirdeğinde sayı işlemleri yalnızca tam sayılarla yapılır: doğru/yanlış bir sayı değildir.
    (Python'da True - 2 = -1 çalışır ama bu Python'a özgü bir alışkanlıktır; çekirdek dilden bağımsızdır.)"""
    if not all(isinstance(x, int) and not isinstance(x, bool) for x in xs):
        raise TypeError("çekirdekte bu işlem tam sayı ister")


def _sayi(*xs: Any) -> None:
    """Toplama, çıkarma, çarpma, bölme ve karşılaştırma ondalıklı sayılarla da yapılır (2.5 + 1 = 3.5).
    Tam bölme, kalan ve sıra ise yalnızca tam sayıyla tanımlıdır."""
    if not all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in xs):
        raise TypeError("çekirdekte bu işlem sayı ister")


def _sayisal(f: Callable[[Any, Any], Any]) -> Callable[[Any, Any], Any]:
    def g(a: Any, b: Any) -> Any:
        _sayi(a, b)
        return f(a, b)
    return g


def _bol(a: Any, b: Any) -> float:
    """Gerçek bölme: sonuç her zaman ondalıklı sayıdır (6 / 2 = 3.0, 7 / 2 = 3.5). Sıfıra bölünmez."""
    _sayi(a, b)
    sonuc: float = a / b
    return sonuc


def _islem(f: Callable[[int, int], Any]) -> Callable[[Any, Any], Any]:
    def g(a: Any, b: Any) -> Any:
        _tam(a, b)
        return f(a, b)
    return g


def _topla(a: Any, b: Any) -> Any:
    if isinstance(a, list) and isinstance(b, list):
        return a + b  # liste ve metin birleştirme dilden bağımsız bir kavramdır
    if isinstance(a, str) and isinstance(b, str):
        return a + b
    _sayi(a, b)
    return a + b


def _indeks(a: Any, b: Any) -> Any:
    """Sıra 0'dan başlar ve listenin içinde olmalıdır. Python'daki eksi sıra (x[-1] = son eleman) Python'a
    özgüdür; çekirdekte yoktur."""
    _tam(b)
    if not isinstance(a, (list, str)) or not 0 <= b < len(a):
        raise IndexError("sıra listenin dışında")
    return a[b]


def _kucuk(a: Any, b: Any) -> bool:
    if isinstance(a, str) and isinstance(b, str):
        return a < b
    _sayi(a, b)
    return bool(a < b)


IFADELER = {
    "topla": Kavram("topla", (IFADE, IFADE), False, _topla),
    "cikar": Kavram("cikar", (IFADE, IFADE), False, _sayisal(lambda a, b: a - b)),
    "carp": Kavram("carp", (IFADE, IFADE), False, _sayisal(lambda a, b: a * b)),
    "bol_tam": Kavram("bol_tam", (IFADE, IFADE), False, _islem(lambda a, b: a // b)),
    "kalan": Kavram("kalan", (IFADE, IFADE), False, _islem(lambda a, b: a % b)),
    "esit": Kavram("esit", (IFADE, IFADE), False, lambda a, b: a == b),
    "kucuk": Kavram("kucuk", (IFADE, IFADE), False, _kucuk),
    "uzunluk": Kavram("uzunluk", (IFADE,), False, len),
    "indeks": Kavram("indeks", (IFADE, IFADE), False, _indeks),
    "bol": Kavram("bol", (IFADE, IFADE), False, _bol),
}
#: sonradan eklenen kavramlar: dillerde kimlikleri eskilerin arkasına eklenir, öğrenilmiş programlar bozulmaz
SONRADAN = ("bol",)

#: Dal'ın her kavram için kendi açıklaması (açıklama yazarken kullanılır; dilden bağımsız)
ANLAMLAR = {
    "topla": "iki değeri toplar", "cikar": "birinciden ikinciyi çıkarır", "carp": "iki değeri çarpar",
    "bol_tam": "birinciyi ikinciye böler, kesirli kısmı atar (aşağı yuvarlar)",
    "bol": "birinciyi ikinciye böler; sonuç ondalıklı sayıdır (7 / 2 = 3.5)", "kalan": "bölümden kalanı verir",
    "esit": "iki değer eşit mi diye bakar (doğru/yanlış)", "kucuk": "birinci ikinciden küçük mü diye bakar",
    "uzunluk": "listenin (ya da metnin) eleman sayısını verir", "indeks": "listenin verilen sıradaki elemanını alır (sıra 0'dan başlar)",
    "yazdir": "değeri çıktıya yazar", "dondur": "fonksiyonun sonucunu verir ve fonksiyonu bitirir",
    "ata": "bir değeri bir ada bağlar (değişkene yazar)", "eger": "koşul doğruysa içindeki satırları çalıştırır",
    "dongu": "içindeki satırları verilen sayı kadar, sayacı 0'dan başlatarak tekrarlar",
}
DEYIMLER = {
    "yazdir": Kavram("yazdir", (IFADE,), True),
    "dondur": Kavram("dondur", (IFADE,), True),
    "ata": Kavram("ata", (AD, IFADE), True),
    "eger": Kavram("eger", (IFADE, BLOK), True),
    "dongu": Kavram("dongu", (AD, IFADE, BLOK), True),
}
KAVRAMLAR = {**IFADELER, **DEYIMLER}
