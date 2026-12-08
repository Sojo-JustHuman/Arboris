"""The Stack (dedup) Python bölümünü indirir: istenen boyuta kadar, kaldığı yerden devam ederek.

Veri seti kapılıdır: Hugging Face hesabıyla kullanım koşullarını kabul etmek ve bir okuma jetonu
gerekir. Jeton bu bilgisayarda Hugging Face'in kendi önbelleğinde saklanır; Arboris'e gömülmez.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: kodderlem.__main__
"""

from __future__ import annotations

import getpass
import os
import shutil
import sys
from pathlib import Path
from typing import Any

DEPO = "bigcode/the-stack-dedup"
KLASOR = "data/python"
SAYFA = "https://huggingface.co/datasets/bigcode/the-stack-dedup"


def _jeton() -> str | None:
    from huggingface_hub import get_token, login

    j = os.environ.get("HF_TOKEN") or get_token()
    if j:
        return j
    print("Hugging Face jetonu bulunamadı. https://huggingface.co/settings/tokens adresinden 'Read' türünde\n"
          "bir jeton oluşturup buraya yapıştır ve Enter'a bas. (Yapıştıramazsan Ctrl+C ile çık, PowerShell'de\n"
          "  $env:HF_TOKEN = Read-Host \"jeton\"\nyazıp jetonu orada yapıştır, sonra komutu yeniden çalıştır.)", flush=True)
    j = input("jeton: ").strip() if not sys.stdin.isatty() else getpass.getpass("jeton (yazarken görünmez): ").strip()
    if not j:
        return None
    login(token=j, add_to_git_credential=False)
    return j


def indir(ham: Path, gb: float, gunluk: Any = print) -> list[Path]:
    from huggingface_hub import HfApi, hf_hub_download
    from huggingface_hub.errors import GatedRepoError, HfHubHTTPError

    jeton = _jeton()
    if not jeton:
        raise SystemExit("Jeton olmadan indiremem.")
    api = HfApi(token=jeton)
    try:
        dosyalar = sorted((f for f in api.list_repo_tree(DEPO, path_in_repo=KLASOR, repo_type="dataset")
                           if getattr(f, "size", None) and f.path.endswith(".parquet")), key=lambda f: f.path)
    except GatedRepoError as e:
        raise SystemExit(f"Veri setinin koşullarını henüz kabul etmemişsin. Şu sayfada giriş yapıp kabul et:\n  {SAYFA}") from e
    except HfHubHTTPError as e:
        raise SystemExit(f"Hugging Face'e ulaşılamadı ya da jeton geçersiz: {e}") from e
    sinir = int(gb * 1024**3)
    secilen: list[Any] = []
    toplam = 0
    for f in dosyalar:
        if toplam + f.size > sinir and secilen:
            break
        secilen.append(f)
        toplam += f.size
    ham.mkdir(parents=True, exist_ok=True)
    zaten = sum((ham / f.path).stat().st_size for f in secilen if (ham / f.path).exists())
    bos = shutil.disk_usage(ham).free
    # sıkıştırılmış parquet açılınca derlem kabaca 3 katı yer tutar (süzülenler düşülmeden, ihtiyatlı)
    gerek = toplam - zaten + 3 * toplam + 5 * 1024**3
    if gerek > bos:
        raise SystemExit(f"Diskte yer yetmez: indirme + derlem için ~{gerek / 1024**3:.0f} GB gerek (5 GB pay dahil), "
                         f"boş {bos / 1024**3:.1f} GB. --gb ile daha küçük bir boyut ver.")
    gunluk(f"Python bölümünde {len(dosyalar)} dosya var; {len(secilen)} tanesi (~{toplam / 1024**3:.1f} GB) indirilecek.")
    yollar = []
    for i, f in enumerate(secilen, 1):
        hedef = ham / f.path
        if hedef.exists() and hedef.stat().st_size == f.size:
            gunluk(f"  [{i}/{len(secilen)}] {f.path}: zaten var")
        else:
            gunluk(f"  [{i}/{len(secilen)}] {f.path} ({f.size / 1024**2:,.0f} MB) indiriliyor…")
            try:
                hf_hub_download(DEPO, f.path, repo_type="dataset", local_dir=ham, token=jeton)
            except GatedRepoError as e:
                raise SystemExit("Dosya listesini görebiliyorum ama indirme izni yok: veri setinin kullanım koşulları "
                                 "bu jetonun hesabıyla kabul edilmemiş. Aynı hesapla giriş yapıp şu sayfada "
                                 f"koşulları kabul et, sonra komutu yeniden çalıştır:\n  {SAYFA}") from e
        yollar.append(hedef)
    return yollar
