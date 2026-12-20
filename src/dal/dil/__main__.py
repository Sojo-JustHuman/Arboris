"""Komut satırında Dal ile konuşma.

    python -m dal.dil                         # hafıza: ~/.dal/hafiza.jsonl
    python -m dal.dil --hafiza benim.jsonl
    python -m dal.dil --model qwen2.5:7b      # anlamadığı cümlelerde yerel Ollama modelinden niyet ister
    python -m dal.dil --gecici                # hafıza dosyası olmadan (her şey oturumla biter)
    python -m dal.dil --anlama-modeli yok     # kurulu anlama modellerini kullanma, yalnızca kurallar

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: bilgi.dizin, dil.anlayicilar, dil.llm, dil.sohbet, kod.acikla
    Kullananlar: —
"""

from __future__ import annotations

import argparse
import contextlib
import sys
from pathlib import Path

from dal.dil.anlayicilar import OTOMATIK, hazirla, soz_hazirla
from dal.dil.sohbet import Dal


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m dal.dil", description="Dal ile Türkçe konuşma")
    ap.add_argument("--hafiza", default=str(Path.home() / ".dal" / "hafiza.jsonl"),
                    help="öğrenilenlerin tutulduğu dosya (varsayılan: ~/.dal/hafiza.jsonl)")
    ap.add_argument("--gecici", action="store_true", help="hafızayı diske yazma")
    ap.add_argument("--anlama-modeli", default=OTOMATIK,
                    help="kuralların anlamadığı cümlelerde denenecek kendi modellerimiz. 'otomatik' (varsayılan): "
                         "~/.dal/anlama'ya kurulmuş uzlaşma modelleri varsa onlar; 'yok': yalnızca kurallar; ya da "
                         ".dalm yolları (virgülle birkaç tane verilirse yalnızca hepsi aynı anlamda birleşince kabul)")
    ap.add_argument("--soz-modeli", default=OTOMATIK,
                    help="cevapları yazan söz modeli: 'otomatik' (kuruluysa), 'yok' (kalıp cevaplar) ya da .dalm yolu")
    ap.add_argument("--bilgi", default="otomatik",
                    help="bilgi soruları için Vikipedi dizini: 'otomatik' (kuruluysa), 'yok' ya da dizin yolu")
    ap.add_argument("--soz-cihaz", default=None,
                    help="söz modelinin çalışacağı yer: auto, cpu ya da cuda (arkada eğitim sürerken cpu)")
    ap.add_argument("--model", default=None, help="yerel Ollama modeli (ör. qwen2.5:7b); yalnızca anlamak için")
    ap.add_argument("--ollama", default="http://localhost:11434", help="Ollama adresi")
    ap.add_argument("--hesap-kapali", action="store_true", help="hesap yapmadan, yalnızca bildikleriyle başla")
    ap.add_argument("--kaydet", nargs="?", const=str(Path.home() / ".dal" / "anlasilmayan.jsonl"), default=None,
                    help="anlaşılmayan cümleleri yerel bir dosyaya yaz (etiketlemek için; varsayılan kapalı)")
    args = ap.parse_args(argv)

    anlayicilar, anlama_satiri = hazirla(args.anlama_modeli)
    soz, soz_satiri = soz_hazirla(args.soz_modeli, args.soz_cihaz)
    if args.model:
        from dal.dil.llm import ModelAnlayici, ollama
        anlayicilar.append(ModelAnlayici(ollama(args.model, args.ollama)))
    hafiza = None
    if not args.gecici:
        Path(args.hafiza).parent.mkdir(parents=True, exist_ok=True)
        hafiza = args.hafiza
    from dal.bilgi.dizin import bilgi_hazirla

    bilgi, bilgi_satiri = bilgi_hazirla(args.bilgi)
    dal = Dal(hafiza, anlayicilar=anlayicilar, hesap=not args.hesap_kapali, kayit=args.kaydet,
              soz=soz, bilgi=bilgi)
    from dal.kod.acikla import arka_planda_hazirla

    arka_planda_hazirla(sakla=not args.gecici)
    with contextlib.suppress(ImportError):
        import readline  # noqa: F401 — satır düzenleme ve geçmiş için
    if dal.karantina_notu:
        print(dal.karantina_notu)
    print(anlama_satiri)
    print(soz_satiri)
    print(bilgi_satiri)
    print("Dal hazır. Çıkmak için “görüşürüz” yaz." + (f" Hafıza: {hafiza}" if hafiza else " (geçici hafıza)"))
    while True:
        try:
            line = input("sen> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not line:
            continue
        y = dal.soyle(line)
        print("dal> " + y.metin.replace("\n", "\n     "))
        if y.bitti:
            return 0


if __name__ == "__main__":
    sys.exit(main())
