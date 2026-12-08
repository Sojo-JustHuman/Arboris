"""Derlem hattı: Vikipedi dökümünden temiz, tekrarsız, kaynağı kayıtlı Türkçe metin.

    python -m dal.derlem hazirla D:\\dal\\veri\\ham\\trwiki-latest-pages-articles.xml.bz2 --cikti D:\\dal\\veri\\derlem

Adımlar:

1. **Bütünlük** (isteğe bağlı): ``--sha1`` ile verilen özet dosyanınkiyle karşılaştırılır.
2. **Akışla okuma**: ``.bz2`` açılmadan, sayfa sayfa okunur; bellekte hiçbir zaman tüm döküm durmaz.
   Yalnızca makaleler (ad alanı 0), yönlendirmeler hariç.
3. **Temizlik**: ``viki.temizle``; işlemci çekirdekleri arasında paylaştırılır.
4. **Tekrar ayıklama**: aynı paragraf (küçük harf, boşluk normalleştirilmiş) ikinci kez yazılmaz.
5. **Yazma**: ``parca-00000.jsonl.gz`` … her satır bir makale: ``{"id", "baslik", "paragraflar"}``.
6. **Kaynak kaydı**: ``kaynak.json`` (döküm, tarih, site bilgisi, lisans, hat sürümü, sayılar).
7. **Rapor**: ``rapor.md`` — sayılar, kalite ölçüleri ve rastgele örnek paragraflar. Bu dosya
   derlemin kendisi değildir; temizliğin doğru çalışıp çalışmadığını görmek için paylaşılır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: derlem.tartisma, derlem.viki
    Kullananlar: derlem.__main__, derlem.tartisma
"""

from __future__ import annotations

import bz2
import gzip
import hashlib
import itertools
import json
import multiprocessing as mp
import os
import random
import re
import sys
import time
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dal.derlem.viki import iyi_paragraf, temizle

HAT_SURUMU = 3  # 2: görünmez karakterler atılır; 3: düz metin dipnotlar, oaicite artıkları, LaTeX paragrafları
LISANS = "CC BY-SA 4.0 (Vikipedi metinleri; ayrıca GFDL)"
LISANS_URL = "https://creativecommons.org/licenses/by-sa/4.0/"
PARCA_MAKALE = 20_000  # parça başına makale


# ------------------------------------------------------------------ okuma
def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def sayfalar(yol: str | Path, sec: Callable[[str, str], bool] | None = None) -> Iterator[tuple[str, str, str]]:
    """(kimlik, başlık, wikitext) — yönlendirme olmayan sayfalar. ``sec(ad_alanı, başlık)`` verilmezse
    yalnızca ad alanı 0 (makaleler)."""
    opener = bz2.open if str(yol).endswith(".bz2") else open
    with opener(yol, "rb") as f:
        ctx = ET.iterparse(f, events=("start", "end"))
        root = None
        title = pid = ns = text = ""
        redirect = False
        in_rev = False
        for ev, el in ctx:
            tag = _local(el.tag)
            if ev == "start":
                if root is None:
                    root = el
                if tag == "page":
                    title = pid = ns = text = ""
                    redirect = False
                elif tag == "revision":
                    in_rev = True
                continue
            if tag == "title":
                title = el.text or ""
            elif tag == "ns":
                ns = el.text or ""
            elif tag == "id" and not in_rev and not pid:
                pid = el.text or ""
            elif tag == "redirect":
                redirect = True
            elif tag == "text":
                text = el.text or ""
            elif tag == "revision":
                in_rev = False
            elif tag == "page":
                secildi = sec(ns, title) if sec is not None else ns == "0"
                if secildi and not redirect and text and not text.lstrip().lower().startswith(
                        ("#yönlendir", "#redirect")):
                    yield pid, title, text
                el.clear()
                if root is not None:
                    root.clear()  # işlenen sayfalar bellekte birikmesin


def site_bilgisi(yol: str | Path) -> dict[str, str]:
    """Dökümün başındaki <siteinfo>: site adı, veritabanı, üreteç, temel adres."""
    opener = bz2.open if str(yol).endswith(".bz2") else open
    info: dict[str, str] = {}
    with opener(yol, "rb") as f:
        for _ev, el in ET.iterparse(f, events=("end",)):
            tag = _local(el.tag)
            if tag in ("sitename", "dbname", "base", "generator"):
                info[tag] = el.text or ""
            if tag == "siteinfo":
                break
    return info


# ------------------------------------------------------------------ temizlik (işçi süreçler)
def _isle(batch: list[tuple[str, str, str]]) -> list[tuple[str, str, list[str], int]]:
    out = []
    for pid, title, text in batch:
        paras = temizle(text)
        good = [p for p in paras if iyi_paragraf(p)]
        out.append((pid, title, good, len(paras) - len(good)))
    return out


def _gruplar(it: Iterator[tuple[str, str, str]], n: int) -> Iterator[list[tuple[str, str, str]]]:
    batch: list[tuple[str, str, str]] = []
    for x in it:
        batch.append(x)
        if len(batch) >= n:
            yield batch
            batch = []
    if batch:
        yield batch


def _norm(p: str) -> int:
    key = re.sub(r"\s+", " ", p.lower()).strip()
    return int.from_bytes(hashlib.blake2b(key.encode("utf-8"), digest_size=8).digest(), "little")


# ------------------------------------------------------------------ sayımlar
@dataclass
class Sayim:
    makale: int = 0
    bos_makale: int = 0
    paragraf: int = 0
    atilan_paragraf: int = 0
    tekrar_paragraf: int = 0
    sozcuk: int = 0
    karakter: int = 0
    sozcukler: Counter[str] = field(default_factory=Counter)
    harfler: Counter[str] = field(default_factory=Counter)
    ornekler: list[tuple[str, str]] = field(default_factory=list)
    uzunluklar: list[int] = field(default_factory=list)


def hazirla(dokum: str | Path, cikti: str | Path, *, sha1: str | None = None, isci: int | None = None,
            en_cok: int | None = None, tohum: int = 0, sessiz: bool = False) -> Sayim:
    dokum, cikti = Path(dokum), Path(cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    for eski in cikti.glob("parca-*.jsonl.gz"):  # önceki çalıştırmanın parçaları karışmasın
        eski.unlink()
    t0 = time.time()

    def log(msg: str) -> None:
        if not sessiz:
            print(msg, flush=True)

    hesaplanan = None
    if sha1:
        log("bütünlük denetleniyor (sha1)…")
        h = hashlib.sha1()
        with dokum.open("rb") as f:
            for chunk in iter(lambda: f.read(1 << 22), b""):
                h.update(chunk)
        hesaplanan = h.hexdigest()
        beklenen = _sha1_oku(sha1, dokum.name)
        if beklenen and beklenen != hesaplanan:
            raise SystemExit(f"Döküm bozuk ya da eksik inmiş: sha1 {hesaplanan} ≠ beklenen {beklenen}")
        log(f"  sha1 tamam: {hesaplanan}")

    info = site_bilgisi(dokum)
    log(f"kaynak: {info.get('sitename', '?')} ({info.get('dbname', '?')}), {info.get('generator', '')}")
    rng = random.Random(tohum)
    s = Sayim()
    seen: set[int] = set()
    parca = 0
    yazilan = 0
    out = None

    def yeni_parca() -> Any:
        nonlocal parca
        # Parça döngü boyunca açık kalır ve sırayla kapatılır; bu yüzden "with" kullanılmaz.
        f = gzip.open(cikti / f"parca-{parca:05d}.jsonl.gz", "wt", encoding="utf-8")  # noqa: SIM115
        parca += 1
        return f

    workers = isci if isci is not None else max(1, (os.cpu_count() or 2) - 1)
    pages = sayfalar(dokum)
    if en_cok:
        pages = itertools.islice(pages, en_cok)  # sınırda dur: dökümün geri kalanını okuma
    groups = _gruplar(pages, 200)
    pool = mp.Pool(workers) if workers > 1 else None
    results = pool.imap(_isle, groups, chunksize=1) if pool else map(_isle, groups)
    try:
        for batch in results:
            for pid, title, paras, dropped in batch:
                s.makale += 1
                s.atilan_paragraf += dropped
                kept = []
                for p in paras:
                    k = _norm(p)
                    if k in seen:
                        s.tekrar_paragraf += 1
                        continue
                    seen.add(k)
                    kept.append(p)
                if not kept:
                    s.bos_makale += 1
                    continue
                if out is None or yazilan >= PARCA_MAKALE:
                    if out is not None:
                        out.close()
                    out = yeni_parca()
                    yazilan = 0
                out.write(json.dumps({"id": pid, "baslik": title, "paragraflar": kept}, ensure_ascii=False) + "\n")
                yazilan += 1
                for p in kept:
                    words = p.split()
                    s.paragraf += 1
                    s.sozcuk += len(words)
                    s.karakter += len(p)
                    if len(s.uzunluklar) < 200_000:
                        s.uzunluklar.append(len(words))
                    if s.paragraf <= 5000 or s.paragraf % 50 == 0:  # sayım için örneklem
                        s.sozcukler.update(w.strip(".,;:!?()\"'«»").lower() for w in words)
                        s.harfler.update(p)
                    # rezervuar örneklemesi: rastgele 12 paragraf
                    if len(s.ornekler) < 12:
                        s.ornekler.append((title, p))
                    elif rng.random() < 12 / s.paragraf:
                        s.ornekler[rng.randrange(12)] = (title, p)
            if not sessiz and s.makale % 20_000 < 200:
                log(f"  {_tr(s.makale)} makale, {_tr(s.sozcuk)} sözcük [{(time.time() - t0) / 60:.1f} dk]")
    finally:
        if pool:
            pool.close()
            pool.join()
        if out is not None:
            out.close()

    meta = {
        "kaynak_dosya": dokum.name, "kaynak_sha1": hesaplanan, "site": info, "lisans": LISANS,
        "lisans_url": LISANS_URL,
        "not": "Metinler Vikipedi katkıcılarınındır; lisans gereği atıf ve aynı lisansla paylaşım gerekir.",
        "hat_surumu": HAT_SURUMU, "olusturma": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "sure_dk": round((time.time() - t0) / 60, 1),
        "sayilar": {"makale": s.makale, "bos_makale": s.bos_makale, "paragraf": s.paragraf,
                    "atilan_paragraf": s.atilan_paragraf, "tekrar_paragraf": s.tekrar_paragraf,
                    "sozcuk": s.sozcuk, "karakter": s.karakter, "parca": parca},
    }
    (cikti / "kaynak.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    (cikti / "rapor.md").write_text(rapor(s, meta), encoding="utf-8")
    log(f"bitti: {_tr(s.makale)} makale, {_tr(s.paragraf)} paragraf, {_tr(s.sozcuk)} sözcük → {cikti}")
    log(f"rapor: {cikti / 'rapor.md'}")
    return s


def _sha1_oku(sha1: str, name: str) -> str | None:
    """``--sha1`` ya bir özet değeri ya da Wikimedia'nın ``sha1sums-…txt`` dosyası olabilir."""
    if re.fullmatch(r"[0-9a-f]{40}", sha1):
        return sha1
    p = Path(sha1)
    if p.exists():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            parts = line.split()
            if len(parts) == 2 and (parts[1] == name or parts[1].endswith(name.replace("latest", ""))):
                return parts[0]
            if len(parts) == 2 and name.endswith("pages-articles.xml.bz2") and \
                    parts[1].endswith("pages-articles.xml.bz2"):
                return parts[0]
    return None


# ------------------------------------------------------------------ rapor
def _tr(n: float) -> str:
    return f"{n:,.0f}".replace(",", ".")


def rapor(s: Sayim, meta: dict[str, Any]) -> str:
    L = s.uzunluklar or [0]
    L_sorted = sorted(L)
    med = L_sorted[len(L_sorted) // 2]
    turkish = sum(s.harfler[c] for c in "çğıöşüÇĞİÖŞÜ")
    letters = sum(v for c, v in s.harfler.items() if c.isalpha()) or 1
    odd = [(c, v) for c, v in s.harfler.most_common() if not (c.isalnum() or c in " .,;:!?()'\"-–—/%«»’“”")][:20]
    lines = [
        "# Derlem raporu",
        "",
        "Bu rapor derlemin kendisi değildir; temizliğin doğru çalışıp çalışmadığını görmek içindir.",
        "",
        f"- kaynak: `{meta['kaynak_dosya']}` ({meta['site'].get('dbname', '?')}, {meta['site'].get('generator', '')})",
        f"- hat sürümü {meta['hat_surumu']}, süre {meta['sure_dk']} dk",
        f"- makale: {_tr(s.makale)} (temizlikten sonra boş kalan: {_tr(s.bos_makale)})",
        f"- paragraf: {_tr(s.paragraf)} (atılan: {_tr(s.atilan_paragraf)}, tekrar: {_tr(s.tekrar_paragraf)})",
        f"- sözcük: {_tr(s.sozcuk)}, karakter: {_tr(s.karakter)}",
        f"- paragraf başına sözcük: ortanca {med}, en çok {max(L)}",
        f"- Türkçeye özgü harflerin (ç ğ ı ö ş ü) harflere oranı: %{100 * turkish / letters:.1f}",
        "",
        "## Olağandışı karakterler (artık işaretleme belirtisi olabilir)",
        "",
        "| karakter | kod | sayı (örneklem) |",
        "|---|---|---|",
        *[f"| `{c if c.strip() else repr(c)}` | U+{ord(c):04X} | {_tr(v)} |" for c, v in odd],
        "",
        "## En sık 40 sözcük (örneklem)",
        "",
        ", ".join(f"{w} ({_tr(v)})" for w, v in s.sozcukler.most_common(40) if w),
        "",
        "## Rastgele 12 paragraf (ilk 300 karakter)",
        "",
    ]
    for title, p in s.ornekler:
        lines.append(f"- **{title}**: {p[:300]}{'…' if len(p) > 300 else ''}")
    return "\n".join(lines) + "\n"


def incele(klasor: str | Path, karakterler: str, *, ornek: int = 8, genislik: int = 60,
           tohum: int = 0) -> str:
    """Derlemde verilen her karakterin geçtiği yerlerden rastgele örnekler (çevresiyle birlikte).

    Rapordaki "olağandışı karakterler" tablosu yalnızca sayı verir; bu, karakterin temizlikten
    kalan işaretleme mi yoksa metnin gerçek parçası mı olduğunu görmek içindir.
    """
    rng = random.Random(tohum)
    havuz: dict[str, list[tuple[str, str]]] = {c: [] for c in karakterler}
    gorulen: Counter[str] = Counter()
    paragraf_sayisi = 0
    for parca in sorted(Path(klasor).glob("parca-*.jsonl.gz")):
        with gzip.open(parca, "rt", encoding="utf-8") as f:
            for line in f:
                row = json.loads(line)
                for para in row["paragraflar"]:
                    paragraf_sayisi += 1
                    for c in karakterler:
                        i = para.find(c)
                        if i < 0:
                            continue
                        gorulen[c] += 1
                        a, b = max(0, i - genislik), min(len(para), i + genislik + 1)
                        parca_metin = ("…" if a else "") + para[a:i] + "⟦" + c + "⟧" + para[i + 1:b] + ("…" if b < len(para) else "")
                        kova = havuz[c]
                        if len(kova) < ornek:  # rezervuar örnekleme: her geçiş eşit şanslı
                            kova.append((row["baslik"], parca_metin))
                        else:
                            j = rng.randrange(gorulen[c])
                            if j < ornek:
                                kova[j] = (row["baslik"], parca_metin)
    lines = ["# Karakter incelemesi", "",
             f"{paragraf_sayisi:,} paragraf tarandı. ⟦ ⟧ işaretli olan, aranan karakter.".replace(",", "."), ""]
    for c in karakterler:
        lines += [f"## `{c}` (U+{ord(c):04X}): {gorulen[c]:,} paragrafta".replace(",", "."), ""]
        lines += [f"- **{t}**: {m}" for t, m in havuz[c]] or ["- (yok)"]
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    import argparse

    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["tartisma"]:
        from dal.derlem.tartisma import main as tartisma

        return tartisma(argv[1:])
    ap = argparse.ArgumentParser(prog="python -m dal.derlem")
    sub = ap.add_subparsers(dest="komut", required=True)
    h = sub.add_parser("hazirla", help="Vikipedi dökümünden temiz derlem")
    h.add_argument("dokum", help="trwiki-…-pages-articles.xml.bz2")
    h.add_argument("--cikti", required=True)
    h.add_argument("--sha1", default=None, help="beklenen sha1 ya da Wikimedia'nın sha1sums dosyası")
    h.add_argument("--isci", type=int, default=None, help="işçi süreç sayısı (varsayılan: çekirdek − 1)")
    h.add_argument("--en-cok", type=int, default=None, help="yalnızca ilk N makale (deneme için)")
    sub.add_parser("tartisma", help="tartışma sayfalarından konuşma derlemi (ayrıntı: tartisma --help)")
    i = sub.add_parser("incele", help="derlemde karakterlerin geçtiği yerlerden örnekler")
    i.add_argument("klasor", help="hazirla'nın --cikti klasörü")
    i.add_argument("--karakter", default="[]|=*#&$&{}<>", help="aranacak karakterler (yan yana)")
    i.add_argument("--ornek", type=int, default=8, help="karakter başına örnek sayısı")
    args = ap.parse_args(argv)
    if args.komut == "hazirla":
        hazirla(args.dokum, args.cikti, sha1=args.sha1, isci=args.isci, en_cok=args.en_cok)
    elif args.komut == "incele":
        karakterler = "".join(dict.fromkeys(args.karakter))  # tekrarsız, sıra korunur
        metin = incele(args.klasor, karakterler, ornek=args.ornek)
        hedef = Path(args.klasor) / "incele.md"
        hedef.write_text(metin, encoding="utf-8")
        print(f"yazıldı: {hedef}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
