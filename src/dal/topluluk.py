"""Topluluk modelleri: başkalarının eğittiği modelleri paylaşmak ve kullanmak; serbest, ama etiketli ve ayrı.

Proje sahibinin kararı (2026-12-08): Arboris'in kuralları **resmî** Arboris için geçerlidir (proje
tarafından eğitilen ve yayınlanan modeller). Bir kullanıcı kendi bilgisayarında başka bir modeli kullanmak
isterse bu onun kararıdır; yasaklamak "yasak değil uyarı" ilkesine aykırı olurdu. Bu yüzden:

* **Uyarı.** İçe alırken açıkça söylenir: bu modeli Arboris projesi eğitmedi; neyle eğitildiği
  doğrulanamaz, başka yapay zekâların çıktılarıyla eğitilmiş olabilir ve Arboris'in kurallarının dışına
  çıkabilir.
* **Etiket.** Topluluk modeli etkinken onunla anlaşılan ya da yazılan her cevabın üstünde "topluluk modeli"
  yazar.
* **Ayrı.** Topluluk modelleri ``<modeller>/topluluk`` altında durur; resmî yayına ve resmî eğitim verisine
  hiçbir zaman girmez (``tampon.egitime_uygun`` onların cevaplarını da dışarıda bırakır).
* **Doğrulayamayız ama ölçebiliriz.** Bir anlama modeli kullanıcının kendi anlama sınavıyla ölçülür;
  sayılar içe alma kaydında görünür.

**Bir yasak (güvenlik, kural değil):** yalnızca Arboris'in kendi ``.dalm`` biçimi kabul edilir. Bu biçim düz
bir JSON üstbilgi ve düz float32 dizileridir; içine çalıştırılabilir kod konamaz. PyTorch'un ``.pt``/
``.pth``/``.pkl`` dosyaları açıldığı anda kod çalıştırabildiği için kabul edilmez: bu, kullanıcının
bilgisayarını korumak içindir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.model.dosya
    Kullananlar: arayuz.sunucu
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import struct
import tempfile
import time
from pathlib import Path
from typing import Any

from dal.dil.model.dosya import SIHIR

#: Kabul edilen model türleri (``.dalm`` üstbilgisindeki ``tur``) → Arboris'teki rolü
TURLER = {"anlama-onegitimli": "anlama", "soz-modeli": "soz"}
EN_COK_BAYT = 8 * 2**30
EN_COK_USTBILGI = 64 * 2**20
YASAK_UZANTILAR = (".pt", ".pth", ".pkl", ".pickle", ".bin", ".ckpt", ".joblib")

UYARI = {
    "tr": "Bu modeli Arboris projesi eğitmedi. Neyle eğitildiğini doğrulayamıyoruz: başka yapay zekâların "
    "çıktılarıyla eğitilmiş olabilir ve Arboris'in kurallarının (kanıtsız söz söylememe, başka modelin "
    "çıktısıyla eğitilmeme) dışına çıkabilir. Kullanırsan, onunla verilen her cevabın üstünde “topluluk "
    "modeli” yazar; resmî Arboris'e ve onun eğitimine hiçbir zaman karışmaz. Kullanmak senin kararın.",
    "en": "This model was not trained by the Arboris project. We can't verify what it was trained on: it may "
    "have been trained on other AIs' outputs and may go beyond Arboris's rules (no claims without evidence, "
    "no training on another model's output). If you use it, every answer it produces is labelled “community "
    "model”; it never mixes into official Arboris or its training. Using it is your decision.",
}


class ModelHatasi(ValueError):
    pass


def denetle(yol: Path) -> dict[str, Any]:
    """Dosyanın gerçekten (kod içeremeyen) bir Arboris modeli olduğunu ve tutarlı olduğunu denetler.

    Ağırlıklar belleğe okunmaz: üstbilgi okunur, tensör listesinin dosya boyutuyla tuttuğuna bakılır."""
    if yol.suffix.lower() in YASAK_UZANTILAR:
        raise ModelHatasi(
            f"{yol.suffix} biçimi kabul edilmez: açıldığı anda kod çalıştırabilir. "
            "Yalnızca Arboris'in .dalm biçimi (kod içeremez) kabul edilir."
        )
    boyut = yol.stat().st_size
    if boyut > EN_COK_BAYT:
        raise ModelHatasi(f"dosya çok büyük ({boyut // 2**20} MB)")
    with yol.open("rb") as f:
        if f.read(len(SIHIR)) != SIHIR:
            raise ModelHatasi("bir Arboris model dosyası (.dalm) değil")
        n = struct.unpack("<I", f.read(4))[0]
        if n > EN_COK_USTBILGI:
            raise ModelHatasi("üstbilgi bozuk")
        try:
            meta = json.loads(f.read(n).decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as e:
            raise ModelHatasi("üstbilgi okunamadı") from e
    tur = meta.get("tur") if isinstance(meta, dict) else None
    if tur not in TURLER:
        raise ModelHatasi(f"desteklenmeyen model türü: {tur!r} (kabul edilenler: {', '.join(TURLER)})")
    beklenen = len(SIHIR) + 4 + n
    for t in meta.get("tensorler", []):
        try:
            eleman = 1
            for s in t["sekil"]:
                eleman *= int(s)
            if int(t["uzunluk"]) != 4 * eleman:
                raise ModelHatasi(f"{t.get('ad')}: boyut tutmuyor")
            beklenen += int(t["uzunluk"])
        except (KeyError, TypeError, ValueError) as e:
            raise ModelHatasi("tensör listesi bozuk") from e
    if beklenen != boyut:
        raise ModelHatasi("dosya boyutu üstbilgiyle tutmuyor (eksik ya da fazladan veri)")
    egitim = meta.get("egitim") if isinstance(meta.get("egitim"), dict) else {}
    return {
        "tur": tur,
        "rol": TURLER[tur],
        "boyut": boyut,
        "parametre": (boyut - len(SIHIR) - 4 - n) // 4,
        "egitim": {k: v for k, v in egitim.items() if isinstance(v, str | int | float | bool)},
    }


class ToplulukModelleri:
    def __init__(self, klasor: Path) -> None:
        self.klasor = klasor
        self.kayit_yolu = klasor / "topluluk.json"

    def _oku(self) -> list[dict[str, Any]]:
        try:
            return list(json.loads(self.kayit_yolu.read_text(encoding="utf-8")).get("modeller", []))
        except (OSError, ValueError):
            return []

    def _yaz(self, m: list[dict[str, Any]]) -> None:
        self.klasor.mkdir(parents=True, exist_ok=True)
        fd, gecici = tempfile.mkstemp(dir=self.klasor, prefix=".topluluk-", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"modeller": m}, f, ensure_ascii=False, indent=1)
        os.replace(gecici, self.kayit_yolu)

    def liste(self) -> list[dict[str, Any]]:
        return [m for m in self._oku() if (self.klasor / m["dosya"]).exists()]

    def bul(self, mid: str) -> dict[str, Any] | None:
        return next((m for m in self.liste() if m["id"] == mid), None)

    def yol(self, m: dict[str, Any]) -> Path:
        return self.klasor / str(m["dosya"])

    def ekle(self, gecici: Path, ad: str, kaynak: str) -> dict[str, Any]:
        """Geçici dosyayı denetler, topluluk klasörüne taşır ve kaydeder. Denetimden geçmezse siler."""
        try:
            if Path(ad).suffix.lower() in YASAK_UZANTILAR:  # asıl adı: geçici dosya hep .dalm uzantılı
                raise ModelHatasi(
                    f"{Path(ad).suffix} biçimi kabul edilmez: açıldığı anda kod çalıştırabilir. "
                    "Yalnızca Arboris'in .dalm biçimi (kod içeremez) kabul edilir."
                )
            bilgi = denetle(gecici)
        except (ModelHatasi, OSError):
            gecici.unlink(missing_ok=True)
            raise
        h = hashlib.sha256()
        with gecici.open("rb") as f:
            for parca in iter(lambda: f.read(2**20), b""):
                h.update(parca)
        ozet = h.hexdigest()
        temiz = re.sub(r"[^\w.-]+", "-", Path(ad).stem)[:60] or "model"
        mid = "tpl-" + ozet[:12]
        dosya = f"{temiz}-{ozet[:8]}.dalm"
        self.klasor.mkdir(parents=True, exist_ok=True)
        os.replace(gecici, self.klasor / dosya)
        kayitlar = [m for m in self._oku() if m["id"] != mid]
        m = {
            "id": mid,
            "ad": temiz,
            "dosya": dosya,
            "kaynak": kaynak,
            "sha256": ozet,
            "tarih": time.time(),
            **bilgi,
            "olcum": None,
        }
        kayitlar.append(m)
        self._yaz(kayitlar)
        return m

    def olcum_yaz(self, mid: str, olcum: dict[str, Any]) -> None:
        kayitlar = self._oku()
        for m in kayitlar:
            if m["id"] == mid:
                m["olcum"] = olcum
        self._yaz(kayitlar)

    def sil(self, mid: str) -> bool:
        m = self.bul(mid)
        if m is None:
            return False
        self.yol(m).unlink(missing_ok=True)
        self._yaz([x for x in self._oku() if x["id"] != mid])
        return True

    def gecici_dosya(self) -> Path:
        self.klasor.mkdir(parents=True, exist_ok=True)
        fd, ad = tempfile.mkstemp(dir=self.klasor, prefix=".indiriliyor-", suffix=".dalm")
        os.close(fd)
        return Path(ad)
