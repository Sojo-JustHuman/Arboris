"""Ek bileşenler: Arboris'in çekirdeğine gerekmeyen, isteyenin uygulamanın içinden kurduğu parçalar.

Hazır paket (Arboris.exe) yalnızca çekirdeği taşır: ~15 MB, Python gerektirmez. Ağır parçalar herkese
gerekmediği, ekran kartına göre seçilmesi gerektiği ya da başkasının modeli olduğu için pakete girmez;
kullanıcı isterse "Ek bileşenler" bölümünden kurar:

* **tampon**: geçici sohbet katmanı (Ollama + düşünmeyen Qwen3-4B; ``dal.tampon``). ~3,5 GB.
* **egitim**: kendi modellerini eğitmek ve kullanmak için ekran kartına uygun PyTorch. ~3 GB.
  Kaynak koddan kurulumda o Python'a kurulur. Hazır pakette ayrı bir Python ortamı (``uv`` ile) ve tam
  Arboris kurulur; paket bir sonraki açılışta o tam sürümü başlatır (``paket/arboris.py``).
* **ble**, **kart**: Bluetooth (``bleak``) ve USB kart (``pyserial``) için birkaç MB'lık parçalar. Donanım
  penceresindeki "Kur" düğmesi kurar; her işletim sisteminde aynı yoldur. Hazır paketin içinde gelirler.

Kurallar: hiçbir şey sorulmadan kurulmaz; kurulumdan önce nereye bağlanılacağı ve ne kadar indirileceği
yazılır; kurulum günlüğü canlı gösterilir. Ana sohbet penceresi yine internete çıkmaz.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dal (kök), ayarlar, tampon.istemci
    Kullananlar: arayuz.sunucu
"""

from __future__ import annotations

import importlib
import os
import platform
import re
import shutil
import site
import subprocess
import sys
import sysconfig
import threading
import time
import urllib.request
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

PROJE = "https://github.com/Sojo-JustHuman/Arboris"
UV_SURUM = "latest"

#: donanım parçaları: (pip adı, Debian/Ubuntu paketi); sürümler pyproject.toml ile aynıdır
DONANIM_PARCALARI = {"ble": ("bleak>=0.22", "python3-bleak"), "kart": ("pyserial>=3.5", "python3-serial")}


def paketli_mi() -> bool:
    """Hazır paket (PyInstaller) içinden mi çalışıyoruz?"""
    return bool(getattr(sys, "frozen", False))


def _etiket() -> str:
    try:
        from dal._paket import ETIKET  # type: ignore[import-not-found]  # yalnızca hazır pakette var

        return str(ETIKET)
    except ImportError:
        return "main"


def ortam_klasoru(ayar_yolu: Path | None = None) -> Path:
    """Hazır pakette kurulan ayrı Python ortamı: büyük olduğu için modellerin yanında (veri diski)."""
    from dal.ayarlar import depolama

    return depolama(ayar_yolu)["modeller"].parent / "ortam"


def ortam_python(ayar_yolu: Path | None = None) -> Path:
    o = ortam_klasoru(ayar_yolu)
    return o / "Scripts" / "python.exe" if os.name == "nt" else o / "bin" / "python"


def tam_surum_hazir(ayar_yolu: Path | None = None) -> bool:
    """Hazır paketin yanına tam Arboris (eğitim ortamıyla) kurulmuş mu?"""
    return ortam_python(ayar_yolu).exists() and (ortam_klasoru(ayar_yolu) / "arboris-tam.ok").exists()


# ----------------------------------------------------------------------------------------- algılama


def ekran_karti() -> dict[str, Any] | None:
    """NVIDIA ekran kartı ve sürücüsü (``nvidia-smi``); yoksa None."""
    exe = shutil.which("nvidia-smi")
    if exe is None:
        return None
    try:
        r = subprocess.run(
            [exe, "--query-gpu=name,driver_version,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    satir = (r.stdout or "").strip().splitlines()
    if r.returncode != 0 or not satir:
        return None
    parca = [p.strip() for p in satir[0].split(",")]
    if len(parca) < 2:
        return None
    try:
        bellek = int(float(parca[2])) if len(parca) > 2 else 0
    except ValueError:
        bellek = 0
    return {"ad": parca[0], "surucu": parca[1], "bellek_mb": bellek}


def torch_dizini(surucu: str | None) -> tuple[str, str]:
    """Sürücü sürümüne uyan PyTorch paket dizini: (etiket, adres). CUDA'nın istediği en düşük sürücüler."""
    if surucu:
        try:
            ana = float(".".join(surucu.split(".")[:2]))
        except ValueError:
            ana = 0.0
        for esik, etiket in ((570.0, "cu128"), (560.0, "cu126"), (520.0, "cu118")):
            if ana >= esik:
                return etiket, f"https://download.pytorch.org/whl/{etiket}"
    return "cpu", "https://download.pytorch.org/whl/cpu"


def torch_durumu(python: Path | str) -> dict[str, Any]:
    """Verilen Python'da torch var mı, ekran kartını görüyor mu (ayrı süreçte; bu süreç torch yüklemez)."""
    kod = (
        "import json\ntry:\n import torch\n print(json.dumps({'var': True, 'surum': torch.__version__, "
        "'cuda': torch.cuda.is_available()}))\nexcept Exception as e:\n print(json.dumps({'var': False}))"
    )
    try:
        r = subprocess.run([str(python), "-c", kod], capture_output=True, text=True, timeout=120)
        import json

        return dict(json.loads(r.stdout.strip().splitlines()[-1]))
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return {"var": False}


# ----------------------------------------------------------------------------------------- kurulum


class Kurulum:
    """Tek seferde tek kurulum; arka planda çalışır, günlüğü arayüze akar."""

    def __init__(self) -> None:
        self.kilit = threading.Lock()
        self.bilesen: str | None = None
        self.durum = "bos"  # bos | calisiyor | bitti | hata
        self.gunluk: list[str] = []
        self.baslangic = 0.0

    def yaz(self, s: str) -> None:
        for satir in s.replace("\r", "\n").splitlines():
            if satir.strip():
                self.gunluk.append(satir.rstrip()[:300])
        del self.gunluk[:-200]

    def baslat(self, bilesen: str, is_: Callable[[Kurulum], None]) -> bool:
        with self.kilit:
            if self.durum == "calisiyor":
                return False
            self.bilesen, self.durum, self.gunluk, self.baslangic = bilesen, "calisiyor", [], time.time()

        def kos() -> None:
            try:
                is_(self)
                self.durum = "bitti"
                self.yaz("✓ Bitti.")
            except Exception as e:  # kurulum hatası arayüzde görünmeli, sunucuyu düşürmemeli
                self.durum = "hata"
                self.yaz(f"✗ {type(e).__name__}: {e}")

        threading.Thread(target=kos, daemon=True).start()
        return True

    def komut(self, komut: list[str], ortam: dict[str, str] | None = None) -> None:
        self.yaz("$ " + " ".join(komut))
        env = {**os.environ, **(ortam or {})}
        p = subprocess.Popen(komut, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
        assert p.stdout is not None
        for b in iter(p.stdout.readline, b""):
            self.yaz(b.decode("utf-8", "replace"))
        if p.wait() != 0:
            raise RuntimeError(f"komut başarısız (çıkış kodu {p.returncode}): {komut[0]}")

    def ozet(self) -> dict[str, Any]:
        return {
            "bilesen": self.bilesen,
            "durum": self.durum,
            "gunluk": self.gunluk[-40:],
            "sure": int(time.time() - self.baslangic) if self.baslangic else 0,
        }


def _gecici_ortam(ayar_yolu: Path | None) -> dict[str, str]:
    """pip'in geçici dosyaları sistem diskini doldurmasın: veri diskinde geçici klasör."""
    t = ortam_klasoru(ayar_yolu).parent / "gecici"
    t.mkdir(parents=True, exist_ok=True)
    return {"TMP": str(t), "TEMP": str(t), "TMPDIR": str(t), "PIP_NO_CACHE_DIR": "1"}


def _ollama() -> str | None:
    adaylar = [shutil.which("ollama")]
    if os.name == "nt":
        adaylar.append(str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"))
    return next((a for a in adaylar if a and Path(a).exists()), None)


def tampon_kur(k: Kurulum, ayar_yolu: Path | None, ayarla: Callable[[], None]) -> None:
    from dal.tampon.istemci import VARSAYILAN_MODEL

    ollama = _ollama()
    if ollama is None:
        if os.name != "nt" or shutil.which("winget") is None:
            raise RuntimeError(
                "Ollama kurulu değil. https://ollama.com/download adresinden kurup yeniden dene."
            )
        k.yaz("Ollama kuruluyor (winget; Ollama'nın resmî paketi)…")
        k.komut(
            [
                "winget",
                "install",
                "-e",
                "--id",
                "Ollama.Ollama",
                "--accept-source-agreements",
                "--accept-package-agreements",
                "--disable-interactivity",
            ]
        )
        ollama = _ollama()
        if ollama is None:
            raise RuntimeError("Ollama kuruldu ama bulunamadı; bilgisayarı yeniden başlatıp tekrar dene.")
    k.yaz(f"Model indiriliyor: {VARSAYILAN_MODEL} (~2,5 GB; Apache 2.0)…")
    k.komut([ollama, "pull", VARSAYILAN_MODEL])
    ayarla()
    k.yaz("Tampon açıldı. Kapatmak için üstteki “tampon” düğmesi.")


def _sistem_yonetiyor() -> bool:
    """Bu Python'un paketlerini işletim sistemi mi yönetiyor (PEP 668; Debian, Ubuntu, Homebrew)?"""
    isaret = Path(sysconfig.get_path("stdlib")) / "EXTERNALLY-MANAGED"
    return sys.prefix == sys.base_prefix and isaret.exists()


def donanim_parcasi_kur(k: Kurulum, ad: str) -> None:
    """Küçük donanım parçasını Arboris'i çalıştıran Python'a kurar; Arboris'i yeniden açmak gerekmez."""
    paket, sistem_paketi = DONANIM_PARCALARI[ad]
    if paketli_mi():
        raise RuntimeError("bu parça hazır paketin içinde gelmeliydi; Arboris'in yeni sürümünü indir")
    if _sistem_yonetiyor():  # sistemin Python'unu zorlamayız
        raise RuntimeError("bu Python'un paketlerini işletim sistemi yönetiyor. Debian/Ubuntu: "
                           f"sudo apt install {sistem_paketi} · ya da Arboris'i bir venv içinde çalıştır")
    k.yaz(f"Bu Python'a kuruluyor: {sys.executable}")
    k.komut([sys.executable, "-m", "pip", "install", "--disable-pip-version-check", paket])
    kullanici = site.getusersitepackages()  # pip yazamadığı yerde buraya kurar; açılışta yoksa yolda değildir
    if site.ENABLE_USER_SITE and Path(kullanici).is_dir() and kullanici not in sys.path:
        site.addsitedir(kullanici)
    importlib.invalidate_caches()


def _uv_indir(k: Kurulum, hedef: Path) -> Path:
    """``uv`` (Python ve paket kurucusu; Astral, MIT/Apache) tek dosyası: GitHub yayınından."""
    sistem, makine = platform.system(), platform.machine().lower()
    mimari = "aarch64" if makine in ("arm64", "aarch64") else "x86_64"
    ad = {
        "Windows": f"uv-{mimari}-pc-windows-msvc.zip",
        "Darwin": f"uv-{mimari}-apple-darwin.tar.gz",
        "Linux": f"uv-{mimari}-unknown-linux-gnu.tar.gz",
    }[sistem]
    adres = f"https://github.com/astral-sh/uv/releases/{UV_SURUM}/download/{ad}"
    hedef.mkdir(parents=True, exist_ok=True)
    arsiv = hedef / ad
    k.yaz(f"uv indiriliyor: {adres}")
    with (
        urllib.request.urlopen(adres, timeout=120) as r,
        arsiv.open("wb") as f,
    ):  # kullanıcının "Kur" onayıyla
        shutil.copyfileobj(r, f)
    if ad.endswith(".zip"):
        with zipfile.ZipFile(arsiv) as z:
            z.extractall(hedef)
    else:
        import tarfile

        with tarfile.open(arsiv) as t:
            t.extractall(hedef, filter="data")
    uv = next(p for p in hedef.rglob("uv.exe" if os.name == "nt" else "uv") if p.is_file())
    uv.chmod(0o755)
    return uv


def egitim_kur(k: Kurulum, ayar_yolu: Path | None) -> None:
    kart = ekran_karti()
    etiket, dizin = torch_dizini(kart["surucu"] if kart else None)
    if kart:
        k.yaz(f"Ekran kartı: {kart['ad']} (sürücü {kart['surucu']}) → PyTorch {etiket}")
    else:
        k.yaz("NVIDIA ekran kartı bulunamadı → yalnızca işlemcili PyTorch (eğitim çok yavaş olur).")
    ortam = _gecici_ortam(ayar_yolu)
    if not paketli_mi():
        k.yaz(f"Bu Python'a kuruluyor: {sys.executable}")
        k.komut([sys.executable, "-m", "pip", "install", "--upgrade", "torch", "--index-url", dizin], ortam)
        k.komut(
            [sys.executable, "-m", "pip", "install", "huggingface_hub>=0.23", "pyarrow>=14", "pypdf>=4"],
            ortam,
        )
        return
    klasor = ortam_klasoru(ayar_yolu)
    uv = _uv_indir(k, klasor.parent / "araclar")
    k.komut([str(uv), "venv", "--python", "3.13", str(klasor)], ortam)
    py = str(ortam_python(ayar_yolu))
    k.komut([str(uv), "pip", "install", "--python", py, "torch", "--index-url", dizin], ortam)
    kaynak = f"dal[kod,belge] @ {PROJE}/archive/refs/" + (
        "heads/main.zip" if _etiket() == "main" else f"tags/{_etiket()}.zip"
    )
    k.yaz(f"Tam Arboris kuruluyor: {kaynak}")
    k.komut([str(uv), "pip", "install", "--python", py, kaynak], ortam)
    (klasor / "arboris-tam.ok").write_text(time.strftime("%Y-%m-%d %H:%M:%S"), encoding="utf-8")
    k.yaz("Arboris'i kapatıp yeniden aç: bir sonraki açılışta tam sürüm (modellerle) başlar.")


# ----------------------------------------------------------------------------------------- liste


def liste(ayar_yolu: Path | None, tampon_durum: Callable[[], dict[str, Any]]) -> list[dict[str, Any]]:
    """Arayüz için: her bileşenin ne olduğu, ne kadar indirileceği, nereye bağlanılacağı, kurulu mu."""
    from dal.tampon.istemci import VARSAYILAN_MODEL

    out = []
    try:
        td = tampon_durum()
    except Exception:
        td = {}
    tampon_destek = os.name == "nt" or _ollama() is not None
    out.append(
        {
            "ad": "tampon",
            "kurulu": bool(td.get("calisiyor") and td.get("model_var")),
            "boyut": "~3,5 GB",
            "destek": tampon_destek,
            "yerler": ["winget (Ollama.Ollama)", "registry.ollama.ai"]
            if _ollama() is None
            else ["registry.ollama.ai"],
            "not": ""
            if tampon_destek
            else "Bu sistemde önce Ollama'yı https://ollama.com/download adresinden kur.",
            "model": VARSAYILAN_MODEL,
        }
    )
    kart = ekran_karti()
    etiket, dizin = torch_dizini(kart["surucu"] if kart else None)
    if paketli_mi():
        kurulu = tam_surum_hazir(ayar_yolu)
        yerler = [
            "github.com (uv)",
            "python-build-standalone (Python 3.13)",
            re.sub(r"^https://", "", dizin),
            "pypi.org",
            "github.com (Arboris kaynak kodu)",
        ]
    else:
        kurulu = bool(torch_durumu(sys.executable).get("var"))
        yerler = [re.sub(r"^https://", "", dizin), "pypi.org"]
    out.append(
        {
            "ad": "egitim",
            "kurulu": kurulu,
            "boyut": "~3 GB" if etiket != "cpu" else "~0,3 GB",
            "destek": True,
            "yerler": yerler,
            "kart": kart,
            "torch": etiket,
            "paketli": paketli_mi(),
            "konum": str(ortam_klasoru(ayar_yolu)) if paketli_mi() else sys.executable,
            "not": ""
            if kart
            else "NVIDIA ekran kartı görünmüyor: eğitim yalnızca işlemcide, çok yavaş olur.",
        }
    )
    return out
