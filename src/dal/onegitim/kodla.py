"""Derlemi parça kimliklerine çevirip diske yazar: ön eğitim bunları doğrudan okur.

    python -m dal.onegitim kodla <derlem> --bolucu bolucu.json --boyut 16000 --cikti <klasör>

Çıktılar:

- ``egitim.bin``, ``dogrulama.bin``: küçük uçlu ``uint16`` kimlik dizileri (sözlük ≤ 65.535).
  Her makale ``<bos>`` ile başlar. Paragraflar ayrı ayrı kodlanır (her biri ``▁`` ile başlar,
  cümle içindeki sözcüklerle aynı parçalar) ve aralarına satır sonu kimliği (``<0x0A>``) konur.
- ``kimlikler.json``: bölücü dosyasının sha1'i, sözlük boyu, sayılar, derlem bilgisi.

**Doğrulama** = derlemin son parçası. Bölücünün de eğitimine girmeyen parça budur; yani ön eğitimin
doğrulama metni ne bölücünün ne modelin göremediği metindir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: bolucu.bpe, derlem.satir, dongu.ilerleme
    Kullananlar: onegitim.__main__
"""

from __future__ import annotations

import array
import gzip
import hashlib
import json
import multiprocessing as mp
import os
import sys
import time
from pathlib import Path
from typing import Any

from dal.bolucu.bpe import BAYT0, Bolucu
from dal.derlem.satir import paragraflar as satir_paragraflari
from dal.dongu.ilerleme import bildir

BOS = 1
SATIR = BAYT0 + 0x0A  # "\n" baytı
SURUM = 1

_bolucu: Bolucu | None = None


def _baslat(yol: str, boyut: int) -> None:
    global _bolucu
    _bolucu = Bolucu.yukle(yol, boyut)


def _parca_kodla(is_: tuple[str, str]) -> tuple[str, int, int, int]:
    """Bir derlem parçasını kodlayıp geçici bir .bin dosyasına yazar. Yazım atomiktir ve sayılar yanına
    ``.json`` olarak konur: iş yarıda kalırsa biten parçalar yeniden kodlanmaz."""
    kaynak, hedef = is_
    yan = Path(hedef).with_suffix(".json")
    if Path(hedef).exists() and yan.exists():
        n, m, c = json.loads(yan.read_text(encoding="utf-8"))
        return kaynak, n, m, c
    assert _bolucu is not None
    b = _bolucu
    buf = array.array("H")
    makale = karakter = 0
    with gzip.open(kaynak, "rt", encoding="utf-8") as f:
        for line in f:
            buf.append(BOS)
            for j, para in enumerate(satir_paragraflari(json.loads(line))):
                if j:
                    buf.append(SATIR)
                    karakter += 1
                buf.extend(b.kodla(para))
                karakter += len(para)
            makale += 1
    if sys.byteorder != "little":
        buf.byteswap()
    tmp = Path(hedef).with_suffix(".yaziliyor")
    tmp.write_bytes(buf.tobytes())
    os.replace(tmp, hedef)
    yan.write_text(json.dumps([len(buf), makale, karakter]), encoding="utf-8")
    return kaynak, len(buf), makale, karakter


def _sha1(yol: Path) -> str:
    return hashlib.sha1(yol.read_bytes()).hexdigest()


def kodla(derlem: str | Path, bolucu: str | Path, cikti: str | Path, *, boyut: int = 16_000,
          isci: int | None = None, sessiz: bool = False) -> dict[str, Any]:
    derlem, bolucu, cikti = Path(derlem), Path(bolucu), Path(cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    def log(m: str) -> None:
        if not sessiz:
            print(m, flush=True)

    b = Bolucu.yukle(bolucu, boyut)
    if b.boyut > 65_535:
        raise SystemExit("sözlük uint16'ya sığmıyor")
    parcalar = sorted(derlem.glob("parca-*.jsonl.gz"))
    if len(parcalar) < 2:
        raise SystemExit(f"{derlem}: en az iki derlem parçası gerekli")
    # Doğrulama parçası, bölücünün de görmediği parçadır: çok kaynaklı bölücüde her kaynağın kendi ölçüm
    # parçası kayıtlıdır; tek kaynaklıda "olcum_parcasi"; bilinmiyorsa son parça.
    coklu = b.bilgi.get("olcum_parcalari")
    olcum = coklu.get(derlem.name) if isinstance(coklu, dict) else b.bilgi.get("olcum_parcasi")
    dogrulama = next((p for p in parcalar if p.name == olcum), parcalar[-1])
    egitim = [p for p in parcalar if p != dogrulama]
    gecici = cikti / "gecici"
    gecici.mkdir(exist_ok=True)
    isler = [(str(p), str(gecici / (p.name.split(".")[0] + ".bin"))) for p in [*egitim, dogrulama]]
    isci = isci or max(1, (os.cpu_count() or 2) - 1)
    log(f"bölücü {bolucu.name} ({b.boyut:,} sözlük); {len(egitim)} parça eğitim, doğrulama {dogrulama.name}; {isci} işçi")

    sayi: dict[str, tuple[int, int, int]] = {}
    with mp.Pool(isci, initializer=_baslat, initargs=(str(bolucu), boyut)) as havuz:
        for i, (k, n, m, c) in enumerate(havuz.imap_unordered(_parca_kodla, isler), 1):
            sayi[k] = (n, m, c)
            gecen = time.time() - t0
            bildir(100 * i / len(isler), gecen / i * (len(isler) - i), f"{i}/{len(isler)} parça kodlandı")
            log(f"  {i}/{len(isler)} parça [{gecen / 60:.1f} dk]")

    def birlestir(hedef: Path, kaynaklar: list[Path]) -> tuple[int, int, int]:
        top = [0, 0, 0]
        with hedef.open("wb") as out:
            for p in kaynaklar:
                g = gecici / (p.name.split(".")[0] + ".bin")
                out.write(g.read_bytes())
                for j, v in enumerate(sayi[str(p)]):
                    top[j] += v
        return top[0], top[1], top[2]

    e = birlestir(cikti / "egitim.bin", egitim)
    d = birlestir(cikti / "dogrulama.bin", [dogrulama])
    for g in gecici.iterdir():
        g.unlink()
    gecici.rmdir()
    kaynak_yol = derlem / "kaynak.json"
    kaynak = json.loads(kaynak_yol.read_text(encoding="utf-8")) if kaynak_yol.exists() else {}
    meta = {
        "surum": SURUM, "dtype": "uint16-le", "bos": BOS, "satir": SATIR,
        "bolucu": {"dosya": bolucu.name, "sha1": _sha1(bolucu), "boyut": b.boyut},
        "egitim": {"kimlik": e[0], "makale": e[1], "karakter": e[2], "parcalar": [p.name for p in egitim]},
        "dogrulama": {"kimlik": d[0], "makale": d[1], "karakter": d[2], "parca": dogrulama.name},
        "derlem": {k: kaynak.get(k) for k in ("kaynak_dosya", "kaynak_sha1", "lisans", "hat_surumu") if k in kaynak},
        "sure_dk": round((time.time() - t0) / 60, 1),
    }
    (cikti / "kimlikler.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    log(f"bitti: eğitim {e[0]:,} kimlik ({e[2] / max(e[0], 1):.2f} karakter/kimlik), doğrulama {d[0]:,} kimlik "
        f"[{(time.time() - t0) / 60:.1f} dk]")
    return meta
