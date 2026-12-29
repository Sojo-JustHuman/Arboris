"""Bilinmeyen fonksiyonu gözleyerek öğrenme: çalıştırır, girdisine ne yaptığına bakar, ne olduğunu çıkarır.

Fonksiyonun kodu hiç okunmaz; yalnızca çağrılır. Dört adım:

1. **Ne kabul ettiğini dener.** Sayı, sayı listesi, metin ve metin listesi verir; hata vermeyen türleri seçer.
2. **İzler.** ``gozle`` her girdide yapılan işlemleri ve değerlerin nereden geldiğini verir (Arboris'in
   dilindeki ``dokunuş`` komutunun izleyicisi, ``dal.arb``). Karşılaştırmada gördüğü sabitlerin çevresini ayrıca dener.
3. **Genelleştirir.** İzleri karar ağacına, sayı listelerinde ayrıca "bir eleman eklenince ne değişti"
   sorusuyla döngüye çevirir. İz yetmezse girdi ve çıktılardan çözücüyle arar.
4. **Sınar.** Bulduğu programı yeni girdilerde fonksiyonla karşılaştırır. Tutmayan program söylenmez;
   hiçbiri tutmazsa sonuç "anlayamadım"dır.

Bulunan program kanıt değil, denenen girdilerde tutan en iyi açıklamadır; hiç görülmeyen kol
olabilir (``gorulmeyen_kol``).

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: arb.dokunus, core.birikim, core.store, kod.acikla, kod.aktar, kod.amac,
        kod.amac_ogren, kod.cozucu, kod.diller, kod.gorev, kod.kesif, kod.taslar
    Kullananlar: kod.__main__, kod.aktar
"""

from __future__ import annotations

import copy
import itertools
import math
import random
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

Girdi = tuple[Any, ...]
Ifade = tuple[Any, ...]
Izleyici = Callable[..., dict[str, Any]]  # gozle(f, girdiler, ic) → dokunuş kaydı
Arayici = Callable[[tuple[str, ...], list[tuple[Girdi, Any]], tuple[Any, ...]], str | None]

#: "sayı" ondalıklı da olur; ondalıklıyı kabul etmeyen fonksiyona yalnız "tam sayı" verilir
TURLER = ("sayı", "tam sayı", "sayılar", "tam sayılar", "metin", "metinler")
TEK_SAYI = ("sayı", "tam sayı")
SAYI_LISTESI = ("sayılar", "tam sayılar")
KARSILASTIRMA = {"<", ">", "<=", ">=", "==", "!="}
TEKLI = {"eksi": "-({})", "bit tersi": "~({})", "mutlak": "abs({})"}
ISLEM_ADI = {"al": "eleman alma", "dilim": "bir parçasını alma", "içinde": "içinde arama", "birleş": "yan yana yazma",
             "birleştir": "listeleri birleştirme", "bool": "boş mu diye bakma"}
BIRIKEN, ONCEKI, SIRA, BOY = ("biriken",), ("önceki",), ("sıra",), ("boy",)
DENEME = 40  # bulunan programın karşılaştırıldığı yeni girdi
EN_COK_KOL = 6  # iç içe koşul
EN_COK_ADAY = 12  # bir girdiyi açıklayabilecek ifade
EN_COK_DOKUNUS = 400  # daha uzun iz okunmaz
EN_UZUN = 5  # izlenen en uzun liste


@dataclass
class Ogrenilen:
    anlasildi: bool
    turler: tuple[str, ...] = ()
    kod: str = ""
    #: "izleyerek" (yapılan işlemlerden) ya da "deneyerek" (girdi ve çıktıdan aranarak)
    nasil: str = ""
    denenen: int = 0  # programın fonksiyonla karşılaştırılıp tuttuğu yeni girdi
    gorulmeyen_kol: bool = False
    islemler: list[str] = field(default_factory=list)

    @property
    def aciklama(self) -> str:
        if not self.turler:
            return "Anlayamadım: denediğim girdi türlerinin hiçbirini kabul etmedi."
        s = [f"Kabul ettiği girdi: {', '.join(self.turler)}."]
        s.append("Girdisine yaptığı işlemler: " + (", ".join(ISLEM_ADI.get(x, x) for x in self.islemler) if self.islemler else "görünmüyor") + ".")
        if not self.anlasildi:
            return "\n".join([*s, "Ne yaptığını anlayamadım; bulduğum hiçbir program bütün denemelerde tutmadı."])
        s += [f"Anladığım ({self.nasil}):", self.kod.rstrip(),
              f"Daha önce kullanmadığım {self.denenen} girdide aynı sonucu verdi. Bu kanıt değil, denemedir."]
        if self.gorulmeyen_kol:
            s.append("Baktığı bir koşul denemelerde hep aynı cevabı verdi; öbür durumda ne yaptığını görmedim.")
        return "\n".join(s)


# --- girdiler ---

def girdi_uret(tur: str, r: random.Random, yakin: Sequence[Any] = (), boy: int | None = None) -> Any:
    if tur == "sayı" and r.random() < 0.4:
        return girdi_uret("tam sayı", r, yakin) + r.choice((0.5, 0.25, -0.3))
    if tur in TEK_SAYI:
        sayilar = [x for x in yakin if isinstance(x, (int, float)) and not isinstance(x, bool) and abs(x) < 10**6]
        if sayilar and r.random() < 0.6:
            return math.floor(r.choice(sayilar)) + r.randint(-1, 1)
        return r.randint(-9, 9) if r.random() < 0.7 else r.randint(-40, 120)
    if tur == "metin":
        metinler = [x for x in yakin if isinstance(x, str) and 0 < len(x) < 20]
        if metinler and boy is None and r.random() < 0.6:  # kodun baktığı metnin kendisi, önü, arkası, ortası
            m, a, b = r.choice(metinler), girdi_uret("metin", r), girdi_uret("metin", r)
            return r.choice((m, m + a, a + m, a + m + b, a + m + b + m))
        return "".join(r.choice("abcABC xyz019_-.") for _ in range(r.randint(0, 8) if boy is None else boy))
    n = r.randint(0, EN_UZUN + 1) if boy is None else boy
    return [girdi_uret({"sayılar": "sayı", "tam sayılar": "tam sayı"}.get(tur, "metin"), r, yakin) for _ in range(n)]


def _girdiler(turler: tuple[str, ...], r: random.Random, n: int, yakin: Sequence[Any] = ()) -> list[Girdi]:
    return [tuple(girdi_uret(t, r, yakin) for t in turler) for _ in range(n)]


def ayni(a: Any, b: Any) -> bool:
    if isinstance(a, bool) or isinstance(b, bool):
        return type(a) is type(b) and a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return a == b or math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-12)
    if type(a) is not type(b):
        return False
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(map(ayni, a, b))
    return bool(a == b)


def dene(f: Callable[..., Any], g: Girdi) -> tuple[bool, Any]:
    """(hata vermedi mi, sonuç). Fonksiyon girdiyi değiştirirse bizimki bozulmaz."""
    try:
        return True, f(*copy.deepcopy(g))
    except Exception:
        return False, None


def turleri_bul(f: Callable[..., Any], n: int, r: random.Random) -> tuple[str, ...]:
    """En az hata veren tür dizilimi; yakın olanlarda sayı önce gelir. Hiçbiri çalışmazsa boş."""
    oranlar = {}
    for turler in itertools.product(TURLER, repeat=n):
        sonuclar = [dene(f, g) for g in _girdiler(turler, r, 20)]
        oranlar[turler] = sum(tamam and s is not None for tamam, s in sonuclar) / len(sonuclar)
    en_iyi = max(oranlar.values())
    # Arada bir sıfıra bölme gibi bir hata, sayıyı elemeye yetmesin.
    return next(t for t, o in oranlar.items() if o >= en_iyi - 0.15) if en_iyi >= 0.3 else ()


# --- izden ifadeye ---

@dataclass
class Iz:
    girdi: Girdi
    sonuc: Ifade
    kosullar: list[tuple[Ifade, bool]]


def _iz(kayit: dict[str, Any], ic: bool = False, tek_tek: bool = False) -> Iz:
    """Dokunuş kaydını ifadeye çevirir: ("g", i), ("e", i, j), ("s", değer), (işleç, sol, sağ),
    ("çağrı", ad, girdiler...). ``ic``: listenin elemanı e yerine ("al", liste, sıra) olur
    (``tek_tek`` ise olmaz: döngü çıkarımı elemanın yerini ister)."""
    ara: dict[int, Ifade] = {}
    kosullar: list[tuple[Ifade, bool]] = []
    degerler: list[tuple[Any, Ifade]] = []

    def ifade(deger: Any, yer: Any) -> Ifade:
        if isinstance(yer, list):
            return ("demet" if isinstance(deger, tuple) else "liste", *map(ifade, deger, yer))
        if yer is None:
            return ("s", deger)
        if yer[0] == "dokunuş":
            return ara[yer[1]]
        if yer[0] == "parça":
            return ("al", ara[yer[1]], ("s", yer[2]))
        if yer[0] == "eleman" and ic and not tek_tek:
            return ("al", ("g", yer[1]), ("s", yer[2]))
        return ("g", yer[1]) if yer[0] == "girdi" else ("e", yer[1], yer[2])

    for k, n in enumerate(kayit["dokunuslar"]):
        if "sonuc" not in n:
            continue
        if n["islem"] == "çağrı":
            alt = tuple(map(ifade, n["girdiler"], n["yerler"]))
            e = (n["ad"], *alt) if n["ad"] in ("al", "dilim") else ("çağrı", n["ad"], *alt)
            ara[k] = e
            degerler.append((n["sonuc"], e))
            if isinstance(n["sonuc"], bool):
                kosullar.append((e, n["sonuc"]))
            continue
        sol = ifade(n["sol"], n["sol_yer"])
        if "sag" not in n:
            ara[k] = (n["islem"], sol)
        else:
            e = (n["islem"], sol, ifade(n["sag"], n["sag_yer"]))
            if n["islem"] in KARSILASTIRMA:
                kosullar.append((e, bool(n["sonuc"])))
            else:
                ara[k] = e
                degerler.append((n["sonuc"], e))
    sonuc = ifade(kayit["sonuc"], kayit["sonuc_yer"])
    if ic:
        for i, x in enumerate(kayit["girdiler"]):
            degerler.append((x, ("g", i)))
            if tek_tek and isinstance(x, (str, list)):
                degerler += [(y, ("e", i, j)) for j, y in enumerate(x)]
        sonuc = _degistir(sonuc, lambda x: _birlestir(x[1], degerler) if x[0] == "s" else None)
    return Iz(tuple(kayit["girdiler"]), sonuc, kosullar)


def _birlestir(metin: Any, degerler: list[tuple[Any, Ifade]]) -> Ifade | None:
    """İzi kaybolan metni (f"...", join) tanıdığı değerlerin yan yana gelmesi olarak okur."""
    if not isinstance(metin, str):
        return None
    adaylar = [(x if isinstance(x, str) else str(x), e if isinstance(x, str) else ("çağrı", "str", e))
               for x, e in reversed(degerler) if type(x) in (str, int, float, list)]
    adaylar = sorted((a for a in adaylar if a[0]), key=lambda a: -len(a[0]))
    parcalar: list[Ifade] = []
    duz = ""
    i = 0
    while i < len(metin):
        for yazi, e in adaylar:
            if metin.startswith(yazi, i):
                parcalar += [("s", duz)] * bool(duz) + [e]
                duz, i = "", i + len(yazi)
                break
        else:
            duz, i = duz + metin[i], i + 1
    if not parcalar:
        return None
    parcalar += [("s", duz)] * bool(duz)
    return parcalar[0] if len(parcalar) == 1 else ("birleş", *parcalar)


def _parcalar(e: Any) -> Iterator[Ifade]:
    if isinstance(e, tuple) and e:
        yield e
        if e[0] != "s":
            for x in e[1:]:
                yield from _parcalar(x)


def _degistir(e: Any, yerine: Callable[[Ifade], Ifade | None]) -> Any:
    y = yerine(e)
    if y is not None:
        return y
    if e[0] in ("s", "g", "e"):
        return e
    return (e[0], *(_degistir(x, yerine) if isinstance(x, tuple) else x for x in e[1:]))


def _var(e: Ifade, *adlar: str) -> bool:
    return any(p[0] in adlar for p in _parcalar(e))


# --- karar ağacı ---
# Ağaç: ("yaprak", x) ya da ("eğer", koşul, doğruysa, yanlışsa); hiç girilmeyen kol None.

def _anahtar(e: Any) -> str:
    return repr(e)  # 1, 1.0 ve True birbirine karışmasın


def _agac(satirlar: list[tuple[list[tuple[Ifade, bool]], tuple[Any, ...]]], derinlik: int = 0) -> Any:
    """Satır: (koşullar ve cevapları, bu girdiyi açıklayan ifadeler). Koşulları çalıştıkları sırada
    izleyerek, her yaprakta bütün satırları açıklayan bir ifade kalana kadar böler. Kalmazsa None."""
    ortak = set.intersection(*({_anahtar(x) for x in xs} for _, xs in satirlar))
    if ortak:
        return ("yaprak", next(x for x in satirlar[0][1] if _anahtar(x) in ortak))
    if derinlik >= EN_COK_KOL:
        return None
    for kosul in dict.fromkeys(k for k, _ in satirlar[0][0]):
        kollar: dict[bool, list[Any]] = {True: [], False: []}
        for kosullar, x in satirlar:
            cevap = next((c for k, c in kosullar if _anahtar(k) == _anahtar(kosul)), None)
            if cevap is None:
                break
            kollar[cevap].append(([(k, c) for k, c in kosullar if _anahtar(k) != _anahtar(kosul)], x))
        else:
            if kollar[True] and kollar[False]:
                d, y = _agac(kollar[True], derinlik + 1), _agac(kollar[False], derinlik + 1)
                if d is not None and y is not None:
                    return ("eğer", kosul, d, y)
    return None


def _butunden(izler: list[Iz]) -> str | None:
    """Girdilerin bütünü üstünden: koşullar ve her kolda tek ifade."""
    sayi: dict[str, int] = {}
    ifadeler: dict[str, Ifade] = {}
    for iz in izler:
        k = _anahtar(iz.sonuc)
        sayi[k] = sayi.get(k, 0) + 1
        ifadeler[k] = iz.sonuc
    # Kısa girdide iz yanıltabilir: sık görülen ifadelerden o girdide de aynı sonucu verenler de adaydır.
    sik = [ifadeler[k] for k in sorted(sayi, key=lambda k: -sayi[k])[:EN_COK_ADAY] if sayi[k] > 1]
    baslik = _baslik(izler[0].girdi)
    islevler = [(e, calistirilir(f"{baslik}    return {_yaz(e)}\n")) for e in sik if _var(e, "g")]
    satirlar = []
    for iz in izler:
        beklenen = calistirilir(f"{baslik}    return {_yaz(iz.sonuc)}\n")
        tamam, sonuc = dene(beklenen, iz.girdi)
        olasi = [e for e, p in islevler if tamam and (s := dene(p, iz.girdi))[0] and ayni(s[1], sonuc)]
        satirlar.append((iz.kosullar, (*olasi, iz.sonuc)))
    agac = _agac(satirlar)
    if agac is None:
        return None
    return baslik + "\n".join(_agac_yaz(agac, 1, lambda x: f"return {_yaz(x)}")) + "\n"


# --- listeden döngüye ---

@dataclass
class _Adim:
    """n-1 elemanlıdan n elemanlıya geçiş."""
    onceki: Ifade
    simdi: Ifade
    kosullar: list[tuple[Ifade, bool]]
    n: int
    dokunuldu: bool  # yeni elemana bakıldı mı (bakılmadıysa döngü daha önce bitmiştir)


@dataclass
class _Dongu:
    bas: Ifade
    agac: Any  # yaprakları (yeni birikenin ifadesi, döngü bitsin mi)


def _yeni_eleman(e: Ifade, n: int) -> bool:
    return any(p[0] == "e" and p[2] == n - 1 for p in _parcalar(e))


def _dongu(aileler: list[list[Ifade]], izler: list[list[Iz]], n0: int) -> Any:
    """Uzadıkça değişen ifadeden döngü çıkarır. Döner: _Dongu, ifade ya da (işleç, sol, sağ) birleşimi."""
    hepsi = [e for a in aileler for e in a]
    if len({_anahtar(e) for e in hepsi}) == 1 and not _var(hepsi[0], "e"):
        return hepsi[0]
    for kayma, ad in ((0, BOY), (1, ("-", BOY, ("s", 1)))):
        if all(_anahtar(e) == _anahtar(("s", n - kayma)) for a in aileler for n, e in enumerate(a, n0)):
            return ad
    d = _adimlardan(aileler, izler, n0)
    if d is not None:
        return d
    ust = {(e[0], len(e)) for e in hepsi}
    if len(ust) == 1 and hepsi[0][0] not in ("s", "g", "e", "liste"):  # bitiş işlemi: toplam / boy gibi
        altlar = [_dongu([[e[i] for e in a] for a in aileler], izler, n0) for i in range(1, len(hepsi[0]))]
        if all(a is not None for a in altlar):
            return (hepsi[0][0], *altlar)
    return None


def _adimlardan(aileler: list[list[Ifade]], izler: list[list[Iz]], n0: int) -> _Dongu | None:
    baslar = {_anahtar(a[0]) for a in aileler}
    if len(baslar) != 1:
        return None
    adimlar = []
    for a, iz in zip(aileler, izler, strict=True):
        dokunuldu = [any(_yeni_eleman(k, n) for k, _ in x.kosullar) or _yeni_eleman(x.sonuc, n)
                     for n, x in enumerate(iz, n0)]
        if len(a) > 1 and not dokunuldu[1]:
            return None  # döngü burada başlamıyor; daha uzun listeden denenir
        for i in range(1, len(a)):
            # sonraki uzunlukta yeni elemana hiç bakılmadıysa döngü bu adımda bitmiştir
            bitti = i + 1 < len(a) and not dokunuldu[i + 1]
            if dokunuldu[i]:
                adimlar.append((_Adim(a[i - 1], a[i], iz[i].kosullar, n0 + i, True), bitti, i + 1 < len(a)))
    if not adimlar:
        return None
    biten = any(b for _, b, _ in adimlar)
    for bastan, sayac, sirali in itertools.product((False, True), (False, True), (None, SIRA, BOY)):
        satirlar = []
        for adim, bitti, biliniyor in adimlar:
            if biten and not biliniyor:
                continue  # en uzun listede döngünün bitip bitmediği görülmedi
            yeni = _adim_ifadesi(adim, sayac, sirali)
            if yeni is None:
                break
            kosullar = [(_goreli(k, adim, sirali, bastan), c) for k, c in adim.kosullar if _yeni_eleman(k, adim.n)]
            satirlar.append(([(k, c) for k, c in kosullar if not _var(k, "e")], ((yeni, bitti),)))
        else:
            agac = _agac(satirlar) if satirlar else None
            if agac is not None:
                return _Dongu(aileler[0][0], agac)
    return None


def _goreli(e: Any, a: _Adim, sirali: Ifade | None, bastan: bool = False) -> Any:
    """Mutlak yerleri (3. eleman) döngüdeki karşılığına (şimdiki eleman, önceki eleman, biriken) çevirir.

    ``bastan``: birikenin baştaki sabit değeri de (en = 0 gibi) biriken sayılır."""
    def yerine(x: Ifade) -> Ifade | None:
        if _anahtar(x) == _anahtar(a.onceki) and (bastan or x[0] != "s") and x[0] not in ("g", "liste"):
            return BIRIKEN
        if a.onceki[0] == "liste" and len(a.onceki) > 1 and x == a.onceki[-1] and x[0] != "s":
            return ("son",)
        if x[0] == "e" and x[2] == a.n - 1:
            return ("öge", x[1])
        if x[0] == "e" and x[2] == a.n - 2:
            return (*ONCEKI, x[1])
        if sirali is not None and x[0] == "s" and _anahtar(x[1]) == str(a.n - (sirali == SIRA)):
            return sirali
        return None
    return _degistir(e, yerine)


def _adim_ifadesi(a: _Adim, sayac: bool, sirali: Ifade | None) -> Ifade | None:
    onceki, simdi = a.onceki, a.simdi
    if simdi[0] == "liste" and onceki[0] == "liste":
        m = len(onceki)
        if simdi[:m] == onceki:
            yeni = ("ekle", *(_goreli(x, a, sirali) for x in simdi[m:]))
        elif m > 1 and simdi[len(simdi) - m + 1:] == onceki[1:]:
            yeni = ("öne", *(_goreli(x, a, sirali) for x in simdi[1:len(simdi) - m + 1]))
        else:
            return None
        return None if _var(yeni, "e") else yeni
    if simdi[0] == "birleş" or onceki[0] == "birleş":  # metin uzar
        eski = onceki[1:] if onceki[0] == "birleş" else () if onceki == ("s", "") else (onceki,)
        tam = simdi[1:] if simdi[0] == "birleş" else (simdi,)
        if tam[:len(eski)] != eski:
            return None
        yeni = ("birleş", BIRIKEN, *(_goreli(x, a, sirali) for x in tam[len(eski):]))
        return None if _var(yeni, "e") else yeni
    if onceki[0] == "s" and simdi[0] == "s":
        if not sayac:
            return simdi
        if any(isinstance(x[1], bool) or not isinstance(x[1], (int, float)) for x in (onceki, simdi)):
            return None
        fark = simdi[1] - onceki[1]
        return ("+", BIRIKEN, ("s", fark)) if fark else BIRIKEN
    if onceki[0] == "s":  # 0 + ilk eleman: baştaki sabitin yerine biriken geçer
        def bastaki(x: Ifade) -> Ifade | None:
            return BIRIKEN if x == onceki else None
        yeni = _goreli(_degistir(simdi, bastaki), a, sirali)
    else:
        yeni = _goreli(simdi, a, sirali)
    return None if _var(yeni, "e") else yeni


def _listelerden(aileler: list[list[Iz | None]]) -> str | None:
    """Her aile aynı listenin 0, 1, 2... elemanlı başlangıçlarının izleridir (hata verdiyse None)."""
    for n0 in range(3):
        kalan = [[iz for iz in a[n0:] if iz is not None] for a in aileler]
        if any(len(k) != len(a) - n0 for k, a in zip(kalan, aileler, strict=True)):
            continue
        ozel: list[Ifade | None] = []
        for n in range(n0):  # döngünün anlatmadığı kısa listeler ayrı ele alınır
            s = [a[n] for a in aileler]
            ifadeler = {_anahtar(x.sonuc): x.sonuc for x in s if x is not None}
            if len(ifadeler) > 1 or (ifadeler and None in s):
                break
            ozel.append(next(iter(ifadeler.values()), None))
        if len(ozel) != n0:
            continue
        d = _dongu([[iz.sonuc for iz in k] for k in kalan], kalan, n0)
        if d is not None:
            return _dongu_yaz(d, kalan[0][0].girdi, n0, ozel)
    return None


# --- programı yazma ---

def _baslik(girdi: Girdi) -> str:
    return f"def f({', '.join(f'x{i}' for i in range(len(girdi)))}):\n"


def _yaz(e: Ifade) -> str:
    ad = e[0]
    if ad == "s":
        return repr(e[1])
    if ad == "g":
        return f"x{e[1]}"
    if ad == "e":
        return f"x{e[1]}[{e[2]}]"
    if ad in ("öge", "önceki"):
        return f"x{e[1]}[{'i' if ad == 'öge' else 'i - 1'}]"
    if ad in ("biriken", "sıra", "boy", "son", "ad"):
        return {"biriken": "a", "sıra": "i", "boy": "boy", "son": "a[-1]"}.get(ad) or str(e[1])
    if ad == "liste":
        return "[" + ", ".join(map(_yaz, e[1:])) + "]"
    if ad == "demet":
        return "(" + "".join(_yaz(x) + ", " for x in e[1:]) + ")"
    if ad == "ekle":
        return f"a + [{', '.join(map(_yaz, e[1:]))}]" if len(e) > 1 else "a"
    if ad == "öne":
        return f"[{', '.join(map(_yaz, e[1:]))}] + a"
    if ad == "al":
        return f"{_yaz(e[1])}[{_yaz(e[2])}]"
    if ad == "dilim":
        bas, son, adim = ("" if x == ("s", None) else _yaz(x) for x in e[2:])
        return f"{_yaz(e[1])}[{bas}:{son}{':' + adim if adim else ''}]"
    if ad == "birleş":
        return "(" + " + ".join(map(_yaz, e[1:])) + ")"
    if ad == "çağrı":
        g = [_yaz(x) for x in e[2:]]
        if e[1] == "içinde":
            return f"({g[1]} in {g[0]})"
        if e[1] == "birleştir":
            return f"({g[0]} + {g[1]})"
        return f"{g[0]}{e[1]}({', '.join(g[1:])})" if e[1][0] == "." else f"{e[1]}({', '.join(g)})"
    if ad in TEKLI:
        return TEKLI[ad].format(_yaz(e[1]))
    return f"({_yaz(e[1])} {ad} {_yaz(e[2])})"


def _agac_yaz(agac: Any, d: int, yaprak: Callable[[Any], str]) -> list[str]:
    bosluk = "    " * d
    if agac[0] == "yaprak":
        return [bosluk + s for s in yaprak(agac[1]).split("\n")]
    return [f"{bosluk}if {_yaz(agac[1])}:", *_agac_yaz(agac[2], d + 1, yaprak),
            f"{bosluk}else:", *_agac_yaz(agac[3], d + 1, yaprak)]


def _dongu_yaz(d: Any, girdi: Girdi, n0: int, ozel: list[Ifade | None]) -> str:
    listeler = [f"len(x{i})" for i, x in enumerate(girdi) if isinstance(x, (list, str))]
    s = ["    boy = " + (listeler[0] if len(listeler) == 1 else f"min({', '.join(listeler)})")]
    for n, x in enumerate(ozel):
        s += [f"    if boy == {n}:", f"        return {_yaz(x)}" if x is not None else "        raise ValueError"]
    adlar = itertools.count(1)

    def yaprak(x: tuple[Ifade, bool]) -> str:
        yeni, bitti = x
        return f"a = {_yaz(yeni)}" + ("\nbreak" if bitti else "")

    def cikar(e: Any) -> Any:
        if isinstance(e, _Dongu):
            ad = f"sonuc{next(adlar)}"
            s.extend([f"    a = {_yaz(e.bas)}", f"    for i in range({n0}, boy):", *_agac_yaz(e.agac, 2, yaprak),
                      f"    {ad} = a"])
            return ("ad", ad)
        if e[0] in ("s", "g", "e", "boy"):
            return e
        return (e[0], *map(cikar, e[1:]))

    son = cikar(d)
    return _baslik(girdi) + "\n".join([*s, f"    return {_yaz(son)}"]) + "\n"


def calistirilir(kod: str) -> Callable[..., Any]:
    """Kendi ürettiği programı fonksiyona çevirir."""
    ad: dict[str, Any] = {}
    exec(compile(kod, "<öğrenilen>", "exec"), ad)  # yalnızca yukarıdaki yazıcının ya da çözücünün kodu
    f: Callable[..., Any] = ad["f"]
    return f


# --- öğrenme ---

def tutuyor(f: Callable[..., Any], kod: str, girdiler: Sequence[Girdi]) -> tuple[int, Girdi | None]:
    """(kaç girdide aynı sonucu verdi, ilk yanıldığı girdi). Fonksiyonun hata verdiği girdi sayılmaz."""
    p, sayi = calistirilir(kod), 0
    for g in girdiler:
        tamam, beklenen = dene(f, g)
        if not tamam:
            continue
        bizim, bulunan = dene(p, g)
        if not bizim or not ayni(bulunan, beklenen):
            return sayi, g
        sayi += 1
    return sayi, None


def _izle(f: Callable[..., Any], gozle: Izleyici, g: Girdi, ic: bool, tek_tek: bool = False) -> Iz | None:
    """İzlemek sonucu değiştirdiyse ya da hata çıkardıysa iz kullanılmaz."""
    tamam, beklenen = dene(f, g)
    if not tamam:
        return None
    try:
        kayit = gozle(f, list(copy.deepcopy(g)), ic)
        if len(kayit["dokunuslar"]) > EN_COK_DOKUNUS or not ayni(kayit["sonuc"], beklenen):
            return None
        return _iz(kayit, ic, tek_tek)
    except Exception:
        return None


def _izden_ogren(f: Callable[..., Any], gozle: Izleyici, turler: tuple[str, ...], r: random.Random,
                 sabitler: list[Any], islemler: list[str]) -> Iterator[tuple[str, bool]]:
    """İzlerden çıkan aday programlar ve bir kolun hiç görülmemiş olma ihtimali; her turda görülen sabitlerin çevresi de denenir."""
    sayili = any(t in SAYI_LISTESI for t in turler) and set(turler) <= {*TEK_SAYI, *SAYI_LISTESI}
    dizili = any(t not in TEK_SAYI for t in turler)
    izler: list[Iz] = []
    # Döngü iki gözle aranır: hazır çağrılar görünürken ve (yalnız sayılarda) onların içi görünürken.
    aileler: dict[bool, list[list[Iz | None]]] = {ic: [] for ic in (True, False) if dizili and (ic or sayili)}
    for tur in range(4):
        yeni = [_izle(f, gozle, g, True) for g in _girdiler(turler, r, 40, sabitler)]
        izler += [iz for iz in yeni if iz is not None]
        for ic, hepsi in aileler.items():
            for _ in range(10):
                g = tuple(girdi_uret(t, r, sabitler, None if t in TEK_SAYI else EN_UZUN) for t in turler)
                aile = [_izle(f, gozle, tuple(x[:n] if isinstance(x, (list, str)) else x for x in g), ic, True)
                        for n in range(EN_UZUN + 1)]
                hepsi.append(aile)
                yeni += aile
        for iz in yeni:
            if iz is not None:
                _tani(iz, sabitler, islemler)
        tek_yanli = _tek_yanli(izler)
        if tur < 3 and tek_yanli:
            continue  # bir koşulun yalnız bir yanı görüldü: önce öbür yanını ara
        isler: list[tuple[Callable[[Any], str | None], Any]] = [(_butunden, izler)] if izler else []
        isler += [(_listelerden, a) for a in aileler.values()]
        for uret, veri in isler:
            try:
                kod = uret(veri)
            except RecursionError:  # çok iç içe iz
                continue
            if kod is not None:
                yield kod, tek_yanli


def _tek_yanli(izler: list[Iz]) -> bool:
    """Hep aynı cevabı veren bir koşul var mı (öbür kola hiç girilmemiş olabilir)."""
    cevaplar: dict[str, set[bool]] = {}
    for iz in izler:
        for k, c in iz.kosullar[:EN_COK_KOL * 2]:
            cevaplar.setdefault(_anahtar(k), set()).add(c)
    return any(len(c) == 1 for c in cevaplar.values())


def _tani(iz: Iz, sabitler: list[Any], islemler: list[str]) -> None:
    """İzde geçen sabitleri ve işlemleri toplar."""
    for p in _parcalar(("x", iz.sonuc, *(k for k, _ in iz.kosullar))):
        ad = p[1] if p[0] == "çağrı" else p[0]
        if p[0] == "s":
            for x in p[1] if type(p[1]) in (tuple, list) else p[1:]:
                if type(x) in (int, float, str) and x not in sabitler and len(sabitler) < 40 and len(iz.kosullar) < 40:
                    sabitler.append(x)
        elif ad not in ("g", "e", "x", "liste", "demet") and ad not in islemler:
            islemler.append(ad)


def ogren(f: Callable[..., Any], n: int, *, gozle: Izleyici | None = None, ara: Arayici | None = None,
          tohum: int = 0) -> Ogrenilen:
    """``f``'yi (n girdili) yalnızca çağırarak öğrenir. ``gozle`` yoksa iz kullanılmaz, ``ara`` yoksa aranmaz."""
    r = random.Random(tohum)
    turler = turleri_bul(f, n, r)
    o = Ogrenilen(False, turler)
    if not turler:
        return o
    sabitler: list[Any] = []
    if gozle is not None:
        for kod, tek_yanli in _izden_ogren(f, gozle, turler, r, sabitler, o.islemler):
            sayi, yanlis = tutuyor(f, kod, _girdiler(turler, r, DENEME, sabitler))
            if yanlis is None and sayi >= DENEME // 4:
                return Ogrenilen(True, turler, kod, "izleyerek", sayi, tek_yanli, o.islemler)
    if ara is None:
        return o
    ornekler: list[tuple[Girdi, Any]] = []
    for g in _girdiler(turler, r, 60):
        tamam, sonuc = dene(f, g)
        if tamam and len(ornekler) < 7 and all(g != e for e, _ in ornekler):
            ornekler.append((g, sonuc))
    for _ in range(3):
        bulunan = ara(tuple(f"x{i}" for i in range(n)), ornekler, tuple(s for s in sabitler if type(s) in (int, str)))
        if bulunan is None:
            return o
        sayi, yanlis = tutuyor(f, bulunan, _girdiler(turler, r, DENEME, sabitler))
        if yanlis is None and sayi >= DENEME // 4:
            return Ogrenilen(True, turler, bulunan, "deneyerek", sayi, False, o.islemler)
        if yanlis is None:
            return o
        ornekler.append((yanlis, dene(f, yanlis)[1]))  # yanıldığı girdi yeni örnek olur
    return o


def benzeri(f: Callable[..., Any], o: Ogrenilen, tohum: int = 1) -> str:
    """Her denemede aynı sonucu veren hazır Python fonksiyonu (``max`` gibi); yoksa boş."""
    import builtins
    import statistics

    girdiler = [g for g in _girdiler(o.turler, random.Random(tohum), DENEME) if dene(f, g)[0]]
    if len(girdiler) < DENEME // 4 or len({repr(dene(f, g)[1]) for g in girdiler}) < 2:
        return ""
    yasak = {"input", "open", "exec", "eval", "compile", "breakpoint", "print", "exit", "quit", "help", "__import__"}
    for m in (builtins, statistics):
        for ad in m.__all__ if m is statistics else sorted(set(dir(builtins)) - yasak):
            h = getattr(m, ad)
            if ad[0] == "_" or isinstance(h, type) or not callable(h):
                continue
            if all((s := dene(h, g))[0] and ayni(s[1], dene(f, g)[1]) for g in girdiler):
                return f"{m.__name__}.{ad}" if m is statistics else ad
    return ""


def cozucuyle_ara() -> Arayici:
    """Girdi ve çıktılardan program arayan kısım: Arboris'in kendi görev çözücüsü."""
    from dal.kod.cozucu import coz
    from dal.kod.diller import python
    from dal.kod.gorev import Gorev
    from dal.kod.kesif import kesfet

    dil = python()
    anlam = kesfet(dil).anlamlar

    def ara(adlar: tuple[str, ...], ornekler: list[tuple[Girdi, Any]], sabitler: tuple[Any, ...]) -> str | None:
        c = coz(Gorev("f", "", adlar, tuple(ornekler), sabitler=sabitler[:6]), dil, anlam)
        return c.kod if c.bulundu and c.dogrulandi else None
    return ara


def main(args: list[str]) -> int:
    """python -m dal.kod ogren DOSYA.py [FONKSİYON [--sakla "ad"]]: dosyadaki fonksiyonu yalnızca çalıştırarak öğrenir; ne işe
    yaradığını dosyanın klasöründe çağrıldığı yerlerden çıkarır. ``--sakla``: verilen adla hafızaya yazar."""
    import inspect
    import runpy

    from dal.arb.dokunus import gozle
    from dal.kod import amac, amac_ogren

    sakla = ""
    if "--sakla" in args:
        i = args.index("--sakla")
        args, sakla = args[:i], " ".join(args[i + 1:])
        if len(args) != 2 or not sakla:
            args = []
    if not 1 <= len(args) <= 2:
        print('Kullanım: python -m dal.kod ogren DOSYA.py [FONKSİYON [--sakla "hatırlayacağım ad"]]')
        return 1
    ad = {k: v for k, v in runpy.run_path(args[0]).items() if inspect.isfunction(v) and k[0] != "_" and v.__module__ == "<run_path>"}
    if args[1:] and args[1] not in ad:
        print(f"{args[1]} bu dosyada yok. Olanlar: {', '.join(ad)}")
        return 1
    dosya = Path(args[0]).resolve()
    proje, bilgi = amac.Proje(dosya.parent), amac_ogren.Bilgi.ac(amac_ogren.varsayilan())
    ara = cozucuyle_ara()
    for k in args[1:] or ad:
        zorunlu = [p for p in inspect.signature(ad[k]).parameters.values()
                   if p.default is p.empty and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
        print(f"== {k}")
        if not 1 <= len(zorunlu) <= 3:
            print("Şimdilik yalnız 1, 2 ya da 3 girdili fonksiyonları deneyebiliyorum.\n")
            continue
        o = ogren(ad[k], len(zorunlu), gozle=gozle, ara=ara)
        print(o.aciklama)
        b = benzeri(ad[k], o) if o.turler else ""
        if b:
            print(f"Denemelerin hepsinde hazır `{b}` fonksiyonuyla aynı sonucu verdi.")
        a = amac.cikar(proje, dosya, k, bilgi)
        print("\n".join(filter(None, (a.aciklama, amac.birlikte(a, b)))) + "\n")
        if sakla:
            print(_sakla(ad[k], o, sakla))
    if bilgi is None:
        print("Amaç tahmini daha iyi olsun istersen: python -m dal.kod amac-ogren (birkaç dakika sürer).")
    return 0


def _sakla(f: Callable[..., Any], o: Ogrenilen, ad: str) -> str:
    """Kullanıcının verdiği adla kalıcı hafızaya yazar (sohbetin kullandığı hafıza)."""
    from dal.core.birikim import Birikim
    from dal.core.store import BranchStore
    from dal.kod.acikla import atlas
    from dal.kod.aktar import aktar
    from dal.kod.taslar import taslari_ekle

    yol = Path.home() / ".dal" / "hafiza.jsonl"
    yol.parent.mkdir(parents=True, exist_ok=True)
    if _acik_mi(yol):
        return "Hafızama yazmadım: Arboris şu an açık ve hafızasını kullanıyor. Önce onu kapat."
    birikim = Birikim(BranchStore(yol))
    taslari_ekle(birikim, atlas())
    a = aktar(f, o, ad, birikim)
    if a.parca is None:
        return f"Hafızama yazmadım: {a.neden}."
    return (f"Hafızama yazdım: “{ad}”." + (" Yalnız tam sayılarla denendi." if a.tam_sayi else "")
            + f" Sohbeti yeniden açınca “bana {ad} yap” demen yeter.")


def _acik_mi(yol: Path) -> bool:
    """Dosyayı başka bir program açık tutuyor mu? (Windows'ta anlaşılır; başka sistemde hep hayır.)"""
    try:
        if yol.exists():
            yol.rename(yol)
    except PermissionError:
        return True
    return False
