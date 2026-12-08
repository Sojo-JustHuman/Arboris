# Rust çekirdeği

Python sürümü **referans uygulamadır**; Rust sandıkları onunla birebir aynı sonucu verir ve
bunu uyum testleriyle kanıtlar. Çalışma alanı (`rust/Cargo.toml`) beş sandık içerir:

| Sandık | Ne | Durum |
|---|---|---|
| `dal-invent` | Yapı taşı icadı: adım ifadesi evreni, adım kuralı araması, program değerlendirme, program araması, bütçe | **Tamam**, Python ile birebir uyumlu |
| `dal-invent-py` | `dal-invent` için PyO3 köprüsü (`dal_invent_rs` modülü) | **Tamam** |
| `dal-kod` | Kod çözücünün yorumlayıcısı: adayları toplu deneme, belirsizlik süzgeci | **Tamam**, Python ile birebir uyumlu |
| `dal-kod-py` | `dal-kod` için PyO3 köprüsü (`dal_kod_rs` modülü) | **Tamam** |
| `dal-expr` | Sınır ifade dili | Yarım: simgeleyici var; ayrıştırıcı, değerlendirici, kanonik gösterim yapılacak (14/445 vektör) |

```bash
cd rust
cargo test --workspace                 # Rust birim testleri (dal-expr uyumu henüz başarısız: yarım)
cargo clippy --workspace -- -D warnings

# Python modülünü derleyip kurmak:
pip install maturin
maturin build --release -m dal-invent-py/Cargo.toml -o dist
maturin build --release -m dal-kod-py/Cargo.toml -o dist
pip install dist/dal_invent_rs-*.whl dist/dal_kod_rs-*.whl
# Windows'ta Rust kurmadan: kisayollar/15-Rust-Kur.cmd (yayın sayfasındaki hazır tekerlekler)
```

Modül kuruluysa `dal.invent` onu kendiliğinden kullanır (`backend="auto"`); kurulu değilse
Python uygulamasıyla aynı sonuçları daha yavaş üretir. Rust kurmadan projeyi çalıştırmak mümkündür.

## dal-kod: kod çözücünün yorumlayıcısı

`dal-kod` kod çözücünün adayları kafada çalıştırmasını (`dal.kod.kesif.yorumla` ve `cozucu._dene`) birebir
yapar; `dal-kod-py` onu `dal_kod_rs` modülü olarak Python'a açar. Çözücü adayları partiler hâlinde gönderir;
Rust aynı sırayla, aynı kurallarla dener (aynı erken durma, aynı yakın aday kayıtları, aynı adım sınırı).
Belirsizlik denetiminde de örnekleri tutturan küçük adayları Rust süzer.

Rust'ın birebir yapamadığı adaylar **Python'a geri verilir** ve Python onları sıra sırasına göre kendisi
dener: `i64`'ü aşan sayılar (Python'un tam sayıları sınırsızdır) ve Python'un hazır yapıları (`py|…` taşları:
`sorted`, `str.upper`…; bunların anlamı Python'un kendisidir) ve ondalıklı sayılar (gerçek bölme `/` ya da
ondalıklı girdiler; Python'un ondalık sayı yazımı birebir taklit edilmez). Böylece sonuç her durumda aynıdır.

Uyum: `tests/test_kod_rust.py` aynı görevleri iki arka uçla çözer ve çözümün, deneme sayısının, ailenin,
yakın adayların (kod, tutan, imza, girdi, bulunan), belirsizlik uyarılarının ve kullanılan parçaların aynı
olduğunu sınar: bilinen 14 görev; parçalı, birleşik ve çözülemeyen görevler; metin girdili seçerek çözme
(hesap makinesi), Python yapı taşları ve i64'e sığmayan bir sayı. Arka uç `DAL_KOD_ARKA_UC` ile seçilir
(`auto`, `rust`, `python`).

Ölçüm (2 çekirdekli makine):

| | Python | Rust |
|---|---|---|
| Zor görev (135.000 aday + seçerek çözme) | 3,4 sn | 1,6 sn |
| 44 görev, birikimli | 7,7 sn | 4,6 sn |

Kalan sürenin çoğu artık aday üretmek ve JSON'a çevirmek (Python); aday üretimi de Rust'a taşınırsa fark
büyür.

## dal-invent: uyum

`tests/test_invent_rust.py` iki uygulamayı aynı girdilerle yan yana çalıştırır ve şunların
**aynı** olduğunu sınar (12 test):

- ifade evreni: aynı ifadeler, aynı sırayla, aynı boyutlarla (taban 2, 7, 10, 16; mod 7 tablosu);
- bütçeyle kesilen evren: aynı yerde durma;
- adım kuralı araması: aynı kural (taban 2, 10, 16; +, −, ×);
- program araması: aynı program, aynı denenen program sayısı, aynı `scan` deliği sayısı, aynı
  durma nedeni ve boyutu, boyut başına aynı yeni program sayıları; kütüphaneli ve kütüphanesiz;
- aday bütçesiyle durma;
- diskteki evren: yazma, okuma, tablo değişince geçersizleşme, bozuk dosyada yeniden kurma;
- uçtan uca icat döngüsü: iki arka uçta aynı programlar, aynı doğrulayıcı çağrısı sayısı.

Bu testler sırasında bulunan tek gerçek fark: bütçe dolduğunda yarım kalan boyutun sayımı.
Python sayıyordu, Rust saymıyordu; Rust düzeltildi.

## Ölçüm (`python bench/bench_invent.py`)

| | Python | Rust |
|---|---|---|
| İcat döngüsü (+, −, ×, ÷; onluk taban) | 5,07 sn | 0,26 sn |
| İfade evreni (13.695 ifade) | 1,67 sn | 0,07 sn |
| A3 dördüncü deneyinin tamamı | 48 sn | 8 sn |

Diskteki evren (`cache_dir`): okumak kurmaktan yalnızca 2–3 kat hızlı (10 düğümlük evren:
kur 1,4 sn, oku 0,6 sn) ve yer kaplıyor (aynı evren 237 MB). Rust evreni zaten hızlı kurduğu
için önbellek varsayılan olarak kapalı.

## Dikkat edilecek farklar

- Python tam sayıları sınırsızdır, Rust `i64` kullanır. Bu yüzden örnekler köprüden sayı olarak
  değil **rakam listesi** olarak geçer; ifade evrenindeki değerler küçüktür (`i16`).
- `lo`/`hi` Python'daki `%` ve `//` gibi tabana aşağı yuvarlar (`rem_euclid`, `div_euclid`).
- Kanonik gösterimde (dal-expr) ondalık sayılar Python `repr` biçimindedir: `2.0`, `0.5`, `1e+20`.
- Simge konumları bayt değil, karakter cinsindendir (Türkçe karakterler için önemli).

## dal-expr uyum vektörleri

`dal-expr/tests/vectors.json` Python referansından üretilir:

```bash
python tools/export_conformance.py > rust/dal-expr/tests/vectors.json
```
