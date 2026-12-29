"""Seni tanıma: kullanıcının kendisi hakkında söylediklerini aklında tutmak.

Proje sahibinin kararı (2026-12-08): bir insan gibi doğal davranır; "benim adım Akif" denince ayrıca uyarı ya
da haber vermeden aklında tutar. Silmek her zaman mümkündür: Ayarlar → "Senin hakkında hatırladıklarım"
(tek tek ya da hepsi; istenirse hatırlama tamamen kapatılır).

Kurallar: yalnızca kullanıcının açıkça kendisi hakkında söylediği cümlelerden (kalıplarla) öğrenir, tahmin
yürütmez; her bilginin kaynağı "sen söyledin" ve tarihiyle durur; dosya yalnızca bu bilgisayardadır, katkı
paketlerine ve eğitim verisine girmez.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.durum, dil.metin
    Kullananlar: arayuz.sunucu, dil.sohbet
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import time
import uuid
from pathlib import Path
from typing import Any

from dal.dil import durum
from dal.dil.metin import tr_lower

#: anahtar → (soru biçimi, "senin …" biçimi)
ANAHTARLAR = {
    "ad": "adın",
    "yas": "yaşın",
    "meslek": "mesleğin",
    "sehir": "yaşadığın yer",
    "memleket": "memleketin",
    "dogum_gunu": "doğum günün",
    "bolum": "bölümün",
    "okul": "okulun",
}
_EK = r"(?:['’](?:dır|dir|dur|dür|tır|tir|tur|tür|yım|yim|yum|yüm|ım|im|um|üm))?"
_YASAK_DEGER = re.compile(r"\b(ne|nedir|neydi|kim|kaç|nerede|nasıl|adım|açıkla|anlat|hesapla|çarp|topla)\b")

_BILDIRIM: list[tuple[str, re.Pattern[str]]] = [
    ("ad", re.compile(r"^(?:benim )?(?:adım|ismim) ([\wçğıöşü]+(?: [\wçğıöşü]+){0,2})" + _EK + r"$")),
    ("ad", re.compile(r"^bana ([\wçğıöşü]+(?: [\wçğıöşü]+)?) (?:de|diyebilirsin|diye hitap et)$")),
    ("yas", re.compile(r"^(\d{1,3}) yaşındayım$")),
    ("yas", re.compile(r"^(?:benim )?yaşım (\d{1,3})$")),
    ("meslek", re.compile(r"^(?:benim )?mesleğim (.{2,40}?)" + _EK + r"$")),
    ("meslek", re.compile(r"^(.{2,40}?) olarak çalışıyorum$")),
    ("meslek", re.compile(r"^ben bir ([\wçğıöşü]+?)y?(?:ım|im|um|üm)$")),
    ("meslek", re.compile(r"^(.{2,40}?) öğrencisiyim$")),
    ("sehir", re.compile(r"^([\wçğıöşü]+(?: [\wçğıöşü]+)?)['’]?(?:de|da|te|ta) (?:yaşıyorum|oturuyorum)$")),
    ("memleket", re.compile(r"^(?:benim )?memleketim (.{2,40}?)" + _EK + r"$")),
    ("dogum_gunu", re.compile(r"^(?:benim )?doğum günüm (.{2,30}?)" + _EK + r"$")),
    ("bolum", re.compile(r"^(?:benim )?bölümüm (.{2,40}?)" + _EK + r"$")),
    ("okul", re.compile(r"^(?:benim )?okulum (.{2,40}?)" + _EK + r"$")),
]
_SORU: list[tuple[str, re.Pattern[str]]] = [
    (
        "hepsi",
        re.compile(r"(benim )?hakkımda (ne|neler) (biliyorsun|hatırlıyorsun)|beni (ne kadar )?tanıyor musun"),
    ),
    ("ad", re.compile(r"^(benim )?(adım|ismim) (ne|neydi)|^ben kimim$|^bana ne diyorsun")),
    ("yas", re.compile(r"^(ben )?kaç yaşındayım|^(benim )?yaşım kaç")),
    ("meslek", re.compile(r"^(benim )?mesleğim ne|^ne iş yapıyorum")),
    ("sehir", re.compile(r"^(ben )?nerede (yaşıyorum|oturuyorum)")),
    ("memleket", re.compile(r"^(benim )?memleketim (ne|neresi)")),
    ("dogum_gunu", re.compile(r"^(benim )?doğum günüm ne zaman")),
    ("bolum", re.compile(r"^(benim )?bölümüm ne")),
    ("okul", re.compile(r"^(benim )?okulum ne")),
]


def _duz(metin: str) -> str:
    return " ".join(tr_lower(metin).strip(" .!?,").split())


def _ad_bicimi(s: str) -> str:
    """Türkçe büyük harfle: "istanbul" → "İstanbul", "ılgaz" → "Ilgaz"."""

    def bas(c: str) -> str:
        return {"i": "İ", "ı": "I"}.get(c, c.upper())

    return " ".join(bas(w[:1]) + w[1:] for w in s.split())


def konusu(metin: str) -> str | None:
    """Kullanıcının kendisiyle mi ilgili: "soru", "bildirim" ya da None. Hiçbir şey kaydetmez."""
    d = _duz(metin)
    if "adım adım" in d:
        return None
    if any(kalip.search(d) for _, kalip in _SORU):
        return "soru"
    m = next((m for _, kalip in _BILDIRIM if (m := kalip.match(d)) is not None), None)
    if m is not None:
        return "bildirim" if not _YASAK_DEGER.search(m.group(1).strip()) else None
    o = _tasinma(metin)
    return "bildirim" if o is not None and o.tur == "basla" and durum.yalin_yer(o) else None


def _tasinma(metin: str) -> durum.Olay | None:
    """Yaşadığı yeri değiştiren son Türkçe olay ("İzmir'e taşındım", "Ankara'dan ayrıldım")."""
    return next((o for o in reversed(durum.oku(metin, durum.YASAMA)) if o.tr and o.tur != "hal"), None)


class KullaniciBilgisi:
    def __init__(self, yol: Path | None) -> None:
        self.yol = yol
        self._v: dict[str, Any] = {"acik": True, "bilgiler": []}
        if yol is not None and yol.exists():
            try:
                v = json.loads(yol.read_text(encoding="utf-8"))
                if isinstance(v, dict):
                    self._v = {"acik": bool(v.get("acik", True)), "bilgiler": list(v.get("bilgiler", []))}
            except (OSError, ValueError):
                pass

    def _yaz(self) -> None:
        if self.yol is None:
            return
        self.yol.parent.mkdir(parents=True, exist_ok=True)
        fd, gecici = tempfile.mkstemp(dir=self.yol.parent, prefix=".kullanici-", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(self._v, f, ensure_ascii=False, indent=1)
        os.replace(gecici, self.yol)

    @property
    def acik(self) -> bool:
        return bool(self._v["acik"])

    def ac_kapa(self, acik: bool) -> None:
        self._v["acik"] = acik
        self._yaz()

    def liste(self) -> list[dict[str, Any]]:
        return list(self._v["bilgiler"])

    def bul(self, anahtar: str) -> dict[str, Any] | None:
        return next((b for b in reversed(self._v["bilgiler"]) if b["anahtar"] == anahtar), None)

    def kaydet(self, anahtar: str, deger: str, cumle: str) -> dict[str, Any]:
        b = {
            "id": "kb-" + uuid.uuid4().hex[:10],
            "anahtar": anahtar,
            "deger": deger,
            "cumle": cumle[:200],
            "tarih": time.time(),
        }
        self._v["bilgiler"] = [x for x in self._v["bilgiler"] if x["anahtar"] != anahtar] + [b]
        self._yaz()
        return b

    def sil(self, bid: str) -> bool:
        once = len(self._v["bilgiler"])
        self._v["bilgiler"] = [x for x in self._v["bilgiler"] if x["id"] != bid]
        if len(self._v["bilgiler"]) == once:
            return False
        self._yaz()
        return True

    def hepsini_sil(self) -> int:
        n = len(self._v["bilgiler"])
        self._v["bilgiler"] = []
        self._yaz()
        return n

    @property
    def ad(self) -> str:
        b = self.bul("ad")
        return str(b["deger"]) if b and self.acik else ""

    # ------------------------------------------------------------------ konuşmada
    def cevapla(self, metin: str) -> str | None:
        """Kullanıcı kendisi hakkında bir şey söylüyor ya da soruyorsa cevabı; değilse None."""
        d = _duz(metin)
        if "adım adım" in d:
            return None
        for anahtar, kalip in _SORU:
            if kalip.search(d):
                return self._soru(anahtar)
        for anahtar, kalip in _BILDIRIM:
            m = kalip.match(d)
            if m is None:
                continue
            deger = m.group(1).strip()
            if _YASAK_DEGER.search(deger):
                return None
            if not self.acik:
                return "Anladım."
            if anahtar == "ad":
                deger = _ad_bicimi(deger)
                self.kaydet(anahtar, deger, metin.strip())
                return f"Memnun oldum, {deger}!"
            if anahtar in ("sehir", "memleket"):
                deger = _ad_bicimi(deger)
            self.kaydet(anahtar, deger, metin.strip())
            return f"Tamam{', ' + self.ad if self.ad else ''}."
        return self._tasindi(metin) if self.acik else None

    def _tasindi(self, metin: str) -> str | None:
        """Yeni yer açıksa yaşanan yer değişir; değilse eskisinin yanına sonradan yazılan konur."""
        o = _tasinma(metin)
        if o is None:
            return None
        yer, b = durum.yalin_yer(o) if o.tur == "basla" else "", self.bul("sehir")
        if yer:
            self.kaydet("sehir", _ad_bicimi(yer), metin.strip())
        elif b is not None and (o.tur in ("belirsiz", "basla") or not o.yer or durum.simdiki(
                [(0.0, durum.Olay(durum.YASAMA, "hal", b["deger"], "", "", True)), (1.0, o)])[1] is not None):
            b["sonra"], b["sonra_tarih"] = o.cumle[:200], time.time()
            self._yaz()
        else:
            return None
        if o.cumle.strip(" .!") != metin.strip(" .!"):
            return None  # başka bir şey de yazmış: asıl anlama sürsün
        return f"Tamam{', ' + self.ad if self.ad else ''}."

    def _soru(self, anahtar: str) -> str:
        if not self.acik:
            return "Senin hakkında bir şey hatırlamıyorum; bu, Ayarlar'dan kapatılmış."
        if anahtar == "hepsi":
            bl = self.liste()
            if not bl:
                return "Henüz kendin hakkında bana bir şey söylemedin."
            satirlar = ["Bana kendin hakkında söylediklerin:"]
            satirlar += [
                f"• {ANAHTARLAR.get(b['anahtar'], b['anahtar']).capitalize()}: {b['deger']}"
                + (f" (sonra “{b['sonra']}” yazdın)" if b.get("sonra") else "") for b in bl
            ]
            satirlar.append("Hepsini Ayarlar'dan görebilir, istediğini silebilirsin.")
            return "\n".join(satirlar)
        b = self.bul(anahtar)
        if b is None:
            return f"Bunu bana henüz söylemedin; {ANAHTARLAR[anahtar]} ne?"
        tarih = time.strftime("%d.%m.%Y", time.localtime(b["tarih"]))
        if b.get("sonra"):
            sonra = time.strftime("%d.%m.%Y", time.localtime(b["sonra_tarih"]))
            return (f"Emin değilim: {tarih} tarihinde “{b['cumle']}” demiştin, "
                    f"ama sonra ({sonra}) “{b['sonra']}” yazdın. "
                    f"Şimdi {ANAHTARLAR[anahtar]} neresi?")
        on = {
            "ad": "Adın",
            "yas": "Yaşın",
            "meslek": "Mesleğin",
            "sehir": "Yaşadığın yer",
            "memleket": "Memleketin",
            "dogum_gunu": "Doğum günün",
            "bolum": "Bölümün",
            "okul": "Okulun",
        }[anahtar]
        return f"{on} {b['deger']}; bunu bana {tarih} tarihinde sen söylemiştin."
