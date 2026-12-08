# A3 ilk deneyi: yapı taşları + basamak yöntemi

Test sırasında doğrulayıcı kapalı. *Kapsam*: cevap verilen oran. *Doğruluk*: cevap verilenler içinde tam doğru olanlar (yaklaşık değil, birebir).

## Eğitim

| Sistem | Tablo aşamasında gerçek hesap | Kanıt aşamasında gerçek hesap (120 soru) | Saklanan olgu |
| --- | --- | --- | --- |
| A2 (yöntem yok) | 81 / 200 | 120 / 120 | 201 |
| A3 (basamak yöntemi) | 81 / 200 | 20 / 120 | 101 |

## Toplama

| Test | A2 kapsam | A3 kapsam | A3 doğruluk | Soru başına küçük olgu | Soru başına süre | Doğrulayıcı çağrısı |
| --- | --- | --- | --- | --- | --- | --- |
| 2 basamak | 0% | 100% | 100% | 2 | 0.08 ms | 0 |
| 4 basamak | 0% | 100% | 100% | 5 | 0.14 ms | 0 |
| 8 basamak | 0% | 100% | 100% | 12 | 0.25 ms | 0 |
| 12 basamak | 0% | 100% | 100% | 17 | 0.35 ms | 0 |
| negatif / ondalık (sınır dışı) | 0% | 0% | — | 0 | 0.03 ms | 0 |

## Çarpma

| Test | A2 kapsam | A3 kapsam | A3 doğruluk | Soru başına küçük olgu | Soru başına süre | Doğrulayıcı çağrısı |
| --- | --- | --- | --- | --- | --- | --- |
| 2 basamak | 0% | 100% | 100% | 13 | 0.29 ms | 0 |
| 4 basamak | 0% | 100% | 100% | 59 | 1.18 ms | 0 |
| 8 basamak | 0% | 100% | 100% | 251 | 5.09 ms | 0 |
| 12 basamak | 0% | 100% | 100% | 569 | 11.13 ms | 0 |
| negatif / ondalık (sınır dışı) | 0% | 0% | — | 0 | 0.04 ms | 0 |

## Yöntem kurallarının kanıtı

| Kural | Durum | Kesin | Yanlış | Kullanım |
| --- | --- | --- | --- | --- |
| basamak * | etkin | 9 | 0 | 51 |
| basamak + | etkin | 11 | 0 | 49 |

## Hız notu

12 basamaklı çarpmayı Python'un kendi işlemiyle yapmak soru başına 0.00005 ms sürüyor. Basamak yöntemi çok daha yavaş: bu deney hız değil genelleme içindir. Kazanç, aynı yapının hesaplaması pahalı alanlara taşınmasıyla gelecek.

