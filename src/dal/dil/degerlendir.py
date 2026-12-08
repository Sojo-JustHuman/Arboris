"""Anlayıcıları ölçmek: aynı veri, aynı ölçüt, her anlayıcı için.

Her örnekte anlayıcının niyeti kanonik biçimde hedefle karşılaştırılır ve üç sonuçtan biri sayılır:

* **doğru** — niyet hedefle birebir aynı;
* **çekimser** — anlayıcı "bilinmiyor" dedi ama cümle anlaşılabilir bir istekti (kayıp: kullanıcı
  yeniden sorar);
* **yanlış** — anlayıcı başka bir şey anladı, ya da alan dışı bir cümleyi bir isteğe çevirdi
  (kayıp: yanlış soruya kendinden emin bir cevap — en pahalı hata).

Dal'ın ilkesi gereği bir anlayıcı önce **yanlış oranıyla**, sonra doğru oranıyla değerlendirilir.

Çalıştır:  python -m dal.dil.degerlendir veri/degerlendirme/el_yazisi.jsonl

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.anlama, dil.sema
    Kullananlar: dil.model.egit, onegitim.anlama, onegitim.deney
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from dal.dil.anlama import Durum, Niyet
from dal.dil.sema import _SENTINEL, SemaHatasi, dumps, kanonik, niyet_json


class Anlayici(Protocol):
    ad: str

    def anla(self, metin: str, durum: Durum) -> Niyet: ...


@dataclass(slots=True)
class Sonuc:
    ad: str
    n: int = 0
    dogru: int = 0
    cekimser: int = 0
    yanlis: int = 0
    niyet_basina: dict[str, Counter[str]] = field(default_factory=lambda: defaultdict(Counter))
    yanlislar: list[tuple[str, str, str]] = field(default_factory=list)  # (metin, hedef, tahmin)

    def oran(self, k: str) -> float:
        return getattr(self, k) / self.n if self.n else 0.0

    def ozet(self) -> str:
        return (f"{self.ad}: {self.n} örnek — doğru %{100 * self.oran('dogru'):.1f}, "
                f"çekimser %{100 * self.oran('cekimser'):.1f}, yanlış %{100 * self.oran('yanlis'):.1f}")


def oku(yol: str | Path) -> list[dict[str, Any]]:
    rows = []
    with Path(yol).open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("//"):
                rows.append(json.loads(line))
    return rows


def degerlendir(anlayici: Anlayici, ornekler: Iterable[dict[str, Any]], *, ad: str | None = None,
                yanlis_ornek: int = 40) -> Sonuc:
    res = Sonuc(ad or anlayici.ad)
    for row in ornekler:
        metin = row["metin"]
        hedef = kanonik(row["hedef"], _SENTINEL)
        try:
            tahmin = niyet_json(anlayici.anla(metin, Durum(son_deger=_SENTINEL)), onceki=_SENTINEL)
        except (SemaHatasi, ValueError, RecursionError) as e:  # anlayıcı bozuk bir niyet üretti
            tahmin = {"niyet": "hata", "neden": str(e)}
        res.n += 1
        kind = hedef["niyet"]
        if tahmin == hedef:
            res.dogru += 1
            res.niyet_basina[kind]["dogru"] += 1
            continue
        if tahmin.get("niyet") == "bilinmiyor":
            res.cekimser += 1
            res.niyet_basina[kind]["cekimser"] += 1
        else:
            res.yanlis += 1
            res.niyet_basina[kind]["yanlis"] += 1
        if len(res.yanlislar) < yanlis_ornek and tahmin.get("niyet") != "bilinmiyor":
            res.yanlislar.append((metin, dumps(hedef), json.dumps(tahmin, ensure_ascii=False)))
    return res


def tablo(sonuclar: list[Sonuc]) -> str:
    lines = ["| anlayıcı | örnek | doğru | çekimser | yanlış |", "|---|---|---|---|---|"]
    for r in sonuclar:
        lines.append(f"| {r.ad} | {r.n} | %{100 * r.oran('dogru'):.1f} | %{100 * r.oran('cekimser'):.1f} | "
                     f"%{100 * r.oran('yanlis'):.1f} |")
    return "\n".join(lines)


def niyet_tablosu(r: Sonuc) -> str:
    lines = ["| niyet | örnek | doğru | çekimser | yanlış |", "|---|---|---|---|---|"]
    for kind in sorted(r.niyet_basina):
        c = r.niyet_basina[kind]
        n = sum(c.values())
        lines.append(f"| {kind} | {n} | {c['dogru']} | {c['cekimser']} | {c['yanlis']} |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    from dal.dil.anlama import KuralAnlayici

    ap = argparse.ArgumentParser(prog="python -m dal.dil.degerlendir")
    ap.add_argument("dosyalar", nargs="+")
    ap.add_argument("--yanlislar", action="store_true", help="yanlış anlaşılan cümleleri listele")
    args = ap.parse_args(argv)
    for yol in args.dosyalar:
        r = degerlendir(KuralAnlayici(), oku(yol))
        print(f"## {yol}\n\n{tablo([r])}\n\n{niyet_tablosu(r)}\n")
        if args.yanlislar:
            for metin, hedef, tahmin in r.yanlislar:
                print(f"- {metin!r}\n    hedef:  {hedef}\n    tahmin: {tahmin}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
