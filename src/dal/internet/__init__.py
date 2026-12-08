"""İnternetli sohbet: Arboris'in yalnızca kullanıcının bilerek açtığı ayrı pencerede internete çıkması.

Proje sahibinin kararı (2026-12-08): ana pencerede Arboris tamamen çevrimdışıdır ve "hiçbir şey bilgisayardan
çıkmaz" kuralı orada aynen geçerlidir. İnternet yalnızca kullanıcının ayrıca açtığı "İnternetli sohbet"
penceresinde vardır; pencere açılırken bunu açıkça söyler, yaptığı her bağlantı sohbette satır satır görünür.

Kurallar:

1. **Yalnızca bu pencere.** Ana penceredeki konuşmalar, belgeler ve hafıza internete gönderilmez; giden tek
   şey bu penceredeki isteğin konusudur (ör. aranan kavramın adı).
2. **Yalnızca bilinen kaynaklar ve kullanıcının verdiği adres.** Kendiliğinden genel web araması yapılmaz.
   Bağlanılabilen yerler: tr/en.wikipedia.org (bilgi), docs.python.org (Python belgeleri) ve kullanıcının
   mesajında açıkça yazdığı adres. Her bağlantı kaydedilir ve gösterilir.
3. **Kopyalamak yok; bak, çalıştır, anla, öğren.** İnternetten gelen hiçbir şey "kaynak öyle diyor" diye
   öğrenilmez. Python belgesindeki örnekler Arboris'in kum havuzunda çalıştırılır, sonuç belgeyle
   karşılaştırılır; yalnızca tutan bilgi "internetten, sınandı" diye öğrenilir. Sınanamayan bilgi (ör.
   Vikipedi özeti) yalnızca kaynağı, tarihi ve lisansıyla aktarılır; dal olmaz.
4. **Öğrenilen kalır, internet gerekmez.** Sınanarak öğrenilen bir şey sonra her pencerede, internetsiz
   kullanılır.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: internet.getir
"""

from __future__ import annotations

IZINLI_SITELER = ("tr.wikipedia.org", "en.wikipedia.org", "docs.python.org")
