"""İnternetli pencerenin adımları: ne zaman, nereye bağlanılacağı ve cevabın nasıl kurulacağı.

* ``<ad> ne yapar`` (Arboris bilmiyorsa): önce internetten **daha önce sınanarak öğrenilmiş** bilgiye
  bakılır (bu her pencerede, internetsiz çalışır); yoksa ve internetli pencerede, ilgili Python belgesi
  okunur, örnekleri kum havuzunda sınanır, tutan tanımlar öğrenilir.
* ``python belgesinden öğren: statistics``: modülün sayfasındaki bütün tanımlar sınanır, tutanlar öğrenilir.
* bilgi sorusu yerel dizinde bulunamadıysa: Vikipedi özeti, kaynağıyla (öğrenilmez).
* mesajda bir ``https://`` adresi ve "öğren/oku" varsa: o adres (yalnızca o) indirilir, belgeden öğrenme
  hattına girer (formül ve sabit, kitabın örnekleriyle sınanarak).

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.anlama, internet.bilgi, internet.getir, internet.kavram,
        internet.pybelge, internet.vikipedi, kod.acikla, kod.taslar
    Kullananlar: arayuz.sunucu
"""

from __future__ import annotations

import contextlib
import re
import urllib.parse
from collections.abc import Callable
from typing import Any

from dal.internet.bilgi import WebBilgisi, anlat, kaynak
from dal.internet.getir import Getirici, InternetHatasi
from dal.internet.pybelge import GUVENLI, ogren_sayfa, sayfa_adresi

_NE_YAPAR = re.compile(
    r"^\s*`?([A-Za-z_][\w.]*)`?(?:\(\))?\s+(?:ne yapar|ne işe yarar|nedir|ne demek)\s*\??\s*$", re.IGNORECASE
)
_NE_YAPAR_EN = re.compile(
    r"^\s*what (?:does|is)\s+`?([A-Za-z_][\w.]*)`?(?:\(\))?\s*(?:do)?\s*\??\s*$", re.IGNORECASE
)
_MODUL_OGREN = re.compile(
    r"(?:python\s+)?belge(?:si|sin)?(?:den|nden)\s+(?:öğren|oku)\s*[:\-]?\s*`?([a-z_][\w]*)`?"
    r"|`?([a-z_][\w]*)`?\s+modülünü\s+(?:öğren|oku)"
    r"|learn\s+(?:the\s+)?`?([a-z_][\w]*)`?\s+(?:module\s+)?from\s+the\s+python\s+docs",
    re.IGNORECASE,
)
_ADRES = re.compile(r"https://[^\s<>\"')]+")
_ADRES_ISTEK = re.compile(r"\b(öğren|oku|incele|learn|read)\w*", re.IGNORECASE)
_ACIK = re.compile(
    r"açık lisans|açık kaynak|creative commons|\bcc[ -]by|public domain|kamu malı|telifsiz", re.IGNORECASE
)


def ne_yapar_adi(metin: str) -> str | None:
    m = _NE_YAPAR.match(metin) or _NE_YAPAR_EN.match(metin)
    if m is None:
        return None
    ad = m.group(1)
    # "fotosentez nedir" Python adı değildir: noktalı ad ya da bilinen bir Python adı olmalı
    return ad if "." in ad or ad in GUVENLI or (ad.isascii() and "_" in ad) else None


def ogrenilmisten(metin: str, web: WebBilgisi, dil: str = "tr") -> dict[str, Any] | None:
    """İnternetten daha önce sınanarak öğrenilmiş bir tanım soruluyorsa cevabı (internet gerekmez)."""
    m = _NE_YAPAR.match(metin) or _NE_YAPAR_EN.match(metin)
    bulunan = web.bul(m.group(1)) if m else []  # yalnızca gerçekten öğrenilmişse cevaplar: "median ne yapar"
    if not bulunan:
        return None
    return {
        "metin": "\n\n".join(anlat(k, dil) for k in bulunan[:3]),
        "yazan": "",
        "kaynakli": True,
        "bitti": True,
        "internet": {"tur": "ogrenilmis", "baglantilar": [], "kaynaklar": [kaynak(k) for k in bulunan[:3]]},
    }


def _cevap(
    metin: str, g: Getirici, tur: str, kaynaklar: list[dict[str, str]] | None = None
) -> dict[str, Any]:
    """Kaynaklar metne yazılmaz: arayüz cevabın üstünde bağlantı ve kaynak satırı olarak gösterir."""
    return {
        "metin": metin,
        "yazan": "",
        "kaynakli": True,
        "bitti": True,
        "internet": {"tur": tur, "baglantilar": [b.sozluk() for b in g.kayit], "kaynaklar": kaynaklar or []},
    }


def _belge_ogren(ad: str, g: Getirici, web: WebBilgisi, hedef: str | None, dil: str) -> dict[str, Any] | None:
    adres = sayfa_adresi(ad)
    if adres is None:
        return None
    sayfa, _ = g.getir(adres)
    tanimlar = ogren_sayfa(sayfa.decode("utf-8", "replace"), adres, hedef)
    yeni = web.ekle(tanimlar)
    if hedef is not None:
        if yeni:
            return _cevap(
                "\n\n".join(anlat(k, dil) for k in yeni[:3]), g, "pybelge", [kaynak(k) for k in yeni[:3]]
            )
        t = tanimlar[0] if tanimlar else None
        if t is None:
            neden = f"`{ad}` için belgede bir tanım bulamadım"
        elif t.calistirilmayan:
            neden = t.calistirilmayan
        elif not t.ornekler:
            neden = "belgede çalıştırılabilir bir örneği yok"
        else:
            neden = f"belgedeki örneklerden {t.celisen}'i benim çalıştırmamda farklı sonuç verdi"
        return _cevap(
            f"`{ad}` için Python belgesini okudum ama öğrenmedim: {neden}. Sınayamadığım bir "
            "şeyi bildiğimi söylemem.",
            g,
            "pybelge",
        )
    orn = [t for t in tanimlar if t.ornekler]
    celisen = [t.ad for t in orn if t.celisen]
    s = [
        f"**{ad}** sayfasını okudum: {len(tanimlar)} tanım buldum, "
        f"{len(orn)}'inin çalıştırılabilir örneği vardı. Her birini kendi kum havuzumda çalıştırıp "
        "belgeyle karşılaştırdım:",
        f"- **Öğrendim ({len(yeni)}):** "
        + (", ".join(f"`{k['ad']}`" for k in yeni[:25]) or "—")
        + (" …" if len(yeni) > 25 else ""),
    ]
    if celisen:
        s.append(
            f"- **Öğrenmedim, belgeyle çelişti ({len(celisen)}):** "
            + ", ".join(f"`{a}`" for a in celisen[:10])
        )
    s.append(
        "Öğrendiklerimi artık internetsiz de anlatırım (ör. "
        f"“{yeni[0]['ad'] if yeni else ad + '.…'} ne yapar”); dal haritasında “İnternetten öğrendikleri” "
        "altında görünürler."
    )
    return _cevap("\n".join(s), g, "pybelge")


#: "en büyüğü öğren" sonrası kullanıcının onayını bekleyen kavram (tek kullanıcılı arayüz)
_BEKLEYEN: Any = None
#: Türkçe ve İngilizce belge açıklamaları (oturum boyunca bir kez indirilir)
_TANIMLAR: dict[str, str] | None = None
_TANIMLAR_EN: dict[str, str] | None = None


def _tanimlar(g: Getirici, sayfalar: tuple[str, ...]) -> dict[str, str]:
    from dal.internet import kavram as kv

    out: dict[str, str] = {}
    for adres in sayfalar:
        veri, _ = g.getir(adres)
        out.update(kv.tanimlari_oku(veri.decode("utf-8", "replace")))
    return out


def _kavram_adimi(metin: str, ogretim: Any,
                  tampon_al: Callable[[], Any] | None = None) -> dict[str, Any] | None:
    """Sade öğrenme isteği ("sıralamayı öğren") ya da bekleyen onaya cevap ("evet"/"hayır").

    Türkçe belgede aday yoksa İngilizce belgede aranır. Arama sözcükleri önce Arboris'in kendi sözlüğünden
    (onaylanmış eşleşmeler), yoksa tampon modelden gelir; tampon yalnızca arama anahtarı önerir."""
    global _BEKLEYEN, _TANIMLAR, _TANIMLAR_EN
    from dal.internet import kavram as kv

    store = getattr(getattr(ogretim, "birikim", None), "store", None)
    sozluk = kv.Sozluk(store) if ogretim is not None else None
    if _BEKLEYEN is not None:
        b, _BEKLEYEN = _BEKLEYEN, None
        if kv._EVET.match(metin):
            c = ogretim.bagla(b.kavram, b.adaylar[b.sira][0], "belge")
            if b.ingilizce and sozluk is not None:  # onaylanan eşleşme sözlüğe: bir dahakine tampona sorulmaz
                sozluk.ekle(b.kavram, b.ingilizce)
            return _cevap(c.metin, Getirici(), "pybelge")
        if kv._HAYIR.match(metin):
            b.sira += 1
            if b.sira < len(b.adaylar):
                _BEKLEYEN = b
                return _cevap(kv.aday_metni(b), Getirici(), "pybelge")
            return _cevap(kv.ornek_iste(b.kavram), Getirici(), "pybelge")
    x = kv.kavram_istegi(metin)
    if x is None or ogretim is None:
        return None
    from dal.kod.acikla import atlas
    from dal.kod.taslar import taslar

    g = Getirici()
    if _TANIMLAR is None:
        _TANIMLAR = _tanimlar(g, kv.SAYFALAR)
    tum_taslar = taslar(atlas())
    adaylar = kv.adaylar(x, _TANIMLAR, tum_taslar)
    if adaylar:
        _BEKLEYEN = kv.Bekleyen(x, adaylar)
        return _cevap(kv.aday_metni(_BEKLEYEN), g, "pybelge")
    # Türkçe çeviride yok: İngilizce arama sözcükleri (önce kendi sözlüğüm, sonra tampon)
    sozcukler, nereden = (sozluk.bul(x) if sozluk is not None else []), "sözlük"
    if not sozcukler and tampon_al is not None:
        tampon = None
        with contextlib.suppress(Exception):
            tampon = tampon_al()
        if tampon is not None:
            with contextlib.suppress(Exception):
                sozcukler, nereden = tampon.ingilizce_sozcukler(x), "tampon"
    if sozcukler:
        if _TANIMLAR_EN is None:
            _TANIMLAR_EN = _tanimlar(g, kv.SAYFALAR_EN)
        adaylar = kv.adaylar(x, _TANIMLAR_EN, tum_taslar, kv.ingilizce_kokler(sozcukler))
        if adaylar:
            _BEKLEYEN = kv.Bekleyen(x, adaylar, ingilizce=sozcukler, nereden=nereden)
            return _cevap(kv.aday_metni(_BEKLEYEN), g, "pybelge")
    return _cevap(kv.ornek_iste(x), g, "pybelge")


def adim(
    metin: str,
    y: Any,
    web: WebBilgisi,
    belge_ekle: Callable[[str, bytes, str], dict[str, Any]],
    dil: str = "tr",
    ogretim: Any = None,
    tampon_al: Callable[[], Any] | None = None,
) -> dict[str, Any] | None:
    """İnternetli pencerede bu mesaj için internete çıkmak gerekiyorsa cevabı; gerekmiyorsa None."""
    from dal.dil.anlama import Anlamadim, BilgiSor

    niyet = getattr(y, "niyet", None)
    adresler = _ADRES.findall(metin)
    try:
        kavram_cevabi = _kavram_adimi(metin, ogretim, tampon_al)
        if kavram_cevabi is not None:
            return kavram_cevabi
        if adresler and _ADRES_ISTEK.search(metin):
            adres = adresler[0].rstrip(".,;")
            g = Getirici((adres,))
            veri, tur = g.getir(adres)
            ad = (
                urllib.parse.unquote(urllib.parse.urlsplit(adres).path.rstrip("/").rsplit("/", 1)[-1])
                or "sayfa"
            )
            if "." not in ad:
                ad += ".pdf" if "pdf" in tur else ".html" if "html" in tur else ".txt"
            r = belge_ekle(ad, veri, "acik" if _ACIK.search(metin) else "bilinmiyor")
            if not r.get("tamam"):
                return _cevap(
                    f"Adresi indirdim ama belge olarak okuyamadım: {r.get('hata', '?')}", g, "adres"
                )
            o = r.get("ogrenme") or {}
            s = (
                f"**{ad}** belgesini indirdim ({len(veri) // 1024} KB) ve belgelerime ekledim. "
                f"Belgeden öğrenme hattından geçirdim: {o.get('formul', 0)} formül ve "
                f"{o.get('sabit', 0)} sabit buldum; formüllerden {o.get('dogrulandi', 0)}'i kitabın kendi "
                f"örnekleriyle doğrulandı, {o.get('supheli', 0)}'i şüpheli, {o.get('sinanmadi', 0)}'i "
                "sınanamadı. Yalnızca doğrulananlarla hesap yaparım."
            )
            if not _ACIK.search(metin):
                s += (
                    " Lisansını bilmediğim için belgeyi “bilinmiyor” olarak işaretledim; açık lisanslıysa "
                    "Dallar kısmından değiştirebilirsin."
                )
            return _cevap(s, g, "adres")
        m = _MODUL_OGREN.search(metin)
        if m:
            modul = next(x for x in m.groups() if x)
            return _belge_ogren(modul, Getirici(), web, None, dil)
        sorulan = ne_yapar_adi(metin)
        if sorulan and (isinstance(niyet, Anlamadim) or "bilmiyorum" in str(getattr(y, "metin", ""))):
            return _belge_ogren(sorulan, Getirici(), web, sorulan, dil)
        bilgi = getattr(y, "bilgi", None) or {}
        if isinstance(niyet, BilgiSor) and not bilgi.get("bulundu"):
            from dal.internet.vikipedi import ozet

            g = Getirici()
            v = ozet(niyet.konu, dil, g)
            if v is None:
                return _cevap(
                    f"Yerel dizinimde yoktu; Vikipedi'de de “{niyet.konu}” için bir madde bulamadım.",
                    g,
                    "vikipedi",
                )
            return _cevap(
                f"Yerel dizinimde yoktu; Vikipedi'ye baktım. “{v['baslik']}” maddesine göre: {v['ozet']}\n\n"
                "Bunu sınayamadığım için öğrenmedim, yalnızca aktarıyorum.",
                g,
                "vikipedi",
                [{"adres": v["adres"], "lisans": v["lisans"], "tarih": v["tarih"], "tur": "duzenleme"}],
            )
    except InternetHatasi as e:
        return {
            "metin": f"İnternete bağlanamadım: {e}. Bilgisayarın çevrimdışı olabilir.",
            "yazan": "",
            "kaynakli": False,
            "bitti": True,
            "internet": {"tur": "hata", "baglantilar": []},
        }
    return None
