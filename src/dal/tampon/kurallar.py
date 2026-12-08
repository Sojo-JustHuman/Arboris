"""Tampondan öğrenilen anlama kuralları: cümleyi değil, cümle ile çevirisi arasındaki **farkı** öğrenmek.

Proje sahibinin kararı (2026-12-08): "Ezber genelde hiçbir işe yaramaz; mantığını anlasın, bambaşka bir olayda
bambaşka şekilde aynı şey gerekebilir." Bu yüzden tamponun işe yarayan bir çevirisinden cümlenin kendisi
saklanmaz. Cümle ile çeviri karşılaştırılır, aradaki fark küçük, genel kurallara bölünür:

* **dolgu:** anlamı değiştirmeyen sözcük ("bi", "şu", "bakalım") atılabilir;
* **ek:** bir ek kökün anlamını değiştirmiyor ("çarpıver" → "çarp"; ünlü uyumuyla her biçimi:
  -ıver/-iver/-uver/-üver);
* **eş:** bir sözcük bu kullanımda başka bir sözcük demek ("anlat" → "nedir").

Bir kural ancak **kanıtla** tutulur. Öğrenirken: adayların en küçük hangi alt kümesi uygulandığında Arboris'in
çekirdeği cümleyi kendisi anlıyor **ve** tamponun çevirisiyle aynı cevabı veriyorsa, yalnızca o kurallar
öğrenilir; hiçbiri tutmuyorsa hiçbir şey öğrenilmez (ezber yedeği yoktur). Kullanırken: bir kural ancak
çekirdeğin anlamasını sağladığında sayılır; farklı cümlelerde tuttukça güçlenir (3 farklı cümle: doğrulandı),
hemen ardından "yanlış" denirse hata sayılır; hatası başarısına yetişen kural şüpheli olur ve kullanılmaz.

Sınırlar (kuralın bilerek esnetildiği yer burası; ``dal.tampon`` belgesine bakın): yalnızca anlama kuralı
öğrenilir, bilgi ve sohbet cümlesi öğrenilmez; her kural "tampon önerisi" etiketiyle ayrı bir dosyada durur,
dal haritasında görünür, tek tek ya da hepsi birden silinir; anlama sınavında (A1) kullanılmaz.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: arayuz.dallar, arayuz.sunucu
"""

from __future__ import annotations

import difflib
import hashlib
import itertools
import json
import os
import re
import tempfile
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

KAYNAK = "tampon önerisi"
DOGRULANMA = 3  # bu kadar farklı cümlede işe yarayan kural "doğrulandı"
EN_COK_ADAY = 8
EN_COK_KUME = 3
EN_COK_DENEME = 40
_SAYI = re.compile(r"^\d+(?:[.,]\d+)?(?:['’]\w+)?$")
_SOZCUK = re.compile(r"[^\w'’]+")
_UNLULER = "aeıioöuü"
_UNLU = str.maketrans({"a": "A", "e": "A", "ı": "I", "i": "I", "u": "I", "ü": "I"})
_DESEN = {"A": "[ae]", "I": "[ıiuü]"}

# Bir sözcüğü "anlamsız dolgu" sanmak tehlikeli olanlar: soru, olumsuzluk, işlem sözcükleri.
_DOLGU_OLAMAZ = frozenset(
    [
        "değil",
        "degil",
        "yok",
        "ne",
        "neden",
        "nasıl",
        "kaç",
        "kim",
        "hangi",
        "mi",
        "mı",
        "mu",
        "mü",
        "ve",
        "veya",
        "ile",
        "çarpı",
        "artı",
        "eksi",
        "bölü",
        "karesi",
        "kökü",
        "bunu",
        "bundan",
        "buna",
        "onu",
        "ondan",
    ]
)

Deneme = Callable[[str], Any]
"""Bir cümleyi çekirdeğe sorar; anladıysa cevabı, anlamadıysa None döndürür."""


def sozcukler(metin: str) -> list[str]:
    return [s for s in _SOZCUK.sub(" ", metin.casefold()).split() if s]


def _uyumla(ek: str) -> str:
    """Ekin ünlülerini uyum sınıfına çevirir: "sana" → "sAnA", "ıver" → "IvAr"."""
    return ek.translate(_UNLU)


def _ek_deseni(ek: str) -> re.Pattern[str]:
    return re.compile("^(.{3,}?)" + "".join(_DESEN.get(h, re.escape(h)) for h in ek) + "$")


def _kimlik(tur: str, desen: str, hedef: str) -> str:
    return "krl-" + hashlib.sha256(f"{tur}\0{desen}\0{hedef}".encode()).hexdigest()[:12]


def _ozet(y: Any) -> str:
    """İki cevabın aynı olup olmadığına bakmak için: hesabın sonucu ya da cevabın ilk satırı."""
    satirlar = [s for s in str(getattr(y, "metin", y)).split("\n") if s.strip()]
    # "(Şöyle anladım: …)" satırı nasıl anlaşıldığını söyler, cevabın kendisi değildir
    while len(satirlar) > 1 and satirlar[0].startswith("(Şöyle anladım"):
        satirlar = satirlar[1:]
    return (satirlar[0] if satirlar else "").split("  (")[0].strip()[:160]


def uygula(sozler: list[str], kurallar: list[dict[str, Any]]) -> list[str]:
    out: list[str] = []
    for s in sozler:
        sil = False
        for k in kurallar:
            if k["tur"] == "dolgu" and s == k["desen"]:
                sil = True
            elif k["tur"] == "es" and s == k["desen"]:
                s = k["hedef"]
            elif k["tur"] == "ek" and not _SAYI.match(s):
                m = _ek_deseni(k["desen"]).match(s)
                if m:
                    kok = m.group(1)
                    # kaynaştırma harfi: "hücre-y-i", "su-y-u", "kedi-n-i" → kök "hücre", "su", "kedi"
                    if k["desen"][:1] in "AI" and len(kok) > 2 and kok[-1] in "yn" and kok[-2] in _UNLULER:
                        kok = kok[:-1]
                    s = kok + k["hedef"]
        if not sil:
            out.append(s)
    return out


def _uyar_mi(k: dict[str, Any], sozler: list[str]) -> bool:
    if k["tur"] in ("dolgu", "es"):
        return k["desen"] in sozler
    d = _ek_deseni(k["desen"])
    return any(not _SAYI.match(s) and d.match(s) for s in sozler)


def adaylar(cumle: str, ceviri: str) -> list[dict[str, Any]]:
    """Cümle ile çevirisi arasındaki farktan aday kurallar (henüz sınanmamış)."""
    u, r = sozcukler(cumle), sozcukler(ceviri)

    def anahtar(s: str) -> str:  # 47'yi ile 47 eşleşsin
        return re.split(r"['’]", s)[0] if _SAYI.match(s) else s

    eslestir = difflib.SequenceMatcher(a=[anahtar(s) for s in u], b=[anahtar(s) for s in r], autojunk=False)
    out: list[dict[str, Any]] = []

    def dolgu(s: str) -> None:
        if not _SAYI.match(s) and s not in _DOLGU_OLAMAZ and len(s) <= 10:
            out.append({"tur": "dolgu", "desen": s, "hedef": ""})

    def kok_adaylari(s: str) -> list[tuple[str, str]]:
        """``s`` sözcüğünün kökü çeviride geçiyorsa (ortak baş ≥ 3 harf) atılabilecek ekler."""
        ekler: list[tuple[str, str]] = []
        for t in r:
            n = len(os.path.commonprefix([s, t]))
            if n < 3 or n == len(s) or _SAYI.match(t):
                continue
            kok = s[:n]
            while len(kok) > 3 and kok[-1] in "aeıioöuü":  # "çarpı|ver" → "çarp|ıver": ünlü eke aittir
                kok = kok[:-1]
            for k in (kok, s[:n]):
                if len(s) - len(k) <= 6 and all(e[0] != _uyumla(s[len(k) :]) for e in ekler):
                    ekler.append((_uyumla(s[len(k) :]), s[len(k) :]))
        return ekler

    for op, i1, i2, j1, j2 in eslestir.get_opcodes():
        if op not in ("delete", "replace"):
            continue
        a, b = u[i1:i2], r[j1:j2] if op == "replace" else []
        eslesmeyen: list[str] = []
        for s in a:
            ekler = [] if _SAYI.match(s) else kok_adaylari(s)
            out.extend({"tur": "ek", "desen": e, "hedef": "", "gorulen": g} for e, g in ekler)
            if not ekler:
                eslesmeyen.append(s)
        kalan_b = [t for t in b if not any(len(os.path.commonprefix([s, t])) >= 3 for s in a)]
        if eslesmeyen and len(eslesmeyen) == len(kalan_b):
            for s, t in zip(eslesmeyen, kalan_b, strict=True):
                # işlev sözcükleri (ile, ve, kaç…) başka bir şeye eşlenmez: yerleri cümlenin yapısıdır
                if not _SAYI.match(s) and not _SAYI.match(t) and s not in _DOLGU_OLAMAZ:
                    out.append({"tur": "es", "desen": s, "hedef": t})
        else:
            for s in eslesmeyen:
                dolgu(s)
    tekil = {(k["tur"], k["desen"], k["hedef"]): k for k in out}
    return list(tekil.values())[:EN_COK_ADAY]


def _kumeler(n: int) -> list[tuple[int, ...]]:
    return [c for boy in range(1, min(n, EN_COK_KUME) + 1) for c in itertools.combinations(range(n), boy)]


def _cumle_imi(sozler: list[str]) -> str:
    """Aynı cümlenin sayıları değişmiş hâli "farklı cümle" sayılmasın diye sayılar atılır."""
    return " ".join("#" if _SAYI.match(s) else s for s in sozler)


class Kurallar:
    """Kurallar ``tampon_kurallari.json`` dosyasında durur (``yol`` None ise yalnızca bellekte)."""

    def __init__(self, yol: Path | None) -> None:
        self.yol = yol
        self._k: dict[str, dict[str, Any]] = {}
        if yol is not None and yol.exists():
            try:
                v = json.loads(yol.read_text(encoding="utf-8"))
                self._k = {k["id"]: k for k in v.get("kurallar", []) if isinstance(k, dict) and "id" in k}
            except (OSError, ValueError):
                self._k = {}

    def _yaz(self) -> None:
        if self.yol is None:
            return
        self.yol.parent.mkdir(parents=True, exist_ok=True)
        veri = json.dumps({"kurallar": list(self._k.values())}, ensure_ascii=False, indent=1)
        fd, gecici = tempfile.mkstemp(dir=self.yol.parent, prefix=".kural-", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(veri)
        os.replace(gecici, self.yol)

    @staticmethod
    def _durum(k: dict[str, Any]) -> str:
        n, h = len(k["cumleler"]), int(k.get("hata", 0))
        if h and h >= n:
            return "supheli"
        return "dogrulandi" if n >= DOGRULANMA else "aday"

    def _say(self, kurallar: list[dict[str, Any]], cumle: str, ornek: str) -> None:
        im = _cumle_imi(sozcukler(cumle))
        for k in kurallar:
            if im not in k["cumleler"]:
                k["cumleler"].append(im)
                k["ornekler"] = (k["ornekler"] + [ornek.strip()[:200]])[-5:]
            k["kullanim"] = int(k.get("kullanim", 0)) + 1
            k["durum"] = self._durum(k)

    def ogren(
        self, cumle: str, ceviri: str, beklenen: Any, deneme: Deneme, model: str = ""
    ) -> list[dict[str, Any]]:
        """Tamponun işe yarayan çevirisinden kural öğrenir. ``beklenen``: çekirdeğin çeviriye verdiği cevap.

        Adayların en küçük alt kümesi aranır: uygulandığında çekirdek cümleyi kendisi anlamalı ve aynı cevabı
        vermeli. Bulunamazsa hiçbir şey öğrenilmez."""
        aday = adaylar(cumle, ceviri)
        if not aday:
            return []
        sozler, hedef = sozcukler(cumle), _ozet(beklenen)
        for kume in _kumeler(len(aday)):
            secilen = [aday[i] for i in kume]
            yeni = " ".join(uygula(sozler, secilen))
            if not yeni or yeni == " ".join(sozler):
                continue
            y = deneme(yeni)
            if y is None or _ozet(y) != hedef:
                continue
            ogrenilen = []
            for a in secilen:
                kid = _kimlik(a["tur"], a["desen"], a["hedef"])
                k = self._k.get(kid) or {
                    "id": kid,
                    **a,
                    "kaynak": KAYNAK,
                    "model": model,
                    "olusturma": time.time(),
                    "cumleler": [],
                    "ornekler": [],
                    "kullanim": 0,
                    "hata": 0,
                    "durum": "aday",
                }
                self._k[kid] = k
                ogrenilen.append(k)
            self._say(ogrenilen, cumle, f"{cumle.strip()} → {yeni}")
            self._yaz()
            return ogrenilen
        return []

    def anla(self, cumle: str, deneme: Deneme) -> tuple[Any, str, list[dict[str, Any]]] | None:
        """Çekirdeğin anlamadığı cümleye öğrenilmiş kuralları uygular; tutarsa (cevap, cümle, kurallar)."""
        sozler = sozcukler(cumle)
        uyan = [k for k in self._k.values() if k.get("durum") != "supheli" and _uyar_mi(k, sozler)]
        uyan.sort(key=lambda k: (-len(k["cumleler"]), k["olusturma"]))
        uyan = uyan[:EN_COK_ADAY]
        denenen: set[str] = set()
        # Önce öğrenilmiş kuralların hepsi birden (mantığın tamamı), tutmazsa daha küçük kümeler.
        kumeler = [tuple(range(len(uyan))), *sorted(_kumeler(len(uyan)), key=len, reverse=True)]
        for kume in kumeler[:EN_COK_DENEME]:
            secilen = [uyan[i] for i in kume]
            yeni = " ".join(uygula(sozler, secilen))
            if not yeni or yeni == " ".join(sozler) or yeni in denenen:
                continue
            denenen.add(yeni)
            y = deneme(yeni)
            if y is not None:
                self._say(secilen, cumle, f"{cumle.strip()} → {yeni}")
                self._yaz()
                return y, yeni, secilen
        return None

    def yanlis(self, kimlikler: list[str]) -> list[dict[str, Any]]:
        """Kullanıcı "yanlış" dedi: o cevaptaki kuralların her birine hata yazılır."""
        out = []
        for kid in kimlikler:
            k = self._k.get(kid)
            if k is not None:
                k["hata"] = int(k.get("hata", 0)) + 1
                k["durum"] = self._durum(k)
                out.append(k)
        if out:
            self._yaz()
        return out

    def sil(self, kid: str) -> bool:
        if self._k.pop(kid, None) is None:
            return False
        self._yaz()
        return True

    def hepsini_sil(self) -> int:
        n = len(self._k)
        self._k = {}
        self._yaz()
        return n

    def liste(self) -> list[dict[str, Any]]:
        return sorted(self._k.values(), key=lambda k: k["olusturma"])


def aciklama(k: dict[str, Any], dil: str = "tr") -> str:
    """Kuralın tek cümlelik anlatımı."""
    d = k.get("gorulen") or k["desen"] if k["tur"] == "ek" else k["desen"]
    if dil == "en":
        return {
            "dolgu": f"“{d}” is a filler word; it doesn't change the meaning",
            "ek": f"the suffix “-{d}” (in any vowel-harmony form) doesn't change the meaning of the root",
            "es": f"“{d}” means “{k['hedef']}” here",
        }[k["tur"]]
    return {
        "dolgu": f"“{d}” bir dolgu sözcük; anlamı değiştirmez",
        "ek": f"“-{d}” eki (ünlü uyumuyla her biçimi) kökün anlamını değiştirmiyor",
        "es": f"“{d}” burada “{k['hedef']}” demek",
    }[k["tur"]]
