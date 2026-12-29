# Arboris sistem haritası

Bu belge sistemin nasıl çalıştığını, hangi dosyanın ne yaptığını ve yeni bir şey eklemek istediğinde
nereye dokunacağını anlatır. Tek sayfalık, iki dilli kısa hâli: [docs/REHBER.md](docs/REHBER.md). Python biliyorsan, bu belgeyle kodu okuyup değiştirebilmelisin.

Her `.py` dosyasının en üstündeki açıklamanın sonunda bir **Bağlantılar** bölümü var: o dosyanın hangi
Arboris dosyalarını kullandığı ve kimlerin onu kullandığı. Bu bölümler elle yazılmadı, koddan çıkarıldı.
Kod değişince `python -m dal.harita` komutu hepsini (ve bu belgenin sonundaki modül listesini) günceller.

İsimler hakkında: ürünün adı **Arboris**; paketin adı ve sistemin içindeki bilgi birimlerinin adı **dal**.
Kodda `Dal` sınıfı Arboris'in kendisidir.

---

## 1. Büyük resim: katmanlar

```
                ┌──────────────────────────────────────────────┐
  sen  ───────► │ arayuz/ (tarayıcı ekranı)   dil/__main__ (terminal) │
                └──────────────────┬───────────────────────────┘
                                   ▼
                ┌──────────────────────────────────────────────┐
                │ dil/sohbet.py  — Dal sınıfı: sohbetin beyni      │
                │   anlama (cümle → niyet) → işleme → cevap metni  │
                └───┬───────────┬──────────────┬──────────┬────┘
                    ▼           ▼              ▼          ▼
               pipeline/     bilgi/          kod/      onegitim/soz
             (hesap: 7 adım) (Vikipedi)   (Python)   (söz modeli)
                    │
                    ▼
     math/ (aritmetik bölgesi)  invent/ (icat)  learn/ (öğrenme)
                    │
                    ▼
                core/  — dal, sınır, kanıt, yaşam döngüsü, depo (hafıza)
```

| Katman | Paketler | Ne yapar |
|---|---|---|
| Çekirdek | `core/` | Bilgi birimi (dal), sınırlar, kanıt sayaçları, durumlar, hafıza deposu |
| Akıl yürütme | `pipeline/`, `math/`, `invent/`, `learn/`, `dunya.py`, `interfaces.py` | Soruyu adım adım çözmek, doğrulamak, yöntem icat etmek, kanıttan öğrenmek |
| Dil | `dil/`, `bolucu/`, `derlem/`, `onegitim/` | Türkçeyi anlamak (niyet), cevap yazmak, Türkçe modelleri eğitmek |
| Bilgi | `bilgi/` | Bilgi sorularını Vikipedi dizininde arayıp kaynağıyla cevaplamak |
| Kod | `kod/`, `kodderlem/`, `kodmodel/` | Python'u deneyerek öğrenmek (atlas), örnekten program kurmak, kod açıklamak, kod modeli |
| Deneyler | `deney/`, `simulasyon/` | Gerçek deneyler (fizik), öğrenmeyi öğrenme deneyleri |
| Araçlar | `arayuz/`, `denetim.py`, `harita.py` | Yerel ekran, sağlık kontrolü, bu harita |

---

## 2. Bir mesajın yolculuğu

Arayüze **"12 artı 7 kaç"** yazdığında sırasıyla şunlar olur:

1. **`arayuz/sayfa.html`**: Tarayıcıdaki sayfa mesajı `POST /soyle` ile yerel sunucuya gönderir
   (oturum anahtarıyla; dışarıdan gelen istekler reddedilir).
2. **`arayuz/sunucu.py`** → `_Dal.soyle()`: Açık konuşmayı bulur, `Dal.soyle(metin)`'i çağırır,
   cevabı konuşma geçmişine (`~/.dal/konusmalar/`) yazar.
3. **`dil/sohbet.py`** → `Dal.soyle()`: Sohbetin beyni.
   - Mesajda kod varsa (``` ya da birden çok satır) önce **`kod/istek.py`** bakar.
   - Sonra **anlayıcılar** sırayla denenir: önce kurallar (**`dil/anlama.py`** içindeki `KuralAnlayici`),
     sonra kuruluysa öğrenilmiş anlama modeli (**`onegitim/anlama.py`** ya da **`dil/model/anlayici.py`**).
     Sonuç bir **niyet**tir: `Hesap(op="+", a=12, b=7)`. Niyet türlerinin hepsi `dil/anlama.py` içinde
     (`Hesap`, `Iddia`, `Acikla`, `BilgiSor`, `KodIste`, `KodAcikla`, `Anlamadim`…).
   - Kimse anlamazsa: bilgi sorusu mu (**`bilgi/soru.py`**), kod isteği mi diye bakılır; o da değilse eklenen
     özelliklere (`ozellikler/`) sorulur; hiçbiri cevaplamazsa "anlamadım".
4. **`Dal._isle(niyet)`**: Niyet türüne göre dallanır. `Hesap` → `Dal._hesap()`.
5. **`pipeline/pipeline.py`** → `Pipeline.solve(Question)`: **Yedi adımlı çözüm hattı.** Soru, cevabı
   bulan ilk ucuz adımda hattan çıkar:
   1. yönlendirme (`pipeline/router.py`: hangi bölge? burada `aritmetik`)
   2. sınır (dalın geçerli olduğu koşullar tutuyor mu? `core/boundary.py`, `core/expr.py`)
   3. hafıza (bu soru daha önce kanıtla cevaplandı mı? `core/store.py`)
   4. kalıp ve kural (genel kurallar: `x + 0 = x` gibi)
   5. birleştirme (komşu dallardan güvenli çıkarım: `pipeline/merger.py`)
   6. okuyarak doğrulama (`math/verifier.py`)
   7. korumalı çalıştırma (gerçek hesap; "hesap yapmadan cevapla" denirse 6 ve 7 kapalıdır,
      Arboris tahmin etmez, "bilmiyorum" der)
6. **`pipeline/learner.py`**: Sonuç ve kanıt hafızaya yazılır (yeni olgu dalı, yöntemin başarı sayacı).
7. **Cevap metni**: `dil/aciklama.py` ne kadar açıklayacağına karar verir, `dil/ozet.py` uzunluğu
   sınırlar, `dil/metin.py` sayıları Türkçe yazar. Söz modeli kuruluysa (`onegitim/soz.py`) cevabı
   kendi cümleleriyle yeniden yazar; **bekçi** (`soz_bekcisi`) uydurma ya da bozuk cümleyi reddeder.
   Bilgi ve kod cevapları söz modeline hiç verilmez (kaynaklı metin değişmesin diye).

Diğer niyetlerin yolu:

| Niyet | Örnek | Nereye gider |
|---|---|---|
| `BilgiSor` | "Türkiye'nin başkenti neresi" | `bilgi/soru.py` → `bilgi/cevap.py` → `bilgi/dizin.py` (SQLite) |
| `KodIste` | "python'da şunu yaz: 3 -> 9, 5 -> 25" | `kod/istek.py` → `kod/cozucu.py` → `kod/kum_havuzu.py` |
| `KodAcikla` | "split ne yapar", kodu yapıştırıp "açıkla" | `kod/acikla.py` → `kod/atlas.py` |
| `Acikla` | "nasıl buldun" | `Dal._aciklama()`: son cevabın izi (hangi adım, hangi dal, hangi kanıt) |
| `Iddia`, `Duzeltme` | "yanlış, 56 olmalı" | doğrulayıcıyla kontrol, haklıysa kanıt ve onarım |
| `Icat` | "kendi yöntemini bul" | `invent/` (program arama) ve `pipeline/discovery.py` |

---

## 3. Hafıza nasıl çalışır

- **Dal** (`core/branch.py`): tek bilgi birimi. İçinde: bilgi (`knowledge` sözlüğü), sınırlar
  (ne zaman geçerli), tür (`olgu`, `kalip`, `kural`…), kaynak (`hesaplandi`, `kullanici`, `kesfedildi`…),
  durum ve kanıt. Kimliği içeriğinden türetilir (`core/ids.py`): aynı bilgi iki kez yazılırsa aynı dal olur.
- **Kanıt** (`core/evidence.py`): kaç kez denendi, kaç kez tuttu. Güven bundan hesaplanır.
- **Durum** (`core/lifecycle.py`): `aday` → `etkin` → `kararli`; kanıtla güvenilmez olursa `yasak`
  (silinmez, kullanılmaz); bir kalıp kapsarsa `soyutlandi`.
- **Depo** (`core/store.py`): hafıza, `~/.dal/hafiza.jsonl` adlı **yalnızca sona eklenen** bir günlüktür.
  Her satır bir işlemdir (`put` = dal yaz, `ev` = kanıt, `tier` = sıcak/soğuk, `del` = sil). Açılışta
  günlük baştan okunur. **Bu dosyaya yalnızca `BranchStore` üzerinden yazılır.** Açılışta yedek alınır
  (`.yedek1..3`); başka bir programın yazdığı satırlar karantinaya ayrılır.
- **Bölge** (region): dalların konusu, ör. `aritmetik`. Yönlendirici soruyu bölgeye gönderir.
- **Salt okunur görünüm** (`core/gorunum.py`): düşünen katman dallara bakabilir ama değiştiremez;
  yalnızca öğrenen katman, kanıtla yazar.

---

## 4. Öğrenme

| Ne | Nerede | Nasıl |
|---|---|---|
| Kanıttan öğrenme | `pipeline/learner.py` | Her doğrulanan cevap kanıt olur; yöntemlerin güveni buna göre değişir |
| Yöntem keşfi | `pipeline/discovery.py`, `math/plans.py` | Hesabı parçalara ayırma planlarını üret → dene → ele |
| İcat | `invent/` | Genel liste işlemlerinden program arar; çözülenlerden yeni parçalar (kütüphane) çıkarır |
| Koşul keşfi | `learn/conditions.py` | Bir kuralın ne zaman tutup ne zaman tutmadığını bulur |
| Soyutlama | `learn/synthesis.py` | Çok sayıda olgudan genel kalıp (formül) çıkarır |
| Aktarım | `learn/transfer.py` | Bir bölgede kanıtlanmış yöntemi benzer bölgeye taşır |
| Python atlası | `kod/atlas.py` | Python'un yapılarını kum havuzunda yoklayıp davranışlarını öğrenir |
| Fizik keşfi | `deney/fizik.py` | Ölçümlerden yasa arar, yeni ölçümlerle sınar |

---

## 5. Modeller

Hepsi sıfırdan, bu bilgisayarda eğitilir; başka birinin modeli kullanılmaz.

| Model | Ne işe yarar | Kod | Komut |
|---|---|---|---|
| Türkçe bölücü | Metni parçalara (jeton) ayırır | `bolucu/` | `python -m dal.bolucu` |
| Ön eğitimli dil modeli | Türkçeyi okuyarak öğrenir | `onegitim/model.py`, `onegitim/egit.py` | `python -m dal.onegitim egit` |
| Anlama modeli | Cümle → niyet | `onegitim/anlama.py`, `dil/model/` | `python -m dal.onegitim anlama` |
| Söz modeli | Cevabı kendi cümleleriyle yazar | `onegitim/soz.py` | `python -m dal.onegitim soz` |
| Kod modeli (P3) | Fonksiyon gövdesi yazar | `kodmodel/`, eğitimi `onegitim/egit.py` | `python -m dal.kodmodel …` |

---

## 6. Komutlar

| Komut | Ne yapar |
|---|---|
| `python -m dal.arayuz` | Sohbet ekranı, kendi penceresinde |
| `python -m dal.dil` | Terminalde sohbet |
| `python -m dal.denetim` | Sağlık kontrolü (iş bitmeden önce mutlaka) |
| `python -m dal.harita` | Bu haritayı ve dosyalardaki "Bağlantılar" bölümlerini günceller |
| `python -m dal.deney fizik` | Fizik keşif deneyi |
| `python -m dal.kod atlas` | Python atlasını kurar, P1 sınavını çalıştırır |
| `python -m dal.kod acikla dosya.py` | Bir Python dosyasını açıklar |
| `python -m dal.bilgi dizin` / `sina` | Bilgi dizinini kurar / bilgi sınavı |
| `python -m dal.kodderlem hepsi` | Kod derlemini indirir ve kurar |
| `python -m dal.kodmodel bolucu/kodla/egit/sinav` | Kod modeli hattı |
| `python -m dal.derlem`, `dal.bolucu`, `dal.onegitim` | Türkçe derlem ve modeller |
| `python -m dal.simulasyon` | Simülasyon deneyi 1 |
| `python -m dal.dongu plan/basla/durum/dur` | Arboris döngüsü (otomasyon) |
| `python -m dal.dongu plan a5` / `plan b1` | Uzun eğitimler: kendi anlama modeli (A5), 350M model (B1). İlerleme arayüzde "Arka plan" |
| `python -m dal.onegitim ayar` / `egit-ayarli` | Karta sığan en hızlı eğitim ayarını bulur / o ayarla eğitir |
| `python -m dal.dil.anlama_karsilastir` | Anlama modeli ile kuralları sınav mesajlarında karşılaştırır (yalnızca okur) |
| `kisayollar/*.cmd` | Yukarıdakilerin çift tıklanan hâlleri; `6-Guncelle.cmd` yeni sürümü kurar |

---

## 7. Nereye ne eklenir (tarifler)

**Yeni bir özellik eklemek (en kolayı)**
`ozellikler/` klasörüne tek dosya: sohbet cevabı, panel ve sol menü düğmesi. `ozellikler/_sablon.py` çalışan bir
örnektir. Özelliğe yalnızca çekirdek anlamayınca sorulur; çekirdeğin kendisini değiştirmek için aşağıdakiler.

**Yeni bir soru türü (niyet) eklemek**
1. `dil/anlama.py`: yeni bir `@dataclass` niyet (ör. `class Birim: ...`) ve `Niyet = (...)` birleşimine ekle.
2. Tanıma: kurallarla tanınacaksa `KuralAnlayici` içinde; ayrı bir kalıpsa `kod/istek.py` ya da
   `bilgi/soru.py` gibi kendi dosyasında bir tanıyıcı yaz ve `dil/sohbet.py` içinde çağır.
3. `dil/sema.py` → `niyet_json`: niyetin JSON biçimi (kayıt ve modeller için).
4. `dil/sohbet.py` → `_isle`: `if isinstance(n, Birim): return self._birim(n)` ve `_birim` metodunu yaz.
5. `tests/` altında bir test: hem tanındığını hem de yanlış cümleleri yakalamadığını sına.

**Yeni bir deney eklemek** (ör. G2 Türkçe)
1. `deney/<ad>.py`: **dünya** (veriyi üreten ya da okuyan kısım) ile **kâşif** (yalnızca veriyi gören
   kısım) ayrı olsun. Kâşife cevap verilmez.
2. Bulunan her şey aramada görülmemiş veriyle sınanır; aynı şey ikinci kez bulunursa sayılmaz.
3. `deney/__main__.py`: `choices` listesine ekle; çıktılar yalnızca `--cikti` klasörüne.
4. Test: "ilişkisiz veride bir şey bulmaz" testi mutlaka olsun.

**Python atlasına yeni şey öğretmek**
`kod/atlas.py`: `ORNEKLER` (denenecek örnek değerler), `DISARIDA` (yoklanmayanlar), `ISLECLER`.
Atlası yeniden kurmak: `python -m dal.kod atlas --yeniden`.

**Arayüze yeni bir düğme**
`arayuz/sayfa.html` (görünüm ve JavaScript) + `arayuz/sunucu.py` (yeni uç nokta; oturum anahtarı
denetimini koru).

**Yeni bir sınav**
Ayrı bir dosya; en üstüne "yalnızca ölçüm içindir, eğitimde kullanılmaz" yaz. Beklenen sonuçları elle
yazma; başvuru çözümünü çalıştırarak hesapla (`kodmodel/sinav.py` örneği).

---

## 8. Çalışma düzeni

1. Değişiklik yap.
2. `python -m dal.harita` (bağlantı açıklamalarını günceller).
3. `python -m dal.denetim` → "Geçti" görmeden bitmiş sayma.
4. `git add -A; git commit -m "ne yaptım"` → bir şey bozulursa `git checkout .` ile geri dön.

Sıradaki işler: `YOL_HARITASI.md`.

---

## 9. Sözlük

| Terim | Anlamı |
|---|---|
| dal | Tek bilgi birimi: bilgi + sınırlar + kanıt + durum + kaynak |
| bölge | Dalların konusu (`aritmetik` gibi) |
| sınır | Dalın geçerli olduğu koşul (ör. payda ≠ 0) |
| kanıt | Bir dalın kaç kez denendiği ve tuttuğu |
| tohum | Tanımdan gelen başlangıç dalları (`math/seeds.py`) |
| niyet | Cümlenin anlamı, yapılandırılmış hâli (`Hesap`, `BilgiSor`…) |
| anlayıcı | Cümleden niyet çıkaran parça (kurallar ya da model) |
| doğrulayıcı | Bir cevabın doğru olup olmadığını denetleyen parça (`math/verifier.py`, `dunya.py`) |
| kum havuzu | Denenen kodun çalıştığı kapalı alan (`kod/kum_havuzu.py`) |
| atlas | Arboris'in Python yapıları hakkında deneyle öğrendiği bilgi |
| söz modeli | Cevabı kalıptan değil kendi cümleleriyle yazan model |
| bekçi | Söz modelinin cümlesini dayanağa göre denetleyen kurallar |
| derlem | Eğitim için toplanmış metin ya da kod |
| bölücü / jeton | Metni parçalara ayıran araç / o parçalardan biri |
| iz | Bir cevabın hangi adımlardan geçtiğinin kaydı ("nasıl buldun"un dayanağı) |

---

## 10. Modül listesi (otomatik)

`python -m dal.harita` bu tabloyu her çalıştığında yeniden yazar. "Kullandığı" ve "Kullanan" sütunları
o dosyanın kaç Arboris dosyasıyla bağlantılı olduğunu gösterir; ayrıntısı dosyanın en üstünde.

<!-- harita: otomatik başlangıç -->
| Modül | Ne işe yarar | Kullandığı | Kullanan |
|---|---|---|---|
| `dal (kök)` | Dal — açık, sınırlı ve kanıtlı dallar üzerinde çalışan akıl yürütme motoru. | 5 | 3 |
| `arayuz` | Dal'ın yerel arayüzü: tarayıcıda açılan, ama hiçbir şeyi bilgisayardan dışarı çıkarmayan sohbet ekranı. | 0 | 0 |
| `arayuz.__main__` | ``python -m dal.arayuz``: yerel sohbet ekranını başlatır (asıl iş ``arayuz.sunucu``). | 1 | 0 |
| `arayuz.dallar` | Dal haritası: hafızadaki dalları ve aralarındaki bağları arayüze vermek, istenen dalı silmek. | 6 | 3 |
| `arayuz.pencere` | Arboris'i ayrı bir uygulama penceresinde açar: adres çubuğu ve sekme yoktur, kendi simgesi vardır. | 0 | 1 |
| `arayuz.sunucu` | Dal'ın yerel arayüzü: tarayıcıda açılan sohbet ekranı, ama hiçbir şey bilgisayardan çıkmaz. | 28 | 1 |
| `arb` | Arboris dilinin ilk motoru. Yalnız Python standart kütüphanesi kullanır. | 0 | 0 |
| `arb.__main__` | (Bu dosyanın açıklaması henüz yazılmadı.) | 1 | 0 |
| `arb.agac` | Program ağacı. Düğümler okunur ve değiştirilir; eşitlikte yer bilgisi sayılmaz. | 0 | 5 |
| `arb.calistirici` | Çalıştırıcı: ağaç bir kez Python fonksiyonlarına hazırlanır, sonra çalışır. | 6 | 1 |
| `arb.cozumleyici` | Bloklar ve program ağacı: girintiden blok, satırlardan ağaç çıkarır. | 3 | 2 |
| `arb.degerler` | Dilin değerleri ve yazıya dökülmeleri. | 1 | 4 |
| `arb.dokunus` | İçi görünmeyen bir fonksiyonun girdisine ne yaptığını izler. | 1 | 2 |
| `arb.hata` | Dil hataları. Alanlar metinden ayrı olarak da okunabilir. | 0 | 6 |
| `arb.islemler` | İşlemler ve hazır fonksiyonlar: değer alır, değer verir. | 3 | 2 |
| `arb.kelimeler` | Kelime okuyucu: yazıyı sayı, metin, ad, işaret ve açıklama parçalarına ayırır. | 1 | 3 |
| `arb.komut` | Komut satırı: python -m dal.arb program.arb | 5 | 1 |
| `arb.yazici` | Ağaçtan yeniden yazı üretir, istenen dilde. | 3 | 3 |
| `arb.yol` | Değerin nasıl çıktığını gösterenler: yol, nereden, dokunuş. | 5 | 1 |
| `ayarlar` | Kullanıcı ayarları (``~/.dal/ayarlar.json``): arayüz dili ve depolama yerleri. | 0 | 3 |
| `bilesenler` | Ek bileşenler: Arboris'in çekirdeğine gerekmeyen, isteyenin uygulamanın içinden kurduğu parçalar. | 3 | 1 |
| `bilgi` | Bilgi: Dal bilgi sorularını ezberinden değil, Vikipedi derleminde arayarak ve kaynağını göstererek cevaplar. | 0 | 0 |
| `bilgi.__main__` | python -m dal.bilgi dizin --derlem KLASÖR   \|   python -m dal.bilgi sina --derlem KLASÖR | 3 | 0 |
| `bilgi.belgeler` | Belgeler: kullanıcının sürükleyip bıraktığı dosyalardan yerel kütüphane. | 2 | 1 |
| `bilgi.cevap` | Bilgi sorusunu derlemde arayıp kanıtıyla cevaplamak. | 2 | 1 |
| `bilgi.dizin` | Derlemden yerel arama dizini (SQLite FTS5). | 0 | 7 |
| `bilgi.formul_cevap` | Belgeden öğrenilmiş formüllerle soru cevaplamak. | 2 | 2 |
| `bilgi.ogren` | Belgeden öğrenmek: metinden formül ve sabit çıkarıp kitabın kendi örnekleriyle sınamak. | 1 | 2 |
| `bilgi.sinav` | Bilgi sınavı: derlemin kendi cümlelerinden otomatik sorular; Dal'ın cevapları puanlanır. | 2 | 1 |
| `bilgi.soru` | Bilgi sorusu kalıpları. Yalnızca kuralların anlayamadığı cümlelere bakılır (hesap önce gelir). | 0 | 2 |
| `bolucu` | Kendi Türkçe sözcük bölücümüz (bayt yedekli BPE). Hazır kütüphane kullanılmaz. | 1 | 0 |
| `bolucu.__main__` | ``python -m dal.bolucu egit <derlem> --cikti <klasör>`` | 1 | 0 |
| `bolucu.bpe` | Bayt yedekli BPE: eğitim, kodlama, çözme ve kendi dosya biçimimiz. | 1 | 8 |
| `bolucu.hat` | Derlemden sözcük bölücü: say → eğit → ölç → kaydet. Tek komut: | 4 | 1 |
| `bolucu.on_bolme` | Ön bölme: metni BPE'nin üzerinde çalışacağı ön parçalara ayırır. **Kayıpsızdır.** | 0 | 2 |
| `core` | Dal çekirdeği: veri modeli, sınır dili, kanıt, yaşam döngüsü ve depo. | 0 | 0 |
| `core.birikim` | Birikim: her alanda ortak parça kütüphanesi. Çözülen iş, sonraki işin yapı taşı olur. | 4 | 20 |
| `core.boundary` | Sınırlar ve istisnalar (tasarım belgesi, bölüm 6). | 2 | 2 |
| `core.branch` | Dal: sistemin tek bilgi birimi (tasarım belgesi, bölüm 5). | 4 | 19 |
| `core.degerler` | Değerleri türüyle yazma: JSON'da ``(1, 2)`` ile ``[1, 2]`` aynı yazılır, burada ayrı kalır. | 0 | 5 |
| `core.evidence` | Kanıt sayaçları ve onlardan türetilen güven (tasarım belgesi, bölüm 5, 10, 13). | 0 | 15 |
| `core.expr` | Sınır ifade dili (tasarım belgesi, bölüm 6). | 0 | 5 |
| `core.gorunum` | Salt okunur görünüm: düşünen katmanın dallara bakışı (mimari ilke, 3 Aralık). | 2 | 1 |
| `core.ids` | İçerikten türetilen dal kimlikleri (tasarım belgesi, bölüm 5). | 0 | 1 |
| `core.kollar` | Kollar: tek akıl, aynı anda birçok iş. Bekleyen kol kapanır, yer kaplamaz. | 0 | 1 |
| `core.lifecycle` | Dal yaşam döngüsü (tasarım belgesi, bölüm 9, 10, 13). | 1 | 17 |
| `core.store` | Dal deposu (tasarım belgesi, bölüm 13, 15, 17). | 3 | 15 |
| `denetim` | python -m dal.denetim  —  Arboris'in sağlık kontrolü. Hangi araçla ne yapılırsa yapılsın, | 2 | 0 |
| `deney` | Gerçek deneyler: Arboris yalnızca dünyayla (simülasyon, yorumlayıcı, derlem) etkileşir; cevap verilmez. | 0 | 0 |
| `deney.__main__` | python -m dal.deney fizik [--cikti KLASÖR] [--olcum 50] [--sinama 200] [--tohum 1] | 1 | 0 |
| `deney.fizik` | G1 — Fizik: Arboris yasaları **ölçümlerden** bulur. | 0 | 1 |
| `derlem` | Derlem: Vikipedi dökümünden temiz Türkçe metin ve tartışma sayfalarından konuşma derlemi. | 0 | 0 |
| `derlem.__main__` | ``python -m dal.derlem hazirla <döküm> --cikti <klasör>`` | 1 | 0 |
| `derlem.duzmetin` | Düz metin dosyalarından (ör. indirilen romanlar) derlem parçaları kurar. | 0 | 0 |
| `derlem.hat` | Derlem hattı: Vikipedi dökümünden temiz, tekrarsız, kaynağı kayıtlı Türkçe metin. | 2 | 2 |
| `derlem.ingilizce` | İngilizce derlem: insan yazımı, lisansı uygun, ChatGPT öncesi İngilizce metin. | 1 | 0 |
| `derlem.romanlar` | Romanlar: Vikikaynak'tan telifi düşmüş Türkçe edebiyat metinlerini indirir. | 0 | 0 |
| `derlem.satir` | Derlem satırlarını paragraf listesine çevirir: makale (``paragraflar``) ya da konuşma (``mesajlar``). | 0 | 2 |
| `derlem.tartisma` | Vikipedi tartışma sayfalarından konuşma derlemi. | 2 | 1 |
| `derlem.viki` | Vikipedi işaretlemesinden (wikitext) düz Türkçe metin. | 0 | 2 |
| `dil` | Dil katmanı: Türkçe cümleyi anlamak (niyet), cevabı kurmak, açıklamak ve sohbeti yürütmek. | 0 | 0 |
| `dil.__main__` | Komut satırında Dal ile konuşma. | 5 | 0 |
| `dil.a4_sinavi` | A4 sınavı: belirsiz bir istekte Arboris tahmin mi ediyor, soru mu soruyor? **Yalnızca ölçüm içindir.** | 2 | 0 |
| `dil.aciklama` | Açıklama planı: Dal ne zaman, ne kadar açıklayacağına içerikten karar verir. | 3 | 1 |
| `dil.anlam` | Konuşmadan anlam çıkarma: "kedimin adı Pamuk, çok tatlıdır" → "Yazdığına göre kedinin adı Pamuk." | 2 | 4 |
| `dil.anlama` | Anlama: Türkçe cümleden niyete. | 2 | 17 |
| `dil.anlama_karsilastir` | Anlama modelini kurallarla karşılaştırmak: anlama sınavındaki işaretli mesajlarda (SURUM_1, A1 ve A5). | 4 | 1 |
| `dil.anlama_sinavi` | Anlama sınavı: "Arboris derdimi yüzde kaç anlıyor?" | 0 | 2 |
| `dil.anlayicilar` | Dal'ın hangi anlayıcılarla çalışacağını seçmek ve kurulu anlama modellerini bulmak. | 6 | 5 |
| `dil.ayrinti` | “Daha detaylı açıkla”: yeteneklerin ayrıntısı, bölüm bölüm. | 1 | 1 |
| `dil.degerlendir` | Anlayıcıları ölçmek: aynı veri, aynı ölçüt, her anlayıcı için. | 2 | 3 |
| `dil.durum` | Zamanla değişen durumlar: "I live in Ankara", sonra "I moved to Izmir" → artık Ankara kesin söylenmez. | 2 | 2 |
| `dil.etiketle` | Kaydedilmiş cümleleri etiketlemek: her cümlenin anlamını kullanıcı yazar. | 1 | 0 |
| `dil.fiil` | Fiili kök ve eklerinden çözer: bir sözün istek olup olmadığını söyleyişten değil, eklerin anlamından çıkarır. | 1 | 2 |
| `dil.hatira` | Konuşma hafızası, bütün konuşmalar: "kedimin adı ne" → "bunu bana 12.12.2026 tarihinde söylemiştin: …". | 3 | 3 |
| `dil.ingilizce` | İngilizce konuşma: dili tanımak, İngilizce isteği niyete çevirmek, sonucu İngilizce söylemek. | 1 | 4 |
| `dil.istek_analizi` | Uzun bir isteği maddelere ayırmak: "anladıklarım şunlar, doğru mu?" | 1 | 1 |
| `dil.konusma` | Konuşma hafızası: konuşmanın tamamında aramak ve önceki sonuçları yeniden kullanmak. | 1 | 1 |
| `dil.llm` | İsteğe bağlı yerel dil modeli: yalnızca *niyet* çıkarır, cevabı asla vermez. | 2 | 1 |
| `dil.metin` | Türkçe metin katmanı: küçük harf, sayıların yazımı ve okunuşu, ekler. | 0 | 28 |
| `dil.model` | Öğrenilmiş anlayıcı: harf düzeyinde küçük model ve onun dosya biçimi, eğitimi, girdi dili. | 0 | 0 |
| `dil.model.ag` | Anlama modeli: harf düzeyinde kodlayıcı–çözücü dönüştürücü. | 0 | 2 |
| `dil.model.anlayici` | Öğrenilmiş anlayıcı: eğitilmiş anlama modeliyle cümleden niyet. | 5 | 2 |
| `dil.model.dosya` | ``.dalm``: modelin kendi ağırlık dosya biçimi. PyTorch gerektirmez. | 0 | 7 |
| `dil.model.egit` | Anlama modelini eğitir ve ``.dalm`` dosyasına yazar. | 6 | 0 |
| `dil.model.onisleme` | Öğrenilmiş anlayıcının girdi ve çıktı dili. PyTorch gerektirmez. | 3 | 3 |
| `dil.ogret` | Öğretme modu: Dal'la konuşarak sohbet verisi toplamak. | 4 | 0 |
| `dil.ozet` | Çıktı bütçesi: hiçbir cevap destana dönüşmesin — nereden gelirse gelsin. | 0 | 1 |
| `dil.roller` | Eklerden anlamak: Türkçe hesap cümlelerini sözcük sırasına değil, eklerin verdiği **rollere** bakarak çözmek. | 2 | 1 |
| `dil.sema` | Niyet şeması: bir cümlenin anlamının tek ve kanonik JSON biçimi. | 2 | 10 |
| `dil.sohbet` | Sohbet: anlaşılan niyeti Dal'ın dallarına, doğrulayıcısına ve kanıtına bağlar. | 42 | 8 |
| `dil.uretec` | Anlama modeli için Türkçe eğitim verisi üreteci. | 2 | 2 |
| `dil.zincir` | Çok adımlı hesap: cümleyi sıralı adımlara böler (“47'yi 36 ile çarp, sonra 12 ekle”). | 1 | 1 |
| `dongu` | Arboris döngüsü: iş kuyruğunu sırayla, kaldığı yerden ve sen uğraşmadan yürütür. | 0 | 0 |
| `dongu.__main__` | python -m dal.dongu <komut>  —  Arboris döngüsü (ayrıntı: ``dal.dongu.kuyruk``). | 2 | 1 |
| `dongu.ilerleme` | Uzun işlerin döngüyle konuşması: ilerleme bildirimi, durma isteği, uyku engeli. | 0 | 5 |
| `dongu.kuyruk` | Arboris döngüsü: iş kuyruğunu sen uğraşmadan, sırayla ve kaldığı yerden yürütür. | 1 | 2 |
| `dunya` | Dünya: alandan bağımsız doğrulayıcı arayüzü (simülasyon kapısının 3. koşulu). | 9 | 4 |
| `harita` | python -m dal.harita [--denetle]  —  Sistem haritası: hangi dosya neyi kullanıyor, kim onu kullanıyor. | 0 | 1 |
| `interfaces` | Modül sözleşmeleri (tasarım belgesi, bölüm 4 ve 8). | 3 | 11 |
| `internet` | İnternetli sohbet: Arboris'in yalnızca kullanıcının bilerek açtığı ayrı pencerede internete çıkması. | 0 | 1 |
| `internet.bilgi` | İnternetten sınanarak öğrenilenler: Python belgesinde örnekleri Arboris'in kum havuzunda tutan tanımlar. | 1 | 2 |
| `internet.getir` | İnternetten getirme: yalnızca izinli sitelere ve kullanıcının verdiği adrese, her bağlantı kaydedilerek. | 1 | 3 |
| `internet.kavram` | Sade bir cümleyle kavram öğrenmek: "en büyüğü bulmayı öğren", "sıralamayı öğren". | 4 | 2 |
| `internet.pybelge` | Python belgelerinden sınayarak öğrenmek: bak, çalıştır, karşılaştır; yalnızca tutanı öğren. | 1 | 3 |
| `internet.vikipedi` | Vikipedi'den kaynaklı bilgi: yerel dizinde cevap yoksa, internetli pencerede. | 1 | 1 |
| `internet.yardimci` | İnternetli pencerenin adımları: ne zaman, nereye bağlanılacağı ve cevabın nasıl kurulacağı. | 8 | 1 |
| `invent` | Yapı taşı icadı: hazır plan yok; genel liste işlemlerinden program arama ve kütüphane öğrenme. | 3 | 2 |
| `invent.dsl` | Yapı taşı icadının dili: genel liste işlemleri + rakam gösterimi + hafızadaki tablolar. | 0 | 4 |
| `invent.engine` | İcat döngüsü: işleri dene, çözülenlerden parça çıkar, kalanları yeni parçalarla yeniden dene. | 8 | 2 |
| `invent.search` | Program araması ve kütüphane öğrenme. | 1 | 3 |
| `katki` | Katkı paketleri: kullanıcılar Arboris'e öğrettiklerini isterlerse geliştiriciyle paylaşır. | 6 | 1 |
| `kod` | Kod dünyası: Dal programlama dillerini ezberle değil, deneyerek öğrenir. | 0 | 0 |
| `kod.__main__` | python -m dal.kod [görev adı]  —  Dal Python'u keşfeder, görevleri çözer ve açıklar. | 17 | 0 |
| `kod.acikla` | Kod açıklama: verilen Python kodunu satır satır, atlastaki kendi gözlemlerine dayanarak açıklar. | 4 | 11 |
| `kod.acikla_sinavi` | P1 sınavı: kod açıklama. **Yalnızca ölçüm içindir; hiçbir eğitimde kullanılmaz.** | 0 | 1 |
| `kod.adim` | Adım adım arama: listede (ya da 0'dan n'e) gezerken bir durumu güncelleyen programları arar. | 4 | 1 |
| `kod.aktar` | Aktarma: izleyerek bulunan programı Arboris'in hafızasındaki program biçimine çevirir. | 9 | 1 |
| `kod.amac` | Ne işe yarıyor: bir fonksiyonun amacını, çağrıldığı yerlerden kanıtıyla çıkarır. | 1 | 2 |
| `kod.amac_ogren` | Amaç öğrenme: adı belli fonksiyonlardan "böyle bir işe ne ad verilir" bilgisini çıkarır. | 1 | 3 |
| `kod.atlas` | Python atlası: Arboris'in Python'un yapı taşlarını **kendisi deneyerek** öğrendiği bilgi. | 1 | 6 |
| `kod.cagri_izi` | Çağrı izi: testler çalışırken hangi fonksiyonun hangisini gerçekten çağırdığını gözler. | 0 | 2 |
| `kod.cekirdek` | Ortak çekirdek: dilden bağımsız kavramlar ve Dal'ın onlar hakkındaki kendi bilgisi. | 0 | 4 |
| `kod.cozucu` | Görev çözücü: Dal programı örneklerden kurar, gerçek dilde doğrular ve ne yaptığını ayrıntılı açıklar. | 13 | 9 |
| `kod.cumle` | Cümleden program: örnek istemeden, cümlenin sözcüklerini yapı taşlarına bağlayarak program kurmak. | 8 | 8 |
| `kod.cumle_cevap` | Cümleden kurulan programı sohbette anlatmak, sormak ve onaylanınca saklamak (programı ``dal.kod.cumle`` kurar). | 7 | 1 |
| `kod.cumle_sinavi` | Cümleden program sınavı: örnek verilmeden, yalnızca cümleyle istenen programların kaçı doğru yazılıyor? | 3 | 1 |
| `kod.derin` | Genel arama: küçük ifadelerden büyüklerini kurar, aynı işi görenlerden yalnızca en kısasını tutar. | 5 | 2 |
| `kod.diller` | Dillerin eylem katalogları. Dal eylemleri isimsiz kutular olarak görür. | 3 | 6 |
| `kod.etkilesim` | Kullanıcıyla konuşan program: soru soran, rastgele sayı tutan, bir şey olana kadar süren küçük programlar. | 3 | 4 |
| `kod.etkilesim_aralik` | Bir sayı aralığını dolaşan tarifler: "1'den 100'e kadar 3'e bölünen sayıları yaz", "10'dan 0'a kadar geriye say". | 0 | 1 |
| `kod.etkilesim_canta` | İçine bir şey konan, çıkarılan, sayılan listeler: "çantam boş olsun", "çantama iksir ekle", "çantamda iksir varsa". | 4 | 1 |
| `kod.etkilesim_cevap` | Etkileşimli programı sohbette anlatmak, oynatmak, sözle düzeltmek ve onaylanınca saklamak. | 7 | 1 |
| `kod.etkilesim_deger` | Kullanıcının adlandırdığı değerler: "canım 100 olsun", "paramdan 15 düş", "canavarın canı 0 olursa". | 1 | 2 |
| `kod.etkilesim_oku` | Tariften etkileşimli program: kullanıcının kendi cümlelerini ``dal.kod.etkilesim``in araçlarına bağlar. | 10 | 2 |
| `kod.etkilesim_sans` | Şansa bağlı işler: "yüzde 50 ihtimalle …, değilse …", "üçte bir ihtimalle", "yüzde 70 elma, yüzde 30 armut". | 2 | 2 |
| `kod.etkilesim_tamam` | Yarım anlaşılan tarifi tamamlamak: takıldığım kısmın yerine kullanıcının yeni sözünü koymak. | 3 | 1 |
| `kod.gorev` | Kod görevleri: açıklamayla değil örnekle verilir ("bu girdiye bu çıktı"). | 0 | 10 |
| `kod.gozlem` | Bilinmeyen fonksiyonu gözleyerek öğrenme: çalıştırır, girdisine ne yaptığına bakar, ne olduğunu çıkarır. | 12 | 2 |
| `kod.ilgi` | Hafızadaki hangi dallar bu görev için açılır? Ötekiler kapalıdır: arama için o görevde yokmuş gibidirler. | 4 | 1 |
| `kod.istek` | Sohbetten gelen kod istekleri: "python'da şunu yaz: 3 -> 9, 5 -> 25". | 6 | 8 |
| `kod.k0` | K0 sınavı: Arboris örneksiz bir Türkçe cümleden kaç programı doğru yazabiliyor? | 3 | 1 |
| `kod.kalip` | Kalıp: Arboris'in hafızasında karşılığı olmayan bir işlemi kendi başına öğrenmesi. | 3 | 2 |
| `kod.kapsama` | Atlasın gerçek kodu ne kadar kapsadığı: kod derlemindeki çağrılar sayılır. | 1 | 1 |
| `kod.kesif` | Keşif: Dal eylemlerin anlamını deneyerek bulur. | 9 | 9 |
| `kod.kod_haritasi` | Kod haritası: Arboris kendi kodunu okur; hangi parça ne yapar, kimi kullanır, kim onu kullanır, kim sınar. | 1 | 1 |
| `kod.kod_haritasi_cevap` | Kod haritasıyla konuşmak: ``python -m dal.kod harita``. | 2 | 1 |
| `kod.kollu` | Kod görevlerini kollarla çözmek: her görev bir kol, beyin çekirdeği en umutlu kola verir. | 8 | 1 |
| `kod.kum_havuzu` | Kum havuzu: denenen kodun çalıştığı kapalı alan. | 0 | 11 |
| `kod.ogretim` | Örnekle öğretmek: bir programı adıyla öğretmek, sonra adıyla istemek ve genişletmek. | 9 | 5 |
| `kod.olcum` | Kod yazma ölçümü: çözücü, 109 görevlik kod sınavını **modelsiz** ne kadar çözüyor? | 8 | 4 |
| `kod.rastlanti` | Örneklere rastlantıyla kaç program uyardı? Bulunan programın kanıtı buna göre tartılır. | 1 | 1 |
| `kod.taslar` | Yapı taşları: Arboris'in Python'da kendi denemeleriyle öğrendiği hazır yapılar, çözücünün parçası olur. | 5 | 11 |
| `kod.yapilar` | Yapılar: çözücünün genel arama (``dal.kod.derin``) için kullandığı küçük dil yapıları. | 0 | 6 |
| `kodderlem` | Kod derlemi: Arboris'in kod modeli için yalnızca insan yazımı, açık lisanslı Python. | 0 | 0 |
| `kodderlem.__main__` | python -m dal.kodderlem {indir,kur,hepsi}  —  Arboris'in kod modeli için kod derlemi. | 2 | 0 |
| `kodderlem.derle` | Kod derlemini kurar: kaynakları okur, süzer, tekrarları atar, parçalara yazar ve rapor çıkarır. | 1 | 1 |
| `kodderlem.indir` | The Stack (dedup) Python bölümünü indirir: istenen boyuta kadar, kaldığı yerden devam ederek. | 0 | 1 |
| `kodderlem.suzgec` | Kod derleminin süzgeci: hangi dosya eğitime girer, hangisi neden girmez. | 0 | 1 |
| `kodmodel` | P3: Arboris'in kendi kod modeli. Bölücü, derlemi kodlama, eğitim (onegitim ile) ve sınav. | 0 | 0 |
| `kodmodel.__main__` | python -m dal.kodmodel <komut>  —  Arboris'in kendi kod modeli (P3). | 6 | 0 |
| `kodmodel.bolucu` | Kod bölücüsü: Python kodu için kayıpsız, girinti dostu BPE. | 1 | 3 |
| `kodmodel.gorevler` | Kod modeli sınavı: 109 görev. **Yalnızca ölçüm içindir; hiçbir eğitimde kullanılmaz.** | 0 | 4 |
| `kodmodel.kodla` | Kod derlemini kimliklere çevirir: ``egitim.bin`` / ``dogrulama.bin`` (küçük uçlu ``uint16``). | 1 | 1 |
| `kodmodel.sinav` | Kod modeli sınavı: model fonksiyon gövdesini yazar, Arboris kum havuzunda sınar. | 2 | 3 |
| `kullanici` | Seni tanıma: kullanıcının kendisi hakkında söylediklerini aklında tutmak. | 2 | 2 |
| `learn` | Kendi kendine öğrenme: koşul keşfi, soyutlama, yöntem icadı ve alanlar arası aktarım. | 0 | 0 |
| `learn.conditions` | Koşul keşfi (tasarım belgesi, bölüm 12). | 1 | 2 |
| `learn.synthesis` | Soyutlama: biriken olgulardan kalıp (formül) çıkarmak. | 1 | 2 |
| `learn.transfer` | Alanlar arası aktarım: bir bölgede kanıtlanmış yöntemi benzer bir bölgeye taşımak. | 3 | 0 |
| `math` | Matematik alanı: aritmetik bölgesi, doğrulayıcısı ve tohum dalları. | 3 | 1 |
| `math.digits` | Basamak yöntemi: büyük sayıları rakam tablolarına indirerek toplama ve çarpma. | 0 | 2 |
| `math.expression` | Aritmetik ifade ayrıştırıcı: ``10 + 5 + 5`` → ikili işlem ağacı. | 0 | 5 |
| `math.plans` | Ayrıştırma planları: yöntem keşfinin arama uzayı. | 1 | 2 |
| `math.seeds` | Aritmetik bölgesinin tohum dalları (tasarım belgesi, bölüm 10). | 3 | 3 |
| `math.verifier` | Aritmetik doğrulayıcısı (tasarım belgesi, bölüm 11). | 2 | 5 |
| `onegitim` | Türkçe ön eğitim: derlemi kodla, dil modelini eğit, metin üret. | 0 | 0 |
| `onegitim.__main__` | ``python -m dal.onegitim {kodla, egit, ayar, egit-ayarli, uret, anlama, deney, kur, yokla, soz} …`` | 9 | 0 |
| `onegitim.anlama` | Ön eğitimli dil modelinin üzerine anlama: cümle → niyet. | 9 | 4 |
| `onegitim.ayarli` | Ekran kartına sığan en hızlı eğitim ayarını bulmak ve o ayarla eğitmek. | 1 | 1 |
| `onegitim.deney` | Tek komutluk deney: ön eğitim anlamaya katkı sağlıyor mu, uzlaşma yanlışları sıfırlıyor mu? | 5 | 2 |
| `onegitim.egit` | Ön eğitim: bir sonraki parçayı tahmin ederek Türkçe öğrenmek. | 3 | 3 |
| `onegitim.kodla` | Derlemi parça kimliklerine çevirip diske yazar: ön eğitim bunları doğrudan okur. | 3 | 1 |
| `onegitim.model` | Yalnız çözücülü dil modeli (GPT tarzı), elle yazılmış. PyTorch yalnızca motordur. | 1 | 4 |
| `onegitim.soz` | Söz modeli: Dal'ın cevabını kalıptan seçmek yerine kendi cümleleriyle yazması. | 10 | 3 |
| `onegitim.uret` | Eğitilmiş dil modeliyle metin üretmek (gözle denetim için). | 2 | 3 |
| `onegitim.yokla` | Bilgi yoklaması: ön eğitimli model derlemde okuduğu bilgileri ne kadar biliyor? | 2 | 2 |
| `ozellikler` | Özellikler: Arboris'e tek dosyayla yeni bir yetenek eklemek. | 0 | 4 |
| `ozellikler._sablon` | Şablon: yazı tura. Çalışan bir örnek; kopyala, adını değiştir, kendininkini yap. | 1 | 0 |
| `ozellikler.saat` | Saat hesabı: "22:30'dan 5 saat sonra saat kaç?", "90 minutes after 14:45". | 1 | 0 |
| `pipeline` | Çözüm hattı (tasarım belgesi, bölüm 8): yönlendirici, birleştirici, öğrenici ve 7 adım. | 5 | 2 |
| `pipeline.discovery` | Yöntem keşfi: üret → dene → kısıtla (Popper tarzı). | 6 | 1 |
| `pipeline.learner` | Kanıtı işleyen öğrenici (bölüm 10). | 8 | 2 |
| `pipeline.merger` | Doğrusal ara değerle birleştirme (bölüm 9). | 4 | 2 |
| `pipeline.pipeline` | Yedi adımlı çözüm hattı (tasarım belgesi, bölüm 8). | 15 | 5 |
| `pipeline.router` | Tablo tabanlı yönlendirici (bölüm 7). | 1 | 2 |
| `simulasyon` | Simülasyon: kuralları kodla tanımlı mini dünyalarda öğrenmeyi öğrenme deneyleri. | 0 | 0 |
| `simulasyon.__main__` | ``python -m dal.simulasyon``: simülasyon deneyi 1'i çalıştırır (asıl iş ``simulasyon.deney1``). | 1 | 0 |
| `simulasyon.deney1` | Simülasyon deneyi 1: öğrenmeyi öğrenme. | 6 | 1 |
| `simulasyon.dunyalar` | Simülasyon için mini dünyalar: kuralları kodla tanımlı, sayı tabanı ve işlem türü farklı. | 1 | 1 |
| `tampon` | Tampon model: Arboris'in kendi dil modeli hazır olana kadar kullanılan **geçici** sohbet katmanı. | 0 | 1 |
| `tampon.istemci` | Tampon modelle konuşmak: bu bilgisayardaki Ollama sunucusu (yalnızca 127.0.0.1). | 0 | 3 |
| `tampon.katman` | Tamponun işi: Arboris'in çekirdeği bir mesajı anlamadığında devreye girmek. | 4 | 2 |
| `tampon.kurallar` | Tampondan öğrenilen anlama kuralları: cümleyi değil, cümle ile çevirisi arasındaki **farkı** öğrenmek. | 0 | 2 |
| `topluluk` | Topluluk modelleri: başkalarının eğittiği modelleri paylaşmak ve kullanmak; serbest, ama etiketli ve ayrı. | 1 | 1 |
<!-- harita: otomatik bitiş -->
