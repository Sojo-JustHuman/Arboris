"""İsteğe bağlı yerel dil modeli: yalnızca *niyet* çıkarır, cevabı asla vermez.

Kural tabanlı anlayıcı bir cümleyi anlamazsa ve kullanıcı bir yerel model ayarladıysa (ör.
Ollama), modelden cümleyi sabit bir şemaya göre JSON niyetine çevirmesi istenir. Sonra:

1. **Şema denetimi.** Yalnızca izin verilen niyetler ve alanlar kabul edilir; ifade yalnızca
   rakam, işleç ve parantez içerebilir.
2. **Sayı denetimi.** Modelin verdiği her sayı cümlede gerçekten geçmeli (rakamla ya da
   yazıyla). Model bir sayı uydurursa niyet reddedilir.
3. **Cevap Dal'dan gelir.** Niyet Dal'ın çözüm hattına gider; model hiçbir sonucu söyleyemez.
   Sohbet, modelle anlaşılan her hesabın başına "şöyle anladım" yazar ki kullanıcı yanlış
   anlamayı görebilsin.

Ağ bağlantısı yalnızca kullanıcının verdiği adrese (varsayılan ``localhost``) yapılır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: dil.anlama, dil.sema
    Kullananlar: dil.__main__
"""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable

from dal.dil.anlama import Anlamadim, Durum, Niyet, tokenize
from dal.dil.sema import SemaHatasi, json_niyet

Istemci = Callable[[str], str]  # istem → modelin ham cevabı

ISTEM = """Sen bir aritmetik asistanının yalnızca ANLAMA katmanısın. Görevin kullanıcının cümlesini \
aşağıdaki JSON biçimine çevirmek. Asla hesap yapma, asla cevap verme, sonucu yazma.

Alanlar:
  "niyet": "hesap" | "iddia" | "aciklama" | "guven" | "koken" | "yetenek" | "kimsin" | "selam" |
           "tesekkur" | "veda" | "duzeltme" | "onay" | "kip" | "icat" | "genelle" | "unut" | "bilinmiyor"
  "islem": "+" | "-" | "*" | "/" | "^"        (hesap için, tek işlemse)
  "a", "b": sayı ya da "onceki" (önceki sonuç)   (hesap için)
  "ifade": "3+4*5" gibi; yalnızca rakam, + - * / ^ ( ) (çok işlemli hesap için)
  "deger": sayı                               (duzeltme için: kullanıcının doğru dediği)
  "hesap": true | false                       (kip için: hesap yapmasına izin var mı)

Yalnızca cümlede geçen sayıları kullan. Emin değilsen {"niyet": "bilinmiyor"} yaz.

Örnekler:
"on iki ile yediyi çarpar mısın" -> {"niyet": "hesap", "islem": "*", "a": 12, "b": 7}
"bir önceki sonucun yarısı ne" -> {"niyet": "hesap", "islem": "/", "a": "onceki", "b": 2}
"bunu nasıl çıkardın" -> {"niyet": "aciklama"}
"sanırım yanlış, 56 olmalıydı" -> {"niyet": "duzeltme", "deger": 56}
"bugün hava nasıl" -> {"niyet": "bilinmiyor"}

Cümle: """



class ModelAnlayici:
    """Bir dil modeliyle niyet çıkarır. ``istemci`` istem alıp modelin metnini döndüren fonksiyon."""

    ad = "dil modeli"

    def __init__(self, istemci: Istemci) -> None:
        self.istemci = istemci

    def anla(self, metin: str, durum: Durum) -> Niyet:
        try:
            raw = self.istemci(ISTEM + json.dumps(metin, ensure_ascii=False))
            data = json.loads(_first_json(raw))
        except Exception as e:  # ağ, zaman aşımı, bozuk JSON: hepsi "anlamadım"
            return Anlamadim(metin, f"dil modeline ulaşılamadı ya da cevabı okunamadı: {type(e).__name__}")
        try:
            got = json_niyet(data, onceki=durum.son_deger, sayilar=_numbers_in(metin))
        except SemaHatasi as e:
            return Anlamadim(metin, f"dil modelinin cevabı reddedildi: {e}")
        if isinstance(got, Anlamadim):
            return Anlamadim(metin, "dil modeli de anlayamadı")
        result: Niyet = got
        return result


def _numbers_in(metin: str) -> set[float]:
    """Cümlede (rakamla ya da yazıyla) geçen sayılar: modelin uyduramayacağı küme."""
    return {float(t.value) for t in tokenize(metin) if t.kind == "num"}


def _first_json(text: str) -> str:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < start:
        raise ValueError("JSON bulunamadı")
    return text[start:end + 1]


def ollama(model: str, url: str = "http://localhost:11434", timeout: float = 30.0) -> Istemci:
    """Yerel Ollama sunucusu için istemci (``ollama serve`` çalışıyor olmalı)."""

    def call(prompt: str) -> str:
        body = json.dumps({"model": model, "prompt": prompt, "format": "json", "stream": False,
                           "options": {"temperature": 0}}).encode()
        req = urllib.request.Request(f"{url.rstrip('/')}/api/generate", data=body,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return str(json.loads(r.read().decode())["response"])

    return call


__all__ = ["ISTEM", "Istemci", "ModelAnlayici", "ollama"]
