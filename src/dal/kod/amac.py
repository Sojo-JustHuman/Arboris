"""Ne işe yarıyor: bir fonksiyonun amacını, çağrıldığı yerlerden kanıtıyla çıkarır.

``kod.gozlem`` fonksiyonun ne yaptığını bulur; bu, amacı her zaman belirlemez: ``(a + b) / 2`` not
ortalaması da orta nokta da olabilir. Farkı çevresi söyler. Burada fonksiyonun **kendi adı ve
açıklaması kullanılmaz**; bakılanlar:

* sonucun konduğu ad (``ortalama = f(...)``), sonucun verildiği girdinin adı, yanındaki yazı,
* girdi olarak verilenlerin adları ve fonksiyonun kendi girdi adları,
* çağıran fonksiyonun adı ve sonuçla sonra ne yapıldığı (karşılaştırma, koşul, yazdırma).

Projede her yerde geçen sözcük (``x``, ``data``) az, seyrek sözcük çok şey söyler; bu, projenin kendi
adlarından ölçülür, liste yazılmaz. Sonuç kanıt değil çıkarımdır: birbirinden bağımsız iki kaynak aynı
sözcüğü söylüyorsa "iki kaynaklı", tek kaynak varsa "tek kaynaklı", hiç yoksa "belirsiz" denir.

Ağırlıklar 178 alıştırma fonksiyonunda ölçülerek seçildi. Yorumlar ve izlenen işlemlerin adları da denendi,
sonucu iyileştirmedi, bırakıldı.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: kod.amac_ogren
    Kullananlar: kod.amac_ogren, kod.gozlem
"""

from __future__ import annotations

import ast
import math
import re
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dal.kod.amac_ogren import Bilgi

GUCLU, ZAYIF, BELIRSIZ, OGRENILEN = "iki kaynaklı", "tek kaynaklı", "belirsiz", "emin olduğum"
YAPI = "böyle yapılı fonksiyonlara verilen ad"
#: kaynağın ne kadar söz sahibi olduğu; sonuca verilen ad en doğrudan kanıttır
AGIRLIK = {"sonucun adı": 5.0, "sonucun yanındaki yazı": 1.5, "çağıran": 1.0, "verilen": 1.0, "girdi adı": 0.7}
#: verilenin adı ile girdinin adı çoğu kez aynı kişinin aynı sözüdür; tek kaynak sayılır
BIR_SAYILAN = {"girdi adı": "verilen"}
EN_COK_YER = 30
DISARIDAN = {"sonucun adı", "çağıran", "verilen", "sonucun yanındaki yazı"}
_Fonk = (ast.FunctionDef, ast.AsyncFunctionDef)


@dataclass(frozen=True)
class Kanit:
    kaynak: str  # AGIRLIK anahtarı
    ad: str
    yer: str  # "dosya:satır"


@dataclass
class Amac:
    sozcukler: list[str] = field(default_factory=list)  # en çok şey söyleyenden aza
    ad: str = ""  # amacı en iyi anlatan, kodda geçen ad
    guven: str = BELIRSIZ
    kanitlar: list[Kanit] = field(default_factory=list)
    kullanim: list[str] = field(default_factory=list)  # sonuçla ne yapılıyor
    cagri: int = 0
    oran: float = 0.0  # benzer güvendeki denemelerin kaçta kaçı tuttu (öğrenilmişse)

    @property
    def aciklama(self) -> str:
        if self.guven == BELIRSIZ and not self.oran:
            return "Ne işe yaradığı: belirsiz. " + (
                "Çağrıldığı yer bulamadım." if not self.cagri else f"{self.cagri} yerde çağrılıyor ama çevresi amacını söylemiyor.")
        s = [f"Ne işe yaradığı ({self.guven} tahmin): {' '.join(sozcuk(self.ad))}."]
        if self.guven == BELIRSIZ:
            s = ["Ne işe yaradığı: belirsiz, emin değilim." + ("" if self.cagri else " Çağrıldığı yer bulamadım."),
                 f"- en yakın tahminim: {' '.join(sozcuk(self.ad))}"]
        if self.oran:
            s.append(f"- öne çıkan sözcükler: {', '.join(self.sozcukler[:3])}")
        gorulen: set[tuple[str, str]] = set()
        for k in self.kanitlar:
            if (k.kaynak, k.ad) not in gorulen and len(gorulen) < 6:
                gorulen.add((k.kaynak, k.ad))
                s.append(f"- {k.kaynak}: `{k.ad[:60]}` ({k.yer})")
        s += [f"- sonuçla: {x}" for x in self.kullanim[:3]]
        return "\n".join([*s, "Bu bir tahmindir; " + (f"bu güvendeki denemelerin 100'de {self.oran * 100:.0f} kadarı tuttu."
                                               if self.oran else "ölçümde yaklaşık yarısı tuttu.")])


def sozcuk(ad: str) -> list[str]:
    """not_ortalamasi, notOrtalamasi → [not, ortalamasi]. Tek harf ve sayı bir şey söylemez."""
    ad = re.sub(r"([a-zçğıöşü0-9])([A-ZÇĞİÖŞÜ])", r"\1 \2", ad)
    return [p for p in re.split(r"[\W_\d]+", ad.replace("İ", "i").lower()) if len(p) > 1]


def adi(d: ast.AST | None) -> str:
    """Bir ifadenin kodda taşıdığı ad: x, y.x, y["x"], f(...) → x / f."""
    match d:
        case ast.Name(id=ad) | ast.Attribute(attr=ad):
            return ad
        case ast.Subscript(slice=ast.Constant(value=str(ad))):
            return ad
        case ast.Subscript(value=v) | ast.Starred(value=v) | ast.Await(value=v):
            return adi(v)
        case ast.Call(func=f):
            return adi(f)
    return ""


class Proje:
    """Bir klasördeki (ya da tek dosyadaki) Python kodu. Çalıştırılmaz, okunur."""

    def __init__(self, kok: Path) -> None:
        self.kok = kok
        self.yazilar: dict[Path, str] = {}
        for yol in [kok] if kok.is_file() else sorted(kok.rglob("*.py")):
            try:
                self.yazilar[yol] = yol.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
        self._agaclar: dict[Path, ast.Module | None] = {}
        #: sözcük → kaç dosyada geçiyor
        self.siklik = Counter(s for y in self.yazilar.values() for s in {p for ad in set(re.findall(r"[^\W\d]\w*", y))
                                                                         for p in sozcuk(ad)})

    @cached_property
    def yayginlik(self) -> dict[str, float]:
        """Sözcük → projedeki fonksiyonların kaçta kaçının çevresinde geçiyor."""
        from dal.kod.amac_ogren import oku, yayginlik
        return yayginlik(oku(self.kok))

    def agac(self, yol: Path) -> ast.Module | None:
        if yol not in self._agaclar:
            try:
                self._agaclar[yol] = ast.parse(self.yazilar[yol])
            except (SyntaxError, ValueError, RecursionError):
                self._agaclar[yol] = None
        return self._agaclar[yol]

    def deger(self, s: str) -> float:
        """Sözcüğün ne kadar şey söylediği: her dosyada geçen 0'a yakın, seyrek olan yüksek."""
        return math.log((len(self.yazilar) + 1) / (self.siklik[s] + 0.5)) + 0.1

    def cagrilar(self, ad: str, dosya: Path) -> Iterator[tuple[Path, ast.Call, list[ast.AST]]]:
        """Fonksiyonun çağrıları ve her birinin dıştan içe üst düğümleri.

        Aynı dosyada adıyla; başka dosyada ancak o dosyadan içe aktarıldıysa sayılır."""
        for yol, yazi in self.yazilar.items():
            if ad not in yazi or (agac := self.agac(yol)) is None:
                continue
            adlar, moduller = ({ad}, set[str]()) if yol == dosya else _ice_aktarilan(agac, ad, dosya.stem)
            if not adlar and not moduller:
                continue
            yigin: list[tuple[ast.AST, list[ast.AST]]] = [(agac, [])]
            while yigin:
                d, ustler = yigin.pop()
                if isinstance(d, ast.Call):
                    f = d.func
                    if (isinstance(f, ast.Name) and f.id in adlar) or (
                            isinstance(f, ast.Attribute) and f.attr == ad and adi(f.value) in moduller):
                        yield yol, d, ustler
                if isinstance(d, _Fonk) and d.name == ad and yol == dosya:
                    continue  # kendini çağırması çevre değildir
                yigin += [(c, [*ustler, d]) for c in reversed(list(ast.iter_child_nodes(d)))]


def _ice_aktarilan(agac: ast.Module, ad: str, modul: str) -> tuple[set[str], set[str]]:
    """(fonksiyonun bu dosyadaki adları, içinde bulunduğu modülün bu dosyadaki adları)"""
    adlar, moduller = set(), set()
    for d in ast.walk(agac):
        if isinstance(d, ast.ImportFrom):
            for a in d.names:
                if a.name == ad and (d.module or "").split(".")[-1] == modul:
                    adlar.add(a.asname or ad)
                elif a.name == modul:
                    moduller.add(a.asname or modul)
        elif isinstance(d, ast.Import):
            moduller |= {a.asname or modul for a in d.names if a.name.split(".")[-1] == modul}
    return adlar, moduller


def _yazilar(d: ast.AST) -> str:
    return " ".join(x.value for x in ast.walk(d) if isinstance(x, ast.Constant) and isinstance(x.value, str))


def _sonuc(cagri: ast.Call, ustler: list[ast.AST]) -> tuple[str, str, str]:
    """(sonucun konduğu ad, yanındaki yazı, sonuçla ne yapıldığı)"""
    ic: ast.AST = cagri
    for u in reversed(ustler):
        match u:
            case ast.Assign(targets=[h, *_]) if ic is u.value:
                return adi(h), "", ""
            case (ast.AnnAssign(target=h) | ast.AugAssign(target=h) | ast.NamedExpr(target=h)) if ic is u.value:
                return adi(h), "", ""
            case ast.keyword(arg=str(ad)):
                return ad, "", ""
            case ast.Dict(keys=ks, values=vs) if ic in vs:
                k = ks[vs.index(ic)]
                return (k.value if isinstance(k, ast.Constant) and isinstance(k.value, str) else adi(k)), "", ""
            case ast.Compare():
                return "", _yazilar(u), f"`{ast.unparse(u).replace(ast.unparse(cagri), 'sonuç')[:80]}` diye karşılaştırılıyor"
            case ast.If(test=t) | ast.IfExp(test=t) | ast.While(test=t) if ic is t:
                return "", "", "koşul olarak kullanılıyor"
            case ast.JoinedStr():
                return "", _yazilar(u), "yazının içine konuyor"
            case ast.Call() if ic is not u.func:
                return "", _yazilar(u) if adi(u.func) == "print" else "", f"`{adi(u.func)}` fonksiyonuna veriliyor"
            case ast.Return():
                return "", "", "olduğu gibi döndürülüyor"
            case ast.stmt():
                return "", "", ""
        ic = u
    return "", "", ""


def _adsiz(yazi: str, ad: str) -> str:
    """Fonksiyonun adı yazıda geçiyorsa çıkarılır: ad kanıt sayılmaz."""
    return re.sub(rf"\b{re.escape(ad)}\b", " ", yazi)


def birlikte(a: Amac, benzer: str) -> str:
    """Ne yaptığı (hazır bir fonksiyonla aynı iş) ile neye uygulandığını tek cümlede söyler; ikisi de yoksa boş."""
    verilen = Counter(k.ad for k in a.kanitlar if k.kaynak == "verilen" and sozcuk(k.ad)).most_common(1)
    if not benzer or not verilen:
        return ""
    sonuc = Counter(k.ad for k in a.kanitlar if k.kaynak == "sonucun adı" and sozcuk(k.ad)).most_common(1)
    return f"İkisi birlikte: `{verilen[0][0]}` için `{benzer}` işini yapıyor" + (
        f", çıkana `{sonuc[0][0]}` deniyor." if sonuc else ".")


def adi_tasiyor(x: str, ad: str) -> bool:
    """``take`` için ``test_take`` gibi adlar çevre değil, adın kendisidir."""
    aranan = sozcuk(ad)
    s = sozcuk(x)
    return x == ad or (bool(aranan) and any(s[i:i + len(aranan)] == aranan for i in range(len(s))))


def cagri_kaniti(c: ast.Call, ustler: list[ast.AST], ad: str) -> tuple[list[tuple[str, str]], str]:
    """Bir çağrının söyledikleri: [(kaynak, ad)] ve sonuçla ne yapıldığı."""
    sonuc, yazi, kullanim = _sonuc(c, ustler)
    cagiran = next((u.name for u in reversed(ustler) if isinstance(u, _Fonk)), "")
    hepsi = [("sonucun adı", sonuc), ("sonucun yanındaki yazı", _adsiz(yazi, ad)), ("çağıran", cagiran),
             *(("verilen", adi(g)) for g in c.args), *(("verilen", k.arg or "") for k in c.keywords)]
    return [(kaynak, x) for kaynak, x in hepsi if x and not adi_tasiyor(x, ad)], kullanim


def cikar(proje: Proje, dosya: Path, ad: str, bilgi: Bilgi | None = None) -> Amac:
    """``dosya``daki ``ad`` fonksiyonunun amacını çevresinden çıkarır. Adın kendisi kanıt sayılmaz.
    ``bilgi`` (``kod.amac_ogren``) varsa yapısından bildikleriyle çevresini birlikte tartar."""
    a = Amac()
    agac = proje.agac(dosya)
    tanim = next((d for d in ast.walk(agac) if isinstance(d, _Fonk) and d.name == ad), None) if agac else None
    if tanim is None:
        return a

    def yer(yol: Path, satir: int) -> str:
        return f"{yol.relative_to(proje.kok).as_posix() if yol != proje.kok else yol.name}:{satir}"

    for yol, c, ustler in proje.cagrilar(ad, dosya):
        a.cagri += 1
        if a.cagri > EN_COK_YER:
            continue
        kanit, kullanim = cagri_kaniti(c, ustler, ad)
        a.kanitlar += [Kanit(kaynak, x, yer(yol, c.lineno)) for kaynak, x in kanit]
        if kullanim and kullanim not in a.kullanim:
            a.kullanim.append(kullanim)
    a.kanitlar += [Kanit("girdi adı", x.arg, yer(dosya, tanim.lineno)) for x in tanim.args.args
                   if sozcuk(x.arg) and not adi_tasiyor(x.arg, ad)]
    _tart(a, proje)
    if bilgi:
        _ogrenilenle(a, proje, dosya, tanim, bilgi)
    return a


def _ogrenilenle(a: Amac, proje: Proje, dosya: Path, tanim: ast.FunctionDef | ast.AsyncFunctionDef, bilgi: Bilgi) -> None:
    from dal.kod.amac_ogren import satir

    x = satir(proje, dosya, tanim, [(k.kaynak, k.ad) for k in a.kanitlar], a.cagri)
    x.yaygin = proje.yayginlik
    sira = bilgi.sirala(x)
    a.oran = bilgi.oran(x, sira)
    a.sozcukler = [s for s, _ in sira]
    a.guven = OGRENILEN if bilgi.soyler(x, sira) else BELIRSIZ
    if not sira:
        return
    pay = dict(sira)
    yer = f"{dosya.relative_to(proje.kok).as_posix() if dosya != proje.kok else dosya.name}:{tanim.lineno}"
    a.kanitlar += [Kanit(k, ad, yer) for k, ad in x.kanitlar[len(a.kanitlar):]]
    yapi = bilgi.yapidan(x)
    cevrede = {s for k in a.kanitlar for s in sozcuk(k.ad)}
    a.kanitlar += [Kanit(YAPI, s, yer) for s in a.sozcukler[:3] if s in yapi and s not in cevrede]

    def ad_puani(k: Kanit) -> float:
        p = sozcuk(k.ad)
        return sum(pay.get(s, 0.0) for s in p) / len(p) ** 0.5 if p else 0.0
    # başlık önce dışarıdan gelen addan seçilir: içerideki kısa bir ad (``en``) amacı anlatmaz
    a.kanitlar.sort(key=lambda k: (k.kaynak in DISARIDAN and ad_puani(k) > 0, ad_puani(k)), reverse=True)
    a.ad = a.kanitlar[0].ad


def _tart(a: Amac, proje: Proje) -> None:
    """Sözcükleri tartar: kaynağın sözü × sözcüğün seyrekliği. Aynı kaynağın tekrarı az ekler."""
    sayi: Counter[tuple[str, str]] = Counter((s, k.kaynak) for k in a.kanitlar for s in set(sozcuk(k.ad)))
    puan: dict[str, float] = {}
    kaynaklar: dict[str, set[str]] = {}
    for (s, kaynak), n in sayi.items():
        puan[s] = puan.get(s, 0.0) + AGIRLIK[kaynak] * (1 + math.log(n)) * proje.deger(s)
        kaynaklar.setdefault(s, set()).add(BIR_SAYILAN.get(kaynak, kaynak))
    a.sozcukler = sorted(puan, key=lambda s: -puan[s])
    if not a.cagri or not a.sozcukler:
        return

    def ad_puani(k: Kanit) -> float:
        p = sozcuk(k.ad)
        return AGIRLIK[k.kaynak] * sum(puan[s] for s in p) / len(p) ** 0.5 if p else 0.0
    en_iyi = max(a.kanitlar, key=ad_puani)
    a.ad = en_iyi.ad
    a.guven = GUCLU if any(len(kaynaklar[s]) > 1 for s in sozcuk(a.ad)) else ZAYIF
    a.kanitlar.sort(key=ad_puani, reverse=True)
