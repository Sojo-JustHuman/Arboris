"""Eklerden anlamak: Türkçe hesap cümlelerini sözcük sırasına değil, eklerin verdiği **rollere** bakarak çözmek.

Türkçede kimin neye ne yaptığını büyük ölçüde ekler söyler: "-i" işlemin nesnesini, "-e" yönünü, "-den"
çıkış noktasını, "ile" eşlikçiyi. Bu yüzden "şunu bir de ikiyle çarp bakalım ne çıkıyor" ezberlenmiş bir kalıba
benzemese de mantıkla çözülür:

    çarp     → işlem kökü (çarpma)
    şunu     → gösterme + belirtme eki: önceki sonuç, işlemin nesnesi
    ikiyle   → "iki" + vasıta eki: neyle çarpılacağı
    bir de, bakalım, ne çıkıyor → işleme bir rol katmıyor; hesaba katılmaz ve bu açıkça söylenir

Kural anlayıcısı (``dal.dil.anlama``) tanımadığı tek bir sözcükte bile cümleyi bırakır; bu bilinçli bir
güvenliktir ("3 elma ile 5 armut" gibi problem metinlerinde tahmin etmemek için). Bu çözümleyici o güvenliği
bozmadan genişletir: rolü olmayan sözcükleri yok sayar ama **hangi sözcükleri yok saydığını cevapta yazar**, ve
şu durumlarda hiç tahmin etmez:

* birden çok işlem kökü ("çarpıp ekle"): sıra belirsiz;
* olumsuzluk ya da koşul ("çarpma", "çarpmadan önce", "değil", "eğer"): anlam tersine dönebilir;
* sayının hemen ardından gelen ad ("3 elma", "5 tane"): gerçek dünya problemi;
* yarım, kat, yüzde gibi işlemi değiştiren sözcükler;
* rolleri dolduracak sayılar eksik ya da fazla.

Yalnızca kural anlayıcısı anlamadığında çalışır; anladığı her şeyi aynen bırakır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.anlama, dil.metin
    Kullananlar: dil.sohbet
"""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass, field
from typing import Any

from dal.dil.anlama import _FILLER, _VERB_OK, Hesap, Tok, _verb_hesap, sozel_problem_mi, tokenize
from dal.dil.metin import Case, fold, tr_lower

# İşlem kökleri (katlanmış biçim: ç→c, ı→i, ö→o, ü→u, ş→s, ğ→g).
_KOKLER: list[tuple[str, str]] = [("topla", "+"), ("ekle", "+"), ("cikar", "-"), ("carp", "*"), ("bol", "/")]
# Kökten sonra gelebilen, anlamı değiştirmeyen fiil ekleri: rica (-sana, -sene), tezlik (-ıver), emir (-ın),
# öneri (-alım), istek (-sen), koşul (-arsak), yeterlik (-abilir), zarf-fiil (-ıp), geniş zaman (-ar/-er/-ir).
# Ünlüler katlanmış biçimde: a/e, i (ı/i), u (u/ü). "y" kaynaştırma harfi: "toplayıver".
_FIIL_EKI = re.compile(
    r"^y?(?:[iu]ver)?"
    r"(?:sana|sene|in|iniz|un|unuz|alim|elim|sen|san|arsak|ersek|irsak|ursak|arsan|ersen|irsen|ursen"
    r"|abilir|ebilir|abilirsin|ebilirsin|ip|up|ar|er|ir|ur|t|tir|tiver|tsana|tsene)?$"
)
# Adlaşmış işlem: "47 ile 36'nın çarpımı(nı)", "farkı", "toplamı", "bölümü"
_AD = re.compile(r"^(carpim|toplam|fark|bolum)(i|ini|u|unu)$")
_AD_ISLEM = {"carpim": "*", "toplam": "+", "fark": "-", "bolum": "/"}
# Tekli: "7'nin karesi(ni)", "3'ün küpü(nü)"
_TEKLI = re.compile(r"^(kare|kup)(si|sini|u|unu)$")
# Gösterme: "şunu", "şuna"… (çekirdek bu/o/sonuç biçimlerini zaten tanıyor)
_SU = {
    "sunu": Case.BELIRTME,
    "suna": Case.YONELME,
    "sundan": Case.AYRILMA,
    "sununla": Case.VASITA,
    "sunla": Case.VASITA,
}
# Anlamı tersine çevirebilen ya da işlemi değiştiren sözcükler: görülürse tahmin edilmez.
_GUVENSIZ = re.compile(
    r"^(degil\w*|eger|once\w*|sonra\w*|yerine|haric|disinda|kadar|yari\w*|kat|kati\w*|katin\w*|yuzde\w*"
    r"|ceyrek\w*|\w+madan|\w+meden|\w+mazsa|\w+mezse|\w+mayin|\w+meyin|\w+masan\w*|\w+mesen\w*)$"
)
# Sayının hemen ardından gelebilen, ad olmayan sözcükler
_SAYI_ARDI = {"ile", "ve", "ya", "da", "de", "kac", "eder", "olur", "yapar", "mi", "mu", "misin", "musun"}
# "bir de", "bi daha": sayı değil, söz parçacığı
_PARCACIK = re.compile(r"\b(bir|bi)\s+(de|da|daha)\b")


@dataclass(slots=True)
class RolCozumu:
    hesap: Hesap
    katilmayan: list[str] = field(default_factory=list)
    ortuk_onceki: bool = False  # işlenenlerden biri yazılmadı; önceki sonuç kullanıldı

    def not_metni(self) -> str:
        parca = []
        if self.ortuk_onceki:
            parca.append("ikinci sayıyı yazmadığın için önceki sonucu kullandım")
        if self.katilmayan:
            parca.append("hesaba katmadığım sözcükler: " + ", ".join(f"“{s}”" for s in self.katilmayan))
        return "; ".join(parca)


def _fiil_islemi(sozcuk: str) -> str | None:
    """Sözcük bir işlem fiiliyse işlemi; olumsuz ya da adlaşmışsa ("çarpma") "!"; değilse None."""
    for kok, op in _KOKLER:
        if sozcuk.startswith(kok):
            kalan = sozcuk[len(kok) :]
            if re.match(r"^y?m[ae]", kalan):
                return "!"
            if _FIIL_EKI.match(kalan):
                return op
    m = _AD.match(sozcuk)
    return _AD_ISLEM[m.group(1)] if m else None


def coz(metin: str, son_deger: Any = None) -> RolCozumu | None:
    """Hesap cümlesini rollerden çözer; güvenle çözemezse None (tahmin yok)."""
    t = tr_lower(metin).strip()
    if not t or sozel_problem_mi(t):
        return None
    asil = {fold(w): w for w in re.findall(r"[^\W\d_]+", t)}  # katlanmış → kullanıcının yazdığı
    katilmayan: list[str] = [m.group(0) for m in _PARCACIK.finditer(fold(t))]
    t = _PARCACIK.sub(" ", fold(t))
    toks = tokenize(t)
    # fiilden hemen önceki "bir" sayı değil, söz parçacığıdır: "47'yi 36 ile bir çarp"
    toks = [
        x
        for i, x in enumerate(toks)
        if not (
            x.kind == "num"
            and x.text == "bir"
            and i + 1 < len(toks)
            and toks[i + 1].kind == "word"
            and _fiil_islemi(toks[i + 1].text) is not None
        )
    ]
    if any(x.kind in ("op", "eq", "lp", "rp") for x in toks):
        return None  # işaretli ifadeler çekirdeğin işi
    for i, x in enumerate(toks):
        if x.kind == "word" and x.text in _SU:
            toks[i] = Tok("ref", case=_SU[x.text], text=x.text)

    islemler: list[str] = []
    tekli: list[int] = []
    for x in toks:
        if x.kind != "word":
            continue
        if _GUVENSIZ.match(x.text):
            return None
        op = _fiil_islemi(x.text)
        if op == "!":
            return None
        if op is not None:
            islemler.append(op)
        m = _TEKLI.match(x.text)
        if m:
            tekli.append(2 if m.group(1) == "kare" else 3)
    if len(islemler) + len(tekli) != 1:
        return None  # işlem yok ya da birden çok (sıra belirsiz)

    # problem metni bekçisi: eksiz sayının hemen ardından ad ("3 elma", "5 tane"). Ek almış sayıda ("8'i hemen")
    # ad öbeği ekle biter; ardından gelen sözcük o sayının adı olamaz.
    for a, b in itertools.pairwise(toks):
        if (
            a.kind == "num"
            and a.case is Case.YALIN
            and b.kind == "word"
            and b.text not in _SAYI_ARDI
            and _fiil_islemi(b.text) is None
            and not _TEKLI.match(b.text)
        ):
            return None

    isleyenler = [x for x in toks if x.kind in ("num", "ref")]
    if any(x.kind == "ref" for x in isleyenler) and son_deger is None:
        return None
    ortuk = False

    def deger(x: Tok) -> Any:
        return son_deger if x.kind == "ref" else x.value

    for x in toks:
        if (
            x.kind == "word"
            and x.text not in _FILLER
            and x.text not in _VERB_OK
            and _fiil_islemi(x.text) is None
            and not _TEKLI.match(x.text)
        ):
            katilmayan.append(asil.get(x.text, x.text))

    if tekli:
        if len(isleyenler) != 1:
            return None
        return RolCozumu(Hesap("^", deger(isleyenler[0]), tekli[0]), katilmayan)

    op = islemler[0]
    items: list[tuple[Any, Case]] = [(deger(x), x.case) for x in isleyenler]
    if (
        len(items) == 1
        and son_deger is not None
        and items[0][1] in (Case.VASITA, Case.YONELME, Case.YALIN, Case.BELIRTME, Case.AYRILMA)
    ):
        # "ikiyle çarp", "3'e böl", "5 ekle", "2 çıkar": yazılmayan işlenen önceki sonuçtur.
        # Çıkarmada önceki sonuç eksilen, bölmede bölünendir; "-den" alan sayı ise kendisi eksilendir.
        if op == "-" and items[0][1] is Case.AYRILMA:
            items = [items[0], (son_deger, Case.YALIN)]
        else:
            onceki_hal = Case.AYRILMA if op == "-" else Case.BELIRTME
            items = [(son_deger, onceki_hal), items[0]]
        ortuk = True
    if len(items) != 2 and op in ("-", "/"):
        return None
    if len(items) < 2:
        return None
    return RolCozumu(_verb_hesap(op, items), katilmayan, ortuk)
