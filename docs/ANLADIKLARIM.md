# Arboris: anladıklarım (TR)

*İngilizcesi, düzeltmeler bitince eklenecek · English version will be added after review.*

Bu belge, Arboris'in **koddan okunarak** çıkarılmış özetidir. İşaretli yerler düzeltildikçe belgeye işlenir.

- **Kaynak:** `dal-proje-v82.51.zip` (2026-12-16). GitHub'daki depo bu tarihte `v82.38`'de.
- **Sınama ortamı:** Linux, Python 3.13, ekran kartı yok, torch/pyarrow/Rust modülleri kurulu değil.

**İşaretler**

| İşaret | Anlamı |
|---|---|
| ✓ | Kodda gördüm ya da burada çalıştırıp sınadım |
| ? | Çıkarım yaptım; onay gerekiyor |
| ⚠ | Kod ile belge çelişiyor, bir şey yarım görünüyor ya da dikkat çeken bir bulgu var |

Belgenin sonunda bütün ⚠ ve ? maddeleri tek listede toplu (bölüm 18 ve 19). Yalnızca oraya bakmak da
yeter.

---

## 1. Kimlik ve değişmez kurallar (TR)

✓ **Kimlik** (`YOL_HARITASI.md`, `SURUM_1.md`): *Arboris, gizli mühendislik ve araştırma işlerinin
kanıtlı, yerel asistanı.* Kodu test ederek yazar, hesabı kanıtlar, deney verisinden ilişki keşfeder,
hiçbir şeyi dışarı göndermez, kullanıcısıyla çalıştıkça onun alanını öğrenir. En kritik parça
**"derdimi anlasın"**.

✓ **Adlar:** ürünün adı **Arboris**. Paketin adı ve bilgi biriminin adı **dal**. Kodda `Dal` sınıfı
Arboris'in kendisi (`dil/sohbet.py`).

✓ **Değişmez kurallar:**

1. Arboris'in **bilgisine** başka bir yapay zekânın ürettiği içerik girmez. Kod (mekanizma) yazmak
   serbest, ama betiğe elle yazılmış bir fonksiyon, formül ya da cümle **keşif sayılmaz**.
2. **Sayaç şişirmek yasak.** Her deney iki soruya dürüst cevap verir: dalların içeriğini kim üretti?
   Hiçbir şey öğrenilmese de sayı artar mı?
3. Kullanıcı verisi yereldir. Tek istisna, kullanıcının bilerek açtığı "İnternetli sohbet" penceresi.
4. Kısıtlama değil şeffaflık: yasak yerine uyarı; kullanıcıya karşı değil, kullanıcı için.

✓ **Ölçüm dürüstlüğü:** bir yöntem kendi ürettiği veriyle sınanmaz. Sınav verisi eğitimde ve aramada
görülmez. Başarısızlıklar da raporlanır. "%100" görülürse önce ölçüden şüphelenilir. "Bilmiyorum" geçerli
bir sonuçtur.

✓ **Diğer süreç kuralları:**
- K0 puanı projenin asıl ölçüsü: kod tarafında puanı düşüren değişiklik kabul edilmez.
- Yeni `.md` belgeleri iki dilli yazılır (TR üstte, `---`, ENG altta; başlıkta `(TR)`/`(ENG)`).
- Ürün sürümü (`0.1.0`) yalnızca `SURUM_1.md`'deki bir ara hedefin bütün koşulları **ölçülünce** artar.
- `vNN.x` paket numarası sürüm değildir: hafta.paket sırasıdır.
- Hiçbir şey silinmez; gerekirse taşınır ve söylenir.

---

## 2. Büyük resim (TR)

✓ Yaklaşık 36.000 satır Python (`src/dal`, 30'a yakın alt paket), 87 test dosyası, Rust çalışma alanı
(`rust/`), Windows kısayolları (`kisayollar/`), hazır paket betiği (`paket/arboris.py`), GitHub Actions
derlemesi (`.github/workflows/paketler.yml`).

✓ Çekirdek **yalnızca Python'un standart kütüphanesiyle** çalışır (`dependencies = []`). PyTorch yalnızca
eğitim için (`[egitim]`), `huggingface_hub`/`pyarrow` kod derlemi için, `pypdf` PDF belgeleri için.

```
 sen ─► arayuz/ (tarayıcı, 127.0.0.1)   dil/__main__ (terminal)
            │
            ▼
        dil/sohbet.py — Dal sınıfı: anla → işle → cevap yaz
            │
   ┌────────┼──────────┬───────────┬──────────┬───────────┐
pipeline/  bilgi/     kod/       donanim/   onegitim/   tampon/ (geçici, arayüzden)
(hesap)   (kaynaklı) (Python)   (keşif)    (modeller)
   │
math/  invent/  learn/  dunya.py
   │
core/ — dal, sınır, kanıt, yaşam döngüsü, depo, birikim, kollar
```

---

## 3. Çekirdek: `core/` (TR)

### 3.1 Dal (`core/branch.py`) ✓

Tek bilgi birimi: **bilgi + sınırlar + istisnalar + kanıt + durum + kaynak + sürüm**.

- **Bölge** (`region`): konu yolu, ör. `aritmetik`, `sozluk/tr-en`, bir cihaz adı.
- **Tür:** `olgu` (5+8=13), `kalip` (x+0=x), `soyutlama` (olgulardan çıkarılmış kalıp), `kural`,
  `sinir`, `birlestirme_kurali`.
- **Köken:** `tohum`, `hesaplandi`, `kesfedildi`, `soyutlandi`, `birlesim`, `aktarildi`, `paket`,
  `kullanici`. "Nasıl buldun?" ve haritadaki "deneyerek buldu, söylenerek değil" açıklaması buradan gelir.
- **Kimlik içerikten türetilir** (`core/ids.py`): aynı bilgi iki kez gelirse aynı dal olur. Sayaç
  şişmesine karşı yapısal koruma budur.
- Sınırlar ve istisnalar bağlamda denenir (`is_open`); tutmayan sınır dalı o bağlamda kapatır.
- Bilinmeyen alanlar `extra` içinde korunur (ileri uyumluluk).

### 3.2 Kanıt ve yaşam döngüsü (`core/evidence.py`, `core/lifecycle.py`) ✓

- Kanıt: kaç deneme, kaç doğru, kaç yanlış. Güven, **Wilson alt sınırı** ile hesaplanır.
- Durumlar:
  - `aday` → `etkin`: en az 3 kullanım, alt sınır ≥ 0,40.
  - `etkin` → `kararli`: en az 16 kullanım, ≥ 0,80, okunabilir bilgi gövdesi olmalı.
  - `kararli` → `etkin`: < 0,70. Histerezis sayesinde dal iki durum arasında gidip gelmez.
  - **yasak:** en az 2 yanlış ve yanlış > doğru. Silinmez, kullanılmaz.
  - `soyutlandi` / `arsiv`: kanıtla değil, açık işlemle girilen durumlar.
- Çözümde yalnızca `etkin` ve `kararli` dallar kullanılır.

### 3.3 Depo (`core/store.py`) ✓

- `~/.dal/hafiza.jsonl`: **yalnızca sona eklenen** günlük. Satır türleri: `put`, `ev` (kanıt), `tier`
  (sıcak/soğuk), `del`.
- Yarım yazılmış son satır açılışta atılır. Sıkıştırma atomik dosya değişimiyle yapılır. Biçim sürümü
  için geçiş adımları var.
- Açılışta yedek (`.yedek1..3`). Başka programın yazdığı satırlar silinmez, **karantinaya** ayrılır.
- "Unutmama": dallar silinmez, soğuk katmana iner. Gerçek silme yalnızca açık istekle yapılır ve silinen
  kimlik kara listede kalır.
- Tek yazıcı varsayılır. Dizinler: bölge öneki, olgu anahtarı (O(1)), komşu dizini (birleştirme için).
- **Kural:** bu dosyaya yalnızca `BranchStore` yazar.

### 3.4 Salt okunur görünüm (`core/gorunum.py`) ✓

Düşünen katman dallara bakar ama değiştiremez; yalnızca öğrenen katman, kanıtla yazar.

### 3.5 Birikim (`core/birikim.py`) ✓

Bütün alanlar için **ortak parça kütüphanesi**. Alan bir işi kendi doğrulayıcısıyla çözünce çözümü
`soyutlama` dalı (köken `kesfedildi`) olarak yazılır.

- Yeni işte arama önce parçalardan başlar: `P(x)`, `P(Q(x))`, `P(x) ∘ y`, `P(x) ∘ Q(x)`.
- Parçalar imzaya (girdi türleri → çıktı türü) ve geçmiş başarıya göre sıralanır.
- Parça yalnızca **nereden aranacağını** değiştirir; parçayla kurulan çözüm yine alanın doğrulayıcısından
  geçer.
- Kural: yeni alan kendi parça kütüphanesini kurmaz, birikimi kullanır. Parça düğümü her alanda
  `("parca", ad, …)`. Denetim komutu: `python -m dal.kod birikim`.

### 3.6 Kollar (`core/kollar.py`) ✓

**Tek akıl, aynı anda birçok iş.** Kolların kendi hafızası yoktur; hepsi aynı dalları, birikimi ve kanıtı
kullanır.

- **Hâller:**
  - **düşünüyor** (`dusun`): işlemci. Aynı anda düşünen kol sayısı çekirdeklerin yarısı (en az 1,
    en çok 6).
  - **bekliyor** (`bekle`): kum havuzu, internet, tampon. Kaynak harcamaz.
  - **uyuyor** (`olay_bekle`): yalnızca işine yarayan olay gelince uyanır.
- **Kilitlenme yok:** canlı kolların hepsi uyuyorsa hepsi "uyandıracak yok" ile vazgeçer.
- **Beyin:** işler dilimlere bölünür (dilim başına en çok 1.000 aday).
  - Akıllı beyin puanı: değer × başarı ihtimali / maliyet. Bekleme süresi puana eklenir (yaşlanma).
  - Her kararın nedeni kaydedilir.
  - İmza başına başarı tahmini dal olarak saklanır.
- **Tek kapı:** hafızaya `yaz` ile sırayla yazılır.

⚠ Bugün kolları **yalnızca kod alanı** (`kod/kollu.py`, `python -m dal.kod kollar`) kullanıyor. Sohbet
akışı, donanım keşfi ve diğer alanlar kolları henüz kullanmıyor. (Projenin sahibi biliyor; bu not
yalnızca durum tespiti.)

---

## 4. Bir mesajın yolculuğu: `Dal.soyle()` (TR)

✓ Koddaki gerçek sıra (`dil/sohbet.py`). `SISTEM_HARITASI.md` daha kısa bir sıra anlatıyor; bu sıra onu
tamamlıyor.

1. **Program düzeltmesi:** bir önceki cevapta program yazıldıysa "yanlış, [1,2,3,4] -> 2.5" ona gider
   (bir tur geçerli).
2. **Kullanıcı hakkında** (`kullanici.py`): "benim adım …", "adım ne".
3. **Konuşma hafızası** (`dil/konusma.py`): "az önce ne sordum".
4. **Örnekle öğretme** (`kod/ogretim.py`): "hesap makinesi şu demek: …", "bana hesap makinesi yap".
5. **Önceki sonuca gönderme:** "ilk sonucu 2 ile çarp"; tekli işlem: "karesini al".
6. **Çok adımlı hesap** (`dil/zincir.py`): "47'yi 36 ile çarp, sonra 12 ekle". Adım varsa `_zincir`,
   yoksa `_soyle_ic`.
7. `_soyle_ic` içinde sırayla:
   1. "tamamını göster";
   2. dil tahmini (TR/EN);
   3. **yetenek sorusu** ("… çözebilir misin"): tampon değil, Arboris'in kendi kaydı cevaplar;
   4. konulu ayrıntı ("python kısmını aç");
   5. **uzun istek** → "anladıklarım" listesi (`dil/istek_analizi.py`), onay ya da düzeltme beklenir;
   6. belgeden öğrenilmiş formül;
   7. İngilizce ise `_soyle_en`;
   8. kod içeren mesaj → kod açıklama;
   9. uzunluk tercihi / "daha detaylı açıkla";
   10. **anlayıcılar** sırayla: önce `KuralAnlayici` (`dil/anlama.py`), kuruluysa öğrenilmiş modeller.
       Sonuç bir **niyet**: `Hesap`, `Iddia`, `Duzeltme`, `Acikla`, `BilgiSor`, `KodIste`, `KodAcikla`,
       `Icat`, `Unut`, `Anlamadim`…;
   11. anlaşılmadıysa: kod isteği mi (`kod/istek.py`) → **eklerden roller** (`dil/roller.py`) →
       bilgi sorusu mu (`bilgi/soru.py`);
   12. `_isle(niyet)`: niyete göre dallanır;
   13. **açıklama planı** (`dil/aciklama.py`) → **çıktı bütçesi** (`dil/ozet.py`, tam metin "tamamını
       göster" için saklanır);
   14. söz modeli kuruluysa cevabı yeniden yazar, **bekçi** denetler. Bilgi cevapları söz modeline
       **verilmez** (kaynaklı alıntı değişmesin);
   15. model ile anlaşılan hesaplar "(Şöyle anladım: …)" ile başlar: yanlış anlama görünür olsun.
8. Tur konuşma kaydına yazılır.

✓ **Tampon bu akışın içinde değil, dışında:** `arayuz/sunucu.py` çekirdeğin cevabına bakar. Çekirdek
anlamadıysa:

1. Önce tampondan öğrenilmiş **anlama kurallarıyla** Arboris'in kendisi anlayabiliyor mu diye bakılır.
2. Anlayamıyorsa tampon çeviri ya da sohbet yapar.

Terminal (`python -m dal.dil`) tamponu kullanmaz (bkz. ⚠ 18.2).

---

## 5. Hesap ve akıl yürütme (TR)

### 5.1 Yedi adımlı çözüm hattı (`pipeline/pipeline.py`) ✓

Adımlar: yönlendirme → sınır → hafıza → kalıp/kural → birleştirme → okuyarak doğrulama → korumalı
çalıştırma.

- Soru, cevabı bulan **ilk ucuz adımda** çıkar. Her adım ize yazılır ("nasıl buldun"un dayanağı).
- `allow_compute=False` ("hesap yapmadan cevapla") iken 6 ve 7 kapalı: tahmin yok, "bilmiyorum".
- `pipeline/learner.py` sonucu ve kanıtı yazar.
- İlk açılışta tohum dallar ve tek basamaklı tablolar doğrulayıcıyla hesaplanıp yazılır
  (`_ilk_kurulum`).

### 5.2 Matematik (`math/`) ✓

- Doğrulayıcı (`verifier.py`), tohumlar (`seeds.py`), ifade ayrıştırıcı.
- **Basamak yöntemi** (`digits.py`): büyük sayıları rakam tablolarına indirerek toplama ve çarpma.
- Ayrıştırma planları (`plans.py`): yöntem keşfinin arama uzayı.

### 5.3 İcat ve öğrenme (`invent/`, `learn/`, `pipeline/discovery.py`) ✓

- **İcat:** hazır plan yok. Genel liste işlemlerinden program arar, çözülenlerden parça çıkarır, kalanları
  yeniden dener.
- **Öğrenme:**
  - koşul keşfi (kural ne zaman tutar);
  - soyutlama (olgulardan formül);
  - aktarım (bir bölgedeki yöntemi benzer bölgeye taşımak);
  - Popper tarzı yöntem keşfi (üret → dene → ele).
- Rust'ta (`dal-invent`) Python ile birebir aynı sonucu veren hızlı sürüm var.

### 5.4 Dünya (`dunya.py`) ✓

Alandan bağımsız doğrulayıcı arayüzü. Aritmetik yalnızca bir dünya. Hat, icat ve bekçi hiçbir alana bağlı
olmamalı. Simülasyon deneyleri (`simulasyon/`) farklı sayı tabanlı mini dünyalarda "öğrenmeyi öğrenme"yi
ölçer.

---

## 6. Dil katmanı: `dil/` (TR)

✓ Anlama bugün **büyük ölçüde kurallara** dayanıyor (`KuralAnlayici`). Yardımcılar:

- **roller:** eklerden rol çıkarmak: "şunu bir de ikiyle çarp";
- **zincir:** çok adımlı hesap;
- **konuşma hafızası:** pencere yok, konuşmanın tamamında arar;
- **istek analizi:** uzun istek → amaç / istenenler / koşullar / emin olunmayanlar. Onay ya da
  düzeltme alınır, teslim raporu madde madde verilir. Düzeltmeler `~/.dal/anlama/istekler.jsonl`
  dosyasına yazılır;
- **ayrıntı:** "daha detaylı açıkla" aynı metni tekrarlamaz;
- **İngilizce:** kurallarla. Bilmediğini Türkçe söyler ve bunu belirtir.

✓ **Anlama sınavı** (`dil/anlama_sinavi.py`): kullanıcının gerçek mesajları, kendi işaretleri. A1'in
ölçüsü. Kural sistemi ile model `dil/anlama_karsilastir.py` ile kıyaslanır.

✓ **Öğrenilmiş anlayıcılar:**
- Harf düzeyinde küçük model: `dil/model/`, `.dalm` biçimi, PyTorch gerektirmeden okunur.
- Ön eğitimli modelin üstünde anlama: `onegitim/anlama.py`.
- `dil/anlayicilar.py` kurulu modelleri bulur.

✓ **Söz modeli** (`onegitim/soz.py`, 1.181 satır): cevabı kalıp yerine kendi cümleleriyle yazar.
- **Bekçi** dayanakla tutmayan ya da bozuk cümleyi reddeder; cevap kalıba düşer.
- Alıntı yuvaları var.
- Bilgi ve kod cevaplarına dokunmaz.

✓ **Öğretme modu** (`dil/ogret.py`): konuşarak sohbet verisi toplanır. `D:\dal\veri\sohbet` buraya ait;
dokunulmaz.

---

## 7. Tampon (geçici istisna): `tampon/` (TR)

✓ Kurulum ve çalışma:
- Ollama + `qwen3:4b-instruct-2507-q4_K_M` (Apache 2.0).
- Yalnızca 127.0.0.1, varsayılan **işlemcide** (`num_gpu: 0`).
- Kapalı gelir; `14-Tampon-Kur.cmd` ile kurulur.

✓ İki işi var:
1. **Çeviri:** anlaşılmayan mesajı çekirdeğin kalıbına çevirir. Cevabı çekirdek verir.
2. **Sohbet:** `kisilik.txt` ile gündelik konuşma.

Bir de yan görevi var: İnternetli pencerede İngilizce arama sözcükleri önerir. Onaylanan eşleşme
`sozluk/tr-en`'e dal olarak girer.

✓ Sınırlar:
- Bilgi vermez; uydurma sayı, yetenek iddiası, sahte kaynak reddedilir.
- Yazamaz.
- `yazan: "tampon"` etiketi taşır; `egitime_uygun` onu eğitim verisinden dışarıda bırakır.
- Tek tıkla kapanır.

✓ **Anlama kuralları** (`tampon/kurallar.py`):
- Cümle ezberlenmez; farkın kuralları öğrenilir: **dolgu**, **ek**, **eş**.
- Çekirdeğin tamponla aynı cevabı vermesini sağlayan **en küçük** kural kümesi tutulur.
- 3 farklı cümlede tutan kural doğrulanmış sayılır; "yanlış" denince hata yazılır.
- Kurallar ayrı dosyada (`tampon_kurallari.json`), haritada ayrı görünür, silinebilir, A1'de kullanılmaz.

✓ **Çıkış şartı:** kendi model A1 (%85) ve B2 (%80) eşiklerini geçince paket silinir. 1.0'da tampon yok.

---

## 8. Kod: `kod/` (TR)

- ✓ **Kod dünyası (ilk biçim):** eylemler Dal'a isimsiz kutular (E1, E2…) olarak görünür. Dal anlamlarını
  **deneyerek** bulur (`kesif.py`); hiçbir yerde "E4 toplamadır" yazmaz.
- ✓ **Python atlası** (`atlas.py`): Python'un yapıları `dir` ile bulunur, örnek değerlerle yoklanır.
  - Kabul ettiği türler, dönüş, hatalar ve yerinde değiştirme gözlenir.
  - Özellikler çıkarılır (tür korur mu, kendisinin tersi mi…).
  - Hiçbir davranış elle yazılmaz.
- ✓ **Yapı taşları** (`taslar.py`): atlastaki **güvenli** yapılar (`sorted`, `sum`, `str.upper`…)
  birikime taş olarak girer. Büyüyen ya da yan etkili yapılar (`pow`, `range`, `zfill`…) kafada
  çalıştırmaya girmez.
- ✓ **Çözücü** (`cozucu.py`):
  1. kafada arar (en basitten koşula, döngüye);
  2. kum havuzunda gerçek Python'la doğrular;
  3. görevin söylemediği uç durumları (boş liste, 0, eksi) dener ve **yalnızca davranışı** bildirir;
  4. açıklama yapılanların kaydıdır.
- ✓ **Kum havuzu** (`kum_havuzu.py`): ayrı süreç, `-I`, geçici klasör, süre sınırı (Linux'ta bellek ve
  işlemci sınırı da var).
  - ? Ağ ve dosya erişimi işletim sistemi düzeyinde kapalı değil. Güvenlik, katalogda ağ/dosya eylemi
    olmamasına dayanıyor. Bilinçli bir karar gibi görünüyor, onay istiyorum.
- ✓ **Örnekle öğretme** (`ogretim.py`): program adıyla öğretilir, istenir, genişletilir. Eski davranış
  bozulmazsa yeni program eskisinin yerine geçer, eskisi arşivlenir.
- ✓ **Düzeltme:** "yanlış, … -> …" ile programın o girdide ne verdiğine bakılır, yeniden kurulur.
- ✓ **Kod açıklama** (`acikla.py`): atlastaki gözlemlerle satır satır açıklar. Bilinmeyene "bilmiyorum"
  der. P1 sınavı `acikla_sinavi.py`.
- ✓ **K0** (`k0.py`): örneksiz 30 Türkçe cümle, gizli testler (her soruda 3), üç grup.
  - **Burada ölçtüm** (`python -m dal.kod k0 --ders`): **tek 15/15, birleşik 10/10, beklenmeyen 0/5,
    toplam 25/30.** README ile tutuyor.
  - Başarısız 5 soru: "5'ten büyükleri süz", "ilk üç eleman", "her sayıyı iki ile çarp", "çift sayıları
    say", "kelimelerin ilk harflerini birleştir". Sayı argümanı, süzme ve eşleme gerekiyor.
- ✓ **Rust** (`rust/dal-kod`): kafada çalıştırma Rust'ta, Python ile birebir uyumlu, isteğe bağlı
  (`15-Rust-Kur.cmd`).
  - ⚠ `dal-expr` (sınır ifade dili) yarım: 14/445 uyum vektörü.

---

## 9. Bilgi: `bilgi/` (TR)

- ✓ Bilgi soruları ezberden değil, **Vikipedi dizininden** (SQLite FTS5) kaynak gösterilerek cevaplanır.
- ✓ **Belgeler:** kullanıcının bıraktığı PDF, Word ve metin dosyaları yerel kütüphaneye girer.
- ✓ **Belgeden öğrenme** (`ogren.py`): metinden formül ve sabit çıkarılır, **kitabın kendi örnekleriyle**
  sınanır. Kullanıcı yanlış okunan formülü "Düzenle" ile düzeltir; düzeltme kitaptaki örneklerle yeniden
  sınanır. "Kitaptan okunan hâline dön" geri alır.
- ✓ Bilgi sınavı (`sinav.py`): derlemin kendi cümlelerinden otomatik sorular.

---

## 10. İnternetli sohbet: `internet/` (TR)

- ✓ Ana pencere çevrimdışı; internet yalnızca ayrıca açılan pencerede.
- ✓ İzinli siteler: `tr.wikipedia.org`, `en.wikipedia.org`, `docs.python.org`, artı kullanıcının o mesajda
  yazdığı adres. Her bağlantı kaydedilir ve gösterilir.
- ✓ **Kopyalamak yok:**
  - Python belgesindeki `>>>` örnekleri kum havuzunda `doctest` ile çalıştırılır, yalnızca tutan öğrenilir
    (`internet_ogrenilenler.json`).
  - Vikipedi özeti sınanamaz: öğrenilmez, yalnızca kaynağıyla aktarılır.
- ✓ **Sade cümleyle kavram** (`kavram.py`): "en büyüğü bulmayı öğren" → Türkçe Python belgesinde açıklama
  aranır. Bulunamazsa tampon İngilizce arama sözcüğü önerir; kullanıcı onaylarsa `sozluk/tr-en`'e yazılır.
- ✓ `tests/test_internet.py` ana pencereden internete çıkan kod yolu olmadığını denetler.

---

## 11. Donanım keşfi: `donanim/` (TR)

✓ Amaç: Dal'ın **bilmediği bir cihazı** deneyerek, kanıtla, içine girmeden çözmesi.

- **Kanal** (`kanal.py`): tek soyutlama. Okunabilir/yazılabilir adlandırılmış yer; anlamı akla söylenmez.
- **Taklit cihaz** (`taklit.py`): gizli kablolama (ikili / oranlı / ters / sabit tuzak). Doğru cevap
  bilindiği için doğruluk ölçülebilir.
- **Basit keşif** (`kesif.py`): yaz → gözle → her denemede tutarsa etki. Denemeden sonra cihaz eski
  hâline döndürülür.
- **Çoklu şema** (`sema.py`): her sensör için birçok hipotez. En çok ayrıştıran test seçilir, tutmayanlar
  elenir. Sonuç "belirsiz" ya da "açıklayamadım" olabilir; uydurmaz.
- **Dal olarak saklama** (`dal.py`): her etki bir dal (köken `kesfedildi`). Cihazın **kimlik kartı** da dal
  olur.
- **Birikim** (`olcum.py`): benzer cihazda önbilgi yalnızca **hangi testin** yapılacağını seçer. README'deki
  ölçüm: aynı model 8→3 test, benzer model 9→4; geri alınamaz değişiklik 1→0.
- **Gerçek cihaz** (`gercek.py`, `tasiyici.py`):
  - Taşıyıcı fişin dilidir; bugün ADB ve bir taklit taşıyıcı var. Kodda "telefon"/"Samsung" geçmez.
  - İki ayar: erişim seviyesi (sınırlı/orta/tam) ve yazma modu (salt-okur/dikkatli/serbest).
    Varsayılan salt-okur.
  - Güvenlik: ilk yazmadan önce bütün değerler yedeklenir. Her denemeden sonra sürülen kanal ve
    onun değiştirdiği öbür kanallar asıl değerlerine konur, okunarak doğrulanır (v82.59). Çökme
    sonrası geri yükleme önerilir. "Can damarı" kanallarına hiç yazılmaz. Her yazma dökümde durur.
- **Arayüz:** "Donanım" paneli, "Gerçek cihaz" sekmesi, "Birikimi ölç".
- **Kısayollar:** `16-Donanim-Kesfi.cmd`, `17-ADB-Kontrol.cmd`; anlatım `DONANIM-GERCEK-CIHAZ.txt`.
- **Sıradaki adım (README):** ESP32 köprü kartı ve keşfedilen etkiye dil bağlama ("ışığı aç").
- ~~? Gerçek bir telefonla henüz denendi mi bilmiyorum.~~ **Cevap (2026-12-17):** S7 ile denendi; telefon
  panelde görünüyor, "Bağlan" takılıyordu. Sebep kanal başına ayrı adb çağrısıydı (yüzlerce ayar);
  v82.56'da düzeltildi (değerler tablo başına tek çağrıyla). Gerçek telefonda düzeltmeden sonra henüz
  denenmedi. Not: root gerekmiyor; ilk denemede kablo, sürücü ve "Geliştirici seçenekleri" adımları gerekti.

### 11a. Akif'in anlatımı: amaç ve yöntem (2026-12-17) (TR)

Akif'in anlattığı (bir önceki sohbetteki yapay zekâya özetletti; amacı ve bugünkü durumu birlikte
anlatır). Kodda olmayan kısımlar **hata değil, henüz eklenmemiş adımlardır**.

- **Temel düşünce:** her cihaz sinyalle çalışır. Arboris'in cihazı tanıması gerekmez; ona ulaşan bir kanal
  yeter. Kanal varsa sinyal gönderilir, etkisi gözlenir, neyin neyi yaptığı bulunur. Bilinmeyen cihaz
  çözülmemiş bir bulmacadır. Etki dolaylı da olabilir (ısınma, akım, başka bir değerin kıpırdaması).
- **Yöntem:** kanalları tanı → cihaza dokunmadan önce akılda olası şemaları kur → en çok şey öğreten testi
  seç → küçük, geri alınabilir deneme → ele, kanıtla, yalnızca kanıtlananı kaydet → kimlik kartıyla birikim
  → kullanıcı için güvenlik (erişim seviyesi + yazma modu, salt-okur varsayılan) → **dile bağlama**.
- **Neden önemli:** bugün bir cihazı yönetmek için birinin sürücüsünü yazmış olması gerekir. Arboris cihazı
  kendisi, kanıtla, az denemeyle, güvenle ve yerel olarak tanır. Kullanıcı kod yazmadan cihazı konuşarak
  yönetir. Aynı yöntemin farklı, kablolu ve kablosuz cihazlarda çalışması, bunun tek bir cihaza özel bir
  numara olmadığını gösterir.

**Bugünkü kodla aradaki fark (eklenmemiş adımlar), kodu okuyarak:**

| Amaç | Bugün kodda | Eksik adım |
|---|---|---|
| Sabit duran sensör (ör. %57'de pil) tanınır | ✓ v82.58: "sabit" = hep aynı değeri okur. Öncesinde "en alt değeri okur" sayılıyordu; ortada duran sensör "açıklayamadım" çıkardı | — |
| Dolaylı izler (ısı, akım) gözlem sayılır | ✓ v82.58: gürültüden ayrılan etki boş denemeli kanıtla bulunur; gürültüye gömülü olan "belirsiz" kalır | Yavaş etki: zaman/bekleme |
| Gerçek sensörün ölçeği farklı olabilir | ✓ v82.58: ölçekli, eşikli, artıyor/azalıyor, biçimi belirsiz (`tolerans.py`) | — |
| Bir ayar başka bir ayarı etkileyebilir | ✓ v82.59: yazılır ve okunur kanallar da gözlenir; kanaldan kanala etki aynı boş denemeli kanıttan geçer | — |
| Denemeden sonra eski değer geri konur | ✓ v82.59: baştan hiçbir şey kapatılmaz; her denemeden sonra asıl değere dönülür ve okunarak doğrulanır | Değeri okunamayan (yalnız yazılır) kanalın asıl değeri bilinemez; en alt değer dinlenme sayılır |
| Her yeni cihaz daha az denemeyle çözülür | Yalnızca benzer kart varsa (kanal benzerliği ≥ 0,5) | Benzemeyen cihazda da genel birikim |
| "Işığı aç" → ilgili etkiye sinyal | ✓ v82.60 düğmeyle: denenip çalıştığı görülen her kanal kumandada düğme ya da kaydırma çubuğu olur | Aynı işi konuşarak yapmak (dile bağlama) |

Sonuç (v82.59): ilişki modeli gerçek cihaza uygun, kanallar birbirini etkileyebiliyor ve cihaz bulunduğu hâlde
bırakılıyor. Gerçek cihazda ilk deneme yapıldı (v82.59, dikkatli mod), ayrıntısı henüz incelenmedi. Zaman/bekleme eklenmeden yavaş etkiler (ısınma, pil) görünmez.
Dikkat: etkisi geç görünen bir sensöre bugün "sabit" denebilir.

---

## 12. Modeller, derlemler, döngü (TR)

✓ Bütün modeller sıfırdan, evde eğitilir; başkasının modeli kullanılmaz (tampon hariç).

| Parça | Kod | Not |
|---|---|---|
| Türkçe derlem | `derlem/` | Vikipedi dökümü, tartışma sayfaları (konuşma), Vikikaynak romanları |
| İngilizce derlem | `derlem/ingilizce.py` | Vikipedi 20220301.en + Gutenberg; ChatGPT öncesi, insan yazımı, ~45 GB ham |
| Bölücü | `bolucu/` | Kendi bayt yedekli BPE'miz; hazır kütüphane yok. A5'te iki dilli 32k |
| Ön eğitim | `onegitim/model.py`, `egit.py` | Elle yazılmış GPT tarzı model; PyTorch yalnızca motor. `ayar` karta sığan en hızlı ayarı bulur |
| Anlama | `onegitim/anlama.py` | Ön eğitimli modelin üstünde cümle → niyet |
| Söz | `onegitim/soz.py` | Bölüm 6 |
| Bilgi yoklaması | `onegitim/yokla.py` | Model okuduğunu biliyor mu |
| Kod derlemi | `kodderlem/` | The Stack (dedup) Python; yalnızca açık lisanslı; 2,69 milyar jeton |
| Kod modeli (P3) | `kodmodel/` | Kendi kod bölücüsü; sınav **109 görev**, gizli testli, kum havuzunda (C3) |

✓ **Döngü** (`dongu/`):
- `kuyruk.json` iş kuyruğu: aynı anda en çok 1 ekran kartı işi ve 1 işlemci işi; bağımlılıklar var.
- Hata verirse en çok 3 kez yeniden denenir; `--devam` ile kaldığı yerden sürer.
- Durma işareti, ilerleme dosyası, uyku engeli var.
- Planlar: `plan a5` (~125M, 2,5 milyar kimlik, evde 1–3 gün), `plan b1` (350M, 7 milyar kimlik,
  haftalar; 30 dakikada bir kayıt), `plan p3`, `plan ingilizce`.
- Windows'a girişte kendiliğinden başlar. İlerleme arayüzde "Arka plan" panelinde.

? A5 ve B1 eğitimleri şu an çalışıyor mu, nerede kaldı: bilmiyorum (bkz. 19).

---

## 13. Arayüz: `arayuz/` (TR)

- ✓ `python -m dal.arayuz`: yerel sunucu (`sunucu.py`) + tek sayfa (`sayfa.html`). Oturum anahtarıyla;
  dışarıdan gelen istek reddedilir.
- ✓ Uç noktalar: sohbet, konuşmalar, dallar, dal-akış (canlı panel), dal düzenle/sil, ayar, tampon,
  depolama, arka plan, katkı, kullanıcı, bileşenler, topluluk, anlama sınavı, belge, donanım.
- ✓ Arayüz dili TR/EN, ilk açılışta sorulur (G3 ✓).
- ✓ **Dal haritası:** bildiği her şey bağlarıyla görünür, silinebilir (E2 ✓). Kalabalık gruplar sağ sütunda
  aranabilir listede açılır.
- ✓ **Canlı panel:** yalnızca o an gerçekten oluşan dallar akar; hafızadan verilen cevap yeni dal sayılmaz.

---

## 14. Paylaşım, kullanıcı, ek parçalar (TR)

- ✓ **Katkı** (`katki.py`):
  - Kullanıcı neyi paylaşacağını tek tek seçer; konuşmalar ve belgeler pakete girmez.
  - Paket düz JSON metnidir (`.txt`), CC0 lisanslıdır, "insan yazımı" beyanı taşır.
  - Gelen katkı "katkı" bölgesinde durur ve yeniden sınanmadan güvenilmez. İçeriği hiç çalıştırılmaz.
- ✓ **Topluluk modelleri** (`topluluk.py`): içe alırken uyarı gösterilir; cevaplarda "topluluk modeli"
  etiketi olur. Yalnızca `.dalm` kabul edilir; `.pt`/`.pkl` kod çalıştırabildiği için alınmaz. Resmî
  eğitime girmez.
- ✓ **Ek bileşenler** (`bilesenler.py`): tampon (~3,5 GB) ve eğitim (PyTorch, ~3 GB). Yalnızca "Kur"a
  basınca, nereye bağlanılacağı ve boyutu gösterildikten sonra kurulur.
- ✓ **Kullanıcı bilgisi** (`kullanici.py`): `~/.dal/kullanici.json`. Yalnızca açıkça söylenenden öğrenir,
  tahmin yürütmez. Hiçbir yere gitmez. Ayarlar'dan silinir ve kapatılır.
- ✓ **Ayarlar** (`ayarlar.py`): depolama yerleri:
  - `veri`: ham veri, ~100 GB, HDD yeter;
  - `hizli`: kodlanmış eğitim verisi, ~20 GB, SSD önerilir;
  - `modeller`: eğitilen modeller.
  - Varsayılan: Windows'ta `D:\dal\…` varsa o.

---

## 15. Paket ve yayın (TR)

- ✓ `paket/arboris.py` → PyInstaller ile tek dosya. Derlemeyi GitHub Actions yapar
  (`.github/workflows/paketler.yml`). Paket yayından önce açılıp sayfa istenerek sınanır.
  - Kum havuzu paketin kendisini `--dal-kum-havuzu` ile çağırır.
  - Çekirdek ~15 MB, Python gerektirmez.
- ✓ **Haftalık akış:**
  - `6-Guncelle.cmd` İndirilenler'deki en yeni `dal-proje-vNN.zip`'i açar, kurar, yerelde git'e kaydeder,
    denetler.
  - `10-Haftalik-Yayin.cmd` haftanın paketlerini GitHub'a gönderir ve `v82` gibi etiketler (önce geçmişi
    ve gizli bilgileri denetler).
- ✓ macOS derlemesi GitHub'ın kapasite sorunu yüzünden zaman zaman başlamıyor ("Re-run failed jobs").

---

## 16. Durum ve ölçümler (TR)

✓ **Burada çalıştırdıklarım (2026-12-16, v82.51):**

| Komut | Sonuç |
|---|---|
| `python -m pytest` | **549 geçti, 1 kaldı, 12 atlandı.** Kalan test benim ortamımdan (bkz. ⚠ 18.4); düzeltince 7/7 geçti |
| `python -m dal.denetim` | **Geçti** (550 test geçti, 12 atlandı; hafıza, yabancı dosya, deney betikleri, bağlantı açıklamaları ✓) |
| `python -m dal.kod k0 --ders` | **25/30** (tek 15/15, birleşik 10/10, beklenmeyen 0/5) |

Atlanan 12 test torch, pyarrow ve Rust modülü gerektiriyor; burada kurulu değiller.

✓ **SURUM_1 özeti:** sürüm 0.1. ✓ olanlar: D1 (hesap), E2 (dal haritası), E4 (katkı), G3 (arayüz dili),
G6 (denetim). Gerisi ◐ ya da ○. Sıradaki ara hedef **0.2**: derlemler, iki dilli bölücü, 100+ işaretli
anlama mesajı, A3 ve A4 ölçülmüş.

---

## 18. ⚠ Çelişkiler ve bulgular (TR)

Hiçbirini düzeltmedim; karar senin.

1. **Ölçüm dosyası yok, ama ✓ var.** `SURUM_1.md` kural 1: "Ölçülmeyen koşul tamamlanmış sayılmaz. Sonuç
   `docs/olcumler/`'e tarihiyle yazılır." `docs/olcumler/` içinde yalnızca `BENIOKU.md` var; D1, E2, E4,
   G3, G6 ✓ işaretli ama hiçbirinin ölçüm dosyası yok.
2. **Tampon dışında ikinci bir model yolu.** Kural: "Tampon dışında hiçbir yerde başka bir model
   kullanılmaz." Ama `dil/llm.py` + `python -m dal.dil --model qwen2.5:7b` terminalde Ollama modelini
   anlayıcı olarak ekleyebiliyor. Bu yol yalnızca niyet çıkarıyor, sayıyı denetliyor ve "şöyle anladım"
   gösteriyor; tampondan eski bir kalıntı gibi görünüyor. Kalmalı mı, tampona mı bağlanmalı, kaldırılmalı
   mı?
3. **numpy bağımlılığı yazılı değil.** `deney/fizik.py` (G1/D4) ve `tests/test_deney_fizik.py` numpy
   istiyor, ama `pyproject.toml`'da numpy hiçbir grupta yok. Temiz kurulumda test toplanırken hata veriyor.
   Hazır paket fizik deneyini çalıştıramıyor olabilir (?).
4. **Ortama bağlı test.** `test_dongu.py::test_durma_isareti_isin_kaydedip_cikmasini_bekler`, `dal` paketi
   kurulu değilse (yalnızca pytest'in `pythonpath` ayarıyla çalışılıyorsa) kalıyor: alt süreç `dal`'ı
   bulamıyor. `pip install -e .` yapılmış makinede sorun yok. Küçük bir kırılganlık.
5. **Sayı tutarsızlığı.** `kodmodel/gorevler.py` açıklaması "100 görev" diyor, gerçek sayı 109
   (`SURUM_1` ve `YOL_HARITASI` 109 diyor).
6. **Kısayol adı.** `kisayollar/BENIOKU.txt` "Eski 10-GitHuba-Gonder.cmd de aynı işi yapar" diyor; dosya
   v82.51'de yok (GitHub'daki v82.38'de var).
7. **Kollar tek alanda** (bölüm 3.6).
8. **Rust `dal-expr` yarım** (14/445).
9. **GitHub geride.** Depo v82.38, en güncel paket v82.51.
11. **Ekran kartı planlardan küçük.** Kart RTX 3050 Ti (dizüstü, 4 GB). Kodda `b350` boyu için "8 GB kartta
    bellek tasarrufuyla" yazıyor (`onegitim/model.py`); `SURUM_1` G2 de 8 GB varsayıyor. Kaba hesap (AdamW,
    fp32 ağırlık + gradyan + iki moment ≈ parametre başına 16 bayt):
    - **A5, ~125M:** yalnızca durum ~2 GB. Bellek tasarrufu (`--bellek`) ve küçük yığınla 4 GB'a büyük
      ihtimalle sığar; `python -m dal.onegitim ayar` bunu ölçer.
    - **B1, ~340M:** yalnızca durum ~5,4 GB; yığın ne kadar küçülse de 4 GB'a **sığmaz**. `ayar` her denemede
      "bellek yetmedi" der. Seçenekler: kiralık kart (YOL_HARITASI zaten 1 milyar için öneriyor), optimizer
      durumunu işlemci belleğine almak ya da 8 bitlik optimizer (kod değişikliği gerekir), ya da daha küçük
      bir B1 (SURUM_1 eşiği 350M; eşik düşürülemez).
    - Dizüstünde haftalarca süren eğitim ısınma ve güç ayarlarına da takılabilir (?).
    - **Akif'in notu (2026-12-16):** B1'in amacı bitmek değil, arka planda sürüp ilerlemek (yarılamak).
      Bu bulgu süreyle ilgili değil bellekle ilgili: koddaki hâliyle B1 4 GB kartta hiç ilerleyemez.
      Arka plan panelinde B1'in ilerlediği görüldüyse bu hesap yanlıştır (?).
    - **Düzeltme (2026-12-16):** B1 Akif'in bilgisayarında **%0,4** ilerlemiş; yani "hiç başlamaz" hesabım
      yanlıştı. ? Olası açıklama: Windows'taki NVIDIA sürücüsü kart belleği yetmeyince sistem belleğine
      taşar (sysmem fallback); eğitim çalışır ama çok yavaşlar. Ya da eğitim işlemcide yürüyordur.
      Günlükteki cihaz satırı ve kimlik/sn hızı bunu gösterir.
    - **Kullanım ile eğitim ayrı:** B1'i proje (Akif) eğitir; kullanıcılar eğitilmiş modeli indirir. Kimse
      haftalarca beklemez. 4 GB sınırı eğitimi yavaşlatır, kullanımı (G2: cevap süresi) ayrıca ölçülmeli.
12. **Arka plan bilgisayarı çok zorluyor** (Akif, 2026-12-16). Koda baktım (`dongu/kuyruk.py`,
    `dongu/ilerleme.py`, `onegitim/egit.py`): iş süreçlerinin önceliği düşürülmüyor (Windows'ta "normalin
    altı / boşta" yok), torch'un iş parçacığı sayısı sınırlanmıyor, "bilgisayar kullanılırken yavaşla ya da
    bekle" diye bir kip yok. Aynı anda 1 ekran kartı işi + 1 işlemci işi çalışabiliyor. Uyku engeli de açık.
    4 GB kartta bellek sistem belleğine taşıyorsa (bkz. 11) bellek de zorlanıyor olabilir (?).

---

## 18a. Kod taraması (2026-12-16, v82.51) (TR)

Yöntem: `ruff`, `mypy` (projenin kendi sıkı ayarıyla), README'deki örneklerle ve uç durumlarla sohbeti
çalıştırmak (boş, geçici hafızayla), riskli yerleri okumak.

**Düzeltildi (2026-12-16, Akif'in isteğiyle; geliştirme dalında, v82.51'in üstünde):**
1, 2, 3, 4 ve 6; ayrıca ⚠ 18.3 (numpy `dev` ve `egitim` gruplarına eklendi), 18.4 (test alt sürece `src`'yi
veriyor), 18.5 (açıklama 109 görev). Her düzeltmenin testi var. Sonrası: denetim geçti (553 test), `mypy`
temiz, K0 25/30 (düşmedi). Açık kalanlar: 5 (yönlendirme) ve 7 (ruff, bilerek).

**Gerçek hatalar (çalıştırarak gördüm):**

1. **Birleşik istekte bilinmeyen adım sessizce atlanıyor.** Yalnızca "sırala" öğretilmişken "listeyi sırala
   sonra ters çevir" (ya da "… ve tekrarları kaldır") denince Arboris yalnızca `sorted(x)`'i verir; "ters
   çevir"i bilmediğini söylemez. Neden: `kod/ogretim.py` `cevapla` → `birlestir` 2'den az ad bulunca `None`
   döner, sonra `adlari_bul` tek ad bulur ve `yaz(p)` o programı tam cevapmış gibi verir. "Yapamadığında
   söyler" (C4) ilkesine aykırı.
2. **Mastarla öğretilen kavram cümlede tanınmıyor.** "sıralamak şu demek: …" öğrenilir, ama sonra "listeyi
   sırala" → "anlayamadım". "ters çevirmek" de aynı. Neden: `_adlar_konumlu`'daki önek kuralı
   (`k[:max(3, len(k) - 2)]`): "siralamak" → "siralam", "sirala" bununla başlamıyor. Türkçede bir işi
   öğretirken mastar (-mak/-mek) en doğal biçim.
3. **Açıklamada yanlış bilgi.** `dil/aciklama.py:155-157`: iki tam sayıdan ondalıklı sonuç çıkan her işlemde
   "gösterilen değer yuvarlandı; kesir olarak a/b" yazılıyor. `7 ÷ 2 = 3,5` yuvarlanmadığı hâlde
   "yuvarlandı" deniyor; `2 ^ -1 = 0,5` için "kesir olarak 2/-1" deniyor, bu yanlış (2/-1 = -2). İşlemin
   bölme olup olmadığına ve gösterimin gerçekten yuvarlanıp yuvarlanmadığına bakılmıyor.
4. **Kendisi hakkında eski bilgi.** "kod yazabiliyor musun" → "cümleden program yazmayı henüz bilmiyorum"
   (`dil/ayrinti.py:116`, `dil/sohbet.py:966`). Oysa öğretilmiş kavramlarla cümleden yazıyor (K0 25/30).

**Küçük ya da kullanım sorunları:**

5. Kavram öğretilmemişken "listeyi sırala" yalnızca genel "anlayamadım" alır. "Bu kavramı henüz öğrenmedim;
   şöyle öğretebilirsin" yolu yalnızca cümlede "öğren" fiili varsa açılıyor (`kavram_istegi`).
6. `mypy` (projenin `strict` ayarı) geçmiyor: isteğe bağlı modüller dışında 15 hata, çoğu en yeni kodda
   (`donanim/sema.py`, `donanim/gercek.py`, `donanim/__main__.py`, `arayuz/sunucu.py`). Baktıklarım yalnızca tip
   gevşekliği (`None` kaynak `sabit()` ile korunuyor), çalışma hatası görmedim. Denetim mypy'yi
   çalıştırmadığı için bu fark edilmemiş.
7. `ruff`: 2 uyarı (`tampon/kurallar.py`, `os.path.commonprefix`); harf harf karşılaştırma burada bilerek
   yapılıyor gibi görünüyor, hata değil.

**Sağlam bulduklarım:**
- Hesap: ondalık, virgül, büyük sayı, eksi, üs, parantez, 0/0, yazıyla sayı, çok adımlı hesap, önceki sonuca
  gönderme doğru.
- Sunucu: yalnızca 127.0.0.1; Host/Origin denetimi ve oturum anahtarı var. Hafızaya yazan uçlar aynı kilidi
  kullanıyor. Belgeler kendi kilidini kullanıyor.

---

## 18b. Bekleyen görevler (TR)

Henüz yapılmadı. Asıl kopya netleşince `YOL_HARITASI.md`'nin "Sonra" listesine taşınacak.

### G-1: Arka planı hafifletmek (2026-12-16, Akif onayladı)

**Neden:** arka plandaki eğitim bilgisayarı aşırı zorluyor (⚠ 18.12).

**Yapılacaklar:**

1. **Düşük öncelik:** döngü (`dongu/kuyruk.py`) işleri düşük öncelikte başlatır. Windows'ta
   `BELOW_NORMAL_PRIORITY_CLASS` (ayarla `IDLE`), Linux/macOS'ta `nice`.
2. **Çekirdek sınırı:** işlemci işlerinde ve eğitimde iş parçacığı sayısı sınırlanır (`torch.set_num_threads`,
   `OMP_NUM_THREADS`). Varsayılan çekirdeklerin yarısı; kollardaki ilkeyle aynı, arayüze pay kalır.
3. **Hafif kip (ayar):** bilgisayar kullanılıyorsa (kullanıcı girdisi son N dakikada) eğitim yeni dilime
   geçmeden bekler; boşta kalınca sürer. Durdurma `dur_istendi` gibi kayıtla değil, bekleyerek olur; iş
   kaybı yoktur. Arayüzde "Arka plan" panelinde açılıp kapanır, şu anki hâli ("bekliyor: bilgisayar
   kullanılıyor") görünür.
4. **Aynı anda iki iş seçeneği:** ekran kartı işi sürerken işlemci işinin de çalışması ayarla
   kapatılabilir.

**Bitti tanımı:**
- Testler: süreç önceliğinin düştüğü; hafif kipte kullanıcı etkinken yeni adım atılmadığı, boşta sürdüğü;
  kip kapalıyken davranışın eskisiyle aynı olduğu.
- Eğitim sonucu değişmez: aynı tohumla aynı kayıp eğrisi.
- `python -m dal.denetim` geçer.
- K0 düşmez.

**Ölçü:** hafif kip açıkken arayüzün cevap süresi ve bilgisayarın kullanılabilirliği (Akif'in gözlemi);
kapalıyken eğitim hızı (kimlik/sn) eskisine göre yazılır.

---

## 19. ? Sorular (TR)

1. **Çalışma düzeni:**
   - Kodu artık ben mi yazacağım, yoksa yine yalnızca görev mi uygulayacağım?
   - Asıl kopya nerede duracak: bu depodaki dal mı, senin zip'lerin mi?
   - Teslim biçimi ne olsun: zip (`dal-proje-v82.52.zip`) mı, git dalı mı?
2. **Uzun işler:** A5 ve B1 eğitimleri, İngilizce derlem şu an ne durumda?
3. **Donanım:** ~~ekran kartın ne?~~ **Cevap (2026-12-16): NVIDIA GeForce RTX 3050 Ti.** Bu kart yalnızca
   dizüstü sürümüyle ve **4 GB** bellekle var; 4 GB olduğunu onaylar mısın? Sonucu ⚠ 18.11'de. Gerçek
   telefonla keşif denendi mi?
4. **Son görev:** sohbet dolmadan önceki son görev ve sıradaki adım neydi (ESP32 mi, K0 mı, başka bir şey
   mi)?
5. **Kum havuzu:** ağ/dosya erişiminin işletim sistemi düzeyinde kapatılmaması bilinçli bir karar mı
   (bölüm 8)?
6. **Bu belge:** depoda `docs/ANLADIKLARIM.md` olarak kalsın mı? İngilizcesini düzeltmelerden sonra
   ekleyeyim mi?

---

## 20. Açık tartışma: donanımda kilit kırma (2026-12-17) (TR)

Rafta duran, kapanmamış bir anlaşmazlık. Akif tekrar açacak; o yüzden iki taraf da adil yazılı.

**Konu:** Donanım keşfi kendi/izinli cihazlarda çalışır. Peki bir cihazın güvenliği (şifre, eşleşme,
kilit) erişimi engelliyorsa Arboris onu **anahtarsız kırmalı mı**?

- **Akif'in görüşü:** "Yasak değil uyarı" kuralı gereği bunun bir istisnası olmamalı; senaryo listesi
  kötüdür, meşru bir iş er geç ona takılır. Kullanıcı kendi cihazında (ör. anahtarını unuttuğu, ya da
  güvenliğini sınamak istediği cihazda) bunu yapabilmeli; en azından varsayılan olmasa da ayarlardan
  açılabilmeli. Örnekleri: iki ucu keskin bıçak, güvenlik araçlarını üretenlerin suçlu olmaması.
- **Karşı duruş:** Anahtarsız kilit kırmanın "yemek kesen" bir ucu yok; tek işi
  bir korumayı anahtarsız yenmek. Kilit, sahip ile yabancıyı ayırt edemez; aynı kod sahibin cihazında da
  yabancının cihazında da aynı çalışır. Bu yüzden bir eklentiye/çekmeceye konması onu güvenlik aracına
  çevirmez (bağlamı taşır, işlevi aklamaz). Güvenlik araçlarını üretenler suçsuz, çünkü meşruiyet
  **yetki çerçevesinden** gelir (sızma testi, araştırma, CTF, eğitim); çerçeve kaybolunca aynı kod saldırı
  aracına döner.
- **İki tarafın da kabul ettiği:** keşif, kontrol, kendi cihazını **zarar vermeden denetleme** (anahtarsız
  neye erişiliyor, varsayılan/zayıf ayar, raporlama), kurtarma/sıfırlama yollarını kullanma, kullanıcının
  kendi anahtarını verip onunla girme — hepsi meşru, köreltilmez. Anlaşmazlık yalnızca **anahtarsız
  zorlama** ucunda.
- **Durum:** rafta. Kod yazılmadı. Akif tekrar açacak.

---

## 21. Oturum günlüğü: 2026-12-16/17 (bulut oturumu) (TR)

**Bu oturumda yapılanlar (eskiden yeniye):**

1. **v82.51 incelendi** (bd46e8c): pytest, denetim, K0, ruff, mypy çalıştırıldı. Sonuçlar bölüm 16–18.
2. **Doğrudan düzeltmeler** (3cc077d): sessiz yarım cevap; mastarla öğretilen adın tanınması; yanlış
   "yuvarlandı"/"2/-1" notu; eski yetenek cümleleri; 15 mypy hatası. Davranış korundu, testler eklendi.
3. **Arka plan düğmesi** (ca8dde1): yalnızca kuyrukta iş varken görünür (genel kullanıcı için).
4. **A4 belirsizlik sınavı** (47f35d4, 5d76c23): 100 belirsiz + 100 net istek (eğitimde/
   geliştirmede kullanılmaz); ölçüm modülü `dal.dil.a4_sinavi` (sınıflar: sordu/anlamadı/yapamadı/
   cevapladı). **İlk ölçüm:** belirsizde **0/100 sordu**, 89 anlamadı, 9 yapamadı, 2 tahmin; eşik 90,
   **tutmadı**. Net: 0 sordu, 44 anlamadı. Rapor: `docs/olcumler/2026-12-16-A4.md`.
   **UYARI:** `istek_analizi`/anlama geliştirilirken bu set kullanılmamalı; yoksa ölçüm geçersiz olur.
5. **Uzun istek listesi** (d9e4522): tekrar eden madde, parantez içinden bölme ("(yerçekimi ve
   çarpışma)"), ortak eylemli parçaların ayrılması ("mimariyi ve formülleri özetle"), "özetle/anlat"
   istek, "henüz/sakın" koşul. Akif'in fizik-motoru mesajıyla test eklendi.
6. **Gerçek cihaz hızı** (dc2ea03): "Bağlan" kanal başına ayrı adb çağrısı yapıyordu; S7'de dakikalar
   sürüp donuyordu. Değerler artık tablo başına tek çağrıyla (anlık görüntü) okunuyor. Sahte telefonda
   bağlanma 158→7, keşif 919→468 çağrı. **S7 denemesi:** düzeltmeden sonra bağlanma çalıştı (Akif
   "oldu" dedi); gerçek keşif henüz yapılmadı.
7. **Donanım belgesi** (d0f67ee): bölüm 11a — Akif'in donanım vizyonu (amaç + yöntem) ve koddaki eksik
   adımlar tablosu.

**Konuşuldu ama kod yazılmadı (yön kararları):**

- **Yön:** dil motoru zayıf, mantık motoru güçlü ("bisiklete uçak motoru"). Kural değişmez kabul edildi:
  başkasının modeli Arboris'in içine girmez (tampon geçici istisna). O yüzden dil kendi modeliyle (A5/B1)
  kurulacak; kısa yol yok. Alan dar tutulacak (ör. matematik), eğitim kiralık kartta yapılabilir.
- **Büyüme:** kullanıcı/katkıcı için GitHub'ın güncellenmesi ve katkı kapısı gerekiyor (depo v82.38'de).
  Hedef kitle: "sıfırdan yapay zekâ yapmak istemeyen ama kendi çapında ekleyip eğlenmek isteyen" kişiler.
- **Donanım vizyonu (Akif):** amaç cihazı kontrol etmek. Kablolu+kablosuz eşit (BLE fişi henüz yok).
  ESP32 "hedef" değil, bir **alet/prob** olabilir; kapısı olmayan cihazlar için. Bilgisayarın kendisi de
  bir cihaz (sensör/fan/parlaklık). Hepsinde **akıl genel**, yalnızca **fiş** bağlantı türüne özel.

**Sıradaki işler (öncelik sırası önerisi):**

1. **Donanım aklını gerçek cihaza uygunlaştırma** (bölüm 11a tablosu): toleranslı ilişkiler (artıyor/
   azalıyor, eşik, ölçekli), yazılır kanalların da sensör olarak gözlenmesi, zaman/bekleme (ısınma gibi
   yavaş etkiler). Taklit cihazda sınanır; S7'de denenir. **Hepsi cihazdan bağımsız, genel.**
2. **Kontrol katmanı:** keşfedilen etkiye ad verme (kullanıcı bir kez "bu ışık" der) → "ışığı aç" →
   güvenlik zarfından yazma → sensörü okuyup doğrulama. Taklit cihazda kurulur.
3. **İkinci fiş:** BLE (bilgisayarda Bluetooth varsa ESP32 beklemeden) ya da seri köprü (ESP32 gelince).
4. **0.2'yi kapatma:** anlama sınavında 100+ işaretli mesaj (şu an 98; Akif 2 işaret daha); A3 ölçümü
   (50 uzun istek + komut; onaylar: Akif). A4 ölçüldü (eşik tutmadı ama taban kaydedildi).
5. **Güvenlik denetimi eklentisi** (bölüm 20 çözülürse): yalnızca zarar vermeyen gözlem+rapor; yetki
   beyanıyla. Anahtarsız kırma rafta.

**Ölçümlerin özeti (bu oturum):** K0 25/30 (değişmedi), A4 0/100 (yeni taban), denetim 560 test geçti.

---

## 22. Oturum günlüğü: 2026-12-18 (yerel oturum, v82.58) (TR)

1. **"Sabit" düzeltildi:** hep aynı değeri okuyan sensör. Sabit demeden önce kanallar bir kez de en üst değerlerine
   sürülür (yüksek eşikli etki kaçmasın); sürülemeyen kanal varsa "belirsiz" kalır.
2. **Toleranslı ilişkiler, boş denemeli kanıtla** (`donanim/tolerans.py`). Tarama aday bulur; aday, yeni ölçümle,
   rastgele karıştırılmış gerçek ve boş denemelerle sınanır. Ayrıntı ve sayılar:
   `docs/olcumler/2026-12-18-donanim-tolerans.md`.
3. **"Geri alınamaz" da kanıt istiyor:** kendiliğinden kayan bir sensör masum kanalları suçlu gösteriyordu (zor
   sınavda 200 cihazda 472 yanlış suçlama → 5). Takılan kanal artık ilk sürmede fark edilip bırakılıyor.
4. **Birebir şemanın rastlantıyla tutması:** seyrek sıçrayan sensör "açık/kapalı" etkisi sanılabiliyordu. Sakin
   olmayan cihazda birebir etkiler de boş denemeli kanıttan geçiyor.
5. **Denetim Windows'ta kalıyordu** (v82.57'de 5 test): sahte adb bir Linux betiğiydi, denetim alt sürece UTF-8
   vermiyordu. İkisi de düzeldi; yalnızca Linux'ta çalışan 4 adb testi artık Windows'ta da çalışıyor.

**Sıradaki:** (a) yazılır ayarların sensör olarak gözlenmesi (v82.59'da yapıldı, bölüm 23), (b) zaman/bekleme,
(c) kontrol katmanı (bölüm 21).

---

## 23. Oturum günlüğü: 2026-12-18 (yerel oturum, v82.59) (TR)

Akif'in hatırlattığı ilke: keşif tek bir cihaza göre değil, **her cihaz için** yapılır. Sınav bu yüzden kanal sayısı,
değer aralığı ve davranışı rastgele değişen cihazlarla (`rastgele_capraz_cihaz`).

1. **Yazılır kanallar da gözleniyor.** Bir kanalı sürmek başka bir kanalı değiştiriyorsa bu, sensörlerdekiyle aynı
   boş denemeli kanıttan geçer. Kanalın kendi yazdığını geri okuması etki sayılmaz.
2. **Cihaz bulunduğu hâlde bırakılıyor.** Baştan kapatma yok. Her denemeden sonra sürülen kanal ve onun değiştirdiği
   öbür kanallar asıl değerine konur, okunarak doğrulanır. Önce 2.000 cihazın 1.769'u başka değerde kalıyordu; artık 0.
3. **Sürdüm sanmama:** yazılan değeri almayan kanal "tutmayan" diye ayrı söylenir; sürdüğü varsayılmaz.
4. **Kendiliğinden oynayan yazılır kanal** hiç sürülmez (dönecek belli bir değeri yok) ve başka kanal suçlanmaz.
5. **Az bütçede öncelik:** göze çarpan kanallar önce taranır; bütçe, bulunmuş adayı kanıtlamaya yetecek kadar saklanır.
6. **Kanal seçmek kolaylaştı** (Akif: "hepsini tek tek seçmek yorucu"). Dikkatli modda tek tıkla "Zararsızları seç",
   arama, toplu seçim, cihaz başına hatırlanan seçim. Zararsız listesi **fişin** bilgisidir (`hafif_kanallar`, can
   damarı gibi); keşif aklı bilmez, kendiliğinden izin de vermez. Fiş bilmiyorsa öneri düğmesi çıkmaz.

Ayrıntı ve sayılar: `docs/olcumler/2026-12-18-donanim-kanallar-arasi.md`.

**Sıradaki:** (a) zaman/bekleme (yavaş etkiler), (b) kontrol katmanı (v82.60'ta düğmeyle yapıldı, bölüm 24), (c) ikinci
fiş.

---

## 24. Oturum günlüğü: 2026-12-18 (yerel oturum, v82.60) (TR)

1. **Kumanda** (Akif: "ad vermeye gerek yok, işlevli parçaları otomatik butonlu versin, basınca ayrı bir kısım"). Keşifte
   sürülüp değeri alan ve geri dönen her kanal "Gerçek cihaz" sekmesinde kendiliğinden düğme olur: iki değerliler
   aç/kapat, ötekiler basınca kaydırma çubuğu, − ve +. Cihaz yeniden bağlanınca kimlik kartından geri gelir.
2. **Kurallar:** denenmemiş, yazılanı almayan, geri alınamaz ya da can damarı olan kanal düğme olmaz; bunu sunucu da
   denetler. Salt-okurda düğmeler kapalıdır. Her basış yazılır, okunarak doğrulanır; tutmadıysa "oldu" denmez.
3. **Değer kalır:** kumandayla verilen değer kullanıcının tercihidir; "Geri yükle" onu bozmaz, "İlk değerine dön" düğmesi
   ayrıdır. Önceki yarım işin yedeği kumandayla ezilmez (eskiden ilk yazma üstüne yazıyordu).
4. **Okunur adlar fişin bilgisidir** (`etiketler`); bilinmeyen kanal kendi adıyla görünür.
5. **İlk gerçek keşif:** Akif v82.59'u kendi cihazında dikkatli modda çalıştırdı; özet "her şeyi yerine koydu" ve "17
   belirsiz" dedi. Panel hangileri olduğunu söylemiyordu; artık adlarıyla ve nedeniyle listeliyor.
6. **Düzeltme:** kendiliğinden değişen sensör için "geri yükle ile döner" denmiyor.

**Sıradaki:** (a) zaman/bekleme, (b) kumandayı konuşarak kullanma, (c) ikinci fiş.

---

## 25. Oturum günlüğü: 2026-12-18 (yerel oturum, v82.61) (TR)

1. **"Keşfediyor"da kalma** (Akif bildirdi): kilitlenme değil, yavaşlık. Gerçek cihazda 420 değer var; hepsini bir kez
   okumak 2,4 sn sürüyor ve her deneme bunu 3–4 kez yapıyordu. Ayar tabloları artık aynı anda isteniyor (1,2 sn) ve her
   denemede tam okuma ikiye indi. Telefon boyunda sahte fişte deneme başına adb çağrısı **16 → 9**. Süre tahmini (ölçülen
   okuma süresiyle hesap, uçtan uca ölçülmedi): 8 kanal ~9 dk → ~3 dk, 30 kanal ~25 dk → ~9 dk.
2. **İlerleme ve "Durdur":** panel kaç deneme yapıldığını ve geçen süreyi gösterir. Durdurunca değerler yerine konur,
   kanıtlananlar kalır; "sabit" sınaması bitmediyse sabit denmez.
3. **Keşif sohbeti kilitlemiyor:** donanımın ayrı kilidi var. Keşif sürerken ikinci keşif, kumanda ve yeniden bağlanma
   "hâlâ sürüyor" der.
4. **Kumanda daha hızlı:** bir basış iki tam okuma yapar.
5. **Fener denemesi (kod değişmedi):** Akif'in telefonunun ayar listesinde `torch_light` var. Komut altı ayrı parçada
   gönderilip telefonda birleştirildi; ayar 1 oldu ve geri kondu. Işığın yanıp yanmadığı **bilinmiyor** (fenerin durumu
   okunamıyor). Parçalı gönderme, bir seferde az veri alan fişlerde (BLE, seri) gerekli olacak.

**Sıradaki:** (a) zaman/bekleme, (b) kumandayı konuşarak kullanma, (c) ikinci fiş.

---

## 26. Oturum günlüğü: 2026-12-18 (yerel oturum, v82.62) (TR)

1. **Telefondaki fener rafta:** fenerin yolu var ama telefon USB bağlantısına ne okuma ne yazma izni veriyor. İzin
   verilmeyen kapı zorlanmaz. Yol araması kodu yazılmadı; Akif kart yönüne geçmeyi seçti (elinde kart yok: "sahte
   kartla yap").
2. **İkinci fiş, kart (`kart.py`):** satır satır düz metin dil; soru numarası ve CRC-16. Komut en çok 32 baytlık
   parçalarla gider, kartta birleşir (Akif'in parçalı gönderme fikri). Seri port için isteğe bağlı `pyserial`.
3. **Kart yazılımı (`kartlar/arboris_kart`):** kullanıcı yalnızca parça tablosunu yazar. Testte g++ ile derlenip sahte
   pinlerle Arboris'e bağlanır.
4. **Sahte kart:** lamba, motor, servo ve sensörleri. Beş tohumda üç etkinin üçü bulundu, fazladan etki yok, her şey
   yerine kondu. Baytların %1'i bozulan kabloda da sonuç aynı. Bu küçük ve temiz bir karttır; zor cihaz ölçümü değildir.
5. **Kumanda ölçüyor:** basınca keşifte bulunan sensörlerin önceki ve sonraki değeri gösterilir.

**Denenmedi:** gerçek kart, gerçek seri port. **Sıradaki:** (a) kumandayı konuşarak kullanma, (b) zaman/bekleme,
(c) gerçek kartta deneme, (d) BLE.

---

## 27. Oturum günlüğü: 2026-12-19 (yerel oturum, v82.63) (TR)

1. **Kararlar (Akif):** "başkasının modeli girmez" kuralı gevşetilmez; tampon geçicidir. Büyük model eğitimi bütçe
   olmadığı için rafta. Donanımdan devam.
2. **Açık:** tepkisi 1 ms geciken lambayı bile keşif bulamıyordu (12'de 12 kaçtı, "belirsiz" dedi, uydurmadı).
3. **Bekleme (`bekleme.py`):** kanala ilk kez yeni değer yazılınca sensörler izlenir, etkinin oturma süresi ölçülür,
   sonraki denemelerde o kadar beklenir. Sensör, kanal geri alınınca ters yöne benzer miktarda dönmüyorsa gecikme
   ölçüsü sayılmaz. Boş denemede de aynı süre beklenir: kanıt gevşemez.
4. **Ölçüm:** 400 yeni cihaz, 2 sn'ye kadar gecikme: 257 → 1.723 / 2.027, yanlış 0, etkisiz cihazlarda uydurma 0.
5. Kumanda da o kadar bekleyip ölçer. Sahte karta yavaş ısınan bir ısıtıcı eklendi.
6. **Kumanda gerçek telefonda doğrulandı (Akif):** parlaklık değişti, ama basış ~1 dakika sürdü. Neden kesin
   bulunamadı (telefon bağlı değildi). Basış başına adb çağrısı 3'e indi, süre ekranda yazıyor; telefonda ölçülecek.
7. Akif'in kulaklığı bağlanmadı: Bluetooth fişi yok.

**Sıradaki:** (a) kumandayı konuşarak kullanma, (b) gerçek kartta deneme, (c) `semayla_kesfet`i bölmek.

---

## 28. Oturum günlüğü: 2026-12-19 (yerel oturum, v82.64) (TR)

1. **Cihazla konuşma (`soz.py`):** sohbet mesajı önce bağlı cihaza bakılarak çözülür; cihazla ilgisizse sohbete geçer.
   Kurallıdır, model yok. İlke: cümledeki her sözün karşılığı yoksa cihaza dokunulmaz, karşılıksız söz söylenir.
2. **Sorar:** birden çok parça uyuyorsa, hepsi birden değişecekse, değer belli değilse ya da söylenen yön ters ise.
   "Evet" yalnız hemen önceki soruya ve beş dakika içinde geçer; araya söz girerse unutulur.
3. **Sensör söylenirse** ("sıcaklığı artır") keşifte onu değiştirdiği görülen parça önerilir; kendiliğinden yapılmaz.
4. **İzin değişmedi:** salt-okur modda yazmaz, keşifte denenmemiş parçayı sürmez, yazdığını okuyup doğrular.
5. Parça bilinmiyorsa ("feneri aç") söylenir; tampon modelin "açtım" demesine yol bırakılmaz.
6. **Deneme:** sahte kartta ve panelde. Projedeki 227 sıradan sohbet cümlesinin hiçbiri cihaz sözü sayılmadı. Komut
   cümlelerini yazan kuralları da yazdı; başkalarının nasıl söyleyeceği ölçülmedi.

**Sıradaki:** (a) gerçek cihazda konuşarak deneme, (b) gerçek kart, (c) BLE, (d) `semayla_kesfet`i bölmek.

---

## 29. Oturum günlüğü: 2026-12-19 (yerel oturum, v82.65) (TR)

1. **Hatırlatma (Akif):** telefon yalnızca eldeki cihaz olduğu için kullanılıyor; sistem herhangi bir cihaz içindir.
   Başka cihazla yakında denenemeyeceği için bu artık testle korunuyor (`tests/test_donanim_her_cihaz.py`).
2. **Bu gözle bulunan hatalar:** "durdur" en küçük değeri yazıyordu (-255..255 motorda tam hız geri); ilk kez açılan
   motor/ısıtıcı sormadan sonuna kadar açılıyordu; yalnızca yazınca bildiren sensör parçayı "geri alınamaz" yapıyordu.
3. **Bluetooth fişi (`ble.py`):** GATT özellikleri kanal olur; ad, biçim ve aralık cihazın kendi tarifinden gelir.
   Yalnızca yazılan özellik kanal olmaz (eski hâline konamaz). Güncelleme, bağlantı ve sağlık hizmetlerine yazılmaz.
4. **Kart dili kablosuz da çalışır:** ESP32 yazılımında `KABLOSUZ` (varsayılan kapalı, şifresiz).
5. **Denenmedi:** gerçek Bluetooth (`bleak` bu bilgisayarda kurulu değil), gerçek kart.

**Sıradaki:** (a) telefonda konuşarak deneme ve basış süresi, (b) gerçek kart, (c) adsız parçaya ad verme ("bunun adı
lamba olsun"), (d) `semayla_kesfet`i bölmek.

---

## 30. Oturum günlüğü: 2026-12-19 (yerel oturum, v82.66) (TR)

1. **İstek (Akif):** ek parça yalnızca kendi bilgisayarına değil, projeyi indiren herkese uygun olmalı. Önceki yol
   yalnızca Windows'ta çalışan bir dosyaydı.
2. **"Kur" düğmesi:** Donanım penceresi eksik parçayı (`bleak`, `pyserial`) onay alıp kurar. Windows'ta gerçekten
   denendi (7 sn, yeniden açmadan çalıştı); Mac ve Linux'ta denenmedi. İşletim sisteminin yönettiği Python zorlanmaz.
3. **Hazır paket:** iki parça pakete eklendi (`paketler.yml`); ilk yayında sınanacak.
4. **Gerçek `bleak` (3.1.0):** kodun kullandığı imzalarla uyuşuyor. Bilgisayarın Bluetooth'u kapalı olduğu için tarama
   yapılamadı; kapalı, yok ve izin verilmedi durumları artık ayrı ayrı söyleniyor.

**Sıradaki:** Bluetooth açıkken gerçek tarama.

---

## 31. Oturum günlüğü: 2026-12-19 (yerel oturum, v82.67) (TR)

1. **Soru (Akif):** telefona Bluetooth'la bağlanılır mı? Hayır: telefon ayarlarını Bluetooth'tan vermez. Kablosuz yol
   ADB'nin Wi-Fi hâlidir; istek üzerine eklendi (`kablosuz.py`).
2. **Kapı açık unutulmaz:** cihaza ulaşılamazsa geri kapatılır; kapatılamazsa kullanıcıya söylenir.
3. **Ağ adresi kimlik değildir:** adres yarın başka cihazın olabilir. Yedek yanlış cihaza yüklenmesin diye
   `ro.serialno` kullanılır; kabloyla bulunan düğmeler Wi-Fi'da da görünür.
4. **Can damarı genişledi:** Wi-Fi'dayken adı ağla, uçak moduyla, güç tasarrufuyla ilgili ayarlara yazılmaz.
5. **Sınama:** taklit ADB ve panel. Takılı Android 7 cihazda yalnızca okundu (adres biçimi, numara); Wi-Fi'a
   geçirme gerçek cihazda henüz denenmedi.

---

## 32. Oturum günlüğü: 2026-12-19 (yerel oturum, v82.68) (TR)

1. **İstek (Akif):** Arboris site gibi değil, ayrı bir uygulama gibi açılsın.
2. **Yol:** kurulu tarayıcının uygulama penceresi, kendi profiliyle (`~/.dal/pencere`, ~40 MB). Ayrı bir uygulama
   çatısı indirmek gerekmedi. Windows ve Edge ile gerçekten açılıp kapatıldı; Mac ve Linux'ta denenmedi.
3. **Kapanış:** pencere kapanınca süren keşif durdurulur, cihaz eski hâline konur, sonra Arboris kapanır.

## 33. Oturum günlüğü: 2026-12-19 (yerel oturum, v82.69) (TR)

* İstek: donanım bu yayına girmesin, yalnız bu bilgisayarda kalsın; her kullanıcı temiz başlasın.
* Ölçüm: depoda hiç kullanıcı dalı, konuşması ya da belgesi yok. Boş bilgisayarda görünen 376 dal, çekirdeğin her
  açılışta kurduğu hazır bilgidir (360 sonuç, 12 kural, 4 sınır). Artık haritada gizli gelir ve ayrı işaretlidir.
* `tools/yayin.py`: yayın ayrı bir kopyadan yapılır; `tools/yerel_kalanlar.txt` dosyaları ve `yalniz-yerel` işaretli
  bölümler çıkar, yerel geçmiş gitmez. Donanım doğrulanınca liste silinir, hepsi yayına girer.
* Denenmeyen: GitHub'a gerçek gönderim ve yayın kopyasından üretilen hazır paket (exe).

---

## 33. Session log: 2026-12-19 (local session, v82.69) (ENG)

* Request: keep hardware out of this release, on this computer only; every user starts clean.
* Measured: the repository holds no user branches, conversations or documents. The 376 branches seen on an empty computer
  are built-in knowledge created at every start (360 results, 12 rules, 4 limits). They are now hidden on the map and
  marked separately.
* `tools/yayin.py`: a release is made from a separate copy; files in `tools/yerel_kalanlar.txt` and sections marked
  `yalniz-yerel` are left out and local history is not sent. Once hardware is verified, deleting the list releases it.
* Not tried: an actual push to GitHub and the ready-made package (exe) built from the release copy.

## 34. Oturum günlüğü: 2026-12-20 (yerel oturum, v82.71) (TR)

- Boş bir kullanıcı klasöründe iki test kalıyordu; Akif'in bilgisayarında `~/.dal/atlas.json` olduğu için görünmüyordu.
  Altında gerçek bir hata vardı: atlas hiçbir yerde kendiliğinden kurulmuyordu, yeni kullanıcı tam sayılı örneklerle
  ortalamayı öğretemiyordu. Artık ilk açılışta arka planda kurulur; o sırada öğretilen program en çok 30 sn bekler.
- `tests/conftest.py` her koşuda boş bir kullanıcı klasörü kurar: testler gerçek `~/.dal`'ı ne okur ne yazar.

---

## 34. Session log: 2026-12-20 (local session, v82.71) (ENG)

- Two tests failed in an empty user folder; Akif's own `~/.dal/atlas.json` had been hiding it. The cause was a real bug:
  nothing built the atlas, so a new user could not teach an average with whole numbers. It is now built in the
  background on first launch; a program taught meanwhile waits for it, 30 s at most.
- `tests/conftest.py` sets up an empty user folder for every run: tests neither read nor write the real `~/.dal`.

## 35. Oturum günlüğü: 2026-12-20 (yerel oturum, v82.72) (TR)

- Ölçüm: donanımın arayüze bağlanması 3 büyük dosyada ~1.480 satır tutmuştu; sohbete dışarıdan yetenek takılamıyordu.
- `dal/ozellikler`: klasöre konan tek dosya sohbet cevabı, sunucu işi ve panel verir. Özelliğe yalnızca çekirdek
  anlamayınca sorulur; cevabı dal değildir, etiketlidir. Klasör yalnızca projenin içindedir; dışarıdan kod indirilmez.
- Donanım ve öbür paneller eski yerlerinde duruyor; taşınmadı.

---

## 35. Session log: 2026-12-20 (local session, v82.72) (ENG)

- Measured: wiring hardware into the interface had taken ~1,480 lines in 3 big files; the chat had no way to plug in an
  ability from outside.
- `dal/ozellikler`: one file in the folder gives a chat answer, a server action and a panel. A feature is asked only when
  the core did not understand; its answer is labelled and is not a branch. The folder is inside the project; no code is
  downloaded.
- Hardware and the other panels stay where they were; they were not moved.

## 36. Oturum günlüğü: 2026-12-20 (yerel oturum, v82.73) (TR)

- `docs/REHBER.md`: kodu kurcalamak isteyenler için iki dilli tek sayfa. Görev listesi değildir (Akif'in isteği).
- `SISTEM_HARITASI.md` zaten vardı ama yalnızca Türkçeydi ve README'nin sonunda kalmıştı; rehber ona kapıdır, yerine geçmez.
- `tests/test_rehber.py`: rehberde anılan dosyalar var mı, örnek yazdığı sonucu veriyor mu, iki dil aynı mı.
- v82.71'in arka plan hazırlığı sürerken kapatılınca hata dökümü çıkıyordu (`RecursionError`, Windows'ta meşgul klasör).
  Kum havuzu artık kapanışta süreci durdurur; yük altında 160 koşuda hata yok (2'sinde boş bir geçici klasör kaldı).

---

## 36. Session log: 2026-12-20 (local session, v82.73) (ENG)

- `docs/REHBER.md`: one bilingual page for people who want to take the code apart. Not a task list (Akif's request).
- `SISTEM_HARITASI.md` already existed, but only in Turkish and near the end of the README; the guide leads to it.
- `tests/test_rehber.py`: the files named in the guide exist, its example gives the printed result, both languages match.
- Closing during v82.71's background preparation printed a traceback (`RecursionError`, busy folder on Windows). The
  sandbox now stops its process on exit; no error in 160 runs under load (an empty
  temporary folder was left in 2 of them).

## 37. Oturum günlüğü: 2026-12-20 (yerel oturum, v82.74) (TR)

- Karar (Akif): önce çekirdek modelsiz güçlenir. Üç paket üst üste puan artmazsa model o zaman konuşulur.
- `dal/kod/derin.py`: genel arama. Küçük ifadelerden büyüğünü kurar, aynı davrananı eler, listenin elemanlarına iner,
  örnekleri koşulla ayırır. Göreve özel kural yoktur; sınava bakılmadan 24 ayrı alıştırmayla geliştirildi.
- Sınav (`python -m dal.kod olcum`): 109 görevde 9 → 26 çözdü. 18 görevde örneklere uyan yanlış program buldu; 14'ünde
  kendisi uyardı, 4'ünde uyarmadı. Uyarı kuralı yazılırken sınavdaki yanlış programlar görülmüştü; ayrı 18 zor görevde
  yanlış 8 programın 5'inde uyardı.
- Kanıtı zayıf program öğrenilmiş sayılmaz. "Öğrendim" yalnızca program gerçekten saklandıysa denir.
- Okunamayan örnek artık söylenir; tırnaksız tek kelimelik sonuç (`-> hata`) ve metin listeleri okunur.
- Yapamadığı: iç içe döngü, adım adım değişen durum (ör. en uzun seri), kendini çağıran program, sözlük.

---

## 37. Session log: 2026-12-20 (local session, v82.74) (ENG)

- Decision (Akif): the core gets stronger without a model first. If the score stalls for three packages, a model is
  discussed then.
- `dal/kod/derin.py`: a general search. It builds larger expressions from small ones, drops those that behave the same,
  goes into list elements and splits the examples by a condition. No task-specific rules; developed on 24 separate
  exercises, not on the test.
- Test (`python -m dal.kod olcum`): 9 → 26 of 109 solved. On 18 tasks it found a wrong program that fits the examples; it
  warned on 14 and did not on 4. The wrong programs from the test had been seen before the warning rule was written; on
  18 separate hard tasks it warned on 5 of 8 wrong programs.
- A weakly supported program is not counted as learned. "Learned" is said only if the program was really stored.
- Unreadable examples are now reported; a one-word result without quotes (`-> hata`) and text lists are read.
- Cannot do yet: nested loops, state that changes step by step (e.g. longest run), recursion, dictionaries.

## 38. Oturum günlüğü: 2026-12-20 (yerel oturum, v82.75) (TR)

- Fikir Akif'in: konuşma eksiksiz yazılı dursun, anahtar sözcükle ilgili yer bulunsun. `dal/dil/hatira.py`, SQLite FTS5.
  Sözcük seçilmez, hepsi dizine girer; asıl kayıt konuşma dosyasıdır, dizin ondan yeniden kurulabilir.
- Ölçüm: 100.000 sahte konuşma (600.000 mesaj, 241 MB), içine gizlenmiş 4 bilginin 4'ü ilk sırada, 10 ms'nin altında.
  İlk sürüm sözcüklerin dağınık geçtiği cümleyi öne alıyordu; sözün aynen ya da yan yana geçtiği yer öne alındı.
- Bulunan şey doğru diye değil, "şu tarihte yazmıştın" diye gösterilir. Eş anlamlıyla aramaz.
- Hafıza dosyası: sonu sıfırla dolunca 2 dal kayboluyor ve üç açılışta üç yedek de bozuluyordu. Artık diske kesin yazılır,
  yedekten tamamlanır, değişmeyen hafıza eski yedekleri silmez.
- Söylenebilecek söz: "Öğrendiğini unutmaz; konuştuklarını saklar, sorunca tarihiyle gösterir." "Hiçbir durumda kaybolmaz"
  denmez (disk arızası).

---

## 38. Session log: 2026-12-20 (local session, v82.75) (ENG)

- Akif's idea: keep conversations in full and find the right place by keyword. `dal/dil/hatira.py`, SQLite FTS5. No
  keyword picking, every word is indexed; the conversation file is the record and the index can be rebuilt from it.
- Measured: 100,000 made-up conversations (600,000 messages, 241 MB) with 4 planted facts; all 4 came first in under
  10 ms. The first version preferred sentences where the words were scattered; exact or adjacent wording now wins.
- What it finds is shown as "you wrote this on that date", not as truth. It does not search synonyms.
- Memory file: a zero-filled end lost 2 branches, and three starts overwrote all three backups. Writes now reach the
  disk, gaps are filled from the backup, and an unchanged memory no longer pushes out older backups.
- What may be claimed: "It does not forget what it learned; it keeps what you said and shows it with its date." Not
  "nothing can ever be lost" (disk failure).

## 39. Oturum günlüğü: 2026-12-20 (yerel oturum, v82.77) (TR)

- Fikir Akif'in: Arboris hesap makinesini yapabiliyor, yalnızca ne olduğunu bilmiyor; onu tampon anlatsın. Tampon kod
  yazmaz, kısa bir tarif verir; programı Arboris kurar, dener, kullanıcıya sorar.
- `dal/kod/cumle.py` cümleyi soldan sağa okur. Bilinmeyen tek sözcük kalırsa program vermez.
  `dal/kod/cumle_cevap.py` anlatır, onayı bekler, saklar.
- Ölçüm: kendi yazdığımız 40 cümle 37 doğru, 0 yanlış, 3 "bilmiyorum". 109 görev açıklaması 4 doğru, 0 yanlış, 105
  "bilmiyorum". İkincisi asıl ölçüdür: sözcük dağarcığı dar.
- Tampon (4B): ayarda bakılmayan 12 kavramda 12 program, 8'i tam doğru. "İki sayının ortalaması" için `a + b / 2` dedi. Bu
  yüzden tarif kanıt sayılmaz, program onaysız saklanmaz. Önce tek cümlelik tanım istemek tarifleri belirgin düzeltti.
- Tarifi saklamak seçime bağlı (`tampon_tarifleri.json`), kapalı gelir.
- Henüz yok: adım adım değişen durum ("en uzun artan seri"), İngilizce cümleler.

---

## 39. Session log: 2026-12-20 (local session, v82.77) (ENG)

- Akif's idea: Arboris can build a calculator, it just does not know what one is; let the buffer tell it. The buffer
  writes no code, only a short description; Arboris builds the program, tries it and asks the user.
- `dal/kod/cumle.py` reads the sentence left to right. One unknown word left over means no program.
  `dal/kod/cumle_cevap.py` explains, waits for approval and stores.
- Measured: of 40 sentences we wrote, 37 right, 0 wrong, 3 "I don't know". Of the 109 task descriptions, 4 right, 0
  wrong, 105 "I don't know". The second is the real measure: the vocabulary is small.
- Buffer (4B): 12 programs for 12 concepts not looked at while tuning, 8 fully right. For "average of two numbers" it said
  `a + b / 2`. So a description is not evidence and nothing is stored without approval. Asking for a one-sentence
  definition first clearly improved the descriptions.
- Keeping descriptions is optional (`tampon_tarifleri.json`) and off by default.
- Not yet: state that changes step by step ("longest increasing run"), English sentences.

## 40. Oturum günlüğü: 2026-12-20 (yerel oturum, v82.78) (TR)

- `dal/kod/adim.py`: tek bir genel biçim arar (durum, koşul, güncelleme, bitiş). İşlerin adı kodda yazmaz.
- Ölçüm: 109 görevde 26 → 28 (hedef 30'du, ulaşılmadı). 22 ezber, 4'ünde uyarmadı. K0 25/30. Kendi 17 denememizin 11'i.
- Cümleden: 109 görev açıklamasının 5'i (önce 4). 40 cümlede 37 doğru, 1 yanlış: "en uzun artan seriyi bul" deyince
  seriyi veriyor, sınav uzunluğunu bekliyordu; cümle iki anlama da gelir. Sınav değiştirilmedi.
- Bulunan hatalar: kafadaki yorumlayıcı `and`i Python gibi kısa kesmiyordu. Süre sınırı sonucu bilgisayar hızına
  bağlıyordu; sınır artık deneme sayısı. Atlas kurulmamış bilgisayarda en büyüğü bulma adımı atlanıyordu.
- Henüz yok: iç içe döngü, özyineleme, sözlük, ne zaman duracağı baştan bilinmeyen döngü.

---

## 40. Session log: 2026-12-20 (local session, v82.78) (ENG)

- `dal/kod/adim.py` searches one general shape (state, condition, update, finish). No task is named in the code.
- Measured: 26 → 28 of the 109 tasks (the target was 30 and was not reached). 22 fit the examples but are wrong, 4 of
  them without a warning. K0 25/30. 11 of our own 17 trials.
- From sentences: 5 of the 109 descriptions (4 before). Of the 40 sentences 37 right, 1 wrong: asked to "find the longest
  increasing run" it returns the run while the test expected its length; the sentence allows both. Test unchanged.
- Bugs found: the interpreter did not short-circuit `and` the way Python does. The time limit made results depend on
  the speed of the computer; the limit is now the number of tries. Without an atlas the "largest" finish was skipped.
- Not yet: nested loops, recursion, dictionaries, loops whose end is not known in advance.

## 41. Oturum günlüğü: 2026-12-20 (yerel oturum, v82.79) (TR)

- `dal/dil/anlam.py`: sorudaki söz öbeği kullanıcının cümlesinin başında aranır, kalanı değerdir; kişi ekleri çevrilir.
  Cümle baştan sona çözülemezse anlam verilmez, yalnızca alıntı gösterilir.
- "Yarın", "25 yaşındayım" gibi sözler yazıldığı tarihle birlikte söylenir; yoksa sonradan yanıltırdı.
- Tampona üçüncü görev: giydirme. Yeni ad, sayı, söz, eksik ya da ters anlam varsa yazısı atılır. Denemede model "en sevdiği
  şey balık" diye uydurdu, bekçi attı.
- Ölçüm: üzerinde çalışılan 41 cümlede 41; ilk kez görülen 25 cümlede 22. Üç yanlışta söylenen söz kullanıcınındır ama
  sorulanı karşılamaz ("babamın mesleği zor").
- Anlama sınavı ayrı, hafızasız bir okuyucu kullanıyordu: sohbette "bunu bana öğretmiştin" denen "hesap makinesi yap"a
  sınavda "anlamadım" deniyordu. Artık öğretilen programları, örnekle öğretmeyi, geçmişi sormayı ve kendinden söz etmeyi
  sohbetle aynı sırayla okur; hiçbir şey kaydetmez. Program öğretilince sınavdaki mesajlar yeniden okunur.
- "… oyunu yap" artık program isteği olarak tanınır ve neden yazılamadığı söylenir. Soru soran, rastgele sayı tutan,
  bilene kadar süren programlar henüz yok.

---

## 41. Session log: 2026-12-20 (local session, v82.79) (ENG)

- `dal/dil/anlam.py`: the phrase in the question is looked for at the start of the user's sentence and the rest is the
  value; person endings are turned around. If the sentence cannot be parsed from start to end, only the quote is shown.
- Words like "tomorrow" or "I am 25" are given with the date they were written; otherwise they would mislead later.
- A third task for the buffer: wording. Its text is thrown away if it has a new name, number or word, or a missing or
  reversed fact. In a trial the model made up "its favourite thing is fish" and the guard rejected it.
- Measured: 41 of the 41 sentences it was tuned on; 22 of 25 seen for the first time. In the three misses the words are
  the user's own but do not answer the question ("my father's job is hard").
- The understanding test used a separate reader with no memory: "make a calculator", which the chat answered with "you
  taught me this", was "not understood" in the test. It now reads taught programs, teaching by example, questions about
  the past and statements about yourself in the same order as the chat, and saves nothing.
- "Make a … game" is now recognised as a request for a program, with the reason it cannot be written yet. Programs that
  ask questions, pick random numbers and run until something happens do not exist yet.

## 42. Oturum günlüğü: 2026-12-22 (yerel oturum, v82.80) (TR)

- Yeni: kullanıcıya soru soran, rastgele sayı tutan, bir şey olana kadar süren programlar. `dal/kod/etkilesim.py` adımları,
  yorumlayıcıyı ve Python yazıcısını, `etkilesim_oku.py` tarifi okumayı, `etkilesim_cevap.py` sohbeti tutar.
- Hazır oyun ya da tarif yok. Ama "tut", "sor", "bilene kadar" gibi sözlerin hangi araca denk geldiği kodda yazılıdır;
  "kendi kendine öğrendi" denemez. Doğrusu: "tarif ettim, dil modeli kullanmadan programı kurdu".
- "Anladığım" kısmı tariften değil kurulan programdan okunur; yanlış anlaşılan söz orada görünür.
- Ölçüm: dört ayrı tarif seti yazıldı, her biri ilk kez görüldüğünde bir kez ölçüldü, sonra eksikler giderildi.
  İlk görüşte doğru / yanlış / "anlamadım": 24 tarifte 4 / 2 / 18; 20'şer tarifte 6 / 4 / 10, 5 / 0 / 15, 9 / 2 / 9. Tarifleri özelliği yazan el yazdı; gerçek ölçü
  kullanıcının kendi tarifidir. Görülen sekiz yanlış düzeltildi, yenileri çıkabilir.
- K0 25/30, 109 görevde 28, 40 cümlede 37: hiçbiri düşmedi.
- Henüz yok: harf tahmini gibi metnin içine bakan oyunlar, yüzde hesabı, soru içinde hesap ("2026'dan çıkar"), İngilizce
  tarif, resim ve düğme.

---

## 42. Session log: 2026-12-22 (local session, v82.80) (ENG)

- New: programs that ask the user questions, pick random numbers and run until something happens. `dal/kod/etkilesim.py`
  holds the steps, the interpreter and the Python writer, `etkilesim_oku.py` reads the description, `etkilesim_cevap.py`
  handles the chat.
- There is no built-in game or description. But which tool words like "pick", "ask" and "until I find it" map to is
  written in the code, so "it learned by itself" would be wrong. The right claim: "I described it, and it built the
  program without a language model".
- The "what I understood" part is read from the program that was built, not from the description, so a misread word shows.
- Measured: four separate sets of descriptions, each scored once when first seen and only then worked on. Right / wrong /
  "I don't understand" at first sight: 4 / 2 / 18 out of 24; then out of 20 each 6 / 4 / 10, 5 / 0 / 15, 9 / 2 / 9. The same hand wrote the feature and the
  descriptions; your own descriptions are the real test. The eight mistakes seen were fixed, new ones may appear.
- K0 25/30, 28 of the 109 tasks, 37 of the 40 sentences: none went down.
- Not yet: games that look inside a text such as guessing letters, percentages, sums inside a request ("subtract from
  2026"), English descriptions, pictures and buttons.

## 43. Oturum günlüğü: 2026-12-22 (yerel oturum, v82.81) (TR)

- Sorun: "sayı tahmini oyunu yapabilirmisin" yetenek sorusu sanılıyor, "hayır" deniyordu. Söyleyişleri tek tek eklemek
  çözüm değil: aynı istek binlerce biçimde söylenir.
- Yeni: `dal/dil/fiil.py` fiili kök ve eklerine ayırır (çatı, -iver, yeterlik, olumsuzluk, kip, kişi, soru). İstek olup
  olmadığına eklerden karar verir: "yapıversene" istektir; "yaptım", "yapma", "yapmayı seviyorum" değildir.
- Bilmediği fiili tahmin etmez, sorar: "“tasarlar” sözünü bilmiyorum. Yapmamı mı istiyorsun?" "Evet" denirse kökü saklar,
  her ekiyle tanır; "hayır" denirse saklamaz. Dallar görünümünde durur, silinebilir.
- Açıkça: ek kuralları ve altı kök (yap, yaz, oluştur, kodla, geliştir, hazırla) kodda yazılıdır. Kullanıcıdan öğrenilen,
  öteki köklerin anlamıdır.
- Ölçüm: üç ayrı söyleyiş seti ilk görüşte 34/41, 22/30, 22/26. Görülen yanlışlardan sonra 40/41, 28/30, 23/26. Cümleleri
  özelliği yazan el yazdı.
- Henüz yok: iki sözcüklü fiiller ("icat et", "inşa et"), "yapabilirsin bence" gibi dolaylı istekler, İngilizce.
- Kullanıcının gerçek bir tarifi (taş kağıt makas, noktasız, tırnaksız) okunamamıştı. Oyuna özel bir şey eklenmedi; tarif
  okuyucu şunları öğrendi: fiilden sonra ya da ayraçta sayılan seçenekler, arka arkaya iki koşul ("kullanıcı … dediyse
  sistem … verdiyse"), "başa dön", noktasız cümleler, koşulda tırnaksız söz ("miyav yaz"), küçük yazım yanlışları.
- Düzelttiği yazımı ve ne olacağı söylenmemiş durumları (iki seçimin karşılaştırıldığı programda) cevabında yazar.
- Ölçüm: beş ayrı 12'şer tariflik set, ilk görüşte doğru / yanlış / "anlamadım": 2 / 2 / 8, 4 / 0 / 8, 3 / 0 / 9, 5 / 2 / 5,
  4 / 0 / 8. Eksikler giderildikten sonra ilk dördünde 10, 11, 11 ve 8 program kurdu; sonuncuya göre ayar yapılmadı.
- v82.82: sohbet, noktasız tarifin son fiilinden sonrasını kesiyordu; ölçüm okuyucuda yapıldığı için görülmemişti. Artık
  aynı tarif sohbette de sınanıyor.

---

## 43. Session log: 2026-12-22 (local session, v82.81) (ENG)

- Problem: "can you make a number guessing game" was taken as a question about abilities and answered "no". Adding
  phrasings one by one is no fix: the same request can be said in thousands of ways.
- New: `dal/dil/fiil.py` splits a Turkish verb into its root and endings (voice, -iver, ability, negation, mood, person,
  question). The endings decide whether it is a request: "yapıversene" is one; "I made", "don't make" and "I like making"
  are not.
- It does not guess an unknown verb, it asks: "I don't know the word “tasarlar”. Do you want me to make it?" On "yes" it
  keeps the root and knows it with every ending; on "no" it keeps nothing. It shows in the branch view and can be deleted.
- To be clear: the rules for endings and six roots (make, write, create, code, develop, prepare) are written in the code.
  What is learned from the user is the meaning of the other roots.
- Measured: three separate sets of phrasings scored 34/41, 22/30 and 22/26 at first sight, and 40/41, 28/30 and 23/26
  after the mistakes seen were worked on. The same hand wrote the feature and the sentences.
- Not yet: two-word verbs ("icat et", "inşa et"), indirect requests such as "I think you could make one", English.
- A real description from the user (rock paper scissors, no full stops, no quotes) could not be read. Nothing specific to
  that game was added; the reader learned options listed after the verb or in brackets, two conditions in a row ("if the
  user said … if the system gave …"), "go back to the start", sentences without full stops, unquoted words to print
  inside a condition, and small typing mistakes.
- The answer states which spelling it corrected and which cases were left open (in programs that compare two choices).
- Measured: five separate sets of 12 descriptions, right / wrong / "I don't understand" at first sight: 2 / 2 / 8, 4 / 0 / 8,
  3 / 0 / 9, 5 / 2 / 5, 4 / 0 / 8. After working on the gaps the first four build 10, 11, 11 and 8 programs; nothing was
  tuned to the last one.
- v82.82: the chat cut off what followed the last verb of a description without full stops; it went unseen because the
  measuring was done on the reader alone. The same descriptions are now also tested through the chat.

---

## 44. Oturum günlüğü: 2026-12-23 (yerel oturum, v82.83) (TR)

- Sorun: uzun bir tarifte tek bir söz anlaşılmayınca tarifin tamamı yeniden yazdırılıyordu.
- Yeni: okuyucu her sözün tarifteki yerini bilir. Takıldığı ilk kısmı koyu gösterip yalnız onu sorar; cevabı yerine koyar
  (`dal/kod/etkilesim_tamam.py`). Kabul ölçüsü okuyucunun kendisidir: yeni söz okunmuyorsa tarif değişmez.
- Takıldığı kısımda bir koşul varsa ve cevapta yoksa koşul düşürülmez, yerinde kalır.
- Program onaylanınca "bu söz şu demek" çifti saklanır. Yalnız takıldığı yerde denenir; anladığı tarifi değiştiremez.
  Kullandığında cevapta söyler. "gelmezse = 6 değilse" gibi yalnız o tarifte doğru olan çiftler saklanmaz.
- Karar programın adına ("oyun") değil yapısına bakılarak verilir: bir şey soruluyor, cevabına göre bir şey yazılıyorsa
  tariftir. "bilgi yarışması yap", "bilet uygulaması yap" gibi isteklerde de tarif istenir. Site gibi sayfası olan işler
  hâlâ yapılamaz. Tek başına anlatı ("öğretmen sorar, bilmezsem kızar") tarif sanılmaz.
- Kullanıcının 646 sözcüklük hayatta kalma oyunu tarifi kurulamıyor: sağlık/para gibi adlandırılmış değerler, olasılık,
  çanta ve menü yok. Eskiden tarifin tamamını iki kez geri yazıp "ne demek bilmiyorum" diyordu; şimdi eksik parçaları sayar.
- Ölçümün yakaladığı eski yanlışlar: "≥" anlatımda "≠" diye gösteriliyordu (kod doğruydu), "öbür türlü" ekrana yazılacak
  söz sanılıyordu. "en az 18", "0 veya altına düşerse", "18'i geçerse" de artık okunuyor.
- Ölçüm: ilk kez denenen 12 tarif, cevapları önceden yazılmış: 8 doğru, 2 yanlış, 2 kurulamadı. Yanlışlardan biri "öbür
  türlü" (düzeltildi), öteki sorulandan başka bir şeye verilmiş cevaptı. Tarifleri de cevapları da özelliği yazan yazdı.
- Sırada: adlandırılmış değerler ("canım 100 olsun", "canımı 20 azalt"), sonra olasılık, listeler ve menüler.

---

## 44. Session log: 2026-12-23 (local session, v82.83) (ENG)

- Problem: one phrase it could not read in a long description meant writing the whole description again.
- New: the reader knows where every word stands. It shows the first part it is stuck on in bold, asks only about that and
  puts the answer in its place (`dal/kod/etkilesim_tamam.py`). The reader itself is the test: if the new words cannot be
  read, the description does not change.
- If the part it is stuck on holds a condition and the answer does not, the condition is kept, not dropped.
- When the program is approved the pair "this phrase means that" is kept. It is tried only where the reader is stuck, so it
  cannot change a description that was already understood, and the answer says when it was used. Pairs that hold only in
  one description ("otherwise = if not 6") are not kept.
- What decides is not the name of the program ("game") but its shape: if something is asked and something is written
  depending on the answer, it is a description. "Make a quiz" and "make a ticket app" now lead to a request for the
  description too. Things with pages, such as web sites, still cannot be made. Plain storytelling ("the teacher asks, gets
  angry if I don't know") is not taken for a description.
- The user's 646-word survival game still cannot be built: named values (health, money), probability, a bag and menus are
  missing. It used to print the whole description back twice and say "I don't know what this means"; now it lists what is
  missing.
- Old mistakes the measuring caught: "≥" was shown as "≠" in the explanation (the code was right), and "öbür türlü"
  ("otherwise") was taken as words to print. "at least 18", "drops to 0 or below" and "goes past 18" are now read too.
- Measured: 12 descriptions tried for the first time, with answers written beforehand: 8 right, 2 wrong, 2 not built. One
  of the wrong ones was "öbür türlü" (fixed), the other was an answer meant for a different question. The descriptions and
  the answers were written by the same hand as the feature.
- Next: named values ("my health is 100", "lower my health by 20"), then probability, lists and menus.

## 45. Oturum günlüğü: 2026-12-23 (yerel oturum, v82.84) (TR)

- Yeni: kullanıcının adlandırdığı, artıp azalan değerler (`dal/kod/etkilesim_deger.py`). Kodda "can", "para" gibi bir liste
  yok: bir sayıyla başlatılan ve tarifte yeniden geçen ad değerdir. Aynı adın iki sahibi olabilir ("canım", "canavarın canı").
- Başlangıç döngünün dışındadır. "Biterse" ve "0 olursa" 0 ve altıdır; "100 olursa" ulaşınca ya da geçincedir, çünkü değer
  30'ar 30'ar değişirken tam 100 hiç görülmeyebilir. Anlatımda "≤", "≥" olarak gösterilir.
- Başlangıcı ya da ne kadar değişeceği söylenmeyen değer uydurulmaz, sorulur. "Azalt" tek başına 1 azaltmaktır.
- Gösterilen ad kullanıcının sözüdür. "kalem" ile "kalorim" ekten ayırt edilemediği için kök ancak tarifte yalın geçiyorsa
  kullanılır.
- Kendi kendine deneme, değer içeren programlarda aynı cevabı üst üste veren uzun oyunlar da oynar; 1000'den 5'er inen bir
  değer yoksa "hiç bitmedi" sanılıyordu.
- Ölçüm: ilk kez denenen dört ayrı 12'lik tarif seti, doğru/yanlış/anlamadım: 6/1/5, 4/1/7, 3/1/8, 7/1/4. Aralarda bulunan
  genel hatalar düzeltildi. Tarifleri özelliği yazan yazdı. Eski 113 ve 160 tariflik setlerde fark yok.
- Bilinen eksik: "mavi değilse" (öznesiz koşul), "8 karakterden kısaysa", tırnaksız iki sözcüklük cevap ("özür dilerim
  dersem"), sorudan önce söylenen seçenekler sorulur ya da kurulamaz.
- Sırada: olasılık ("yüzde 50 ihtimalle"), sonra listeler ve menüler.

---

## 45. Session log: 2026-12-23 (local session, v82.84) (ENG)

- New: values the user names, which go up and down (`dal/kod/etkilesim_deger.py`). There is no list such as "health" or
  "money" in the code: a name that is given a number and is used again is a value. One name can have two owners ("my
  health", "the monster's health").
- The start value stands outside the loop. "Runs out" and "becomes 0" mean 0 or below; "becomes 100" means reaching or
  passing it, because a value moving in steps of 30 may never be exactly 100. The explanation shows "≤" and "≥".
- A value whose start or change was not given is asked about, not made up. "Lower it" alone means by 1.
- The name shown is the user's own word. Endings alone cannot tell "kalem" from "kalorim", so the root is used only if it
  appears bare in the description.
- When a program holds values, the self-play also plays long games that repeat the same answer; otherwise a value going
  down from 1000 in steps of 5 looked as if it "never ended".
- Measured: four separate sets of 12 descriptions, each tried for the first time, right/wrong/not understood: 6/1/5, 4/1/7,
  3/1/8, 7/1/4. General mistakes found on the way were fixed in between. The descriptions were written by the same hand as
  the feature. No difference on the older sets of 113 and 160 descriptions.
- Known gaps: "if not blue" (no subject), "shorter than 8 characters", unquoted two-word answers and options described
  before the question are asked about or cannot be built.
- Next: probability ("with a 50 percent chance"), then lists and menus.

## 46. Oturum günlüğü: 2026-12-24 (yerel oturum, v82.85) (TR)

- Başlangıcı: Discord'dan gelen bir FizzBuzz tarifi. Kurulamıyordu, çünkü soru sormadan bir sayı aralığını dolaşan parça yoktu.
- Yeni: `dal/kod/etkilesim_aralik.py` ve "aralik" adımı. Aralık söyleyişi tek bir söze, "3'e bölünen sayıları" gibi gruplar
  okuyucunun zaten bildiği koşula ("3'e bölünür ise sayıyı") çevrilir. İçinde hazır FizzBuzz yoktur.
- "Sadece 3'e", "ikisine de", "hiçbirine": tarifte sözü edilen bölenlere bakar. Özel durum ("ikisine de") genelden önce sınanır.
- "Ama" ve "yerine" istisnadır: o sayılarda baştaki yazma yapılmaz.
- Her sayıda mı bitince mi, "ona kadar" 10 mu sorulan sayı mı, "say" yazmak mı saymak mı belli değilse sorulur.
- En çok 5000 sayılık aralık kurulur; girilen aralık sohbette çok uzunsa söylenir, Arboris kilitlenmez.
- Ölçüm, ilk kez denenen setler, doğru/yanlış/anlamadım: 9/0/5, 4/1/9, 8/0/6, 4/1/7, 4/0/8. Aralarda genel hatalar düzeltildi;
  tarifleri özelliği yazan yazdı. Eski 113 tariflik sette yalnız eskiden kurulamayan iki aralık tarifi değişti.
- Bilinen eksik: yazım yanlışı ("kadr"), "sonu 7 ile biten", "yanına … yaz", "5 ile çarpıp yaz", iç içe iki aralık.
- Sırada: olasılık ("yüzde 50 ihtimalle"), sonra listeler ve menüler.

---

## 46. Session log: 2026-12-24 (local session, v82.85) (ENG)

- It started with a FizzBuzz description sent on Discord. It could not be built: there was no part that walks through a range
  of numbers without asking a question.
- New: `dal/kod/etkilesim_aralik.py` and the "aralik" step. The range becomes a single word, and groups such as "the numbers
  divisible by 3" become the condition the reader already knows. There is no ready-made FizzBuzz inside.
- "Only by 3", "by both", "by neither" look at the divisors named in the description. The special case ("by both") is
  checked before the general one.
- "But" and "instead of" are exceptions: the plain writing is skipped for those numbers.
- It asks when it is unclear whether something happens at every number or at the end, whether "ona" means 10 or the number
  asked, and whether "say" means writing or counting.
- A range has at most 5000 numbers; if a typed range is too long for the chat it says so and does not lock up.
- Measured on sets tried for the first time, right/wrong/not understood: 9/0/5, 4/1/9, 8/0/6, 4/1/7, 4/0/8. General mistakes
  were fixed in between; the descriptions were written by the same hand as the feature. In the older set of 113 only two
  range descriptions changed, which could not be built before.
- Known gaps: spelling mistakes, "ending in 7", "write … next to it", "multiply by 5 and write", two nested ranges.
- Next: probability ("with a 50 percent chance"), then lists and menus.
