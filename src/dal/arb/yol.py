"""Değerin nasıl çıktığını gösterenler: yol, nereden, dokunuş.

yol      gidiş yolunu işleçlerle yazar: y = x * 2 + 1 = 5 * 2 + 1 = 10 + 1 = 11
nereden  değerin satırını ve hangi değerlerden oluştuğunu söyler
dokunuş  içi görünmeyen hazır fonksiyonun girdisine ne yaptığını yazar

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: arb.agac, arb.degerler, arb.dokunus, arb.islemler, arb.yazici
    Kullananlar: arb.calistirici
"""
from contextlib import contextmanager
from dataclasses import dataclass, fields, is_dataclass, replace

from . import agac as A
from . import islemler as I
from .degerler import BELIRSIZ, goster, sayi_mi, yazi
from .dokunus import gozle
from .yazici import ATOM, TEKLI, Yazici, metin_kacisi

GOZLEYENLER = ("yol", "nereden", "dokunuş")
EN_COK_SATIR = 40      # bir yolda gösterilen satır
EN_COK_ASAMA = 30      # bir satırda "=" ile ayrılan aşama
EN_UZUN_ASAMA = 200    # bir aşamanın harf sayısı
EN_DERIN_YOL = 3       # iç içe açılan fonksiyon
EN_UZUN_ZINCIR = 500   # geriye doğru saklanan atama


@dataclass
class Deger(A.Dugum):
    """Yolda, hesabı bitmiş yer."""
    deger: object


class YolYazici(Yazici):
    def _ifade(self, d, s):
        if isinstance(d, Deger):
            deger = goster(d.deger)
            return deger, TEKLI if deger.startswith("-") else ATOM
        yazi, oncelik = super()._ifade(d, s)
        if yazi.startswith("--"):
            yazi = f"-({yazi[1:]})"
        return yazi, oncelik

    def metin(self, d, s=False):
        """Yol geri okunmaz; süslü parantezin içindeki değer tırnaksız gösterilir: "{Ada} merhaba"."""
        parcalar = [metin_kacisi(p if type(p) is str else "{%s}" % (
            yazi(p.deger) if isinstance(p, Deger) else self.ifade(p, 0, s))) for p in d.parcalar]
        return '"' + "".join(parcalar) + '"'


@contextmanager
def sessiz(durum):
    """Yeniden çalıştırma ekrana yazmaz, gözlem eklemez."""
    eski = durum.yaz, durum.gozlem
    durum.yaz, durum.gozlem = lambda satir: None, None
    try:
        yield
    finally:
        durum.yaz, durum.gozlem = eski


# --- kayıt ---

class Kayit:
    __slots__ = ("no", "tur", "satir", "ad", "ifade", "degerler", "onceki", "dallar", "sonuc",
                 "uzunluk", "belirsiz_satir")


def adlar(ifade):
    return tuple(dict.fromkeys(d.ad for d in A.gez(ifade) if isinstance(d, A.Ad)))


def kaydet(o, tur, dugum, ifade, adlar, sonuc, ad=None):
    k = Kayit()
    o.durum.no += 1
    k.no, k.tur, k.satir, k.ad, k.ifade, k.sonuc = o.durum.no, tur, dugum.satir, ad, ifade, sonuc
    k.degerler = {x: o.degerler[x] for x in adlar if x in o.degerler}
    k.onceki = {x: o.kayitlar[x] for x in adlar if x in o.kayitlar}
    k.dallar = o.dallar
    k.uzunluk = 1 + max((x.uzunluk for x in (*k.onceki.values(), *k.dallar)), default=0)
    if k.uzunluk > EN_UZUN_ZINCIR:  # döngüde zincir sonsuza kadar uzamasın
        k.onceki, k.dallar, k.uzunluk = {}, (), 1
    k.belirsiz_satir = None
    if sonuc is BELIRSIZ:
        kaynak = next((x for x in k.onceki.values() if x.belirsiz_satir), None)
        k.belirsiz_satir = kaynak.belirsiz_satir if kaynak else k.satir
    if o.olaylar is not None:
        o.olaylar.append(k)
    return k


# --- nereden ---

def nereden(o, d, deger):
    bas = f"{d.ad} = {goster(deger)}"
    k = o.kayitlar.get(d.ad)
    if k is None:
        return f"{bas} ({o.fonksiyon.ad} fonksiyonunun girdisi)"
    parcalar = [f"{ad} = {goster(v)}" + (f", satır {k.onceki[ad].satir}" if ad in k.onceki else "")
                for ad, v in k.degerler.items()]
    if k.belirsiz_satir and k.belirsiz_satir != k.satir:
        parcalar.append(f"belirsizlik satır {k.belirsiz_satir}'den geliyor")
    return f"{bas} (satır {k.satir}: {YolYazici().ifade(k.ifade)}" + "".join(f"; {p}" for p in parcalar) + ")"


# --- yol ---

@dataclass
class Satir:
    derinlik: int
    tur: str            # ata, eğer, değilse eğer, dön, ifade, çağrı
    ad: str | None
    asamalar: list      # yazılar; ilki kaynaktaki hâli, sonuncusu sonuç

    def yazi(self):
        if self.tur == "çağrı":
            return "    " * self.derinlik + self.asamalar[0] + ":"
        bas = {"ata": f"{self.ad} = ", "ifade": ""}.get(self.tur, f"{self.tur} ")
        return "    " * self.derinlik + bas + " = ".join(self.asamalar)


class _Dolu(Exception):
    """Satır sınırına ulaşıldı."""


class YolCikarici:
    def __init__(self, durum):
        self.durum = durum
        self.satirlar = []
        self.acilmayan = 0  # derinlik sınırı yüzünden içi gösterilmeyen çağrı
        self.yazici = YolYazici()

    def ekle(self, derinlik, tur, ad, ifade, degerler, sonuc):
        """Bir satırı ve o satırda çağrılan, gövdesi uzun fonksiyonların adımlarını ekler."""
        if len(self.satirlar) >= EN_COK_SATIR:
            raise _Dolu
        satir = Satir(derinlik, tur, ad, [])
        self.satirlar.append(satir)
        altlar = []
        satir.asamalar = self.asamalar(ifade, degerler, sonuc, altlar if derinlik < EN_DERIN_YOL else None)
        for cagri, olaylar in altlar:
            if len(altlar) > 1:  # adımlar hangi çağrının, belli olsun
                self.satirlar.append(Satir(derinlik + 1, "çağrı", None, [cagri]))
            for k in olaylar:
                self.ekle(derinlik + 1, k.tur, k.ad, k.ifade, k.degerler, k.sonuc)

    def asamalar(self, ifade, degerler, sonuc, altlar):
        yazilar = [self.yazici.ifade(ifade)]
        if any(isinstance(x, A.Cagri) and x.hazir and x.ad in GOZLEYENLER for x in A.gez(ifade)):
            return [*yazilar, goster(sonuc)]  # yolun yolu çıkarılmaz
        agac = self.yerlestir(ifade, degerler)
        while True:
            yazi = self.yazici.ifade(agac)
            if len(yazilar) >= EN_COK_ASAMA or len(yazi) > EN_UZUN_ASAMA:
                return [*yazilar, "...", goster(sonuc)]
            if yazi != yazilar[-1]:
                yazilar.append(yazi)
            if isinstance(agac, Deger):
                return yazilar
            agac = self.ilerlet(agac, altlar)

    def yerlestir(self, d, degerler):
        """Adların yerine değerlerini koyar; hesaplanacak yeri kalmayan parça değer olur."""
        if isinstance(d, A.Ad):
            return Deger(degerler[d.ad]) if d.ad in degerler else d
        if isinstance(d, A.Sabit):
            return Deger(BELIRSIZ if d.tur == "belirsiz" else d.deger)
        d = self.cocuklarda(d, lambda x: self.yerlestir(x, degerler))
        return self.hazir_deger(d)

    def hazir_deger(self, d):
        """Yazılışı zaten değer olan düğümler ayrı bir aşama sayılmaz: -5, [1, 2], "a"."""
        if isinstance(d, A.Liste) and all(isinstance(x, Deger) for x in d.ogeler):
            return Deger([x.deger for x in d.ogeler])
        if isinstance(d, A.Metin) and all(type(p) is str for p in d.parcalar):
            return Deger("".join(d.parcalar))
        if isinstance(d, A.Tekli) and d.islec == "-" and isinstance(d.sag, Deger) and sayi_mi(d.sag.deger) and d.sag.deger > 0:
            return Deger(-d.sag.deger)
        return d

    @staticmethod
    def cocuklarda(d, f):
        yeni = {}
        for alan in fields(d):
            deger = getattr(d, alan.name)
            if isinstance(deger, list):
                yeni[alan.name] = [f(x) if is_dataclass(x) else x for x in deger]
            elif is_dataclass(deger):
                yeni[alan.name] = f(deger)
        return replace(d, **yeni)

    def ilerlet(self, d, altlar):
        """Hesaplanabilen her yeri bir adım ilerletir."""
        if isinstance(d, Deger):
            return d
        ilerlet = lambda x: self.ilerlet(x, altlar)
        if isinstance(d, A.Ikili) and d.islec in ("ve", "veya"):
            if not isinstance(d.sol, Deger):
                return replace(d, sol=ilerlet(d.sol))
            if d.sol.deger is (d.islec == "veya"):  # sağ yan hiç çalışmaz
                return d.sol
            if not isinstance(d.sag, Deger):
                return replace(d, sag=ilerlet(d.sag))
            return Deger(I.mantik(d.islec, d.sol.deger, d.sag.deger))
        cocuklar = list(A.cocuklar(d))
        if not all(isinstance(c, Deger) for c in cocuklar):
            return self.hazir_deger(self.cocuklarda(d, ilerlet))
        degerler = [c.deger for c in cocuklar]
        match d:
            case A.Ikili():
                return Deger(I.ikili(d)(*degerler))
            case A.Tekli():
                return Deger(I.tekli(d)(*degerler))
            case A.Sira():
                return Deger(I.sirayla_al(d)(*degerler))
            case A.Metin():
                return Deger(I.birlestir([p if type(p) is str else p.deger for p in d.parcalar]))
            case A.Cagri(hazir=True):
                return Deger(I.hazir(d)(*degerler))
            case A.Cagri():
                return self.cagri(d, degerler, altlar)
        raise I.eksik(d, "bu parçanın yolu")

    def cagri(self, d, degerler, altlar):
        islev = self.durum.fonksiyonlar[d.ad]
        ifade = islev.tek_ifade()
        if ifade is not None and not any(
                isinstance(x, A.Cagri) and x.hazir and x.ad in GOZLEYENLER for x in A.gez(ifade)):  # tek ifadelik fonksiyonun yerine gövdesi yazılır
            return self.yerlestir(ifade, dict(zip((g.ad for g in islev.dugum.girdiler), degerler)))
        olaylar = []
        sonuc = islev.cagir(self.durum, d, degerler, olaylar)
        if altlar is None:
            self.acilmayan += 1
        else:
            altlar.append((self.yazici.ifade(d), olaylar))
        return Deger(sonuc)


def _duz_deger(ifade):
    return all(isinstance(d, (A.Sabit, A.Metin, A.Liste)) or isinstance(d, A.Tekli) and isinstance(d.sag, A.Sabit)
               for d in A.gez(ifade))


def _geriye(kayitlar):
    """Kayıtların dayandığı, sabit olmayan atamalar ve koşullar; yakından uzağa, sonra çalışma sırasıyla."""
    sira, gorulen = list(kayitlar), {}
    while sira and len(gorulen) < EN_COK_SATIR - 1:
        k = sira.pop(0)
        if k.no not in gorulen and not _duz_deger(k.ifade):
            gorulen[k.no] = k
            sira += [*k.onceki.values(), *k.dallar]
    return [gorulen[no] for no in sorted(gorulen)]


def yol(o, d, ifade, deger):
    cikarici = YolCikarici(o.durum)
    k = o.kayitlar.get(ifade.ad) if isinstance(ifade, A.Ad) else None
    with sessiz(o.durum):
        try:
            if k is not None:
                for x in _geriye([*k.onceki.values(), *k.dallar]):
                    cikarici.ekle(0, x.tur, x.ad, x.ifade, x.degerler, x.sonuc)
                cikarici.ekle(0, "ata", k.ad, k.ifade, k.degerler, k.sonuc)
            else:
                adlari = adlar(ifade)
                for x in _geriye([o.kayitlar[a] for a in adlari if a in o.kayitlar]):
                    cikarici.ekle(0, x.tur, x.ad, x.ifade, x.degerler, x.sonuc)
                cikarici.ekle(0, "ifade", None, ifade, dict(o.degerler), deger)
            kesildi = False
        except _Dolu:
            kesildi = True
    if o.durum.gozlem is not None:
        o.durum.gozlem.append({
            "tur": "yol", "satir": d.satir, "ifade": YolYazici().ifade(ifade), "sonuc": deger, "kesildi": kesildi,
            "acilmayan": cikarici.acilmayan,
            "satirlar": [{"derinlik": s.derinlik, "tur": s.tur, "ad": s.ad, "asamalar": s.asamalar}
                         for s in cikarici.satirlar]})
    satirlar = [s.yazi() for s in cikarici.satirlar]
    if kesildi:
        satirlar.append("... (yolun kalanı yazılmadı)")
    elif cikarici.acilmayan:
        satirlar.append(f"... (daha derindeki {cikarici.acilmayan} çağrının içi açılmadı)")
    return "\n".join(satirlar)


# --- dokunuş ---

def _not_yazisi(n):
    if n["islem"] == "gez":
        return "elemanları baştan sona gezdi"
    if n["islem"] == "uzunluk":
        return "uzunluğuna baktı"
    if "sag" not in n:  # tek değere bakan işlemler: eksi, mutlak, yuvarla, düz sayı
        return f"{n['islem']}({goster(n['sol'])})" + (f" = {goster(n['sonuc'])}" if "sonuc" in n else "")
    return f"{goster(n['sol'])} {n['islem']} {goster(n['sag'])} = {goster(n['sonuc'])}"


def dokunus(o, d, cagri, degerler):
    sonuc = I.hazir(cagri)(*degerler)
    notlar = []
    calisti = I.girdi_denetle(cagri, degerler)
    if calisti:
        gorulen = gozle(I.HAZIR_ISLER[cagri.ad][0], degerler)
        notlar = gorulen["dokunuslar"]
        if gorulen["sonuc"] != sonuc:  # casus sonucu değiştirdiyse gösterilen dokunuşlar yanlış olur
            raise AssertionError(f"dokunuş {cagri.ad} sonucunu değiştirdi")
    if o.durum.gozlem is not None:
        o.durum.gozlem.append({"tur": "dokunuş", "satir": d.satir, "ad": cagri.ad, "girdiler": degerler,
                               "sonuc": sonuc, "dokunuslar": list(notlar)})
    satirlar = [f"{cagri.ad}({', '.join(map(goster, degerler))}) = {goster(sonuc)}"]
    satirlar += ["    " + _not_yazisi(n) for n in notlar[:EN_COK_SATIR]]
    if len(notlar) > EN_COK_SATIR:
        satirlar.append(f"    ... ve {len(notlar) - EN_COK_SATIR} dokunuş daha")
    if not calisti:
        satirlar.append("    girdi belirsiz olduğu için çalıştırılmadı")
    elif not notlar:
        satirlar.append("    dokunuş görünmüyor; yalnız girdi ve çıktı biliniyor")
    return "\n".join(satirlar)
