"""G1 — Fizik: Arboris yasaları **ölçümlerden** bulur.

İki ayrı parça var ve birbirini görmez:

* **Dünya** (``DUNYA``): sayısal simülasyonlar. Cisimleri iter, düşürür, sallar, çarpıştırır;
  hareket denklemlerini küçük adımlarla çözer ve ölçümlere %0,1 gürültü ekler. Fizik buradadır,
  tıpkı gerçek bir laboratuvardaki gibi. (Dünyayı insan yazar; Arboris onu yalnızca ölçümler
  üzerinden görür.)
* **Kâşif** (``kesfet``): yalnızca bir ölçüm tablosu alır: değişken adları ve sayılar. Hangi
  senaryodan geldiğini, hangi formülün beklendiğini bilmez. Değişkenlerden ``+ − × ÷ √ x²``
  ile ifadeler kurar (en basitten başlayarak), her ifade için bir sabit uydurur
  (``y ≈ c · ifade``) ve ölçümlerin hepsine %1'den yakın uyan **en basit** ifadeyi seçer.
  Ayrıca ``y × payda ≈ c · pay`` biçimini de dener (kesirli ilişkiler için).

Bulunan yasa, aramada hiç kullanılmamış **200 yeni ölçümle** sınanır. Formülde geçmeyen ölçüm
değişkenleri "etkisiz göründü" diye raporlanır (ör. sarkacın periyodu kütleye bağlı değil).
Aynı yasa ikinci kez bulunursa yeni sayılmaz: sonuç dosyasında her senaryonun tek bir kaydı vardır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: deney.__main__
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import numpy as np

GURULTU = 0.001  # ölçüm gürültüsü (göreli, standart sapma)
TOLERANS = 0.01  # kabul: her ölçümde göreli hata < %1

# ================================================================== dünya (simülasyonlar)


def _gurultu(rng: np.random.Generator, x: float) -> float:
    return float(x * (1 + rng.normal(0, GURULTU)))


def _itme(rng: np.random.Generator) -> dict[str, float]:
    """Durgun cisme t süre boyunca sabit kuvvet uygulanır; hız değişimi ölçülür."""
    m, F, t = rng.uniform(0.5, 20), rng.uniform(1, 100), rng.uniform(0.5, 5)
    v, adim = 0.0, 2000
    dt = t / adim
    for _ in range(adim):
        v += F / m * dt
    return {"m": m, "F": F, "t": t, "dv": v}


def _dusme(rng: np.random.Generator) -> dict[str, float]:
    """h yükseklikten bırakılan cisim; yere çarpma hızı ölçülür (kütle de ölçülür)."""
    g = 9.81
    h, m = rng.uniform(1, 100), rng.uniform(0.1, 50)
    y, v, dt = h, 0.0, 1e-3
    while True:
        v_yeni = v + g * dt
        y_yeni = y - (v + v_yeni) / 2 * dt
        if y_yeni <= 0:
            v = v + (v_yeni - v) * (y / (y - y_yeni))  # çarpma anına doğrusal ara değer
            break
        y, v = y_yeni, v_yeni
    return {"h": h, "m": m, "v": v}


def _rk4_periyot(ivme: Callable[[float], float], x0: float) -> float:
    """x'' = ivme(x), x(0)=x0, x'(0)=0. İlk iki sıfırdan geçişin farkının iki katı = periyot."""
    x, v, t = x0, 0.0, 0.0
    dt = 1e-3
    gecisler: list[float] = []
    while len(gecisler) < 2:
        k1x, k1v = v, ivme(x)
        k2x, k2v = v + dt / 2 * k1v, ivme(x + dt / 2 * k1x)
        k3x, k3v = v + dt / 2 * k2v, ivme(x + dt / 2 * k2x)
        k4x, k4v = v + dt * k3v, ivme(x + dt * k3x)
        xn = x + dt / 6 * (k1x + 2 * k2x + 2 * k3x + k4x)
        vn = v + dt / 6 * (k1v + 2 * k2v + 2 * k3v + k4v)
        if x > 0 >= xn or x < 0 <= xn:
            gecisler.append(t + dt * x / (x - xn))
        x, v, t = xn, vn, t + dt
    return 2 * (gecisler[1] - gecisler[0])


def _sarkac(rng: np.random.Generator) -> dict[str, float]:
    """L uzunluklu ipe bağlı m kütleli sarkaç, küçük açıyla bırakılır; periyot ölçülür."""
    g = 9.81
    L, m = rng.uniform(0.2, 5), rng.uniform(0.1, 10)
    T = _rk4_periyot(lambda th: -(g / L) * math.sin(th), 0.02)
    return {"L": L, "m": m, "T": T}


def _yay(rng: np.random.Generator) -> dict[str, float]:
    """k sertlikli yaya bağlı m kütle, çekilip bırakılır; salınım periyodu ölçülür."""
    k, m = rng.uniform(10, 500), rng.uniform(0.1, 5)
    T = _rk4_periyot(lambda x: -(k / m) * x, 0.05)
    return {"k": k, "m": m, "T": T}


def _devre(rng: np.random.Generator) -> dict[str, float]:
    """Seri bağlı iki direnç ve bir pil; devreden geçen akım ölçülür."""
    V, R1, R2 = rng.uniform(1, 24), rng.uniform(1, 1000), rng.uniform(1, 1000)
    return {"V": V, "R1": R1, "R2": R2, "I": V / (R1 + R2)}


def _carpisma(rng: np.random.Generator) -> dict[str, float]:
    """İki araba aynı doğruda birbirine doğru gidip çarpışır ve yapışır; çarpışmadan sonraki ortak
    hız ölçülür. Temas, çok sert ve sönümlü bir yay olarak küçük adımlarla benzetilir."""
    m1, m2 = rng.uniform(0.5, 10), rng.uniform(0.5, 10)
    v1, v2 = rng.uniform(1, 20), rng.uniform(-20, 0)
    u1, u2 = v1, v2
    k = 5e5
    c = 2 * math.sqrt(k * m1 * m2 / (m1 + m2))  # kritik sönüm: arabalar sekmeden birleşir
    ic, dt = 0.0, 1e-5  # temas anından başla (öncesinde kuvvet yok, hızlar değişmez)
    for _ in range(200_000):
        F = k * ic + c * (u1 - u2) if ic > 0 or u1 > u2 else 0.0
        u1 -= F / m1 * dt
        u2 += F / m2 * dt
        ic += (u1 - u2) * dt
        if abs(u1 - u2) < 1e-7 * (abs(v1) + abs(v2)):
            break
    return {"m1": m1, "m2": m2, "v1": v1, "v2": v2, "u": (u1 + u2) / 2}


def _yorunge(rng: np.random.Generator) -> dict[str, float]:
    """Bir gezegen, yıldızın çevresinde dairesel yörüngeye bırakılır; bir tam tur süresi ölçülür.
    (Yerçekimi sabiti ile yıldızın kütlesi dünyanın içinde gizli.)"""
    GM = 4.0e2
    r = rng.uniform(1, 20)
    x, y, vx, vy = r, 0.0, 0.0, math.sqrt(GM / r)
    t, dt, aci_once = 0.0, 2e-3 * r ** 1.5 / 10, 0.0
    while True:
        def iv(px: float, py: float) -> tuple[float, float]:
            d3 = (px * px + py * py) ** 1.5
            return -GM * px / d3, -GM * py / d3
        ax1, ay1 = iv(x, y)
        x2, y2 = x + vx * dt / 2, y + vy * dt / 2
        vx2, vy2 = vx + ax1 * dt / 2, vy + ay1 * dt / 2
        ax2, ay2 = iv(x2, y2)
        x, y = x + vx2 * dt, y + vy2 * dt
        vx, vy = vx + ax2 * dt, vy + ay2 * dt
        t += dt
        aci = math.atan2(y, x)
        if aci_once < 0 <= aci and t > dt * 10:  # x ekseninin üstüne geri döndü: bir tur
            return {"r": r, "T": t - dt * aci / (aci - aci_once)}
        aci_once = aci


def _atis(rng: np.random.Generator) -> dict[str, float]:
    """Yerden belli bir hız ve açıyla (derece) atılan top; düştüğü yere uzaklık ölçülür."""
    g = 9.81
    v, aci = rng.uniform(5, 50), rng.uniform(10, 80)
    vx, vy = v * math.cos(math.radians(aci)), v * math.sin(math.radians(aci))
    x, y, dt = 0.0, 0.0, 1e-4
    while True:
        y_yeni = y + vy * dt - g * dt * dt / 2
        vy -= g * dt
        if y_yeni < 0:
            return {"v": v, "aci": aci, "R": x + vx * dt * (y / (y - y_yeni))}
        x, y = x + vx * dt, y_yeni


@dataclass(frozen=True)
class Senaryo:
    ad: str
    anlatim: str
    olc: Callable[[np.random.Generator], dict[str, float]]
    hedef: str  # hangi ölçümün açıklanacağı (kâşif yalnızca bunu bilir)


DUNYA: list[Senaryo] = [
    Senaryo("itme", "durgun cisme bir süre kuvvet uygulanıyor; hız değişimi", _itme, "dv"),
    Senaryo("dusme", "cisim bir yükseklikten bırakılıyor; yere çarpma hızı", _dusme, "v"),
    Senaryo("sarkac", "ipe bağlı ağırlık sallanıyor; bir gidiş-geliş süresi", _sarkac, "T"),
    Senaryo("yay", "yaya bağlı kütle salınıyor; bir gidiş-geliş süresi", _yay, "T"),
    Senaryo("devre", "seri bağlı iki direnç ve pil; akım", _devre, "I"),
    Senaryo("carpisma", "iki araba çarpışıp yapışıyor; sonraki ortak hız", _carpisma, "u"),
]

#: Kör sınav: arama yöntemi geliştirilirken bu senaryolar hiç kullanılmadı; yöntem bunlara göre
#: ayarlanmaz. Sonuçları, iyi ya da kötü, olduğu gibi raporlanır.
KOR: list[Senaryo] = [
    Senaryo("yorunge", "gezegen yıldızın çevresinde dönüyor; bir tur süresi", _yorunge, "T"),
    Senaryo("atis", "top bir hız ve açıyla atılıyor; menzil", _atis, "R"),
]


def olcumler(s: Senaryo, n: int, tohum: int) -> dict[str, np.ndarray[Any, Any]]:
    rng = np.random.default_rng(tohum)
    satirlar = [{k: _gurultu(rng, v) for k, v in s.olc(rng).items()} for _ in range(n)]
    return {k: np.array([r[k] for r in satirlar]) for k in satirlar[0]}


# ================================================================== kâşif (yalnızca tablo görür)


@dataclass
class Ifade:
    metin: str  # okunur: "F · t / m"
    kod: str  # hesaplanır: "((F*t)/m)"
    boy: int
    deger: np.ndarray[Any, Any]
    degiskenler: frozenset[str]
    bilesik: str = ""  # en dıştaki işlem ("+", "-", "*", "/" ya da "")


@dataclass
class Yasa:
    hedef: str
    metin: str  # okunur biçim (sabitler dahil)
    kod: str  # numpy ile hesaplanabilir biçim (sabitler dahil)
    boy: int
    degiskenler: frozenset[str]
    egitim_hata: float
    sinama_hata: float = math.nan
    sinama_ort: float = math.nan
    aday_sayisi: int = 0
    etkisiz: list[str] = field(default_factory=list)
    terimler: str | None = None  # iki terimli yasalarda terim büyüklüklerinin toplamı (hata ölçeği)


def _olcek(y: np.ndarray[Any, Any]) -> np.ndarray[Any, Any]:
    """Göreli hatanın paydası. Sıfıra yakın ölçümlerde (ör. çarpışmada neredeyse duran araba)
    saf göreli hata anlamsız büyür; tipik büyüklüğün onda biri taban olarak eklenir."""
    sonuc: np.ndarray[Any, Any] = np.abs(y) + 0.1 * float(np.median(np.abs(y)))
    return sonuc


def _toplu_uydur(y: np.ndarray[Any, Any], M: np.ndarray[Any, Any]) -> tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]:
    """Satır satır: y ≈ c·M[i]. (c dizisi, en büyük göreli hata dizisi)"""
    with np.errstate(all="ignore"):
        c = np.median(y / M, axis=1)
        hata = np.max(np.abs(y - c[:, None] * M) / _olcek(y), axis=1)
    hata[~np.isfinite(hata) | (c == 0) | ~np.isfinite(c)] = np.inf
    return c, hata


def _imza(v: np.ndarray[Any, Any]) -> bytes | None:
    """Gözlemsel denklik: sabit çarpan farkı önemsiz (zaten c uydurulur)."""
    if not np.all(np.isfinite(v)) or np.all(v == 0):
        return None
    olcek = v / np.mean(np.abs(v))
    return bytes(np.round(olcek, 6).tobytes())


def _birlestir(a: Ifade, op: str, b: Ifade, boy: int) -> Ifade:
    with np.errstate(all="ignore"):
        v = {"+": a.deger + b.deger, "-": a.deger - b.deger, "*": a.deger * b.deger, "/": a.deger / b.deger}[op]
    sol = f"({a.metin})" if a.bilesik in "+-" and a.bilesik and op in "*/" else a.metin
    sag = f"({b.metin})" if (b.bilesik and (op == "/" or (op in "*-" and b.bilesik in "+-"))) else b.metin
    gosterim = {"+": "+", "-": "−", "*": "·", "/": "/"}[op]
    return Ifade(f"{sol} {gosterim} {sag}", f"({a.kod}{op}{b.kod})", boy, v, a.degiskenler | b.degiskenler, op)


def _sabit(c: float) -> str:
    return f"{c:.4g}"


def kesfet(tablo: dict[str, np.ndarray[Any, Any]], hedef: str, en_boy: int = 7, sinir: int = 4000,
           tolerans: float = TOLERANS) -> Yasa | None:
    """Ölçüm tablosundan hedef değişkeni açıklayan en basit ilişki. Bilinen formül yok."""
    y = tablo[hedef]
    adlar = [k for k in tablo if k != hedef]
    katman: dict[int, list[Ifade]] = {1: [Ifade(a, a, 1, tablo[a], frozenset([a])) for a in adlar]}
    goruldu = {_imza(i.deger) for i in katman[1]}
    aday = 0
    en_iyi: Yasa | None = None

    def tek_terim(liste: list[Ifade], boy: int) -> None:
        nonlocal en_iyi, aday
        if not liste:
            return
        c, h = _toplu_uydur(y, np.stack([i.deger for i in liste]))
        aday += len(liste)
        j = int(np.argmin(h))
        if h[j] < tolerans and (en_iyi is None or boy < en_iyi.boy):
            i = liste[j]
            yakin_bir = abs(c[j] - 1) < 0.005
            metin = i.metin if yakin_bir else f"{_sabit(float(c[j]))} · " + (f"({i.metin})" if i.bilesik in "+-" and i.bilesik else i.metin)
            en_iyi = Yasa(hedef, metin, i.kod if yakin_bir else f"({float(c[j])!r}*{i.kod})", boy, i.degiskenler, float(h[j]))

    tek_terim(katman[1], 1)
    for boy in range(2, en_boy + 1):
        if en_iyi is not None:
            break
        yeni: list[Ifade] = []
        for i in katman.get(boy - 1, []):  # tekli işlemler
            with np.errstate(all="ignore"):
                yeni.append(Ifade(f"√({i.metin})" if i.bilesik else f"√{i.metin}", f"np.sqrt({i.kod})", boy,
                                  np.sqrt(i.deger), i.degiskenler))
                yeni.append(Ifade(f"({i.metin})²" if i.bilesik else f"{i.metin}²", f"({i.kod})**2", boy,
                                  np.square(i.deger), i.degiskenler))
        for sol_boy in range(1, boy - 1):  # ikili işlemler
            for a in katman.get(sol_boy, []):
                for b in katman.get(boy - 1 - sol_boy, []):
                    for op in "+-*/":
                        if op in "+*" and a.kod > b.kod:
                            continue  # değişme özelliği: yalnızca bir sırayı dene
                        yeni.append(_birlestir(a, op, b, boy))
        tekil = []
        for i in yeni:
            imz = _imza(i.deger)
            if imz is not None and imz not in goruldu:
                goruldu.add(imz)
                tekil.append(i)
        katman[boy] = tekil[:sinir]
        tek_terim(katman[boy], boy)
    if en_iyi is None:
        en_iyi, n = _iki_terim(y, katman, tolerans)
        aday += n
        if en_iyi is not None:
            en_iyi.hedef = hedef
    if en_iyi is not None:
        en_iyi.aday_sayisi = aday
        en_iyi.etkisiz = [a for a in adlar if a not in en_iyi.degiskenler]
    return en_iyi


def _iki_terim(y: np.ndarray[Any, Any], katman: dict[int, list[Ifade]], tolerans: float) -> tuple[Yasa | None, int]:
    """Tek terimle açıklanamayan ilişkiler için: y · d ≈ a·e₁ + b·e₂ (d = 1 ya da küçük bir ifade).
    Küçük terimlerin ikili toplamları en küçük kareler ile, hepsi birden (vektörel) uydurulur."""
    terimler = [i for b in (1, 2, 3) for i in katman.get(b, [])]
    if len(terimler) < 2:
        return None, 0
    E = np.stack([t.deger for t in terimler])  # (T, N)
    bir = Ifade("1", "1", 0, np.ones_like(y), frozenset())
    en_iyi: Yasa | None = None
    aday = 0
    for d in [bir, *terimler]:
        hy = y * d.deger
        i1, i2 = np.triu_indices(len(terimler), 1)
        A, B = E[i1], E[i2]  # (P, N)
        with np.errstate(all="ignore"):
            aa, bb, ab = (A * A).sum(1), (B * B).sum(1), (A * B).sum(1)
            ay, by = (A * hy).sum(1), (B * hy).sum(1)
            det = aa * bb - ab * ab
            ka, kb = (ay * bb - by * ab) / det, (by * aa - ay * ab) / det
            ta, tb = ka[:, None] * A, kb[:, None] * B
            tahmin = ta + tb
            # hata, toplanan terimlerin büyüklüğüne göre: terimler birbirini neredeyse götürünce
            # (ör. zıt yönlü iki araba) sonuç sıfıra yakın olur ve saf göreli hata anlamsızlaşır
            h = np.max(np.abs(hy - tahmin) / (np.abs(ta) + np.abs(tb) + 1e-300), axis=1)
        h[~np.isfinite(h)] = np.inf
        aday += len(h)
        j = int(np.argmin(h))
        if h[j] < tolerans:
            t1, t2 = terimler[i1[j]], terimler[i2[j]]
            boy = t1.boy + t2.boy + d.boy + 2
            if en_iyi is None or boy < en_iyi.boy:
                def terim(k: float, t: Ifade) -> tuple[str, str]:
                    return ((t.metin if abs(k - 1) < 0.005 else f"{_sabit(k)} · {t.metin}"),
                            f"({float(k)!r}*{t.kod})")
                m1, k1 = terim(float(ka[j]), t1)
                m2, k2 = terim(float(kb[j]), t2)
                pay = f"{m1} + {m2}".replace("+ -", "− ")
                if d is bir:
                    metin, kod = pay, f"({k1}+{k2})"
                    olcek = f"(np.abs({k1})+np.abs({k2}))"
                else:
                    metin, kod = f"({pay}) / " + (f"({d.metin})" if d.bilesik else d.metin), f"(({k1}+{k2})/{d.kod})"
                    olcek = f"((np.abs({k1})+np.abs({k2}))/np.abs({d.kod}))"
                en_iyi = Yasa("", metin, kod, boy, t1.degiskenler | t2.degiskenler | d.degiskenler, float(h[j]),
                              terimler=olcek)
    return en_iyi, aday


def degerlendir(yasa: Yasa, tablo: dict[str, np.ndarray[Any, Any]]) -> tuple[float, float]:
    """Yasayı yeni ölçümlerde hesaplar: (en büyük göreli hata, ortalama göreli hata). Göreli hata,
    yasanın içindeki terimlerin büyüklüğüne göredir (toplamda birbirini götüren terimler için)."""
    with np.errstate(all="ignore"):
        tahmin = eval(yasa.kod, {"np": np, "__builtins__": {}}, dict(tablo))
        olcek = np.abs(tahmin) if yasa.terimler is None else eval(yasa.terimler, {"np": np, "__builtins__": {}}, dict(tablo))
    y = tablo[yasa.hedef]
    goreli = np.abs(tahmin - y) / np.maximum(olcek, _olcek(y) if yasa.terimler is None else 1e-300)
    return float(np.max(goreli)), float(np.mean(goreli))


@dataclass
class Sonuc:
    senaryo: Senaryo
    yasa: Yasa | None
    sure_sn: float


def calistir(egitim: int = 50, sinama: int = 200, tohum: int = 1, gunluk: Any = print,
             senaryolar: list[Senaryo] | None = None) -> list[Sonuc]:
    sonuclar = []
    for i, s in enumerate(senaryolar if senaryolar is not None else DUNYA + KOR):
        t0 = time.time()
        gunluk(f"[{s.ad}] {s.anlatim}: {egitim} ölçüm alınıyor, ilişki aranıyor…")
        tablo = olcumler(s, egitim, tohum + 1000 * i)
        yasa = kesfet(tablo, s.hedef)
        if yasa is not None:
            yeni = olcumler(s, sinama, tohum + 1000 * i + 500)  # aramada hiç görülmemiş ölçümler
            yasa.sinama_hata, yasa.sinama_ort = degerlendir(yasa, yeni)
        sonuclar.append(Sonuc(s, yasa, time.time() - t0))
        gunluk("   " + satir(sonuclar[-1]))
    return sonuclar


def kaydet(sonuclar: list[Sonuc], yol: Any) -> dict[str, Any]:
    """Yasalar dosyası: her senaryonun **tek** kaydı. Aynı yasa yeniden bulunursa yeni kayıt açılmaz,
    yalnızca kaç kez doğrulandığı artar; farklı bir yasa bulunursa eskisi "önceki" olarak saklanır."""
    import json
    from pathlib import Path

    yol = Path(yol)
    eski = json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else {}
    for r in sonuclar:
        if r.yasa is None:
            continue
        y = r.yasa
        k = eski.get(r.senaryo.ad)
        kayit = {"hedef": y.hedef, "yasa": y.metin, "kod": y.kod, "etkisiz": y.etkisiz,
                 "yeni_olcum_en_buyuk_hata": y.sinama_hata, "yeni_olcum_ortalama_hata": y.sinama_ort,
                 "denenen_ifade": y.aday_sayisi, "dogrulanma": 1, "kor_sinav": r.senaryo in KOR}
        if k and k.get("yasa") == y.metin:
            kayit["dogrulanma"] = int(k.get("dogrulanma", 1)) + 1
        elif k:
            kayit["onceki"] = k.get("yasa")
        eski[r.senaryo.ad] = kayit
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(eski, ensure_ascii=False, indent=1), encoding="utf-8")
    return eski


def satir(r: Sonuc) -> str:
    y = r.yasa
    if y is None:
        return f"{r.senaryo.hedef}: bulamadım."
    s = f"{r.senaryo.hedef} = {y.metin}"
    if y.etkisiz:
        s += f"   (etkisiz göründü: {', '.join(y.etkisiz)})"
    return s


def rapor(sonuclar: list[Sonuc], egitim: int, sinama: int) -> str:
    def tablo(liste: list[Sonuc]) -> list[str]:
        t = ["| Senaryo | Bulunan ilişki | Yeni ölçümlerde en büyük / ortalama hata | Denenen ifade | Süre |",
             "|---|---|---|---|---|"]
        for r in liste:
            y = r.yasa
            if y is None:
                t.append(f"| {r.senaryo.ad}: {r.senaryo.anlatim} | bulamadım | – | – | {r.sure_sn:.1f} sn |")
            else:
                t.append(f"| {r.senaryo.ad}: {r.senaryo.anlatim} | `{satir(r)}` | %{100 * y.sinama_hata:.2f} / "
                         f"%{100 * y.sinama_ort:.2f} | {y.aday_sayisi:,} | {r.sure_sn:.1f} sn |")
        return t

    ana = [r for r in sonuclar if r.senaryo not in KOR]
    kor = [r for r in sonuclar if r.senaryo in KOR]
    tutan = [r for r in ana if r.yasa is not None and r.yasa.sinama_hata < TOLERANS]
    s = ["# G1 Fizik: ölçümlerden yasa keşfi", "",
         f"Her senaryoda {egitim} ölçüm (%{GURULTU * 100:.1f} gürültülü) ile arandı; bulunan ilişki aramada hiç "
         f"görülmemiş {sinama} yeni ölçümle sınandı. Kâşif formül bilmez; yalnızca ölçüm tablosunu (değişken adları "
         "ve sayılar) görür. Kullandığı yapı taşları: + − · / √ x² ve uydurduğu sabitler.", "", *tablo(ana), "",
         f"**Sonuç:** {len(ana)} senaryonun {len(tutan)} tanesinde bulunan ilişki yeni ölçümlerde "
         f"%{TOLERANS * 100:.0f}'den küçük hatayla tuttu. Ölçüt: en az 5/{len(ana)} → "
         + ("**geçti**." if len(tutan) >= 5 else "**geçmedi**.")]
    if kor:
        s += ["", "## Kör sınav", "",
              "Bu senaryolar arama yöntemi geliştirilirken hiç kullanılmadı ve yöntem onlara göre ayarlanmadı. "
              "Ne çıkarsa olduğu gibi yazılır.", "", *tablo(kor)]
        if any(r.yasa is None for r in kor):
            s += ["", "Bulunamayanlar beklenen sınırı gösteriyor: örneğin atışın menzili açının sinüsüne bağlı, "
                  "Arboris'in yapı taşlarında trigonometri yok. Bunu ona vermek yerine kendisinin bulması, sonraki "
                  "bir adım."]
    s += ["", "Sabitler (ör. 4.43, 2.006, 6.282) Arboris'in ölçümlerden bulduğu sayılardır; ne anlama geldiklerini "
          "(√(2g), 2π/√g, 2π) ona kimse söylemedi. Sayaç şişmez: her senaryonun yasalar dosyasında tek kaydı var; "
          "aynı yasa yeniden bulunursa yalnızca doğrulanma sayısı artar."]
    return "\n".join(s) + "\n"
