"""python -m dal.harita [--denetle]  —  Sistem haritası: hangi dosya neyi kullanıyor, kim onu kullanıyor.

Her Python dosyasının en üstteki açıklamasının (docstring) sonuna bir **Bağlantılar** bölümü yazar:

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: denetim
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
import textwrap
from pathlib import Path

ISARET = "Bağlantılar (otomatik; python -m dal.harita ile güncellenir):"
BELGE_BAS, BELGE_SON = "<!-- harita: otomatik başlangıç -->", "<!-- harita: otomatik bitiş -->"
GENISLIK = 100

#: Açıklaması olmayan küçük dosyalar için tek satırlık amaç (yalnızca bir kez eklenir)
EKSIK_ACIKLAMA = {
    "dal.arayuz.__main__": "``python -m dal.arayuz``: yerel sohbet ekranını başlatır (asıl iş ``arayuz.sunucu``).",
    "dal.derlem": "Derlem: Vikipedi dökümünden temiz Türkçe metin ve tartışma sayfalarından konuşma derlemi.",
    "dal.dil": "Dil katmanı: Türkçe cümleyi anlamak (niyet), cevabı kurmak, açıklamak ve sohbeti yürütmek.",
    "dal.dil.model": "Öğrenilmiş anlayıcı: harf düzeyinde küçük model ve onun dosya biçimi, eğitimi, girdi dili.",
    "dal.kodmodel": "P3: Arboris'in kendi kod modeli. Bölücü, derlemi kodlama, eğitim (onegitim ile) ve sınav.",
    "dal.simulasyon.__main__": "``python -m dal.simulasyon``: simülasyon deneyi 1'i çalıştırır (asıl iş ``simulasyon.deney1``).",
}


def moduller(kok: Path) -> dict[str, Path]:
    """``src/dal`` altındaki modüller: ``dal.core.store`` → dosya yolu."""
    out = {}
    for p in sorted(kok.rglob("*.py")):
        parca = p.relative_to(kok.parent).with_suffix("").parts
        ad = ".".join(parca[:-1] if parca[-1] == "__init__" else parca)
        out[ad] = p
    return out


def kullandiklari(ad: str, yol: Path, tum: dict[str, Path]) -> set[str]:
    """Modülün içe aktardığı (fonksiyon içindekiler dahil) Arboris modülleri."""
    agac = ast.parse(yol.read_text(encoding="utf-8"))
    paket = ad if yol.name == "__init__.py" else ad.rsplit(".", 1)[0]
    out: set[str] = set()

    def ekle(m: str) -> None:
        while m and m not in tum:  # dal.math.verifier.OPS gibi: en yakın modüle in
            m = m.rsplit(".", 1)[0] if "." in m else ""
        if m and m != ad:
            out.add(m)

    for d in ast.walk(agac):
        if isinstance(d, ast.Import):
            for a in d.names:
                if a.name == "dal" or a.name.startswith("dal."):
                    ekle(a.name)
        elif isinstance(d, ast.ImportFrom):
            if d.level:  # göreli içe aktarma
                taban = paket.rsplit(".", d.level - 1)[0] if d.level > 1 else paket
                m = f"{taban}.{d.module}" if d.module else taban
            else:
                m = d.module or ""
            if m == "dal" or m.startswith("dal."):
                for a in d.names:
                    alt = f"{m}.{a.name}"
                    ekle(alt if alt in tum else m)
    return out


def _kisa(ad: str) -> str:
    return ad.removeprefix("dal.") if ad != "dal" else "dal (kök)"


def _satirlar(baslik: str, adlar: list[str]) -> list[str]:
    metin = f"{baslik}: " + (", ".join(_kisa(a) for a in adlar) if adlar else "—")
    return textwrap.wrap(metin, GENISLIK - 4, initial_indent="    ", subsequent_indent="        ",
                         break_on_hyphens=False)


def blok(kullanir: list[str], kullanan: list[str]) -> str:
    return "\n".join([ISARET, *_satirlar("Kullandıkları", kullanir), *_satirlar("Kullananlar", kullanan)])


def _docstring_yaz(kaynak: str, ad: str, yeni_blok: str) -> str:
    agac = ast.parse(kaynak)
    ilk = agac.body[0] if agac.body else None
    satirlar = kaynak.splitlines(keepends=True)
    if not (isinstance(ilk, ast.Expr) and isinstance(ilk.value, ast.Constant) and isinstance(ilk.value.value, str)):
        amac = EKSIK_ACIKLAMA.get(ad, "(Bu dosyanın açıklaması henüz yazılmadı.)")
        govde = "\n".join(textwrap.wrap(amac, GENISLIK)) + "\n\n" + yeni_blok + "\n"
        return f'"""{govde}"""\n\n' + kaynak.lstrip("\n")
    bas, son = ilk.lineno - 1, (ilk.end_lineno or ilk.lineno) - 1
    parca = "".join(satirlar[bas:son + 1])
    m = re.match(r'(?s)^([rRuU]?)("""|\'\'\')(.*)\2(\s*)$', parca)
    if m is None:  # tek tırnaklı ya da beklenmedik biçim: dokunma
        return kaynak
    onek, tirnak, govde, sonrasi = m.groups()
    i = govde.find(ISARET)
    if i >= 0:
        govde = govde[:i]
    govde = govde.rstrip()
    yeni = f"{onek}{tirnak}{govde}\n\n{yeni_blok}\n{tirnak}{sonrasi}"
    return "".join(satirlar[:bas]) + yeni + "".join(satirlar[son + 1:])


def hesapla(kok: Path) -> tuple[dict[str, Path], dict[str, list[str]], dict[str, list[str]]]:
    tum = moduller(kok)
    kul = {ad: sorted(kullandiklari(ad, yol, tum)) for ad, yol in tum.items()}
    ters: dict[str, list[str]] = {ad: [] for ad in tum}
    for ad, liste in kul.items():
        for m in liste:
            ters[m].append(ad)
    return tum, kul, {k: sorted(v) for k, v in ters.items()}


def ilk_satir(yol: Path) -> str:
    d = ast.get_docstring(ast.parse(yol.read_text(encoding="utf-8"))) or ""
    satir = d.strip().splitlines()[0] if d.strip() else ""
    return "" if satir.startswith(ISARET) else satir


def belge_tablosu(kok: Path, tum: dict[str, Path], kul: dict[str, list[str]], ters: dict[str, list[str]]) -> str:
    s = ["| Modül | Ne işe yarar | Kullandığı | Kullanan |", "|---|---|---|---|"]
    for ad, yol in tum.items():
        aciklama = ilk_satir(yol).replace("|", "\\|")
        s.append(f"| `{_kisa(ad)}` | {aciklama} | {len(kul[ad])} | {len(ters[ad])} |")
    return "\n".join(s)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m dal.harita")
    ap.add_argument("--denetle", action="store_true", help="yazma; eskimiş bağlantı varsa söyle")
    ap.add_argument("--kok", type=Path, default=Path(__file__).resolve().parent)
    a = ap.parse_args(argv)
    tum, kul, ters = hesapla(a.kok)
    eskimis = []
    for ad, yol in tum.items():
        eski = yol.read_text(encoding="utf-8")
        yeni = _docstring_yaz(eski, ad, blok(kul[ad], ters[ad]))
        if yeni != eski:
            eskimis.append(_kisa(ad))
            if not a.denetle:
                yol.write_text(yeni, encoding="utf-8")
    belge = a.kok.parent.parent / "SISTEM_HARITASI.md"
    if belge.exists():
        metin = belge.read_text(encoding="utf-8")
        if BELGE_BAS in metin and BELGE_SON in metin:
            once, kalan = metin.split(BELGE_BAS, 1)
            _, sonra = kalan.split(BELGE_SON, 1)
            yeni_metin = f"{once}{BELGE_BAS}\n{belge_tablosu(a.kok, tum, kul, ters)}\n{BELGE_SON}{sonra}"
            if yeni_metin != metin:
                eskimis.append("SISTEM_HARITASI.md")
                if not a.denetle:
                    belge.write_text(yeni_metin, encoding="utf-8")
    if a.denetle:
        print(f"Bağlantı açıklamaları eskimiş: {', '.join(eskimis)}" if eskimis else "Bağlantı açıklamaları güncel.")
        return 1 if eskimis else 0
    print(f"{len(tum)} modül tarandı; {len(eskimis)} dosyanın açıklaması güncellendi.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
