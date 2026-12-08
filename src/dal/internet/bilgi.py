"""İnternetten sınanarak öğrenilenler: Python belgesinde örnekleri Arboris'in kum havuzunda tutan tanımlar.

``internet_ogrenilenler.json`` dosyasında durur; sonra her pencerede, internetsiz kullanılır. Dal haritasında
"İnternetten öğrendikleri (sınandı)" altında görünür ve tek tek silinebilir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: internet.pybelge
    Kullananlar: arayuz.sunucu, internet.yardimci
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any

from dal.internet.pybelge import LISANS, Tanim


class WebBilgisi:
    def __init__(self, yol: Path | None) -> None:
        self.yol = yol
        self._k: dict[str, dict[str, Any]] = {}
        if yol is not None and yol.exists():
            try:
                self._k = {
                    k["id"]: k for k in json.loads(yol.read_text(encoding="utf-8")).get("tanimlar", [])
                }
            except (OSError, ValueError, KeyError, TypeError):
                self._k = {}

    def _yaz(self) -> None:
        if self.yol is None:
            return
        self.yol.parent.mkdir(parents=True, exist_ok=True)
        fd, gecici = tempfile.mkstemp(dir=self.yol.parent, prefix=".web-", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"tanimlar": list(self._k.values())}, f, ensure_ascii=False, indent=1)
        os.replace(gecici, self.yol)

    def ekle(self, tanimlar: list[Tanim]) -> list[dict[str, Any]]:
        """Yalnızca sınananlar (en az bir örnek tuttu, hiçbiri çelişmedi) eklenir."""
        yeni = []
        for t in tanimlar:
            if not t.sinandi:
                continue
            kid = "web-" + hashlib.sha256(t.ad.encode()).hexdigest()[:12]
            k = {
                "id": kid,
                "ad": t.ad,
                "imza": t.imza,
                "adres": t.adres,
                "lisans": LISANS,
                "tarih": time.time(),
                "tutan": t.tutan,
                "toplam": len(t.ornekler),
                "ornekler": [{"kod": o.kod, "gorulen": o.gorulen} for o in t.ornekler if o.tuttu][:5],
            }
            self._k[kid] = k
            yeni.append(k)
        if yeni:
            self._yaz()
        return yeni

    def bul(self, ad: str) -> list[dict[str, Any]]:
        if not ad:
            return []
        tam = [k for k in self._k.values() if k["ad"] == ad]
        return tam or [k for k in self._k.values() if k["ad"].endswith("." + ad)]

    def sil(self, kid: str) -> bool:
        if self._k.pop(kid, None) is None:
            return False
        self._yaz()
        return True

    def liste(self) -> list[dict[str, Any]]:
        return sorted(self._k.values(), key=lambda k: k["ad"])


def anlat(k: dict[str, Any], dil: str = "tr") -> str:
    """Öğrenilmiş bir tanımın cevabı: imza ve Arboris'in kendi çalıştırıp gördüğü örnekler. Kaynak metne
    yazılmaz; cevabın üstündeki kaynak satırında görünür (``kaynak``)."""
    satirlar = [f"**`{k['imza']}`**"]
    if dil == "en":
        satirlar.append(
            "I learned this from the Python documentation by running its examples in my own sandbox:"
        )
    else:
        satirlar.append("Bunu Python belgesinden, örneklerini kendi kum havuzumda çalıştırarak öğrendim:")
    for o in k["ornekler"][:4]:
        kod = o["kod"].replace("\n", " ")
        satirlar.append(f"- `{kod}` → `{o['gorulen'] or '(çıktı yok)'}`")
    if dil == "en":
        satirlar.append(
            f"{k['tutan']} of the documentation's {k['toplam']} examples gave the same result when I ran "
            "them; none contradicted it (examples that depend on other parts of the page aren't counted)."
        )
    else:
        satirlar.append(
            f"Belgedeki {k['toplam']} örnekten {k['tutan']}'i benim çalıştırmamda da aynı sonucu verdi; "
            "çelişen yok (sayfanın başka bir yerine dayanan örnekler sayılmadı)."
        )
    return "\n".join(satirlar)


def kaynak(k: dict[str, Any]) -> dict[str, str]:
    """Cevabın üstündeki kaynak satırı için: adres, lisans, öğrenme tarihi."""
    return {
        "adres": k["adres"],
        "lisans": k["lisans"],
        "tarih": time.strftime("%Y-%m-%d", time.localtime(k["tarih"])),
        "tur": "ogrenme",
    }
