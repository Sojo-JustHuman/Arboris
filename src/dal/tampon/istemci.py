"""Tampon modelle konuşmak: bu bilgisayardaki Ollama sunucusu (yalnızca 127.0.0.1).

Model varsayılan olarak **işlemcide** çalıştırılır (``num_gpu: 0``): ekran kartı uzun eğitimlerle meşgulken
onun belleğine dokunmasın diye. Ayarlardan değiştirilebilir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: arayuz.sunucu, bilesenler, tampon.katman
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlparse

VARSAYILAN_MODEL = "qwen3:4b-instruct-2507-q4_K_M"
VARSAYILAN_ADRES = "http://127.0.0.1:11434"
# Eski varsayılan: Ollama'da "qwen3:4b" artık *düşünen* sürüm (qwen3:4b-thinking-2507) ve "think": false
# onu durdurmuyor; cevap yerine İngilizce düşünce metni geliyordu. Ayarda bu ad kalmışsa yenisi kullanılır.
ESKI_VARSAYILANLAR = frozenset({"qwen3:4b", "qwen3:4b-thinking", "qwen3:4b-thinking-2507-q4_K_M"})

_DUSUNCE_BASI = re.compile(
    r"^\W*(okay|ok|alright|hmm+|let me|let's|first,|wait|so,|the user|tamam,? kullanıcı)\b", re.IGNORECASE
)
_KULLANICIDAN_SOZ = re.compile(r"\b(the user|user's|kullanıcı(?:nın)?)\b", re.IGNORECASE)


def model_sec(ayardaki: object) -> str:
    """Ayardaki model adı; boşsa ya da eski (düşünen) varsayılansa yenisi."""
    ad = str(ayardaki or "").strip()
    return VARSAYILAN_MODEL if not ad or ad in ESKI_VARSAYILANLAR else ad


def dusunceyi_ayikla(metin: str) -> str:
    """Modelin "içinden düşündüğü" metni cevaptan ayırır; yalnızca düşünceyse boş döner.

    Kullanıcıya hiçbir zaman modelin düşünce metni gösterilmez: <think>…</think> blokları atılır, yalnızca
    kapanış etiketi varsa (açılışı şablonda kalmış) ondan sonrası alınır; etiketsiz ama kullanıcıdan
    üçüncü kişi olarak söz eden bir akıl yürütmeyle başlıyorsa ("Okay, the user asked…") cevap sayılmaz.
    """
    m = re.sub(r"<think>.*?</think>", "", metin, flags=re.DOTALL)
    if "</think>" in m:
        m = m.rsplit("</think>", 1)[1]
    if "<think>" in m:
        m = m.split("<think>", 1)[0]
    m = m.strip()
    if _DUSUNCE_BASI.match(m) and _KULLANICIDAN_SOZ.search(m[:400]):
        return ""
    return m


class TamponHatasi(RuntimeError):
    pass


class OllamaIstemci:
    def __init__(
        self,
        model: str = VARSAYILAN_MODEL,
        adres: str = VARSAYILAN_ADRES,
        islemci: bool = True,
        zaman_asimi: float = 180.0,
    ) -> None:
        if urlparse(adres).hostname not in ("127.0.0.1", "localhost", "::1"):
            raise TamponHatasi("tampon model yalnızca bu bilgisayarda çalışabilir (127.0.0.1)")
        self.model, self.adres, self.islemci, self.zaman_asimi = (
            model,
            adres.rstrip("/"),
            islemci,
            zaman_asimi,
        )

    def _istek(self, yol: str, veri: dict[str, Any] | None = None, zaman: float | None = None) -> Any:
        govde = None if veri is None else json.dumps(veri).encode()
        r = urllib.request.Request(self.adres + yol, data=govde, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(r, timeout=zaman or self.zaman_asimi) as y:
                return json.loads(y.read().decode())
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise TamponHatasi(f"tampon modele ulaşılamadı: {e}") from e

    def durum(self) -> dict[str, Any]:
        """{"calisiyor": Ollama açık mı, "model_var": model indirilmiş mi, "modeller": [...]}"""
        try:
            v = self._istek("/api/tags", zaman=3)
        except TamponHatasi:
            return {"calisiyor": False, "model_var": False, "modeller": []}
        adlar = [m.get("name", "") for m in v.get("models", [])]
        var = any(a == self.model or (a.split(":")[0] == self.model and ":" not in self.model) for a in adlar)
        return {"calisiyor": True, "model_var": var, "modeller": adlar}

    def sohbet(
        self,
        mesajlar: list[dict[str, str]],
        *,
        json_bicim: bool = False,
        sicaklik: float = 0.4,
        en_cok: int = 300,
    ) -> str:
        veri: dict[str, Any] = {
            "model": self.model,
            "messages": mesajlar,
            "stream": False,
            "think": False,
            "options": {"temperature": sicaklik, "num_predict": en_cok},
        }
        if self.islemci:
            veri["options"]["num_gpu"] = 0
        if json_bicim:
            veri["format"] = "json"
        v = self._istek("/api/chat", veri)
        ham = str(v.get("message", {}).get("content", ""))
        cevap = dusunceyi_ayikla(ham)
        if ham.strip() and not cevap:
            raise TamponHatasi(
                f"tampon model ({self.model}) cevap yerine kendi düşünce metnini üretti; "
                f"düşünmeyen bir model gerekli: {VARSAYILAN_MODEL} (kurmak için 14-Tampon-Kur)"
            )
        return cevap
