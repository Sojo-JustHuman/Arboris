# Geç görünen etkiler: beklemeden ve bekleyerek (v82.63)

Her satır 400 rastgele taklit cihaz, tohum 8200000'den başlayarak (geliştirmede 8000000'den 40 cihaz kullanıldı;
kayma ölçütü sonradan, sahte karttaki bir kaçırma yüzünden düzeltildi ve bu ölçüm son kodla yinelendi).
Sensörler etkiye en çok yazılan zaman sabitiyle, yavaş yavaş varır. Saat sanaldır. Yöntem:
`python -m dal.donanim.olcum_yavas 400 8200000`.

| Zaman sabiti (en çok) | Beklemeden | Bekleyerek | Yanlış etki | Cihaz başına süre |
|---|---|---|---|---|
| 0,011 sn | 1450 / 2027 | 1926 / 2027 | 0 | 348 sn |
| 0,5 sn | 357 / 2027 | 1773 / 2027 | 0 | 482 sn |
| 2 sn | 257 / 2027 | 1723 / 2027 | 0 | 667 sn |

Etkisiz 400 cihazın her ayarında (bekleyerek ve beklemeden) uydurulan etki 0. Yerine konmayan cihaz 0.

Sınırlar: bunlar taklit cihazlardır. Pencereden (en çok 8 sn, çok kanalda daha kısa) geç görünen etki kaçar.
Kendiliğinden sürekli kayan sensör gecikme ölçüsü olmadığı için, yalnız öyle bir sensöre görünen yavaş etki de
kaçabilir. Bekleme ilk keşfi uzatır.

---

# Late effects: without and with waiting (v82.63)

Each row: 400 random simulated devices, seeds from 8200000 (development used 40 devices from 8000000;
the drift rule was fixed later because of a miss on the simulated board, and this run was repeated with the final code). Sensors approach
the effect with at most the given time constant; the clock is virtual. Reproduce with
`python -m dal.donanim.olcum_yavas 400 8200000`.

| Time constant (max) | No waiting | Waiting | False effects | Time per device |
|---|---|---|---|---|
| 0.011 s | 1450 / 2027 | 1926 / 2027 | 0 | 348 s |
| 0.5 s | 357 / 2027 | 1773 / 2027 | 0 | 482 s |
| 2 s | 257 / 2027 | 1723 / 2027 | 0 | 667 s |

On 400 devices without effects, invented effects: 0 in every setting. Devices left changed: 0.

Limits: these are simulated devices. Effects later than the window (at most 8 s, shorter with many channels) are missed,
and so may be slow effects seen only by a sensor that drifts by itself. Waiting makes discovery longer.
