# A3 ikinci deneyi: yöntem keşfi ve bağımlılık takibi

## Bölüm 1: Keşif

Hazırlık (tablolar ve toplama yönteminin kanıtı): 156 gerçek hesap.

### '*' için 16 aday plan (40 deneme sorusu, 40 gerçek hesap, 120 plan denemesi)

| Plan (bölme / konum / birleştirme) | Sonuç | Kesin | Yanlış | Uygulanamadı |
| --- | --- | --- | --- | --- |
| capraz/kaydir/sutun | kararli | 40 | 0 | 0 |
| capraz/kaydir/topla | kararli | 40 | 0 | 0 |
| sol/kaydir/sutun | etkin | 10 | 0 | 30 |
| sol/kaydir/topla | etkin | 10 | 0 | 30 |
| capraz/kaydir/carp | aday | 0 | 0 | 40 |
| capraz/kaydirma/carp | aday | 0 | 0 | 40 |
| sag/kaydir/carp | aday | 0 | 0 | 40 |
| sag/kaydir/sutun | aday | 0 | 0 | 40 |
| sag/kaydir/topla | aday | 0 | 0 | 40 |
| sag/kaydirma/carp | aday | 0 | 0 | 40 |
| sag/kaydirma/sutun | aday | 0 | 0 | 40 |
| sag/kaydirma/topla | aday | 0 | 0 | 40 |
| sol/kaydir/carp | aday | 0 | 0 | 40 |
| sol/kaydirma/carp | aday | 0 | 0 | 40 |
| capraz/kaydirma/sutun | yasak | 0 | 2 | 0 |
| capraz/kaydirma/topla | yasak | 0 | 2 | 0 |
| hizali/kaydir/carp | yasak | 0 | 2 | 11 |
| hizali/kaydir/sutun | yasak | 0 | 2 | 0 |
| hizali/kaydir/topla | yasak | 0 | 2 | 0 |
| hizali/kaydirma/carp | yasak | 0 | 2 | 11 |
| hizali/kaydirma/sutun | yasak | 0 | 2 | 0 |
| hizali/kaydirma/topla | yasak | 0 | 2 | 0 |
| sol/kaydirma/sutun | yasak | 0 | 2 | 3 |
| sol/kaydirma/topla | yasak | 0 | 2 | 3 |

### '/' için 16 aday plan (40 deneme sorusu, 40 gerçek hesap, 0 plan denemesi)

| Plan (bölme / konum / birleştirme) | Sonuç | Kesin | Yanlış | Uygulanamadı |
| --- | --- | --- | --- | --- |
| capraz/kaydir/carp | aday | 0 | 0 | 40 |
| capraz/kaydir/sutun | aday | 0 | 0 | 40 |
| capraz/kaydir/topla | aday | 0 | 0 | 40 |
| capraz/kaydirma/carp | aday | 0 | 0 | 40 |
| capraz/kaydirma/sutun | aday | 0 | 0 | 40 |
| capraz/kaydirma/topla | aday | 0 | 0 | 40 |
| hizali/kaydir/carp | aday | 0 | 0 | 40 |
| hizali/kaydir/sutun | aday | 0 | 0 | 40 |
| hizali/kaydir/topla | aday | 0 | 0 | 40 |
| hizali/kaydirma/carp | aday | 0 | 0 | 40 |
| hizali/kaydirma/sutun | aday | 0 | 0 | 40 |
| hizali/kaydirma/topla | aday | 0 | 0 | 40 |
| sag/kaydir/carp | aday | 0 | 0 | 40 |
| sag/kaydir/sutun | aday | 0 | 0 | 40 |
| sag/kaydir/topla | aday | 0 | 0 | 40 |
| sag/kaydirma/carp | aday | 0 | 0 | 40 |
| sag/kaydirma/sutun | aday | 0 | 0 | 40 |
| sag/kaydirma/topla | aday | 0 | 0 | 40 |
| sol/kaydir/carp | aday | 0 | 0 | 40 |
| sol/kaydir/sutun | aday | 0 | 0 | 40 |
| sol/kaydir/topla | aday | 0 | 0 | 40 |
| sol/kaydirma/carp | aday | 0 | 0 | 40 |
| sol/kaydirma/sutun | aday | 0 | 0 | 40 |
| sol/kaydirma/topla | aday | 0 | 0 | 40 |

### Keşfedilen yöntemle test (doğrulayıcı kapalı)

| İşlem | Test | Kapsam | Doğruluk |
| --- | --- | --- | --- |
| * | 2 basamak | 100% | 100% |
| * | 4 basamak | 100% | 100% |
| * | 8 basamak | 100% | 100% |
| * | 12 basamak | 100% | 100% |
| / | 2 basamak | 0% | — |
| / | 4 basamak | 0% | — |
| / | 8 basamak | 0% | — |
| / | 12 basamak | 0% | — |

## Bölüm 2: Bozulma (7 × 8 = 57)

Keşiften sonra çarpım tablosundaki tek bir olgu bozuldu. Sistem 300 çarpma sorusuyla çalışmaya devam etti; soruların %5'i rastgele denetlendi.

| Bağımlılık takibi | Yanlış cevap | İlk tespit (soru no) | Tespitten sonra yanlış | Ek gerçek hesap |
| --- | --- | --- | --- | --- |
| kapalı | 58 / 300 | 7 | 56 | 16 |
| açık | 2 / 300 | 7 | 0 | 49 |

