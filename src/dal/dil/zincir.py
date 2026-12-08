"""Çok adımlı hesap: cümleyi sıralı adımlara böler (“47'yi 36 ile çarp, sonra 12 ekle”).

Sıra Türkçede açıktır: “sonra”, “ardından”, “-ıp/-ip” ulacı (“çarpıp”), virgül ve “ve” soldan sağa
okunur. Her adım ayrı ayrı anlaşılır ve doğrulanır; bir sonraki adım bir öncekinin sonucuyla başlar.
Bir adım anlaşılmazsa tahmin edilmez: o ana kadar yapılanlar ve anlaşılmayan adım söylenir.

Tek başına da kullanılan tekli işlemler burada bilinen biçime çevrilir: “karesini al” → “bunun
karesi”, “yarısını al” → “bunu 2'ye böl”, “iki katını al” → “bunu 2 ile çarp”.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.metin
    Kullananlar: dil.sohbet
"""

from __future__ import annotations

import re

from dal.dil.metin import fold, tr_lower

#: adımları ayıran bağlaçlar (katlanmış metinde)
_BAGLAC = re.compile(
    r"\s*,?\s*\b(?:ve\s+)?(?:daha\s+sonra|ondan\s+sonra|sonra(?:\s+da)?|ardindan|en\s+son(?:da)?|son\s+olarak)\b"
    r"\s*,?\s*"
)
#: işlem fiilinin ulaç hâli: “çarpıp”, “ekleyip”, “bölüp”, “karesini alıp”
_ULAC = re.compile(r"\b(carp|bol|topla|ekle|cikar|al)(?:y)?(?:ip|up)\b")
#: bir adımın hesap adımı olduğunu gösteren sözcükler (yalnızca kapı; asıl anlama çekirdekte)
_ISLEM = re.compile(
    r"\b(carp\w*|bol\w*|topla\w*|ekle\w*|cikar\w*|arti|eksi|kere|karesi\w*|kupu\w*|kupun\w*|yarisi\w*|"
    r"\w+\s+katin\w*|\w+\s+kati)\b"
)
_SAYI_SOZ = {"iki": "2", "uc": "3", "dort": "4", "bes": "5", "on": "10"}

_TEKLI = (
    (re.compile(r"^(?:bunun\s+|sonucun\s+)?karesini\s+al(?:\w*)?$"), "bunun karesi"),
    (re.compile(r"^(?:bunun\s+|sonucun\s+)?kupunu\s+al(?:\w*)?$"), "bunun küpü"),
    (re.compile(r"^(?:bunun\s+|sonucun\s+)?yarisi(?:ni\s+al\w*|\s+kac|\s+ne)?$"), "bunu 2'ye böl"),
    (
        re.compile(
            r"^(?:bunun\s+|sonucun\s+)?(\d+|iki|uc|dort|bes|on)\s+kat(?:i|ini\s+al\w*)(?:\s+kac|\s+ne)?$"
        ),
        "bunu {0} ile çarp",
    ),
)


def _kat(metin: str) -> str:
    return re.sub(r"\s+", " ", fold(tr_lower(metin))).strip(" .!?")


def tekli(metin: str) -> str | None:
    """Önceki sonuca uygulanan tekli işlemin bilinen biçimi; değilse None."""
    f = _kat(metin)
    for desen, kalip in _TEKLI:
        m = desen.match(f)
        if m:
            sayi = m.group(1) if m.groups() else ""
            return kalip.format(_SAYI_SOZ.get(sayi, sayi))
    return None


def bol(metin: str) -> list[str] | None:
    """Cümle birden çok sıralı hesap adımıysa adımlar (kullanıcının yazdığı biçimde); değilse None."""
    if "```" in metin or "\n" in metin.strip():
        return None
    low = re.sub(r"\s+", " ", tr_lower(metin)).strip(" .!?")
    if re.search(r"[.!?;:]\s", low) or len(low.split()) > 30:
        return None  # birden çok cümle ya da uzun istek: istek çözümlemesinin işi
    f = fold(low)
    if len(f) != len(low) or not re.search(r"\d", f):
        return None
    # kesimler: (başlangıç, bitiş) aralığı atılır; ulaçta yalnızca ek atılır (“çarpıp” → “çarp”)
    kesim = [(m.start(), m.end()) for m in _BAGLAC.finditer(f)]
    kesim += [(m.end(1), m.end()) for m in _ULAC.finditer(f)]
    kesim.sort()
    ham: list[str] = []
    i = 0
    for a, b in kesim:
        if a < i:
            continue
        ham.append(low[i:a])
        i = b
    ham.append(low[i:])
    parcalar: list[str] = []
    for p in ham:
        # virgül ve “ve”: ancak iki yanı da birer işlem içeriyorsa ayırır (“3, 4 ve 5'i topla” ayrılmaz)
        for q in re.split(r"\s*,\s*|\s+ve\s+", p):
            q = q.strip(" ,")
            if not q:
                continue
            if parcalar and (not _ISLEM.search(fold(q)) or not _ISLEM.search(fold(parcalar[-1]))):
                parcalar[-1] += (", " if "," in p else " ve ") + q
            else:
                parcalar.append(q)
    if len(parcalar) < 2 or not all(_ISLEM.search(fold(x)) for x in parcalar):
        return None
    if not re.search(r"\d", parcalar[0]):
        return None  # ilk adım kendi sayılarıyla başlamalı
    bas = re.match(r"(ilk\s+once|ilk\s+olarak|once|evvela)\s+", fold(parcalar[0]))
    if bas:  # “önce 8 ile 2'yi çarp, sonra …”: “önce” sırayı söyler, işlemin parçası değildir
        parcalar[0] = parcalar[0][bas.end() :]
    return [tekli(x) or x for x in parcalar]
