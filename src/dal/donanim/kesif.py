"""En basit donanım keşfi: oku, küçük bir değer yaz, neyin değiştiğini gözle, kanıtla.

Dal cihazı bilmez. Yazabildiği her kanala sırayla küçük bir değer yazar, okunabilir kanalların önce
ve sonra değerlerini karşılaştırır. Bir kanal değiştiyse "şu eylem şu gözlemi değiştirdi" diye bir
etki adayı çıkar. Bu, kod çözücünün "dene ve gözle" mantığının donanıma uzanmış hâli.

İki ilke baştan içeride:
    Kanıt    — bir etki ancak her denemede aynı biçimde görülürse (``tekrar`` kez) doğrulanmış sayılır;
               kanıtsız bir değişim (gürültü olabilir) etki diye kaydedilmez.
    Geri alınabilirlik — her denemeden sonra yazılan kanal eski değerine döndürülür; keşif cihazı
               kalıcı olarak değiştirmez. (Geri alınamayan eylemler için izin/uyarı sonraki adımda.)

Bir kanalı yazıp aynı kanalı geri okumak etki sayılmaz (kendine etki); gerçek keşif, ayrı kanallar
arasındaki neden-sonucu arar.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: donanim.kanal
    Kullananlar: donanim
"""

from __future__ import annotations

from dataclasses import dataclass

from dal.donanim.kanal import Kanal, KanalBilgi


@dataclass(frozen=True)
class Etki:
    """Keşfedilen bir neden-sonuç: ``kaynak`` kanalına yazmak ``sensor`` kanalını değiştiriyor."""

    kaynak: str
    sensor: str
    deneme: int            # kaç denemede doğrulandı
    ornek: tuple[int, int, int]  # (yazılan değer, sensörün önceki değeri, sonraki değeri)

    def cift(self) -> tuple[str, str]:
        return (self.kaynak, self.sensor)


def _test_degeri(k: KanalBilgi) -> int:
    """Küçükten başla: aralığın altından biraz yukarısı, ama sıfırdan büyük (ikili etkiyi de tetikler)."""
    return k.alt + max(1, (k.ust - k.alt) // 4)


def kesfet(cihaz: Kanal, *, tekrar: int = 2) -> list[Etki]:
    """Cihazdaki neden-sonuç etkilerini keşfeder. Her etki ``tekrar`` denemenin hepsinde görülmüşse döner."""
    bilgiler = cihaz.kanallar()
    okunur = [k.ad for k in bilgiler if k.okunur]
    etkiler: list[Etki] = []
    for k in bilgiler:
        if not k.yazilir:
            continue
        eski = cihaz.oku(k.ad) if k.okunur else k.alt  # geri döndürmek için
        test = _test_degeri(k)
        taban = {ad: cihaz.oku(ad) for ad in okunur}
        sayac: dict[str, tuple[int, int]] = {}  # sensör -> (sonraki değer, kaç kez)
        for _ in range(tekrar):
            cihaz.yaz(k.ad, test)
            for ad in okunur:
                if ad == k.ad:
                    continue  # kendine etki sayılmaz
                sonra = cihaz.oku(ad)
                if sonra != taban[ad]:
                    n = sayac.get(ad, (sonra, 0))[1]
                    sayac[ad] = (sonra, n + 1)
            cihaz.yaz(k.ad, eski)  # geri al: cihazı eski durumuna döndür
        for ad, (sonra, n) in sayac.items():
            if n == tekrar:  # her denemede tutarlı: kanıtlı
                etkiler.append(Etki(k.ad, ad, n, (test, taban[ad], sonra)))
    return etkiler


def karsilastir(bulunan: list[Etki], gercek: set[tuple[str, str]]) -> dict[str, object]:
    """Keşfi gizli gerçekle karşılaştırır (ölçüm için). Döndürür: doğru, kaçırılan, yanlış, doğruluk."""
    b = {e.cift() for e in bulunan}
    dogru = b & gercek
    return {
        "dogru": sorted(dogru),
        "kacirilan": sorted(gercek - b),
        "yanlis": sorted(b - gercek),
        "dogruluk": len(dogru) / len(gercek) if gercek else (1.0 if not b else 0.0),
    }
