"""Kod derlemini kurar: kaynakları okur, süzer, tekrarları atar, parçalara yazar ve rapor çıkarır.

Kaynaklar:

* ``stdlib``: bu bilgisayardaki Python'un kendi standart kütüphanesi (PSF lisansı). İndirme gerektirmez.
* ``the-stack``: BigCode'un The Stack (dedup) veri setinin Python bölümü. GitHub'daki açık lisanslı
  depolardan 2015–Mart 2022 arasında toplanmış, dosyalar Kasım 2021–Haziran 2022 arasında indirilmiş:
  ChatGPT öncesi. (Copilot o tarihte önizlemedeydi; çok az sayıda yapay zekâ yardımlı dosya olabilir.
  Bunu dosyanın içinden ayırt etmek mümkün değil; raporda açıkça yazılır.)

Her dosyanın kaynağı, deposu, yolu ve lisansı kayıtta tutulur (lisansların atıf koşulu için).
Çıktı: ``parca-NNNNN.jsonl`` (eğitim) ve ``dogrulama.jsonl`` (yaklaşık %0,5; eğitimde kullanılmaz,
yalnızca modelin ezberlemeden genelleyip genellemediğini ölçmek için), ``kod-derlem-rapor.md``.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: kodderlem.suzgec
    Kullananlar: kodderlem.__main__
"""

from __future__ import annotations

import ast
import json
import sysconfig
import time
import warnings
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import IO, Any

from dal.kodderlem.suzgec import degerlendir, parmak_izi

PARCA_BAYT = 200 * 1024 * 1024
KARAKTER_BASINA_JETON = 3.6  # Python kodunda kabaca; gerçek sayı bölücü eğitilince ölçülür


@dataclass
class Dosya:
    metin: str
    kaynak: str
    depo: str
    yol: str
    lisans: str
    agirlik: int = 1  # eğitimde kaç kez görülsün (kullanıcının seçtiği kaliteli projeler için > 1)


#: Lisans dosyasından tanınan lisanslar. İzin verenler derleme girer; diğerleri (GPL ailesi gibi,
#: kodun kullanımına koşul koyanlar) ve lisansı bulunamayanlar varsayılan olarak girmez.
IZIN_VERENLER = {"MIT", "Apache-2.0", "BSD", "PSF-2.0", "ISC", "Unlicense", "Zlib", "CC0"}
_LISANS_IZLERI = [("AGPL", "GNU AFFERO GENERAL PUBLIC"), ("LGPL", "GNU LESSER GENERAL PUBLIC"),
                  ("GPL", "GNU GENERAL PUBLIC"), ("MPL-2.0", "MOZILLA PUBLIC LICENSE"),
                  ("Apache-2.0", "APACHE LICENSE"), ("MIT", "PERMISSION IS HEREBY GRANTED, FREE OF CHARGE"),
                  ("MIT", "MIT LICENSE"), ("BSD", "REDISTRIBUTION AND USE IN SOURCE AND BINARY FORMS"),
                  ("PSF-2.0", "PYTHON SOFTWARE FOUNDATION LICENSE"), ("ISC", "ISC LICENSE"),
                  ("Unlicense", "THIS IS FREE AND UNENCUMBERED SOFTWARE"), ("Zlib", "ZLIB LICENSE"),
                  ("CC0", "CC0 1.0")]
_LISANS_DOSYALARI = ("LICENSE", "LICENSE.txt", "LICENSE.md", "LICENSE.rst", "COPYING", "COPYING.txt", "LICENCE")


def lisans_bul(proje: Path) -> str:
    """Projenin kök klasöründeki lisans dosyasından lisansı tanır; bulamazsa boş metin."""
    for ad in _LISANS_DOSYALARI:
        p = proje / ad
        if p.is_file():
            try:
                metin = p.read_text(encoding="utf-8", errors="ignore")[:6000].upper()
            except OSError:
                continue
            for lisans, iz in _LISANS_IZLERI:
                if iz in metin:
                    return lisans
            return "tanınmayan"
    return ""


def klasor_dosyalari(kok: Path, agirlik: int = 3, kendi_kodum: bool = False,
                     atlanan: Counter[str] | None = None) -> Iterator[Dosya]:
    """Kullanıcının seçtiği projeler. ``kok`` tek bir proje (içinde lisans dosyası var) ya da
    projeleri içeren bir klasör olabilir. ``kendi_kodum``: lisans dosyası olmayan kod kullanıcının
    kendisinindir, girer (lisans: "kendi kodu")."""
    projeler = [kok] if lisans_bul(kok) or not any(p.is_dir() for p in kok.iterdir()) else \
        sorted(p for p in kok.iterdir() if p.is_dir() and not p.name.startswith("."))
    for proje in projeler:
        lisans = lisans_bul(proje)
        if lisans not in IZIN_VERENLER:
            if not lisans and kendi_kodum:
                lisans = "kendi kodu"
            else:
                if atlanan is not None:
                    atlanan[f"{proje.name}: " + (f"lisans {lisans}" if lisans else "lisans dosyası yok")] += 1
                continue
        for p in sorted(proje.rglob("*.py")):
            if any(x in p.parts for x in (".venv", "venv", "site-packages", "node_modules", ".git", "build", "dist")):
                continue
            try:
                metin = p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            yield Dosya(metin, "secilen", proje.name, p.relative_to(proje).as_posix(), lisans, agirlik)


def stdlib_dosyalari(kok: Path | None = None) -> Iterator[Dosya]:
    kok = kok or Path(sysconfig.get_paths()["stdlib"])
    for p in sorted(kok.rglob("*.py")):
        goreli = p.relative_to(kok).as_posix()
        if "site-packages" in goreli or "dist-packages" in goreli:
            continue  # kurulan paketler: lisansları karışık, yeni sürümleri yapay zekâ yardımlı olabilir
        try:
            metin = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        yield Dosya(metin, "stdlib", "python/cpython", goreli, "PSF-2.0")


def stack_dosyalari(ham: Path) -> Iterator[Dosya]:
    import pyarrow.parquet as pq

    sutunlar = ["content", "max_stars_repo_name", "max_stars_repo_path", "max_stars_repo_licenses"]
    for p in sorted(ham.rglob("*.parquet")):
        f = pq.ParquetFile(p)
        for parti in f.iter_batches(batch_size=2_000, columns=sutunlar):
            d = parti.to_pydict()
            for metin, depo, yol, lis in zip(d["content"], d["max_stars_repo_name"], d["max_stars_repo_path"],
                                             d["max_stars_repo_licenses"], strict=True):
                if metin:
                    yield Dosya(metin, "the-stack", depo or "", yol or "", ",".join(lis or []))


def python3_mu(metin: str) -> bool:
    """Python 3 olarak ayrıştırılabiliyor mu? (Python 2 kodu yanlış Python öğretir.)"""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            ast.parse(metin)
        return True
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return False


@dataclass
class Rapor:
    baslangic: float = field(default_factory=time.time)
    okunan: Counter[str] = field(default_factory=Counter)
    giren: Counter[str] = field(default_factory=Counter)
    nedenler: Counter[str] = field(default_factory=Counter)
    karakter: Counter[str] = field(default_factory=Counter)
    lisanslar: Counter[str] = field(default_factory=Counter)
    dogrulama: int = 0
    parca: int = 0
    atlanan_projeler: Counter[str] = field(default_factory=Counter)

    def metin(self) -> str:
        toplam_k = sum(self.karakter.values())
        s = ["# Kod derlemi raporu", "",
             f"Süre: {(time.time() - self.baslangic) / 60:.1f} dakika. Parça sayısı: {self.parca}.", "",
             "| Kaynak | Okunan | Giren | Karakter | Tahmini jeton |", "|---|---|---|---|---|"]
        for k in sorted(self.okunan):
            s.append(f"| {k} | {self.okunan[k]:,} | {self.giren[k]:,} | {self.karakter[k]:,} | "
                     f"~{self.karakter[k] / KARAKTER_BASINA_JETON / 1e6:,.0f} milyon |")
        s += ["", f"Toplam: ~{toplam_k / KARAKTER_BASINA_JETON / 1e9:,.2f} milyar jeton (kabaca; bölücü eğitilince ölçülecek). "
              f"Doğrulama için ayrılan dosya: {self.dogrulama:,}.", "", "## Elenenler", ""]
        s += [f"- {n}: {c:,}" for n, c in self.nedenler.most_common()] or ["- (yok)"]
        if self.atlanan_projeler:
            s += ["", "## Alınmayan seçili projeler", ""]
            s += [f"- {p}" for p in sorted(self.atlanan_projeler)]
        s += ["", "## En sık lisanslar", ""]
        s += [f"- {lis or '(boş)'}: {c:,}" for lis, c in self.lisanslar.most_common(12)]
        s += ["", "## Not", "",
              "The Stack dosyaları Kasım 2021–Haziran 2022 arasında indirildi (ChatGPT öncesi). O dönemde "
              "Copilot önizlemedeydi; çok az sayıda yapay zekâ yardımlı dosya olabilir ve bunu dosyanın "
              "içinden ayırt etmek mümkün değil. Gizli bilgi içeren dosyalar hiç alınmadı; e-posta ve IP "
              "adresleri yer tutucuyla değiştirildi."]
        return "\n".join(s) + "\n"


class _Yazici:
    def __init__(self, cikti: Path) -> None:
        self.cikti = cikti
        cikti.mkdir(parents=True, exist_ok=True)
        for eski in cikti.glob("parca-*.jsonl"):
            eski.unlink()  # derlem her kuruluşta baştan yazılır (yarım kalmış eski parçalar karışmasın)
        self.no = -1
        self.f: IO[str] | None = None
        self.bayt = 0
        self.dogrulama = (cikti / "dogrulama.jsonl").open("w", encoding="utf-8")

    def yaz(self, kayit: dict[str, Any], dogrulama: bool) -> None:
        satir = json.dumps(kayit, ensure_ascii=False) + "\n"
        if dogrulama:
            self.dogrulama.write(satir)
            return
        if self.f is None or self.bayt > PARCA_BAYT:
            if self.f is not None:
                self.f.close()
            self.no += 1
            self.f = (self.cikti / f"parca-{self.no:05d}.jsonl").open("w", encoding="utf-8")
            self.bayt = 0
        self.f.write(satir)
        self.bayt += len(satir.encode("utf-8"))

    def kapat(self) -> int:
        if self.f is not None:
            self.f.close()
        self.dogrulama.close()
        return self.no + 1


def kur(kaynaklar: list[Iterator[Dosya]], cikti: Path, gunluk: Any = print, rapor: Rapor | None = None) -> Rapor:
    r = rapor or Rapor()
    gorulen: set[str] = set()
    y = _Yazici(cikti)
    son = time.time()
    for kaynak in kaynaklar:
        for d in kaynak:
            r.okunan[d.kaynak] += 1
            k = degerlendir(d.metin)
            if not k.gir:
                r.nedenler[k.neden] += 1
                continue
            iz = parmak_izi(d.metin)
            if iz in gorulen:
                r.nedenler["birebir tekrar"] += 1
                continue
            gorulen.add(iz)
            if not python3_mu(d.metin):
                r.nedenler["Python 3 olarak ayrıştırılamıyor (çoğu Python 2)"] += 1
                continue
            dogrulama = int(iz[:4], 16) % 200 == 0
            kayit: dict[str, Any] = {"metin": k.metin, "kaynak": d.kaynak, "depo": d.depo, "yol": d.yol, "lisans": d.lisans}
            if d.agirlik != 1:
                kayit["agirlik"] = d.agirlik
            y.yaz(kayit, dogrulama)
            r.dogrulama += dogrulama
            r.giren[d.kaynak] += 1
            r.karakter[d.kaynak] += len(k.metin)
            r.lisanslar[d.lisans] += 1
            if time.time() - son > 30:
                son = time.time()
                gunluk(f"  {sum(r.okunan.values()):,} dosya okundu, {sum(r.giren.values()):,} girdi, "
                       f"~{sum(r.karakter.values()) / KARAKTER_BASINA_JETON / 1e6:,.0f} milyon jeton")
    r.parca = y.kapat()
    (cikti / "kod-derlem-rapor.md").write_text(r.metin(), encoding="utf-8")
    return r
