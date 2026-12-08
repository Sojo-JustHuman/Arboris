"""Belgeden öğrenilmiş formüllerle soru cevaplamak.

Arboris bir belgeden formül öğrendiğinde (``dal.bilgi.ogren``), formüldeki sembollerin **ne anlama geldiğini**
de aynı belgeden okur ("Bir fotonun enerjisi E = h f", "f frekanstır", "where p is momentum"). Böylece:

* "fotonun enerjisi nasıl hesaplanır?" → formülü, sembollerin anlamını ve kaynağını söyler;
* "frekansı 5 × 10¹⁴ Hz olan fotonun enerjisi kaç?" → değerleri yerine koyup **kendisi hesaplar**; belgenin
  sabitlerini (ör. Planck sabiti) kullanır, birimleri denetler ve "nasıl buldum"u kaynağıyla yazar.

Yalnızca **doğrulanmış** formüllerle hesap yapılır (kitabın kendi örneğiyle tutmuş olanlar). Doğrulanmamış
bir formül varsa bu açıkça söylenir ve onunla hesap yapılmaz.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: arayuz.dallar, bilgi.ogren
    Kullananlar: bilgi.ogren, dil.sohbet
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

from dal.bilgi.ogren import _SAYI, BOS, Boyut, birim_coz, boyut_hesapla, guzel, hesapla, sayi_coz

_DUR = {"ve", "ile", "bir", "bu", "olan", "the", "is", "a", "an", "of", "where", "and", "here", "burada", "its", "için",
        "ise", "değeri", "value", "yani", "for", "get", "we", "gives", "then", "thus", "so", "olur", "bulunur",
        "eşittir", "equals", "çözüm", "solution", "örnek", "example", "are", "be", "by", "to", "with", "from"}
_KOPULA = re.compile(r"(?:dır|dir|dur|dür|tır|tir|tur|tür)$")
_SORU = re.compile(r"nasıl|hesapla|kaç|formül|nedir|ne olur|bul\b|bulunur|what|how|calculate|formula|compute",
                   re.IGNORECASE)
_JETON = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşüÂâÎîÛû]+")


def _kucuk(s: str) -> str:
    return s.replace("I", "ı").replace("İ", "i").casefold()


def eslesir(a: str, b: str) -> bool:
    """Türkçe ekleri hesaba katan gevşek eşleşme: "enerji" ~ "enerjisi", "frekans" ~ "frekansı"."""
    a, b = _kucuk(a), _kucuk(b)
    kisa, uzun = (a, b) if len(a) <= len(b) else (b, a)
    return len(kisa) >= 4 and uzun.startswith(kisa) and len(uzun) - len(kisa) <= 4


def anlamlari_cikar(paragraflar: Iterable[str], semboller: set[str]) -> dict[str, list[str]]:
    """Belgedeki metinden sembol → ad listesi ("E" → ["enerjisi"], "h" → ["planck sabiti", "sabiti"])."""
    out: dict[str, list[str]] = {}

    def ekle(s: str, ad: str) -> None:
        ad = ad.strip()
        ad = ad[: len(ad) - len(m.group(0))] if (m := _KOPULA.search(_kucuk(ad))) else ad
        k = _kucuk(ad)
        if len(k) >= 3 and k not in _DUR and s in semboller and k not in map(_kucuk, out.setdefault(s, [])):
            out[s].append(ad if ad[:1].isupper() and " " in ad else k)

    sem = "|".join(re.escape(s) for s in sorted(semboller, key=len, reverse=True))
    if not sem:
        return {}
    once = re.compile(rf"([A-Za-zÇĞİÖŞÜçğıöşü]+)(?:\s+([A-Za-zÇĞİÖŞÜçğıöşü]+))?\s+({sem})\s*=")
    sonra_tr = re.compile(rf"(?<![\w])({sem})\s+([A-Za-zçğıöşü]+?)(?:dır|dir|dur|dür|tır|tir|tur|tür)\b")
    sonra_en = re.compile(rf"(?<![\w])({sem})\s+is\s+(?:the\s+|a\s+|an\s+)?([A-Za-z]+(?:\s+length)?)")
    parantez = re.compile(rf"([A-Za-zÇĞİÖŞÜçğıöşü]+)\s*\(\s*({sem})\s*\)")
    for p in paragraflar:
        for m in once.finditer(p):
            bir, iki, s = m.group(1), m.group(2), m.group(3)
            son = iki if iki and _kucuk(iki) not in _DUR else bir
            ekle(s, son)
            if iki and bir[:1].isupper() and _kucuk(bir) not in _DUR:
                ekle(s, f"{bir} {iki}")
        for m in sonra_tr.finditer(p):
            ekle(m.group(1), m.group(2))
        for m in sonra_en.finditer(p):
            ekle(m.group(1), m.group(2))
        for m in parantez.finditer(p):
            ekle(m.group(2), m.group(1))
    return out


def _deger_birim(metin: str, bas: int) -> tuple[float, Boyut | None, str] | None:
    """``bas`` konumundaki sayıyı ve ardından gelen birimi okur: (SI değer, boyut, yazılış)."""
    m = _SAYI.match(metin, bas)
    if not m or not m.group(0).strip():
        return None
    deger = sayi_coz(m)
    kalan = metin[m.end():]
    sozcukler = re.match(r"((?:\s*[·⋅/]?\s*[A-Za-zΩμµÅ]+(?:\^?[-−⁻]?[0-9⁰¹²³⁴⁵⁶⁷⁸⁹]+)?){0,4})", kalan)
    parcalar = (sozcukler.group(1) if sozcukler else "").split()
    while parcalar:
        b = birim_coz(" ".join(parcalar))
        if b:
            return deger * b[0], b[1], (m.group(0) + " " + " ".join(parcalar)).strip()
        parcalar = parcalar[:-1]
    return deger, None, m.group(0).strip()


def _sorudaki_degerler(metin: str, anlamlar: dict[str, list[str]], semboller: list[str]
                       ) -> dict[str, tuple[float, Boyut | None, str]]:
    out: dict[str, tuple[float, Boyut | None, str]] = {}
    for s in semboller:  # açık atama: "f = 5e14 Hz"
        m = re.search(rf"(?<![\w]){re.escape(s)}\s*=\s*", metin)
        if m:
            d = _deger_birim(metin, m.end())
            if d:
                out[s] = d
    for m in _SAYI.finditer(metin):  # adla: "frekansı 5 × 10^14 Hz"
        if not m.group(0).strip() or not re.match(r"[-−–]?\s*\d", m.group(0)):
            continue
        once = _JETON.findall(metin[:m.start()])
        if not once:
            continue
        son = once[-1]
        for s in semboller:
            if s not in out and any(eslesir(son, ad) for ad in anlamlar.get(s, [])):
                d = _deger_birim(metin, m.start())
                if d:
                    out[s] = d
                break
    return out


def _ad(s: str, anlamlar: dict[str, list[str]]) -> str:
    """Gösterilecek ad: çok sözcüklüyse o ("Planck sabiti"), değilse en kısa kök ("frekansı" yerine "frekans");
    iyelik eki atılır ("enerjisi" → "enerji")."""
    adlar = anlamlar.get(s) or []
    if not adlar:
        return s
    cok = [a for a in adlar if " " in a]
    if cok:
        return cok[0]
    ad = min(adlar, key=len)
    if len(ad) > 5 and _kucuk(ad).endswith(("sı", "si", "su", "sü")):
        ad = ad[:-2]
    return ad


def cevapla(metin: str, ogrenilenler: list[dict[str, Any]], dil: str = "tr") -> str | None:
    """Mesaj belgeden öğrenilmiş bir formülle ilgiliyse cevap; değilse None."""
    from dal.arayuz.dallar import _sayi_yaz, _si_birim

    en = dil == "en"
    if not _SORU.search(metin):
        return None
    jetonlar = _JETON.findall(metin)
    adaylar = []
    for o in ogrenilenler:
        if o["tur"] != "formul":
            continue
        an = o["veri"].get("anlamlar") or {}
        sol = o["veri"]["sol"]
        if any(eslesir(j, ad) for j in jetonlar for ad in an.get(sol, [])):
            adaylar.append(o)
    if not adaylar:
        return None
    dogru = [o for o in adaylar if o["durum"] == "dogrulandi"]
    if not dogru:
        o = adaylar[0]
        return (f"In ‘{o['belge_ad']}’ there is a formula for this, {o['metin']}, but I couldn't verify it against the "
                "book's own worked example, so I won't calculate with it." if en else
                f"‘{o['belge_ad']}’ içinde bunun için bir formül geçiyor, {o['metin']}, ama kitabın kendi örneğiyle "
                "doğrulayamadım; o yüzden onunla hesap yapmıyorum.")
    sabitler = {x["veri"]["sembol"]: x for x in ogrenilenler if x["tur"] == "sabit"}
    secim = None
    for o in dogru:
        v = o["veri"]
        an = v.get("anlamlar") or {}
        from dal.bilgi.ogren import semboller as semb

        sag = semb(v["sag"])
        verilen = _sorudaki_degerler(metin, an, sag)
        eksik = [s for s in sag if s not in verilen and s not in sabitler]
        if secim is None or len(eksik) < len(secim[3]):
            secim = (o, an, verilen, eksik, sag)
    assert secim is not None
    o, an, verilen, eksik, sag = secim
    v = o["veri"]
    sol = v["sol"]
    yer = f"‘{o['belge_ad']}’, paragraph {o['sira']}" if en else f"‘{o['belge_ad']}’, {o['sira']}. paragraf"
    ornek = v.get("ornek") or {}
    fark = f"{100 * ornek.get('fark', 0):.1f}"
    dogrulama = (f"I had verified this formula against the book's own worked example (difference {fark}%)." if en else
                 f"Bu formülü kitabın kendi çözümlü örneğiyle doğrulamıştım (fark %{fark.replace('.', ',')}).")
    tanim = ", ".join(f"{s}: {_ad(s, an)}" + (f" ({sabitler[s]['metin'].split('=', 1)[1].strip()})"
                                             if s in sabitler else "") for s in [sol, *sag])
    if eksik or not verilen:
        istek = ", ".join(f"{s} = …" for s in (eksik or sag if not verilen else eksik))
        return (f"From what I learned in {yer}: {sol} = {guzel(v['sag'])} ({tanim}). {dogrulama} "
                f"Give me the values and I'll calculate it: {istek}" if en else
                f"{yer} içinden öğrendiğime göre: {sol} = {guzel(v['sag'])} ({tanim}). {dogrulama} "
                f"Değerleri verirsen hesaplarım: {istek}")
    degerler = {s: verilen[s][0] if s in verilen else float(sabitler[s]["veri"]["si"]) for s in sag}
    boyutlar: dict[str, Boyut] = {}
    for s in sag:
        b = verilen[s][1] if s in verilen else tuple(sabitler[s]["veri"]["boyut"])
        if b is not None:
            boyutlar[s] = b
    try:
        sonuc = hesapla(v["sag"], degerler)
    except (ZeroDivisionError, OverflowError, ValueError):
        return None
    boyut = boyut_hesapla(v["sag"], boyutlar) if len(boyutlar) == len(sag) else None
    birim = _si_birim(boyut) if boyut is not None and boyut != BOS else ""
    kullanilan = [f"{s + ' = ' + verilen[s][2] if s in verilen else sabitler[s]['metin']}"
                  + ((" (you gave)" if en else " (senin verdiğin)") if s in verilen else
                     (" (constant in the document)" if en else " (belgedeki sabit)")) for s in sag]
    sonuc_metni = f"{_sayi_yaz(sonuc, dil)} {birim}".strip()
    return (f"{_ad(sol, an).capitalize()} ≈ {sonuc_metni}.\nHow I got it: with {sol} = {guzel(v['sag'])}, learned from "
            f"{yer}; " + "; ".join(kullanilan) + f". {dogrulama}" if en else
            f"{_ad(sol, an).capitalize()} ≈ {sonuc_metni}.\nNasıl buldum: {yer} içinden öğrendiğim {sol} = "
            f"{guzel(v['sag'])} formülüyle; " + "; ".join(kullanilan) + f". {dogrulama}")
