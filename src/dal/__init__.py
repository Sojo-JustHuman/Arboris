"""Dal — açık, sınırlı ve kanıtlı dallar üzerinde çalışan akıl yürütme motoru.

Bu paket tasarım belgesindeki A1 aşamasının (dal çekirdeği) Python sürümüdür.
Çekirdek ileride Rust'a taşınacağı için genel arayüz küçük ve kararlı tutulur.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.boundary, core.branch, core.evidence, core.lifecycle, core.store
    Kullananlar: arayuz.sunucu, bilesenler, dil.sohbet
"""

from dal.core.boundary import Boundary, BoundaryKind
from dal.core.branch import Branch, BranchKind, Provenance
from dal.core.evidence import Evidence, Outcome
from dal.core.lifecycle import LifecycleConfig, State
from dal.core.store import BranchStore, Tier

URUN_ADI = "Arboris"  # ürünün adı; sistemin içindeki bilgi birimleri "dal" olarak kalır
#: GitHub deposu (katkı formu için). Boşsa projenin .git ayarından okunur.
PROJE_ADRESI = "https://github.com/Sojo-JustHuman/Arboris"

__all__ = [
    "URUN_ADI",
    "Boundary",
    "BoundaryKind",
    "Branch",
    "BranchKind",
    "BranchStore",
    "Evidence",
    "LifecycleConfig",
    "Outcome",
    "Provenance",
    "State",
    "Tier",
]

__version__ = "0.1.0"
