"""Arboris döngüsü: iş kuyruğunu sen uğraşmadan, sırayla ve kaldığı yerden yürütür.

* **Kuyruk** (``kuyruk.json``): her iş bir ``python -m …`` komutu; türü ``gpu`` ya da ``cpu``;
  önce bitmesi gereken işler (``bagimli``); varsa "kaldığı yerden sür" bayrağı (``--devam``).
* **Kaynak:** aynı anda en çok bir ekran kartı işi ve bir işlemci işi çalışır (eğitimler ekran
  kartını paylaşmasın; hazırlık işleri aynı anda işlemcide sürebilsin).
* **Dayanıklılık:** bir iş hata verirse kaldığı yerden yeniden denenir (en çok 3 kez); bilgisayar
  kapanırsa döngü açılınca yarıda kalan iş ``--devam`` ile sürer. Bitmiş işler yeniden çalışmaz.
* **Dürüst rapor** (``rapor.md``): her olaydan sonra yeniden yazılır. Ne bitti, ne sürüyor, ne
  başarısız oldu ve neden (günlüğün son satırları), sırada ne var.
* **Durdurma:** klasöre ``DUR`` dosyası konunca (``python -m dal.dongu dur``) yeni iş başlatılmaz;
  çalışan işlere durumlarını kaydetmeleri için zaman tanınır (``dal.dongu.ilerleme``), sonra durdurulur.
* **İlerleme:** her iş ``ilerleme/<ad>.json`` dosyasına yüzde, kalan süre ve kısa bir özet yazar;
  rapor ve arayüzdeki "Arka plan" paneli bunu gösterir.
* **Uyku:** iş sürerken bilgisayar uykuya geçmez (Windows; ekran yine kapanabilir).

Döngü kendi klasörü dışında hiçbir yere yazmaz; işlerin ne yazdığı işlerin kendi komutlarındadır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dongu.ilerleme
    Kullananlar: arayuz.sunucu, dongu.__main__
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import IO, Any

from dal.dongu.ilerleme import DURDU_KODU, uyku_engeli

BEKLIYOR, CALISIYOR, BITTI, YARIDA, BASARISIZ = "bekliyor", "calisiyor", "bitti", "yarida", "basarisiz"
EN_COK_DENEME = 3
ZARAFET_SN = 300  # durdururken işlerin durumlarını kaydetmesi için tanınan süre


@dataclass
class Is:
    ad: str
    aciklama: str
    komut: list[str]  # python -m'den sonrası: ["dal.kodmodel", "kodla", ...]
    tur: str = "cpu"  # "gpu" ya da "cpu"
    bagimli: list[str] = field(default_factory=list)
    devam: str | None = None  # yeniden denemede eklenecek bayrak ("--devam")
    atla_eger_var: str | None = None  # bu dosya varsa iş zaten yapılmış sayılır
    durum: str = BEKLIYOR
    deneme: int = 0
    baslangic: float | None = None
    bitis: float | None = None
    cikis_kodu: int | None = None
    not_: str = ""


class Kuyruk:
    def __init__(self, klasor: Path) -> None:
        self.klasor = klasor
        self.klasor.mkdir(parents=True, exist_ok=True)
        self.yol = klasor / "kuyruk.json"

    def oku(self) -> list[Is]:
        if not self.yol.exists():
            return []
        veri = json.loads(self.yol.read_text(encoding="utf-8"))
        return [Is(**d) for d in veri]

    def yaz(self, isler: list[Is]) -> None:
        gecici = self.yol.with_suffix(".yaziliyor")
        gecici.write_text(json.dumps([asdict(i) for i in isler], ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(gecici, self.yol)

    def ekle(self, yeni: list[Is]) -> list[str]:
        """Aynı adlı iş zaten varsa eklenmez (plan iki kez verilirse iş iki kez yapılmaz)."""
        return self.ekle_ve_guncelle(yeni, guncelle=False)[0]

    def ekle_ve_guncelle(self, yeni: list[Is], guncelle: bool = True) -> tuple[list[str], list[str]]:
        """Yeni işleri ekler; aynı adlı iş **henüz hiç başlamamışsa** (sırada) tanımını plandakiyle günceller.
        Böylece plan değişince (ör. veri başka diske taşındı) bekleyen işler yeni tanımla çalışır; başlamış ya
        da bitmiş işlere dokunulmaz."""
        isler = self.oku()
        var = {i.ad: i for i in isler}
        eklenen, guncellenen = [], []
        for y in yeni:
            e = var.get(y.ad)
            if e is None:
                isler.append(y)
                eklenen.append(y.ad)
            elif guncelle and e.durum == BEKLIYOR and e.deneme == 0 and (e.komut, e.bagimli, e.atla_eger_var, e.aciklama) != (
                    y.komut, y.bagimli, y.atla_eger_var, y.aciklama):
                e.komut, e.bagimli, e.atla_eger_var, e.aciklama, e.devam = y.komut, y.bagimli, y.atla_eger_var, y.aciklama, y.devam
                guncellenen.append(y.ad)
        self.yaz(isler)
        return eklenen, guncellenen

    @property
    def dur_dosyasi(self) -> Path:
        return self.klasor / "DUR"

    def gunluk(self, i: Is) -> Path:
        return self.klasor / "gunlukler" / f"{i.ad}.log"

    def ilerleme_yolu(self, ad: str) -> Path:
        return self.klasor / "ilerleme" / f"{ad}.json"

    def ilerleme(self, ad: str) -> dict[str, Any] | None:
        try:
            return json.loads(self.ilerleme_yolu(ad).read_text(encoding="utf-8"))  # type: ignore[no-any-return]
        except (OSError, ValueError):
            return None


def _son_satirlar(yol: Path, n: int = 8) -> list[str]:
    if not yol.exists():
        return []
    with open(yol, "rb") as f:
        f.seek(max(0, yol.stat().st_size - 8000))
        return f.read().decode("utf-8", "replace").splitlines()[-n:]


def _sure(i: Is) -> str:
    if i.baslangic is None:
        return ""
    s = (i.bitis or time.time()) - i.baslangic
    return f"{s / 3600:.1f} sa" if s >= 3600 else f"{s / 60:.0f} dk"


def rapor(k: Kuyruk, isler: list[Is]) -> str:
    adlar = {i.ad: i for i in isler}
    isaret = {BITTI: "✓", CALISIYOR: "▶", YARIDA: "↻", BASARISIZ: "✗", BEKLIYOR: "·"}
    s = ["# Arboris döngüsü", "", f"Son güncelleme: {time.strftime('%Y-%m-%d %H:%M')}", "",
         "| | İş | Tür | Durum | Süre | Not |", "|---|---|---|---|---|---|"]
    for i in isler:
        s.append(f"| {isaret.get(i.durum, '?')} | {i.ad}: {i.aciklama} | {i.tur} | {i.durum} | {_sure(i)} | {i.not_} |")
    calisan = [i for i in isler if i.durum == CALISIYOR]
    for i in calisan:
        il = k.ilerleme(i.ad) or {}
        bas = ""
        if il.get("yuzde") is not None:
            bas = f"%{il['yuzde']:.1f}" + (f", kalan ~{il['kalan_sn'] / 3600:.1f} sa" if il.get("kalan_sn") else "")
        s += ["", f"## Sürüyor: {i.ad}" + (f" ({bas})" if bas else ""), "", "```", *_son_satirlar(k.gunluk(i), 4), "```"]
    for i in isler:
        if i.durum == BASARISIZ:
            s += ["", f"## Başarısız: {i.ad} (çıkış kodu {i.cikis_kodu}, {i.deneme} deneme)", "",
                  "Bu işe bağlı işler başlamayacak. Günlüğün sonu:", "", "```", *_son_satirlar(k.gunluk(i), 15), "```"]
    tikali = [i.ad for i in isler if i.durum in (BEKLIYOR, YARIDA) and any(
        adlar.get(b) is None or adlar[b].durum == BASARISIZ for b in i.bagimli)]
    if tikali:
        s += ["", "Bekleyip başlayamayacak işler (bağlı olduğu iş başarısız ya da yok): " + ", ".join(tikali)]
    if all(i.durum == BITTI for i in isler) and isler:
        s += ["", "Kuyruktaki bütün işler bitti. Döngü yeni iş bekliyor."]
    if k.dur_dosyasi.exists():
        s += ["", "**Döngü durduruldu** (DUR dosyası var). Sürdürmek için: `python -m dal.dongu basla`."]
    return "\n".join(s) + "\n"


class Calistirici:
    def __init__(self, kuyruk: Kuyruk, proje: Path, gunluk: Any = print, bekleme: float = 10.0) -> None:
        self.k = kuyruk
        self.proje = proje
        self.g = gunluk
        self.bekleme = bekleme
        self.surecler: dict[str, tuple[subprocess.Popen[bytes], IO[bytes]]] = {}
        self.nabiz: Any = None  # uzun beklemelerde "döngü canlı" işareti için çağrılır

    def _baslat(self, i: Is) -> None:
        if i.atla_eger_var and Path(i.atla_eger_var).exists():
            i.durum, i.not_ = BITTI, f"zaten var: {i.atla_eger_var}"
            self.g(f"{i.ad}: atlandı ({i.not_})")
            return
        komut = [sys.executable, "-m", *i.komut]
        if i.durum == YARIDA and i.devam:
            komut.append(i.devam)
        yol = self.k.gunluk(i)
        yol.parent.mkdir(parents=True, exist_ok=True)
        f = open(yol, "ab")  # noqa: SIM115 — süreç bitene kadar açık kalır
        f.write(f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')} başladı: {' '.join(komut)}\n".encode())
        f.flush()
        ortam = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8",
                 "DAL_ILERLEME": str(self.k.ilerleme_yolu(i.ad)), "DAL_DUR": str(self.k.dur_dosyasi)}
        p = subprocess.Popen(komut, cwd=self.proje, stdout=f, stderr=subprocess.STDOUT, env=ortam)
        self.surecler[i.ad] = (p, f)
        i.durum, i.deneme = CALISIYOR, i.deneme + 1
        i.baslangic = i.baslangic or time.time()
        self.g(f"{i.ad}: başladı (deneme {i.deneme})")

    def _bitenler(self, isler: list[Is]) -> bool:
        degisti = False
        for i in isler:
            if i.ad not in self.surecler:
                continue
            p, f = self.surecler[i.ad]
            kod = p.poll()
            if kod is None:
                continue
            f.close()
            del self.surecler[i.ad]
            i.cikis_kodu = kod
            degisti = True
            if kod == 0:
                i.durum, i.bitis = BITTI, time.time()
                self.g(f"{i.ad}: bitti ({_sure(i)})")
            elif kod == DURDU_KODU:
                i.durum, i.not_ = YARIDA, "durumunu kaydedip durdu; kaldığı yerden sürecek"
                i.deneme = max(0, i.deneme - 1)  # düzgün durma bir hata değil
                self.g(f"{i.ad}: kaydedip durdu")
            elif self.k.dur_dosyasi.exists():
                i.durum, i.not_ = YARIDA, "durduruldu"
            elif i.deneme < EN_COK_DENEME:
                i.durum, i.not_ = YARIDA, f"hata verdi (çıkış {kod}); yeniden denenecek"
                self.g(f"{i.ad}: hata (çıkış {kod}); yeniden denenecek")
            else:
                i.durum, i.bitis, i.not_ = BASARISIZ, time.time(), f"{i.deneme} denemede de olmadı"
                self.g(f"{i.ad}: BAŞARISIZ ({i.not_})")
        return degisti

    def _hazir(self, isler: list[Is], tur: str) -> Is | None:
        bitti = {i.ad for i in isler if i.durum == BITTI}
        for i in isler:
            if i.tur == tur and i.durum in (BEKLIYOR, YARIDA) and all(b in bitti for b in i.bagimli):
                return i
        return None

    def durdur_hepsi(self, zarafet: float = 0.0) -> None:
        """Önce işlerin kendiliğinden (durumlarını kaydederek) çıkmasını ``zarafet`` saniye bekler."""
        son = time.time() + zarafet
        while zarafet and time.time() < son and any(p.poll() is None for p, _ in self.surecler.values()):
            if self.nabiz:
                self.nabiz()
            time.sleep(1)
        for p, f in self.surecler.values():
            if p.poll() is None:
                p.terminate()
            try:
                p.wait(timeout=60)
            except subprocess.TimeoutExpired:
                p.kill()
            f.close()

    def tur(self) -> bool:
        """Tek döngü adımı: bitenleri işle, boş kaynağa iş başlat, raporu yaz. Bir şey değiştiyse True."""
        isler = self.k.oku()
        for i in isler:  # kuyruk dosyası yeniden okunur: süren işlerin durumunu koru
            if i.ad in self.surecler:
                i.durum = CALISIYOR
        degisti = self._bitenler(isler)
        if self.k.dur_dosyasi.exists():
            if self.surecler:
                self.g("durma işareti: işlerin durumlarını kaydetmesi bekleniyor…")
                self.durdur_hepsi(ZARAFET_SN)
                self._bitenler(isler)  # kendiliğinden kaydedip çıkanların çıkış kodu işlensin
                for i in isler:
                    if i.ad in self.surecler:
                        i.durum, i.not_ = YARIDA, "durduruldu"
                self.surecler.clear()
                degisti = True
        else:
            for tur in ("gpu", "cpu"):
                if not any(i.tur == tur and i.ad in self.surecler for i in isler):
                    hazir = self._hazir(isler, tur)
                    if hazir is not None:
                        self._baslat(hazir)
                        degisti = True
        self.k.yaz(isler)
        (self.k.klasor / "rapor.md").write_text(rapor(self.k, isler), encoding="utf-8")
        uyku_engeli(bool(self.surecler))
        return degisti

    def calistir(self, sonsuz: bool = True) -> None:
        # Bilgisayar kapanmış ya da döngü öldürülmüşse "çalışıyor" görünen işler aslında yarıda kaldı.
        isler = self.k.oku()
        for i in isler:
            if i.durum == CALISIYOR:
                i.durum, i.not_ = YARIDA, "döngü yeniden başladı; kaldığı yerden sürecek"
        self.k.yaz(isler)
        try:
            while True:
                self.tur()
                if self.k.dur_dosyasi.exists() and not self.surecler:
                    self.g("Durma işareti: işler kaydedildi ve durdu; döngü kapanıyor.")
                    break
                if not sonsuz and not self.surecler:
                    isler = self.k.oku()
                    if self._hazir(isler, "gpu") is None and self._hazir(isler, "cpu") is None:
                        break
                time.sleep(self.bekleme)
        finally:
            self.durdur_hepsi(ZARAFET_SN)
            uyku_engeli(False)


def yeniden_dene(klasor: Path, ad: str) -> bool:
    """Başarısız bir işi yeniden kuyruğa alır (deneme sayacı sıfırlanır). İş yoksa ya da başarısız değilse False."""
    k = Kuyruk(klasor)
    isler = k.oku()
    for i in isler:
        if i.ad == ad and i.durum == BASARISIZ:
            i.durum, i.deneme, i.not_ = BEKLIYOR, 0, "elle yeniden kuyruğa alındı"
            k.yaz(isler)
            return True
    return False


def ozet_durum(klasor: Path) -> dict[str, Any]:
    """Arayüzdeki "Arka plan" paneli için: döngü çalışıyor mu, işler, ilerlemeleri. Yalnızca okur."""
    k = Kuyruk.__new__(Kuyruk)  # klasör yoksa oluşturmasın
    k.klasor, k.yol = klasor, klasor / "kuyruk.json"
    try:
        isler = k.oku()
    except (OSError, ValueError, TypeError):
        isler = []
    kilit = klasor / "kilit"
    calisiyor = kilit.exists() and time.time() - kilit.stat().st_mtime < 90
    out = []
    for i in isler:
        d: dict[str, Any] = {"ad": i.ad, "aciklama": i.aciklama, "tur": i.tur, "durum": i.durum, "not": i.not_,
                             "sure": _sure(i), "deneme": i.deneme}
        if i.durum in (CALISIYOR, YARIDA, BITTI):
            d["ilerleme"] = k.ilerleme(i.ad)
        if i.durum in (CALISIYOR, BASARISIZ):
            d["gunluk"] = _son_satirlar(k.gunluk(i), 3 if i.durum == CALISIYOR else 8)
        out.append(d)
    return {"dongu": "calisiyor" if calisiyor else ("durduruldu" if (klasor / "DUR").exists() else "kapali"),
            "isler": out, "klasor": str(klasor)}
