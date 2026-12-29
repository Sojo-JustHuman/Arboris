"""Etkileşimli programı sohbette anlatmak, oynatmak, sözle düzeltmek ve onaylanınca saklamak.

Program kullanıcının tarifinden kurulur (``dal.kod.etkilesim_oku``). Burada: ne anlaşıldığı **programın kendisinden**
Türkçeye çevrilip gösterilir (tariften değil: yanlış anlaşılan bir söz burada görünür), kendi kendine oynanan bir
deneme gösterilir, "oyna" denince sohbette oynanır, "şunu da ekle: …" ve "X yerine Y" ile tarif değişir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.birikim, dil.metin, kod.etkilesim, kod.etkilesim_oku,
        kod.etkilesim_sans, kod.etkilesim_tamam, kod.ogretim
    Kullananlar: dil.sohbet
"""

from __future__ import annotations

import re
import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

from dal.core.birikim import Parca
from dal.dil.metin import fold, tr_lower
from dal.kod import etkilesim_sans as sn
from dal.kod.etkilesim import Calisan, Calismadi, Dugum, Etkilesim, dugumler, kucuk, ornek_oyun
from dal.kod.etkilesim_oku import EtkilesimSonucu, baslik, tariften
from dal.kod.etkilesim_tamam import cift, ogrenilenle, olmayan_parcalar, yerine_koy

ALAN = "etkilesim"
#: bir sayı aralığı ve onunla yapılacak iş; aralık değilse okuyucu zaten kurmaz
ARALIK = re.compile(r"\b(?:kadar|dek|degin|arasi(?:nda)?(?:ki\w*)?|geriye)\b.*\b(?:yaz|goster|soyle|listele|say|topla)\w*|"
                    r"\b(?:yaz|goster|soyle|listele|say)\w*\b.*\b(?:kadar|arasindaki)\b|\bgeri(?:ye)? say", re.S)
OYNA = re.compile(r"^\W*(?:hadi |simdi |tekrar |yeniden |bir daha )?(?:oyna(?:yalim|t|mak istiyorum)?|baslat|basla|calistir|dene(?:yelim)?)"
                  r"(?: hadi| bakalim)?\W*$")
BIRAK = re.compile(r"^\W*(?:birak|oyunu birak|oyundan cik|programi birak|programi kapat|oyunu kapat|oyunu bitir)\W*$")
VAZGEC = re.compile(r"^\W*(?:bosver|vazgectim|vazgec|gerek yok|istemiyorum|iptal)\W*$")
ATLA = re.compile(r"^\W*(?:(?:orayi|onu|o kismi|orasini|bunu) )?(?:atla|cikar|sil)\W*$")
#: "zar at demek 1 ile 6 arasında bir sayı tut demek"
_DEMEK = re.compile(r"^\W*(?P<eski>.+?)[\"”'’,]* (?:demek|derken|yani)[ ,:]+(?P<yeni>.+?)(?: (?:demek|demektir|demek istedim|demek istiyorum))?\W*$",
                    re.S)
EKLE = re.compile(r"^\W*(?:(?:sunu|bunu|sunlari)(?: da)? ekle|ekle|ayrica|bir de|sunu da yap)\b\W*(?P<ek>.+)$", re.S)
_IS_FIILI = frozenset("yaz sor tut koy yap de soyle sec iste ekle azalt artir bitir".split())  # noqa: SIM905
_YERINE = re.compile(r"^\W*(?:hayir\W+|yanlis\W+)?(?P<eski>.+?) yerine (?P<yeni>.+?)(?: (?:de|desin|yaz|yazsin|olsun|soyle|sor|tut|koy|yap))?\W*$")


@dataclass
class Durum:
    """Sohbetteki etkileşimli program: tarifi bekleniyor, yazıldı ya da oynanıyor."""

    ad: str = ""
    tarif: str = ""  # kullanıcının cümleleri
    sonuc: EtkilesimSonucu | None = None  # yazıldıysa
    calisan: Calisan | None = None  # oynanıyorsa
    sakli: bool = False
    baska: int = 0  # tarif beklerken araya giren, tarif olmayan mesaj sayısı
    takilan: tuple[int, int] | None = None  # tarif yarım: anlamadığım kısmın yeri; kullanıcının cevabı oraya konur
    neden: str = ""  # tarif yarım: niye kuramadım
    sozler: list[tuple[str, str]] = field(default_factory=list)  # bu tarifte öğrettiği sözler; onaylayınca saklanır
    okunan: list[tuple[str, str]] = field(default_factory=list)  # daha önce öğrettiği, bu tarifte kullandığım sözler
    taze: bool = True  # son cevap bu programdı: "doğru", "şunu da ekle" ona söylenmiştir


@dataclass
class Cevap:
    metin: str
    kod: str = ""
    durum: Durum | None = field(default=None)


# ---------------------------------------------------------------- program → Türkçe


_ISARET = {"==": "=", "!=": "≠", ">": ">", "<": "<", ">=": "≥", "<=": "≤"}


class _Anlatan:
    def __init__(self, e: Etkilesim) -> None:
        self.e = e
        self.adlar: dict[str, str] = {}
        for d in dugumler(e.govde):
            if d[0] == "sor":
                self.adlar[d[1]] = "cevabın"
            elif d[0] == "rastgele":
                self.adlar[d[1]] = "bu miktar" if d[1].startswith("miktar") else "tuttuğum sayı" + (d[1][len("tutulan"):] and f" ({d[1][len('tutulan'):]})")
            elif d[0] in ("sec", "listeden"):
                self.adlar[d[1]] = "seçtiğim"
        sorular = [d for d in dugumler(e.govde) if d[0] == "sor"]
        if len({d[1] for d in sorular}) > 1:
            self.adlar |= {d[1]: f"“{self.soru(d[2])}” cevabın" for d in sorular}
        self.adlar |= {"deneme": "deneme sayısı", "dogru": "doğru sayısı", "puan": "puan", "girilenler": "girdiklerin"}
        self.dolasan = {d[1] for d in dugumler(e.govde) if d[0] == "aralik"}
        self.adlar |= dict.fromkeys(self.dolasan, "sayı")
        if self.dolasan:
            self.adlar |= {d[1]: "biriken sayılar" for d in dugumler(e.govde) if d[0] == "ekle" and d[2][1] in self.dolasan and d[1] not in e.adlar}
        self.adlar |= e.adlar
        self.sanslar, self.sans_kosulu, self.sans_kalani = sn.anlat(e.govde)
        self.basladi: set[str] = set()

    def soru(self, s: list[Dugum]) -> str:
        return " ".join(str(x[1]) if x[0] in ("metin", "sayi") else self.deger(x) for x in s).rstrip(":? ")

    def deger(self, x: Dugum) -> str:
        t = x[0]
        if t == "metin":
            return f"“{x[1]}”"
        if t == "sayi":
            return str(x[1])
        if t == "ad":
            return self.adlar.get(x[1], str(x[1]))
        if t == "fn":
            return f"{x[1].replace('_', ' ')}({self.deger(x[2])})"
        if t == "yuv":
            return self.deger(x[1])
        if t == "boy":
            return f"{self.deger(x[1])} içindekilerin sayısı"
        if t == "kac":
            return f"{self.deger(x[1])} içindeki {self.deger(x[2])} sayısı"
        if t == "birles":
            return f"{self.deger(x[1])} içindekiler"
        if t == "liste":
            return ", ".join(self.deger(a) for a in x[1])
        return f"{self.deger(x[1])} {'×' if t == '*' else '÷' if t == '/' else t} {self.deger(x[2])}"

    def kosul(self, k: Dugum) -> str:
        t = k[0]
        if self.sanslar and repr(k) in self.sans_kosulu:
            return self.sans_kosulu[repr(k)]
        ic = k[1] if t == "degil" else k
        if ic[0] == "fn" and (m := re.fullmatch(r"(?:sayi_)?(?:(\d+)_\w+_(?:bolunur|kati)|(cift))_mi", ic[1])):
            soz = (f"{m.group(1)} ile tam " + ("bölünmüyorsa" if t == "degil" else "bölünüyorsa")) if m.group(1) else (
                "tekse" if t == "degil" else "çiftse")
            return f"{self.deger(ic[2])} {soz}"
        if ic[0] == "icinde":
            return f"{self.deger(ic[1])} içinde {self.deger(ic[2])} {'yoksa' if t == 'degil' else 'varsa'}"
        if k[-1] == ("sayi", 0) and k[1][0] == "boy" and t in ("==", ">", "!="):
            return f"{self.deger(k[1][1])} {'boşsa' if t == '==' else 'boş değilse'}"
        if t in ("ve", "veya"):
            return f"{self.kosul(k[1])} {t} {self.kosul(k[2])}"
        if t == "degil":
            return f"şu doğru değilse: {self.kosul(k[1])}"
        if t == "fn":
            return f"{self.deger(k[2])} için “{k[1].removesuffix('_mi').replace('_', ' ')}” doğruysa"
        if t == "yok":
            return "bitirme sözünü yazarsan"
        if t == "ad":
            return f"{self.deger(k)} boş değilse"
        return f"{self.deger(k[1])} {_ISARET[t]} {self.deger(k[2])} ise"

    def blok(self, b: list[Dugum], g: int) -> list[str]:
        out: list[str] = []
        bosluk = "  " * g + "- "
        for d in b:
            t = d[0]
            if t == "sor":
                bitir = f" (bitirmek için “{d[4]}”)" if d[4] is not None else ""
                out.append(f"{bosluk}“{self.soru(d[2])}” diye sorarım{bitir}")
            elif t == "rastgele" and d[1] in self.sanslar:
                continue
            elif t == "rastgele":
                miktar = d[1].startswith("miktar")
                out.append(f"{bosluk}{d[2]} ile {d[3]} arasında rastgele bir {'miktar seçerim' if miktar else 'sayı tutarım'}")
            elif t == "sec":
                out.append(f"{bosluk}rastgele birini seçerim: {', '.join(d[2] if len(d) < 4 else [f'{a} ({sn.pay_yaz(p)})' for a, p in zip(d[2], d[3], strict=True)])}")
            elif t == "yaz":
                out.append(f"{bosluk}yazarım: {' '.join(self.deger(x) for x in d[1])}")
            elif t == "eger":
                for k, ic in d[1]:
                    out += [f"{bosluk}{self.kosul(k)}:", *self.blok(ic, g + 1)]
                if d[2] is not None:
                    a = d[1][0][0][1][1] if d[1][0][0][0] == "<=" else ""
                    out += [f"{bosluk}{self.sans_kalani.get(a, 'hiçbiri değilse') if isinstance(a, str) else 'hiçbiri değilse'}:", *self.blok(d[2], g + 1)]
            elif t == "dur":
                out.append(f"{bosluk}tekrarlamayı bitiririm")
            elif t == "tekrar":
                out.append(f"{bosluk}{'sıradaki sayıya geçerim' if self.dolasan else 'başa dönerim'}")
            elif t == "dongu":
                out += [f"{bosluk}bitene kadar tekrarlarım:", *self.blok(d[1], g + 1)]
            elif t == "aralik":
                kacar = abs(d[4]) > 1
                kacar = f" (her seferinde {abs(d[4])} ilerleyerek)" if kacar else ""
                yon = "" if d[4] > 0 else ", geriye doğru"
                out += [f"{bosluk}ilk sayı {self.deger(d[2])}, son sayı {self.deger(d[3])}; sırayla{yon} her sayıda{kacar}:",
                        *self.blok(d[5], g + 1)]
            elif t == "kez":
                out += [f"{bosluk}en çok {d[1]} kez tekrarlarım:", *self.blok(d[3], g + 1)]
                if d[4] is not None:
                    out += [f"{bosluk}{d[1]} kezde bitmezse:", *self.blok(d[4], g + 1)]
            elif t == "ata" and d[2][0] in ("+", "-"):
                kadar = self.deger(d[2][2]) + ("" if d[2][2][0] == "sayi" else " kadar")
                out.append(f"{bosluk}{self.adlar.get(d[1], d[1])} {kadar} {'artar' if d[2][0] == '+' else 'azalır'}")
            elif t == "listeden":
                out.append(f"{bosluk}{self.adlar.get(d[2], d[2])} içinden rastgele birini seçerim")
            elif t == "cikar":
                out.append(f"{bosluk}{self.adlar.get(d[1], d[1])} içinden {self.deger(d[2])} çıkarırım (yoksa bir şey olmaz)")
            elif t == "gez":
                out.append(f"{bosluk}{self.adlar.get(d[2], d[2])} içindekileri alt alta yazarım")
            elif t == "ekle" and d[1] in self.e.adlar:
                out.append(f"{bosluk}{self.adlar[d[1]]} içine {self.deger(d[2])} koyarım")
            elif t == "ata" and d[2][0] == "liste" and d[1] in self.e.adlar:
                ne = f"şunlarla başlar: {self.deger(d[2])}" if d[2][1] else "boşalır" if g or d[1] in self.basladi else "boş başlar"
                out.append(f"{bosluk}{self.adlar[d[1]]} {ne}")
                self.basladi.add(d[1])
            elif t == "ata" and d[1] in self.e.adlar:
                out.append(f"{bosluk}{self.adlar[d[1]]} {self.deger(d[2])} {'olur' if g or d[1] in self.basladi else 'ile başlar'}")
                self.basladi.add(d[1])
            elif t == "ekle":
                out.append(f"{bosluk}{'sayıyı biriktiririm' if d[2][1] in self.dolasan else 'cevabını listeye eklerim'}")
        return out


def acikla(e: Etkilesim) -> str:
    """Programın ne yaptığı, programın kendisinden okunarak."""
    return "\n".join(_Anlatan(e).blok(e.govde, 0))


def _deneme(s: EtkilesimSonucu) -> str:
    assert s.sinama is not None
    o = ornek_oyun(s.sinama)
    if not o.cevaplar:  # soru yok: yalnız yazdıkları
        satirlar = [x for _, x in o.satirlar]
        return "\n".join(satirlar if len(satirlar) <= 20 else [*satirlar[:16], "…", *satirlar[-3:]])
    satirlar = [f"{'sen' if k == 'ben' else 'program'}: {x}" for k, x in o.satirlar]
    if len(satirlar) > 16:
        satirlar = [*satirlar[:8], "…", *satirlar[-6:]]
    return "\n".join(satirlar)


# ---------------------------------------------------------------- cevaplar

def anlat(d: Durum, bas: str = "") -> Cevap:
    """Program kurulduysa: anladığım, kod, kendi denemem ve ne yapabileceğin."""
    s = d.sonuc
    assert s is not None and s.program is not None and s.sinama is not None
    uyari = ""
    if s.sinama.gorulmeyen:
        an = _Anlatan(s.program)
        uyari = ("\n\n**Dikkat:** " + str(len(s.sinama.oyunlar)) + " denemede şu durum hiç olmadı, sınayamadım: "
                 + "; ".join(an.kosul(k) for k in s.sinama.gorulmeyen) + ".")
    if s.eksik:
        uyari += ("\n\n**Eksik olabilir:** şu durumlarda ne olacağını söylemedin: " + "; ".join(s.eksik[:6])
                  + (" …" if len(s.eksik) > 6 else "") + ".")
    if s.yazim:
        uyari += "\n\n**Yazım:** " + ", ".join(f"“{a}” sözünü “{b}”" for a, b in dict.fromkeys(s.yazim)) + " diye okudum."
    if s.duz_yazi:
        uyari += ("\n\n**Olduğu gibi yazdım:** " + ", ".join(f"“{x}”" for x in dict.fromkeys(s.duz_yazi))
                  + ". Bir hesap ya da başka bir şey demek istediysen söyle.")
    if d.okunan:
        uyari += ("\n\n**Öğrettiğin sözler:** " + ", ".join(f"“{a}” sözünü “{b}”" for a, b in dict.fromkeys(d.okunan))
                  + " diye okudum.")
    son = "Doğruysa “doğru” yaz, saklarım." if d.ad else "Saklamamı istersen “adı … olsun” yaz."
    sorulu = any(x[0] in ("sor", "rastgele", "sec", "listeden") for x in dugumler(s.program.govde))
    dene = (f"Kendi kendime {len(s.sinama.biten)} kez sonuna kadar oynadım, bir kısmını gerçek Python'da tekrarladım; aynı sonucu verdi. "
            f"Biri şöyle geçti:" if sorulu else "Çalıştırdım, gerçek Python'da da aynı sonucu verdi. Yazdıkları:")
    oyna = "**“oyna”** yaz, burada oynayalım." if sorulu else "**“çalıştır”** yaz, hepsini burada göstereyim."
    metin = (f"{bas or (f'“{d.ad}” programını' if d.ad else 'Programı') + ' senin tarifinden kurdum. Anladığım:'}\n\n{acikla(s.program)}\n\n"
             f"```python\n{s.kod}```\n"
             f"{dene}\n```\n{_deneme(s)}\n```{uyari}\n\n"
             f"{oyna} {son} Yanlış ya da eksikse sözle düzelt: “şunu da ekle: …” ya da "
             "“… yerine … olsun”.")
    return Cevap(metin, s.kod, d)


def tarif_iste(ad: str) -> Cevap:
    """"sayı tahmin oyunu yap": ne istendiği belli, nasıl olduğu değil. Uydurmam, sorarım."""
    ekran = ("Düğmesi, resmi olan bir ekran yapamam; yazıyla konuşan bir program yazarım.\n\n"
             if re.search(r"\buygulama", fold(tr_lower(ad))) else "")
    return Cevap(f"{ekran}“{ad}” nasıl bir şey bilmiyorum, uydurmayacağım. Bana kendi cümlelerinle anlatırsan programı yazarım. "
                 "Şunları bilmem yeter:\n\n"
                 "- **Başta** ne yapayım? (sayı tutmak, birini seçmek)\n"
                 "- Sana **ne sorayım**?\n"
                 "- Cevabına göre **ne diyeyim**? (“büyükse \"…\" de, değilse \"…\" de”)\n"
                 "- **Ne zaman biter**? (“bilene kadar”, “5 kere”, “dur yazana kadar”)\n\n"
                 "Söyleyeceklerimi tırnak içinde yaz; anlamadığım yer olursa yalnız orasını sorarım.", durum=Durum(ad=ad))


def anlamadim(s: EtkilesimSonucu, d: Durum) -> Cevap:
    if s.bilinmeyen:
        soz = ", ".join(f"“{x}”" for x in s.bilinmeyen[:5])
        neden = f"Şunun ne yapmamı istediğini anlayamadım: {soz}." + (f" ({s.neden})" if s.neden else "")
    else:
        neden = f"Programı kuramadım: {s.neden}."
    return Cevap(f"Tarifinin bir kısmını anladım. {neden}\n\nTahminle program yazmam. O kısmı başka türlü söyleyip tarifi yeniden "
                 "yazar mısın? Vazgeçersen “boşver” de.", durum=d)


def kur(ad: str, tarif: str, programlar: Iterable[Parca] = (), sozler: dict[str, str] | None = None) -> Durum:
    """Tarifi okur. ``sozler``: kullanıcının daha önce öğrettiği söyleyişler (yalnız takılırsam denenir)."""
    tarif, s, okunan = ogrenilenle(tarif, sozler or {}, programlar)
    return Durum(ad=ad, tarif=tarif, sonuc=s, okunan=okunan)


# ---------------------------------------------------------------- yarım kalan tarif: yalnız takıldığım yeri sormak

def _goster(tarif: str, yer: tuple[int, int]) -> str:
    """Takıldığım kısım, çevresiyle birlikte ve koyu."""
    a, b = yer
    once, sonra = tarif[:a].split(), tarif[b:].split()
    bas = ("… " if len(once) > 10 else "") + " ".join(once[-10:])
    son = " ".join(sonra[:10]) + (" …" if len(sonra) > 10 else "")
    ara = "" if not sonra or tarif[b:b + 1] in ".,;:!?" else " "
    return " ".join(f"{bas} **{' '.join(tarif[a:b].split())}**{ara}{son}".split())


def olmayan(d: Durum) -> Cevap | None:
    """Tarif bende hiç olmayan parçalar istiyorsa: başka sözlerle yazdırmak boşuna, bunu söylerim."""
    yok = olmayan_parcalar(d.tarif)
    if not yok:
        return None
    satirlar = "\n".join(f"- **{ad}:** " + ", ".join(f"“{x}”" for x in gecen[:5]) + (" …" if len(gecen) > 5 else "") for ad, gecen in yok)
    return Cevap("Bu programı henüz kuramam. Senin anlatımında bir yanlış yok; istediğin şu parçalar bende yok:\n\n"
                 f"{satirlar}\n\nBaşka sözlerle yazman bunu değiştirmez, uydurma bir program da yazmam.\n\n"
                 "Şimdilik soru sormayı, rastgele seçmeyi, olasılığı, koşulu, tekrarı; hak, puan ve senin adlandırdığın değerleri saymayı, çanta gibi listelere koyup çıkarmayı biliyorum. Bu parçalar olmadan "
                 "küçük bir bölümünü tarif edersen onu kurabilirim. Vazgeçersen “boşver” de.", durum=Durum(ad=d.ad))


def yarim(d: Durum, bas: str = "Tarifini aklımda tuttum.") -> Cevap:
    """Kuramadığım tarif: yalnız takıldığım kısmı sorar, kalanını saklar."""
    s = d.sonuc
    assert s is not None
    c = olmayan(d)
    if c is not None:
        return c
    n = Durum(ad=d.ad, tarif=d.tarif, takilan=s.takilan, neden=s.neden, sozler=d.sozler, okunan=d.okunan)
    neden = f"\n\n({s.neden[:1].upper() + s.neden[1:]}.)" if s.neden else ""
    if s.takilan is None:
        ne = (s.neden or "ne yapmamı istediğini bulamadım").rstrip("?")
        return Cevap(f"{bas} Ama programı kuramadım: {ne}.\n\nEksik olanı yaz, tarifine "
                     "ekleyeyim. İstersen tarifi baştan da yazabilirsin. Vazgeçersen “boşver” de.", durum=n)
    return Cevap(f"{bas} Yalnız koyu yazdığım kısmı anlamadım:\n\n> {_goster(d.tarif, s.takilan)}{neden}\n\n"
                 "**Yalnız o kısmı** başka sözlerle yaz, yerine koyayım; tarifi yeniden yazman gerekmez. O kısım gerekmiyorsa "
                 "“atla”, vazgeçersen “boşver” de.", durum=n)


def tamamla(d: Durum, metin: str, programlar: Iterable[Parca] = (), sozler: dict[str, str] | None = None) -> Cevap | None:
    """Yarım tarifi beklerken gelen söz: takıldığım kısmın yenisi, eksik olan cümle ya da baştan yazılmış tarif.
    Hiçbirine benzemiyorsa None."""
    programlar = list(programlar)
    f = fold(tr_lower(metin))
    ayni_boy = len(f) == len(metin)
    yeni, ciftler = "", list(d.sozler)
    if d.takilan is not None and ATLA.match(f):
        a, b = d.takilan
        return _sonraki(d, d.tarif[:a] + d.tarif[b:].lstrip(" ,"), programlar, sozler, "O kısmı çıkardım.", ciftler)
    butun = tariften(metin, programlar)
    uzun = len(metin.split()) >= 0.6 * len(d.tarif.split())
    if (uzun and (butun.program is not None or butun.adim >= 2)) or (d.takilan is None and butun.program is not None):
        k = kur(d.ad, metin, programlar, sozler)
        assert k.sonuc is not None
        return anlat(k) if k.sonuc.program is not None else yarim(k, "Yeni tarifini aldım.")
    m = _DEMEK.match(f) if ayni_boy else None
    y = _YERINE.match(f) if ayni_boy and m is None else None
    yer = d.takilan
    soz, acikca = metin, False
    if m or y:
        g = m or y
        assert g is not None
        eski, soz2 = (metin[g.start(x):g.end(x)].strip(" \"“”'") for x in ("eski", "yeni"))
        ft = fold(tr_lower(d.tarif))
        t = re.search(rf"(?<!\w){re.escape(fold(tr_lower(eski)))}(?!\w)", ft) if len(ft) == len(d.tarif) else None
        if t is not None:
            yer, soz, acikca = t.span(), soz2, True
    elif ayni_boy and (e := EKLE.match(f)) is not None:
        yer, soz = None, metin[e.start("ek"):]
    soz = re.sub(r"^\W*(?:yani|şey|sey)\s+|\s+(?:demek(?:tir)?|demek istedim|demek istiyorum)\W*$", "", soz.strip(), flags=re.I)
    if yer is None:
        yeni = f"{d.tarif.rstrip().rstrip('.')}. {soz}"
        s = tariften(yeni, programlar)
        if s.program is not None or (s.takilan is None and s.neden and s.neden != d.neden):
            return _sonraki(d, yeni, programlar, sozler, "Tarifine ekledim.", ciftler)
    else:
        k2 = yerine_koy(d.tarif, yer, soz, d.neden, programlar, acikca)
        if k2 is not None:
            c = cift(k2.eski, k2.yeni)
            return _sonraki(d, k2.tarif, programlar, sozler, "Tamam, o kısmı anladım.", [*ciftler, *([c] if c else [])])
    if butun.program is not None:
        return anlat(kur(d.ad, metin, programlar, sozler))
    if not butun.adim and not butun.fiil:
        return None
    ayni = Durum(d.ad, d.tarif, EtkilesimSonucu(neden=d.neden, takilan=d.takilan), sozler=d.sozler, okunan=d.okunan)
    return yarim(ayni, f"“{metin.strip() if len(metin) <= 80 else metin.strip()[:80] + '…'}” sözünü de anlayamadım; tarifin duruyor. "
                 "Olduğu gibi yazmamı istediğin bir sözse tırnak içine al.")


def _sonraki(d: Durum, tarif: str, programlar: Iterable[Parca], sozler: dict[str, str] | None, bas: str,
             ciftler: list[tuple[str, str]]) -> Cevap:
    k = kur(d.ad, tarif, programlar, sozler)
    k.sozler, k.okunan = ciftler, [*d.okunan, *k.okunan]
    assert k.sonuc is not None
    if k.sonuc.program is None:
        return yarim(k, bas)
    return anlat(k, f"{bas} “{d.ad}” programını kurdum. Anladığım:" if d.ad else f"{bas} Programı kurdum. Anladığım:")


def _satirlar(c: Calisan, yazilan: list[str]) -> str:
    return "\n".join([*yazilan, *([f"**{c.soru[3]}**"] if c.soru is not None else [])])


def oynat(d: Durum) -> Cevap:
    """Programı sohbette başlatır; sonraki mesajlar programa verilen cevaplardır."""
    assert d.sonuc is not None and d.sonuc.program is not None
    c = Calisan(d.sonuc.program)
    d.calisan = c
    try:
        yazilan = c.baslat()
    except Calismadi as h:
        d.calisan = None
        return Cevap(f"Program hata verdi: {h}.", durum=d)
    return _tur(d, c, yazilan, "(Çıkmak için “bırak” yaz.)\n\n")


def cevap_ver(d: Durum, metin: str) -> Cevap:
    c = d.calisan
    assert c is not None
    if BIRAK.match(fold(tr_lower(metin))) and not (c.soru is not None and c.soru[2] == kucuk(metin.strip())):
        d.calisan = None
        return Cevap("Bıraktım. Yeniden başlamak için “oyna” yaz.", durum=d)
    try:
        return _tur(d, c, c.devam(metin))
    except Calismadi as h:
        d.calisan = None
        return Cevap(f"Program bu cevapta hata verdi ({h}). Bunu denemelerimde görmemiştim; düzeltmek için tarifi değiştirebilirsin.",
                     durum=d)


def _tur(d: Durum, c: Calisan, yazilan: list[str], bas: str = "") -> Cevap:
    if not c.bitti:
        return Cevap(bas + _satirlar(c, yazilan), durum=d)
    d.calisan = None
    sonra = "Bir daha için “oyna” yaz." + ("" if d.sakli else " Program doğruysa “doğru” yaz, saklarım." if d.ad else
                                           " Saklamamı istersen “adı … olsun” yaz.")
    return Cevap("\n".join([*yazilan, "", f"(Program bitti. {sonra})"]).strip(), durum=d)


# ---------------------------------------------------------------- sözle düzeltme

def duzelt(d: Durum, metin: str, programlar: Iterable[Parca] = ()) -> Cevap | None:
    """"şunu da ekle: …", "100 yerine 50 olsun": tarif değişir, program yeniden kurulur. Düzeltme değilse None."""
    f = fold(tr_lower(metin))
    if len(f) != len(metin):
        metin = f
    m = EKLE.match(f)
    if m:
        ek = metin[m.start("ek"):].strip()
        yeni = f"{d.tarif.rstrip().rstrip('.')}. {ek}"
    else:
        m = _YERINE.match(f)
        if m is None:
            return None
        eski, yerine = (metin[m.start(a):m.end(a)].strip(" \"“”'") for a in ("eski", "yeni"))
        kalip = re.compile(rf"(?<!\w){re.escape(fold(tr_lower(eski)))}(?!\w)")
        ft = fold(tr_lower(d.tarif))
        yerler = list(kalip.finditer(ft)) if len(ft) == len(d.tarif) else []
        if not yerler:
            return Cevap(f"Tarifinde “{eski}” geçmiyor, neyi değiştireceğimi bulamadım. Tarifin şöyleydi:\n\n> {d.tarif}", durum=d)
        if (son := re.search(r"\W(yaz|sor|tut|koy|yap|de|soyle)\W*$", f)) and fold(tr_lower(eski)).split()[-1] in _IS_FIILI:
            yerine = metin[m.start("yeni"):son.end(1)].strip(" \"“”'")  # "… seç yerine … seç ve yaz": "yaz" da tarifin parçası
        yeni = d.tarif
        for y in reversed(yerler):
            yeni = yeni[:y.start()] + yerine + yeni[y.end():]
    s = tariften(yeni, programlar)
    if s.program is None:
        c = anlamadim(s, d)
        return Cevap(c.metin.replace("Tarifinin bir kısmını anladım.", "Bunu tarife ekleyemedim, önceki program duruyor.")
                     .replace("tarifi yeniden yazar mısın", "yeniden dener misin"), durum=d)
    if d.sonuc is not None and s.kod == d.sonuc.kod:
        return Cevap("Bunu ekleyince program değişmedi; demek ki istediğini anlamadım. Başka türlü söyler misin?", durum=d)
    return anlat(Durum(d.ad, yeni, s, sozler=d.sozler, okunan=d.okunan), "Tarifini değiştirip programı yeniden kurdum. Şimdi anladığım:")


# ---------------------------------------------------------------- saklama

def sakla(birikim: Any, d: Durum) -> Parca:
    """Onaylanan program: kullanıcının tarifi ve ondan kurulan kod. Eskisi arşive gider."""
    from dal.kod.ogretim import ad_kimligi

    assert d.sonuc is not None
    p: Parca = birikim.degistir(Parca(ALAN, ad_kimligi(d.ad), (), {"tarif": d.tarif, "kod": d.sonuc.kod}, (), "?", d.ad,
                                      "kullanıcının tarifi", tarih=time.time()))
    return p


def bul(birikim: Any, metin: str) -> Parca | None:
    """Mesajda adı geçen saklı program (en uzun ad önce)."""
    f = " ".join(re.findall(r"\w+", fold(tr_lower(metin))))
    parcalar: dict[str, Parca] = birikim.alan_parcalari(ALAN)
    for p in sorted(parcalar.values(), key=lambda p: -len(p.aciklama)):
        ad = " ".join(re.findall(r"\w+", fold(tr_lower(p.aciklama))))
        if ad and re.search(rf"\b{re.escape(ad)}", f):
            return p
    return None


def geri_getir(p: Parca, programlar: Iterable[Parca] = ()) -> Durum | None:
    """Saklı tariften programı yeniden kurar. Aynı kod çıkmazsa None (eski kod gösterilir, oynanmaz)."""
    d = Durum(ad=p.aciklama, tarif=str(p.govde.get("tarif", "")), sakli=True)
    d.sonuc = tariften(d.tarif, programlar)
    return d if d.sonuc.program is not None and d.sonuc.kod == p.govde.get("kod") else None


def sakliyi_anlat(p: Parca, d: Durum | None) -> Cevap:
    tarih = time.strftime("%d.%m.%Y", time.localtime(p.tarih)) if p.tarih else "daha önce"
    bas = (f"“{p.aciklama}” programını biliyorum: {tarih} tarihinde sen tarif etmiştin, ben kurmuştum, sen onaylamıştın.\n\n"
           f"> {p.govde.get('tarif', '')}\n\n```python\n{p.govde.get('kod', '')}```\n")
    if d is None:
        return Cevap(bas + "Okuma biçimim o günden beri değişmiş: aynı tariften bugün başka bir program çıkıyor. Yukarıdaki, "
                     "senin onayladığın. Burada oynamak için tarifini yeniden yazıp onaylaman gerekir.", str(p.govde.get("kod", "")))
    return Cevap(bas + "**“oyna”** yaz, burada oynayalım. Değiştirmek için: “şunu da ekle: …” ya da “… yerine … olsun”.",
                 str(p.govde.get("kod", "")), d)


__all__ = ["ALAN", "BIRAK", "OYNA", "VAZGEC", "Cevap", "Durum", "anlamadim", "anlat", "baslik", "bul", "cevap_ver", "duzelt",
           "geri_getir", "kur", "olmayan", "oynat", "sakla", "sakliyi_anlat", "tamamla", "tarif_iste", "yarim"]
