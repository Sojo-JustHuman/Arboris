"""Kod haritasıyla konuşmak: ``python -m dal.kod harita``.

    harita                 kaç parça, kaç bağlantı var
    harita AD              bu parça ne yapar, kimi kullanır, kim kullanır, hangi testler sınar
    harita --gozle         bütün testleri izleyerek çalıştırır, görülen çağrıları kaydeder (birkaç dakika)
    harita --olc           haritayı görülen çağrılarla karşılaştırır

Gözlem proje klasöründeki ``kod_izi`` içinde durur ve depoya girmez. Kod değişince eskiyebilir; hangi dosyaların
gözlemden sonra değiştiği cevapta söylenir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: kod.cagri_izi, kod.kod_haritasi
    Kullananlar: kod.__main__
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

from dal.kod.cagri_izi import CIKTI, KOK
from dal.kod.kod_haritasi import GORULDU, KESIN, OLASI, Bag, KodHaritasi, Parca, oku

IZ_KLASORU = "kod_izi"
EN_COK = 12  # cevapta her listeden gösterilen satır


def izler(kok: Path = KOK) -> list[Path]:
    return sorted((kok / IZ_KLASORU).glob("*.json"))


def harita(kok: Path = KOK) -> KodHaritasi:
    """Kaynaktan okunan harita; varsa gözlem de eklenir."""
    h = oku(kok)
    h.gozlem_ekle(*izler(kok))
    return h


def gozle(kok: Path = KOK, kol: int | None = None) -> bool:
    """Bütün testleri izleyerek çalıştırır. Her kol ayrı süreçtir ve boş bir kullanıcı klasöründe çalışır."""
    if sys.version_info < (3, 12):
        raise RuntimeError("Gözlem için Python 3.12 ya da yenisi gerekir.")
    dosyalar = sorted((kok / "tests").glob("test_*.py"), key=lambda p: -p.stat().st_size)
    kol = kol or max(1, (os.cpu_count() or 2) // 2)
    ev = Path(tempfile.mkdtemp(prefix="arboris-iz-"))
    gercek = Path.home()
    ortam = {**os.environ, "HOME": str(ev), "USERPROFILE": str(ev), "PYTHONPATH": str(kok / "src"),
             "PYTHONIOENCODING": "utf-8", "CARGO_HOME": os.environ.get("CARGO_HOME", str(gercek / ".cargo")),
             "RUSTUP_HOME": os.environ.get("RUSTUP_HOME", str(gercek / ".rustup"))}
    try:
        surecler = []
        for i in range(kol):
            grup = [str(p) for p in dosyalar[i::kol]]
            if not grup:
                continue
            gunluk = (ev / f"{i}.txt").open("w", encoding="utf-8")
            surecler.append((i, gunluk, subprocess.Popen(
                [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "dal.kod.cagri_izi", *grup],
                cwd=kok, env={**ortam, CIKTI: str(ev / f"{i}.json")}, stdout=gunluk, stderr=subprocess.STDOUT)))
        tamam = True
        for i, gunluk, s in surecler:
            kod = s.wait()
            gunluk.close()
            son = (ev / f"{i}.txt").read_text(encoding="utf-8", errors="replace").strip().splitlines()
            print(f"kol {i + 1}: {son[-1] if son else 'çıktı yok'}")
            if kod != 0:
                tamam = False
                print("\n".join(x for x in son if x.startswith(("FAILED", "ERROR"))))
        if tamam:
            (kok / IZ_KLASORU).mkdir(exist_ok=True)
            for i, _, _ in surecler:
                shutil.move(str(ev / f"{i}.json"), str(kok / IZ_KLASORU / f"kol{i + 1}.json"))
        else:
            print("Testler geçmedi; eski gözlem yerinde bırakıldı.")
        return tamam
    finally:
        shutil.rmtree(ev, ignore_errors=True)


def olc(kok: Path = KOK) -> dict[str, int]:
    """Okunan harita, testlerde görülen çağrıların kaçını biliyordu?"""
    h = oku(kok)
    bilinen = {(b.kimden, b.kime): b.kanit for b in h.baglar}
    g = KodHaritasi()
    g.parcalar = h.parcalar
    g.gozlem_ekle(*izler(kok))
    ikili = {(b.kimden, b.kime) for b in g.baglar
             if not b.kime.startswith("tests") and h.parcalar[b.kime].tur == "fonksiyon"}
    s = Counter(bilinen.get(x, "bilinmiyor") for x in ikili)
    return {"görülen": len(ikili), KESIN: s[KESIN], OLASI: s[OLASI], "bilinmiyor": s["bilinmiyor"]}


def _kisa(kimlik: str) -> str:
    return kimlik.removeprefix("dal.").rstrip(":")


def _liste(baslik: str, baglar: Iterable[Bag], uc: str, h: KodHaritasi) -> list[str]:
    grup: dict[str, Bag] = {}
    for b in baglar:
        grup.setdefault(getattr(b, uc), b)
    if not grup:
        return []
    sirali = sorted(grup.items(), key=lambda x: (x[1].kanit == OLASI, x[0]))
    out = [f"{baslik} ({len(grup)}):"]
    for k, b in sirali[:EN_COK]:
        isaret = "" if b.kanit == KESIN else f"  [{b.kanit}]"
        out.append(f"  - {_kisa(k)}  ({h.parcalar[b.kimden].dosya}:{b.satir}){isaret}")
    if len(sirali) > EN_COK:
        out.append(f"  … ve {len(sirali) - EN_COK} tane daha")
    return out


def anlat(h: KodHaritasi, p: Parca) -> str:
    """Bir parçanın anlatımı; her satırın kanıtı kodda bir yerdir."""
    out = [f"{_kisa(p.kimlik)}  ({p.tur}, {p.dosya}:{p.bas}-{p.son})"]
    if p.imza:
        out.append(f"Yazılışı: {p.imza}")
    out.append(f"Ne yapar: {p.aciklama}" if p.aciklama else "Ne yapar: açıklaması yazılmamış.")
    out += _liste("Kullandıkları", (b for b in h.kullandiklari(p.kimlik) if not b.kime.startswith("tests")), "kime", h)
    kullanan = [b for b in h.kullananlar(p.kimlik) if not b.kimden.startswith("tests")]
    out += _liste("Kullananlar", kullanan, "kimden", h) or [
        "Kullananlar: bulunamadı. Bu, kullanan yok demek değildir; çalışırken kurulan bağlantılar kodda görünmeyebilir."]
    if kullanan and (n := len(h.etkilenenler(p.kimlik))) > len({b.kimden for b in kullanan}):
        out.append(f"Değişirse dolaylı olarak {n} parça etkilenebilir.")
    sinayan = h.sinayanlar(p.kimlik)
    if sinayan:
        out.append(f"Çalıştığı görülen testler ({len(sinayan)}):")
        out += [f"  - {t}" for t in sorted(sinayan, key=lambda t: (len(h.testler[t]), t))[:5]]
    elif h.testler:
        out.append("Testler: gözlemde bu parçayı çalıştıran test görülmedi.")
    else:
        out.append("Testler: gözlem yok (python -m dal.kod harita --gozle).")
    return "\n".join(out)


def eskiyen(kok: Path = KOK) -> list[str]:
    """Gözlemden sonra değişen dosyalar."""
    if not (iz := izler(kok)):
        return []
    en_eski = min(p.stat().st_mtime for p in iz)
    return [p.relative_to(kok).as_posix() for k in ("src/dal", "tests") for p in sorted((kok / k).rglob("*.py"))
            if p.stat().st_mtime > en_eski]


def main(args: list[str]) -> int:
    if args[:1] == ["--gozle"]:
        return 0 if gozle() else 1
    if args[:1] == ["--olc"]:
        if not izler():
            print("Gözlem yok; önce: python -m dal.kod harita --gozle")
            return 1
        s = olc()
        n = s["görülen"] or 1
        print(f"Testlerde görülen {s['görülen']} çağrı ikilisi: kesin bilinen {s[KESIN]} (%{100 * s[KESIN] / n:.1f}), "
              f"olası denen {s[OLASI]} (%{100 * s[OLASI] / n:.1f}), haritada olmayan {s['bilinmiyor']} "
              f"(%{100 * s['bilinmiyor'] / n:.1f}).")
        return 0
    h = harita()
    if not args:
        t = Counter(p.tur for p in h.parcalar.values() if not p.test)
        k = Counter(b.kanit for b in h.baglar)
        print(f"{t['fonksiyon']} fonksiyon ve metot, {t['sınıf']} sınıf, {t['dosya']} dosya (testler hariç).\n"
              f"{len(h.baglar)} bağlantı: {k[KESIN]} kesin, {k[OLASI]} olası, {k[GORULDU]} testte görüldü.")
        return 0
    uyan = h.bul(args[0])
    if not uyan:
        print(f"Haritada {args[0]} adında bir parça yok.")
        return 1
    if len(uyan) > 5:
        print(f"{args[0]} adında {len(uyan)} parça var; hangisi?\n" + "\n".join(f"  - {_kisa(p.kimlik)}" for p in uyan))
        return 0
    print("\n\n".join(anlat(h, p) for p in uyan))
    if degisen := eskiyen():
        print(f"\nNot: gözlemden sonra {len(degisen)} dosya değişti; test bilgisi eskimiş olabilir.")
    return 0
