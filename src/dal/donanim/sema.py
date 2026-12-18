"""Çoklu şema keşfi: Dal cihaz için birden fazla aday açıklama tutar, ayrıştıkları yeri sınar, yanlışı eler.

Tek bir şemayla Dal neyi bilmediğini bilemez. Burada her sensör için birçok **hipotez** tutulur: onu
hangi kanal, hangi tür ilişkiyle sürüyor (ikili/oranlı/ters), ya da hiçbir şey sürmüyor (sabit tuzak).
Hepsinin aynı dediği yer muhtemelen doğrudur; ayrıştıkları yer gerçek bilinmezdir. Dal tam da orayı
sınar: adayların en çok bölündüğü testi seçer, gerçek cihazdan okur, tahmini tutmayan hipotezleri eler.
Böylece "şüpheli" işareti tahminle değil, şemalar arasındaki anlaşmazlıkla konur; her test en çok bilgi
veren testtir, bu yüzden deneme sayısı az kalır.

Bir sensörde tek hipotez kalırsa çözülmüştür; birden çok kalırsa belirsiz (hâlâ ayrışıyorlar); hiç
kalmazsa cihaz bildiğimiz türlerin dışında çalışıyor demektir (dürüst bir "açıklayamadım").

"Sabit", sensörün **hep aynı değeri** okuması demektir; o değerin ne olduğu ilk okumadan öğrenilir (%57'de
duran pil de sabittir). Küçük değerlerle kıpırdamayan sensöre sabit demeden önce, geri alınabildiği görülen
kanallar bir kez de en üst değerlerine sürülür (bir eşiğin altında kalmış olabiliriz).

Birebir şemaların açıklayamadığı ya da kendiliğinden oynayan sensörler ``tolerans``a gider: orada ölçeği
farklı, eşikli ve gürültülü etkiler rastgele karıştırılmış boş denemelerle **kanıtlanır**. Kanıtlanamayan
hiçbir şey etki diye söylenmez, sensör "belirsiz" kalır. Cihazda kendiliğinden oynayan bir şey varsa birebir
tutan etkiler de aynı kanıttan geçer; rastlantıyla tutmuş olabilirler.

Birikim (``Onbilgi``): bilmediği cihazda Dal kanalları tek tek sürer; böylece bir şey geri alınamaz biçimde
değişirse hangi kanalın yaptığını bilir. Daha önce benzer bir cihazı çözmüşse, orada güvenle sürüp geri
aldığı kanalları **birlikte** sürer: her kanala ayrı bir açık/kapalı kodu verir, kodlu birkaç ortak testle
(n kanal için yaklaşık log2(n+1) test) hepsini birden ayırır. Orada geri alınamaz olduğunu gördüğü kanala
hiç dokunmaz. Yeni (tanımadığı) kanalları yine tek tek dener. Önceki şemanın bu cihazda tutup tutmadığını
da ayrıca söyler; eleme her zaman bu cihazdan okunan değerlerle yapılır, önbilgi yalnızca test seçer.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: donanim.kanal, donanim.tolerans
    Kullananlar: arayuz.sunucu, donanim.__main__, donanim.dal, donanim.olcum, donanim.olcum_zor
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from dal.donanim.kanal import Kanal, KanalBilgi
from dal.donanim.tolerans import TURLER as TOLERANSLI
from dal.donanim.tolerans import Kanit, donmedi, takildi, tolerans_kesfi

TURLER = ("ikili", "oranli", "ters")  # birebir tahmin veren şemalar
BAKIS = 5  # başta, hiçbir şeye dokunmadan kaç kez okunur (kendiliğinden oynayan sensörleri görmek için)


@dataclass(frozen=True)
class Hipotez:
    """Bir sensörün nasıl çalıştığına dair bir aday. ``kaynak`` None ise onu hiçbir kanal sürmüyor:
    ya sabit (hep aynı değer) ya da kendiliğinden oynuyor."""

    kaynak: str | None
    tur: str | None  # None (sabit), "kendiliginden", TURLER'den ya da TOLERANSLI'dan biri

    def sabit(self) -> bool:
        return self.kaynak is None and self.tur is None

    def __str__(self) -> str:
        if self.kaynak is None:
            return "sabit" if self.tur is None else "kendiliğinden oynuyor"
        return f"{self.kaynak} ({self.tur})"


def tahmin(h: Hipotez, durum: dict[str, int], sb: KanalBilgi, ilk: int | None = None) -> int:
    """``h`` doğruysa, yazılır kanalların ``durum``u altında sensör ``sb`` ne okumalı? ``ilk``: sensörün ilk
    okunan değeri; sabit sensör hep onu okur (verilmezse alt değer varsayılır)."""
    if h.kaynak is None:
        return sb.alt if ilk is None else ilk
    v = durum.get(h.kaynak, 0)
    if h.tur == "ikili":
        return sb.ust if v > 0 else sb.alt
    if h.tur == "oranli":
        return max(sb.alt, min(sb.ust, v))
    if h.tur == "ters":
        return sb.alt if v > 0 else sb.ust
    raise ValueError(f"bilinmeyen tür: {h.tur}")


def _hipotezler(sensor: str, yazilir: list[str]) -> list[Hipotez]:
    return [Hipotez(None, None)] + [Hipotez(k, t) for k in yazilir for t in TURLER]


def _degerler(k: KanalBilgi) -> list[int]:
    """Bir kanalı sınamak için denenecek değerler: düşük, orta, yüksek. Orta, ikili ile oranlıyı ayırır."""
    dusuk = k.alt + max(1, (k.ust - k.alt) // 4)
    orta = (k.alt + k.ust) // 2
    return sorted({dusuk, orta, k.ust})


@dataclass(frozen=True)
class Onbilgi:
    """Daha önce çözülmüş benzer bir cihazdan gelen bilgi. Hangi testlerin yapılacağını belirler;
    hiçbir hipotezi kendisi elemez (eleme her zaman bu cihazdan okunan değerlerle yapılır)."""

    cihaz: str  # bilginin geldiği cihaz
    benzerlik: float  # kanal tanıtımlarının örtüşmesi (0–1)
    guvenli: frozenset[str]  # orada sürülüp eski hâline döndüğü görülen kanallar
    kacin: frozenset[str]  # orada geri alınamaz olduğu görülen kanallar
    beklenen: dict[str, Hipotez] = field(default_factory=dict, hash=False)  # sensör → orada çözülen açıklama


@dataclass
class SemaSonucu:
    """Keşfin sonucu: her sensör için ayakta kalan hipotezler ve yapılan testler."""

    sema: dict[str, list[Hipotez]]
    testler: list[tuple[str, int]] = field(default_factory=list)
    izin_yok: list[str] = field(default_factory=list)       # sürmesine izin verilmeyen/verilemeyen kanallar
    geri_alinamaz: list[str] = field(default_factory=list)  # yazılınca eski hâline dönmeyen kanallar
    guven: str = "serbest"
    # adayların adım adım daralması: aklındaki şemaların nasıl elendiğini gösterir
    iz: list[dict[str, object]] = field(default_factory=list)
    # birikim: hangi önceki cihazdan yararlandı, neye dokunmadı, önceki şema burada tuttu mu
    onbilgi: Onbilgi | None = None
    kacinilan: list[str] = field(default_factory=list)  # önceki cihazda geri alınamaz olduğu için sürülmeyen
    tuttu: list[str] = field(default_factory=list)  # önceki şemanın burada tek açıklama kaldığı sensörler
    tutmadi: list[str] = field(default_factory=list)  # önceki şemanın bu cihazda çürüdüğü sensörler
    # tolerans: kanıtlı etkilerin dayanağı (bir sensörü birden çok kanal sürebilir), kendiliğinden oynayan
    # sensörler, hiç sürülmeyen kanallar, kanıt için yapılan sürme (boş denemeler dahil)
    kanitlar: list[Kanit] = field(default_factory=list)
    oynayan: list[str] = field(default_factory=list)
    surulmeyen: list[str] = field(default_factory=list)
    kanit_surmesi: int = 0

    def kanit(self, kaynak: str, sensor: str) -> Kanit | None:
        """Bu etkinin boş denemeli kanıtı; birebir şemayla çözülmüşse None."""
        return next((k for k in self.kanitlar if (k.kaynak, k.sensor) == (kaynak, sensor)), None)

    def _kanitli(self, s: str) -> bool:
        return any(k.sensor == s for k in self.kanitlar)

    def surulen(self) -> list[str]:
        """En az bir testte sürülen kanallar (tek başına ya da birlikte)."""
        return sorted({k for grup, _ in self.testler for k in grup.split("+")})

    def onbilgiden(self) -> list[tuple[str, str, str]]:
        """Bu cihazda doğrulanamayan ama önceki cihazdan beklenen açıklamalar: (kaynak, sensör, tür);
        orada sabit olan sensör için ("", sensör, "sabit").
        Saklanmaz, yalnızca "orada böyleydi, burada denemedim" diye söylenir."""
        if self.onbilgi is None:
            return []
        out = []
        for s in self.belirsiz():
            h = self.onbilgi.beklenen.get(s)
            if h is not None and (h in self.sema[s] or self.sinanmadi(h)):
                out.append(("", s, "sabit") if h.sabit() else (str(h.kaynak), s, str(h.tur)))
        return sorted(out)

    def sinanmadi(self, h: Hipotez) -> bool:
        """Toleranslı bir önbilgi, kaynağı bu cihazda hiç sürülmediği için ne doğrulandı ne çürüdü."""
        return h.tur in TOLERANSLI and h.kaynak in self.surulmeyen

    def etkiler(self) -> list[tuple[str, str, str]]:
        """Çözülmüş etkiler: (kaynak, sensör, tür). Tek şema kalmış ya da her kaynağı ayrı kanıtlanmış."""
        return sorted((h.kaynak, s, h.tur or "") for s, hs in self.sema.items()
                      if len(hs) == 1 or self._kanitli(s) for h in hs if h.kaynak is not None)

    def belirsiz(self) -> list[str]:
        """Birden çok hipotezin ayakta kaldığı sensörler (hâlâ ayrışıyorlar)."""
        return sorted(s for s, hs in self.sema.items() if len(hs) > 1 and not self._kanitli(s))

    def aciklanamayan(self) -> list[str]:
        """Hiçbir hipotezin tutmadığı sensörler: cihaz bildiğimiz türlerin dışında."""
        return sorted(s for s, hs in self.sema.items() if not hs)


_YALIN = {"ikili": 0, "ters": 1, "oranli": 2}  # ayrışmayanlar arasında en yalın açıklamayı seç


def _denk(h1: Hipotez, h2: Hipotez, kb: dict[str, KanalBilgi], sb: KanalBilgi) -> bool:
    """İki hipotez, kaynaklarının sürülebilen tüm değerlerinde aynı sensör değerini mi öngörüyor?
    Öyleyse bu cihazda ayırt edilemezler (aynı şeydirler)."""
    if h1.sabit() or h2.sabit() or h1.kaynak != h2.kaynak or h1.kaynak is None:
        return False
    k = kb[h1.kaynak]
    for v in {k.alt, *_degerler(k)}:
        durum = {h1.kaynak: v}
        if tahmin(h1, durum, sb) != tahmin(h2, durum, sb):
            return False
    return True


def _birlestir(adaylar: list[Hipotez], sb: KanalBilgi,
               kb: dict[str, KanalBilgi] | None = None) -> list[Hipotez]:
    """Birbiriyle denk (ayrışmayan) hipotezleri tek, en yalın açıklamaya indirir. kb verilmezse yalnızca
    aynı kaynaklı ikili/oranlı/ters çifti sadeleştirilir."""
    kb = kb or {}
    if not kb or any(h.kaynak and h.kaynak not in kb for h in adaylar):
        # kaynak bilgisi yoksa: aynı kaynağın ikili/oranlı denkliğini sezgisel olarak uygula
        kaynaklar = {h.kaynak for h in adaylar if not h.sabit()}
        if len(adaylar) == 2 and len(kaynaklar) == 1 and {h.tur for h in adaylar} == {"ikili", "oranli"}:
            return [h for h in adaylar if h.tur == "ikili"]
        return adaylar
    kalan: list[Hipotez] = []
    for h in adaylar:
        denk = next((g for g in kalan if _denk(h, g, kb, sb)), None)
        if denk is None:
            kalan.append(h)
        elif _YALIN.get(str(h.tur), 9) < _YALIN.get(str(denk.tur), 9):
            kalan[kalan.index(denk)] = h  # daha yalın olanı tut
    return kalan


def _bilgi_degeri(adaylar: list[Hipotez], durum: dict[str, int], sb: KanalBilgi, ilk: int) -> int:
    """Bu durumda adaylar kaç farklı değer öngörüyor? Çoğunlukta olmayan aday sayısı: ne kadar bölücü."""
    if len(adaylar) < 2:
        return 0
    sayac: dict[int, int] = {}
    for h in adaylar:
        d = tahmin(h, durum, sb, ilk)
        sayac[d] = sayac.get(d, 0) + 1
    return len(adaylar) - max(sayac.values())


def _kodlu_gruplar(kanallar: list[str]) -> list[list[str]]:
    """Her kanala 1..n arası benzersiz bir ikili kod verir; j. test, kodunun j. biti 1 olan kanalları sürer.
    Tek kaynaklı bir sensörün testlerdeki açık/kapalı deseni böylece kaynağının kodunu verir."""
    return [g for j in range(len(kanallar).bit_length())
            if (g := [k for i, k in enumerate(kanallar, start=1) if i >> j & 1])]


def semayla_kesfet(cihaz: Kanal, *, tekrar: int = 2, butce: int = 40, guven: str = "serbest",
                   izin: Callable[[str], bool] | None = None,
                   onbilgi: Onbilgi | None = None, tolerans_butce: int = 400,
                   tohum: int = 0) -> SemaSonucu:
    """Cihazı çoklu şemayla keşfeder: durgun hâli okur, sonra en bölücü testi seçip eler.

    Güvenlik (``guven``):
        "serbest"   — her kanalı serbestçe sürer (kendi deneme cihazın için).
        "dikkatli"  — bir kanalı ilk kez sürmeden önce ``izin(kanal)`` sorar; izin yoksa (ya da soracak
                      kimse yoksa) o kanalı sürmez, onun sürdüğü sensörler belirsiz kalır.
        "salt_okur" — hiçbir kanala yazmaz; yalnızca gözlemler.
    Okumak her zaman serbesttir. Bir kanalı yazıp geri aldıktan sonra sensörler eski hâline dönmezse o kanal
    "geri alınamaz" sayılır ve bir daha sürülmez (``butce`` test sayısının üst sınırıdır).

    ``onbilgi`` verilirse (benzer bir cihazdan): orada geri alınamaz görülen kanallar hiç sürülmez, güvenli
    görülenler kodlu ortak testlerle birlikte sürülür, kalan belirsizlik tek kanallı testlerle çözülür.

    ``tolerans_butce``: birebir açıklanamayan sensörler için yapılacak sürmelerin (boş denemeler dahil) üst
    sınırı; 0 ise tolerans adımı yapılmaz. ``tohum``: boş denemelerin karıştırılma sırası."""
    bilgiler = cihaz.kanallar()
    sb = {k.ad: k for k in bilgiler}
    # açıklanacak şey "sensör": okunur ama yazılamaz. Yazılır kanallar eylem kanalıdır (kaynak); onların
    # kendi değerini geri okuması açıklanacak bir etki değil, yazdığının yankısıdır.
    yazilir = [k.ad for k in bilgiler if k.yazilir]
    okunur = [k.ad for k in bilgiler if k.okunur and not k.yazilir]
    taban = {k: sb[k].alt for k in yazilir}
    # hipotez uzayı tüm yazılır kanalları içerir: süremediğimiz bir kanal da gizli kaynak olabilir
    aday = {s: _hipotezler(s, yazilir) for s in okunur}

    # güven: hangi kanalları AKTİF sürebiliriz? (okuma ve dinlenmeye/kapalıya almak serbest)
    if guven == "salt_okur":
        surulebilir: list[str] = []
        izin_yok = list(yazilir)
    elif guven == "dikkatli":
        surulebilir, izin_yok = [], []
        for k in yazilir:
            (surulebilir if (izin is not None and izin(k)) else izin_yok).append(k)
    else:
        surulebilir, izin_yok = list(yazilir), []
    geri_alinamaz: list[str] = []
    kacinilan: list[str] = []
    if onbilgi is not None:  # önceki cihazda geri alınamaz çıkan kanala dokunma
        kacinilan = [k for k in surulebilir if k in onbilgi.kacin]
        surulebilir = [k for k in surulebilir if k not in onbilgi.kacin]

    oynayan: set[str] = set()  # biz bir şey değiştirmeden değeri değişen sensörler
    ilk: dict[str, int] = {}  # dinlenmedeki ilk değer: "sabit" hep bunu okur

    def bak(kez: int) -> dict[str, int]:
        """Hiçbir şeye dokunmadan ``kez`` tur okur; turlar arasında değişeni kendiliğinden oynayan sayar."""
        olcum = {s: cihaz.oku(s) for s in okunur}
        for _ in range(kez - 1):
            oynayan.update([s for s in okunur if cihaz.oku(s) != olcum[s]])
        return olcum

    def ele(durum: dict[str, int], kez: int = tekrar) -> None:
        olcum = bak(kez)
        for s in okunur:
            ilk.setdefault(s, olcum[s])
            if s not in oynayan:  # oynayan sensörde tek okuma hiçbir şemayı çürütmez
                aday[s] = [h for h in aday[s] if tahmin(h, durum, sb[s], ilk[s]) == olcum[s]]

    # 1) durgun hâl: yalnızca SÜREBİLDİĞİMİZ kanalları kapalıya (alt) al — kapatmak güvenli. İzin verilmeyen
    # kanala (dikkatli mod, can damarı) durgun hâl için bile yazmayız; onları olduğu gibi okuruz. Salt-okurda
    # hiç yazma.
    if guven != "salt_okur":
        for k in surulebilir:
            cihaz.yaz(k, taban[k])
    def kalan() -> dict[str, int]:
        return {s: len(aday[s]) for s in okunur}

    iz: list[dict[str, object]] = [{"adim": "başlangıç", "kalan": kalan()}]
    durum0 = {k: (cihaz.oku(k) if sb[k].okunur else taban[k]) for k in yazilir}
    ele(durum0, max(tekrar, BAKIS))
    iz.append({"adim": "durgun hâl", "kalan": kalan()})

    testler: list[tuple[str, int]] = []

    dinlenme = dict(ilk)  # son dinlenme okuması

    def dinlen() -> dict[str, int]:
        """Dinlenmede okur. Son dinlenmeden beri biz bir şey değiştirmedik: değişen kendiliğinden oynuyor."""
        simdi = {s: cihaz.oku(s) for s in okunur}
        oynayan.update(s for s in okunur if simdi[s] != dinlenme[s])
        dinlenme.update(simdi)
        return simdi

    geri_okunur = {k for k in yazilir if sb[k].okunur}
    tek_olay: set[str] = set()
    en_ust: dict[str, int] = {}  # her kanalın sürüldüğü en yüksek değer

    def dene(grup: list[str], v: int) -> bool:
        """``grup``taki kanalları ``v``ye (aralığına kısarak) sür, ele, geri al. Eski hâline döndüyse True."""
        degerler = {k: min(v, sb[k].ust) for k in grup}
        onceki = dinlen()  # testten hemen önceki hâl (geri alınabilirlik için)
        for k in grup:
            cihaz.yaz(k, degerler[k])
            en_ust[k] = max(degerler[k], en_ust.get(k, taban[k]))
        ele({**durum0, **degerler})
        for k in grup:
            cihaz.yaz(k, taban[k])  # geri al
        ad = "+".join(grup)
        testler.append((ad, v))
        # takıldı mı, yoksa bir sensör kendiliğinden mi oynuyor?
        geri = not takildi(cihaz, grup, taban, onceki, geri_okunur, oynayan)
        if not geri:  # eski hâline dönmedi: geri alınamaz; bir daha sürme
            geri_alinamaz.append(ad)
            for k in grup:
                surulebilir.remove(k)
                if k not in geri_okunur or not donmedi(cihaz, k, taban[k]):
                    tek_olay.add(k)  # kanal dönmüş görünüyor ama sensör dönmedi: bağ yalnızca bir kez görüldü
                # takılı kaldı: sonraki testler artık bu hâlden başlar (yoksa doğru şemalar elenir)
                durum0[k] = cihaz.oku(k) if sb[k].okunur else degerler[k]
            dinlenme.update({s: cihaz.oku(s) for s in okunur if s not in oynayan})  # yeni dinlenme hâli
        iz.append({"adim": f"{ad}={v}", "kalan": kalan()})
        return geri

    # 2) önbilgi varsa: orada güvenli olduğu görülen kanalları kodlu ortak testlerle birlikte sür
    if onbilgi is not None:
        birlikte = [k for k in surulebilir if k in onbilgi.guvenli]
        if len(birlikte) >= 2:
            for grup in _kodlu_gruplar(birlikte):
                if len(testler) >= butce:
                    break
                # ikili ile oranlıyı ayırmak için ortadaki bir değer (hepsi için alttan büyük)
                v = min((sb[k].alt + sb[k].ust) // 2 for k in grup)
                if not dene(grup, v):
                    break  # önbilgi yanılttı: birlikte sürmeyi bırak, gerisini tek tek yap

    # 3) en bölücü testi seç (yalnız sürebildiklerimizden), uygula, ele, geri al, geri alınabilirliğe bak
    while len(testler) < butce:
        en_iyi, en_deger = None, 0
        for k in surulebilir:
            for v in _degerler(sb[k]):
                durum = {**durum0, k: v}
                deger = sum(_bilgi_degeri(aday[s], durum, sb[s], ilk[s]) for s in okunur if s not in oynayan)
                if deger > en_deger:
                    en_iyi, en_deger = (k, v), deger
        if en_iyi is None:
            break  # hiçbir test adayları ayırmıyor
        dene([en_iyi[0]], en_iyi[1])

    # 4) "sabit" demeden önce: küçük değerde görünmeyen eşikli bir etki olabilir. Tek tek sürülüp geri
    # alınabildiği görülen kanalları bir kez hep birlikte en üst değerlerine sür; kıpırdayan sabit değildir.
    def sabitler() -> list[str]:
        return [s for s in okunur if s not in oynayan and len(aday[s]) == 1 and aday[s][0].sabit()]

    yukari = [k for k in surulebilir if taban[k] < en_ust.get(k, sb[k].ust) < sb[k].ust]
    if sabitler() and yukari and len(testler) < butce:
        dene(yukari, max(sb[k].ust for k in yukari))

    if testler:
        dinlen()  # son denemeden sonra da yerinde mi?

    # Ayrışmayan adayları birleştir: aynı kaynağın, sürülebilen tüm değerlerinde aynı şeyi öngören
    # hipotezleri (ör. ikili sensörde "açık/kapalı" ile "oranlı") tek, en yalın açıklamada topla. Bu bir
    # tahmin değil: cihazda gerçekten ayırt edilemediklerinin, yani aynı şey olduklarının kaydıdır.
    for s in okunur:
        if len(aday[s]) > 1:
            aday[s] = _birlestir(aday[s], sb[s], sb)

    # 5) birebir açıklanamayan, kendiliğinden oynayan ya da hiç sınanmamış sensörler: toleranslı etki ara
    kanitlar: list[Kanit] = []
    kanit_surmesi = 0
    surulen = set(en_ust)
    cozulen = {s: aday[s][0] for s in okunur
               if s not in oynayan and len(aday[s]) == 1 and aday[s][0].kaynak is not None}
    gerek = [s for s in okunur if s in oynayan or not aday[s]]
    # sakin olmayan cihazda birebir tutan etkiler de rastlantı olabilir: onlar da kanıt ister
    supheli = bool(oynayan or tek_olay)
    denenmemis = bool(sabitler() and set(surulebilir) - surulen)
    if tolerans_butce > 0 and surulebilir and (gerek or (supheli and cozulen) or denenmemis):
        sorulan = [(str(h.kaynak), s) for s, h in cozulen.items()] if supheli else []
        t = tolerans_kesfi(cihaz, okunur, [sb[k] for k in surulebilir], taban, sorulan=sorulan,
                           duragan=set(okunur) - oynayan, butce=tolerans_butce, tohum=tohum)
        surulen |= t.tarandi | set(t.geri_alinamaz)
        geri_alinamaz += t.geri_alinamaz
        kanitlar, kanit_surmesi = t.kanitlar, t.surme
        sabitti = sabitler()
        oynayan |= {s for s in t.oynayan if s in sabitti or not aday[s]}
    for s, h in list(cozulen.items()):
        if h.kaynak in tek_olay:  # tekrar sürüp sınayamayız; tek bir rastlantı olabilir
            aday[s] = [h, Hipotez(None, "kendiliginden")]
            del cozulen[s]
    surulmeyen = [k for k in yazilir if k not in surulen]
    for s in okunur:
        kanitli = [k for k in kanitlar if k.sensor == s]
        if s in cozulen and not (supheli or oynayan):
            kanitlar = [k for k in kanitlar if k.sensor != s]  # sakin cihazda birebir şema yeter
        elif s in cozulen and [k.kaynak for k in kanitli] == [cozulen[s].kaynak]:
            pass  # birebir şema kanıttan da geçti: daha çok şey söyleyen tür kalır
        elif kanitli:
            aday[s] = [Hipotez(k.kaynak, k.tur) for k in kanitli]
        elif s in cozulen:
            aday[s] = [cozulen[s], Hipotez(None, "kendiliginden")]  # tuttu ama kanıttan geçmedi
        elif s in oynayan:
            aday[s] = [Hipotez(None, "kendiliginden"),
                       *(Hipotez(k, t) for k in yazilir for t in TOLERANSLI)]
        elif len(aday[s]) == 1 and surulmeyen:  # sabit görünüyor, ama sürmediğimiz bir kanal onu sürebilir
            aday[s] += [Hipotez(k, t) for k in surulmeyen for t in TOLERANSLI]

    if kanit_surmesi:
        kanitlanan = {k.sensor for k in kanitlar}
        iz.append({"adim": "kanıt", "kalan": {s: 1 if s in kanitlanan else len(aday[s]) for s in okunur}})

    tuttu, tutmadi = [], []
    if onbilgi is not None:  # önceki şema bu cihazdan okunanlarla da ayakta mı?
        for s, h in sorted(onbilgi.beklenen.items()):
            if s not in aday:
                continue
            if h.tur in TOLERANSLI and h.kaynak in surulmeyen:
                continue  # kaynağı burada hiç sürülmedi: ne doğrulandı ne çürüdü
            if h.tur in TOLERANSLI and any((k.kaynak, k.sensor) == (h.kaynak, s) for k in kanitlar):
                tuttu.append(s)  # aynı kanalın sürdüğü burada da kanıtlandı (biçim ölçüme göre değişebilir)
            elif h not in aday[s]:
                tutmadi.append(s)  # bu cihazdan okunanlar önceki şemayı çürüttü
            elif len(aday[s]) == 1:
                tuttu.append(s)  # yalnız o kaldı: burada da doğrulandı
            # ayakta ama tek değil: burada sınanamadı (onbilgiden() söyler)
    return SemaSonucu(aday, testler, sorted(izin_yok), sorted(geri_alinamaz), guven, iz,
                      onbilgi, sorted(kacinilan), tuttu, tutmadi, kanitlar, sorted(oynayan), surulmeyen,
                      kanit_surmesi)
