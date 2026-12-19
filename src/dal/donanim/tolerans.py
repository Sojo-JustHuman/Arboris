"""Toleranslı etkiyi kanıtlamak: ölçeği farklı, eşikli ya da gürültülü etkiyi gör, olmayanı uydurma.

Birebir tahmin gerçek sensörde tutmaz. "Yaklaşık tutuyorsa kabul et" demek ise uydurmaya açık kapıdır:
kendiliğinden kayan ya da yanıp sönen bir sensör, sürdüğümüz kanala bağlıymış gibi görünebilir. Bu yüzden
burada tolerans hiçbir yerde kanıt yerine geçmez. Üç ayrı adım vardır:

1. **Tarama** (aday bulur, hiçbir şey iddia etmez): her kanal birkaç kez sürülür; her sürmede iki yanındaki
   dinlenme değerlerinden aynı yöne ayrılan sensör *aday* olur. Kolay geçilir, yanlış aday çıkabilir.
2. **Kanıt** (yeni ölçümle): gerçek sürmeler, aynı sayıda **boş** denemeyle (kanala dinlenme değerini yazmak)
   rastgele sırada karıştırılır. Etki ancak **her** gerçek sürme **her** boş denemeden ayrılıyorsa kabul
   edilir. Sensör bize bağlı değilse, kendi başına ne yaparsa yapsın (gürültü, kayma, yanıp sönme), bunun
   rastlantıyla olma olasılığı en çok 1 / C(2n, n)'dir; çünkü sırayı biz rastgele seçtik. ``n``, bütün
   adaylar birlikte sayıldığında yanlış etki olasılığı ``ALFA``yı aşmayacak biçimde seçilir.
3. **Biçim**: kanıtlanmış etki için birkaç ara değer ölçülür. "Ölçekli" ancak doğru **hesaba katılmamış**
   ara değerleri de tutturursa söylenir; tutmuyorsa yalnızca "artıyor/azalıyor", o da değilse "değiştiriyor".

Kanıtlanamayan aday atılmaz ama söylenmez de: sensör "belirsiz" kalır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: donanim.kanal
    Kullananlar: donanim.sema
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import pairwise
from math import comb
from statistics import median

from dal.donanim.kanal import Kanal, KanalBilgi

#: bir cihazın keşfinde tek bir rastlantının bile "etki" sayılması olasılığının üst sınırı
ALFA = 0.001
TARAMA_TEKRAR = 3
EN_AZ_DENEME = 5
SEVIYE_TEKRAR = 3

#: bu adımın söyleyebildiği ilişkiler
TURLER = ("olcekli", "esik", "artan", "azalan", "degisiyor")


#: bir kanaldan sonra sensör eski değerine dönmezse, dokunmadan en çok bu kadar kez daha bakılır
UZUN_BAKIS = 40
BOS_YAZMA = 6  # yalnızca yazınca bildiren sensörün oynamasını görmek için, değeri değiştirmeyen yazma sayısı


def donmedi(cihaz: Kanal, kanal: str, dinlenme: int) -> bool:
    """Dinlenme değeri yazılan kanal, kendisi okununca başka bir değerde mi duruyor? (üç kez bakılır:
    kanalın okunması gürültülü olabilir)"""
    return all(cihaz.oku(kanal) != dinlenme for _ in range(3))


def yerine_koy(cihaz: Kanal, kanallar: list[str], taban: dict[str, int], tur: int = 3) -> list[str]:
    """Sürme bitince her kanalı asıl değerine döndürür ve okuyarak doğrular; dönmeyenleri verir.

    Bir kanalı sürmek başka kanalları da değiştirmiş olabilir, geri yazmak da yeni bir değişiklik yapabilir;
    bu yüzden hepsi yerine oturana kadar birkaç tur bakılır."""
    for _ in range(tur):
        bozuk = [k for k in kanallar if cihaz.oku(k) != taban[k]]
        if not bozuk:
            return []
        for k in bozuk:
            cihaz.yaz(k, taban[k])
    return [k for k in kanallar if cihaz.oku(k) != taban[k]]


def kendiliginden_oynayan(cihaz: Kanal, kalan: list[str], surulen: list[str]) -> set[str]:
    """Yerine konamayan kanallardan hangileri dokunmadan da değişiyor? Onlar sürdüğümüz kanalın suçu değildir.
    Sürülen kanalın kendisi dönmediyse hiçbiri aklanmaz."""
    oynayan: set[str] = set()
    if kalan and not set(kalan) & set(surulen):
        simdi = {k: cihaz.oku(k) for k in kalan}
        for _ in range(UZUN_BAKIS):
            oynayan |= {k for k in kalan if cihaz.oku(k) != simdi[k]}
            if oynayan >= set(kalan):
                break
    return oynayan


def sinama_degerleri(k: KanalBilgi, dinlenme: int) -> list[int]:
    """Taramada yazılacak değerler: iki uç ve orta; kanalın zaten durduğu değer hariç."""
    return sorted({k.alt, (k.alt + k.ust + 1) // 2, k.ust} - {dinlenme})


def takildi(cihaz: Kanal, surulen: list[str], taban: dict[str, int], onceki: dict[str, int],
            okunur: set[str], oynayan: set[str]) -> bool:
    """Dinlenmeye alınan kanallar cihazı gerçekten eski hâline döndürdü mü? Döndürmediyse True.

    Kanıt sırası: (1) kanal kendisi okununca dinlenmeye dönmediyse takılmıştır. (2) Sakin bir sensör
    eski değerinde değilse ya takıldık ya da sensör kendiliğinden oynuyor; yalnızca kanalların dinlenmeye
    döndüğünü **okuyabiliyorsak** uzun bakıp ikisini ayırırız (kendiliğinden oynayan ``oynayan``a eklenir).
    Okuyamıyorsak ya da sensör yeni yerinde duruyorsa temkinli davranılır: geri alınamaz."""
    if any(k in okunur and donmedi(cihaz, k, taban[k]) for k in surulen):
        return True
    simdi = {s: cihaz.oku(s) for s in onceki}
    donmeyen = {s for s in onceki if s not in oynayan and simdi[s] != onceki[s]}
    uzun_bekle = getattr(cihaz, "uzun_bekle", None)
    if donmeyen and uzun_bekle is not None:  # yavaş soğuyan parça takılmış sayılmasın
        uzun_bekle()
        simdi = {s: cihaz.oku(s) for s in onceki}
        donmeyen = {s for s in donmeyen if simdi[s] != onceki[s]}
    if donmeyen and okunur.issuperset(surulen):
        for _ in range(UZUN_BAKIS):
            oynayan |= {s for s in donmeyen if cihaz.oku(s) != simdi[s]}
            if donmeyen <= oynayan:
                break
        # (3) Bazı sensörler yalnızca bir şey yazılınca yeni değer bildirir: dokunmadan bakınca sakin görünür.
        # Hiçbir şeyi değiştirmeyen yazmalarla oynuyor ve eski değeri o oynamanın içindeyse takılma değildir.
        if donmeyen - oynayan:
            bakislar = [simdi]
            for _ in range(BOS_YAZMA):
                for k in surulen:
                    cihaz.yaz(k, taban[k])
                bakislar.append({s: cihaz.oku(s) for s in donmeyen - oynayan})
            for s in sorted(donmeyen - oynayan):
                gorulen = [b[s] for b in bakislar]
                pay = max(gorulen) - min(gorulen)
                if pay and min(gorulen) - pay <= onceki[s] <= max(gorulen) + pay:
                    oynayan.add(s)
    return bool(donmeyen - oynayan)


class Takildi(Exception):
    """Kanal dinlenmeye dönmedi: bir daha sürülmez."""


class ButceBitti(Exception):
    """Sürme bütçesi doldu: kalanlar kanıtlanmadan bırakılır (belirsiz)."""


@dataclass(frozen=True)
class Kanit:
    """Kanıtlanmış bir etkinin dayanağı."""

    kaynak: str
    sensor: str
    tur: str
    deger: int  # kanıtta kaynağa yazılan değer
    once: float  # sensörün dinlenmedeki ortanca değeri
    sonra: float  # kaynak sürülürken ortanca değeri
    deneme: int  # gerçek sürme sayısı (hepsinde görüldü)
    bos: int  # boş deneme sayısı (hiçbirinde görülmedi)
    sans: float  # bunun rastlantı olma olasılığının üst sınırı
    esik: tuple[int, int] | None = None  # (şu değerde henüz yok, şu değerde var)

    def sozluk(self) -> dict[str, object]:
        d: dict[str, object] = {"deger": self.deger, "once": self.once, "sonra": self.sonra,
                                "deneme": self.deneme, "bos": self.bos, "sans": self.sans}
        if self.esik is not None:
            d["esik"] = list(self.esik)
        return d


@dataclass
class ToleransSonucu:
    kanitlar: list[Kanit] = field(default_factory=list)
    oynayan: set[str] = field(default_factory=set)  # bu adımda herhangi bir anda değişen sensörler
    birakilan: set[str] = field(default_factory=set)  # dokunmadan da değiştiği için sürülmeyen kanallar
    tarandi: set[str] = field(default_factory=set)  # taraması tamamlanan kanallar
    geri_alinamaz: list[str] = field(default_factory=list)
    tutmadi: set[str] = field(default_factory=set)  # yazılan değeri almayan kanallar (yazma geçersiz kaldı)
    durdu: bool = False  # kullanıcı durdurdu mu
    surme: int = 0  # yapılan sürme (boş denemeler dahil)


@dataclass(frozen=True)
class _Aday:
    kaynak: str
    sensor: str
    deger: int
    yon: int


def gereken_deneme(aday_sayisi: int) -> int:
    """Bu kadar aday birlikte sınanırken yanlış kabul olasılığını ``ALFA`` altında tutan en az deneme."""
    n = EN_AZ_DENEME
    while aday_sayisi / comb(2 * n, n) > ALFA:
        n += 1
    return n


class _Deney:
    """Cihazla konuşan el: sürer, dinlenmeye alır, sensörleri okur, sürmeleri sayar."""

    def __init__(self, cihaz: Kanal, sensorler: list[str], taban: dict[str, int], butce: int,
                 okunur: set[str], ayarlar: list[str],
                 devam: Callable[[], bool] | None = None) -> None:
        self.cihaz, self.sensorler, self.taban, self.butce = cihaz, sensorler, taban, butce
        self.okunur = okunur  # değeri geri okunabilen kanallar
        self.durdu = False
        self.devam = devam  # her sürmeden önce sorulur; False: kullanıcı durdurdu
        self.ayarlar = ayarlar  # her sürmeden sonra yerinde olduğu doğrulanan sakin kanallar
        self.birakilan: set[str] = set()  # kendiliğinden oynadığı anlaşılan kanallar: bir daha sürülmez
        self.tuttu: set[str] = set()  # en az bir kez yeni değeri aldığı okunan kanallar
        self.surme = 0
        self.oynayan: set[str] = set()
        self.son = self.oku()

    def oku(self, surulen: str | None = None) -> dict[str, int]:
        d = {s: self.cihaz.oku(s) for s in self.sensorler}
        onceki = getattr(self, "son", d)
        self.oynayan |= {s for s in d if d[s] != onceki[s] and s != surulen}
        self.son = d
        return d

    def yokla(self, kanal: str, deger: int) -> tuple[dict[str, int], dict[str, int]]:
        """Kanalı sürer, okur, dinlenmeye alır, yine okur: (sürerken, sonrasında). ``deger`` dinlenme
        değeriyse bu bir boş denemedir: aynı yazmalar yapılır, yalnızca değer değişmez."""
        if self.surme >= self.butce:
            raise ButceBitti
        if self.devam is not None and not self.devam():
            self.durdu = True
            raise ButceBitti
        self.surme += 1
        try:
            self.cihaz.yaz(kanal, deger)
            acik = self.oku(kanal)
        finally:
            self.cihaz.yaz(kanal, self.taban[kanal])
        if acik.get(kanal, deger) != self.taban[kanal]:
            self.tuttu.add(kanal)
        # tek okuma hem "yerine döndü mü?" sorusuna hem ölçüme yeter; yalnızca dönmeyen varsa uğraşılır
        sonra = self.oku(kanal)
        kalan: list[str] = []
        if any(sonra.get(k, self.taban[k]) != self.taban[k] for k in self.ayarlar):
            kalan = yerine_koy(self.cihaz, self.ayarlar, self.taban)
            sonra = self.oku(kanal)
        if kalan:
            kendi = kendiliginden_oynayan(self.cihaz, kalan, [kanal])
            self.oynayan |= kendi
            self.birakilan |= kendi
            self.ayarlar = [k for k in self.ayarlar if k not in kendi]
            kalan = [k for k in kalan if k not in kendi]
            sonra = self.oku(kanal)
        donmus = sonra.get(kanal) == self.taban[kanal]
        if kalan or (kanal in self.okunur and not donmus
                     and donmedi(self.cihaz, kanal, self.taban[kanal])):
            for k in kalan:  # yerine konamadı: bundan sonraki dinlenme hâli bu
                self.taban[k] = sonra[k]
            raise Takildi(kanal)
        return acik, sonra


def _tara(d: _Deney, k: KanalBilgi) -> list[_Aday]:
    """Adaylar. Tek yönlü etki en çok uçlarda görünür; ortada tepe yapan etki için orta da denenir."""
    en_iyi: dict[str, tuple[float, _Aday]] = {}
    for v in sinama_degerleri(k, d.taban[k.ad]):
        onceki = d.oku()
        farklar: dict[str, list[tuple[int, int]]] = {s: [] for s in d.sensorler}
        for _ in range(TARAMA_TEKRAR):
            acik, sonra = d.yokla(k.ad, v)
            for s in d.sensorler:
                farklar[s].append((acik[s] - onceki[s], acik[s] - sonra[s]))
            onceki = sonra
        for s, f in farklar.items():
            if s == k.ad:
                continue  # yazdığını geri okumak etki değildir
            for yon in (1, -1):
                if all(a * yon > 0 and b * yon > 0 for a, b in f):
                    buyukluk = min(min(a * yon, b * yon) for a, b in f)
                    if s not in en_iyi or buyukluk > en_iyi[s][0]:
                        en_iyi[s] = (buyukluk, _Aday(k.ad, s, v, yon))
    return [a for _, a in en_iyi.values()]


def _sinayip_olc(d: _Deney, kanal: str, sira: list[int]) -> list[tuple[dict[str, float], dict[str, int]]]:
    """``sira``daki değerleri yazar; her yoklama için sensörlerin iki yandaki dinlenmeye göre farkı ve
    sürerkenki değeri. İki yanın ortalaması, düzgün kaymayı farktan çıkarır."""
    out = []
    onceki = d.oku()
    for v in sira:
        acik, sonra = d.yokla(kanal, v)
        out.append(({s: acik[s] - (onceki[s] + sonra[s]) / 2 for s in d.sensorler}, acik))
        onceki = sonra
    return out


def _kanitla(d: _Deney, adaylar: list[_Aday], n: int, sans: float,
             rast: random.Random) -> list[tuple[_Aday, Kanit, float]]:
    """Aynı kanal ve değerdeki adayları yeni ölçümle sınar. Geçenler: (aday, kanıt, kendi oynaması)."""
    kanal, deger, dinlenme = adaylar[0].kaynak, adaylar[0].deger, d.taban[adaylar[0].kaynak]
    gercek = [True] * n + [False] * n
    rast.shuffle(gercek)
    olcum = _sinayip_olc(d, kanal, [deger if g else dinlenme for g in gercek])
    gecen = []
    for a in adaylar:
        acik = [o[0][a.sensor] * a.yon for o, g in zip(olcum, gercek, strict=True) if g]
        bos = [o[0][a.sensor] * a.yon for o, g in zip(olcum, gercek, strict=True) if not g]
        if min(acik) <= max(bos) or min(acik) <= 0:
            continue
        sonra = median(o[1][a.sensor] for o, g in zip(olcum, gercek, strict=True) if g)
        once = median(o[1][a.sensor] for o, g in zip(olcum, gercek, strict=True) if not g)
        gecen.append((a, Kanit(kanal, a.sensor, "degisiyor", deger, float(once), float(sonra), n, n, sans),
                      max(abs(x) for x in bos)))
    return gecen


def _bicim(seviye: list[int], fark: list[float], yon: int,
           oynama: float) -> tuple[str, tuple[int, int] | None]:
    """Ara değerlerdeki farklardan ilişkinin biçimi. ``oynama``: boş denemelerde görülen en büyük fark."""
    toplam = fark[-1] * yon
    if toplam <= 2 * oynama:
        return "degisiyor", None  # üst değerde etki yok ya da gürültüden ayrılmıyor: tek yönlü denemez
    # iki düzlük ve arada tek sıçrama
    for i in range(1, len(seviye)):
        if i == len(seviye) - 1 and len(seviye) > 2:
            break  # yalnız en üstte sıçrıyorsa eşik mi dik artış mı bilinmez
        if all(abs(f) <= oynama for f in fark[:i]) and all(abs(f - fark[-1]) <= oynama for f in fark[i:]) \
                and toplam > 4 * oynama:
            return "esik", (seviye[i - 1], seviye[i])
    tolerans = oynama + 1  # tam sayıya yuvarlama payı
    if len(seviye) == 5 and toplam >= 16 * tolerans:  # gürültü eğriliği gizleyebilecek kadar büyükse denmez
        # doğru yalnızca uçlardan ve ortadan kurulur, hesaba katılmamış iki ara değerle sınanır
        x, y = [seviye[0], seviye[2], seviye[4]], [fark[0], fark[2], fark[4]]
        xo, yo = sum(x) / 3, sum(y) / 3
        egim = sum((a - xo) * (b - yo) for a, b in zip(x, y, strict=True)) / sum((a - xo) ** 2 for a in x)
        if all(abs(yo + egim * (a - xo) - b) <= tolerans for a, b in zip(seviye, fark, strict=True)):
            return "olcekli", None
    if all((b - a) * yon >= -2 * oynama for a, b in pairwise(fark)):
        return ("artan" if yon > 0 else "azalan"), None
    return "degisiyor", None


def tolerans_kesfi(cihaz: Kanal, sensorler: list[str], kanallar: list[KanalBilgi], taban: dict[str, int], *,
                   sorulan: list[tuple[str, str]] | None = None, duragan: set[str] | None = None,
                   ayarlar: list[str] | None = None, butce: int = 400, tohum: int = 0,
                   devam: Callable[[], bool] | None = None) -> ToleransSonucu:
    """``kanallar``ı tarar, adayları kanıtlar, biçimlerini ölçer.

    ``sorulan``: taramada görülmese de kanıt istenen (kanal, sensör) çiftleri. ``duragan``: kendiliğinden
    hiç oynamadığı görülen sensörler; bir kanaldan sonra bunlar eski değerine dönmezse kanal geri alınamaz
    sayılır ve bir daha sürülmez. ``sensorler`` yazılır kanalları da içerebilir (biri sürülürken öbürleri
    gözlenir). ``ayarlar``: her sürmeden sonra ``taban`` değerine döndüğü doğrulanan kanallar; yerine
    konamayan olursa ``taban`` güncellenir ve süren kanal bırakılır."""
    r = ToleransSonucu()
    rast = random.Random(tohum)
    okunur = {k.ad for k in kanallar if k.okunur}
    d = _Deney(cihaz, sensorler, taban, butce, okunur, list(ayarlar or []), devam)
    bilgi = {k.ad: k for k in kanallar}
    sakin = set(duragan or ())
    adaylar: list[_Aday] = []
    try:
        for k in kanallar:
            if k.ad in d.birakilan:
                continue
            # bütçe yetmeyecekse taramayı bırak: bulunmuş adayları kanıtlamak yeni aday aramaktan önce gelir
            if adaylar:
                kanit_icin = 2 * gereken_deneme(len(adaylar)) * len({(a.kaynak, a.deger) for a in adaylar})
                if d.surme + TARAMA_TEKRAR * len(sinama_degerleri(k, taban[k.ad])) + kanit_icin > butce:
                    break
            ilk = {s: v for s, v in d.son.items() if s in sakin and s not in d.ayarlar}
            kendiliginden: set[str] = set()
            try:
                yeni = _tara(d, k)
                takili = takildi(cihaz, [k.ad], taban, ilk, okunur, kendiliginden)
            except Takildi:
                takili = True
            sakin -= kendiliginden
            d.oynayan |= kendiliginden
            if takili:
                r.geri_alinamaz.append(k.ad)
                continue
            if k.ad not in d.tuttu:  # cihaz yazılanı kabul etmedi: sürmüş sayılmayız
                r.tutmadi.add(k.ad)
                continue
            r.tarandi.add(k.ad)
            adaylar += yeni
        if r.geri_alinamaz:  # takılan kanal sensörleri yerinden oynatmış olabilir: yeni dinlenme hâli
            d.oku()
        var = {(a.kaynak, a.sensor) for a in adaylar}
        for kaynak, s in sorulan or []:
            if (kaynak, s) not in var and kaynak in r.tarandi:
                once = d.oku()[s]
                b = bilgi[kaynak]
                uc = b.ust if taban[kaynak] != b.ust else b.alt
                acik, _ = d.yokla(kaynak, uc)
                if acik[s] != once:
                    adaylar.append(_Aday(kaynak, s, uc, 1 if acik[s] > once else -1))
        if adaylar:
            n = gereken_deneme(len(adaylar))
            gruplar: dict[tuple[str, int], list[_Aday]] = {}
            for a in adaylar:
                gruplar.setdefault((a.kaynak, a.deger), []).append(a)
            gecen: dict[str, list[tuple[_Aday, Kanit, float]]] = {}
            for (kaynak, _), grup in gruplar.items():
                if kaynak in r.geri_alinamaz or kaynak in d.birakilan:
                    continue
                try:
                    for g in _kanitla(d, grup, n, len(adaylar) / comb(2 * n, n), rast):
                        gecen.setdefault(kaynak, []).append(g)
                        r.kanitlar.append(g[1])  # biçim ölçülemeden bütçe bitse de etki kanıtlıdır
                except Takildi:
                    r.geri_alinamaz.append(kaynak)
            for kaynak, liste in gecen.items():
                if kaynak in d.birakilan:
                    continue
                try:
                    _bicimle(d, bilgi[kaynak], liste, r, rast)
                except Takildi:
                    r.geri_alinamaz.append(kaynak)
    except ButceBitti:
        pass
    r.oynayan, r.birakilan, r.surme, r.durdu = d.oynayan, d.birakilan, d.surme, d.durdu
    return r


def _bicimle(d: _Deney, k: KanalBilgi, gecen: list[tuple[_Aday, Kanit, float]], r: ToleransSonucu,
             rast: random.Random) -> None:
    seviye = sorted({k.alt + round((k.ust - k.alt) * i / 4) for i in range(5)})
    sira = [v for v in seviye for _ in range(SEVIYE_TEKRAR)]
    rast.shuffle(sira)
    olcum = _sinayip_olc(d, k.ad, sira)
    for a, kanit, oynama in gecen:
        fark = [median(o[0][a.sensor] for o, v in zip(olcum, sira, strict=True) if v == sv) for sv in seviye]
        fark = [f - fark[0] for f in fark]  # dinlenme aralığın ortasında olabilir: biçim alt uçtan ölçülür
        tur, esik = _bicim(seviye, fark, a.yon if a.deger > d.taban[k.ad] else -a.yon, oynama)
        i = r.kanitlar.index(kanit)
        r.kanitlar[i] = Kanit(kanit.kaynak, kanit.sensor, tur, kanit.deger, kanit.once, kanit.sonra,
                              kanit.deneme, kanit.bos, kanit.sans, esik)
