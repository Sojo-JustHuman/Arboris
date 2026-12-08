# Simülasyon deneyi 1: öğrenmeyi öğrenme

9 dünya, 20 rastgele sıra, iki koşul (ortak kütüphane / ayrı: her dünya sıfırdan). Asıl ölçü: bir dünyanın iki işlemini öğrenene kadar denenen aday program sayısı.

## Konuma göre deneme (sıraların ortalaması)

| dünya sırası | ortak | ayrı | oran (ortak / ayrı) |
|---|---|---|---|
| 1 | 914 | 914 | 1.00 |
| 2 | 1124 | 1054 | 1.07 |
| 3 | 338 | 822 | 0.41 |
| 4 | 382 | 1269 | 0.30 |
| 5 | 223 | 646 | 0.35 |
| 6 | 414 | 1105 | 0.37 |
| 7 | 41 | 841 | 0.05 |
| 8 | 43 | 933 | 0.05 |
| 9 | 45 | 1053 | 0.04 |

## Önceden konan ölçütler

- **H1 (aktarım):** 2.–9. dünyalarda toplam deneme ortak 52182, ayrı 154469 (oran 0.34; ölçüt ≤ 0,50): **tuttu**.
- **H2 (farklı kurala aktarım):** türü ilk kez görülen 40 dünyada ortak 47252, ayrı 39628 (oran 1.19; ölçüt < 1): **tutmadı**.
- **H3 (doğruluk):** 720 programın görülmemiş 100'er soruda en düşük doğruluğu %100, bulunamayan işlem 0: **tuttu**.

Aynı türün daha önce görüldüğü dünyalarda: ortak 4930, ayrı 114841 (oran 0.04).

## Türü ilk kez görülen dünyalar (H2'nin ayrıntısı)

| sıra | konum | dünya | daha önce görülen türler | ortak deneme | ayrı deneme |
|---|---|---|---|---|---|
| 1 | 2 | maks-4 | tasimasiz | 26 | 22 |
| 2 | 2 | maks-4 | tasimasiz | 26 | 22 |
| 3 | 3 | maks-4 | standart, tasimasiz | 34 | 22 |
| 4 | 3 | maks-4 | standart | 32 | 22 |
| 5 | 5 | maks-13 | standart, tasimasiz | 34 | 22 |
| 6 | 2 | maks-13 | tasimasiz | 26 | 22 |
| 7 | 2 | maks-4 | standart | 30 | 22 |
| 8 | 3 | maks-4 | standart, tasimasiz | 34 | 22 |
| 9 | 2 | maks-4 | tasimasiz | 26 | 22 |
| 10 | 3 | maks-7 | standart, tasimasiz | 34 | 22 |
| 11 | 2 | maks-4 | standart | 30 | 22 |
| 13 | 4 | maks-7 | standart, tasimasiz | 36 | 22 |
| 17 | 7 | maks-7 | standart, tasimasiz | 38 | 22 |
| 18 | 2 | maks-4 | tasimasiz | 26 | 22 |
| 0 | 3 | standart-9 | maks, tasimasiz | 3337 | 1952 |
| 1 | 6 | standart-5 | maks, tasimasiz | 3766 | 1950 |
| 2 | 6 | standart-12 | maks, tasimasiz | 3768 | 1952 |
| 6 | 5 | standart-5 | maks, tasimasiz | 3716 | 1872 |
| 8 | 2 | standart-12 | tasimasiz | 2802 | 1881 |
| 9 | 4 | standart-5 | maks, tasimasiz | 3638 | 1872 |
| 10 | 2 | standart-12 | tasimasiz | 2747 | 1838 |
| 12 | 2 | standart-5 | maks | 2705 | 1881 |
| 13 | 2 | standart-5 | tasimasiz | 2791 | 1872 |
| 14 | 2 | standart-5 | maks | 2822 | 1944 |
| 15 | 2 | standart-12 | maks | 2851 | 1941 |
| 16 | 2 | standart-5 | maks | 2821 | 1944 |
| 17 | 2 | standart-9 | tasimasiz | 2487 | 1666 |
| 18 | 3 | standart-5 | maks, tasimasiz | 2790 | 1666 |
| 19 | 4 | standart-12 | maks, tasimasiz | 3276 | 1910 |
| 0 | 2 | tasimasiz-11 | maks | 80 | 1025 |
| 3 | 2 | tasimasiz-11 | standart | 33 | 1025 |
| 4 | 6 | tasimasiz-11 | maks, standart | 40 | 1025 |
| 5 | 2 | tasimasiz-6 | standart | 33 | 977 |
| 7 | 4 | tasimasiz-8 | maks, standart | 39 | 1025 |
| 11 | 5 | tasimasiz-11 | maks, standart | 41 | 1025 |
| 12 | 3 | tasimasiz-6 | maks, standart | 39 | 977 |
| 14 | 4 | tasimasiz-8 | maks, standart | 39 | 1025 |
| 15 | 6 | tasimasiz-11 | maks, standart | 40 | 1025 |
| 16 | 3 | tasimasiz-8 | maks, standart | 39 | 1025 |
| 19 | 2 | tasimasiz-11 | maks | 80 | 1025 |

| tür | ilk kez görüldüğünde ortak / ayrı (toplam) |
|---|---|
| maks | 432 / 308 = 1.40 |
| standart | 46317 / 28141 = 1.65 |
| tasimasiz | 503 / 11179 = 0.04 |

## Dünya bazında (sıraların ortalaması)

| dünya | ortak deneme | ayrı deneme | ortakta türü ilk görülen sıra sayısı |
|---|---|---|---|
| maks-13 | 34 | 22 | 6/20 |
| maks-4 | 32 | 22 | 10/20 |
| maks-7 | 35 | 22 | 4/20 |
| standart-12 | 979 | 1851 | 7/20 |
| standart-5 | 1280 | 1885 | 8/20 |
| standart-9 | 606 | 1808 | 5/20 |
| tasimasiz-11 | 192 | 1025 | 9/20 |
| tasimasiz-6 | 227 | 977 | 6/20 |
| tasimasiz-8 | 137 | 1025 | 5/20 |

Ortak kütüphanenin son büyüklüğü: ortalama 7 parça. Toplam süre: 16 sn.
