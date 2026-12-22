"""“Daha detaylı açıkla”: yeteneklerin ayrıntısı, bölüm bölüm.

Aynı ayrıntı iki kez istenirse aynı metin yeniden yapıştırılmaz: önce bölümler listelenir, sonra
seçilen bölüm daha derin anlatılır. Konu cümlenin içinde de söylenebilir: “ne yapabildiğini açıkla”,
“python kısmını detaylı anlat”.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.metin
    Kullananlar: dil.sohbet
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from dal.dil.metin import fold, tr_lower


@dataclass(frozen=True)
class Bolum:
    anahtar: str
    ad: str
    kokler: tuple[str, ...]  # katlanmış (ı→i, ş→s…) sözcük başları
    ozet: str  # genel ayrıntıdaki paragraf
    derin: str  # yalnızca bu bölüm istenince


BOLUMLER: tuple[Bolum, ...] = (
    Bolum(
        "hesap",
        "Hesap",
        ("hesap", "hesab", "islem", "dort islem", "matematik"),
        "**Hesap.** Sayıları ve işlemi Türkçe eklerden anlarım: “47'yi 36 ile çarpsana bi” de olur. Hesabı "
        "doğrulayıcıyla yapar, sonucu hafızama bir dal olarak yazarım; bir dahakine hesaplamadan hatırlarım. "
        "Sıralı adımları da yaparım: “47'yi 36 ile çarpıp 12 ekle”. Sınırım: “3 elma ile 5 armut” gibi problem "
        "metinlerinde tahmin etmem.",
        "**Hesap, içeriden.** Cümleyi önce kurallarla okurum; anlayamazsam sözcüklerin eklerine bakarım: "
        "“47'yi” -i hâli olduğu için işlemin nesnesi, “36 ile” araç, “çarp” fiil. Rolü olmayan sözcükleri "
        "(“bi”, “hadi”) atar ve bunu cevabın başında söylerim. Sonra işlemi doğrulayıcıda yaparım; doğrulanan "
        "sonuç hafızaya bir “olgu” dalı olarak yazılır. Aynı soru yeniden gelirse önce hafızaya bakarım; bulursam "
        "“hatırladım” derim, bulamazsam yeniden hesaplarım. “bunu 3 ile çarp”, “ilk sonucu 2 ile çarp” gibi "
        "önceki sonuçlara da dayanabilirim.\n\n**Çok adımlı hesap.** “47'yi 36 ile çarpıp 12 ekle, sonra 4'e "
        "böl” gibi bir cümleyi “sonra”, “ardından”, virgül ve “-ıp” eklerinden adımlara bölerim; Türkçede sıra "
        "soldan sağa açıktır. Her adımı ayrı anlar ve doğrularım. Bir adımı anlayamazsam o ana kadar yaptıklarımı "
        "ve takıldığım adımı söylerim, gerisini tahmin etmem. “karesini al”, “yarısı kaç”, “3 katını al” önceki "
        "sonuca uygulanır.\n\nNerede dururum: “3 ile 4'ün toplamını 5 ile çarp” gibi iç içe ifadeler, “yüzde”, "
        "olumsuz cümleler ve problem metinleri. Bunlarda tahmin etmem; neyi anlamadığımı söylerim.\n\n"
        "Dene: “47'yi 36 ile çarpıp 12 ekle”, “5'i 3 ile çarp, karesini al, sonra 10 çıkar”.",
    ),
    Bolum(
        "aciklama",
        "Cevabımı açıklamak",
        ("aciklama", "aciklaman", "nasil buldu", "emin misin", "guven"),
        "**Cevabımı açıklamak.** “nasıl buldun?” dersen adım adım anlatırım; “emin misin?” dersen kaç kez "
        "doğrulandığını, “nereden biliyorsun?” dersen bilginin nereden geldiğini söylerim.",
        "**Açıklama, içeriden.** Her cevabın arkasında bir plan durur: hangi bilgiyi kullandım, hesapladım mı "
        "hatırladım mı, kaç kez doğrulandı. “nasıl buldun” bu planı adım adım yazar; “emin misin” dalın "
        "kanıtlarını sayar (kaç kez doğrulandı, hiç yanlış çıktı mı); “nereden biliyorsun” dalın kaynağını "
        "gösterir: ben mi hesapladım, sen mi öğrettin, bir kitaptan mı geldi. Uydurma gerekçe yazmam; plan "
        "neyse onu söylerim.\n\nDene: “12 çarpı 7”, ardından “nasıl buldun”, sonra “emin misin”.",
    ),
    Bolum(
        "duzeltme",
        "Düzeltilmek",
        ("duzelt", "yanlis", "hata"),
        "**Düzeltilmek.** “yanlış, 56 olmalı” dersen yeniden hesaplarım. Haklıysan hatanın kaynağını bulup "
        "onarırım; haksızsan bunu kanıtıyla söylerim.",
        "**Düzeltme, içeriden.** “yanlış” dediğinde sana hemen inanmam, kendime de körü körüne güvenmem: "
        "doğrulayıcıyla yeniden hesaplarım. Sen haklıysan yanlış dalı bulur, şüpheli işaretler ve o dala "
        "dayanan başka cevapları da gözden geçiririm. Ben haklıysam hesabı adım adım gösteririm. Böylece ne "
        "senin yanlışın hafızama girer, ne de benim yanlışım kalır.\n\nDene: “7 çarpı 8”, ardından “yanlış, "
        "54 olmalı”.",
    ),
    Bolum(
        "ogrenme",
        "Öğrenmek",
        ("ogren", "ogret", "kendi islem"),
        "**Öğrenmek.** Kendi işlemini öğretebilirsin: “3 # 4 = 15”. Beş örnekten sonra kuralı bulmaya çalışır, "
        "sana bir sınama sorusu sorarım.",
        "**Öğrenme, içeriden.** Örneklerini ezberlemem; hepsini birden açıklayan bir kural ararım "
        "(“a × b + a” gibi). Beş örnekten sonra bulduğum kuralı “tahmin” olarak söyler, sana daha önce "
        "vermediğin sayılarla bir sınama sorusu sorarım. Üç farklı onaydan sonra kural doğrulanmış sayılır ve "
        "“tahmin” demeden kullanılır. Bir örnek kurala uymazsa kuralı bırakır, yeniden ararım.\n\nDene: "
        "“3 # 4 = 15”, “2 # 5 = 12”, “6 # 1 = 12” … ve beşinci örnekten sonra ne dediğime bak.",
    ),
    Bolum(
        "bilgi",
        "Bilgi soruları",
        ("bilgi", "vikipedi", "wikipedi"),
        "**Bilgi soruları.** “fotosentez nedir” gibi soruları ezberimden değil, bu bilgisayardaki Vikipedi "
        "dizininden, alıntı ve kaynakla cevaplarım.",
        "**Bilgi, içeriden.** Sorudaki konuyu bulur, bu bilgisayardaki Vikipedi dizininde ararım. Cevap, "
        "maddeden olduğu gibi alınmış bir cümledir; kendi sözlerimle değiştirmem, çünkü değiştirirsem kanıt "
        "olmaktan çıkar. Maddenin adı cevabın altında durur. Dizin kurulu değilse bunu açıkça söylerim; "
        "bilmediğim bir ayrıntıyı uydurmam. Yerelde olmayan bir konuya İnternetli sohbet penceresinde, "
        "yalnızca sen açarsan bakabilirim.\n\nDene: “fotosentez nedir”, “Ankara nerede”.",
    ),
    Bolum(
        "belge",
        "Belgelerden öğrenmek",
        ("belge", "pdf", "kitap", "formul"),
        "**Belgelerden öğrenmek.** Dallar kısmına bir kitap ya da PDF bırakırsan formülleri çıkarır, her birini "
        "kitabın kendi çözümlü örneğiyle sınarım.",
        "**Belgeler, içeriden.** Bıraktığın belgede formülleri ve çözümlü örnekleri ararım. Bir formülü "
        "kullanmadan önce kitabın kendi örneğini o formülle yeniden çözerim; sonuç ve birimler tutmazsa formülü "
        "kullanmam. Tutan formüller hafızaya kaynağıyla (kitap, sayfa) yazılır; “nereden biliyorsun” dersen "
        "o sayfayı gösteririm.\n\nDene: bir fizik PDF'i bırak, sonra “frekansı 5 × 10^14 Hz olan fotonun "
        "enerjisi kaç”.",
    ),
    Bolum(
        "python",
        "Python",
        ("python", "kod", "program", "fonksiyon"),
        "**Python.** Girdi → çıktı örneklerinden fonksiyon kurar, gerçek Python'da çalıştırarak sınarım. Örnek "
        "vermeden de olur: “listedeki çift sayıların toplamını bulan program yaz”. Anlamını bilmediğim bir sözcük "
        "varsa program uydurmam, o sözcüğü söylerim.",
        "**Python, içeriden.** “3 -> 9, 5 -> 25” gibi örnekler verirsen, onları açıklayan küçük programları "
        "dener, her birini ayrı ve korumalı bir Python sürecinde çalıştırırım; bütün örnekleri tutan ilk "
        "program cevaptır. “split ne yapar” dersen ezberden anlatmam: kendi denemelerimi çalıştırıp çıktısını "
        "gösteririm. Kodu ``` içinde verip “açıkla” dersen satır satır anlatırım. Bir programı adıyla ve "
        "örnekleriyle öğretirsen (“hesap makinesi şu demek: …”) onu kurar, doğrular, adıyla hatırlarım; sonra "
        "“bana hesap makinesi yap” ya da öğrettiğin kavramları birleştiren bir cümle yeterli. Örneksiz cümleden de program "
        "kurarım ama yalnızca her sözcüğünü biliyorsam; kendi denemelerimi gösterip doğru mu diye sorarım.\n\nDene: "
        "“python'da şunu yaz: 3 -> 9, 5 -> 25”, “split ne yapar”.",
    ),
    Bolum(
        "internet",
        "İnternetli sohbet",
        ("internet", "cevrimici"),
        "**İnternetli sohbet.** Ayrı bir pencerede, yalnızca sen açarsan internete çıkarım. Ana pencerede hiçbir "
        "zaman çıkmam.",
        "**İnternet, içeriden.** Yalnızca İnternetli sohbet penceresinde ve yalnızca izinli sitelere (Python "
        "belgeleri, Vikipedi) ya da senin verdiğin adreslere bağlanırım. Python belgelerindeki örnekleri "
        "kopyalamam: kendi korumalı ortamımda çalıştırır, tutanları öğrenirim. Vikipedi'den aldığımı alıntı "
        "olarak gösteririm, öğrenmiş saymam. Hangi adrese bağlandığım pencerenin üstünde görünür.\n\nDene: "
        "İnternetli sohbet'i aç, “python'da enumerate ne yapar” yaz.",
    ),
    Bolum(
        "hafiza",
        "Konuşma hafızası",
        ("hafiza", "hatirla", "konusma"),
        "**Konuşma hafızası.** Konuşmanın tamamını tutar, gerektiğinde içinde ararım; kendin hakkında "
        "söylediklerini de hatırlarım. Hepsi bu bilgisayarda durur.",
        "**Hafıza, içeriden.** Konuşmanın her mesajı sırasıyla saklanır; konuşma uzadıkça baştakiler "
        "kaybolmaz, çünkü bir pencereye sığdırmaya çalışmam, gerektiğinde ararım. Bulduğumu alıntıyla "
        "veririm; bir konu birkaç yerde geçiyorsa tahmin etmez, adayları gösteririm. Her hesabın sonucu hangi "
        "mesajda bulunduğuyla birlikte saklanır. Adın, yaşın gibi söylediklerin ayrı tutulur; Ayarlar'dan "
        "görebilir, silebilir ya da hatırlamayı kapatabilirsin.\n\nDene: “ilk sorduğum neydi”, “hangi "
        "sonuçları bulduk”, “benim hakkımda ne biliyorsun”.",
    ),
    Bolum(
        "dallar",
        "Dallar",
        ("dallar", "dallari", "dal ", "dalin", "dallarin"),
        "**Dallar.** Bildiğim her şey bir daldır: bilginin kendisi, nerede geçerli olduğu, kaç kez doğrulandığı "
        "ve nereden geldiği. Dallar ekranında hepsini görebilir, yanlış olanı silebilirsin.",
        "**Dallar, içeriden.** Bir dal bilginin kendisi (ör. 7 × 8 = 56 ya da örneklerinden öğrendiğim bir "
        "program), sınırları (hangi sayılar için geçerli), kanıtı (kaç kez doğrulandı, hiç yanlış çıktı mı), "
        "durumu ve kaynağıdır (ben mi hesapladım, sen mi öğrettin, bir belgeden mi geldi). Yeni bir dal **aday** "
        "doğar; doğrulandıkça **etkin**, sonra **kararlı** olur. Yanlış çıkan dal **şüpheli** işaretlenir; ona "
        "dayanan başka dallar da şüpheli olur. Tekrar tekrar yanlış çıkan dal **yasaklanır**, artık kullanılmaz. "
        "Hiçbir şey sessizce silinmez: değiştirilen bir dal **arşive** kalkar. Unutmadan öğrenirim çünkü yeni "
        "bilgi eskisinin üstüne yazılmaz, yeni bir dal olur.\n\nDallar ekranında ağacın tamamı görünür: hangi "
        "dalın neye dayandığı, kaç kez doğrulandığı, nereden geldiği. Yanlış bir dalı oradan silebilirsin.",
    ),
)

#: "X yapabiliyor musun", "X çözebilir misin": bir yetenek sorusu (tampona gitmeden kendi kaydımla cevaplanır)
_YAPABILIR_MI = re.compile(
    r"^(?P<x>.+?)\s+(?:yap|coz|hesapla|yaz|anla|al|bul|ciz|turet|olustur)\w*\s*(?:mi|mu)\w*\s*\??\s*$")
#: yetenek sorusunda konuyu belirtmeyen, genel sözcükler ("yüzde hesaplama" → asıl konu "yüzde")
_GENEL = {"hesap", "hesaplama", "hesaplamasi", "islem", "islemi", "islemler", "yapma", "program", "programi", "kod",
          "kodu", "bir", "sey", "seyler", "bunu", "sunu", "biraz"}
#: Arboris'in kendisini (sistemini) soran cümleler: "senin sisteminden bahsediyorum", "arboris nasıl çalışıyor"
_SISTEM = re.compile(r"\b(senin|arboris\w*|aroboris\w*)\b.*\b(sistem\w*|yapi\w*|nasil calis\w*|icinde\w*)\b"
                     r"|\bsistem\w*\s+(?:den|dan)?\s*bahsed\w*")
#: "X nasıl çalışıyor", "X ne demek": konusu bir bölümse ayrıntı fiili sayılır
_NASIL = re.compile(r"\b(nasil\s+calis\w*|ne\s+ise\s+yar\w*)\b")


def yetenek_sorusu(metin: str) -> str | None:
    """"X yapabiliyor musun" sorusuna kendi kaydımdan cevap: X bildiğim bir bölümse evet ve nerede durduğum;
    değilse dürüstçe hayır (tampon bu soruya "evet, çözebilirim" diye uydurmuştu)."""
    if "```" in metin or re.search(r"\d", metin):
        return None
    m = _YAPABILIR_MI.match(_kat(metin))
    if m is None:
        return None
    x = m.group("x").strip()
    asil = tr_lower(metin).strip()[m.start("x"):m.end("x")].strip()  # katlama harf sayısını korur: aynı aralık
    if not x or x in ("ne", "neler", "bunu", "sunu", "bu", "su"):
        return None
    # konuyu taşıyan sözcükler: bölümlerin hiçbirinde geçmeyen özel bir sözcük varsa ("yüzde", "türev")
    # genel sözcükler ("hesaplama") yüzünden "evet" denmez
    ozel = [a for w, a in zip(re.findall(r"\w+", x), re.findall(r"\w+", asil), strict=False)
            if len(w) >= 3 and w not in _GENEL and bolum_bul(w) is None]
    b = bolum_bul(x)
    if b is not None and not ozel:
        return (f"Evet, bunun bir kısmını yapabiliyorum. {b.ozet}\n\nNasıl çalıştığını ve nerede durduğumu "
                f"görmek için “{b.ad.lower()} nasıl çalışıyor” diyebilirsin.")
    konu_adi = " ".join(ozel) or asil
    return (f"Hayır, “{konu_adi}” henüz yapabildiğim şeylerden değil; uydurmak istemem. Ne yapabildiğimi görmek "
            "için “ne yapabiliyorsun” diyebilirsin. Bir hesaplama ya da programsa bana örneklerle öğretebilirsin: "
            f"“{konu_adi} şu demek: girdi -> çıktı, girdi -> çıktı”. Sana soru soran, oyun gibi bir şeyse nasıl "
            "işlediğini kendi cümlelerinle anlat, programını kurmayı deneyeyim.")

_AYRINTI_FIILI = re.compile(
    r"\b(acikla\w*|anlat\w*|ac(ar|abilir|sana|iklar)\w*|detaylandir\w*|ayrinti\w*|detay\w*)\b"
)
_NITELEYICI = re.compile(r"\b(kism\w*|bolum\w*|yetenek\w*|ozellig\w*|nasil calis\w*)\b")
_YETENEK = re.compile(r"\b(ne(ler)?\s+yapabil\w*|yapabildik\w*|yetenek(ler)?(in|ini)\b|neler bil\w*)")
_KIMSIN = re.compile(r"\b(kimsin|kim oldugun\w*|kendini|kendinden)\b")


def _kat(metin: str) -> str:
    return fold(tr_lower(metin)).strip()


def bolum_bul(metin: str) -> Bolum | None:
    f = _kat(metin)
    for b in BOLUMLER:
        if any(re.search(r"\b" + re.escape(k), f) for k in b.kokler):
            return b
    return None


def konu(metin: str, baglam: str | None) -> str | None:
    """Cümlede konusu söylenmiş bir ayrıntı isteği varsa konusu: "yetenek", "kimsin" ya da bölüm anahtarı.

    ``baglam``: son verilen ayrıntı ("yetenek", "menu", bölüm anahtarı). Bölümler listelendikten sonra
    yalnızca bölümün adını yazmak ("python") da yeter.
    """
    if "```" in metin or re.search(r"\d", metin):
        return None  # kod ya da hesap: kendi yolları var
    f = _kat(metin)
    if _SISTEM.search(f):
        return "kimsin"  # "yok, senin sisteminden bahsediyorum": Arboris'in kendisi
    if _NASIL.search(f) and len(f.split()) <= 7:  # "dallar nasıl çalışıyor": konusu bölümse ayrıntısı
        b = bolum_bul(f)
        if b is not None:
            return b.anahtar
    fiil = _AYRINTI_FIILI.search(f) is not None
    if baglam in ("yetenek", "menu") or (baglam and baglam not in ("kimsin",)):
        b = bolum_bul(f)
        if b is not None and (fiil or len(f.split()) <= 3):
            return b.anahtar
    if not fiil:
        return None
    if _YETENEK.search(f):
        return "yetenek"
    if _KIMSIN.search(f):
        return "kimsin"
    if _NITELEYICI.search(f):
        b = bolum_bul(f)
        if b is not None:
            return b.anahtar
    return None


def yetenek_ayrinti() -> str:
    return "\n\n".join(
        [
            "Biraz daha açayım: her yeteneğim nasıl çalışıyor ve nerede duruyor.",
            *(b.ozet for b in BOLUMLER),
            "Birini daha derin anlatmamı istersen adını yazman yeter: “python kısmını aç”, “hafıza”.",
        ]
    )


def menu() -> str:
    adlar = ", ".join(f"**{b.ad}**" for b in BOLUMLER)
    return (
        "Genel ayrıntıyı az önce yazdım; aynısını tekrar etmeyeyim. Hangisini daha derin anlatayım? "
        f"{adlar}.\nAdını yazman yeter: “hesap”, “python kısmını aç”, “hafıza nasıl çalışıyor”."
    )


def bolum_ayrinti(anahtar: str) -> str:
    for b in BOLUMLER:
        if b.anahtar == anahtar:
            return b.derin
    raise KeyError(anahtar)


def bolum_sonu(anahtar: str) -> str:
    b = next(x for x in BOLUMLER if x.anahtar == anahtar)
    digerleri = ", ".join(x.ad.lower() for x in BOLUMLER if x.anahtar != anahtar)
    return (
        f"{b.ad} hakkında bildiklerimin hepsini az önce yazdım; aynısını tekrar etmeyeyim. En iyisi bir "
        f"örnekle denemek: yukarıdaki “Dene” satırından birini yaz, ne yaptığımı adım adım gösteririm. "
        f"İstersen başka bir bölümü açayım: {digerleri}."
    )
