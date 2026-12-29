"""Tariften etkileşimli program: kullanıcının kendi cümlelerini ``dal.kod.etkilesim``in araçlarına bağlar.

"1 ile 100 arasında bir sayı tut. Bana tahminimi sor. Tahminim büyükse "daha küçük" de, küçükse "daha büyük" de.
Bilene kadar sürsün." → rastgele + döngü + soru + koşullar

Burada hiçbir oyunun tarifi yoktur; yalnızca Türkçe sözlerin ("tut", "sor", "büyükse", "bilene kadar") hangi araca
karşılık geldiği vardır. Neyin sorulacağını, ne yazılacağını, ne zaman biteceğini kullanıcı söyler. ``dal.kod.cumle``
ile aynı kurallar geçerlidir: anlamadığım tek bir sözcük varsa program yazılmaz, o sözcük söylenir. "karesini",
"tersini", "çiftse" gibi küçük işler ``cumle``ye kurdurulur ve programın içinde çağrılır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.birikim, dil.anlam, dil.metin, kod.cumle, kod.etkilesim,
        kod.etkilesim_aralik, kod.etkilesim_canta, kod.etkilesim_deger, kod.etkilesim_sans,
        kod.istek
    Kullananlar: kod.etkilesim_cevap, kod.etkilesim_tamam
"""

from __future__ import annotations

import keyword
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any, ClassVar

from dal.core.birikim import Parca
from dal.dil.anlam import _YUKLEM_DEGIL
from dal.dil.metin import fold, tr_lower
from dal.kod import etkilesim_aralik as ar
from dal.kod import etkilesim_canta as ct
from dal.kod import etkilesim_deger as dg
from dal.kod import etkilesim_sans as sn
from dal.kod.cumle import _SAYI_SOZ, Olmaz, Program, calistir, cumleden
from dal.kod.etkilesim import Dugum, Etkilesim, Sinama, dugumler, kapsanmayan, kucuk, python_yaz, sina


@dataclass
class EtkilesimSonucu:
    program: Etkilesim | None = None
    kod: str = ""
    sinama: Sinama | None = None
    bilinmeyen: list[str] = field(default_factory=list)
    neden: str = ""
    adim: int = 0  # anladığım adım sayısı (0 ise bu bir tarif değildir)
    yazim: list[tuple[str, str]] = field(default_factory=list)  # yazım yanlışı: (yazdığın, okuduğum)
    eksik: list[str] = field(default_factory=list)  # ne olacağı söylenmemiş durumlar
    takilan: tuple[int, int] | None = None  # anlamadığım ilk kısmın tarifteki yeri; tarifin bütünündeyse None
    fiil: int = 0  # tarifte tanıdığım iş ve koşul sözü sayısı
    aralikli: bool = False  # bir sayı aralığını dolaşıyor: "1'den 100'e kadar …"
    duz_yazi: list[str] = field(default_factory=list)  # tırnaksız yazılmış, olduğu gibi yazdırdığım sözler
    tarif_mi: bool = False  # kurulamasa da yapısı bir program tarifi: sorulan, koşula bağlanan, yazılan şeyler var


@dataclass(frozen=True)
class _Soz:
    tur: str  # "soz" | "tirnak" | "ayrac"
    f: str  # sadeleştirilmiş
    asil: str
    yer: tuple[int, int] | None = field(default=None, compare=False)  # tarifte nereden nereye


def _kapsa(s: Iterable[_Soz]) -> tuple[int, int] | None:
    """Sözlerin tarifte kapladığı yer."""
    y = [p.yer for p in s if p.yer is not None]
    return (min(a for a, _ in y), max(b for _, b in y)) if y else None


@dataclass
class _Is:
    """Tariften okunan tek bir iş."""

    tur: str  # "tut" | "sor" | "yaz" | "puan" | "topla" | "bitir" | "kosul" | "degilse" | "dongu" | "sonunda"
    veri: Any = None
    ic: list[_Is] = field(default_factory=list)  # koşulun yaptırdıkları
    cumle: int = 0  # kaçıncı cümlede söylendi
    ve: bool = False  # öncekine "ve" ile bağlandı
    zaman: str = ""  # "sonra" ("sonra … yaz") ya da "her" ("her seferinde … yaz")
    fiilsiz: bool = False  # "büyükse “in”, küçükse “çık” yaz": ilkinin fiili söylenmedi


_TIRNAK = re.compile(r"\"([^\"]*)\"|“([^”]*)”|«([^»]*)»|(?<!\w)'([^']*)'(?!\w)")
_BASLIK = re.compile(r"^\s*(?:bana )?(?P<ad>[^:.\n\"“]{2,60}?)\s*(?:yap|yaz|olustur|kodla)?\s*:\s*")
_ISTEK = re.compile(r"(?:^|(?<=[\s,.;]))(?:(?:yapan|yazan|soran|soyleyen|gosteren|olan|calisan|tutan|eden) )?(?:bana )?"
                    r"(?:bir |boyle bir |su )?(?:program|oyun|kod|script)\w*(?: \w+['’]?d[ae])? "
                    r"(?:yap|yaz|olustur|kodla)\w*(?: misin\w*)?\s*[.?!]*\s*$")

_BOS = frozenset("""bana benden ona bir bu su o sen ben benim senin bilgisayar bilgisayari bilgisayarin kullanici kullaniciya
kullanicidan kullanicinin oyuncu oyuncuya oyuncudan oyuncunun tekrar yeniden seferinde lutfen program programin once ilk
aklindan aklinda kafandan icinden kendi kendin hemen ekrana ekranda mesaji mesajini mesaj diye olarak ve sonra ardindan da
de ki ise eger her simdi baska yine gene hep ayrica rastgele rasgele yazisini yaziyi soyle sayisini
sistem sisteme sistemden sistemin
turda tur kere kez defa surekli zaman artik basta baslangicta oyun oyunda oyunu tane sey seyi iste daha""".split())  # noqa: SIM905

_FIIL: list[tuple[str, re.Pattern[str]]] = [(a, re.compile(rf"(?:{b})$")) for a, b in (
    ("tut", r"tut(?:sun|ar|up|an|acak)?|sec(?:sin|er|ip|en|ecek)?|belirle(?:sin|r|yip|yen)?|uret(?:sin|ir|ip|en)?"
            r"|cek(?:sin|er|ip|en)?"),
    ("karsilastir", r"(?:karsilastir|kiyasla)(?:sin|[iu]?r|y?[iu]p|y?an)?"),
    ("sor", r"sor(?:sun|ar|up|an|acak|ulsun)?|iste(?:sin|r|yip|yen)?|al(?:sin|ir|ip|an)?|girsin|girer|gireyim|yazayim|edeyim|soyleyeyim"
            r"|(?:ed|gir|soyley|deney)ece[gk]im|yazaca[gk]im"),
    ("yaz", r"listele(?:sin|r|yip|yen)?|soyle(?:sin|r|yip|yen|yecek)?|yaz(?:sin|ar|ip|an|acak)?|yazdir(?:sin|ir|ip|an)?|goster(?:sin|ir|ip|en)?"
            r"|bildir(?:sin|ip|en)?"),
    ("de", r"desin|der|deyip|diyen|diyecek"),
    ("arti", r"artir(?:sin|ir|ip|an)?|arttir(?:sin|ir|ip|an)?|ekle(?:sin|r|yip|yen)?|kazandir|artsin"),
    ("eksi", r"azalt(?:sin|ir|ip|an)?|dus(?:sun|ur|er)?|eksilt(?:sin|ir|ip)?|azalsin"),
    ("topla", r"topla(?:sin|r|yip|yan)?"),
    ("ver", r"ver(?:sin|ir|ip|en)?"),
    ("tekrar", r"tekrarla(?:sin|r|yip|yan|nsin)?|sursun|surdur(?:sun)?|et|etsin|eden|oyna(?:t|sin|yalim)?|yap(?:sin|ar)?|olsun|var|don|donsun|basla(?:sin|r|yalim)?"),
    ("bitir", r"sonlandir(?:sin)?|sonlansin|bitir(?:sin|ip)?|bitsin|biter|dur|dursun|kapat|kapansin|cik|ciksin"),
)]
_DIGER = re.compile(r"\b(?:(?:di[ğg]er|ba[şs]ka|aksi) (?:t[üu]rl[üu]|(?:durum|h[aâ]l|takdir)(?:lar|ler)?(?:da|de))|(?:[öo]b[üu]r|[öo]teki) t[üu]rl[üu]|bunlar[ıi]n d[ıi][şs][ıi]nda)\b", re.I)
_SONUNDA = re.compile(r"(?:sonunda|bitince|bittiginde|bittikten)$")
_BILINCE = re.compile(r"(?:bil(?:ince|digimde|diginde)|bul(?:unca|dugumda|dugunda)|tuttur(?:unca|dugumda))$")
#: "büyükse", "10'dansa", "bilirsem" … : koşulu bitiren söz; kökü ``_KOSUL_KOK`` verir
_KOSUL_SON = re.compile(r"(?P<k>\w+?)(?:['’]?y?s[ae])(?:m|n|l[ae]r|(?<=[ry]s[ae])k)?$")
#: "her yanlışta", "bilemeyince"
_BILEMEYINCE = re.compile(r"(?:yanlista|yanlislarda|bil[ae]mey?ince|bilemedi[gk]imde|tutturama(?:yinca|digimda))$")
#: "0 yazınca", "çık deyince"
_YAZINCA = re.compile(r"(?:yaz|gir|soyle|de|sec)(?:y?[iu]nc[ae]|digimde|digimde|dugumde)$")
#: "sistem taş çıkardıysa", "kullanıcı kağıt verirse", "6 gelirse": birinin ne seçtiğini söyleyen fiiller
_SECTIYSE = re.compile(r"(?:sec|gir|yaz|de|soyle|ver|cikar|at|koy|oyna|goster|tut|gel|cek|cik)"
                       r"(?:(?:[aeiu]?r|[dt][iu]|m[iu]s)y?s[ae](?:m|n|k|l[ae]r|n[iu]z)?)")
_KIM = {"kullanici": "ben", "oyuncu": "ben", "sistem": "sen", "bilgisayar": "sen", "program": "sen", "makine": "sen",
        "robot": "sen", "arboris": "sen"}
_VEYA = frozenset(("ya", "da", "yada", "veya", "ve", "veyahut"))
_SE_DEGIL = frozenset("basa kasa masa kisa hissa kose nese neyse herkese oysa yoksa kimse kimsese ise".split())  # noqa: SIM905
_SAYI_AD = re.compile(r"(?:sayi|tahmin|yas|not|fiyat|boy|kilo|puan|adet|miktar|yil|ay|gun|saat|dakika|derece|sicaklik|ucret"
                      r"|maas|para|hiz|uzunluk|genislik|yukseklik|kenar|yaricap|numara|tutar)")
_IYELIK = r"(?:[iu]m|[iu]n|s?[iu])?"
_HAL = r"(?:['’]?(?:l[ae]r)?(?:[iu]m[iu]z|[iu]m|m|[iu]n[iu]z|[iu]n|n|l[ae]r[iu]|s[iu]|[iu])?(?:n[iu]n|[iu]n|[yn]?[iu]|[yn]?[ae]|n?d[ae]n?|t[ae]n?|yl[ae]|l[ae])?)"
_ISLEM_SOZ = {"toplam": "+", "fark": "-", "carpim": "*", "bolum": "/"}
EN_COK_ARALIK = 5000  # bir aralıkta en çok bu kadar sayıya bakılır: her programı kendim de baştan sona denerim
_SIRA = {"birinci": 0, "ilk": 0, "ikinci": 1, "ucuncu": 2, "dorduncu": 3}


#: yazımı doğru olan koşul sözleri: harf düzeltmesi denenmez
_KOSUL_BILINEN = re.compile(r"(?:buyuk|kucuk|esit|ayni|farkli|dogru|yanlis|fazla|bil|bul|bit|degil)\w*")


#: koşulsuz "… yaz"da yazılacak sözün başında durabilen, söze ait olmayanlar: "sonra ekrana merhaba yaz"
_SOZDEN_ONCE = frozenset("""sonra ardindan once bana ona kullaniciya oyuncuya ekrana ekranda basta hemen da de""".split())  # noqa: SIM905
#: Türkçede belirtili nesne bir şeyi gösterir ("fiyatı yaz"), yalın söz kendisidir ("merhaba yaz"). Bunlar söz değildir:
#: belirtili ya da tamlayanlı söz ("harflerini", "sayının"), nasıl yazılacağı ("tersten", "harfle", "silerek", "Türkçe")
_SOZ_DEGIL = re.compile(r"\w+(?:l[ae]r[iu]|[aeiu]n[iu]n|\wy[iu]|[^aeiou\Wdtyl][iu]|[aeiu]l[iu]|[dt][ae]n)$"
                        r"|(?:yuzde|ihtimal|rastgele|rasgele|en|her|olan|hangi|kac|ne)\w{0,6}$")
#: nasıl yazılacağını söyleyen söz fiilin hemen önünde durur ("büyük harfle yaz"); "hoşça kal"da ise sözün içindedir
_NASIL = re.compile(r"\w+(?:l[ae]|[iu]p|[ae]r[ae]k|[iu]nc[ae]|[^aeiou\W]ken|c[ae])$")


def _sayi(s: str) -> int | float | None:
    if s in _SAYI_SOZ:
        return _SAYI_SOZ[s]
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    return float(s.replace(",", ".")) if re.fullmatch(r"-?\d+[.,]\d+", s) else None


def _kok_ayni(soz: str, kok: str) -> bool:
    """"tahminimden" ile "tahmin", "rengimi" ile "renk" aynı ad mı?"""
    kokler = {kok}
    for a, b in (("p", "b"), ("k", "g"), ("t", "d"), ("c", "c")):
        if kok.endswith(a):
            kokler.add(kok[:-1] + b)
    return any(re.fullmatch(re.escape(k) + _HAL, soz) for k in kokler)


def _duz(s: str) -> str:
    return fold(tr_lower(s))


_DERSE = re.compile(r"(?:der|diyor|yaz(?:ar|iyor)|sec(?:er|iyor)|gir(?:er|iyor)|soyler)s[ae]\w{0,3}$|ded(?:iy|i)se\w?$|diyince$|deyince$")


class _Baslangicsiz(Olmaz):
    """Değiştirilen değerin başlangıcı söylenmemiş: eksik olan, takıldığım söz değil başka bir cümledir."""


class _Okuyucu:
    def __init__(self, metin: str, programlar: Iterable[Parca]) -> None:
        self.programlar = list(programlar)
        self.bilinmeyen: list[str] = []
        self.takilan: list[tuple[int, int]] = []  # anlamadığım kısımların yerleri
        self.islevler: dict[str, Program] = {}
        self.adimlar: list[str] = []
        self.adlar: set[str] = set()
        self.tutulan: list[tuple[str, str, str]] = []  # (değişken, tür, kullanıcının adı)
        self.sorulan: list[tuple[str, str]] = []  # (değişken, kullanıcının adı: kök)
        self.turler: dict[str, str] = {}  # sorulan değişken → "sayi" | "metin" (kesinleşmişse)
        self.beklenen: Dugum | None = None  # hesap sorusunun doğru cevabı
        self.son_kars: tuple[Dugum, Dugum] | None = None
        self.liste_adi: dict[str, str] = {}  # döngüde sorulan → biriktiği liste
        self.yazim: list[tuple[str, str]] = []
        self.duz_yazi: list[str] = []  # koşulsuz, tırnaksız: "merhaba yaz"
        self.sans_onu: list[_Soz] = []  # "hava yüzde 40 ihtimalle bozacak yaz": ihtimalden önce kalan sözler
        self.hazir: dict[str, Dugum] = {}  # yazılırken seçilecek olanlar: "elma, armuttan birini yaz"
        self.sonra_basa = False  # tarif "… yaz sonra başa dön" diye bitiyor
        self.karsilastir = False  # "karşılaştır" dendi: ne olacağını ardından gelen koşullar söylemeli
        self.degerler: dict[str, dg.Deger] = {}  # kullanıcının adlandırdığı değerler: "canım 100 olsun"
        self.son_kac = ""  # son soru "kaç", "ne kadar" diye mi sordu: "ne kadar harcadığımı sor, paramdan düş"
        self.anilan = ""  # en son sözü edilen değer; araya bir soru girince boşalır: "kilomu yaz, 70'in altına inersem"
        self.son_deger = ""  # son koşulda adı geçen değer: "100'ü geçerse 100'de sabitle"
        self.araliklar: dict[str, ar.Aralik] = {}  # "1'den 100'e kadar say": dolaşılan aralık
        self.dolasan = ""  # aralığı dolaşan değişken
        self.paylar: dict[str, tuple[Any, ...]] = {}  # "yüzde 70 elma, yüzde 30 armut": seçeneklerin payları
        self.son_alinan = ""  # en son sorulan ya da seçilen: "bir eşya sor ve çantama ekle"
        self.sozler = self._degerleri_bul(self._ayir(metin))
        self.sonda = False  # "sonunda …" ya da "topla" dendi: artık girilenlerin hepsinden söz ediliyor
        self.bolenler = self._bolenleri_topla()  # tarifte sözü edilen bölenler: "ikisine de", "sadece 3'e"
        self.dongulu = any(s.f in ("kadar", "kere", "kez", "defa", "bitir", "bitsin") for s in self.sozler)
        self.son_islev: tuple[str, Dugum] | None = None
        self.hak_bitti = False  # "hakkım biterse …": buradaki "sayıyı" tuttuğumdur, son yazdığın değil
        self.sabit_dogru: Dugum | None = None  # "parola "gizli" değilse": doğru cevap budur

    # ---------------------------------------------------------------- sözlere ayırma
    def _ayir(self, metin: str) -> list[_Soz]:
        out: list[_Soz] = []
        i = 0
        for m in [*_TIRNAK.finditer(metin), None]:
            self._duz_ayir(metin[i:m.start() if m else len(metin)], out, i)
            if m:
                ic = next(g for g in m.groups() if g is not None)
                out.append(_Soz("tirnak", _duz(ic), ic, m.span()))
                i = m.end()
        b = sn.Bulucu(out, _Soz, _sayi, lambda f: next((ad for ad, k in _FIIL if k.match(f)), ""), _kapsa,
                      lambda f: _SOZ_DEGIL.match(f) is not None)
        out, self.paylar = b.cevir(), b.paylar
        self.canta = ct.Bulucu(_Soz, _sayi, lambda f: next((ad for ad, k in _FIIL if k.match(f)), ""), lambda f: f == "degilse" or (
            f not in _SE_DEGIL and len(f) > 3 and _KOSUL_SON.match(f) is not None) or f == "yoksa", _kapsa, _BOS)
        out = self.canta.adlari_bul(out)
        for x in self.canta.listeler:
            x.ad = self._ad(_duz(x.kokler[0]))
        c = ar.Cevirici(out, _Soz, _sayi, lambda f: next((ad for ad, k in _FIIL if k.match(f)), ""), self._toplu_mu, _BOS)
        out = c.cevir()
        self.araliklar = c.araliklar
        if len(self.araliklar) > 1:
            raise Olmaz("iki ayrı sayı aralığı var; şimdilik bir programda yalnız birini dolaşabiliyorum")
        return self.canta.isleri_bul(self._yazimi_duzelt(self._secenekler(self._sayili_secenekler(self._sonraki_aralik(self._kadar_araligi(out))))))

    @property
    def tutanlar(self) -> frozenset[str]:
        """Tur boyunca değişen, kullanıcının adlandırdığı şeyler: değerler ve listeler."""
        return frozenset(self.degerler) | {x.ad for x in self.canta.listeler}

    def _toplu_mu(self, t: str) -> bool:
        """"toplamını", "en büyüğünü": sayıların hepsinden tek bir sonuç mu çıkıyor?"""
        c = cumleden(f"listedeki sayıların {t} bulan program yaz", self.programlar)
        return c.program is not None and c.program.turler == ("sayilar",) and c.program.donus in ("sayi", "ondalik")

    def _bolenleri_topla(self) -> list[tuple[_Soz, _Soz | None]]:
        out: dict[str, tuple[_Soz, _Soz | None]] = {}
        for i, p in enumerate(self.sozler):
            if p.tur == "soz" and re.match(r"bolun(?!ce)|kati$|katiys|katlari", p.f) and (b := ar.bolenler(self.sozler[max(0, i - 14):i], _sayi)):
                for x in b[0]:
                    out.setdefault(x[0].f, x)
        return list(out.values())

    def _degerleri_bul(self, s: list[_Soz]) -> list[_Soz]:
        """Adlandırılmış değerleri tanır ve tarifteki her geçişlerini tek bir "değer" sözüne çevirir."""
        b = dg.Bulucu([(p.tur, p.f, p.asil) for p in s], _sayi, lambda f: next((ad for ad, k in _FIIL if k.match(f)), ""),
                      _BOS - {"sayisini", "zaman"})
        for x in b.bul():
            on = {"": "", "ben": "", "sen": "program_"}.get(x.sahip, x.sahip + "_")
            ad = _duz(on + x.kokler[0])
            x.ad = self._ad(f"{ad}_degeri" if ad in _BOS else ad)  # "su": boş söz sanılmasın
            self.degerler[x.ad] = x
        if not self.degerler:
            return s
        out: list[_Soz] = []
        i = 0
        while i < len(s):
            sahip, ara, j = "", [s[i]], i
            onu = dg.sahibi(s[i].f) if s[i].tur == "soz" else ""
            if s[i].tur == "soz" and any(x.nitelikli and x.sahip == s[i].f for x in b.degerler):
                onu = s[i].f  # "üyelik ücreti"
            if onu:  # "canavarın canı", "canavarın 60 canı"
                k = i + 1 + (i + 2 < len(s) and _sayi(s[i + 1].f) is not None)
                if k < len(s) and b.hangisi(k, onu) is not None:
                    sahip, ara, j = onu, s[i + 1:k], k
            d = b.hangisi(j, sahip)
            if d is None:
                out.append(s[i])
                i += 1
                continue
            d2, son = d, j + (j + 1 < len(s) and re.match(r"sayis[iu]", s[j + 1].f) is not None)  # "gün sayısını"
            parca = [s[i], *s[j:son + 1]] if j != i else s[j:son + 1]
            out += [*(ara if j != i else []), _Soz("deger", d2.ad, " ".join(p.asil for p in parca), _kapsa(parca))]
            i = son + 1
        return out

    def _deger_fiili(self, s: _Soz, parca: list[_Soz], i: int) -> str:
        """Ortada bir değer varken fiilin işi: "canımı 20 azalt" eksi, "canım 100 olsun" ata, "canım bitince" koşul."""
        if s.tur == "ek":
            return "ata" if re.fullmatch(r"[dt][iu]r", s.f) and any(p.tur == "deger" for p in parca) else ""
        if s.tur != "soz":
            return ""
        if re.match(r"sabitle", s.f) and self.son_deger:
            return "ata"
        if not any(p.tur == "deger" for p in parca):
            return ""
        if dg.OLUNCA.match(s.f):
            return "kosul"
        if re.match(r"sifirla", s.f) or (dg.ATA.match(s.f) and any(_sayi(p.f) is not None for p in parca)):
            return "ata"
        if any(p.tur == "tirnak" for p in parca):
            return ""
        return "arti" if dg.ARTI.match(s.f) else "eksi" if dg.EKSI.match(s.f) else ""

    @staticmethod
    def _liste_oku(s: list[_Soz], i: int) -> tuple[list[_Soz], int, bool]:
        """``i``den başlayan "taş, kağıt ya da makas" → (seçenekler, bittiği yer, "ya da" geçti mi)."""
        out: list[_Soz] = []
        veya, j = False, i
        while j < len(s) and s[j].tur in ("soz", "tirnak") and s[j].f not in _VEYA:
            out.append(s[j])
            j += 1
            k = j
            while k < len(s) and (s[k].f == "," or (s[k].tur == "soz" and s[k].f in _VEYA and (
                    s[k].f != "da" or s[k - 1].f == "ya"))):  # yalnız "da" ayırmaz: "kullanıcıdan da …"
                veya = veya or s[k].f in ("ya", "yada", "veya", "veyahut")
                k += 1
            if k == j or k >= len(s) or s[k].tur not in ("soz", "tirnak"):
                break
            j = k
        return out, j, veya

    @classmethod
    def _sayili_secenekler(cls, s: list[_Soz]) -> list[_Soz]:
        """Seçeneklerin "birini" sözünün önünde değil, ardında ya da ayraç içinde sayıldığı söyleyişler: "3 kelimeden birini
        iste: taş, kağıt ya da makas", "aynı 3 değerden (taş, kağıt, makas) bir tanesini seç", "aynı kelimelerden birini"."""
        s, bilinen, i = list(s), None, 0
        while i < len(s):
            if s[i].tur != "soz" or s[i].f not in ("birini", "birisini", "tanesini"):
                i += 1
                continue
            bas = i - 1 if s[i].f == "tanesini" and i and s[i - 1].f == "bir" else i
            while bas and s[bas - 1].f in ("rastgele", "rasgele"):
                bas -= 1
            liste: list[_Soz] = []
            son, once = i + 1, bas
            if bas and s[bas - 1].f == ")":  # önünde, ayraç içinde
                a = next((k for k in range(bas - 1, -1, -1) if s[k].f == "("), 0)
                liste, once = cls._liste_oku(s, a + 1)[0], a
            else:  # hemen önünde, "ya da" ile: "yazı veya turadan birini"
                for a in range(bas - 1, -1, -1):
                    l2, k, veya = cls._liste_oku(s, a)
                    if s[a].tur == "ayrac" or s[a].f in _VEYA:
                        continue
                    if k != bas or s[a].f in _BOS - {"su"}:
                        break
                    if len(l2) > 1 and veya:
                        liste, once = [*l2[:-1], _Soz(l2[-1].tur, l2[-1].f, re.sub(r"['’]?[dt][ae]n$", "", l2[-1].asil), l2[-1].yer)], a
                if liste and once and s[once - 1].tur == "soz" and s[once - 1].f not in _BOS:
                    liste, once = [], bas  # "çay kahve ya da sudan": başında virgülsüz bir seçenek daha var
            onunde = bool(liste) and s[bas - 1].f != ")"
            adli = not onunde and once and s[once - 1].tur == "soz" and re.search(r"[dt][ae]n$", s[once - 1].f)
            n = _sayi(s[once - 2].f) if adli and once > 1 else None
            if n is not None and s[once - 2].f == "bir":
                n = None
            bas2 = once - (2 if n is not None else 1) if adli else once
            sil: tuple[int, int] | None = None
            if not liste:  # ardında: "birini iste taş, kağıt ya da makas"
                j = son
                if j < len(s) and any(k.match(s[j].f) for ad, k in _FIIL if ad in ("sor", "tut", "yaz")):
                    j += 1
                acik = j < len(s) and s[j].f in (":", "(")
                l2, k, veya = cls._liste_oku(s, j + acik)
                if len(l2) == n or (n is None and len(l2) > 1 and (acik or veya)):
                    liste, sil = l2, (j, k + (acik and k < len(s) and s[k].f == ")"))
            ayni = (bas2 > 0 and s[bas2 - 1].f in ("ayni", "bu", "su")) or (adli and re.match(r"bunlar|onlar", s[once - 1].f))
            if liste and (len(liste) < 2 or (n is not None and n != len(liste))):
                raise Olmaz(f"{n} seçenek dedin ama {len(liste)} tane saydın")
            if not liste and ayni and bilinen is not None:
                sec = bilinen
            elif liste:
                adlar = [y.asil if y.tur == "tirnak" else tr_lower(y.asil) for y in liste]
                sec = _Soz("secenek", "\x00".join(adlar), ", ".join(adlar))
            else:
                bilinen = bilinen or next((x for x in cls._secenekler(s[:i + 1]) if x.tur == "secenek"), None)
                i += 1
                continue
            bilinen = sec
            sec = _Soz(sec.tur, sec.f, sec.asil, _kapsa([*s[bas2:son], *(s[sil[0]:sil[1]] if sil else [])]))
            if sil:
                s[sil[0]:sil[1]] = [_Soz("ayrac", ",", ",")]
            if ayni and s[bas2 - 1].f == "ayni":
                bas2 -= 1
            s[bas2:son] = [sec]
            i = bas2 + 1
        return [x for x in s if x.f not in ("(", ")")]

    def _yazimi_duzelt(self, s: list[_Soz]) -> list[_Soz]:
        """İkiye bölünmüş seçenek ("maka s") ve yan yana iki harfi yer değiştirmiş söz ("veridyse"). Yalnızca tek bir
        bilinen söze varıyorsa; okuduğumu ``yazim``a yazar, kullanıcı görür."""
        adlar = {a for x in s if x.tur == "secenek" for a in x.f.split("\x00")}
        duz = {_duz(a): a for a in adlar if len(a) >= 4}
        out: list[_Soz] = []
        for x in s:
            on = out[-1] if out else None
            if x.tur == "soz" and on is not None and on.tur == "soz" and on.f + x.f in duz and not {on.f, x.f} & set(duz):
                a = duz[on.f + x.f]
                self.yazim.append((f"{on.asil} {x.asil}", a))
                out[-1] = _Soz("soz", _duz(a), a, _kapsa([on, x]))
                continue
            if x.tur == "soz" and len(x.f) >= 5 and x.f not in duz and not _SECTIYSE.fullmatch(x.f):
                yeni = {x.asil[:i] + x.asil[i + 1] + x.asil[i] + x.asil[i + 2:] for i in range(1, len(x.asil) - 1)
                        if x.asil[i] != x.asil[i + 1]}
                uyan = {y for y in yeni if _duz(y) in duz or (x.f.endswith(("sa", "se")) and _SECTIYSE.fullmatch(_duz(y)))}
                if len(uyan) == 1 and not _KOSUL_BILINEN.fullmatch(x.f):
                    y = uyan.pop()
                    self.yazim.append((x.asil, y))
                    x = _Soz("soz", _duz(y), y, x.yer)
            out.append(x)
        return out

    @staticmethod
    def _sonraki_aralik(s: list[_Soz]) -> list[_Soz]:
        """"bir sayı tut 1 ile 20 arasında" → "1 ile 20 arasında bir sayı tut"."""
        for i, x in enumerate(s):
            if x.tur != "soz" or not next(k for ad, k in _FIIL if ad == "tut").match(x.f):
                continue
            b = i
            while b and s[b - 1].tur == "soz" and re.fullmatch(r"bir|rastgele|rasgele|sayi|rakam", s[b - 1].f):
                b -= 1
            a = i + 1 + (i + 1 < len(s) and s[i + 1].f in (",", "("))
            son = next((j for j in range(a, min(a + 6, len(s))) if re.match(r"aras", s[j].f)), None)
            ic = s[a:son] if son is not None else []
            if b < i and sum(_sayi(p.f) is not None for p in ic) == 2 and all(
                    _sayi(p.f) is not None or p.tur == "ek" or p.f in ("ile", "ve") for p in ic) and not (
                    b and re.match(r"aras", s[b - 1].f)):
                return [*s[:b], *ic, s[a + len(ic)], *s[b:i + 1], *s[a + len(ic) + 1:]]
        return s

    @staticmethod
    def _kadar_araligi(s: list[_Soz]) -> list[_Soz]:
        """"1'den 100'e kadar bir sayı" bir aralıktır, "… olana kadar" gibi bir bitiş değil."""
        for i in range(len(s) - 4):
            a, e1, b, e2, k = s[i:i + 5]
            if k.f == "kadar" and e1.tur == e2.tur == "ek" and _sayi(a.f) is not None and _sayi(b.f) is not None:
                return [*s[:i], a, b, _Soz("soz", "arasinda", "arasında", _kapsa([e1, e2, k])), *s[i + 5:]]
        return s

    @staticmethod
    def _duz_ayir(s: str, out: list[_Soz], bas: int = 0) -> None:
        diger = {m.start(): m.end() for m in _DIGER.finditer(s)}
        s = _DIGER.sub(lambda m: "değilse".ljust(len(m.group(0))), s)  # yerler kaymasın diye boyu korunur
        for m in re.finditer(r"(?:(?<!\w)-)?\d+(?:[.,]\d+)?(?:['’]?\w+)?|\w+(?:['’]\w+)*|[.,;:!?()\n]|%(?=\s?\d)", s):
            a = m.group(0)
            yer = (bas + m.start(), bas + diger.get(m.start(), m.end()))
            n = re.fullmatch(r"(-?\d+(?:[.,]\d+)?)['’]?(\w+)?", a)
            if n:
                out.append(_Soz("soz", n.group(1), n.group(1), yer))
                if n.group(2):  # "10'dan": ek ayrı söz olur
                    out.append(_Soz("ek", _duz(n.group(2)), n.group(2), yer))
            elif a == "%":
                out.append(_Soz("soz", "yuzde", a, yer))
            elif a in ".,;:!?()\n":
                out.append(_Soz("ayrac", a, a, yer))
            else:
                out.append(_Soz("soz", _duz(a), a, yer))

    @staticmethod
    def _secenekten_once(s: list[_Soz], j: int) -> bool:
        """"adımı sor, elma, armuttan birini": biten iş ya da koşul, seçeneklerden önce durur."""
        f = s[j].f
        return s[j].tur == "soz" and j + 1 < len(s) and (
            f in ("degilse", "yoksa", "ise") or _DERSE.match(f) is not None or (
                (s[j + 1].tur == "ayrac" or s[j + 1].f in ("ve", "sonra")) and any(k.match(f) for ad, k in _FIIL if ad in ("sor", "tut", "yaz"))))

    @staticmethod
    def _birlesik(s: list[_Soz], sec: list[_Soz]) -> list[_Soz]:
        """"çay, sıcak süt ya da sudan": virgülle ayrılmışsa virgüllerin arası tek seçenektir."""
        a, b = (next(i for i, x in enumerate(s) if x is y) for y in (sec[0], sec[-1]))
        if not any(x.f == "," for x in s[a:b]):
            return sec
        kume: list[list[_Soz]] = [[]]
        for x in s[a:b + 1]:
            if x.f == "," or (x.tur == "soz" and x.f in _VEYA):
                kume.append([])
            elif any(x is y for y in sec):
                kume[-1].append(x)
        return [k[0] if len(k) == 1 else _Soz("soz", " ".join(x.f for x in k), " ".join(x.asil for x in k), _kapsa(k)) for k in kume if k]

    @classmethod
    def _secenekler(cls, s: list[_Soz]) -> list[_Soz]:
        """"taş, kağıt, makastan birini seç" → tek bir "seçenekler" sözü."""
        for i, x in enumerate(s):
            if x.tur != "soz" or x.f not in ("birini", "birisini"):
                continue
            j = i - 1
            while j >= 0 and s[j].tur == "soz" and s[j].f in ("rastgele", "rasgele", "arasindan", "arasinda", "icinden"):
                j -= 1
            while j >= 0 and s[j].tur == "ek":
                j -= 1
            sec: list[_Soz] = []
            while j >= 0 and s[j].tur not in ("sans", "deger", "secenek", "aralik", "cad") and not cls._secenekten_once(s, j) and s[j].f not in (".", ";", ":", "\n", "sen", "bilgisayar", "aklindan", "once", "sonra", "rastgele",
                                                 "kullanicidan", "oyuncudan", "kullanici", "oyuncu", "benden", "bana", "basta", "sistem"):
                if s[j].tur in ("soz", "tirnak") and s[j].f not in ("ile", "de", *_VEYA):
                    sec.insert(0, s[j])
                j -= 1
            if any(y.tur == "tirnak" for y in sec):  # "kırmızı", "mavi" renklerinden birini: sondaki söz seçenek değildir
                sec = [y for y in sec if y.tur == "tirnak"]
            y = max((k for k in range(j + 1, i) if s[k].tur == "soz" and s[k].f not in ("rastgele", "rasgele")), default=0)
            if len(sec) > 2 and s[y] is sec[-1] and s[y - 1] is sec[-2] and re.search(r"l[ae]r[iu]nd[ae]n$", s[y].f):
                sec.pop()  # "taş, kağıt, makas kelimelerinden birini"
            if len(sec) > 1 and all(y.tur == "soz" for y in sec):
                sec = cls._birlesik(s, sec)
            if len(sec) < 2:
                continue
            adlar = [y.asil if y.tur == "tirnak" else tr_lower(y.asil) for y in sec]
            if sec[-1].tur == "soz":
                adlar[-1] = re.sub(r"['’]?[dt][ae]n$|['’]?(?:lar|ler)[ıi]?ndan$", "", adlar[-1])
            return [*s[:j + 1], _Soz("secenek", "\x00".join(adlar), ", ".join(adlar), _kapsa(s[j + 1:i + 1])), *s[i + 1:]]
        return s

    # ---------------------------------------------------------------- işlere ayırma
    def isler(self) -> list[_Is]:
        out: list[_Is] = []
        parca: list[_Soz] = []
        cumle = 0
        istisna = -1  # "ama …": bu cümledeki koşullar baştaki işin istisnasıdır
        n = len(self.sozler)
        for i, s in enumerate(self.sozler):
            if s.tur == "aralik":
                if any(p.tur != "ayrac" and p.f not in _BOS for p in parca):
                    self._bitmedi(parca)
                parca = []
                out += self._cumlele(self._araligi_oku(s), cumle)
                continue
            if s.tur == "istisna":
                istisna = cumle
                continue
            if s.tur == "biriktir":
                parca = []
                out += self._cumlele([_Is("biriktir", self._biriktirilen())], cumle)
                continue
            if s.tur == "ayrac":
                if s.f in ".;\n!?" and not parca:
                    cumle += 1
                if s.f in ".;\n:" and self._yalniz_deger(parca):  # "Sağlığım 100, enerjim 50."
                    out += self._cumlele(self._ata(parca), cumle)
                    parca = []
                    cumle += 1
                if parca:
                    parca.append(s)
                    if s.f in ".;\n!?:":
                        parca = self._fiilsiz(parca, out, cumle)
                    if s.f in ".;\n!?:" and not all(p.f in _BOS or p.tur == "ayrac" for p in parca):
                        self._bitmedi(parca)
                        parca = []
                    elif s.f in ".;\n!?:":
                        parca = []
                    if s.f in ".;\n!?":
                        cumle += 1
                continue
            if s.tur == "sans":
                kez: list[_Is] = []
                parca = self._kez(parca, kez)  # "3 kere yüzde 50 ihtimalle …"
                out += self._cumlele(kez, cumle)
                self.sans_onu = [p for p in parca if p.tur == "soz" and p.f not in _BOS]
                out.append(_Is("kosul", ("sans", s.f, i), cumle=cumle))
                self.adimlar.append(s.asil)
                continue
            if s.tur in ("cis", "ckosul", "ckadar"):
                out += self._cumlele(self._canta_isi(s, parca, out, cumle), cumle)
                parca = []
                continue
            if s.f == "kadar" and i and self.sozler[i - 1].tur == "ckadar":
                continue
            if s.f == "eger" and s.tur == "soz" and i and self.sozler[i - 1].tur != "ayrac" and out and (
                    out[-1].tur != "kosul" and all(p.f in _BOS for p in parca)):
                cumle += 1  # noktasız yazılmış: yeni "eğer" yeni cümledir
                parca = []
            parca.append(s)
            if s.tur not in ("soz", "ek") or (s.tur == "ek" and not self._deger_fiili(s, parca, i)):
                continue
            onceki = self.sozler[i - 1] if i else None
            sonraki = self.sozler[i + 1] if i + 1 < n else None
            tur = self._deger_fiili(s, parca[:-1], i) or self._son_mu(s, onceki, sonraki)
            if self.dolasan and not tur and re.fullmatch(r"(?:ol|gel)(?:unca|ince|dugunda|diginde)", s.f) and any(_sayi(p.f) is not None for p in parca[:-1]):
                parca = [p for p in parca if p.tur != "ek"]
                s, tur = _Soz("soz", "ise", s.asil, s.yer), "kosul"  # "sayı 50 olunca", "50'ye gelince"
            if self.dolasan and re.fullmatch(r"atla(?:sin|r)?", s.f):
                tur = "atla"
            if s.f == "kadar" and ((onceki is not None and onceki.f in ("ne", "kaca")) or (
                    any(p.tur == "deger" for p in self.sozler[max(0, i - 6):i + 3])
                    and any(dg.ARTI.match(p.f) or dg.EKSI.match(p.f) for p in self.sozler[i + 1:i + 3])
                    and onceki is not None and not re.search(r"(?:[ae]n[ae]|[iu]nc[ae]y[ae])$", onceki.f))):
                continue  # "harcadığım kadar azalt", "ne kadar harcadığımı sor"
            if s.f == "yaz" and not tur and out and out[-1].tur in ("kosul", "degilse", "deger", "puan") and any(
                    p.f not in _BOS for p in parca[:-1]) and sonraki is not None and not re.match(r"mevsim|ay|tatil", sonraki.f):
                tur = "yaz"  # "evet dersem harika yaz hayır dersem …"
            if self._fiil_degil(tur, s, parca, i):
                continue
            if tur == "ver" and sonraki is not None and sonraki.f == "yaz" and len(parca) > 1:
                continue  # "sipariş ver yaz": yazılacak sözün parçası
            if tur in ("sor", "tut", "yaz", "ver") and self._soru_icinde(i) and not (
                    s.f == "yaz" and onceki is not None and onceki.tur == "deger"):
                continue  # "başka sayı ister misin diye sor"
            if tur:
                govde = parca[:-1]
                if tur in ("kosul", "degilse", "bilince", "bilemeyince"):
                    govde = self._fiilsiz(govde, out, cumle)
                parca = []
                bag = "veya" if govde and govde[0].f == "veya" else "ve"
                if bag == "veya":
                    govde = govde[1:]
                if tur == "yaz" and len(govde) > 1 and govde[0].f in ("sonra", "ardindan") and out and out[-1].tur == "tekrar" and (
                        any(x.tur == "dongu" for x in out)):  # "… olana kadar tekrarla sonra kalkış yaz"
                    govde = govde[1:]
                    out.append(_Is("sonunda", cumle=cumle))
                bas_deger, govde = self._bastaki_degerler(govde) if tur in ("sor", "tut", "yaz", "de") else ([], govde)
                if bas_deger:  # "canım 3 tahminimi sor"
                    out += self._cumlele(self._ata(bas_deger), cumle)
                bagli = tur == "kosul" and out and out[-1].tur == "kosul" and out[-1].cumle == cumle and not sn.sansli(out[-1].veri)
                once = len(self.bilinmeyen)
                if tur in ("yaz", "de") and any(p is q for p in govde for q in self.sans_onu):
                    self._takildi([*govde, s])
                    raise Olmaz("yazılacak sözün ortasında bir ihtimal geçiyor; ihtimali başa al, sözü tırnak içinde yaz")
                try:
                    yeni = self._is(tur, s, govde if tur == "sor" else [p for p in govde if p.tur != "ayrac"], out)
                except _Baslangicsiz:
                    raise
                except Olmaz:
                    self._takildi([*govde, s])
                    raise
                if len(self.bilinmeyen) > once:
                    self._takildi([*govde, s])
                if yeni and tur not in ("kosul", "degilse"):
                    yeni[0].ve = bool(govde) and govde[0].f == "ve"
                    if self.dolasan and tur in ("yaz", "de", "sor", "tut", "arti", "eksi"):
                        f = {p.f for p in govde if p.tur == "soz"}
                        yeni[0].zaman = "her" if "her" in f and f & {"seferinde", "turda", "defasinda", "kez", "zaman"} else (
                            "sonra" if f & {"sonra", "ardindan"} else "")
                if istisna == cumle and yeni and yeni[0].tur == "kosul":
                    yeni[0].zaman = "istisna"
                for x in yeni:
                    x.cumle = cumle
                    if bagli and x.tur == "kosul":  # "kullanıcı taş dediyse sistem makas verdiyse": ikisi birden
                        x.veri = (bag, out.pop().veri, x.veri)
                    out.append(x)
        if self._yalniz_deger(parca):
            return [*out, *self._cumlele(self._ata(parca), cumle)]
        parca = self._fiilsiz(parca, out, cumle)
        if any(p.tur != "ayrac" and p.f not in _BOS for p in parca):
            self._bitmedi(parca)
        return out

    def _canta_isi(self, s: _Soz, parca: list[_Soz], out: list[_Is], cumle: int) -> list[_Is]:
        """Bir listeye koyma, ondan çıkarma ya da içine bakma (``dal.kod.etkilesim_canta``)."""
        x = self.canta.islemler[int(s.f[1:])]
        if self._yalniz_deger(parca):  # "canım 100, çantam boş"
            out += self._cumlele(self._ata(parca), cumle)
            parca = []
        once: list[_Is] = []
        parca = self._kez(self._fiilsiz(parca, out, cumle), once)
        out += self._cumlele(once, cumle)
        if any(p.tur != "ayrac" and p.f not in _BOS and p.f != "veya" for p in parca):
            self._bitmedi(parca)
        try:
            if s.tur == "cis":
                self.adimlar.append(s.asil)
                yeni = [_Is(tur, veri) for tur, veri in ct.isle(self, self.canta, x)]
                if yeni:
                    yeni[0].ve = any(p.f == "ve" for p in parca)
                return yeni
            k = ct.kosula(self, self.canta, x)
        except Olmaz:
            self._takildi([s])
            raise
        if s.tur == "ckadar":
            return [_Is("dongu", ("kosul", k))]
        bag = next((p.f for p in parca if p.f in ("ve", "veya")), "")
        if out and out[-1].tur == "kosul" and out[-1].cumle == cumle and not sn.sansli(out[-1].veri) and (
                bag or ct.listeli(out[-1].veri)):
            k = (bag or "ve", out.pop().veri, k)
        return [_Is("kosul", k)]

    @staticmethod
    def _cumlele(isler: list[_Is], cumle: int) -> list[_Is]:
        for x in isler:
            x.cumle = cumle
        return isler

    @staticmethod
    def _yalniz_deger(g: list[_Soz]) -> bool:
        """"sağlığım 100, param 50 altın": yalnız değerler ve sayıları."""
        dolu = [p for p in g if p.tur not in ("ayrac", "ek") and p.f not in _BOS and not dg.BIRIM.match(p.f)]
        return any(p.tur == "deger" for p in dolu) and any(_sayi(p.f) is not None for p in dolu) and all(
            p.tur == "deger" or _sayi(p.f) is not None for p in dolu)

    def _bastaki_degerler(self, g: list[_Soz]) -> tuple[list[_Soz], list[_Soz]]:
        """Bir işin önünde fiilsiz söylenmiş değerler ("canım 3 param 50 tahminimi sor") ayrı bir iştir."""
        i = son = 0
        while i < len(g):
            if g[i].tur == "ayrac" or (g[i].tur == "soz" and g[i].f in _BOS):
                i += 1
                continue
            if i + 1 < len(g) and g[i].tur == "deger" and _sayi(g[i + 1].f) is not None and not (
                    i + 2 < len(g) and g[i + 2].tur == "ek"):
                i += 2
                if i < len(g) and g[i].tur == "soz" and dg.BIRIM.match(g[i].f):
                    i += 1
                son = i
                continue
            break
        return (g[:son], g[son:]) if son and any(p.tur != "ayrac" and p.f not in _BOS for p in g[son:]) else ([], g)

    def _fiil_degil(self, tur: str, s: _Soz, parca: list[_Soz], i: int) -> bool:
        """İş gibi görünen söz burada bir seçenek, bir cevap ya da bir sayının parçası olabilir."""
        sonraki = self.sozler[i + 1] if i + 1 < len(self.sozler) else None
        if not tur or sonraki is None:
            return False
        if s.f in ("kere", "kez", "defa"):  # "2 kere 3 kaç eder"
            return _sayi(sonraki.f) is not None and any(p.f == "kac" for p in self.sozler[i + 2:i + 4])
        if s.f == "var" and re.fullmatch(r"yaz(?:sin)?|de(?:sin)?", sonraki.f):  # "elma var yaz"
            return not any(p.tur == "deger" for p in parca)
        if s.f == "tutar" and sonraki.f == "kadar":  # "o tutar kadar"
            return True
        if tur in ("kosul", "degilse", "kadar", "bilince", "bilemeyince", "sonunda") or s.tur != "soz":
            return False
        if s.f == "olsun" and re.fullmatch(r"yaz(?:sin)?", sonraki.f):  # "afiyet olsun yaz": söylenecek sözün parçası
            return not any(p.tur == "deger" or _sayi(p.f) is not None for p in parca)
        if _DERSE.match(sonraki.f):  # "azalt dersem"
            return not any(p.tur == "deger" or _sayi(p.f) is not None for p in parca)
        veya = [p for p in parca[-4:] if p.f in ("ya", "yada", "veya", "veyahut")]
        ister = any(re.match(r"iste|sor", p.f) for p in self.sozler[i + 1:i + 5])
        return ister and len(parca) <= 6 and (sonraki.f in ("ya", "yada", "veya", "veyahut") or bool(veya))

    def _soru_icinde(self, i: int) -> bool:
        """Fiil, tırnaksız yazılmış bir sorunun ("… ister misin diye sor") içinde mi?"""
        if i + 1 < len(self.sozler) and self.sozler[i + 1].f in ("sonra", "ardindan"):
            return False  # "adını iste sonra ona … diye sor"
        for j in range(i + 1, len(self.sozler) - 1):
            if self.sozler[j].tur != "soz" or self.sozler[j].f in ("kullaniciya", "oyuncuya"):
                return False
            if self.sozler[j].f == "diye":
                return self.sozler[j + 1].f.startswith(("sor", "iste"))
        return False

    @staticmethod
    def _fiilsiz(g: list[_Soz], out: list[_Is], cumle: int) -> list[_Soz]:
        """"büyükse "in", küçükse "çık" yaz": koşulun hemen ardındaki fiilsiz tırnak da yazılacak sözdür."""
        if g and g[0].tur == "tirnak" and out and out[-1].tur in ("kosul", "degilse", "hakbitti", "bilemezse") and (
                len(g) == 1 or g[1].tur == "ayrac" or g[1].f in ("ve", "de")):
            out.append(_Is("yaz", [("metin", g[0].asil)], cumle=cumle, fiilsiz=True))
            return g[1:]
        return g

    def _bitmedi(self, parca: list[_Soz]) -> None:
        soz = " ".join(p.asil if p.tur != "tirnak" else f"“{p.asil}”" for p in parca if p.tur != "ayrac")
        self.bilinmeyen.append(soz)
        self._takildi(parca)

    def _takildi(self, g: list[_Soz]) -> None:
        """Anlamadığım işin tarifteki yeri. "bir zar at eğer 6 gelirse": koşul ayrı bir iştir, takıldığım yer önündekidir."""
        def bos(p: _Soz) -> bool:
            return p.tur == "ayrac" or (p.tur == "soz" and p.f in ("ve", "sonra", "eger", "de", "da"))
        kosul = g[-1].tur == "soz" and _KOSUL_SON.match(g[-1].f) is not None and g[-1].f not in _SE_DEGIL
        ara = next((i for i, p in enumerate(g) if i and ((p.tur == "soz" and p.f == "eger") or (
            kosul and p.f == "," and len(g) - i > 2))), None)
        if ara is not None and any(not bos(p) and p.f not in _BOS for p in g[:ara]):
            g = g[:ara]
        while g and bos(g[0]):
            g = g[1:]
        while g and g[-1].tur == "ayrac":
            g = g[:-1]
        yer = _kapsa(g)
        if yer is not None:
            self.takilan.append(yer)

    def yapi(self) -> tuple[int, bool]:
        """(tanıdığım iş sayısı, bu bir program tarifi mi). Tarifi adından ("oyun", "uygulama") değil yapısından tanırım:
        bir şey sorulur, cevabına göre bir şey yazılır. "Öğretmen sorar, bilmezsem kızar" ise bir istek değil anlatıdır."""
        s = self.sozler
        turler = [(p.f, self._son_mu(p, s[i - 1] if i else None, s[i + 1] if i + 1 < len(s) else None))
                  for i, p in enumerate(s) if p.tur == "soz"]
        ilk = next((i for i, (_, t) in enumerate(turler) if t in ("kosul", "degilse")), len(turler))
        turler = [(f, t or "yaz") for i, (f, t) in enumerate(turler) if t or (f == "yaz" and i > ilk)]  # "50 lira yaz çay derse"
        kisili = any(p.tur == "soz" and re.match(r"kullanici|oyuncu|sistem|bilgisayar|program|musteri", p.f) for p in s)
        istek = [t for f, t in turler if kisili or t in ("kosul", "degilse") or not re.search(r"[aeiu]r$", f)]
        kosul, yazilan = istek.count("kosul") + istek.count("degilse"), istek.count("yaz") + istek.count("de")
        alinan = istek.count("sor") + istek.count("tut")
        return len(turler), (yazilan > 0 and ((alinan > 0 and kosul > 0) or (kosul > 1 and yazilan > 1))) or self._duz_tarif_mi() or (
            yazilan > 0 and any(p.tur in ("sans", "cis", "ckosul") for p in s))

    def _duz_tarif_mi(self) -> bool:
        """Koşulsuz tarif: önce bir şey sordurur, sonra bir şey yazdırır ("… sor, … yaz"). "… program yaz" kod isteğidir."""
        f = [p.f if p.tur == "soz" else "" for p in self.sozler]
        ilk = next((i for i, x in enumerate(f) if i and re.fullmatch(r"(?:sor|iste)(?:s[iu]n)?", x)), len(f))
        return any(re.fullmatch(r"(?:yaz|soyle|goster)(?:s[iu]n)?", x) and not re.match(r"program|kod|fonksiyon", f[i - 1])
                   for i, x in enumerate(f) if i > ilk)

    @staticmethod
    def _son_mu(s: _Soz, onceki: _Soz | None, sonraki: _Soz | None) -> str:
        """Bu söz bir işi bitiriyor mu? Bitiriyorsa türü."""
        f = s.f
        bitis = sonraki is None or sonraki.tur in ("ayrac", "istisna") or sonraki.f in (
            "ve", "sonra", "eger", "degilse", "yoksa", *_KIM)
        bitis = bitis or (onceki is not None and onceki.tur in ("tirnak", "deger"))  # "“birinci” yaz ikincisi …"
        if f in ("degilse", "yoksa") or (f == "takdirde"):
            return "degilse"
        if f == "de" and onceki is not None and re.match(r"(?:ikisi|ucu|hicbiri|hicbirisi)$", onceki.f):
            return ""  # "ikisi de değilse"
        if f == "de":
            return "de" if onceki is not None and (onceki.tur == "tirnak" or bitis) else ""
        if f == "kadar":
            return "kadar"
        if _SONUNDA.match(f):
            return "sonunda"
        if _BILINCE.match(f):
            return "bilince"
        if _BILEMEYINCE.match(f):
            return "bilemeyince"
        if _YAZINCA.match(f):
            return "kosul"
        if f == "ise":
            return "kosul"
        if f in ("biterse", "kalmazsa"):
            return "kosul"
        if f not in _SE_DEGIL and _KOSUL_SON.match(f) and len(f) > 3:
            return "kosul"
        for ad, k in _FIIL:
            if k.match(f):
                if f in ("al", "der", "var", "don", "et", "dur", "cik", "olsun", "yaz", "cek", "sec", "topla") and not bitis \
                        and sonraki is not None and f in ("yaz", "dur", "cik", "der"):
                    return ""  # "yaz mevsimi", "dur diyene kadar"
                return ad
        return ""

    # ---------------------------------------------------------------- tek iş
    def _is(self, tur: str, son: _Soz, g: list[_Soz], onceki: list[_Is]) -> list[_Is]:
        out = self._isi_oku(tur, son, g, onceki)
        if out and out[-1].tur in ("hakbitti", "bilemezse", "kosul", "degilse", "sonunda"):
            self.hak_bitti = out[-1].tur in ("hakbitti", "bilemezse")
        return out

    def _isi_oku(self, tur: str, son: _Soz, g: list[_Soz], onceki: list[_Is]) -> list[_Is]:
        if tur == "degilse":
            if son.f == "yoksa" and any(p.tur == "deger" for p in g):  # "param yoksa"
                return [_Is("kosul", self._gerek(self._deger_kosulu("bit", g), son.asil))]
            if any(p.f not in _BOS and p.f not in ("aksi", "hicbiri", "ikisi") for p in g):
                return [_Is("kosul", _tersi(self.kosul(g)))]
            return [_Is("degilse")]
        if tur == "kosul":
            return [self._kosul_isi(son, g)]
        if tur == "bilince":
            self._tuket(g, "tahminimi", "sayiyi", "dogru")
            return [_Is("kosul", self.dogru_mu())]
        if tur == "bilemeyince":
            self._tuket(g, "tahminimi", "sayiyi", "dogru")
            return [_Is("kosul", _tersi(self.dogru_mu()))]
        if tur == "sonunda":
            self.sonda = True
            self._tuket(g, "hak", "haklar", "haklarim", "hakkim", "deneme", "denemeler", "sorular", "turlar", "dongu")
            hak = any(p.f.startswith("hak") or p.f.startswith("deneme") for p in g)
            return [_Is("hakbitti" if hak else "sonunda")]
        if tur == "kadar":
            return self._kadar(g)
        if tur == "karsilastir":
            return self._karsilastir(g)
        if tur == "ata":
            return self._ata(g, son.f)
        out: list[_Is] = []
        g = self._kez(g, out)
        if tur == "tut" and any(p.tur == "soz" and p.f in ("kullanici", "oyuncu", "ben") for p in g):
            if not any(p.tur == "secenek" for p in g):
                raise Olmaz("oyuncunun ne seçeceğini nasıl soracağımı anlayamadım (ör. “kullanıcıdan bir sayı iste”)")
            tur = "sor"  # "oyuncu da birini seçsin": seçen sensin, sorarım
        if tur == "tut":
            return [*out, *self._tut(g)]
        if tur == "sor":
            sorular = self._sor(son, g, bool(out) or any(x.tur == "dongu" for x in onceki[-1:]))
            kacli = any(p.tur == "soz" and (p.f in ("kac", "kaca") or (p.f == "kadar" and i and g[i - 1].f == "ne")) for i, p in enumerate(g))
            self.son_kac = sorular[-1].veri[0] if kacli and len(sorular) == 1 and sorular[0].tur == "sor" else ""
            return [*out, *sorular]
        if tur in ("yaz", "de"):
            kosulda = bool(onceki) and onceki[-1].tur in ("kosul", "degilse", "deger")
            g = self._rastgele_yaz(g)
            return [*out, _Is("yaz", self._yazilacak(g, tur == "de", kosulda, son.f.startswith("yaz")))]
        if tur in ("arti", "eksi"):
            if any(p.tur == "deger" for p in g):
                return [*out, *self._degistir(tur, g, son.f)]
            return [*out, self._puan(tur, g)]
        if tur == "ver":
            tur = "arti" if any(re.match(r"puan|skor", p.f) for p in g) else "yaz"
            return [*out, self._puan(tur, g)] if tur == "arti" else [*out, _Is("yaz", self._yazilacak(g, False))]
        if tur == "topla":
            self._tuket(g, "hepsini", "bunlari", "sayilari", "sayiyi", "onlari", "girdiklerimi", "yazdiklarimi")
            self.sonda = True
            return [*out, _Is("topla")]
        if tur == "atla":
            n = [v for p in g if (v := _sayi(p.f)) is not None]  # "13'ü atla", "7 ve 9'u atla"
            self._tuket([p for p in g if p.tur != "ek" and _sayi(p.f) is None], "sayiyi", "gec")
            k: Dugum | None = None
            for v in n:
                y = self.kars("==", ("ad", self.dolasan), ("sayi", v))
                k = y if k is None else ("veya", k, y)
            return [_Is("atla")] if k is None else [_Is("kosul", k), _Is("atla")]
        if tur == "bitir":
            self._tuket(g)
            return [*out, _Is("bitir")]
        # tekrarla / sürsün / devam et / olsun
        kac = self._hak(g)
        if kac is not None:
            return [_Is("dongu", ("hak", kac))]
        basa = [p for p in g if p.f in ("basa", "bastan", "basindan")]
        if basa or (son.f.startswith(("don", "basla", "oyna")) and any(x.tur in ("kosul", "degilse") for x in onceki)):
            self._tuket(g, "basa", "bastan", "basindan", "geri", "en")
            self.sonra_basa = bool(g) and g[0].f == "sonra" and bool(onceki) and onceki[-1].tur != "tekrar"
            return [*out, _Is("tekrar", "basa")]
        self._tuket(g, "devam", "sormaya", "boyle", "bunu", "bunlari", "bastan", "hepsini", "islemi")
        if not out and not (onceki and onceki[-1].tur == "dongu"):
            raise Olmaz("neyin ne zamana kadar tekrarlanacağını anlayamadım (ör. “bilene kadar sürsün”, “5 kere tekrarla”)")
        return [*out, _Is("tekrar")]

    def _rastgele_yaz(self, g: list[_Soz]) -> list[_Soz]:
        """"elma, armuttan rastgele birini yaz", "1 ile 6 arasında rastgele bir sayı yaz": seçip hemen yazmak."""
        if any(p.f in ("kullanici", "oyuncu", "ben") for p in g):
            return g  # "kullanıcı taş, kağıttan birini yazsın": yazan ben değilim
        sec = next((p for p in g if p.tur == "secenek"), None)
        if sec is not None:
            _, ad, *kalan = self._tut([sec])[0].veri
            self.hazir[ad] = ("sec", ad, *kalan)
            return [_Soz("rast", ad, sec.asil, sec.yer) if p is sec else p for p in g]
        yer = next((i for i, p in enumerate(g) if p.tur == "soz" and re.match(r"aras", p.f)), None)
        if yer is None or not any(p.f in ("rastgele", "rasgele") for p in g):
            return g
        def uygun(p: _Soz, ek: str = "") -> bool:
            return p.tur == "ek" or p.f in ("rastgele", "rasgele", "bir") or bool(re.fullmatch(r"(?:tam )?(?:sayi|rakam)" + ek, p.f))
        a, b = yer, yer + 1
        while a and (uygun(g[a - 1]) or g[a - 1].f in ("ile", "ve") or _sayi(g[a - 1].f) is not None):
            a -= 1
        while a < yer and g[a].f in ("ile", "ve"):
            a += 1
        while b < len(g) and uygun(g[b], "(?:y[iu])?"):
            b += 1
        _, ad, alt, ust = self._tut([*g[a:b], _Soz("soz", "sayi", "sayı")])[0].veri
        self.hazir[ad] = ("rastgele", ad, alt, ust)
        return [*g[:a], _Soz("rast", ad, " ".join(p.asil for p in g[a:b]), _kapsa(g[a:b])), *g[b:]]

    def _karsilastir(self, g: list[_Soz]) -> list[_Is]:
        """"kullanıcının verdiği değerle karşılaştır": sonucu ardından gelen koşullar söyler; burada yalnızca neyin
        karşılaştırıldığını tanıdığımı denetlerim."""
        self.karsilastir = True
        kisim: list[list[_Soz]] = [[]]
        for p in g:
            if p.f in ("ile", "ve"):
                kisim.append([])
            elif p.tur != "ayrac":
                kisim[-1].append(p)
        for k in kisim:
            if any(p.f not in _BOS for p in k) and self.deger(k) is None:
                self._tuket(k, "ikisini", "bunlari", "onlari", "secimleri", "cevaplari", "degerleri", "sonuclari", "birbiriyle")
        return []

    def _tuket(self, g: list[_Soz], *bilinen: str) -> None:
        self.bilinmeyen += [p.asil for p in g if p.f not in _BOS and p.f not in bilinen]

    def _kez(self, g: list[_Soz], out: list[_Is]) -> list[_Soz]:
        """"5 kere …" sözünü ayırır."""
        for i in range(len(g) - 1):
            n = _sayi(g[i].f)
            if isinstance(n, int) and g[i + 1].f in ("kere", "kez", "defa", "tur", "kerre", "soru") and not (
                    i + 3 < len(g) and _sayi(g[i + 2].f) is not None and g[i + 3].f == "kac"):  # "2 kere 3 kaç eder"
                if not 1 <= n <= 1000:
                    raise Olmaz("tekrar sayısı 1 ile 1000 arasında olmalı")
                out.append(_Is("dongu", ("kez", n)))
                return [*g[:i], *g[i + 2:]]
        return g

    def _hak(self, g: list[_Soz]) -> int | None:
        f = [p.f for p in g if p.f not in _BOS]
        if len(f) >= 2 and re.match(r"(?:hak|sans|deneme|tahmin)", f[-1]) and all(
                re.match(r"(?:hak|sans|deneme|tahmin|en|fazla|toplam|yalniz|sadece)", x) or _sayi(x) for x in f):
            n = next((v for x in f if isinstance(v := _sayi(x), int)), None)
            if n is not None and 1 <= n <= 1000:
                return n
        return None

    # ---- sayı aralığı
    def _araligi_oku(self, s: _Soz) -> list[_Is]:
        """"1'den 100'e kadar": sırayla bakılan sayı, sorulmuş bir sayı gibi okunur ("sayı 3'e bölünürse")"""
        a = self.araliklar[s.f]
        uclar: list[Dugum] = []
        for g in (a.bas, a.son):
            v = self.deger(g) if g else ("sayi", 1)
            m = re.fullmatch(r"(ilk|birinci|ikinci)(?:y[ae]|n[ae]|d[ae]n|nd[ae]n)?", g[-1].f) if len(g) == 1 else None
            if m and _SIRA[m.group(1)] < len(self.sorulan):  # "birinciden ikinciye kadar"
                v = ("ad", self.sorulan[_SIRA[m.group(1)]][0])
            if v is None and (all(p.f in _BOS for p in g) or (g[0].f in ("o", "bu") and re.match(r"sayi", g[-1].f))):  # "1'den ona kadar"
                v = self._ben()
            if v is None or v[0] == "metin" or (v[0] == "sayi" and not isinstance(v[1], int)):
                self._takildi([s])
                raise Olmaz("hangi sayıdan hangisine gideceğimi anlayamadım (ör. “1'den 100'e kadar”)")
            for d in dugumler(v):
                if d[0] == "ad":
                    self._sayi_yap(d[1])
            uclar.append(v)
        bas, son = uclar
        geri = a.geri or (bas[0] != "sayi" and son[0] == "sayi" and son[1] <= 1)
        if bas[0] == son[0] == "sayi":
            if a.geri and bas[1] < son[1]:  # "1'den 10'a kadar tersten"
                bas, son = son, bas
            geri = bas[1] > son[1]
            if abs(bas[1] - son[1]) // a.adim >= EN_COK_ARALIK:
                raise Olmaz(f"bu aralık çok uzun; en çok {EN_COK_ARALIK} sayıya bakabiliyorum")
        kok = self._kok(a.isim) if a.isim else "sayi"
        ad = self._ad(kok)
        self.sorulan.append((ad, kok))
        self.turler[ad], self.dolasan, self.dongulu, self.anilan, self.beklenen = "sayi", ad, True, "", None
        self.adimlar.append(f"{s.asil} dolaş")
        return [_Is("aralik", (ad, bas, son, -a.adim if geri else a.adim, a.yalin, a.her))]

    def _biriktirilen(self) -> str:
        if self.dolasan not in self.liste_adi:
            self.liste_adi[self.dolasan] = self._ad("sayilar")
        return self.liste_adi[self.dolasan]

    def _bolen_kosulu(self, g: list[_Soz]) -> Dugum | None:
        """"3'e ve 5'e bölünür", "sadece 3'e bölünür", "hiçbirine bölünmez". Tek bölenli olağan söyleyişse None."""
        m = ar.BOLUNUR.match(g[-1].f) if g else None
        b = ar.bolenler(g[:-1], _sayi) if m is not None else None
        if m is None or b is None:
            return None
        bolen, bag, on = b
        if any(ar.BOLUNUR.match(p.f) for p in on):
            return None  # "2'ye bölünür ve 3'e bölünmez": iki ayrı koşul
        yalniz = any(p.f in ("sadece", "yalniz", "yalnizca") for p in on)
        on = [p for p in on if p.f not in ("sadece", "yalniz", "yalnizca")]
        olumsuz = bool(m.group("olumsuz"))
        if not bolen:
            bolen, n = self.bolenler, {"ikisi": 2, "ucu": 3}.get(bag)
            if len(bolen) < 2 or (n is not None and n != len(bolen)):
                raise Olmaz(f"“{' '.join(p.asil for p in g)}” dedin ama tarifte {len(bolen)} bölen saydın; hangilerini kastettiğini anlayamadım")
        if bag == "hicbiri" and not olumsuz:
            raise Olmaz(f"“{' '.join(p.asil for p in g)}” koşulunu anlayamadım")
        if len(bolen) == 1 and not yalniz and not olumsuz:
            return None
        ek = _Soz("ek", "e", "e")
        def tek(x: tuple[_Soz, _Soz | None]) -> Dugum:
            return self._tek_kosul([*on, x[0], x[1] if x[1] is not None and re.fullmatch(r"y?[ae]", x[1].f) else ek, _Soz("soz", "bolunur", "bölünür")])
        k: Dugum | None = None
        for x in bolen:
            y = _tersi(tek(x)) if olumsuz else tek(x)
            k = y if k is None else ("veya" if bag in ("veya", "biri") and not olumsuz else "ve", k, y)
        for x in self.bolenler if yalniz else []:
            if all(x[0].f != z[0].f for z in bolen):  # "sadece 3'e": sözü edilen öbür sayılara değil
                k = ("ve", k, _tersi(tek(x)))
        return k

    # ---- adlandırılmış değerler
    def _ata(self, g: list[_Soz], fiil: str = "") -> list[_Is]:
        """"canım 100 olsun", "sağlığım 100, param 50 altın olsun", "100'de sabitle"."""
        dolu = [p for p in g if p.tur not in ("ayrac", "ek") and (p.f not in _BOS or _sayi(p.f) is not None)]
        if fiil.startswith("sifirla"):
            self._tuket([p for p in dolu if p.tur != "deger"])
            return [_Is("deger", (p.f, "=", ("sayi", 0))) for p in dolu if p.tur == "deger"]
        if fiil.startswith(("sabitle", "esitle")) and self.son_deger and not any(p.tur == "deger" for p in dolu):
            dolu = [_Soz("deger", self.son_deger, ""), *dolu]
        out: list[_Is] = []
        ad = n = None
        for p in dolu:
            v = _sayi(p.f) if p.tur == "soz" else None
            if p.tur == "deger" and ad is None:
                ad = p.f
            elif v is not None and n is None:
                n = v
            elif not (n is None and out and dg.BIRIM.match(p.f)) and p.f not in (
                    "ile", "degeri", "miktari", "kalan", "mevcut", "toplam", "ait", "elimde", "cebimde", "bende"):
                self._tuket([p])
            if ad is not None and n is not None:
                out.append(_Is("deger", (ad, "=", ("sayi", n))))
                ad = n = None
        if ad is not None or n is not None or not out:
            raise Olmaz("hangi değerin kaç olacağını anlayamadım (ör. “canım 100 olsun”)")
        return out

    def _degistir(self, tur: str, g: list[_Soz], fiil: str) -> list[_Is]:
        """"canımdan 20 düş", "paramı harcadığım kadar azalt", "canavarın canını 5 ile 10 arasında azalt"."""
        op = "+" if tur == "arti" else "-"
        self.anilan = next(p.f for p in g if p.tur == "deger")
        kadar = next((i for i, p in enumerate(g) if p.f == "kadar"), None)
        if kadar is not None:
            k = next(i for i, p in enumerate(g) if p.tur == "deger")
            ad, soz = g[k].f, [p for p in g[k + 1:kadar] if p.tur != "ayrac"]
            self._tuket([*g[:k], *g[kadar + 1:]])
            return [_Is("deger", (ad, op, self._ne_kadar(soz)))]
        dolu = [p for p in g if p.tur not in ("ayrac", "ek") and (p.f not in _BOS or _sayi(p.f) is not None)]
        adlar = [p.f for p in dolu if p.tur == "deger"]
        sayilar = [(i, v) for i, p in enumerate(dolu) if p.tur == "soz" and (v := _sayi(p.f)) is not None]
        aralik = len(sayilar) == 2 and any(re.match(r"aras", p.f) for p in dolu)
        kalan = [p for i, p in enumerate(dolu) if p.tur != "deger" and not any(i == j for j, _ in sayilar) and not (
            any(i == j + 1 for j, _ in sayilar) and dg.BIRIM.match(p.f)) and p.f not in ("toplam", "kalan", "mevcut") and not (aralik and re.match(r"aras|ile$|rastgele", p.f))]
        dolasan_mi = bool(self.dolasan and kalan) and self.deger(kalan) == ("ad", self.dolasan)
        if dolasan_mi:  # "sayıyı toplama ekle"
            kalan = []
        self._tuket(kalan)
        if aralik and all(isinstance(v, int) for _, v in sayilar):
            alt, ust = sorted(int(v) for _, v in sayilar)
            m = self._ad("miktar")
            return [_Is("deger", (a, op, ("ad", m), ("rastgele", m, alt, ust))) for a in adlar]
        if len(sayilar) > 1:
            raise Olmaz("bu değeri ne kadar değiştireceğimi anlayamadım (ör. “canımı 20 azalt”)")
        kac, self.son_kac = self.son_kac or (self.dolasan if self.dolasan and dolasan_mi else ""), ""
        birer = re.match(r"ar[dt]|azal|eksil", fiil) is not None  # "canımı azalt": bir azalt
        if not sayilar and kac and not birer:  # "ne kadar harcadığımı sor, paramdan düş": söylediğin kadar
            self._sayi_yap(kac)
            return [_Is("deger", (a, op, ("ad", kac))) for a in adlar]
        if not sayilar and (kac or not birer):
            raise Olmaz(f"“{fiil}” dedin ama ne kadar, söylemedin (ör. “20 {fiil}”)")
        return [_Is("deger", (a, op, ("sayi", sayilar[0][1] if sayilar else 1))) for a in adlar]

    def _ne_kadar(self, soz: list[_Soz]) -> Dugum:
        """"o kadar", "harcadığım kadar", "gücüm kadar": sorduğum sayı ya da başka bir değer."""
        dolu = [p for p in soz if p.f not in _BOS and p.tur != "ek"]
        v = self.deger(dolu) if dolu else None
        if v is None and self.sorulan and (not dolu or (len(dolu) == 1 and sum(
                p.f.startswith(dolu[0].f[:-1]) for p in self.sozler) > 1)):  # "ne kadar harcadığımı sor … harcadığım kadar"
            v = self._ben()
        if v is None or self._turu(v) == "metin":
            self.bilinmeyen += [p.asil for p in dolu]
            raise Olmaz("ne kadar değiştireceğimi anlayamadım (ör. “canımı 20 azalt”)")
        if v[0] == "ad":
            self._sayi_yap(v[1])
        return v

    def _hedef(self, ad: str, n: float) -> Dugum:
        """"param 100 olursa": değer 30'ar 30'ar artıyorsa tam 100 olmayabilir; ulaşınca ya da geçince demektir."""
        bas = self.degerler[ad].bas
        return (">=" if n > bas else "<=" if n < bas else "==", ("ad", ad), ("sayi", n))

    def _deger_kosulu(self, f: str, g: list[_Soz]) -> Dugum | None:
        """"canım bitince", "param 100 olursa", "altınım varsa", "param 30'a yetmiyorsa". Başka türlüyse None: olağan karşılaştırma."""
        d = [p for p in g if p.tur == "deger"]
        if not d:
            return None
        self.son_deger = self.anilan = d[0].f
        dolu = [p for p in g if p.tur != "deger" and (p.f not in _BOS or _sayi(p.f) is not None) and p.tur not in ("ek", "ayrac")
                and not dg.BIRIM.match(p.f)]
        v: Dugum = ("ad", d[0].f)
        if len(d) != 1:
            return None
        if not dolu:
            if re.match(r"bit|tuken|kalma|sifirlan", f):
                return ("<=", v, ("sayi", 0))
            return (">", v, ("sayi", 0)) if re.match(r"vars|varken", f) else None
        n = _sayi(dolu[0].f) if len(dolu) == 1 else None
        if n is None:
            return None
        if re.match(r"yetm", f):
            return ("<", v, ("sayi", n))
        if re.match(r"yet[ei]|vars", f):
            return (">=", v, ("sayi", n))
        return self._hedef(d[0].f, n) if re.match(r"ol(?!m[au])|ulas|dus|in[ei]|inin|var|gel|kal(?!ma)|cik", f) else None

    # ---- "… kadar"
    def _kadar(self, g: list[_Soz]) -> list[_Is]:
        dolu = [p for p in g if p.f not in _BOS and p.tur != "ek"]
        if any(p.tur == "deger" for p in dolu) and dolu[-1].tur == "soz":
            k = self._deger_kosulu(dolu[-1].f, [p for p in g if p is not dolu[-1]])
            if k is not None:
                return [_Is("dongu", ("kosul", k))]
        if not dolu:
            raise Olmaz("“kadar” sözünden önce ne olması gerektiğini anlayamadım")
        son = dolu[-1].f
        if re.fullmatch(r"(?:bil|bul|tuttur|tutt)(?:ene|ana|urana)|bilinceye|bulunca?ya", son) or (
                son in ("edene", "yapana") and any(p.f.startswith("tahmin") for p in dolu)):
            self._tuket(dolu[:-1], "dogru", "tahmin", "tahminimi", "sayiyi", "dogruyu", "cevabi")
            return [_Is("dongu", ("bilene",))]
        if re.fullmatch(r"(?:di|de|yaz|gir|soyle)\w*(?:ene|ana|yene|inceye|incaya|eyene)", son):
            soz = dolu[:-1]
            if any(p.f == "dogru" and p.tur == "soz" for p in soz):  # "doğru girene kadar", "doğru şifreyi yazana kadar"
                kalan = [p for p in soz if p.f != "dogru" and self.deger([p]) is None]
                self._tuket(kalan, "cevabi", "cevap", "sonucu")
                return [_Is("dongu", ("bilene",))]
            if len(soz) != 1 or soz[0].tur not in ("soz", "tirnak"):
                raise Olmaz("hangi söz yazılınca biteceğini anlayamadım (ör. “dur” yazana kadar)")
            n = _sayi(soz[0].f)
            return [_Is("dongu", ("soz", n if n is not None else kucuk(soz[0].asil)))]
        if son in ("olana", "oluncaya"):
            return [_Is("dongu", ("kosul", self.kosul(dolu[:-1])))]
        self.bilinmeyen += [p.asil for p in dolu]
        raise Olmaz(f"“{' '.join(p.asil for p in g)} kadar” ne zamana kadar demek, anlayamadım")

    # ---- "sayı tut"
    def _ad(self, kok: str) -> str:
        ad = re.sub(r"[^a-z0-9]+", "_", kok).strip("_") or "deger"
        ad = {"ism": "isim", "sehr": "sehir", "fikr": "fikir", "olduk": "cevap"}.get(ad, ad)
        if ad[0].isdigit() or keyword.iskeyword(ad) or len(ad) < 2 or ad in ("input", "print", "random", "re", "int", "float"):
            ad = f"d_{ad}"
        asil, n = ad, 2
        while ad in self.adlar:
            ad, n = f"{asil}{n}", n + 1
        self.adlar.add(ad)
        return ad

    def _tut(self, g: list[_Soz]) -> list[_Is]:
        cb = next((p for p in g if p.tur == "canta"), None)
        if cb is not None and self.canta.islemler[int(cb.f[1:])].kip == "rastgele":  # "çantamdan rastgele birini seç"
            self._tuket([p for p in g if p is not cb])
            self.adimlar.append(cb.asil)
            return [_Is("tut", ct.degere(self, self.canta, self.canta.islemler[int(cb.f[1:])]))]
        sec = next((p for p in g if p.tur == "secenek"), None)
        if sec is None and all(p.f in _BOS for p in g):  # "bilgisayar da seçsin": aynı seçeneklerden
            sec = next((s for s in self.sozler if s.tur == "secenek"), None)
        if sec is not None:
            k = next((i for i, p in enumerate(g) if p.f in ("karsi", "karsilik")), None)
            if k is not None and (self.deger(g[:k]) is not None or all(p.f in _BOS for p in g[:k])):
                g = g[k + 1:]  # "seçilen değere karşı": neye karşı olduğunu biliyorum
            self._tuket([p for p in g if p is not sec], "ayni")
            ad = self.son_alinan = self._ad("secilen")
            self.tutulan.append((ad, "metin", "seçtiğim"))
            liste = sec.f.split("\x00")
            self.adimlar.append(f"rastgele birini seç: {sec.asil}")
            return [_Is("tut", ("sec", ad, liste, *([self.paylar[sec.f]] if sec.f in self.paylar else [])))]
        sayilar = [(i, v) for i, p in enumerate(g) if p.tur == "soz" and isinstance(v := _sayi(p.f), int) and p.f != "bir"]
        aralik = any(re.match(r"aras", p.f) for p in g)
        if not aralik or len(sayilar) < 2:
            if not any(re.match(r"sayi|rakam", p.f) for p in g):
                self._tuket(g)
                raise Olmaz("ne tutacağımı anlayamadım (ör. “1 ile 100 arasında bir sayı tut”)")
            raise Olmaz("sayıyı hangi aralıkta tutacağımı söylemedin (ör. “1 ile 100 arasında”)")
        yer = next(i for i, p in enumerate(g) if re.match(r"aras", p.f))
        once = [v for i, v in sayilar if i < yer]
        kac = next((v for i, v in sayilar if i > yer), 1) if len(once) == 2 else (once[0] if len(once) == 3 else 1)
        if len(once) not in (2, 3) or not 1 <= kac <= 5:
            raise Olmaz("sayıyı hangi aralıkta tutacağımı anlayamadım")
        alt, ust = sorted(once[-2:])
        self._tuket([p for p in g if p.tur != "ek" and _sayi(p.f) is None and not re.match(r"aras|sayi|rakam|tam", p.f)], "ile", "farkli")
        out = []
        for _ in range(kac):
            ad = self.son_alinan = self._ad("tutulan")
            self.tutulan.append((ad, "sayi", "tuttuğum sayı"))
            out.append(_Is("tut", ("rastgele", ad, alt, ust)))
        self.adimlar.append(f"{alt} ile {ust} arasında rastgele {'bir' if kac == 1 else kac} sayı tut")
        return out

    # ---- "tahminimi sor"
    def _sor(self, son: _Soz, g: list[_Soz], donguden: bool) -> list[_Is]:
        tirnak = next((p for p in g if p.tur == "tirnak"), None)
        if tirnak is None and len(g) > 2 and g[-1].f == "diye":  # tırnaksız soru: "… neresi diye sor"
            i = max((i for i, p in enumerate(g) if p.tur == "ayrac"), default=-1) + 1
            while i < len(g) - 1 and g[i].f in ("kullaniciya", "oyuncuya", "kullanicidan", "oyuncudan", "ona", "sonra", "once", "ardindan", "ve", "bana", "benden", "daha"):
                i += 1
            if any(p.tur != "ayrac" and p.f not in _BOS for p in g[:i]):
                self._bitmedi(g[:i])
            soru = "".join((" " if j and p.tur != "ek" else "'" if j else "") + p.asil for j, p in enumerate(g[i:-1]))
            ad = self._yeni_soru("cevap", "cevap")
            self.adimlar.append(f"“{soru}” diye sor")
            return [_Is("sor", (ad, [("metin", soru[:1].replace("i", "İ").upper() + soru[1:] + "?")]))]
        ham, g = g, [p for p in g if p.tur != "ayrac"]
        sec = next((p for p in g if p.tur == "secenek"), None)
        if sum(p.tur == "tirnak" for p in g) > 1:  # "“vur” veya “kaç” iste"
            tirnak = None
        if sec is None and tirnak is None and any(p.f in ("ya", "yada", "veya") for p in g):  # "1 ya da 2 iste"
            a = next((i for i, p in enumerate(ham) if p.f not in _BOS and p.tur != "ayrac"), 0)
            secim, k, _ = self._liste_oku(ham, a)
            if len(secim) < 2 or any(p.tur != "ayrac" and p.f not in _BOS and not re.match(r"secenek|secim", p.f) for p in ham[k:]):
                raise Olmaz("hangi seçenekleri soracağımı anlayamadım (ör. “taş, kağıt, makastan birini iste”)")
            sec = _Soz("secenek", "", ", ".join(tr_lower(p.asil) for p in secim))
            g = [sec]
        if sec is not None:
            self._tuket([p for p in g if p is not sec and p is not tirnak], "secmesini", "secmemi", "girmesini", "yazmasini",
                        "soylemesini", "girmemi", "yazmami", "soylememi")
            self.adimlar.append(f"birini sor: {sec.asil}")
            ad = self._yeni_soru("secim", "secim")
            if not all(_sayi(x) is not None for x in sec.asil.split(", ")):
                self.turler[ad] = "metin"
            return [_Is("sor", (ad, [("metin", tirnak.asil if tirnak else f"Seçimin ({sec.asil}):")]))]
        dolu = [p for p in g if p is not tirnak and p.tur != "ek" and (p.f not in _BOS or _sayi(p.f) is not None)]
        dolu = [p for p in dolu if p.f not in ("bir", "diye")]
        if tirnak is None and all(p.f in ("soruyu", "sorumu", "sorulari", "ayni", "bastan") for p in dolu):
            if self.sorulan:  # "bilene kadar tekrar sor"
                return [_Is("tekrar")]
            if self.tutulan:  # "sayı tut, bana sor": tuttuğumu tahmin etmeni istiyorsun
                self.adimlar.append("tahminini sor")
                return [_Is("sor", (self._yeni_soru("tahmin", "tahmin"), [("metin", "Tahminin:")]))]
            raise Olmaz("neyi soracağımı anlayamadım (ör. “bana tahminimi sor”)")
        if tirnak is not None:
            self._tuket(dolu, "cevabimi", "cevabini", "sorusunu", "soruyu", "sayi", "tahminimi", "kelime", "adimi")
            kok = next((self._kok(p.f) for p in dolu if p.f not in ("sorusunu", "soruyu")), "cevap")
            ad = self._yeni_soru(kok, kok)
            self.adimlar.append(f"“{tirnak.asil}” diye sor")
            return [_Is("sor", (ad, [("metin", tirnak.asil)]))]
        if any(re.match(r"aras", p.f) for p in dolu):
            raise Olmaz("cevabını belli bir aralıkla sınırlamayı henüz bilmiyorum; aralığı söylemeden sor de, dışında kalırsa ne "
                        "yapacağımı ayrıca söyle")
        if self.secenekler and len(dolu) == 1 and dolu[0].f in ("birini", "birisini", "secimimi", "secimini"):
            liste = next(s.asil for s in self.sozler if s.tur == "secenek")
            return [_Is("sor", (self._yeni_soru("secim", "secim"), [("metin", f"Seçimin ({liste}):")]))]
        if (h := self._hesap_sorusu(dolu)) is not None:
            return [h]
        kac = 1
        if (n := _sayi(dolu[0].f)) is not None and len(dolu) > 1:
            if not isinstance(n, int) or not 1 <= n <= 6:
                raise Olmaz("en çok 6 şeyi ayrı ayrı sorabilirim; daha çoğu için “5 kere sor” de")
            kac, dolu = n, dolu[1:]
        out = []
        for ad_sozleri in self._ve_ile_bol(ham, dolu):
            asil = " ".join(tr_lower(p.asil) for p in ad_sozleri)
            kok = "cevap" if ad_sozleri[0].f in ("ne", "hangi", "hangisi") else self._kok(ad_sozleri[-1].f)
            for i in range(kac):
                ad = self._yeni_soru(kok, " ".join([*(p.f for p in ad_sozleri[:-1]), kok]))
                yazi = self._sorusu(asil) if kac == 1 else f"{i + 1}. {_yalin(asil)}:"
                out.append(_Is("sor", (ad, [("metin", yazi)])))
            self.adimlar.append(f"{f'{kac} ' if kac > 1 else ''}{asil} sor")
        return out

    @staticmethod
    def _ve_ile_bol(g: list[_Soz], dolu: list[_Soz]) -> list[list[_Soz]]:
        """"adımı ve yaşımı" → iki soru."""
        out: list[list[_Soz]] = [[]]
        for p in g:
            if p.f in ("ve", "ile", "sonra") or p.tur == "ayrac":
                out.append([])
            elif any(p is d for d in dolu):
                out[-1].append(p)
        return [x for x in out if x]

    @classmethod
    def _kok(cls, f: str) -> str:
        k = cls._kok_bul(f)
        return "cevap" if re.fullmatch(r"old[iu][gk]", k) else k[:-1] + "k" if k.endswith("g") else k

    @staticmethod
    def _kok_bul(f: str) -> str:
        """"tahminimi" → "tahmin", "sayıyı" → "sayi", "yaşımı" → "yas"."""
        for k in ("sayi", "yazi", "soru", "sarki", "kapi", "kisi"):
            if _kok_ayni(f, k):
                return k
        for ek in (r"l[ae]r[iu]m[iu]$", r"l[ae]r[iu]$", r"[iu]m[iu]$", r"m[iu]$", r"y[iu]$", r"s[iu]n[iu]$", r"[iu]n[iu]$"):
            if (m := re.search(ek, f)) and m.start() >= 2:
                k = f[:m.start()]
                return {"g": k[:-1] + "k", "b": k[:-1] + "p"}.get(k[-1], k) if ek == r"[iu]m[iu]$" and len(k) > 3 else k
        m = re.search(r"(?<=[^aeiou\W])[iu]$", f)
        k = f[:m.start()] if m and len(f) > 3 else f
        return k

    @staticmethod
    def _sorusu(asil: str) -> str:
        """Sorunun yazısı: "tahminimi" → "Tahminin:", "sayıyı" → "Sayı:"."""
        return _yalin(asil)[:1].replace("i", "İ").upper() + _yalin(asil)[1:] + ":"

    def _yeni_soru(self, kok: str, tam: str) -> str:
        ad = self._ad(kok)
        self.sorulan.append((ad, tam))
        self.anilan, self.son_alinan = "", ad
        self.beklenen = None
        tarih = kok in ("gun", "ay") and " " in tam and not tam.startswith("kac ")  # "doğum günümü": "3 Mayıs" da denebilir
        if _SAYI_AD.match(kok) and not tarih:
            self.turler.setdefault(ad, "?sayi")
        return ad

    def _hesap_sorusu(self, dolu: list[_Soz]) -> _Is | None:
        """"çarpımını bana sor": tuttuğum sayılarla bir hesap sorusu; doğru cevabı bilirim."""
        sayilar = [a for a, t, _ in self.tutulan if t == "sayi"]
        op = next((o for p in dolu[-1:] for k, o in _ISLEM_SOZ.items() if re.match(k + r"(?:l[ae]r)?[iu]", p.f)), None)
        if op is None or not sayilar:
            return None
        if len(sayilar) != 2:
            raise Olmaz("hesap sorusu için iki sayı tutmam gerekiyor")
        self._tuket(dolu[:-1], "sayilarin", "sayinin", "onlarin", "bunlarin", "iki", "tuttugun", "bu")
        a, b = (("ad", x) for x in sayilar)
        ad = self._yeni_soru("cevap", "cevap")
        self.turler[ad] = "sayi"
        self.beklenen = (op, a, b)
        self.adimlar.append(f"{dolu[-1].asil} sor")
        return _Is("sor", (ad, [a, ("metin", {"*": "x"}.get(op, op)), b, ("metin", "kaç eder?")]))

    # ---- değerler
    def deger(self, g: list[_Soz], sessiz: bool = False) -> Dugum | None:
        """"tuttuğun sayı", "tahminim", "10", "ikisinin toplamı", "karesi" → ifade."""
        kim = next((p.f for p in g if p.f in ("kullanicinin", "oyuncunun", "sistemin", "bilgisayarin", "benim", "senin")), "")
        g = [p for p in g if p.tur != "ek" and (p.f not in _BOS or p.f in ("sayisini", "ilk"))]
        if not g:
            return None
        if any(p.tur == "deger" for p in g):
            kalan = [p for p in g if p.tur == "deger" or p.f not in ("kalan", "mevcut", "yeni", "guncel", "son", "simdiki", "toplam")]
            if len(kalan) != 1:
                return None
            self.anilan = kalan[0].f
            return ("ad", kalan[0].f)
        if len(g) == 1:
            p = g[0]
            if p.tur == "tirnak":
                return ("metin", p.asil)
            if p.tur == "secenek":
                return None
            if p.tur == "canta":
                return ct.degere(self, self.canta, ci) if (ci := self.canta.islemler[int(p.f[1:])]).kip in ("boy", "kac") else None
            if (n := _sayi(p.f)) is not None:
                return ("sayi", n)
        f = [p.f for p in g]
        t = " ".join(f)
        if self.dolasan and re.fullmatch(r"(?:sayi(?:nin)? )?kendis[iu](?:ni)?|aynen", t):
            return ("ad", self.dolasan)
        if re.fullmatch(r"dogru (?:cevap|cevab|sonuc|sonuc)\w*", t):
            return self.dogru()
        if (m := re.fullmatch(r"(sec|ver|yaz|gir|soyle|de|cikar|tut)(?:tig|dig|ildig|ilen|en)\w*(?: \w+)?", t)) and (
                kim or t.startswith(("secilen", "verilen", "girilen", "yazilan"))):
            if kim in ("sistemin", "bilgisayarin", "senin"):
                return ("ad", self.tutulan[-1][0]) if self.tutulan else None
            return ("ad", self.sorulan[-1][0]) if self.sorulan else None
        if re.fullmatch(r"(?:cevab|cevap)\w*(?:im|imi|imin)|(?:girdig|yazdig|soyledig|verdig)\w+(?: (?:sayi|sey|kelime|cevab|cevap|metn|metin)\w*)?", t):
            return ("ad", self.sorulan[-1][0]) if self.sorulan else None
        ile = next((i for i, p in enumerate(g) if p.f == "ile"), None)
        op = next((o for k, o in _ISLEM_SOZ.items() if re.fullmatch(k + _HAL, f[-1])), None)
        if ile and op and self.sorulan:  # "5 ile çarpımı", "yaşım ile 10'un toplamı"
            a, b = self.deger(g[:ile]), self.deger(g[ile + 1:-1])
            if a is None and ile > 1 and (x := self.deger(g[:1])) is not None and x[0] == "ad":  # "sayının 7 ile çarpımı"
                a, b = x, self.deger(g[1:ile])
            if a is None or (b is None and ile + 2 < len(g)):
                return None
            x, y = (("ad", self.sorulan[-1][0]), a) if b is None else (a, b)
            self._sayi_yap(*(z[1] for z in (x, y) if z[0] == "ad"))
            return (op, x, y)
        m = re.match(r"(?:tuttug|aklindaki|sectig|belirledig|urettig)\w*(?: (.*))?$", t)
        if m and self.tutulan:
            if m.group(1) is None or re.fullmatch(r"(?:sayi|sey|kelime)" + _HAL, m.group(1)):
                return ("ad", self.tutulan[-1][0])
            return None
        if len(f) == 1 and (m := re.fullmatch(r"(ilk|birinci|ikinci|ucuncu|dorduncu)(?:s?i)(?:n[ei]|nd[ea]n|nin)?", f[0])):
            hepsi = [a for a, _ in self.sorulan] or [a for a, _, _ in self.tutulan]
            return ("ad", hepsi[_SIRA[m.group(1)]]) if _SIRA[m.group(1)] < len(hepsi) else None
        if f[0] in _SIRA and len(f) == 2:
            hepsi = [a for a, k in self.sorulan if _kok_ayni(f[1], k)] or [a for a, _, _ in self.tutulan]
            return ("ad", hepsi[_SIRA[f[0]]]) if _SIRA[f[0]] < len(hepsi) else None
        for ad, kok in reversed(self.sorulan):
            if _kok_ayni(t, kok) or (len(g) == 1 and _kok_ayni(t, kok.split()[-1])):
                if self.hak_bitti and self.tutulan and not re.search(r"[iu]m(?:[iu]|$)", t):
                    return ("ad", self.tutulan[-1][0])
                return ("ad", ad)
        if re.fullmatch(r"kalan (?:hak|deneme|sans)\w*(?: sayis\w*)?|kac (?:hakk|denem|sans)\w* kald\w*", t):
            n = next((v for a, b in zip(self.sozler, self.sozler[1:], strict=False)
                      if re.match(r"hak|deneme|sans|tahmin", b.f) and isinstance(v := _sayi(a.f), int)), None)
            return ("-", ("sayi", n), ("ad", "deneme")) if n is not None else None
        if re.fullmatch("(?:sayi|rakam)" + _HAL, t) and self.tutulan:
            return ("ad", self.tutulan[-1][0])
        if re.fullmatch(r"puan" + _HAL + r"|skor" + _HAL, t):
            return ("ad", "puan")
        if re.fullmatch(r"(?:deneme|tahmin|tur) sayis[iu]\w*|(?:kac|kacinci) (?:deneme|tahmin|kere|kez|tur|sefer|defa)\w*(?: \w*(?:bil|bul|bit|tuttur|yap|oyna|dene)\w*)?", t):
            return ("ad", "deneme")
        if re.fullmatch(r"kac(?: tane)?(?: soru\w*)? dogru\w*(?: (?:yap|bil|cevapla)\w*)?|dogru sayi\w*", t):
            return ("ad", "dogru")
        return self._hesap(g, t)

    def _hesap(self, g: list[_Soz], t: str) -> Dugum | None:
        """Sorulanlardan hesaplanan değer: iki sayının toplamı, bir sayının karesi, döngüde girilenlerin ortalaması."""
        if self.sonda and self.dongulu and self.sorulan and not self.liste_adi:
            liste = self._ad("sayilar" if self.dolasan == self.sorulan[-1][0] else "girilenler")
            v = self._listeden(liste, t)
            if v is not None:
                self.liste_adi[self.sorulan[-1][0]] = liste
                self._sayi_yap(self.sorulan[-1][0])
            return v
        biriken = next(iter(self.liste_adi.values()), None)
        if biriken is not None and self.sonda:
            return self._listeden(biriken, t)
        t = re.sub(r"^hangi(?:si|leri)\w* (?:daha )?(buyuk|kucuk)\w*(?: oldugunu)?$|^(buyuk|kucuk) olan\w*$", lambda m: "en " + (
            "buyugunu" if "buyuk" in m.groups() else "kucugunu"), t)
        t = t.replace("harfli oldugunu", "harf oldugunu")
        sorulan = [a for a, _ in self.sorulan]
        if self.dolasan:  # sıradaki sayı ve döngüde sorulan ayrı şeylerdir: adı geçen, yoksa sonuncusu
            sorulan = [a for a, kok in self.sorulan if " " in t and _kok_ayni(t.split(" ")[0], kok.split()[-1])][-1:] or sorulan[-1:]
        sorulan = sorulan or [a for a, _, _ in self.tutulan]
        soz = re.sub(r"^(?:(?:girdig|yazdig|bunlarin|onlarin|ikisinin|sayilarin|sayinin|kelimenin|metnin|bunun|onun|adimin"
                     r"|tahminimin|cevabimin)\w* ?|(?:iki|uc|dort) sayi\w* ?)+(?=\w)", "", t)
        for _, kok in self.sorulan:
            bas = soz.split(" ")[0]
            if " " in soz and _kok_ayni(bas, kok.split()[-1]):
                soz = soz.split(" ", 1)[1]
        if not sorulan or not soz:
            return None
        if len(sorulan) >= 2:
            op = next((o for k, o in _ISLEM_SOZ.items() if re.fullmatch(k + _HAL, soz)), None)
            if op in ("+", "*") or (op and len(sorulan) == 2):
                x: Dugum = ("ad", sorulan[0])
                for a in sorulan[1:]:
                    x = (op, x, ("ad", a))
                self._sayi_yap(*sorulan)
                return x
            v = self._islev("liste", soz, ("liste", [("ad", a) for a in sorulan]))
            if v is not None:
                self._sayi_yap(*sorulan)
            return v
        ad = sorulan[-1]
        for tur in ("metin", "sayi") if not self.turler.get(ad, "").endswith("sayi") else ("sayi",):
            v = self._islev(tur, soz, ("ad", ad))
            if v is not None:
                self._tur_yap(ad, tur)
                return v
        return None

    def _listeden(self, liste: str, t: str) -> Dugum | None:
        if re.fullmatch(r"kac (?:tane )?(?:sayi|kelime|sey)\w* (?:gir|yaz|soyle)\w*", t):
            t = "eleman sayisi"
        soz = re.sub(r"^(?:(?:girdig|yazdig|girilen|butun|tum|hepsinin|bunlarin|onlarin|sayilarin)\w* ?)+(?=\w)", "", t)
        return self._islev("liste", soz, ("ad", liste))

    _KONU: ClassVar[dict[str, tuple[str, str]]] = {
        "liste": ("listedeki sayıların", "sayilar"), "sayi": ("sayının", "sayi"), "metin": ("metnin", "metin")}

    def _islev(self, tur: str, soz: str, arg: Dugum) -> Dugum | None:
        """Küçük iş: programını ``dal.kod.cumle`` cümleden kurar; kuramazsa None."""
        bas, girdi = self._KONU[tur]
        for on in ((bas, "metindeki") if tur == "metin" else (bas, "sayıların") if tur == "liste" else (bas,)):
            c = cumleden(f"{on} {soz} bulan program yaz", self.programlar)
            if c.program is not None and c.program.turler == (girdi,):
                ad = re.sub(r"[^a-z0-9]+", "_", soz).strip("_")
                ad = re.sub(r"(?<=[iu])n[iu]$", "", ad)
                ad = ad if ad and not ad[0].isdigit() else f"is_{ad}"
                while ad in self.adlar and ad not in self.islevler:
                    ad += "_bul"
                self.islevler[ad] = c.program
                return ("fn", ad, arg)
        return None

    def _tur_yap(self, ad: str, tur: str) -> None:
        eski = self.turler.get(ad, "")
        if eski in ("sayi", "metin") and eski != tur:
            raise Olmaz(f"“{ad}” bir yerde sayı, bir yerde metin gibi kullanılıyor")
        self.turler[ad] = tur

    def _sayi_yap(self, *adlar: str) -> None:
        for a in adlar:
            if any(a == s for s, _ in self.sorulan):
                self._tur_yap(a, "sayi")

    def _turu(self, x: Dugum) -> str:
        """İfadenin türü; belli değilse ""."""
        if x[0] in ("sayi", "metin"):
            return str(x[0])
        if x[0] == "ad":
            for a, t, _ in self.tutulan:
                if a == x[1]:
                    return t
            if x[1] in self.degerler:
                return "sayi"
            t = self.turler.get(x[1], "")
            return t if t in ("sayi", "metin") else "sayi" if x[1] in ("puan", "deneme", "dogru") else ""
        if x[0] == "fn":
            d = self.islevler[x[1]].donus
            return "sayi" if d in ("sayi", "ondalik") else "metin" if d == "metin" else ""
        return "sayi" if x[0] in ("+", "-", "*", "/", "boy", "kac") else ""

    def kars(self, op: str, a: Dugum, b: Dugum) -> Dugum:
        ta, tb = self._turu(a), self._turu(b)
        t = "sayi" if op in ("<", ">", "<=", ">=") else ta or tb
        for x, tx in ((a, ta), (b, tb)):
            if t and tx and tx != t:
                raise Olmaz("bir sayıyla bir metni karşılaştıramam")
            if t and not tx and x[0] == "ad" and x[1] in dict(self.sorulan):
                self._tur_yap(x[1], t)
        degerli = [x[1] for x in (a, b) if x[0] == "ad" and x[1] in self.degerler]
        if degerli:  # "büyükse" gibi eksiltili sözler sorulana bakar, değere değil
            self.son_deger = degerli[0]
            if b == ("sayi", 0) and op in ("==", "!="):  # 20'şer azalan değer 0'ın altına da inebilir
                op = "<=" if op == "==" else ">"
            return (op, a, b)
        self.son_kars = (a, b)
        if op == "==" and self.sorulan and a == ("ad", self.sorulan[-1][0]) and b[0] in ("sayi", "metin") and not self.sabit_dogru:
            self.sabit_dogru = b
        return (op, a, b)

    def dogru(self) -> Dugum | None:
        if self.beklenen is not None:
            return self.beklenen
        return ("ad", self.tutulan[-1][0]) if self.tutulan else self.sabit_dogru

    def dogru_mu(self) -> Dugum:
        d = self.dogru()
        if d is None or not self.sorulan:
            raise Olmaz("neyin doğru sayılacağını anlayamadım; cevap neye eşit olmalı?")
        return self.kars("==", ("ad", self.sorulan[-1][0]), d)

    # ---- koşullar
    def _kosul_isi(self, son: _Soz, g: list[_Soz]) -> _Is:
        f = son.f
        g = [_Soz("soz", _KIM[p.f], _KIM[p.f]) if p.tur == "soz" and p.f in _KIM else p for p in g]
        if self.anilan and re.match(r"in[ei]|dus|gec|cik[ai]|ulas|bit|tuken|kalma|ol(?:ur|unca)", f) and all(
                p.tur == "ek" or p.f in _BOS or _sayi(p.f) is not None or re.match(r"alt|ust|uzer", p.f) for p in g) and (
                bool(re.match(r"bit|tuken|kalma", f)) or any(_sayi(p.f) is not None for p in g)):
            g = [_Soz("deger", self.anilan, ""), *g]
        if (dk := self._deger_kosulu(f, g)) is not None:
            return _Is("kosul", dk)
        if f == "ise":
            return _Is("kosul", self.kosul(g))
        ayni = [p for p in g if p.f not in _BOS]
        if _SECTIYSE.fullmatch(f) and len(ayni) == 1 and ayni[0].f in ("ayni", "farkli"):  # "aynı çıkarsa"
            return _Is("kosul", self.kosul(g))
        if _SECTIYSE.fullmatch(f) and not any(p.f in ("baska", "farkli") for p in g) and (any(self._secenek_mi(p) for p in g) or f.startswith(("ver", "ded", "cikar", "gel", "oyna", "at", "koy"))):
            if not self.sorulan and not self.tutulan:
                raise Olmaz(f"“{' '.join(p.asil for p in g if p.f != 'eger')} {son.asil}” dedin ama önce rastgele bir şey tutmamı ya da sana bir şey "
                            "sormamı söylemedin (ör. “1 ile 6 arasında bir sayı tut”)")
            if f.startswith(("gel", "cikar")) and self.tutulan and not f.endswith(("m", "k")) and not any(
                    p.f in ("ben", "sen") for p in g):  # "6 gelirse": rastgele çıkan
                g = [_Soz("soz", "sen", "sen"), *g]
            return _Is("kosul", self.kosul(g, dersem=True))
        if (f in ("biterse", "kalmazsa") and any(re.match(r"hak|deneme|sans", p.f) for p in g)):
            self._tuket(g, *(p.f for p in g if re.match(r"hak|deneme|sans", p.f)))
            return _Is("hakbitti")
        m = _KOSUL_SON.match(f)
        kok = m.group("k") if m is not None else f
        if re.fullmatch(r"bilir|bulur|tutturur|tutturduy|bildiy|bilmis|tutar|bil", kok):
            self._tuket(g, "tahminimi", "tahminim", "sayiyi", "dogru", "cevabim", "cevabi", "dogruyu")
            return _Is("kosul", self.dogru_mu())
        if re.fullmatch(r"bil[ae]m[ae]z|bulamaz|tutturamaz|tutmaz|bilmez", kok):
            sayili = [p for p in g if re.match(r"hak|deneme|sans|tahmin", p.f) or _sayi(p.f) is not None]
            self._tuket([p for p in g if not any(p is s for s in sayili)], "sayiyi", "dogru", "icinde")
            n = next((v for p in sayili if isinstance(v := _sayi(p.f), int) and p.f != "bir"), None)
            return _Is("hakbitti", n) if n is not None else _Is("bilemezse")
        if re.fullmatch(r"(?:sec|gir|yaz|der|soyle|de)\w*|sey?", kok) and any(p.f in ("baska", "farkli") for p in g) and all(
                p.f in _BOS or p.f == "farkli" for p in g):
            return _Is("degilse")  # "başka bir şey dersem"
        if any(p.f == "baska" and p.tur == "soz" for p in g):  # "başka bir renk derse"
            ad = [p for p in g if p.f not in _BOS and p.tur != "ek"]
            if len(ad) == 1 and self.sorulan and self.deger(ad) == self._ben():
                return _Is("degilse")
            raise Olmaz(f"“{' '.join(p.asil for p in g)} {son.asil}” koşulunu anlayamadım")
        if _YAZINCA.match(f):
            return _Is("kosul", self.kosul(g, dersem=True))
        asil = tr_lower(son.asil)
        kisa = re.sub(r"['’]?y?s[ae](?:[mnk]|l[ae]r)?$", "", asil)
        if re.fullmatch(r"(?:sec|gir|yaz|der|soyle|cevap)\w*", kok) and g:  # "makas seçersen", "evet dersem"
            return _Is("kosul", self.kosul(g, dersem=True))
        return _Is("kosul", self.kosul([*g, _Soz("soz", kok, kisa)]))

    def kosul(self, g: list[_Soz], dersem: bool = False) -> Dugum:
        if len(g) > 2 and re.fullmatch(r"kal[iu]r|kald[iu]|ol[iu]r", g[-1].f) and re.fullmatch(
                r"az|fazla|cok|buyuk|kucuk|alt[iu]nda|ust[iu]nde", g[-2].f):
            g = g[:-1]  # "2'den az kalırsa"
        if len(g) >= 2 and re.match(r"(?:alt|ust|uzer|asagi|yukari)\w*[ae]$|asagi$|yukari$", g[-2].f) and re.fullmatch(
                r"(?:dus|in|cik|gec)(?:[aeiu]?r|t[iu]|m[iu]s)", g[-1].f):
            g = g[:-1]  # "0 veya altına düşerse", "100'ün üzerine çıkarsa"
            if not any(p.f in ("ve", "veya") for p in g[-2:-1]):
                g = [*g[:-1], _Soz("soz", *(("altinda", "altında") if g[-1].f.startswith(("alt", "asagi")) else ("ustunde", "üstünde")),
                                   g[-1].yer)]
        elif len(g) >= 2 and re.fullmatch(r"(?:gec|as)(?:[ae]r|t[iu]|m[iu]s)", g[-1].f) and any(_sayi(p.f) is not None for p in g[-3:-1]):
            g = [*g[:-1], _Soz("soz", "ustunde", "üstünde", g[-1].yer)]  # "18'i geçerse"
        hem = [i for i, p in enumerate(g) if p.f == "hem"]
        if len(hem) == 2:  # "hem çift hem 9'a bölünür"
            i, j = hem
            k = j + 1 + (j + 1 < len(g) and g[j + 1].f == "de")
            g = [*g[:i], *g[i + 1:j], _Soz("soz", "ve", "ve"), *g[k:]]
        if (bk := self._bolen_kosulu(g)) is not None:
            return bk
        if self.dolasan:
            g = [p for p in g if p.f not in ("sadece", "yalniz", "yalnizca")] or g
        en = next((i for i, p in enumerate(g[:-2]) if p.f == "en" and p.tur == "soz" and g[i + 1].f in ("az", "cok", "fazla")), None)
        if en is not None and en + 3 == len(g) and _sayi(g[-1].f) is not None:  # "yaşım en az 18"
            on = [p for p in g[:en] if p.f not in _BOS]
            kim = self._gerek(self.deger(on), " ".join(p.asil for p in g)) if on else self._ben()
            return self.kars(">=" if g[en + 1].f == "az" else "<=", kim, ("sayi", _sayi(g[-1].f)))
        f = [p.f for p in g if p.tur != "ek"]
        if len(f) >= 3 and f[-2] in ("ve", "veya") and (yon := re.match(r"(ust|uzer|fazla|yukari)|(alt|asagi|daha)", f[-1])):
            d = [p for p in g if p.tur != "ek"][:-2]
            sinir = self.deger(d[-1:]) if d and _sayi(d[-1].f) is not None else self.deger(d)  # "65 ve üstü", "yaşım 65 ve üstü"
            on = [p for p in d[:-1] if p.f not in _BOS] if d and _sayi(d[-1].f) is not None else []
            kim = self._gerek(self.deger(on), " ".join(f)) if on else self._ben()
            return self.kars(">=" if yon.group(1) else "<=", kim, self._gerek(sinir, " ".join(f)))
        if f and re.match(r"aras", f[-1]):  # "13 ile 19 arasında"
            sinirlar = [("sayi", v) for x in f if (v := _sayi(x)) is not None]
            onceki = next(i for i, p in enumerate(g) if _sayi(p.f) is not None) if len(sinirlar) == 2 else 0
            kim = self.deger(g[:onceki]) if any(p.f not in _BOS for p in g[:onceki]) else self._ben() if self.sorulan else self._sen()
            if len(sinirlar) != 2 or kim is None:
                raise Olmaz(f"“{' '.join(f)}” koşulunu anlayamadım")
            alt, ust = sorted(sinirlar, key=lambda x: x[1])
            return ("ve", self.kars(">=", kim, alt), self.kars("<=", kim, ust))
        for i, p in enumerate(g):  # "18'den büyük ve 65'ten küçük"
            if p.f in ("ve", "veya") and i and i + 1 < len(g):
                a = self._tek_kosul(g[:i], dersem)
                b = self._tek_kosul(g[i + 1:], dersem)
                return (p.f, a, b)
        return self._tek_kosul(g, dersem)

    def _tek_kosul(self, g: list[_Soz], dersem: bool = False) -> Dugum:
        yazi = " ".join(p.asil for p in g if p.tur != "ek")
        if g and g[-1].f == "bolunmez" and (bk := self._bolen_kosulu(g)) is not None:
            return bk
        if g and g[-1].f == "degil":
            return _tersi(self._tek_kosul(g[:-1], dersem))
        if g and (m := re.fullmatch(r"(\w+)m([ıiuü]yor)", tr_lower(g[-1].asil))):  # "bölünmüyor"
            olumlu = m.group(1) + m.group(2)
            return _tersi(self._tek_kosul([*g[:-1], _Soz("soz", _duz(olumlu), olumlu)], dersem))
        if g and g[-1].f == "tek" and g[-1].tur == "soz" and not (dersem and self._secenek_mi(g[-1])):  # tek sayı: çift olmayan
            return _tersi(self._tek_kosul([*g[:-1], _Soz("soz", "cift", "çift")], dersem))
        bs = [i for i, p in enumerate(g) if p.f in ("ben", "sen")]
        if len(bs) >= 4 and len(bs) % 2 == 0:  # "ben taş sen makas, ben kağıt sen taş …"
            hepsi = [self._tek_kosul(g[bs[i]:(bs[i + 2] if i + 2 < len(bs) else len(g))]) for i in range(0, len(bs), 2)]
            y = hepsi[0]
            for z in hepsi[1:]:
                y = ("veya", y, z)
            return y
        if len(bs) == 2 and g[bs[0]].f != g[bs[1]].f:  # "ben taş sen makas"
            x: Dugum | None = None
            for i, j in zip(bs, [bs[1], len(g)], strict=True):
                kim = self._ben() if g[i].f == "ben" else self._sen()
                v = self._sabit(g[i + 1:j])
                y = self.kars("==", kim, v)
                x = y if x is None else ("ve", x, y)
            assert x is not None
            return x
        kim = next((self._sen() if p.f == "sen" else self._ben() for p in reversed(g) if p.tur == "soz" and p.f in ("ben", "sen")), None)
        dolu = [p for p in g if p.f not in _BOS or p.f == "daha" or (dersem and self._secenek_mi(p))]
        dolu = [p for p in dolu if p.f != "daha"]
        if not dolu and dersem and sum(p.tur == "soz" and p.f != "eger" for p in g) == 1:  # "oyun dersem": söylenen söz budur
            soylenen = next(p for p in g if p.tur == "soz" and p.f != "eger")
            return self.kars("==", self._ben(), ("metin", tr_lower(soylenen.asil)))
        if not dolu:
            raise Olmaz(f"“{yazi}” koşulunu anlayamadım")
        son = dolu[-1].f
        if son in ("dogru", "tutuyor", "tutar") and all(re.match(r"tahmin|cevap|cevab|sonuc", p.f) for p in dolu[:-1]):
            return self.dogru_mu()
        if son in ("yanlis", "hatali") and all(re.match(r"tahmin|cevap|cevab|sonuc", p.f) for p in dolu[:-1]):
            return ("!=", *self.dogru_mu()[1:])
        if son in ("ayni", "esit", "farkli", "buyuk", "kucuk", "fazla", "az", "yuksek", "dusuk", "cok", "ustunde", "uzerinde",
                   "altinda"):
            op = {"ayni": "==", "esit": "==", "farkli": "!=", "buyuk": ">", "fazla": ">", "yuksek": ">", "cok": ">",
                  "ustunde": ">", "uzerinde": ">"}.get(son, "<")
            ile = next((i for i, p in enumerate(g) if p.f == "ile" and i), None)
            if ile is not None and op in ("==", "!="):  # "kullanıcının seçtiği renk ile senin seçtiğin renk aynı"
                iki = self.deger(g[:ile]), self.deger(g[ile + 1:-1])
                if iki[0] is not None and iki[1] is not None:
                    return self.kars(op, *iki)
            ikili = [a for a, _ in self.sorulan] or [a for a, _, _ in self.tutulan]
            if len(self.sorulan) == 1 and self.tutulan:
                ikili = [self.sorulan[0][0], self.tutulan[-1][0]]
            if op in ("==", "!=") and len(ikili) == 2 and len(dolu) == 2 and re.match(r"ikisi|sayilar|bunlar|onlar", dolu[0].f):
                return self.kars(op, ("ad", ikili[0]), ("ad", ikili[1]))
            return self._kiyas(op, dolu[:-1], g, yazi)
        if (len(dolu) >= 1 and dolu[0] is not dolu[-1]) or dolu[-1].tur in ("tirnak",) or _sayi(son) is not None:
            # "şifre 1234", "cevap evet", "cevabım “evet”"
            for i in range(len(dolu) - 1, -1, -1):
                a = self.deger(dolu[:i]) if i else (self._ben() if self.sorulan else None)
                if a is None or a[0] in ("sayi", "metin"):
                    continue
                b = dolu[i:]
                if self._turu(a) == "sayi" and b[0].tur == "soz" and self._secenek_mi(b[0]):
                    continue  # "sayı çiftse": çift bir seçenek adı da olsa burada sayının özelliği
                if len(b) == 1 and (b[0].tur == "tirnak" or _sayi(b[0].f) is not None or self._secenek_mi(b[0])
                                    or b[0].f in ("evet", "hayir")):
                    return self.kars("==", a, self._sabit(b))
        if dersem:
            return self.kars("==", kim or self._ben(), self._sabit(dolu))
        if len(dolu) == 1 and (self._secenek_mi(dolu[0]) or dolu[0].f in ("evet", "hayir")):
            return self.kars("==", kim or self._ben(), self._sabit(dolu))
        return self._islevli_kosul(dolu, yazi) or self._sozlu_kosul(dolu, yazi)

    def _sozlu_kosul(self, dolu: list[_Soz], yazi: str) -> Dugum:
        """"cevap kahve ise …, çay ise …": tırnaksız tek söz, sorduğum şeyin cevabıdır."""
        a = self.deger(dolu[:-1]) if len(dolu) > 1 else self.son_kars[0] if (
            self.son_kars is not None and self.son_kars[1][0] == "metin") else None
        if a is not None and a[0] == "ad" and a[1] in dict(self.sorulan) and self._turu(a) != "sayi" and dolu[-1].tur == "soz":
            return self.kars("==", a, self._sabit(dolu[-1:]))
        self.bilinmeyen += [p.asil for p in dolu if self.deger([p]) is None]
        raise Olmaz(f"“{yazi}” koşulunu anlayamadım")

    @staticmethod
    def _gerek(x: Dugum | None, yazi: str) -> Dugum:
        if x is None:
            raise Olmaz(f"“{yazi}” koşulunu anlayamadım")
        return x

    def _ben(self) -> Dugum:
        if not self.sorulan:
            raise Olmaz("bu koşuldan önce bir şey sormam gerekiyordu")
        return ("ad", self.sorulan[-1][0])

    def _sen(self) -> Dugum:
        if not self.tutulan:
            raise Olmaz("“sen” dediğin için önce bir şey seçmem gerekiyordu")
        return ("ad", self.tutulan[-1][0])

    def _secenek_mi(self, p: _Soz) -> bool:
        return p.tur == "soz" and any(d == kucuk(p.asil) for d in self.secenekler)

    secenekler: frozenset[str] = frozenset()

    def _sabit(self, g: list[_Soz]) -> Dugum:
        g = [p for p in g if p.tur != "ek" and (p.f not in _BOS or p.tur == "tirnak" or self._secenek_mi(p))]
        if len(g) != 1:
            raise Olmaz(f"“{' '.join(p.asil for p in g)}” sözünü tek bir cevap olarak okuyamadım; tırnak içinde yazar mısın?")
        n = _sayi(g[0].f) if g[0].tur == "soz" else None
        return ("sayi", n) if n is not None else ("metin", g[0].asil if g[0].tur == "tirnak" else tr_lower(g[0].asil))

    def _kiyas(self, op: str, dolu: list[_Soz], g: list[_Soz], yazi: str) -> Dugum:
        """"tahminim tuttuğun sayıdan büyük", "10'dan küçük", "büyük" (kimden: önceki karşılaştırma ya da tuttuğum)."""
        ek = re.compile(r".*(?:d[ae]n|t[ae]n|y?[ae]|yl[ae]|ile)$")
        if not dolu:
            if self.son_kars is not None:
                return self.kars(op, *self.son_kars)
            d = self.dogru()
            if d is None and len(self.sorulan) == 2 and op in ("==", "!="):
                return self.kars(op, ("ad", self.sorulan[0][0]), ("ad", self.sorulan[1][0]))
            if d is None:
                raise Olmaz(f"“{yazi}” neye göre? Neyle karşılaştıracağımı anlayamadım")
            return self.kars(op, self._ben(), d)
        tam = [p for p in g if any(p is d for d in dolu) or p.tur == "ek"]
        # tek değer: "10'dan (büyük)", "tuttuğun sayıdan", "tahminim"
        tek = self.deger(dolu)
        if tek is None and len(dolu) == 2 and _sayi(dolu[0].f) is not None and re.search(r"[dt][ae]n$", dolu[1].f) and (
                self.deger(dolu[1:]) is None):  # "100 liradan fazla"
            tam = tam[:1]
            tek = self.deger(dolu[:1])
            return self.kars(op, self._ben(), self._gerek(tek, yazi))
        if tek is not None and tek[0] == "ad" and tek[1] in self.degerler and not self.sorulan:
            raise Olmaz(f"“{yazi}” neye göre? Neyle karşılaştıracağımı anlayamadım")
        if tek is not None:
            son = tam[-1] if tam else dolu[-1]
            ikinci = (g[-1].f in ("ustunde", "uzerinde", "altinda") and tek[0] != "ad") or (bool(ek.match(son.f)) and (son.tur == "ek" or tek[0] != "ad" or not re.fullmatch(r"\w*[iu]?m", son.f)))
            if ikinci:
                ben = self._ben() if self.sorulan else self._sen()
                if tek == ben:
                    d = self.dogru()
                    if d is None:
                        raise Olmaz(f"“{yazi}” koşulunda neyi karşılaştıracağımı anlayamadım")
                    return self.kars(op, d, tek)
                return self.kars(op, ben, tek)
            d = self.dogru()
            if d == tek:
                return self.kars(op, tek, self._ben())
            if d is None:
                raise Olmaz(f"“{yazi}” koşulunda neyle karşılaştıracağımı anlayamadım")
            return self.kars(op, tek, d)
        for i in range(1, len(dolu)):
            a, b = self.deger(dolu[:i]), self.deger(dolu[i:])
            if a is not None and b is not None:
                return self.kars(op, a, b)
        self.bilinmeyen += [p.asil for p in dolu if self.deger([p]) is None]
        raise Olmaz(f"“{yazi}” koşulunu anlayamadım")

    def _islevli_kosul(self, dolu: list[_Soz], yazi: str) -> Dugum | None:
        """"çift", "5'e bölünüyor", "palindrom": koşulu ``cumle`` kurar."""
        ad, _ = self.sorulan[-1] if self.sorulan else (self.tutulan[-1][0], "") if self.tutulan else ("", "")
        if self.son_islev is not None and len(dolu) == 1 and dolu[0].f == self.son_islev[0]:
            return self.son_islev[1]  # "3'e bölünüyorsa …, bölünmüyorsa …"
        if not ad:
            raise Olmaz(f"“{yazi}” koşulundan önce bir şey sormam gerekiyordu")
        for i in range(len(dolu)):
            konu = self.deger(dolu[:i]) if i else ("ad", ad)
            if konu is None or konu[0] != "ad":
                continue
            soz = "".join(("'" if p.tur == "ek" else " ") + p.asil for p in dolu[i:]).strip()
            for tur in ("sayi", "metin"):
                t = self._turu(konu)
                if t and t != tur:
                    continue
                c = cumleden(f"{'sayı' if tur == 'sayi' else 'metin'} {soz} ise doğru, değilse yanlış döndüren program yaz",
                             self.programlar)
                if c.program is not None and c.program.turler == (tur,) and c.program.donus == "mantik":
                    if konu[1] in dict(self.sorulan):
                        self._tur_yap(konu[1], tur)
                    isim = re.sub(r"[^a-z0-9]+", "_", _duz(soz)).strip("_") + "_mi"
                    self.islevler[isim if not isim[0].isdigit() else f"sayi_{isim}"] = c.program
                    k: Dugum = ("fn", isim if not isim[0].isdigit() else f"sayi_{isim}", konu)
                    self.son_islev = (dolu[-1].f, k)
                    return k
        return None

    # ---- yazılacaklar
    def _duz_soz_mu(self, k: list[_Soz]) -> bool:
        """Koşulun yazdırdığı tırnaksız söz ("miyav yaz", "çok büyük yaz"). Bir değere benzeyen söz ("karesini",
        "sonuç", sorduğum şeyin adı) düz söz sayılmaz: o zaman anlamadığımı söylerim."""
        son = [p for p in k if p.tur == "soz"]
        return bool(son) and len(k) <= 4 and all(p.tur == "soz" or (p.tur == "deger" and len(k) > 1) for p in k) and not re.search(
            r"(?:s[iu]n|[iu]m|[iu]n|\w\wy)[iu]$", son[-1].f) and not any(self._DEGER_ADI.match(p.f)
            or (son[0].f not in ("yanlis", "hatali", "dogru") and any(
                _kok_ayni(p.f, kok.split()[-1]) for _, kok in self.sorulan)) for p in k)

    _DEGER_ADI: ClassVar[re.Pattern[str]] = re.compile(
        r"metin|metn|kelime|isim|harf|adi$|ismi$|toplam|fark|carpim|bolum|kare|kup|puan|skor|deneme|sonuc|ortalama|kalan|cevap|cevab|sayi|tuttug|sectig")

    def _duz_yazi(self, k: list[_Soz]) -> list[Dugum] | None:
        """Koşulsuz, tırnaksız söz ("merhaba yaz") ve ardındaki değer ("merhaba adımı yaz"). Emin olamadığımda None."""
        while k and (k[0].f in _SOZDEN_ONCE or k[0].tur == "ayrac"):
            k = k[1:]
        bilinen = {a for a, _ in self.sorulan} | set(self.degerler)
        son: list[Dugum] = []
        for i in range(1, len(k)):
            v = self.deger(k[i:])
            if v is not None and v[0] == "ad" and v[1] in bilinen:
                k, son = k[:i], [v]
                break
        if not k or k[-1].f in _YUKLEM_DEGIL or not self._duz_soz_mu(k) or (not son and _NASIL.match(k[-1].f)) or any(
                p.tur != "soz" or _sayi(p.f) is not None or _SOZ_DEGIL.match(p.f) for p in k) or len({p.f[:3] for p in k}) < len(k):
            return None  # "alt alta", "tek tek": nasıl yazılacağıdır
        soz = " ".join(p.asil for p in k)
        self.duz_yazi.append(soz)
        return [("metin", soz), *son]

    def _yazilacak(self, g: list[_Soz], de: bool, kosulda: bool = False, yaz: bool = False) -> list[Dugum]:
        kisim: list[list[_Soz]] = [[]]
        if not any(p.f not in _BOS or p.tur == "tirnak" for p in g) and self.tutulan and not de:  # "sayı tut ve söyle"
            return [("ad", self.tutulan[-1][0])]
        islem = bool(g) and any(re.fullmatch(k + _HAL, g[-1].f) for k in _ISLEM_SOZ)
        for p in g:
            if p.tur == "soz" and (p.f == "ve" or (p.f == "ile" and not islem)):
                kisim.append([])
            elif p.tur in ("tirnak", "rast", "canta"):
                kisim += [[p], []]
            else:
                kisim[-1].append(p)
        out: list[Dugum] = []
        duz = False  # tırnaksız düz söz yazıldı: ardından gelen değere başlık konmaz ("hoş geldin ve adımı yaz")
        kisim = [k for k in kisim if any(p.f not in _BOS or p.tur == "tirnak" for p in k)]
        tek = len(kisim) == 1
        for k in kisim:
            if len(k) <= 2 and re.fullmatch(r"(?:ikisi|ucu|hepsi|sayilar)\w*", k[0].f) and len(self.tutulan + self.sorulan) > 1:
                adlar = [a for a, _, _ in self.tutulan] or [a for a, _ in self.sorulan]
                out += [("ad", a) for a in adlar]
                continue
            if k[0].tur == "tirnak":
                out.append(("metin", k[0].asil))
                continue
            if k[0].tur == "rast":
                out.append(self.hazir[k[0].f])
                continue
            if k[0].tur == "canta":
                ci = self.canta.islemler[int(k[0].f[1:])]
                v = ct.degere(self, self.canta, ci)
                if not any(x[0].tur == "tirnak" for x in kisim) and not duz and ci.kip not in ("altalta", "rastgele"):
                    out.append(("metin", ct.etiket(self.canta, ci)))
                out.append(v)
                continue
            if de and tek:
                out.append(("metin", " ".join(p.asil for p in k if p.f not in ("bana", "sen"))))
                continue
            v = self.deger(k)
            if v is None:
                while yaz and not self.dolasan and len(k) > 1 and k[0].f in ("sonra", "ardindan"):
                    k = k[1:]  # "sonra bitti yaz": sıra sözü, yazılacak sözün parçası değildir
                kalan = [p for p in k if p.f not in _BOS]
                if len(kalan) <= 3 and tek and all(p.tur in ("soz", "deger") for p in kalan) and re.search(
                        r"(?:[dt][iu]|s[iu])n(?:[iu]z)?$|^(?:dogru|yanlis|evet|hayir|tebrikler|bravo|aferin|berabere|berabereyiz|gol)$"
                        r"|(?:[^aeiou]|[aeiu])[dt][iu]$", kalan[-1].f) and kalan[-1].f not in _YUKLEM_DEGIL:
                    out.append(("metin", " ".join(p.asil for p in k)))  # "kazandın yaz"
                    continue
                if kosulda and self._duz_soz_mu(k):
                    duz = True
                    out.append(("metin", " ".join(p.asil for p in k)))
                    continue
                if yaz and not self.dolasan and (soz := self._duz_yazi(k)) is not None:
                    duz = True
                    out += soz
                    continue
                self.bilinmeyen += [p.asil for p in kalan if self.deger([p]) is None] or [p.asil for p in kalan]
                raise Olmaz(f"“{' '.join(p.asil for p in k)}” ile neyi yazacağımı anlayamadım")
            yalin = self.dolasan and any(d == ("ad", self.dolasan) for d in dugumler(v))  # her satırda "Sayı:" yazmak gürültüdür
            if not any(x[0].tur == "tirnak" for x in kisim) and not duz and not yalin:
                out.append(("metin", self._etiket(v, k)))
            bolen = v[0] == "/" or (v[0] == "fn" and self._turu(v) == "sayi" and _boler_mi(self.islevler[v[1]]))
            out.append(("yuv", v) if bolen else v)
        if not out:
            raise Olmaz("ne yazacağımı anlayamadım")
        return out

    def _etiket(self, v: Dugum, k: list[_Soz]) -> str:
        if v[0] == "ad" and v[1] in self.degerler:
            y = self.degerler[v[1]].yazi
            return y[:1].replace("i", "İ").upper() + y[1:] + ":"
        if v == ("ad", "deneme"):
            return "Deneme sayısı:"
        if v == ("ad", "dogru"):
            return "Doğru sayısı:"
        if v[0] == "fn" and v[1] == "eleman_sayisi":
            return "Kaç tane:"
        if v[0] == "-" and v[2] == ("ad", "deneme"):
            return "Kalan hakkın:"
        if v == ("ad", "puan"):
            return "Puanın:"
        if v[0] == "ad" and (a := next((x for x in self.tutulan if x[0] == v[1]), None)) is not None:
            return a[2][:1].upper() + a[2][1:] + ":"
        s = " ".join(tr_lower(p.asil) for p in k if p.f not in _BOS and p.tur != "ek")
        s = re.sub(r"(?<=\bolan)[ıi]$", "", s)
        if v[0] == "ad":
            return self._sorusu(s)
        return s[:1].replace("i", "İ").upper() + re.sub(r"(?<!ola)n[ıiuü]$|(?<=m)[ıiuü]$|(?<=[aeıiuü])y[ıiuü]$", "", s[1:]) + ":"

    def _puan(self, tur: str, g: list[_Soz]) -> _Is:
        n = next((v for p in g if p.tur == "soz" and isinstance(v := _sayi(p.f), int)), 1)
        ad = [p for p in g if p.tur == "soz" and p.f not in _BOS and _sayi(p.f) is None]
        if len(ad) == 1 and not re.match(r"puan|skor|hak", ad[0].f) and re.search(r"(?:[iu]|[ae]|d[ae]n)$", ad[0].f):
            y = dg.kokler(ad[0].asil)[0]
            raise _Baslangicsiz(f"“{ad[0].asil}” dedin ama bu değerin başta kaç olduğunu söylemedin (ör. “{y} 100 olsun”)")
        self._tuket([p for p in g if p.tur != "ek" and _sayi(p.f) is None], *(p.f for p in g if re.match(r"puan|skor", p.f)))
        if not any(re.match(r"puan|skor", p.f) for p in g):
            raise Olmaz("neyi artıracağımı anlayamadım (ör. “puanımı 1 artır”)")
        return _Is("puan", n if tur == "arti" else -n)


def _boler_mi(p: Program) -> bool:
    from dal.kod.istek import _python

    return " / " in _python()[0].yaz(p.govde, p.parametreler, parcalar=p.parcalar)


def _yalin(asil: str) -> str:
    """"tahminimi" → "tahminin", "sayıyı" → "sayı", "bir kelime" → "kelime" (soru başlığı için)."""
    s = re.sub(r"(?<=[dt])([ıiuü]ğ[ıiuü])m\b", r"\1n", re.sub(r"^bir ", "", asil))
    s = re.sub(r"(?<=[ıiuü])ğ[ıiuü]$", "k", s)
    s = re.sub(r"(?<=\w[ıiuü]n)[ıiuü]$", "", re.sub(r"ng[iı]$", "nk", s))
    s = re.sub(r"m([ıiuü])$", "n", s) if re.search(r"[ıiuüaeoö]m[ıiuü]$", s) else re.sub(r"(?<=\w\w[aeıioöuü])y[ıiuü]$", "", s)
    return s


# ---------------------------------------------------------------- işlerden program

class _Kurucu:
    """İş listesini programa dizer: neler döngüden önce, neler döngüde, neler sonra."""

    def __init__(self, o: _Okuyucu, isler: list[_Is]) -> None:
        dogru = ("==", ("ad", o.sorulan[-1][0]), o.dogru()) if o.sorulan and o.tutulan else None
        self.baslangic, isler = self._baslangiclar(o, isler)
        self.o, self.isler = o, isler if o.dolasan else self._ortuk(isler, dogru, o.tutanlar)
        isler = self.isler
        self.kosullu_tekrar = self._kosullu_tekrar(isler)
        self.durma: Dugum = None  # "dur" ya da 0 yazıldı mı sınaması: o tur bir deneme sayılmaz
        self.donguler = [x.veri for x in isler if x.tur == "dongu"]

    @staticmethod
    def _baslangiclar(o: _Okuyucu, isler: list[_Is]) -> tuple[list[Dugum], list[_Is]]:
        """Değerlerin başlangıcı ("canım 100 olsun") döngünün dışındadır: başa dönünce yeniden 100 olmaz."""
        out, kalan, kosullu = {}, [], set()
        for x in isler:
            if x.tur in ("kosul", "degilse", "sonunda", "hakbitti", "bilemezse"):
                kosullu.add(x.cumle)
            if x.tur == "deger" and x.veri[1] == "=" and x.veri[0] not in out and x.cumle not in kosullu:
                out[x.veri[0]] = ("ata", x.veri[0], x.veri[2])
            else:
                kalan.append(x)
        gecen = {d[1] for x in kalan for d in dugumler(x.veri) if d[0] == "ad" and isinstance(d[1], str)} | {x.veri[0] for x in kalan if x.tur == "deger"}
        for ad, d in o.degerler.items():
            if ad in gecen and ad not in out:
                raise _Baslangicsiz(f"“{d.yazi}” başta kaç olsun, söylemedin (ör. “{d.yazi} 100 olsun”)")
        for li in o.canta.listeler:
            if li.ad in out:
                continue
            if any(y.tur == "deger" and y.veri[:2] == (li.ad, "ekle") for y in kalan):
                out[li.ad] = ("ata", li.ad, ("liste", []))  # içine konarak tanıtıldı: boş başlar, açıklamada da söylenir
            elif any(d == ("ad", li.ad) for y in kalan for d in dugumler(y.veri)) or any(y.tur == "deger" and y.veri[0] == li.ad for y in kalan):
                raise _Baslangicsiz(f"“{li.yazi}” başta ne içeriyor, söylemedin (ör. “{li.yazi} boş olsun”)")
        return list(out.values()), kalan

    @staticmethod
    def _ortuk(isler: list[_Is], dogru: Dugum | None = None, degerler: frozenset[str] = frozenset()) -> list[_Is]:
        """Söylenmeden anlaşılan tekrar: "0 yazınca bitir", "hayır dersem bitir" → o söz gelene kadar baştan;
        "parola "gizli" değilse … tekrar sor" → doğru olana kadar."""
        for i, x in enumerate(isler):  # "0 girilene kadar topla, sonra toplamı yaz"
            if x.tur == "dongu" and x.veri[0] == "soz" and i + 2 < len(isler) and isler[i + 1].tur == "topla" and (
                    isler[i + 2].tur == "yaz"):
                return [*isler[:i + 2], _Is("sonunda", cumle=x.cumle), *isler[i + 2:]]
        if any(x.tur == "dongu" for x in isler):
            return isler
        dogru_mu = dogru
        for i, x in enumerate(isler):  # "canım biterse “kaybettin”, canı biterse “kazandın” yaz ve bitir": ikisi de bitirir
            if x.fiilsiz and i and _degerli(isler[i - 1].veri, degerler) and i + 3 < len(isler) and [
                    y.tur for y in isler[i + 1:i + 4]] == ["kosul", "yaz", "bitir"] and isler[i + 3].cumle == x.cumle and _degerli(
                    isler[i + 1].veri, degerler):
                return _Kurucu._ortuk([*isler[:i], _Is(x.tur, x.veri, x.ic, x.cumle), _Is("bitir", cumle=x.cumle), *isler[i + 1:]],
                                      dogru, degerler)
        biten = any(x.tur == "bitir" and any(
            y.tur == "kosul" and y.cumle == x.cumle and _degerli(y.veri, degerler) for y in isler[:i]) for i, x in enumerate(isler))
        if biten and any(x.tur == "deger" for x in isler) and not any(x.tur == "tekrar" for x in isler):
            isler = [_Is("kosul", ("!=", *dogru_mu[1:]), cumle=x.cumle) if x.tur == "bilemezse" and dogru_mu else x for x in isler]
            bilince = any(x.tur == "bitir" and next((
                y.veri for y in reversed(isler[:i]) if y.tur in ("kosul", "degilse")), None) == dogru_mu for i, x in enumerate(isler))
            # doğru bilmek bitirmiyorsa her turda yeni sayı tutulur; yoksa aynı cevap sonsuza dek doğru olur
            basa = "basa" if dogru_mu and any(x.tur == "tut" for x in isler) and not bilince else None
            return [*isler, _Is("tekrar", basa, cumle=-1)]  # "canım 0 olursa bitir": o zamana kadar sürer
        if _Kurucu._kosullu_tekrar(isler) and any(x.tur == "tekrar" and x.veri == "basa" for x in isler):
            return isler  # "başa dön" açıkça söylendi: baştaki seçim de yenilenir
        bilince_biter = dogru is not None and any(x.tur == "bitir" and next(
            (y.veri for y in reversed(isler[:i]) if y.tur in ("kosul", "degilse") and y.cumle == x.cumle), None) == dogru
            for i, x in enumerate(isler))
        if bilince_biter:  # "bilince “tebrikler” yaz ve bitir"
            return [*(x for x in isler if x.tur != "bitir"), _Is("dongu", ("bilene",), cumle=-1), _Is("tekrar", cumle=-1)]
        if _Kurucu._kosullu_tekrar(isler):
            return isler
        if any(x.tur == "yaz" and ("ad", "deneme") in x.veri for x in isler):  # "kaç denemede bildiğimi söyle"
            return [*isler, _Is("dongu", ("bilene",), cumle=-1), _Is("tekrar", cumle=-1)]
        for i, x in enumerate(isler):
            if x.tur != "kosul" or i + 1 >= len(isler):
                continue
            k = x.veri
            if isler[i + 1].tur == "bitir" and k[0] == "==" and k[2][0] in ("sayi", "metin"):
                soz = k[2][1] if k[2][0] == "sayi" else kucuk(k[2][1])
                kalan = isler[i + 2:]
                son = [_Is("sonunda", cumle=x.cumle)] if kalan and kalan[0].tur != "sonunda" else []
                return [*isler[:i], _Is("dongu", ("soz", soz, k[1][1]), cumle=x.cumle), _Is("tekrar", cumle=x.cumle), *son, *kalan]
            j = i + 1
            while j < len(isler) and isler[j].tur in ("yaz", "puan", "deger") and isler[j].cumle == x.cumle:
                j += 1
            if j < len(isler) and isler[j].tur == "tekrar" and isler[j].cumle == x.cumle and k[0] == "!=":
                return [*isler[:j], *isler[j + 1:], _Is("dongu", ("kosul", ("==", *k[1:])), cumle=x.cumle), _Is("tekrar", cumle=x.cumle)]
        return isler

    @staticmethod
    def _kosullu_tekrar(isler: list[_Is]) -> bool:
        """"aynıysa başa dön, … yaz ve bitir": tekrarın ne zaman süreceğini "… kadar" değil, koşullar söylüyor."""
        if any(x.tur in ("dongu", "hakbitti", "bilemezse") for x in isler):
            return False
        def kosulu(i: int) -> _Is | None:
            return next((y for y in reversed(isler[:i]) if y.tur in ("kosul", "degilse") and y.cumle == isler[i].cumle), None)
        tekrar = [kosulu(i) for i, x in enumerate(isler) if x.tur == "tekrar"]
        bitir = any(x.tur == "bitir" and kosulu(i) is not None for i, x in enumerate(isler))
        if not bitir and len([t for t in tekrar if t]) == 1 and next(t for t in tekrar if t).veri and next(
                t for t in tekrar if t).veri[0] == "!=" and not any(x.veri == "basa" for x in isler if x.tur == "tekrar"):
            return False  # "parola "gizli" değilse tekrar sor": doğru olana kadar
        return any(tekrar) or (bool(tekrar) and bitir)

    def _tekrarli(self, isler: list[_Is]) -> list[Dugum]:
        """Koşullarda "başa dön" / "tekrar sor" ve "bitir" geçen program: baştan sona yürür, "başa dön" denen yerden döner."""
        if self.o.sonra_basa and not any(x.tur == "bitir" for y in isler for x in [y, *y.ic]):
            raise Olmaz("“sonra başa dön” yalnızca son durumda mı, her durumda mı? Her durumdaysa ne zaman biteceğini de söyle "
                        "(ör. “"'dur'"” yazana kadar)")
        basa = any(x.tur == "tekrar" and x.veri == "basa" for y in isler for x in [y, *y.ic])
        ilk = next(i for i, x in enumerate(isler) if x.tur in ("kosul", "degilse"))
        bas = 0 if basa else next((i for i in range(ilk, -1, -1) if isler[i].tur == "sor"), 0)
        sonra = [x for x in isler if x.tur == "sonra"]
        blok = self._blok([x for x in isler[bas:] if x.tur != "sonra"])
        son = blok[-1]
        if self.o.tutanlar and any(x.tur == "deger" for y in isler for x in [y, *y.ic]):
            return self._sayaclar([*self._blok(isler[:bas]), ("dongu", self._deger_bitisi(blok)), *self._blok(sonra)])
        if son[0] == "eger" and son[2] is None:
            dallar = [b for _, b in son[1]]
            if any(b and b[-1] == ("dur",) for b in dallar) or self.o.secenekler:
                # söylenmemiş durum (listede olmayan bir söz): bitirmek yerine baştan sorulur
                son = ("eger", [(k, b if b and b[-1][0] in ("dur", "tekrar") else [*b, ("dur",)]) for k, b in son[1]], None)
                blok = [*blok[:-1], son]
            else:
                blok.append(("dur",))
        elif son[0] not in ("dur", "tekrar") and not (son[0] == "eger" and all(
                b and b[-1][0] in ("dur", "tekrar") for b in [*(b for _, b in son[1]), son[2]])):
            blok.append(("dur",))
        return self._sayaclar([*self._blok(isler[:bas]), ("dongu", blok), *self._blok(sonra)])

    def _deger_bitisi(self, blok: list[Dugum]) -> list[Dugum]:
        """Değer değişen döngü, söylenen bitişe kadar sürer. "canımı azalt ve başa dön" denmişse "canım 0 olursa bitir"e
        hiç sıra gelmez; o yüzden bitiş, turun başında bakılır."""
        if blok[-1] == ("tekrar",):
            blok = blok[:-1]
        if not any(d == ("tekrar",) for d in dugumler(blok)):
            return blok
        bitis = [d for d in blok if d[0] == "eger" and d[2] is None and all(
            _degerli(k, self.o.tutanlar, yalniz=True) and b and b[-1] == ("dur",) for k, b in d[1])]
        return [*bitis, *(d for d in blok if not any(d is b for b in bitis))]

    @staticmethod
    def _bitirsiz(blok: list[Dugum]) -> list[Dugum]:
        """Tekrar yoksa, sondaki "… yaz ve bitir" zaten programın sonudur."""
        if blok and blok[-1] == ("dur",):
            blok = blok[:-1]
        if blok and blok[-1][0] == "eger":
            _, kollar, degilse = blok[-1]
            kes = [(k, b[:-1] if b and b[-1] == ("dur",) else b) for k, b in kollar]
            blok = [*blok[:-1], ("eger", kes, degilse[:-1] if degilse and degilse[-1] == ("dur",) else degilse)]
        if any(d == ("dur",) for d in dugumler(blok)):
            raise Olmaz("“bitir” dedikten sonra da yapılacak iş var; neyin bittiğini anlayamadım")
        return blok

    def kur(self) -> list[Dugum]:
        return sn.indir([*self.baslangic, *self._kur()], self.o._ad)

    def _kur(self) -> list[Dugum]:
        o = self.o
        isler = self._bagla(self.isler)
        if o.dolasan:
            return self._aralikta(isler)
        if self.kosullu_tekrar:
            return self._tekrarli(isler)
        hak = next((d[1] for d in self.donguler if d[0] == "hak"), None)
        hakbitti = [x for x in isler if x.tur == "hakbitti"]
        hak = hak or next((x.veri for x in hakbitti if x.veri), None)
        kez = next((d[1] for d in self.donguler if d[0] == "kez"), None)
        bitis = next((d for d in self.donguler if d[0] in ("bilene", "soz", "kosul")), None)
        if sum(d[0] in ("bilene", "soz", "kosul") for d in self.donguler) > 1 or (kez and hak):
            raise Olmaz("birden çok “… kadar” ya da tekrar sözü var; hangisinin geçerli olduğunu anlayamadım")
        if not (hak or kez or bitis):
            if hakbitti:
                raise Olmaz("kaç hakkın olduğunu söylemedin (ör. “5 hakkım olsun”)")
            return self._bitirsiz(self._blok([x for x in isler if x.tur != "tekrar"]))
        yer = next((i for i, x in enumerate(isler) if x.tur == "dongu" and x.veri[0] in ("bilene", "soz", "kosul", "kez")), None)
        hepsi = [x for x in isler if x.tur not in ("dongu", "tekrar", "hakbitti")]
        bas = self._baslangic(isler, yer, hepsi, bitis, kez)
        once, kalan = hepsi[:bas], hepsi[bas:]
        kapali = yer is not None and any(x.tur == "tekrar" for x in isler[yer:yer + 2]) and any(
            y in kalan for y in isler[:yer])
        ic, sonra = self._sonrasi(kalan, isler, yer, kapali)
        if kez and yer is not None and not any(x.tur in ("tekrar", "topla") for x in isler):
            # "2 kere “tık” yaz. “Bitti” yaz.": cümlesinde yeni bir şey sorulmuyorsa yalnız o cümle tekrarlanır
            c = isler[yer].cumle
            kendi = [x for x in ic if x.cumle == c]
            if kendi and ic[:len(kendi)] == kendi and not any(y.tur in ("sor", "tut") for x in kendi for y in [x, *x.ic]):
                ic, sonra = kendi, [*ic[len(kendi):], *sonra]
        if not ic:
            raise Olmaz("neyi tekrarlayacağımı anlayamadım")
        biter = hak is not None or (bitis is not None and bitis[0] == "bilene")
        esit = next((y.veri for x in isler for y in [x.veri if x.tur == "sonra" else x]
                     if y.tur == "kosul" and y.veri[0] == "=="), None)
        dogru = (o.dogru_mu() if o.dogru() is not None or esit is None else esit) if biter else None
        if bitis is not None and bitis[0] == "kosul":
            dogru = bitis[1]
        if bitis is not None and bitis[0] == "soz":
            ic = self._durdur(ic, *bitis[1:])
        ic = self._biriktir(ic, sonra)
        blok = self._blok(ic)
        if dogru is not None:
            blok = self._bitir(blok, dogru)
        son = self._blok(sonra)
        if hak or kez:
            n = hak or kez
            bitince = [d for x in hakbitti for d in self._blok(x.ic)] or None
            sayac = "deneme" if self._gecer("deneme", blok, son, bitince) else "tur"
            d: Dugum = ("kez", n, sayac, blok, bitince)
            o.adimlar.append(f"en çok {n} kez" if hak else f"{n} kez tekrarla")
            return self._sayaclar([*self._blok(once), d, *son], dongu=True)
        if hakbitti:
            raise Olmaz("kaç hakkın olduğunu söylemedin (ör. “5 hakkım olsun”)")
        return self._sayaclar([*self._blok(once), ("dongu", blok), *son])

    def _aralikta(self, isler: list[_Is]) -> list[Dugum]:
        """Aralığı dolaşan program: hangi işler her sayıda, hangileri bitince yapılır."""
        o = self.o
        if any(x.tur in ("dongu", "tekrar", "hakbitti") for x in isler):
            raise Olmaz("hem bir sayı aralığını dolaşmamı hem başka bir tekrarı istedin; şimdilik ikisini bir programda birleştiremiyorum")
        yer = next(i for i, x in enumerate(isler) if x.tur == "aralik")
        ad, bas, son, adim, yalin, her = isler[yer].veri
        kalan = [x for x in isler[yer + 1:] if x.tur != "sonra"]
        sonra = [x for x in isler[yer + 1:] if x.tur == "sonra"]
        adlar = {ad}

        def ilgili(x: _Is) -> bool:  # bu iş, sırası gelen sayıya bakıyor mu?
            return x.zaman == "her" or x.tur in ("biriktir", "atla") or (her and x.cumle == isler[yer].cumle) or any(
                d[0] == "ad" and d[1] in adlar for d in dugumler(x.veri)) or any(ilgili(y) for y in x.ic)
        ic: list[_Is] = []
        for i, x in enumerate(kalan):
            if ilgili(x) or (x.tur == "degilse" and len(ic) == i and ic) or (x.ve and ic and len(ic) == i and yalin):
                ic = kalan[:i + 1]
                adlar |= {y.veri[0] if y.tur == "sor" else y.veri[1] for y in ic if y.tur in ("sor", "tut")}
        disari = kalan[len(ic):]
        if not ic and disari and disari[0].zaman != "sonra":
            raise Olmaz("bu işi her sayıda mı yapayım, bitince mi? (ör. “her seferinde \"…\" yaz” ya da “bitince \"…\" yaz”)")
        blok = self._blok(self._biriktir(self._istisnalar(ic), [*disari, *sonra]))
        if ad in o.liste_adi and not any(x.tur == "biriktir" for y in ic for x in [y, *y.ic]):
            blok = [("ekle", o.liste_adi[ad], ("ad", ad)), *blok]
        if not any(d[0] in ("yaz", "ata", "ekle", "sor") for d in dugumler(blok)):  # yalnız "say", "say, 13'ü atla"
            blok = [*blok, ("yaz", [("ad", ad)])]
        return self._sayaclar([*self._bitirsiz(self._blok(isler[:yer])), ("aralik", ad, bas, son, adim, blok),
                               *self._bitirsiz(self._blok([*disari, *sonra]))])

    @staticmethod
    def _istisnalar(ic: list[_Is]) -> list[_Is]:
        """"sayıları yaz ama 3'e bölünenlerde “Fizz” yaz": istisna tutunca baştaki yazılmaz, onun yerine geçer."""
        ilk = next((i for i, x in enumerate(ic) if x.zaman == "istisna"), None)
        if not ilk or any(x.tur == "degilse" for x in ic[ilk:]):
            return ic
        son = max(i for i, x in enumerate(ic) if x.zaman == "istisna")
        bas = next((i for i in range(ilk - 1, -1, -1) if ic[i].tur != "yaz"), -1) + 1
        if bas == ilk or any(x.tur != "kosul" for x in ic[ilk:son + 1]):
            raise Olmaz("neyin yerine ne yazacağımı anlayamadım")
        return [*ic[:bas], *ic[ilk:son + 1], _Is("degilse", None, ic[bas:ilk], ic[son].cumle), *ic[son + 1:]]

    @staticmethod
    def _ozelden(kollar: list[Any]) -> list[Any]:
        """"3'e bölünürse …, 5'e bölünürse …, ikisine de bölünürse …": özel durum genelden önce sınanır, yoksa ona hiç
        sıra gelmez."""
        out: list[Any] = []
        for k, b in kollar:
            yer = next((i for i, (x, _) in enumerate(out) if _parcalari(x) < _parcalari(k)), len(out))
            out.insert(yer, (k, b))
        return out

    def _bagla(self, isler: list[_Is]) -> list[_Is]:
        """Koşullu işleri koşullarına bağlar: aynı cümledeki işler (virgülle de sürse) koşulun içindedir."""
        out: list[_Is] = []
        acik: _Is | None = None
        dis: _Is | None = None  # şansın içinde kaldığı koşul: "avlan dersem yüzde 50 ihtimalle …"
        sonunda = False
        for i, x in enumerate(isler):
            if x.tur == "bilemezse":
                hakli = any(d[0] == "hak" for d in self.donguler)
                x = _Is("hakbitti", None, cumle=x.cumle) if hakli else _Is("kosul", ("!=", *self.o.dogru_mu()[1:]), cumle=x.cumle)
            if x.tur == "sonunda":
                sonunda, acik = True, None
                continue
            if x.tur in ("kosul", "degilse", "hakbitti"):
                y = _Is(x.tur, x.veri, [], x.cumle, zaman=x.zaman)
                if self._sansa_ait(x, dis, isler[i + 1:]):
                    assert dis is not None
                    dis.ic.append(y)
                    acik = y
                    continue
                dis = None if x.tur == "kosul" and (sn.sansli(x.veri) or ct.listeli(x.veri)) else y
                acik, sonunda = y, sonunda
                out.append(_Is("sonra", y) if sonunda else y)
                continue
            if dis is not None and acik is not dis and dis.cumle == x.cumle and self._ortak_mi(x, dis.ic):
                acik = dis
            elif self._ortak_mi(x, out) or (i + 1 < len(isler) and x.tur == "deger" and not x.ve and self._ortak_mi(isler[i + 1], out, x.veri[0])):
                acik = None  # "iyi dersem moralimi artır kötü dersem azalt moralimi yaz": yazmak iki durumun da ardındandır
            if acik is not None and x.cumle == acik.cumle and (
                    x.tur in ("yaz", "puan", "deger", "bitir", "topla", "atla", "biriktir") or (x.tur == "tekrar" and self.kosullu_tekrar)):
                if not (x.tur == "tekrar" and acik.ic and acik.ic[-1].tur == "tekrar"):  # "başa dön ve soruyu tekrar sor"
                    acik.ic.append(x)
                continue
            if acik is not None and x.tur in ("sor", "tut") and (
                    not acik.ic or (acik.ic[-1].tur in ("sor", "tut") and x.cumle == acik.cumle)):
                acik.ic.append(x)
                continue
            if x.tur in ("dongu", "tekrar") and acik is not None and not acik.ic:
                out.append(x)
                continue
            acik = None
            out.append(_Is("sonra", x) if sonunda and x.tur not in ("dongu", "tekrar") else x)
        for y in out:
            z = y.veri if y.tur == "sonra" else y
            if z.tur in ("kosul", "degilse", "hakbitti") and not z.ic:
                raise Olmaz("bir koşulda ne yapacağımı söylemedin (ör. “büyükse \"daha küçük\" de”)")
        return out

    @staticmethod
    def _sansa_ait(x: _Is, dis: _Is | None, sonra: list[_Is]) -> bool:
        """Bu ihtimal (ya da "değilse"si) bir koşulun içinde mi? "avlan dersem yüzde 40 ihtimalle …, değilse …"."""
        if dis is None:
            return False
        if x.tur == "kosul" and sn.sansli(x.veri):
            return x.cumle == dis.cumle
        if x.tur == "kosul" and ct.listeli(x.veri):  # "iç dersem çantamda iksir varsa …, yoksa …"
            return x.cumle == dis.cumle and (not dis.ic or dis.ic[-1].tur in ("kosul", "degilse") or dis.veri is None or dis.veri[0] == "==")
        if x.tur != "degilse" or not dis.ic or dis.ic[-1].tur != "kosul":
            return False
        if ct.listeli(dis.ic[-1].veri):
            if x.cumle != dis.cumle:
                raise Olmaz("“değilse” dediğin, listede o olmayınca mı, yoksa ondan önceki koşul olmayınca mı? Listeyse aynı cümlede, "
                            "virgülle söyle")
            return True
        if not sn.sansli(dis.ic[-1].veri):
            return False
        paylar = [sn.pay(y.veri) for y in dis.ic if y.tur == "kosul" and sn.sansli(y.veri)]
        if sum(paylar) >= 1:
            return False  # paylar tamam: "değilse" dıştaki koşulundur
        if x.cumle != dis.cumle:
            raise Olmaz("“değilse” dediğin ihtimal tutmayınca mı, yoksa ondan önceki koşul olmayınca mı? İhtimalse aynı cümlede, "
                        "virgülle söyle")
        return True

    def _ortak_mi(self, x: _Is, out: list[_Is], ayrica: str = "") -> bool:
        """Her dalı aynı değeri değiştiren koşulların ardından o değeri yazmak son dala değil hepsine aittir ("ve" ile
        bağlanmadıysa). ``ayrica``: aradaki, dalların değiştirmediği ve birlikte yazılan değer ("günü 1 artır günü ve paramı yaz")."""
        dallar = [y for y in out[-2:] if y.tur in ("kosul", "degilse")]
        if x.tur != "yaz" or x.ve or len(dallar) < 2:
            return False
        adlar = {d[1] for d in x.veri if d[0] == "ad" and d[1] in self.o.tutanlar} | {
            d[1][1] for d in x.veri if d[0] in ("birles", "altalta", "boy", "kac")}
        if ayrica and (ayrica not in adlar or any(z.tur == "deger" and z.veri[0] == ayrica for y in dallar for z in y.ic)):
            return False
        return bool(adlar) and all(len(y.ic) == 1 and y.ic[0].tur == "deger" and y.ic[0].veri[0] in adlar for y in dallar)

    def _baslangic(self, isler: list[_Is], yer: int | None, hepsi: list[_Is], bitis: Any, kez: int | None) -> int:
        """Döngü nereden başlar: neyi tekrarlayacağı ondan sonra söylendiyse oradan; sonda söylendiyse ilk sorudan
        ("5 kere tekrarla", "dur diyene kadar" için baştan; tahmin edilen şey her turda yeniden tutulmaz)."""
        ilk_soru = next((i for i, x in enumerate(hepsi) if x.tur == "sor"), None)
        sorusuz = kez is None and ilk_soru is not None and yer is not None and not any(
            x.tur == "sor" for x in isler[yer:])  # "sayı iste, 0 girilene kadar topla": tekrarlanan, sorudur
        if yer is not None and not sorusuz and not any(x.tur == "tekrar" for x in isler[yer + 1:yer + 2]):
            onceki = [x for x in isler[:yer] if x in hepsi]
            return len(onceki)
        tuttugu_soruldu = any(
            x[0] in ("<", ">") and any(s[0] == "ad" and s[1] in {t[0] for t in self.o.tutulan} for s in x[1:])
            for y in hepsi if y.tur == "kosul" for x in dugumler(y.veri))
        if (kez or (bitis is not None and bitis[0] == "soz")) and not tuttugu_soruldu:
            return 0
        if ilk_soru is None:
            return 0
        if (bitis is not None and bitis[0] in ("bilene", "kosul")) or tuttugu_soruldu or kez is None:
            konu = self.o.sorulan[-1][0]
            return next((i for i, x in enumerate(hepsi) if x.tur == "sor" and x.veri[0] == konu), ilk_soru)
        return ilk_soru

    def _sonrasi(self, kalan: list[_Is], isler: list[_Is], yer: int | None, kapali: bool) -> tuple[list[_Is], list[_Is]]:
        ic, sonra = [], []
        for x in kalan:
            if x.tur == "sonra":
                sonra.append(x.veri)
            elif kapali and yer is not None and x in isler[yer:] and x.tur in ("yaz", "puan", "deger"):
                sonra.append(x)  # "Bilene kadar sürsün. Kaç denemede bildiğimi söyle."
            elif x.tur == "yaz" and self._bilince_mi(x):
                ic.append(_Is("kosul", self.o.dogru_mu(), [x]))
            else:
                ic.append(x)
        return ic, sonra

    def _bilince_mi(self, x: _Is) -> bool:
        return ("ad", "deneme") in x.veri and any(d[0] in ("bilene", "hak") for d in self.donguler)

    def _durdur(self, ic: list[_Is], soz: Any, hangi: str = "") -> list[_Is]:
        """"dur" ya da 0 yazılınca biter: ilk sorunun hemen ardından bakılır; soru yoksa turun sonunda sorulur."""
        i = next((i for i, x in enumerate(ic) if x.tur == "sor" and hangi in ("", x.veri[0])), None)
        if i is None:
            ad = self.o._ad("devam")
            self.o.turler[ad] = "metin"
            soru = _Is("sor", (ad, [("metin", f"Devam için Enter'a bas, bitirmek için “{soz}” yaz:")]))
            return [*ic, soru, _Is("ham", ("eger", [(("==", ("ad", ad), ("metin", str(soz))), [("dur",)])], None))]
        ad = ic[i].veri[0]
        self.o.adimlar.append(f"“{soz}” yazılınca bitir")
        if isinstance(soz, str) and self.o.turler.get(ad, "").endswith("sayi"):
            soru = _Is("sor", (*ic[i].veri[:2], soz))
            return [*ic[:i], soru, _Is("ham", ("eger", [(("yok", ("ad", ad)), [("dur",)])], None)), *ic[i + 1:]]
        self.durma = kosul = self.o.kars("==", ("ad", ad), ("metin" if isinstance(soz, str) else "sayi", soz))
        return [*ic[:i + 1], _Is("ham", ("eger", [(kosul, [("dur",)])], None)), *ic[i + 1:]]

    def _biriktir(self, ic: list[_Is], sonra: list[_Is]) -> list[_Is]:
        """Döngüden sonra girilenlerin hepsi kullanılıyorsa ("sonunda toplamını söyle") bir listede biriktirilir."""
        o = self.o
        out = [x for x in ic if x.tur != "topla"]
        for ad, liste in o.liste_adi.items():
            i = next((i for i, x in enumerate(out) if x.tur == "sor" and x.veri[0] == ad), None)
            if i is None:
                continue
            while i + 1 < len(out) and out[i + 1].tur == "ham":
                i += 1
            out.insert(i + 1, _Is("ham", ("ekle", liste, ("ad", ad))))
        return out

    def _bitir(self, blok: list[Dugum], dogru: Dugum) -> list[Dugum]:
        """Doğru olunca döngüden çıkış: doğruyu zaten soran bir koşul varsa onun içine, yoksa ilk koşul olarak."""
        for i, d in enumerate(blok):
            if d[0] != "eger":
                continue
            for j, (k, b) in enumerate(d[1]):
                if k == dogru:
                    kollar = [*d[1][:j], (k, b if ("dur",) in b else [*b, ("dur",)]), *d[1][j + 1:]]
                    return [*blok[:i], ("eger", kollar, d[2]), *blok[i + 1:]]
        if _degerli(dogru, self.o.tutanlar):  # değer tur içinde değişir: bitişe turun sonunda bakılır
            return [*blok, ("eger", [(dogru, [("dur",)])], None)]
        soru = max((i for i, d in enumerate(blok) if d[0] == "sor"), default=-1)
        sonraki = blok[soru + 1] if soru + 1 < len(blok) else None
        if sonraki is not None and sonraki[0] == "eger" and all(_kiyas_mi(k, dogru) for k, _ in sonraki[1]):
            return [*blok[:soru + 1], ("eger", [(dogru, [("dur",)]), *sonraki[1]], sonraki[2]), *blok[soru + 2:]]
        return [*blok[:soru + 1], ("eger", [(dogru, [("dur",)])], None), *blok[soru + 1:]]

    def _blok(self, isler: list[_Is]) -> list[Dugum]:
        out: list[Dugum] = []
        acik: list[Any] | None = None  # [kollar, değilse, cümle]
        for x in isler:
            if x.tur == "sonra":
                x = x.veri
            if x.tur == "kosul":
                b = self._blok(x.ic)
                if acik is not None and (sn.sansli(x.veri) or sn.sansli(acik[0][-1][0])):
                    paylar = [sn.pay(k) for k, _ in acik[0] if sn.sansli(k)]
                    if sn.sansli(x.veri) and paylar and acik[1] is None and sum(paylar) < 1 and (
                            x.cumle == acik[2] or self._yuzu_bulur(sum(paylar), isler, x)):
                        acik[0].append((x.veri, b))
                    else:
                        acik = [[(x.veri, b)], None, x.cumle]
                        out.append(acik)
                    continue
                if acik is not None and any(k == x.veri for k, _ in acik[0]):
                    raise Olmaz("aynı koşulu iki kez okudum; birini yanlış anlamış olmalıyım")
                if acik is not None and acik[1] is None and self._ayni_konu(acik, x) and self._ayni_zincir(acik, x, isler):
                    acik[0].append((x.veri, b))
                    acik[2] = x.cumle
                else:
                    acik = [[(x.veri, b)], None, x.cumle]
                    out.append(acik)
                continue
            if x.tur == "degilse":
                if acik is None or acik[1] is not None:
                    raise Olmaz("“değilse” sözünün hangi koşula ait olduğunu anlayamadım")
                acik[1] = self._blok(x.ic)
                continue
            acik = None
            out += self._tek(x)
        return [("eger", self._ozelden(d[0]) if self.o.dolasan else d[0], d[1]) if isinstance(d, list) else d for d in out]

    @staticmethod
    def _yuzu_bulur(toplam: Any, isler: list[_Is], x: _Is) -> bool:
        """"Yüzde 50 ihtimalle A yaz. Yüzde 50 ihtimalle B yaz.": art arda gelen paylar tam 100 ediyorsa tek çekiliştir."""
        i = next(i for i, y in enumerate(isler) if y is x)
        for y in isler[i:]:
            if y.tur != "kosul" or not sn.sansli(y.veri):
                break
            toplam += sn.pay(y.veri)
            if toplam >= 1:
                return bool(toplam == 1)
        return False

    def _ayni_konu(self, acik: list[Any], x: _Is) -> bool:
        """"yanlışsa canımı azalt, canım 0 olursa bitir": ikinci koşul birincinin "yoksa"sı değildir, ayrıca bakılır."""
        def konu(k: Dugum) -> set[str]:
            return {d[1] for d in dugumler(k) if d[0] == "ad" and d[1] in self.o.tutanlar}
        if konu(x.veri) and any(y.tur == "bitir" for y in x.ic) and any(not b or b[-1] != ("dur",) for _, b in acik[0]):
            return False  # "2'den az kalırsa “azaldı”, biterse “bitti” yaz ve bitir": ilki tutunca ikincisi atlanmaz
        return all(konu(k) == konu(x.veri) for k, _ in acik[0])

    @staticmethod
    def _ayni_zincir(acik: list[Any], x: _Is, isler: list[_Is]) -> bool:
        """"90'dan büyükse …, 70'ten büyükse …, değilse …" tek bir seçimdir; ayrı konulu iki koşul ayrı sorulur."""
        # "3'e bölünenlerde …, 5'e bölünenlerde …": 15 ikisine de girer
        ayri = all(_bolunme_mi(k) for k in [x.veri, *(k for k, _ in acik[0])])
        ayri = ayri or (ct.listeli(x.veri) and all(ct.listeli(k) and ct.ayrik(k, x.veri) for k, _ in acik[0]))
        if ct.listeli(x.veri) and any(ct.listeli(k) and not ct.ayrik(k, x.veri) for k, _ in acik[0]):
            return True
        if (x.cumle == acik[2] and not ayri) or (x.zaman == "istisna" and acik[0]):
            return True
        if any(_parcalari(k) < _parcalari(x.veri) for k, _ in acik[0]):
            return True  # "3'e bölünürse …. 5'e bölünürse …. İkisine de bölünürse …"
        i = next(i for i, y in enumerate(isler) if y is x)
        for y in isler[i + 1:]:
            if y.tur == "degilse":
                return True
            if y.tur != "kosul":
                break
            if any(_parcalari(k) < _parcalari(y.veri) for k, _ in acik[0]):
                return True
        return all(_kiyas_mi(k, x.veri) for k, _ in acik[0])

    def _tek(self, x: _Is) -> list[Dugum]:
        if x.tur == "tut":
            return [x.veri]
        if x.tur == "sor":
            ad, soru = x.veri[:2]
            t = self.o.turler.get(ad, "metin").lstrip("?")
            return [("sor", ad, soru, t, x.veri[2] if len(x.veri) > 2 else None)]
        if x.tur == "yaz":
            alt = next((d for d in x.veri if d[0] == "altalta"), None)
            if alt is not None:
                if len(x.veri) > 1:
                    raise Olmaz("alt alta yazacaklarımı başka bir sözle birlikte yazamam; ayrı bir cümlede söyle")
                esya = self.o._ad("esya")
                return [("gez", esya, alt[1][1], [("yaz", [("ad", esya)])])]
            hazir = [d for d in x.veri if d[0] in ("sec", "rastgele", "listeden")]
            if hazir:
                return [*hazir, ("yaz", [("ad", d[1]) if d[0] in ("sec", "rastgele", "listeden") else d for d in x.veri])]
            for d in dugumler(x.veri):  # hiç sayı girilmediyse ortalama, en büyük… yoktur
                if not any(y[0] == "kez" for y in self.donguler) and d[0] == "fn" and d[2][0] == "ad" and d[2][1] in {*self.o.liste_adi.values(), *(x.ad for x in self.o.canta.listeler)} and \
                        not calistir(self.o.islevler[d[1]], ([],))[0]:
                    return [("eger", [(d[2], [("yaz", x.veri)])], None)]
            return [("yaz", x.veri)]
        if x.tur == "puan":
            return [("ata", "puan", ("+" if x.veri > 0 else "-", ("ad", "puan"), ("sayi", abs(x.veri))))]
        if x.tur == "deger":
            ad, op, v = x.veri[:3]
            if op in ("ekle", "cikar"):
                return [*x.veri[3:], (op, ad, v)]
            if op == "bosalt":
                return [("ata", ad, ("liste", []))]
            return [*x.veri[3:], ("ata", ad, v if op == "=" else (op, ("ad", ad), v))]
        if x.tur == "bitir":
            return [("dur",)]
        if x.tur == "atla":
            return [("tekrar",)]
        if x.tur == "biriktir":
            return [("ekle", x.veri, ("ad", self.o.dolasan))]
        if x.tur == "ham":
            return [x.veri]
        if x.tur == "tekrar" and self.kosullu_tekrar:
            return [("tekrar",)]
        if x.tur in ("topla", "tekrar"):
            return []
        raise Olmaz("bu işi programa yerleştiremedim")

    @staticmethod
    def _gecer(ad: str, *bloklar: Any) -> bool:
        return any(d == ("ad", ad) for b in bloklar if b for d in dugumler(b))

    def _sayaclar(self, govde: list[Dugum], dongu: bool = False) -> list[Dugum]:
        """Kullanılan sayaçlar: deneme (her turda), doğru (doğru cevapta), puan."""
        o = self.o
        bas: list[Dugum] = [("ata", liste, ("liste", [])) for liste in o.liste_adi.values()]
        if self._gecer("deneme", govde) and not dongu:
            bas.append(("ata", "deneme", ("sayi", 0)))
            govde = [("dongu", _soruya_ekle(d[1], ("ata", "deneme", ("+", ("ad", "deneme"), ("sayi", 1))), self.durma))
                     if d[0] == "dongu" else d for d in govde]
        if self._gecer("dogru", govde):
            bas.append(("ata", "dogru", ("sayi", 0)))
            govde = [_dogru_say(d, o.dogru_mu()) for d in govde]
        if self._gecer("puan", govde) and "puan" not in o.degerler:
            bas.append(("ata", "puan", ("sayi", 0)))
        return [*bas, *govde]


def _tersi(k: Dugum) -> Dugum:
    ters = {"==": "!=", "!=": "==", "<": ">=", ">": "<=", "<=": ">", ">=": "<"}
    return (ters[k[0]], *k[1:]) if k[0] in ters else ("degil", k)


def _degerli(k: Dugum, degerler: frozenset[str], yalniz: bool = False) -> bool:
    """Koşul adlandırılmış bir değere mi bakıyor? ``yalniz``: başka hiçbir şeye bakmıyor."""
    adlar = [d[1] for d in dugumler(k) if d[0] == "ad"]
    return bool(adlar) and (all if yalniz else any)(a in degerler for a in adlar)


def _bolunme_mi(k: Dugum) -> bool:
    return bool(k[0] == "fn" and re.search(r"\d_\w+_(?:bolunur|kati)_mi$", k[1]))


def _parcalari(k: Dugum) -> frozenset[str]:
    """Koşulun "ve" ile bağlı parçaları."""
    if k[0] == "ve":
        return _parcalari(k[1]) | _parcalari(k[2])
    m = re.match(r"(?:sayi_)?(\d+)_", k[1]) if _bolunme_mi(k) else None
    return frozenset((f"{m.group(1)}: {k[2]!r}" if m else repr(k),))  # "3'e bölünür" ile "3'ün katı" aynı şeydir


def _kiyas_mi(a: Dugum, b: Dugum) -> bool:
    """İkisi de aynı iki şeyi mi karşılaştırıyor (yalnızca işareti farklı)?"""
    if a[0] in ("ve",) or b[0] in ("ve",):
        return bool(a[0] == b[0])
    return (a[0] in ("==", "!=", "<", ">") and b[0] in ("==", "!=", "<", ">")
            and (a[1:] == b[1:] or a[1:] == b[1:][::-1] or (a[0] == b[0] == "==" and a[1] == b[1])))


def _soruya_ekle(blok: list[Dugum], d: Dugum, durma: Dugum) -> list[Dugum]:
    """Turun son sorusunun ardına (varsa bitirme sınamasından sonra) bir adım ekler."""
    i = max((i for i, x in enumerate(blok) if x[0] == "sor"), default=-1)
    if i + 1 < len(blok) and blok[i + 1][0] == "eger" and (blok[i + 1][1][0][0] == durma or blok[i + 1][1][0][0][0] == "yok"):
        i += 1
    return [*blok[:i + 1], d, *blok[i + 1:]]


def _dogru_say(d: Dugum, dogru: Dugum) -> Dugum:
    """Doğru cevabı soran koşulun içine "doğru sayısını 1 artır" ekler; öyle bir koşul yoksa döngüye yenisini koyar."""
    say = ("ata", "dogru", ("+", ("ad", "dogru"), ("sayi", 1)))
    if d[0] not in ("dongu", "kez"):
        return d
    yer = 1 if d[0] == "dongu" else 3
    blok, oldu = [], False
    for x in d[yer]:
        if x[0] == "eger" and not oldu and any(k == dogru for k, _ in x[1]):
            x, oldu = ("eger", [(k, [say, *b] if k == dogru else b) for k, b in x[1]], x[2]), True
        blok.append(x)
    if not oldu:
        i = max((i for i, x in enumerate(blok) if x[0] == "sor"), default=-1)
        blok.insert(i + 1, ("eger", [(dogru, [say])], None))
    return (*d[:yer], blok, *d[yer + 1:])


# ---------------------------------------------------------------- dışarıya açılanlar

def baslik(metin: str) -> tuple[str, str]:
    """"sayı tahmin oyunu yap: …" → ("sayı tahmin oyunu", "…")."""
    f = _duz(metin)
    m = _BASLIK.match(f) if len(f) == len(metin) else None
    if m is None or not re.search(r"\b(?:oyun|program|yap|yaz|soyle|soyledir|nasil)", f[:m.end()]):
        return "", metin
    ad = re.sub(r"\s+(?:soyle(?:dir)?|su sekilde|boyle(?:dir)?|yap|yaz)$", "", f[m.start("ad"):m.end("ad")])
    return tr_lower(metin[m.start("ad"):m.start("ad") + len(ad)]).strip(), metin[m.end():]


def tariften(metin: str, programlar: Iterable[Parca] = ()) -> EtkilesimSonucu:
    """Kullanıcının tarifinden program. ``program`` boşsa ``bilinmeyen`` ya da ``neden`` niye kuramadığımı söyler."""
    butun = metin
    _, metin = baslik(metin)
    kay = butun.find(metin)
    f = _duz(metin)
    m = _ISTEK.search(f) if len(f) == len(metin) else None
    if m:
        metin = metin[:m.start()]
    isler: list[_Is] = []
    try:
        o = _Okuyucu(metin, programlar)
    except ar.Anlasilmadi as h:
        return EtkilesimSonucu(neden=str(h), adim=2, aralikli=True, tarif_mi=True)
    except Olmaz as h:
        return EtkilesimSonucu(neden=str(h), adim=2)
    def takildi() -> dict[str, Any]:
        y, (fiil, tarif_mi) = min(o.takilan, default=None), o.yapi()
        return {"takilan": (y[0] + kay, y[1] + kay) if y is not None and kay >= 0 else None, "fiil": fiil, "tarif_mi": tarif_mi, "aralikli": bool(o.araliklar)}
    try:
        o.secenekler = frozenset(kucuk(a) for s in o.sozler if s.tur == "secenek" for a in s.f.split("\x00"))
        isler = o.isler()
        if o.bilinmeyen or not isler:
            return EtkilesimSonucu(bilinmeyen=list(dict.fromkeys(o.bilinmeyen)), adim=len(isler), **takildi())
        govde = _Kurucu(o, isler).kur()
        if not any(d[0] in ("sor", "tut", "rastgele", "sec", "dongu", "kez", "aralik") for d in dugumler(govde)) and not o.canta.listeler:
            raise Olmaz("bu programda bana ne soracağını bulamadım")
        if not any(d[0] == "yaz" for d in dugumler(govde)):
            raise Olmaz("programın ne söyleyeceğini anlatmadın (ör. “bilince \"tebrikler\" de”)")
        if o.karsilastir and not any(d[0] == "eger" for d in dugumler(govde)):
            raise Olmaz("karşılaştırınca ne yapacağımı söylemedin (ör. “aynıysa \"berabere\" yaz”)")
        gecen = {d[1] for d in dugumler(govde) if d[0] == "fn"}
        e = Etkilesim(govde, {ad: p for ad, p in o.islevler.items() if ad in gecen}, o.adimlar,
                      {ad: d.yazi for ad, d in o.degerler.items()} | {x.ad: x.yazi for x in o.canta.listeler})
        try:
            s = sina(e)
        except (KeyError, TypeError, ValueError, IndexError) as h:
            raise Olmaz("kurduğum programı denerken bozulduğunu gördüm; tarifi yanlış birleştirmiş olmalıyım") from h
        if s.hata:
            raise Olmaz(s.hata if len(s.hata) <= 200 else s.hata[:200] + "…")
        return EtkilesimSonucu(e, python_yaz(e), s, adim=len(isler), yazim=o.yazim, eksik=kapsanmayan(e),
                               aralikli=bool(o.araliklar), duz_yazi=o.duz_yazi)
    except Olmaz as h:
        if isinstance(h, _Baslangicsiz):
            o.takilan = []
        return EtkilesimSonucu(bilinmeyen=list(dict.fromkeys(o.bilinmeyen)), neden=str(h), adim=max(len(isler), len(o.adimlar)),
                               **takildi())
