"""Vikipedi işaretlemesinden (wikitext) düz Türkçe metin.

Kendi temizleyicimiz; dış kütüphane yok. Amaç dil modeli için *okunur düzyazı*: bilgi kutuları,
tablolar, kaynak notları, dosya ve kategori bağlantıları atılır; bağlantıların görünen metni
korunur; "Kaynakça", "Dış bağlantılar" gibi bölümlerden sonrası kesilir.

Temizlik doğrusal tarama ile yapılır (iç içe şablonlar ``{{a|{{b}}}}`` ve iç içe bağlantılar
``[[Dosya:x|açıklama [[y]]]]`` düzenli ifadelerle güvenle çıkarılamaz).

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: derlem.hat, derlem.tartisma
"""

from __future__ import annotations

import html
import re

#: Atılan bağlantı ad alanları (Türkçe ve İngilizce adlarıyla)
DROP_NS = ("dosya", "file", "resim", "image", "kategori", "category", "medya", "media")
#: Bu başlıklardan sonrası makalenin düzyazısı değildir
STOP_SECTIONS = ("kaynakça", "kaynaklar", "dış bağlantılar", "ayrıca bakınız", "notlar", "dipnotlar",
                 "kaynak", "bibliyografya", "ek okumalar", "konuyla ilgili yayınlar", "references",
                 "external links", "see also")
#: İçeriği tümüyle atılan etiketler
DROP_TAGS = ("ref", "math", "gallery", "timeline", "syntaxhighlight", "source", "score", "hiero", "chem",
             "ce", "graph", "mapframe", "maplink", "imagemap", "templatedata", "nowiki", "pre", "references",
             "poem", "code", "table")

_COMMENT = re.compile(r"<!--.*?-->", re.S)
_SELF_TAG = re.compile(r"<(?:" + "|".join(DROP_TAGS) + r")\b[^>]*/>", re.I)
_DROP_TAG = re.compile(r"<(" + "|".join(DROP_TAGS) + r")\b[^>]*>.*?</\1\s*>", re.I | re.S)
_ANY_TAG = re.compile(r"</?[a-zA-Z][^>]*>")
_EXT_LINK = re.compile(r"\[(?:https?:|ftp:)?//[^\s\]]+(?:\s+([^\]]*))?\]")
_BARE_URL = re.compile(r"https?://\S+")
_MAGIC = re.compile(r"__[A-ZÇĞİÖŞÜ]+__")
_HEADING = re.compile(r"^(={2,6})\s*(.*?)\s*\1\s*$")
_QUOTES = re.compile(r"'{2,5}")
_SPACES = re.compile(r"[ \t ]+")


def _strip_balanced(text: str, open_: str, close: str) -> str:
    """``open_ … close`` bloklarını iç içe olanlarla birlikte siler (ör. ``{{ … }}``)."""
    out: list[str] = []
    depth = 0
    i = 0
    n = len(text)
    lo, lc = len(open_), len(close)
    while i < n:
        if text.startswith(open_, i):
            depth += 1
            i += lo
        elif depth and text.startswith(close, i):
            depth -= 1
            i += lc
        else:
            if depth == 0:
                out.append(text[i])
            i += 1
    return "".join(out)


def _tables(text: str) -> str:
    """``{| … |}`` tablolarını (iç içe olanlarla) satır düzeyinde siler."""
    out = []
    depth = 0
    for line in text.split("\n"):
        s = line.lstrip()
        if s.startswith("{|"):
            depth += 1
            continue
        if depth and s.startswith("|}"):
            depth -= 1
            continue
        if depth == 0:
            out.append(line)
    return "\n".join(out)


def _links(text: str) -> str:
    """``[[hedef|metin]]`` → metin, ``[[hedef]]`` → hedef; dosya/kategori/dil bağlantıları atılır."""
    out: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text.startswith("[[", i):
            # eşleşen ]]'yi bul (iç içe bağlantılarla)
            depth = 0
            j = i
            while j < n:
                if text.startswith("[[", j):
                    depth += 1
                    j += 2
                elif text.startswith("]]", j):
                    depth -= 1
                    j += 2
                    if depth == 0:
                        break
                else:
                    j += 1
            inner = text[i + 2: j - 2] if depth == 0 else text[i + 2:]
            out.append(_link_text(inner))
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def _link_text(inner: str) -> str:
    target, _, label = inner.partition("|")
    t = target.strip().lower()
    ns = t.split(":", 1)[0].strip(" :") if ":" in t else ""
    if t.startswith(":"):  # [[:Kategori:x]] bağlantı olarak görünür; metni yine de atılır
        ns = t[1:].split(":", 1)[0]
    if ns in DROP_NS:
        return ""
    if ns and re.fullmatch(r"[a-z]{2,3}(-[a-z]+)?", ns) and not label:
        return ""  # dillerarası bağlantı: [[en:Foo]]
    shown = label if label else target
    if "|" in shown:  # [[a|b|c]] gibi bozuk biçimler
        shown = shown.split("|")[-1]
    return _links(shown) if "[[" in shown else shown


def temizle(wikitext: str) -> list[str]:
    """Bir makalenin wikitext'inden düzyazı paragrafları (temizlenmiş, boşlukları düzeltilmiş)."""
    t = wikitext.replace("\r\n", "\n")
    t = _COMMENT.sub("", t)
    t = _SELF_TAG.sub("", t)
    t = _DROP_TAG.sub("", t)
    t = _strip_balanced(t, "{{", "}}")
    t = _strip_balanced(t, "{|", "|}") if "{|" in t else t
    t = _tables(t)
    t = _links(t)
    t = _EXT_LINK.sub(lambda m: m.group(1) or "", t)
    t = _BARE_URL.sub("", t)
    t = _ANY_TAG.sub("", t)
    t = _MAGIC.sub("", t)
    t = _QUOTES.sub("", t)
    t = html.unescape(t)
    t = _INVISIBLE.sub("", t)  # yumuşak tire, sıfır genişlikli boşluklar
    t = t.replace("\u00a0", " ")

    paras: list[str] = []
    cur: list[str] = []

    def flush() -> None:
        if cur:
            p = _SPACES.sub(" ", " ".join(cur)).strip()
            if p:
                paras.append(p)
            cur.clear()

    for line in t.split("\n"):
        s = line.strip()
        h = _HEADING.match(s)
        if h:
            flush()
            title = h.group(2).strip().lower()
            if title in STOP_SECTIONS:
                break
            continue
        if not s:
            flush()
            continue
        if s[0] in "*#:;":  # liste öğeleri ayrı paragraf
            flush()
            s = s.lstrip("*#:; ")
            if s:
                cur.append(s)
                flush()
            continue
        if s.startswith("|") or s.startswith("!"):  # artık tablo hücresi
            continue
        cur.append(s)
    flush()
    return [_fix_punct(p) for p in paras]


_INVISIBLE = re.compile("[\u00ad\u200b\u200c\u200d\u2060\ufeff]")
_SPACE_PUNCT = re.compile(r"\s+([,.;:!?)])")
_EMPTY_PARENS = re.compile(r"\(\s*(?:[^()\s]{1,30}:)?\s*[,;]?\s*\)")  # "( )", "(Yunanca:)"


# Düz metin olarak yazılmış dipnot işaretleri: "…imzalandı[7]", "Zvonaryova [12]", "[cite: 11]".
# "a[1] = 70" gibi kod/dizi yazımı korunur (ardından "=" geliyorsa dokunulmaz).
_FOOTNOTE = re.compile(r"\s?\[(?:\d{1,3}|(?:cite|kaynak|citation|not)[^\]\[]{0,20})\](?!\s*=)", re.IGNORECASE)
# Sohbet botlarından kopyalanmış metinlerin artıkları: ":contentReference[oaicite:5]{index=5}"
_OAICITE = re.compile(r":?contentReference\[oaicite:\d+\]\{index=\d+\}")
# Matematik etiketi dışında kalmış LaTeX ("\dot{f}", "\dim M"): bu paragraflar düzyazı değil
_LATEX = re.compile(r"\\[A-Za-z]{2,}")


def _fix_punct(p: str) -> str:
    p = _OAICITE.sub("", p)
    p = _FOOTNOTE.sub("", p)
    p = _EMPTY_PARENS.sub("", p)  # silinen şablonlardan kalan "( )"
    p = _SPACE_PUNCT.sub(r"\1", p)
    return _SPACES.sub(" ", p).strip()


_LETTER = re.compile(r"[^\W\d_]", re.U)


def iyi_paragraf(p: str, en_az_sozcuk: int = 6) -> bool:
    """Dil modeli için işe yarar paragraf mı: yeterince uzun, çoğunlukla harf, artık işaretleme yok."""
    words = p.split()
    if len(words) < en_az_sozcuk:
        return False
    letters = len(_LETTER.findall(p))
    if letters < 0.6 * len(p.replace(" ", "")):
        return False
    if _LATEX.search(p):
        return False
    return not any(m in p for m in ("{{", "}}", "[[", "]]", "{|", "|}", "<ref", "&lt;"))
