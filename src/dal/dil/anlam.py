"""Konuşmadan anlam çıkarma: "kedimin adı Pamuk, çok tatlıdır" → "Yazdığına göre kedinin adı Pamuk."

``dal.dil.hatira`` ilgili cümleyi bulur; bu modül cümlenin **ne dediğini** çıkarır ve kullanıcıya söyler. Model yoktur:

* Soru neyi istediğini söyler ("kedimin adı …"); kullanıcının cümlesi aynı sözle başlıyorsa kalanı cevaptır.
* "Nerede yaşıyorum", "kaç kardeşim var": aynı fiille biten cümle, kişi ekleri çevrilerek söylenir (yaşıyorum → yaşıyorsun).
* "Neye karar vermiştik": "… karar verdik/verdim" diye biten cümleler; istenirse zaman aralığıyla ("geçen hafta").
* "Kedim hakkında ne biliyorsun": o sözle başlayan bütün cümleler.

Uydurmama kuralı: cümle baştan sona çözülemiyorsa anlam **çıkarılmaz**, yalnızca alıntı gösterilir. "Galiba", "keşke", "olsa",
"dedi" geçen cümleler ve sorular anlam sayılmaz. Söylenen her söz kullanıcının kendi cümlesindendir; yalnızca kişi değişir.
Alıntı ve tarih her zaman altta durur.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.hatira, dil.metin
    Kullananlar: dil.durum, dil.hatira, dil.sohbet, kod.etkilesim_oku
"""

from __future__ import annotations

import re
import time
from collections.abc import Iterable
from dataclasses import dataclass

from dal.dil.metin import fold, tr_lower

_SOZ = re.compile(r"\w+")
#: cümlenin başında anlamı değiştirmeyen sözler
_BAS = frozenset("bu arada merhaba selam aslinda artik simdi benim not unutma evet yani ve ama well so actually now hi hello".split())  # noqa: SIM905
#: söz öbeği ile değer arasında
_ARA = frozenset("artik aslinda de da ise su an simdi is are was s".split())  # noqa: SIM905
#: kesinlik bildirmeyen ya da başkasının sözünü aktaran cümle
_KUSKU = re.compile(r"\b(galiba|sanirim|belki|keske|muhtemelen|herhalde|heralde|sanki|olsa\w*|olsun|olabilir|eger|diye|dedi\w*|demis\w*|"
                    r"diyor\w*|derse\w*|unuttum|bilmiyorum|maybe|perhaps|probably|if|wish|said|says|guess|think|forgot)\b")
_AYIR = re.compile(r"\s*(,|\bve\b|\bama\b|\bfakat\b|\bancak\b|\bçünkü\b|\bcunku\b|\bbut\b|\band\b|\bbecause\b)\s*", re.I)
_KISALTMA = re.compile(r"\b(dr|prof|av|doç|doc|st|mr|mrs|ms|no)$", re.I)
_YUKLEM = re.compile(r"(?:yor(?:um|sun|uz|lar)?|(?:(?<=[fstkchp])t|(?<![fstkchp])d)[iu](?:m|k|n|r|lar|ler)?|m[iu]s(?:[iu]m|t[iu]|[iu]z|lar|ler)?|[ae]c[ae][kg]\w*)$")
_YUKLEM_DEGIL = frozenset("""kedi yedi alti hadi simdi hindi ordu cadi kendi efendi nadir bahadir gunes tedi abdi mehdi vadi vadisi
 sandik kanit umut kadir cadir yildirim kardes yemis gumus kumas""".split())  # noqa: SIM905
_PEKISTIREN = frozenset("cok pek gayet epey oldukca very really so too".split())  # noqa: SIM905
_SAYI_SOZ = frozenset("bir iki uc dort bes alti yedi sekiz dokuz on yirmi otuz kirk elli altmis yetmis seksen doksan yuz".split())  # noqa: SIM905
_ES = {"ismi": "adi", "ismim": "adim", "surname": "soyadi"}
_DEGISTI = re.compile(r"\b(degis\w*|oldu|artik|yeni\w*|changed|now|new|anymore)\b")
EN_COK_DEGER = 14  # sözcük
EN_COK_MADDE = 8


@dataclass(frozen=True, slots=True)
class Anlam:
    metin: str  # ikinci kişiye çevrilmiş, kendi başına okunur: "kedinin adı Pamuk"
    konu: str  # neyin söylendiği: "kedimin adi"
    deger: str  # kullanıcının yazdığı değer, aynen
    zaman: float
    cumle: str  # dayanağı: kullanıcının cümlesi


@dataclass(frozen=True, slots=True)
class Soru:
    tur: str  # "ozellik" | "fiil" | "konu" | "karar"
    obek: tuple[str, ...] = ()
    soz: str = ""  # soru sözü: ne, nerede, kac
    fiil: str = ""
    aralik: tuple[float, float] | None = None
    aralik_adi: str = ""


def _sozler(metin: str) -> list[str]:
    return _SOZ.findall(fold(metin))


# ------------------------------------------------------------------------------------------- kullanıcının cümleleri
def cumlecikler(metin: str) -> list[str]:
    """Mesajın soru ve kuşku içermeyen cümleleri."""
    from dal.dil.hatira import soru_mu

    out: list[str] = []
    bas = 0
    for m in re.finditer(r"[.!?;\n…]+(?=\s|$)|\n", metin):
        onceki = metin[bas: m.start()]
        if m.group()[0] == "." and (onceki[-1:].isdigit() or _KISALTMA.search(onceki)) and m.end() < len(metin):
            continue  # "5. sınıf", "Dr. Ali"
        if "?" not in m.group():
            out.append(onceki.strip())
        bas = m.end()
    out.append(metin[bas:].strip())
    return [c for c in out if c and not soru_mu(c) and not _KUSKU.search(fold(c))]


def _yuklemli(parca: str) -> bool:
    """Parça çekimli bir fiille mi bitiyor? Büyük harfle yazılmış son söz addır."""
    s = _SOZ.findall(parca)
    if not s or s[-1][0].isupper() or s[-1][0].isdigit():
        return False
    f = fold(s[-1])
    return f not in _YUKLEM_DEGIL and bool(_YUKLEM.search(f))


def _yeni_cumle(parca: str) -> bool:
    s = _sozler(parca)
    return bool(s) and (_yuklemli(parca) or s[0] in _PEKISTIREN or s[0] in ("ben", "i", "my", "he", "she", "it", "o", "onu")
                        or (len(s) > 1 and any(benim_mi(x) for x in s[:2])))


def _parcalar(cumle: str) -> list[str]:
    """Cümleyi bağlaçlardan böler; liste olan parçaları ("mantı, baklava ve künefe") ayırmaz."""
    p = _AYIR.split(cumle)
    out = [p[0]]
    for bag, parca in zip(p[1::2], p[2::2], strict=True):
        if fold(bag) in (",", "ve", "and") and parca and not _yuklemli(out[-1]) and not (
                _yeni_cumle(parca) and not _fiil_listesi(out[-1], parca)):
            out[-1] += (", " if bag == "," else f" {bag} ") + parca
        else:
            out.append(parca)
    return [x.strip() for x in out if x.strip()]


def _fiil_listesi(sol: str, sag: str) -> bool:
    """"kahveyi, çayı seviyorum": soldaki parça yalnızca bir öge, fiil sağda."""
    s = _sozler(sol)
    return _yuklemli(sag) and len(s) <= 2 and not any(benim_mi(x) for x in s)


# ------------------------------------------------------------------------------------------- ben → sen
_ADIL = {"ben": "sen", "benim": "senin", "bana": "sana", "beni": "seni", "bende": "sende", "benden": "senden",
         "benimle": "seninle"}
_EN = {"i": "you", "my": "your", "me": "you", "mine": "yours", "am": "are", "myself": "yourself"}
_IYELIK_M = re.compile(r"^(.*[aeıioöuü])m((?:[ıiuü]n|[ıiuü]|[ae]|[dt][ae]n?|l[ae]|[dt][ae]ki)?)$")
_FIIL_1 = [(re.compile(a), b) for a, b in (
    (r"(yor)um$", r"\1sun"), (r"([dt][ıiuü])m$", r"\1n"), (r"(m[ıiuü]ş)([ıiuü])m$", r"\1s\2n"),
    (r"([ae]c[ae])ğ([ıi])m$", r"\1ks\2n"), (r"(m[ae]l[ıi])y([ıi])m$", r"\1s\2n"),
    (r"(m[ae])m$", r"\1zs?n"), (r"([aeıiuü]r)([ıiuü])m$", r"\1s\2n"), (r"([aeıioöuü])y([ıiuü])m$", r"\1s\2n"))]


#: "-ım" ile bitse de iyelik olmayan kökler ("doğum günü", "futbol takımı", "bu akşam")
_KOK_M = frozenset("""dogum islem takim olum durum kurum yorum forum yatirim indirim bayram aksam program onem donem tarim yarim
 gelisim ogretim isletim yonetim tasarim satim alim verim iklim mevsim resim isim bilim egitim yazilim toplam sistem""".split())  # noqa: SIM905
#: iyelikli olduğu kesin olan günlük sözcükler: "kardeşimle", "evimde"
_YAKINIM = re.compile(r"^(?:kardes|anne|baba|es|ogl|kiz|kedi|kopek|kopeg|ev|araba|arkadas|abla|abi|dede|teyze|amca|hala|sevgili|"
                      r"okul|telefon|bilgisayar|oda|aile|cocug|kuzen|komsu|patron|ogretmen)[iu]?m(?:[iu]n|[iu]|[ea]|[dt][ea]n?|l[ae])?$")


def benim_mi(s: str) -> bool:
    """``iyelik_mi``, kökü zaten "m" ile biten sözcükler dışında ("takımı", "doğum")."""
    from dal.dil.hatira import iyelik_koku, iyelik_mi

    return iyelik_mi(s) and not re.match(r"(?:ism|resm|cism|kism)[iu]", s) and not any(k in _KOK_M for k in (s, iyelik_koku(s)[0]))


def _iyelik_cevir(s: str) -> str | None:
    m = _IYELIK_M.match(tr_lower(s))
    return s[: len(m.group(1))] + "n" + m.group(2) if m else None


def _fiil_cevir(s: str) -> str | None:
    k = tr_lower(s)
    if k in ("dayım", "dayim"):
        return None
    for kalip, yeni in _FIIL_1:
        if kalip.search(k):
            c = kalip.sub(yeni, k)
            return c.replace("s?n", "sın" if "ma" in c[-6:] else "sin")
    return None


def sana_cevir(cumle: str, iyelikler: Iterable[str] = ()) -> str | None:
    """Kullanıcının cümlesini ikinci kişiye çevirir. Ne olduğundan emin olunamayan tek bir ek varsa ``None``.
    ``iyelikler``: iyelik ekli olduğu sorudan bilinen sözcükler (katlanmış)."""
    bilinen = set(iyelikler)
    yerler = list(_SOZ.finditer(cumle))
    out, son = [], 0
    for i, m in enumerate(yerler):
        s, f = m.group(), fold(m.group())
        kesme = m.start() > 0 and cumle[m.start() - 1] in "'’"  # özel adın eki
        if kesme and f in ("m", "ve", "ll", "d") and fold(cumle[: m.start() - 1]).split()[-1:] == ["i"]:
            yeni: str | None = "re" if f == "m" else s
        elif kesme:
            yeni = s
        elif f in _ADIL:
            yeni = _ADIL[f]
        elif f in bilinen or _YAKINIM.match(f):
            yeni = _iyelik_cevir(s)
        elif i == len(yerler) - 1 and _fiil_cevir(s) is not None and not (s[0].isupper() and i > 0):
            yeni = _fiil_cevir(s)
        elif s[0].isupper() and i > 0:
            yeni = s
        elif benim_mi(f) or re.search(r"(yor|[dt][iu])(um|m)$", f) or (
                re.search(r"[aeiou]ml[ae]$", f) and benim_mi(f[:-2])):
            return None  # "akşam" mı "adam" mı "arabam" mı: emin değil
        else:
            yeni = s
        if yeni is None:
            return None
        out += [cumle[son: m.start()], yeni]
        son = m.end()
    return "".join([*out, cumle[son:]]).strip()


def _you(cumle: str) -> str:
    return re.sub(r"\b[A-Za-z]+\b", lambda m: "re" if m.group() == "m" and cumle[max(0, m.start() - 2): m.start()].lower() in ("i'", "i’")
                  else _EN.get(m.group().lower(), m.group()), cumle)


# ------------------------------------------------------------------------------------------- sorular
_HAFTA = [("gecen hafta", "geçen hafta"), ("bu hafta", "bu hafta"), ("gecen ay", "geçen ay"), ("bu ay", "bu ay"),
          ("dun", "dün"), ("bugun", "bugün"), ("last week", "last week"), ("this week", "this week"),
          ("last month", "last month"), ("this month", "this month"), ("yesterday", "yesterday"), ("today", "today")]
_KARAR_SORU = re.compile(
    r"^(?P<k>.*?)(?:\b(?:hakkinda|ile ilgili|konusunda) )?\b(?:(?:ne|neye|neler|nelere) karar\w* (?:ver|al)(?:dim|dik|mistim|mistik)"
    r"|(?:hangi|ne) karar\w* (?:ver|al)(?:dim|dik|mistim|mistik)|kararlar(?:im|imiz)?i? (?:ne|neler|neydi|nelerdi)"
    r"|karar(?:im|imiz) (?:ne|neydi))$"
    r"|^what (?:did (?:we|i) decide|have (?:we|i) decided)(?: (?:about|on) (?P<e>.+))?$|^what (?:were|are) (?:my|our) decisions$")
_KONU_SORU = re.compile(
    r"^(?P<k>.+?) (?:hakkinda|ile ilgili|konusunda) (?:ne|neler)(?: sey| seyler)? (?:biliyorsun|hatirliyorsun|ogrendin)$"
    r"|^(?P<a>.+?) (?:hakkinda|ile ilgili) (?:bana )?(?:bildiklerini|hatirladiklarini) (?:anlat|yaz|soyle)$"
    r"|^what do you (?:know|remember) about (?P<e>my .+)$|^tell me (?:what you know )?about (?P<f>my .+)$")
_FIIL_SORU = re.compile(r"^(?P<b>(?:\w+ )*?)(?P<s>nerede|kac|ne|neyi|neleri|nereye)(?P<o>(?: \w+)*?) (?P<f>\w+)$")
_FIIL_SON = re.compile(r"(?:yor[iu]m|[dt][iu]m|m[iu]s[iu]m|[dt][ae]y[iu]m|var)$")
_EN_FIIL = re.compile(r"^(?P<s>where|what) do i (?P<f>\w+)(?P<o>(?: \w+)*)$")


def _aralik(f: str, simdi: float) -> tuple[str, tuple[float, float] | None, str]:
    """Sorudaki zaman sözünü ayırır: ("neye karar vermistik", (başı, sonu), "geçen hafta")."""
    for soz, ad in _HAFTA:
        m = re.search(rf"\b{soz}\b", f)
        if m is None:
            continue
        t = time.localtime(simdi)

        def gun(y: int, a: int, g: int) -> float:
            return time.mktime((y, a, g, 0, 0, 0, 0, 0, -1))

        y, a, g, hg = t.tm_year, t.tm_mon, t.tm_mday, t.tm_wday
        sinir = {"gecen hafta": (gun(y, a, g - hg - 7), gun(y, a, g - hg)), "bu hafta": (gun(y, a, g - hg), simdi + 1),
                 "gecen ay": (gun(y, a - 1, 1), gun(y, a, 1)), "bu ay": (gun(y, a, 1), simdi + 1),
                 "dun": (gun(y, a, g - 1), gun(y, a, g)), "bugun": (gun(y, a, g), simdi + 1)}
        es = {"last week": "gecen hafta", "this week": "bu hafta", "last month": "gecen ay", "this month": "bu ay",
              "yesterday": "dun", "today": "bugun"}
        return " ".join((f[: m.start()] + f[m.end():]).split()), sinir[es.get(soz, soz)], ad
    return f, None, ""


def soru_oku(metin: str, simdi: float | None = None) -> Soru | None:
    """Kullanıcı kendi söylediği bir şeyin anlamını mı soruyor, neyi?"""
    from dal.dil.hatira import _SORU_SONU, iyelik_mi, kendine_dair_mi

    f = " ".join(_sozler(metin))
    f = re.sub(r" (?:hatirliyor musun|biliyor musun|soyler misin|soyle)$", "", re.sub(r"^(?:peki|hani|acaba|sence|arboris) ", "", f))
    g, aralik, ad = _aralik(f, time.time() if simdi is None else simdi)
    m = _KARAR_SORU.match(g)
    if m:
        konu = [s for s in (m.group("k") or m.group("e") or "").split()
                if s not in ("biz", "ben", "seninle", "hakkinda", "konusunda", "ile", "ilgili", "the", "en", "son")]
        return Soru("karar", tuple(konu), aralik=aralik, aralik_adi=ad)
    m = _KONU_SORU.match(f)
    if m:
        o = tuple(next(x for x in m.group("k", "a", "e", "f") if x).split())
        return Soru("konu", o) if o[0] == "my" or any(iyelik_mi(x) for x in o) else None
    m = re.match(r"^(?:what|who|where|when) ?(?:is|s|are|was|were) (my .+)$", f)
    if m:
        return Soru("ozellik", tuple(m.group(1).split()))
    m = _EN_FIIL.match(f)
    if m:
        return Soru("fiil", tuple(m.group("o").split()), m.group("s"), m.group("f"))
    n = _SORU_SONU.search(f)
    if n is not None and kendine_dair_mi(f) and any(benim_mi(x) for x in f[: n.start()].split()):
        sozler = f[: n.start()].split()
        while sozler and sozler[0] in _BAS:
            sozler = sozler[1:]
        return Soru("ozellik", tuple(sozler), n.group(1)) if sozler else None
    m = _FIIL_SORU.match(f)
    if m and _FIIL_SON.search(m.group("f")):
        sozler = [s for s in (m.group("b") + m.group("o")).split() if s not in ("ben", "benim", "su", "an", "simdi")]
        return Soru("fiil", tuple(sozler), m.group("s"), m.group("f")) if sozler or m.group("f") != "var" else None
    return None


# ------------------------------------------------------------------------------------------- eşleme
def _basla(cumle: str, obek: tuple[str, ...]) -> tuple[int, int] | None:
    """Cümle (dolgular atlanınca) bu sözle mi başlıyor? Sözün başı ve sonu."""
    yer = list(_SOZ.finditer(cumle))
    f = [fold(m.group()) for m in yer]
    i = 0
    while i < len(f) and f[i] in _BAS and f[i] != obek[0]:
        i += 1
    if len(f) - i <= len(obek) or any(_ES.get(a, a) != _ES.get(b, b) for a, b in zip(f[i:], obek, strict=False)):
        return None
    if any(c in cumle[: yer[i].start()] for c in "\"“”'’:"):
        return None
    return yer[i].start(), yer[i + len(obek) - 1].end()


def _deger(kalan: str) -> str | None:
    """Söz öbeğinden sonrası: değer. Çözülemeyen bir yüklem, değilleme ya da yeni bir cümle varsa ``None``."""
    while True:
        m = re.match(r"^[\s:=\-–']*(\w+)\b", kalan)
        if m is None or fold(m.group(1)) not in _ARA or m.end() >= len(kalan.rstrip()):
            break
        kalan = kalan[m.end():]
    d = kalan.strip(" :=-–,")
    m = re.match(r"^(.+?) de[ğg]il,? (.+)$", d)
    if m:
        d = m.group(2)
    s = _sozler(d)
    if s and (s[0] in _PEKISTIREN or re.search(r"['’]y?[dt][ıiuü]$", d)):
        return None  # "şifrem çok uzun" şifreyi söylemez; "Pamuk'tu" artık öyle değil demektir
    if not s or len(s) > EN_COK_DEGER or "degil" in s or s[0] == "not" or _yuklemli(d):
        return None
    if len(s) > 1 and any(benim_mi(x) and not w[0].isupper() for x, w in zip(s, _SOZ.findall(d), strict=False)):
        return None
    return d


def _ozellik(cumle: str, obek: tuple[str, ...]) -> tuple[str, str] | None:
    """"kedimin adı Pamuk" ve ("kedimin", "adi") → ("kedinin adı Pamuk", "Pamuk")."""
    en = obek[0] == "my"
    for parca in _parcalar(cumle):
        y = _basla(parca, obek)
        if y is None:
            continue
        d = _deger(parca[y[1]:])
        if d is None:
            return None
        if en:
            return _you(parca[y[0]:]), d
        bas = sana_cevir(parca[y[0]: y[1]], _iyelikler(obek))
        return (f"{bas} {d}", d) if bas is not None else None
    return None


def _iyelikler(obek: Iterable[str]) -> list[str]:
    """Söz öbeğinde *benim* olan sözcük: "annemin doğum günü" → annemin, "en sevdiğim futbol takımı" → sevdiğim."""
    o = list(obek)
    for kalip in (r"[iu]?m[iu]n$", r"[dt][iu]g[iu]m$"):
        bulunan = [s for s in o if re.search(kalip, s) and benim_mi(s)]
        if bulunan:
            return bulunan[:1]
    return [s for s in o if benim_mi(s)][-1:]


def _soz_kok(s: str) -> str:
    return s if len(s) <= 4 else s[: max(4, len(s) - 2)]


def _fiil(cumle: str, q: Soru) -> str | None:
    """"İzmir'de yaşıyorum" ve "nerede yaşıyorum" → "İzmir'de yaşıyorsun"."""
    for parca in _parcalar(cumle):
        yer = list(_SOZ.finditer(parca))
        f = [fold(m.group()) for m in yer]
        i = 0
        while i < len(f) and f[i] in _BAS | {"ben"}:
            i += 1
        f2 = f[i:]
        if len(f2) < 2:
            continue
        if q.soz in ("where", "what"):
            if f2[0] != "i" or q.fiil not in f2[1:3] or f2[1] in ("don", "do", "never") or len(f2) < 3:
                continue
            if q.soz == "where" and not {"in", "at", "near", "on"} & set(f2):
                continue
            if set(q.obek) <= set(f2):
                return _you(parca[yer[i].start():])
            continue
        if f2[-1] != q.fiil or not all(any(w == s for w in f2[:-1]) for s in q.obek):
            continue
        diger = [w for w in (fold(x).replace("'", "").replace("’", "") for x in re.findall(r"\w+(?:['’]\w+)*", parca)[:-1])
                 if w not in q.obek and w not in _ARA | _BAS]
        if not diger or (q.soz == "nerede" and not any(re.search(r"[dt][ae]$", w) for w in diger)) or (
                q.soz == "nereye" and not any(re.search(r"[ae]$", w) for w in diger)) or (
                q.soz == "kac" and not any(w[0].isdigit() or w in _SAYI_SOZ for w in diger)):
            continue
        return sana_cevir(parca[yer[i].start():], _iyelikler(q.obek))
    return None


_KARAR = re.compile(r"\bkarar\w* (?:ver|al)(?:dim|dik|mistim|mistik|diydik|diydim)$|\bkarar(?:im|imiz)\b|\b(?:we|i)(?: have| ve)? decided\b")
_ONERI = re.compile(r"(?:y|[^aeiou])[ae]l[iu]m$")


def _karar(cumle: str) -> str | None:
    f = " ".join(_sozler(cumle))
    return cumle if _KARAR.search(f) else None


def _oneri(cumle: str) -> str | None:
    s = _sozler(cumle)
    return cumle if len(s) >= 3 and len(s[-1]) >= 6 and _ONERI.search(s[-1]) else None


# ------------------------------------------------------------------------------------------- cevap
def cikar(q: Soru, kayitlar: Iterable[tuple[float, str]]) -> list[Anlam]:
    """Kayıtlardan (zaman, kullanıcının mesajı) sorunun cevabı olan anlamlar, en yenisi önce. Aynı değer bir kez."""
    from dal.dil.hatira import iyelik_koku, iyelik_mi

    out: list[Anlam] = []
    gorulen: set[str] = set()
    for zaman, mesaj in sorted(kayitlar, key=lambda k: -k[0]):
        for c in cumlecikler(mesaj):
            if q.tur == "konu":
                kok = [iyelik_koku(s)[0] if iyelik_mi(s) else s for s in q.obek]
                parcalar = _parcalar(c)
                if len(parcalar) > 1 and not any(w.startswith(kok[-1]) for w in _sozler(parcalar[0])):
                    parcalar = [c]
                adaylar = []
                for p in parcalar:
                    f = [w for w in _sozler(p)]
                    while f and f[0] in _BAS:
                        f = f[1:]
                    if len(f) <= len(kok) or not all(w.startswith(k) and len(w) <= len(k) + 3
                                                     for w, k in zip(f, kok, strict=False)):
                        continue
                    yeni = (_you(p) if q.obek[0] == "my" else
                            sana_cevir(p, _iyelikler(f[: len(kok)])))
                    if yeni is None:
                        continue
                    # "kedimin adı …": aynı özellik yeniden yazıldıysa yenisi geçerli
                    uc = next((i for i, w in enumerate(f[len(kok):], len(kok)) if re.search(r"[iu]$", w)), None)
                    anahtar = " ".join(f[: uc + 1]) if f[len(kok) - 1].endswith("n") and uc is not None else " ".join(f)
                    adaylar.append((yeni, anahtar, ""))
            elif q.tur == "ozellik":
                o = _ozellik(c, q.obek)
                adaylar = [(o[0], fold(o[1]), o[1])] if o else []
            elif q.tur == "fiil":
                y = _fiil(c, q)
                adaylar = [(y, fold(y), "")] if y else []
            else:
                y = _karar(c) if q.tur == "karar" else _oneri(c)
                if y and q.obek and not all(any(w.startswith(_soz_kok(s)) for w in _sozler(c)) for s in q.obek):
                    y = None
                adaylar = [(sana_cevir(y) or f"“{y}”", fold(y), "")] if y else []
            for metin, anahtar, deger in adaylar:
                if anahtar not in gorulen:
                    gorulen.add(anahtar)
                    out.append(Anlam(metin.strip(" ,."), anahtar if q.tur == "konu" else " ".join(q.obek), deger, zaman, c))
    return out


_GOREL = re.compile(r"\b(yarin|bugun|dun|simdi|birazdan|haftaya|seneye|aksam|aksama|sabah|hafta|ay|yil|sene|yasin\w*|yasi|pazartesi|sali|"
                    r"carsamba|persembe|cuma|cumartesi|pazar|today|tomorrow|yesterday|tonight|now|next|this|years?|monday|tuesday|"
                    r"wednesday|thursday|friday|saturday|sunday)\b")


def gunune_bagli_mi(metin: str) -> bool:
    """"toplantın yarın", "25 yaşındasın": ancak yazıldığı gün bilinirse doğru anlaşılır."""
    return bool(_GOREL.search(fold(metin)))


def eskimis_mi(anlam: Anlam, kayitlar: Iterable[tuple[float, str]]) -> bool:
    """Daha yeni ve çözülemeyen bir mesaj aynı şeyin **değiştiğini** söylüyor mu? O zaman eski anlam kesin söylenmez."""
    return any(z > anlam.zaman and _DEGISTI.search(fold(m)) for z, m in kayitlar)


def buyut(s: str) -> str:
    return ("İ" if s[:1] == "i" else s[:1].upper()) + s[1:] if s else s
