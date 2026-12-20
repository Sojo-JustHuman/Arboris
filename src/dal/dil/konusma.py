"""Konuşma hafızası: konuşmanın tamamında aramak ve önceki sonuçları yeniden kullanmak.

Büyük dil modelleri konuşmayı sınırlı bir bağlam penceresinde tutar; konuşma uzayınca baştakiler düşer ya da
özetlenir. Arboris konuşmayı bir pencereye sığdırmaya çalışmaz: kaydın tamamı elindedir ve gerektiğinde
**içinde arar**. 10 ya da 10.000 mesaj fark etmez. Cevap uydurulmaz, kayıttan alıntıyla gelir.

* "az önce ne sordum", "ilk sorduğum neydi", "5. mesajım neydi"
* "fotosentez hakkında ne demiştin", "neler konuştuk", "hangi sonuçları bulduk"
* "ilk sonucu 2 ile çarp", "ikinci sonuçtan 5 çıkar": hesap sonuçları metinden okunmaz; her hesabın sonucu
  hangi mesajda bulunduğuyla birlikte ayrıca kaydedilir, yeniden kullanım kesin olur.

Belirsizlikte tahmin edilmez: bir konu birkaç yerde geçiyorsa adaylar gösterilir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.metin
    Kullananlar: dil.sohbet
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from dal.dil.metin import fold, tr_lower

SIRA_SOZ = {"ilk": 1, "birinci": 1, "ikinci": 2, "ucuncu": 3, "dorduncu": 4, "besinci": 5, "altinci": 6,
            "yedinci": 7, "sekizinci": 8, "dokuzuncu": 9, "onuncu": 10}
ALINTI = 220


@dataclass(slots=True)
class Tur:
    no: int  # kullanıcının kaçıncı mesajı (1'den)
    soru: str
    cevap: str
    olay: dict[str, Any] | None = None  # {"tur": "hesap", "ifade": "47 × 36", "deger": 1692}


def _kisa(s: str, n: int = ALINTI) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1] + "…"


def deger_yaz(v: Any) -> Any:
    """Sonucu JSON'a yazılabilir biçimde saklar (kesirler "a/b")."""
    if isinstance(v, Fraction):
        return int(v) if v.denominator == 1 else f"{v.numerator}/{v.denominator}"
    if isinstance(v, bool) or not isinstance(v, int | float):
        return str(v)
    return v


def deger_oku(v: Any) -> Any:
    if isinstance(v, str) and re.fullmatch(r"-?\d+/\d+", v):
        return Fraction(v)
    return v


class KonusmaKaydi:
    def __init__(self) -> None:
        self.turlar: list[Tur] = []

    def ekle(self, soru: str, cevap: str, olay: dict[str, Any] | None = None) -> None:
        self.turlar.append(Tur(len(self.turlar) + 1, soru, cevap, olay))

    def yukle(self, mesajlar: list[dict[str, Any]]) -> None:
        """Arayüzün sakladığı konuşmadan (rol "ben"/"o") kaydı baştan kurar; tamamını, kesmeden."""
        self.turlar = []
        bekleyen: str | None = None
        for m in mesajlar:
            if m.get("rol") == "ben":
                bekleyen = str(m.get("metin", ""))
            elif m.get("rol") == "o" and bekleyen is not None:
                olay = m.get("olay") if isinstance(m.get("olay"), dict) else None
                self.ekle(bekleyen, str(m.get("metin", "")), olay)
                bekleyen = None

    def sonuclar(self) -> list[Tur]:
        return [t for t in self.turlar if t.olay and t.olay.get("tur") == "hesap"]


# ------------------------------------------------------------------------------------- sorular

_ONCEKI = re.compile(r"^(az once|demin|biraz once|en son|son olarak|bir onceki mesajimda)\s+ne\s+"
                     r"(sordum|dedim|yazdim|soyledim|istedim)|^(bir )?onceki (mesajim|sorum) neydi")
_ILK = re.compile(r"^(en basta|basta|ilk( once)?|ilk olarak)\s+ne\s+(sordum|dedim|yazdim|soyledim|istedim)"
                  r"|^ilk (sordugum|mesajim|sorum|dedigim)( sey)? (neydi|ne)")
_SIRA = re.compile(r"^(\d+)\.?\s*(ci|nci|uncu|inci)?\s*(mesajim|sorum|sordugum( sey)?|dedigim( sey)?)\s*(neydi|ne)?|"
                   r"^(birinci|ikinci|ucuncu|dorduncu|besinci|altinci|yedinci|sekizinci|dokuzuncu|onuncu)\s+"
                   r"(mesajim|sorum|sordugum( sey)?|dedigim( sey)?)\s*(neydi|ne)?")
_KONU = re.compile(r"^(.+?)\s+(hakkinda|ile ilgili|konusunda|hakkindaki)\s+(ne|neler)\s+"
                   r"(demistin|dedin|soylemistin|soyledin|konusmustuk|konustuk|yazmistin|sormustum|sordum)")
_OZET = re.compile(r"^(bu konusmada |simdiye kadar |)(neler|ne) konustuk|^neler sordum|^ne(ler)? hakkinda konustuk")
_SONUCLAR = re.compile(r"^(hangi sonuclari|ne(ler)?) (bulduk|buldun|hesapladik|hesapladin)|^sonuclar(imiz)? neler")


def _gecis(t: Tur) -> str:
    return f"{t.no}. mesajında şunu {'sormuştun' if t.soru.strip().endswith('?') else 'yazmıştın'}: “{_kisa(t.soru)}”"


def cevapla(metin: str, kayit: KonusmaKaydi) -> str | None:
    """Konuşmanın kendisiyle ilgili bir soruysa cevabı (kayıttan alıntıyla); değilse None."""
    f = fold(tr_lower(metin)).strip(" ?!.")
    tl = kayit.turlar
    if _ONCEKI.match(f):
        if not tl:
            return "Bu konuşmada henüz bir şey yazmamıştın."
        t = tl[-1]
        return f"{_gecis(t)}\nCevabım: “{_kisa(t.cevap)}”"
    if _ILK.match(f):
        if not tl:
            return "Bu konuşmada henüz bir şey yazmamıştın."
        t = tl[0]
        return f"İlk mesajın: “{_kisa(t.soru)}”\nCevabım: “{_kisa(t.cevap)}”"
    m = _SIRA.match(f)
    if m:
        n = int(m.group(1)) if m.group(1) else SIRA_SOZ.get(m.group(7) or "", 0)
        if not 1 <= n <= len(tl):
            return f"Bu konuşmada {len(tl)} mesajın var; {n}. mesajın yok."
        t = tl[n - 1]
        return f"{_gecis(t)}\nCevabım: “{_kisa(t.cevap)}”"
    m = _KONU.match(f)
    if m:
        return konu_ara(m.group(1), kayit)
    if _OZET.match(f):
        if not tl:
            return "Bu konuşmada henüz bir şey konuşmadık."
        satirlar = [f"Bu konuşmada {len(tl)} mesajın var. Konuştuklarımız:"]
        satirlar += [f"{t.no}. “{_kisa(t.soru, 90)}”" for t in tl[-30:]]
        if len(tl) > 30:
            satirlar.insert(1, "(son 30'u; baştakiler için “3. mesajım neydi” gibi sorabilirsin)")
        return "\n".join(satirlar)
    if _SONUCLAR.match(f):
        s = kayit.sonuclar()
        if not s:
            return "Bu konuşmada henüz bir hesap yapmadık."
        satirlar = ["Bu konuşmada bulduğumuz sonuçlar (“ilk sonucu 2 ile çarp” gibi yeniden kullanabilirsin):"]
        satirlar += [f"{i}. {t.olay['ifade']} = {t.olay.get('gosterim', t.olay['deger'])}  ({t.no}. mesajında)"
                     for i, t in enumerate(s, 1) if t.olay]
        return "\n".join(satirlar)
    return None


_GECMIYOR = " geçmiyor."


def gecmiyor_mu(cevap: str) -> bool:
    """Cevap "bu konuşmada geçmiyor" mu? O zaman eski konuşmalara bakılır (``dal.dil.hatira``)."""
    return cevap.startswith("Bu konuşmada “") and cevap.endswith(_GECMIYOR)


def konu_ara(konu: str, kayit: KonusmaKaydi) -> str:
    """Konunun geçtiği turları bulur. Tek yerdeyse alıntılar; birkaç yerdeyse adayları gösterir."""
    sozler = [s for s in re.findall(r"\w+", fold(tr_lower(konu))) if len(s) >= 3 or s.isdigit()]
    if not sozler:
        return "Hangi konuyu kastettiğini anlayamadım; bir anahtar sözcük yazar mısın?"

    def gecer(t: Tur) -> bool:
        kelimeler = re.findall(r"\w+", fold(tr_lower(t.soru + " " + t.cevap)))
        return all(any(k == s if s.isdigit() else k.startswith(s[: max(4, len(s) - 3)]) for k in kelimeler)
                   for s in sozler)

    # hafıza sorularının kendisi (ve alıntılayan cevapları) aranmaz: yoksa kendi alıntılarını yeniden bulur
    bulunan = [t for t in kayit.turlar if not (t.olay and t.olay.get("tur") == "hafiza") and gecer(t)]
    if not bulunan:
        return f"Bu konuşmada “{konu}”{_GECMIYOR}"
    if len(bulunan) == 1:
        t = bulunan[0]
        return f"{_gecis(t)}\nCevabım: “{_kisa(t.cevap)}”"
    satirlar = [f"“{konu}” bu konuşmada {len(bulunan)} yerde geçiyor; hangisini kastediyorsun?"]
    satirlar += [f"{t.no}. mesajın: “{_kisa(t.soru, 100)}”" for t in bulunan[:8]]
    satirlar.append("Birini görmek için “4. mesajım neydi” diyebilirsin.")
    return "\n".join(satirlar)


# ------------------------------------------------------------------------- sonuçları yeniden kullanmak

# "ilk sonucu", "ikinci sonuçtan", "baştaki sonuca", "3. sonucun", "ilk bulduğun sayıyı"
_SONUC_GONDERME = re.compile(
    r"\b(?P<sira>ilk|birinci|ikinci|ucuncu|dorduncu|besinci|son|onceki|bastaki|en bastaki|(?P<n>\d+)\.)\s+"
    r"(?P<ad>sonuc|buldugun sayi|hesapladigin sayi|buldugumuz sayi)"
    r"(?P<ek>u|yu|a|ya|tan|dan|la|yla|un|nun)?\b"
)
_BU = {"u": "bunu", "yu": "bunu", "a": "buna", "ya": "buna", "tan": "bundan", "dan": "bundan", "la": "bununla",
       "yla": "bununla", "un": "bunun", "nun": "bunun", None: "bu"}


def sonuc_gondermesi(metin: str, kayit: KonusmaKaydi) -> tuple[str, Any, Tur] | str | None:
    """"ilk sonucu 2 ile çarp" → ("bunu 2 ile çarp", ilk sonucun değeri, o tur). Kayıtta yoksa açıklama metni;
    gönderme yoksa None. Metin katlanmış (Türkçe harfsiz) biçimde döner; çözümleyici zaten öyle çalışır."""
    f = fold(tr_lower(metin))
    m = _SONUC_GONDERME.search(f)
    if m is None:
        return None
    s = kayit.sonuclar()
    if not s:
        return "Bu konuşmada henüz bir hesap yapmadık; kullanabileceğim bir sonuç yok."
    sira = m.group("sira")
    if m.group("n"):
        i = int(m.group("n")) - 1
    elif sira in ("son", "onceki"):
        i = len(s) - 1
    elif sira in ("bastaki", "en bastaki"):
        i = 0
    else:
        i = SIRA_SOZ.get(sira, 1) - 1
    if not 0 <= i < len(s):
        return f"Bu konuşmada {len(s)} sonuç var; {i + 1}. sonuç yok. “hangi sonuçları bulduk” diye sorabilirsin."
    t = s[i]
    assert t.olay is not None
    yeni = f[: m.start()] + _BU[m.group("ek")] + f[m.end():]
    return yeni, deger_oku(t.olay["deger"]), t
