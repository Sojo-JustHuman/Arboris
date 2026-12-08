"""Sade bir cümleyle kavram öğrenmek: "en büyüğü bulmayı öğren", "sıralamayı öğren".

Kullanıcı Python'daki adı bilmek zorunda değildir. İnternetli pencerede Arboris:

1. cümleden kavramı çıkarır ("en büyüğü bulmayı öğren" → "en büyük"); yalnızca "öğren/araştır" fiiliyle
   ("kendi yöntemini bul" gibi Arboris'in bildiği komutlarla karışmasın);
2. Python belgelerinin **Türkçe** çevirisinde (yalnızca docs.python.org) hazır fonksiyonların ve metin
   metotlarının açıklamalarını okur, kavramın sözcüklerini açıklamalarda arar;
3. yalnızca kendi yapı taşları arasında olan (atlasta kendi denemeleriyle öğrendiği, güvenli) adayları
   önerir ve kendi denemelerinin örnekleriyle gösterir: "Şunu buldum: `max`. [3, 1, 2] → 3. Bu mu?";
4. kullanıcı "evet" derse kavram öğrenilir (adıyla, kalıcı); "hayır" derse sıradaki aday; aday
   kalmazsa bir örnek ister.

Belgeden çıkarılan anlam yanlış olabilir; kullanıcı onaylamadan kavram bağlanmaz (tahmin yok).
Çevirinin bir kısmı hâlâ İngilizcedir; o yapılar Türkçe sözcükle bulunamaz, örnek istenir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.branch, core.evidence, core.lifecycle, dil.metin
    Kullananlar: internet.yardimci, kod.ogretim
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any

from dal.dil.metin import fold, tr_lower

SAYFALAR = ("https://docs.python.org/tr/3/library/functions.html",
            "https://docs.python.org/tr/3/library/stdtypes.html")
#: Türkçe çevirisi eksik yapılar için özgün (İngilizce) belge
SAYFALAR_EN = ("https://docs.python.org/3/library/functions.html",
               "https://docs.python.org/3/library/stdtypes.html")

_ISTEK = re.compile(
    r"^\s*(?:internetten\s+|python'?(?:da|ta)\s+)?(?P<x>.+?)\s+"
    r"(?:nasıl\s+(?:yapılır|yapılacağını|yapıldığını)\s+)?(?:öğren|araştır)(?:ir\s+misin|sene|ebilir\s+misin)?"
    r"\s*[.!?]*\s*$")
_EVET = re.compile(r"^\s*(evet|evt|doğru|dogru|bu|tamam|aynen|olur|yes)\b", re.I)
_HAYIR = re.compile(r"^\s*(hayır|hayir|yok|değil|degil|yanlış|yanlis|başka|baska|no)\b", re.I)
_DOLGU = {"bir", "bu", "su", "nasil", "yapilir", "internetten", "python", "pythonda", "ile", "icin", "ve"}


def kavram_istegi(metin: str) -> str | None:
    """Sade öğrenme isteğinden kavram: "en büyüğü bulmayı öğren" → "en büyüğü". Değilse None."""
    if "http" in metin or "belge" in fold(metin) or "->" in metin or "→" in metin:
        return None
    m = _ISTEK.match(tr_lower(metin))
    if m is None:
        return None
    sozler = m.group("x").split()
    # sondaki fiilimsi ("bulmayı") kavramın kendisi değildir; tek sözcükse kavram odur ("sıralamayı")
    if len(sozler) > 1 and re.search(r"(m[ae]y[ıiuü]|m[ae]k|m[ae]s[ıi]n[ıi])$", sozler[-1]):
        sozler = sozler[:-1]
    # baştaki nesne ("listeyi ters çevir"): kavram değil, üzerinde çalışılan şey
    if len(sozler) > 1 and fold(sozler[0]).startswith(("liste", "metn", "metin", "cumle", "yazi")):
        sozler = sozler[1:]
    if sozler:  # belirtme eki: "sıralamayı" → "sıralama", "sayısını" → "sayısı", "büyüğü" → "büyük"
        son = re.sub(r"(?<=[aeıioöuü])[yn][ıiuü]$|(?<=[^aeıioöuü])[ıiuü]$", "", sozler[-1]) or sozler[-1]
        sozler[-1] = son[:-1] + "k" if son.endswith("ğ") else son
    x = " ".join(s for s in sozler if fold(s) not in _DOLGU)
    return x or None


def kokler(x: str) -> list[str]:
    """Aramada kullanılacak sözcük kökleri (ekli hâllere uysun diye son iki harf atılır, en az dört kalır)."""
    sozler = re.findall(r"\w+", fold(tr_lower(x)))
    # iki harfli sözcükler ("en") olduğu gibi aranır: "en büyük" ile yalnızca "büyük" farklıdır (büyük harf)
    return [w if len(w) <= 2 else w[: max(4, len(w) - 2)] for w in sozler if len(w) >= 2 and w not in _DOLGU]


class _Okuyucu(HTMLParser):
    """Sphinx sayfasından (ad → ilk açıklama paragrafı)."""

    def __init__(self) -> None:
        super().__init__()
        self.tanimlar: dict[str, str] = {}
        self._ad: str | None = None
        self._dd = 0
        self._p = False
        self._metin: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if tag == "dt" and a.get("id") and "sig" in (a.get("class") or ""):
            self._ad, self._metin = a["id"], []
        elif tag == "dd" and self._ad is not None:
            self._dd += 1
        elif tag == "p" and self._ad is not None and self._dd and not self._metin:
            self._p = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "p" and self._p:
            self._p = False
            if self._ad is not None and self._ad not in self.tanimlar:
                self.tanimlar[self._ad] = " ".join("".join(self._metin).split())
            self._ad, self._dd = None, 0

    def handle_data(self, data: str) -> None:
        if self._p:
            self._metin.append(data)


def tanimlari_oku(html: str) -> dict[str, str]:
    o = _Okuyucu()
    o.feed(html)
    return o.tanimlar


def ingilizce_kokler(sozcukler: list[str]) -> list[str]:
    """İngilizce arama sözcüklerinin kökleri ("reverse" → "revers": "reversed"a da uyar)."""
    out = []
    for s in sozcukler:
        for w in re.findall(r"[a-z]+", s.lower()):
            if len(w) >= 3:
                out.append(w if len(w) <= 4 else w[: max(4, len(w) - 1)])
    return out


def adaylar(x: str, tanimlar: dict[str, str], taslar: list[Any],
            k: list[str] | None = None) -> list[tuple[Any, str]]:
    """Kavramın sözcüklerini açıklamalarında taşıyan, tek girdili taşlar; en çok sözcüğü tutan önce.
    ``k`` verilirse (İngilizce arama) kavramın kendi kökleri yerine bu kökler aranır."""
    k = kokler(x) if k is None else k
    if not k:
        return []
    puanli = []
    for t in taslar:
        if len(t.girdi_turleri) != 1:
            continue
        yapi = t.ad.split("|")[2]
        aciklama = tanimlar.get(yapi, "")
        sozler = re.findall(r"\w+", fold(tr_lower(aciklama)))
        tutan = sum(1 for kok in k if any(s == kok if len(kok) <= 2 else s.startswith(kok) for s in sozler))
        if tutan:
            puanli.append((tutan, -len(aciklama), t, aciklama))
    # aynı yapının birden çok biçimi varsa (max: listede en büyük sayı, metinde en büyük harf) önce liste:
    # "en büyük" denince çoğu zaman listedeki en büyük sayı kastedilir
    tercih = {"liste": 0, "metin": 1, "sayi": 2}
    puanli.sort(key=lambda a: (-a[0], tercih.get(a[2].girdi_turleri[0], 3), -a[1]))
    gorulen: set[str] = set()
    out = []
    for tutan, _, t, aciklama in puanli:
        yapi = t.ad.split("|")[2]
        if tutan == max(p[0] for p in puanli) and yapi not in gorulen:  # yalnızca en çok tutanlar
            gorulen.add(yapi)
            out.append((t, aciklama))
    return out[:5]


@dataclass
class Bekleyen:
    kavram: str
    adaylar: list[tuple[Any, str]] = field(default_factory=list)
    sira: int = 0
    #: İngilizce belgeden bulunduysa: aranan sözcükler ve nereden geldikleri ("tampon" ya da "sözlük")
    ingilizce: list[str] = field(default_factory=list)
    nereden: str = ""


def aday_metni(b: Bekleyen) -> str:
    t, aciklama = b.adaylar[b.sira]
    yapi = t.ad.split("|")[2]
    ornek = "; ".join(f"`{x[0]!r}` → `{y!r}`" for x, y in t.ornekler[:3])
    kac = f" ({b.sira + 1}/{len(b.adaylar)})" if len(b.adaylar) > 1 else ""
    if b.ingilizce:
        sozcuk = ", ".join(f"“{s}”" for s in b.ingilizce)
        neden = (f"tampon model “{b.kavram}” için İngilizce {sozcuk} sözcüklerini önerdi"
                 if b.nereden == "tampon"
                 else f"sözlüğümde “{b.kavram}” için {sozcuk} var (daha önce senin onayınla öğrenmiştim)")
        bas = (f"Türkçe belgede bulamadım; {neden}. Python belgesinin özgün (İngilizce) hâlinde bunlarla "
               f"aradım ve şunu buldum{kac}: **`{yapi}`**. ")
    else:
        bas = f"“{b.kavram}” için Python belgesinin Türkçe çevirisinde şunu buldum{kac}: **`{yapi}`**. "
    return (f"{bas}"
            f"Belgede şöyle yazıyor: “{aciklama[:160]}{'…' if len(aciklama) > 160 else ''}”\n\n"
            f"Kendi denemelerimde: {ornek}.\n\n"
            f"Senin “{b.kavram}” dediğin bu mu? **evet** dersen öğrenirim; **hayır** dersen başka adaya "
            "bakarım.")


class Sozluk:
    """Türkçe kavram → İngilizce arama sözcükleri. Yalnızca kullanıcının onayladığı eşleşmeler girer; her
    biri bir daldır (Dallar'da görünür), her onayda kanıtı artar. Sözlükteki sözcük için tampona sorulmaz."""

    BOLGE = "sozluk/tr-en"

    def __init__(self, store: Any = None) -> None:
        self.store = store
        self._bellek: dict[str, list[str]] = {}
        if store is not None:
            from dal.core.branch import BranchKind
            from dal.core.lifecycle import State

            for b in store.region(self.BOLGE, kind=BranchKind.KURAL):
                kn = b.knowledge
                if "tr" in kn and b.state not in (State.YASAK, State.ARSIV):
                    self._bellek[kn["tr"]] = list(kn.get("en", []))

    @staticmethod
    def _anahtar(kavram: str) -> str:
        return " ".join(re.findall(r"\w+", fold(tr_lower(kavram))))

    def bul(self, kavram: str) -> list[str]:
        return list(self._bellek.get(self._anahtar(kavram), []))

    def ekle(self, kavram: str, sozcukler: list[str]) -> None:
        a = self._anahtar(kavram)
        self._bellek[a] = list(sozcukler)
        if self.store is not None:
            from dal.core.branch import Branch, BranchKind, Provenance
            from dal.core.evidence import Outcome
            from dal.core.lifecycle import State

            bilgi = {"tr": a, "en": list(sozcukler)}
            b = self.store.ensure(Branch.create(self.BOLGE, BranchKind.KURAL, bilgi, [],
                                                provenance=Provenance.KULLANICI, state=State.ADAY))
            self.store.record(b.id, Outcome.KESIN)


def ornek_iste(kavram: str) -> str:
    return (f"“{kavram}” için belgede uygun bir şey bulamadım. Bana iki "
            f"örnekle gösterebilir misin? Ör.\n```\n{kavram} şu demek: [3, 1, 2] -> …, [5, 4] -> …\n```")
