"""Kaydedilmiş cümleleri etiketlemek: her cümlenin anlamını kullanıcı yazar.

    python -m dal.dil.etiketle ~/.dal/anlasilmayan.jsonl --cikti veri/degerlendirme/kullanici.jsonl

Her cümle için kısa bir yazım yeterli:

    hesap * 12 7          → {"niyet": "hesap", "islem": "*", "a": 12, "b": 7}
    hesap * onceki 2      → önceki sonuca gönderme
    ifade (3+4)*5         → çok işlemli hesap
    duzeltme 56           → "yanlış, 56 olmalı"
    aciklama / guven / koken / onay / selam / ... → tek sözcüklük niyetler
    bilinmiyor            → alan dışı (Dal tahmin etmemeli)
    {"niyet": ...}        → doğrudan JSON
    (boş)                 → atla        q → çık

Etiketlenen cümleler ``yazan: kullanici`` olarak kaydedilir. Bunlar en değerli değerlendirme
verisidir: kalıplarla değil, gerçek kullanımdan gelirler.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.sema
    Kullananlar: —
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from dal.dil.sema import NIYETLER, SemaHatasi, dumps, kanonik


def kisa(text: str) -> dict[str, Any]:
    """Kısa yazımı niyete çevirir; anlamazsa ``SemaHatasi``."""
    text = text.strip()
    if text.startswith("{"):
        return kanonik(json.loads(text))
    parts = text.split()
    kind = parts[0]
    if kind == "ifade":
        return kanonik({"niyet": "hesap", "ifade": "".join(parts[1:])})
    if kind not in NIYETLER:
        raise SemaHatasi(f"bilinmeyen niyet: {kind}")

    def num(s: str) -> Any:
        if s == "onceki":
            return s
        v = float(s.replace(",", "."))
        return int(v) if v.is_integer() else v

    if kind in ("hesap", "iddia") and len(parts) >= 4:
        d: dict[str, Any] = {"niyet": kind, "islem": parts[1], "a": num(parts[2]), "b": num(parts[3])}
        if kind == "iddia":
            d["deger"] = num(parts[4])
        return kanonik(d)
    if kind == "duzeltme" and len(parts) == 2:
        return kanonik({"niyet": "duzeltme", "deger": num(parts[1])})
    if kind == "kip" and len(parts) == 2:
        return kanonik({"niyet": "kip", "hesap": parts[1] in ("ac", "acik", "true", "evet")})
    return kanonik({"niyet": kind})


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m dal.dil.etiketle")
    ap.add_argument("kayit")
    ap.add_argument("--cikti", default="veri/degerlendirme/kullanici.jsonl")
    args = ap.parse_args(argv)
    out = Path(args.cikti)
    done = set()
    if out.exists():
        done = {json.loads(line)["metin"] for line in out.read_text(encoding="utf-8").splitlines()
                if line.strip() and not line.startswith("//")}
    rows = [json.loads(line) for line in Path(args.kayit).read_text(encoding="utf-8").splitlines() if line.strip()]
    todo = [r for r in rows if r["metin"] not in done]
    print(f"{len(todo)} etiketlenmemiş cümle. Boş satır: atla, q: çık.")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8") as f:
        for r in todo:
            print(f"\n“{r['metin']}”\n  Dal'ın tahmini: {dumps(r['tahmin'])}")
            while True:
                ans = input("  anlamı> ").strip()
                if ans in ("q", "çık"):
                    return 0
                if not ans:
                    break
                try:
                    hedef = kisa(ans)
                except (SemaHatasi, ValueError, IndexError, json.JSONDecodeError) as e:
                    print(f"  anlaşılmadı: {e}")
                    continue
                f.write(json.dumps({"metin": r["metin"], "hedef": hedef, "yazan": "kullanici"},
                                   ensure_ascii=False) + "\n")
                f.flush()
                print(f"  kaydedildi: {dumps(hedef)}")
                break
    return 0


if __name__ == "__main__":
    sys.exit(main())
