"""Öğretme modu: Dal'la konuşarak sohbet verisi toplamak.

    python -m dal.dil.ogret --klasor D:\\dal\\veri\\sohbet

Her turda:

1. Sen yazarsın, Dal şu anki bilgisiyle cevap verir. Altında Dal'ın o an bildikleri yazar
   (``bildiklerim: …``): cevaba yalnızca bunlara dayanan bilgiler koy.
2. **Seçmeli mod** (söz modeli kuruluysa): Dal birkaç aday cevap yazar, uygunluğa göre sıralı.
   ``1``/``2``/``3`` (ya da ``Enter`` = ilki) seçer, ``k`` kalıp cevabı seçer, ``d`` ile kendin
   yazarsın, ``a`` kaydetmeden geçer. Seçmek yazmaktan hızlıdır ve "bu, şundan iyi" bilgisi
   beğeni (uygunluk) öğrenimine girer.
   **Tek cevap** (söz modeli yoksa): ``Enter`` iyi, ``d`` düzelt, ``a`` geç.
3. Yazdığın cevabın ilk harfi büyütülür ve sonuna nokta konur (ham hâli de saklanır).
4. Tur, konuşmanın önceki turlarıyla birlikte diske yazılır.

Komutlar (``sen>`` satırında): ``/yeni`` yeni konuşma, ``/geri`` son kaydı geri al,
``/durum`` sayılar, ``/cik`` çıkış.

Kayıtlar yalnızca bu bilgisayarda, verilen klasörde tutulur: ``sohbet-YYYY-AA-GG.jsonl``.
Her satır bir turdur: konuşma kimliği, önceki turlar, senin cümlen, Dal'ın cevabı, ideal cevap,
karar (onay/düzeltme), Dal'ın cümleyi nasıl anladığı ve cevabın dayandığı içerik (hesap
sonucu, yöntem, iz, son hesap, hafızadaki olgu sayısı…). Söz modeli bu içerikten cevabı kendi
cümleleriyle kurmayı öğrenir. Sohbet eğitimi bu dosyalardan yapılır.
Yazan her zaman ``kullanici``dır: bu veride başka bir yapay zekânın yazdığı tek satır yoktur.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: bilgi.dizin, dil.anlayicilar, dil.sohbet, onegitim.soz
    Kullananlar: —
"""

from __future__ import annotations

import argparse
import contextlib
import json
import sys
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dal.dil.anlayicilar import OTOMATIK, hazirla, soz_hazirla
from dal.dil.sohbet import Dal

SURUM = 4  # 2: içerik; 3: kalıp ve cevabı kimin yazdığı; 4: seçmeli moddaki adaylar, ham düzeltme


@dataclass
class Tur:
    kullanici: str
    cevap: str  # ideal cevap (onaylanan ya da düzeltilen)


@dataclass
class Ogretmen:
    """Öğretme oturumunun durumu ve kayıtları (girdi/çıktıdan bağımsız, test edilebilir)."""

    dal: Dal
    klasor: Path
    konusma: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    gecmis: list[Tur] = field(default_factory=list)
    son_kayit: tuple[Path, int] | None = None  # (dosya, satırdan önceki bayt uzunluğu)
    son_icerik: dict[str, Any] = field(default_factory=dict)  # son cevabın dayandığı içerik
    son_kalip: str = ""  # son cevabın kalıp hâli (söz modeli yazdıysa gösterilenden farklıdır)
    son_yazan: str = "kalip"

    def dosya(self) -> Path:
        return self.klasor / f"sohbet-{time.strftime('%Y-%m-%d')}.jsonl"

    def cevapla(self, metin: str) -> tuple[str, dict[str, Any]]:
        y = self.dal.soyle(metin)
        self.son_icerik = dict(self.dal.son_icerik)
        self.son_kalip, self.son_yazan = y.kalip, y.yazan
        return y.metin, dict(self.dal.son_anlama)

    def adaylar(self, metin: str, k: int = 3) -> list[tuple[str, float | None]]:
        """Söz modelinin bu tur için aday cevapları (seçmeli mod); model yoksa boş."""
        soz = self.dal.soz
        if soz is None or not hasattr(soz, "adaylar") or self.dal.son_soz_kapali:
            return []
        try:
            out: list[tuple[str, float | None]] = soz.adaylar(self.dal.gecmis[:-1][-4:], metin, self.son_icerik,
                                                               self.son_kalip, k=k)
            return out
        except Exception:  # aday üretimi yardımcıdır; oturumu bozmamalı
            return []

    def bildiklerim(self) -> str:
        from dal.onegitim.soz import icerik_metni

        return icerik_metni(self.son_icerik)

    def kaydet(self, kullanici: str, dal_cevabi: str, ideal: str, karar: str, anlama: dict[str, Any],
               icerik: dict[str, Any] | None = None, *, adaylar: list[tuple[str, float | None]] | None = None,
               ideal_ham: str | None = None) -> None:
        self.klasor.mkdir(parents=True, exist_ok=True)
        kayit = {
            "surum": SURUM, "konusma": self.konusma, "tur": len(self.gecmis),
            "onceki": [{"kullanici": t.kullanici, "cevap": t.cevap} for t in self.gecmis],
            "kullanici": kullanici, "dal_cevabi": dal_cevabi, "ideal": ideal, "karar": karar,
            "anlama": anlama, "icerik": self.son_icerik if icerik is None else icerik,
            "kalip": self.son_kalip or dal_cevabi, "cevabi_yazan": self.son_yazan, "yazan": "kullanici",
            "zaman": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        if adaylar:
            kayit["adaylar"] = [{"metin": m, "puan": p} for m, p in adaylar]
        if ideal_ham is not None and ideal_ham != ideal:
            kayit["ideal_ham"] = ideal_ham
        yol = self.dosya()
        once = yol.stat().st_size if yol.exists() else 0
        with yol.open("a", encoding="utf-8") as f:
            f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
        self.son_kayit = (yol, once)
        self.gecmis.append(Tur(kullanici, ideal))

    def geri_al(self) -> bool:
        if self.son_kayit is None:
            return False
        yol, once = self.son_kayit
        with yol.open("r+b") as f:
            f.truncate(once)
        if once == 0:
            yol.unlink()
        self.son_kayit = None
        if self.gecmis:
            self.gecmis.pop()
        return True

    def yeni(self) -> None:
        self.konusma = uuid.uuid4().hex[:12]
        self.gecmis = []
        self.son_kayit = None

    def durum(self) -> dict[str, int]:
        sayi = {"tur": 0, "onay": 0, "duzeltme": 0, "konusma": 0}
        konusmalar = set()
        for yol in sorted(self.klasor.glob("sohbet-*.jsonl")):
            for line in yol.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                r = json.loads(line)
                sayi["tur"] += 1
                sayi[r["karar"]] = sayi.get(r["karar"], 0) + 1
                konusmalar.add(r["konusma"])
        sayi["konusma"] = len(konusmalar)
        return sayi


YARDIM = ("Öğretme modu. Yaz, Dal cevap versin. Aday cevaplar çıkarsa numarasıyla seç (Enter = ilki), k = kalıp,\n"
          "d = kendin yaz, a = kaydetmeden geç. Tek cevapta: Enter = iyi, d = düzelt, a = geç.\n"
          "Cevaba yalnızca 'bildiklerim' satırındaki bilgileri koy: Dal'a neyin doğru olduğunu değil, nasıl\n"
          "söyleyeceğini öğretiyorsun.\n"
          "Komutlar: /yeni (yeni konuşma), /geri (son kaydı geri al), /durum, /cik")


def oturum(o: Ogretmen, oku: Callable[[str], str], yaz: Callable[[str], None]) -> int:
    yaz(YARDIM)
    while True:
        try:
            satir = oku("sen> ").strip()
        except (EOFError, KeyboardInterrupt):
            yaz("")
            return 0
        if not satir:
            continue
        komut = satir.lower()
        if komut in {"/cik", "/çık", "/cık"}:
            return 0
        if komut == "/yeni":
            o.yeni()
            yaz("(yeni konuşma)")
            continue
        if komut == "/geri":
            yaz("(son kayıt geri alındı)" if o.geri_al() else "(geri alınacak kayıt yok)")
            continue
        if komut == "/durum":
            d = o.durum()
            yaz(f"(toplam {d['tur']} tur, {d['konusma']} konuşma; {d.get('onay', 0)} onay, "
                f"{d.get('secim', 0)} seçim, {d.get('kalip_secildi', 0)} kalıp, {d.get('duzeltme', 0)} düzeltme)")
            if o.dal.soz is not None:
                ys = o.dal.yazan_sayac
                yaz(f"(bu oturumda cevapların {ys['model']}'ini söz modeli yazdı, {ys['kalip']}'i kalıp)")
            continue
        cevap, anlama = o.cevapla(satir)
        adaylar = o.adaylar(satir)
        bilgi = o.bildiklerim()
        if adaylar:
            yaz("dal> " + "\n     ".join(f"{i}) {m.replace(chr(10), ' ')}" for i, (m, _) in enumerate(adaylar, 1)))
            yaz(f"     k) {o.son_kalip.replace(chr(10), ' ')}  (kalıp)")
        else:
            isaret = ""
            if o.dal.soz is not None and o.son_yazan == "kalip":
                isaret = f"  [kalıp: {o.dal.son_soz_nedeni}]"
            yaz("dal> " + cevap.replace("\n", "\n     ") + isaret)
        if bilgi:
            yaz(f"     (bildiklerim: {bilgi})")
        istem = (f"[1-{len(adaylar)} seç (Enter = 1) | k = kalıp | d = düzelt | a = geç] " if adaylar
                 else "[Enter = iyi | d = düzelt | a = geç] ")
        try:
            karar = oku(istem).strip().lower()
        except (EOFError, KeyboardInterrupt):
            yaz("")
            return 0
        if karar == "a":
            yaz("(kaydedilmedi)")
            continue
        if karar == "d":
            try:
                ham = oku("doğrusu> ").strip()
            except (EOFError, KeyboardInterrupt):
                yaz("")
                return 0
            if not ham:
                yaz("(boş bırakıldı, kaydedilmedi)")
                continue
            ideal = bicim_duzelt(ham)
            o.kaydet(satir, cevap, ideal, "duzeltme", anlama, adaylar=adaylar, ideal_ham=ham)
        elif adaylar and karar == "k":
            ideal = o.son_kalip
            o.kaydet(satir, cevap, ideal, "kalip_secildi", anlama, adaylar=adaylar)
        elif adaylar and (karar == "" or (karar.isdigit() and 1 <= int(karar) <= len(adaylar))):
            ideal = adaylar[int(karar or "1") - 1][0]
            o.kaydet(satir, cevap, ideal, "secim", anlama, adaylar=adaylar)
        elif adaylar:
            yaz("(anlaşılmadı, kaydedilmedi)")
            continue
        else:
            ideal = cevap
            o.kaydet(satir, cevap, cevap, "onay", anlama)
        if o.dal.gecmis:  # Dal'ın bağlamı seçilen cevapla sürsün
            o.dal.gecmis[-1] = (satir, ideal)


_BUYUK = {"i": "İ", "ı": "I"}


def bicim_duzelt(t: str) -> str:
    """Hafif ve mekanik biçim düzeltmesi: ilk harf büyük (Türkçe i/ı), sonda noktalama."""
    t = " ".join(t.split())
    if not t:
        return t
    ilk = t[0]
    t = _BUYUK.get(ilk, ilk.upper()) + t[1:]
    if t[-1] not in ".!?…:)\"'»":
        t += "."
    return t


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m dal.dil.ogret", description="Dal'la konuşarak sohbet verisi topla")
    ap.add_argument("--klasor", default=str(Path.home() / ".dal" / "sohbet"), help="kayıtların yazılacağı klasör")
    ap.add_argument("--hafiza", default=None, help="Dal'ın hafıza dosyası (varsayılan: geçici, oturumla biter)")
    ap.add_argument("--anlama-modeli", default=OTOMATIK,
                    help="'otomatik' (kurulu uzlaşma modelleri varsa), 'yok' ya da .dalm yolları")
    ap.add_argument("--soz-modeli", default=OTOMATIK, help="'otomatik' (kuruluysa), 'yok' ya da .dalm yolu")
    ap.add_argument("--soz-cihaz", default=None, help="auto, cpu ya da cuda (arkada eğitim sürerken cpu)")
    ap.add_argument("--bilgi", default="otomatik", help="Vikipedi dizini: 'otomatik' (kuruluysa), 'yok' ya da yol")
    args = ap.parse_args(argv)
    ap_soz = args.soz_modeli
    anlayicilar, anlama_satiri = hazirla(args.anlama_modeli)
    soz, soz_satiri = soz_hazirla(ap_soz, args.soz_cihaz)
    from dal.bilgi.dizin import bilgi_hazirla

    bilgi, bilgi_satiri = bilgi_hazirla(args.bilgi)
    dal = Dal(args.hafiza, anlayicilar=anlayicilar, soz=soz, bilgi=bilgi)
    print(anlama_satiri)
    print(soz_satiri)
    print(bilgi_satiri)
    o = Ogretmen(dal, Path(args.klasor))
    with contextlib.suppress(ImportError):
        import readline  # noqa: F401
    print(f"Kayıt klasörü: {o.klasor}")
    return oturum(o, input, print)


if __name__ == "__main__":
    sys.exit(main())
