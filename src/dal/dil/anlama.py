"""Anlama: Türkçe cümleden niyete.

Kuralları açık, deterministik ve test edilebilir bir çözümleyici. Bir cümlenin ne istediğini
(hesap, açıklama, güven, düzeltme, öğretme…) ve gereken değerleri çıkarır. Anlamadığı
cümlede tahmin yürütmez: ``Anlamadim`` döner; sohbet katmanı bunu dürüstçe söyler (ya da,
ayarlıysa, yerel bir dil modelinden yalnızca *niyet* ister — bkz. ``llm.py``).

Hesap soruları üç biçimde anlaşılır:

* **İşleçli**: ``12 artı 7``, ``3 + 4 * 5``, ``yüz bölü dört``, ``2 üzeri 10``, ``3 kere 5``;
* **Fiilli**: ``12 ile 7'yi topla``, ``1000'den 1 çıkar``, ``48'i 6'ya böl``, ``bunu 3 ile çarp``,
  ``5 ile 8'in çarpımı``; çıkarma ve bölmede işlenenlerin rolü eklerden okunur;
* **Tekli**: ``9'un karesi``, ``üçün küpü``.

``bunu``, ``onu``, ``sonucu`` bir önceki cevaba gönderme yapar.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.metin, math.expression
    Kullananlar: arayuz.sunucu, dil.a4_sinavi, dil.anlama_karsilastir, dil.anlayicilar,
        dil.degerlendir, dil.ingilizce, dil.llm, dil.model.anlayici, dil.model.onisleme,
        dil.roller, dil.sema, dil.sohbet, internet.yardimci, onegitim.anlama, onegitim.deney,
        onegitim.soz, tampon.katman
"""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass, field
from typing import Any

from dal.dil.metin import Case, fold, read_digit_number, read_number_words, suffix_case, tr_lower

BUILTIN_OPS = ("+", "-", "*", "/", "^")
USER_OP_SYMBOLS = "#@$&~%§¤"


# ------------------------------------------------------------------ niyetler
@dataclass(frozen=True, slots=True)
class Hesap:
    """Bir hesap sorusu. ``ifade`` boşsa tek ikili işlem: ``op(a, b)``."""

    op: str = ""
    a: Any = None
    b: Any = None
    ifade: str = ""  # çok işlemli: "3+4*5"


@dataclass(frozen=True, slots=True)
class Iddia:
    """Kullanıcı bir sonucu söylüyor: öğretme (``3 # 4 = 15``) ya da sınama (``7 çarpı 8 = 57``)."""

    op: str
    a: Any
    b: Any
    deger: Any


@dataclass(frozen=True, slots=True)
class Duzeltme:
    """Son cevap yanlış dendi; ``deger`` kullanıcının doğru dediği (verilmediyse None)."""

    deger: Any = None


@dataclass(frozen=True, slots=True)
class Onay:
    """Son cevaba (özellikle bir tahmine) "evet, doğru" dendi."""


@dataclass(frozen=True, slots=True)
class Acikla:
    """"Nasıl buldun?" — ``soru`` verilmişse önce o hesaplanır."""

    soru: Hesap | None = None


@dataclass(frozen=True, slots=True)
class Guven:
    soru: Hesap | None = None


@dataclass(frozen=True, slots=True)
class Koken:
    pass


@dataclass(frozen=True, slots=True)
class Yetenek:
    pass


@dataclass(frozen=True, slots=True)
class Kimsin:
    pass


@dataclass(frozen=True, slots=True)
class Selam:
    pass


@dataclass(frozen=True, slots=True)
class Tesekkur:
    pass


@dataclass(frozen=True, slots=True)
class Veda:
    pass


@dataclass(frozen=True, slots=True)
class Kip:
    """Hesaplama izni: ``hesap=False`` → yalnızca bildikleriyle cevap ver."""

    hesap: bool
    sonra: Hesap | None = None


@dataclass(frozen=True, slots=True)
class Icat:
    """Kendi yöntemlerini icat et."""


@dataclass(frozen=True, slots=True)
class Genelle:
    """Kullanıcının öğrettiği olgulardan kural çıkar."""

    op: str = ""


@dataclass(frozen=True, slots=True)
class Unut:
    pass


@dataclass(frozen=True, slots=True)
class BilgiSor:
    """Bilgi sorusu: derlemde aranıp kaynağıyla cevaplanır (``dal.bilgi``)."""

    tur: str  # baskent, nerede, kimdir, nedir
    konu: str
    alternatifler: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class KodIste:
    """Kod isteği: program örneklerden kurulur (``dal.kod.istek``); örnek yoksa ne gerektiği söylenir."""

    dil: str
    ornekler: tuple[tuple[tuple[Any, ...], Any], ...] = ()
    sorun: str = ""


@dataclass(frozen=True, slots=True)
class KodAcikla:
    """Kod ya da tek bir yapı açıklama isteği; cevap atlastaki kendi gözlemlerinden kurulur."""

    kaynak: str = ""
    ad: str = ""
    ayrintili: bool = False  # "ayrıntılı / satır satır açıkla": satır satır anlatım


@dataclass(frozen=True, slots=True)
class Anlamadim:
    metin: str
    neden: str = ""


Niyet = (BilgiSor | KodIste | KodAcikla | Hesap | Iddia | Duzeltme | Onay | Acikla | Guven | Koken | Yetenek | Kimsin | Selam
         | Tesekkur | Veda | Kip | Icat | Genelle | Unut | Anlamadim)


# ------------------------------------------------------------------ simgeler
@dataclass(frozen=True, slots=True)
class Tok:
    kind: str  # num, ref, op, lp, rp, eq, word
    value: Any = None
    case: Case = Case.YALIN
    text: str = ""
    start: int = -1  # metindeki konum (karakter); öğrenilmiş anlayıcı sayıları yer tutucuya çevirirken kullanır
    end: int = -1


_TOKEN = re.compile(
    # Binlik gruplu sayı. Ardından yalnızca rakam ya da "virgül+rakam" (ondalık: 1.000,5) gelemez;
    # liste virgülü ("8.131.057, 15") gelebilir — eskiden bu durumda sayı 8131, 57 diye bölünüyordu.
    r"\d{1,3}(?:\.\d{3})+(?:,\d+)?(?:['’]?[a-zçğıöşü]+)?(?!\d|,\d)"
    r"|\d+(?:[.,]\d+)?(?:['’]?[a-zçğıöşü]+)?"
    r"|[a-zçğıöşüâîû]+(?:['’][a-zçğıöşü]+)?"
    r"|[-+*/^()=×÷·x" + re.escape(USER_OP_SYMBOLS) + r"]"
)

_OP_WORDS = {"artı": "+", "eksi": "-", "çarpı": "*", "kere": "*", "kez": "*", "x": "*", "bölü": "/",
             "üzeri": "^", "üssü": "^", "üstü": "^"}
_OP_SYMBOLS = {"+": "+", "-": "-", "*": "*", "×": "*", "·": "*", "/": "/", "÷": "/", "^": "^"}
_REFS: dict[str, Case] = {
    "bu": Case.YALIN, "bunu": Case.BELIRTME, "buna": Case.YONELME, "bundan": Case.AYRILMA,
    "bunun": Case.TAMLAYAN, "bununla": Case.VASITA, "bunla": Case.VASITA,
    "o": Case.YALIN, "onu": Case.BELIRTME, "ona": Case.YONELME, "ondan": Case.AYRILMA,
    "onun": Case.TAMLAYAN, "onunla": Case.VASITA, "onla": Case.VASITA,
    "sonuç": Case.YALIN, "sonucu": Case.BELIRTME, "sonuca": Case.YONELME, "sonuçtan": Case.AYRILMA,
    "sonucun": Case.TAMLAYAN, "sonuçla": Case.VASITA,
}


_OP_WORDS = {fold(k): v for k, v in _OP_WORDS.items()}
_REFS = {fold(k): v for k, v in _REFS.items()}


_DIGIT_LETTERS = re.compile(r"(\d+(?:[.,]\d+)?)(['’]?)([a-zçğıöşüâîû]+)")
_LETTER_DIGIT = re.compile(r"(?<=[a-zçğıöşüâîû])(?=\d)")


def ayir(text: str) -> str:
    """Boşluksuz yazımları ayırır: "12artı7" → "12 artı 7", "7x8" → "7 x 8". Rakamdan sonra gelen
    harfler geçerli bir ekse ("12'ye", "7yi") dokunulmaz. Sonuç küçük harftir."""
    low = tr_lower(text)

    def fix(m: re.Match[str]) -> str:
        num, apo, letters = m.groups()
        return m.group(0) if suffix_case(apo + letters) is not None else f"{num} {apo}{letters}"

    return _LETTER_DIGIT.sub(" ", _DIGIT_LETTERS.sub(fix, low))


def tokenize(text: str) -> list[Tok]:
    """Simgeler. Metin önce Türkçe karaktersiz biçime indirilir (``fold``): "uc yuz" = "üç yüz".
    Konumlar (``start``/``end``) ``ayir(text)`` metnine göredir."""
    out: list[Tok] = []
    matches = list(_TOKEN.finditer(ayir(text)))
    raw = [fold(m.group(0)) for m in matches]
    words_only = [w for w in raw]
    i = 0
    while i < len(raw):
        t = raw[i]
        if t[0].isdigit():
            got = read_digit_number(t)
            if got is not None:
                out.append(Tok("num", got[0], got[1], t, matches[i].start(), matches[i].end()))
            else:
                out.append(Tok("word", text=t))
            i += 1
            continue
        if t in _OP_SYMBOLS:
            out.append(Tok("op", _OP_SYMBOLS[t], text=t))
            i += 1
            continue
        if t in USER_OP_SYMBOLS:
            out.append(Tok("op", t, text=t))
            i += 1
            continue
        if t == "(":
            out.append(Tok("lp", text=t))
            i += 1
            continue
        if t == ")":
            out.append(Tok("rp", text=t))
            i += 1
            continue
        if t == "=":
            out.append(Tok("eq", text=t))
            i += 1
            continue
        if t in _OP_WORDS:
            out.append(Tok("op", _OP_WORDS[t], text=t))
            i += 1
            continue
        if t in _REFS and t.startswith("sonu") and any(x.kind in ("num", "op") for x in out):
            # "815 / 10 sonucu ne": burada "sonucu" bu ifadenin sonucu demek, önceki cevap değil
            out.append(Tok("word", text=t))
            i += 1
            continue
        if t in _REFS:
            # "bu sayı(yı)", "bu sonucu": belirteç + ad tek gönderme
            if t in ("bu", "o") and i + 1 < len(raw) and re.match(r"(sayi|sonuc)", raw[i + 1]):
                case = _ref_noun_case(raw[i + 1])
                out.append(Tok("ref", case=case, text=f"{t} {raw[i + 1]}"))
                i += 2
                continue
            out.append(Tok("ref", case=_REFS[t], text=t))
            i += 1
            continue
        # yazıyla sayı: ardışık sözcüklerden en uzun geçerli sayı
        j = i
        words = []
        while j < len(raw) and re.fullmatch(r"[a-zçğıöşü]+", raw[j].replace("'", "").replace("’", "")):
            words.append(raw[j].replace("'", "").replace("’", ""))
            j += 1
        nw = read_number_words(words, 0) if words and words[0] not in _REFS else None
        if nw is not None:
            out.append(Tok("num", nw.value, nw.case, " ".join(words[: nw.words]),
                           matches[i].start(), matches[i + nw.words - 1].end()))
            i += nw.words
            continue
        out.append(Tok("word", text=words_only[i]))
        i += 1
    return out


def _ref_noun_case(word: str) -> Case:
    for stem in ("sayi", "sonuc"):
        if word.startswith(stem):
            return suffix_case(word[len(stem):]) or Case.DIGER
    return Case.DIGER


# ------------------------------------------------------------------ kalıplar
def _has(text: str, *phrases: str) -> bool:
    """Kalıplar da metin de Türkçe karaktersiz biçimde karşılaştırılır."""
    t = fold(text)
    return any(re.search(fold(p), t) for p in phrases)


_VERBS: list[tuple[str, str]] = [
    # "toplam" tek başına ad olabilir ("toplam kaç kişi"); yalnızca fiil ve "toplamı" kabul
    (r"^topla(r|yın|yalım|yabilir|yıp|sana)?$|^toplamı(nı)?$|^ekle(r|yin|yip|sene)?$", "+"),
    (r"^çıkar(t|ır|tır|ın|ıp|sana)?$|^farkı(nı)?$", "-"),
    (r"^çarp(ar|ın|ıp|sana)?$|^çarpımı(nı)?$", "*"),
    (r"^böl(er|ün|üp|sene)?$|^bölümü(nü)?$", "/"),
]
_VERBS = [(fold(p), op) for p, op in _VERBS]
#: Fiilli biçimlerde başka içerik sözcüğü varsa ("tane", "grup", "kişi"…) cümle bir problem
#: metnidir; sayıların hangisinin işlenen olduğu belli değildir. Tahmin edilmez.
_VERB_OK = {"ile", "ve", "lütfen", "kaç", "eder", "ne", "nedir", "olur", "yap", "hesapla", "mısın", "misin",
            "musun", "müsün", "bakalım", "acaba", "bana", "söyle", "sayıyı", "sayıları", "sayının",
            # kip cümleleri: "hesap yapmadan cevapla: 9000'den 1 çıkar"
            "hesap", "hesaplama", "yapma", "yapmadan", "hesaplamadan", "cevapla", "cevap", "ver", "sadece",
            "yalnızca", "bildiklerinle", "artık", "şimdi", "hesaplayabilirsin", "yapabilirsin"}
_FILLER = {"kaç", "kaçtır", "kaçtir", "eder", "ediyor", "nedir", "ne", "hesapla", "hesaplar", "lütfen",
           "acaba", "söyle", "bul", "mı", "mi", "mu", "mü", "misin", "mısın", "musun", "müsün",
           "bana", "bakalım", "yapar", "olur", "sonucu", "sonuç", "değeri", "cevap", "işlemi",
           "işleminin", "ifadesi", "ifadesinin", "ve", "ile"}


_VERB_OK = {fold(w) for w in _VERB_OK}
_FILLER = {fold(w) for w in _FILLER}


@dataclass(slots=True)
class Durum:
    """Anlamaya gereken sohbet durumu: önceki cevabın değeri ("bunu" için)."""

    son_deger: Any = None
    bekleyen_tahmin: bool = False
    kullanici_islemleri: set[str] = field(default_factory=set)


class KuralAnlayici:
    """Deterministik Türkçe çözümleyici."""

    ad = "kurallar"

    def anla(self, metin: str, durum: Durum) -> Niyet:
        t = tr_lower(metin).strip()
        t = re.sub(r"\s+", " ", t)
        if not t:
            return Anlamadim(metin, "boş mesaj")
        toks = tokenize(t)
        soru = self._hesap(toks, durum)
        hesap = soru if isinstance(soru, Hesap) else None

        if _has(t, r"görüşürüz", r"hoşça ?kal", r"^çıkış$", r"^bay ?bay", r"^güle güle"):
            return Veda()
        if _has(t, r"teşekkür", r"sağ ?ol", r"eyvallah", r"eline sağlık", r"^süper$", r"^harika$"):
            return Tesekkur()
        kip_sorusuz = hesap is None and any(x.kind == "num" for x in toks)  # soru var ama çıkaramadım
        if _has(t, r"hesap(lama)? yapma", r"hesap yapmadan", r"hesaplamadan", r"hesaplama kapalı",
                r"sadece bildi", r"yalnızca bildi", r"hesaplamak yok", r"hesap kapalı"):
            if kip_sorusuz:
                return Anlamadim(metin, "kipi anladım ama sorduğun işlemi çıkaramadım")
            return Kip(False, hesap)
        if _has(t, r"hesap(lama)? yapabilirsin", r"hesaplayabilirsin", r"hesaplama açık", r"hesap açık",
                r"hesaplamana izin", r"istediğin gibi hesapla"):
            if kip_sorusuz:
                return Anlamadim(metin, "kipi anladım ama sorduğun işlemi çıkaramadım")
            return Kip(True, hesap)
        if _has(t, r"yöntem\w* (bul|icat|keşfet|geliştir|çıkar)", r"icat et", r"kendi yöntem",
                r"kendin bul", r"yöntemleri keşfet"):
            return Icat()
        if _has(t, r"genelle", r"kural\w* (çıkar|bul)", r"formül\w* (çıkar|bul)", r"kuralı ne",
                r"formülü ne", r"bundan bir kural"):
            sym = next((x.value for x in toks if x.kind == "op" and x.value and x.value in USER_OP_SYMBOLS), "")
            return Genelle(sym)
        if _has(t, r"\bunut\b", r"unutur musun"):
            return Unut()

        iddia = self._iddia(toks)
        question_particle = _has(t, r"\b(mı|mi|mu|mü)\b\??$", r"\b(mı|mi|mu|mü)\b")
        if _has(t, r"emin mi", r"ne kadar emin", r"güveni", r"kesin mi", r"doğru mu", r"yanlış mı",
                r"\bemin\b"):
            if isinstance(hesap, Hesap):
                return Guven(hesap)
            if iddia is not None:  # "43 kere 1 12 çıkıyor, doğru mu": sorulan işlem
                return Guven(Hesap(iddia.op, iddia.a, iddia.b))
            if any(x.kind == "num" for x in toks):
                # sayılar var ama sorulan işlemi çıkaramadım: soruyu düşürüp genel bir "emin misin" sanmak yanlış olur
                return Anlamadim(metin, "neyi sorduğunu tam çıkaramadım")
            return Guven(None)
        if iddia is not None and question_particle:
            # "7 çarpı 8 57 eder değil mi": kullanıcı iddia etmiyor, soruyor
            return Guven(Hesap(iddia.op, iddia.a, iddia.b))
        if iddia is not None:
            return iddia
        if _has(t, r"^yanlış", r"^hayır", r"yanlış(sın| buldun| hesapladın)", r"olmalı", r"olması lazım",
                r"değil,", r"^yok,"):
            nums = [x.value for x in toks if x.kind == "num"]
            return Duzeltme(nums[-1] if nums else None)
        if _has(t, r"^(evet|doğru|aynen|tamam doğru|evet doğru|doğru bildin|bravo|tam isabet)\b"):
            return Onay()
        if _has(t, r"nereden biliyorsun", r"nereden öğrendin", r"kim öğretti", r"kaynağı",
                r"nereden geldi"):
            return Koken()
        if _has(t, r"^nasıl\??$", r"nasıl (buldun|hesapladın|yaptın|çıkardın|bildin)", r"\bneden\b",
                r"\bniye\b", r"açıkla", r"adım adım", r"nasıl hesaplanır", r"nasıl bulunur"):
            return Acikla(hesap)
        if _has(t, r"ne(ler)? yapabil", r"ne(ler)? biliyorsun", r"yardım", r"ne(ler)? sorabil",
                r"nasıl kullan", r"neler var"):
            return Yetenek()
        if _has(t, r"kimsin", r"sen nesin", r"adın ne", r"kendini tanıt"):
            return Kimsin()
        if _has(t, r"^(merhaba|selam|selamlar|günaydın|iyi akşamlar|iyi günler|hey|naber|nasılsın)\b"):
            return Selam()
        if isinstance(hesap, Hesap) and _has(t, r"\banlat", r"nasıl \w+(sın|sin|sun|sün)\b"):
            return Acikla(hesap)  # "12 çarpı 13'ü nasıl hesaplarsın, anlat"
        if hesap is not None:
            return hesap
        if isinstance(soru, Anlamadim):
            return Anlamadim(metin, soru.neden)
        return Anlamadim(metin)

    # -------------------------------------------------------------- hesap
    def _hesap(self, toks: list[Tok], durum: Durum) -> Hesap | Anlamadim | None:
        sonuc = self._hesap_kur(toks, durum)
        # Genel kural: hangi yoldan kurulursa kurulsun, değeri olmayan bir terimle hesap yapılmaz.
        # ("bunun karesi" gibi önceki sonuca dönen bir soru, ortada sonuç yokken None ^ 2 olurdu.)
        if isinstance(sonuc, Hesap) and not sonuc.ifade and (sonuc.a is None or sonuc.b is None):
            if any(x.kind == "ref" for x in toks):
                return Anlamadim("", "‘bunu’ dedin ama daha önce bir sonuç yok")
            return Anlamadim("", "işlemin bir terimi eksik")
        return sonuc

    def _hesap_kur(self, toks: list[Tok], durum: Durum) -> Hesap | Anlamadim | None:
        if any(x.kind == "ref" for x in toks) and durum.son_deger is None \
                and (any(x.kind in ("num", "op") for x in toks) or _verb_op(toks)):
            return Anlamadim("", "‘bunu’ dedin ama daha önce bir sonuç yok")
        # Fiilden hemen önceki "bir" sayı değil, söz parçacığıdır: "6 ile 7'yi bir topla" = 6 + 7 (eskiden
        # 6 + 7 + 1 = 14 diye yanlış hesaplanıyordu).
        toks = [x for i, x in enumerate(toks) if not (
            x.kind == "num" and x.text == "bir" and i + 1 < len(toks) and toks[i + 1].kind == "word"
            and any(re.search(p, toks[i + 1].text) for p, _ in _VERBS))]
        vals = [_resolve(x, durum) for x in toks]

        # tekli: karesi, küpü
        for i, x in enumerate(toks):
            if x.kind == "word" and re.match(r"^(kare|karesi|karesini|kup|kupu|kupunu)$", x.text):
                operands = [v for v, y in zip(vals, toks[:i], strict=False) if y.kind in ("num", "ref")]
                if operands:
                    return Hesap("^", operands[-1], 2 if x.text.startswith("kare") else 3)
            if x.kind == "word" and re.match(r"^karekok", x.text):
                return Anlamadim("", "karekök henüz bilmediğim bir işlem")

        # fiilli
        vop = _verb_op(toks)
        fiiller = [x for x in toks if x.kind == "word" and any(re.search(p, x.text) for p, _ in _VERBS)]
        if len(fiiller) > 1:
            # "6 ile 7'yi çarpıp 8 ekle", "9 ile 1'in toplamını 2 ile çarp": birden çok işlem.
            # Sayıları tek işlemle zincirlemek sessizce yanlış hesap olur (eskiden 6*7*8, 9+1+2).
            return Anlamadim("", "birden çok işlem var; sırasını kurallarla güvenle çıkaramıyorum")
        if vop is not None and not any(y.kind == "op" for y in toks):
            content = [y.text for y in toks if y.kind == "word" and y.text not in _VERB_OK
                       and not any(re.search(p, y.text) for p, _ in _VERBS)]
            if content:
                return None
            items = [(v, y.case) for v, y in zip(vals, toks, strict=True) if y.kind in ("num", "ref")]
            if len(items) >= 2:
                return _verb_hesap(vop, items)

        # işleçli
        expr_toks = [(v, y) for v, y in zip(vals, toks, strict=True) if y.kind in ("num", "ref", "op", "lp", "rp")]
        ops = [y for _, y in expr_toks if y.kind == "op"]
        if not ops or not any(y.kind in ("num", "ref") for _, y in expr_toks):
            return None
        if all(y.value == "-" for y in ops):
            icerik = [x.text for x in toks if x.kind == "word" and x.text not in _FILLER and x.text not in _VERB_OK
                      and x.text not in _OP_WORDS]
            if icerik:
                # "Maç 3-1 bitti", "1990-2000 yılları": tire skor ya da aralık olabilir
                return Anlamadim("", "tire burada çıkarma mı, skor ya da aralık mı, emin olamadım")
        user_ops = [y.value for y in ops if y.value and y.value in USER_OP_SYMBOLS]
        if user_ops:
            nums = [v for v, y in expr_toks if y.kind in ("num", "ref")]
            if len(ops) == 1 and len(nums) == 2 and expr_toks[1][1].kind == "op":
                return Hesap(user_ops[0], nums[0], nums[1])
            return Anlamadim("", "kendi tanımladığın işlemleri şimdilik yalnızca iki sayıyla kullanabiliyorum")
        kinds = [y.kind for _, y in expr_toks]
        for left, right in itertools.pairwise(kinds):
            if left in ("num", "ref", "rp") and right in ("num", "ref", "lp"):
                # İki sayı arasında işleç yok: "10 5" ya da "(2)(3)". Hangi işlem kastedildiği belli değil;
                # sayıları birleştirmek ya da çarpım saymak tahmin olur.
                return Anlamadim("", "iki sayı arasında bir işlem göremedim")
        text = "".join(_expr_piece(v, y) for v, y in expr_toks)
        from dal.math.expression import ExpressionError, parse_expression
        try:
            parse_expression(text)
        except (ExpressionError, RecursionError):
            return Anlamadim("", "işlemi tam çıkaramadım")
        simple = re.fullmatch(r"(-?[\d.]+(?:e[+-]?\d+)?)([-+*/^])(-?[\d.]+(?:e[+-]?\d+)?)", text)
        if simple:
            return Hesap(simple.group(2), _num(simple.group(1)), _num(simple.group(3)))
        return Hesap(ifade=text)

    def _iddia(self, toks: list[Tok]) -> Iddia | None:
        """``A op B = C`` ya da ``A op B C eder/olur/yapar``."""
        core = [x for x in toks if x.kind in ("num", "op", "eq") or (x.kind == "word" and x.text in
                                                                   ("eder", "olur", "yapar", "esittir"))]
        kinds = [x.kind if x.kind != "word" else "verb" for x in core]
        for pat in (["num", "op", "num", "eq", "num"], ["num", "op", "num", "num", "verb"],
                    ["num", "op", "num", "verb", "num"]):
            if kinds == pat:
                a, op, b = core[0].value, core[1].value, core[2].value
                c = core[4].value if pat[4] == "num" else core[3].value
                return Iddia(op, a, b, c)
        return None


def _verb_op(toks: list[Tok]) -> str | None:
    for x in toks:
        if x.kind != "word":
            continue
        for pat, op in _VERBS:
            if re.search(pat, x.text):
                return op
    return None


def _verb_hesap(op: str, items: list[tuple[Any, Case]]) -> Hesap:
    if op == "-" and len(items) == 2:
        # "1000'den 1 çıkar" ya da "1'i 1000'den çıkar": ayrılma eki eksileni gösterir
        if items[1][1] is Case.AYRILMA:
            items = [items[1], items[0]]
        return Hesap("-", items[0][0], items[1][0])
    if op == "/" and len(items) == 2:
        # "48'i 6'ya böl": yönelme eki böleni gösterir
        if items[0][1] is Case.YONELME:
            items = [items[1], items[0]]
        return Hesap("/", items[0][0], items[1][0])
    if len(items) == 2:
        return Hesap(op, items[0][0], items[1][0])
    sym = {"+": "+", "*": "*", "-": "-", "/": "/"}[op]
    return Hesap(ifade=sym.join(f"({_num_text(v)})" for v, _ in items))


def _resolve(x: Tok, durum: Durum) -> Any:
    if x.kind == "num":
        return x.value
    if x.kind == "ref":
        return durum.son_deger
    return x.value


def _num_text(v: Any) -> str:
    return repr(v) if isinstance(v, float) else str(v)


def _expr_piece(v: Any, y: Tok) -> str:
    if y.kind in ("num", "ref"):
        text = _num_text(v)
        return f"({text})" if text.startswith("-") else text
    if y.kind == "op":
        return str(y.value)
    return "(" if y.kind == "lp" else ")"


def _num(s: str) -> int | float:
    v = float(s)
    return int(v) if v.is_integer() and "." not in s and "e" not in s else v


# ------------------------------------------------------------------ sözel problem bekçisi
#: Sözel (gerçek dünya) problemi ele veren KAPALI sözcük sınıfları. Tek tek nesne adları (elma,
#: pizza…) bilerek yok: liste sonsuza uzar. Sınıflar: birimler (zaman, para, ölçü, yüzde, yaş),
#: sayılan insanlar, kaplar, dağıtma fiilleri, maç/skor. Katlanmış (ASCII) TAM sözcük desenleri:
#: kök + ek. Önek eşleşmesi kullanılmaz ("yüzden" ≠ "yüzde", "günaydın" ≠ "gün").
_EK = r"(?:[a-z]{0,8})"
_SOZEL_DESEN = re.compile(r"^(?:" + "|".join([
    # zaman
    r"saniye" + _EK, r"dakika" + _EK, r"saat(?:te|ler|lik|i|e|ten)?", r"gun(?:u|de|ler|luk|e|den)?",
    r"hafta" + _EK, r"ay(?:da|lik|lar)", r"yil" + _EK, r"yas(?:i|inda|indayim|inda|li|lar)?",
    # para
    r"lira" + _EK, r"kurus" + _EK, r"dolar" + _EK, r"euro" + _EK, r"avro" + _EK, r"tl", r"fiyat" + _EK,
    r"maas" + _EK, r"ucret" + _EK, r"borc" + _EK,
    # ölçü
    r"gram" + _EK, r"kilo(?:su|ya|dan|da|luk|lar)?", r"kg", r"kalori" + _EK, r"metre" + _EK, r"km", r"cm",
    r"santim" + _EK, r"litre" + _EK, r"derece" + _EK, r"yuzde(?:si|lik)?",
    # sayılan insanlar ve sayma sözcükleri
    r"kisi" + _EK, r"tane" + _EK, r"adet" + _EK, r"cocu[gk]" + _EK, r"ogrenci" + _EK, r"yolcu" + _EK,
    r"insan" + _EK, r"arkadas" + _EK, r"nufus" + _EK, r"isci" + _EK, r"musteri" + _EK,
    # kaplar
    r"kutu" + _EK, r"paket" + _EK, r"sise" + _EK, r"sepet" + _EK, r"torba" + _EK,
    # dağıtma
    r"dagit" + _EK, r"paylas" + _EK, r"bolustur" + _EK,
    # maç ve skor
    r"mac(?:ta|in|i|lar|larda)?", r"gol" + _EK, r"galibiyet" + _EK, r"puan" + _EK, r"skor" + _EK,
]) + r")$")
_SOZEL_KALIP = re.compile(r"\bher bir|\bkisi basi|\d+'?s[ae]r\b")


def sozel_problem_mi(metin: str) -> bool:
    """Cümle, sayılarla anlatılmış bir gerçek dünya durumu mu ("4 kişiye 3 pizza", "3 kalem 12 lira")?

    Model çıktılarına uygulanır: model böyle bir cümleyi hesap sansa bile Dal tahmin etmez. Kurallar
    zaten içerik sözcüğü görünce tahmin etmediği için onlara gerekmez.
    """
    f = fold(ayir(metin))
    if _SOZEL_KALIP.search(f):
        return True
    return any(_SOZEL_DESEN.match(w) for w in re.findall(r"[a-z]+", f))


# ------------------------------------------------------------------ işlem tutarlılığı bekçisi
#: Cümledeki işlem sözcükleri → işlem. Katlanmış (ASCII) tam sözcük desenleri. "çıkan"/"çıkanı"
#: ("çıkan sayıya") çıkarma DEĞİLDİR: "çıkmak" fiilinden gelir; bu yüzden desenlerde yok.
_ISLEM_SOZCUK: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^(topla\w*|toplam\w*|ekle\w*|arti)$"), "+"),
    (re.compile(r"^(cikar\w*|eksi|eksilt\w*|fark\w*)$"), "-"),
    (re.compile(r"^(carp\w*|kere|x)$"), "*"),
    (re.compile(r"^bol\w*$"), "/"),
    (re.compile(r"^(us|ussu|uzeri|kuvvet\w*)$"), "^"),
]
#: Yalnızca tek işlemli hesaplarda kanıt sayılan sözcükler ("bunun yarısı", "3 katı", "karesi")
_ISLEM_SOZCUK_TEKLI: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"^kat(i|ini|in)?$"), "*"), (re.compile(r"^yari(si|sini|m)?$"), "/"),
    (re.compile(r"^(kare|kup)\w*$"), "^"),
]


def cumle_islemleri(metin: str) -> list[str] | None:
    """Cümlede sözcük ya da simge olarak geçen işlemler (sıralı). Bir sözcük birden çok desene
    uyuyorsa belirsizdir: None."""
    out: list[str] = []
    for parca in re.findall(r"[a-z]+|[-+*/^×]", fold(ayir(metin))):
        if len(parca) == 1 and parca in "+-*/^×":
            out.append({"×": "*"}.get(parca, parca))
            continue
        eslesen = {op for desen, op in _ISLEM_SOZCUK if desen.match(parca)}
        if len(eslesen) > 1:
            return None
        out.extend(eslesen)
    return out


def ifade_tutarli_mi(metin: str, ifade: str) -> bool:
    """Çok işlemli bir ifadenin işlem kümesi, cümledeki işlem sözcüklerinin kümesiyle aynı mı?

    "önce 8 ile 2'yi çarp, sonra 5 çıkar" → cümle {×, −}; "8*2*5" → {×, ×}: tutarsız.
    Modelin yazdığı ifadeyi cümlenin kendisinden çıkan bağımsız kanıtla çapraz denetler.
    """
    from collections import Counter

    islemler = cumle_islemleri(metin)
    if not islemler:
        return False
    ifade_islem = [c for c in re.sub(r"(?<![\d)])-", "", ifade) if c in "+-*/^"]  # tekli eksi işlem değil
    return Counter(islemler) == Counter(ifade_islem)


def islem_tutarli_mi(metin: str, d: dict[str, Any]) -> bool:
    """Modelin çıkardığı hesap, cümledeki işlem sözcükleriyle tutarlı mı?

    Çok işlemli ifadede işlem kümeleri aynı olmalı; tek işlemde işlem cümlede geçmeli
    ("yarısı", "katı", "karesi" gibi tek işlem sözcükleri de sayılır). Hesap içermeyen niyetler
    tutarlıdır. Doğru etiketlerde yanlış alarm vermediği tüm üretilmiş veride sınanır.
    """
    hs = d if d.get("niyet") in ("hesap", "iddia") else d.get("soru") if isinstance(d.get("soru"), dict) else None
    if hs is None:
        return True
    if hs.get("ifade"):
        return ifade_tutarli_mi(metin, str(hs["ifade"]))
    islemler = cumle_islemleri(metin)
    if islemler is None:
        return False
    tekli = [op for w in re.findall(r"[a-z]+", fold(ayir(metin))) for desen, op in _ISLEM_SOZCUK_TEKLI if desen.match(w)]
    op = str(hs.get("islem") or "")
    if len(op) == 1 and op in USER_OP_SYMBOLS:  # kullanıcı işlemi: "" in str hep doğru, uzunluk şart
        return True
    return op in set(islemler) | set(tekli)

