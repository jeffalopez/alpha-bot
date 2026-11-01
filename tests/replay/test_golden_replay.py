"""Golden-master replay: a fixed synthetic market run through the reference engine, the vector engine,
the built-in strategies and the momentum smoke strategy, compared with committed expected outputs.

Any change in fills, costs, timing, delisting handling, weight construction or risk clamping moves
these numbers. If a change is *intended*, regenerate and commit the fixture in the same commit,
explaining why the numbers moved:

    REGEN_GOLDEN=1 PYTHONPATH=src .venv/bin/pytest -q tests/replay

Inputs are stored in the fixture too (not regenerated from an RNG), so a numpy upgrade can't move them.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.engine import CostModel, run_backtest
from alpha_bot.backtest.vector import Panels, run_vector_backtest
from alpha_bot.risk.manager import RiskLimits, RiskManager
from alpha_bot.strategies.builtin import BuyAndHold, TrendSMA
from alpha_bot.strategies.smoke import Momentum12_1

FIXTURE = Path(__file__).parent / "fixtures" / "golden_v1.json"
REGEN = os.environ.get("REGEN_GOLDEN") == "1"


def make_inputs() -> tuple[pd.DataFrame, pd.DataFrame]:
    """The scenario: 6 symbols × 320 sessions. S2 has random missing days, S3 lists late, S4 delists
    (data ends) mid-sample, S5 has an unadjusted 2:1 split jump and a missing-open day."""
    rng = np.random.default_rng(20261031)
    idx = pd.bdate_range("2019-01-02", periods=320)
    OP, C = {}, {}
    for k in range(6):
        r = rng.normal(0.0004 * (k - 2), 0.015, len(idx))
        c = 40.0 * (1 + k) * np.exp(np.cumsum(r))
        o = np.r_[c[0], c[:-1]] * np.exp(rng.normal(0, 0.004, len(idx)))
        OP[f"S{k}"], C[f"S{k}"] = o, c
    OP, C = pd.DataFrame(OP, index=idx), pd.DataFrame(C, index=idx)
    holes = rng.random(len(idx)) < 0.05
    OP.loc[holes, "S2"], C.loc[holes, "S2"] = np.nan, np.nan
    OP.iloc[:60, 3], C.iloc[:60, 3] = np.nan, np.nan
    OP.iloc[230:, 4], C.iloc[230:, 4] = np.nan, np.nan
    OP.iloc[150:, 5] /= 2
    C.iloc[150:, 5] /= 2
    OP.iloc[200, 5] = np.nan
    return OP.round(6), C.round(6)


def load_inputs() -> tuple[pd.DataFrame, pd.DataFrame]:
    if REGEN or not FIXTURE.exists():
        return make_inputs()
    g = json.loads(FIXTURE.read_text())["inputs"]
    idx = pd.DatetimeIndex(g["index"])
    return (pd.DataFrame(g["open"], index=idx, dtype=float), pd.DataFrame(g["close"], index=idx, dtype=float))


def bars_of(OP: pd.DataFrame, C: pd.DataFrame) -> dict[str, pd.DataFrame]:
    out = {}
    for s in C.columns:
        df = pd.DataFrame({"open": OP[s], "high": np.fmax(OP[s], C[s]), "low": np.fmin(OP[s], C[s]), "close": C[s],
                           "volume": 1e6})
        out[s] = df[df["open"].notna() | df["close"].notna()]
    return out


def run_scenarios(OP: pd.DataFrame, C: pd.DataFrame) -> dict:
    bars = bars_of(OP, C)
    syms = list(C.columns)
    out: dict = {}

    def pack(equity: pd.Series, costs: float, n_trades: int, final_w: pd.Series) -> dict:
        return {"equity": [float(x) for x in equity.to_numpy()], "total_costs": float(costs),
                "n_trades": int(n_trades), "final_weights": {k: float(v) for k, v in final_w.items()}}

    r = run_backtest(BuyAndHold(["S0", "S1"]), bars, 100_000, CostModel(5.0, 1.0))
    out["engine_buy_and_hold"] = pack(r.equity, r.total_costs, len(r.trades), r.weights.iloc[-1])
    r = run_backtest(TrendSMA(syms, window=20), bars, 100_000, CostModel(10.0),
                     risk=RiskManager(RiskLimits(max_position_weight=0.2)))
    out["engine_trend_sma"] = pack(r.equity, r.total_costs, len(r.trades), r.weights.iloc[-1])

    p = Panels(open=OP, high=C, low=C, close=C, volume=C * 0 + 1e6)
    w = Momentum12_1(lookback=60, skip=5, top_n=2).weights(p)
    v = run_vector_backtest(w, OP, C, slippage_bps=5.0, rebalance="monthly", band=0.002)
    out["vector_momentum_monthly"] = pack(v.equity, v.total_costs, v.trades.sum(), v.weights.iloc[-1])
    rng = np.random.default_rng(7)
    wr = pd.DataFrame(rng.random(C.shape), index=C.index, columns=syms)
    wr.iloc[::17, 2] = np.nan
    v = run_vector_backtest(wr, OP, C, slippage_bps=12.0, commission_per_order=1.0, rebalance="weekly", band=0.01,
                            max_weight=0.3, max_gross=0.9)
    out["vector_random_weekly_capped"] = pack(v.equity, v.total_costs, v.trades.sum(), v.weights.iloc[-1])
    v = run_vector_backtest(wr, OP, C, slippage_bps=5.0, rebalance="daily", band=0.0,
                            risk=RiskManager(RiskLimits(max_position_weight=0.25, max_gross_exposure=0.8)))
    out["vector_random_daily_risk"] = pack(v.equity, v.total_costs, v.trades.sum(), v.weights.iloc[-1])
    return out


def test_golden_replay():
    OP, C = load_inputs()
    got = run_scenarios(OP, C)
    if REGEN:
        FIXTURE.parent.mkdir(parents=True, exist_ok=True)
        inputs = {"index": [str(d.date()) for d in C.index],
                  "open": {s: [None if np.isnan(x) else x for x in OP[s]] for s in OP},
                  "close": {s: [None if np.isnan(x) else x for x in C[s]] for s in C}}
        FIXTURE.write_text(json.dumps({"inputs": inputs, "expected": got}, indent=0, sort_keys=True))
        pytest.skip("golden fixture regenerated; commit it")
    exp = json.loads(FIXTURE.read_text())["expected"]
    assert set(got) == set(exp)
    for name in exp:
        g, e = got[name], exp[name]
        assert g["n_trades"] == e["n_trades"], name
        assert g["total_costs"] == pytest.approx(e["total_costs"], rel=1e-10, abs=1e-8), name
        assert np.allclose(g["equity"], e["equity"], rtol=1e-10, atol=1e-8), f"{name}: equity path changed"
        assert g["final_weights"].keys() == e["final_weights"].keys(), name
        for k in e["final_weights"]:
            assert g["final_weights"][k] == pytest.approx(e["final_weights"][k], rel=1e-9, abs=1e-12), (name, k)

