"""Donanım keşfi: Dal, bilmediği bir cihazı deneyerek, kanıtla ve içine girmeden çözer.

Cihaza erişim tek bir soyutlamadan geçer: **kanal** (``kanal.py``). Bir köprü kartın bacağı, bir
Bluetooth değeri ya da bir USB komutu; Dal'ın aklı için hepsi aynı tür kanaldır. Böylece aynı akıl,
duyusu ve eli değişse de değişmeden çalışır. Gerçek donanım gelmeden önce aklı kurup sınamak için
bir **taklit cihaz** (``taklit.py``) vardır: gizli kablolaması olan, ama o kablolamayı biz yazdığımız
için doğru cevabını bildiğimiz bir yazılım cihazı. En basit **keşif** döngüsü (``kesif.py``) kanalları
okur, küçük bir değer yazar, neyin değiştiğini gözler ve "şu eylem şu gözlemi değiştirdi" etkisini
kanıtıyla çıkarır.

Kural: keşif yalnızca sahip olunan ya da izinli cihazlarda yapılır; geri alınabilir, küçük adımlarla.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: donanim.kanal, donanim.kesif, donanim.taklit
    Kullananlar: —
"""

from dal.donanim.kanal import Kanal, KanalBilgi
from dal.donanim.kesif import Etki, karsilastir, kesfet
from dal.donanim.taklit import GizliBaglanti, TaklitCihaz, basit_cihaz

__all__ = ["Etki", "GizliBaglanti", "Hipotez", "Kanal", "KanalBilgi", "SemaSonucu", "TaklitCihaz",
           "basit_cihaz", "karsilastir", "kesfet", "mandal_cihaz", "ornek_cihaz", "semayla_kesfet", "tahmin"]
