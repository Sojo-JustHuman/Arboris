![Arboris: a local AI that shows its evidence](docs/gorseller/afis-en.png)

# Arboris

[Türkçe](README.md) · **English**

> **Status: early development, version 0.1 (pre-alpha).** Names like `dal-proje-v82.3` that appear
> during development are *sequence numbers of development packages* (week.package), not product
> versions. This repository is updated once a week; each week's packages arrive together and are tagged
> like `v82`. Arboris is nowhere near 1.0 yet. The conditions 1.0 must meet, and the milestones on the way (0.2 … 0.9), are
> listed with measurable thresholds in [SURUM_1.md](SURUM_1.md) (English version in the second half).

**A local AI that shows its evidence and never claims to be "100% sure".**
Its focus is software, mathematics and science. It speaks Turkish best and is learning English.

**If you'd like to build your own AI on top of an idea:** [Inside Arboris, a one-page guide](docs/REHBER.md#inside-arboris-a-one-page-guide)

### Download and try

**[Latest release page →](https://github.com/Sojo-JustHuman/Arboris/releases/latest)**: download the file for your system and double-click it. You don't need to
install Python or anything else; Arboris opens in its own window and runs only on your computer.

| System | File | First launch |
|---|---|---|
| Windows | `Arboris-Windows.exe` | The file isn't signed, so Windows may say it “protected your PC”: **More info → Run anyway**. |
| macOS | `Arboris-macOS` | Right-click → **Open** (or in Terminal: `xattr -d com.apple.quarantine Arboris-macOS`). |
| Linux | `Arboris-Linux` | `chmod +x Arboris-Linux && ./Arboris-Linux` |

Things to try: `47 times 36`, `how did you find it`, `write in python: 3 -> 9, 5 -> 25`, `what does split do`.
This package is Arboris's core; heavy work such as training models needs the source install below.

Arboris keeps everything it knows as explicit, bounded, evidence-backed **branches** (*dallar* in
Turkish). It runs entirely on your own computer, shows what each answer is based on, says "I don't
know" instead of guessing, and learns from the person using it.

## Why

* **Local and private.** Nothing leaves your computer: conversations, memory, the documents you give it. The one
  exception is the "Chat with internet" window, which you open knowingly; even there only the topic of your request
  leaves.
* **Evidence-backed.** You can see what every answer rests on: was the calculation verified, did the
  code pass its tests, which source states the fact. Without evidence it says "I don't know".
* **Transparent.** Every piece of knowledge is a branch. The branch map in the interface shows all of
  them, how they are connected, where each one came from and how often it was verified. You can
  delete a wrong branch.
* **Its own knowledge.** Arboris learns only from human-written, license-compatible sources and from
  discoveries it has verified itself. It is never trained on text produced by another AI.

![Branch map: what Arboris knows on the left; where the selected branch came from and how often it was tested on the right](docs/gorseller/harita-en.png)

*The branch map shows where every piece of knowledge came from and how often it was tested.*

## What it can do today (honestly)

![Chat: answers to "what is 47 times 36" and "how did you find it"](docs/gorseller/sohbet-en.png)

* Computes and explains how it got the result; infers the rule of a new operation you teach it from examples.
* Builds a working Python function from input → output examples, and explains Python code by actually running it.
  Examples may use whole numbers, decimals (`2.5`), lists, text or true/false; if a program it wrote is wrong you
  correct it with `yanlış, [1, 2, 3, 4] -> 2.5` ("wrong, …").
* Learns programs **by name** ("ortalama şu demek: …" — "average means: …") and later writes, extends and combines them by name.
* Answers factual questions with sources, from a local Wikipedia index and from documents you drop in.
* Discovers a physical law from a table of measurements on its own and tests it on new measurements.
* **Understanding requests:** when you write a long, multi-part request, it first lists what it
  understood (goal, requested items, conditions, what it is unsure about) and waits for your "yes" or
  corrections. After doing the work it gives an item-by-item delivery report: what it did and why it
  could not do the rest.
* **Understanding exam:** your own real messages become an exam. You mark whether Arboris understood
  each one; the score and its daily history answer "how well does it understand me?"
* **English conversation:** it detects the language of each message and answers in the same language
  (calculations, “how did you find it”, “are you sure”, code requests, long-request understanding and
  delivery reports). Its English is rule-based for now; when it can only say something in Turkish, it says so.
* An English corpus (Wikipedia, March 2022 — before ChatGPT — and Project Gutenberg) is being prepared for
  its own bilingual models.
* **Understanding from suffixes:** when its rules don't understand a Turkish sentence, Arboris solves it from
  the roles that Turkish suffixes give each word rather than from word order (“şunu bir de ikiyle çarp bakalım ne
  çıkıyor”: *çarp* is the operation, *şunu* the previous result, *ikiyle* “two” + instrumental suffix). Words with
  no role are ignored, and the answer says which ones. It does not guess on word problems, negation, conditions,
  several operations at once, or words that change the operation (“half”, “percent”). Nothing is memorised; it
  is tested on phrasings never seen before.
* Its Turkish understanding is still largely rule-based. Understanding and language models are being
  developed; see the roadmap ([YOL_HARITASI.md](YOL_HARITASI.md), in Turkish).

## What's new this week (v82)

**Programs and learning**
* **Teaching by example:** `hesap makinesi şu demek: (3, +, 4) -> 7, …` ("a calculator means …"). Arboris builds the
  program, verifies it and stores it by name; then "make me a calculator", "add exponentiation to the calculator: …".
* **Decimals and true division:** `ortalama şu demek: [2, 4] -> 3.0, [10, 20, 30] -> 20.0, [1, 2, 3, 4] -> 2.5`
  ("average means …") → `sum(x) / len(x)`. Arboris found what "/" does by running it in Python, like its other
  building blocks.
* **Correcting a program it just wrote:** right after a program, `yanlış, [1, 2, 3, 4] -> 2.5` ("wrong, …"). Arboris
  first checks what the program actually gives for that input, then rebuilds it.
* **K0 exam and building blocks:** `python -m dal.kod k0` measures with 30 sentences and no examples; Python's
  built-ins (`sorted`, `sum`, `max`…) became building blocks for the solver. Score today: 25/30.
* **Learning a concept from the internet with a plain sentence:** in the internet chat, "learn to find the
  largest"; if the Turkish docs lack it, Arboris searches the English ones and keeps confirmed word pairs in its
  own dictionary.
* **Combining concepts:** "sort the list, then reverse it", "the sum of the largest and the smallest".
* **Accumulation and arms:** it collects parts as it solves; one mind runs many tasks at once.
* **Fast search in Rust (optional):** the code solver's in-head interpreter runs in Rust; a hard task 3.4 s →
  1.6 s. Install with `kisayollar\15-Rust-Kur.cmd`.

**Conversation**
* **Conversation memory and getting to know you:** "what did I just ask", "multiply the first result by 2",
  "what's my name". Facts about you can be deleted in **Settings**.
* **Step-by-step calculation:** "multiply 47 by 36, add 12, then divide by 4".
* **"Explain in more detail"** really goes deeper instead of repeating itself.
* **Honest answers about itself:** "can you write code?", "how do you work?" are answered by Arboris, not the
  buffer model; what it can't do, it says "no" to.

**Interface and reliability**
<!-- yalniz-yerel >>> -->
* **First step of hardware discovery (foundation):** the core for Arboris to work out an unknown device by
  experiment. The device is reached through one abstraction (a channel: a bridge-board pin, a Bluetooth value or a
  USB command, all the same to the mind). A simulated device with hidden wiring lets the mind be built and tested
  before real hardware; the simplest discovery loop reads channels, writes a small value, watches what changes and
  derives an evidence-backed cause-effect (not counted unless it holds every trial; the device is restored
  afterwards).
* **Hardware discovery — multiple schemas:** for each sensor Arboris keeps several candidate explanations: which
  channel drives it and how (on/off, proportional, inverted), or nothing. Where the schemas agree is probably true;
  where they diverge is the real unknown, so Arboris tests exactly there. It picks the most splitting test, reads
  the real device and eliminates schemas whose prediction didn't hold, resolving each effect with its type in few
  trials; when it can't, it says "uncertain" or "couldn't explain" rather than guessing. "Constant" means always reading the same value, which may be mid-range. Run `16-Donanim-Kesfi.cmd`
  (or `python -m dal.donanim`). No real hardware yet.
* **Hardware discovery — tolerant but proven (v82.58):** a real sensor has its own scale, may react only past a
  threshold, is noisy or drifts by itself. Arboris now sees such effects too, but never accepts "roughly fits": it
  shuffles real drives with as many **empty trials** in random order, and states an effect only if it shows in every
  real trial and in none of the empty ones. The chance of a coincidence is capped at one in a thousand for all
  candidates of a device together. The shape (proportional, threshold, rising, falling) comes from measuring values
  in between; when unsure it says "uncertain". On 1,000 unseen hard simulated devices it found 99.2% of real effects
  with 0 wrong ones; on 10,000 devices with no effect at all it invented 0. The previous version found none of these.
  `python -m dal.donanim.olcum_zor`. Slow (delayed) effects are not seen yet.
* **Hardware panel:** the “Hardware” button on the left opens a dedicated section for discovery. Pressing
  “Discover device” has Arboris solve an unknown simulated device and shows two things: the **schemas in its head**
  (how the candidate explanations it keeps per sensor narrow step by step — from 10 candidates to 1), and the
  **effects it discovered** (with type and evidence, as branches). Those branches also land on the branch map and
  the live panel. So both its thinking and the knowledge it produces are visible in one place.
* **Hardware discovery — safety:** discovery is now governed. Reading is always free; before driving a channel it
  follows a per-device trust setting. In “cautious” mode it asks permission before driving a channel the first
  time; without permission it won't, and that channel's sensor stays “uncertain” (honestly: “couldn't try it”). In
  “read-only” mode it never writes, only observes. If writing a channel and restoring it doesn't return the device
  to its prior state, it marks the channel “irreversible”, won't drive it again, and adds a warning to that
  effect's branch. So Arboris tries not to break an unknown device while solving it — care, not prohibition.
* **Hardware discovery — evidence-backed branches and a live demo:** every effect it finds now becomes a branch
  like Arboris's other knowledge: its region is the device, its kind a general rule, its origin “discovered”, its
  evidence how many trials it held. They show on the branch map under “Discovered in hardware”, device by device;
  clicking one explains it was “found by experiment, not told”. In the live panel, a “try discovery” button
  discovers a simulated device and the effects it finds appear one by one as branches; so the autonomy is no longer
  a black box but visible and evidence-backed.
* **Hardware discovery — accumulation (it gets faster as it learns):** after solving a device, Arboris also stores
  its **identity card** as a branch: the channels it announced, which ones it could drive and reverse, which turned
  out irreversible, and the schema it solved. When it meets a similar device it finds that card. On an unknown
  device it drives channels one at a time, carefully; on a familiar one it gives each safely driven channel an
  on/off code and separates them all with a few **joint tests**, never touches a channel that was irreversible
  there, and still tries new channels one by one. The prior only chooses which tests to run; it never counts
  anything as true by itself, elimination always uses readings from this device. If the earlier schema fails here,
  it says so and relearns. Measured (each device solved once with no prior and once accumulating; accuracy against
  the hidden wiring): a second unit of the same model went from **9 tests to 3**, a similar but different model
  from **10 tests to 4** (since v82.58 a first-time discovery runs one more test before saying "constant"); irreversible changes **1 → 0** in both, wrong effects 0. The cost is stated too: an effect
  of a channel it left untouched is reported as "not tried here, known from the earlier device" and not stored as a
  branch. In the Hardware panel you can pick a device to discover; “Measure accumulation” shows this table (without
  writing to your branches), and `python -m dal.donanim` prints it at the end. The measurement also exposed a bug
  where tests after a stuck channel were evaluated wrongly; it is fixed.
* **Hardware discovery — channel-to-channel effects, left as found (v82.59):** writable channels are now observed too;
  effects such as "when p1 changes, p3 changes" go through the same proof with empty trials. Discovery no longer
  switches everything off first: after each trial it puts the driven channel, and any other channel it changed, back to
  their original values and reads them to confirm. On 1,000 simulated devices, each of a different kind, 1,596 of 1,604
  channel-to-channel effects were found with 0 wrong; devices not returned to their starting values went from 1,769 of
  2,000 to **0**. Not yet tried on a real device. Record: `docs/olcumler/2026-12-18-donanim-kanallar-arasi.md`.
* **Controls (v82.60):** every part seen working during discovery becomes a button by itself; no naming needed. Two-value
  parts switch on/off; those that go up and down, such as brightness, open a slider when pressed. Arboris reads back each
  press and says so if the device did not take it. Untried, irreversible or lifeline channels never become buttons, and
  buttons are off in read-only mode.
<!-- <<< yalniz-yerel -->
* **Its own window (v82.68):** Arboris now opens in a separate window with its own icon and no address bar instead of a
  browser tab; closing the window closes Arboris. Nothing new is
  downloaded: the Edge, Chrome, Brave or Chromium already on the computer is used, otherwise it opens in the browser as
  before. Old view: `python -m dal.arayuz --tarayici`.
<!-- yalniz-yerel >>> -->
* **Android over Wi-Fi (v82.67):** any Android connects after plugging in once; Android 11 and later can pair with a
  wireless debugging code. Only local network addresses are accepted; if the device cannot be reached, the port that was
  opened is closed again, and there is a "Close Wi-Fi connection" button. While on Wi-Fi, settings that could affect the
  network are never written. Backups, branches and control buttons are tied to the device's permanent number, not its
  network address. Tested on a simulated device.
* **"Install" button (v82.66):** if the small add-on for Bluetooth or boards is missing, the Hardware window shows an
  "Install" button: it says what will be downloaded, asks, installs and scans again. The same on Windows, Mac and Linux,
  with no restart. If the operating system manages Python (Debian, Ubuntu) it does not force it and shows the command to use. The ready-made package ships with these add-ons inside.
* **Bluetooth (v82.65):** connects to Bluetooth Low Energy (BLE) devices. It knows no brands or models; whatever values the
  device announces become channels. It never writes to a part whose old value it cannot read, nor to firmware update or
  health services, and does not force anything that asks for a password. Audio on classic Bluetooth headphones cannot be
  controlled this way. The ESP32 sketch can optionally work wirelessly. Tested on simulated devices only.
* **For any device (v82.65):** a test fails if phone or brand knowledge enters the shared code; connect, discover and talk
  is tested on devices with random names, ranges and wiring. "Stop" writes 0 on a two-way motor. Sensors that report
  only after a write are now solved too. [Measurement](docs/olcumler/2026-12-19-donanim-her-cihaz.md)
* **Talking to the device (v82.64):** the connected device can be controlled from the chat: "turn on the lamp", "dim the
  lamp a bit", "stop the motor", "set the lamp to 100". It uses rules, not a model. It touches nothing unless every word
  in the sentence is accounted for ("don't turn on the lamp" is not a command), asks when several parts fit, and drives
  only parts it saw working during discovery. It does not understand indirect wishes like "it got dark in here". Tested
  on the simulated board, not yet on a real device.
* **The remote worked on a real phone, and is now lighter (v82.63):** a button changed the screen brightness, but one press
  took close to a minute. A press now reads only the settings it needs instead of all of them, and shows how long it
  took. The new time has not been measured on a real phone yet.
* **It learned to wait (v82.63):** real parts don't react at once; a heater warms up slowly. Arboris measures how long
  each part's effect takes to settle and waits that long. On delayed simulated devices it found **1,723 instead of 257**
  of 2,027 effects, still with 0 false ones. The price: discovery takes clearly longer (3-11 minutes on average on simulated devices). Record:
  `docs/olcumler/2026-12-19-donanim-bekleme.md`.
* **Your own board (v82.62):** Arboris now connects over USB to boards such as ESP32 and Arduino. A small sketch
  (`kartlar/arboris_kart`) describes its own parts; commands go out in pieces and are joined on the board, and lines
  damaged on the way are dropped and resent (CRC-16). Pressing a button also measures the result on the sensor found
  during discovery ("light 305 → 385"). Without a board, try the **Simulated board** in the panel. The sketch was
  compiled on a PC and tested with simulated pins; **not yet tried on a real board**. Guide:
  `kisayollar/KART-BAGLAMA.txt`.
* **Discovery speed, progress and Stop (v82.61):** on a real device discovery sat at "discovering" for many minutes. One
  full read went from 2.4 to 1.2 seconds and device calls per trial from 16 to 9. The panel shows the number of trials and
  the time elapsed; "Stop" puts values back and keeps what was proven so far. Chat no longer waits for discovery.
* **Hardware discovery — real device (transport + safety envelope):** discovery now runs on a real device just as
  on a simulated one; only the **plug** between them changes. Arboris doesn't know what the device is (no "phone" or
  "Samsung" in the code); it sees only an appliance with unnamed channels. The plug's language is a separate layer (the
  transport): today USB debugging (ADB) and a simulated transport for tests; not one device-specific line. Two
  separate settings, both in the user's hands: **access level** (limited < medium < full — what can be reached) and
  **write mode** (read-only < careful < free — how it's touched). It keeps the "don't break anyone's device" promise
  with safe defaults and clear warnings, not a ban: default read-only (writes nothing); before the first write all of
  the device's values are snapshotted to a backup file; after each trial the value is put back, and when discovery
  ends any difference is shown and can be restored; if the program crashes mid-way, restore is offered on the next
  connection; the plug's **lifeline** channels (settings that would cut the connection) are never written; every write
  is in the log (channel, old→new, reverted, protected). The “Hardware > Real device” tab runs this flow; a
  step-by-step guide for a real phone is in `kisayollar/DONANIM-GERCEK-CIHAZ.txt`. Nothing is installed on the phone,
  no personal data is read, everything stays local. Next: an ESP32 bridge board and binding language to a discovered
  effect (“turn the light on”).
* **Finding the phone and a “why can’t I see it?” diagnosis:** Arboris now looks for ADB not only on PATH but in
  well-known folders too (such as `C:\platform-tools`; no need to edit PATH). If the phone doesn’t show up, the
  panel says why and what to do: no ADB, no device visible (driver / cable / USB debugging), this computer not
  yet allowed, or offline. `kisayollar/17-ADB-Kontrol.cmd` runs the same check with one click.
<!-- <<< yalniz-yerel -->
* **Everyone starts clean (v82.69):** a fresh Arboris contains nobody's branches, conversations or documents; those live
  only in each user's own folder (`~/.dal`). Built-in knowledge that is the same on every computer (times tables, basic
  rules) is now hidden on the branch map; show it with “Filters > Built into Arboris”.
* **Prepares itself on first launch (v82.71):** Arboris tries out Python's built-ins (`sum`, `len`, `sorted`…) by itself
  in the background the first time it opens (about 10 seconds on a desktop). This did not start on its own before, so a
  fresh install could not learn some programs (e.g. an average taught with whole numbers). Tests no longer look at the
  developer's own folder either: everywhere they run in an empty user folder.
* **A new feature in one file (v82.72):** a file placed in `src/dal/ozellikler` connects itself to the chat and the side
  menu ([how](#add-your-own-feature)). The first example is clock arithmetic: "5 hours after 22:30".
* **A one-page guide (v82.73):** the path of a message, where to look to change something and which test to run, in both
  languages: [docs/REHBER.md](docs/REHBER.md#inside-arboris-a-one-page-guide).
* **Closes cleanly (v82.73):** if Arboris is closed while trying out a program in the background, that trial stops too and
  no error text appears.
* **Stronger programs without a model (v82.74):** from your examples it now also builds true division, "in this case do
  that" rules (dividing by zero gives "hata") and filtering or transforming lists (`[v for v in x if n < v]`). On the
  109-task coding test it went from 9 to 26 without any model (`python -m dal.kod olcum`). When the examples are not
  enough to pick a program it says it is not sure, asks for the example that would help and does not count the program
  as learned. An example it cannot read is no longer skipped silently.
* **Walking through a range of numbers (v82.85, Turkish):** "write the numbers from 1 to 100 that are divisible by 3",
  "count back from 10 to 0", "for each day from 1 to 7 ask how many glasses I drank, then write the total". FizzBuzz is built
  the same way: you say what to write for which number, there is no ready-made FizzBuzz inside. When it is unclear it asks
  ("at every number, or at the end?"). Of the last 12 descriptions, worded to be hard and tried for the first time, 4 were
  built correctly, 8 were not understood and none was built wrongly; earlier sets did have wrong ones. It does not
  understand spelling mistakes in these phrases yet.
* **Where tried programs run:** Arboris tries a program in a separate process, in an empty temporary folder, with a time
  limit; on Linux there are memory and processor limits too. **File and network access is not blocked at the operating
  system level.** The programs it builds itself contain no parts that use files or the network. This is not a protection for
  running code you do not trust.
* **Values you name yourself (v82.84, Turkish):** in descriptions such as "my budget is 1000, lower it by what I spend,
  stop when it runs out" it keeps values that go up and down. It has no list of names, it takes them from your
  description: stock, water, floor, patience, "the monster's health"... If you did not say where a value starts or how much
  it changes, it asks instead of making it up. Of the last 12 descriptions tried for the first time 7 were built
  correctly and 1 wrongly; for 4 it showed the part it did not understand.
* **Asking only about what it is stuck on (v82.83, Turkish):** when it does not understand part of a description it no
  longer asks for the whole thing again; it shows that part, puts your new words in its place and keeps the rest. Approve
  the program and it learns the phrase too (you can delete it in the branch view). What you call the program does not
  matter: for "make a quiz" or "make a ticket app" (said in Turkish) it asks for the description as well. If you ask for something it does not
  have at all (probability, a bag of items, menus) it says so at once. Of 12
  descriptions tried for the first time 8 were built correctly with at most two answers, 2 wrongly and 2 not at all.
* **Reading a request from its endings (v82.81, Turkish):** "yapabilir misin", "yapıversene", "yapmanı istiyorum" are not
  memorised one by one; the verb is split into root and endings. It does not guess an unknown verb, it asks "do you want
  me to make it?"; say yes and it learns the verb and knows it with every ending. It sorted 22 of 26 phrasings correctly
  at first sight. Two-word verbs ("icat et") are not recognised yet.
* **Descriptions without full stops or quotes (v82.81, Turkish):** it also reads descriptions written the way people talk,
  with two conditions in a row and "go back to the start". If it corrected a typing mistake it says so. Of 12
  descriptions it had never seen it built 4 correctly, said "I don't understand" to 8 and got none wrong; the 12 before
  that had 2 mistakes. Read what it understood before you approve.
* **Programs that ask questions (v82.80, Turkish descriptions only for now):** describe a game or a quiz in your own
  words and Arboris builds the program without a language model: "pick a number between 1 and 100, ask me for my guess,
  say 'lower' if it is too big and 'higher' if it is too small, go on until I find it". It writes back what it
  understood, plays the program by itself 60 times and repeats some of those games in real Python. You can play it in the
  chat, correct it in words ("also add …", "50 instead of 100") and, if you approve, it is stored by name. No game is
  built in: ask for "a number guessing game" without describing it and it asks how it is played. If there is a word it
  does not understand, it writes no program. Of 20 descriptions tried for the first time it built 9 correctly,
  misunderstood 2 and said "I don't understand" to 9. Text only: no pictures or buttons.
* **Working out meaning from conversations (v82.79):** it no longer only quotes an old sentence, it works out what it says:
  "what is my cat's name", "where do I live", "what do you know about my cat", "what did we decide last week". The quote
  and date stay underneath. No model is needed; if the buffer model is on, it joins several facts into natural sentences,
  and its text is thrown away if it adds anything the core did not supply. On 25 sentences it had not seen, 22 were
  right; in 3 it repeated your words correctly but they did not answer the question. If a sentence is uncertain ("maybe",
  "I think") or it cannot parse it, it only quotes. It does not know synonyms. English covers fewer question forms.
* **State that changes step by step (v82.78):** it now also searches for programs that remember what has happened so far
  while walking through a list: longest increasing run, largest consecutive sum, Fibonacci, dropping repeats in a row.
  On the 109-task coding test it went from 26 to 28 without any model. In 22 tasks it finds a program that fits the
  examples but is wrong; it says it is not sure in 18 of them and does not in 4. With few examples it can be wrong, and
  hard searches can take 15-30 seconds. No nested loops or recursion yet.
* **Writing programs without examples (v82.77, Turkish sentences only for now):** ask for "the product of the even
  numbers in the list" and it builds the program from the sentence, tries it in real Python, shows its trials and asks
  whether they are right. If it does not know a word it says which one instead of guessing. For something it has never
  heard of, like a calculator, it asks the buffer model (if you turned it on) only to **describe** it and still builds
  the program itself. Nothing is kept until you say it is right; after that the buffer is not needed again. The small
  buffer model sometimes describes things wrongly, so look at the trials before you approve. It gets 37 of 40 sentences
  we wrote ourselves right and one wrong, but only 5 of the 109 harder task descriptions (`python -m dal.kod cumle`).
  Keeping the descriptions is an option in the buffer window, off by default.
* **Memory across all conversations (v82.75):** ask "what is my cat's name" or "did I tell you my plate number" and it
  searches your old conversations and shows what you wrote, quoted and dated. Among 100,000 made-up conversations it
  found all four planted facts within a few milliseconds. It searches for the same words: if you wrote "my cat", asking
  about "my pet" will not find it. Everything stays on your computer; a conversation you delete is deleted from this
  memory too. The search box in the side list now looks inside conversations as well.
* **Memory that survives a power cut (v82.75):** whatever it learns reaches the disk before it answers. If the memory
  file is damaged, the readable part is combined with the backup, you are told what happened, and a damaged file never
  replaces a good backup. It cannot help if the disk itself fails; copy `~/.dal` elsewhere if it matters.
* **Live "branches forming" panel:** a panel on the right shows each new branch as Arboris learns it (a result it
  computed, a program it learned, an effect it discovered), with a small animation. Answers given from memory don't
  count as new; only what truly forms right then streams in. Toggle it from the branch icon in the header; click a
  branch to open it on the map. So you watch branches form one by one rather than appearing all at once.
* **Editing what was learned from a document:** fix a formula or constant misread from a PDF with **Edit** in the
  branch details (`t1 = t0 + 2*qc`). Arboris re-checks it against worked examples at the same place in the book; the
  branch shows the correction is yours and how it had been read; **Back to how it was read** undoes it. Corrections
  and deletions survive re-learning the document.
* **Crowded groups on the branch map:** calculation results (addition, subtraction…) no longer stretch the map;
  clicking the group opens a searchable list in the right column. Groups like the Python documentation keep
  their first 30 branches on the map and the rest in the list.
* **Against making things up:** the buffer model can't claim abilities ("I can do this") or cite fake sources
  ("according to Wikipedia"), and its rewrite can't bring in a topic your message didn't mention.
* **Says what it can't read:** it doesn't guess a value it can't read (it used to read "2.5" silently as "2").
* **Fixes:** old conversations open again; on an "access denied" error the page reloads itself; the setup
  warning about "files Arboris didn't create" is gone.

**Ready-made packages and releases**
* **The packages work:** `Arboris-Windows.exe` and `Arboris-Linux` on the release page now open the page. Before,
  Arboris's page wasn't included and the browser said "this page isn't working".
* **Every package is tested before release:** the GitHub build starts the package and requests the page; if the
  page doesn't come back, the package isn't published.
* **Turkish letters on Windows:** with output redirected to a file, Arboris no longer quits on the `ı` in "Hafıza".
* **Weekly release script:** the `paket` folder now reaches GitHub; the week's tag is created after a clean start
  (T) too, and the script says so clearly if it can't be.
* **macOS package:** its build sometimes doesn't start because of capacity limits on GitHub's macOS machines, not
  because of our code; **Re-run failed jobs** on the Actions page retries it.

## Decimals, true division and correcting a program

Examples may contain decimals: `2.5`, `[1.5, 2]`, or with a Turkish decimal comma `-> 2,5`. If one result is a
decimal, all are: `[2, 4] -> 3, [1, 2, 3, 4] -> 2.5` is an average, and `3` means `3.0`. True division (`/`, 7 / 2 =
3.5) is a new building block whose meaning Arboris found by running it in Python. Addition, subtraction,
multiplication and comparison work with decimals; floor division, remainder and list positions need whole numbers.
Blocks added later don't change the ids of older ones, so programs you taught before keep working. Limit: 1/3 is
0.3333333333333333, so an example written as `0.33` won't match.

Right after Arboris writes a program, a message starting with `yanlış`, `hayır`, `olmadı` or `doğru değil`
("wrong", "no") that contains examples is a correction to that program. Arboris first checks what the program
actually returns for that input (if it already returns what you said, it tells you), replaces an old example with
the same input, and rebuilds the program; if nothing fits, the old taught program stays as it was. Outside a
program, "yanlış, 21 olmalı" is still a calculation correction.

## Conversation memory and getting to know you

Large language models keep a conversation in a limited window; as it grows, the beginning is forgotten. Arboris
keeps the whole conversation and **searches it** when needed; the number of messages doesn't matter, and answers
come as quotes from the record (Turkish phrasings for now): "what did I just ask", "what was my first question",
"what was my 151st message", "what did you say about photosynthesis" (if a topic appears in several places it
shows the candidates instead of guessing), "which results did we get", "multiply the first result by 2" (every
result is stored with the message it came from, so it can be reused even after reopening an old conversation).

What you say about yourself ("my name is …", "I'm 23", "I live in …") is kept in mind, without a notice, like a
person would. It stays on this computer only (`~/.dal/kullanici.json`) and never goes into contribution packages
or training data. In **Settings** you can delete items one by one or all at once, or switch remembering off.

## K0: a program from a sentence, without examples

`python -m dal.kod k0` asks Arboris 30 Turkish sentences without examples and scores its programs with hidden
tests in the sandbox, in three groups: single concept, composite, and not expected today (number arguments,
filtering). This score is the project's main measure. Two things raise it: **building blocks** (Python's
built-ins such as `sorted`, `sum`, `str.split` become solver parts from the atlas Arboris built by its own
experiments; only safe ones are run in its head) and **concept names** (taught by example; when several names
appear in a sentence they're chained in order of appearance, which in Turkish is usually the order of
operations). Today: 0/30 with nothing taught; 25/30 after 15 basic concepts (`--ders`, measurement only).
Honest note: the sentences and lesson names were written by the same hand; your own sentences are the real test.

## Learning a concept from the internet with a plain sentence

In the internet chat you don't need Python's name for a thing: "learn to find the largest" (in Turkish for now).
Arboris extracts the concept, reads the **Turkish** translation of the Python docs, and offers only candidates
among its own building blocks, shown with its own test examples: "I found `max`. [3, 1, 2] → 3. Is this what you
mean?" Yes teaches the concept; no moves to the next candidate or asks for examples. Nothing is bound without
confirmation. Parts of the translation are still English (e.g. `reversed`); then Arboris searches the original
English docs with keywords from its own dictionary or, failing that, suggested by the buffer model. The buffer
only suggests search keys; the answer says so, and nothing is learned without confirmation. A confirmed pair
("ters" ↔ "reverse") enters Arboris's own dictionary as a branch with evidence, so the buffer isn't asked again.

## Teaching by example: “a calculator means…”

Arboris can't write a program from a sentence yet, but you can teach it a program **by name and examples**
(Turkish phrasing for now: `hesap makinesi şu demek: (3, +, 4) -> 7, (10, +, 5) -> 15, …`). It splits the examples
by the operator (divide and solve), finds a small program for each group (using parts from accumulation), joins
them with an “if operator is '+' …” chain, verifies it in real Python and stores it **by name**, persistently.
Then “make me a calculator” writes the learned program, and “add exponentiation to the calculator: …” solves old
and new examples together and replaces the program only if nothing old breaks. Only the name is memorized; the
program is found by search and works on inputs that weren't in the examples. A branch with one example isn't
guessed; branches with two examples come with a warning that several programs may fit.

## Accumulation: getting stronger by solving

Accumulation lives in Arboris's core (`dal.core.birikim`) and knows no domain. When a domain solves a task and
verifies it with its own verifier, it writes the solution as a **part**; later searches start from candidates
built with parts. The core stores parts (persistent `soyutlama` branches with evidence and dependencies), filters
them by type, tries the ones that worked before first, and builds candidates simplest-first. A part only
changes where the search starts: every solution built from parts still goes through the domain's own verifier.
A domain added tomorrow only has to say how to run a solution and how to write its expressions.

Today the code solver and arithmetic invention use the core. `python -m dal.kod birikim` solves the same 20
tasks twice: from scratch 15/20 tasks and 136,246 candidates; cumulatively 20/20 tasks and 84,852 candidates.
Composite tasks are never found from scratch and are found in 4–524 candidates cumulatively. The cost: at most
1,000 candidates spent on parts in unrelated tasks (a budget).

## Arms: one mind, many tasks at once

Other systems connect several AIs; each is a separate mind passing information to the others as text. Arboris
has one mind and many arms (`dal.core.kollar`): all arms share the same memory, accumulation and evidence
system. An arm is **thinking** (uses a CPU core; at most half the cores think at once), **waiting** (sandbox,
internet, the buffer model; uses nothing while another arm thinks) or **sleeping** on an event (an arm that
needs a part that doesn't exist yet sleeps and wakes when another arm finds it; if no one is left to wake it,
it gives up, so there's no deadlock). Writing to memory goes through a single gate.

The **brain** decides who gets a core. Arms split their work into slices (at most 1,000 candidates); after each
slice the brain gives the core to the most promising arm. The score estimates "will this slice solve it" and is
learned from experience (in which slice tasks of the same type were solved, how often part-built slices
worked). Fresh arms go first, long hopeless searches fall behind, an arm that may find a part others are waiting
for moves up, and waiting arms age upwards. A sleeping arm wakes only for a part it can use and then tries only
candidates built with the new parts. Every decision's reason is recorded.

`python -m dal.kod kollar` solves 44 tasks (20 known, 17 composite, 7 unsolvable with today's structures) in a
mixed order. On a 2-core machine: in order, one arm: 18/44 in 6.5 s; best order (as if someone knew it): 37/44
in 6.5 s; arms with the simple brain: 39/44 in 18.4 s (half done by 14.1 s); arms with the smart brain: 39/44
in 15.5 s (half done by 9.3 s). Arms don't depend on order and solve 2 more than even the best order; the cost
is that on 2 cores they're slower than the best order, because each new part is retried in many arms.

## Step-by-step calculation

Sequential requests such as “multiply 47 by 36, add 12, then divide by 4” (in Turkish for now) are split into
steps; each step is understood and verified on its own, and the answer shows every step. If a step isn't
understood, nothing is guessed: the steps done so far and the one that failed are shown. Nested expressions are
not supported yet.

## “Explain in more detail”

A request for more detail opens the previous answer according to its kind, and the same text is never pasted
twice: after “what can you do”, “explain” gives the general detail; asking again lists the sections (math,
Python, memory…) and the chosen one is explained in depth. The topic can also be in the sentence itself.

## Add-ons and community

**Add-ons** in the sidebar has three parts:

* **Components:** install heavy parts the core doesn't need, from inside the app. The *buffer model* (Ollama and
  the non-thinking Qwen3-4B, ~3.5 GB) and *Training and models* (PyTorch matching your graphics card; `cu128`,
  `cu126`, `cu118` or the CPU build is picked from your driver, ~3 GB). Before installing, it shows how much will
  be downloaded and where it will connect; the install log is shown live. In the ready-made package, "Training"
  installs a separate Python environment (with `uv`) and full Arboris next to your models; the package then
  starts the full version on its next launch.
* **Community models:** add models trained by others, from an address or a file. Arboris's rules are for
  official Arboris; using another model is the user's decision. So there is no ban, only a warning: when a model
  is added it says plainly that what it was trained on can't be verified; while in use every answer carries a
  "community model" label; it never mixes into official Arboris or its training. An understanding model can be
  measured with your own understanding exam. **The one ban is for safety:** only Arboris's `.dalm` format is
  accepted; `.pt`/`.pkl` files are refused because they can run code when opened.
* **Share:** share what you taught (including what was learned from the internet by testing) as a contribution
  package (the receiving Arboris re-tests everything itself), how to share a model, and how to suggest code. Code
  never goes from the app to other users: a suggestion is opened as a GitHub pull request and passes tests and
  review.

## Chat with internet

In the main window Arboris never connects to the internet. **Chat with internet** in the sidebar opens a separate
window; the first time, it explains what will happen and asks you to confirm, and while it is open an "Internet on"
bar stays at the top.

* **Where it connects:** only Wikipedia, the Python documentation (docs.python.org, the page for your own Python
  version) and an address you write in your message. It never runs a general web search on its own. Every connection
  is listed above its answer.
* **It doesn't copy; it looks, runs, compares and learns.** Ask `learn the statistics module from the python docs`
  and it runs every definition's `>>>` examples in its own sandbox and compares the result with the documentation.
  It learns what matches; what contradicts the documentation (e.g. behaves differently in another Python version)
  it doesn't learn, and says so. It never runs examples of modules with possible side effects (files, network,
  processes).
* **What it learns stays:** later it explains it in every window, offline (`what does statistics.median do`). It
  appears on the branch map under "Learned from the internet" and can be deleted.
* **What it can't test, it doesn't learn:** a concept missing from the local index is looked up on Wikipedia and
  passed on with its title, date, address and licence (CC BY-SA 4.0), without becoming a branch.
* **Document from an address:** `learn this book https://…/book.pdf` downloads only that address and feeds it to
  the document-learning pipeline (formulas are tested against the book's own examples).

## Buffer model (temporary)

Arboris's own language model can't yet understand the messages people write every day. Until it can, an openly
licensed model (Qwen3-4B by default, Apache 2.0) may serve as a **temporary conversation layer**. It is optional and
off by default; install with `kisayollar\14-Tampon-Kur.cmd`. It runs on this computer only (Ollama, 127.0.0.1), on
the CPU so the GPU stays free for training.

Its limits are strict: it rewrites a message Arboris didn't understand into a request Arboris does understand (the
answer still comes from Arboris's evidence-based core), or replies naturally to everyday conversation. **It gives no
facts**, can't write to memory, and what it writes is never used to train Arboris's own models. Every answer it wrote
or helped understand is labelled (replies claiming Arboris's abilities or citing a source are rejected, and a rewrite
can't bring in a topic your message didn't mention), and the "tampon" button turns it off with one click. Its persona lives in
`src/dal/tampon/kisilik.txt`.

One deliberate exception: when one of its rewrites works, Arboris does **not** memorise the sentence. From the
difference between the sentence and the rewrite it draws small **rules of understanding**: "bi" is a filler word,
the suffix "-ıver" doesn't change the root's meaning, "anlat" means "nedir" here. It keeps only the smallest set of
rules with which its own core understands the sentence and gives the same answer; if none works, nothing is learned.
So a rule learned from "çarpıver" also works on "bölüver", never seen before. A rule grows stronger as it works in
different sentences (3 different sentences: verified); saying "wrong" right after marks an error, and a rule whose
errors catch up with its successes becomes suspect and is no longer used. Facts and conversational sentences are
never learned. Rules appear separately on the branch map under "Rules learned from the buffer model", can be deleted
one by one or all at once, and are not used in the understanding measurements (A1). It will be removed once Arboris's own model passes the understanding (A1) and
natural-writing (B2) thresholds; 1.0 contains no buffer model (`SURUM_1.md`).

## Interface language

On first start Arboris asks which interface language to use (Türkçe / English) and saves the choice in
`~/.dal/ayarlar.json`; the **TR / EN** button at the top changes it later. This only affects buttons,
menus and help text: in chat, Arboris replies to each message in the language it was written in.

## Branch map, documents and contributions

* **Branch map:** a tree (Arboris → category → group → branch) in calm colours, with filters by
  category, type and state. Click a branch to read, in plain words, what it means, where it came from
  and how much it is trusted. Right-click to delete; branches that depend on it are marked suspect.
  Groups that can grow into thousands don't stretch the map: calculation results show as one box, and
  clicking it opens the branches as a scrollable, searchable list in the right column ("← back to the
  list" keeps your search). Other groups keep their first 30 branches on the map and list the rest.
* **Documents:** drag and drop a PDF, Word, text, Markdown, HTML or code file. Arboris reads it into a
  local library and cites it (file name and paragraph) when answering. It also **learns from it**:
  formulas (`E = h·f`) and constants are extracted, and every formula is checked against the book's own
  worked examples (Arboris recomputes the result and checks the units). They appear under "Learned from
  documents" as verified, not verified, or failed the check; only verified ones are trusted.
* **Editing:** if a formula or constant was misread from a document (PDFs often lose subscripts, exponents and
  derivative dots), **Edit** in the branch details lets you write the correct form (`t1 = t0 + 2*qc`; use `*` or `·`
  for multiplication). Arboris re-checks it against worked examples at the same place in the book; the branch shows
  that the correction is yours and how it had been read. **Back to how it was read** undoes it. Corrections survive
  re-learning and are never shared as contributions; deleted formulas don't come back either.
* **Documents and copyright:** when adding a document, Arboris asks where it came from (openly
  licensed / a legal copy / not sure). The document itself is never sent anywhere. What can be shared is
  verified facts with their source, never the book's text; facts from "not sure" documents stay local.
  You may add a copyrighted book for your own use if you obtained it legally; for pirated copies, the
  person adding the document is responsible.
* **Contributions:** users may *choose* to share what they taught their Arboris (branches,
  corrections, exam marks — never conversations or documents) as a plain-text package under CC0 1.0,
  submitted through the [contribution form](https://github.com/Sojo-JustHuman/Arboris/issues/new?template=katki.yml). Incoming packages are read as data
  only, kept apart from the main memory, and re-verified by Arboris's own calculations where possible.

## Installation (from source)

If you only want to try it, the ready-made package above is enough. To develop or train models:
on Windows the easiest way is to double-click the files in the `kisayollar` folder (see `BENIOKU.txt`).
From the command line:

```bash
pip install -e ".[dev]"
python -m dal.arayuz        # opens Arboris in its own window (this computer only)
python -m dal.denetim       # health check: tests, memory, project rules
```

The internal package name is `dal` (Turkish for "branch"). Most of the code, comments and the
technical log in [README.md](README.md) are in Turkish; the [one-page guide](docs/REHBER.md#inside-arboris-a-one-page-guide)
has a small dictionary.

### Add your own feature

A new ability is one file; you never touch the big chat and interface files.

1. Copy `src/dal/ozellikler/_sablon.py` to `yazi_tura.py` in the same folder (`ozellikler` means "features").
2. Restart Arboris. Type "flip a coin" in the chat; it also has its own button in the side menu.
3. Change it, restart, look. Delete the file and the feature is gone.

A feature only answers messages Arboris did not understand itself, so it cannot break what already works. Its name is
shown under its answer, and the answer is never counted as proven knowledge. Ask "what features do you have?" to list them. A broken file does not stop Arboris from
opening; the reason appears under "status". A real example: [`saat.py`](src/dal/ozellikler/saat.py) ("5 hours after 22:30").

## About development

Part of this project's code was written with the help of AI tools; all code is reviewed and checked by
the developer, and the project also contains code written by the developer himself. Arboris's
*knowledge* is separate from this: as described above, it comes only from human-written sources and
from its own verification.

## License

[GNU Affero General Public License v3 (AGPL-3.0)](LICENSE). You may use, modify and share Arboris; any
software derived from it — including software offered as a service over a network — must remain open
under the same license. For other terms, contact the developer.
