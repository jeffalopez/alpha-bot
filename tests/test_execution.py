"""Offline tests for the paper execution engine: rebalance math, safeguards, the daily run, failure drills."""
from __future__ import annotations

import json
import math
from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

from alpha_bot.config import load_settings
from alpha_bot.core.types import Side
from alpha_bot.execution.alpaca_broker import AlpacaBroker, LiveBrokerRefused
from alpha_bot.execution.base import AssetInfo, BrokerError
from alpha_bot.execution.fake import FakeBroker, FakeData, weekday_sessions
from alpha_bot.execution.live import LiveConfig, LiveEngine, kill_switch
from alpha_bot.execution.rebalance import RebalanceConfig, plan_rebalance
from alpha_bot.execution.safeguards import (
    SafeguardConfig,
    check_data,
    check_frozen_weight,
    check_orders,
    client_order_id,
    reconcile_positions,
    turnover_limit,
    validate_weights,
)
from alpha_bot.execution.shadow import fill_slippage, simulate_equity, tracking
from alpha_bot.execution.state import load_state, state_path
from alpha_bot.strategies.signal import SignalStrategy, register_signal

NY = ZoneInfo("America/New_York")


# ====================================================================== rebalance math
def test_fractional_asset_splits_whole_opg_and_fractional_day_leg():
    p = plan_rebalance({"SPY": 1.0}, {}, {"SPY": 510.0}, 100_000, 100_000, fractionable={"SPY": True})
    legs = {(o.time_in_force, o.leg): o.qty for o in p.orders}
    assert legs[("opg", "w")] == 194
    assert legs[("day", "f")] == pytest.approx(99_000 / 510 - 194, abs=1e-6)
    assert p.buy_notional == pytest.approx(99_000, abs=1)          # 1% cash buffer kept


def test_non_fractionable_rounds_down_to_whole_shares():
    p = plan_rebalance({"AAA": 0.10}, {}, {"AAA": 333.0}, 100_000, 100_000, fractionable={"AAA": False})
    assert len(p.orders) == 1 and p.orders[0].qty == 30 and p.orders[0].time_in_force == "opg"
    assert p.orders[0].notional <= 0.10 * 100_000


def test_opg_whole_style_drops_fractions():
    p = plan_rebalance({"SPY": 1.0}, {}, {"SPY": 510.0}, 100_000, 100_000, fractionable={"SPY": True},
                       cfg=RebalanceConfig(order_style="opg_whole"))
    assert [(o.qty, o.time_in_force) for o in p.orders] == [(194, "opg")]


def test_min_notional_and_band_skip_but_full_exit_always_trades():
    cfg = RebalanceConfig(min_notional=25, band=0.01)
    pos = {"A": 10.0, "B": 100.0, "C": 0.5}
    px = {"A": 100.0, "B": 100.0, "C": 10.0, "D": 100.0}
    # A at 1% wants 1.5% (Δ0.5% < band); B 10% → 10.2% (in band); C fully exited ($5); D new $20 buy < min
    p = plan_rebalance({"A": 0.015, "B": 0.102, "D": 0.0002}, pos, px, 100_000, 50_000,
                       fractionable=dict.fromkeys(px, True), cfg=cfg)
    traded = {o.symbol for o in p.orders}
    assert traded == {"C"}
    reasons = {s.symbol: s.reason for s in p.skipped}
    assert "band" in reasons["A"] and "band" in reasons["B"]
    assert "drift band" in reasons["D"] or "min notional" in reasons["D"]
    assert sum(o.qty for o in p.orders if o.symbol == "C") == pytest.approx(0.5)


def test_min_notional_skips_small_trade_outside_band():
    p = plan_rebalance({"A": 0.0005}, {}, {"A": 10.0}, 10_000, 10_000, fractionable={"A": True},
                       cfg=RebalanceConfig(band=0.0001, min_notional=25))
    assert not p.orders and "min notional" in p.skipped[0].reason


def test_never_short_never_lever_sells_first():
    with pytest.raises(ValueError):
        plan_rebalance({"A": -0.1}, {}, {"A": 10.0}, 1000, 1000)
    # Holding A (50%), want B 99%: sells A first; buys capped at cash + sells
    p = plan_rebalance({"B": 1.0}, {"A": 50.0}, {"A": 10.0, "B": 10.0}, 1000, 500, fractionable={"A": True, "B": True})
    assert [o.side for o in p.orders][0] is Side.SELL
    assert p.buy_notional <= 500 + p.sell_notional + 1e-9
    # Too little cash (e.g. broker cash lower than equity suggests) → buys scaled down
    p2 = plan_rebalance({"B": 0.9}, {}, {"B": 10.0}, 1000, 300, fractionable={"B": True})
    assert p2.buy_notional <= 300 + 1e-9 and p2.buy_scale < 1
    for o in p.orders:
        if o.side is Side.SELL:
            assert o.qty <= 50.0


def test_cash_buffer_scales_full_gross():
    p = plan_rebalance({"A": 0.5, "B": 0.5}, {}, {"A": 1.0, "B": 1.0}, 10_000, 10_000,
                       fractionable={"A": True, "B": True}, cfg=RebalanceConfig(cash_buffer=0.02))
    assert sum(p.effective_targets.values()) == pytest.approx(0.98)


def test_frozen_symbol_is_never_traded():
    p = plan_rebalance({"A": 0.5}, {"B": 10.0}, {"A": 10.0, "B": 10.0}, 1000, 900, frozen={"B"},
                       fractionable={"A": True, "B": True})
    assert {o.symbol for o in p.orders} == {"A"}


# ====================================================================== safeguards
def _bars(closes: dict[str, list[float]], end: date):
    days = weekday_sessions(date(2025, 1, 1), end)
    out = {}
    for s, c in closes.items():
        idx = pd.DatetimeIndex(days[-len(c):])
        cl = pd.Series(c, index=idx, dtype=float)
        out[s] = pd.DataFrame({"open": cl.shift(1).fillna(cl.iloc[0]), "high": cl, "low": cl, "close": cl,
                               "volume": 1e6})
    return out


def test_data_checks_stale_missing_implausible():
    t = date(2026, 10, 30)
    bars = _bars({"SPY": [100.0] * 10, "OK": [10.0] * 10, "JUMP": [10.0] * 9 + [16.0], "SPLIT": [10.0] * 9 + [5.0]},
                 t)
    bars["OLD"] = _bars({"OLD": [10.0] * 10}, date(2026, 10, 29))["OLD"]
    checks = check_data(bars, ["OK", "JUMP", "SPLIT", "OLD", "GONE"], t,
                        corporate_actions=lambda syms, s, e: {"SPLIT"} & set(syms))
    frozen = {c.symbol for c in checks if c.action == "freeze"}
    assert frozen == {"JUMP", "OLD", "GONE"}
    assert not any(c.action == "abort" for c in checks)
    # benchmark stale → abort
    bars["SPY"] = bars["OLD"]
    assert any(c.action == "abort" for c in check_data(bars, ["OK"], t))


def test_frozen_weight_limit_aborts():
    assert check_frozen_weight({"A": 0.15, "B": 0.10}, {"A", "B"}).action == "abort"
    assert check_frozen_weight({"A": 0.15, "B": 0.10}, {"A"}).ok


def test_validate_weights_catches_bugs():
    bad = validate_weights({"A": float("nan"), "B": -0.05, "C": 0.2, "D": 0.05}, etfs=set())
    names = {c.name for c in bad}
    assert {"weight_finite", "no_shorts", "position_cap"} <= names and all(c.action == "abort" for c in bad)
    assert validate_weights({"SPY": 1.0}, etfs={"SPY"})[0].ok
    assert any(c.name == "gross_exposure" for c in validate_weights({"SPY": 0.7, "QQQ": 0.7}, etfs={"SPY", "QQQ"}))


def test_turnover_limit_and_order_sanity():
    hist = pd.Series([0.1, 0.2, 0.15])
    assert turnover_limit(hist) == pytest.approx(0.30)
    assert turnover_limit(pd.Series(dtype=float)) == 0.25
    assert turnover_limit(pd.Series(dtype=float), bootstrap_gross=1.0) == pytest.approx(1.05)
    assert turnover_limit(hist, SafeguardConfig(max_turnover=0.05)) == 0.05
    p = plan_rebalance({"A": 0.10, "B": 0.10}, {}, {"A": 10.0, "B": 10.0}, 10_000, 10_000,
                       fractionable={"A": True, "B": True})
    cs = check_orders(p, {}, 10_000, set(), turnover_cap=0.1)
    assert any(c.name == "turnover" and c.action == "abort" for c in cs)
    assert not any(not c.ok for c in check_orders(p, {}, 10_000, set(), turnover_cap=0.5))
    many = check_orders(p, {}, 10_000, set(), 0.5, SafeguardConfig(max_orders=1))
    assert any(c.name == "order_count" for c in many)
    lev = check_orders(p, {}, 100.0, set(), 0.5)
    assert any(c.name == "leverage" for c in lev)


def test_reconcile_positions_mismatch_and_split():
    cs, bad = reconcile_positions({"A": 10, "B": 5}, {"A": 10, "B": 4})
    assert bad == {"B": (5, 4)} and any(c.action == "halt" for c in cs)
    cs, bad = reconcile_positions({"A": 10}, {"A": 40})        # 4:1 split
    assert not bad and cs[0].name == "reconcile_split"
    _, bad = reconcile_positions({"A": 10}, {"A": 10.0000001})
    assert not bad


def test_client_order_id_deterministic():
    a = client_order_id(date(2026, 11, 2), "buy_and_hold", "SPY", Side.BUY, "w")
    assert a == client_order_id(date(2026, 11, 2), "buy_and_hold", "SPY", "buy", "w")
    assert a != client_order_id(date(2026, 11, 3), "buy_and_hold", "SPY", Side.BUY, "w")
    assert a != client_order_id(date(2026, 11, 2), "other", "SPY", Side.BUY, "w")
    assert len(a) <= 48 and a.startswith("ab-20261102-")


def test_alpaca_broker_refuses_live():
    s = load_settings({"TRADING_MODE": "live", "LIVE_TRADING_APPROVED": "yes", "ALPACA_API_KEY": "x",
                       "ALPACA_SECRET_KEY": "y"})
    with pytest.raises(LiveBrokerRefused):
        AlpacaBroker(s, client=object())


def test_alpaca_broker_retries_transient_and_resolves_duplicate():
    class E(Exception):
        def __init__(self, code, msg="err"):
            super().__init__(msg)
            self.status_code = code

    class Client:
        def __init__(self):
            self.calls = 0

        def get_clock(self):
            self.calls += 1
            if self.calls < 3:
                raise E(503)
            return {"timestamp": "2026-11-02T09:00:00-05:00", "is_open": False}

        def submit_order(self, req):
            raise E(422, '{"code":40010001,"message":"client_order_id must be unique"}')

        def get_order_by_client_id(self, cid):
            return {"id": "abc", "client_order_id": cid, "symbol": "SPY", "side": "buy", "qty": "1",
                    "filled_qty": "0", "filled_avg_price": None, "status": "accepted", "time_in_force": "opg"}

    b = AlpacaBroker(load_settings({}), client=Client(), sleep=lambda s: None)
    assert not b.get_clock().is_open
    from alpha_bot.core.types import OrderRequest
    assert b.submit_order(OrderRequest("SPY", 1, Side.BUY, "opg", "ab-x")) == "abc"


class _ApiErr(Exception):
    def __init__(self, code, msg="err"):
        super().__init__(msg)
        self.status_code = code


class _SubmitClient:
    """submit_order always fails with `err`; the by-client-id lookup returns `existing` (or 404 / `lookup_err`)."""

    def __init__(self, err, existing: bool, lookup_err=None):
        self.err, self.existing, self.lookup_err = err, existing, lookup_err
        self.submits = 0
        self.lookups = 0

    def submit_order(self, req):
        self.submits += 1
        raise self.err

    def get_order_by_client_id(self, cid):
        self.lookups += 1
        if self.lookup_err is not None:
            raise self.lookup_err
        if not self.existing:
            raise _ApiErr(404, '{"code":40410000,"message":"order not found"}')
        return {"id": "existing-1", "client_order_id": cid, "symbol": "SPY", "side": "buy", "qty": "1",
                "filled_qty": "0", "filled_avg_price": None, "status": "accepted", "time_in_force": "opg"}


def _submit_with(client):
    from alpha_bot.core.types import OrderRequest
    b = AlpacaBroker(load_settings({}), client=client, sleep=lambda s: None)
    return b.submit_order(OrderRequest("SPY", 1, Side.BUY, "opg", "ab-20261102-slot9-x-SPY-bw"))


def test_alpaca_submit_status_less_lookup_failure_after_a_timeout_is_retried():
    """Coverage audit 2026-11 F3: after a transient POST failure, the confirming look-up's network error (a
    `BrokerError` without a status code) is transient too: retry the look-up, never give up at once."""
    class Flaky(_SubmitClient):
        def get_order_by_client_id(self, cid):
            self.lookups += 1
            if self.lookups <= 4:                  # the look-up's own _call retries (3) all fail: BrokerError(None)
                raise ConnectionError("connection reset")
            return super().get_order_by_client_id(cid)

    c = Flaky(_ApiErr(503, "unavailable"), existing=True)
    assert _submit_with(c) == "existing-1"
    assert c.submits == 1                          # the order had landed: resolved, never re-POSTed
    # a look-up that keeps failing still ends in an error (the engine looks the id up again before retrying)
    c = Flaky(_ApiErr(503, "unavailable"), existing=True)
    c.lookups = -100
    with pytest.raises(BrokerError):
        _submit_with(c)
    assert c.submits == 1


@pytest.mark.parametrize("err", [_ApiErr(422, "some new wording nobody verified"), _ApiErr(409, "conflict"),
                                 _ApiErr(400, "bad request")])
def test_alpaca_submit_rejection_resolves_to_existing_order_whatever_the_text(err):
    """Any rejection: look the client id up first; an existing order with our id is ours (audit 2026-11 #4)."""
    c = _SubmitClient(err, existing=True)
    assert _submit_with(c) == "existing-1"
    assert c.submits == 1 and c.lookups == 1                 # never re-POSTed


def test_alpaca_submit_duplicate_text_with_lookup_miss_is_duplicate():
    c = _SubmitClient(_ApiErr(422, '{"code":40010001,"message":"client_order_id must be unique"}'), existing=False)
    from alpha_bot.execution.base import DuplicateClientOrderId
    with pytest.raises(DuplicateClientOrderId):
        _submit_with(c)


@pytest.mark.parametrize("err", [
    _ApiErr(422, '{"message":"symbol must be unique in a multi-leg order"}'),   # "must be unique", other field
    _ApiErr(403, '{"code":40310000,"message":"insufficient buying power"}'),
    _ApiErr(422, '{"message":"qty must be > 0"}'),
])
def test_alpaca_submit_genuine_rejection_is_an_error_not_a_duplicate(err):
    """`"must be unique"` alone (old and/or precedence bug) or any other rejection with no order at the broker
    is a real rejection: BrokerError with its 4xx code, never DuplicateClientOrderId (= "already submitted")."""
    from alpha_bot.execution.base import DuplicateClientOrderId
    c = _SubmitClient(err, existing=False)
    with pytest.raises(BrokerError) as ei:
        _submit_with(c)
    assert not isinstance(ei.value, DuplicateClientOrderId)
    assert ei.value.status_code == err.status_code
    assert c.submits == 1


def test_alpaca_submit_rejection_with_failing_lookup_falls_back_to_the_text():
    from alpha_bot.execution.base import DuplicateClientOrderId
    dup = _ApiErr(422, "client_order_id must be unique")
    with pytest.raises(DuplicateClientOrderId):
        _submit_with(_SubmitClient(dup, existing=True, lookup_err=_ApiErr(503, "unavailable")))
    other = _ApiErr(403, "insufficient buying power")
    with pytest.raises(BrokerError) as ei:
        _submit_with(_SubmitClient(other, existing=True, lookup_err=_ApiErr(503, "unavailable")))
    assert ei.value.status_code == 403


# ====================================================================== shadow
def test_fill_slippage_sign_and_simulator():
    from alpha_bot.execution.base import OrderInfo
    o_buy = OrderInfo("1", "c1", "SPY", "buy", 10, 10, 101.0, "filled", "opg")
    o_sell = OrderInfo("2", "c2", "QQQ", "sell", 5, 5, 99.0, "filled", "opg")
    rows = fill_slippage([o_buy, o_sell], {"SPY": 100.0, "QQQ": 100.0}, "2026-11-02")
    assert [round(r["slippage_bps"]) for r in rows] == [100, 100]       # both worse than the open
    idx = pd.DatetimeIndex(weekday_sessions(date(2026, 10, 26), date(2026, 10, 30)))
    bars = {"SPY": pd.DataFrame({"open": [100, 100, 102, 103, 104.0], "close": [100, 101, 102, 103, 104.0]},
                                index=idx)}
    sim = simulate_equity({"session": "2026-10-26", "cash": 10_000, "positions_value": {}},
                          [{"fill_date": "2026-10-27", "weights": {"SPY": 1.0}, "trade": True}], bars, idx,
                          RebalanceConfig(cash_buffer=0.01, band=0.0), slippage_bps=0)
    # 99 shares at 100 fit the never-borrow budget (99.5% of cash), so nothing is clipped
    assert sim.iloc[0] == 10_000 and sim.iloc[-1] == pytest.approx(100 + 99 * 104)
    tr = tracking(sim * 1.0, sim)
    assert tr["cumulative_gap"] == pytest.approx(0.0)


# ====================================================================== daily run (FakeBroker)
END = date(2026, 11, 13)
SESSIONS = weekday_sessions(date(2025, 6, 2), END)


def _series(seed: int, n: int, start: float, drift: float = 0.0003) -> list[float]:
    rng = np.random.default_rng(seed)
    return list(start * np.cumprod(1 + drift + 0.01 * rng.standard_normal(n)))


@pytest.fixture
def world():
    """SPY + AAA/BBB bars through END. Opens = previous close × 1.001."""
    n = len(SESSIONS)
    idx = pd.DatetimeIndex(SESSIONS)
    bars = {}
    for i, s in enumerate(["SPY", "AAA", "BBB"]):
        c = pd.Series(_series(i, n, [500.0, 50.0, 80.0][i]), index=idx)
        o = c.shift(1).fillna(c.iloc[0]) * 1.001
        bars[s] = pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c,
                                "volume": 1e6})
    return bars


class Sim:
    """Drives FakeBroker + FakeData day by day: run before the open, then fill at the open, then close."""

    def __init__(self, bars, tmp: Path, strategy="buy_and_hold", params=None, **cfg):
        self.bars = bars
        self.tmp = tmp
        self.broker = FakeBroker(cash=100_000.0)
        self.data = FakeData(bars)
        self.strategy, self.params = strategy, params or {}
        self.cfg_kw = cfg

    def cfg(self, execute=True, **kw):
        return LiveConfig(strategy=self.strategy, params=self.params, execute=execute, state_dir=self.tmp / "state",
                          report_dir=self.tmp / "reports", retry_wait_s=0.0, **{**self.cfg_kw, **kw})

    def close_of(self, d: date) -> dict[str, float]:
        return {s: float(df["close"].loc[:pd.Timestamp(d)].iloc[-1]) for s, df in self.bars.items()}

    def open_of(self, d: date) -> dict[str, float]:
        return {s: float(df.at[pd.Timestamp(d), "open"]) for s, df in self.bars.items()}

    def prev_session(self, d: date) -> date:
        return max(x for x in SESSIONS if x < d)

    def run(self, d: date, at: time = time(9, 0), execute=True, **kw) -> dict:
        prev = self.prev_session(d)
        self.broker.now = datetime.combine(d, at, NY)
        if self.broker.last_equity is None:
            self.broker.set_close(self.close_of(prev))
        return LiveEngine(self.cfg(execute=execute, **kw), self.broker, self.data, log=None).run()

    def trade_day(self, d: date, partial=None, reject=None):
        self.broker.fill_at_open(self.open_of(d), partial=partial, reject=reject)
        self.broker.set_close(self.close_of(d))

    def state(self) -> dict:
        return load_state(state_path(self.tmp / "state", self.strategy), self.strategy, self.params)


def test_rolled_back_engine_refuses_newer_schema_state(world, tmp_path):
    """A rollback puts older code in front of state a newer release wrote: never misread it, never trade on it,
    never rewrite it; HALT_SAFE (state_schema_newer) with the reason. The same state at the current schema trades."""
    from alpha_bot.execution.state import STATE_VERSION
    from alpha_bot.monitor.flags import HALT_FILE

    sim = Sim(world, tmp_path)
    assert sim.run(date(2026, 11, 2))["status"] == "ok"
    sim.trade_day(date(2026, 11, 2))
    p = state_path(tmp_path / "state", sim.strategy)
    s = json.loads(p.read_text())
    s["version"] = STATE_VERSION + 1
    p.write_text(json.dumps(s))
    before, n_orders = p.read_text(), len(sim.broker.submitted)
    rep = sim.run(date(2026, 11, 3))
    assert rep["status"] == "error" and "newer than this code" in rep["error"]
    assert len(sim.broker.submitted) == n_orders and p.read_text() == before
    flag = json.loads((tmp_path / "state" / HALT_FILE).read_text())
    assert flag["alerts"] == ["state_schema_newer"] and "schema version" in flag["reason"]
    dry = Sim(world, tmp_path / "dry")
    (tmp_path / "dry" / "state").mkdir(parents=True)
    state_path(tmp_path / "dry" / "state", sim.strategy).write_text(before)
    assert dry.run(date(2026, 11, 3), execute=False)["status"] == "error"          # dry runs refuse too, no flag
    assert not (tmp_path / "dry" / "state" / HALT_FILE).exists()


@pytest.mark.parametrize("bad", ['{"version": 1, "strat', "", "[1, 2]", "<<<<<<< HEAD\n{}\n=======\n{}\n>>>>>>> x\n"])
def test_corrupt_state_fails_closed_and_is_never_overwritten(world, tmp_path, bad):
    """Chaos-drill follow-up (2): a truncated / garbage / conflicted state errors before any order (typed
    StateUnreadable with the restore hint), the bad file stays byte-identical, and the error is recorded."""
    from alpha_bot.execution.state import StateUnreadable

    sim = Sim(world, tmp_path)
    assert sim.run(date(2026, 11, 2))["status"] == "ok"
    sim.trade_day(date(2026, 11, 2))
    p = state_path(tmp_path / "state", sim.strategy)
    p.write_text(bad)
    n_orders = len(sim.broker.submitted)
    rep = sim.run(date(2026, 11, 3))
    assert rep["status"] == "error" and "StateUnreadable" in rep["error"] and "git log -p" in rep["error"]
    assert len(sim.broker.submitted) == n_orders and p.read_text() == bad
    with pytest.raises(StateUnreadable):
        sim.state()


def test_dry_run_places_nothing_and_keeps_real_state(world, tmp_path):
    sim = Sim(world, tmp_path)
    rep = sim.run(date(2026, 11, 2), execute=False)
    assert rep["status"] == "ok" and rep["orders"] and all("dry-run" in o["status"] for o in rep["orders"])
    assert sim.broker.submitted == []
    assert not state_path(tmp_path / "state", "buy_and_hold").exists()
    assert (tmp_path / "reports" / "2026-11-02.dry-run.md").exists()


def test_execute_bootstrap_then_idempotent_rerun(world, tmp_path):
    sim = Sim(world, tmp_path)
    rep = sim.run(date(2026, 11, 2))
    assert rep["status"] == "ok", rep.get("error") or rep["checks"]
    assert rep["trade_reason"] == "bootstrap"
    n = len(sim.broker.submitted)
    assert n >= 1 and all(o.symbol == "SPY" and o.side is Side.BUY for o in sim.broker.submitted)
    assert {o.time_in_force for o in sim.broker.submitted} <= {"opg", "day"}
    md = (tmp_path / "reports" / "2026-11-02.md").read_text()
    assert "Safeguards" in md and "Shadow test" in md
    # same morning, again: no-op
    rep2 = sim.run(date(2026, 11, 2), at=time(9, 10))
    assert rep2["status"] == "noop" and len(sim.broker.submitted) == n
    # simulate a crash before completion was recorded: rerun finds the orders at the broker
    st = sim.state()
    st["last_completed"] = None
    path = state_path(tmp_path / "state", "buy_and_hold")
    path.write_text(json.dumps(st))
    rep3 = sim.run(date(2026, 11, 2), at=time(9, 12))
    assert rep3["status"] == "ok" and len(sim.broker.submitted) == n
    assert all(o["status"].startswith("already submitted") for o in rep3["orders"])


def test_full_cycle_reconciles_and_reports_shadow(world, tmp_path):
    sim = Sim(world, tmp_path)
    sim.run(date(2026, 11, 2))
    sim.broker.fill_at_open({"SPY": sim.open_of(date(2026, 11, 2))["SPY"] * 1.0005})   # 5 bps worse than open
    sim.broker.set_close(sim.close_of(date(2026, 11, 2)))
    rep = sim.run(date(2026, 11, 3))
    assert rep["status"] == "ok", rep["checks"]
    assert any(c["name"] == "reconciliation" and c["ok"] for c in rep["checks"])
    fills = rep["performance"]["shadow_fills_last"]
    assert fills and fills[0]["slippage_bps"] == pytest.approx(5.0, abs=0.01)
    assert rep["performance"]["tracking"]["days"] >= 1
    assert "spy_return" in rep["performance"]


def test_reconciliation_mismatch_halts_then_rebaselines(world, tmp_path):
    sim = Sim(world, tmp_path)
    sim.run(date(2026, 11, 2))
    sim.trade_day(date(2026, 11, 2))
    sim.broker.qty["SPY"] -= 3          # someone/something changed the position
    n = len(sim.broker.submitted)
    for i, d in enumerate([date(2026, 11, 3), date(2026, 11, 4)]):
        rep = sim.run(d)
        assert rep["status"] == "halted" and len(sim.broker.submitted) == n
        assert any("mismatch" in a for a in rep["alerts"])
        assert sim.state()["mismatch"]["count"] == i + 1
        assert sim.state()["last_completed"] != str(d)
    rep = sim.run(date(2026, 11, 5))      # third identical mismatch → broker becomes truth, trading resumes
    assert rep["status"] == "ok" and any("re-baselin" in a for a in rep["alerts"])
    assert sim.state()["mismatch"] is None


def test_unknown_order_halts(world, tmp_path):
    from alpha_bot.core.types import OrderRequest
    sim = Sim(world, tmp_path)
    sim.run(date(2026, 11, 2))
    sim.trade_day(date(2026, 11, 2))
    sim.broker.now = datetime(2026, 11, 2, 12, 0, tzinfo=NY)
    sim.broker.submit_order(OrderRequest("AAA", 1, Side.BUY, "day", "manual-1"))
    rep = sim.run(date(2026, 11, 3))
    assert rep["status"] == "halted" and any(c["name"] == "unknown_order" for c in rep["checks"])


@pytest.mark.parametrize("d,at,why", [
    (date(2026, 10, 31), time(9, 0), "not a trading day"),
    (date(2026, 11, 2), time(9, 27), "outside"),
    (date(2026, 11, 2), time(9, 45), "outside"),
    (date(2026, 11, 2), time(5, 0), "outside"),
])
def test_non_trading_day_and_outside_window_noop(world, tmp_path, d, at, why):
    sim = Sim(world, tmp_path)
    sim.broker.now = datetime.combine(d, at, NY)
    sim.broker.set_close(sim.close_of(date(2026, 10, 30)))
    rep = LiveEngine(sim.cfg(), sim.broker, sim.data, log=None).run()
    assert rep["status"] == "noop" and why in rep["reason"]
    assert sim.broker.submitted == [] and not state_path(tmp_path / "state", "buy_and_hold").exists()
    assert "noop" in (tmp_path / "reports" / "runs.log").read_text()


def test_holiday_is_noop(world, tmp_path):
    sim = Sim(world, tmp_path)
    sim.broker.holidays = {date(2026, 11, 26)}
    sim.broker.now = datetime(2026, 11, 26, 9, 0, tzinfo=NY)
    rep = LiveEngine(sim.cfg(), sim.broker, sim.data, log=None).run()
    assert rep["status"] == "noop"


@register_signal
class _TestMonthlyAlternating(SignalStrategy):
    """Test-only: AAA in even months, BBB in odd months (decided at month-end closes)."""
    name = "test_monthly_alternating"
    rebalance = "monthly"
    default_params = {"w": 0.10}

    def weights(self, data, fundamentals=None):
        w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        even = (data.index.month % 2 == 0)
        w.loc[even, "AAA"] = self.params["w"]
        w.loc[~even, "BBB"] = self.params["w"]
        return w


def test_monthly_strategy_trades_only_on_rebalance_day(world, tmp_path):
    sim = Sim(world, tmp_path, strategy="test_monthly_alternating", symbols=["AAA", "BBB"])
    # bootstrap on Tue Oct 20 2026 (mid-month): enters the last decision (Sep 30 → odd month → BBB)
    rep = sim.run(date(2026, 10, 20))
    assert rep["trade_reason"] == "bootstrap" and {o["symbol"] for o in rep["orders"]} == {"BBB"}
    sim.trade_day(date(2026, 10, 20))
    for d in [date(2026, 10, 21), date(2026, 10, 30)]:
        rep = sim.run(d)
        assert rep["status"] == "ok" and rep["trade_reason"] is None and rep["orders"] == []
        sim.trade_day(d)
    # Nov 2 = first session after the Oct 30 month-end close: Oct (even) → AAA, sell BBB
    rep = sim.run(date(2026, 11, 2))
    assert rep["trade_reason"] == "rebalance_day"
    sides = {(o["symbol"], o["side"]) for o in rep["orders"]}
    assert ("AAA", "buy") in sides and ("BBB", "sell") in sides
    sells = [i for i, o in enumerate(rep["orders"]) if o["side"] == "sell"]
    buys = [i for i, o in enumerate(rep["orders"]) if o["side"] == "buy"]
    assert max(sells) < min(buys)


def test_partial_fill_triggers_repair_next_day(world, tmp_path):
    sim = Sim(world, tmp_path, strategy="test_monthly_alternating", symbols=["AAA", "BBB"])
    sim.run(date(2026, 10, 20))
    sim.trade_day(date(2026, 10, 20), partial={"BBB": 0.5})
    rep = sim.run(date(2026, 10, 21))
    assert rep["status"] == "ok", rep["checks"]
    assert rep["trade_reason"] == "repair"
    assert {o["symbol"] for o in rep["orders"]} == {"BBB"}
    sim.trade_day(date(2026, 10, 21))
    rep = sim.run(date(2026, 10, 22))
    assert rep["trade_reason"] is None and rep["orders"] == []


def test_rejected_order_is_alerted_and_repaired(world, tmp_path):
    sim = Sim(world, tmp_path, strategy="test_monthly_alternating", symbols=["AAA", "BBB"])
    sim.run(date(2026, 10, 20))
    sim.trade_day(date(2026, 10, 20), reject={"BBB"})
    rep = sim.run(date(2026, 10, 21))
    assert rep["status"] == "ok" and rep["trade_reason"] == "repair"
    assert any("not fully filled" in n for n in rep["notes"])


def test_broker_error_mid_submission_then_safe_retry(world, tmp_path):
    sim = Sim(world, tmp_path, strategy="test_monthly_alternating", symbols=["AAA", "BBB"])
    sim.run(date(2026, 10, 20))
    sim.trade_day(date(2026, 10, 20))
    sim.run(date(2026, 10, 21))
    # Nov 2 rebalance: sell BBB (2 legs) then buy AAA (2 legs). The 2nd submission fails with 503s.
    real_submit = sim.broker.submit_order
    calls = {"n": 0}

    def flaky(order):
        calls["n"] += 1
        if calls["n"] >= 2:
            raise BrokerError("503 Service Unavailable", 503)
        return real_submit(order)

    sim.broker.submit_order = flaky
    for d in [date(2026, 10, 22), date(2026, 10, 23), date(2026, 10, 26), date(2026, 10, 27), date(2026, 10, 28),
              date(2026, 10, 29), date(2026, 10, 30)]:
        sim.broker.now = datetime.combine(d, time(9, 0), NY)
        sim.trade_day(d)
    rep = sim.run(date(2026, 11, 2))
    assert rep["status"] == "error"
    first = len(sim.broker.submitted)
    st = sim.state()
    assert st["last_completed"] != "2026-11-02"
    assert st["pending"]["fill_date"] == "2026-11-02" and len(st["pending"]["orders"]) == len(rep["orders"])
    # API recovers; second cron run the same morning resumes without duplicates
    sim.broker.submit_order = real_submit
    rep2 = sim.run(date(2026, 11, 2), at=time(9, 15))
    assert rep2["status"] == "ok", rep2["checks"]
    cids = [o.client_order_id for o in sim.broker.submitted if "-20261102-" in o.client_order_id]
    assert len(cids) == len(set(cids)) and len(sim.broker.submitted) > first
    assert len(cids) == len(rep["orders"])


def test_timeout_that_actually_landed_is_not_resubmitted(world, tmp_path):
    sim = Sim(world, tmp_path)
    real_submit = sim.broker.submit_order

    def lands_then_times_out(order):
        real_submit(order)
        raise BrokerError("read timeout", None)

    sim.broker.submit_order = lands_then_times_out
    rep = sim.run(date(2026, 11, 2))
    assert rep["status"] == "ok"
    assert all("confirmed after error" in o["status"] for o in rep["orders"])
    cids = [o.client_order_id for o in sim.broker.submitted]
    assert len(cids) == len(set(cids))


def test_broker_down_at_start_leaves_state_untouched(world, tmp_path):
    sim = Sim(world, tmp_path)
    sim.run(date(2026, 11, 2))
    sim.trade_day(date(2026, 11, 2))
    before = state_path(tmp_path / "state", "buy_and_hold").read_text()
    sim.broker.fail["get_positions"] = [BrokerError("timeout")]
    rep = sim.run(date(2026, 11, 3))
    assert rep["status"] == "error"
    after = json.loads(state_path(tmp_path / "state", "buy_and_hold").read_text())
    b = json.loads(before)
    assert after["baseline"] == b["baseline"] and after["pending"] == b["pending"]
    assert len(after["alerts"]) == len(b["alerts"]) + 1
    rep2 = sim.run(date(2026, 11, 3), at=time(9, 10))    # retry succeeds
    assert rep2["status"] == "ok", rep2["checks"]


def test_missing_data_aborts_or_freezes(world, tmp_path):
    sim = Sim(world, tmp_path)
    sim.data.fail = [RuntimeError("bars API 500")]
    rep = sim.run(date(2026, 11, 2))
    assert rep["status"] == "aborted" and sim.broker.submitted == []
    assert sim.state()["last_completed"] is None
    # stale benchmark → abort
    sim2 = Sim({s: df.loc[:"2026-10-29"] if s == "SPY" else df for s, df in world.items()}, tmp_path / "b")
    rep = sim2.run(date(2026, 11, 2))
    assert rep["status"] == "aborted" and any(c["name"] == "stale_data" for c in rep["checks"])
    # a target symbol with no bars is frozen; the rest trades
    sim3 = Sim({s: df for s, df in world.items() if s != "BBB"}, tmp_path / "c", strategy="test_monthly_alternating",
               symbols=["AAA", "BBB"], safeguards=SafeguardConfig(max_frozen_weight=0.5))
    rep = sim3.run(date(2026, 10, 20))
    assert any(c["name"] == "missing_bars" and c["symbol"] == "BBB" for c in rep["checks"])
    assert all(o["symbol"] != "BBB" for o in rep["orders"])


def test_implausible_move_freezes_symbol(world, tmp_path):
    bars = {s: df.copy() for s, df in world.items()}
    bars["BBB"].loc[pd.Timestamp("2026-10-19"), "close"] *= 2.0
    sim = Sim(bars, tmp_path, strategy="test_monthly_alternating", symbols=["AAA", "BBB"],
              safeguards=SafeguardConfig(max_frozen_weight=0.5))
    rep = sim.run(date(2026, 10, 20))
    assert any(c["name"] == "implausible_move" and c["symbol"] == "BBB" and c["action"] == "freeze"
               for c in rep["checks"])
    assert rep["orders"] == []


def test_invalid_strategy_weights_abort(world, tmp_path):
    sim = Sim(world, tmp_path, strategy="test_monthly_alternating", params={"w": 0.5}, symbols=["AAA", "BBB"])
    rep = sim.run(date(2026, 10, 20))
    assert rep["status"] == "aborted" and any(c["name"] == "position_cap" for c in rep["checks"])
    assert sim.broker.submitted == []


def test_turnover_sanity_aborts_runaway_trading(world, tmp_path):
    sim = Sim(world, tmp_path)
    sim.run(date(2026, 11, 2))
    sim.trade_day(date(2026, 11, 2))
    sim.broker.cash += 5_000_000          # a broker/data glitch makes equity look 50× bigger → huge buy
    rep = sim.run(date(2026, 11, 3))
    assert rep["status"] in ("aborted",)
    assert any(c["name"] == "turnover" and not c["ok"] for c in rep["checks"])


def test_kill_switch(world, tmp_path, monkeypatch):
    sim = Sim(world, tmp_path)
    sim.run(date(2026, 11, 2))
    sim.trade_day(date(2026, 11, 2))
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "halt")
    assert kill_switch(tmp_path) == "halt"
    rep = sim.run(date(2026, 11, 3))
    assert rep["status"] == "noop"
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "flatten")
    rep = sim.run(date(2026, 11, 3), at=time(9, 5))
    assert rep["trade_reason"] == "kill_switch_flatten"
    assert rep["orders"] and all(o["side"] == "sell" for o in rep["orders"])
    held = sim.broker.qty["SPY"]
    assert math.isclose(sum(o["qty"] for o in rep["orders"]), held)


def test_non_tradable_asset_frozen(world, tmp_path):
    sim = Sim(world, tmp_path, strategy="test_monthly_alternating", symbols=["AAA", "BBB"],
              safeguards=SafeguardConfig(max_frozen_weight=0.5))
    sim.broker.assets = {"AAA": AssetInfo("AAA", True, True, "AAA Inc"), "BBB": AssetInfo("BBB", False, True, "BBB")}
    rep = sim.run(date(2026, 10, 20))
    assert any(c["name"] == "asset_tradable" and c["symbol"] == "BBB" for c in rep["checks"])
    assert rep["orders"] == []


def test_mismatch_counter_counts_days_not_cron_retries(world, tmp_path):
    sim = Sim(world, tmp_path)
    sim.run(date(2026, 11, 2))
    sim.trade_day(date(2026, 11, 2))
    sim.broker.qty["SPY"] -= 3
    for at in (time(8, 0), time(9, 0), time(9, 20)):
        assert sim.run(date(2026, 11, 3), at=at)["status"] == "halted"
    assert sim.state()["mismatch"]["count"] == 1
