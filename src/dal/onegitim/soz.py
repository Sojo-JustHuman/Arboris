"""Söz modeli: Dal'ın cevabını kalıptan seçmek yerine kendi cümleleriyle yazması.

    python -m dal.onegitim soz --taban model.dalm --bolucu bolucu.json --veri D:\\dal\\veri\\sohbet --cikti soz.dalm

Anlama modelinin tersi: anlama cümleden niyeti çıkarır, söz modeli içerikten cümleyi kurar. Girdi:

    <bos> [önceki turlar: <kullanici> … <dal> …] <icerik> 12 * 7 = 84 (hesapladım, kesin) · …
          <not> Dal'ın kalıp cevabı <kullanici> kullanıcının cümlesi <dal>  →  cevap <son>

**İçerik kanıttan, söz modelden.** Sayılar modele rakam olarak verilmez: girdideki her farklı
sayı bir yuva simgesine (``<s1>``, ``<s2>`` …) dönüşür ve model sayıyı ancak bu yuvaları
kopyalayarak yazabilir; rakam simgeleri çözmede yasaktır. Yani model girdide olmayan bir sayıyı
rakamla **yazamaz**. Yazıyla yazılmış sayılar ("seksen dört") için söz bekçisi ayrıca denetler.

**Alıntı yuvaları** (sürüm 2): ters tırnak içindeki her şey (`` `x.sort()` ``, `` `IndexError` ``) ve
üç ters tırnaklı kod blokları da sayılar gibi yuvaya (``<a1>``, ``<a2>`` …) dönüşür. Model onları
yalnızca kopyalayabilir; içini yazamaz, değiştiremez. Böylece kod cevaplarını da kendi cümleleriyle
anlatabilir ama tek bir harfini bozamaz. Bekçi ayrıca kalıptaki kod bloklarının ve hata adlarının
cevapta aynen yer aldığını denetler. Sürüm 1 modeller (alıntı yuvası olmadan) eskisi gibi çalışır.

**Veri:** öğretme modunun kayıtları (``sohbet-*.jsonl``): senin onayladığın ya da düzelttiğin
cevaplar. Hedef her zaman ``ideal`` alanıdır; yazan her zaman kullanıcıdır. İstenirse Dal'ın kendi
kalıp cevaplarıyla kurulmuş "kopya" örnekleri de karıştırılır (``--kalip-ornek``); bunlar modele
içeriği cümleye aktarmayı öğretir, üslubu senin kayıtların verir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: bolucu.bpe, dil.anlama, dil.anlayicilar, dil.model.dosya, dil.sohbet,
        dil.uretec, dunya, kod.acikla, kodmodel.sinav, onegitim.model
    Kullananlar: dil.anlayicilar, dil.ogret, onegitim.__main__
"""

from __future__ import annotations

import argparse
import contextlib
import gzip
import json
import math
import random
import re
import time
from array import array
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from dal.bolucu.bpe import Bolucu

TUR = "soz-modeli"
SURUM = 2
BOS_ID, EOS_ID = 1, 2
KULLANICI, DAL, ICERIK, NOT, SON = "<kullanici>", "<dal>", "<icerik>", "<not>", "<son>"
YUVA_SAYISI = 24
YUVALAR = tuple(f"<s{i}>" for i in range(1, YUVA_SAYISI + 1))
EK_SIMGELER_1 = (KULLANICI, DAL, ICERIK, NOT, SON, *YUVALAR)  # sürüm 1: alıntı yuvası yok
ALINTI_SAYISI = 16
ALINTILAR = tuple(f"<a{i}>" for i in range(1, ALINTI_SAYISI + 1))
EK_SIMGELER = (*EK_SIMGELER_1, *ALINTILAR)
#: Alıntı: üç ters tırnaklı kod bloğu ya da tek satırlık ters tırnaklı parça
ALINTI = re.compile(r"```[\s\S]*?```|`[^`\n]+`")
#: Alıntının yer tutucusu. Rakamlar BPE'de hiçbir şeyle birleşmez (atomik) ve metindeki bütün
#: rakamlar zaten sayı yuvası olur; böylece "9" yalnızca alıntı yerini gösterir ("0" sayı yerini).
ALINTI_YER = "9"
_KARSILIK = {KULLANICI: "sen", DAL: "ben", ICERIK: "bilgi", NOT: "not", SON: "."}
#: Türkçe yazımlı sayı: 3.753 · 3,5 · 84. Binlik ayırıcılı biçim önce denenir.
SAYI = re.compile(r"(?<![\w.,])(?:\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)(?![\d])")
EN_COK_CEVAP = 160  # kimlik
ICERIK_SINIRI = 700  # içerik satırının en çok karakteri (girdi zaten 80 kimlikte kesilir)
YONTEM_ADI = {"calistirma": "hesapladım", "hafiza": "hafızamdan", "yontem": "bildiğim bir yöntemle",
              "birlesim": "yakın olgulardan birleştirerek", "kalip": "kendi çıkardığım bir kalıptan",
              "okuma": "okuyarak", "sinir": "sınır kuralı", "bilmiyorum": "bilmiyorum"}


# --------------------------------------------------------------------------------------- metin

def sayi_degeri(s: str) -> float:
    """Türkçe yazımlı sayının değeri: "3.753" → 3753, "0,5" → 0.5."""
    return float(s.replace(".", "").replace(",", "."))


def icerik_metni(ic: dict[str, Any] | None) -> str:
    """Yapılandırılmış içeriği modelin okuyacağı kısa bir satıra çevirir."""
    if not ic:
        return ""
    p: list[str] = []
    n = ic.get("niyet")
    if isinstance(n, dict) and n.get("niyet"):
        p.append(f"niyet {n['niyet']}")
    if ic.get("anlamadim"):
        p.append(f"anlamadım: {ic['anlamadim']}")
    b = ic.get("bilgi")
    if b:
        if not b.get("dizin", True):
            p.append(f"bilgi sorusu ({b.get('konu')}): dizin kurulu değil")
        elif not b.get("bulundu"):
            p.append(f"bilgi sorusu ({b.get('konu')}): bulunamadı; {b.get('neden', '')}")
        else:
            p.append(f"bilgi sorusu ({b.get('konu')})" + (f": cevap {b['cevap']}" if b.get("cevap") else "")
                     + "".join(f" · kanıt: “{k['cumle']}” (Vikipedi, {k['madde']})" for k in b.get("kanitlar", [])[:3]))
    cevaplar = ic.get("cevaplar") or []
    if len(cevaplar) > 4 or ic.get("cevap_sayisi"):
        p.append(f"{ic.get('cevap_sayisi', len(cevaplar))} adımlı hesap")
        cevaplar = []  # sonuç "son hesap"ta; ara adımlar açıklama planında özetlenir
    for c in cevaplar:
        yontem = YONTEM_ADI.get(str(c.get("yontem")), str(c.get("yontem")))
        p.append(f"{c.get('soru')} = {c.get('deger')} ({yontem}, {'kesin' if c.get('kesin') else 'yaklaşık'})")
    if ic.get("son_hesap"):
        s = ic["son_hesap"]
        p.append(f"son hesap {s.get('soru')} = {s.get('deger')}")
    if ic.get("kullanici_islemleri"):
        p.append("öğrettiğin işlemler: " + " ".join(ic["kullanici_islemleri"]))
    if ic.get("hesap_acik") is False:
        p.append("hesap kapalı")
    if ic.get("olgu_sayisi") is not None:
        p.append(f"hafızada {ic['olgu_sayisi']} olgu")
    ac = ic.get("aciklama") or {}
    if ac:
        p.append(f"uzunluk {ac.get('uzunluk', 'kisa')}")
        if ac.get("adimlar"):
            p.append("adımlar: " + "; ".join(ac["adimlar"]))
        if ac.get("sonraki"):
            p.append(f"öneri: {ac['sonraki']}")
    metin = " · ".join(p)
    return metin if len(metin) <= ICERIK_SINIRI else metin[: ICERIK_SINIRI - 1].rstrip() + "…"


class Yuvalar:
    """Bir örnekteki sayıların yuva tablosu: aynı değer her yerde aynı yuvaya gider."""

    def __init__(self) -> None:
        self.deger_yuva: dict[float, int] = {}
        self.yazim: list[str] = []  # yuva → ilk görülen yazımı
        self.alinti_yuva: dict[str, int] = {}
        self.alinti_yazim: list[str] = []  # alıntı yuvası → alıntının kendisi (ters tırnaklarıyla)

    def alinti_tut(self, metin: str, ekle: bool) -> tuple[list[str], list[int]] | None:
        """Metni alıntılar arasındaki düz parçalara böler: (düz parçalar, alıntı yuvaları).
        ``ekle`` yanlışsa tabloda olmayan alıntı None döndürür (cevap girdide olmayan kod yazamaz)."""
        parcalar: list[str] = []
        yuvalar: list[int] = []
        pos = 0
        for m in ALINTI.finditer(metin):
            a = m.group()
            if a not in self.alinti_yuva:
                if not ekle or len(self.alinti_yazim) >= ALINTI_SAYISI:
                    return None
                self.alinti_yuva[a] = len(self.alinti_yazim)
                self.alinti_yazim.append(a)
            parcalar.append(metin[pos:m.start()])
            yuvalar.append(self.alinti_yuva[a])
            pos = m.end()
        parcalar.append(metin[pos:])
        return parcalar, yuvalar

    def yer_tut(self, metin: str, ekle: bool) -> tuple[str, list[int]] | None:
        """Sayıları "0" ile değiştirir; sırayla yuva numaraları. ``ekle`` yanlışsa tabloda olmayan
        bir sayı (ya da yuvalar dolmuşsa yeni bir sayı) None döndürür."""
        out: list[str] = []
        yuvalar: list[int] = []
        pos = 0
        for m in SAYI.finditer(metin):
            d = sayi_degeri(m.group())
            if d not in self.deger_yuva:
                if not ekle or len(self.yazim) >= YUVA_SAYISI:
                    return None
                self.deger_yuva[d] = len(self.yazim)
                self.yazim.append(m.group())
            out.append(metin[pos:m.start()])
            out.append("0")
            yuvalar.append(self.deger_yuva[d])
            pos = m.end()
        out.append(metin[pos:])
        return "".join(out), yuvalar


# --------------------------------------------------------------------------------------- kodlayıcı

class SozKodlayici:
    def __init__(self, bolucu: Bolucu, alinti: bool = True) -> None:
        self.b = bolucu
        self.alinti = alinti
        self.ek = EK_SIMGELER if alinti else EK_SIMGELER_1
        self.taban = bolucu.boyut
        self.simge_id = {s: self.taban + i for i, s in enumerate(self.ek)}
        self.id_simge = {v: k for k, v in self.simge_id.items()}
        self.boyut = self.taban + len(self.ek)
        self.sifir = bolucu.kimlik["0"]
        self.dokuz = bolucu.kimlik[ALINTI_YER]
        self.rakamlar = {bolucu.kimlik[str(d)] for d in range(10) if str(d) in bolucu.kimlik}
        self.yuva_id = [self.simge_id[y] for y in YUVALAR]
        self.alinti_id = [self.simge_id[a] for a in ALINTILAR] if alinti else []

    def metin(self, metin: str, yv: Yuvalar, ekle: bool = True) -> list[int] | None:
        """Metni kimliklere çevirir; sayılar sayı yuvası, alıntılar (sürüm 2) alıntı yuvası olur."""
        if self.alinti:
            a = yv.alinti_tut(metin, ekle)
            if a is None:
                return None
            duz, alintilar = a
        else:
            duz, alintilar = [metin], []
        parca: list[str] = []
        sayilar: list[int] = []
        for j, d in enumerate(duz):
            r = yv.yer_tut(d, ekle)
            if r is None:
                return None
            parca.append(r[0])
            sayilar += r[1]
            if j < len(alintilar):
                parca.append(ALINTI_YER)
        ids = self.b.kodla("".join(parca))
        out: list[int] = []
        k = j2 = 0
        for i in ids:
            if i == self.sifir and k < len(sayilar):
                out.append(self.yuva_id[sayilar[k]])
                k += 1
            elif i == self.dokuz and j2 < len(alintilar):
                out.append(self.alinti_id[alintilar[j2]])
                j2 += 1
            else:
                out.append(i)
        return out if k == len(sayilar) and j2 == len(alintilar) else None

    def girdi(self, onceki: Sequence[tuple[str, str]], kullanici: str, icerik: str, kalip: str,
              baglam: int, roller: Sequence[tuple[str, str]] | None = None) -> tuple[list[int], Yuvalar] | None:
        """Modelin girdisi (``<dal>`` dahil) ve yuva tablosu. Sığmazsa önce eski turlar kısalır.

        ``onceki``: (kullanıcı, Dal) çiftleri. Çok kişili konuşmalarda bunun yerine ``roller``:
        ("k", metin) başkasının, ("d", metin) cevabı yazacak olanın önceki mesajları.
        """
        yv = Yuvalar()
        ic = self.metin(icerik, yv) if icerik else []
        nt = self.metin(kalip, yv) if kalip else []
        ku = self.metin(kullanici, yv)
        if ic is None or nt is None or ku is None:
            return None
        sira = list(roller) if roller is not None else [x for u, c in onceki for x in (("k", u), ("d", c))]
        turlar: list[list[int]] = []
        for rol, m in sira:
            ids = self.metin(m, yv)
            if ids is None:
                turlar = []  # yuvalar doldu: geçmişi bırak
                continue
            turlar.append([self.simge_id[DAL if rol == "d" else KULLANICI], *ids[:120]])
        sinir = baglam - EN_COK_CEVAP - 1
        govde = [self.simge_id[ICERIK], *ic[:80], self.simge_id[NOT], *nt[:120], self.simge_id[KULLANICI],
                 *ku[:80], self.simge_id[DAL]]
        gecmis: list[int] = []
        for t in reversed(turlar):
            if 1 + len(t) + len(gecmis) + len(govde) > sinir:
                break
            gecmis = t + gecmis
        return [BOS_ID, *gecmis, *govde], yv

    def hedef(self, metin: str, yv: Yuvalar) -> list[int] | None:
        """Cevabın kimlikleri + ``<son>``. Girdide olmayan bir sayı varsa None (öğretilemez)."""
        ids = self.metin(metin, yv, ekle=False)
        if ids is None:
            return None
        return [*ids[:EN_COK_CEVAP - 1], self.simge_id[SON]]

    def coz(self, ids: list[int], yv: Yuvalar) -> str:
        """Model çıktısı → metin; sayı yuvaları sayının özgün yazımıyla, alıntı yuvaları alıntının
        kendisiyle (birebir)."""
        parca: list[str] = []
        tampon: list[int] = []
        for i in ids:
            if i in self.id_simge:
                s = self.id_simge[i]
                if s in YUVALAR:
                    tampon.append(self.sifir)
                    j = YUVALAR.index(s)
                    parca.append(yv.yazim[j] if j < len(yv.yazim) else "?")
                elif s in ALINTILAR:
                    tampon.append(self.dokuz)
                    j = ALINTILAR.index(s)
                    parca.append(yv.alinti_yazim[j] if j < len(yv.alinti_yazim) else "?")
                continue
            tampon.append(i)
        yazi = self.b.coz(tampon)
        # "0" ve "9" yer tutucularını sırayla gerçek sayılar ve alıntılarla değiştir (model rakam yazamaz)
        out, k = [], 0
        for ch in yazi:
            if ch in ("0", ALINTI_YER) and k < len(parca):
                out.append(parca[k])
                k += 1
            else:
                out.append(ch)
        return "".join(out)


# --------------------------------------------------------------------------------------- bekçi

#: Tırnak içindeki söz: kullanıcıya "şunu diyebilirsin" diye önerilen ya da birinden aktarılan ifade
_TIRNAK = re.compile(r"[“\"]([^”\"\n]{1,120})[”\"]")
#: Aynı parçanın art arda en az üç kez yazılması ("8.076.3848.076.3848.076.384")
_TEKRAR = re.compile(r"(.{4,}?)\1{2,}")


#: Anonimleştirilmiş adlar ("Kişi 7"): ad tek başına cevap değildir
_KISI = re.compile(r"\bKişi \d+\b")


def _dengeli(t: str) -> bool:
    """Açılan her tırnak ve parantez sırasıyla kapanıyor mu (“…” ve (…); düz tırnak sayısı çift mi)."""
    yigin: list[str] = []
    for c in t:
        if c in "“(":
            yigin.append(c)
        elif c in "”)" and (not yigin or yigin.pop() != ("“" if c == "”" else "(")):
            return False
    return not yigin and t.count('"') % 2 == 0


def _yalin(t: str) -> str:
    """Karşılaştırma için: küçük harf, noktalama ve fazla boşluk yok."""
    t = t.replace("İ", "i").replace("I", "ı").lower()
    return " ".join(re.sub(r"[^\w\s]", " ", t).split())


def soz_bekcisi(cevap: str, girdiler: Sequence[str], dayanak: Sequence[str] | None = None,
                iddia_desenleri: Sequence[re.Pattern[str]] | None = None) -> str | None:
    """Model cevabını reddetmek için neden; uygunsa None.

    Genel kural: cevap, girdide dayanağı olmayan hiçbir somut şey söylemez.

    * Rakamla yazılan sayılar zaten yalnızca yuvalardan gelebilir. Yazıyla yazılmış sayılardan
      10'dan büyük olanlar girdide (içerik, not, kullanıcının cümlesi, önceki turlar) bulunmalıdır;
      "bir", "iki" gibi küçük sayı sözcükleri gündelik dilde çok geçtiği için serbesttir.
    * "a × b = c" gibi bir hesap iddiası ``dayanak`` metinlerinde (bu turun içeriği ve kalıbı)
      aynen geçmelidir: sayılar önceki turlardan gelse bile, hesabı bu tur yapmadıysa söylenemez.
      İddianın metinde nasıl yazıldığını dünya söyler (``dal.dunya.Dunya.iddia_deseni``);
      verilmezse aritmetiğin deseni kullanılır. Bekçi hiçbir alana özgü değildir.
    * Tırnak içinde verilen söz (“nasıl buldun?” gibi öneriler, aktarılan ifadeler) girdide geçmelidir:
      Dal anlamadığı bir sözü "şunu diyebilirsin" diye uyduramaz.
    * Biçim: çoğu noktalama/simge olan ya da aynı parçayı art arda yineleyen cevap anlamsızdır.
    * Alıntılar (ters tırnaklı parçalar, kod blokları): cevaptaki her alıntı girdide birebir geçmeli;
      kalıptaki kod blokları ve hata adları (``IndexError`` gibi) cevapta atlanamaz.
    """
    from dal.dil.anlama import tokenize

    if not cevap.strip():
        return "boş cevap"
    # Kod ve ters tırnaklı parçalar biçim denetimlerine girmez (kodun noktalaması, tırnağı, sayısı
    # Türkçe cümle gibi okunmaz); onlar için ayrı kural: girdide birebir geçmeliler.
    for a in ALINTI.findall(cevap):
        if not any(a in g for g in girdiler):
            return f"girdide olmayan bir kod parçası yazdı ({a[:40]})"
    for d in (girdiler if dayanak is None else dayanak):
        for a in ALINTI.findall(d):
            if (a.startswith("```") or re.search(r"(Error|Exception|Warning)\b", a)) and a not in cevap:
                return f"kalıptaki kodu ya da hata adını atladı ({a[:40]})"
    cevap = ALINTI.sub(" § ", cevap)
    if len(cevap) > 900:
        return "cevap çok uzun"
    dolu = [c for c in cevap if not c.isspace() and not c.isdigit()]  # rakamlar sayılmaz: "4.094 × 7 = …" anlamlı
    harf = sum(c.isalpha() for c in dolu)
    if harf < 0.4 * len(dolu) or not re.search(r"[^\W\d_]{3,}", cevap):
        return "cevabın çoğu noktalama ya da simge"
    if _TEKRAR.search(cevap):
        return "aynı parçayı art arda yineledi"
    if not _dengeli(cevap):
        return "tırnak ya da parantez dengesiz"
    if _KISI.search(cevap) and len(re.findall(r"[^\W\d_]{2,}", _KISI.sub(" ", cevap))) < 2:
        return "cevapta addan başka söz yok"
    izinli: set[float] = set()
    for g in girdiler:
        for t in tokenize(g):
            if t.kind == "num" and isinstance(t.value, (int, float)):
                izinli.add(float(t.value))
        izinli.update(sayi_degeri(m.group()) for m in SAYI.finditer(g))
    for t in tokenize(cevap):
        if t.kind == "num" and isinstance(t.value, (int, float)) and abs(t.value) > 10 \
                and float(t.value) not in izinli:
            return f"girdide olmayan bir sayı yazdı ({t.value})"
    from dal.dunya import ARITMETIK_IDDIA

    dayanak_metni = "".join("".join(d.split()) for d in (girdiler if dayanak is None else dayanak))
    for desen in (ARITMETIK_IDDIA,) if iddia_desenleri is None else iddia_desenleri:
        for m in desen.finditer(cevap):
            if "".join(m.group().split()) not in dayanak_metni:
                return f"bu turda yapılmamış bir hesap yazdı ({m.group().strip()})"
    girdi_yalin = " " + " ".join(_yalin(g) for g in girdiler) + " "
    for m in _TIRNAK.finditer(cevap):
        q = _yalin(m.group(1))
        if q and f" {q} " not in girdi_yalin:
            return f"girdide olmayan bir sözü tırnak içinde verdi (“{m.group(1).strip()}”)"
    return None


# --------------------------------------------------------------------------------------- model

def genislet(model: Any, kod: SozKodlayici) -> Any:
    import torch

    from dal.onegitim.model import DilAyar, DilModeli

    eski = model.gomme.weight.data
    yeni = DilModeli(DilAyar(**{**model.ayar.sozlukten(), "sozluk": kod.boyut}))
    durum = model.state_dict()
    g = torch.empty(kod.boyut, eski.shape[1])
    g[: eski.shape[0]] = eski
    gen = torch.Generator().manual_seed(0)
    rakam = torch.stack([eski[i] for i in sorted(kod.rakamlar)]).mean(0)
    tirnak = [kod.b.kimlik[c] for c in ("`", "“") if c in kod.b.kimlik and kod.b.kimlik[c] < eski.shape[0]]
    alinti_taban = eski[tirnak].mean(0) if tirnak else rakam
    for s, i in kod.simge_id.items():
        if s in YUVALAR:
            g[i] = rakam + 0.02 * torch.randn(eski.shape[1], generator=gen)
        elif s in ALINTILAR:
            g[i] = alinti_taban + 0.02 * torch.randn(eski.shape[1], generator=gen)
        else:
            parca = [p for p in kod.b.kodla(_KARSILIK.get(s, s)) if p < eski.shape[0]] or [kod.sifir]
            g[i] = eski[parca].mean(0)
    durum["gomme.weight"] = g
    yeni.load_state_dict(durum)
    return yeni


def kaydet(model: Any, kod: SozKodlayici, yol: str | Path, ustbilgi: dict[str, Any]) -> None:
    from dal.onegitim.model import dalm_yaz

    dalm_yaz(model, yol, {
        "tur": TUR, "surum": SURUM if kod.alinti else 1, "ek_simgeler": list(kod.ek),
        "bolucu": {"alfabe": kod.b.alfabe, "birlestirmeler": [[s, g] for s, g in kod.b.birlestirmeler],
                   "boyut": kod.b.boyut, "bilgi": kod.b.bilgi},
        **ustbilgi,
    })


def yukle(yol: str | Path) -> tuple[Any, SozKodlayici, dict[str, Any]]:
    import torch

    from dal.dil.model.dosya import oku
    from dal.onegitim.model import DilAyar, DilModeli

    meta, tens = oku(yol)
    if meta.get("tur") != TUR:
        raise ValueError(f"{yol}: söz modeli değil")
    ek = tuple(meta["ek_simgeler"])
    if ek not in (EK_SIMGELER, EK_SIMGELER_1):
        raise ValueError(f"{yol}: simge listesi bu sürümle uyuşmuyor")
    bb = meta["bolucu"]
    kod = SozKodlayici(Bolucu(bb["alfabe"], [(s, g) for s, g in bb["birlestirmeler"]], bb.get("bilgi"), bb["boyut"]),
                       alinti=ek == EK_SIMGELER)
    model = DilModeli(DilAyar(**meta["ayar"]))
    durum = {ad: torch.frombuffer(v, dtype=torch.float32).clone().view(sekil) for ad, (sekil, v) in tens.items()}
    if "uygunluk.weight" in durum:
        uygunluk_ekle(model)
    model.load_state_dict(durum)
    model.eval()
    return model, kod, meta


def uret(model: Any, kod: SozKodlayici, girdi: list[int], yv: Yuvalar, en_cok: int = EN_COK_CEVAP,
         sicaklik: float = 0.0, ilk_k: int = 40, uretec: Any = None) -> tuple[str, bool]:
    """Kısıtlı yazma (``sicaklik`` 0: açgözlü). (metin, <son>'a ulaştı mı).

    Yasak: rakam simgeleri, girdide karşılığı olmayan yuvalar, öteki özel simgeler; aynı üçlü
    tekrar etmez (küçük modeller döngüye girer)."""
    ids, bitti = uret_kimlik(model, kod, girdi, yv, en_cok, sicaklik, ilk_k, uretec)
    return kod.coz(ids, yv).strip(), bitti


def uret_kimlik(model: Any, kod: SozKodlayici, girdi: list[int], yv: Yuvalar, en_cok: int = EN_COK_CEVAP,
                sicaklik: float = 0.0, ilk_k: int = 40, uretec: Any = None) -> tuple[list[int], bool]:
    import torch

    cihaz = model.gomme.weight.device
    yasak = torch.zeros(kod.boyut, dtype=torch.bool)
    yasak[list(kod.rakamlar)] = True
    yasak[:4] = True  # <pad> <bos> <eos> <unk>
    for s, i in kod.simge_id.items():
        if s == SON:
            continue
        if s in YUVALAR and YUVALAR.index(s) < len(yv.yazim):
            continue
        if s in ALINTILAR and ALINTILAR.index(s) < len(yv.alinti_yazim):
            continue  # girdide olan alıntılar kopyalanabilir; olmayanlar yazılamaz
        yasak[i] = True
    yasak = yasak.to(cihaz)
    dizi = list(girdi)
    out: list[int] = []
    bitti = False
    with torch.no_grad():
        for _ in range(en_cok):
            x = torch.tensor([dizi[-model.ayar.baglam:]], device=cihaz)
            logit, _ = model(x)
            son = logit[0, -1].float().masked_fill(yasak, float("-inf"))
            if len(out) >= 2:
                for j in range(len(out) - 2):
                    if out[j] == out[-2] and out[j + 1] == out[-1]:
                        son[out[j + 2]] = float("-inf")
            if sicaklik > 0:
                son = son / sicaklik
                esik = torch.topk(son, min(ilk_k, son.numel())).values[-1]
                son = son.masked_fill(son < esik, float("-inf"))
                t = int(torch.multinomial(torch.softmax(son, -1).cpu(), 1, generator=uretec))
            else:
                t = int(son.argmax())
            if t == kod.simge_id[SON]:
                bitti = True
                break
            out.append(t)
            dizi.append(t)
    return out, bitti


# --------------------------------------------------------------------------------------- uygunluk

def uygunluk_ekle(model: Any) -> Any:
    """Modele uygunluk başı ekler (yoksa): "bu cevap bu konuşmaya uyuyor mu?" puanı."""
    from torch import nn

    if not hasattr(model, "uygunluk"):
        model.uygunluk = nn.Linear(model.ayar.d, 1)
        nn.init.zeros_(model.uygunluk.weight)
        nn.init.zeros_(model.uygunluk.bias)
        model.uygunluk.to(model.gomme.weight.device)
    return model


def uygunluk_toplu(model: Any, diziler: list[list[int]]) -> Any:
    """Her dizinin (girdi + cevap + <son>) son konumundaki gizli durumdan uygunluk puanı (logit)."""
    import torch

    cihaz = model.gomme.weight.device
    n = max(len(d) for d in diziler)
    x = torch.zeros((len(diziler), n), dtype=torch.long)
    son = []
    for i, d in enumerate(diziler):
        x[i, : len(d)] = torch.tensor(d)
        son.append(len(d) - 1)
    h = model.gizli(x.to(cihaz))
    h = h[torch.arange(len(diziler), device=cihaz), torch.tensor(son, device=cihaz)]
    return model.uygunluk(h.float()).squeeze(-1)


class SozModeli:
    """Dal'ın cevabını yazan model. ``yaz`` bekçiden geçmeyen cevapta None döndürür (Dal kalıba düşer)."""

    def __init__(self, yol: str | Path | None = None, cihaz: str = "auto", *, model: Any = None,
                 kod: SozKodlayici | None = None) -> None:
        import torch

        self.meta: dict[str, Any] = {}
        if model is not None and kod is not None:
            self.model, self.kod = model, kod
        else:
            assert yol is not None
            self.model, self.kod, self.meta = yukle(yol)
            c = ("cuda" if torch.cuda.is_available() else "cpu") if cihaz == "auto" else cihaz
            self.model.to(c)
        self.ad = "söz modeli"
        self.son_neden = ""
        self.son_ham = ""
        self._uretec = torch.Generator().manual_seed(0)

    @property
    def uygunluk_var(self) -> bool:
        return hasattr(self.model, "uygunluk")

    def _girdi(self, onceki: Sequence[tuple[str, str]], kullanici: str, ic: str,
               kalip: str) -> tuple[list[int], Yuvalar] | None:
        return self.kod.girdi(onceki, kullanici, ic, kalip, self.model.ayar.baglam)

    def yaz(self, onceki: Sequence[tuple[str, str]], kullanici: str, icerik: dict[str, Any] | None,
            kalip: str) -> str | None:
        ic = icerik_metni(icerik)
        r = self._girdi(onceki, kullanici, ic, kalip)
        if r is None:
            self.son_neden, self.son_ham = "girdi kodlanamadı", ""
            return None
        metin, bitti = uret(self.model, self.kod, r[0], r[1])
        self.son_ham = metin
        if not bitti:
            self.son_neden = "cevap yarıda kaldı"
            return None
        neden = soz_bekcisi(metin, [kullanici, ic, kalip, *(x for t in onceki for x in t)], dayanak=[ic, kalip])
        self.son_neden = neden or ""
        return None if neden else metin

    def adaylar(self, onceki: Sequence[tuple[str, str]], kullanici: str, icerik: dict[str, Any] | None,
                kalip: str, k: int = 3, sicaklik: float = 0.9) -> list[tuple[str, float | None]]:
        """En çok ``k`` farklı aday cevap (açgözlü + örneklenmiş), bekçiden geçenler, uygunluğa göre sıralı."""
        ic = icerik_metni(icerik)
        r = self._girdi(onceki, kullanici, ic, kalip)
        if r is None:
            return []
        g, yv = r
        girdiler = [kullanici, ic, kalip, *(x for t in onceki for x in t)]
        gorulen: dict[str, list[int]] = {}
        for deneme in range(k * 3):
            ids, bitti = uret_kimlik(self.model, self.kod, g, yv, sicaklik=0.0 if deneme == 0 else sicaklik,
                                     uretec=self._uretec)
            metin = self.kod.coz(ids, yv).strip()
            if bitti and metin and metin not in gorulen \
                    and soz_bekcisi(metin, girdiler, dayanak=[ic, kalip]) is None:
                gorulen[metin] = ids
            if len(gorulen) >= k:
                break
        if not gorulen:
            return []
        if not self.uygunluk_var:
            return [(m, None) for m in gorulen]
        import torch

        with torch.no_grad():
            puan = uygunluk_toplu(self.model, [g + ids + [self.kod.simge_id[SON]] for ids in gorulen.values()])
        out = [(m, float(p)) for m, p in zip(gorulen, puan.cpu(), strict=True)]
        return sorted(out, key=lambda x: -(x[1] or 0.0))


# --------------------------------------------------------------------------------------- veri

def kayitlari_oku(klasor: str | Path) -> list[dict[str, Any]]:
    """Öğretme modunun kayıtları; ``kalip`` yoksa (söz modelinden önceki kayıtlar) ``dal_cevabi``.

    Seçmeli moddan gelen kayıtlarda seçilmeyen adaylar ``reddedilen`` listesindedir: beğeni
    (uygunluk) öğrenimi için "bu, şundan iyi" çiftleri."""
    out: list[dict[str, Any]] = []
    p = Path(klasor)
    if not p.exists():
        return out
    for yol in sorted(p.glob("sohbet-*.jsonl")):
        for satir in yol.read_text(encoding="utf-8").splitlines():
            if not satir.strip():
                continue
            r = json.loads(satir)
            if r.get("yazan") != "kullanici" or not str(r.get("ideal", "")).strip():
                continue
            reddedilen = [a["metin"] for a in r.get("adaylar", []) if a.get("metin") and a["metin"] != r["ideal"]]
            out.append({"konusma": r.get("konusma", ""), "karar": r.get("karar", ""),
                        "onceki": [(t["kullanici"], t["cevap"]) for t in r.get("onceki", [])],
                        "kullanici": r["kullanici"], "icerik": r.get("icerik") or {},
                        "kalip": r.get("kalip") or r.get("dal_cevabi", ""), "ideal": r["ideal"],
                        "reddedilen": reddedilen})
    return out


def kalip_ornekleri(n: int, tohum: int) -> list[dict[str, Any]]:
    """Dal'ın kendi kalıp cevaplarından kopya örnekleri: hedef = kalıp. Konuşmalar 6–12 turluk."""
    from dal.dil.sohbet import Dal
    from dal.dil.uretec import uret as cumle_uret

    rng = random.Random(tohum)
    egitim, _ = cumle_uret(n, tohum)
    out: list[dict[str, Any]] = []
    i = 0
    while i < len(egitim):
        dal = Dal(None)
        onceki: list[tuple[str, str]] = []
        for _ in range(rng.randint(6, 12)):
            if i >= len(egitim):
                break
            metin = egitim[i]["metin"]
            i += 1
            y = dal.soyle(metin)
            out.append({"konusma": f"kalip-{i}", "karar": "kalip", "onceki": list(onceki[-4:]), "kullanici": metin,
                        "icerik": dict(dal.son_icerik), "kalip": y.metin, "ideal": y.metin})
            onceki.append((metin, y.metin))
            if y.bitti:
                break
    return out


def kod_kalip_ornekleri(n: int, tohum: int, en_uzun: int = 600) -> list[dict[str, Any]]:
    """Kod cevaplarından kopya örnekleri (alıntı yuvalarını öğrenmek için): atlas soruları ("split ne
    yapar") ve bu bilgisayardaki Python standart kütüphanesinden küçük, güvenli fonksiyonların kısa
    açıklamaları. Sınav dosyaları (``acikla_sinavi``, ``kodmodel.gorevler``) kullanılmaz. Söz modelinin
    girdisine sığmayan uzun cevaplar alınmaz."""
    import ast
    import sysconfig

    from dal.dil.anlayicilar import hazirla
    from dal.dil.sohbet import Dal
    from dal.kodmodel.sinav import guvenli_mi

    if n <= 0:
        return []
    rng = random.Random(tohum)
    dal = Dal(None, anlayicilar=hazirla("yok")[0])
    istekler: list[str] = []
    from dal.kod.acikla import atlas

    adlar = sorted(atlas())
    for ad in rng.sample(adlar, min(len(adlar), n // 3)):
        kisa = ad.split(".")[-1] if "." in ad and rng.random() < 0.5 else ad
        istekler.append(f"{kisa} {rng.choice(['ne yapar', 'ne işe yarar', 'nedir'])}")
    kok = Path(sysconfig.get_paths()["stdlib"])
    fonklar: list[str] = []
    for p in sorted(kok.glob("*.py")):
        try:
            agac = ast.parse(p.read_text(encoding="utf-8"))
            kaynak = p.read_text(encoding="utf-8")
        except (SyntaxError, UnicodeDecodeError, OSError):
            continue
        for d in agac.body:
            if isinstance(d, ast.FunctionDef) and not d.name.startswith("_") and (d.end_lineno or 0) - d.lineno < 10:
                k = ast.get_source_segment(kaynak, d)
                if k and guvenli_mi(k) is None:
                    fonklar.append(k)
    rng.shuffle(fonklar)
    for k in fonklar[: n - len(istekler)]:
        istekler.append(f"{rng.choice(['açıkla', 'bunu açıkla', 'şu kod ne yapıyor'])}:\n{k}")
    out: list[dict[str, Any]] = []
    for i, m in enumerate(istekler):
        y = dal.soyle(m)
        if 0 < len(y.metin) <= en_uzun and "`" in y.metin:
            out.append({"konusma": f"kod-{i}", "karar": "kalip", "onceki": [], "kullanici": m,
                        "icerik": {}, "kalip": y.metin, "ideal": y.metin})
    return out


def _sayfa_adi(sayfa: str) -> str:
    return sayfa.split(":", 1)[1] if ":" in sayfa else sayfa


def dizi_ornekleri(dizi: dict[str, Any], baglam_mesaj: int = 6) -> list[dict[str, Any]]:
    """Bir tartışma dizisinden çıkan bütün cevap örnekleri.

    Her mesaj (ilki dışında) bir hedeftir ve iki görünümden öğretilir:

    - **doğrusal:** önündeki bütün mesajlar, son mesaj cevaplanan;
    - **ağaç:** yalnızca cevap verdiği mesaja giden zincir (girintiden çıkarılır). Doğrusal
      görünümden farklıysa ayrı örnek olur: model kime cevap verdiğini ayırt etmeyi öğrenir.

    Cevaplanan mesaj hedefle aynı kişininse (kendi sözüne ekleme) o görünüm atlanır. Her örnek
    aynı dizinin sonraki mesajlarını da taşır: "sırası bozuk" uygunluk karşıtları için.
    """
    ms = dizi["mesajlar"]
    ic = f"konu: {dizi.get('konu') or 'yok'} · sayfa: {_sayfa_adi(dizi.get('sayfa', ''))}"
    out: list[dict[str, Any]] = []
    for i in range(1, len(ms)):
        hedef = ms[i]
        sonraki = [m["metin"] for m in ms[i + 1:] if m["metin"] != hedef["metin"]]
        gorunumler: list[list[dict[str, Any]]] = [ms[:i]]
        zincir: list[dict[str, Any]] = []
        j = hedef.get("ust")
        while j is not None and len(zincir) < baglam_mesaj + 1:
            zincir.insert(0, ms[j])
            j = ms[j].get("ust")
        if zincir and [id(x) for x in zincir] != [id(x) for x in ms[:i][-len(zincir):]]:
            gorunumler.append(zincir)
        for g in gorunumler:
            if g[-1]["kisi"] == hedef["kisi"]:
                continue
            roller = [("d" if m["kisi"] == hedef["kisi"] else "k", m["metin"]) for m in g[:-1]][-baglam_mesaj:]
            out.append({"konusma": dizi.get("id", ""), "karar": "diyalog", "onceki": [], "roller": roller,
                        "kullanici": g[-1]["metin"], "icerik_metni": ic, "kalip": "", "ideal": hedef["metin"],
                        "sonraki": sonraki})
    return out


OLCUM_DIZI = 600  # ölçüm parçasının ilk bu kadar dizisi ölçüme ayrılır; kalanı eğitime girer
#: Eğitim bitince model, ölçüm örneklerinin en az bu oranı bekçiden geçerse Dal'a kendiliğinden kurulur
#: (söz modeli aşamasının "bitti" ölçütü: 20 örnekte en az 18).
KURULUM_ORANI = 0.9


def konusma_ornekleri(klasor: str | Path, en_cok_dizi: int, tohum: int,
                      olcum: bool = False) -> list[dict[str, Any]]:
    """Konuşma derleminden örnekler.

    Ölçüm parçasının ilk ``OLCUM_DIZI`` dizisi ölçüm içindir ve eğitimde hiç kullanılmaz
    (``olcum=True`` yalnızca onları döndürür); parçanın geri kalanı eğitime girer. Böylece küçük
    bir derlemde bile verinin büyük kısmı boşa gitmez.
    """
    klasor = Path(klasor)
    meta = json.loads((klasor / "kaynak.json").read_text(encoding="utf-8")) if (klasor / "kaynak.json").exists() else {}
    parcalar = sorted(klasor.glob("parca-*.jsonl.gz"))
    olcum_adi = meta.get("olcum_parcasi") or (parcalar[-1].name if len(parcalar) > 1 else None)
    secilen = [p for p in parcalar if p.name == olcum_adi] if olcum else list(parcalar)
    random.Random(tohum).shuffle(secilen)
    out: list[dict[str, Any]] = []
    dizi = 0
    for p in secilen:
        with gzip.open(p, "rt", encoding="utf-8") as f:
            for i, satir in enumerate(f):
                olcumde = p.name == olcum_adi and i < OLCUM_DIZI
                if olcumde != olcum:
                    if olcum:
                        break
                    continue
                out += dizi_ornekleri(json.loads(satir))
                dizi += 1
                if dizi >= en_cok_dizi:
                    return out
    return out


Ornek = tuple[Sequence[int], Sequence[int], Yuvalar, dict[str, Any]]


def _ornek(kod: SozKodlayici, r: dict[str, Any], baglam: int) -> Ornek | None:
    """Kodlanmış örnek. Kimlikler sıkışık dizide (``array``) tutulur: on binlerce konuşma örneği
    Python listesi olarak gigabaytlarca bellek tutardı."""
    ic = r["icerik_metni"] if "icerik_metni" in r else icerik_metni(r.get("icerik"))
    g = kod.girdi(r.get("onceki", []), r["kullanici"], ic, r.get("kalip", ""), baglam, roller=r.get("roller"))
    if g is None:
        return None
    h = kod.hedef(r["ideal"], g[1])
    tip = "H" if kod.boyut < 65_536 else "I"
    return None if h is None else (array(tip, g[0]), array(tip, h), g[1], r)


# --------------------------------------------------------------------------------------- eğitim

def main(argv: list[str] | None = None) -> int:
    import torch
    import torch.nn.functional as F

    from dal.onegitim.model import dalm_oku

    ap = argparse.ArgumentParser(prog="python -m dal.onegitim soz")
    ap.add_argument("--taban", required=True, help="ön eğitilmiş model.dalm")
    ap.add_argument("--bolucu", required=True)
    ap.add_argument("--veri", required=True, help="öğretme modunun kayıt klasörü (sohbet-*.jsonl; yoksa boş sayılır)")
    ap.add_argument("--cikti", required=True)
    ap.add_argument("--diyalog", default=None, help="konuşma derlemi klasörü (python -m dal.derlem tartisma çıktısı)")
    ap.add_argument("--diyalog-dizi", type=int, default=30_000, help="eğitimde kullanılacak en çok dizi")
    ap.add_argument("--kalip-ornek", type=int, default=6000,
                    help="Dal'ın kalıp cevaplarından kopya örneği sayısı (0: hiç)")
    ap.add_argument("--kod-ornek", type=int, default=600,
                    help="kod cevaplarından kopya örneği sayısı (alıntı yuvalarını öğrenmek için; 0: hiç)")
    ap.add_argument("--uygunluk-agirlik", type=float, default=0.5, help="uygunluk kaybının ağırlığı (0: kapalı)")
    ap.add_argument("--adim", type=int, default=3000)
    ap.add_argument("--dakika", type=float, default=40.0)
    ap.add_argument("--yigin", type=int, default=8)
    ap.add_argument("--en-uzun", type=int, default=384,
                    help="eğitim dizisinin en çok uzunluğu (kimlik); kısa dizi daha hızlı ve az bellek")
    ap.add_argument("--lr", type=float, default=5e-5)
    ap.add_argument("--olcum-araligi", type=int, default=100, help="kaç adımda bir ölçüm ve ara kayıt")
    ap.add_argument("--cihaz", default="auto")
    ap.add_argument("--tohum", type=int, default=0)
    ap.add_argument("--kes-adim", type=int, default=None, help=argparse.SUPPRESS)  # test: kesintiyi taklit eder
    ap.add_argument("--kurma", action="store_true",
                    help="eğitim bitince modeli Dal'a kendiliğinden kurma (varsayılan: ölçüt sağlanırsa kurulur)")
    ap.add_argument("--kur-klasoru", default=None, help=argparse.SUPPRESS)  # test: kurulum hedefi
    ap.add_argument("--devam", action="store_true",
                    help="yarıda kalan eğitimi kaldığı yerden sürdür (çıktının yanındaki .devam.pt dosyasından)")
    a = ap.parse_args(argv)

    random.seed(a.tohum)
    torch.manual_seed(a.tohum)
    rng = random.Random(a.tohum)
    cihaz = torch.device(("cuda" if torch.cuda.is_available() else "cpu") if a.cihaz == "auto" else a.cihaz)
    t0 = time.perf_counter()

    def log(m: str) -> None:
        print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)

    taban, taban_meta = dalm_oku(a.taban)
    bolucu = Bolucu.yukle(a.bolucu, taban.ayar.sozluk)
    kod = SozKodlayici(bolucu)
    model = genislet(taban, kod)
    if a.uygunluk_agirlik > 0:
        uygunluk_ekle(model)
    model = model.to(cihaz)
    baglam = min(model.ayar.baglam, a.en_uzun)  # eğitim dizileri bu uzunlukta kesilir (hız ve bellek)
    del taban

    # senin kayıtların: konuşmaya göre ayrılır (aynı konuşmanın turları iki tarafa düşmesin)
    sen = kayitlari_oku(a.veri)
    konusmalar = sorted({r["konusma"] for r in sen})
    rng.shuffle(konusmalar)
    ayrik = set(konusmalar[: max(1, len(konusmalar) // 10)]) if len(konusmalar) >= 5 else set()
    kalip = kalip_ornekleri(a.kalip_ornek, a.tohum) if a.kalip_ornek else []
    if kod.alinti and a.kod_ornek:
        log("kod cevabı örnekleri hazırlanıyor (atlas ve standart kütüphane)…")
        kalip += kod_kalip_ornekleri(a.kod_ornek, a.tohum)
    rng.shuffle(kalip)
    diyalog: list[dict[str, Any]] = []
    diyalog_olcum: list[dict[str, Any]] = []
    if a.diyalog:
        log("konuşma derlemi okunuyor…")
        diyalog = konusma_ornekleri(a.diyalog, a.diyalog_dizi, a.tohum)
        diyalog_olcum = konusma_ornekleri(a.diyalog, 400, a.tohum, olcum=True)

    def kodla(rows: list[dict[str, Any]]) -> tuple[list[Ornek], int]:
        out, atilan = [], 0
        for r in rows:
            o = _ornek(kod, r, baglam)
            if o is None:
                atilan += 1
            else:
                out.append(o)
        return out, atilan

    se, sa = kodla([r for r in sen if r["konusma"] not in ayrik])
    so, _ = kodla([r for r in sen if r["konusma"] in ayrik])
    ke, _ = kodla(kalip[len(kalip) // 10:])
    ko, _ = kodla(kalip[: len(kalip) // 10])
    if diyalog:
        log(f"{len(diyalog):,} diyalog örneği kodlanıyor…")
    de, da = kodla(diyalog)
    do, _ = kodla(diyalog_olcum)
    tercih = [o for o in se if o[3].get("reddedilen")]
    if not se and not ke and not de:
        raise SystemExit("eğitilecek örnek yok: kayıt yok, --kalip-ornek 0 ve --diyalog verilmedi")
    log(f"model {model.parametre_sayisi() / 1e6:.1f}M parametre, cihaz {cihaz}")
    log(f"senin kayıtların: {len(se)} eğitim, {len(so)} ölçüm ({sa} tur atıldı: cevapta girdide olmayan sayı); "
        f"tercih çifti olan tur: {len(tercih)}")
    log(f"kalıp örneği: {len(ke)} eğitim, {len(ko)} ölçüm; diyalog örneği: {len(de)} eğitim, {len(do)} ölçüm "
        f"({da} atıldı: cevapta bağlamda olmayan sayı)")

    # Kullanıcı kayıtlarının ağırlığı sayılarıyla büyür: tek bir kayıt her yığının %40'ını kaplamasın
    # (v32'de 1 kayıt yığınların %40'ını dolduruyordu; kalıp kopyalama bu yüzden az öğrenildi)
    w_sen = 0.4 * min(1.0, len(se) / 200)
    havuzlar = [(h, w) for h, w in ((se, w_sen), (ke, 0.5), (de, 0.5)) if h and w > 0]

    bf16 = cihaz.type == "cuda" and torch.cuda.is_bf16_supported()
    oto = torch.autocast("cuda", dtype=torch.bfloat16) if bf16 else contextlib.nullcontext()
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=0.01, betas=(0.9, 0.98))
    isinma = 50
    lr0 = float(a.lr)

    def lr_at(s: int) -> float:
        if s < isinma:
            return lr0 * (s + 1) / isinma
        f = min(1.0, (s - isinma) / max(1, a.adim - isinma))
        return lr0 * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * f)))

    def yigin(items: list[Ornek]) -> tuple[Any, Any]:
        n = max(len(g) + len(h) for g, h, _, _ in items)
        x = torch.zeros((len(items), n - 1), dtype=torch.long)
        y = torch.full((len(items), n - 1), -100, dtype=torch.long)
        for i, (g, h, _, _) in enumerate(items):
            dizi = [*g, *h]
            x[i, : len(dizi) - 1] = torch.tensor(dizi[:-1])
            y[i, len(g) - 1: len(dizi) - 1] = torch.tensor(list(h))  # yalnızca cevapta kayıp
        return x.to(cihaz), y.to(cihaz)

    def ornek_sec(k: int) -> list[Ornek]:
        secilen = rng.choices([h for h, _ in havuzlar], weights=[w for _, w in havuzlar], k=k)
        return [rng.choice(h) for h in secilen]

    def karsit(o: Ornek, havuz: list[Ornek]) -> tuple[list[int], str] | None:
        """Uygunluk için yanlış bir cevap: aynı dizinin sonraki bir mesajı ya da başka bir örneğin cevabı."""
        g, _, yv, r = o
        adaylar = []
        if r.get("sonraki") and rng.random() < 0.5:
            adaylar.append(("sira", rng.choice(r["sonraki"])))
        adaylar.append(("rastgele", rng.choice(havuz)[3]["ideal"]))
        for tur, metin in adaylar:
            if metin == r["ideal"]:
                continue
            h = kod.hedef(metin, yv)
            if h is not None:
                return [*g, *h], tur
        return None

    def havuz_of(o: Ornek) -> list[Ornek]:
        karar = o[3].get("karar")
        return (de if karar == "diyalog" else ke if karar == "kalip" else se) or se or ke or de

    def uygunluk_kaybi(k: int) -> Any:
        diziler, etiket = [], []
        for o in ornek_sec(k):
            havuz = havuz_of(o)
            diziler.append([*o[0], *o[1]])
            etiket.append(1.0)
            ks = karsit(o, havuz)
            if ks is not None:
                diziler.append(ks[0])
                etiket.append(0.0)
        with oto:
            p = uygunluk_toplu(model, diziler)
        kayip = F.binary_cross_entropy_with_logits(p.float(), torch.tensor(etiket, device=cihaz))
        if tercih:  # senin seçimlerin: seçilen, reddedilenden yüksek puan almalı
            iyi, kotu = [], []
            for o in rng.choices(tercih, k=min(4, len(tercih))):
                for metin in o[3]["reddedilen"][:2]:
                    h = kod.hedef(metin, o[2])
                    if h is not None:
                        iyi.append([*o[0], *o[1]])
                        kotu.append([*o[0], *h])
            if iyi:
                with oto:
                    pi = uygunluk_toplu(model, iyi).float()
                    pk = uygunluk_toplu(model, kotu).float()
                kayip = kayip - F.logsigmoid(pi - pk).mean()
        return kayip

    def cevap_kaybi(x: Any, y: Any, toplam: bool = False) -> Any:
        """Yalnızca cevap konumlarında sözlük olasılıkları hesaplanır: bütün dizi için 16 bin
        olasılık tutmak ekran kartı belleğini doldurur ve eğitimi durma noktasına kadar yavaşlatır."""
        with oto:
            h = model.gizli(x)
        m = y != -100
        logit = h[m].float() @ model.gomme.weight.float().T
        return F.cross_entropy(logit, y[m], reduction="sum" if toplam else "mean")

    def lm_kaybi(items: list[Ornek]) -> float:
        if not items:
            return float("nan")
        top, say = 0.0, 0
        model.eval()
        with torch.no_grad():
            for i in range(0, len(items), 32):
                x, y = yigin(items[i:i + 32])
                top += float(cevap_kaybi(x, y, toplam=True))
                say += int((y != -100).sum())
        model.train()
        return top / max(1, say)

    def uygunluk_dogrulugu(items: list[Ornek], havuz: list[Ornek]) -> dict[str, float]:
        """Ölçüm örneklerinde gerçek cevap, karşıtından yüksek puan alıyor mu (tür başına oran)."""
        if not hasattr(model, "uygunluk") or not items:
            return {}
        r = random.Random(1)
        dogru: dict[str, list[bool]] = {"rastgele": [], "sira": []}
        model.eval()
        with torch.no_grad():
            for o in items[:300]:
                g, h, yv, rec = o
                for tur, metin in (("rastgele", r.choice(havuz)[3]["ideal"]),
                                   ("sira", r.choice(rec["sonraki"]) if rec.get("sonraki") else None)):
                    if metin is None or metin == rec["ideal"]:
                        continue
                    hk = kod.hedef(metin, yv)
                    if hk is None:
                        continue
                    with oto:
                        p = uygunluk_toplu(model, [[*g, *h], [*g, *hk]]).float()
                    dogru[tur].append(bool(p[0] > p[1]))
        model.train()
        return {k: sum(v) / len(v) for k, v in dogru.items() if v}

    olcut = so or ko or do
    olcut_adi = "senin ayrılmış konuşmaların" if so else ("kalıp örnekleri" if ko else "ayrılmış diyaloglar")
    en_iyi: tuple[float, dict[str, Any] | None] = (float("inf"), None)
    adim = 0
    devam_yolu = Path(a.cikti).with_suffix(".devam.pt")

    def devam_kaydet() -> None:
        """Ara kayıt: bilgisayar kapanırsa --devam ile buradan sürer (yazım bölünmez: önce geçici dosya)."""
        devam_yolu.parent.mkdir(parents=True, exist_ok=True)
        gecici = devam_yolu.with_suffix(".yaziliyor")
        torch.save({"model": model.state_dict(), "opt": opt.state_dict(), "adim": adim, "en_iyi": en_iyi,
                    "rng": rng.getstate(), "torch_rng": torch.get_rng_state(), "adim_hedef": a.adim}, gecici)
        gecici.replace(devam_yolu)

    if a.devam and devam_yolu.exists():
        d = torch.load(devam_yolu, map_location="cpu", weights_only=False)
        model.load_state_dict(d["model"])
        opt.load_state_dict(d["opt"])
        adim, en_iyi = int(d["adim"]), d["en_iyi"]
        rng.setstate(d["rng"])
        torch.set_rng_state(d["torch_rng"])
        log(f"kaldığı yerden sürüyor: adım {adim}/{a.adim}")
    elif a.devam:
        log("ara kayıt yok; baştan başlıyor")
    model.train()
    log(f"eğitim başlıyor: {a.adim} adım, her 25 adımda bir satır, her {a.olcum_araligi} adımda ölçüm ve ara kayıt")
    t_egitim, adim0 = time.perf_counter(), adim
    while adim < a.adim and time.perf_counter() - t0 < a.dakika * 60:
        x, y = yigin(ornek_sec(a.yigin))
        for gr in opt.param_groups:
            gr["lr"] = lr_at(adim)
        # İki kayıp sırayla geri yayılır: ara sonuçları aynı anda bellekte durmasın (ekran kartı belleği
        # taşarsa Windows ana belleğe aktarır ve eğitim neredeyse durur). Türevler toplanır; sonuç aynı.
        opt.zero_grad(set_to_none=True)
        k = cevap_kaybi(x, y)
        k.backward()
        k = k.detach()
        if a.uygunluk_agirlik > 0:
            ku = a.uygunluk_agirlik * uygunluk_kaybi(max(2, a.yigin // 4))
            ku.backward()
            k = k + ku.detach()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        adim += 1
        if (adim in (1, 5, 10) or adim % 25 == 0) and adim % a.olcum_araligi:
            bellek = (f"  ekran kartı belleği en çok {torch.cuda.max_memory_allocated() / 1e9:.1f} GB"
                      if cihaz.type == "cuda" else "")
            gecen = time.perf_counter() - t_egitim
            log(f"adım {adim}/{a.adim}  kayıp {float(k.detach()):.3f}{bellek}  adım başına {gecen / max(1, adim - adim0):.1f} sn  "
                f"[{(time.perf_counter() - t0) / 60:.1f} dk]")
        if adim % a.olcum_araligi == 0 or adim == a.adim:
            o = lm_kaybi(olcut)
            ek = f"  diyalog {lm_kaybi(do):.3f}" if do and olcut is not do else ""
            yildiz = ""
            if o < en_iyi[0]:
                en_iyi = (o, {kk: v.detach().to("cpu", copy=True) for kk, v in model.state_dict().items()})
                yildiz = " (en iyi)"
            log(f"adım {adim}/{a.adim}  kayıp {float(k.detach()):.3f}  ölçüm ({olcut_adi}) {o:.3f}{ek}{yildiz}  "
                f"[{(time.perf_counter() - t0) / 60:.1f} dk]")
            devam_kaydet()
            log(f"  ara kayıt yazıldı (--devam ile buradan sürer): {devam_yolu.name}")
            if a.kes_adim and adim >= a.kes_adim:
                return 0
    if en_iyi[1] is not None:
        model.load_state_dict(en_iyi[1])
    model.eval()
    uyg = uygunluk_dogrulugu(do or so or ko, de or se or ke)

    # önce kaydet: rapor örnekleri yazılırken bilgisayar kapanırsa eğitim boşa gitmesin
    cikti = Path(a.cikti)
    cikti.parent.mkdir(parents=True, exist_ok=True)
    kaydet(model, kod, cikti, {"egitim": {
        "adim": adim, "senin_tur": len(se), "kalip_ornek": len(ke), "diyalog_ornek": len(de),
        "tercih_tur": len(tercih), "olcum_kaybi": en_iyi[0], "olcut": olcut_adi, "uygunluk_dogrulugu": uyg,
        "lr": a.lr, "tohum": a.tohum, "zaman": time.strftime("%Y-%m-%dT%H:%M:%S")},
        "taban": {k: taban_meta.get(k) for k in ("adim", "dogrulama_kaybi", "bpc")}})
    log(f"model kaydedildi: {cikti}; rapor için örnek cevaplar yazılıyor…")
    devam_yolu.unlink(missing_ok=True)

    sm = SozModeli(model=model, kod=kod)
    sat = ["# Söz modeli: ölçüm", "",
           f"Senin kayıtların: {len(se)} eğitim turu, {len(so)} ölçüm turu (eğitimde hiç görülmedi); tercih çifti "
           f"olan tur {len(tercih)}. Kalıp örnekleri: {len(ke)}. Diyalog örnekleri: {len(de)} (ölçüm {len(do)}). "
           f"{adim} adım, {(time.perf_counter() - t0) / 60:.1f} dk.", ""]
    if uyg:
        sat += ["## Uygunluk: model hangi cevabın konuşmaya uyduğunu ayırt edebiliyor mu?", "",
                "Eğitimde görülmemiş konuşmalarda gerçek cevap, karşıtından daha yüksek puan aldı mı (şans %50):", ""]
        if "rastgele" in uyg:
            sat.append(f"- başka bir konuşmadan alınmış cevaba karşı: **%{uyg['rastgele'] * 100:.1f}**")
        if "sira" in uyg:
            sat.append(f"- aynı konuşmanın daha sonraki bir mesajına karşı (zor): **%{uyg['sira'] * 100:.1f}**")
        sat.append("")

    def tablo(baslik: str, rows: list[dict[str, Any]], adi: str) -> int:
        nonlocal sat
        sat += [f"## {baslik}", "", f"| cümle | {adi} | model yazdı | bekçi |", "|---|---|---|---|"]
        kabul = 0
        for r in rows:
            if "roller" in r:
                metin = _diyalog_yaz(sm, r)
            else:
                metin = sm.yaz(r["onceki"], r["kullanici"], r["icerik"], r["kalip"])
            kabul += metin is not None
            goster = metin if metin is not None else f"({sm.son_neden}) {sm.son_ham}"
            temiz = [str(x).replace("|", "/").replace("\n", " ")[:240] for x in (r["kullanici"], r["ideal"], goster)]
            sat.append(f"| {temiz[0]} | {temiz[1]} | {temiz[2]} | {'✓' if metin is not None else 'kalıp'} |")
        sat += ["", f"Bekçiden geçen: {kabul}/{len(rows)}.", ""]
        return kabul

    sen_olcum = [o[3] for o in so][:30]
    olcum = sen_olcum or [o[3] for o in ko][:20]
    kabul = tablo("Senin ayrılmış konuşmaların" if sen_olcum else "Kalıp örnekleri (ölçüm)", olcum,
                  "senin istediğin" if sen_olcum else "kalıp")
    if do:
        tablo("Diyalog (eğitimde görülmemiş tartışmalar)", [o[3] for o in do][:15], "gerçek cevap")

    # Kurulum: aşamanın "bitti" ölçütü sağlanırsa model Dal'a kendiliğinden bağlanır
    sat += ["## Kurulum", ""]
    if a.kurma:
        sat.append("Kendiliğinden kurulmadı (--kurma).")
    elif olcum and kabul >= math.ceil(KURULUM_ORANI * len(olcum)):
        from dal.dil.anlayicilar import soz_kur

        (cikti.parent / (cikti.stem + "-rapor.md")).write_text("\n".join(sat), encoding="utf-8")
        yer = soz_kur(cikti, a.kur_klasoru)
        sat.append(f"Ölçüt sağlandı ({kabul}/{len(olcum)} ≥ %{KURULUM_ORANI * 100:.0f}): model Dal'a kuruldu ({yer}). "
                   "Dal bundan sonra cevaplarını bu modelle yazar.")
        log(f"model Dal'a kuruldu: {yer}")
    else:
        sat.append(f"Ölçüt sağlanmadı ({kabul}/{len(olcum)}, gereken %{KURULUM_ORANI * 100:.0f}): "
                   "kurulu model değiştirilmedi.")
        log("kurulum ölçütü sağlanmadı; kurulu model değiştirilmedi")
    (cikti.parent / (cikti.stem + "-rapor.md")).write_text("\n".join(sat), encoding="utf-8")
    log(f"yazıldı: {cikti} ve {cikti.stem}-rapor.md")
    return 0


def _diyalog_yaz(sm: SozModeli, r: dict[str, Any]) -> str | None:
    g = sm.kod.girdi([], r["kullanici"], r["icerik_metni"], "", sm.model.ayar.baglam, roller=r["roller"])
    if g is None:
        sm.son_neden, sm.son_ham = "girdi kodlanamadı", ""
        return None
    metin, bitti = uret(sm.model, sm.kod, g[0], g[1])
    sm.son_ham = metin
    if not bitti:
        sm.son_neden = "cevap yarıda kaldı"
        return None
    neden = soz_bekcisi(metin, [r["kullanici"], r["icerik_metni"], *(m for _, m in r["roller"])])
    sm.son_neden = neden or ""
    return None if neden else metin
