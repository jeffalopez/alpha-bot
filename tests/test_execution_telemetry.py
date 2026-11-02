"""Execution telemetry (execution/telemetry.py): pure observation of every paper slot's orders.

Pins: orders are byte-identical with telemetry on/off (and when telemetry crashes); submission records carry
the quote / timestamps / resize reasons; the next-day join with the official open; partial and zero fills;
rerun idempotency (engine and monitor both join, one CSV row per order); missing data is graceful; the
monitor's health block, weekly section and the dashboard line.
"""
from __future__ import annotations

import json
from datetime import UTC, date, datetime, time, timedelta

import pandas as pd
import pytest
from test_execution import Sim, world  # noqa: F401 - pytest fixture re-used
from test_execution_collar import _gap, _trade
from test_monitor import RootSim

from alpha_bot.execution import telemetry as tm
from alpha_bot.execution.fake import FakeData
from alpha_bot.execution.orders_policy import OrderPolicy
from alpha_bot.monitor.run import MonitorConfig, run_monitor

NY = __import__("zoneinfo").ZoneInfo("America/New_York")
MON, TUE, WED = date(2026, 11, 2), date(2026, 11, 3), date(2026, 11, 4)
COLLAR = OrderPolicy("collar", 0.02)


class QuoteData(FakeData):
    """FakeData + `latest_quotes` (bid/ask around the prior close, 5 minutes old)."""

    def __init__(self, bars, broker, fail: bool = False):
        super().__init__(bars)
        self.broker, self.quote_fail, self.quote_calls = broker, fail, 0
        self.fixed_ts: datetime | None = None                 # deterministic quote time (state comparisons)

    def latest_quotes(self, symbols, feed="iex"):
        self.quote_calls += 1
        if self.quote_fail:
            raise RuntimeError("quote API down")
        t = self.fixed_ts or datetime.now(UTC) - timedelta(minutes=5)   # submit/ack are wall-clock (real latency)
        out = {}
        for s in symbols:
            c = float(self.bars[s]["close"].loc[:pd.Timestamp(self.broker.now.date())].iloc[-2])
            out[s] = {"bid": round(c * 0.9995, 4), "ask": round(c * 1.0005, 4), "ts": t.isoformat()}
        return out


def _sim(bars, tmp, cls=Sim, quotes=True, **kw):
    sim = cls(bars, tmp, strategy="test_monthly_alternating", symbols=["AAA", "BBB"], order_policy=COLLAR, **kw)
    if quotes:
        sim.data = QuoteData(bars, sim.broker)
    return sim


def _submitted(sim):
    return [(o.symbol, o.side.value, o.qty, o.time_in_force, o.order_type, o.limit_price, o.client_order_id)
            for o in sim.broker.submitted]


def _week(sim, days, partial=None):
    reps = []
    for d in days:
        reps.append(sim.run(d))
        if partial:
            ts = pd.Timestamp(d)
            sim.broker.fill_at_open(sim.open_of(d), partial=partial,
                                    highs={s: float(df.at[ts, "high"]) for s, df in sim.bars.items()},
                                    lows={s: float(df.at[ts, "low"]) for s, df in sim.bars.items()})
            sim.broker.set_close(sim.close_of(d))
        else:
            _trade(sim, d)
    return reps


# ====================================================================== pure observation
@pytest.mark.parametrize("cost_log", [False, True])          # True = slot6's cost-log path
def test_orders_and_state_are_identical_with_telemetry_on_or_off(world, tmp_path, cost_log):  # noqa: F811
    days = [date(2026, 10, 20), date(2026, 10, 21), date(2026, 10, 22), MON, TUE]
    on = _sim(world, tmp_path / "on", telemetry=True, cost_log=cost_log)
    off = _sim(world, tmp_path / "off", telemetry=False, cost_log=cost_log)
    on.data.fixed_ts = off.data.fixed_ts = datetime(2026, 10, 1, 12, 0, tzinfo=UTC)
    r_on, r_off = _week(on, days, {"AAA": 0.5}), _week(off, days, {"AAA": 0.5})
    assert _submitted(on) and _submitted(on) == _submitted(off)
    assert [r["orders"] for r in r_on] == [r["orders"] for r in r_off]
    assert [r["status"] for r in r_on] == [r["status"] for r in r_off]
    drop = ("generated_at", "report_paths")
    assert [{k: v for k, v in r.items() if k not in drop} for r in r_on] == \
        [{k: v for k, v in r.items() if k not in drop} for r in r_off]        # whole run reports identical
    assert (tmp_path / "on" / "state" / "test_monthly_alternating.json").read_text() == \
        (tmp_path / "off" / "state" / "test_monthly_alternating.json").read_text()
    assert (tmp_path / "on" / "reports" / tm.CSV_NAME).exists()
    assert not (tmp_path / "off" / "reports" / tm.CSV_NAME).exists()
    assert not (tmp_path / "off" / "reports" / tm.JSON_NAME).exists()


def test_a_crashing_telemetry_never_fails_the_run_or_changes_orders(world, tmp_path, monkeypatch):  # noqa: F811
    ref = _sim(world, tmp_path / "ref", telemetry=False)
    _week(ref, [MON, TUE])
    monkeypatch.setattr(tm, "record_submissions", lambda *a, **k: 1 / 0)
    monkeypatch.setattr(tm, "finalize", lambda *a, **k: 1 / 0)
    sim = _sim(world, tmp_path / "x")
    reps = _week(sim, [MON, TUE])
    assert [r["status"] for r in reps] == ["ok", "ok"]
    assert _submitted(sim) == _submitted(ref)
    notes = [n for r in reps for n in r["notes"]]
    assert any("execution telemetry: submission record failed" in n for n in notes)
    assert any("execution telemetry: fill join failed" in n for n in notes)


def test_quote_api_failure_is_a_note_and_orders_are_unchanged(world, tmp_path):  # noqa: F811
    ref = _sim(world, tmp_path / "ref", quotes=False, telemetry=False)
    ref.run(MON)
    sim = _sim(world, tmp_path / "x")
    sim.data.quote_fail = True
    rep = sim.run(MON)
    assert rep["status"] == "ok" and _submitted(sim) == _submitted(ref)
    assert any("quotes unavailable" in n for n in rep["notes"])
    recs = tm.load(tmp_path / "x" / "reports")["orders"]
    assert recs and all(r["quote_mid"] is None and r["spread_bps"] is None for r in recs.values())


def test_dry_runs_write_no_telemetry(world, tmp_path):  # noqa: F811
    sim = _sim(world, tmp_path)
    sim.run(MON, execute=False)
    assert not (tmp_path / "reports" / tm.JSON_NAME).exists() and sim.data.quote_calls == 0


# ====================================================================== records + join
def test_submission_record_then_next_day_official_open_join(world, tmp_path):  # noqa: F811
    sim = _sim(world, tmp_path)
    assert sim.run(MON)["status"] == "ok"
    assert sim.data.quote_calls == 1                         # one batched quote request per run
    recs = tm.load(tmp_path / "reports")["orders"]
    assert set(recs) == {o.client_order_id for o in sim.broker.submitted}
    r = next(iter(recs.values()))
    assert r["submitted"] and r["fill_date"] == "2026-11-02" and r["decision_date"] == "2026-10-30"
    assert r["order_type"] == "limit" and "collar" in r["resize_reason"] and r["collar_pct"] == 0.02
    assert r["spread_bps"] == pytest.approx(10.0, abs=0.1) and r["quote_staleness_s"] is not None
    assert 290 <= r["quote_staleness_s"] <= 310                    # quote 5 minutes before the submit
    assert r["submit_ts"] and r["ack_ts"] and r["ack_latency_ms"] >= 0 and r["decision_price"] > 0
    assert not (tmp_path / "reports" / tm.CSV_NAME).exists()       # fills not known yet
    _trade(sim, MON)
    sim.run(TUE)                                             # next session's reconciliation joins the fills
    rows = tm.read_rows(tmp_path / "reports")
    assert {x["client_order_id"] for x in rows} == set(recs)
    opens = sim.open_of(MON)
    for x in rows:
        assert x["official_open"] == pytest.approx(opens[x["symbol"]])
        sign = 1 if x["side"] == "buy" else -1
        assert x["is_vs_open_bps"] == pytest.approx(sign * (x["fill_price"] / opens[x["symbol"]] - 1) * 1e4, abs=1e-3)
        assert x["is_vs_mid_bps"] is not None and x["is_vs_decision_bps"] is not None
        assert float(x["vs_open_bps"]) == x["is_vs_open_bps"] and float(x["open"]) == x["official_open"]
        assert x["finalized_by"] == "engine" and not x["partial"] and not x["zero_fill"]
    done = tm.load(tmp_path / "reports")["orders"]
    assert all(r["final"] and r["result"]["official_open"] and r["result"]["fill_price"] for r in done.values())
    s = tm.summary(rows)
    assert s["filled"] == len(rows) and s["shortfall_vs_open_bps"] == pytest.approx(0.0, abs=1e-6)  # fills at open
    assert "within our 5-cent target" in tm.plain_line(s)


def test_partial_fills_are_flagged(world, tmp_path):  # noqa: F811
    sim = _sim(world, tmp_path)
    _week(sim, [MON], partial={"AAA": 0.5, "BBB": 0.5})
    sim.run(TUE)
    rows = tm.read_rows(tmp_path / "reports")
    assert rows and all(r["partial"] and not r["zero_fill"] for r in rows if r["submitted"])
    assert tm.summary(rows)["partial_rate"] == 1.0


def test_zero_fills_are_flagged_and_rows_written(world, tmp_path):  # noqa: F811
    for s in ("AAA", "BBB"):
        _gap(world, s, MON, +0.05)                           # the bootstrap buy's collar misses: zero fill
    sim = _sim(world, tmp_path)
    sim.run(MON)
    _trade(sim, MON)
    sim.run(TUE)
    rows = tm.read_rows(tmp_path / "reports")
    zero = [r for r in rows if r["zero_fill"]]
    assert zero and all(r["fill_price"] is None and r["notional"] == 0.0 for r in zero)
    assert all(r["status"] in ("canceled", "expired") and r["is_vs_open_bps"] is None for r in zero)
    assert all(r["official_open"] for r in zero)              # the open is still recorded (why it missed)
    assert tm.summary(rows)["zero_fill_rate"] > 0


def test_rerun_and_monitor_plus_engine_join_are_idempotent(world, tmp_path):  # noqa: F811
    sim = _sim(world, tmp_path, cls=RootSim)
    rd = tmp_path / "reports" / "paper"
    sim.run(MON)
    first = tm.load(rd)["orders"]
    sim.run(MON, at=time(9, 10))                             # same-day rerun: "already submitted"
    assert tm.load(rd)["orders"] == first
    _trade(sim, MON)
    sim.broker.now = datetime.combine(MON, time(17, 0), NY)
    cfg = MonitorConfig(root=tmp_path, strategy=sim.strategy, symbols="AAA", today=MON, wait_s=0.0, run_id="m1",
                        weekly="force")
    out = run_monitor(cfg, sim.broker, sim.data)              # the monitor joins after the close
    rows = tm.read_rows(rd)
    assert rows and {r["finalized_by"] for r in rows} == {"monitor"}
    ex = out["health"]["execution"]
    assert ex["day"]["filled"] == len(rows) and ex["pending"] == 0 and "official open price" in ex["line"]
    assert "## Execution quality" in out["weekly"]
    run_monitor(cfg, sim.broker, sim.data)                    # monitor rerun
    sim.run(TUE)                                              # engine's next-run fallback: nothing to add
    sim.run(TUE, at=time(9, 10))
    assert len(tm.read_rows(rd)) == len(rows)
    lines = (rd / tm.CSV_NAME).read_text().splitlines()
    assert len(lines) == len(rows) + 1 and lines[0].startswith("slot,strategy,fill_date")


def test_missing_official_open_waits_then_writes_without_it(world, tmp_path):  # noqa: F811
    sim = _sim(world, tmp_path)
    sim.run(MON)
    _trade(sim, MON)
    infos = {o.client_order_id: sim.broker.get_order_by_client_id(o.client_order_id) for o in sim.broker.submitted}
    rd = tmp_path / "reports"
    assert tm.finalize(rd, infos, {}, "monitor", MON) == []                       # no open yet: wait
    assert tm.finalize(rd, {}, {}, "monitor", TUE) == []                          # no fill info: wait
    rows = tm.finalize(rd, infos, {}, "monitor", MON + timedelta(days=tm.OPEN_WAIT_DAYS))
    assert rows and all(r["official_open"] is None and r["is_vs_open_bps"] is None for r in rows)
    assert tm.summary(tm.read_rows(rd))["fills_without_open"] == len(rows)


def test_missing_files_and_garbage_are_graceful(tmp_path):
    assert tm.load(tmp_path) == {"version": 1, "orders": {}} and tm.read_rows(tmp_path) == []
    (tmp_path / tm.JSON_NAME).write_text("{not json")
    assert tm.load(tmp_path)["orders"] == {}
    assert tm.monitor_join(tmp_path, None, None, MON) == []
    assert tm.plain_line(tm.summary([])) is None
    assert tm.weekly_section(tmp_path, MON, WED)[0] == "## Execution quality"
    assert tm.bps(None, 10, "buy") is None and tm.bps(10, 0, "buy") is None


# ====================================================================== explanations, summary words
def test_fills_worse_than_25_bps_need_a_written_explanation(tmp_path):
    base = {"slot": "slot2", "fill_date": "2026-11-02", "side": "buy", "submitted": True, "submit_ts": None}
    recs = [{**base, "client_order_id": "ab-20261102-a", "symbol": "AAA", "decision_price": 100.0},
            {**base, "client_order_id": "ab-20261102-b", "symbol": "BBB", "decision_price": 50.0}]
    tm.record_submissions(tmp_path, recs)
    fills = {"ab-20261102-a": {"status": "filled", "qty": 10, "filled_qty": 10, "filled_avg_price": 100.40},
             "ab-20261102-b": {"status": "filled", "qty": 10, "filled_qty": 10, "filled_avg_price": 50.01}}
    rows = tm.finalize(tmp_path, fills, {"2026-11-02": {"AAA": 100.0, "BBB": 50.0}}, "monitor", MON)
    by = {r["symbol"]: r for r in rows}
    assert by["AAA"]["needs_explanation"] and by["AAA"]["is_vs_open_bps"] == pytest.approx(40.0)
    assert not by["BBB"]["needs_explanation"]
    md = (tmp_path / tm.EXPLAIN_NAME).read_text()
    assert "ab-20261102-a" in md and "ab-20261102-b" not in md
    tm.write_explanations(tmp_path, explained={"ab-20261102-a"})
    assert "| yes |" in (tmp_path / tm.EXPLAIN_NAME).read_text()
    s = tm.summary(tm.read_rows(tmp_path))
    assert s["worst_fill"]["client_order_id"] == "ab-20261102-a" and s["needs_explanation"] == 1
    assert s["a4_ok"] is False and "above our 5-cent target" in tm.plain_line(s)


def test_postopen_rows_are_judged_vs_the_mid_and_an_old_csv_gains_the_phase_column(tmp_path):
    """A post-open (`-bp`, ~09:45 ET) fill is judged vs the quote mid at submission, not the 09:30 official open;
    an execution.csv written before the `phase` column existed is rewritten once with it (old rows: `preopen`)."""
    old_cols = [c for c in tm.COLUMNS if c not in ("phase", "benchmark")]
    with (tmp_path / tm.CSV_NAME).open("w") as fh:
        fh.write(",".join(old_cols) + "\n" + ",".join("ab-20261030-x" if c == "client_order_id" else
                                                     ("2026-10-30" if c == "fill_date" else "") for c in old_cols)
                 + "\n")
    base = {"slot": "slot1", "fill_date": "2026-11-02", "side": "buy", "submitted": True, "symbol": "SPY"}
    tm.record_submissions(tmp_path, [
        {**base, "client_order_id": "ab-20261102-s1-h-SPY-bw", "decision_price": 100.0},
        {**base, "client_order_id": "ab-20261102-s1-h-SPY-bp", "decision_price": 100.0, "phase": "postopen",
         **tm.quote_fields(101.39, 101.41, None, None)}])
    fills = {"ab-20261102-s1-h-SPY-bw": {"status": "filled", "qty": 10, "filled_qty": 10, "filled_avg_price": 100.02},
             "ab-20261102-s1-h-SPY-bp": {"status": "filled", "qty": 5, "filled_qty": 5, "filled_avg_price": 101.42}}
    tm.finalize(tmp_path, fills, {"2026-11-02": {"SPY": 100.0}}, "monitor", MON)
    assert tm._header(tmp_path / tm.CSV_NAME) == tm.COLUMNS
    rows = {r["client_order_id"]: r for r in tm.read_rows(tmp_path)}
    assert rows["ab-20261030-x"]["phase"] == "preopen"
    po_row, am = rows["ab-20261102-s1-h-SPY-bp"], rows["ab-20261102-s1-h-SPY-bw"]
    assert po_row["phase"] == "postopen" and po_row["benchmark"] == "quote_mid"
    assert po_row["is_vs_mid_bps"] == pytest.approx(1.972, abs=1e-3) and po_row["vs_open_bps"] is None
    assert not po_row["needs_explanation"]                 # 142 bps vs the open, but 2 bps vs its arrival mid
    assert am["benchmark"] == "official_open" and am["vs_open_bps"] == pytest.approx(2.0)
    s = tm.summary(list(rows.values()))
    assert s["filled"] == 1 and s["shortfall_vs_open_bps"] == pytest.approx(2.0)
    assert s["postopen"]["filled"] == 1 and s["postopen"]["shortfall_vs_mid_bps"] == pytest.approx(1.972, abs=1e-3)


def test_plain_line_reads_as_cents_per_100_dollars():
    line = tm.plain_line({"shortfall_vs_open_bps": 0.8, "filled": 4, "needs_explanation": 0})
    assert line == ("4 orders filled on average 0.8 cents per $100 worse than the official open price — within "
                    "our 5-cent target")
    assert "better than" in tm.plain_line({"shortfall_vs_open_bps": -1.2, "filled": 1, "needs_explanation": 0})


def test_dashboard_shows_the_order_fill_line(world, tmp_path):  # noqa: F811
    from alpha_bot.monitor import dashboard

    h = {"execution": {"line": "3 orders filled on average 0.8 cents per $100 worse than the official open price "
                               "— within our 5-cent target"}, "day": "2026-11-02", "tier": "OK", "health": "green"}
    entry = {"execution": {k: h["execution"].get(k) for k in ("line",)}}
    from alpha_bot.execution.slots import load_slots

    cfg = load_slots()
    slot = next(s for s in cfg.slots.values() if s.role != "daylab")
    row = dashboard.slot_row(tmp_path, slot, entry, pd.Series(dtype=float), MON)
    assert row["execution"].startswith("3 orders filled")
    health = {"day": "2026-11-02", "slots": {slot.name: entry}}
    text, _ = dashboard.render(tmp_path, cfg, health, datetime.combine(MON, time(18, 0), NY), repo_dir=None)
    assert "**Order fills:** 3 orders filled on average 0.8 cents per $100 worse" in text
    json.dumps(h)
