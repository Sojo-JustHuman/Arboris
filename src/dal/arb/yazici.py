"""Ağaçtan yeniden yazı üretir, istenen dilde.

Ağaç elle değiştirilmiş olabilir; yazılamayan bir ağaç DilHatasi verir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: arb.agac, arb.hata, arb.kelimeler
    Kullananlar: arb.degerler, arb.komut, arb.yol
"""
from decimal import Decimal

from . import agac as A
from .hata import DilHatasi
from .kelimeler import HAZIR, KELIMELER

DILLER = ("tr", "en")
# İşleç önceliği; büyük sayı daha sıkı bağlar.
ONCELIK = {"veya": 1, "ve": 2, "==": 4, "!=": 4, "<": 4, ">": 4, "<=": 4, ">=": 4,
           "+": 5, "-": 5, "*": 6, "/": 6, "//": 6, "%": 6, "**": 8}
DEGIL, TOPLAM, TEKLI, ATOM = 3, 5, 7, 9


def _yazilamaz(mesaj, dugum):
    return DilHatasi("ağaç", mesaj, dugum.satir or None, beklenen="yazıya dökülebilen ağaç",
                     bulunan=type(dugum).__name__, duzeltme="ağacı değiştiren adımı düzeltin.")


def sayi_yazimi(sayi):
    """Üslü gösterim kullanmadan, değeri geri veren en kısa yazım."""
    if type(sayi) is int:
        return str(Decimal(sayi))  # str(int) 4300 basamakta durur
    return format(Decimal(repr(sayi)), "f")


def metin_kacisi(yazi):
    return yazi.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t")


class Yazici:
    def __init__(self, dil="tr"):
        if dil not in DILLER:
            raise ValueError(f"dil {DILLER} olmalı: {dil!r}")
        self.en = dil == "en"

    def kelime(self, tr):
        return KELIMELER[tr] if self.en else tr

    def tur(self, tr):
        return A.TURLER[tr] if self.en else tr

    # --- ifadeler ---

    def ifade(self, d, en_az=0, sonuc_adi=False):
        yazi, oncelik = self._ifade(d, sonuc_adi)
        return f"({yazi})" if oncelik < en_az else yazi

    def _ifade(self, d, s):
        """(yazı, öncelik). s: "özellik" satırındayız, sonuç adı çevrilir."""
        yaz = lambda x, en_az=0: self.ifade(x, en_az, s)
        match d:
            case A.Sabit():
                return self.sabit(d)
            case A.Metin():
                return self.metin(d, s), ATOM
            case A.Ad():
                return (A.SONUC[self.en] if s and d.ad == A.SONUC[0] else d.ad), ATOM
            case A.BuEleman():
                return "_", ATOM
            case A.Liste():
                return "[" + ", ".join(map(yaz, d.ogeler)) + "]", ATOM
            case A.Sira():
                return f"{yaz(d.liste, ATOM)}[{yaz(d.sira)}]", ATOM
            case A.Cagri():
                ad = HAZIR[d.ad] if d.hazir and self.en else d.ad
                return f"{ad}({', '.join(map(yaz, d.girdiler))})", ATOM
            case A.Tekli(islec="-"):
                return "-" + yaz(d.sag, TEKLI), TEKLI
            case A.Tekli(islec="değil"):
                return f"{self.kelime('değil')} {yaz(d.sag, DEGIL)}", DEGIL
            case A.Ikili():
                p = ONCELIK[d.islec]
                if d.islec == "**":        # sağdan bağlanır
                    sol, sag = ATOM, TEKLI
                elif p == 4:               # zincirlenmez
                    sol, sag = TOPLAM, TOPLAM
                else:
                    sol, sag = p, p + 1
                islec = self.kelime(d.islec) if d.islec in ("ve", "veya") else d.islec
                return f"{yaz(d.sol, sol)} {islec} {yaz(d.sag, sag)}", p
        raise _yazilamaz("bu düğüm ifade olarak yazılamaz.", d)

    def sabit(self, d):
        if d.tur in ("tam", "ondalık"):
            yazi = sayi_yazimi(d.deger)
            if d.tur == "ondalık":
                if yazi.lstrip("-") in ("Infinity", "NaN"):
                    raise _yazilamaz("sonsuz ya da sayı olmayan değer yazılamaz.", d)
                if "." not in yazi:
                    yazi += ".0"
            return yazi, TEKLI if yazi.startswith("-") else ATOM
        if d.tur == "mantık":
            return self.kelime("doğru" if d.deger else "yanlış"), ATOM
        return self.kelime(d.tur), ATOM

    def metin(self, d, s=False):
        cikti = []
        for p in d.parcalar:
            if isinstance(p, str):
                cikti.append(metin_kacisi(p).replace("{", "\\{").replace("}", "\\}"))
                continue
            ic = self.ifade(p, 0, s)
            if any(c in ic for c in '{}"'):
                raise _yazilamaz("süslü parantezin içine metin yazılamaz.", p)
            cikti.append("{" + ic + "}")
        return '"' + "".join(cikti) + '"'

    # --- komutlar ---

    def blok(self, komutlar, girinti):
        if not komutlar:
            raise DilHatasi("ağaç", "boş blok yazılamaz.", beklenen="en az bir komut",
                            bulunan="boş blok", duzeltme="bloğa komut ekleyin ya da bloğu silin.")
        return [satir for k in komutlar for satir in self.komut(k, girinti)]

    def komut(self, d, girinti=0):
        bosluk = " " * girinti
        e, k = self.ifade, self.kelime
        ic = girinti + 4
        match d:
            case A.Yaz():
                return [f"{bosluk}{k('yaz')} {e(d.ifade)}"]
            case A.Ata():
                tur = f": {self.tur(d.tur)}" if d.tur else ""
                return [f"{bosluk}{e(d.hedef)}{tur} = {e(d.ifade)}"]
            case A.CagriKomutu():
                return [bosluk + e(d.cagri)]
            case A.Eger():
                satirlar = []
                for i, kol in enumerate(d.kollar):
                    bas = f"{k('değilse')} {k('eğer')}" if i else k("eğer")
                    satirlar.append(f"{bosluk}{bas} {e(kol.kosul)}:")
                    satirlar += self.blok(kol.govde, ic)
                for ad, govde in (("değilse", d.degilse), ("belirsizse", d.belirsizse)):
                    if govde is not None:
                        satirlar.append(f"{bosluk}{k(ad)}:")
                        satirlar += self.blok(govde, ic)
                return satirlar
            case A.Her():
                if self.en:
                    bas = f"for {d.degisken} in {self.dizi(d.dizi)}:"
                else:
                    bas = f"her {d.degisken} {self.dizi(d.dizi)} içinde:"
                return [bosluk + bas] + self.blok(d.govde, ic)
            case A.Surece():
                bas = f"while {e(d.kosul)}:" if self.en else f"{e(d.kosul)} sürece:"
                return [bosluk + bas] + self.blok(d.govde, ic)
            case A.Cik():
                return [bosluk + k("çık")]
            case A.Atla():
                return [bosluk + k("atla")]
            case A.Don():
                return [bosluk + k("dön") + ("" if d.ifade is None else " " + e(d.ifade))]
            case A.Fonksiyon():
                return self.fonksiyon(d)
        raise _yazilamaz("bu düğüm komut olarak yazılamaz.", d)

    def dizi(self, d):
        if not isinstance(d, A.Aralik):
            return self.ifade(d, TOPLAM)
        yazi = (self.ifade(d.bas, TOPLAM) + ("..<" if d.son_haric else "..")
                + self.ifade(d.son, TOPLAM))
        if d.adim is not None:
            yazi += f" {self.kelime('adım')} {self.ifade(d.adim, TOPLAM)}"
        return yazi

    def izin_satiri(self, adlar, girinti):
        adlar = [A.IZINLER[a] if self.en else a for a in adlar]
        return f"{' ' * girinti}{self.kelime('izin')}: {', '.join(adlar)}"

    def fonksiyon(self, f):
        girdiler = ", ".join(g.ad + (f": {self.tur(g.tur)}" if g.tur else "") for g in f.girdiler)
        baslik = f"{f.ad}({girdiler})" + (f" -> {self.tur(f.cikti_turu)}" if f.cikti_turu else "")
        bas = []
        if f.izinler:
            bas.append(self.izin_satiri(f.izinler, 4))
        bas += [f"    {self.kelime('gerekir')}: {self.ifade(g)}" for g in f.gerekir]
        for o in f.ornekler:
            girdi = ", ".join(map(self.ifade, o.girdiler))
            bas.append(f"    {self.kelime('örnek')}: {girdi}{' ' if girdi else ''}-> {self.ifade(o.sonuc)}")
        bas += [f"    {self.kelime('özellik')}: {self.ifade(z, sonuc_adi=True)}" for z in f.ozellikler]
        # Gövdesi tek "dön ifade" olan fonksiyon kısa yazılır.
        if len(f.govde) == 1 and isinstance(f.govde[0], A.Don) and f.govde[0].ifade is not None:
            return [f"{baslik} = {self.ifade(f.govde[0].ifade)}"] + bas
        return [f"{self.kelime('fonksiyon')} {baslik}:"] + bas + self.blok(f.govde, 4)


def yaz_program(program, dil="tr"):
    y = Yazici(dil)
    satirlar = [y.izin_satiri(program.izinler, 0)] if program.izinler else []
    for k in program.komutlar:
        satirlar += y.komut(k)
    return "".join(s + "\n" for s in satirlar)
