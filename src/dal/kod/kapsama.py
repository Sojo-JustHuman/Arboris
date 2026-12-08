"""Atlasın gerçek kodu ne kadar kapsadığı: kod derlemindeki çağrılar sayılır.

Kendi yazdığım sınav kolay olabilir; asıl ölçü insanların gerçekten yazdığı kod. Derlemden örnek
dosyalar okunur, her çağrı şuralardan birine ayrılır:

* atlas: atlasta bilinen hazır fonksiyon, metot ya da işleç;
* kendi: aynı dosyada tanımlanmış fonksiyon/metot (``self.x()`` dahil);
* modül: içe aktarılmış bir modülün fonksiyonu (``os.path.join``, ``re.match``…): atlasın henüz
  bilmediği, sıradaki öğrenme alanı;
* bilinmeyen: geri kalanlar.

Rapor, en sık bilinmeyen adları ve modülleri sıralar: atlasın neyi öğrenmesi gerektiğini derlem söyler.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: kod.atlas
    Kullananlar: kod.__main__
"""

from __future__ import annotations

import ast
import json
from collections import Counter
from pathlib import Path
from typing import Any

from dal.kod.atlas import Kavram


def _dosya_say(kaynak: str, a: dict[str, Kavram], sayac: Counter[str], adlar: Counter[str], moduller: Counter[str]) -> None:
    try:
        agac = ast.parse(kaynak)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return
    kendi = {d.name for d in ast.walk(agac) if isinstance(d, ast.FunctionDef | ast.AsyncFunctionDef)}
    ithal: set[str] = set()
    for d in ast.walk(agac):
        if isinstance(d, ast.Import):
            ithal |= {(x.asname or x.name).split(".")[0] for x in d.names}
        elif isinstance(d, ast.ImportFrom):
            ithal |= {x.asname or x.name for x in d.names}
    metot_adlari = {k.split(".", 1)[1] for k, v in a.items() if v.tur == "metot"}
    for d in ast.walk(agac):
        if not isinstance(d, ast.Call):
            continue
        f = d.func
        if isinstance(f, ast.Name):
            if f.id in a:
                sayac["atlas"] += 1
            elif f.id in kendi:
                sayac["kendi"] += 1
            elif f.id in ithal:
                sayac["modül"] += 1
                moduller[f.id] += 1
            else:
                sayac["bilinmeyen"] += 1
                adlar[f.id] += 1
        elif isinstance(f, ast.Attribute):
            kok = f.value
            while isinstance(kok, ast.Attribute):
                kok = kok.value
            if isinstance(kok, ast.Name) and kok.id in ("self", "cls") and f.attr in kendi:
                sayac["kendi"] += 1
            elif isinstance(kok, ast.Name) and kok.id in ithal:
                sayac["modül"] += 1
                moduller[kok.id] += 1
            elif f.attr in metot_adlari:
                sayac["atlas"] += 1
            elif f.attr in kendi:
                sayac["kendi"] += 1
            else:
                sayac["bilinmeyen"] += 1
                adlar["." + f.attr] += 1


def olc(derlem: Path, a: dict[str, Kavram], en_cok_dosya: int = 20_000) -> dict[str, Any]:
    sayac: Counter[str] = Counter()
    adlar: Counter[str] = Counter()
    moduller: Counter[str] = Counter()
    n = 0
    for p in sorted(derlem.glob("parca-*.jsonl")):
        with p.open(encoding="utf-8") as f:
            for satir in f:
                _dosya_say(json.loads(satir)["metin"], a, sayac, adlar, moduller)
                n += 1
                if n >= en_cok_dosya:
                    break
        if n >= en_cok_dosya:
            break
    toplam = sum(sayac.values())
    return {"dosya": n, "cagri": toplam, "oranlar": {k: v / max(1, toplam) for k, v in sayac.items()},
            "bilinmeyen_adlar": adlar.most_common(30), "moduller": moduller.most_common(30)}


def rapor(s: dict[str, Any]) -> str:
    o = s["oranlar"]
    r = [f"Derlemden {s['dosya']:,} dosya, {s['cagri']:,} çağrı sayıldı.", "",
         f"- atlasta bilinen: %{100 * o.get('atlas', 0):.1f}",
         f"- aynı dosyada tanımlı (kendi fonksiyonları): %{100 * o.get('kendi', 0):.1f}",
         f"- içe aktarılan modüllerden: %{100 * o.get('modül', 0):.1f}",
         f"- bilinmeyen: %{100 * o.get('bilinmeyen', 0):.1f}", "",
         "En sık kullanılan modüller (sıradaki öğrenme alanı): " + ", ".join(f"{m} ({c:,})" for m, c in s["moduller"][:15]),
         "En sık bilinmeyen adlar: " + ", ".join(f"{m} ({c:,})" for m, c in s["bilinmeyen_adlar"][:15])]
    return "\n".join(r)
