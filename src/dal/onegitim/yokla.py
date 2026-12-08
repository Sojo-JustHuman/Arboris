"""Bilgi yoklaması: ön eğitimli model derlemde okuduğu bilgileri ne kadar biliyor?

    python -m dal.onegitim yokla --model model.dalm --bolucu bolucu.json --derlem veri/derlem --klasor yoklama/

Sorular elle yazılmaz; derlemin kendi cümlelerinden kalıplarla çıkarılır:

- ``koy-il``     "Akçakale, Bitlis ilinin Ahlat ilçesine bağlı bir köydür." → hangi il?
- ``koy-ilce``   aynı cümle, il verilmişken → hangi ilçe? (seçenekler aynı ilin ilçeleri)
- ``ilce-il``    "Ahlat, Bitlis ilinin bir ilçesidir." → hangi il?
- ``baskent``    "Fransa'nın başkenti Paris" → hangi şehir? (derlemde kaç kez geçtiğine göre gruplanır)

İki ölçü:

- **Seçmeli:** doğru cevap ve aynı türden 9 yanlış cevapla 10 cümle kurulur; model hangisine en
  yüksek olasılığı veriyor? Şans %10.
- **Üretim:** cümlenin başı verilir, model devamını (açgözlü) yazar; doğru cevapla mı başlıyor?

**Kontrol:** derlemin eğitime girmeyen parçasında (bölücünün ölçüm parçası, ön eğitimin doğrulama
parçası) geçen bilgiler. Model bunları hiç okumadı; orada şansın üstüne çıkması, cevabı adın
kendisinden tahmin ettiğini gösterir (ör. köy adından bölgeyi), bilgiyi hatırladığını değil.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: bolucu.bpe, onegitim.uret
    Kullananlar: bilgi.sinav, onegitim.__main__
"""

from __future__ import annotations

import argparse
import gzip
import json
import random
import re
import time
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import asdict, dataclass, field
from multiprocessing import Pool
from pathlib import Path
from typing import Any

BUYUK = "A-ZÇĞİÖŞÜÂÎÛ"
KUCUK = "a-zçğıöşüâîû"
_AD = rf"[{BUYUK}][^\s,()\[\]'’]*"
_ADLAR = rf"{_AD}(?: {_AD}){{0,2}}"
_YER = rf"[{BUYUK}][{KUCUK}]+(?: [{BUYUK}][{KUCUK}]+)?"
KOY = re.compile(rf"^(?P<x>{_ADLAR}), (?P<y>{_YER}) ilinin (?P<z>{_YER}) ilçesine bağlı bir "
                 r"(?P<t>köy|mahalle|belde)(?P<ek>dir|dür|dır|dur)\b")
ILCE = re.compile(rf"^(?P<x>{_ADLAR}), (?P<y>{_YER}) ilinin bir ilçesidir\b")
BASKENT = re.compile(rf"(?<![{BUYUK}{KUCUK}])(?P<x>{_AD}(?: {_AD}){{0,3}})(?P<gen>['’](?:n[ıiuü]n|[ıiuü]n)) "
                     rf"başkenti (?P<y>[{BUYUK}][{KUCUK}]+(?: [{BUYUK}][{KUCUK}]+)?)(?=['’]|[.,;:]| (?:ve|idi|oldu|olmuştur|olan)\b|$)")
ILISKILER = ("koy-il", "koy-ilce", "ilce-il", "baskent")
SECENEK = 10


# --------------------------------------------------------------------------------------- çıkarma

def _paragraflar(parca: Path) -> Iterator[str]:
    with gzip.open(parca, "rt", encoding="utf-8") as f:
        for line in f:
            yield from json.loads(line)["paragraflar"]


def _parca_tara(yol: str) -> tuple[str, list[dict[str, str]], list[dict[str, str]], list[dict[str, str]]]:
    koy: list[dict[str, str]] = []
    ilce: list[dict[str, str]] = []
    baskent: list[dict[str, str]] = []
    for p in _paragraflar(Path(yol)):
        if m := KOY.match(p):
            koy.append(m.groupdict())
        elif m := ILCE.match(p):
            ilce.append(m.groupdict())
        if "başkenti " in p:
            baskent.extend(m.groupdict() for m in BASKENT.finditer(p))
    return Path(yol).name, koy, ilce, baskent


@dataclass
class Bilgi:
    iliski: str
    sablon: str  # "{}" cevabın yeri
    cevap: str
    secenekler: list[str]  # cevap dahil, karışık
    baslangic: str  # üretim için cümlenin başı
    gorulme: int  # eğitim parçalarında kaç kez geçti
    kontrol: bool  # yalnızca eğitime girmeyen parçada geçti
    sonuc: dict[str, Any] = field(default_factory=dict)


def _kontrol_parcasi(bolucu: Path, parcalar: list[Path]) -> Path:
    bilgi = json.loads(bolucu.read_text(encoding="utf-8")).get("bilgi", {})
    olcum = bilgi.get("olcum_parcasi")
    return next((p for p in parcalar if p.name == olcum), parcalar[-1])


def cikar(derlem: Path, kontrol_adi: str, isci: int, log: Any) -> dict[str, list[tuple[dict[str, str], bool]]]:
    """Her ilişki için (eşleşme, eğitimde mi) listesi."""
    parcalar = sorted(derlem.glob("parca-*.jsonl.gz"))
    out: dict[str, list[tuple[dict[str, str], bool]]] = {"koy": [], "ilce": [], "baskent": []}
    t0 = time.time()
    with Pool(isci) as havuz:
        for i, (ad, koy, ilce, bas) in enumerate(havuz.imap_unordered(_parca_tara, [str(p) for p in parcalar]), 1):
            egitimde = ad != kontrol_adi
            out["koy"] += [(d, egitimde) for d in koy]
            out["ilce"] += [(d, egitimde) for d in ilce]
            out["baskent"] += [(d, egitimde) for d in bas]
            log(f"  tarandı {i}/{len(parcalar)} [{(time.time() - t0) / 60:.1f} dk]")
    return out


def _secenekler(cevap: str, havuz: list[str], rng: random.Random) -> list[str]:
    digerleri = sorted({h for h in havuz if h != cevap})
    s = [cevap, *rng.sample(digerleri, min(SECENEK - 1, len(digerleri)))]
    rng.shuffle(s)
    return s


def bilgiler(es: dict[str, list[tuple[dict[str, str], bool]]], adet: int, kontrol_adet: int,
             tohum: int = 0) -> list[Bilgi]:
    rng = random.Random(tohum)
    out: list[Bilgi] = []
    iller = sorted({d["y"] for d, _ in es["koy"]} | {d["y"] for d, _ in es["ilce"]})

    def sec(adaylar: list[Bilgi]) -> list[Bilgi]:
        gor = [b for b in adaylar if not b.kontrol]
        kon = [b for b in adaylar if b.kontrol]
        rng.shuffle(gor)
        rng.shuffle(kon)
        return gor[:adet] + kon[:kontrol_adet]

    # köyler: aynı adlı köyler başka illerde de olabilir → yalnızca tek ile bağlanan adlar
    il_say: dict[str, set[str]] = defaultdict(set)
    for d, _ in es["koy"]:
        il_say[d["x"]].add(d["y"])
    ilceler: dict[str, set[str]] = defaultdict(set)
    for d, _ in es["koy"]:
        ilceler[d["y"]].add(d["z"])
    ilce_say: dict[str, set[str]] = defaultdict(set)
    goruldu: dict[str, list[bool]] = defaultdict(list)
    tek: dict[str, dict[str, str]] = {}
    for d, e in es["koy"]:
        if len(il_say[d["x"]]) == 1:
            goruldu[d["x"]].append(e)
            ilce_say[d["x"]].add(d["z"])
            tek[d["x"]] = d
    koy_il, koy_ilce = [], []
    for x, d in tek.items():
        g = sum(goruldu[x])
        kon = g == 0
        tail = f" ilinin {d['z']} ilçesine bağlı bir {d['t']}{d['ek']}."
        koy_il.append(Bilgi("koy-il", f"{x}, {{}}{tail}", d["y"], _secenekler(d["y"], iller, rng), f"{x},", g, kon))
        if len(ilceler[d["y"]]) >= 4 and len(ilce_say[x]) == 1:
            koy_ilce.append(Bilgi("koy-ilce", f"{x}, {d['y']} ilinin {{}} ilçesine bağlı bir {d['t']}{d['ek']}.",
                                  d["z"], _secenekler(d["z"], sorted(ilceler[d["y"]]), rng),
                                  f"{x}, {d['y']} ilinin", g, kon))
    out += sec(koy_il) + sec(koy_ilce)

    il_ilce: dict[str, set[str]] = defaultdict(set)
    ilce_gor: dict[str, list[bool]] = defaultdict(list)
    for d, e in es["ilce"]:
        il_ilce[d["x"]].add(d["y"])
        ilce_gor[d["x"]].append(e)
    ilce_il = []
    for x, ys in il_ilce.items():
        if len(ys) == 1:
            y = next(iter(ys))
            g = sum(ilce_gor[x])
            ilce_il.append(Bilgi("ilce-il", f"{x}, {{}} ilinin bir ilçesidir.", y, _secenekler(y, iller, rng),
                                 f"{x},", g, g == 0))
    out += sec(ilce_il)

    # başkentler: bir ülke için birden çok başkent geçebilir (tarih) → en sık olan, açık farkla
    # cümle başındaki büyük harfli sözcük ada yapışabilir ("Bugün Türkiye'nin"): adın sonundaki
    # sözcükler kendi başına daha sık geçen bir ad ise ona katılır
    ad_say = Counter(d["x"] for d, _ in es["baskent"])

    def kok(x: str) -> str:
        w = x.split()
        for i in range(1, len(w)):
            son = " ".join(w[i:])
            if ad_say[son] > ad_say[x]:
                return son
        return x

    sayim: dict[str, Counter[str]] = defaultdict(Counter)
    gen: dict[str, Counter[str]] = defaultdict(Counter)
    egitim_say: Counter[tuple[str, str]] = Counter()
    for d, e in es["baskent"]:
        x = kok(d["x"])
        sayim[x][d["y"]] += 1
        gen[x][d["gen"]] += 1
        if e:
            egitim_say[(x, d["y"])] += 1
    sehirler = sorted({y for c in sayim.values() for y in c})
    bas = []
    for x, c in sayim.items():
        (y, n), *geri = c.most_common()
        if geri and geri[0][1] * 2 > n:
            continue  # belirsiz
        g = egitim_say[(x, y)]
        gx = gen[x].most_common(1)[0][0]
        bas.append(Bilgi("baskent", f"{x}{gx} başkenti {{}}.", y, _secenekler(y, sehirler, rng),
                         f"{x}{gx} başkenti", g, g == 0))
    rng.shuffle(bas)
    out += [b for b in bas if not b.kontrol] + [b for b in bas if b.kontrol][:kontrol_adet]
    return out


# --------------------------------------------------------------------------------------- ölçme

def olc(model: Any, b: Any, ogeler: list[Bilgi], cihaz: Any, log: Any, yigin: int = 64) -> None:
    import torch

    cumleler: list[tuple[int, str, list[int]]] = []
    for i, o in enumerate(ogeler):
        for s in o.secenekler:
            cumleler.append((i, s, [1, *b.kodla(o.sablon.format(s))][: model.ayar.baglam]))
    puan: dict[tuple[int, str], float] = {}
    with torch.no_grad():
        for k in range(0, len(cumleler), yigin):
            parti = cumleler[k:k + yigin]
            n = max(len(t) for _, _, t in parti)
            x = torch.zeros((len(parti), n), dtype=torch.long)
            maske = torch.zeros((len(parti), n - 1))
            for j, (_, _, t) in enumerate(parti):
                x[j, : len(t)] = torch.tensor(t)
                maske[j, : len(t) - 1] = 1
            x = x.to(cihaz)
            logit, _ = model(x)
            lp = torch.log_softmax(logit[:, :-1].float(), -1).gather(-1, x[:, 1:, None])[..., 0].cpu()
            for j, (i, s, _) in enumerate(parti):
                puan[(i, s)] = float((lp[j] * maske[j]).sum())
            if (k // yigin) % 50 == 0:
                log(f"  seçmeli {min(k + yigin, len(cumleler))}/{len(cumleler)}")
        for i, o in enumerate(ogeler):
            en = max(o.secenekler, key=lambda s: puan[(i, s)])
            ids = [1, *b.kodla(o.baslangic)]
            yeni = model.uret(ids, 8, sicaklik=0, dur={1, 2, 4 + 0x0A})
            devam = b.coz(ids[1:] + [t for t in yeni if t > 3])[len(b.coz(ids[1:])):]
            o.sonuc = {"secilen": en, "secmeli": en == o.cevap, "devam": devam.strip(),
                       "uretim": _basliyor(devam, o.cevap)}
            if i % 200 == 0:
                log(f"  üretim {i + 1}/{len(ogeler)}")


def _basliyor(devam: str, cevap: str) -> bool:
    d = devam.strip().lower()
    c = cevap.lower()
    return d.startswith(c) and (len(d) == len(c) or not d[len(c)].isalpha())


# --------------------------------------------------------------------------------------- rapor

def _oran(ogeler: list[Bilgi], anahtar: str) -> str:
    if not ogeler:
        return "—"
    n = sum(o.sonuc[anahtar] for o in ogeler)
    return f"%{100 * n / len(ogeler):.1f} ({n}/{len(ogeler)})"


def _sans(ogeler: list[Bilgi]) -> str:
    if not ogeler:
        return "—"
    return f"%{100 * sum(1 / len(o.secenekler) for o in ogeler) / len(ogeler):.1f}"


def rapor(ogeler: list[Bilgi], sayilar: dict[str, int], model_adi: str, sure: float) -> str:
    sat = ["# Bilgi yoklaması", "",
           f"Model: `{model_adi}`. Süre {sure / 60:.1f} dk. Sorular derlemin kendi cümlelerinden kalıpla "
           "çıkarıldı; hiçbiri elle yazılmadı.", "",
           "**Seçmeli:** doğru cevap ve aynı türden yanlışlarla kurulan cümleler arasında modelin en olası "
           "bulduğu doğru mu (şans sütunu: rastgele seçmenin beklenen başarısı). **Üretim:** cümlenin başı "
           "verilince modelin yazdığı devam doğru cevapla mı başlıyor. **Kontrol:** yalnızca eğitime girmeyen "
           "parçada geçen bilgiler; model bunları hiç okumadı.", "",
           "## Derlemde bulunan eşleşmeler", "",
           "| kalıp | eşleşme |", "|---|---|"]
    sat += [f"| {k} | {v:,} |" for k, v in sayilar.items()]
    sat += ["", "## Sonuç", "", "| ilişki | grup | soru | seçmeli | şans | üretim |", "|---|---|---|---|---|---|"]
    for il in ILISKILER:
        grup = [o for o in ogeler if o.iliski == il]
        for ad, g in (("eğitimde görüldü", [o for o in grup if not o.kontrol]),
                      ("**kontrol** (hiç görülmedi)", [o for o in grup if o.kontrol])):
            if g:
                sat.append(f"| {il} | {ad} | {len(g)} | {_oran(g, 'secmeli')} | {_sans(g)} | {_oran(g, 'uretim')} |")
    bas = [o for o in ogeler if o.iliski == "baskent" and not o.kontrol]
    if bas:
        sat += ["", "## Başkentler: derlemde kaç kez geçtiğine göre", "",
                "| eğitimde geçme sayısı | soru | seçmeli | şans | üretim |", "|---|---|---|---|---|"]
        for ad, a, z in (("1", 1, 1), ("2–4", 2, 4), ("5–19", 5, 19), ("20+", 20, 10**9)):
            g = [o for o in bas if a <= o.gorulme <= z]
            if g:
                sat.append(f"| {ad} | {len(g)} | {_oran(g, 'secmeli')} | {_sans(g)} | {_oran(g, 'uretim')} |")
    sat += ["", "## Örnekler", "", "Her ilişkiden ilk 8 soru (eğitimde görülen), modelin seçtiği ve yazdığı:", ""]
    for il in ILISKILER:
        g = [o for o in ogeler if o.iliski == il and not o.kontrol][:8]
        if not g:
            continue
        sat += [f"### {il}", "", "| cümle | doğru | seçilen | model yazdı |", "|---|---|---|---|"]
        for o in g:
            isaret = "" if o.sonuc["secmeli"] else " ✗"
            devam = o.sonuc["devam"].replace("|", "/")[:60]
            sat.append(f"| {o.sablon.format('___')} | {o.cevap} | {o.sonuc['secilen']}{isaret} | "
                       f"{o.baslangic} **{devam}** |")
        sat.append("")
    sat += ["## Sınırlar (dürüstçe)", "",
            "- Sorular modelin okuduğu cümle biçiminde soruluyor. Bu, bilginin modelde **bulunup "
            "bulunmadığını** ölçer; \"Türkiye'nin başkenti neresi?\" gibi soru biçiminde kullanılabilirliğini "
            "değil.",
            "- Seçmeli puan cümlenin toplam olasılığıdır; kısa adlar biraz kayırılır. Kontrol grubu aynı "
            "kayırmaya tabidir, bu yüzden asıl karşılaştırma görülen–kontrol farkıdır.",
            "- Kalıplar derlemin yazım alışkanlıklarına göre yazıldı; eşleşme sayıları yukarıda. Kaçan "
            "cümleler sonucu değiştirmez, yalnızca soru sayısını azaltır.", ""]
    return "\n".join(sat)


# --------------------------------------------------------------------------------------- komut

def main(argv: list[str] | None = None) -> int:
    import os

    import torch

    from dal.bolucu.bpe import Bolucu
    from dal.onegitim.uret import yukle

    ap = argparse.ArgumentParser(prog="python -m dal.onegitim yokla")
    ap.add_argument("--model", required=True)
    ap.add_argument("--bolucu", required=True)
    ap.add_argument("--derlem", required=True)
    ap.add_argument("--klasor", required=True)
    ap.add_argument("--adet", type=int, default=300, help="her ilişkiden eğitimde görülmüş soru sayısı")
    ap.add_argument("--kontrol-adet", type=int, default=150, help="her ilişkiden kontrol sorusu sayısı")
    ap.add_argument("--isci", type=int, default=None)
    ap.add_argument("--cihaz", default="auto")
    a = ap.parse_args(argv)

    klasor = Path(a.klasor)
    klasor.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    def log(m: str) -> None:
        print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)

    derlem = Path(a.derlem)
    parcalar = sorted(derlem.glob("parca-*.jsonl.gz"))
    if len(parcalar) < 2:
        raise SystemExit(f"{derlem} içinde en az iki parça olmalı")
    kontrol = _kontrol_parcasi(Path(a.bolucu), parcalar)
    log(f"derlem taranıyor: {len(parcalar)} parça; kontrol parçası {kontrol.name}")
    es = cikar(derlem, kontrol.name, a.isci or max(1, (os.cpu_count() or 2) - 1), log)
    sayilar = {"köy/mahalle cümlesi": len(es["koy"]), "ilçe cümlesi": len(es["ilce"]),
               "başkent geçişi": len(es["baskent"])}
    log("eşleşmeler: " + ", ".join(f"{k} {v:,}" for k, v in sayilar.items()))
    ogeler = bilgiler(es, a.adet, a.kontrol_adet)
    log(f"{len(ogeler)} soru: " + ", ".join(f"{il} {sum(o.iliski == il for o in ogeler)}" for il in ILISKILER))

    cihaz = torch.device("cuda" if a.cihaz == "auto" and torch.cuda.is_available() else
                         ("cpu" if a.cihaz == "auto" else a.cihaz))
    model = yukle(a.model).to(cihaz).eval()
    b = Bolucu.yukle(a.bolucu, model.ayar.sozluk)
    log(f"model yüklendi ({cihaz}); ölçülüyor")
    olc(model, b, ogeler, cihaz, log)

    with (klasor / "yoklama.jsonl").open("w", encoding="utf-8") as f:
        for o in ogeler:
            f.write(json.dumps(asdict(o), ensure_ascii=False) + "\n")
    (klasor / "yoklama.md").write_text(rapor(ogeler, sayilar, Path(a.model).name, time.time() - t0),
                                       encoding="utf-8")
    log(f"bitti: {klasor / 'yoklama.md'}")
    return 0
