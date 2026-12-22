"""Yarım anlaşılan tarifi tamamlamak: takıldığım kısmın yerine kullanıcının yeni sözünü koymak.

Tarifin bir yerini anlamazsam bütününü yeniden yazdırmam: yalnızca o kısmı sorarım (``dal.kod.etkilesim_cevap``), cevabı
buradaki ``yerine_koy`` tarife yerleştirir. Kabul ölçüsü okuyucunun kendisidir: yeni söz okunmuyorsa tarif değişmez.
Program onaylanınca "bu söz şu demek" çiftleri saklanır; ``ogrenilenle`` onları **yalnız takıldığım yerde** dener, yani
zaten anladığım bir tarifin anlamını değiştiremezler.

``olmayan_parcalar`` ise başka sözlerle yazmanın işe yaramayacağı tarifi tanır: istenen iş (olasılık, çanta, kendi
adlandırdığın değerler…) bende hiç yoktur.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.birikim, dil.metin, kod.etkilesim_oku
    Kullananlar: kod.etkilesim_cevap
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

from dal.core.birikim import Parca
from dal.dil.metin import fold, tr_lower
from dal.kod.etkilesim_oku import _BOS, _KOSUL_SON, _SE_DEGIL, EtkilesimSonucu, _sayi, tariften

_TIRNAKLI = re.compile(r"\"[^\"]*\"|“[^”]*”|«[^»]*»")
_DEGER = re.compile(r"\b(?P<ad>[^\W\d]{2,}) \d+ (?:birim |puan |altin |tane )?"
                    r"(?:azal|art[iı]?r|arttir|eksil|dus|ekle|artsin|kazan|kaybet|olsun|ile basla)\w*")
_BILDIK = re.compile(r"puan|skor|hak|sans|deneme|tahmin|sayi|dogru|yanlis|en$|toplam|yalniz|sadece|tur$|kez$|kere$")
_YOK: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("olasılık", re.compile(r"\byuzde \d+ (?:ihtimal|olasilik|sans)\w*|\b\d+ ihtimalle|% ?\d+ (?:ihtimal|olasilik|sans)\w*")),
    ("çanta, eşya listesi", re.compile(r"\b(?:canta|envanter)\w*")),
    ("birbirine dönen menüler", re.compile(r"\bmenu\w*|\b(?:ana )?secim ekran\w*")),
    ("çizim, düğme, tuş", re.compile(r"\bciz(?:sin|er|ilsin)?\b|\bok tus\w*|\bbuton\w*|\bdugme\w*")),
)


def _duz(s: str) -> str:
    return fold(tr_lower(s))


def olmayan_parcalar(metin: str) -> list[tuple[str, list[str]]]:
    """Tarifin istediği ama bende olmayan parçalar: (ne olduğu, tarifte geçtiği sözler). Söylenecek sözlere bakılmaz."""
    bos = _TIRNAKLI.sub(lambda m: " " * len(m.group(0)), metin)
    f = _duz(bos)
    asil = bos if len(f) == len(bos) else f
    out: list[tuple[str, list[str]]] = []
    adlar = [asil[m.start("ad"):m.end("ad")] for m in _DEGER.finditer(f) if not _BILDIK.match(m.group("ad"))]
    if adlar:
        out.append(("senin adlandırdığın, artıp azalan değerler", list(dict.fromkeys(tr_lower(a) for a in adlar))))
    for ad, k in _YOK:
        gecen = [asil[m.start():m.end()] for m in k.finditer(f)]
        if gecen:
            out.append((ad, list(dict.fromkeys(tr_lower(a) for a in gecen))))
    return out


def kosullu_mu(metin: str) -> bool:
    """Metinde "6 gelirse", "değilse" gibi bir koşul var mı?"""
    return any(s in ("degilse", "yoksa", "ise") or (len(s) > 3 and s not in _SE_DEGIL and _KOSUL_SON.match(s) is not None)
               for s in re.findall(r"\w+", _duz(_TIRNAKLI.sub(" ", metin))))


@dataclass
class Yerlesim:
    tarif: str
    sonuc: EtkilesimSonucu
    eski: str
    yeni: str


def _ilerledi(s: EtkilesimSonucu, son: int, neden: str) -> bool:
    """Yeni söz okundu mu: program kuruldu ya da artık ondan sonraki bir yerde takılıyorum."""
    if s.program is not None:
        return True
    return s.takilan[0] >= son if s.takilan is not None else bool(s.neden) and s.neden != neden


def _koy(tarif: str, a: int, b: int, yeni: str) -> str:
    return tarif[:a] + yeni + tarif[b:]


def _kirp(once: str, yeni: str, sonra: str) -> str:
    """Kullanıcı kısmı komşu sözlerle birlikte yazdıysa onlar iki kez geçmesin."""
    y = yeni.split()
    o, s = _duz(once).split(), _duz(sonra).split()
    f = [_duz(x) for x in y]
    bas = next((n for n in range(min(len(o), len(f) - 1), 0, -1) if o[-n:] == f[:n]), 0)
    y, f = y[bas:], f[bas:]
    son = next((n for n in range(min(len(s), len(f) - 1), 0, -1) if s[:n] == f[-n:]), 0)
    return " ".join(y[:len(y) - son])


def yerine_koy(tarif: str, yer: tuple[int, int], yeni: str, neden: str = "", programlar: Iterable[Parca] = (),
               acikca: bool = False) -> Yerlesim | None:
    """Takıldığım kısmın yerine ``yeni``yi koyar; onu da okuyamıyorsam None. Takıldığım kısımda bir koşul varsa ve yeni
    sözde yoksa ("bir zar at 6 gelirse" → "1 ile 6 arasında sayı tut"), koşul düşmez: olduğu gibi kalır. ``acikca``:
    "X demek Y demek" dedi; X takıldığım yerde olmayabilir, yeni sözde takılmamam yeter."""
    a, b = yer
    eski = tarif[a:b]
    yeni = _kirp(tarif[:a], yeni.strip().rstrip(".,;! "), tarif[b:])
    if not yeni:
        return None
    if kosullu_mu(eski) and not kosullu_mu(yeni):
        kesim = [a + m.start() for m in re.finditer(r"\S+", eski)][1:]
        adaylar = [(k, yeni + " ") for k in kesim]
    else:
        adaylar = [(b, yeni)]
    for k, y in adaylar:
        t = _koy(tarif, a, k, y)
        s = tariften(t, programlar)
        if _ilerledi(s, a + len(y) + b - k, neden) or (acikca and s.takilan is not None and s.takilan[1] <= a):
            return Yerlesim(t, s, tarif[a:k].strip(), y.strip())
    if len(adaylar) > 1 or (adaylar and adaylar[0][0] != b):  # yeni sözü anladım, bıraktığım koşulu hâlâ anlamıyorum: onu ayrıca sorarım
        for k, y in reversed(adaylar):
            t = _koy(tarif, a, k, y)
            s = tariften(t, programlar)
            if s.takilan is not None and s.takilan[0] >= a + len(y):
                return Yerlesim(t, s, tarif[a:k].strip(), y.strip())
    return None


def cift(eski: str, yeni: str) -> tuple[str, str] | None:
    """Öğrenilecek en kısa söz: "6 gelirse süper diye bağır" → "6 gelirse süper yaz" ise "diye bağır" = "yaz"."""
    e, y = eski.split(), yeni.split()
    tam = (eski, yeni)
    while len(e) > 1 and len(y) > 1 and _duz(e[0]) == _duz(y[0]):
        e, y = e[1:], y[1:]
    while len(e) > 1 and len(y) > 1 and _duz(e[-1]) == _duz(y[-1]):
        e, y = e[:-1], y[:-1]
    for a, b in ((" ".join(e), " ".join(y)), tam):
        sozler = re.findall(r"\w+", _duz(a))
        if kosullu_mu(a) and set(re.findall(r"\d+", b)) - set(re.findall(r"\d+", a)):
            continue  # "gelmezse" = "6 değilse": yalnız bu tarifte doğru
        if b and _duz(a) != _duz(b) and any(s not in _BOS and _sayi(s) is None for s in sozler):
            return a.strip(" ,.;:"), b.strip(" ,.;:")
    return None


def ogrenilenle(tarif: str, sozler: dict[str, str], programlar: Iterable[Parca] = ()
                ) -> tuple[str, EtkilesimSonucu, list[tuple[str, str]]]:
    """Tarifi okur; takılırsam öğretilmiş sözleri yalnız takıldığım yerde dener. (tarif, sonuç, kullandığım sözler)"""
    programlar = list(programlar)
    s = tariften(tarif, programlar)
    kullanilan: list[tuple[str, str]] = []
    while sozler and s.program is None and s.takilan is not None and len(kullanilan) < 12:
        f = _duz(tarif)
        if len(f) != len(tarif):
            break
        bulunan = None
        for eski in sorted(sozler, key=lambda x: -len(x)):
            kalip = r"\W+".join(map(re.escape, re.findall(r"\w+", _duz(eski))))
            for m in re.finditer(rf"(?<!\w){kalip}(?!\w)", f) if kalip else ():
                if m.start() >= s.takilan[1] or m.end() <= s.takilan[0]:
                    continue
                t = _koy(tarif, m.start(), m.end(), sozler[eski])
                s2 = tariften(t, programlar)
                if _ilerledi(s2, m.start() + len(sozler[eski]), s.neden):
                    bulunan = (t, s2, (tarif[m.start():m.end()], sozler[eski]))
                    break
            if bulunan:
                break
        if bulunan is None:
            break
        tarif, s = bulunan[0], bulunan[1]
        kullanilan.append(bulunan[2])
    return tarif, s, kullanilan


__all__ = ["Yerlesim", "cift", "kosullu_mu", "ogrenilenle", "olmayan_parcalar", "yerine_koy"]
