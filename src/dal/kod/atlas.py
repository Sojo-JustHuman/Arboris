"""Python atlası: Arboris'in Python'un yapı taşlarını **kendisi deneyerek** öğrendiği bilgi.

Hiçbir yapının ne yaptığı buraya elle yazılmaz. Arboris:

1. Dilin kendisine sorar: hangi hazır fonksiyonlar, metin/liste/sözlük/küme/demet/sayı üzerinde hangi
   metotlar var (``dir``). Yalnızca güvenli bir izin listesi dışarıda kalır (dosya, girdi, kod çalıştırma).
2. Her yapıyı önce her türden bir temsilci değerle yoklar: hangi girdi türlerini kabul ediyor
   (``TypeError`` vermeyen imzalar)?
3. Kabul edilen imzaları o türlerin bütün örnek değerleriyle yoklar ve gözlemler: dönen değer ve türü,
   hatalar (``ValueError``, ``IndexError``…), girdiyi yerinde değiştirip değiştirmediği.
4. Gözlemlerden özellik çıkarır: türü korur mu, uzunluğu korur mu, iki kez uygulamak bir kez
   uygulamakla aynı mı, kendisinin tersi mi, hangi yapıyla her örnekte aynı sonucu veriyor,
   hangi yapının tersi.

Her kavramın açıklaması bu gözlemlerden kurulur ve örnekleriyle verilir: kanıtsız söz yok.
Sonuç ``~/.dal/atlas.json`` olarak saklanır; yeniden keşif yalnızca istenince yapılır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: kod.kum_havuzu
    Kullananlar: kod.__main__, kod.acikla, kod.istek, kod.kalip, kod.kapsama, kod.taslar
"""

from __future__ import annotations

import itertools
import json
import os
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from dal.kod.kum_havuzu import calistir_toplu

ATLAS_SURUMU = 2

#: Örnek değerler, türe göre. Hepsi küçük ve zararsız (bellek ya da süre patlatmaz).
ORNEKLER: dict[str, list[Any]] = {
    "int": [0, 1, -3, 2, 7],
    "float": [2.5, -0.5],
    "bool": [True, False],
    "str": ["", "a", "abc", "Merhaba Dünya", "  boş  ", "a,b,c", "123", "aAbB", ",", " "],
    "list": [[], [3, 1, 2], [1, 1, 2], ["b", "a"]],
    "tuple": [(), (1, 2), (2, 2, 1)],
    "dict": [{}, {"a": 1, "b": 2}],
    "set": [set(), {1, 2}],
    "NoneType": [None],
}
TURLER = list(ORNEKLER)
TEMSILCI: dict[str, Any] = {"int": 2, "float": 2.5, "bool": True, "str": "abc", "list": [3, 1, 2],
                            "tuple": (1, 2), "dict": {"a": 1, "b": 2}, "set": {1, 2}, "NoneType": None}
METOT_TURLERI = ["str", "list", "dict", "set", "tuple", "int"]
#: Yoklanmayacak hazır adlar: dışarıyla konuşanlar, kod çalıştıranlar, ortama dokunanlar, sonucu
#: her çalıştırmada değişenler (id, hash). Bunlar "zararlı" diye değil, deneyle öğrenilemedikleri için.
DISARIDA = {"open", "input", "print", "exec", "eval", "compile", "__import__", "exit", "quit", "help",
            "breakpoint", "globals", "locals", "vars", "delattr", "setattr", "getattr", "hasattr", "dir",
            "id", "hash", "memoryview", "classmethod", "staticmethod", "property", "super", "object", "type",
            "iter", "next", "aiter", "anext", "callable", "isinstance", "issubclass", "copyright", "credits",
            "license", "bytearray", "bytes", "frozenset", "complex", "slice", "format", "ascii", "bin", "hex",
            "oct", "chr", "ord"}
#: İşleçler de yapı taşıdır; ``a ⊕ b`` biçiminde yoklanır.
ISLECLER = {"+": "a + b", "-": "a - b", "*": "a * b", "/": "a / b", "//": "a // b", "%": "a % b",
            "**": "a ** b", "[]": "a[b]", "in": "a in b", "==": "a == b", "<": "a < b", "not": "not a",
            "len": None}
TOPLU = 400  # tek süreçte en çok yoklama (işlemci süresi sınırına takılmasın)
IMZA_BASINA = 40  # bir imza için en çok yoklama


@dataclass
class Gozlem:
    girdi: list[str]  # repr
    sonuc: str | None  # repr (hata yoksa)
    tur: str | None  # sonucun türü
    hata: str | None
    sonra: str | None = None  # alıcı (ya da ilk girdi) yerinde değiştiyse yeni hâli


@dataclass
class Kavram:
    ad: str  # "len", "str.upper", "+"
    tur: str  # "hazır", "metot", "işleç"
    sahip: str = ""  # metotlarda alıcının türü
    imzalar: list[list[str]] = field(default_factory=list)  # kabul edilen girdi türleri
    donusler: dict[str, int] = field(default_factory=dict)  # dönen tür → kaç kez
    hatalar: dict[str, list[list[str]]] = field(default_factory=dict)  # hata → örnek girdiler (repr)
    degistirir: bool = False
    hep_none: bool = False
    ozellikler: list[str] = field(default_factory=list)
    ornekler: list[Gozlem] = field(default_factory=list)
    yoklama: int = 0


def _cagri(hedef: str, tur: str, n: int) -> str:
    """Yoklama ifadesi: alıcı ``a``, girdiler ``b``, ``c``."""
    if tur == "işleç":
        return ISLECLER[hedef] or ""
    adlar = ["b", "c"][:n] if tur == "metot" else ["a", "b", "c"][:n]
    if tur == "metot":
        return f"a.{hedef.split('.', 1)[1]}({', '.join(adlar)})"
    return f"{hedef}({', '.join(adlar)})"


def _yoklama(ifade: str, degerler: list[Any]) -> str:
    """Yoklama programı: sonucun türü ve ``repr``'ı, ilk girdinin (alıcının) önceki ve sonraki hâli.
    Sonuç bir yineleyiciyse (``reversed``, ``zip``…) içindekiler listeye açılıp öyle gösterilir."""
    atama = "".join(f"    {ad} = {v!r}\n" for ad, v in zip("abc", degerler, strict=False))
    var = bool(degerler)
    return (f"def f():\n{atama}    _once = repr(a)[:300] if {var} else ''\n"
            f"    r = {ifade}\n    t = type(r).__name__\n"
            "    if hasattr(r, '__next__') and not isinstance(r, (str, bytes)):\n"
            "        r = list(r); t = 'yineleyici'\n"
            f"    _sonra = repr(a)[:300] if {var} else ''\n"
            "    return [t, repr(r)[:300], _once, _sonra]\n")


def _calistir(kodlar: list[str]) -> list[tuple[str | None, str | None, str | None, str | None]]:
    """Her yoklama için (tür, sonuç, hata, alıcının sonraki hâli — değiştiyse)."""
    out: list[tuple[str | None, str | None, str | None, str | None]] = []
    for i in range(0, len(kodlar), TOPLU):
        for g in calistir_toplu(kodlar[i:i + TOPLU], sure=20.0):
            if g.hata or g.deger is None:
                out.append((None, None, g.hata or "?", None))
                continue
            t, r, once, sonra = json.loads(g.deger)
            out.append((t, r, None, sonra if sonra != once else None))
    return out


def katalog() -> list[tuple[str, str, str]]:
    """Dilin kendisine sorulur: (ad, tür, sahip)."""
    kod = ("def f():\n    import builtins\n"
           "    h = sorted(n for n in dir(builtins) if not n.startswith('_') and callable(getattr(builtins, n))"
           " and not (isinstance(getattr(builtins, n), type) and issubclass(getattr(builtins, n), BaseException)))\n"
           f"    m = {{t: sorted(n for n in dir(getattr(builtins, t)) if not n.startswith('_')) for t in {METOT_TURLERI!r}}}\n"
           "    return [h, m]\n")
    g = calistir_toplu([kod])[0]
    if g.deger is None:
        raise RuntimeError(f"katalog alınamadı: {g.hata}")
    hazirlar, metotlar = json.loads(g.deger)
    k = [(ad, "hazır", "") for ad in hazirlar if ad not in DISARIDA]
    k += [(f"{t}.{m}", "metot", t) for t in METOT_TURLERI for m in metotlar[t]]
    k += [(i, "işleç", "") for i, ifade in ISLECLER.items() if ifade]
    return k


def _imza_adaylari(tur: str, sahip: str) -> list[tuple[str, ...]]:
    alici = (sahip,) if tur == "metot" else ()
    if tur == "işleç":
        return [(a,) for a in TURLER] + list(itertools.product(TURLER, TURLER))
    return [alici, *[(*alici, t) for t in TURLER], *[(*alici, a, b) for a in TURLER for b in TURLER]]


def _girdi_sayisi(tur: str, imza: tuple[str, ...]) -> int:
    return len(imza) - 1 if tur == "metot" else len(imza)


def kesfet(hedefler: Iterable[tuple[str, str, str]] | None = None, gunluk: Callable[[str], None] | None = None) -> dict[str, Kavram]:
    hedefler = list(hedefler if hedefler is not None else katalog())
    # 1) imza taraması: her türden tek temsilci
    plan: list[tuple[int, tuple[str, ...]]] = []
    kodlar: list[str] = []
    for i, (ad, tur, sahip) in enumerate(hedefler):
        for imza in _imza_adaylari(tur, sahip):
            if tur == "işleç" and ((len(imza) == 1) != (ad == "not")):
                continue
            plan.append((i, imza))
            kodlar.append(_yoklama(_cagri(ad, tur, _girdi_sayisi(tur, imza)), [TEMSILCI[t] for t in imza]))
    if gunluk:
        gunluk(f"imza taraması: {len(hedefler)} yapı, {len(kodlar)} yoklama")
    kabul: dict[int, list[tuple[str, ...]]] = {}
    for (i, imza), (_, _, hata, _) in zip(plan, _calistir(kodlar), strict=True):
        if hata not in ("TypeError", "AttributeError", "SüreAşımı", "KumHavuzuHatası", "?"):
            kabul.setdefault(i, []).append(imza)
    # 2) kabul edilen imzalar bütün örneklerle
    plan2: list[tuple[int, list[Any]]] = []
    kodlar = []
    for i, imzalar in kabul.items():
        ad, tur, _ = hedefler[i]
        for imza in imzalar:
            for degerler in itertools.islice(itertools.product(*(ORNEKLER[t] for t in imza)), IMZA_BASINA):
                plan2.append((i, list(degerler)))
                kodlar.append(_yoklama(_cagri(ad, tur, _girdi_sayisi(tur, imza)), list(degerler)))
    if gunluk:
        gunluk(f"ayrıntı taraması: {len(kabul)} yapı, {len(kodlar)} yoklama")
    gozlemler: dict[int, list[Gozlem]] = {}
    for (i, girdiler), (t, r, hata, sonra) in zip(plan2, _calistir(kodlar), strict=True):
        gozlemler.setdefault(i, []).append(Gozlem([repr(v) for v in girdiler], r, t, hata, sonra))
    atlas = {}
    for i, imzalar in kabul.items():
        ad, tur, sahip = hedefler[i]
        atlas[ad] = _cikar(Kavram(ad, tur, sahip, [list(m) for m in imzalar]), gozlemler.get(i, []))
    _iliskiler(atlas)
    return atlas


def _cikar(k: Kavram, gs: list[Gozlem]) -> Kavram:
    basarili = [g for g in gs if g.hata is None]
    k.yoklama = len(gs)
    k.donusler = dict(Counter(g.tur for g in basarili if g.tur))
    goruldu: set[tuple[str, str]] = set()
    for g in gs:
        if g.hata and g.hata != "TypeError":
            ilk = type(_oku(g.girdi[0])).__name__ if g.girdi else ""
            if (g.hata, ilk) not in goruldu:  # her hata için, ilk girdinin her türünden bir örnek
                goruldu.add((g.hata, ilk))
                k.hatalar.setdefault(g.hata, []).append(list(g.girdi))
    k.degistirir = any(g.sonra is not None for g in basarili)
    k.hep_none = bool(basarili) and all(g.tur == "NoneType" for g in basarili)
    tekli = [g for g in basarili if len(g.girdi) == 1]
    if tekli and k.tur != "işleç":
        ayni_tur = all(g.tur == type(_oku(g.girdi[0])).__name__ for g in tekli)
        if ayni_tur and not k.hep_none:
            k.ozellikler.append("türü korur")
            if all(_uzunluk(_oku(g.girdi[0])) == _uzunluk(_oku(g.sonuc)) for g in tekli):
                k.ozellikler.append("uzunluğu korur")
    k.ornekler = ornek_sec(basarili)
    return k


def ornek_sec(gs: list[Gozlem], n: int = 3) -> list[Gozlem]:
    """Öğretici örnekler: önce farklı girdi türlerinden, sonucu girdisinden farklı olanlar; boş girdiler
    ve aynı sonucu tekrar edenler sona."""
    def puan(g: Gozlem) -> tuple[int, int, int, int]:
        bos = any(x in ("''", "[]", "{}", "()", "set()", "0", "None", "True", "False") for x in g.girdi)
        ayni = g.sonuc == (g.girdi[0] if g.girdi else None) and g.sonra is None
        tekrar = len(g.girdi) > 1 and len(set(g.girdi)) < len(g.girdi)  # 'abc'.split('abc') gibi
        uzun = len(g.sonuc or "") > 48
        return (int(ayni), int(bos) + int(tekrar), int(uzun), abs(len(", ".join(g.girdi)) - 12))

    secilen: list[Gozlem] = []
    turler: set[tuple[str, ...]] = set()
    for g in sorted(gs, key=puan):
        imza = tuple(type(_oku(x)).__name__ for x in g.girdi)
        if len(secilen) < n and imza not in turler and all(s.sonuc != g.sonuc for s in secilen):
            secilen.append(g)
            turler.add(imza)
    for g in sorted(gs, key=puan):
        if len(secilen) >= n:
            break
        if g not in secilen and all(s.sonuc != g.sonuc or s.sonra != g.sonra for s in secilen):
            secilen.append(g)
    return secilen


def _oku(s: str | None) -> Any:
    import ast

    try:
        return ast.literal_eval(s) if s is not None else None
    except (ValueError, SyntaxError, MemoryError, RecursionError):
        return None


def _uzunluk(v: Any) -> int | None:
    try:
        return len(v)
    except TypeError:
        return None


def _tekli_ifade(k: Kavram, ic: str) -> str:
    """Tek girdili kavramın ``ic`` ifadesine uygulanışı: ``(ic).upper()`` ya da ``abs(ic)``."""
    return f"({ic}).{k.ad.split('.', 1)[1]}()" if k.tur == "metot" else f"{k.ad}({ic})"


def _tekli_tur(k: Kavram) -> str:
    return k.sahip if k.tur == "metot" else next((m[0] for m in k.imzalar if len(m) == 1), "")


def _iliskiler(atlas: dict[str, Kavram]) -> None:
    """İki kez uygulama, kendisinin tersi olma ve eşdeğerlik: türü koruyan, girdiyi değiştirmeyen
    tek girdili kavramlar üzerinde, gerçek Python'da yoklanarak."""
    tekli = [k for k in atlas.values() if "türü korur" in k.ozellikler and not k.degistirir and _tekli_tur(k)]
    plan: list[tuple[str, str, str]] = []
    kodlar: list[str] = []
    for k in tekli:
        for v in ORNEKLER.get(_tekli_tur(k), []):
            for kip, ifade in (("bir", _tekli_ifade(k, "a")), ("iki", _tekli_ifade(k, _tekli_ifade(k, "a")))):
                plan.append((k.ad, kip, repr(v)))
                kodlar.append(_yoklama(ifade, [v]))
    tablo: dict[tuple[str, str], dict[str, str]] = {}
    for (ad, kip, girdi), (_, r, hata, _) in zip(plan, _calistir(kodlar), strict=True):
        if hata is None and r is not None:
            tablo.setdefault((ad, kip), {})[girdi] = r
    for k in tekli:
        bir, iki = tablo.get((k.ad, "bir"), {}), tablo.get((k.ad, "iki"), {})
        ortak = set(bir) & set(iki)
        if len(ortak) < 3 or all(bir[g] == g for g in ortak):
            continue  # hiçbir şeyi değiştirmeyen kavram için bu özellikler anlamsız
        if all(iki[g] == g for g in ortak):
            k.ozellikler.append("iki kez uygulanınca başa döner")
        elif all(iki[g] == bir[g] for g in ortak):
            k.ozellikler.append("iki kez uygulamak bir kez uygulamakla aynı")
    for a, b in itertools.combinations(tekli, 2):
        ta, tb = tablo.get((a.ad, "bir"), {}), tablo.get((b.ad, "bir"), {})
        ortak = set(ta) & set(tb)
        if len(ortak) >= 3 and all(ta[g] == tb[g] for g in ortak) and any(ta[g] != g for g in ortak):
            a.ozellikler.append(f"örneklerimin hepsinde `{b.ad}` ile aynı sonucu verdi")
            b.ozellikler.append(f"örneklerimin hepsinde `{a.ad}` ile aynı sonucu verdi")


def kaydet(atlas: dict[str, Kavram], yol: Path) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    veri = {"surum": ATLAS_SURUMU, "kavramlar": {ad: asdict(k) for ad, k in atlas.items()}}
    tmp = yol.with_suffix(f".{os.getpid()}.yaziliyor")  # yarıda kesilirse yarım atlas kalmasın
    tmp.write_text(json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, yol)


def yukle(yol: Path) -> dict[str, Kavram] | None:
    if not yol.exists():
        return None
    veri = json.loads(yol.read_text(encoding="utf-8"))
    if veri.get("surum") != ATLAS_SURUMU:
        return None
    out = {}
    for ad, d in veri["kavramlar"].items():
        d["ornekler"] = [Gozlem(**g) for g in d["ornekler"]]
        out[ad] = Kavram(**d)
    return out


TUR_ADI = {"int": "tam sayı", "float": "ondalıklı sayı", "bool": "doğru/yanlış", "str": "metin", "list": "liste",
           "tuple": "demet", "dict": "sözlük", "set": "küme", "NoneType": "None", "yineleyici": "yineleyici"}


def ifade(k: Kavram, girdi: list[str]) -> str:
    """Bir gözlemin Python ifadesi olarak yazılışı: ``'abc'.upper()``, ``len([1, 2])``, ``3 / 0``."""
    if k.tur == "işleç":
        sablon = ISLECLER[k.ad] or ""
        for ad in "ab"[: len(girdi)]:
            sablon = sablon.replace(ad, "\0" + ad)
        for ad, v in zip("ab", girdi, strict=False):
            sablon = sablon.replace("\0" + ad, v)
        return sablon
    if k.tur == "metot":
        alici = girdi[0] if girdi else "?"
        if alici.startswith("-") or alici.replace(".", "", 1).isdigit():
            alici = f"({alici})"  # 7.bit_length() Python'da sözdizimi hatası; (7).bit_length() doğru
        return f"{alici}.{k.ad.split('.', 1)[1]}({', '.join(girdi[1:])})"
    return f"{k.ad}({', '.join(girdi)})"


def _turler(ts: Iterable[str]) -> str:
    return ", ".join(dict.fromkeys(TUR_ADI.get(t, t) for t in ts))


def aciklama(k: Kavram) -> str:
    """Kavramın gözlemlerden kurulmuş Türkçe açıklaması. Her cümlenin dayanağı bir yoklamadır."""
    tur = {"hazır": "hazır fonksiyon", "işleç": "işleç", "metot": f"{TUR_ADI.get(k.sahip, k.sahip)} metodu"}[k.tur]
    s = [f"**`{k.ad}`** ({tur}). Python'da kendim denediklerimden ({k.yoklama} yoklama):", ""]
    for g in k.ornekler:
        satir = f"- `{ifade(k, g.girdi)}` → `{g.sonuc}`"
        if g.tur == "yineleyici":
            satir += " (bir yineleyici döndürür; içindekileri listeye açarak gösterdim)"
        if g.sonra is not None:
            satir += f"; ardından {'alıcı' if k.tur == 'metot' else 'girdi'} `{g.sonra}` oldu"
        s.append(satir)
    s.append("")
    if k.tur == "metot":
        girdiler = sorted({len(m) - 1 for m in k.imzalar})
    else:
        girdiler = sorted({len(m) for m in k.imzalar})
    ilk = _turler(t for m in k.imzalar for t in m[:1]) if k.tur != "metot" and any(k.imzalar) else ""
    if ilk:
        s.append(f"Kabul ettiği ilk girdi türleri: {ilk}.")
    s.append("Girdi sayısı: " + " ya da ".join(str(n) for n in girdiler) + ".")
    if k.donusler:
        s.append(f"Döndürdüğü: {_turler(t for t, _ in sorted(k.donusler.items(), key=lambda x: -x[1]))}.")
    if k.degistirir:
        s.append("**Yerinde değiştirir:** girdisini (alıcısını) kendisi değiştiriyor"
                 + ("; sonuç olarak yalnızca `None` döndürüyor, bu yüzden `x = x.…()` yazmak x'i None yapar." if k.hep_none else "."))
    if k.ozellikler:
        s.append("Gözlediğim özellikler: " + "; ".join(k.ozellikler) + ".")
    for h, ornek in k.hatalar.items():
        s.append(f"**Hata verebilir:** `{h}`, ör. " + ", ".join(f"`{ifade(k, o)}`" for o in ornek[:3]) + ".")
    return "\n".join(s)
