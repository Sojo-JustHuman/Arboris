"""Vikipedi tartışma sayfalarından konuşma derlemi.

    python -m dal.derlem tartisma D:\\dal\\veri\\ham\\trwiki-latest-pages-meta-current.xml.bz2 --cikti D:\\dal\\veri\\konusma

Makale dökümünde (``pages-articles``) tartışma sayfaları yoktur; ``pages-meta-current`` gerekir.
Okunan ad alanları: Tartışma (1), Vikipedi tartışma (5) ve Vikipedi:Köy çeşmesi sayfaları (4).
Kullanıcı mesaj sayfaları (3) kişisel yazışma olduğu için varsayılan olarak okunmaz.

Her sayfa başlıklarına göre **dizilere**, her dizi imzalara (zaman damgası) göre **mesajlara**
bölünür. Her mesajın yazanı, girintisi ve hangi mesaja cevap verdiği (girintiden) kaydedilir.
Kullanıcı adları "Kişi 1", "Kişi 2" diye anonimleştirilir; IP adresleri silinir; botların
mesajları atılır. En az iki ayrı kişinin konuştuğu diziler tutulur.

Çıktı: ``parca-*.jsonl.gz``; her satır bir dizi::

    {"id", "sayfa", "konu", "mesajlar": [{"kisi": 1, "girinti": 0, "ust": null, "metin": "…"}, …]}

Son parça ölçüm için ayrılır (eğitimde kullanılmaz). Lisans: CC BY-SA 4.0 (Vikipedi katkıcıları).

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: derlem.hat, derlem.viki
    Kullananlar: derlem.hat
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import html
import itertools
import json
import multiprocessing as mp
import os
import random
import re
import time
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from dal.derlem import viki
from dal.derlem.hat import LISANS, LISANS_URL, _gruplar, sayfalar, site_bilgisi

TARTISMA_SURUMU = 4  # 4: ping şablonları ad olur, öksüz noktalama temizlenir; 3: kişisel saldırı süzgeci, sert diziler; 2: imzasız notu, takma adlar, dil/bağırma/kaba dil süzgeci
DIZI_PARCA = 5_000
EN_COK_SOZCUK = 250

_AY = (r"(?:Ocak|Şubat|Mart|Nisan|Mayıs|Haziran|Temmuz|Ağustos|Eylül|Ekim|Kasım|Aralık|January|February|March|"
       r"April|May|June|July|August|September|October|November|December)")
#: İmzanın zaman damgası: "12.34, 5 Mart 2020 (UTC)" ya da "5 Mart 2020 12:34 (UTC)"
ZAMAN = re.compile(rf"(?:\d{{1,2}}[.:]\d{{2}},?\s*\d{{1,2}}\s+{_AY}\s+\d{{4}}|\d{{1,2}}\s+{_AY}\s+\d{{4}},?\s*"
                   rf"\d{{1,2}}[.:]\d{{2}})\s*\((?:UTC|EET|EEST|TRT|GMT)\)", re.I)
#: İmzadaki kullanıcı bağlantısı ("[[:Kullanıcı:X]]" gibi baştaki iki nokta da olabilir)
_KUL_ON = r"\[\[\s*:?\s*(?:Kullanıcı mesaj|Kullanıcı|User talk|User|Özel:Katkılar|Special:Contributions)\s*[:/]\s*"
_KULLANICI = re.compile(_KUL_ON + r"([^|\]/#]+)", re.I)
#: tam bağlantı, görünen adıyla: [[Kullanıcı:X|Görünen ad]]
_KULLANICI_BAG = re.compile(_KUL_ON + r"([^|\]/#]+)(?:\|([^\]]*))?\]\]", re.I)
_IMZASIZ = re.compile(r"\{\{\s*(?:imzasız|unsigned)[^|}]*\|\s*([^|}]+)", re.I)
#: şablonun metne dökülmüş hâli: "— Bu imzasız yazı X (mesaj • katkılar) tarafından eklenmiştir."
_IMZASIZ_NOT = re.compile(r"(?:[-—–]+\s*)?(?:<small[^>]*>\s*)?(?:[-—–]+\s*)?Bu imzasız (?:yazı|yorum|mesaj|ileti)\b", re.I)
_IP = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b|\b(?:[0-9a-f]{1,4}:){3,7}[0-9a-f]{1,4}\b", re.I)
_SIL = re.compile(r"<(s|del|strike)\b[^>]*>.*?</\1\s*>", re.I | re.S)  # üstü çizili: geri alınmış söz
_IMZA_ONU = re.compile(r"\s*(?:--|—|–|~)\s*$")
#: aynı imzanın iki bağlantısı arasında kalabilecekler: "|Ahmet]] (", "]]<sup>", "]] · "
_IMZA_ARASI = re.compile(r"[^\[\]]{0,80}\]\](?:\s|&nbsp;|<[^>]{0,40}>|[(·•|/,\-–—~])*")
#: görünen ad olarak kullanılmayacak sözler (imzadaki "mesaj", "katkılar" bağlantıları)
_ETIKET_DISI = {"mesaj", "mesajlar", "katkı", "katkılar", "katkılarım", "tartışma", "talk", "contribs", "ileti",
                "yaz", "konuş", "mesaj at", "kullanıcı", "user"}
_SON_IMZA = re.compile(r"(?:[\s\-—–~(•·|]|&nbsp;)*(Kişi \d+)[\s)•·|.]*$")
_SON_TIRE = re.compile(r"(?:\s*(?:--|—|–|~))+\s*$")
_EKSIK_BOSLUK = re.compile(r"([.!?])([A-ZÇĞİÖŞÜ][a-zçğıöşü])")
#: Seslenme şablonları ({{ping|Ali|Veli}}): silinince geride yalnızca virgüller kalıyordu (",,,, Yetkililere…").
#: Kullanıcı bağlantısına çevrilir; anonimleştirme onları "Kişi N" yapar.
_PING = re.compile(r"\{\{\s*(?:ping|re|reply ?to|yan[ıi]t(?:la)?|cevap|bildir|u)\s*\|([^{}]*)\}\}", re.IGNORECASE)
#: Silinen şablon/bağlantılardan kalan öksüz noktalama: baştaki ", ," ve ortadaki ",,,".
_BAS_NOKTALAMA = re.compile(r"^[\s,;:·•|–—\-]+")
_COKLU_VIRGUL = re.compile(r"(?:\s*[,;]){2,}")
#: hakaret ve küfür (kendi listemiz; sözcük başında, eki serbest). İnce nefret söylemini yakalamaz.
_KABA = re.compile(r"(?<![\wçğıöşü])(?:aptal|salak|gerizekal|ahmak|şerefsiz|haysiyetsiz|orospu|piç|pezevenk|"
                   r"siktir|sikeyim|sikerim|amına|amk|yarrak|götveren|ibne|kahpe|dangalak|beyinsiz|aşağılık)"
                   r"[\wçğıöşü]*", re.I)
#: kişisel saldırı (kendi listemiz): tartışmayı kişiye çeviren sözler
_SALDIRI = re.compile(r"(?<![\wçğıöşü])(?:bacak kadar|seviyeni|haddini|terbiyesiz|cahil|edepsiz|densiz|hadsiz|"
                      r"yalancı|iftiracı|utanmıyor mu|kafayı yemiş|zırval|saçmalıyorsun|beyinsiz|sen kimsin|"
                      r"aklını başına|ne anlarsın)", re.I)
_INGILIZCE = {"the", "and", "of", "to", "is", "that", "in", "this", "it", "you", "for", "are", "with", "on", "be",
              "as", "have", "not", "i", "would", "what", "which", "there", "was"}
_TR_HARF = set("çğıöşüÇĞİÖŞÜ")


def sec(ns: str, baslik: str, kullanici_mesaj: bool = False) -> bool:
    if ns in ("1", "5"):
        return True
    if ns == "3":
        return kullanici_mesaj
    return ns == "4" and baslik.lower().startswith("vikipedi:köy çeşmesi")


@dataclass
class Mesaj:
    kisi: str
    girinti: int
    metin: str
    ust: int | None = None


def dizilere_bol(wikitext: str) -> list[tuple[str, list[str]]]:
    """(konu, satırlar). Başlıktan önceki kısım konusuz bir dizi sayılır."""
    t = viki._COMMENT.sub("", wikitext.replace("\r\n", "\n"))
    out: list[tuple[str, list[str]]] = [("", [])]
    for satir in t.split("\n"):
        h = viki._HEADING.match(satir.strip())
        if h:
            out.append((viki._links(h.group(2)).strip(), []))
        else:
            out[-1][1].append(satir)
    return [(k, s) for k, s in out if any(x.strip() for x in s)]


def mesajlara_bol(satirlar: list[str]) -> list[tuple[str, int, str]]:
    """(yazan, girinti, ham metin). İmzası (zaman damgası) olmayan sondaki satırlar atılır."""
    out: list[tuple[str, int, str]] = []
    cur: list[str] = []
    for satir in satirlar:
        if not satir.strip() and not cur:
            continue
        cur.append(satir)
        notu = _IMZASIZ_NOT.search(satir)
        if notu:  # metne dökülmüş imzasız şablonu: yazan, notun içindeki ilk kullanıcı bağlantısı
            ham = "\n".join(cur)
            cur = []
            bas = ham.rfind(notu.group())
            kul = list(_KULLANICI.finditer(ham[bas:]))
            if kul:
                ilk = next((x for x in ham.split("\n") if x.strip()), "")
                out.append((kul[0].group(1).strip().replace("_", " "), len(ilk) - len(ilk.lstrip(":*#")),
                            _IMZA_ONU.sub("", ham[:bas])))
            continue
        zs = list(ZAMAN.finditer(satir))
        if not zs:
            continue
        ham = "\n".join(cur)
        cur = []
        son = ham.rfind(zs[-1].group())
        once = ham[:son]
        kul = list(_KULLANICI.finditer(once)) or list(_IMZASIZ.finditer(ham))
        if not kul:
            continue
        yazan = kul[-1].group(1).strip().replace("_", " ")
        # imza: zaman damgasına bitişik kullanıcı bağlantıları kümesinin başından sonrası
        # ("[[Kullanıcı:A|A]] ([[Kullanıcı mesaj:A|mesaj]])" tek imzadır)
        if kul[-1].re is _KULLANICI:
            k = len(kul) - 1
            while k > 0 and _IMZA_ARASI.fullmatch(once[kul[k - 1].end():kul[k].start()]):
                k -= 1
            bas = kul[k].start()
        else:
            bas = son
        govde = _IMZA_ONU.sub("", once[:bas])
        ilk = next((x for x in ham.split("\n") if x.strip()), "")
        girinti = len(ilk) - len(ilk.lstrip(":*#"))
        out.append((yazan, girinti, govde))
    return out


def mesaj_temizle(t: str) -> str:
    t = "\n".join(s.lstrip(":*#").strip() for s in t.split("\n"))
    t = _SIL.sub("", t)
    t = viki._SELF_TAG.sub("", t)
    t = viki._DROP_TAG.sub("", t)
    t = _PING.sub(lambda m: ", ".join(f"[[Kullanıcı:{a.strip()}]]" for a in m.group(1).split("|")
                                      if a.strip() and "=" not in a), t)
    t = viki._strip_balanced(t, "{{", "}}")
    t = viki._tables(t)
    # kullanıcı bağlantısı → kullanıcı adının kendisi (görünen takma ad değil): anonimleştirme onu yakalar
    t = _KULLANICI_BAG.sub(lambda m: m.group(1).strip().replace("_", " "), t)
    t = _IMZASIZ_NOT.split(t)[0]
    t = viki._links(t)
    t = viki._EXT_LINK.sub(lambda m: m.group(1) or "", t)
    t = viki._BARE_URL.sub("", t)
    t = viki._ANY_TAG.sub("", t)
    t = viki._QUOTES.sub("", t)
    t = html.unescape(t)
    t = viki._INVISIBLE.sub("", t).replace("\u00a0", " ")
    t = " ".join(t.split())
    t = _EKSIK_BOSLUK.sub(r"\1 \2", t)  # "vandalizmdir.Zararlı" → "vandalizmdir. Zararlı"
    t = _SON_TIRE.sub("", viki._fix_punct(t))  # silinen imza şablonundan kalan "… getirebilmiştir? —"
    t = _COKLU_VIRGUL.sub(",", t)
    t = _BAS_NOKTALAMA.sub("", t)
    return t.strip()


def _bot_mu(ad: str) -> bool:
    return ad.lower().endswith("bot") or "bot " in ad.lower()


def _etiket(t: str) -> str:
    t = viki._ANY_TAG.sub("", viki._QUOTES.sub("", t))
    return " ".join(html.unescape(t).split()).strip()


def ingilizce_mi(metin: str) -> bool:
    w = [x.strip(".,;:!?\"'()").lower() for x in metin.split()]
    if len(w) < 4 or any(c in _TR_HARF for c in metin):
        return False
    return sum(x in _INGILIZCE for x in w) / len(w) >= 0.2


def bagiriyor_mu(metin: str) -> bool:
    harf = [c for c in metin if c.isalpha()]
    return len(harf) >= 20 and sum(c.isupper() for c in harf) / len(harf) > 0.6


def dizi_isle(konu: str, satirlar: list[str], say: Counter[str] | None = None) -> list[Mesaj] | None:
    """Bir diziyi mesajlara böler, temizler, süzer, anonimleştirir. Konuşma sayılmazsa None.

    Atılan mesajlar (bot, çok kısa, İngilizce, bağırma, kaba dil) ``say`` sayacına nedeniyle yazılır.
    """
    say = say if say is not None else Counter()
    ham = mesajlara_bol(satirlar)
    if len(ham) < 2:
        return None
    # 1) temizle ve süz (anonimleştirmeden önce: kimlerin konuştuğu belli olsun)
    tutulan: list[tuple[str, int, str]] = []
    sert = 0
    for yazan, girinti, govde in ham:
        if _bot_mu(yazan):
            say["bot"] += 1
            continue
        metin = mesaj_temizle(govde)
        if len(metin.split()) < 2:
            say["çok kısa"] += 1
        elif ingilizce_mi(metin):
            say["İngilizce"] += 1
        elif bagiriyor_mu(metin):
            say["bağırma (büyük harf)"] += 1
        elif _KABA.search(metin):
            say["kaba dil"] += 1
            sert += 1
        elif _SALDIRI.search(metin):
            say["kişisel saldırı"] += 1
            sert += 1
        else:
            tutulan.append((yazan, girinti, metin))
    if sert >= 2:  # iki ya da daha çok sert mesaj: kalan mesajlar da o havayı taşır, dizi bütünüyle atılır
        say["sert dizi (bütünüyle atıldı)"] += 1
        return None
    if len(tutulan) < 2 or len({y for y, _, _ in tutulan}) < 2:
        return None
    # 2) numaralar: önce konuşanlar görünüş sırasıyla, sonra metinde anılan öteki kullanıcılar
    no: dict[str, int] = {}
    for yazan, _, _ in tutulan:
        no.setdefault(yazan.lower(), len(no) + 1)
    hepsi = "\n".join(satirlar)
    etiketler: dict[str, str] = {}
    for m in _KULLANICI_BAG.finditer(hepsi):
        ad = m.group(1).strip().replace("_", " ")
        if not _IP.fullmatch(ad):
            no.setdefault(ad.lower(), len(no) + 1)
        et = _etiket(m.group(2) or "")
        if len(et) >= 3 and et.lower() not in _ETIKET_DISI and et.lower() != ad.lower() and any(c.isalpha() for c in et):
            etiketler[et.lower()] = ad.lower()  # imzada görünen takma ad → kullanıcı adı
    for m in _KULLANICI.finditer(hepsi):
        ad = m.group(1).strip().replace("_", " ")
        if not _IP.fullmatch(ad):
            no.setdefault(ad.lower(), len(no) + 1)
    for m in _PING.finditer(hepsi):  # seslenilen kullanıcılar da metne ad olarak girer: onlar da numaralanır
        for a in m.group(1).split("|"):
            ad = a.strip().replace("_", " ")
            if ad and "=" not in ad and not _IP.fullmatch(ad):
                no.setdefault(ad.lower(), len(no) + 1)
    adlar = {a: n for a, n in no.items() if not _IP.fullmatch(a)}
    for et, ad in etiketler.items():
        if ad in adlar:
            adlar.setdefault(et, adlar[ad])
    desen = (re.compile(r"(?<![\wçğıöşüÇĞİÖŞÜ])@?(" + "|".join(re.escape(a) for a in sorted(adlar, key=len, reverse=True))
                        + r")(?![\wçğıöşüÇĞİÖŞÜ])", re.I) if adlar else None)
    mesajlar: list[Mesaj] = []
    for yazan, girinti, metin in tutulan:
        kisi = no[yazan.lower()]
        if desen is not None:
            metin = desen.sub(lambda m: f"Kişi {adlar.get(m.group(1).lower(), 0)}", metin)
        metin = _IP.sub("bir kullanıcı", metin)
        metin = re.sub(r"\bKullanıcı\s*:\s*(Kişi \d+)", r"\1", metin)
        # imzadan kalan "--Kişi 2" artığı (yalnızca yazanın kendi adıysa)
        while (ek := _SON_IMZA.search(metin)) and ek.group(1) == f"Kişi {kisi}" and ek.start() > 0:
            metin = metin[:ek.start()].rstrip()
        sozcuk = metin.split()
        if len(sozcuk) < 2:
            continue
        if len(sozcuk) > EN_COK_SOZCUK:
            metin = " ".join(sozcuk[:EN_COK_SOZCUK]) + " …"
        mesajlar.append(Mesaj(str(kisi), girinti, metin))
    if len(mesajlar) < 2 or len({m.kisi for m in mesajlar}) < 2:
        return None
    # konuşanlar 1, 2, 3… olsun (anılanlar onlardan sonra): numaralar zaten bu sırada verildi
    for i, x in enumerate(mesajlar):
        # üst: kendinden önceki, girintisi daha az olan en yakın mesaj; yoksa bir önceki
        x.ust = next((j for j in range(i - 1, -1, -1) if mesajlar[j].girinti < x.girinti), i - 1 if i else None)
    return mesajlar


def _isle(batch: list[tuple[str, str, str]]) -> list[tuple[str, str, list[tuple[str, list[dict[str, Any]]]], int,
                                                            Counter[str]]]:
    out = []
    for pid, title, text in batch:
        diziler = []
        atilan = 0
        say: Counter[str] = Counter()
        for konu, satirlar in dizilere_bol(text):
            m = dizi_isle(konu, satirlar, say)
            if m is None:
                atilan += 1
                continue
            diziler.append((konu, [{"kisi": int(x.kisi), "girinti": x.girinti, "ust": x.ust, "metin": x.metin}
                                   for x in m]))
        out.append((pid, title, diziler, atilan, say))
    return out


@dataclass
class Sayim:
    sayfa: int = 0
    dizi: int = 0
    atilan_dizi: int = 0
    tekrar_dizi: int = 0
    mesaj: int = 0
    sozcuk: int = 0
    kisi_sayisi: Counter[int] = field(default_factory=Counter)
    atilan_mesaj: Counter[str] = field(default_factory=Counter)
    ornekler: list[tuple[str, str, list[dict[str, Any]]]] = field(default_factory=list)


def hazirla(dokum: str | Path, cikti: str | Path, *, isci: int | None = None, en_cok: int | None = None,
            kullanici_mesaj: bool = False, tohum: int = 0, sessiz: bool = False) -> Sayim:
    dokum, cikti = Path(dokum), Path(cikti)
    cikti.mkdir(parents=True, exist_ok=True)
    for eski in cikti.glob("parca-*.jsonl.gz"):
        eski.unlink()
    t0 = time.time()

    def log(m: str) -> None:
        if not sessiz:
            print(m, flush=True)

    info = site_bilgisi(dokum)
    log(f"kaynak: {info.get('sitename', '?')} ({info.get('dbname', '?')}); tartışma sayfaları okunuyor")
    rng = random.Random(tohum)
    s = Sayim()
    gorulen: set[bytes] = set()
    parca, yazilan = 0, 0
    out = None
    sayfa_it: Iterator[tuple[str, str, str]] = sayfalar(dokum, lambda ns, t: sec(ns, t, kullanici_mesaj))
    if en_cok:
        sayfa_it = itertools.islice(sayfa_it, en_cok)  # sınırda dur: dökümün geri kalanını okuma
    workers = isci if isci is not None else max(1, (os.cpu_count() or 2) - 1)
    pool = mp.Pool(workers) if workers > 1 else None
    groups = _gruplar(sayfa_it, 100)
    results = pool.imap(_isle, groups, chunksize=1) if pool else map(_isle, groups)
    try:
        for batch in results:
            for pid, title, diziler, atilan, say in batch:
                s.sayfa += 1
                s.atilan_dizi += atilan
                s.atilan_mesaj.update(say)
                for konu, mesajlar in diziler:
                    k = hashlib.blake2b("\n".join(m["metin"] for m in mesajlar).encode(), digest_size=12).digest()
                    if k in gorulen:
                        s.tekrar_dizi += 1
                        continue
                    gorulen.add(k)
                    if out is None or yazilan >= DIZI_PARCA:
                        if out is not None:
                            out.close()
                        out = gzip.open(cikti / f"parca-{parca:05d}.jsonl.gz", "wt", encoding="utf-8")  # noqa: SIM115
                        parca += 1
                        yazilan = 0
                    out.write(json.dumps({"id": f"{pid}-{s.dizi}", "sayfa": title, "konu": konu,
                                          "mesajlar": mesajlar}, ensure_ascii=False) + "\n")
                    yazilan += 1
                    s.dizi += 1
                    s.mesaj += len(mesajlar)
                    s.sozcuk += sum(len(m["metin"].split()) for m in mesajlar)
                    s.kisi_sayisi[len({m["kisi"] for m in mesajlar})] += 1
                    if len(s.ornekler) < 10:
                        s.ornekler.append((title, konu, mesajlar))
                    elif rng.random() < 10 / s.dizi:
                        s.ornekler[rng.randrange(10)] = (title, konu, mesajlar)
            if not sessiz and s.sayfa % 5000 < 100:
                log(f"  {s.sayfa:,} sayfa, {s.dizi:,} dizi, {s.mesaj:,} mesaj [{(time.time() - t0) / 60:.1f} dk]")
    finally:
        if pool:
            pool.close()
            pool.join()
        if out is not None:
            out.close()
    meta = {"kaynak_dosya": dokum.name, "site": info, "lisans": LISANS, "lisans_url": LISANS_URL,
            "not": "Metinler Vikipedi katkıcılarınındır; kullanıcı adları anonimleştirildi.",
            "tartisma_surumu": TARTISMA_SURUMU, "kullanici_mesaj": kullanici_mesaj,
            "olusturma": time.strftime("%Y-%m-%dT%H:%M:%S"), "sure_dk": round((time.time() - t0) / 60, 1),
            "olcum_parcasi": f"parca-{parca - 1:05d}.jsonl.gz" if parca > 1 else None,
            "sayilar": {"sayfa": s.sayfa, "dizi": s.dizi, "atilan_dizi": s.atilan_dizi, "tekrar_dizi": s.tekrar_dizi,
                        "mesaj": s.mesaj, "sozcuk": s.sozcuk, "parca": parca,
                        "atilan_mesaj": dict(s.atilan_mesaj)}}
    (cikti / "kaynak.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    (cikti / "rapor.md").write_text(rapor(s, meta), encoding="utf-8")
    log(f"bitti: {s.dizi:,} dizi, {s.mesaj:,} mesaj, {s.sozcuk:,} sözcük → {cikti}")
    return s


def rapor(s: Sayim, meta: dict[str, Any]) -> str:
    sat = ["# Konuşma derlemi (Vikipedi tartışma sayfaları)", "",
           f"Kaynak: `{meta['kaynak_dosya']}`. Süre {meta['sure_dk']} dk. Lisans: {meta['lisans']}.", "",
           "| ölçü | değer |", "|---|---|",
           f"| okunan sayfa | {s.sayfa:,} |", f"| tutulan dizi | {s.dizi:,} |",
           f"| atılan dizi (iki kişiden az / imzasız) | {s.atilan_dizi:,} |", f"| tekrar dizi | {s.tekrar_dizi:,} |",
           f"| mesaj | {s.mesaj:,} |", f"| sözcük | {s.sozcuk:,} |",
           f"| dizi başına mesaj | {s.mesaj / max(1, s.dizi):.1f} |", "",
           "Atılan mesajlar: " + (", ".join(f"{k}: {v:,}" for k, v in s.atilan_mesaj.most_common()) or "yok") + ". "
           "Kaba dil ve kişisel saldırı süzgeçleri kendi sözcük listelerimizdir; iki ya da daha çok sert mesajı olan "
           "dizi bütünüyle atılır. Nazik dille yazılmış nefret söylemini ve ima yoluyla sertliği yakalamaz.", "",
           "Dizideki kişi sayısı: " + ", ".join(f"{k} kişi: {v:,}" for k, v in sorted(s.kisi_sayisi.items())[:8]), "",
           "## Örnek diziler", ""]
    for sayfa, konu, mesajlar in s.ornekler:
        sat += [f"### {sayfa} — {konu or '(konusuz)'}", ""]
        for m in mesajlar[:8]:
            sat.append(f"- {'  ' * min(m['girinti'], 4)}**Kişi {m['kisi']}:** {m['metin'][:300]}")
        if len(mesajlar) > 8:
            sat.append(f"- … ({len(mesajlar) - 8} mesaj daha)")
        sat.append("")
    return "\n".join(sat)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m dal.derlem tartisma")
    ap.add_argument("dokum", help="trwiki-…-pages-meta-current.xml.bz2")
    ap.add_argument("--cikti", required=True)
    ap.add_argument("--isci", type=int, default=None)
    ap.add_argument("--en-cok", type=int, default=None, help="deneme için en çok bu kadar sayfa")
    ap.add_argument("--kullanici-mesaj", action="store_true", help="kullanıcı mesaj sayfalarını da oku")
    a = ap.parse_args(argv)
    hazirla(a.dokum, a.cikti, isci=a.isci, en_cok=a.en_cok, kullanici_mesaj=a.kullanici_mesaj)
    return 0
