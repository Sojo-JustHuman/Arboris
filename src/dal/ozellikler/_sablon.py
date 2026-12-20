"""Şablon: yazı tura. Çalışan bir örnek; kopyala, adını değiştir, kendininkini yap.

1. Bu dosyayı aynı klasöre, başında ``_`` olmadan kopyala: ``yazi_tura.py``.
2. Arboris'i kapatıp aç. Sohbete "yazı tura at" yaz; sol menüdeki "Yazı tura" düğmesine bas.
3. Değiştir, yeniden aç, bak. Vazgeçersen dosyayı sil: özellik de gider.

English: copy this file without the leading ``_`` (``yazi_tura.py``), restart Arboris, type "flip a coin" or
press the new menu button. Change it, restart, look. Delete the file and the feature is gone.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: ozellikler
    Kullananlar: —
"""

from __future__ import annotations

import random
from typing import Any

from dal.ozellikler import Baglam, Ozellik


def at(veri: dict[str, Any], b: Baglam) -> dict[str, Any]:
    """Panelin de sohbetin de kullandığı iş. ``b.bellek`` bu konuşma boyunca kalır."""
    yazi = random.random() < 0.5
    b.bellek["yazı" if yazi else "tura"] = b.bellek.get("yazı" if yazi else "tura", 0) + 1
    return {"sonuc": ("Heads" if yazi else "Tails") if b.dil == "en" else ("Yazı" if yazi else "Tura"),
            "yazi": b.bellek.get("yazı", 0), "tura": b.bellek.get("tura", 0)}


def cevapla(mesaj: str, b: Baglam) -> str | None:
    """Mesaj bize ait değilse None: Arboris "anlamadım" der, başka özellikler denenir."""
    soz = mesaj.lower()
    if "yazı tura" not in soz and "flip a coin" not in soz:
        return None
    return f"{at({}, b)['sonuc']}!"


# Panelin betiğinde üç hazır ad vardır: kutu (panelin kendisi), dil ("tr" | "en"), cagir(iş, veri).
PANEL = """
<p><button class="eb-dugme" id="yt-at">🪙</button></p>
<h2 id="yt-sonuc"></h2><p id="yt-sayi"></p>
<script>
kutu.querySelector("#yt-at").onclick = async () => {
  const r = await cagir("at", {});
  kutu.querySelector("#yt-sonuc").textContent = r.sonuc;
  kutu.querySelector("#yt-sayi").textContent = r.yazi + " / " + r.tura;
};
</script>
"""

OZELLIK = Ozellik(
    ad="yazi-tura",
    baslik=("Yazı tura", "Coin flip"),
    ornek=("yazı tura at", "flip a coin"),
    cevapla=cevapla,
    islemler={"at": at},
    panel=PANEL,
)
