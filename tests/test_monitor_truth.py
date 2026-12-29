"""Year-end review 2026-12-29 (chaos simulation): the monitor and the weekly page must not claim what isn't so.
Reporting only: nothing here places or clears a hold (that part: tests/test_monitor_equity_check.py)."""
from __future__ import annotations

import json
from datetime import date

import numpy as np
import pandas as pd
import pytest

from alpha_bot.monitor import drift, heartbeat
from alpha_bot.monitor.digest import render_weekly, trades_in
from alpha_bot.monitor.records import PaperRecords, sessions

FRI = date(2026, 12, 18)
MON = date(2026, 12, 14)


def _rec(state=None, reports=None) -> PaperRecords:
    return PaperRecords(None, "core_growth", state or {}, reports or {}, [], [], "slot5", [])


def _weekly(rec, selftest=None, alerts=(), equity=None, spy=None) -> str:
    days, _ = sessions(MON, FRI)
    return render_weekly(rec, FRI, days, health={"health": "yellow", "open_alerts_detail": list(alerts),
                                                 "selftest": selftest or {}},
                         equity=equity if equity is not None else pd.Series(dtype=float),
                         spy=spy if spy is not None else pd.Series(dtype=float), holdings=None, cash=None,
                         total_equity=None, holdings_asof="n/a", metrics={}, resolved=[])


def test_weekly_trades_show_the_shares_that_filled_not_only_the_mornings_leg():
    # slot5, week of 2026-12-21 as published: "Bought 12 shares of SPY (about $8,744, filled $82,211)"
    reports = {str(MON): {"status": "ok", "trade_reason": "rebalance_day", "orders": [
        {"symbol": "SPY", "side": "buy", "qty": 12, "est_notional": 8_744.0, "status": "submitted"}]}}
    fills = [{"fill_date": str(MON), "symbol": "SPY", "side": "buy", "qty": 113, "notional": 82_211.0},
             {"fill_date": str(MON), "symbol": "BIL", "side": "sell", "qty": 5, "notional": 457.0}]
    rec = _rec({"shadow_fills": fills}, reports)
    legs = {g["symbol"]: g for g in trades_in(rec, MON, FRI)[0]["legs"]}
    assert legs["SPY"]["filled_qty"] == 113 and legs["BIL"]["filled_qty"] == 5     # BIL: only the later pass traded it
    md = _weekly(rec)
    assert "Bought 113 shares of SPY for $82,211" in md and "Bought 12 shares" not in md


def test_weekly_trades_say_so_when_an_order_did_not_fill():
    reports = {str(MON): {"trade_reason": "rebalance_day", "orders": [
        {"symbol": "SPY", "side": "buy", "qty": 12, "est_notional": 8_744.0, "status": "submitted"},
        {"symbol": "BIL", "side": "sell", "qty": 5, "est_notional": 457.0, "status": "submitted"}]}}
    fills = [{"fill_date": str(MON), "symbol": "BIL", "side": "sell", "qty": 5, "notional": 457.0}]
    rec = _rec({"shadow_fills": fills}, reports)
    assert "Buy order for 12 shares of SPY did not fill" in _weekly(rec)


@pytest.mark.parametrize("st,alerts,want,never", [
    ({"tests_rc": 124, "dryrun_rc": 0, "incomplete": True}, [], "did not finish", "FAILED"),
    ({"tests_rc": 1, "dryrun_rc": 0, "failed_other": ["tests/test_after_tax.py::t"]}, [], "outside the trading code",
     "FAILED"),
    ({"tests_rc": 0}, [], "tests passed; the rest was not run", "FAILED"),
    ({"tests_rc": 1, "dryrun_rc": 0}, ["selftest_tests"], "FAILED (new trades are skipped", "passed"),
    ({"tests_rc": 0, "dryrun_rc": 0}, [], "passed", "FAILED")])
def test_weekly_self_test_line_says_failed_only_when_it_holds_trading(st, alerts, want, never):
    a = [{"id": i, "tier": "DEGRADE", "title": i, "first_seen": str(FRI)} for i in alerts]
    line = next(x for x in _weekly(_rec(), st, a).splitlines() if "Nightly self-test" in x)
    assert want in line and never not in line


def test_weekly_rows_end_on_the_same_day():
    rec = _rec({"start": {"session": "2026-12-11", "equity": 100.0}})
    eq = pd.Series({pd.Timestamp("2026-12-11"): 100.0, pd.Timestamp("2026-12-17"): 101.0, pd.Timestamp(FRI): 105.0})
    spy = pd.Series({pd.Timestamp("2026-12-11"): 10.0, pd.Timestamp("2026-12-17"): 10.2})
    md = _weekly(rec, equity=eq, spy=spy)
    assert "| The bot | +1.00% | +1.00% |" in md and "| S&P 500 (SPY) | +2.00% | +2.00% |" in md
    assert "_Bot figures through 2026-12-17, S&P 500 through 2026-12-17._" in md


def test_weekly_rows_start_on_the_same_day_when_the_bots_friday_row_is_missing():
    rec = _rec({"start": {"session": "2026-12-04", "equity": 100.0}})
    days, _ = sessions(date(2026, 12, 4), FRI)
    eq = pd.Series({pd.Timestamp("2026-12-04"): 100.0, pd.Timestamp("2026-12-10"): 90.0, pd.Timestamp(FRI): 99.0})
    spy = pd.Series({pd.Timestamp("2026-12-04"): 10.0, pd.Timestamp("2026-12-10"): 8.0,      # 12-11 is a big up day
                     pd.Timestamp("2026-12-11"): 9.0, pd.Timestamp(FRI): 9.0})
    md = render_weekly(rec, FRI, days, health={"health": "green"}, equity=eq, spy=spy, holdings=None, cash=None,
                       total_equity=None, holdings_asof="n/a", metrics={}, resolved=[])
    assert "| The bot | +10.00% | -1.00% |" in md and "| S&P 500 (SPY) | +12.50% | -10.00% |" in md
    assert "2026-12-11 close was not recorded" in md and "starts at the 2026-12-10 close" in md


# ---------------------------------------------------------------------- post-open pass
def test_a_post_open_pass_that_never_ran_is_reported_only_when_orders_are_left():
    st = {"last_target": {"fill_date": str(FRI), "reason": "rebalance_day", "postopen": {"status": "due"}}}
    left = [{"status": "expired"}, {"status": "filled"}]
    f = heartbeat.postopen_finding(_rec(st), FRI, left)
    assert f.check == "postopen_missed" and f.tier == "LOG" and "1 of 2" in f.detail
    assert heartbeat.postopen_finding(_rec(st), FRI, [{"status": "filled"}]) is None
    st["last_target"]["postopen"]["status"] = "submitted"
    assert heartbeat.postopen_finding(_rec(st), FRI, left) is None


# ---------------------------------------------------------------------- exposure drift
def test_the_backtests_own_windows_often_look_like_exposure_drift_and_the_alert_still_fires():
    """window_share is context only: the LOG alert keeps firing on p alone. Gating it on the share would make the alert
    rarer and loosen go-live gate G4 (weekly green), and go-live gates may only get stricter (owner, 2026-12-29)."""
    ref = drift.load_reference("spy_voltarget")["spy_exposure_daily"]
    n, ks, rare = 40, 0, 0
    starts = range(0, len(ref) - n, 40)
    hit = None
    for i in starts:
        d, p = drift.ks_2samp(ref[i:i + n], ref)
        ks += p < 0.001
        share = drift.window_share(ref, n, d)
        rare += p < 0.001 and share < 0.01
        if p < 0.001 and share >= 0.01 and hit is None:
            hit = i
    assert ks > 0.7 * len(starts)          # the KS rule alarms on most of the reference itself (reviewer's claim)
    assert rare <= 1
    d, _ = drift.ks_2samp(np.full(n, 0.05), ref)
    assert drift.window_share(ref, n, d) < 0.01                             # a book stuck near zero stands out
    # a window the share would have excused still raises the alert, with the share in its text and metrics
    assert hit is not None
    reports = {str(date(2020, 1, 1) + pd.Timedelta(days=j)): {"positions": {"SPY": {"weight": float(w)}}}
               for j, w in enumerate(ref[hit:hit + n])}
    rec = PaperRecords(None, "spy_voltarget", {}, reports, [], [], "slot1", [])
    found, evaluated, m = drift.compute(rec)
    assert "exposure_drift" in evaluated and m["exposure"]["window_share"] >= 0.01
    f = [x for x in found if x.check == "exposure_drift"]
    assert len(f) == 1 and f[0].tier == "LOG" and "of the backtest's own 40-day windows" in f[0].detail


def test_g6_still_counts_a_leg_the_post_open_pass_filled(tmp_path):
    """The review's patch excused opening legs the post-open pass completed. That loosens go-live gate G6, and go-live
    gates may only get stricter (owner, 2026-12-29), so it was not adopted: such a leg still needs a written cause."""
    from alpha_bot.ops import golive as g

    def leg(cid):
        return {"client_order_id": cid, "order_type": "limit", "status": "expired", "qty": 5, "filled_qty": 0}
    sd = g.SlotData(g.CANDIDATES[0], date(2026, 11, 2), "collar", reports={"2026-11-03": {
        "previous_orders": [leg("a"), leg("b")], "reconciliation": {"superseded_by_postopen": ["a"]}}})
    ev = g.g6(sd, tmp_path, "").evidence
    assert "missed limit fills 2 (2 unexplained)" in ev, json.dumps(ev)
