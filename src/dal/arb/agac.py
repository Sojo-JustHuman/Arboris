"""Program ağacı. Düğümler okunur ve değiştirilir; eşitlikte yer bilgisi sayılmaz.

Ağaçtaki adlar hangi dilde yazılmış olursa olsun aynıdır: anahtar kelimeler,
hazır fonksiyonlar, türler ve izinler Türkçe yazımlarıyla tutulur.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: arb.calistirici, arb.cozumleyici, arb.islemler, arb.yazici, arb.yol
"""
from dataclasses import dataclass, field, fields, is_dataclass

TURLER = {"sayı": "number", "metin": "text", "mantık": "bool", "liste": "list", "boş": "none"}
IZINLER = {"dosya_oku": "read_file", "dosya": "file", "internet": "internet"}
SONUC = ("sonuç", "result")  # yalnız "özellik" satırında özel ad


@dataclass
class Dugum:
    satir: int = field(default=0, kw_only=True, compare=False)
    sutun: int = field(default=0, kw_only=True, compare=False)
    yukseklik: int = field(default=1, kw_only=True, compare=False, repr=False)


# --- ifadeler ---

@dataclass
class Sabit(Dugum):
    tur: str       # tam, ondalık, mantık, boş, belirsiz (1, 1.0 ve doğru karışmasın)
    deger: object


@dataclass
class Metin(Dugum):
    parcalar: list  # düz yazı (str) ve {ifade} düğümleri


@dataclass
class Ad(Dugum):
    ad: str


@dataclass
class BuEleman(Dugum):
    """süz ve eşle içindeki "_"."""


@dataclass
class Liste(Dugum):
    ogeler: list


@dataclass
class Sira(Dugum):
    liste: Dugum
    sira: Dugum


@dataclass
class Cagri(Dugum):
    ad: str
    girdiler: list
    hazir: bool = False


@dataclass
class Tekli(Dugum):
    islec: str     # "-" ya da "değil"
    sag: Dugum


@dataclass
class Ikili(Dugum):
    islec: str     # + - * / // % ** == != < > <= >= ve veya
    sol: Dugum
    sag: Dugum


@dataclass
class Aralik(Dugum):
    bas: Dugum
    son: Dugum
    son_haric: bool = False
    adim: Dugum | None = None


# --- komutlar ---

@dataclass
class Yaz(Dugum):
    ifade: Dugum


@dataclass
class Ata(Dugum):
    hedef: Dugum   # Ad ya da Sira
    ifade: Dugum
    tur: str | None = None


@dataclass
class CagriKomutu(Dugum):
    cagri: Cagri


@dataclass
class Kol(Dugum):
    kosul: Dugum
    govde: list


@dataclass
class Eger(Dugum):
    kollar: list                 # "eğer" ve "değilse eğer" kolları
    degilse: list | None = None
    belirsizse: list | None = None


@dataclass
class Her(Dugum):
    degisken: str
    dizi: Dugum
    govde: list


@dataclass
class Surece(Dugum):
    kosul: Dugum
    govde: list


@dataclass
class Cik(Dugum):
    pass


@dataclass
class Atla(Dugum):
    pass


@dataclass
class Don(Dugum):
    ifade: Dugum | None = None


@dataclass
class Girdi(Dugum):
    ad: str
    tur: str | None = None


@dataclass
class Ornek(Dugum):
    girdiler: list
    sonuc: Dugum


@dataclass
class Fonksiyon(Dugum):
    ad: str
    girdiler: list
    cikti_turu: str | None
    gerekir: list
    ornekler: list
    ozellikler: list
    izinler: list
    govde: list


@dataclass
class Program(Dugum):
    izinler: list
    komutlar: list


def cocuklar(dugum):
    """Doğrudan alt düğümler, yazılış sırasıyla."""
    for alan in fields(dugum):
        deger = getattr(dugum, alan.name)
        for oge in deger if isinstance(deger, list) else (deger,):
            if is_dataclass(oge):
                yield oge


def gez(dugum):
    """Düğümün kendisi ve altındaki bütün düğümler."""
    yigin = [dugum]
    while yigin:
        d = yigin.pop()
        yield d
        yigin.extend(reversed(list(cocuklar(d))))
