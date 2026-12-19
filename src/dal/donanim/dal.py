"""Keşfedilen donanım etkilerini kanıtlı dal olarak saklar; böylece harita, canlı panel ve kanıt
sistemiyle birleşirler.

Keşiften sonra cihazın kendisi de bir dal olur ("kimlik kartı"): tanıttığı kanallar, hangi kanalları sürüp
eski hâline döndürebildiği, hangisinin geri alınamaz çıktığı ve çözdüğü şema. Bir sonraki cihazda Dal
depodaki en benzer kartı bulur (``onbilgi_bul``) ve onu önbilgi olarak kullanır: birikim buradan gelir.

Bir etki ("p1'e yazınca s1 açılıyor") Dal'ın öbür bilgileri gibi bir dal olur: bölgesi cihazdır, türü
genel kural (hep böyle olur), kökeni "keşfedildi", kanıtı kaç denemede tuttuğudur. Böylece keşif artık
kara kutu değil; neyi, hangi kanıtla, deneyerek bulduğu görünür ve geri izlenebilir olur.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.branch, core.evidence, core.store, donanim.kanal, donanim.sema
    Kullananlar: arayuz.sunucu, donanim.olcum
"""

from __future__ import annotations

import re

from dal.core.branch import Branch, BranchKind, Provenance
from dal.core.evidence import Evidence
from dal.core.store import BranchStore
from dal.donanim.kanal import Kanal, KanalBilgi
from dal.donanim.sema import Hipotez, Onbilgi, SemaSonucu, semayla_kesfet

ESIK = 0.5  # bir kartın önbilgi sayılması için gereken en az kanal benzerliği


def _slug(ad: str) -> str:
    s = re.sub(r"[^\w-]+", "-", ad.strip().lower()).strip("-")
    if not s or not re.match(r"[^\W\d_]", s):
        s = "cihaz" + ("-" + s if s else "")
    return s


def etki_dali(cihaz_adi: str, kaynak: str, hedef: str, iliski: str, deneme: int,
              ornek: tuple[int, int, int], geri_alinamaz: bool = False,
              kanit: dict[str, object] | None = None) -> Branch:
    """Bir keşfedilen etkiyi kanıtlı bir dala çevirir (henüz saklamaz)."""
    bilgi = {
        "tur": "donanim_etki",
        "cihaz": cihaz_adi,
        "kaynak": kaynak,
        "hedef": hedef,
        "iliski": iliski,  # ikili | oranli | ters | olcekli | esik | artan | azalan | degisiyor
        "ornek": list(ornek),  # (yazılan, hedefin önceki, sonraki)
        "geri_alinamaz": geri_alinamaz,  # kaynağı yazınca eski hâline dönmüyor: dikkat
    }
    if kanit is not None:  # toleranslı etkinin dayanağı: gerçek ve boş denemeler, rastlantı olasılığı
        bilgi["kanit"] = kanit
    return Branch.create(
        f"donanim/{_slug(cihaz_adi)}",
        BranchKind.KALIP,  # genel kural: bu cihazda hep böyle olur
        bilgi,
        provenance=Provenance.KESFEDILDI,
        evidence=Evidence(exact=max(1, deneme)),
    )


def _imza(k: KanalBilgi) -> list[object]:
    return [k.ad, k.okunur, k.yazilir, k.alt, k.ust]


def cihaz_dali(cihaz_adi: str, kanallar: list[KanalBilgi], sonuc: SemaSonucu) -> Branch:
    """Keşfedilen cihazın kimlik kartını dala çevirir (henüz saklamaz). Yalnızca bu cihazda kanıtlananı
    taşır: önbilgiden gelip burada doğrulanmayan açıklamalar karta girmez."""
    geri_alinamaz = sorted({k for g in sonuc.geri_alinamaz for k in g.split("+")})
    surulen = set(sonuc.surulen()) - set(sonuc.tutmayan)  # yazılanı almayan kanal sürülmüş sayılmaz
    if sonuc.kanit_surmesi:  # tolerans taramasında tek tek sürülüp geri alınanlar da
        surulen |= {k.ad for k in kanallar if k.yazilir} - set(sonuc.surulmeyen)
    bilgi = {
        "tur": "donanim_cihaz",
        "cihaz": cihaz_adi,
        "kanallar": sorted(_imza(k) for k in kanallar),
        "guvenli": sorted(surulen - set(geri_alinamaz)),  # sürüp geri alabildikleri
        "geri_alinamaz": geri_alinamaz,
        # önceki bilgiden ötürü dokunulmayanlar: güvenlik bilgisi bir sonraki karta da taşınır
        "kacinilan": list(sonuc.kacinilan),
        "sema": {s: ("sabit" if hs[0].sabit() else f"{hs[0].kaynak}/{hs[0].tur}")
                 for s, hs in sorted(sonuc.sema.items()) if len(hs) == 1},
        # etkisi geç görünen kanallar: kaç saniyede oturuyor (kumanda ölçmeden önce bu kadar bekler)
        "gecikme": {k: round(v, 3) for k, v in sorted(sonuc.gecikme.items())},
    }
    return Branch.create(
        f"donanim/{_slug(cihaz_adi)}",
        BranchKind.KALIP,
        bilgi,
        provenance=Provenance.KESFEDILDI,
        evidence=Evidence(exact=max(1, len(sonuc.testler))),
    )


def kumanda_kanallari(store: BranchStore, cihaz_adi: str,
                      kanallar: list[KanalBilgi]) -> list[dict[str, object]]:
    """Bu cihazda **denenip çalıştığı ve geri alınabildiği görülen** kanallar: kumandada düğme olacaklar.
    Her biri bildiğimiz etkileriyle gelir. Bir kez bile geri alınamaz görülen kanal düğme olmaz."""
    guvenli: set[str] = set()
    kotu: set[str] = set()
    etki: dict[str, set[str]] = {}
    gecikme: dict[str, float] = {}
    for b in store.region(f"donanim/{_slug(cihaz_adi)}"):
        k = b.knowledge
        if k.get("cihaz") != cihaz_adi:
            continue
        if k.get("tur") == "donanim_cihaz":
            guvenli |= set(k.get("guvenli", []))
            kotu |= set(k.get("geri_alinamaz", []))
            gecikme.update({a: float(v) for a, v in (k.get("gecikme") or {}).items()})
        elif k.get("tur") == "donanim_etki":
            etki.setdefault(str(k["kaynak"]), set()).add(str(k["hedef"]))
    return [{"ad": k.ad, "alt": k.alt, "ust": k.ust, "bicim": "anahtar" if k.ust - k.alt == 1 else "ayar",
             "etkiler": sorted(etki.get(k.ad, ())), "gecikme": gecikme.get(k.ad, 0.0)}
            for k in kanallar if k.yazilir and k.okunur and k.ad in guvenli - kotu]


def onbilgi_bul(store: BranchStore, cihaz: Kanal) -> Onbilgi | None:
    """Depodaki kimlik kartlarından bu cihaza en çok benzeyeni önbilgiye çevirir; yoksa None.

    Benzerlik, kanal tanıtımlarının (ad, okunur/yazılır, aralık) örtüşmesidir. Güvenli sayılan kanal,
    o cihazda sürülüp geri alınabilmiş ve bu cihazda aynı biçimde tanıtılan kanaldır."""
    bu = {tuple(_imza(k)) for k in cihaz.kanallar()}
    en_iyi, en_benzer = None, 0.0
    for b in store.region("donanim"):
        k = b.knowledge
        if k.get("tur") != "donanim_cihaz":
            continue
        o = {tuple(x) for x in k.get("kanallar", [])}
        benzer = len(bu & o) / len(bu | o) if bu | o else 0.0
        # eşitlikte daha çok şey çözmüş kart yeğlenir
        if en_iyi is None or (benzer, len(k.get("sema", {}))) > (en_benzer, len(en_iyi.knowledge["sema"])):
            en_iyi, en_benzer = b, benzer
    if en_iyi is None or en_benzer < ESIK:
        return None
    k = en_iyi.knowledge
    ortak = {t[0] for t in bu & {tuple(x) for x in k["kanallar"]}}
    beklenen = {}
    for s, h in k.get("sema", {}).items():
        if h == "sabit":
            beklenen[s] = Hipotez(None, None)
        else:
            kaynak, tur = str(h).split("/")
            beklenen[s] = Hipotez(kaynak, tur)
    return Onbilgi(str(k.get("cihaz", "")), round(en_benzer, 3),
                   frozenset(set(k.get("guvenli", [])) & ortak),
                   frozenset((set(k.get("geri_alinamaz", [])) | set(k.get("kacinilan", []))) & ortak),
                   beklenen)


def kesfet_ve_kaydet(cihaz: Kanal, store: BranchStore, cihaz_adi: str = "cihaz", *,
                     birikim: bool = True, **kw: object) -> list[Branch]:
    """Cihazı çoklu şemayla keşfeder ve çözülmüş her etkiyi kanıtlı dal olarak depoya yazar.

    ``birikim`` açıkken depodaki benzer bir cihazın kartı önbilgi olarak kullanılır. Döndürdüğü etki dalları
    depoya eklenmiştir (``store.put``), yani haritada ve canlı dal panelinde belirir; cihazın kimlik kartı da
    ayrıca saklanır. Belirsiz kalan sensörler saklanmaz: Dal yalnızca kanıtladığını kaydeder.
    """
    if birikim and "onbilgi" not in kw:
        kw["onbilgi"] = onbilgi_bul(store, cihaz)
    sonuc = semayla_kesfet(cihaz, **kw)  # type: ignore[arg-type]
    return kaydet(cihaz, store, cihaz_adi, sonuc)


def kaydet(cihaz: Kanal, store: BranchStore, cihaz_adi: str, sonuc: SemaSonucu) -> list[Branch]:
    """Bir keşif sonucunu depoya yazar: her çözülmüş etki bir dal, sonra cihazın kimlik kartı."""
    geri = {k for g in sonuc.geri_alinamaz for k in g.split("+")}
    dallar = []
    for kaynak, hedef, iliski in sonuc.etkiler():
        kanit = sonuc.kanit(kaynak, hedef)
        if kanit is not None:  # örnek de kanıttan: cihazı yeniden sürmeye gerek yok
            ornek = (kanit.deger, round(kanit.once), round(kanit.sonra))
            dallar.append(store.put(etki_dali(cihaz_adi, kaynak, hedef, iliski, kanit.deneme, ornek,
                                              kaynak in geri, kanit.sozluk())))
            continue
        # bu etkinin kaynağını süren her test onu bir kez daha doğruladı; durgun hâl gözlemi de bir kanıt
        deneme = 1 + sum(1 for g, _ in sonuc.testler if kaynak in g.split("+"))
        ornek = sonuc.ornekler.get((kaynak, hedef)) or _ornek(cihaz, kaynak, hedef)
        b = etki_dali(cihaz_adi, kaynak, hedef, iliski, deneme, ornek, kaynak in geri)
        dallar.append(store.put(b))
    store.put(cihaz_dali(cihaz_adi, cihaz.kanallar(), sonuc))
    return dallar


def _ornek(cihaz: Kanal, kaynak: str, hedef: str) -> tuple[int, int, int]:
    """Dalda saklanacak somut örnek: kaynağa küçük bir değer yazınca hedefin önce/sonra değeri."""
    sb = {k.ad: k for k in cihaz.kanallar()}
    once = cihaz.oku(hedef)
    deger = sb[kaynak].alt + max(1, (sb[kaynak].ust - sb[kaynak].alt) // 4)
    eski = cihaz.oku(kaynak) if sb[kaynak].okunur else sb[kaynak].alt
    cihaz.yaz(kaynak, deger)
    sonra = cihaz.oku(hedef)
    cihaz.yaz(kaynak, eski)  # geri al
    return (deger, once, sonra)
