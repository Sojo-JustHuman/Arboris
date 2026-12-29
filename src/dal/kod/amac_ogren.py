"""Amaç öğrenme: adı belli fonksiyonlardan "böyle bir işe ne ad verilir" bilgisini çıkarır.

``kod.amac`` bir fonksiyonun ne işe yaradığını çağrıldığı yerlere bakıp tahmin eder. Burada o tahmin
iki yönden güçlenir:

1. **Öğrenme.** Bu bilgisayarda kurulu Python paketlerindeki fonksiyonlar okunur (çalıştırılmaz). Her
   birinin yapısı (yaptığı işlemler, çağırdıkları, döndürdüğü) ile adındaki sözcükler sayılır; hangi
   yapının hangi sözcükle birlikte geldiği böylece bulunur. Sözcük listesi yazılmaz, hepsi sayımdır.
2. **Birleştirme.** Yapıdan ve çevreden gelen adaylar tek sırada toplanır.
   Hangi kanıta ne kadar güvenileceği elle yazılmaz: adı gizlenen fonksiyonlarda alıştırma yapan küçük bir
   ağ (``Ag``, 24 birim, dış kitaplıksız) öğrenir.
3. **Susma.** Ayrılmış fonksiyonlarda ölçülen güven sınırının altında "emin değilim" denir.

İzleyerek bulunan programın yapısı ve hesapların adsız biçimi de kanıt olarak denendi; adı gizli
fonksiyonlarda tahmini iyileştirmedi, bırakıldı.

Güven oranı, sorulan paketin hiç gösterilmediği turlarda ölçülür (paketlerin üçte biri sırayla saklanır). Öğrenilen, kullanıcının bilgisayarında kalır
(``~/.dal/amac/ogrenilen.json``); program hazır bilgiyle gelmez.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: kod.amac
    Kullananlar: kod.__main__, kod.amac, kod.gozlem
"""

from __future__ import annotations

import ast
import hashlib
import json
import math
import os
import random
import sysconfig
import time
from collections import Counter, defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from dal.kod import amac as A

DIS = ("sonucun adı", "sonucun yanındaki yazı", "çağıran", "verilen", "girdi adı")
IC = {"dönen_ad": "dönen adı", "yerel": "içindeki ad", "alan": "içindeki alan", "iş": "çağırdığı"}
KAYNAKLAR = (*DIS, *IC.values(), "dosya adı")
EN_AZ_GORULEN = 6  # bir ad sözcüğü en az bu kadar fonksiyonda ve iki pakette geçmeli
EN_COK_PAKETTEN = 1500  # tek büyük paket bütün bilgiyi belirlemesin
EN_COK_SATIR = 80
DILIM = 5
EN_COK_ALISTIRMA = 5000  # ağın gördüğü fonksiyon; süreyi sınırlar
BIRIM = 24  # ağın gizli birimi; 16 ile 48 arasında sonuç değişmedi
HEDEF = 0.8  # söylenen amaçların en az bu kadarı tutmalı
#: yapıdan gelen beklentinin ayrı ayrı bakıldığı ipucu türleri
KANALLAR = (("ç:",), ("girdi:", "yerel:", "alan:", "dönen"), ("çağrı:", "işlem:", "yapı:", "sabit:", "yazı:"))
ORANLI = ("sonucun adı", "çağıran", "verilen")
OLCU = 2 * len(KAYNAKLAR) + 9 + 1 + 4 * len(ORANLI) + 2 + 2 * len(KANALLAR)
Aday = dict[str, list[float]]


def varsayilan() -> Path:
    return Path.home() / ".dal" / "amac" / "ogrenilen.json"


@dataclass
class Satir:
    """Bir fonksiyon: adı (yalnız öğrenirken bakılır), kanıtları, yapısı."""
    ad: str
    kanitlar: list[tuple[str, str]]
    ozellik: set[str]
    deger: dict[str, float]  # sözcük → bu projede ne kadar şey söylediği
    cagri: int
    paket: str = ""
    yer: str = ""
    #: sözcük → bu projedeki fonksiyonların kaçta kaçının çevresinde geçiyor
    yaygin: dict[str, float] = field(default_factory=dict)
    adlar: set[str] = field(init=False)

    def __post_init__(self) -> None:
        self.adlar = set(A.sozcuk(self.ad))


def ozellikler(f: ast.FunctionDef | ast.AsyncFunctionDef) -> set[str]:
    """Fonksiyonun yapısı. Kendi adını taşıyan hiçbir ad alınmaz; açıklaması okunmaz."""
    def al(tur: str, ad: str) -> None:
        if ad and not A.adi_tasiyor(ad, f.name):
            o.update(f"{tur}:{s}" for s in A.sozcuk(ad))

    o: set[str] = set()
    girdiler = [x.arg for x in (*f.args.posonlyargs, *f.args.args, *f.args.kwonlyargs) if x.arg not in ("self", "cls")]
    for g in girdiler:
        al("girdi", g)
    o.add(f"girdi_sayisi:{min(len(girdiler), 4)}")
    aciklama = f.body[0].value if ast.get_docstring(f) is not None and isinstance(f.body[0], ast.Expr) else None
    for d in ast.walk(f):
        match d:
            case ast.Constant() if d is aciklama:
                pass
            case ast.Call(func=c):
                n = A.adi(c)
                if n and not A.adi_tasiyor(n, f.name):
                    o.add(("çağrı:." if isinstance(c, ast.Attribute) else "çağrı:") + n)
                    al("iş", n)
            case ast.Name(id=n, ctx=ast.Store()):
                al("yerel", n)
            case ast.Attribute(attr=n):
                al("alan", n)
            case ast.BinOp(op=op) | ast.UnaryOp(op=op) | ast.AugAssign(op=op):
                o.add("işlem:" + type(op).__name__)
            case ast.Compare(ops=[op, *_]):
                o.add("işlem:" + type(op).__name__)
            case ast.Return(value=v):
                o.add("dönen:" + type(v.value if isinstance(v, ast.Constant) else v).__name__)
                if isinstance(v, ast.Name):
                    al("dönen_ad", v.id)
            case ast.Constant(value=bool()):
                pass
            case ast.Constant(value=int() | float() as v):
                o.add(f"sabit:{v}"[:20])
            case ast.Constant(value=str(y)) if len(y) < 12 and not A.adi_tasiyor(y, f.name):
                o.add("yazı:" + y)
            case (ast.For() | ast.While() | ast.If() | ast.Try() | ast.With() | ast.Raise() | ast.Yield() | ast.ListComp()
                  | ast.DictComp() | ast.Subscript() | ast.JoinedStr() | ast.Lambda()):
                o.add("yapı:" + type(d).__name__)
    return o


def satir(proje: A.Proje, dosya: Path, f: ast.FunctionDef | ast.AsyncFunctionDef,
          dis: Iterable[tuple[str, str]], cagri: int) -> Satir:
    """Dışarıdan gelen kanıtlara fonksiyonun içindekileri ve dosyanın adını ekler."""
    o = ozellikler(f)
    k = [*dis, *((IC[t], s) for t, _, s in (x.partition(":") for x in sorted(o)) if t in IC)]
    dosya_adi = dosya.parent.name if dosya.stem == "__init__" else dosya.stem
    if not A.adi_tasiyor(dosya_adi, f.name):
        k.append(("dosya adı", dosya_adi))
    sozcukler = {s for _, ad in k for s in A.sozcuk(ad)}
    return Satir(f.name, k, o, {s: proje.deger(s) for s in sozcukler}, cagri)


def oku(kok: Path) -> list[Satir]:
    """Bir paketteki modül düzeyi fonksiyonların hepsi. Çağrılar bir geçişte toplanır."""
    proje = A.Proje(kok)
    tanimlar: list[tuple[Path, ast.FunctionDef | ast.AsyncFunctionDef]] = []
    cagrilar: dict[tuple[str, str, Path | None], list[tuple[ast.Call, tuple[ast.AST, ...]]]] = defaultdict(list)
    for yol in proje.yazilar:
        agac = proje.agac(yol)
        if agac is None:
            continue
        gelen = {a.asname or a.name: (a.name, (d.module or "").split(".")[-1])
                 for d in ast.walk(agac) if isinstance(d, ast.ImportFrom) for a in d.names}
        tanimlar += [(yol, f) for f in agac.body if isinstance(f, ast.FunctionDef | ast.AsyncFunctionDef)]
        yigin: list[tuple[ast.AST, tuple[ast.AST, ...]]] = [(agac, ())]
        while yigin:
            d, ustler = yigin.pop()
            if isinstance(d, ast.Call):
                n = A.adi(d.func)
                if isinstance(d.func, ast.Name):
                    cagrilar[(*gelen[n], None) if n in gelen else (n, "", yol)].append((d, ustler))
                elif isinstance(d.func, ast.Attribute):
                    cagrilar[n, A.adi(d.func.value), None].append((d, ustler))
            yigin += [(c, (*ustler, d)) for c in ast.iter_child_nodes(d)]
    s = []
    for yol, f in tanimlar:
        if not A.sozcuk(f.name) or f.name.startswith(("test", "__")) or (f.end_lineno or 0) - f.lineno > EN_COK_SATIR:
            continue
        yerler = [(c, u) for c, u in (*cagrilar[f.name, "", yol], *cagrilar[f.name, yol.stem, None]) if f not in u]
        dis = [k for c, u in yerler[:A.EN_COK_YER] for k in A.cagri_kaniti(c, list(u), f.name)[0]]
        dis += [("girdi adı", x.arg) for x in f.args.args if A.sozcuk(x.arg) and not A.adi_tasiyor(x.arg, f.name)]
        x = satir(proje, yol, f, dis, len(yerler))
        x.paket, x.yer = kok.name, f"{kok.name}/{yol.relative_to(kok).as_posix()}" if kok.is_dir() else kok.name
        s.append(x)
    y = yayginlik(s)
    for x in s:
        x.yaygin = {w: y[w] for w in x.deger if w in y}
    return random.Random(3).sample(s, EN_COK_PAKETTEN) if len(s) > EN_COK_PAKETTEN else s


def yayginlik(satirlar: list[Satir]) -> dict[str, float]:
    """Her fonksiyonun çevresinde geçen sözcük (``test``, ``self``) hiçbirini anlatmaz."""
    say = Counter(w for x in satirlar for w in {s for k, ad in x.kanitlar if k in DIS for s in A.sozcuk(ad)})
    return {w: n / len(satirlar) for w, n in say.items()}


# --- öğrenme ---------------------------------------------------------------------------------------------------

def tutar(a: str, adlar: Iterable[str]) -> bool:
    """Aynı sözcük ya da ilk beş harfi ortak iki sözcük (merge/merged)."""
    return any(a == b or (min(len(a), len(b)) >= 5 and a[:5] == b[:5]) for b in adlar)


def _ipuclari(x: Satir) -> set[str]:
    return x.ozellik | {"ç:" + s for kaynak, ad in x.kanitlar if kaynak in DIS[:-1] for s in A.sozcuk(ad)}


@dataclass
class Ag:
    """Bir gizli katmanlı ağ: adayın ölçülerinden tek puan. ``w1[j]``: j. ölçünün gizli birimlere ağırlığı."""
    orta: list[float]
    olcek: list[float]
    w1: list[list[float]]
    b1: list[float]
    w2: list[float]

    def gizli(self, v: list[float]) -> list[float]:
        h = self.b1
        for x, w in zip(v, self.w1, strict=True):
            h = [a + x * c for a, c in zip(h, w, strict=True)]
        return h

    def olcekle(self, v: list[float]) -> list[float]:
        return [(x - m) * o for x, m, o in zip(v, self.orta, self.olcek, strict=True)]

    def cikis(self, h: list[float]) -> float:
        return sum(a * w for a, w in zip(h, self.w2, strict=True) if a > 0)

    def puan(self, v: list[float]) -> float:
        return self.cikis(self.gizli(self.olcekle(v)))


@dataclass
class Bilgi:
    """Öğrenilen: sözcüklerin sıklığı, yapı → sözcük bağları, kanıtları tartan ağ, güven oranları."""
    siklik: dict[str, float] = field(default_factory=dict)
    baglar: dict[str, dict[str, float]] = field(default_factory=dict)
    ag: Ag | None = None
    #: çağrıldığı yer biliniyor mu → [(güvenin üst sınırı, tutma oranı)]
    oranlar: dict[str, list[tuple[float, float]]] = field(default_factory=dict)
    #: çağrıldığı yer biliniyor mu → bu güvenden sonrası söylenir (1'den büyükse hiç söylenmez)
    esik: dict[str, float] = field(default_factory=dict)
    fonksiyon: int = 0
    paket: int = 0

    def _kanallar(self, x: Satir) -> tuple[dict[str, float], list[dict[str, float]]]:
        toplam: dict[str, float] = defaultdict(float)
        ayri: list[dict[str, float]] = [defaultdict(float) for _ in KANALLAR]
        for i in sorted(_ipuclari(x)):
            k = next((ayri[n] for n, on in enumerate(KANALLAR) if i.startswith(on)), None)
            for w, v in self.baglar.get(i, {}).items():
                toplam[w] += v
                if k is not None:
                    k[w] += v
        return {w: self.siklik[w] + v for w, v in toplam.items()}, ayri

    def yapidan(self, x: Satir) -> dict[str, float]:
        """Yapıya bakınca hangi sözcük ne kadar beklenir (log oran)."""
        return self._kanallar(x)[0]

    def adaylar(self, x: Satir) -> Aday:
        """Her aday sözcüğün ölçüleri: hangi kanıtta kaç kez, adın neresinde, ne kadar bu fonksiyona özgü."""
        yapi, kanallar = self._kanallar(x)
        en, enler = max(yapi.values(), default=0.0), [max(k.values(), default=0.0) for k in kanallar]
        ust = set(sorted(yapi, key=lambda w: (-yapi[w], w))[:12])
        say = Counter((s, kaynak) for kaynak, ad in x.kanitlar for s in set(A.sozcuk(ad)))
        cevre = {s for s, _ in say}
        adlar = {k: [p for kk, ad in x.kanitlar if kk == k and (p := A.sozcuk(ad))] for k in ORANLI}
        r = {}
        for w in sorted(cevre | ust):
            v = [math.log1p(say[w, k]) for k in KAYNAKLAR] + [float(say[w, k] > 0) for k in KAYNAKLAR]
            v += [x.deger.get(w, 0.0), float(sum(say[w, k] > 0 for k in KAYNAKLAR)), self.siklik.get(w, -10.0) / 5,
                  (yapi[w] - en) / 5 if w in yapi else -3.0, yapi.get(w, 0.0) / 10, float(w in yapi), float(w in ust),
                  float(w in cevre), float(w in cevre and w in yapi)]
            v.append(-math.log(x.yaygin.get(w, 0.0) + 0.001) / 5)
            for k in ORANLI:
                n, gecen = max(1, len(adlar[k])), [p for p in adlar[k] if w in p]
                v += [len(gecen) / n, sum(p[-1] == w for p in gecen) / n, sum(1 / len(p) for p in gecen) / n,
                      len({tuple(p) for p in gecen}) / 4]
            v += [min(len(w), 12) / 10, math.log1p(x.cagri) / 3]
            for k_, e in zip(kanallar, enler, strict=True):
                v += [k_.get(w, 0.0) / 5, (k_.get(w, 0.0) - e) / 5]
            r[w] = v
        return r

    def sirala(self, x: Satir) -> list[tuple[str, float]]:
        """Sözcükler ve payları (toplamı 1), en olasıdan aza."""
        puan = {w: self.ag.puan(v) for w, v in self.adaylar(x).items()} if self.ag else {}
        if not puan:
            return []
        en = max(puan.values())
        us = {w: math.exp(p - en) for w, p in puan.items()}
        top = sum(us.values())
        return sorted(((w, p / top) for w, p in us.items()), key=lambda t: (-t[1], t[0]))

    def oran(self, x: Satir, sira: list[tuple[str, float]]) -> float:
        """Bu güvendeki tahminlerin, öğrenirken ayrılmış fonksiyonlarda kaçta kaçı tuttu (ilk üç sözcük)."""
        g = sum(p for _, p in sira[:3])
        dilimler = self.oranlar.get(str(x.cagri > 0), [])
        return next((o for sinir, o in dilimler if g <= sinir), dilimler[-1][1] if dilimler else 0.0)

    def soyler(self, x: Satir, sira: list[tuple[str, float]]) -> bool:
        """Bu güvende söylenenlerin en az ``HEDEF`` kadarı ayrılmış fonksiyonlarda tuttu mu?"""
        return sum(p for _, p in sira[:3]) >= self.esik.get(str(x.cagri > 0), 2.0)

    def yaz(self, yol: Path) -> None:
        yol.parent.mkdir(parents=True, exist_ok=True)
        yazi = json.dumps({"surum": 2, **asdict(self)}, ensure_ascii=False)
        yol.write_text(yazi, encoding="utf-8", errors="ignore")

    @classmethod
    def ac(cls, yol: Path) -> Bilgi | None:
        """Kayıtlı bilgi; yoksa ya da okunamıyorsa hiçbir şey."""
        try:
            d: dict[str, Any] = json.loads(yol.read_text(encoding="utf-8"))
            if d.pop("surum") != 2 or len(d["ag"]["w1"]) != OLCU:
                return None
            return cls(**{**d, "ag": Ag(**d["ag"])})
        except (OSError, ValueError, KeyError, TypeError):
            return None


def _say(satirlar: list[Satir], b: Bilgi) -> None:
    """Sayımlar: hangi ipucu hangi ad sözcüğüyle beklenenden sık geliyor."""
    paketler: dict[str, set[str]] = defaultdict(set)
    sayi: Counter[str] = Counter()
    ipucu: Counter[str] = Counter()
    birlikte: dict[str, Counter[str]] = defaultdict(Counter)
    for x in satirlar:
        for w in x.adlar:
            sayi[w] += 1
            paketler[w].add(x.paket)
    bilinen = {w for w in sayi if sayi[w] >= EN_AZ_GORULEN and len(paketler[w]) >= 2}
    for x in satirlar:
        i = _ipuclari(x)
        ipucu.update(i)
        for w in x.adlar & bilinen:
            birlikte[w].update(i)
    n = len(satirlar)
    b.siklik = {w: math.log(sayi[w] / n) for w in sorted(bilinen)}
    b.baglar = {}
    for w in sorted(bilinen):
        for ad, k in birlikte[w].items():
            if k >= 2 and ipucu[ad] >= 5:
                pay = ipucu[ad] / n
                if (v := math.log((k + 3 * pay) / (sayi[w] + 3) / pay)) > 0.3:
                    b.baglar.setdefault(ad, {})[w] = round(v, 2)


def _ornekler(satirlar: list[Satir], b: Bilgi) -> list[list[tuple[list[float], bool]]]:
    """Alıştırma: her fonksiyonun adayları ve hangisinin gizli ada uyduğu."""
    s = [[(v, tutar(w, x.adlar)) for w, v in b.adaylar(x).items()] for x in satirlar]
    return [o for o in s if any(t for _, t in o)]


def _sinirla(ornekler: list[Any], zar: random.Random) -> list[Any]:
    return zar.sample(ornekler, EN_COK_ALISTIRMA) if len(ornekler) > EN_COK_ALISTIRMA else ornekler


def _agi_egit(ornekler: list[list[tuple[list[float], bool]]], tur: int = 8, hiz: float = 0.004, boy: int = 64) -> Ag:
    """Doğru adayların toplam payını büyütür (Adam). Payı çok küçük adaylar o adımda atlanır."""
    zar = random.Random(0)
    n = len(ornekler[0][0][0])
    say = sum(map(len, ornekler))
    toplam, kare = [0.0] * n, [0.0] * n
    for o in ornekler:
        for v, _ in o:
            toplam = [a + x for a, x in zip(toplam, v, strict=True)]
            kare = [a + x * x for a, x in zip(kare, v, strict=True)]
    orta = [a / say for a in toplam]
    ag = Ag(orta, [1 / (math.sqrt(max(k / say - m * m, 0.0)) + 0.001) for k, m in zip(kare, orta, strict=True)],
            [[zar.gauss(0, 0.1) for _ in range(BIRIM)] for _ in range(n)], [0.05] * BIRIM,
            [zar.gauss(0, 0.2) for _ in range(BIRIM)])
    veri = [[(ag.olcekle(v), t) for v, t in o] for o in ornekler]
    satir_ = [*ag.w1, ag.b1, ag.w2]
    ort, var = ([[0.0] * BIRIM for _ in satir_] for _ in range(2))
    adim = 0
    for _ in range(tur):
        zar.shuffle(veri)
        for bas in range(0, len(veri), boy):
            egim = [[0.0] * BIRIM for _ in satir_]
            parti = veri[bas:bas + boy]
            for o in parti:
                h = [ag.gizli(v) for v, _ in o]
                z = [ag.cikis(g) for g in h]
                en = max(z)
                us = [math.exp(q - en) for q in z]
                top, dogru = sum(us), sum(u for u, (_, t) in zip(us, o, strict=True) if t)
                for g, u, (v, t) in zip(h, us, o, strict=True):
                    fark = (u / top - (u / dogru if t else 0.0)) / len(parti)
                    if abs(fark) * len(parti) < 1e-3:
                        continue
                    geri = [fark * w if a > 0 else 0.0 for a, w in zip(g, ag.w2, strict=True)]
                    egim[n + 1] = [e + fark * a if a > 0 else e for e, a in zip(egim[n + 1], g, strict=True)]
                    egim[n] = [e + q for e, q in zip(egim[n], geri, strict=True)]
                    for j, x in enumerate(v):
                        egim[j] = [e + x * q for e, q in zip(egim[j], geri, strict=True)]
            adim += 1
            d1, d2 = 1 - 0.9 ** adim, 1 - 0.999 ** adim
            for i, (w, e) in enumerate(zip(satir_, egim, strict=True)):
                ort[i] = [0.9 * a + 0.1 * b for a, b in zip(ort[i], e, strict=True)]
                var[i] = [0.999 * a + 0.001 * b * b for a, b in zip(var[i], e, strict=True)]
                w[:] = [a - hiz * (m / d1 / (math.sqrt(k / d2) + 1e-8) + 0.01 * a)
                        for a, m, k in zip(w, ort[i], var[i], strict=True)]
    for w in (ag.orta, ag.olcek, *satir_):
        w[:] = [round(q, 5) for q in w]
    return ag


def _denetle(satirlar: list[Satir], b: Bilgi) -> list[tuple[bool, float, bool]]:
    """Her fonksiyon için: çağrıldığı yer belli mi, tahminin güveni, ilk üç sözcük tuttu mu."""
    return [(x.cagri > 0, sum(p for _, p in sira[:3]), any(tutar(w, x.adlar) for w, _ in sira[:3]))
            for x in satirlar if (sira := b.sirala(x))]


def _oranla(sonuclar: Iterable[tuple[bool, float, bool]], b: Bilgi) -> None:
    b.oranlar, b.esik = {}, {}
    sonuclar = list(sonuclar)
    for var in (True, False):
        s = sorted((g, t) for v, g, t in sonuclar if v == var)
        boy = len(s) // DILIM
        if boy:
            dilim: list[list[tuple[float, bool]]] = []
            for i in range(DILIM):
                dilim.append(s[i * boy:(i + 1) * boy if i < DILIM - 1 else None])
                # güven artarken tutma azalmaz; azalıyorsa aradaki fark rastlantıdır, dilimler birleşir
                while len(dilim) > 1 and _pay(dilim[-1]) < _pay(dilim[-2]):
                    dilim[-2:] = [dilim[-2] + dilim[-1]]
            b.oranlar[str(var)] = [(d[-1][0], round(_pay(d), 3)) for d in dilim]
            b.esik[str(var)] = _esik(s)


def _esik(s: list[tuple[float, bool]], en_az: int = 40) -> float:
    """Üstündekilerin en az ``HEDEF`` kadarı tutan en düşük güven. Az örnekle şans olmasın diye pay bırakır."""
    esik, tutan = 2.0, 0
    for i, (g, t) in enumerate(reversed(s), 1):
        tutan += t
        pay = tutan / i
        if i >= en_az and pay - math.sqrt(pay * (1 - pay) / i) >= HEDEF:
            esik = g
    return esik


def _pay(d: list[tuple[float, bool]]) -> float:
    return sum(t for _, t in d) / len(d)


def _dengeli(satirlar: list[Satir], zar: random.Random, paketten: int = 200) -> list[Satir]:
    """Her paketten en çok ``paketten`` fonksiyon: ölçüyü birkaç büyük paket belirlemesin."""
    ayri: dict[str, list[Satir]] = defaultdict(list)
    for x in satirlar:
        ayri[x.paket].append(x)
    return [x for v in ayri.values() for x in zar.sample(v, min(paketten, len(v)))]



def _capraz(satirlar: list[Satir], paketten: int) -> Bilgi:
    """Paketlerin yarısının sayımlarıyla öbür yarısı sorulur, sonra tersi: ağ, ezberlenmiş adla çalışmaz."""
    yari = _kumele(satirlar, 2)
    zar, b = random.Random(1), Bilgi()
    ornekler = []
    for say, sor in ((0, 1), (1, 0)):
        _say(yari[say], b)
        ornekler += _ornekler(_dengeli(yari[sor], zar, paketten), b)
    if ornekler:
        b.ag = _agi_egit(_sinirla(ornekler, zar))
    _say(satirlar, b)
    return b


def _kumele(satirlar: list[Satir], n: int) -> list[list[Satir]]:
    """Paketleri bölmeden ``n`` küme. Sıra, adın özetinden gelir; alfabe ya da büyüklük karışmaz."""
    adlar = sorted({x.paket for x in satirlar}, key=lambda p: hashlib.md5(p.encode(), usedforsecurity=False).hexdigest())
    kume = {p: i % n for i, p in enumerate(adlar)}
    return [[x for x in satirlar if kume[x.paket] == i] for i in range(n)]


def _kat(is_: tuple[list[Satir], list[Satir], int]) -> list[tuple[bool, float, bool]]:
    ogrenilen, sorulan, paketten = is_
    return _denetle(_dengeli(sorulan, random.Random(2)), _capraz(ogrenilen, paketten))


def ogren(satirlar: list[Satir], paketten: int = 250, isci: int = 1) -> Bilgi:
    """Güven üç turda ölçülür: her turda paketlerin üçte biri hiç gösterilmez. Sonra hepsinden öğrenilir."""
    from concurrent.futures import ProcessPoolExecutor
    from itertools import chain

    kume = _kumele(satirlar, 3)
    isler = [([x for j, k in enumerate(kume) if j != i for x in k], kume[i], paketten) for i in range(3)]
    if isci > 1:
        with ProcessPoolExecutor(min(4, isci)) as havuz:
            son = havuz.submit(_capraz, satirlar, paketten)
            sonuclar = list(chain.from_iterable(havuz.map(_kat, isler)))
            b = son.result()
    else:
        sonuclar, b = list(chain.from_iterable(map(_kat, isler))), _capraz(satirlar, paketten)
    b.fonksiyon, b.paket = len(satirlar), len({x.paket for x in satirlar})
    _oranla(sonuclar, b)
    return b


# --- kullanma --------------------------------------------------------------------------------------------------

def paketler() -> list[Path]:
    """Bu bilgisayardaki Python'un kendi kitaplığı ve kurulu paketler."""
    kok = Path(sysconfig.get_paths()["stdlib"])
    site = Path(sysconfig.get_paths()["purelib"])
    y = [p for k in dict.fromkeys((kok, site)) if k.is_dir() for p in sorted(k.iterdir())
         if p.is_dir() and p != site and not p.name.startswith("__") and "-info" not in p.name]
    return [p for p in y if next(p.rglob("*.py"), None)]


def isci_sayisi() -> int:
    """Bilgisayarı boğmayacak kadar süreç: işlemcinin yarısı, en çok dört."""
    return max(1, min(4, (os.cpu_count() or 2) // 2))


def topla(yollar: list[Path], isci: int = 0) -> Iterator[list[Satir]]:
    """Paketleri ayrı süreçlerde okur; biri okunamazsa ötekiler sürer."""
    from concurrent.futures import ProcessPoolExecutor, as_completed
    isci = isci or isci_sayisi()
    with ProcessPoolExecutor(isci) as havuz:
        for i in as_completed([havuz.submit(oku, y) for y in yollar]):
            try:
                yield i.result()
            except Exception:  # bozuk ya da çok derin bir paket öğrenmeyi durdurmaz
                yield []


def main(args: list[str]) -> int:
    """python -m dal.kod amac-ogren [KLASÖR...]: adı belli fonksiyonlardan amaç adlandırmayı öğrenir."""
    t = time.time()
    yollar = [Path(a).resolve() for a in args] or paketler()
    if eksik := [str(y) for y in yollar if not y.exists()]:
        print(f"Bulunamadı: {', '.join(eksik)}")
        return 2
    print(f"{len(yollar)} paket okunuyor (kod çalıştırılmaz, bilgisayardan çıkmaz)...", flush=True)
    satirlar = sorted((x for s in topla(yollar) for x in s), key=lambda x: (x.yer, x.ad))
    print(f"{len(satirlar)} fonksiyon okundu, öğreniyorum...", flush=True)
    b = ogren(satirlar, isci=isci_sayisi())
    if not b.ag or not b.oranlar:
        print("Öğrenmeye yetecek kadar fonksiyon bulamadım; bir şey kaydetmedim.")
        return 1
    b.yaz(varsayilan())
    print(f"{b.fonksiyon} fonksiyondan {len(b.siklik)} ad sözcüğü öğrendim ({time.time() - t:.0f} sn).\n{varsayilan()}")
    return 0
