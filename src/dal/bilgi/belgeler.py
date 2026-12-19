"""Belgeler: kullanıcının sürükleyip bıraktığı dosyalardan yerel kütüphane.

Arboris bir belgeyi okur, metnini paragraflara ayırır ve ``~/.dal/belgeler/belgeler.sqlite``
dosyasına yazar (SQLite FTS5, Türkçe karakter farkına duyarsız arama). Bilgi sorularında bu
paragraflarda da arar ve cevabı **belgenin adı ve paragraf numarasıyla** verir.

Bu bir *kütüphane*dir, eğitim değil: belge hiçbir modeli eğitmez, yalnızca kaynak olarak okunur.
Dosya bilgisayardan çıkmaz. Silinen belgenin bütün paragrafları da silinir.

Okunabilen türler: .txt .md .py .csv .json .html .docx (standart kütüphaneyle) ve .pdf
(``pip install pypdf`` kuruluysa).

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: bilgi.dizin, bilgi.ogren
    Kullananlar: arayuz.sunucu
"""

from __future__ import annotations

import hashlib
import html
import io
import json
import re
import sqlite3
import threading
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dal.bilgi.dizin import anahtar

VARSAYILAN = Path.home() / ".dal" / "belgeler" / "belgeler.sqlite"
EN_BUYUK = 30 * 1024 * 1024  # 30 MB
METIN_TURLERI = {".txt", ".md", ".py", ".csv", ".json", ".log", ".ini", ".toml", ".yaml", ".yml", ".rst", ".tex"}
TURLER = METIN_TURLERI | {".html", ".htm", ".docx", ".pdf"}
PARAGRAF_SINIRI = 900  # karakter; uzun paragraflar bölünür


class BelgeHatasi(ValueError):
    """Belge okunamadı; mesaj kullanıcıya olduğu gibi gösterilir."""


@dataclass(frozen=True, slots=True)
class Bulgu:
    belge_id: str
    belge: str  # dosya adı
    paragraf: int  # 1'den başlar
    cumle: str


def _metin_coz(veri: bytes) -> str:
    for kod in ("utf-8-sig", "utf-16", "cp1254", "latin-1"):
        try:
            return veri.decode(kod)
        except UnicodeDecodeError:
            continue
    return veri.decode("utf-8", errors="replace")


def _html_metin(s: str) -> str:
    s = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</(p|div|li|h[1-6]|tr)>", "\n\n", s)
    return html.unescape(re.sub(r"<[^>]+>", " ", s))


def _docx_metin(veri: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(veri)) as z:
            xml = z.read("word/document.xml").decode("utf-8")
    except (zipfile.BadZipFile, KeyError) as e:
        raise BelgeHatasi("Word dosyası açılamadı (bozuk ya da .docx değil).") from e
    xml = re.sub(r"</w:p>", "\n\n", xml)
    xml = re.sub(r"<w:tab/>", "\t", xml)
    return html.unescape(re.sub(r"<[^>]+>", "", xml))


def _pdf_metin(veri: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as e:
        raise BelgeHatasi("PDF okumak için bir kez şu komutu çalıştır: python -m pip install pypdf") from e
    try:
        okuyucu = PdfReader(io.BytesIO(veri))
        sayfalar = [(s.extract_text() or "") for s in okuyucu.pages]
    except Exception as e:  # pypdf'in hata türleri sürüme göre değişir
        raise BelgeHatasi(f"PDF okunamadı: {e}") from e
    metin = "\n\n".join(sayfalar)
    if len(metin.split()) < 20:
        raise BelgeHatasi("Bu PDF'te okunabilir yazı yok; büyük ihtimalle taranmış bir resim. "
                          "Resimden yazı okuma (OCR) henüz yok.")
    return metin


def metin_cikar(ad: str, veri: bytes) -> str:
    uzanti = Path(ad).suffix.lower()
    if uzanti not in TURLER:
        raise BelgeHatasi(f"“{uzanti or ad}” türünü henüz okuyamıyorum. Okuyabildiklerim: "
                          + ", ".join(sorted(TURLER)))
    if uzanti == ".pdf":
        return _pdf_metin(veri)
    if uzanti == ".docx":
        return _docx_metin(veri)
    s = _metin_coz(veri)
    return _html_metin(s) if uzanti in (".html", ".htm") else s


def paragraflar(metin: str) -> list[str]:
    """Boş satırla ayrılmış paragraflar; satır sonu tirelemesi birleştirilir, uzunlar bölünür."""
    metin = re.sub(r"(\w)-\n(\w)", r"\1\2", metin.replace("\r\n", "\n").replace("\r", "\n"))
    out: list[str] = []
    for p in re.split(r"\n\s*\n", metin):
        p = re.sub(r"\s+", " ", p).strip()
        if len(p) < 3:
            continue
        while len(p) > PARAGRAF_SINIRI:
            kes = p.rfind(". ", 0, PARAGRAF_SINIRI)
            kes = kes + 1 if kes > PARAGRAF_SINIRI // 3 else PARAGRAF_SINIRI
            out.append(p[:kes].strip())
            p = p[kes:].strip()
        if p:
            out.append(p)
    return out


def _cumleler(p: str) -> list[str]:
    return [c.strip() for c in re.split(r"(?<=[.!?…])\s+(?=[A-ZÇĞİÖŞÜ0-9“\"'(])", p) if c.strip()]


KAYNAK_TURLERI = ("acik", "yasal", "bilinmiyor")
#: Öğrenme yöntemi değişince artar; eski sürümle öğrenilmiş belgeler açılışta yeniden öğrenilir.
OGRENME_SURUMU = 2


class Belgeler:
    def __init__(self, yol: str | Path | None = None) -> None:
        self.yol = Path(yol) if yol is not None else VARSAYILAN
        self.yol.parent.mkdir(parents=True, exist_ok=True)
        self.kilit = threading.Lock()
        self.db = sqlite3.connect(self.yol, check_same_thread=False)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS belge(id TEXT PRIMARY KEY, ad TEXT, tur TEXT, boyut INTEGER,
                                             paragraf INTEGER, sozcuk INTEGER, eklendi REAL);
            CREATE VIRTUAL TABLE IF NOT EXISTS parca USING fts5(ara, belge UNINDEXED, sira UNINDEXED,
                                                                 metin UNINDEXED,
                                                                 tokenize="unicode61 remove_diacritics 2");
            CREATE TABLE IF NOT EXISTS ogrenilen(id TEXT, belge TEXT, tur TEXT, durum TEXT, metin TEXT,
                                                 sira INTEGER, veri TEXT, PRIMARY KEY(id, belge));
            -- kullanıcının düzeltmeleri: belge yeniden öğrenilse de (ogrenilen tablosu baştan dolar) kalır.
            -- yeni NULL ise "bunu öğrenme" (silindi); değilse düzeltilmiş hâli (JSON: tur, metin, durum, veri)
            CREATE TABLE IF NOT EXISTS duzeltme(id TEXT PRIMARY KEY, yeni TEXT, eski_metin TEXT, tarih REAL);
        """)
        sutunlar = {r[1] for r in self.db.execute("PRAGMA table_info(belge)")}
        if "kaynak_turu" not in sutunlar:  # eski kütüphaneler
            self.db.execute("ALTER TABLE belge ADD COLUMN kaynak_turu TEXT DEFAULT 'bilinmiyor'")
        if "ogrenildi" not in sutunlar:
            self.db.execute("ALTER TABLE belge ADD COLUMN ogrenildi INTEGER DEFAULT 0")
        self.db.commit()

    def ekle(self, ad: str, veri: bytes, kaynak_turu: str = "bilinmiyor") -> dict[str, Any]:
        """``kaynak_turu``: ``acik`` (açık lisanslı / telifi düşmüş), ``yasal`` (telifli ama yasal kopya),
        ``bilinmiyor``. Belgeden çıkarılan bilgilerin paylaşılıp paylaşılamayacağını bu belirler."""
        kaynak_turu = kaynak_turu if kaynak_turu in KAYNAK_TURLERI else "bilinmiyor"
        ad = Path(ad).name[:200] or "adsiz"
        if len(veri) > EN_BUYUK:
            raise BelgeHatasi(f"Dosya çok büyük ({len(veri) // 1_048_576} MB); en çok {EN_BUYUK // 1_048_576} MB.")
        bid = "belge-" + hashlib.sha256(veri).hexdigest()[:16]
        with self.kilit:
            var = self.db.execute("SELECT ad, paragraf FROM belge WHERE id=?", (bid,)).fetchone()
            if var:
                if kaynak_turu != "bilinmiyor":
                    self.db.execute("UPDATE belge SET kaynak_turu=? WHERE id=?", (kaynak_turu, bid))
                    self.db.commit()
                return {"id": bid, "ad": var[0], "paragraf": var[1], "yeni": False}
        parcalar = paragraflar(metin_cikar(ad, veri))
        if not parcalar:
            raise BelgeHatasi("Belgede okunabilir metin bulamadım.")
        sozcuk = sum(len(p.split()) for p in parcalar)
        with self.kilit:
            self.db.execute("INSERT INTO belge (id, ad, tur, boyut, paragraf, sozcuk, eklendi, kaynak_turu, ogrenildi) "
                            "VALUES (?,?,?,?,?,?,?,?,0)",
                            (bid, ad, Path(ad).suffix.lower(), len(veri), len(parcalar), sozcuk, time.time(), kaynak_turu))
            self.db.executemany("INSERT INTO parca VALUES (?,?,?,?)",
                                [(anahtar(p), bid, i, p) for i, p in enumerate(parcalar, 1)])
            self.db.commit()
        return {"id": bid, "ad": ad, "paragraf": len(parcalar), "sozcuk": sozcuk, "yeni": True}

    def liste(self) -> list[dict[str, Any]]:
        with self.kilit:
            rows = self.db.execute("SELECT id, ad, tur, boyut, paragraf, sozcuk, eklendi, kaynak_turu, ogrenildi "
                                   "FROM belge ORDER BY eklendi DESC").fetchall()
        return [dict(zip(("id", "ad", "tur", "boyut", "paragraf", "sozcuk", "eklendi", "kaynak_turu", "ogrenildi"),
                         r, strict=True)) for r in rows]

    def sil(self, bid: str) -> bool:
        with self.kilit:
            n = self.db.execute("DELETE FROM belge WHERE id=?", (bid,)).rowcount
            self.db.execute("DELETE FROM parca WHERE belge=?", (bid,))
            self.db.execute("DELETE FROM ogrenilen WHERE belge=?", (bid,))
            self.db.commit()
        return n > 0

    # ---- belgeden öğrenme (dal.bilgi.ogren)
    def ogren(self, bid: str) -> dict[str, int]:
        """Belgeden formül ve sabit çıkarır, kitabın örnekleriyle sınar, kaydeder. Özet döner."""
        from dal.bilgi.ogren import cikar, ozet

        with self.kilit:
            rows = self.db.execute("SELECT sira, metin FROM parca WHERE belge=? ORDER BY sira", (bid,)).fetchall()
        bulunan = cikar((int(s), m) for s, m in rows)
        with self.kilit:
            self.db.execute("DELETE FROM ogrenilen WHERE belge=?", (bid,))
            self.db.executemany("INSERT OR REPLACE INTO ogrenilen VALUES (?,?,?,?,?,?,?)",
                                [(o.kimlik, bid, o.tur, o.durum, o.metin, o.sira, json.dumps(o.veri, ensure_ascii=False))
                                 for o in bulunan])
            self.db.execute("UPDATE belge SET ogrenildi=? WHERE id=?", (OGRENME_SURUMU, bid))
            self.db.commit()
        return ozet(bulunan)

    def ogrenilmemisler(self) -> list[str]:
        with self.kilit:
            return [r[0] for r in self.db.execute("SELECT id FROM belge WHERE ogrenildi<?", (OGRENME_SURUMU,))]

    def ogrenilenler(self) -> list[dict[str, Any]]:
        """Bütün belgelerden öğrenilenler; ``paylasilir``: belge açık ya da yasal kaynaklıysa ve bilgi
        doğrulanmışsa (sabitler kaynakta yazdığı gibi) True. Kitabın cümleleri hiçbir zaman paylaşılmaz."""
        with self.kilit:
            rows = self.db.execute(
                "SELECT o.id, o.belge, b.ad, b.kaynak_turu, o.tur, o.durum, o.metin, o.sira, o.veri "
                "FROM ogrenilen o JOIN belge b ON b.id = o.belge ORDER BY b.ad, o.sira").fetchall()
            duz = {r[0]: r[1:] for r in self.db.execute("SELECT id, yeni, eski_metin FROM duzeltme")}
        out = []
        for oid, belge, ad, kt, tur, durum, metin, sira, veri in rows:
            d: dict[str, Any] = {"id": oid, "belge": belge, "belge_ad": ad, "kaynak_turu": kt, "tur": tur,
                                 "durum": durum, "metin": metin, "sira": sira, "veri": json.loads(veri)}
            if oid in duz:
                yeni, _ = duz[oid]
                if yeni is None:
                    continue  # kullanıcı sildi: yeniden öğrenmede de geri gelmez
                y = json.loads(yeni)
                d.update(tur=y["tur"], durum=y["durum"], metin=y["metin"], veri=y["veri"], duzeltildi=True,
                         kitaptan=metin)
            # kullanıcının düzeltmesi paylaşılmaz: kitaptan değil, kullanıcıdan gelir
            d["paylasilir"] = kt in ("acik", "yasal") and d["durum"] in ("dogrulandi", "kaynakta") \
                and not d.get("duzeltildi")
            out.append(d)
        return out

    def ogrenilen_sil(self, oid: str) -> bool:
        """Silinen bilgi kayıtlıdır: belge yeniden öğrenilince geri gelmez."""
        with self.kilit:
            var = self.db.execute("SELECT metin FROM ogrenilen WHERE id=?", (oid,)).fetchone()
            if var is None:
                return False
            self.db.execute("INSERT OR REPLACE INTO duzeltme VALUES (?,?,?,?)", (oid, None, var[0], time.time()))
            self.db.commit()
        return True

    def duzenle(self, oid: str, tur: str, metin: str) -> dict[str, Any]:
        """Kullanıcının düzeltmesi: formülü ya da sabiti yeniden yazar (ya da türünü değiştirir). Düzeltilen hâl
        kitabın aynı yerindeki örneklerle yeniden sınanır. Dönüş: ``tamam``, ``durum``, ``metin`` ya da ``hata``."""
        from dal.bilgi.ogren import DuzeltmeHatasi, elle_ogren

        if tur not in ("formul", "sabit"):
            return {"tamam": False, "hata": "tür formül ya da sabit olmalı"}
        with self.kilit:
            var = self.db.execute("SELECT belge, sira, metin FROM ogrenilen WHERE id=?", (oid,)).fetchone()
            if var is None:
                return {"tamam": False, "hata": "bu dalı bulamadım (belge silinmiş olabilir)"}
            belge, sira, eski = var
            rows = self.db.execute("SELECT sira, metin FROM parca WHERE belge=? ORDER BY sira", (belge,)).fetchall()
        try:
            o = elle_ogren([(int(s_), m) for s_, m in rows], int(sira), tur, metin)
        except DuzeltmeHatasi as e:
            return {"tamam": False, "hata": str(e)}
        yeni = json.dumps({"tur": o.tur, "metin": o.metin, "durum": o.durum, "veri": o.veri}, ensure_ascii=False)
        with self.kilit:
            self.db.execute("INSERT OR REPLACE INTO duzeltme VALUES (?,?,?,?)", (oid, yeni, eski, time.time()))
            self.db.commit()
        return {"tamam": True, "tur": o.tur, "durum": o.durum, "metin": o.metin, "kitaptan": eski,
                "ornek": o.veri.get("ornek")}

    def duzeltme_geri_al(self, oid: str) -> bool:
        """Düzeltmeyi kaldırır: dal kitaptan okunduğu hâline döner."""
        with self.kilit:
            n = self.db.execute("DELETE FROM duzeltme WHERE id=?", (oid,)).rowcount
            self.db.commit()
        return n > 0

    def ara(self, konu: str, en_cok: int = 5) -> list[Bulgu]:
        """Konuyu içeren cümleler (önce konunun geçtiği cümle, yoksa paragrafın ilk cümlesi)."""
        terimler = [anahtar(t) for t in re.findall(r"\w+", konu) if len(t) > 1]
        terimler = [t for t in terimler if t]
        if not terimler:
            return []
        sorgu = " AND ".join(f'"{t}"*' for t in terimler)
        with self.kilit:
            rows = self.db.execute(
                "SELECT p.belge, b.ad, p.sira, p.metin FROM parca p JOIN belge b ON b.id = p.belge "
                "WHERE parca MATCH ? ORDER BY rank LIMIT ?", (sorgu, en_cok * 3)).fetchall()
        out: list[Bulgu] = []
        for belge_id, ad, sira, metin in rows:
            cumleler = _cumleler(metin) or [metin]
            uyan = next((c for c in cumleler if all(t in anahtar(c) for t in terimler)), cumleler[0])
            out.append(Bulgu(belge_id, ad, int(sira), uyan))
            if len(out) >= en_cok:
                break
        return out

    def close(self) -> None:
        self.db.close()
