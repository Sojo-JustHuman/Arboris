"""Kanal: Dal'ın aklının donanıma eriştiği tek soyutlama.

Bir kanal, değer yazılabilen ve/veya okunabilen adlandırılmış bir yerdir. Aklın gördüğü şey yalnızca
mekanik yetenektir: bu kanalı okuyabilir miyim, yazabilir miyim, hangi aralıkta? Kanalın *anlamı*
(bu yazma şu okumayı etkiliyor) akla söylenmez; akıl onu keşfeder. Taklit cihaz da gerçek donanım da
aynı arayüzü uygular, bu yüzden akıl hangisinin arkada olduğunu bilmez.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: —
    Kullananlar: arayuz.sunucu, donanim, donanim.bekleme, donanim.ble, donanim.dal,
        donanim.gercek, donanim.kart, donanim.kesif, donanim.olcum_yavas, donanim.sema,
        donanim.taklit, donanim.taklit_zor, donanim.tasiyici, donanim.tolerans
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable


@dataclass(frozen=True)
class KanalBilgi:
    """Bir kanalın mekanik tanıtımı: adı ve ne yapılabildiği. Anlamı yok; anlam keşfedilir."""

    ad: str
    okunur: bool
    yazilir: bool
    alt: int = 0
    ust: int = 255

    def __post_init__(self) -> None:
        if self.alt > self.ust:
            raise ValueError(f"{self.ad}: alt ({self.alt}) üst'ten ({self.ust}) büyük olamaz")
        if not (self.okunur or self.yazilir):
            raise ValueError(f"{self.ad}: bir kanal ya okunur ya yazılır olmalı")


@runtime_checkable
class Kanal(Protocol):
    """Donanımın (gerçek ya da taklit) uyması gereken arayüz. Akıl yalnızca buna konuşur."""

    def kanallar(self) -> list[KanalBilgi]:
        """Cihazın tanıttığı kanallar."""
        ...

    def oku(self, ad: str) -> int:
        """``ad`` kanalının o anki değeri. Kanal okunur değilse hata verir."""
        ...

    def yaz(self, ad: str, deger: int) -> None:
        """``ad`` kanalına ``deger`` yazar. Kanal yazılır değilse hata verir; değer aralığa kısılır."""
        ...
