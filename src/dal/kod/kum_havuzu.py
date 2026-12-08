"""Kum havuzu: denenen kodun çalıştığı kapalı alan.

Kod ayrı bir Python sürecinde, yalıtılmış kipte (``-I``: kullanıcı ve ortam ayarları okunmaz),
geçici ve boş bir klasörde, süre sınırıyla çalışır. Linux'ta bellek ve işlemci sınırı da konur.
Ağ ve dosya erişimini işletim sistemi düzeyinde tam kapatmak bu katmanın işi değildir: Dal'ın
denediği kod yalnızca katalogdaki eylemlerden kurulur ve katalogda ağ ya da dosya eylemi yoktur.

Gözlem: çıktı (stdout), döndürülen değer (``repr``), hata türü. Dal dünyayı yalnızca bunlarla görür.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: internet.pybelge, kod.acikla, kod.atlas, kod.cozucu, kod.k0, kod.kesif,
        kodmodel.sinav
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass

SURE = 5.0  # saniye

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


def calistir_toplu(kodlar: list[str], sure: float = SURE) -> list[Gozlem]:
    """Birçok kod parçası tek süreçte, her biri kendi temiz ortamında. Süre aşılırsa her parça
    tek tek yeniden çalıştırılır; böylece sonsuz döngüye giren parça yalnızca kendini düşürür."""
    if not kodlar:
        return []
    with tempfile.TemporaryDirectory(prefix="dal-kum-") as klasor:
        try:
            r = subprocess.run([*_python(), _KOSUCU], input=json.dumps(kodlar), capture_output=True,
                               text=True, timeout=sure * max(1, len(kodlar) ** 0.5), cwd=klasor,
                               env={"PATH": os.environ.get("PATH", "")})
        except subprocess.TimeoutExpired:
            if len(kodlar) == 1:
                return [Gozlem("", None, "SüreAşımı")]
            return [g for k in kodlar for g in calistir_toplu([k], sure)]
    _, _, geri = r.stdout.rpartition("\n@@DAL@@")
    try:
        ss = json.loads(geri)
    except json.JSONDecodeError:
        return [Gozlem("", None, "KumHavuzuHatası") for _ in kodlar]
    return [Gozlem(s["cikti"], s["deger"], s["hata"]) for s in ss]


def calistir(kod: str, sure: float = SURE) -> Gozlem:
    return calistir_toplu([kod], sure)[0]
