"""(Bu dosyanın açıklaması henüz yazılmadı.)

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: arb.komut
    Kullananlar: —
"""

import sys

from .komut import ana

sys.exit(ana(sys.argv[1:]))
