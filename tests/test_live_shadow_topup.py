"""The shadow simulator models the LIVE account's cash policy (second live audit follow-up, 2026-12-28).

The live engine sizes the morning with the collar-covering cash buffer (~2.46%), sends whole shares pre-open, buys
the fractional rest in the post-open pass and then tops up the leftover cash to the target 1% buffer
(`LiveModeEngine.INVEST_LEFTOVER`). Before this change `shadow.simulate_equity` replayed the live decisions with the
morning buffer only, so it held ~1.5% more cash than the live account and GO_LIVE Part G's live-vs-sim comparison
showed a gap that grew with the market. These drills run the REAL live engine (`run_live` on `FakeLiveBroker`) for
a run of sessions with a month-end rebalance in a steadily falling market (equity stays under the sizing cap, so
no cash is idle above it) and read the comparison the engine itself reports each morning (``performance.tracking``):
no systematic gap with the top-up modeled, a clear one without it, and a real slippage leak still shows.
"""
from __future__ import annotations

from datetime import date, time

import numpy as np
import pandas as pd
import pytest
from test_live_path import LiveDesk, _run_at, approval
from test_live_path import _table_lock_not_under_test as _table_lock_not_under_test  # noqa: F401 (autouse)
from vehicle_scenario import SESSIONS, _VehicleMix, world

from alpha_bot.execution import live as live_engine
from alpha_bot.execution.live_mode import live_rebalance_config
from alpha_bot.execution.orders_policy import OrderPolicy
from alpha_bot.execution.rebalance import RebalanceConfig
from alpha_bot.execution.shadow import live_steps_of, live_trade_day, simulate_equity

START = date(2026, 10, 27)
DAYS = [d for d in SESSIONS if START <= d <= date(2026, 11, 12)]      # 13 sessions, a month-end rebalance (10-30)
TREND = -0.015                                                         # -1.5% a session: the gap grows with it


def fully_invested(self, data, fundamentals=None) -> pd.DataFrame:
    """The scenario strategy without its own 2% cash (SPY 0.70 / BIL 0.30 in even months, 0.50 / 0.50 in odd ones):
    the cash the account holds is then the engine's buffer alone, the quantity under test."""
    w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
    even = data.index.month % 2 == 0
    w.loc[even, "SPY"], w.loc[even, "BIL"] = 0.70, 0.30
    w.loc[~even, "SPY"], w.loc[~even, "BIL"] = 0.50, 0.50
    return w


@pytest.fixture(autouse=True)
def _fully_invested(monkeypatch):
    monkeypatch.setattr(_VehicleMix, "weights", fully_invested)


def trending_world() -> dict[str, pd.DataFrame]:
    """`vehicle_scenario.world()` with the equity legs' closes moving TREND a session from START (bills unchanged);
    each open stays 5 bps above the prior close as in the scenario (the rise happens during the session, so every
    collared leg still fills at the open)."""
    bars = world()
    for s in ("SPY", "IVV", "VOO"):
        k = (bars[s].index >= pd.Timestamp(START)).astype(float)
        c = bars[s]["close"] * np.cumprod(1 + TREND * k)
        o = c.shift(1).fillna(c.iloc[0]) * 1.0005
        bars[s] = pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.002, "low": np.minimum(o, c) * 0.998,
                                "close": c, "volume": 1e6})
    return bars


def _leaky(desk: LiveDesk, d: date, col: str, leak: float) -> dict[str, float]:
    """Prices `leak` worse than the bar for whatever the open orders of each symbol do (buy higher, sell lower)."""
    px = desk.px(d, col)
    side = {o["symbol"]: o["side"] for o in desk.broker.orders.values() if o["status"] in ("new", "accepted")}
    return {s: p * (1 + leak if side.get(s, "buy") == "buy" else 1 - leak) for s, p in px.items()}


def live_month(tmp_path, monkeypatch, cash: float, leak: float = 0.0, sim_live: bool = True) -> dict:
    """Every session: the morning run, the auction (whole shares), the post-open pass and its top-up (marketable
    ``day`` limits fill on submit), the close. Returns the report of the morning after the last session, with
    ``_gaps``: each morning's live − sim return of the previous session, and ``_trade_days``: which were fill days."""
    if not sim_live:                                   # the simulator as it was: no live trade day
        orig = live_engine.simulate_equity
        monkeypatch.setattr(live_engine, "simulate_equity", lambda *a, live=False, **k: orig(*a, **k))
    desk = LiveDesk(tmp_path, bars=trending_world(), cash=cash, doc={"capital_cap": cash, "active_cap": cash},
                    line=approval(amount=f"{cash:,.0f}"), fill_day_on_submit=True)
    gaps, traded = [], []
    for d in DAYS:
        rep = desk.run(d)
        assert rep["status"] == "ok", rep.get("error") or rep.get("checks")
        gaps.append((rep["performance"].get("tracking") or {}).get("last_day_gap"))
        traded.append(bool(rep.get("orders")))
        desk.broker.fill_at_open(_leaky(desk, d, "open", leak), highs=desk.px(d, "high"), lows=desk.px(d, "low"))
        desk.broker.prices = {s: p * (1 + leak) for s, p in desk.px(d, "open").items()}  # post-open: buys
        out = _run_at(desk, d, time(9, 50))
        assert out["status"] in ("ok", "noop"), out.get("error") or out.get("reason")
        desk.broker.set_close(desk.px(d, "close"))
    nxt = next(x for x in SESSIONS if x > DAYS[-1])
    rep = desk.run(nxt)
    assert rep["status"] == "ok", rep.get("error") or rep.get("checks")
    rep["_cash_weight"] = desk.broker.cash / desk.broker.get_account().equity
    rep["_gaps"] = gaps[1:] + [rep["performance"]["tracking"]["last_day_gap"]]     # the gap OF each session
    rep["_trade_days"] = traded
    assert sum(traded) >= 2                                   # the bootstrap and the month-end rebalance
    return rep


def _drift(rep: dict) -> list[float]:
    """Live − sim on the sessions nothing traded: pure holdings (cash policy) differences."""
    return [g for g, t in zip(rep["_gaps"], rep["_trade_days"], strict=True) if not t and g is not None]


@pytest.mark.parametrize("cash", [500.0, 1000.0])
def test_simulated_live_month_with_the_top_up_shows_no_systematic_gap(tmp_path, monkeypatch, cash):
    rep = live_month(tmp_path, monkeypatch, cash)
    tr = rep["performance"]["tracking"]
    assert tr["days"] >= len(DAYS) - 1
    assert 0.005 < rep["_cash_weight"] < 0.02                   # live really ends ~1% cash (the top-up ran)
    drift = _drift(rep)
    assert len(drift) >= 8 and max(abs(g) for g in drift) < 2e-5, drift     # the same holdings every session
    # what is left is the model's 5 bps against us on the fill days' turnover (the fake fills at the open)
    assert 0 <= tr["cumulative_gap"] < 0.0010, tr


@pytest.mark.parametrize("cash", [500.0, 1000.0])
def test_without_the_top_up_in_the_simulator_the_gap_grows_with_the_market(tmp_path, monkeypatch, cash):
    """The pre-fix simulator held the morning's ~2.46% buffer: the live account (1%) holds ~1.5% more of the falling
    equity legs and trails it every session: a spurious gap the Part G bar (0.50%) would in time read as a problem."""
    new = live_month(tmp_path / "new", monkeypatch, cash)
    old = live_month(tmp_path / "old", monkeypatch, cash, sim_live=False)
    drift = _drift(old)
    assert sum(drift) / len(drift) < -3e-5 and sum(g < 0 for g in drift) >= 0.75 * len(drift), drift
    a, b = old["performance"]["tracking"]["cumulative_gap"], new["performance"]["tracking"]["cumulative_gap"]
    assert a < -0.0005 and a < b - 0.0010, (a, b)


@pytest.mark.parametrize("cash", [500.0, 1000.0])
def test_a_real_slippage_leak_still_shows(tmp_path, monkeypatch, cash):
    """Every live fill 40 bps worse than its bar (the model assumes 5): the comparison must still flag it."""
    rep = live_month(tmp_path, monkeypatch, cash, leak=0.004)
    tr = rep["performance"]["tracking"]
    assert tr["cumulative_gap"] < -0.0025, tr
    assert max(abs(g) for g in _drift(rep)) < 2e-5                 # no drift: the gap is the fills' own


# ---------------------------------------------------------------------------------------------- unit level
def test_live_trade_day_ends_at_the_target_buffer_and_paper_replay_is_unchanged():
    """`live_trade_day` with the live settings: whole shares at the open, fractions and the top-up after it; cash ends
    at the target buffer, not the morning's. `simulate_equity(live=False)` (paper) ignores `target_cash_buffer`."""
    pol = OrderPolicy("collar", 0.02, 3)
    rc = live_rebalance_config(RebalanceConfig(band=0.002), 1000.0, pol)
    steps = live_steps_of(rc, pol)
    assert steps.topup.cash_buffer == 0.01 and rc.cash_buffer > 0.024
    book = {"cash": 1000.0}
    pos: dict[str, float] = {}
    seen = []

    def fill(o, spec, phase):
        seen.append((phase, o.leg, o.qty))
        pos[o.symbol] = pos.get(o.symbol, 0.0) + o.signed_qty
        book["cash"] -= o.signed_qty * o.est_price
        return True

    live_trade_day({"SPY": 0.6, "BIL": 0.39}, pos, {"SPY": 512.3, "BIL": 91.7}, lambda: book["cash"], steps=steps,
                   fractionable={"SPY": True, "BIL": True}, fill=fill)
    assert all(q == int(q) for ph, _leg, q in seen if ph == "open")
    assert any(q != int(q) for ph, _leg, q in seen if ph == "postopen")
    assert 0.009 <= book["cash"] / 1000.0 <= 0.0125, book          # 1% buffer (+ the strategy's own 1%)... ≤ 1.25%

    sess = pd.DatetimeIndex([pd.Timestamp(d) for d in DAYS[:3]])
    bars = {s: trending_world()[s].loc[sess] for s in ("SPY", "BIL")}
    start = {"session": str(DAYS[0]), "cash": 1000.0, "positions_value": {}}
    decs = [{"fill_date": str(DAYS[1]), "weights": {"SPY": 0.6, "BIL": 0.39}, "trade": True,
             "order_policy": {"mode": "collar", "collar_pct": 0.02, "max_retries": 3}}]
    a = simulate_equity(start, decs, bars, sess, rc, 5.0, policy=pol)
    b = simulate_equity(start, decs, bars, sess, RebalanceConfig(min_notional=rc.min_notional, band=rc.band,
                                                                 cash_buffer=rc.cash_buffer), 5.0, policy=pol)
    pd.testing.assert_series_equal(a, b)                         # paper: the target buffer plays no part
    c = simulate_equity(start, decs, bars, sess, rc, 5.0, policy=pol, live=True)
    assert c.iloc[-1] != a.iloc[-1]
