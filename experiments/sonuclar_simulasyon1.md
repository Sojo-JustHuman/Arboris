# Simülasyon deneyi 1: öğrenmeyi öğrenme

9 dünya, 20 rastgele sıra, iki koşul (ortak kütüphane / ayrı: her dünya sıfırdan). Asıl ölçü: bir dünyanın iki işlemini öğrenene kadar denenen aday program sayısı.

## Konuma göre deneme (sıraların ortalaması)

| dünya sırası | ortak | ayrı | oran (ortak / ayrı) |
|---|---|---|---|
| 1 | 214 | 214 | 1.00 |
| 2 | 377 | 348 | 1.08 |
| 3 | 103 | 250 | 0.41 |
| 4 | 107 | 395 | 0.27 |
| 5 | 70 | 179 | 0.39 |
| 6 | 107 | 317 | 0.34 |
| 7 | 34 | 186 | 0.18 |
| 8 | 35 | 270 | 0.13 |
| 9 | 36 | 292 | 0.12 |

## Önceden konan ölçütler

- **H1 (aktarım):** 2.–9. dünyalarda toplam deneme ortak 17370, ayrı 44740 (oran 0.39; ölçüt ≤ 0,50): **tuttu**.
- **H2 (farklı kurala aktarım):** türü ilk kez görülen 40 dünyada ortak 13220, ayrı 12053 (oran 1.10; ölçüt < 1): **tutmadı**.
- **H3 (doğruluk):** 720 programın görülmemiş 100'er soruda en düşük doğruluğu %100, bulunamayan işlem 0: **tuttu**.

Aynı türün daha önce görüldüğü dünyalarda: ortak 4150, ayrı 32687 (oran 0.13).

## Türü ilk kez görülen dünyalar (H2'nin ayrıntısı)

| sıra | konum | dünya | daha önce görülen türler | ortak deneme | ayrı deneme |
|---|---|---|---|---|---|
| 1 | 2 | maks-4 | tasimasiz | 26 | 23 |
| 2 | 2 | maks-4 | tasimasiz | 26 | 23 |
| 3 | 3 | maks-4 | standart, tasimasiz | 30 | 23 |
| 4 | 3 | maks-4 | standart | 32 | 23 |
| 5 | 5 | maks-13 | standart, tasimasiz | 31 | 23 |
| 6 | 2 | maks-13 | tasimasiz | 26 | 23 |
| 7 | 2 | maks-4 | standart | 30 | 23 |
| 8 | 3 | maks-4 | standart, tasimasiz | 32 | 23 |
| 9 | 2 | maks-4 | tasimasiz | 26 | 23 |
| 10 | 3 | maks-7 | standart, tasimasiz | 32 | 23 |
| 11 | 2 | maks-4 | standart | 31 | 23 |
| 13 | 4 | maks-7 | standart, tasimasiz | 33 | 23 |
| 17 | 7 | maks-7 | standart, tasimasiz | 33 | 23 |
| 18 | 2 | maks-4 | tasimasiz | 26 | 23 |
| 0 | 3 | standart-9 | maks, tasimasiz | 761 | 757 |
| 1 | 6 | standart-5 | maks, tasimasiz | 761 | 757 |
| 2 | 6 | standart-12 | maks, tasimasiz | 760 | 757 |
| 6 | 5 | standart-5 | maks, tasimasiz | 750 | 748 |
| 8 | 2 | standart-12 | tasimasiz | 756 | 754 |
| 9 | 4 | standart-5 | maks, tasimasiz | 749 | 747 |
| 10 | 2 | standart-12 | tasimasiz | 747 | 746 |
| 12 | 2 | standart-5 | maks | 758 | 754 |
| 13 | 2 | standart-5 | tasimasiz | 747 | 746 |
| 14 | 2 | standart-5 | maks | 750 | 748 |
| 15 | 2 | standart-12 | maks | 750 | 598 |
| 16 | 2 | standart-5 | maks | 750 | 748 |
| 17 | 2 | standart-9 | tasimasiz | 716 | 715 |
| 18 | 3 | standart-5 | maks, tasimasiz | 716 | 714 |
| 19 | 4 | standart-12 | maks, tasimasiz | 751 | 749 |
| 0 | 2 | tasimasiz-11 | maks | 1192 | 63 |
| 3 | 2 | tasimasiz-11 | standart | 35 | 63 |
| 4 | 6 | tasimasiz-11 | maks, standart | 34 | 63 |
| 5 | 2 | tasimasiz-6 | standart | 35 | 63 |
| 7 | 4 | tasimasiz-8 | maks, standart | 35 | 63 |
| 11 | 5 | tasimasiz-11 | maks, standart | 34 | 63 |
| 12 | 3 | tasimasiz-6 | maks, standart | 35 | 63 |
| 14 | 4 | tasimasiz-8 | maks, standart | 35 | 63 |
| 15 | 6 | tasimasiz-11 | maks, standart | 34 | 63 |
| 16 | 3 | tasimasiz-8 | maks, standart | 35 | 63 |
| 19 | 2 | tasimasiz-11 | maks | 80 | 63 |

| tür | ilk kez görüldüğünde ortak / ayrı (toplam) |
|---|---|
| maks | 414 / 322 = 1.29 |
| standart | 11222 / 11038 = 1.02 |
| tasimasiz | 1584 / 693 = 2.29 |

## Dünya bazında (sıraların ortalaması)

| dünya | ortak deneme | ayrı deneme | ortakta türü ilk görülen sıra sayısı |
|---|---|---|---|
| maks-13 | 29 | 23 | 6/20 |
| maks-4 | 29 | 23 | 10/20 |
| maks-7 | 31 | 23 | 4/20 |
| standart-12 | 280 | 707 | 7/20 |
| standart-5 | 322 | 748 | 8/20 |
| standart-9 | 215 | 738 | 5/20 |
| tasimasiz-11 | 99 | 63 | 9/20 |
| tasimasiz-6 | 40 | 63 | 6/20 |
| tasimasiz-8 | 37 | 63 | 5/20 |

Ortak kütüphanenin son büyüklüğü: ortalama 7 parça. Toplam süre: 22 sn.
