"""Dal'ın yerel arayüzü: tarayıcıda açılan sohbet ekranı, ama hiçbir şey bilgisayardan çıkmaz.

    python -m dal.arayuz

* Sunucu yalnızca ``127.0.0.1`` adresini dinler: aynı ağdaki başka bir cihaz bile bağlanamaz.
* Sayfa dışarıdan hiçbir şey yüklemez (yazı tipi, betik, görsel yok); internet kapalıyken de çalışır.
* Başka bir sitenin tarayıcı üzerinden Dal'a istek göndermesi engellenir: ``Host`` ve ``Origin``
  başlıkları denetlenir, her oturumun rastgele bir anahtarı vardır.
* Konuşma geçmişi (yan paneldeki liste) yalnızca bu bilgisayarda, ``~/.dal/konusmalar`` altında
  her konuşma bir dosya olarak tutulur; ``--gecici`` ile hiç yazılmaz. Silinen konuşmanın dosyası silinir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dal (kök), arayuz.dallar, arayuz.pencere, ayarlar, bilesenler,
        bilgi.belgeler, bilgi.dizin, dil.anlama, dil.anlama_karsilastir, dil.anlama_sinavi,
        dil.anlayicilar, dil.hatira, dil.ingilizce, dil.sohbet, dongu.__main__, dongu.kuyruk,
        internet.bilgi, internet.getir, internet.yardimci, katki, kod.acikla, kullanici,
        ozellikler, tampon, tampon.istemci, tampon.katman, tampon.kurallar, topluluk
    Kullananlar: arayuz.__main__
"""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import secrets
import sys
import tempfile
import threading
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import resources
from pathlib import Path
from typing import Any, ClassVar, cast

ADRES = "127.0.0.1"
PORT = 8642
_KIMLIK = re.compile(r"^[0-9a-z-]{8,40}$")


class Konusmalar:
    """Konuşma geçmişi: her konuşma bir JSON dosyası. ``klasor`` None ise yalnızca bellekte (geçici)."""

    def __init__(self, klasor: Path | None) -> None:
        from dal.dil.hatira import Hatiralar

        self.klasor = klasor
        self.bellek: dict[str, dict[str, Any]] = {}
        if klasor is not None:
            klasor.mkdir(parents=True, exist_ok=True)
        self.hatira = Hatiralar(klasor / "dizin.sqlite" if klasor is not None else None)
        if klasor is not None:
            if self.hatira.sayi() or sum(1 for _ in klasor.glob("*.json")) > 300:  # arka planda: açılış beklemez
                threading.Thread(target=self._esitle, daemon=True).start()
            else:
                self._esitle()

    def _esitle(self) -> None:
        import sqlite3

        assert self.klasor is not None
        with contextlib.suppress(sqlite3.Error):  # kapanışta yarıda kalabilir; sonraki açılışta sürer
            self.hatira.esitle(self.klasor)

    def _yol(self, kid: str) -> Path | None:
        if self.klasor is None or not _KIMLIK.match(kid):
            return None
        return self.klasor / f"{kid}.json"

    def yeni_kimlik(self) -> str:
        return time.strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3)

    def oku(self, kid: str) -> dict[str, Any] | None:
        if kid in self.bellek:
            return self.bellek[kid]
        yol = self._yol(kid)
        if yol is None or not yol.exists():
            return None
        # kilitsiz okunur (yazma geçici dosya + yer değiştirme ile yapılır); Windows'ta yer değiştirmenin tam
        # o anına denk gelirse dosya kısa bir an açılamayabilir: birkaç kez dener
        for deneme in range(5):
            try:
                k: dict[str, Any] = json.loads(yol.read_text(encoding="utf-8"))
                return k
            except (OSError, json.JSONDecodeError):
                if deneme == 4:
                    raise
                time.sleep(0.05)
        return None

    def yaz(self, k: dict[str, Any]) -> None:
        yol = self._yol(k["id"])
        if yol is None:
            self.bellek[k["id"]] = k
            self.hatira.ekle(k)
            return
        gecici = yol.with_suffix(".yaziliyor")
        with gecici.open("w", encoding="utf-8") as f:
            f.write(json.dumps(k, ensure_ascii=False))
            f.flush()
            os.fsync(f.fileno())  # elektrik kesilirse yerine geçen dosya boş kalmasın
        gecici.replace(yol)
        from dal.dil.hatira import dosya_damgasi

        self.hatira.ekle(k, dosya_damgasi(yol))

    def liste(self, ara: str = "") -> list[dict[str, Any]]:
        """En yeni 300 konuşma; ``ara`` verilirse bütün konuşmalarda aranır. Dosyalar tek tek açılmaz: dizinden gelir."""
        return self.hatira.liste(ara)

    def sil(self, kid: str) -> bool:
        self.bellek.pop(kid, None)
        yol = self._yol(kid)
        var = yol is not None and yol.exists()
        if yol is not None and var:
            yol.unlink()
        self.hatira.sil(kid)
        return var


class _Dal:
    """Dal'ı tek bir kilidin arkasında tutar (Dal aynı anda tek cümleyle konuşur) ve açık konuşmayı izler."""

    def __init__(self, args: argparse.Namespace) -> None:
        from dal.bilgi.dizin import bilgi_hazirla
        from dal.dil.anlayicilar import hazirla, soz_hazirla
        from dal.dil.sohbet import Dal

        anlayicilar, a = hazirla(args.anlama_modeli)
        soz, s = soz_hazirla(args.soz_modeli, args.soz_cihaz)
        bilgi, b = bilgi_hazirla(args.bilgi)
        hafiza = None
        if not args.gecici:
            Path(args.hafiza).parent.mkdir(parents=True, exist_ok=True)
            hafiza = args.hafiza

        from dal.bilgi.belgeler import Belgeler

        self.belgeler = Belgeler(":memory:" if args.gecici else
                                 (getattr(args, "belgeler", "") or Path.home() / ".dal" / "belgeler" / "belgeler.sqlite"))
        threading.Thread(target=self.eski_belgelerden_ogren, daemon=True).start()

        self._anlayicilar, self._soz, self._durum_satirlari = anlayicilar, soz, (a, s)
        self._ilk_modeller = (anlayicilar, soz)
        self._topluluk_etkin: dict[str, dict[str, Any]] = {}  # rol → etkin topluluk modelinin kaydı

        from dal.kullanici import KullaniciBilgisi

        self.kullanici = KullaniciBilgisi(Path(hafiza).parent / "kullanici.json" if hafiza else None)

        def kur() -> Dal:
            return Dal(hafiza, anlayicilar=self._anlayicilar, soz=self._soz, bilgi=bilgi, belgeler=self.belgeler,
                       kullanici=self.kullanici, hatiralar=self.konusmalar.hatira)

        self.kur = kur
        klasor = None if args.gecici else Path(getattr(args, "konusmalar", "") or Path.home() / ".dal" / "konusmalar")
        self.konusmalar = Konusmalar(klasor)
        self.acik: dict[str, Any] | None = None  # açık konuşma; ilk mesajla oluşur
        from dal.dil.anlama_sinavi import Sinav

        self._ayarlar: dict[str, Any] = {}
        self.ayar_yolu = None if args.gecici else Path(hafiza).parent / "ayarlar.json" if hafiza else None
        # Ek bileşenler ve topluluk modelleri (dal.bilesenler, dal.topluluk)
        from dal.ayarlar import depolama
        from dal.bilesenler import Kurulum
        from dal.topluluk import ToplulukModelleri

        self.kurulum = Kurulum()
        self._bilesen_onbellek: tuple[float, str, list[dict[str, Any]]] | None = None
        if self.ayar_yolu is not None:
            self.topluluk = ToplulukModelleri(depolama(self.ayar_yolu)["modeller"] / "topluluk")
        else:
            self._gecici_topluluk = tempfile.TemporaryDirectory(prefix="arboris-topluluk-")
            self.topluluk = ToplulukModelleri(Path(self._gecici_topluluk.name))
        self.dal = self.kur()
        # Her kurulumda aynı olan hazır dallar (çarpım tablosu, temel kurallar): haritada kullanıcının kendi
        # dallarıyla karışmasın diye bilinir. Boş hafızayla kurulan bir Arboris'in dallarıdır.
        self.hazir_dallar = frozenset(Dal().store.ids())
        self.dongu_klasoru = (Path(hafiza).parent if hafiza else Path.home() / ".dal") / "dongu"
        self.sayfa_acildi = False  # pencere gerçekten açıldı mı? (``_pencerede_ac``)
        from dal.tampon.kurallar import Kurallar

        self.kurallar = Kurallar(Path(hafiza).parent / "tampon_kurallari.json" if hafiza else None)
        # yalnızca kullanıcı ayarlardan açarsa kullanılır (dal.tampon, 2. sınır)
        self.tarif_yolu = Path(hafiza).parent / "tampon_tarifleri.json" if hafiza else None
        self._son_kurallar: list[str] = []  # son cevabı anlamaya yarayan kurallar ("yanlış" denirse hata yazılır)
        from dal.internet.bilgi import WebBilgisi

        self.web = WebBilgisi(Path(hafiza).parent / "internet_ogrenilenler.json" if hafiza else None)
        self._internet_yeni = False  # bir sonraki yeni konuşma internetli pencere mi
        self.konusma_klasoru = klasor
        if args.gecici:
            self._gecici_anlama = tempfile.TemporaryDirectory(prefix="arboris-anlama-")
            self.sinav = Sinav(self._gecici_anlama.name)
        else:
            self.sinav = Sinav(Path(hafiza).parent / "anlama" if hafiza else None)
        self._anlayan: Any = None  # anlama sınavı için ayrı Dal (yalnızca anlar, yapmaz; öğretilen programları görür)
        def anlayan_kur() -> Dal:
            return Dal(None, anlayicilar=anlayicilar)

        self._anlayan_kur = anlayan_kur
        self._anlama_onbellek: dict[str, dict[str, Any]] = {}
        self._anlama_adlar: tuple[Any, ...] = ()
        self.anlama_kilit = threading.Lock()
        from dal.ozellikler import hatalar

        self.durum = [*(f"Özellik: {h}" for h in hatalar()), a, s, b, f"Hafıza: {hafiza}" if hafiza else "Hafıza: geçici (oturumla biter)",
                      f"Konuşma geçmişi: {klasor}" if klasor else "Konuşma geçmişi: tutulmuyor (geçici)"]
        if self.dal.karantina_notu:
            self.durum.insert(0, self.dal.karantina_notu)
            print(self.dal.karantina_notu)
        if self.dal.onarim_notu:
            self.durum.insert(0, self.dal.onarim_notu)
            print(self.dal.onarim_notu)
        self.onarim_notu = self.dal.onarim_notu  # ilk cevabın başında da söylenir: durum satırına kimse bakmayabilir
        self.kilit = threading.Lock()
        self._topluluk_yukle()
        if self._topluluk_etkin:
            self.dal = self.kur()

    def _ac(self, kid: str | None) -> None:
        """İstenen konuşmaya geçer. Eski bir konuşmaya dönülünce son birkaç tur bağlam olarak yüklenir;
        Dal'ın hafızası (öğrendikleri) zaten bütün konuşmalarda ortaktır."""
        if kid is None or (self.acik is not None and self.acik["id"] == kid):
            return
        k = self.konusmalar.oku(kid)
        if k is None:
            return
        self.dal = self.kur()
        m = k.get("mesajlar", [])
        ciftler = [(m[i]["metin"], m[i + 1]["metin"]) for i in range(0, len(m) - 1, 2)
                   if m[i]["rol"] == "ben" and m[i + 1]["rol"] == "o"]
        self.dal.gecmis = ciftler[-8:]
        self.dal.konusma.yukle(m)  # konuşmanın tamamı, kesmeden: baştakiler de aranabilsin
        self.acik = k

    # ---- tampon model (geçici sohbet katmanı; dal.tampon)
    def _tampon(self) -> Any:
        from dal.tampon.istemci import OllamaIstemci, model_sec
        from dal.tampon.katman import Tampon

        t = (self.ayar_oku().get("tampon") or {}) if self.ayar_yolu is not None else {}
        if not t.get("acik"):
            return None
        model = model_sec(t.get("model"))
        nesne: Any = getattr(self, "_tampon_nesne", None)
        if nesne is None or nesne.istemci.model != model:
            nesne = Tampon(OllamaIstemci(model=model, islemci=bool(t.get("islemci", True))))
            self._tampon_nesne: Any = nesne
        return nesne

    def tampon_durum(self) -> dict[str, Any]:
        from dal.tampon.istemci import OllamaIstemci, model_sec

        t = self.ayar_oku().get("tampon") or {}
        model = model_sec(t.get("model"))
        return {"acik": bool(t.get("acik")), "model": model, "kural_sayisi": len(self.kurallar.liste()),
                "tarif_sakla": bool(t.get("tarif_sakla")), "tarif_sayisi": len(self._tarifler()),
                **OllamaIstemci(model=model).durum()}

    def _tarifler(self) -> dict[str, Any]:
        """Saklanmış tampon tarifleri: kavram → tarif (kullanıcı saklamayı açtıysa dolar)."""
        try:
            v = json.loads(self.tarif_yolu.read_text(encoding="utf-8")) if self.tarif_yolu else {}
        except (OSError, ValueError):
            return {}
        return v if isinstance(v, dict) else {}

    def _tarif_yaz(self, tarifler: dict[str, Any]) -> None:
        if self.tarif_yolu is not None:
            gecici = self.tarif_yolu.with_suffix(".gecici")
            gecici.write_text(json.dumps(tarifler, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(gecici, self.tarif_yolu)

    def _tarifle_yaz(self, metin: str, kavram: str, tampon: Any) -> dict[str, Any] | None:
        """Arboris'in bilmediği bir şey istendi: ne olduğunu tampon tarif eder, programı Arboris kurar."""
        saklansin = bool(((self.ayar_oku().get("tampon") or {}) if self.ayar_yolu is not None else {}).get("tarif_sakla"))
        anahtar = " ".join(kavram.casefold().split())
        tarif = self._tarifler().get(anahtar) if saklansin else None
        sakli = isinstance(tarif, dict)
        if not sakli:
            tarif = tampon.tarif(kavram)
        if not tarif:
            return None
        yt = self.dal.tariften(metin, kavram, tarif)
        if yt is None:
            return None
        if saklansin and not sakli:
            self._tarif_yaz({**self._tarifler(), anahtar: {**tarif, "model": tampon.istemci.model}})
        return {"metin": yt.metin, "yazan": "", "bitti": yt.bitti, "kaynakli": False,
                "tampon": {"tarif": kavram, "sakli": sakli}}

    def tampon_ayarla(self, degisen: dict[str, Any]) -> dict[str, Any]:
        from dal.ayarlar import oku, yaz

        if degisen.get("kurallari_sil"):
            with self.kilit:
                silinen = self.kurallar.hepsini_sil()
                self._son_kurallar = []
            return {"tamam": True, "silinen": silinen, **self.tampon_durum()}
        if degisen.get("tarifleri_sil"):
            with self.kilit:
                silinen = len(self._tarifler())
                self._tarif_yaz({})
            return {"tamam": True, "silinen": silinen, **self.tampon_durum()}
        if self.ayar_yolu is None:
            return {"tamam": False, "hata": "geçici oturumda ayar kaydedilmez"}
        ayar = oku(self.ayar_yolu)
        t = dict(ayar.get("tampon") or {})
        if "tarif_sakla" in degisen:
            t["tarif_sakla"] = bool(degisen["tarif_sakla"])
        if "acik" in degisen:
            t["acik"] = bool(degisen["acik"])
        if isinstance(degisen.get("model"), str) and re.fullmatch(r"[\w.:/-]{1,80}", degisen["model"]):
            t["model"] = degisen["model"]
        ayar["tampon"] = t
        yaz(ayar, self.ayar_yolu)
        self._tampon_nesne = None
        return {"tamam": True, **self.tampon_durum()}

    def _cekirdek(self, istek: str) -> Any:
        """Tamponun çevirdiği isteği çekirdeğe sorar; çeviri Arboris'in kayıtlarına yazılmaz."""
        kayit, self.dal.kayit = self.dal.kayit, None
        try:
            return self.dal.soyle(istek)
        finally:
            self.dal.kayit = kayit

    def soyle(self, metin: str, kid: str | None = None, mod: str | None = None) -> dict[str, Any]:
        ipucu = ""
        return self._sohbet(metin, kid, ipucu)

    def _kaydet(self, metin: str, cevap: dict[str, Any], internetli: bool) -> dict[str, Any]:
        if self.acik is None:
            baslik = " ".join(metin.split())
            self.acik = {"id": self.konusmalar.yeni_kimlik(), "baslik": baslik[:48] + ("…" if len(baslik) > 48 else ""),
                         "olusturma": time.time(), "mesajlar": [], "internet": internetli}
        simdi = time.time()
        if self.onarim_notu:
            cevap = {**cevap, "metin": f"({self.onarim_notu})\n\n{cevap['metin']}"}
            self.onarim_notu = ""
        self.acik["mesajlar"] += [{"rol": "ben", "metin": metin, "zaman": simdi}, {"rol": "o", **cevap}]
        self.acik["guncel"] = simdi
        self.konusmalar.yaz(self.acik)
        return {**cevap, "konusma": self.acik["id"], "baslik": self.acik["baslik"]}

    def _sohbet(self, metin: str, kid: str | None, ipucu: str = "") -> dict[str, Any]:
        with self.kilit:
            self._ac(kid)
            y = self.dal.soyle(metin)
            cevap = {"metin": y.metin, "yazan": y.yazan if self.dal.soz is not None else "",
                     "kaynakli": bool(y.bilgi and y.bilgi.get("bulundu")), "bitti": y.bitti}
            if getattr(y.niyet, "neden", "") == "konuşma hafızası":
                cevap["hafiza"] = True
            if y.anlayan == "ozellik":
                cevap["ozellik"] = list(y.bilgi["ozellik"].baslik)
            tm = self._topluluk_etiketi(y)
            if tm:
                cevap["topluluk_modeli"] = tm
            if self.dal.son_olay:  # hesap sonucu: konuşma yeniden açılınca "ilk sonucu…" diye kullanılabilsin
                cevap["olay"] = self.dal.son_olay
            from dal.tampon.katman import anlamadi_mi, duzeltme_mi, sohbet_mi
            from dal.tampon.kurallar import aciklama

            def deneme(cumle: str) -> Any:
                yk = self._cekirdek(cumle)
                return None if anlamadi_mi(yk) else yk

            def anlatim(kurallar: list[dict[str, Any]]) -> list[list[str]]:
                return [[aciklama(k, "tr"), aciklama(k, "en")] for k in kurallar]

            # Bir önceki cevap öğrenilmiş kurallarla anlaşıldıysa ve kullanıcı "yanlış" diyorsa: kurallara hata
            # yazılır; hatası başarısına yetişen kural şüpheli olur ve kullanılmaz.
            son, self._son_kurallar = self._son_kurallar, []
            if son and duzeltme_mi(y, metin) and self.kurallar.yanlis(son):
                cevap["kural_yanlis"] = True
            anlamadi = anlamadi_mi(y)
            if anlamadi:  # tampondan önce: öğrenilmiş kurallarla Arboris kendisi anlayabiliyor mu?
                bulunan = self.kurallar.anla(metin, deneme)
                if bulunan is not None:
                    yk, yeni, kullanilan = bulunan
                    self._son_kurallar = [k["id"] for k in kullanilan]
                    anlamadi = False
                    cevap = {"metin": yk.metin, "yazan": "", "bitti": yk.bitti,
                             "kaynakli": bool(yk.bilgi and yk.bilgi.get("bulundu")),
                             "kural": {"anlama": yeni, "kurallar": anlatim(kullanilan)}}
            # İnternetten daha önce sınanarak öğrenilmiş bir tanım soruluyorsa (her pencerede, internetsiz).
            from dal.internet.yardimci import adim, ogrenilmisten

            internetli = bool(self.acik.get("internet")) if self.acik is not None else self._internet_yeni
            if anlamadi or "bilmiyorum" in str(cevap["metin"]):
                ogr = ogrenilmisten(metin, self.web)
                if ogr is not None:
                    cevap, anlamadi = ogr, False
            # İnternetli pencere: gerekiyorsa bilinen kaynaklara ya da kullanıcının verdiği adrese bağlanır.
            if internetli and "internet" not in cevap and not (y.bilgi or {}).get("etkilesim"):
                ic = adim(metin, y, self.web, self.belge_ekle, ogretim=self.dal.ogretim, tampon_al=self._tampon)
                if ic is not None:
                    cevap, anlamadi = ic, False
            if anlamadi and ipucu:  # "feneri aç" ve cihazda öyle bir parça yok: tampon "açtım" demesin
                cevap, anlamadi = {"metin": ipucu, "yazan": "", "kaynakli": False, "bitti": True}, False
            tampon = None
            try:
                tampon = self._tampon()
            except Exception:
                tampon = None
            if tampon is not None:
                from dal.dil.ingilizce import dil_tahmini
                from dal.tampon import YAZAN
                from dal.tampon.istemci import TamponHatasi

                kavram = str((y.bilgi or {}).get("tarif_konu", ""))
                if kavram and "internet" not in cevap:
                    try:
                        yok = "\n\n(Tampon modele de sordum; kullanabileceğim bir tarif veremedi.)"
                        cevap = self._tarifle_yaz(metin, kavram, tampon) or {**cevap, "metin": f"{cevap['metin']}{yok}"}
                    except TamponHatasi as e:
                        cevap["tampon_hata"] = str(e)
                elif y.bilgi is not None and len(y.bilgi.get("anlamlar", ())) > 1 and "internet" not in cevap:
                    try:
                        yazi = tampon.giydir(metin, y.bilgi["anlamlar"], dil_tahmini(metin))
                        if yazi:
                            bas = "Your own words:" if dil_tahmini(metin) == "en" else "Dayanağı, kendi cümlelerin:"
                            cevap = {**cevap, "metin": f"{yazi}\n\n{bas}\n{y.bilgi['kanit']}", "tampon": {"giydirdi": True}}
                    except TamponHatasi as e:
                        cevap["tampon_hata"] = str(e)
                elif (anlamadi or sohbet_mi(y)) and "internet" not in cevap:
                    gecmis = (self.acik or {}).get("mesajlar", [])
                    try:
                        if sohbet_mi(y):
                            t = {"tur": "sohbet", "metin": tampon.sohbet(metin, gecmis, dil_tahmini(metin))}
                        else:
                            t = tampon.cevapla(metin, gecmis, self._cekirdek, anlamadi_mi, dil_tahmini(metin))
                        if t["tur"] == "arboris":
                            yy = t["yanit"]
                            ogrenilen = self.kurallar.ogren(metin, t["istek"], yy, deneme, tampon.istemci.model)
                            self._son_kurallar = [k["id"] for k in ogrenilen]
                            cevap = {"metin": yy.metin, "yazan": "", "bitti": yy.bitti,
                                     "kaynakli": bool(yy.bilgi and yy.bilgi.get("bulundu")),
                                     "tampon": {"anlama": t["istek"], "ogrenilen": anlatim(ogrenilen)}}
                        else:
                            cevap = {"metin": t["metin"], "yazan": YAZAN, "kaynakli": False, "bitti": True}
                    except TamponHatasi as e:
                        cevap["tampon_hata"] = str(e)
            if anlamadi and cevap.get("yazan") != "tampon" and "tampon" not in cevap:
                from dal.dil.hatira import bildirim_mi
                from dal.dil.ingilizce import dil_tahmini

                if bildirim_mi(metin):  # "en sevdiğim renk yeşil": anlamını çözmedim ama yazılı duruyor, sorunca bulurum
                    cevap = {"metin": "I saved that in our conversation. If you ask, I'll show it with its date."
                             if dil_tahmini(metin) == "en" else
                             "Bunu konuşmamıza yazdım; sorarsan tarihiyle gösteririm.",
                             "yazan": "", "kaynakli": False, "bitti": True, "hafiza": True}
            return self._kaydet(metin, cevap, internetli)

    def ozellik_calistir(self, veri: dict[str, Any]) -> dict[str, Any]:
        """Bir özelliğin panelinden gelen iş (``dal.ozellikler``)."""
        from dal.ozellikler import calistir

        ic = veri.get("veri")
        with self.kilit:
            return calistir(str(veri.get("ad", "")), str(veri.get("islem", "")), ic if isinstance(ic, dict) else {},
                            self.dal, "en" if veri.get("dil") == "en" else "tr")

    def yeni(self, internet: bool = False) -> None:
        with self.kilit:
            self.dal = self.kur()
            self.acik = None
            self._internet_yeni = internet

    def getir(self, kid: str) -> dict[str, Any] | None:
        """Kilitsiz: Arboris bir mesajı işlerken (tampon modeli saniyeler sürebilir) eski bir konuşmayı açmak
        beklememeli. Okumak hiçbir şeyi değiştirmez; konuşmaya geçiş, o konuşmada mesaj yazılınca olur."""
        return self.konusmalar.oku(kid)

    def sil(self, kid: str) -> bool:
        with self.kilit:
            if self.acik is not None and self.acik["id"] == kid:
                self.dal, self.acik = self.kur(), None
            return self.konusmalar.sil(kid)

    # ---- anlama sınavı
    def _anlama_kaydi(self, metin: str) -> dict[str, Any]:
        ogretim = self.dal.ogretim  # öğretilen programlar da anlamanın parçası; buradan yalnızca okunur
        adlar = tuple((p.ad, p.tarih) for p in ogretim.programlar())
        if adlar != self._anlama_adlar:  # yeni bir program öğretildi ya da silindi: mesajlar yeniden okunur
            self._anlama_adlar = adlar
            self._anlama_onbellek.clear()
        if metin not in self._anlama_onbellek:
            if self._anlayan is None:
                self._anlayan = self._anlayan_kur()
            d = self._anlayan
            d.son, d.bekleyen, d.gecmis = None, None, []
            d._ogretim = ogretim
            self._anlama_onbellek[metin] = d.anla_yalniz(metin)
        return self._anlama_onbellek[metin]

    def _anla(self, metin: str) -> str:
        from dal.dil.anlama_sinavi import ozet_metni

        return ozet_metni(self._anlama_kaydi(metin))

    def anlama_durum(self, dil: str = "tr") -> dict[str, Any]:
        from dal.dil.anlama_sinavi import ozet_metni

        with self.anlama_kilit:
            return self.sinav.durum(self._anla, lambda m: ozet_metni(self._anlama_kaydi(m), dil))

    def anlama_topla(self) -> dict[str, Any]:
        with self.anlama_kilit:
            if self.konusma_klasoru is None:
                return {"yeni": 0, "not": "Konuşma geçmişi tutulmuyor (geçici oturum)."}
            return {"yeni": self.sinav.topla(self.konusma_klasoru)}

    def anlama_etiket(self, sid: str, dogru: bool, kastettigim: str) -> dict[str, Any]:
        with self.anlama_kilit:
            s = next((x for x in self.sinav.sorular if x["id"] == sid), None)
            if s is None:
                return {"tamam": False, "hata": "böyle bir soru yok"}
            return {"tamam": self.sinav.etiketle(sid, dogru, self._anla(s["metin"]), kastettigim)}

    # ---- topluluk modelleri (dal.topluluk)
    def _topluluk_yukle(self) -> None:
        """Ayarlarda etkin bir topluluk modeli varsa resmî modelin yerine onu yükler (torch gerekir)."""
        from dal.dil.anlama import KuralAnlayici
        from dal.dil.anlayicilar import hazirla, soz_hazirla

        etkin = (self.ayar_oku().get("topluluk") or {}) if self.ayar_yolu is not None else {}
        self._topluluk_etkin = {}
        for rol in ("anlama", "soz"):
            m = self.topluluk.bul(str(etkin.get(rol) or ""))
            if m is None or m.get("rol") != rol:
                continue
            yol = str(self.topluluk.yol(m))
            try:
                if rol == "anlama":
                    an, satir = hazirla(yol)
                    if len(an) < 2:
                        self.durum.append(f"Topluluk modeli yüklenemedi: {satir}")
                        continue
                    an[-1].ad = f"topluluk:{m['ad']}"
                    self._anlayicilar = [KuralAnlayici(), an[-1]]
                else:
                    soz, satir = soz_hazirla(yol)
                    if soz is None:
                        self.durum.append(f"Topluluk modeli yüklenemedi: {satir}")
                        continue
                    self._soz = soz
            except Exception as e:  # bozuk bir topluluk modeli Arboris'i açılmaz hâle getirmemeli
                self.durum.append(f"Topluluk modeli yüklenemedi ({m['ad']}): {type(e).__name__}: {e}")
                continue
            self._topluluk_etkin[rol] = m
            self.durum.append(f"TOPLULUK MODELİ ETKİN ({rol}): {m['ad']}; cevaplarında etiket görünür.")

    def _topluluk_etiketi(self, y: Any) -> str:
        if "anlama" in self._topluluk_etkin and str(getattr(y, "anlayan", "")).startswith("topluluk:"):
            return str(self._topluluk_etkin["anlama"]["ad"])
        if "soz" in self._topluluk_etkin and getattr(y, "yazan", "") == "model":
            return str(self._topluluk_etkin["soz"]["ad"])
        return ""

    def topluluk_durum(self) -> dict[str, Any]:
        from dal.topluluk import UYARI

        etkin = {r: m["id"] for r, m in self._topluluk_etkin.items()}
        secili = (self.ayar_oku().get("topluluk") or {}) if self.ayar_yolu is not None else {}
        return {"modeller": self.topluluk.liste(), "etkin": etkin, "secili": secili, "uyari": UYARI,
                "klasor": str(self.topluluk.klasor)}

    def topluluk_al(self, veri: bytes | None, ad: str, adres: str) -> dict[str, Any]:
        """Dosyadan ya da kullanıcının verdiği https adresinden model içe alır (yalnızca .dalm)."""
        from dal.internet.getir import Getirici, InternetHatasi
        from dal.topluluk import EN_COK_BAYT, ModelHatasi

        gecici = self.topluluk.gecici_dosya()
        baglantilar: list[dict[str, Any]] = []
        try:
            if adres:
                g = Getirici((adres,))
                try:
                    g.indir(adres, gecici, EN_COK_BAYT)
                finally:
                    baglantilar = [b.sozluk() for b in g.kayit]
                ad = ad or adres.rstrip("/").rsplit("/", 1)[-1]
            elif veri is not None:
                gecici.write_bytes(veri)
            else:
                return {"tamam": False, "hata": "dosya ya da adres gerekli"}
            m = self.topluluk.ekle(gecici, ad or "model", adres or "dosya")
        except (ModelHatasi, InternetHatasi, OSError) as e:
            gecici.unlink(missing_ok=True)
            return {"tamam": False, "hata": str(e), "baglantilar": baglantilar}
        return {"tamam": True, "model": m, "baglantilar": baglantilar}

    def topluluk_dosyadan(self, gecici: Path, ad: str) -> dict[str, Any]:
        from dal.topluluk import ModelHatasi

        try:
            return {"tamam": True, "model": self.topluluk.ekle(gecici, ad, "dosya"), "baglantilar": []}
        except (ModelHatasi, OSError) as e:
            gecici.unlink(missing_ok=True)
            return {"tamam": False, "hata": str(e)}

    def topluluk_sec(self, rol: str, mid: str | None) -> dict[str, Any]:
        """Bir rol için topluluk modelini etkinleştirir (None: resmî/kurallar). Arboris yeniden kurulur."""
        if self.ayar_yolu is None:
            return {"tamam": False, "hata": "geçici oturumda ayar kaydedilmez"}
        if rol not in ("anlama", "soz"):
            return {"tamam": False, "hata": "rol anlama ya da soz olmalı"}
        from dal.ayarlar import oku, yaz

        a = oku(self.ayar_yolu)
        tp = dict(a.get("topluluk") or {})
        tp[rol] = mid or None
        a["topluluk"] = tp
        yaz(a, self.ayar_yolu)
        self._ayarlar = a
        with self.kilit:
            anlayicilar, soz = self._ilk_modeller
            self._anlayicilar, self._soz = anlayicilar, soz
            self._topluluk_yukle()
            self.dal, self.acik = self.kur(), None
        hata = "" if (mid is None or rol in self._topluluk_etkin) else "model yüklenemedi (torch kurulu mu?)"
        return {"tamam": not hata, "hata": hata, **self.topluluk_durum()}

    def topluluk_olc(self, mid: str) -> dict[str, Any]:
        """Bir anlama modelini kullanıcının kendi anlama sınavıyla ölçer (yalnızca okur)."""
        m = self.topluluk.bul(mid)
        if m is None:
            return {"tamam": False, "hata": "model yok"}
        if m["rol"] != "anlama":
            return {"tamam": False, "hata": "şimdilik yalnızca anlama modelleri ölçülebiliyor"}
        from dal.dil.anlama_karsilastir import karsilastir

        try:
            s = karsilastir(self.topluluk.yol(m), self.sinav.klasor)
        except ImportError:
            return {"tamam": False, "hata": "ölçmek için “Eğitim” bileşeni (torch) gerekli"}
        if not s.get("isaretli"):
            return {"tamam": False, "hata": "anlama sınavında işaretli mesaj yok; önce birkaçını işaretle"}
        olcum = {"tarih": time.time(), "isaretli": s["isaretli"], "kurallar": dict(s["kurallar"]),
                 "model": dict(s.get("model", {}))}
        self.topluluk.olcum_yaz(mid, olcum)
        return {"tamam": True, "olcum": olcum}

    def topluluk_sil(self, mid: str) -> dict[str, Any]:
        for rol, m in list(self._topluluk_etkin.items()):
            if m["id"] == mid:
                self.topluluk_sec(rol, None)
        return {"silindi": self.topluluk.sil(mid), **self.topluluk_durum()}

    # ---- kod önerisi: kaynak koddan kurulumda yerel değişiklikler (yalnızca okunur; hiçbir yere gönderilmez)
    def kod_degisiklikleri(self) -> dict[str, Any]:
        import shutil
        import subprocess

        proje = Path(__file__).resolve().parents[3]
        git = shutil.which("git")
        if git is None or not (proje / ".git").exists():
            return {"git": False, "adres": depo_adresi()}

        def kos(*a: str) -> str:
            r = subprocess.run([git, "-C", str(proje), *a], capture_output=True, text=True, timeout=30,
                               encoding="utf-8", errors="replace")
            return r.stdout

        dosyalar = [s[3:] for s in kos("status", "--porcelain", "--untracked-files=no").splitlines() if len(s) > 3]
        fark = kos("diff", "HEAD")
        return {"git": True, "dosyalar": dosyalar[:200], "fark": fark[:2_000_000], "adres": depo_adresi()}

    # ---- ayarlar: senin hakkında hatırladıkları (dal.kullanici)
    def kullanici_durum(self) -> dict[str, Any]:
        from dal.kullanici import ANAHTARLAR

        return {"acik": self.kullanici.acik, "bilgiler": [
            {**b, "etiket": ANAHTARLAR.get(b["anahtar"], b["anahtar"])} for b in self.kullanici.liste()]}

    def kullanici_ayarla(self, veri: dict[str, Any]) -> dict[str, Any]:
        if "acik" in veri:
            self.kullanici.ac_kapa(bool(veri["acik"]))
        if veri.get("sil"):
            self.kullanici.sil(str(veri["sil"]))
        if veri.get("hepsini_sil"):
            self.kullanici.hepsini_sil()
        return self.kullanici_durum()

    # ---- ek bileşenler (dal.bilesenler)
    def bilesenler(self) -> dict[str, Any]:
        from dal.bilesenler import liste, paketli_mi

        k = self.kurulum.ozet()
        if self._bilesen_onbellek is None or self._bilesen_onbellek[1] != k["durum"] or \
                time.time() - self._bilesen_onbellek[0] > 300:
            self._bilesen_onbellek = (time.time(), k["durum"], liste(self.ayar_yolu, self.tampon_durum))
        return {"liste": self._bilesen_onbellek[2], "kurulum": k, "paketli": paketli_mi()}

    def bilesen_kur(self, ad: str) -> dict[str, Any]:
        from dal.bilesenler import egitim_kur, tampon_kur

        if ad == "tampon":
            def is_(k: Any) -> None:
                def ac() -> None:
                    self.tampon_ayarla({"acik": True})

                tampon_kur(k, self.ayar_yolu, ac)
        elif ad == "egitim":
            def is_(k: Any) -> None:
                egitim_kur(k, self.ayar_yolu)
        else:
            return {"tamam": False, "hata": "bilinmeyen bileşen"}
        if not self.kurulum.baslat(ad, is_):
            return {"tamam": False, "hata": "başka bir kurulum sürüyor"}
        return {"tamam": True, **self.bilesenler()}

    # ---- katkı paketleri (dal.katki)
    def katki_adaylar(self, dil: str = "tr") -> dict[str, Any]:
        from dal.katki import adaylar

        with self.kilit:
            return adaylar(self.dal.store, self.sinav.klasor, dil, self.web.liste())

    def katki_paket(self, secilen: list[str], onay: bool, takma_ad: str) -> dict[str, Any]:
        from dal.katki import KatkiHatasi, paket_olustur

        with self.kilit:
            try:
                ad, icerik = paket_olustur(self.dal.store, self.sinav.klasor, secilen, onay=onay, takma_ad=takma_ad,
                                           web=self.web.liste())
            except KatkiHatasi as e:
                return {"tamam": False, "hata": str(e)}
        return {"tamam": True, "ad": ad, "icerik": icerik, "adres": depo_adresi()}

    def katki_al(self, veri: bytes) -> dict[str, Any]:
        from dal.katki import KatkiHatasi, ice_al, paket_oku

        with self.kilit:
            try:
                return {"tamam": True, **ice_al(self.dal.store, self.sinav.klasor, paket_oku(veri), self.web)}
            except KatkiHatasi as e:
                return {"tamam": False, "hata": str(e)}

    def katkilar(self) -> dict[str, Any]:
        from dal.katki import katkilar

        return {"katkilar": katkilar(self.sinav.klasor), "adres": depo_adresi()}

    def katki_geri_al(self, pid: str) -> dict[str, Any]:
        from dal.katki import geri_al

        with self.kilit:
            return geri_al(self.dal.store, self.sinav.klasor, pid)

    # ---- dal haritası ve belgeler
    def grafik(self, filtre: str, ara: str, dil: str = "tr") -> dict[str, Any]:
        from dal.arayuz.dallar import grafik

        with self.kilit:
            g = grafik(self.dal.store, filtre=filtre, ara=ara, belgeler=self.belgeler.liste(), dil=dil,
                       ogrenilenler=self.belgeler.ogrenilenler(), kurallar=self.kurallar.liste(), web=self.web.liste())
        for d in g["dugumler"]:
            d["hazir"] = d["id"] in self.hazir_dallar
        return g

    def dal_akis(self, sonra: int | None, dil: str = "tr") -> dict[str, Any]:
        """Canlı dal akışı: ``sonra`` verilmezse yalnızca şu anki sıra başı döner (panel boş başlar,
        bundan sonrasını yoklar). Verilirse o sıradan sonra oluşan yeni dallar, panelde gösterilecek
        kısa biçimleriyle (etiket, kategori) döner. Silinmiş dallar atlanır."""
        from dal.arayuz.dallar import KATEGORI_EN, etiket, kategori

        with self.kilit:
            bas = self.dal.store.akis_basi()
            if sonra is None:
                return {"bas": bas, "yeni": []}
            yeni = []
            for s, bid in self.dal.store.akis_sonra(int(sonra)):
                try:
                    b = self.dal.store.get(bid)
                except KeyError:
                    continue  # bu arada silinmiş
                kat, _ = kategori(b)
                if dil == "en":
                    kat = KATEGORI_EN.get(kat, kat)
                yeni.append({"sira": s, "id": bid, "etiket": etiket(b), "kategori": kat,
                             "durum": str(b.state)})
            return {"bas": bas, "yeni": yeni}

    # ---- arayüz ayarları (dil): ~/.dal/ayarlar.json
    def ayar_oku(self) -> dict[str, Any]:
        if self.ayar_yolu is None or not self.ayar_yolu.exists():
            return dict(self._ayarlar)
        try:
            return {**self._ayarlar, **json.loads(self.ayar_yolu.read_text(encoding="utf-8"))}
        except (OSError, json.JSONDecodeError):
            return dict(self._ayarlar)

    def ayar_yaz(self, degisen: dict[str, Any]) -> dict[str, Any]:
        izinli: dict[str, tuple[Any, ...]] = {"arayuz_dili": ("tr", "en"), "internet_onay": (True,)}
        a = self.ayar_oku()
        for k, v in degisen.items():
            if k in izinli and v in izinli[k]:
                a[k] = v
        self._ayarlar = a
        if self.ayar_yolu is not None:
            self.ayar_yolu.parent.mkdir(parents=True, exist_ok=True)
            self.ayar_yolu.write_text(json.dumps(a, ensure_ascii=False, indent=1), encoding="utf-8")
        return a

    # ---- depolama yerleri (Arka plan → Depolama): ~/.dal/ayarlar.json
    def depolama_durum(self) -> dict[str, Any]:
        from dal.ayarlar import DEPOLAMA_ANAHTARLARI, depolama, depolama_secildi_mi, diskler
        from dal.dongu.__main__ import degistirilemeyen
        from dal.dongu.kuyruk import Kuyruk

        yol = self.ayar_yolu
        if not hasattr(self, "_diskler"):
            self._diskler = diskler()  # PowerShell birkaç saniye sürebilir; oturumda bir kez
        k = Kuyruk.__new__(Kuyruk)
        k.klasor, k.yol = self.dongu_klasoru, self.dongu_klasoru / "kuyruk.json"
        try:
            kilitli = degistirilemeyen(k.oku())
        except (OSError, ValueError, TypeError):
            kilitli = {}
        d = depolama(yol)
        return {"yerler": {a: str(d[a]) for a in DEPOLAMA_ANAHTARLARI}, "secildi": depolama_secildi_mi(yol),
                "diskler": self._diskler, "kilitli": kilitli, "gecici": yol is None}

    def depolama_kaydet(self, degisen: dict[str, Any]) -> dict[str, Any]:
        from dal.ayarlar import DEPOLAMA_ANAHTARLARI, depolama, oku, yaz, yer_denetle
        from dal.dongu.__main__ import planlari_yenile
        from dal.dongu.kuyruk import Kuyruk

        if self.ayar_yolu is None:
            return {"tamam": False, "hata": "geçici oturumda ayar kaydedilmez"}
        durum = self.depolama_durum()
        simdiki = depolama(self.ayar_yolu)
        yeni: dict[str, str] = {}
        sorunlar: dict[str, str] = {}
        for a in DEPOLAMA_ANAHTARLARI:
            v = str(degisen.get(a) or simdiki[a]).strip()
            if Path(v) != simdiki[a] and durum["kilitli"].get(a):
                sorunlar[a] = "kilitli"
                continue
            s = yer_denetle(v)
            if s:
                sorunlar[a] = s
            yeni[a] = v
        if sorunlar:
            return {"tamam": False, "sorunlar": sorunlar, **self.depolama_durum()}
        ayar = oku(self.ayar_yolu)
        ayar["depolama"] = yeni
        yaz(ayar, self.ayar_yolu)
        guncellenen = planlari_yenile(Kuyruk(self.dongu_klasoru), self.ayar_yolu) if (self.dongu_klasoru / "kuyruk.json").exists() else []
        return {"tamam": True, "guncellenen": guncellenen, **self.depolama_durum()}

    def dal_sil(self, bid: str, onay: bool) -> dict[str, Any]:
        from dal.arayuz.dallar import sil

        with self.kilit:
            if bid.startswith("web-"):
                if not onay:
                    k = next((k for k in self.web.liste() if k["id"] == bid), None)
                    return {"silindi": False, "onay_gerek": True, "bagimli": 0, "etiket": k["ad"] if k else bid}
                return {"silindi": self.web.sil(bid), "supheli": 0}
            if bid.startswith("krl-"):
                if not onay:
                    from dal.tampon.kurallar import aciklama

                    k = next((k for k in self.kurallar.liste() if k["id"] == bid), None)
                    return {"silindi": False, "onay_gerek": True, "bagimli": 0, "etiket": aciklama(k) if k else bid}
                return {"silindi": self.kurallar.sil(bid), "supheli": 0}
            if bid.startswith("ogr-"):
                if not onay:
                    return {"silindi": False, "onay_gerek": True, "bagimli": 0, "etiket": bid}
                return {"silindi": self.belgeler.ogrenilen_sil(bid), "supheli": 0}
            if bid.startswith("belge-"):
                if not onay:
                    ad = next((b["ad"] for b in self.belgeler.liste() if b["id"] == bid), bid)
                    return {"silindi": False, "onay_gerek": True, "bagimli": 0, "etiket": ad}
                return {"silindi": self.belgeler.sil(bid), "supheli": 0}
            return sil(self.dal.store, bid, onay=onay)

    def dal_duzenle(self, oid: str, tur: str, metin: str, geri_al: bool = False) -> dict[str, Any]:
        """Belgeden öğrenilmiş bir formülü ya da sabiti kullanıcının düzeltmesiyle değiştirir (ya da geri alır)."""
        if not oid.startswith("ogr-"):
            return {"tamam": False, "hata": "yalnızca belgeden öğrenilen formül ve sabitler düzenlenebilir"}
        with self.kilit:
            if geri_al:
                return {"tamam": self.belgeler.duzeltme_geri_al(oid)}
            return self.belgeler.duzenle(oid, tur, metin[:300])

    def kapanmaya_hazirla(self) -> None:
        """Pencere kapandı: süren keşif durdurulup cihaz eski hâline konur, süren kurulum yarım bırakılmaz."""
        if self.kurulum.durum == "calisiyor":
            print("Kurulum sürüyor; bitince kapanacağım…")
        while self.kurulum.durum == "calisiyor":
            time.sleep(0.2)

    def belge_ekle(self, ad: str, veri: bytes, kaynak_turu: str = "bilinmiyor") -> dict[str, Any]:
        """Belgeyi kütüphaneye ekler ve ondan öğrenir (formül, sabit; kitabın örnekleriyle sınanmış)."""
        from dal.bilgi.belgeler import BelgeHatasi

        try:
            r = {"tamam": True, **self.belgeler.ekle(ad, veri, kaynak_turu)}
        except BelgeHatasi as e:
            return {"tamam": False, "hata": str(e)}
        try:
            r["ogrenme"] = self.belgeler.ogren(r["id"])
        except Exception as e:  # öğrenme bozulsa da belge kütüphanede kalsın
            r["ogrenme_hatasi"] = f"{type(e).__name__}: {e}"
        return r

    def eski_belgelerden_ogren(self) -> None:
        """Öğrenme özelliğinden önce eklenmiş belgeler için (açılışta, arka planda bir kez)."""
        for bid in self.belgeler.ogrenilmemisler():
            try:
                self.belgeler.ogren(bid)
            except Exception:
                continue


def depo_adresi() -> str:
    """GitHub deposunun https adresi: önce ``dal.PROJE_ADRESI``, yoksa projenin ``.git/config`` ayarı."""
    from dal import PROJE_ADRESI

    if PROJE_ADRESI:
        return PROJE_ADRESI.rstrip("/")
    ayar = Path(__file__).resolve().parents[3] / ".git" / "config"
    try:
        metin = ayar.read_text(encoding="utf-8")
    except OSError:
        return ""
    m = re.search(r'\[remote "origin"\][^\[]*?url\s*=\s*(\S+)', metin)
    if not m:
        return ""
    url = m.group(1)
    url = re.sub(r"^git@github\.com:", "https://github.com/", url)
    url = re.sub(r"\.git$", "", url)
    return url if url.startswith("https://github.com/") else ""


class _Sunucu(ThreadingHTTPServer):
    """Windows'ta SO_REUSEADDR iki programın aynı kapıyı paylaşmasına izin verir: güncellemeden sonra
    eski Arboris kapanmamışsa yenisi sessizce açılır ama tarayıcı eskisine bağlanırdı. Kapı özel tutulur;
    doluysa açılış açık bir mesajla durur."""

    allow_reuse_address = sys.platform != "win32"

    def server_bind(self) -> None:
        import socket

        ozel = getattr(socket, "SO_EXCLUSIVEADDRUSE", None)
        if sys.platform == "win32" and ozel is not None:
            self.socket.setsockopt(socket.SOL_SOCKET, ozel, 1)
        super().server_bind()


def _sayfa() -> bytes:
    return resources.files("dal.arayuz").joinpath("sayfa.html").read_bytes()


def isleyici(dal: _Dal, anahtar: str, port: int) -> type[BaseHTTPRequestHandler]:
    izinli_host = {f"{ADRES}:{port}", f"localhost:{port}"}

    class Isleyici(BaseHTTPRequestHandler):
        server_version = "Dal"

        def log_message(self, *a: Any) -> None:  # konuşmalar sunucu günlüğüne yazılmaz
            pass

        def _guvenli(self) -> bool:
            if self.headers.get("Host") not in izinli_host:
                return False  # DNS yeniden bağlama saldırısına karşı
            origin = self.headers.get("Origin")
            return origin is None or origin in {f"http://{h}" for h in izinli_host}

        def _gonder(self, kod: int, govde: bytes, tur: str) -> None:
            self.send_response(kod)
            self.send_header("Content-Type", tur)
            self.send_header("Content-Length", str(len(govde)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
                             "connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(govde)

        def handle_one_request(self) -> None:
            # Tarayıcı beklemeyi bırakıp bağlantıyı kapatırsa (sayfa yenilendi, başka konuşmaya geçildi) cevap
            # yazılamaz; bu Arboris'in hatası değildir, pencereye hata dökümü basılmaz.
            try:
                super().handle_one_request()
            except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
                self.close_connection = True

        def _json(self, kod: int, veri: Any) -> None:
            self._gonder(kod, json.dumps(veri, ensure_ascii=False).encode(), "application/json; charset=utf-8")

        def do_GET(self) -> None:
            if not self._guvenli():
                self._json(HTTPStatus.FORBIDDEN, {"hata": "izin yok"})
                return
            if self.path in ("/", "/index.html"):
                from dal import URUN_ADI

                dal.sayfa_acildi = True
                html = _sayfa().replace(b"__ANAHTAR__", anahtar.encode()).replace(b"__AD__", URUN_ADI.encode())
                self._gonder(HTTPStatus.OK, html, "text/html; charset=utf-8")
                return
            if self.headers.get("X-Dal-Anahtar") != anahtar:  # veriler yalnızca sayfanın kendisine
                self._json(HTTPStatus.FORBIDDEN, {"hata": "izin yok"})
                return
            yol, _, sorgu = self.path.partition("?")
            if yol == "/dallar":
                from urllib.parse import parse_qs

                q = parse_qs(sorgu)
                try:
                    self._json(HTTPStatus.OK, dal.grafik((q.get("filtre") or ["ogrendiklerim"])[0],
                                                         (q.get("ara") or [""])[0][:100],
                                                         "en" if (q.get("dil") or [""])[0] == "en" else "tr"))
                except Exception as e:  # harita hatası sunucuyu düşürmemeli; neden sayfada görünsün
                    self._json(HTTPStatus.OK, {"hata": f"{type(e).__name__}: {e}"})
            elif yol == "/dal-akis":
                from urllib.parse import parse_qs

                q = parse_qs(sorgu)
                s = q.get("sonra")
                self._json(HTTPStatus.OK, dal.dal_akis(int(s[0]) if s else None,
                                                       "en" if (q.get("dil") or [""])[0] == "en" else "tr"))
            elif yol == "/ayar":
                self._json(HTTPStatus.OK, dal.ayar_oku())
            elif yol == "/tampon":
                self._json(HTTPStatus.OK, dal.tampon_durum())
            elif yol == "/depolama":
                self._json(HTTPStatus.OK, dal.depolama_durum())
            elif yol == "/arka-plan":
                from dal.dongu.kuyruk import ozet_durum

                self._json(HTTPStatus.OK, ozet_durum(dal.dongu_klasoru))
            elif yol == "/katki-adaylar":
                self._json(HTTPStatus.OK, dal.katki_adaylar("en" if "dil=en" in sorgu else "tr"))
            elif yol == "/katkilar":
                self._json(HTTPStatus.OK, dal.katkilar())
            elif yol == "/kod-oneri":
                self._json(HTTPStatus.OK, dal.kod_degisiklikleri())
            elif yol == "/kullanici":
                self._json(HTTPStatus.OK, dal.kullanici_durum())
            elif yol == "/ozellikler":
                from dal.ozellikler import sayfa_listesi

                self._json(HTTPStatus.OK, sayfa_listesi())
            elif yol == "/bilesenler":
                self._json(HTTPStatus.OK, dal.bilesenler())
            elif yol == "/topluluk":
                self._json(HTTPStatus.OK, dal.topluluk_durum())
            elif yol == "/anlama":
                try:
                    from urllib.parse import parse_qs as _pq

                    self._json(HTTPStatus.OK, dal.anlama_durum("en" if (_pq(sorgu).get("dil") or [""])[0] == "en" else "tr"))
                except Exception as e:  # sınav hatası sunucuyu düşürmemeli
                    self._json(HTTPStatus.OK, {"hata": f"{type(e).__name__}: {e}"})
            elif self.path == "/durum":
                self._json(HTTPStatus.OK, {"satirlar": dal.durum})
            elif self.path.split("?")[0] == "/konusmalar":
                from urllib.parse import parse_qs as _pq

                self._json(HTTPStatus.OK, {"konusmalar": dal.konusmalar.liste((_pq(sorgu).get("ara") or [""])[0]),
                                           "acik": dal.acik["id"] if dal.acik else None})
            elif self.path.startswith("/konusma/"):
                k = dal.getir(self.path.removeprefix("/konusma/"))
                self._json(HTTPStatus.OK if k else HTTPStatus.NOT_FOUND, k or {"hata": "yok"})
            else:
                self._json(HTTPStatus.NOT_FOUND, {"hata": "yok"})

        def do_POST(self) -> None:
            if not self._guvenli() or self.headers.get("X-Dal-Anahtar") != anahtar:
                self._json(HTTPStatus.FORBIDDEN, {"hata": "izin yok"})
                return
            n = int(self.headers.get("Content-Length") or 0)
            if self.path.startswith("/topluluk/yukle"):
                # Model dosyası: JSON'a sarılmadan, parça parça diske (birkaç GB olabilir); ad sorgu dizesinde.
                from urllib.parse import parse_qs, urlsplit

                from dal.topluluk import EN_COK_BAYT

                if n > EN_COK_BAYT:
                    self._json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"hata": "model dosyası çok büyük"})
                    return
                ad = (parse_qs(urlsplit(self.path).query).get("ad") or ["model"])[0]
                gecici = dal.topluluk.gecici_dosya()
                kalan = n
                with gecici.open("wb") as f:
                    while kalan > 0:
                        parca = self.rfile.read(min(kalan, 2**20))
                        if not parca:
                            break
                        f.write(parca)
                        kalan -= len(parca)
                self._json(HTTPStatus.OK, dal.topluluk_dosyadan(gecici, ad))
                return
            sinir = {"/belge": 45_000_000, "/katki-al": 8_000_000}.get(self.path, 100_000)  # base64 ile
            if n > sinir:
                self._json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"hata": "dosya çok büyük (en çok 30 MB)"})
                return
            try:
                veri = json.loads(self.rfile.read(n) or b"{}")
            except json.JSONDecodeError:
                self._json(HTTPStatus.BAD_REQUEST, {"hata": "bozuk istek"})
                return
            if self.path == "/soyle":
                metin = str(veri.get("metin", "")).strip()[:5000]
                if not metin:
                    self._json(HTTPStatus.BAD_REQUEST, {"hata": "boş"})
                    return
                kid = veri.get("konusma")
                try:
                    self._json(HTTPStatus.OK, dal.soyle(metin, str(kid) if kid else None,
                                                             str(veri["mod"]) if veri.get("mod") else None))
                except Exception as e:  # konuşma hatası sunucuyu düşürmemeli
                    self._json(HTTPStatus.OK, {"metin": f"(Bir hata oldu: {type(e).__name__}: {e})", "yazan": ""})
            elif self.path == "/kullanici":
                self._json(HTTPStatus.OK, dal.kullanici_ayarla(veri if isinstance(veri, dict) else {}))
            elif self.path == "/ozellik":
                self._json(HTTPStatus.OK, dal.ozellik_calistir(veri if isinstance(veri, dict) else {}))
            elif self.path == "/bilesenler/kur":
                self._json(HTTPStatus.OK, dal.bilesen_kur(str(veri.get("ad", ""))))
            elif self.path == "/topluluk/al":
                self._json(HTTPStatus.OK, dal.topluluk_al(None, str(veri.get("ad", "")), str(veri.get("adres", ""))))
            elif self.path == "/topluluk/sec":
                self._json(HTTPStatus.OK, dal.topluluk_sec(str(veri.get("rol", "")), veri.get("id") or None))
            elif self.path == "/topluluk/olc":
                self._json(HTTPStatus.OK, dal.topluluk_olc(str(veri.get("id", ""))))
            elif self.path == "/topluluk/sil":
                self._json(HTTPStatus.OK, dal.topluluk_sil(str(veri.get("id", ""))))
            elif self.path == "/yeni":
                dal.yeni(bool(veri.get("internet")))
                self._json(HTTPStatus.OK, {"tamam": True})
            elif self.path == "/sil":
                self._json(HTTPStatus.OK, {"silindi": dal.sil(str(veri.get("id", "")))})
            elif self.path == "/ayar":
                self._json(HTTPStatus.OK, dal.ayar_yaz(veri if isinstance(veri, dict) else {}))
            elif self.path == "/arka-plan/yeniden":
                from dal.dongu.kuyruk import yeniden_dene

                ad = str((veri or {}).get("ad", "")) if isinstance(veri, dict) else ""
                self._json(HTTPStatus.OK, {"tamam": yeniden_dene(dal.dongu_klasoru, ad)})
            elif self.path == "/tampon":
                self._json(HTTPStatus.OK, dal.tampon_ayarla(veri if isinstance(veri, dict) else {}))
            elif self.path == "/depolama":
                self._json(HTTPStatus.OK, dal.depolama_kaydet(veri if isinstance(veri, dict) else {}))
            elif self.path == "/katki-paket":
                secilen = veri.get("secilen") if isinstance(veri.get("secilen"), list) else []
                self._json(HTTPStatus.OK, dal.katki_paket([str(x) for x in secilen][:20000], bool(veri.get("onay")),
                                                          str(veri.get("takma_ad", ""))))
            elif self.path == "/katki-al":
                import base64
                import binascii

                try:
                    icerik = base64.b64decode(str(veri.get("veri", "")), validate=True)
                except (binascii.Error, ValueError):
                    self._json(HTTPStatus.BAD_REQUEST, {"tamam": False, "hata": "dosya okunamadı"})
                    return
                self._json(HTTPStatus.OK, dal.katki_al(icerik))
            elif self.path == "/katki-geri-al":
                self._json(HTTPStatus.OK, dal.katki_geri_al(str(veri.get("id", ""))))
            elif self.path == "/anlama-topla":
                self._json(HTTPStatus.OK, dal.anlama_topla())
            elif self.path == "/anlama-etiket":
                self._json(HTTPStatus.OK, dal.anlama_etiket(str(veri.get("id", "")), bool(veri.get("dogru")),
                                                            str(veri.get("kastettigim", ""))))
            elif self.path == "/dal-duzenle":
                self._json(HTTPStatus.OK, dal.dal_duzenle(str(veri.get("id", "")), str(veri.get("tur", "")),
                                                          str(veri.get("metin", "")), bool(veri.get("geri_al"))))
            elif self.path == "/dal-sil":
                self._json(HTTPStatus.OK, dal.dal_sil(str(veri.get("id", "")), bool(veri.get("onay"))))
            elif self.path == "/belge":
                import base64
                import binascii

                try:
                    icerik = base64.b64decode(str(veri.get("veri", "")), validate=True)
                except (binascii.Error, ValueError):
                    self._json(HTTPStatus.BAD_REQUEST, {"tamam": False, "hata": "dosya okunamadı"})
                    return
                self._json(HTTPStatus.OK, dal.belge_ekle(str(veri.get("ad", "adsiz")), icerik,
                                                         str(veri.get("kaynak_turu", "bilinmiyor"))))
            else:
                self._json(HTTPStatus.NOT_FOUND, {"hata": "yok"})

    return Isleyici


def _cikti_dayanikli() -> None:
    """Çıktı bir dosyaya yönlendirilince Windows eski kodlamayı (cp1252) kullanır; "Hafıza" yazarken "ı" yüzünden
    program kapanmasın: yazılamayan harfin yerine "?" yazılır. Konsola yazarken bir şey değişmez."""
    for akis in (sys.stdout, sys.stderr):
        with contextlib.suppress(AttributeError, ValueError):
            akis.reconfigure(errors="replace")  # type: ignore[union-attr]


def _pencerede_ac(dal: _Dal, sunucu: _Sunucu, adres: str, profil: Path | None, sekmede: bool) -> None:
    """Arboris'i kendi penceresinde açar; pencere kapanınca sunucu da kapanır. Olmazsa tarayıcıda açar."""
    import tempfile

    from dal.arayuz.pencere import konsolu_kucult, pencere_ac

    gecici = None
    if profil is None:
        gecici = tempfile.TemporaryDirectory(prefix="arboris-", ignore_cleanup_errors=True)
        profil = Path(gecici.name) / "pencere"
    surec = None if sekmede else pencere_ac(adres, profil)
    if surec is None:
        webbrowser.open(adres)
        return
    konsolu_kucult()

    def bekle() -> None:
        basla = time.time()
        surec.wait()
        if time.time() - basla < 8:  # pencere açılmadı ya da iş başka bir tarayıcı sürecine devredildi
            time.sleep(3)
            if not dal.sayfa_acildi:
                webbrowser.open(adres)
            return  # kapanış izlenemiyor: Arboris açık kalır
        dal.kapanmaya_hazirla()
        sunucu.shutdown()
        if gecici is not None:
            gecici.cleanup()

    threading.Thread(target=bekle, daemon=True, name="pencere").start()


def main(argv: list[str] | None = None) -> int:
    from dal import URUN_ADI

    _cikti_dayanikli()
    from dal.dil.anlayicilar import OTOMATIK

    ap = argparse.ArgumentParser(prog="python -m dal.arayuz", description=f"{URUN_ADI}: yerel sohbet ekranı (tarayıcıda)")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--hafiza", default=str(Path.home() / ".dal" / "hafiza.jsonl"))
    ap.add_argument("--gecici", action="store_true", help="hafızayı diske yazma")
    ap.add_argument("--anlama-modeli", default=OTOMATIK)
    ap.add_argument("--soz-modeli", default=OTOMATIK)
    ap.add_argument("--soz-cihaz", default=None, help="auto, cpu ya da cuda (arkada eğitim sürerken cpu)")
    ap.add_argument("--bilgi", default="otomatik")
    ap.add_argument("--acma", action="store_true", help="pencereyi kendiliğinden açma")
    ap.add_argument("--tarayici", action="store_true", help="ayrı pencere yerine tarayıcı sekmesinde aç")
    ap.add_argument("--konusmalar", default=None, help="konuşma geçmişinin klasörü (varsayılan: ~/.dal/konusmalar)")
    a = ap.parse_args(argv)
    print(f"{URUN_ADI} hazırlanıyor…")
    dal = _Dal(a)
    from dal.kod.acikla import arka_planda_hazirla

    arka_planda_hazirla(sakla=not a.gecici)
    for s in dal.durum:
        print(s)
    anahtar = secrets.token_urlsafe(24)
    try:
        sunucu = _Sunucu((ADRES, a.port), isleyici(dal, anahtar, a.port))
    except OSError:
        print(f"\n{a.port} numaralı kapı kullanımda: büyük ihtimalle eski bir {URUN_ADI} hâlâ açık.\n"
              "Eski sürüm açık kalırsa tarayıcı ona bağlanır ve yeni özellikler görünmez. Kapatmak için\n"
              "PowerShell'de şunu çalıştır, sonra Arboris'i yeniden aç:\n"
              f"  Get-NetTCPConnection -LocalPort {a.port} -State Listen | "
              "ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }")
        return 1
    adres = f"http://{ADRES}:{a.port}/"
    print(f"{URUN_ADI} açık: {adres}  (yalnızca bu bilgisayardan erişilir; kapatmak için bu pencereyi kapat)")
    if not a.acma:
        _pencerede_ac(dal, sunucu, adres, None if a.gecici else Path(a.hafiza).resolve().parent / "pencere", a.tarayici)
    try:
        sunucu.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        sunucu.server_close()
    return 0
