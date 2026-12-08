"""``python -m dal.arayuz``: yerel sohbet ekranını başlatır (asıl iş ``arayuz.sunucu``).

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: arayuz.sunucu
    Kullananlar: —
"""

import sys

from dal.arayuz.sunucu import main

sys.exit(main())
