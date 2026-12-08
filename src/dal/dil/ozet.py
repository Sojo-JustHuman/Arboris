"""Çıktı bütçesi: hiçbir cevap destana dönüşmesin — nereden gelirse gelsin.

Bütün cevaplar ekrana çıkmadan önce buradan geçer (``Dal.soyle``'nin sonunda; söz modelinin
yazdıkları dahil). Özel durumlar için anlamlı özetler (``aciklama.uzun_ifade_ozeti`` gibi) yine
vardır; bu katman, öngörülmemiş her taşmaya karşı genel güvenlik ağıdır. Üç adım:

1. **Satır içi tekrar:** aynı parçanın art arda tekrarı ("5 + 5 + 5 + … + 5", "ha ha ha ha")
   ilk iki tekrar, "…" ve son tekrarla, kaç kez tekrarlandığı yazılarak kısaltılır.
2. **Benzer satırlar:** yalnızca sayıları farklı olan art arda satırlar birleşir: ilk satır,
   "… (N benzer satır) …", son satır.
3. **Bütçe:** bunlardan sonra hâlâ uzunsa satır ve karakter sınırından kesilir; kalanın ne kadar
   olduğu söylenir. Tam metin saklanır; "tamamını göster" deyince gelir.

Sıkıştırma bilgi uydurmaz ve sayıları değiştirmez: yalnızca bir kısmını atlar ve atladığını söyler.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: dil.sohbet
"""

from __future__ import annotations

import re
from dataclasses import dataclass

SATIR_SINIRI = 14
KARAKTER_SINIRI = 1400
TEKRAR_ESIGI = 6  # bir parça en az bu kadar art arda tekrar ederse sıkıştırılır
BENZER_ESIGI = 4  # en az bu kadar benzer satır art arda gelirse birleşir
TAMAMI = re.compile(r"^\s*(tamamını|hepsini|tümünü|kısaltmadan)\s*(göster|yaz|söyle)?\s*[.!?]*\s*$", re.I)
_SAYI = re.compile(r"\d+(?:[.,]\d+)*")


@dataclass
class Sinirli:
    metin: str
    kisaldi: bool


def _satir_ici(satir: str) -> tuple[str, bool]:
    """Art arda tekrar eden sözcük öbeklerini (1–4 sözcüklük dönem) sıkıştırır."""
    w = satir.split(" ")
    if len(w) < TEKRAR_ESIGI * 2:
        return satir, False
    out: list[str] = []
    i = 0
    degisti = False
    while i < len(w):
        en_iyi: tuple[int, int] | None = None  # (dönem, tekrar)
        for p in range(1, 5):
            if i + p * TEKRAR_ESIGI > len(w):
                break
            parca = w[i:i + p]
            k = 1
            while w[i + k * p:i + (k + 1) * p] == parca:
                k += 1
            if k >= TEKRAR_ESIGI and (en_iyi is None or k * p > en_iyi[0] * en_iyi[1]):
                en_iyi = (p, k)
        if en_iyi is None:
            out.append(w[i])
            i += 1
            continue
        p, k = en_iyi
        parca = w[i:i + p]
        out += [*parca, *parca, "…", f"({k} kez)"]
        i += p * k
        degisti = True
    return " ".join(out), degisti


def _kalip(satir: str) -> str:
    return _SAYI.sub("#", satir.strip())


def _benzer_satirlar(satirlar: list[str]) -> tuple[list[str], bool]:
    out: list[str] = []
    i = 0
    degisti = False
    while i < len(satirlar):
        j = i + 1
        while j < len(satirlar) and _kalip(satirlar[j]) == _kalip(satirlar[i]) and _kalip(satirlar[i]):
            j += 1
        n = j - i
        if n >= BENZER_ESIGI:
            girinti = satirlar[i][: len(satirlar[i]) - len(satirlar[i].lstrip())]
            out += [satirlar[i], f"{girinti}… ({n - 2} benzer satır) …", satirlar[j - 1]]
            degisti = True
        else:
            out += satirlar[i:j]
        i = j
    return out, degisti


def sinirla(metin: str, satir_siniri: int = SATIR_SINIRI, karakter_siniri: int = KARAKTER_SINIRI) -> Sinirli:
    satirlar = []
    kisaldi = False
    for s in metin.split("\n"):
        yeni, d = _satir_ici(s)
        satirlar.append(yeni)
        kisaldi |= d
    satirlar, d = _benzer_satirlar(satirlar)
    kisaldi |= d
    if len(satirlar) > satir_siniri:
        kalan = len(satirlar) - (satir_siniri - 1)
        satirlar = [*satirlar[: satir_siniri - 1], f"… ({kalan} satır daha; tamamı için “tamamını göster” de)"]
        kisaldi = True
    out = "\n".join(satirlar)
    if len(out) > karakter_siniri:
        kes = out.rfind(" ", 0, karakter_siniri - 80)
        out = out[: kes if kes > 0 else karakter_siniri - 80].rstrip() + \
            f" … ({len(out) - kes} karakter daha; tamamı için “tamamını göster” de)"
        kisaldi = True
    return Sinirli(out, kisaldi)
