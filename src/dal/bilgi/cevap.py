"""Bilgi sorusunu derlemde arayıp kanıtıyla cevaplamak.

Cevabın gövdesi her zaman derlemden **aynen alınmış bir cümledir** ve kaynağı (madde adı) yazılır.
Dal kendi cümlesiyle bilgi eklemez. Bulamazsa ya da kanıtlar çelişirse bunu söyler:

* **başkent:** "X'in başkenti Y" kalıbındaki cümleler toplanır; X'in kendi maddesindeki cümle
  önce gelir. Kanıtlar farklı şehirler söylüyorsa ikisi de kaynağıyla yazılır.
* **nerede / kimdir / nedir:** adı X olan maddenin ilk cümlesi. Aynı adla birden çok madde varsa
  (aynı adlı köyler, anlam ayrımı) hepsi listelenir; Dal birini seçip tahmin etmez.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: bilgi.dizin, bilgi.soru
    Kullananlar: dil.sohbet
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from dal.bilgi.dizin import Dizin, anahtar
from dal.bilgi.soru import BilgiSorusu

EN_COK_SECENEK = 5
_CUMLE = re.compile(r"(?<=[.!?])\s+(?=[A-ZÇĞİÖŞÜ0-9\"“(])")
_BUYUK, _KUCUK = "A-ZÇĞİÖŞÜÂÎÛ", "a-zçğıöşüâîû"
_BASKENT = re.compile(rf"(?<![{_BUYUK}{_KUCUK}])(?P<x>[{_BUYUK}][^\s,()\[\]'’]*(?: [{_BUYUK}][^\s,()\[\]'’]*){{0,3}})"
                      rf"['’](?:n[ıiuü]n|[ıiuü]n) başkenti (?P<y>[{_BUYUK}][{_KUCUK}]+(?: [{_BUYUK}][{_KUCUK}]+)?)"
                      rf"(?=['’]|[.,;:]| (?:ve|idi|oldu|olmuştur|olan|şehridir|kentidir)\b|$)")


_AD1 = rf"[{_BUYUK}][^\s,()\[\]'’]*"
#: "Ankara, Türkiye'nin başkenti ve en kalabalık ikinci şehridir." (şehrin kendi maddesindeki giriş)
_BASKENT_ONCE = re.compile(rf"^(?P<y>{_AD1}(?: {_AD1}){{0,2}}),(?: [^,.]{{0,40}})? (?P<x>{_AD1}(?: {_AD1}){{0,3}})"
                           rf"(?P<ek>['’](?:n[ıiuü]n|[ıiuü]n)) başkent(?:i|idir)(?=\s+(?:ve|olan)\b|[.,;]|$)")
# "Çankaya Köşkü, Türkiye'nin başkenti Ankara'da …" başkentin Çankaya Köşkü olduğunu söylemez: başkent
# sözcüğünden sonra yeni bir ad geliyorsa bu kalıp tutmaz (o cümleyi _BASKENT doğru okur: Ankara).
#: X'in kendi maddesinde: "Başkenti Ankara, en kalabalık şehri İstanbul'dur." / "başkenti ve en büyük şehri Paris'tir"
_BASKENT_KENDI = re.compile(rf"(?:^|[,;] |\. )[Bb]aşkenti(?: ve en (?:büyük|kalabalık) şehri)? (?P<y>[{_BUYUK}][{_KUCUK}]+(?: [{_BUYUK}][{_KUCUK}]+)?)"
                            rf"(?=['’]|[.,;:]| (?:ve|idi|oldu|olmuştur)\b|$)")


def cumleler(p: str) -> list[str]:
    return [c.strip() for c in _CUMLE.split(p) if c.strip()]


@dataclass
class Kanit:
    cumle: str
    baslik: str  # Vikipedi maddesi


@dataclass
class BilgiCevabi:
    soru: BilgiSorusu
    bulundu: bool
    kanitlar: list[Kanit] = field(default_factory=list)
    cevap: str | None = None  # kısa cevap (başkent sorusunda şehir adı)
    celiski: list[str] = field(default_factory=list)  # kanıtlar farklı cevaplar söylüyorsa
    neden: str = ""  # bulunamadıysa neden
    ana: bool = False  # ilk kanıt adı tam tutan madde; ötekiler aynı adlı başka maddeler
    ozet: str | None = None  # kısa cevap cümlesi: "Türkiye'nin başkenti Ankara"

    def metin(self) -> str:
        s = self.soru
        if not self.bulundu:
            return (f"Bilmiyorum: {self.neden}. Bildiğimi sanıp tahmin etmek yerine bunu söylüyorum. "
                    "İstersen: konuyu farklı bir adla ya da daha açık sorabilirsin.")
        if self.celiski:
            satirlar = [f"Kaynaklar {s.konu} için farklı şeyler söylüyor:"]
            satirlar += [f"• {_nokta(k.cumle)} (Vikipedi, {k.baslik})" for k in self.kanitlar]
            return "\n".join(satirlar)
        # Kesinleşmiş bilgi doğrudan söylenir ("Vikipedi'ye göre" denmez); kaynak sonda kısaca durur
        if len(self.kanitlar) == 1 or self.ana:
            k = self.kanitlar[0]
            govde = f"{self.ozet}." if self.ozet else _nokta(k.cumle)
            satirlar = [f"{govde} (Vikipedi, {k.baslik} maddesi)"]
            if len(self.kanitlar) > 1:  # aynı adla başka yerler/kişiler de var: söylenir, seçim yapılmaz
                satirlar.append(f"Aynı adla {len(self.kanitlar) - 1} madde daha var:")
                satirlar += [f"• {_nokta(x.cumle)} (Vikipedi, {x.baslik})" for x in self.kanitlar[1:]]
            return "\n".join(satirlar)
        satirlar = [f"“{s.konu}” adıyla {len(self.kanitlar)} madde var:"]
        satirlar += [f"• {_nokta(k.cumle)} (Vikipedi, {k.baslik})" for k in self.kanitlar]
        return "\n".join(satirlar)


def _nokta(c: str) -> str:
    return c if c.endswith((".", "!", "?", "…")) else c + "."


def tamlayan(ad: str) -> str:
    """Türkçe tamlayan eki: "İtalya" → "İtalya'nın", "Fransa" → "Fransa'nın", "İran" → "İran'ın"."""
    unluler = [c for c in ad.lower() if c in "aıoueiöü"]
    son = unluler[-1] if unluler else "e"
    ek = {"a": "ın", "ı": "ın", "o": "un", "u": "un", "e": "in", "i": "in", "ö": "ün", "ü": "ün"}[son]
    return f"{ad}'{'n' if ad[-1].lower() in 'aıoueiöü' else ''}{ek}"


def _ilk_cumle(p: str) -> str:
    c = cumleler(p)
    return c[0] if c else p


def cevapla(soru: BilgiSorusu, dizin: Dizin) -> BilgiCevabi:
    """Kullanıcının yazdığı ad bulunamazsa, ekin sınırına göre öteki okunuşlar denenir."""
    ilk = _cevapla(soru, dizin)
    for alt in soru.alternatifler:
        if ilk.bulundu:
            break
        c = _cevapla(BilgiSorusu(soru.tur, alt, soru.cumle), dizin)
        if c.bulundu:
            return c
    return ilk


def _cevapla(soru: BilgiSorusu, dizin: Dizin) -> BilgiCevabi:
    if soru.tur == "baskent":
        return _baskent(soru, dizin)
    maddeler = dizin.maddeler(soru.konu)
    if not maddeler:
        return BilgiCevabi(soru, False, neden=f"Vikipedi dizininde “{soru.konu}” adıyla bir madde bulamadım")
    tam = [m for m in maddeler if anahtar(m.baslik) == anahtar(soru.konu)
           and not re.search(r"anlam ayr", m.baslik + m.giris[:200], re.I)]
    # adı tam tutan madde önce; aynı kökü taşıyan öteki maddeler (aynı adlı köyler…) de söylenir
    sirali = tam[:1] + [m for m in maddeler if m not in tam[:1] and not re.search(r"anlam ayr", m.baslik, re.I)]
    kanitlar = [Kanit(_ilk_cumle(m.giris), m.baslik) for m in sirali[:EN_COK_SECENEK]]
    return BilgiCevabi(soru, True, kanitlar, ana=len(tam) == 1)


def _baskent(soru: BilgiSorusu, dizin: Dizin) -> BilgiCevabi:
    hedef = anahtar(soru.konu)
    bulgular = dizin.ara([soru.konu, "başkent*"], en_cok=200)
    bulgular += [b for m in dizin.maddeler(soru.konu, en_cok=3) if anahtar(m.baslik) == hedef
                 for b in dizin.ara([m.baslik, "başkent*"], en_cok=5) if b.baslik == m.baslik]
    adaylar: list[tuple[str, Kanit, int, str]] = []  # (şehir, kanıt, ağırlık, kısa cevap)
    for b in bulgular:
        kendi_maddesi = anahtar(b.baslik) == hedef
        for c in cumleler(b.metin):
            for m in _BASKENT.finditer(c):
                if anahtar(m.group("x")) == hedef:
                    adaylar.append((m.group("y"), Kanit(c, b.baslik), 3 if kendi_maddesi else 1, m.group(0)))
            m2 = _BASKENT_ONCE.match(c)
            if m2 and anahtar(m2.group("x")) == hedef:
                # şehrin kendi maddesi "Y, X'in başkentidir" diyorsa güçlü kanıttır
                agirlik = 2 if anahtar(b.baslik) == anahtar(m2.group("y")) else 1
                adaylar.append((m2.group("y"), Kanit(c, b.baslik), agirlik,
                                f"{m2.group('x')}{m2.group('ek')} başkenti {m2.group('y')}"))
            if kendi_maddesi:
                for m3 in _BASKENT_KENDI.finditer(c):
                    adaylar.append((m3.group("y"), Kanit(c, b.baslik), 3, f"{tamlayan(b.baslik)} başkenti {m3.group('y')}"))
    if not adaylar:
        return BilgiCevabi(soru, False, neden=f"Vikipedi dizininde “{soru.konu}” için başkentini söyleyen bir cümle bulamadım")
    # Ağırlıklı oy: ülkenin kendi maddesi 3, şehrin kendi maddesi 2, öteki maddeler 1. Açık bir üstünlük
    # yoksa Dal seçmez, çelişkiyi kaynaklarıyla gösterir.
    puan: Counter[str] = Counter()
    for y, _, w, _ in adaylar:
        puan[anahtar(y)] += w
    (en, p1), *kalan = puan.most_common()
    p2 = kalan[0][1] if kalan else 0
    if p2 and p2 * 2 > p1:
        farkli: dict[str, Kanit] = {}
        for y, k, _, _ in sorted(adaylar, key=lambda a: -a[2]):
            farkli.setdefault(anahtar(y), k)
        return BilgiCevabi(soru, True, list(farkli.values())[:EN_COK_SECENEK], celiski=list(farkli))
    y, k, _, ozet = max((a for a in adaylar if anahtar(a[0]) == en), key=lambda a: a[2])
    return BilgiCevabi(soru, True, [k], cevap=y, ozet=ozet)
