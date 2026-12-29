"""Komut satırı: python -m dal.arb program.arb

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: arb.calistirici, arb.cozumleyici, arb.hata, arb.kelimeler, arb.yazici
    Kullananlar: arb.__main__
"""
import sys

from . import calistirici
from .cozumleyici import cozumle
from .hata import DilHatasi
from .kelimeler import dokum, oku_parcalar
from .yazici import yaz_program

KIPLER = {"--kelimeler": "kelime", "--words": "kelime", "--ağaç": "tr", "--tree": "en"}
OZELLIK_SECENEKLERI = ("--özellikler", "--properties")


def oku(yol):
    try:
        with open(yol, encoding="utf-8-sig") as dosya:
            return dosya.read()
    except UnicodeDecodeError:
        raise DilHatasi("dosya", f"dosya UTF-8 değil: {yol}",
                        beklenen="UTF-8 dosya", bulunan="başka kodlama",
                        duzeltme="dosyayı UTF-8 olarak kaydedin.") from None
    except OSError:
        raise DilHatasi("dosya", f"dosya okunamadı: {yol}",
                        beklenen="okunabilen bir dosya", bulunan=yol,
                        duzeltme="dosya adını ve yolunu denetleyin.") from None


def calistir(kaynak):
    calistirici.calistir(kaynak, yaz=print)


def kelimeleri_yaz(kaynak):
    for satir in dokum(oku_parcalar(kaynak)):
        print(satir)


def agaci_yaz(kaynak, dil):
    print(yaz_program(cozumle(kaynak), dil), end="")


def ana(argumanlar):
    for akis in (sys.stdout, sys.stderr):
        akis.reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        return _ana(argumanlar)
    except BrokenPipeError:  # çıktıyı okuyan kapandı (| head gibi)
        sys.stdout = None
        return 1
    except KeyboardInterrupt:
        print("Program durduruldu.", file=sys.stderr)
        return 130
    except Exception as beklenmeyen:  # Python hata dökümü kullanıcıya gösterilmez
        print(ic_hata(beklenmeyen), file=sys.stderr)
        return 1


def ic_hata(beklenmeyen):
    ad = type(beklenmeyen).__name__
    if isinstance(beklenmeyen, (MemoryError, RecursionError)):
        return DilHatasi("sınır", "programa bellek ya da derinlik yetmedi.",
                         beklenen="daha küçük bir iş", bulunan=ad,
                         duzeltme="veriyi ya da iç içe yapıyı küçültün.")
    return DilHatasi("dal.arb", "motorun içinde beklenmeyen bir hata oluştu.",
                     beklenen="programın çalışması ya da bir dil hatası", bulunan=ad,
                     duzeltme="bu programı saklayın; hata motorda, programınızda olmayabilir.")


def _ana(argumanlar):
    secenekler = [a for a in argumanlar if a.startswith("--")]
    dosyalar = [a for a in argumanlar if not a.startswith("--")]
    kipler = {KIPLER[s] for s in secenekler if s in KIPLER}
    bilinmeyen = set(secenekler) - set(KIPLER) - set(OZELLIK_SECENEKLERI)
    if len(dosyalar) != 1 or bilinmeyen or len(kipler) > 1:
        print("Kullanım: python -m dal.arb program.arb "
              "[--kelimeler | --ağaç | --tree] [--özellikler]", file=sys.stderr)
        return 2
    try:
        if set(secenekler) & set(OZELLIK_SECENEKLERI):
            raise DilHatasi("eksik", "özellik sınaması henüz yapılmadı.",
                            beklenen="seçeneksiz çalıştırma", bulunan="--özellikler",
                            duzeltme="--özellikler seçeneğini kaldırın.")
        kaynak = oku(dosyalar[0])
        if not kipler:
            calistir(kaynak)
        elif kipler == {"kelime"}:
            kelimeleri_yaz(kaynak)
        else:
            agaci_yaz(kaynak, kipler.pop())
    except DilHatasi as hata:
        sys.stdout.flush()  # hatadan önce yazılanlar önce görünsün
        print(hata, file=sys.stderr)
        return 1
    return 0
