"""FWD-TURN (research/prereg/fwd_turn_2026-11.md): `core_turn` = R4-1 core with the GHM long-only dynamic trend rule.

Synthetic data only. The running ledgers' byte-identity is tests/replay/test_etf_ledger_golden.py.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from test_round3 import panels

from alpha_bot.execution.fake import FakeData, weekday_sessions
from alpha_bot.execution.slots import VirtualConfig, load_slots
from alpha_bot.execution.virtual import new_ledger, update_ledger
from alpha_bot.strategies.library import month_end_decisions
from alpha_bot.strategies.round3 import TREND_ASSETS, EtfTrendSleeve
from alpha_bot.strategies.round4 import CorePortfolio
from alpha_bot.strategies.rq_core_turn import (
    BE,
    BU,
    CO,
    FWD_TURN_ALPHAS,
    RE,
    CoreTurn,
    DynamicTrendSleeve,
    ghm_alphas,
    turn_pairs,
    turn_positions,
    turn_states,
)
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy

ALPHA_FILE = Path(__file__).resolve().parents[1] / "research" / "prereg" / "fwd_turn_alpha.json"


def _p():
    return panels(n=1400, seed=3)


def _const(a_co: float, a_re: float) -> dict:
    return {a: (a_co, a_re) for a in TREND_ASSETS}


# ------------------------------------------------------------------ frozen spec
def test_frozen_alphas_agree_everywhere_and_config_is_core_portfolio_plus_rule():
    frozen = json.loads(ALPHA_FILE.read_text())
    assert frozen["data"]["end"] <= "2022-12-31" and frozen["data"]["slow_sessions"] == 252
    assert frozen["data"]["fast_sessions"] == 42 and frozen["data"]["min_months_per_state"] == 12
    for a in TREND_ASSETS:
        assert tuple(frozen["alphas"][a]) == FWD_TURN_ALPHAS[a]
        assert frozen["assets"][a]["last_month_end"] <= "2022-11-30"     # its next-month return ends ≤ 2022-12-31
    v = load_slots().virtual.strategies
    turn, core = v["fwd_turn_core"], v["core_portfolio"]
    assert turn.strategy == "core_turn" and core.strategy == "core_portfolio"
    assert {k: x for k, x in turn.params.items() if k != "turn_alphas"} == core.params
    assert {a: tuple(x) for a, x in turn.params["turn_alphas"].items()} == FWD_TURN_ALPHAS
    assert (turn.symbols, turn.lookback, turn.inputs) == (core.symbols, core.lookback, core.inputs)
    assert turn.start == date(2026, 12, 31)                            # day 0 (forward only)


def test_registered_defaults():
    s = get_signal_strategy("core_turn")()
    assert isinstance(s, CoreTurn) and s.params["cash_symbol"] == "CASH"
    t = s.portfolio.sleeves["trend"]
    assert isinstance(t, DynamicTrendSleeve) and t.params["turn_alphas"] == FWD_TURN_ALPHAS
    assert {k: x for k, x in t.params.items() if k not in ("turn_alphas", "slow", "fast")} == EtfTrendSleeve().params
    with pytest.raises(ValueError):
        CoreTurn(turn_alphas={"SPY": (0.0, 0.0)})


# ------------------------------------------------------------------ formula (GHM WP Prop. 5 eqs. 22–23)
def _pairs(spec: dict[str, list[float]]) -> pd.DataFrame:
    rows = [("X", pd.Timestamp("2000-01-31") + pd.offsets.MonthEnd(i), s, r)
            for s, rs in spec.items() for i, r in enumerate(rs)]
    return pd.DataFrame(rows, columns=["asset", "month_end", "state", "r"])


def test_ghm_alphas_match_hand_computation_and_signs():
    bu = [0.02, 0.01] * 10
    be = [-0.02, -0.01] * 8
    co = [0.01, 0.0] * 7                       # positive after corrections → a_Co < 0.5 (stay with SLOW, long)
    re = [0.03, -0.01] * 6                     # positive after rebounds → a_Re > 0.5 (tilt to FAST, long)
    est = ghm_alphas(_pairs({"Bu": bu, "Be": be, "Co": co, "Re": re}))["X"]
    m2 = float(np.mean(np.square(bu + be)))
    c = 20 / 36 * np.mean(bu) / m2 - 16 / 36 * np.mean(be) / m2
    assert est["C"] == pytest.approx(c)
    assert est["a_co_raw"] == pytest.approx(0.5 * (1 - np.mean(co) / (c * np.mean(np.square(co)))))
    assert est["a_re_raw"] == pytest.approx(0.5 * (1 + np.mean(re) / (c * np.mean(np.square(re)))))
    assert est["a_co"] < 0.5 < est["a_re"] and est["fallback"] is None
    flipped = ghm_alphas(_pairs({"Bu": bu, "Be": be, "Co": [-x for x in co], "Re": [-x for x in re]}))["X"]
    assert flipped["a_co"] > 0.5 > flipped["a_re"]
    assert flipped["a_co_raw"] - 0.5 == pytest.approx(0.5 - est["a_co_raw"])


def test_ghm_alphas_clip_and_fallbacks():
    bu, be = [0.02, 0.01] * 10, [-0.02, -0.01] * 8
    big = ghm_alphas(_pairs({"Bu": bu, "Be": be, "Co": [0.001] * 12, "Re": [-0.001] * 12}))["X"]
    assert (big["a_co"], big["a_re"]) == (0.0, 0.0) and big["a_co_raw"] < 0 and big["a_re_raw"] < 0
    few = ghm_alphas(_pairs({"Bu": bu, "Be": be, "Co": [0.01] * 11, "Re": [0.01] * 12}))["X"]
    assert (few["a_co"], few["a_re"]) == (0.5, 0.5) and few["fallback"]
    c_neg = ghm_alphas(_pairs({"Bu": [-0.01] * 12, "Be": [0.01] * 12, "Co": [0.01] * 12, "Re": [0.01] * 12}))["X"]
    assert (c_neg["a_co"], c_neg["a_re"]) == (0.5, 0.5) and c_neg["fallback"] == "C <= 0"


# ------------------------------------------------------------------ states and positions
def test_turn_states_quadrants_and_ties():
    idx = pd.bdate_range("2020-01-01", periods=4)
    cash = pd.Series(1.0, index=idx)
    # slow = 2 sessions, fast = 1 session: rows 2..3 defined
    close = pd.DataFrame({"bull": [1, 1, 1, 1], "corr": [1, 3, 2, 3], "bear": [3, 3, 2, 1], "reb": [3, 1, 2, 1]},
                         index=idx, dtype=float)
    st = turn_states(close, cash, slow=2, fast=1)
    assert st.iloc[:2].isna().all().all()
    assert st.loc[idx[2]].to_dict() == {"bull": BU, "corr": CO, "bear": BE, "reb": RE}   # flat (0, 0) is Bull


def test_turn_positions_long_only_map():
    st = pd.DataFrame({"A": [BU, CO, BE, RE, np.nan]})
    pos = turn_positions(st, {"A": (0.2, 0.9)})["A"].tolist()
    assert pos[:4] == pytest.approx([1.0, 0.6, 0.0, 0.8]) and np.isnan(pos[4])
    assert turn_positions(st, {"A": (0.8, 0.1)})["A"].tolist()[:4] == pytest.approx([1.0, 0.0, 0.0, 0.0])
    with pytest.raises(KeyError):
        turn_positions(st, {})
    with pytest.raises(ValueError):
        turn_positions(st, {"A": (1.2, 0.5)})


def test_extreme_alphas_reduce_to_pure_slow_and_pure_fast_sleeves():
    p = _p()
    slow = DynamicTrendSleeve(turn_alphas=_const(0.0, 0.0)).weights(p)        # a = 0 → follow SLOW (12-month)
    pd.testing.assert_frame_equal(slow, EtfTrendSleeve(horizons=(252,)).weights(p))
    fast = DynamicTrendSleeve(turn_alphas=_const(1.0, 1.0)).weights(p)        # a = 1 → follow FAST (2-month)
    # FAST alone is defined from session 42 but the sleeve needs the 252-session state: compare from there.
    ref = EtfTrendSleeve(horizons=(42, 252)).weights(p)                       # eligibility window = 252 sessions
    on_fast = EtfTrendSleeve(horizons=(42,)).weights(p)
    rows = ref.index[ref.abs().sum(axis=1) > 0]
    pd.testing.assert_frame_equal(fast.loc[rows], on_fast.loc[rows])


def test_sleeve_and_core_are_long_only_unlevered_and_causal():
    p = _p()
    for s in (DynamicTrendSleeve(), CoreTurn()):
        w = s.weights(p)
        a = w.to_numpy(dtype=float)
        assert np.isfinite(a).all() and (a >= -1e-12).all() and (a.sum(axis=1) <= 1 + 1e-9).all()
        check_no_lookahead(s, p, n_dates=4)


def test_core_turn_differs_from_core_only_through_the_trend_sleeve():
    p = _p()
    ref, s = CorePortfolio(), CoreTurn()
    s.weights(p)
    ref.weights(p)
    for k in ("b1", "carver"):
        pd.testing.assert_frame_equal(s.portfolio.sleeves[k].weights(p), ref.portfolio.sleeves[k].weights(p))
    assert pd.DatetimeIndex(s.portfolio.sleeves["trend"].weights(p).index).equals(p.index)
    # identical frozen alphas giving the slow rule = R4-1 with a 12-month-only sleeve, not R4-1 itself
    assert not s.portfolio.sleeves["trend"].weights(p).equals(ref.portfolio.sleeves["trend"].weights(p))


# ------------------------------------------------------------------ estimation inputs
def test_turn_pairs_use_only_months_ending_by_end():
    p = panels(n=900, seed=4)
    assets = ["SPY", "TLT"]
    dec = month_end_decisions(p)
    end = dec[-3]
    pairs = turn_pairs(p.close[assets], p.close["CASH"], dec, end, slow=63, fast=21)
    assert pairs["month_end"].max() == dec[-4]                 # its return runs to `end`, never past it
    st = turn_states(p.close[assets], p.close["CASH"], 63, 21)
    row = pairs.iloc[0]
    m = pd.Timestamp(row["month_end"])
    nxt = dec[dec.get_loc(m) + 1]
    a = row["asset"]
    exp = (p.close[a][nxt] / p.close[a][m] - 1) - (p.close["CASH"][nxt] / p.close["CASH"][m] - 1)
    assert row["r"] == pytest.approx(exp)
    assert row["state"] == {BU: "Bu", CO: "Co", BE: "Be", RE: "Re"}[st.loc[m, a]]


# ------------------------------------------------------------------ the virtual ledger
def test_update_ledger_runs_fwd_turn_offline_from_day0_only():
    spec = load_slots().virtual.strategies["fwd_turn_core"]
    days = weekday_sessions(date(2021, 6, 1), date(2027, 1, 29), holidays={date(2027, 1, 1)})
    rng = np.random.default_rng(12)
    idx = pd.DatetimeIndex([d for d in days if d <= date(2027, 1, 8)])
    bars = {}
    for k, s in enumerate(sorted(set(spec.symbols) | {"SPY"})):
        mu, sd = (0.00015, 0.0) if s == "BIL" else (0.0002 * (k % 3), 0.01 * (1 + k % 4))
        c = 100 * np.exp(np.cumsum(rng.normal(mu, sd, len(idx))))
        bars[s] = pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1e6}, index=idx)
    vcfg = VirtualConfig(start=date(2026, 10, 30), strategies={spec.name: spec}, slippage_bps=5.0)
    led = new_ledger(spec, vcfg, spec.start)
    led, _ = update_ledger(spec, led, FakeData(bars), pd.DatetimeIndex(days), date(2027, 1, 8))
    assert led["waiting"] is None and led["start"] == "2026-12-31"
    decs = led["decisions"]
    assert decs[0]["decision_date"] == "2026-12-31" and decs[0]["fill_date"] == "2027-01-04"
    assert decs[0]["reason"] == "bootstrap"
    for d in decs:
        w = d["weights"]
        assert all(np.isfinite(x) and x >= -1e-12 for x in w.values()) and sum(w.values()) <= 1 + 1e-9
        assert set(w) <= set(spec.symbols)
