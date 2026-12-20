"""Tampon model: Arboris'in kendi dil modeli hazır olana kadar kullanılan **geçici** sohbet katmanı.

Arboris'in değişmez kuralı, içinde başkasının eğittiği bir model olmamasıdır. Tampon bu kurala bilerek
ve sınırlı olarak açılmış tek istisnadır: proje sahibinin kararıyla (2026-12-07), insanların günlük
yazdığı mesajları anlayabilmek için, **geçici** olarak. Sınırları:

1. **Ayrı bölge.** Tampon yalnızca bu pakette yaşar. Arboris'in dallarına, hafızasına, bilgisine,
   belgelerine yazamaz. Tek ve bilinçli esneme (proje sahibinin kararı, 2026-12-08): işe yarayan bir
   çeviriden, cümlenin kendisi değil, cümle ile çeviri arasındaki farkın *anlama kuralları* (dolgu sözcük,
   ek, eş anlam) ``tampon.kurallar`` içinde, "tampon önerisi" etiketiyle, ayrı bir dosyada öğrenilir; ezber
   yoktur. Bilgi ve sohbet cümleleri öğrenilmez; kurallar haritada ayrı görünür, tek tıkla silinir; tampon
   çıkarılırken akıbetlerine o gün karar verilir.
2. **Bilgi vermez.** İki işi vardır: (a) Arboris'in anlamadığı bir mesajı Arboris'in anlayacağı bir isteğe
   çevirmek (cevabı yine Arboris'in kanıtlı çekirdeği verir), (b) gündelik konuşmada (selam, duygu,
   teşekkür, Arboris hakkında sorular) doğal karşılık vermek. Bilgi, sayı, tanım, hesap vermez;
   Arboris'in bilmediği bir şey sorulursa bunu dürüstçe söyler.
   İkinci bilinçli esneme (proje sahibinin kararı, 2026-12-20): Arboris bir şeyin ne olduğunu bilmiyorsa ("hesap
   makinesi yap") tampon onu **tarif eder**, programı tariften Arboris kurar ve kendi denemelerini gösterir.
   Tarif kanıt sayılmaz ve saklanmaz; program ancak kullanıcı "doğru" derse, kaynağı yazılı olarak saklanır.
   Tarifleri saklamak isteyen bunu ayarlardan kendisi için açabilir
   (``tampon_tarifleri.json``; varsayılan kapalı).
   Üçüncü iş, **giydirme** (proje sahibinin kararı, 2026-12-20): çekirdeğin konuşmalardan çıkardığı anlamları akıcı
   cümlelere döker. Çekirdeğin vermediği hiçbir ad, sayı, tarih ya da söz ekleyemez; eklerse yazısı atılır. Dayanak
   cümleler her zaman altta durur, tampon kapalıyken çekirdeğin kendi cevabı gösterilir.
3. **Eğitim verisi olmaz.** Tamponun yazdığı her şey ``yazan: "tampon"`` diye işaretlenir. Arboris'in kendi
   modellerinin eğitim verisine hiçbir zaman girmez (``egitime_uygun``). Tamponun ürettiği ara istekler de
   (çeviriler) Arboris'in kayıtlarına yazılmaz.
4. **Görünür ve kapatılabilir.** Arayüzde tamponun yazdığı ya da anladığı her cevap etiketlidir; ayarlardan
   tek tıkla kapatılır. Kapalıyken Arboris eskisi gibi çalışır.
5. **Yerel.** Model bu bilgisayarda çalışır (Ollama, yalnızca 127.0.0.1); hiçbir mesaj dışarı gitmez.
6. **Çıkış şartı.** Arboris'in kendi modeli ``SURUM_1.md``'deki A1 (anlama, %85) ve B2 (doğal yazı, %80)
   eşiklerini geçtiğinde tampon sistemden **çıkarılır**. Bu şart gevşetilmez.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: arayuz.sunucu
"""

from __future__ import annotations

from typing import Any

YAZAN = "tampon"


def egitime_uygun(mesaj: dict[str, Any]) -> bool:
    """Bir konuşma mesajı Arboris'in kendi modelleri için eğitim verisi olabilir mi? Tamponun yazdığı ya da
    tamponun çevirisiyle ya da tampondan öğrenilmiş kurallarla üretilmiş cevaplar olamaz.
    Konuşma kayıtlarından eğitim verisi çıkaran her kod bunu kullanmalıdır."""
    return not (mesaj.get("yazan") == YAZAN or mesaj.get("tampon") or mesaj.get("kural")
                or mesaj.get("topluluk_modeli"))
