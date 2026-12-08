"""Bilgi sorusu kalıpları. Yalnızca kuralların anlayamadığı cümlelere bakılır (hesap önce gelir).

İlk sürüm yaygın kalıpları kapsar; yakalanmayan biçimde sorulan soruya Dal yine "anlamadım"
der, ama yakaladığı soruda yanlış söylemez. Kalıplar Türkçe karakter kullanmadan yazılmış
soruları da tanır ("turkiyenin baskenti neresi").

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: bilgi.cevap, dil.sohbet
"""

from __future__ import annotations

import re
from dataclasses import dataclass

#: soru başındaki dolgu sözcükleri
_DOLGU = re.compile(r"^(peki|acaba|bana|söyle|soyle|bir şey soracağım|sence|merak ediyorum)[,\s]+", re.I)
_SON = r"\s*[?!.]*\s*$"
_EK = r"(?:['’]?n?[ıiuü]n)"  # tamlayan eki: 'nin, 'ın, nin…

KALIPLAR: tuple[tuple[str, re.Pattern[str]], ...] = (
    # soru sözcüğü olmadan da: "Türkiyenin başkenti", "Rusya başkenti"
    ("baskent", re.compile(rf"^(?P<x>.+?)(?P<ek>{_EK})? ba[sş]kenti?(?:\s+(?:neresi(?:dir)?|ne(?:dir)?|hangi (?:şehir|sehir|kent)(?:dir)?|hangisi(?:dir)?|ne(?:resi)?))?{_SON}", re.I)),
    ("baskent", re.compile(rf"^ba[sş]kenti\s+(?:neresi|ne)\s+(?P<x>.+?){_EK}{_SON}", re.I)),
    ("nerede", re.compile(rf"^(?P<x>.+?)\s+(?:nerede(?:dir)?|nerde|neresi(?:dir)?|nereye bağlı(?:dır)?|nereye bagli|hangi (?:il|ilçe|ilce|ülke|ulke|şehir|sehir|bölge|bolge|kıta|kita)(?:de|da|dedir|dadır|dadir|dedir)?){_SON}", re.I)),
    ("kimdir", re.compile(rf"^(?P<x>.+?)\s+(?:kimdir|kim){_SON}", re.I)),
    ("nedir", re.compile(rf"^(?P<x>.+?)\s+(?:nedir|ne demek(?:tir)?|ne anlama gelir){_SON}", re.I)),
)


@dataclass(frozen=True, slots=True)
class BilgiSorusu:
    tur: str  # baskent, nerede, kimdir, nedir
    konu: str  # sorulan ad, kullanıcının yazdığı gibi
    cumle: str
    alternatifler: tuple[str, ...] = ()  # kesme işaretsiz yazılınca ekin sınırı belirsiz: "İranın" → İra? İran?


def bilgi_sorusu(metin: str) -> BilgiSorusu | None:
    t = metin.strip()
    while (m := _DOLGU.match(t)) is not None:
        t = t[m.end():]
    for tur, desen in KALIPLAR:
        m = desen.match(t)
        if m is None:
            continue
        konu = m.group("x").strip(" ,'’\"“”")
        if not konu or re.search(r"\d", konu) or len(konu.split()) > 6:
            continue  # "8 üzeri 2 nedir" bilgi sorusu değil
        alt: list[str] = []
        ek = (m.groupdict().get("ek") or "")
        if ek and ek[0] not in "'’":
            # kesme işareti yoksa ekin nerede başladığı belli değil: "İranın" = "İran" + "ın" de olabilir
            if ek.startswith(("n", "N")):
                alt.append(konu + ek[0])
            alt.append(konu + ek)  # ek hiç yokmuş gibi ("Bakının"?) en son denenir
        return BilgiSorusu(tur, konu, metin, tuple(alt))
    return None
