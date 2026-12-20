"""Saat hesabı: "22:30'dan 5 saat sonra saat kaç?", "90 minutes after 14:45".

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: ozellikler
    Kullananlar: —
"""

from __future__ import annotations

import re

from dal.ozellikler import Baglam, Ozellik

_SAAT = r"(?P<s>\d{1,2})(?:[:.](?P<d>\d{2}))?"
_SURE = r"(?:(?P<ks>\d{1,4}) ?%s)?(?: ?(?:ve |and )?(?P<kd>\d{1,5}) ?%s)?"
_TR = re.compile(rf"^(?:saat )?{_SAAT}(?:['’]?[dt][ae]n)? {_SURE % ('saat', '(?:dakika|dk)')} "
                 r"(?P<yon>sonra|önce)(?:sı|si)?(?: saat)?(?: kaç(?: olur| olacak| olur saat)?)?\W*$")
_EN = re.compile(rf"^(?:what time is it |what is )?{_SURE % ('hours?', '(?:minutes?|min)')} "
                 rf"(?P<yon>after|before) {_SAAT}\W*$")


def cevapla(mesaj: str, b: Baglam) -> str | None:
    soz = " ".join(mesaj.lower().split())
    m = _TR.match(soz) or _EN.match(soz)
    if m is None or not (m["ks"] or m["kd"]):
        return None
    en = m.re is _EN
    saat, dakika = int(m["s"]), int(m["d"] or 0)
    if saat > 23 or dakika > 59:
        return (f"{saat}:{dakika:02d} is not a time of day; hours go from 0 to 23." if en else
                f"{saat}:{dakika:02d} diye bir saat yok; saatler 0 ile 23 arasındadır.")
    sure = int(m["ks"] or 0) * 60 + int(m["kd"] or 0)
    gun, kalan = divmod(saat * 60 + dakika + (sure if m["yon"] in ("sonra", "after") else -sure), 24 * 60)
    ne = f"{kalan // 60:02d}:{kalan % 60:02d}"
    if gun == 0:
        return f"{ne}."
    if en:
        return f"{ne}, {abs(gun)} day{'s' if abs(gun) > 1 else ''} {'later' if gun > 0 else 'earlier'}."
    hangi = {1: "ertesi gün", -1: "önceki gün"}.get(gun, f"{abs(gun)} gün {'sonra' if gun > 0 else 'önce'}")
    return f"{ne} ({hangi})."


OZELLIK = Ozellik(
    ad="saat",
    baslik=("Saat hesabı", "Clock arithmetic"),
    ornek=("22:30'dan 5 saat sonra saat kaç?", "5 hours after 22:30"),
    cevapla=cevapla,
)
