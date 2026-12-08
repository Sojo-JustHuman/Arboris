"""Bayt yedekli BPE: eğitim, kodlama, çözme ve kendi dosya biçimimiz.

Sözlük düzeni (kimlikler sabittir, dosyada da bu sırayla yazılır):

    0..3            özel: <pad> <bos> <eos> <unk>
    4..259          bayt yedeği: <0x00> … <0xFF>  (temel alfabede olmayan karakterler bunlarla yazılır)
    260..           temel alfabe (derlemde yeterince sık geçen karakterler, ``▁`` dahil)
    sonra           birleştirmeler, öğrenildikleri sırayla

Birleştirmeler sıralı olduğu için **tek bir eğitimden her boyda sözlük** çıkar: ilk N birleştirmeyi
almak, aynı veriyle N birleştirmelik eğitimin vereceği sözlüğün aynısıdır. Ölçüm bunu kullanarak
birkaç sözlük boyunu tek eğitimle karşılaştırır.

Eğitim algoritması: ön parça türleri (sıklıklarıyla) üzerinde artımlı BPE. Her çiftin sayısı ve
hangi sözcüklerde geçtiği tutulur; bir birleştirme yalnızca o çifti içeren sözcükleri yeniden
hesaplar. En sık çift, tembel silmeli bir yığından alınır. Eşitlikte küçük kimlikli çift seçilir,
yani sonuç belirlenimlidir.

Rakamlar, ``\\n``/``\\t`` ve temel alfabe dışı karakterler **atomiktir**: hiçbir birleştirmeye girmez.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: bolucu.on_bolme
    Kullananlar: bolucu, bolucu.hat, kodmodel.bolucu, onegitim.anlama, onegitim.kodla,
        onegitim.soz, onegitim.uret, onegitim.yokla
"""

from __future__ import annotations

import heapq
import json
from collections import Counter
from collections.abc import Callable, Iterable
from itertools import pairwise
from pathlib import Path
from typing import Any

from dal.bolucu.on_bolme import BOSLUK, isaretli_mi, normalle, on_parcalar

OZEL = ["<pad>", "<bos>", "<eos>", "<unk>"]
BAYT0 = len(OZEL)
TEMEL0 = BAYT0 + 256
BICIM = "dal-bolucu"
SURUM = 1


def _bayt_adi(b: int) -> str:
    return f"<0x{b:02X}>"


def _atomik_mi(ch: str) -> bool:
    return ch.isdigit() or ch.isspace()


def _karakterler(p: str) -> list[tuple[str, bool]]:
    """Ön parçanın karakterleri ve her birinin sözlükle yazılıp yazılamayacağı.

    Gerçek (işaret olmayan) ``▁`` ve ``" "`` hiçbir zaman sözlükle yazılmaz: bayt yedeğine gider.
    Böylece kodlanmış dizide her sözlük ``▁``'si kesinlikle bir boşluk işaretidir.
    """
    isaret = isaretli_mi(p)
    return [(ch, (i == 0 and isaret) or (ch != BOSLUK and ch != " ")) for i, ch in enumerate(p)]


# --------------------------------------------------------------------------------------- eğitim


def temel_alfabe(karakterler: Counter[str], kapsama: float = 0.9999, en_az: int = 50) -> list[str]:
    """Derlemdeki karakterlerin ``kapsama`` oranını karşılayan en sık karakterler (en az ``en_az`` kez).

    Geri kalan nadir karakterler (seyrek yazı sistemleri, simgeler) bayt yedeğiyle yazılır.
    """
    toplam = sum(karakterler.values())
    secilen: list[str] = []
    birikmis = 0
    for ch, n in sorted(karakterler.items(), key=lambda kv: (-kv[1], kv[0])):
        if birikmis >= kapsama * toplam or n < en_az:
            break
        if ch != " ":
            secilen.append(ch)
        birikmis += n
    if BOSLUK not in secilen:
        secilen.append(BOSLUK)
    return sorted(secilen)


def egit(
    turler: Iterable[tuple[str, int]],
    alfabe: list[str],
    birlestirme_sayisi: int,
    *,
    ilerleme: Callable[[int, int, int], None] | None = None,
) -> list[tuple[str, str]]:
    """Ön parça türlerinden (metin, sıklık) BPE birleştirmeleri öğrenir.

    Dönen liste ``(sol, sag)`` metin çiftleridir; birleşik parça ``sol + sag``'dir.
    """
    sembol: dict[str, int] = {ch: i for i, ch in enumerate(alfabe)}
    metinler: list[str] = list(alfabe)
    atomik: set[int] = {i for ch, i in sembol.items() if _atomik_mi(ch)}
    ATOM = -1  # alfabe dışı karakter: atomik, sözlükte yok

    sozcukler: list[list[int]] = []
    siklik: list[int] = []
    for metin, n in turler:
        s = [sembol.get(ch, ATOM) if ok else ATOM for ch, ok in _karakterler(metin)]
        if len(s) < 2:
            continue
        sozcukler.append(s)
        siklik.append(n)

    def birlesebilir(a: int, b: int) -> bool:
        return a >= 0 and b >= 0 and a not in atomik and b not in atomik

    cift_sayi: dict[tuple[int, int], int] = {}
    cift_yer: dict[tuple[int, int], set[int]] = {}
    for wi, s in enumerate(sozcukler):
        n = siklik[wi]
        for a, b in pairwise(s):
            if birlesebilir(a, b):
                k = (a, b)
                cift_sayi[k] = cift_sayi.get(k, 0) + n
                yer = cift_yer.get(k)
                if yer is None:
                    cift_yer[k] = {wi}
                else:
                    yer.add(wi)

    yigin = [(-c, a, b) for (a, b), c in cift_sayi.items()]
    heapq.heapify(yigin)
    sonuc: list[tuple[str, str]] = []

    while len(sonuc) < birlestirme_sayisi and yigin:
        negc, a, b = heapq.heappop(yigin)
        k = (a, b)
        if cift_sayi.get(k, 0) != -negc or negc == 0:
            continue  # bayat kayıt
        yeni = len(metinler)
        metinler.append(metinler[a] + metinler[b])
        sonuc.append((metinler[a], metinler[b]))
        degisen: dict[tuple[int, int], int] = {}

        for wi in list(cift_yer.pop(k, ())):
            s = sozcukler[wi]
            n = siklik[wi]
            # eski çiftleri düş
            for x, y in pairwise(s):
                if birlesebilir(x, y):
                    kk = (x, y)
                    cift_sayi[kk] -= n
                    degisen[kk] = 1
            # birleştir (soldan sağa, örtüşmesiz)
            t: list[int] = []
            i = 0
            while i < len(s):
                if i + 1 < len(s) and s[i] == a and s[i + 1] == b:
                    t.append(yeni)
                    i += 2
                else:
                    t.append(s[i])
                    i += 1
            sozcukler[wi] = t
            # yeni çiftleri ekle
            for x, y in pairwise(t):
                if birlesebilir(x, y):
                    kk = (x, y)
                    cift_sayi[kk] = cift_sayi.get(kk, 0) + n
                    degisen[kk] = 1
                    yer = cift_yer.get(kk)
                    if yer is None:
                        cift_yer[kk] = {wi}
                    else:
                        yer.add(wi)
        cift_sayi.pop(k, None)
        for kk in degisen:
            c = cift_sayi.get(kk, 0)
            if c > 0:
                heapq.heappush(yigin, (-c, kk[0], kk[1]))
            else:
                cift_sayi.pop(kk, None)
                cift_yer.pop(kk, None)
        if ilerleme is not None:
            ilerleme(len(sonuc), birlestirme_sayisi, -negc)
    return sonuc


# --------------------------------------------------------------------------------------- bölücü


class Bolucu:
    """Eğitilmiş BPE ile metni kimliklere çevirir ve geri çözer."""

    def __init__(self, alfabe: list[str], birlestirmeler: list[tuple[str, str]],
                 bilgi: dict[str, Any] | None = None, boyut: int | None = None) -> None:
        if boyut is not None:
            n = boyut - TEMEL0 - len(alfabe)
            if n < 0:
                raise ValueError(f"boyut en az {TEMEL0 + len(alfabe)} olmalı")
            birlestirmeler = birlestirmeler[:n]
        self.alfabe = list(alfabe)
        self.birlestirmeler = list(birlestirmeler)
        self.bilgi = dict(bilgi or {})
        self.parcalar: list[str] = OZEL + [_bayt_adi(b) for b in range(256)] + self.alfabe
        self.parcalar += [sol + sag for sol, sag in self.birlestirmeler]
        # Metin → kimlik yalnızca alfabe ve birleşimler için. Özel ve bayt adları burada yok: derlemde
        # "<pad>" yazısı geçse bile o yazı sıradan parçalarla kodlanır, özel kimliğe dönüşmez.
        # Aynı metni veren iki birleşim olabilir ("a"+"bc", "ab"+"c"); ilk öğrenilen kullanılır.
        self.kimlik: dict[str, int] = {}
        for i in range(TEMEL0, len(self.parcalar)):
            self.kimlik.setdefault(self.parcalar[i], i)
        self._alfabe_kimlik = {ch: TEMEL0 + i for i, ch in enumerate(self.alfabe)}
        self._sira: dict[tuple[int, int], int] = {}
        for r, (sol, sag) in enumerate(self.birlestirmeler):
            self._sira[(self.kimlik[sol], self.kimlik[sag])] = r
        self._birlesik: dict[tuple[int, int], int] = {
            (self.kimlik[s], self.kimlik[g]): self.kimlik[s + g] for s, g in self.birlestirmeler
        }
        self._onbellek: dict[str, tuple[int, ...]] = {}

    @property
    def boyut(self) -> int:
        return len(self.parcalar)

    # ---- kodlama

    def _on_parca(self, p: str) -> tuple[int, ...]:
        hazir = self._onbellek.get(p)
        if hazir is not None:
            return hazir
        s: list[int] = []
        atom: set[int] = set()  # s içinde atomik konumlar
        for ch, ok in _karakterler(p):
            i = self._alfabe_kimlik.get(ch) if ok else None
            if i is None:
                for b in ch.encode("utf-8"):
                    atom.add(len(s))
                    s.append(BAYT0 + b)
            else:
                if _atomik_mi(ch):
                    atom.add(len(s))
                s.append(i)
        if not atom or len(atom) < len(s):
            s = self._uygula(s, atom)
        sonuc = tuple(s)
        if len(self._onbellek) < 500_000:
            self._onbellek[p] = sonuc
        return sonuc

    def _uygula(self, s: list[int], atom: set[int]) -> list[int]:
        # Atomik konumlar birleştirme sınırıdır: diziyi onlardan bölüp her parçaya BPE uygula.
        if atom:
            out: list[int] = []
            parca: list[int] = []
            for i, x in enumerate(s):
                if i in atom:
                    out += self._uygula(parca, set()) if parca else []
                    out.append(x)
                    parca = []
                else:
                    parca.append(x)
            out += self._uygula(parca, set()) if parca else []
            return out
        sira = self._sira
        while len(s) > 1:
            en_iyi = None
            en_r = 1 << 62
            for j in range(len(s) - 1):
                r = sira.get((s[j], s[j + 1]))
                if r is not None and r < en_r:
                    en_r, en_iyi = r, j
            if en_iyi is None:
                break
            hedef = (s[en_iyi], s[en_iyi + 1])
            yeni = self._birlesik[hedef]
            t: list[int] = []
            j = 0
            while j < len(s):
                if j + 1 < len(s) and (s[j], s[j + 1]) == hedef:
                    t.append(yeni)
                    j += 2
                else:
                    t.append(s[j])
                    j += 1
            s = t
        return s

    def kodla(self, metin: str) -> list[int]:
        out: list[int] = []
        for p in on_parcalar(normalle(metin)):
            out.extend(self._on_parca(p))
        return out

    def parcala(self, metin: str) -> list[str]:
        """Okunur parçalar (inceleme için)."""
        return [self.parcalar[i] for i in self.kodla(metin)]

    def coz(self, kimlikler: Iterable[int]) -> str:
        """Kimliklerden metin. Sözlük parçalarındaki ``▁`` boşluk olur; baytlar olduğu gibi çözülür."""
        out: list[str] = []
        bayt = bytearray()
        for i in kimlikler:
            if BAYT0 <= i < TEMEL0:
                bayt.append(i - BAYT0)
                continue
            if bayt:
                out.append(bayt.decode("utf-8", errors="replace"))
                bayt.clear()
            if i >= TEMEL0:
                out.append(self.parcalar[i].replace(BOSLUK, " "))
        if bayt:
            out.append(bayt.decode("utf-8", errors="replace"))
        return "".join(out)[1:]  # baştaki sanal boşluk

    # ---- dosya

    def kaydet(self, yol: str | Path) -> None:
        veri = {
            "bicim": BICIM, "surum": SURUM, "normalleme": "NFC",
            "ozel": OZEL, "bayt_yedegi": True,
            "alfabe": self.alfabe,
            "birlestirmeler": [[s, g] for s, g in self.birlestirmeler],
            "bilgi": self.bilgi,
        }
        Path(yol).write_text(json.dumps(veri, ensure_ascii=False, indent=0), encoding="utf-8")

    @classmethod
    def yukle(cls, yol: str | Path, boyut: int | None = None) -> Bolucu:
        veri = json.loads(Path(yol).read_text(encoding="utf-8"))
        if veri.get("bicim") != BICIM:
            raise ValueError(f"{yol}: dal-bolucu dosyası değil")
        if veri.get("surum") != SURUM:
            raise ValueError(f"{yol}: desteklenmeyen sürüm {veri.get('surum')}")
        return cls(veri["alfabe"], [(s, g) for s, g in veri["birlestirmeler"]], veri.get("bilgi"), boyut)
