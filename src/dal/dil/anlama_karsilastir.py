"""Anlama modelini kurallarla karşılaştırmak: anlama sınavındaki işaretli mesajlarda (SURUM_1, A1 ve A5).

    python -m dal.dil.anlama_karsilastir --model anlama.dalm --rapor rapor.md [--olcum docs/olcumler]

Sınav dosyası (``~/.dal/anlama``) **yalnızca okunur**; puan geçmişine yazılmaz. Her işaretli mesaj iki
yolla anlaşılır: yalnızca kurallar, kurallar + model. Bir anlama, işaretlendiği andaki anlamayla aynıysa
işaret geçerlidir (doğru ya da yanlış); farklıysa yeni anlama **senin yeniden işaretlemeni** bekler.
Bu yüzden rapor üç sayı verir: doğru kalan, yanlış kalan, değişen. Değişenler modeli kurunca sınav
sayfasında "anlaması değişti" diye çıkar; onları işaretleyince A5 ölçülmüş olur.

* ``--rapor``: ayrıntılı rapor (mesajların kendisiyle); **özel**, model klasöründe kalır.
* ``--olcum``: yalnızca sayılar (mesaj metni yok) → ``docs/olcumler/YYYY-AA-GG-A5-ara.md``. Bu klasör
  GitHub'a gider; bu yüzden içine mesaj yazılmaz.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.anlama, dil.anlama_sinavi, dil.sohbet, onegitim.anlama
    Kullananlar: arayuz.sunucu
"""

from __future__ import annotations

import argparse
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any


def _say(sorular: list[dict[str, Any]], anla: Any) -> tuple[Counter[str], list[tuple[str, str, str]]]:
    sayi: Counter[str] = Counter()
    ornek = []
    for s in sorular:
        et = s.get("etiket")
        if not et:
            continue
        try:
            simdi = anla(s["metin"])
        except Exception as e:
            simdi = f"(hata: {type(e).__name__})"
        if simdi != et.get("anlama"):
            sayi["degisti"] += 1
            ornek.append((s["metin"], et.get("anlama", ""), simdi))
        else:
            sayi["dogru" if et.get("dogru") else "yanlis"] += 1
    return sayi, ornek


def karsilastir(model: str | Path | None, sinav_klasoru: str | Path | None = None) -> dict[str, Any]:
    from dal.dil.anlama import KuralAnlayici
    from dal.dil.anlama_sinavi import Sinav, ozet_metni
    from dal.dil.sohbet import Dal

    sinav = Sinav(sinav_klasoru)
    kurallar = Dal(None, anlayicilar=[KuralAnlayici()], hesap=False)
    sonuc: dict[str, Any] = {"toplam": len(sinav.sorular),
                             "isaretli": sum(1 for s in sinav.sorular if s.get("etiket"))}
    sonuc["kurallar"], _ = _say(sinav.sorular, lambda m: ozet_metni(kurallar.anla_yalniz(m)))
    if model is not None:
        from dal.onegitim.anlama import OnEgitimliAnlayici

        modelli = Dal(None, anlayicilar=[KuralAnlayici(), OnEgitimliAnlayici(model)], hesap=False)
        sonuc["model"], sonuc["degisenler"] = _say(sinav.sorular, lambda m: ozet_metni(modelli.anla_yalniz(m)))
    return sonuc


def _puan(c: Counter[str]) -> str:
    n = c["dogru"] + c["yanlis"]
    return f"%{100 * c['dogru'] / n:.0f}" if n else "—"


def ozet(s: dict[str, Any], model: str | None) -> list[str]:
    k = s["kurallar"]
    satir = [f"- Sınavdaki mesaj: {s['toplam']}, işaretli: {s['isaretli']}",
             f"- Yalnızca kurallar: {k['dogru']} doğru, {k['yanlis']} yanlış, {k['degisti']} değişen → puan {_puan(k)}"]
    if "model" in s:
        m = s["model"]
        satir.append(f"- Kurallar + model ({Path(model or '').name}): {m['dogru']} doğru, {m['yanlis']} yanlış, "
                     f"{m['degisti']} değişen (yeniden işaretlenmeli) → işaretli kalanlarda puan {_puan(m)}")
    return satir


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m dal.dil.anlama_karsilastir")
    ap.add_argument("--model", default=None)
    ap.add_argument("--sinav", default=None, help="sınav klasörü (varsayılan ~/.dal/anlama)")
    ap.add_argument("--rapor", type=Path, required=True)
    ap.add_argument("--olcum", type=Path, default=None, help="yalnızca sayıların yazılacağı klasör")
    a = ap.parse_args(argv)
    s = karsilastir(a.model, a.sinav)
    tarih = time.strftime("%Y-%m-%d")
    govde = ozet(s, a.model)
    rapor = ["# Anlama modeli ile kuralların karşılaştırması", "", f"Tarih: {tarih}", "", *govde, ""]
    if s.get("degisenler"):
        rapor += ["## Model farklı anladıkları (sınav sayfasında yeniden işaretle)", "",
                  "| mesaj | işaretlendiği anlama | modelli anlama |", "|---|---|---|"]
        rapor += [f"| {m[:80]} | {e} | {y} |".replace("\n", " ") for m, e, y in s["degisenler"][:200]]
    a.rapor.parent.mkdir(parents=True, exist_ok=True)
    a.rapor.write_text("\n".join(rapor) + "\n", encoding="utf-8")
    print("\n".join(govde))
    if a.olcum:
        a.olcum.mkdir(parents=True, exist_ok=True)
        (a.olcum / f"{tarih}-A5-ara.md").write_text("\n".join([
            f"# A5 ara ölçüm: {tarih} (TR)", "", "*İngilizcesi aşağıda · English version below.*", "",
            "Anlama sınavındaki işaretli mesajlarda kurallar ile kendi anlama modelinin karşılaştırması. "
            "Mesajların kendisi gizlidir, burada yalnızca sayılar var. \"Değişen\": model mesajı farklı "
            "anladı; yeniden işaretlenince A5 ölçülmüş olur.", "", *govde, "", "---", "",
            f"# A5 interim measurement: {tarih} (ENG)", "",
            "Rule system versus Arboris's own understanding model on the marked messages of the understanding "
            "exam. The messages themselves are private; only counts are here. \"Değişen\" (changed): the model "
            "understood the message differently; once re-marked, A5 is measured.", "", *govde, ""]), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
