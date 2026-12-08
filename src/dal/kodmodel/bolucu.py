"""Kod bölücüsü: Python kodu için kayıpsız, girinti dostu BPE.

Türkçe bölücü (``dal.bolucu``) metin için tasarlandı: her boşluk ve her noktalama ayrı parça olur.
Kodda bu çok pahalıdır (8 boşluklu bir girinti 8 parça eder). Burada:

* **Ön bölme** (kayıpsız): satır sonu + girinti tek ön parça (``"\\n        "``); tanımlayıcı, önündeki tek
  boşlukla birlikte (``" return"``); her rakam tek başına (sayılar basamak basamak görülür);
  noktalama dizisi, önündeki tek boşlukla (``" =="``, ``"):"``); geri kalan boşluk dizileri.
* Boşluk, satır sonu ve sekme, BPE'ye girmeden önce **özel kullanım alanındaki** üç karaktere
  çevrilir; böylece birleşebilirler (girinti tek parça olur). Bu üç karakter gerçek kodda
  geçmez; geçerse ``U+FFFD`` ile değiştirilir (kodlamada uyarı sayılır, ``kayip`` alanında).
* ``\\r\\n`` → ``\\n`` (derlem de böyle). Bunun dışında ``coz(kodla(x)) == x``.

BPE eğitimi Türkçe bölücünün algoritmasıyla (``dal.bolucu.bpe.egit``) yapılır; rakamlar ve temel
alfabe dışı karakterler yine atomiktir. Dosya biçimi ``dal-kod-bolucu``.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: bolucu.bpe
    Kullananlar: kodmodel.__main__, kodmodel.kodla, onegitim.egit
"""

from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

from dal.bolucu.bpe import BAYT0, OZEL, TEMEL0, Bolucu, egit, temel_alfabe

BICIM = "dal-kod-bolucu"
SURUM = 1
BOS, EOS = 1, 2
SP, NL, TB = "", "", ""  # boşluk, satır sonu, sekme (özel kullanım alanı)
_CEVIR = str.maketrans({" ": SP, "\n": NL, "\t": TB})
_GERI = str.maketrans({SP: " ", NL: "\n", TB: "\t"})
_ON = re.compile(r"\n[ \t]*|[ ]?[^\W\d]\w*|\d|[ ]?[^\w\s]+|[ \t]+|\s")


def normalle(metin: str) -> tuple[str, int]:
    """``\\r\\n`` → ``\\n``; metindeki özel karakterler U+FFFD olur. (metin, değiştirilen sayısı)"""
    metin = metin.replace("\r\n", "\n")
    kayip = sum(metin.count(c) for c in (SP, NL, TB))
    if kayip:
        metin = metin.replace(SP, "�").replace(NL, "�").replace(TB, "�")
    return metin, kayip


def on_parcalar(metin: str) -> Iterator[str]:
    """Normallenmiş metnin ön parçaları, boşluklar özel karakterlere çevrilmiş olarak."""
    son = 0
    for m in _ON.finditer(metin):
        if m.start() != son:  # düzenli ifade her karakteri kapsar; yine de kayıpsızlığı garanti et
            yield metin[son:m.start()].translate(_CEVIR)
        yield m.group().translate(_CEVIR)
        son = m.end()
    if son < len(metin):
        yield metin[son:].translate(_CEVIR)


class KodBolucu(Bolucu):
    """``Bolucu``nun BPE uygulamasını kullanır; ön bölme ve çözme koda göredir."""

    def kodla(self, metin: str) -> list[int]:
        metin, _ = normalle(metin)
        out: list[int] = []
        for p in on_parcalar(metin):
            out.extend(self._on_parca(p))
        return out

    def coz(self, kimlikler: Iterable[int]) -> str:
        out: list[str] = []
        bayt = bytearray()
        for i in kimlikler:
            if BAYT0 <= i < TEMEL0:
                bayt.append(i - BAYT0)
                continue
            if bayt:
                out.append(bayt.decode("utf-8", errors="replace"))
                bayt.clear()
            if i >= TEMEL0:
                out.append(self.parcalar[i])
        if bayt:
            out.append(bayt.decode("utf-8", errors="replace"))
        return "".join(out).translate(_GERI)

    def kaydet(self, yol: str | Path) -> None:
        veri = {"bicim": BICIM, "surum": SURUM, "ozel": OZEL, "bayt_yedegi": True,
                "bosluk_karakterleri": [SP, NL, TB], "alfabe": self.alfabe,
                "birlestirmeler": [[s, g] for s, g in self.birlestirmeler], "bilgi": self.bilgi}
        Path(yol).write_text(json.dumps(veri, ensure_ascii=False, indent=0), encoding="utf-8")

    @classmethod
    def yukle(cls, yol: str | Path, boyut: int | None = None) -> KodBolucu:
        veri = json.loads(Path(yol).read_text(encoding="utf-8"))
        if veri.get("bicim") != BICIM:
            raise ValueError(f"{yol}: kod bölücüsü dosyası değil")
        return cls(veri["alfabe"], [(s, g) for s, g in veri["birlestirmeler"]], veri.get("bilgi"), boyut)


def bolucu_yukle(yol: str | Path, boyut: int | None = None) -> Bolucu:
    """Dosyanın biçimine göre Türkçe ya da kod bölücüsü."""
    bicim = json.loads(Path(yol).read_text(encoding="utf-8")).get("bicim")
    return KodBolucu.yukle(yol, boyut) if bicim == BICIM else Bolucu.yukle(yol, boyut)


def dosyalar(derlem: Path, en_cok_karakter: int) -> Iterator[str]:
    """Derlemin parçalarından, sırayla ve her parçadan eşit pay alarak en çok bu kadar karakter."""
    parcalar = sorted(derlem.glob("parca-*.jsonl"))
    if not parcalar:
        raise SystemExit(f"{derlem}: parca-*.jsonl yok")
    pay = en_cok_karakter // len(parcalar) + 1
    for p in parcalar:
        alinan = 0
        with p.open(encoding="utf-8") as f:
            for satir in f:
                metin = json.loads(satir)["metin"]
                yield metin
                alinan += len(metin)
                if alinan >= pay:
                    break


def egit_derlemden(derlem: Path, boyut: int = 32_000, en_cok_karakter: int = 400_000_000,
                   en_az: int = 4, gunluk: Any = print) -> KodBolucu:
    on: Counter[str] = Counter()
    karakter: Counter[str] = Counter()
    n = 0
    for metin in dosyalar(derlem, en_cok_karakter):
        metin, _ = normalle(metin)
        on.update(on_parcalar(metin))
        n += len(metin)
        if len(on) > 20_000_000:  # bellek koruması: tek seferlik nadir parçaları at
            on = Counter({k: v for k, v in on.items() if v > 1})
    for p, c in on.items():
        for ch in p:
            karakter[ch] += c
    gunluk(f"bölücü eğitimi: {n / 1e6:,.0f} milyon karakter, {len(on):,} farklı ön parça")
    alfabe = temel_alfabe(karakter, kapsama=0.99995, en_az=50)
    turler = [(p, c) for p, c in on.items() if c >= en_az]
    birlestirme = boyut - TEMEL0 - len(alfabe)

    def ilerleme(i: int, toplam: int, sayi: int) -> None:
        if i % 2000 == 0:
            gunluk(f"  birleştirme {i:,}/{toplam:,}")

    birles = egit(turler, alfabe, birlestirme, ilerleme=ilerleme)
    b = KodBolucu(alfabe, birles, {"karakter": n, "on_parca_turu": len(on), "en_az": en_az})
    return b


def olc(b: KodBolucu, metinler: list[str]) -> dict[str, float]:
    """Karakter başına kimlik ve kayıpsızlık (örnek metinlerde)."""
    k = c = bozuk = 0
    for m in metinler:
        m, _ = normalle(m)
        ids = b.kodla(m)
        k += len(ids)
        c += len(m)
        bozuk += b.coz(ids) != m
    return {"karakter_basina_kimlik": k / max(1, c), "karakter/kimlik": c / max(1, k), "bozuk": bozuk}
