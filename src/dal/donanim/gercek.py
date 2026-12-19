"""Güvenlik zarfı: bir taşıyıcıyı (fişi), keşif aklının güvenle konuşabileceği bir ``Kanal``a çevirir.

Keşif aklı taklit cihazda neyse gerçek cihazda da odur; değişen, aradaki bu zarftır. Zarf, "başkasının
cihazı gitmesin" sözünü tutar: kuralla değil, güvenli varsayılan ve açık uyarıyla.

İki ayrı ayar vardır, ikisi de kullanıcının elinde:
    Erişim seviyesi (taşıyıcıda) — cihazda **nelere** uzanılabildiği: sınırlı < orta < tam.
    Yazma modu (burada)         — uzanılana **nasıl** dokunulduğu: salt-okur < dikkatli < serbest.
Örneğin "tam erişim + salt-okur": her şeyi görür, hiçbir şeye dokunmaz.

Her yazmadan önce, ilk kez, cihazın tüm değerleri bir yedek dosyasına alınır. Her
denemeden sonra keşif aklı, sürdüğü kanalı ve onun değiştirdiği öbür kanalları asıl değerlerine koyup okuyarak
doğrular. Yazılan her değerin eskisi notlanır; keşif bitince fark varsa gösterilir ve geri yüklenebilir.
Program yarıda çökerse yedek dosyası
"açık" kalır; sonraki bağlantıda geri yükleme önerilir. Fişin can damarı kanallarına hiç yazılmaz. Yapılan
her yazma dökümde durur: ne zaman, hangi kanal, eski değer, yeni değer, geri alındı mı, hangi seviye/mod.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: donanim.kanal, donanim.tasiyici
    Kullananlar: arayuz.sunucu
"""

from __future__ import annotations

import json
import time
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path

from dal.donanim.kanal import KanalBilgi
from dal.donanim.tasiyici import SEVIYELER, Tasiyici, TasiyiciHatasi

MODLAR = ("salt_okur", "dikkatli", "serbest")


@dataclass
class GunlukSatiri:
    """Dökümde bir yazma: ne zaman, hangi kanal, eski→yeni, geri alındı mı, hangi seviye/mod."""

    zaman: float
    kanal: str
    eski: int | None
    yeni: int
    geri_alindi: bool
    seviye: str
    mod: str
    korundu: bool = False  # can damarı: yazılmadı, korundu

    def sozluk(self) -> dict[str, object]:
        return asdict(self)


class ErisimHatasi(RuntimeError):
    """Bir yazma, seçili moda ya da korumaya takıldı."""


@dataclass
class GercekCihaz:
    """Bir taşıyıcıyı güvenli bir ``Kanal`` olarak sunar: erişim seviyesi + yedek + koruma + döküm.

    ``kanallar/oku/yaz`` keşif aklının gördüğü arayüzdür. ``yaz`` sert güvenlikleri (yedek, can damarı, döküm)
    her çağrıda uygular; yazma modunu (``mod``) ise keşif aklı ``izin_ver`` üzerinden sorar. Böylece hangi
    çağrı gelirse gelsin, cihaz korunur.
    """

    tasiyici: Tasiyici
    ad: str = "cihaz"
    seviye: str = "sinirli"
    mod: str = "salt_okur"
    yedek_yolu: Path | None = None  # None: bellekte tut (test/geçici)
    _bilgiler: list[KanalBilgi] = field(default_factory=list)
    _yasam: frozenset[str] = frozenset()
    _yedek: dict[str, int] | None = None
    _gunluk: list[GunlukSatiri] = field(default_factory=list)
    _acik: bool = False  # yedek dosyası "yarım iş var" diye işaretli mi
    _kumanda_ilk: dict[str, int] = field(default_factory=dict)  # kumandayla değiştirilenlerin ilk değeri
    _kayip: bool = False  # bağlantı keşif sırasında koptu mu

    def __post_init__(self) -> None:
        if self.seviye not in SEVIYELER:
            raise ValueError(f"bilinmeyen seviye: {self.seviye}")
        if self.mod not in MODLAR:
            raise ValueError(f"bilinmeyen mod: {self.mod}")
        self._bilgiler = list(self.tasiyici.kanal_bilgileri(self.seviye))
        self._yasam = frozenset(self.tasiyici.yasam_hatti())

    # --- Kanal arayüzü ---

    def kanallar(self) -> list[KanalBilgi]:
        return list(self._bilgiler)

    def oku(self, ad: str) -> int:
        return self.tasiyici.oku(ad)

    def yaz(self, ad: str, deger: int, bilinen: int | None = None) -> None:
        """``bilinen``: kanalın az önce okunan değeri (döküm için; yeniden okumayı önler)."""
        if self._yedek is None:
            self._yedekle()  # ilk yazmadan önce her şeyin yedeği
        elif not self._acik:
            self._yedek_yaz(acik=True)  # aynı bağlantıda yeni bir iş başladı: çökerse yine kurtarılabilsin
        if ad in self._yasam:  # can damarı: fişin kendi bağlantısını kesecek kanal — hiç yazma
            self._gunluk.append(GunlukSatiri(time.time(), ad, None, deger, False,
                                             self.seviye, self.mod, korundu=True))
            return
        # döküm için eski değer; az önce okunduysa bütün cihazı yeniden okumaya değmez
        if bilinen is None:
            bilinen = self.tasiyici.son_okunan(ad)
        eski = self._guvenli_oku(ad) if bilinen is None else bilinen
        try:
            self.tasiyici.yaz(ad, deger)
        except TasiyiciHatasi:
            self._kayip = not self.tasiyici.canli()
            self._gunluk.append(GunlukSatiri(time.time(), ad, eski, deger, False, self.seviye, self.mod))
            raise
        self._gunluk.append(GunlukSatiri(time.time(), ad, eski, deger, False, self.seviye, self.mod))

    # --- izin: yazma modu. Keşif aklı bir kanalı AKTİF sürmeden önce bunu sorar ---

    def izin_ver(self, ad: str, onayli: set[str] | None = None) -> bool:
        """Bu kanal aktif sürülebilir mi? salt-okur: hayır. dikkatli: yalnızca önceden onaylananlar.
        serbest: evet. Can damarı her modda hayır."""
        if ad in self._yasam:
            return False
        if self.mod == "salt_okur":
            return False
        if self.mod == "dikkatli":
            return onayli is not None and ad in onayli
        return True

    def surulebilenler(self, onayli: set[str] | None = None) -> list[str]:
        """Bu seviye+modda keşfin aktif sürebileceği kanallar (can damarı hariç)."""
        return [k.ad for k in self._bilgiler if k.yazilir and self.izin_ver(k.ad, onayli)]

    def onerilenler(self) -> list[str]:
        """Fişin zararsız ve geri alınabilir bildiği, yazılabilir kanallar. Yalnızca öneridir: izin vermez."""
        return [k.ad for k in self._bilgiler
                if k.yazilir and k.ad not in self._yasam and k.ad in set(self.tasiyici.hafif_kanallar())]

    # --- yedek, geri yükleme, döküm ---

    def _guvenli_oku(self, ad: str) -> int | None:
        try:
            return self.tasiyici.oku(ad)
        except TasiyiciHatasi:
            return None

    def _yedekle(self) -> None:
        self._yedek = {}
        for k in self._bilgiler:
            if not k.okunur:
                continue
            v = self._guvenli_oku(k.ad)
            if v is not None:
                self._yedek[k.ad] = v
        # önceki bir yarım işin yedeği duruyorsa asıl değerler ondadır: üstüne yazıp kaybetme
        yarim = yarim_is_var_mi(self.yedek_yolu) if self.yedek_yolu is not None else None
        eski = yarim.get("degerler") if yarim else None
        if isinstance(eski, dict):
            self._yedek.update({k: int(v) for k, v in eski.items() if k in self._yedek})
        self._yedek_yaz(acik=True)

    def _yazilabilir(self) -> list[str]:
        return [k.ad for k in self._bilgiler if k.yazilir]

    def _okunur_yazilir(self) -> list[str]:
        return [k.ad for k in self._bilgiler if k.yazilir and k.okunur]

    def _yedek_veri(self, acik: bool) -> dict[str, object]:
        return {"ad": self.ad, "seviye": self.seviye, "zaman": time.time(), "acik": acik,
                "degerler": self._yedek or {}, "yazilabilir": self._yazilabilir()}

    def _yedek_yaz(self, *, acik: bool) -> None:
        self._acik = acik
        if self.yedek_yolu is None:
            return
        self.yedek_yolu.parent.mkdir(parents=True, exist_ok=True)
        self.yedek_yolu.write_text(json.dumps(self._yedek_veri(acik), ensure_ascii=False), encoding="utf-8")

    def degisenler(self) -> dict[str, tuple[int, int]]:
        """Yedeğe göre şu an farklı olan kanallar: {kanal: (yedekteki, şimdiki)}. Boşsa her şey yerinde."""
        if not self._yedek:
            return {}
        out = {}
        for ad, eski in self._yedek.items():
            yeni = self._guvenli_oku(ad)
            if yeni is not None and yeni != eski:
                out[ad] = (eski, yeni)
        return out

    def yerinde_olmayanlar(self) -> dict[str, tuple[int, int]]:
        """``degisenler``in geri yüklenebilir olanları: kendiliğinden değişen sensör sayılmaz."""
        yazilabilir = set(self._yazilabilir())
        return {k: v for k, v in self.degisenler().items() if k in yazilabilir}

    def geri_yukle(self) -> list[str]:
        """Yedekten farklı olan her kanalı eski değerine döndürür; döndürülenlerin listesini verir."""
        if not self._yedek:
            return []
        geri = []
        yazilabilir = set(self._yazilabilir())
        for ad, (eski, _) in self.degisenler().items():
            if ad not in yazilabilir:  # sensör gibi okunur-yazılamaz kanal geri yazılamaz
                continue
            try:
                self.tasiyici.yaz(ad, eski)
                geri.append(ad)
            except (TasiyiciHatasi, ValueError):
                continue
        self._yedek_yaz(acik=bool(self.yerinde_olmayanlar()))  # her şey yerine döndüyse yedeği kapat
        return geri

    def temiz_kapat(self) -> None:
        """Keşif düzgün bittiğinde: yedeği 'kapalı' işaretler (çökme kurtarma bunu açık görmeyecek)."""
        if self._yedek is not None:
            self._yedek_yaz(acik=False)

    def _oku_az(self, adlar: Sequence[str]) -> dict[str, int | None]:
        """Yalnızca bu kanallar; fiş kestirme yol biliyorsa onunla."""
        kestirme = getattr(self.tasiyici, "oku_az", None)
        d = kestirme(adlar) if kestirme is not None else None
        return {a: self._guvenli_oku(a) for a in adlar} if d is None else d

    def kumanda(self, ad: str, deger: int, izlenen: Sequence[str] = (),
                bekle: float = 0.0, yan_adlar: Sequence[str] | None = None) -> dict[str, object]:
        """Kullanıcının bastığı düğme: kanala yazar, okuyarak doğrular ve değeri **orada bırakır**.

        Keşiften farkı budur: değer kullanıcının yeni tercihi sayılır, yedek de ona göre güncellenir ("Geri
        yükle" onu bozmaz). ``izlenen``: bu kanalın etkilediği bilinen sensörler; basmadan önceki ve sonraki
        değerleri de verilir, böylece işin gerçekten olduğu ölçümle görülür.
        ``bekle``: etkinin keşifte ölçülen gecikmesi (saniye); sensörlere ondan sonra bakılır.
        ``yan_adlar``: keşifte bu kanalın değiştirdiği görülen başka kanallar. Verilirse yalnızca onlara
        bakılır; her basışta bütün cihazı okumak gerçek telefonda düğmeyi saniyelerce bekletiyordu.
        Can damarına ve salt-okur modda hiçbir şeye yazılmaz."""
        basla = time.monotonic()
        b = next((k for k in self._bilgiler if k.ad == ad), None)
        if b is None or not b.yazilir or not b.okunur or ad in self._yasam:
            raise ErisimHatasi(f"bu kanal kumandadan sürülemez: {ad}")
        if self.mod == "salt_okur":
            raise ErisimHatasi("salt-okur modda hiçbir şeye yazılmaz")
        yarim = self._acik or (self._yedek is None and self.yedek_yolu is not None
                               and yarim_is_var_mi(self.yedek_yolu) is not None)
        if self._yedek is None:
            self._yedekle()
        bakilan = list(dict.fromkeys([ad, *(self._okunur_yazilir() if yan_adlar is None else yan_adlar),
                                      *izlenen]))
        once = self._oku_az(bakilan)
        ilk = once.get(ad)
        self._kumanda_ilk.setdefault(ad, self.oku(ad) if ilk is None else ilk)
        istenen = max(b.alt, min(b.ust, int(deger)))
        self.yaz(ad, istenen, ilk)
        if izlenen and bekle > 0:
            time.sleep(bekle)
        for _ in range(3):  # cihaz değeri biraz geç gösterebilir
            sonra = self._oku_az(bakilan)
            if sonra.get(ad) == istenen:
                break
        okunan = sonra.get(ad)
        simdi = self.oku(ad) if okunan is None else okunan
        yan = {k: y for k, y in sonra.items()
               if k != ad and k not in izlenen and y is not None and once.get(k) is not None and y != once[k]}
        if self._yedek is not None:
            # önceden zaten yerinde olmayan kanalın asıl değeri yedekte kalır
            self._yedek.update({ad: simdi, **{k: y for k, y in yan.items() if once[k] == self._yedek.get(k)}})
        self._yedek_yaz(acik=yarim)
        return {"kanal": ad, "istenen": istenen, "deger": simdi, "tuttu": simdi == istenen,
                "ilk": self._kumanda_ilk[ad], "yan": yan,
                "olculen": {k: [once[k], sonra[k]] for k in izlenen},
                "sure": round(time.monotonic() - basla, 1),
                "degerler": {k: v for k, v in sonra.items() if v is not None}}

    def gunluk(self) -> list[dict[str, object]]:
        return [g.sozluk() for g in self._gunluk]

    def baglanti_koptu_mu(self) -> bool:
        return self._kayip or not self.tasiyici.canli()


def yarim_is_var_mi(yedek_yolu: Path) -> dict[str, object] | None:
    """Çökme kurtarma: yedek dosyası 'açık' kalmışsa yarım bir deneme var demektir. İçeriğini döndürür."""
    if not yedek_yolu.exists():
        return None
    try:
        veri = json.loads(yedek_yolu.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return veri if veri.get("acik") else None


def yedekten_geri_yukle(tasiyici: Tasiyici, veri: dict[str, object]) -> list[str]:
    """Kaydedilmiş bir yedeği (çökmeden kalan) cihaza geri yazar; yalnızca yazılabilir kanallar denenir."""
    ham = veri.get("degerler", {})
    degerler: dict[str, int] = {str(k): int(v) for k, v in ham.items()} if isinstance(ham, dict) else {}
    yaz = veri.get("yazilabilir")
    yazilabilir = set(yaz) if isinstance(yaz, (list, tuple, set)) else set(degerler)
    geri = []
    for ad, deger in degerler.items():
        if ad not in yazilabilir:
            continue
        try:
            tasiyici.yaz(ad, deger)
            geri.append(ad)
        except (TasiyiciHatasi, ValueError):
            continue
    return geri
