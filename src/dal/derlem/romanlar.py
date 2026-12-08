"""Romanlar: Vikikaynak'tan telifi düşmüş Türkçe edebiyat metinlerini indirir.

``python -m dal.derlem.romanlar [--hedef D:\\dal\\veri\\romanlar] [--yazar AD]``

1. Her yazarın ölüm yılından telifin düşüp düşmediğini denetler (FSEK m.27: ölümü izleyen
   1 Ocak'tan başlayarak 70 yıl). Düşmemişse yazarı atlar.
2. Vikikaynak'taki yazar sayfasından eser adlarını alır.
3. Her eseri (bölümleriyle birlikte) düz metin olarak kaydeder; var olanı yeniden indirmez.
4. Her dosyanın kaynağını ve lisansını ``kaynak.jsonl`` dosyasına yazar.

Yalnız Python standart kütüphanesini kullanır. ``~/.dal`` dizinine yazmaz.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: —
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

API = "https://tr.wikisource.org/w/api.php"
SITE = "https://tr.wikisource.org/wiki/"
AJAN = "ArborisDerlem/1.1 (kisisel, ticari olmayan egitim derlemi; tek istek, yavas) python-urllib"

# yazar adı (Vikikaynak'taki gibi) -> ölüm yılı
YAZARLAR: dict[str, int] = {
    "Ömer Seyfettin": 1920,
    "Sabahattin Ali": 1948,
    "Sait Faik Abasıyanık": 1954,
    "Memduh Şevket Esendal": 1952,
    "Hüseyin Rahmi Gürpınar": 1944,
    "Halit Ziya Uşaklıgil": 1945,
    "Ahmet Rasim": 1932,
    "Mehmet Rauf": 1931,
    "Ahmet Mithat Efendi": 1912,
    "Namık Kemal": 1888,
}

#: Vikikaynak'ta yazar sayfası başka bir adla durabilir
TAKMA_ADLAR: dict[str, list[str]] = {
    "Sait Faik Abasıyanık": ["Sait Faik"],
    "Hüseyin Rahmi Gürpınar": ["Hüseyin Rahmi"],
    "Halit Ziya Uşaklıgil": ["Halid Ziya Uşaklıgil", "Halit Ziya", "Halid Ziya"],
    "Ahmet Mithat Efendi": ["Ahmed Midhat Efendi", "Ahmet Mithat", "Ahmed Midhat"],
    "Memduh Şevket Esendal": ["Memduh Şevket"],
}
KISI_ONEKLERI = ("Kişi:", "Yazar:", "Author:")
#: Hata sayılmayan API cevapları (sayfa gerçekten yok)
YOK_KODLARI = {"missingtitle", "invalidtitle", "nosuchpageid", "nosuchsection"}

ATLANAN_ETIKET = {"table", "style", "script", "sup", "math", "figure", "noscript"}
ATLANAN_SINIF = (
    "ws-noexport", "noprint", "mw-editsection", "reference", "references",
    "headertemplate", "ws-header", "navbox", "metadata", "mw-empty-elt",
    "pagenum", "ws-pagenum", "toc",
)
BLOK = {"p", "div", "br", "h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote", "dd", "tr"}
BOS_ETIKET = {"br", "img", "hr", "meta", "link", "input", "wbr", "col", "area", "source"}


def telif_dustu_mu(olum: int, bugun: dt.date | None = None) -> bool:
    yil = (bugun or dt.date.today()).year
    return yil >= olum + 71


class _Metin(HTMLParser):
    """HTML'den düz metin. Yığın etiket adını da tutar: kapanmamış bir ``<p>`` ya da ``<li>``
    atlanan bir bölümü yanlışlıkla sayfa sonuna kadar uzatmasın."""

    def __init__(self, atlanan_etiket: set[str], atlanan_sinif: tuple[str, ...]) -> None:
        super().__init__(convert_charrefs=True)
        self.parcalar: list[str] = []
        self.yigin: list[tuple[str, bool]] = []
        self.atlanan_etiket = atlanan_etiket
        self.atlanan_sinif = atlanan_sinif

    def _atla(self) -> bool:
        return any(a for _, a in self.yigin)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        siniflar = (dict(attrs).get("class") or "").split()
        atla = tag in self.atlanan_etiket or any(s in self.atlanan_sinif for s in siniflar)
        if tag in BLOK and not self._atla():
            self.parcalar.append("\n")
        if tag not in BOS_ETIKET:
            self.yigin.append((tag, atla))

    def handle_endtag(self, tag: str) -> None:
        if tag in BOS_ETIKET or all(e != tag for e, _ in self.yigin):
            return  # açılmamış etiketin kapanışı: yok say
        while self.yigin:
            e, _ = self.yigin.pop()
            if e == tag:
                break
        if tag in BLOK and not self._atla():
            self.parcalar.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._atla():
            self.parcalar.append(data)


def _duzle(html: str, etiket: set[str], sinif: tuple[str, ...]) -> str:
    p = _Metin(etiket, sinif)
    p.feed(html)
    p.close()
    metin = "".join(p.parcalar)
    metin = re.sub(r"[ \t\u00a0]+", " ", metin)
    metin = re.sub(r" *\n *", "\n", metin)
    metin = re.sub(r"\n{3,}", "\n\n", metin)
    return metin.strip()


def html_metin(html: str) -> str:
    metin = _duzle(html, ATLANAN_ETIKET, ATLANAN_SINIF)
    if len(metin.split()) < 50:  # süzgeç her şeyi yuttuysa: yalnız kod ve stil atılarak dene
        kaba = _duzle(html, {"style", "script", "noscript"}, ("mw-editsection",))
        if len(kaba.split()) > 2 * len(metin.split()) + 50:
            return kaba
    return metin


BEKLE = 3.0  # iki istek arası saniye; Vikimedia hızlı isteklere 429 ile cevap verir


def _istek(**parametre: object) -> dict[str, Any]:
    parametre.update(format="json", formatversion="2", maxlag="5")
    url = API + "?" + urllib.parse.urlencode(parametre)
    for deneme in range(8):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": AJAN})
            with urllib.request.urlopen(req, timeout=90) as yanit:
                veri: dict[str, Any] = json.load(yanit)
            kod = (veri.get("error") or {}).get("code")
            if kod and kod not in YOK_KODLARI:  # ör. "ratelimited": HTTP 200 ile gelen sınır
                raise RuntimeError(f"site isteği reddetti ({kod})")
            time.sleep(BEKLE)
            return veri
        except Exception as hata:
            if deneme == 7:
                raise
            bekle = min(30 * 2 ** deneme, 600)
            if isinstance(hata, urllib.error.HTTPError):
                ra = hata.headers.get("Retry-After", "")
                if ra.isdigit():
                    bekle = max(bekle, int(ra))
            print(f"   ağ hatası ({hata}); {bekle} sn bekleyip tekrar deneniyor...")
            time.sleep(bekle)
    return {}


def _baglantilar(baslik: str) -> list[str] | None:
    """Sayfanın ana ad alanındaki bağlantıları; sayfa yoksa None."""
    adlar: list[str] = []
    devam: dict[str, Any] = {}
    while True:
        v = _istek(action="query", prop="links", titles=baslik, redirects=1,
                   plnamespace=0, pllimit="max", **devam)
        for sayfa in v.get("query", {}).get("pages", []):
            if sayfa.get("missing") or sayfa.get("invalid"):
                return None
            adlar += [b["title"] for b in sayfa.get("links", [])]
        if "continue" not in v:
            break
        devam = v["continue"]
    return adlar


def _kategori(baslik: str) -> list[str]:
    adlar: list[str] = []
    devam: dict[str, Any] = {}
    while True:
        v = _istek(action="query", list="categorymembers", cmtitle=baslik,
                   cmnamespace=0, cmlimit="max", **devam)
        adlar += [s["title"] for s in v.get("query", {}).get("categorymembers", [])]
        if "continue" not in v:
            break
        devam = v["continue"]
    return adlar


def _ara(sorgu: str) -> list[dict[str, Any]]:
    v = _istek(action="query", list="search", srsearch=sorgu, srnamespace="*", srlimit=50)
    sonuc: list[dict[str, Any]] = v.get("query", {}).get("search", [])
    return sonuc


def _sade(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("_", " ")).strip().casefold()


def yazar_sayfasi_sec(yazar: str, adaylar: list[dict[str, Any]]) -> str | None:
    """Arama sonuçlarından yazar sayfasını seçer. Yalnız kişi sayfaları (Kişi:, Yazar:, Author:)
    sayılır; resim (Dosya:), tarama (Dizin:) ve kategori sayfaları sayılmaz."""
    adlar = [_sade(a) for a in [yazar, *TAKMA_ADLAR.get(yazar, [])]]
    kisiler = [str(a["title"]) for a in adaylar if str(a["title"]).startswith(KISI_ONEKLERI)]
    for baslik in kisiler:
        if _sade(baslik.split(":", 1)[1]) in adlar:
            return baslik
    ilk = _sade(yazar.split()[0])
    for baslik in kisiler:  # ad tam tutmuyorsa: ilk adı ve soyadından birini içeren kişi sayfası
        govde = _sade(baslik.split(":", 1)[1])
        if govde.startswith(ilk) and any(_sade(p) in govde for p in yazar.split()[1:]):
            return baslik
    return None


def eserler(yazar: str) -> list[str]:
    """Yazarın eser adları. Sırayla: Yazar:Ad, aramayla bulunan yazar sayfası, Kategori:Ad."""
    for ad in [yazar, *TAKMA_ADLAR.get(yazar, [])]:
        for onek in KISI_ONEKLERI[:2]:
            adlar = _baglantilar(onek + ad)
            if adlar:
                print(f"   yazar sayfası: {onek}{ad}")
                return adlar
    adaylar = _ara(yazar)
    bulunan = yazar_sayfasi_sec(yazar, adaylar)
    if bulunan:
        print(f"   yazar sayfası: {bulunan}")
        adlar = _baglantilar(bulunan)
        if adlar:
            return adlar
    adlar = _kategori(f"Kategori:{yazar}")
    if adlar:
        print(f"   yazar sayfası yok; Kategori:{yazar} kullanıldı")
        return adlar
    if adaylar:
        print("   aramada çıkan ilk sayfalar (bana gönder):")
        for a in adaylar[:8]:
            print(f"     ns={a.get('ns')}  {a['title']}")
    else:
        print("   arama hiç sonuç döndürmedi.")
    return []


def alt_sayfalar(baslik: str) -> list[str]:
    adlar: list[str] = []
    devam: dict[str, Any] = {}
    while True:
        v = _istek(action="query", list="allpages", apprefix=baslik + "/",
                   apnamespace=0, aplimit="max", **devam)
        adlar += [s["title"] for s in v.get("query", {}).get("allpages", [])]
        if "continue" not in v:
            break
        devam = v["continue"]

    def anahtar(ad: str) -> list[int | str]:  # "Bölüm 10" "Bölüm 2"den sonra gelsin
        return [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", ad)]

    return sorted(adlar, key=anahtar)


def sayfa_metni(baslik: str) -> str:
    v = _istek(action="parse", page=baslik, prop="text", disablelimitreport=1,
               disableeditsection=1, redirects=1)
    if "parse" not in v:
        if (v.get("error") or {}).get("code") in YOK_KODLARI:
            return ""
        raise RuntimeError("boş cevap")
    html = v["parse"].get("text", "")
    return html_metin(html) if html else ""


def eser_bolumleri(eser: str, ilk_metin: str) -> list[str]:
    """Kısa çıkan bir eser sayfası içindekiler sayfası olabilir: adı eserin adıyla başlayan
    bağlantılar (ör. "Kuyucaklı Yusuf - 1") bölümler sayılır."""
    if len(ilk_metin.split()) >= 300:
        return []
    bas = _sade(eser)
    return [b for b in (_baglantilar(eser) or []) if b != eser and _sade(b).startswith(bas)]


def dosya_adi(ad: str) -> str:
    ad = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", ad).strip(" .")
    return ad[:120] or "adsiz"


def indir(hedef: Path, secilen: list[str], en_az: int) -> None:
    hedef.mkdir(parents=True, exist_ok=True)
    kayit = hedef / "kaynak.jsonl"
    toplam_dosya = toplam_sozcuk = 0
    for yazar in secilen:
        olum = YAZARLAR[yazar]
        if not telif_dustu_mu(olum):
            print(f"ATLANDI  {yazar}: ölüm {olum}, telif {olum + 71} başında düşer.")
            continue
        print(f"\n== {yazar} (ölüm {olum}, kamu malı)")
        try:
            liste = eserler(yazar)
        except Exception as hata:
            print(f"   yazar sayfası alınamadı: {hata}")
            continue
        if not liste:
            print("   Vikikaynak'ta yazar sayfası bulunamadı ya da boş.")
            continue
        klasor = hedef / dosya_adi(yazar)
        klasor.mkdir(exist_ok=True)
        for eser in liste:
            yol = klasor / (dosya_adi(eser) + ".txt")
            if yol.exists():
                continue
            try:
                bolumler = alt_sayfalar(eser)
                if not bolumler:
                    tek = sayfa_metni(eser)
                    bolumler = eser_bolumleri(eser, tek)
                    if not bolumler:
                        bolumler, hazir = [eser], {eser: tek}
                    else:
                        hazir = {}
                else:
                    hazir = {}
                metinler = []
                for b in bolumler:
                    m = hazir[b] if b in hazir else sayfa_metni(b)
                    if m:
                        if len(bolumler) > 1:
                            ad = b.split("/", 1)[-1] if "/" in b else b
                            metinler.append(f"## {ad}\n\n{m}")
                        else:
                            metinler.append(m)
            except Exception as hata:
                print(f"   HATA {eser}: {hata}")
                continue
            metin = "\n\n".join(metinler)
            sozcuk = len(metin.split())
            if sozcuk < en_az:
                print(f"   kısa, atlandı ({sozcuk} sözcük): {eser}")
                continue
            yol.write_text(metin, encoding="utf-8")
            with kayit.open("a", encoding="utf-8") as f:
                f.write(json.dumps({
                    "dosya": str(yol.relative_to(hedef)),
                    "eser": eser,
                    "yazar": yazar,
                    "olum_yili": olum,
                    "lisans": "kamu malı (FSEK m.27: ölümden itibaren 70 yıl doldu)",
                    "kaynak": SITE + urllib.parse.quote(eser.replace(" ", "_")),
                    "bolum_sayisi": len(bolumler),
                    "sozcuk": sozcuk,
                    "indirildi": dt.date.today().isoformat(),
                }, ensure_ascii=False) + "\n")
            toplam_dosya += 1
            toplam_sozcuk += sozcuk
            print(f"   + {eser} ({sozcuk:,} sözcük)")
    print(f"\nBitti: {toplam_dosya} yeni dosya, {toplam_sozcuk:,} sözcük -> {hedef}")
    print(f"Kaynak listesi: {kayit}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hedef", default=r"D:\dal\veri\romanlar")
    ap.add_argument("--yazar", action="append",
                    help="yalnız bu yazar(lar); birden çok kez verilebilir")
    ap.add_argument("--en-az", type=int, default=80,
                    help="bundan az sözcüklü sayfaları atla (varsayılan 80; şiirler kısa olur)")
    a = ap.parse_args()
    secilen = a.yazar or list(YAZARLAR)
    bilinmeyen = [y for y in secilen if y not in YAZARLAR]
    if bilinmeyen:
        print("Listede olmayan yazar:", ", ".join(bilinmeyen))
        print("Ölüm yılı bilinmeden telif kontrol edilemez; önce YAZARLAR'a ekleyin.")
        return 2
    indir(Path(a.hedef), secilen, a.en_az)
    return 0


if __name__ == "__main__":
    sys.exit(main())
