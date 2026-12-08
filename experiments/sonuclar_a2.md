# A2 kapı deneyi: sıralı öğrenmede unutma ve genelleme

Doğruluk ölçütü: göreli hata ≤ %2. Dal test sırasında doğrulayıcıyı kullanamaz; cevap veremediğinde "bilmiyorum" der. *Kapsam* = cevap verilen oran, *doğruluk (genel)* = bilmiyorum'lar yanlış sayılarak.

## Aşama 1: '+' öğrenildi (460 soru, 216 gerçek hesap)

| Görev | Test | YSA-sıralı | YSA-tekrar | Dal kapsam | Dal doğruluk (cevaplananlar) | Dal doğruluk (genel) | Dal kesin oranı |
| --- | --- | --- | --- | --- | --- | --- | --- |
| + | görülen | 99% | 99% | 100% | 100% | 100% | 100% |
| + | ara değer | 100% | 100% | 95% | 100% | 95% | 100% |
| + | dış değer | 0% | 0% | 0% | — | 0% | — |

## Aşama 2: '*' öğrenildi (460 soru, 198 gerçek hesap)

| Görev | Test | YSA-sıralı | YSA-tekrar | Dal kapsam | Dal doğruluk (cevaplananlar) | Dal doğruluk (genel) | Dal kesin oranı |
| --- | --- | --- | --- | --- | --- | --- | --- |
| + | görülen | 0% | 98% | 100% | 100% | 100% | 100% |
| + | ara değer | 0% | 100% | 95% | 100% | 95% | 100% |
| + | dış değer | 0% | 0% | 0% | — | 0% | — |
| * | görülen | 91% | 85% | 100% | 100% | 100% | 100% |
| * | ara değer | 91% | 83% | 91% | 100% | 91% | 100% |
| * | dış değer | 0% | 0% | 0% | — | 0% | — |

## Aşama 3: '/' öğrenildi (460 soru, 406 gerçek hesap)

| Görev | Test | YSA-sıralı | YSA-tekrar | Dal kapsam | Dal doğruluk (cevaplananlar) | Dal doğruluk (genel) | Dal kesin oranı |
| --- | --- | --- | --- | --- | --- | --- | --- |
| + | görülen | 0% | 97% | 100% | 100% | 100% | 100% |
| + | ara değer | 0% | 97% | 95% | 100% | 95% | 100% |
| + | dış değer | 0% | 0% | 0% | — | 0% | — |
| * | görülen | 0% | 77% | 100% | 100% | 100% | 100% |
| * | ara değer | 0% | 79% | 91% | 100% | 91% | 100% |
| * | dış değer | 0% | 0% | 0% | — | 0% | — |
| / | görülen | 65% | 38% | 100% | 100% | 100% | 100% |
| / | ara değer | 62% | 32% | 52% | 100% | 52% | 100% |
| / | dış değer | 0% | 0% | 0% | — | 0% | — |

## Unutma kontrolü

Dal'ın ilk ölçümden sonra herhangi bir görev/test setinde doğruluğu düştü mü: **hayır, hiçbir düşüş yok.**

## Öğrenilen birleştirme kuralları

| İşlem | Eksen | Durum | Kesin | Yaklaşık | Yanlış |
| --- | --- | --- | --- | --- | --- |
| * | 0 | etkin | 4 | 0 | 0 |
| * | 1 | etkin | 3 | 0 | 0 |
| + | 0 | etkin | 3 | 0 | 0 |
| + | 1 | etkin | 3 | 0 | 0 |
| / | 0 | etkin | 3 | 0 | 0 |
| / | 1 | etkin | 0 | 6 | 2 |
