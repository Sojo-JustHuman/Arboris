"""Dal haritası: hafızadaki dalları ve aralarındaki bağları arayüze vermek, istenen dalı silmek.

Arayüzdeki "Dallar" penceresi bunu çizer (mavi kâğıt görünümü). Her düğüm bir dal ya da bir belge;
çizgiler "şu dal şunu kullanıyor" bağlarıdır.

Silme, dalı **arşive kaldırır**: Arboris onu artık kullanmaz, haritadan kalkar; ona dayanan dallar
*şüpheli* işaretlenir (yeniden doğrulanana kadar güvenilmez) ve kaç tanesinin etkilendiği kullanıcıya
önceden söylenir. Kayıt defterinden gerçek silme (kara liste) burada kullanılmaz: dal kimlikleri
içerikten türediği için aynı bilgi yeniden hesaplanınca kara listeye çarpar. Aynı bilgi yeniden
öğretilirse dal geri gelir. Tohum dalları (Arboris'in temel kuralları) silinemez; nedeni söylenir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.branch, core.lifecycle, core.store, dil.ingilizce, dil.metin,
        tampon.kurallar
    Kullananlar: arayuz.sunucu, bilgi.formul_cevap, katki
"""

from __future__ import annotations

import json
from typing import Any

from dal.core.branch import Branch, BranchKind, Provenance
from dal.core.lifecycle import State
from dal.core.store import BranchStore

#: Tohum ve rakam tablosu gibi kendiliğinden kurulan dallar "öğrendiklerim" görünümünde gizlenir
OTOMATIK = {Provenance.TOHUM, Provenance.HESAPLANDI}
EN_COK = 2000
#: hesap sonuçları (toplama, çıkarma…) haritada çizilmez, yalnızca sağdaki listede: onlara daha geniş sınır
EN_COK_LISTE = 10000

TUR_ADI = {
    BranchKind.OLGU: "bildiği sonuç",
    BranchKind.KALIP: "genel kural",
    BranchKind.KURAL: "işlem kuralı",
    BranchKind.SINIR: "sınır",
    BranchKind.BIRLESTIRME_KURALI: "birleştirme kuralı",
    BranchKind.SOYUTLAMA: "genelleme",
}

# ---- dalı gündelik dille anlatmak: haritada herkes neye baktığını anlasın
ISLEM_ADI = {"+": "toplama", "-": "çıkarma", "*": "çarpma", "/": "bölme", "^": "üs alma"}
ISARET = {"+": "+", "-": "−", "*": "×", "/": "÷", "^": "^"}
KALIP_ANLAM = {
    "x+0=x": ("0 eklemek değiştirmez", "Bir sayıya 0 eklemek onu değiştirmez (ör. 7 + 0 = 7)."),
    "0+x=x": ("0'a eklemek", "0'a bir sayı eklemek o sayının kendisini verir (ör. 0 + 7 = 7)."),
    "x-0=x": ("0 çıkarmak değiştirmez", "Bir sayıdan 0 çıkarmak onu değiştirmez (ör. 7 − 0 = 7)."),
    "x-x=0": ("Kendinden çıkarınca 0", "Bir sayıyı kendisinden çıkarınca 0 kalır (ör. 7 − 7 = 0)."),
    "x*0=0": ("0 ile çarpınca 0", "0 ile çarpılan her sayı 0 olur (ör. 7 × 0 = 0)."),
    "0*x=0": ("0 ile çarpınca 0", "0'ı herhangi bir sayıyla çarpmak 0 verir (ör. 0 × 7 = 0)."),
    "x*1=x": ("1 ile çarpmak değiştirmez", "Bir sayıyı 1 ile çarpmak onu değiştirmez (ör. 7 × 1 = 7)."),
    "1*x=x": ("1 ile çarpmak değiştirmez", "1'i bir sayıyla çarpmak o sayıyı verir (ör. 1 × 7 = 7)."),
    "x/1=x": ("1'e bölmek değiştirmez", "Bir sayıyı 1'e bölmek onu değiştirmez (ör. 7 ÷ 1 = 7)."),
    "0/x=0": ("0'ı bölünce 0", "0'ı sıfır olmayan bir sayıya bölmek 0 verir (ör. 0 ÷ 7 = 0)."),
    "x^0=1": ("0. kuvvet 1'dir", "0 dışındaki her sayının 0. kuvveti 1'dir (ör. 7⁰ = 1)."),
    "x^1=x": ("1. kuvvet kendisidir", "Bir sayının 1. kuvveti kendisidir (ör. 7¹ = 7)."),
}
SINIR_ANLAM = {
    "payda sıfır olamaz": (
        "Sıfıra bölünmez",
        "Bölmede bölen 0 olamaz: 7 ÷ 0 gibi bir işlemin sonucu yoktur. "
        "Arboris böyle bir soruda hesap yapmaz, nedenini söyler.",
    ),
    "sıfırın negatif kuvveti tanımsız": (
        "0'ın eksi kuvveti yok",
        "0'ın eksi kuvveti (ör. 0⁻²) tanımsızdır, çünkü 1 ÷ 0² demektir ve sıfıra bölünmez.",
    ),
}
KOKEN_METNI = {
    Provenance.TOHUM: "Temel bilgi: Arboris kurulurken geldi.",
    Provenance.HESAPLANDI: "Arboris kendisi hesapladı ve sonucu doğrulayıcıyla kontrol etti.",
    Provenance.KULLANICI: "Bunu sen öğrettin.",
    Provenance.KESFEDILDI: "Arboris bunu kendisi keşfetti (deneyle ya da örneklerden).",
    Provenance.SOYUTLANDI: "Arboris bunu birçok örneğe bakarak genelledi.",
    Provenance.BIRLESIM: "Arboris bunu başka dallarını birleştirerek çıkardı.",
    Provenance.AKTARILDI: "Arboris bunu başka bir alandan aktardı.",
    Provenance.PAKET: "Başka bir kullanıcının katkı paketinden geldi; ana hafızaya karışmaz.",
}
DURUM_METNI = {
    State.ADAY: "yeni; henüz az sınandı",
    State.ETKIN: "kullanılıyor",
    State.KARARLI: "çok kez doğrulandı, güvenilir",
    State.YASAK: "yanlış çıktı; kullanılmıyor",
    State.SOYUTLANDI: "bir genel kurala katıldı",
    State.ARSIV: "silindi (arşivde); kullanılmıyor",
}


# ---- İngilizce arayüz için aynı anlatımlar
KATEGORI_EN = {
    # yalniz-yerel >>>
    "Donanımda keşfettikleri": "Discovered in hardware",
    # <<< yalniz-yerel
    "Gelen katkılar": "Incoming contributions",
    "Senin öğrettiklerin": "What you taught",
    "Keşfettikleri": "Its discoveries",
    "Genel kurallar": "General rules",
    "Temel kurallar ve sınırlar": "Core rules and limits",
    "Hesapladığı sonuçlar": "Computed results",
    "Diğer": "Other",
    "Belgeler": "Documents",
    "Belgelerden öğrendikleri": "Learned from documents",
    "Tampondan öğrenilen kurallar": "Rules learned from the buffer model",
    "İnternetten öğrendikleri": "Learned from the internet",
}
ISLEM_ADI_EN = {"+": "addition", "-": "subtraction", "*": "multiplication", "/": "division", "^": "powers"}
TUR_ADI_EN = {
    BranchKind.OLGU: "known result",
    BranchKind.KALIP: "general rule",
    BranchKind.KURAL: "operation rule",
    BranchKind.SINIR: "limit",
    BranchKind.BIRLESTIRME_KURALI: "combination rule",
    BranchKind.SOYUTLAMA: "generalization",
}
KALIP_ANLAM_EN = {
    "x+0=x": ("Adding 0 changes nothing", "Adding 0 to a number doesn't change it (e.g. 7 + 0 = 7)."),
    "0+x=x": ("Adding to 0", "Adding a number to 0 gives that number (e.g. 0 + 7 = 7)."),
    "x-0=x": (
        "Subtracting 0 changes nothing",
        "Subtracting 0 from a number doesn't change it (e.g. 7 − 0 = 7).",
    ),
    "x-x=0": ("A number minus itself is 0", "Subtracting a number from itself leaves 0 (e.g. 7 − 7 = 0)."),
    "x*0=0": ("Times 0 is 0", "Any number multiplied by 0 is 0 (e.g. 7 × 0 = 0)."),
    "0*x=0": ("Times 0 is 0", "0 multiplied by any number is 0 (e.g. 0 × 7 = 0)."),
    "x*1=x": ("Times 1 changes nothing", "Multiplying a number by 1 doesn't change it (e.g. 7 × 1 = 7)."),
    "1*x=x": ("Times 1 changes nothing", "1 times a number gives that number (e.g. 1 × 7 = 7)."),
    "x/1=x": ("Dividing by 1 changes nothing", "Dividing a number by 1 doesn't change it (e.g. 7 ÷ 1 = 7)."),
    "0/x=0": ("0 divided is 0", "0 divided by a non-zero number is 0 (e.g. 0 ÷ 7 = 0)."),
    "x^0=1": ("Power 0 is 1", "Every number except 0 to the power 0 is 1 (e.g. 7⁰ = 1)."),
    "x^1=x": ("Power 1 is itself", "A number to the power 1 is itself (e.g. 7¹ = 7)."),
}
SINIR_ANLAM_EN = {
    "payda sıfır olamaz": (
        "No division by zero",
        "In division the divisor can't be 0: something like 7 ÷ 0 has no "
        "result. Arboris doesn't compute such a question; it explains why.",
    ),
    "sıfırın negatif kuvveti tanımsız": (
        "No negative power of 0",
        "A negative power of 0 (e.g. 0⁻²) is undefined, "
        "because it means 1 ÷ 0², and you can't divide by zero.",
    ),
}
KOKEN_EN = {
    Provenance.TOHUM: "Core knowledge: it came with Arboris when it was installed.",
    Provenance.HESAPLANDI: "Arboris computed it itself and checked the result with its verifier.",
    Provenance.KULLANICI: "You taught this.",
    Provenance.KESFEDILDI: "Arboris discovered this itself (by experiment or from examples).",
    Provenance.SOYUTLANDI: "Arboris generalized this from many examples.",
    Provenance.BIRLESIM: "Arboris derived this by combining other branches.",
    Provenance.AKTARILDI: "Arboris transferred this from another area.",
    Provenance.PAKET: "It came from another user's contribution package; it stays apart from the main memory.",
}
DURUM_EN = {
    State.ADAY: "new; tested only a little",
    State.ETKIN: "in use",
    State.KARARLI: "verified many times, trusted",
    State.YASAK: "turned out wrong; not used",
    State.SOYUTLANDI: "absorbed into a general rule",
    State.ARSIV: "deleted (archived); not used",
}


def _sayi(v: Any) -> str:
    from dal.dil.metin import fmt_number

    try:
        return fmt_number(v)
    except Exception:
        return str(v)


def anlam(store: BranchStore, b: Branch, dil: str = "tr") -> dict[str, str]:
    """Dalın gündelik dille anlatımı: kutu başlığı, tek cümlelik anlamı, kökeni ve ne kadar güvenildiği."""
    if dil == "en":
        return _anlam_en(store, b)
    k = b.knowledge
    # yalniz-yerel >>>
    if k.get("tur") in DONANIM_TURLERI:
        return _donanim_anlam(b, "tr")
    # <<< yalniz-yerel
    op = str(k.get("op", ""))
    baslik, cumle = etiket(b), ""
    if k.get("alan") == "fiil":
        cumle = f"Sen öğrettin: “{k['name']}” dediğinde bir şey yapmamı istiyorsun. Bu sözü her ekiyle tanırım."
    elif k.get("alan") == "soz":
        cumle = (f"Sen öğrettin: tarifinde “{k['body']['eski']}” dediğinde “{k['body']['yeni']}” demek istiyorsun. Yalnızca "
                 "anlamadığım yerde kullanırım.")
    elif b.kind is BranchKind.OLGU and {"op", "args", "result"} <= set(k) and len(k["args"]) == 2:
        a1, a2 = (_sayi(x) for x in k["args"])
        isaret = ISARET.get(op, op)
        baslik = f"{a1} {isaret} {a2} = {_sayi(k['result'])}"
        if b.provenance is Provenance.KULLANICI:
            cumle = (
                (
                    f"Sen öğrettin: {baslik}. “{op}” senin tanımladığın bir işlem; Arboris bu örneklerden "
                    "işlemin kuralını çıkarmaya çalışır."
                )
                if op not in ISLEM_ADI
                else f"Sen öğrettin: {baslik}."
            )
        else:
            cumle = (
                f"{ISLEM_ADI.get(op, op).capitalize()} sonucu: {baslik}. Aynı soru yeniden gelirse Arboris "
                "hesaplamadan hafızasından cevaplar."
            )
    elif b.kind is BranchKind.KALIP and str(k.get("name", "")) in KALIP_ANLAM:
        baslik, cumle = KALIP_ANLAM[str(k["name"])]
        cumle += " Bu kural sayesinde böyle sorular hesap yapmadan cevaplanır."
    elif b.kind is BranchKind.SINIR and str(k.get("message", "")) in SINIR_ANLAM:
        baslik, cumle = SINIR_ANLAM[str(k["message"])]
    elif b.kind is BranchKind.SINIR:
        baslik, cumle = (
            str(k.get("message", baslik)),
            f"Bir sınır: {k.get('message', '')}. Arboris bu durumda hesap yapmaz.",
        )
    elif b.kind is BranchKind.KURAL and k.get("rule") == "degisme":
        ad = ISLEM_ADI.get(op, op)
        baslik = f"{ad.capitalize()}da sıra önemsiz"
        cumle = (
            f"Değişme kuralı: a {ISARET.get(op, op)} b = b {ISARET.get(op, op)} a (ör. 3 {ISARET.get(op, op)} 5 "
            f"ile 5 {ISARET.get(op, op)} 3 aynı). Arboris bir {ad} sonucunu biliyorsa ters sırasını yeniden "
            "hesaplamaz."
        )
    else:
        cumle = f"{TUR_ADI.get(b.kind, str(b.kind)).capitalize()}: {etiket(b)}"
    e = b.evidence
    sinandi = e.exact + e.approx + e.wrong
    if e.wrong and e.wrong * 3 >= max(1, sinandi):
        guven = f"{sinandi} kez sınandı, {e.wrong} kez yanıldı; güvenilmiyor"
    elif sinandi:
        guven = f"{sinandi} kez sınandı" + (f", {e.wrong} kez yanıldı" if e.wrong else ", hiç yanılmadı")
    elif b.provenance is Provenance.TOHUM:
        guven = "temel bilgi; sınanması gerekmiyor"
    elif b.provenance is Provenance.HESAPLANDI:
        guven = "hesaplanırken doğrulandı"
    else:
        guven = "henüz sınanmadı"
    sinama = b.extra.get("katki_sinama")
    if sinama:
        guven = {
            "dogru": "Arboris kendi hesabıyla sınadı: doğru",
            "yanlis": "Arboris kendi hesabıyla sınadı: YANLIŞ, kullanılmıyor",
            "sinanamaz": "sınanamıyor (kişiye özel bir işlem ya da kural); doğrulanmadı",
        }.get(str(sinama), guven)
    if e.uses:
        guven += f"; {e.uses} kez kullanıldı"
    dayandigi, dayanan = len(b.depends_on), len(store.dependents(b.id))
    bag = []
    if dayandigi:
        bag.append(f"{dayandigi} dala dayanıyor")
    if dayanan:
        bag.append(f"{dayanan} dal buna dayanıyor; silinirse onlar şüpheli işaretlenir")
    return {
        "baslik": baslik,
        "cumle": cumle,
        "koken": KOKEN_METNI.get(b.provenance, str(b.provenance)),
        "durum": DURUM_METNI.get(b.state, str(b.state)),
        "guven": guven,
        "bag": "; ".join(bag) or "başka dallarla bağı yok",
    }


# yalniz-yerel >>>
DONANIM_TURLERI = ("donanim_etki", "donanim_cihaz")
_DONANIM_ILISKI = {"ikili": "açık/kapalı", "oranli": "oranlı", "ters": "ters", "olcekli": "kendi ölçeğinde orantılı",
                   "esik": "eşikte değişiyor", "artan": "artırıyor", "azalan": "azaltıyor",
                   "degisiyor": "değiştiriyor, biçimi belli değil"}
_DONANIM_ILISKI_EN = {"ikili": "on/off", "oranli": "proportional", "ters": "inverted",
                      "olcekli": "proportional on its own scale", "esik": "changes at a threshold",
                      "artan": "increases", "azalan": "decreases", "degisiyor": "changes it, shape unknown"}


def _kanit_cumlesi(k: dict[str, Any], en: bool) -> str:
    """Toleranslı etkinin dayanağı: kaç gerçek, kaç boş deneme; eşik varsa hangi aralıkta."""
    d = k.get("kanit")
    if not isinstance(d, dict):
        return ""
    esik = d.get("esik")
    if en:
        return (f" With {d['deger']} written it went from {d['once']:g} to {d['sonra']:g}; seen in all {d['deneme']} real "
                f"trials and in none of the {d['bos']} empty ones."
                + (f" The change starts between {esik[0]} and {esik[1]}." if esik else ""))
    return (f" {d['deger']} yazılınca {d['once']:g} iken {d['sonra']:g} oldu; {d['deneme']} gerçek denemenin hepsinde görüldü, "
            f"{d['bos']} boş denemenin hiçbirinde görülmedi."
            + (f" Değişim {esik[0]} ile {esik[1]} arasında başlıyor." if esik else ""))


# <<< yalniz-yerel
def etiket(b: Branch) -> str:
    k = b.knowledge
    # yalniz-yerel >>>
    if k.get("tur") == "donanim_cihaz":
        return f"{k.get('cihaz', 'cihaz')}: kimlik kartı ({len(k.get('kanallar', []))} kanal)"
    if k.get("tur") == "donanim_etki":
        return f"{k['kaynak']} → {k['hedef']} ({_DONANIM_ILISKI.get(str(k.get('iliski')), k.get('iliski'))})"
    # <<< yalniz-yerel
    if b.kind is BranchKind.OLGU and {"op", "args", "result"} <= set(k):
        args = [str(a) for a in k["args"]]
        op = str(k["op"])
        govde = f" {op} ".join(args) if len(args) == 2 and len(op) <= 2 else f"{op}({', '.join(args)})"
        return f"{govde} = {k['result']}"
    for alan in ("ad", "name", "formul", "formula", "ifade", "kural", "rule", "message", "aciklama", "metin"):
        if isinstance(k.get(alan), str) and k[alan]:
            return str(k[alan])[:80]
    s = json.dumps(k, ensure_ascii=False)
    return s[:80] + ("…" if len(s) > 80 else "")


# yalniz-yerel >>>
def _cihaz_karti_anlam(b: Branch, dil: str) -> dict[str, str]:
    """Cihazın kimlik kartı: neyi tanıttı, neyi çözdü, neyi güvenle sürebildi, neye dokunmamalı."""
    k = b.knowledge
    ad, n = k.get("cihaz", ""), len(k.get("kanallar", []))
    sema = k.get("sema", {})
    cozulen = sum(1 for v in sema.values() if v != "sabit")
    guvenli = ", ".join(k.get("guvenli", [])) or "—"
    tehlike = ", ".join(sorted(set(k.get("geri_alinamaz", [])) | set(k.get("kacinilan", []))))
    if dil == "en":
        uyari = f" ⚠ Do not drive: {tehlike} (irreversible)." if tehlike else ""
        return {"baslik": f"{ad}: identity card ({n} channels)",
                "cumle": (f"What it learned about this device: {cozulen} effects solved; channels it can drive "
                          f"and reverse safely: {guvenli}.{uyari} When it meets a similar device, it starts from this."),
                "koken": f"Hardware discovery on “{ad}”: summary of what it found by trying.",
                "durum": DURUM_EN.get(b.state, str(b.state)),
                "guven": f"built from {b.evidence.exact} experiments on this device",
                "bag": "used as prior knowledge for similar devices"}
    uyari = f" ⚠ Sürme: {tehlike} (geri alınamaz)." if tehlike else ""
    return {"baslik": etiket(b),
            "cumle": (f"Bu cihaz hakkında öğrendikleri: {cozulen} etki çözüldü; güvenle sürüp geri alabildiği "
                      f"kanallar: {guvenli}.{uyari} Benzer bir cihazla karşılaşınca buradan başlar."),
            "koken": f"Donanım keşfi (“{ad}”): deneyerek bulduklarının özeti.",
            "durum": DURUM_METNI.get(b.state, str(b.state)),
            "guven": f"bu cihazda {b.evidence.exact} deneyle kuruldu",
            "bag": "benzer cihazlarda önbilgi olarak kullanılır"}


def _donanim_anlam(b: Branch, dil: str) -> dict[str, str]:
    k = b.knowledge
    if k.get("tur") == "donanim_cihaz":
        return _cihaz_karti_anlam(b, dil)
    kaynak, hedef = k["kaynak"], k["hedef"]
    iliski = str(k.get("iliski"))
    deneme = b.evidence.exact
    if dil == "en":
        tur = _DONANIM_ILISKI_EN.get(iliski, iliski)
        nasil = {"on/off": f"writing to {kaynak} turns {hedef} on",
                 "proportional": f"{hedef} follows the value written to {kaynak}",
                 "inverted": f"{hedef} is on while {kaynak} is off"}.get(tur, f"{kaynak} drives {hedef}")
        uyari = " ⚠ Driving it does not reverse (irreversible)." if k.get("geri_alinamaz") else ""
        return {"baslik": etiket(b),
                "cumle": f"Found by experiment: {nasil} ({tur}). Confirmed in {deneme} trials.{_kanit_cumlesi(k, True)}{uyari}",
                "koken": f"Hardware discovery on “{k.get('cihaz', '')}”: found by trying, not told.",
                "durum": DURUM_EN.get(b.state, str(b.state)),
                "guven": f"discovered by experiment, confirmed in {deneme} trials",
                "bag": "not connected to other branches"}
    tur = _DONANIM_ILISKI.get(iliski, iliski)
    nasil = {"açık/kapalı": f"{kaynak}'e değer yazınca {hedef} açılıyor",
             "oranlı": f"{hedef}, {kaynak}'e yazılan değeri izliyor",
             "ters": f"{kaynak} kapalıyken {hedef} yanıyor, açılınca sönüyor"}.get(tur, f"{kaynak} {hedef}'i sürüyor")
    uyari = " ⚠ Sürünce eski hâline dönmüyor (geri alınamaz)." if k.get("geri_alinamaz") else ""
    return {"baslik": etiket(b),
            "cumle": f"Deneyerek buldu: {nasil} ({tur}). {deneme} denemede doğrulandı.{_kanit_cumlesi(k, False)}{uyari}",
            "koken": f"Donanım keşfi (“{k.get('cihaz', '')}”): söylenerek değil, deneyerek buldu.",
            "durum": DURUM_METNI.get(b.state, str(b.state)),
            "guven": f"deneyerek bulundu, {deneme} denemede doğrulandı",
            "bag": "başka dallarla bağı yok"}


# <<< yalniz-yerel
def _anlam_en(store: BranchStore, b: Branch) -> dict[str, str]:
    from dal.dil.ingilizce import ISARET as ISARET_EN
    from dal.dil.ingilizce import sayi_yaz

    # yalniz-yerel >>>
    if b.knowledge.get("tur") in DONANIM_TURLERI:
        return _donanim_anlam(b, "en")
    # <<< yalniz-yerel

    k = b.knowledge
    op = str(k.get("op", ""))
    baslik, cumle = etiket(b), ""
    if k.get("alan") == "fiil":
        cumle = f"You taught me: “{k['name']}” means you want me to make something. I know it with any ending."
    elif k.get("alan") == "soz":
        cumle = (f"You taught me: in a description, “{k['body']['eski']}” means “{k['body']['yeni']}”. I only use it where I "
                 "would otherwise be stuck.")
    elif b.kind is BranchKind.OLGU and {"op", "args", "result"} <= set(k) and len(k["args"]) == 2:
        a1, a2 = (sayi_yaz(x) for x in k["args"])
        baslik = f"{a1} {ISARET_EN.get(op, op)} {a2} = {sayi_yaz(k['result'])}"
        if b.provenance is Provenance.KULLANICI:
            cumle = (
                (
                    f"You taught this: {baslik}. “{op}” is an operation you defined; Arboris tries to infer its "
                    "rule from these examples."
                )
                if op not in ISLEM_ADI
                else f"You taught this: {baslik}."
            )
        else:
            cumle = (
                f"{ISLEM_ADI_EN.get(op, op).capitalize()} result: {baslik}. If the same question comes again, "
                "Arboris answers from memory without computing."
            )
    elif b.kind is BranchKind.KALIP and str(k.get("name", "")) in KALIP_ANLAM_EN:
        baslik, cumle = KALIP_ANLAM_EN[str(k["name"])]
        cumle += " Thanks to this rule, such questions are answered without computing."
    elif b.kind is BranchKind.SINIR and str(k.get("message", "")) in SINIR_ANLAM_EN:
        baslik, cumle = SINIR_ANLAM_EN[str(k["message"])]
    elif b.kind is BranchKind.SINIR:
        cumle = f"A limit: {k.get('message', '')}. Arboris doesn't compute in this case."
    elif b.kind is BranchKind.KURAL and k.get("rule") == "degisme":
        ad = ISLEM_ADI_EN.get(op, op)
        s = ISARET_EN.get(op, op)
        baslik = f"Order doesn't matter in {ad}"
        cumle = (
            f"Commutative rule: a {s} b = b {s} a (e.g. 3 {s} 5 equals 5 {s} 3). If Arboris knows one {ad} "
            "result, it doesn't recompute the reversed order."
        )
    else:
        cumle = f"{TUR_ADI_EN.get(b.kind, str(b.kind)).capitalize()}: {etiket(b)}"
    e = b.evidence
    sinandi = e.exact + e.approx + e.wrong

    def kez(n: int) -> str:
        return "once" if n == 1 else f"{n} times"

    if e.wrong and e.wrong * 3 >= max(1, sinandi):
        guven = f"tested {kez(sinandi)}, wrong {kez(e.wrong)}; not trusted"
    elif sinandi:
        guven = f"tested {kez(sinandi)}" + (f", wrong {kez(e.wrong)}" if e.wrong else ", never wrong")
    elif b.provenance is Provenance.TOHUM:
        guven = "core knowledge; doesn't need testing"
    elif b.provenance is Provenance.HESAPLANDI:
        guven = "verified when computed"
    else:
        guven = "not tested yet"
    sinama = b.extra.get("katki_sinama")
    if sinama:
        guven = {
            "dogru": "Arboris checked it with its own calculation: correct",
            "yanlis": "Arboris checked it with its own calculation: WRONG, not used",
            "sinanamaz": "can't be tested (a personal operation or rule); not verified",
        }.get(str(sinama), guven)
    if e.uses:
        guven += f"; used {e.uses} times"
    dayandigi, dayanan = len(b.depends_on), len(store.dependents(b.id))
    bag = []
    if dayandigi:
        bag.append(f"relies on {dayandigi} branches")
    if dayanan:
        bag.append(f"{dayanan} branches rely on it; if deleted they are marked suspect")
    return {
        "baslik": baslik,
        "cumle": cumle,
        "koken": KOKEN_EN.get(b.provenance, str(b.provenance)),
        "durum": DURUM_EN.get(b.state, str(b.state)),
        "guven": guven,
        "bag": "; ".join(bag) or "not connected to other branches",
    }


def kategori(b: Branch) -> tuple[str, str]:
    """(kategori, alt grup): haritada dalların ağaç gibi dizildiği iki düzey."""
    # yalniz-yerel >>>
    if b.knowledge.get("tur") in DONANIM_TURLERI:
        return "Donanımda keşfettikleri", str(b.knowledge.get("cihaz", "cihaz"))
    # <<< yalniz-yerel
    if b.region.startswith("katki/") or b.provenance is Provenance.PAKET:
        kat = "Gelen katkılar"
    elif b.provenance is Provenance.KULLANICI:
        kat = "Senin öğrettiklerin"
    elif b.provenance is Provenance.KESFEDILDI:
        kat = "Keşfettikleri"
    elif b.kind in (BranchKind.KALIP, BranchKind.SOYUTLAMA):
        kat = "Genel kurallar"
    elif b.kind in (BranchKind.SINIR, BranchKind.KURAL, BranchKind.BIRLESTIRME_KURALI):
        kat = "Temel kurallar ve sınırlar"
    elif b.kind is BranchKind.OLGU and b.provenance in OTOMATIK:
        kat = "Hesapladığı sonuçlar"
    else:
        kat = "Diğer"
    if b.kind is BranchKind.OLGU and "op" in b.knowledge:
        o = str(b.knowledge["op"])
        alt = ISLEM_ADI.get(o) or f"senin işlemin “{o}”"
    else:
        alt = TUR_ADI.get(b.kind, str(b.kind))
    return kat, alt


def _dugum(store: BranchStore, b: Branch, dil: str = "tr") -> dict[str, Any]:
    e = b.evidence
    kat, alt = kategori(b)
    tur = TUR_ADI.get(b.kind, str(b.kind))
    if dil == "en":
        kat = KATEGORI_EN.get(kat, kat)
        o = str(b.knowledge.get("op", ""))
        alt = (
            (ISLEM_ADI_EN.get(o) or f"your operation “{o}”")
            if b.kind is BranchKind.OLGU and o
            else TUR_ADI_EN.get(b.kind, str(b.kind))
        )
        # yalniz-yerel >>>
        if b.knowledge.get("tur") in DONANIM_TURLERI:  # donanımda grup cihaz adıdır, dil ne olursa olsun
            alt = kategori(b)[1]
        # <<< yalniz-yerel
        tur = TUR_ADI_EN.get(b.kind, str(b.kind))
    return {
        "id": b.id,
        "tur": tur,
        "kategori": kat,
        "grup": alt,
        "anlam": anlam(store, b, dil),
        "ilk": b.provenance is Provenance.KULLANICI,
        "bolge": b.region,
        "durum": str(b.state),
        "koken": str(b.provenance),
        "etiket": etiket(b),
        "bilgi": b.knowledge,
        "kanit": {"kesin": e.exact, "yaklasik": e.approx, "yanlis": e.wrong, "kullanim": e.uses},
        "supheli": store.is_suspect(b.id),
        # hesap sonuçları (toplama, çıkarma…) binlerce birikir: haritada açılmaz, sağ sütunda listelenir
        "yigin": b.kind is BranchKind.OLGU and "op" in b.knowledge,
    }


_SI_ADLARI = {
    (1, 2, -2, 0, 0): "J",
    (1, 1, -2, 0, 0): "N",
    (1, 2, -3, 0, 0): "W",
    (0, 0, -1, 0, 0): "Hz",
    (1, -1, -2, 0, 0): "Pa",
    (0, 0, 1, 1, 0): "C",
    (1, 2, -3, -1, 0): "V",
    (1, 2, -1, 0, 0): "J·s",
    (0, 1, -1, 0, 0): "m/s",
    (0, 1, -2, 0, 0): "m/s²",
    (1, 1, -1, 0, 0): "kg·m/s",
}
_UST_YAZ = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def _si_birim(boyut: list[int] | tuple[int, ...] | None) -> str:
    if boyut is None:
        return ""
    b = tuple(boyut)
    if b in _SI_ADLARI:
        return _SI_ADLARI[b]
    parca = [
        f"{ad}{'' if us == 1 else str(us).translate(_UST_YAZ)}"
        for ad, us in zip(("kg", "m", "s", "A", "K"), b, strict=True)
        if us
    ]
    return "·".join(parca)


def _sayi_yaz(x: float, dil: str) -> str:
    if x == 0 or 1e-3 <= abs(x) < 1e6:
        s = f"{x:.4g}"
    else:
        us = int(f"{x:e}".split("e")[1])
        s = f"{x / 10**us:.3g} × 10{str(us).translate(_UST_YAZ)}"
    return s.replace(".", ",") if dil == "tr" else s


def _ogrenilen_dugum(o: dict[str, Any], dil: str) -> dict[str, Any]:
    en = dil == "en"
    v, ad, sira = o["veri"], o["belge_ad"], o["sira"]
    yer = f"‘{ad}’, paragraph {sira}" if en else f"‘{ad}’, {sira}. paragraf"
    if o["tur"] == "sabit":
        cumle = (
            f"A constant written in {yer}: {o['metin']}. Recorded as the source states it."
            if en
            else f"{yer} içinde yazan sabit: {o['metin']}. Kaynakta yazdığı gibi kaydedildi."
        )
        durum = "etkin"
    else:
        ornek = v.get("ornek") or {}
        degerler = ", ".join(ornek.get("degerler", {}).values())
        if o["durum"] == "dogrulandi":
            hesap = _sayi_yaz(ornek["arboris_hesabi"], dil)
            kitap = ornek.get("kitabin_metni") or _sayi_yaz(ornek["kitabin_sonucu"], dil)
            cumle = (
                f"A formula from {yer}. Arboris checked it against the book's own worked example: with {degerler} "
                f"its own calculation gives {hesap}, the book says {kitap} (difference {100 * ornek['fark']:.1f}%), "
                "and the units match. Verified."
                if en
                else f"{yer} içindeki formül. Arboris kitabın kendi çözümlü örneğiyle sınadı: {degerler} için kendi "
                f"hesabı {hesap}, kitabın sonucu {kitap} (fark %{100 * ornek['fark']:.1f}); birimler de tutuyor. "
                "Doğrulandı."
            )
            durum = "kararli"
        elif o["durum"] == "supheli":
            if ornek and ornek.get("birim_tutuyor") is False:
                neden_en, neden_tr = (
                    "the units of the two sides don't match",
                    "iki tarafın birimleri tutmuyor",
                )
            elif ornek:
                neden_en = (
                    f"with {degerler} its own calculation gives {_sayi_yaz(ornek['arboris_hesabi'], dil)}, "
                    f"but the book says {_sayi_yaz(ornek['kitabin_sonucu'], dil)}"
                )
                neden_tr = (
                    f"{degerler} için kendi hesabı {_sayi_yaz(ornek['arboris_hesabi'], dil)}, ama kitap "
                    f"{_sayi_yaz(ornek['kitabin_sonucu'], dil)} diyor"
                )
            else:
                neden_en, neden_tr = (
                    "the units of the two sides don't match",
                    "iki tarafın birimleri tutmuyor",
                )
            cumle = (
                f"A formula read from {yer}, but it failed the check: {neden_en}. It was probably misread from the "
                "PDF (exponents and fractions often break); Arboris doesn't use it."
                if en
                else f"{yer} içinden okunan formül, ama sınamada tutmadı: {neden_tr}. Büyük ihtimalle PDF'ten yanlış "
                "okundu (üsler ve kesirler sık bozulur); Arboris bunu kullanmaz."
            )
            durum = "yasak"
        else:
            ek_en = " Its units do match." if v.get("birim_uygun") else ""
            ek_tr = " Birimleri tutuyor." if v.get("birim_uygun") else ""
            cumle = (
                f"A formula from {yer}. There was no worked example nearby to check it with, so it isn't verified yet "
                f"and isn't trusted.{ek_en}"
                if en
                else f"{yer} içindeki formül. Yakında sınanacak çözümlü bir örnek yoktu; henüz doğrulanmadı, güvenilmez "
                f"sayılır.{ek_tr}"
            )
            durum = "aday"
    if o.get("duzeltildi"):
        cumle = (
            f"You corrected this; Arboris had read it from the document as “{o['kitaptan']}”. "
            if en
            else f"Bunu sen düzelttin; Arboris belgeden “{o['kitaptan']}” diye okumuştu. "
        ) + cumle.replace("A constant written in", "A constant in").replace("içinde yazan sabit", "içindeki sabit")
    if o["paylasilir"]:
        cumle += (
            " This fact (not the book's text) can be shared as a contribution, with its source."
            if en
            else " Bu bilgi (kitabın cümlesi değil) kaynağıyla birlikte katkı olarak paylaşılabilir."
        )
    elif o["kaynak_turu"] == "bilinmiyor":
        cumle += (
            " The document's source wasn't stated, so this stays on this computer only."
            if en
            else " Belgenin nereden edinildiği belirtilmediği için yalnızca bu bilgisayarda kalır."
        )
    turler = {"formul": ("formula", "formül"), "sabit": ("constant", "sabit")}[o["tur"]]
    kat = "Learned from documents" if en else "Belgelerden öğrendikleri"
    anlam = {
        "baslik": o["metin"],
        "cumle": cumle,
        "koken": (
            (f"Your correction (read from {yer} as “{o['kitaptan']}”)" if en
             else f"Senin düzeltmen ({yer} içinden “{o['kitaptan']}” diye okunmuştu)")
            if o.get("duzeltildi")
            else (f"Extracted from {yer}" if en else f"{yer} içinden çıkarıldı")
        ),
        "durum": {
            "kararli": ("verified", "doğrulandı"),
            "aday": ("not verified", "sınanmadı"),
            "yasak": ("failed the check", "sınamada tutmadı"),
            "etkin": ("as in the source", "kaynakta yazdığı gibi"),
        }[durum][0 if en else 1],
        "guven": ("checked against the book's example" if en else "kitabın örneğiyle sınandı")
        if durum == "kararli"
        else ("not trusted" if en else "güvenilmez")
        if durum in ("aday", "yasak")
        else ("source" if en else "kaynak"),
        "bag": o["belge_ad"],
    }
    return {
        "id": o["id"],
        "tur": turler[0 if en else 1],
        "kategori": kat,
        "grup": ad,
        "anlam": anlam,
        "ilk": False,
        "bolge": "belgeler",
        "durum": durum,
        "koken": "belge",
        "etiket": o["metin"],
        "belge_kaynakli": True,
        "duzeltildi": bool(o.get("duzeltildi")),
        "kitaptan": o.get("kitaptan", ""),
        "ogr_tur": o["tur"],
        "bilgi": {k: x for k, x in v.items() if k != "ornek"}
        | ({"örnek": v["ornek"]} if v.get("ornek") else {}),
        "kanit": {},
        "supheli": False,
    }


def _web_dugum(k: dict[str, Any], dil: str) -> dict[str, Any]:
    """İnternetten (Python belgesinden) sınanarak öğrenilmiş bir tanım."""
    import time as _t

    en = dil == "en"
    tarih = _t.strftime("%Y-%m-%d", _t.localtime(k["tarih"]))
    ornek = "; ".join(f"{o['kod']} → {o['gorulen']}" for o in k["ornekler"][:3])
    if en:
        anlam = {
            "baslik": k["imza"],
            "cumle": f"Arboris read “{k['ad']}” in the Python documentation and ran its examples in its own sandbox: "
            f"{k['tutan']} of {k['toplam']} gave the same result, none contradicted it. What it learned is the "
            f"behaviour it saw itself, not the page's sentences. Examples: {ornek}.",
            "koken": f"Python documentation ({k['adres']}, {k['lisans']}), learned {tarih} in the internet window.",
            "durum": "verified by running", "guven": "tested in the sandbox", "bag": "not connected to other branches",
        }
        kat, grup, tur = "Learned from the internet", "Python documentation", "definition"
    else:
        anlam = {
            "baslik": k["imza"],
            "cumle": f"Arboris “{k['ad']}” tanımını Python belgesinde okudu ve örneklerini kendi kum havuzunda "
            f"çalıştırdı: {k['toplam']} örnekten {k['tutan']}'i aynı sonucu verdi, çelişen olmadı. Öğrendiği şey "
            f"sayfanın cümleleri değil, kendi çalıştırıp gördüğü davranış. Örnekler: {ornek}.",
            "koken": f"Python belgesi ({k['adres']}, {k['lisans']}), {tarih} tarihinde internetli pencerede öğrenildi.",
            "durum": "çalıştırılarak sınandı", "guven": "kum havuzunda sınandı", "bag": "başka dallarla bağı yok",
        }
        kat, grup, tur = "İnternetten öğrendikleri", "Python belgesi", "tanım"
    return {"id": k["id"], "tur": tur, "kategori": kat, "grup": grup, "anlam": anlam, "ilk": False,
            "bolge": "internet", "durum": "kararli", "koken": "internet, sınandı", "etiket": k["ad"],
            "bilgi": {"imza": k["imza"], "tutan": k["tutan"], "toplam": k["toplam"]}, "kanit": {}, "supheli": False}


def _kural_dugum(k: dict[str, Any], dil: str) -> dict[str, Any]:
    """Tampondan öğrenilmiş bir anlama kuralı (dolgu sözcük, ek, eş anlam)."""
    from dal.tampon.kurallar import DOGRULANMA, aciklama

    en = dil == "en"
    n, h, kul = len(k.get("cumleler", [])), int(k.get("hata", 0)), int(k.get("kullanim", 0))
    ornekler = "; ".join(k.get("ornekler", [])[-3:])
    durum = k.get("durum", "aday")
    if en:
        hal = {
            "dogrulandi": f"verified: it worked in {n} different sentences",
            "supheli": f"suspect: you said “wrong” {h} times; not used",
            "aday": f"candidate: it has worked in {n} different sentence(s) so far; {DOGRULANMA} make it verified",
        }[durum]
        anlam = {
            "baslik": aciklama(k, "en"),
            "cumle": f"A rule of understanding Arboris learned: {aciklama(k, 'en')}. The buffer model's rewrite of a "
            "sentence showed this difference; Arboris kept only the smallest set of rules with which its own core "
            "understood the sentence and gave the same answer. It is a rule, not a memorised sentence, so it also "
            f"applies to sentences Arboris has never seen. Status: {hal}. Used {kul} times. Examples: {ornekler}.",
            "koken": f"Suggestion of the buffer model ({k.get('model') or '?'}); checked by Arboris's core.",
            "durum": {"dogrulandi": "verified", "supheli": "suspect", "aday": "candidate"}[durum],
            "guven": "buffer model suggestion",
            "bag": "not connected to other branches",
        }
        kat, grup, tur = "Rules learned from the buffer model", "buffer model suggestions", "rule"
    else:
        hal = {
            "dogrulandi": f"doğrulandı: {n} farklı cümlede işe yaradı",
            "supheli": f"şüpheli: {h} kez “yanlış” dedin; kullanılmıyor",
            "aday": f"aday: şimdiye kadar {n} farklı cümlede işe yaradı; {DOGRULANMA} olunca doğrulanır",
        }[durum]
        anlam = {
            "baslik": aciklama(k, "tr"),
            "cumle": f"Arboris'in öğrendiği bir anlama kuralı: {aciklama(k, 'tr')}. Bu farkı tamponun bir cümleyi "
            "çevirişi gösterdi; Arboris yalnızca, kendi çekirdeğinin cümleyi anlayıp aynı cevabı vermesini sağlayan "
            "en küçük kural kümesini tuttu. Ezberlenmiş bir cümle değil, bir kural; bu yüzden hiç görmediği "
            f"cümlelerde de işe yarar. Durum: {hal}. {kul} kez kullanıldı. Örnekler: {ornekler}.",
            "koken": f"Tampon model önerisi ({k.get('model') or '?'}); Arboris'in çekirdeğiyle sınandı.",
            "durum": {"dogrulandi": "doğrulandı", "supheli": "şüpheli", "aday": "aday"}[durum],
            "guven": "tampon önerisi",
            "bag": "başka dallarla bağı yok",
        }
        kat, grup, tur = "Tampondan öğrenilen kurallar", "tampon önerileri", "kural"
    return {
        "id": k["id"],
        "tur": tur,
        "kategori": kat,
        "grup": grup,
        "anlam": anlam,
        "ilk": False,
        "bolge": "tampon",
        "durum": {"dogrulandi": "kararli", "supheli": "supheli", "aday": "etkin"}[durum],
        "koken": "tampon önerisi",
        "etiket": aciklama(k, dil),
        "bilgi": {"tür": k["tur"], "desen": k["desen"], "farklı cümle": n, "kullanım": kul, "hata": h},
        "kanit": {},
        "supheli": durum == "supheli",
    }


def grafik(
    store: BranchStore,
    *,
    filtre: str = "ogrendiklerim",
    ara: str = "",
    belgeler: list[dict[str, Any]] | None = None,
    dil: str = "tr",
    ogrenilenler: list[dict[str, Any]] | None = None,
    kurallar: list[dict[str, Any]] | None = None,
    web: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Düğümler ve bağlar. ``filtre``: ``ogrendiklerim`` (kendiliğinden kurulanlar hariç) ya da ``hepsi``."""
    q = ara.strip().casefold()
    secilen: list[Branch] = []
    toplam = 0
    for bid in store.ids():
        b = store.get(bid)
        toplam += 1
        if filtre != "hepsi" and (
            b.state is State.ARSIV or (b.provenance in OTOMATIK and b.kind is BranchKind.OLGU)
        ):
            continue
        if q and q not in etiket(b).casefold() and q not in b.id.casefold():
            continue
        secilen.append(b)
    yigin = [b for b in secilen if b.kind is BranchKind.OLGU and "op" in b.knowledge]
    diger = [b for b in secilen if not (b.kind is BranchKind.OLGU and "op" in b.knowledge)]
    kesildi = len(diger) > EN_COK or len(yigin) > EN_COK_LISTE
    secilen = diger[:EN_COK] + yigin[:EN_COK_LISTE]
    kimlikler = {b.id for b in secilen}
    baglar = [{"kaynak": b.id, "hedef": d} for b in secilen for d in b.depends_on if d in kimlikler]
    for b in secilen:  # kullanım bağları (link ile kaydedilenler)
        for k in sorted(store.dependents(b.id)):
            if k in kimlikler:
                baglar.append({"kaynak": k, "hedef": b.id})
    tekil = list({(x["kaynak"], x["hedef"]): x for x in baglar}.values())
    dugumler = [_dugum(store, b, dil) for b in secilen]
    for d in belgeler or []:
        if q and q not in d["ad"].casefold():
            continue
        if dil == "en":
            belge_anlam = {
                "baslik": d["ad"],
                "cumle": f"A document you dropped in ({d['paragraf']} paragraphs, "
                f"{d['sozcuk']} words). Arboris searches it for factual questions and answers with the file "
                "name and paragraph number, and learns formulas and constants from it (checked against the "
                "book's own worked examples; see “Learned from documents”). Source: "
                + {"acik": "openly licensed / public domain", "yasal": "a legal copy"}.get(
                    d.get("kaynak_turu", ""), "not stated"
                )
                + ".",
                "koken": "You dropped it in; it stays on this computer only.",
                "durum": "in the library",
                "guven": "source document",
                "bag": "not connected to other branches",
            }
            kat_ad, grup_ad, tur_ad = "Documents", "your documents", "document"
        else:
            belge_anlam = {
                "baslik": d["ad"],
                "cumle": f"Bıraktığın belge ({d['paragraf']} paragraf, "
                f"{d['sozcuk']} sözcük). Arboris bilgi sorularında bunun içinde de arar ve cevabı belgenin "
                "adı ve paragraf numarasıyla verir; ayrıca ondan formül ve sabit öğrenir (kitabın kendi "
                "örnekleriyle sınanır; bkz. “Belgelerden öğrendikleri”). Kaynağı: "
                + {"acik": "açık lisanslı / telifi düşmüş", "yasal": "yasal kopya"}.get(
                    d.get("kaynak_turu", ""), "belirtilmedi"
                )
                + ".",
                "koken": "Sen bıraktın; yalnızca bu bilgisayarda duruyor.",
                "durum": "kütüphanede",
                "guven": "kaynak belge",
                "bag": "başka dallarla bağı yok",
            }
            kat_ad, grup_ad, tur_ad = "Belgeler", "bıraktığın belgeler", "belge"
        dugumler.append(
            {
                "id": d["id"],
                "tur": tur_ad,
                "belge": True,
                "kategori": kat_ad,
                "grup": grup_ad,
                "anlam": belge_anlam,
                "ilk": False,
                "bolge": "belgeler",
                "durum": "kütüphane",
                "koken": "kullanıcı belgesi",
                "etiket": d["ad"],
                "bilgi": {"paragraf": d["paragraf"], "sözcük": d["sozcuk"], "boyut": d["boyut"]},
                "kanit": {},
                "supheli": False,
            }
        )
    for o in ogrenilenler or []:
        if q and q not in o["metin"].casefold() and q not in o["belge_ad"].casefold():
            continue
        dugumler.append(_ogrenilen_dugum(o, dil))
    for w in web or []:
        if q and q not in w["ad"].casefold():
            continue
        dugumler.append(_web_dugum(w, dil))
    for krl in kurallar or []:
        if q and q not in krl["desen"].casefold() and q not in " ".join(krl.get("ornekler", [])).casefold():
            continue
        dugumler.append(_kural_dugum(krl, dil))
    return {"dugumler": dugumler, "baglar": tekil, "toplam_dal": toplam, "kesildi": kesildi}


def sil(store: BranchStore, bid: str, *, onay: bool = False) -> dict[str, Any]:
    """``onay`` yoksa yalnızca neyin etkileneceğini söyler; varsa arşive kaldırır ve bağımlıları
    şüpheli işaretler."""
    if bid not in store:
        return {"silindi": False, "hata": "Böyle bir dal yok (daha önce silinmiş olabilir)."}
    b = store.get(bid)
    if b.provenance is Provenance.TOHUM:
        return {
            "silindi": False,
            "hata": "Bu, Arboris'in temel kurallarından biri (tohum dalı); hesapların "
            "geri kalanı ona dayanıyor. Silersem Arboris yanlış hesap yapabilir, bu yüzden silmiyorum.",
        }
    if b.state is State.ARSIV:
        return {"silindi": False, "hata": "Bu dal zaten arşivde; Arboris onu kullanmıyor."}
    bagimli = sorted(store.dependents(bid))
    if not onay:
        return {"silindi": False, "onay_gerek": True, "bagimli": len(bagimli), "etiket": etiket(b)}
    supheli = store.invalidate(bid)
    store.set_state(bid, State.ARSIV)
    return {"silindi": True, "supheli": len(supheli)}
