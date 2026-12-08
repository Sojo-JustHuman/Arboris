"""Ön eğitim: bir sonraki parçayı tahmin ederek Türkçe öğrenmek.

    python -m dal.onegitim egit --veri <kodla çıktısı> --bolucu bolucu.json --cikti <klasör> [--boy orta]
    python -m dal.onegitim egit --veri tr-viki=0.5 en-viki=0.3 … --hedef-jeton 2.5e9 --cikti <klasör>

- **Çok kaynak:** ``--veri`` birden çok kodla çıktısı alabilir, ``klasör=ağırlık`` biçiminde. Her
  pencere bir kaynaktan ağırlığa göre seçilir. Hiçbir kaynak ``--en-cok-tekrar`` kereden fazla
  okunmaz: küçük kaynağın fazla ağırlığı öbürlerine dağıtılır (aynı metni ezberlemesin diye).
  Doğrulama her kaynakta ayrı ölçülür; seçimde ortalamaları kullanılır.
- **Kesintiye dayanıklılık:** durum her ``--kaydet-dakika`` dakikada bir de kaydedilir (bilgisayar
  aniden kapanırsa en çok o kadar emek kaybolur). Döngü durma işareti verirse durum kaydedilip
  çıkılır; ``--devam`` aynen sürdürür.

- Her adımda eğitim verisinden rastgele pencereler alınır (``yigin × birikim`` pencere).
- Öğrenme oranı: ısınma, sonra kosinüsle ``en_az_lr``'ye iner. Toplam adım, ``--tur`` (veri üzerinden
  kaç kez geçileceği) ile belirlenir.
- Doğrulama: doğrulama dosyasının **hep aynı** konumlarındaki pencerelerde ortalama kayıp. Ayrıca
  sözlükten bağımsız ölçü olarak **karakter başına bit** (bpc) raporlanır; farklı bölücülerle
  eğitilmiş modeller bununla karşılaştırılabilir.
- Ara ara sabit başlangıçlardan örnek metin üretilir ve günlüğe yazılır.
- ``Ctrl+C``: o ana kadarki durum kaydedilir. ``--devam`` ile aynen sürer (iyileştirici, adım,
  rastgelelik durumu dahil).
- Kayıtlar: ``son.pt`` (devam için tam durum), ``en_iyi.pt`` (en iyi doğrulamalı ağırlıklar),
  sonunda ``model.dalm`` (bizim biçimimiz), ``egitim.log``, ``olcum.jsonl``.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dongu.ilerleme, kodmodel.bolucu, onegitim.model
    Kullananlar: kodmodel.__main__, onegitim.__main__, onegitim.ayarli
"""

from __future__ import annotations

import argparse
import json
import math
import os
import time
from contextlib import nullcontext
from contextlib import suppress as _suppress
from pathlib import Path
from typing import Any

import numpy as np
import torch

from dal.dongu.ilerleme import DURDU_KODU, bildir, dur_istendi
from dal.onegitim.model import HAZIR, DilAyar, DilModeli, dalm_yaz

KOD_BASLANGICLAR = [
    "def fibonacci(n):\n",
    "def is_prime(n):\n    \"\"\"Return True if n is a prime number.\"\"\"\n",
    "import os\n\n\ndef list_python_files(folder):\n",
    "class Stack:\n    def __init__(self):\n",
    "def word_count(text):\n    counts = {}\n",
]
ORNEK_BASLANGICLAR = [
    "Türkiye'nin başkenti",
    "Fotosentez, bitkilerin",
    "Bir sayının karesi",
    "Python programlama dili",
    "Osmanlı İmparatorluğu",
]
EN_BASLANGICLAR = ["The theory of relativity", "Once upon a time"]


def _ayristir(argv: list[str] | None) -> argparse.Namespace:
    ap = argparse.ArgumentParser(prog="python -m dal.onegitim egit")
    ap.add_argument("--veri", required=True, nargs="+",
                    help="kodla komutunun çıktı klasörü; birden çok kaynak için klasör=ağırlık")
    ap.add_argument("--bolucu", required=True, help="bolucu.json (örnek metinleri çözmek için)")
    ap.add_argument("--cikti", required=True)
    ap.add_argument("--boy", default="orta", choices=sorted(HAZIR), help="model boyu")
    ap.add_argument("--baglam", type=int, default=512)
    ap.add_argument("--yigin", type=int, default=16, help="bir ileri geçişteki pencere sayısı")
    ap.add_argument("--birikim", type=int, default=8, help="bir adımda biriktirilen ileri geçiş sayısı")
    ap.add_argument("--tur", type=float, default=2.0, help="eğitim verisi üzerinden kaç kez geçilecek")
    ap.add_argument("--hedef-jeton", type=float, default=None, help="toplam görülecek kimlik sayısı (--tur yerine)")
    ap.add_argument("--en-cok-tekrar", type=float, default=4.0, help="bir kaynak en çok kaç kez okunur")
    ap.add_argument("--kaydet-dakika", type=float, default=20.0, help="durumu en az bu sıklıkta kaydet")
    ap.add_argument("--bellek", action="store_true", help="bellek tasarrufu (etkinleştirme yeniden hesabı)")
    ap.add_argument("--lr", type=float, default=6e-4)
    ap.add_argument("--en-az-lr", type=float, default=6e-5)
    ap.add_argument("--isinma", type=int, default=500, help="ısınma adımı")
    ap.add_argument("--agirlik-curume", type=float, default=0.1)
    ap.add_argument("--birakma", type=float, default=0.0)
    ap.add_argument("--dogrulama-araligi", type=int, default=250)
    ap.add_argument("--dogrulama-pencere", type=int, default=200, help="doğrulamada kullanılan sabit pencere sayısı")
    ap.add_argument("--kaydet-araligi", type=int, default=500)
    ap.add_argument("--cihaz", default="auto")
    ap.add_argument("--tohum", type=int, default=0)
    ap.add_argument("--derle", action="store_true", help="torch.compile (Linux'ta hızlandırır; Windows'ta genelde çalışmaz)")
    ap.add_argument("--devam", action="store_true", help="çıktı klasöründeki son.pt'den sürdür")
    ap.add_argument("--en-cok-adim", type=int, default=None, help="deneme için: toplam adımı bununla sınırla")
    ap.add_argument("--kes-adim", type=int, default=None, help=argparse.SUPPRESS)  # test: bu adımda Ctrl+C gibi dur
    return ap.parse_args(argv)


def _cihaz(secim: str) -> torch.device:
    if secim != "auto":
        return torch.device(secim)
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")


def _kaydet_atomik(nesne: Any, yol: Path) -> None:
    tmp = yol.with_suffix(yol.suffix + ".yaziliyor")
    torch.save(nesne, tmp)
    os.replace(tmp, yol)


class Kaynak:
    def __init__(self, klasor: Path, baglam: int) -> None:
        self.klasor = klasor
        self.ad = klasor.name
        self.meta = json.loads((klasor / "kimlikler.json").read_text(encoding="utf-8"))
        self.egitim: np.memmap[Any, Any] = np.memmap(klasor / "egitim.bin", dtype="<u2", mode="r")
        self.dogrulama: np.memmap[Any, Any] = np.memmap(klasor / "dogrulama.bin", dtype="<u2", mode="r")
        if len(self.egitim) <= baglam + 1 or len(self.dogrulama) <= baglam + 1:
            raise SystemExit(f"{klasor}: veri bağlam uzunluğundan kısa")
        d = self.meta["dogrulama"]
        self.kimlik_karakter = d["kimlik"] / max(d["karakter"], 1)


def kaynak_coz(tanimlar: list[str]) -> list[tuple[Path, float]]:
    out = []
    for s in tanimlar:
        yol, _, w = s.rpartition("=") if "=" in s else (s, "", "1")
        out.append((Path(yol), float(w)))
    return out


def agirlik_dagit(boylar: list[int], istenen: list[float], toplam: float, en_cok_tekrar: float) -> list[float]:
    """Ağırlıkları, hiçbir kaynak ``en_cok_tekrar`` kereden fazla okunmayacak biçimde düzeltir; artan pay,
    sınıra takılmayanlara ağırlıklarıyla orantılı dağıtılır. Herkes sınırdaysa olduğu gibi bırakılır."""
    w = [x / sum(istenen) for x in istenen]
    tavan = [en_cok_tekrar * b / max(toplam, 1.0) for b in boylar]
    sabit: set[int] = set()
    for _ in range(len(w)):
        asan = [i for i in range(len(w)) if i not in sabit and w[i] > tavan[i] + 1e-12]
        if not asan:
            break
        for i in asan:
            w[i] = tavan[i]
            sabit.add(i)
        serbest = [i for i in range(len(w)) if i not in sabit]
        kalan = 1.0 - sum(w[i] for i in sabit)
        if not serbest or kalan <= 0:
            break
        ilk = sum(istenen[i] for i in serbest)
        for i in serbest:
            w[i] = kalan * istenen[i] / ilk
    s = sum(w)
    return [x / s for x in w]


class Veri:
    def __init__(self, klasorler: list[Path] | Path, baglam: int, agirlik: list[float] | None = None) -> None:
        klasorler = [klasorler] if isinstance(klasorler, Path) else klasorler
        self.kaynaklar = [Kaynak(k, baglam) for k in klasorler]
        self.baglam = baglam
        shalar = {k.meta["bolucu"]["sha1"] for k in self.kaynaklar}
        if len(shalar) > 1:
            raise SystemExit("kaynaklar farklı bölücülerle kodlanmış; hepsi aynı bölücüyle kodlanmalı")
        self.agirlik = agirlik or [1.0 / len(self.kaynaklar)] * len(self.kaynaklar)
        ilk = self.kaynaklar[0]
        self.meta = dict(ilk.meta)
        if len(self.kaynaklar) > 1:
            self.meta["kaynaklar"] = {k.ad: {"kimlik": len(k.egitim), "derlem": k.meta.get("derlem")} for k in self.kaynaklar}
        # tek kaynaklı eski kullanım
        self.egitim = ilk.egitim
        self.dogrulama = ilk.dogrulama
        self.dogrulama_kimlik_karakter = ilk.kimlik_karakter

    @property
    def egitim_boyu(self) -> int:
        return sum(len(k.egitim) for k in self.kaynaklar)

    def yigin(self, rng: np.random.Generator, n: int) -> tuple[torch.Tensor, torch.Tensor]:
        if len(self.kaynaklar) == 1:
            bas = rng.integers(0, len(self.egitim) - self.baglam - 1, size=n)
            return self._pencereler(self.egitim, bas)
        secim = rng.choice(len(self.kaynaklar), size=n, p=self.agirlik)
        parcalar = []
        for i in secim:
            k = self.kaynaklar[int(i)]
            b = int(rng.integers(0, len(k.egitim) - self.baglam - 1))
            parcalar.append(np.asarray(k.egitim[b:b + self.baglam + 1], dtype=np.int64))
        p = torch.from_numpy(np.stack(parcalar))
        return p[:, :-1], p[:, 1:]

    def _pencereler(self, kaynak: np.memmap[Any, Any], bas: np.ndarray[Any, Any]) -> tuple[torch.Tensor, torch.Tensor]:
        t = self.baglam
        parcalar = np.stack([np.asarray(kaynak[i:i + t + 1], dtype=np.int64) for i in bas])
        p = torch.from_numpy(parcalar)
        return p[:, :-1], p[:, 1:]

    def dogrulama_konumlari(self, n: int, kaynak: Kaynak | None = None) -> np.ndarray[Any, Any]:
        d = (kaynak or self.kaynaklar[0]).dogrulama
        son = len(d) - self.baglam - 1
        return np.linspace(0, son, num=min(n, son + 1), dtype=np.int64)


def main(argv: list[str] | None = None) -> int:
    a = _ayristir(argv)
    cikti = Path(a.cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    cihaz = _cihaz(a.cihaz)
    if a.cihaz == "auto" and cihaz.type == "cpu" and a.boy not in ("minik",):
        raise SystemExit(
            "Ekran kartı görünmüyor: kurulu PyTorch ekran kartsız (yalnızca işlemci) sürümü olabilir. Bu boyda bir "
            "model işlemcide günler değil haftalar sürer. Kontrol: python -c \"import torch; "
            "print(torch.cuda.is_available())\". Ekran kartlı sürüm için: pip uninstall -y torch, sonra "
            "pip install torch --index-url https://download.pytorch.org/whl/cu128 . Bilerek işlemcide eğitmek "
            "istiyorsan --cihaz cpu ekle.")
    torch.manual_seed(a.tohum)
    if cihaz.type == "cuda":
        torch.backends.cuda.matmul.allow_tf32 = True
        torch.backends.cudnn.allow_tf32 = True

    gunluk = (cikti / "egitim.log").open("a", encoding="utf-8")

    def log(m: str) -> None:
        satir = f"[{time.strftime('%H:%M:%S')}] {m}"
        print(satir, flush=True)
        gunluk.write(satir + "\n")
        gunluk.flush()

    tanimlar = kaynak_coz(a.veri)
    veri = Veri([y for y, _ in tanimlar], a.baglam)
    from dal.kodmodel.bolucu import bolucu_yukle

    bolucu = bolucu_yukle(a.bolucu, veri.meta["bolucu"]["boyut"])
    kod = veri.meta.get("tur") == "kod"
    baslangiclar = KOD_BASLANGICLAR if kod else ORNEK_BASLANGICLAR
    if bolucu.boyut != veri.meta["bolucu"]["boyut"]:
        raise SystemExit("bölücü sözlük boyu veriyle uyuşmuyor")

    son_yol = cikti / "son.pt"
    durum: dict[str, Any] | None = None
    if a.devam and not son_yol.exists():
        # Döngü, yarıda kalan işi --devam ile yeniden dener; ilk deneme hiç kayıt yazamadan düştüyse
        # sürdürülecek bir şey yoktur: baştan başlamak doğru davranıştır (hata değil).
        print(f"{son_yol} yok: sürdürülecek kayıt bulunamadı, baştan başlanıyor.", flush=True)
        a.devam = False
    if a.devam:
        durum = torch.load(son_yol, map_location="cpu", weights_only=False)
        ayar = DilAyar(**durum["ayar"])
        if "agirlik" in durum:
            veri.agirlik = durum["agirlik"]
        log(f"sürdürülüyor: adım {durum['adim']}")
    else:
        if son_yol.exists():
            raise SystemExit(f"{son_yol} zaten var: sürdürmek için --devam ekle, baştan başlamak için klasörü değiştir")
        ayar = DilAyar(sozluk=bolucu.boyut, baglam=a.baglam, birakma=a.birakma, **HAZIR[a.boy])

    model = DilModeli(ayar).to(cihaz)
    model.bellek_tasarrufu = a.bellek
    karar_adimi = a.yigin * a.birikim * a.baglam
    hedef = a.hedef_jeton if a.hedef_jeton else a.tur * veri.egitim_boyu
    toplam_adim = max(1, int(hedef / karar_adimi))
    if durum is not None:
        toplam_adim = durum["toplam_adim"]
    elif len(veri.kaynaklar) > 1:
        veri.agirlik = agirlik_dagit([len(k.egitim) for k in veri.kaynaklar], [w for _, w in tanimlar],
                                     toplam_adim * karar_adimi, a.en_cok_tekrar)
    if a.en_cok_adim is not None:
        toplam_adim = min(toplam_adim, a.en_cok_adim) if durum is None else toplam_adim

    curuyen = [p for p in model.parameters() if p.dim() >= 2]
    curumeyen = [p for p in model.parameters() if p.dim() < 2]
    opt = torch.optim.AdamW(
        [{"params": curuyen, "weight_decay": a.agirlik_curume}, {"params": curumeyen, "weight_decay": 0.0}],
        lr=a.lr, betas=(0.9, 0.95), eps=1e-8, fused=cihaz.type == "cuda",
    )
    rng = np.random.default_rng(a.tohum)
    adim = 0
    en_iyi = math.inf
    if durum is not None:
        model.load_state_dict(durum["model"])
        opt.load_state_dict(durum["opt"])
        rng.bit_generator.state = durum["rng"]
        torch.set_rng_state(durum["torch_rng"])
        adim, en_iyi = durum["adim"], durum["en_iyi"]
        a.lr, a.en_az_lr, a.isinma = durum["lr"], durum["en_az_lr"], durum["isinma"]

    bf16 = cihaz.type == "cuda" and torch.cuda.is_bf16_supported()
    if cihaz.type == "cuda":
        oto = torch.autocast("cuda", dtype=torch.bfloat16 if bf16 else torch.float16)
    else:
        oto = nullcontext()  # type: ignore[assignment]
    olcekleyici = torch.amp.GradScaler("cuda", enabled=cihaz.type == "cuda" and not bf16)
    calisan = torch.compile(model) if a.derle else model

    def lr_at(s: int) -> float:
        if s < a.isinma:
            return a.lr * (s + 1) / a.isinma
        ilerleme = min(1.0, (s - a.isinma) / max(1, toplam_adim - a.isinma))
        return a.en_az_lr + 0.5 * (a.lr - a.en_az_lr) * (1 + math.cos(math.pi * ilerleme))

    pencere_basina = max(8, a.dogrulama_pencere // len(veri.kaynaklar))
    dog_konum = {k.ad: veri.dogrulama_konumlari(pencere_basina, k) for k in veri.kaynaklar}
    kaynak_kayiplari: dict[str, float] = {}

    @torch.no_grad()
    def dogrula() -> float:
        """Kaynakların doğrulama kayıplarının ortalaması (her kaynağınki ``kaynak_kayiplari``'nda)."""
        model.eval()
        for kay in veri.kaynaklar:
            konum = dog_konum[kay.ad]
            toplam = 0.0
            for i in range(0, len(konum), a.yigin):
                x, y = veri._pencereler(kay.dogrulama, konum[i:i + a.yigin])
                with oto:
                    _, k = calisan(x.to(cihaz), y.to(cihaz))
                assert k is not None
                toplam += float(k) * len(x)
            kaynak_kayiplari[kay.ad] = toplam / len(konum)
        model.train()
        return sum(kaynak_kayiplari.values()) / len(kaynak_kayiplari)

    def ornekler() -> list[str]:
        model.eval()
        g = torch.Generator().manual_seed(0)
        out = []
        ek = EN_BASLANGICLAR if any("-en" in k.ad or k.ad.startswith("en") for k in veri.kaynaklar) else []
        for b in baslangiclar + ([] if kod else ek):
            ids = [1, *bolucu.kodla(b)]
            yeni = model.uret(ids, 80 if kod else 40, sicaklik=0.8, ilk_k=40, dur={1, 2}, uretec=g)
            metin = bolucu.coz(ids[1:] + [i for i in yeni if i > 3])
            out.append(("\n" + metin) if kod else metin.replace("\n ", "\n").replace("\n", " ⏎ "))
        model.train()
        return out

    def kaydet() -> None:
        _kaydet_atomik({
            "model": model.state_dict(), "opt": opt.state_dict(), "ayar": ayar.sozlukten(), "adim": adim,
            "toplam_adim": toplam_adim, "en_iyi": en_iyi, "rng": rng.bit_generator.state,
            "torch_rng": torch.get_rng_state(), "lr": a.lr, "en_az_lr": a.en_az_lr, "isinma": a.isinma,
            "veri": veri.meta, "argumanlar": vars(a), "agirlik": veri.agirlik,
        }, son_yol)

    def bpc(kayip: float) -> float:
        """Karakter başına bit. Çok kaynaklıda kaynakların bpc ortalaması (kayip yok sayılır)."""
        if len(veri.kaynaklar) > 1 and kaynak_kayiplari:
            return sum(kaynak_kayiplari[k.ad] * k.kimlik_karakter for k in veri.kaynaklar) / len(veri.kaynaklar) / math.log(2)
        return kayip * veri.dogrulama_kimlik_karakter / math.log(2)

    if durum is None:
        log(f"model: {a.boy}, {model.parametre_sayisi() / 1e6:.1f}M parametre, ayar {ayar.sozlukten()}")
        log(f"cihaz: {cihaz}{' (' + torch.cuda.get_device_name(cihaz) + ')' if cihaz.type == 'cuda' else ''}, "
            f"{'bf16' if bf16 else ('fp16' if cihaz.type == 'cuda' else 'fp32')}")
        log(f"veri: eğitim {veri.egitim_boyu:,} kimlik; adım başına {karar_adimi:,} kimlik; toplam {toplam_adim:,} adım "
            f"({toplam_adim * karar_adimi:,} kimlik)")
        if len(veri.kaynaklar) > 1:
            for k, w in zip(veri.kaynaklar, veri.agirlik, strict=True):
                log(f"   kaynak {k.ad}: {len(k.egitim):,} kimlik, pay %{100 * w:.1f} "
                    f"(~{w * toplam_adim * karar_adimi / len(k.egitim):.2f} kez okunacak)")
        k0 = dogrula()
        log(f"başlangıç doğrulama kaybı {k0:.3f} (rastgele tahmin: {math.log(ayar.sozluk):.3f})")

    model.train()
    t_bas = time.time()
    son_kayit = time.time()
    kimlik_sayac = 0
    egri: list[float] = []
    if (cikti / "olcum.jsonl").exists():
        for s in (cikti / "olcum.jsonl").read_text(encoding="utf-8").splitlines()[-60:]:
            with _suppress(KeyError, ValueError):
                egri.append(round(json.loads(s)["dogrulama_kaybi"], 4))
    olcum = (cikti / "olcum.jsonl").open("a", encoding="utf-8")
    try:
        while adim < toplam_adim:
            for g in opt.param_groups:
                g["lr"] = lr_at(adim)
            opt.zero_grad(set_to_none=True)
            kayip_top = 0.0
            for _ in range(a.birikim):
                x, y = veri.yigin(rng, a.yigin)
                x, y = x.to(cihaz, non_blocking=True), y.to(cihaz, non_blocking=True)
                with oto:
                    _, k = calisan(x, y)
                assert k is not None
                olcekleyici.scale(k / a.birikim).backward()
                kayip_top += float(k.detach()) / a.birikim
            olcekleyici.unscale_(opt)
            norm = float(torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0))
            olcekleyici.step(opt)
            olcekleyici.update()
            adim += 1
            kimlik_sayac += karar_adimi
            if a.kes_adim is not None and adim == a.kes_adim:
                raise KeyboardInterrupt
            if dur_istendi():
                log("döngü durma işareti verdi; durum kaydediliyor…")
                kaydet()
                log(f"kaydedildi (adım {adim:,}); döngü yeniden başlayınca kaldığı yerden sürecek.")
                return DURDU_KODU

            if adim % 10 == 0 or adim == 1 or adim == toplam_adim:
                gecen = time.time() - t_bas
                hiz = kimlik_sayac / max(gecen, 1e-9)
                kalan = (toplam_adim - adim) * karar_adimi / max(hiz, 1e-9)
                bildir(100 * adim / toplam_adim, kalan, f"adım {adim:,}/{toplam_adim:,} · kayıp {kayip_top:.3f}",
                       egri=egri[-60:], adim=adim, toplam_adim=toplam_adim)
                log(f"adım {adim:,}/{toplam_adim:,}  kayıp {kayip_top:.3f}  lr {lr_at(adim - 1):.2e}  "
                    f"norm {norm:.2f}  {hiz:,.0f} kimlik/sn  kalan ~{kalan / 3600:.1f} sa")
            if adim % a.dogrulama_araligi == 0 or adim == toplam_adim:
                dk = dogrula()
                kayit = {"adim": adim, "egitim_kaybi": kayip_top, "dogrulama_kaybi": dk, "bpc": bpc(dk),
                         "lr": lr_at(adim - 1), "zaman": time.time()}
                if len(veri.kaynaklar) > 1:
                    kayit["kaynaklar"] = {ad: round(v, 4) for ad, v in kaynak_kayiplari.items()}
                egri.append(round(dk, 4))
                olcum.write(json.dumps(kayit) + "\n")
                olcum.flush()
                yildiz = ""
                if dk < en_iyi:
                    en_iyi = dk
                    _kaydet_atomik({"model": model.state_dict(), "ayar": ayar.sozlukten(), "adim": adim,
                                    "dogrulama_kaybi": dk}, cikti / "en_iyi.pt")
                    yildiz = "  (en iyi)"
                log(f"DOĞRULAMA adım {adim:,}: kayıp {dk:.3f}, karakter başına {bpc(dk):.3f} bit{yildiz}")
                if len(veri.kaynaklar) > 1:
                    log("   " + ", ".join(f"{ad} {v:.3f}" for ad, v in kaynak_kayiplari.items()))
                for o in ornekler():
                    log(f"   » {o}")
            if adim % a.kaydet_araligi == 0 or time.time() - son_kayit >= 60 * a.kaydet_dakika:
                kaydet()
                son_kayit = time.time()
    except KeyboardInterrupt:
        log("durduruldu; durum kaydediliyor…")
        kaydet()
        log(f"kaydedildi (adım {adim:,}). Sürdürmek için aynı komutu --devam ile çalıştır.")
        return DURDU_KODU if os.environ.get("DAL_DUR") else 0
    kaydet()

    # bitiş: en iyi ağırlıkları kendi biçimimize yaz
    eniyi = torch.load(cikti / "en_iyi.pt", map_location="cpu", weights_only=False)
    model.load_state_dict(eniyi["model"])
    dalm_yaz(model.cpu(), cikti / "model.dalm", {
        "adim": eniyi["adim"], "dogrulama_kaybi": eniyi["dogrulama_kaybi"], "bpc": bpc(eniyi["dogrulama_kaybi"]),
        "bolucu": veri.meta["bolucu"], "veri": {k: veri.meta.get(k) for k in ("egitim", "dogrulama", "derlem", "tur")},
        "not": ("Vikipedi (CC BY-SA 4.0) metniyle ön eğitildi." if len(veri.kaynaklar) == 1 else
                "İnsan yazımı açık lisanslı derlemlerle ön eğitildi: " + ", ".join(k.ad for k in veri.kaynaklar)),
        "kaynak_paylari": {k.ad: round(w, 4) for k, w in zip(veri.kaynaklar, veri.agirlik, strict=True)},
    })
    log(f"bitti. en iyi doğrulama kaybı {en_iyi:.3f} ({bpc(en_iyi):.3f} bit/karakter) → {cikti / 'model.dalm'}")
    return 0
