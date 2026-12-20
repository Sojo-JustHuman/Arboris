# Arboris'in içi: tek sayfalık rehber

**Türkçe** · [English](#inside-arboris-a-one-page-guide)

Bu sayfa kodu kurcalamak isteyenler için. Bir görev listesi değil: al, boz, kendininkini yap.

## Fikir

Alışılmış bir yapay zekâda bilgi modelin içinde dağınık durur; hangi bilginin nereden geldiği görünmez. Arboris'te
her bilgi ayrı bir **dal**dır: ne dediği, nerede geçerli olduğu, nereden geldiği ve kaç kez sınandığı yazılıdır.
Yanlışsa tek başına silinir. Kanıt yoksa Arboris "bilmiyorum" der.

## Beş dakikada dene

```bash
pip install -e ".[dev]"
python -m dal.arayuz
```

Çekirdeği tek başına da kullanabilirsin. Aşağıda kuralı senin koyduğun küçük bir dünya var; hafıza, sınır ve
kanıt hazır gelir:

```python
from dal.dunya import Dunya, Islem, kur
from dal.interfaces import Question

saat = Dunya("saat", "saat", {"sonra": Islem("sonra", lambda a, b: (a + b) % 24,
                                             tanimli="b >= 0", sinir_mesaji="geriye gidemem")})
hat = kur(saat).hat
for soru in [(22, 5), (22, 5), (22, -1)]:
    cevap = hat.solve(Question("saat", "sonra", soru))
    print(cevap.value, cevap.method.value)
```

```text
3 calistirma
3 hafiza
None sinir
```

İlk soruyu hesapladı, ikincisini hafızasından söyledi, üçüncüsünü hesaplamadan geri çevirdi.

## Bir mesajın yolu

```text
sen yazarsın
   │
arayuz/sunucu.py      mesajı alır, konuşmayı saklar
   │
dil/sohbet.py         ne istendiğine karar verir
   │
   ├─ hesap     → pipeline/pipeline.py   önce hafıza, sonra kural, en son gerçek hesap
   ├─ program   → kod/cozucu.py          örneklerden kurar, gerçek Python'da sınar
   ├─ bilgi     → bilgi/cevap.py         kaynakta arar, kaynağını gösterir
   └─ anlamadı  → ozellikler/            eklenen özelliklere sorar; yoksa "anlamadım"
   │
core/store.py         öğrenilen yeni dalı, kanıtıyla birlikte yazar
```

## Neyi değiştirmek istiyorsun?

Yollar `src/dal/` içindedir. Tablodaki testlerin her biri bir dizüstünde 1-15 saniye sürer.

| İstediğin | Baktığın yer | Çalıştırdığın test |
|---|---|---|
| Yeni bir özellik eklemek (en kolayı) | `ozellikler/_sablon.py` | `tests/test_ozellikler.py` |
| Kendi kurallı dünyanı kurmak | `dunya.py` | `tests/test_dunya.py` |
| Bir dalın ne olduğunu değiştirmek | `core/branch.py`, `core/evidence.py` | `tests/test_branch.py` |
| Hafızanın nasıl saklandığını değiştirmek | `core/store.py` | `tests/test_store.py` |
| Bir soruyu çözme sırasını değiştirmek | `pipeline/pipeline.py` | `tests/test_pipeline.py` |
| Türkçeyi daha iyi anlamasını sağlamak | `dil/anlama.py` | `tests/test_dil_anlama.py` |
| İngilizceyi geliştirmek | `dil/ingilizce.py` | `tests/test_ingilizce.py` |
| Örnekten program yazmasını geliştirmek | `kod/cozucu.py`, `kod/derin.py`, `kod/ogretim.py` | `tests/test_kod_derin.py` |
| Cümleden program yazmasını geliştirmek (yeni sözcük öğretmek) | `kod/cumle.py` | `tests/test_kod_cumle.py` |
| Yeni yapı taşı icat etmesini geliştirmek | `invent/search.py` | `tests/test_invent.py` |
| Ekranı değiştirmek | `arayuz/sayfa.html`, `arayuz/sunucu.py` | `tests/test_arayuz.py` |

```bash
python -m pytest -q tests/test_dunya.py   # yalnızca değiştirdiğin yer
python -m dal.harita                      # dosyalardaki "Bağlantılar" bölümlerini yeniler
python -m dal.denetim                     # hepsi: yaklaşık 8 dakika
```

Testler boş bir kullanıcı klasöründe koşar; kendi Arboris'inin hafızasına dokunmaz.

## Kolay ve zor yerler

* **Kolay:** `ozellikler/`, `dunya.py`, `core/`. Küçük, kendi başına anlaşılır.
* **Zor:** `dil/sohbet.py` ve `arayuz/sunucu.py`. İkisi de uzundur ve çok yere bağlıdır; oradan başlama.
* Her `.py` dosyasının en üstünde ne yaptığı, neyi kullandığı ve kimin onu kullandığı yazar.

## Henüz çözülmemiş olanlar

* Kanıtı olmayanı söylemeyen bir yapay zekâ rahat sohbet etmeyi nasıl öğrenir?
* Önceden öğretilmemiş bir cümleden program yazmak: kendi sınavımızın bu bölümünde sonuç bugün 5'te 0.
* Türkçe ve İngilizceyi anlaması hâlâ büyük ölçüde elle yazılmış kurallara dayanıyor.

Daha derine inmek istersen: [SISTEM_HARITASI.md](../SISTEM_HARITASI.md) hafızayı, öğrenmeyi, modelleri ve bütün
dosyaları ayrıntısıyla anlatır.

---

# Inside Arboris: a one-page guide

[Türkçe](#arborisin-içi-tek-sayfalık-rehber) · **English**

This page is for people who like to take code apart. It is not a task list: take it, break it, make your own.

## The idea

In a usual AI, knowledge is spread inside a model and you cannot see where any piece came from. In Arboris every piece
of knowledge is a separate **branch** (*dal*): what it says, where it holds, where it came from and how many times it
was tested. A wrong one can be deleted on its own. Without evidence, Arboris says "I don't know".

## Try it in five minutes

```bash
pip install -e ".[dev]"
python -m dal.arayuz
```

The core also works on its own. Here is a tiny world whose rule you set; memory, limits and evidence come built in:

```python
from dal.dunya import Dunya, Islem, kur        # World, Operation, build
from dal.interfaces import Question

clock = Dunya("clock", "clock", {"after": Islem("after", lambda a, b: (a + b) % 24,
                                                tanimli="b >= 0", sinir_mesaji="cannot go back")})
pipeline = kur(clock).hat
for question in [(22, 5), (22, 5), (22, -1)]:
    answer = pipeline.solve(Question("clock", "after", question))
    print(answer.value, answer.method.value)
```

```text
3 calistirma
3 hafiza
None sinir
```

It computed the first (*calistirma*: ran it), answered the second from memory (*hafiza*) and refused the third without
computing (*sinir*: limit).

## The path of a message

```text
you type
   │
arayuz/sunucu.py      receives the message, stores the conversation
   │
dil/sohbet.py         decides what is being asked
   │
   ├─ calculation    → pipeline/pipeline.py   memory first, then rules, real computation last
   ├─ program        → kod/cozucu.py          built from examples, tested in real Python
   ├─ fact           → bilgi/cevap.py         looked up in a source, source shown
   └─ not understood → ozellikler/            asks the added features; otherwise "I didn't understand"
   │
core/store.py         writes the newly learned branch with its evidence
```

## What do you want to change?

Paths are inside `src/dal/`. Each test in the table takes 1-15 seconds on a laptop.

| You want to | Look at | Run |
|---|---|---|
| Add a new feature (the easiest) | `ozellikler/_sablon.py` | `tests/test_ozellikler.py` |
| Build a world with your own rules | `dunya.py` | `tests/test_dunya.py` |
| Change what a branch is | `core/branch.py`, `core/evidence.py` | `tests/test_branch.py` |
| Change how memory is stored | `core/store.py` | `tests/test_store.py` |
| Change the order in which a question is solved | `pipeline/pipeline.py` | `tests/test_pipeline.py` |
| Improve how Turkish is understood | `dil/anlama.py` | `tests/test_dil_anlama.py` |
| Improve English | `dil/ingilizce.py` | `tests/test_ingilizce.py` |
| Improve writing programs from examples | `kod/cozucu.py`, `kod/derin.py`, `kod/ogretim.py` | `tests/test_kod_derin.py` |
| Improve writing programs from a sentence (add words) | `kod/cumle.py` | `tests/test_kod_cumle.py` |
| Improve inventing new building blocks | `invent/search.py` | `tests/test_invent.py` |
| Change the screen | `arayuz/sayfa.html`, `arayuz/sunucu.py` | `tests/test_arayuz.py` |

```bash
python -m pytest -q tests/test_dunya.py   # only what you changed
python -m dal.harita                      # refreshes the "Bağlantılar" (links) sections in the files
python -m dal.denetim                     # everything: about 8 minutes
```

Tests run in an empty user folder; they never touch your own Arboris's memory.

## The code is in Turkish

Names and comments are mostly Turkish. These words get you through most of it:

| Turkish | English | Turkish | English |
|---|---|---|---|
| dal | branch | hafıza | memory |
| kanıt | evidence | sınır | limit, boundary |
| olgu | fact | kural | rule |
| kalıp | pattern | yöntem | method |
| soru / cevap | question / answer | niyet | intent |
| anla / söyle | understand / say | öğret / öğren | teach / learn |
| çöz / çözücü | solve / solver | sına / sınav | test / exam |
| tohum | seed | bölge | region |
| özellik | feature | arayüz | interface |

## Easy and hard places

* **Easy:** `ozellikler/`, `dunya.py`, `core/`. Small and understandable on their own.
* **Hard:** `dil/sohbet.py` and `arayuz/sunucu.py`. Both are long and connected to many places; don't start there.
* The top of every `.py` file says what it does, what it uses and who uses it (in Turkish).

## Not solved yet

* How does an AI that never says what it cannot support learn to chat freely?
* Writing a program from a sentence it was never taught: 0 out of 5 today in that part of our own exam.
* Its understanding of Turkish and English still rests mostly on hand-written rules.

To go deeper: [SISTEM_HARITASI.md](../SISTEM_HARITASI.md) describes memory, learning, the models and every file in
detail (in Turkish).
