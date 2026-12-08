"""K0 sınavı: Arboris örneksiz bir Türkçe cümleden kaç programı doğru yazabiliyor?

    python -m dal.kod k0            # bugünkü hâliyle (hiç kavram öğretilmemiş)
    python -m dal.kod k0 --ders     # önce temel kavramlar örnekle öğretilir, sonra sınav

Her soru bir cümledir; Arboris'e **örnek verilmez**. Sınavın gizli testleri (her soruda üç girdi →
çıktı) yalnızca puanlamada kullanılır: Arboris'in yazdığı program kum havuzunda bu girdilerle
çalıştırılır, hepsi tutarsa soru geçer.

Sorular kolaydan zora üç gruptadır:

* **tek kavram**: "listeyi sırala";
* **birleşik**: "listeyi sırala sonra ters çevir", "toplamın karesi";
* **bugün beklenmeyen**: sayı argümanı ("ilk üç eleman", "5'ten büyükler"), süzme, iki girdi. Bunlar
  sınavda bilerek duruyor: puanın neyi kapsamadığı görünsün.

``--ders`` yalnızca ölçüm içindir: kavramlar geçici bir hafızaya öğretilir, Arboris'in gerçek
hafızasına girmez. Ders örnekleri olgudur ([3, 1, 2] → [1, 2, 3]); bir kavramın adı ise ancak
öğretilerek bilinebilir (insan da sözcükleri gösterilerek öğrenir). Gerçek kullanımda dersleri kullanıcı verir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: kod.cozucu, kod.istek, kod.kum_havuzu
    Kullananlar: kod.__main__
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

L1, L2, L3 = [3, 1, 2], [5, 9, 4, 9], [7]
M1, M2, M3 = "bir iki üç", "Merhaba Dünya", "tek"


@dataclass(frozen=True)
class Soru:
    cumle: str
    grup: str  # "tek" · "birleşik" · "beklenmeyen"
    testler: tuple[tuple[Any, Any], ...]  # (girdi, beklenen); tek girdili


def _s(cumle: str, grup: str, f: Any, girdiler: list[Any]) -> Soru:
    return Soru(cumle, grup, tuple((g, f(g)) for g in girdiler))


LISTE = [L1, L2, L3]
METIN = [M1, M2, M3]
SORULAR: tuple[Soru, ...] = (
    _s("listeyi sırala", "tek", sorted, LISTE),
    _s("listeyi ters çevir", "tek", lambda x: x[::-1], LISTE),
    _s("listedeki en büyük sayıyı bul", "tek", max, LISTE),
    _s("en küçük sayıyı ver", "tek", min, LISTE),
    _s("sayıların toplamını hesapla", "tek", sum, LISTE),
    _s("listenin ortalamasını al", "tek", lambda x: sum(x) // len(x), LISTE),
    _s("listede kaç eleman var", "tek", len, LISTE),
    _s("cümleyi kelimelere ayır", "tek", str.split, METIN),
    _s("metni büyük harfe çevir", "tek", str.upper, METIN),
    _s("metni küçük harfe çevir", "tek", str.lower, METIN),
    _s("cümlede kaç kelime var", "tek", lambda m: len(m.split()), METIN),
    _s("listedeki tekrarları kaldır", "tek", lambda x: sorted(set(x)), LISTE),
    _s("listenin ilk elemanını ver", "tek", lambda x: x[0], LISTE),
    _s("listenin son elemanını ver", "tek", lambda x: x[-1], LISTE),
    _s("kelimeleri alfabetik sırala", "tek", sorted, [["elma", "armut"], ["b", "c", "a"], ["tek"]]),
    _s("listeyi sırala sonra ters çevir", "birleşik", lambda x: sorted(x)[::-1], LISTE),
    _s("sayıların toplamının karesini al", "birleşik", lambda x: sum(x) ** 2, LISTE),
    _s("en büyük sayının karesini bul", "birleşik", lambda x: max(x) ** 2, LISTE),
    _s("tekrarları kaldırıp eleman sayısını ver", "birleşik", lambda x: len(set(x)), LISTE),
    _s("cümleyi kelimelere ayırıp eleman sayısını ver", "birleşik", lambda m: len(m.split()), METIN),
    _s("metni büyük harfe çevirip kelimelere ayır", "birleşik", lambda m: m.upper().split(), METIN),
    _s("listeyi sıralayıp ilk elemanını ver", "birleşik", lambda x: sorted(x)[0], LISTE),
    _s("listeyi sıralayıp son elemanını ver", "birleşik", lambda x: sorted(x)[-1], LISTE),
    _s("tekrarları kaldır sonra ters çevir", "birleşik", lambda x: sorted(set(x))[::-1], LISTE),
    _s("ters çevirip ilk elemanı ver", "birleşik", lambda x: x[::-1][0], LISTE),
    _s("listeden 5'ten büyük sayıları süz", "beklenmeyen", lambda x: [v for v in x if v > 5], LISTE),
    _s("listenin ilk üç elemanını ver", "beklenmeyen", lambda x: x[:3], LISTE),
    _s("her sayıyı iki ile çarp", "beklenmeyen", lambda x: [2 * v for v in x], LISTE),
    _s("listedeki çift sayıları say", "beklenmeyen", lambda x: sum(v % 2 == 0 for v in x), LISTE),
    _s("kelimelerin ilk harflerini birleştir", "beklenmeyen", lambda m: "".join(w[0] for w in m.split()), METIN),
)

#: Ölçüm için temel kavramlar: ad ve örnekleri (olgular). Arboris programları kendisi bulur.
DERSLER: tuple[tuple[str, list[tuple[Any, Any]]], ...] = (
    ("sırala", [([3, 1, 2], [1, 2, 3]), ([9, 4, 6], [4, 6, 9]), ([], [])]),
    ("ters", [([1, 2, 3], [3, 2, 1]), ([5, 7], [7, 5]), ([], [])]),
    ("en büyük", [([3, 9, 2], 9), ([5], 5), ([-4, -1, -7], -1)]),
    ("en küçük", [([3, 9, 2], 2), ([5], 5), ([-4, -1, -7], -7)]),
    ("toplam", [([1, 2, 3], 6), ([5], 5), ([], 0)]),
    ("ortalama", [([2, 4, 6], 4), ([5], 5), ([1, 2, 3, 6], 3)]),
    ("eleman sayısı", [([4, 5, 6], 3), ([], 0), ([7], 1)]),
    ("kelimelere ayır", [("bir iki", ["bir", "iki"]), ("a b c", ["a", "b", "c"]), ("tek", ["tek"])]),
    ("büyük harf", [("abc", "ABC"), ("Merhaba", "MERHABA"), ("x y", "X Y")]),
    ("küçük harf", [("ABC", "abc"), ("Merhaba", "merhaba"), ("X Y", "x y")]),
    ("kelime sayısı", [("bir iki üç", 3), ("tek", 1), ("a b", 2)]),
    ("tekrar", [([3, 1, 3, 2], [1, 2, 3]), ([5, 5], [5]), ([9, 4, 9], [4, 9])]),
    ("ilk eleman", [([4, 5, 6], 4), ([9], 9), ([2, 1], 2)]),
    ("son eleman", [([4, 5, 6], 6), ([9], 9), ([2, 1], 1)]),
    ("kare", [(3, 9), (5, 25), (-2, 4), (0, 0)]),
)


@dataclass
class Sonuc:
    soru: Soru
    gecti: bool
    kod: str
    not_: str


def ders_ver(ogretim: Any) -> list[tuple[str, bool]]:
    """Dersleri sırayla öğretir; her kavram için (ad, öğrenildi mi)."""
    out = []
    for ad, ornekler in DERSLER:
        c = ogretim.ogret(ad, [((x,), y) for x, y in ornekler])
        out.append((ad, c.govde is not None or bool(c.kod)))
    return out


def sinav(ogretim: Any) -> list[Sonuc]:
    from dal.kod.cozucu import ayni_json
    from dal.kod.istek import _python
    from dal.kod.kum_havuzu import calistir_toplu

    dil, _ = _python()
    sonuclar = []
    for s in SORULAR:
        cevap = ogretim.cevapla(s.cumle)
        if cevap is None or cevap.govde is None:
            sonuclar.append(Sonuc(s, False, "", "program yazmadı" if cevap is None else cevap.metin.split("\n")[0]))
            continue
        parcalar = ogretim.birikim.alan_parcalari("kod")
        kodlar = [dil.yaz(cevap.govde, cevap.parametreler, (g,), parcalar) for g, _ in s.testler]
        gozlem = calistir_toplu(kodlar)
        tutan = sum(gz.hata is None and ayni_json(gz.deger, json.dumps(y, ensure_ascii=False))
                    for gz, (_, y) in zip(gozlem, s.testler, strict=True))
        sonuclar.append(Sonuc(s, tutan == len(s.testler), cevap.kod, f"{tutan}/{len(s.testler)} test tuttu"))
    return sonuclar


def rapor(sonuclar: list[Sonuc]) -> str:
    satirlar = []
    for grup in ("tek", "birleşik", "beklenmeyen"):
        g = [s for s in sonuclar if s.soru.grup == grup]
        satirlar.append(f"{grup}: {sum(s.gecti for s in g)}/{len(g)}")
    toplam = sum(s.gecti for s in sonuclar)
    satirlar.append(f"TOPLAM: {toplam}/{len(sonuclar)}")
    return " · ".join(satirlar)
