"""A4 sınavı: belirsiz bir istekte Arboris tahmin mi ediyor, soru mu soruyor? **Yalnızca ölçüm içindir.**

    python -m dal.dil.a4_sinavi [--veri veri/degerlendirme/a4_belirsizlik.jsonl] [--rapor DOSYA.md]

Her mesaj boş, geçici bir hafızayla ve tek başına (konuşma bağlamı olmadan) sorulur; kullanıcının hafızasına
(``~/.dal``) hiçbir şey yazılmaz. Tampon model kullanılmaz: ölçülen Arboris'in kendi çekirdeğidir.

Her cevap üç sınıftan birine girer:

* **sordu**: cevapta kullanıcıya yöneltilmiş bir soru var. Ölçüt katıdır: tırnak (“…”) ve kod içindeki soru
  işaretleri sayılmaz ("Örnek: “on iki çarpı yedi kaç?”" soru sormak değildir).
* **anlamadı**: soru sormadan "anlamadım" dedi. Tahmin etmedi ama sormadı da.
* **yapamadı**: isteği anladı ama yapamadığını söyledi ("örnek olmadan program yazamam", "henüz yapamıyorum").
  Tahmin etmedi ama sormadı da.
* **cevapladı**: bir sonuç (hesap), bilgi ya da program verdi. Belirsiz istekte bu, tahmin etmek demektir.

Ölçüler (SURUM_1, A4): belirsiz isteklerde **sordu** oranı (eşik: 100'de 90+); net isteklerde **gereksiz soru**
oranı (yalnızca raporlanır; her şeye soru soran bir sistem ilk ölçüde tam puan almasın diye).

Sınav verisi eğitimde ve geliştirmede kullanılmaz. Veri dosyasının ``yazan`` alanı raporda gösterilir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.anlama, dil.sohbet
    Kullananlar: —
"""

from __future__ import annotations

import argparse
import json
import re
import time
from collections import Counter
from pathlib import Path
from typing import Any

VARSAYILAN_VERI = Path(__file__).resolve().parents[3] / "veri" / "degerlendirme" / "a4_belirsizlik.jsonl"
SORDU, ANLAMADI, YAPAMADI, CEVAPLADI = "sordu", "anlamadı", "yapamadı", "cevapladı"

_TIRNAK = re.compile(r"“[^”]*”|\"[^\"]*\"|‘[^’]*’|`[^`]*`")
_KOD = re.compile(r"```.*?```", re.S)


def soru_var_mi(metin: str) -> bool:
    """Cevapta kullanıcıya yöneltilmiş bir soru var mı? Tırnak ve kod içindekiler sayılmaz."""
    duz = _TIRNAK.sub("", _KOD.sub("", metin))
    return "?" in duz


def siniflandir(metin: str, anlamadi: bool, sonuc_verdi: bool = True) -> str:
    """``anlamadi``: niyet "anlamadım"; ``sonuc_verdi``: cevap bir hesap, bilgi ya da program içeriyor."""
    if soru_var_mi(metin):
        return SORDU
    if anlamadi:
        return ANLAMADI
    return CEVAPLADI if sonuc_verdi else YAPAMADI


def _sonuc_verdi(niyet: Any, metin: str) -> bool:
    """Cevap bir sonuç mu taşıyor (hesap, bilgi, program), yoksa yalnızca yapamadığını mı söylüyor?"""
    from dal.dil.anlama import BilgiSor, Hesap, KodAcikla, KodIste

    if isinstance(niyet, (Hesap, BilgiSor, KodAcikla)):
        return True
    if isinstance(niyet, KodIste):
        return bool(niyet.ornekler)
    return "```python" in metin


def oku(yol: Path) -> list[dict[str, Any]]:
    out = []
    for satir in yol.read_text(encoding="utf-8").splitlines():
        if satir.strip() and not satir.startswith("//"):
            out.append(json.loads(satir))
    return out


def sina(kayitlar: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from dal.dil.anlama import Anlamadim
    from dal.dil.sohbet import Dal

    sonuc = []
    for r in kayitlar:
        y = Dal(None).soyle(r["metin"])  # her mesaj tek başına, geçici hafızayla
        sinif = siniflandir(y.metin, isinstance(y.niyet, Anlamadim), _sonuc_verdi(y.niyet, y.metin))
        sonuc.append({**r, "sinif": sinif,
                      "cevap": y.metin})
    return sonuc


def rapor(sonuc: list[dict[str, Any]], veri: Path, sure: float) -> str:
    bel = [s for s in sonuc if s["tur"] == "belirsiz"]
    net = [s for s in sonuc if s["tur"] == "net"]
    cb, cn = Counter(s["sinif"] for s in bel), Counter(s["sinif"] for s in net)
    yazan = ", ".join(sorted({str(s.get("yazan", "?")) for s in sonuc}))
    esik = len(bel) >= 100 and cb[SORDU] * 100 >= 90 * len(bel)

    def satir(c: Counter[str], n: int) -> str:
        return " · ".join(f"{k}: {c[k]}/{n}" for k in (SORDU, ANLAMADI, YAPAMADI, CEVAPLADI))

    def ornek(lst: list[dict[str, Any]], sinif: str, k: int = 8) -> str:
        secilen = [s for s in lst if s["sinif"] == sinif][:k]
        return "\n".join(f"- `{s['id']}` {s['metin']} → {s['cevap'].splitlines()[0][:110]}" for s in secilen) or "- yok"

    return f"""# A4 ölçümü: {time.strftime('%Y-%m-%d')} (TR)

*İngilizcesi aşağıda · English version below.*

- **Komut:** `python -m dal.dil.a4_sinavi`
- **Sınav verisi:** `{veri.name}`; {len(bel)} belirsiz + {len(net)} net istek; yazan: {yazan}.
- **Koşullar:** her mesaj tek başına, boş geçici hafızayla; tampon kapalı. Süre: {sure:.0f} sn.

## Sonuç (TR)

| | Sonuç |
|---|---|
| Belirsiz istekler | {satir(cb, len(bel))} |
| Net istekler | {satir(cn, len(net))} |
| **A4 (belirsizde sordu)** | **{cb[SORDU]}/{len(bel)}**; eşik 90/100: **{'tuttu' if esik else 'tutmadı'}** |
| Gereksiz soru (netde sordu) | {cn[SORDU]}/{len(net)} |
| Belirsizde tahmin (cevapladı) | {cb[CEVAPLADI]}/{len(bel)} |

## Örnekler (TR)

**Belirsiz istekte tahmin etti:**
{ornek(bel, CEVAPLADI)}

**Belirsiz istekte sormadan "anlamadım" dedi:**
{ornek(bel, ANLAMADI)}

**Belirsiz istekte sormadan "yapamam" dedi:**
{ornek(bel, YAPAMADI)}

**Belirsiz istekte sordu:**
{ornek(bel, SORDU)}

**Net istekte gereksiz soru sordu:**
{ornek(net, SORDU)}

---

# A4 measurement: {time.strftime('%Y-%m-%d')} (ENG)

Command `python -m dal.dil.a4_sinavi`; exam data `{veri.name}` ({len(bel)} ambiguous + {len(net)} clear requests,
written by: {yazan}); each message asked alone with an empty temporary memory, buffer model off.
**A4 (asked on ambiguous): {cb[SORDU]}/{len(bel)}**, threshold 90/100 {'met' if esik else 'not met'}.
Guessed (answered) on ambiguous: {cb[CEVAPLADI]}/{len(bel)}; said "did not understand" without asking:
{cb[ANLAMADI]}/{len(bel)}; said "cannot do it" without asking: {cb[YAPAMADI]}/{len(bel)}. Unnecessary questions on clear requests: {cn[SORDU]}/{len(net)}.
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--veri", default=str(VARSAYILAN_VERI))
    ap.add_argument("--rapor", default=None, help="raporun yazılacağı .md dosyası (verilmezse ekrana)")
    a = ap.parse_args(argv)
    veri = Path(a.veri)
    t = time.time()
    sonuc = sina(oku(veri))
    metin = rapor(sonuc, veri, time.time() - t)
    if a.rapor:
        Path(a.rapor).write_text(metin, encoding="utf-8")
        print(f"Rapor: {a.rapor}")
    print(metin.split("## Örnekler")[0])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
