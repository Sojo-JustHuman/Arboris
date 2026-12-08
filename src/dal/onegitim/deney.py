"""Tek komutluk deney: ön eğitim anlamaya katkı sağlıyor mu, uzlaşma yanlışları sıfırlıyor mu?

    python -m dal.onegitim deney --taban model.dalm --bolucu bolucu.json --veri veri/anlama --klasor deney/

Adımlar:

1. **Ayar taraması.** İki tür (ön eğitimli, ön eğitimsiz) × her tür için iki öğrenme oranı, tohum 0.
2. **Seçim.** Her tür için en iyi oran **geliştirme setine** göre seçilir. Elle yazılmış sete bakılmaz:
   sınav setine bakıp ayar seçmek, sınav sonucunu anlamsız kılar.
3. **Tohumlar.** Her türün en iyi ayarıyla iki tohum daha eğitilir (toplam 3 model).
4. **Ölçüm.** Her model ve her türün 3'lü uzlaşması için, elle yazılmış sette ve geliştirme setinde:
   eşiksiz (ham), eşikli, kurallardan sonra (zincir).
5. **Rapor:** ``deney.md``.

Var olan model dosyaları yeniden eğitilmez: komut yarıda kesilirse aynen tekrar çalıştırmak yeter.
Ölçüm her çalıştırmada baştan yapılır; yalnızca raporu yenilemek için de aynı komut kullanılır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.anlama, dil.degerlendir, dil.model.dosya, dil.sema, onegitim.anlama
    Kullananlar: dil.anlayicilar, onegitim.__main__
"""

from __future__ import annotations

import argparse
import json
import re
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DOGRU, CEKIMSER, YANLIS = "doğru", "çekimser", "yanlış"
_DEG = Path(__file__).resolve().parents[3] / "veri" / "degerlendirme"
#: (ad, dosya, açıklama). İlk set 1 Aralık'taki şablon aileleri yazılırken hatalarına bakıldı;
#: ikinci set o ailelerden ÖNCE yazıldı ve asıl ölçüttür.
EL_SETLERI = [
    ("el2", _DEG / "el_yazisi_2.jsonl", "Elle yazılmış set 2 (asıl ölçüt; yeni şablon ailelerinden önce yazıldı)"),
    ("el3", _DEG / "el_yazisi_3.jsonl", "Elle yazılmış set 3 (sözel problemler; bekçiden önce yazıldı, ama bekçinin "
                                         "sözcük sınıfları seçilirken bu set biliniyordu)"),
    ("el1", _DEG / "el_yazisi.jsonl", "Elle yazılmış set 1 (dikkat: 2. sürüm şablonlar bu setin hatalarına bakılarak yazıldı)"),
]


def sinif(tahmin: dict[str, Any] | None, hedef: dict[str, Any]) -> str:
    """Kanonik tahmin ile kanonik hedefi karşılaştırır."""
    if tahmin == hedef:
        return DOGRU
    if tahmin is None or tahmin.get("niyet") == "bilinmiyor":
        return CEKIMSER
    return YANLIS


def _kanon(d: dict[str, Any] | None) -> dict[str, Any] | None:
    from dal.dil.sema import _SENTINEL, kanonik

    if d is None:
        return None
    try:
        k = kanonik(d, _SENTINEL)
    except Exception:
        return None
    return k if isinstance(k, dict) else None


@dataclass
class Olcum:
    """Bir anlayıcının bir setteki sonuçları (her cümle için sınıf)."""

    ham: list[str] = field(default_factory=list)
    esikli: list[str] = field(default_factory=list)
    zincir: list[str] = field(default_factory=list)

    @staticmethod
    def oran(siniflar: list[str]) -> str:
        n = max(1, len(siniflar))
        c = Counter(siniflar)
        return " / ".join(f"%{100 * c[k] / n:.1f}" for k in (DOGRU, CEKIMSER, YANLIS))


def kural_sonuclari(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    from dal.dil.anlama import Durum, KuralAnlayici
    from dal.dil.sema import _SENTINEL, niyet_json

    k = KuralAnlayici()
    return [niyet_json(k.anla(r["metin"], Durum(son_deger=_SENTINEL)), onceki=_SENTINEL) for r in rows]


def olc(tahminler: list[tuple[dict[str, Any] | None, float]], esik: float | None, rows: list[dict[str, Any]],
        kurallar: list[dict[str, Any]]) -> Olcum:
    from dal.dil.sema import _SENTINEL, kanonik

    o = Olcum()
    for (d, cf), r, kr in zip(tahminler, rows, kurallar, strict=True):
        hedef = kanonik(r["hedef"], _SENTINEL)
        ham = _kanon(d)
        esikli = ham if (esik is None or cf >= esik) else None
        o.ham.append(sinif(ham, hedef))
        o.esikli.append(sinif(esikli, hedef))
        # Dal'daki sıra: kurallar anladıysa onların cevabı; anlamadıysa model; model de cevap
        # vermezse ya da "alan dışı" derse yine kuralların "anlamadım"ı geçerlidir.
        if kr.get("niyet") != "bilinmiyor" or esikli is None or esikli.get("niyet") == "bilinmiyor":
            o.zincir.append(sinif(kr, hedef))
        else:
            o.zincir.append(sinif(esikli, hedef))
    return o


@dataclass(frozen=True)
class Kosu:
    tur: str  # "onegitimli" | "rastgele"
    lr: float
    tohum: int
    yol: Path

    @property
    def ad(self) -> str:
        return f"{self.tur}-lr{self.lr:g}-t{self.tohum}"


def _egit(k: Kosu, a: argparse.Namespace, log: Any) -> None:
    from dal.onegitim.anlama import main as anlama

    if k.yol.exists():
        log(f"var, atlanıyor: {k.yol.name}")
        return
    log(f"eğitiliyor: {k.ad}")
    argv = ["--taban", a.taban, "--bolucu", a.bolucu, "--veri", a.veri, "--cikti", str(k.yol),
            "--lr", str(k.lr), "--tohum", str(k.tohum), "--adim", str(a.adim), "--dakika", str(a.dakika),
            "--olcum-araligi", str(a.olcum_araligi), "--cihaz", a.cihaz]
    if k.tur == "rastgele":
        argv.append("--rastgele")
    anlama(argv)
    try:
        import torch

        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except ImportError:
        pass


SECIM_DOSYASI = "secim.json"
_KOSU_ADI = re.compile(r"^(?P<tur>[a-z]+)-lr(?P<lr>[^-]+)-t(?P<tohum>\d+)\.dalm$")


def secilen_modeller(klasor: str | Path, tur: str = "onegitimli") -> tuple[float, list[Path]]:
    """Bir deney klasöründe ``tur`` için seçilmiş öğrenme oranı ve uzlaşmaya giren modeller.

    Deney ``secim.json`` yazdıysa o okunur. Yazmadıysa (eski deneyler) seçim deneyle aynı
    kuralla yeniden yapılır: tohum 0 modelleri arasından geliştirme doğruluğu en yüksek olanın
    öğrenme oranı; elle yazılmış setlere bakılmaz.
    """
    klasor = Path(klasor)
    sec = klasor / SECIM_DOSYASI
    if sec.exists():
        g = json.loads(sec.read_text(encoding="utf-8"))[tur]
        return float(g["ogrenme_orani"]), [klasor / ad for ad in g["modeller"]]
    kosular: dict[str, list[tuple[int, Path]]] = {}
    for p in sorted(klasor.glob(f"{tur}-lr*-t*.dalm")):
        m = _KOSU_ADI.match(p.name)
        if m and m["tur"] == tur:
            kosular.setdefault(m["lr"], []).append((int(m["tohum"]), p))
    adaylar = [(lr, _meta(p)["egitim"]["gelistirme_dogrulugu"]) for lr, ps in kosular.items()
               for t, p in ps if t == 0]
    if not adaylar:
        raise FileNotFoundError(f"{klasor} içinde '{tur}' modeli yok")
    lr = max(sorted(adaylar, key=lambda kv: float(kv[0])), key=lambda kv: kv[1])[0]
    return float(lr), [p for _, p in sorted(kosular[lr])]


def _meta(yol: Path) -> dict[str, Any]:
    import struct

    from dal.dil.model.dosya import SIHIR

    with yol.open("rb") as f:
        f.read(len(SIHIR))
        n = struct.unpack("<I", f.read(4))[0]
        m: dict[str, Any] = json.loads(f.read(n).decode("utf-8"))
    return m


def main(argv: list[str] | None = None) -> int:
    from dal.dil.degerlendir import oku

    ap = argparse.ArgumentParser(prog="python -m dal.onegitim deney")
    ap.add_argument("--taban", required=True)
    ap.add_argument("--bolucu", required=True)
    ap.add_argument("--veri", required=True)
    ap.add_argument("--klasor", required=True, help="modellerin ve raporun yazılacağı klasör")
    ap.add_argument("--lr-onegitimli", default="3e-5,1e-4")
    ap.add_argument("--lr-rastgele", default="3e-4,6e-4")
    ap.add_argument("--tohum-sayisi", type=int, default=3)
    ap.add_argument("--adim", type=int, default=1500)
    ap.add_argument("--dakika", type=float, default=12.0)
    ap.add_argument("--olcum-araligi", type=int, default=250)
    ap.add_argument("--gelistirme-siniri", type=int, default=3000, help="ölçümde kullanılan geliştirme cümlesi")
    ap.add_argument("--cihaz", default="auto")
    a = ap.parse_args(argv)

    klasor = Path(a.klasor)
    klasor.mkdir(parents=True, exist_ok=True)
    gunluk = (klasor / "deney.log").open("a", encoding="utf-8")
    t0 = time.time()

    def log(m: str) -> None:
        satir = f"[{time.strftime('%H:%M:%S')}] {m}"
        print(satir, flush=True)
        gunluk.write(satir + "\n")
        gunluk.flush()

    oranlar = {"onegitimli": [float(x) for x in a.lr_onegitimli.split(",")],
               "rastgele": [float(x) for x in a.lr_rastgele.split(",")]}

    def kosu(tur: str, lr: float, tohum: int) -> Kosu:
        return Kosu(tur, lr, tohum, klasor / f"{tur}-lr{lr:g}-t{tohum}.dalm")

    # 1) tarama
    tarama = [kosu(t, lr, 0) for t, lrs in oranlar.items() for lr in lrs]
    for k in tarama:
        _egit(k, a, log)
    # 2) seçim: geliştirme doğruluğuna göre (elle yazılmış sete bakılmaz)
    secim: dict[str, float] = {}
    for tur in oranlar:
        adaylar = [(k, _meta(k.yol)["egitim"]["gelistirme_dogrulugu"]) for k in tarama if k.tur == tur]
        en_iyi = max(adaylar, key=lambda kv: kv[1])
        secim[tur] = en_iyi[0].lr
        log(f"{tur}: en iyi öğrenme oranı {en_iyi[0].lr:g} (geliştirme doğruluğu %{en_iyi[1] * 100:.1f})")
    # 3) tohumlar
    gruplar = {tur: [kosu(tur, secim[tur], t) for t in range(a.tohum_sayisi)] for tur in oranlar}
    for ks in gruplar.values():
        for k in ks:
            _egit(k, a, log)
    (klasor / SECIM_DOSYASI).write_text(json.dumps(
        {tur: {"ogrenme_orani": secim[tur], "modeller": [k.yol.name for k in ks]} for tur, ks in gruplar.items()},
        ensure_ascii=False, indent=2), encoding="utf-8")

    # 4) ölçüm
    from dal.onegitim.anlama import OnEgitimliAnlayici, UzlasmaAnlayici

    setler = {ad: oku(yol) for ad, yol, _ in EL_SETLERI if yol.exists()}
    setler["gel"] = oku(Path(a.veri) / "gelistirme.jsonl")[: a.gelistirme_siniri]
    kurallar = {ad: kural_sonuclari(rows) for ad, rows in setler.items()}
    olcumler: dict[str, dict[str, Olcum]] = {}
    ham_tahmin: dict[str, dict[str, list[dict[str, Any] | None]]] = {}
    tum_kosular = list(dict.fromkeys([*tarama, *(k for ks in gruplar.values() for k in ks)]))
    for k in tum_kosular:
        log(f"ölçülüyor: {k.ad}")
        an = OnEgitimliAnlayici(k.yol, cihaz=a.cihaz)
        olcumler[k.ad] = {}
        ham_tahmin[k.ad] = {}
        for ad, rows in setler.items():
            t = an.tahmin([r["metin"] for r in rows])
            pairs = [(d, cf) for d, cf, _ in t]
            olcumler[k.ad][ad] = olc(pairs, an.esik, rows, kurallar[ad])
            ham_tahmin[k.ad][ad] = [_kanon(d) for d, _ in pairs]
        del an
    uzlasma: dict[str, dict[str, Olcum]] = {}
    for tur, ks in gruplar.items():
        for esikli in (False, True):
            ad_u = f"{tur}-uzlaşma{'-eşikli' if esikli else ''}"
            log(f"ölçülüyor: {ad_u}")
            u = UzlasmaAnlayici([k.yol for k in ks], esikli=esikli, cihaz=a.cihaz)
            uzlasma[ad_u] = {}
            ham_tahmin[ad_u] = {}
            for ad, rows in setler.items():
                ut = u.tahmin([r["metin"] for r in rows])
                uzlasma[ad_u][ad] = olc([(d, 1.0) for d in ut], None, rows, kurallar[ad])
                ham_tahmin[ad_u][ad] = [_kanon(d) for d in ut]
            del u

    from dal.dil.sema import _SENTINEL, kanonik

    kural_sinif = {ad: [sinif(kr, kanonik(r["hedef"], _SENTINEL)) for kr, r in zip(kurallar[ad], rows, strict=True)]
                   for ad, rows in setler.items()}
    rapor = _rapor(a, tum_kosular, gruplar, secim, olcumler, uzlasma, setler, kurallar, ham_tahmin, kural_sinif,
                   time.time() - t0)
    (klasor / "deney.md").write_text(rapor, encoding="utf-8")
    log(f"bitti: {klasor / 'deney.md'}")
    return 0


def _rapor(a: argparse.Namespace, kosular: list[Kosu], gruplar: dict[str, list[Kosu]], secim: dict[str, float],
           olcumler: dict[str, dict[str, Olcum]], uzlasma: dict[str, dict[str, Olcum]],
           setler: dict[str, list[dict[str, Any]]], kurallar: dict[str, list[dict[str, Any]]],
           ham: dict[str, dict[str, list[dict[str, Any] | None]]], kural_sinif: dict[str, list[str]],
           sure: float) -> str:
    from dal.dil.sema import _SENTINEL, dumps, kanonik

    L = ["# Deney: ön eğitim ve uzlaşma", "",
         f"Her eğitim en çok {a.adim} adım / {a.dakika:g} dk. Öğrenme oranı her tür için geliştirme setine göre "
         f"seçildi (elle yazılmış sete bakılmadı). Seçilen: ön eğitimli {secim['onegitimli']:g}, "
         f"ön eğitimsiz {secim['rastgele']:g}. Toplam süre {sure / 60:.0f} dk.", "",
         "## Eğitimler", "",
         "| model | geliştirme doğruluğu (eğitim sırasında) | güven eşiği | eşikle korunan doğrular |",
         "|---|---|---|---|"]
    for k in kosular:
        e = _meta(k.yol)
        g = e["egitim"]
        L.append(f"| {k.ad} | %{g['gelistirme_dogrulugu'] * 100:.1f} | {e['esik']:.6f} | "
                 f"%{g.get('dogrularin_korunan_orani', 0) * 100:.1f} |")
    basliklar = [(ad, f"{aciklama}: {len(setler[ad])} cümle, eğitimde ve hiçbir ayarda kullanılmadı")
                 for ad, _, aciklama in EL_SETLERI if ad in setler]
    basliklar.append(("gel", f"Üretilmiş geliştirme seti (görülmemiş söyleyiş aileleri): {len(setler['gel'])} cümle"))
    for set_ad, baslik in basliklar:
        L += ["", f"## {baslik}", "",
              "Her hücre: doğru / çekimser / yanlış. **Ham** = eşik yok; **eşikli** = modelin güven eşiğiyle; "
              "**zincir** = önce kurallar, anlamazsa model, o da cevap vermezse kuralların \"anlamadım\"ı "
              "(Dal'daki sıra).", "",
              "| anlayıcı | ham | eşikli | zincir |", "|---|---|---|---|",
              f"| kurallar (karşılaştırma için) | {Olcum.oran(kural_sinif[set_ad])} | — | — |"]
        for k in kosular:
            o = olcumler[k.ad][set_ad]
            L.append(f"| {k.ad} | {o.oran(o.ham)} | {o.oran(o.esikli)} | {o.oran(o.zincir)} |")
        for ad_u, oo in uzlasma.items():
            o = oo[set_ad]
            L.append(f"| **{ad_u}** | {o.oran(o.ham)} | — | {o.oran(o.zincir)} |")
    # kuralların anlamadığı cümleler
    adlar = [k.ad for ks in gruplar.values() for k in ks]
    harf = {DOGRU: "D", CEKIMSER: "Ç", YANLIS: "**Y**"}
    for set_ad, _, aciklama in EL_SETLERI:
        if set_ad not in setler:
            continue
        el, el_kural = setler[set_ad], kurallar[set_ad]
        zor = [i for i, (r, kr) in enumerate(zip(el, el_kural, strict=True))
               if kr != kanonik(r["hedef"], _SENTINEL)]
        L += ["", f"## {aciklama.split(' (')[0]}: kuralların anlamadığı {len(zor)} cümlede ham tahminler", "",
              "D = doğru, Ç = çekimser, Y = yanlış. Sütunlar: her türün 3 tohumu.", "",
              "| cümle | doğru niyet | " + " | ".join(adlar) + " |",
              "|---|---|" + "---|" * len(adlar)]
        for i in zor:
            hedef = kanonik(el[i]["hedef"], _SENTINEL)
            hucre = [harf[sinif(ham[ad][set_ad][i], hedef)] for ad in adlar]
            L.append(f"| {el[i]['metin']} | `{dumps(hedef)}` | " + " | ".join(hucre) + " |")
    # zincirin yanlışları: Dal'da gerçekten kullanıcıya yanlış cevap olacak cümleler
    L += ["", "## Uzlaşma zincirinin yanlışları (elle yazılmış setler)", "",
          "Kurallar anlamadıysa ve 3 model aynı yanlış niyette birleştiyse Dal yanlış cevap verir. "
          "Hepsi burada:", ""]
    bos = True
    for ad_u in [a for a in uzlasma if not a.endswith("eşikli")]:
        for set_ad, _, _ in EL_SETLERI:
            if set_ad not in setler:
                continue
            for i, (r, kr) in enumerate(zip(setler[set_ad], kurallar[set_ad], strict=True)):
                if uzlasma[ad_u][set_ad].zincir[i] == YANLIS:
                    bos = False
                    kim = "kurallar" if kr.get("niyet") != "bilinmiyor" else "uzlaşma"
                    L.append(f"- **{ad_u}**, {set_ad}: “{r['metin']}” — doğrusu "
                             f"`{dumps(kanonik(r['hedef'], _SENTINEL))}`, {kim}: "
                             f"`{dumps((ham[ad_u][set_ad][i] or {}) if kim == 'uzlaşma' else kr)}`")
    if bos:
        L.append("- (yok)")
    return "\n".join(L) + "\n"
