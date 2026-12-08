"""Hazır paketin (Arboris.exe ve benzerleri) giriş noktası: arayüzü başlatır, tarayıcıyı açar.

Python kurmadan çalışan tek dosya, GitHub Actions'ta PyInstaller ile bu betikten üretilir
(``.github/workflows/paketler.yml``). Arboris'in çekirdeği yalnızca Python'un standart kütüphanesiyle çalışır;
eğitim gibi ağır işler (torch) bu pakete girmez, kaynak koddan kurulumla yapılır.

Paketin içinde ayrı bir Python yoktur. Kum havuzu (Arboris'in kodu sınadığı ayrı süreç) bu yüzden paketin
kendisini ``--dal-kum-havuzu <kod>`` ile çağırır; o zaman sunucu açılmaz, yalnızca kod çalıştırılır.

"Eğitim" ek bileşeni kurulduysa paket, kurulan tam sürümü başlatır (``--yalniz-cekirdek`` ile atlanır).
"""

import sys


def _paket_icin() -> None:  # pragma: no cover - hiç çağrılmaz
    """PyInstaller'a, kum havuzunda çalışan kodun kullanabileceği standart modülleri gösterir."""
    import array, base64, binascii, bisect, calendar, cmath, collections, contextlib, copy, dataclasses  # noqa: F401, E401, I001
    import datetime, decimal, difflib, doctest, enum, fractions, functools, graphlib, hashlib, heapq  # noqa: F401, E401
    import hmac, html, io, itertools, json, keyword, math, numbers, operator, pprint, random, re  # noqa: F401, E401
    import reprlib, statistics, string, struct, textwrap, unicodedata, zlib  # noqa: F401, E401


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--dal-kum-havuzu":
        ortam = {"__name__": "__main__", "__builtins__": __builtins__}
        exec(compile(sys.argv[2], "<dal-kum-havuzu>", "exec"), ortam)  # kum havuzunun kendi kodu
        sys.exit(0)
    # "Eğitim" ek bileşeni kurulduysa (ayrı Python ortamı + tam Arboris; dal.bilesenler) tam sürümü başlat.
    # Tam sürüm modelleri ve arka plan işlerini çalıştırabilir; paket yalnızca çekirdeği taşır.
    if "--yalniz-cekirdek" in sys.argv:
        sys.argv.remove("--yalniz-cekirdek")
    else:
        from dal.bilesenler import ortam_python, tam_surum_hazir

        if tam_surum_hazir():
            import subprocess

            sys.exit(subprocess.call([str(ortam_python()), "-m", "dal.arayuz", *sys.argv[1:]]))
    from dal.arayuz.sunucu import main

    sys.exit(main())
