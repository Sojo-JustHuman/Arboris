"""Zamanla değişen durumlar: "I live in Ankara", sonra "I moved to Izmir" → artık Ankara kesin söylenmez.

Hafıza aynı sözcüklerle arar; "taşındım" ile "yaşıyorum" arasında ortak sözcük yoktur. Oysa taşınmak, yaşanan yeri değiştiren
bir **olaydır**. Bu modül bir durumu (nerede yaşandığı, nerede çalışıldığı) anlatan cümlelerle onu değiştiren olayları
birlikte okur ve zaman sırasına koyar:

* durum ("yaşıyorum", "I work at …") ve başlangıç ("…e taşındım", "I joined …"): sonuncusu geçerlidir,
* bitiş ("…den ayrıldım", "I quit my job"): eskisi artık bilinmez,
* emin olunamayan (plan, geçmiş yılda olan, "yeni bir eve taşındım", olumsuz): eskisi kesin söylenmez, ikisi de gösterilir.

Sonuç **çıkarılmaz**: "I moved to Izmir" yazıldıysa "you moved to Izmir" denir, "you live in Izmir" denmez. Başkasının
durumu ("kardeşim taşındı"), dilek ve kuşku ("belki taşınırım") sayılmaz.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.anlam, dil.metin
    Kullananlar: dil.hatira, kullanici
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from dal.dil.metin import fold

YASAMA, CALISMA = "yasama", "calisma"
#: dizinde aranacak sözcük başlangıçları
KOKLER = {
    YASAMA: ("live", "living", "reside", "residing", "move", "moving", "relocat", "left", "leave", "leaving", "city", "town",
             "yasiyor", "oturuyor", "yasami", "oturmuy", "yasadig", "oturdug", "tasin", "yerles", "ayril"),
    CALISMA: ("work", "job", "joined", "joining", "left", "leave", "leaving", "quit", "resign", "retire", "fired", "laid", "started",
              "starting", "calis", "isten", "isi", "ise", "istifa", "emekli", "kovul", "ayril"),
}
_SORU = {
    YASAMA: re.compile(r"\bwhere (?:do |did |am |are )?(?:i|we) (?:currently |now )?(?:live|living|reside)\b|\bmy (?:home )?(?:city|town)\b"
                       r"|^(?:me )?living in\b|\bnerede (?:yasiyor|oturuyor|yasadig|oturdug)\w+|\bhangi (?:sehir|il|ilce)\w* (?:yasiyor|oturuyor)\w+"
                       r"|\b(?:yasadig|oturdug)[iu]m(?:iz)? (?:yer|sehir|sehr|il|ilce)\w*"),
    CALISMA: re.compile(r"\bwhere (?:do |did |am |are )?(?:i|we) (?:currently |now )?(?:work|working)\b|^(?:me )?working (?:at|for)\b"
                        r"|\bnerede (?:calisiyor|calistig)\w+|\bcalistig[iu]m(?:iz)? (?:yer|sirket|is ?yer|firma)\w*"),
}
_ARA = r"(?: (?:just|recently|finally|already|now|also|then|currently|actually|both|all|ve|have|had|been))*"
#: "since monday i m …": özneden önce gelebilen zaman sözü
_ZAMAN = r"(?:(?:since|as of|last|this|after|for|in|on|by|from)(?: (?!i\b|we\b)\w+){1,4} )?"
_BEN = r"^" + _ZAMAN + r"(?:(?:so|well|and|but|ok|okay|hi|hello|yes|oh|update|actually|now|today|yesterday|recently|finally|also|then) )*(?:i|we)"
_GIDECEK = (rf"{_BEN}(?: (?:m|am|re|are|ll|will|might|may))?{_ARA}(?: (?:probably|soon|about to|going to|planning to|gonna|be))*")
#: "moved" ile "to" arasına girebilenler; bir nesne girerse ("moved the sofa to") taşınan kişi değildir
_YON = (r"(?: (?:back|over|out|away|down|up|again|abroad|permanently|together|here|from (?:the )?\w+(?: (?!to\b)\w+){0,2}|"
        r"with (?:my|our) \w+))*")

#: (durum, tür, kalıp): kalıpta "y" yerin başladığı yer. Cümle katlanmış ve sözcükleri tek boşlukla ayrılmıştır.
_EN = [(d, t, re.compile(k)) for d, t, k in (
    (YASAMA, "degil", rf"{_BEN}{_ARA} (?:don t|do not|no longer|m not|am not|never)(?: \w+)? (?:live|living|reside)\b.*?(?: (?:in|at|near|on) (?P<y>.+))?$"),
    (YASAMA, "hal", rf"{_BEN}{_ARA} (?:live|reside) .*?\b(?:in|at|near|on) (?P<y>.+)$"),
    (YASAMA, "hal", rf"{_BEN} (?:m|am|re|are|ve|have){_ARA} living .*?\b(?:in|at|near|on) (?P<y>.+)$"),
    (YASAMA, "hal", r"^my (?:home )?(?:city|town) is (?:now )?(?P<y>.+)$"),
    (YASAMA, "belirsiz", rf"{_BEN} (?:didn t|did not|haven t|have not|never)(?: \w+)? (?:move|moved|relocate|relocated)\b(?P<y>.*)$"),
    (YASAMA, "basla", rf"{_BEN}{_ARA} (?:moved|relocated){_YON} to (?P<y>.+)$"),
    (YASAMA, "degil", rf"{_BEN}{_ARA} (?:moved|relocated) (?:out of|away from|from) (?P<y>.+)$"),
    (YASAMA, "degil", rf"{_BEN}{_ARA} (?:moved out|moved away|moved|relocated)$"),
    (YASAMA, "belirsiz", rf"{_GIDECEK} (?:moving|relocating|move|relocate){_YON} to (?P<y>.+)$"),
    (YASAMA, "ayril", rf"{_BEN}{_ARA} (?:left|am leaving|m leaving|re leaving) (?P<y>.+)$"),
    (CALISMA, "degil", rf"{_BEN}{_ARA} (?:don t|do not|no longer|m not|am not)(?: \w+)? (?:work|working)\b.*?(?: (?:at|for) (?P<y>.+))?$"),
    (CALISMA, "hal", rf"{_BEN}{_ARA} work (?:\w+ )?(?:at|for) (?P<y>.+)$"),
    (CALISMA, "hal", rf"{_BEN} (?:m|am|re|are|ve|have){_ARA} working (?:at|for) (?P<y>.+)$"),
    (CALISMA, "basla", rf"{_BEN}{_ARA} (?:started|got|found|began|took)(?: (?:a|my|new|working|work|job|position|the))+ (?:at|for|with) (?P<y>.+)$"),
    (CALISMA, "basla", rf"{_BEN}{_ARA} joined (?P<y>.+)$"),
    (CALISMA, "belirsiz", rf"{_GIDECEK} (?:joining|join|starting(?: \w+)* at|start(?: \w+)* at) (?P<y>.+)$"),
    (CALISMA, "degil", rf"{_BEN}{_ARA} (?:quit|left|lost|changed|switched) (?:(?:my|our|the|that) )?(?:job|jobs|work|company)\b"),
    (CALISMA, "degil", rf"{_BEN}(?: (?:was|got|have|ve|been|just|recently))* (?:quit|resigned|retired|fired|laid off)\b"),
    (CALISMA, "ayril", rf"{_BEN}{_ARA} (?:left|quit) (?P<y>.+)$"),
)]
_SON = r"(?: (?:artik|simdi|nihayet|bile|bu arada))*$"
_TR = [(d, t, re.compile(k + _SON)) for d, t, k in (
    (YASAMA, "hal", r"(?P<y>\w+[dt][ae])(?: \w+)? (?:yasiyor|oturuyor)(?:um|uz)"),
    (YASAMA, "hal", r"^(?:benim )?(?:yasadig|oturdug)[iu]m (?:yer|sehir|il|ilce) (?:artik )?(?P<y>\w+(?: \w+)?)"),
    (YASAMA, "degil", r"(?:(?P<y>\w+[dt][ae]) )?(?:artik )?(?:yasamiyor|oturmuyor)(?:um|uz)"),
    (YASAMA, "belirsiz", r"(?P<y>\w+[ae]) (?:tasinma|yerlesme)d[iu][mk]"),
    (YASAMA, "basla", r"(?P<y>\w+[ae])(?: (?:geri|yeni|yeniden|tekrar))? (?:tasind|yerlest)[iu][mk]"),
    (YASAMA, "degil", r"(?:(?P<y>\w+[dt][ae]n) )?tasind[iu][mk]"),
    (YASAMA, "belirsiz", r"(?P<y>\w+[ae]) (?:tasin|yerles)(?:iyor(?:um|uz)|[ae]c[ae]g(?:im|iz))"),
    (YASAMA, "ayril", r"(?P<y>\w+[dt][ae]n) ayrild[iu][mk]"),
    (CALISMA, "hal", r"(?P<y>\w+[dt][ae]) calisiyor(?:um|uz)"),
    (CALISMA, "hal", r"^(?:benim )?calistig[iu]m (?:yer|sirket|firma|is ?yeri) (?:artik )?(?P<y>\w+(?: \w+)?)"),
    (CALISMA, "degil", r"(?:(?P<y>\w+[dt][ae]) )?(?:artik )?calismiyor(?:um|uz)"),
    (CALISMA, "basla", r"(?P<y>\w+[dt][ae]) (?:yeni )?(?:bir )?(?:ise|calismaya) (?:basla|gir)d[iu][mk]"),
    (CALISMA, "belirsiz", r"(?P<y>\w+[dt][ae]) (?:ise|calismaya) basl(?:iyor|ayac[ae]g)\w+"),
    (CALISMA, "degil", r"\b(?:isten (?:ayrild|cikt|cikarild|atild)|isi(?:mi)? birakt|istifa ett|emekli old|kovuld|is(?:imi)? degistird)[iu][mk]"),
    (CALISMA, "ayril", r"(?P<y>\w+[dt][ae]n) (?:ayrild|cikt|istifa ett)[iu][mk]"),
)]
#: olay yazıldığı sırada olmamış: hangi durumun daha yeni olduğu bilinmez
_ESKIDEN = re.compile(r"\b(?:(?:19|20)\d\d\w*|years? ago|last year|years back|when i was|as a (?:child|kid)|long ago|back then|used to|"
                      r"(?:yil|sene) once|gecen (?:yil|sene)|kucukken|cocukken|ogrenciyken|eskiden|zamaninda)\b")
#: "a new house", "yeni eve": bir yer adı değil; eski yerin sürüp sürmediği bilinmez
_YER_DEGIL = re.compile(r"^(?:a|an|my|our|another|this|that|his|her|their|new|bigger|smaller|there|here)\b"
                        r"|^(?:ev|daire|apartman|oda|site|mahalle|semt|bina|kat|ora|bura|sehr|yer|yurd)\w{0,5}$")
#: cümle başında olduğu için büyük yazılan, yer adının parçası olmayan sözler
_CUMLE_BASI = frozenset(("ben", "biz", "dun", "bugun", "artik", "simdi", "sonunda", "nihayet", "gecen", "evet", "aslinda", "yeni", "sonra"))
_SOZ = re.compile(r"\w+")
_EKLI = re.compile(r"\w+(?:['’]\w+)*")


@dataclass(frozen=True, slots=True)
class Olay:
    durum: str
    tur: str  # "hal" | "basla" | "degil" (bitti) | "ayril" (yeri tutarsa bitti) | "belirsiz"
    yer: str  # kullanıcının yazdığı gibi; yoksa ""
    cumle: str
    metin: str  # ikinci kişiyle; çevrilemiyorsa ""
    tr: bool


def sorusu(metin: str, soz: str) -> str | None:
    """Cümle ("where do I live?") ya da geçmişi soran cümlenin konusu ("where i live") hangi durumla ilgili?"""
    f = " ".join(_SOZ.findall(fold(soz or metin)))
    return next((d for d, k in _SORU.items() if k.search(f)), None)


def oku(metin: str, durum: str | None = None) -> list[Olay]:
    """Kullanıcının mesajındaki durum ve olaylar, yazıldığı sırayla."""
    from dal.dil.anlam import cumlecikler

    out: list[Olay] = []
    for c in cumlecikler(metin):
        ozne = ""
        for p in re.split(r"\s*[,:]\s+|\s+(?:ve|and|but|ama|because|çünkü)\s+", c):
            f = " ".join(_SOZ.findall(fold(p)))
            if re.match(_BEN + r"\b", f):
                ozne = p.split()[0] if fold(p.split()[0]) in ("i", "we") else "I"
            elif ozne and re.match(r"(?:moved|relocated|left|quit|joined|started|live|work|got|retired|resigned) ?", f):
                p = f"{ozne} {p}"  # "I left Ankara and moved to Izmir"
            o = _olay(p, metin, durum)
            if o is not None:
                out.append(o)
    return out


def _olay(p: str, metin: str, durum: str | None) -> Olay | None:
    for liste, tr in ((_EN, False), (_TR, True)):
        sozler = list((_EKLI if tr else _SOZ).finditer(p))  # Türkçede "İzmir'e" tek sözcüktür
        f = " ".join(re.sub("['’]", "", fold(m.group())) for m in sozler)
        for d, tur, kalip in liste:
            m = kalip.search(f) if durum in (None, d) else None
            if m is None:
                continue
            yer = ""
            if "y" in m.groupdict() and m.group("y"):
                i, j = f[: m.start("y")].count(" "), f[: m.end("y")].count(" ")
                if j < len(sozler):
                    while tr and i and sozler[i - 1].group()[0].isupper() and not re.search("['’]", sozler[i - 1].group()):
                        if i == 1 and fold(sozler[0].group()) in _CUMLE_BASI:
                            break
                        i -= 1  # "New York'ta", "Türk Telekom'da"
                    yer = p[sozler[i].start(): sozler[j].end()]
            if tur in ("hal", "basla") and _supheli(yer, f, metin, tr, m.group()):
                tur = "belirsiz"
            return Olay(d, tur, yer, p, _sen(p, tr), tr)
    return None


def _supheli(yer: str, f: str, metin: str, tr: bool, soz: str) -> bool:
    y = " ".join(_SOZ.findall(fold(yer)))
    if not y or _ESKIDEN.search(f) or (_YER_DEGIL.search(y) and not yer[0].isupper()):
        return True
    if re.search(r"\boturuyor|\byerlest", soz) and not (yer[0].isupper() or metin == metin.lower()):
        return True  # "koltukta oturuyorum" bir yerde yaşamak değildir
    ilk = _SOZ.findall(yer)
    buyuk = any(w[0].isupper() for w in ilk)
    # kullanıcı başka adları büyük yazarken bunu küçük yazdıysa bir yer adı olmayabilir ("moved to python")
    otekiler = [w for w in _SOZ.findall(metin)[1:] if w != "I" and w[0].isupper()]
    return not buyuk and bool(otekiler)


def _sen(p: str, tr: bool) -> str:
    from dal.dil.anlam import _you, sana_cevir

    p = p.strip(" ,.!")
    if tr:
        return sana_cevir(p) or ""
    return re.sub(r"\b(we|our|us)\b", lambda m: {"our": "your"}.get(m.group().lower(), "you"), _you(p), flags=re.I)


def _ayni_yer(a: str, b: str) -> bool:
    """"Ankara'dan" ile "Ankara'da", "Izmir now" ile "Izmir": ekler dışında ortak bir sözcük var mı?"""
    def kok(s: str) -> list[str]:
        return [w for w in _SOZ.findall(fold(s)) if len(w) > 3]

    def ayni(x: str, y: str) -> bool:
        n = min(len(x), len(y))
        k = next((i for i in range(n) if x[i] != y[i]), n)
        return k >= 4 and k >= n - 2

    return any(ayni(x, y) for x in kok(a) for y in kok(b))


def simdiki(olaylar: Iterable[tuple[float, Olay]]) -> tuple[tuple[float, Olay] | None, tuple[float, Olay] | None]:
    """Eskiden yeniye verilen olaylardan (geçerli durum, onu şüpheli kılan daha yeni olay). İkisi de olmayabilir."""
    hal: tuple[float, Olay] | None = None
    suphe: tuple[float, Olay] | None = None
    for x in olaylar:
        o = x[1]
        if o.tur in ("hal", "basla"):
            hal, suphe = x, None
        elif o.tur == "belirsiz" or not o.yer:
            suphe = x
        elif hal is None:
            suphe = x if o.tur == "degil" else suphe
        elif _ayni_yer(o.yer, hal[1].yer):
            suphe = x
    return hal, suphe


def yalin_yer(o: Olay) -> str:
    """"İzmir'e" → "İzmir". Ek kesme işaretiyle ayrılmamışsa ve nereden bölüneceği belli değilse ("hataya") boş."""
    if " " in o.yer and o.cumle.startswith(o.yer):
        return ""  # "New York'a" mı, "Temelli İzmir'e" mi: baştaki büyük harf cümle başından da olabilir
    m = re.match(r"^(.+)['’]\w+$", o.yer)
    if m:
        return m.group(1)
    m = re.match(r"^(\w*[^aeıioöuüAEIİOÖUÜy\W])[ea]$", o.yer) if o.tur == "basla" else None
    return m.group(1) if m else ""
