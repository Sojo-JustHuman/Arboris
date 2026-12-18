# Donanım keşfi: kanallar arası etki ve yerine koyma, 2026-12-18 (v82.59) (TR)

*İngilizcesi aşağıda · English version below.*

Bu, `SURUM_1.md`'deki bir koşulun ölçümü değildir; keşif aklındaki değişikliğin önce/sonra kaydıdır.

**Soru:** bir kanalın başka bir kanala etkisi bulunuyor mu, uydurma oluyor mu, cihaz başladığı değerlerde bırakılıyor mu?

**Komut:** `python -m dal.donanim.olcum_zor capraz 6000000 1000`. Her cihaz başka türden: 2–8 kanal, 0–6 sensör,
0/1'den eksi değerlere ve kaymış ölçeklere kadar aralıklar, rastgele başlangıç değerleri; etki canlı ya da kalıcı.
Geliştirirken 0–299 tohumları kullanıldı; aşağıdaki tohumlara önceden bakılmadı. İki sürüm aynı cihazlarda ölçüldü.

| | v82.58 | v82.59 |
|---|---|---|
| Kanaldan kanala etki (1.604) | 0 (bakmıyordu) | **1.596 (%99,5)** |
| Kanaldan sensöre etki (1.026) | 798 (%77,8) | **1.021 (%99,5)** |
| Yanlış etki | 0 | **0** |
| Başladığı değerde bırakılmayan cihaz (2.000) | 1.769 | **0** |
| Yanlış yere "geri alınamaz" denen kanal | 132 | 32 |
| Etkili cihaz başına ortalama yazma | 101 | 192 |

- **Uydurma:** hiç etkisi olmayan 11.000 cihazda 0.
- **Az bütçe (120 sürme, gerçek cihazdaki sınır):** kanallar arası %99,4, sensör %95,5; yanlış 0.
- **v82.58'in sınavı, yeni tohumlarla** (6200000, 1.000 cihaz): 4.999 etkiden 4.967 (%99,4), yanlış 0, sabit 615/615.
- **Eski taklit cihazlar:** aynı etkiler, aynı test sayıları (9/9/10 bilgisiz, 3 ve 4 biriktirerek).

**Eksikler:**
- Cihazları keşif aklını yazan yazdı; gerçek cihazda denenmedi.
- Yavaş (gecikmeli) etki hâlâ görülmez; sensöre "sabit" denebilir.
- Başka bir kanal çok yavaş (yaklaşık 40 okumadan seyrek) kendiliğinden oynuyorsa, sürülen sağlam kanal "geri
  alınamaz" sayılıp etkisi kaçabilir. Yanlış etki söylenmez (temkinli hata).
- Yalnız yazılabilen, okunamayan kanalın asıl değeri bilinemez; deneme sonrası en alt değere konur.
- Yazma, cihazda değer geri konsa da iz bırakan bir eylemse (ses, ileti gibi) bu geri alınamaz; kanal bunu belli etmez.

---

# Hardware discovery: channel-to-channel effects and putting back, 2026-12-18 (v82.59) (ENG)

This does not measure a condition in `SURUM_1.md`; it is the before/after record of a change in the discovery mind.

**Question:** are effects of one channel on another found, is anything invented, and is the device left at its starting
values?

**Command:** `python -m dal.donanim.olcum_zor capraz 6000000 1000`. Every device is of a different kind: 2–8 channels,
0–6 sensors, ranges from 0/1 to negative and shifted scales, random starting values; effects are live or lasting. Seeds
0–299 were used in development; the seeds below had not been looked at. Both versions were measured on the same devices.

| | v82.58 | v82.59 |
|---|---|---|
| Channel-to-channel effects (1,604) | 0 (did not look) | **1,596 (99.5%)** |
| Channel-to-sensor effects (1,026) | 798 (77.8%) | **1,021 (99.5%)** |
| Wrong effects | 0 | **0** |
| Devices not left at starting values (2,000) | 1,769 | **0** |
| Channels wrongly called "irreversible" | 132 | 32 |
| Average writes per device with effects | 101 | 192 |

- **Invented effects:** 0 on 11,000 devices with none.
- **Small budget (120 drives, the limit on a real device):** channels 99.4%, sensors 95.5%; 0 wrong.
- **The v82.58 exam on new seeds** (6200000, 1,000 devices): 4,967 of 4,999 effects (99.4%), 0 wrong, constants 615/615.
- **Old simulated devices:** same effects, same test counts (9/9/10 first-time, 3 and 4 accumulating).

**Gaps:**
- The devices were written by the author of the discovery mind; not tried on a real device.
- Slow (delayed) effects are still not seen; the sensor may be called "constant".
- If another channel drifts by itself very slowly (less often than about every 40 reads), a sound driven channel may be
  called "irreversible" and its effect missed. No wrong effect is stated (a cautious error).
- The original value of a write-only channel can't be known; it is put at its lowest value after a trial.
- If a write is an action that leaves a trace even when the value is put back (a sound, a message), that can't be
  undone, and the channel doesn't reveal it.
