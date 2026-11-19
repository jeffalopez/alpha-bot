"""Collared order policy wired into the paper engine (docs/GO_LIVE.md Part F hooks 1–7). FakeBroker, offline."""
from __future__ import annotations

from datetime import date

import pandas as pd
import pytest
from test_execution import SESSIONS, Sim, world  # noqa: F401 - pytest fixture re-used

from alpha_bot.core.types import OrderRequest, Side
from alpha_bot.execution.alpaca_broker import AlpacaBroker, parse_order
from alpha_bot.execution.fake import FakeBroker, weekday_sessions
from alpha_bot.execution.live import LiveConfig, build_parser, config_from_args, resolve_slot
from alpha_bot.execution.orders_policy import MARKET, OrderPolicy, limit_price
from alpha_bot.execution.rebalance import RebalanceConfig
from alpha_bot.execution.shadow import simulate_equity
from alpha_bot.execution.slots import SlotConfigError, load_slots, parse_slots

C2 = OrderPolicy("collar", 0.02)
D1, D2, D3, D4, D5 = date(2026, 11, 2), date(2026, 11, 3), date(2026, 11, 4), date(2026, 11, 5), date(2026, 11, 6)


def _gap(bars: dict, sym: str, d: date, gap: float, persist: bool = True) -> None:
    """Open of `d` = prior close × (1 + gap). persist: the whole day trades there (open=high=low=close);
    else a flash move that recovers to the original close (low/high reach back)."""
    df = bars[sym]
    ts = pd.Timestamp(d)
    prev = df["close"].loc[:ts].iloc[-2]
    op = prev * (1 + gap)
    df.at[ts, "open"] = op
    if persist:
        df.loc[ts, ["high", "low", "close"]] = op
        nxt = df.index[df.index > ts]
        if len(nxt):
            df.at[nxt[0], "open"] = op * 1.001
    else:
        df.at[ts, "high"] = max(op, df.at[ts, "close"], prev)
        df.at[ts, "low"] = min(op, df.at[ts, "close"])


def _trade(sim: Sim, d: date) -> None:
    ts = pd.Timestamp(d)
    sim.broker.fill_at_open(sim.open_of(d), highs={s: float(df.at[ts, "high"]) for s, df in sim.bars.items()},
                            lows={s: float(df.at[ts, "low"]) for s, df in sim.bars.items()})
    sim.broker.set_close(sim.close_of(d))


# ====================================================================== hooks 1–2: types, brokers
def test_order_request_is_backward_compatible_and_validates_limits():
    o = OrderRequest("SPY", 3, Side.BUY, "opg", "c1")
    assert (o.order_type, o.limit_price) == ("market", None)
    with pytest.raises(ValueError):
        OrderRequest("SPY", 3, Side.BUY, "opg", "c1", "limit", None)
    with pytest.raises(ValueError):
        OrderRequest("SPY", 3, Side.BUY, "opg", "c1", "stop", 1.0)


def test_alpaca_broker_sends_limit_on_open_and_day_limit():
    from alpaca.trading.requests import LimitOrderRequest, MarketOrderRequest

    r = AlpacaBroker.build_request(OrderRequest("SPY", 3, Side.BUY, "opg", "c1", "limit", 612.34))
    assert isinstance(r, LimitOrderRequest) and r.limit_price == 612.34 and r.time_in_force.value == "opg"
    r = AlpacaBroker.build_request(OrderRequest("SPY", 0.4321, Side.SELL, "day", "c2", "limit", 600.1))
    assert isinstance(r, LimitOrderRequest) and r.qty == pytest.approx(0.4321) and r.time_in_force.value == "day"
    assert isinstance(AlpacaBroker.build_request(OrderRequest("SPY", 3, Side.BUY, "opg", "c3")), MarketOrderRequest)
    with pytest.raises(ValueError):
        AlpacaBroker.build_request(OrderRequest("SPY", 0.5, Side.BUY, "opg", "c4", "limit", 600.0))
    info = parse_order({"id": "x", "client_order_id": "c1", "symbol": "SPY", "side": "buy", "qty": "3",
                        "filled_qty": "0", "status": "canceled", "time_in_force": "opg", "order_type": "limit",
                        "limit_price": "612.34"})
    assert (info.order_type, info.limit_price) == ("limit", 612.34)


def test_fake_broker_fills_limits_like_simulate_fill():
    b = FakeBroker(cash=10_000.0, prices={"SPY": 100.0})
    b.submit_order(OrderRequest("SPY", 10, Side.BUY, "opg", "w-in", "limit", 102.0))       # marketable
    b.submit_order(OrderRequest("SPY", 5, Side.BUY, "opg", "w-gap", "limit", 101.0))       # gap above the limit
    b.submit_order(OrderRequest("SPY", 0.5, Side.BUY, "day", "f-reach", "limit", 101.0))   # trades back down
    b.submit_order(OrderRequest("SPY", 0.25, Side.BUY, "day", "f-never", "limit", 99.0))   # never reached
    b.fill_at_open({"SPY": 101.5}, highs={"SPY": 103.0}, lows={"SPY": 100.5})
    st = {o.client_order_id: o for o in b.get_orders()}
    assert (st["w-in"].status, st["w-in"].filled_avg_price) == ("filled", 101.5)
    assert (st["w-gap"].status, st["w-gap"].filled_qty) == ("canceled", 0.0)
    assert (st["f-reach"].status, st["f-reach"].filled_avg_price) == ("filled", 101.0)
    assert (st["f-never"].status, st["f-never"].filled_qty) == ("expired", 0.0)
    assert b.qty["SPY"] == pytest.approx(10.5)
    assert st["w-in"].order_type == "limit" and st["w-in"].limit_price == 102.0


# ====================================================================== hook 3: config / CLI / slots
def test_cli_and_slot_order_policy(tmp_path):
    a = build_parser().parse_args(["--strategy", "buy_and_hold"])
    assert config_from_args(a, resolve_slot(a)).order_policy == MARKET          # default unchanged
    a = build_parser().parse_args(["--strategy", "buy_and_hold", "--order-policy", "collar", "--collar-pct", "0.03"])
    p = config_from_args(a, resolve_slot(a)).order_policy
    assert (p.mode, p.collar_pct) == ("collar", 0.03)
    slots = load_slots()
    # every trading slot collars: 5% on a book holding 2x/3x funds (they gap ~3x as far), else 2% (slot5 today;
    # slot2 too from its 2026-12-01 switch to SB-3)
    from alpha_bot.data.levered import FUNDS
    levered = {f.symbol for f in FUNDS.values()}
    got = {n: (s.order_policy, s.collar_pct) for n, s in slots.trading_slots().items()}
    want = {n: ("collar", 0.05 if set(s.symbols or ()) & levered else 0.02) for n, s in slots.trading_slots().items()}
    assert got == want and got["slot5"] == ("collar", 0.05) and got["slot1"] == ("collar", 0.02)
    a = build_parser().parse_args(["--slot", "slot1", "--root", str(tmp_path)])
    p = config_from_args(a, resolve_slot(a, env={})).order_policy
    assert (p.mode, p.collar_pct, p.max_retries) == ("collar", 0.02, 3)
    a = build_parser().parse_args(["--slot", "slot1", "--root", str(tmp_path), "--order-policy", "market"])
    assert config_from_args(a, resolve_slot(a, env={})).order_policy.mode == "market"   # CLI wins
    doc = {"version": 1, "slots": {"s": {"role": "r", "strategy": "x", "key_env": "A", "secret_env": "B",
                                         "order_policy": "stoploss"}}}
    with pytest.raises(SlotConfigError):
        parse_slots(doc)
    del doc["slots"]["s"]["order_policy"]
    assert parse_slots(doc).slots["s"].order_policy == "market"


# ====================================================================== hook 4: engine submits collared legs
def test_engine_submits_collared_limits_with_unchanged_client_ids(world, tmp_path):  # noqa: F811
    m = Sim(world, tmp_path / "m")
    m.run(D1)
    c = Sim(world, tmp_path / "c", order_policy=C2)
    rep = c.run(D1)
    assert rep["status"] == "ok" and rep["order_policy"]["mode"] == "collar"
    ref = c.close_of(date(2026, 10, 30))["SPY"]
    c_ids, m_ids = [o.client_order_id for o in c.broker.submitted], [o.client_order_id for o in m.broker.submitted]
    # same ids; an all-in collared bootstrap reserves ~101% of cash at its limits, so the never-borrow clip (H1)
    # trims it: legs it dropped are missing, every other id is unchanged and in the same order
    dropped = {r["client_order_id"] for r in rep["bp_clipped"]["legs"] if r["qty_after"] == 0}
    assert c_ids == [i for i in m_ids if i not in dropped] and rep["bp_clipped"]["binding"] == "cash"
    assert all(o.order_type == "market" and o.limit_price is None for o in m.broker.submitted)
    for o in c.broker.submitted:
        assert o.order_type == "limit" and o.limit_price == limit_price(Side.BUY, ref, 0.02)
    assert {o.time_in_force for o in c.broker.submitted} | {"day" for _ in dropped} == {"opg", "day"}
    assert all(r["reserve_price"] == limit_price(Side.BUY, ref, 0.02) for r in rep["bp_clipped"]["legs"])
    assert all(r["limit_price"] == limit_price(Side.BUY, ref, 0.02) for r in rep["orders"])
    pend = c.state()["pending"]["orders"]
    assert all(v["order_type"] == "limit" and v["limit_price"] for v in pend.values())
    md = (tmp_path / "c" / "reports" / "2026-11-02.md").read_text()
    assert "collar ±2.0%" in md and "| limit |" in md


def test_dry_run_shows_limits_and_submits_nothing(world, tmp_path):  # noqa: F811
    sim = Sim(world, tmp_path, order_policy=C2)
    rep = sim.run(D1, execute=False)
    assert sim.broker.submitted == [] and rep["orders"]
    assert all(r["order_type"] == "limit" and r["limit_price"] > r["est_price"] for r in rep["orders"])


# ====================================================================== hook 5: no fill → known zero fill → repair
def test_gap_leaves_collar_unfilled_then_repair_fills(world, tmp_path):  # noqa: F811
    a, b, c = date(2026, 10, 20), date(2026, 10, 21), date(2026, 10, 22)
    _gap(world, "BBB", a, +0.05)                        # persistent gap up beyond the 2% buy collar
    sim = Sim(world, tmp_path, strategy="test_monthly_alternating", symbols=["AAA", "BBB"], order_policy=C2)
    assert sim.run(a)["trade_reason"] == "bootstrap"
    _trade(sim, a)
    assert "BBB" not in sim.broker.qty                  # nothing bought into the gap
    rep = sim.run(b)
    assert rep["status"] == "ok", rep["checks"]
    assert any(c["name"] == "reconciliation" and c["ok"] for c in rep["checks"])   # zero fill was expected
    assert {c["symbol"] for c in rep["reconciliation"]["collar_unfilled"]} == {"BBB"}
    assert any("not filled (collar)" in n for n in rep["notes"]) and not rep["alerts"]
    assert not any("not fully filled" in n for n in rep["notes"])
    assert rep["trade_reason"] == "repair"
    new_ref = sim.close_of(a)["BBB"]
    sent = sim.broker.submitted[-len(rep["orders"]):]
    assert sent and all(o.limit_price == limit_price(Side.BUY, new_ref, 0.02) for o in sent)
    _trade(sim, b)
    assert sim.broker.qty["BBB"] > 0
    rep = sim.run(c)
    assert rep["status"] == "ok" and rep["trade_reason"] is None and rep["orders"] == []
    assert sim.state()["collar_misses"] == 0 and sim.state()["last_target"]["complete"]


def test_missed_bootstrap_is_retried_without_tripping_turnover(world, tmp_path):  # noqa: F811
    _gap(world, "SPY", D1, +0.05)                       # the whole 99% entry misses
    sim = Sim(world, tmp_path, order_policy=C2)
    sim.run(D1)
    _trade(sim, D1)
    assert "SPY" not in sim.broker.qty
    rep = sim.run(D2)                                   # daily strategy: the next trade completes the entry
    assert rep["status"] == "ok", rep["checks"]
    assert rep["plan"]["turnover"] > 0.9 and rep["plan"]["turnover_limit"] >= rep["plan"]["turnover"]
    _trade(sim, D2)
    assert sim.broker.qty["SPY"] > 0


def test_flash_crash_recovering_never_sells_low(world, tmp_path):  # noqa: F811
    sim = Sim(world, tmp_path, order_policy=C2)
    sim.run(D1)
    _trade(sim, D1)
    _gap(world, "SPY", D3, -0.20, persist=False)        # -20% open, recovers by the close
    sim.run(D2)
    _trade(sim, D2)
    held = sim.broker.qty["SPY"]
    # kill switch flatten on a crash morning: 5% collar → the sell doesn't fill at the low
    import os
    os.environ["ALPHA_BOT_KILL_SWITCH"] = "flatten"
    try:
        rep = sim.run(D3)
        assert rep["trade_reason"] == "kill_switch_flatten" and rep["order_policy_used"]["collar_pct"] == 0.05
        ref = sim.close_of(D2)["SPY"]
        assert all(r["side"] == "sell" and r["limit_price"] == limit_price(Side.SELL, ref, 0.05) for r in rep["orders"])
        _trade(sim, D3)
        # the whole-share limit-on-open is canceled; the fractional `day` limit fills at the limit, not the low
        assert sim.broker.qty["SPY"] == pytest.approx(int(held))
        assert sim.broker.cash > 0
        rep = sim.run(D4)                                                # retried with a fresh collar
        assert rep["trade_reason"] == "kill_switch_flatten" and rep["status"] == "ok", rep["checks"]
        assert rep["reconciliation"]["collar_unfilled"]
        _trade(sim, D4)
        assert "SPY" not in sim.broker.qty                               # flat one session later
    finally:
        del os.environ["ALPHA_BOT_KILL_SWITCH"]


def test_repeated_misses_alert_and_retries_stop_at_max_retries(world, tmp_path):  # noqa: F811
    days = [date(2026, 10, 20), date(2026, 10, 21), date(2026, 10, 22), date(2026, 10, 23), date(2026, 10, 26)]
    for d in days[:4]:
        _gap(world, "BBB", d, +0.05)                    # four persistent gap-ups in a row
    sim = Sim(world, tmp_path, strategy="test_monthly_alternating", symbols=["AAA", "BBB"],
              order_policy=OrderPolicy("collar", 0.02, max_retries=2))
    reasons, alerts = [], []
    for d in days:
        rep = sim.run(d)
        assert rep["status"] == "ok", rep["checks"]
        reasons.append(rep["trade_reason"])
        alerts.append([a for a in rep["alerts"] if "consecutive" in a])
        _trade(sim, d)
    assert reasons == ["bootstrap", "repair", "repair", None, None]     # max_repair_attempts == max_retries
    assert [bool(a) for a in alerts] == [False, False, False, True, False]   # > 2 consecutive runs


def test_paper_partial_fills_are_not_reported_as_collar_misses(world, tmp_path):  # noqa: F811
    """Alpaca paper fills auction orders at the opening quote with random partials and cancels the rest
    ~30 s after the open. A partly filled collared leg (open inside the collar) is not a collar miss: it is
    recorded as ``partial_fill``, repaired, and never raises the "persistent gap or bad limit?" alert."""
    sim = Sim(world, tmp_path, order_policy=C2)
    days = [D1, D2, D3, D4, D5]
    alerts, streak = [], []
    for i, d in enumerate(days):
        rep = sim.run(d)
        assert rep["status"] == "ok", rep["checks"]
        alerts += [a for a in rep["alerts"] if "persistent gap" in a]
        streak += [a for a in rep["alerts"] if "not fully filled" in a]
        if i:
            rows = rep["reconciliation"]["collar_unfilled"]
            assert rows and {r["kind"] for r in rows} == {"partial_fill"}
            assert any("partial fill" in n for n in rep["notes"])
            assert not any("not filled (collar)" in n for n in rep["notes"])
        ts = pd.Timestamp(d)
        sim.broker.fill_at_open(sim.open_of(d), partial={"SPY": 0.5},
                                highs={s: float(df.at[ts, "high"]) for s, df in sim.bars.items()},
                                lows={s: float(df.at[ts, "low"]) for s, df in sim.bars.items()})
        sim.broker.set_close(sim.close_of(d))
    assert alerts == []
    # MR-3: partials do count towards the "not fully filled" streak (a separate, LOG-level alert) and their
    # repairs don't use the retry budget
    assert len(streak) == 2 and "partial fills" in streak[0]
    st = sim.state()
    assert st["collar_misses"] == 0 and st["collar_partials"] == 4 and st["collar_unfilled_runs"] == 4
    assert st["last_target"]["repair_attempts"] == 0


def test_zero_fill_collar_miss_is_labelled(world, tmp_path):  # noqa: F811
    _gap(world, "SPY", D1, +0.05)
    sim = Sim(world, tmp_path, order_policy=C2)
    sim.run(D1)
    _trade(sim, D1)
    rep = sim.run(D2)
    rows = rep["reconciliation"]["collar_unfilled"]
    assert rows and {r["kind"] for r in rows} == {"zero_fill"}
    assert sim.state()["collar_misses"] == 1


def test_market_default_unchanged_on_gap(world, tmp_path):  # noqa: F811
    _gap(world, "SPY", D1, +0.05)
    sim = Sim(world, tmp_path)
    sim.run(D1)
    _trade(sim, D1)
    assert sim.broker.qty["SPY"] > 0                    # market orders buy into the gap
    assert LiveConfig(strategy="x").repair_limit == 3


# ====================================================================== hook 6: shadow parity
def test_shadow_simulator_uses_the_same_policy():
    idx = pd.DatetimeIndex(weekday_sessions(date(2026, 10, 26), date(2026, 10, 30)))
    bars = {"SPY": pd.DataFrame({"open": [100, 105, 105.1, 106, 107.0], "high": [100, 105, 106, 106, 107.0],
                                 "low": [100, 105, 105, 106, 107.0], "close": [100, 105, 105, 106, 107.0]}, index=idx)}
    start = {"session": "2026-10-26", "cash": 10_000, "positions_value": {}}
    decs = [{"fill_date": "2026-10-27", "weights": {"SPY": 1.0}, "trade": True}]
    rc = RebalanceConfig(cash_buffer=0.03, band=0.0)     # 97% × 1.02 limit fits the never-borrow budget
    mkt = simulate_equity(start, decs, bars, idx, rc, slippage_bps=0)
    col = simulate_equity(start, decs, bars, idx, rc, slippage_bps=0, policy=C2)
    assert mkt.iloc[1] == pytest.approx(10_000)                        # bought at the 105 gap open
    assert col.iloc[1] == pytest.approx(10_000)                        # skipped: 105 > 102 limit, all cash
    q = 0.97 * 10_000 / 105                                            # retried: sized at the prior close,
    assert col.iloc[-1] == pytest.approx(10_000 + q * (107 - 105.1))   # filled at the 105.1 open
    logged = [dict(decs[0], order_policy={"mode": "market"})]
    assert simulate_equity(start, logged, bars, idx, rc, slippage_bps=0, policy=C2).equals(mkt)   # log wins


def test_shadow_tracks_paper_under_collar_with_a_missed_leg(world, tmp_path):  # noqa: F811
    _gap(world, "SPY", D2, +0.05)
    sim = Sim(world, tmp_path, strategy="test_monthly_alternating", symbols=["AAA", "BBB"], order_policy=C2,
              slippage_bps=0.0)
    _gap(world, "AAA", D1, +0.05)                       # rebalance-day buy of AAA misses; repaired on D2
    for d in (date(2026, 10, 30), D1, D2, D3, D4):
        rep = sim.run(d)
        assert rep["status"] == "ok", rep["checks"]
        _trade(sim, d)
    rep = sim.run(D5)
    tr = rep["performance"]["tracking"]
    assert tr["days"] >= 4 and abs(tr["cumulative_gap"]) < 1e-3, tr
    assert any(d["reason"] == "repair" for d in sim.state()["decisions"])


def test_monitor_does_not_report_expected_collar_misses():
    from types import SimpleNamespace

    from alpha_bot.monitor.heartbeat import is_collar_miss, todays_order_status

    b = FakeBroker(cash=10_000.0, prices={"SPY": 100.0})
    b.submit_order(OrderRequest("SPY", 5, Side.BUY, "opg", "w", "limit", 101.0))
    b.submit_order(OrderRequest("SPY", 5, Side.BUY, "opg", "m"))
    b.fill_at_open({"SPY": 104.0})
    rec = SimpleNamespace(state={"pending": {"fill_date": str(D1), "orders": {
        "w": {"symbol": "SPY", "side": "buy", "qty": 5, "order_type": "limit", "limit_price": 101.0},
        "m": {"symbol": "SPY", "side": "buy", "qty": 5}}}})
    rows = {r["client_order_id"]: r for r in todays_order_status(rec, b, D1, log=lambda *_: None, wait_s=0)}
    assert is_collar_miss(rows["w"]) and rows["w"]["status"] == "canceled"
    assert not is_collar_miss(rows["m"]) and rows["m"]["status"] == "filled"
    assert not is_collar_miss({"order_type": "limit", "status": "rejected"})      # rejections still reported


def test_sessions_cover_the_test_dates():
    assert {D1, D2, D3, D4, D5} <= set(SESSIONS)
