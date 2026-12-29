"""Çalıştırıcı: ağaç bir kez Python fonksiyonlarına hazırlanır, sonra çalışır.

Henüz yapılmamış bir parça, program başlamadan söylenir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: arb.agac, arb.cozumleyici, arb.degerler, arb.hata, arb.islemler, arb.yol
    Kullananlar: arb.komut
"""
import sys
from difflib import get_close_matches

from . import agac as A
from . import islemler as I
from . import yol as Y
from .cozumleyici import cozumle
from .degerler import BELIRSIZ, sayi_mi, tur_adi, yakin, yazi
from .hata import DilHatasi

EN_DERIN_CAGRI = 200
ADIM_SINIRI = 1_000_000


class Durum:
    """Bir çalıştırmanın bütün çağrılarda ortak durumu."""

    def __init__(self, yaz, gozlem):
        self.yaz = yaz
        self.gozlem = gozlem      # liste verilirse yol ve dokunuş kayıtları buraya da eklenir
        self.fonksiyonlar = {}
        self.adim = self.derinlik = self.no = 0

    def adim_say(self, dugum):
        self.adim += 1
        if self.adim > ADIM_SINIRI:
            raise I.hata("sınır", f"program {ADIM_SINIRI} adımda bitmedi.", dugum,
                         "biten bir program", "adım sınırı", "işi küçültün.")


class Ortam:
    """Değişkenlerin durduğu yer: dış düzey için bir tane, her çağrı için yeni bir tane."""
    __slots__ = ("durum", "degerler", "turler", "fonksiyon", "kayitlar", "dallar", "olaylar")

    def __init__(self, durum, fonksiyon=None, olaylar=None):
        self.durum = durum
        self.degerler = {}
        self.turler = {}
        self.fonksiyon = fonksiyon
        self.kayitlar = {}        # ad -> son atamanın kaydı (yalnız yol ya da nereden geçen programda)
        self.dallar = ()          # içinde bulunulan eğer kollarının koşul kayıtları
        self.olaylar = olaylar    # yol, fonksiyonun adımlarını burada toplar


def _oneri(ad, adlar):
    yakinlar = get_close_matches(ad, adlar, n=1)
    return f"{yakinlar[0]} mi demek istediniz?" if yakinlar else None


def tur_denetle(dugum, ad, tur, deger):
    if tur is not None and deger is not BELIRSIZ and tur_adi(deger) != tur:
        raise I.hata("tür", f"{ad} {tur} olmalı.", dugum, tur, tur_adi(deger),
                     f"{tur} verin ya da yazılı türü değiştirin.")
    return deger


class Islev:
    """Tanımlanmış, çağrılabilen fonksiyon."""

    def __init__(self, dugum, hazirlayici):
        self.dugum = dugum
        self.ad = dugum.ad
        self.gerekir = [(g, hazirlayici.ifade(g)) for g in dugum.gerekir]
        self.govde = hazirlayici.blok(dugum.govde)
        self.ornekler = [([hazirlayici.ifade(g) for g in o.girdiler], hazirlayici.ifade(o.sonuc), o)
                         for o in dugum.ornekler]

    def tek_ifade(self):
        """Gövde tek "dön ifade" ise o ifade."""
        g = self.dugum.govde
        return g[0].ifade if len(g) == 1 and isinstance(g[0], A.Don) else None

    def cagir(self, durum, cagri, degerler, olaylar=None):
        f = self.dugum
        if len(degerler) != len(f.girdiler):
            raise I.hata("girdi", f"{f.ad} {len(f.girdiler)} girdi alır.", cagri,
                         f"{len(f.girdiler)} girdi", f"{len(degerler)} girdi", "girdi sayısını düzeltin.")
        if durum.derinlik >= EN_DERIN_CAGRI:
            raise I.hata("sınır", f"{f.ad} çok derine indi.", cagri, f"en çok {EN_DERIN_CAGRI} iç içe çağrı",
                         "daha derin çağrı", "fonksiyonun kendini çağırmayı bıraktığı bir koşul yazın.")
        durum.adim_say(cagri)
        o = Ortam(durum, f, olaylar)
        for g, deger in zip(f.girdiler, degerler):
            o.degerler[g.ad] = tur_denetle(cagri, g.ad, g.tur, deger)
            if g.tur:
                o.turler[g.ad] = g.tur
        durum.derinlik += 1
        try:
            for dugum, sart in self.gerekir:
                tuttu = I.mantik_denetle(dugum, "gerekir", sart(o))
                if tuttu is not True:
                    raise I.hata("şart", f"{f.ad} fonksiyonunun şartı {'belirsiz' if tuttu is BELIRSIZ else 'tutmadı'}: "
                                 f"{Y.YolYazici().ifade(dugum)}", cagri, "şarta uyan girdi",
                                 ", ".join(map(Y.goster, degerler)), "girdiyi değiştirin.")
            sonuc = self.govde(o)
        finally:
            durum.derinlik -= 1
        return tur_denetle(cagri, f"{f.ad} sonucu", f.cikti_turu, None if sonuc is None else sonuc[0])

    def ornekleri_dene(self, durum):
        o = Ortam(durum)
        for girdiler, sonuc, dugum in self.ornekler:
            bulunan, beklenen = self.cagir(durum, dugum, [g(o) for g in girdiler]), sonuc(o)
            if not _ornek_tuttu(bulunan, beklenen):
                raise I.hata("örnek", f"{self.ad} fonksiyonunun örneği tutmadı.", dugum, Y.goster(beklenen),
                             Y.goster(bulunan), "fonksiyonu ya da örneği düzeltin.")


def _ornek_tuttu(a, b):
    if type(a) is list and type(b) is list:
        return len(a) == len(b) and all(map(_ornek_tuttu, a, b))
    if sayi_mi(a) and sayi_mi(b):
        return a == b or yakin(a, b) if float in (type(a), type(b)) else a == b
    return a is b or I.esit(a, b) is True


class Hazirlayici:
    """Her düğümü, ortamı alan bir Python fonksiyonuna çevirir.

    izli: programda yol ya da nereden geçiyor; ancak o zaman atamalar kaydedilir.
    Komutun verdiği değer None ise sıradakine geçilir, (değer,) ise fonksiyon biter.
    """

    def __init__(self, izli):
        self.izli = izli

    # --- ifadeler ---

    def ifade(self, d):
        match d:
            case A.Sabit():
                deger = BELIRSIZ if d.tur == "belirsiz" else d.deger
                return lambda o: deger
            case A.Metin():
                parcalar = [(lambda o, p=p: p) if type(p) is str else self.ifade(p) for p in d.parcalar]
                if all(type(p) is str for p in d.parcalar):
                    metin = "".join(d.parcalar)
                    return lambda o: metin
                return lambda o: I.birlestir([p(o) for p in parcalar])
            case A.Ad():
                return self.ad(d)
            case A.Liste():
                ogeler = [self.ifade(x) for x in d.ogeler]
                return lambda o: [f(o) for f in ogeler]
            case A.Tekli():
                f, islem = self.ifade(d.sag), I.tekli(d)
                return lambda o: islem(f(o))
            case A.Ikili(islec="ve" | "veya"):
                return self.mantik(d)
            case A.Ikili():
                sol, sag, islem = self.ifade(d.sol), self.ifade(d.sag), I.ikili(d)
                return lambda o: islem(sol(o), sag(o))
            case A.Sira():
                liste, sira, al = self.ifade(d.liste), self.ifade(d.sira), I.sirayla_al(d)
                return lambda o: al(liste(o), sira(o))
            case A.Cagri(hazir=True, ad="yol" | "nereden" | "dokunuş"):
                return self.gozleyen(d)
            case A.Cagri(hazir=True):
                girdiler, islem = [self.ifade(g) for g in d.girdiler], I.hazir(d)
                return lambda o: islem(*[g(o) for g in girdiler])
            case A.Cagri():
                girdiler = [self.ifade(g) for g in d.girdiler]
                return lambda o: fonksiyon_bul(o.durum, d).cagir(o.durum, d, [g(o) for g in girdiler])
        raise I.eksik(d, I.ADLAR.get(type(d), type(d).__name__))

    def ad(self, d):
        ad = d.ad

        def oku(o):
            try:
                return o.degerler[ad]
            except KeyError:
                raise I.hata("ad", f"{ad} tanımlanmamış.", d, "tanımlı bir değişken", ad,
                             _oneri(ad, o.degerler) or ("fonksiyon yalnız kendi girdilerini görür; değeri girdi olarak verin."
                                                        if o.fonksiyon else f"önce {ad} = ... yazın.")) from None
        return oku

    def mantik(self, d):
        sol, sag, ad = self.ifade(d.sol), self.ifade(d.sag), d.islec
        kesen = ad == "veya"

        def calistir(o):
            a = I.mantik_denetle(d, ad, sol(o))
            return kesen if a is kesen else I.mantik(ad, a, I.mantik_denetle(d, ad, sag(o)))
        return calistir

    def gozleyen(self, d):
        """yol, nereden ve dokunuş: girdinin değerini değil, nasıl çıktığını verir."""
        if len(d.girdiler) != 1:
            raise I.hata("girdi", f"{d.ad} 1 girdi alır.", d, "1 girdi", f"{len(d.girdiler)} girdi",
                         "girdi sayısını düzeltin.")
        ic = d.girdiler[0]
        f = self.ifade(ic)
        if d.ad == "nereden":
            return lambda o: Y.nereden(o, ic, f(o))
        if d.ad == "yol":
            return lambda o: Y.yol(o, d, ic, f(o))
        if not (isinstance(ic, A.Cagri) and ic.hazir and ic.ad in I.HAZIR_ISLER):
            raise I.hata("girdi", "dokunuş hazır bir fonksiyonun çağrısını ister.", d, "hazır fonksiyon çağrısı",
                         Y.YolYazici().ifade(ic), "içi görünen kendi fonksiyonunuz için yol(...) yazın.")
        girdiler = [self.ifade(g) for g in ic.girdiler]
        return lambda o: Y.dokunus(o, d, ic, [g(o) for g in girdiler])

    # --- komutlar ---

    def blok(self, komutlar):
        hazir = [(k, self.komut(k)) for k in komutlar]

        def calistir(o):
            for dugum, komut in hazir:
                o.durum.adim_say(dugum)
                sonuc = komut(o)
                if sonuc is not None:
                    return sonuc
            return None
        return calistir

    def komut(self, d):
        match d:
            case A.Yaz():
                f = self.ifade(d.ifade)

                def yaz(o):
                    o.durum.yaz(yazi(f(o)))
                return yaz
            case A.Ata(hedef=A.Ad()):
                return self.ata(d)
            case A.Ata():
                raise I.eksik(d, "listenin elemanını değiştirme")
            case A.Eger():
                return self.eger(d)
            case A.Don():
                return self.don(d)
            case A.CagriKomutu():
                cagri = self.ifade(d.cagri)

                def yap(o):
                    cagri(o)
                return yap
            case A.Fonksiyon():
                return self.fonksiyon(d)
        raise I.eksik(d, I.ADLAR.get(type(d), type(d).__name__))

    def kaydeden(self, tur, dugum, ifade, ad=None):
        """İzli programda değeri nasıl çıktığıyla birlikte kaydeder; değilse hiçbir şey yapmaz."""
        if not self.izli:
            return None
        adlar = Y.adlar(ifade)
        return lambda o, deger: Y.kaydet(o, tur, dugum, ifade, adlar, deger, ad)

    def ata(self, d):
        f, ad, tur = self.ifade(d.ifade), d.hedef.ad, d.tur
        kaydet = self.kaydeden("ata", d, d.ifade, ad)

        def ata(o):
            deger = f(o)
            eski = o.turler.get(ad)
            if tur and eski and tur != eski:
                raise I.hata("tür", f"{ad} değişkeninin türü sonradan değişmez.", d, eski, tur,
                             "başka bir değişken adı kullanın.")
            tur_denetle(d, ad, tur or eski, deger)
            if tur:
                o.turler[ad] = tur
            if kaydet:
                o.kayitlar[ad] = kaydet(o, deger)
            o.degerler[ad] = deger
        return ata

    def don(self, d):
        if d.ifade is None:
            return lambda o: (None,)
        f = self.ifade(d.ifade)
        kaydet = self.kaydeden("dön", d, d.ifade)

        def don(o):
            deger = f(o)
            if kaydet:
                kaydet(o, deger)
            return (deger,)
        return don

    def eger(self, d):
        kollar = [(k.kosul, self.ifade(k.kosul), self.kaydeden("değilse eğer" if i else "eğer", k, k.kosul),
                   self.blok(k.govde)) for i, k in enumerate(d.kollar)]
        degilse = self.blok(d.degilse) if d.degilse is not None else None
        belirsizse = self.blok(d.belirsizse) if d.belirsizse is not None else None

        def sec(o):
            for dugum, kosul, kaydet, govde in kollar:
                deger = I.mantik_denetle(dugum, "eğer", kosul(o))
                if kaydet:
                    o.dallar += (kaydet(o, deger),)
                if deger is True:
                    return govde
                if deger is BELIRSIZ:
                    if belirsizse is None:
                        raise I.hata("belirsiz", f"koşul belirsiz: {Y.YolYazici().ifade(dugum)}", dugum,
                                     "doğru ya da yanlış", "belirsiz", "belirsizse: kolu ekleyin.")
                    return belirsizse
            return degilse

        def calistir(o):
            dis = o.dallar
            govde = sec(o)
            sonuc = govde(o) if govde else None
            o.dallar = dis
            return sonuc
        return calistir

    def fonksiyon(self, d):
        if d.izinler:
            raise I.hata("eksik", "izin denetimi henüz yapılmadı.", d, "izin istemeyen fonksiyon",
                         "izin satırı", "izin satırını kaldırın.")
        islev = Islev(d, self)

        def tanimla(o):
            o.durum.fonksiyonlar[d.ad] = islev
            with Y.sessiz(o.durum):
                islev.ornekleri_dene(o.durum)
        return tanimla


def fonksiyon_bul(durum, cagri):
    islev = durum.fonksiyonlar.get(cagri.ad)
    if islev is None:
        raise I.hata("ad", f"{cagri.ad} fonksiyonu tanımlanmamış.", cagri, "daha önce tanımlanmış fonksiyon",
                     cagri.ad, _oneri(cagri.ad, durum.fonksiyonlar) or "fonksiyonu ilk çağrıdan önce tanımlayın.")
    return islev


class HazirProgram:
    """Bir kez hazırlanmış, istendiği kadar çalıştırılan program."""

    def __init__(self, agac):
        if agac.izinler:
            raise I.hata("eksik", "izin denetimi henüz yapılmadı.", agac,
                         "izin istemeyen program", "izin satırı", "izin satırını kaldırın.")
        izli = any(isinstance(d, A.Cagri) and d.hazir and d.ad in ("yol", "nereden") for d in A.gez(agac))
        self.izli = izli
        self.govde = Hazirlayici(izli).blok(agac.komutlar)

    def calistir(self, yaz=None, gozlem=None):
        """Yazılan satırları verir. yaz verilirse satırlar ona gider, biriktirilmez.

        gozlem listesi verilirse yol ve dokunuş, yazının yanında hazır alanlarla oraya da eklenir.
        Hata çıkarsa o ana kadar biriken satırlar hata.cikti içindedir.
        """
        satirlar = []
        ortam = Ortam(Durum(satirlar.append if yaz is None else yaz, gozlem))
        eski = sys.getrecursionlimit()
        sys.setrecursionlimit(max(eski, 100_000))  # derinliği dilin kendi sınırları tutar
        try:
            self.govde(ortam)
        except DilHatasi as hata:
            hata.cikti = satirlar
            raise
        finally:
            sys.setrecursionlimit(eski)
        return satirlar


def hazirla(kaynak):
    return HazirProgram(cozumle(kaynak))


def calistir(kaynak, yaz=None, gozlem=None):
    return hazirla(kaynak).calistir(yaz, gozlem)
