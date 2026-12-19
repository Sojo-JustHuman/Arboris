"""Uzun bir isteği maddelere ayırmak: "anladıklarım şunlar, doğru mu?"

Kullanıcı uzun ve çok parçalı bir istek yazdığında (ör. "denizde kullanacağım bir program istiyorum,
internetsiz çalışsın, rotayı kaydetsin, bir de hız göstersin") Arboris işe başlamadan önce
anladıklarını sıralar:

* **istenenler** (numaralı): yapılması istenen her şey ayrı bir madde,
* **koşullar ve bağlam**: "denizde", "internetsiz", "çünkü …" gibi isteği sınırlayan parçalar,
* **emin olmadıklarım**: "bir şey", "falan", "güzel bir" gibi belirsiz ifadeler; bunlar sorulur.

Bu modül kurallara dayanır ve bunu saklamaz: hangi parçayı neden "istek" saydığı ``neden`` alanında
durur. Amacı her şeyi doğru anlamak değil, **neyi nasıl anladığını göstermek**; düzeltmeler kaydedilir
ve ileride anlama modelinin eğitim verisi olur.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.metin
    Kullananlar: dil.sohbet
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from dal.dil.metin import fold

#: Bu kadar sözcükten kısa mesajlar maddelere ayrılmaz (tek bir istek gibi ele alınır)
EN_AZ_SOZCUK = 16

# fold edilmiş (Türkçe karaktersiz, küçük harf) metin üzerinde
_ISTEK = re.compile(
    r"\b(istiyorum|isterim|istiyoruz|lazim|gerek(iyor|li)?|olsun|olmali|olmasi(ni)?|"
    r"yap(sin|sin|abilsin|ilsin|man[ıi]|mal[ıi])?|yaz(sin|abilsin)?|ekle(sin)?|olustur(sun)?|"
    r"hazirla(sin)?|goster(sin|ebilsin)?|kaydet(sin|ebilsin)?|hesapla(sin|yabilsin)?|"
    r"calis(sin|abilsin)|uyar(sin)?|bildir(sin)?|sakla(sin)?|ac(sin|abilsin)?|"
    r"ozetle|anlat|acikla|listele|sirala|oner|karsilastir|tanimla|ciz|soyle|"
    r"\w{3,}(sin|sun)|\w{3,}(mali|meli)|\w{3,}(abilsin|ebilsin))\b")
_KOSUL = re.compile(
    r"\b(icin|eger|cunku|zira|olmadan|olmaksizin|internetsiz|cevrimdisi|ken|iken|sadece|yalnizca|henuz|sakin|"
    r"hicbir zaman|asla|en fazla|en az|\w+(da|de|ta|te)ki?|(?!\w*(?:gereken|eken|ecekken)\b)\w{3,}(ken|se|sa|yken))\b")
_BELIRSIZ = re.compile(
    r"\b(bir ?sey(ler)?|falan|filan|vs|vb|gibi bir|guzel bir|guzel|kolay|basit bir|biraz|herhangi|sey|"
    r"bazi|uygun bir|duzgun|hos|iyi bir)\b")
_SORU = re.compile(r"\?|\b(mi|mu|misin|musun|midir|mudur|miyim|muyum|miyiz|muyuz|mi ki|mu ki)\b")
_ISTEK_EN = re.compile(
    r"\b(i want|i need|i'?d like|i would like|should|must|needs? to|has to|have to|please|make|create|write|"
    r"build|add|show|save|store|display|warn|alert|let it|it should|can you|could you|allow|support|calculate|"
    r"track|record|keep|give)\b")
_KOSUL_EN = re.compile(r"\b(for|if|when|while|without|offline|only|never|always|at most|at least|because|"
                       r"unless|in the|at sea|on the)\b")
_BELIRSIZ_EN = re.compile(r"\b(something|some kind of|nice|good|easy|simple|whatever|etc|stuff|kind of|"
                          r"some|proper|decent|cool)\b")
_BAGLAC_EN = re.compile(r",\s*|\s+(?:and|also|then|but|as well as)\s+", re.I)
_BAS_BAGLAC_EN = re.compile(r"^(?:and|also|then|but|as well)(?:\s+|$)", re.I)
_EVET_EN = re.compile(r"^\s*(?:(?:yes|yeah|yep|ok|okay|correct|right|go|go ahead|start|sure|do it|all correct|"
                      r"looks good|that'?s right)\W*)+$", re.I)
_HAYIR_EN = re.compile(r"^\s*(no|nope|wrong|not right|that'?s wrong)\W*$", re.I)
_SIL_EN = re.compile(r"^\s*(?:delete|remove|drop)\s*(\d+)\s*$|^\s*(\d+)\s*[:.)-]?\s*(?:delete|remove|drop)\s*$", re.I)
_EKLE_EN = re.compile(r"^\s*(?:add|also)\s*[:,-]\s*(.+)$", re.S | re.I)
_BOLUCU = re.compile(r"(?<=[!?;\n])\s*|(?<=\.)(?!\d)\s*|\s*\n+\s*")  # "2.5" bölünmez
_BAGLAC_TR = re.compile(r",\s*|\s+(?:ve|ayrıca|bir de|hem de|ama|fakat|ancak|sonra da|ardından)\s+", re.I)
_BAS_BAGLAC = re.compile(r"^(?:ve|ayrıca|bir de|hem de|ama|fakat|ancak|sonra da|ardından|bide)(?:\s+|$)", re.I)
_SIL = re.compile(r"^\s*(?:sil|cikar|kaldir)\s*(\d+)\s*$|^\s*(\d+)\s*[:.)-]?\s*(?:sil|cikar|kaldir|yok)\s*$")
_DUZELT = re.compile(r"^\s*(\d+)\s*[:.)-]\s*(.+)$", re.S)
_EKLE = re.compile(r"^\s*(?:ekle|bir de|ayrica)\s*[:,-]?\s*(.+)$", re.S | re.I)
_EVET = re.compile(r"^\s*(?:(?:evet|dogru|tamam|olur|aynen|basla|baslayabilirsin|devam|devam et|onayliyorum|oldu|"
                   r"tamamdir|hepsi dogru|dogru anladin|yap|yapabilirsin|eksiksiz)\W*)+$")
_HAYIR = re.compile(r"^\s*(hayir|yanlis|olmadi|degil|yanlis anladin|oyle degil)\W*$")


@dataclass
class Madde:
    metin: str
    tur: str  # "amac" | "istek" | "kosul" | "soru"
    neden: str = ""  # neden bu türe kondu (kural adı)


@dataclass
class Analiz:
    metin: str
    dil: str = "tr"
    maddeler: list[Madde] = field(default_factory=list)
    belirsizler: list[str] = field(default_factory=list)

    @property
    def istekler(self) -> list[Madde]:
        return [m for m in self.maddeler if m.tur in ("istek", "soru")]

    @property
    def amac(self) -> Madde | None:
        return next((m for m in self.maddeler if m.tur == "amac"), None)

    @property
    def kosullar(self) -> list[Madde]:
        return [m for m in self.maddeler if m.tur == "kosul"]

    def json(self) -> dict[str, object]:
        return {"amac": self.amac.metin if self.amac else "", "istekler": [m.metin for m in self.istekler],
                "kosullar": [m.metin for m in self.kosullar],
                "belirsizler": list(self.belirsizler)}


def _parantez_disi_bol(bolucu: re.Pattern[str], cumle: str) -> list[tuple[str, str]]:
    """Cümleyi bağlaçlardan böler, parantez içine dokunmaz. Dönüş: (parça, ardından gelen ayraç)."""
    derinlik, acik = [], 0
    for ch in cumle:
        acik += {"(": 1, ")": -1}.get(ch, 0)
        derinlik.append(max(acik, 0))
    out: list[tuple[str, str]] = []
    bas = 0
    for m in bolucu.finditer(cumle):
        if m.start() == m.end() or derinlik[m.start()] > 0:
            continue
        out.append((cumle[bas:m.start()], m.group(0)))
        bas = m.end()
    out.append((cumle[bas:], ""))
    return out


def _ortak_eylem(sol: str, sag: str, ayrac: str, dil: str) -> bool:
    """"mimariyi ve formülleri özetle": sol parçada eylem yok, sağdaki eylem ikisine birden ait."""
    if dil == "en" or not re.fullmatch(r"\s+ve\s+", ayrac, re.I):
        return False
    fs, fg = fold(sol), fold(sag)
    return not _ISTEK.search(fs) and not _SORU.search(fs) and bool(_ISTEK.search(fg))


def _parcalar(metin: str, dil: str = "tr") -> list[str]:
    out: list[str] = []
    for cumle in _BOLUCU.split(metin):
        cumle = cumle.strip(" \t-•*")
        if not cumle:
            continue
        # uzun cümleler virgül ve bağlaçlardan da bölünür; çok kısa parçalar öncekine eklenir
        bolucu = _BAGLAC_EN if dil == "en" else _BAGLAC_TR
        if len(cumle.split()) > 6:
            ham = _parantez_disi_bol(bolucu, cumle)
            alt = []
            i = 0
            while i < len(ham):
                p, ayrac = ham[i]
                while i + 1 < len(ham) and _ortak_eylem(p, ham[i + 1][0], ayrac, dil):
                    i += 1
                    p, ayrac = p + ayrac + ham[i][0], ham[i][1]
                alt.append(p.strip())
                i += 1
            alt = [p for p in alt if p]
        else:
            alt = [cumle]
        birlesik: list[str] = []
        for p in alt:
            p = (_BAS_BAGLAC_EN if dil == "en" else _BAS_BAGLAC).sub("", p).strip()
            if not p:
                continue
            if birlesik and len(p.split()) < 2:
                birlesik[-1] += ", " + p
            else:
                birlesik.append(p)
        out += birlesik
    return out


def _tur(parca: str, dil: str = "tr") -> tuple[str, str]:
    if dil == "en":
        f = parca.lower()
        ist = _ISTEK_EN.search(f)
        if parca.rstrip().endswith("?") and not re.match(r"^\s*(can|could|would) you\b", f):
            return "soru", "question mark"
        if ist:
            return "istek", f"request word: “{ist.group(0)}”"
        kos = _KOSUL_EN.search(f)
        if kos:
            return "kosul", f"condition/context: “{kos.group(0)}”"
        return "istek", "nothing else found; counted as a request"
    f = fold(parca)
    istek = _ISTEK.search(f)
    if parca.rstrip().endswith("?") or (_SORU.search(f) and not istek):
        return "soru", "soru eki ya da soru işareti"
    if istek:
        return "istek", f"istek sözcüğü: “{istek.group(0)}”"
    if _KOSUL.search(f):
        return "kosul", f"koşul/bağlam: “{_KOSUL.search(f).group(0)}”"  # type: ignore[union-attr]
    return "istek", "başka bir şey bulunamadı; istek sayıldı"


def uzun_istek_mi(metin: str, dil: str = "tr") -> bool:
    """Maddelere ayrılmaya değer mi: yeterince uzun, kod değil ve en az iki istek parçası var."""
    if "```" in metin or len(metin.split()) < EN_AZ_SOZCUK:
        return False
    if sum(1 for s in metin.splitlines() if re.match(r"\s*(def |class |import |for |if |return |#)", s)) >= 2:
        return False  # kod yapıştırılmış
    if re.search(r"\S\s*(?:->|→|=>|⇒)\s*\S", metin):
        return False  # girdi -> çıktı örnekleri: madde değil, kod/öğretme isteği
    parcalar = _parcalar(metin, dil)
    return sum(1 for p in parcalar if _tur(p, dil)[0] in ("istek", "soru")) >= 2 and len(parcalar) >= 3


def cozumle(metin: str, dil: str = "tr") -> Analiz:
    a = Analiz(metin, dil)
    gorulen: set[str] = set()
    for p in _parcalar(metin, dil):
        tur, neden = _tur(p, dil)
        p = p.rstrip(".!;")
        anahtar = " ".join((p.lower() if dil == "en" else fold(p)).split())
        if anahtar in gorulen:  # aynı cümle iki kez yazılmış (ör. iki kez yapıştırılmış): bir kez sayılır
            continue
        gorulen.add(anahtar)
        a.maddeler.append(Madde(p[:1].upper() + p[1:], tur, neden))
        fp = p.lower() if dil == "en" else fold(p)
        for b in (_BELIRSIZ_EN if dil == "en" else _BELIRSIZ).finditer(fp):
            ifade = p[b.start():b.end()] if len(fp) == len(p) else b.group(0)
            soru = (f"In “{p.rstrip('.!;')}”, what exactly do you mean by “{ifade}”?" if dil == "en" else
                    f"“{p.rstrip('.!;')}” derken “{ifade}” ile tam olarak neyi kastediyorsun?")
            if soru not in a.belirsizler:
                a.belirsizler.append(soru)
    a.belirsizler = a.belirsizler[:4]
    # "… bir program istiyorum" gibi ilk cümle, ardından başka istekler geliyorsa genel amaçtır
    ilk = a.maddeler[0] if a.maddeler else None
    amac_deseni = r"\b(i want|i need|i'?d like|i would like)\b" if dil == "en" else \
        r"\b(istiyorum|isterim|istiyoruz|lazim|gerek)\b"
    if ilk and ilk.tur == "istek" and re.search(amac_deseni, ilk.metin.lower() if dil == "en" else fold(ilk.metin)) \
            and len(a.istekler) >= 3:
        ilk.tur, ilk.neden = "amac", "ilk cümle ve ardından başka istekler var: genel amaç"
    return a


_EYLEM_SON_EN = re.compile(r"\s+(?:for me|please|now)\W*$|^\s*(?:please\s+)?(?:calculate|compute|tell me|"
                          r"find|work out)\s+", re.I)
_EYLEM_SON = re.compile(r"\s+(?:bana\s+)?(?:söyle|söyler misin|söyleyebilir misin|hesapla|hesaplar mısın|bul|göster|"
                       r"anlat|açıkla|ver|yaz|lütfen|bakar mısın|bak)\W*$", re.I)
_BANA = re.compile(r"^\s*(?:bana|lütfen|bi|bir)\s+", re.I)


def sadelestir(metin: str) -> str:
    """Bir maddeyi asıl soruya indirger: "47 çarpı 36 kaç hesapla" → "47 çarpı 36 kaç"."""
    s = metin
    for _ in range(2):
        s = _EYLEM_SON.sub("", s)
        s = _BANA.sub("", s)
        s = _EYLEM_SON_EN.sub("", s)
    return s.strip() or metin


def anlatim(a: Analiz) -> str:
    """Kullanıcıya gösterilen "anladıklarım" metni."""
    if a.dil == "en":
        s = ["That's a long request; so I don't misunderstand, here is what I understood first.", ""]
        if a.amac:
            s += [f"**Goal:** {a.amac.metin}", ""]
        s += ["**Requested:**"] + [f"{i}. {m.metin}" for i, m in enumerate(a.istekler, 1)]
        if a.kosullar:
            s += ["", "**Conditions and context:**"] + [f"- {m.metin}" for m in a.kosullar]
        if a.belirsizler:
            s += ["", "**What I'm not sure about:**"] + [f"- {b}" for b in a.belirsizler]
        s += ["", "If this is right, type “yes” and I'll start. Fix an item by its number (“2: …”), remove one with "
              "“delete 3”, or add a missing one with “add: …”."]
        return "\n".join(s)
    s = ["Uzun bir istek yazdın; yanlış anlamamak için önce anladıklarımı sıralıyorum.", ""]
    if a.amac:
        s += [f"**Amaç:** {a.amac.metin}", ""]
    s += ["**İstenenler:**"]
    s += [f"{i}. {m.metin}" for i, m in enumerate(a.istekler, 1)]
    if a.kosullar:
        s += ["", "**Koşullar ve bağlam:**"] + [f"- {m.metin}" for m in a.kosullar]
    if a.belirsizler:
        s += ["", "**Emin olmadıklarım:**"] + [f"- {b}" for b in a.belirsizler]
    s += ["", "Doğruysa “evet” yaz, başlayayım. Yanlış bir madde varsa numarasıyla düzelt (“2: …”), "
          "fazla olanı “sil 3” ile çıkar, eksik olanı “ekle: …” diye yaz."]
    return "\n".join(s)


@dataclass
class Cevap:
    """Bekleyen bir analize kullanıcının cevabı."""

    tur: str  # "onay" | "duzelt" | "sil" | "ekle" | "hayir" | "baska"
    no: int = 0
    metin: str = ""


def cevap_oku(metin: str) -> Cevap:
    if _EVET_EN.match(metin.strip()):
        return Cevap("onay")
    if _HAYIR_EN.match(metin.strip()):
        return Cevap("hayir")
    m_en = _SIL_EN.match(metin.strip())
    if m_en:
        return Cevap("sil", int(m_en.group(1) or m_en.group(2)))
    m_en = _EKLE_EN.match(metin.strip())
    if m_en and len(metin.split()) <= 40:
        return Cevap("ekle", 0, m_en.group(1).strip())
    f = fold(metin.strip())
    if _EVET.match(f):
        return Cevap("onay")
    if _HAYIR.match(f):
        return Cevap("hayir")
    m = _SIL.match(f)
    if m:
        return Cevap("sil", int(m.group(1) or m.group(2)))
    m = _DUZELT.match(metin)
    if m:
        return Cevap("duzelt", int(m.group(1)), m.group(2).strip())
    m = _EKLE.match(metin.strip())
    if m and len(metin.split()) <= 40:
        return Cevap("ekle", 0, m.group(1).strip())
    return Cevap("baska")


def uygula(a: Analiz, c: Cevap) -> str | None:
    """Düzeltmeyi analize uygular; hata varsa kullanıcıya söylenecek metni döndürür."""
    istekler = a.istekler
    if c.tur in ("duzelt", "sil"):
        if not 1 <= c.no <= len(istekler):
            return f"{c.no} numaralı bir madde yok; maddeler 1 ile {len(istekler)} arasında."
        hedef = istekler[c.no - 1]
        if c.tur == "sil":
            a.maddeler.remove(hedef)
        else:
            hedef.metin, hedef.tur, hedef.neden = c.metin, "istek", "kullanıcı düzeltti"
    elif c.tur == "ekle":
        a.maddeler.append(Madde(c.metin, "istek", "kullanıcı ekledi"))
    return None

