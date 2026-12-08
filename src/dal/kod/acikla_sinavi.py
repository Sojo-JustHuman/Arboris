"""P1 sınavı: kod açıklama. **Yalnızca ölçüm içindir; hiçbir eğitimde kullanılmaz.**

30 kısa, gerçekçi fonksiyon. Her birinde beklenen: kullanılan hazır yapıların hepsinin tanınması ve
fonksiyonun doğru türde girdilerle bile verebileceği hataların (``beklenen_hatalar``) işaretlenmesi.

Ölçütler (``sinav()``):
* kapsama: koddaki yapıların tanınan oranı (kendi tanımlanan fonksiyonlar tanınmış sayılır);
* risk yakalama: beklenen hatalardan işaretlenenlerin oranı;
* fazla uyarı: işaretlenip beklenmeyen hata sayısı (alıcının türü bilinmeyince artar; raporlanır).

Aşama ölçütü (bitti): kapsama ≥ %95 ve risk yakalama ≥ %90.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: kod.acikla
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Soru:
    kod: str
    beklenen_hatalar: frozenset[str]


def _s(kod: str, *hatalar: str) -> Soru:
    return Soru(kod.strip("\n"), frozenset(hatalar))


SORULAR: list[Soru] = [
    _s("""
def ortalama(sayilar):
    return sum(sayilar) / len(sayilar)
""", "ZeroDivisionError"),
    _s("""
def ilk_harf(ad):
    return ad[0].upper()
""", "IndexError"),
    _s("""
def kelime_say(metin):
    return len(metin.split())
"""),
    _s("""
def en_buyuk_fark(liste):
    return max(liste) - min(liste)
""", "ValueError"),
    _s("""
def yas_oku(yazi):
    return int(yazi.strip())
""", "ValueError"),
    _s("""
def son_eleman_al(yigin):
    return yigin.pop()
""", "IndexError"),
    _s("""
def fiyat(sozluk, urun):
    return sozluk[urun] * 2
""", "KeyError"),
    _s("""
def fiyat_guvenli(sozluk, urun):
    return sozluk.get(urun, 0) * 2
"""),
    _s("""
def virgulle_bol(satir):
    parcalar = satir.split(",")
    return [p.strip() for p in parcalar]
"""),
    _s("""
def birlestir(kelimeler):
    return " ".join(sorted(kelimeler))
"""),
    _s("""
def konum(metin, aranan):
    return metin.index(aranan)
""", "ValueError"),
    _s("""
def konum_guvenli(metin, aranan):
    return metin.find(aranan)
"""),
    _s("""
def tekrarsiz(liste):
    return sorted(set(liste))
"""),
    _s("""
def kalan(a, b):
    return a % b
""", "ZeroDivisionError"),
    _s("""
def tam_bolum(a, b):
    return a // b
""", "ZeroDivisionError"),
    _s("""
def cikar(liste, eleman):
    liste.remove(eleman)
    return liste
""", "ValueError"),
    _s("""
def ters_cevir(metin):
    return "".join(reversed(metin))
"""),
    _s("""
def sayilari_topla(metin):
    toplam = 0
    for parca in metin.split():
        toplam = toplam + int(parca)
    return toplam
""", "ValueError"),
    _s("""
def ikinci(liste):
    return sorted(liste)[1]
""", "IndexError"),
    _s("""
def bas_harfler(ad_soyad):
    return "".join(k[0] for k in ad_soyad.split())
"""),
    _s("""
def sil(sozluk, anahtar):
    return sozluk.pop(anahtar)
""", "KeyError"),
    _s("""
def kuyruk(liste):
    liste.append(0)
    return liste.pop(0)
"""),
    _s("""
def var_mi(liste, x):
    return x in liste
"""),
    _s("""
def buyuk_harf_sayisi(metin):
    sayi = 0
    for h in metin:
        if h.isupper():
            sayi = sayi + 1
    return sayi
"""),
    _s("""
def yuzde(kisim, butun):
    return round(kisim / butun * 100, 1)
""", "ZeroDivisionError"),
    _s("""
def eslesme(a, b):
    return list(zip(a, b))
"""),
    _s("""
def numarala(liste):
    return [f"{i}. {x}" for i, x in enumerate(liste, 1)]
"""),
    _s("""
def kare_kok_tam(n):
    return int(n ** 0.5)
"""),
    _s("""
def en_uzun_kelime(metin):
    return max(metin.split(), key=len)
""", "ValueError"),
    _s("""
def kume_farki(a, b):
    k = set(a)
    k.discard(b)
    return k
"""),
]
