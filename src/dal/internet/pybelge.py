"""Python belgelerinden sınayarak öğrenmek: bak, çalıştır, karşılaştır; yalnızca tutanı öğren.

docs.python.org sayfasındaki her tanımın (fonksiyon, sınıf, metot) imzası ve ``>>>`` örnekleri okunur.
Örnekler Arboris'in kum havuzunda, ayrı ve sınırlı bir Python sürecinde çalıştırılır; Python'un kendi
``doctest`` düzeneğiyle her örneğin çıktısı belgedekiyle karşılaştırılır. Arboris'in öğrendiği şey belgenin
cümleleri değil, **kendi çalıştırıp gördüğü** davranıştır: "şu girdide şu sonucu verdi, belge de böyle diyor".

Güvenlik: yalnızca yan etkisiz modüllerin örnekleri çalıştırılır (dosya, ağ, süreç, işletim sistemi modülleri
yok); örnek başka bir modül içe aktarıyorsa ya da dosya açıyorsa o örnek çalıştırılmaz ve bu söylenir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: kod.kum_havuzu
    Kullananlar: internet.bilgi, internet.yardimci, katki
"""

from __future__ import annotations

import builtins
import html
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from typing import Any

from dal.kod.kum_havuzu import calistir

# Kullanıcının kendi Python sürümünün belgesi: başka sürümün örneği bu bilgisayarda farklı davranabilir.
KOK = f"https://docs.python.org/{sys.version_info.major}.{sys.version_info.minor}/library/"
LISANS = "PSF lisansı"

# Örnekleri çalıştırılabilen, yan etkisiz modüller.
GUVENLI = frozenset(
    [
        "math",
        "cmath",
        "statistics",
        "fractions",
        "decimal",
        "numbers",
        "random",
        "string",
        "re",
        "textwrap",
        "difflib",
        "unicodedata",
        "collections",
        "itertools",
        "functools",
        "operator",
        "heapq",
        "bisect",
        "array",
        "copy",
        "pprint",
        "reprlib",
        "enum",
        "dataclasses",
        "json",
        "base64",
        "binascii",
        "hashlib",
        "hmac",
        "zlib",
        "struct",
        "datetime",
        "calendar",
        "html",
        "keyword",
        "graphlib",
        "builtins",
    ]
)
_GOMULU_TURLER = frozenset(
    {
        "str",
        "list",
        "dict",
        "set",
        "tuple",
        "int",
        "float",
        "bytes",
        "frozenset",
        "range",
        "bytearray",
        "memoryview",
        "complex",
        "bool",
        "object",
        "type",
    }
)
_SAYFA_ADI = re.compile(r"^[a-z_][a-z0-9_]*$")
_TANIM = re.compile(r'<dt class="sig sig-object py" id="([\w.]+)">(.*?)</dt>', re.S)
_PRE = re.compile(r"<pre>(.*?)</pre>", re.S)
_ICE_AKTAR = re.compile(r"^\s*(?:>>>|\.\.\.)\s*(?:import\s+([\w.]+)|from\s+([\w.]+)\s+import)", re.M)
_TEHLIKE = re.compile(r"\b(open|exec|eval|compile|__import__|input|breakpoint|exit|quit)\s*\(")


def _duz(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", s))


@dataclass(slots=True)
class Ornek:
    kod: str  # örneğin girdi satırları (belgedeki)
    beklenen: str  # belgedeki çıktı
    gorulen: str  # Arboris'in kum havuzunda gördüğü
    tuttu: bool

    @property
    def baglam_eksik(self) -> bool:
        """Örnek belgenin başka bir yerinde tanımlanan bir ada dayanıyor: çelişki değil, sınanamadı."""
        return not self.tuttu and self.gorulen.startswith("NameError")


@dataclass(slots=True)
class Tanim:
    ad: str  # "statistics.median"
    imza: str  # "statistics.median(data)"
    adres: str
    ornekler: list[Ornek] = field(default_factory=list)
    calistirilmayan: str = ""  # neden çalıştırılmadığı (varsa)

    @property
    def tutan(self) -> int:
        return sum(o.tuttu for o in self.ornekler)

    @property
    def celisen(self) -> int:
        return sum(not o.tuttu and not o.baglam_eksik for o in self.ornekler)

    @property
    def sinandi(self) -> bool:
        """En az bir örnek tuttu ve hiçbiri belgeyle çelişmedi (bağlamı eksik olanlar sayılmaz)."""
        return self.tutan > 0 and self.celisen == 0

    def sozluk(self) -> dict[str, Any]:
        return asdict(self)


def sayfa_adresi(ad: str) -> str | None:
    """ "statistics.median" → statistics sayfası; "str.zfill" → stdtypes; "len" → functions."""
    bas = ad.split(".")[0]
    if bas in _GOMULU_TURLER:
        return KOK + "stdtypes.html"
    if "." not in ad and ad in dir(builtins):
        return KOK + "functions.html"
    return KOK + f"{bas}.html" if _SAYFA_ADI.match(bas) else None


def tanimlar(sayfa: str, adres: str) -> list[Tanim]:
    """Sayfadaki tanımlar ve her birinin hemen altındaki ``>>>`` örnek blokları (sonraki tanıma kadar)."""
    out: list[Tanim] = []
    eslesmeler = list(_TANIM.finditer(sayfa))
    for i, m in enumerate(eslesmeler):
        bitis = eslesmeler[i + 1].start() if i + 1 < len(eslesmeler) else len(sayfa)
        govde = sayfa[m.end() : bitis]
        # tanımın kendi <dd>'si bitince dur: sonraki örnekler üst tanıma (ör. sınıfa) aittir
        derinlik = 0
        for d in re.finditer(r"<(/?)dl[\s>]", govde):
            derinlik += -1 if d.group(1) else 1
            if derinlik < 0:
                govde = govde[: d.start()]
                break
        imza = " ".join(_duz(m.group(2)).replace("¶", "").split())
        imza = re.sub(r"(?<=[.(])\s+|\s+(?=[.()])", "", imza)  # "statistics. median(data )" → bitişik
        t = Tanim(m.group(1), imza, f"{adres}#{m.group(1)}")
        bloklar = [_duz(p) for p in _PRE.findall(govde)]
        t.ornekler = [Ornek(b, "", "", False) for b in bloklar if ">>>" in b]
        out.append(t)
    return out


_SINAYICI = r"""
import doctest, json
modul = {modul!r}
kaynak = {kaynak!r}
ortam = {{}}
exec("import " + modul + "\nfrom " + modul + " import *", ortam)
sonuc = []
class Kosucu(doctest.DocTestRunner):
    def report_success(self, out, test, ornek, gorulen):
        sonuc.append([ornek.source, ornek.want, gorulen, True])
    def report_failure(self, out, test, ornek, gorulen):
        sonuc.append([ornek.source, ornek.want, gorulen, False])
    def report_unexpected_exception(self, out, test, ornek, bilgi):
        sonuc.append([ornek.source, ornek.want, bilgi[0].__name__ + ": " + str(bilgi[1])[:200], False])
k = Kosucu(optionflags=doctest.ELLIPSIS | doctest.NORMALIZE_WHITESPACE)
for i, blok in enumerate(kaynak):
    t = doctest.DocTestParser().get_doctest(blok, ortam, "ornek" + str(i), None, 0)
    k.run(t, out=lambda s: None, clear_globs=False)
print(json.dumps(sonuc))
"""


def sina(t: Tanim) -> Tanim:
    """Tanımın örneklerini kum havuzunda çalıştırır ve belgeyle karşılaştırır."""
    modul = t.ad.split(".")[0]
    if modul in _GOMULU_TURLER or modul in dir(builtins):
        modul = "builtins"  # str.zfill, len…: dilin kendisi
    if modul not in GUVENLI:
        t.calistirilmayan = f"`{modul}` yan etkisi olabilecek modüller arasında; örneklerini çalıştırmıyorum"
        t.ornekler = []
        return t
    bloklar = []
    for o in t.ornekler:
        disari = {a or b for a, b in _ICE_AKTAR.findall(o.kod)} - set(GUVENLI) - {""}
        if not disari and not _TEHLIKE.search(o.kod):
            bloklar.append(o.kod)
    if not bloklar:
        t.calistirilmayan = (
            "örnekleri güvenle çalıştırılamıyor (başka modül ya da dosya kullanıyor)" if t.ornekler else ""
        )
        t.ornekler = []
        return t
    g = calistir(_SINAYICI.format(modul=modul, kaynak=bloklar), sure=10.0)
    try:
        sonuc = json.loads(g.cikti.strip().splitlines()[-1]) if g.cikti.strip() else []
    except (json.JSONDecodeError, IndexError):
        sonuc = []
    if g.hata and not sonuc:
        t.calistirilmayan = f"kum havuzunda çalıştırılamadı ({g.hata})"
        t.ornekler = []
        return t
    t.ornekler = [Ornek(k.strip(), b.strip(), gr.strip(), bool(tu)) for k, b, gr, tu in sonuc]
    return t


def ogren_sayfa(sayfa: str, adres: str, hedef: str | None = None) -> list[Tanim]:
    """Sayfadaki (ya da yalnızca ``hedef``) tanımları okur ve sınar."""
    ts = tanimlar(sayfa, adres)
    if hedef is not None:
        ts = [t for t in ts if t.ad == hedef or t.ad.endswith("." + hedef)]
    return [sina(t) for t in ts]
