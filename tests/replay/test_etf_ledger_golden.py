"""Golden master for every running ETF ledger and paper slot (FWD-TURN, research/prereg/fwd_turn_2026-11.md §7).

Every `config/paper_slots.yml` entry (paper slots and virtual ledgers) whose strategy is a registered signal strategy
computed from ETF bars alone is run on one fixed synthetic market; the SHA-256 of its weight matrix (rounded to 10
decimals) and its rebalance dates must equal the committed fixture, which was generated BEFORE the `trend_rule`
option was added to `round3.EtfTrendSleeve`. So adding an option (default = today's rule) provably changes no running
ledger or slot. Entries registered later (their own `start` after the fixture) are listed in `NEW_SINCE_FIXTURE`.

Regenerate only for an intended change, in the same commit, saying why:
    REGEN_ETF_GOLDEN=1 PYTHONPATH=src .venv/bin/pytest -q tests/replay/test_etf_ledger_golden.py
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.vector import Panels
from alpha_bot.execution.slots import load_slots
from alpha_bot.strategies.signal import get_signal_strategy, signal_strategies

FIXTURE = Path(__file__).parent / "fixtures" / "etf_ledgers_golden_v1.json"
REGEN = os.environ.get("REGEN_ETF_GOLDEN") == "1"
NEW_SINCE_FIXTURE = {"fwd_turn_core"}          # forward twins added after the fixture (not running ledgers yet)
CASH_LIKE = {"BIL", "SHY", "CASH"}


def etf_entries() -> dict[str, tuple[str, dict, list[str]]]:
    """name → (strategy, params, symbols) for slot / virtual entries that are ETF-only signal strategies."""
    import alpha_bot.backtest.research as research
    research.load_strategy_modules()
    cfg = load_slots()
    known = set(signal_strategies())
    out = {}
    rows = [(f"slot:{n}", s) for n, s in cfg.slots.items()] + \
        [(f"virtual:{n}", s) for n, s in cfg.virtual.strategies.items()]
    for name, s in rows:
        syms = list(getattr(s, "symbols", None) or [])
        if (s.strategy not in known or not syms or len(syms) > 20 or getattr(s, "inputs", None)
                or getattr(s, "fundamentals", None)):
            continue
        out[name] = (s.strategy, dict(s.params or {}), syms)
    return out


def market(symbols: list[str], n: int = 1500, seed: int = 20261130) -> Panels:
    """Deterministic trending synthetic bars for `symbols` (cash-like ones accrue slowly)."""
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2019-01-02", periods=n)
    frames = {}
    for k, s in enumerate(sorted(symbols)):
        if s in CASH_LIKE:
            c = 100 * np.exp(np.cumsum(np.full(n, 0.00012)))
            o = c
        else:
            vol = np.where(np.arange(n) % 400 < 200, 0.006, 0.018) * (1 + 0.15 * (k % 5))
            drift = 0.0005 * np.sin(np.arange(n) / (70 + 13 * k))
            c = 100 * np.exp(np.cumsum(rng.normal(drift, vol)))
            o = c * (1 + rng.normal(0, 0.001, n))
        c, o = np.round(c, 6), np.round(o, 6)
        frames[s] = pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c,
                                  "volume": 1e6}, index=idx)
    return Panels(**{f: pd.DataFrame({s: d[f] for s, d in frames.items()}) for f in
                     ("open", "high", "low", "close", "volume")}, benchmark=frames.get("SPY"),
                  meta={"calendar": idx})


def fingerprint(strategy: str, params: dict, symbols: list[str]) -> dict:
    s = get_signal_strategy(strategy)(**params)
    w = s.weights(market(symbols))
    w = w.reindex(columns=sorted(w.columns))
    arr = np.round(w.to_numpy(dtype=float), 10) + 0.0          # +0.0 folds -0.0 into 0.0
    reb = getattr(s, "rebalance", None)
    reb = [str(d.date()) for d in pd.DatetimeIndex(reb)] if not isinstance(reb, str) and reb is not None else reb
    return {"weights_sha256": hashlib.sha256(np.nan_to_num(arr, nan=-9.0).tobytes()).hexdigest(),
            "columns": list(map(str, w.columns)), "rows": int(len(w)),
            "rebalance_sha256": hashlib.sha256(json.dumps(reb).encode()).hexdigest(),
            "abs_sum": float(np.nansum(np.abs(arr)))}


def test_running_etf_ledgers_and_slots_are_byte_identical():
    entries = etf_entries()
    got = {n: fingerprint(*e) for n, e in sorted(entries.items()) if n.split(":", 1)[1] not in NEW_SINCE_FIXTURE}
    if REGEN:
        FIXTURE.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE.write_text(json.dumps(got, indent=1, sort_keys=True) + "\n")
        pytest.skip("ETF ledger golden fixture regenerated; commit it")
    exp = json.loads(FIXTURE.read_text())
    assert set(got) == set(exp), "a running ETF entry was added or removed: update NEW_SINCE_FIXTURE or regenerate"
    for name in exp:
        assert got[name]["columns"] == exp[name]["columns"], name
        assert got[name]["rows"] == exp[name]["rows"], name
        assert got[name]["rebalance_sha256"] == exp[name]["rebalance_sha256"], f"{name}: rebalance dates changed"
        assert got[name]["abs_sum"] == pytest.approx(exp[name]["abs_sum"], rel=1e-12), f"{name}: weights changed"
        assert got[name]["weights_sha256"] == exp[name]["weights_sha256"], f"{name}: weights changed"


def test_golden_covers_every_trend_sleeve_ledger():
    names = {n.split(":", 1)[1] for n in json.loads(FIXTURE.read_text())}
    for must in ("core_portfolio", "core_growth", "sb3_superbot", "fwd_lean_sb3", "sb2_core_gold", "core_tranche",
                 "etf_trend_sleeve", "b1_trend_blend", "slot2", "slot5", "slot8"):
        assert must in names, must
