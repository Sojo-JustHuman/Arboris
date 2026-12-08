"""``python -m dal.bolucu egit <derlem> --cikti <klasör>``

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: bolucu.hat
    Kullananlar: —
"""

import sys

from dal.bolucu.hat import main

if __name__ == "__main__":
    sys.exit(main())
