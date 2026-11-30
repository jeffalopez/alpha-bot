"""23/5 daily-bar guard: data/session_bars.py (trade-tape open + fix path) and monitor/bar_guard.py (LOG check)."""
from __future__ import annotations

import csv
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pandas as pd
import pytest
from test_execution import world  # noqa: F401 - pytest fixture re-used
from test_monitor import RootSim

from alpha_bot.data import session_bars as sb
from alpha_bot.monitor import bar_guard as bg
from alpha_bot.monitor.run import MonitorConfig, run_monitor
from alpha_bot.monitor.tiers import LOG

NY = ZoneInfo("America/New_York")
D1, D2 = date(2026, 12, 7), date(2026, 12, 8)


def _t(day: date, hh: int, mm: int, ss: float) -> str:
    sec = int(ss)
    us = int(round((ss - sec) * 1e6))
    return pd.Timestamp(datetime.combine(day, time(hh, mm, sec, us), NY)).tz_convert("UTC").isoformat()


def tape(day: date, open_px: float, night: float | None = None) -> list[dict]:
    """Fixture modelled on MSFT 2026-11-24: T-flagged prints in the first ms of 09:30 (minute bars use them,
    daily bars don't), an odd lot, the Arca official-open marker (Q), then the first round-lot regular trade
    (the daily open), and the Nasdaq opening cross later. `night`: a Form T night print at 02:00."""
    out = [
        {"t": _t(day, 9, 29, 59.9), "p": open_px + 0.3, "c": ["@", "F", "T", "I"], "z": "C"},
        {"t": _t(day, 9, 30, 0.0126), "p": open_px + 0.66, "c": ["@", "T"], "z": "C"},
        {"t": _t(day, 9, 30, 0.0068), "p": open_px - 0.49, "c": ["@", "I"], "z": "C"},
        {"t": _t(day, 9, 30, 0.0302), "p": open_px + 0.05, "c": ["@", "Q"], "z": "C"},
        {"t": _t(day, 9, 30, 0.0319), "p": open_px, "c": ["@"], "z": "C"},
        {"t": _t(day, 9, 30, 1.607), "p": open_px + 0.04, "c": ["@", "O", "X"], "z": "C"},
    ]
    if night is not None:
        out.insert(0, {"t": _t(day, 2, 0, 0.0), "p": night, "c": ["@", "T"], "z": "C"})
    return out


def bar(open_px: float) -> pd.Series:
    return pd.Series({"open": open_px, "high": open_px * 1.01, "low": open_px * 0.97, "close": open_px, "volume": 1e6})


# ============================================================ pure comparison
def test_condition_rules_follow_alpacas_daily_table():
    assert sb.qualifies_open(["@"]) and sb.qualifies_open([" "], "A") and sb.qualifies_open(["@", "F", "O", "X"])
    for c in ("T", "U", "I", "Q", "M", "Z", "4", "P", "7", "H", "W"):
        assert not sb.qualifies_open(["@", c]), c
    assert not sb.qualifies_open(["B"], "A") and sb.qualifies_open(["B"], "C")   # average price vs bunched


def test_reference_open_is_first_regular_trade_not_minute_open():
    ref = sb.reference_open(tape(D1, 100.0, night=97.0), D1)
    assert ref["price"] == 100.0 and ref["ts"].startswith("09:30:00.0319")
    assert sb.reference_open([], D1) is None


def test_clean_bar_is_ok():
    r = sb.compare(D1, "SPY", bar(100.0), sb.reference_open(tape(D1, 100.0, night=97.0), D1))
    assert r["status"] == "ok" and r["open_diff_bps"] == 0.0 and r["note"] == ""


def test_night_print_in_open_is_flagged():
    r = sb.compare(D1, "SPY", bar(97.0), sb.reference_open(tape(D1, 100.0, night=97.0), D1))
    assert r["status"] == "open_mismatch" and r["open_diff_bps"] == pytest.approx(-300.0)


def test_half_bp_tolerance_and_missing_sources_are_not_mismatches():
    ref = sb.reference_open(tape(D1, 100.0), D1)
    assert sb.compare(D1, "SPY", bar(100.004), ref)["status"] == "ok"
    assert sb.compare(D1, "SPY", bar(100.01), ref)["status"] == "open_mismatch"
    assert sb.compare(D1, "SPY", None, ref)["status"] == "missing_daily"
    assert sb.compare(D1, "SPY", bar(100.0), None)["status"] == "missing_reference"


def test_fetch_widens_window_only_for_quiet_symbols():
    calls = []

    def fetch(syms, lo, hi):
        calls.append((tuple(syms), (hi - lo).total_seconds()))
        if (hi - lo).total_seconds() <= 2:
            return {"SPY": tape(D1, 100.0)}
        return {"QUIET": [{"t": _t(D1, 9, 31, 5.0), "p": 20.0, "c": ["@"], "z": "B"}]}

    refs = sb.fetch_reference_opens(fetch, ["SPY", "QUIET", "NONE"], D1)
    assert refs["SPY"]["price"] == 100.0 and refs["QUIET"]["price"] == 20.0 and "NONE" not in refs
    assert [c[0] for c in calls] == [("NONE", "QUIET", "SPY"), ("NONE", "QUIET"), ("NONE",)]


def test_systematic_needs_several_rows_over_several_sessions():
    one = [{"day": str(D1), "status": "open_mismatch"}] * 3
    assert not sb.systematic(one)
    assert sb.systematic(one + [{"day": str(D2), "status": "open_mismatch"}])


# ============================================================ fix path (flag, default off)
def test_flag_defaults_to_todays_behaviour(monkeypatch):
    monkeypatch.delenv(sb.FLAG_ENV, raising=False)
    assert sb.daily_open_source() == "bar"
    monkeypatch.setenv(sb.FLAG_ENV, "regular")
    assert sb.daily_open_source() == "regular"


def _bars(o1: float, o2: float, scale: float = 1.0) -> dict[str, pd.DataFrame]:
    idx = pd.DatetimeIndex([pd.Timestamp(D1), pd.Timestamp(D2)])
    return {"SPY": pd.DataFrame({"open": [o1, o2], "high": [101.0, 102.0], "low": [96.5, 100.0],
                                 "close": [100.5, 101.5], "volume": [1.0, 1.0]}, index=idx) * scale}


def test_apply_regular_opens_replaces_only_known_opens():
    bars = _bars(97.0, 101.0)

    def fetch(syms, lo, hi):
        return {"SPY": tape(D1, 100.0, night=97.0)} if lo.date() == D1 else {}

    out, patches = sb.apply_regular_opens(bars, sb.regular_opens(fetch, ["SPY"], [D1, D2]))
    assert patches == [{"symbol": "SPY", "day": str(D1), "old_open": 97.0, "new_open": 100.0}]
    assert out["SPY"].loc[pd.Timestamp(D1), "open"] == 100.0 and out["SPY"].loc[pd.Timestamp(D2), "open"] == 101.0
    assert bars["SPY"].loc[pd.Timestamp(D1), "open"] == 97.0             # input untouched


def test_live_data_flag_off_makes_no_trade_calls_and_on_rescales_adjusted(monkeypatch):
    from alpha_bot.data.live import AlpacaLiveData

    monkeypatch.delenv(sb.FLAG_ENV, raising=False)
    d = AlpacaLiveData.__new__(AlpacaLiveData)
    d.log = lambda _m: None
    d.trades = lambda *a, **k: (_ for _ in ()).throw(AssertionError("no trade calls when the flag is off"))
    raw = _bars(97.0, 101.0)
    adj = _bars(97.0, 101.0, scale=0.5)                                   # e.g. a later 2-for-1 split
    d._daily_bars = lambda syms, s, e, a="all": raw if a == "raw" else adj
    assert d.daily_bars(["SPY"], D1, D2, "all") is adj
    monkeypatch.setenv(sb.FLAG_ENV, "regular")
    d.trades = lambda syms, lo, hi: {"SPY": tape(lo.date(), 100.0, night=97.0)}
    out = d.daily_bars(["SPY"], D1, D2, "all")
    assert out["SPY"].loc[pd.Timestamp(D1), "open"] == pytest.approx(50.0)
    assert d.daily_bars(["SPY"], D1, D2, "raw")["SPY"].loc[pd.Timestamp(D1), "open"] == 100.0
    old = {"SPY": raw["SPY"].set_axis([pd.Timestamp(date(2026, 11, 27)), pd.Timestamp(date(2026, 11, 30))])}
    d._daily_bars = lambda *a, **k: old                                   # before the 23/5 launch: untouched
    assert d.daily_bars(["SPY"], date(2026, 11, 27), date(2026, 11, 30), "raw") is old


# ============================================================ monitor check
class FakeData:
    def __init__(self, night_open: dict[str, float] | None = None, fail_trades: bool = False,
                 days: tuple[date, ...] = (D1, D2)):
        self.night_open = night_open or {}
        self.fail = fail_trades
        self.days = days
        self.calls: list[str] = []

    def trades(self, symbols, lo, hi):
        self.calls.append("trades")
        if self.fail:
            raise ConnectionError("down")
        return {s: tape(lo.date(), 100.0) for s in symbols}

    def daily_bars(self, symbols, start, end, adjustment="all"):
        self.calls.append(f"daily:{adjustment}")
        return {s: pd.DataFrame({pd.Timestamp(d): bar(self.night_open.get(s, 100.0)) for d in self.days}).T
                for s in symbols}


def test_guard_is_inactive_before_launch():
    data = FakeData()
    res = bg.run_bar_guard(["XLE"], data, date(2026, 12, 4), [date(2026, 12, 3), date(2026, 12, 4)])
    assert res["skipped"] and data.calls == []


def test_guard_clean_and_contaminated():
    data = FakeData()
    res = bg.run_bar_guard(["XLE"], data, D2, [D1, D2])
    assert {r["status"] for r in res["rows"]} == {"ok"} and len(res["rows"]) == 10    # 5 symbols x 2 sessions
    assert data.calls[0] == "daily:raw"
    assert bg.findings_from(res) == ([], True)
    res = bg.run_bar_guard([], FakeData({"SPY": 97.0}), D2, [D1, D2])
    f, ev = bg.findings_from(res)
    assert ev and f[0].tier == LOG and f[0].check == bg.CHECK and "SYSTEMATIC" not in f[0].detail
    hist = [{"day": "2026-12-04", "symbol": "QQQ", "status": "open_mismatch"}]
    f, _ = bg.findings_from(res, hist)
    assert "SYSTEMATIC" in f[0].detail


def test_guard_never_raises_and_outage_is_not_evaluated():
    res = bg.run_bar_guard([], FakeData(fail_trades=True), D2, [D1, D2])
    assert res["errors"] and res["rows"] == []
    assert bg.findings_from(res) == ([], False)


def test_csv_rerun_replaces_rows(tmp_path):
    p = tmp_path / "bar_guard.csv"
    rows = bg.run_bar_guard([], FakeData(), D2, [D1, D2])["rows"]
    bg.append_csv(p, rows)
    bg.append_csv(p, rows)
    got = list(csv.DictReader(p.open()))
    assert len(got) == 8 and got[0]["status"] == "ok"


class _WithTrades:
    def __init__(self, inner, fake: FakeData):
        self.inner, self.fake = inner, fake

    def __getattr__(self, k):
        return getattr(self.inner, k)

    def trades(self, *a, **k):
        return self.fake.trades(*a, **k)

    def daily_bars(self, symbols, start, end, adjustment="all"):
        if adjustment == "raw":
            return self.fake.daily_bars(symbols, start, end, adjustment)
        return self.inner.daily_bars(symbols, start, end, adjustment)


def test_monitor_opens_log_alert_and_never_halts(world, tmp_path, monkeypatch):  # noqa: F811
    sim = RootSim(world, tmp_path)
    d0, d = date(2026, 11, 2), date(2026, 11, 3)
    for day in (d0, d):
        sim.run(day)
        sim.trade_day(day)
    monkeypatch.setattr(sb, "NIGHT_SESSION_START", d0)
    sim.broker.now = datetime.combine(d, time(17, 0), NY)
    cfg = MonitorConfig(root=tmp_path, strategy=sim.strategy, today=d, wait_s=0.0, bar_guard=True)
    out = run_monitor(cfg, sim.broker, _WithTrades(sim.data, FakeData({"SPY": 97.0}, days=(d0, d))))
    f = [x for x in out["findings"] if x.check == bg.CHECK]
    assert f and f[0].tier == LOG
    assert not (tmp_path / "state" / "paper" / "HALT_SAFE").exists()
    assert not (tmp_path / "state" / "paper" / "DEGRADE").exists()
    rows = list(csv.DictReader((tmp_path / "reports" / "monitor" / bg.CSV_NAME).open()))
    assert {r["status"] for r in rows if r["symbol"] == "SPY"} == {"open_mismatch"}
    assert {r["status"] for r in rows if r["symbol"] != "SPY"} == {"ok"}


def test_monitor_guard_off_by_default(world, tmp_path, monkeypatch):  # noqa: F811
    sim = RootSim(world, tmp_path)
    d = date(2026, 11, 3)
    sim.run(d)
    sim.trade_day(d)
    monkeypatch.setattr(sb, "NIGHT_SESSION_START", date(2026, 11, 2))
    sim.broker.now = datetime.combine(d, time(17, 0), NY)
    fake = FakeData()
    run_monitor(MonitorConfig(root=tmp_path, strategy=sim.strategy, today=d, wait_s=0.0), sim.broker,
                _WithTrades(sim.data, fake))
    assert "trades" not in fake.calls and not (tmp_path / "reports" / "monitor" / bg.CSV_NAME).exists()
