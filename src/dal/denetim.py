"""python -m dal.denetim  —  Arboris'in sağlık kontrolü. Hangi araçla ne yapılırsa yapılsın,
sonucu kabul etmeden önce bu komut çalıştırılır.

Denetlenenler:

1. Testler (``pytest`` kuruluysa ve proje klasöründen çalıştırılıyorsa).
2. Hafıza: ``~/.dal/hafiza.jsonl`` okunabiliyor mu? Okuma **bir kopyada** yapılır; denetim hiçbir
   dosyayı değiştirmez. Yabancı satır varsa sayısı söylenir (Arboris açılınca onları karantinaya ayırır).
3. ``~/.dal`` içinde Arboris'in oluşturmadığı dosyalar.
4. ``experiments/`` betikleri Arboris'in klasörüne (``~/.dal``) yazıyor mu? Deneyler yalnızca kendi
   çıktı klasörlerine yazar.
5. Dosyalardaki "Bağlantılar" açıklamaları güncel mi (``python -m dal.harita``)?

Çıkış kodu: sorun (✗) varsa 1, yalnızca uyarı (⚠) varsa 0.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.store, harita
    Kullananlar: —
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

#: Arboris'in kendi oluşturduğu ~/.dal içerikleri
BILINEN = {"hafiza.jsonl", "atlas.json", "konusmalar", "anlasilmayan.jsonl", "anlama", "bilgi", "sohbet", "soz", "dongu",
           "belgeler", "ayarlar.json", "tampon_kurallari.json", "tampon_tarifleri.json", "internet_ogrenilenler.json", "kullanici.json",
           # yalniz-yerel >>>
           "donanim",  # gerçek cihazın yazmadan önce alınan yedekleri
           # <<< yalniz-yerel
           "pencere"}  # uygulama penceresinin kendi tarayıcı profili
_BILINEN_DESEN = re.compile(r"^hafiza\.jsonl\.(yedek\d+|karantina\.jsonl|bozuk-[\d-]+)$")
_DAL_YAZAN = re.compile(r"""Path\.home\(\)\s*/\s*["']\.dal["']|["']~[/\\]\.dal|\\\.dal\\|dal_hafiza""")


def _satir(isaret: str, metin: str) -> str:
    return f"{isaret} {metin}"


def testler(proje: Path) -> tuple[str, str]:
    if not (proje / "tests").is_dir():
        return "⚠", "testler: proje klasöründe değilim (tests/ yok); atlandı. Proje klasöründen çalıştır."
    try:
        import pytest  # noqa: F401
    except ImportError:
        return "⚠", "testler: pytest kurulu değil (python -m pip install pytest); atlandı."
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider"], cwd=proje,
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})  # Windows'ta varsayılan UTF-8 değildir
    satirlar = r.stdout.strip().splitlines() or ["?"]
    son = satirlar[-1]
    if r.returncode == 0:
        return "✓", f"testler: {son}"
    neden = [s.strip() for s in satirlar + r.stderr.splitlines()
             if s.startswith(("E ", "ERROR", "FAILED")) or "Error:" in s][:3]
    ayrinti = "".join(f"\n    {s[:200]}" for s in neden)
    return "✗", f"testler başarısız: {son}{ayrinti}"


def hafiza(yol: Path) -> tuple[str, str]:
    if not yol.exists():
        return "✓", f"hafıza: {yol} yok (Arboris ilk açılışta oluşturur)."
    from dal.core.store import BranchStore, CorruptLogError, StoreError

    with tempfile.TemporaryDirectory() as t:
        kopya = Path(t) / "hafiza.jsonl"
        shutil.copy2(yol, kopya)
        try:
            s = BranchStore(kopya)
        except (CorruptLogError, StoreError) as e:
            return "✗", f"hafıza okunamıyor: {e}. Yedekler: {yol.name}.yedek1..3"
        n, k = len(s), s.karantina
        if s._fh is not None:
            s._fh.close()
    if k:
        return "⚠", (f"hafıza okunuyor ({n:,} dal), ama {k} yabancı satır var: başka bir program yazmış. "
                     "Arboris açılınca bunları silmeden karantina dosyasına ayırır.")
    return "✓", f"hafıza sağlam: {n:,} dal."


def klasor(dal: Path) -> tuple[str, str]:
    if not dal.exists():
        return "✓", f"{dal} yok."
    yabanci = sorted(p.name for p in dal.iterdir() if p.name not in BILINEN and not _BILINEN_DESEN.match(p.name))
    if yabanci:
        return "⚠", f"{dal} içinde Arboris'in oluşturmadığı {len(yabanci)} dosya/klasör: " + ", ".join(yabanci[:12])
    return "✓", f"{dal} içinde yalnızca Arboris'in dosyaları var."


def deneyler(proje: Path) -> tuple[str, str]:
    klasor_ = proje / "experiments"
    if not klasor_.is_dir():
        return "✓", "experiments/ yok."
    yazanlar = [p.name for p in sorted(klasor_.glob("*.py"))
                if _DAL_YAZAN.search(p.read_text(encoding="utf-8", errors="ignore"))]
    if yazanlar:
        return "⚠", ("Arboris'in klasörüne (~/.dal) yazan deney betikleri: " + ", ".join(yazanlar)
                     + ". Deneyler yalnızca kendi çıktı klasörlerine yazmalı.")
    return "✓", "deney betiklerinden hiçbiri Arboris'in klasörüne yazmıyor."


def harita_guncel_mi() -> tuple[str, str]:
    import contextlib
    import io

    from dal import harita

    with contextlib.redirect_stdout(io.StringIO()):
        eski = harita.main(["--denetle"])
    return ("✓", "dosyalardaki bağlantı açıklamaları güncel.") if eski == 0 else \
        ("⚠", "bağlantı açıklamaları eskimiş: python -m dal.harita ile güncelle.")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m dal.denetim", description="Arboris sağlık kontrolü")
    ap.add_argument("--proje", type=Path, default=Path.cwd())
    ap.add_argument("--dal", type=Path, default=Path.home() / ".dal")
    ap.add_argument("--testsiz", action="store_true", help="testleri çalıştırma (hızlı denetim)")
    a = ap.parse_args(argv)
    sonuclar = [] if a.testsiz else [testler(a.proje)]
    sonuclar += [hafiza(a.dal / "hafiza.jsonl"), klasor(a.dal), deneyler(a.proje), harita_guncel_mi()]
    print("Arboris denetimi\n")
    for isaret, metin in sonuclar:
        print(_satir(isaret, metin))
    sorun = sum(i == "✗" for i, _ in sonuclar)
    uyari = sum(i == "⚠" for i, _ in sonuclar)
    print("\n" + ("SORUN VAR: kabul etmeden önce düzeltilmeli." if sorun else
                  f"Geçti{f' ({uyari} uyarıyla)' if uyari else ''}."))
    return 1 if sorun else 0


if __name__ == "__main__":
    sys.exit(main())
