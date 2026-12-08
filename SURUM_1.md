# Arboris 1.0 hedefi (TR)

*İngilizcesi aşağıda · English version below.*

Arboris şu an **0.1 (alfa öncesi)**. Bu belge, **1.0 diyebilmek için neyin tamamlanmış olması
gerektiğini** önceden ve ölçülebilir biçimde yazar. Amaç, hedefin yolda gevşetilmemesi ve
ilerlemenin herkes tarafından görülebilmesidir.

**Kimlik:** *Arboris, gizli mühendislik ve araştırma işlerinin kanıtlı, yerel asistanı.*
1.0, bu cümlenin gerçekten doğru olduğu ilk sürümdür.

## Kurallar (TR)

1. **Ölçülmeyen koşul tamamlanmış sayılmaz.** Her koşulun bir sınavı ya da komutu vardır. Sonuç
   `docs/olcumler/` klasörüne tarihiyle yazılır.
2. **Sınavlar görülmemiş veriyle yapılır.** Sınav soruları eğitimde ve geliştirme sırasında
   kullanılmaz. Bir sınav sızarsa yenisi yazılır ve o koşul yeniden ölçülür.
3. **Eşikler bu belgeye girdikten sonra düşürülmez.** Bir eşik gerçekçi değilse değişiklik açıkça
   yazılır, gerekçesiyle ve tarihiyle (aşağıdaki "Değişiklik kaydı").
4. **Sürüm numarası yalnızca bir ara hedefin bütün koşulları sağlanınca artar.** `dal-proje-vNN`
   paket numaraları sürüm değildir.
5. Değişmez kurallar 1.0'da da geçerlidir: Arboris'in içinde başkasının eğittiği model ya da model
   çıktısı yoktur; kullanıcı verisi bilgisayardan çıkmaz (kullanıcının bilerek açtığı "İnternetli sohbet"
   penceresinde giden tek şey isteğin konusudur); yasak değil uyarı.

## 1.0 koşulları (TR)

Durum: ✓ tamamlandı · ◐ kısmen var, ölçülmedi ya da eşik tutmuyor · ○ henüz yok

### A. Derdini anlar: en kritik parça (TR)

| # | Koşul | Eşik | Durum |
|---|---|---|---|
| A1 | Anlama sınavı (kullanıcının gerçek mesajları, kendi işaretleri) | En az 300 işaretli mesajda **%85+** doğru anlama | ◐ sınav var, model yok |
| A2 | Aynı sınav İngilizce mesajlarla | En az 100 işaretli mesajda **%75+** | ○ |
| A3 | Uzun istekler: "anladıklarım" listesi | 50 uzun istekten **40+** tanesinde liste en fazla 1 düzeltmeyle onaylanır | ◐ döngü var, ölçülmedi |
| A4 | Belirsiz istekte tahmin etmez, sorar | 100 belirsiz istekten **90+** tanesinde soru sorar | ◐ |
| A5 | Anlamayı Arboris'in **kendi** modeli yapar (kurallar yalnızca yedek) | Kendi modeli A1'de kural sistemini en az 15 puan geçer | ○ |

### B. Yazar (TR)

| # | Koşul | Eşik | Durum |
|---|---|---|---|
| B1 | Kendi dil modeli, yalnızca insan yazımı ve açık lisanslı veriyle eğitilmiş | En az 350 milyon parametre; veri listesi ve lisansları belgede | ◐ küçük söz modeli var |
| B2 | Yazının anlaşılır ve doğal olması | 100 cevaplık kör değerlendirmede **%80+** "anlaşılır ve doğal" | ○ |
| B3 | Uydurmaz | 200 bilgi sorusunda kaynaksız kesin iddia oranı **%2'nin altında**; bilmediğinde "bilmiyorum" der | ◐ |
| B4 | Türkçe ve İngilizce yazar | B2 her iki dilde ayrı ayrı sağlanır (İngilizce eşik %70) | ○ |

### C. Yazılım (TR)

| # | Koşul | Eşik | Durum |
|---|---|---|---|
| C1 | Türkçe program istekleri sınavı (30 istek, hesap makinesi dahil) | **20+** istek çalışan ve testten geçen programla cevaplanır | ○ |
| C2 | Aynı sınavın İngilizcesi | **15+** | ○ |
| C3 | Kod modeli sınavı (109 görev, gizli testler) | Doğrulamalı çözüm oranı **%40+** | ◐ sınav var |
| C4 | Yapamadığında söyler | Uydurma, çalışmayan kodu "çalışıyor" diye vermek: **0** | ◐ |
| C5 | Kod açıklama: "bu satır ne yapar" | İddialar programı çalıştırarak doğrulanır; doğrulanamayan açıkça işaretlenir | ◐ |

### D. Matematik, fizik, bilim (TR)

| # | Koşul | Eşik | Durum |
|---|---|---|---|
| D1 | Hesap | Desteklenen her işlemde **%100** doğru, adımları gösterilir | ✓ |
| D2 | Matematik problemleri (lise ve üniversite giriş düzeyi, 100 soru) | **%70+** doğru, her adım doğrulanmış | ○ |
| D3 | Fizik soruları (kinematik, enerji, devre, 50 soru) | **%70+** doğru, birimleri ve formülün kaynağıyla | ○ |
| D4 | Deney verisinden yasa keşfi (G1) | 6 senaryonun **5+** tanesinde yasa bulunur, 200 yeni ölçümde hata %1'den az | ◐ deney var |
| D5 | Kullanıcının kendi ölçümleri (CSV) | Aynı yöntem kullanıcı verisinde çalışır; bulduğu ilişkiyi ve güvenini söyler | ○ |

### E. Kanıt ve şeffaflık (TR)

| # | Koşul | Eşik | Durum |
|---|---|---|---|
| E1 | "Nasıl buldun?" | Her cevap türünde çalışır, iki dilde | ◐ İngilizcesi kısmen |
| E2 | Dal haritası: bildiği her şey görülebilir, silinebilir | Var | ✓ |
| E3 | Belgelerden kaynak gösterme (PDF, Word, metin) | Kaynaklı cevaplarda paragraf düzeyinde kaynak | ◐ |
| E4 | Katkı paylaşımı: ne gönderildiği okunabilir, gelen katkılar yeniden sınanır | Var | ✓ |

### F. Gizlilik ve güvenilirlik (TR)

| # | Koşul | Eşik | Durum |
|---|---|---|---|
| F1 | Çalışırken dışarı bağlantı yok | Ağ kapalıyken bütün özellikler çalışır; bunu sınayan otomatik test | ◐ |
| F2 | Hafıza bozulmaz | Yedek, kurtarma ve biçim geçişi testleri; 30 günlük kullanımda kayıp yok | ◐ |
| F3 | Gizli proje dosyaları hiçbir pakete, katkıya ya da günlüğe sızmaz | Otomatik tarama testi | ◐ |

### G. Kullanılabilirlik (TR)

| # | Koşul | Eşik | Durum |
|---|---|---|---|
| G1 | Kurulum | Temiz bir Windows bilgisayarda tek kurulumla **15 dakikadan kısa** | ○ |
| G2 | Donanım | 8 GB ekran kartında cevaplar ortalama **10 saniyenin altında**; ekran kartı yoksa yavaş da olsa çalışır | ○ |
| G3 | Arayüz dili | Türkçe / İngilizce, ilk açılışta sorulur | ✓ |
| G4 | Belgeler | Kullanım kılavuzu iki dilde | ○ |
| G5 | Dış deneme | En az 3 kişi 2 hafta kullanır; bildirdikleri kritik hata kalmaz | ○ |
| G6 | Denetim | `python -m dal.denetim` geçer | ✓ |

**1.0 = yukarıdaki bütün satırlar ✓.**

## 1.0'da olmayacaklar (TR)

Bunlar bilerek dışarıda bırakılır; 1.0'ın başarısı bunlarla ölçülmez:

- Her konuda ChatGPT düzeyinde genel sohbet.
- İnternetten arama, görüntü, ses.
- Bulutta çalışan sürüm. (Eğitim için kiralık kart kullanılabilir; kullanım yine evde, yereldir.)

## Ara hedefler (TR)

Her ara hedef bir sürüm numarasıdır; koşulları sağlanınca numara artar.

| Sürüm | Ne tamamlanmış olur |
|---|---|
| **0.2** | Derlemler hazır (Türkçe ve İngilizce); iki dilli bölücü; anlama sınavında 100+ işaretli mesaj; A3 ve A4 ölçülmüş |
| **0.3** | Evde eğitilen ~100 milyonluk anlama modeli; A1'de kural sistemini geçer (A5'in ilk adımı) |
| **0.4** | Python aşaması: C1'de 15+, C4 = 0; kod modeli sınavının ilk sonucu raporlanmış |
| **0.5** | 350 milyonluk model (B1; evdeki kartta haftalarca ya da kiralık kartla); B2 ve B3 ilk kez ölçülmüş |
| **0.6** | Doğrulamalı matematik ve fizik cevapları; D2 ve D3 ilk ölçüm; D5 çalışır |
| **0.7** | Büyük model (hedef ~1 milyar); A1 %80+, B2 %70+ |
| **0.8** | Kurulum paketi (G1, G2); kullanım kılavuzu; dış deneme başlar (beta) |
| **0.9** | Sürüm adayı: bütün koşullar ölçülmüş; yalnızca eşiği tutmayanlar üzerinde çalışılır |
| **1.0** | Bütün koşullar ✓ |

Bu sıra kesin değildir; ancak bir ara hedefin koşulları atlanarak sonrakine geçilmez.

## Değişiklik kaydı (TR)

- 2026-12-06: belge yazıldı.
- 2026-12-06: 0.5'teki 350M model evdeki kartta da eğitilebilir (eşik değişmedi; yalnızca nerede eğitileceği).
- 2026-12-07: **Tampon model (geçici istisna).** Kendi model hazır olana kadar açık lisanslı bir model, yerelde,
  yalnızca anlama ve sohbet katmanı olarak kullanılabilir (`src/dal/tampon`): bilgi vermez, hafızaya yazamaz,
  yazdıkları eğitim verisi olmaz, her cevapta etiketlidir. A1 ve B2 eşikleri kendi modelle geçildiğinde kaldırılır.
  **1.0'da tampon olmaz:** 5. kural aynen geçerlidir ve A1, B2 kendi modelle ölçülür.
- 2026-12-08: Tamponun işe yarayan çevirilerinden, cümle ezberlenmeden, yalnızca **anlama kuralları** (dolgu
  sözcük, ek, eş anlam) öğrenilebilir (proje sahibinin kararı): "tampon önerisi" etiketiyle ayrı durur, silinebilir,
  A1/B2 ölçümünde kullanılmaz. Tampon çıkarken bu kuralların kalıp kalmayacağına o gün karar verilir. Eşikler
  değişmedi.
- 2026-12-08: "Kullanıcı verisi bilgisayardan çıkmaz" kuralına tek istisna (proje sahibinin kararı): kullanıcının
  bilerek açtığı ayrı **İnternetli sohbet** penceresi. Yalnızca bilinen kaynaklara (Vikipedi, Python belgeleri) ve
  kullanıcının yazdığı adrese bağlanır, her bağlantıyı gösterir; giden tek şey isteğin konusudur. İnternetten gelen
  bilgi kopyalanmaz: yalnızca Arboris'in kendi kum havuzunda sınayıp tuttuğu öğrenilir. Ana pencere çevrimdışıdır.
  Eşikler değişmedi.
- 2026-12-08: Kuralların kapsamı netleşti (proje sahibinin kararı): bu belgedeki kurallar **resmî** Arboris
  içindir (projenin yayınladığı paket ve eğittiği modeller). Kullanıcılar kendi bilgisayarlarında topluluk
  modellerini kullanabilir; bunlar uyarıyla eklenir, cevaplarında etiketlenir, resmî Arboris'e ve eğitimine
  girmez ve 1.0 koşullarının hiçbirinde ölçüme katılmaz. Eşikler değişmedi.

---

# Arboris 1.0 goal (ENG)

Arboris is currently **0.1 (pre-alpha)**. This document states in advance, and in measurable terms,
**what must be finished before it can be called 1.0**. The point is that the goal isn't loosened along
the way and that anyone can see the progress.

**Identity:** *Arboris is the evidence-backed, local assistant for private engineering and research work.*
1.0 is the first version for which that sentence is actually true.

## Rules (ENG)

1. **A condition that hasn't been measured isn't done.** Every condition has an exam or a command.
   Results are written, with their date, to `docs/olcumler/`.
2. **Exams use unseen data.** Exam questions are never used in training or during development. If an
   exam leaks, a new one is written and the condition is measured again.
3. **Thresholds are not lowered once they are in this document.** If a threshold proves unrealistic,
   the change is written down openly, with the reason and the date ("Change log" below).
4. **The version number only goes up when every condition of a milestone is met.** `dal-proje-vNN`
   package numbers are not versions.
5. The fixed rules still hold at 1.0: no model trained by someone else and no model output inside
   Arboris; user data never leaves the computer (in the "Chat with internet" window, which the user opens
   knowingly, only the topic of the request leaves); warnings, not prohibitions.

## 1.0 conditions (ENG)

Status: ✓ done · ◐ partly there, not measured, or below threshold · ○ not yet

### A. Understands what you mean: the most critical part (ENG)

| # | Condition | Threshold | Status |
|---|---|---|---|
| A1 | Understanding exam (the user's real messages, their own marks) | **85%+** understood correctly on at least 300 marked messages | ◐ exam exists, no model |
| A2 | The same exam with English messages | **75%+** on at least 100 marked messages | ○ |
| A3 | Long requests: the "what I understood" list | Of 50 long requests, **40+** lists approved with at most 1 correction | ◐ loop exists, not measured |
| A4 | Asks instead of guessing when a request is ambiguous | Asks in **90+** of 100 ambiguous requests | ◐ |
| A5 | Understanding is done by Arboris's **own** model (rules only as fallback) | Own model beats the rule system on A1 by at least 15 points | ○ |

### B. Writes (ENG)

| # | Condition | Threshold | Status |
|---|---|---|---|
| B1 | Own language model, trained only on human-written, openly licensed data | At least 350M parameters; data list and licences documented | ◐ small model exists |
| B2 | Writing is clear and natural | **80%+** "clear and natural" in a blind review of 100 answers | ○ |
| B3 | Doesn't make things up | Unsourced definite claims under **2%** on 200 factual questions; says "I don't know" when it doesn't | ◐ |
| B4 | Writes in Turkish and English | B2 met in each language separately (English threshold 70%) | ○ |

### C. Software (ENG)

| # | Condition | Threshold | Status |
|---|---|---|---|
| C1 | Turkish program-request exam (30 requests, including a calculator) | **20+** answered with a working program that passes its tests | ○ |
| C2 | The same exam in English | **15+** | ○ |
| C3 | Code-model exam (109 tasks, hidden tests) | Verified solve rate **40%+** | ◐ exam exists |
| C4 | Says when it can't | Giving non-working code as "working": **0** | ◐ |
| C5 | Code explanation: "what does this line do" | Claims verified by running the program; unverifiable ones clearly marked | ◐ |

### D. Mathematics, physics, science (ENG)

| # | Condition | Threshold | Status |
|---|---|---|---|
| D1 | Calculation | **100%** correct on every supported operation, with steps shown | ✓ |
| D2 | Math problems (high-school and university-entrance level, 100 questions) | **70%+** correct, every step verified | ○ |
| D3 | Physics questions (kinematics, energy, circuits, 50 questions) | **70%+** correct, with units and the source of the formula | ○ |
| D4 | Discovering laws from experimental data (G1) | Law found in **5+** of 6 scenarios, error under 1% on 200 new measurements | ◐ experiment exists |
| D5 | The user's own measurements (CSV) | The same method works on user data; reports the relation and its confidence | ○ |

### E. Evidence and transparency (ENG)

| # | Condition | Threshold | Status |
|---|---|---|---|
| E1 | "How did you find it?" | Works for every answer type, in both languages | ◐ English partial |
| E2 | Branch map: everything it knows can be seen and deleted | Exists | ✓ |
| E3 | Citing documents (PDF, Word, text) | Paragraph-level sources in sourced answers | ◐ |
| E4 | Contributions: what is sent is readable; incoming ones are re-checked | Exists | ✓ |

### F. Privacy and reliability (ENG)

| # | Condition | Threshold | Status |
|---|---|---|---|
| F1 | No outgoing connections while running | Every feature works with the network off; an automatic test checks it | ◐ |
| F2 | Memory doesn't get corrupted | Backup, recovery and format-migration tests; no loss over 30 days of use | ◐ |
| F3 | Private project files never leak into packages, contributions or logs | Automatic scanning test | ◐ |

### G. Usability (ENG)

| # | Condition | Threshold | Status |
|---|---|---|---|
| G1 | Installation | Under **15 minutes** with a single installer on a clean Windows computer | ○ |
| G2 | Hardware | Average answer under **10 seconds** on an 8 GB graphics card; works (slowly) without one | ○ |
| G3 | Interface language | Turkish / English, asked on first start | ✓ |
| G4 | Documentation | User guide in both languages | ○ |
| G5 | Outside testing | At least 3 people use it for 2 weeks; no critical bug they report remains | ○ |
| G6 | Audit | `python -m dal.denetim` passes | ✓ |

**1.0 = every row above is ✓.**

## Not in 1.0 (ENG)

Deliberately left out; 1.0 is not judged by these:

- ChatGPT-level general conversation on every topic.
- Web search, images, voice.
- A cloud-hosted version. (Rented GPUs may be used for training; use stays at home, local.)

## Milestones (ENG)

Each milestone is a version number; it goes up when its conditions are met.

| Version | What is done |
|---|---|
| **0.2** | Corpora ready (Turkish and English); bilingual tokenizer; 100+ marked messages in the understanding exam; A3 and A4 measured |
| **0.3** | ~100M understanding model trained at home; beats the rule system on A1 (first step of A5) |
| **0.4** | Python stage: 15+ on C1, C4 = 0; first code-model exam result reported |
| **0.5** | 350M model (B1; for weeks on the home GPU, or on rented GPUs); B2 and B3 measured for the first time |
| **0.6** | Verified math and physics answers; first D2 and D3 measurements; D5 works |
| **0.7** | Large model (target ~1B); A1 80%+, B2 70%+ |
| **0.8** | Installer (G1, G2); user guide; outside testing begins (beta) |
| **0.9** | Release candidate: every condition measured; work only on those below threshold |
| **1.0** | Every condition ✓ |

The order isn't fixed, but no milestone is skipped over with its conditions unmet.

## Change log (ENG)

- 2026-12-06: document written.
- 2026-12-06: the 350M model of 0.5 may also be trained on the home GPU (no threshold changed; only where it is trained).
- 2026-12-07: **Buffer model (temporary exception).** Until the own model is ready, an openly licensed model may be used
  locally, only as an understanding and conversation layer (`src/dal/tampon`): it gives no facts, can't write to
  memory, what it writes is never training data, and every answer is labelled. It is removed once the own model passes
  A1 and B2. **1.0 contains no buffer model:** rule 5 holds as written and A1, B2 are measured with the own model.
- 2026-12-08: from the buffer model's rewrites that worked, without memorising sentences, only **rules of
  understanding** (filler word, suffix, synonym) may be learned (the project owner's decision): they are kept apart
  with the label "buffer model suggestion", can be deleted, and are not used in the A1/B2 measurements. Whether these
  rules stay is decided when the buffer model is removed. No threshold changed.
- 2026-12-08: one exception to "user data never leaves the computer" (the project owner's decision): the separate
  **Chat with internet** window, which the user opens knowingly. It connects only to known sources (Wikipedia, the
  Python documentation) and to an address the user writes, and shows every connection; only the topic of the request
  leaves. Nothing from the internet is copied: Arboris learns only what it has tested in its own sandbox and found to
  match. The main window stays offline. No threshold changed.
- 2026-12-08: the scope of the rules was clarified (the project owner's decision): the rules in this document
  are for **official** Arboris (the package the project publishes and the models it trains). Users may use
  community models on their own computers; these are added with a warning, labelled in their answers, never
  enter official Arboris or its training, and take no part in measuring any 1.0 condition. No threshold changed.
