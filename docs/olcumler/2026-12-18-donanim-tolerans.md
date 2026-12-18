# Donanım keşfi: toleranslı etkiler, 2026-12-18 (v82.58) (TR)

*İngilizcesi aşağıda · English version below.*

Bu, `SURUM_1.md`'deki bir koşulun ölçümü değildir; keşif aklındaki değişikliğin önce/sonra kaydıdır.

**Soru:** ölçeği farklı, eşikli, gürültülü etkiler görülüyor mu ve bu sırada **olmayan etki uyduruluyor mu**?

**Komut:** `python -m dal.donanim.olcum_zor 2000000 1000`. Rastgele taklit cihazlar (5 çıkış, 8 sensör; `taklit_zor.py`).
Geliştirirken 0–3999 tohumları kullanıldı. 900000 takımında bir biçim hatası görüldü (gürültülü eğriye "orantılı"
denmişti) ve ölçüt sıkıldı; bu yüzden aşağıdaki sayılar sonradan seçilen, hiç bakılmamış tohumlarladır.

| | v82.57 | v82.58 |
|---|---|---|
| Bulunan gerçek etki (1.000 cihaz, 4.984 etki) | 0 | **4.945 (%99,2)** |
| Yanlış etki (aynı cihazlarda) | 0 | **0** |
| Biçimi yanlış söylenen | – | 0 |
| Tanınan sabit sensör (669) | 0 | **669** |
| Yanlış yere "sabit" denen | 0 | 0 |
| Hiç etkisi olmayan cihazlarda uydurulan etki | 0 / 1.000 cihaz | **0 / 10.000 cihaz** |
| Cihaz başına ortalama yazma | 14 | 292 |

**Gürültüye gömülü etki** (gürültü ±8, 300'er cihaz): etki 8 iken %2, 12 iken %12, 16 iken %42, 24 iken %92, 32 iken
%100 bulundu. Bulunmayanların hepsi "belirsiz" kaldı; yanlış kanal gösterilmedi.

**Neden uydurmuyor:** aday, yeni ölçümle, n gerçek ve n boş denemenin rastgele karışımıyla sınanır; her gerçek deneme
her boş denemeden ayrılmalıdır. Sensör bize bağlı değilse bunun olasılığı en çok 1/C(2n,n)'dir. n, bir cihazın bütün
adayları için toplam rastlantı payı binde biri geçmeyecek biçimde seçilir. (Pay yüzde bir iken 4.000 etkisiz cihazın
5'inde uydurma görüldü; bu yüzden binde bire indirildi.)

**Eski taklit cihazlar** (örnek cihaz, Kutu A/A2/B): aynı etkiler, aynı türler, yanlış 0. Tek fark: bilgisiz keşif
"sabit" demeden önce bir test daha yapıyor (8 → 9, 9 → 10). Biriktirerek keşif değişmedi (3 ve 4).

**Eksikler:**
- Bu cihazları keşif aklını yazan kişi yazdı; gerçek cihaz başka türlü zor olabilir. Gerçek cihazda denenmedi.
- Sensör etkiyi geç gösteriyorsa (ısınma gibi) bugün görülmez, hatta sensöre "sabit" denebilir.
- 300 denemenin 9'unda, yavaş değişen sensör yüzünden sağlam bir kanal da "geri alınamaz" sayıldı (temkinli hata).
- Kanıt çok yazma ister. Gerçek cihazda sınır 120 sürmedir; dolunca kalanlar "belirsiz" bırakılır.

---

# Hardware discovery: tolerant effects, 2026-12-18 (v82.58) (ENG)

This does not measure a condition in `SURUM_1.md`; it is the before/after record of a change in the discovery mind.

**Question:** are effects with their own scale, a threshold or noise seen, and are **non-existent effects invented**?

**Command:** `python -m dal.donanim.olcum_zor 2000000 1000`. Random simulated devices (5 outputs, 8 sensors;
`taklit_zor.py`). Seeds 0–3999 were used in development. The 900000 set showed one shape error (a noisy curve called
"proportional") and the criterion was tightened, so the numbers below use seeds chosen afterwards and never looked at.

| | v82.57 | v82.58 |
|---|---|---|
| Real effects found (1,000 devices, 4,984 effects) | 0 | **4,945 (99.2%)** |
| Wrong effects (same devices) | 0 | **0** |
| Wrong shape stated | – | 0 |
| Constant sensors recognised (669) | 0 | **669** |
| Wrongly called "constant" | 0 | 0 |
| Effects invented on devices with none | 0 / 1,000 devices | **0 / 10,000 devices** |
| Average writes per device | 14 | 292 |

**Effects buried in noise** (noise ±8, 300 devices each): found 2% at size 8, 12% at 12, 42% at 16, 92% at 24, 100% at
32. All the missed ones stayed "uncertain"; no wrong channel was named.

**Why it doesn't invent:** a candidate is tested on new measurements with n real and n empty trials in random order;
every real trial must separate from every empty one. If the sensor isn't connected to us, the chance is at most
1/C(2n,n). n is chosen so the total chance for all candidates of a device stays under one in a thousand. (At one in a
hundred, 5 of 4,000 effect-free devices showed an invented effect, so it was lowered.)

**Old simulated devices** (sample device, Box A/A2/B): same effects, same types, 0 wrong. The only difference: a
first-time discovery runs one more test before saying "constant" (8 → 9, 9 → 10). Accumulating discovery is unchanged
(3 and 4).

**Gaps:**
- These devices were written by the same author as the discovery mind; a real device may be hard in other ways. Not
  tried on a real device.
- If a sensor shows an effect late (such as heating), it isn't seen today, and the sensor may even be called "constant".
- In 9 of 300 trials a slowly changing sensor caused a sound channel to be called "irreversible" too (a cautious error).
- Proof needs many writes. On a real device the limit is 120 drives; when it runs out, the rest stay "uncertain".
