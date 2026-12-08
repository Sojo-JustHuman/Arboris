# Arboris yol haritası

Her aşamanın bir **bitti** tanımı ve tur sınırı var. Bitti tanımı sağlanınca ya da tur sınırı
dolunca aşama kapanır; kalan iyileştirmeler "sonra" listesine yazılır. Kurallar: `AGENTS.md`.

Uzun vadeli hedef ve sürüm koşulları: [SURUM_1.md](SURUM_1.md) (1.0 için ölçülebilir koşullar,
0.2 … 0.9 ara hedefleri). Bu dosyadaki aşamalar o koşullara giden işlerdir.

## Tamamlananlar

- Söz modeli (aşama 1), simülasyon deneyi 1 (aşama 2), bilgi niyeti, yerel arayüz.
- P1 (ilk tur): Python atlası, kod açıklama. Sınav: kapsama %100, risk yakalama %100.
  Gerçek kodda kapsama %25 (Python'un kendi kodunda) → P1'in ikinci turu açık.
- P2: kod derlemi. 2,69 milyar jeton, yalnızca insan yazımı ve açık lisanslı Python.

## Sürmekte olanlar

### Kimlik (v64'te yazıldı)
*Arboris, gizli mühendislik ve araştırma işlerinin kanıtlı, yerel asistanı.* Kodu test ederek yazar,
hesabı kanıtlar, deney verisinden ilişki keşfeder, hiçbir şeyi dışarı göndermez, kullanıcısıyla
çalıştıkça onun alanını öğrenir. Her karar bu cümleye göre ölçülür. En kritik parça: **derdimi anlasın**.

### A: Anlama hattı (en kritik)
1. **Aşama 1 (v64):** "anladıklarım" döngüsü (uzun istek → amaç, istenenler, koşullar, emin
   olunmayanlar; onay/düzeltme; madde madde teslim raporu), düzeltme kaydı
   (`~/.dal/anlama/istekler.jsonl`), anlama sınavı (kullanıcının gerçek mesajları, işaretleri, puan
   ve günlük geçmiş). **Bitti:** v64'te.
2. **Aşama 2:** derlem (Türkçe: Vikipedi, romanlar, tartışma; İngilizce: Vikipedi, Gutenberg,
   StackExchange; hepsi insan yazımı, 2022 öncesi), Türkçe ekleri tanıyan iki dilli bölücü, sözlük
   köprüsü (Vikisözlük), çok kartlı eğitim kodu. Google TPU Research Cloud başvurusu.
   *İngilizce (v73):* sohbet İngilizce de konuşuyor (kurallarla); İngilizce derlem hattı hazır
   (`python -m dal.dongu plan ingilizce`: Vikipedi 20220301.en + Project Gutenberg, ~45 GB ham).
3. **Aşama 3 (A5, v77'de kuyrukta):** `python -m dal.dongu plan a5` (kısayol 12). İki dilli bölücü (32k),
   kaynak başına kodlama, ~125M ön eğitim (2,5 milyar kimlik; TR Vikipedi, tartışmalar, romanlar, EN Vikipedi,
   Gutenberg), anlama eğitimi, sınavda kurallarla karşılaştırma (`dal.dil.anlama_karsilastir`).
4. **Aşama 4 (B1, v77'de kuyrukta):** `python -m dal.dongu plan b1`: 350M modeli evdeki kartta (ayar + 7 milyar
   kimlik; haftalar). Kesintiye dayanıklı: 30 dakikada bir kayıt, düzgün durdurma, Windows'a girişte kendiliğinden
   sürer, iş sürerken bilgisayar uykuya geçmez. 1 milyarlık model kiralık kartla (~300–800 $). Kullanım yine evde.
**Ölçü:** anlama sınavının puanı (arayüzde "Anlama sınavı"). Puan durursa yön değiştirilir.

### Koruma (v51)
Hafıza açılışta yedeklenir (`.yedek1..3`); başka programların yazdığı satırlar silinmez, karantinaya
ayrılır; `python -m dal.denetim`; `AGENTS.md`. **Bitti:** v51'de.

### P3: Arboris'in kendi kod modeli
Bölücü → derlemi kodlama → eğitim → sınav (`python -m dal.kodmodel …`). Sınav: 109 görev, gizli
testli; yalnızca ölçüm için.
**Bitti:** model eğitildi ve sınav sonucu raporlandı (pass@1 ve doğrulamalı). İlk hedef sayı yok:
ilk sonuç temel çizgi olur, sonraki turlar ona göre değerlendirilir.

### Python aşaması
Amaç: "pythonda hesap makinesi yap" denince ne istendiğini anlayıp çalışan program vermek.
Parçalar: kod modeli (P3), alıntı yuvalı söz modeli (v53), Arboris döngüsü (v53); sonra istek
çözümleme ("anladıklarım" onayı), teslim raporu, tam program yazma ve sınama, 30 isteklik Türkçe
program sınavı, Türkçe köprüsü (Vikipedi madde eşleşmeleri).
**Bitti:** 30 Türkçe program isteğinin, hesap makinesi dahil, en az 15'i çalışan programla cevaplanır;
yapamadıklarında uydurma kod yerine "yapamadım" der.

### Sonra: proje kurucu
Bitti tanımından testler → plan ve parçalar (kullanıcı onaylar) → parça parça yaz ve doğrula →
birleştir → bütün testler → madde madde rapor. Çalışma biçimi bu projenin kendisi gibi.

### G: Gerçek deneyler (gece betiklerinin yerine)
Her deney: Arboris'e cevap verilmez; yalnızca dünyayla (simülasyon, yorumlayıcı, derleyici, derlem)
etkileşir. Bulunan her şey hiç görülmemiş verilerle sınanır. Aynı şey ikinci kez bulunursa sayılmaz.

1. **G1 Fizik** (v51): ölçümlerden yasa keşfi. **Bitti:** 6 senaryonun en az 5'inde yasa bulunur
   ve 200 yeni ölçümde %1'den küçük hatayla tutar.
2. **G2 Türkçe:** Vikipedi derleminden çoğul eki (-lar/-ler) ve hâl ekleri uyumunu bulma.
   **Bitti:** çıkarılan kural, ayrılmış sözcüklerde %98+ doğru.
3. **G3 SQL:** sqlite'ı yoklayarak SQL atlası (Python atlası gibi).
4. **G4 JavaScript**, sonra **C++/Rust**: kendi yorumlayıcı/derleyicileriyle yoklayarak atlas.
5. **G5 HTML/CSS:** sayfayı gerçekten çizip (başsız tarayıcı) neyin nereye düştüğüne bakarak öğrenme.
6. **G6 Karekök ve ileri matematik:** icat motoruna arama ilkeli (ikili arama gibi) ekleyip
   karekökü ve kök bulmayı Arboris'in icat etmesi.

## Toplanan fikirler (sıraya konacak)

- **Mutasyon fabrikası** (Akif'in fikri): çalışan bir programı bilgisayar küçük küçük değiştirir
  (sabit, işleç, koşul, satır), her değişikliği çalıştırıp davranışına bakar. Üç kullanım: "ne değişince
  ne olur" (yapıların ne yaptığının kanıtı), hata bulma/düzeltme görevleri (bozuk ↔ doğru), davranıştan
  kod yazma görevleri. Aynı davranışı veren mutantlar tek sayılır. Tohumlar insan yazımı ya da
  Arboris'in kendi kodu olmalı. Kod modelinden sonra döngünün sonsuz işi.
- **İddia → doğrulama ile açıklama:** "bu satır şunu yapar" iddiaları programı oynatarak ve izleyerek
  sınanır; doğrulananlar düz, yorumlar işaretli, doğrulanamayanlar açıkça söylenir.
- Yerel kütüphane: bilgisayardaki .py dosyalarını kopyala, parçala, her fonksiyonun davranışını
  deneyerek öğren; örnekten kod isteğinde önce kütüphanede ara.
- Döngüye sonsuz işler: kendi kendine oyun (kod), merak (fizik), varsayım (matematik), atlas genişletme;
  takılma kuralı; sabah raporu arayüzde.

## Sonra listesi

- P1 ikinci tur: `isinstance`, `print`, `getattr`, `type`, hata sınıfları, sık modüller (re, math, json…).
- Kod çözmeyi kod modeline bağlamak (P4: "şunu yap" → aday → kum havuzu → kullanıcıya).
- Alıntı yuvaları; bekçinin akıcı saçmalık açığı; simülasyonda derin düzenlemeler.
- Büyük tam sayı üsleri; bilgi dizinini genişletmek; Rust ile çıkarım.
- Kendi projelerini yapıp öğrenme (öz-oyun): P3'ten sonra.
