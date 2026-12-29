"""Dil hataları. Alanlar metinden ayrı olarak da okunabilir.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: arb.calistirici, arb.cozumleyici, arb.islemler, arb.kelimeler, arb.komut,
        arb.yazici
"""


class DilHatasi(Exception):
    def __init__(self, tur, mesaj, satir=None, sutun=None,
                 beklenen=None, bulunan=None, duzeltme=None):
        super().__init__(mesaj)
        self.tur = tur
        self.mesaj = mesaj
        self.satir = satir
        self.sutun = sutun
        self.beklenen = beklenen
        self.bulunan = bulunan
        self.duzeltme = duzeltme
        self.cikti = []  # hatadan önce yazılan, yakalanmış satırlar

    def alanlar(self):
        """Hatanın metinden ayrı, hazır alanları."""
        return {ad: getattr(self, ad) for ad in
                ("tur", "mesaj", "satir", "sutun", "beklenen", "bulunan", "duzeltme")}

    def __str__(self):
        yer = ""
        if self.satir is not None:
            yer = f" (satır {self.satir}"
            if self.sutun is not None:
                yer += f", sütun {self.sutun}"
            yer += ")"
        satirlar = [f"Hata{yer}: {self.mesaj}"]
        for baslik, deger in (("Beklenen", self.beklenen),
                              ("Bulunan", self.bulunan),
                              ("Düzeltme", self.duzeltme)):
            if deger is not None:
                satirlar.append(f"{baslik}: {deger}")
        return "\n".join(satirlar)
