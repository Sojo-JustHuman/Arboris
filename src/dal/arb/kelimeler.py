"""Kelime okuyucu: yazıyı sayı, metin, ad, işaret ve açıklama parçalarına ayırır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: arb.hata
    Kullananlar: arb.cozumleyici, arb.komut, arb.yazici
"""
import json
import unicodedata
from dataclasses import dataclass
from decimal import Decimal

from .hata import DilHatasi

# Türkçe yazım -> İngilizce yazım. Parçanın değeri her zaman Türkçe yazımdır.
KELIMELER = {
    "yaz": "print", "eğer": "if", "değilse": "else", "her": "for", "içinde": "in",
    "adım": "step", "sürece": "while", "çık": "break", "atla": "continue",
    "fonksiyon": "function", "dön": "return", "gerekir": "requires", "örnek": "example", "özellik": "property", "izin": "allow",
    "doğru": "true", "yanlış": "false", "boş": "none", "ve": "and", "veya": "or",
    "değil": "not", "belirsiz": "unknown", "belirsizse": "unsure",
}
HAZIR = {
    "uzunluk": "length", "topla": "sum", "ekle": "append", "süz": "filter", "eşle": "map", "büyük_harf": "upper",
    "küçük_harf": "lower", "yakın": "close", "belirsiz_mi": "is_unknown", "nereden": "origin", "yol": "path", "dokunuş": "touches", "sırala": "sort", "fonksiyon_bilgisi": "function_info",
    "fonksiyon_ara": "find_function",
}


def _iki_dil(sozluk):
    return {yazim: tr for tr, en in sozluk.items() for yazim in (tr, en)}


_KELIME = _iki_dil(KELIMELER)
_HAZIR = _iki_dil(HAZIR)

RAKAMLAR = "0123456789"
HARFLER = frozenset(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "çğıöşüÇĞİÖŞÜâîûÂÎÛ_"
)
AD_KARAKTERLERI = HARFLER | frozenset(RAKAMLAR)
# Uzun işaretler önce denenir.
ISARETLER = ("..<", "+=", "-=", "*=", "/=", "**", "//", "==", "!=", "<=", ">=", "->", "..",
             "+", "-", "*", "/", "%", "(", ")", "[", "]", ",", ":", "=", "<", ">")
KACISLAR = {'"': '"', "\\": "\\", "n": "\n", "t": "\t", "{": "{", "}": "}"}


@dataclass(frozen=True)
class Parca:
    tur: str        # sayı, metin, ad, kelime, hazır, işaret, açıklama
    deger: object   # metin parçasında: (("yazı", str) | ("ifade", str, sütun), ...)
    yazim: str      # kaynaktaki hâli
    satir: int
    sutun: int


def _hata(mesaj, satir, sutun, **alanlar):
    return DilHatasi("yazım", mesaj, satir=satir, sutun=sutun, **alanlar)


def oku_parcalar(kaynak):
    kaynak = unicodedata.normalize("NFC", kaynak.removeprefix("\ufeff"))
    kaynak = kaynak.replace("\r\n", "\n").replace("\r", "\n")
    parcalar = []
    for no, satir in enumerate(kaynak.split("\n"), 1):
        _satiri_oku(satir, no, parcalar)
    return parcalar


def _satiri_oku(satir, no, parcalar):
    girinti = satir[:len(satir) - len(satir.lstrip(" \t"))]
    if "\t" in girinti and len(girinti) < len(satir):
        raise _hata("satır başında sekme kullanılamaz.", no, girinti.index("\t") + 1,
                    beklenen="boşluk", bulunan="sekme",
                    duzeltme="her blok düzeyi için 4 boşluk yazın.")
    i = 0
    while i < len(satir):
        c = satir[i]
        if c in " \t":
            i += 1
            continue
        bas = i
        if c == "#":
            tur, deger, i = "açıklama", satir[i + 1:], len(satir)
        elif c == '"':
            tur = "metin"
            deger, i = _metin_oku(satir, i, no)
        elif c in RAKAMLAR:
            tur = "sayı"
            deger, i = _sayi_oku(satir, i, no)
        elif c in HARFLER:
            while i < len(satir) and satir[i] in AD_KARAKTERLERI:
                i += 1
            ad = satir[bas:i]
            if ad in _KELIME:
                tur, deger = "kelime", _KELIME[ad]
            elif ad == "_":
                tur, deger = "işaret", ad  # süz ve eşle içinde o anki eleman
            elif ad in _HAZIR:
                tur, deger = "hazır", _HAZIR[ad]
            else:
                tur, deger = "ad", ad
        elif c == "." and satir[i + 1:i + 2] in HARFLER and i and not satir[i - 1].isspace():
            tur, deger, i = "işaret", c, i + 1  # nokta ile çağrı: a.süz(...)
        else:
            for isaret in ISARETLER:
                if satir.startswith(isaret, i):
                    break
            else:
                raise _isaret_hatasi(c, no, i + 1)
            tur, deger, i = "işaret", isaret, i + len(isaret)
        parcalar.append(Parca(tur, deger, satir[bas:i], no, bas + 1))


def _isaret_hatasi(c, satir, sutun):
    if c == ".":
        return _hata("beklenmeyen nokta.", satir, sutun,
                     beklenen="sayı ya da fonksiyon çağrısı", bulunan=".",
                     duzeltme="ondalıklı sayıda noktadan önce rakam yazın (0.5); çağrıda noktanın yanında boşluk olmaz (a.topla()).")
    gorunen = c if c.isprintable() else f"görünmeyen işaret U+{ord(c):04X}"
    if c == ";":
        duzeltme = "her komutu ayrı satıra yazın."
    elif c == "'":
        duzeltme = 'metinler çift tırnakla yazılır: "..."'
    elif c == "!":
        duzeltme = "olumsuzluk için değil (not), eşit değil için != yazın."
    elif c.isalpha():
        duzeltme = "adlarda yalnız İngiliz ve Türkçe harfleri, rakam ve _ kullanılır."
    else:
        duzeltme = "bu işareti silin."
    return _hata(f"tanınmayan işaret: {gorunen}", satir, sutun,
                 beklenen="dilin bir işareti, ad, sayı ya da metin", bulunan=gorunen,
                 duzeltme=duzeltme)


def _rakamlari_gec(satir, i):
    while i < len(satir) and satir[i] in RAKAMLAR:
        i += 1
    return i


def _sayi_oku(satir, bas, no):
    i = _rakamlari_gec(satir, bas)
    ondalik = False
    # "1..5" aralıktır; tek nokta ondalık ayırıcıdır.
    if satir[i:i + 1] == "." and satir[i + 1:i + 2] != ".":
        son = _rakamlari_gec(satir, i + 1)
        if son == i + 1:
            tam = satir[bas:i]
            raise _hata(f"sayı yanlış yazılmış: {tam}.", no, bas + 1,
                        beklenen="noktadan sonra rakam", bulunan=f"{tam}.",
                        duzeltme=f"{tam} ya da {tam}.0 yazın.")
        ondalik, i = True, son
    if i < len(satir) and satir[i] in HARFLER:
        son = i
        while son < len(satir) and satir[son] in AD_KARAKTERLERI:
            son += 1
        raise _hata(f"sayı yanlış yazılmış: {satir[bas:son]}", no, bas + 1,
                    beklenen="sayıdan sonra boşluk ya da işleç", bulunan=satir[bas:son],
                    duzeltme="ad rakamla başlayamaz; sayı ile ad arasına işleç koyun.")
    if not ondalik:
        # int(Decimal) çok uzun sayılarda da çalışır; int(str) 4300 basamakta durur.
        return int(Decimal(satir[bas:i])), i
    sayi = float(satir[bas:i])
    if sayi == float("inf"):
        raise _hata("ondalıklı sayı çok büyük.", no, bas + 1,
                    beklenen="64 bitlik ondalıklı sayıya sığan değer",
                    bulunan=f"{i - bas} karakterlik sayı",
                    duzeltme="daha küçük bir sayı ya da noktasız tam sayı yazın.")
    return sayi, i


def _metin_oku(satir, bas, no):
    parcalar, yazi = [], []
    i = bas + 1
    while i < len(satir):
        c = satir[i]
        if c == '"':
            if yazi or not parcalar:
                parcalar.append(("yazı", "".join(yazi)))
            return tuple(parcalar), i + 1
        if c == "\\":
            sonraki = satir[i + 1:i + 2]
            if not sonraki:
                break
            if sonraki not in KACISLAR:
                raise _hata(f"tanınmayan kaçış: \\{sonraki}", no, i + 1,
                            beklenen='\\" \\\\ \\n \\t \\{ \\}', bulunan=f"\\{sonraki}",
                            duzeltme="düz \\ için \\\\ yazın.")
            yazi.append(KACISLAR[sonraki])
            i += 2
        elif c == "{":
            if yazi:
                parcalar.append(("yazı", "".join(yazi)))
                yazi = []
            ifade, son = _ifade_oku(satir, i, no)
            parcalar.append(("ifade", ifade, i + 2))
            i = son
        elif c == "}":
            raise _hata("metinde eşi olmayan }.", no, i + 1,
                        beklenen="{ ya da \\}", bulunan="}",
                        duzeltme="düz } için \\} yazın.")
        else:
            yazi.append(c)
            i += 1
    raise _hata("tırnak kapanmamış.", no, bas + 1, beklenen='"', bulunan="satır sonu",
                duzeltme='metnin sonuna " koyun.')


def _ifade_oku(satir, bas, no):
    """Metin içindeki {ifade}: kaynağını ve } sonrasını verir."""
    i = bas + 1
    while i < len(satir) and satir[i] not in '{}"':
        i += 1
    if i == len(satir) or satir[i] != "}":
        bulunan = {"{": "{", '"': "tırnak"}[satir[i]] if i < len(satir) else "satır sonu"
        raise _hata("süslü parantez kapanmamış.", no, bas + 1,
                    beklenen="}", bulunan=bulunan,
                    duzeltme="} ekleyin; süslü parantezin içine tırnak yazılamaz, "
                             "düz { için \\{ yazın.")
    ifade = satir[bas + 1:i]
    if not ifade.strip():
        raise _hata("süslü parantezin içi boş.", no, bas + 1,
                    beklenen="ifade", bulunan="}",
                    duzeltme="içine bir ifade yazın; düz süslü parantez için \\{ \\} kullanın.")
    return ifade, i + 1


def dokum(parcalar):
    """--kelimeler çıktısı: her parça için "satır:sütun tür değer"."""
    for p in parcalar:
        if p.tur == "metin":
            deger = " ".join(
                "{%s}" % b[1] if b[0] == "ifade" else json.dumps(b[1], ensure_ascii=False)
                for b in p.deger)
        elif p.tur == "açıklama":
            deger = json.dumps(p.deger, ensure_ascii=False)
        elif p.tur == "sayı":
            deger = p.yazim
        else:
            deger = p.deger
        yield f"{p.satir}:{p.sutun} {p.tur} {deger}"
