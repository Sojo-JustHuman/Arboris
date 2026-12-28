"""Yayın kopyasını hazırlar: GitHub'a gidecek dosyalar ayrı bir klasörde kurulur ve denetlenir.

Diskteki projeye dokunmaz. Neden ayrı kopya: henüz doğrulanmamış bölümler yalnız bu bilgisayarda
kalabilsin, yerel geçmiş gitmesin, kimsenin kişisel dosyası yayına karışmasın.

* ``tools/yerel_kalanlar.txt`` içindeki dosyalar kopyaya girmez (dosya yoksa her şey girer).
* Dosyaların içinde ``yalniz-yerel`` açılış ve kapanış işaretleri arasındaki satırlar çıkarılır.
* Kişisel veri, gizli anahtar, bilinmeyen dosya ya da yarım kalan işaret varsa yayın durur.

Kullanım::

    python tools/yayin.py --hedef KLASOR     # kopyayı kur ve denetle
    python tools/yayin.py --kaydet MESAJ     # kopyayı sına, origin/main üstüne tek kayıt yap, kimliğini yaz
"""

from __future__ import annotations

import argparse
import fnmatch
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
LISTE = "tools/yerel_kalanlar.txt"
AC, KAPA = "yalniz-yerel " + ">>>", "<<< " + "yalniz-yerel"
BILINEN = re.compile(
    r"^(src|tests|docs|bench|rust|tools|kisayollar|kartlar|paket|veri/degerlendirme|\.github)/"
    r"|^experiments/(a2_|a3_|sonuclar_)|^([A-Z_0-9]+(\.(en|tr))?\.md|pyproject\.toml|\.gitignore|LICENSE)$")
#: Arboris'in kullanıcı klasörüne (~/.dal) yazdıkları: hiçbiri depoya giremez
KISISEL = re.compile(
    r"(^|/)(\.dal|konusmalar|anlama|belgeler|pencere)/|(^|/)(hafiza[^/]*\.jsonl|kullanici\.json|ayarlar\.json"
    r"|tampon_kurallari\.json|tampon_tarifleri\.json|internet_ogrenilenler\.json)$|\.sqlite(-\w+)?$", re.I)
ANAHTAR = re.compile(
    r"hf_[A-Za-z0-9]{30,}|ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{30,}"
    r"|BEGIN (RSA|OPENSSH|EC) PRIVATE KEY-----\s+[A-Za-z0-9+/=]{40,}")


#: kopyada koşulan testler: arayüz açılıyor mu, yeni kullanıcı temiz başlıyor mu
SINAV = ("tests/test_arayuz.py", "tests/test_arayuz_pencere.py", "tests/test_temiz_baslangic.py")


class YayinHatasi(RuntimeError):
    """Yayın bu hâliyle gönderilmemeli; nedenler iletidedir."""


def liste_oku(kok: Path) -> tuple[list[str], re.Pattern[str] | None]:
    """(dışarıda kalan dosya kalıpları, yayında geçmemesi gereken söz)."""
    yol = kok / LISTE
    if not yol.is_file():
        return [], None
    satirlar = [s.strip() for s in yol.read_text(encoding="utf-8").splitlines()]
    yasak = [s[1:] for s in satirlar if s.startswith("!")]
    return ([s for s in satirlar if s and s[0] not in "#!"],
            re.compile("|".join(yasak)) if yasak else None)


def ayikla(metin: str, ad: str = "") -> str:
    """``yalniz-yerel`` işaretleri arasındaki satırları (işaretlerle birlikte) çıkarır."""
    cikti, icinde = [], False
    for satir in metin.splitlines(keepends=True):
        if AC in satir:
            if icinde:
                raise YayinHatasi(f"{ad}: iç içe yalniz-yerel işareti")
            icinde = True
        elif KAPA in satir:
            if not icinde:
                raise YayinHatasi(f"{ad}: açılmadan kapanan yalniz-yerel işareti")
            icinde = False
        elif not icinde:
            cikti.append(satir)
    if icinde:
        raise YayinHatasi(f"{ad}: kapanmayan yalniz-yerel işareti")
    return "".join(cikti)


def kur(kok: Path, hedef: Path, dosyalar: list[str]) -> list[str]:
    """Yayın kopyasını ``hedef``e yazar; yazılan dosyaların adlarını döndürür."""
    kaliplar, _ = liste_oku(kok)
    giden = [d for d in dosyalar if not any(fnmatch.fnmatchcase(d, k) for k in kaliplar)]
    for d in giden:
        veri = (kok / d).read_bytes()
        if AC.encode() in veri or KAPA.encode() in veri:
            veri = ayikla(veri.decode("utf-8"), d).encode("utf-8")
        yer = hedef / d
        yer.parent.mkdir(parents=True, exist_ok=True)
        yer.write_bytes(veri)
    return giden


def denetle(hedef: Path, yasak: re.Pattern[str] | None) -> list[str]:
    """Kopyadaki sorunlar; boşsa yayınlanabilir."""
    sorun = []
    for yol in sorted(p for p in hedef.rglob("*") if p.is_file()):
        ad = yol.relative_to(hedef).as_posix()
        if "/__pycache__/" in f"/{ad}":
            continue
        if not BILINEN.search(ad):
            sorun.append(f"{ad}: projenin bilinen dosyalarından değil")
        if KISISEL.search(ad):
            sorun.append(f"{ad}: kullanıcı verisi gibi görünüyor")
        if yasak and yasak.search(ad):
            sorun.append(f"{ad}: yalnız bu bilgisayarda kalması gereken bölüm")
        try:
            metin = yol.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            continue
        if ANAHTAR.search(metin):
            sorun.append(f"{ad}: gizli anahtar gibi görünen içerik")
        if yasak:
            for n, satir in enumerate(metin.splitlines(), 1):
                m = yasak.search(satir)
                if m:
                    sorun.append(f"{ad}:{n}: yayında geçmemeli: {m.group()}")
    return sorun


def _git(kok: Path, *a: str, **ortam: str) -> str:
    r = subprocess.run(["git", "-C", str(kok), *a], capture_output=True, text=True, encoding="utf-8",
                       env={**os.environ, **ortam})
    if r.returncode != 0:
        raise YayinHatasi(f"git {a[0]}: {r.stderr.strip()}")
    return r.stdout.strip()


def hazirla(kok: Path, hedef: Path) -> list[str]:
    """Kopyayı kurar, otomatik bağlantı listelerini yeniler, denetler. Sorun varsa ``YayinHatasi``."""
    adlar = _git(kok, "-c", "core.quotePath=false", "ls-files", "-co", "--exclude-standard").splitlines()
    dosyalar = [d for d in adlar if (kok / d).is_file()]
    giden = kur(kok, hedef, dosyalar)
    if (hedef / "src/dal/harita.py").is_file():  # çıkarılan bölümlerin bağlantıları modül başlarında kalmasın
        r = _python(hedef, "-m", "dal.harita")
        if r.returncode != 0:
            raise YayinHatasi("bağlantı haritası yenilenemedi:\n" + r.stdout[-2000:] + r.stderr[-2000:])
    sorun = denetle(hedef, liste_oku(kok)[1])
    if sorun:
        raise YayinHatasi("\n".join(sorun[:40]))
    return giden


def _python(hedef: Path, *a: str) -> subprocess.CompletedProcess[str]:
    ortam = {**os.environ, "PYTHONPATH": str(hedef / "src"), "PYTHONDONTWRITEBYTECODE": "1",
             "PYTHONIOENCODING": "utf-8"}
    return subprocess.run([sys.executable, *a], cwd=hedef, env=ortam, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


KUNYE = {"NAME": "Akif", "EMAIL": "akif@yerel"}


def kaydet(kok: Path, hedef: Path, mesaj: str) -> str:
    """Kopyayı ``origin/main`` üstüne tek kayıt yapar; dalları, çalışma ağacını ve dizini değiştirmez."""
    with tempfile.TemporaryDirectory() as d:
        ortam = {"GIT_INDEX_FILE": str(Path(d) / "index")}
        gdir = _git(kok, "rev-parse", "--absolute-git-dir")
        _git(hedef, f"--git-dir={gdir}", f"--work-tree={hedef}", "add", "-A", "-f", ".", **ortam)
        agac = _git(kok, "write-tree", **ortam)
    try:
        ust = ["-p", _git(kok, "rev-parse", "--verify", "-q", "refs/remotes/origin/main")]
    except YayinHatasi:
        ust = []
    # künye sabittir: bilgisayarın genel Git ayarındaki ad ve e-posta yayına çıkmasın
    kunye = {f"GIT_{kim}_{ne}": v for kim in ("AUTHOR", "COMMITTER") for ne, v in KUNYE.items()}
    return _git(kok, "commit-tree", agac, *ust, "-m", mesaj, **kunye)


def main() -> int:
    p = argparse.ArgumentParser(description="GitHub yayın kopyasını hazırlar (göndermez).")
    p.add_argument("--hedef", default="", help="kopyanın yazılacağı boş klasör")
    p.add_argument("--kaydet", default="", metavar="MESAJ", help="kopyadan yayın kaydı yap ve kimliğini yaz")
    p.add_argument("--testsiz", action="store_true", help="kopyada testleri çalıştırma")
    a = p.parse_args()
    for akis in (sys.stdout, sys.stderr):
        akis.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    if a.hedef and Path(a.hedef).exists() and any(Path(a.hedef).iterdir()):
        print(f"{a.hedef} boş değil; başka bir klasör ver", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory(prefix="arboris-yayin-") as gecici:
        hedef = Path(a.hedef or gecici).resolve()
        hedef.mkdir(parents=True, exist_ok=True)
        try:
            giden = hazirla(KOK, hedef)
            print(f"     Yayın kopyası: {len(giden)} dosya; kişisel veri ve gizli anahtar yok.",
                  file=sys.stderr)
            if a.kaydet:
                kimlik = kaydet(KOK, hedef, a.kaydet)  # testlerden önce
                if not a.testsiz:
                    print("     Kopya açılıp sınanıyor (bir dakikadan kısa)...", file=sys.stderr)
                    r = _python(hedef, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", *SINAV)
                    if r.returncode != 0:
                        raise YayinHatasi("kopyada test düştü:\n" + r.stdout[-3000:])
                    print("     " + r.stdout.strip().splitlines()[-1], file=sys.stderr)
                print(kimlik)
        except YayinHatasi as e:
            print(f"!! Yayın durdu:\n{e}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
