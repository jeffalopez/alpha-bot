"""Cross-source price validation (data/crosscheck.py) and the monitor's LOG-tier check (monitor/crosscheck.py)."""
from __future__ import annotations

import csv
import json
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from test_execution import world  # noqa: F401 - pytest fixture re-used
from test_monitor import RootSim

from alpha_bot.data.crosscheck import (
    YahooRecent,
    classify_returns,
    level_divergences,
    missing_days,
    parse_yahoo_recent,
    return_divergences,
    symbol_report,
    today_check,
    window_check,
)
from alpha_bot.monitor import crosscheck as xc
from alpha_bot.monitor.run import MonitorConfig, run_monitor
from alpha_bot.monitor.tiers import LOG

NY = ZoneInfo("America/New_York")
IDX = pd.bdate_range("2019-01-02", periods=60)


def _walk(seed=0, n=60, start=100.0):
    r = np.random.default_rng(seed).normal(0, 0.003, n)
    return pd.Series(start * np.cumprod(1 + r), index=IDX[:n])


# ============================================================ pure comparisons
def test_identical_series_have_no_flags():
    y = _walk()
    rep = symbol_report("X", y * 1.7, y)           # different adjustment base, same returns
    assert rep.summary["status"] == "ok" and rep.summary["return_flags"] == 0 and len(rep.flags) == 0
    assert abs(rep.summary["cagr_diff_bp"]) < 1e-6


def test_bad_print_is_two_return_flags_and_one_close_flag():
    """EWA-style: one bad close (+10% then back) → two return flags attributed to the close mismatch."""
    y = _walk()
    a = y.copy()
    d = IDX[30]
    a[d] *= 1.10
    rd = return_divergences(a, y)
    assert list(rd.index) == [IDX[30], IDX[31]]
    ld = level_divergences(a, y)
    assert list(ld.index) == [d] and abs(ld["rel"].iloc[0] - 0.10) < 0.01
    causes = classify_returns(rd, ld, IDX)
    assert set(causes) == {"close_mismatch"}


def test_missed_spinoff_is_a_permanent_step_not_a_close_flag():
    """XLF-style: Alpaca's adjusted series drops 17.8% on the ex-date and never comes back; Yahoo is smooth."""
    y = _walk()
    a = y.copy()
    a.iloc[25:] *= 1 - 0.178
    rep = symbol_report("XLF", a, y, y_yields=pd.Series({IDX[25]: 0.178}))
    f = rep.flags
    ret = f[f.kind == "return"]
    assert list(ret.index) == [IDX[25]] and ret["cause"].iloc[0] == "distribution"
    assert rep.summary["cagr_diff_bp"] < -1000


def test_missing_days_both_ways_inside_overlap_only():
    a = IDX.delete([5, 6])
    b = IDX.delete([10])
    miss_a, miss_b = missing_days(a, b)
    assert list(miss_a) == [IDX[5], IDX[6]] and list(miss_b) == [IDX[10]]
    # outside the overlap never counts
    miss_a, miss_b = missing_days(IDX[:20], IDX[10:])
    assert len(miss_a) == 0 and len(miss_b) == 0


def test_distribution_check_finds_dividend_alpaca_skipped():
    """Alpaca's adjusted/raw factor has no step on a Yahoo ex-date → reported missing."""
    raw = _walk(1)
    raw.iloc[40:] *= 0.99                        # 1% dividend drop in the raw price
    adj_ok = raw.copy()
    adj_ok.iloc[:40] *= 0.99                     # Yahoo-style adjustment (smooth)
    alp_adj = raw.copy()                         # Alpaca forgot to adjust: adj == raw
    bars = lambda c: pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1e6})  # noqa: E731
    yields = pd.Series({IDX[40]: 0.01})
    rep = symbol_report("SPY", alp_adj, adj_ok, a_raw=bars(raw), a_adj_bars=bars(alp_adj), y_yields=yields)
    assert rep.summary["dist_missing"] == 1
    assert rep.distributions[0]["status"] == "missing_patched"
    ret = rep.flags[rep.flags.kind == "return"]
    assert list(ret.index) == [IDX[40]] and ret["cause"].iloc[0] == "distribution"


def test_parse_yahoo_recent_fixture():
    ts = [int(pd.Timestamp(f"2026-10-{d} 13:30", tz="UTC").timestamp()) for d in (28, 29, 30)]
    res = {"meta": {"exchangeTimezoneName": "America/New_York"}, "timestamp": ts,
           "indicators": {"quote": [{"close": [10.0, None, 10.5]}], "adjclose": [{"adjclose": [9.9, None, 10.5]}]}}
    df = parse_yahoo_recent(res)
    assert list(df.index) == [pd.Timestamp("2026-10-28"), pd.Timestamp("2026-10-30")]
    assert df.loc["2026-10-28", "adjclose"] == 9.9


def _frame(closes, days, adj=None):
    df = pd.DataFrame({"close": closes}, index=pd.DatetimeIndex(days))
    if adj is not None:
        df["adjclose"] = adj
    return df


def test_today_check_statuses():
    days = ["2026-10-29", "2026-10-30"]
    alp = {"OK": _frame([100, 101], days), "BAD": _frame([100, 103], days), "DIV": _frame([99, 100], days),
           "NOA": _frame([100], days[:1])}
    yh = {"OK": _frame([100, 101.2], days, [100, 101.2]), "BAD": _frame([100, 101], days, [100, 101]),
          "DIV": _frame([100, 100], days, [99, 100]),          # Yahoo adjclose agrees: ok
          "NOA": _frame([100, 100], days, [100, 100])}
    rows = {r["symbol"]: r for r in today_check("2026-10-30", alp, yh, {"ERR": "HTTPError"})}
    assert rows["OK"]["status"] == "ok" and abs(rows["OK"]["close_diff"]) < 0.005
    assert rows["BAD"]["status"] == "diverged" and "close +1.98%" in rows["BAD"]["note"]
    assert rows["DIV"]["status"] == "ok"
    assert rows["NOA"]["status"] == "missing_alpaca"
    assert rows["ERR"]["status"] == "no_yahoo" and rows["ERR"]["note"] == "HTTPError"
    # missed dividend: same close, different adjusted return
    yh["DIV"] = _frame([100, 100], days, [98, 100])
    r = {x["symbol"]: x for x in today_check("2026-10-30", alp, yh)}["DIV"]
    assert r["status"] == "diverged" and "ret" in r["note"]
    w = window_check({"OK": alp["OK"]}, {"OK": yh["OK"]}, days)
    assert [x["day"] for x in w] == days


class _FakeYahoo:
    def __init__(self, frames, errors=None):
        self.frames, self.errors, self.calls = frames, errors or {}, []

    def fetch(self, symbols, range_="1mo", budget_s=15.0):
        self.calls.append((tuple(symbols), budget_s))
        return {s: f for s, f in self.frames.items() if s in symbols}, dict(self.errors)


def test_yahoo_recent_budget_skips_slow_symbols():
    import time as _t

    class Slow(YahooRecent):
        def one(self, symbol, range_="1mo"):
            if symbol == "SLOW":
                _t.sleep(2)
            if symbol == "BAD":
                raise ValueError("no data")
            return _frame([1.0], ["2026-10-30"], [1.0])

    t0 = _t.monotonic()
    got, err = Slow(session=object(), workers=4).fetch(["A", "BAD", "SLOW"], budget_s=0.5)
    assert _t.monotonic() - t0 < 1.5
    assert set(got) == {"A"} and err["SLOW"] == "skipped: time budget" and "no data" in err["BAD"]


# ============================================================ monitor check
def test_run_crosscheck_never_raises_and_findings():
    class Boom:
        def daily_bars(self, *a, **k):
            raise RuntimeError("alpaca down")

    res = xc.run_crosscheck(["SPY"], Boom(), date(2026, 10, 30), yahoo=_FakeYahoo({}))
    assert "alpaca" in res["errors"] and res["rows"] == []
    assert xc.findings_from(res) == ([], False)        # nothing evaluated: neither opens nor clears
    # Yahoo down for every symbol: not evaluated, no alert
    res = {"rows": [{"symbol": "SPY", "status": "no_yahoo"}]}
    assert xc.findings_from(res) == ([], False)
    res = {"rows": [{"symbol": "SPY", "status": "ok"}, {"symbol": "X", "status": "diverged", "note": "close +2%"}]}
    f, ev = xc.findings_from(res)
    assert ev and f[0].tier == LOG and f[0].check == "data_crosscheck" and "X diverged" in f[0].detail


def test_append_csv_replaces_same_day_rows(tmp_path):
    p = tmp_path / "x.csv"
    xc.append_csv(p, [{"day": "2026-10-30", "symbol": "SPY", "status": "diverged"}])
    xc.append_csv(p, [{"day": "2026-10-30", "symbol": "SPY", "status": "ok"},
                      {"day": "2026-10-30", "symbol": "BIL", "status": "ok"}])
    rows = list(csv.DictReader(p.open()))
    assert [(r["symbol"], r["status"]) for r in rows] == [("SPY", "ok"), ("BIL", "ok")]
    lines = xc.weekly_section(p, date(2026, 10, 26), date(2026, 10, 30))
    assert "2 symbol-days checked, 0 disagreed" in "\n".join(lines)


def test_monitor_records_divergence_as_log_and_weekly(world, tmp_path):  # noqa: F811
    sim = RootSim(world, tmp_path)                                  # buy_and_hold SPY
    d = date(2026, 11, 6)                                           # a Friday: weekly digest too
    sim.run(d)
    sim.trade_day(d)
    spy = sim.bars["SPY"]["close"].loc[:pd.Timestamp(d)].iloc[-5:]
    good = pd.DataFrame({"close": spy, "adjclose": spy})
    bad = good * 1.0
    bad.iloc[-1] *= 1.02

    def mon(yahoo, write=True):
        sim.broker.now = datetime.combine(d, time(17, 0), NY)
        cfg = MonitorConfig(root=tmp_path, strategy=sim.strategy, today=d, wait_s=0.0, crosscheck=True, write=write)
        return run_monitor(cfg, sim.broker, sim.data, yahoo=yahoo)

    out = mon(_FakeYahoo({"SPY": bad}))
    f = [x for x in out["findings"] if x.check == "data_crosscheck"]
    assert f and f[0].tier == LOG
    assert "data_crosscheck" in out["health"]["open_alerts"]
    assert not (tmp_path / "state" / "paper" / "HALT_SAFE").exists()
    assert not (tmp_path / "state" / "paper" / "DEGRADE").exists()
    rows = list(csv.DictReader((tmp_path / "reports" / "monitor" / "crosscheck.csv").open()))
    assert rows[0]["symbol"] == "SPY" and rows[0]["status"] == "diverged"
    assert "Data cross-check (Alpaca vs Yahoo" in out["weekly"] and "SPY: diverged" in out["weekly"]
    alert = json.loads((tmp_path / "alerts" / "open" / "data_crosscheck.json").read_text())
    assert alert["title"].startswith("A held symbol's close")
    # next clean check on a later session resolves it (LOG clears after 1)
    out = mon(_FakeYahoo({"SPY": good}))
    rows = list(csv.DictReader((tmp_path / "reports" / "monitor" / "crosscheck.csv").open()))
    assert len(rows) == 1 and rows[0]["status"] == "ok"           # same-day re-run replaced, not duplicated


def test_monitor_crosscheck_off_by_default_makes_no_calls(world, tmp_path):  # noqa: F811
    sim = RootSim(world, tmp_path)
    d = date(2026, 11, 2)
    sim.run(d)
    sim.trade_day(d)
    sim.broker.now = datetime.combine(d, time(17, 0), NY)
    y = _FakeYahoo({})
    run_monitor(MonitorConfig(root=tmp_path, strategy=sim.strategy, today=d, wait_s=0.0), sim.broker, sim.data,
                yahoo=y)
    assert y.calls == [] and not (tmp_path / "reports" / "monitor" / "crosscheck.csv").exists()
