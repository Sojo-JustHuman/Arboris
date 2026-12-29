"""Birikim: her alanda ortak parça kütüphanesi. Çözülen iş, sonraki işin yapı taşı olur.

Bir alan (kod, aritmetik icadı, ileride telefon…) bir işi çözüp **kendi doğrulayıcısıyla**
doğruladığında çözümünü buraya bir **parça** olarak yazar. Sonraki işlerde arama önce parçalarla
kurulan adaylardan başlar. Bu modül hiçbir alanı tanımaz; alanın ne olduğunu bilmeden şunları yapar:

* **Saklar.** Parça bir ``soyutlama`` dalıdır (kökeni ``kesfedildi``): bilgisi ad, parametreler,
  gövde (alanın kendi biçiminde, JSON) ve varsa türlerdir. Depo verilirse kalıcıdır; dalın kanıtı,
  yaşam döngüsü ve bağımlılıkları sıradan bir dal gibi işler.
* **Seçer.** Yeni iş için parçaları süzer ve sıralar (strateji hafızası): girdi türleri işin
  elindeki değerlerle karşılanamayan parça hiç denenmez; aynı **imzalı** (girdi türleri → çıktı
  türü) işlerde daha önce işe yarayanlar önce gelir, sonra genel kullanım, sonra en basit.
* **Kurar.** Seçilen parçalardan, en basitten başlayarak, türü işin çıktısına uyan ifadeler üretir:
  ``P(x)``, ``P(Q(x))``, ``P(x) ∘ y``, ``P(x) ∘ Q(x)``. İfadenin alandaki biçimini alan verir
  (``cagri``, ``birlestir``); bu modül yalnızca neyin neyle birleşeceğine karar verir.
* **Öğrenir.** Bir parça doğrulanmış bir çözümde kullanılınca kanıtı (``kesin``) ve imza başına
  kullanım sayısı artar.

Kanıt hızı düşürmez: parçayı ilk kez bulmak binlerce aday ister, hazır parçayı yeni işin
örneklerinde sınamak birkaç çalıştırmadır. Parça yalnızca **nereden aranacağını** değiştirir;
parçayla kurulan her çözüm yine alanın doğrulayıcısından geçer.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.branch, core.degerler, core.evidence, core.lifecycle
    Kullananlar: dil.sohbet, invent.engine, kod.__main__, kod.adim, kod.aktar, kod.cozucu,
        kod.cumle, kod.cumle_cevap, kod.derin, kod.diller, kod.etkilesim_cevap,
        kod.etkilesim_oku, kod.etkilesim_tamam, kod.gozlem, kod.ilgi, kod.kollu, kod.ogretim,
        kod.olcum, kod.rastlanti, kod.taslar
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from itertools import product
from typing import Any

from dal.core.branch import Branch, BranchKind, Provenance
from dal.core.degerler import ac, sar
from dal.core.evidence import Outcome
from dal.core.lifecycle import State

#: Parça çağrısının düğümü, her alanda aynı: ``("parca", ad, arg1, arg2, …)``
CAGRI = "parca"

#: Türü bilinmeyen değer: böyle girdisi olan parça yalnızca kendi alanının elle kurduğu adaylarda kullanılır
TURSUZ = "?"


def deger_turu(v: Any) -> str:
    """Değerin genel türü: alanlar kendi türlerini de kullanabilir; bunlar yalnızca varsayılan."""
    if isinstance(v, bool):
        return "mantik"
    if isinstance(v, int):
        return "sayi"
    if isinstance(v, float):
        return "ondalik"
    if isinstance(v, str):
        return "metin"
    if isinstance(v, list):
        return "liste"
    if isinstance(v, tuple):
        return "demet"
    return TURSUZ


def ortak_tur(degerler: Sequence[Any]) -> str:
    turler = {deger_turu(v) for v in degerler}
    return turler.pop() if len(turler) == 1 else TURSUZ


@dataclass
class Parca:
    alan: str
    ad: str
    parametreler: tuple[str, ...]
    govde: Any
    girdi_turleri: tuple[str, ...] = ()
    donus: str = TURSUZ
    aciklama: str = ""
    kaynak: str = ""  # hangi işten çıktı
    kimlik: str = ""  # depodaki dalın kimliği (depo yoksa boş)
    kullanim: int = 0
    ornekler: list[Any] = field(default_factory=list)  # parçayı doğrulayan örnekler: [[girdiler], çıktı]
    tarih: float = 0.0  # ne zaman öğrenildi (unix zamanı)
    aday: bool = False  # kanıtı zayıf: öğrenilmiş sayılmaz, yalnız aramada denenir; kalıcı yazılmaz

    @property
    def imza(self) -> str:
        return f"{','.join(self.girdi_turleri)}->{self.donus}"

    def bilgi(self) -> dict[str, Any]:
        """Dalın bilgi alanı. ``name/params/body/origin`` aritmetik icadının eski biçimiyle aynıdır."""
        kn: dict[str, Any] = {
            "name": self.ad,
            "params": list(self.parametreler),
            "body": self.govde,
            "origin": self.kaynak,
            "alan": self.alan,
        }
        if self.girdi_turleri:
            kn["types"] = list(self.girdi_turleri)
            kn["returns"] = self.donus
        if self.aciklama:
            kn["desc"] = self.aciklama
        if self.ornekler:
            kn["examples"] = sar(self.ornekler)
        if self.tarih:
            kn["when"] = self.tarih
        return kn

    @classmethod
    def daldan(cls, b: Branch, alan: str = "") -> Parca:
        kn = b.knowledge
        return cls(kn.get("alan", alan), kn["name"], tuple(kn["params"]), kn["body"],
                   tuple(kn.get("types", ())), kn.get("returns", TURSUZ), kn.get("desc", ""),
                   kn.get("origin", ""), b.id, int(getattr(b.evidence, "exact", 0)),
                   ac(list(kn.get("examples", []))), float(kn.get("when", 0.0)))


def cagrilan_parcalar(x: Any) -> list[str]:
    """Bir gövdede çağrılan parçaların adları (ilk geçiş sırasıyla, iç içe olanlar dahil)."""
    out: list[str] = []

    def gez(y: Any) -> None:
        if isinstance(y, (list, tuple)):
            if len(y) >= 2 and y[0] == CAGRI and isinstance(y[1], str):
                if y[1] not in out:
                    out.append(y[1])
                for z in y[2:]:
                    gez(z)
            else:
                for z in y:
                    gez(z)

    gez(x)
    return out


def govde_anahtari(govde: Any) -> str:
    return json.dumps(govde, sort_keys=True, ensure_ascii=False)


def depodaki_parcalar(store: Any, bolge: str, alan: str = "") -> list[Parca]:
    """Bir bölgedeki kullanılabilir parçalar (yasaklı ve arşivlenmiş olanlar hariç)."""
    out = []
    for b in store.of_kind(bolge, BranchKind.SOYUTLAMA):
        if "body" not in b.knowledge or b.state in (State.YASAK, State.ARSIV):
            continue
        out.append(Parca.daldan(b, alan))
    return out


def parca_dali(
    store: Any, bolge: str, p: Parca, *, kaynak_dal: str | None = None, bagimliliklar: Sequence[str] = ()
) -> Branch:
    """Parçayı depoya ``soyutlama`` dalı olarak yazar (aynısı varsa onu döner)."""
    b: Branch = store.ensure(
        Branch.create(
            bolge,
            BranchKind.SOYUTLAMA,
            p.bilgi(),
            [],
            provenance=Provenance.KULLANICI if p.alan in ("fiil", "soz") else Provenance.KESFEDILDI,
            state=State.ETKIN,
            source_ref=kaynak_dal,
        )
    )
    if bagimliliklar:
        store.link(b.id, sorted(bagimliliklar))
    p.kimlik = b.id
    return b


#: Bir işte parçalarla kurulan en çok aday: kütüphane büyüse de basit işler yavaşlamasın
#: (sıralama strateji hafızasına göre olduğu için işe yarayanlar bütçenin başında denenir)
PARCA_BUTCESI = 1000


@dataclass
class Islem:
    """Alanın iki ifadeyi birleştiren işlemi (türleriyle): ``topla: sayi, sayi -> sayi``."""

    ad: str
    girdiler: tuple[str, str]
    donus: str
    degismeli: bool = False


@dataclass
class Birikim:
    """Parça kütüphanesi. ``store`` verilirse parçalar ``<bolge>/<alan>`` bölgesinde kalıcıdır."""

    store: Any = None
    bolge: str = "birikim"
    parcalar: dict[tuple[str, str], Parca] = field(default_factory=dict)  # (alan, ad) → parça
    #: strateji hafızası: imza → parça adı → doğrulanmış çözümde kaç kez işe yaradı
    strateji: dict[str, Counter[str]] = field(default_factory=dict)
    #: her yeni parçada artar: bekleyen bir iş, aradığı sırada kütüphanenin değişip değişmediğini bilir
    surum: int = 0
    #: alanın bir iş için hesapladığı açık dallar (kütüphane değişince anahtarı da değişir)
    acik: dict[Any, frozenset[str]] = field(default_factory=dict, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.store is None:
            return
        for b in self.store.region(self.bolge, kind=BranchKind.SOYUTLAMA):
            if "body" in b.knowledge and b.state not in (State.YASAK, State.ARSIV):
                p = Parca.daldan(b)
                self.parcalar[(p.alan, p.ad)] = p

    # ---- saklama
    def ekle(self, p: Parca, bagimliliklar: Sequence[str] = ()) -> Parca:
        """Doğrulanmış bir çözümü parça yapar. Aynı gövde aynı alanda zaten varsa onu döner."""
        anahtar = govde_anahtari(p.govde)
        for q in self.parcalar.values():
            if q.alan == p.alan and not q.aday and govde_anahtari(q.govde) == anahtar:
                return q
        if self.store is not None:
            ids = [self.parcalar[(p.alan, a)].kimlik for a in bagimliliklar if (p.alan, a) in self.parcalar]
            parca_dali(self.store, f"{self.bolge}/{p.alan}", p, bagimliliklar=[i for i in ids if i])
        self.parcalar[(p.alan, p.ad)] = p
        self.surum += 1
        return p

    def degistir(self, p: Parca, bagimliliklar: Sequence[str] = ()) -> Parca:
        """Aynı adlı parça varsa yenisiyle değiştirir: eskisi arşivlenir (silinmez, Dallar'da görünür)."""
        eski = self.parcalar.get((p.alan, p.ad))
        if eski is not None and eski.aday:  # kanıtı artık yetiyor: aday kalkar, sağlamı yazılır
            del self.parcalar[(p.alan, p.ad)]
            eski = None
        if eski is not None and govde_anahtari(eski.govde) == govde_anahtari(p.govde):
            if p.ornekler != eski.ornekler:
                eski.ornekler = p.ornekler
            return eski
        if eski is not None:
            if self.store is not None and eski.kimlik:
                self.store.set_state(eski.kimlik, State.ARSIV)
            del self.parcalar[(p.alan, p.ad)]
        return self.ekle(p, bagimliliklar)

    def bul(self, alan: str, ad: str) -> Parca | None:
        return self.parcalar.get((alan, ad))

    def alan_parcalari(self, alan: str) -> dict[str, Parca]:
        return {p.ad: p for p in self.parcalar.values() if p.alan == alan}

    # ---- öğrenme
    def ise_yaradi(self, alan: str, adlar: Sequence[str], imza: str) -> None:
        """Bu parçalar ``imza``lı bir işin doğrulanmış çözümünde kullanıldı."""
        sayac = self.strateji.setdefault(imza, Counter())
        for a in adlar:
            p = self.parcalar.get((alan, a))
            if p is None:
                continue
            p.kullanim += 1
            sayac[a] += 1
            if self.store is not None and p.kimlik:
                self.store.record(p.kimlik, Outcome.KESIN)

    # ---- seçme
    def sec(self, alan: str, girdi_turleri: Sequence[str], donus: str, *, haric: str = "") -> list[Parca]:
        """İş için denenecek parçalar, sırasıyla. Girdi türü karşılanamayan parça elenir."""
        imza = f"{','.join(girdi_turleri)}->{donus}"
        sayac = self.strateji.get(imza, Counter())
        alandaki = [p for p in self.parcalar.values() if p.alan == alan and p.ad != haric and p.girdi_turleri]
        # ulaşılabilir türler: işin girdileri, sayı sabitleri ve bunlardan parçalarla üretilebilenler
        # (iç içe çağrı için: liste → liste_toplami → sayi → kare)
        eldeki = set(girdi_turleri) | {"sayi"}
        for _ in range(2):
            eldeki |= {p.donus for p in alandaki if all(t in eldeki for t in p.girdi_turleri)}
        adaylar = [p for p in alandaki if all(t in eldeki for t in p.girdi_turleri)]
        return sorted(
            adaylar, key=lambda p: (-sayac[p.ad], p.donus != donus, -p.kullanim, len(p.parametreler), p.ad)
        )

    # ---- kurma
    @staticmethod
    def adaylar(
        parcalar: Sequence[Parca],
        yapraklar: dict[str, list[Any]],
        islemler: Sequence[Islem],
        hedef: str,
        *,
        cagri: Callable[[Parca, tuple[Any, ...]], Any],
        birlestir: Callable[[Islem, Any, Any], Any],
        butce: int | None = None,
        zorunlu: set[str] | None = None,
    ) -> Iterator[Any]:
        """Parçalardan, en basitten başlayarak, türü ``hedef`` olan ifadeler.

        ``yapraklar``: tür → o türden yaprak ifadeler (parametreler, sabitler). Sıra:
        tek parça, iç içe iki parça, parça ∘ yaprak, parça ∘ parça. Kütüphane büyüdükçe örneklere
        rastlantıyla uyan programlar da çoğalır; en basit açıklamayı önce denemek ilk savunmadır.
        ``zorunlu`` verilirse yalnızca bu parçalardan en az birini kullanan ifadeler kurulur (yeni gelen
        parçalarla; eskilerle kurulanlar daha önce denenmişti). Bütçe bu süzgeçten sonra sayılır."""
        sinir = PARCA_BUTCESI if butce is None else butce
        for n, ifade in enumerate(
            Birikim._uret(parcalar, yapraklar, islemler, hedef, cagri, birlestir, zorunlu)
        ):
            if n >= sinir:
                return
            yield ifade

    @staticmethod
    def _uret(
        parcalar: Sequence[Parca],
        yapraklar: dict[str, list[Any]],
        islemler: Sequence[Islem],
        hedef: str,
        cagri: Callable[[Parca, tuple[Any, ...]], Any],
        birlestir: Callable[[Islem, Any, Any], Any],
        zorunlu: set[str] | None = None,
    ) -> Iterator[Any]:
        """Boyuta göre (çağrı + işlem sayısı) katman katman; aynı boyutta parça sırasıyla.

        1: P(x) · 2: P(Q(x)), P(x) ∘ y · 3: P(x) ∘ Q(x), P(Q(x)) ∘ y
        4: P(Q(x)) ∘ R(x) · 5: P(Q(x)) ∘ R(S(x))
        """
        sabit = yapraklar.get("_sabit", [])
        # her öğe: (dönüş türü, ifade, zorunlu bir parça içeriyor mu)
        tek: list[tuple[str, Any, bool]] = []  # boyut 1
        for p in parcalar:
            for args in product(*(yapraklar.get(t, []) for t in p.girdi_turleri)):
                if args and all(a in sabit for a in args):
                    continue  # yalnızca sabitlerle çağrı bir sabittir
                tek.append((p.donus, cagri(p, tuple(args)), zorunlu is None or p.ad in zorunlu))
        cift = [
            (p.donus, cagri(p, (q,)), zorunlu is None or p.ad in zorunlu or z)
            for p in parcalar
            if len(p.girdi_turleri) == 1
            for t, q, z in tek
            if t == p.girdi_turleri[0]
        ]  # boyut 2
        # Karşılaştırmalar (sonucu doğru/yanlış olan işlemler) parçalarla kurulmaz: rastgele bir
        # karşılaştırma bile her örneği yarı yarıya tutturur; birkaç örnekle rastlantıyla uyan program
        # çok olur. Mantık sonucu ancak mantık döndüren bir parçadan gelir.
        ops = [op for op in islemler if op.donus == hedef and op.donus != "mantik"]
        gorulen: set[str] = set()

        def yeni(e: Any) -> bool:
            k = repr(e)
            if k in gorulen:
                return False
            gorulen.add(k)
            return True

        def tur(liste: list[tuple[str, Any, bool]], t: str) -> list[tuple[Any, bool]]:
            return [(e, z) for u, e, z in liste if u == t]

        def tekler(liste: list[tuple[str, Any, bool]]) -> Iterator[Any]:
            return (e for u, e, z in liste if u == hedef and z)

        def birlesim(
            sol: list[tuple[str, Any, bool]], sag: list[tuple[str, Any, bool]] | None
        ) -> Iterator[Any]:
            """``sag`` None ise yapraklarla."""
            for op in ops:
                a_lar = tur(sol, op.girdiler[0])
                b_ler = (
                    [(e, False) for e in yapraklar.get(op.girdiler[1], [])]
                    if sag is None
                    else tur(sag, op.girdiler[1])
                )
                for a, za in a_lar:
                    for b, zb in b_ler:
                        if not (za or zb):
                            continue  # zorunlu parça yok: daha önce denenmişti
                        if sag is not None and repr(a) == repr(b):
                            continue
                        yonler = (
                            [(a, b)]
                            if (op.degismeli or (sag is not None and sol is sag))
                            else [(a, b), (b, a)]
                        )
                        for x, y in yonler:
                            yield birlestir(op, x, y)

        katmanlar: list[Iterator[Any]] = [
            tekler(tek),
            tekler(cift),
            birlesim(tek, None),
            birlesim(tek, tek),
            birlesim(cift, None),
            birlesim(cift, tek),
            birlesim(cift, cift),
        ]
        for katman in katmanlar:
            for e in katman:
                if yeni(e):
                    yield e
