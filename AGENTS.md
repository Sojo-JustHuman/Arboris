# Arboris (Dal) — bu projede çalışan her yapay zekâ aracı için kurallar

Bu dosyayı Claude Code, Codex, Gemini, Cursor ya da başka bir araç okuyabilir. Kurallar herkes için
aynı. Proje sahibi Akif; Türkçe yaz.

## Değişmez kurallar

1. **Arboris'in bilgisine başka bir yapay zekânın ürettiği içerik girmez.** Kod yazmak serbest:
   mekanizmayı (arama, doğrulama, deney düzeni) sen yazabilirsin. Ama Arboris'in hafızasına
   "bilgi" olarak giren her şey ya Arboris'in kendi bulduğu ya da insan yazımı, lisansı izin veren
   bir kaynaktan gelmiş olmalı. Betiğe elle yazdığın fonksiyon, formül, kural ya da cümle
   **keşif değildir**; doğrulayıcıdan geçmesi onu keşif yapmaz.
2. **Sayaç şişirmek yasak.** Aynı şeyi rastgele sayılarla tekrar kaydetmek yeni bilgi değildir.
   Her deney şu iki soruya dürüst cevap vermeli:
   - Dalların içeriğini kim üretti?
   - Hiçbir şey öğrenilmese de sayı artmaya devam eder mi? (Ederse ölçü yanlıştır.)
3. **Kullanıcı verisi yereldir.** Hiçbir şey dışarı gönderilmez. Tek istisna kullanıcının bilerek açtığı
   "İnternetli sohbet" penceresidir (`dal.internet`; aşağıda).
4. **Kısıtlama değil şeffaflık:** yasak yerine uyarı; kullanıcıya karşı değil, kullanıcı için.

## Dosyalar

- `~/.dal/` Arboris'in klasörüdür. **Deneyler ve betikler buraya yazmaz.** Özellikle
  `~/.dal/hafiza.jsonl` Arboris'in hafıza günlüğüdür; yalnızca `dal.core.store.BranchStore`
  üzerinden yazılır. (Başka bir programın yazdığı satırlar açılışta karantinaya ayrılır.)
- Deneyler çıktılarını kendi klasörlerine yazar (`deney-ciktilari/` gibi).
- `D:\dal\veri\sohbet` Akif'in öğretme kayıtlarıdır: dokunma.
- Hiçbir şeyi silme. Gerekiyorsa taşı ve söyle.

## İş bitmeden önce

```
python -m dal.denetim
```

"Geçti" demeden hiçbir değişiklik bitmiş sayılmaz. Testleri, hafızanın okunabildiğini, `~/.dal`
içindeki yabancı dosyaları ve deney betiklerinin hafızaya yazıp yazmadığını denetler.

## Ölçüm dürüstlüğü

- Bir yöntem, kendi ürettiği veriyle sınanmaz (hafızadaki fonksiyonu hafızayla sınamak her zaman
  %100 çıkar). Sınav verisi eğitimde ve aramada görülmez.
- Sonuç raporlanırken başarısızlıklar da yazılır. "%100" görürsen önce ölçüyü şüpheyle incele.
- "Bilmiyorum" ve "bulamadım" geçerli sonuçlardır.

## Tampon model (geçici istisna)

`src/dal/tampon` paketi, "başkasının modeli olmaz" kuralının proje sahibinin kararıyla açılmış tek ve geçici
istisnasıdır. Kurallar: tampon yalnızca anlar (mesajı çekirdeğin isteğine çevirir) ve sohbet eder; bilgi vermez;
dallara, hafızaya, belgelere yazamaz; yalnızca 127.0.0.1'deki yerel sunucuyla konuşur. Konuşma kayıtlarından eğitim
verisi çıkaran her kod `dal.tampon.egitime_uygun` ile tamponun yazdıklarını ve çevirilerini dışarıda bırakmalıdır.
Tek bilinçli esneme (2026-12-08, proje sahibinin kararı): işe yarayan bir çeviriden cümle ezberlenmez; cümle ile
çeviri arasındaki farkın *anlama kuralları* (dolgu sözcük, ek, eş anlam) `dal.tampon.kurallar` ile ayrı bir
dosyada, "tampon önerisi" etiketiyle öğrenilir. Yalnızca çekirdeğin sınadığı en küçük kural kümesi tutulur; ezber
yedeği yoktur. Bilgi ve sohbet cümleleri öğrenilmez; kurallar A1/B2 ölçümünde kullanılmaz; kullanıcı tek tıkla
silebilir. Kendi model A1 ve B2 eşiklerini geçince paket silinir; öğrenilmiş kuralların akıbetine o gün proje
sahibi karar verir. Tampon dışında hiçbir yerde başka bir model kullanılmaz.
Aynı "anlama" görevinin bir biçimi (2026-12-08, proje sahibinin kararı): İnternetli pencerede bir kavram Türkçe
belgede bulunamazsa tampon İngilizce *arama sözcükleri* önerebilir (`Tampon.ingilizce_sozcukler`). Bunlar yalnızca
arama anahtarıdır; bulunan aday Arboris'in kendi denemeleriyle gösterilir, cevapta tampondan geldiği yazar,
kullanıcı onaylamadan hiçbir şey öğrenilmez. Onaylanan eşleşme `sozluk/tr-en` bölgesinde dal olarak tutulur ve
bir dahakine tampona sorulmaz.

## İnternetli sohbet (2026-12-08, proje sahibinin kararı)

Ana pencere çevrimdışıdır. İnternet yalnızca kullanıcının ayrıca açtığı, açılırken bunu açıkça söyleyen
"İnternetli sohbet" penceresinde vardır (`dal.internet`). Kurallar:

- Bağlanılan yerler: `IZINLI_SITELER` (Vikipedi, docs.python.org) ve kullanıcının o mesajda yazdığı adres.
  Kendiliğinden genel web araması eklenmez. Her bağlantı kaydedilir ve cevabın üstünde gösterilir.
- Giden tek şey isteğin konusudur; belgeler, diğer konuşmalar ve hafıza gönderilmez.
- Kopyalamak yok: internetten gelen hiçbir şey "kaynak öyle diyor" diye öğrenilmez. Python belgesindeki
  örnekler kum havuzunda çalıştırılır ve belgeyle karşılaştırılır; yalnızca tutan öğrenilir. Sınanamayan
  bilgi yalnızca kaynağıyla aktarılır.
- Ana pencereden internete çıkan bir kod yolu eklemek bu kuralı bozar; testler (`tests/test_internet.py`) bunu
  denetler.

## Ek bileşenler ve topluluk (2026-12-08, proje sahibinin kararı)

- **Kuralların kapsamı:** Bu dosyadaki kurallar **resmî** Arboris içindir: proje tarafından yayınlanan paket
  ve proje tarafından eğitilen modeller. Kullanıcı kendi bilgisayarında başka bir modeli kullanmak isterse bu
  onun kararıdır; engellenmez, uyarılır ("yasak değil uyarı").
- **Topluluk modelleri** (`dal.topluluk`): içe alırken uyarı gösterilir; etkin olduğunda onunla verilen her
  cevapta "topluluk modeli" etiketi bulunur; `<modeller>/topluluk` altında ayrı durur; resmî yayına ve resmî
  eğitim verisine girmez (`tampon.egitime_uygun` bu cevapları dışarıda bırakır).
- **Tek yasak güvenlik içindir:** yalnızca Arboris'in `.dalm` biçimi kabul edilir. `.pt`/`.pkl` gibi biçimler
  açıldığı anda kod çalıştırabildiği için alınmaz. Bu korumayı gevşetme.
- **Kod hiçbir zaman uygulamadan başka kullanıcılara dağıtılmaz;** öneri, test ve inceleme yoluyla (pull
  request) haftalık yayına girer.
- **Ek bileşenler** (`dal.bilesenler`) yalnızca kullanıcı "Kur"a basınca, nereye bağlanılacağı ve ne kadar
  indirileceği gösterildikten sonra kurulur.

## K0 puanı (python -m dal.kod k0 --ders)

Projenin asıl ölçüsü. Kod tarafında yeni bir özellik ancak K0 puanını artırıyor ya da artırmak için zorunlu
bir altyapıysa eklenir. Bir değişiklik puanı düşürüyorsa kabul edilmez.

## Birikim (dal.core.birikim)

Yeni bir alan (çözücü) eklenirken doğrulanmış çözümler `dal.core.birikim`e parça olarak yazılır ve arama
önce parçalardan başlar; alan kendi parça kütüphanesini ayrıca kurmaz. Parça çağrısının düğümü her alanda
`("parca", ad, …)`. Parçayla kurulan çözüm de alanın kendi doğrulayıcısından geçmeden kabul edilmez.
Bir değişikliğin birikimi bozmadığını `python -m dal.kod birikim` gösterir.

## Kollar (dal.core.kollar)

Aynı anda yürüyen işler kendi iş parçacığı ya da süreç havuzunu kurmaz; `dal.core.kollar.Beyin` kullanır.
İşlemci işi `dusun`, dış bekleme `bekle`, bir olayı beklemek `olay_bekle`, hafızaya yazmak `yaz` (tek kapı)
ile yapılır. Kollar ayrı akıllar değildir: kendi hafızaları yoktur, ortak hafızayı ve birikimi kullanırlar.

## Kullanıcı hakkında bilgi (dal.kullanici)

Kullanıcının kendisi hakkında söyledikleri `~/.dal/kullanici.json` dosyasında durur. Bu dosya hiçbir koşulda
katkı paketine, eğitim verisine, internete ya da tampon dışında bir modele gitmez. Ayarlar'dan silinebilir ve
kapatılabilir olması zorunludur.

## Belgeler iki dilli

Yeni yazılan her belge (`.md`) önce Türkçe, altında `---` çizgisinden sonra İngilizce yazılır;
ayrı bir İngilizce dosya açılmaz. Her başlığın sonuna dili parantez içinde eklenir: `(TR)` ya da
`(ENG)`. Başa *"İngilizcesi aşağıda · English version below."* satırı konur. (`README.md` ve
`README.en.md` GitHub alışkanlığı gereği ayrı kalır.)

## Sürüm numarası

Ürün sürümü (`pyproject.toml` içindeki `version`) yalnızca `SURUM_1.md` belgesindeki bir ara hedefin
bütün koşulları ölçülüp sağlandığında artar. Ölçüm sonuçları `docs/olcumler/` klasörüne tarihiyle
yazılır. O belgedeki eşikler düşürülmez; değişiklik gerekirse gerekçesiyle "Değişiklik kaydı"na yazılır.

## Sıradaki işler

`YOL_HARITASI.md` dosyasında; her aşamanın "bitti" tanımıyla. Aşama dışı iyileştirmeler "sonra"
listesine yazılır, aynı yer sonsuza dek cilalanmaz.

## Katkılar

Başka kullanıcılardan gelen katkılar (dal.katki) yalnızca CC0 1.0 onaylı, insan yazımı olarak
beyan edilmiş paketlerden alınır; ana hafızaya karışmaz, "katkı" bölgesinde durur. Doğrulanabilenler
Arboris'in kendi hesabıyla yeniden sınanmadan güvenilmez; doğrulanamayanlar her zaman etiketli kalır.
Paket içeriği hiçbir zaman çalıştırılmaz.
