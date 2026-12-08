"""İngilizce derlem: insan yazımı, lisansı uygun, ChatGPT öncesi İngilizce metin.

    python -m dal.derlem.ingilizce indir  --kaynak vikipedi  --hedef D:\\dal\\veri\\ham\\en [--en-cok-gb 25]
    python -m dal.derlem.ingilizce hazirla --kaynak vikipedi --ham D:\\dal\\veri\\ham\\en --cikti D:\\dal\\veri\\derlem-en

Kaynaklar (Hugging Face'teki hazır Parquet dosyaları; jeton gerekmez):

* **vikipedi**: ``legacy-datasets/wikipedia``, ``20220301.en`` (Mart 2022 dökümü: ChatGPT'den önce).
  Lisans: CC BY-SA 3.0 ve GFDL. Yaklaşık 6,4 milyon madde, ~20 GB.
* **gutenberg**: ``manu/project_gutenberg``, İngilizce bölüm. Project Gutenberg'in kitapları
  (ABD'de kamu malı). Yaklaşık 61 bin kitap, ~25 GB. Eski kitaplar olduğu için yapay zekâ metni yok.

Çıktı Türkçe derlemle **aynı biçimdedir** (``parca-00000.jsonl.gz``: ``{"id", "baslik", "paragraflar"}``,
``kaynak.json``, ``rapor.md``); böylece bölücü ve eğitim iki dili aynı yoldan okur. İndirme kaldığı
yerden sürer; inmiş dosya yeniden indirilmez.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dongu.ilerleme
    Kullananlar: —
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from dal.dongu.ilerleme import bildir

KAYNAKLAR: dict[str, dict[str, str]] = {
    "vikipedi": {"depo": "legacy-datasets/wikipedia", "desen": "data/20220301.en/", "lisans": "CC BY-SA 3.0, GFDL",
                 "aciklama": "İngilizce Vikipedi, 1 Mart 2022 dökümü (ChatGPT öncesi)"},
    "gutenberg": {"depo": "manu/project_gutenberg", "desen": "data/en-", "lisans": "Kamu malı (ABD), Project Gutenberg",
                  "aciklama": "Project Gutenberg İngilizce kitapları"},
}
PARCA_BOYUTU = 20_000  # bir parça dosyasındaki en çok belge sayısı
PARCA_SOZCUK = 25_000_000  # ve en çok sözcük (kitaplar uzun: parçalar belleğe sığsın, iş yarıda kalırsa az emek gitsin)
_HARF = re.compile(r"[^\W\d_]", re.U)
_GUT_BAS = re.compile(r"\*\*\*\s*START OF (THE|THIS) PROJECT GUTENBERG.*?\*\*\*", re.I | re.S)
_GUT_SON = re.compile(r"\*\*\*\s*END OF (THE|THIS) PROJECT GUTENBERG", re.I)
_GUT_YAPIMCI = re.compile(r"^(produced by|transcribed by|e-?text prepared by|this e-?book)", re.I)
_VIKI_SON_BOLUM = re.compile(r"^(references|external links|see also|further reading|notes|bibliography|sources)\s*$", re.I)


class Gorulen:
    """Tekrar eden paragraf süzgeci: 256 MB'lık bit dizisi, iki konum (Bloom süzgeci).

    Milyonlarca paragrafın özetini bellekte küme olarak tutmak gigabaytlar ister; bu süzgeç sabit
    bellekle çalışır. Bedeli: çok nadiren (yaklaşık binde iki) tekrar olmayan bir paragrafı da tekrar
    sanıp atar. Derlem için önemsiz bir kayıp."""

    def __init__(self, bit: int = 1 << 31) -> None:
        self.bit = bit
        self.dizi = bytearray(bit // 8)

    def gor(self, metin: str) -> bool:
        """Daha önce görüldüyse True; görülmediyse kaydeder ve False."""
        h = hashlib.blake2b(re.sub(r"\s+", " ", metin.lower()).encode(), digest_size=16).digest()
        konumlar = [int.from_bytes(h[:8], "little") % self.bit, int.from_bytes(h[8:], "little") % self.bit]
        var = all(self.dizi[k >> 3] & (1 << (k & 7)) for k in konumlar)
        for k in konumlar:
            self.dizi[k >> 3] |= 1 << (k & 7)
        return var


def g(msg: str) -> None:
    print(msg, flush=True)


# --------------------------------------------------------------------------- indirme
def indir(kaynak: str, hedef: Path, en_cok_gb: float | None) -> list[Path]:
    from huggingface_hub import HfApi, hf_hub_download

    k = KAYNAKLAR[kaynak]
    hedef.mkdir(parents=True, exist_ok=True)
    api = HfApi()
    dosyalar = sorted(f for f in api.list_repo_files(k["depo"], repo_type="dataset")
                      if f.startswith(k["desen"]) and f.endswith(".parquet"))
    if not dosyalar:
        raise SystemExit(f"{k['depo']} içinde {k['desen']}*.parquet bulunamadı.")
    g(f"{k['aciklama']}: {len(dosyalar)} dosya ({k['depo']})")
    toplam, inen = 0, []
    for i, f in enumerate(dosyalar, 1):
        if en_cok_gb is not None and toplam >= en_cok_gb * 1e9:
            g(f"Sınıra ulaşıldı ({en_cok_gb} GB); kalan {len(dosyalar) - i + 1} dosya indirilmedi.")
            break
        yol = Path(hf_hub_download(k["depo"], f, repo_type="dataset", local_dir=hedef / kaynak))
        toplam += yol.stat().st_size
        inen.append(yol)
        g(f"  [{i}/{len(dosyalar)}] {f} ({yol.stat().st_size / 1e6:.0f} MB; toplam {toplam / 1e9:.1f} GB)")
        bildir(100 * i / len(dosyalar), ozet=f"{i}/{len(dosyalar)} dosya indi ({toplam / 1e9:.1f} GB)")
    (hedef / kaynak / "kaynak.json").write_text(json.dumps(
        {**k, "dosya": len(inen), "bayt": toplam, "indirme": time.strftime("%Y-%m-%d")}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    return inen


# --------------------------------------------------------------------------- temizlik
def iyi_paragraf(p: str, en_az_sozcuk: int = 6) -> bool:
    w = p.split()
    if len(w) < en_az_sozcuk:
        return False
    harf = len(_HARF.findall(p))
    return harf >= 0.6 * len(p.replace(" ", ""))


def vikipedi_paragraflar(metin: str) -> list[str]:
    """HF Vikipedi metni: paragraflar boş satırla ayrılmış, başlıklar tek satır. Kaynakça vb. sonrası atılır."""
    out: list[str] = []
    for blok in re.split(r"\n\s*\n", metin):
        blok = re.sub(r"\s+", " ", blok).strip()
        if _VIKI_SON_BOLUM.match(blok):
            break
        if iyi_paragraf(blok):
            out.append(blok)
    return out


def gutenberg_paragraflar(metin: str) -> list[str]:
    """Project Gutenberg başlık ve lisans eklerini atar; satır kırılmış paragrafları birleştirir."""
    m = _GUT_BAS.search(metin)
    if m:
        metin = metin[m.end():]
    m = _GUT_SON.search(metin)
    if m:
        metin = metin[:m.start()]
    out: list[str] = []
    for blok in re.split(r"\n\s*\n", metin.replace("\r\n", "\n")):
        blok = re.sub(r"\s+", " ", blok).strip()
        if _GUT_YAPIMCI.match(blok) or blok.isupper():
            continue
        if iyi_paragraf(blok):
            out.append(blok)
    return out


def _belgeler(kaynak: str, dosyalar: list[Path]) -> Iterator[tuple[str, str, list[str]]]:
    import pyarrow.parquet as pq

    for f in dosyalar:
        tablo = pq.ParquetFile(f)
        for grup in tablo.iter_batches(batch_size=500):
            sutun = grup.to_pydict()
            for i in range(len(sutun["text"])):
                metin = sutun["text"][i] or ""
                if kaynak == "vikipedi":
                    yield str(sutun.get("id", [""])[i]), str(sutun.get("title", [""])[i]), vikipedi_paragraflar(metin)
                else:
                    ilk = next((s.strip() for s in metin.splitlines() if s.strip().lower().startswith("title:")), "")
                    yield str(sutun.get("id", [""])[i]), ilk[6:].strip(), gutenberg_paragraflar(metin)


def hazirla(kaynak: str, ham: Path, cikti: Path) -> dict[str, Any]:
    dosyalar = sorted((ham / kaynak).rglob("*.parquet"))
    if not dosyalar:
        raise SystemExit(f"{ham / kaynak} içinde Parquet dosyası yok; önce: indir --kaynak {kaynak}")
    cikti.mkdir(parents=True, exist_ok=True)
    gorulen = Gorulen()
    sayi = {"belge": 0, "paragraf": 0, "sozcuk": 0, "tekrar": 0, "bos": 0}
    parca_no, parca_belge, parca_sozcuk, f = 0, 0, 0, None
    t0 = time.time()
    try:
        for bid, baslik, paragraflar in _belgeler(kaynak, dosyalar):
            tekil = []
            for p in paragraflar:
                if gorulen.gor(p):
                    sayi["tekrar"] += 1
                    continue
                tekil.append(p)
            if not tekil:
                sayi["bos"] += 1
                continue
            if f is None or parca_belge >= PARCA_BOYUTU or parca_sozcuk >= PARCA_SOZCUK:
                if f is not None:
                    f.close()
                f = gzip.open(cikti / f"parca-{parca_no:05d}.jsonl.gz", "wt", encoding="utf-8")  # noqa: SIM115
                parca_no, parca_belge, parca_sozcuk = parca_no + 1, 0, 0
            f.write(json.dumps({"id": f"{kaynak}-{bid}", "baslik": baslik, "paragraflar": tekil},
                               ensure_ascii=False) + "\n")
            parca_belge += 1
            parca_sozcuk += sum(len(p.split()) for p in tekil)
            sayi["belge"] += 1
            sayi["paragraf"] += len(tekil)
            sayi["sozcuk"] += sum(len(p.split()) for p in tekil)
            if sayi["belge"] % 5_000 == 0:
                bildir(None, ozet=f"{sayi['belge']:,} belge, {sayi['sozcuk'] / 1e6:,.0f} milyon sözcük hazır")
            if sayi["belge"] % 50_000 == 0:
                g(f"  {sayi['belge']:,} belge, {sayi['sozcuk'] / 1e6:,.0f} milyon sözcük "
                  f"[{(time.time() - t0) / 60:.1f} dk]")
    finally:
        if f is not None:
            f.close()
    k = KAYNAKLAR[kaynak]
    meta = {"dil": "en", "kaynak": kaynak, "depo": k["depo"], "aciklama": k["aciklama"], "lisans": k["lisans"],
            "hazirlama": time.strftime("%Y-%m-%d"), **sayi, "parca": parca_no}
    (cikti / "kaynak.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    (cikti / "rapor.md").write_text(
        f"# İngilizce derlem: {k['aciklama']}\n\n- Lisans: {k['lisans']}\n- Belge: {sayi['belge']:,}\n"
        f"- Paragraf: {sayi['paragraf']:,}\n- Sözcük: {sayi['sozcuk']:,}\n- Tekrar eden paragraf (atıldı): "
        f"{sayi['tekrar']:,}\n- Boş kalan belge (atıldı): {sayi['bos']:,}\n", encoding="utf-8")
    g(f"Bitti: {sayi['belge']:,} belge, {sayi['sozcuk']:,} sözcük -> {cikti}")
    return meta


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m dal.derlem.ingilizce", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("komut", choices=["indir", "hazirla"])
    ap.add_argument("--kaynak", choices=sorted(KAYNAKLAR), required=True)
    ap.add_argument("--hedef", type=Path, help="indir: ham dosyaların klasörü")
    ap.add_argument("--ham", type=Path, help="hazirla: indirilen ham dosyaların klasörü")
    ap.add_argument("--cikti", type=Path, help="hazirla: derlem klasörü")
    ap.add_argument("--en-cok-gb", type=float, default=None, help="indir: en çok bu kadar GB indir")
    a = ap.parse_args(argv)
    if a.komut == "indir":
        if a.hedef is None:
            ap.error("--hedef gerekli")
        indir(a.kaynak, a.hedef, a.en_cok_gb)
    else:
        if a.ham is None or a.cikti is None:
            ap.error("--ham ve --cikti gerekli")
        hazirla(a.kaynak, a.ham, a.cikti)
    return 0


if __name__ == "__main__":
    sys.exit(main())
