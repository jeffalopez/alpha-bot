"""Day-trade lab (execution/daylab.py): timing incl. DST and early closes, CLS/OPG order building,
never holding past the next open, reconciliation, fill-realism measurement, the monitor, missing-secrets
no-ops, idempotent slot4 client ids, and the workflow file. All offline (FakeBroker + fake lab data)."""
from __future__ import annotations

import json
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest
import yaml

from alpha_bot.execution import daylab as dl
from alpha_bot.execution.base import SessionInfo
from alpha_bot.execution.daylab import DayLab, LabParams, Sleeve
from alpha_bot.execution.fake import FakeBroker, weekday_sessions
from alpha_bot.execution.slots import load_slots

NY = ZoneInfo("America/New_York")
REPO = Path(__file__).resolve().parents[1]
P = LabParams()


def sess(d: date, close: time = time(16, 0)) -> SessionInfo:
    return SessionInfo(d, datetime.combine(d, time(9, 30), NY), datetime.combine(d, close, NY))


def ny(d: date, hh: int, mm: int, ss: int = 0) -> datetime:
    return datetime.combine(d, time(hh, mm, ss), NY)


def utc(d: date, hh: int, mm: int) -> datetime:
    return datetime.combine(d, time(hh, mm), UTC)


EDT_DAY, EST_DAY = date(2026, 10, 30), date(2026, 11, 3)      # DST ends 2026-11-01
HALF_DAY = date(2026, 11, 27)                                   # day after Thanksgiving, 13:00 close


# ====================================================================== timing
@pytest.mark.parametrize("d, hh, mm, want", [
    (EDT_DAY, 19, 20, "ok"),               # 15:20 EDT
    (EDT_DAY, 20, 20, "after_cutoff"),     # 16:20 EDT
    (EST_DAY, 19, 20, "before_window"),    # 14:20 EST
    (EST_DAY, 20, 20, "ok"),               # 15:20 EST
    (EST_DAY, 20, 47, "ok"),               # 15:47 EST: still before the 15:48 submit cutoff
    (EST_DAY, 20, 48, "after_cutoff"),
    (EST_DAY, 20, 5, "wait"),              # 15:05: waits for a ≥ 10-minute window
])
def test_entry_window_from_utc_cron_times_across_dst(d, hh, mm, want):
    st, wait = dl.entry_status(utc(d, hh, mm), sess(d), P)
    assert st == want
    if want == "wait":
        assert 290 <= wait <= 310


def test_decision_time_is_last_completed_minute_capped_at_1544():
    s = sess(EST_DAY)
    assert dl.decision_time(ny(EST_DAY, 15, 27, 41), s, P) == ny(EST_DAY, 15, 27)
    assert dl.decision_time(ny(EST_DAY, 15, 47, 10), s, P) == ny(EST_DAY, 15, 44)


def test_early_close_is_skipped_by_default_and_relative_to_the_close_when_enabled():
    s = sess(HALF_DAY, time(13, 0))
    assert dl.is_early_close(s)
    assert dl.entry_status(ny(HALF_DAY, 12, 20), s, P)[0] == "early_close"
    assert dl.entry_status(ny(HALF_DAY, 15, 20), s, P)[0] == "early_close"     # the scheduled run: after the close
    p = LabParams(trade_early_close=True)
    assert dl.entry_status(ny(HALF_DAY, 12, 20), s, p)[0] == "ok"
    assert dl.entry_status(ny(HALF_DAY, 12, 48), s, p)[0] == "after_cutoff"   # Alpaca's half-day cutoff is 12:50
    assert dl.decision_time(ny(HALF_DAY, 12, 47), s, p) == ny(HALF_DAY, 12, 44)
    assert dl.entry_window(s, p) == (ny(HALF_DAY, 12, 0), ny(HALF_DAY, 12, 48))


@pytest.mark.parametrize("d, hh, mm, want", [
    (EDT_DAY, 12, 50, "opg"),      # 08:50 EDT
    (EST_DAY, 12, 50, "opg"),      # 07:50 EST
    (EDT_DAY, 13, 15, "opg"),      # 09:15 EDT
    (EDT_DAY, 13, 50, "market"),   # 09:50 EDT: OPG is closed, a late exit at market
    (EST_DAY, 13, 50, "opg"),      # 08:50 EST
    (EST_DAY, 14, 27, "wait"),     # 09:27 EST: past our OPG cutoff, before the open
    (EST_DAY, 14, 50, "market"),   # 09:50 EST
])
def test_exit_mode_across_dst(d, hh, mm, want):
    assert dl.exit_mode(utc(d, hh, mm), sess(d), P)[0] == want


def test_exit_mode_edges():
    s = sess(EST_DAY)
    assert dl.exit_mode(ny(EST_DAY, 9, 26, 59), s, P)[0] == "opg"
    m, w = dl.exit_mode(ny(EST_DAY, 9, 28), s, P)
    assert m == "wait" and 120 <= w <= 160
    assert dl.exit_mode(ny(EST_DAY, 15, 59), s, P)[0] is None
    assert dl.exit_mode(ny(EST_DAY, 9, 0), None, P)[0] is None


# ====================================================================== signal
def test_price_before_uses_only_completed_fresh_bars():
    idx = pd.DatetimeIndex([ny(EST_DAY, 14, 50), ny(EST_DAY, 14, 59), ny(EST_DAY, 15, 20)])
    bars = pd.DataFrame({"close": [99.0, 100.0, 98.0]}, index=idx)
    assert dl.price_before(bars, ny(EST_DAY, 15, 0), ny(EST_DAY, 9, 30), 5)[0] == 100.0
    # the 15:20 bar isn't complete at 15:20, and 14:59 is before `not_before`
    assert dl.price_before(bars, ny(EST_DAY, 15, 20), ny(EST_DAY, 15, 0), 5) is None
    assert dl.price_before(bars, ny(EST_DAY, 15, 21), ny(EST_DAY, 15, 0), 5)[0] == 98.0


def test_selloff_decision_bottom_third_and_guards():
    h = pd.Series(np.linspace(-0.01, 0.01, 252))
    d = dl.selloff_decision(-0.005, h, P)
    assert d["signal"] and d["threshold"] == pytest.approx(h.quantile(1 / 3)) and d["n_history"] == 252
    assert not dl.selloff_decision(0.0, h, P)["signal"]
    assert dl.selloff_decision(-0.005, h.iloc[:59], P)["reason"] == "short_history"
    assert dl.selloff_decision(-0.2, h, P)["reason"] == "implausible_move"
    assert dl.selloff_decision(None, h, P)["reason"] == "no_price"


# ====================================================================== fakes
class FakeLabData:
    """Minute bars: flat at 100 until close − 60, then a linear move of r(session) to the close."""

    def __init__(self, r: dict[str, dict[date, float]], auction: dict[str, pd.DataFrame] | None = None) -> None:
        self.r = r
        self.auction = auction or {}
        self.calls: list[tuple] = []

    def window_bars(self, symbol, sessions, minutes, until, feed):
        self.calls.append(("window", symbol, len(sessions), feed))
        rows = {}
        for s in sessions:
            c = s.close
            r = self.r[symbol].get(s.date)
            if r is None:
                continue
            for k in range(minutes, 0, -1):
                t = c - timedelta(minutes=k)
                frac = max(0.0, (60 - k + 1) / 60) if k <= 60 else 0.0
                rows[pd.Timestamp(t)] = 100 * (1 + r * frac)
        df = pd.DataFrame({"close": pd.Series(rows, dtype=float)})
        df.index = pd.DatetimeIndex(df.index)
        return df[df.index < pd.Timestamp(until)].sort_index()

    def auction_bars(self, symbols, start, end):
        self.calls.append(("auction", tuple(symbols), start, end))
        return {s: df.loc[pd.Timestamp(start):pd.Timestamp(end)] for s, df in self.auction.items() if s in symbols}


def history(today: date, today_r: dict[str, float], seed: int = 0) -> dict[str, dict[date, float]]:
    days = weekday_sessions(today - timedelta(days=420), today)
    rng = np.random.default_rng(seed)
    out = {}
    for sym in ("QQQ", "SPY"):
        out[sym] = {d: float(rng.normal(0, 0.003)) for d in days if d < today}
        out[sym][today] = today_r[sym]
    return out


def make_lab(tmp_path, broker, data, execute=True, **kw) -> DayLab:
    root = Path(tmp_path)
    return DayLab(kw.pop("params", P), broker, data, state_dir=root / "state" / "slot4",
                  report_dir=root / "reports" / "slot4", execute=execute, log=lambda _m: None,
                  sleep=lambda _s: None, **kw)


@pytest.fixture
def world(tmp_path):
    b = FakeBroker(cash=100_000.0, prices={"QQQ": 100.0, "SPY": 100.0}, now=ny(EST_DAY, 15, 27, 30))
    data = FakeLabData(history(EST_DAY, {"QQQ": -0.02, "SPY": 0.01}))
    return b, data, make_lab(tmp_path, b, data)


# ====================================================================== engine: entries
def test_afternoon_builds_cls_buys_for_the_signalled_sleeves(world):
    b, data, lab = world
    rep = lab.run()
    assert rep["status"] == "ok" and rep["entry_status"] == "ok"
    dec = rep["decision"]
    assert dec["decision_time"].startswith("2026-11-03T15:27") and dec["window_min"] == pytest.approx(27)
    assert dec["sleeves"]["l1_qqq"]["signal"] and not dec["sleeves"]["l1_spy"]["signal"]
    assert dec["sleeves"]["l2_qqq"]["signal"] and dec["sleeves"]["l1_qqq"]["n_history"] == 252
    subs = b.submitted
    assert [(o.symbol, o.side.value, o.time_in_force) for o in subs] == [("QQQ", "buy", "cls"), ("QQQ", "buy", "cls")]
    assert all(o.qty == int(o.qty) and o.qty >= 1 for o in subs)
    px = dec["symbols"]["QQQ"]["last_price"]
    for o in subs:                                    # 30% sleeves, sized off price × 1.005
        assert o.qty * px <= 0.30 * 100_000 + 1e-6
    cids = [o.client_order_id for o in subs]
    assert len(set(cids)) == 2 and all(c.startswith("ab-20261103-slot4-") and c.endswith("-QQQ-bcls") for c in cids)
    assert all(("window", s, 1, "iex") in data.calls for s in ("QQQ", "SPY"))


def test_rerun_is_idempotent_and_keeps_the_first_decision(world):
    b, data, lab = world
    first = lab.run()["decision"]
    b.now = ny(EST_DAY, 15, 41)
    rep = lab.run()
    assert len(b.submitted) == 2 and rep["orders"] == []
    st = json.loads(lab.state_path.read_text())
    assert st["sessions"]["2026-11-03"]["decision"]["decision_time"] == first["decision_time"]


def test_dry_run_submits_nothing_and_leaves_the_real_state(world, tmp_path):
    b, data, _ = world
    lab = make_lab(tmp_path, b, data, execute=False)
    rep = lab.run()
    assert b.submitted == [] and rep["orders"] and all(o["status"] == "dry_run" for o in rep["orders"])
    assert not lab.state_path.exists() and lab.state_path.with_name("daylab.dry-run.json").exists()


def test_no_leverage_scaling_and_validation():
    with pytest.raises(ValueError, match="no leverage"):
        LabParams(sleeves=(Sleeve("a", "overnight_hold", "QQQ", 0.6), Sleeve("b", "overnight_hold", "SPY", 0.5)))\
            .validate()
    with pytest.raises(ValueError, match="unknown strategy"):
        LabParams(sleeves=(Sleeve("a", "momentum", "QQQ", 0.3),)).validate()
    lab = DayLab(P, FakeBroker(), None, state_dir=Path("/nonexistent"), report_dir=Path("/nonexistent"))
    dec = {"sleeves": {s.name: {"signal": True, "symbol": s.symbol, "fraction": s.fraction} for s in P.sleeves},
           "symbols": {"QQQ": {"last_price": 100.0}, "SPY": {"last_price": 100.0}}}
    full = lab.size(dec, 100_000, 100_000, 100_000)
    assert full == {"l1_qqq": 298, "l1_spy": 298, "l2_qqq": 298}
    tight = lab.size(dec, 100_000, 50_000, 50_000)          # cash short: scaled to fit, never margin
    assert sum(q * 100 * 1.005 for q in tight.values()) <= 50_000 * 0.97
    assert lab.size(dec, 1e9, 1e9, 1e9)["l1_qqq"] == 298      # sized off the 100k capital cap, not 1e9


def test_committed_slot4_params_parse():
    s4 = load_slots().slot("slot4")
    p = LabParams.from_dict(s4.params)
    assert [(s.name, s.strategy, s.symbol, s.fraction) for s in p.sleeves] == [
        ("l1_qqq", "overnight_after_late_selloff", "QQQ", 0.3), ("l1_spy", "overnight_after_late_selloff", "SPY", 0.3),
        ("l2_qqq", "overnight_hold", "QQQ", 0.3)]
    assert p.quantile == pytest.approx(1 / 3) and p.feed == "iex" and p.lookback == 252 and p.min_periods == 60
    with pytest.raises(ValueError, match="unknown daylab params"):
        LabParams.from_dict({"lookbak": 10})


def test_early_close_day_places_no_entries(tmp_path):
    b = FakeBroker(cash=100_000.0, prices={"QQQ": 100.0, "SPY": 100.0}, now=ny(HALF_DAY, 12, 20),
                   early_closes={HALF_DAY: time(13, 0)})
    lab = make_lab(tmp_path, b, FakeLabData(history(HALF_DAY, {"QQQ": -0.02, "SPY": -0.02})))
    rep = lab.run()
    assert rep["entry_status"] == "early_close" and b.submitted == []


def test_holiday_is_a_no_op(tmp_path):
    b = FakeBroker(now=ny(date(2026, 11, 26), 15, 20), holidays={date(2026, 11, 26)})
    rep = make_lab(tmp_path, b, FakeLabData(history(EST_DAY, {"QQQ": 0, "SPY": 0}))).run()
    assert rep["session"] is None and b.submitted == [] and rep["status"] == "ok"


# ====================================================================== exits, never past the open
def _enter_and_fill(b, lab, close_px=100.5):
    lab.run()
    b.now = ny(EST_DAY, 16, 0)
    b.fill_auction({"QQQ": close_px, "SPY": close_px}, "cls")
    b.set_close({"QQQ": close_px, "SPY": close_px})


def test_morning_sells_every_lot_with_opg_then_flat(world):
    b, data, lab = world
    _enter_and_fill(b, lab)
    held = b.qty["QQQ"]
    nxt = EST_DAY + timedelta(days=1)
    b.now = utc(nxt, 13, 50)                     # 08:50 EST
    rep = lab.run()
    assert rep["reconciliation"]["mismatch"] == {}
    sells = [o for o in b.submitted if o.side.value == "sell"]
    assert [o.time_in_force for o in sells] == ["opg", "opg"] and sum(o.qty for o in sells) == held
    assert len({o.client_order_id for o in sells}) == 2
    assert all(o.client_order_id.startswith("ab-20261104-slot4-") for o in sells)
    assert rep["entry_status"] == "before_window"
    b.now = ny(nxt, 9, 30)
    b.fill_auction({"QQQ": 101.0}, "opg")
    assert "QQQ" not in b.qty
    b.now = utc(nxt, 14, 15)                     # the 09:15 EST retry entry
    rep = lab.run()
    assert not [o for o in rep["orders"] if o["side"] == "sell"]     # nothing left to sell, no duplicate exits
    tr = dl.trips(json.loads(lab.state_path.read_text()))
    assert len(tr) == 2 and all(t["paper_pnl"] == pytest.approx(t["qty"] * 0.5) for t in tr)


def test_missed_morning_sells_at_market_after_the_open_and_blocks_entries(world):
    b, data, lab = world
    _enter_and_fill(b, lab)
    nxt = EST_DAY + timedelta(days=1)
    data.r = history(nxt, {"QQQ": -0.03, "SPY": -0.03})
    b.now = ny(nxt, 15, 25)                      # the morning runs never happened
    rep = lab.run()
    kinds = {e["kind"] for e in rep["events"]}
    assert "held_past_open" in kinds and "entries_blocked" in kinds
    sells = [o for o in b.submitted if o.side.value == "sell"]
    assert sells and all(o.time_in_force == "day" for o in sells)
    assert not [o for o in b.submitted if o.side.value == "buy" and o.client_order_id.startswith("ab-20261104")]
    assert all(o["late"] for o in rep["orders"])


def test_residual_position_is_sold_and_entries_blocked(tmp_path):
    b = FakeBroker(cash=90_000.0, positions={"SPY": 7}, prices={"QQQ": 100.0, "SPY": 100.0}, now=ny(EST_DAY, 8, 50))
    lab = make_lab(tmp_path, b, FakeLabData(history(EST_DAY, {"QQQ": -0.02, "SPY": -0.02})))
    rep = lab.run()
    assert rep["reconciliation"]["mismatch"] == {"SPY": [0.0, 7.0]}
    assert [(o.symbol, o.qty, o.time_in_force) for o in b.submitted] == [("SPY", 7, "opg")]
    assert b.submitted[0].client_order_id.endswith("-SPY-sor1")
    b.now = ny(EST_DAY, 15, 27)                  # residual not yet sold (fake didn't fill) → still not flat
    rep = lab.run()
    assert rep["entry_status"].startswith("blocked") and "reconciliation" in rep["entry_status"]


def test_exits_never_sell_more_than_the_broker_holds(world):
    b, data, lab = world
    _enter_and_fill(b, lab)
    b.qty["QQQ"] -= 10                           # someone sold 10 shares outside the lab
    nxt = EST_DAY + timedelta(days=1)
    b.now = ny(nxt, 8, 50)
    rep = lab.run()
    assert rep["reconciliation"]["mismatch"]
    assert sum(o.qty for o in b.submitted if o.side.value == "sell") == b.qty["QQQ"]


def test_kill_switch_and_halt_flag_block_entries_but_not_exits(world, monkeypatch):
    b, data, lab = world
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "halt")
    rep = lab.run()
    assert "kill_switch:halt" in rep["entry_status"] and b.submitted == []
    monkeypatch.delenv("ALPHA_BOT_KILL_SWITCH")
    (lab.state_dir / "HALT_SAFE").write_text("{}")
    b.now = ny(EST_DAY, 15, 30)
    rep = lab.run()
    assert "hold:HALT_SAFE" in rep["entry_status"] and b.submitted == []


def test_wrong_account_keys_refuse_to_trade(tmp_path):
    from alpha_bot.core.types import Account

    b = FakeBroker(cash=100_000.0, prices={"QQQ": 100.0, "SPY": 100.0}, now=ny(EST_DAY, 15, 27))
    b.get_account = lambda: Account(100_000.0, 100_000.0, 100_000.0, account_number="PA33TQDMN")
    lab = make_lab(tmp_path, b, FakeLabData(history(EST_DAY, {"QQQ": -0.02, "SPY": -0.02})),
                   expected_account="PA3JTDXQT")
    rep = lab.run()
    assert rep["status"] == "error" and "PA33TQDMN" in rep["error"] and b.submitted == []
    assert load_slots().slot("slot4").account == "PA3JTDXQT"


def test_submit_failure_is_recorded_and_retried_with_the_same_id(world):
    from alpha_bot.execution.base import BrokerError

    b, data, lab = world
    b.fail["submit_order"] = [BrokerError("boom", 500)]
    rep = lab.run()
    assert any(e["kind"] == "submit_failed" for e in rep["events"]) and len(b.submitted) == 1
    failed = [o["cid"] for o in rep["orders"] if o["status"] == "error"]
    b.now = ny(EST_DAY, 15, 36)
    lab.run()
    assert len(b.submitted) == 2 and failed[0] in {o.client_order_id for o in b.submitted}


# ====================================================================== measurement
def test_fill_realism_against_official_auction_prices(world):
    b, data, lab = world
    _enter_and_fill(b, lab, close_px=100.10)
    nxt = EST_DAY + timedelta(days=1)
    b.now = ny(nxt, 8, 50)
    lab.run()
    b.now = ny(nxt, 9, 30)
    b.fill_auction({"QQQ": 100.90}, "opg")
    data.auction = {"QQQ": pd.DataFrame({"open": [99.0, 101.0], "close": [100.0, 102.0]},
                                        index=pd.DatetimeIndex([EST_DAY, nxt]))}
    b.now = ny(nxt, 17, 30)
    out = dl.run_lab_monitor(P, b, data, root=lab.state_dir.parents[1], now=b.now, weekly="force")
    st = json.loads(lab.state_path.read_text())
    buys = [o for o in st["orders"] if o["side"] == "buy"]
    sells = [o for o in st["orders"] if o["side"] == "sell"]
    assert all(o["auction_kind"] == "close" and o["gap_bps"] == pytest.approx(10.0)
               and o["cost_bps"] == pytest.approx(10.0) for o in buys)
    assert all(o["auction_kind"] == "open" and o["cost_bps"] == pytest.approx(-(100.90 / 101.0 - 1) * 1e4)
               for o in sells)
    tr = dl.trips(st)
    assert all(t["auction_ret_bps"] == pytest.approx(100.0) for t in tr)
    assert all(t["realism_gap_bps"] == pytest.approx((100.90 / 100.10 - 1) * 1e4 - 100) for t in tr)
    csv_text = (lab.report_dir / "fill_realism.csv").read_text()
    assert csv_text.splitlines()[0].startswith("session,sleeve,symbol") and len(csv_text.splitlines()) == 5
    h = out["health"]
    assert h["open_alerts"] == ["missed_afternoon_run"] and h["tier"] == "LOG"     # no run on `nxt` afternoon
    assert h["lab"]["total"]["close_fills"]["n"] == 2 and h["lab"]["total"]["trips"] == 2
    assert "Day-trade lab" in out["weekly"] and "worse than the official auction price" in out["weekly"]
    assert (lab.state_dir.parents[1] / "health" / "slot4.json").exists()


def test_measurement_waits_for_final_daily_bars(world):
    b, data, lab = world
    _enter_and_fill(b, lab)
    b.now = ny(EST_DAY, 16, 10)                       # before close + 30 min
    st = json.loads(lab.state_path.read_text())
    lab.refresh_orders(st)
    assert lab.measure(st, b.now, {EST_DAY: sess(EST_DAY)}) == 0
    assert not [c for c in data.calls if c[0] == "auction"]


# ====================================================================== monitor
def test_monitor_flags_held_past_open_and_clears_it(world):
    b, data, lab = world
    _enter_and_fill(b, lab)
    root = lab.state_dir.parents[1]
    nxt = EST_DAY + timedelta(days=1)
    b.now = ny(nxt, 17, 30)                           # morning never sold
    out = dl.run_lab_monitor(P, b, data, root=root, now=b.now, weekly="off")
    assert out["health"]["tier"] == "HALT_SAFE" and "held_past_open" in out["health"]["open_alerts"]
    assert (lab.state_dir / "HALT_SAFE").exists()
    assert "missed_afternoon_run" in out["health"]["open_alerts"]
    b.now = ny(nxt + timedelta(days=1), 8, 50)
    lab.run()                                         # OPG sells
    b.now = ny(nxt + timedelta(days=1), 9, 30)
    b.fill_auction({"QQQ": 100.0}, "opg")
    b.now = ny(nxt + timedelta(days=1), 17, 30)
    out = dl.run_lab_monitor(P, b, data, root=root, now=b.now, weekly="off")
    assert "held_past_open" not in out["health"]["open_alerts"] and not (lab.state_dir / "HALT_SAFE").exists()


def test_combined_weekly_has_a_day_trade_lab_section(tmp_path):
    from alpha_bot.monitor.combined import run_combined

    cfg = load_slots()
    d = date(2026, 11, 6)
    (tmp_path / "health").mkdir()
    for s in cfg.trading_slots():
        (tmp_path / "health" / f"{s}.json").write_text(json.dumps({"day": str(d), "health": "green", "tier": "OK",
                                                                    "open_alerts": []}))
    out = dl.run_lab_monitor(P, None, None, root=tmp_path, now=ny(d, 17, 30), weekly="force", status="not_configured")
    assert out["health"]["status"] == "not_configured" and out["health"]["health"] == "green"
    res = run_combined(tmp_path, cfg, d, weekly="force")
    assert res["health"]["tier"] == "OK" and res["health"]["slots"]["slot4"]["note"].startswith("not set up")
    assert "## Day-trade lab (paper account 4, learning track)" in res["weekly"]
    assert "isn't set up yet" in res["weekly"]
    assert all(r["kind"] != "daylab" and "slot4" not in r["where"] for r in res["health"]["leaderboard"])


# ====================================================================== CLI: missing secrets, refusals
def _no_env(monkeypatch):
    import dotenv

    monkeypatch.setattr(dotenv, "load_dotenv", lambda *a, **k: False)
    for k in ("ALPACA_PAPER4_API_KEY", "ALPACA_PAPER4_SECRET_KEY"):
        monkeypatch.delenv(k, raising=False)


def test_missing_slot4_secrets_is_a_clean_no_op(tmp_path, monkeypatch, capsys):
    _no_env(monkeypatch)
    monkeypatch.setenv("ALPACA_API_KEY", "slot1-key")          # another slot's keys must never be used
    monkeypatch.setenv("ALPACA_SECRET_KEY", "slot1-secret")
    assert dl.main(["run", "--root", str(tmp_path), "--execute"]) == 0
    assert "not configured" in capsys.readouterr().out
    assert not (tmp_path / "state").exists() and not (tmp_path / "reports").exists()
    assert dl.main(["monitor", "--root", str(tmp_path), "--weekly", "off"]) == 0
    h = json.loads((tmp_path / "health" / "slot4.json").read_text())
    assert h["status"] == "not_configured" and h["tier"] == "OK"


def test_cli_guards(tmp_path, monkeypatch):
    _no_env(monkeypatch)
    with pytest.raises(SystemExit, match="dry-run"):
        dl.main(["run", "--root", str(tmp_path), "--execute", "--validate-with-slot", "slot1"])
    with pytest.raises(SystemExit, match="not 'daylab'"):
        dl.main(["run", "--root", str(tmp_path), "--slot", "slot1"])
    with pytest.raises(ValueError, match="dry-run only"):
        DayLab(P, FakeBroker(), None, state_dir=tmp_path, report_dir=tmp_path, execute=True,
               ignore_account_positions=True)


def test_daily_engine_and_slot_monitor_refuse_the_lab_slot():
    from alpha_bot.execution.live import build_parser, resolve_slot

    with pytest.raises(SystemExit, match="day-trade lab"):
        resolve_slot(build_parser().parse_args(["--slot", "slot4"]), {})


def test_client_ids_are_deterministic_per_slot4_and_unique_per_leg():
    from alpha_bot.execution.safeguards import client_order_id

    a = client_order_id(EST_DAY, "daylab_l1_qqq", "QQQ", "buy", "cls", "slot4")
    assert a == client_order_id(EST_DAY, "daylab_l1_qqq", "QQQ", "buy", "cls", "slot4") and len(a) <= 60
    others = {client_order_id(EST_DAY, "daylab_l2_qqq", "QQQ", "buy", "cls", "slot4"),
              client_order_id(EST_DAY, "daylab_l1_qqq", "QQQ", "buy", "cls", "slot1"),
              client_order_id(EST_DAY, "daylab_l1_qqq", "QQQ", "sell", "o11031", "slot4")}
    assert a not in others and len(others) == 3


# ====================================================================== workflow
def _et(cron_utc: str, d: date) -> time:
    mm, hh = (int(x) for x in cron_utc.split()[:2])
    return utc(d, hh, mm).astimezone(NY).time()


def test_daylab_workflow_schedule_secrets_and_no_op():
    text = (REPO / ".github" / "workflows" / "daylab.yml").read_text()
    wf = yaml.safe_load(text)
    crons = [c["cron"] for c in wf[True]["schedule"]]
    assert all(c.endswith("* * 1-5") for c in crons)
    for d in (EDT_DAY, EST_DAY):                 # each DST regime has an afternoon run in 15:00-15:48 ET...
        ets = [_et(c, d) for c in crons]
        assert any(time(15, 15) <= t <= time(15, 25) for t in ets)
        assert sum(time(8, 0) <= t < time(9, 27) for t in ets) >= 2      # ...and >= 2 OPG chances before 09:27
    assert wf["env"]["TRADING_MODE"] == "paper" and wf["env"]["SLOT"] == "slot4"
    job = wf["jobs"]["lab"]
    assert set(job["env"]) == {"ALPACA_PAPER4_API_KEY", "ALPACA_PAPER4_SECRET_KEY"}
    for other in ("ALPACA_API_KEY }}", "ALPACA_PAPER2", "ALPACA_PAPER3"):
        assert other not in text
    steps = job["steps"]
    assert steps[0]["id"] == "keys" and all("steps.keys.outputs.run == 'true'" in s.get("if", "") for s in steps[1:])
    run = " ".join(s.get("run", "") for s in steps)
    assert "alpha_bot.execution.daylab run --slot \"$SLOT\"" in run and "git add -A state/slot4 reports/slot4" in run
    assert wf[True]["workflow_dispatch"]["inputs"]["execute"]["default"] is False
    assert "slot4" not in (REPO / ".github" / "workflows" / "paper-trade.yml").read_text()


# ====================================================================== data adapter (offline)
class _Resp:
    def __init__(self, j):
        self.j, self.status_code = j, 200

    def raise_for_status(self):
        pass

    def json(self):
        return self.j


class _Http:
    def __init__(self, pages):
        self.pages, self.calls = list(pages), []

    def get(self, url, headers, params, timeout):
        self.calls.append(dict(params))
        return _Resp(self.pages.pop(0))


def _bar(t: datetime, c: float) -> dict:
    return {"t": t.astimezone(UTC).isoformat().replace("+00:00", "Z"), "o": c, "h": c, "l": c, "c": c, "v": 1}


def test_lab_data_fetches_iex_windows_paginates_and_caches_complete_months(tmp_path):
    from types import SimpleNamespace

    from alpha_bot.data.daylab_data import AlpacaLabData

    s1, s2 = sess(date(2026, 9, 30)), sess(date(2026, 10, 30))
    p1 = {"bars": {"QQQ": [_bar(ny(s1.date, 10, 0), 1.0), _bar(ny(s1.date, 15, 1), 2.0)]}, "next_page_token": "x"}
    p2 = {"bars": {"QQQ": [_bar(ny(s1.date, 15, 59), 3.0)]}, "next_page_token": None}
    p3 = {"bars": {"QQQ": [_bar(ny(s2.date, 15, 30), 4.0), _bar(ny(s2.date, 15, 50), 5.0)]}, "next_page_token": None}
    http = _Http([p1, p2, p3])
    d = AlpacaLabData(SimpleNamespace(api_key="k", secret_key="s"), cache_dir=tmp_path, session=http, log=None,
                      now=lambda: ny(s2.date, 15, 40))
    d.limiter.min_interval = 0
    df = d.window_bars("QQQ", [s1, s2], 75, ny(s2.date, 15, 40), "iex")
    assert list(df["close"]) == [2.0, 3.0, 4.0]          # 10:00 is outside the window, 15:50 after `until`
    assert all(c["feed"] == "iex" and c["adjustment"] == "raw" and c["timeframe"] == "1Min" for c in http.calls)
    assert http.calls[1]["page_token"] == "x"
    assert (tmp_path / "QQQ_iex_2026-09.pkl").exists() and not (tmp_path / "QQQ_iex_2026-10.pkl").exists()
    http.pages = [p3]
    again = d.window_bars("QQQ", [s1, s2], 75, ny(s2.date, 15, 40), "iex")
    assert list(again["close"]) == [2.0, 3.0, 4.0] and len(http.calls) == 4    # September came from the cache


def test_lab_data_auction_bars_are_raw_sip_daily_and_15_minutes_old(tmp_path):
    from types import SimpleNamespace

    from alpha_bot.data.daylab_data import AlpacaLabData

    http = _Http([{"bars": {"QQQ": [{"t": "2026-11-03T05:00:00Z", "o": 99.0, "h": 1, "l": 1, "c": 100.0, "v": 1}]},
                   "next_page_token": None}])
    d = AlpacaLabData(SimpleNamespace(api_key="k", secret_key="s"), cache_dir=tmp_path, session=http, log=None,
                      now=lambda: ny(EST_DAY, 17, 30))
    d.limiter.min_interval = 0
    got = d.auction_bars(["QQQ"], EST_DAY, EST_DAY)
    c = http.calls[0]
    assert (c["feed"], c["adjustment"], c["timeframe"]) == ("sip", "raw", "1Day")
    assert datetime.fromisoformat(c["end"]) <= ny(EST_DAY, 17, 14)
    row = got["QQQ"].loc[pd.Timestamp(EST_DAY)]
    assert (row["open"], row["close"]) == (99.0, 100.0)
