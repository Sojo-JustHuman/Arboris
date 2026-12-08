import json
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from dal import Branch, BranchKind, BranchStore, Outcome, State, Tier
from dal.core import store as store_mod
from dal.core.store import CorruptLogError, StoreError


def fact(a: float, b: float, result: float | None = None, op: str = "+",
         region: str = "matematik/aritmetik") -> Branch:
    if result is None and op == "+":
        result = a + b
    return Branch.create(region, "olgu", {"op": op, "args": [a, b], "result": result})


@pytest.fixture(params=["bellek", "disk"])
def make_store(request: pytest.FixtureRequest, tmp_path: Path):  # type: ignore[no-untyped-def]
    def _make() -> BranchStore:
        return BranchStore(None if request.param == "bellek" else tmp_path / "d.dallog")
    return _make


def test_put_get_fact(make_store) -> None:  # type: ignore[no-untyped-def]
    s = make_store()
    b = s.put(fact(5, 8))
    assert s.get(b.id) is b and len(s) == 1
    f = s.fact("matematik/aritmetik", "+", (5, 8))
    assert f is not None and f.knowledge["result"] == 13
    assert s.fact("matematik/aritmetik", "+", (8, 5)) is None


def test_neighbors(make_store) -> None:  # type: ignore[no-untyped-def]
    s = make_store()
    for x in (1, 2, 4, 8):
        s.put(fact(5, x))
    n = s.neighbors("matematik/aritmetik", "+", (5, 3), axis=1)
    assert n.low is not None and n.high is not None
    assert n.low.knowledge["args"] == [5, 2] and n.high.knowledge["args"] == [5, 4]
    n = s.neighbors("matematik/aritmetik", "+", (5, 2), axis=1)  # tam eşleşme komşu değil
    assert n.low.knowledge["args"] == [5, 1] and n.high.knowledge["args"] == [5, 4]  # type: ignore[union-attr]
    edge = s.neighbors("matematik/aritmetik", "+", (5, 100), axis=1)
    assert edge.high is None and edge.low is not None
    other = s.neighbors("matematik/aritmetik", "+", (6, 3), axis=1)  # diğer argüman farklı
    assert other.low is None and other.high is None
    # Eksen 0: ikinci argüman sabit.
    s.put(fact(7, 4))
    n0 = s.neighbors("matematik/aritmetik", "+", (6, 4), axis=0)
    assert n0.low.knowledge["args"] == [5, 4] and n0.high.knowledge["args"] == [7, 4]  # type: ignore[union-attr]


def test_banned_and_undefined_facts_are_not_neighbors(make_store) -> None:  # type: ignore[no-untyped-def]
    s = make_store()
    a, b, c = s.put(fact(1, 1)), s.put(fact(1, 2)), s.put(fact(1, 3))
    s.put(Branch.create("matematik/aritmetik", "olgu", {"op": "/", "args": [1, 0], "result": None}))
    assert s.neighbors("matematik/aritmetik", "/", (1, 1), axis=1).low is None
    s.record(b.id, Outcome.YANLIS)
    s.record(b.id, Outcome.YANLIS)
    assert s.get(b.id).state is State.YASAK
    n = s.neighbors("matematik/aritmetik", "+", (1, 2.5), axis=1)
    assert n.low is a and n.high is c


def test_region_prefix(make_store) -> None:  # type: ignore[no-untyped-def]
    s = make_store()
    s.put(fact(1, 1, region="matematik/aritmetik"))
    s.put(fact(1, 1, region="matematik/cebir"))
    s.put(fact(1, 1, region="matematik2/x"))
    s.put(Branch.create("matematik", "kalip", {"k": 1}))
    assert len(list(s.region("matematik"))) == 3
    assert len(list(s.region("matematik", kind=BranchKind.OLGU))) == 2
    assert len(list(s.region("matematik/cebir"))) == 1


def test_tiers(make_store) -> None:  # type: ignore[no-untyped-def]
    s = make_store()
    a, b = s.put(fact(1, 1)), s.put(fact(1, 3))
    s.set_tier(a.id, Tier.SOGUK)
    assert s.count(Tier.SOGUK) == 1 and s.tier_of(a.id) is Tier.SOGUK
    assert s.get(a.id).id == a.id  # soğuk dal okunabilir
    assert s.fact("matematik/aritmetik", "+", (1, 1)) is not None  # tam eşleşme soğukta da
    n = s.neighbors("matematik/aritmetik", "+", (1, 2), axis=1)
    assert n.low is None and n.high is b  # komşu arama yalnızca sıcak katmanda
    assert list(s.region("matematik")) == [s.get(b.id)]
    assert len(list(s.region("matematik", include_cold=True))) == 2
    s.record(a.id, Outcome.KESIN)  # soğuk dala kanıt
    assert s.get(a.id).evidence.exact == 1
    s.set_tier(a.id, Tier.SICAK)
    assert s.get(a.id).evidence.exact == 1
    assert s.neighbors("matematik/aritmetik", "+", (1, 2), axis=1).low is not None


def test_delete_blacklists(make_store) -> None:  # type: ignore[no-untyped-def]
    s = make_store()
    a = s.put(fact(1, 1))
    with pytest.raises(ValueError):
        s.delete(a.id, " ")
    s.delete(a.id, "bozuk paket")
    assert a.id not in s and s.is_deleted(a.id)
    with pytest.raises(StoreError):
        s.put(fact(1, 1))


def test_cool_low_utility(make_store) -> None:  # type: ignore[no-untyped-def]
    s = make_store()
    good, bad = s.put(fact(1, 1)), s.put(fact(1, 2))
    for _ in range(25):
        s.record_use(good.id, match_cost_ns=100, saved_cost_ns=5000)
        s.record_use(bad.id, match_cost_ns=900, saved_cost_ns=10)
    assert s.cool_low_utility() == [bad.id]
    assert s.tier_of(bad.id) is Tier.SOGUK and s.tier_of(good.id) is Tier.SICAK


# ------------------------------------------------------------------ kalıcılık


def test_persistence_roundtrip(tmp_path: Path) -> None:
    p = tmp_path / "d.dallog"
    with BranchStore(p) as s:
        a, b, c = s.put(fact(1, 1)), s.put(fact(1, 2)), s.put(fact(1, 3))
        for _ in range(3):
            s.record(a.id, Outcome.KESIN)
        s.set_tier(b.id, Tier.SOGUK)
        s.record(b.id, Outcome.YAKLASIK)
        s.delete(c.id, "test")
    with BranchStore(p) as r:
        assert len(r) == 2 and r.is_deleted(c.id)
        assert r.get(a.id).state is State.ETKIN and r.get(a.id).evidence.exact == 3
        assert r.tier_of(b.id) is Tier.SOGUK and r.get(b.id).evidence.approx == 1


def test_crash_recovery_truncated_tail(tmp_path: Path) -> None:
    p = tmp_path / "d.dallog"
    with BranchStore(p) as s:
        a = s.put(fact(1, 1))
        s.put(fact(1, 2))
    raw = p.read_bytes()
    p.write_bytes(raw[:-15])  # son kayıt yarım kaldı
    with BranchStore(p) as r:
        assert r.recovered_bytes > 0 and len(r) == 1 and a.id in r
        r.put(fact(1, 3))  # kurtarmadan sonra yazmaya devam edilebilir
    with BranchStore(p) as r2:
        assert len(r2) == 2


def test_corruption_in_middle_is_detected(tmp_path: Path) -> None:
    p = tmp_path / "d.dallog"
    with BranchStore(p) as s:
        s.put(fact(1, 1))
        s.put(fact(1, 2))
    lines = p.read_bytes().split(b"\n")
    lines[1] = b'{"op": bozuk'
    p.write_bytes(b"\n".join(lines))
    with pytest.raises(CorruptLogError):
        BranchStore(p)


def test_rejects_foreign_or_newer_files(tmp_path: Path) -> None:
    p = tmp_path / "x.dallog"
    p.write_text('{"format":"baska"}\n')
    with pytest.raises(CorruptLogError):
        BranchStore(p)
    p.write_text(json.dumps({"format": "dal-log", "version": 999}) + "\n")
    with pytest.raises(StoreError):
        BranchStore(p)


def test_compaction(tmp_path: Path) -> None:
    p = tmp_path / "d.dallog"
    with BranchStore(p) as s:
        a, b = s.put(fact(1, 1)), s.put(fact(1, 2))
        for _ in range(200):
            s.record_use(a.id, 10, 20)
        s.set_tier(b.id, Tier.SOGUK)
        s.record(b.id, Outcome.KESIN)
        big = p.stat().st_size
        s.compact()
        assert p.stat().st_size < big / 5
        assert s.get(b.id).evidence.exact == 1  # soğuk dal konumu güncellendi
        s.put(fact(1, 4))
    with BranchStore(p) as r:
        assert len(r) == 3 and r.get(a.id).evidence.uses == 200


def test_migration(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Eski sürüm günlük, kayıtlı geçiş adımıyla okunur."""
    p = tmp_path / "eski.dallog"
    b = fact(2, 3).to_dict()
    old = dict(b)
    old["eski_ad"] = old.pop("knowledge")  # 0. sürümde alanın adı farklıydı
    p.write_text(json.dumps({"format": "dal-log", "version": 0}) + "\n"
                 + json.dumps({"op": "put", "b": old}) + "\n")

    def v0_to_v1(rec: dict) -> dict:  # type: ignore[type-arg]
        if rec.get("op") == "put":
            rec["b"]["knowledge"] = rec["b"].pop("eski_ad")
        return rec

    monkeypatch.setitem(store_mod.MIGRATIONS, 0, v0_to_v1)
    with BranchStore(p) as s:
        assert s.get(b["id"]).knowledge["result"] == 5
    monkeypatch.delitem(store_mod.MIGRATIONS, 0)
    with pytest.raises(StoreError):
        BranchStore(p)


# ---------------------------------------------------- özellik tabanlı test


@settings(max_examples=60, deadline=None)
@given(
    xs=st.lists(st.integers(-50, 50), min_size=1, max_size=40, unique=True),
    q=st.floats(-60, 60, allow_nan=False),
    cold=st.sets(st.integers(0, 39), max_size=10),
)
def test_neighbors_match_brute_force(xs: list[int], q: float, cold: set[int]) -> None:
    s = BranchStore()
    ids = [s.put(fact(3, x)).id for x in xs]
    for i in cold:
        if i < len(ids):
            s.set_tier(ids[i], Tier.SOGUK)
    hot = [x for i, x in enumerate(xs) if i not in cold]
    lows = [x for x in hot if x < q]
    highs = [x for x in hot if x > q]
    n = s.neighbors("matematik/aritmetik", "+", (3, q), axis=1)
    assert (n.low.knowledge["args"][1] if n.low else None) == (max(lows) if lows else None)
    assert (n.high.knowledge["args"][1] if n.high else None) == (min(highs) if highs else None)


# ---------------------------------------------------------- bağımlılık takibi


def test_dependency_links_invalidation_and_persistence(tmp_path: Path) -> None:
    p = tmp_path / "d.dallog"
    with BranchStore(p) as s:
        f1, f2 = s.put(fact(1, 1)), s.put(fact(1, 2))
        r1 = s.put(Branch.create("matematik/aritmetik", "kural", {"op": "+", "rule": "a"}))
        r2 = s.put(Branch.create("matematik/aritmetik", "kural", {"op": "*", "rule": "b"}))
        assert s.link(r1.id, [f1.id, f2.id, f1.id]) == 2
        assert s.link(r1.id, [f1.id]) == 0  # tekrar eden bağ yazılmaz
        s.link(r2.id, [r1.id])  # r2, r1'i kullanıyor (dolaylı bağımlılık)
        assert s.dependents(f1.id) == {r1.id}
        marked = s.invalidate(f1.id)
        assert marked == [r1.id, r2.id] and s.is_suspect(r1.id) and s.is_suspect(r2.id)
        assert s.invalidate(f1.id, depth=1) == [r1.id]
        assert s.prove(r1.id) == 2
    with BranchStore(p) as r:
        assert r.dependents(f1.id) == {r1.id} and r.dependents(r1.id) == {r2.id}
        assert r.suspects() == {r1.id: 2, r2.id: 3}
        r.prove(r2.id), r.prove(r2.id)
        assert r.prove(r2.id) == 0 and not r.is_suspect(r2.id)
        r.compact()
    with BranchStore(p) as c:
        assert c.dependents(f2.id) == {r1.id} and c.suspects() == {r1.id: 2}
