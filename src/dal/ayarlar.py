"""Kullanıcı ayarları (``~/.dal/ayarlar.json``): arayüz dili ve depolama yerleri.

Arayüz ve döngü aynı dosyayı okur. Depolama yerleri arayüzde (Arka plan → Depolama) seçilir:

* ``veri``: indirilen ham dosyalar ve derlemler. Büyük (~100 GB), sırayla okunup yazılır: dönen disk (HDD)
  yeter.
* ``hizli``: kodlanmış eğitim verisi (~20 GB). Eğitim buradan **rastgele** okur: SSD'de olması eğitimi
  hızlandırır.
* ``modeller``: eğitilen modeller ve eğitim kayıtları (büyük modelde ~5 GB'lık kayıt, 30 dakikada bir).

Seçilmemişse varsayılanlar kullanılır (Windows'ta ``D:\\dal\\…`` varsa o, yoksa ev klasöründe ``dal``).
``diskler()`` bilgisayardaki sürücüleri, türlerini (SSD/HDD, bilinebiliyorsa) ve boş yerlerini verir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: arayuz.sunucu, bilesenler, dongu.__main__
"""

from __future__ import annotations

import json
import os
import shutil
import string
import subprocess
import sys
from pathlib import Path
from typing import Any

DEPOLAMA_ANAHTARLARI = ("veri", "hizli", "modeller")
DILLER = ("tr", "en")


def varsayilan_yol() -> Path:
    return Path.home() / ".dal" / "ayarlar.json"


def oku(yol: Path | None = None) -> dict[str, Any]:
    try:
        v = json.loads((yol or varsayilan_yol()).read_text(encoding="utf-8"))
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def yaz(ayar: dict[str, Any], yol: Path | None = None) -> None:
    yol = yol or varsayilan_yol()
    yol.parent.mkdir(parents=True, exist_ok=True)
    tmp = yol.with_suffix(".yaziliyor")
    tmp.write_text(json.dumps(ayar, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, yol)


def varsayilan_depolama() -> dict[str, str]:
    kok = Path(r"D:\dal") if os.name == "nt" and Path("D:\\").exists() else Path.home() / "dal"
    return {
        "veri": str(kok / "veri"),
        "hizli": str(kok / "veri" / "kimlik-2dil"),
        "modeller": str(kok / "modeller"),
    }


def depolama(yol: Path | None = None) -> dict[str, Path]:
    """Seçilmiş yerler; seçilmeyenler varsayılan."""
    secilen = oku(yol).get("depolama") or {}
    v = varsayilan_depolama()
    return {k: Path(secilen.get(k) or v[k]) for k in DEPOLAMA_ANAHTARLARI}


def depolama_secildi_mi(yol: Path | None = None) -> bool:
    return bool(oku(yol).get("depolama"))


# ------------------------------------------------------------------------------------------- diskler


def _windows_turleri() -> dict[str, str]:
    """Sürücü harfi → "SSD"/"HDD". PowerShell'in depolama komutlarıyla; olmazsa boş."""
    betik = (
        "Get-Partition | Where-Object DriveLetter | ForEach-Object { $d = $_.DiskNumber; "
        '$p = Get-PhysicalDisk | Where-Object DeviceId -eq "$d"; '
        "[pscustomobject]@{H=[string]$_.DriveLetter; T=[string]$p.MediaType} } | ConvertTo-Json -Compress"
    )
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command", betik],
            capture_output=True,
            text=True,
            timeout=20,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        v = json.loads(r.stdout or "[]")
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}
    v = v if isinstance(v, list) else [v]
    return {str(x.get("H", "")).upper(): str(x.get("T", "")) for x in v if x.get("T") in ("SSD", "HDD")}


def _linux_turu(yol: Path) -> str:
    try:
        aygit = os.stat(yol).st_dev
        ad = Path(f"/sys/dev/block/{os.major(aygit)}:{os.minor(aygit)}").resolve()
        for p in (ad, ad.parent):
            r = p / "queue" / "rotational"
            if r.exists():
                return "HDD" if r.read_text().strip() == "1" else "SSD"
    except (OSError, ValueError):
        pass
    return ""


def diskler() -> list[dict[str, Any]]:
    out = []
    if os.name == "nt":
        turler = _windows_turleri()
        for h in string.ascii_uppercase:
            kok = Path(f"{h}:\\")
            try:
                u = shutil.disk_usage(kok)
            except OSError:
                continue
            out.append(
                {
                    "kok": str(kok),
                    "tur": turler.get(h, ""),
                    "bos_gb": round(u.free / 1e9),
                    "toplam_gb": round(u.total / 1e9),
                }
            )
    else:
        for kok in [Path.home(), *(Path("/mnt").iterdir() if Path("/mnt").exists() else [])]:
            try:
                u = shutil.disk_usage(kok)
            except OSError:
                continue
            out.append(
                {
                    "kok": str(kok),
                    "tur": _linux_turu(kok) if sys.platform.startswith("linux") else "",
                    "bos_gb": round(u.free / 1e9),
                    "toplam_gb": round(u.total / 1e9),
                }
            )
    return out


def yer_denetle(yol: str) -> str | None:
    """Klasör kullanılabilir mi? Sorun varsa açıklama, yoksa None. Klasör yoksa oluşturulabilmeli."""
    p = Path(yol)
    if not yol.strip() or not p.is_absolute():
        return "tam bir klasör yolu yazılmalı (ör. D:\\dal\\veri)"
    try:
        p.mkdir(parents=True, exist_ok=True)
        deneme = p / ".arboris-yazma-denemesi"
        deneme.write_text("1", encoding="utf-8")
        deneme.unlink()
    except OSError as e:
        return f"klasöre yazılamıyor ({e.strerror or e})"
    return None
