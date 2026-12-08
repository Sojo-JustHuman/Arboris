"""Kod derlemini kimliklere çevirir: ``egitim.bin`` / ``dogrulama.bin`` (küçük uçlu ``uint16``).

Biçim Türkçe ön eğitimdekiyle aynıdır (``dal.onegitim.egit`` doğrudan okur): her dosya ``<bos>`` ile
başlar, ``<eos>`` ile biter. ``agirlik`` alanı olan dosyalar (kullanıcının seçtiği projeler) o kadar
kez yazılır. Doğrulama = derlemin ``dogrulama.jsonl``'ı: ne bölücünün ne modelin eğitiminde görülür.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: kodmodel.bolucu
    Kullananlar: kodmodel.__main__
"""

from __future__ import annotations

import array
import hashlib
import json
import multiprocessing as mp
import os
import sys
import time
from pathlib import Path
from typing import Any

from dal.kodmodel.bolucu import BOS, EOS, KodBolucu

SURUM = 1
_b: KodBolucu | None = None


def _baslat(yol: str) -> None:
    global _b
    _b = KodBolucu.yukle(yol)


def _kodla_parca(is_: tuple[str, str, bool]) -> tuple[str, int, int, int]:
    kaynak, hedef, agirlikli = is_
    assert _b is not None
    buf = array.array("H")
    dosya = karakter = 0
    with open(kaynak, encoding="utf-8") as f:
        for satir in f:
            d = json.loads(satir)
            ids = [BOS, *_b.kodla(d["metin"]), EOS]
            for _ in range(int(d.get("agirlik", 1)) if agirlikli else 1):
                buf.extend(ids)
                dosya += 1
                karakter += len(d["metin"])
    if sys.byteorder != "little":
        buf.byteswap()
    Path(hedef).write_bytes(buf.tobytes())
    return kaynak, len(buf), dosya, karakter


def kodla(derlem: Path, bolucu: Path, cikti: Path, isci: int | None = None, gunluk: Any = print) -> dict[str, Any]:
    t0 = time.time()
    cikti.mkdir(parents=True, exist_ok=True)
    b = KodBolucu.yukle(bolucu)
    if b.boyut > 65_535:
        raise SystemExit("sözlük uint16'ya sığmıyor")
    parcalar = sorted(derlem.glob("parca-*.jsonl"))
    dogrulama = derlem / "dogrulama.jsonl"
    if not parcalar or not dogrulama.exists():
        raise SystemExit(f"{derlem}: parca-*.jsonl ve dogrulama.jsonl gerekli")
    gecici = cikti / "gecici"
    gecici.mkdir(exist_ok=True)
    isler = [(str(p), str(gecici / f"{p.stem}.bin"), True) for p in parcalar]
    isler.append((str(dogrulama), str(gecici / "dogrulama.bin"), False))
    isci = isci or max(1, (os.cpu_count() or 2) - 1)
    gunluk(f"bölücü {bolucu.name} ({b.boyut:,} sözlük); {len(parcalar)} parça + doğrulama; {isci} işçi")
    sayi: dict[str, tuple[int, int, int]] = {}
    with mp.Pool(isci, initializer=_baslat, initargs=(str(bolucu),)) as havuz:
        for i, (k, n, d, c) in enumerate(havuz.imap_unordered(_kodla_parca, isler), 1):
            sayi[k] = (n, d, c)
            gunluk(f"  {i}/{len(isler)} parça kodlandı [{(time.time() - t0) / 60:.1f} dk]")

    def birlestir(hedef: Path, kaynaklar: list[str]) -> tuple[int, int, int]:
        top = [0, 0, 0]
        with hedef.open("wb") as out:
            for k in kaynaklar:
                g = gecici / f"{Path(k).stem}.bin"
                with g.open("rb") as f:
                    while blok := f.read(64 * 1024 * 1024):
                        out.write(blok)
                g.unlink()
                for j, v in enumerate(sayi[k]):
                    top[j] += v
        return top[0], top[1], top[2]

    ed = birlestir(cikti / "egitim.bin", [str(p) for p in parcalar])
    dd = birlestir(cikti / "dogrulama.bin", [str(dogrulama)])
    gecici.rmdir()
    meta = {
        "surum": SURUM, "tur": "kod", "dtype": "uint16-le", "bos": BOS, "eos": EOS,
        "bolucu": {"dosya": bolucu.name, "sha1": hashlib.sha1(bolucu.read_bytes()).hexdigest(), "boyut": b.boyut},
        "egitim": {"kimlik": ed[0], "makale": ed[1], "karakter": ed[2]},
        "dogrulama": {"kimlik": dd[0], "makale": dd[1], "karakter": dd[2]},
        "derlem": {"klasor": str(derlem), "parca": len(parcalar)},
        "sure_dk": round((time.time() - t0) / 60, 1),
    }
    (cikti / "kimlikler.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    gunluk(f"bitti: eğitim {ed[0]:,} kimlik ({ed[2] / max(ed[0], 1):.2f} karakter/kimlik), "
           f"doğrulama {dd[0]:,} kimlik [{(time.time() - t0) / 60:.1f} dk]")
    return meta
