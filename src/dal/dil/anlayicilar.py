"""Dal'ın hangi anlayıcılarla çalışacağını seçmek ve kurulu anlama modellerini bulmak.

Sıra her zaman: önce kurallar, kurallar anlamazsa kendi eğittiğimiz modeller. Modeller
``~/.dal/anlama`` klasörüne bir kez kurulur ve sonra her açılışta kendiliğinden yüklenir:

    python -m dal.onegitim kur --klasor D:\\dal\\modeller\\deney3

Klasör ``DAL_ANLAMA`` ortam değişkeniyle değiştirilebilir. Kurulum, deneyde seçilmiş ön eğitimli modelleri (uzlaşmaya giren tohumlar) bu klasöre kopyalar
ve neyin nereden geldiğini ``kurulum.json`` dosyasına yazar. Deney klasörü silinse de Dal çalışır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.anlama, dil.model.anlayici, dil.sohbet, onegitim.anlama, onegitim.deney,
        onegitim.soz
    Kullananlar: arayuz.sunucu, dil.__main__, dil.ogret, onegitim.__main__, onegitim.soz
"""

from __future__ import annotations

import json
import os
import shutil
import time
from pathlib import Path
from typing import Any

from dal.dil.anlama import KuralAnlayici
from dal.dil.sohbet import Anlayici

VARSAYILAN_KLASOR = Path.home() / ".dal" / "anlama"
KURULUM = "kurulum.json"
BICIM = "dal-anlama-kurulumu"
OTOMATIK, YOK = "otomatik", "yok"


def varsayilan_klasor() -> Path:
    """``DAL_ANLAMA`` ortam değişkeni verilmişse o, yoksa ``~/.dal/anlama``."""
    return Path(os.environ.get("DAL_ANLAMA") or VARSAYILAN_KLASOR)


def kur(deney_klasoru: str | Path, hedef: str | Path | None = None, tur: str = "onegitimli") -> dict[str, Any]:
    """Deneyde seçilen modelleri ``hedef`` klasörüne kopyalar; kurulum bilgisini döndürür."""
    from dal.onegitim.deney import secilen_modeller

    deney_klasoru, hedef = Path(deney_klasoru), Path(hedef or varsayilan_klasor())
    lr, yollar = secilen_modeller(deney_klasoru, tur)
    if len(yollar) < 2:
        raise ValueError(f"uzlaşma için en az iki model gerekir; {deney_klasoru} içinde {len(yollar)} tane var")
    eksik = [str(p) for p in yollar if not p.exists()]
    if eksik:
        raise FileNotFoundError("deneyde seçilen modeller bulunamadı: " + ", ".join(eksik))
    hedef.mkdir(parents=True, exist_ok=True)
    eski = hedef / KURULUM
    if eski.exists():  # önceki kurulumun modellerini kaldır; başka dosyalara dokunma
        for ad in json.loads(eski.read_text(encoding="utf-8")).get("modeller", []):
            (hedef / ad).unlink(missing_ok=True)
    for p in yollar:
        gecici = hedef / (p.name + ".yaziliyor")
        shutil.copyfile(p, gecici)
        gecici.replace(hedef / p.name)
    rapor = deney_klasoru / "deney.md"
    if rapor.exists():
        shutil.copyfile(rapor, hedef / "deney.md")
    bilgi = {"bicim": BICIM, "surum": 1, "tur": tur, "ogrenme_orani": lr,
             "modeller": [p.name for p in yollar], "kaynak": str(deney_klasoru.resolve()),
             "kuruldu": time.strftime("%Y-%m-%dT%H:%M:%S")}
    gecici = hedef / (KURULUM + ".yaziliyor")
    gecici.write_text(json.dumps(bilgi, ensure_ascii=False, indent=2), encoding="utf-8")
    gecici.replace(hedef / KURULUM)
    return bilgi


def kurulu_modeller(klasor: str | Path | None = None) -> list[Path] | None:
    """Kurulu uzlaşma modellerinin yolları; kurulum yoksa None."""
    klasor = Path(klasor or varsayilan_klasor())
    k = klasor / KURULUM
    if not k.exists():
        return None
    bilgi = json.loads(k.read_text(encoding="utf-8"))
    if bilgi.get("bicim") != BICIM:
        raise ValueError(f"{k} bir Dal anlama kurulumu değil")
    return [klasor / ad for ad in bilgi["modeller"]]


def _model_anlayici(yollar: list[str]) -> Anlayici:
    if len(yollar) > 1:
        from dal.onegitim.anlama import UzlasmaAnlayici

        return UzlasmaAnlayici(list(yollar))
    from dal.onegitim.anlama import TUR, OnEgitimliAnlayici, dosya_turu

    if dosya_turu(yollar[0]) == TUR:
        return OnEgitimliAnlayici(yollar[0])
    from dal.dil.model.anlayici import OgrenilmisAnlayici

    return OgrenilmisAnlayici(yollar[0])


def hazirla(secenek: str | None = OTOMATIK, klasor: str | Path | None = None) -> tuple[list[Anlayici], str]:
    """Anlayıcı listesi ve açılışta gösterilecek tek satırlık açıklama.

    ``secenek``: ``otomatik`` (kurulum varsa onu yükler), ``yok`` (yalnızca kurallar) ya da
    virgülle ayrılmış model yolları (elle seçim; birden çok yol uzlaşma demektir).
    """
    anlayicilar: list[Anlayici] = [KuralAnlayici()]
    secenek = (secenek or OTOMATIK).strip()
    klasor = Path(klasor or varsayilan_klasor())
    if secenek == YOK:
        return anlayicilar, "Anlama: yalnızca kurallar."
    if secenek == OTOMATIK:
        try:
            kurulu = kurulu_modeller(klasor)
        except (ValueError, KeyError, json.JSONDecodeError) as e:
            return anlayicilar, f"Anlama: yalnızca kurallar (kurulum okunamadı: {e})."
        if kurulu is None:
            return anlayicilar, ("Anlama: yalnızca kurallar (kurulu anlama modeli yok; kurmak için: "
                                 "python -m dal.onegitim kur --klasor <deney klasörü>).")
        yollar = [str(p) for p in kurulu]
        nereden = str(klasor)
    else:
        yollar = [y.strip() for y in secenek.split(",") if y.strip()]
        nereden = "elle seçildi"
    try:
        an = _model_anlayici(yollar)
    except ImportError:
        return anlayicilar, "Anlama: yalnızca kurallar (modeller için torch kurulu değil)."
    except FileNotFoundError as e:
        if secenek != OTOMATIK:
            raise
        return anlayicilar, f"Anlama: yalnızca kurallar (model dosyası eksik: {e.filename or e})."
    anlayicilar.append(an)
    return anlayicilar, f"Anlama: kurallar, anlamazsa {an.ad} ({nereden})."


# --------------------------------------------------------------------------------------- söz modeli

SOZ_DOSYASI = "soz.dalm"


def soz_klasoru() -> Path:
    """``DAL_SOZ`` ortam değişkeni verilmişse o, yoksa ``~/.dal/soz``."""
    return Path(os.environ.get("DAL_SOZ") or Path.home() / ".dal" / "soz")


def soz_kur(dalm: str | Path, hedef: str | Path | None = None) -> Path:
    """Eğitilmiş söz modelini Dal'ın söz klasörüne kopyalar (yanındaki rapor da gelir)."""
    from dal.onegitim.anlama import dosya_turu
    from dal.onegitim.soz import TUR

    dalm = Path(dalm)
    if dosya_turu(dalm) != TUR:
        raise ValueError(f"{dalm} bir söz modeli değil")
    h = Path(hedef or soz_klasoru())
    h.mkdir(parents=True, exist_ok=True)
    gecici = h / (SOZ_DOSYASI + ".yaziliyor")
    shutil.copyfile(dalm, gecici)
    gecici.replace(h / SOZ_DOSYASI)
    rapor = dalm.parent / (dalm.stem + "-rapor.md")
    if rapor.exists():
        shutil.copyfile(rapor, h / "soz-rapor.md")
    return h / SOZ_DOSYASI


def soz_hazirla(secenek: str | None = OTOMATIK, cihaz: str | None = None) -> tuple[Any, str]:
    """(söz modeli ya da None, açılış satırı). ``otomatik``: kuruluysa yükler; ``yok``; ya da bir yol.

    ``cihaz``: ``auto`` (ekran kartı varsa o), ``cpu`` ya da ``cuda``. Verilmezse ``DAL_SOZ_CIHAZ``
    ortam değişkeni, o da yoksa ``auto``. Arkada eğitim sürerken ``cpu`` seçilir ki ekran kartı
    belleği eğitimle paylaşılmasın (paylaşılınca eğitim durma noktasına kadar yavaşlıyordu)."""
    secenek = (secenek or OTOMATIK).strip()
    if secenek == YOK:
        return None, "Söz: kalıp cevaplar."
    yol = soz_klasoru() / SOZ_DOSYASI if secenek == OTOMATIK else Path(secenek)
    if not yol.exists():
        if secenek != OTOMATIK:
            raise FileNotFoundError(yol)
        return None, "Söz: kalıp cevaplar (söz modeli kurulu değil)."
    try:
        from dal.onegitim.soz import SozModeli

        c = cihaz or os.environ.get("DAL_SOZ_CIHAZ") or "auto"
        return SozModeli(yol, cihaz=c), f"Söz: cevapları söz modeli yazar, bekçiden geçmezse kalıp ({yol}; {c})."
    except ImportError:
        return None, "Söz: kalıp cevaplar (modeller için torch kurulu değil)."
