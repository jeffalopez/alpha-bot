"""GO_LIVE G5 at the live amounts uses the LIVE engine's configuration, not a copy of it (lesson L9; second live audit
follow-up 2026-12-28: G5's $500/$750/$1,000 rows predated the live settings).

- `scripts/scaling_playbook.live_g5_configs` equals what `LiveModeEngine` itself uses at that ``active_cap``: the
  morning planner (`_rebalance_config`), the post-open pass and the top-up (`_postopen_config`), the slot's
  order policy;
- `backtest/small_account.simulate_small_account` with ``live`` runs the engine's trade day: whole shares at the open,
  fractions only after it, cash held near the target buffer (not the morning's collar-covering one);
- the committed rows GO_LIVE G5 / GO_LIVE_PLAN row T4g read carry that same configuration.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.small_account import SmallAccountConfig, simulate_small_account
from alpha_bot.backtest.vector import Panels
from alpha_bot.execution.live import SignalAdapter
from alpha_bot.execution.live_mode import LiveModeEngine, collar_cash_buffer
from alpha_bot.execution.orders_policy import OrderPolicy
from alpha_bot.execution.slots import load_slots

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("scaling_playbook_g5", ROOT / "scripts" / "scaling_playbook.py")
SP = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(SP)


def _engine(cap: float, pol: OrderPolicy) -> LiveModeEngine:
    eng = LiveModeEngine.__new__(LiveModeEngine)
    eng.auth = SimpleNamespace(file=SimpleNamespace(active_cap=cap))
    eng.cfg = SimpleNamespace(rebalance=None, order_policy=pol)
    return eng


@pytest.mark.parametrize("cap", SP.G5_CAPITALS)
def test_g5_config_equals_the_live_engines(cap):
    pol = SP.slot_policy("core_portfolio", ROOT)
    assert pol == load_slots(ROOT / "config" / "paper_slots.yml").slot("slot8").policy()
    assert pol.mode == "collar"
    eng = _engine(cap, pol)
    morning = LiveModeEngine._rebalance_config(eng, SimpleNamespace(default_band=SignalAdapter.default_band))
    cfg = SP.live_g5_configs(cap, pol, {}, {})["fractional"]
    assert cfg.live is not None and cfg.rebalance == cfg.live.morning == morning
    assert cfg.live.postopen == LiveModeEngine._postopen_config(eng, morning, 1)
    assert cfg.live.topup == LiveModeEngine._postopen_config(eng, morning, 2)
    assert cfg.policy == cfg.live.policy == pol
    assert morning.cash_buffer == pytest.approx(collar_cash_buffer(pol.collar_pct)) and morning.target_cash_buffer
    assert morning.min_notional == pytest.approx(0.005 * cap)
    whole = SP.live_g5_configs(cap, pol, {}, {})["whole"]
    assert whole.live.morning.order_style == "opg_whole"
    assert whole.live.morning == SP.live_steps("whole", cap, pol).morning


@pytest.mark.parametrize("cap", SP.G5_CAPITALS)
def test_committed_g5_rows_carry_the_live_config(cap):
    """The rows ops/golive.g5 reads at the live amounts were produced with the live engine's settings."""
    rows = json.loads((ROOT / "reports" / "live_readiness" / "scaling_results.json").read_text())["small_account"]
    pol = SP.slot_policy("core_portfolio", ROOT)
    for v in ("fractional", "whole"):
        r = [x for x in rows if x["strategy"] == "core_portfolio" and x["variant"] == v and x["capital"] == cap]
        assert len(r) == 1, (v, cap)
        lc, m = r[0]["live_config"], SP.live_steps(v, cap, pol).morning
        assert lc["cash_buffer"] == pytest.approx(m.cash_buffer) and lc["target_cash_buffer"] == m.target_cash_buffer
        assert lc["min_notional"] == pytest.approx(m.min_notional) and lc["order_style"] == m.order_style
        assert lc["policy"] == [pol.mode, pol.collar_pct, pol.max_retries]


def _panels(n: int = 160) -> Panels:
    idx = pd.bdate_range("2019-01-02", periods=n)
    rng = np.random.default_rng(3)
    cols = {}
    for s, p0, vol in (("SPY", 250.0, 0.01), ("IEF", 105.0, 0.003), ("BIL", 91.5, 0.0002)):
        c = pd.Series(p0 * np.cumprod(1 + 0.0002 + vol * rng.standard_normal(n)), index=idx)
        cols[s] = c
    close = pd.DataFrame(cols)
    opn = close.shift(1).fillna(close.iloc[0]) * 1.0003
    return Panels(open=opn, high=np.maximum(opn, close) * 1.002, low=np.minimum(opn, close) * 0.998, close=close,
                  volume=close * 0 + 1e6)


def test_live_small_account_runs_the_engines_trade_day():
    p = _panels()
    w = pd.DataFrame({"SPY": 0.6, "IEF": 0.3, "BIL": 0.1}, index=p.index)
    reb = p.index[::21]
    pol = OrderPolicy("collar", 0.02, 3)
    live = SP.live_g5_configs(500.0, pol, {}, {})["fractional"]
    r = simulate_small_account(w, p, capital=500.0, rebalance=reb, cfg=live)
    o = r.orders
    opening = o[(o["phase"] == "open") & (o["filled"] > 0)]
    assert len(opening) and (opening["filled"] == opening["filled"].round()).all()      # whole shares pre-open
    post = o[(o["phase"] == "postopen") & (o["filled"] > 0)]
    assert len(post) and (post["filled"] != post["filled"].round()).any()               # fractions after the open
    cw = (r.cash / r.equity).iloc[5:]
    assert cw.mean() < 0.016                                                             # ~1% target, not ~2.46%
    # the same account without the live trade day (the paper engine's settings) sizes differently
    paper = simulate_small_account(w, p, capital=500.0, rebalance=reb, cfg=SmallAccountConfig(policy=pol))
    assert not np.allclose(paper.equity.values, r.equity.values)
    # and the morning's buffer alone (no top-up) would hold ~2.5%
    from dataclasses import replace
    no_topup = replace(live, live=replace(live.live, topup=live.live.morning))
    r2 = simulate_small_account(w, p, capital=500.0, rebalance=reb, cfg=no_topup)
    cw2 = (r2.cash / r2.equity).iloc[5:]
    assert cw2.mean() > cw.mean() + 0.004 and cw2.iloc[:15].min() > 0.024
