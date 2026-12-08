"""``python -m dal.derlem hazirla <döküm> --cikti <klasör>``

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: derlem.hat
    Kullananlar: —
"""

import sys

from dal.derlem.hat import main

if __name__ == "__main__":
    sys.exit(main())
