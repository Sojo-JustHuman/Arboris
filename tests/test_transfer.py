"""Alanlar arası aktarım ve tabana göre genelleştirilmiş basamak işlemleri."""

from __future__ import annotations

import random

from dal import BranchStore
from dal.core.branch import Provenance
from dal.core.lifecycle import USABLE_STATES, State
from dal.interfaces import Method, Question
from dal.learn.transfer import signature, transfer_methods
from dal.math import REGION, MathVerifier, seed_arithmetic
from dal.math.digits import digits, number, solve
from dal.math.verifier import OPS, RegionalVerifier, modular_verifier
from dal.pipeline import Pipeline, PipelineConfig, TableRouter, discover

BIN, HEX, MOD = "matematik/ikili", "matematik/onaltilik", "matematik/mod7"
BASES = {REGION: 10, BIN: 2, HEX: 16, MOD: 7}


def test_digits_in_any_base() -> None:
    for base in (2, 7, 16):
        for n in (0, 1, base, 12345, 2**40 + 3):
            assert number(digits(n, base), base) == n

    def table(op: str, x: int, y: int):  # type: ignore[no-untyped-def]
        return ({"+": x + y, "*": x * y}[op], ()) if x < 16 and y < 16 else None

    res = solve("*", 0xBEEF, 0xCAFE, table, base=16)
    assert res is not None and res[0] == 0xBEEF * 0xCAFE


def world() -> tuple[Pipeline, RegionalVerifier]:
    ver = RegionalVerifier(MathVerifier(), {BIN: MathVerifier(), HEX: MathVerifier(),
                                            MOD: modular_verifier(7)})
    store = BranchStore()
    for r in BASES:
        seed_arithmetic(store, r)
    p = Pipeline(store, ver, TableRouter(dict.fromkeys(OPS, REGION)), cfg=PipelineConfig(cool_every=0))
    for r, base in BASES.items():
        for op in "+*":
            for a in range(base):
                for b in range(base):
                    p.solve(Question(r, op, (a, b)))
    rng = random.Random(0)
    probes = [(rng.randint(10, 9999), rng.randint(10, 9999)) for _ in range(30)]
    for op in "+*":
        assert discover(p, op, probes).found
    return p, ver


def test_signatures_separate_positional_from_modular() -> None:
    p, _ = world()
    dec = signature(p.small_value, REGION, "+", 10)
    assert dec == signature(p.small_value, HEX, "+", 16)
    mod = signature(p.small_value, MOD, "+", 7)
    assert mod is not None and dec is not None
    assert not mod["tasma"] and dec["tasma"]


def test_transfer_to_hex_is_verified_locally_and_answers_offline() -> None:
    p, ver = world()
    reps = [transfer_methods(p.store, p.small_value, REGION, HEX, op, target_base=16) for op in "+*"]
    assert all(r.transferred for r in reps)
    for r in reps:
        for bid in r.created:
            b = p.store.get(bid)
            assert b.provenance is Provenance.AKTARILDI and b.source_ref is not None
            assert b.state is State.ADAY and b.evidence.n == 0  # kaynak kanıtı taşınmaz
    rng = random.Random(1)
    c0 = ver.runs_in(HEX)
    for _ in range(30):
        p.solve(Question(HEX, rng.choice("+*"), (rng.randint(16, 10**6), rng.randint(16, 10**6))))
    assert ver.runs_in(HEX) - c0 < 12
    off = Pipeline(p.store, ver, p.router, cfg=PipelineConfig(allow_compute=False, learn=False))
    a, b = 0xDEADBEEF, 0xFEEDFACE
    ans = off.solve(Question(HEX, "*", (a, b)))
    assert ans.method is Method.YONTEM and ans.value == a * b


def test_modular_region_is_refused_and_forced_transfer_gets_banned() -> None:
    p, _ = world()
    refused = transfer_methods(p.store, p.small_value, REGION, MOD, "+", target_base=7)
    assert not refused.transferred and "imza" in refused.reason
    forced = transfer_methods(p.store, p.small_value, REGION, MOD, "+", target_base=7, force=True)
    assert forced.transferred
    rng = random.Random(2)
    wrong = 0
    for _ in range(40):
        q = Question(MOD, "+", (rng.randint(7, 10**6), rng.randint(7, 10**6)))
        ans = p.solve(q)
        wrong += ans.value != (q.args[0] + q.args[1]) % 7
    assert wrong == 0  # aday dal önce denenir; yanlış sonuç kullanıcıya verilmez
    assert all(p.store.get(bid).state not in USABLE_STATES or p.store.get(bid).evidence.n == 0
               for bid in forced.created)
    assert any(p.store.get(bid).state is State.YASAK for bid in forced.created)
