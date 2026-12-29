"""Cümleden program: örnek istemeden, cümlenin sözcüklerini yapı taşlarına bağlayarak program kurmak.

"listedeki çift sayıların toplamını bulan program yaz" → ``sum([v for v in x if v % 2 == 0])``

Türkçede işler söyleniş sırasıyla uygulanır (liste → çiftleri → toplamı), bu yüzden cümle soldan sağa okunur ve
eldeki değer adım adım dönüşür. Sözlük yalnızca sözcüklerin **anlamını** bilir ("çift": 2'ye bölününce kalan 0);
hazır program tutmaz, programı birleşim kurar. Kullanıcının adıyla öğrettiği programlar da sözcük sayılır.

Uydurmaya karşı üç kural:

1. **Her sözcük hesaba katılır.** Anlamını bilmediğim tek bir sözcük varsa program yazılmaz; o sözcük söylenir.
2. **Türler tutmalı.** Sayıya liste işlemi uygulanmaz, kullanılmayan girdi kalmaz.
3. **Yazılan program kanıt değildir.** Gerçek Python'da çalıştırılır ve kendi denemeleri gösterilip sorulur;
   kullanıcı onaylamadan hiçbir şey öğrenilmez.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.birikim, dil.metin, kod.istek, kod.kesif, kod.kum_havuzu, kod.olcum,
        kod.taslar, kod.yapilar
    Kullananlar: dil.sohbet, kod.aktar, kod.cumle_cevap, kod.cumle_sinavi, kod.etkilesim,
        kod.etkilesim_canta, kod.etkilesim_oku, kod.etkilesim_sans
"""

from __future__ import annotations

import ast
import json
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from dal.core.birikim import Parca
from dal.dil.metin import fold, tr_lower
from dal.kod.taslar import tas_adi
from dal.kod.yapilar import yapi_adi

Dugum = Any
Kosul = Callable[[Dugum], Dugum]
Okunan = tuple[Kosul, str, str]  # (koşul, anlatım, uygulandığı tür)
TOPLULUK = ("sayilar", "metinler", "harfler")
_SAYI_SOZ = {"sifir": 0, "bir": 1, "iki": 2, "uc": 3, "dort": 4, "bes": 5, "alti": 6, "yedi": 7, "sekiz": 8,
             "dokuz": 9, "on": 10, "yuz": 100}
_SIRA = {"birinci": 1, "ikinci": 2, "ucuncu": 3, "dorduncu": 4, "besinci": 5}
SESLI = "aeıioöuüAEIİOÖUÜ"

# bir sayı: "5", "-2", "beş" ya da girdi adı "n"; ardından ek gelebilir: "5'ten", "n'e", "sıfırdan"
_NN = r"(-?\d+(?:\.\d+)?|" + "|".join(_SAYI_SOZ) + r"|[a-np-z])"
_DEN = r"['’]?(?:den|dan|ten|tan)"
_E = r"['’]?y?[ea]"
_IN = r"['’]?n?[iu]n"
_SON = r"(?![\w'’])"
_EK = r"\w*" + _SON
_TEK_EK = (r"(?:n?[iu]n|y?[iu]|y?[ea]|d[ea]n?|t[ea]n?|s[iu](?:n[iu]?n?)?|[iu]n[iu]?n?|d[ea]ki)?" + _SON)
_HARF = r"(\"[^\"]+\"|'[^']+'|“[^”]+”|[^\W\d_])"

#: Anlamı programı değiştirmeyen sözcükler
_BOS = re.compile(
    r"(?:bana|bir|bu|su|verilen|girilen|alinan|olan|olani|olanin|olanlari|olanlar|olanlarin|olarak|tane|tanesi|tanesini|"
    r"tum|butun|hali|halini|yeni|geri|toplu|aldigi|icindeki|icinde|lutfen|misin|misiniz|istiyorum|lazim|gerek|bul|bulan|bulur|buldur|bulsun|bulup|hesapla|"
    r"hesaplayan|hesaplar|hesaplasin|ver|veren|verir|versin|verip|dondur|donduren|dondurur|dondursun|dondurecek|goster|"
    r"gosteren|soyle|soyleyen|soylesin|yazdir|yazdiran|listele|listeleyen|kontrol|eden|eder|et|etsin|bak|bakan|diye|"
    r"sonuc|sonucu|sonucunu|alan|alip|alir|alsin|sonra|ardindan|de|da|ki|onun|onlarin|bunun|bunlarin|olsun|"
    r"python|pythonda|python['’]d?l?a|kod\w{0,4}|program\w{0,6}|fonksiyon\w{0,6}|betik|script|yaz|yazan|yazar|yazarmisin|"
    r"yazsana|yap|yapan|yapar|yapsana|olustur|olusturan|hazirla|"
    r"kendisi|kendisini|tamami|tamamini|oldugu|oldugunu|olup|olmadigini|olmadigi|hadi|acaba|eger|sadece|"
    r"yalnizca|yalniz|ve|belirle|belirleyen|cikti|ciktisi|deger|degeri|degerini)" + _SON)


@dataclass
class Program:
    govde: list[Any]
    parametreler: tuple[str, ...]
    turler: tuple[str, ...]
    donus: str
    parcalar: dict[str, Parca]
    adimlar: list[str] = field(default_factory=list)
    sabitler: list[Any] = field(default_factory=list)


@dataclass
class CumleSonucu:
    program: Program | None = None
    kod: str = ""
    bilinmeyen: list[str] = field(default_factory=list)  # anlamını bilmediğim sözcükler (yazıldığı gibi)
    neden: str = ""  # sözcükler bilindiği hâlde kurulamadıysa
    adim: int = 0  # anlamını bildiğim iş sözcüğü sayısı
    denemeler: list[tuple[tuple[Any, ...], Any]] = field(default_factory=list)  # kendi denemelerim


class Olmaz(Exception):
    """Cümle kurulamadı; neden kullanıcıya söylenir."""


@lru_cache(maxsize=1)
def _eylemler() -> dict[str, str]:
    from dal.kod.istek import _python

    return {k: e for e, k in _python()[1].items()}


def K(ad: str, *a: Dugum) -> Dugum:
    return (_eylemler()[ad], *a)


def Y(ad: str, *a: Dugum) -> Dugum:
    return ("parca", yapi_adi(ad), *a)


def T(yapi: str, turler: str, *a: Dugum) -> Dugum:
    return ("parca", tas_adi(yapi, tuple(turler.split(",")), False), *a)


def S(n: int | float) -> Dugum:
    return ("sayi", n)


def M(s: str) -> Dugum:
    return ("metin", s)


def AD(s: str) -> Dugum:
    return ("ad", s)


def _hepsini_carp() -> Parca:
    e = _eylemler()
    g = [[e["ata"], AD("t"), S(1)],
         [e["dongu"], AD("i"), K("uzunluk", AD("x")),
          [[e["ata"], AD("t"), K("carp", AD("t"), K("indeks", AD("x"), AD("i")))]]],
         [e["dondur"], AD("t")]]
    return Parca("kod", "hepsini_carp", ("x",), g, ("liste",), "sayi", "listedeki sayıların çarpımı", "cümle")


def _us() -> Parca:
    e = _eylemler()
    g = [[e["ata"], AD("t"), S(1)], [e["dongu"], AD("i"), AD("n"), [[e["ata"], AD("t"), K("carp", AD("t"), AD("x"))]]],
         [e["dondur"], AD("t")]]
    return Parca("kod", "kuvvet", ("x", "n"), g, ("sayi", "sayi"), "sayi", "x'in n. kuvveti", "cümle")


def _gezen(ad: str, bas: list[Any], ic: list[Any], son: Dugum, donus: str, anlat: str) -> Parca:
    """Listeyi baştan sona gezip bir durumu güncelleyen yardımcı."""
    e = _eylemler()
    return Parca("kod", ad, ("x",), [*bas, [e["dongu"], AD("i"), K("uzunluk", AD("x")), ic], [e["dondur"], son]],
                 ("liste",), donus, anlat, "cümle")


def _oncekiyle(yon: str) -> Dugum:
    """Eleman bir öncekine göre artan/azalan/aynı/farklı mı (ilk elemanın öncesi yoktur: yanlış)."""
    v, u = K("indeks", AD("x"), AD("i")), K("indeks", AD("x"), K("cikar", AD("i"), S(1)))
    k = {"artan": K("kucuk", u, v), "azalan": K("kucuk", v, u), "ayni": K("esit", u, v),
         "farkli": Y("degil", K("esit", u, v))}[yon]
    return Y("ve", K("kucuk", S(0), AD("i")), k)


def _en_uzun_seri(yon: str, metin: bool) -> Parca:
    e = _eylemler()
    t, m, s, i = AD("t"), AD("m"), AD("s"), AD("i")
    return _gezen(f"en_uzun_{yon}_seri", [[e["ata"], t, S(0)], [e["ata"], m, M("") if metin else ("liste", [])]],
                  [[e["ata"], s, S(1)], [e["eger"], _oncekiyle(yon), [[e["ata"], s, K("topla", t, S(1))]]], [e["ata"], t, s],
                   [e["eger"], K("kucuk", K("uzunluk", m), t),
                    [[e["ata"], m, Y("ilk", Y("sonrasi", AD("x"), K("cikar", K("topla", i, S(1)), t)), t)]]]],
                  m, "metin" if metin else "liste", f"art arda gelen en uzun {yon} bölüm")


def _birikimli() -> Parca:
    e = _eylemler()
    return _gezen("birikimli_toplam", [[e["ata"], AD("t"), S(0)], [e["ata"], AD("y"), ("liste", [])]],
                  [[e["ata"], AD("t"), K("topla", AD("t"), K("indeks", AD("x"), AD("i")))],
                   [e["ata"], AD("y"), Y("ekle", AD("y"), AD("t"))]], AD("y"), "liste", "her elemana kadarki toplam")


def _oncekine_gore(yon: str) -> Parca:
    """Bir öncekinden büyük/küçük/farklı elemanlar ("tekrarsız": ilk eleman da kalır)."""
    e = _eylemler()
    kosul = Y("degil", _oncekiyle("ayni")) if yon == "tekrarsiz" else _oncekiyle(yon)
    return _gezen({"tekrarsiz": "komsu_tekrarsiz"}.get(yon, f"oncekinden_{yon}"), [[e["ata"], AD("y"), ("liste", [])]],
                  [[e["eger"], kosul, [[e["ata"], AD("y"), Y("ekle", AD("y"), K("indeks", AD("x"), AD("i")))]]]],
                  AD("y"), "liste", "bir öncekine göre seçilen elemanlar")


def _en_buyuk_ardisik() -> Parca:
    e = _eylemler()
    v, t, s, y = K("indeks", AD("x"), AD("i")), AD("t"), AD("s"), AD("y")
    return _gezen("en_buyuk_ardisik_toplam", [[e["ata"], t, S(0)], [e["ata"], y, ("liste", [])]],
                  [[e["ata"], s, v], [e["eger"], K("kucuk", S(0), t), [[e["ata"], s, K("topla", t, v)]]], [e["ata"], t, s],
                   [e["ata"], y, Y("ekle", y, t)]], T("max", "liste", y), "sayi", "art arda gelen elemanların en büyük toplamı")


def _fib() -> Parca:
    e = _eylemler()
    t, w, s = AD("t"), AD("w"), AD("s")
    return Parca("kod", "fibonacci", ("n",),
                 [[e["ata"], t, S(0)], [e["ata"], w, S(1)],
                  [e["dongu"], AD("i"), AD("n"), [[e["ata"], s, K("topla", t, w)], [e["ata"], w, t], [e["ata"], t, s]]],
                  [e["dondur"], t]], ("sayi",), "sayi", "her biri önceki ikisinin toplamı olan dizinin n. sayısı", "cümle")


def _sec() -> Parca:
    """"eğer … ise … değilse …" bir değer olarak."""
    e = _eylemler()
    g = [[e["eger"], AD("kosul"), [[e["dondur"], AD("evet")]]], [e["dondur"], AD("hayir")]]
    return Parca("kod", "sec", ("kosul", "evet", "hayir"), g, ("mantik", "?", "?"), "?", "duruma göre seçer", "cümle")


def _sayi(s: str) -> int | float | None:
    if s in _SAYI_SOZ:
        return _SAYI_SOZ[s]
    return int(s) if re.fullmatch(r"-?\d+", s) else float(s) if re.fullmatch(r"-?\d+\.\d+", s) else None


def _tirnaksiz(s: str) -> str:
    return s.strip("\"'“”‘’")


class _Okur:
    """Cümleyi soldan sağa okuyup eldeki değeri adım adım dönüştürür."""

    def __init__(self, metin: str, programlar: Iterable[Parca] = ()) -> None:
        duz = metin.strip().rstrip(".!?")
        self.f = fold(tr_lower(duz))
        self.asil = duz if len(duz) == len(self.f) else self.f
        self.i = 0
        self.girdiler: dict[str, str] = {}
        self.cur: tuple[Dugum, str] | None = None
        self.grup: list[Dugum] = []
        self.suzgec: list[tuple[Kosul, str, str]] = []  # (koşul, anlatım, "ve" | "veya")
        self.baglac = "ve"
        self.son_suz: tuple[Dugum, str, Kosul] | None = None
        self.taban: tuple[Dugum, str] | None = None
        self.yigin: list[tuple[Dugum, str]] = []
        self.her = self.hepsi = False
        self.sira = ""  # "artan" | "azalan"
        self.kacta = False  # "kaç kelime": tekil sözcük çoğul demektir
        self.secili = False  # "en büyük", "ilk": ardından gelen "sayı/eleman" yeni girdi değildir
        self.parcalar: dict[str, Parca] = {}
        self.adimlar: list[str] = []
        self.sabitler: list[Any] = []
        self.bilinmeyen: list[str] = []
        self.is_sayisi = 0
        self.duz_metin = False  # tarifte tırnaksız kısa sonuç ("artık yıl") metindir
        self._v = 0
        self.ogretilen = [p for p in programlar if len(p.girdi_turleri) == 1 and len(p.aciklama) >= 3]
        self.ogretilen.sort(key=lambda p: -len(p.aciklama))

    # ---- yardımcılar
    def degisken(self) -> Dugum:
        self._v += 1
        return AD("v" if self._v == 1 else f"v{self._v}")

    def girdi(self, tur: str, ad: str = "") -> Dugum:
        if not ad:
            adaylar = {"sayi": "abcde", "isaret": ("islem",), "metin": "stu"}.get(tur, "xyz")
            ad = next((a for a in adaylar if a not in self.girdiler), "")
            if not ad:
                raise Olmaz("çok fazla girdi var")
        self.girdiler.setdefault(ad, tur)
        return AD(ad)

    def sayi_degeri(self, s: str) -> Dugum:
        n = _sayi(s)
        if n is not None:
            self.sabitler.append(n)
            return S(n)
        if self.girdiler.get(s, "sayi") != "sayi":
            raise Olmaz(f"“{s}” burada sayı olmalı")
        return self.girdi("sayi", s)

    def adim(self, s: str) -> None:
        self.adimlar.append(s)
        self.is_sayisi += 1

    @staticmethod
    def yaz(d: Dugum) -> str:
        return str(d[1]) if d[0] in ("sayi", "ad") else "…"

    def topluluk(self, tur: str = "sayilar") -> tuple[Dugum, str]:
        """Eldeki topluluk; bekleyen süzgeçler uygulanmış hâliyle. Yoksa bir liste girdisi açılır."""
        if self.grup:
            raise Olmaz("bunu ayrı ayrı girdilerle yapmayı bilmiyorum; liste olarak söyler misin?")
        if self.cur is None:
            self.cur = (self.girdi(tur), tur)
        d, t = self.cur
        t = "harfler" if t == "metin" else t
        if t not in TOPLULUK:
            raise Olmaz("burada bir liste ya da metin bekliyordum")
        if self.suzgec:
            kosul = self._birlesik()
            v = self.degisken()
            self.son_suz = (d, t, kosul)
            d = Y("suz", v, kosul(v), d)
            self.adim("şunları al: " + "".join((f" {b} " if i else "") + a for i, (_, a, b) in enumerate(self.suzgec)))
            self.suzgec = []
        self.cur = self.taban = (d, t)
        return d, t

    def _birlesik(self) -> Kosul:
        ks = list(self.suzgec)

        def k(v: Dugum) -> Dugum:
            d = ks[0][0](v)
            for f, _, b in ks[1:]:
                d = Y(b, d, f(v))
            return d
        return k

    def tekil(self) -> tuple[Dugum, str]:
        if self.cur is None:
            if self.grup:
                raise Olmaz("hangi girdiden söz ettiğini anlayamadım")
            self.cur = (self.girdi("sayi"), "sayi")
        return self.cur

    def ver(self, d: Dugum, t: str, anlat: str) -> None:
        self.cur = (d, t)
        self.grup = []
        if t in TOPLULUK:
            self.taban = self.cur
        self.adim(anlat)

    def carpim(self, d: Dugum) -> Dugum:
        self.parcalar["hepsini_carp"] = _hepsini_carp()
        return ("parca", "hepsini_carp", d)

    def sec(self, k: Dugum, a: Dugum, b: Dugum) -> Dugum:
        self.parcalar["sec"] = _sec()
        return ("parca", "sec", k, a, b)

    # ---- işler
    def esle(self, f: Callable[[Dugum], Dugum], anlat: str) -> None:
        """Sayıya doğrudan, listeye eleman eleman uygulanır."""
        if self.suzgec or self.her or (self.cur is not None and self.cur[1] in TOPLULUK):
            d, t = self.topluluk()
            if t != "sayilar":
                raise Olmaz(f"“{anlat}” sayılarla yapılır")
            v = self.degisken()
            self.ver(Y("don", v, f(v), d), "sayilar", f"her biri için: {anlat}")
            self.her = False
            return
        d, t = self.tekil()
        if t != "sayi":
            raise Olmaz(f"“{anlat}” sayılarla yapılır")
        self.ver(f(d), "sayi", anlat)

    def indir(self, ad: str) -> None:
        """Topluluğu tek değere indirir; iki değer bekliyorsa onları birleştirir."""
        if ad in ("fark", "bolum") or (self.yigin and self.cur is not None and self.cur[1] not in TOPLULUK
                                       and not self.suzgec):
            self.ikili(ad)
            return
        if self.grup:
            self._grup_indir(ad)
            return
        d, t = self.topluluk()
        if ad == "sayi":
            self.ver(K("uzunluk", d), "sayi", "kaç tane olduğunu say")
            return
        if t != "sayilar":
            raise Olmaz("bu iş için sayılar gerekir")
        if ad == "toplam":
            self.ver(T("sum", "liste", d), "sayi", "topla")
        elif ad == "carpim":
            self.ver(self.carpim(d), "sayi", "hepsini çarp")
        elif ad == "ortalama":
            self.ver(K("bol", T("sum", "liste", d), K("uzunluk", d)), "sayi", "topla, kaç tane olduğuna böl")
        else:
            self.ver(T(ad, "liste", d), "sayi", "en büyüğünü al" if ad == "max" else "en küçüğünü al")

    def _grup_indir(self, ad: str) -> None:
        g = self.grup
        d = g[0]
        if ad in ("toplam", "carpim", "ortalama"):
            for x in g[1:]:
                d = K("carp" if ad == "carpim" else "topla", d, x)
            d = K("bol", d, S(len(g))) if ad == "ortalama" else d
        elif ad in ("max", "min"):
            for x in g[1:]:
                d = self.sec(K("kucuk", d, x) if ad == "max" else K("kucuk", x, d), x, d)
        else:
            raise Olmaz("bunu ayrı ayrı girdilerle yapmayı bilmiyorum")
        self.ver(d, "sayi", {"toplam": "topla", "carpim": "çarp", "ortalama": "ortalamasını al",
                             "max": "en büyüğünü al", "min": "en küçüğünü al"}[ad])

    def ikili(self, ad: str) -> None:
        if self.yigin and self.cur is not None:
            a, b = self.yigin.pop(), self.cur
        elif len(self.grup) == 2:
            a, b = (self.grup[0], "sayi"), (self.grup[1], "sayi")
        else:
            raise Olmaz("iki değer gerekiyor ama bir tane buldum")
        if a[1] != "sayi" or b[1] != "sayi":
            raise Olmaz("bu iş için iki sayı gerekir")
        isler = {"toplam": ("topla", "ikisini topla"), "carpim": ("carp", "ikisini çarp"),
                 "fark": ("cikar", "birinciden ikinciyi çıkar"), "bolum": ("bol", "birinciyi ikinciye böl")}
        if ad == "ortalama":
            self.ver(K("bol", K("topla", a[0], b[0]), S(2)), "sayi", "ikisinin ortalamasını al")
            return
        if ad not in isler:
            raise Olmaz("iki değeri böyle birleştirmeyi bilmiyorum")
        self.ver(K(isler[ad][0], a[0], b[0]), "sayi", isler[ad][1])

    def kosul_oku(self, f: str) -> tuple[Kosul, str, str, int] | None:
        """Baştaki koşul: (koşul, anlatım, tür, kaç harf okundu). "… olmayan/değil" tersine çevirir."""
        for desen, kur in _KOSULLAR:
            m = desen.match(f)
            if m is None:
                continue
            k, anlat, tur = kur(self, m)
            son = m.end()
            n = re.match(r"\s*(?:olmayan\w*|degil(?!se)\w*)", f[son:])
            if n:
                return _tersi(k), f"{anlat} olmayan", tur, son + n.end()
            return k, anlat, tur, son
        return None

    # ---- okuma
    def oku(self) -> None:
        while self.i < len(self.f):
            m = re.match(r"[\s,;:.]+", self.f[self.i:])
            if m:
                self.i += m.end()
                continue
            if self.adim_at():
                continue
            m = re.match(r"[^\s,;]+", self.f[self.i:])
            assert m is not None
            self.bilinmeyen.append(self.asil[self.i:self.i + m.end()])
            self.i += m.end()

    def adim_at(self) -> bool:
        f = self.f[self.i:]
        if self._ogretilen(f):
            return True
        m = re.match(r"(?:ve|ile|veya|ya da)" + _SON, f)
        if m and self._bagla(m.group(0), f[m.end():].lstrip()):
            self.i += m.end()
            return True
        k = self.kosul_oku(f)
        if k is not None:
            self._kosul_uygula(k, f[k[3]:].lstrip())
            self.baglac = "ve"
            self.i += k[3]
            return True
        for desen, is_ in _ISLER:
            m = desen.match(f)
            if m and is_(self, m) is not False:
                self.i += m.end()
                return True
        m = _BOS.match(f)
        if m:
            self.i += m.end()
            return True
        return False

    def _kosul_uygula(self, k: tuple[Kosul, str, str, int], kalan: str) -> None:
        kosul, anlat, tur, _ = k
        soru = re.match(r"(?:mi|mu)" + _SON + r"|olup|olmadig|oldug|midir|mudur", kalan) is not None
        tekil = self.cur is not None and self.cur[1] in ("sayi", "metin") and not self.suzgec
        if tekil and not (self.cur is not None and self.cur[1] == "metin" and tur == "harf"):
            assert self.cur is not None
            if (self.cur[1] == "metin") != (tur == "metin"):
                raise Olmaz(f"“{anlat}” buna uygulanmaz")
            if not soru and self.cur[1] == "metin" and _KELIME.match(kalan):
                self.suzgec.append((kosul, anlat, self.baglac))  # "cümledeki 3 harften uzun kelimeler"
                return
            if not soru and not _SORU_EKI.search(self.f[self.i:self.i + k[3]]):
                raise Olmaz(f"“{anlat}” sözünü neye bağlayacağımı anlayamadım")
            self.ver(kosul(self.cur[0]), "mantik", f"{anlat} mi diye bak")
        elif self.hepsi and soru:
            d, _ = self.topluluk()
            v = self.degisken()
            self.ver(K("esit", K("uzunluk", Y("suz", v, Y("degil", kosul(v)), d)), S(0)), "mantik",
                     f"hepsi {anlat} mi diye bak")
        elif soru:
            raise Olmaz("neyin sorulduğunu anlayamadım")
        else:
            self.suzgec.append((kosul, anlat, self.baglac))

    def _bagla(self, soz: str, kalan: str) -> bool:
        if self.suzgec and self.kosul_oku(kalan):
            self.baglac = "veya" if soz in ("veya", "ya da") else "ve"
            return True
        if soz in ("veya", "ya da"):
            return False
        if self.cur is not None and self.cur[1] == "sayi" and _DEGER_BASI.match(kalan):
            self.yigin.append(self.cur)
            self.cur, self.secili = self.taban, False
            return True
        return soz == "ve"

    def _ogretilen(self, f: str) -> bool:
        """Kullanıcının öğrettiği ad, eldeki değere uygulanır."""
        if self.cur is None and not self.suzgec:
            return False
        for p in self.ogretilen:
            kelimeler = re.findall(r"\w+", fold(tr_lower(p.aciklama)))
            m = re.match(r"\s+".join(re.escape(k[: max(3, len(k) - 2)]) + r"\w*" for k in kelimeler), f)
            if not m or p.donus not in ("sayi", "metin", "mantik", "liste", "ondalik"):
                continue
            g, t = p.girdi_turleri[0], self.cur[1] if self.cur else "sayilar"
            if not ((g == "liste" and (t in ("sayilar", "metinler") or self.suzgec)) or
                    (g in ("sayi", "metin") and t == g and not self.suzgec)):
                continue
            d = self.topluluk()[0] if g == "liste" else self.tekil()[0]
            self.parcalar[p.ad] = p
            self.ver(("parca", p.ad, d), {"liste": "sayilar", "ondalik": "sayi"}.get(p.donus, p.donus),
                     f"öğrettiğin “{p.aciklama}”")
            self.i += m.end()
            return True
        return False

    def bitir(self) -> tuple[Dugum, str]:
        if self.suzgec:
            self.topluluk()
        if self.yigin:
            raise Olmaz("iki değer buldum ama onlarla ne yapacağımı cümlede bulamadım")
        if self.cur is None or self.her:
            raise Olmaz("ne yapılacağını cümlede bulamadım")
        d, t = self.cur
        if t == "harfler" and d[0] != "ad":  # süzülmüş harfler yeniden metin olur
            d, t = Y("bitistir", M(""), d), "metin"
        return d, t


def _tersi(k: Kosul) -> Kosul:
    return lambda v: Y("degil", k(v))


# ---------------------------------------------------------------- sözlük: koşullar

def _karsilastir(tur: str) -> Callable[[_Okur, re.Match[str]], Okunan]:
    def kur(o: _Okur, m: re.Match[str]) -> Okunan:
        n = o.sayi_degeri(m.group(1))
        s = o.yaz(n)
        secenek: dict[str, tuple[Kosul, str]] = {
            "buyuk": (lambda v: K("kucuk", n, v), f"{s} değerinden büyük"),
            "kucuk": (lambda v: K("kucuk", v, n), f"{s} değerinden küçük"),
            "enaz": (lambda v: Y("degil", K("kucuk", v, n)), f"en az {s}"),
            "encok": (lambda v: Y("degil", K("kucuk", n, v)), f"en çok {s}"),
            "bolunen": (lambda v: K("esit", K("kalan", v, n), S(0)), f"{s} ile tam bölünen"),
            "esit": (lambda v: K("esit", v, n), f"{s} değerine eşit"),
        }
        return (*secenek[tur], "sayi")
    return kur


def _sabit(kosul: Callable[[_Okur, Dugum], Dugum], anlat: str, tur: str = "sayi") -> Callable[[_Okur, re.Match[str]], Okunan]:
    return lambda o, m: ((lambda v: kosul(o, v)), anlat, tur)


def _asal(o: _Okur, v: Dugum) -> Dugum:
    w = o.degisken()
    return K("esit", K("uzunluk", Y("suz", w, K("esit", K("kalan", v, w), S(0)), Y("birden", v))), S(2))


def _unsuz(o: _Okur, v: Dugum) -> Dugum:
    return Y("ve", T("str.isalpha", "metin", v), Y("degil", Y("icinde", v, M(SESLI))))


def _harf_boyu_kosulu(o: _Okur, m: re.Match[str]) -> Okunan:
    buyuk = m.group(1) == "buyuk"
    return ((lambda v: T("str.isupper" if buyuk else "str.islower", "metin", v)),
            f"{'büyük' if buyuk else 'küçük'} harf", "harf")


def _uzunluk(o: _Okur, m: re.Match[str]) -> Okunan:
    n = o.sayi_degeri(m.group(1))
    uzun = m.group(2) not in ("kisa", "az")
    return ((lambda v: K("kucuk", n, K("uzunluk", v)) if uzun else K("kucuk", K("uzunluk", v), n)),
            f"{o.yaz(n)} harften {'uzun' if uzun else 'kısa'}", "metin")


def _bas_son(o: _Okur, m: re.Match[str]) -> Okunan:
    h = _tirnaksiz(o.asil[o.i + m.start(1):o.i + m.end(1)])
    bas = m.group(2).startswith("bas")
    return ((lambda v: T("str.startswith" if bas else "str.endswith", "metin,metin", v, M(h))),
            f"“{h}” ile {'başlayan' if bas else 'biten'}", "metin")


def _iki_bolen(o: _Okur, m: re.Match[str]) -> Okunan:
    a, b = o.sayi_degeri(m.group(1)), o.sayi_degeri(m.group(3))
    bag = "veya" if m.group(2) == "veya" else "ve"
    return ((lambda v: Y(bag, K("esit", K("kalan", v, a), S(0)), K("esit", K("kalan", v, b), S(0)))),
            f"{o.yaz(a)} {bag} {o.yaz(b)} ile tam bölünen", "sayi")


_c = re.compile
_BOLUN = r" (?:tam |kalansiz )?bolun(?:en|up bolunmedig\w+|ebilen|ebilir|uyor|ur)"
_KELIME = _c(r"(?:ve|veya|olan|kelime|sozcuk)")
_SORU_EKI = _c(r"bolunup|bolunuyor|bolunur|bolunebilir")
_KOSULLAR: list[tuple[re.Pattern[str], Callable[[_Okur, re.Match[str]], Okunan]]] = [
    (_c(r"(?:hem )?" + _NN + _E + r" (veya|ve|hem de|hem) " + _NN + _E + _BOLUN + _SON), _iki_bolen),
    (_c(_NN + r" (?:harf|karakter)(?:li|ten|den)? ?(?:daha )?(uzun|fazla|cok|kisa|az)" + _SON), _uzunluk),
    (_c(_NN + _DEN + r" (?:buyuk|fazla) (?:veya|ya da) esit" + _SON), _karsilastir("enaz")),
    (_c(_NN + _DEN + r" (?:kucuk|az) (?:veya|ya da) esit" + _SON), _karsilastir("encok")),
    (_c(_NN + _DEN + r" (?:daha )?(?:buyuk|fazla|yuksek|cok)" + _SON), _karsilastir("buyuk")),
    (_c(_NN + _DEN + r" (?:daha )?(?:kucuk|az|dusuk)" + _SON), _karsilastir("kucuk")),
    (_c(_NN + _E + r" esit" + _SON), _karsilastir("esit")),
    (_c(_NN + _E + _BOLUN + _SON), _karsilastir("bolunen")),
    (_c(_NN + _IN + r" kati(?= ?(?:olan|olup|mi|$))"), _karsilastir("bolunen")),
    (_c(r"cift" + _SON), _sabit(lambda o, v: K("esit", K("kalan", v, S(2)), S(0)), "çift")),
    (_c(r"tek(?= (?:sayi|olan|olmayan|mi|olup|eleman|oldug|veya|ve)|$)"),
     _sabit(lambda o, v: K("esit", K("kalan", v, S(2)), S(1)), "tek")),
    (_c(r"pozitif" + _SON), _sabit(lambda o, v: K("kucuk", S(0), v), "pozitif")),
    (_c(r"negatif" + _SON), _sabit(lambda o, v: K("kucuk", v, S(0)), "negatif")),
    (_c(r"asal" + _SON), _sabit(_asal, "asal")),
    (_c(r"(?:sesli|unlu)" + _SON), _sabit(lambda o, v: Y("icinde", v, M(SESLI)), "sesli", "harf")),
    (_c(r"(?:sessiz|unsuz)(?= harf|ler)"), _sabit(_unsuz, "sessiz", "harf")),
    (_c(r"rakam(?= olan)"), _sabit(lambda o, v: T("str.isdigit", "metin", v), "rakam", "harf")),
    (_c(r"(buyuk|kucuk) harf(?= ?(?:olan|ler|say))"),
     _harf_boyu_kosulu),
    (_c(r"palindrom" + _SON), _sabit(lambda o, v: K("esit", v, Y("ters", v)), "tersten de aynı okunan", "metin")),
    (_c(_HARF + r"(?: harfi)? ?(?:ile|yle|yla) (basla|bit)\w+" + _SON), _bas_son),
]

#: "… ile/ve" sonrasında yeni bir değer başlıyor mu ("en büyük ile en küçüğün farkı")
_DEGER_BASI = _c(r"(?:en (?:buyu|kucu)|ilk|son|toplam|carpim|ortalama|eleman sayi|uzunlu|[a-np-z]['’ ]|[a-np-z]$)")


# ---------------------------------------------------------------- sözlük: işler

def _liste(o: _Okur, m: re.Match[str]) -> None:
    if o.cur is not None and o.cur[0][0] != "ad" and o.cur[1] in TOPLULUK and re.search(r"(?:liste|dizi)si", m.group(0)):
        return  # "birikimli toplam listesi": yeni bir girdi değil, az önce çıkan listenin kendisi
    if m.group("iki"):
        o.yigin.append((o.girdi("sayilar"), "sayilar"))
        o.cur = (o.girdi("sayilar"), "sayilar")
        return
    ad = m.group("ad") or next((a for a, t in o.girdiler.items() if t in ("sayilar", "metinler")), "")
    tur = "metinler" if (m.group("tur") or "")[:3] in ("kel", "met") else "sayilar"
    d = o.girdi(tur, ad)
    if o.girdiler[d[1]] not in ("sayilar", "metinler"):
        raise Olmaz(f"“{d[1]}” hem liste hem başka bir şey olamaz")
    o.cur = o.taban = (d, o.girdiler[d[1]])


def _sayilar(o: _Okur, m: re.Match[str]) -> None:
    if o.grup and not o.suzgec:
        return
    if o.cur is not None and o.cur[1] not in TOPLULUK:
        raise Olmaz("hangi sayılardan söz ettiğini anlayamadım")
    o.topluluk()


def _sayi_girdisi(o: _Okur, m: re.Match[str]) -> bool | None:
    if o.secili:  # "en büyük sayı": sayı, seçilenin kendisidir
        o.secili = False
        return None
    if o.suzgec or o.her:
        o.topluluk()
        return None
    if o.cur is not None and o.cur[1] in TOPLULUK:
        # "listede verilen sayı var mı"
        if not re.match(r"\s*(?:var|bulun|gec|olup|kac kez|kac defa|kac kere)", o.f[o.i + m.end():]):
            return False
        o.yigin.append(o.cur)
        o.cur = (o.girdi("sayi"), "sayi")
        return None
    if o.cur is None:
        sayilar = [a for a, t in o.girdiler.items() if t == "sayi"]
        o.cur = (AD(sayilar[0]) if len(sayilar) == 1 else o.girdi("sayi"), "sayi")
    return None


def _kac_sayi(o: _Okur, m: re.Match[str]) -> None:
    n = int(_sayi(m.group(1)) or 0)
    if o.cur is not None or o.grup or not 2 <= n <= 5:
        raise Olmaz("kaç girdi istediğini anlayamadım")
    o.grup = [o.girdi("sayi") for _ in range(n)]


def _adli_girdiler(o: _Okur, m: re.Match[str]) -> bool | None:
    adlar = re.findall(r"(?<![a-z])[a-np-z](?![a-z])", re.sub(r"['’]\w+", "", m.group(0)))
    if any(o.girdiler.get(a, "sayi") != "sayi" for a in adlar) or o.cur is not None:
        return False
    o.grup = [o.girdi("sayi", a) for a in adlar]
    return None


def _adli_girdi(o: _Okur, m: re.Match[str]) -> bool | None:
    ad = m.group(1)
    t = o.girdiler.get(ad, "sayi")
    if o.cur is not None and not o.yigin and o.cur[0] != AD(ad):
        return False
    o.cur = (o.girdi(t, ad), t)
    if t in TOPLULUK:
        o.taban = o.cur
    return None


def _metin(o: _Okur, m: re.Match[str]) -> bool | None:
    if o.secili:
        o.secili = False
        return None
    if o.kacta and o.f[o.i:].startswith(("kelime", "sozcu")):
        _kelimeler(o, m)
        return None
    if o.cur is not None and o.cur[1] == "metin" and not o.suzgec:
        return None
    if o.suzgec or (o.cur is not None and o.cur[1] == "metinler") or (o.her and o.cur is not None):
        _kelimeler(o, m)
        return None
    if o.cur is not None:
        return False
    metinler = [a for a, t in o.girdiler.items() if t == "metin"]
    o.cur = (AD(metinler[0]) if metinler else o.girdi("metin"), "metin")
    return None


def _kelimeler(o: _Okur, m: re.Match[str]) -> None:
    if o.cur is not None and o.cur[1] == "metin":
        o.cur = (T("str.split", "metin", o.cur[0]), "metinler")
        o.adim("kelimelerine ayır")
    elif o.cur is not None and o.cur[1] == "sayilar" and o.cur[0][0] == "ad":
        o.girdiler[o.cur[0][1]] = "metinler"
        o.cur = (o.cur[0], "metinler")
    o.topluluk("metinler")


def _kelime_sayisi(o: _Okur, m: re.Match[str]) -> None:
    if m.group(1) in ("kelime", "sozcuk"):
        _kelimeler(o, m)
    o.indir("sayi")


def _harfler(o: _Okur, m: re.Match[str]) -> bool | None:
    if o.secili:
        o.secili = False
        return None
    if o.cur is None:
        o.cur = (o.girdi("metin"), "metin")
    if o.cur[1] not in ("metin", "harfler"):
        return False
    o.topluluk()
    return None


def _harf_degeri(o: _Okur, m: re.Match[str]) -> None:
    """"kaç tane a harfi": o harfe eşit olanlar."""
    h = _tirnaksiz(o.asil[o.i + m.start(1):o.i + m.end(1)])
    if o.cur is None:
        o.cur = (o.girdi("metin"), "metin")
    if o.cur[1] not in ("metin", "harfler"):
        raise Olmaz("harf yalnızca metinde aranır")
    o.suzgec.append(((lambda v: K("esit", v, M(h))), f"“{h}” olan", "ve"))
    o.topluluk()


def _elemanlar(o: _Okur, m: re.Match[str]) -> None:
    if o.secili:
        o.secili = False
        return
    o.topluluk()


def _basamaklar(o: _Okur, m: re.Match[str]) -> None:
    d, t = o.tekil()
    if t != "sayi":
        raise Olmaz("basamak yalnızca sayıda olur")
    v = o.degisken()
    o.ver(Y("don", v, Y("sayiya", v), T("str", "sayi", T("abs", "sayi", d))), "sayilar", "basamaklarına ayır")


def _bolenler(o: _Okur, m: re.Match[str]) -> None:
    d, t = o.tekil()
    if t != "sayi":
        raise Olmaz("bölen yalnızca sayıda olur")
    v = o.degisken()
    o.ver(Y("suz", v, K("esit", K("kalan", d, v), S(0)), Y("birden", d)), "sayilar", "tam bölenlerini bul")


def _aralik(o: _Okur, m: re.Match[str]) -> None:
    son = (o.sayi_degeri(m.group("son")) if m.group("son") else
           o.tekil()[0] if o.cur is not None else o.girdi("sayi"))
    bas = m.group("bas") or "1"
    n = _sayi(bas)
    if n is not None and n < 0:
        raise Olmaz("eksi sayıdan başlayan aralığı bilmiyorum")
    if n == 0:
        d = Y("aralik", K("topla", son, S(1)))
    elif n == 1:
        d = Y("birden", son)
    else:
        b, v = o.sayi_degeri(bas), o.degisken()
        d = Y("suz", v, Y("degil", K("kucuk", v, b)), Y("birden", son))
    o.ver(d, "sayilar", f"{bas} ile {o.yaz(son)} arasındaki sayıları sırala ({o.yaz(son)} dahil)")
    o.is_sayisi -= 1


def _en(o: _Okur, m: re.Match[str]) -> None:
    sira, yon = m.groupdict().get("sira"), m.group("yon")
    buyuk = yon.startswith("buyu")
    if sira:
        d, t = o.topluluk()
        if t != "sayilar":
            raise Olmaz("bu iş için sayılar gerekir")
        s = T("sorted", "liste", d)
        o.ver(K("indeks", Y("ters", s) if buyuk else s, S(_SIRA[sira] - 1)), "sayi",
              f"sırala, {'büyükten' if buyuk else 'küçükten'} {_SIRA[sira]}. olanı al")
    elif yon in ("uzun", "kisa"):
        if o.cur is None or o.cur[1] in ("metin", "sayilar"):
            _kelimeler(o, m)
        d, t = o.topluluk("metinler")
        if t != "metinler":
            raise Olmaz(f"“en {'uzun' if yon == 'uzun' else 'kısa'}” sözünü yalnızca kelimelerde biliyorum")
        v, w = o.degisken(), o.degisken()
        boy = T("max" if yon == "uzun" else "min", "liste", Y("don", v, K("uzunluk", v), d))
        o.ver(K("indeks", Y("suz", w, K("esit", K("uzunluk", w), boy), d), S(0)), "metin",
              f"en {'uzununu' if yon == 'uzun' else 'kısasını'} al (eşitse ilk geçeni)")
    else:
        o.indir("max" if buyuk else "min")
    o.secili = True


def _buyugu(o: _Okur, m: re.Match[str]) -> bool | None:
    """"iki sayıdan büyük olanı"."""
    if len(o.grup) < 2:
        return False
    o.indir("max" if m.group(1) == "buyuk" else "min")
    return None


def _ilk_son(o: _Okur, m: re.Match[str]) -> None:
    d, t = o.topluluk()
    ilk, n = m.group(1) == "ilk", m.group(2)
    if n:
        if not ilk:
            raise Olmaz("sondan birkaç eleman almayı bilmiyorum")
        s = o.sayi_degeri(n)
        o.ver(Y("ilk", d, s), t, f"ilk {o.yaz(s)} tanesini al")
        o.secili = True
        return
    o.ver(K("indeks", d, S(0)) if ilk else Y("son", d),
          {"sayilar": "sayi", "metinler": "metin", "harfler": "metin"}[t], "ilkini al" if ilk else "sonuncusunu al")
    o.secili = True


def _uygula(ad: str) -> Callable[[_Okur, re.Match[str]], None]:
    return lambda o, m: o.indir(ad)


def _say(o: _Okur, m: re.Match[str]) -> bool | None:
    if o.cur is None and not o.suzgec:
        return False
    if o.cur is not None and o.cur[1] == "sayi":  # "kaç … olduğunu sayan": aynı iş iki kez söylenmiş
        return None if o.adimlar and "say" in o.adimlar[-1] else False
    o.indir("sayi")
    return None


def _kac(o: _Okur, m: re.Match[str]) -> bool | None:
    """"kaç X var/olduğu": X'i oku, sonra say."""
    basla = o.i
    o.i += m.end()
    o.kacta = True
    while o.i < len(o.f) and not re.match(r"(?:var|bulun|gec|oldug|olup)", o.f[o.i:]):
        b = re.match(r"\s+", o.f[o.i:])
        if b:
            o.i += b.end()
        elif not o.adim_at():
            return _geri(o, basla)
    s = re.match(r"\w+(?: oldug\w+| bulun\w+)?", o.f[o.i:])
    if s is None:
        return _geri(o, basla)
    o.kacta = False
    o.indir("sayi")
    o.i += s.end() - m.end()  # çağıran m.end() ekler
    return None


def _geri(o: _Okur, yer: int) -> bool:
    o.i = yer
    raise Olmaz("“kaç” sorusunda neyin sayılacağını anlayamadım")


def _ussu(n: int) -> Callable[[_Okur, re.Match[str]], None]:
    def f(o: _Okur, m: re.Match[str]) -> None:
        o.esle(lambda v: K("carp", v, v) if n == 2 else K("carp", K("carp", v, v), v), "karesini al" if n == 2 else "küpünü al")
    return f


def _islem(ad: str) -> Callable[[_Okur, re.Match[str]], None]:
    anlat = {"carp": "{} ile çarp", "topla": "{} ekle", "cikar": "{} çıkar", "bol": "{} ile böl",
             "kalan": "{} ile bölümünden kalanı al"}

    def f(o: _Okur, m: re.Match[str]) -> None:
        if ad != "kalan" and o.grup:
            raise Olmaz("bunu ayrı ayrı girdilerle yapmayı bilmiyorum")
        konu = o.cur
        n = o.sayi_degeri(m.group(1))
        o.cur = konu
        o.esle(lambda v: K(ad, v, n), anlat[ad].format(o.yaz(n)))
    return f


def _yarisi(o: _Okur, m: re.Match[str]) -> None:
    o.esle(lambda v: K("bol", v, S(2)), "yarısını al")


def _mutlak(o: _Okur, m: re.Match[str]) -> None:
    o.esle(lambda v: T("abs", "sayi", v), "mutlak değerini al")


def _faktoriyel(o: _Okur, m: re.Match[str]) -> None:
    o.esle(lambda v: o.carpim(Y("birden", v)), "1'den kendisine kadar sayıları çarp")


def _yon(o: _Okur, m: re.Match[str]) -> None:
    o.sira = "azalan" if m.group(0).startswith(("buyuk", "azal")) else "artan"
    if o.cur is not None and o.adimlar and o.adimlar[-1] == "küçükten büyüğe sırala" and o.sira == "azalan":
        o.ver(Y("ters", o.cur[0]), o.cur[1], "büyükten küçüğe çevir")


def _sirala(o: _Okur, m: re.Match[str]) -> None:
    d, t = o.topluluk()
    d = T("sorted", "metin" if t == "harfler" else "liste", d)
    azalan = o.sira == "azalan"
    o.ver(Y("ters", d) if azalan else d, t, "büyükten küçüğe sırala" if azalan else "küçükten büyüğe sırala")


def _sirali(o: _Okur, m: re.Match[str]) -> None:
    d, _ = o.topluluk()
    s = T("sorted", "liste", d)
    o.ver(K("esit", d, Y("ters", s) if o.sira == "azalan" else s), "mantik", "sıralı hâliyle aynı mı diye bak")


def _ters(o: _Okur, m: re.Match[str]) -> None:
    if o.cur is None and not o.suzgec:
        raise Olmaz("neyin ters çevrileceğini anlayamadım")
    if o.cur is not None and o.cur[1] == "metin":
        o.ver(Y("ters", o.cur[0]), "metin", "ters çevir")
    elif o.cur is not None and o.cur[1] == "sayi":
        o.ver(Y("sayiya", Y("ters", T("str", "sayi", o.cur[0]))), "sayi", "basamaklarını ters çevir")
    else:
        d, t = o.topluluk()
        o.ver(Y("ters", d), t, "ters çevir")


def _harf_boyu(o: _Okur, m: re.Match[str]) -> None:
    yapi = "str.upper" if m.group(1) == "buyuk" else "str.lower"
    ad = "büyük" if m.group(1) == "buyuk" else "küçük"
    if o.cur is None:
        o.cur = (o.girdi("metin"), "metin")
    d, t = o.cur
    if t == "metinler":
        v = o.degisken()
        o.ver(Y("don", v, T(yapi, "metin", v), d), "metinler", f"her birini {ad} harfe çevir")
        o.her = False
    elif t == "metin" or (t == "harfler" and d[0] == "ad"):
        o.ver(T(yapi, "metin", d), "metin", f"{ad} harfe çevir")
    else:
        raise Olmaz("harf çevirme yalnızca metinde olur")


def _sil(o: _Okur, m: re.Match[str]) -> bool | None:
    """"negatif sayıları çıkaran": süzülenlerin dışında kalanlar."""
    if o.suzgec:
        o.topluluk()
    if o.son_suz is None or o.cur is None or o.cur[1] not in TOPLULUK:
        return False
    d, t, kosul = o.son_suz
    v = o.degisken()
    o.ver(Y("suz", v, Y("degil", kosul(v)), d), t, "onları çıkar, kalanları ver")
    o.son_suz = None
    return None


def _cikar(o: _Okur, m: re.Match[str]) -> bool | None:
    if len(o.grup) == 2:
        o.indir("fark")
        return None
    return _sil(o, m)


def _tekrarsiz(o: _Okur, m: re.Match[str]) -> None:
    d, t = o.topluluk()
    i, j = o.degisken(), o.degisken()
    sira = Y("suz", i, Y("degil", Y("icinde", K("indeks", d, i), Y("ilk", d, i))), Y("aralik", K("uzunluk", d)))
    o.ver(Y("don", j, K("indeks", d, j), sira), t, "her birini bir kez al")


def _birlestir(o: _Okur, m: re.Match[str]) -> bool | None:
    if not o.yigin or o.cur is None or o.yigin[-1][1] != o.cur[1]:
        return False
    a = o.yigin.pop()
    o.ver(K("topla", a[0], o.cur[0]), o.cur[1], "uç uca ekle")
    return None


def _var_mi(o: _Okur, m: re.Match[str]) -> bool | None:
    if o.yigin and o.yigin[-1][1] in TOPLULUK and o.cur is not None and o.cur[1] in ("sayi", "metin"):
        a = o.yigin.pop()
        o.ver(Y("icinde", o.cur[0], a[0]), "mantik", "içinde var mı diye bak")
        return None
    if o.cur is None or o.cur[1] not in TOPLULUK or o.son_suz is None:
        return False
    o.ver(K("kucuk", S(0), K("uzunluk", o.cur[0])), "mantik", "en az bir tane var mı diye bak")
    return None


def _tek_cift(o: _Okur, m: re.Match[str]) -> bool | None:
    if o.cur is None or o.cur[1] != "sayi":
        return False
    cift = K("esit", K("kalan", o.cur[0], S(2)), S(0))
    o.ver(o.sec(cift, M("çift"), M("tek")), "metin", "çiftse “çift”, değilse “tek” de")
    return None


def _her(o: _Okur, m: re.Match[str]) -> None:
    o.her = True


def _hepsi(o: _Okur, m: re.Match[str]) -> None:
    o.hepsi = True


def _ninci(o: _Okur, m: re.Match[str]) -> None:
    """"3. eleman", "ikinci harf"."""
    d, t = o.topluluk()
    n = _SIRA[m.group(2)] if m.group(2) else int(m.group(1))
    if n < 1:
        raise Olmaz("sıra 1'den başlar")
    o.ver(K("indeks", d, S(n - 1)), {"sayilar": "sayi", "metinler": "metin", "harfler": "metin"}[t], f"{n}. olanı al")
    o.secili = True


def _bos_mu(o: _Okur, m: re.Match[str]) -> bool | None:
    if o.cur is None or o.cur[1] not in (*TOPLULUK, "metin"):
        return False
    o.ver(K("esit", K("uzunluk", o.cur[0]), S(0)), "mantik", "boş mu diye bak")
    return None


def _kuvvet(o: _Okur, m: re.Match[str]) -> None:
    n = m.group(1)
    if n:
        us = o.sayi_degeri(n)
        taban = o.tekil()[0]
    elif len(o.grup) == 2:
        taban, us = o.grup
    else:
        raise Olmaz("hangi sayının kaçıncı kuvvetini istediğini anlayamadım")
    o.parcalar["kuvvet"] = _us()
    o.ver(("parca", "kuvvet", taban, us), "sayi", f"{o.yaz(us)}. kuvvetini al")


def _dizili(o: _Okur) -> tuple[Dugum, str]:
    """Sırası önemli topluluk; metin metin olarak kalır."""
    if o.cur is not None and o.cur[1] == "metin" and not o.suzgec:
        return o.cur
    return o.topluluk()


def _parca_uygula(o: _Okur, p: Parca, d: Dugum, t: str, anlat: str) -> None:
    o.parcalar[p.ad] = p
    o.ver(("parca", p.ad, d), t, anlat)


def _seri(o: _Okur, m: re.Match[str]) -> None:
    yon = "ayni" if m.group("yon").startswith("ayni") else m.group("yon")
    d, t = _dizili(o)
    _parca_uygula(o, _en_uzun_seri(yon, t == "metin"), d, t,
                  f"art arda gelen en uzun {'aynı' if yon == 'ayni' else yon} bölümü bul")
    if m.group("uzunluk"):
        assert o.cur is not None
        o.ver(K("uzunluk", o.cur[0]), "sayi", "uzunluğunu say")


def _sayilarla(o: _Okur) -> Dugum:
    d, t = o.topluluk()
    if t != "sayilar":
        raise Olmaz("bu iş için sayılar gerekir")
    return d


def _birikimli_is(o: _Okur, m: re.Match[str]) -> None:
    _parca_uygula(o, _birikimli(), _sayilarla(o), "sayilar", "her elemana kadarki toplamı yaz")


def _ardisik_toplam(o: _Okur, m: re.Match[str]) -> None:
    _parca_uygula(o, _en_buyuk_ardisik(), _sayilarla(o), "sayi", "art arda gelen elemanların en büyük toplamını bul")


def _onceki(o: _Okur, m: re.Match[str]) -> None:
    yon = {"buyuk": "artan", "kucuk": "azalan", "farkli": "farkli"}[m.group(1)]
    d, t = o.topluluk()
    if t != "sayilar" and yon != "farkli":
        raise Olmaz("bu iş için sayılar gerekir")
    _parca_uygula(o, _oncekine_gore(yon), d, t, f"bir öncekinden {m.group(1).replace('u', 'ü')} olanları al"
                  if yon != "farkli" else "bir öncekinden farklı olanları al")


def _komsu_tekrar(o: _Okur, m: re.Match[str]) -> None:
    d, t = o.topluluk()
    _parca_uygula(o, _oncekine_gore("tekrarsiz"), d, t, "art arda gelen tekrarları bire indir")


def _fibonacci(o: _Okur, m: re.Match[str]) -> None:
    d = o.sayi_degeri(m.group(1)) if m.group(1) else o.tekil()[0]
    _parca_uygula(o, _fib(), d, "sayi", "Fibonacci dizisindeki yerini bul")


def _ortak(o: _Okur, m: re.Match[str]) -> None:
    if len(o.grup) != 2:
        raise Olmaz("ortak bölen için iki sayı gerekir")
    a, b = o.grup
    v = o.degisken()
    ebob = T("max", "liste", Y("suz", v, Y("ve", K("esit", K("kalan", a, v), S(0)), K("esit", K("kalan", b, v), S(0))),
                               Y("birden", K("topla", a, b))))
    if m.group(0).startswith(("ebob", "obeb", "en buyuk")):
        o.ver(ebob, "sayi", "ikisini de tam bölen en büyük sayıyı bul")
    else:
        o.ver(K("bol_tam", K("carp", a, b), ebob), "sayi", "çarpımlarını en büyük ortak bölene böl")


def _esit_mi(o: _Okur, m: re.Match[str]) -> bool | None:
    if len(o.grup) == 2:
        a, b = o.grup
    elif o.yigin and o.cur is not None and o.yigin[-1][1] == o.cur[1]:
        a, b = o.yigin.pop()[0], o.cur[0]
    else:
        return False
    o.ver(K("esit", a, b), "mantik", "aynı mı diye bak")
    return None


def _bosluk_sil(o: _Okur, m: re.Match[str]) -> None:
    if o.cur is None:
        o.cur = (o.girdi("metin"), "metin")
    if o.cur[1] not in ("metin", "harfler") or o.suzgec:
        raise Olmaz("boşluk yalnızca metinde olur")
    v = o.degisken()
    say = m.group(1).startswith("say")
    d = Y("suz", v, K("esit", v, M(" ")) if say else Y("degil", K("esit", v, M(" "))), o.cur[0])
    if say:
        o.ver(K("uzunluk", d), "sayi", "boşlukları say")
    else:
        o.ver(Y("bitistir", M(""), d), "metin", "boşlukları sil")


def _farkli(o: _Okur, m: re.Match[str]) -> None:
    _tekrarsiz(o, m)


def _son_n(o: _Okur, m: re.Match[str]) -> None:
    d, t = o.topluluk()
    n = o.sayi_degeri(m.group(1))
    o.ver(Y("ters", Y("ilk", Y("ters", d), n)), t, f"son {o.yaz(n)} tanesini al")
    o.secili = True


def _bas_harf(o: _Okur, m: re.Match[str]) -> None:
    d, t = o.cur or (o.girdi("metin"), "metin")
    if t != "metin":
        raise Olmaz("baş harf yalnızca metinde olur")
    o.ver(T("str.title" if "her" in m.group(0) or "kelime" in m.group(0) else "str.capitalize", "metin", d), "metin",
          "baş harfini büyüt")


def _kac_kez(o: _Okur, m: re.Match[str]) -> bool | None:
    """"listede verilen sayı kaç kez geçiyor"."""
    if not o.yigin or o.yigin[-1][1] not in TOPLULUK or o.cur is None:
        return False
    a, hedef, v = o.yigin.pop(), o.cur[0], o.degisken()
    o.ver(K("uzunluk", Y("suz", v, K("esit", v, hedef), a[0])), "sayi", "ona eşit olanları say")
    return None


def _soru_eki(o: _Okur, m: re.Match[str]) -> bool | None:
    return None if o.cur is not None and o.cur[1] == "mantik" else False


_FIIL = r"(?:y?[ae]n|y?[iu]p|[ae]?r|s[iu]n|)" + _SON
_ISLER: list[tuple[re.Pattern[str], Callable[[_Okur, re.Match[str]], bool | None]]] = [
    (_c(r"(?:en buyuk ortak bolen|en kucuk ortak kat|ebob|obeb|okek|ekok)" + _EK), _ortak),
    (_c(r"(?:art arda (?:gelen )?)?en uzun (?:ardisik )?(?P<yon>artan|azalan|ayni)(?: (?:sayi|eleman|harf|deger)\w*)? "
        r"(?:seri(?:si)?|ardisik (?:dizi|bolum)|ardisik alt dizi)(?P<uzunluk>(?:nin|sinin)? uzunlu[gk]\w*)?" + _EK), _seri),
    (_c(r"(?:birikimli|kumulatif|yuruyen) toplam" + _EK), _birikimli_is),
    (_c(r"(?:en buyuk ardisik (?:alt dizi |dizi )?toplam|ardisik (?:alt dizi|eleman|sayi)\w* en buyuk toplam)" + _EK),
     _ardisik_toplam),
    (_c(r"(?:bir )?onceki(?:nden|sinden| sayidan| elemandan| harften| kelimeden) (?:daha )?(buyuk|kucuk|farkli)"
        r"(?: olan)?" + _SON), _onceki),
    (_c(r"(?:art arda|yan yana|ardisik)(?: gelen)? (?:tekrar|ayni)\w*(?: (?:sayi|eleman|harf|deger)\w*)? "
        r"(?:sil|cikar|at|kaldir|temizle|bire indir|teke indir)" + _EK), _komsu_tekrar),
    (_c(r"(?:([a-np-z]|\d+)(?:\.|['’]?(?:nc)?[iu]?n?c?[iu]?) )?fibonacci (?:sayi|terim|dizi\w* eleman)" + _EK), _fibonacci),
    (_c(r"kac (?:kez|defa|kere) (?:gec\w+|bulun\w+|var)(?: oldug\w+)?" + _SON), _kac_kez),
    (_c(r"(?:" + _NN + r"['’]?(?:nc[iu]|\.)? )?(?:kuvvet|uss)\w+" + _SON + r"(?: al" + _EK + r")?"), _kuvvet),
    (_c(r"bosluk(?:lari|larini|lar)? ?(sil|at|kaldir|cikar|temizle|say)" + _EK), _bosluk_sil),
    (_c(r"(?:her kelimenin |kelimelerin )?(?:bas|ilk) harf(?:i|ini|lerini|leri) buyu[kt]" + _EK), _bas_harf),
    (_c(r"(?:(\d+)(?:\.|['’]?nc[iu])|(birinci|ikinci|ucuncu|dorduncu|besinci)) (?=sayi|eleman|harf|kelime|oge|deger)"),
     _ninci),
    (_c(r"son " + _NN + r" (?=sayi|eleman|harf|kelime)"), _son_n),
    (_c(r"(?:birbirine )?(?:esit|ayni)(?= (?:mi|olup|oldug))"), _esit_mi),
    (_c(r"bos(?= (?:mu|olup|oldug)|$)"), _bos_mu),
    (_c(r"(?:farkli|birbirinden farkli|ayri)(?= (?:sayi|eleman|harf|kelime|deger))"), _farkli),
    (_c(r"(?:tek mi,? cift mi|cift mi,? tek mi)" + _SON), _tek_cift),
    (_c(r"(?P<iki>iki )?(?:(?P<ad>[a-np-z]) )?(?:(?P<tur>sayi|kelime|metin) )?(?:liste(?!le)|dizi)" + _EK), _liste),
    (_c(r"(?:(?P<bas>\d+|bir|sifir|iki|[a-np-z])" + _DEN + r" (?:baslayip )?)?(?:(?P<son>\d+|on|yuz|[a-np-z])" + _E
        + r"|(?:verilen |girilen )?sayiya) kadar(?: olan| giden)?(?: (?:butun|tum))?" + _SON), _aralik),
    (_c(r"(?P<bas>\d+|bir|sifir|[a-np-z]) (?:ile|ve) (?P<son>\d+|[a-np-z]) arasi\w+" + _SON), _aralik),
    (_c(r"(?:buyukten kucuge|azalan)(?: dogru)?" + _SON + r"|(?:kucukten buyuge|artan|alfabetik)"
        r"(?: dogru| olarak)?" + _SON), _yon),
    (_c(r"(buyuk|kucuk) harf(?:e|lere|li|lerle)" + _SON + r"(?: (?:cevir|donustur|yap)" + _EK + r")?"), _harf_boyu),
    (_c(r"(?:tekrar eden|tekrarlanan|tekrarlayan|yinelenen)(?: (?:sayi|eleman|deger|kelime|oge)\w*|ler\w*)? "
        r"(?:sil|cikar|at|kaldir|temizle|ele)" + _EK + r"|(?:tekrarsiz|benzersiz)" + _EK), _tekrarsiz),
    (_c(r"(?P<sira>ikinci|ucuncu|dorduncu) en (?P<yon>buyu[kg]|kucu[kg])" + _EK), _en),
    (_c(r"en (?P<yon>buyu[kg]|kucu[kg]|uzun|kisa)" + _EK), _en),
    (_c(r"(?:daha )?(buyuk|kucuk) olan" + _EK), _buyugu),
    (_c(r"(ilk|son)(?: " + _NN + r"(?= (?:sayi|eleman|harf|kelime)))?" + _SON), _ilk_son),
    (_c(_NN + _E + r" bolum(?:unden|undeki) kalan" + _EK), _islem("kalan")),
    (_c(_NN + r" ile carp" + _FIIL), _islem("carp")),
    (_c(_NN + _E + r" bol" + _FIIL), _islem("bol")),
    (_c(_NN + r" (?:ile topla|ekle|artir)" + _FIIL), _islem("topla")),
    (_c(_NN + r" (?:cikar|azalt|eksilt)" + _FIIL), _islem("cikar")),
    (_c(_NN + r" kat(?:i|ini|inin|lari|larini|larinin)" + _SON), _islem("carp")),
    (_c(_NN + r" fazla(?:si|sini|sinin)" + _SON), _islem("topla")),
    (_c(_NN + r" eksi(?:gi|gini|ginin)" + _SON), _islem("cikar")),
    (_c(r"(\d+|iki|uc|dort|bes) (?:tane |farkli )?(?:sayi|deger)" + _TEK_EK), _kac_sayi),
    (_c(r"[a-np-z](?:['’]\w+)?(?:(?: ?, ?| ve | ile )[a-np-z](?:['’]\w+)?)+" + _SON), _adli_girdiler),
    (_c(r"kac(?: tane| adet)?" + _SON), _kac),
    (_c(r"(eleman|oge|kelime|sozcuk|harf|karakter) sayisi" + _EK), _kelime_sayisi),
    (_c(r"(?:uzunlug|sayisi(?:ni|nin)?" + _SON + r"|adedi)" + _EK), _uygula("sayi")),
    (_c(r"say" + _FIIL), _say),
    (_c(r"(?:tam ?)?sayilar" + _EK), _sayilar),
    (_c(_HARF + r" harf(?:i|ini|inin|lerini|lerinin|leri)" + _SON), _harf_degeri),
    (_c(r"([a-np-z]) (?:sayi|deger)" + _TEK_EK), _adli_girdi),
    (_c(r"(?:tam ?)?sayi" + _TEK_EK), _sayi_girdisi),
    (_c(r"(?:kelimeler|sozcukler)" + _EK), _kelimeler),
    (_c(r"(?:harfler|karakterler)" + _EK + r"|(?:harf|karakter)" + _TEK_EK), _harfler),
    (_c(r"(?:metin|metn|kelime|sozcu[kg]|cumle|yazi|string|dizge)" + _TEK_EK), _metin),
    (_c(r"(?:eleman|oge)" + _EK), _elemanlar),
    (_c(r"(?:basamak|rakam)lar" + _EK), _basamaklar),
    (_c(r"(?:tam )?bolenler" + _EK), _bolenler),
    (_c(r"toplam(?:i|in|ini|inin|)" + _SON + r"|topla" + _FIIL), _uygula("toplam")),
    (_c(r"carpim(?:i|in|ini|inin|)" + _SON + r"|carp" + _FIIL), _uygula("carpim")),
    (_c(r"ortalama" + _EK), _uygula("ortalama")),
    (_c(r"fark(?:i|in|ini|inin)" + _SON), _uygula("fark")),
    (_c(r"bolum(?:u|unu|unun)" + _SON + r"|(?:birbirine )?bol" + _FIIL), _uygula("bolum")),
    (_c(r"(?:birbirinden )?cikar" + _FIIL), _cikar),
    (_c(r"(?:sil|at|kaldir|ele)" + _FIIL), _sil),
    (_c(r"kare(?:si|sini|sinin|leri|lerini|lerinin)" + _SON), _ussu(2)),
    (_c(r"kup(?:u|unu|unun|leri|lerini|lerinin)" + _SON), _ussu(3)),
    (_c(r"yari(?:si|sini|sinin|lari|larini)" + _SON), _yarisi),
    (_c(r"mutlak deger" + _EK), _mutlak),
    (_c(r"faktoriyel" + _EK), _faktoriyel),
    (_c(r"sirali(?= (?:olup|mi|oldug))"), _sirali),
    (_c(r"sirala" + _FIIL), _sirala),
    (_c(r"ters (?:cevir|yaz)" + _EK + r"|tersten (?:yaz|goster|oku)" + _EK + r"|ters(?:i|ini|inin)" + _SON), _ters),
    (_c(r"birlestir" + _EK), _birlestir),
    (_c(r"(?:var|bulunup|gecip) ?(?:mi|olup olmadig\w+|bulunmadig\w+|gecmedig\w+)" + _SON), _var_mi),
    (_c(r"her(?: bir)?" + _SON), _her),
    (_c(r"hep(?:si|sinin)" + _SON), _hepsi),
    (_c(r"(?:mi|mu|midir|mudur)" + _SON), _soru_eki),
    (_c(r"([a-np-z])(?:['’]\w+)?" + _SON), _adli_girdi),
]


# ---------------------------------------------------------------- koşullu cümle ("… ise …, değilse …")

_ISE = _c(r"(?<=\w)y?s[ae](?=\s|$)|\bise\b")
_DEGILSE = _c(r"(?:degilse|yoksa|aksi halde|aksi takdirde|hicbiri degilse|diger durumda)\b")


def _parcala(f: str) -> list[tuple[int, int]]:
    """Virgül ve noktalı virgülle ayrılmış kısımlar (tırnak içindekiler sayılmaz)."""
    out, bas, tirnak = [], 0, ""
    for i, c in enumerate(f):
        if tirnak:
            tirnak = "" if c == tirnak else tirnak
        elif c in "\"“":
            tirnak = "”" if c == "“" else c
        elif c in ",;":
            out.append((bas, i))
            bas = i + 1
    return [*out, (bas, len(f))]


def _ise_yeri(s: str) -> tuple[int, int] | None:
    for m in _ISE.finditer(s):
        soz = re.findall(r"\w+$", s[:m.end()])
        if soz and soz[0] in ("kisa", "degilse", "yoksa"):
            continue
        return m.span()
    return None


def _kosullu_mu(f: str) -> bool:
    return any(_ise_yeri(f[a:b]) is not None for a, b in _parcala(f))


def _alt(o: _Okur, bas: int, son: int) -> _Okur:
    """Aynı girdileri paylaşan, cümlenin yalnızca bir kısmını okuyan okuyucu."""
    a = _Okur(" ", o.ogretilen)
    a.f, a.asil = o.f[bas:son], o.asil[bas:son]
    a.girdiler, a.parcalar, a.sabitler, a._v = o.girdiler, o.parcalar, o.sabitler, o._v
    return a


_FORMUL = _c(r"[\d\sa-z.+\-*/%()<>=!^×÷]+")


def formul(o: _Okur, f: str) -> tuple[Dugum, str] | None:
    """"a * b / 2", "a % 4 == 0 ve a % 100 != 0": işaretle yazılmış iş. Formül değilse None."""
    s = f.strip()
    if not _FORMUL.fullmatch(s) or not re.search(r"[+\-*/%<>=×÷^]", s):
        return None
    s = re.sub(r"\bve\b", " and ", re.sub(r"\bveya\b", " or ", re.sub(r"\bdegil\b", " not ", s)))
    s = re.sub(r"(?<![=<>!])=(?!=)", "==", s.replace("×", "*").replace("÷", "/").replace("^", "**"))
    try:
        agac = ast.parse(s.strip(), mode="eval").body
        return _formul_dugumu(o, agac)
    except (SyntaxError, KeyError, ValueError, TypeError):
        return None


def _formul_dugumu(o: _Okur, n: ast.AST) -> tuple[Dugum, str]:
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
        o.sabitler.append(n.value)
        return S(n.value), "sayi"
    if isinstance(n, ast.Name):
        if o.girdiler.get(n.id, "sayi") != "sayi" or len(n.id) != 1:
            raise ValueError(n.id)
        return o.girdi("sayi", n.id), "sayi"
    if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
        return K("cikar", S(0), _formul_dugumu(o, n.operand)[0]), "sayi"
    if isinstance(n, ast.BinOp):
        (a, ta), (b, tb) = _formul_dugumu(o, n.left), _formul_dugumu(o, n.right)
        if (ta, tb) != ("sayi", "sayi"):
            raise TypeError("sayı gerekir")
        if isinstance(n.op, ast.Pow):
            o.parcalar["kuvvet"] = _us()
            return ("parca", "kuvvet", a, b), "sayi"
        ker = {ast.Add: "topla", ast.Sub: "cikar", ast.Mult: "carp", ast.Div: "bol", ast.Mod: "kalan",
               ast.FloorDiv: "bol_tam"}
        return K(ker[type(n.op)], a, b), "sayi"
    if isinstance(n, ast.BoolOp):
        ds = [_formul_dugumu(o, x) for x in n.values]
        if any(t != "mantik" for _, t in ds):
            raise TypeError("koşul gerekir")
        d = ds[0][0]
        for x, _ in ds[1:]:
            d = Y("ve" if isinstance(n.op, ast.And) else "veya", d, x)
        return d, "mantik"
    if isinstance(n, ast.Compare):
        parcalar, sol = [], _formul_dugumu(o, n.left)[0]
        for islem, sag_ in zip(n.ops, n.comparators, strict=True):
            sag = _formul_dugumu(o, sag_)[0]
            parcalar.append({ast.Lt: K("kucuk", sol, sag), ast.Gt: K("kucuk", sag, sol), ast.Eq: K("esit", sol, sag),
                             ast.LtE: Y("degil", K("kucuk", sag, sol)), ast.GtE: Y("degil", K("kucuk", sol, sag)),
                             ast.NotEq: Y("degil", K("esit", sol, sag))}[type(islem)])
            sol = sag
        d = parcalar[0]
        for x in parcalar[1:]:
            d = Y("ve", d, x)
        return d, "mantik"
    raise ValueError("formülde tanımadığım bir şey var")


def _deger_oku(o: _Okur, bas: int, son: int, konu: tuple[Dugum, str] | None) -> tuple[Dugum, str, str]:
    """Koşulun sonucu: sayı, tırnaklı metin, doğru/yanlış, "kendisi" ya da bir iş ("a ile b'nin toplamı")."""
    f, asil = o.f[bas:son], o.asil[bas:son]
    m = re.match(r"\s*(\"[^\"]*\"|“[^”]*”|'[^']*')", f)
    if m and all(_BOS.match(w) for w in f[m.end():].split()):
        s = _tirnaksiz(asil[m.start(1):m.end(1)])
        return M(s), "metin", f"“{s}”"
    sade = " ".join(w for w in f.split() if not _BOS.fullmatch(w) or w.startswith("kendisi"))
    if (n := _sayi(sade)) is not None and sade not in _SAYI_SOZ:
        return S(n), "sayi", sade
    if (fo := formul(o, f)) is not None:
        return *fo, f.strip()
    if sade in ("dogru", "yanlis", "true", "false"):
        d = sade in ("dogru", "true")
        return K("esit", S(0), S(0 if d else 1)), "mantik", "doğru" if d else "yanlış"
    if konu is not None and re.fullmatch(r"(?:sayi\w* )?(?:kendisi\w*)|sayiyi", sade):
        return konu[0], konu[1], "kendisi"
    a = _alt(o, bas, son)
    try:
        a.oku()
        if not a.bilinmeyen and a.is_sayisi:
            dugum, t = a.bitir()
            o._v = a._v
            return dugum, t, ", ".join(a.adimlar)
    except Olmaz:
        pass
    sozler = [w for w in re.finditer(r"[^\s.]+", f) if not _BOS.fullmatch(w.group(0))]
    if len(sozler) == 1 and sozler[0].group(0).isalpha():
        s = asil[sozler[0].start():sozler[0].end()]
        return M(s), "metin", f"“{s}”"
    if o.duz_metin and not a.is_sayisi and len(f.split()) <= 4 and re.fullmatch(r"[^\W\d]+:?( [^\W\d]+)*", f.strip()):
        return M(asil.strip()), "metin", f"“{asil.strip()}”"
    o.bilinmeyen += a.bilinmeyen
    raise Olmaz(f"“{asil.strip()}” sonucunu anlayamadım")


def _kosul_kismi(o: _Okur, bas: int, son: int,
                 konu: tuple[Dugum, str] | None) -> tuple[Dugum, str, tuple[Dugum, str] | None]:
    """"sayı çift", "3'e ve 5'e bölünüyor", "işlem +" → (koşul düğümü, anlatım, sözü edilen değer)."""
    hata = Olmaz(f"“{o.asil[bas:son].strip()}” koşulunu anlayamadım")
    m = re.match(r"\s*(?:eger )?(?:islem|isaret)\w* [\"“']?([^\w\s\"”']{1,2}|\w+)[\"”']?\s*$", o.f[bas:son])
    if m and "isaret" in o.girdiler.values():
        ad = next(a for a, t in o.girdiler.items() if t == "isaret")
        deger = o.asil[bas + m.start(1):bas + m.end(1)]
        o.sabitler.append(deger)
        return K("esit", AD(ad), M(deger)), f"{ad} “{deger}”", konu
    if (fo := formul(o, o.f[bas:son])) is not None:
        if fo[1] != "mantik":
            raise hata
        return fo[0], o.f[bas:son].strip(), konu
    a = _alt(o, bas, son)
    a.cur = konu
    while a.i < len(a.f):
        b = re.match(r"[\s.]+", a.f[a.i:])
        if b:
            a.i += b.end()
            continue
        k = a.kosul_oku(a.f[a.i:])
        z = re.match(r"(sifir|-?\d+)(?=\s*$)", a.f[a.i:]) if k is None else None
        if z is not None:
            n = _sayi(z.group(1)) or 0
            o.sabitler.append(n)
            k = (lambda v, n=n: K("esit", v, S(n))), str(n), "sayi", z.end()
        if k is None:
            if a.adim_at():
                continue
            w = re.match(r"\S+", a.f[a.i:])
            assert w is not None
            o.bilinmeyen.append(a.asil[a.i:a.i + w.end()])
            raise hata
        if a.cur is None:
            t = "metin" if k[2] == "metin" else "sayi"
            a.cur = (o.girdi(t), t)
        if (a.cur[1] == "metin") != (k[2] == "metin") or a.cur[1] in TOPLULUK:
            raise Olmaz(f"“{k[1]}” buna uygulanmaz")
        d, anlat = k[0](a.cur[0]), k[1]
        a.i += k[3]
        o._v = a._v
        kalan = a.f[a.i:].lstrip()
        bag = re.match(r"(ve|veya|ya da) ", kalan)
        if bag:
            d2, anlat2, _ = _kosul_kismi(o, son - len(kalan) + bag.end(), son, a.cur)
            soz = "ve" if bag.group(1) == "ve" else "veya"
            return Y(soz, d, d2), f"{anlat} {soz} {anlat2}", a.cur
        if kalan and not _BOS.fullmatch(kalan.strip()):
            raise hata
        return d, anlat, a.cur
    raise hata


def _kosullu(o: _Okur) -> tuple[list[Any], str]:
    """Her "koşul ise sonuç" bir "eğer" satırı olur; sıra cümledeki sıradır."""
    e = _eylemler()
    govde: list[Any] = []
    konu: tuple[Dugum, str] | None = None
    donus = ""
    bitti = False
    for bas, son in _parcala(o.f):
        ham = o.f[bas:son]
        if not ham.strip():
            continue
        bosluk = len(ham) - len(ham.lstrip())
        dg = _DEGILSE.match(ham.lstrip())
        yer = None if dg else _ise_yeri(ham)
        if bitti:
            raise Olmaz("“değilse” sözünden sonra gelen kısmı anlayamadım")
        if dg:
            d, t, anlat = _deger_oku(o, bas + bosluk + dg.end(), son, konu)
            govde.append([e["dondur"], d])
            o.adim(f"hiçbiri değilse {anlat}")
            bitti = True
        elif yer is not None:
            k, kanlat, konu = _kosul_kismi(o, bas, bas + yer[0], konu)
            d, t, anlat = _deger_oku(o, bas + yer[1], son, konu)
            govde.append([e["eger"], k, [[e["dondur"], d]]])
            o.adim(f"{kanlat} ise {anlat}")
        else:
            a = _alt(o, bas, son)
            a.oku()
            if a.bilinmeyen or a.is_sayisi:
                o.bilinmeyen += a.bilinmeyen
                raise Olmaz(f"“{o.asil[bas:son].strip()}” kısmını koşullara bağlayamadım")
            konu = a.cur or konu
            continue
        donus = t if donus in ("", t) else "karisik"
    sonuclar = [g[1] if len(g) == 2 else g[2][0][1] for g in govde]
    if bitti and len(sonuclar) > 1 and all(s == sonuclar[0] for s in sonuclar):  # koşulun bir etkisi yok
        return [[e["dondur"], sonuclar[0]]], donus
    if not govde:
        raise Olmaz("koşulu anlayamadım")
    if not bitti and len(govde) == 1 and donus == "mantik":  # "çiftse doğru döndür": değilse yanlış
        yanlis = K("esit", S(0), S(1))
        govde.append([e["dondur"], yanlis if govde[0][2][0][1] != yanlis else K("esit", S(0), S(0))])
        o.adim("değilse tersi")
        bitti = True
    if not bitti and len(govde) < 2:
        raise Olmaz("koşul tutmazsa ne olacağını söylemedin; “… değilse …” diye ekler misin?")
    if donus == "mantik" and bitti and len(govde) == 2:  # "… ise doğru, değilse yanlış": koşulun kendisi
        dogru = K("esit", S(0), S(0))
        yanlis = K("esit", S(0), S(1))
        k, a, b = govde[0][1], govde[0][2][0][1], govde[1][1]
        if (a, b) == (dogru, yanlis):
            govde = [[e["dondur"], k]]
        elif (a, b) == (yanlis, dogru):
            govde = [[e["dondur"], Y("degil", k)]]
    return govde, donus


# ---------------------------------------------------------------- dışarıya açılanlar

_ORNEK_SAYI = (6, 7, 10, 1, 0, 3, -4, 12)
_ORNEK: dict[str, tuple[Any, ...]] = {
    "sayilar": ([1, 2, 4, 7], [8, 3, 3, -5, 10], [6], [12, 5, 9, 2, 15], []),
    "metin": ("merhaba", "aabbbc", "kazak", "Bugün hava güzel", "a"),
    "metinler": (["elma", "kiraz", "nar"], ["bir", "iki", "üç", "dört"], ["kalem"]),
    "isaret": ("+", "-"),
}


def _girdi_ornekleri(p: Program) -> list[tuple[Any, ...]]:
    """Denenecek girdiler: cümledeki sayıların çevresi ("5'ten büyük" → 4, 5, 6) ve çarpımları da denenir; "4'e
    bölünür ama 100'e bölünmez" gibi bir tarifte unutulmuş bir durum en çok 4 × 100'de görünür."""
    sabit = [int(n) for n in dict.fromkeys(p.sabitler) if isinstance(n, (int, float)) and abs(n) < 10**6]
    carpim = [a * b for i, a in enumerate(sabit) for b in sabit[i + 1:] if 1 < a * b < 10**4]
    ek = [*sabit, *carpim, *(n + k for n in sabit for k in (1, -1))]
    sayilar = list(dict.fromkeys([*ek, *_ORNEK_SAYI]))
    isaretler = [s for s in p.sabitler if isinstance(s, str)] or list(_ORNEK["isaret"])
    listeler = ([[*ek[:3], *[n * 2 for n in ek[:2]], 2]] if ek else []) + list(_ORNEK["sayilar"])
    out: list[tuple[Any, ...]] = []
    for i in range(12):
        x: list[Any] = []
        for j, t in enumerate(p.turler):
            d: Any = {"sayi": sayilar, "isaret": isaretler, "sayilar": listeler}.get(t) or list(_ORNEK[t])
            x.append(d[(i + (3 if t == "sayi" else 1) * j) % len(d)])
        if repr(x) not in {repr(list(y)) for y in out}:
            out.append(tuple(x))
    return out


def calistir(p: Program, x: tuple[Any, ...]) -> tuple[bool, Any]:
    """Programı kafada çalıştırır: (oldu mu, değer)."""
    from dal.kod.istek import _python
    from dal.kod.kesif import yorumla

    if len(x) != len(p.parametreler):
        return False, None
    _, d, h = yorumla(p.govde, _python()[1], dict(zip(p.parametreler, x, strict=True)), p.parcalar)
    return (False, None) if h or d is None else (True, json.loads(d))


def _adlar(x: Any) -> set[str]:
    if not isinstance(x, (tuple, list)):
        return set()
    if len(x) == 2 and x[0] == "ad" and isinstance(x[1], str):
        return {x[1]}
    return {a for y in x for a in _adlar(y)}


def _tamamla(o: _Okur, govde: list[Any], donus: str) -> CumleSonucu:
    """Programı gerçek Python'da dener; kafadaki sonuçla aynı değilse vermez."""
    from dal.kod.istek import _python
    from dal.kod.kum_havuzu import calistir_toplu
    from dal.kod.olcum import _ayni

    if not o.girdiler:
        raise Olmaz("programın girdisini cümlede bulamadım")
    bos = [a for a in o.girdiler if a not in _adlar(govde)]
    if bos:
        raise Olmaz(f"{', '.join(bos)} girdisini ne yapacağımı anlayamadım")
    if len(govde) == 1 and govde[0][1][0] == "ad":
        raise Olmaz("girdiyi olduğu gibi vermekten başka bir iş bulamadım")
    p = Program(govde, tuple(o.girdiler), tuple(o.girdiler.values()), donus, dict(o.parcalar), list(o.adimlar),
                list(o.sabitler))
    dil, _ = _python()
    denemeler = [(x, v) for x in _girdi_ornekleri(p) for tamam, v in [calistir(p, x)] if tamam]
    if not denemeler:
        raise Olmaz("yazdığım program hiçbir denememde çalışmadı")
    gozlem = calistir_toplu([dil.yaz(p.govde, p.parametreler, x, p.parcalar) for x, _ in denemeler])
    if not all(g.hata is None and g.deger is not None and _ayni(json.loads(g.deger), v)
               for g, (_, v) in zip(gozlem, denemeler, strict=True)):
        raise Olmaz("yazdığım program gerçek Python'da beklediğim sonucu vermedi")
    return CumleSonucu(p, dil.yaz(p.govde, p.parametreler, parcalar=p.parcalar), adim=o.is_sayisi,
                       denemeler=_secme(denemeler))


def _secme(d: list[tuple[tuple[Any, ...], Any]], n: int = 5) -> list[tuple[tuple[Any, ...], Any]]:
    """Gösterilecek denemeler: önce birbirinden farklı sonuçlar."""
    out: list[tuple[tuple[Any, ...], Any]] = []
    for x, y in d:
        if repr(y) not in {repr(b) for _, b in out}:
            out.append((x, y))
    return [*out, *(o for o in d if o not in out)][:n]


def _kur(o: _Okur) -> CumleSonucu:
    try:
        fo = formul(o, o.f)
        if fo is not None:
            o.adim(o.f.strip())
            govde, donus = [[_eylemler()["dondur"], fo[0]]], fo[1]
        elif _kosullu_mu(o.f):
            govde, donus = _kosullu(o)
        else:
            o.oku()
            if o.bilinmeyen:
                return CumleSonucu(bilinmeyen=o.bilinmeyen, adim=o.is_sayisi)
            d, donus = o.bitir()
            if not o.is_sayisi:
                return CumleSonucu(neden="ne yapılacağını cümlede bulamadım")
            govde = [[_eylemler()["dondur"], d]]
        return _tamamla(o, govde, donus)
    except Olmaz as h:
        return CumleSonucu(bilinmeyen=o.bilinmeyen, neden=str(h), adim=o.is_sayisi)


def cumleden(metin: str, programlar: Iterable[Parca] = ()) -> CumleSonucu:
    """Cümleden program. ``program`` boşsa ``bilinmeyen`` ya da ``neden`` niye yazamadığımı söyler."""
    return _kur(_Okur(metin, programlar))


_TARIF_TUR = {"sayi": "sayi", "isaret": "isaret", "islem": "isaret", "metin": "metin", "kelime": "metin",
              "liste": "sayilar"}


def tariften(tarif: dict[str, Any], programlar: Iterable[Parca] = ()) -> CumleSonucu:
    """Bir kavramın tarifinden program: ``{"girdiler": {"a": "sayı"}, "kurallar": [["koşul", "sonuç"]]}``.
    Tarifi kimin yazdığı önemli değil; programı tarifin cümlelerinden Arboris kurar."""
    ham, kurallar = tarif.get("girdiler"), tarif.get("kurallar")
    if not isinstance(ham, dict) or not isinstance(kurallar, list) or not kurallar:
        return CumleSonucu(neden="tarif beklediğim biçimde değil")
    girdiler = {str(a): _TARIF_TUR.get(fold(tr_lower(str(t))), "") for a, t in ham.items()}
    if not girdiler or not all(girdiler.values()) or not all(re.fullmatch(r"[a-np-z]|islem", a) for a in girdiler):
        return CumleSonucu(neden="tarifin girdilerini anlayamadım")
    satirlar = []
    for kural in kurallar:
        if not isinstance(kural, (list, tuple)) or len(kural) != 2:
            return CumleSonucu(neden="tarif beklediğim biçimde değil")
        k, s = (str(x).strip().rstrip(",;.") for x in kural)
        if "," in k + s or ";" in k + s:
            return CumleSonucu(neden="tarifin bir satırı fazla karışık")
        if fold(tr_lower(k)) in ("", "degilse", "her zaman", "yoksa"):
            satirlar.append(s if len(kurallar) == 1 else f"değilse {s}")
        else:
            satirlar.append(f"{k} ise {s}")
    o = _Okur(", ".join(satirlar), programlar)
    o.girdiler, o.duz_metin = girdiler, True
    return _kur(o)
