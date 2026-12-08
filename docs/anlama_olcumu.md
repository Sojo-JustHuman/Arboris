# Anlama modeli: ilk ölçüm

Model: `anlama.dalm`, 10000 adım, 61038 eğitim cümlesi, cihaz cpu, güven eşiği 0.999.

## üretilmiş geliştirme seti (eğitimde görülmemiş söyleyiş aileleri)

| anlayıcı | örnek | doğru | çekimser | yanlış |
|---|---|---|---|---|
| kurallar | 3000 | %94.8 | %5.2 | %0.0 |
| öğrenilmiş model | 3000 | %25.6 | %74.4 | %0.0 |
| kurallar → öğrenilmiş model | 3000 | %94.8 | %5.2 | %0.0 |

## elle yazılmış set (eğitimde ve eşik ayarında kullanılmadı)

| anlayıcı | örnek | doğru | çekimser | yanlış |
|---|---|---|---|---|
| kurallar | 118 | %90.7 | %9.3 | %0.0 |
| öğrenilmiş model | 118 | %28.0 | %72.0 | %0.0 |
| kurallar → öğrenilmiş model | 118 | %91.5 | %8.5 | %0.0 |

### Zincirin niyet başına sonucu

| niyet | örnek | doğru | çekimser | yanlış |
|---|---|---|---|---|
| aciklama | 4 | 4 | 0 | 0 |
| bilinmiyor | 20 | 20 | 0 | 0 |
| duzeltme | 5 | 5 | 0 | 0 |
| genelle | 1 | 1 | 0 | 0 |
| guven | 4 | 3 | 1 | 0 |
| hesap | 60 | 52 | 8 | 0 |
| icat | 2 | 1 | 1 | 0 |
| iddia | 3 | 3 | 0 | 0 |
| kimsin | 1 | 1 | 0 | 0 |
| kip | 4 | 4 | 0 | 0 |
| koken | 2 | 2 | 0 | 0 |
| onay | 4 | 4 | 0 | 0 |
| selam | 2 | 2 | 0 | 0 |
| tesekkur | 2 | 2 | 0 | 0 |
| unut | 1 | 1 | 0 | 0 |
| veda | 1 | 1 | 0 | 0 |
| yetenek | 2 | 2 | 0 | 0 |

### Kural anlayıcının çekimser kaldığı cümlelerde model

“Eşiksiz” sütunu, güven eşiği olmasaydı modelin ne diyeceğini gösterir.

| cümle | doğru niyet | modelin cevabı | sonuç | eşiksiz tahmin |
|---|---|---|---|---|
| şu ikisini toplasana: 45 ve 38 | `{"niyet":"hesap","islem":"+","a":45,"b":38}` | `{"niyet":"bilinmiyor"} (modelin güveni eşiğin altında (%98.6 < %99.9))` | çekimser | yanlış (`{"niyet":"kip","hesap":false,"soru":{"niyet":"hesap","islem":"+","a":45,"b":38}}`) |
| 45'e 38 eklersen kaç olur | `{"niyet":"hesap","islem":"+","a":45,"b":38}` | `{"niyet":"bilinmiyor"} (modelin güveni eşiğin altında (%95.7 < %99.9))` | çekimser | yanlış (`{"niyet":"hesap","islem":"-","a":45,"b":38}`) |
| binden bir çıkarsan kaç kalır | `{"niyet":"hesap","islem":"-","a":1000,"b":1}` | `{"niyet":"bilinmiyor"} (modelin güveni eşiğin altında (%99.3 < %99.9))` | çekimser | doğru (`{"niyet":"hesap","islem":"-","a":1000,"b":1}`) |
| 100'ü 8'e bölersen ne çıkar | `{"niyet":"hesap","islem":"/","a":100,"b":8}` | `{"niyet":"bilinmiyor"} (modelin güveni eşiğin altında (%98.1 < %99.9))` | çekimser | doğru (`{"niyet":"hesap","islem":"/","a":100,"b":8}`) |
| 2'nin 10. kuvveti | `{"niyet":"hesap","islem":"^","a":2,"b":10}` | `{"niyet":"bilinmiyor"} (modelin güveni eşiğin altında (%99.7 < %99.9))` | çekimser | çekimser (`{"niyet":"bilinmiyor"}`) |
| önce 3 ile 4'ü topla sonra 5 ile çarp | `{"niyet":"hesap","ifade":"(3+4)*5"}` | `{"niyet":"bilinmiyor"} (modelin güveni eşiğin altında (%99.0 < %99.9))` | çekimser | çekimser (`{"niyet":"bilinmiyor"}`) |
| bulduğun sayıyı 2 ile çarp | `{"niyet":"hesap","islem":"*","a":"onceki","b":2}` | `{"niyet":"bilinmiyor"} (modelin güveni eşiğin altında (%96.2 < %99.9))` | çekimser | doğru (`{"niyet":"hesap","islem":"*","a":"onceki","b":2}`) |
| peki bunun yarısı? | `{"niyet":"hesap","islem":"/","a":"onceki","b":2}` | `{"niyet":"bilinmiyor"} (modelin güveni eşiğin altında (%89.2 < %99.9))` | çekimser | yanlış (`{"niyet":"hesap","islem":"^","a":"onceki","b":2}`) |
| olmadı, 546 olacaktı | `{"niyet":"duzeltme","deger":546}` | `{"niyet":"duzeltme","deger":546}` | doğru | doğru (`{"niyet":"duzeltme","deger":546}`) |
| 7 çarpı 8 57 eder değil mi | `{"niyet":"guven","soru":{"niyet":"hesap","islem":"*","a":7,"b":8}}` | `{"niyet":"bilinmiyor"} (modelin güveni eşiğin altında (%87.4 < %99.9))` | çekimser | yanlış (`{"niyet":"iddia","islem":"*","a":7,"b":8,"deger":57}`) |
| toplamayı kendin keşfet | `{"niyet":"icat"}` | `{"niyet":"bilinmiyor"} (modelin güveni eşiğin altında (%19.6 < %99.9))` | çekimser | çekimser (`{"niyet":"bilinmiyor"}`) |
