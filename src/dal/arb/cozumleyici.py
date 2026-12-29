"""Bloklar ve program ağacı: girintiden blok, satırlardan ağaç çıkarır.

Ağaçtan anlaşılan yazım kuralları (döngü dışında çık, süz dışında _ ...) da
burada, program çalışmadan önce denetlenir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: arb.agac, arb.hata, arb.kelimeler
    Kullananlar: arb.calistirici, arb.komut
"""
import sys

from . import agac as A
from .hata import DilHatasi
from .kelimeler import _satiri_oku, oku_parcalar

EN_DERIN_IFADE = 100    # ağaçta bir ifadenin yüksekliği
EN_DERIN_YAZIM = 250    # okurken iç içe parantez, liste, tekli işleç
EN_DERIN_BLOK = 30

TUR_ADLARI = {yazim: tr for tr, en in A.TURLER.items() for yazim in (tr, en)}
IZIN_ADLARI = {yazim: tr for tr, en in A.IZINLER.items() for yazim in (tr, en)}
ATAMA = {"=": None, "+=": "+", "-=": "-", "*=": "*", "/=": "/"}
KARSILASTIRMA = ("==", "!=", "<", ">", "<=", ">=")
BLOK_ACAN = ("eğer", "her", "sürece", "fonksiyon")


def mantiksal_satirlar(parcalar):
    """Açıklamaları atar; açık ( ya da [ varken alt satırları birleştirir."""
    satirlar, satir, acik = [], [], []
    for p in parcalar:
        if p.tur == "açıklama":
            continue
        if satir and not acik and p.satir != satir[-1].satir:
            satirlar.append(satir)
            satir = []
        satir.append(p)
        if p.tur != "işaret":
            continue
        if p.deger in ("(", "["):
            acik.append(p)
        elif p.deger in (")", "]"):
            es = "(" if p.deger == ")" else "["
            if not acik or acik[-1].deger != es:
                bekle = None if not acik else {"(": ")", "[": "]"}[acik[-1].deger]
                raise DilHatasi(
                    "yazım", f"eşi olmayan {p.deger}", p.satir, p.sutun,
                    beklenen=bekle or "satır sonu ya da işleç", bulunan=p.deger,
                    duzeltme=f"fazla {p.deger} işaretini silin ya da eşini ekleyin.")
            acik.pop()
    if acik:
        p = acik[-1]
        kapa = ")" if p.deger == "(" else "]"
        raise DilHatasi("yazım", f"{p.deger} kapanmamış.", p.satir, p.sutun,
                        beklenen=kapa, bulunan="dosya sonu",
                        duzeltme=f"açılan {p.deger} için {kapa} ekleyin.")
    if satir:
        satirlar.append(satir)
    return satirlar


class Cozumleyici:
    def __init__(self, satirlar):
        self.satirlar = satirlar
        self.i = 0                  # sıradaki mantıksal satır
        self.t = []                 # okunan satırın parçaları
        self.k = 0                  # satırdaki sıradaki parça
        self.derinlik = 0
        self.dongu = 0
        self.fonksiyonda = False
        self.alt_cizgi = 0          # süz / eşle ikinci girdisinin içindeyiz
        self.fonksiyonlar = {}      # ad -> satır
        self.cagrilar = []          # kendi fonksiyon çağrıları

    # --- parça yardımcıları ---

    def bak(self, ileri=0):
        j = self.k + ileri
        return self.t[j] if j < len(self.t) else None

    def al(self):
        p = self.t[self.k]
        self.k += 1
        return p

    def isaret_mi(self, *isaretler, ileri=0):
        p = self.bak(ileri)
        return p is not None and p.tur == "işaret" and p.deger in isaretler

    def kelime_mi(self, *kelimeler):
        p = self.bak()
        return p is not None and p.tur == "kelime" and p.deger in kelimeler

    def hata(self, mesaj, beklenen, duzeltme, parca=None, bulunan=None):
        p = parca or self.bak()
        if p is None:  # satır sonu: son parçanın hemen ardı
            son = self.t[-1]
            satir, sutun, gorunen = son.satir, son.sutun + len(son.yazim), "satır sonu"
        else:
            satir, sutun, gorunen = p.satir, p.sutun, getattr(p, "yazim", None)
        return DilHatasi("yazım", mesaj, satir, sutun, beklenen=beklenen,
                         bulunan=bulunan or gorunen, duzeltme=duzeltme)

    def iste(self, isaret, duzeltme=None):
        if not self.isaret_mi(isaret):
            raise self.hata(f"{isaret} eksik.", isaret,
                            duzeltme or f"buraya {isaret} yazın.")
        return self.al()

    def satir_bitti(self):
        if self.bak() is not None:
            duzeltme = "her komutu ayrı satıra yazın."
            if self.isaret_mi("="):
                duzeltme = "karşılaştırma == ile yapılır."
            elif self.isaret_mi("..", "..<"):
                duzeltme = "aralık yalnız her satırında yazılır."
            raise self.hata("satırın sonunda fazladan yazı var.", "satır sonu", duzeltme)

    def ad_oku(self, ne):
        p = self.bak()
        if p is None or p.tur != "ad":
            duzeltme = "harfle başlayan bir ad yazın."
            if p is not None and p.tur in ("kelime", "hazır"):
                duzeltme = f"{p.yazim} dilin kelimesidir, ad olamaz; başka ad seçin."
            raise self.hata(f"{ne} bekleniyor.", "ad", duzeltme)
        return self.al()

    def tur_oku(self):
        p = self.bak()
        tur = TUR_ADLARI.get(p.yazim) if p is not None and p.tur in ("ad", "kelime") else None
        if tur is None:
            raise self.hata("tür adı bekleniyor.", "sayı, metin, mantık, liste ya da boş",
                            "bu türlerden birini yazın (number, text, bool, list, none).")
        self.al()
        return tur

    def kur(self, sinif, parca, *alanlar, **adli):
        """İfade düğümü kurar ve ağaç yüksekliğini sınırlar."""
        d = sinif(*alanlar, satir=parca.satir, sutun=parca.sutun, **adli)
        d.yukseklik = 1 + max((c.yukseklik for c in A.cocuklar(d)), default=0)
        if d.yukseklik > EN_DERIN_IFADE:
            raise self.hata("ifade çok uzun ya da çok iç içe.",
                            f"en çok {EN_DERIN_IFADE} basamak",
                            "ifadeyi ara değişkenlere bölün.", parca)
        return d

    def derine(self):
        self.derinlik += 1
        if self.derinlik > EN_DERIN_YAZIM:
            raise self.hata("ifade çok iç içe.", "daha sade bir ifade",
                            "ifadeyi ara değişkenlere bölün.", self.bak() or self.t[-1])

    # --- ifadeler ---

    def ifade(self):
        self.derine()
        d = self.veya()
        self.derinlik -= 1
        return d

    def _zincir(self, alt, islecler, kelime):
        sol = alt()
        while self.kelime_mi(*islecler) if kelime else self.isaret_mi(*islecler):
            p = self.al()
            sol = self.kur(A.Ikili, p, p.deger, sol, alt())
        return sol

    def veya(self):
        return self._zincir(self.ve, ("veya",), True)

    def ve(self):
        return self._zincir(self.degil, ("ve",), True)

    def degil(self):
        if not self.kelime_mi("değil"):
            return self.karsilastirma()
        p = self.al()
        self.derine()
        d = self.kur(A.Tekli, p, "değil", self.degil())
        self.derinlik -= 1
        return d

    def karsilastirma(self):
        sol = self.toplam()
        if not self.isaret_mi(*KARSILASTIRMA):
            return sol
        p = self.al()
        sag = self.toplam()
        if self.isaret_mi(*KARSILASTIRMA):
            raise self.hata("karşılaştırmalar zincirlenmez.", "ve ya da veya",
                            "iki ayrı karşılaştırma yazın: 1 < x ve x < 10.")
        if p.deger in ("==", "!=") and any(
                isinstance(y, A.Sabit) and y.tur == "belirsiz" for y in (sol, sag)):
            raise self.hata(f"{p.deger} ile belirsiz sınanamaz; sonuç hep belirsiz olurdu.",
                            "belirsiz_mi(değer)", "belirsiz_mi(x) yazın.", p)
        return self.kur(A.Ikili, p, p.deger, sol, sag)

    def toplam(self):
        return self._zincir(self.carpim, ("+", "-"), False)

    def carpim(self):
        return self._zincir(self.tekli, ("*", "/", "//", "%"), False)

    def tekli(self):
        if not self.isaret_mi("-"):
            return self.us()
        p = self.al()
        self.derine()
        d = self.kur(A.Tekli, p, "-", self.tekli())
        self.derinlik -= 1
        return d

    def us(self):
        taban = self.ardil()
        if not self.isaret_mi("**"):
            return taban
        p = self.al()
        self.derine()
        d = self.kur(A.Ikili, p, "**", taban, self.tekli())  # sağdan bağlanır
        self.derinlik -= 1
        return d

    def ardil(self):
        """Temel ifade ve ardından gelen [sıra] ile .çağrı() zinciri."""
        d = self.temel()
        while True:
            if self.isaret_mi("["):
                p = self.al()
                sira = self.ifade()
                self.iste("]")
                d = self.kur(A.Sira, p, d, sira)
            elif self.isaret_mi("."):
                self.al()
                p = self.bak()
                if p is None or p.tur not in ("ad", "hazır"):
                    raise self.hata("noktadan sonra fonksiyon adı gelir.", "fonksiyon adı",
                                    "a.topla() biçiminde yazın.")
                self.al()
                if not self.isaret_mi("("):
                    raise self.hata("noktayla çağrıda parantez gerekir.", "(",
                                    f"{p.yazim}() yazın.")
                d = self.cagri(p, [d])
            else:
                return d

    def temel(self):
        p = self.bak()
        if p is None:
            raise self.hata("ifade eksik.", "bir değer, ad ya da (",
                            "eksik kalan değeri yazın.")
        if p.tur == "sayı":
            self.al()
            tur = "tam" if type(p.deger) is int else "ondalık"
            return self.kur(A.Sabit, p, tur, p.deger)
        if p.tur == "metin":
            self.al()
            return self.metin(p)
        if p.tur == "kelime" and p.deger in ("doğru", "yanlış", "boş", "belirsiz"):
            self.al()
            tur, deger = {"doğru": ("mantık", True), "yanlış": ("mantık", False),
                          "boş": ("boş", None), "belirsiz": ("belirsiz", None)}[p.deger]
            return self.kur(A.Sabit, p, tur, deger)
        if p.tur in ("ad", "hazır"):
            self.al()
            if self.isaret_mi("("):
                return self.cagri(p, [])
            if p.tur == "hazır":
                raise self.hata(f"{p.yazim} hazır fonksiyondur; parantezle çağrılır.", "(",
                                f"{p.yazim}(...) yazın ya da başka bir ad seçin.")
            return self.kur(A.Ad, p, p.deger)
        if p.tur == "işaret":
            if p.deger == "(":
                self.al()
                d = self.ifade()
                self.iste(")")
                return d
            if p.deger == "[":
                self.al()
                return self.kur(A.Liste, p, self.ifade_listesi("]", "liste"))
            if p.deger == "_":
                if not self.alt_cizgi:
                    raise self.hata("_ yalnız süz ve eşle içinde kullanılır.", "bir ad ya da değer",
                                    "süz(liste, _ > 0) gibi yazın ya da değişken adı kullanın.")
                self.al()
                return self.kur(A.BuEleman, p)
        raise self.hata("burada bir ifade bekleniyor.", "bir değer, ad ya da (",
                        "bu kelimeyi ya da işareti silin ya da önüne bir değer yazın.")

    def ifade_listesi(self, kapanis, ne, hazir=None, onceki=0):
        ogeler = []
        if self.isaret_mi(kapanis):
            self.al()
            return ogeler
        while True:
            ikinci = hazir in ("süz", "eşle") and onceki + len(ogeler) == 1
            self.alt_cizgi += ikinci
            ogeler.append(self.ifade())
            self.alt_cizgi -= ikinci
            if self.isaret_mi(","):
                self.al()
                if self.isaret_mi(kapanis):
                    raise self.hata(f"{ne} sonunda fazla virgül var.", "bir değer",
                                    "son virgülü silin.")
                continue
            self.iste(kapanis, f"elemanları , ile ayırın ve {kapanis} ile kapatın.")
            return ogeler

    def cagri(self, ad, once):
        self.iste("(")
        hazir = ad.tur == "hazır"
        girdiler = once + self.ifade_listesi(
            ")", "çağrının", ad.deger if hazir else None, len(once))
        if (ad.deger == "fonksiyon_ara" and girdiler
                and isinstance(girdiler[0], (A.Metin, A.Sabit))):
            raise self.hata("fonksiyon_ara girdi türlerini liste olarak alır.", "liste",
                            'fonksiyon_ara(["liste"], "sayı") biçiminde yazın.', ad)
        if ad.deger == "nereden" and not (len(girdiler) == 1 and isinstance(girdiler[0], A.Ad)):
            raise self.hata("nereden içine yalnız bir değişken adı yazılır.", "değişken adı",
                            "nereden(x) biçiminde yazın.", ad)
        d = self.kur(A.Cagri, ad, ad.deger, girdiler, hazir)
        if not hazir:
            self.cagrilar.append(d)
        return d

    def metin(self, p):
        parcalar = []
        for bolum in p.deger:
            if bolum[0] == "yazı":
                if bolum[1]:
                    parcalar.append(bolum[1])
            else:
                parcalar.append(self.metin_ici(bolum[1], p.satir, bolum[2]))
        return self.kur(A.Metin, p, parcalar)

    def metin_ici(self, kaynak, satir, sutun):
        parcalar = []
        kaydir = sutun - 1
        try:
            _satiri_oku(" " + kaynak.replace("\t", " "), satir, parcalar)
        except DilHatasi as hata:
            hata.sutun += kaydir - 1
            raise
        parcalar = [type(q)(q.tur, q.deger, q.yazim, q.satir, q.sutun + kaydir - 1)
                    for q in parcalar]
        eski = self.t, self.k
        self.t, self.k = parcalar, 0
        if any(q.tur == "açıklama" for q in parcalar):
            raise self.hata("metin içindeki ifadede # kullanılamaz.", "}",
                            "açıklamayı satır sonuna yazın.",
                            next(q for q in parcalar if q.tur == "açıklama"))
        d = self.ifade()
        if self.bak() is not None:
            raise self.hata("süslü parantezin içinde tek ifade olur.", "}",
                            "fazla kısmı silin ya da ayrı bir {...} açın.")
        self.t, self.k = eski
        return d

    # --- satırlar ve bloklar ---

    def program(self):
        izinler, komutlar = [], []
        while self.i < len(self.satirlar):
            ilk = self.satirlar[self.i][0]
            if not (ilk.tur == "kelime" and ilk.deger == "izin" and ilk.sutun == 1):
                break
            self.t, self.k = self.satirlar[self.i], 1
            self.i += 1
            izinler += self.izin_adlari()
        komutlar = self.blok(0, 0)
        for c in self.cagrilar:
            tanim = self.fonksiyonlar.get(c.ad)
            if tanim is not None and c.satir < tanim:
                raise DilHatasi(
                    "yazım", f"{c.ad} fonksiyonu tanımlanmadan çağrılıyor.", c.satir, c.sutun,
                    beklenen="önce fonksiyon tanımı", bulunan=f"tanım {tanim}. satırda",
                    duzeltme="fonksiyonu ilk çağrıdan önce yazın.")
        return A.Program(izinler, komutlar, satir=1, sutun=1)

    def blok(self, girinti, derinlik):
        komutlar = []
        while self.i < len(self.satirlar):
            satir = self.satirlar[self.i]
            g = satir[0].sutun - 1
            if g < girinti:
                break
            if g > girinti:
                raise self.girinti_hatasi(satir[0], girinti)
            komutlar.append(self.komut(girinti, derinlik))
        return komutlar

    def girinti_hatasi(self, p, beklenen):
        return self.hata("girinti yanlış.", f"{beklenen} boşluk",
                         "her blok düzeyi tam 4 boşluk içeriden yazılır; blok açan satır : ile biter.",
                         p, f"{p.sutun - 1} boşluk")

    def siradaki(self):
        self.t, self.k = self.satirlar[self.i], 0
        self.i += 1

    def govde(self, girinti, derinlik):
        """":" işaretinden sonrası: aynı satırda tek komut ya da alttaki blok."""
        self.iste(":", "karşılaştırma == ile yapılır." if self.isaret_mi("=")
                  else "blok açan satır : ile biter.")
        if self.bak() is not None:
            komut = self.tek_satir_komutu()
            self.satir_bitti()
            return [komut]
        self.blok_derinligi(derinlik)
        ic = girinti + 4
        if self.i >= len(self.satirlar) or self.satirlar[self.i][0].sutun - 1 <= girinti:
            raise self.hata("blok boş.", f"{ic} boşluk içeride en az bir komut",
                            "alt satıra 4 boşluk içeriden komut yazın.", None, "boş blok")
        if self.satirlar[self.i][0].sutun - 1 != ic:
            raise self.girinti_hatasi(self.satirlar[self.i][0], ic)
        return self.blok(ic, derinlik + 1)

    def blok_derinligi(self, derinlik):
        if derinlik >= EN_DERIN_BLOK:
            raise self.hata("bloklar çok iç içe.", f"en çok {EN_DERIN_BLOK} iç içe blok",
                            "iç kısmı ayrı bir fonksiyona taşıyın.", self.t[0])

    def komut(self, girinti, derinlik):
        self.siradaki()
        p = self.bak()
        kelime = p.deger if p.tur == "kelime" else None
        if kelime and self.isaret_mi(*ATAMA, ileri=1):
            raise self.hata(f"{p.yazim} dilin kelimesidir, ad olamaz.", "ad",
                            "değişkene başka bir ad verin.", p)
        if kelime == "eğer":
            return self.eger(girinti, derinlik)
        if kelime == "her":
            return self.her(girinti, derinlik)
        if kelime == "sürece" and p.yazim == "while":
            self.al()
            return self.surece(p, self.ifade(), girinti, derinlik)
        if kelime == "fonksiyon":
            return self.fonksiyon(girinti, derinlik)
        if self.kisa_fonksiyon_mu():
            return self.fonksiyon(girinti, derinlik, kisa=True)
        d = self.yalin_komut(blok_acabilir=True)
        if isinstance(d, tuple):  # "koşul sürece:"
            return self.surece(d[0], d[1], girinti, derinlik)
        self.satir_bitti()
        return d

    def tek_satir_komutu(self):
        p = self.bak()
        if p.tur == "kelime" and p.deger in BLOK_ACAN + ("gerekir", "örnek", "özellik", "izin",
                                                         "değilse", "belirsizse"):
            raise self.hata(f"{p.yazim} aynı satıra yazılamaz.",
                            "atama, yaz, çık, atla, dön ya da fonksiyon çağrısı",
                            "alt satırda 4 boşluk içeriden blok açın.")
        return self.yalin_komut(blok_acabilir=False)

    def yalin_komut(self, blok_acabilir):
        """Blok açmayan komutlar."""
        p = self.bak()
        yer = {"satir": p.satir, "sutun": p.sutun}
        if p.tur == "kelime":
            if p.deger == "yaz":
                self.al()
                return A.Yaz(self.ifade(), **yer)
            if p.deger in ("çık", "atla"):
                self.al()
                if not self.dongu:
                    raise self.hata(f"{p.yazim} yalnız döngü içinde yazılır.", "her ya da sürece bloğu",
                                    "bu satırı silin ya da bir döngünün içine alın.", p)
                return (A.Cik if p.deger == "çık" else A.Atla)(**yer)
            if p.deger == "dön":
                self.al()
                if not self.fonksiyonda:
                    raise self.hata(f"{p.yazim} yalnız fonksiyon içinde yazılır.", "fonksiyon gövdesi",
                                    "bu satırı bir fonksiyonun içine alın.", p)
                return A.Don(self.ifade() if self.bak() is not None else None, **yer)
            if p.deger in ("değilse", "belirsizse"):
                raise self.hata(f"{p.yazim} için uygun bir eğer yok.", "önce eğer bloğu",
                                "eğer ile aynı hizaya yazın; sıra: eğer, değilse eğer, değilse, belirsizse.")
            if p.deger == "sürece":
                raise self.hata("Türkçede sürece koşuldan sonra gelir.", "koşul sürece:",
                                "x < 10 sürece: biçiminde yazın.")
            if p.deger in ("gerekir", "örnek", "özellik"):
                raise self.hata(f"{p.yazim} yalnız fonksiyon gövdesinin başında yazılır.",
                                "fonksiyonun ilk satırları",
                                "satırı gövdenin en başına, komutlardan önceye alın.")
            if p.deger == "izin":
                raise self.hata("izin dosyanın en başında ya da fonksiyon gövdesinin başında yazılır.",
                                "dosya başı", "satırı ilk komuttan önceye alın.")
        d = self.ifade()
        if self.kelime_mi("sürece"):
            s = self.al()
            if not blok_acabilir:
                raise self.hata("döngü aynı satıra yazılamaz.", "tek komut",
                                "döngüyü alt satırda yazın.", s)
            if s.yazim != "sürece":
                raise self.hata("İngilizcede while koşuldan önce gelir.", "while koşul:",
                                "while x < 10: biçiminde yazın.", s)
            return (p, d)
        if self.isaret_mi(":") and isinstance(d, A.Ad) and self.t[self.k - 1] is p:
            self.al()
            tur = self.tur_oku()
            self.iste("=", "türü yazılan değişkene değer verin: x: sayı = 5")
            return A.Ata(d, self.ifade(), tur, **yer)
        if self.isaret_mi(*ATAMA):
            esit = self.al()
            self.hedef_denetle(d, p)
            deger = self.ifade()
            if ATAMA[esit.deger]:
                deger = self.kur(A.Ikili, esit, ATAMA[esit.deger], d, deger)
            return A.Ata(d, deger, **yer)
        if isinstance(d, A.Cagri) and not d.hazir:
            return A.CagriKomutu(d, **yer)
        if isinstance(d, A.Cagri):
            if self.bak() is None:
                raise self.hata(f"{d.ad} sonucu kullanılmadan tek başına yazılamaz.",
                                "atama ya da yaz", "sonucu atayın: a = ekle(a, x)", p)
        if self.isaret_mi(":"):
            raise self.hata("bu satır blok açamaz.", "satır sonu",
                            "koşul için eğer, fonksiyon tanımı için fonksiyon yazın: fonksiyon kare(x):")
        self.satir_bitti()
        raise self.hata("bu satır bir komut değil.", "atama, yaz ya da fonksiyon çağrısı",
                        "yazdırmak için başına yaz koyun.", p)

    def hedef_denetle(self, d, ilk):
        if ilk.tur != "ad":
            raise self.hata("atamanın solunda ad olmalı.", "ad ya da ad[sıra]",
                            "değer verilecek değişkeni sola yazın: x = 5", ilk)
        taban = d
        while isinstance(taban, A.Sira):
            taban = taban.liste
        if not isinstance(taban, A.Ad):
            raise self.hata("atamanın solunda ad olmalı.", "ad ya da ad[sıra]",
                            "değer verilecek değişkeni sola yazın: x = 5", ilk)

    def eger(self, girinti, derinlik):
        kollar, degilse, belirsizse = [], None, None
        bas = self.al()
        parca = bas
        while True:
            kosul = self.ifade()
            govde = self.govde(girinti, derinlik)
            kollar.append(A.Kol(kosul, govde, satir=parca.satir, sutun=parca.sutun))
            devam = self.kol_basi(girinti, "değilse")
            if devam is None:
                break
            if self.kelime_mi("eğer"):
                parca = self.al()
                continue
            degilse = self.govde(girinti, derinlik)
            break
        if self.kol_basi(girinti, "belirsizse") is not None:
            belirsizse = self.govde(girinti, derinlik)
            if self.kol_basi(girinti, "değilse") is not None:
                raise self.hata("belirsizse en son koldur.", "yeni bir komut",
                                "değilse kolunu belirsizse kolundan önceye alın.", self.t[0])
        return A.Eger(kollar, degilse, belirsizse, satir=bas.satir, sutun=bas.sutun)

    def kol_basi(self, girinti, kelime):
        """Sıradaki satır aynı hizada bu kelimeyle başlıyorsa onu açar."""
        if self.i >= len(self.satirlar):
            return None
        ilk = self.satirlar[self.i][0]
        if ilk.sutun - 1 != girinti or ilk.tur != "kelime" or ilk.deger != kelime:
            return None
        self.siradaki()
        return self.al()

    def her(self, girinti, derinlik):
        bas = self.al()
        ad = self.ad_oku("döngü değişkeni")
        ingilizce = bas.yazim == "for"
        if ingilizce:
            if not (self.kelime_mi("içinde") and self.bak().yazim == "in"):
                raise self.hata("for satırında in eksik.", "in", "for n in liste: biçiminde yazın.")
            self.al()
        elif self.kelime_mi("içinde"):
            raise self.hata("her ile Türkçe sıra kullanılır.", "liste ya da aralık",
                            "her n liste içinde: ya da for n in liste: yazın.")
        dizi = self.dizi()
        if not ingilizce and self.kelime_mi("içinde"):
            if self.bak().yazim != "içinde":
                raise self.hata("her ile Türkçe sıra kullanılır.", "içinde",
                                "her n liste içinde: ya da for n in liste: yazın.")
            self.al()
        self.dongu += 1
        govde = self.govde(girinti, derinlik)
        self.dongu -= 1
        return A.Her(ad.deger, dizi, govde, satir=bas.satir, sutun=bas.sutun)

    def dizi(self):
        ilk = self.bak()
        bas = self.toplam()
        if not self.isaret_mi("..", "..<"):
            return bas
        p = self.al()
        son = self.toplam()
        adim = None
        if self.kelime_mi("adım"):
            self.al()
            adim = self.toplam()
        return self.kur(A.Aralik, ilk, bas, son, p.deger == "..<", adim)

    def surece(self, bas, kosul, girinti, derinlik):
        self.dongu += 1
        govde = self.govde(girinti, derinlik)
        self.dongu -= 1
        return A.Surece(kosul, govde, satir=bas.satir, sutun=bas.sutun)

    # --- fonksiyonlar ---

    def parantez_sonrasi(self):
        """"ad(...)" ile başlayan satırda eş ")" sonrasındaki parça."""
        if not (len(self.t) > 1 and self.t[0].tur in ("ad", "hazır")
                and self.isaret_mi("(", ileri=1)):
            return None
        acik = 0
        for j in range(1, len(self.t)):
            p = self.t[j]
            if p.tur == "işaret" and p.deger in ("(", "["):
                acik += 1
            elif p.tur == "işaret" and p.deger in (")", "]"):
                acik -= 1
                if not acik:
                    return self.t[j + 1] if j + 1 < len(self.t) else None
        return None

    def kisa_fonksiyon_mu(self):
        if self.k:
            return False
        p = self.parantez_sonrasi()
        if p is None or p.tur != "işaret":
            return False
        if p.deger == ":":
            raise self.hata("gövdeli fonksiyon \"fonksiyon\" ile başlar.", "fonksiyon ad(...):",
                            "başına fonksiyon yazın ya da tek ifade için = kullanın: kare(x) = x * x",
                            p)
        return p.deger in ("=", "->")

    def fonksiyon(self, girinti, derinlik, kisa=False):
        bas = self.t[0]
        if girinti or derinlik:
            raise self.hata("fonksiyon blok içinde tanımlanamaz.", "en dış düzey",
                            "fonksiyonu girintisiz yazın.", bas)
        if not kisa:
            self.al()
        ad = self.ad_oku("fonksiyon adı")
        if ad.deger in self.fonksiyonlar:
            raise self.hata(f"{ad.deger} fonksiyonu iki kez tanımlanmış.", "başka bir ad",
                            f"ilk tanım {self.fonksiyonlar[ad.deger]}. satırda; birinin adını değiştirin.",
                            ad)
        self.fonksiyonlar[ad.deger] = ad.satir
        girdiler = self.girdi_listesi()
        cikti = None
        if self.isaret_mi("->"):
            self.al()
            cikti = self.tur_oku()
        f = A.Fonksiyon(ad.deger, girdiler, cikti, [], [], [], [], [],
                        satir=bas.satir, sutun=bas.sutun)
        self.fonksiyonda = True
        if kisa:
            esit = self.iste("=", "kısa yazımda = gerekir: kare(x) = x * x")
            ifade = self.ifade()
            if self.isaret_mi(":"):
                raise self.hata("kısa yazımın sonunda : olmaz.", "satır sonu", ": işaretini silin.")
            self.satir_bitti()
            f.govde = [A.Don(ifade, satir=esit.satir, sutun=esit.sutun)]
            self.fonksiyon_basi(f, 4)
            if self.i < len(self.satirlar) and self.satirlar[self.i][0].sutun > 1:
                p = self.satirlar[self.i][0]
                raise self.hata("kısa yazımın altına yalnız gerekir, örnek, özellik ve izin konur.",
                                "girintisiz yeni komut",
                                "gövde gerekiyorsa fonksiyon sözcüğüyle uzun yazımı kullanın.", p)
        else:
            self.iste(":", "fonksiyon başlığı : ile biter.")
            if self.bak() is not None:
                f.govde = [self.tek_satir_komutu()]
                self.satir_bitti()
            else:
                baslik = self.t
                self.fonksiyon_basi(f, 4)
                if self.i < len(self.satirlar) and self.satirlar[self.i][0].sutun > 1:
                    if self.satirlar[self.i][0].sutun != 5:
                        raise self.girinti_hatasi(self.satirlar[self.i][0], 4)
                    f.govde = self.blok(4, 1)
                else:
                    self.t, self.k = baslik, len(baslik)
                    raise self.hata("fonksiyonun gövdesi boş.", "4 boşluk içeride en az bir komut",
                                    "alt satıra 4 boşluk içeriden komut yazın.", None, "boş gövde")
        self.fonksiyonda = False
        self.fonksiyon_denetle(f)
        return f

    def girdi_listesi(self):
        self.iste("(", "fonksiyon adından sonra parantez gelir: kare(x)")
        girdiler, adlar = [], set()
        if self.isaret_mi(")"):
            self.al()
            return girdiler
        while True:
            ad = self.ad_oku("girdi adı")
            if ad.deger in adlar:
                raise self.hata(f"{ad.deger} girdisi iki kez yazılmış.", "başka bir ad",
                                "girdilerden birinin adını değiştirin.", ad)
            adlar.add(ad.deger)
            tur = None
            if self.isaret_mi(":"):
                self.al()
                tur = self.tur_oku()
            girdiler.append(A.Girdi(ad.deger, tur, satir=ad.satir, sutun=ad.sutun))
            if self.isaret_mi(","):
                self.al()
                continue
            self.iste(")", "girdileri , ile ayırın ve ) ile kapatın.")
            return girdiler

    def fonksiyon_basi(self, f, girinti):
        """Gövdenin başındaki gerekir, örnek, özellik ve izin satırları."""
        while self.i < len(self.satirlar):
            ilk = self.satirlar[self.i][0]
            if (ilk.sutun - 1 != girinti or ilk.tur != "kelime"
                    or ilk.deger not in ("gerekir", "örnek", "özellik", "izin")):
                return
            self.siradaki()
            p = self.al()
            if p.deger == "izin":
                f.izinler += self.izin_adlari()
                continue
            self.iste(":", f"{p.yazim} sözcüğünden sonra : gelir.")
            if p.deger == "gerekir":
                f.gerekir.append(self.ifade())
            elif p.deger == "özellik":
                d = self.ifade()
                for alt in A.gez(d):
                    if isinstance(alt, A.Ad) and alt.ad in A.SONUC:
                        alt.ad = A.SONUC[0]
                f.ozellikler.append(d)
            else:
                girdiler = []
                if not self.isaret_mi("->"):
                    girdiler.append(self.ifade())
                    while self.isaret_mi(","):
                        self.al()
                        girdiler.append(self.ifade())
                self.iste("->", "örnek girdiler -> sonuç biçiminde yazılır: örnek: 2 -> 4")
                f.ornekler.append(A.Ornek(girdiler, self.ifade(), satir=p.satir, sutun=p.sutun))
            self.satir_bitti()

    def izin_adlari(self):
        self.iste(":", "izin sözcüğünden sonra : gelir.")
        adlar = []
        while True:
            p = self.bak()
            ad = IZIN_ADLARI.get(p.yazim) if p is not None and p.tur == "ad" else None
            if ad is None:
                raise self.hata("izin adı bekleniyor.", "dosya_oku, dosya ya da internet",
                                "bu adlardan birini yazın (read_file, file, internet).")
            self.al()
            adlar.append(ad)
            if not self.isaret_mi(","):
                break
            self.al()
        self.satir_bitti()
        return adlar

    def fonksiyon_denetle(self, f):
        if f.ozellikler:
            for g in f.girdiler:
                if g.ad in A.SONUC:
                    raise DilHatasi(
                        "yazım", f"özellik yazılan fonksiyonun girdisi {g.ad} olamaz.",
                        g.satir, g.sutun, beklenen="başka bir ad", bulunan=g.ad,
                        duzeltme="girdinin adını değiştirin; bu ad fonksiyonun sonucunu gösterir.")
        if f.izinler and (f.ornekler or f.ozellikler):
            raise DilHatasi(
                "yazım", "izin isteyen fonksiyona örnek ve özellik yazılamaz.", f.satir, f.sutun,
                beklenen="izin ya da örnek, ikisi birden değil", bulunan=f.ad,
                duzeltme="örnek ve özellik satırlarını izin istemeyen bir fonksiyona taşıyın.")


def cozumle(kaynak):
    """Yazıdan program ağacı. Yazım yanlışında DilHatasi verir."""
    if sys.getrecursionlimit() < 8000:
        sys.setrecursionlimit(8000)
    return Cozumleyici(mantiksal_satirlar(oku_parcalar(kaynak))).program()
