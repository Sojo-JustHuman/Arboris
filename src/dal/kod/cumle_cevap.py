"""Cümleden kurulan programı sohbette anlatmak, sormak ve onaylanınca saklamak (programı ``dal.kod.cumle`` kurar).

Program yazılınca üç şey gösterilir: cümleden ne anlaşıldığı, kod ve Arboris'in kendi denemeleri. Kullanıcı "doğru"
demeden hiçbir şey saklanmaz; "yanlış, … -> …" derse örnekleri birikir ve program örneklerden yeniden aranır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.birikim, dil.fiil, dil.metin, kod.cozucu, kod.cumle, kod.ogretim,
        kod.olcum
    Kullananlar: dil.sohbet
"""

from __future__ import annotations

import json
import re
import time
from typing import Any

from dal.core.birikim import Parca
from dal.dil.fiil import istek
from dal.dil.metin import fold, tr_lower
from dal.kod.cumle import _BOS, CumleSonucu, Program, calistir

_TUR = {"sayi": "sayı", "metin": "metin", "sayilar": "sayı listesi", "metinler": "metin listesi",
        "isaret": "işlem işareti"}
_DEPO_TUR = {"sayilar": "liste", "metinler": "liste", "harfler": "liste", "isaret": "metin"}
#: "doğru", "evet doğru", "aynen"; "doğru değil" bir itirazdır
ONAY = re.compile(r"^\W*(?:evet|dogru|aynen|tamam|oldu|guzel)(?:[\s,]+(?:dogru|olmus|boyle|oldu|sakla|kaydet))?\W*$")
ADLA = re.compile(r"^\W*(?:evet\W+|dogru\W+)?(?:bunun )?(?:adi|ismi)\s+(.+?)\s+olsun\W*$")


def konu(metin: str) -> str:
    """İstenen şeyin adı: "bana hesap makinesi yap" → "hesap makinesi"."""
    sozler = [s.strip(".,!?") for s in metin.split()]
    return " ".join(s for s in sozler if s and not _BOS.fullmatch(fold(tr_lower(s)))).strip()


def _deger(v: Any) -> str:
    if isinstance(v, bool):
        return "doğru" if v else "yanlış"
    return json.dumps(v, ensure_ascii=False)


def _girdi(x: tuple[Any, ...]) -> str:
    return _deger(x[0]) if len(x) == 1 else "(" + ", ".join(_deger(v) for v in x) + ")"


def _denemeler(y: CumleSonucu) -> str:
    return " · ".join(f"`{_girdi(x)}` → {_deger(v)}" for x, v in y.denemeler)


def anlat(y: CumleSonucu, kavram: str = "", tarif: dict[str, Any] | None = None) -> str:
    """Program yazıldıysa cevap. ``tarif``: kavramın ne olduğunu tampon anlattıysa onun tarifi."""
    assert y.program is not None
    p = y.program
    adim = " → ".join(p.adimlar)
    girdi = ", ".join(f"`{a}` ({_TUR.get(t, t)})" for a, t in zip(p.parametreler, p.turler, strict=True))
    if tarif is not None:
        satirlar = "\n".join(f"- {k + ': ' if k else ''}{s}" for k, s in tarif["kurallar"])
        tanim = f" {tarif['tanim'].rstrip('.')}." if tarif.get("tanim") else ""
        bas = (f"“{kavram}” ne demek bilmiyordum; **tampon model** şöyle tarif etti:{tanim}\n\n{satirlar}\n\n"
               "Programı bu tariften ben kurdum. Tarif yanlış ya da eksik olabilir, tampon bilgi kaynağı değildir; "
               "denemelerime bakıp karar ver.")
    else:
        bas = f"Örnek vermedin, programı cümlenden kurdum. Anladığım: {adim}."
    son = (f"Doğruysa “doğru” yaz, “{kavram}” adıyla saklarım; tarifin kendisi bildiklerime girmez." if tarif is not None else
           "Doğruysa adıyla saklayabilirim: “adı … olsun” yaz.")
    return (f"{bas}\n\nGirdi: {girdi}\n```python\n{y.kod}```\nKendi denemelerim (gerçek Python'da): {_denemeler(y)}\n\n"
            f"{son} Yanlışsa doğrusunu söyle: “yanlış, {_girdi(y.denemeler[0][0])} -> …”.")


#: kullanıcıyla konuşan, kendi ekranı olan işler: henüz yazılamıyor, ama ne istendiği bellidir
_BUYUK_IS = re.compile(r"\b(?P<is>oyun|uygulama|site|web sitesi|arayuz|bot|sohbet botu)(?:u|un|unu|yu|i|ini|si|sini|sitesi|sitesini)?"
                       r"(?: bana)?(?: (?:icin )?(?:program\w*|kod\w*))?(?: bana)? (?:yap|yaz)$"
                       r"|^(?:make|write|create|build|code) (?:me )?(?:a |an |the )?.*\b(?P<en>game|app|website|bot)$")


def _buyuk(metin: str) -> tuple[re.Match[str] | None, list[str]]:
    """Fiil ne biçimde söylenirse söylensin ("yapabilir misin", "yapsana") önce yalın isteğe indirgenir."""
    i = istek(metin)
    sozler = re.findall(r"\w+", tr_lower(i.sade if i is not None else metin))
    return _BUYUK_IS.search(" ".join(fold(s) for s in sozler)), sozler


def buyuk_is(metin: str) -> str | None:
    """"sayı tahmini oyunu yap": küçük bir fonksiyon değil, kullanıcıyla konuşan bir program. Neden yazamadığımı söyler."""
    m, _ = _buyuk(metin)
    if m is None:
        return None
    if m.group("en"):
        return ("I understand you want a whole program, but I can't write that yet. A program like this has to ask the user things, "
                "keep going until something happens, and sometimes pick random numbers. For now I write small functions: they "
                "take input and return a result.\n\nGive me examples of one part and I can write that: "
                "“write this in python: 3 -> 9, 5 -> 25”.")
    return ("Ne istediğini anladım ama düğmesi, resmi, sayfası olan bir şeyi henüz yazamıyorum. Yazıyla konuşan programlar "
            "yazabiliyorum: sana soru sorar, cevabına göre bir şey söyler, sen isteyene kadar sürer.\n\n"
            "Öylesi işine yararsa kendi cümlelerinle tarif et, ör. “Adımı sor, \"Merhaba\" ve adımı söyle.”")


def oyun_istegi(metin: str) -> str | None:
    """"bana sayı tahmini oyunu yap" → "sayı tahmini oyunu", "bilet uygulaması yap" → "bilet uygulaması"; sayfası olan
    işler (site, arayüz) None."""
    m, sozler = _buyuk(metin)
    if m is None or m.group("en") or m.group("is") not in ("oyun", "bot", "sohbet botu", "uygulama"):
        return None
    ad = konu(" ".join(sozler[:len(m.string[:m.end("is")].split())]))  # "… oyunu yapabilir misin" → "… oyunu"
    return re.sub(r"(?<=\boyunu)nu$|(?<=\bbot)[ui]$|(?<=\buygulaması)nı$|(?<=\buygulama)yı$", "", re.sub(r"^benim için\s*", "", ad)) or m.group("is")


#: "bunu yap", "ödevimi yap", "yorum yap": yapılacak şeyin adı söylenmemiş ya da bir program değil
_AD_DEGIL = re.compile(r"(?:bunu|sunu|onu|oyle|boyle|soyle|ayni\w*|daha|tekrar|yeniden|hizli|simdi|hemen|ne|neyi|nasil|yorum|iyilik|saka|espri)"
                       r"|\w+(?:[iu]m|[iu]n|[iu]m[iu]z)[iu]")


def adi_bilinen(metin: str) -> str | None:
    """"bilgi yarışması yap", "bana bir quiz hazırla" → yapmam istenen şeyin adı. Adında "oyun" ya da "program" geçmesi
    gerekmez. Ne olduğunu bilmem; tarifini isterim."""
    i = istek(metin)
    ad = konu(i.nesne) if i is not None and i.fiil == "yap" else ""
    if i is not None and ad.endswith(" şey"):  # "kahve siparişi alan bir şey": sözcük atılırsa anlamı kalmaz
        ad = re.sub(r"^(?:bana|bize)\s+", "", i.nesne)
    son = fold(tr_lower(ad)).split()[-1:] or [""]
    return ad if ad and len(ad.split()) <= 6 and not _AD_DEGIL.fullmatch(son[0]) and not re.search(r"\d", ad) else None


def anlamadim(y: CumleSonucu, kavram: str) -> str:
    """Program yazılamadıysa neyi bilmediğimi söyleyen cevap."""
    uzun = len(kavram.split()) > 8  # bir ad değil, uzun bir anlatım: olduğu gibi geri yazılmaz
    ad = "kare alma" if y.adim or not kavram or uzun else kavram
    if y.bilinmeyen:
        soz = ", ".join(f"“{s}”" for s in list(dict.fromkeys(y.bilinmeyen))[:8])
        bas = (f"Cümlenin bir kısmını anladım ama şunun ne demek olduğunu bilmiyorum: {soz}." if y.adim else
               "Yazdığından ne yapmamı istediğini çıkaramadım." if uzun else f"“{kavram}” ne demek bilmiyorum.")
    else:
        bas = f"Sözcükleri tanıyorum ama program kuramadım: {y.neden}."
    return (f"{bas} Tahminle program yazmam, uydurmayacağım.\n\n"
            "Üç yolu var:\n"
            "- **Tarif et:** sana soru soran bir şeyse başta ne yapacağını, ne soracağını, ne zaman biteceğini anlat. Tek bir "
            "hesapsa ne yapacağını bildiğim sözcüklerle söyle, ör. “sayı 10'dan büyükse \"büyük\", değilse "
            "\"küçük\" yazan program yaz” ya da “listedeki çift sayıların toplamını bulan program yaz”.\n"
            f"- **Bana örnekle öğretebilirsin:** “{ad} şu demek: 3 -> 9, 5 -> 25, 4 -> 16”.\n"
            "- **Tampon model açıksa** ne olduğunu ona sorarım; programı yine ben yazar, sana onaylatırım.")


def sakla(birikim: Any, ad: str, y: CumleSonucu, kaynak: str) -> Parca:
    """Onaylanan programı adıyla saklar (aynı adlı eskisi arşivlenir). Yardımcı fonksiyonları da yazılır."""
    from dal.kod.cozucu import ALAN
    from dal.kod.ogretim import ad_kimligi

    p = y.program
    assert p is not None
    yeni_ad: dict[str, str] = {}
    for q in p.parcalar.values():
        if birikim.bul(ALAN, q.ad) is None or birikim.bul(ALAN, q.ad).govde != q.govde:
            yeni_ad[q.ad] = birikim.ekle(Parca(ALAN, _bos_ad(birikim, q), q.parametreler, q.govde, q.girdi_turleri,
                                               q.donus, q.aciklama, "cümle")).ad
    govde = _yeniden_adla(p.govde, yeni_ad)
    parca = Parca(ALAN, ad_kimligi(ad), p.parametreler, govde, tuple(_DEPO_TUR.get(t, t) for t in p.turler),
                  _DEPO_TUR.get(p.donus, p.donus), ad, kaynak,
                  ornekler=[[list(x), v] for x, v in y.denemeler], tarih=time.time())
    saklanan: Parca = birikim.degistir(parca, bagimliliklar=[yeni_ad.get(a, a) for a in p.parcalar])
    return saklanan


def _bos_ad(birikim: Any, q: Parca) -> str:
    from dal.kod.cozucu import ALAN

    ad, n = q.ad, 2
    while (b := birikim.bul(ALAN, ad)) is not None and b.govde != q.govde:
        ad, n = f"{q.ad}_{n}", n + 1
    return ad


def _yeniden_adla(x: Any, adlar: dict[str, str]) -> Any:
    if isinstance(x, (tuple, list)):
        y = [_yeniden_adla(a, adlar) for a in x]
        if len(y) > 1 and y[0] == "parca" and isinstance(y[1], str):
            y[1] = adlar.get(y[1], y[1])
        return tuple(y) if isinstance(x, tuple) else y
    return x


def uymayanlar(p: Program, ornekler: list[tuple[tuple[Any, ...], Any]]) -> list[str]:
    """Kullanıcının örneklerinden programın tutturamadıkları (okunur biçimde)."""
    from dal.kod.olcum import _ayni

    out = []
    for x, beklenen in ornekler:
        tamam, v = calistir(p, x)
        if not tamam or not _ayni(v, beklenen):
            out.append(f"`{_girdi(x)}` için {_deger(v) if tamam else 'hata'} (sen {_deger(beklenen)} dedin)")
    return out
