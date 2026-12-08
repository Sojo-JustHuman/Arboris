"""``.dalm``: modelin kendi ağırlık dosya biçimi. PyTorch gerektirmez.

Biçim::

    b"DALM\\x00\\x01\\n"                    sihirli bayt + sürüm
    u32 (küçük uçlu)                       üstbilgi uzunluğu
    JSON üstbilgi (UTF-8)                  ayar, sözlükler, eşik, tensör listesi (ad, şekil, konum)
    float32 dizileri (küçük uçlu)          tensörler, listedeki sırayla, arka arkaya

Üstbilgi okunabilir metindir: bir dosyanın hangi ayarlarla, hangi sözlükle, hangi veriyle
eğitildiği dosyanın kendisinde yazılıdır. Ağırlıklar düz float32 dizileridir; herhangi bir dil
(Rust çalıştırıcısı dahil) onları birkaç satırla okuyabilir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: dil.model.anlayici, dil.model.egit, onegitim.anlama, onegitim.deney,
        onegitim.model, onegitim.soz, topluluk
"""

from __future__ import annotations

import array
import json
import struct
import sys
from pathlib import Path
from typing import Any

SIHIR = b"DALM\x00\x01\n"


def yaz(yol: str | Path, ustbilgi: dict[str, Any], tensorler: list[tuple[str, list[int], bytes]]) -> None:
    """``tensorler``: (ad, şekil, küçük uçlu float32 baytları)."""
    meta = dict(ustbilgi)
    konum = 0
    liste = []
    for ad, sekil, veri in tensorler:
        liste.append({"ad": ad, "sekil": sekil, "konum": konum, "uzunluk": len(veri)})
        konum += len(veri)
    meta["tensorler"] = liste
    head = json.dumps(meta, ensure_ascii=False).encode("utf-8")
    yol = Path(yol)
    tmp = yol.with_suffix(yol.suffix + ".yaziliyor")
    with tmp.open("wb") as f:
        f.write(SIHIR)
        f.write(struct.pack("<I", len(head)))
        f.write(head)
        for _, _, veri in tensorler:
            f.write(veri)
    tmp.replace(yol)  # yarım yazılmış dosya asla geçerli görünmesin


def oku(yol: str | Path) -> tuple[dict[str, Any], dict[str, tuple[list[int], array.array[float]]]]:
    """Üstbilgi ve tensörler (şekil, düz float dizisi). Yalnızca standart kütüphane."""
    data = Path(yol).read_bytes()
    if not data.startswith(SIHIR):
        raise ValueError("bir .dalm dosyası değil (ya da desteklenmeyen sürüm)")
    n = struct.unpack("<I", data[len(SIHIR):len(SIHIR) + 4])[0]
    start = len(SIHIR) + 4
    meta = json.loads(data[start:start + n].decode("utf-8"))
    base = start + n
    out: dict[str, tuple[list[int], array.array[float]]] = {}
    for t in meta["tensorler"]:
        arr = array.array("f")
        arr.frombytes(data[base + t["konum"]: base + t["konum"] + t["uzunluk"]])
        if sys.byteorder != "little":
            arr.byteswap()
        expected = 1
        for s in t["sekil"]:
            expected *= s
        if len(arr) != expected:
            raise ValueError(f"{t['ad']}: boyut tutmuyor")
        out[t["ad"]] = (t["sekil"], arr)
    return meta, out
