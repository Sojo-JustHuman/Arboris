"""Türkçe metin katmanı: küçük harf, sayıların yazımı ve okunuşu, ekler.

Sayılar iki biçimde gelir:

* **Rakamla**: ``12``, ``1.000.000`` (nokta binlik ayırıcı: noktadan sonra tam üç rakamlık
  gruplar), ``3,5`` ya da ``3.5`` (ondalık), ekli: ``12'ye``, ``7'yi``, ``1000'den``.
* **Yazıyla**: ``bin iki yüz otuz dört``, bitişik ``onbeş``, ``ikibin``, ekli ``yediyi``,
  ``dördü`` (t → d yumuşaması), ``sekize``, ``üçten``; ondalık ``üç virgül beş``.

Ekler atılmaz, sınıflandırılır: çıkarmada *-den* eki eksileni, bölmede *-e* eki böleni
gösterir (``1000'den 1 çıkar`` = 1000 − 1, ``48'i 6'ya böl`` = 48 ÷ 6). Anlama katmanı
işlenenlerin rolünü bu eklerden okur.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: arayuz.dallar, dil.aciklama, dil.anlam, dil.anlama, dil.ayrinti, dil.durum,
        dil.fiil, dil.hatira, dil.istek_analizi, dil.konusma, dil.model.onisleme, dil.roller,
        dil.sohbet, dil.uretec, dil.zincir, internet.kavram, kod.cumle, kod.cumle_cevap,
        kod.etkilesim_canta, kod.etkilesim_cevap, kod.etkilesim_deger, kod.etkilesim_oku,
        kod.etkilesim_tamam, kod.istek, kod.ogretim, kullanici, onegitim.anlama, tampon.katman
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

_LOWER = str.maketrans({"I": "ı", "İ": "i"})


def tr_lower(text: str) -> str:
    """Türkçe küçük harf: I → ı, İ → i (Python'un ``lower``'ı I'yı i yapar)."""
    return text.translate(_LOWER).lower()


_FOLD = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def fold(text: str) -> str:
    """Türkçe karaktersiz biçim: "üç yüz" → "uc yuz". Kullanıcılar sık sık böyle yazar; anlama
    katmanı her şeyi bu biçimde karşılaştırır. (Sayılarda iki biçim arasında çakışma yoktur.)"""
    return tr_lower(text).translate(_FOLD)


class Case(StrEnum):
    """Sayının aldığı hâl eki."""

    YALIN = "yalin"
    BELIRTME = "belirtme"  # -ı/-i/-u/-ü: 7'yi
    YONELME = "yonelme"  # -a/-e: 6'ya
    BULUNMA = "bulunma"  # -da/-de
    AYRILMA = "ayrilma"  # -dan/-den: 1000'den
    TAMLAYAN = "tamlayan"  # -ın/-in: 5'in
    VASITA = "vasita"  # -la/-le: 3'le
    DIGER = "diger"


_SUFFIXES: list[tuple[str, Case]] = []
for _forms, _case in (
    ("ı i u ü yı yi yu yü", Case.BELIRTME),
    ("a e ya ye", Case.YONELME),
    ("da de ta te", Case.BULUNMA),
    ("dan den tan ten", Case.AYRILMA),
    ("ın in un ün nın nin nun nün", Case.TAMLAYAN),
    ("la le yla yle", Case.VASITA),
):
    _SUFFIXES += [(f, _case) for f in _forms.split()]
# İyelik/özellik ekleri ("karesi", "toplamı" gibi sözcüklere değil sayılara gelenler): sonucu
# değiştirmez ama tanınmalı ki sayı sözcüğü bozulmasın.
_EXTRA = ("dir dır dur dür tir tır tur tür ler lar ken li lı lu lü lik lık luk lük")
_SUFFIX_CASE = {fold(k): v for k, v in _SUFFIXES}


def suffix_case(s: str) -> Case | None:
    """Ekin hâli; tanınmayan ek için None."""
    s = fold(s.strip("'’"))
    if not s:
        return Case.YALIN
    if s in _SUFFIX_CASE:
        return _SUFFIX_CASE[s]
    if s in {fold(x) for x in _EXTRA.split()}:
        return Case.DIGER
    return None


# ------------------------------------------------------------------ yazıyla sayılar
_UNITS = {"sıfır": 0, "bir": 1, "iki": 2, "üç": 3, "dört": 4, "dörd": 4, "beş": 5, "altı": 6,
          "yedi": 7, "sekiz": 8, "dokuz": 9}
_TENS = {"on": 10, "yirmi": 20, "otuz": 30, "kırk": 40, "elli": 50, "altmış": 60, "yetmiş": 70,
         "seksen": 80, "doksan": 90}
_SCALES = {"bin": 10**3, "milyon": 10**6, "milyar": 10**9, "trilyon": 10**12}
_UNITS = {fold(k): v for k, v in _UNITS.items()}
_TENS = {fold(k): v for k, v in _TENS.items()}
_HUNDRED = fold("yüz")
_MORPHEMES = sorted([*_UNITS, *_TENS, _HUNDRED, *_SCALES], key=len, reverse=True)


def _segment(word: str) -> tuple[list[str], str] | None:
    """Sözcüğü sayı morfemlerine ve kalan eke ayırır: ``onbeşe`` → (["on", "beş"], "e")."""
    best: tuple[list[str], str] | None = None

    def walk(rest: str, acc: list[str]) -> None:
        nonlocal best
        if acc and suffix_case(rest) is not None \
                and (best is None or len("".join(best[0])) < len("".join(acc))):
            best = (list(acc), rest)
        for m in _MORPHEMES:
            if rest.startswith(m):
                walk(rest[len(m):], [*acc, m])

    walk(word, [])
    return best


def _value(morphemes: list[str]) -> int | None:
    """Morfemlerin değeri; Türkçe sayı dilbilgisine uymuyorsa None.

    Dilbilgisi: grup = [birler] yüz? onlar? birler? ; sayı = (grup ölçek)* grup?
    ölçekler soldan sağa küçülmeli (``bin milyon`` geçersiz).
    """
    total = 0
    group = 0
    stage = 0  # grup içinde: 0 başlangıç, 1 birler (yüzden önce), 2 yüz, 3 onlar, 4 birler
    last_scale = None
    for m in morphemes:
        if m in _UNITS:
            if stage >= 4 or (stage == 1):
                return None
            v = _UNITS[m]
            if m == "sifir" and (morphemes != ["sifir"]):
                return None
            group += v
            stage = 1 if stage == 0 else 4
        elif m in _TENS:
            if stage >= 3 or stage == 1:
                return None
            group += _TENS[m]
            stage = 3
        elif m == _HUNDRED:
            if stage >= 2:
                return None
            if stage == 1 and group == 1:
                return None  # "bir yüz" denmez
            group = (group or 1) * 100
            stage = 2
        else:
            scale = _SCALES[m]
            if last_scale is not None and scale >= last_scale:
                return None
            if m == "bin" and stage == 1 and group == 1:
                return None  # "bir bin" denmez
            total += (group or 1) * scale
            group, stage, last_scale = 0, 0, scale
        if stage == 1:
            stage = 1  # birler yüzden önce gelebilir ("iki yüz"); sonra yalnızca yüz ya da ölçek
    return total + group


@dataclass(frozen=True, slots=True)
class NumWord:
    value: int | float
    case: Case
    words: int  # kaç sözcük tükettiği


def read_number_words(words: list[str], i: int) -> NumWord | None:
    """``words[i:]`` başındaki yazıyla sayıyı okur (en uzun geçerli dizi). Ek yalnızca son sözcükte."""
    words = [fold(w) for w in words]
    best: NumWord | None = None
    morphemes: list[str] = []
    j = i
    while j < len(words):
        seg = _segment(words[j])
        if seg is None:
            break
        ms, suffix = seg
        trial = morphemes + ms
        v = _value(trial)
        if v is None:
            break
        case = suffix_case(suffix) or Case.DIGER
        best = NumWord(v, case, j - i + 1)
        if suffix:
            break  # ekli sözcük sayının sonudur
        morphemes = trial
        j += 1
    if best is not None and best.case is Case.YALIN and i + best.words + 1 < len(words) \
            and words[i + best.words] == "virgul":
        frac = read_number_words(words, i + best.words + 1)
        if frac is not None:
            digits = _fraction_digits(words[i + best.words + 1: i + best.words + 1 + frac.words])
            value = float(f"{int(best.value)}.{digits}") if digits else best.value
            return NumWord(value, frac.case, best.words + 1 + frac.words)
    return best


def _fraction_digits(words: list[str]) -> str:
    """Virgülden sonrası rakam rakam (``üç virgül bir dört`` → 3,14) ya da sayı olarak okunur."""
    out = []
    for w in words:
        seg = _segment(w)
        if seg is None:
            return ""
        v = _value(seg[0])
        if v is None:
            return ""
        out.append(str(v))
    return "".join(out)


# ------------------------------------------------------------------ rakamla sayılar
_DIGIT_NUM = re.compile(r"^(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)(['’]?[a-zçğıöşüâîû]*)$")


def read_digit_number(token: str) -> tuple[int | float, Case] | None:
    m = _DIGIT_NUM.match(token)
    if m is None:
        return None
    raw, suffix = m.groups()
    case = suffix_case(suffix)
    if case is None:
        return None
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", raw):
        return int(raw.replace(".", "")), case
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+,\d+", raw):  # 1.234,5
        return float(raw.replace(".", "").replace(",", ".")), case
    if "," in raw or "." in raw:
        return float(raw.replace(",", ".")), case
    return int(raw), case


# ------------------------------------------------------------------ yazım
def fmt_number(v: object) -> str:
    """Türkçe yazım: 1.234.567 ve 3,5. Tam değerli ondalık sayı tam sayı gibi yazılır."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, float):
        if v.is_integer() and abs(v) < 1e15:
            v = int(v)
        else:
            text = f"{v:.10g}"
            if "e" in text:
                return text.replace(".", ",")
            whole, _, frac = text.partition(".")
            return f"{fmt_number(int(whole)) if whole not in ('-0',) else '-0'}{',' + frac if frac else ''}"
    sign = "-" if v < 0 else ""
    s = str(abs(v))
    groups = []
    while s:
        groups.append(s[-3:])
        s = s[:-3]
    return sign + ".".join(reversed(groups))


OP_TEXT = {"+": "+", "-": "−", "*": "×", "/": "÷", "^": "^"}


def fmt_question(op: str, a: object, b: object) -> str:
    return f"{fmt_number(a)} {OP_TEXT.get(op, op)} {fmt_number(b)}"
