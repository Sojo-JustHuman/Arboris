"""Açıklama planı: Dal ne zaman, ne kadar açıklayacağına içerikten karar verir.

İlke: her cevapta destan değil, **gereken yerde açıklama**. Karar modele bırakılmaz; burada,
açık kurallarla verilir ve nedeni kaydedilir (``nedenler``). Planın her adımı doğrulanmış bir
olgudur: hesaplayıcıdan, dalların izinden ya da tersinden yapılan bağımsız bir denetimden gelir.
Söz modeli bu adımları kendi cümleleriyle anlatır; kalıp cevap da aynı adımları düz yazar.

**Yapıcı olumsuz cevap:** "olmaz" tek başına cevap değildir. Dal bir şeyi yapamadığında planın
``sonraki`` alanı, Dal'ın **gerçekten yapabileceği** bir sonraki adımı söyler (yapamayacağı bir
şeyi önermek de uydurmadır).

Uzunluk:

- ``kisa``: bilinen, tek adımlı, şaşırtıcı olmayan sonuç.
- ``orta``: çok adımlı ifade, kesirli (yuvarlanmış) sonuç, yaklaşık sonuç, tanımsız ya da sınır
  dışı sonuç, yeni ya da az sınanmış yöntem, kullanıcının yanlış iddiası, düzeltme, güven sorusu.
- ``ayrintili``: kullanıcı açıklama istedi ("nasıl", "neden", "anlat", "ayrıntılı") ya da bir
  önceki cevabı anlamadığını söyledi ("nasıl yani", "anlamadım").
- Kullanıcının sözü her zaman önce gelir: "kısaca" / "ayrıntılı"; kalıcı tercih ("bundan sonra
  hep kısa yaz") oturum boyunca tutulur.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.metin, interfaces, math.verifier
    Kullananlar: dil.sohbet
"""

from __future__ import annotations

import itertools
import math
import re
from dataclasses import asdict, dataclass, field
from fractions import Fraction
from typing import Any

from dal.dil.metin import fmt_number, fmt_question
from dal.interfaces import Answer, Method
from dal.math.verifier import compute

KISA, ORTA, AYRINTILI = "kisa", "orta", "ayrintili"
_SIRA = {KISA: 0, ORTA: 1, AYRINTILI: 2}

_KISA_ISTEK = re.compile(r"\b(kısaca|kısa kes|özetle|tek kelimeyle|sadece sonucu)\b", re.I)
_AYRINTI_ISTEK = re.compile(r"\b(ayrıntılı|detaylı|adım adım|uzun uzun|açıklar mısın|açıkla|anlat)", re.I)
#: bir önceki cevabı anlamadığını söyleyen kısa cümleler
GENISLET = re.compile(r"^\s*(nasıl yani|ne demek( bu)?|anlamadım|anlayamadım|yani\??|neden ki|niye ki|nasıl olur)"
                      r"\s*[?!.]*\s*$", re.I)
#: konusu söylenmemiş "daha çok anlat" istekleri: bir önceki cevap, hangi türden olursa olsun
DETAY = re.compile(
    r"^\s*(biraz\s+)?(daha\s+)?(detaylı|detayli|ayrıntılı|ayrintili|fazla|çok|uzun uzun|açık açık)?\s*"
    r"(açıkla(r mısın|yabilir misin|sana)?|aç(ar mısın|abilir misin|sana)|anlat(ır mısın|abilir misin|sana)?"
    r"|detaylandır(ır mısın)?|ayrıntı(ları)?( ver| verir misin)?|detay(ları)?( ver| verir misin)?)"
    r"(\s+(lütfen|biraz|bunu|şunu))?\s*[?!.]*\s*$",
    re.I,
)
#: kalıcı tercih: "bundan sonra hep kısa yaz", "her zaman ayrıntılı anlat"
TERCIH = re.compile(r"\b(bundan sonra|hep|her zaman|artık)\b.*\b(kısa|ayrıntılı|detaylı|uzun)\b", re.I)


@dataclass(frozen=True)
class UzunlukTercihi:
    """Niyet: kalıcı uzunluk tercihi ("bundan sonra hep kısa yaz")."""

    uzunluk: str


@dataclass
class Plan:
    uzunluk: str = KISA
    nedenler: list[str] = field(default_factory=list)
    adimlar: list[str] = field(default_factory=list)  # her biri doğrulanmış bir olgu
    sonraki: str | None = None  # Dal'ın gerçekten yapabileceği bir sonraki adım

    def yukselt(self, uzunluk: str, neden: str) -> None:
        if _SIRA[uzunluk] > _SIRA[self.uzunluk]:
            self.uzunluk = uzunluk
        if neden not in self.nedenler:
            self.nedenler.append(neden)

    def json(self) -> dict[str, Any]:
        return {k: v for k, v in asdict(self).items() if v}


def tercih_oku(metin: str) -> str | None:
    """Kalıcı uzunluk tercihi: ``kisa`` / ``ayrintili`` ya da None."""
    m = TERCIH.search(metin)
    if not m:
        return None
    return KISA if m.group(2).lower() == "kısa" else AYRINTILI


def _sayi(v: Any) -> str:
    return fmt_number(v)


def _tam_kesir(op: str, a: int, b: int) -> Fraction | None:
    """İki tam sayının bölme ya da üs alma sonucunun tam (kesir) değeri; başka işlemde ya da hesaplanamıyorsa None."""
    try:
        if op == "/" and b != 0:
            return Fraction(a, b)
        if op == "^" and a != 0 and -64 <= b < 0:
            return Fraction(a) ** b
    except (ArithmeticError, ValueError):
        return None
    return None


def _yuvarlandi(v: float, tam: Fraction) -> bool:
    """Ekranda gösterilen değer (``fmt_number``: en çok 10 anlamlı basamak) tam değerden farklı mı?"""
    gosterilen = f"{v:.10g}"
    try:
        return Fraction(gosterilen) != tam
    except ValueError:
        return True


def _ters_denetim(op: str, a: Any, b: Any, v: Any) -> str | None:
    """Sonucu bağımsız olarak tersinden denetler; tutarsa cümlesini döndürür."""
    try:
        if op == "+":
            geri, cumle = compute("-", v, b), f"{fmt_question('-', v, b)} = {_sayi(a)}"
        elif op == "-":
            geri, cumle = compute("+", v, b), f"{fmt_question('+', v, b)} = {_sayi(a)}"
        elif op == "*" and b != 0:
            geri, cumle = compute("/", v, b), f"{fmt_question('/', v, b)} = {_sayi(a)}"
        elif op == "/" and isinstance(v, (int, float)) and float(v).is_integer():
            geri, cumle = compute("*", v, b), f"{fmt_question('*', v, b)} = {_sayi(a)}"
        else:
            return None
    except (ArithmeticError, TypeError, ValueError):
        return None
    if geri is None or not math.isclose(float(geri), float(a), rel_tol=1e-9, abs_tol=1e-9):
        return None
    return f"tersinden denetim: {cumle}"


def _yontem_cumlesi(c: Answer) -> str:
    if c.method is Method.CALISTIRMA:
        return "doğrulayıcıyla doğrudan hesapladım"
    if c.method is Method.HAFIZA:
        return "hafızamdan okudum"
    if c.method is Method.YONTEM:
        return "bildiğim bir yöntemle küçük olgulara indirerek buldum"
    if c.method is Method.BIRLESIM:
        return "yakın olgulardan birleştirerek buldum"
    if c.method is Method.KALIP:
        return "genel bir kalıptan buldum"
    return str(c.method)


def _yeni_yontem(c: Answer) -> bool:
    """Cevap henüz az sınanmış bir yöntemden mi geldi (izde 'deneme' ya da az kanıt)."""
    return c.method in (Method.YONTEM, Method.BIRLESIM, Method.KALIP) and any(
        t.step in ("deneme", "kalıp denemesi", "aday") for t in c.trace)


def hesap_adimlari(cevaplar: list[Answer], ayrintili: bool) -> tuple[list[str], list[tuple[str, str]]]:
    """(adımlar, yükseltme nedenleri). Adımlar yalnızca doğrulanmış olgulardır."""
    adim: list[str] = []
    neden: list[tuple[str, str]] = []
    gecerli = [c for c in cevaplar if c.question.op in "+-*/^" and len(c.question.args) == 2]
    if len(gecerli) > 1:
        neden.append((ORTA, "çok adımlı ifade"))
        if len(gecerli) <= EN_COK_ADIM:
            adim += [f"{fmt_question(c.question.op, *c.question.args)} = {_sayi(c.value)}" for c in gecerli
                     if c.value is not None]
        else:
            adim += uzun_ifade_ozeti(gecerli)
    for c in gecerli[-1:]:
        a, b = c.question.args
        v = c.value
        if v is None:
            neden.append((ORTA, "sonuç tanımsız ya da sınır dışı"))
            continue
        if len(gecerli) == 1:
            adim.append(f"{fmt_question(c.question.op, a, b)} = {_sayi(v)}")
        if isinstance(v, float) and not v.is_integer() and all(isinstance(x, int) for x in (a, b)):
            tam = _tam_kesir(c.question.op, a, b)
            if tam is not None and _yuvarlandi(v, tam):
                neden.append((ORTA, "kesirli sonuç yuvarlanarak gösterildi"))
                adim.append(f"gösterilen değer yuvarlandı; kesir olarak {_sayi(tam.numerator)}/{_sayi(tam.denominator)}")
        if not c.exact:
            neden.append((ORTA, "sonuç yaklaşık"))
            adim.append("bu sonuç yaklaşık")
        if _yeni_yontem(c):
            neden.append((ORTA, "yeni ya da az sınanmış yöntem"))
        if ayrintili or any(n == ORTA for n, _ in neden):
            adim.append(_yontem_cumlesi(c))
            ters = None if any(x.startswith("gruplayarak") for x in adim) else _ters_denetim(c.question.op, a, b, v)
            if ters:
                adim.append(ters)
    return adim, neden


EN_COK_ADIM = 6  # bundan uzun ifadelerde adımlar tek tek sayılmaz, yapı özetlenir


def _zincir(cevaplar: list[Answer]) -> tuple[str, list[Any]] | None:
    """Ardışık aynı işlem zinciri mi (((a+b)+c)+d…)? Öyleyse (işlem, terimler)."""
    op = cevaplar[0].question.op
    terimler = list(cevaplar[0].question.args)
    for onceki, c in itertools.pairwise(cevaplar):
        a, b = c.question.args
        if c.question.op != op or onceki.value is None or a != onceki.value:
            return None
        terimler.append(b)
    return op, terimler


def uzun_ifade_ozeti(cevaplar: list[Answer]) -> list[str]:
    """Uzun ifadeyi adım adım saymadan açıklar: aynı terimleri gruplar ve gruplanmış hâli
    bağımsız olarak yeniden hesaplayıp denetler. Zincir değilse ilk ve son adımları gösterir."""
    son = cevaplar[-1].value
    z = _zincir(cevaplar)
    if z is not None and z[0] == "+" and son is not None:
        _, terimler = z
        sayac: dict[Any, int] = {}
        for t in terimler:
            sayac[t] = sayac.get(t, 0) + 1
        gruplar = sorted(sayac.items(), key=lambda kv: -kv[1])
        # gruplamak ancak gerçekten kısaltıyorsa anlamlı ("1 tane 1, 1 tane 2…" açıklama değildir)
        if len(gruplar) <= 4 and len(terimler) >= 2 * len(gruplar):
            tanim = ", ".join(f"{n} tane {_sayi(v)}" for v, n in gruplar)
            out = [f"{len(terimler)} terimli toplam: {tanim}"]
            parcalar: list[Any] = []
            yazim: list[str] = []
            for v, n in gruplar:
                p = compute("*", v, n) if n > 1 else v
                if p is None:
                    return out
                parcalar.append(p)
                if n > 1:
                    yazim.append(f"{_sayi(n)} × {_sayi(v)} = {_sayi(p)}")
            toplam: Any = parcalar[0]
            for p in parcalar[1:]:
                yeni = compute("+", toplam, p)
                if yeni is None:
                    return out
                yazim.append(f"{_sayi(toplam)} + {_sayi(p)} = {_sayi(yeni)}")
                toplam = yeni
            if math.isclose(float(toplam), float(son), rel_tol=1e-9, abs_tol=1e-9):
                out.append("gruplayarak denetim: " + ", ".join(yazim))
            return out
    ilk = [f"{fmt_question(c.question.op, *c.question.args)} = {_sayi(c.value)}" for c in cevaplar[:2]]
    sonuncu = cevaplar[-1]
    return [*ilk, f"… ({len(cevaplar) - 3} adım daha) …",
            f"{fmt_question(sonuncu.question.op, *sonuncu.question.args)} = {_sayi(sonuncu.value)}"]


def plan_kur(metin: str, niyet: Any, cevaplar: list[Answer], *, tercih: str | None = None,
             genislet: bool = False, anlamadim_nedeni: str = "", sayilar: list[Any] | None = None,
             son_var: bool = False) -> Plan:
    """Bir cevabın açıklama planı. ``niyet`` anlaşılan niyettir (sınıf adına bakılır)."""
    p = Plan()
    ad = type(niyet).__name__
    if ad in ("Iddia",):
        p.yukselt(ORTA, "kullanıcının iddiası denetlendi")
    elif ad in ("Duzeltme",):
        p.yukselt(ORTA, "düzeltme")
    elif ad in ("Guven",):
        p.yukselt(ORTA, "güven sorusu")
    elif ad == "Acikla":
        p.yukselt(AYRINTILI, "açıklama istendi")
    if genislet:
        p.yukselt(AYRINTILI, "önceki cevap anlaşılmadı")
    if _AYRINTI_ISTEK.search(metin):
        p.yukselt(AYRINTILI, "ayrıntı istendi")
    adim, neden = hesap_adimlari(cevaplar, ayrintili=p.uzunluk != KISA)
    for u, n in neden:
        p.yukselt(u, n)
    p.adimlar = adim
    if ad == "Anlamadim":
        p.sonraki = _anlamadim_sonraki(anlamadim_nedeni, sayilar or [], son_var)
    elif cevaplar and cevaplar[-1].value is None:
        p.sonraki = _yok_sonraki(cevaplar[-1])
    # kullanıcının sözü önce gelir
    if _KISA_ISTEK.search(metin):
        p.uzunluk, p.nedenler = KISA, ["kısa istendi"]
    elif tercih and not _AYRINTI_ISTEK.search(metin) and not genislet:
        if tercih == KISA and p.uzunluk != KISA and ad != "Acikla":
            p.uzunluk, p.nedenler = KISA, ["kalıcı tercih: kısa"]
        elif tercih == AYRINTILI:
            p.yukselt(AYRINTILI, "kalıcı tercih: ayrıntılı")
    if p.uzunluk == KISA:
        p.adimlar = p.adimlar[:1]
    return p


def _anlamadim_sonraki(neden: str, sayilar: list[Any], son_var: bool) -> str:
    if "önceki bir sonuç yok" in neden or "daha önce bir sonuç yok" in neden:
        return "önce bir hesap sor; sonra “bunun yarısı” gibi ona dönebilirsin"
    if "birden çok işlem" in neden:
        return "işlemi sembollerle ve parantezle yazarsan, örneğin “(8 * 2) - 5”, sırasından emin olurum"
    if len(sayilar) >= 2:
        a, b = sayilar[0], sayilar[1]
        return (f"bu sayılarla hangi işlemi yapmamı istediğini söylersen hesaplarım, örneğin "
                f"“{_sayi(a)} artı {_sayi(b)} kaç?” ya da “{_sayi(a)} eksi {_sayi(b)} kaç?”")
    return "hesap sorabilir, “nasıl buldun?” ya da “ne yapabiliyorsun?” diyebilirsin"


def _yok_sonraki(c: Answer) -> str | None:
    if c.method is Method.BILMIYORUM:
        return "“hesaplayabilirsin” dersen hesaplarım"
    op = c.question.op
    if len(c.question.args) == 2:
        a, b = c.question.args
        if op == "/" and b == 0:
            return "paydayı sıfırdan farklı bir sayı yaparsan hesaplarım"
        if op == "^" and isinstance(a, (int, float)) and abs(a) > 1:
            return "daha küçük bir üsle sorarsan hesaplarım (sonuç en çok yaklaşık 308 basamaklı olabilir)"
    return None


def plan_metni(p: Plan, govde: str) -> str:
    """Kalıp cevaba planın, gövdede olmayan adımlarını ve önerisini ekler."""
    ekler = [a for a in (p.adimlar if p.uzunluk != KISA else []) if a not in govde]
    satirlar = [govde]
    if ekler:
        satirlar.append("Ayrıntı: " + "; ".join(ekler) + ".")
    if p.sonraki:
        satirlar.append(f"İstersen: {p.sonraki}.")
    return "\n".join(satirlar)
