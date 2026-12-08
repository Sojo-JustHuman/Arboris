"""Gerçek bir örnek konuşma üretir: her cevap Dal'ın o anki gerçek çıktısıdır, elle düzenlenmez.

Çalıştır:  python tools/ornek_konusma.py > docs/ornek_konusma.md
"""

from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dal.dil.sohbet import Dal
from dal.math import REGION

BOLUMLER: list[tuple[str, list[str]]] = [
    ("Tanışma ve ilk hesaplar", [
        "merhaba", "on iki çarpı yedi kaç?", "nasıl buldun?", "on iki çarpı yedi", "nasıl buldun?",
        "bunu 3 ile çarp", "1000'den 1 çıkar", "48'i 6'ya böl", "(3+4)*5 nedir", "nasıl buldun",
        "5 bölü 0",
    ]),
    ("Yanlış iddiayı kabul etmemek", ["7 çarpı 8 = 57", "12 çarpı 7", "yanlış, 85 olmalı"]),
    ("Kendi yöntemlerini icat etmek", ["kendi yöntemini bul"]),
    ("Hesap yapmadan, yalnızca bildikleriyle", [
        "hesap yapmadan cevapla: 9000'den 1 çıkar", "artık hesaplayabilirsin",
        "@sınama", "hesap yapmadan cevapla", "98765 çarpı 4321", "nasıl buldun?", "emin misin?",
        "nereden biliyorsun?", "1000 bölü 8",
    ]),
    ("Bozuk bir olguyu bulup onarmak", ["@boz", "78 çarpı 7", "yanlış, 546 olmalı", "78 çarpı 7"]),
    ("Yeni bir işlem öğretmek", [
        "artık hesaplayabilirsin", "3 # 4 = 15", "2 # 5 = 12", "5 # 6 kaç", "35", "4 # 2 = 12", "6 # 3 = 24",
        "evet", "8 # 2 kaç", "nasıl buldun", "evet doğru", "9 # 9 kaç", "evet", "10 # 3 kaç",
    ]),
    ("Anlamadığını söylemek", [
        "bugün hava nasıl", "on iki tane yedili grupta toplam kaç kişi var", "karekök 16",
        "ne yapabiliyorsun", "kimsin",
    ]),
]


def main() -> None:
    d = Dal()
    print("# Örnek konuşma")
    print()
    print("Bu dökümü `tools/ornek_konusma.py` üretir; her cevap sistemin gerçek çıktısıdır. "
          "`[...]` ile başlayan satırlar konuşmanın parçası değil, sahnenin hazırlanışıdır.")
    for title, lines in BOLUMLER:
        print()
        print(f"## {title}")
        print()
        for line in lines:
            if line == "@sınama":
                rng = random.Random(1)
                for _ in range(10):
                    d.soyle(f"{rng.randint(100, 9999)} çarpı {rng.randint(100, 9999)}")
                    a, b = sorted((rng.randint(100, 9999), rng.randint(100, 9999)), reverse=True)
                    d.soyle(f"{a} eksi {b}")
                print("> *[Sahne: 20 sıradan çarpma ve çıkarma sorusu soruldu; icat edilen yöntemler "
                      "bu sorularda doğrulayıcıyla sınandı.]*")
                print()
                continue
            if line == "@boz":
                f = d.store.fact(REGION, "*", (7, 8))
                assert f is not None
                kn = dict(f.knowledge)
                kn["result"] = 57
                f.knowledge = kn
                d.store.put(f)
                print("> *[Sahne: hafızadaki 7 × 8 olgusu kasıtlı olarak 57'ye bozuldu. Hesap hâlâ kapalı.]*")
                print()
                continue
            y = d.soyle(line)
            print(f"**Sen:** {line}  ")
            body = y.metin.replace("\n", "  \n")
            print(f"**Dal:** {body}")
            print()


if __name__ == "__main__":
    main()
