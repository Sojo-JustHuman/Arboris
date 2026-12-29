"""Düz dosya sınamaları: ad.arb + ad.beklenen (ve hata bekleniyorsa ad.hata).

ad.beklenen  programın standart çıktısı
ad.hata      varsa: hata çıktısı; program 1 koduyla bitmeli
"""
import subprocess
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[2]

# Klasör adı -> motora verilen ek seçenekler. Listede olmayan klasör programı çalıştırır.
KIPLER = {"kelime": ["--kelimeler"], "agac": ["--ağaç"], "agac_en": ["--tree"]}


def bul(dizin):
    return sorted(Path(dizin).rglob("*.arb"))


def sahipsizler(dizin):
    """Yanında .arb dosyası olmayan beklenen çıktı dosyaları."""
    return sorted(
        yol for yol in Path(dizin).rglob("*")
        if yol.suffix in (".beklenen", ".hata") and not yol.with_suffix(".arb").exists()
    )


def denetle(arb):
    """Sınamayı çalıştırır; uyuşmazlıkları liste olarak verir (boş liste: geçti)."""
    arb = Path(arb).resolve()
    beklenen = arb.with_suffix(".beklenen")
    hata = arb.with_suffix(".hata")
    if not beklenen.exists():
        return [f"beklenen çıktı dosyası yok: {beklenen.name}"]
    sonuc = subprocess.run(
        [sys.executable, "-m", "dal.arb", str(arb), *KIPLER.get(arb.parent.name, [])],
        cwd=KOK / "src", capture_output=True, encoding="utf-8", timeout=60,
    )
    istenen = (
        beklenen.read_text(encoding="utf-8"),
        hata.read_text(encoding="utf-8") if hata.exists() else "",
        1 if hata.exists() else 0,
    )
    bulunan = (sonuc.stdout, sonuc.stderr, sonuc.returncode)
    return [
        f"{ad}: beklenen {i!r}, bulunan {b!r}"
        for ad, i, b in zip(("çıktı", "hata çıktısı", "çıkış kodu"), istenen, bulunan)
        if i != b
    ]
