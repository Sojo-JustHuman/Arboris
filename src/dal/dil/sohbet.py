"""Sohbet: anlaşılan niyeti Dal'ın dallarına, doğrulayıcısına ve kanıtına bağlar.

Her cevap Dal'dan gelir; dil katmanı yalnızca soruyu çözer ve cevabı Türkçe yazar. Bu yüzden
"nasıl buldun?", "emin misin?", "nereden biliyorsun?" sorularının cevabı uydurma değil, cevabı
veren dalın izinden, kanıtından ve kökeninden okunur.

Kullanıcının kendi tanımladığı işlemler (``#``, ``@``…) için doğrulayıcı kullanıcının kendisidir:
öğrettiği olgular ``kullanici`` kökenli dal olarak saklanır, sistem onlardan kural çıkarır ve
kuralı tahmin olarak sunar; kullanıcı onayladıkça güven artar, yanlış dediğinde kural yasaklanır.

Hafıza bir dosyadaysa (``hafiza=...``) öğrenilen her şey oturumlar arasında kalır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dal (kök), bilgi.cevap, bilgi.formul_cevap, bilgi.soru, core.birikim,
        core.branch, core.evidence, core.lifecycle, core.store, dil.aciklama, dil.anlam,
        dil.anlama, dil.ayrinti, dil.fiil, dil.hatira, dil.ingilizce, dil.istek_analizi,
        dil.konusma, dil.metin, dil.ozet, dil.roller, dil.sema, dil.zincir, interfaces, invent,
        kod.acikla, kod.cozucu, kod.cumle, kod.cumle_cevap, kod.etkilesim_cevap, kod.istek,
        kod.kesif, kod.ogretim, kullanici, learn.synthesis, math, math.expression,
        math.verifier, ozellikler, pipeline, pipeline.pipeline, tampon.katman
    Kullananlar: arayuz.sunucu, bilgi.__main__, dil.__main__, dil.a4_sinavi,
        dil.anlama_karsilastir, dil.anlayicilar, dil.ogret, onegitim.soz
"""

from __future__ import annotations

import json
import math
import re
import time
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Protocol

from dal.core.birikim import Parca
from dal.core.branch import Branch, BranchKind, Provenance
from dal.core.evidence import Evidence, Outcome
from dal.core.lifecycle import USABLE_STATES, State
from dal.core.store import BranchStore
from dal.dil.anlama import (
    USER_OP_SYMBOLS,
    Acikla,
    Anlamadim,
    BilgiSor,
    Durum,
    Duzeltme,
    Genelle,
    Guven,
    Hesap,
    Icat,
    Iddia,
    Kimsin,
    Kip,
    KodAcikla,
    KodIste,
    Koken,
    KuralAnlayici,
    Niyet,
    Onay,
    Selam,
    Tesekkur,
    Unut,
    Veda,
    Yetenek,
)
from dal.dil.metin import OP_TEXT, fmt_number, fmt_question, fold, tr_lower
from dal.interfaces import Answer, Method, Question
from dal.math import REGION, MathVerifier, seed_arithmetic
from dal.math.expression import ExpressionError
from dal.math.verifier import OPS
from dal.pipeline import Pipeline, PipelineConfig, TableRouter

OP_NAMES = {"+": "toplama", "-": "çıkarma", "*": "çarpma", "/": "bölme", "^": "üs alma"}
PROVENANCE_TEXT = {
    Provenance.TOHUM: "bana başlangıçta verilen temel bilgilerden",
    Provenance.HESAPLANDI: "daha önce doğrulayıcıyla hesaplayıp hafızama yazdığım bir sonuçtan",
    Provenance.BIRLESIM: "yakın olguları birleştirerek çıkardığım bir sonuçtan",
    Provenance.AKTARILDI: "başka bir alandan aktardığım bir yöntemden",
    Provenance.SOYUTLANDI: "olgulardan kendi çıkardığım bir kalıptan",
    Provenance.KESFEDILDI: "kendi icat ettiğim bir yöntemden",
    Provenance.PAKET: "yüklenmiş bir bilgi paketinden",
    Provenance.KULLANICI: "senin bana öğrettiğin bir bilgiden",
}
EN_COK_CEVAP_ICERIK = 12  # içerik kaydında tutulan ara adım sayısı (uzun ifadeler kaydı şişirmesin)
USER_TRUST = 3  # kullanıcı işlemi kuralı kaç onaydan sonra "tahmin" denmeden kullanılır


class Anlayici(Protocol):
    ad: str

    def anla(self, metin: str, durum: Durum) -> Niyet: ...


class SozYazici(Protocol):
    """Cevabı kalıptan değil kendi cümleleriyle yazan model; uygun cevap yoksa None (kalıba düşülür)."""

    ad: str
    son_neden: str

    def yaz(self, onceki: Sequence[tuple[str, str]], kullanici: str, icerik: dict[str, Any] | None,
            kalip: str) -> str | None: ...


@dataclass(slots=True)
class Yanit:
    """Bir cevap: yazı, anlaşılan niyet, (varsa) Dal'ın cevabı ve hangi anlayıcının anladığı."""

    metin: str
    niyet: Niyet
    cevaplar: list[Answer] = field(default_factory=list)
    anlayan: str = "kurallar"
    bitti: bool = False
    kalip: str = ""  # Dal'ın kalıp cevabı (söz modeli varsa onun girdisi)
    plan: Any = None  # açıklama planı (dal.dil.aciklama.Plan)
    uzun: str = ""  # kısaltılmadan önceki gövde (ör. çok uzun bir ifadenin tam yazımı); "tamamını göster" için
    yazan: str = "kalip"  # "model": cevabı söz modeli yazdı; "kalip": kalıp cevap gösterildi
    bilgi: dict[str, Any] | None = None  # bilgi sorusunun cevabı ve kanıtları (alıntı + madde)


@dataclass(slots=True)
class _Son:
    """Son hesap: açıklama, güven ve düzeltme bunun üzerinden yapılır."""

    soru: Hesap
    deger: Any
    cevaplar: list[Answer] = field(default_factory=list)
    tahmin: tuple[str, str] | None = None  # (kullanıcı işlemi kalıbının kimliği, formül)
    kaynak: str = ""  # kullanıcı işlemi cevabının kaynağı: "olgu", "kural", "tahmin"
    kaynak_dal: str = ""


#: bir önceki programa itiraz: "yanlış, …", "hayır …", "olmadı", "doğru değil"
_PROGRAM_ITIRAZ = re.compile(r"^\W*(?:yanlis|hayir|olmadi|olmamis|dogru degil|hatali|yanlislik var)\b")


class Dal:
    """Türkçe konuşan Dal. ``soyle(metin)`` → ``Yanit``."""

    def __init__(self, hafiza: str | Path | None = None, *, anlayicilar: Sequence[Anlayici] | None = None,
                 hesap: bool = True, kayit: str | Path | None = None, soz: SozYazici | None = None,
                 bilgi: Any = None, belgeler: Any = None, kullanici: Any = None, hatiralar: Any = None) -> None:
        """``kayit`` verilirse anlaşılamayan (ya da dil modeliyle anlaşılan) cümleler bu yerel dosyaya
        yazılır; sonra ``python -m dal.dil.etiketle`` ile etiketlenip veri setine eklenebilir.
        Varsayılan kapalıdır; dosya yalnızca kullanıcının bilgisayarında durur."""
        self.kayit = Path(kayit) if kayit is not None else None
        self.store = BranchStore(hafiza, yedekle=hafiza is not None)
        self.karantina_notu = (f"Hafıza dosyasında {self.store.karantina} yabancı satır vardı (başka bir programın "
                               f"yazdıkları); silmedim, {self.store.karantina_yolu} dosyasına ayırdım."
                               if self.store.karantina else "")
        self.onarim_notu = self.store.onarim  # hafıza dosyası bozulmuştu ve onarıldı: kullanıcıya söylenir
        self.verifier = MathVerifier()
        self.pipeline = Pipeline(self.store, self.verifier, TableRouter(dict.fromkeys(OPS, REGION)),
                                 cfg=PipelineConfig(cool_every=0, allow_compute=hesap))
        self.anlayicilar: list[Anlayici] = list(anlayicilar) if anlayicilar else [KuralAnlayici()]
        self.durum = Durum()
        self.son: _Son | None = None
        self.son_zincir: list[str] | None = None  # son cevap çok adımlıysa adımları ("nasıl buldun" için)
        self._zincir_ifade = ""
        self.son_ayrinti: str | None = None  # son verilen ayrıntı: aynısı tekrar istenirse yapıştırılmaz
        self._baglam: str | None = None
        self.son_niyet: Any = None  # son cevabın niyeti: "daha detaylı açıkla" neyi açacağını buradan bilir
        self.son_kod = ""  # son açıklanan kod (ayrıntılı açıklama için)
        # bir önceki cevapta yazılan program: "yanlış, [1, 2] -> 1.5" düzeltmesi ona gider (bir tur geçerli)
        self.son_program: dict[str, Any] | None = None
        self.bekleyen_fiil: Any = None  # anlamını sorduğum fiil (dal.dil.fiil.Istek)
        self.etkilesim: Any = None  # tarifi beklenen, yazılan ya da oynanan program (dal.kod.etkilesim_cevap.Durum)
        from dal.dil.konusma import KonusmaKaydi
        from dal.kullanici import KullaniciBilgisi

        self.konusma = KonusmaKaydi()  # konuşmanın tamamı (pencere yok; gerektiğinde içinde aranır)
        self.hatiralar = hatiralar  # bütün konuşmaların dizini (dal.dil.hatira.Hatiralar); yoksa None
        self.son_olay: dict[str, Any] | None = None  # son turun yapılandırılmış sonucu (hesap)
        self.kullanici = kullanici if kullanici is not None else KullaniciBilgisi(None)
        self.bekleyen: tuple[str, Any, Any] | None = None  # sorduğum kullanıcı işlemi sorusu
        self.son_anlama: dict[str, Any] = {}  # son cümlenin nasıl anlaşıldığı (öğretme modu kaydeder)
        self.son_icerik: dict[str, Any] = {}  # son cevabın dayandığı içerik (söz modelinin girdisi)
        self.soz = soz
        self.bilgi = bilgi  # bilgi soruları için Vikipedi dizini (dal.bilgi.dizin.Dizin); yoksa None
        self.belgeler = belgeler  # kullanıcının bıraktığı belgeler (dal.bilgi.belgeler.Belgeler); yoksa None
        # uzun istek: "anladıklarım" gösterildi, onay ya da düzeltme bekleniyor (dal.dil.istek_analizi)
        self.bekleyen_istek: Any = None
        self._istek_kaydi: dict[str, Any] = {}
        self._istek_icinde = False
        self.dil = "tr"  # son mesajın dili ("tr" | "en"); Arboris aynı dilde cevap verir
        self.anlama_klasoru = Path(hafiza).parent / "anlama" if hafiza is not None else None
        self.ozellik_bellegi: dict[str, dict[str, Any]] = {}  # özelliklerin bu konuşmadaki defterleri (dal.ozellikler)
        self.son_ozellik: Any = None  # son cevabı bir özellik verdiyse o ("nereden biliyorsun" için)
        self.gecmis: list[tuple[str, str]] = []  # (kullanıcı, gösterilen cevap); söz modelinin bağlamı
        self.yazan_sayac: dict[str, int] = {"model": 0, "kalip": 0}
        self.son_soz_nedeni = ""  # söz modeli cevabı neden yazamadı (kalıba düşüldüyse)
        self.uzunluk_tercihi: str | None = None  # "bundan sonra hep kısa yaz" (oturum boyunca)
        self.son_tam = ""  # son cevap kısaltıldıysa tam hâli ("tamamını göster")
        self.son_soz_kapali = False  # son cevapta söz modeli kullanılmadı (bilgi cevabı: alıntı)
        if not any(True for _ in self.store.of_kind(REGION, BranchKind.SINIR)):
            self._ilk_kurulum()
        self.durum.kullanici_islemleri = self._user_ops()
        self.store.kalici_kil()

    # ------------------------------------------------------------ kurulum
    def _ilk_kurulum(self) -> None:
        """Tohum dallar ve rakam tabloları (tek basamaklı olgular doğrulayıcıyla hesaplanır)."""
        seed_arithmetic(self.store)
        allow = self.pipeline.cfg.allow_compute
        self.pipeline.cfg = replace(self.pipeline.cfg, allow_compute=True)
        for a in range(-9, 10):
            for b in range(-9, 10):
                self.pipeline.solve(Question(REGION, "+", (a, b)))
        for op in "-*/":
            for a in range(10):
                for b in range(10):
                    self.pipeline.solve(Question(REGION, op, (a, b)))
        self.pipeline.cfg = replace(self.pipeline.cfg, allow_compute=allow)

    @property
    def hesap_acik(self) -> bool:
        return self.pipeline.cfg.allow_compute

    def _set_hesap(self, on: bool) -> None:
        self.pipeline.cfg = replace(self.pipeline.cfg, allow_compute=on)

    # ------------------------------------------------------------ giriş
    def soyle(self, metin: str) -> Yanit:
        """Bir mesaja cevap. Bu mesajdan öğrenilenler cevap verilmeden önce diske iner: "Öğrendim" denen şey, hemen
        ardından elektrik kesilse de durur."""
        try:
            return self._soyle(metin)
        finally:
            self.store.kalici_kil()

    def _soyle(self, metin: str) -> Yanit:
        """Anlamını sorduğum bir fiile cevap mı? Değilse olağan cevap; o da yoksa bilmediğim fiili sorarım."""
        fy = self._fiil_cevabi(metin)
        if fy is not None:
            return fy
        y = self._soyle_asil(metin)
        soru = (self._fiil_sor(metin) or self._adi_bilinen(metin)) if y.metin.startswith("Bunu anlayamadım") else None
        return soru or y

    def _adi_bilinen(self, metin: str) -> Yanit | None:
        """"bilgi yarışması yap": hiçbir şey anlamadım ama bir şey yapmam isteniyor. Adına bakmam, nasıl bir şey olduğunu
        sorarım; tarifi sonraki mesajda okunur."""
        from dal.dil.ingilizce import dil_tahmini
        from dal.kod.cumle_cevap import adi_bilinen
        from dal.kod.etkilesim_cevap import tarif_iste

        ad = adi_bilinen(self._sade(metin)) if dil_tahmini(metin, "tr") != "en" and self.etkilesim is None else None
        return self._etkilesim_yanit(metin, tarif_iste(ad)) if ad else None

    # ---- istek fiilleri: ekleri kural çözer, bilinmeyen kökün anlamı kullanıcıdan öğrenilir
    def _ogrenilen_fiiller(self) -> dict[str, str]:
        """Kullanıcının öğrettiği kökler. Dallar görünümünden silinen, sohbet açıkken de unutulur."""
        bir = self.ogretim.birikim
        duran = {b.id for b in bir.store.region(f"{bir.bolge}/fiil") if b.state in USABLE_STATES} if bir.store is not None else None
        return {p.ad: str(p.govde["es"]) for p in bir.alan_parcalari("fiil").values()
                if duran is None or p.kimlik in duran}

    def _ogrenilen_sozler(self) -> dict[str, str]:
        """Tarif düzeltirken öğrettiği söyleyişler ("diye bağır" = "yaz"). Dallar'dan silinen anında unutulur."""
        bir = self.ogretim.birikim
        duran = {b.id for b in bir.store.region(f"{bir.bolge}/soz") if b.state in USABLE_STATES} if bir.store is not None else None
        return {str(p.govde["eski"]): str(p.govde["yeni"]) for p in bir.alan_parcalari("soz").values()
                if duran is None or p.kimlik in duran}

    def _sozleri_ogren(self, d: Any) -> str:
        """Program onaylandı: tarifte sorup öğrendiğim sözler de doğrudur, saklanır. Cevaba eklenecek cümle döner."""
        ciftler, d.sozler = list(dict.fromkeys(d.sozler)), []
        bir = self.ogretim.birikim
        for eski, yeni in ciftler:
            ad = fold(tr_lower(eski))
            if (var := bir.parcalar.get(("soz", ad))) is not None and var.govde["yeni"] != yeni:
                bir.degistir(Parca("soz", ad, (), {"eski": eski, "yeni": yeni}, (), "?", f"“{eski}” = “{yeni}”",
                                   "kullanıcının onayı", tarih=time.time()))
                continue
            bir.parcalar.pop(("soz", ad), None)  # silinmiş eskisi yeniden öğrenilmeye engel olmasın
            bir.ekle(Parca("soz", ad, (), {"eski": eski, "yeni": yeni}, (), "?", f"“{eski}” = “{yeni}”",
                           "kullanıcının onayı", tarih=time.time()))
        if not ciftler:
            return ""
        return " Şunu da öğrendim: " + ", ".join(f"“{a}” = “{b}”" for a, b in ciftler) + ". Bir daha sormam."

    def _sade(self, metin: str) -> str:
        """"hesap makinesi yapabilir misin" → "hesap makinesi yap". Program istenmiyorsa metnin kendisi."""
        from dal.dil.fiil import istek, program_adi_mi
        from dal.dil.ingilizce import dil_tahmini
        from dal.dil.metin import fold, tr_lower
        from dal.kod.istek import kod_istegi

        if dil_tahmini(metin, "tr") == "en":
            return metin
        i = istek(metin, self._ogrenilen_fiiller())
        if i is None:
            return metin
        programli = any(program_adi_mi(s) for s in fold(tr_lower(i.nesne)).split())
        return i.sade if programli or kod_istegi(i.sade) is not None or self.ogretim.bul(i.nesne) is not None else metin

    def _fiil_sor(self, metin: str) -> Yanit | None:
        """Anlamadım ama bir program adı geçiyor: ne yapmamı istediğini sorar (tahminle iş yapmaz)."""
        from dal.dil.fiil import istek
        from dal.dil.ingilizce import dil_tahmini

        i = istek(metin, self._ogrenilen_fiiller(), sor=True) if dil_tahmini(metin, "tr") != "en" else None
        if i is None or i.fiil:
            return None
        from dal.kod.cumle_cevap import konu

        nesne = konu(i.nesne)
        if not nesne:
            return None
        self.bekleyen_fiil = (i, metin)
        fiil = next((s for s in metin.split() if fold(tr_lower(s)).startswith(i.kok)), i.kok).strip(".,!?") if i.kok else ""
        soru = (f"“{fiil}” sözünü bilmiyorum. “{nesne}” için bir program **yapmamı** mı istiyorsun? “Evet” dersen bu sözü "
                "öğrenirim, bir daha sormam." if i.kok else f"“{nesne}” dedin. Yapmamı mı istiyorsun? (evet / hayır)")
        return self._duz_yanit(metin, soru, "fiilin anlamı soruldu")

    def _fiil_cevabi(self, metin: str) -> Yanit | None:
        from dal.kod.cumle_cevap import ONAY

        bekleyen, self.bekleyen_fiil = self.bekleyen_fiil, None
        if bekleyen is None:
            return None
        i, _ = bekleyen
        f = fold(tr_lower(metin.strip()))
        if re.match(r"^\W*hayir\W*$", f):
            return self._duz_yanit(metin, "Tamam, yapmıyorum. Ne demek istediğini başka sözlerle anlatabilirsin.", "fiil reddedildi")
        if not ONAY.match(f):
            return None
        if i.kok:
            self.ogretim.birikim.parcalar.pop(("fiil", i.kok), None)  # silinmiş eskisi yeniden öğrenilmeye engel olmasın
            self.ogretim.birikim.ekle(Parca("fiil", i.kok, (), {"es": "yap", "kok": i.kok}, (), "?", f"“{i.kok}” = “yap”",
                                                "kullanıcının onayı", tarih=time.time()))
        return self._soyle_asil(i.sade)

    def _soyle_asil(self, metin: str) -> Yanit:
        """Cevabın sırası. Önce: kullanıcı kendisi hakkında mı konuşuyor, konuşmanın kendisini mi soruyor,
        önceki bir sonuca mı gönderme yapıyor ("ilk sonucu 2 ile çarp")? Sonra asıl anlama. Her tur, varsa
        hesap sonucuyla birlikte konuşma kaydına yazılır."""
        from dal.dil.konusma import cevapla, deger_yaz, gecmiyor_mu, sonuc_gondermesi

        onceki = self.son
        self.son_olay = None
        ey = self._etkilesim(metin)
        if ey is not None:
            self.son_program = self.son_ozellik = None
            self.konusma.ekle(metin, ey.metin, {"tur": "ogretim"})
            return ey
        prog, self.son_program = self.son_program, None
        if prog is not None:  # az önce bir program yazdım: "yanlış, … -> …" ona düzeltmedir
            dy = self._program_duzeltme(metin, prog)
            if dy is not None:
                self.konusma.ekle(metin, dy.metin, {"tur": "ogretim"})
                return dy
        oz, self.son_ozellik = self.son_ozellik, None
        if oz is not None and self._koken_sorusu(metin):
            from dal.ozellikler import koken

            self.son_ozellik = oz
            y = self._duz_yanit(metin, koken(oz, self.dil), "özelliğin kökeni")
            self.konusma.ekle(metin, y.metin, None)
            return y
        hazir, hatirlanan = self.kullanici.cevapla(metin), None
        if hazir is None:
            hazir = cevapla(metin, self.konusma)
            if self.hatiralar is not None and (hazir is None or gecmiyor_mu(hazir)):
                from dal.dil.ingilizce import dil_tahmini  # bu konuşmada yok: bütün konuşmalarda

                hatirlanan = self.hatiralar.yanit(metin, dil_tahmini(metin) == "en", self.kullanici.acik)
                hazir = hatirlanan.metin if hatirlanan is not None else hazir
        if hazir is None:  # örnekle öğretme: "hesap makinesi şu demek: …", "bana hesap makinesi yap"
            sade = self._sade(metin)
            og = self.ogretim.cevapla(sade)
            if og is None or not og.kod:  # örnek yok, öğretilmiş kavram da yetmiyor: cümleden kurmayı dene
                cy = self._cumleden(sade, sessiz=og is not None)
                if cy is not None:
                    self.konusma.ekle(metin, cy.metin, {"tur": "ogretim"})
                    return cy
            if og is not None:
                y = self._ogretim_yanit(metin, og)
                self.konusma.ekle(metin, y.metin, {"tur": "ogretim"})
                return y
        gonderme = sonuc_gondermesi(metin, self.konusma) if hazir is None else None
        if isinstance(gonderme, str):
            hazir = gonderme
        if hazir is not None:
            y = self._duz_yanit(metin, hazir, "konuşma hafızası")
            if hatirlanan is not None and hatirlanan.anlamlar:
                y.bilgi = {"anlamlar": hatirlanan.anlamlar, "kanit": hatirlanan.kanit}
            self.konusma.ekle(metin, y.metin, {"tur": "hafiza"})
            return y
        calistir, not_ = metin, ""
        if gonderme is not None and not isinstance(gonderme, str):
            calistir, deger, tur = gonderme
            self.durum.son_deger = deger
            assert tur.olay is not None
            not_ = (f"({tur.no}. mesajında bulduğum sonucu kullandım: {tur.olay['ifade']} = "
                    f"{tur.olay.get('gosterim', tur.olay['deger'])})\n")
        from dal.dil.zincir import bol, tekli

        if self.durum.son_deger is not None:  # "karesini al", "yarısı kaç": önceki sonuca tekli işlem
            calistir = tekli(calistir) or calistir
        adimlar = bol(calistir)
        self._zincir_ifade = ""
        y = self._zincir(adimlar) if adimlar else self._soyle_ic(calistir)
        if gonderme is None:
            y = self._ozelliklere_sor(metin, y)
        y.metin = not_ + y.metin
        if not adimlar and self.son is not onceki:
            self.son_zincir = None
        if self.son is not None and self.son is not onceki:
            self.son_olay = {"tur": "hesap", "ifade": self._zincir_ifade or self._niyet_metni(self.son.soru),
                             "deger": deger_yaz(self.son.deger), "gosterim": fmt_number(self.son.deger)}
        self.konusma.ekle(metin, y.metin, self.son_olay)
        return y

    def _ozelliklere_sor(self, metin: str, y: Yanit) -> Yanit:
        """Kendim anlamadıysam ``dal/ozellikler`` klasöründeki özelliklere sorarım; hiçbiri cevaplamazsa ``y`` kalır."""
        from dal.ozellikler import LISTE_SORUSU, liste, sor
        from dal.tampon.katman import anlamadi_mi

        if not anlamadi_mi(y):
            return y
        if LISTE_SORUSU.match(metin.strip()):  # "özelliklerin neler?"
            return self._duz_yanit(metin, liste(self.dil), "özellik listesi")
        c = sor(metin, self, self.dil)
        if c is None:
            return y
        self.son_ozellik = c[0]
        yeni = self._duz_yanit(metin, c[1], f"özellik: {c[0].ad}")
        self.son_anlama = {"anlayan": "ozellik", "niyet": {"niyet": "ozellik", "ad": c[0].ad}}
        yeni.anlayan, yeni.bilgi = "ozellik", {"ozellik": c[0]}
        return yeni

    def _koken_sorusu(self, metin: str) -> bool:
        """"nereden biliyorsun", "emin misin", "nasıl buldun": son cevabın kendisi soruluyor."""
        from dal.dil.ingilizce import niyet as en_niyet

        for n in (KuralAnlayici().anla(metin, self.durum), en_niyet(metin)):
            if isinstance(n, Koken) or (isinstance(n, Acikla | Guven) and n.soru is None):
                return True
        return False

    @property
    def ogretim(self) -> Any:
        """Örnekle öğretilen programlar: birikim çekirdeğinde, hafızayla aynı depoda (kalıcı)."""
        if getattr(self, "_ogretim", None) is None:
            from dal.core.birikim import Birikim
            from dal.kod.ogretim import Ogretim

            self._ogretim = Ogretim(Birikim(self.store))
        return self._ogretim

    # ---- kullanıcıyla konuşan programlar (oyun, soru-cevap)
    def _etkilesim(self, metin: str) -> Yanit | None:
        """Kullanıcının tarif ettiği, soru soran program: tarifini almak, yazmak, oynatmak, sözle düzeltmek, saklamak.
        Mesajın bununla ilgisi yoksa None."""
        from dal.kod import etkilesim_cevap as ec

        d = self.etkilesim
        if d is not None and d.calisan is not None:  # oyun sürüyor: mesaj programa verilen cevaptır
            return self._etkilesim_yanit(metin, ec.cevap_ver(d, metin))
        c = (self._etkilesim_takibi(metin, d) if d is not None else None) or self._etkilesim_istegi(metin)
        if c is not None:
            return self._etkilesim_yanit(metin, c)
        if self.etkilesim is not None:
            self.etkilesim.taze = False
        return None

    def _etkilesim_yanit(self, metin: str, c: Any) -> Yanit:
        self.etkilesim = c.durum
        if c.durum is not None:
            c.durum.taze = True
        y = self._kod_sonucu(metin, c.metin, c.kod)
        y.bilgi = {"kod": c.kod, "bulundu": bool(c.kod), "etkilesim": True}
        return y

    def _etkilesim_takibi(self, metin: str, d: Any) -> Any:
        """Tarifi beklenen ya da yazılmış programın ardından gelen söz."""
        from dal.dil.metin import fold, tr_lower
        from dal.kod import etkilesim_cevap as ec
        from dal.kod.cumle_cevap import ADLA, ONAY

        f = fold(tr_lower(metin.strip()))
        if d.sonuc is None:
            if "->" in metin or "```" in metin:
                return None
            if ec.VAZGEC.match(f):
                return ec.Cevap("Tamam, bıraktım.")
            from dal.kod.cumle_cevap import oyun_istegi

            if d.tarif:  # tarifin bir yerinde takılmış, orayı sormuştum
                if not ec.baslik(metin)[0] and not oyun_istegi(self._sade(metin)) and not metin.strip().endswith("?"):
                    c = ec.tamamla(d, metin, self.ogretim.programlar(), self._ogrenilen_sozler())
                    if c is not None:
                        return c
            else:
                s = ec.kur(d.ad, metin, self.ogretim.programlar(), self._ogrenilen_sozler())
                assert s.sonuc is not None
                if s.sonuc.program is not None:
                    return ec.anlat(s)
                if s.sonuc.adim >= 1 or (s.sonuc.takilan is not None and s.sonuc.fiil >= 3):
                    return ec.yarim(s)
            d.baska += 1
            if d.baska >= 3:
                self.etkilesim = None
            return None
        if ec.OYNA.match(f):
            return ec.oynat(d)
        if not d.taze:
            return None
        m = ADLA.match(f)
        if m or ONAY.match(f):
            if d.sakli:
                return ec.Cevap("Zaten saklı. Oynamak için “oyna” yaz.", durum=d)
            ad = (tr_lower(metin.strip())[m.start(1):m.end(1)] if len(tr_lower(metin.strip())) == len(f) else m.group(1)
                  ).strip(" \"'“”") if m else d.ad
            if not ad:
                return ec.Cevap("Güzel." + self._sozleri_ogren(d) + " Saklamamı istersen adını söyle: “adı … olsun”.", durum=d)
            d.ad = ad
            ec.sakla(self.ogretim.birikim, d)
            d.sakli = True
            ogrendim = self._sozleri_ogren(d)
            return ec.Cevap(f"Sakladım: “{ad}”. İçinde senin tarifin ve ondan kurduğum program var. “{ad} yap” deyince "
                            f"yazarım, “{ad} oyna” deyince oynarız.{ogrendim}", durum=d)
        c = ec.duzelt(d, metin, self.ogretim.programlar())
        if c is None and _PROGRAM_ITIRAZ.match(f):
            return ec.Cevap("Neresi yanlış? Sözle söyle, tarifi değiştireyim: “şunu da ekle: …” ya da “… yerine … olsun”. "
                            "İstersen tarifi baştan da yazabilirsin.", durum=ec.Durum(d.ad, d.tarif, d.sonuc))
        return c

    def _etkilesim_istegi(self, metin: str) -> Any:
        """Yeni istek: adıyla saklı program, "… oyunu yap" ya da tarifin kendisi."""
        import re

        from dal.dil.ingilizce import dil_tahmini
        from dal.dil.metin import fold, tr_lower
        from dal.kod import etkilesim_cevap as ec
        from dal.kod.cumle_cevap import konu, oyun_istegi

        if "```" in metin or "->" in metin or dil_tahmini(metin, "tr") == "en":
            return None
        sade = self._sade(metin)  # yalnız istek için: tarifin kendisi kısaltılmaz ("… yaz ve oyunu bitir")
        f = fold(tr_lower(sade.strip()))
        if len(f.split()) <= 9 and (p := ec.bul(self.ogretim.birikim, metin)) is not None and re.search(
                r"\b(?:yap|yaz|oyna|baslat|calistir|ac|goster|getir)\w*\W*$", f):
            d = ec.geri_getir(p, self.ogretim.programlar())
            return ec.oynat(d) if d is not None and re.search(r"\b(?:oyna|baslat|calistir|ac)\w*\W*$", f) else ec.sakliyi_anlat(p, d)
        ad, _ = ec.baslik(metin)
        acik = bool(ad) or bool(re.search(r"\b(?:program|oyun|kod)\w*", f))
        if re.search(r"\b(?:\w{2,}s[ae]|sor(?:sun|ar|up|an)?|iste(?:sin|yip|yen)?|tut(?:sun|up|an)?|sec(?:sin|ip|en)?|tahmin ed\w+|benden (?:\w+ ){1,3}al|ihtimalle|olasilikla|sansla|rastgele|bos olsun|\w{3,}[ae] (?:\w+ ){1,8}(?:ekle|koy)|\w{3,}[dt][ae] .{2,60} (?:olsun|var)\W.*yaz)\b|(?:\byuzde |%)\d+ .*(?:\byuzde |%)\d+ ", f):
            d = ec.kur(konu(ad) if ad else "", metin, self.ogretim.programlar(), self._ogrenilen_sozler())
            assert d.sonuc is not None
            if d.sonuc.program is not None:
                return ec.anlat(d)
            tarif_mi = d.sonuc.tarif_mi and not metin.strip().endswith("?")
            if ((acik and d.sonuc.fiil >= 3) or tarif_mi) and (yok := ec.olmayan(d)) is not None:
                return yok
            if (acik and d.sonuc.adim >= 2) or (d.sonuc.takilan is not None and bool(ad) and d.sonuc.fiil >= 3) or tarif_mi:
                return ec.yarim(d)
        elif ec.ARALIK.search(f) and not re.search(r"\?\s*$|\bkac(?: eder)?\W*$", f):  # "1'den 100'e kadar 3'e bölünen sayıları yaz"
            d = ec.kur(konu(ad) if ad else "", metin, self.ogretim.programlar(), self._ogrenilen_sozler())
            assert d.sonuc is not None
            if d.sonuc.program is not None:
                return ec.anlat(d)
            if d.sonuc.aralikli:
                return ec.yarim(d)
        istenen = oyun_istegi(sade)
        return ec.tarif_iste(istenen) if istenen else None

    def _cumleden(self, metin: str, sessiz: bool = False) -> Yanit | None:
        """Örneksiz kod isteği: program cümlenin kendisinden kurulur (``dal.kod.cumle``). Kod isteği değilse None.
        ``sessiz``: kurulamazsa da None (öğretim katmanının daha iyi bir cevabı var)."""
        from dal.dil.ingilizce import dil_tahmini
        from dal.kod.cumle import cumleden
        from dal.kod.cumle_cevap import anlamadim, anlat, buyuk_is, konu
        from dal.kod.etkilesim_cevap import Durum
        from dal.kod.istek import acikla_istegi, kod_istegi

        ki = kod_istegi(metin)
        buyuk = buyuk_is(metin) if not sessiz and "```" not in metin and not (ki is not None and ki.ornekler) else None
        if buyuk is not None:
            if self.etkilesim is None:
                self.etkilesim = Durum()  # yazıyla konuşan hâlini sonraki mesajda tarif edebilir
            return self._duz_yanit(metin, buyuk, "henüz yazamadığım program")
        if "```" in metin or dil_tahmini(metin, "tr") == "en":  # cümle okuyucu yalnızca Türkçe bilir
            return None
        if ki is None or ki.ornekler or ki.sorun or ki.dil not in ("", "Python") or acikla_istegi(metin) is not None:
            return None
        c = cumleden(metin, self.ogretim.programlar())
        kavram = konu(metin)
        if c.program is None and (sessiz or not kavram):
            return None
        if c.program is None:
            y = self._kod_sonucu(metin, anlamadim(c, kavram), "")
            assert y.bilgi is not None
            y.bilgi["tarif_konu"] = kavram
            if not c.adim and self.etkilesim is None:  # sana soru soran bir şeyse sonraki mesajda tarif edebilirsin
                self.etkilesim = Durum(ad=kavram)
            return y
        self.son_program = {"tur": "cumle", "sonuc": c, "ad": "", "ornekler": [], "kaynak": "cümle"}
        return self._kod_sonucu(metin, anlat(c), c.kod)

    def tariften(self, metin: str, kavram: str, tarif: dict[str, Any]) -> Yanit | None:
        """Kavramın tarifinden (tampon anlattı) program; kurulamazsa None. Onaylanana kadar saklanmaz."""
        from dal.kod.cumle import tariften
        from dal.kod.cumle_cevap import anlat

        c = tariften(tarif, self.ogretim.programlar())
        if c.program is None:
            return None
        self.son_program = {"tur": "cumle", "sonuc": c, "ad": kavram, "ornekler": [], "kaynak": "tarif"}
        y = self._kod_sonucu(metin, anlat(c, kavram, tarif), c.kod)
        self.konusma.ekle(metin, y.metin, {"tur": "ogretim"})
        return y

    def _kod_sonucu(self, metin: str, cevap: str, kod: str) -> Yanit:
        from dal.kod.ogretim import OgretimCevabi

        return self._ogretim_yanit(metin, OgretimCevabi(cevap, kod))

    def _cumle_takibi(self, metin: str, prog: dict[str, Any]) -> Yanit | None:
        """Cümleden kurduğum programın hemen ardından gelen söz: onay, ad verme ya da düzeltme."""
        from dal.dil.metin import fold, tr_lower
        from dal.kod.cumle_cevap import ADLA, ONAY, sakla, uymayanlar
        from dal.kod.ogretim import ornekleri_oku

        f, c = fold(tr_lower(metin.strip())), prog["sonuc"]
        m = ADLA.match(f)
        ad = (tr_lower(metin.strip())[m.start(1):m.end(1)] if len(tr_lower(metin.strip())) == len(f) else m.group(1)
              ).strip(" \"'“”") if m else prog["ad"]
        if m or ONAY.match(f):
            if not ad:
                self.son_program = prog
                return self._duz_yanit(metin, "Güzel. Saklamamı istersen adını söyle: “adı … olsun”. Söylemezsen "
                                       "saklamam; aynı cümleyi yazınca yeniden kurarım.", "cümleden program")
            p = sakla(self.ogretim.birikim, ad, c, prog["kaynak"])
            nereden = "tampon modelin tarifinden kurulduğu" if prog["kaynak"] == "tarif" else "cümlenden kurulduğu"
            return self._duz_yanit(metin, f"Sakladım: “{p.aciklama}” artık bildiğim bir program. Senin onayınla, "
                                   f"{nereden} yazılı. “bana {p.aciklama} yap” deyince yazarım; başka cümlelerde de "
                                   "kullanabilirim. Yanlış çıkarsa örnekle düzeltebilirsin.",
                                   "cümleden program")
        yeni = ornekleri_oku(metin)
        itiraz = bool(_PROGRAM_ITIRAZ.match(f))
        if not itiraz and not (prog.get("bekliyor") and yeni):
            return None
        if yeni and any(len(x) != len(c.program.parametreler) for x, _ in yeni):
            self.son_program = {**prog, "bekliyor": True}
            return self._duz_yanit(metin, f"Programım {len(c.program.parametreler)} girdi alıyor; örneğinde sayı farklı. "
                                   "Aynı biçimde yazar mısın?", "program düzeltmesi")
        ornekler = [*prog["ornekler"], *(o for o in yeni if o not in prog["ornekler"])]
        kotu = uymayanlar(c.program, ornekler)
        if yeni and not kotu:
            self.son_program = prog
            return self._duz_yanit(metin, "Programım bu girdilerde zaten senin dediğini veriyor. Başka bir girdide mi "
                                   "yanlış?", "program düzeltmesi")
        if len(ornekler) < 3:
            self.son_program = {**prog, "ornekler": ornekler, "bekliyor": True}
            bas = f"Haklısın: {'; '.join(kotu)}. " if kotu else ""
            return self._duz_yanit(metin, f"{bas}Cümleni yanlış anlamışım. Programı bu kez örneklerinden kurayım: "
                                   f"{3 - len(ornekler)} örnek daha yazar mısın? Ör. “[3, 1, 2] -> 6”.",
                                   "program düzeltmesi")
        return self._kod_yanit(metin, KodIste("Python", tuple(ornekler)))

    def _program_duzeltme(self, metin: str, prog: dict[str, Any]) -> Yanit | None:
        """Bir önceki cevapta yazdığım programa düzeltme mi? ("yanlış, [1, 2, 3, 4] -> 2.5", "hayır, 3 -> 9 olmalı")
        Değilse None: mesaj olağan yoldan anlaşılır."""
        from dal.dil.metin import fold
        from dal.kod.istek import okunamayan_degerler, okunamayan_sorunu

        if prog["tur"] == "cumle" and not okunamayan_degerler(metin):
            return self._cumle_takibi(metin, prog)
        from dal.kod.ogretim import ornekleri_oku

        f = fold(metin.lower())
        ornekler = ornekleri_oku(metin)
        itiraz = bool(_PROGRAM_ITIRAZ.match(f))
        if not (itiraz or (prog.get("bekliyor") and ornekler)):
            return None
        kotu = okunamayan_degerler(metin)
        if kotu:
            self.son_program = {**prog, "bekliyor": True}
            return self._duz_yanit(metin, f"Düzeltmeni okudum ama kullanamadım: {okunamayan_sorunu(kotu)}.",
                                   "program düzeltmesi")
        if not ornekler:
            self.son_program = {**prog, "bekliyor": True}
            return self._duz_yanit(
                metin, "Programımın nerede yanlış olduğunu örnekle söyler misin? Hangi girdide ne çıkmalıydı, ör. "
                "“yanlış, [1, 2, 3, 4] -> 2.5”. O örneği ekleyip programı yeniden kurarım.", "program düzeltmesi")
        if prog["tur"] == "ogretim":
            p = self.ogretim.bul(prog["ad"])
            if p is None:
                return None
            return self._ogretim_yanit(metin, self.ogretim.duzelt(p, ornekler))
        # "python'da yaz: …" ile kurulan (adsız) program: örnekleri birleştirip yeniden çöz
        import json

        from dal.kod.cozucu import ayni_json
        from dal.kod.istek import _python, ondalik_esitle
        from dal.kod.kesif import yorumla

        eski: list[tuple[tuple[Any, ...], Any]] = prog["ornekler"]
        c0 = prog.get("cozum")
        if eski and any(len(x) != len(eski[0][0]) for x, _ in ornekler):
            self.son_program = prog
            return self._duz_yanit(metin, f"Düzeltmendeki girdi sayısı programınkinden farklı ({len(eski[0][0])} "
                                   "girdi bekliyordum).", "program düzeltmesi")
        if c0 is not None and c0.bulundu and c0.govde is not None:
            _, anlam = _python()
            if all(not (iz := yorumla(c0.govde, anlam, dict(zip(c0.gorev.parametreler, x, strict=True)),
                                      c0.parcalar))[2] and ayni_json(iz[1], json.dumps(y, ensure_ascii=False))
                   for x, y in ornekler):
                self.son_program = prog
                return self._duz_yanit(metin, "Programım bu girdilerde zaten senin dediğini veriyor; düzeltecek bir "
                                       "şey bulamadım. Başka bir girdide mi yanlış?", "program düzeltmesi")
        def goster(x: tuple[Any, ...]) -> str:
            return repr(x[0]) if len(x) == 1 else repr(tuple(x))

        verdigi = ""
        if c0 is not None and c0.bulundu and c0.govde is not None:
            _, anlam = _python()
            parca = []
            for x, y_ in ornekler:
                iz = yorumla(c0.govde, anlam, dict(zip(c0.gorev.parametreler, x, strict=True)), c0.parcalar)
                parca.append(f"`{goster(x)}` için {'hata veriyordu' if iz[2] or iz[1] is None else json.loads(iz[1])}"
                             f" (sen {y_!r} dedin)")
            verdigi = f"programım {'; '.join(parca)}."
        anahtar = {json.dumps(list(x)) for x, _ in ornekler}
        cikan = [o for o in eski if json.dumps(list(o[0])) in anahtar]
        hepsi = ondalik_esitle([o for o in eski if json.dumps(list(o[0])) not in anahtar] + list(ornekler))
        degisti = ("Eski örneğimi (" + ", ".join(f"{goster(x)} -> {y_!r}" for x, y_ in cikan)
                   + ") seninkiyle değiştirdim.") if cikan else ""
        bas = " ".join(x for x in ("Haklısın:" if verdigi else "Peki.", verdigi, degisti) if x)
        n = KodIste("Python", tuple(hepsi))
        y = self._kod_yanit(metin, n)
        if (y.bilgi or {}).get("zayif"):
            y.metin = (f"{bas} Düzeltmeni örneklere ekledim. {len(hepsi)} örneğin hepsine uyan bir program var ama ona "
                       "güvenmiyorum. Diğer örneklerden biri de yanlışsa onu da aynı şekilde düzeltebilirsin."
                       f"\n\n{y.metin}")
        elif (y.bilgi or {}).get("bulundu"):
            y.metin = f"{bas} Düzeltmeni örneklere ekleyip programı yeniden kurdum.\n\n{y.metin}"
        else:
            y.metin = (f"{bas} Düzeltmeni örneklere ekledim ama {len(hepsi)} örneğin hepsine "
                       f"uyan bir program bulamadım. Diğer örneklerden biri de yanlışsa onu da aynı şekilde "
                       f"düzeltebilirsin.\n\n{y.metin}")
        return y

    def _ogretim_yanit(self, metin: str, og: Any) -> Yanit:
        n = KodIste("Python")
        y = Yanit(og.metin, n)
        y.bilgi = {"kod": og.kod, "bulundu": bool(og.kod)}
        y.kalip = y.metin
        self.son_niyet = n
        if og.kod:
            self.son_kod = og.kod
        if og.program:
            self.son_program = {"tur": "ogretim", "ad": og.program}
        self.son_anlama = {"anlayan": "kurallar", "niyet": {"niyet": "kod"}}
        self.son_icerik, self.son_tam, self.son_soz_kapali = {}, "", True
        self.gecmis = [*self.gecmis[-7:], (metin, y.metin)]
        return y

    def _zincir(self, adimlar: list[str]) -> Yanit:
        """Çok adımlı hesap: her adım ayrı anlaşılır ve doğrulanır; sonraki adım öncekinin sonucuyla başlar."""
        satirlar: list[str] = []
        ifade = ""
        self.son_zincir = None
        for i, adim in enumerate(adimlar, 1):
            once = self.son
            onceki_deger = fmt_number(once.deger) if once is not None else ""
            yi = self._soyle_ic(adim)
            if self.son is None or self.son is once or not isinstance(self.son_niyet, Hesap):
                yapilan = ("\nO ana kadar yaptıklarım:\n" + "\n".join(satirlar)) if satirlar else ""
                neden = yi.metin.split("\n")[0]
                y = Yanit(f"Bunu {len(adimlar)} adım olarak okudum ama {i}. adımı (“{adim}”) anlayamadım; tahmin "
                          f"etmiyorum.{yapilan}\nO adımda dediğim: {neden}", Anlamadim(adim, "zincir adımı"))
                y.kalip = y.metin
                return y
            gelen = "hatırladım" if ("hatırladım" in yi.metin or "hafızadan" in yi.metin) else "hesapladım"
            adim_ifade = self._niyet_metni(self.son.soru)
            satirlar.append(f"{i}. {adim_ifade} = {fmt_number(self.son.deger)}  ({gelen})")
            # tek ifade: sonraki adım öncekinin sonucuyla başlıyorsa onu parantezli ifadeyle değiştir
            if ifade and onceki_deger and adim_ifade.startswith(onceki_deger + " "):
                ifade = f"({ifade}){adim_ifade[len(onceki_deger):]}"
            else:
                ifade = adim_ifade
        assert self.son is not None
        self.son_zincir, self._zincir_ifade = satirlar, ifade
        y = Yanit("Adım adım yaptım:\n" + "\n".join(satirlar) + f"\nSonuç: **{fmt_number(self.son.deger)}**",
                  self.son_niyet, self.son.cevaplar)
        y.kalip = y.metin
        y.plan = yi.plan  # son adımın planı: öneriler ve açıklama ondan beslenir
        return y

    def _soyle_ic(self, metin: str) -> Yanit:
        from dal.dil.aciklama import DETAY, GENISLET, UzunlukTercihi, plan_kur, plan_metni, tercih_oku
        from dal.dil.ozet import TAMAMI, sinirla

        if TAMAMI.match(metin):
            y = Yanit(self.son_tam[:50_000] or "Son cevabımı zaten kısaltmadan, tamamıyla yazmıştım.",
                      Anlamadim(metin, "tam metin istendi"))
            y.kalip = y.metin
            self.gecmis = [*self.gecmis[-7:], (metin, "(önceki cevabın tamamı)")]
            return y
        from dal.dil.ingilizce import dil_tahmini

        self.dil = dil_tahmini(metin, self.dil)
        from dal.dil.ayrinti import konu

        self._baglam, self.son_ayrinti = self.son_ayrinti, None
        from dal.dil.ayrinti import yetenek_sorusu

        ys = yetenek_sorusu(metin)
        if ys is not None:  # "diferansiyel denklem çözebilir misin": kendi kaydımdan, uydurmadan
            from dal.dil.fiil import istek
            from dal.kod.cumle_cevap import konu as ad_bul
            from dal.kod.etkilesim_cevap import Durum

            ist = istek(metin)
            if ys.startswith("Hayır") and ist is not None and self.etkilesim is None:
                self.etkilesim = Durum(ad=ad_bul(ist.nesne))  # sonraki mesajda tarif edebilir
                ys += " Ne soracağını, ne yazacağını kendi cümlelerinle tarif de edebilirsin; okuyabilirsem programını kurarım."
            self.son_niyet = Yetenek()
            y = self._ayrinti_kaydet(metin, Yanit(ys, Yetenek()))
            self.son_anlama = {"anlayan": "kurallar", "niyet": {"niyet": "yetenek_sorusu"}}
            return y
        k = konu(metin, self._baglam)
        if k is not None:  # "ne yapabildiğini açıkla", "python kısmını aç": konusu cümlede söylenmiş ayrıntı
            return self._konulu_ayrinti(metin, k)
        if self.bekleyen_istek is not None and not self._istek_icinde:
            y_istek = self._istek_cevabi(metin)
            if y_istek is not None:
                return y_istek
        elif not self._istek_icinde:
            from dal.dil.istek_analizi import anlatim, cozumle, uzun_istek_mi

            if uzun_istek_mi(metin, self.dil):
                a = cozumle(metin, self.dil)
                self.bekleyen_istek = a
                self._istek_kaydi = {"zaman": time.time(), "metin": metin, "ilk": a.json(), "duzeltmeler": []}
                return self._duz_yanit(metin, anlatim(a), "uzun istek: onay bekleniyor")
        if self.belgeler is not None and not self._istek_icinde:
            yf = self._formulden(metin)
            if yf is not None:
                return yf
        if self.dil == "en":
            return self._soyle_en(metin)
        if "```" in metin or "\n" in metin.strip():
            # içinde kod olan mesaj: kod açıklama ya da örnekten kod isteği, diğer anlayıcılardan önce
            from dal.kod.istek import acikla_istegi

            ai = acikla_istegi(metin)
            if ai is not None and ai.kaynak:
                return self._kod_yanit(metin, KodAcikla(ai.kaynak, "", _ayrintili(metin)))
        niyet: Any = Anlamadim(metin)
        anlayan = ""
        genislet = False
        tercih = tercih_oku(metin)
        if tercih is not None:
            self.uzunluk_tercihi = tercih
            niyet, anlayan = UzunlukTercihi(tercih), "kurallar"
        elif (GENISLET.match(metin) or DETAY.match(metin)) and self._son_hesap_mi():
            # "nasıl yani?": bir önceki hesabı daha ayrıntılı açıkla
            niyet, anlayan, genislet = Acikla(None), "kurallar", True
        elif DETAY.match(metin) or (GENISLET.match(metin) and self.son_niyet is not None):
            # "daha detaylı açıkla": son cevap hesap değildi; o cevabın türüne göre aç
            return self._onceki_ayrinti(metin)
        # Sorduğum bir kullanıcı işlemi sorusuna yalnızca sayıyla cevap verilebilir: "35"
        if self.bekleyen is not None:
            only = self._only_number(metin)
            if only is not None:
                op, a, b = self.bekleyen
                niyet, anlayan = Iddia(op, a, b, only), "kurallar"
        if not anlayan:
            # Kimse anlamazsa ilk dolu "anlamadım" nedeni gösterilir: kuralların özgül nedeni
            # ("birden çok işlem var…") modellerin genel nedeninden önce gelir; kurallar neden
            # veremediyse bekçinin nedeni ("gerçek dünya durumu gibi…") boş kalmasın.
            ilk: Anlamadim | None = None
            for an in self.anlayicilar:
                n = an.anla(metin, self.durum)
                anlayan = an.ad
                if not isinstance(n, Anlamadim):
                    niyet = n
                    break
                if ilk is None or (not ilk.neden and n.neden):
                    ilk = n
            else:
                if ilk is not None:
                    niyet = ilk
        if isinstance(niyet, Anlamadim) or (anlayan not in ("kurallar", "") and not isinstance(niyet, Hesap)):
            # kod isteği mi? ("python'da şunu yaz: 3 -> 9, 5 -> 25"); hesap gibi görünen örnekleri de kapsar
            from dal.kod.istek import acikla_istegi, kod_istegi

            ai = acikla_istegi(metin)
            if ai is not None:
                return self._kod_yanit(metin, KodAcikla(ai.kaynak, ai.ad, _ayrintili(metin)))
            ki = kod_istegi(metin)
            if ki is not None:
                return self._kod_yanit(metin, KodIste(ki.dil, ki.ornekler, ki.sorun))
        rol_notu = ""
        if isinstance(niyet, Anlamadim):
            # kurallar anlamadıysa: eklerden, rollere bakarak çözülebilir mi? ("şunu bir de ikiyle çarp")
            from dal.dil.roller import coz

            rc = coz(metin, self.durum.son_deger)
            if rc is not None:
                niyet, anlayan, rol_notu = rc.hesap, "roller", rc.not_metni()
        if isinstance(niyet, Anlamadim):
            # hesap olarak anlaşılmadıysa: bir bilgi sorusu mu? (derlemde aranıp kaynağıyla cevaplanır)
            from dal.bilgi.soru import bilgi_sorusu

            bs = bilgi_sorusu(metin)
            if bs is not None:
                niyet, anlayan = BilgiSor(bs.tur, bs.konu, bs.alternatifler), "kurallar"
        self.son_anlama = {"anlayan": anlayan, "niyet": self._niyet_kaydi(niyet)}
        if isinstance(niyet, UzunlukTercihi):
            y = Yanit("Tamam, bundan sonra " + ("kısa yazacağım; ayrıntı istersen söylemen yeter."
                                               if niyet.uzunluk == "kisa" else
                                               "gerektiğinde ayrıntılı açıklayacağım."),
                      niyet)  # type: ignore[arg-type]
        else:
            y = self._isle(niyet)
        y.anlayan = anlayan
        from dal.dil.anlama import tokenize

        # açıklama soruları cevapsızdır; plan son hesabın cevaplarına dayanır
        dayanak = y.cevaplar or (self.son.cevaplar if isinstance(niyet, (Acikla, Guven, Iddia, Duzeltme))
                                 and self.son is not None else [])
        y.plan = plan_kur(metin, niyet, dayanak, tercih=self.uzunluk_tercihi, genislet=genislet,
                          anlamadim_nedeni=getattr(niyet, "neden", "") if isinstance(niyet, Anlamadim) else "",
                          sayilar=[t.value for t in tokenize(metin) if t.kind == "num"],
                          son_var=self.son is not None)
        y.metin = plan_metni(y.plan, y.metin)
        # çıktı bütçesi: hiçbir cevap destana dönüşmesin; tam metin "tamamını göster" için saklanır
        tam = plan_metni(y.plan, y.uzun) if y.uzun else y.metin
        sinirli = sinirla(y.metin)
        y.metin = sinirli.metin
        self.son_tam = tam if (sinirli.kisaldi or y.uzun) else ""
        try:
            self.son_icerik = self._icerik(y)
        except Exception:  # kayıt yardımcı bilgidir; konuşmayı asla bozmamalı
            self.son_icerik = {}
        if self.kayit is not None and (isinstance(niyet, Anlamadim) or anlayan not in ("kurallar", "")):
            self._kaydet_cumle(metin, niyet, anlayan)
        y.kalip = y.metin
        # Bilgi cevabı kaynaktan alıntıdır: söz modeli onu yeniden yazamaz (v42'de model "Türkiye'nin
        # başkenti ve Ankara'nın ilçeleri" yazdı ve bekçiden geçti). Alıntı yuvaları gelene kadar
        # bilgi cevaplarını yalnızca kaynak cümlesi taşır.
        self.son_soz_kapali = isinstance(niyet, BilgiSor)
        if self.soz is not None and not self.son_soz_kapali:
            self._soz_yaz(metin, y)
        if anlayan not in ("kurallar", "") and isinstance(niyet, (Hesap, Iddia, Duzeltme, Kip)):
            # Dil modeliyle anlaşılan hesapları açıkça göster: yanlış anlama görünür olsun
            notu = f"; {rol_notu}" if rol_notu else ""
            y.metin = f"(Şöyle anladım: {self._niyet_metni(niyet)}{notu})\n{y.metin}"
        y.metin = sinirla(y.metin).metin  # söz modelinin yazdığı da bütçeye tabi
        self.gecmis = [*self.gecmis[-7:], (metin, y.metin)]
        self.son_niyet = y.niyet
        return y

    # ------------------------------------------------------------ yalnızca anlama (yapmadan)
    def anla_yalniz(self, metin: str) -> dict[str, Any]:
        """Mesajı ``soyle`` ile aynı sırayla **anlar ama yapmaz** (hesaplamaz, kod aramaz, hafızaya
        yazmaz). Anlama sınavı bunu kullanır: Arboris'in bir mesajı nasıl anladığı, cevabından bağımsız."""
        from dal.bilgi.soru import bilgi_sorusu
        from dal.dil.ingilizce import dil_tahmini
        from dal.dil.ingilizce import niyet as en_niyet
        from dal.dil.istek_analizi import cozumle, uzun_istek_mi
        from dal.kod.istek import acikla_istegi, kod_istegi

        dil = dil_tahmini(metin)
        c = self._etkilesim_istegi(metin)
        if c is not None:
            return {"niyet": "etkilesim" if c.kod else "buyuk_program"}
        if uzun_istek_mi(metin, dil):
            return {"niyet": "uzun_istek", **cozumle(metin, dil).json()}
        ilk = self._ilk_okuma(metin)
        if ilk is not None:
            return ilk
        if dil == "en":
            n_en = en_niyet(metin)
            if n_en is None:
                ki_en = kod_istegi(metin)
                if ki_en is not None:
                    return self._kayit_sozluk(KodIste(ki_en.dil, ki_en.ornekler, ki_en.sorun))
            return self._kayit_sozluk(n_en if n_en is not None else Anlamadim(metin))
        if "```" in metin or "\n" in metin.strip():
            ai = acikla_istegi(metin)
            if ai is not None and ai.kaynak:
                return self._kayit_sozluk(KodAcikla(ai.kaynak, "", False))
        niyet: Any = Anlamadim(metin)
        anlayan = ""
        for an in self.anlayicilar:
            n = an.anla(metin, self.durum)
            anlayan = an.ad
            if not isinstance(n, Anlamadim):
                niyet = n
                break
        if isinstance(niyet, Anlamadim) or (anlayan not in ("kurallar", "") and not isinstance(niyet, Hesap)):
            ai = acikla_istegi(metin)
            if ai is not None:
                return self._kayit_sozluk(KodAcikla(ai.kaynak, ai.ad, False))
            ki = kod_istegi(metin)
            if ki is not None:
                return self._kayit_sozluk(KodIste(ki.dil, ki.ornekler, ki.sorun))
        if isinstance(niyet, Anlamadim):
            from dal.dil.roller import coz

            rc = coz(metin, self.durum.son_deger)
            if rc is not None:
                niyet = rc.hesap
        if isinstance(niyet, Anlamadim):
            bs = bilgi_sorusu(metin)
            if bs is not None:
                niyet = BilgiSor(bs.tur, bs.konu, bs.alternatifler)
        if isinstance(niyet, Anlamadim):
            from dal.dil.hatira import bildirim_mi
            from dal.kod.cumle_cevap import buyuk_is

            if buyuk_is(metin) is not None:
                return {"niyet": "buyuk_program"}
            if bildirim_mi(metin):
                return {"niyet": "kendinden"}
        return self._kayit_sozluk(niyet)

    def _ilk_okuma(self, metin: str) -> dict[str, Any] | None:
        """``_soyle``nin asıl anlamadan önce baktıkları (kullanıcının kendisi, konuşmanın kendisi, öğretilmiş programlar,
        eski konuşmalar); hiçbir şey kaydetmeden. Biri değilse None."""
        from dal.dil.anlam import soru_oku
        from dal.dil.hatira import konu
        from dal.dil.konusma import KonusmaKaydi, cevapla
        from dal.kullanici import konusu

        k = konusu(metin)
        if k is not None:
            return {"niyet": "kendinden" if k == "bildirim" else "gecmis"}
        q = soru_oku(metin)
        if cevapla(metin, KonusmaKaydi()) is not None or konu(metin) or (q is not None and q.tur != "fiil"):
            return {"niyet": "gecmis"}
        o = self.ogretim.oku(metin)
        return {"niyet": o[0], "ad": o[1], "ornek": o[2]} if o is not None else None

    def _kayit_sozluk(self, niyet: Any) -> dict[str, Any]:
        k = self._niyet_kaydi(niyet)
        return dict(k) if isinstance(k, dict) else {"niyet": str(k)}

    # ------------------------------------------------------------ uzun istekler
    def _duz_yanit(self, metin: str, govde: str, neden: str) -> Yanit:
        y = Yanit(govde, Anlamadim(metin, neden))
        y.kalip = y.metin
        self.son_anlama = {"anlayan": "kurallar", "niyet": {"niyet": "uzun_istek"}}
        self.son_icerik, self.son_tam, self.son_soz_kapali = {}, "", True
        self.gecmis = [*self.gecmis[-7:], (metin, y.metin)]
        return y

    def _istek_cevabi(self, metin: str) -> Yanit | None:
        """Bekleyen "anladıklarım" listesine gelen cevap. ``None``: cevap değil, yeni bir mesaj."""
        from dal.dil.istek_analizi import anlatim, cevap_oku, uygula

        a = self.bekleyen_istek
        c = cevap_oku(metin)
        if c.tur == "onay":
            return self._istek_yap(metin)
        en = getattr(a, "dil", "tr") == "en"
        if c.tur == "hayir":
            return self._duz_yanit(metin, "Which item is wrong? Fix it by its number (“2: …”), remove one with "
                                          "“delete 3”, or add a missing one with “add: …”." if en else
                                   "Hangi madde yanlış? Numarasıyla düzeltebilirsin (“2: …”), fazla olanı "
                                   "“sil 3” ile çıkarabilir, eksik olanı “ekle: …” diye yazabilirsin.", "düzeltme bekleniyor")
        if c.tur == "baska":
            self._istek_bitir("vazgecildi")
            return None
        hata = uygula(a, c)
        if hata:
            if en:
                hata = f"There is no item {c.no}; items go from 1 to {len(a.istekler)}."
            return self._duz_yanit(metin, hata, "düzeltme anlaşılamadı")
        self._istek_kaydi.setdefault("duzeltmeler", []).append({"tur": c.tur, "no": c.no, "metin": c.metin})
        return self._duz_yanit(metin, ("Fixed." if en else "Düzelttim.") + "\n\n" + anlatim(a).split("\n", 2)[2],
                               "düzeltildi")

    def _istek_yap(self, metin: str) -> Yanit:
        """Onaylanan maddeleri tek tek yapmayı dener ve her madde için dürüst bir teslim raporu yazar."""
        a = self.bekleyen_istek
        satirlar: list[str] = []
        yapilan = 0
        self._istek_icinde = True
        try:
            from dal.dil.istek_analizi import sadelestir

            for i, m in enumerate(a.istekler, 1):
                y = self._madde_dene(m.metin)
                if isinstance(y.niyet, Anlamadim) and sadelestir(m.metin) != m.metin:
                    y = self._madde_dene(sadelestir(m.metin))  # "… söyle", "… hesapla" gibi eylemler atılarak
                basarisiz = isinstance(y.niyet, Anlamadim) or (y.bilgi is not None and not y.bilgi.get("bulundu"))
                en = getattr(a, "dil", "tr") == "en"
                if basarisiz:
                    if isinstance(y.niyet, Anlamadim):
                        neden = y.niyet.neden if y.niyet.neden and len(y.niyet.neden) < 160 else \
                            "bu tür bir isteği henüz anlamıyorum ya da yapamıyorum"
                    elif y.bilgi is not None and y.bilgi.get("dizin") is False:
                        neden = "bilgi soruları için Vikipedi dizini bu bilgisayarda kurulu değil"
                    else:
                        neden = str((y.bilgi or {}).get("neden") or "kaynakta bulamadım")
                    if en:
                        neden = ("I don't understand or can't do this kind of request yet" if isinstance(y.niyet, Anlamadim)
                                 else y.metin.split("\n")[0][:200])
                        satirlar += [f"**{i}. ✗ {m.metin}**", f"Couldn't do it: {neden.rstrip('.')}.", ""]
                    else:
                        satirlar += [f"**{i}. ✗ {m.metin}**", f"Yapamadım: {neden.rstrip('.')}.", ""]
                else:
                    yapilan += 1
                    govde = y.metin if len(y.metin) < 1500 else y.metin[:1500] + "…"
                    satirlar += [f"**{i}. ✓ {m.metin}**", govde, ""]
        finally:
            self._istek_icinde = False
        n = len(a.istekler)
        if getattr(a, "dil", "tr") == "en":
            bas = (f"**Delivery report:** I did {yapilan} of {n} requested items"
                   + (f"; I can't do the other {n - yapilan} yet." if yapilan < n else "; all done."))
            if a.amac:
                satirlar.insert(0, f"Goal: {a.amac.metin}. I don't know how to build this as a whole yet; I tried "
                                   "each item separately below.\n")
            if a.kosullar:
                satirlar += ["**Conditions:** " + "; ".join(m.metin for m in a.kosullar)
                             + ". I noted them, but I can't apply conditions yet; my results may not respect them."]
            self._istek_kaydi["yapilan"], self._istek_kaydi["toplam"] = yapilan, n
            self._istek_bitir("onaylandi")
            return self._duz_yanit(metin, bas + "\n\n" + "\n".join(satirlar).strip(), "teslim raporu")
        if a.amac:
            satirlar.insert(0, f"Amaç: {a.amac.metin}. Bütün olarak böyle bir şeyi kurmayı henüz bilmiyorum; "
                               "aşağıda her maddeyi tek tek denedim.\n")
        bas = (f"**Teslim raporu:** {n} istekten {yapilan} tanesini yaptım"
               + (f", {n - yapilan} tanesini henüz yapamıyorum." if yapilan < n else "; hepsi tamam."))
        if a.kosullar:
            satirlar += ["**Koşullar:** " + "; ".join(m.metin for m in a.kosullar)
                         + ". Bunları not aldım, ama koşulları uygulamayı henüz bilmiyorum; yaptıklarımda dikkate "
                           "alınmamış olabilirler."]
        self._istek_kaydi["yapilan"], self._istek_kaydi["toplam"] = yapilan, n
        self._istek_bitir("onaylandi")
        return self._duz_yanit(metin, bas + "\n\n" + "\n".join(satirlar).strip(), "teslim raporu")

    # ------------------------------------------------------------ İngilizce
    def _soyle_en(self, metin: str) -> Yanit:
        """İngilizce mesaj: İngilizce kurallarla anlar, Türkçe çekirdekle yapar, İngilizce söyler.
        İngilizcesini henüz bilmediği bir cevabı Türkçe verir ve bunu açıkça yazar."""
        from dal.dil import ingilizce as en
        from dal.kod.istek import acikla_istegi, kod_istegi

        ai = acikla_istegi(metin)
        if ai is not None:
            y = self._kod_yanit(metin, KodAcikla(ai.kaynak, ai.ad, _ayrintili(metin)))
            y.metin = en.TURKCE_NOT + y.metin
            return self._en_bitir(metin, y)
        n: Any = en.niyet(metin)
        if n is None:
            ki = kod_istegi(metin)
            if ki is not None:
                return self._en_bitir(metin, self._kod_en(KodIste(ki.dil, ki.ornekler, ki.sorun)))
        if n is None and not re.search(r"[a-zA-Z]{2,}", metin):
            for an in self.anlayicilar:  # yalnızca sayı ve işaretten oluşan mesaj: "47*36", "3 # 4 = 15"
                k = an.anla(metin, self.durum)
                if not isinstance(k, Anlamadim):
                    n = k
                    break
        if n is None:
            return self._en_bitir(metin, Yanit(en.ANLAMADIM, Anlamadim(metin, "İngilizce anlaşılamadı")))
        if isinstance(n, BilgiSor):
            return self._en_bitir(metin, self._bilgi_en(n))
        sabit: dict[type, str] = {Selam: en.SELAM, Tesekkur: en.TESEKKUR, Veda: en.VEDA, Yetenek: en.YETENEK,
                                  Kimsin: en.KIMSIN}
        if type(n) in sabit:
            return self._en_bitir(metin, Yanit(sabit[type(n)], n, bitti=isinstance(n, Veda)))
        if isinstance(n, Acikla):
            return self._en_bitir(metin, Yanit(self._aciklama_en(), n))
        if isinstance(n, Guven):
            return self._en_bitir(metin, Yanit(self._guven_en(), n))
        if isinstance(n, Koken):
            return self._en_bitir(metin, Yanit(
                "Everything I know comes from three places: what you teach me, what I compute and verify myself, "
                "and human-written sources (Wikipedia and documents you give me). I never learn from another AI's "
                "output. You can see every branch and where it came from in the branch map.", n))
        y = self._isle(n)
        if isinstance(n, Hesap):
            y.metin = self._hesap_en(n, y)
        elif isinstance(n, Onay):
            y.metin = "Thanks, noted."
        else:
            y.metin = en.TURKCE_NOT + y.metin
        return self._en_bitir(metin, y)

    def _en_bitir(self, metin: str, y: Yanit) -> Yanit:
        y.anlayan = "kurallar-en"
        y.kalip = y.metin
        self.son_anlama = {"anlayan": "kurallar-en", "niyet": self._niyet_kaydi(y.niyet)}
        self.son_icerik, self.son_tam, self.son_soz_kapali = {}, "", True
        self.gecmis = [*self.gecmis[-7:], (metin, y.metin)]
        return y

    def _hesap_en(self, h: Hesap, y: Yanit) -> str:
        from dal.dil import ingilizce as en

        if h.ifade:
            q = " ".join(h.ifade.replace("*", " × ").replace("/", " ÷ ").replace("+", " + ").split())
        else:
            q = en.soru_yaz(h.op, h.a, h.b)
        deger = self.son.deger if self.son is not None else None
        if deger is None:
            for tr, ing in en.SINIR.items():
                if tr in y.metin:
                    return f"{q} is undefined: {ing}."
            if "bilmiyorum" in y.metin:
                return f"{q}: I don't know."
            return f"{q}: the result is undefined."
        etiket = next((ing for tr, ing in en.ETIKET.items() if tr in y.metin), "")
        return f"{q} = {en.sayi_yaz(deger)}{etiket}"

    def _aciklama_en(self) -> str:
        s = self.son
        if s is None or not s.cevaplar:
            return "I haven't calculated anything yet in this conversation, so there's nothing to explain."
        yontemler = {a.method for a in s.cevaplar}
        parcalar = []
        if Method.CALISTIRMA in yontemler:
            parcalar.append("I computed it directly in a sandbox and checked the result with my verifier; then I "
                            "saved it to memory as a new branch, so next time I won't need to compute it.")
        if Method.HAFIZA in yontemler:
            parcalar.append("I already had this exact result in memory; it was verified when I first computed it.")
        if Method.KALIP in yontemler:
            parcalar.append("A general rule I know applied here (for example “anything times 0 is 0”), so no "
                            "computation was needed.")
        if Method.YONTEM in yontemler:
            parcalar.append("I used a method I had learned, which reduces the question to small facts I already know.")
        if Method.BIRLESIM in yontemler:
            parcalar.append("I combined nearby facts I knew.")
        if Method.SINIR in yontemler:
            parcalar.append("A hard rule applies: this operation is undefined, so I didn't compute anything.")
        if not parcalar:
            parcalar.append("I couldn't answer it from what I know.")
        if len(s.cevaplar) > 1:
            parcalar.append(f"The expression took {len(s.cevaplar)} steps; each step was answered the same way.")
        return " ".join(parcalar) + " (A step-by-step explanation is available in Turkish: ask “nasıl buldun”.)"

    def _guven_en(self) -> str:
        s = self.son
        if s is None or not s.cevaplar:
            return "There's no answer yet to be sure about."
        yontemler = {a.method for a in s.cevaplar}
        if Method.BILMIYORUM in yontemler:
            return "I'm not sure at all: I didn't have an answer."
        if yontemler <= {Method.CALISTIRMA, Method.HAFIZA, Method.KALIP, Method.SINIR}:
            return ("Very sure: the result was computed and checked by my verifier (or follows from a rule that is "
                    "always true). It isn't a guess.")
        return ("Fairly sure, but not certain: I used a learned method or combined facts instead of computing "
                "directly. If you want certainty, ask me to compute it.")

    def _bilgi_en(self, n: BilgiSor) -> Yanit:
        if self.belgeler is not None:
            try:
                bulgular = self.belgeler.ara(n.konu, en_cok=3)
            except Exception:  # belge kütüphanesi konuşmayı bozmamalı
                bulgular = []
            if bulgular:
                satirlar = [f"In the documents you gave me, “{n.konu}” appears like this:"]
                satirlar += [f"- {b.cumle} ({b.belge}, paragraph {b.paragraf})" for b in bulgular]
                y = Yanit("\n".join(satirlar), n)
                y.bilgi = {"tur": n.tur, "konu": n.konu, "bulundu": True, "belge": True}
                return y
        y = Yanit(f"That's a factual question (“{n.konu}”). I answer those from sources, not from memory: my "
                  "Wikipedia index on this computer is Turkish only for now, and English Wikipedia is being added. "
                  "If you drop a document about it into the branch map, I can answer from that.", n)
        y.bilgi = {"tur": n.tur, "konu": n.konu, "bulundu": False}
        return y

    def _kod_en(self, n: KodIste) -> Yanit:
        if n.dil and n.dil != "Python":
            return Yanit(f"I don't know {n.dil} yet; so far I have only explored Python. I can solve the same "
                         "request in Python if you give input -> output examples.", n)
        if n.sorun and not n.ornekler:
            return Yanit("I read your examples but couldn't use them: some values are in a form I can't read. Use "
                         "whole numbers, decimals (2.5), lists of numbers, true/false or quoted text. I stopped instead "
                         "of guessing what they meant.", n)
        if not n.ornekler:
            return Yanit(
                "I understood this as a code request, but I can't write programs from a description yet, so I won't "
                "make one up.\n\n**What I can do now:** build a small Python function from input -> output examples, "
                "verify it by actually running it, and explain how I found it.\n\n**To move forward:** give me part "
                "of what you want as examples, e.g.\n```\nwrite a python function: 3 -> 9, 5 -> 25, -2 -> 4\n```\n"
                "Two inputs: `(3, 8) -> 11; (10, 4) -> 14`. Lists work too: `[1, 2, 3] -> 6, [] -> 0`.", n)
        if n.sorun:
            return Yanit("I read your examples but couldn't use them: one-input and two-input examples are mixed, "
                         "or there are too few (give at least three).", n)
        y = self._kod(n)
        kod = (y.bilgi or {}).get("kod")
        if (y.bilgi or {}).get("bulundu") and kod:
            y.metin = ("Here is a function built from your examples. I ran it on every example and it returns the "
                       f"expected output:\n```python\n{kod.rstrip()}\n```\n(How I found it is explained in Turkish: ask "
                       "“nasıl buldun”.)")
        else:
            y.metin = ("I couldn't find a function that fits all of your examples. More or clearer examples may help; "
                       "here is what I tried, in Turkish:\n\n" + y.metin)
        return y

    def _madde_dene(self, metin: str) -> Yanit:
        try:
            return self.soyle(metin)
        except Exception as e:  # tek madde raporu bozmamalı
            return Yanit(f"hata: {e}", Anlamadim(metin, f"hata: {type(e).__name__}"))

    def _istek_bitir(self, sonuc: str) -> None:
        """Bekleyen isteği kapatır ve (hafıza diskteyse) ne anlaşıldığını, nasıl düzeltildiğini kaydeder:
        bu kayıtlar anlama modelinin en değerli eğitim verisidir ve yalnızca bu bilgisayarda kalır."""
        a, self.bekleyen_istek = self.bekleyen_istek, None
        if self.anlama_klasoru is None or a is None:
            return
        kayit = {**self._istek_kaydi, "son": a.json(), "sonuc": sonuc}
        try:
            self.anlama_klasoru.mkdir(parents=True, exist_ok=True)
            with (self.anlama_klasoru / "istekler.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(kayit, ensure_ascii=False) + "\n")
        except OSError:
            pass  # kayıt yardımcıdır; konuşmayı bozmamalı

    def _soz_yaz(self, metin: str, y: Yanit) -> None:
        """Cevabı söz modeline yazdırır; bekçiden geçmezse kalıp cevap kalır."""
        assert self.soz is not None
        try:
            yazi = self.soz.yaz(self.gecmis[-4:], metin, self.son_icerik, y.kalip)
            self.son_soz_nedeni = "" if yazi else (self.soz.son_neden or "bilinmeyen")
        except Exception as e:  # model hatası konuşmayı bozmamalı
            yazi, self.son_soz_nedeni = None, f"model hatası: {e}"
        if yazi:
            y.metin, y.yazan = yazi, "model"
        self.yazan_sayac[y.yazan] += 1

    def _icerik(self, y: Yanit) -> dict[str, Any]:
        """Cevabın dayandığı olgular, yapılandırılmış olarak.

        Söz modeli cevabı bu içerikten kendi cümleleriyle kuracak; söz bekçisi, modelin yazdığı her
        sayının burada (ya da kullanıcının cümlesinde) bulunmasını isteyecek. Kalıp cevabın kendisi
        ayrıca saklanır (öğretme modunda ``dal_cevabi``); içerik ondan bağımsız okunabilir olmalı.
        """
        ic: dict[str, Any] = {"niyet": self.son_anlama.get("niyet"), "anlayan": y.anlayan,
                              "hesap_acik": self.hesap_acik}
        if isinstance(y.niyet, Anlamadim):
            ic["anlamadim"] = y.niyet.neden or "neden belirtilmedi"
        if y.cevaplar:
            ic["cevaplar"] = [_cevap_icerigi(c) for c in y.cevaplar[:EN_COK_CEVAP_ICERIK]]
            if len(y.cevaplar) > EN_COK_CEVAP_ICERIK:
                ic["cevap_sayisi"] = len(y.cevaplar)
        if self.son is not None:
            ic["son_hesap"] = {"soru": _soru_metni(self.son.soru), "deger": _sayi(self.son.deger),
                               **({"kaynak": self.son.kaynak} if self.son.kaynak else {})}
        if self.durum.kullanici_islemleri:
            ic["kullanici_islemleri"] = sorted(self.durum.kullanici_islemleri)
        if y.plan is not None:
            ic["aciklama"] = y.plan.json()
        if y.bilgi is not None:
            ic["bilgi"] = y.bilgi
        ic["olgu_sayisi"] = sum(1 for b in self.store.region(REGION)
                                if b.kind is BranchKind.OLGU and b.state in USABLE_STATES)
        return ic

    def _kod_yanit(self, metin: str, n: KodIste | KodAcikla) -> Yanit:
        """Kod cevabı kısaltılmaz. Söz modeli **alıntı yuvalı** ise (sürüm 2) cevabı kendi cümleleriyle
        yeniden yazabilir: kod parçaları, adlar ve hata adları yuvalarda kilitli olduğu için model
        onları yalnızca kopyalar; bekçi kod bloklarının ve hata adlarının atlanmadığını denetler.
        Eski (sürüm 1) söz modelinde kod cevapları kalıptan verilir: kodun tek harfi değişse program değişir."""
        y = self._kod(n)
        self.son_niyet = n
        if isinstance(n, KodAcikla) and n.kaynak:
            self.son_kod = n.kaynak
        y.anlayan = "kurallar"
        y.kalip = y.metin
        self.son_anlama = {"anlayan": "kurallar", "niyet": self._niyet_kaydi(n)}
        self.son_tam = ""
        self.son_icerik = {}
        alintili = self.soz is not None and getattr(getattr(self.soz, "kod", None), "alinti", False)
        self.son_soz_kapali = not alintili
        if alintili:
            self._soz_yaz(metin, y)
        self.gecmis = [*self.gecmis[-7:], (metin, y.metin)]
        return y

    def _kod(self, n: KodIste | KodAcikla) -> Yanit:
        if isinstance(n, KodAcikla):
            return self._kod_acikla(n)
        ornek_bicimi = ("Örnekleri girdi -> çıktı biçiminde yaz, en az üç tane:\n"
                        "```\npython'da şunu yaz: 3 -> 9, 5 -> 25, -2 -> 4\n```\n"
                        "İki girdili için parantez: `(3, 8) -> 11; (10, 4) -> 14`. Liste de olur: "
                        "`[1, 2, 3] -> 6, [] -> 0`. Sonuç doğru/yanlış da olabilir: `4 -> doğru, 7 -> yanlış`.")
        if n.dil and n.dil != "Python":
            return Yanit(f"{n.dil} henüz öğrendiğim bir dil değil. Şimdilik yalnızca Python'u keşfettim "
                         "(yapı taşlarının anlamını Python'da kendim deneyerek buldum). Aynı isteği Python için "
                         f"çözebilirim; {n.dil} sıradaki dillerden biri.\n\n" + ornek_bicimi, n)
        if n.sorun and not n.ornekler:  # örnek vardı ama okunamadı (ör. ondalıklı sayı): sessizce geçme
            return Yanit(f"Örneklerini okudum ama kullanamadım: {n.sorun}.", n)
        if not n.ornekler:
            return Yanit(
                "Bunu kod isteği olarak anladım ama cümlende ne yapılacağını bulamadım, o yüzden uydurmayacağım.\n\n"
                "**Şu an yapabildiğim:** “listedeki çift sayıların toplamını bulan program yaz” gibi bildiğim "
                "sözcüklerle kurulmuş cümlelerden program yazmak; verdiğin girdi → çıktı örneklerinden küçük bir Python fonksiyonu "
                "kurmak, gerçek Python'da çalıştırarak doğrulamak ve nasıl bulduğumu satır satır açıklamak.\n\n"
                "**Henüz yapamadığım:** kullanıcıdan girdi okuyan, menüsü ve ekranı olan tam bir program; "
                "anlamını bilmediğim bir sözcük geçen cümleden program yazmak.\n\n"
                "**Bana örnekle öğretebilirsin:** bir programı adıyla ve örnekleriyle anlatırsan onu kurar, "
                "doğrular ve adıyla hatırlarım. Ör.\n"
                "```\nhesap makinesi şu demek: (3, +, 4) -> 7, (10, +, 5) -> 15, (9, -, 5) -> 4, (10, -, 3) -> 7, "
                "(6, *, 2) -> 12, (3, *, 5) -> 15\n```\n"
                "Her işlem için en az iki örnek ver. Sonra “bana hesap makinesi yap” dediğinde öğrendiğim programı "
                "yazarım; “hesap makinesi programına üs alma ekle: (2, ^, 3) -> 8, (3, ^, 2) -> 9, (2, ^, 5) -> 32” diye "
                "genişletebilirsin.\n\n" + ornek_bicimi, n)
        if n.sorun:
            return Yanit(f"Örneklerini okudum ama kullanamadım: {n.sorun}.\n\n" + ornek_bicimi, n)
        from dal.kod.istek import coz_istek

        c = coz_istek(n.ornekler)
        self.son_program = {"tur": "istek", "ornekler": list(n.ornekler), "cozum": c}
        y = Yanit(c.aciklama, n)
        y.bilgi = {"kod": c.kod, "bulundu": bool(c.bulundu and c.dogrulandi), "zayif": c.zayif is not None}
        return y

    def _kod_acikla(self, n: KodAcikla) -> Yanit:
        from dal.kod.acikla import kavram_acikla, kodu_acikla

        if n.ad:
            m = kavram_acikla(n.ad)
            return Yanit(m or f"`{n.ad}` yapısını atlasımda bulamadım; tahmin etmeyeceğim.", n)
        try:
            k = kodu_acikla(n.kaynak)
            return Yanit(k.metin if n.ayrintili else k.ozet, n)
        except SyntaxError as e:
            return Yanit(f"Bu kod Python olarak ayrıştırılamıyor ({e.lineno}. satır: {e.msg}).", n)

    def _bilgi(self, n: BilgiSor) -> Yanit:
        from dal.bilgi.cevap import cevapla
        from dal.bilgi.soru import BilgiSorusu

        belge = self._belgelerde(n.konu)
        if self.bilgi is None and belge:
            y = Yanit(belge, n)
            y.bilgi = {"tur": n.tur, "konu": n.konu, "bulundu": True, "belge": True}
            return y
        if self.bilgi is None:
            y = Yanit(f"Bu bir bilgi sorusu ({n.konu}). Bilgi sorularını ezberimden değil, Vikipedi dizininde "
                      "arayıp kaynağıyla cevaplıyorum; ama bu bilgisayarda dizin kurulu değil. İstersen: "
                      "“python -m dal.bilgi dizin --derlem <derlem klasörü>” ile kurabilirsin.", n)
            y.bilgi = {"tur": n.tur, "konu": n.konu, "dizin": False}
            return y
        c = cevapla(BilgiSorusu(n.tur, n.konu, "", n.alternatifler), self.bilgi)
        if belge and not c.bulundu:
            y = Yanit(belge, n)
            y.bilgi = {"tur": n.tur, "konu": n.konu, "bulundu": True, "belge": True}
            return y
        y = Yanit(c.metin() + (f"\n\n{belge}" if belge else ""), n)
        y.bilgi = {"tur": n.tur, "konu": n.konu, "bulundu": c.bulundu, "cevap": c.cevap,
                   "kanitlar": [{"cumle": k.cumle, "madde": k.baslik} for k in c.kanitlar],
                   "celiski": bool(c.celiski), **({"neden": c.neden} if not c.bulundu else {})}
        return y

    def _formulden(self, metin: str) -> Yanit | None:
        """Belgelerden öğrenilmiş (kitabın örneğiyle doğrulanmış) bir formülle ilgili soru: formülü ya da hesabı
        kaynağıyla verir (dal.bilgi.formul_cevap). İlgili değilse None."""
        try:
            ogrenilenler = self.belgeler.ogrenilenler()
            if not any(o["tur"] == "formul" for o in ogrenilenler):
                return None
            from dal.bilgi.formul_cevap import cevapla

            cevap = cevapla(metin, ogrenilenler, self.dil)
        except Exception:  # belge kütüphanesi konuşmayı bozmamalı
            return None
        if cevap is None:
            return None
        return self._duz_yanit(metin, cevap, "belgeden öğrenilmiş formül")

    def _belgelerde(self, konu: str) -> str:
        """Kullanıcının bıraktığı belgelerde konunun geçtiği cümleler, belge adı ve paragraf numarasıyla."""
        if self.belgeler is None:
            return ""
        try:
            bulgular = self.belgeler.ara(konu, en_cok=3)
        except Exception:  # belge kütüphanesi konuşmayı bozmamalı
            return ""
        if not bulgular:
            return ""
        satirlar = [f"Bıraktığın belgelerde “{konu}” şöyle geçiyor:"]
        satirlar += [f"• {b.cumle} ({b.belge}, paragraf {b.paragraf})" for b in bulgular]
        return "\n".join(satirlar)

    def _niyet_kaydi(self, niyet: Niyet) -> Any:
        from dal.dil.sema import niyet_json
        try:
            return niyet_json(niyet, onceki=self.durum.son_deger)
        except Exception:  # kayıt yardımcı bilgidir; konuşmayı asla bozmamalı
            return {"niyet": type(niyet).__name__}

    def _kaydet_cumle(self, metin: str, niyet: Niyet, anlayan: str) -> None:
        import json

        from dal.dil.sema import niyet_json
        assert self.kayit is not None
        self.kayit.parent.mkdir(parents=True, exist_ok=True)
        row = {"metin": metin, "zaman": time.strftime("%Y-%m-%dT%H:%M:%S"), "anlayan": anlayan,
               "tahmin": niyet_json(niyet, onceki=self.durum.son_deger)}
        with self.kayit.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    def _niyet_metni(self, n: Niyet) -> str:
        if isinstance(n, Hesap):
            return _ifade_text(n.ifade) if n.ifade else fmt_question(n.op, n.a, n.b)
        if isinstance(n, Iddia):
            return f"{fmt_question(n.op, n.a, n.b)} = {fmt_number(n.deger)} diyorsun"
        if isinstance(n, Duzeltme):
            return "son cevabım yanlış" + (f", doğrusu {fmt_number(n.deger)}" if n.deger is not None else "")
        if isinstance(n, Kip):
            return "hesap " + ("açık" if n.hesap else "kapalı")
        return type(n).__name__

    def _only_number(self, metin: str) -> Any:
        from dal.dil.anlama import tokenize
        toks = [t for t in tokenize(metin) if t.kind != "word" or t.text not in ("o", "cevap", "sonuc")]
        nums = [t for t in toks if t.kind == "num"]
        if len(nums) == 1 and all(t.kind in ("num", "word") for t in toks) and len(toks) <= 3:
            return nums[0].value
        return None

    def _isle(self, n: Niyet) -> Yanit:
        if isinstance(n, BilgiSor):
            return self._bilgi(n)
        if isinstance(n, KodIste | KodAcikla):
            return self._kod(n)
        if isinstance(n, Hesap):
            return self._hesap(n)
        if isinstance(n, Kip):
            self._set_hesap(n.hesap)
            msg = ("Tamam, artık hesap yapmadan yalnızca bildiklerimle cevaplayacağım. Bilmediğimde "
                   "“bilmiyorum” diyeceğim." if not n.hesap else
                   "Tamam, gerektiğinde hesaplayabilirim; hesapladığımı da hafızama yazarım.")
            if n.sonra is not None:
                y = self._hesap(n.sonra)
                y.metin = msg + "\n" + y.metin
                y.niyet = n
                return y
            return Yanit(msg, n)
        if isinstance(n, Acikla):
            if n.soru is not None:
                first = self._hesap(n.soru)
                return Yanit(first.metin + "\n" + self._aciklama(), n, first.cevaplar)
            if not self._son_hesap_mi():
                return self._onceki_ayrinti_yanit()
            if self.son_zincir:
                return Yanit(f"Bunu {len(self.son_zincir)} adımda yaptım; her adımı ayrı anlayıp ayrı doğruladım, her "
                             "adım bir öncekinin sonucuyla başladı:\n" + "\n".join(self.son_zincir)
                             + "\nSon adım: " + self._aciklama(), n)
            return Yanit(self._aciklama(), n)
        if isinstance(n, Guven):
            if n.soru is not None:
                first = self._hesap(n.soru)
                return Yanit(first.metin + "\n" + self._guven(), n, first.cevaplar)
            return Yanit(self._guven(), n)
        if isinstance(n, Koken):
            return Yanit(self._koken(), n)
        if isinstance(n, Iddia):
            return self._iddia(n)
        if isinstance(n, Duzeltme):
            return self._duzeltme(n)
        if isinstance(n, Onay):
            return self._onay(n)
        if isinstance(n, Icat):
            return self._icat(n)
        if isinstance(n, Genelle):
            return self._genelle(n)
        if isinstance(n, Unut):
            return self._unut(n)
        if isinstance(n, Yetenek):
            return Yanit(self._yetenek(), n)
        if isinstance(n, Kimsin):
            from dal import URUN_ADI

            return Yanit(
                f"Ben {URUN_ADI}. Bilgimi açık “dallar” hâlinde tutuyorum: her bilginin nerede geçerli olduğu, "
                "kaç kez doğrulandığı ve nereden geldiği kayıtlı. Hesap yaparım ve hesapladığımı hatırlarım, "
                "bildiklerimden yöntem çıkarırım, bilgi sorularını kaynaktan cevaplarım. Emin olmadığımda "
                "söylerim; bilmediğimi uydurmam. Bu bilgisayarda çalışıyorum, konuştuklarımız dışarı çıkmaz.", n)
        if isinstance(n, Selam):
            ad = self.kullanici.ad
            return Yanit(f"Merhaba{' ' + ad if ad else ''}! Bana hesap sorabilir, nasıl bulduğumu ya da ne kadar "
                         "emin olduğumu sorabilirsin. Kendi işlemini de öğretebilirsin: “3 # 4 = 15” gibi.", n)
        if isinstance(n, Tesekkur):
            return Yanit("Rica ederim.", n)
        if isinstance(n, Veda):
            return Yanit("Görüşürüz. Öğrendiklerimi hafızamda tutuyorum.", n, bitti=True)
        return self._anlamadim(n)

    # ------------------------------------------------------------ hesap
    def _hesap(self, h: Hesap) -> Yanit:
        if _is_user_op(h.op):
            return self._kullanici_hesap(h)
        if h.ifade:
            try:
                ex = self.pipeline.solve_expression(h.ifade, REGION)
            except (ExpressionError, RecursionError):
                return Yanit(f"“{h.ifade}” ifadesini çözemedim.", h)
            steps = ex.steps
            value = ex.value
            self._kaydet(h, value, steps)
            if value is None:
                y = Yanit(self._neden_yok(steps[-1] if steps else None, _ifade_text(h.ifade)), h, steps)
                if _ifade_text(h.ifade) != _ifade_tam(h.ifade):
                    y.uzun = self._neden_yok(steps[-1] if steps else None, _ifade_tam(h.ifade))
                return y
            y = Yanit(f"{_ifade_text(h.ifade)} = {fmt_number(value)}{self._etiket(steps)}", h, steps)
            if _ifade_text(h.ifade) != _ifade_tam(h.ifade):
                y.uzun = f"{_ifade_tam(h.ifade)} = {fmt_number(value)}{self._etiket(steps)}"
            return y
        ans = self.pipeline.solve(Question(REGION, h.op, (h.a, h.b)))
        self._kaydet(h, ans.value, [ans])
        q = fmt_question(h.op, h.a, h.b)
        if ans.value is None:
            return Yanit(self._neden_yok(ans, q), h, [ans])
        return Yanit(f"{q} = {fmt_number(ans.value)}{self._etiket([ans])}", h, [ans])

    def _kaydet(self, h: Hesap, value: Any, steps: list[Answer], **kw: Any) -> None:
        self.son = _Son(h, value, steps, **kw)
        if value is not None:
            self.durum.son_deger = value

    def _etiket(self, steps: list[Answer]) -> str:
        methods = {a.method for a in steps}
        if not steps:
            return ""
        if methods <= {Method.HAFIZA, Method.KALIP}:
            return "  (hafızadan)"
        if Method.CALISTIRMA in methods:
            if any(any(t.step in ("deneme", "kalıp denemesi") or t.step.startswith("yöntem")
                       for t in a.trace) for a in steps):
                return "  (hesapladım; yöntemimin tahminini de sınadım)"
            return "  (hesapladım ve hafızama yazdım)"
        if Method.YONTEM in methods:
            return "  (bildiğim bir yöntemle, hesap yapmadan)"
        if Method.BIRLESIM in methods:
            return "  (yakın olgulardan birleştirerek)"
        return ""

    def _neden_yok(self, ans: Answer | None, q: str) -> str:
        if ans is None:
            return f"{q}: cevap veremedim."
        if ans.method is Method.SINIR:
            why = next((t.detail for t in ans.trace if t.step == "sınır"), "tanımsız")
            return f"{q} tanımsız: {why.split(' (')[0]}."
        if ans.method is Method.BILMIYORUM:
            if not self.hesap_acik:
                pending = self._unproven_method(ans.question.op)
                if pending is not None:
                    return (f"{q}: bilmiyorum. Bu işlem için {self._yontem_adi(pending)} var "
                            f"ama henüz yeterince sınanmadı ({pending.evidence.exact} doğru sonuç); hesap kapalıyken "
                            "ona güvenmiyorum. Hesaba izin verirsen önce sınarım.")
                return (f"{q}: bilmiyorum. Hafızamda yok, bu soruya uyan bir yöntemim de yok; "
                        "hesap yapmam da şu an kapalı.")
            return f"{q}: bilmiyorum."
        if ans.question.op == "^" and len(ans.question.args) == 2:
            a, b = ans.question.args
            if abs(a) > 1 and b > 0 and b * math.log10(abs(a)) > 308.5:
                return (f"{q}: sonuç yaklaşık {int(b * math.log10(abs(a))) + 1} basamaklı; sayı sınırımı "
                        "(yaklaşık 10^308) aştığı için hesaplamıyorum.")
        return f"{q}: sonuç tanımsız çıktı."

    # ------------------------------------------------------------ açıklama
    def _aciklama(self) -> str:
        if self.son is None:
            return "Henüz bir şey hesaplamadım; açıklayacak bir cevap yok."
        s = self.son
        if _is_user_op(s.soru.op):
            return self._kullanici_aciklama(s)
        if len(s.cevaplar) <= 1:
            return "\n".join(self._bir_aciklama(a, multi=False) for a in s.cevaplar)
        # Aynı yolla bulunan adımlar tek cümlede birleşir: 157 adımda 157 kez aynı cümle yazılmaz.
        gruplar: dict[str, list[str]] = {}
        for a in s.cevaplar:
            gruplar.setdefault(self._bir_aciklama(a, multi=False),
                               []).append(f"{fmt_question(a.question.op, *a.question.args)} = {fmt_number(a.value)}")
        lines = []
        if len(s.cevaplar) > 6:
            from dal.dil.aciklama import uzun_ifade_ozeti

            lines.append(f"Bu {len(s.cevaplar)} adımlı bir hesaptı. " + "; ".join(uzun_ifade_ozeti(s.cevaplar)) + ".")
        for metin, adimlar in sorted(gruplar.items(), key=lambda kv: -len(kv[1])):
            if len(adimlar) == 1:
                bas = adimlar[0]
            elif len(adimlar) <= 3:
                bas = ", ".join(adimlar)
            else:
                bas = f"{len(adimlar)} adım ({adimlar[0]}, {adimlar[1]} … {adimlar[-1]})"
            lines.append(f"• {bas}: {metin}")
        return "\n".join(lines)

    def _bir_aciklama(self, a: Answer, multi: bool) -> str:
        q = fmt_question(a.question.op, *a.question.args)
        head = f"• {q} = {fmt_number(a.value)}: " if multi else ""
        trace = {t.step: t for t in a.trace}
        if a.method is Method.HAFIZA:
            fact = self._branch(a, BranchKind.OLGU)
            used = f" Bu olgu şimdiye kadar {fact.evidence.uses} kez kullanıldı." if fact else ""
            origin = PROVENANCE_TEXT.get(fact.provenance, "") if fact else ""
            return (f"{head}Hesap yapmadım: bu sonuç hafızamda vardı, {origin} okudum.{used}").replace(
                "vardı, ", "vardı; ")
        if a.method is Method.KALIP:
            swap = next((t for t in a.trace if t.step == "kural" and t.detail.startswith("değişme")), None)
            if swap is not None:
                x, y = a.question.args
                return (f"{head}Hesap yapmadım: {fmt_question(a.question.op, y, x)} sonucunu biliyordum; "
                        f"değişme kuralına göre (a {OP_TEXT[a.question.op]} b = b {OP_TEXT[a.question.op]} a) "
                        "sıra sonucu değiştirmez.")
            k = self._branch(a, BranchKind.KALIP)
            name = k.knowledge.get("name", "") if k else ""
            return f"{head}Genel bir kalıptan: «{name}». Hesap yapmadım."
        if a.method is Method.YONTEM:
            rule = self._branch(a, BranchKind.KURAL)
            steps = [t.detail for t in a.trace if t.step == "yöntem adımı"]
            desc = self._yontem_tarifi(rule) if rule else "bildiğim bir yöntemle"
            more = ""
            if steps and len(steps) <= 6 and rule is not None and rule.knowledge.get("rule") == "basamak":
                more = "\n  " + "\n  ".join(steps)
            return (f"{head}Hesap yapmadım: soruyu {desc} rakam tablosundaki küçük olgulara indirdim. "
                    f"{self._kanit_cumlesi(rule)}{more}") if rule else f"{head}Bildiğim bir yöntemle."
        if a.method is Method.BIRLESIM:
            d = next((t.detail for t in a.trace if t.step.startswith("birleş")), "")
            return f"{head}Yakın olgulardan birleştirerek: {d}."
        if a.method is Method.SINIR:
            return f"{head}Bu soru tanımsız; bir sınır kuralı engelledi: {trace['sınır'].detail}."
        if a.method is Method.BILMIYORUM:
            return (f"{head}Cevap veremedim: hafızamda yoktu, bildiğim hiçbir yöntem bu soruya uymadı ve "
                    "hesap yapmam kapalıydı.")
        if a.method is Method.CALISTIRMA:
            trial = next((t for t in a.trace if t.step in ("deneme", "kalıp denemesi")), None)
            if trial is not None:
                rule = self._branch(a, BranchKind.KURAL, ids=trial.branch_ids)
                desc = self._yontem_tarifi(rule) if rule else "bir yöntemle"
                verdict = "tuttu" if "→ kesin" in trial.detail else "tutmadı"
                state = trial.detail.split("kural ")[-1].split(";")[0] if "kural " in trial.detail else ""
                return (f"{head}Önce {desc} tahmin ettim, sonra doğrulayıcıyla hesaplayıp karşılaştırdım: "
                        f"tahmin {verdict}. Bu yöntemin durumu: {state.replace('→', 'iken') + ' oldu'}."
                        if state else f"{head}Önce {desc} tahmin ettim, sonra hesapla karşılaştırdım: "
                        f"tahmin {verdict}.")
            return (f"{head}Hafızamda yoktu ve bu soruya uyan güvenilir bir yöntemim yoktu; o yüzden "
                    "doğrulayıcıyla doğrudan hesapladım ve sonucu hafızama yazdım. Bir dahakine hesap "
                    "yapmadan cevaplarım.")
        return head + "; ".join(f"{t.step}: {t.detail}" for t in a.trace)

    def _unproven_method(self, op: str) -> Branch | None:
        for r in self.store.of_kind(REGION, BranchKind.KURAL):
            kn = r.knowledge
            if kn.get("op") == op and kn.get("rule") in ("basamak", "plan", "program") \
                    and r.state not in (State.YASAK, State.ARSIV) and not self.pipeline._trusted(r.id):
                return r
        return None

    def _yontem_adi(self, rule: Branch) -> str:
        """Yöntemin adı (yalın): "kendi icat ettiğim çıkarma yöntemi"."""
        return self._yontem_tarifi(rule).split(" (")[0].removesuffix("yöntemiyle").removesuffix("planıyla") \
            + ("yöntemi" if rule.knowledge.get("rule") != "plan" else "planı")

    def _yontem_tarifi(self, rule: Branch) -> str:
        kn = rule.knowledge
        op = OP_NAMES.get(kn.get("op", ""), kn.get("op", ""))
        origin = "kendi icat ettiğim" if rule.provenance is Provenance.KESFEDILDI else \
            "bana verilen" if rule.provenance is Provenance.TOHUM else "öğrendiğim"
        if kn.get("rule") == "program":
            from dal.invent import library, program_text
            prog = program_text(kn["program"], library(self.store, kn.get("kutuphane", rule.region)))
            return f"{origin} {op} yöntemiyle ({prog})"
        if kn.get("rule") == "plan":
            return f"{origin} {op} planıyla ({kn['split']}/{kn['shift']}/{kn['combine']})"
        return f"{origin} basamak basamak {op} yöntemiyle"

    def _kanit_cumlesi(self, rule: Branch | None) -> str:
        if rule is None:
            return ""
        ev = rule.evidence
        return (f"Bu yöntem şimdiye kadar {ev.exact} kez doğru, {ev.wrong} kez yanlış çıktı; "
                f"durumu “{rule.state.value}”.")

    def _branch(self, a: Answer, kind: BranchKind, ids: Sequence[str] | None = None) -> Branch | None:
        pool = list(ids) if ids is not None else [i for t in a.trace for i in t.branch_ids]
        for bid in pool:
            if bid in self.store:
                b = self.store.get(bid)
                if b.kind is kind:
                    return b
        return None

    # ------------------------------------------------------------ güven ve köken
    def _guven(self) -> str:
        if self.son is None:
            return "Henüz bir cevap vermedim."
        s = self.son
        if _is_user_op(s.soru.op):
            return self._kullanici_guven(s)
        if s.deger is None:
            return "Bir cevap vermedim; emin olacağım bir şey yok."
        parts = []
        for a in s.cevaplar:
            if a.method is Method.CALISTIRMA:
                parts.append("doğrudan hesapladım, bu kesin")
            elif a.method is Method.HAFIZA:
                fact = self._branch(a, BranchKind.OLGU)
                if fact and fact.provenance is Provenance.HESAPLANDI:
                    parts.append("hafızamdaki olgu doğrulayıcıyla hesaplanmıştı, kesin")
                else:
                    parts.append("hafızamdaki temel bir olgu, kesin")
            elif a.method is Method.KALIP:
                parts.append("genel bir kalıp, kesin")
            elif a.method in (Method.YONTEM, Method.BIRLESIM):
                rule = self._branch(a, BranchKind.KURAL)
                if rule is None:
                    parts.append("bir yöntemle buldum")
                    continue
                lo, _ = rule.evidence.interval()
                parts.append(f"yöntemim {rule.evidence.exact} kez doğru, {rule.evidence.wrong} kez yanlış "
                             f"çıktı (durumu “{rule.state.value}”; doğruluk oranı için alt sınır %{lo * 100:.0f})")
        uniq = list(dict.fromkeys(parts))
        if len(uniq) == 1:
            return f"Eminim: {uniq[0]}."
        return "Adım adım: " + "; ".join(uniq) + "."

    def _koken(self) -> str:
        if self.son is None or not self.son.cevaplar:
            if self.son is not None and self.son.kaynak_dal and self.son.kaynak_dal in self.store:
                src = self.store.get(self.son.kaynak_dal)
                return f"Bunu {PROVENANCE_TEXT.get(src.provenance, '')} biliyorum."
            return "Henüz bir cevap vermedim."
        out = []
        for a in self.son.cevaplar:
            b: Branch | None = None
            for kind in (BranchKind.KURAL, BranchKind.OLGU, BranchKind.KALIP):
                b = self._branch(a, kind)
                if b is not None:
                    break
            if a.method is Method.CALISTIRMA and not any(t.step in ("deneme",) for t in a.trace):
                out.append("hafızamda yoktu; doğrulayıcıyla şimdi hesapladım")
            elif b is not None:
                out.append(PROVENANCE_TEXT.get(b.provenance, b.provenance.value))
        return "Bunu " + "; ".join(dict.fromkeys(out)) + " biliyorum." if out else "Kaynağını bulamadım."

    # ------------------------------------------------------------ iddia ve düzeltme
    def _iddia(self, n: Iddia) -> Yanit:
        if _is_user_op(n.op):
            return self._ogren(n)
        q = Question(REGION, n.op, (n.a, n.b))
        true = self.verifier.run(q).value
        text = fmt_question(n.op, n.a, n.b)
        if true is None:
            return Yanit(f"{text} tanımsız; {fmt_number(n.deger)} olamaz.", n)
        if self.verifier.compare(n.deger, true, q).outcome is Outcome.KESIN:
            self.pipeline.learner.remember(self.store, q, true)
            return Yanit(f"Evet, doğru: {text} = {fmt_number(true)}. (Doğrulayıcıyla kontrol ettim.)", n)
        return Yanit(f"Bence değil: {text} = {fmt_number(true)}. Doğrulayıcıyla hesapladım; "
                     f"{fmt_number(n.deger)} çıkmıyor.", n)

    def _duzeltme(self, n: Duzeltme) -> Yanit:
        s = self.son
        if s is None:
            return Yanit("Neyin yanlış olduğunu anlayamadım; henüz bir cevap vermedim.", n)
        if _is_user_op(s.soru.op):
            if n.deger is None:
                self.bekleyen = (s.soru.op, s.soru.a, s.soru.b)
                return Yanit(f"Peki, {fmt_question(s.soru.op, s.soru.a, s.soru.b)} kaç olmalı?", n)
            return self._ogren(Iddia(s.soru.op, s.soru.a, s.soru.b, n.deger), duzeltme=True)
        if s.soru.ifade or not s.cevaplar:
            return Yanit("Çok adımlı cevapları düzeltmeyi şimdilik adım adım yapamıyorum; hangi "
                         "işlemin yanlış olduğunu tek tek sorarsan kontrol ederim.", n)
        a = s.cevaplar[-1]
        q = a.question
        true = self.verifier.run(q).value
        text = fmt_question(q.op, *q.args)
        mine_ok = self.verifier.compare(a.value, true, q).outcome is Outcome.KESIN if a.value is not None else False
        if mine_ok:
            if n.deger is not None:
                return Yanit(f"Tekrar hesapladım: {text} = {fmt_number(true)}. Benim cevabım doğru görünüyor; "
                             f"{fmt_number(n.deger)} çıkmıyor.", n)
            return Yanit(f"Tekrar hesapladım: {text} = {fmt_number(true)}. Cevabım doğru görünüyor.", n)
        # Gerçekten yanlışım: sorumluyu bul, onar. Yöntemle bulunduysa, yöntemin kullandığı küçük
        # olgular cevabın izinde değil: yöntemi aynı soruya yeniden uygulayıp kullandıklarını öğreniyoruz.
        used = tuple(i for t in a.trace for i in t.branch_ids)
        rule = self._branch(a, BranchKind.KURAL)
        if rule is not None and a.method is Method.YONTEM:
            got = self.pipeline.method_value(rule, *q.args)
            if not isinstance(got, str):
                used = (*used, *got[1].used)
        before = {i: self._fact_text(i) for i in dict.fromkeys(used)
                  if i in self.store and self.store.get(i).kind is BranchKind.OLGU}
        culprits = self.pipeline.diagnose(used)
        marked: list[str] = []
        for bad in culprits:
            marked += self.store.invalidate(bad)
        if not culprits and rule is not None:
            self.store.record(rule.id, Outcome.YANLIS, self.pipeline.cfg.lifecycle)
        self.pipeline.learner.remember(self.store, q, true)
        self._kaydet(s.soru, true, [])
        who = "Haklısın" if n.deger is None or n.deger == true else "Yanlışmışım ama"
        bad = ", ".join(before.get(c, "") for c in culprits)
        fix = (f" Hata yöntemde değil, hafızamdaki bozuk bir olgudaydı ({bad}); onardım ve ona dayanan "
               f"{len(marked)} dalı şüpheli işaretledim, onlar yeniden sınanana kadar güvenmeyeceğim."
               if culprits else
               (f" Hatayı yapan yöntemi cezalandırdım (durumu “{self.store.get(rule.id).state.value}”)."
                if rule is not None else ""))
        extra = "" if n.deger is None or n.deger == true else f" Doğrusu {fmt_number(n.deger)} da değil."
        return Yanit(f"{who}: {text} = {fmt_number(true)}.{extra}{fix} Doğrusunu hafızama yazdım.", n)

    def _fact_text(self, bid: str) -> str:
        b = self.store.get(bid)
        kn = b.knowledge
        return f"{fmt_question(kn['op'], *kn['args'])} = {fmt_number(kn['result'])} olarak kayıtlıydı"

    def _onay(self, n: Onay) -> Yanit:
        s = self.son
        if s is not None and s.tahmin is not None and _is_user_op(s.soru.op):
            kid, formula = s.tahmin
            self._user_fact(s.soru.op, s.soru.a, s.soru.b, s.deger)
            state = self.store.record(kid, Outcome.KESIN, self.pipeline.cfg.lifecycle)
            ok = self.store.get(kid).evidence.exact
            s.tahmin = None
            if ok >= USER_TRUST:
                return Yanit(f"Güzel. “{s.soru.op}” için {_formula_text(formula)} kuralını {ok} kez doğruladın; "
                             f"artık tahmin demeden kullanacağım (durumu “{state.value}”).", n)
            return Yanit(f"Güzel, kaydettim. Kural {ok} kez doğrulandı; {USER_TRUST - ok} onay daha "
                         "gelirse tahmin demeden kullanacağım.", n)
        return Yanit("Sevindim.", n)

    # ------------------------------------------------------------ kullanıcı işlemleri
    def _user_ops(self) -> set[str]:
        return {b.knowledge["op"] for b in self.store.region(REGION)
                if b.kind is BranchKind.OLGU and _is_user_op(b.knowledge.get("op", ""))}

    def _user_facts(self, op: str) -> list[Branch]:
        return [b for b in self.store.region(REGION)
                if b.kind is BranchKind.OLGU and b.knowledge.get("op") == op and b.state in USABLE_STATES]

    def _user_fact(self, op: str, a: Any, b: Any, value: Any) -> Branch:
        old = self.store.fact(REGION, op, (a, b))
        if old is not None and old.state in USABLE_STATES and old.knowledge["result"] != value:
            self.store.set_state(old.id, State.YASAK)  # kullanıcı kendi olgusunu düzeltti
        br = Branch.create(REGION, BranchKind.OLGU, {"op": op, "args": [a, b], "result": value},
                           provenance=Provenance.KULLANICI, state=State.ETKIN, evidence=Evidence(exact=1))
        if br.id in self.store and self.store.get(br.id).state is not State.ETKIN:
            self.store.set_state(br.id, State.ETKIN)
        self.durum.kullanici_islemleri.add(op)
        return self.store.ensure(br)

    def _rules(self, op: str) -> list[Branch]:
        return [k for k in self.store.of_kind(REGION, BranchKind.KALIP)
                if k.knowledge.get("op") == op and "formula" in k.knowledge
                and k.state not in (State.YASAK, State.ARSIV)]

    def _kullanici_hesap(self, h: Hesap) -> Yanit:
        q = fmt_question(h.op, h.a, h.b)
        fact = self.store.fact(REGION, h.op, (h.a, h.b))
        if fact is not None and fact.state in USABLE_STATES:
            self._kaydet(h, fact.knowledge["result"], [], kaynak="olgu", kaynak_dal=fact.id)
            self.store.record_use(fact.id, 0.0, 0.0)
            return Yanit(f"{q} = {fmt_number(fact.knowledge['result'])}  (bana öğrettiğin olgu)", h)
        from dal.pipeline.pipeline import _formula_value
        for k in self._rules(h.op):
            ctx = Pipeline.context(Question(REGION, h.op, (h.a, h.b)))
            if not k.is_open(ctx).open:
                continue
            v = _formula_value(k.knowledge["formula"], ctx)
            if v is None:
                continue
            f = k.knowledge["formula"]
            if k.evidence.exact >= USER_TRUST and not k.evidence.wrong:
                self._kaydet(h, v, [], kaynak="kural", kaynak_dal=k.id)
                return Yanit(f"{q} = {fmt_number(v)}  (öğrettiklerinden çıkardığım {_formula_text(f)} "
                             "kuralıyla)", h)
            self._kaydet(h, v, [], tahmin=(k.id, f), kaynak="tahmin", kaynak_dal=k.id)
            return Yanit(f"Tahminim: {q} = {fmt_number(v)}. ({_formula_text(f)} kuralına göre; bu kural henüz "
                         f"{k.evidence.exact} kez doğrulandı.) Doğru mu?", h)
        self.bekleyen = (h.op, h.a, h.b)
        self._kaydet(h, None, [])
        n = len(self._user_facts(h.op))
        known = f" “{h.op}” için bildiğim {n} olgu var ama bundan bir kural çıkaramadım." if n else ""
        return Yanit(f"{q}: bilmiyorum.{known} Kaç eder? Söylersen öğrenirim.", h)

    def _ogren(self, n: Iddia, duzeltme: bool = False) -> Yanit:
        self.bekleyen = None
        s = self.son
        prefix = ""
        if s is not None and s.tahmin is not None and (s.soru.op, s.soru.a, s.soru.b) == (n.op, n.a, n.b):
            kid, formula = s.tahmin
            if s.deger == n.deger:
                self._user_fact(n.op, n.a, n.b, n.deger)
                self.store.record(kid, Outcome.KESIN, self.pipeline.cfg.lifecycle)
                s.tahmin = None
                return Yanit(f"Tahminim tuttu: {fmt_question(n.op, n.a, n.b)} = {fmt_number(n.deger)}.", n)
            self.store.set_state(kid, State.YASAK)
            prefix = f"Demek ki {_formula_text(formula)} kuralım yanlışmış; bıraktım. "
            s.tahmin = None
        elif duzeltme and s is not None and s.kaynak in ("olgu", "kural") and s.kaynak_dal in self.store:
            b = self.store.get(s.kaynak_dal)
            if b.kind is BranchKind.KALIP:
                self.store.set_state(b.id, State.YASAK)
                prefix = f"Demek ki {_formula_text(b.knowledge['formula'])} kuralım yanlışmış; bıraktım. "
        # Yeni olgu yürürlükteki bir kurala uymuyorsa o kural yasaklanır
        from dal.pipeline.pipeline import _formula_value
        ctx = Pipeline.context(Question(REGION, n.op, (n.a, n.b)))
        for k in self._rules(n.op):
            if k.is_open(ctx).open:
                v = _formula_value(k.knowledge["formula"], ctx)
                if v is not None and v != n.deger:
                    self.store.set_state(k.id, State.YASAK)
                    prefix += f"Bu olgu {_formula_text(k.knowledge['formula'])} kuralına uymuyor; o kuralı bıraktım. "
                elif v == n.deger:
                    self.store.record(k.id, Outcome.KESIN, self.pipeline.cfg.lifecycle)
        self._user_fact(n.op, n.a, n.b, n.deger)
        count = len(self._user_facts(n.op))
        msg = f"{prefix}Tamam, öğrendim: {fmt_question(n.op, n.a, n.b)} = {fmt_number(n.deger)}. " \
              f"(“{n.op}” için bildiğim {count} olgu var.)"
        self._kaydet(Hesap(n.op, n.a, n.b), n.deger, [], kaynak="olgu")
        if count >= 5 and not self._rules(n.op):
            g = self._genelle(Genelle(n.op), quiet=True)
            if g is not None:
                msg += "\n" + g.metin
        return Yanit(msg, n)

    def _genelle(self, n: Genelle, quiet: bool = False) -> Yanit:
        from dal.learn.synthesis import synthesize_pieces
        op = n.op or (sorted(self.durum.kullanici_islemleri)[-1] if self.durum.kullanici_islemleri else "")
        if not op:
            return Yanit("Genelleyecek bir şey yok: bana henüz kendi işlemini öğretmedin "
                         "(örnek: “3 # 4 = 15”).", n)
        facts = self._user_facts(op)
        pts = [({"a": f.knowledge["args"][0], "b": f.knowledge["args"][1], "a_tam": True, "b_tam": True},
                float(f.knowledge["result"])) for f in facts
               if all(isinstance(x, int) for x in f.knowledge["args"])]
        distinct = min((len({p[0][v] for p in pts}) for v in ("a", "b")), default=0)
        if len(pts) < 4 or distinct < 2:
            return Yanit(f"“{op}” için kural çıkarmaya yetecek olgu yok ({len(pts)} olgu; en az 4 ve her iki "
                         "sayıda farklı değerler gerekiyor).", n)
        pieces = synthesize_pieces(pts, ("a", "b"), min_cover=2)
        if not pieces:
            if quiet:
                return None  # type: ignore[return-value]
            return Yanit(f"“{op}” için öğrettiklerinin hepsini açıklayan basit bir kural bulamadım "
                         "(toplama, çıkarma ve çarpmayla kurulabilen kurallara bakıyorum).", n)
        made = []
        for p in pieces:
            k = Branch.create(REGION, BranchKind.KALIP, {"op": op, "name": f"{op}: {p.formula}", "formula": p.formula},
                              [p.condition] if p.condition else [], provenance=Provenance.SOYUTLANDI,
                              state=State.ADAY, extra={"kullanici_islemi": True})
            made.append(self.store.ensure(k))
        text = " ve ".join(_formula_text(p.formula) + (f" ({p.condition} iken)" if p.condition else "")
                           for p in pieces)
        test = self._test_pair(op, facts)
        msg = f"Öğrettiklerinden bir kural çıkardım: a {op} b = {text}."
        if test is not None:
            ta, tb = test
            from dal.pipeline.pipeline import _formula_value
            ctx = Pipeline.context(Question(REGION, op, (ta, tb)))
            pick = next((m for m in made if m.is_open(ctx).open), None)
            v = _formula_value(pick.knowledge["formula"], ctx) if pick else None
            if pick is not None and v is not None:
                msg += f" Doğruysa {fmt_question(op, ta, tb)} = {fmt_number(v)} olmalı. Doğru mu?"
                self._kaydet(Hesap(op, ta, tb), v, [], tahmin=(pick.id, pick.knowledge["formula"]),
                             kaynak="tahmin", kaynak_dal=pick.id)
        return Yanit(msg, n)

    def _test_pair(self, op: str, facts: list[Branch]) -> tuple[int, int] | None:
        seen = {tuple(f.knowledge["args"]) for f in facts}
        for a in range(3, 10):
            for b in range(2, 10):
                if (a, b) not in seen and a != b:
                    return a, b
        return None

    def _kullanici_aciklama(self, s: _Son) -> str:
        op = s.soru.op
        if s.kaynak == "olgu":
            return "Hesap yapmadım: bunu bana sen öğrettin; hafızamdan okudum."
        if s.kaynak in ("kural", "tahmin") and s.kaynak_dal in self.store:
            k = self.store.get(s.kaynak_dal)
            n = len(self._user_facts(op))
            how = (f"“{op}” için öğrettiğin {n} olgunun hepsini açıklayan en basit kuralı aradım: "
                   f"{_formula_text(k.knowledge['formula'])}.")
            if s.kaynak == "tahmin":
                return how + f" Bu kural henüz {k.evidence.exact} kez doğrulandı; o yüzden “tahmin” dedim."
            return how + f" Sen bunu {k.evidence.exact} kez doğruladın."
        return f"“{op}” için bir cevabım yoktu."

    def _kullanici_guven(self, s: _Son) -> str:
        if s.kaynak == "olgu":
            return "Eminim: bunu bana sen söyledin."
        if s.kaynak_dal in self.store:
            k = self.store.get(s.kaynak_dal)
            return (f"Kural {k.evidence.exact} kez doğrulandı, {k.evidence.wrong} kez yanlış çıktı. "
                    + ("Yeterince eminim." if k.evidence.exact >= USER_TRUST else "Henüz emin değilim; "
                       "bu bir tahmin."))
        return "Bir cevap vermedim."

    # ------------------------------------------------------------ icat, unut, yetenek
    def _icat(self, n: Icat) -> Yanit:
        from dal.invent import invent, library, program_text
        existing = {r.knowledge["op"] for r in self.store.of_kind(REGION, BranchKind.KURAL)
                    if r.knowledge.get("rule") == "program" and r.state is not State.ARSIV}
        todo = "".join(op for op in "+-*/" if op not in existing)
        if not todo:
            return Yanit("Toplama, çıkarma ve çarpma için yöntemlerimi zaten icat ettim; bölme için "
                         "hâlâ bir yöntemim yok.", n)
        if not self.hesap_acik:
            return Yanit("Yöntem icat etmek için örnekleri doğrulayıcıyla sınamam gerekiyor; hesap şu an kapalı.", n)
        t0 = time.perf_counter()

        def probe(op: str, r: Any) -> tuple[int, int]:
            if op == "/":
                b = r.randint(2, 99)
                return b * r.randint(10, 999), b
            return r.randint(10, 9999), r.randint(10, 9999)

        rep = invent(self.pipeline, todo, region=REGION, probe=probe)
        secs = time.perf_counter() - t0
        lib = library(self.store, REGION)
        lines = [f"{len(rep.rounds)} turda, {rep.oracle_calls} doğrulayıcı çağrısıyla ({secs:.1f} sn):"]
        for op in todo:
            if op in rep.programs:
                prog = program_text(self.store.get(rep.programs[op]).knowledge["program"], lib)
                lines.append(f"• {OP_NAMES[op]}: buldum — {prog}")
            else:
                lines.append(f"• {OP_NAMES[op]}: bulamadım")
        lines.append("Bulduğum yöntemler “aday”; birkaç soruda doğru çıkınca hesap yapmadan kullanacağım.")
        return Yanit("\n".join(lines), n)

    def _unut(self, n: Unut) -> Yanit:
        s = self.son
        if s is None:
            return Yanit("Neyi unutacağımı bilmiyorum; henüz bir cevap vermedim.", n)
        targets: list[str] = []
        if s.kaynak_dal:
            targets.append(s.kaynak_dal)
        for a in s.cevaplar:
            q = a.question
            f = self.store.fact(q.region, q.op, tuple(q.args))
            if f is not None:
                targets.append(f.id)
        targets = [t for t in dict.fromkeys(targets) if t in self.store
                   and self.store.get(t).kind in (BranchKind.OLGU, BranchKind.KALIP)]
        if not targets:
            return Yanit("Bu cevap hafızamdaki bir olguya dayanmıyor; unutacak bir şey yok.", n)
        for t in targets:
            self.store.set_state(t, State.ARSIV)
        what = fmt_question(s.soru.op, s.soru.a, s.soru.b) if not s.soru.ifade else _ifade_text(s.soru.ifade)
        return Yanit(f"Tamam, {what} ile ilgili {len(targets)} bilgiyi arşive kaldırdım; artık kullanmayacağım.", n)

    # ------------------------------------------------------------ "daha detaylı açıkla"
    def _son_hesap_mi(self) -> bool:
        """Son cevap bir hesap (ya da onun açıklaması, güveni, düzeltmesi) mıydı?"""
        hesap_ailesi = (Hesap, Acikla, Guven, Koken, Iddia, Duzeltme, Onay, Icat, Genelle)
        return self.son is not None and (self.son_niyet is None or isinstance(self.son_niyet, hesap_ailesi))

    def _onceki_ayrinti(self, metin: str) -> Yanit:
        if isinstance(self.son_niyet, (KodAcikla, KodIste)) and self.son_kod:
            return self._kod_yanit(metin, KodAcikla(self.son_kod, "", True))
        y = self._onceki_ayrinti_yanit()  # son_niyet değişmez: bir daha istenirse aynı konu daha derin açılır
        return self._ayrinti_kaydet(metin, y)

    def _konulu_ayrinti(self, metin: str, k: str) -> Yanit:
        # konu değiştiyse önceki bağlam tekrar sayılmaz ("dallar"dan sonra "senin sisteminden bahsediyorum")
        if (k == "kimsin" and self._baglam != "kimsin") or (k == "yetenek" and self._baglam not in ("yetenek", "menu")):
            self._baglam = None
        if k == "yetenek":
            self.son_niyet = Yetenek()
        elif k == "kimsin":
            self.son_niyet = Kimsin()
        else:
            from dal.dil.ayrinti import bolum_ayrinti

            if self._baglam == k:
                return self._onceki_ayrinti(metin)
            y = Yanit(bolum_ayrinti(k), Yetenek())
            self.son_niyet, self.son_ayrinti = Yetenek(), k
            return self._ayrinti_kaydet(metin, y)
        return self._onceki_ayrinti(metin)

    def _ayrinti_kaydet(self, metin: str, y: Yanit) -> Yanit:
        y.kalip = y.metin
        self.son_anlama = {"anlayan": "kurallar", "niyet": {"niyet": "ayrinti"}}
        self.son_icerik, self.son_tam, self.son_soz_kapali = {"ayrinti": self.son_ayrinti or ""}, "", True
        self.gecmis = [*self.gecmis[-7:], (metin, y.metin)]
        return y

    def _onceki_ayrinti_yanit(self) -> Yanit:
        from dal.dil.ayrinti import BOLUMLER, bolum_sonu, menu, yetenek_ayrinti

        n = self.son_niyet
        b = self._baglam
        if b in {x.anahtar for x in BOLUMLER}:  # bir bölümü açmıştım: aynısını yeniden yapıştırma
            self.son_ayrinti = b
            return Yanit(bolum_sonu(b or ""), n)
        if isinstance(n, Yetenek):
            if b in ("yetenek", "menu"):
                self.son_ayrinti = "menu"
                return Yanit(menu(), n)
            self.son_ayrinti = "yetenek"
            return Yanit(yetenek_ayrinti(), n)
        if isinstance(n, Kimsin):
            if b == "kimsin":
                self.son_ayrinti = "kimsin"
                return Yanit("Kendimi anlatırken bildiğim her şeyi az önce yazdım; aynısını tekrar etmeyeyim. "
                             "Bunlardan birini daha derin anlatabilirim: kanıtı nasıl tuttuğum (“nasıl buldun”, "
                             "“emin misin”), bilgilerimi nereden aldığım (“bilgi soruları nasıl çalışıyor”) ya da "
                             "neleri yapabildiğim (“ne yapabildiğini açıkla”).", n)
            self.son_ayrinti = "kimsin"
            return Yanit(self._kimsin_ayrinti(), n)
        if isinstance(n, BilgiSor):
            return Yanit(self._bilgi_ayrinti(n), n)
        if isinstance(n, (KodAcikla, KodIste)):
            return Yanit("Son cevabım bir Python cevabıydı. Satır satır anlatmamı istersen kodu ``` içinde "
                         "yeniden ver ve “ayrıntılı açıkla” de; örnekten kurduğum bir programı açmamı istersen "
                         "örnekleri yeniden yazman yeter.", n)
        if n is None:
            return Yanit("Henüz açıklayabileceğim bir cevabım yok. Bir şey sor; sonra “nasıl buldun?” ya da "
                         "“daha detaylı açıkla” diyebilirsin. Ne sorabileceğini görmek için: “ne yapabiliyorsun?”",
                         Acikla(None))
        return Yanit("Son cevabımda bildiğim her şeyi yazmıştım; onu daha fazla açamıyorum. Hangi kısmını merak "
                     "ediyorsun? O kısmı ayrıca sorarsan ona göre cevap veririm.", Acikla(None))

    def _kimsin_ayrinti(self) -> str:
        from dal import URUN_ADI

        return (f"{URUN_ADI} olarak üç şeye dikkat ederim. Birincisi kanıt: söylediğim her şeyin bir dayanağı "
                "vardır (hesapladım, doğruladım, şu kaynakta yazıyor); dayanak yoksa “bilmiyorum” derim. İkincisi "
                "şeffaflık: bildiğim her şey bir daldır; Dallar kısmında hepsini, nereden geldiklerini ve kaç kez "
                "doğrulandıklarını görebilir, yanlış olanı silebilirsin. Üçüncüsü gizlilik: bu bilgisayarda "
                "çalışırım, konuştuklarımız dışarı çıkmaz. Başka bir yapay zekânın ürettiği metinle "
                "eğitilmedim; bilgim insanların yazdığı, lisansı uygun kaynaklardan ve kendi doğruladıklarımdan "
                "gelir.")

    def _bilgi_ayrinti(self, n: BilgiSor) -> str:
        if self.bilgi is None:
            return (f"“{n.konu}” bir bilgi sorusuydu. Bilgi sorularını ezberimden cevaplamam: bu bilgisayardaki "
                    "Vikipedi dizininde ararım, bulduğum cümleyi kaynağıyla gösteririm. Dizin şu an kurulu değil; "
                    "kurmak için önce Vikipedi dökümünü indirip “python -m dal.bilgi dizin” komutunu çalıştırmak "
                    "gerekiyor. O zamana kadar İnternetli sohbet penceresinde Vikipedi'ye kaynağıyla bakabilirim.")
        return (f"“{n.konu}” sorusunu bu bilgisayardaki Vikipedi dizininde aradım. Cevapta gösterdiğim cümle "
                "maddeden olduğu gibi alınmış bir alıntıdır; kendi sözlerimle değiştirmem, çünkü değiştirirsem "
                "kanıt olmaktan çıkar. Maddenin adı ve adresi cevabın altında. Daha fazlası için maddenin "
                "kendisine bakmanı öneririm; dizinde bulamadığım bir ayrıntıyı uydurmam.")

    def _yetenek(self) -> str:
        facts: dict[str, int] = {}
        for b in self.store.region(REGION):
            if b.kind is BranchKind.OLGU and b.state in USABLE_STATES:
                facts[b.knowledge["op"]] = facts.get(b.knowledge["op"], 0) + 1
        methods = []
        for r in self.store.of_kind(REGION, BranchKind.KURAL):
            kn = r.knowledge
            if kn.get("rule") in ("basamak", "plan", "program") and r.state in USABLE_STATES:
                methods.append(f"{OP_NAMES.get(kn['op'], kn['op'])} ({'kendi icadım' if r.provenance is Provenance.KESFEDILDI else 'verilen'}, "
                               f"{r.evidence.exact} doğru / {r.evidence.wrong} yanlış)")
        user = sorted(self.durum.kullanici_islemleri)
        lines = ["Şunları yapabilirim:",
                 "• Dört işlem ve üs: “12 artı 7”, “1000'den 1 çıkar”, “48'i 6'ya böl”, “(3+4)*5”, "
                 "“9'un karesi”, “bunu 3 ile çarp”. Sayıları yazıyla da yazabilirsin.",
                 "• Adım adım hesap: “47'yi 36 ile çarpıp 12 ekle, sonra 4'e böl”.",
                 "• Cevabımı açıklarım: “nasıl buldun?”, “emin misin?”, “nereden biliyorsun?”.",
                 "• Yanlışsam söyle: “yanlış, 56 olmalı”. Kontrol eder, haklıysan hatamı onarırım.",
                 "• Kendi işlemini öğret: “3 # 4 = 15”. Yeterince örnekten kural çıkarırım.",
                 "• “hesap yapmadan cevapla”: yalnızca bildiklerimle cevaplarım.",
                 "• “kendi yöntemini bul”: toplama, çıkarma, çarpma yöntemlerini kendim icat ederim.",
                 "• Bilgi: “fotosentez nedir”; kaynağıyla cevaplarım.",
                 "• Python: “python'da şunu yaz: 3 -> 9, 5 -> 25” (örnekten kurar, doğrularım); "
                 "“split ne yapar”; kodu ``` içinde verip “açıkla”.",
                 "",
                 f"Hafızamda {sum(facts.values())} olgu var" + (f"; yöntemlerim: {', '.join(methods)}" if methods
                                                               else "; henüz yöntemim yok") + "."]
        if user:
            lines.append(f"Bana öğrettiğin işlemler: {', '.join(user)}.")
        lines.append(f"Hesap yapmam şu an {'açık' if self.hesap_acik else 'kapalı'}.")
        return "\n".join(lines)

    def _anlamadim(self, n: Anlamadim) -> Yanit:
        why = f" ({n.neden})" if n.neden else ""
        return Yanit(f"Bunu anlayamadım{why}. Şimdilik hesap soruları, bilgi soruları, örnekten Python "
                     "fonksiyonu kurma ve cevaplarım hakkındaki soruları anlıyorum. Örnek: “on iki çarpı yedi kaç?”, "
                     "“fotosentez nedir”, “python'da şunu yaz: 3 -> 9, 5 -> 25”, “ne yapabiliyorsun?”", n)


def _ayrintili(metin: str) -> bool:
    """"ayrıntılı açıkla", "satır satır anlat", "detaylı" → uzun anlatım."""
    from dal.dil.metin import fold

    f = fold(metin.split("```")[0].split("\n")[0])
    return any(k in f for k in ("ayrinti", "satir satir", "detay", "uzun uzun"))


def _sayi(v: Any) -> str:
    return fmt_number(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v)


def _soru_metni(h: Any) -> str:
    """Hesap ya da Question → "12 * 7" gibi kısa yazı."""
    ifade = getattr(h, "ifade", None)
    if ifade:
        return str(ifade) if len(str(ifade)) <= 120 else _ifade_text(str(ifade))
    op = getattr(h, "op", "?")
    args = getattr(h, "args", None)
    if args is None:
        args = (getattr(h, "a", "?"), getattr(h, "b", "?"))
    if len(args) == 2:
        return f"{_sayi(args[0])} {op} {_sayi(args[1])}"
    return f"{op}({', '.join(_sayi(a) for a in args)})"


def _cevap_icerigi(c: Answer) -> dict[str, Any]:
    d: dict[str, Any] = {"soru": _soru_metni(c.question), "deger": _sayi(c.value), "yontem": str(c.method),
                         "kesin": c.exact, "hesaplandi": c.computed}
    if c.trace:
        d["iz"] = [f"{t.step}: {t.detail}" for t in c.trace[:12]]
    return d


def _is_user_op(op: str) -> bool:
    return bool(op) and op in USER_OP_SYMBOLS


def _ifade_text(ifade: str) -> str:
    """İfadenin okunur yazımı; çok uzunsa başı ve sonu, arada kaç terim olduğu."""
    from dal.dil.ozet import _satir_ici

    tam = _ifade_tam(ifade)
    if len(tam) <= 120:
        return tam
    terim = len(re.findall(r"\d+(?:\.\d+)?", ifade))
    kisa = _satir_ici(tam)[0]  # tekrarları çıktı bütçesiyle aynı biçimde sıkıştır
    if len(kisa) > 120:
        kisa = f"{kisa[:60].rstrip()} … {kisa[-30:].lstrip()}"
    return f"{kisa} ({terim} terim)"


def _ifade_tam(ifade: str) -> str:
    out = ifade
    for sym, t in OP_TEXT.items():
        out = out.replace(sym, f" {t} ") if sym != "-" else out
    out = out.replace("-", " − ").replace("(  − ", "(−")
    return " ".join(out.split()).replace("( ", "(").replace(" )", ")")


def _formula_text(f: str) -> str:
    return f.replace("*", "×").replace(" - ", " − ")
