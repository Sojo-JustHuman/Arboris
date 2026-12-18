"""Zor cihaz sınavı: keşif gerçek etkiyi görüyor mu ve olmayanı uyduruyor mu?

``python -m dal.donanim.olcum_zor [başlangıç tohumu] [cihaz sayısı]``

İki takım rastgele cihaz çözülür. Birinde etkiler vardır (bulunan, kaçırılan, yanlış). Ötekinde **hiçbir
etki yoktur** ama sensörler gürültülü, kayan ya da yanıp sönendir: burada bulunan her etki uydurmadır.
Geliştirirken 0–199 tohumları kullanıldı; bildirilen sonuçlar hiç bakılmamış tohumlarladır (10000+).

``python -m dal.donanim.olcum_zor capraz [başlangıç] [sayı]``: kanalların birbirini de etkilediği, her biri
başka türden cihazlar. Ek soru: keşif bitince **her kanal başladığı değerde mi**?

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: donanim.sema, donanim.taklit_zor
    Kullananlar: —
"""

from __future__ import annotations

import sys
from collections.abc import Callable

from dal.donanim.sema import SemaSonucu, semayla_kesfet
from dal.donanim.taklit_zor import rastgele_capraz_cihaz, rastgele_cihaz

# bulunan ilişki türü gizli biçimle çelişmiyor mu? (daha az şey söyleyen tür de doğrudur)
_UYAR = {"olcekli": {"olcekli", "artan", "azalan", "esik", "degisiyor", "oranli", "ikili", "ters"},
         "esik": {"esik", "artan", "azalan", "degisiyor", "ikili", "ters"},
         "egri": {"artan", "azalan", "degisiyor"}, "tepe": {"degisiyor"}}


def olc_zor(baslangic: int, adet: int, kesfet: Callable[..., SemaSonucu] = semayla_kesfet) -> dict[str, int]:
    """Sayılar: gerçek etki, bulunan, yanlış çift, yanlış biçim; gerçek sabit, sabit denen, yanlış sabit;
    etkisiz cihazlarda uydurulan etki ve uydurma görülen cihaz."""
    t = dict.fromkeys(("gercek", "dogru", "yanlis", "bicim_yanlis", "sabit", "sabit_dogru", "sabit_yanlis",
                       "uydurma", "uydurma_cihaz", "cihaz", "yazma"), 0)
    for i in range(baslangic, baslangic + adet):
        c = rastgele_cihaz(i)
        r = kesfet(c)
        gercek = c.gercek_etkiler()
        etki = {(k, s): tur for k, s, tur in r.etkiler()}
        t["cihaz"] += 1
        t["yazma"] += c.yazma
        t["gercek"] += len(gercek)
        t["dogru"] += len(gercek & set(etki))
        t["yanlis"] += len(set(etki) - gercek)
        for (k, s), tur in etki.items():
            if (k, s) not in gercek:
                continue
            aralik = next(b for b in c.kanallar() if b.ad == k)
            # yalnızca 0/1 alabilen kanalda bütün biçimler aynı şeydir
            b = "olcekli" if aralik.ust - aralik.alt <= 1 else str(c.gercek_bicim(k, s))
            yon = {"artan": 1, "azalan": -1}.get(tur)
            if tur not in _UYAR[b] or (tur == "esik" and b == "olcekli" and aralik.ust > 1) \
                    or (yon is not None and yon != c.gercek_yon(k, s)):
                t["bicim_yanlis"] += 1
        sabit = {s for s, hs in r.sema.items() if len(hs) == 1 and hs[0].sabit()}
        t["sabit"] += len(c.sabitler())
        t["sabit_dogru"] += len(sabit & c.sabitler())
        t["sabit_yanlis"] += len(sabit - c.sabitler())
        bos = kesfet(rastgele_cihaz(i, etkili=False)).etkiler()
        t["uydurma"] += len(bos)
        t["uydurma_cihaz"] += bool(bos)
    return t


def olc_capraz(baslangic: int, adet: int, kesfet: Callable[..., SemaSonucu] = semayla_kesfet,
               **kw: object) -> dict[str, int]:
    """Kanal→kanal ve kanal→sensör etkileri ayrı sayılır; ayrıca yerine konmamış kanal kalan cihazlar."""
    t = dict.fromkeys(("cihaz", "kanal_gercek", "kanal_dogru", "sensor_gercek", "sensor_dogru", "yanlis",
                       "uydurma", "geri_birakmadi", "yanlis_suclama", "yazma"), 0)
    for i in range(baslangic, baslangic + adet):
        for etkili in (True, False):
            c = rastgele_capraz_cihaz(i, etkili=etkili)
            r = kesfet(c, **kw)
            bulunan = {(k, s) for k, s, _ in r.etkiler()}
            t["geri_birakmadi"] += c._durum != c.baslangic
            t["yanlis_suclama"] += len(r.geri_alinamaz)
            if not etkili:
                t["uydurma"] += len(bulunan)
                continue
            gercek = c.gercek_etkiler()
            kanal = {e for e in gercek if e[1] in c.baslangic}
            t["cihaz"] += 1
            t["yazma"] += c.yazma
            t["kanal_gercek"] += len(kanal)
            t["kanal_dogru"] += len(kanal & bulunan)
            t["sensor_gercek"] += len(gercek - kanal)
            t["sensor_dogru"] += len((gercek - kanal) & bulunan)
            t["yanlis"] += len(bulunan - gercek)
    return t


def yazdir_capraz(t: dict[str, int]) -> None:
    for ad, baslik in (("kanal", "Kanaldan kanala"), ("sensor", "Kanaldan sensöre")):
        g, d = t[f"{ad}_gercek"], t[f"{ad}_dogru"]
        print(f"{baslik} etki: {g} taneden {d} bulundu (%{100 * d / max(1, g):.1f})")
    print(f"Yanlış etki: {t['yanlis']}; hiç etkisi olmayan {t['cihaz']} cihazda uydurulan: {t['uydurma']}")
    print(f"Başladığı değere dönmeyen cihaz: {t['geri_birakmadi']} / {2 * t['cihaz']}; "
          f"yanlış yere \"geri alınamaz\" denen kanal: {t['yanlis_suclama']}")
    print(f"Etkili cihaz başına ortalama yazma: {t['yazma'] / max(1, t['cihaz']):.0f}")


def yazdir(t: dict[str, int]) -> None:
    print(f"Etkili {t['cihaz']} cihaz: {t['gercek']} gerçek etkiden {t['dogru']} bulundu "
          f"(%{100 * t['dogru'] / max(1, t['gercek']):.1f}); yanlış etki {t['yanlis']}, "
          f"biçimi yanlış {t['bicim_yanlis']}")
    print(f"Sabit sensör: {t['sabit']} taneden {t['sabit_dogru']} tanındı; "
          f"yanlış yere sabit denen {t['sabit_yanlis']}")
    print(f"Hiç etkisi olmayan {t['cihaz']} cihazda uydurulan etki: {t['uydurma']} "
          f"({t['uydurma_cihaz']} cihazda)")
    print(f"Cihaz başına ortalama yazma: {t['yazma'] / max(1, t['cihaz']):.0f}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["capraz"]:
        sayi = [int(x) for x in sys.argv[2:4]]
        ilk_tohum, kac = sayi + [0, 200][len(sayi):]
        yazdir_capraz(olc_capraz(ilk_tohum, kac, ayarlar_arasi=True, tolerans_butce=1500))
        sys.exit()
    bas = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    yazdir(olc_zor(bas, int(sys.argv[2]) if len(sys.argv) > 2 else 200))
