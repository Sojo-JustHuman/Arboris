"""Örnekle öğretmek: bir programı adıyla öğretmek, sonra adıyla istemek ve genişletmek.

* **Öğretmek.** ``hesap makinesi şu demek: (3, +, 4) -> 7, (10, +, 5) -> 15, (9, -, 5) -> 4, …``
  Arboris programı örneklerden kurar, gerçek Python'da doğrular ve **adıyla** birikime yazar (kalıcı).
  Ad ezberlenir (bir sözcüğün neyi gösterdiği mantıkla çıkarılamaz; insan da gösterilerek öğrenir);
  program ise ezber değildir: aramayla bulunur, örneklerde görülmeyen girdilerde de çalışır.
* **İstemek.** ``bana hesap makinesi yap`` → öğrendiği programı yazar; ne zaman, kaç örnekle öğrendiğini söyler.
* **Genişletmek.** ``hesap makinesine üs alma ekle: (2, ^, 3) -> 8, (3, ^, 2) -> 9`` → eski örneklerle yeni
  örnekleri birlikte çözer; eski davranış bozulmazsa yeni program eskisinin yerine geçer (eskisi arşivlenir).
  Anladığının testi budur: kavramı yeni bir durumda kullanmak.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.birikim, dil.metin, internet.kavram, kod.acikla, kod.cozucu, kod.gorev,
        kod.istek, kod.kesif, kod.taslar
    Kullananlar: dil.sohbet, kod.__main__, kod.aktar, kod.cumle_cevap, kod.etkilesim_cevap
"""

from __future__ import annotations

import contextlib
import re
import time
from dataclasses import dataclass
from typing import Any

from dal.core.birikim import Birikim, Parca
from dal.dil.metin import fold, tr_lower
from dal.kod.cozucu import ALAN, Cozum, coz
from dal.kod.gorev import Gorev
from dal.kod.istek import _ornekleri_ayikla, _python, okunamayan_degerler, okunamayan_sorunu, ondalik_esitle

_OGRET = re.compile(r"^\s*(?P<ad>[^:]+?)\s*(?:şu\s+demek|şudur|şöyle\s+çalışır|böyle\s+çalışır|şöyle\s+olur|"
                    r"demek\s+ki|ne\s+demek\s*:|öğren)\s*[:：]\s*(?P<ornek>.+)$", re.I | re.S)
#: iki kavramın sonucunu birleştiren işlem sözcükleri ("en büyük ile en küçüğün toplamı"): Türkçenin kendisi
_ISLEM_SOZ = (("toplam", "topla", "toplamı"), ("fark", "cikar", "farkı"), ("carpim", "carp", "çarpımı"),
              ("bolum", "bol", "bölümü"))
_ISLEM_ISARETI = {"topla": "+", "cikar": "−", "carp": "×", "bol": "÷"}
_TUR_ADI = {"liste": "liste", "sayi": "sayı", "ondalik": "ondalıklı sayı", "metin": "metin", "mantik": "doğru/yanlış", "demet": "birkaç değer",
            "karisik": "duruma göre değişen türde sonuç"}
_YAP = re.compile(r"\b(yap|yaz|olustur|kur|hazirla|ver|goster|lazim|ister)\w*")
_EKLE = re.compile(r"\bekle\w*")
# birden çok adım isteyen cümlelerin bağlaçları (katlanmış yazım) ve ulaç ekleri ("sıralayıp", "toplayıp")
_ZINCIR_BAGLAC = frozenset({"sonra", "ardindan", "sonrasinda", "ve", "ile", "daha"})
_ULAC_EKLERI = ("ip", "up", "yip", "yup")
# adım sayılmayan sözcükler: nesne ("listeyi"), istek ("yap", "misin"), dolgu ("bi", "lutfen")
_DOLGU = frozenset({"bana", "bir", "bi", "su", "sunu", "bunu", "onu", "lutfen", "hadi", "yap", "yaz", "ver",
                    "goster", "olustur", "mi", "mu", "misin", "musun", "miyim", "python", "pythonda", "kod", "kodu",
                    "program", "programi", "fonksiyon", "fonksiyonu", "x", "icin", "de", "da", "sayilari", "sayilar",
                    "metni", "metin", "cumleyi", "cumle"})


def _dolgu_mu(w: str) -> bool:
    return w in _DOLGU or w.startswith("liste")


def _mastarsiz(k: str) -> str:
    """Öğretilen adın sözcüğünü mastar ekinden arındırır: "sıralamak" ile öğretilen kavram "listeyi sırala"da da
    tanınsın ("siralamak" → "sirala", "cevirmek" → "cevir")."""
    for ek in ("mak", "mek"):
        if k.endswith(ek) and len(k) - len(ek) >= 3:
            return k[: -len(ek)]
    return k


def ad_kimligi(ad: str) -> str:
    """Programın Python'daki adı: "hesap makinesi" → ``hesap_makinesi``."""
    s = re.sub(r"[^a-z0-9]+", "_", fold(tr_lower(ad))).strip("_")
    return s if s and not s[0].isdigit() else f"p_{s}"


def ornekleri_oku(metin: str) -> list[tuple[tuple[Any, ...], Any]]:
    """Okunabilen örnekler; okunamayan değer varsa (ör. "2.5") hiçbiri — yarım okunmuş örnekle öğrenilmez."""
    if okunamayan_degerler(metin):
        return []
    return _ornekleri_ayikla(metin)


def _parametre_adlari(ornekler: list[tuple[tuple[Any, ...], Any]]) -> tuple[str, ...]:
    n = len(ornekler[0][0])
    if n == 1:
        return ("x",)
    adlar = list("abcdefgh"[:n])
    metinler = [j for j in range(n) if all(isinstance(o[0][j], str) for o in ornekler)]
    if len(metinler) == 1:  # işlem işareti gibi tek metin girdisi: okunur bir ad
        adlar[metinler[0]] = "islem"
        kalan = iter("abcdefgh")
        adlar = [a if a == "islem" else next(kalan) for a in adlar]
    return tuple(adlar)


@dataclass
class OgretimCevabi:
    metin: str
    kod: str = ""
    cozum: Cozum | None = None
    govde: list[Any] | None = None  # çalıştırılabilir program (sınav ve doğrulama için)
    parametreler: tuple[str, ...] = ()
    program: str = ""  # cevap öğrenilmiş bir programı yazdıysa adı ("yanlış, … -> …" düzeltmesi buna gider)


class Ogretim:
    """Sohbette örnekle öğretme. Birikim verilirse (kalıcı depo) öğrendikleri yeniden açılınca da durur."""

    def __init__(self, birikim: Birikim, taslar: bool = True) -> None:
        self.birikim = birikim
        self._tas_eksik = taslar
        self._taslari_al()

    def _taslari_al(self, bekle: float = 0.0) -> None:
        """Python'un hazır yapıları (atlastan, Arboris'in kendi denemeleri): çözücünün yapı taşları. Atlas ilk
        açılışta arka planda kurulur; o sırada öğretilen program için kurulumun bitmesi kısa süre beklenir."""
        if not self._tas_eksik:
            return
        from dal.kod.acikla import hazirligi_bekle
        from dal.kod.taslar import taslari_ekle

        if bekle:
            hazirligi_bekle(bekle)
        with contextlib.suppress(Exception):  # atlas kurulamazsa taşsız da çalışır
            self._tas_eksik = taslari_ekle(self.birikim) == 0

    def programlar(self) -> list[Parca]:
        """Adıyla öğretilmiş programlar (kullanıcının öğrettikleri)."""
        return [p for p in self.birikim.alan_parcalari(ALAN).values()
                if p.aciklama and p.ornekler and p.kaynak != "atlas" and not p.aday]

    def bul(self, metin: str) -> Parca | None:
        """Metinde adı geçen, öğretilmiş program (en uzun ad önce: "bilimsel hesap makinesi" > "hesap makinesi")."""
        f = fold(tr_lower(metin))
        for p in sorted(self.programlar(), key=lambda p: -len(p.aciklama)):
            if fold(tr_lower(p.aciklama)) in f:
                return p
        return None

    def adlari_bul(self, metin: str) -> list[Parca]:
        """Cümlede geçen öğretilmiş adlar, geçiş sırasıyla. Ekli hâller de tanınır ("sıralayıp", "tersini"):
        adın her sözcüğü, cümledeki sözcüğün başında aranır. Aynı yerde birden çok ad uyarsa en uzunu."""
        return [p for p, _, _ in self._adlar_konumlu(metin)[1]]

    def _adlar_konumlu(self, metin: str) -> tuple[list[str], list[tuple[Parca, int, int]]]:
        """(cümlenin katlanmış sözcükleri, [(ad, ilk sözcüğü, son sözcüğünden sonrası)])."""
        sozler = re.findall(r"\w+", fold(tr_lower(metin)))
        # Türkçe kuralı: "kaç X" ile "X sayısı" aynı şeyi sorar ("kaç eleman var" = "eleman sayısı")
        i = 0
        while i < len(sozler) - 1:
            if sozler[i] == "kac":
                sozler[i:i + 2] = [sozler[i + 1], "sayisi"]
            i += 1
        adlar = [(p, [_mastarsiz(k) for k in re.findall(r"\w+", fold(tr_lower(p.aciklama)))])
                 for p in self.programlar()]
        adlar.sort(key=lambda a: -len(a[1]))
        bulunan: list[tuple[Parca, int, int]] = []
        i = 0
        while i < len(sozler):
            for p, kelimeler in adlar:
                n = len(kelimeler)
                if n and all(i + j < len(sozler) and sozler[i + j].startswith(k[: max(3, len(k) - 2)])
                             for j, k in enumerate(kelimeler)):
                    bulunan.append((p, i, i + n))
                    i += n
                    break
            else:
                i += 1
        return sozler, bulunan

    def birlestir(self, metin: str) -> OgretimCevabi | None:
        """Örneksiz cümle: içinde öğretilmiş birden çok ad geçiyorsa onları cümlenin yapısına göre bağlar.

        * **Sıralı**: "sırala sonra ters çevir", "toplamın karesi": Türkçede geçiş sırası çoğunlukla işlem
          sırasıdır; her kavram bir öncekinin sonucuna uygulanır.
        * **Yan yana**: "en büyük ile en küçüğün toplamı": iki kavram aynı girdiye ayrı ayrı uygulanır, sonuçları
          ardından gelen işlemle (toplam, fark, çarpım, bölüm) birleşir."""
        sozler, konumlar = self._adlar_konumlu(metin)
        if len(konumlar) < 2:
            return None
        adlar = [p for p, _, _ in konumlar]
        if any(len(p.girdi_turleri) != 1 for p in adlar):
            return OgretimCevabi("Cümlende bildiğim kavramlar var ("
                                 + ", ".join(f"“{p.aciklama}”" for p in adlar)
                                 + ") ama bazıları birden çok girdi istiyor; onları birbirine bağlamayı henüz bilmiyorum.")
        # birimler: ("tek", p) ya da ("yan", işlem, sözcük, p, q)
        birimler: list[tuple[Any, ...]] = []
        i = 0
        while i < len(konumlar):
            p, _, son = konumlar[i]
            if i + 1 < len(konumlar):
                q, bas2, son2 = konumlar[i + 1]
                ara = sozler[son:bas2]
                islem = next(((k, s) for w in sozler[son2:son2 + 2] for onek, k, s in _ISLEM_SOZ
                              if w.startswith(onek)), None)
                if ara and all(w in ("ile", "ve") for w in ara) and islem is not None:
                    birimler.append(("yan", islem[0], islem[1], p, q))
                    i += 2
                    continue
            birimler.append(("tek", p))
            i += 1
        if any(b[0] == "yan" for b in birimler[1:]):
            return OgretimCevabi("Cümlende iki kavramı yan yana birleştiren bir işlem, zincirin ortasında geçiyor; "
                                 "bunu henüz kuramıyorum. Daha kısa iki cümleye bölebilir misin?")
        dil, anlam = _python()
        eid = {k: e for e, k in anlam.items()}
        girdi_turu = adlar[0].girdi_turleri[0]
        ifade: Any = ("ad", "x")
        tur = girdi_turu
        parcalar_sirasi: list[str] = []
        for b in birimler:
            if b[0] == "tek":
                p = b[1]
                if p.girdi_turleri[0] != tur:
                    return self._uyusmaz(parcalar_sirasi, p, tur)
                ifade, tur = ("parca", p.ad, ifade), p.donus
                parcalar_sirasi.append(f"“{p.aciklama}”")
            else:
                _, islem, sozcuk, p, q = b
                for r in (p, q):
                    if r.girdi_turleri[0] != tur:
                        return self._uyusmaz(parcalar_sirasi, r, tur)
                    if r.donus not in ("sayi", "ondalik"):
                        return OgretimCevabi(
                            f"“{r.aciklama}” bir {_TUR_ADI.get(r.donus, r.donus)} veriyor; {sozcuk} için iki sayı "
                            f"gerekir. “{r.aciklama}” kavramını sayı veren biçimiyle yeniden öğretmen gerekebilir "
                            f"(ör. “{r.aciklama} şu demek: [3, 9, 2] -> …”).")
                ifade = (eid[islem], ("parca", p.ad, ifade), ("parca", q.ad, ifade))
                tur = "ondalik" if islem == "bol" or "ondalik" in (p.donus, q.donus) else "sayi"
                parcalar_sirasi.append(f"(“{p.aciklama}” {_ISLEM_ISARETI[islem]} “{q.aciklama}”)")
        govde = [[eid["dondur"], ifade]]
        parcalar = self.birikim.alan_parcalari(ALAN)
        ad = ad_kimligi(" ".join(p.aciklama for p in adlar)
                        + "".join(f" {b[2]}" for b in birimler if b[0] == "yan"))[:60]
        kod = dil.yaz(govde, ("x",), parcalar=parcalar)
        kod = re.sub(r"^def f\(", f"def {ad}(", kod, flags=re.M)
        from dal.kod.kesif import yorumla

        ilk = adlar[0]
        deneme = []
        for x, _ in ilk.ornekler[:3]:
            _, d, h = yorumla(govde, anlam, {"x": x[0]}, parcalar)
            deneme.append(f"`{x[0]!r}` → {'hata' if h else d}")
        zincir = " → ".join(parcalar_sirasi)
        return OgretimCevabi(
            f"Örnek vermedin; cümlende öğrettiğin kavramları tanıdım ve cümlenin yapısına göre bağladım: {zincir}.\n"
            f"```python\n{kod}```\n"
            f"Her kavramı ayrı ayrı doğrulamıştım; birleşimini doğrulayacak örneğim yok. “{ilk.aciklama}” "
            "örneklerinde şunu veriyor: " + "; ".join(deneme) + ".\n\nYanlış bağladıysam doğru sonucu bir örnekle "
            "söyle, ona göre düzelteyim.", kod, govde=govde, parametreler=("x",))

    def _eksik_adim(self, metin: str) -> OgretimCevabi | None:
        """Cümle birden çok adım istiyor ("… sonra …", "… ile …", "sıralayıp …") ama yalnızca bir kavramı
        biliyorsam: bildiğim kavramın programını tam cevapmış gibi vermek yerine bilmediğim kısmı söylerim."""
        sozler, konumlar = self._adlar_konumlu(metin)
        if len(konumlar) != 1:
            return None
        p, bas, son = konumlar[0]
        kalan = sozler[:bas] + sozler[son:]
        baglac = any(w in _ZINCIR_BAGLAC for w in kalan) or (
            son > bas and sozler[son - 1].endswith(_ULAC_EKLERI) and son < len(sozler))
        icerik = [i for i, w in enumerate(sozler) if not bas <= i < son and w not in _ZINCIR_BAGLAC
                  and not _dolgu_mu(w)]
        if not baglac or not icerik:
            return None
        asil = re.findall(r"\w+", tr_lower(metin))
        goster = asil if len(asil) == len(sozler) else sozler
        bilinmeyen = " ".join(goster[i] for i in icerik)
        return OgretimCevabi(
            f"Cümlende “{p.aciklama}” kavramını tanıdım ama geri kalanını (“{bilinmeyen}”) henüz bilmiyorum. "
            f"Yalnızca “{p.aciklama}” programını verirsem istediğinin bir kısmını yapmış olurum; bu yüzden vermiyorum.\n\n"
            "Bilmediğim kısmı bana iki örnekle gösterebilirsin, ör. “<ad> şu demek: [3, 1, 2] -> …, [5, 4] -> …”; "
            "sonra aynı cümleyi yeniden yaz.")

    @staticmethod
    def _uyusmaz(once: list[str], p: Parca, tur: str) -> OgretimCevabi:
        onceki = once[-1] if once else "girdi"
        return OgretimCevabi(
            f"Cümlende {onceki} ve “{p.aciklama}” geçiyor ama birbirine bağlanmıyorlar: {onceki} bir "
            f"{_TUR_ADI.get(tur, tur)} veriyor, “{p.aciklama}” ise bir "
            f"{_TUR_ADI.get(p.girdi_turleri[0], p.girdi_turleri[0])} istiyor. Sırayı ya da kavramları kontrol eder misin?")

    def oku(self, metin: str) -> tuple[str, str, int] | None:
        """``cevapla`` bu mesajı nasıl okurdu: ("ogretme" | "ogretilmis", programın adı, örnek sayısı). Öğrenmez,
        kaydetmez; öğretimle ilgisi yoksa None."""
        if "```" in metin:
            return None
        m, ornekler = _OGRET.match(tr_lower(metin)), ornekleri_oku(metin)
        if m and ornekler:
            return "ogretme", re.sub(r"^(bana\s+|sana\s+)", "", m.group("ad").strip(" '\"“”")), len(ornekler)
        if ornekler:
            p = self.bul(metin)
            return ("ogretme", p.aciklama, len(ornekler)) if p is not None and _EKLE.search(fold(tr_lower(metin))) else None
        c = self.cevapla(metin)  # örneksiz yol yalnızca okur
        if c is None or not c.kod:
            return None
        adlar = [p.aciklama for p in self.adlari_bul(metin)] or [c.program]
        return "ogretilmis", " + ".join(dict.fromkeys(a for a in adlar if a)), 0

    def cevapla(self, metin: str) -> OgretimCevabi | None:
        """Öğretme, isteme ya da genişletme isteğiyse cevabı; değilse None."""
        if "```" in metin:
            return None
        m = _OGRET.match(tr_lower(metin))
        ornekler = ornekleri_oku(metin)
        kotu = okunamayan_degerler(metin)
        if kotu:
            f0 = fold(tr_lower(metin))
            hedef = (m.group("ad").strip(" '\"“”") if m else
                     (p0.aciklama if _EKLE.search(f0) and (p0 := self.bul(metin)) is not None else ""))
            if hedef:
                ne = "öğrenmedim" if m else "genişletmedim"
                return OgretimCevabi(f"“{hedef}” için örneklerini okudum ama kullanamadım: {okunamayan_sorunu(kotu)}. "
                                     f"Bu yüzden {ne}; hiçbir şey kaydedilmedi.")
        if m and ornekler:
            ad = m.group("ad").strip(" '\"“”")
            ad = re.sub(r"^(bana\s+|sana\s+)", "", ad)
            return self.ogret(ad, ornekler)
        f = fold(tr_lower(metin))
        from dal.internet.kavram import kavram_istegi

        istenen = kavram_istegi(metin) if not ornekler else None
        if istenen is not None and self.bul(istenen) is None:
            return OgretimCevabi(
                f"“{istenen}” kavramını öğrenmek için iki yol var:\n\n"
                "- **İnternetli sohbette** aynı cümleyi yaz: Python belgesinin Türkçe çevirisinde ararım, bulduğumu "
                "kendi denemelerimle gösterip sana sorarım.\n"
                f"- **Burada** bana iki örnekle göster: “{istenen} şu demek: [3, 1, 2] -> …, [5, 4] -> …”")
        if not ornekler and not re.search(r"\d", f):  # sayılı cümleler hesaptır; kavram argümanı henüz yok
            b = self.birlestir(metin)
            if b is not None:
                return b
        p = self.bul(metin)
        if p is None:
            tek = self.adlari_bul(metin)  # ekli ya da "kaç X" biçiminde geçen ad
            p = tek[0] if len(tek) == 1 else None
        if p is None:
            return None
        if not ornekler and not re.search(r"\d", f):
            eksik = self._eksik_adim(metin)
            if eksik is not None:
                return eksik
        if not ornekler and not re.search(r"\d", f) and (_YAP.search(f) or len(f.split()) <= 6):
            return self.yaz(p)
        if ornekler and _EKLE.search(f):
            return self.genislet(p, ornekler)
        return None

    # ---- işler
    def _coz(self, ad: str, ornekler: list[tuple[tuple[Any, ...], Any]],
             parametreler: tuple[str, ...] | None = None) -> Cozum | str:
        if len({len(x) for x, _ in ornekler}) > 1:
            return "örneklerin girdi sayıları farklı (biri iki, biri üç girdili gibi); hepsi aynı biçimde olmalı"
        if len(ornekler) < 2:
            return "tek örnekten bir program çıkaramam; en az iki-üç örnek gerekir"
        self._taslari_al(bekle=30.0)
        dil, anlam = _python()
        g = Gorev(ad_kimligi(ad), ad, parametreler or _parametre_adlari(ornekler), tuple(ornekler))
        return coz(g, dil, anlam, birikim=self.birikim)

    def ogret(self, ad: str, ornekler: list[tuple[tuple[Any, ...], Any]]) -> OgretimCevabi:
        eski = self.birikim.bul(ALAN, ad_kimligi(ad))
        eski = None if eski is not None and eski.aday else eski
        c = self._coz(ad, ornekler)
        if isinstance(c, str):
            return OgretimCevabi(f"“{ad}” için örneklerini okudum ama kullanamadım: {c}.")
        if c.zayif is not None and c.dogrulandi:
            return OgretimCevabi(f"“{ad}” için örneklerine uyan bir program buldum ama **öğrendim demiyorum**; örnekler onu "
                                 f"seçmeye yetmiyor. Kaydetmedim.\n\n{self._adla(c.aciklama, c)}", self._adla(c.kod, c), c)
        if not c.saglam:
            return OgretimCevabi(f"“{ad}” programını henüz öğrenemedim; kaydetmedim.\n\n{c.aciklama}", cozum=c)
        p = self.birikim.bul(ALAN, ad_kimligi(ad))
        if p is None or p.govde != c.govde:  # "öğrendim" yalnızca gerçekten saklandıysa denir
            return OgretimCevabi(f"“{ad}” için bir program yazdım ama örneklerindeki değerlerin türü karışık olduğu için "
                                 f"saklayamadım; yeniden sorarsan hatırlamam.\n\n{self._adla(c.aciklama, c)}",
                                 self._adla(c.kod, c), c)
        bas = (f"“{ad}” programını yeniden öğrendim; eskisinin yerine bunu kullanacağım (eskisi arşivde)."
               if eski is not None else f"Öğrendim: “{ad}” artık bildiğim bir program.")
        return OgretimCevabi(f"{bas} İstediğinde “bana {ad} yap” demen yeter; yeni bir işlem eklemek için "
                             f"“{ad} programına … ekle: örnekler” diyebilirsin.\n\n{self._adla(c.aciklama, c)}",
                             self._adla(c.kod, c), c, program=ad)

    def bagla(self, kavram: str, tas: Parca, kaynak: str = "") -> OgretimCevabi:
        """Kullanıcının onayladığı bir yapı taşını kavram adıyla öğrenir ("en büyük" → ``max``)."""
        dil, anlam = _python()
        don = next(e for e, k in anlam.items() if k == "dondur")
        govde = [[don, ("parca", tas.ad, ("ad", "x"))]]
        ad = ad_kimligi(kavram)
        p = Parca(ALAN, ad, ("x",), govde, tas.girdi_turleri, tas.donus, kavram, kaynak or "onay",
                  ornekler=[[list(x), y] for x, y in tas.ornekler], tarih=time.time())
        self.birikim.degistir(p, bagimliliklar=[tas.ad])
        from dal.kod.taslar import tas_coz

        kod = self._adla(dil.yaz(govde, ("x",), parcalar=self.birikim.alan_parcalari(ALAN)), None, ad)
        return OgretimCevabi(
            f"Öğrendim: “{kavram}” Python'da `{tas_coz(tas.ad)[1]}` demek.\n```python\n{kod}```\nArtık cümlende "
            f"“{kavram}” geçince bunu kullanırım; başka kavramlarla da birleştirebilirim.", kod,
            govde=govde, parametreler=("x",), program=kavram)

    def genislet(self, p: Parca, yeni: list[tuple[tuple[Any, ...], Any]]) -> OgretimCevabi:
        eski = [(tuple(x), y) for x, y in p.ornekler]
        if yeni and eski and len(yeni[0][0]) != len(eski[0][0]):
            return OgretimCevabi(f"Yeni örneklerin girdi sayısı “{p.aciklama}” programınınkinden farklı "
                                 f"({len(eski[0][0])} girdi bekliyordum).")
        hepsi = ondalik_esitle(eski + [o for o in yeni if o not in eski])
        if len(hepsi) == len(eski):
            return OgretimCevabi(f"Bu örneklerin hepsi “{p.aciklama}” programında zaten vardı; program değişmedi.")
        c = self._coz(p.aciklama, hepsi, p.parametreler)
        if isinstance(c, str):
            return OgretimCevabi(f"Yeni örnekleri okudum ama kullanamadım: {c}.")
        if not c.saglam:
            return OgretimCevabi(f"“{p.aciklama}” programını genişletemedim; eskisi olduğu gibi duruyor.\n\n"
                                 f"{c.aciklama}", cozum=c)
        return OgretimCevabi(f"Genişlettim: “{p.aciklama}” artık {len(hepsi)} örneğin hepsini tutturuyor; eski "
                             f"{len(eski)} örneğin hiçbiri bozulmadı. Eski programı arşive kaldırdım.\n\n"
                             f"{self._adla(c.aciklama, c)}",
                             self._adla(c.kod, c), c, program=p.aciklama)

    def duzelt(self, p: Parca, yeni: list[tuple[tuple[Any, ...], Any]]) -> OgretimCevabi:
        """"Yanlış, … -> …": kullanıcı az önce yazdığım programın bir girdide başka sonuç vermesi gerektiğini söylüyor.
        Önce programın o girdide gerçekte ne verdiğine bakar (zaten doğruysa söyler); sonra aynı girdili eski
        örneği yenisiyle değiştirip programı yeniden kurar. Bulamazsa eskisi olduğu gibi kalır."""
        import json

        from dal.kod.cozucu import ayni_json
        from dal.kod.kesif import yorumla

        eski = [(tuple(x), y) for x, y in p.ornekler]
        if eski and any(len(x) != len(eski[0][0]) for x, _ in yeni):
            return OgretimCevabi(f"Düzeltmendeki girdi sayısı “{p.aciklama}” programınınkinden farklı "
                                 f"({len(eski[0][0])} girdi bekliyordum).", program=p.aciklama)
        _, anlam = _python()
        parcalar = self.birikim.alan_parcalari(ALAN)

        def goster(x: tuple[Any, ...]) -> str:
            return repr(x[0]) if len(x) == 1 else repr(tuple(x))

        verdigi = []
        for x, y in yeni:
            _, d, h = yorumla(p.govde, anlam, dict(zip(p.parametreler, x, strict=True)), parcalar)
            if not h and d is not None and ayni_json(d, json.dumps(y, ensure_ascii=False)):
                continue
            verdigi.append(f"`{goster(x)}` için {'hata veriyordu' if h else json.loads(d) if d else '?'}"
                           f" (sen {y!r} dedin)")
        if not verdigi:
            return OgretimCevabi(f"“{p.aciklama}” programım bu girdilerde zaten senin dediğini veriyor; düzeltecek "
                                 "bir şey bulamadım. Başka bir girdide mi yanlış? Örnekle söyler misin?",
                                 program=p.aciklama)
        if p.kaynak in ("tarif", "cümle"):
            eski = []  # bu örnekler kullanıcının değil, yanlış çıkan programın kendi denemeleri: kanıt sayılmaz
        anahtar = {json.dumps(list(x)) for x, _ in yeni}
        cikan = [o for o in eski if json.dumps(list(o[0])) in anahtar]
        hepsi = ondalik_esitle([o for o in eski if json.dumps(list(o[0])) not in anahtar] + list(yeni))
        c = self._coz(p.aciklama, hepsi, p.parametreler)
        bas = f"Haklısın: programım {'; '.join(verdigi)}."
        if cikan:
            bas += " Eski örneğimi (" + ", ".join(f"{goster(x)} -> {y!r}" for x, y in cikan) + ") seninkiyle değiştirdim."
        if isinstance(c, str):
            return OgretimCevabi(f"{bas} Ama örneklerle program kuramadım: {c}. Eski program olduğu gibi duruyor.",
                                 program=p.aciklama)
        if not c.saglam:
            return OgretimCevabi(f"{bas} Ama düzeltmeye uyan bir program bulamadım; “{p.aciklama}” eskisi gibi "
                                 f"duruyor.\n\n{c.aciklama}", cozum=c, program=p.aciklama)
        return OgretimCevabi(f"{bas} Düzelttim: “{p.aciklama}” artık {len(hepsi)} örneğin hepsini tutturuyor. Eski "
                             f"programı arşive kaldırdım.\n\n{self._adla(c.aciklama, c)}",
                             self._adla(c.kod, c), c, program=p.aciklama)

    def yaz(self, p: Parca) -> OgretimCevabi:
        dil, _ = _python()
        kod = self._adla(dil.yaz(p.govde, p.parametreler, parcalar=self.birikim.alan_parcalari(ALAN)), None, p.ad)
        tarih = time.strftime("%d.%m.%Y", time.localtime(p.tarih)) if p.tarih else "daha önce"
        ornek = ", ".join(f"{tuple(x) if len(x) > 1 else x[0]!r} -> {y!r}" for x, y in p.ornekler[:6])
        nereden = (f"{tarih} tarihinde senin onayınla saklamıştım ("
                   + ("ne olduğunu tampon model tarif etmişti, " if p.kaynak == "tarif" else "cümlenden kurmuştum, ")
                   + "kanıtı senin onayın); örnekleri kendi denemelerim" if p.kaynak in ("tarif", "cümle")
                   else f"Python belgesinden bulup {tarih} tarihinde senin onayınla öğrenmiştim; örnekleri kendi "
                   "denemelerim" if p.kaynak in ("belge", "onay")
                   else f"{tarih} tarihinde bir fonksiyonu izleyerek öğrenmiştim; kanıtım kendi denemelerim"
                   if p.kaynak == "izleme"
                   else f"{tarih} tarihinde senin {len(p.ornekler)} örneğinle öğrenmiştim; gerçek Python'da "
                   "doğrulanmıştı")
        return OgretimCevabi(
            f"“{p.aciklama}” programını {nereden}.\n```python\n{kod}```\n{'Denemelerim' if p.kaynak in ('tarif', 'cümle', 'izleme') else 'Öğrendiğim örnekler'}: {ornek}"
            + (" …" if len(p.ornekler) > 6 else "")
            + f"\n\nYeni bir işlem eklemek için: “{p.aciklama} programına … ekle: örnekler”.", kod,
            govde=p.govde, parametreler=p.parametreler, program=p.aciklama)

    @staticmethod
    def _adla(kod: str, c: Cozum | None, ad: str = "") -> str:
        """Ana fonksiyonun adı ``f`` yerine programın adı olsun."""
        ad = ad or (c.gorev.ad if c is not None else "")
        return re.sub(r"^(```python\n)?def f\(", lambda m: f"{m.group(1) or ''}def {ad}(", kod, flags=re.M) if ad else kod
