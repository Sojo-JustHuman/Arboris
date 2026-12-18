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

## Çalışma düzeni (2026-12-18'den beri)

Tasarım ve kod doğrudan Claude Code oturumunda, Akif'le konuşarak yapılır. (Eskiden kod claude.ai'deki
sohbette yazılıyor, buraya yalnızca görev metni geliyordu; o düzen bitti.)

- **Kodu sen yazarsın.** Asıl kopya GitHub'daki `claude/cool-pasteur-yz6h6q` dalıdır; iş bitince oraya
  gönderilir, **ana dala değil**. Yerel çalışma kopyası `D:\dal\proje\dal-gelistirme`.
- **Kurulu kopyaya dokunma:** `D:\dal\proje\dal` Akif'in kullandığı Arboris'tir. Yalnızca Akif, zip'i
  `6-Guncelle.cmd` ile kurunca değişir.
- **Her paket zip olarak da verilir:** `dal-proje-vNN.M.zip`, Akif'in `Downloads` klasörüne (`6-Guncelle.cmd`
  oraya bakar). Zip dalın son kaydından üretilir: `git -c core.autocrlf=false archive --prefix=dal/`.
- İstenen işi yap. İş dışı bir hata görürsen söyle; büyükse önce sor.
- Sıradaki işler ve oturum günlüğü `docs/ANLADIKLARIM.md` 21. ve sonraki bölümlerde; her oturumun sonunda
  güncellenir.
- Verilere (`D:\dal\veri`) ve modellere (`D:\dal\modeller`) yalnızca Akif isterse yazılır. Sınav setleri
  geliştirmede kullanılmaz. Hiçbir şeyi silme.

## Klasörler

- `D:\dal\proje\dal-gelistirme`: geliştirme kopyası; komutlar buradan çalıştırılır. `dal` paketi kurulu
  kopyaya bağlı olduğu için önce `$env:PYTHONPATH = "src"` gerekir, yoksa eski kod sınanır.
- `D:\dal\proje\dal`: kurulu kopya (Python ortamı `.\.venv`).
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

Rapor doğrudan sohbette verilir: ne yapıldı, önce/sonra ölçümü, denetim ve K0 sonucu, başarısız olan ya da
sınanamayan ne varsa. (Eski düzendeki `D:\dal\gorev-raporu.md` ve pano adımı artık gerekmez.)
