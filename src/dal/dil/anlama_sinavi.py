"""Anlama sınavı: "Arboris derdimi yüzde kaç anlıyor?"

Sınavın soruları kullanıcının Arboris'e **gerçekten yazdığı** mesajlardır (``~/.dal/konusmalar``).
Arboris her mesajı nasıl anladığını kısa bir cümleyle söyler ("hesap: 47 × 36", "bilgi sorusu:
fotosentez", "anlamadım"…); kullanıcı "doğru anlıyor / yanlış anlıyor" diye işaretler, isterse ne
demek istediğini yazar. Puan: doğru işaretlenenlerin etiketlilere oranı.

Dürüstlük kuralları:

* Arboris bir mesajı artık **farklı** anlıyorsa eski etiket geçmez: o soru "değişti" olur ve yeniden
  işaretlenmeyi bekler. Puan yalnızca şu anki anlamaya verilen etiketlerden hesaplanır.
* Puanın günlük geçmişi tutulur (``sinav_gecmisi.jsonl``): ilerleme ya da durgunluk görünür.
* Mesajlar ve etiketler yalnızca bu bilgisayarda kalır. Kullanıcının "ne demek istedim" yazdıkları,
  insan yazımı oldukları için anlama modelinin en değerli eğitim verisidir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: arayuz.sunucu, dil.anlama_karsilastir
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

VARSAYILAN = Path.home() / ".dal" / "anlama"
_SADECE_ONAY = re.compile(r"^\W*(evet|hayır|hayir|tamam|ok|olur|teşekkürler|tesekkurler|sağol|sagol|\d+)\W*$", re.I)

NIYET_ADI = {
    "hesap": "hesap", "bilgi": "bilgi sorusu", "kod": "kod yazma isteği", "kod_acikla": "kod açıklama isteği",
    "iddia": "bana bir sonucu öğretiyorsun", "duzeltme": "cevabımı düzeltiyorsun", "aciklama": "nasıl bulduğumu soruyorsun",
    "guven": "ne kadar emin olduğumu soruyorsun", "kip": "hesap modunu değiştiriyorsun", "genelle": "kural çıkarmamı istiyorsun",
    "onay": "cevabımı onaylıyorsun", "koken": "nereden öğrendiğimi soruyorsun", "yetenek": "neler yapabildiğimi soruyorsun",
    "kimsin": "kim olduğumu soruyorsun", "selam": "selamlaşma", "tesekkur": "teşekkür", "veda": "vedalaşma",
    "icat": "yeni bir işlem icat etmemi istiyorsun", "unut": "bir şeyi unutmamı istiyorsun",
    "bilinmiyor": "anlamadım", "uzunluk": "cevapların uzunluğunu ayarlıyorsun",
    "ayrinti": "bir şeyi daha ayrıntılı anlatmamı istiyorsun",
    "yetenek_sorusu": "bir şeyi yapıp yapamadığımı soruyorsun",
    "gecmis": "daha önce yazdığın bir şeyi soruyorsun", "kendinden": "kendinle ilgili bir şey anlatıyorsun",
    "buyuk_program": "kullanıcıyla konuşan bir program istiyorsun; nasıl olacağını senden öğrenmem gerekiyor",
    "etkilesim": "tarif ettiğin, kullanıcıyla konuşan programı istiyorsun",
}


NIYET_ADI_EN = {
    "hesap": "calculation", "bilgi": "factual question", "kod": "request to write code",
    "kod_acikla": "request to explain code", "iddia": "you're teaching me a result", "duzeltme": "you're correcting my answer",
    "aciklama": "you're asking how I found it", "guven": "you're asking how sure I am",
    "kip": "you're switching calculation mode", "genelle": "you want me to infer a rule", "onay": "you're confirming my answer",
    "koken": "you're asking where I learned it", "yetenek": "you're asking what I can do", "kimsin": "you're asking who I am",
    "selam": "greeting", "tesekkur": "thanks", "veda": "goodbye", "icat": "you want me to invent an operation",
    "unut": "you want me to forget something", "bilinmiyor": "I didn't understand", "uzunluk": "you're setting answer length",
    "ayrinti": "you want me to explain something in more detail",
    "yetenek_sorusu": "you're asking whether I can do something",
    "gecmis": "you're asking about something you wrote before", "kendinden": "you're telling me something about yourself",
    "buyuk_program": "you want a program that talks to its user; I need you to describe it",
    "etkilesim": "you want the program you described, one that talks to its user",
}


def ozet_metni(k: dict[str, Any], dil: str = "tr") -> str:
    """Anlama kaydını okunur bir cümleye çevirir. Karşılaştırma için kanonik biçim Türkçedir (``dil="tr"``);
    İngilizce yalnızca arayüzde gösterilir."""
    n = str(k.get("niyet", "bilinmiyor"))
    if dil == "en":
        return _ozet_en(n, k)
    if n == "uzun_istek":
        parcalar = [f"{i}) {m}" for i, m in enumerate(k.get("istekler", []), 1)]
        amac = f" (amaç: {k['amac']})" if k.get("amac") else ""
        return f"uzun istek{amac}, şu maddelere ayırdım: " + "; ".join(parcalar)
    ad = NIYET_ADI.get(n, n)
    if n == "hesap":
        if "ifade" in k:
            return f"hesap: {str(k['ifade']).replace('*', '×').replace('/', '÷')}"
        isaret = {"*": "×", "/": "÷"}.get(str(k.get("islem")), k.get("islem"))
        return f"hesap: {k.get('a')} {isaret} {k.get('b')}"
    if n == "bilgi":
        return f"bilgi sorusu: “{k.get('konu')}” ({k.get('tur')})"
    if n == "iddia":
        return f"bana öğretiyorsun: {k.get('a')} {k.get('islem')} {k.get('b')} = {k.get('deger')}"
    if n == "kod":
        return f"kod yazma isteği ({k.get('dil') or 'dil belirtilmemiş'}, {k.get('ornek', 0)} örnek)"
    if n == "ogretilmis":
        return f"bana öğrettiğin programı istiyorsun: “{k.get('ad')}”"
    if n == "ogretme":
        return f"bana örnekle bir program öğretiyorsun: “{k.get('ad')}” ({k.get('ornek', 0)} örnek)"
    if n == "kod_acikla":
        return f"kod açıklama isteği ({k.get('ad') or str(k.get('satir', 0)) + ' satır kod'})"
    return ad


def _ozet_en(n: str, k: dict[str, Any]) -> str:
    if n == "uzun_istek":
        parcalar = [f"{i}) {m}" for i, m in enumerate(k.get("istekler", []), 1)]
        amac = f" (goal: {k['amac']})" if k.get("amac") else ""
        return f"long request{amac}, split into: " + "; ".join(parcalar)
    if n == "hesap":
        if "ifade" in k:
            return f"calculation: {str(k['ifade']).replace('*', '×').replace('/', '÷')}"
        isaret = {"*": "×", "/": "÷"}.get(str(k.get("islem")), k.get("islem"))
        return f"calculation: {k.get('a')} {isaret} {k.get('b')}"
    if n == "bilgi":
        return f"factual question: “{k.get('konu')}”"
    if n == "iddia":
        return f"you're teaching me: {k.get('a')} {k.get('islem')} {k.get('b')} = {k.get('deger')}"
    if n == "kod":
        return f"request to write code ({k.get('dil') or 'no language given'}, {k.get('ornek', 0)} examples)"
    if n == "ogretilmis":
        return f"you want the program you taught me: “{k.get('ad')}”"
    if n == "ogretme":
        return f"you're teaching me a program by example: “{k.get('ad')}” ({k.get('ornek', 0)} examples)"
    if n == "kod_acikla":
        return f"request to explain code ({k.get('ad') or str(k.get('satir', 0)) + ' lines'})"
    return NIYET_ADI_EN.get(n, n)


def _kimlik(metin: str) -> str:
    return hashlib.sha256(" ".join(metin.split()).casefold().encode()).hexdigest()[:12]


class Sinav:
    def __init__(self, klasor: str | Path | None = None) -> None:
        self.klasor = Path(klasor) if klasor is not None else VARSAYILAN
        self.yol = self.klasor / "sinav.json"
        self.gecmis_yolu = self.klasor / "sinav_gecmisi.jsonl"
        self.sorular: list[dict[str, Any]] = []
        if self.yol.exists():
            self.sorular = json.loads(self.yol.read_text(encoding="utf-8")).get("sorular", [])

    def kaydet(self) -> None:
        self.klasor.mkdir(parents=True, exist_ok=True)
        gecici = self.yol.with_suffix(".yaziliyor")
        gecici.write_text(json.dumps({"surum": 1, "sorular": self.sorular}, ensure_ascii=False, indent=1),
                          encoding="utf-8")
        gecici.replace(self.yol)

    def topla(self, konusmalar: str | Path) -> int:
        """Konuşma geçmişindeki kullanıcı mesajlarını sınava ekler (tekrarsız). Yeni soru sayısını döndürür."""
        var = {s["id"] for s in self.sorular}
        yeni = 0
        for dosya in sorted(Path(konusmalar).glob("*.json")):
            try:
                k = json.loads(dosya.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            for m in k.get("mesajlar", []):
                metin = str(m.get("metin", "")).strip()
                if m.get("rol") != "ben" or len(metin.split()) < 2 or len(metin) > 4000 or _SADECE_ONAY.match(metin):
                    continue
                kid = _kimlik(metin)
                if kid in var:
                    continue
                var.add(kid)
                self.sorular.append({"id": kid, "metin": metin, "kaynak": dosya.stem, "eklendi": time.time(),
                                     "etiket": None})
                yeni += 1
        if yeni:
            self.kaydet()
        return yeni

    def etiketle(self, sid: str, dogru: bool, anlama: str, kastettigim: str = "") -> bool:
        for s in self.sorular:
            if s["id"] == sid:
                s["etiket"] = {"dogru": bool(dogru), "anlama": anlama, "kastettigim": kastettigim.strip()[:2000],
                               "zaman": time.time()}
                self.kaydet()
                return True
        return False

    def durum(self, anla: Callable[[str], str], goster: Callable[[str], str] | None = None) -> dict[str, Any]:
        """Her soru için Arboris'in **şu anki** anlaması ve etiketle karşılaştırması; puan ve geçmiş."""
        sorular, sayi = [], {"dogru": 0, "yanlis": 0, "degisti": 0, "bekliyor": 0}
        for s in self.sorular:
            try:
                simdi = anla(s["metin"])
            except Exception as hata:  # tek bir mesaj sınavı bozmamalı
                simdi = f"(anlamaya çalışırken hata: {type(hata).__name__})"
            et = s.get("etiket")
            if et is None:
                d = "bekliyor"
            elif et.get("anlama") != simdi:
                d = "degisti"
            else:
                d = "dogru" if et.get("dogru") else "yanlis"
            sayi[d] += 1
            sorular.append({**s, "simdi": simdi, "simdi_goster": goster(s["metin"]) if goster else simdi, "durum": d})
        etiketli = sayi["dogru"] + sayi["yanlis"]
        puan = round(100 * sayi["dogru"] / etiketli) if etiketli else None
        if puan is not None:
            self._gecmise_yaz(puan, etiketli)
        return {"puan": puan, "sayi": sayi, "sorular": sorular, "gecmis": self.gecmis()}

    def gecmis(self) -> list[dict[str, Any]]:
        if not self.gecmis_yolu.exists():
            return []
        return [json.loads(s) for s in self.gecmis_yolu.read_text(encoding="utf-8").splitlines() if s.strip()]

    def _gecmise_yaz(self, puan: int, etiketli: int) -> None:
        """Günde bir kayıt: aynı günün kaydı güncellenir (gün içindeki son durum kalır)."""
        bugun = time.strftime("%Y-%m-%d")
        g = [x for x in self.gecmis() if x.get("tarih") != bugun]
        g.append({"tarih": bugun, "puan": puan, "etiketli": etiketli})
        self.klasor.mkdir(parents=True, exist_ok=True)
        self.gecmis_yolu.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in g), encoding="utf-8")
