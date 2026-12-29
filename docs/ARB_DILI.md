# Arboris dili: kural sayfası

Bu sayfa dilin yazım kurallarıdır. Her kuralın doğru ve yanlış örneği vardır. Bir satırın tek bir okunuşu olur. Motor bu sayfanın tamamını henüz çalıştırmaz; bugün `yaz`, değerler, hesap, değişkenler, `eğer`, `belirsiz`, fonksiyonlar, `yol` ve `dokunuş` çalışır; döngüler, `özellik` ve `izin` gibi ötekiler "henüz yapılmadı" der.

`arb doğru` bloklarındaki her şey geçerlidir. Her `arb yanlış` bloğunda hata vardır; açıklaması `#` satırındadır.

**Kısa ve uzun yazım.** Bazı parçaların bir de kısa yazımı vardır (bölüm 11, 13, 16, 17). Kısa ve uzun yazım **aynı ağacı** verir: hız, iz, `gerekir`, `örnek` ve fonksiyona bakma ikisinde de aynıdır.

## 1. Kelimeler

Her kelimenin Türkçe ve İngilizce yazımı vardır. İkisi aynı program ağacını verir. Kelimeler küçük harfle yazılır. Anahtar kelimeler ve hazır fonksiyon adları, iki dilde de, değişken ya da fonksiyon adı olamaz.

### Anahtar kelimeler

| Türkçe | İngilizce | Söz dizimi (TR) | Söz dizimi (EN) |
|---|---|---|---|
| `yaz` | `print` | `yaz ifade` | `print ifade` |
| `eğer` | `if` | `eğer koşul:` | `if koşul:` |
| `değilse` | `else` | `değilse:` ve `değilse eğer koşul:` | `else:` ve `else if koşul:` |
| `her` | `for` | `her ad dizi içinde:` ya da `her ad dizi:` | `for ad in dizi:` |
| `içinde` | `in` | (`her` satırının sonu) | (`for` satırında) |
| `adım` | `step` | `her ad a..b adım k içinde:` | `for ad in a..b step k:` |
| `sürece` | `while` | `koşul sürece:` | `while koşul:` |
| `çık` | `break` | `çık` | `break` |
| `atla` | `continue` | `atla` | `continue` |
| `fonksiyon` | `function` | `fonksiyon ad(girdiler) -> tür:` | `function ad(girdiler) -> tür:` |
| `dön` | `return` | `dön ifade` | `return ifade` |
| `gerekir` | `requires` | `gerekir: koşul` | `requires: koşul` |
| `örnek` | `example` | `örnek: girdiler -> sonuç` | `example: girdiler -> sonuç` |
| `özellik` | `property` | `özellik: koşul` | `property: koşul` |
| `izin` | `allow` | `izin: dosya` | `allow: file` |
| `doğru` | `true` | değer | değer |
| `yanlış` | `false` | değer | değer |
| `boş` | `none` | değer | değer |
| `belirsiz` | `unknown` | değer | değer |
| `belirsizse` | `unsure` | `belirsizse:` | `unsure:` |
| `ve` | `and` | `a ve b` | `a and b` |
| `veya` | `or` | `a veya b` | `a or b` |
| `değil` | `not` | `değil a` | `not a` |

### Hazır fonksiyonlar

| Türkçe | İngilizce | Ne yapar |
|---|---|---|
| `uzunluk` | `length` | metnin ya da listenin uzunluğu |
| `topla` | `sum` | sayı listesinin toplamı |
| `ekle` | `append` | sonuna eleman eklenmiş **yeni** liste |
| `süz` | `filter` | listenin koşula uyan elemanları, **yeni** liste |
| `eşle` | `map` | her elemandan hesaplanan değerler, **yeni** liste |
| `büyük_harf` | `upper` | Türkçe kurallarla büyük harf |
| `küçük_harf` | `lower` | Türkçe kurallarla küçük harf |
| `yakın` | `close` | iki sayı yuvarlama payı içinde eşit mi |
| `belirsiz_mi` | `is_unknown` | değer `belirsiz` mi; sonucu hep `doğru` ya da `yanlış` |
| `nereden` | `origin` | bir değişkenin değeri nereden geldi |
| `yol` | `path` | değer hangi işlemlerden geçerek çıktı, işleçlerle |
| `dokunuş` | `touches` | hazır bir fonksiyon girdisine ne yaptı |
| `sırala` | `sort` | sayıların küçükten büyüğe dizildiği **yeni** liste |
| `fonksiyon_bilgisi` | `function_info` | bir fonksiyonun girdisi, çıktısı, şartları, örnekleri, adımları |
| `fonksiyon_ara` | `find_function` | girdi ve çıktı türüne göre fonksiyon arama |

### Tür adları

Tür adları yalnız `:` ve `->` sonrasında tür anlamı taşır. Anahtar kelime değildir: `sayı`, `metin`, `liste` değişken adı olabilir. (`boş` / `none` ayrıca bir değer kelimesidir, ad olamaz.)

| Türkçe | İngilizce |
|---|---|
| `sayı` | `number` |
| `metin` | `text` |
| `mantık` | `bool` |
| `liste` | `list` |
| `boş` | `none` |

```arb doğru
sayı = 5
list = [1, 2]
```

```arb yanlış
# "if" İngilizce anahtar kelimedir, Türkçe programda da ad olamaz
if = 5
```

## 2. Dosya, satır, açıklama

Dosya UTF-8'dir, uzantısı `.arb`. Bir satırda bir komut bulunur; `;` yoktur. `(` ya da `[` açıkken komut alt satırda sürer; süren satırların girintisi serbesttir, sekme yine yasaktır. Kapanmayan parantezin hatası açıldığı yeri gösterir. `#` işaretinden satır sonuna kadar açıklamadır (metnin içindeki `#` açıklama değildir). `python -m dal.arb program.arb --kelimeler` (`--words`) dosyanın parçalara ayrılmış hâlini gösterir.

```arb doğru
# notlar
x = 1  # ilk değer
yaz "# bu bir metin"
notlar = [
    70, 85,
    100
]
```

```arb yanlış
# noktalı virgül yok
x = 1; y = 2
```

## 3. Adlar

Harf, rakam ve `_` içerir; rakamla başlamaz. Tek başına `_` ad değildir (bölüm 16). Harfler: `a-z`, `A-Z`, `ç ğ ı ö ş ü Ç Ğ İ Ö Ş Ü â î û Â Î Û`. Büyük ve küçük harf ayrıdır: `İlk` ile `ilk` farklı adlardır.

```arb doğru
İlk = 1
ığdır = 2
sayılar_2 = [3]
```

```arb yanlış
# ad rakamla başlayamaz
2sayı = 1
```

## 4. Sayılar

Tek bir sayı türü vardır. `12` ve `3.5` gibi yazılır. Ondalık ayırıcı noktadır; noktanın iki yanında da rakam olur. Binlik ayırıcı yoktur.

Tam sayılar sınırsız büyüklükte ve kesindir. Ondalıklı sayılar işlemcinin kendi 64 bitlik ondalık sayısıdır; hız için böyledir. İki tam sayının bölümü tam çıkıyorsa sonuç kesin tam sayıdır (`6 / 3` = `2`). Değeri tam olan ondalıklı sayı (`2.0`) tam sayı istenen yerde kullanılabilir.

**`0.1 + 0.2` kararı:** sonuç `0.30000000000000004` basılır ve `0.1 + 0.2 == 0.3` yanlıştır. Ondalıklı sonuçlar `yakın(a, b)` ile karşılaştırılır: fark, büyük olanın milyarda birini ya da 0.000000000001'i aşmıyorsa doğrudur. Para gibi kesin onluk hesap için ayrı bir tür sonraki haftalara bırakıldı.

Ondalıklı sonuç sığmayacak kadar büyürse hata verilir; "sonsuz" ya da "sayı değil" diye bir değer oluşmaz. Basarken değeri geri veren en kısa yazım kullanılır, gereksiz sıfır konmaz (`2.50` yerine `2.5`). Üslü gösterim (`1e5`) yazılmaz ve basılmaz.

```arb doğru
yaz yakın(0.1 + 0.2, 0.3)
yaz 1000000
```

```arb yanlış
# noktadan önce rakam gerekir
x = .5
```

## 5. Metinler

Yalnız çift tırnak. Metin açıldığı satırda kapanır. Kaçışlar: `\"` `\\` `\n` `\t` `\{` `\}`.

`{ifade}` metnin içine değer koyar. Süslü parantezin içine tırnak ve süslü parantez yazılamaz. Düz süslü parantez için `\{` ve `\}` kullanılır.

```arb doğru
ad = "Ada"
yaz "{ad} merhaba"
yaz "küme: \{1, 2\}"
```

```arb yanlış
# tırnak kapanmamış
yaz "merhaba
```

## 6. Değerler ve `yaz`

`doğru`/`true`, `yanlış`/`false`, `boş`/`none`. `yaz` tek bir ifade alır ve satır yazar. Değerler programın yazıldığı dilden bağımsız olarak Türkçe basılır (`doğru`, `yanlış`, `boş`). Listeler `[1, 2, 3]` biçiminde, liste içindeki metinler tırnaklı basılır.

Metin tek başına basılınca olduğu gibi yazılır; liste içinde çift tırnaklı ve `\"`, `\\`, `\n`, `\t` kaçışlıdır. Değeri tam olan ondalıklı sayı kesirsiz basılır (`2.0` → `2`, `-0.0` → `0`).

**Yakalama:** motoru kullanan program (Arboris) yazılanları ekrana göndermeden alabilir: `dal.arb.calistirici.calistir(kaynak)` satırları liste olarak verir; `yaz=` verilirse her satır ona gider. Hata çıkarsa o ana kadar yazılanlar hatanın `cikti` alanındadır.

```arb doğru
yaz doğru
print none
yaz ""
```

```arb yanlış
# yaz bir ifade ister
yaz
```

**`belirsiz`** (`unknown`) "bilmiyorum" demektir. `boş`tan farklıdır: `boş` "değer yok", `belirsiz` "değer var ama bilinmiyor". Hiçbir yerde sessizce `doğru`, `yanlış` ya da 0 sayılmaz:

| Nerede | Ne olur |
|---|---|
| Hesap, birleştirme, karşılaştırma | Bir yan belirsizse sonuç `belirsiz`. Öteki yandaki hata (0'a bölme, yanlış tür) yine hatadır |
| `ve`, `veya`, `değil` | Sonuç öteki yandan kesinse bilinir: `yanlış ve belirsiz` = `yanlış`, `doğru veya belirsiz` = `doğru`. Değilse `belirsiz` |
| `eğer` koşulu | `belirsizse` kolu çalışır; kol yoksa program durur (bölüm 12) |
| `sürece` koşulu, `süz` koşulu, `gerekir`, liste sırası, aralık ucu, `adım` | Program durur ve hangi değerin belirsiz olduğunu söyler |
| `yaz` ve `"{x}"` | `belirsiz` yazılır |
| Listeler | Eleman olabilir. `uzunluk` onu da sayar, `ekle` ekler; `topla` ise `belirsiz` verir |
| Listelerin `==` karşılaştırması | Uzunlukları ya da bilinen bir elemanları farklıysa `yanlış`, yoksa `belirsiz` |
| Öteki hazır fonksiyonlar | Girdi belirsizse sonuç `belirsiz`; `sırala`da tek belirsiz eleman da yeter |
| Kendi fonksiyonlarınız | Öteki değerler gibi girdi ve sonuç olabilir |
| Türü yazılmış değişken, girdi, çıktı | Her türe konabilir: `yaş: sayı = belirsiz` |

Bir değerin belirsiz olup olmadığı `belirsiz_mi(x)` ile sorulur. `x == belirsiz` ve `x != belirsiz` yazım hatasıdır, çünkü sonuçları hep `belirsiz` olurdu. `nereden(x)` belirsizliğin ilk nereden geldiğini de gösterir.

```arb doğru
yaş: sayı = belirsiz
yaz yaş + 5
yaz belirsiz_mi(yaş)
print is_unknown(yaş)
```

```arb yanlış
# belirsiz mi diye belirsiz_mi(yaş) ile sorulur
yaz yaş == belirsiz
```

## 7. Değişken

`ad = ifade` değişkeni kurar ya da değiştirir. Tür yazmak isteğe bağlıdır: `ad: tür = ifade`. Türü yazılan değişkene sonra başka tür verilemez. `x += 1`, `x = x + 1` demektir; `-=`, `*=` ve `/=` de aynı biçimde çalışır ve aynı ağacı verir. Tanımlanmamış ad hatadır ve en yakın ad önerilir.

`nereden(ad)` (`origin`) değerin hangi satırda, hangi değerlerden oluştuğunu metin olarak verir. İçine yalnız bir değişken adı yazılır.

```arb doğru
x = 5
y: sayı = x + 1
y += 2
yaz nereden(y)
```

```arb yanlış
# atamanın solunda ad olmalı
5 = x
```

## 8. Hesap

| Öncelik (yüksekten düşüğe) | İşleç | Not |
|---|---|---|
| 1 | `( )`, çağrı, `liste[i]` | |
| 2 | `**` | üs; sağdan bağlanır: `2 ** 3 ** 2` = `2 ** 9` |
| 3 | tek `-` | `-2 ** 2` = `-4`; `2 ** -1` = `0.5` |
| 4 | `*` `/` `//` `%` | `/` bölme, `//` tam bölme (aşağı yuvarlar), `%` kalan (bölenin işaretini alır) |
| 5 | `+` `-` | `+` iki sayıyı toplar ya da iki metni birleştirir |
| 6 | `== != < > <= >=` | |
| 7 | `değil` | |
| 8 | `ve` | |
| 9 | `veya` | |

Sıfıra bölme hatadır. Sayı ile metin toplanamaz; metne sayı koymak için `"{x}"` kullanılır.

```arb doğru
yaz (2 + 3) * 4
yaz -7 // 2
yaz "a" + "b"
```

```arb yanlış
# işlecin sağı eksik
yaz 2 +
```

## 9. Karşılaştırma ve mantık

`==` ve `!=` her değerle kullanılır; türleri farklı değerler eşit değildir. `<` `>` `<=` `>=` yalnız iki sayı arasındadır. Karşılaştırmalar zincirlenmez. `ve`, `veya`, `değil` yalnız `doğru`/`yanlış` ve `belirsiz` alır (bölüm 6). `ve` solu yanlışsa, `veya` solu doğruysa sağ taraf çalıştırılmaz.

```arb doğru
yaz 1 < x ve x < 10
yaz değil (a veya b)
```

```arb yanlış
# zincir yok: "1 < x ve x < 10" yazılır
yaz 1 < x < 10
```

## 10. Metin işlemleri

`+` birleştirir, `uzunluk` harf sayısını verir. `büyük_harf` ve `küçük_harf` (İngilizce yazımları `upper`, `lower` da) Türkçe kuralı uygular: `i` ↔ `İ`, `ı` ↔ `I`.

```arb doğru
yaz büyük_harf("ışık izi")
yaz uzunluk("ığdır")
yaz "toplam: {a + b}"
```

```arb yanlış
# süslü parantez kapanmamış
yaz "toplam: {a + b"
```

## 11. Bloklar

`eğer`, `değilse`, `belirsizse`, `her`, `sürece` ve `fonksiyon` satırları `:` ile biter ve altlarında blok açılır. Blok her düzeyde tam 4 boşluk içeridedir. Satır başında sekme yasaktır. Boş blok olmaz.

**Kısa yazım:** blok tek bir komutsa `:` işaretinden sonra aynı satıra yazılabilir. Bu komut atama, `yaz`, `çık`, `atla`, `dön` ya da fonksiyon çağrısı olur; blok açan bir satır olamaz. Aynı satıra komut yazıldıysa altına blok açılmaz. `değilse` ve `belirsizse` yine kendi satırındadır.

Boş satır ve yalnız açıklama olan satır bloğu etkilemez.

```arb doğru
eğer x > 0:
    yaz "artı"
eğer x > 0: yaz "artı"
değilse: yaz "artı değil"
```

```arb yanlış
# tek satırda ikinci blok açılamaz
eğer x > 0: eğer x < 9: yaz x
```

```arb yanlış
# satır başında 4 değil 2 boşluk
eğer x > 0:
  yaz "artı"
```

## 12. `eğer` / `değilse eğer` / `değilse`

`değilse` satırları ait oldukları `eğer` ile aynı hizadadır. Koşul `doğru`, `yanlış` ya da `belirsiz` olmalıdır.

**`belirsizse:`** (`unsure:`) isteğe bağlı, tek ve en son koldur; `değilse` olmadan da yazılabilir. Koşullara sırayla bakılır: biri `belirsiz` çıkarsa sonrakilere bakılmaz, `belirsizse` kolu çalışır. Kol yoksa program durur ve hangi değerin belirsiz olduğunu söyler; `değilse` koluna girilmez.

```arb doğru
eğer n >= 85:
    yaz "iyi"
değilse eğer n >= 50:
    yaz "orta"
değilse:
    yaz "çalışmalı"

eğer yaş >= 18: yaz "girebilir"
değilse: yaz "giremez"
belirsizse: yaz "yaşını bilmiyorum"
```

```arb yanlış
# "belirsizse" en son koldur
eğer yaş >= 18: yaz "girebilir"
belirsizse: yaz "bilmiyorum"
değilse: yaz "giremez"
```

```arb yanlış
# karşılaştırma == ile yapılır
eğer x = 5:
    yaz x
```

## 13. `her` döngüsü

Türkçede `her ad dizi içinde:`, İngilizcede `for ad in dizi:`. İki sıra karıştırılmaz. **Kısa yazım:** Türkçede `içinde` yazılmayabilir: `her ad dizi:`. İngilizcede `in` hep yazılır. `her` sözcüğünden sonraki ilk ad döngünün değişkenidir, dizi ondan sonra başlar: `her n [1, 2]:` listeyi gezer, `n[1, 2]` diye okunmaz. `dizi` bir liste ya da aralıktır. `a..b` aralığında iki uç da içindedir; `a..<b` aralığında `b` yoktur (liste sıraları için: `0..<uzunluk(liste)`). Aralık artarak sayılır; `a > b` ise boştur. Geriye saymak için eksi adım verilir (`a..b` ile; `..<` eksi adım almaz). Aralık uçları ve adım tam sayıdır, adım sıfır olamaz. Aralık yalnız bu satırda yazılır.

```arb doğru
her sayı 1..5 içinde:
    yaz sayı
for i in 10..1 step -3:
    print i
her n notlar içinde:
    yaz n
her n notlar: yaz n
her i 10..1 adım -3: yaz i
her i 0..<uzunluk(notlar) içinde:
    yaz notlar[i]
```

```arb yanlış
# "her" ile "in" birlikte kullanılmaz
her n in notlar:
    yaz n
```

## 14. `sürece` döngüsü

Türkçede `koşul sürece:`, İngilizcede `while koşul:`.

Her program bir **adım sınırı** ile çalışır: çalışan her komut ve her döngü turu bir adımdır. Varsayılan sınır 1 000 000'dur, `--adım-sınırı N` (`--step-limit N`) ile değişir; `0` sınırı kaldırır (denenmiş, uzun süren programlar için). Sınır aşılınca program, döndüğü satırı söyleyerek durur.

```arb doğru
x < 10 sürece:
    x = x + 1
while x > 0:
    x = x - 1
```

```arb yanlış
# Türkçede "sürece" koşuldan sonra gelir
sürece x < 10:
    x = x + 1
```

## 15. `çık` ve `atla`

`çık` içinde bulunduğu en içteki döngüyü bitirir, `atla` sonraki tura geçer. Döngü dışında hatadır.

```arb doğru
her i 1..9 içinde:
    eğer i == 2:
        atla
    eğer i == 5:
        çık
```

```arb yanlış
# döngü dışında
çık
```

## 16. Listeler

`[1, 2, 3]`, boş liste `[]`. Son elemandan sonra virgül konmaz. **Sıra 0'dan başlar:** `liste[0]` ilk elemandır; olmayan sıra (eksiler de) hatadır. `liste[2] = 9` üçüncü elemanı değiştirir. Listeler değerdir: `b = a` sonrasında `b` değişirse `a` değişmez. `ekle` yeni liste verir, sonucu atanır. `sırala` yalnız sayı listesi alır (metinlerin sırası sonraya bırakıldı). Motor gereksiz kopya çıkarmaz: `a = ekle(a, x)` listenin boyundan bağımsız, ortalama sabit sürede çalışır.

**`süz` ve `eşle`:** `süz(liste, koşul)` koşula uyan elemanları, `eşle(liste, ifade)` her eleman için ifadenin değerini verir. İkinci girdide `_` o anki elemandır. `_` yalnız burada yazılır ve en içteki `süz` ya da `eşle`ye aittir; çevredeki değişkenler de kullanılabilir. `süz` koşulu `doğru` ya da `yanlış` olmalıdır. Sıra korunur, asıl liste değişmez, her eleman bir adım sayılır.

**Nokta ile çağrı:** `a.ad(b)`, `ad(a, b)` demektir; hazır fonksiyonlarda da kendi fonksiyonlarınızda da geçerlidir ve soldan sağa zincirlenir. Noktanın iki yanında boşluk olmaz, sonrasında fonksiyon adı ve parantez gelir. Sayının üstünde çağırmak için parantez gerekir: `(5).kare()`. Ağaç geri yazılırken nokta kullanılmaz, düz çağrı yazılır.

```arb doğru
a = [1, 2, 3]
b = a
b[0] = 9
b = ekle(b, 4)
yaz topla(a) + uzunluk(b)
yaz süz(a, _ >= 2)
yaz a.süz(_ >= 2).eşle(_ * 10).topla()
```

```arb yanlış
# "_" yalnız süz ve eşle içinde kullanılır
x = _ + 1
```

```arb yanlış
# ekle yeni liste verir; sonucu kullanılmadan tek başına yazılamaz
ekle(a, 4)
```

## 17. Fonksiyonlar

Fonksiyon üç yoldan oluşur: `fonksiyon` sözcüğüyle, kısa yazımla (`kare(x) = x * x`) ya da hiçbir şey yazılmadan, tanıma uyduğu için (bölüm 19). İlk ikisi adıyla çağrılır.

Başlık: `fonksiyon ad(a, b: sayı) -> tür:`. Tür yazmak isteğe bağlıdır. Başlık öteki blok satırları gibi `:` ile biter; gövde 4 boşluk içeridedir. Fonksiyonlar yalnız en dış düzeyde tanımlanır, ilk çağrıdan önce yazılır, aynı ad iki kez tanımlanmaz. Fonksiyonun içi yalnız kendi girdilerini, kendi değişkenlerini ve fonksiyonları görür; dıştaki değişkenleri görmez. `dön` sonucu verir; `dön` yoksa ya da tek başınaysa sonuç `boş`tur. Fonksiyon kendini çağırabilir; çağrı derinliği en çok 200'dür. 

**Kısa yazım:** sonucu tek ifade olan fonksiyon `ad(girdiler) = ifade` diye yazılır; `ad(girdiler): gövde` diye bir yazım yoktur. Türler yine yazılabilir: `kare(x: sayı) -> sayı = x * x`. Sonunda `:` olmaz. Altına, 4 boşluk içeriden, yalnız `gerekir`, `örnek`, `özellik` ve `izin` satırları konabilir. Ağaç geri yazılırken gövdesi tek `dön ifade` olan fonksiyon kısa, ötekiler uzun yazılır.

Kendi fonksiyonunuzun çağrısı tek başına satır olabilir; hazır fonksiyonlar olamaz.

```arb doğru
fonksiyon kare(x: sayı) -> sayı:
    dön x * x
yaz kare(3)
küp(x) = x ** 3
yaz küp(2)
```

```arb yanlış
# kısa yazımda "=" gerekir; gövdeli fonksiyon "fonksiyon" ile başlar
kare(x):
    dön x * x
```

```arb yanlış
# başlığın sonunda ":" gerekir
fonksiyon kare(x)
    dön x * x
```

## 18. `gerekir`, `örnek`, `özellik` ve `izin`

Gövdenin en başında, komutlardan önce yazılır; birden çok olabilir. `gerekir` her çağrıda denetlenir. `örnek`, fonksiyon tanımlanırken çalıştırılır; tutmazsa fonksiyon kullanılamaz. Örnekte girdiler virgülle ayrılır, `->` sonrası beklenen sonuçtur. Ondalıklı sonuçlar (liste içindekiler de) `yakın` ile aynı payla karşılaştırılır. Girdisiz fonksiyonda `örnek: -> sonuç`.

```arb doğru
fonksiyon ortalama(sayılar: liste) -> sayı:
    gerekir: uzunluk(sayılar) > 0
    örnek: [2, 4, 6] -> 4
    dön topla(sayılar) / uzunluk(sayılar)

orta(x) = topla(x) / uzunluk(x)
    gerekir: uzunluk(x) > 0
    örnek: [2, 4, 6] -> 4
```

```arb yanlış
# örnekte "->" ve beklenen sonuç gerekir
fonksiyon iki() -> sayı:
    örnek: 2
    dön 2
```

### `özellik`

`örnek` tek bir durumu, `özellik` (`property`) **her girdide** tutması gereken kuralı yazar. `gerekir` ve `örnek` gibi gövdenin başındadır, birden çok olabilir. Koşulda girdiler adlarıyla, fonksiyonun verdiği değer `sonuç` (`result`) adıyla kullanılır. Bu ad yalnız `özellik` satırında özeldir, başka yerde sıradan addır; `özellik` yazılan fonksiyonun girdisi `sonuç` ya da `result` adını alamaz.

- **Ne zaman sınanır:** yalnız istenince: `--özellikler` (`--properties`) ile ya da motoru kullanan program isteyince. Normal çalıştırmayı yavaşlatmaz.
- **Girdiler:** her özellik 100 girdiyle denenir. Önce uç durumlar (boş liste, tek eleman, aynı elemanlar, 0, eksi sayı, boş metin), sonra rastgele değerler. Rastgelelik sabit bir sayıdan başlar; aynı program hep aynı girdilerle sınanır.
- **Girdi türü:** yazılmışsa ondan, yoksa ağaçtan kesin çıkıyorsa ondan, o da yoksa `örnek` satırlarından alınır. Listenin eleman türü örneklerden alınır, örnek yoksa sayıdır.
- **`gerekir`:** şartı tutmayan girdi sayılmaz, yerine yenisi denenir (en çok 1000 deneme).
- **Dört sonuç:** *tuttu*, *tutmadı*, *sınanamadı* (tür bilinmiyor, şarta uyan 20'den az girdi bulundu ya da koşul bir girdide `belirsiz` çıktı), *sınanmadı*. Sınanamayan hiçbir zaman "tuttu" diye gösterilmez. Sonuç `fonksiyon_bilgisi`nde görünür.
- **Tutmayınca:** kuralı bozan girdi, bulunabilen en küçük hâline indirilip gösterilir. Çalışırken çıkan hata ve 10 000 adımda bitmeme de "tutmadı" sayılır.
- "Tuttu", 100 girdide bozulmadı demektir; kanıtlandı demek değildir.
- Başka bir şeye dokunan fonksiyona (bölüm 19) `özellik` yazılamaz.

```arb doğru
iki_kat(x: liste) = x.eşle(_ * 2)
    örnek: [1, 2] -> [2, 4]
    özellik: uzunluk(sonuç) == uzunluk(x)
    özellik: topla(sonuç) == topla(x) * 2
function abs_value(n: number) -> number:
    property: result >= 0
    if n < 0: return -n
    return n
```

```arb yanlış
# özellikte "->" yok, koşul yazılır
kare(x: sayı) = x * x
    özellik: x -> sonuç
```

### `izin`

Hiçbir program ya da fonksiyon dosyaya ve internete kendiliğinden ulaşamaz. Ulaşması gereken bunu `izin` (`allow`) satırıyla ister.

| Türkçe | İngilizce | Ne ister |
|---|---|---|
| `dosya_oku` | `read_file` | dosya okumak |
| `dosya` | `file` | dosya okumak, yazmak, silmek |
| `internet` | `internet` | internete bağlanmak |

Bu adlar yalnız `izin` satırında özeldir. Birden çoğu virgülle yazılır: `izin: dosya_oku, internet`.

- **İstemek almak değildir.** İzni programı çalıştıran verir: `--izin dosya=KLASÖR`, `--izin dosya_oku=KLASÖR`, `--izin internet` (`--allow file=…`, `read_file=…`, `internet`). Dosya izni yalnız o klasörün içinde geçerlidir; `..` ya da kısayolla dışına çıkılamaz. Verilmemiş izin isteyen program hiç başlamaz, neyi kimin istediğini söyler.
- **İzin gizlice geçmez.** İzin isteyen fonksiyonu çağıran fonksiyon da aynı izni yazar; yazmamışsa hatadır. En dış düzeydeki komutlar için `izin` dosyanın en başında, ilk komuttan önce yazılır. Hepsi program başlamadan, ağaçtan bir kez denetlenir.
- **Fonksiyondaki yeri** `gerekir` ve `örnek` gibi gövdenin başıdır.
- İzin isteyen fonksiyona `örnek` ve `özellik` yazılamaz; sınama sırasında gerçek dosyalara dokunulmaz.
- Aday program deneyen motor hiç izin vermez.

```arb doğru
izin: dosya
fonksiyon kaydet(ad, yazı):
    izin: dosya
    yaz "{ad} kaydedilecek"
kaydet("not", "merhaba")
```

```arb yanlış
# izin adı eksik
fonksiyon kaydet(ad):
    izin:
    yaz ad
```

## 19. Fonksiyonları tanıma, bakma ve arama

### Kendiliğinden tanınan fonksiyonlar

**Tanım:** girdisi belli, sonucu belli ve başka bir şeye dokunmayan parça fonksiyondur; öyle yazılmamış olsa da işaretlenir.

- **Parça:** bir `her`, `sürece` ya da `eğer` bloğu (`değilse` ve `belirsizse` kollarıyla) ile hemen üstündeki, o bloğun değiştirdiği değişkenlere ilk değerini veren ardışık atamalar. Tek başına atama parça sayılmaz.
- **Girdi:** parçada okunan ama değeri parçadan önce verilmiş olan değişkenler. Hiç tanımlanmamış ad girdi değildir; her zamanki gibi hatadır.
- **Sonuç:** parçanın değiştirdiği değişkenlerden, döngü değişkeni olmayan ve parçadan sonra okunan tek değişken. Sonra hiçbiri okunmuyorsa parçanın değiştirdiği tek değişken. Tek değişken seçilemiyorsa parça işaretlenmez.
- **Başka bir şeye dokunmaz:** içinde `yaz`, `dön`, parçanın dışındaki döngüyü etkileyen `çık` / `atla` ve başka bir şeye dokunan ya da `izin` isteyen fonksiyonun çağrısı yoktur.
- **Ad:** `sonuç@satır`, örneğin `toplam@2`; satır, parçanın ilk satırıdır. `@` adlarda kullanılamadığı için kendi adlarınızla karışmaz. Programın içinden bu adla çağrılmaz; `fonksiyon_bilgisi`ne verilir ve motoru kullanan program (Arboris) parçayı yeni girdilerle çalıştırabilir.
- İç içe parçalardan uyanların hepsi ayrı ayrı işaretlenir.
- İşaretleme programın sonucunu değiştirmez. İlk istendiğinde, en çok bir kez yapılır; istenmezse hiç süre harcanmaz.

Tanıma uymayan bir parçayı fonksiyon yapmak için `fonksiyon` ile yazmak gerekir, örneğin ekrana yazan bir parça. `fonksiyon_bilgisi` her fonksiyonun başka bir şeye dokunup dokunmadığını da söyler.

```arb doğru
notlar = [70, 85, 100]
toplam = 0
her n notlar:
    eğer n >= 85: toplam += n
yaz toplam
yaz fonksiyon_bilgisi("toplam@2")
fonksiyon selamla(ad): yaz "Merhaba {ad}"
```

```arb yanlış
# kendiliğinden tanınan parçanın adı programda çağrılamaz
yaz toplam@2(notlar)
```

### Bakma ve arama

`fonksiyon_bilgisi("ad")` fonksiyonun girdilerini, çıktısını, şartlarını, örneklerini, özelliklerini ve adımlarını metin olarak verir. `fonksiyon_ara(girdi_türleri, çıktı_türü)` uyan fonksiyonların adlarını liste olarak verir; türler metin olarak yazılır, iki dil de geçerlidir. Aramaya kendiliğinden tanınanlar da girer. Tür yazılmamışsa ağaçtan kesin çıkan tür kullanılır (`her` ile gezilen ve `topla`ya verilen değişken liste, hesabın sonucu sayıdır). Türü kesin çıkmayan girdi ya da çıktı eşleşmez, tahmin edilmez.

```arb doğru
yaz fonksiyon_bilgisi("ortalama")
yaz fonksiyon_ara(["liste"], "sayı")
print find_function(["list"], "number")
```

```arb yanlış
# girdi türleri liste olarak verilir
yaz fonksiyon_ara("liste", "sayı")
```

## 20. Çalıştırma, iz ve hatalar

```
python -m dal.arb program.arb
python -m dal.arb program.arb --iz           (--trace)
python -m dal.arb program.arb --adım-sınırı 5000   (--step-limit)
```

İz (`--iz`) açıkken adımlar kaydedilir: değişen değerler, girilen dallar ve nedeni, döngü turları ve bitiş nedeni, çağrılar ve dönüşler, metne konan değerler. İz sonucu değiştirmez.

Hata, yeri, ne beklendiğini, ne bulunduğunu ve düzeltme yolunu söyler; Python hata dökümü gösterilmez. İlk hatada durulur. Aynı bilgiler metinden ayrı, hazır alanlar olarak da verilir: `tur`, `mesaj`, `satir`, `sutun`, `beklenen`, `bulunan`, `duzeltme` (Python'da `DilHatasi.alanlar()`). Dosya okunamaması gibi programın bir satırına bağlı olmayan hatalarda satır ve sütun boştur. Motorun kendi içinde beklenmeyen bir şey olursa o da aynı biçimde söylenir.

```
Hata (satır 1, sütun 5): tırnak kapanmamış.
Beklenen: "
Bulunan: satır sonu
Düzeltme: metnin sonuna " koyun.
```

### `yol` ve `dokunuş`

İkisi de metin verir; ne sonucu değiştirir ne ekrana kendileri yazar. Amaç, bilinmeyen bir fonksiyonun ne yaptığını çalıştırarak öğrenmektir.

**`yol(ifade)`** (`path`) değerin hangi işlemlerden geçerek çıktığını işleçlerle verir: önce yazıldığı gibi, sonra adların yerine değerleri konmuş, sonra adım adım hesaplanmış hâli.

- Değişken verilirse son atamasının yolu; o değerin dayandığı önceki atamalar ve girilen `eğer` kollarının koşulları önce yazılır. Sabit atamalar (`x = 5`) ayrı satır olmaz.
- Gövdesi tek ifade olan fonksiyonun çağrısı, yerine gövdesi yazılarak açılır. Gövdesi uzun olanın adımları alt satırlarda, içeriden yazılır; en çok 3 kat açılır.
- En çok 40 satır yazılır. Kesilen ya da açılmayan yer hep söylenir.
- Hesap yeniden yapılırken fonksiyonların `yaz` satırları ekrana gitmez.
- İçinde `yol`, `nereden` ya da `dokunuş` geçen ifadenin yalnız sonucu yazılır.
- Kayıt yalnız içinde `yol` ya da `nereden` geçen programda tutulur; ötekiler yavaşlamaz.

**`dokunuş(çağrı)`** (`touches`) içi görünmeyen hazır bir fonksiyonun girdisine ne yaptığını verir: gezme, uzunluğa bakma, karşılaştırma, hesap. Tür denetimi yazılmaz. Metin ve tek sayı alanlarda dokunuş görünmez, bu açıkça söylenir. Kendi fonksiyonlarınız için `yol` kullanılır.

**Hazır alanlar:** motoru kullanan program (Arboris) `calistir(kaynak, gozlem=liste)` ile aynı bilgiyi yazıdan ayrı alır.

`yol`, programın ne yaptığını gösterir; doğru olduğunu kanıtlamaz.

```arb doğru
f(a, b) = (a + b) / 2
yaz yol(f(4, 10))
yaz dokunuş(sırala([3, 1, 2]))
```

```arb yanlış
# yol bir fonksiyondur, parantez ister
yaz yol f(4, 10)
```

## 21. Program ağacı ve geri yazma

Motor yazıyı bir **program ağacına** çevirir. Ağaç okunur, değiştirilir ve istenen dilde yeniden yazılır: `python -m dal.arb program.arb --ağaç` Türkçe, `--tree` İngilizce yazar. Her düğüm kaynaktaki satırını ve sütununu taşır.

- Aynı programın Türkçe ve İngilizce yazımı, kısa ve uzun yazımı **aynı ağaçtır**. Yazı → ağaç → yazı → ağaç aynı kalır.
- Geri yazım tek biçimlidir: gövdesi tek `dön ifade` olan fonksiyon kısa, öteki bloklar uzun yazılır; nokta ile çağrı düz çağrı olur; `x += 1`, `x = x + 1` olur; yalnız gereken parantez konur.
- **Açıklamalar, boş satırlar ve fazla parantezler ağaca girmez**; geri yazımda kaybolur.
- `1`, `1.0` ve `doğru` ağaçta farklı değerlerdir.

Ağaçtan anlaşılan yanlışlar program çalışmadan söylenir: `dön` yalnız fonksiyon içinde, `çık` ve `atla` yalnız döngü içinde yazılır; `nereden` yalnız değişken adı alır.

Sınırlar: bir ifade ağaçta en çok 100 basamak derin, bloklar en çok 30 iç içedir. Aşılınca program hata verir; ifade ara değişkenlere bölünür.

```arb doğru
x = (2 + 3) * 4   # fazla parantez yok
yaz x
```

```arb yanlış
# "dön" fonksiyon dışında
dön 5
```

