"""Tamponun işi: Arboris'in çekirdeği bir mesajı anlamadığında devreye girmek.

1. **Çeviri:** mesajı (konuşmanın son birkaç turuyla birlikte) Arboris'in anladığı bir isteğe çevirmeyi dener
   (``"47'yi 12 ile çarpsana bi"`` → ``"bunu 12 ile çarp"``). Çeviri varsa cevabı **Arboris'in çekirdeği**
   verir; tampon yalnızca anlamaya yardım etmiştir ve bu cevapta yazar.
2. **Sohbet:** mesaj gündelik konuşmaysa ya da çekirdeğin yapabildiklerinden biri değilse, tampon kişilik
   dosyasındaki (``kisilik.txt``; düzenlenebilir) kurallarla kısa ve doğal karşılık verir. Bilgi vermez:
   cevabında kullanıcının söylemediği bir sayı varsa bir kez daha denenir, yine varsa dürüst bir
   "bilmiyorum" cevabı verilir.
3. **Giydirme:** çekirdeğin konuşmadan çıkardığı anlamları akıcı cümlelere döker. Çekirdeğin vermediği bir ad, sayı, gün
   ya da yeni bir söz eklerse, bir anlamı atlarsa ya da tersine çevirirse yazdığı atılır; çekirdeğin cevabı kalır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.anlama, dil.ingilizce, dil.metin, tampon.istemci
    Kullananlar: arayuz.sunucu, dil.sohbet
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from dal.tampon.istemci import OllamaIstemci

KISILIK = Path(__file__).with_name("kisilik.txt")
GECMIS_TUR = 6

CEVIRI_ISTEMI = """Görevin yalnızca bir yönlendirme kararı vermek. Bilgi verme, hesap yapma, soruyu cevaplama.
Arboris adlı yerel asistanın çekirdeği yalnızca şu kalıplardaki istekleri anlıyor:
- hesap: "47 çarpı 36 kaç", "(3+4)*5", "9'un karesi", önceki sonuca: "bunu 12 ile çarp", "bundan 5 çıkar"
- önceki cevap hakkında: "nasıl buldun", "emin misin", "nereden biliyorsun"
- bilgi sorusu: "<kavram> nedir" (ör. "fotosentez nedir")
- örnekten python: "python'da şunu yaz: 3 -> 9, 5 -> 25"
- python açıklama: "<sözcük> ne yapar" (ör. "split ne yapar")
- belgeden öğrenilmiş formül: "<büyüklük> nasıl hesaplanır", "<büyüklük> kaç, <ad> <değer> <birim>"
  (ör. "fotonun enerjisi nasıl hesaplanır", "frekansı 5e14 Hz olan fotonun enerjisi kaç")
- Arboris hakkında: "ne yapabiliyorsun", "sen kimsin"
Kullanıcının son mesajı bunlardan birine karşılık geliyorsa onu o kalıpla, Türkçe ve kısa yeniden yaz.
Karşılık gelmiyorsa (selamlaşma, duygu, sohbet, Arboris'in yapamadığı bir istek) "sohbet" de.
Yalnızca JSON döndür: {"tur": "arboris", "istek": "<kalıba uygun istek>"} ya da {"tur": "sohbet"}"""

TARIF_ISTEMI = """Görevin bir işin NE OLDUĞUNU tarif etmek. Kod yazma, örnek verme, açıklama ekleme.
Programı Arboris senin tarifinden kendisi kuracak. Yalnızca JSON döndür:
{"tanim": "ne olduğu, ne alıp ne verdiği", "girdiler": {"a": "sayı"}, "kurallar": [["koşul", "sonuç"], ["değilse", "sonuç"]]}
Kurallar:
- önce tanim alanına işin ne olduğunu bir cümleyle yaz; girdiler ve kurallar o cümleye uysun.
- girdi adları tek harf (a, b, c); türleri "sayı", "metin" (adı s) ya da "liste" (adı x). Bir işlem işareti gerekiyorsa adı
  "islem", türü "işaret".
- koşul yoksa koşula "" yaz. Koşullar sırayla denenir.
- sonuç ya bir formül ("a * b / 2"), ya bir sayı, ya tırnaklı bir metin ("\"geçti\""), ya doğru/yanlış, ya da kısa bir Türkçe
  iş cümlesi ("listedeki çift sayıların toplamı", "metnin tersi").
- koşul bir karşılaştırma ("a > 3 ve a < 9 veya a == 20"), "islem +" ya da kısa bir Türkçe koşul ("sayı çift").
- tanımın bütün durumlarını yaz; "geçersiz giriş" gibi kurallar ekleme. Aynı sonucu veren koşulları "veya" ile birleştir.
- döngü, değişken, virgül kullanma. İşi böyle tarif edemiyorsan {"girdiler": {}, "kurallar": []} döndür.
Örnekler:
daire alanı → {"tanim": "yarıçapı verilen dairenin alanını verir", "girdiler": {"a": "sayı"}, "kurallar": [["", "3.14159 * a * a"]]}
işaretle karşılaştırma → {"tanim": "iki sayıyı, seçilen karşılaştırma işaretine göre karşılaştırır", "girdiler": {"a": "sayı", "b": "sayı", "islem": "işaret"}, "kurallar": [["islem >", "a > b"], ["islem <", "a < b"]]}
suyun hali → {"tanim": "sıcaklığa göre suyun buz, su ya da buhar olduğunu söyler", "girdiler": {"a": "sayı"}, "kurallar": [["a <= 0", "\"buz\""], ["a < 100", "\"su\""], ["değilse", "\"buhar\""]]}
listedeki uzun kelimeleri say → {"tanim": "bir kelime listesinde kaç uzun kelime olduğunu sayar", "girdiler": {"x": "liste"}, "kurallar": [["", "x listesindeki 5 harften uzun kelimelerin sayısı"]]}"""

GIYDIRME_ISTEMI = """Sana kullanıcının sorusu ve onun hakkında bilinen cümleler verilecek. Bu cümleleri kullanıcıya "sen" diye
seslenerek, birbirine bağlı, doğal bir paragraf hâlinde söyle.
- Cümlelerin hepsini kullan; anlamlarını ve sözcüklerini koru.
- Hiçbir şey ekleme: ad, sayı, tarih, sıfat, yorum, tahmin, övgü, soru, öneri yok.
- Yeni bir fiil ya da sıfat kullanma; cümleleri yalnızca "ve", "ayrıca", "bir de" gibi sözlerle bağla. Yalnızca paragrafı yaz.
Örnek:
Soru: bisikletim hakkında ne biliyorsun
Cümleler:
- bisikletinin rengi sarı.
- bisikletin 2 yaşında.
- bisikletin frensiz değil.
Cevap: Bisikletinin rengi sarı ve bisikletin 2 yaşında. Ayrıca frensiz değil."""
GIYDIRME_ISTEMI_EN = """You get the user's question and the sentences known about it. Say these sentences to the user as one natural,
connected paragraph in English, addressing the user as "you".
- Use every sentence; keep the meaning and the words.
- Add nothing: no names, numbers, dates, adjectives, comments, guesses or questions. Write only the paragraph.
Example:
Question: what do you know about my bike
Sentences:
- your bike is yellow.
- your bike is 2 years old.
Answer: Your bike is yellow and it is 2 years old."""

_SAYI = re.compile(r"\d+(?:[.,]\d+)?")
#: Tampon kendi adına bilgi ya da yetenek iddia edemez, kaynak gösteremez: bunlar yalnızca çekirdeğin işi.
#: (Bir sohbette "diferansiyel denklemleri çözebilirim" dedi ve uydurma bir Vikipedi maddesi gösterdi.)
_IDDIA = re.compile(
    r"vikipedi|wikipedia|maddesi|kaynağ|kaynak:|according to|"
    r"\b(?:çöz|hesapla|anla|oluştur|yaz|yap|bul|kanıtla|açıkla|türet|integral|türev)\w*(?:abil|ebil)(?:ir|iyor)"
    r"(?:im|um|üm|ım)\b|\bkanıtlar(?:ım)\b|\bçözerim\b|\bhesaplarım\b",
    re.IGNORECASE,
)
#: Çeviri isteğinde geçebilecek, kullanıcının cümlesinde aynen bulunması gerekmeyen kalıp sözcükleri
_KALIP = {
    "arti", "eksi", "carpi", "bolu", "topla", "cikar", "carp", "kac", "nedir", "hesapla", "python",
    "pythonda", "sunu", "yaz", "acikla", "nasil", "buldun", "emin", "misin", "nereden", "biliyorsun",
    "bunu", "sonucu", "ile", "ekle", "karesi", "kupu", "yanlis", "olmali", "dogru", "unut", "yontemini",
    "kendi", "bul", "hesap", "yapmadan", "cevapla", "neler", "yapabiliyorsun", "kimsin",
}


def _dayanakli(istek: str, metin: str) -> bool:
    """Çevirinin içerik sözcükleri kullanıcının **bu** mesajında geçmeli (ekli hâlleri de olur). Yoksa tampon
    isteği konuşmanın eski bir yerinden doldurmuş olur ("sisteminden bahsediyorum" → "fotosentez nedir")."""
    from dal.dil.metin import fold, tr_lower

    yazilan = re.findall(r"\w+", fold(tr_lower(metin)))
    for s in re.findall(r"[^\W\d_]+", fold(tr_lower(istek))):
        if len(s) < 4 or s in _KALIP:
            continue
        if not any(w.startswith(s[:4]) or s.startswith(w[:4]) for w in yazilan if len(w) >= 3):
            return False
    return True


#: giydirirken serbest olan bağlayıcı sözcükler (katlanmış, ilk beş harfi); bunların dışında yeni söz eklenemez
_BAG_SOZ = frozenset("""ayni zaman ayrica bunun yani sira ustel bir bu su da de ve ile ise icin hem olarak olan oldug olup
 senin seni sana sen onun onu ona ayrı bunla diger yandan simdi artik var vardir isim adinda adli kendi daha once sonra
 yazdi gore soyle belir biliy bahse ettig karar verdi verdig almis aldin demis gibi yas yasin
 and also is are has have your you the a an it its he she they his her that which who with as well in addition while too
 named called to of for at on""".split())  # noqa: SIM905
_DEGILLEME = re.compile(r"\b(?:degil\w*|yok\w*|hic|asla|not|no|never|\w+n't)\b|\w+m[iu]yor|\w+m[ae]d[iu]|\w+m[ae]z")


def giydirme_uygun(yazi: str, anlamlar: Sequence[str], soru: str = "") -> bool:
    """Tamponun yazdığı, çekirdeğin verdiği anlamlardan başka bir şey söylemiyor mu ve hepsini söylüyor mu?"""
    from dal.dil.metin import fold

    def sozler(s: str) -> list[str]:
        return re.findall(r"\w+", fold(s))

    def ayni(a: str, b: str) -> bool:
        n = min(5, max(3, min(len(a), len(b)) - 1))
        return a == b or (not a.isdigit() and not b.isdigit() and min(len(a), len(b)) >= 3 and a[:n] == b[:n])

    kaynak, yeni = sozler(" ".join(anlamlar)), sozler(yazi)
    izinli = kaynak + sozler(soru)
    if not yeni or len(yeni) > 2 * len(kaynak) + 25 or "?" in yazi:
        return False
    if any(w not in _BAG_SOZ and w[:5] not in _BAG_SOZ and not any(ayni(w, k) for k in izinli) for w in yeni):
        return False
    if any(len(w) > 3 and w.endswith("m") and w not in kaynak for w in yeni):
        return False  # "seviyorsun" yerine "seviyorum": sözü kendi ağzından söylemiş
    if len(_DEGILLEME.findall(fold(yazi))) != len(_DEGILLEME.findall(fold(" ".join(anlamlar)))):
        return False
    # içerik sözlerinin hepsi yerinde mi ("adı" → "adında" gibi ekler serbest)
    return all(any(ayni(w, k) for k in yeni) for w in kaynak if (len(w) > 3 or w.isdigit()) and w[:5] not in _BAG_SOZ)


def kisilik() -> str:
    try:
        return KISILIK.read_text(encoding="utf-8").strip()
    except OSError:
        return "Sen Arboris'sin. Kısa ve doğal konuş; bilgi verme."


def _gecmis(gecmis: list[dict[str, Any]]) -> list[dict[str, str]]:
    out = []
    for m in gecmis[-2 * GECMIS_TUR :]:
        rol = "user" if m.get("rol") == "ben" else "assistant"
        out.append({"role": rol, "content": str(m.get("metin", ""))[:600]})
    return out


def _json(s: str) -> dict[str, Any]:
    m = re.search(r"\{.*\}", s, re.DOTALL)
    try:
        v = json.loads(m.group(0)) if m else {}
    except ValueError:
        v = {}
    return v if isinstance(v, dict) else {}


class Tampon:
    def __init__(self, istemci: OllamaIstemci) -> None:
        self.istemci = istemci

    def cevir(self, metin: str, gecmis: list[dict[str, Any]]) -> str | None:
        """Mesajı çekirdeğin anlayacağı bir isteğe çevirir; sohbetse None."""
        mesajlar = [
            {"role": "system", "content": CEVIRI_ISTEMI},
            *_gecmis(gecmis),
            {"role": "user", "content": metin},
        ]
        v = _json(self.istemci.sohbet(mesajlar, json_bicim=True, sicaklik=0.0, en_cok=80))
        istek = str(v.get("istek", "")).strip()
        if v.get("tur") != "arboris" or not istek or istek.casefold() == metin.casefold():
            return None
        # Sayı bekçisi: çeviri kullanıcının yazmadığı bir sayı içeremez. Yoksa tampon isteği kendisi doldurmuş
        # olur (ör. "hesap makinesi yap" → uydurulmuş "2, 3 -> 5" örnekleri); bu da bilgi vermek demektir.
        yazilan = {s.replace(",", ".") for s in _SAYI.findall(metin)}
        for m in gecmis[-2 * GECMIS_TUR :]:
            if m.get("rol") == "ben":
                yazilan |= {s.replace(",", ".") for s in _SAYI.findall(str(m.get("metin", "")))}
        if any(s.replace(",", ".") not in yazilan for s in _SAYI.findall(istek)):
            return None
        if not _dayanakli(istek, metin):
            return None
        return istek

    def ingilizce_sozcukler(self, kavram: str) -> list[str]:
        """Türkçe bir programlama kavramı için Python'un İngilizce belgesinde aranacak 1-3 sözcük. Yalnızca
        arama anahtarıdır: bulunan aday Arboris'in kendi denemeleriyle gösterilir, kullanıcı onaylamadan
        hiçbir şey öğrenilmez. Biçime uymayan cevap (cümle, kod, uzun metin) yok sayılır."""
        mesajlar = [
            {"role": "system", "content": "Türkçe bir programlama kavramını, Python'un İngilizce "
             "belgelerinde aranacak 1-3 İngilizce sözcükle karşıla. Açıklama yazma. Yalnızca JSON döndür: "
             '{"sozcukler": ["...", "..."]}'},
            {"role": "user", "content": kavram},
        ]
        v = _json(self.istemci.sohbet(mesajlar, json_bicim=True, sicaklik=0.0, en_cok=40))
        sozcukler = v.get("sozcukler", [])
        if not isinstance(sozcukler, list):
            return []
        return [s.strip().lower() for s in sozcukler[:3]
                if isinstance(s, str) and re.fullmatch(r"[A-Za-z][A-Za-z ]{1,24}", s.strip())]

    def tarif(self, konu: str) -> dict[str, Any] | None:
        """Bir işin ne olduğunun tarifi; programı ``dal.kod.cumle.tariften`` ile Arboris kurar. Tarif kanıt değildir:
        çıkan program kendi denemeleriyle gösterilir, kullanıcı onaylamadan öğrenilmez."""
        v = _json(self.istemci.sohbet([{"role": "system", "content": TARIF_ISTEMI}, {"role": "user", "content": konu}],
                                      json_bicim=True, sicaklik=0.0, en_cok=300))
        if not isinstance(v.get("girdiler"), dict) or not isinstance(v.get("kurallar"), list) or not v["kurallar"]:
            return None
        return {"tanim": " ".join(str(v.get("tanim", "")).split())[:300], "girdiler": v["girdiler"],
                "kurallar": v["kurallar"]}

    def giydir(self, soru: str, anlamlar: Sequence[str], dil: str = "tr") -> str | None:
        """Çekirdeğin çıkardığı anlamları akıcı cümlelere döker; bir şey ekler ya da atlarsa None."""
        cumleler = "\n".join(f"- {a}." for a in anlamlar)
        en = dil == "en"
        istek = f"Question: {soru}\nSentences:\n{cumleler}\nAnswer:" if en else f"Soru: {soru}\nCümleler:\n{cumleler}\nCevap:"
        for sicaklik in (0.0, 0.5):
            yazi = self.istemci.sohbet([{"role": "system", "content": GIYDIRME_ISTEMI_EN if en else GIYDIRME_ISTEMI},
                                        {"role": "user", "content": istek}],
                                       sicaklik=sicaklik, en_cok=60 + 40 * len(anlamlar)).strip()
            if giydirme_uygun(yazi, anlamlar, soru):
                return yazi
        return None

    def sohbet(self, metin: str, gecmis: list[dict[str, Any]], dil: str = "tr") -> str:
        izinli = set(_SAYI.findall(metin)) | {
            s for m in gecmis for s in _SAYI.findall(str(m.get("metin", "")))
        }
        sistem = kisilik()
        for deneme in range(2):
            ek = (
                ""
                if deneme == 0
                else "\nUYARI: önceki cevabın kullanıcının söylemediği bir sayı, bilgi, kaynak ya da bir "
                "şeyi yapabildiğine dair bir iddia içeriyordu. Bilgi verme, kaynak gösterme, yeteneğin "
                "hakkında konuşma."
            )
            mesajlar = [
                {"role": "system", "content": sistem + ek},
                *_gecmis(gecmis),
                {"role": "user", "content": metin},
            ]
            cevap = self.istemci.sohbet(mesajlar, sicaklik=0.6, en_cok=220)
            if cevap and not (set(_SAYI.findall(cevap)) - izinli) and not _IDDIA.search(cevap):
                return cevap
        return (
            "I don't know that yet, so I'd rather not guess. I can calculate, explain how I got a result, "
            "or look things up in your documents."
            if dil == "en"
            else "Bunu henüz bilmiyorum, uydurmak da istemem. Hesap yapabilir, sonucu nasıl bulduğumu "
            "gösterebilir ya da belgelerinde arama yapabilirim."
        )

    def cevapla(
        self,
        metin: str,
        gecmis: list[dict[str, Any]],
        cekirdek: Callable[[str], Any],
        anlamadi_mi: Callable[[Any], bool],
        dil: str = "tr",
    ) -> dict[str, Any]:
        """Çeviri tutarsa {"tur": "arboris", "istek", "yanit"}; yoksa {"tur": "sohbet", "metin"}."""
        istek = self.cevir(metin, gecmis)
        if istek:
            y = cekirdek(istek)
            if not anlamadi_mi(y):
                return {"tur": "arboris", "istek": istek, "yanit": y}
        return {"tur": "sohbet", "metin": self.sohbet(metin, gecmis, dil)}


def anlamadi_mi(y: Any) -> bool:
    """Çekirdeğin cevabı aslında "anlamadım" mı (açıkça ya da kılık değiştirmiş)?"""
    from dal.dil.anlama import Anlamadim, Duzeltme, KodIste
    from dal.dil.ingilizce import ANLAMADIM

    n, m = getattr(y, "niyet", None), str(getattr(y, "metin", ""))
    # Anlamadim niyeti çekirdekte "düz yanıt" için de kullanılır (anladıklarım listesi, formül cevabı…):
    # yalnızca gerçekten "anlamadım" diyen cevaplar sayılır.
    gercek = isinstance(n, Anlamadim) and (m.startswith("Bunu anlayamadım") or m.startswith(ANLAMADIM[:40]))
    return (
        gercek
        or (isinstance(n, Duzeltme) and m.startswith("Neyin yanlış"))
        or (isinstance(n, KodIste) and "henüz bilmiyorum" in m)
    )


def duzeltme_mi(y: Any, metin: str) -> bool:
    """Kullanıcı bir önceki cevabın yanlış olduğunu mu söylüyor?"""
    from dal.dil.anlama import Duzeltme

    m = metin.casefold().strip()
    return isinstance(getattr(y, "niyet", None), Duzeltme) or m.startswith(
        ("yanlış", "yanlis", "hayır", "hayir", "öyle demedim", "onu demedim", "wrong", "no,", "that's not")
    )


def sohbet_mi(y: Any) -> bool:
    """Çekirdeğin hazır kalıpla geçiştirdiği gündelik konuşma (selam, veda): tampon daha doğal karşılar."""
    from dal.dil.anlama import Selam, Veda

    return isinstance(getattr(y, "niyet", None), Selam | Veda)
