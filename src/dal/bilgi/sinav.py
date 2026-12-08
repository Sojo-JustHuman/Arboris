"""Bilgi sınavı: derlemin kendi cümlelerinden otomatik sorular; Dal'ın cevapları puanlanır.

    python -m dal.bilgi sina --derlem D:\\dal\\veri\\derlem

Sorular elle yazılmaz (yoklama ölçümündeki çıkarıcılar): "Akçakale, Bitlis ilinin Ahlat ilçesine
bağlı bir köydür." → "Akçakale nerede?"; "Ahlat, Bitlis ilinin bir ilçesidir." → "Ahlat hangi
ilde?"; "Fransa'nın başkenti Paris" → "Fransa'nın başkenti neresi?". Ayrıca **uydurma adlarla**
sorular sorulur ("Zervaka'nın başkenti neresi?"): doğru cevap "bilmiyorum"dur.

Puanlar (aşamanın bitti ölçütü):

* **doğruluk:** cevap verilen sorularda beklenen bilginin cevapta geçme oranı (ölçüt ≥ %95);
* **kaynaksız cevap:** "Vikipedi" kaynağı yazılmamış cevap sayısı (ölçüt 0);
* **uydurmama:** uydurma adlarla sorulan sorularda "bilmiyorum" oranı (ölçüt %100);
* **kapsama:** sorulardan kaçına cevap verildi (bilgi için; ölçüt değil).

Aynı adla birden çok yer varsa (aynı adlı köyler) Dal hepsini listeler; beklenen yer listede
yoksa bu "eksik" sayılır (yanlış bilgi değil, listenin sınırı).

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: bilgi.dizin, onegitim.yokla
    Kullananlar: bilgi.__main__
"""

from __future__ import annotations

import random
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dal.bilgi.dizin import Dizin, anahtar


@dataclass
class Soru:
    tur: str
    metin: str
    bekle: list[str]  # cevapta geçmesi gerekenler (hepsi); boşsa "bilmiyorum" beklenir
    sonuc: str = ""
    cevap: str = ""


@dataclass
class SinavRaporu:
    sorular: list[Soru] = field(default_factory=list)

    def say(self, tur: str | None = None) -> dict[str, int]:
        s: dict[str, int] = defaultdict(int)
        for q in self.sorular:
            if tur is None or q.tur == tur:
                s[q.sonuc] += 1
        return dict(s)


def sorular_uret(derlem: Path, *, adet: int = 100, tohum: int = 0, parca_sayisi: int | None = None) -> list[Soru]:
    from dal.onegitim.yokla import _parca_tara

    parcalar = sorted(derlem.glob("parca-*.jsonl.gz"))
    rng = random.Random(tohum)
    if parca_sayisi:
        parcalar = rng.sample(parcalar, min(parca_sayisi, len(parcalar)))
    koy: list[dict[str, str]] = []
    ilce: list[dict[str, str]] = []
    bas: list[dict[str, str]] = []
    for p in parcalar:
        _, k, i, b = _parca_tara(str(p))
        koy += k
        ilce += i
        bas += b
    baskentler: dict[str, set[str]] = defaultdict(set)
    gen: dict[str, str] = {}
    for d in bas:
        baskentler[anahtar(d["x"])].add(d["y"])
        gen.setdefault(anahtar(d["x"]), d["x"] + d["gen"])
    out: list[Soru] = []
    for d in rng.sample(koy, min(adet, len(koy))):
        out.append(Soru("koy", f"{d['x']} nerede?", [d["y"], d["z"]]))
    for d in rng.sample(ilce, min(adet, len(ilce))):
        out.append(Soru("ilce", f"{d['x']} hangi ilde?", [d["y"]]))
    for x in rng.sample(sorted(baskentler), min(adet, len(baskentler))):
        out.append(Soru("baskent", f"{gen[x]} başkenti neresi?", sorted(baskentler[x])))
    return out


def uydurma_sorular(dizin: Dizin, adet: int = 30, tohum: int = 0) -> list[Soru]:
    rng = random.Random(tohum)
    hece = ["zer", "va", "ka", "mol", "tri", "pes", "nur", "gav", "ol", "dek", "su", "ran", "bel", "kiz", "por"]
    out: list[Soru] = []
    while len(out) < adet:
        ad = "".join(rng.choice(hece) for _ in range(3)).capitalize()
        if dizin.maddeler(ad) or dizin.ara([ad]):
            continue  # gerçekten var olan bir ad çıktıysa atla
        tur = len(out) % 3
        metin = [f"{ad}'nın başkenti neresi?", f"{ad} nerede?", f"{ad} kimdir?"][tur]
        out.append(Soru(["baskent", "nerede", "kimdir"][tur] + "-uydurma", metin, []))
    return out


def puanla(q: Soru, cevap: str) -> str:
    q.cevap = cevap
    bilmiyor = cevap.startswith("Bilmiyorum") or "anlayamadım" in cevap
    if not q.bekle:
        return "dogru" if bilmiyor else "uydurdu"
    if bilmiyor:
        return "bilmiyorum"
    if "Vikipedi" not in cevap:
        return "kaynaksiz"
    a = anahtar(cevap)
    if all(anahtar(b) in a for b in q.bekle) or (q.tur == "baskent" and any(anahtar(b) in a for b in q.bekle)):
        return "dogru"
    return "eksik" if "madde var" in cevap or "madde daha var" in cevap else "yanlis"


def sina(dal: Any, sorular: list[Soru]) -> SinavRaporu:
    r = SinavRaporu()
    for q in sorular:
        q.sonuc = puanla(q, dal.soyle(q.metin).kalip or "")
        r.sorular.append(q)
    return r


def rapor_metni(r: SinavRaporu) -> tuple[str, dict[str, Any]]:
    gercek = [q for q in r.sorular if q.bekle]
    uyd = [q for q in r.sorular if not q.bekle]
    dogru = sum(q.sonuc == "dogru" for q in gercek)
    yanlis = sum(q.sonuc == "yanlis" for q in gercek)
    cevapli = sum(q.sonuc in ("dogru", "yanlis", "eksik") for q in gercek)
    kaynaksiz = sum(q.sonuc == "kaynaksiz" for q in r.sorular)
    uydurmadi = sum(q.sonuc == "dogru" for q in uyd)
    dogruluk = dogru / max(1, dogru + yanlis)
    ozet = {"dogruluk": dogruluk, "kaynaksiz": kaynaksiz, "uydurmama": uydurmadi / max(1, len(uyd)),
            "kapsama": cevapli / max(1, len(gercek))}
    gecti = dogruluk >= 0.95 and kaynaksiz == 0 and uydurmadi == len(uyd)
    sat = ["# Bilgi sınavı", "",
           f"{len(gercek)} gerçek soru (derlemin kendi cümlelerinden), {len(uyd)} uydurma adla soru.", "",
           "## Ölçütler", "",
           f"- **Doğruluk** (cevap verilenlerde): %{dogruluk * 100:.1f} ({dogru} doğru, {yanlis} yanlış; ölçüt ≥ %95)",
           f"- **Kaynaksız cevap:** {kaynaksiz} (ölçüt 0)",
           f"- **Uydurmama:** uydurma adların {uydurmadi}/{len(uyd)}'inde “bilmiyorum” (ölçüt hepsi)",
           f"- **Kapsama:** gerçek soruların %{ozet['kapsama'] * 100:.1f}'ine cevap verildi (bilgi için)",
           "", f"**Sonuç: {'geçti' if gecti else 'geçmedi'}.**", "", "## Türlere göre", "",
           "| tür | doğru | yanlış | eksik (aynı adlı çok yer) | bilmiyorum | kaynaksız | uydurdu |", "|---|---|---|---|---|---|---|"]
    for tur in sorted({q.tur for q in r.sorular}):
        s = r.say(tur)
        sat.append(f"| {tur} | {s.get('dogru', 0)} | {s.get('yanlis', 0)} | {s.get('eksik', 0)} | "
                   f"{s.get('bilmiyorum', 0)} | {s.get('kaynaksiz', 0)} | {s.get('uydurdu', 0)} |")
    sat += ["", "## Yanlış, uydurulmuş ve kaynaksız cevaplar (hepsi)", ""]
    kotu = [q for q in r.sorular if q.sonuc in ("yanlis", "uydurdu", "kaynaksiz")]
    sat += [f"- **{q.metin}** (beklenen: {', '.join(q.bekle) or 'bilmiyorum'}) → {q.cevap[:300]}" for q in kotu] or ["- yok"]
    sat += ["", "## Örnek doğru cevaplar", ""]
    sat += [f"- **{q.metin}** → {q.cevap[:300]}" for q in [q for q in r.sorular if q.sonuc == "dogru"][:8]]
    sat += ["", "## “Bilmiyorum” denen gerçek sorulardan örnekler", ""]
    sat += [f"- **{q.metin}** (beklenen: {', '.join(q.bekle)}) → {q.cevap[:200]}"
            for q in [q for q in gercek if q.sonuc == "bilmiyorum"][:8]] or ["- yok"]
    ozet["gecti"] = gecti
    return "\n".join(sat), ozet
