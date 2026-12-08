import pytest

from dal import Boundary, BoundaryKind, Branch, BranchKind, Evidence, Outcome, Provenance, State
from dal.core.boundary import BoundarySource
from dal.core.lifecycle import LifecycleConfig, label, next_state, should_cool


def fact(a: float, b: float, result: float | None, op: str = "+") -> Branch:
    return Branch.create("matematik/aritmetik", "olgu", {"op": op, "args": [a, b], "result": result})


def test_id_is_content_derived_and_stable() -> None:
    x = fact(5, 8, 13)
    y = fact(5.0, 8.0, 13.0)  # 5.0 ile 5 aynı içerik
    assert x.id == y.id and len(x.id) == 32
    assert fact(5, 9, 14).id != x.id
    # Sınırlar kimliğe girer, biçimlendirme girmez.
    a = Branch.create("m/c", "kalip", {"k": 1}, ["b!=0"])
    b = Branch.create("m/c", "kalip", {"k": 1}, ["(b ≠ 0)"])
    assert a.id == b.id


def test_learned_exceptions_do_not_change_id() -> None:
    b = fact(1, 2, 3)
    before = b.id
    b.exceptions.append(Boundary("a > 100"))
    assert b.id == before


def test_validation() -> None:
    with pytest.raises(ValueError):
        Branch.create("Bölge//bozuk", "olgu", {"op": "+", "args": [1], "result": 1})
    with pytest.raises(ValueError):
        Branch.create("m", "olgu", {"op": "+", "args": []})
    with pytest.raises(ValueError):
        Branch.create("m", "olgu", {"op": "+", "args": [True], "result": 1})
    with pytest.raises(ValueError):
        Boundary("x", kind=BoundaryKind.KADEMELI)  # tolerans yok
    with pytest.raises(ValueError):
        Boundary("x > 1", tolerance=0.1)  # kesin sınır tolerans almaz
    assert Branch.create("matematik/çarpım-tablosu", "olgu",
                         {"op": "*", "args": [2, 3], "result": 6}).region


def test_boundaries_and_exceptions() -> None:
    b = Branch.create("m/bolme", "kalip", {"kural": "x/1 = x"}, ["b != 0"])
    assert b.is_open({"b": 2}).open
    closed = b.is_open({"b": 0})
    assert not closed.open and "b != 0" in (closed.reason or "")
    assert not b.is_open({}).open  # eksik değişken: güvenli tarafta kapanır
    b.exceptions.append(Boundary("b > 1000"))
    assert not b.is_open({"b": 5000}).open


def test_graded_boundary() -> None:
    g = Boundary("abs(v) / c", kind=BoundaryKind.KADEMELI, tolerance=0.01,
                 source=BoundarySource.DENEYIM)
    assert g.evidence is not None  # deneyim sınırı kendi kanıtını taşır
    assert g.check({"v": 1000, "c": 300000}).holds
    r = g.check({"v": 10000, "c": 300000})
    assert not r.holds and r.margin is not None and r.margin < 0


def test_seed_branches_start_usable() -> None:
    s = Branch.create("m", "kalip", {"x": 1}, provenance=Provenance.TOHUM)
    assert s.state is State.ETKIN
    assert fact(1, 1, 2).state is State.ADAY


def test_user_rule_first_failure_is_neutral_repeat_bans() -> None:
    b = fact(1, 2, 3)
    b.record(Outcome.YANLIS)
    assert b.state is State.ADAY and label(b.state, b.evidence) == "şüpheli"
    b.record(Outcome.YANLIS)
    assert b.state is State.YASAK
    # Yeterli yeni kanıtla geri dönebilir.
    for _ in range(8):
        b.record(Outcome.KESIN)
    assert b.state is State.ETKIN


def test_promotion_and_hysteresis() -> None:
    cfg = LifecycleConfig()
    b = fact(2, 2, 4)
    for _ in range(3):
        b.record(Outcome.KESIN, cfg)
    assert b.state is State.ETKIN
    for _ in range(13):
        b.record(Outcome.KESIN, cfg)
    assert b.state is State.KARARLI
    b.record(Outcome.YANLIS, cfg)  # tek hata kararlı dalı düşürmez
    assert b.state is State.KARARLI
    for _ in range(3):
        b.record(Outcome.YANLIS, cfg)
    assert b.state is State.ETKIN


def test_vector_only_branch_cannot_become_stable() -> None:
    ev = Evidence(exact=100)
    assert next_state(State.ETKIN, ev, symbolic=False) is State.ETKIN
    assert next_state(State.ETKIN, ev, symbolic=True) is State.KARARLI


def test_manual_states_ignore_evidence() -> None:
    assert next_state(State.ARSIV, Evidence(wrong=50)) is State.ARSIV


def test_config_requires_hysteresis() -> None:
    with pytest.raises(ValueError):
        LifecycleConfig(stable_lower=0.7, demote_lower=0.8)


def test_net_utility() -> None:
    ev = Evidence()
    for _ in range(25):
        ev.record_use(match_cost_ns=500, saved_cost_ns=100)
    assert ev.net_utility_ns < 0 and should_cool(ev)
    with pytest.raises(ValueError):
        ev.record_use(-1, 0)


def test_evidence_merge_and_confidence() -> None:
    a, b = Evidence(exact=3, last_seen=1.0), Evidence(wrong=1, last_seen=5.0)
    m = a.merge(b)
    assert (m.exact, m.wrong, m.last_seen) == (3, 1, 5.0)
    assert Evidence().confidence == 0.0
    assert -1 < m.confidence < 1


def test_roundtrip_preserves_unknown_fields() -> None:
    b = Branch.create("m/x", BranchKind.KALIP, {"k": [1, 2]}, ["x > 0"],
                      valid_in={"python": ">=3.11"}, depends_on=["0" * 32])
    d = b.to_dict()
    d["gelecek_alan"] = {"a": 1}
    c = Branch.from_dict(d)
    assert c.extra == {"gelecek_alan": {"a": 1}}
    assert c.to_dict() == d
    d["version"] = 99
    with pytest.raises(ValueError):
        Branch.from_dict(d)
