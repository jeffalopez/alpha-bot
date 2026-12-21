"""Chaos drills for the monitor (monitor/run.py, monitor/combined.py) and the engine's clock handling:
missing slot dir, truncated / garbage JSON, undecodable runs.log, clock skew, Alpaca calendar down,
DST transition days, early-close days. Offline; the engine runs only against FakeBroker via LiveEngine.run.

The rule: the monitor always writes its health file (a crash leaves no health and silently ages the
alerts), a broken file becomes a finding, and a broken monitor.json never clears an existing HALT_SAFE."""
from __future__ import annotations

import json
import os
from datetime import date, datetime, time
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest

from alpha_bot.execution.base import BrokerError
from alpha_bot.execution.fake import FakeBroker, FakeData, weekday_sessions
from alpha_bot.execution.live import LiveConfig, LiveEngine
from alpha_bot.execution.slots import load_slots
from alpha_bot.monitor.combined import run_combined
from alpha_bot.monitor.flags import HALT_FILE, write_flag
from alpha_bot.monitor.run import MonitorConfig, run_monitor

NY = ZoneInfo("America/New_York")
CFG = load_slots()
FRI, MON, TUE = date(2026, 10, 30), date(2026, 11, 2), date(2026, 11, 3)
SESSIONS = weekday_sessions(date(2025, 6, 2), date(2027, 3, 31), holidays={date(2026, 11, 26)})


@pytest.fixture
def bars():
    idx = pd.DatetimeIndex(SESSIONS)
    out = {}
    for i, s in enumerate(["SPY", "AAA", "BBB"]):
        rng = np.random.default_rng(i)
        c = pd.Series([500.0, 50.0, 80.0][i] * np.cumprod(1 + 0.0003 + 0.01 * rng.standard_normal(len(idx))),
                      index=idx)
        o = c.shift(1).fillna(c.iloc[0]) * 1.001
        out[s] = pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c,
                               "volume": 1e6})
    return out


def at(d: date, hh: int, mm: int) -> datetime:
    return datetime.combine(d, time(hh, mm), NY)


def _broker(bars, before: date, **kw) -> FakeBroker:
    b = FakeBroker(cash=100_000.0, holidays={date(2026, 11, 26)}, **kw)
    b.set_close({s: float(df["close"].loc[:pd.Timestamp(before)].iloc[-1]) for s, df in bars.items()})
    return b


def _engine(broker, data, root: Path, when: datetime, slot="slot1"):
    cfg = LiveConfig(strategy="buy_and_hold", params={}, execute=True, state_dir=root / "state" / slot,
                     report_dir=root / "reports" / slot, slot=slot, retry_wait_s=0.0)
    broker.now = when
    with patch.dict(os.environ, {"ALPHA_BOT_KILL_SWITCH": ""}):
        return LiveEngine(cfg, broker, data, log=None).run()


def _monitor(root: Path, today: date, broker=None, slot="slot1", **kw):
    cfg = MonitorConfig(root=root, strategy="buy_and_hold", slot=slot, today=today, expect_from=MON, wait_s=0.0,
                        weekly="off", **kw)
    return run_monitor(cfg, broker, None)


@pytest.fixture
def traded(bars, tmp_path):
    """slot1 traded Monday (engine on FakeBroker); the monitor ran Monday evening."""
    broker, data = _broker(bars, FRI), FakeData(bars)
    rep = _engine(broker, data, tmp_path, at(MON, 8, 52))
    assert rep["status"] == "ok"
    _monitor(tmp_path, MON)
    return tmp_path


def _checks(out) -> set[str]:
    return {f.check for f in out["findings"]}


# ====================================================================== missing / corrupt files
def test_missing_slot_dir_is_a_missed_run_not_a_crash(tmp_path):
    out = _monitor(tmp_path, MON)
    assert "missed_run" in _checks(out) and out["health"]["tier"] != "HALT_SAFE"      # LOG since 2026-12-20
    assert (tmp_path / "health/slot1.json").exists() and not (tmp_path / "state/slot1/HALT_SAFE").exists()
    assert (tmp_path / "state/slot1/RESYNC").exists()


def test_missing_slot_before_its_first_session_is_quiet(tmp_path):
    out = _monitor(tmp_path, FRI)
    assert not {"missed_run", "late_run"} & _checks(out)


@pytest.mark.parametrize("payload", ['{"version": 1, "strategy": "buy_and_ho', "", "\x00\x01", "[1, 2]"])
def test_truncated_engine_state_is_a_finding_and_health_is_still_written(traded, payload):
    p = traded / "state/slot1/buy_and_hold.json"
    p.write_text(payload)
    out = _monitor(traded, TUE)
    assert "records_unreadable" in _checks(out)
    h = json.loads((traded / "health/slot1.json").read_text())
    assert h["day"] == str(TUE) and "records_unreadable" in h["open_alerts"]


def test_truncated_daily_report_is_skipped_and_runs_log_decides(traded):
    rep = traded / f"reports/slot1/{MON}.json"
    rep.write_text(rep.read_text()[:40])
    out = _monitor(traded, MON)
    assert out["health"]["day"] == str(MON) and "run_error" not in _checks(out)


def test_undecodable_runs_log_does_not_crash_the_monitor(traded):
    with (traded / "reports/slot1/runs.log").open("ab") as fh:
        fh.write(b"\xff\xfe\x00 half-written line without newl")
    out = _monitor(traded, MON)
    assert out["health"]["day"] == str(MON)
    assert "missed_run" not in _checks(out)                     # the good lines still count


def test_truncated_monitor_state_keeps_the_halt_and_is_reported(traded):
    """monitor.json is cut mid-write while HALT_SAFE is set. Starting from an empty alert book would clear
    HALT_SAFE on the next sync and resume trading without the 2 clean checks; it must hold instead."""
    sd = traded / "state/slot1"
    write_flag(sd, HALT_FILE, {"since": str(MON), "alerts": ["equity_sanity"], "set_by": "monitor"})
    (sd / "monitor.json").write_text('{"version": 1, "alerts": {"equity_sanity": {"id": "equi')
    out = _monitor(traded, TUE)
    assert (sd / HALT_FILE).exists()
    assert "equity_sanity" in out["health"]["open_alerts"] and "records_unreadable" in out["health"]["open_alerts"]
    assert json.loads((sd / "monitor.json").read_text())["version"] == 1          # rewritten, valid
    assert list(sd.glob("monitor.json.corrupt-*"))                                 # the broken copy is kept
    out2 = _monitor(traded, date(2026, 11, 4))                     # one clean day: HALT_SAFE needs two
    assert (sd / HALT_FILE).exists() and "equity_sanity" in out2["health"]["open_alerts"]


def test_combined_survives_corrupt_health_and_state_files(traded):
    (traded / "health/slot1.json").write_text('{"day": "2026-11-0')
    for s in CFG.slots.values():                     # every slot's engine state (by its configured strategy)
        p = traded / "state" / s.name / f"{s.strategy}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text('{"equity_log": {"2026-10-')
    (traded / "reports/virtual").mkdir(parents=True, exist_ok=True)
    (traded / "reports/virtual/leaderboard.json").write_text("[")
    run_combined(traded, CFG, MON, weekly="off")
    h = json.loads((traded / "health.json").read_text())
    assert h["day"] == str(MON) and h["slots"]["slot1"]["monitor_missing"]


# ====================================================================== clock skew
def test_broker_clock_wins_over_a_skewed_runner_clock(traded, bars):
    """The runner's clock is a day ahead; the broker says Monday 17:30. The monitor evaluates Monday."""
    broker = _broker(bars, MON, now=at(MON, 17, 30))
    cfg = MonitorConfig(root=traded, strategy="buy_and_hold", slot="slot1", expect_from=MON, wait_s=0.0,
                        weekly="off")
    out = run_monitor(cfg, broker, None)
    assert out["health"]["day"] == str(MON) and "missed_run" not in _checks(out)


def test_runs_log_stamped_by_a_skewed_clock_does_not_hide_the_report(traded):
    """The engine's report (named by fill date) wins over a runs.log line whose timestamp is off by a day."""
    rl = traded / "reports/slot1/runs.log"
    rl.write_text(rl.read_text().replace(f"{MON}T", f"{TUE}T"))
    out = _monitor(traded, MON)
    assert "missed_run" not in _checks(out)


def test_engine_outside_its_window_due_to_a_skewed_clock_places_nothing(bars, tmp_path):
    """Broker clock (authoritative) says 09:40, after the OPG cut: no orders, whatever the runner thinks."""
    broker, data = _broker(bars, FRI), FakeData(bars)
    rep = _engine(broker, data, tmp_path, at(MON, 9, 40))
    assert broker.submitted == [] and rep["status"] in ("noop", "aborted")


# ====================================================================== calendar API down, DST, early close
def test_calendar_api_down_monitor_uses_builtin_holidays(traded, bars):
    broker = _broker(bars, MON, now=at(date(2026, 11, 26), 17, 30))
    broker.fail["get_calendar"] = [BrokerError("503")] * 10
    out = _monitor(traded, date(2026, 11, 26), broker=broker)     # Thanksgiving: not a session
    assert out["health"]["today"]["calendar"] == "fallback" and not out["health"]["today"]["session"]
    assert "missed_run" not in _checks(out)


def test_calendar_api_down_engine_places_nothing(bars, tmp_path):
    broker, data = _broker(bars, FRI), FakeData(bars)
    broker.fail["get_calendar"] = [BrokerError("calendar 503")] * 20
    rep = _engine(broker, data, tmp_path, at(MON, 8, 52))
    assert broker.submitted == [] and rep["status"] in ("noop", "error", "aborted")


@pytest.mark.parametrize("day, prev, utc_hour", [
    (date(2026, 11, 2), date(2026, 10, 30), 13),     # first EST session after DST ends (Nov 1)
    (date(2027, 3, 15), date(2027, 3, 12), 12),      # first EDT session after DST starts (Mar 14)
])
def test_dst_transition_day_engine_window_and_monitor(bars, tmp_path, day, prev, utc_hour):
    """Cron is UTC: 12:50 UTC is 07:50 EST / 08:50 EDT, 13:50 UTC is 08:50 EST / 09:50 EDT. The engine must
    trade on the in-window trigger and no-op on the out-of-window one, by its ET clock, on the switch day."""
    broker, data = _broker(bars, prev), FakeData(bars)
    utc = ZoneInfo("UTC")
    first = datetime.combine(day, time(12, 50), utc).astimezone(NY)
    second = datetime.combine(day, time(13, 50), utc).astimezone(NY)
    in_window = [t for t in (first, second) if time(6, 0) <= t.time() < time(9, 25)]
    assert [t.astimezone(utc).hour for t in in_window][0] == 12
    if utc_hour == 13:
        assert len(in_window) == 2                                # winter: both triggers are in the window
    r1 = _engine(broker, data, tmp_path, first)
    n = len(broker.submitted)
    assert r1["status"] == "ok" and n >= 1
    r2 = _engine(broker, data, tmp_path, second)
    assert len(broker.submitted) == n and r2["status"] in ("noop", "ok")     # done already / out of window
    cfg = MonitorConfig(root=tmp_path, strategy="buy_and_hold", slot="slot1", today=day, expect_from=day,
                        wait_s=0.0, weekly="off")
    out = run_monitor(cfg, None, None)
    assert not {"missed_run", "late_run"} & _checks(out)


def test_early_close_day_engine_trades_and_monitor_is_clean(bars, tmp_path):
    d = date(2026, 11, 27)                                        # day after Thanksgiving, 13:00 close
    broker, data = _broker(bars, date(2026, 11, 25), early_closes={d: time(13, 0)}), FakeData(bars)
    rep = _engine(broker, data, tmp_path, at(d, 8, 52))
    assert rep["status"] == "ok"
    cfg = MonitorConfig(root=tmp_path, strategy="buy_and_hold", slot="slot1", today=d, expect_from=d,
                        wait_s=0.0, weekly="off")
    out = run_monitor(cfg, None, None)
    assert not {"missed_run", "late_run"} & _checks(out)
