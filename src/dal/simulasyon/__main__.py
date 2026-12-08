"""``python -m dal.simulasyon``: simülasyon deneyi 1'i çalıştırır (asıl iş ``simulasyon.deney1``).

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: simulasyon.deney1
    Kullananlar: —
"""

import sys

from dal.simulasyon.deney1 import main

sys.exit(main())
