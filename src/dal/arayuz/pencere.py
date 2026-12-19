"""Arboris'i ayrı bir uygulama penceresinde açar: adres çubuğu ve sekme yoktur, kendi simgesi vardır.

Hiçbir şey indirilmez; bilgisayarda zaten bulunan Edge, Chrome, Brave ya da Chromium'un "uygulama
penceresi" özelliği kullanılır. Windows'ta Edge hazır gelir. Hiçbiri yoksa ya da pencere açılamazsa
Arboris eskisi gibi varsayılan tarayıcıda açılır.

Pencerenin kendi profili vardır (~40 MB): kullanıcının geçmişi, eklentileri ve hesapları bu pencereye girmez. Profil
ayrı olduğu için pencerenin kapandığı da anlaşılır ve Arboris onunla birlikte kapanır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: arayuz.sunucu
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

#: pencerenin sade açılması için: karşılama ekranı, eşitleme, arka planda çalışma ve çeviri önerisi yok
_SECENEKLER = ("--no-first-run", "--no-default-browser-check", "--disable-sync", "--disable-background-mode",
               "--disable-features=Translate,msImplicitSignin")


def tarayici_adaylari(sistem: str = sys.platform) -> list[Path]:
    """Uygulama penceresi açabilen tarayıcılar, denenme sırasıyla."""
    if sistem == "win32":
        kokler = [os.environ.get(k) for k in ("PROGRAMFILES(X86)", "PROGRAMFILES", "LOCALAPPDATA")]
        yollar = ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe",
                  "BraveSoftware/Brave-Browser/Application/brave.exe", "Chromium/Application/chrome.exe")
        return [Path(k) / y for y in yollar for k in kokler if k]
    if sistem == "darwin":
        adlar = ("Google Chrome", "Microsoft Edge", "Brave Browser", "Chromium")
        return [k / f"{a}.app" / "Contents" / "MacOS" / a
                for a in adlar for k in (Path("/Applications"), Path.home() / "Applications")]
    bulunan = (shutil.which(a) for a in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                                         "microsoft-edge", "microsoft-edge-stable", "brave-browser"))
    return [Path(b) for b in bulunan if b]


def komut(tarayici: Path, adres: str, profil: Path) -> list[str]:
    return [str(tarayici), f"--app={adres}", f"--user-data-dir={profil}", "--window-size=1240,840", *_SECENEKLER]


def pencere_ac(adres: str, profil: Path) -> subprocess.Popen[bytes] | None:
    """Pencereyi açar; dönen süreç pencere açık kaldıkça yaşar. Uygun tarayıcı yoksa None."""
    for t in tarayici_adaylari():
        if t.is_file():
            try:
                return subprocess.Popen(komut(t, adres, profil), stdin=subprocess.DEVNULL,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except OSError:
                continue
    return None


def konsolu_kucult() -> None:
    """Kısayoldan açılınca arkada kalan siyah pencereyi küçültür (Windows; kapatmaz)."""
    if sys.platform == "win32" and os.environ.get("ARBORIS_KISAYOL"):
        import ctypes

        konsol = ctypes.windll.kernel32.GetConsoleWindow()
        if konsol:
            ctypes.windll.user32.ShowWindow(konsol, 6)  # SW_MINIMIZE
