![Arboris: bilgisayarında çalışan, kanıtını gösteren yapay zekâ](docs/gorseller/afis-tr.png)

# Arboris

**Türkçe** · [English](README.en.md)

> **Durum: erken geliştirme, sürüm 0.1 (alfa öncesi).** Geliştirme sırasında geçen `dal-proje-v82.3`
> gibi adlar *geliştirme paketlerinin sıra numarasıdır* (hafta.paket), ürün sürümü değildir. Bu depo
> haftada bir güncellenir; her haftanın paketleri birlikte gelir ve `v82` gibi etiketlenir. Arboris
> henüz 1.0'a yakın bile değil. 1.0 için tamamlanması gereken koşullar ve ara hedefler (0.2 … 0.9), ölçülebilir
> eşikleriyle [SURUM_1.md](SURUM_1.md) belgesinde.

**Yerel çalışan, kanıtını gösteren, "%100 eminim" demeyen bir yapay zekâ.**
Ana alanları yazılım, matematik ve bilim; Türkçe konuşur.

**Kendi yapay zekânı bir fikrin üstüne kurmak istersen:** [Arboris'in içi, tek sayfalık rehber](docs/REHBER.md)

### İndir ve dene

**[Son sürümün sayfası →](https://github.com/Sojo-JustHuman/Arboris/releases/latest)**: işletim sistemine uygun dosyayı indir, çift tıkla. Python ya da başka
bir şey kurman gerekmez; Arboris kendi penceresinde açılır ve yalnızca senin bilgisayarında çalışır.

| Sistem | Dosya | İlk açılışta |
|---|---|---|
| Windows | `Arboris-Windows.exe` | Dosya imzasız olduğu için Windows “bilgisayarınızı korudu” diyebilir: **Ek bilgi → Yine de çalıştır**. |
| macOS | `Arboris-macOS` | Sağ tık → **Aç** (ya da Terminal'de `xattr -d com.apple.quarantine Arboris-macOS`). |
| Linux | `Arboris-Linux` | `chmod +x Arboris-Linux && ./Arboris-Linux` |

Denemek için: `47'yi 36 ile çarpsana bi`, `nasıl buldun`, `python'da şunu yaz: 3 -> 9, 5 -> 25`, `split ne yapar`.
Bu paket Arboris'in çekirdeğidir; model eğitmek gibi ağır işler için aşağıdaki kaynak koddan kurulum gerekir.

## Neden

* **Yerel ve gizli.** Hiçbir şey bilgisayardan çıkmaz: konuşmalar, hafıza, bıraktığın belgeler. Tek istisna,
  senin bilerek açtığın "İnternetli sohbet" penceresi; orada da yalnızca isteğinin konusu gider.
* **Kanıtlı.** Her cevabın neye dayandığı görülebilir: hesap doğrulandı mı, kod testlerden geçti
  mi, bilgi hangi kaynakta yazıyor. Kanıt yoksa "bilmiyorum" der.
* **Şeffaf.** Arboris'in bildiği her şey bir *dal*dır; arayüzdeki dal haritasında hepsi, aralarındaki
  bağlarla birlikte görünür. Yanlış bir dalı silebilirsin.
* **Kendi bilgisi.** Arboris'in bilgisi ve eğitimi insan yazımı, lisansı uygun kaynaklardan ve
  kendi doğruladığı keşiflerden gelir; başka bir yapay zekânın ürettiği metinle eğitilmez.

![Dal haritası: solda Arboris'in bildikleri, sağda seçilen dalın nereden geldiği ve kaç kez sınandığı](docs/gorseller/harita-tr.png)

*Dal haritası: her bilginin nereden geldiği ve kaç kez sınandığı görünür.*

## Şu an ne yapabiliyor (dürüstçe)

![Sohbet: "47 çarpı 36 kaç" ve "nasıl buldun" sorularının cevapları](docs/gorseller/sohbet-tr.png)

* Hesap yapar, yöntemini açıklar; kendisine öğretilen yeni işlemlerden kural çıkarır.
* Örneklerden (girdi → çıktı) çalışan Python fonksiyonu kurar; Python kodunu çalıştırarak açıklar. Örnekler tam
  sayı, ondalıklı sayı (`2.5`), liste, metin ya da doğru/yanlış olabilir; yazdığı program yanlışsa
  `yanlış, [1, 2, 3, 4] -> 2.5` diye düzeltirsin.
* Programları **adıyla öğrenir** ("ortalama şu demek: …") ve sonra adıyla yazar, genişletir, birleştirir.
* Vikipedi dizininden ve bıraktığın belgelerden kaynak göstererek bilgi sorularını cevaplar.
* Ölçüm tablosundan fizik yasasını kendisi bulur ve yeni ölçümlerle sınar (deney modülü).
* **İngilizce de konuşur:** mesajın dilini tanır ve aynı dilde cevap verir (hesap, "how did you find it",
  kod istekleri, uzun isteklerde "anladıklarım" ve teslim raporu). İngilizcesi şimdilik kurallara
  dayanır; bilmediği bir şeyi Türkçe söyler ve bunu açıkça belirtir.
* Türkçe anlaması henüz büyük ölçüde kurallara dayanıyor; anlama ve konuşma modelleri geliştiriliyor.
  Yol haritası: [YOL_HARITASI.md](YOL_HARITASI.md).

## Bu haftanın yenilikleri (v82)

Her başlığın ayrıntısı aşağıdaki "Teknik ayrıntılar" bölümünde.

**Programlar ve öğrenme**
* **Örnekle öğretmek:** `hesap makinesi şu demek: (3, +, 4) -> 7, …` Arboris programı kurar, doğrular ve adıyla
  saklar; sonra `bana hesap makinesi yap`, `hesap makinesi programına üs alma ekle: …`
  ([ayrıntı](#örnekle-öğretmek-hesap-makinesi-şu-demek)).
* **Ondalıklı sayılar ve gerçek bölme:** `ortalama şu demek: [2, 4] -> 3.0, [10, 20, 30] -> 20.0, [1, 2, 3, 4] -> 2.5`
  → `sum(x) / len(x)`. "/" işlemini de diğer yapı taşları gibi Python'da kendi deneyerek buldu
  ([ayrıntı](#ondalıklı-sayılar-ve-gerçek-bölme)).
* **Yazdığı programı düzeltmek:** program yazdıktan hemen sonra `yanlış, [1, 2, 3, 4] -> 2.5`. Arboris önce
  programın o girdide ne verdiğine bakar, sonra yeniden kurar ([ayrıntı](#yazdığı-programı-düzeltmek-yanlış----)).
* **K0 sınavı ve yapı taşları:** `python -m dal.kod k0` örneksiz 30 cümleyle ölçer; Python'un hazır yapıları
  (`sorted`, `sum`, `max`…) çözücüye taş olarak girdi. Bugün 25/30 ([ayrıntı](#k0-örneksiz-cümleden-program)).
* **Sade cümleyle internetten kavram:** İnternetli sohbette `en büyüğü bulmayı öğren`; Türkçe belgede yoksa
  İngilizcesinde arar, onaylanan eşleşmeleri kendi sözlüğüne yazar
  ([ayrıntı](#sade-cümleyle-internetten-kavram-öğretmek)).
* **Kavramları birleştirmek:** `listeyi sırala sonra ters çevir`, `en büyük ile en küçüğün toplamı`.
* **Birikim ve kollar:** çözdükçe parça biriktirir; aynı anda birçok işi tek akılla yürütür
  ([birikim](#birikim-çözdükçe-güçlenmek), [kollar](#kollar-tek-akıl-aynı-anda-birçok-iş)).
* **Rust ile hızlı arama (isteğe bağlı):** kod çözücünün kafada çalıştırması Rust'ta; zor bir görevde 3,4 sn →
  1,6 sn. Kurmak için `kisayollar\15-Rust-Kur.cmd` ([ayrıntı](#kod-çözücü-rustta-isteğe-bağlı)).

**Konuşma**
* **Konuşma hafızası ve seni tanıma:** `az önce ne sordum`, `ilk sonucu 2 ile çarp`, `adım ne`. Kendin hakkında
  söylediklerini **Ayarlar**'dan silebilirsin ([ayrıntı](#konuşma-hafızası-ve-seni-tanıma)).
* **Adım adım hesap:** `47'yi 36 ile çarpıp 12 ekle, sonra 4'e böl`.
* **"Daha detaylı açıkla":** aynı metni tekrarlamaz, gerçekten ayrıntıya iner.
* **Kendisi hakkında dürüst cevap:** `kod yazabiliyor musun`, `nasıl çalışıyorsun` sorularını tampon değil
  Arboris cevaplar; yapamadığını "hayır" diye söyler.

**Arayüz ve güvenilirlik**
<!-- yalniz-yerel >>> -->
* **Donanım keşfinin ilk adımı (temel):** Dal'ın bilmediği bir cihazı deneyerek çözmesi için ilk çekirdek.
  Cihaza tek bir soyutlamadan erişilir (kanal: köprü kart bacağı, Bluetooth değeri ya da USB komutu, akıl için
  hepsi aynı). Gerçek donanım gelmeden aklı kurup sınamak için gizli kablolamalı bir taklit cihaz var; en basit
  keşif döngüsü kanalları okur, küçük bir değer yazar, neyin değiştiğini gözler ve kanıtlı neden-sonuç etkisini
  çıkarır (her denemede tutmazsa saymaz; denemeden sonra cihazı eski hâline döndürür).
* **Donanım keşfi — çoklu şema:** Dal her sensör için birçok aday açıklama (hipotez) tutar: onu hangi kanal, hangi
  tür ilişkiyle (açık/kapalı, oranlı, ters) sürüyor, ya da hiçbir şey. Hepsinin aynı dediği yer muhtemelen
  doğrudur; ayrıştıkları yer gerçek bilinmezdir, Dal tam orayı sınar. En bölücü testi seçer, gerçek cihazdan okur,
  tahmini tutmayan şemaları eler. Böylece etkiyi türüyle birlikte, az denemeyle çözer; çözemediğinde "belirsiz" ya
  da "açıklayamadım" der, uydurmaz. "Sabit" hep aynı değeri okuyan demektir; değer ortada da olabilir. `16-Donanim-Kesfi.cmd` ile (ya da `python -m dal.donanim`) çalışır. Henüz
  gerçek donanım yok.
* **Donanım keşfi — toleranslı ama kanıtlı (v82.58):** gerçek sensörün ölçeği farklıdır, etki bir eşikten sonra
  başlar, değer gürültülüdür ya da kendiliğinden kayar. Arboris böyle etkileri de görür, ama "yaklaşık tutuyor" diye
  kabul etmez: gerçek sürmeleri aynı sayıda **boş denemeyle** rastgele karıştırır; etki her gerçek denemede görülüp
  boş denemelerin hiçbirinde görülmezse söylenir. Rastlantı payı bir cihazın bütün adayları için toplam binde birle
  sınırlıdır. Biçim (orantılı, eşikli, artıyor, azalıyor) ara değerler ölçülerek bulunur; emin değilse "belirsiz".
  Görülmemiş 1.000 zor taklit cihazda gerçek etkilerin %99,2'si bulundu, yanlış etki 0; hiç etkisi olmayan 10.000
  cihazda uydurulan etki 0. Önceki sürüm aynı tür cihazlarda hiçbirini bulamıyordu. `python -m dal.donanim.olcum_zor`.
  Yavaş (gecikmeli) etkiler henüz görülmez.
* **Donanım paneli:** Soldaki “Donanım” düğmesi keşfe ayrı bir bölüm açar. “Cihazı keşfet”e basınca Arboris
  bilmediği bir taklit cihazı çözer ve iki şeyi gösterir: **aklındaki şemalar** (her sensör için tuttuğu aday
  açıklamaların adım adım nasıl daraldığı — 10 adaydan 1’e), ve **keşfettiği etkiler** (tür ve kanıtıyla, dal
  olarak). Bu dallar aynı anda dal haritasına ve canlı panele de düşer. Böylece hem aklının içi hem ürettiği
  bilgi tek yerde görünür.
* **Donanım keşfi — güvenlik:** Keşif artık kurallı. Okumak her zaman serbest; bir kanalı sürmeden önce, cihaz
  başına güven ayarına göre davranır. “Dikkatli” modda bir kanalı ilk kez sürmeden önce izin ister; izin yoksa
  sürmez, o kanalın sürdüğü sensör “belirsiz” kalır (dürüstçe: “deneyemedim”). “Salt-okur” modda hiç yazmaz,
  yalnızca gözler. Bir kanalı yazıp geri aldıktan sonra cihaz eski hâline dönmezse o kanalı “geri alınamaz” diye
  işaretler, bir daha sürmez, ve o etkinin dalına bir uyarı koyar. Böylece Dal bilmediği bir cihazı çözerken onu
  bozmamaya çalışır; yasak değil, dikkat.
* **Donanım keşfi — kanıtlı dal ve canlı gösterim:** Keşfettiği her etki artık Dal'ın öbür bilgileri gibi bir dal
  oluyor: bölgesi cihaz, türü genel kural, kökeni “keşfedildi”, kanıtı kaç denemede tuttuğu. Dal haritasında
  “Donanımda keşfettikleri” altında, cihaz cihaz görünüyor; dala tıklayınca “deneyerek buldu, söylenerek değil”
  diye kökeniyle açıklanıyor. Canlı panelde sağ üstteki “keşif dene” düğmesi bir taklit cihazı keşfeder ve bulduğu
  etkiler panelde tek tek dal olarak belirir; yani otonomi artık kara kutu değil, görünür ve kanıtlı.
* **Donanım keşfi — birikim (öğrendikçe hızlanır):** Arboris bir cihazı çözünce onun **kimlik kartını** da dal
  olarak saklar: tanıttığı kanallar, hangilerini sürüp eski hâline döndürebildiği, hangisinin geri alınamaz çıktığı
  ve çözdüğü şema. Benzer bir cihazla karşılaşınca bu kartı bulur. Bilmediği cihazda kanalları tek tek, dikkatle
  sürer; tanıdığında güvenle sürdüğü kanallara birer açık/kapalı kodu verip hepsini birkaç **ortak testle** birlikte
  ayırır, orada geri alınamaz çıkan kanala hiç dokunmaz, yeni kanalları yine tek tek dener. Önbilgi yalnızca
  hangi testin yapılacağını seçer; hiçbir şeyi kendisi doğru saymaz, eleme hep bu cihazdan okunanla yapılır. Önceki
  şema burada tutmazsa bunu söyler ve yeniden öğrenir. Ölçüm (her cihaz bir kez bilgisiz, bir kez biriktirerek;
  doğruluk gizli kablolamayla): aynı modelin ikinci biriminde **9 test → 3 test**, benzer ama farklı bir modelde
  **10 test → 4 test** (v82.58'den beri bilgisiz keşif, "sabit" demeden önce bir test daha yapıyor); geri alınamaz değişiklik ikisinde de **1 → 0**, yanlış etki 0. Bedeli de açık: dokunmadığı
  kanalın etkisini "burada denemedim, önceki cihazdan biliyorum" diye ayrıca söyler, dal olarak kaydetmez. Donanım
  panelinde cihaz seçilip keşfedilebilir, “Birikimi ölç” düğmesi bu tabloyu gösterir (senin dallarına yazmaz);
  `python -m dal.donanim` da sonunda aynı tabloyu basar. Bu ölçüm, takılan bir kanaldan sonraki testlerin yanlış
  değerlendirildiği bir hatayı da ortaya çıkardı; düzeltildi.
* **Donanım keşfi — kanallar arası etki, bulduğu gibi bırakma (v82.59):** değiştirilebilen kanallar artık aynı zamanda
  gözlenir; "p1 değişince p3 de değişiyor" türünden etkiler de boş denemeli kanıttan geçer. Keşif cihazı baştan
  kapatmaz: her denemeden sonra sürdüğü kanalı ve onun değiştirdiği öbür kanalları asıl değerlerine koyup okuyarak
  doğrular. Her biri başka türden 1.000 taklit cihazda 1.604 kanallar arası etkinin 1.596'sı bulundu, yanlış etki 0;
  başladığı değere dönmeyen cihaz 2.000'de 1.769'dan **0**'a indi. Gerçek cihazda henüz denenmedi. Ölçüm:
  `docs/olcumler/2026-12-18-donanim-kanallar-arasi.md`.
* **Kumanda (v82.60):** keşifte çalıştığı görülen her parça kendiliğinden düğme olur; ad vermek gerekmez. İki değerliler
  aç/kapat, parlaklık gibi artıp azalanlar basınca kaydırma çubuğu açar. Arboris her basışı okuyup doğrular, cihaz almadıysa
  söyler. Denenmemiş, geri alınamaz ya da can damarı kanal düğme olmaz; salt-okur modda düğmeler kapalıdır.
<!-- <<< yalniz-yerel -->
* **Kendi penceresi (v82.68):** Arboris artık tarayıcı sekmesinde değil, adres çubuğu olmayan ve kendi simgesi olan ayrı
  bir pencerede açılır; pencereyi kapatınca Arboris de kapanır. Yeni bir
  şey indirilmez: bilgisayardaki Edge, Chrome, Brave ya da Chromium kullanılır, yoksa eskisi gibi tarayıcıda açılır.
  Eski görünüm: `python -m dal.arayuz --tarayici`.
<!-- yalniz-yerel >>> -->
* **Android'e Wi-Fi'dan bağlanma (v82.67):** her Android bir kez kabloyla, Android 11 ve sonrası kablosuz hata ayıklama
  koduyla bağlanır. Yalnızca yerel ağ adresi kabul edilir; cihaza ulaşılamazsa açılan ağ kapısı geri kapatılır,
  "Wi-Fi bağlantısını kapat" düğmesi vardır. Wi-Fi'dan bağlıyken ağı etkileyebilecek ayarlara yazılmaz. Yedek, dallar ve
  kumanda düğmeleri ağ adresine değil cihazın değişmeyen numarasına bağlıdır. Taklit cihazla sınandı.
* **"Kur" düğmesi (v82.66):** Bluetooth ya da kart için gereken küçük parça yoksa Donanım penceresi "Kur" düğmesi
  gösterir: ne indirileceğini söyler, onay alır, kurar ve yeniden tarar. Windows, Mac ve Linux'ta aynıdır; kapatıp
  açmak gerekmez. Python'u işletim sistemi yönetiyorsa (Debian, Ubuntu) zorlamaz, hangi komutun gerektiğini yazar. Hazır pakette bu parçalar içinde gelir.
* **Bluetooth (v82.65):** düşük enerjili Bluetooth (BLE) cihazlara bağlanır. Marka ve model bilmez; cihaz hangi değerleri
  tanıtıyorsa onları kanal yapar. Eski değeri okunamayan parçaya, yazılım güncelleme ve sağlık hizmetlerine yazmaz;
  şifre isteyeni zorlamaz. Klasik Bluetooth'lu kulaklıkların sesi bu yolla yönetilemez. ESP32 kart yazılımı da isteğe
  bağlı olarak kablosuz çalışır. Yalnızca sahte cihazlarda denendi.
* **Her cihaz için (v82.65):** ortak koda telefon ya da marka bilgisi girerse test düşer; bağlan, keşfet, konuşarak yönet
  akışı adı, aralığı ve kablolaması rastgele cihazlarda sınanır. İki yöne dönen motorda "durdur" 0 yazar. Yalnızca bir
  şey yazılınca değer bildiren sensörler de artık çözülüyor. [Ölçüm](docs/olcumler/2026-12-19-donanim-her-cihaz.md)
* **Cihazla konuşma (v82.64):** bağlı cihaz sohbetten yönetiliyor: "lambayı aç", "biraz kıs", "motoru durdur",
  "lambayı 100 yap", "sıcaklık kaç", "geri al". Model kullanmaz, kurallıdır. Cümledeki her sözün karşılığı
  bulunmadan cihaza dokunmaz: "5 dakika sonra kapat" ya da "açma" komut sayılmaz, birden çok parça uyuyorsa sorar.
  Yalnızca keşifte çalıştığını gördüğü parçayı sürer. "Burası karanlık oldu" gibi dolaylı sözleri anlamaz. Sahte
  kartta denendi; gerçek cihazda henüz denenmedi.
* **Kumanda gerçek telefonda çalıştı, hızlandırıldı (v82.63):** ekran parlaklığı düğmeyle değişti, ama bir basış bir
  dakikaya yakın sürüyordu. Artık her basışta bütün ayarlar değil, yalnızca gerekenler okunur ve geçen süre ekranda
  yazar. Yeni süre gerçek telefonda henüz ölçülmedi.
* **Beklemeyi öğrendi (v82.63):** gerçek parçalar hemen tepki vermez; ısıtıcı yavaş ısınır. Arboris her parçanın
  etkisinin kaç saniyede oturduğunu ölçüp o kadar bekler. Geciken taklit cihazlarda bulduğu etki 2.027'de **257'den
  1.723'e** çıktı, yanlış etki yine 0. Bedeli: keşif belirgin biçimde uzar (taklit cihazda ortalama 3-11 dakika). Kayıt:
  `docs/olcumler/2026-12-19-donanim-bekleme.md`.
* **Kendi yaptığın kart (v82.62):** Arboris artık ESP32 ve Arduino gibi kartlara USB'den bağlanır. Karta yüklenen küçük
  yazılım (`kartlar/arboris_kart`) parçalarını kendisi tanıtır; komutlar parça parça gider, kartta birleşir, yolda
  bozulan satır atılıp yinelenir (CRC-16). Düğmeye basınca keşifte bulunan sensörden işin olup olmadığını da ölçer
  ("ışık 305 → 385"). Kart yoksa panelde **Sahte kart** ile denenir. Yazılım bilgisayarda derlenip sahte pinlerle
  sınandı; **gerçek kartta henüz denenmedi**. Anlatım: `kisayollar/KART-BAGLAMA.txt`.
* **Keşif hızı, ilerleme ve Durdur (v82.61):** gerçek cihazda keşif dakikalarca "keşfediyor"da kalıyordu. Bir tam okuma
  2,4 saniyeden 1,2'ye, deneme başına cihaz çağrısı 16'dan 9'a indi. Panel kaç deneme yapıldığını ve geçen süreyi gösterir;
  "Durdur" değerleri yerine koyup o ana dek kanıtlananı verir. Keşif sürerken sohbet beklemez.
* **Donanım keşfi — gerçek cihaz (taşıyıcı + güvenlik zarfı):** Keşif artık taklit cihazda olduğu gibi gerçek
  bir cihazda da çalışır; değişen yalnızca aradaki **fiş**tir. Arboris cihazın ne olduğunu bilmez (kodda "telefon"
  ya da "Samsung" geçmez); yalnızca adsız kanalları olan bir alet görür. Fişin dili ayrı bir katmandır (taşıyıcı):
  bugün USB hata ayıklama (ADB) ve testler için bir taklit taşıyıcı var; cihaza özel tek satır yoktur. İki ayrı
  ayar, ikisi de kullanıcının elinde: **erişim seviyesi** (sınırlı < orta < tam — neye uzanılacağı) ve **yazma
  modu** (salt-okur < dikkatli < serbest — nasıl dokunulacağı). "Başkasının cihazı gitmesin" sözünü kuralla değil
  güvenli varsayılan ve açık uyarıyla tutar: varsayılan salt-okur (hiç yazmaz); ilk yazmadan önce cihazın tüm
  değerleri bir yedek dosyasına alınır; her denemeden sonra değer eski hâline konur, keşif bitince fark varsa
  gösterilir ve geri yüklenir; program yarıda çökerse sonraki bağlanışta geri yükleme önerilir; fişin **can damarı**
  kanallarına (bağlantıyı kesecek ayarlar) hiç yazılmaz; yapılan her yazma dökümde durur (kanal, eski→yeni, geri
  alındı mı, korundu mu). Panelde “Donanım > Gerçek cihaz” sekmesi bu akışı yürütür; gerçek telefon için adım adım
  anlatım `kisayollar/DONANIM-GERCEK-CIHAZ.txt` dosyasında. Telefona hiçbir şey kurulmaz, kişisel veri okunmaz, her
  şey yerelde kalır. Sıradaki adım: keşfedilen etkiye dil bağlama (“ışığı aç”).
* **Telefonu bulma ve “neden göremiyorum?” teşhisi:** Arboris ADB’yi artık yalnızca PATH’te değil, bilinen
  klasörlerde de arar (`C:\platform-tools` gibi; PATH’e eklemek gerekmez). Telefon görünmezse panel nedenini ve
  ne yapılacağını söyler: ADB yok, cihaz görünmüyor (sürücü / kablo / USB hata ayıklama), bu bilgisayara izin
  verilmemiş ya da çevrimdışı. `kisayollar/17-ADB-Kontrol.cmd` aynı kontrolü tek tıkla yapar.
<!-- <<< yalniz-yerel -->
* **Herkes temiz başlar (v82.69):** yeni kurulan Arboris'te kimsenin dalı, konuşması ya da belgesi yoktur; bunlar yalnızca
  her kullanıcının kendi klasöründe (`~/.dal`) durur. Her bilgisayarda aynı olan hazır bilgi (çarpım tablosu, temel
  kurallar) artık dal haritasında gizli gelir; “Filtreler > Arboris'le hazır gelenler” ile açılır.
* **İlk açılışta kendi hazırlığını yapar (v82.71):** Python'un hazır yapılarını (`sum`, `len`, `sorted`…) ilk açılışta
  arka planda kendisi dener (masaüstünde yaklaşık 10 saniye). Önceden bu kendiliğinden başlamıyordu; yeni kuran birinin
  Arboris'i bazı programları (ör. tam sayılı örneklerle ortalamayı) öğrenemiyordu. Testler de artık geliştiricinin
  klasörüne bakmaz: herkeste aynı, boş kullanıcı klasöründe koşar.
* **Tek dosyayla yeni özellik (v82.72):** `src/dal/ozellikler` klasörüne konan bir dosya sohbete ve sol menüye
  kendiliğinden bağlanır ([nasıl](#kendi-özelliğini-ekle)). İlk örnek saat hesabı: "22:30'dan 5 saat sonra saat kaç?".
* **Tek sayfalık rehber (v82.73):** bir mesajın yolu, neyi değiştirmek için nereye bakılacağı ve hangi testin
  çalıştırılacağı, iki dilde: [docs/REHBER.md](docs/REHBER.md).
* **Temiz kapanış (v82.73):** Arboris arka planda bir program denerken kapatılırsa o deneme de durur, hata yazısı çıkmaz.
* **Modelsiz daha güçlü program yazma (v82.74):** örneklerinden artık kusuratlı bölmeyi, "şu durumda şunu yap" kuralını
  (sıfıra bölünce "hata") ve listeyi süzmeyi, dönüştürmeyi de kurar (`[v for v in x if n < v]`). 109 görevlik kod
  sınavında model kullanmadan 9'dan 26'ya çıktı (`python -m dal.kod olcum`). Örnekler programı seçmeye yetmiyorsa
  "emin değilim" der, hangi örneğin işine yarayacağını sorar ve programı öğrenilmiş saymaz. Okuyamadığı bir örneği artık
  sessizce atlamaz.
* **Sayı aralığını dolaşma (v82.85):** "1'den 100'e kadar 3'e bölünen sayıları yaz", "10'dan 0'a kadar geriye say",
  "1'den 7'ye kadar her gün için kaç bardak içtiğimi sor, sonunda toplamını yaz". FizzBuzz da böyle kurulur: hangi sayıya ne
  yazılacağını sen söylersin, içinde hazır bir FizzBuzz yoktur. Belirsizse sorar ("her sayıda mı yapayım, bitince mi?").
  Söyleyişi bilerek zorlaştırılmış, ilk kez denenen son 12 tarifin 4'ünü doğru kurdu, 8'ini anlamadı, yanlış kurduğu olmadı;
  önceki setlerde yanlış kurduğu da oldu. Yazım yanlışlarını ("kadr") henüz anlamaz.
* **Denenen programlar nerede çalışır:** Arboris bir programı ayrı bir süreçte, geçici ve boş bir klasörde, süre sınırıyla dener;
  Linux'ta bellek ve işlemci sınırı da vardır. **Dosya ve ağ erişimi işletim sistemi düzeyinde kapatılmaz.** Kendi kurduğu
  programlar dosya ya da ağ kullanan parçalar içermez. Bu, güvenmediğin kodu çalıştırmak için bir koruma değildir.
* **Kendi adlandırdığın değerler (v82.84):** "bütçem 1000 olsun, harcadığım kadar azalt, bütçem biterse bitir" gibi
  tariflerde artıp azalan değerleri tutar. Adları bilmez, tarifinden çıkarır: stok, su, kat, sabır, "canavarın canı"...
  Başta kaç olduğunu ya da ne kadar değişeceğini söylemediysen uydurmaz, sorar. İlk kez denenen son 12 tarifin 7'si doğru,
  1'i yanlış kuruldu; 4'ünde anlamadığı yeri gösterdi.
* **Takıldığı yeri sorma (v82.83):** tarifin bir yerini anlamazsa bütününü yeniden yazdırmaz; yalnız o kısmı gösterir,
  söylediğini yerine koyar, kalanını aklında tutar. Programı onaylarsan o sözü de öğrenir (Dallar'dan silebilirsin).
  Programın adı önemli değildir: "bilgi yarışması yap" ya da "bilet uygulaması yap" deyince de tarifini ister.
  İstediğin parça onda hiç yoksa (olasılık, çanta, menü) bunu baştan söyler. İlk
  kez denenen 12 tarifin 8'i en çok iki cevapla doğru kuruldu, 2'si yanlış, 2'si kurulamadı.
* **İsteği eklerinden anlama (v82.81):** "yapabilir misin", "yapıversene", "yapmanı istiyorum" tek tek ezberlenmez; fiil
  kök ve eklerine ayrılır. Bilmediği bir fiili tahmin etmez, "yapmamı mı istiyorsun?" diye sorar; "evet" dersen öğrenir ve
  her ekiyle tanır. İlk kez denenen 26 söyleyişin 22'sini doğru ayırdı. İki sözcüklü fiilleri ("icat et") henüz tanımaz.
* **Noktasız, tırnaksız tarif (v82.81):** "kullanıcı taş dediyse sistem makas verdiyse kazandın yaz ve bitir", "başa dön"
  gibi konuşur gibi yazılmış tarifleri de okur. Yazım yanlışını düzelttiyse söyler. Hiç görmediği 12 tarifin 4'ünü doğru
  kurdu, 8'inde "anlamadım" dedi, yanlış kurduğu olmadı; bir önceki 12'de 2 yanlışı vardı. Ne anladığını okumadan onaylama.
* **Soru soran programlar (v82.80):** bir oyunu ya da soru-cevabı kendi cümlelerinle tarif et, Arboris programı dil modeli
  kullanmadan kursun: "1 ile 100 arasında bir sayı tut. Bana tahminimi sor. Büyükse "daha küçük" de, küçükse "daha büyük"
  de. Bilene kadar sürsün." Ne anladığını yazar, programı kendi kendine 60 kez oynar, bir kısmını gerçek Python'da
  tekrarlar. "oyna" deyince sohbette oynarsın; "şunu da ekle: …", "100 yerine 50 olsun" diye düzeltirsin; onaylarsan
  adıyla saklar. Hazır oyun yoktur: tarif etmeden "sayı tahmin oyunu yap" dersen nasıl oynandığını sorar. Anlamadığı
  bir söz varsa program yazmaz. İlk kez denenen 20 tarifin 9'unu doğru kurdu, 2'sini yanlış anladı, 9'unda "anlamadım"
  dedi. Yalnızca Türkçe ve yazıyla; resimli, düğmeli oyun yapamaz.
* **Konuşmadan anlam çıkarma (v82.79):** eski konuşmadan yalnızca cümleyi getirmez, ne dediğini de çıkarır: "kedimin adı
  ne", "nerede yaşıyorum", "kedim hakkında ne biliyorsun", "geçen hafta neye karar vermiştik". Alıntı ve tarih altta durur.
  Model gerekmez; tampon açıksa birkaç anlamı akıcı cümlelere döker, çekirdeğin vermediği bir söz eklerse yazısı atılır.
  Önceden görmediği 25 cümlenin 22'sini doğru yanıtladı; 3'ünde sözünü aynen söyledi ama sorulanı karşılamadı.
  "Sanırım", "keşke" geçen ya da çözemediği cümlede anlam söylemez, yalnızca alıntılar.
  Eş anlamlıları bilmez: "kedim" diye yazdığını "evcil hayvanım" diye sorunca bulamaz.
* **Adım adım değişen durum (v82.78):** listede gezerken "o ana kadar ne oldu" bilgisini tutan programları da arar:
  en uzun artan seri, en büyük ardışık toplam, Fibonacci, art arda gelen tekrarları silmek. Cümleden de olur:
  "listedeki en uzun artan seriyi bulan program yaz". 109 görevlik kod sınavında model kullanmadan 26'dan 28'e çıktı.
  22 görevde örneklere uyan ama yanlış bir program buluyor; bunların 18'inde emin olmadığını söylüyor, 4'ünde söylemiyor.
  Az örnekle yanılabilir, zor aramalar 15-30 saniye sürebilir. İç içe döngü ve özyineleme henüz yok.
* **Örnek vermeden program yazma (v82.77):** "listedeki çift sayıların çarpımını bulan program yaz" deyince programı
  cümleden kurar, gerçek Python'da dener, denemelerini gösterip "doğru mu" diye sorar. Anlamını bilmediği bir sözcük
  varsa uydurmaz, onu söyler. "Hesap makinesi yap" gibi ne olduğunu bilmediği bir şeyde tampon model açıksa ona
  yalnızca **tarif** ettirir; programı yine kendisi kurar. Sen "doğru" demeden hiçbir şey saklanmaz; onaylarsan bir
  dahaki sefere tampon gerekmez. Küçük tampon model bazen yanlış tarif eder, denemelere bakmadan onaylama. Kendi
  yazdığımız 40 cümlenin 37'sini doğru yazıyor, 1'ini yanlış anlıyor; başkalarının yazdığı daha zor 109 görev açıklamasında ise
  yalnızca 5 (`python -m dal.kod cumle`). Tarifleri saklamak istersen tampon penceresinde bir seçenek var, kapalı gelir.
  Şimdilik yalnızca Türkçe cümleler.
* **Bütün konuşmaların hafızası (v82.75):** "kedimin adı neydi", "sana plakamı söylemiş miydim" diye sorunca eski
  konuşmalarda arar ve söylediğini tarihiyle, alıntıyla gösterir. 100.000 sahte konuşmada dört bilgiyi de birkaç
  milisaniyede buldu. Aynı sözcüklerle arar: "kedim" yazdıysan "evcil hayvanım" diye sorunca bulamaz. Her şey
  bilgisayarında kalır; sildiğin konuşma hafızadan da silinir. Yan listedeki arama da artık konuşmaların içine bakar.
* **Kesintiye dayanıklı hafıza (v82.75):** öğrendiği her şey cevap verilmeden önce diske iner. Hafıza dosyası bozulursa
  okunabilen kısım ve yedek birleştirilir, ne olduğu sana söylenir, bozuk dosya sağlam yedeğin yerini almaz. Diskin
  kendisi bozulursa kurtaramaz; önemliyse `~/.dal` klasörünü başka bir yere de kopyala.
* **Dallar canlı oluşuyor paneli:** sağda bir panel, Arboris yeni bir dal öğrendikçe (hesapladığı bir sonuç,
  öğrendiği bir program, keşfettiği bir etki) onu küçük bir animasyonla belirir. Hafızadan verilen cevaplar yeni
  dal saymaz; yalnızca gerçekten o an oluşanlar akar. Üstteki dal simgesiyle açılıp kapanır, bir dala tıklayınca
  haritada o dal açılır. Böylece "her şey pat diye oluştu" değil, tek tek dallar hâlinde oluştuğu görülür.
* **Belgeden öğrenileni düzenlemek:** PDF'ten yanlış okunmuş bir formülü ya da sabiti dalın ayrıntısındaki
  **Düzenle** ile düzeltirsin (`t1 = t0 + 2*qc`). Arboris düzeltilmiş hâli kitabın aynı yerindeki örneklerle yeniden
  sınar; dalda senin düzeltmen olduğu ve kitaptan nasıl okunduğu görünür; **Kitaptan okunan hâline dön** geri alır.
  Düzeltmeler ve silinenler belge yeniden öğrenilince de kalır ([ayrıntı](#dal-haritası-ve-belgeler-arayüz)).
* **Dal haritasında kalabalık gruplar:** toplama, çıkarma gibi hesap sonuçları haritayı uzatmaz; gruba tıklayınca
  sağ sütunda aranabilir bir liste açılır. Python belgesi gibi gruplarda ilk 30 dal haritada, fazlası listede
  ([ayrıntı](#dal-haritası-ve-belgeler-arayüz)).
* **Uydurmaya karşı:** tampon model "şunu yapabilirim" ya da sahte kaynak ("Vikipedi'ye göre") yazamaz; çevirisi
  mesajında olmayan bir konuyu getiremez.
* **Okuyamadığını söyler:** okuyamadığı bir değeri tahmin etmez, açıkça söyler (eskiden "2.5"i sessizce "2"
  okuyordu).
* **Düzeltmeler:** eski sohbetler yeniden açılıyor; "izin yok" hatasında sayfa kendini yeniler; kurulumdaki
  "Arboris'in oluşturmadığı dosya" uyarısı kalktı.

**Hazır paket ve yayın**
* **Hazır paketler çalışıyor:** sürüm sayfasındaki `Arboris-Windows.exe` ve `Arboris-Linux` artık sayfayı açıyor.
  Önceden pakete Arboris'in sayfası girmiyordu ve tarayıcı "bu sayfa çalışmıyor" diyordu
  (yukarıdaki “İndir ve dene”).
* **Her paket yayından önce sınanıyor:** GitHub'daki derleme paketi açıp sayfayı istiyor; sayfa gelmezse paket
  yayınlanmıyor.
* **Windows'ta Türkçe harf:** çıktı bir dosyaya yönlendirilince "Hafıza" yazarken `ı` yüzünden kapanmıyor.
* **Haftalık yayın betiği:** `paket` klasörü artık GitHub'a gidiyor; haftanın etiketi temiz başlangıçta (T) da
  oluşuyor, oluşmazsa betik açıkça söylüyor.
* **macOS paketi:** derleme bizim kodumuzdan değil, GitHub'ın macOS makinelerindeki kapasite sıkıntısından ötürü
  zaman zaman başlamıyor; Actions sayfasında **Re-run failed jobs** ile yeniden denenebilir.

## Kurulum (kaynak koddan)

Yalnızca denemek istiyorsan yukarıdaki hazır paket yeter. Geliştirmek ya da model eğitmek için:
Windows'ta en kolayı `kisayollar` klasöründeki dosyalara çift tıklamak (`BENIOKU.txt`).
Komutla:

```bash
pip install -e ".[dev]"
python -m dal.arayuz        # sohbet ekranı kendi penceresinde açılır (yalnızca bu bilgisayar)
python -m dal.denetim       # sağlık kontrolü: testler, hafıza, kurallar
```

### Kendi özelliğini ekle

Yeni bir yetenek tek dosyadır; sohbetin ve arayüzün büyük dosyalarına dokunmazsın.

1. `src/dal/ozellikler/_sablon.py` dosyasını aynı klasöre `yazi_tura.py` adıyla kopyala.
2. Arboris'i kapatıp aç. Sohbete "yazı tura at" yaz; sol menüde kendi düğmesi de var.
3. Değiştir, yeniden aç, bak. Dosyayı silince özellik de gider.

Bir özellik yalnızca Arboris'in anlamadığı mesajlara cevap verir, bu yüzden var olanı bozamaz. Cevabının altında adı
yazar ve kanıtlanmış bilgi sayılmaz. Ekli olanları "özelliklerin neler?" diye sorabilirsin. Bozuk bir dosya Arboris'in açılmasını engellemez; nedeni "durum"da görünür.
Gerçek bir örnek: [`saat.py`](src/dal/ozellikler/saat.py) ("22:30'dan 5 saat sonra saat kaç?").

## Geliştirme hakkında

Bu projenin kodunun bir kısmı yapay zekâ araçlarının yardımıyla yazılmıştır; bütün kod geliştirici
tarafından incelenip kontrol edilir ve projede geliştiricinin kendi yazdığı kodlar da bulunur.
Arboris'in *bilgisi* ise bundan ayrıdır: o, yukarıda yazdığı gibi yalnızca insan yazımı kaynaklardan
ve kendi doğrulamalarından gelir.

## Lisans

[GNU Affero Genel Kamu Lisansı, sürüm 3 (AGPL-3.0)](LICENSE). Arboris'i kullanabilir, değiştirebilir
ve paylaşabilirsin; ondan türeyen her yazılım (internet üzerinden hizmet olarak sunulsa bile) aynı
lisansla açık kalmalıdır. Başka koşullarla kullanmak isteyenler geliştiriciyle iletişime geçebilir.

---

# Teknik ayrıntılar ve geliştirme günlüğü

Aşağıdaki bölümler projenin iç adı olan **dal** paketinin aşama aşama gelişimini anlatır.

## Dal — A1 çekirdeği, A2 çözüm hattı, A3 deneyleri

Bilgiyi **açık, sınırlı ve kanıtlı dallar** halinde tutan akıl yürütme motorunun
çekirdeği. Tasarımın tamamı "Dal Mimarisi — Tasarım Belgesi"nde; bu depo A1
aşamasını (dal biçimi, sınır dili, kanıt, yaşam döngüsü, depo) uygular.

Bu Python sürümü **çekirdeğin referans uygulamasıdır**. Çekirdek Rust'a
taşınacak; arayüzler, dosya biçimi, testler ve ölçüm betiği aynı kalacak.

```bash
pip install -e ".[dev]"
dal                         # Dal ile Türkçe konuş (hafıza: ~/.dal/hafiza.jsonl)
python -m dal.dil --gecici  # aynısı, hafızayı diske yazmadan
pytest                      # 298 test (Rust modülü ya da PyTorch yoksa ilgili testler atlanır)
mypy                        # strict
ruff check src tests bench experiments
python bench/bench_store.py 1000000
python bench/bench_invent.py         # icat: Python ve Rust karşılaştırması
python experiments/a2_unutma.py      # A2 kapı deneyi → experiments/sonuclar_a2.md
python experiments/a3_basamak.py     # A3 ilk deneyi  → experiments/sonuclar_a3.md
python experiments/a3_kesif.py       # A3 keşif ve bozulma → experiments/sonuclar_a3_kesif.md
python experiments/a3_ileri.py       # A3 dört zor adım   → experiments/sonuclar_a3_ileri.md
python experiments/a3_icat.py        # A3 yapı taşı icadı → experiments/sonuclar_a3_icat.md
```

## Yapı

```
src/dal/core/expr.py       Sınır ifade dili: güvenli, sınırlı ayrıştırıcı ve değerlendirici
src/dal/core/boundary.py   Sınır ve istisna (kesin / kademeli, tohum / deneyim)
src/dal/core/evidence.py   Kanıt sayaçları; güven ve net fayda bunlardan türetilir
src/dal/core/lifecycle.py  Durumlar ve histerezisli geçişler
src/dal/core/ids.py        İçerikten türetilen 128 bit kimlik
src/dal/core/branch.py     Dal veri modeli
src/dal/core/store.py      Depo: dizinler, katmanlar, günlük, kurtarma, sürüm geçişi
src/dal/ozellikler/        Tek dosyayla eklenen özellikler: sohbet cevabı, panel, sol menü düğmesi
src/dal/interfaces.py      Modül sözleşmeleri (yönlendirici, doğrulayıcı, birleştirici, öğrenici)
src/dal/math/              Aritmetik alanı: doğrulayıcı, tohum dallar, ifade ayrıştırıcı, basamak yöntemi,
                           ayrıştırma planları (keşif uzayı)
src/dal/pipeline/          Çözüm hattı: 7 adım, birleştirme, yöntemler, bağımlılık takibi, yöntem keşfi
src/dal/learn/conditions.py  Koşul keşfi: karışık sonuçlu bir kuralın doğru olduğu koşulu bulmak
src/dal/learn/synthesis.py   Soyutlama: olgulardan formül (ve koşullu formül) kalıbı çıkarmak
src/dal/learn/transfer.py    Alanlar arası aktarım: özellik imzası + yerel kanıt
src/dal/onegitim/            Türkçe ön eğitim: derlemi kodla, dil modelini eğit, metin üret
src/dal/bolucu/              kendi sözcük bölücümüz: bayt yedekli BPE, eğitim, ölçüm
src/dal/derlem/              Türkçe metin derlemi: Vikipedi temizleyici, akışla okuma, tekrar ayıklama, rapor
src/dal/dil/                 Türkçe konuşma: sayılar ve ekler, anlama, sohbet, isteğe bağlı dil modeli
src/dal/invent/              Yapı taşı icadı: genel liste dili, adım kuralı araması, karşı örnekle
                             güdümlü program araması, kütüphane öğrenme (uyanma–uyku döngüsü)
experiments/a2_unutma.py   A2 kapı deneyi (dal sistemi vs küçük sinir ağı)
experiments/a3_basamak.py  A3 ilk deneyi (yapı taşları + basamak yöntemi ile aralık dışı)
experiments/a3_kesif.py    A3 ikinci deneyi (çarpma yöntemini keşfetme, bozulma senaryosu)
experiments/a3_ileri.py    A3 üçüncü deneyi (koşul keşfi, soyutlama, yöntem icadı, aktarım)
experiments/a3_icat.py     A3 dördüncü deneyi (hazır plan olmadan yapı taşı icadı)
tools/export_conformance.py  Rust için uyum test vektörleri
rust/dal-invent/           Yapı taşı icadının Rust çekirdeği (Python ile birebir uyumlu, ~20 kat hızlı)
rust/dal-invent-py/        Python köprüsü (PyO3): `dal_invent_rs` modülü
rust/dal-expr/             Sınır dilinin Rust taşıması (iskelet + 445 vektörlük uyum testi)
bench/bench_store.py       Ölçüm betiği
```

## Temel kararlar

| Konu | Karar | Neden |
|---|---|---|
| Kimlik | Doğum içeriğinden (bölge, tür, bilgi, tohum sınırları) blake2b-128 | Farklı makinelerde aynı dal aynı kimliği alır; sonradan öğrenilen istisna ve kanıt kimliği değiştirmez |
| Güven | Hiç saklanmaz, kanıt sayaçlarından türetilir (Wilson aralığı) | Paylaşılan dalın güveni elle şişirilemez |
| İlk hata | Nötr ("şüpheli"); hata tekrarlanır ve başarıları geçerse yasak | Proje sahibinin kuralı |
| Histerezis | Kararlı olma eşiği 0,80, kararlılıktan düşme 0,70 (Wilson alt sınırı) | Tek şanssız deneme kanıtlanmış dalı düşürmesin (SkillForge) |
| Sınır dili | Döngü, atama, öznitelik, keyfi çağrı yok; ≤512 karakter, ≤128 düğüm, ≤32 derinlik | Paylaşılan dallar güvenle değerlendirilebilsin |
| Değerlendirme hatası | Sınır tutmadı / istisna tuttu sayılır | Belirsizlikte dal kapanır |
| Unutmama | Dal silinmez, soğuk katmana iner; gerçek silme kara listeye yazar | Bölüm 13 |
| Fayda | Her dal eşleşme maliyetini ve kazandırdığı hesabı biriktirir; net faydası negatif olan sıcak katmandan iner | Fayda problemi (Minton) |
| Kalıcılık | Sadece eklemeli JSON Lines günlük, yarım son kayıt açılışta atılır, sıkıştırma atomik | Çökmeye dayanıklılık, denetlenebilir geçmiş |
| Sürüm | Günlük başlığında biçim sürümü, kayıtlı adım adım geçişler | Öğrenilmiş dallar biçim değişikliğinde kaybolmasın |

## Ölçümler (Python 3.13, 2 çekirdek, 1.000.000 olgu dalı)

| Ölçüm | Sonuç |
|---|---|
| Ekleme, bellek içi | ~51.000 dal/sn |
| Ekleme, diske günlükle | ~35.000 dal/sn |
| Tam eşleşme araması | ~446.000 sorgu/sn |
| Komşu araması (O(log n)) | ~410.000 sorgu/sn |
| Sınır kontrolü | ~377.000 kontrol/sn |
| Dal başına bellek | ~1,6 KB |
| Dal başına disk | ~440 bayt |
| Açılışta günlüğü okuma | 33 sn |
| Sıkıştırma | 22 sn |

**Fayda problemi burada da görünüyor:** `a + b` gibi ucuz bir işlemde dalı
bulmak, doğrudan hesaplamaktan ~23 kat yavaş. Bu beklenen bir sonuç ve tasarımı
doğruluyor: olgu dalları ancak hesaplaması pahalı işlemler için (ispat adımı,
simülasyon, uzun kod analizi) kazanç sağlar. Net fayda ölçümü bunu dal dal
karar verir. Rust çekirdeğinin hedefi bu oranı düşürmek ve açılış süresini
saniyelerin altına indirmek.

## Bilinen sınırlar (A1 sonrasına bırakılanlar)

- Tek yazıcı. Rust çekirdeği çok okuyuculu olacak.
- Ilık katman (bellek eşlemeli) yok; Rust'ta eklenecek.
- Vektör temsil alanı var ama benzerlik dizini yok (bölüm 15).
- Kademeli sınırların tolerans öğrenmesi A3'te.

## A2: çözüm hattı ve kapı deneyi

Çözüm hattı belgedeki yedi adımı uygular: yönlendirme, zorunlu sınırlar, hafıza,
kalıp ve değişme kuralı, birleştirme, okuyarak doğrulama, korumalı ortamda
çalıştırma. Her cevap hangi adımdan ve hangi dallardan geldiğini izinde taşır.
Hesaplama kapalıyken dallar cevap veremezse sistem tahmin etmez, "bilmiyorum" der.

Birleştirme kuralları **eksen başına** öğrenilir. Örnek: bölme, payda sabitken
(`a / 4`) doğrusaldır ve kural "etkin" olur; pay sabitken (`1 / b`) doğrusal
değildir ve kural yalnızca "yaklaşık" kalır. Kimse sisteme bunu söylemez.

### Kapı deneyi sonucu (`experiments/sonuclar_a2.md`)

Toplama → çarpma → bölme sırayla öğrenildi; her aşamadan sonra eski görevler test edildi.
Ölçüt herkes için aynı: göreli hata ≤ %2. Son aşamadan sonra:

| Görev / test | Sinir ağı (sıralı) | Sinir ağı (tüm veriyle yeniden) | Dal (kapsam → doğruluk) |
|---|---|---|---|
| + görülen | %0 | %97 | %100 → %100 |
| + ara değer | %0 | %97 | %95 → %100 |
| × görülen | %0 | %77 | %100 → %100 |
| × ara değer | %0 | %79 | %91 → %100 |
| ÷ görülen | %65 | %38 | %100 → %100 |
| ÷ ara değer | %62 | %32 | %52 → %100 |
| Tüm görevler, dış değer | %0 | %0 | %0 (hepsi "bilmiyorum") |

- **Unutma yok:** dal sisteminin hiçbir görevdeki doğruluğu sonraki aşamalarda düşmedi.
  Sıralı eğitilen sinir ağı eski görevleri tamamen unuttu.
- **Yanlış cevap yok:** dal sistemi cevap verdiği her soruda doğru; emin olmadığında çekildi.
- **Açık kalan sorun: dış değer.** Eğitim aralığının dışında hiçbir yöntem başarılı değil.
  Dal sistemi yanlış cevap vermiyor ama hiç cevap da vermiyor. Komşuya dayalı birleştirme
  aralık dışına çıkamaz; bunun için soyutlama (A3: olgulardan kalıp çıkarma) gerekiyor.
  Literatür taramasındaki Continual-ARC bulgusuyla aynı yerdeyiz: ezber güçlü, genelleme zayıf.
- Uyarı: dal sistemi öğrenirken doğrulayıcıyı (gerçek hesap) kullanıyor; sinir ağı aynı
  sonuçları etiket olarak görüyor. Testte dal'ın doğrulayıcısı kapalı.

## A3 ilk deneyi: yapı taşları + birleştirme yolu

A2'nin açık bıraktığı sorun: eğitim aralığının dışında hiçbir cevap yok. Çözüm
fikri, sisteme her sayıyı değil **yapı taşlarını** (0–9 toplama ve çarpma
tabloları) ve **birleştirme yolunu** (basamak basamak işlem, elde taşıma)
vermek. Çarpma yöntemi, kısmi çarpımları birleştirmek için toplama yöntemini
kullanır: bir yöntem dalı başka bir yöntem dalını çağırır.

Yöntem tohum olarak verilir ama **aday** doğar. Gerçekten doğru olduğunu
10–9999 arası sayılarda denenip doğrulayıcıyla karşılaştırılarak kanıtlar.

Sonuç (`experiments/sonuclar_a3.md`), test sırasında doğrulayıcı kapalı:

| Test | A2 kapsam | A3 kapsam | A3 doğruluk |
|---|---|---|---|
| Toplama, 2 / 4 / 8 / 12 basamak | %0 | %100 | %100 (birebir) |
| Çarpma, 2 / 4 / 8 / 12 basamak | %0 | %100 | %100 (birebir) |
| Negatif ya da ondalık (yöntemin sınırı dışında) | %0 | %0 | — ("bilmiyorum") |

- Sistem yalnızca 100 rakam olgusundan, eğitimde gördüğünden **milyonlarca kat
  büyük** sayıları hiç hesap yapmadan, birebir doğru cevapladı.
- Yöntemin sınırı (`a >= 0 and b >= 0 and a_tam and b_tam`) negatif ve ondalık
  sayılarda dalı kapattı; sistem tahmin etmedi.
- **Sınırlar:** (1) Yöntem bize verildi; sistem onu kendi keşfetmedi. Asıl zor
  adım bu. (2) Toplama ve çarpmada yöntem, bilgisayarın kendi işleminden çok daha
  yavaş; bu deney hız için değil, genellemenin bu mimaride mümkün olduğunu
  göstermek için. (3) Bir küçük olgu bozulursa, etkin yöntem denetimle
  yakalanana kadar yanlış cevap verebilir (test: `test_audit_catches_corrupted_table`).
  Bağımlılık takibi (belge, bölüm 12) bu yüzden gerekli.

## A3 ikinci deneyi: yöntem keşfi ve bağımlılık takibi

### Bağımlılık takibi

Bir yöntem cevap verdiğinde hangi küçük olguları kullandığı depoya yazılır
(ters bağımlılık dizini, kalıcı). Bir denetim yanlış sonuç yakaladığında:

1. Kullanılan olgular yeniden doğrulanır; **sorumlu** bozuk olgu bulunur.
2. Bozuk olgu onarılır (kimliği doğum içeriğinden geldiği için doğru içerik geri yazılır;
   yanlış kanıt geçmişte kalır).
3. Ona dayanan bütün dallar (en fazla 3 kademe) **şüpheli** işaretlenir. Şüpheli bir
   yöntem, 3 kez kesin doğrulanana kadar hesaplama kapalıyken kullanılmaz.
4. Hata yöntemin değil olgunun olduğu için yöntem cezalandırılmaz.

### Yöntem keşfi (üret → dene → kısıtla)

Sisteme çarpma yöntemi verilmedi. Bunun yerine 16 genel "ayrıştırma planı" aday
olarak üretildi: parçalar nasıl eşleşir (hizalı / çapraz / sol / sağ), parça sonucu
konumuna yazılır mı, sonuçlar nasıl birleşir (toplayarak / çarparak). Her aday 40
deneme sorusunda doğrulayıcıyla karşılaştırıldı; yanlışı tekrar eden elendi.

Sonuç (`experiments/sonuclar_a3_kesif.md`):

- **Çarpma:** sistem uzun çarpmayı (çapraz / kaydır / topla) kendisi buldu, 40/40 kesin,
  durumu "kararlı". Tek basamaklı çarpan için geçerli ikinci bir plan da buldu. Altı
  yanlış plan ikişer hatadan sonra elendi. Doğrulayıcı kapalıyken 2–12 basamaklı
  çarpmaların hepsi birebir doğru.
- **Bölme (negatif kontrol):** hiçbir plan uygulanamadı, hiçbiri kanıtlanmadı; sistem
  bölme sorularında "bilmiyorum" dedi. Doğru davranış bu: uzun bölme bu yapı taşlarıyla
  kurulamaz.
- **Bozulma senaryosu (7 × 8 = 57, 300 soru, %5 denetim):**

  | Bağımlılık takibi | Yanlış cevap | İlk tespit | Tespitten sonra yanlış | Gerçek hesap |
  |---|---|---|---|---|
  | kapalı | 58 | 7. soru | 56 | 16 |
  | açık | 2 | 7. soru | 0 | 49 |

  Takip kapalıyken sistem hatayı fark ediyor ama sorumluyu bulamıyor; yöntem "kararlı"
  kaldığı için yanlış cevaplar sürüyor. Takip açıkken bozuk olgu onarılıyor ve sonraki
  hiçbir cevap yanlış değil. Bedeli: teşhis ve yeniden kanıtlama için 33 ek gerçek hesap.

- **Deneyin yakaladığı hata:** ilk çalıştırmada bozulma hiç fark edilmedi. Bozuk olgu büyük
  çarpımlarda çok küçük bir göreli fark yaratıyordu (36.493.480 yerine 36.483.480) ve
  doğrulayıcının %2'lik "yaklaşık" toleransı bunu başarı sayıyordu. Düzeltme: kesin olduğunu
  iddia eden yöntemlerde "yaklaşık" artık hata sayılıyor (`strict`).

### Sınırlar

- Plan uzayını biz tasarladık. Sistem planı **seçti**, ayrıştırma dilbilgisini
  **icat etmedi**. (Üçüncü deneyde toplamanın verilme zorunluluğu kalktı; aşağıya bakın.)
- Bozulma yalnızca denetimle yakalanabiliyor. Denetim oranı düşükse tespit gecikir
  (bu deneyde 7. soruda, 2 yanlış cevaptan sonra).

## A3 üçüncü deneyi: dört zor adım

Sonuçlar `experiments/sonuclar_a3_ileri.md`; çalıştırma 12 saniye.

### 1. Koşul keşfi (`dal/learn/conditions.py`)

Basamak yöntemleri **sınırsız** verildi (negatif ve ondalık sayılarda yanlış sonuç
verirler). Sistem her denemenin bağlamını ve sonucunu kaydeder; sonuçlar karışınca
"doğru çıktığı durumları yanlışlardan ayıran en basit koşulu" arar, ayrılmış bir payda
sınar, bulursa kuralı böler: koşullu çocuk dal doğar, ebeveyn arşivlenir.

- Arama: önce yalnızca en basit atomlar (doğru/yanlış testleri, 0 eşikleri), sonra değişken
  karşılaştırmaları, en son veriden seçilmiş eşikler. En fazla iki `and` zincirinin `or`'u.
  Açgözlü FOIL araması birkaç farklı başlangıçla tekrarlanır. Tür testleri (`a_tam`)
  veride gerekli görünmese bile korunur: sınır güvenlik içindir.
- Çocuk dal, koşulu bulurken görülmemiş örneklerin kanıtıyla doğar ve **deneme
  süresindedir**: yeni sorularda 8 kesin sonuç vermeden ve hiç yanlış vermeden güvenilmez.
  Yanlış verirse denenmeye devam eder ve gerekirse yeniden bölünür.
- Sonuç, 6 tohum × 400 karışık soru: toplama için 6/6, çarpma için 6/6 çalıştırmada
  bulunan koşul gerçek koşula birebir eşit (2000 soruluk kontrol). Çarpmada sistem verilen
  sınırdan **daha geniş** doğru bir koşul buldu: iki sayı da negatifse yöntem yine doğrudur
  (`(a ≥ 0 ve b ≥ 0) veya (a ≤ 0 ve b ≤ 0)`). İki çalıştırmada koşul önce eksik bulundu
  ve ikinci bölünmeyle düzeldi.
- Hesaplama kapalıyken 1800 karışık soru: 969 doğru, **0 yanlış**, 831 "bilmiyorum"
  (koşul dışındaki sorular).
- Deneyin yakaladığı hatalar: ilk sürüm `a >= 266 and b >= 711` gibi tesadüfi eşikler
  buluyordu (basit atom önceliği ile düzeldi); çocuk dal eğitim örneklerinin kanıtıyla
  doğduğu için kendi kendini doğruluyordu ve 54–70 yanlış cevap verdi (ayrılmış pay kanıtı
  ve deneme süresi ile 0'a indi).

### 2. Soyutlama (`dal/learn/synthesis.py`)

A2'nin dürüst sonucu: ara değer birleştirmesi bilinen aralığın dışına çıkamaz. Şimdi
sistem, içini bilmediği kara kutu işlemlerin olgularından en küçük formülü arar:
aşağıdan yukarı numaralandırma (`a`, `b`, 1, 2, 3 ve `+ − ×`), gözlemsel denklik budaması
(aynı değerleri veren ifadelerden yalnızca ilki tutulur). Tek formül yoksa koşullu
parçalar aranır (formül + koşul keşfi). Bulunan formül güvenli ifade dilinde yazılır,
**aday kalıp dalı** olur, 8 yeni soruda doğrulanınca güvenilir.

| işlem | gerçek tanım | bulunan | aralık dışı 200 soru (hesap kapalı) | soyutlama kapalı |
|---|---|---|---|---|
| `#` | a·b + a | `a + a * b` | 200 doğru | 200 bilmiyorum |
| `~` | (a − b)² | `(a - b) * (a - b)` | 200 doğru | 200 bilmiyorum |
| `&` | 2ab − b + 3 | `3 + b * (a + a - 1)` | 200 doğru | 200 bilmiyorum |
| `$` | \|a − b\| | `b - a` (a ≤ b iken), `a - b` (a ≥ b iken) | 200 doğru | 200 bilmiyorum |
| `%` | (7a + 13b + ab) mod 10 | — (formül yok) | 200 bilmiyorum | 200 bilmiyorum |

Eğitim yalnızca 0–9 tablosuydu; sorular ±10^6 ve yarısı ondalıklı. Karıştırılmış işlemde
sistem formül uydurmadı. İlkel işlemler (`+ − × ÷`) için formül aranmaz: `a * b` kalıbı
çarpmayı açıklamaz, yalnızca ana makineye devreder. Deneyin yakaladığı hata: ilk sürüm
`0#0 … 0#7` olgularından `a` formülünü çıkarıp 3 doğru denemeden sonra güveniyordu;
artık her değişkenin en az 3 farklı değeri görülmeden soyutlama yapılmıyor ve kalıp
8 yeni soruda kanıtlanmalı.

### 3. Yöntem icadı (`dal/math/plans.py`)

Plan uzayına üçüncü bir birleştirme yolu eklendi: **sütun**. Parça sonuçlarının
rakamları konumlarındaki sütunlara yazılır, her sütun yalnızca tek basamaklı toplama
tablosuyla ikişer ikişer indirgenir, onlar rakamı bir üst sütuna geçer. Bu konumlu
gösterimin kendisidir ve hiçbir yöntem dalına dayanmaz. Uzay 24 plan.

Sisteme **hiçbir yöntem verilmedi**, yalnızca 0–9 tabloları:

- Toplama `hizali/kaydir/sutun` olarak, çarpma `capraz/kaydir/sutun` olarak bulundu
  (sonra toplama güvenilir olunca `.../topla` biçimleri de). 12 basamaklı 100'er soruda
  hesap kapalıyken %100 doğru.
- Çıkarma: `hizali` planı yalnızca ödünç gerektirmeyen çıkarmalarda uygulanabildiği için
  bulundu ama 12 basamaklı rastgele sorularda 100'de 1'ine uygulanabiliyor; kalan 99'unda
  sistem "bilmiyorum" diyor, **yanlış cevap yok**. Ödünç alma (negatif ara sonuç) bu
  uzayda yok.
- Bölme: hiçbir plan yok, 100/100 "bilmiyorum".

### 4. Alanlar arası aktarım (`dal/learn/transfer.py`)

Basamak işlemleri tabana göre genelleştirildi. Onluk bölgede bulunan yöntemler ikili,
on altılık ve mod 7 bölgelerine aktarılmaya çalışıldı. Karar iki aşamalı:

1. **Özellik imzası**: her bölgenin rakam tablosundan değişme, birim eleman, yutan eleman,
   sonucun rakam aralığından taşması, büyüme, ardıl özellikleri okunur. Benzerlik 0,8'in
   altındaysa aktarım denenmez.
2. **Yerel kanıt**: aktarılan dal aday doğar, kaynak bölgedeki kanıtı taşımaz, kökeni
   `aktarildi`, `source_ref`'i kaynak dal.

| hedef | imza benzerliği (+ / ×) | karar | 60 soruda doğrulayıcı çağrısı | verilen yanlış | hesap kapalı 100 büyük soru |
|---|---|---|---|---|---|
| ikili | 1,00 / 0,86 | aktarıldı | 7 | 0 | 100 doğru |
| on altılık | 1,00 / 1,00 | aktarıldı | 7 | 0 | 100 doğru |
| mod 7 | 0,57 / 0,71 | reddedildi (taşma, büyüme, ardıl farklı) | 60 | 0 | 100 bilmiyorum |
| mod 7, zorla | — | aktarıldı, yerel kanıtla yasaklandı | 152 | 0 | 100 bilmiyorum |

Dürüst karşılaştırma: aktarımsız sıfırdan keşif de ilk güvenilir plana **3 doğrulayıcı
çağrısında** ulaşıyor, çünkü keşif her deneme sorusunda bütün adayları aynı anda
karşılaştırıyor. Aktarımın bu ölçekte kazandırdığı doğrulayıcı çağrısı değil:

- ilk güvenilir plana kadar aday çalıştırması: işlem başına 11–14 yerine 3–4 (24 aday yerine 1–2);
- **ne zaman denenmemesi gerektiğini** bilmek: mod 7'ye zorla aktarım 60 soruda 152
  doğrulayıcı çağrısına mal oldu (her yanlış denemede kullanılan olguların teşhisi),
  imza kontrolü bunu sıfıra indirdi. Zorla aktarımda bile kullanıcıya yanlış cevap
  verilmedi: aday dal önce denenir.

Pahalı alanlarda (aday başına bir ispat denemesi ya da simülasyon) aday sayısındaki fark
doğrudan maliyettir; bu deney aritmetikte onu göstermek için fazla ucuz.

### Sınırlar

- Koşul dili sınırlı: en fazla iki `and` zincirinin `or`'u, her biri en fazla 4 atom.
  Daha karmaşık geçerlilik bölgeleri bulunamaz (sistem o zaman bölmez).
- Formül araması `+ − ×` ve küçük sabitlerle, 9 düğüme kadar. Bölme, kuvvet, mod,
  mutlak değer yok; |a − b| iki koşullu parça olarak bulunuyor. Arama saf Python'da
  işlem başına ~1 sn sürüyor; Rust taşımasının ilk adaylarından.
- Plan uzayı elle tasarlandı (4 eşleşme × 2 konum × 3 birleştirme). Ödünç alma ve
  uzun bölme bu uzayda yok. (Dördüncü deneyde plan uzayı kaldırıldı ve ödünç alma
  icat edildi; aşağıya bakın.)
- Aktarım imzası 7 elle seçilmiş özellikten oluşuyor; benzerlik eşiği (0,8) de elle.
  Bunlar ileride kendileri öğrenilmeli.
- Koşul keşfinin doğru sonuç vermesi için karışık sorular gerekiyor (keşif oranı 0,3):
  yasaklanmış bir kural ara sıra yeniden denenmezse karşı örnek birikmez.

## A3 dördüncü deneyi: yapı taşlarının icadı

Sonuçlar `experiments/sonuclar_a3_icat.md`; çalıştırma 48 saniye.

Önceki deneylerde sistem 24 **elle yazılmış** plan arasından seçim yapıyordu. Bu deneyde
hazır plan yok, verilen yöntem yok, elde ya da ödünç kavramı yok (`dal/invent/`).

### Verilen ve icat edilen

| verilen | icat edilen |
|---|---|
| işaretli rakam toplama tablosu (−9 … 9), 0–9 çıkarma ve çarpma tabloları | elde kuralı, ödünç kuralı |
| rakam gösterimi: `lo(v)` son rakam, `hi(v)` geri kalan | işlem programlarının kendisi |
| genel liste işlemleri: `zip`, `outer`, `shift`, `map`, `fold`, `scan` | yeniden kullanılabilir parçalar (kütüphane) |

### Nasıl

1. **Adım kuralı araması.** `scan` bir listeyi soldan sağa bir durum taşıyarak dolaşır; ama
   her sütunda ne yazılacağı ve ne taşınacağı verilmez. Bunlar `x`, `c`, `lo`, `hi` ve tablo
   okumalarından kurulan küçük ifadelerdir: 8 düğüme kadar ~13.700 farklı ifade bir kez
   numaralandırılır (1,6 sn). Kural hedef cevabın rakamlarından geriye doğru aranır: ilk
   sütunda taşınan değer 0'dır, bu "yaz" adaylarını eler; "taşı" adayı her sütunda sonrakinin
   yazılabilmesini sağlamalıdır.
2. **Program araması.** Genel liste işlemleri ve kütüphane parçalarından, türüne uygun
   programlar boyut sırasıyla kurulur; örneklerde aynı sonucu veren programlardan biri tutulur.
3. **Karşı örnek.** Bulunan program 40 yeni soruda sınanır. Yanlış çıktığı ilk soru eğitime
   eklenir, arama tekrarlanır. Toplama için ilk bulunan kural (`yaz c + lo(x); taşı hi(x)`)
   6 örneğe uyuyordu ama 9'un üstüne gelen eldeyi bilmiyordu; tek karşı örnekle doğrusu bulundu.
4. **Kütüphane öğrenme (uyanma–uyku).** Çözülen her programdan parçalar çıkarılır: programın
   tamamı ve her `scan` alt ağacı. Çözülemeyen işler bir sonraki turda bu parçalarla yeniden
   denenir. Hangi işin önce çözüleceği verilmez.

### Sonuç

```
+ : scan[yaz lo(T+(c, lo(x))); taşı T+(hi(x), hi(T+(c, lo(x))))](zip[T+](A, B))     1. tur
− : scan[yaz lo(T+(x, c)); taşı hi(T+(x, c))](zip[T-](A, B))                          1. tur
× : fold[f1](map[f2](shift(outer[T*](A, B))))                                          2. tur
    f1(X, Y) = toplamadan çıkarılan "iki sayıyı topla" parçası
    f2(X)    = toplamadan çıkarılan "sütunları düzelt (elde)" parçası
÷ : bulunamadı
```

- **Çıkarma artık ödünçle yapılıyor.** A3 üçüncü deneyinde 12 basamaklı rastgele
  çıkarmaların 99/100'üne "bilmiyorum" deniyordu; şimdi 100/100 doğru (`9000 − 1`,
  `10^12 − 1` dahil). Ödünç kuralını sistem kendisi buldu: `−4 = −1·10 + 6` gösterimiyle
  eldenin aynı biçimi.
- **Çarpma, icat edilmiş parçalar olmadan bulunamıyor.** Kütüphane kapalıyken aynı arama
  çarpmayı hiçbir turda bulamadı (1106 program denendi). Kütüphane açıkken 2. turda,
  toplamadan çıkarılan iki parçayla uzun çarpma kuruldu.
- Hesaplama kapalıyken 12 basamaklı 100'er soru: toplama, çıkarma (a ≥ b), çarpma 100/100
  doğru; negatif cevaplı çıkarma ve bölme 100/100 "bilmiyorum"; **yanlış cevap yok**.
- Aynı dil başka tabanlarda sıfırdan: ikili ve on altılık tabanda +, −, × bulundu,
  60/60 doğru. Mod 7'de + ve × bulunamadı (konumlu yazım orada geçerli değil); yanlış cevap yok.
- Programlar ve parçalar dal olarak saklanıyor; program **aday** doğup denemelerle güven
  kazanıyor ve kullandığı parçalara bağımlılıkla bağlı.

### Hâlâ elle verilenler (dürüstçe)

- **Temel dil.** `zip`, `outer`, `shift`, `map`, `fold`, `scan` ve adım ifadelerinin dilbilgisi
  bizim seçimimiz. Genel liste işlemleri, aritmetiğe özgü değil; ama `outer` ve `shift`'in
  seçilmesinde uzun çarpmayı bilmemizin payı olabilir. Bunun sınaması, aynı dili aritmetikle
  ilgisiz alanlarda denemek. Her öğrenen sistemin bir temel dili vardır (DreamCoder'ınki
  lambda hesabı); fark, temel dilin artık yöntem içermemesi.
- **Gösterim.** Sayının rakamlarla yazımı ve negatif küçük sayının `hi·10 + lo` yazımı verildi.
- **İşaretli toplama tablosu.** Ödünç için −1 ile toplamalar gerekiyor; bu olgular tablo
  olarak verildi (yöntem değil, olgu).
- **Bölme yok.** Uzun bölme "dene, karşılaştır, geri al" döngüsü ister; bu dilde karşılaştırma
  ve koşullu dallanma yok. Sistem bölmede dürüstçe "bilmiyorum" diyor.
- **Negatif sayılar yok.** Gösterimde işaret olmadığı için negatif cevaplar yazılamıyor.
- Ölçek küçük: dört işlem, iki tur. Kütüphane büyüdükçe arama alanı da büyür; parçaları
  seçme ve budama (Stitch tarzı sıkıştırma) henüz yok.

## Rust çekirdeği: yapı taşı icadı

Ayrıntılar `rust/README.md`'de. İcat aramasının sıcak kısımları (ifade evreni, adım kuralı
araması, program değerlendirme ve arama) Rust'a taşındı. Python sürümü referans olarak kaldı;
derlenmiş modül kuruluysa kendiliğinden kullanılır.

- **Birebir uyum.** 12 uyum testi iki uygulamayı yan yana çalıştırıyor: aynı ifadeler aynı
  sırayla, aynı adım kuralları, aynı programlar, aynı sayaçlar, aynı durma nedenleri.
- **Hız.** İcat döngüsü 5,07 → 0,26 sn; A3 dördüncü deneyi 48 → 8 sn.
- **Bütçeyle arama.** Arama artık neden durduğunu söylüyor: `bulundu`, `boyut sınırı`,
  `aday bütçesi` ya da `süre`, ve her boyutta kaç yeni (gözlemsel olarak farklı) program
  çıktığını. Bölme için, toplama ve çıkarmanın parçaları kütüphanedeyken, 9 düğüme kadar 40.284 program 0,3 sn'de tarandı; her boyutta hâlâ
  binlerce yeni program çıkıyor. Yani "bu boyutlarda yok" denebiliyor, "dilde yok" denemiyor.
- **Diskteki evren.** İsteğe bağlı (`cache_dir`). Tablo içeriği ve ayarlardan türeyen
  anahtarla saklanıyor; tablo değişince eski dosya kullanılmıyor; yarım yazılmış ya da bozuk
  dosya yeniden kuruluyor. Ama ölçüm, bu ölçekte faydasının az olduğunu gösterdi (okumak
  kurmaktan yalnızca 2–3 kat hızlı, 10 düğümlük evren 237 MB), bu yüzden varsayılan kapalı.

## Konuşma: Dal ile Türkçe

```bash
dal                          # ya da: python -m dal.dil
dal --model qwen2.5:7b       # anlamadığı cümlelerde yerel Ollama modelinden yalnızca niyet ister
```

Gerçek bir konuşma dökümü: `docs/ornek_konusma.md` (`python tools/ornek_konusma.py` üretir;
cevaplar elle düzenlenmedi).

### Ne anlıyor

- **Hesap**: işleçli (`12 artı 7`, `3 + 4 * 5`, `2 üzeri 10`), fiilli (`12 ile 7'yi topla`,
  `1000'den 1 çıkar`, `48'i 6'ya böl`), tekli (`9'un karesi`). Sayılar rakamla (`1.000.000`, `3,5`,
  `12'ye`) ya da yazıyla (`bin iki yüz otuz dört`, `onbeş`, `dördü`). Çıkarma ve bölmede
  işlenenlerin rolü Türkçe eklerden okunur: `1'i 1000'den çıkar` = 1000 − 1.
- **Eklerden anlama** (`dal/dil/roller.py`): kurallar bir cümleyi anlamazsa, cümle sözcük sırasına değil
  eklerin verdiği rollere bakılarak çözülür. `şunu bir de ikiyle çarp bakalım ne çıkıyor`: `çarp` işlem kökü,
  `şunu` önceki sonuç, `ikiyle` "iki" + vasıta eki. Fiil ekleri de tanınır (`bölüver`, `toplayalım`,
  `çarpar mısın`). Rolü olmayan sözcükler hesaba katılmaz ama **hangileri olduğu cevapta yazılır**:
  "(Şöyle anladım: 1.692 × 2; hesaba katmadığım sözcükler: “bir de”, “çıkıyor”)". İkinci sayı yazılmadıysa
  (`5'e böl`) önceki sonuç kullanılır ve bu da söylenir. Tahmin etmediği durumlar: problem metni
  (`3 elma ile 5 armut`), olumsuzluk ve koşul (`çarpma`, `çarpmadan önce`, `eğer`), birden çok işlem,
  işlemi değiştiren sözcükler (`yarısı`, `yüzde`). Ezber yoktur; hiç görülmemiş söyleyişlerle sınanır
  (`tests/test_roller.py`, 30 cümle).
- **Gönderme**: `bunu 3 ile çarp`, `sonuca 8 ekle`, `bu sayının karesi`.
- **Cevap hakkında**: `nasıl buldun?`, `emin misin?`, `nereden biliyorsun?`. Cevaplar uydurma
  değil; cevabı veren dalın izinden, kanıt sayaçlarından ve kökeninden okunuyor.
- **Düzeltme**: `yanlış, 56 olmalı`. Sistem doğrulayıcıyla yeniden hesaplar. Kullanıcı yanılıyorsa
  bunu söyler. Sistem yanılmışsa hatanın kaynağını arar: yöntemi soruya yeniden uygulayıp
  kullandığı küçük olguları bulur, bozuk olanı onarır, ona dayanan dalları şüpheli işaretler ve
  suçu yönteme yüklemez.
- **İddia**: `7 çarpı 8 = 57` → "Bence değil: 56." Kullanıcının sözü doğrulanmadan kabul edilmez.
- **Öğretme**: `3 # 4 = 15`. Kullanıcının kendi işlemi için doğrulayıcı kullanıcının kendisidir.
  5 olgudan sonra sistem kural çıkarır (`a + a × b`) ve bir sınama sorusu sorar. Kuralı önce
  "tahmin" diye sunar; 3 onaydan sonra tahmin demeden kullanır. Kullanıcı yanlış derse kuralı bırakır.
  Bilmediği bir soruyu kullanıcıya sorar; yalnızca sayıyla verilen cevaptan da öğrenir.
- **Kip**: `hesap yapmadan cevapla` → yalnızca bildikleriyle. Henüz yeterince sınanmamış bir
  yöntemi varsa bunu açıkça söyler ve kullanmaz.
- **İcat**: `kendi yöntemini bul` → toplama, çıkarma, çarpma yöntemlerini icat eder.
- Hafıza bir dosyada: öğrenilenler oturumlar arası kalır.

### Ne anlamıyor (dürüstçe)

- **Serbest Türkçe.** Anlama katmanı kurallarla çalışır; kapsamı aritmetik ve kendi cevapları
  hakkındaki sorular. `bugün hava nasıl` ya da problem metinleri (`on iki tane yedili grupta
  toplam kaç kişi var`) için **tahmin yürütmez**, "anlamadım" der. Bu, deneme sırasında bilerek
  sıkılaştırıldı: ilk sürüm son cümledeki "toplam" sözcüğünü toplama sanıp 12 + 7 hesaplıyordu.
- **Dil modeli seçeneği.** `--model` verilirse, kuralların anlamadığı cümle yerel bir modele
  (Ollama) gönderilir ve modelden yalnızca sabit şemalı bir JSON *niyet* istenir. Modelin verdiği
  her sayı cümlede geçmeli, yoksa niyet reddedilir. Cevabı her zaman Dal verir. Modelle anlaşılan
  her hesabın başına "(Şöyle anladım: 12 × 7)" yazılır. Bu bağlantı sahte bir Ollama sunucusuyla
  test edildi; **gerçek bir modelle burada denenmedi** (çalışma ortamında model yok).
- Karekök, kesirler, negatif sayılarla yöntemler, birimler, sözel problemler yok.

## Anlama: "anladıklarım şunlar, doğru mu?" ve anlama sınavı

Uzun, çok parçalı bir istek yazıldığında Arboris işe başlamadan önce anladıklarını sıralar: amaç,
istenenler (numaralı), koşullar ve emin olmadıkları. Kullanıcı "evet" der, bir maddeyi numarasıyla
düzeltir ("2: …"), çıkarır ("sil 3") ya da ekler ("ekle: …"). Onaydan sonra her maddeyi dener ve
**madde madde teslim raporu** verir: hangisini yaptı, hangisini neden yapamadı. Ne anlaşıldığı ve
nasıl düzeltildiği `~/.dal/anlama/istekler.jsonl` dosyasına yazılır (yalnızca bu bilgisayarda).

Yan paneldeki **Anlama sınavı**, kullanıcının Arboris'e gerçekten yazdığı mesajlardan bir sınav
kurar: her mesajda Arboris'in onu nasıl anladığı yazar, kullanıcı "doğru / yanlış anlıyor" diye
işaretler, yanlışsa ne demek istediğini yazar. Puan ve günlük geçmişi "Arboris derdimi yüzde kaç
anlıyor?" sorusunun cevabıdır. Arboris bir mesajı artık farklı anlıyorsa eski işaret geçmez.

## Katkı: öğrettiklerini paylaşmak

Dal haritasındaki **Katkı** düğmesi iki iş görür:

* **Gönder:** Kullanıcı öğrettiği dalları, "anladıklarım" listesinde yaptığı düzeltmeleri ve anlama
  sınavı işaretlerini **tek tek seçer**; konuşmalar, belgeler ve hafızanın geri kalanı pakete hiç girmez.
  Paket düz bir metin dosyasıdır (`arboris-katki-….txt`), göndermeden önce okunabilir. CC0 1.0 (kamu malı)
  onayı olmadan oluşmaz. GitHub deposundaki "Katkı paketi" formuna eklenerek gönderilir; kimsenin
  bilgisayarına doğrudan bağlanılmaz. Form: [Katkı paketi gönder](https://github.com/Sojo-JustHuman/Arboris/issues/new?template=katki.yml).
* **Gelen katkılar:** Paket yalnızca veri olarak okunur, hiçbir şey çalıştırılmaz; biçimi, boyutu, lisansı
  ve özeti tutmayan paket reddedilir. Gelen dallar ana hafızaya karışmaz, "katkı" bölgesine girer;
  hesapla sınanabilenler Arboris'in kendi hesabıyla yeniden sınanır, yanlış çıkanlar kullanılmaz.
  Bir paket tek düğmeyle geri alınır.

## Konuşma hafızası ve seni tanıma

Büyük dil modelleri konuşmayı sınırlı bir pencerede tutar; konuşma uzayınca baştakiler unutulur. Arboris
konuşmanın tamamını saklar ve gerektiğinde **içinde arar**; mesaj sayısı fark etmez, cevap kayıttan alıntıyla
gelir:

* `az önce ne sordum`, `ilk sorduğum neydi`, `151. mesajım neydi`, `neler konuştuk`
* `fotosentez hakkında ne demiştin`: bir konu birkaç yerde geçiyorsa tahmin etmez, adayları gösterir.
* `hangi sonuçları bulduk`, `ilk sonucu 2 ile çarp`, `ikinci sonuçtan 8 çıkar`: her hesabın sonucu, hangi
  mesajda bulunduğuyla birlikte ayrıca kaydedilir; eski bir konuşmaya dönünce de kullanılabilir.

Kendin hakkında söylediklerini (`benim adım Akif`, `23 yaşındayım`, `Ankara'da yaşıyorum`, `mesleğim …`) ayrıca
uyarı vermeden, bir insan gibi aklında tutar: `adım ne`, `benim hakkımda ne biliyorsun`. Hepsi yalnızca bu
bilgisayarda (`~/.dal/kullanici.json`) durur; katkı paketlerine ve eğitim verisine girmez. **Ayarlar**'dan tek tek
ya da hepsi birden silinebilir, hatırlama tamamen kapatılabilir.

## K0: örneksiz cümleden program

`python -m dal.kod k0` Arboris'e örnek vermeden 30 Türkçe cümle sorar ("listeyi sırala", "listeyi sırala sonra
ters çevir", "sayıların toplamının karesini al"…) ve yazdığı programı gizli testlerle kum havuzunda puanlar.
Sorular üç grupta: tek kavram, birleşik ve bugün beklenmeyen (sayı argümanı, süzme: puanın neyi kapsamadığı
görünsün). Projenin asıl ölçüsü bu puandır.

İki şey puanı taşır:

* **Yapı taşları.** Python'un hazır yapıları (`sorted`, `sum`, `max`, `str.upper`, `str.split`…) Arboris'in
  kendi denemeleriyle kurduğu atlastan çözücüye taş olarak girer; türleri ve örnekleri yoklamayla bulunur.
  Kafada çalıştırmaya yalnızca güvenli yapılar girer (dev çıktı üretebilen `pow`, `range`, `str.zfill` gibi
  yapılar girmez). "Sırala" artık 10.000 adayda bulunamayan bir görev değil, `sorted(x)`.
* **Kavram adları.** Kavramlar örnekle öğretilir ("sırala şu demek: [3, 1, 2] -> [1, 2, 3], …"); cümlede adları
  geçince örneksiz çözülür. Birden çok ad geçerse geçiş sırasıyla bağlanır: Türkçede sıra çoğunlukla işlem
  sırasıdır ("sırala sonra ters çevir", "toplamın karesi": önce toplam). Ekli hâller tanınır ("sıralayıp",
  "tersini"); "kaç X" ile "X sayısı" aynıdır.

Bugünkü puan: hiç kavram öğretilmemişken 0/30; 15 temel kavram öğretilince (`--ders`, yalnızca ölçüm için,
geçici hafızaya) 25/30 (tek kavram 15/15, birleşik 10/10, beklenmeyen 0/5). Dürüst not: sınav cümleleri ve
ders adları aynı elden çıktı; gerçek ölçü senin kendi cümlelerindir.

## Sade cümleyle internetten kavram öğretmek

İnternetli sohbette Python'daki adı bilmen gerekmez: `en büyüğü bulmayı öğren`, `sıralamayı öğren`,
`eleman sayısını bulmayı öğrenir misin`. Arboris cümleden kavramı çıkarır, Python belgesinin **Türkçe**
çevirisinde hazır yapıların açıklamalarını okur ve yalnızca kendi yapı taşları arasındaki adayları, kendi
denemelerinin örnekleriyle gösterir: "Şunu buldum: `max`. [3, 1, 2] → 3. Senin “en büyük” dediğin bu mu?"
**evet** dersen kavram öğrenilir ve cümlelerde kullanılır; **hayır** dersen sıradaki aday, aday kalmazsa
örnek ister. Onay olmadan bağlamaz: belgeden çıkarılan anlam yanlış olabilir. Ana pencerede aynı cümle iki
yolu da söyler.

Türkçe çevirinin bir kısmı hâlâ İngilizce (ör. `reversed`). Türkçe belgede aday yoksa Arboris belgenin özgün
(İngilizce) hâlinde arar. Arama sözcükleri önce kendi sözlüğünden gelir; yoksa tampon model önerir ("ters" →
"reverse"). Tampon yalnızca arama anahtarı verir: bulunan aday yine Arboris'in kendi denemeleriyle gösterilir,
cevapta sözcüğün tampondan geldiği yazar, onay olmadan hiçbir şey öğrenilmez. Onaylanan eşleşme ("ters" ↔
"reverse") Arboris'in sözlüğüne kanıtlı bir dal olarak girer; bir dahakine o kavram için tampona sorulmaz.

## Örnekle öğretmek: “hesap makinesi şu demek…”

Cümleden program yazmayı henüz bilmiyor; ama bir programı **adıyla ve örnekleriyle** öğretebilirsin:

```
hesap makinesi şu demek: (3, +, 4) -> 7, (10, +, 5) -> 15, (9, -, 5) -> 4, (10, -, 3) -> 7, (6, *, 2) -> 12, (3, *, 5) -> 15
```

Arboris örnekleri işlem işaretine göre gruplara ayırır (böl ve çöz), her grup için ayrı küçük bir program bulur
(birikimdeki parçalarla), hepsini “eğer işlem '+' ise …” zinciriyle birleştirir, gerçek Python'da doğrular ve
**adıyla** kalıcı olarak saklar. Sonra:

* `bana hesap makinesi yap` → öğrendiği programı yazar; ne zaman, kaç örnekle öğrendiğini söyler.
* `hesap makinesi programına üs alma ekle: (2, ^, 3) -> 8, (3, ^, 2) -> 9, (2, ^, 5) -> 32` → eski ve yeni
  örnekleri birlikte çözer; eski davranış bozulmazsa yeni program eskisinin yerine geçer (eskisi arşivde).

Ezber yalnızca addır (bir sözcüğün neyi gösterdiği mantıkla çıkarılamaz); program aramayla bulunur ve örneklerde
olmayan girdilerde de çalışır. Tek örnekli bir dalı tahmin etmez, örnek ister; iki örnekli dallarda “birden çok
program uyabilir” diye uyarır (iki örnekle üs alma `a * b + a` sanılabilir, üçüncü örnek bunu düzeltir).
İşlem sayıyla kodlanmışsa (1 = topla, 2 = çıkar) da çalışır.

## Ondalıklı sayılar ve gerçek bölme

Örneklerde ondalıklı sayılar okunur: `2.5`, `[1.5, 2]`, Türkçe virgülle `-> 2,5`. Sonuçlardan biri ondalıklıysa hepsi
ondalıklı sayılır: `[2, 4] -> 3, [1, 2, 3, 4] -> 2.5` ortalamadır, `3` de `3.0`'dır.

Gerçek bölme (`/`, sonucu ondalıklı: 7 / 2 = 3.5) yeni bir yapı taşı. Arboris'e anlamı söylenmedi: keşif onu öbür
taşlar gibi Python'da çalıştırarak tanıdı (7 / 3 = 2.333… ne tam bölme ne başka bir bilinen işlem). Toplama,
çıkarma, çarpma ve karşılaştırma ondalıklı sayılarla da çalışır; tam bölme, kalan ve liste sırası yalnızca tam
sayıyla. Sonuçlar ondalıklıysa arama "biriktir, sonra böl" biçimini de dener; ortalama bu yüzden taşsız da
bulunur (döngüyle toplayıp eleman sayısına böler). Sonradan eklenen taş eski taşların kimliklerini değiştirmez:
önceden öğrettiğin programlar aynen çalışır.

Sınır: 1/3'ü 0.3333333333333333 olarak hesaplar; örnekte `0.33` yazarsan tutmaz. Şimdilik tam değerleri ya da
2.5, 0.25 gibi tam bölünen değerleri ver. Okuyamadığı bir değer görürse (`[a, b]`) tahmin etmez, söyler.

## Yazdığı programı düzeltmek: “yanlış, … -> …”

Arboris bir program yazdıktan hemen sonra (öğretme, `bana X yap`, `python'da yaz: …`) gelen ve `yanlış`, `hayır`,
`olmadı`, `doğru değil` ile başlayan örnekli mesaj o programa düzeltmedir:

```
ortalama şu demek: [2, 4] -> 3, [10, 20, 30] -> 20, [1, 3] -> 2      → sum(x) // len(x)
yanlış, [1, 2, 3, 4] -> 2.5
→ Haklısın: programım [1, 2, 3, 4] için 2 (sen 2.5 dedin). Düzelttim … sum(x) / len(x)
```

* Önce programın o girdide gerçekte ne verdiğine bakar; zaten senin dediğini veriyorsa söyler, sahte düzeltme yapmaz.
* Aynı girdili eski bir örneği seninkiyle değiştirir ve bunu söyler.
* Uyan bir program bulamazsa söyler; öğretilmiş programın eskisi olduğu gibi kalır. Başka bir örnek de yanlışsa onu
  da aynı şekilde düzeltebilirsin.
* Örneksiz `yanlış` derse hangi girdide ne çıkması gerektiğini sorar; sonraki mesajda yalnızca örneği yazman yeter.
* Program dışında `yanlış, 21 olmalı` eskisi gibi hesap düzeltmesidir.

## Kod çözücü Rust'ta (isteğe bağlı)

Kod çözücü adayları kafasında çalıştırırken her adayı Python'da yorumluyordu. Bu yorumlayıcı Rust'ta da var
(`rust/dal-kod`, Python modülü `dal_kod_rs`); kuruluysa adaylar 4.096'lık partiler hâlinde Rust'ta denenir.
Sonuç Python'unkiyle birebir aynıdır: aynı sıra, aynı deneme sayısı, aynı yakın adaylar (uyum testleri:
`tests/test_kod_rust.py`). Rust'ın birebir yapamadığı adaylar (çok büyük sayılar, Python'un hazır yapıları,
ondalıklı sayılar) Python'a geri verilir. 2 çekirdekli makinede zor bir görev 3,4 → 1,6 sn; 44 görev 7,7 → 4,6 sn.

Kurmak için `kisayollar\15-Rust-Kur.cmd`: önce GitHub'daki son sürümden hazır paketi indirir (haftalık yayından
sonra GitHub Actions derler), yoksa bilgisayarda Rust varsa kendisi derler. Kurulu değilse Arboris Python'la
aynı sonucu verir. Ayrıntı: `rust/README.md`.

## Birikim: çözdükçe güçlenmek

Birikim Arboris'in çekirdeğinde (`dal.core.birikim`) ve hiçbir alanı tanımaz. Bir alan bir işi çözüp kendi
doğrulayıcısıyla doğruladığında çözümünü **parça** olarak yazar; sonraki işlerde arama önce parçalarla kurulan
adaylardan başlar. Çekirdek parçaları saklar (kalıcı `soyutlama` dalları; kanıtları ve bağımlılıklarıyla),
türlerine göre süzer (iş “liste → sayı” ise yalnızca ona yarayabilecek parçalar), işe yarayanları önce dener
ve adayları en basitten başlayarak kurar. Parça yalnızca nereden aranacağını değiştirir: parçayla kurulan
her çözüm yine alanın kendi doğrulayıcısından geçer. Yarın eklenecek bir alan da yalnızca iki şey verir: bir
çözümü nasıl çalıştıracağı ve ifadelerini nasıl yazacağı.

Bugün kod çözücü ve aritmetik icadı çekirdeği kullanıyor. Ölçmek için: `python -m dal.kod birikim` aynı 20
görevi iki kez çözer. Sıfırdan 15/20 görev ve 136.246 aday; birikimli 20/20 görev ve 84.852 aday. Birleşik
görevler (ortalama, toplamın karesi, çarpım eksi toplam…) sıfırdan hiç bulunamıyor, birikimli 4–524 adayda
bulunuyor. Bedeli: ilgisiz görevlerde parçalara en çok 1.000 aday harcanıyor (bütçe); strateji hafızası
işe yarayanları öne aldıkça bu pay azalır.

## Kollar: tek akıl, aynı anda birçok iş

Başka sistemler birden çok yapay zekâyı birbirine bağlar; her biri ayrı akıldır ve birbirine metinle bilgi
taşır. Arboris'te akıl tektir, kolları çoktur (`dal.core.kollar`): bütün kollar aynı hafızayı, aynı birikimi ve
aynı kanıt sistemini kullanır. Bir kol üç hâlden birindedir. **Düşünürken** işlemci kullanır; aynı anda düşünen
kol sayısı çekirdeklerin yarısıyla sınırlıdır. **Beklerken** (kum havuzu, internet, tampon modeli) hiçbir şey
harcamaz, o sırada başka bir kol düşünür. **Uyurken** bir olayı bekler: işini çözmek için henüz olmayan bir
parçaya ihtiyacı olan kol uyur, başka bir kol o parçayı bulunca uyanıp yeniden dener. Uyandıracak kimse
kalmadıysa vazgeçer; kilitlenme olmaz. Hafızaya yazmak tek kapıdandır, dosya bozulmaz.

**Beyin** çekirdeği kime vereceğine karar verir. Kollar işlerini dilimlere böler (bir dilim en çok 1.000
aday); her dilimden sonra beyin çekirdeği en umutlu kola verir. Puan, "bu dilim işi çözer mi" tahminidir ve
deneyimden öğrenilir: aynı türden (ör. liste → sayı) işler geçmişte kaçıncı dilimde çözüldü, parçalarla kurulan
dilimler ne sıklıkla tuttu. Taze kollar önde, uzun süren umutsuz aramalar geride kalır; başka kolların beklediği
parçayı bulabilecek kol öne geçer; uzun süre sırada kalanın puanı yaşlandıkça artar. Uyuyan kol yalnızca
işine yarayacak parça gelince uyanır ve yalnızca yeni parçalarla kurulan adayları dener. Her kararın nedeni
kaydedilir ("parça dilimi; bu dilimde çözme tahmini %80; 1 uyuyan kolu uyandırabilir").

`python -m dal.kod kollar` 44 görevi (20 bilinen, 17 birleşik, bugünkü yapılarla çözülemeyen 7) karışık sırayla
çözer; 2 çekirdekli bir makinede:

| | çözülen | süre | görevlerin yarısı |
|---|---|---|---|
| sırayla, tek kol | 18/44 | 6,5 sn | |
| sırayla, en iyi sıra (sırayı bilen biri vermiş gibi) | 37/44 | 6,5 sn | |
| kollar, basit beyin | 39/44 | 18,4 sn | 14,1 sn'de |
| kollar, akıllı beyin | 39/44 | 15,5 sn | 9,3 sn'de |

Kollar sıradan bağımsızdır ve en iyi sıradan bile 2 görev fazla çözer (yeni parça geldikçe eski görevlere
döner). Bedeli: 2 çekirdekte en iyi sıradan yavaştır, çünkü her yeni parça birçok kolda yeniden denenir. Daha
çok çekirdekte süre kısalır.

## Adım adım hesap

“47'yi 36 ile çarpıp 12 ekle, sonra 4'e böl” gibi sıralı istekler adımlara bölünür (“sonra”, “ardından”,
virgül, “-ıp” eki). Her adım ayrı anlaşılır ve doğrulanır; cevap adımları ve sonucu gösterir. Bir adım
anlaşılmazsa tahmin edilmez: o ana kadar yapılanlar ve takılınan adım söylenir. “karesini al”, “yarısı kaç”,
“3 katını al” önceki sonuca uygulanır. İç içe ifadeler (“3 ile 4'ün toplamını 5 ile çarp”) henüz yok.

## “Daha detaylı açıkla”

Ayrıntı isteği son cevabın türüne göre açılır ve aynı metin iki kez yapıştırılmaz: “ne yapabiliyorsun” →
“açıkla” genel ayrıntıyı verir; bir daha istenirse bölümler (hesap, Python, hafıza…) listelenir, seçilen bölüm
daha derin anlatılır. Konu cümlede de söylenebilir: “ne yapabildiğini açıkla”, “python kısmını detaylı anlat”.

## Ek bileşenler ve topluluk

Kenar çubuğundaki **Ek bileşenler** üç bölümden oluşur:

* **Bileşenler:** çekirdeğe gerekmeyen ağır parçaları uygulamanın içinden kurmak. *Tampon model* (Ollama ve
  düşünmeyen Qwen3-4B, ~3,5 GB) ve *Eğitim ve modeller* (ekran kartına uygun PyTorch; sürücüye göre `cu128`,
  `cu126`, `cu118` ya da işlemci sürümü kendiliğinden seçilir, ~3 GB). Kurmadan önce ne kadar indirileceği
  ve nereye bağlanılacağı yazılır; kurulum günlüğü canlı görünür. Hazır pakette "Eğitim", modellerin yanına
  ayrı bir Python ortamı (`uv` ile) ve tam Arboris kurar; paket bir sonraki açılışta tam sürümü başlatır.
* **Topluluk modelleri:** başkalarının eğittiği modelleri adresinden ya da dosyadan eklemek. Arboris'in
  kuralları resmî Arboris içindir; başka bir modeli kullanmak kullanıcının kararıdır. Bu yüzden yasak yok,
  uyarı var: model eklenirken neyle eğitildiğinin doğrulanamayacağı açıkça söylenir; kullanılırken her
  cevabında "topluluk modeli" etiketi görünür; resmî Arboris'e ve eğitimine hiçbir zaman karışmaz. Bir anlama
  modeli senin anlama sınavınla ölçülebilir. **Tek yasak güvenlik içindir:** yalnızca Arboris'in `.dalm`
  biçimi kabul edilir; `.pt`/`.pkl` dosyaları açıldığı anda kod çalıştırabildiği için alınmaz.
* **Paylaş:** öğrettiklerini (internetten sınayarak öğrendikleri dahil) katkı paketi olarak paylaşmak (alan
  Arboris her şeyi kendisi yeniden sınar), model paylaşma yolu ve kod önerisi. Kod uygulamadan başka
  kullanıcılara asla gitmez: öneri GitHub'da pull request olarak açılır, testlerden ve incelemeden geçer.

## İnternetli sohbet

Ana pencerede Arboris hiçbir zaman internete bağlanmaz. Kenar çubuğundaki **İnternetli sohbet** ayrı bir pencere
açar; ilk açılışta ne olacağını anlatan bir onay ister ve açıkken üstte "İnternet açık" şeridi durur.

* **Nereye bağlanır:** yalnızca Vikipedi'ye, Python belgelerine (docs.python.org, kendi Python sürümünün sayfası)
  ve mesajında açıkça yazdığın adrese. Kendiliğinden genel web araması yapmaz. Bağlandığı her yer cevabın üstünde
  satır satır görünür.
* **Kopyalamaz; bakar, çalıştırır, karşılaştırır, öğrenir.** `python belgesinden öğren: statistics` dersen sayfadaki
  her tanımın `>>>` örneklerini kendi kum havuzunda çalıştırır, sonucu belgeyle karşılaştırır. Tutanları öğrenir;
  belgeyle çelişenleri (ör. başka bir Python sürümünde farklı davranan) öğrenmez ve bunu söyler. Yan etkisi
  olabilecek modüllerin (dosya, ağ, süreç) örneklerini hiç çalıştırmaz.
* **Öğrendiği kalır:** sonra her pencerede, internetsiz anlatır (`statistics.median ne yapar` ya da kısaca
  `median ne yapar`). Dal haritasında "İnternetten öğrendikleri" altında görünür, silinebilir.
* **Sınayamadığını öğrenmez:** yerel dizinde olmayan bir kavramı Vikipedi'den, başlığı, tarihi, adresi ve lisansıyla
  (CC BY-SA 4.0) aktarır; dal yapmaz.
* **Adresten belge:** `şu kitabı öğren https://…/kitap.pdf` dersen yalnızca o adresi indirir ve belgeden öğrenme
  hattına sokar (formüller kitabın örnekleriyle sınanır). Lisansını yazarsan (ör. "açık lisanslı") öyle işaretler.

## Tampon model (geçici)

Arboris'in kendi dil modeli, insanların günlük yazdığı mesajları anlayacak düzeye henüz gelmedi. O güne kadar
açık lisanslı bir model (varsayılan Qwen3-4B, Apache 2.0) **geçici bir konuşma katmanı** olarak kullanılabilir.
İsteğe bağlıdır ve kapalı gelir; kurmak için `kisayollar\14-Tampon-Kur.cmd`. Yalnızca bu bilgisayarda (Ollama,
127.0.0.1) ve ekran kartını eğitimlere bırakmak için işlemcide çalışır.

Sınırları kesindir: Arboris'in anlamadığı bir mesajı, Arboris'in anlayacağı bir isteğe çevirir (cevabı yine
Arboris'in kanıtlı çekirdeği verir) ya da gündelik konuşmada doğal karşılık verir. **Bilgi vermez**: Arboris'in
yeteneği hakkında iddia ("şunu yapabilirim") ya da kaynak ("Vikipedi'ye göre") içeren cevabı geri çevrilir; çevirisi,
mesajında geçmeyen bir konuyu getiremez. Hafızaya yazamaz; yazdıkları Arboris'in kendi modellerini eğitmekte asla kullanılmaz. Yazdığı ya da anladığı her cevap
etiketlidir ve üst çubuktaki "tampon" düğmesiyle tek tıkla kapatılır. Kişiliği `src/dal/tampon/kisilik.txt`
dosyasındadır.

Tek bilinçli esneme: tamponun bir çevirisi işe yaradığında Arboris cümleyi **ezberlemez**. Cümle ile çeviri
arasındaki farktan küçük **anlama kuralları** çıkarır: "bi" bir dolgu sözcük, "-ıver" eki kökün anlamını
değiştirmiyor, "anlat" burada "nedir" demek. Yalnızca kendi çekirdeğinin cümleyi anlayıp aynı cevabı vermesini
sağlayan en küçük kural kümesi tutulur; hiçbiri tutmazsa hiçbir şey öğrenilmez. Böylece "çarpıver"den öğrenilen
kural, hiç görülmemiş "bölüver"de de işe yarar. Bir kural farklı cümlelerde tuttukça güçlenir (3 farklı cümle:
doğrulandı); hemen ardından "yanlış" denirse hata yazılır, hatası başarısına yetişen kural şüpheli olur ve
kullanılmaz. Bilgi ve sohbet cümleleri öğrenilmez. Kurallar dal haritasında "Tampondan öğrenilen kurallar" altında
ayrı görünür, tek tek ya da hepsi birden silinebilir ve anlama ölçümlerinde (A1) kullanılmaz. Arboris'in kendi modeli anlama (A1) ve doğal yazı (B2) eşiklerini geçtiğinde tampon kaldırılacak;
1.0'da tampon yoktur (`SURUM_1.md`).

## Arayüz dili

Arboris ilk açıldığında arayüzün dilini sorar (Türkçe / English) ve seçimi `~/.dal/ayarlar.json`
dosyasına kaydeder; üst çubuktaki **TR / EN** düğmesiyle sonra değiştirilebilir. Bu yalnızca
düğmelerin, menülerin ve açıklamaların dilidir: sohbette Arboris her mesaja o mesajın yazıldığı dilde
cevap verir.

## Dal haritası ve belgeler (arayüz)

Sohbet ekranının yan panelindeki **Dallar** düğmesi, hafızadaki dalları sohbet ekranıyla aynı sakin
renklerde, ağaç gibi dizer: Arboris → kategori (senin öğrettiklerin, kalıplar, kurallar, hesaplanan
olgular, belgeler…) → grup → dal. Hepsi iplerle bağlı; yeşil kesikli ipler "bu dal şuna dayanıyor"
bağlarıdır. Kategori ve gruplar tıklanınca açılır, kapanır; kalabalık gruplar kapalı başlar. Soldaki
**Filtreler** düğmesi kategori, tür ve duruma göre süzer. Dala tıklayınca ne bildiği, kökeni ve kanıtı görünür.

Binlerce birikebilen gruplar haritayı uzatmaz. Hesap sonuçları (toplama, çıkarma, çarpma, bölme) haritada tek
kutudur ("1081 dal ▸ sağda listele"); tıklayınca dalları sağ sütunda aşağı kaydırılan bir listede açılır. Listenin
üstünde gruba özel arama vardır; dala tıklayınca ayrıntısı açılır, "← listeye dön" aramayla birlikte geri getirir;
sağ tıkla silme listede de çalışır. Python belgesi gibi öbür gruplarda ilk 30 dal haritada kalır, fazlası için
"+15 dal daha ▸ sağda listele" kutusu çıkar. Liste 300'er 300'er açılır.

* **Düzenle:** belgeden öğrenilen bir formül ya da sabit yanlış okunduysa (PDF'te alt indisler, üsler, türev
  noktaları sık kaybolur) dalın ayrıntısındaki **Düzenle** ile doğrusunu yazarsın (`t1 = t0 + 2*qc`); çarpım için `*`
  ya da `·`. Arboris düzeltilmiş hâli kitabın aynı yerindeki örneklerle yeniden sınar; dalda senin düzeltmen olduğu
  ve kitaptan nasıl okunduğu görünür. Formül sabite, sabit formüle çevrilebilir; **Kitaptan okunan hâline dön** geri
  alır. Düzeltmeler belge yeniden öğrenilince de kalır ve katkı olarak paylaşılmaz (kitaptan değil, senden gelir).
  Silinen bir formül ya da sabit de yeniden öğrenmede geri gelmez.
* **Sağ tık → Sil:** dal arşive kalkar, Arboris onu artık kullanmaz; ona dayanan dallar şüpheli
  işaretlenir (önce kaç tanesinin etkileneceği söylenir). Aynı bilgi yeniden öğretilirse geri gelir.
  Tohum dalları (temel kurallar) silinmez; nedeni söylenir.
* **Dosya sürükle bırak:** PDF, Word (.docx), metin, Markdown, HTML ya da kod dosyası. Arboris okur,
  paragraflara ayırır, `~/.dal/belgeler` altındaki yerel kütüphanesine ekler. "X nedir" gibi bilgi
  sorularında artık bu belgelerden de cevap verir: **belge adı ve paragraf numarasıyla**. Dosya
  bilgisayardan çıkmaz. PDF için bir kez: `python -m pip install pypdf`.

### Belgeden öğrenme ve telif

Arboris bıraktığın belgeden yalnızca alıntı yapmaz, **bilgi çıkarır**: formüller (`E = h·f`) ve sabitler
(`h = 6,626 × 10⁻³⁴ J·s`). Her formül, kitabın kendi çözümlü örneğiyle sınanır: Arboris örnekteki değerlerle
sağ tarafı kendisi hesaplar, kitabın sonucuyla karşılaştırır ve birimleri denetler. Sonuç Dal haritasında
"Belgelerden öğrendikleri" altında görünür: **doğrulandı**, **sınanmadı** (yakında örnek yok) ya da
**sınamada tutmadı** (çoğu zaman PDF'ten yanlış okunmuş formül). Yalnızca doğrulananlara güvenilir.

Belge eklenirken nereden edinildiği sorulur (açık lisanslı / yasal kopya / emin değilim). Belgenin kendisi
hiçbir yere gönderilmez. Paylaşılabilen şey kitabın cümleleri değil, doğrulanmış bilgilerdir (kaynağıyla
birlikte); "emin değilim" seçilen belgelerden çıkanlar yalnızca bilgisayarda kalır. Telifli bir kitabı
kendi kullanımın için ekleyebilirsin; kitabı yasal yoldan edinmiş olman gerekir. İzinsiz (korsan)
kopyalarda sorumluluk belgeyi ekleyen kişiye aittir. Ücretsiz ve yasal kaynaklar: Vikikaynak, Project
Gutenberg, arXiv'de açık lisanslı makaleler.

## Dil modeli, aşama 1: veri ve ölçüm

Yol haritası tasarım belgesinde ("Dil modeli: yol haritası"). Model eğitmeden önce iki şey
hazır olmalı: eğitim verisi ve modeli dürüstçe ölçecek düzenek. Bu aşamada ikisi kuruldu.

```bash
python -m dal.dil.uretec --n 60000 --cikti veri/anlama        # eğitim + geliştirme verisi
python -m dal.dil.degerlendir veri/anlama/gelistirme.jsonl veri/degerlendirme/el_yazisi.jsonl
dal --kaydet                                                  # anlaşılmayan cümleleri yerel dosyaya yaz
python -m dal.dil.etiketle ~/.dal/anlasilmayan.jsonl          # onları sen etiketle
```

- **Niyet şeması** (`dal/dil/sema.py`): modelin hedef çıktısı, tek ve kanonik JSON biçimi. Kural
  anlayıcı, dil modeli bağlantısı, üreteç ve ölçüm aynı şemayı kullanır.
- **Veri üreteci** (`dal/dil/uretec.py`): etiket cümle kurulurken bilinir, kural anlayıcıdan
  alınmaz. Sayılar rakamla ya da yazıyla; ekler ünlü uyumu, kaynaştırma, d/t değişimi ve
  "dört → dördü" yumuşamasıyla üretilir. 20.000 rastgele sayıda yazan ve okuyan katman birebir
  uyuşuyor. 81 söyleyiş ailesi var; 15 tanesi geliştirmeye ayrıldı ve bu ailelerden hiçbir cümle eğitimde görülmüyor.
  Alan dışı cümleler ("5 elma ile 3 armut") "bilinmiyor" etiketli. Gürültü: Türkçe karaktersiz
  yazım, büyük harf, noktalama.
- **Elle yazılmış değerlendirme seti** (`veri/degerlendirme/el_yazisi.jsonl`): 118 cümle,
  eğitimde asla kullanılmaz.
- **Ölçüt** (`dal/dil/degerlendir.py`): doğru / çekimser / yanlış. Yanlış, yani alan dışı bir
  cümleyi isteğe çevirmek ya da başka bir şey anlamak, en pahalı hata.

| veri | örnek | doğru | çekimser | yanlış |
|---|---|---|---|---|
| üretilmiş geliştirme seti (görülmemiş aileler) | 15.329 | %88,6 | %11,4 | %0,0 |
| elle yazılmış set | 118 | %89,0 | %11,0 | %0,0 |

Ölçüm kural anlayıcıda üç tehlikeli hata buldu (ilk ölçümde yanlış oranı %5,9 idi):

- ifade içindeki "sonucu" sözcüğünü önceki cevaba gönderme sanmak ("815 / 10 sonucu ne");
- arada işleç olmayan iki sayıyı tek sayı gibi birleştirmek;
- Türkçe karaktersiz yazılmış sayıları kısmen okumak ("uc yuz on alti" → 10).

Üreteçte de iki belirsizlik bulundu: yazıyla yan yana iki sayı ("on beş yüz": 10 ve 500 mü,
1500 mü?) ve zamirle karışan "onu/ona/onun" (10'un ekli hâli mi, "o" zamiri mi?).

**Dürüst not.** Elle yazılmış seti de kural anlayıcıyı da aynı kişi yazdı; %0 yanlış bu yüzden
fazla iyimser olabilir. Kural anlayıcının çekimser kaldığı 13 cümle ("şu ikisini toplasana: 45 ve
38", "peki bunun yarısı?", "önce 3 ile 4'ü topla sonra 5 ile çarp") modelin asıl sınavı.
Setin yanlılığını gidermek için kullanıcının yazdığı cümleler gerekiyor: kayıt ve etiketleme
araçları bunun için var. Üretilmiş veri (`veri/anlama/`) pakete konmadı; komutla yeniden üretilir.

## Dil modeli, aşama 3: ilk anlama modeli

Sıra değişti: sözcük bölücüden önce, harf düzeyinde küçük bir anlama modeliyle bütün hat
uçtan uca kuruldu (veri → model → eğitim → ölçüm → kendi dosya biçimimiz → Dal'a bağlama). Sözcük
bölücü, katkısı bu hatla ölçülebilsin diye sonraya kaldı.

```bash
pip install -e ".[egitim]"                                    # PyTorch (yalnızca eğitim için)
python -m dal.dil.uretec --n 80000 --cikti veri/anlama
python -m dal.dil.model.egit --dakika 30 --artirma 0.5 --birakma 0.15   # ekran kartı varsa kendiliğinden kullanır
python tools/olc_anlama.py modeller/anlama.dalm               # kurallar / model / zincir karşılaştırması
dal --anlama-modeli modeller/anlama.dalm                      # Dal'da kullan (varsayılan kapalı)
```

### Tasarım

- **Model sayı yazamaz.** Cümledeki sayılar kurallarla (20.000 örnekte hatasız doğrulanmış okuyucu)
  bulunur ve yer tutucuya çevrilir: `1000'den bir çıkar` → `§1'den §2 cikar`. Model yalnızca
  hangi sayının hangi rolde olduğunu söyler: `hesap - s1 s2`. Yapısı gereği sayı uyduramaz.
- **Kısıtlı çözme.** Her adımda yalnızca dilbilgisine uygun simgeler seçilebilir; çıktı her zaman
  şemaya uyar ve yalnızca cümlede bulunan sayılara başvurur.
- **Kendi mimarimiz.** Dikkat, kodlayıcı ve çözücü katmanları elle yazıldı (`dal/dil/model/ag.py`).
  PyTorch yalnızca motor (tensör işlemleri, otomatik türev). 1.009.201 parametre.
- **Kendi dosya biçimimiz.** `.dalm`: okunabilir JSON üstbilgi (ayar, sözlükler, eşik, eğitim
  bilgisi) ve düz float32 dizileri. PyTorch'suz okunur; Rust çalıştırıcısı bunu okuyacak.
- **Güven eşiği.** Seçilen simgelerin en düşük olasılığı modelin güvenidir. Eşik, üretilmiş
  geliştirme setinde *hiç yanlış bırakmayacak* değere ayarlanır; elle yazılmış set bu ayarda
  kullanılmaz.

### Sonuç (işlemcide, 2 çekirdek, 31 dakika eğitim; `docs/anlama_olcumu.md`)

| elle yazılmış set (118) | doğru | çekimser | yanlış |
|---|---|---|---|
| kurallar | %90,7 | %9,3 | %0 |
| öğrenilmiş model | %28,0 | %72,0 | %0 |
| kurallar → model | **%91,5** | %8,5 | **%0** |

Model güvenli ama katkısı küçük. Kuralların sustuğu 11 zor cümlede eşik olmasaydı model 4'ünü
doğru anlardı ("binden bir çıkarsan kaç kalır", "100'ü 8'e bölersen ne çıkar", "bulduğun sayıyı
2 ile çarp", "olmadı, 546 olacaktı"), 4'ünü yanlış, 3'ünde susardı. Yani hiç görmediği
söyleyişlerde bir miktar gerçek genelleme var. Ama **güveni doğruyu yanlıştan ayırmıyor**: "45'e 38
eklersen" sorusunu %95,7 güvenle çıkarma sanıyor. Eşik bu yüzden çok yüksek (%99,9) ve doğru
tahminlerin çoğunu da eliyor.

### Deneyin öğrettikleri

1. **İlk bölme adil değildi.** "üssü" ve "/" yalnızca geliştirmeye ayrılan ailelerde geçiyordu;
   model onları hiç görmemişti. Artık bir aile ancak bütün sözcükleri eğitimde de geçiyorsa
   ayrılıyor (alan dışı aileler hariç: orada görülmemiş sözcük sınavın kendisi).
2. **Etiket yumuşatma güveni bozuyordu.** En yüksek olasılık %95'te tavanlanıyordu; kaldırıldı.
3. **Asıl sınır veri çeşitliliği.** Kalıplardan üretilen veride her sözcük yalnızca 1–3 kalıpta
   geçiyor. Küçük model sözcüklerin anlamını değil, kalıpların bütün şeklini öğreniyor: "eksi"
   eğitimde yalnızca çok işlemli ifadelerde kalınca "18 eksi 7"yi çarpma sandı. Eğitim kaybı
   sıfıra inerken geliştirme doğruluğu %45–50'de kaldı. Daha çok kalıp eklemek bunu biraz iter ama
   çözmez.
4. **Veri üretecinde iki belirsizlik daha** bulundu ve düzeltildi: "onla" (10 ile / onunla) ve
   boşluksuz yazımlar ("7x8", "12artı7"). Kural anlayıcı da bundan yararlandı (%89 → %90,7).

### Bu sonucun yol haritasına etkisi

Bulgu, yol haritasındaki ön eğitim aşamasının neden gerektiğini ölçümle gösteriyor. Küçük bir model,
yalnızca kalıplardan Türkçe sözcüklerin anlamını öğrenemiyor. İki şey gerekiyor:

- **Gerçek cümleler.** Kullanıcının yazdığı ve kayıttan etiketlenen cümleler (`dal --kaydet`,
  `python -m dal.dil.etiketle`).
- **Önce Türkçe öğrenmek.** Model genel Türkçe metinle önceden eğitilirse "ekle", "eksi",
  "yarısı" gibi sözcüklerin anlamını görevden önce öğrenmiş olur. Bunun için sözcük bölücü ve
  ekran kartı gerekiyor.

Bir de güveni ayrıca iyileştirmek gerekiyor: birkaç modelin oylaması ya da ayrı bir
"bu cümle tanıdık mı" ölçüsü.

## Türkçe metin derlemi (Vikipedi)

Sözcük bölücü ve ön eğitim gerçek Türkçe metin ister. Çalışma ortamından Vikipedi'ye erişilemediği
için hat kullanıcının bilgisayarında çalışır; Windows için adım adım: `docs/KURULUM_WINDOWS.md`.

```bash
python -m dal.derlem hazirla trwiki-latest-pages-articles.xml.bz2 --cikti veri/derlem [--sha1 sha1sums.txt]
```

- **Akışla okuma.** `.bz2` açılmadan sayfa sayfa okunur; yalnızca makaleler, yönlendirmeler hariç.
- **Kendi temizleyicimiz** (`dal/derlem/viki.py`). Şablonlar, tablolar, kaynak notları, dosya,
  kategori ve dil bağlantıları atılır; bağlantıların görünen metni korunur; "Kaynakça", "Dış
  bağlantılar" gibi bölümlerden sonrası kesilir. İç içe yapılar doğrusal taramayla çıkarılır.
  Hız: çekirdek başına saniyede ~7 milyon karakter; çekirdekler arasında paylaştırılır.
- **Tekrar ayıklama.** Aynı paragraf ikinci kez yazılmaz.
- **Kaynak kaydı.** `kaynak.json`: döküm, sha1, site bilgisi, lisans (CC BY-SA 4.0), hat sürümü, sayılar.
- **Rapor.** `rapor.md`: sayılar, Türkçe harf oranı, artık işaretleme belirtisi olabilecek
  karakterler, rastgele 12 örnek paragraf. Paylaşılan bu rapordur, derlemin kendisi değil.

Hat gerçek biçimde (MediaWiki XML 0.11) hazırlanmış sahte bir dökümle sınandı, gerçek dökümle henüz
sınanmadı. İlk gerçek çalıştırmanın raporu temizleyicide düzeltme gerektirebilir.

## Kendi sözcük bölücümüz (BPE)

Hazır bir kütüphane kullanılmaz; algoritma `dal/bolucu/bpe.py` içinde baştan yazıldı.

```bash
python -m dal.bolucu egit veri/derlem --cikti modeller/bolucu      # say → eğit → ölç
python -m dal.bolucu dene modeller/bolucu/bolucu.json "Evlerimizden çıktık." --boyut 32000
```

- **Ön bölme.** Harf dizileri bir parça olur, önünde boşluk varsa başına `▁` eklenir. Rakamlar
  tek tek bölünür ve hiç birleşmez; model sayıları basamak basamak görür. Kesme işareti ayrı bir
  parçadır, böylece `Türkiye'nin` → `▁Türkiye ' nin` olur ve ek, özel addan ayrı öğrenilir.
- **Bayt yedeği.** Seyrek karakterler (başka yazı sistemleri, emoji) UTF-8 baytlarıyla yazılır.
  Bilinmeyen parça yoktur ve kodla → çöz her zaman aynı metni verir: özel boşluklar, art arda
  boşluklar, metnin içinde geçen `▁` karakterinin kendisi de buna dahil. Rastgele metinlerle
  test edilir.
- **Eğitim.** Artımlı BPE: çift sayıları ve çiftlerin hangi sözcüklerde geçtiği tutulur, en sık
  çift tembel silmeli bir yığından alınır. Doğruluğu bir testle denetlenir: sonuç, tanımın kendisi
  olan yavaş uygulamayla birebir aynı çıkmalı (`tests/test_bolucu.py`). Bu yüzden algoritma
  belirlenimlidir.
- **Tek eğitim, her boy.** Birleştirmeler sıralıdır; ilk N tanesini almak N birleştirmelik
  eğitimle aynı sonucu verir. Rapor 8k, 16k, 32k ve 48k sözlükleri tek eğitimle karşılaştırır.
- **Ölçüm** derlemin eğitime girmeyen son parçasında yapılır. Ölçülenler: sözcük başına kimlik,
  tek parça kalan sözcükler, bayt yedeği oranı, gidiş-dönüş hatası. Ayrıca elle bölünmüş 126
  sözcükle (`veri/degerlendirme/bicimbirim.tsv`) parça sınırlarının ek sınırlarıyla ne kadar
  örtüştüğüne bakılır.
- **Dosya.** `bolucu.json`: kendi biçimimiz. İçinde alfabe, sıralı birleştirmeler ve kaynak
  bilgisi (hangi derlemden, hangi sürümle) bulunur.

Sentetik veriyle yapılan denemede 1,5 milyon sözcük türüyle eğitim yaklaşık 3 GB bellek kullandı.

## Türkçe ön eğitim

Sıfırdan, rastgele ağırlıklarla başlayan bir dil modeli. Kimsenin eğitilmiş modeli kullanılmaz.
Model, kendi derlemimizde ve kendi bölücümüzle bir sonraki parçayı tahmin ederek eğitilir.
PyTorch yalnızca hesap motorudur.

```bash
python -m dal.onegitim kodla veri/derlem --bolucu modeller/bolucu/bolucu.json --boyut 16000 --cikti veri/kimlikler
python -m dal.onegitim egit --veri veri/kimlikler --bolucu modeller/bolucu/bolucu.json --cikti modeller/onegitim --boy orta
python -m dal.onegitim uret modeller/onegitim/model.dalm --bolucu modeller/bolucu/bolucu.json "Türkiye'nin başkenti"
```

- **Model** (`dal/onegitim/model.py`): yalnız çözücülü transformer. RMSNorm, RoPE, nedensel
  öz-dikkat, SwiGLU ve bağlı gömme kullanır. Hazır boylar: `minik` (test), `kucuk` (~17M),
  `orta` (~60M), `buyuk` (~110M).
- **Eğitim** (`dal/onegitim/egit.py`):
  - bf16, birikimli gradyan, ısınma sonrası kosinüs öğrenme oranı ve gradyan kırpma kullanılır.
  - **Ctrl+C** o ana kadarki durumu kaydeder; `--devam` kalınan yerden sürdürür. Durdurulup
    sürdürülen eğitim, kesintisiz eğitimle bit bit aynı ağırlıkları verir; bu bir testle
    denetlenir.
  - Doğrulama, derlemin hem bölücünün hem modelin hiç görmediği parçasında, hep aynı konumlarda
    yapılır. Sözlükten bağımsız ölçü olarak **karakter başına bit** de raporlanır.
  - Model ara ara örnek metin üretip günlüğe yazar.
- **Çıktılar**: `son.pt` (devam için), `en_iyi.pt`, sonunda `model.dalm` (kendi biçimimiz;
  ayar, bölücü ve veri bilgisi içinde), `egitim.log`, `olcum.jsonl`.
- Testler (`tests/test_onegitim.py`) şunları denetler:
  - nedensellik: gelecek, geçmişin çıktısını etkilemez;
  - RoPE'nin yalnızca göreli konuma bağlı olması;
  - kodlanan verinin geri çözülmesi;
  - `.dalm` gidiş-dönüşü;
  - durdur-sürdür eşitliği.

## Öğretme modu: konuşarak sohbet verisi

**Kayıt sürümü 2 (2 Aralık):** her tura cevabın dayandığı içerik (`icerik`) de yazılır: anlaşılan
niyet, hesap sonuçları (soru, değer, yöntem, kesinlik, iz), son hesap, kullanıcı işlemleri ve
hafızadaki olgu sayısı. Söz modeli cevabı bu içerikten ve Dal'ın kalıp cevabından (`dal_cevabi`,
bir bilgi notu olarak) kendi cümleleriyle kurmayı öğrenecek. Söz bekçisi, modelin yazdığı her
sayının bu ikisinde ya da kullanıcının cümlesinde bulunmasını isteyecek. Sürüm 1 kayıtlarında
içerik yoktur.

```bash
python -m dal.dil.ogret --klasor veri/sohbet
```

Sen yazarsın, Dal şu anki bilgisiyle cevap verir. Cevap iyiyse `Enter` (onay), değilse `d` ve
doğru cevabı yazarsın (düzeltme), `a` turu kaydetmeden geçer. Komutlar: `/yeni`, `/geri`,
`/durum`, `/cik`.

Her tur, konuşmanın önceki turlarıyla birlikte `sohbet-YYYY-AA-GG.jsonl` dosyasına yazılır. Kayıtta
Dal'ın cümleyi nasıl anladığı da bulunur. Kayıtlar yalnızca kullanıcının bilgisayarında durur.
Sohbet eğitimi bu dosyalardan yapılacak. Bu veride başka bir yapay zekânın yazdığı satır yoktur.

## Ön eğitimli model üzerine anlama

```bash
python -m dal.onegitim anlama --taban modeller/onegitim/model.dalm --bolucu modeller/bolucu/bolucu.json \
    --veri veri/anlama --cikti modeller/anlama-onegitimli.dalm          # ince ayar (veri yoksa üretilir)
python -m dal.onegitim anlama … --rastgele --cikti modeller/anlama-kontrol.dalm   # kontrol: ön eğitimsiz
python tools/olc_anlama.py modeller/anlama-onegitimli.dalm --veri veri/anlama --cikti olcum.md
python -m dal.dil --anlama-modeli modeller/anlama-onegitimli.dalm      # Dal'da kullan (tür kendiliğinden anlaşılır)
```

- **Dizi:** `<bos> cümle <ayir> niyet simgeleri <son>` biçiminde tek bir dizidir. Kayıp yalnızca
  niyet kısmında hesaplanır.
- **Sayılar:** Kurallarla bulunur ve metinde tek bir rakama indirgenir; ek korunur ("1000'den" →
  "0'den"). O parça modele çıktıdaki `s1, s2…` simgesinin aynısı olarak verilir. Model sayıyı
  hiç görmez, yalnızca hangi sayının hangi rolde olduğunu söyler.
- **Yeni simgelerin başlangıcı:** Niyet simgeleri sözlüğe eklenen yeni parçalardır ve başlangıç
  değerlerini aynı anlamdaki Türkçe sözcüğün ön eğitimde öğrenilmiş gömmesinden alır
  ("selam" ← "merhaba").
- **Güvenlik:** Eski anlayıcıyla aynıdır. Kısıtlı çözme kullanılır. Güven eşiği geliştirme
  setinde, hiç yanlış bırakmayacak şekilde ayarlanır. Sonuç şema denetiminden geçer. Elle yazılmış
  set eşik ayarında kullanılmaz.
- **Kontrol deneyi:** `--rastgele` aynı mimariyi ön eğitimsiz ağırlıklarla, kendine uygun öğrenme
  oranında eğitir. İki ölçüm karşılaştırılınca kazancın ön eğitimden mi yoksa model boyundan mı
  geldiği görülür.
- **Dosya:** Çıktı `.dalm` dosyası bölücüyü de içinde taşır, kullanmak için başka dosya gerekmez.

### Deney: ön eğitimin katkısı ve uzlaşma

```bash
python -m dal.onegitim deney --taban modeller/onegitim/model.dalm --bolucu modeller/bolucu/bolucu.json \
    --veri veri/anlama --klasor modeller/deney
```

Komut sırayla şunları yapar:

1. İki tür modeli (ön eğitimli, ön eğitimsiz) her biri iki öğrenme oranıyla eğitir.
2. Her tür için en iyi oranı **geliştirme setine** göre seçer. Elle yazılmış sete bakılmaz.
3. Seçilen ayarla iki tohum daha eğitir.
4. Her modeli ve her türün 3'lü **uzlaşmasını** ölçer. Uzlaşmada modeller aynı niyette
   birleşmezse cevap "anlamadım" olur.

Ölçüm hem elle yazılmış sette hem geliştirme setinde yapılır. Üç biçimde raporlanır: ham, eşikli ve
zincir (önce kurallar). Sonuç `deney.md` dosyasına yazılır.

Var olan modeller yeniden eğitilmez; komut kesilirse tekrar çalıştırmak yeter. Dal'da uzlaşmayı
kullanmak için modeller virgülle verilir: `python -m dal.dil --anlama-modeli a.dalm,b.dalm,c.dalm`.

### Şablon verisi sürüm 2 ve ikinci sınav seti

İlk deneyde altı modelin hepsi aynı cümlelerde aynı şekilde yanıldı. Eksik modelde değil veride
olduğu için 41 yeni şablon ailesi eklendi:

- sözle anlatılan çok adımlı işlemler ("önce … topla, sonra … ile çarp");
- sabitli ve katlı göndermeler ("bunun yarısı", "sonucun 3 katı");
- onay isteyen sorular ("… eder değil mi" → güven + soru);
- açıklama + soru;
- yeni rica biçimleri;
- sayı geçen ama hesap olmayan gündelik cümleler.

Yeni aileler ilk elle yazılmış setin hatalarına bakılarak yazıldı. Bu yüzden o setteki iyileşme
şişkin olur. Bunu önlemek için ailelerden **önce** ikinci bir set yazıldı
(`veri/degerlendirme/el_yazisi_2.jsonl`, 79 cümle). Asıl ölçüt bu settir. İki set de proje
içinde yazıldı; tamamen bağımsız bir ölçüt için kullanıcının kendi cümleleri gerekir.

Bu çalışma sırasında kurallarda iki sessiz sayı okuma hatası bulunup düzeltildi:

- "8.131.057, 15" ifadesi 8131, 57, 15 diye okunuyordu;
- "1.000,5" ifadesi 1000 ve 5 diye okunuyordu.

Yeni şablonlar kuralları da sınadı ve kuralların sessizce **yanlış** anladığı cümleler ortaya
çıktı. Kuralların sözü, emin değilse "anlamadım" demekti. Bulunan hatalar:

- "6 ile 7'yi çarpıp 8 ekle" → 6·7·8 hesaplanıyordu. "9 ile 1'in toplamını 2 ile çarp" → 9+1+2.
  Birden çok işlem fiili artık "anlamadım"dır.
- "Maç 3-1 bitti" → çıkarma sanılıyordu. Yanında içerik sözcükleri olan tire artık işlem sayılmaz.
- "43 kere 1 12 çıkıyor, doğru mu" ve "hesap yapmadan cevapla: …": sorulan işlem çıkarılamayınca
  soru sessizce düşürülüyordu. Artık "anlamadım" denir.
- "7.912.567den": kesmesiz ek kayboluyordu.
- "7 çarpı 8 57 eder değil mi" artık onay sorusu olarak anlaşılır. "… nasıl hesaplarsın, anlat"
  artık açıklama isteğidir.
- Bir eski şablon "nasılsın bugün"ü alan dışı sayıyordu. Etiket düzeltildi: bu bir selamlaşmadır.

Kalıcı test (`test_kurallar_hicbir_veride_yanlis_yapmaz`): kurallar 20.000 üretilmiş cümlenin
**tamamında** (eğitim + geliştirme) ve iki elle yazılmış sette sıfır yanlış yapmalıdır. Önceden
yalnızca geliştirme setine bakıldığı için bu hatalar görünmüyordu.

### Sözel problem bekçisi ve veri sürüm 3

Yeni veriyle uzlaşma zincirinde set 2'de tek bir yanlış kalmıştı: "4 kişiye 3 pizza nasıl
paylaştırılır" (3 model de 4 ÷ 3 dedi). Bunun için iki şey yapıldı.

- **Bekçi** (`dal.dil.anlama.sozel_problem_mi`): Modelin hesap sandığı cümlede gerçek dünya
  durumunu ele veren kapalı sözcük sınıfları varsa niyet "alan dışı"na çevrilir. Bu sınıflar:
  birimler (zaman, para, ölçü, yüzde, yaş), sayılan insanlar, kaplar, dağıtma fiilleri, maç ve
  skor, dağıtım kalıpları ("her biri", "6'şar"). Tek tek nesne adları listede yok. Desenler tam
  sözcüktür; "yüzden", "günaydın" ve "kendi başına" yakalanmaz. Üretilmiş verinin tamamında ve üç
  elle yazılmış sette **sıfır yanlış alarm** verir; bu bir testle denetlenir.
- **Veri sürüm 3:** 7 yeni sözel problem ailesi eklendi. Bunlar sınav setlerindeki kalıpları
  kullanmaz. Bazılarını bekçi yakalamaz ("misafir", "oyuncu" listede yok). Bu bilerek böyle
  bırakıldı: bekçi bir güvenlik ağıdır, kalanını model veriden öğrenmelidir.
- **Set 3** (`el_yazisi_3.jsonl`, 30 cümle) bekçiden önce yazıldı. Ama bekçinin sözcük sınıfları
  seçilirken bu set biliniyordu. Bu yüzden bekçinin set 3'teki yakalama oranı şişkindir. Set 3'ün
  güvenilir ölçtüğü şey, gerçek hesaplara yanlış alarm verilmemesidir.

### İşlem tutarlılığı bekçisi

Veri sürüm 3 ile set 3'te yeni bir yanlış görüldü: "önce 8 ile 2'yi çarp, sonra 5 çıkar"
cümlesinde 3 model de 8·2·5 dedi. Bekçinin ikinci denetimi (`islem_tutarli_mi`) modelin hesabını
cümlenin kendisinden çıkan bağımsız kanıtla çapraz denetler:

- Çok işlemli ifadede işlem kümesi, cümledeki işlem sözcüklerinin kümesine eşit olmalıdır.
- Tek işlemde işlem cümlede geçmelidir. "yarısı", "katı", "karesi" gibi tek işlem sözcükleri de
  kanıt sayılır.

"çıkan sayıya" çıkarma sayılmaz. Doğru etiketlerde **sıfır yanlış alarm** verir: 60.000 üretilmiş
cümlenin tamamında ve üç elle yazılmış sette sınandı, ayrıca testle denetlenir. Desenler bilerek
geniş tutuldu, çünkü yanlış alarm gereksiz bir "anlamadım" demektir; kaçan bir hata ise yalnızca
boşa geçen bir güvenlik ağıdır.


Sonuç (deney3, veri sürüm 3, bekçiyle): ön eğitimli uzlaşma zinciri set 2'de %89.9 doğru,
%10.1 çekimser, **%0 yanlış**; set 3'te 90.0 / 10.0 / 0; set 1'de 99.2 / 0.8 / 0; 3000 üretilmiş
cümlede 96.5 / 3.5 / 0. Bekçi hiçbir doğruyu bozmadı, yalnızca o yanlışı çekimsere çevirdi. Bu
veriyle ön eğitimin doğruluk farkı kapandı (ön eğitimsiz uzlaşma set 2'de %92.4; 79 cümlede iki
cümle, gürültü sınırında). Ön eğitimli uzlaşmanın kalan üstünlüğü ham hâlde de elle yazılmış
setlerde hiç yanlış yapmamasıdır; ön eğitimsiz uzlaşma set 1'de %4.2 yanlış yapıyor.

## Dal'a kurulum: anlama modelleri varsayılan

Deneyde seçilen ön eğitimli modeller bir kez kurulur. Sonra Dal (sohbet ve öğretme modu)
onları her açılışta kendiliğinden kullanır:

```
python -m dal.onegitim kur --klasor modeller/deney3       # → ~/.dal/anlama
python -m dal.dil                                          # kurallar, anlamazsa 3 modelin uzlaşması
python -m dal.dil --anlama-modeli yok                      # yalnızca kurallar
```

- Kurulum seçimi deneyle aynı kuralla yapar: geliştirme setinde en iyi öğrenme oranı ve onun
  tohumları. Elle yazılmış setlere bakılmaz. Deney artık seçimi `secim.json` dosyasına da yazar.
- Modeller, `deney.md` ve neyin nereden geldiğini anlatan `kurulum.json` kurulum klasörüne
  kopyalanır, böylece deney klasörü silinse de Dal çalışır. Yeniden kurulum yalnızca önceki
  kurulumun modellerini siler. Klasör `DAL_ANLAMA` ortam değişkeniyle değiştirilebilir.
- torch kurulu değilse ya da model dosyası eksikse Dal durmaz, yalnızca kurallarla açılır ve
  nedenini ilk satırda söyler.
- Kimse anlamazsa ilk dolu "anlamadım" nedeni gösterilir. Kuralların özgül nedeni ("birden çok
  işlem var…") önce gelir. Kurallar neden veremediyse bekçinin nedeni ("gerçek dünya durumu
  gibi; alanım dışında") gösterilir.

## Bilgi yoklaması: model okuduğunu biliyor mu?

```
python -m dal.onegitim yokla --model modeller/onegitim/model.dalm --bolucu modeller/bolucu/bolucu.json \
    --derlem veri/derlem --klasor modeller/yoklama
```

Sorular elle yazılmaz, derlemin kendi cümlelerinden kalıpla çıkarılır: köy → il, köy → ilçe,
ilçe → il, ülke → başkent. İki ölçü kullanılır:

- **Seçmeli:** doğru cevap ve aynı türden 9 yanlışla 10 cümle kurulur. Model en olası bulduğunu
  seçer; şans %10.
- **Üretim:** cümlenin başı verilir, modelin yazdığı devamın doğru cevapla başlayıp başlamadığına
  bakılır.

Kontrol grubu, yalnızca eğitime girmeyen parçada geçen bilgilerdir; model bunları hiç okumadı.
Görülen bilgiler ile kontrol arasındaki fark, modelin hatırladığı bilgidir. Başkentler derlemde
kaç kez geçtiğine göre gruplanır. Sonuç `yoklama.md` dosyasına, soru soru ayrıntılar ise
`yoklama.jsonl` dosyasına yazılır.

## Söz modeli: Dal cevabını kendi cümleleriyle yazar

```
python -m dal.onegitim soz --taban modeller/onegitim/model.dalm --bolucu modeller/bolucu/bolucu.json \
    --veri veri/sohbet --cikti modeller/soz/soz.dalm
python -m dal.onegitim kur --soz modeller/soz/soz.dalm      # → ~/.dal/soz; Dal ve öğretme modu kendiliğinden kullanır
python -m dal.dil --soz-modeli yok                          # kalıp cevaplar
```

Anlama modelinin tersidir: girdi önceki turlar, içerik (`12 * 7 = 84 (hesapladım, kesin) · …`),
Dal'ın kalıp cevabı (bir not olarak) ve kullanıcının cümlesidir; çıktı cevabın kendisidir. Aynı
ön eğitimli modelden başlar.

- **İçerik kanıttan, söz modelden.** Sayılar modele rakam olarak hiç verilmez. Girdideki her
  farklı sayı bir yuva simgesine dönüşür ve rakam simgeleri çözmede yasaktır. Model girdide
  olmayan bir sayıyı rakamla yazamaz; bu bir eğilim değil, yapının sonucudur. Söz bekçisi ayrıca
  yazıyla yazılmış sayıları denetler: 10'dan büyük olanlar girdide bulunmalıdır. Cevap boş
  kalırsa ya da yarıda keserse Dal kalıba düşer. Öğretme modunda kalıba düşülen her cevabın
  yanında nedeni yazar; `/durum` modelin oturumdaki payını gösterir.
- **Veri senin.** Hedef her zaman öğretme modunda onayladığın ya da yazdığın cevaptır. Cevabında
  girdide olmayan bir sayı geçen turlar öğretilemez, sayıları raporda yazılır. Ayrıca Dal'ın
  kendi kalıp cevaplarından "kopya" örnekleri karıştırılır (`--kalip-ornek`, varsayılan 2000).
  Bunlar modele içeriği cümleye aktarmayı öğretir. Senin kayıtların varsa her yığının yarısı
  onlardan gelir.
- **Ölçüm.** Konuşmaların %10'u eğitime girmez (konuşma bütün olarak ayrılır). En iyi model bu
  ayrılmış konuşmalardaki kayba göre seçilir. `soz-rapor.md`, ayrılmış turlarda senin yazdığını
  ve modelin yazdığını yan yana gösterir.
- Öğretme modu kayıt sürümü 3: `kalip` (kalıp cevap) ve `cevabi_yazan` (`model` ya da `kalip`).

## Konuşma derlemi ve çok yönlü öğrenme

```
python -m dal.derlem tartisma veri/ham/trwiki-latest-pages-meta-current.xml.bz2 --cikti veri/konusma
python -m dal.onegitim soz ... --diyalog veri/konusma        # söz eğitimine diyalog havuzu ve uygunluk
python -m dal.dil.ogret --klasor veri/sohbet                 # söz modeli kuruluysa seçmeli mod
```

**Konuşma derlemi.** Tartışma sayfaları makale dökümünde (`pages-articles`) yoktur, bunun için
`pages-meta-current` dökümü gerekir. Okunan ad alanları: Tartışma, Vikipedi tartışma ve
Vikipedi:Köy çeşmesi. Kullanıcı mesaj sayfaları kişisel yazışma olduğu için varsayılan olarak
okunmaz. Sayfalar başlıklara göre dizilere, diziler imzalara (zaman damgası) göre mesajlara
bölünür. Her mesajın yazanı, girintisi ve kime cevap verdiği kaydedilir. Kullanıcı adları
"Kişi 1, Kişi 2…" diye anonimleştirilir, IP adresleri silinir, bot mesajları ve üstü çizili
sözler atılır. Yalnızca en az iki kişinin konuştuğu diziler tutulur. Son parça ölçüm içindir.

**Bir diyalogdan çok yönlü öğrenme.** Her dizi tek bir örnek değil, birçok öğrenme sinyali verir:

- Her mesaj (ilki dışında) bir cevap örneğidir ve iki görünümden öğretilir:
  - *doğrusal:* önceki bütün mesajlar;
  - *ağaç:* yalnızca cevap verdiği mesaja giden zincir (girintiden çıkarılır).
  Model kime cevap verdiğini ayırt etmeyi öğrenir.
- **Uygunluk:** gerçek cevap iki tür karşıtla ayırt edilir: başka bir konuşmadan alınmış bir
  cevap ve aynı konuşmanın daha sonraki bir mesajı (sırası bozuk; zor karşıt). Uygunluk başı
  söz modeliyle birlikte eğitilir ve aynı `.dalm` dosyasında saklanır. Raporda, eğitimde
  görülmemiş konuşmalardaki ayırt etme oranı yazar (şans %50).
- Konu ve sayfa adı içerik satırına konur ("konu: … · sayfa: …"). Model içeriğe dayanarak
  konuşmayı öğrenir, Dal'da da içerik satırı aynı yerde durur.
- Cevabında bağlamda olmayan bir sayı geçen mesajlar cevap olarak öğretilmez, ama bağlamda kalır.

**Seçmeli öğretme modu.** Söz modeli kuruluysa Dal en çok 3 aday cevap yazar (açgözlü ve
örneklenmiş), bekçiden geçenler uygunluğa göre sıralanır. Seçim tuşları: `1`/`2`/`3`
(`Enter` = ilki), `k` kalıp, `d` kendin yaz, `a` geç. Altında `bildiklerim:` satırı Dal'ın o an
bildiklerini gösterir. Seçilmeyen adaylar kayda girer (`adaylar`), söz eğitimi bunlardan
"seçilen, reddedilenden yüksek puan almalı" çiftleri kurar. Böylece uygunluk başı senin
beğenine göre ayarlanır. Yazdığın cevapta ilk harf büyütülür ve sona nokta konur; ham hâli
`ideal_ham` alanında kalır. Kayıt sürümü 4.

## Açıklama planı ve yapıcı olumsuz cevap

Dal her cevapta destan yazmaz, gereken yerde açıklar. Kararı model vermez; `dal/dil/aciklama.py`
açık kurallarla verir ve nedenini kaydeder:

- **kısa:** bilinen, tek adımlı sonuç.
- **orta:** çok adımlı ifade, yuvarlanmış kesirli sonuç, yaklaşık sonuç, tanımsız ya da sınır
  dışı sonuç, az sınanmış yöntem, yanlış iddianın denetimi, düzeltme ya da güven sorusu.
- **ayrıntılı:** açıklama istendiğinde ("nasıl", "anlat", "ayrıntılı") ya da bir önceki cevap
  anlaşılmadığında ("nasıl yani", "anlamadım").
- Kullanıcının sözü önce gelir: "kısaca" ya da "ayrıntılı". Kalıcı tercih ("bundan sonra hep
  kısa yaz") oturum boyunca geçerlidir.

Planın adımları doğrulanmış olgulardır: ara adımlar, kullanılan yöntem ve **tersinden denetim**.
Tersinden denetim sonucu bağımsız olarak geri hesaplar (1.692 ÷ 36 = 47). Plan içeriğe
(`aciklama`) ve söz modelinin girdisine girer ("uzunluk orta · adımlar: … · öneri: …"). Kalıp
cevap da aynı adımları "Ayrıntı: …" satırıyla yazar; söz modeli bu satırları kendi cümleleriyle
anlatmayı öğrenir.

**Yapıcı olumsuz cevap:** Dal bir şeyi yapamadığında neden yapamadığını söyler ve gerçekten
yapabileceği bir sonraki adımı önerir. Örnekler: "İstersen: bu sayılarla hangi işlemi yapmamı
istediğini söylersen hesaplarım, örneğin “40 artı 12 kaç?”" ya da "paydayı sıfırdan farklı bir
sayı yaparsan hesaplarım". Yapamayacağı bir şeyi önermek de uydurmadır. Bu yüzden önerilerdeki
her örnek cümlenin Dal tarafından gerçekten anlaşıldığı testle denetlenir.

## Çıktı bütçesi: hiçbir cevap destana dönüşmez

Bütün cevaplar, söz modelinin yazdıkları da dahil, ekrana çıkmadan önce `dal/dil/ozet.py`
katmanından geçer. Bu katman, öngörülmemiş taşmalara karşı genel bir güvenlik ağıdır. Uzun
ifadeler için yapıyı anlatan özel özetler (örneğin "157 tane 5, 1 tane 55") ayrıca vardır. Katman
üç adımda çalışır:

1. **Satır içi tekrar:** aynı parçanın art arda tekrarı kısaltılır ("ha ha … (40 kez)").
2. **Benzer satırlar:** yalnızca sayıları farklı olan art arda satırlar birleşir (ilk satır,
   "… (N benzer satır) …", son satır).
3. **Bütçe:** satır ve karakter sınırı aşılırsa metin kesilir ve kalanın ne kadar olduğu söylenir.

Sıkıştırma hiçbir sayıyı değiştirmez ve bilgi eklemez; yalnızca bir kısmı atlar ve atladığını
söyler. Tam metin saklanır, "tamamını göster" denince gösterilir. Testler iki şeyi denetler: rastgele
uzun ve tuhaf girdilerde her cevap bütçe içinde kalır; olağan cümlelerde hiçbir cevap kısaltılmaz.

## Dünyalar: alandan bağımsız doğrulayıcı

Aritmetik, Dal için yalnızca dünyalardan biri. `dal/dunya.py` bir **dünyayı** kodla tanımlar.
Her dünya dört şeyden oluşur:

- **işlemler:** her biri bir fonksiyon. Girdi sayısı serbesttir. Tanımlı olduğu yer, dalların
  sınır dilinde yazılır (`"b != 0"`).
- **eşitlik ölçütü:** aritmetikte göreli hata, uydurma bir dünyada birebir eşitlik.
- **örnek üretici:** icat makinesi deneme sorularını bununla üretir.
- **iddia deseni:** bu dünyada bir sonucun metinde nasıl yazıldığı. Söz bekçisi cevaptaki
  iddiaları bununla bulur.

`kur(dunya)` dünyayı çözüm hattına bağlar. Tanım sınırları birer sınır dalı olur, doğrulayıcı da
hatta takılır. Böylece her dünya, aritmetikle aynı makineden geçer: hafıza, kalıp, yöntem, icat,
kanıt ve dalların yaşam döngüsü. Testler bunu dört dünyada denetler:

- **aritmetik:** dünya olarak kurulduğunda eski doğrulayıcıyla birebir aynı cevapları verir.
- **yedili saat:** 7 saatlik kadranda toplama ve bölme, ayrıca tek girdili bir işlem. Sınır dışı
  soru hesaplanmadan "tanımsız" cevabını alır.
- **sözcük dünyası:** sayı olmayan değerlerle çalışır.
- **yedilik dünya:** icat makinesi 7 tabanında elde kuralını kendisi bulur. Bulduğu program
  denemelerle güven kazanır, sonra hesap kapalıyken bile hiç görmediği büyük sayıları doğru toplar.

Simülasyondaki mini dünyalar bu arayüzle takılacak.

## Söz modelinin Dal'a bağlanması

Eğitim bitince ölçüm örneklerinin en az %90'ı bekçiden geçerse model Dal'a kendiliğinden kurulur
(`~/.dal/soz/soz.dalm`). Bu oran, söz modeli aşamasının "bitti" ölçütüdür. Ölçüt sağlanmazsa kurulu
model değişmez; raporun "Kurulum" bölümü ne olduğunu yazar. `--kurma` ile kendiliğinden kurulum
kapatılır, `python -m dal.onegitim kur --soz <yol>` ile elle kurulur.

Kurulu model varsa `python -m dal.dil` ve öğretme modu cevapları onunla yazar; bekçiden geçmeyen
cevabın yerine kalıp gelir. Arkada eğitim sürerken sohbeti `--soz-cihaz cpu` ile aç: ekran kartı
belleği eğitimle paylaşılmasın.

## Simülasyon deneyi 1: öğrenmeyi öğrenme

`python -m dal.simulasyon` dokuz mini dünyayı (standart, eldesiz, basamak basamak en büyük/en
küçük kurallar; farklı tabanlar) rastgele sıralarla gezer. Her dünyada Dal "+" ve "*" işlemlerini
yalnızca tek basamaklı olgulardan ve doğrulayıcının cevaplarından, programı kendisi icat ederek
öğrenir. Deney iki koşulu karşılaştırır: dünyaların ortak bir kütüphaneyi paylaştığı koşul ve her
dünyanın sıfırdan başladığı kontrol koşulu. Ölçütler sonuçlar görülmeden yazıldı; sonuçlar
`experiments/sonuclar_simulasyon1.md` dosyasında (ilk koşu: `sonuclar_simulasyon1-ilk.md`).

**Dal dallarını görür ama iradesiyle değiştiremez.** İcat araması (düşünen katman) depoyu yalnızca
salt okunur görünümle (`dal/core/gorunum.py`) okur. Aramaya, kütüphanedeki parçalardan yeni
örneklerde hedefe en yakın davrananlarla başlar. Dalları yalnızca öğrenen katman yazar, yalnızca
doğrulanmış programlar için; bulunan program aynı turda dal olur ve sıradaki işleme açılır.

## Kod dünyası (başladı): eylemlerin anlamını deneyerek bulmak

`dal/kod/` içinde Dal programlama dillerini ezberle değil, deneyerek öğrenir. Bir dilin eylemleri
(yazdır, döndür, ata, eğer, döngü, toplama, karşılaştırma…) Dal'a isimsiz kutular (E1, E2, …)
olarak verilir. Dal her kutuyu, anlamını önceden bulduğu kutularla birlikte küçük bir programa
koyar, kum havuzunda (ayrı süreç, süre sınırı, geçici klasör) çalıştırır ve gözler. Sonra
kendine sorar: "Bu kutu şu kavram olsaydı ne görürdüm?" Bütün denemelerle tutan tek kavram,
kutunun anlamıdır. Hiçbir kavrama uymayan kutu zorla eşlenmez, "yeni" diye kaydedilir.

Python'da 13 eylemin hepsi 65 denemede doğru bulunuyor. Testler, şablonların yazılışı anlamsız
adlarla değiştirildiğinde de sonucun değişmediğini denetler: Dal yazılışa değil davranışa bakıyor.

## Bilgi soruları: ezberden değil, kaynaktan

"Türkiye'nin başkenti neresi?", "Ahlat nerede?", "Marie Curie kimdir?", "fotosentez nedir?" gibi
sorular Vikipedi derleminde aranır. Cevabın gövdesi her zaman derlemden aynen alınmış bir cümledir,
yanında da kaynağı yazılır: "Ankara. Vikipedi'ye göre: “Türkiye'nin başkenti Ankara'dır.” (Vikipedi,
Türkiye maddesi)". Aynı adla birden çok yer ya da kişi varsa Dal birini seçip tahmin etmez,
hepsini söyler. Kaynaklar çelişirse çelişkiyi gösterir. Bulamazsa "bilmiyorum" der.

    python -m dal.bilgi dizin --derlem D:\dal\veri\derlem      # yerel arama dizini (bir kez)
    python -m dal.bilgi sina --derlem D:\dal\veri\derlem       # otomatik sınav

Dizin kullanıcının bilgisayarında kalır (SQLite FTS5; konumu `DAL_BILGI` ile değiştirilebilir).
Sınavın soruları derlemin kendi cümlelerinden çıkarılır; uydurma adlarla sorulan sorularda doğru
cevap "bilmiyorum"dur. Aşamanın bitti ölçütü: cevap verilenlerde ≥ %95 doğruluk, kaynaksız cevap
yok, uydurma adların hepsinde "bilmiyorum".

## Kod dünyası: örnekten görev çözme ve açıklama

`python -m dal.kod` önce Python'un eylemlerinin anlamını keşfeder, sonra `dal/kod/gorev.py`
içindeki görevleri çözer; `python -m dal.kod faktoriyel` bir görevin ayrıntılı açıklamasını da
yazar. Görevler açıklamayla değil örnekle verilir. Dal aday programları önce kendi bilgisiyle
(çekirdek kavramlarla) dener, bulduğunu gerçek Python'da kum havuzunda doğrular.

Açıklama süslü bir metin değil, yapılanların kaydıdır: program; satır satır ne yaptığı; yöntemi
ve gerekçesi (ör. "başlangıç değeri 1, çünkü n = 0 örneğinde döngü hiç dönmüyor"); kullandığı
yapı taşları ve anlamları; daha basit çözümlerin hangi örnekte yanıldığı; nasıl doğrulandığı;
görevin söylemediği girdilerdeki davranışı ve denemedikleri. Örnekler tek bir programı
belirlemiyorsa (zayıf örnekler) Dal tahmin etmez: ayırt eden girdiyi ve iki sonucu gösterip sorar.
Bulamazsa kaç aday denediğini, en yakın adayın nerede yanıldığını ve sonraki adımı söyler.

Çekirdek dilden bağımsızdır: Python'a özgü alışkanlıklar (x[-1], True - 2) çekirdekte yoktur. Bir
dil bir kavramı genişletebilir (Python'da `[1, 2] * 2` listeyi tekrarlar); keşif bunu, kavramın
tanımlı olduğu yerlerde bakarak ayırır.

## Yerel arayüz

    python -m dal.arayuz

Dal tarayıcıda normal bir sohbet ekranı olarak açılır, ama hiçbir şey bilgisayardan çıkmaz:
sunucu yalnızca `127.0.0.1` adresini dinler (aynı ağdaki başka cihazlar bile bağlanamaz), sayfa
dışarıdan hiçbir şey yüklemez (internet kapalıyken de çalışır), başka sitelerin tarayıcı
üzerinden Dal'a istek göndermesi `Host`/`Origin` denetimi ve oturum anahtarıyla engellenir.
Yazı boyutu ve açık/koyu tema ekrandan ayarlanır. Terminal sohbeti de çalışmaya devam eder.

Soldaki panelde yeni konuşma, arama ve son konuşmalar vardır; panel kapatılıp açılabilir.
Konuşmalar yalnızca bu bilgisayarda, `~/.dal/konusmalar` klasöründe her biri bir JSON dosyası
olarak tutulur (klasör `--konusmalar` ile değişir, `--gecici` ile hiç yazılmaz). Panelden silinen
konuşmanın dosyası da silinir. Konuşma listesi ve içerikleri de oturum anahtarı olmadan okunamaz.

Ürünün adı **Arboris**; `dal` sistemin içindeki bilgi birimlerinin ve paketin adı olarak kalır.
Ad tek yerde tutulur: `src/dal/__init__.py` içindeki `URUN_ADI`.

## Sohbette kod

Sohbette kod istenince Arboris programı cümleden değil örneklerden kurar (`dal.kod.istek`):

    python'da şunu yaz: (3, 4) -> 7; (10, 5) -> 15; (0, 2) -> 2

Programı bulur, gerçek Python'da (kum havuzunda) doğrular ve nasıl bulduğunu açıklar. Bulamazsa
en yakın adayı ve nerede yanıldığını söyler. Örnek verilmezse programı cümleden kurmayı dener (v82.77);
bilmediği bir sözcük varsa uydurmaz, hangisi olduğunu söyler. Kullanıcıdan girdi okuyan, menülü tam bir
program hâlâ yapamadığı şeydir.

## Kod derlemi (kod modeli için)

Arboris'in "şunu yap" diyince kod yazabilmesi için kendi kod modeli sıfırdan eğitilecek. Derlem
yalnızca insan yazımı, açık lisanslı Python'dan kurulur:

    python -m pip install -e ".[kod]"
    python -m dal.kodderlem hepsi --ham D:\dal\veri\kod\ham --cikti D:\dal\veri\kod --gb 5

Kaynaklar: bu bilgisayardaki Python'un standart kütüphanesi (PSF lisansı) ve BigCode'un The Stack
(dedup) veri setinin Python bölümü (2022 ortasına kadar toplanmış, ChatGPT öncesi). The Stack kapılıdır:
Hugging Face hesabıyla kullanım koşullarını kabul etmek ve "Read" türünde bir jeton gerekir.

Süzgeç: otomatik üretilmiş dosyalar, veri dosyası gibi davrananlar, Python 2 kodu ve birebir tekrarlar
atılır; gizli bilgi (özel anahtar, erişim anahtarı, parola) içeren dosyalar hiç alınmaz; e-posta ve IP
adresleri yer tutucuyla değiştirilir. Her dosyanın deposu, yolu ve lisansı kayıtta tutulur. Yaklaşık
%0,5'i `dogrulama.jsonl` olarak ayrılır ve eğitimde kullanılmaz. Ayrıntılı sayımlar `kod-derlem-rapor.md`.

## P1: Python atlası (Arboris Python'u kendisi öğrenir)

    python -m dal.kod atlas [--yeniden] [--derlem D:\dal\veri\kod]
    python -m dal.kod acikla dosya.py

Hiçbir yapının ne yaptığı elle yazılmaz. Arboris dile hangi hazır fonksiyonların ve metin, liste,
sözlük, küme, demet, sayı metotlarının olduğunu sorar, her birini kum havuzunda örnek değerlerle
yoklar ve gözlemlerinden çıkarır: hangi türleri kabul ettiği, ne döndürdüğü, hangi hatayı verdiği,
girdisini yerinde değiştirip değiştirmediği, türü ve uzunluğu koruyup korumadığı, iki kez
uygulanınca ne olduğu, hangi yapıyla her örnekte aynı sonucu verdiği. Atlas `~/.dal/atlas.json`
olarak saklanır (kurulumu birkaç saniye).

Sohbette: "split ne yapar", "list.sort nedir", ya da kodu ``` içinde verip "açıkla". Kod satır satır,
atlastaki gözlemlerle açıklanır; tanınmayan yapı için tahmin yapılmaz. Hata verebilecek yerler
gösterilir: `sorted(x)[1]` → `IndexError`, `x = x.sort()` → x `None` olur, `len(5)` → `TypeError`.

Ölçüm: `dal.kod.acikla_sinavi` (30 fonksiyon, yalnızca ölçüm için; eğitimde kullanılmaz). Ölçüt:
kapsama ≥ %95, risk yakalama ≥ %90. Asıl ölçü gerçek kod: `--derlem` ile derlemdeki çağrıların ne
kadarının atlasça bilindiği, en sık kullanılan modüller ve bilinmeyen adlar raporlanır; atlasın
sıradaki öğrenme alanını derlem belirler.

Kod derlemine kendi seçtiğin projeleri de katabilirsin (`--klasor`, birden çok kez). Lisansı izin
veren (MIT, Apache, BSD, PSF, ISC…) projeler 3 kat ağırlıkla girer; GPL ailesi ve lisans dosyası
olmayanlar girmez. `--kendi-kodum`: lisans dosyası olmayan kod senindir, girer.

## Koruma

- Arboris her açılışta hafıza günlüğünün yedeğini alır (`hafiza.jsonl.yedek1..3`).
- Günlükte başka bir programın yazdığı satırlar silinmez; `hafiza.jsonl.karantina.jsonl` dosyasına
  ayrılır ve Arboris bunu söyler. Okunamayan (gerçekten bozuk) satır ise gizlenmez, hata verir.
- `python -m dal.denetim`: testler, hafızanın okunabildiği (kopya üzerinde), `~/.dal` içindeki yabancı
  dosyalar ve deney betiklerinin hafızaya yazıp yazmadığı. Sıradaki işler:
  `YOL_HARITASI.md`.

## P3: Arboris'in kendi kod modeli

    python -m dal.kodmodel bolucu   --derlem D:\dal\veri\kod --cikti D:\dal\modeller\kod\bolucu.json
    python -m dal.kodmodel kodla    --derlem D:\dal\veri\kod --bolucu D:\dal\modeller\kod\bolucu.json --cikti D:\dal\veri\kod\kimlikler
    python -m dal.kodmodel egit     --veri D:\dal\veri\kod\kimlikler --bolucu ...\bolucu.json --cikti D:\dal\modeller\kod
    python -m dal.kodmodel sinav    --model D:\dal\modeller\kod\en_iyi.pt --bolucu ...\bolucu.json
    python -m dal.kodmodel kirlilik --derlem D:\dal\veri\kod

Kod bölücüsü kayıpsızdır ve girintiyi tek parça olarak öğrenir. Sınav 109 görevdir (`dal.kodmodel.gorevler`,
yalnızca ölçüm için): görünür örnekler modele gösterilir, gizli testler yalnızca puanlamada kullanılır.
"Doğrulamalı" puan Arboris'in çalışma biçimidir: model birkaç aday yazar, görünür örneklerle seçilir,
seçilen gizli testlerle puanlanır. Modelin yazdığı kod çalıştırılmadan önce güvenlik denetiminden geçer.

## G1: fizik, ölçümlerden yasa keşfi

    python -m dal.deney fizik [--cikti deney-ciktilari]

Bir simülasyon dünyası cisimleri iter, düşürür, sallar, çarpıştırır ve yalnızca ölçümleri verir. Arboris
formül bilmeden `+ − · / √ x²` ile en basit ilişkiyi arar ve bulduğu her ilişkiyi hiç görmediği yeni
ölçümlerle sınar. Arama yöntemi geliştirilirken kullanılmamış senaryolar "kör sınav" olarak ayrıca
raporlanır. Aynı yasa yeniden bulunursa yeni kayıt açılmaz. Çıktılar yalnızca `--cikti` klasörüne yazılır.

## Sistem haritası

Kısa giriş: [docs/REHBER.md](docs/REHBER.md). Ayrıntısı
[SISTEM_HARITASI.md](SISTEM_HARITASI.md) belgesinde: sistemin nasıl çalıştığı, bir mesajın yolculuğu, hafıza, öğrenme, modeller,
komutlar ve "yeni bir şey eklemek istersen nereye dokunursun" tarifleri. Her `.py` dosyasının en
üstündeki açıklamada da o dosyanın neyi kullandığı ve kimlerin onu kullandığı yazar; bu bölümler koddan
çıkarılır ve `python -m dal.harita` ile güncellenir.

## Arboris döngüsü (otomasyon)

    python -m dal.dongu plan p3          # işleri kuyruğa ekle (aynı iş iki kez eklenmez)
    python -m dal.dongu basla            # döngüyü başlat; pencere açık kaldıkça çalışır
    python -m dal.dongu durum            # rapor (~/.dal/dongu/rapor.md)
    python -m dal.dongu dur              # durdur (eğitimler son kayıttan sürer)
    python -m dal.dongu baslangica-ekle  # Windows açılınca kendiliğinden başlasın

Aynı anda en çok bir ekran kartı ve bir işlemci işi çalışır. Hata veren iş kaldığı yerden yeniden
denenir (en çok 3 kez); bilgisayar kapanırsa döngü açılınca yarıda kalan iş sürer; bitmiş iş tekrar
çalışmaz. `p3` planı: alıntı yuvalı söz modeli eğitimi, kod bölücüsü ve kodlama (işlemcide, aynı
anda), ekran kartına sığan ayarın denenmesi (`python -m dal.kodmodel ayar`), kod modeli eğitimi,
sınav ve denetim.

## Alıntı yuvaları ve kısa kod açıklaması

Söz modeli (sürüm 2) ters tırnaklı parçaları ve kod bloklarını kilitli yuvalarla taşır: onları
yalnızca kopyalayabilir, değiştiremez; bekçi kod bloklarının ve hata adlarının atlanmadığını
denetler. Böylece kod cevaplarını da kendi cümleleriyle yazabilir. Sürüm 1 söz modeli eskisi gibi
çalışır (kod cevaplarına karışmaz).

Kod açıklaması artık önce kısa: kodu örnek girdilerle gerçekten çalıştırıp ne yaptığını söyler
(güvenlik denetiminden geçmeyen kod çalıştırılmaz), riskleri öne alır, herkesin bildiği yapıları
anlatmaz. "ayrıntılı açıkla" satır satır anlatır.

## Kısayollar (çift tıkla)

`kisayollar/` klasöründe: Arboris'i aç, döngüyü başlat / durum / durdur, denetim, **güncelle**
(İndirilenler'deki en yeni `dal-proje-vNN.M.zip`'i açar, kurar, yerelde git'e kaydeder, denetler),
**haftalık yayın** (haftanın paketlerini GitHub'a gönderir ve etiketler), fizik deneyi
ve masaüstüne kısayol ekleme. Ayrıntı: `kisayollar/BENIOKU.txt`.
