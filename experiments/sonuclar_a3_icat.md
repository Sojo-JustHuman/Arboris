# A3 dördüncü deney: yapı taşlarının icadı

## 1. İcat: onluk taban

Arka uç: rust. Adım ifadesi evreni: 13695 farklı ifade (0.08 sn). Toplam süre 0.4 sn, 321 doğrulayıcı çağrısı.

| tur | işlem | sonuç | doğrulayıcı çağrısı | karşı örnek | denenen program |
|---|---|---|---|---|---|
| 1 | + | bulundu | 86 | 1 | 18 |
| 1 | - | bulundu | 165 | 1 | 22 |
| 1 | * | bulunamadı | 6 | 0 | 1106 |
| 1 | / | bulunamadı | 6 | 0 | 1106 |
| 2 | * | bulundu | 46 | 0 | 787 |
| 2 | / | bulunamadı | 6 | 0 | 5626 |
| 3 | / | bulunamadı | 6 | 0 | 10097 |

Bulunan programlar ve icat edilen parçalar:

```
+: scan[yaz lo(T+(c, lo(x))); taşı T+(hi(x), hi(T+(c, lo(x))))](zip[T+](A, B))
-: scan[yaz lo(T+(x, c)); taşı hi(T+(x, c))](zip[T-](A, B))
*: fold[f1](map[f2](shift(outer[T*](A, B))))
f1(X, Y) = scan[yaz lo(T+(c, lo(x))); taşı T+(hi(x), hi(T+(c, lo(x))))](zip[T+](X, Y))  [+]
f2(X) = scan[yaz lo(T+(c, lo(x))); taşı T+(hi(x), hi(T+(c, lo(x))))](X)  [+]
f3(X, Y) = scan[yaz lo(T+(x, c)); taşı hi(T+(x, c))](zip[T-](X, Y))  [-]
f4(X) = scan[yaz lo(T+(x, c)); taşı hi(T+(x, c))](X)  [-]
f5(X, Y) = fold[f1](map[f2](shift(outer[T*](X, Y))))  [*]
```

## 2. Kütüphane kapalı

Aynı arama, ama çözülen işlerden parça çıkarılmıyor (her iş yalnızca temel dille).

| tur | işlem | sonuç | doğrulayıcı çağrısı | karşı örnek | denenen program |
|---|---|---|---|---|---|
| 1 | + | bulundu | 86 | 1 | 18 |
| 1 | - | bulundu | 165 | 1 | 22 |
| 1 | * | bulunamadı | 6 | 0 | 1106 |
| 1 | / | bulunamadı | 6 | 0 | 1106 |
| 2 | * | bulunamadı | 6 | 0 | 1106 |
| 2 | / | bulunamadı | 6 | 0 | 1106 |

Bulunan: +, -

## 3. Hesaplama kapalı: 12 basamaklı sorular

Bulunan programlar önce 30 sıradan soruda (hesaplama açık) dal olarak sınandı.

Program dalları: * etkin (3 kesin, 0 yanlış); + etkin (3 kesin, 0 yanlış); - etkin (3 kesin, 0 yanlış)

| soru türü | doğru | yanlış | bilmiyorum |
|---|---|---|---|
| toplama | 100 | 0 | 0 |
| çıkarma (a ≥ b) | 100 | 0 | 0 |
| çıkarma (a < b, cevap negatif) | 0 | 0 | 100 |
| çarpma | 100 | 0 | 0 |
| bölme (tam bölünen) | 0 | 0 | 100 |

## 4. Aynı dil, başka bölgeler (sıfırdan, aktarım yok)

Mod 7 doğrulayıcısı yalnızca + ve × işlemlerini mod 7'ye çevirir; çıkarma orada sıradan çıkarmadır (7 tabanında yazılmış).

| bölge | bulunan | doğrulayıcı çağrısı | süre | hesap kapalı 12 basamaklı +, −, ×: doğru / yanlış / bilmiyorum |
|---|---|---|---|---|
| ikili | *, +, - | 190 | 4.4 sn | 60 / 0 / 0 |
| onaltilik | *, +, - | 318 | 0.3 sn | 60 / 0 / 0 |
| mod7 | - | 187 | 0.2 sn | 31 / 0 / 29 |

Toplam süre: 8 sn.
