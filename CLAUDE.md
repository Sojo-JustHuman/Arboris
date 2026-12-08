# Dal — Claude Code için çalışma notları

Bu dosyayı Claude Code her oturumun başında okur. Projenin sahibi Akif; Türkçe konuşur.
Cevaplarını ve raporlarını **Türkçe** yaz.

## Proje

Dal, yerel çalışan, kanıtı olmayan söz söylemeyen ve çalıştıkça öğrenen bir yapay zekâ.
Ana alanları yazılım, matematik ve bilim; Türkçe konuşur. Ayrıntılar `README.md` dosyasında.

**Değişmez kurallar:**

- Dal'ın içinde başkasının eğittiği hiçbir model ya da model çıktısı olmaz. Başka bir yapay
  zekânın (Claude dahil) ürettiği metinle Dal eğitilmez. Tek ve geçici istisna: `src/dal/tampon`
  (yerel tampon sohbet modeli; kuralları `AGENTS.md`'de). Ona dokunan bir görev gelmedikçe başka yerde
  model kullanılmaz.
- Kullanıcı verisi yereldir, hiçbir yere gönderilmez. Tek istisna kullanıcının bilerek açtığı
  "İnternetli sohbet" penceresi (`src/dal/internet`; kuralları `AGENTS.md`'de).
- Kısıtlama değil şeffaflık: yasak yerine uyarı, kullanıcıya karşı değil kullanıcı için.

## Çalışma düzeni: görevler sohbetten gelir

Tasarım ve kod değişiklikleri Akif'in claude.ai'deki "Dal" sohbetinde yapılıyor. Oradan sana
**görev metni** gelir. Görev metninin dediğini yap, fazlasını yapma:

- **Kodu kendiliğinden değiştirme.** Kodun asıl kopyası sohbet tarafında; senin yaptığın
  değişiklik bir sonraki sürümde kaybolur. Bir hata görürsen düzeltme, rapora yaz.
- Yeni sürümler zip olarak gelir; görev metni hangi zip'in nereye açılacağını söyler.
- Verilere (`D:\dal\veri`) ve modellere (`D:\dal\modeller`) yalnızca görev metni isterse
  yazılır. Hiçbir şeyi silme.

## Klasörler

- Proje (bu klasör): komutlar buradan çalıştırılır; Python ortamı `.\.venv`.
- `D:\dal\veri\ham`: Vikipedi dökümleri. `D:\dal\veri\konusma`: konuşma derlemi.
  `D:\dal\veri\sohbet`: Akif'in öğretme kayıtları (çok değerli, dokunma).
- `D:\dal\modeller`: eğitilmiş modeller (`onegitim`, `bolucu`, `soz`).

## Uzun işler

Derlem kurma ve eğitim saatler sürer. Bu yüzden:

1. Uzun komutu **arka planda** başlat ve çıktısını bir günlük dosyasına yaz.
2. Belirli aralıklarla günlüğün son satırlarına bak. İlerleme satırı uzun süre değişmezse
   takılmış olabilir; bunu rapora yaz.
3. Bir adım hata verirse sonraki adıma geçme. Hatayı ve günlüğün son 30 satırını rapora yaz.
4. Söz eğitimi yarıda kalırsa aynı komut sonuna `--devam` eklenerek kaldığı yerden sürer.

## Denetim ve yol haritası

- Kurallar herkes için `AGENTS.md` dosyasında; sıradaki işler `YOL_HARITASI.md` dosyasında.
- Bir görevi bitirmeden önce `python -m dal.denetim` çalıştır; çıktısını rapora koy.
- Deneyler `~/.dal` klasörüne yazmaz; kendi çıktı klasörlerine yazar.

## Rapor

Her görevin sonunda `D:\dal\gorev-raporu.md` dosyasını yaz (öncekinin üzerine). İçinde:

- hangi adımlar yapıldı, her birinin süresi ve sonucu;
- görevin istediği dosyaların içeriği (ör. `soz-rapor.md`), **olduğu gibi**;
- görülen hatalar ve tuhaflıklar.

Sonra raporu panoya kopyala:

```powershell
Get-Content D:\dal\gorev-raporu.md -Encoding UTF8 | Set-Clipboard
```

Akif bu raporu sohbete yapıştırır; değerlendirmeyi ve sonraki adımı sohbet tarafı verir.
