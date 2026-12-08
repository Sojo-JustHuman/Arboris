"""Anlayıcıları karşılaştırır: kurallar, öğrenilmiş model, ve ikisinin zinciri (önce kurallar).

    python tools/olc_anlama.py modeller/anlama.dalm --cikti docs/anlama_olcumu.md [--veri veri/anlama]

Model türü dosyadan anlaşılır (eski karakter modeli ya da ön eğitimli model).
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dal.dil.anlama import Anlamadim, Durum, KuralAnlayici, Niyet
from dal.dil.degerlendir import degerlendir, niyet_tablosu, oku, tablo
from dal.dil.model.anlayici import OgrenilmisAnlayici
from dal.dil.sema import _SENTINEL, dumps, kanonik, niyet_json

ROOT = Path(__file__).resolve().parents[1]


class Zincir:
    """Dal'daki sıra: önce kurallar; anlamazsa model."""

    def __init__(self, *anlayicilar):  # type: ignore[no-untyped-def]
        self.anlayicilar = anlayicilar
        self.ad = " → ".join(a.ad for a in anlayicilar)

    def anla(self, metin: str, durum: Durum) -> Niyet:
        n: Niyet = Anlamadim(metin)
        for a in self.anlayicilar:
            n = a.anla(metin, durum)
            if not isinstance(n, Anlamadim):
                return n
        return n


def main() -> None:
    import argparse
    import contextlib

    ap = argparse.ArgumentParser()
    ap.add_argument("model", nargs="?", default=str(ROOT / "modeller" / "anlama.dalm"))
    ap.add_argument("--veri", default=str(ROOT / "veri" / "anlama"), help="üretilmiş geliştirme setinin klasörü")
    ap.add_argument("--cikti", default=None, help="raporu bu dosyaya UTF-8 olarak yaz (yoksa ekrana)")
    args = ap.parse_args()
    if args.cikti:
        with open(args.cikti, "w", encoding="utf-8") as f, contextlib.redirect_stdout(f):
            _rapor(args.model, Path(args.veri))
        print(f"yazıldı: {args.cikti}")
    else:
        _rapor(args.model, Path(args.veri))


def _rapor(model_path: str, veri: Path) -> None:
    kural = KuralAnlayici()
    from dal.onegitim.anlama import TUR, OnEgitimliAnlayici, dosya_turu

    model = OnEgitimliAnlayici(model_path) if dosya_turu(model_path) == TUR else OgrenilmisAnlayici(model_path)
    zincir = Zincir(kural, model)
    eg = model.meta["egitim"]
    print(f"# Anlama modeli ölçümü: {model.ad}")
    print()
    print(f"Model: `{Path(model_path).name}`, "
          f"{eg['adim']} adım, {eg['ornek']} eğitim cümlesi, cihaz {eg['cihaz']}, "
          f"güven eşiği {model.esik:.3f}.")
    sets = [("üretilmiş geliştirme seti (eğitimde görülmemiş söyleyiş aileleri)", veri / "gelistirme.jsonl"),
            ("elle yazılmış set (eğitimde ve eşik ayarında kullanılmadı)", ROOT / "veri/degerlendirme/el_yazisi.jsonl")]
    for title, path in sets:
        rows = oku(path)
        if len(rows) > 3000:
            rows = rows[:3000]
        res = [degerlendir(a, rows) for a in (kural, model, zincir)]
        print(f"\n## {title}\n")
        print(tablo(res))
        if "elle" in title:
            print("\n### Zincirin niyet başına sonucu\n")
            print(niyet_tablosu(res[2]))
            print("\n### Kural anlayıcının çekimser kaldığı cümlelerde model\n")
            print("“Eşiksiz” sütunu, güven eşiği olmasaydı modelin ne diyeceğini gösterir.")
            print()
            print("| cümle | doğru niyet | modelin cevabı | sonuç | eşiksiz tahmin |")
            print("|---|---|---|---|---|")
            for r in rows:
                hedef = kanonik(r["hedef"], _SENTINEL)
                k = niyet_json(kural.anla(r["metin"], Durum(son_deger=_SENTINEL)), onceki=_SENTINEL)
                if k == hedef:
                    continue
                n = model.anla(r["metin"], Durum(son_deger=_SENTINEL))
                m = niyet_json(n, onceki=_SENTINEL)
                verdict = "doğru" if m == hedef else ("çekimser" if m["niyet"] == "bilinmiyor" else "**yanlış**")
                shown = dumps(m) + (f" ({n.neden})" if isinstance(n, Anlamadim) and n.neden else "")
                (raw, _cf, _), = model.tahmin([r["metin"]])
                try:
                    raw_k = kanonik(raw, _SENTINEL) if raw else None
                except Exception:
                    raw_k = None
                raw_v = "doğru" if raw_k == hedef else ("çekimser" if raw_k and raw_k["niyet"] == "bilinmiyor"
                                                        else "yanlış")
                print(f"| {r['metin']} | `{dumps(hedef)}` | `{shown}` | {verdict} | "
                      f"{raw_v} (`{dumps(raw_k) if raw_k else '—'}`) |")
            wrong = res[1].yanlislar
            if wrong:
                print("\n### Modelin yanlışları (elle yazılmış set)\n")
                for metin, h, t in wrong:
                    print(f"- “{metin}” — doğrusu `{h}`, model `{t}`")


if __name__ == "__main__":
    main()
