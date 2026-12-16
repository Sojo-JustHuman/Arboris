"""Taklit cihaz: gizli kablolaması olan bir yazılım cihazı.

Gerçek ESP32 ya da telefon gelmeden önce aklı kurup sınamak için kullanılır. İçindeki "kablolama"yı
biz yazarız (``GizliBaglanti``), ama keşif aklına söylemeyiz; akıl onu yalnızca deneyerek bulmalıdır.
Doğru cevabı bildiğimiz için, keşfin ne kadar doğru çözdüğünü ölçebiliriz (``gercek_etkiler``).

Bağlantı türleri:
    "ikili"  — kaynağa sıfırdan büyük bir değer yazılınca sensör üst değere çıkar, yoksa alt değerde kalır
               (bir LED + ışık sensörü gibi).
    "oranli" — sensör, kaynağa yazılan değeri izler (parlaklık gibi).
    "ters"   — kaynak kapalıyken (sıfır) sensör üst değerde, açılınca alta iner (durgunken
               yanan bir uyarı gibi).
Hiçbir bağlantısı olmayan yazılır kanal bir tuzaktır (hiçbir şeyi etkilemez); kaynağı olmayan okunur
kanal da sabit bir tuzaktır. Keşif bunları da doğru biçimde "etkisiz" saymalıdır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: donanim.kanal
    Kullananlar: arayuz.sunucu, donanim, donanim.__main__, donanim.olcum
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from dal.donanim.kanal import KanalBilgi


@dataclass(frozen=True)
class GizliBaglanti:
    """Gizli kablolama: ``sensor`` okunurken değeri ``kaynak`` kanalının durumundan hesaplanır."""

    sensor: str
    kaynak: str
    tur: str = "ikili"  # "ikili" | "oranli"


class TaklitCihaz:
    """Kanal arayüzünü uygulayan, gizli kablolamalı yazılım cihazı."""

    def __init__(self, kanallar: list[KanalBilgi], baglantilar: list[GizliBaglanti],
                 gurultu: int = 0, tohum: int = 0, mandal: tuple[str, ...] = ()) -> None:
        self._bilgi = {k.ad: k for k in kanallar}
        if len(self._bilgi) != len(kanallar):
            raise ValueError("kanal adları benzersiz olmalı")
        # mandal: bir kez (sıfırdan büyük) yazılınca takılı kalır, geri alınamaz (eski hâline döndürülemez)
        self._mandal = set(mandal)
        for m in self._mandal:
            if m not in self._bilgi or not self._bilgi[m].yazilir:
                raise ValueError(f"mandal yazılır bir kanal olmalı: {m}")
        self._bag = {b.sensor: b for b in baglantilar}
        for b in baglantilar:
            if b.sensor not in self._bilgi or b.kaynak not in self._bilgi:
                raise ValueError(f"bağlantı bilinmeyen kanala işaret ediyor: {b}")
            if not self._bilgi[b.kaynak].yazilir:
                raise ValueError(f"{b.kaynak} yazılır değil, kaynak olamaz")
        self._durum = {k.ad: k.alt for k in kanallar if k.yazilir}  # yazılır kanalların o anki değeri
        self._gurultu = gurultu
        self._rast = random.Random(tohum)

    def kanallar(self) -> list[KanalBilgi]:
        return list(self._bilgi.values())

    def yaz(self, ad: str, deger: int) -> None:
        k = self._bilgi.get(ad)
        if k is None:
            raise KeyError(f"bilinmeyen kanal: {ad}")
        if not k.yazilir:
            raise ValueError(f"{ad} yazılır değil")
        if ad in self._mandal and self._durum[ad] > k.alt:
            return  # takılı kaldı: artık değişmez (geri alınamaz)
        self._durum[ad] = max(k.alt, min(k.ust, int(deger)))

    def oku(self, ad: str) -> int:
        k = self._bilgi.get(ad)
        if k is None:
            raise KeyError(f"bilinmeyen kanal: {ad}")
        if not k.okunur:
            raise ValueError(f"{ad} okunur değil")
        # bağlantısız yazılır kanal geri okununca son yazılan değeri verir; ötekiler kablolamadan hesaplanır
        geri = ad in self._durum and ad not in self._bag
        deger = self._durum[ad] if geri else self._hesapla(ad, k)
        if self._gurultu:
            deger += self._rast.randint(-self._gurultu, self._gurultu)
        return max(k.alt, min(k.ust, deger))

    def _hesapla(self, ad: str, k: KanalBilgi) -> int:
        b = self._bag.get(ad)
        if b is None:
            return k.alt  # kaynağı yok: sabit (tuzak sensör)
        kaynak_deger = self._durum.get(b.kaynak, 0)
        if b.tur == "ikili":
            return k.ust if kaynak_deger > 0 else k.alt
        if b.tur == "oranli":
            return max(k.alt, min(k.ust, kaynak_deger))
        if b.tur == "ters":
            return k.alt if kaynak_deger > 0 else k.ust
        raise ValueError(f"bilinmeyen bağlantı türü: {b.tur}")

    def gercek_etkiler(self) -> set[tuple[str, str]]:
        """Gizli gerçek: (kaynak, sensör) çiftleri. Yalnızca ölçüm ve test içindir; keşif bunu görmez."""
        return {(b.kaynak, b.sensor) for b in self._bag.values()}

    def gercek_baglantilar(self) -> set[tuple[str, str, str]]:
        """Gizli gerçek, tür dahil: (kaynak, sensör, tür). Yalnızca ölçüm ve test içindir."""
        return {(b.kaynak, b.sensor, b.tur) for b in self._bag.values()}


def basit_cihaz() -> TaklitCihaz:
    """İlk cihaz: p1 bir LED gibi s1'i yakar (ikili). p2 bir tuzak (hiçbir şeyi etkilemez),
    s2 kaynağı olmayan sabit bir tuzak sensör. Gerçek etki yalnızca (p1, s1)."""
    kanallar = [
        KanalBilgi("p1", okunur=True, yazilir=True),
        KanalBilgi("p2", okunur=True, yazilir=True),
        KanalBilgi("s1", okunur=True, yazilir=False),
        KanalBilgi("s2", okunur=True, yazilir=False),
    ]
    return TaklitCihaz(kanallar, [GizliBaglanti("s1", "p1", "ikili")])


def ornek_cihaz() -> TaklitCihaz:
    """Şema keşfinin parladığı cihaz: aynı etkinin türünü de çözmesi gerekir.
    s1 = p1'in ikili ışığı, s2 = p2'nin oranlı değeri, s3 = p1 kapalıyken yanan ters uyarı,
    s4 sabit bir tuzak, p3 hiçbir şeyi etkilemeyen bir tuzak çıkış."""
    kanallar = [
        KanalBilgi("p1", okunur=True, yazilir=True),
        KanalBilgi("p2", okunur=True, yazilir=True),
        KanalBilgi("p3", okunur=True, yazilir=True),
        KanalBilgi("s1", okunur=True, yazilir=False),
        KanalBilgi("s2", okunur=True, yazilir=False),
        KanalBilgi("s3", okunur=True, yazilir=False),
        KanalBilgi("s4", okunur=True, yazilir=False),
    ]
    baglantilar = [
        GizliBaglanti("s1", "p1", "ikili"),
        GizliBaglanti("s2", "p2", "oranli"),
        GizliBaglanti("s3", "p1", "ters"),
    ]
    return TaklitCihaz(kanallar, baglantilar)


def mandal_cihaz() -> TaklitCihaz:
    """Güvenliği sınamak için: p1 geri alınabilir bir LED (s1), pm ise bir kez açılınca takılıp kalan
    (geri alınamaz) bir kanal (sm). Keşif pm'i sürdüğünde eski hâline döndüremediğini görmeli."""
    kanallar = [
        KanalBilgi("p1", okunur=True, yazilir=True),
        KanalBilgi("pm", okunur=True, yazilir=True),
        KanalBilgi("s1", okunur=True, yazilir=False),
        KanalBilgi("sm", okunur=True, yazilir=False),
    ]
    baglantilar = [GizliBaglanti("s1", "p1", "ikili"), GizliBaglanti("sm", "pm", "ikili")]
    return TaklitCihaz(kanallar, baglantilar, mandal=("pm",))


def kutu_cihaz(model: str = "A", tohum: int = 0) -> TaklitCihaz:
    """Birikimi ölçmek için daha büyük bir cihaz ailesi (8 çıkış, 8 sensör, biri geri alınamaz).

    "A":  ilk model. p1→s1 ikili, p2→s2 oranlı, p1→s3 ters, p3→s4 ikili, p4→s5 oranlı, p6→s6 ters,
          pk→sk ikili ama pk bir mandal (bir kez açılınca geri alınamaz); p5 ve p7 tuzak çıkış, s7 sabit.
    "A2": aynı modelden ikinci bir birim: kablolama aynı (önbilgi tam tutmalı).
    "B":  benzer ama farklı model: s5 artık p5'ten ters sürülüyor (önceki şema orada çürümeli), ve
          A'da olmayan yeni bir çıkış p8 yeni bir sensör s8'i ikili sürüyor (tanımadığı kanal).
    """
    cikis = ["p1", "p2", "p3", "p4", "p5", "p6", "p7", "pk"]
    sensor = ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "sk"]
    bag = {
        "s1": ("p1", "ikili"), "s2": ("p2", "oranli"), "s3": ("p1", "ters"), "s4": ("p3", "ikili"),
        "s5": ("p4", "oranli"), "s6": ("p6", "ters"), "sk": ("pk", "ikili"),
    }
    if model == "B":
        cikis.append("p8")
        sensor.append("s8")
        bag["s5"] = ("p5", "ters")
        bag["s8"] = ("p8", "ikili")
    elif model not in ("A", "A2"):
        raise ValueError(f"bilinmeyen model: {model}")
    kanallar = [KanalBilgi(k, okunur=True, yazilir=True) for k in cikis]
    kanallar += [KanalBilgi(s, okunur=True, yazilir=False) for s in sensor]
    baglantilar = [GizliBaglanti(s, k, t) for s, (k, t) in bag.items()]
    return TaklitCihaz(kanallar, baglantilar, tohum=tohum, mandal=("pk",))
