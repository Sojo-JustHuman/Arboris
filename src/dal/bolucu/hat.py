"""Derlemden sözcük bölücü: say → eğit → ölç → kaydet. Tek komut:

    python -m dal.bolucu egit <derlem klasörü> --cikti <klasör> [--birlestirme 48000] [--en-az 3]

Derlemin **son parçası eğitime girmez**; ölçümler onun üzerinde yapılır.
Çıktılar: ``bolucu.json`` (bölücü), ``sayim.tsv.gz`` (ön parça sıklıkları; yeniden eğitim için),
``rapor.md`` (ölçümler).

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: bolucu.bpe, bolucu.on_bolme, derlem.satir, dongu.ilerleme
    Kullananlar: bolucu.__main__
"""

from __future__ import annotations

import gzip
import json
import multiprocessing as mp
import os
import time
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from dal.bolucu.bpe import TEMEL0, Bolucu, egit, temel_alfabe
from dal.bolucu.on_bolme import BOSLUK, normalle, on_parcalar
from dal.derlem.satir import paragraflar as satir_paragraflari
from dal.dongu.ilerleme import bildir

HAT_SURUMU = 2  # 2: kayıpsız boşluklar ve gerçek ▁, alfabe kapsaması %99,99
VARSAYILAN_BOYLAR = (8_000, 16_000, 32_000, 48_000)
_BICIMBIRIM = Path(__file__).resolve().parents[3] / "veri" / "degerlendirme" / "bicimbirim.tsv"


def _paragraflar(parca: Path) -> Iterator[str]:
    with gzip.open(parca, "rt", encoding="utf-8") as f:
        for line in f:
            yield from satir_paragraflari(json.loads(line))


def _say(parca: str) -> tuple[Counter[str], Counter[str]]:
    turler: Counter[str] = Counter()
    for p in _paragraflar(Path(parca)):
        turler.update(on_parcalar(normalle(p)))
    karakter: Counter[str] = Counter()
    for t, n in turler.items():
        for ch in t:
            karakter[ch] += n
    return turler, karakter


def say(parcalar: list[Path], isci: int, log: Any) -> tuple[Counter[str], Counter[str]]:
    turler: Counter[str] = Counter()
    karakter: Counter[str] = Counter()
    t0 = time.time()
    with mp.Pool(isci) as havuz:
        for i, (t, k) in enumerate(havuz.imap_unordered(_say, [str(p) for p in parcalar]), 1):
            turler.update(t)
            karakter.update(k)
            bildir(40 * i / len(parcalar), ozet=f"sayım {i}/{len(parcalar)} parça")
            log(f"  sayım {i}/{len(parcalar)} parça, {len(turler):,} farklı ön parça [{(time.time() - t0) / 60:.1f} dk]")
    return turler, karakter


# --------------------------------------------------------------------------------------- ölçüm


def bicimbirim_listesi(yol: Path = _BICIMBIRIM) -> list[list[str]]:
    out = []
    for line in yol.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.append(line.split("+"))
    return out


def _sinirlar(parcalar: list[str]) -> set[int]:
    s, k = set(), 0
    for p in parcalar[:-1]:
        k += len(p)
        s.add(k)
    return s


def sinir_uyumu(b: Bolucu, liste: list[list[str]]) -> dict[str, Any]:
    """Bölücünün sözcük içi sınırları ile elle konmuş biçimbirim sınırlarının uyumu."""
    dogru = tahmin = altin = 0
    ornekler = []
    for bb in liste:
        sozcuk = "".join(bb)
        parca = b.parcala(sozcuk)  # baştaki sanal boşluk sayesinde cümle içindeki gibi: "▁sözcük"
        parca = [p.removeprefix(BOSLUK) for p in parca]
        parca = [p for p in parca if p]
        if "".join(parca) != sozcuk:  # bayt yedeğine düştüyse karşılaştırma anlamsız
            continue
        a, t = _sinirlar(bb), _sinirlar(parca)
        dogru += len(a & t)
        tahmin += len(t)
        altin += len(a)
        ornekler.append(("+".join(bb), "·".join(parca)))
    kesinlik = dogru / tahmin if tahmin else 0.0
    duyarlilik = dogru / altin if altin else 0.0
    f1 = 2 * kesinlik * duyarlilik / (kesinlik + duyarlilik) if kesinlik + duyarlilik else 0.0
    return {"kesinlik": kesinlik, "duyarlilik": duyarlilik, "f1": f1, "sozcuk": len(ornekler),
            "ornekler": ornekler}


def olc(b: Bolucu, paragraflar: list[str]) -> dict[str, float]:
    kimlik = sozcuk = karakter = bayt = tek = harf_sozcuk = 0
    gidis_donus_hata = 0
    for p in paragraflar:
        ids = b.kodla(p)
        kimlik += len(ids)
        sozcuk += len(p.split())
        karakter += len(p)
        bayt += sum(1 for i in ids if 4 <= i < TEMEL0)
        if b.coz(ids) != normalle(p):
            gidis_donus_hata += 1
        for op in on_parcalar(normalle(p)):
            if op.startswith(BOSLUK) and len(op) > 1 and op[1].isalpha():
                harf_sozcuk += 1
                if len(b._on_parca(op)) == 1:
                    tek += 1
    return {
        "kimlik_sozcuk": kimlik / max(sozcuk, 1),
        "karakter_kimlik": karakter / max(kimlik, 1),
        "tek_parca": tek / max(harf_sozcuk, 1),
        "bayt_orani": bayt / max(kimlik, 1),
        "gidis_donus_hata": float(gidis_donus_hata),
        "paragraf": float(len(paragraflar)),
    }


ORNEK_CUMLELER = [
    "Evlerimizden çıktığımızda yağmur başlamıştı.",
    "Türkiye'nin başkenti Ankara'dır ve 1923'ten beri başkenttir.",
    "Öğrencilerimizin çoğu matematikte zorlanmadıklarını söylediler.",
    "Kuantum alan teorisinde parçacıklar, alanların uyarılmış hâlleridir.",
    "Fonksiyonun türevi, x = 3 noktasında 12'ye eşittir.",
]


# --------------------------------------------------------------------------------------- ana akış


def kaynak_coz(tanim: str | Path) -> tuple[Path, int | None]:
    """``klasor`` ya da ``klasor@N`` (o kaynaktan en çok N eğitim parçası). Windows yolundaki ``D:`` bozulmasın
    diye ayıraç ``@``."""
    s = str(tanim)
    if "@" in s:
        yol, n = s.rsplit("@", 1)
        return Path(yol), int(n)
    return Path(s), None


def hazirla(derlem: str | Path | list[str | Path], cikti: str | Path, *, birlestirme: int = 48_000, en_az: int = 3,
            kapsama: float = 0.9999,
            isci: int | None = None, olcum_paragraf: int = 20_000, boylar: tuple[int, ...] = VARSAYILAN_BOYLAR,
            sessiz: bool = False) -> dict[str, Any]:
    tanimlar = derlem if isinstance(derlem, list) else [derlem]
    cikti = Path(cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    def log(msg: str) -> None:
        if not sessiz:
            print(msg, flush=True)

    # Her kaynağın son parçası ölçüme ayrılır (eğitime girmez). İlk kaynak ana kaynaktır: rapor onun
    # ölçüm parçasıyla yazılır; öbürlerinin ölçüm parçaları da bilgiye kaydedilir (kodlama onları
    # doğrulama için kullanır).
    egitim: list[Path] = []
    olcum_parcalari: dict[str, str] = {}
    deneme_yollari: list[Path] = []
    for tanim in tanimlar:
        klasor, en_cok = kaynak_coz(tanim)
        parcalar = sorted(klasor.glob("parca-*.jsonl.gz"))
        if len(parcalar) < 2:
            raise SystemExit(f"{klasor}: en az iki derlem parçası gerekli (biri ölçüm için ayrılır)")
        secilen_p = parcalar[:-1] if en_cok is None else parcalar[:-1][:en_cok]
        egitim += secilen_p
        olcum_parcalari[klasor.name] = parcalar[-1].name
        deneme_yollari.append(parcalar[-1])
        log(f"kaynak {klasor.name}: {len(secilen_p)}/{len(parcalar) - 1} parça eğitime, ölçüm {parcalar[-1].name}")
    derlem0 = kaynak_coz(tanimlar[0])[0]
    deneme = deneme_yollari[0]
    kaynak_yol = derlem0 / "kaynak.json"
    kaynak = json.loads(kaynak_yol.read_text(encoding="utf-8")) if kaynak_yol.exists() else {}
    isci = isci or max(1, (os.cpu_count() or 2) - 1)
    log(f"{len(egitim)} parça eğitim, {len(deneme_yollari)} parça ölçüm; {isci} işçi")

    turler, karakter = say(egitim, isci, log)
    t_say = time.time() - t0
    toplam_op = sum(turler.values())
    with gzip.open(cikti / "sayim.tsv.gz", "wt", encoding="utf-8") as f:
        for t, n in turler.most_common():
            if n < 2:
                break
            f.write(f"{t}\t{n}\n")
    alfabe = temel_alfabe(karakter, kapsama=kapsama)
    secilen = [(t, n) for t, n in turler.items() if n >= en_az]
    secilen.sort(key=lambda tn: (-tn[1], tn[0]))  # belirlenimli sıra
    kapsanan = sum(n for _, n in secilen)
    log(f"{len(turler):,} farklı ön parça; {len(secilen):,} tanesi ≥{en_az} kez (geçişlerin %{100 * kapsanan / toplam_op:.2f}'si); "
        f"alfabe {len(alfabe)} karakter")
    del turler

    t1 = time.time()

    def ilerleme(i: int, n: int, c: int) -> None:
        if i % 2000 == 0 or i == n:
            bildir(40 + 55 * i / max(n, 1), ozet=f"birleştirme {i:,}/{n:,}")
            log(f"  birleştirme {i:,}/{n:,} (son çiftin sıklığı {c:,}) [{(time.time() - t1) / 60:.1f} dk]")

    birlestirmeler = egit(secilen, alfabe, birlestirme, ilerleme=ilerleme)
    t_egit = time.time() - t1
    del secilen

    bilgi = {
        "hat_surumu": HAT_SURUMU,
        "derlem": {k: kaynak.get(k) for k in ("kaynak_dosya", "kaynak_sha1", "site", "lisans", "hat_surumu", "olusturma")
                   if k in kaynak},
        "egitim_parcalari": [p.name for p in egitim], "olcum_parcasi": deneme.name,
        "olcum_parcalari": olcum_parcalari, "kaynaklar": [str(kaynak_coz(x)[0].name) for x in tanimlar],
        "en_az_siklik": en_az, "birlestirme": len(birlestirmeler),
        "on_parca_gecisi": toplam_op, "karakter_kapsama": kapsama,
        "olusturma": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "not": ("Vikipedi (CC BY-SA 4.0) metninden öğrenildi; birleştirme listesi o metinden türetilmiştir."
                if len(tanimlar) == 1 else
                "İnsan yazımı açık lisanslı derlemlerden öğrenildi (kaynaklar listesi; lisanslar her derlemin kaynak.json'unda)."),
    }
    tam = Bolucu(alfabe, birlestirmeler, bilgi)
    tam.kaydet(cikti / "bolucu.json")
    log(f"kaydedildi: {cikti / 'bolucu.json'} (en büyük sözlük {tam.boyut:,})")

    # ölçüm
    log("ölçülüyor…")
    deneme_p = [p for _, p in zip(range(olcum_paragraf), _paragraflar(deneme), strict=False)]
    liste = bicimbirim_listesi()
    sonuclar = []
    sonuclar_diger: list[tuple[str, dict[str, float]]] = []
    for boy in sorted({min(b, tam.boyut) for b in boylar}):
        b = Bolucu(alfabe, birlestirmeler, bilgi, boyut=boy)
        m = olc(b, deneme_p)
        u = sinir_uyumu(b, liste)
        ornek = [(c, " ".join(b.parcala(c))) for c in ORNEK_CUMLELER]
        sonuclar.append((boy, m, u, ornek))
        log(f"  {boy:,}: {m['kimlik_sozcuk']:.2f} kimlik/sözcük, ek sınırı F1 {u['f1']:.2f}")

    for yol in deneme_yollari[1:]:
        dp = [p for _, p in zip(range(olcum_paragraf // 4), _paragraflar(yol), strict=False)]
        b = Bolucu(alfabe, birlestirmeler, bilgi, boyut=min(32_000, tam.boyut))
        m = olc(b, dp)
        log(f"  {yol.parent.name} ({min(32_000, tam.boyut):,} sözlük): {m['kimlik_sozcuk']:.2f} kimlik/sözcük")
        sonuclar_diger.append((yol.parent.name, m))
    meta = {"t_say": t_say, "t_egit": t_egit, "toplam_op": toplam_op, "alfabe": alfabe,
            "secilen": len(birlestirmeler), "kaynak": kaynak, "deneme": deneme.name,
            "en_az": en_az, "kapsama": kapsama, "toplam_sure": time.time() - t0, "diger": sonuclar_diger}
    (cikti / "rapor.md").write_text(rapor(sonuclar, meta), encoding="utf-8")
    log(f"bitti [{(time.time() - t0) / 60:.1f} dk]. rapor: {cikti / 'rapor.md'}")
    return {"sonuclar": sonuclar, "meta": meta}


def _y(x: float) -> str:
    return f"%{100 * x:.1f}".replace(".", ",")


def rapor(sonuclar: list[Any], meta: dict[str, Any]) -> str:
    k = meta["kaynak"]
    lines = [
        "# Sözcük bölücü raporu", "",
        f"- derlem: `{k.get('kaynak_dosya', '?')}`, derlem hattı sürümü {k.get('hat_surumu', '?')}; ölçüm parçası `{meta['deneme']}` (eğitime girmedi)",
        f"- bölücü hattı sürümü {HAT_SURUMU}; ön parça geçişi {meta['toplam_op']:,}; en az sıklık {meta['en_az']}",
        f"- alfabe: {len(meta['alfabe'])} karakter (kapsama {meta['kapsama']}); birleştirme: {meta['secilen']:,}",
        f"- süre: sayım {meta['t_say'] / 60:.1f} dk, eğitim {meta['t_egit'] / 60:.1f} dk, toplam {meta['toplam_sure'] / 60:.1f} dk",
        "",
        "## Sözlük boyuna göre",
        "",
        "| sözlük | kimlik / sözcük | karakter / kimlik | tek parça sözcük | bayt yedeği | gidiş-dönüş hatası | ek sınırı kesinlik | duyarlılık | F1 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for boy, m, u, _ in sonuclar:
        lines.append(
            f"| {boy:,} | {m['kimlik_sozcuk']:.2f} | {m['karakter_kimlik']:.2f} | {_y(m['tek_parca'])} | "
            f"{_y(m['bayt_orani'])} | {int(m['gidis_donus_hata'])} / {int(m['paragraf']):,} | "
            f"{_y(u['kesinlik'])} | {_y(u['duyarlilik'])} | {u['f1']:.2f} |")
    lines += ["", "Ek sınırı ölçümü: elle bölünmüş "
              f"{sonuclar[0][2]['sozcuk']} sözcük (`veri/degerlendirme/bicimbirim.tsv`). Kesinlik: bölücünün koyduğu "
              "sınırların ne kadarı gerçek ek sınırı; duyarlılık: gerçek sınırların ne kadarını buldu.", ""]
    if meta.get("diger"):
        lines += ["## Öbür kaynaklarda (32.000 sözlük)", "", "| kaynak | kimlik / sözcük | karakter / kimlik |", "|---|---|---|"]
        lines += [f"| {ad} | {m['kimlik_sozcuk']:.2f} | {m['karakter_kimlik']:.2f} |" for ad, m in meta["diger"]]
        lines.append("")
    for boy, _, u, ornek in sonuclar:
        lines += [f"## {boy:,} sözlükle örnekler", ""]
        lines += [f"- `{c}` → {p}" for c, p in ornek]
        lines.append("")
        lines += [f"- {a} → {t}" for a, t in u["ornekler"][:15]]
        lines.append("")
    alf = "".join(ch for ch in meta["alfabe"] if ch.isprintable() and not ch.isspace())
    lines += ["## Alfabe", "", f"`{alf}`", ""]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(prog="python -m dal.bolucu")
    sub = ap.add_subparsers(dest="komut", required=True)
    e = sub.add_parser("egit", help="derlemden sözcük bölücü eğit ve ölç")
    e.add_argument("derlem", nargs="+", help="derlem klasörü (birden çok verilebilir; klasor@N: o kaynaktan en çok N parça)")
    e.add_argument("--cikti", required=True)
    e.add_argument("--birlestirme", type=int, default=48_000, help="öğrenilecek birleştirme sayısı")
    e.add_argument("--en-az", type=int, default=3, help="eğitime girecek ön parçanın en az sıklığı")
    e.add_argument("--kapsama", type=float, default=0.9999,
                   help="alfabenin kapsayacağı karakter oranı; gerisi bayt yedeğiyle yazılır")
    e.add_argument("--isci", type=int, default=None)
    k = sub.add_parser("dene", help="bir cümleyi parçala")
    k.add_argument("bolucu")
    k.add_argument("metin")
    k.add_argument("--boyut", type=int, default=None)
    args = ap.parse_args(argv)
    if args.komut == "egit":
        hazirla(list(args.derlem), args.cikti, birlestirme=args.birlestirme, en_az=args.en_az,
                kapsama=args.kapsama, isci=args.isci)
    elif args.komut == "dene":
        b = Bolucu.yukle(args.bolucu, args.boyut)
        ids = b.kodla(args.metin)
        print(" ".join(b.parcalar[i] for i in ids))
        print(f"{len(ids)} kimlik: {ids}")
    return 0
