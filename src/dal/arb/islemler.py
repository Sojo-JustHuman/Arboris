"""İşlemler ve hazır fonksiyonlar: değer alır, değer verir.

Çalıştırıcı da yol da aynı işlemleri kullanır; bu yüzden ikisi farklı sonuç veremez.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: arb.agac, arb.degerler, arb.hata
    Kullananlar: arb.calistirici, arb.yol
"""
import math
import operator

from . import agac as A
from .degerler import BELIRSIZ, sayi_mi, tur_adi, yakin, yazi
from .hata import DilHatasi

EN_BUYUK_US = 1_000_000  # ** sonucu en çok bu kadar ikilik basamak

ADLAR = {
    A.Ad: "değişken", A.Ata: "atama", A.BuEleman: "_", A.Sira: "sıra ile alma",
    A.Eger: "eğer", A.Her: "her döngüsü", A.Surece: "sürece döngüsü", A.Cik: "çık",
    A.Atla: "atla", A.Don: "dön", A.Fonksiyon: "fonksiyon", A.CagriKomutu: "fonksiyon çağrısı",
}


def hata(tur, mesaj, dugum, beklenen, bulunan, duzeltme):
    return DilHatasi(tur, mesaj, dugum.satir or None, dugum.sutun or None,
                     beklenen=beklenen, bulunan=bulunan, duzeltme=duzeltme)


def eksik(dugum, ne):
    return hata("eksik", f"{ne} henüz çalıştırılamıyor.", dugum,
                "çalışan bir parça (docs/ARB_DILI.md)", ne,
                "bu parçanın görevi bitene kadar programı --ağaç ile yalnız okutun.")


def tur_hatasi(dugum, ad, beklenen, deger):
    return hata("tür", f"{ad} burada {beklenen} ister.", dugum, beklenen, tur_adi(deger),
                f"{beklenen} yazın.")


# --- hesap ---

def _bol(a, b):
    if type(a) is int and type(b) is int and a % b == 0:
        return a // b
    return a / b


def _us(a, b):
    if type(a) is int and type(b) is int and b > 0 and abs(a) > 1 and a.bit_length() * b > EN_BUYUK_US:
        raise OverflowError
    return a ** b


HESAP = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": _bol,
         "//": operator.floordiv, "%": operator.mod, "**": _us}
SIRALAMA = {"<": operator.lt, ">": operator.gt, "<=": operator.le, ">=": operator.ge}


def _buyuk(dugum):
    return hata("hesap", "sonuç ondalıklı sayıya sığmayacak kadar büyük.", dugum,
                "64 bitlik sayıya sığan sonuç", "taşma", "daha küçük sayılar kullanın.")


def _guvenli(dugum, islem, *girdiler):
    """Hesabı yapar; taşma, sıfıra bölme ve sayı olmayan sonuç dil hatası olur."""
    try:
        sonuc = islem(*girdiler)
    except OverflowError:
        raise _buyuk(dugum) from None
    except ZeroDivisionError:
        raise hata("hesap", "sıfıra bölünemez.", dugum, "sıfırdan farklı bölen", "0",
                   "bölen sıfır olmasın diye önce eğer ile bakın.") from None
    if type(sonuc) is complex:
        raise hata("hesap", "eksi sayının kesirli üssü bir sayı değildir.", dugum,
                   "sıfır ya da artı sayı", "eksi sayı", "üssü tam sayı yapın.")
    if type(sonuc) is float and not math.isfinite(sonuc):
        raise _buyuk(dugum)
    return sonuc


def hesap(dugum, ad):
    """İki sayı üstünde hesap; + iki metni de birleştirir. Biri belirsizse sonuç belirsiz."""
    islem = HESAP[ad]

    def uygula(a, b):
        if type(a) in (int, float) and type(b) in (int, float):
            return _guvenli(dugum, islem, a, b)
        if ad == "+" and all(x is BELIRSIZ or type(x) is str for x in (a, b)):
            return BELIRSIZ if BELIRSIZ in (a, b) else a + b
        for deger in (a, b):
            if deger is not BELIRSIZ and not sayi_mi(deger):
                duzeltme = ('metne değer koymak için "{x}" yazın.' if type(deger) is str
                            else "iki yana da sayı yazın.")
                raise hata("tür", f"{ad} burada sayı ister.", dugum, "sayı", tur_adi(deger), duzeltme)
        return BELIRSIZ
    return uygula


def siralama(dugum, ad):
    islem = SIRALAMA[ad]

    def uygula(a, b):
        for deger in (a, b):
            if deger is not BELIRSIZ and not sayi_mi(deger):
                raise tur_hatasi(dugum, ad, "sayı", deger)
        return BELIRSIZ if a is BELIRSIZ or b is BELIRSIZ else islem(a, b)
    return uygula


def esit(a, b):
    """doğru, yanlış ya da belirsiz. Türleri farklı değerler eşit değildir."""
    if a is BELIRSIZ or b is BELIRSIZ:
        return BELIRSIZ
    if type(a) is list and type(b) is list:
        if len(a) != len(b):
            return False
        sonuclar = [esit(x, y) for x, y in zip(a, b)]
        if any(s is False for s in sonuclar):
            return False
        return BELIRSIZ if any(s is BELIRSIZ for s in sonuclar) else True
    return tur_adi(a) == tur_adi(b) and a == b


def degili(deger):
    return BELIRSIZ if deger is BELIRSIZ else not deger


def mantik_denetle(dugum, ad, deger):
    if type(deger) is not bool and deger is not BELIRSIZ:
        raise tur_hatasi(dugum, ad, "doğru ya da yanlış", deger)
    return deger


def mantik(ad, a, b):
    """ve / veya: sonuç bir yandan kesinse bilinir, değilse belirsizdir."""
    kesen = ad == "veya"  # "veya"yı doğru, "ve"yi yanlış tek başına bitirir
    if a is kesen or b is kesen:
        return kesen
    return BELIRSIZ if a is BELIRSIZ or b is BELIRSIZ else not kesen


def ikili(d):
    """ve / veya dışındaki iki yanlı işlemler: (a, b) -> değer."""
    if d.islec in HESAP:
        return hesap(d, d.islec)
    if d.islec in SIRALAMA:
        return siralama(d, d.islec)
    if d.islec == "==":
        return esit
    if d.islec == "!=":
        return lambda a, b: degili(esit(a, b))
    raise eksik(d, f"{d.islec} işleci")


def tekli(d):
    if d.islec == "değil":
        return lambda a: degili(mantik_denetle(d, "değil", a))

    def eksi(a):
        if a is BELIRSIZ:
            return BELIRSIZ
        if not sayi_mi(a):
            raise hata("tür", "eksi işareti yalnız sayının önüne konur.", d,
                       "sayı", tur_adi(a), "- işaretini silin ya da sayı yazın.")
        return -a
    return eksi


def tam_sayi(deger):
    """2 ve 2.0 -> 2; tam olmayan değer -> None."""
    if type(deger) is int:
        return deger
    return int(deger) if type(deger) is float and deger.is_integer() else None


def sirayla_al(d):
    def al(liste, sira):
        if type(liste) is not list:
            raise tur_hatasi(d, "[ ]", "liste", liste)
        if sira is BELIRSIZ:
            raise hata("belirsiz", "liste sırası belirsiz.", d, "tam sayı", "belirsiz",
                       "önce belirsiz_mi ile bakın.")
        no = tam_sayi(sira)
        if no is None:
            raise tur_hatasi(d, "liste sırası", "tam sayı", sira)
        if not 0 <= no < len(liste):
            raise hata("sıra", f"listede {yazi(sira)} sırası yok.", d,
                       f"0 ile {len(liste) - 1} arası" if liste else "dolu bir liste",
                       yazi(sira), "sıralar 0'dan başlar; uzunluk ile bakın.")
        return liste[no]
    return al


def birlestir(degerler):
    """Metnin parçaları: "{n} iyi"."""
    return "".join(map(yazi, degerler))


# --- hazır fonksiyonlar ---
# İşin kendisi (_topla, _sirala ...) denetimden ayrıdır; "dokunuş" yalnız işin kendisini izler.

def _topla(liste):
    toplam = 0
    for x in liste:
        toplam = toplam + x
    return toplam


def _ekle(liste, x):
    yeni = list(iter(liste))
    yeni.append(x)
    return yeni


def _sirala(liste):
    return sorted(iter(liste))


BUYUK, KUCUK = str.maketrans("iı", "İI"), str.maketrans("İI", "iı")


def _buyuk_harf(metin):
    return metin.translate(BUYUK).upper()


def _kucuk_harf(metin):
    return metin.translate(KUCUK).lower()


# ad -> (iş, girdi türleri). None: her tür. "sayılar": sayı listesi.
HAZIR_ISLER = {
    "uzunluk": (len, ("metin ya da liste",)),
    "topla": (_topla, ("sayılar",)),
    "sırala": (_sirala, ("sayılar",)),
    "ekle": (_ekle, ("liste", None)),
    "büyük_harf": (_buyuk_harf, ("metin",)),
    "küçük_harf": (_kucuk_harf, ("metin",)),
    "yakın": (yakin, ("sayı", "sayı")),
    "belirsiz_mi": (lambda x: x is BELIRSIZ, (None,)),
}


def girdi_denetle(d, degerler):
    """Yanlış türde hata verir. Doğru: işe başlanabilir; yanlış: sonuç belirsizdir."""
    bilinen = True
    for deger, tur in zip(degerler, HAZIR_ISLER[d.ad][1]):
        if tur is None:
            continue
        if deger is BELIRSIZ:
            bilinen = False
        elif tur == "sayılar":
            if type(deger) is not list:
                raise tur_hatasi(d, d.ad, "liste", deger)
            for x in deger:
                if x is BELIRSIZ:
                    bilinen = False
                elif not sayi_mi(x):
                    raise tur_hatasi(d, d.ad, "sayılardan oluşan liste", x)
        elif not (tur_adi(deger) in tur.split(" ya da ")):
            raise tur_hatasi(d, d.ad, tur, deger)
    return bilinen


def hazir(d):
    """Hazır fonksiyonun çağrısı: (değerler) -> değer."""
    if d.ad not in HAZIR_ISLER:
        raise eksik(d, f"{d.ad} çağrısı")
    is_, turler = HAZIR_ISLER[d.ad]
    if len(d.girdiler) != len(turler):
        raise hata("girdi", f"{d.ad} {len(turler)} girdi alır.", d, f"{len(turler)} girdi",
                   f"{len(d.girdiler)} girdi", "girdi sayısını düzeltin.")

    def cagir(*degerler):
        return _guvenli(d, is_, *degerler) if girdi_denetle(d, degerler) else BELIRSIZ
    return cagir
