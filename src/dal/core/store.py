"""Dal deposu (tasarım belgesi, bölüm 13, 15, 17).

Sorumluluklar:

* **Dizinler.** Bölge yolu dizini (önek sorgusu), olgu anahtarı dizini (tam
  eşleşme, O(1)) ve komşu dizini (bir ekseni değişen, diğerleri sabit olgular
  arasında O(log n) komşu arama).
* **Katmanlar.** Sıcak dallar bellekte ve dizinlerde; soğuk dallar diskte durur,
  yalnızca kimlik ile kayıt konumu bellekte tutulur, istenince okunur. Ilık
  katman (bellek eşlemeli) Rust çekirdeğinde eklenecek.
* **Kalıcılık.** Sadece eklemeli bir günlük (JSON Lines). Her satır tek bir
  işlemdir. Yarım yazılmış son satır (çökme) açılışta atılır. Günlük düzenli
  olarak sıkıştırılır; sıkıştırma atomik dosya değişimiyle yapılır. ``kalici_kil``
  yazılanların diske indiğini kesinleştirir (sohbette her mesajdan sonra).
* **Onarım.** ``yedekle=True`` ile açılan günlük bozuksa (elektrik kesintisi, disk)
  bozuk dosya saklanır, okunabilen kayıtlar alınır, eksik dallar yedeklerden tamamlanır
  ve ne olduğu ``onarim`` notunda söylenir. Bozuk bir günlük sağlam yedeğin yerini almaz.
* **Sürüm geçişi.** Günlük başlığı biçim sürümünü taşır; eski sürümler kayıtlar
  okunurken kayıtlı geçiş adımlarıyla güncel biçime çevrilir.
* **Unutmama.** Dallar silinmez, soğuk katmana iner. Gerçek silme yalnızca açık
  istekle yapılır ve silinen kimlik bir kara listede kalır.

Eşzamanlılık: tek yazıcı varsayılır. Rust çekirdeği çok okuyuculu olacak.

Bağlantılar (otomatik; python -m dal.harita ile güncellenir):
    Kullandıkları: core.branch, core.evidence, core.lifecycle
    Kullananlar: dal (kök), arayuz.dallar, core.gorunum, denetim, dil.sohbet, donanim.dal,
        donanim.olcum, dunya, interfaces, katki, learn.transfer, math.seeds, pipeline.learner,
        pipeline.merger, pipeline.pipeline, simulasyon.deney1
"""

from __future__ import annotations

import bisect
import gc
import json
import os
from collections import deque
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any, BinaryIO

from dal.core.branch import FORMAT_VERSION, Branch, BranchKind
from dal.core.evidence import Evidence, Outcome
from dal.core.lifecycle import DEFAULT_CONFIG, LifecycleConfig, State, should_cool

LOG_FORMAT = "dal-log"
LOG_VERSION = 1

#: Günlük sürüm geçişleri: kaynak sürüm → (kayıt → kayıt). Her adım bir sürüm ilerletir.
MIGRATIONS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {}


class Tier(StrEnum):
    SICAK = "sicak"
    SOGUK = "soguk"


class StoreError(RuntimeError):
    pass


class CorruptLogError(StoreError):
    pass


#: Güncel biçimde 'put' kayıtları bu önekle başlar; açılışta kimlik buradan okunur.
_PUT_PREFIX = b'{"op":"put","b":{"id":"'

FactKey = tuple[str, str, tuple[Any, ...]]  # (bölge, işlem, argümanlar)
AxisKey = tuple[str, str, int, tuple[Any, ...]]  # (bölge, işlem, eksen, diğer argümanlar)


@dataclass(frozen=True, slots=True)
class Neighbors:
    low: Branch | None
    high: Branch | None


def _fact_key(region: str, knowledge: dict[str, Any]) -> FactKey:
    return (region, knowledge["op"], tuple(knowledge["args"]))


def _is_number(x: object) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _kayit_mi(raw: bytes, baslik: bool = False) -> bool:
    """Satır tam yazılmış, okunur bir günlük kaydı mı? (Başka programın okunur satırı da "bozuk" değildir.)"""
    if not raw.endswith(b"\n"):
        return False
    try:
        d = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return False
    return isinstance(d, dict) and (not baslik or d.get("format") == LOG_FORMAT)


def _diske(yol: Path) -> None:
    """Dosyanın içeriği gerçekten diske insin (elektrik kesilirse sıfırlarla dolu dosya kalmasın)."""
    with open(yol, "r+b") as fh:
        os.fsync(fh.fileno())


class BranchStore:
    """Dalları saklar, bulur ve kalıcı kılar."""

    def __init__(self, path: str | os.PathLike[str] | None = None, *, fsync: bool = False,
                 yedekle: bool = False) -> None:
        self.path = Path(path) if path is not None else None
        self.karantina = 0  # açılışta ayrılan yabancı satır sayısı
        self.karantina_yolu: Path | None = None
        self.onarim = ""  # açılışta günlük onarıldıysa ne olduğu (kullanıcıya gösterilir)
        self._kirli = False  # diske indiği kesinleşmemiş kayıt var mı
        self.fsync = fsync
        self._hot: dict[str, Branch] = {}
        self._cold_mem: dict[str, Branch] = {}  # yalnızca bellek içi depoda soğuk dallar
        self._cold_off: dict[str, int] = {}  # disk depoda soğuk dalın son 'put' kaydının konumu
        self._cold_patch: dict[str, tuple[Evidence, State]] = {}  # soğuk dala sonradan gelen kanıt
        self._tier: dict[str, Tier] = {}
        self._deleted: dict[str, str] = {}
        self._region_ids: dict[str, set[str]] = {}
        self._kind_ids: dict[tuple[str, BranchKind], set[str]] = {}
        # Bağımlılık takibi (belge, bölüm 12): olgu → onu kullanmış kural dalları
        self._rdeps: dict[str, set[str]] = {}
        # Şüpheli dallar: yeniden güvenilmeden önce gereken kesin doğrulama sayısı
        self._suspect: dict[str, int] = {}
        self._regions_sorted: list[str] = []
        # Canlı dal akışı: yeni bir dal oluştukça (yalnızca ``put`` ile, açılıştaki _replay değil)
        # buraya (sıra, kimlik) eklenir. Arayüz panelinin "dallar canlı oluşuyor" göstergesi bunu yoklar.
        self._akis: deque[tuple[int, str]] = deque(maxlen=512)
        self._akis_seq = 0
        self._fact: dict[FactKey, str] = {}
        self._axis: dict[AxisKey, list[tuple[float, str]]] = {}
        self._fh: BinaryIO | None = None
        self.recovered_bytes = 0  # açılışta atılan yarım kaydın boyutu
        if self.path is not None:
            if self.path.exists():
                if yedekle and self._bozuk_mu():
                    self._onar()
                elif yedekle:
                    self._yedekle()
                self._yabancilari_ayir()
                self._replay()
            else:
                self._write_header()
            self._fh = open(self.path, "ab")  # noqa: SIM115 — depo ömrü boyunca açık

    # ======================================================= koruma (açılışta)
    YEDEK_SAYISI = 3

    def _yedekle(self) -> None:
        """Açılışta günlüğün yedeği: ``.yedek1`` en yenisi, en çok ``YEDEK_SAYISI`` tane."""
        import shutil

        assert self.path is not None
        ilk = self.path.with_name(f"{self.path.name}.yedek1")
        if (ilk.exists() and ilk.stat().st_size == self.path.stat().st_size
                and ilk.read_bytes() == self.path.read_bytes()):
            return  # değişen bir şey yok: aynı kopya eski yedeklerin yerini almasın
        for i in range(self.YEDEK_SAYISI, 1, -1):
            eski = self.path.with_name(f"{self.path.name}.yedek{i - 1}")
            if eski.exists():
                os.replace(eski, self.path.with_name(f"{self.path.name}.yedek{i}"))
        gecici = self.path.with_name(f"{self.path.name}.yedek.yaziliyor")
        shutil.copy2(self.path, gecici)
        _diske(gecici)
        os.replace(gecici, ilk)

    def _yedekler(self) -> list[Path]:
        """Var olan yedekler, en yenisi önce."""
        assert self.path is not None
        yollar = [self.path.with_name(f"{self.path.name}.yedek{i}") for i in range(1, self.YEDEK_SAYISI + 1)]
        return [y for y in yollar if y.exists()]

    def _bozuk_mu(self) -> bool:
        """Günlükte okunamayan bir kayıt var mı? Başlığı başka biçimde olan **okunur** bir dosya bozuk değil,
        başka bir programındır: ona dokunulmaz (``_replay`` reddeder)."""
        assert self.path is not None
        with open(self.path, "rb") as fh:
            bas = fh.readline()
            if not bas.strip(b"\0\r\n "):
                return bool(self._yedekler())  # boş ya da sıfırlarla dolu dosya
            if not _kayit_mi(bas, baslik=True):
                return False
            return any(not _kayit_mi(raw) for raw in fh)

    def _onar(self) -> None:
        """Bozuk günlük: dosya ``.bozuk-<zaman>`` adıyla saklanır; okunabilen kayıtlar ve yedeklerde olup
        burada olmayan dallar yeni bir günlüğe yazılır. Kaybın büyüklüğü bilinemiyorsa öyle söylenir."""
        import shutil
        import time

        assert self.path is not None
        saklanan = self.path.with_name(f"{self.path.name}.bozuk-{time.strftime('%Y%m%d-%H%M%S')}")
        shutil.copy2(self.path, saklanan)
        satirlar = self.path.read_bytes().splitlines(keepends=True)
        saglam = [r for r in satirlar[1:] if _kayit_mi(r)]
        bas = (satirlar[0] if satirlar and _kayit_mi(satirlar[0], baslik=True)
               else self._encode(self._header()))
        var = {json.loads(r)["b"]["id"] for r in saglam if r.startswith(_PUT_PREFIX)}
        silinen = {d["id"] for r in saglam if (d := json.loads(r)).get("op") == "del"}
        geri: dict[str, bytes] = {}
        for yedek in self._yedekler():
            for r in yedek.read_bytes().splitlines(keepends=True)[1:]:
                if not _kayit_mi(r):
                    continue
                d = json.loads(r)
                if d.get("op") == "del":
                    silinen.add(d["id"])  # kullanıcının sildiği dal yedekten geri gelmez
                elif d.get("op") == "put" and d["b"]["id"] not in var:
                    geri[d["b"]["id"]] = r  # yedeğin kendi içinde sonraki kayıt öncekinin yerine geçer
            var |= set(geri)
        geri = {k: r for k, r in geri.items() if k not in silinen}
        gecici = self.path.with_name(self.path.name + ".yaziliyor")
        gecici.write_bytes(bas + b"".join(geri.values()) + b"".join(saglam))
        _diske(gecici)
        os.replace(gecici, self.path)
        self._fsync_dir()
        bozuk = len(satirlar) - 1 - len(saglam)
        self.onarim = ("Hafıza dosyası bozulmuştu (elektrik kesintisi ya da disk hatası olabilir). "
                       f"{max(bozuk, 1)} kayıt okunamadı, {len(geri)} dal yedekten geri geldi. Son "
                       "öğrendiklerimden kaybolan olabilir; emin olmak istediğini bana sor. "
                       f"Bozuk dosyayı silmedim: {saklanan.name}")

    def _yabancilari_ayir(self) -> None:
        """Günlükte dal kaydı olmayan satırlar (``op`` alanı olmayan JSON nesneleri: başka bir
        programın yazdıkları) silinmez; ``<günlük>.karantina.jsonl`` dosyasına taşınır ve günlük
        onlarsız yeniden yazılır. JSON olarak okunamayan satırlar karantinaya alınmaz: o gerçek
        bir bozulmadır ve açılış eskisi gibi hata verir (sessizce yutulmaz)."""
        assert self.path is not None
        satirlar = self.path.read_bytes().splitlines(keepends=True)
        if not satirlar:
            return

        def oku(raw: bytes) -> Any:
            try:
                return json.loads(raw)
            except (json.JSONDecodeError, UnicodeDecodeError):
                return None

        bas = oku(satirlar[0])
        baslikli = isinstance(bas, dict) and bas.get("format") == LOG_FORMAT
        govde = satirlar[1:] if baslikli else satirlar
        yabanci, kalan = [], []
        for raw in govde:
            d = oku(raw) if raw.endswith(b"\n") else None
            if isinstance(d, dict) and "op" not in d:
                yabanci.append(raw)
            else:
                kalan.append(raw)
        if not yabanci or not baslikli:
            return  # başlığı olmayan dosya Arboris'in günlüğü değil: ona dokunulmaz, _replay açıkça reddeder
        self.karantina_yolu = self.path.with_name(self.path.name + ".karantina.jsonl")
        with open(self.karantina_yolu, "ab") as k:
            k.writelines(yabanci)
        gecici = self.path.with_name(self.path.name + ".yaziliyor")
        gecici.write_bytes(satirlar[0] + b"".join(kalan))
        os.replace(gecici, self.path)
        self.karantina = len(yabanci)

    # ================================================================ genel API
    def __len__(self) -> int:
        return len(self._tier)

    def __contains__(self, bid: object) -> bool:
        return bid in self._tier

    def count(self, tier: Tier | None = None) -> int:
        if tier is None:
            return len(self._tier)
        return sum(1 for t in self._tier.values() if t is tier)

    def ids(self, *, include_cold: bool = False) -> list[str]:
        """Bütün (silinmemiş) dalların kimlikleri, sıralı; soğuk katman istenirse dahil."""
        return sorted(b for b, t in self._tier.items() if include_cold or t is Tier.SICAK)

    def tier_of(self, bid: str) -> Tier:
        return self._tier[bid]

    def is_deleted(self, bid: str) -> bool:
        return bid in self._deleted

    def put(self, branch: Branch, tier: Tier = Tier.SICAK) -> Branch:
        """Dalı ekler ya da aynı kimlikli dalı yeni sürümüyle değiştirir."""
        if branch.id in self._deleted:
            raise StoreError(f"silinmiş (kara listedeki) dal yeniden eklenemez: {branch.id}")
        branch.validate()
        yeni = branch.id not in self._tier  # yeni dal mı, yoksa var olanın yeni sürümü mü
        offset = self._append({"op": "put", "b": branch.to_dict(), "t": tier.value})
        self._unindex(branch.id)
        self._index(branch, tier, offset)
        if yeni:
            self._akis_seq += 1
            self._akis.append((self._akis_seq, branch.id))
        return branch

    def akis_basi(self) -> int:
        """Canlı dal akışının şu anki sıra numarası; panel bundan sonrasını yoklar."""
        return self._akis_seq

    def akis_sonra(self, seq: int, limit: int = 60) -> list[tuple[int, str]]:
        """``seq``'ten sonra oluşmuş (sıra, kimlik) çiftleri, artan sırada, en çok ``limit`` tane."""
        return [(s, i) for s, i in self._akis if s > seq][:limit]

    def get(self, bid: str) -> Branch:
        """Dalı döndürür. Soğuk dal diskten okunur ama sıcak katmana taşınmaz."""
        tier = self._tier.get(bid)
        if tier is None:
            raise KeyError(bid)
        if tier is Tier.SICAK:
            return self._hot[bid]
        if self.path is None:
            return self._cold_mem[bid]
        b = self._read_branch_at(self._cold_off[bid])
        patch = self._cold_patch.get(bid)
        if patch is not None:
            b.evidence, b.state = Evidence.from_dict(patch[0].to_dict()), patch[1]
        return b

    def region(self, prefix: str, *, kind: BranchKind | None = None,
               include_cold: bool = False) -> Iterator[Branch]:
        """Bölge yolu ``prefix`` olan ya da onun altında kalan dallar."""
        lo = bisect.bisect_left(self._regions_sorted, prefix)
        for i in range(lo, len(self._regions_sorted)):
            reg = self._regions_sorted[i]
            if not (reg == prefix or reg.startswith(prefix + "/")):
                if not reg.startswith(prefix):
                    break
                continue
            for bid in sorted(self._region_ids.get(reg, ())):
                if self._tier[bid] is Tier.SICAK or include_cold:
                    b = self.get(bid)
                    if kind is None or b.kind is kind:
                        yield b

    def of_kind(self, region: str, kind: BranchKind, *, include_cold: bool = False) -> list[Branch]:
        """Tam olarak bu bölgedeki belirli türden dallar (olgular hariç kullanım için hızlı yol)."""
        ids = self._kind_ids.get((region, kind), ())
        return [self.get(bid) for bid in sorted(ids)
                if include_cold or self._tier[bid] is Tier.SICAK]

    def ensure(self, branch: Branch) -> Branch:
        """Aynı kimlikli dal varsa onu, yoksa verileni ekleyip döndürür."""
        if branch.id in self._tier:
            return self.get(branch.id)
        return self.put(branch)

    def fact(self, region: str, op: str, args: tuple[Any, ...] | list[Any]) -> Branch | None:
        """Tam eşleşen olgu dalı (sıcak ya da soğuk)."""
        bid = self._fact.get((region, op, tuple(args)))
        return None if bid is None else self.get(bid)

    def neighbors(self, region: str, op: str, args: tuple[Any, ...] | list[Any],
                  axis: int) -> Neighbors:
        """``args[axis]`` değerinin iki yanındaki en yakın sıcak olgular; diğer argümanlar sabit.

        Tam eşleşme komşu sayılmaz. O(log n).
        """
        args = tuple(args)
        x = args[axis]
        if not _is_number(x):
            raise ValueError("komşu arama yalnızca sayısal eksende yapılır")
        lst = self._axis.get((region, op, axis, args[:axis] + args[axis + 1:]))
        if not lst:
            return Neighbors(None, None)
        i = bisect.bisect_left(lst, (float(x), ""))
        low = self._hot[lst[i - 1][1]] if i > 0 else None
        j = i
        while j < len(lst) and lst[j][0] == float(x):
            j += 1
        high = self._hot[lst[j][1]] if j < len(lst) else None
        return Neighbors(low, high)

    def set_tier(self, bid: str, tier: Tier) -> None:
        current = self._tier.get(bid)
        if current is None:
            raise KeyError(bid)
        if current is tier:
            return
        # Katman değişimi dalın güncel halini yeni bir kayıt olarak yazar; böylece
        # soğuk dalın diskteki kaydı her zaman tam ve tek parçadır.
        self.put(self.get(bid), tier)

    def record(self, bid: str, outcome: Outcome, cfg: LifecycleConfig = DEFAULT_CONFIG,
               now: float | None = None) -> State:
        """Doğrulayıcının hükmünü kaydeder, durumu günceller ve kalıcı kılar."""
        b = self.get(bid)
        state = b.record(outcome, cfg, now)
        self._persist_evidence(b)
        return state

    def record_use(self, bid: str, match_cost_ns: float, saved_cost_ns: float,
                   now: float | None = None) -> None:
        b = self.get(bid)
        b.evidence.record_use(match_cost_ns, saved_cost_ns, now)
        self._persist_evidence(b)

    def set_state(self, bid: str, state: State) -> None:
        """Açık durum değişikliği (soyutlandı, arşiv). Kanıta bağlı durumlar ``record`` ile değişir."""
        b = self.get(bid)
        b.state = state
        self._persist_evidence(b)

    def cool_low_utility(self, cfg: LifecycleConfig = DEFAULT_CONFIG) -> list[str]:
        """Fayda problemi önlemi: net faydası negatif sıcak dalları soğuk katmana indirir."""
        moved = [bid for bid, b in self._hot.items() if should_cool(b.evidence, cfg)]
        for bid in moved:
            self.set_tier(bid, Tier.SOGUK)
        return moved

    def delete(self, bid: str, reason: str) -> None:
        """Gerçek silme: yalnızca açık istek ya da kötü niyetli kaynak için. Kimlik kara listeye girer."""
        if not reason.strip():
            raise ValueError("silme nedeni zorunlu")
        if bid not in self._tier:
            raise KeyError(bid)
        self._append({"op": "del", "id": bid, "reason": reason})
        self._unindex(bid)
        self._deleted[bid] = reason

    # ------------------------------------------------------- bağımlılıklar
    def link(self, user_id: str, used_ids: Iterable[str]) -> int:
        """``user_id`` dalının ``used_ids`` dallarını kullandığını kaydeder. Yeni bağ sayısını döndürür."""
        new = [u for u in dict.fromkeys(used_ids)
               if u != user_id and user_id not in self._rdeps.get(u, ())]
        if not new:
            return 0
        for u in new:
            self._rdeps.setdefault(u, set()).add(user_id)
        self._append({"op": "dep", "id": user_id, "on": new})
        return len(new)

    def dependents(self, bid: str) -> set[str]:
        """``bid`` dalını kullanmış dallar (doğrudan)."""
        return set(self._rdeps.get(bid, ()))

    def mark_suspect(self, bid: str, proofs: int = 3) -> None:
        """Dal şüpheli: yeniden güvenilmeden önce ``proofs`` kesin doğrulama gerekir."""
        if bid not in self._tier:
            return
        self._suspect[bid] = max(proofs, self._suspect.get(bid, 0))
        self._append({"op": "sus", "id": bid, "n": self._suspect[bid]})

    def is_suspect(self, bid: str) -> bool:
        return self._suspect.get(bid, 0) > 0

    def suspects(self) -> dict[str, int]:
        return dict(self._suspect)

    def prove(self, bid: str) -> int:
        """Şüpheli dal için bir kesin doğrulama sayar. Kalan sayıyı döndürür (0 = temize çıktı)."""
        left = self._suspect.get(bid, 0)
        if left <= 0:
            return 0
        left -= 1
        if left:
            self._suspect[bid] = left
        else:
            del self._suspect[bid]
        self._append({"op": "sus", "id": bid, "n": left})
        return left

    def invalidate(self, bid: str, *, depth: int = 3, proofs: int = 3) -> list[str]:
        """``bid`` bozuk çıktı: ona (dolaylı olarak) dayanan dalları şüpheli işaretler.

        Yayılma derinliği sınırlıdır (belge, bölüm 12: doğruluk bakım sistemlerinin
        karmaşıklığından kaçınmak için). İşaretlenen kimlikleri döndürür.
        """
        seen: set[str] = {bid}
        frontier = [bid]
        out: list[str] = []
        for _ in range(depth):
            nxt: list[str] = []
            for cur in frontier:
                for dep in sorted(self._rdeps.get(cur, ())):
                    if dep not in seen:
                        seen.add(dep)
                        nxt.append(dep)
                        self.mark_suspect(dep, proofs)
                        out.append(dep)
            frontier = nxt
        return out

    def compact(self) -> None:
        """Günlüğü yalnızca güncel kayıtlarla yeniden yazar (atomik)."""
        if self.path is None or self._fh is None:
            return
        branches = [(self.get(bid), tier) for bid, tier in self._tier.items()]
        tmp = self.path.with_suffix(self.path.suffix + ".tmp")
        offsets: dict[str, int] = {}
        with open(tmp, "wb") as fh:
            fh.write(self._encode(self._header()))
            for bid, reason in self._deleted.items():
                fh.write(self._encode({"op": "del", "id": bid, "reason": reason}))
            for b, tier in branches:
                offsets[b.id] = fh.tell()
                fh.write(self._encode({"op": "put", "b": b.to_dict(), "t": tier.value}))
            users: dict[str, list[str]] = {}
            for used, us in self._rdeps.items():
                for u in us:
                    users.setdefault(u, []).append(used)
            for u, on in sorted(users.items()):
                fh.write(self._encode({"op": "dep", "id": u, "on": sorted(on)}))
            for bid, n in sorted(self._suspect.items()):
                fh.write(self._encode({"op": "sus", "id": bid, "n": n}))
            fh.flush()
            os.fsync(fh.fileno())
        self._fh.close()
        os.replace(tmp, self.path)
        self._fsync_dir()
        self._cold_off = {bid: offsets[bid] for bid in self._cold_off}
        self._cold_patch.clear()
        self._fh = open(self.path, "ab")  # noqa: SIM115

    def close(self) -> None:
        if self._fh is not None:
            self.kalici_kil()
            self._fh.close()
            self._fh = None

    def __enter__(self) -> BranchStore:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # ================================================================ dizinler
    def _index(self, b: Branch, tier: Tier, offset: int | None) -> None:
        bid = b.id
        self._tier[bid] = tier
        if b.region not in self._region_ids:
            self._region_ids[b.region] = set()
            bisect.insort(self._regions_sorted, b.region)
        self._region_ids[b.region].add(bid)
        self._kind_ids.setdefault((b.region, b.kind), set()).add(bid)
        if b.kind is BranchKind.OLGU:
            self._fact[_fact_key(b.region, b.knowledge)] = bid
        if tier is Tier.SICAK:
            self._hot[bid] = b
            if b.kind is BranchKind.OLGU and b.state not in (State.YASAK, State.ARSIV):
                self._axis_add(b)
        elif self.path is None:
            self._cold_mem[bid] = b
        else:
            assert offset is not None
            self._cold_off[bid] = offset

    def _unindex(self, bid: str) -> None:
        tier = self._tier.pop(bid, None)
        if tier is None:
            return
        b = self._hot.pop(bid, None) or self._cold_mem.pop(bid, None)
        if b is None:
            b = self.get_cold_raw(bid)
        self._cold_off.pop(bid, None)
        self._cold_patch.pop(bid, None)
        ids = self._region_ids.get(b.region)
        if ids is not None:
            ids.discard(bid)
        kinds = self._kind_ids.get((b.region, b.kind))
        if kinds is not None:
            kinds.discard(bid)
        if b.kind is BranchKind.OLGU:
            key = _fact_key(b.region, b.knowledge)
            if self._fact.get(key) == bid:
                del self._fact[key]
            if tier is Tier.SICAK:
                self._axis_remove(b)

    def get_cold_raw(self, bid: str) -> Branch:
        return self._read_branch_at(self._cold_off[bid])

    def _axis_entries(self, b: Branch) -> Iterator[tuple[AxisKey, tuple[float, str]]]:
        args = tuple(b.knowledge["args"])
        if b.knowledge.get("result") is None:
            return  # tanımsız sonuçlar komşu olamaz
        for axis, x in enumerate(args):
            if _is_number(x):
                key = (b.region, b.knowledge["op"], axis, args[:axis] + args[axis + 1:])
                yield key, (float(x), b.id)

    def _axis_add(self, b: Branch) -> None:
        for key, entry in self._axis_entries(b):
            bisect.insort(self._axis.setdefault(key, []), entry)

    def _axis_remove(self, b: Branch) -> None:
        for key, entry in self._axis_entries(b):
            lst = self._axis.get(key)
            if not lst:
                continue
            i = bisect.bisect_left(lst, entry)
            if i < len(lst) and lst[i] == entry:
                del lst[i]
            if not lst:
                del self._axis[key]

    # ================================================================ günlük
    @staticmethod
    def _header() -> dict[str, Any]:
        return {"format": LOG_FORMAT, "version": LOG_VERSION, "branch_format": FORMAT_VERSION}

    @staticmethod
    def _encode(rec: dict[str, Any]) -> bytes:
        return (json.dumps(rec, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
                + "\n").encode("utf-8")

    def _write_header(self) -> None:
        assert self.path is not None
        with open(self.path, "wb") as fh:
            fh.write(self._encode(self._header()))
            fh.flush()
            os.fsync(fh.fileno())

    def _append(self, rec: dict[str, Any]) -> int:
        if self._fh is None:
            return -1
        offset = self._fh.tell()
        self._fh.write(self._encode(rec))
        self._fh.flush()
        if self.fsync:
            os.fsync(self._fh.fileno())
        else:
            self._kirli = True
        return offset

    def kalici_kil(self) -> None:
        """Şimdiye kadar yazılanlar diske insin. Her kayıtta değil, iş bitince bir kez çağrılır: yüzlerce
        kaydı olan bir iş yüzlerce kez beklemez."""
        if self._kirli and self._fh is not None:
            os.fsync(self._fh.fileno())
        self._kirli = False

    def _persist_evidence(self, b: Branch) -> None:
        self._append({"op": "ev", "id": b.id, "e": b.evidence.to_dict(), "s": b.state.value})
        if self._tier.get(b.id) is Tier.SOGUK and self.path is not None:
            self._cold_patch[b.id] = (b.evidence, b.state)
        if b.kind is BranchKind.OLGU and self._tier.get(b.id) is Tier.SICAK:
            # yasaklanan olgu komşu dizininden çıkar, geri dönen girer
            self._axis_remove(b)
            if b.state not in (State.YASAK, State.ARSIV):
                self._axis_add(b)

    def _read_branch_at(self, offset: int) -> Branch:
        assert self.path is not None
        with open(self.path, "rb") as fh:
            fh.seek(offset)
            rec = json.loads(fh.readline())
        return Branch.from_dict(self._migrate_record(rec)["b"], validate=False)

    def _migrate_record(self, rec: dict[str, Any]) -> dict[str, Any]:
        v = getattr(self, "_log_version", LOG_VERSION)
        while v < LOG_VERSION:
            step = MIGRATIONS.get(v)
            if step is None:
                raise StoreError(f"{v} → {v + 1} günlük geçişi tanımlı değil")
            rec = step(rec)
            v += 1
        return rec

    def _replay(self) -> None:
        # Çok sayıda küçük nesne oluşturulurken çöp toplayıcı süreyi katlıyor; geçici olarak kapat.
        enabled = gc.isenabled()
        gc.disable()
        try:
            self._replay_inner()
        finally:
            if enabled:
                gc.enable()

    def _replay_inner(self) -> None:
        """İki geçişli, akış halinde okuma; günlüğün tamamı belleğe alınmaz.

        1. geçiş: her dalın son 'put' kaydının konumu, katmanı, sonradan gelen kanıtı
           ve silinenler çıkarılır. 'put' kayıtları burada tam ayrıştırılmaz.
        2. geçiş: yalnızca her dalın son kaydı okunup dizinlere eklenir.
        """
        assert self.path is not None
        last_put: dict[str, int] = {}
        tiers: dict[str, Tier] = {}
        patches: dict[str, tuple[dict[str, Any], str]] = {}
        with open(self.path, "rb") as fh:
            first = fh.readline()
            try:
                header = json.loads(first) if first.endswith(b"\n") else None
            except json.JSONDecodeError as e:
                raise CorruptLogError("günlük başlığı okunamadı") from e
            if not isinstance(header, dict) or header.get("format") != LOG_FORMAT:
                raise CorruptLogError(
                    f"{self.path} bir dal günlüğü değil (başka bir program oluşturmuş olabilir). "
                    "Dosyaya dokunmadım; adını değiştirirsen Arboris yeni bir hafıza açar.")
            self._log_version: int = int(header.get("version", 0))
            if self._log_version > LOG_VERSION:
                raise StoreError(
                    f"günlük daha yeni bir sürümden ({self._log_version}); güncelleme gerekli")
            fast = self._log_version == LOG_VERSION
            offset = good_end = len(first)
            for raw in fh:
                if not raw.endswith(b"\n"):
                    # Çökme sırasında yarım kalmış son kayıt: at ve dosyayı kes.
                    self.recovered_bytes = len(raw)
                    break
                if fast and raw.startswith(_PUT_PREFIX):
                    bid = raw[len(_PUT_PREFIX):len(_PUT_PREFIX) + 32].decode("ascii")
                    tier = Tier.SOGUK if raw.rstrip().endswith(b'"t":"soguk"}') else Tier.SICAK
                    self._replay_put(bid, offset, tier, last_put, tiers, patches)
                else:
                    try:
                        rec = self._migrate_record(json.loads(raw))
                    except json.JSONDecodeError as e:
                        raise CorruptLogError(f"{offset}. bayttaki kayıt bozuk (son kayıt değil)") from e
                    op = rec.get("op")
                    if op == "put":
                        self._replay_put(rec["b"]["id"], offset, Tier(rec.get("t", "sicak")),
                                         last_put, tiers, patches)
                    elif op == "tier":
                        tiers[rec["id"]] = Tier(rec["t"])
                    elif op == "ev":
                        patches[rec["id"]] = (rec["e"], rec["s"])
                    elif op == "dep":
                        for u in rec["on"]:
                            self._rdeps.setdefault(u, set()).add(rec["id"])
                    elif op == "sus":
                        if rec["n"] > 0:
                            self._suspect[rec["id"]] = rec["n"]
                        else:
                            self._suspect.pop(rec["id"], None)
                    elif op == "del":
                        self._deleted[rec["id"]] = rec.get("reason", "")
                        last_put.pop(rec["id"], None)
                        tiers.pop(rec["id"], None)
                        patches.pop(rec["id"], None)
                    else:
                        raise CorruptLogError(f"{offset}. baytta bilinmeyen işlem: {op!r}")
                offset += len(raw)
                good_end = offset
        if self.recovered_bytes:
            with open(self.path, "r+b") as fh:
                fh.truncate(good_end)

        with open(self.path, "rb") as fh:
            for off, bid in sorted((o, b) for b, o in last_put.items()):
                fh.seek(off)
                rec = self._migrate_record(json.loads(fh.readline()))
                b = Branch.from_dict(rec["b"], validate=False)  # kendi günlüğümüz: güvenilir
                patch = patches.get(bid)
                if patch is not None:
                    b.evidence, b.state = Evidence.from_dict(patch[0]), State(patch[1])
                self._index(b, tiers[bid], off)
                if tiers[bid] is Tier.SOGUK and patch is not None:
                    self._cold_patch[bid] = (b.evidence, b.state)

    def _replay_put(self, bid: str, offset: int, tier: Tier, last_put: dict[str, int],
                    tiers: dict[str, Tier], patches: dict[str, tuple[dict[str, Any], str]]) -> None:
        last_put[bid] = offset
        tiers[bid] = tier
        patches.pop(bid, None)
        self._deleted.pop(bid, None)

    def _fsync_dir(self) -> None:
        assert self.path is not None
        try:
            fd = os.open(self.path.parent, os.O_RDONLY)
        except OSError:  # pragma: no cover — bazı sistemlerde dizin açılamaz
            return
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
