"""Kod açıklama: verilen Python kodunu satır satır, atlastaki kendi gözlemlerine dayanarak açıklar.

Her yapı (hazır fonksiyon, metot, işleç) atlasta aranır. Bulunursa kısa açıklaması, bir örneği,
yerinde değiştirip değiştirmediği ve **hangi hatayı verebileceği** yazılır. Bulunamazsa
"bilmiyorum" denir; tahmin edilmez. Metot adları alıcının türü bilinmeden birden çok türe uyabilir
(``pop`` hem listede hem sözlükte var); o zaman adaylar ayrı ayrı söylenir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: kod.acikla_sinavi, kod.atlas, kod.kum_havuzu, kodmodel.sinav
    Kullananlar: arayuz.sunucu, dil.__main__, dil.sohbet, internet.yardimci, kod.__main__,
        kod.cozucu, kod.gozlem, kod.ogretim, kod.olcum, kod.taslar, onegitim.soz
"""

from __future__ import annotations

import ast
import contextlib
import itertools
import threading
from dataclasses import dataclass, field
from pathlib import Path

from dal.kod.atlas import TUR_ADI, TURLER, Kavram, aciklama, ifade, katalog, kaydet, kesfet, yukle

ATLAS_YOLU = Path.home() / ".dal" / "atlas.json"
_ATLAS: dict[str, Kavram] | None = None
_KILIT = threading.Lock()  # atlas aynı anda iki kez kurulmasın
_HAZIRLIK: threading.Thread | None = None

_ISLEC = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.FloorDiv: "//", ast.Mod: "%", ast.Pow: "**"}
_DEYIM = {ast.For: "döngü (`for`)", ast.While: "döngü (`while`)", ast.If: "koşul (`if`)", ast.Return: "sonuç döndürme (`return`)",
          ast.FunctionDef: "fonksiyon tanımı (`def`)", ast.Try: "hata yakalama (`try`)", ast.With: "`with` bloğu",
          ast.ClassDef: "sınıf tanımı (`class`)", ast.Import: "içe aktarma (`import`)", ast.ImportFrom: "içe aktarma (`from … import`)"}


def _diskten(yol: Path) -> dict[str, Kavram] | None:
    """Kurulu atlas; yoksa, eski sürümse ya da dosya bozuksa None (yeniden kurulabilir bir dosyadır)."""
    try:
        return yukle(yol)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def atlas(yol: Path | None = None, sakla: bool = True) -> dict[str, Kavram]:
    """Atlas bir kez kurulur ve saklanır; sonra diskten okunur."""
    global _ATLAS
    if _ATLAS is None:
        with _KILIT:
            if _ATLAS is None:
                yol = yol or ATLAS_YOLU
                a = _diskten(yol)
                if a is None:
                    a = kesfet(katalog())
                    if sakla:
                        with contextlib.suppress(OSError):
                            kaydet(a, yol)
                _ATLAS = a
    return _ATLAS


def hazir_atlas() -> dict[str, Kavram] | None:
    """Kurulmuş atlas (diskte ya da bellekte); hazır değilse **kurmadan** None."""
    return _diskten(ATLAS_YOLU) or _ATLAS


def arka_planda_hazirla(sakla: bool = True) -> None:
    """Arboris açılırken: atlas yoksa arka planda kurulur (masaüstünde ~10 sn). Yeni kurulan bir Arboris de
    Python'un hazır yapılarını (``sum``, ``len`` …) kendi denemeleriyle böyle öğrenir."""
    global _HAZIRLIK
    if _HAZIRLIK is not None or hazir_atlas() is not None:
        return

    def kur() -> None:
        with contextlib.suppress(Exception):  # kurulamazsa Arboris atlassız da çalışır
            atlas(sakla=sakla)

    _HAZIRLIK = threading.Thread(target=kur, daemon=True, name="atlas")
    _HAZIRLIK.start()


def hazirligi_bekle(saniye: float) -> None:
    """Arka plandaki kurulum sürüyorsa en çok bu kadar bekler; sürmüyorsa hemen döner."""
    if _HAZIRLIK is not None:
        _HAZIRLIK.join(saniye)


@dataclass
class Yapi:
    gosterim: str  # koddaki hâli: "x.split(',')"
    adaylar: list[str]  # atlastaki kavram adları; boşsa bilinmiyor
    kendi: bool = False  # aynı kodda tanımlanmış fonksiyon
    alici: str = ""  # alıcının (ya da ilk girdinin) koddan çıkarılabilen türü
    sabitler: tuple[str, ...] | None = None  # alıcı dışındaki girdilerin hepsi sabitse repr'ları
    arg_sayisi: int | None = None  # çağrıdaki girdi sayısı (alıcı hariç)


_SABIT = {ast.List: "list", ast.ListComp: "list", ast.Dict: "dict", ast.DictComp: "dict", ast.Set: "set",
          ast.SetComp: "set", ast.Tuple: "tuple", ast.JoinedStr: "str"}


def tur_cikar(e: ast.AST | None, ortam: dict[str, str], a: dict[str, Kavram]) -> str:
    """İfadenin türü, yalnızca kesin bilinebildiğinde: sabitler, atlasta tek tür döndürdüğü gözlenen
    yapılar, türü bilinen değişkenler. Bilinmiyorsa boş metin (tahmin yok)."""
    if e is None:
        return ""
    if isinstance(e, ast.Constant):
        return type(e.value).__name__
    for tur, ad in _SABIT.items():
        if isinstance(e, tur):
            return ad
    if isinstance(e, ast.Name):
        return ortam.get(e.id, "")
    if isinstance(e, ast.Call):
        adaylar: list[str] = []
        if isinstance(e.func, ast.Name) and e.func.id in a:
            adaylar = [e.func.id]
        elif isinstance(e.func, ast.Attribute):
            alici = tur_cikar(e.func.value, ortam, a)
            adaylar = [k for k in a if k.endswith("." + e.func.attr) and a[k].tur == "metot"
                       and (not alici or a[k].sahip == alici)]
        donus = {t for k in adaylar for t in a[k].donusler}
        return donus.pop() if len(donus) == 1 else ""
    if isinstance(e, ast.Subscript) and tur_cikar(e.value, ortam, a) == "str":
        return "str"
    return ""


def _ortam(fonk: ast.AST, a: dict[str, Kavram]) -> list[tuple[int, str, str]]:
    """Değişken türlerinin geçmişi (satır, ad, tür): parametre ek açıklamaları ve tek hedefli atamalar,
    yazıldıkları sırayla. Bir satırda geçerli tür, o satırdan önceki son atamanınkidir."""
    gecmis: list[tuple[int, str, str]] = []
    if isinstance(fonk, ast.FunctionDef | ast.AsyncFunctionDef):
        for p in fonk.args.args:
            gecmis.append((fonk.lineno, p.arg, p.annotation.id if isinstance(p.annotation, ast.Name) else ""))
    for d in sorted((d for d in ast.walk(fonk) if isinstance(d, ast.Assign)), key=lambda d: d.lineno):
        if len(d.targets) == 1 and isinstance(d.targets[0], ast.Name):
            gecmis.append((d.lineno, d.targets[0].id, tur_cikar(d.value, _o(gecmis, d.lineno), a)))
    for dd in ast.walk(fonk):  # döngü değişkenleri ve döngü içinde yeniden atananlar: kesin değil
        if isinstance(dd, ast.For | ast.While):
            for x in ast.walk(dd):
                if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Store):
                    gecmis.append((dd.lineno, x.id, ""))
    return sorted(gecmis, key=lambda x: x[0])


def _o(gecmis: list[tuple[int, str, str]], satir: int) -> dict[str, str]:
    o: dict[str, str] = {}
    for n, ad, t in gecmis:
        if n < satir:
            o[ad] = t
    return o


@dataclass
class Satir:
    no: int
    kod: str
    deyimler: list[str] = field(default_factory=list)
    yapilar: list[Yapi] = field(default_factory=list)
    notlar: list[str] = field(default_factory=list)


@dataclass
class KodAciklamasi:
    satirlar: list[Satir]
    bilinen: int
    bilinmeyen: list[str]
    riskler: list[tuple[int, str, str]]  # (satır, yapı, hata)
    metin: str  # satır satır ayrıntılı anlatım
    ozet: str = ""  # kısa, içeriğe göre anlatım (varsayılan cevap)


def _sabitler(argumanlar: list[ast.expr], kw: list[ast.keyword]) -> tuple[str, ...] | None:
    if kw or not all(isinstance(x, ast.Constant) for x in argumanlar):
        return None
    return tuple(repr(x.value) for x in argumanlar if isinstance(x, ast.Constant))


def _yapilar(dugum: ast.AST, kaynak: str, a: dict[str, Kavram], kendi: set[str], ortam: dict[str, str],
             moduller: frozenset[str] = frozenset()) -> list[Yapi]:
    out: list[Yapi] = []
    for d in ast.walk(dugum):
        if isinstance(d, ast.stmt) and d is not dugum:
            continue  # iç deyimler kendi satırlarında anlatılır
        g = ast.get_source_segment(kaynak, d) or ""
        if isinstance(d, ast.Call):
            if isinstance(d.func, ast.Name):
                ad = d.func.id
                out.append(Yapi(g, [ad] if ad in a else [], kendi=ad in kendi,
                                alici=tur_cikar(d.args[0], ortam, a) if d.args else "",
                                sabitler=_sabitler(d.args[1:], d.keywords) if d.args else None,
                                arg_sayisi=len(d.args)))
            elif isinstance(d.func, ast.Attribute):
                m = d.func.attr
                if isinstance(d.func.value, ast.Name) and d.func.value.id in moduller:
                    out.append(Yapi(g, []))  # os.remove gibi modül fonksiyonu: atlas metotlarıyla karıştırma
                    continue
                alici = tur_cikar(d.func.value, ortam, a)
                adaylar = [k for k in a if k.endswith("." + m) and a[k].tur == "metot"]
                if alici and any(a[k].sahip == alici for k in adaylar):
                    adaylar = [k for k in adaylar if a[k].sahip == alici]
                out.append(Yapi(g, adaylar, alici=alici, sabitler=_sabitler(d.args, d.keywords), arg_sayisi=len(d.args)))
        elif isinstance(d, ast.BinOp) and type(d.op) in _ISLEC:
            out.append(Yapi(g, [_ISLEC[type(d.op)]] if _ISLEC[type(d.op)] in a else [],
                            alici=tur_cikar(d.left, ortam, a), sabitler=_sabitler([d.right], [])))
        elif isinstance(d, ast.Subscript) and isinstance(d.ctx, ast.Load) and not isinstance(d.slice, ast.Slice):
            out.append(Yapi(g, ["[]"] if "[]" in a else [], alici=tur_cikar(d.value, ortam, a)))
        elif isinstance(d, ast.Compare) and any(isinstance(o, ast.In | ast.NotIn) for o in d.ops):
            out.append(Yapi(g, ["in"] if "in" in a else []))
    # içteki yapı önce anlatılsın: metin.strip().split() için önce strip
    return sorted(out, key=lambda y: len(y.gosterim))


def hatalar(k: Kavram, y: Yapi | None = None) -> dict[str, list[list[str]]]:
    """Kavramın gözlenen hataları, bu kullanıma uyanlar: alıcının türü biliniyorsa o türle gözlenenler;
    alıcı dışındaki girdiler sabitse (``split(",")``) aynı sabitlerle gözlenenler. Uyan gözlem yoksa
    uyarı verilmez; o kullanım için o hatayı hiç görmedim demektir."""
    from dal.kod.atlas import _oku

    if y is None:
        return k.hatalar
    out = {}
    for h, ornekler in k.hatalar.items():
        uyan = []
        for o in ornekler:
            if y.alici and o and type(_oku(o[0])).__name__ != y.alici:
                continue
            if y.sabitler is not None and tuple(o[1:]) != y.sabitler:
                continue
            uyan.append(o)
        if uyan:
            out[h] = uyan
    return out


def _fonksiyon(d: ast.AST, agac: ast.AST) -> ast.AST:
    """Deyimi içeren en içteki fonksiyon (yoksa modülün kendisi)."""
    sonuc: ast.AST = agac
    for f in ast.walk(agac):
        if isinstance(f, ast.FunctionDef | ast.AsyncFunctionDef) and f.lineno <= getattr(d, "lineno", 0) <= (f.end_lineno or 0) \
                and (sonuc is agac or f.lineno >= getattr(sonuc, "lineno", 0)):
            sonuc = f
    return sonuc


def _deyim_dugumleri(agac: ast.AST) -> list[ast.stmt]:
    return sorted((d for d in ast.walk(agac) if isinstance(d, ast.stmt)), key=lambda d: d.lineno)


def _kisa(k: Kavram, arg_sayisi: int | None = None) -> str:
    """Tek satırlık özet: ne döndürdüğü, bir örnek, yerinde değiştirme. ``arg_sayisi`` verilirse
    koddaki çağrıyla aynı sayıda girdili bir örnek seçilir (``split()`` için ``split(',')`` değil)."""
    parca = []
    ornekler = k.ornekler
    if arg_sayisi is not None and k.tur != "işleç":
        fark = 1 if k.tur == "metot" else 0
        uyan = [g for g in k.ornekler if len(g.girdi) - fark == arg_sayisi]
        ornekler = uyan or ornekler
    for g in ornekler[: 2 if k.tur == "işleç" else 1]:  # işleçler türe göre farklı davranır: iki örnek
        ornek = f"ör. `{ifade(k, g.girdi)}` → `{g.sonuc}`"
        if g.sonra is not None:
            ornek += f", ardından `{g.sonra}`"
        parca.append(ornek)
    if k.degistirir:
        parca.append("**yerinde değiştirir**" + (" ve `None` döndürür" if k.hep_none else ""))
    elif k.donusler:
        parca.append("döndürdüğü: " + ", ".join(dict.fromkeys(TUR_ADI.get(t, t) for t in k.donusler)))
    return "; ".join(parca)


def kodu_acikla(kaynak: str, a: dict[str, Kavram] | None = None) -> KodAciklamasi:
    a = a if a is not None else atlas()
    agac = ast.parse(kaynak)
    kendi = {d.name for d in ast.walk(agac) if isinstance(d, ast.FunctionDef | ast.AsyncFunctionDef)}
    moduller = frozenset((x.asname or x.name).split(".")[0] for d in ast.walk(agac) if isinstance(d, ast.Import | ast.ImportFrom)
                         for x in d.names)
    satirlar_kod = kaynak.splitlines()
    satirlar: list[Satir] = []
    bilinen, bilinmeyen = 0, []
    riskler: list[tuple[int, str, str]] = []
    ortamlar: dict[ast.AST, list[tuple[int, str, str]]] = {
        f: _ortam(f, a) for f in ast.walk(agac) if isinstance(f, ast.FunctionDef | ast.AsyncFunctionDef)}
    ortamlar[agac] = _ortam(agac, a)
    for d in _deyim_dugumleri(agac):
        s = Satir(d.lineno, satirlar_kod[d.lineno - 1].strip())
        for tur, ad in _DEYIM.items():
            if isinstance(d, tur):
                s.deyimler.append(ad)
        # bileşik deyimlerde yalnızca başlık kısmı bu satıra aittir (gövde kendi satırlarında)
        baslik: list[ast.AST] = []
        if isinstance(d, ast.For):
            baslik = [d.target, d.iter]
        elif isinstance(d, ast.While | ast.If):
            baslik = [d.test]
        elif isinstance(d, ast.With):
            baslik = [i.context_expr for i in d.items]
        elif not isinstance(d, ast.FunctionDef | ast.ClassDef | ast.Try | ast.AsyncFunctionDef):
            baslik = [d]
        for b in baslik:
            s.yapilar += _yapilar(b, kaynak, a, kendi, _o(ortamlar.get(_fonksiyon(d, agac), []), d.lineno), moduller)
        if isinstance(d, ast.Assign) and len(d.targets) == 1 and isinstance(d.targets[0], ast.Name) \
                and isinstance(d.value, ast.Call):
            # x = x.sort(): yerinde değiştirip None döndüren yapının sonucu bir değişkene yazılıyor
            ad = d.targets[0].id
            for y in s.yapilar:
                if y.gosterim == ast.get_source_segment(kaynak, d.value) and y.adaylar \
                        and all(a[k].hep_none for k in y.adaylar):
                    s.notlar.append(f"⚠ `{y.gosterim}` yerinde değiştirip `None` döndürüyor; bu satırdan sonra "
                                    f"`{ad}` artık `None` olur.")
                    riskler.append((s.no, y.gosterim, "None atanıyor"))
        for y in s.yapilar:
            if y.alici and len(y.adaylar) == 1 and not y.kendi:
                k = a[y.adaylar[0]]
                ilkler = {m[0] for m in k.imzalar if m}
                if k.tur != "metot" and ilkler and y.alici in TURLER and y.alici not in ilkler:
                    s.notlar.append(f"⚠ `{y.gosterim}`: burada ilk girdi {TUR_ADI.get(y.alici, y.alici)}; "
                                    f"`{k.ad}` bu türle denediğimde `TypeError` verdi.")
                    riskler.append((s.no, y.gosterim, "TypeError"))
        for y in s.yapilar:
            if y.adaylar or y.kendi:
                bilinen += 1
            else:
                bilinmeyen.append(y.gosterim)
            for ad in y.adaylar:
                for h in hatalar(a[ad], y):
                    riskler.append((s.no, y.gosterim, h))
        satirlar.append(s)
    ka = KodAciklamasi(satirlar, bilinen, bilinmeyen, riskler, _metin(satirlar, bilinen, bilinmeyen, riskler, a))
    ka.ozet = _ozet(kaynak, agac, ka, a)
    return ka


def _metin(satirlar: list[Satir], bilinen: int, bilinmeyen: list[str],
           riskler: list[tuple[int, str, str]], a: dict[str, Kavram]) -> str:
    s = ["Kodu satır satır, Python'da kendim denediklerime dayanarak açıklıyorum:", ""]
    for st in satirlar:
        s.append(f"**{st.no}.** `{st.kod}`" + (f" — {', '.join(st.deyimler)}" if st.deyimler else ""))
        for y in st.yapilar:
            if y.kendi:
                s.append(f"   - `{y.gosterim}`: bu kodda tanımlanan fonksiyon çağrılıyor.")
            elif not y.adaylar:
                s.append(f"   - `{y.gosterim}`: bu yapıyı henüz tanımıyorum; tahmin etmeyeceğim.")
            elif len(y.adaylar) == 1:
                k = a[y.adaylar[0]]
                s.append(f"   - `{y.gosterim}` (`{k.ad}`): {_kisa(k, y.arg_sayisi)}")
            else:
                turler = ", ".join(TUR_ADI.get(a[x].sahip, a[x].sahip) for x in y.adaylar)
                s.append(f"   - `{y.gosterim}`: bu ad {turler} türlerinde var; alıcının türünü koddan çıkaramadım. "
                         + " / ".join(f"`{x}`: {_kisa(a[x])}" for x in y.adaylar[:3]))
            for ad in y.adaylar[:1] if len(y.adaylar) == 1 else []:
                for h, ornek in hatalar(a[ad], y).items():
                    s.append(f"     ⚠ `{h}` verebilir; ör. `{ifade(a[ad], ornek[0])}`")
        for n in st.notlar:
            s.append(f"   {n}")
    s.append("")
    toplam = bilinen + len(bilinmeyen)
    s.append(f"**Özet:** {toplam} yapıdan {bilinen} tanesini tanıdım" + (
        f"; tanımadıklarım: {', '.join(f'`{x}`' for x in bilinmeyen[:6])}." if bilinmeyen else "."))
    if riskler:
        tekil = sorted({(n, h) for n, _, h in riskler})
        s.append("**Hata verebilecek yerler:** " + "; ".join(f"{n}. satır `{h}`" for n, h in tekil) + ".")
    return "\n".join(s)


#: Herkesin bildiği yapılar: kısa anlatımda tek tek anlatılmaz (riskleri yine söylenir)
_BILINEN = {"+", "-", "*", "/", "//", "%", "**", "[]", "in", "len", "print", "range", "int", "str", "float",
            "list", "dict", "set", "tuple", "bool", "abs", "min", "max", "sum"}


def _dene(kaynak: str, agac: ast.Module) -> tuple[list[str], str]:
    """Koddaki fonksiyonları örnek girdilerle gerçekten çalıştırır: "f('abc') → 'A'". Hiçbir girdiyle
    çalışmayan fonksiyon için ilk hatayı söyler. Güvenlik denetiminden geçmeyen kod (dosya, ağ, modül…)
    hiç çalıştırılmaz; nedeni ikinci değer olarak döner."""
    import json

    from dal.kod.kum_havuzu import calistir_toplu
    from dal.kodmodel.sinav import guvenli_mi

    neden = guvenli_mi(kaynak)
    if neden is not None:
        return [], neden
    fonklar = [d for d in agac.body if isinstance(d, ast.FunctionDef) and not d.args.vararg and not d.args.kwarg
               and 1 <= len(d.args.args) <= 3 and not d.decorator_list]
    ornek = {"str": "'Merhaba dünya'", "list": "[3, 1, 2]", "int": "7"}
    kodlar, plan = [], []
    for f in fonklar[:3]:
        for turler in itertools.product(("str", "list", "int"), repeat=len(f.args.args)):
            girdi = ", ".join(ornek[t] for t in turler)
            kodlar.append(f"{kaynak}\n\ndef f():\n    return repr({f.name}({girdi}))\n")
            plan.append((f.name, girdi))
    if not kodlar:
        return [], ""
    tutan: dict[str, str] = {}
    ilk_hata: dict[str, str] = {}
    for (ad, girdi), g in zip(plan, calistir_toplu(kodlar, sure=5.0), strict=True):
        if g.hata is None and g.deger is not None:
            tutan.setdefault(ad, f"`{ad}({girdi})` → `{json.loads(g.deger)[:80]}`")
        else:
            ilk_hata.setdefault(ad, f"`{ad}({girdi})` `{g.hata}` verdi")
    out = []
    for f in fonklar[:3]:
        if f.name in tutan:
            out.append(tutan[f.name])
        elif f.name in ilk_hata:
            out.append(f"`{f.name}` bu kodda tanımlı olmayan adlara bağlı, tek başına çalıştıramadım"
                       if "`NameError`" in ilk_hata[f.name] else ilk_hata[f.name])
    return out, ""


def _ozet(kaynak: str, agac: ast.Module, k: KodAciklamasi, a: dict[str, Kavram]) -> str:
    """Kısa anlatım: önce ne yaptığı (çalıştırarak), sonra riskler, sonra dikkate değer yapılar.
    Her kodun öne çıkan yanı farklı olduğu için anlatım da koddan koda değişir."""
    s: list[str] = []
    fonklar = [d.name for d in agac.body if isinstance(d, ast.FunctionDef)]
    if fonklar:
        s.append("Bu kod " + ", ".join(f"`{f}`" for f in fonklar[:4]) + " fonksiyon"
                  + ("unu" if len(fonklar) == 1 else "larını") + " tanımlıyor.")
    denenen, calismadi = _dene(kaynak, agac)
    if denenen:
        s.append("Çalıştırıp denedim: " + "; ".join(denenen) + ".")
    elif calismadi:
        s.append(f"Bu kodu çalıştırmadım ({calismadi}); yalnızca okuyarak anlatıyorum.")
    notlar = [n for st in k.satirlar for n in st.notlar]
    tekil = sorted({(n, y, h) for n, y, h in k.riskler if h not in ("None atanıyor", "TypeError")})
    if notlar or tekil:
        s.append("**Dikkat:**")
        s += [f"- {n.removeprefix('⚠ ')}" for n in notlar]
        for n, gosterim, h in tekil[:5]:
            s.append(f"- {n}. satırda `{gosterim}` `{h}` verebilir.")
    dikkat: list[str] = []
    anlatilan: set[str] = set()
    for st in k.satirlar:
        for y in st.yapilar:
            if len(y.adaylar) == 1 and y.adaylar[0] not in _BILINEN and y.adaylar[0] not in anlatilan and len(dikkat) < 3:
                kv = a[y.adaylar[0]]
                if kv.degistirir or kv.ornekler:
                    anlatilan.add(kv.ad)
                    dikkat.append(f"- `{y.gosterim}` (`{kv.ad}`): {_kisa(kv, y.arg_sayisi)}")
    if dikkat:
        s.append("Öne çıkan yapılar:")
        s += dikkat
    if k.bilinmeyen:
        s.append("Tanımadığım: " + ", ".join(f"`{x}`" for x in k.bilinmeyen[:4]) + "; bunlar hakkında tahmin etmiyorum.")
    if not (notlar or tekil):
        s.append("Tanıdığım yapılarda hata verebilecek bir yer görmedim." if k.bilinmeyen else
                 "Hata verebilecek bir yer görmedim.")
    s.append("Satır satır anlatmamı istersen “ayrıntılı açıkla” de.")
    return "\n".join(s)


def kavram_acikla(ad: str, a: dict[str, Kavram] | None = None) -> str | None:
    """"split ne yapar" gibi sorular: tam ad ("str.split") ya da kısa ad ("split") ile."""
    a = a if a is not None else atlas()
    if ad in a:
        return aciklama(a[ad])
    adaylar = [k for k in a if k.endswith("." + ad)]
    if not adaylar:
        return None
    if len(adaylar) == 1:
        return aciklama(a[adaylar[0]])
    return (f"`{ad}` birden çok türde var ({', '.join(f'`{x}`' for x in adaylar)}); her biri ayrı:\n\n"
            + "\n\n".join(aciklama(a[x]) for x in adaylar))


def sinav(a: dict[str, Kavram] | None = None) -> dict[str, float | int]:
    """P1 sınavını çalıştırır (``dal.kod.acikla_sinavi``)."""
    from dal.kod.acikla_sinavi import SORULAR

    a = a if a is not None else atlas()
    bilinen = toplam = yakalanan = beklenen = fazla = 0
    kacan: list[str] = []
    for soru in SORULAR:
        ka = kodu_acikla(soru.kod, a)
        bilinen += ka.bilinen
        toplam += ka.bilinen + len(ka.bilinmeyen)
        isaretli = {h for _, _, h in ka.riskler}
        yakalanan += len(soru.beklenen_hatalar & isaretli)
        beklenen += len(soru.beklenen_hatalar)
        fazla += len(isaretli - soru.beklenen_hatalar)
        kacan += [f"{soru.kod.split('(')[0].removeprefix('def ')}: {h}" for h in soru.beklenen_hatalar - isaretli]
    return {"soru": len(SORULAR), "kapsama": bilinen / max(1, toplam), "risk_yakalama": yakalanan / max(1, beklenen),
            "fazla_uyari": fazla, "bilinen": bilinen, "toplam": toplam, "kacan": kacan}  # type: ignore[dict-item]
