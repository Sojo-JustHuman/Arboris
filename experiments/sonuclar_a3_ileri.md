# A3 üçüncü deney: koşul keşfi, soyutlama, yöntem icadı, aktarım

## 1. Koşul keşfi

Basamak yöntemleri sınırsız verildi; 400 karışık soru (yarısı pozitif tam sayı, çeyreği negatif, çeyreği ondalıklı), keşif oranı 0,3.

Tablo, 400 sorudan sonra yaşayan (arşivlenmemiş) dalın sınırını gösterir; bir dal birden çok kez bölündüyse sınırlar birikir.

| tohum | işlem | dalın sınırı | bölünme sayısı | gerçek koşulla uyum (2000 soru) |
|---|---|---|---|---|
| 0 | + | `b >= 0 and b_tam == true and a >= 0 and a_tam == true` | 1 | %100.0 |
| 0 | * | `((a_tam == true and b_tam == true and a >= 0 and b >= 0) or (b <= 0 and a <= 0 and a_tam == true and b_tam == true))` | 1 | %100.0 |
| 1 | + | `a_tam == true and a >= 0 and b >= 0 and b_tam == true` | 1 | %100.0 |
| 1 | * | `((b_tam == true and b >= 0 and a >= 0 and a_tam == true) or (a <= 0 and b <= 0 and a_tam == true and b_tam == true))` | 1 | %100.0 |
| 2 | + | `a >= 0 and a_tam == true and b_tam == true and b >= 0` | 1 | %100.0 |
| 2 | * | `((a <= 0 and a_tam == true and b_tam == true) or (b >= 0 and a_tam == true and b_tam == true)) and ((a >= 0 and a_tam == true and b_tam == true) or (b <= 0 and a_tam == true and b_tam == true))` | 2 | %100.0 |
| 3 | + | `a_tam == true and a >= 0 and b_tam == true and b >= 0` | 1 | %100.0 |
| 3 | * | `((a_tam == true and b_tam == true and a >= 0 and b >= 0) or (b <= 0 and a <= 0 and a_tam == true and b_tam == true))` | 1 | %100.0 |
| 4 | + | `b >= 0 and a_tam == true and b_tam == true and a >= 0` | 1 | %100.0 |
| 4 | * | `((b_tam == true and a_tam == true and a >= 0 and b >= 0) or (b <= 0 and a <= 0 and a_tam == true and b_tam == true))` | 1 | %100.0 |
| 5 | + | `b_tam == true and a >= 0 and a_tam == true and b >= 0 and a_tam == true and b_tam == true` | 2 | %100.0 |
| 5 | * | `((b >= 0 and b_tam == true and a >= 0 and a_tam == true) or (a <= 0 and b <= 0 and a_tam == true and b_tam == true))` | 1 | %100.0 |

Koşul bulunan çalıştırma: + 6/6, × 6/6; gerçek koşula tam eşit olan: + 6/6, × 6/6.
Hesaplama kapalıyken 6 × 300 karışık büyük soru: doğru 969, yanlış 0, bilmiyorum 831.

## 2. Soyutlama

Her kara kutu işlem için yalnızca 0–9 tablosu (100 soru) soruldu. Sonra hesaplama kapalıyken 200 aralık dışı soru (|a|, |b| ≤ 10^6, yarısı ondalıklı).

| işlem | gerçek tanım | bulunan kalıp | eğitimdeki doğrulayıcı çağrısı | aralık dışı: doğru / yanlış / bilmiyorum | soyutlama kapalı |
|---|---|---|---|---|---|
| `#` | a·b + a | `a + a * b` | 40 (0.9 sn) | 200 / 0 / 0 | 0 / 0 / 200 |
| `~` | (a − b)² | `(a - b) * (a - b)` | 40 (0.9 sn) | 200 / 0 / 0 | 0 / 0 / 200 |
| `&` | 2ab − b + 3 | `3 + b * (a + a - 1)` | 40 (1.0 sn) | 200 / 0 / 0 | 0 / 0 / 200 |
| `$` | |a − b| | `b - a` (`a <= b`); `a - b` (`a >= b`) | 48 (1.2 sn) | 200 / 0 / 0 | 0 / 0 / 200 |
| `%` | (7a + 13b + ab) mod 10 | — | 100 (2.6 sn) | 0 / 0 / 200 | 0 / 0 / 200 |

## 3. Yöntem icadı

Verilen yöntem yok; yalnızca 0–9 tabloları (+, −, ×, ÷). 24 aday plan, işlem başına 40 deneme.

| işlem | bulunan planlar | elenen | doğrulayıcı çağrısı |
|---|---|---|---|
| + | `hizali/kaydir/topla`, `hizali/kaydir/sutun` | 11 | 40 |
| * | `capraz/kaydir/topla`, `capraz/kaydir/sutun`, `sol/kaydir/topla`, `sol/kaydir/sutun` | 10 | 40 |
| - | `hizali/kaydir/topla`, `hizali/kaydir/sutun` | 6 | 40 |
| / | — | 0 | 40 |

Hesaplama kapalıyken 12 basamaklı 100'er soru:

| işlem | doğru | yanlış | bilmiyorum |
|---|---|---|---|
| + | 100 | 0 | 0 |
| * | 100 | 0 | 0 |
| - | 1 | 0 | 99 |
| / | 0 | 0 | 100 |

## 4. Alanlar arası aktarım

Onluk bölgede yöntemler keşfedildikten sonra (Bölüm 3'teki gibi) hedef bölgelerin yalnızca rakam tabloları soruldu. Sonra her hedefte 60 büyük soru (+ ve ×, ≤ 10^6) hesaplama açıkken.

| hedef | imza benzerliği (+ / ×) | karar | 60 soruda doğrulayıcı çağrısı | aktarılan dalların çalıştırılması | verilen yanlış | hesaplama kapalı 100 soru: doğru / yanlış / bilmiyorum |
|---|---|---|---|---|---|---|
| ikili | 1.00 / 0.86 | aktarıldı | 7 | 7 (aday, etkin) | 0 | 100 / 0 / 0 |
| onaltilik | 1.00 / 1.00 | aktarıldı | 7 | 7 (aday, etkin) | 0 | 100 / 0 / 0 |
| mod7 | 0.57 / 0.71 | reddedildi: farklı özellikler: tasma, buyume, ardil | 60 | 0 | 0 | 0 / 0 / 100 |
| mod7 (zorla) | 0.57 / 0.71 | zorla aktarıldı (imza kontrolü atlandı) | 152 | 7 (aday, yasak) | 0 | 0 / 0 / 100 |

Karşılaştırma — aktarım olmadan, hedef bölgede 24 planlık sıfırdan keşif (40 deneme):

| hedef | işlem | ilk güvenilir plana kadar deneme (= doğrulayıcı çağrısı) | o ana kadar aday plan çalıştırması | 40 denemede toplam çalıştırma | bulunan planlar |
|---|---|---|---|---|---|
| ikili | + | 3 | 12 | 90 | hizali/kaydir/topla, hizali/kaydir/sutun |
| ikili | * | 3 | 13 | 52 | capraz/kaydir/sutun |
| onaltilik | + | 3 | 14 | 97 | hizali/kaydir/topla, hizali/kaydir/sutun |
| onaltilik | * | 3 | 11 | 62 | capraz/kaydir/sutun, sol/kaydir/sutun |

Toplam süre: 12 sn.
