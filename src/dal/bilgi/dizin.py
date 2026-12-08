"""Derlemden yerel arama dizini (SQLite FTS5).

    python -m dal.bilgi dizin --derlem D:\\dal\\veri\\derlem

Her maddenin ilk birkaç paragrafı dizine girer (bilgilerin çoğu maddenin girişindedir). Ayrıca
madde adları ayrı bir tabloda tutulur: "Akçakale" sorusu "Akçakale, Ahlat" ve "Akçakale (anlam
ayrımı)" maddelerini de bulur. Aramalar büyük/küçük harf ve Türkçe karakter farkına duyarsızdır
("turkiyenin baskenti" de bulur). Dizin kullanıcının bilgisayarında kalır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: arayuz.sunucu, bilgi.__main__, bilgi.belgeler, bilgi.cevap, bilgi.sinav,
        dil.__main__, dil.ogret
"""

from __future__ import annotations

import gzip
import json
import os
import re
import sqlite3
import time
import unicodedata
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SURUM = 1
PARAGRAF = 3  # maddenin dizine giren ilk paragraf sayısı
VARSAYILAN = Path.home() / ".dal" / "bilgi" / "dizin.sqlite"

_PARANTEZ = re.compile(r"\s*\([^)]*\)\s*$")


def dizin_yolu() -> Path:
    return Path(os.environ.get("DAL_BILGI", VARSAYILAN))


def anahtar(t: str) -> str:
    """Karşılaştırma biçimi: Türkçe küçük harf, aksan ve kesme yok, ı = i, tek boşluk."""
    t = t.replace("İ", "i").replace("I", "ı").lower().replace("ı", "i")
    t = unicodedata.normalize("NFKD", t)
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[’'`´]", " ", t)
    return " ".join(re.sub(r"[^\w\s]", " ", t).split())


def kok(baslik: str) -> str:
    """Madde adının kökü: "Akçakale, Ahlat" → "akcakale"; "Mercury (gezegen)" → "mercury"."""
    return anahtar(_PARANTEZ.sub("", baslik).split(",")[0])


@dataclass(frozen=True, slots=True)
class Madde:
    baslik: str
    giris: str  # ilk paragraf


@dataclass(frozen=True, slots=True)
class Bulgu:
    baslik: str
    metin: str  # paragraf


class Dizin:
    def __init__(self, yol: str | Path) -> None:
        self.yol = Path(yol)
        if not self.yol.exists():
            raise FileNotFoundError(f"bilgi dizini yok: {self.yol}")
        self.db = sqlite3.connect(f"file:{self.yol}?mode=ro", uri=True, check_same_thread=False)

    def bilgi(self) -> dict[str, Any]:
        b: dict[str, Any] = json.loads(self.db.execute("SELECT deger FROM bilgi WHERE ad='kaynak'").fetchone()[0])
        return b

    def maddeler(self, ad: str, en_cok: int = 12) -> list[Madde]:
        """Adı (ya da adının kökü) tam olarak bu olan maddeler; tam ad önce."""
        a = anahtar(ad)
        rows = self.db.execute("SELECT baslik, giris, ad = ? AS tam FROM maddeler WHERE ad = ? OR kok = ? "
                               "ORDER BY tam DESC, length(baslik) LIMIT ?", (a, a, a, en_cok)).fetchall()
        return [Madde(b, g) for b, g, _ in rows]

    def ara(self, terimler: list[str], en_cok: int = 50) -> list[Bulgu]:
        """Bütün terimleri içeren paragraflar. Terim sonuna * konursa ekli biçimleri de kapsar."""
        parcalar = []
        for t in terimler:
            yildiz = t.endswith("*")
            k = anahtar(t.rstrip("*"))
            if not k:
                continue
            parcalar.append(f'"{k}"' + ("*" if yildiz else ""))
        if not parcalar:
            return []
        rows = self.db.execute("SELECT baslik, metin FROM paragraf WHERE paragraf MATCH ? LIMIT ?",
                               (" AND ".join(parcalar), en_cok)).fetchall()
        return [Bulgu(b, m) for b, m in rows]


def _maddeler_oku(derlem: Path) -> Iterator[tuple[str, list[str]]]:
    for parca in sorted(derlem.glob("parca-*.jsonl.gz")):
        with gzip.open(parca, "rt", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                yield r["baslik"], r["paragraflar"]


def kur(derlem: str | Path, cikti: str | Path | None = None, *, paragraf: int = PARAGRAF,
        log: Any = print) -> Path:
    derlem, hedef = Path(derlem), Path(cikti) if cikti else dizin_yolu()
    hedef.parent.mkdir(parents=True, exist_ok=True)
    gecici = hedef.with_suffix(".kuruluyor")
    gecici.unlink(missing_ok=True)
    db = sqlite3.connect(gecici)
    db.executescript("""
        PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;
        CREATE TABLE bilgi(ad TEXT PRIMARY KEY, deger TEXT);
        CREATE TABLE maddeler(ad TEXT, kok TEXT, baslik TEXT, giris TEXT);
        CREATE VIRTUAL TABLE paragraf USING fts5(ara, baslik UNINDEXED, metin UNINDEXED,
                                                 tokenize="unicode61 remove_diacritics 2");
    """)
    t0, n, np_ = time.time(), 0, 0
    mad: list[tuple[str, str, str, str]] = []
    par: list[tuple[str, str, str]] = []
    for baslik, paragraflar in _maddeler_oku(derlem):
        if not paragraflar:
            continue
        n += 1
        mad.append((anahtar(baslik), kok(baslik), baslik, paragraflar[0]))
        for p in paragraflar[:paragraf]:
            par.append((anahtar(f"{baslik} {p}"), baslik, p))
            np_ += 1
        if len(par) >= 50_000:
            db.executemany("INSERT INTO maddeler VALUES (?,?,?,?)", mad)
            db.executemany("INSERT INTO paragraf VALUES (?,?,?)", par)
            mad, par = [], []
            log(f"  {n:,} madde, {np_:,} paragraf [{(time.time() - t0) / 60:.1f} dk]")
    db.executemany("INSERT INTO maddeler VALUES (?,?,?,?)", mad)
    db.executemany("INSERT INTO paragraf VALUES (?,?,?)", par)
    log("  ad dizini ve sıkıştırma…")
    db.executescript("CREATE INDEX i_ad ON maddeler(ad); CREATE INDEX i_kok ON maddeler(kok);"
                     "INSERT INTO paragraf(paragraf) VALUES('optimize');")
    kaynak_dosya = derlem / "kaynak.json"
    kaynak = json.loads(kaynak_dosya.read_text(encoding="utf-8")) if kaynak_dosya.exists() else {}
    db.execute("INSERT INTO bilgi VALUES ('kaynak', ?)", (json.dumps(
        {"surum": SURUM, "derlem": str(derlem), "madde": n, "paragraf": np_, "paragraf_siniri": paragraf,
         "dokum": kaynak.get("dokum"), "lisans": kaynak.get("lisans")}, ensure_ascii=False),))
    db.commit()
    db.close()
    os.replace(gecici, hedef)
    log(f"dizin hazır: {hedef} ({n:,} madde, {np_:,} paragraf, {(time.time() - t0) / 60:.1f} dk)")
    return hedef


def bilgi_hazirla(secenek: str | None = "otomatik") -> tuple[Dizin | None, str]:
    """(dizin ya da None, açılış satırı). ``otomatik``: kuruluysa açar; ``yok``; ya da bir yol."""
    if secenek in (None, "yok"):
        return None, "Bilgi: kapalı (bilgi sorularına “dizin kurulu değil” derim)."
    yol = dizin_yolu() if secenek == "otomatik" else Path(secenek)
    if not yol.exists():
        return None, ("Bilgi: Vikipedi dizini kurulu değil; bilgi sorularını cevaplayamam "
                      "(kurmak için: python -m dal.bilgi dizin --derlem <derlem klasörü>).")
    d = Dizin(yol)
    b = d.bilgi()
    return d, f"Bilgi: bilgi sorularını Vikipedi dizininde arayıp kaynağıyla cevaplarım ({b.get('madde', 0):,} madde; {yol})."
