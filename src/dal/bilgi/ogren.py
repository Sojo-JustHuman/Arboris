"""Belgeden öğrenmek: metinden formül ve sabit çıkarıp kitabın kendi örnekleriyle sınamak.

Arboris bir belgeyi (kitap, ders notu, makale) yalnızca alıntılamak için değil, ondan **bilgi** çıkarmak için
okur. Çıkardıkları kitabın cümleleri değil, bilginin kendisidir:

* **Formül:** ``E = h f`` gibi; sol tarafta tek bir sembol, sağda sembollerle yazılmış bir ifade.
* **Sabit:** "Planck sabiti h = 6,626 × 10⁻³⁴ J·s" gibi; sayı ve birimiyle.

**Sınama.** Bir formül, kitabın yakınındaki çözümlü örnekle sınanır: örnekte formüldeki bütün semboller
için değer verilmişse (``f = 5,0 × 10¹⁴ Hz``, ``E = 3,3 × 10⁻¹⁹ J``), Arboris sağ tarafı **kendisi
hesaplar** ve kitabın sonucuyla karşılaştırır; birimleri de ayrıca denetler (iki tarafın boyutu aynı mı).

* ``dogrulandi``: sonuç tuttu (en çok %3 fark: kitaplar yuvarlar) ve birimler tutuyor.
* ``supheli``: örnek sonuç tutmadı ya da birimler tutmuyor (yanlış okunmuş formül, ya da kitapta hata).
* ``sinanmadi``: yakında uygun örnek yok. Birimleri biliniyorsa ``birim_uygun`` ayrıca yazılır.

PDF'ten çıkan metinde formüller sık bozulur (üsler, kesirler); yanlış okunan bir formül örnekle tutmayacağı
için ``dogrulandi`` olamaz. Bu yüzden yalnızca doğrulananlara güvenilir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: bilgi.formul_cevap
    Kullananlar: bilgi.belgeler, bilgi.formul_cevap
"""

from __future__ import annotations

import ast
import hashlib
import math
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Any

# ------------------------------------------------------------------------------------------- birimler
# boyut: (kg, m, s, A, K)
Boyut = tuple[int, int, int, int, int]
BOS: Boyut = (0, 0, 0, 0, 0)
_TEMEL: dict[str, tuple[float, Boyut]] = {
    "m": (1.0, (0, 1, 0, 0, 0)),
    "s": (1.0, (0, 0, 1, 0, 0)),
    "g": (1e-3, (1, 0, 0, 0, 0)),
    "A": (1.0, (0, 0, 0, 1, 0)),
    "K": (1.0, (0, 0, 0, 0, 1)),
    "Hz": (1.0, (0, 0, -1, 0, 0)),
    "N": (1.0, (1, 1, -2, 0, 0)),
    "J": (1.0, (1, 2, -2, 0, 0)),
    "W": (1.0, (1, 2, -3, 0, 0)),
    "Pa": (1.0, (1, -1, -2, 0, 0)),
    "C": (1.0, (0, 0, 1, 1, 0)),
    "V": (1.0, (1, 2, -3, -1, 0)),
    "Ω": (1.0, (1, 2, -3, -2, 0)),
    "T": (1.0, (1, 0, -2, -1, 0)),
    "eV": (1.602176634e-19, (1, 2, -2, 0, 0)),
    "min": (60.0, (0, 0, 1, 0, 0)),
    "Å": (1e-10, (0, 1, 0, 0, 0)),
}
_ONEK = {
    "k": 1e3,
    "M": 1e6,
    "G": 1e9,
    "T": 1e12,
    "m": 1e-3,
    "μ": 1e-6,
    "µ": 1e-6,
    "u": 1e-6,
    "n": 1e-9,
    "p": 1e-12,
    "f": 1e-15,
    "c": 1e-2,
}
_UST = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻", "0123456789-")


def _birim_tek(s: str) -> tuple[float, Boyut] | None:
    m = re.fullmatch(r"([A-Za-zΩμµÅ]+)(?:\^?([-−⁻]?[0-9⁰¹²³⁴⁵⁶⁷⁸⁹]+))?", s)
    if not m:
        return None
    ad, us = m.group(1), m.group(2)
    us_i = int(us.translate(_UST).replace("−", "-")) if us else 1
    if ad in _TEMEL:
        o, b = _TEMEL[ad]
    elif ad == "kg":
        o, b = 1.0, (1, 0, 0, 0, 0)
    elif len(ad) > 1 and ad[0] in _ONEK and ad[1:] in _TEMEL and not (ad[0] == "c" and ad[1:] != "m"):
        o, b = _ONEK[ad[0]] * _TEMEL[ad[1:]][0], _TEMEL[ad[1:]][1]
    else:
        return None
    return o**us_i, tuple(x * us_i for x in b)  # type: ignore[return-value]


def birim_coz(s: str) -> tuple[float, Boyut] | None:
    """ "J·s", "m/s²", "kg m s-2", "eV" → (SI çarpanı, boyut). Tanınmayan bir parça varsa None."""
    s = s.strip()
    if not s:
        return None
    parcalar = re.split(r"(/)", re.sub(r"\s*([·⋅*/])\s*", r" \1 ", s))
    olcek, boyut, bolme = 1.0, [0, 0, 0, 0, 0], False
    for p in " ".join(parcalar).split():
        if p in ("·", "⋅", "*"):
            continue
        if p == "/":
            bolme = True
            continue
        b = _birim_tek(p)
        if b is None:
            return None
        k = -1 if bolme else 1
        olcek *= b[0] ** k
        for i in range(5):
            boyut[i] += k * b[1][i]
    return olcek, (boyut[0], boyut[1], boyut[2], boyut[3], boyut[4])


# --------------------------------------------------------------------------------------------- sayılar
_SAYI = re.compile(
    r"(?P<isaret>[-−–]?)\s*(?P<govde>\d+(?:[.,]\d+)?)"
    r"(?:\s*(?:[eE](?P<e>[-−–+]?\d+))"
    r"|\s*[×x·⋅*]\s*10\s*(?:\^\s*)?(?P<us>[-−–⁻]?\s?[0-9⁰¹²³⁴⁵⁶⁷⁸⁹]{1,3}))?"
)


def sayi_coz(m: re.Match[str]) -> float:
    g = float(m.group("govde").replace(",", "."))
    if m.group("e"):
        g *= 10 ** int(m.group("e").replace("−", "-").replace("–", "-"))
    elif m.group("us"):
        us = m.group("us").translate(_UST).replace("−", "-").replace("–", "-").replace(" ", "")
        g *= 10 ** int(us)
    return -g if m.group("isaret") else g


_SEMBOL = r"(?:Δ?[A-Za-zΑ-Ωα-ω](?:_?[0-9A-Za-z]{1,3})?)"
_ATAMA = re.compile(
    rf"(?<![\w]){_SEMBOL}\s*=\s*{_SAYI.pattern}(?P<birim>(?:\s*[·⋅/]?\s*[A-Za-zΩμµÅ]+(?:\^?[-−⁻]?[0-9⁰¹²³⁴⁵⁶⁷⁸⁹]+)?(?![\w])(?!\s*=))*)"
)
_ATAMA_SOL = re.compile(rf"(?<![\w])({_SEMBOL})\s*=\s*$")


@dataclass
class Deger:
    sembol: str
    si: float
    boyut: Boyut | None
    metin: str


def atamalar(metin: str) -> list[Deger]:
    """ "f = 5,0 × 10¹⁴ Hz" gibi değer atamaları. Birim tanınmazsa boyut None, değer olduğu gibi."""
    out = []
    for m in _ATAMA.finditer(metin):
        bas = m.group(0)
        sembol = bas.split("=")[0].strip()
        deger = sayi_coz(m)
        birim_metin = (m.group("birim") or "").strip()
        # birimin sonundaki sözcükler birim değilse ("Hz olan" gibi) birimi kısalt
        b = None
        sozcukler = birim_metin.split()
        while sozcukler:
            b = birim_coz(" ".join(sozcukler))
            if b:
                break
            sozcukler = sozcukler[:-1]
        sayi_metni = bas[: len(bas) - len(m.group("birim") or "")].strip()
        if b:
            out.append(Deger(sembol, deger * b[0], b[1], (sayi_metni + " " + " ".join(sozcukler)).strip()))
        else:
            ilk = (birim_metin.split() or [""])[0].lstrip("·⋅/")
            birime_benzer = (
                bool(re.fullmatch(r"[A-Za-zΩμµÅ]{1,3}(?:\^?[-−⁻]?[0-9⁰¹²³⁴⁵⁶⁷⁸⁹]+)?", ilk))
                and ilk.casefold() not in _DUR_SOZ
            )
            out.append(Deger(sembol, deger, None if birime_benzer else BOS, sayi_metni))
    return out


# --------------------------------------------------------------------------------------------- formüller
_IZINLI = {
    "sqrt": math.sqrt,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "exp": math.exp,
    "ln": math.log,
    "log": math.log10,
    "pi": math.pi,
}
_FORMUL = re.compile(rf"(?<![\w=<>])(?P<sol>{_SEMBOL})\s*=\s*(?P<sag>[^=;:\n]{{1,90}})")
#: Formülün bittiği yer: bu sözcüklerden biri, ya da 4+ harfli bir sözcük, ya da Türkçe harfli bir sözcük.
_DUR_SOZ = {
    "ile",
    "ve",
    "ise",
    "için",
    "olur",
    "da",
    "de",
    "ki",
    "the",
    "is",
    "and",
    "or",
    "of",
    "for",
    "with",
    "by",
    "in",
    "at",
    "we",
    "so",
    "if",
    "as",
    "to",
    "an",
    "a",
    "on",
    "it",
    "be",
    "are",
    "was",
    "has",
}


def _sag_kirp(sag: str) -> str:
    """Formülün sağ tarafını, arkasından gelen cümleden ayırır ("h f ile verilir" → "h f")."""
    sag = re.split(r"(?<=[^\d])[.,;:](?:\s|$)|[,;:](?=\s)", sag, maxsplit=1)[0]
    out = []
    for j in re.findall(r"\S+", sag):
        temiz = j.strip(".,;:")
        if (
            temiz.casefold() in _DUR_SOZ
            or re.search(r"[çğıöşüÇĞİÖŞÜ]", temiz)
            or (re.fullmatch(r"[A-Za-z]{4,}", temiz) and temiz not in _IZINLI)
        ):
            break
        out.append(j)
    return " ".join(out).rstrip(".,;:")


_HARF = r"[A-Za-zΑ-Ωα-ω]"


def _ifadeye(sag: str) -> str | None:
    """Kitaptaki yazımı Python ifadesine çevirir; olmazsa None."""
    s = sag.strip().rstrip(".")
    s = (
        s.replace("×", "*")
        .replace("·", "*")
        .replace("⋅", "*")
        .replace("−", "-")
        .replace("–", "-")
        .replace("²", "^2")
        .replace("³", "^3")
        .replace("½", "(1/2)")
        .replace("π", "pi")
    )
    s = re.sub(r"√\s*\(", "sqrt(", s)
    s = re.sub(rf"√\s*({_HARF}\w*)", r"sqrt(\1)", s)
    if re.search(r"[^\w\s+\-*/^().ΑΩα-ω]", s):
        return None
    jetonlar = re.findall(rf"\d+(?:\.\d+)?|{_HARF}+[0-9]*(?:_\w+)?|[+\-*/^()]", s)
    if "".join(jetonlar) != re.sub(r"\s+", "", s):
        return None
    out: list[str] = []
    for j in jetonlar:
        if re.fullmatch(rf"{_HARF}+[0-9]*(?:_\w+)?", j) and j not in _IZINLI:
            govde = re.match(rf"{_HARF}+", j).group(0)  # type: ignore[union-attr]
            kuyruk = j[len(govde) :]
            if len(govde) > 1 and not kuyruk and len(govde) <= 3:
                parca = list(govde)  # "hf" → h·f (sınamada yanlışsa tutmaz)
            elif len(govde) > 1 and len(govde) > 3:
                return None  # uzun sözcük: formül değil, metin
            else:
                parca = [j]
            for i, p in enumerate(parca):
                if i:
                    out.append("*")
                if out and (out[-1] not in "+-*/^("):
                    out.append("*")
                out.append(p)
            continue
        onune_carpi = re.fullmatch(r"\d+(?:\.\d+)?", j) or j == "(" or j in _IZINLI
        if onune_carpi and out and out[-1] not in "+-*/^(" and not (j == "(" and out[-1] in _IZINLI):
            out.append("*")
        out.append(j)
    ifade = " ".join(out).replace("^", "**")
    try:
        agac = ast.parse(ifade, mode="eval")
    except SyntaxError:
        return None
    for n in ast.walk(agac):
        if not isinstance(
            n,
            (
                ast.Expression,
                ast.BinOp,
                ast.UnaryOp,
                ast.Name,
                ast.Constant,
                ast.Call,
                ast.Load,
                ast.Add,
                ast.Sub,
                ast.Mult,
                ast.Div,
                ast.Pow,
                ast.USub,
                ast.UAdd,
            ),
        ):
            return None
        if isinstance(n, ast.Call) and not (isinstance(n.func, ast.Name) and n.func.id in _IZINLI):
            return None
    return ifade


def semboller(ifade: str) -> list[str]:
    return sorted(
        {
            n.id
            for n in ast.walk(ast.parse(ifade, mode="eval"))
            if isinstance(n, ast.Name) and n.id not in _IZINLI
        }
    )


def hesapla(ifade: str, degerler: dict[str, float]) -> float:
    return float(
        eval(
            compile(ast.parse(ifade, mode="eval"), "<formul>", "eval"),
            {"__builtins__": {}},
            {**_IZINLI, **degerler},
        )
    )


def boyut_hesapla(ifade: str, boyutlar: dict[str, Boyut]) -> Boyut | None:
    """İfadenin boyutu; toplanan şeylerin boyutu farklıysa ya da bilinmiyorsa None."""

    def git(n: ast.AST) -> Boyut | None:
        if isinstance(n, ast.Expression):
            return git(n.body)
        if isinstance(n, ast.Constant):
            return BOS
        if isinstance(n, ast.Name):
            return BOS if n.id == "pi" else boyutlar.get(n.id)
        if isinstance(n, ast.UnaryOp):
            return git(n.operand)
        if isinstance(n, ast.Call):
            ic = git(n.args[0]) if n.args else None
            if ic is None:
                return None
            if isinstance(n.func, ast.Name) and n.func.id == "sqrt":
                return tuple(x // 2 for x in ic) if all(x % 2 == 0 for x in ic) else None  # type: ignore[return-value]
            return BOS if ic == BOS else None
        if isinstance(n, ast.BinOp):
            a, b = git(n.left), git(n.right)
            if isinstance(n.op, ast.Pow):
                if (
                    a is None
                    or not isinstance(n.right, ast.Constant)
                    or not isinstance(n.right.value, int | float)
                ):
                    return None
                us = n.right.value
                return tuple(int(x * us) for x in a) if float(us).is_integer() else None  # type: ignore[return-value]
            if a is None or b is None:
                return None
            if isinstance(n.op, ast.Mult):
                return tuple(x + y for x, y in zip(a, b, strict=True))  # type: ignore[return-value]
            if isinstance(n.op, ast.Div):
                return tuple(x - y for x, y in zip(a, b, strict=True))  # type: ignore[return-value]
            return a if a == b else None
        return None

    return git(ast.parse(ifade, mode="eval"))


# ---------------------------------------------------------------------------------------------- öğrenme
@dataclass
class Ogrenilen:
    tur: str  # "formul" | "sabit"
    metin: str  # kısa gösterim: "E = h*f"
    sira: int  # belgedeki paragraf numarası
    veri: dict[str, Any] = field(default_factory=dict)
    durum: str = "sinanmadi"

    @property
    def kimlik(self) -> str:
        return "ogr-" + hashlib.sha256(f"{self.tur}|{self.metin}".encode()).hexdigest()[:14]


_SABIT_SOZ = re.compile(r"\bsabit|\bconstant", re.IGNORECASE)
YAKIN = 5  # formülden sonra örnek aranacak paragraf sayısı
TOLERANS = 0.03


def _degerler(paragraflar: list[tuple[int, str]]) -> dict[int, list[Deger]]:
    return {s: atamalar(p) for s, p in paragraflar}


def cikar(paragraflar: Iterable[tuple[int, str]]) -> list[Ogrenilen]:
    """Paragraflardan formül ve sabitleri çıkarır ve sınar. ``paragraflar``: (sıra, metin).

    Bir formülün örneği, formülün paragrafı ve ardından gelen (en çok ``YAKIN``) paragraflarda aranır; başka
    bir formülün geçtiği paragrafta konu değişmiş sayılır ve arama durur. Örnekte verilmeyen semboller için
    yalnızca belgede **sabit** olarak tanıtılmış değerler kullanılır (ör. Planck sabiti)."""
    pl = list(paragraflar)
    degerler = _degerler(pl)
    sonuc: dict[str, Ogrenilen] = {}
    sabitler: dict[str, Deger] = {}
    adaylar: list[tuple[int, Ogrenilen, str, str, list[str]]] = []
    for idx, (sira, metin) in enumerate(pl):
        for d in degerler[sira]:
            cumle = next((c for c in re.split(r"(?<=[.!?])\s+", metin) if d.metin in c), metin)
            if _SABIT_SOZ.search(cumle) and d.boyut is not None:
                o = Ogrenilen(
                    "sabit",
                    d.metin,
                    sira,
                    {"sembol": d.sembol, "si": d.si, "boyut": list(d.boyut)},
                    "kaynakta",
                )
                sonuc.setdefault(o.kimlik, o)
                sabitler.setdefault(d.sembol, d)
        for m in _FORMUL.finditer(metin):
            sol, sag = m.group("sol"), _sag_kirp(m.group("sag"))
            if not sag or _SAYI.fullmatch(sag.strip()) or re.match(r"\s*[-−–]?\d", sag):
                continue  # sayı ataması, formül değil
            ifade = _ifadeye(sag)
            if not ifade:
                continue
            sag_semboller = semboller(ifade)
            if not sag_semboller or sol in sag_semboller:
                continue
            o = Ogrenilen(
                "formul",
                f"{sol} = {guzel(ifade)}",
                sira,
                {"sol": sol, "sag": ifade, "kitapta": f"{sol} = {sag}"[:120]},
            )
            adaylar.append((idx, o, sol, ifade, sag_semboller))
    # sembollerin anlamı ("E": "enerjisi") aynı belgeden; sohbette formülü adıyla bulmak için
    from dal.bilgi.formul_cevap import anlamlari_cikar

    tum_semboller = {s for _, _, a_sol, _, a_sag in adaylar for s in [a_sol, *a_sag]} | set(sabitler)
    anlamlar = anlamlari_cikar((p for _, p in pl), tum_semboller)
    for _, a_o, a_sol, _, a_sag in adaylar:
        a_o.veri["anlamlar"] = {s: anlamlar[s] for s in [a_sol, *a_sag] if s in anlamlar}
    formullu = {idx for idx, *_ in adaylar}
    birimler: dict[str, Boyut] = {s: d.boyut for s, d in sabitler.items() if d.boyut is not None}
    for ds in degerler.values():  # birim denetimi için: sembolün belgedeki birimi
        for d in ds:
            if d.boyut is not None:
                birimler.setdefault(d.sembol, d.boyut)
    for idx, o, sol, ifade, sag_semboller in adaylar:
        if o.kimlik in sonuc and sonuc[o.kimlik].durum == "dogrulandi":
            continue
        pencereler: list[tuple[dict[str, Deger], set[str]]] = []
        birikmis: dict[str, Deger] = {}
        for k in range(idx, min(len(pl), idx + YAKIN + 1)):
            if k > idx and k in formullu:
                break
            for d in degerler[pl[k][0]]:
                birikmis[d.sembol] = d
            pencereler.append((dict(birikmis), {d.sembol for d in degerler[pl[k][0]]}))
        _sina(o, sol, ifade, sag_semboller, pencereler, sabitler, birimler)
        eski = sonuc.get(o.kimlik)
        if eski is None or o.durum == "dogrulandi" or (eski.durum == "sinanmadi" and o.durum == "supheli"):
            sonuc[o.kimlik] = o
    return list(sonuc.values())


def _sina(
    o: Ogrenilen,
    sol: str,
    ifade: str,
    sag_semboller: list[str],
    pencereler: list[tuple[dict[str, Deger], set[str]]],
    ortak: dict[str, Deger],
    birimler: dict[str, Boyut],
) -> None:
    gerekli = [sol, *sag_semboller]
    tutmayan = None
    for yerel, bu_paragrafta in pencereler:
        if sol not in bu_paragrafta:  # sonuç bu paragrafta verilmeli
            continue
        secilen = {s: yerel.get(s) or ortak.get(s) for s in gerekli}
        if any(v is None for v in secilen.values()):
            continue
        bul: dict[str, Deger] = {s: v for s, v in secilen.items() if v is not None}
        try:
            hesap = hesapla(ifade, {s: v.si for s, v in bul.items() if s != sol})
        except (ZeroDivisionError, OverflowError, ValueError, TypeError, NameError):
            continue
        beklenen = bul[sol].si
        boyutlar = {s: v.boyut for s, v in bul.items() if v.boyut is not None}
        sag_boyut = boyut_hesapla(ifade, boyutlar)
        sol_boyut = bul[sol].boyut
        birim_tutuyor = None if sag_boyut is None or sol_boyut is None else sag_boyut == sol_boyut
        fark = abs(hesap - beklenen) / max(abs(beklenen), 1e-300)
        ornek = {
            "degerler": {s: bul[s].metin for s in sag_semboller},
            "kitabin_metni": bul[sol].metin,
            "kitabin_sonucu": beklenen,
            "arboris_hesabi": hesap,
            "fark": round(fark, 4),
            "birim_tutuyor": birim_tutuyor,
        }
        if fark <= TOLERANS and birim_tutuyor is not False:
            o.durum, o.veri["ornek"] = "dogrulandi", ornek
            return
        tutmayan = tutmayan or ornek
    if tutmayan:
        o.durum, o.veri["ornek"] = "supheli", tutmayan
        return
    if all(s in birimler for s in gerekli):
        sag_b = boyut_hesapla(ifade, birimler)
        o.veri["birim_uygun"] = sag_b is not None and sag_b == birimler[sol]
        if sag_b is not None and sag_b != birimler[sol]:
            o.durum = "supheli"


def guzel(ifade: str) -> str:
    """Python ifadesini okunur yazıya çevirir: ``h * f`` → ``h·f``, ``v ** 2`` → ``v²``."""
    s = ifade.replace(" ", "").replace("**2", "²").replace("**3", "³").replace("**", "^").replace("*", "·")
    return s.replace("sqrt", "√").replace("pi", "π")


def ozet(ogrenilenler: list[Ogrenilen]) -> dict[str, int]:
    s = {"formul": 0, "sabit": 0, "dogrulandi": 0, "supheli": 0, "sinanmadi": 0}
    for o in ogrenilenler:
        s[o.tur] += 1
        if o.tur == "formul":
            s[o.durum] += 1
    return s


# ------------------------------------------------------------------------------- kullanıcının düzeltmesi
class DuzeltmeHatasi(ValueError):
    """Kullanıcının yazdığı düzeltme okunamadı; mesajı kullanıcıya gösterilir."""


def _kullanici_ifadesi(sag: str) -> str:
    """Kullanıcının yazdığı sağ tarafı Python ifadesine çevirir. Kitaptan okurken yapılan tahminler (``hf`` → h·f)
    burada yapılmaz: kullanıcı ``qc`` yazdıysa o tek bir semboldür; çarpım için ``*`` ya da ``·`` yazılır."""
    s = (sag.strip().rstrip(".").replace("×", "*").replace("·", "*").replace("⋅", "*").replace("−", "-")
         .replace("–", "-").replace("²", "**2").replace("³", "**3").replace("½", "(1/2)").replace("π", "pi")
         .replace("^", "**"))
    s = re.sub(r"√\s*\(", "sqrt(", s)
    s = re.sub(r"√\s*([^\W\d]\w*|\d+(?:\.\d+)?)", r"sqrt(\1)", s)
    s = re.sub(r"(\d),(\d)", r"\1.\2", s)  # Türkçe ondalık virgül
    try:
        agac = ast.parse(s, mode="eval")
    except SyntaxError as e:
        raise DuzeltmeHatasi(f"“{sag}” ifadesini okuyamadım; çarpım için * ya da · kullan (ör. 2*q_c)") from e
    izinli = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Name, ast.Constant, ast.Call, ast.Load, ast.Add, ast.Sub,
              ast.Mult, ast.Div, ast.Pow, ast.USub, ast.UAdd)
    for n in ast.walk(agac):
        if not isinstance(n, izinli) or (isinstance(n, ast.Constant) and not isinstance(n.value, (int, float))):
            raise DuzeltmeHatasi(f"“{sag}” içinde formülde kullanılamayacak bir şey var")
        if isinstance(n, ast.Call) and not (isinstance(n.func, ast.Name) and n.func.id in _IZINLI):
            adlar = ", ".join(sorted(k for k in _IZINLI if k not in ("pi", "e")))
            raise DuzeltmeHatasi(f"“{sag}” içinde bilmediğim bir işlev var; kullanabileceklerim: {adlar}")
    return ast.unparse(agac)


def elle_ogren(paragraflar: list[tuple[int, str]], sira: int, tur: str, metin: str) -> Ogrenilen:
    """Kullanıcının düzelttiği bir formülü ya da sabiti, belgenin aynı yerindeki örneklerle yeniden sınar.

    ``tur``: ``formul`` ("t1 = t0 + 2*q_c") ya da ``sabit`` ("h = 6,626 × 10^-34 J·s"). Formül, kitaptan okunan
    formüller gibi sınanır: formülün paragrafı ve ardından gelen paragraflarda çözümlü bir örnek aranır."""
    metin = metin.strip()
    if tur == "sabit":
        ds = atamalar(metin)
        if len(ds) != 1:
            raise DuzeltmeHatasi("sabiti “sembol = değer birim” biçiminde yaz (ör. h = 6,626 × 10^-34 J·s)")
        d = ds[0]
        return Ogrenilen("sabit", d.metin, sira, {"sembol": d.sembol, "si": d.si, "boyut": list(d.boyut or BOS)},
                         "kaynakta")
    m = re.fullmatch(r"\s*([^\W\d][\w]*)\s*=\s*(.+)", metin)
    if not m:
        raise DuzeltmeHatasi("formülü “sol = sağ” biçiminde yaz (ör. t1 = t0 + 2*q_c)")
    sol, ifade = m.group(1), _kullanici_ifadesi(m.group(2))
    sag_semboller = semboller(ifade)
    if not sag_semboller:
        raise DuzeltmeHatasi("sağ tarafta hiç sembol yok; bu bir formül değil, sabit gibi görünüyor")
    if sol in sag_semboller:
        raise DuzeltmeHatasi(f"{sol} iki tarafta da geçiyor; formül “{sol} = …” biçiminde, {sol} yalnızca solda olmalı")
    o = Ogrenilen("formul", f"{sol} = {guzel(ifade)}", sira, {"sol": sol, "sag": ifade, "kitapta": metin[:120]})
    degerler = _degerler(paragraflar)
    sabitler: dict[str, Deger] = {}
    birimler: dict[str, Boyut] = {}
    for s_, p in paragraflar:
        for d in degerler[s_]:
            cumle = next((c for c in re.split(r"(?<=[.!?])\s+", p) if d.metin in c), p)
            if _SABIT_SOZ.search(cumle) and d.boyut is not None:
                sabitler.setdefault(d.sembol, d)
            if d.boyut is not None:
                birimler.setdefault(d.sembol, d.boyut)
    idx = next((i for i, (s_, _) in enumerate(paragraflar) if s_ == sira), 0)
    pencereler: list[tuple[dict[str, Deger], set[str]]] = []
    birikmis: dict[str, Deger] = {}
    for k in range(idx, min(len(paragraflar), idx + YAKIN + 1)):
        for d in degerler[paragraflar[k][0]]:
            birikmis[d.sembol] = d
        pencereler.append((dict(birikmis), {d.sembol for d in degerler[paragraflar[k][0]]}))
    _sina(o, sol, ifade, sag_semboller, pencereler, sabitler, birimler)
    from dal.bilgi.formul_cevap import anlamlari_cikar

    anlamlar = anlamlari_cikar((p for _, p in paragraflar), {sol, *sag_semboller})
    o.veri["anlamlar"] = {s: anlamlar[s] for s in [sol, *sag_semboller] if s in anlamlar}
    return o
