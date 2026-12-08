# Windows'ta kurulum ve Vikipedi derlemi

Komutlar **PowerShell** içindir (Başlat menüsünde "PowerShell" yaz). Klasör yolları örnektir; kendi
düzenine göre değiştirebilirsin.

## 1. Python

PowerShell'de:

```powershell
python --version
```

**3.11 ya da daha yeni** bir sürüm görmelisin. Python yoksa ya da eskiyse python.org'dan indirip
kurarken **"Add python.exe to PATH"** kutusunu işaretle, sonra PowerShell'i kapatıp yeniden aç.

## 2. Projeyi yerleştir

`dal.zip`'i `D:\dal\proje\` klasörüne aç. İçinde `D:\dal\proje\dal\` klasörü (README.md'nin
bulunduğu yer) olmalı.

## 3. Sanal ortam ve kurulum

```powershell
cd D:\dal\proje\dal
python -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -e ".[dev]"
```

Kurulumun doğru olduğunu görmek için (birkaç dakika sürer; PyTorch ve Rust modülü kurulu
olmadığı için bazı testler "atlandı" görünür, bu normal):

```powershell
.\.venv\Scripts\python -m pytest -q
```

> Sanal ortamı "etkinleştirmeye" gerek yok; komutları hep `.\.venv\Scripts\python` ile
> çalıştırıyoruz. Böylece PowerShell'in betik izni ayarlarıyla uğraşmazsın.

## 4. Vikipedi dökümünü işle

İndirdiğin dosyanın `D:\dal\veri\ham\trwiki-latest-pages-articles.xml.bz2` olduğunu varsayıyorum.
**Dosyayı açma**; hat onu sıkıştırılmış haliyle okur.

Önce küçük bir denemeyle her şeyin çalıştığını gör (ilk 2.000 makale, bir iki dakika):

```powershell
.\.venv\Scripts\python -m dal.derlem hazirla D:\dal\veri\ham\trwiki-latest-pages-articles.xml.bz2 --cikti D:\dal\veri\derlem-deneme --en-cok 2000
```

Sonra asıl çalıştırma (tüm makaleler; bilgisayarına göre 10–60 dakika):

```powershell
.\.venv\Scripts\python -m dal.derlem hazirla D:\dal\veri\ham\trwiki-latest-pages-articles.xml.bz2 --cikti D:\dal\veri\derlem
```

İstersen indirmenin bozuk olmadığını da denetletebilirsin: döküm klasöründeki
`sha1sums-trwiki-…-pages-articles.xml.bz2.txt` dosyasını indirip `--sha1 <o dosyanın yolu>` ekle.

## 5. Çıkanlar

`D:\dal\veri\derlem\` içinde:

| dosya | ne |
|---|---|
| `parca-00000.jsonl.gz` … | temiz metin; her satır bir makale |
| `kaynak.json` | nereden geldiği, lisansı (CC BY-SA 4.0), tarih, sayılar |
| `rapor.md` | sayılar, kalite ölçüleri, rastgele 12 örnek paragraf |

**Bana yalnızca `rapor.md`'yi gönder** (içeriğini kopyalayıp yapıştırman yeterli). Derlemin
kendisine ihtiyacım yok. Rapordaki örnek paragraflar ve "olağandışı karakterler" tablosu,
temizliğin gerçek veride doğru çalışıp çalışmadığını gösterecek.

## Sorun çıkarsa

Hata mesajının son 20–30 satırını kopyalayıp gönder. İlk çalıştırmada gerçek dökümde benim
örnek dökümümde olmayan bir durum çıkabilir; bu beklenen bir şey.
