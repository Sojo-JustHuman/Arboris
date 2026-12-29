"""Kum havuzu: denenen kodun çalıştığı kapalı alan.

Kod ayrı bir Python sürecinde, yalıtılmış kipte (``-I``: kullanıcı ve ortam ayarları okunmaz),
geçici ve boş bir klasörde, süre ve bellek sınırıyla çalışır (Linux'ta işlemci sınırı da konur). Bellek sınırı
şarttır: ``[0] * 10**9`` süre dolmadan 8 GB ister ve bilgisayarı kilitler.
Ağ ve dosya erişimini işletim sistemi düzeyinde tam kapatmak bu katmanın işi değildir: Dal'ın
denediği kod yalnızca katalogdaki eylemlerden kurulur ve katalogda ağ ya da dosya eylemi yoktur.

Gözlem: çıktı (stdout), döndürülen değer (``repr``), hata türü. Dal dünyayı yalnızca bunlarla görür.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: internet.pybelge, kod.acikla, kod.atlas, kod.cozucu, kod.cumle, kod.etkilesim,
        kod.k0, kod.kalip, kod.kesif, kod.olcum, kodmodel.sinav
"""

from __future__ import annotations

import atexit
import contextlib
import functools
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any

SURE = 5.0  # saniye
BELLEK = 512 * 2**20  # bir sürecin ayırabileceği en çok bellek (Linux'ta koşucunun kendisi koyar)

_KOSUCU = r'''
import json, sys
try:
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (512 * 2**20, 512 * 2**20))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
except Exception:
    pass
import io, contextlib
sonuclar = []
for kod in json.loads(sys.stdin.read()):
    cikti = io.StringIO()
    sonuc = {"cikti": "", "deger": None, "hata": None}
    ortam = {"__builtins__": __builtins__}
    try:
        with contextlib.redirect_stdout(cikti):
            exec(compile(kod, "<dal>", "exec"), ortam)
            if "f" in ortam:
                d = ortam["f"](*ortam.get("__girdi__", []))
                try:
                    sonuc["deger"] = json.dumps(d)  # dilden bağımsız biçim: 7, true, "abc", [1, 2]
                except TypeError:
                    sonuc["deger"] = repr(d)
    except BaseException as e:
        sonuc["hata"] = type(e).__name__
    sonuc["cikti"] = cikti.getvalue()[:20000]
    sonuclar.append(sonuc)
sys.stdout.write("\n@@DAL@@" + json.dumps(sonuclar))
'''


#: Hazır pakette (Arboris.exe) Python ayrıca kurulu değildir; ``sys.executable`` paketin kendisidir. Paket bu
#: bayrakla çağrılınca sunucuyu açmaz, verilen kodu kendi içindeki Python'la çalıştırır (``paket/arboris.py``).
KUM_BAYRAGI = "--dal-kum-havuzu"


def _python() -> list[str]:
    """Kum havuzu sürecini başlatacak komut (sonuna çalıştırılacak kod eklenir)."""
    if getattr(sys, "frozen", False):
        return [sys.executable, KUM_BAYRAGI]
    return [sys.executable, "-I", "-c"]


@dataclass(frozen=True, slots=True)
class Gozlem:
    cikti: str
    deger: str | None  # f() tanımlıysa döndürdüğü değer, JSON biçiminde (dilden bağımsız)
    hata: str | None  # hata türünün adı (SyntaxError, TypeError, …) ya da süre aşımı

    @property
    def iz(self) -> tuple[str, str | None, str | None]:
        return (self.cikti, self.deger, self.hata)


_SILINECEK: set[str] = set()  # silinememiş (ya da işi süren) klasörler: kapanışta bir kez daha denenir
_CALISAN: set[subprocess.Popen[str]] = set()
_KAPANIYOR = threading.Event()


@atexit.register
def _kapanis() -> None:
    """Arboris arka planda bir şey denerken kapatılırsa (ör. ilk açılıştaki hazırlık) geride süreç kalmasın."""
    _KAPANIYOR.set()
    for p in list(_CALISAN):
        with contextlib.suppress(OSError, subprocess.TimeoutExpired):
            p.kill()
            p.wait(2)
    _kalanlari_sil()


def _kalanlari_sil() -> None:
    for k in list(_SILINECEK):
        _sil(k)


def _sil(klasor: str) -> None:
    for bekle in (0.0, 0.05, 0.2):
        time.sleep(bekle)
        shutil.rmtree(klasor, ignore_errors=True)
        if not os.path.exists(klasor):
            _SILINECEK.discard(klasor)
            break


@contextlib.contextmanager
def _gecici_klasor() -> Iterator[str]:
    """Boş geçici klasör. Windows, süreci bitmiş bir klasörü bilgisayar yoğunken kısa süre bırakmayabilir; bu,
    bulunmuş bir cevabı düşürmemeli. ``tempfile.TemporaryDirectory`` o durumda sonsuz özyinelemeye giriyordu."""
    klasor = tempfile.mkdtemp(prefix="dal-kum-")
    _SILINECEK.add(klasor)
    try:
        yield klasor
    finally:
        _sil(klasor)


@functools.lru_cache(maxsize=1)
def _bellek_isi() -> tuple[Any, int]:
    """Windows'ta bellek sınırı bir "iş nesnesi" ile konur: içine alınan her süreç en çok ``BELLEK`` ayırabilir,
    fazlası ``MemoryError`` olur. Nesne Arboris açık kaldıkça durur."""
    import ctypes
    from ctypes import wintypes

    class Temel(ctypes.Structure):
        _fields_ = [("surec_suresi", ctypes.c_int64), ("is_suresi", ctypes.c_int64), ("bayraklar", wintypes.DWORD),
                    ("en_az", ctypes.c_size_t), ("en_cok", ctypes.c_size_t), ("surec_sayisi", wintypes.DWORD),
                    ("cekirdek", ctypes.c_size_t), ("oncelik", wintypes.DWORD), ("siralama", wintypes.DWORD)]

    class Sinir(ctypes.Structure):
        _fields_ = [("temel", Temel), ("okuma_yazma", ctypes.c_uint64 * 6), ("surec_bellegi", ctypes.c_size_t),
                    ("is_bellegi", ctypes.c_size_t), ("tepe1", ctypes.c_size_t), ("tepe2", ctypes.c_size_t)]

    k = ctypes.WinDLL("kernel32", use_last_error=True)  # type: ignore[attr-defined, unused-ignore]
    k.CreateJobObjectW.restype = wintypes.HANDLE
    k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    is_ = k.CreateJobObjectW(None, None)
    s = Sinir()
    s.temel.bayraklar, s.surec_bellegi = 0x100, BELLEK  # JOB_OBJECT_LIMIT_PROCESS_MEMORY
    if not is_ or not k.SetInformationJobObject(is_, 9, ctypes.byref(s), ctypes.sizeof(s)):
        raise OSError("bellek sınırı kurulamadı")
    return k, is_


def _bellek_sinirla(p: subprocess.Popen[str]) -> None:
    """Koşucu kodu daha almadan çağrılır; sınır konamazsa kod çalıştırılmaz."""
    if sys.platform != "win32":
        return
    k, is_ = _bellek_isi()
    if not k.AssignProcessToJobObject(is_, int(p._handle)):  # type: ignore[attr-defined, unused-ignore]
        raise OSError("bellek sınırı konamadı")


def _surec(kodlar: list[str], sure: float, klasor: str) -> str:
    """Koşucuyu çalıştırır, çıktısını döner; süre aşılırsa süreci durdurup ``TimeoutExpired`` verir."""
    if _KAPANIYOR.is_set():
        raise RuntimeError("Arboris kapanıyor")
    with subprocess.Popen([*_python(), _KOSUCU], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, cwd=klasor,
                          env={"PATH": os.environ.get("PATH", "")}) as p:
        _CALISAN.add(p)
        try:
            _bellek_sinirla(p)
            return p.communicate(json.dumps(kodlar), timeout=sure)[0]
        except BaseException:
            p.kill()
            raise
        finally:
            _CALISAN.discard(p)


def calistir_toplu(kodlar: list[str], sure: float = SURE) -> list[Gozlem]:
    """Birçok kod parçası tek süreçte, her biri kendi temiz ortamında. Süre aşılırsa her parça
    tek tek yeniden çalıştırılır; böylece sonsuz döngüye giren parça yalnızca kendini düşürür."""
    if not kodlar:
        return []
    with _gecici_klasor() as klasor:
        try:
            cikti = _surec(kodlar, sure * max(1, len(kodlar) ** 0.5), klasor)
        except subprocess.TimeoutExpired:
            if len(kodlar) == 1:
                return [Gozlem("", None, "SüreAşımı")]
            return [g for k in kodlar for g in calistir_toplu([k], sure)]
    _, _, geri = cikti.rpartition("\n@@DAL@@")
    try:
        ss = json.loads(geri)
    except json.JSONDecodeError:
        return [Gozlem("", None, "KumHavuzuHatası") for _ in kodlar]
    return [Gozlem(s["cikti"], s["deger"], s["hata"]) for s in ss]


def calistir(kod: str, sure: float = SURE) -> Gozlem:
    return calistir_toplu([kod], sure)[0]
