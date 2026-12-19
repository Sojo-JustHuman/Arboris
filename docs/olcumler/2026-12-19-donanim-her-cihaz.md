# Yalnızca yazınca bildiren sensörler (v82.65)

Bazı cihazlarda (örneğin Bluetooth) sensör dokunmadan bakınca hep aynı değeri gösterir, yalnızca bir şey yazılınca
yenisini bildirir. Gürültüsü böylece gizli kalıyor, keşif de parçayı yanlışlıkla "geri alınamaz" sayıyordu. Artık
keşif başlarken değeri değiştirmeyen beş yazma yapıp gürültüyü baştan görüyor.

Ölçüm `dal.donanim.olcum_zor` (`olc_zor` ve `olc_capraz`, `ayarlar_arasi=True, tolerans_butce=1500`); taklit cihazlar.

| Küme | Etki | v82.64 | v82.65 |
|---|---|---|---|
| Yalnızca yazınca bildiren, 100 cihaz (tohum 8700000) | kanal → kanal | 45 / 161 | 143 / 161 |
| aynı | kanal → sensör | 6 / 86 | 69 / 86 |
| Eski çapraz cihazlar, 600 (tohum 8800000) | kanal → kanal | 955 / 960 | 959 / 960 |
| aynı | kanal → sensör | 610 / 615 | 614 / 615 |
| Eski zor cihazlar, 400 (tohum 8800000) | kanal → sensör | 2010 / 2021 | 2015 / 2021 |

Her satırda yanlış etki 0, etkisiz cihazlarda uydurma 0, yerine konmayan cihaz 0.

Sınırlar: tohum 8700000 kümesi düzeltme sırasında da görüldü; yeni kümeler 8800000'dir. Bu tür sensörlerde her beş
etkiden biri hâlâ kaçıyor ve 100 cihazda 99 kanal yersiz yere "geri alınamaz" sayılıyor. Gerçek Bluetooth cihazında
denenmedi.

---

# Sensors that report only after a write (v82.65)

On some devices (Bluetooth, for example) a sensor keeps showing the same value while nothing is touched and reports a new
one only after a write. Its noise stayed hidden, and discovery wrongly called the part "irreversible". Discovery now
starts with five writes that change nothing, so it sees the noise first.

Measured with `dal.donanim.olcum_zor` (`olc_zor` and `olc_capraz`, `ayarlar_arasi=True, tolerans_butce=1500`) on simulated
devices.

| Set | Effect | v82.64 | v82.65 |
|---|---|---|---|
| Report only after a write, 100 devices (seed 8700000) | channel → channel | 45 / 161 | 143 / 161 |
| same | channel → sensor | 6 / 86 | 69 / 86 |
| Earlier cross devices, 600 (seed 8800000) | channel → channel | 955 / 960 | 959 / 960 |
| same | channel → sensor | 610 / 615 | 614 / 615 |
| Earlier hard devices, 400 (seed 8800000) | channel → sensor | 2010 / 2021 | 2015 / 2021 |

In every row: false effects 0, invented effects on devices without effects 0, devices not put back 0.

Limits: the seed 8700000 set was also seen while fixing; 8800000 is fresh. With such sensors about one effect in five is
still missed, and 99 channels on 100 devices are wrongly called irreversible. Not tried on a real Bluetooth device.
