"""İngilizce konuşma: dili tanımak, İngilizce isteği niyete çevirmek, sonucu İngilizce söylemek.

Arboris bir mesajın dilini tahmin eder ve **aynı dilde** cevap verir. İngilizce anlama şimdilik
kurallara dayanır (Türkçedeki gibi): hesap ("what is 47 times 36", "divide 10 by 4"), "how did you
find it", "are you sure", selamlaşma, teşekkür, "what can you do", bilgi soruları ("what is X")
ve kod istekleri. İngilizcede henüz söyleyemediği bir şeyi Türkçe söyler ve bunu açıkça belirtir;
uydurma çeviri yapmaz.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.anlama
    Kullananlar: arayuz.dallar, arayuz.sunucu, dil.sohbet, tampon.katman
"""

from __future__ import annotations

import math
import re
from typing import Any

from dal.dil.anlama import (
    Acikla,
    BilgiSor,
    Guven,
    Hesap,
    Kimsin,
    Koken,
    Onay,
    Selam,
    Tesekkur,
    Veda,
    Yetenek,
)

_TR_HARF = re.compile(r"[çğışöüÇĞİŞÖÜ]")
_EN_SOZ = {
    "what", "whats", "what's", "is", "the", "how", "much", "many", "did", "you", "can", "do", "does", "find", "it", "please",
    "i", "want", "need", "a", "an", "of", "to", "and", "are", "who", "where", "why", "plus", "minus", "times", "divided",
    "by", "hello", "hi", "hey", "thanks", "thank", "bye", "goodbye", "help", "calculate", "compute", "write", "make",
    "explain", "sure", "yes", "no", "function", "program", "code", "should", "would", "could", "my", "me", "your", "this",
    "that", "with", "for", "in", "on", "be", "get", "got", "show", "tell", "create", "build", "add", "subtract",
    "multiply", "divide", "power", "squared", "know", "learn", "learned", "about", "which", "there", "they", "we",
}
_TR_SOZ = {
    "ve", "bir", "bu", "ne", "nasil", "nasıl", "kac", "kaç", "mi", "mı", "mu", "mü", "icin", "için", "ile", "de", "da",
    "ben", "sen", "yap", "yaz", "arti", "artı", "eksi", "carpi", "çarpı", "bolu", "bölü", "nedir", "neresi", "kimdir",
    "merhaba", "selam", "tesekkurler", "teşekkürler", "evet", "hayir", "hayır", "tamam", "lutfen", "lütfen", "bana",
    "sana", "neden", "buldun", "bul", "hesapla", "olsun", "istiyorum", "var", "yok", "kodu", "kod",
}


def dil_tahmini(metin: str, onceki: str = "tr") -> str:
    """"en" ya da "tr". Türkçe harf varsa Türkçe; yoksa İngilizce ve Türkçe sık sözcükler sayılır.
    Yalnızca sayı ve işaretten oluşan mesajda (ör. "47*36") önceki dil korunur."""
    if _TR_HARF.search(metin):
        return "tr"
    sozler = re.findall(r"[a-z']+", metin.lower())
    if not sozler:
        return onceki
    en = sum(1 for s in sozler if s in _EN_SOZ)
    tr = sum(1 for s in sozler if s in _TR_SOZ)
    if en > tr and en >= 1:
        return "en"
    if tr > en:
        return "tr"
    return onceki


# --------------------------------------------------------------------------- sayılar ve hesap
_SAYI_SOZ = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
             "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
             "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30,
             "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100}
_SAYI = r"(-?\d+(?:[.,]\d+)?|" + "|".join(sorted(_SAYI_SOZ, key=len, reverse=True)) + r")"
_ISLEM = [
    (r"\+|plus|added to", "+"), (r"minus|-|less", "-"), (r"times|multiplied by|\*|×|x", "*"),
    (r"divided by|over|/|÷", "/"), (r"to the power of|raised to(?: the power of)?|\^|\*\*", "^"),
]
_ON = r"^(?:what(?:'s| is| are)|how much (?:is|are)|calculate|compute|evaluate|work out|tell me|can you (?:calculate|compute|tell me))?\s*"
_SON = r"\s*(?:equal|equals|make|is)?\s*\??\s*$"


def _sayi(s: str) -> float | int:
    s = s.strip().lower()
    if s in _SAYI_SOZ:
        return _SAYI_SOZ[s]
    s = s.replace(",", "") if re.fullmatch(r"-?\d{1,3}(,\d{3})+", s) else s.replace(",", ".")
    v = float(s)
    return int(v) if v.is_integer() and "." not in s else v


def hesap_niyeti(metin: str) -> Hesap | None:
    m = metin.strip().lower().rstrip(".!")
    for desen, op in _ISLEM:
        r = re.match(_ON + _SAYI + r"\s*(?:" + desen + r")\s*" + _SAYI + _SON, m)
        if r:
            return Hesap(op, _sayi(r.group(1)), _sayi(r.group(2)))
    kaliplar = [
        (r"^(?:add|sum)\s+" + _SAYI + r"\s+(?:and|to|plus)\s+" + _SAYI, "+", False),
        (r"^subtract\s+" + _SAYI + r"\s+from\s+" + _SAYI, "-", True),
        (r"^multiply\s+" + _SAYI + r"\s+(?:by|and|with)\s+" + _SAYI, "*", False),
        (r"^divide\s+" + _SAYI + r"\s+by\s+" + _SAYI, "/", False),
        (r"^(?:what(?:'s| is)\s+)?" + _SAYI + r"\s+squared", "^2", False),
        (r"^(?:what(?:'s| is)\s+)?" + _SAYI + r"\s+cubed", "^3", False),
    ]
    for desen, op, ters in kaliplar:
        r = re.match(desen + r"\s*\??$", m)
        if r:
            if op in ("^2", "^3"):
                return Hesap("^", _sayi(r.group(1)), int(op[1]))
            a, b = _sayi(r.group(1)), _sayi(r.group(2))
            return Hesap(op, b, a) if ters else Hesap(op, a, b)
    return None


def niyet(metin: str) -> Any | None:
    """İngilizce mesajın niyeti; anlaşılamazsa None."""
    h = hesap_niyeti(metin)
    if h is not None:
        return h
    m = re.sub(r"\s+", " ", metin.strip().lower()).rstrip(" .!")
    if re.match(r"^(hi|hello|hey|good (morning|afternoon|evening)|greetings)\b", m):
        return Selam()
    if re.match(r"^(thanks|thank you|thx|cheers)\b", m):
        return Tesekkur()
    if re.match(r"^(bye|goodbye|see you|good night)\b", m):
        return Veda()
    if re.search(r"\b(how did you (find|get|calculate|compute|work out|know)|explain( it| that| how)?$|show (me )?(your )?work|"
                 r"why is (it|that)|how do you know)\b", m):
        return Acikla(None)
    if re.search(r"\b(are you sure|how sure|how confident|confidence)\b", m):
        return Guven(None)
    if re.search(r"\b(where did you learn|where does (it|that) come from|what is your source|source\??$)\b", m):
        return Koken()
    if re.search(r"\b(what can you do|what do you do|help me|^help$|your (abilities|capabilities))\b", m):
        return Yetenek()
    if re.search(r"\b(who are you|what are you|your name)\b", m):
        return Kimsin()
    if re.match(r"^(yes|yeah|yep|correct|right|that'?s right|exactly)$", m):
        return Onay()
    r = re.match(r"^(?:what|who|where) (?:is|are|was|were) (?:an? |the )?(.+?)\??$", m)
    if r and not re.search(r"\d\s*[-+*/^x]\s*\d", r.group(1)):
        tur = {"what": "nedir", "who": "kimdir", "where": "nerede"}[m.split()[0]]
        return BilgiSor(tur, r.group(1).strip(), ())
    return None


# --------------------------------------------------------------------------- İngilizce yazım
ISARET = {"+": "+", "-": "−", "*": "×", "/": "÷", "^": "^"}


def sayi_yaz(v: Any) -> str:
    if isinstance(v, bool) or v is None:
        return str(v)
    if isinstance(v, int) or (isinstance(v, float) and v.is_integer() and abs(v) < 1e15):
        return f"{int(v):,}"
    if isinstance(v, float):
        if not math.isfinite(v):
            return str(v)
        s = f"{v:.10g}"
        return s if "e" in s else f"{float(s):,.10f}".rstrip("0").rstrip(".")
    return str(v)


def soru_yaz(op: str, a: Any, b: Any) -> str:
    return f"{sayi_yaz(a)} {ISARET.get(op, op)} {sayi_yaz(b)}"


ETIKET = {
    "  (hafızadan)": "  (from memory)",
    "  (hesapladım; yöntemimin tahminini de sınadım)": "  (computed; I also checked my method's prediction)",
    "  (hesapladım ve hafızama yazdım)": "  (computed and saved to memory)",
    "  (bildiğim bir yöntemle, hesap yapmadan)": "  (using a method I know, without computing)",
    "  (yakın olgulardan birleştirerek)": "  (by combining nearby facts)",
}
SINIR = {"payda sıfır olamaz": "the divisor can't be zero",
         "sıfırın negatif kuvveti tanımsız": "zero to a negative power is undefined"}

SELAM = "Hello! I'm Arboris. Ask me a calculation, how I found an answer, or give me examples to build a Python function."
TESEKKUR = "You're welcome."
VEDA = "Goodbye! Everything I learned stays on this computer."
KIMSIN = ("I'm Arboris, a local AI that runs entirely on this computer. I keep what I know as branches with "
          "evidence, show how I reached an answer, and say “I don't know” instead of guessing. I speak Turkish "
          "best; my English is still rule-based and limited.")
YETENEK = ("In English I can currently:\n"
           "- calculate: “what is 47 times 36”, “divide 10 by 4”, “12 squared”\n"
           "- explain how I got an answer: “how did you find it”, “are you sure”\n"
           "- build a small Python function from examples: “write a python function: 3 -> 9, 5 -> 25, 2 -> 4”\n"
           "- answer “what is X” from documents you dropped into the branch map\n"
           "- split a long request into items, ask before starting, and report item by item\n"
           "Everything else I can do in Turkish; my English understanding is still growing.")
ANLAMADIM = ("I didn't understand that yet; my English is still rule-based and limited. Type “what can you do” "
             "to see what I can do in English. In Turkish I understand more.")
TURKCE_NOT = "(I can only say this part in Turkish for now:)\n\n"
