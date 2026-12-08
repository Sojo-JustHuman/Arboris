"""Kod modeli sınavı: model fonksiyon gövdesini yazar, Arboris kum havuzunda sınar.

İki ölçü verilir:

* **pass@1**: en olası tek tahmin (sıcaklık 0) gizli testlerin hepsini geçiyor mu?
* **doğrulamalı**: Arboris'in gerçek çalışma biçimi. Model ``k`` aday yazar; Arboris onları
  açıklamadaki **görünür** örneklerle sınar ve geçen ilk adayı seçer; seçilen aday **gizli**
  testlerle puanlanır. (Gizli testleri ne model ne seçici görür.)

Ayrıca üst sınır olarak "k adaydan herhangi biri gizli testleri geçiyor mu" da raporlanır.

Güvenlik: modelin yazdığı kod çalıştırılmadan önce sözdizimi ağacından denetlenir: izin listesi
dışında modül içe aktarma, dosya/girdi/kod çalıştırma fonksiyonları ve ``__dunder__`` erişimi
olan aday çalıştırılmaz, başarısız sayılır (rapor sayısını verir). Kum havuzu dosya erişimini
işletim sistemi düzeyinde kapatmadığı için bu denetim şarttır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: kod.kum_havuzu, kodmodel.gorevler
    Kullananlar: kod.acikla, kodmodel.__main__, onegitim.soz
"""

from __future__ import annotations

import ast
import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dal.kod.kum_havuzu import calistir_toplu
from dal.kodmodel.gorevler import GOREVLER, Gorev

IZINLI_MODULLER = {"math", "string", "itertools", "collections", "functools", "re", "heapq", "bisect", "operator"}
YASAK_ADLAR = {"open", "exec", "eval", "compile", "__import__", "input", "breakpoint", "exit", "quit", "globals",
               "locals", "vars", "getattr", "setattr", "delattr", "memoryview", "help"}


def guvenli_mi(kod: str) -> str | None:
    """Çalıştırılabilir mi? Değilse nedeni."""
    try:
        agac = ast.parse(kod)
    except SyntaxError as e:
        return f"sözdizimi hatası ({e.msg})"
    for d in ast.walk(agac):
        if isinstance(d, ast.Import):
            for a in d.names:
                if a.name.split(".")[0] not in IZINLI_MODULLER:
                    return f"izin dışı modül: {a.name}"
        elif isinstance(d, ast.ImportFrom):
            if (d.module or "").split(".")[0] not in IZINLI_MODULLER:
                return f"izin dışı modül: {d.module}"
        elif isinstance(d, ast.Name) and d.id in YASAK_ADLAR:
            return f"izin dışı ad: {d.id}"
        elif isinstance(d, ast.Attribute) and d.attr.startswith("__"):
            return f"izin dışı erişim: {d.attr}"
    return None


def istem(g: Gorev, beklenen: dict[str, str]) -> str:
    """Modele verilen başlangıç: imza ve görünür örnekli açıklama (doctest biçiminde)."""
    ornekler = "".join(f"    >>> {g.ad}({x})\n    {beklenen[x]}\n" for x in g.gor)
    return f'def {g.ad}({g.imza}):\n    """{g.en}\n\n{ornekler}    """\n'


def beklenenler(gorevler: list[Gorev]) -> dict[str, dict[str, str]]:
    """Başvuru çözümlerini kum havuzunda çalıştırıp her girdinin beklenen sonucunu (repr) bulur."""
    kodlar, plan = [], []
    for g in gorevler:
        for x in (*g.gor, *g.gizli):
            kodlar.append(f"def {g.ad}({g.imza}):\n{g.ref}\n\ndef f():\n    return repr({g.ad}({x}))\n")
            plan.append((g.ad, x))
    out: dict[str, dict[str, str]] = {}
    for (ad, x), s in zip(plan, calistir_toplu(kodlar, sure=10.0), strict=True):
        if s.hata or s.deger is None:
            raise RuntimeError(f"başvuru çözümü çalışmadı: {ad}({x}): {s.hata}")
        out.setdefault(ad, {})[x] = json.loads(s.deger)
    return out


_ESIT = """
def _esit(a, b):
    if isinstance(a, float) or isinstance(b, float):
        try:
            return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))
        except TypeError:
            return False
    return type(a) is type(b) and a == b if not isinstance(a, (list, tuple, dict)) else a == b
"""


def sina(kodlar: list[tuple[Gorev, str]], beklenen: dict[str, dict[str, str]], gizli: bool) -> list[bool]:
    """Her (görev, aday kod) için: görünür (gizli=False) ya da gizli testlerin hepsi geçti mi?"""
    programlar, plan = [], []
    sonuc = [True] * len(kodlar)
    for i, (g, kod) in enumerate(kodlar):
        if guvenli_mi(kod) is not None:
            sonuc[i] = False
            continue
        testler = g.gizli if gizli else g.gor
        govde = "".join(f"    if not _esit({g.ad}({x}), {beklenen[g.ad][x]}):\n        return False\n" for x in testler)
        programlar.append(f"{kod}\n{_ESIT}\ndef f():\n{govde}    return True\n")
        plan.append(i)
    for i, s in zip(plan, calistir_toplu(programlar, sure=5.0), strict=True):
        sonuc[i] = s.hata is None and s.deger == "true"
    return sonuc


_UST_DUZEY = re.compile(r"\n(?=\S)")


def kes(tamamlama: str) -> str:
    """Üretilen metni fonksiyon gövdesinin bittiği yerde keser (girintisiz ilk satır)."""
    m = _UST_DUZEY.search(tamamlama)
    return tamamlama[: m.start() + 1] if m else tamamlama


@dataclass
class Sonuc:
    gorev: int
    pass1: int
    dogrulamali: int
    herhangi: int
    k: int
    guvensiz: int
    sure_sn: float
    ayrinti: list[dict[str, Any]] = field(default_factory=list)

    def metin(self) -> str:
        n = self.gorev
        return (f"Kod modeli sınavı: {n} görev, görev başına {self.k} aday ({self.sure_sn / 60:.1f} dk)\n\n"
                f"- pass@1 (tek tahmin, gizli testler): {self.pass1}/{n} (%{100 * self.pass1 / n:.1f})\n"
                f"- doğrulamalı (k aday → görünür örneklerle seçim → gizli testler): {self.dogrulamali}/{n} "
                f"(%{100 * self.dogrulamali / n:.1f})\n"
                f"- üst sınır (k adaydan herhangi biri gizli testleri geçiyor): {self.herhangi}/{n} "
                f"(%{100 * self.herhangi / n:.1f})\n"
                f"- çalıştırılmayan aday (sözdizimi hatası ya da güvenlik denetimi): {self.guvensiz}\n")


def calistir(uret: Callable[[str, int, float], list[str]], k: int = 10, gorevler: list[Gorev] | None = None,
             gunluk: Any = print) -> Sonuc:
    """``uret(istem, n, sicaklik)`` n tamamlama döndürür (yalnızca istemden sonrası)."""
    t0 = time.time()
    gorevler = gorevler or GOREVLER
    bek = beklenenler(gorevler)
    p1 = dog = her = guvensiz = 0
    ayrinti = []
    for gi, g in enumerate(gorevler, 1):
        bas = istem(g, bek[g.ad])
        tek = bas + kes(uret(bas, 1, 0.0)[0])
        adaylar = [bas + kes(t) for t in uret(bas, k, 0.8)] if k > 0 else []
        guvensiz += sum(guvenli_mi(a) is not None for a in [tek, *adaylar])
        gorunur = sina([(g, a) for a in adaylar], bek, gizli=False)
        gizli = sina([(g, a) for a in [tek, *adaylar]], bek, gizli=True)
        secilen = next((i for i, ok in enumerate(gorunur) if ok), None)
        ok1, okd, okh = gizli[0], secilen is not None and gizli[1 + secilen], any(gizli[1:])
        p1 += ok1
        dog += okd
        her += okh
        ayrinti.append({"gorev": g.ad, "pass1": ok1, "dogrulamali": okd, "herhangi": okh, "tek": tek})
        if gi % 10 == 0:
            gunluk(f"  {gi}/{len(gorevler)} görev: pass@1 {p1}, doğrulamalı {dog} [{(time.time() - t0) / 60:.1f} dk]")
    return Sonuc(len(gorevler), p1, dog, her, k, guvensiz, time.time() - t0, ayrinti)


def model_ureteci(model: Any, bolucu: Any, en_cok: int = 256) -> Callable[[str, int, float], list[str]]:
    """``DilModeli`` + ``KodBolucu`` ile toplu (n aday birlikte) üretim; önbelleksiz, gövde bitince durur."""
    import torch

    cihaz = model.gomme.weight.device

    def uret(bas: str, n: int, sicaklik: float) -> list[str]:
        with torch.no_grad():
            return _uret(bas, n, sicaklik)

    def _uret(bas: str, n: int, sicaklik: float) -> list[str]:
        model.eval()
        ids = [1, *bolucu.kodla(bas)]
        x = torch.tensor([ids] * n, dtype=torch.long, device=cihaz)
        bitti = torch.zeros(n, dtype=torch.bool, device=cihaz)
        yeni: list[list[int]] = [[] for _ in range(n)]
        g = torch.Generator(device="cpu").manual_seed(0)
        for adim in range(en_cok):
            logit, _ = model(x[:, -model.ayar.baglam:])
            son = logit[:, -1].float()
            if sicaklik <= 0:
                secim = son.argmax(-1)
            else:
                son = son / sicaklik
                esik = torch.topk(son, min(40, son.shape[-1]), dim=-1).values[:, -1:]
                son = son.masked_fill(son < esik, float("-inf"))
                secim = torch.multinomial(torch.softmax(son, -1).cpu(), 1, generator=g).squeeze(1).to(cihaz)
            for i in range(n):
                if not bitti[i]:
                    t = int(secim[i])
                    if t in (1, 2):
                        bitti[i] = True
                    else:
                        yeni[i].append(t)
            x = torch.cat([x, secim.view(n, 1)], dim=1)
            if adim % 16 == 15:
                for i in range(n):
                    if not bitti[i] and _UST_DUZEY.search(bolucu.coz(yeni[i])):
                        bitti[i] = True
            if bool(bitti.all()):
                break
        return [bolucu.coz(y) for y in yeni]

    return uret


def kirlilik(derlem: Path, gorevler: list[Gorev] | None = None, gunluk: Any = print) -> dict[str, int]:
    """Görev açıklamaları derlemde birebir geçiyor mu? (Geçen görevlerin puanı ayrıca okunmalı.)"""
    gorevler = gorevler or GOREVLER
    desen = re.compile("|".join(re.escape(g.en) for g in gorevler))
    bulunan: dict[str, int] = {}
    harita = {g.en: g.ad for g in gorevler}
    for p in sorted(derlem.glob("parca-*.jsonl")):
        with p.open(encoding="utf-8") as f:
            for satir in f:
                for m in desen.finditer(json.loads(satir)["metin"]):
                    ad = harita[m.group()]
                    bulunan[ad] = bulunan.get(ad, 0) + 1
        gunluk(f"  {p.name}: {len(bulunan)} görevin açıklaması bulundu")
    return bulunan
