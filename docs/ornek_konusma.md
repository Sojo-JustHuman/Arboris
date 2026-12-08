# Örnek konuşma

Bu dökümü `tools/ornek_konusma.py` üretir; her cevap sistemin gerçek çıktısıdır. `[...]` ile başlayan satırlar konuşmanın parçası değil, sahnenin hazırlanışıdır.

## Tanışma ve ilk hesaplar

**Sen:** merhaba  
**Dal:** Merhaba! Bana hesap sorabilir, nasıl bulduğumu ya da ne kadar emin olduğumu sorabilirsin. Kendi işlemini de öğretebilirsin: “3 # 4 = 15” gibi.

**Sen:** on iki çarpı yedi kaç?  
**Dal:** 12 × 7 = 84  (hesapladım ve hafızama yazdım)

**Sen:** nasıl buldun?  
**Dal:** Hafızamda yoktu ve bu soruya uyan güvenilir bir yöntemim yoktu; o yüzden doğrulayıcıyla doğrudan hesapladım ve sonucu hafızama yazdım. Bir dahakine hesap yapmadan cevaplarım.

**Sen:** on iki çarpı yedi  
**Dal:** 12 × 7 = 84  (hafızadan)

**Sen:** nasıl buldun?  
**Dal:** Hesap yapmadım: bu sonuç hafızamda vardı; daha önce doğrulayıcıyla hesaplayıp hafızama yazdığım bir sonuçtan okudum. Bu olgu şimdiye kadar 1 kez kullanıldı.

**Sen:** bunu 3 ile çarp  
**Dal:** 84 × 3 = 252  (hesapladım ve hafızama yazdım)

**Sen:** 1000'den 1 çıkar  
**Dal:** 1.000 − 1 = 999  (hesapladım ve hafızama yazdım)

**Sen:** 48'i 6'ya böl  
**Dal:** 48 ÷ 6 = 8  (hesapladım ve hafızama yazdım)

**Sen:** (3+4)*5 nedir  
**Dal:** (3 + 4) × 5 = 35  (hafızadan)

**Sen:** nasıl buldun  
**Dal:** • 3 + 4 = 7: Hesap yapmadım: bu sonuç hafızamda vardı; daha önce doğrulayıcıyla hesaplayıp hafızama yazdığım bir sonuçtan okudum. Bu olgu şimdiye kadar 2 kez kullanıldı.  
• 7 × 5 = 35: Hesap yapmadım: 5 × 7 sonucunu biliyordum; değişme kuralına göre (a × b = b × a) sıra sonucu değiştirmez.

**Sen:** 5 bölü 0  
**Dal:** 5 ÷ 0 tanımsız: payda sıfır olamaz.


## Yanlış iddiayı kabul etmemek

**Sen:** 7 çarpı 8 = 57  
**Dal:** Bence değil: 7 × 8 = 56. Doğrulayıcıyla hesapladım; 57 çıkmıyor.

**Sen:** 12 çarpı 7  
**Dal:** 12 × 7 = 84  (hafızadan)

**Sen:** yanlış, 85 olmalı  
**Dal:** Tekrar hesapladım: 12 × 7 = 84. Benim cevabım doğru görünüyor; 85 çıkmıyor.


## Kendi yöntemlerini icat etmek

**Sen:** kendi yöntemini bul  
**Dal:** 3 turda, 311 doğrulayıcı çağrısıyla (0.3 sn):  
• toplama: buldum — scan[yaz lo(T+(c, lo(x))); taşı T+(hi(x), hi(T+(c, lo(x))))](zip[T+](A, B))  
• çıkarma: buldum — scan[yaz lo(T+(x, c)); taşı hi(T+(x, c))](zip[T-](A, B))  
• çarpma: buldum — fold[f1](map[f2](shift(outer[T*](A, B))))  
• bölme: bulamadım  
Bulduğum yöntemler “aday”; birkaç soruda doğru çıkınca hesap yapmadan kullanacağım.


## Hesap yapmadan, yalnızca bildikleriyle

**Sen:** hesap yapmadan cevapla: 9000'den 1 çıkar  
**Dal:** Tamam, artık hesap yapmadan yalnızca bildiklerimle cevaplayacağım. Bilmediğimde “bilmiyorum” diyeceğim.  
9.000 − 1: bilmiyorum. Bu işlem için kendi icat ettiğim çıkarma yöntemi var ama henüz yeterince sınanmadı (0 doğru sonuç); hesap kapalıyken ona güvenmiyorum. Hesaba izin verirsen önce sınarım.

**Sen:** artık hesaplayabilirsin  
**Dal:** Tamam, gerektiğinde hesaplayabilirim; hesapladığımı da hafızama yazarım.

> *[Sahne: 20 sıradan çarpma ve çıkarma sorusu soruldu; icat edilen yöntemler bu sorularda doğrulayıcıyla sınandı.]*

**Sen:** hesap yapmadan cevapla  
**Dal:** Tamam, artık hesap yapmadan yalnızca bildiklerimle cevaplayacağım. Bilmediğimde “bilmiyorum” diyeceğim.

**Sen:** 98765 çarpı 4321  
**Dal:** 98.765 × 4.321 = 426.763.565  (bildiğim bir yöntemle, hesap yapmadan)

**Sen:** nasıl buldun?  
**Dal:** Hesap yapmadım: soruyu kendi icat ettiğim çarpma yöntemiyle (fold[f1](map[f2](shift(outer[T*](A, B))))) rakam tablosundaki küçük olgulara indirdim. Bu yöntem şimdiye kadar 3 kez doğru, 0 kez yanlış çıktı; durumu “etkin”.

**Sen:** emin misin?  
**Dal:** Eminim: yöntemim 3 kez doğru, 0 kez yanlış çıktı (durumu “etkin”; doğruluk oranı için alt sınır %44).

**Sen:** nereden biliyorsun?  
**Dal:** Bunu kendi icat ettiğim bir yöntemden biliyorum.

**Sen:** 1000 bölü 8  
**Dal:** 1.000 ÷ 8: bilmiyorum. Hafızamda yok, bu soruya uyan bir yöntemim de yok; hesap yapmam da şu an kapalı.


## Bozuk bir olguyu bulup onarmak

> *[Sahne: hafızadaki 7 × 8 olgusu kasıtlı olarak 57'ye bozuldu. Hesap hâlâ kapalı.]*

**Sen:** 78 çarpı 7  
**Dal:** 78 × 7 = 547  (bildiğim bir yöntemle, hesap yapmadan)

**Sen:** yanlış, 546 olmalı  
**Dal:** Haklısın: 78 × 7 = 546. Hata yöntemde değil, hafızamdaki bozuk bir olgudaydı (7 × 8 = 57 olarak kayıtlıydı); onardım ve ona dayanan 1 dalı şüpheli işaretledim, onlar yeniden sınanana kadar güvenmeyeceğim. Doğrusunu hafızama yazdım.

**Sen:** 78 çarpı 7  
**Dal:** 78 × 7 = 546  (hafızadan)


## Yeni bir işlem öğretmek

**Sen:** artık hesaplayabilirsin  
**Dal:** Tamam, gerektiğinde hesaplayabilirim; hesapladığımı da hafızama yazarım.

**Sen:** 3 # 4 = 15  
**Dal:** Tamam, öğrendim: 3 # 4 = 15. (“#” için bildiğim 1 olgu var.)

**Sen:** 2 # 5 = 12  
**Dal:** Tamam, öğrendim: 2 # 5 = 12. (“#” için bildiğim 2 olgu var.)

**Sen:** 5 # 6 kaç  
**Dal:** 5 # 6: bilmiyorum. “#” için bildiğim 2 olgu var ama bundan bir kural çıkaramadım. Kaç eder? Söylersen öğrenirim.

**Sen:** 35  
**Dal:** Tamam, öğrendim: 5 # 6 = 35. (“#” için bildiğim 3 olgu var.)

**Sen:** 4 # 2 = 12  
**Dal:** Tamam, öğrendim: 4 # 2 = 12. (“#” için bildiğim 4 olgu var.)

**Sen:** 6 # 3 = 24  
**Dal:** Tamam, öğrendim: 6 # 3 = 24. (“#” için bildiğim 5 olgu var.)  
Öğrettiklerinden bir kural çıkardım: a # b = a + a × b. Doğruysa 3 # 2 = 9 olmalı. Doğru mu?

**Sen:** evet  
**Dal:** Güzel, kaydettim. Kural 1 kez doğrulandı; 2 onay daha gelirse tahmin demeden kullanacağım.

**Sen:** 8 # 2 kaç  
**Dal:** Tahminim: 8 # 2 = 24. (a + a × b kuralına göre; bu kural henüz 1 kez doğrulandı.) Doğru mu?

**Sen:** nasıl buldun  
**Dal:** “#” için öğrettiğin 6 olgunun hepsini açıklayan en basit kuralı aradım: a + a × b. Bu kural henüz 1 kez doğrulandı; o yüzden “tahmin” dedim.

**Sen:** evet doğru  
**Dal:** Güzel, kaydettim. Kural 2 kez doğrulandı; 1 onay daha gelirse tahmin demeden kullanacağım.

**Sen:** 9 # 9 kaç  
**Dal:** Tahminim: 9 # 9 = 90. (a + a × b kuralına göre; bu kural henüz 2 kez doğrulandı.) Doğru mu?

**Sen:** evet  
**Dal:** Güzel. “#” için a + a × b kuralını 3 kez doğruladın; artık tahmin demeden kullanacağım (durumu “etkin”).

**Sen:** 10 # 3 kaç  
**Dal:** 10 # 3 = 40  (öğrettiklerinden çıkardığım a + a × b kuralıyla)


## Anlamadığını söylemek

**Sen:** bugün hava nasıl  
**Dal:** Bunu anlayamadım. Şimdilik hesap soruları ve cevaplarım hakkındaki soruları anlıyorum. Örnek: “on iki çarpı yedi kaç?”, “nasıl buldun?”, “ne yapabiliyorsun?”

**Sen:** on iki tane yedili grupta toplam kaç kişi var  
**Dal:** Bunu anlayamadım. Şimdilik hesap soruları ve cevaplarım hakkındaki soruları anlıyorum. Örnek: “on iki çarpı yedi kaç?”, “nasıl buldun?”, “ne yapabiliyorsun?”

**Sen:** karekök 16  
**Dal:** Bunu anlayamadım (karekök henüz bilmediğim bir işlem). Şimdilik hesap soruları ve cevaplarım hakkındaki soruları anlıyorum. Örnek: “on iki çarpı yedi kaç?”, “nasıl buldun?”, “ne yapabiliyorsun?”

**Sen:** ne yapabiliyorsun  
**Dal:** Şunları yapabilirim:  
• Dört işlem ve üs: “12 artı 7”, “1000'den 1 çıkar”, “48'i 6'ya böl”, “(3+4)*5”, “9'un karesi”, “bunu 3 ile çarp”. Sayıları yazıyla da yazabilirsin.  
• Cevabımı açıklarım: “nasıl buldun?”, “emin misin?”, “nereden biliyorsun?”.  
• Yanlışsam söyle: “yanlış, 56 olmalı”. Kontrol eder, haklıysan hatamı onarırım.  
• Kendi işlemini öğret: “3 # 4 = 15”. Yeterince örnekten kural çıkarırım.  
• “hesap yapmadan cevapla”: yalnızca bildiklerimle cevaplarım.  
• “kendi yöntemini bul”: toplama, çıkarma, çarpma yöntemlerini kendim icat ederim.  
  
Hafızamda 379 olgu var; yöntemlerim: çarpma (kendi icadım, 3 doğru / 0 yanlış), çıkarma (kendi icadım, 3 doğru / 0 yanlış).  
Bana öğrettiğin işlemler: #.  
Hesap yapmam şu an açık.

**Sen:** kimsin  
**Dal:** Ben Dal. Bilgiyi açık “dallar” halinde tutan bir akıl yürütme sistemiyim: her bilginin nerede geçerli olduğu, kaç kez doğrulandığı ve nereden geldiği kayıtlı. Şimdilik aritmetik biliyorum. Hesapladığımı hatırlarım, bildiklerimden yöntem çıkarırım, emin olmadığımda söylerim. Bir dil modeli değilim; anlamadığım cümleyi uydurmam.

