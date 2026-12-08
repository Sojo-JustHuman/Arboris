"""Bilgi: Dal bilgi sorularını ezberinden değil, Vikipedi derleminde arayarak ve kaynağını göstererek cevaplar.

İlke (yoklama ölçümünün sonucu): model ezberinden söylediği bilgide güvenilir değildir. Bilgi
sorusu gelince Dal derlemi arar, bulduğu cümleyi kanıt olarak alıntılar ve kaynağını (madde adı)
yazar. Bulamazsa "bilmiyorum" der; asla uydurmaz.

* ``dizin``: derlemden yerel arama dizini (SQLite FTS5); kullanıcının bilgisayarında kalır.
* ``soru``: bilgi sorusu kalıpları (başkent, nerede, kimdir/nedir).
* ``cevap``: arama, cümle seçme, kanıt ve cevap.
* ``sinav``: derlemin kendi cümlelerinden otomatik sınav (doğruluk, kapsama, uydurmama).

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: —
"""
