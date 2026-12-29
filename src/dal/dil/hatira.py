"""Konuşma hafızası, bütün konuşmalar: "kedimin adı ne" → "bunu bana 12.12.2026 tarihinde söylemiştin: …".

Konuşmaların tamamı zaten ``~/.dal/konusmalar`` klasöründe durur. Bu modül onların yanında bir **dizin** tutar
(SQLite FTS5, ``dizin.sqlite``): her sözcüğün hangi mesajda geçtiği. Kitabın arkasındaki dizin gibi; konuşma sayısı
artınca da okunacak yer birkaç mesajdır.

* Önemli sözcük seçilmez, **hepsi** dizine girer: hangisinin ileride aranacağı önceden bilinemez.
* Asıl kayıt konuşma dosyasıdır. Dizin bozulur ya da silinirse dosyalardan yeniden kurulur.
* Bulunan şey **doğru** diye değil, "şu tarihte şöyle yazmıştın" diye, alıntıyla gösterilir. Aynı konuda sonra başka
  bir şey yazıldıysa en yenisi önce gelir, eskisi de gösterilir.
* Aynı sözcüklerle arar: "kedim" diye yazılanı "evcil hayvanım" diye sorunca bulamaz ve bunu söyler.
* Silinen konuşma dizinden de silinir.
* Cümlenin **ne dediğini** ``dal.dil.anlam`` çıkarır; çıkarabildiyse önce o söylenir, alıntı altında dayanak olarak kalır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.anlam, dil.durum, dil.metin
    Kullananlar: arayuz.sunucu, dil.anlam, dil.sohbet
"""

from __future__ import annotations

import json
import re
import sqlite3
import threading
import time
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dal.dil.metin import fold, tr_lower

SURUM = 1
_SEMA = """
CREATE TABLE IF NOT EXISTS konusma(id TEXT PRIMARY KEY, baslik TEXT, guncel REAL, internet INTEGER, ozet TEXT,
                                   mesaj INTEGER, damga TEXT);
CREATE INDEX IF NOT EXISTS konusma_guncel ON konusma(guncel);
CREATE TABLE IF NOT EXISTS tur(no INTEGER PRIMARY KEY, konusma TEXT, zaman REAL, kim TEXT, soru INTEGER, metin TEXT);
CREATE INDEX IF NOT EXISTS tur_konusma ON tur(konusma);
CREATE VIRTUAL TABLE IF NOT EXISTS ara USING fts5(soz, detail=none, prefix='4', tokenize='unicode61');
"""
OZET = 300  # yan listede konuşma başına tutulan metin
EN_COK_ADAY = 2000  # sözcükleri taşıyan en yeni kaç mesaja bakılır
YAKIN = 2  # aranan sözcüklerin arasına en çok kaç başka sözcük girebilir ki "aynı şeyden söz ediyor" sayılsın

# ---------------------------------------------------------------------------------------- sözcükler
_DOLGU = frozenset("""ne neler nedir neydi nelerdi kim kimdi kac kacti nerede neredeydi nere hangi hangisi hangisiydi nasil
 nasildi niye neden zaman zamandi mi mu miydi muydi miydim muydum ben bana beni benim sen sana seni senin bu bunu su sunu o
 onu ve ile bir de da en cok icin hakkinda ilgili konusunda konusu daha once gecen gun hani acaba peki soyle soyler
 soylemistim soyledim demistim dedim anlatmistim anlattim yazmistim yazdim demistin soylemistin konusmustuk konustuk
 hatirliyor musun misin hatirla hatirlat hatirladin sey seyi var mi yok olan diye
 what whats who whos where when which how why is are was were did do does my me i you your the a an of about to in on
 it that this tell told said say remember have has had ever before""".split())  # noqa: SIM905
#: aranan şeyin kendisi olmayan sözcükler ("kedimin ADI ne"): varsa tercih edilir, yoksa sonuç elenmez
_ZAYIF = frozenset("""adi ad ismi isim sayi sayisi tarihi tarih yeri gunu rengi renk numarasi numara name number date place
 day color colour""".split())  # noqa: SIM905
#: tek başına bir şeyi göstermeyenler: "en sevdiğim RENK" sorulunca en sevdiğin yemek gösterilmez
_NITELEYEN = frozenset("sevdigim begendigim favori favorim favorite favourite favorit new old yeni eski".split())  # noqa: SIM905
_IYELIK = re.compile(r"^(\w{2,}?)(?:[iu]?m)(?:[iu]n|[iu]|[ea]|[dt][ea]n?)?$")
_FIIL = re.compile(r"(?:yor|[aeiu]r|m[iu]s|ac[ae]g|ec[ae]g|s[ae]|(?<=[fstkchp])t[iu]|d[iu]|m[ae]l[iu])(?:[iu])?m$")
_FIIL_DEGIL = frozenset("kedim adim yurdum kadim esim evim".split())  # noqa: SIM905
_SORU = re.compile(r"\b(ne|neler|nedir|neydi|kim|kimdi|kac|kacti|nerede|neredeydi|nereye|nereden|hangi\w*|nasil|neden|niye|"
                   r"m[iu](?:y?d[iu])?(?:s[iu]n|y[iu]m|m)?)\b|^(what|who|where|when|which|how|why|do|does|did|is|are|can)\b")
_SORU_SONU = re.compile(r"\b(ne|neydi|nedir|kim|kimdi|kac|kacti|nerede|neredeydi|hangisi|hangisiydi|ne zaman|ne zamandi|neler|nelerdi)$")


_IYELIK_DEGIL = frozenset("""toplam islem program egitim resim isim bolum donem problem sistem uretim cozum islem olum adam tamam
 selam hanim yarim kavram tanim kisim zaman bilim iletisim uygulama yazilim degisim gelisim deneyim""".split())  # noqa: SIM905


def sozcukler(metin: str) -> list[str]:
    return re.findall(r"\w+", fold(tr_lower(metin)))


def soru_mu(metin: str) -> bool:
    return metin.rstrip().endswith("?") or bool(_SORU.search(" ".join(sozcukler(metin))))


def kokler(s: str) -> list[str]:
    """Sözcüğün aranacak başlangıçları: ekler atılır, ünsüz yumuşaması iki biçimiyle aranır (rengim ↔ renk)."""
    if s.isdigit() or len(s) <= 3:
        return [s]
    m = _IYELIK.match(s)
    k = s[: max(4, len(s) - 3)]
    if m and len(m.group(1)) >= 3:  # "köpeğimin" → köpeğ, "kedimin" → kedi
        k = s[: max(4, len(m.group(1)))] if len(s) > 4 else s
    cift = {"g": "k", "k": "g", "b": "p", "p": "b", "d": "t", "t": "d"}.get(k[-1])
    return [k, k[:-1] + cift] if cift and len(k) >= 4 else [k]


def iyelik_koku(s: str) -> list[str]:
    """"kedimin" → "kedim": kullanıcının *kendi* kedisinden söz eden yazımlar. İyelik değilse ``kokler``."""
    m = re.match(r"^(\w{2,}?[iu]?m)(?:[iu]n|[iu]|[ea]|[dt][ea]n?)?$", s) if iyelik_mi(s) else None
    return [m.group(1)] if m else kokler(s)


def yakinlik(metin: str, sozler: list[list[str]], obek: str) -> int:
    """Mesaj, sorulan şeyden mi söz ediyor? 0: sorudaki söz öbeği aynen geçiyor ("en sevdiğim renk"). 1: sözcükler aynı
    sırada ve yan yana sayılır. 2: yan yana ama sırası başka. 3: dağınık."""
    if obek and f" {obek} " in f" {' '.join(sozcukler(metin))} ":
        return 0
    son: dict[int, int] = {}
    en_iyi = 3
    for i, w in enumerate(sozcukler(metin)):
        for j, ks in enumerate(sozler):
            if any(w == k or (len(k) > 3 and w.startswith(k)) for k in ks):
                son[j] = i
                if len(son) == len(sozler):
                    yer = [son[j] for j in range(len(sozler))]
                    if max(yer) - min(yer) + 1 - len(sozler) <= YAKIN:
                        en_iyi = min(en_iyi, 1 if yer == sorted(yer) else 2)
    return en_iyi


def iyelik_mi(s: str) -> bool:
    """"kedim", "arabamın", "sevdiğim": birinci tekil iyelik; "yoruldum", "gidiyorum" gibi çekimli fiiller değil."""
    return s in _FIIL_DEGIL or (len(s) >= 4 and s not in _IYELIK_DEGIL and bool(_IYELIK.match(s)) and not _FIIL.search(s) and s not in _DOLGU)


def bildirim_mi(metin: str) -> bool:
    """Kullanıcı kendisiyle ilgili bir şey mi anlatıyor ("en sevdiğim renk yeşil")? Soru ya da tek söz değilse."""
    s = sozcukler(metin)
    if len(s) < 3 or len(s) > 40 or soru_mu(metin):
        return False
    from dal.dil.anlam import benim_mi

    return any(benim_mi(x) for x in s[:-1]) or (s[0] == "my" or " my " in " ".join(s))


# ------------------------------------------------------------------------------------------- soru kalıpları
_KONU = [re.compile(k) for k in (
    r"^(?:sana |daha once |gecen gun |ben )*(.+?) (?:hakkinda|ile ilgili|konusunda) (?:sana |daha once )*(?:ne|neler) "
    r"(?:demistim|soylemistim|anlatmistim|yazmistim|dedim|soyledim|anlattim|yazdim|sormustum|sordum|konusmustuk|konustuk|"
    r"demistin|soylemistin|dedin|soyledin|yazmistin)$",
    r"^(?:daha once |gecen gun |ben )*sana (?:daha once )?(.+?) (?:soylemistim|soyledim|anlatmistim|anlattim|demistim|yazmistim|"
    r"(?:soylemis|anlatmis|demis|yazmis) miydim|(?:soyledim|anlattim|yazdim) mi)$",
    r"^(.+?) hatirliyor musun$",
    r"^(?:eski |gecmis |butun |tum )?(?:konusmalar\w*|sohbetler\w*)(?:da|de|in icinde)? (.+?) (?:ara|bul|gecti mi|geciyor mu)$",
    r"^(?:eski |gecmis |butun |tum )?(?:konusmalar\w*|sohbetler\w*)(?:da|de) ara (.+)$",
    r"^what did (?:i|we|you) (?:say|tell you|write|talk) about (.+)$",
    r"^did i (?:ever )?(?:tell you|mention|say) (?:about )?(.+)$",
    r"^do you remember (.+)$",
    r"^search (?:my |our |all )?(?:chats|conversations) for (.+)$",
)]


def konu(metin: str) -> str | None:
    """Açıkça geçmişi soran cümlenin konusu ("kedim hakkında ne demiştim" → "kedim")."""
    f = " ".join(sozcukler(metin))
    for k in _KONU:
        m = k.match(f)
        if m:
            return m.group(1)
    return None


def kendine_dair_mi(metin: str) -> bool:
    """"en sevdiğim renk ne", "arabamın plakası kaç", "what is my cat's name": kullanıcının kendi söylediğini soruyor."""
    s = sozcukler(metin)
    f = " ".join(s)
    if re.match(r"^(what|who|where|when|which)( \w+)? (?:is|s|are|was|were|did)?\b", f) and "my" in s:
        return True
    m = _SORU_SONU.search(f)
    return m is not None and any(iyelik_mi(x) for x in f[: m.start()].split())


@dataclass(frozen=True, slots=True)
class Bulunan:
    konusma: str
    zaman: float
    kim: str  # "ben" (kullanıcı) | "o" (Arboris)
    metin: str


@dataclass(frozen=True, slots=True)
class Hatirlanan:
    """Geçmişi soran cümlenin cevabı. ``anlamlar``: cümlelerden çıkarılanlar (boşsa yalnızca alıntı verilmiştir)."""

    metin: str
    anlamlar: tuple[str, ...] = ()
    kanit: str = ""


class Hatiralar:
    """Bütün konuşmaların dizini. ``yol`` None ise yalnızca bellekte (geçici oturum)."""

    def __init__(self, yol: Path | None = None) -> None:
        self.yol = yol
        self.kilit = threading.RLock()
        self.hazir = True  # dosyalarla eşitleme sürerken False
        try:
            self._ac()
        except sqlite3.DatabaseError:  # bozuk dizin: dosyalardan yeniden kurulacak
            self._yeniden()

    def _ac(self) -> None:
        self.db = sqlite3.connect(self.yol if self.yol is not None else ":memory:", check_same_thread=False)
        self.db.execute("PRAGMA secure_delete=ON")  # silinen konuşmanın metni dosyada kalmasın
        if self.yol is not None:
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("PRAGMA synchronous=NORMAL")  # dizin kaybolursa dosyalardan kurulur
        if self.db.execute("PRAGMA user_version").fetchone()[0] not in (0, SURUM):
            raise sqlite3.DatabaseError("eski dizin")
        self.db.executescript(_SEMA)
        self.db.execute(f"PRAGMA user_version={SURUM}")
        try:  # SQLite 3.42+: silinen sözcükler dizinin eski bölümlerinde de kalmaz
            self.db.execute("INSERT INTO ara(ara, rank) VALUES('secure-delete', 1)")
            self.db.commit()
            self._kesin_siler = True
        except sqlite3.OperationalError:
            self._kesin_siler = False
        self.db.execute("SELECT count(*) FROM konusma").fetchone()

    def _yeniden(self) -> None:
        self.kapat()
        if self.yol is not None:
            for ek in ("", "-wal", "-shm"):
                self.yol.with_name(self.yol.name + ek).unlink(missing_ok=True)
        self._ac()

    def kapat(self) -> None:
        with self.kilit:
            if getattr(self, "db", None) is not None:
                self.db.close()

    # ------------------------------------------------------------------------------------ yazma
    def ekle(self, k: dict[str, Any], damga: str = "") -> None:
        """Konuşmanın dizinde olmayan mesajlarını ekler (konuşma uzadıkça baştan yazılmaz). Dizin hatası konuşmayı bozmaz."""
        with self.kilit:
            try:
                self._ekle(k, damga)
            except sqlite3.Error:
                try:
                    self.db.rollback()
                    if self.yol is not None:
                        self._yeniden()
                        self.esitle(self.yol.parent)
                except (sqlite3.Error, OSError):
                    pass

    def _ekle(self, k: dict[str, Any], damga: str, yaz: bool = True) -> None:
        kid, mesajlar = str(k["id"]), k.get("mesajlar", [])
        satir = self.db.execute("SELECT mesaj, ozet FROM konusma WHERE id=?", (kid,)).fetchone()
        n, ozet = satir or (0, "")
        if n > len(mesajlar):  # dosya kısalmış: baştan
            self._sil(kid)
            n, ozet = 0, ""
        zaman = float(k.get("olusturma") or k.get("guncel") or 0)
        for m in mesajlar[n:]:
            metin, kim = str(m.get("metin", "")), str(m.get("rol", ""))
            zaman = float(m.get("zaman") or zaman)
            if len(ozet) < OZET:
                ozet = (ozet + " " + metin)[:OZET].strip()
            if m.get("hafiza") or not metin.strip():
                continue  # hafızadan verilmiş cevap: kendi alıntısını yeniden bulmasın
            no = self.db.execute("INSERT INTO tur(konusma, zaman, kim, soru, metin) VALUES(?,?,?,?,?)",
                                 (kid, zaman, kim, int(soru_mu(metin)), metin)).lastrowid
            self.db.execute("INSERT INTO ara(rowid, soz) VALUES(?,?)", (no, " ".join(sozcukler(metin))))
        self.db.execute("INSERT OR REPLACE INTO konusma VALUES(?,?,?,?,?,?,?)",
                        (kid, str(k.get("baslik", "")), float(k.get("guncel") or 0), int(bool(k.get("internet"))), ozet,
                         len(mesajlar), damga))
        if yaz:
            self.db.commit()

    def _sil(self, kid: str) -> None:
        nolar = [(n,) for (n,) in self.db.execute("SELECT no FROM tur WHERE konusma=?", (kid,))]
        self.db.executemany("DELETE FROM ara WHERE rowid=?", nolar)
        self.db.execute("DELETE FROM tur WHERE konusma=?", (kid,))
        self.db.execute("DELETE FROM konusma WHERE id=?", (kid,))

    def sil(self, kid: str) -> None:
        with self.kilit:
            self._sil(kid)
            self.db.commit()
            # silinmiş sözcükler dizinin eski bölümlerinde ve günlükte de kalmasın
            if not self._kesin_siler:
                self.db.execute("INSERT INTO ara(ara) VALUES('optimize')")
                self.db.commit()
            if self.yol is not None:
                self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    def esitle(self, klasor: Path) -> int:
        """Dizini konuşma dosyalarıyla eşitler: yeni ve değişenleri ekler, dosyası olmayanları çıkarır. Okunamayan dosyanın
        dizindeki metni kalır. Eklenen konuşma sayısını döndürür."""
        self.hazir = False
        n = 0
        try:
            with self.kilit:
                eski = dict(self.db.execute("SELECT id, damga FROM konusma").fetchall())
            var = set()
            for p in sorted(klasor.glob("*.json")):  # ad zamanla başlar: eskiden yeniye
                var.add(p.stem)
                try:
                    damga = dosya_damgasi(p)
                    if eski.get(p.stem) == damga:
                        continue
                    k = json.loads(p.read_text(encoding="utf-8"))
                    if not isinstance(k, dict) or k.get("id") != p.stem:
                        continue
                except (OSError, ValueError):
                    continue
                n += 1
                with self.kilit:
                    self._ekle(k, damga, yaz=n % 200 == 0)  # her dosyada ayrı yazmak ilk kurulumu çok yavaşlatır
            with self.kilit:
                self.db.commit()
            for kid in set(eski) - var:
                if not (klasor / f"{kid}.json").exists():
                    self.sil(kid)
        finally:
            self.hazir = True
        return n

    # ------------------------------------------------------------------------------------ arama
    def liste(self, ara: str = "", en_cok: int = 300) -> list[dict[str, Any]]:
        """Yan listedeki konuşmalar, en yenisi önce; ``ara`` verilirse yalnızca sözcükleri geçenler."""
        with self.kilit:
            if ara.strip():
                kosul = " ".join(f'"{s}"*' for s in sozcukler(ara))
                if not kosul:
                    return []
                satirlar = self.db.execute(
                    "SELECT id, baslik, guncel, internet, ozet FROM konusma WHERE id IN (SELECT konusma FROM tur WHERE no IN "
                    "(SELECT rowid FROM ara WHERE ara MATCH ? ORDER BY rowid DESC LIMIT 5000)) "
                    "ORDER BY guncel DESC LIMIT ?", (kosul, en_cok)).fetchall()
            else:
                satirlar = self.db.execute("SELECT id, baslik, guncel, internet, ozet FROM konusma "
                                           "ORDER BY guncel DESC LIMIT ?", (en_cok,)).fetchall()
        return [{"id": i, "baslik": b, "guncel": g, "internet": bool(n), "ozet": o} for i, b, g, n, o in satirlar]

    def sayi(self) -> int:
        with self.kilit:
            return int(self.db.execute("SELECT count(*) FROM konusma").fetchone()[0])

    def bul(self, soru: str, yalniz_bildirim: bool = True) -> list[Bulunan]:
        """Sorudaki bütün asıl sözcüklerin **aynı mesajda** geçtiği mesajlar. Önce sorulan sözü aynen ya da
        yan yana taşıyanlar ("en sevdiğim renk …"), onların içinde en yenisi; dağınık geçenler yalnızca öyle olan yoksa. ``yalniz_bildirim``:
        yalnızca kullanıcının anlattıkları (soruları ve Arboris'in cevapları değil)."""
        hepsi = [s for s in dict.fromkeys(sozcukler(soru)) if s not in _DOLGU]
        asil = [s for s in hepsi if s not in _ZAYIF] or hepsi
        if not asil or (len(asil) == 1 and len(asil[0]) < 3):
            return []

        def ifade(sozler: Iterable[list[str]]) -> str:
            return " AND ".join("(" + " OR ".join(f'"{k}"*' if len(k) > 3 else f'"{k}"' for k in ks) + ")" for ks in sozler)

        ham = " ".join(sozcukler(soru))
        soru_sonu = _SORU_SONU.search(ham)
        obek = ham[: soru_sonu.start()].strip() if soru_sonu else ""
        if len(obek.split()) < 2:  # tek söz: öbek değil
            obek = ""
        suz = " AND t.kim='ben' AND t.soru=0" if yalniz_bildirim else ""
        sorgu = ("SELECT t.konusma, t.zaman, t.kim, t.metin FROM ara JOIN tur t ON t.no = ara.rowid "
                 f"WHERE ara MATCH ?{suz} ORDER BY ara.rowid DESC LIMIT {EN_COK_ADAY}")
        with self.kilit:
            yeter = len(hepsi) > len(asil) and not _NITELEYEN.issuperset(asil)
            daginik: list[Bulunan] = []
            for sozler in ([hepsi, asil] if yeter else [hepsi]):
                for kok in (iyelik_koku, kokler):  # önce "kedim", sonra "kedi"
                    aranan = [kok(s) for s in sozler]
                    bulunan = [Bulunan(*s) for s in self.db.execute(sorgu, (ifade(aranan),))]
                    puan = {id(b): yakinlik(b.metin, aranan, obek) for b in bulunan}
                    for sinir in (1, 2):
                        yakin = [b for b in bulunan if puan[id(b)] <= sinir]
                        if yakin:
                            return sorted(yakin, key=lambda b: (puan[id(b)], -b.zaman))
                    daginik = daginik or bulunan
        return sorted(daginik, key=lambda b: -b.zaman)

    # ------------------------------------------------------------------------------------ cevap
    def yanit(self, metin: str, en: bool = False, kendiliginden: bool = True) -> Hatirlanan | None:
        """Önce cümlelerden çıkarılan anlam, altında alıntı ve tarih; anlam çıkarılamıyorsa yalnızca alıntı."""
        a = self._durumca(metin, en, kendiliginden) or self._anlamca(metin, en, kendiliginden)
        if a is not None:
            return a
        c = self.cevapla(metin, en, kendiliginden)
        return Hatirlanan(c) if c is not None else None

    def _durumca(self, metin: str, en: bool, kendiliginden: bool) -> Hatirlanan | None:
        """Zamanla değişen durum (nerede yaşıyorum, nerede çalışıyorum): onu değiştiren olaylarla birlikte, en yenisi önce."""
        from dal.dil import durum

        acik_soru = konu(metin)  # "what did I say about …": yalnız ne yazıldığı soruluyor
        if acik_soru is None and not (kendiliginden and soru_mu(metin)):
            return None
        d = durum.sorusu(metin, acik_soru or "")
        if d is None:
            return None
        sorgu = " OR ".join(f'"{k}"*' for k in durum.KOKLER[d])
        with self.kilit:
            satirlar = [Bulunan(*s) for s in self.db.execute(
                "SELECT t.konusma, t.zaman, t.kim, t.metin FROM ara JOIN tur t ON t.no = ara.rowid WHERE ara MATCH ? AND "
                f"t.kim='ben' AND t.soru=0 ORDER BY t.zaman DESC, t.no DESC LIMIT {EN_COK_ADAY}", (sorgu,))]
        olaylar = [(b, o) for b in reversed(satirlar) for o in durum.oku(b.metin, d)]
        hal, suphe = durum.simdiki((b.zaman, o) for b, o in olaylar)
        if hal is None and (suphe is None or acik_soru is None):
            return None  # başka yoldan aranır
        ilgili = [(b, o) for b, o in olaylar if o.tur != "ayril" or (suphe is not None and o is suphe[1])]
        kanit = anlat([Bulunan(b.konusma, b.zaman, b.kim, o.cumle) for b, o in reversed(ilgili)], metin, en)
        if acik_soru is not None or hal is None:
            return Hatirlanan(kanit)
        if suphe is not None:
            ne = {"yasama": ("where you live", "yaşadığın yer"), "calisma": ("where you work", "çalıştığın yer")}[d]
            bas = (f"I'm not sure {ne[0]} now: what you wrote later may have changed it." if en else
                   f"Şu an {ne[1]} neresi, emin değilim: sonradan yazdığın bunu değiştirmiş olabilir.")
            return Hatirlanan(f"{bas}\n\n{kanit}")
        z, o = hal
        if not o.metin:
            return Hatirlanan(kanit)
        bas = f"From what you wrote, {o.metin}." if en else f"Yazdığına göre {o.metin}."
        onceki = next(((b.zaman, x) for b, x in reversed(olaylar) if x.tur in ("hal", "basla") and x is not o and
                       b.zaman <= z and fold(x.metin) != fold(o.metin)), None)
        if onceki is not None and onceki[1].metin:
            bas += (f" (Earlier, on {_tarih(onceki[0], en)}, it was “{onceki[1].metin}”.)" if en else
                    f" (Daha önce, {_tarih(onceki[0])} tarihinde “{onceki[1].cumle}” demiştin.)")
        return Hatirlanan(f"{bas}\n\n{kanit}", (o.metin,), kanit)

    def _kararlar(self, aralik: tuple[float, float] | None, desen: tuple[str, ...]) -> list[Bulunan]:
        a, b = aralik or (0.0, float("inf"))
        kosul = " OR ".join("metin LIKE ?" for _ in desen)
        with self.kilit:
            return [Bulunan(*s) for s in self.db.execute(
                "SELECT konusma, zaman, kim, metin FROM tur WHERE kim='ben' AND soru=0 AND zaman >= ? AND zaman < ? "
                f"AND ({kosul}) ORDER BY zaman DESC LIMIT {EN_COK_ADAY}", (a, b, *desen))]

    def _anlamca(self, metin: str, en: bool, kendiliginden: bool) -> Hatirlanan | None:
        from dal.dil import anlam

        q = anlam.soru_oku(metin)
        if q is None or (q.tur in ("ozellik", "fiil") and not kendiliginden):
            return None
        if q.tur == "karar":
            return self._karar_yaniti(q, en)
        soru = " ".join([*q.obek, q.fiil])
        bulunan = self.bul(soru)
        kayitlar = [(b.zaman, b.metin) for b in bulunan]
        liste = anlam.cikar(q, kayitlar)
        if not liste:
            return None
        if q.tur == "konu":
            return _maddeler(liste, f"What you wrote about {anlam._you(' '.join(q.obek))}:" if en else
                             "Yazdıklarından çıkardıklarım:", en)
        ilk = liste[0]
        if q.tur == "fiil" and q.soz in ("ne", "neyi", "neleri", "what") and len(liste) > 1:
            return _maddeler(liste, "From what you wrote:" if en else "Yazdıklarına göre:", en)
        if q.tur == "ozellik" and anlam.eskimis_mi(ilk, kayitlar):
            return None
        if anlam.gunune_bagli_mi(ilk.metin):  # "toplantın yarın": hangi güne göre yarın?
            bas = (f"From what you wrote on {_tarih(ilk.zaman, en)}, {ilk.metin}." if en else
                   f"{_tarih(ilk.zaman)} tarihinde yazdığına göre {ilk.metin}.")
        else:
            bas = f"From what you wrote, {ilk.metin}." if en else f"Yazdığına göre {ilk.metin}."
        if len(liste) > 1:
            onceki = liste[1]
            eski = onceki.deger or onceki.metin
            bas += (f" (Earlier, on {_tarih(onceki.zaman, en)}, it was “{eski}”.)" if en else
                    f" (Daha önce, {_tarih(onceki.zaman)} tarihinde “{eski}” demiştin.)")
        # dayanak olan mesaj önce gelsin
        bulunan = sorted(bulunan, key=lambda b: ilk.cumle not in b.metin)
        kanit = anlat(bulunan, soru, en)
        return Hatirlanan(f"{bas}\n\n{kanit}", tuple(a.metin for a in liste[:1]), kanit)

    def _karar_yaniti(self, q: Any, en: bool) -> Hatirlanan:
        from dal.dil import anlam

        kayitlar = [(b.zaman, b.metin) for b in self._kararlar(q.aralik, ("%karar%", "%decided%"))]
        liste = anlam.cikar(q, kayitlar)
        if liste:
            return _maddeler(liste, "Decisions you wrote down:" if en else "Karar olarak yazdıkların:", en)
        ne = f" ({q.aralik_adi})" if q.aralik_adi else ""
        yok = (f"I couldn't find a decision in our conversations{ne}. I look for sentences like “we decided …”." if en else
               f"Konuşmalarımızda karar diye yazdığın bir şey bulamadım{ne}. “… karar verdik” ya da “… karar verdim” diye "
               "biten cümlelere bakıyorum.")
        if not en:
            oneri = [(b.zaman, b.metin) for b in self._kararlar(q.aralik, ("%alım%", "%elim%", "%alim%"))]
            liste = anlam.cikar(anlam.Soru("oneri", q.obek), oneri)
            if liste:
                return _maddeler(liste, f"{yok}\nAma şunları önermişsin:", en)
        return Hatirlanan(yok)

    def cevapla(self, metin: str, en: bool = False, kendiliginden: bool = True) -> str | None:
        """Geçmişi soran cümlenin cevabı (alıntı ve tarihle). Kullanıcının kendisine dair sorusunda kayıt yoksa ``None``
        döner (başka yoldan anlaşılabilir); geçmiş açıkça sorulduysa bulunamadığı söylenir."""
        k = konu(metin)
        if k is None and not (kendiliginden and kendine_dair_mi(metin)):
            return None
        bulunan = self.bul(k or metin)
        if not bulunan and k is not None:
            bulunan = self.bul(k, yalniz_bildirim=False)
        if not bulunan:
            if k is None:
                return None
            if en:
                return (f"I couldn't find “{k}” in our conversations. I search for the same words; if you used different "
                        "words, try those." + ("" if self.hazir else " (I am still reading old conversations.)"))
            return (f"Konuşmalarımızda “{k}” bulamadım. Aynı sözcüklerle arıyorum; başka sözcüklerle yazdıysan onlarla sor."
                    + ("" if self.hazir else " (Eski konuşmaları hâlâ okuyorum; biraz sonra yeniden sor.)"))
        return anlat(bulunan, k or metin, en)


def dosya_damgasi(p: Path) -> str:
    s = p.stat()
    return f"{s.st_mtime_ns}-{s.st_size}"


def _tarih(zaman: float, en: bool = False) -> str:
    return time.strftime("%d.%m.%Y", time.localtime(zaman)) if zaman else ("unknown date" if en else "tarihi bilinmiyor")


def _maddeler(liste: list[Any], baslik: str, en: bool) -> Hatirlanan:
    """Birkaç anlam: her biri kendi tarihi ve alıntısıyla (çevrilecek bir şey yoksa yalnızca alıntı)."""
    from dal.dil.anlam import EN_COK_MADDE, buyut, gunune_bagli_mi

    secilen = liste[:EN_COK_MADDE]
    kanit = "\n".join(f"• {_tarih(a.zaman, en)}: “{_alinti(a.cumle, a.metin, 160)}”" for a in secilen)
    kalan = len(liste) - len(secilen)
    satirlar = [baslik, *(f"• {_tarih(a.zaman, en)}: “{_alinti(a.cumle, a.metin, 160)}”"
                          if fold(a.metin).strip("“”") == fold(a.cumle).strip(" .,") else
                          f"• {buyut(a.metin)}. ({_tarih(a.zaman, en)}: “{_alinti(a.cumle, a.metin, 160)}”)" for a in secilen)]
    if kalan:
        satirlar.append(f"…and {kalan} more." if en else f"…ve {kalan} tane daha.")
    # tarihine bağlı bir söz varsa tarihli liste olarak kalır; akıcı paragrafta tarih kaybolurdu
    akici = not any(gunune_bagli_mi(a.metin) for a in secilen)
    return Hatirlanan("\n".join(satirlar), tuple(a.metin for a in secilen) if akici else (), kanit)


def _alinti(metin: str, soru: str, n: int = 240) -> str:
    """Uzun mesajdan, aranan sözcüklerin en çok geçtiği cümle."""
    metin = " ".join(metin.split())
    if len(metin) <= n:
        return metin
    aranan = [k for s in sozcukler(soru) if s not in _DOLGU for k in kokler(s)]
    parcalar = [c for c in re.split(r"(?<=[.!?…])\s+", metin) if c]
    en_iyi = max(parcalar, key=lambda c: sum(any(w.startswith(k) for k in aranan) for w in sozcukler(c)))
    if len(en_iyi) <= n:
        return en_iyi
    yer = next((m.start() for m in re.finditer(r"\w+", en_iyi)
                if any(fold(tr_lower(m.group())).startswith(k) for k in aranan)), 0)
    bas = max(0, yer - n // 3)
    return ("…" if bas else "") + en_iyi[bas: bas + n].strip() + ("…" if bas + n < len(en_iyi) else "")


def anlat(bulunan: list[Bulunan], soru: str, en: bool = False) -> str:
    """İlk kayıt, altında farklı olan ötekiler (en çok 3); hepsi tarihiyle, hangisinin geçerli olduğuna karar vermeden."""
    farkli: dict[str, Bulunan] = {}
    for b in bulunan:
        farkli.setdefault(" ".join(sozcukler(_alinti(b.metin, soru))), b)
    secilen = list(farkli.values())

    def tarih(b: Bulunan) -> str:
        return _tarih(b.zaman, en)

    b = secilen[0]
    a = _alinti(b.metin, soru)
    if en:
        bas = f"On {tarih(b)} {'you wrote' if b.kim == 'ben' else 'I answered'}: “{a}”"
    else:
        bas = (f"Bunu bana {tarih(b)} tarihinde yazmıştın: “{a}”" if b.kim == "ben" else
               f"Bunu {tarih(b)} tarihinde ben yazmışım: “{a}”")
    if len(secilen) == 1:
        return bas
    satirlar = [bas, "", "Also mentioned:" if en else "Geçtiği başka yerler:"]
    satirlar += [f"• {tarih(x)}{'' if x.kim == 'ben' else ' (me)' if en else ' (ben)'}: “{_alinti(x.metin, soru, 140)}”"
                 for x in secilen[1:4]]
    if len(secilen) > 4:
        n = f"{len(secilen) - 4}{'+' if len(bulunan) >= EN_COK_ADAY else ''}"
        satirlar.append(f"…and {n} more." if en else f"…ve {n} yerde daha.")
    return "\n".join(satirlar)
