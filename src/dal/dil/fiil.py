"""Fiili kök ve eklerinden çözer: bir sözün istek olup olmadığını söyleyişten değil, eklerin anlamından çıkarır.

"yapar mısın", "yapabiliyor musun", "yapıversen", "yapmanı isterdim" tek tek yazılmaz. Türkçe fiil ekleri belli bir
sırayla gelir (kök · çatı · -iver · yeterlik · olumsuzluk · kip · kişi · soru); çözülen eklerden tek bir kural karar
verir: karşımdakine (sana) yönelik, geçmişte kalmamış ve olumsuz emir olmayan fiil bir istektir. Aynı kural her kökte
geçerlidir. Kökün **ne demek** olduğunu ekler söylemez: bilinmeyen kök kullanıcıya sorulur ve öğrenilir
(``Dal._fiil_sor``); öğrenilen kök her ekle tanınır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.metin
    Kullananlar: dil.sohbet, kod.cumle_cevap
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass

from dal.dil.metin import fold, tr_lower

#: baştan bilinen "program yap" kökleri; ötekiler kullanıcıdan öğrenilir
YAPAN = {"yap": "yap", "yaz": "yaz", "olustur": "yap", "kodla": "yap", "gelistir": "yap", "hazirla": "yap"}
_ISTE = {"iste": "iste"}
_BASKA = {"oyna": "oyna"}  # anlamı bilinen ama "yap" demek olmayan kök: sorulmaz

_SEN = r"s[iu]n(?:[iu]z)?|yd[iu]n(?:[iu]z)?"
_EKLER = re.compile(
    r"(?P<edilgen>[iu]?l(?=[iu]|[aei]?[bmr]|s))?"
    r"(?P<iver>y?[iu]ver)?"
    r"(?:(?P<yeter>y?[ae]bil)|(?P<yetmez>y?[ae](?=m[ae]|m[iu]yor)))?"
    r"(?P<olumsuz>m[ae](?!n[iu]|l[iu]|k)|m(?=[iu]yor))?"
    r"(?:(?P<genis>(?:[aeiu]?r|z)(?=$| |l[ae]r|[iu]m|[iu]z|s[iu]n|s[ae]n|d[iu]|m[iu]))|(?P<simdi>[iu]?yor)|(?P<gelecek>y?[ae]c[ae][kg])"
    r"|(?P<gecmis>[dt][iu](?=$|[mnk ]|l[ae]r)|m[iu]s)|(?P<sana>s[ae]n[ae])|(?P<lim>y?[ae]l[iu]m)|(?P<sart>s[ae](?=n))"
    r"|(?P<adfiil>m[ae](?=n))|(?P<yapmaya>m[ae]y[ae](?=$))|(?P<mastar>m[ae]k?|y?[iu]p|[dt][iu][kg]\w*|y?[ae]n)(?=$)|(?P<emir>(?:y?[iu]n(?:[iu]z)?|s[iu]n)?(?=$| m[iu]$)))"
    r"(?P<kosul>s[ae]n(?:[iu]z)?)?"
    r"(?P<gecmisti>d[iu](?=[mnk]?$))?"
    r"(?P<kisi>[iu]m|[iu]z|m|k|s[iu]n(?:[iu]z)?|n(?:[iu]z)?[iu]?|l[ae]r)?"
    r"(?P<soru> ?m[iu](?P<soru_kisi>" + _SEN + r"|y[iu]m|y[iu]z)?)?")
_EK_BASI = re.compile(r"(?:s[ae]n[ae]|y?[ae]l[iu]m|y?[iu]ver|r?s[ae]n(?:[iu]z)?|m[iu]s[iu]n(?:[iu]z)?|[iu]n(?:[iu]z)?)$")
_SORU = re.compile(r"m[iu](?:" + _SEN + r"|y[iu]m|y[iu]z)?")
_GEREK = re.compile(r"(?:ist|rica|lazim|gerek|bekl|dile|mumkun)\w*")
_SORAN = frozenset("kim neden nicin niye nasil nerede kac hangi".split())  # noqa: SIM905
#: istenen şeyin bir program olduğunu gösteren adlar
_PROGRAM = re.compile(r"(?:oyun|uygulama|program|site|bot|arayuz|script|betik|kod|fonksiyon)(?:c[iu][kg])?"
                      r"(?:l[ae]r)?(?:[iu]n|s?[iu]|[iu]m)?(?:n?[iu]|n?[dt][ae]n)?")
_KUYRUK = frozenset("lutfen hadi bana bi bir acaba simdi hemen benim icin ya kanka sana zahmet rica ederim ediyorum artik".split())  # noqa: SIM905


@dataclass(frozen=True)
class Fiil:
    kok: str
    ekler: Mapping[str, str | None]

    @property
    def olumsuz(self) -> bool:
        return bool(self.ekler["olumsuz"] or self.ekler["yetmez"])

    def istek_mi(self, sonraki: str = "") -> bool:
        """Eklere göre karşımdakinden bir şey yapmasını istiyor mu?"""
        e = self.ekler
        if e["gecmis"] or e["mastar"]:
            return False
        if e["yapmaya"]:  # "yapmaya ne dersin"
            return not self.olumsuz and sonraki == "ne"
        if e["adfiil"]:  # "yapmanı istiyorum", "yapman lazım"
            return not self.olumsuz and bool((e["kisi"] or "").startswith("n")) and bool(_GEREK.fullmatch(sonraki))
        if e["soru"]:
            sana = bool(e["soru_kisi"]) and not re.fullmatch(r"y[iu][mz]", e["soru_kisi"])  # type: ignore[arg-type]
            if e["genis"] or e["gelecek"] or (e["simdi"] and (e["yeter"] or e["yetmez"])):
                return sana or bool(e["edilgen"])  # "yapar mısın", "yapamaz mısın", "yapılabilir mi"
            return bool(e["lim"])  # "yapalım mı"
        if self.olumsuz:
            return False
        return bool(e["sana"] or e["kosul"] or e["lim"] or e["sart"] or (e["emir"] is not None and not e["kisi"]))


def _kokler(kok: str) -> Iterator[str]:
    yield kok
    if kok[-1] in "ae":  # "kodla" → "kodluyor"
        yield kok[:-1] + "i"
        yield kok[:-1] + "u"


def coz(soz: str, kokler: Mapping[str, str]) -> Fiil | None:
    """Sadeleştirilmiş söz (soru eki ayrı yazıldıysa boşlukla) bilinen köklerden birinin çekimi mi?"""
    for kok in sorted(kokler, key=len, reverse=True):
        for k in _kokler(kok):
            if soz.startswith(k) and (m := _EKLER.fullmatch(soz[len(k):])) and (k == kok or m.group("simdi")):
                return Fiil(kok, m.groupdict())
    return None


def bilinmeyen_kok(soz: str) -> str | None:
    """Kökünü bilmediğim bir istek fiili: ekleri çözülüyorsa geriye kalan köktür ("tasarlar misin" → "tasarla")."""
    if " " not in soz and not _EK_BASI.search(soz):
        cekimli = any((m := _EKLER.fullmatch(soz[i:])) is not None and (m.group("gecmis") or m.group("simdi"))
                      for i in range(2, len(soz)))  # "kapattim", "kullanmiyorum": anlatım, istek değil
        return soz if len(soz) > 2 and not cekimli and not re.search(r"m[ae](?:m|y[iu]z)$", soz) else None  # yalın emir: "tasarla"
    for i in range(2, len(soz) + 1):
        kok, kalan = soz[:i], soz[i:]
        m = _EKLER.fullmatch(kalan) if " " not in kok and re.search(r"[aeiou]", kok) else None
        if m is None or not Fiil(kok, m.groupdict()).istek_mi() or (
                m.group("edilgen") or (m.group("soru_kisi") and m.group("kisi"))):
            continue
        return kok + kalan[0] if kok[-1] == "l" and kalan[:1] in ("a", "e") else kok  # -la/-le kökün parçasıdır
    return None


@dataclass(frozen=True)
class Istek:
    """Bir şeyin yapılmasını isteyen cümle."""

    nesne: str  # istenen şey, kullanıcının sözleriyle: "bana sayı tahmin oyunu"
    fiil: str  # "yap", "yaz"; kök bilinmiyorsa ""
    kok: str = ""  # bilinmeyen kök: anlamı kullanıcıya sorulur

    @property
    def sade(self) -> str:
        return f"{self.nesne} {self.fiil or 'yap'}"


def _sozler(metin: str) -> list[tuple[str, str]]:
    asil = re.findall(r"\w+(?:['’-]\w+)*", tr_lower(metin))
    return [(a, fold(a).replace("’", "'")) for a in asil]


def program_adi_mi(f: str) -> bool:
    return bool(_PROGRAM.fullmatch(f))


def istek(metin: str, ogrenilen: Mapping[str, str] | None = None, sor: bool = False) -> Istek | None:
    """Cümle bir şey yapmamı istiyorsa istenen şey ve fiil. ``sor``: bilinmeyen kökler de döner (anlamı sorulacak)."""
    if re.search(r"[\"“”\n:;]|->|[.,!?]\s*\w", metin.strip()):
        return None  # birden çok cümle ya da tarif: onu tarif okuyucu okur
    s = _sozler(metin)
    f = [b for _, b in s]
    if not f or any(x in _SORAN for x in f):
        return None
    kokler = {**YAPAN, **(ogrenilen or {})}
    adli = any(program_adi_mi(x) for x in f)
    for i in range(len(f) - 1, -1, -1):
        son = i + 2 if i + 1 < len(f) and _SORU.fullmatch(f[i + 1]) else i + 1
        soz, sonraki = " ".join(f[i:son]), f[son] if son < len(f) else ""
        fiil = coz(soz, kokler)
        if fiil is None or (program_adi_mi(f[i]) and not (" " in soz and fiil.istek_mi())):
            if adli and (w := coz(soz, _ISTE)) is not None and not w.olumsuz and (w.ekler["kisi"] or "") in ("um", "im", "m") and (
                    i and program_adi_mi(f[i - 1])):
                return Istek(" ".join(a for a, _ in s[:i]), "yap")  # "… oyunu istiyorum"
            continue
        if not fiil.istek_mi(sonraki):
            return None  # asıl fiil istek değil: "dün oyun yaptım", "oyun yapma"
        kalan = [a for a, b in s[son:] if b not in _KUYRUK and not _GEREK.fullmatch(b)]
        nesne = [a for a, _ in s[:i]] + ([] if any(program_adi_mi(x) for x in f[:i]) else kalan)  # "yapar mısın bana sayı tahmin oyunu"
        return Istek(" ".join(nesne), kokler[fiil.kok]) if nesne else None
    if adli and f[-1] in ("lazim", "gerek") and len(f) > 1 and program_adi_mi(f[-2]):
        return Istek(" ".join(a for a, _ in s[:-1]), "yap")
    return _sorulacak(s, f) if sor and adli else None


def _sorulacak(s: list[tuple[str, str]], f: list[str]) -> Istek | None:
    """Program adı var ama fiilini bilmiyorum ya da fiil yok: "sayı tahmin oyunu tasarlar mısın", "sayı tahmin oyunu"."""
    ad = max(i for i, x in enumerate(f) if program_adi_mi(x))
    kalan = [i for i in range(ad + 1, len(f)) if f[i] not in _KUYRUK]
    nesne = " ".join(a for a, _ in s[:ad + 1])
    if not kalan:
        return Istek(nesne, "") if ad else None
    if len(kalan) > 2 or (len(kalan) == 2 and not _SORU.fullmatch(f[kalan[1]])):
        return None
    kok = bilinmeyen_kok(" ".join(f[i] for i in kalan))
    if coz(" ".join(f[i] for i in kalan), _BASKA) is not None:
        return None
    return Istek(nesne, "", kok) if kok and not re.search(r"l[ae]r[iu]?$", kok) else None


__all__ = ["YAPAN", "Fiil", "Istek", "bilinmeyen_kok", "coz", "istek", "program_adi_mi"]
