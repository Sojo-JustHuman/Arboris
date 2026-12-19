"""Bağlı cihazı konuşarak yönetme: "lambayı aç", "biraz kıs", "motor çalışıyor mu".

Model kullanmaz; kurallıdır. Tek ilke: **cümledeki her sözün karşılığı bulunmadan cihaza dokunulmaz.**
"5 dakika sonra lambayı kapat" ya da "lambayı açma" komut sayılmaz; karşılıksız kalan söz kullanıcıya
söylenir. Birden çok parça uyuyorsa, hepsi birden değişecekse ya da değer belli değilse sorulur.

Parça adları cihazdan gelir (fişin okunur adları ve kanal adı); burada cihaza özel ad yoktur. Yazma
işini kumanda yapar: yalnızca keşifte çalıştığı görülen kanala yazar, okuyup doğrular, etkilediği
sensörü ölçer.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: arayuz.sunucu
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any

_KATLA = str.maketrans(
    {
        "ç": "c",
        "ğ": "g",
        "ı": "i",
        "ö": "o",
        "ş": "s",
        "ü": "u",
        "â": "a",
        "î": "i",
        "û": "u",
        "’": "'",
        "`": "'",
    }
)
#: Açılıp kapanması anlamlı parçalar. Aralıklı bir kanalın adında bunlar yoksa "aç" ne demek belli değildir.
_ES = (
    {"lamba", "isik", "led", "ampul", "lamp", "light"},
    {"fan", "pervane", "vantilator"},
    {"isitici", "heater"},
    {"pompa", "pump"},
    {"motor"},
    {"role", "relay"},
)
_AC_KAPA = frozenset().union(*_ES)
_KOK = {
    "ac": "ac",
    "yak": "ac",
    "calistir": "ac",
    "baslat": "ac",
    "kapat": "kapat",
    "kapa": "kapat",
    "sondur": "kapat",
    "durdur": "kapat",
    "artir": "artir",
    "arttir": "artir",
    "yukselt": "artir",
    "cogalt": "artir",
    "azalt": "azalt",
    "kis": "azalt",
    "dusur": "azalt",
    "alcalt": "azalt",
    "indir": "azalt",
    "yap": "koy",
    "ayarla": "koy",
    "getir": "koy",
    "cevir": "koy",
    "cikar": "koy",
}
_SON_EK = r"(?:sana|sene|[yi]?ver|y?(?:alim|elim)|y?(?:in|un)(?:iz|uz)?)?"
_RICA = r"(?:[aeiu]?r|y?(?:a|e)bilir)"  # "açar", "kapatabilir": yalnız "mısın" ile komuttur
_FIIL = [
    (
        re.compile(k + _SON_EK),
        re.compile(k + _RICA),
        re.compile(k + r"m[ae](?:y[iu]n(?:[iu]z)?|sana|sene)?"),
        y,
    )
    for k, y in _KOK.items()
]
_GUCLU = {"ac", "kapat", "artir", "azalt"}
_AD_EKI = re.compile(r"(?:l[ae]r)?(?:[iu]m|[iu]n)?(?:[ysn]?[iuae]|s[iu]n[iuea])?(?:n?[iu]n)?(?:[dt][ae])?")
_DOLGU = {
    "lutfen",
    "bana",
    "hadi",
    "haydi",
    "bir",
    "su",
    "bu",
    "hemen",
    "simdi",
    "artik",
    "arboris",
    "ya",
    "bi",
    "da",
    "de",
    "tekrar",
    "yeniden",
    "kadar",
    "olarak",
    "istiyorum",
    "tamam",
    "peki",
    "please",
    "the",
    "can",
    "could",
    "you",
    "now",
    "my",
    "a",
    "up",
    "down",
    "derece",
    "dereceye",
    "seviyeye",
    "seviyesine",
} - {"up", "down", "istiyorum"}
_AZ = {
    "biraz": 0.1,
    "azicik": 0.1,
    "birazcik": 0.1,
    "hafif": 0.1,
    "hafifce": 0.1,
    "tik": 0.1,
    "cok": 0.4,
    "iyice": 0.4,
    "epey": 0.4,
    "little": 0.1,
    "bit": 0.1,
    "slightly": 0.1,
    "lot": 0.4,
}
_UC = {
    "sonuna": "ust",
    "tam": "ust",
    "maksimum": "ust",
    "maksimuma": "ust",
    "fulle": "ust",
    "full": "ust",
    "maximum": "ust",
    "max": "ust",
    "minimum": "alt",
    "minimuma": "alt",
    "min": "alt",
    "yariya": "yari",
    "yarisina": "yari",
    "yari": "yari",
    "half": "yari",
}
_HEP = {"hepsini", "hepsi", "tumunu", "tum", "butun", "all", "everything"}
_ZAMIR = {"onu", "bunu", "sunu", "it"}
_SORU_DURUM = {
    "acik",
    "kapali",
    "yaniyor",
    "calisiyor",
    "sonuk",
    "acildi",
    "kapandi",
    "actin",
    "kapattin",
    "on",
    "off",
    "running",
}
_SORU_GUCLU = {"kac", "kacta", "durumu", "durumda", "degeri", "gosteriyor", "olcuyor", "value", "reading"}
_SORU_DOLGU = {"ne", "ni", "su", "an", "anda", "what", "is", "are", "of"}
_MI = {"mi", "mu", "midir", "mudur"}
_RICA_MI = {"misin", "musun", "misiniz", "musunuz"}
_EVET = {"evet", "olur", "tamam", "yap", "tabii", "onayliyorum", "aynen", "yes", "ok", "okay", "sure"}
_HAYIR = {"hayir", "yok", "vazgec", "vazgectim", "istemiyorum", "iptal", "bosver", "gerek", "no", "cancel"}
_GERI = re.compile(
    r"(?:(?:onu|bunu|hemen|simdi|lutfen) )*(?:geri al|geri getir|eski haline getir|eski haline dondur|undo)"
    r"(?: lutfen)?"
)
_BIR = {
    "sifir": 0,
    "bir": 1,
    "iki": 2,
    "uc": 3,
    "dort": 4,
    "bes": 5,
    "alti": 6,
    "yedi": 7,
    "sekiz": 8,
    "dokuz": 9,
}
_ON = {
    "on": 10,
    "yirmi": 20,
    "otuz": 30,
    "kirk": 40,
    "elli": 50,
    "altmis": 60,
    "yetmis": 70,
    "seksen": 80,
    "doksan": 90,
}
_YONELME = {
    "sifira": "sifir",
    "bire": "bir",
    "ikiye": "iki",
    "uce": "uc",
    "dorde": "dort",
    "bese": "bes",
    "altiya": "alti",
    "yediye": "yedi",
    "sekize": "sekiz",
    "dokuza": "dokuz",
    "ona": "on",
    "yirmiye": "yirmi",
    "otuza": "otuz",
    "kirka": "kirk",
    "elliye": "elli",
    "altmisa": "altmis",
    "yetmise": "yetmis",
    "seksene": "seksen",
    "doksana": "doksan",
    "yuze": "yuz",
}
_EN_ISARET = {
    "turn",
    "switch",
    "set",
    "dim",
    "the",
    "stop",
    "start",
    "increase",
    "decrease",
    "raise",
    "lower",
    "brighten",
    "reduce",
    "what",
    "is",
    "undo",
    "yes",
    "no",
    "don't",
    "dont",
    "make",
}
_EN_FIIL = {
    "stop": "kapat",
    "start": "ac",
    "increase": "artir",
    "raise": "artir",
    "brighten": "artir",
    "decrease": "azalt",
    "lower": "azalt",
    "dim": "azalt",
    "reduce": "azalt",
    "set": "koy",
    "make": "koy",
}
TAZE = 300.0  # saniye: bundan eski soru ya da "biraz daha" unutulur


def katla(s: str) -> str:
    """Küçük harf, Türkçe harfler sade: "IŞIĞI" ve "isigi" aynı söz sayılır."""
    return s.replace("I", "ı").replace("İ", "i").lower().translate(_KATLA)


def _ad_sozleri(isim: str) -> list[set[str]]:
    """Adın sözleri; tamlamanın son sözü eksiz de aranır: "Ekran parlaklığı" → ekran, parlakligi/parlaklik."""
    s = [{w} for w in katla(isim).split()]
    if len(s) > 1:
        m = re.fullmatch(r"(.*[aeiou])s[iu]|(.{2,}[^aeious])[iu]|(.{2,}s)[iu]", next(iter(s[-1])))
        if m is not None:
            k = m[1] or m[2] or m[3]
            s[-1].add(k[:-1] + "k" if k.endswith("g") else k)
    return s


@dataclass(frozen=True)
class Parca:
    """Cihazın bir kanalı, konuşma için. ``tur``: dugme (keşifte çalıştı) | denenmedi | sensor."""

    ad: str
    alt: int
    ust: int
    tur: str
    etiket: tuple[str, ...] = ()
    etkiler: tuple[str, ...] = ()

    @property
    def anahtar(self) -> bool:
        return self.ust - self.alt == 1

    def isim(self, en: bool) -> str:
        return self.etiket[1 if en else 0] if len(self.etiket) == 2 else re.sub(r"[_.]+", " ", self.ad)

    def sozler(self) -> frozenset[str]:
        ham = [*self.etiket, self.ad, re.sub(r"[_.]+", " ", self.ad)]
        return frozenset(w for h in ham for kume in _ad_sozleri(h) for w in kume)

    @property
    def kapali(self) -> int:
        """Kapalı değeri en küçük değer olmayabilir: -255..255 arası dönen motorda durmak 0'dır."""
        return 0 if self.alt < 0 <= self.ust else self.alt

    @property
    def yonlu(self) -> bool:
        return self.alt < 0 < self.ust

    @property
    def acilir(self) -> bool:
        """"Aç/kapat" denince ne yazılacağı belli mi? 10–30 arası bir ısıtıcıda 10 "kapalı" değildir."""
        return self.anahtar or (self.alt <= 0 and bool(self.sozler() & _AC_KAPA))


@dataclass(frozen=True)
class Istek:
    """Anlaşılan tek iş. ``is_``: ac | kapat | artir | azalt | koy | oku.
    ``deger`` ham değer, ``oran`` aralığın payı."""

    parca: Parca
    is_: str
    deger: int | None = None
    oran: float | None = None
    yon: str = ""  # "100'e kadar artır": söylenen yön


@dataclass(frozen=True)
class Soru:
    """Emin olunmayan yer. ``tur``: evet (onay) | hangisi (parça seçimi) | sayi (değer)."""

    metin: str
    tur: str
    istekler: tuple[Istek, ...]


@dataclass(frozen=True)
class Red:
    """Anlaşıldı ama yapılmadı; nedeni ``metin``. ``ipucu``: yalnızca sohbet de anlamazsa söylenir."""

    metin: str
    ipucu: bool = False


@dataclass
class _Cumle:
    fiil: str = ""
    adlar: list[str] = field(default_factory=list)
    sayi: int | None = None
    yonelme: bool = False
    yuzde: bool = False
    az: float | None = None
    uc: str = ""
    hep: bool = False
    zamir: bool = False
    daha: bool = False
    rica: bool = False  # "açar": "mısın" bekliyor
    olumsuz: bool = False
    soru: set[str] = field(default_factory=set)
    yabanci: list[str] = field(default_factory=list)
    bos: bool = True


def _ad_uyar(soz: str, ad: str) -> bool:
    if soz == ad:
        return True
    if len(ad) < 3:
        return False
    kokler = [ad] + ([ad[:-1] + {"k": "g", "p": "b", "t": "d"}[ad[-1]]] if ad[-1] in "kpt" else [])
    return any(soz.startswith(k) and _AD_EKI.fullmatch(soz[len(k) :]) is not None for k in kokler)


def _es(sozler: frozenset[str]) -> frozenset[str]:
    return frozenset().union(*(g for g in _ES if g & sozler)) - sozler


def _parcala(metin: str) -> list[str]:
    s = katla(metin)
    s = re.sub(r"%\s*(?=\d)", " yuzde ", s)
    s = re.sub(r"(\d+)\s*%", r" yuzde \1", s)
    out = re.findall(
        r"-?\d+[.,]\d+\S*|-\d+\S*|\d+(?:'?[a-z]+)?|[a-z](?:[a-z0-9_]|'(?=[a-z]))*|[,;]|[^\s.!?,;\"()]", s
    )
    return [x if x in {"don't"} else x.replace("'", "") for x in out]


def _cumleler(metin: str, parcalar: list[Parca]) -> tuple[list[_Cumle], bool]:
    sozler = _parcala(metin)
    en = bool(set(sozler) & _EN_ISARET)
    adlar = {w for p in parcalar for w in p.sozler() | _es(p.sozler())}
    out, c = [], _Cumle()
    i = 0
    en_fiil = ""
    while i < len(sozler):
        w = sozler[i]
        i += 1
        if w in {"ve", "and", "sonra", "then", ",", ";"}:
            if not c.bos:
                out.append(c)
                c = _Cumle()
            continue
        c.bos = False
        if en:
            if w in {"turn", "switch"}:
                en_fiil = "bekle"
                continue
            if en_fiil == "bekle" and w in {"on", "off", "up", "down"}:
                c.fiil, en_fiil = {"on": "ac", "off": "kapat", "up": "artir", "down": "azalt"}[w], ""
                continue
            if w in _EN_FIIL and not c.fiil:
                c.fiil = _EN_FIIL[w]
                continue
            if w in {"don't", "dont", "not", "never"}:
                c.olumsuz = True
                continue
            if w == "to":
                c.yonelme = True
                continue
            if w in {"by", "percent"}:
                c.yuzde = c.yuzde or w == "percent"
                continue
        # sayı: "100", "100'e", "yüz elli", "elliye"
        m = re.fullmatch(r"(-?\d+)(y?[ea]|s[iu]n[ea])?", w)
        sayi, yonelme = (int(m[1]), bool(m[2])) if m else (None, False)
        if sayi is None and not en:
            sayi, yonelme, i = _yaziyla(sozler, i - 1)
        if sayi is not None:
            if c.sayi is not None:
                c.yabanci.append(w)
            c.sayi, c.yonelme = sayi, yonelme or c.yonelme
            continue
        if w in {"yuzde", "yuzdeye"}:
            c.yuzde = True
            continue
        if any(_ad_uyar(w, a) for a in adlar):
            if c.fiil and not en and (c.adlar or c.hep):  # "lambayı aç motoru durdur"
                out.append(c)
                c = _Cumle(bos=False)
            c.adlar.append(w)
            continue
        if not en and _fiil_al(c, w):
            continue
        if w in _RICA_MI:
            if not c.rica:
                c.yabanci.append(w)
            c.rica = False
        elif w == "her" and i < len(sozler) and sozler[i] in {"seyi", "sey"}:
            c.hep, i = True, i + 1
        elif w == "sakin":
            c.olumsuz = True
        elif w in _HEP:
            c.hep = True
        elif w in _ZAMIR:
            c.zamir = True
        elif w in _AZ:
            c.az = _AZ[w]
        elif w in _UC:
            if c.uc:
                c.yabanci.append(w)
            c.uc = _UC[w]
        elif w == "en" and i < len(sozler) and re.fullmatch(r"(yukse[kg]|dusu[kg]|cok|az)e?", sozler[i]):
            c.uc, i = "ust" if sozler[i][0] in "yc" else "alt", i + 1
        elif w == "daha":
            c.daha = True
        elif w in _SORU_DURUM | _SORU_GUCLU | _SORU_DOLGU | _MI:
            c.soru.add(w)
        elif w not in _DOLGU:
            c.yabanci.append(w)
    if en_fiil:
        c.yabanci.append("turn")
    if not c.bos:
        out.append(c)
    yazilan = {katla(x).replace("'", ""): x for x in re.findall(r"[^\s.!?,;\"()]+", metin)}
    for c in out:
        c.yabanci = [yazilan.get(y, y) for y in c.yabanci]  # kullanıcıya kendi yazdığı söz gösterilir
        if c.rica:
            c.yabanci.append("?")
    return out, en


def _yaziyla(s: list[str], i: int) -> tuple[int | None, bool, int]:
    """``s[i]``den başlayan yazıyla sayı: (değer, yönelme eki var mı, sonraki yer).
    Tek başına "bir" sayı değildir."""
    top, bas, son_tur, yonelme = 0, i, 4, False
    while i < len(s) and not yonelme:
        w = _YONELME.get(s[i], s[i])
        tur, v = (
            (3, 100) if w == "yuz" else (2, _ON[w]) if w in _ON else (1, _BIR[w]) if w in _BIR else (0, 0)
        )
        if tur == 3 and son_tur == 1 and top and bas == i - 1:
            top, son_tur = top * 100, 3  # "iki yüz"
        elif 0 < tur < son_tur:
            top, son_tur = top + v, tur
        else:
            break
        yonelme = w != s[i]
        i += 1
    if i == bas or (i == bas + 1 and s[bas] == "bir"):
        return None, False, bas + 1
    return top, yonelme, i


def _fiil_al(c: _Cumle, w: str) -> bool:
    if w == "olsun":
        w = "yap"
    for duz, rica, olumsuz, yon in _FIIL:
        if olumsuz.fullmatch(w):
            c.olumsuz = True
        elif duz.fullmatch(w) or rica.fullmatch(w):
            if c.fiil:
                c.yabanci.append(w)
            c.rica = duz.fullmatch(w) is None
        else:
            continue
        c.fiil = yon
        return True
    return False


def _bul(c: _Cumle, parcalar: list[Parca], is_: str) -> list[Parca]:
    """Cümledeki adların **hepsini** karşılayan parçalar; iş için en uygun türden."""

    def uyan(p: Parca, es: bool) -> bool:
        kume = p.sozler() | (_es(p.sozler()) if es else frozenset())
        return all(any(_ad_uyar(w, a) for a in kume) for w in c.adlar)

    dogrudan = [p for p in parcalar if uyan(p, False)]
    esli = [p for p in parcalar if uyan(p, True)]
    if is_ == "oku":
        return dogrudan or esli
    for tur in ("dugme", "denenmedi", "sensor"):
        for grup in (dogrudan, esli):
            b = [p for p in grup if p.tur == tur]
            if len(b) > 1 and not c.hep:
                tam = [
                    p
                    for p in b
                    if any(
                        all(any(_ad_uyar(w, a) for w in c.adlar for a in kume) for kume in _ad_sozleri(e))
                        for e in p.etiket or (p.ad,)
                    )
                ]
                # kısılıp artırılamayan elenir; "aç/kapat"ta elenmez, sorulur
                uygun = [p for p in tam or b if is_ in {"ac", "kapat"} or not p.anahtar]
                b = uygun or tam or b
            if b:
                return b
    return []


_SOZ = {
    "ac": ("açayım mı?", "shall I turn it on?"),
    "kapat": ("kapatayım mı?", "shall I turn it off?"),
    "artir": ("artırayım mı?", "shall I increase it?"),
    "azalt": ("azaltayım mı?", "shall I decrease it?"),
}


def _istek(c: _Cumle, p: Parca, is_: str, en: bool) -> Istek | Soru | Red:
    """Cümledeki değeri parçaya uygular. Değer belli değilse ya da parçaya uymuyorsa sorar."""
    ad = p.isim(en)
    kac = Soru(
        f"{ad} for what value ({p.alt}–{p.ust})?" if en else f"{ad}: kaç olsun? ({p.alt}–{p.ust} arası)",
        "sayi",
        (Istek(p, "koy"),),
    )
    if is_ == "ac" and c.az is not None:
        is_ = "artir"
    if is_ == "kapat" and c.az is not None:
        is_ = "azalt"
    if p.anahtar:
        if is_ == "koy" and c.sayi in {0, 1} and not c.yuzde:
            is_ = "ac" if c.sayi else "kapat"
        elif is_ in {"ac", "kapat"} and c.sayi is None and not c.uc and c.az is None:
            pass
        else:
            yon = "kapat" if is_ == "azalt" or c.uc == "alt" or c.sayi == 0 else "ac"
            return Soru(
                (f"{ad} only turns on and off; " if en else f"{ad} yalnızca açılıp kapanıyor; ")
                + _SOZ[yon][en],
                "evet",
                (Istek(p, yon),),
            )
        return Istek(p, is_)
    if p.yonlu and (c.yuzde or c.uc):
        return kac  # iki yöne dönende "yarısı", "en düşüğü" tek anlamlı değil
    if c.sayi is not None:
        if c.sayi < 0 and (c.yuzde or is_ != "koy"):
            return _emin_degil([str(c.sayi)], en)
        if c.uc or c.az is not None or is_ == "kapat" or (is_ == "ac" and not c.yuzde):
            return _emin_degil([str(c.sayi)], en)
        if c.yuzde and c.sayi > 100:
            return _emin_degil([f"%{c.sayi}"], en)
        goreli = is_ in {"artir", "azalt"} and not c.yonelme
        yon = "" if goreli or is_ in {"ac", "koy"} else is_
        hedef = is_ if goreli else "koy"
        return (
            Istek(p, hedef, oran=c.sayi / 100, yon=yon) if c.yuzde else Istek(p, hedef, deger=c.sayi, yon=yon)
        )
    if c.yuzde:
        return kac
    if c.uc:
        if (
            (is_ in {"artir", "ac"} and c.uc == "alt")
            or (is_ == "kapat")
            or (is_ == "azalt" and c.uc == "ust")
        ):
            return _emin_degil([], en)
        return Istek(
            p,
            "koy",
            oran={"alt": 0.0, "ust": 1.0, "yari": 0.5}[c.uc],
            yon=is_ if is_ in {"artir", "azalt"} else "",
        )
    if is_ == "koy":
        return kac
    if is_ in {"ac", "kapat"}:
        return Istek(p, is_) if p.acilir else kac
    return Istek(p, is_, oran=c.az if c.az is not None else 0.2)


def _emin_degil(yabanci: list[str], en: bool) -> Red:
    s = ", ".join(f"“{y}”" for y in yabanci if y not in {"?", "turn"})
    if en:
        return Red(
            "I wasn't sure, so I touched nothing."
            + (f" I don't know what to do with {s}." if s else "")
            + " Try something like “turn on the lamp” or “set the lamp to 100”."
        )
    return Red(
        "Emin olamadım, hiçbir şeye dokunmadım."
        + (f" Şu sözü bir işe bağlayamadım: {s}." if s else "")
        + " “Lambayı aç”, “lambayı 100 yap” gibi yazabilirsin."
    )


def coz(metin: str, parcalar: list[Parca], son: Istek | None = None) -> list[Istek] | Soru | Red | None:
    """Cümleyi işe çevirir. ``None``: cihazla ilgili değil, sohbete bırak. ``son``: az önce yapılan iş."""
    cumleler, en = _cumleler(metin, parcalar)
    if not cumleler or not parcalar:
        return None
    # "lambayı ve motoru aç": fiili olmayan parça, sonrakinin fiilini alır; "aç lambayı": fiil önde
    for i in range(len(cumleler) - 2, -1, -1):
        a, b = cumleler[i], cumleler[i + 1]
        if a.adlar and not a.fiil and not a.soru and not a.yabanci and b.fiil and b.adlar:
            cumleler[i] = replace(b, adlar=a.adlar, yabanci=list(b.yabanci))
    isli = [c for c in cumleler if c.fiil]
    if not isli:
        return _sorgu(cumleler, parcalar, en)
    adli = any(c.adlar for c in cumleler)
    hepsi_bilinen = all(
        not c.yabanci and (c.fiil or not (c.adlar or c.soru or c.sayi is not None)) for c in cumleler
    )
    guclu = any(c.fiil in _GUCLU or any(y[0] in "-0123456789" for y in c.yabanci) for c in isli)
    if any(c.olumsuz for c in cumleler):
        return (
            Red("All right, I touched nothing." if en else "Tamam, dokunmuyorum.")
            if adli and hepsi_bilinen
            else (_emin_degil([y for c in cumleler for y in c.yabanci], en) if adli and guclu else None)
        )
    if not adli:
        kisa = len(metin.split()) <= 4 and any(c.fiil in _GUCLU for c in isli)
        if not hepsi_bilinen or any(c.soru for c in cumleler):
            bilinen = ", ".join(p.isim(en) for p in parcalar if p.tur == "dugme")
            y = ", ".join(f"“{x}”" for c in cumleler for x in c.yabanci)
            return (
                Red(
                    (
                        f"I know no part called {y} on the connected device. "
                        f"Parts I can control: {bilinen or 'none yet'}."
                        if en
                        else f"Bağlı cihazda {y} adında bir parça bilmiyorum. Yönetebildiklerim: "
                        f"{bilinen or 'henüz yok'}."
                    ),
                    ipucu=True,
                )
                if kisa and y
                else None
            )
        if son is None and not guclu and not any(c.hep for c in cumleler):
            return None
    elif not hepsi_bilinen or any(c.soru for c in cumleler):
        if not guclu:
            return None
        return _emin_degil(
            [y for c in cumleler for y in c.yabanci] or [y for c in cumleler for y in c.soru], en
        )
    out: list[Istek] = []
    onay = False
    for c in isli:
        is_ = c.fiil
        if c.adlar:
            adaylar = _bul(c, parcalar, is_)
        elif c.hep:
            adaylar = [p for p in parcalar if p.tur == "dugme" and p.acilir]
        elif adli:  # "lambayı aç, sonra kapat": ikisi birden istenmiş olamaz
            return _emin_degil([], en)
        elif son is not None:
            adaylar = [son.parca]
        else:
            adaylar = [
                p
                for p in parcalar
                if p.tur == "dugme" and (p.acilir if is_ in {"ac", "kapat"} else not p.anahtar)
            ]
            if len(adaylar) == 1:
                onay = True
        if not adaylar:
            return _emin_degil(c.adlar, en)
        if adaylar[0].tur == "denenmedi":
            ad = adaylar[0].isim(en)
            return Red(
                f"I haven't tried {ad} yet, so I won't drive it. "
                "Tick it in the Hardware window and press Discover."
                if en
                else f"{ad}: henüz denemedim, o yüzden sürmem. Donanım penceresinde işaretleyip "
                "“Keşfet”e basarsan öğrenirim."
            )
        if adaylar[0].tur == "sensor":
            return _sensorle(adaylar[0], is_, c, parcalar, en)
        if c.hep:
            if is_ not in {"ac", "kapat"} or c.sayi is not None or c.az is not None or c.uc:
                return _emin_degil([], en)
            onay = True
            out += [Istek(p, is_) for p in adaylar]
            continue
        tek = [_istek(c, p, is_, en) for p in adaylar]
        if len(adaylar) > 1:
            uygun = [x for x in tek if isinstance(x, Istek)]
            if len(uygun) != len(tek) or len(isli) > 1:
                hangi = ", ".join(p.isim(en) for p in adaylar)
                return Red(
                    f"More than one part fits: {hangi}. I touched nothing; please write the full name."
                    if en
                    else f"Birden çok parça uyuyor: {hangi}. Dokunmadım; adını tam yazar mısın?"
                )
            return Soru(
                ("Which one: " if en else "Hangisini: ") + ", ".join(p.isim(en) for p in adaylar) + "?",
                "hangisi",
                tuple(uygun),
            )
        if not isinstance(tek[0], Istek):
            return (
                tek[0]
                if len(isli) == 1
                else Red(
                    (
                        "I did nothing yet; let's take them one by one. "
                        if en
                        else "Henüz hiçbirini yapmadım, tek tek gidelim. "
                    )
                    + tek[0].metin
                )
            )
        out.append(tek[0])
    if len({i.parca.ad for i in out}) != len(out):
        return _emin_degil([], en)
    if onay:
        yap = ", ".join(i.parca.isim(en) for i in out)
        soz = (
            _SOZ[out[0].is_][en] if len({i.is_ for i in out}) == 1 else ("shall I?" if en else "yapayım mı?")
        )
        return Soru(f"{yap}: {soz}", "evet", tuple(out))
    return out


def _sensorle(s: Parca, is_: str, c: _Cumle, parcalar: list[Parca], en: bool) -> Soru | Red:
    """Sensöre yazılmaz; ama keşifte onu değiştirdiği kanıtlanan parça varsa o önerilir."""
    ad = s.isim(en)
    etkileyen = [p for p in parcalar if p.tur == "dugme" and s.ad in p.etkiler]
    if len(etkileyen) == 1 and c.sayi is None and not c.uc:
        p = etkileyen[0]
        yon = {"artir": "ac", "azalt": "kapat"}.get(is_, is_) if p.anahtar else is_
        if yon in _SOZ and (p.acilir or yon in {"artir", "azalt"}):
            ist = Istek(p, yon, oran=(c.az or 0.2) if yon in {"artir", "azalt"} else None)
            return Soru(
                (
                    f"{ad} is only measured. During discovery I saw {p.isim(en)} change it. {p.isim(en)}: "
                    if en
                    else f"{ad} yalnızca ölçülüyor. Keşifte onu {p.isim(en)} değiştiriyordu. {p.isim(en)}: "
                )
                + _SOZ[yon][en],
                "evet",
                (ist,),
            )
    liste = ", ".join(p.isim(en) for p in etkileyen)
    if en:
        return Red(
            f"{ad} is only measured, I can't set it." + (f" Parts that change it: {liste}." if liste else "")
        )
    return Red(
        f"{ad} yalnızca ölçülüyor, ayarlanamaz." + (f" Onu değiştiren parçalar: {liste}." if liste else "")
    )


def _sorgu(cumleler: list[_Cumle], parcalar: list[Parca], en: bool) -> list[Istek] | None:
    """ "lamba açık mı", "sıcaklık kaç": yalnızca okur. Tam anlaşılmayan soru sohbete kalır."""
    out = []
    for c in cumleler:
        durum = bool(c.soru & _SORU_DURUM) and (bool(c.soru & _MI) or "is" in c.soru)
        guclu = bool(c.soru & _SORU_GUCLU)
        if (
            c.yabanci
            or not c.adlar
            or not (durum or guclu)
            or c.sayi is not None
            or c.uc
            or c.hep
            or c.olumsuz
        ):
            return None
        b = _bul(c, parcalar, "oku")
        if not b:
            return None
        out += [Istek(p, "oku") for p in b]
    return out


def cevapla(metin: str, soru: Soru, parcalar: list[Parca]) -> list[Istek] | Red | None:
    """Sorulan sorunun cevabı. ``None``: bu mesaj cevap değil."""
    s = [w for w in _parcala(metin) if w not in {",", ";"}]
    en = bool(re.search(r"\b(shall|which|value)\b", soru.metin, re.I))
    if not s:
        return None
    if s[0] in _HAYIR and all(w in _HAYIR | _DOLGU for w in s):
        return Red("All right, I touched nothing." if en else "Tamam, dokunmadım.")
    if soru.tur == "evet":
        fiiller = {i.is_ for i in soru.istekler}
        c, _ = _cumleler(" ".join(w for w in s if w not in _EVET), parcalar)
        ayni = not c or (
            len(c) == 1
            and len(fiiller) == 1
            and c[0].fiil in fiiller
            and c[0] == _Cumle(fiil=c[0].fiil, bos=False)
        )
        return list(soru.istekler) if (s[0] in _EVET or c) and ayni else None
    c, _ = _cumleler(metin, parcalar)
    if len(c) != 1 or c[0].yabanci or c[0].soru or c[0].olumsuz:
        return None
    if soru.tur == "sayi":
        x = c[0]
        if (x.sayi is None and not x.uc) or x.adlar or x.fiil not in {"", "koy"} or x.hep or x.az is not None:
            return None
        r = _istek(x, soru.istekler[0].parca, "koy", en)
        return [r] if isinstance(r, Istek) else None
    if c[0].fiil or c[0].sayi is not None or c[0].uc or c[0].az is not None:
        return None
    if c[0].hep and not c[0].adlar:
        return list(soru.istekler)
    b = [
        i
        for i in soru.istekler
        if c[0].adlar and all(any(_ad_uyar(w, a) for a in i.parca.sozler()) for w in c[0].adlar)
    ]
    return b if len(b) == 1 else None


def hedef(i: Istek, simdi: int, acikken: int | None, en: bool) -> int | Red | Soru:
    """İsteğin yazacağı değer; o anki değere göre. Yapacak iş yoksa ya da sınır dışındaysa söyler."""
    p, ad = i.parca, i.parca.isim(en)
    if i.is_ == "ac":
        if simdi != p.kapali:
            if p.anahtar:
                return Red(f"{ad}: already on." if en else f"{ad}: zaten açık.")
            return Red(
                f"{ad}: already on, at {simdi} of {p.ust}. Say “increase” for more."
                if en
                else f"{ad}: zaten açık, {simdi} (en çok {p.ust}). Daha fazlası için “artır” de."
            )
        if p.anahtar or acikken is not None:
            return p.ust if acikken is None or p.anahtar else acikken
        if p.sozler() & _ES[0]:
            return p.ust  # ışık
        return Soru(  # motoru ya da ısıtıcıyı sormadan sonuna kadar açma
            f"{ad} for what value ({p.alt}–{p.ust})?"
            if en
            else f"{ad}: ne kadar açayım? ({p.alt}–{p.ust} arası)",
            "sayi",
            (Istek(p, "koy"),),
        )
    if i.is_ == "kapat":
        return p.kapali if simdi != p.kapali else Red(f"{ad}: already off." if en else f"{ad}: zaten kapalı.")
    if i.is_ in {"artir", "azalt"}:
        tam = p.ust if p.yonlu else p.ust - p.alt
        fark = i.deger if i.deger is not None else max(1, round(tam * (i.oran or 0.2)))
        if p.yonlu:  # iki yöne dönen parçada azaltmak durmaya yaklaşmaktır; yön kendiliğinden değişmez
            boy = max(0, abs(simdi) + (fark if i.is_ == "artir" else -fark))
            yeni = max(p.alt, -boy) if simdi < 0 else min(p.ust, boy)
        else:
            yeni = max(p.alt, min(p.ust, simdi + (fark if i.is_ == "artir" else -fark)))
        if yeni == simdi:
            uc = simdi in ({p.ust, p.alt} if i.is_ == "artir" else {p.kapali, p.alt})
            return Red(
                (f"{ad}: already at the limit ({simdi})." if en else f"{ad}: zaten sınırda ({simdi}).")
                if uc
                else (f"{ad}: stays at {simdi}." if en else f"{ad}: {simdi} olarak kalıyor.")
            )
        return yeni
    yeni = i.deger if i.deger is not None else p.alt + round((p.ust - p.alt) * (i.oran or 0.0))
    if not p.alt <= yeni <= p.ust:
        return Red(
            f"{ad}: {yeni} is out of range ({p.alt}–{p.ust}); I touched nothing."
            if en
            else f"{ad}: {yeni} olmaz, {p.alt}–{p.ust} arası olmalı. Dokunmadım."
        )
    if yeni == simdi:
        return Red(f"{ad}: already {simdi}." if en else f"{ad}: zaten {simdi}.")
    if i.yon and (yeni > simdi) != (i.yon == "artir"):
        return Soru(
            f"{ad} is at {simdi} now; {yeni} goes the other way. Shall I still set it?"
            if en
            else f"{ad} şu an {simdi}; {yeni} yapmak ters yöne gider. Yine de yapayım mı?",
            "evet",
            (replace(i, yon=""),),
        )
    return yeni


class DonanimSozu:
    """Sohbet ile kumanda arasındaki konuşma durumu: sorulmuş soru, son yapılan iş, açıkkenki değerler.

    ``oku(ad)`` o anki değeri, ``sur(ad, değer)`` kumandanın sonucunu verir; ikisi de cihaza özel değildir."""

    def __init__(
        self,
        oku: Callable[[str], int | None],
        sur: Callable[[str, int], dict[str, Any]],
        saat: Callable[[], float] = time.monotonic,
    ) -> None:
        self._oku, self._sur, self._saat = oku, sur, saat
        self._acikken: dict[str, int] = {}
        self._parcalar: dict[str, Parca] = {}
        self.unut()

    def unut(self) -> None:
        """Araya başka söz girdi: "evet" ya da "biraz daha" artık cihaza gitmez."""
        self._soru: Soru | None = None
        self._son: Istek | None = None
        self._geri: list[tuple[Parca, int]] = []
        self._an = 0.0

    def yanitla(self, metin: str, parcalar: list[Parca], yazilir: bool) -> tuple[str | None, str]:
        """(cevap, ipucu). Cevap ``None`` ise mesaj sohbete aittir; ipucu sohbet de anlamazsa söylenir."""
        if self._saat() - self._an > TAZE:
            self.unut()
        soru, son, geri = self._soru, self._son, self._geri
        self._parcalar = {p.ad: p for p in parcalar}
        self.unut()
        en = bool(set(_parcala(metin)) & _EN_ISARET) or (soru is not None and "hall I" in soru.metin)
        karar: list[Istek] | Soru | Red | None = cevapla(metin, soru, parcalar) if soru is not None else None
        sade = " ".join(_parcala(metin))
        if karar is None and geri and _GERI.fullmatch(sade):
            karar = [Istek(p, "koy", deger=v) for p, v in geri]
        if (
            karar is None
            and son is not None
            and son.is_ in {"artir", "azalt"}
            and sade
            in {"daha", "biraz daha", "bir daha", "bir tik daha", "azicik daha", "a bit more", "more"}
        ):
            karar = [
                replace(son, oran=0.1 if "bir " not in sade or "tik" in sade else son.oran, deger=None)
                if sade not in {"daha", "bir daha", "more"}
                else son
            ]
        if karar is None:
            karar = coz(metin, parcalar, son)
        if karar is None:
            return None, ""
        if isinstance(karar, Red):
            return (None, karar.metin) if karar.ipucu else (karar.metin, "")
        self._an = self._saat()
        if not isinstance(karar, Soru) and all(i.is_ == "oku" for i in karar):
            return self._okut(karar, en), ""
        if not yazilir:
            return (
                "I'm in read-only mode, so I wrote nothing. Choose “Careful” in the Hardware window first."
                if en
                else "Salt-okur moddayım, hiçbir şeye yazmadım. Önce Donanım penceresinden “Dikkatli”yi seç."
            ), ""
        if isinstance(karar, Soru):
            self._soru = karar
            return karar.metin, ""
        return self._yap(karar, en), ""

    def _okut(self, istekler: list[Istek], en: bool) -> str:
        out = []
        for i in istekler:
            p, v = i.parca, self._oku(i.parca.ad)
            ad = p.isim(en)
            if v is None:
                out.append(f"{ad}: I could not read it." if en else f"{ad}: okuyamadım.")
            elif p.tur == "sensor":
                out.append(
                    f"{ad}: {v} (raw sensor value, not a unit)."
                    if en
                    else f"{ad}: {v} (sensörün ham değeri, birimi değil)."
                )
            elif p.anahtar:
                acik = v == p.ust
                out.append(
                    f"{ad}: {'on' if acik else 'off'}." if en else f"{ad}: {'açık' if acik else 'kapalı'}."
                )
            else:
                out.append(f"{ad}: {v} ({p.alt}–{p.ust}).")
        return "\n".join(out)

    def _yap(self, istekler: list[Istek], en: bool) -> str:
        isler: list[tuple[Istek, int, int]] = []
        out: list[str] = []
        for i in istekler:  # önce hepsinin değeri belli olsun; sonra yazılır
            simdi = self._oku(i.parca.ad)
            if simdi is None:
                return (
                    f"{i.parca.isim(en)}: I could not read it, so I touched nothing."
                    if en
                    else f"{i.parca.isim(en)}: okuyamadım, hiçbir şeye dokunmadım."
                )
            h = hedef(i, simdi, self._acikken.get(i.parca.ad), en)
            if isinstance(h, Soru):
                if len(istekler) == 1:
                    self._soru = h
                return h.metin
            if isinstance(h, Red):
                out.append(h.metin)
            else:
                isler.append((i, simdi, h))
        geri = []
        for i, simdi, h in isler:
            p = i.parca
            r = self._sur(p.ad, h)
            if not r.get("tamam"):
                out.append(
                    (f"{p.isim(en)}: could not do it: " if en else f"{p.isim(en)}: yapamadım: ")
                    + str(r.get("hata", "?"))
                )
                break
            geri.append((p, simdi))
            if simdi != p.kapali:
                self._acikken[p.ad] = simdi
            out.append(_sonuc(p, r, en, {a: q.isim(en) for a, q in self._parcalar.items()}))
        self._son = istekler[0] if len(istekler) == 1 else None
        self._geri = geri
        self._an = self._saat()
        return "\n".join(out)


def _sonuc(p: Parca, r: dict[str, Any], en: bool, isimler: dict[str, str]) -> str:
    def goster(v: int) -> str:
        if not p.anahtar:
            return str(v)
        return ("on" if v == p.ust else "off") if en else ("açık" if v == p.ust else "kapalı")

    ad = p.isim(en)
    if not r["tuttu"]:
        return (
            f"{ad}: I wrote {goster(r['istenen'])} but the device shows {goster(r['deger'])}."
            if en
            else f"{ad}: {goster(r['istenen'])} yazdım ama cihaz {goster(r['deger'])} gösteriyor."
        )
    s = (
        f"{ad}: now {goster(r['deger'])}; read back and confirmed."
        if en
        else f"{ad}: {goster(r['deger'])}{'' if p.anahtar else ' oldu'}; okuyup doğruladım."
    )
    olcum = ", ".join(
        f"{isimler.get(k, k)} {a} → {b}"
        for k, (a, b) in r["olculen"].items()
        if a is not None and b is not None
    )
    if olcum:
        s += f" Measured on the sensor: {olcum}." if en else f" Sensörde ölçtüm: {olcum}."
    if r["yan"]:
        yan = ", ".join(isimler.get(k, k) for k in r["yan"])
        s += f" Changed along with it: {yan}." if en else f" Bununla birlikte değişti: {yan}."
    return s
