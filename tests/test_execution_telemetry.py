"""Execution telemetry (execution/telemetry.py): pure observation of every paper slot's orders.

Pins: orders are byte-identical with telemetry on/off (and when telemetry crashes); submission records carry
the quote / timestamps / resize reasons; the next-day join with the official open; partial and zero fills;
rerun idempotency (engine and monitor both join, one CSV row per order); missing data is graceful; the
monitor's health block, weekly section and one-line summary.
"""
from __future__ import annotations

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


def test_plain_line_says_how_much_of_the_money_the_auction_figure_judges():
    """Review 2026-12-29: "within our 5-cent target" judged $139,835 of $3.53M filled; the post-open pass bought
    the rest."""
    s = {"shortfall_vs_open_bps": 0.8, "filled": 4, "needs_explanation": 0, "notional": 40_000.0,
         "postopen": {"notional": 960_000.0, "filled": 30}}
    assert tm.plain_line(s) == ("4 orders filled on average 0.8 cents per $100 worse than the official open price "
                                "(opening-auction orders only: 4% of the money filled; the post-open pass's "
                                "$960,000 is judged apart) — within our 5-cent target")
    # no post-open money: as before
    assert "(opening-auction" not in tm.plain_line({**s, "postopen": {"notional": 0.0}})




# ====================================================================== fill-time benchmark (2026-12-27)
def test_rows_report_both_benchmarks_and_a_postopen_without_a_mid_uses_its_last_trade(tmp_path):
    """Every fill carries "vs official open" (what live would face) AND "vs fill-time reference" (pure execution):
    an opening order's reference is the open; a post-open order's is its quote mid at submission, else the last
    trade the pass read (``quote_last``). A post-open fill 14 minutes late is judged on the second one only."""
    base = {"slot": "slot2", "fill_date": "2026-11-02", "submitted": True, "symbol": "SPY", "phase": "postopen"}
    q_last = tm.submission_record(
        slot="slot2", strategy="s", cid="ab-20261102-s2-h-SPY-sp", fill_date="2026-11-02", decision_date="2026-10-30",
        decided_at=None, decision_price=100.0, quote={"last": 99.0, "price_ref": "guard_last"}, submit_ts=None,
        ack_ts=None, submit_status="submitted", planned_qty=4, resize_reason=[], policy=None, phase="postopen",
        order=type("O", (), {"symbol": "SPY", "side": "sell", "leg": "sell", "time_in_force": "day", "qty": 4})(),
        spec=None)
    assert q_last["quote_last"] == 99.0 and q_last["quote_mid"] is None
    tm.record_submissions(tmp_path, [
        {"slot": "slot2", "fill_date": "2026-11-02", "submitted": True, "symbol": "SPY", "side": "buy",
         "client_order_id": "ab-20261102-s2-h-SPY-bw", "decision_price": 100.0},
        {**base, "side": "buy", "client_order_id": "ab-20261102-s2-h-SPY-bp", "decision_price": 100.0,
         **tm.quote_fields(101.49, 101.51, None, None)},
        q_last])
    fills = {"ab-20261102-s2-h-SPY-bw": {"status": "filled", "qty": 10, "filled_qty": 10, "filled_avg_price": 100.03},
             "ab-20261102-s2-h-SPY-bp": {"status": "filled", "qty": 5, "filled_qty": 5, "filled_avg_price": 101.52},
             "ab-20261102-s2-h-SPY-sp": {"status": "filled", "qty": 4, "filled_qty": 4, "filled_avg_price": 98.97}}
    tm.finalize(tmp_path, fills, {"2026-11-02": {"SPY": 100.0}}, "monitor", MON)
    rows = {r["client_order_id"][-2:]: r for r in tm.read_rows(tmp_path)}
    am, bp, sp = rows["bw"], rows["bp"], rows["sp"]
    assert am["fill_ref_kind"] == "official_open" and am["is_vs_fill_ref_bps"] == pytest.approx(am["is_vs_open_bps"])
    assert bp["fill_ref_kind"] == "postopen_mid" and bp["fill_ref_price"] == pytest.approx(101.5)
    assert bp["is_vs_open_bps"] == pytest.approx(152.0) and bp["is_vs_fill_ref_bps"] == pytest.approx(1.97, abs=0.01)
    assert sp["fill_ref_kind"] == "postopen_last" and sp["is_vs_fill_ref_bps"] == pytest.approx(3.03, abs=0.01)
    assert sp["is_vs_open_bps"] == pytest.approx(103.0)          # sold 103 bps under the open: paper timing
    assert not any(r["needs_explanation"] for r in rows.values())
    s = tm.summary(tm.read_rows(tmp_path))
    assert s["shortfall_vs_fill_ref_bps"] == pytest.approx(3.0)
    assert s["postopen"]["shortfall_vs_open_bps"] > 100 and abs(s["postopen"]["shortfall_vs_fill_ref_bps"]) < 3
    week = "\n".join(tm.weekly_section(tmp_path, MON, MON))
    assert "vs the fill-time reference (pure execution)" in week and "vs the official open" in week
    assert not (tmp_path / tm.EXPLAIN_NAME).exists()
    refs = tm.fill_refs(tmp_path)
    assert refs["ab-20261102-s2-h-SPY-bp"] == (pytest.approx(101.5), "postopen_mid")
    assert "ab-20261102-s2-h-SPY-bw" not in refs                # an opening order's reference is the open


def test_a_postopen_fill_far_from_its_reference_still_needs_an_explanation(tmp_path):
    tm.record_submissions(tmp_path, [{"slot": "slot2", "fill_date": "2026-11-02", "submitted": True, "side": "buy",
                                      "symbol": "AAA", "phase": "postopen", "client_order_id": "ab-20261102-a-bp",
                                      **tm.quote_fields(99.9, 100.1, None, None)}])
    tm.finalize(tmp_path, {"ab-20261102-a-bp": {"status": "filled", "qty": 1, "filled_qty": 1,
                                                "filled_avg_price": 100.5}}, {"2026-11-02": {"AAA": 100.4}},
                "monitor", MON)
    r = tm.read_rows(tmp_path)[0]
    assert r["is_vs_fill_ref_bps"] == pytest.approx(50.0) and r["needs_explanation"]    # only ~10 bps vs the open
    md = (tmp_path / tm.EXPLAIN_NAME).read_text()
    assert "| vs open (bps) | vs fill-time ref (bps) |" in md and "| 9.96 | 50.0 |" in md


# ====================================================================== wide IEX quotes (2026-12-28)
def _po_rec(cid: str, bid: float, ask: float, **kw) -> dict:
    return {"slot": "slot6", "fill_date": "2026-12-02", "submitted": True, "symbol": cid.split("-")[-2],
            "side": "buy" if cid.endswith(("-bp", "-bq")) else "sell", "phase": "postopen",
            "client_order_id": cid, **tm.quote_fields(bid, ask, None, None), **kw}


def _fill(px: float, q: float = 10) -> dict:
    return {"status": "filled", "qty": q, "filled_qty": q, "filled_avg_price": px}


def test_the_reference_thresholds_match_the_post_open_pass():
    from alpha_bot.execution import live

    assert tm.MID_REF_MAX_SPREAD_BPS == pytest.approx(live.SPREAD_GUARD * 1e4)
    assert tm.GUARD_CAP == pytest.approx(live.SPREAD_GUARD_CAP)


def test_a_wide_iex_quote_is_no_fill_time_reference(tmp_path):
    """IEX quotes wider than 50 bps are usually one side at the NBBO and the other far off (2026-11/12: fills at -1 / 0
    / +1 half IEX spreads from the mid). Their mid is no reference: the last trade if the pass read one, else none
    (the row is reported, not judged on the mid); at exactly 50 bps the mid is still used."""
    recs = [_po_rec("ab-20261202-s6-h-AAA-bp", 95.0, 105.0),                       # 1000 bps wide, no trade
            _po_rec("ab-20261202-s6-h-BBB-bp", 95.0, 105.0, quote_last=101.0),     # wide, the pass read a trade
            _po_rec("ab-20261202-s6-h-CCC-sp", 99.75, 100.25),                     # exactly 50 bps: mid
            _po_rec("ab-20261202-s6-h-DDD-bp", 95.0, 105.0)]                       # wide, paid 1% over the IEX ask
    tm.record_submissions(tmp_path, recs)
    fills = {"ab-20261202-s6-h-AAA-bp": _fill(104.9), "ab-20261202-s6-h-BBB-bp": _fill(101.1),
             "ab-20261202-s6-h-CCC-sp": _fill(99.99), "ab-20261202-s6-h-DDD-bp": _fill(106.05)}
    tm.finalize(tmp_path, fills, {"2026-12-02": {}}, "monitor", date(2026, 12, 9))
    rows = {r["symbol"]: r for r in tm.read_rows(tmp_path)}
    a, b, c, d = rows["AAA"], rows["BBB"], rows["CCC"], rows["DDD"]
    assert a["fill_ref_kind"] == tm.FILL_REF_WIDE and a["is_vs_fill_ref_bps"] is None and a["fill_ref_price"] is None
    assert a["is_vs_mid_bps"] == pytest.approx(490.0)            # still reported vs the IEX mid...
    assert not a["needs_explanation"]                             # ...but inside the displayed ask: not flagged
    assert b["fill_ref_kind"] == tm.FILL_REF_LAST and b["is_vs_fill_ref_bps"] == pytest.approx(9.9, abs=0.01)
    assert c["fill_ref_kind"] == tm.FILL_REF_MID and c["is_vs_fill_ref_bps"] == pytest.approx(1.0, abs=0.01)
    assert d["fill_ref_kind"] == tm.FILL_REF_WIDE and d["needs_explanation"]   # 100 bps beyond the IEX ask
    po = tm.summary(list(rows.values()))["postopen"]
    assert po["unjudged_wide_quote"] == 2
    judged = 10 * (101.1 + 99.99)
    assert po["fill_ref_coverage"] == pytest.approx(judged / (judged + 10 * (104.9 + 106.05)), abs=1e-4)
    assert po["shortfall_vs_fill_ref_bps"] == pytest.approx((9.901 * 1011 + 1.0 * 999.9) / judged, abs=0.01)
    week = "\n".join(tm.weekly_section(tmp_path, date(2026, 12, 2), date(2026, 12, 2)))
    assert "2 fill(s) had only an IEX quote too wide to price" in week
    refs = tm.fill_refs(tmp_path)
    assert refs["ab-20261202-s6-h-AAA-bp"] == (None, tm.FILL_REF_WIDE)
    assert "DDD" in (tmp_path / tm.EXPLAIN_NAME).read_text() and "AAA" not in (tmp_path / tm.EXPLAIN_NAME).read_text()


def test_submission_records_keep_the_last_trade_time():
    o = type("O", (), {"symbol": "AAA", "side": "buy", "leg": "p", "time_in_force": "day", "qty": 1})()
    r = tm.submission_record(slot="s", strategy="s", cid="c-AAA-bp", fill_date="2026-12-02", decision_date="d",
                             decided_at=None, decision_price=1.0,
                             quote={"last": 2.5, "last_ts": "2026-12-02T15:00:01Z"},
                             submit_ts=None, ack_ts=None, submit_status="submitted", planned_qty=1, resize_reason=[],
                             policy=None, phase="postopen", order=o, spec=None)
    assert r["quote_last"] == 2.5 and r["quote_last_ts"] == "2026-12-02T15:00:01.000+00:00"


def test_records_from_before_quote_last_recover_the_guards_last_trade_from_the_pass_report(tmp_path):
    """Before 2026-12-27 a guard_last order didn't record the last trade it priced off; its pass report's guard limits
    (last x (1 +/- 0.25%), tick-rounded) give it back within a tick. A top-up (-bq) order never borrows it."""
    import json

    from alpha_bot.execution.live import spread_guard
    from alpha_bot.execution.orders_policy import Side

    q = {"quote_bid": 95.0, "quote_ask": 105.0, "quote_ts": "2026-12-02T15:00:00Z", "last": 100.37,
         "last_ts": "2026-12-02T15:00:00Z"}
    g, ref = spread_guard(q)
    assert ref == "guard_last"
    (tmp_path / "2026-12-02.postopen.json").write_text(json.dumps({"postopen": {"round": 1}, "postopen_prices": {
        "AAA": {"guard_buy": g[Side.BUY], "guard_sell": g[Side.SELL], "price_ref": "guard_last"},
        "BBB": {"guard_buy": None, "guard_sell": None, "price_ref": "wide_no_trade"}}}))
    assert tm.guard_refs(tmp_path)[("2026-12-02", "AAA")] == pytest.approx(100.37, abs=0.01)
    recs = [_po_rec("ab-20261202-s6-h-AAA-bp", 95.0, 105.0, price_ref="guard_last"),
            _po_rec("ab-20261202-s6-h-AAA-bq", 95.0, 105.0, price_ref="guard_last"),
            _po_rec("ab-20261202-s6-h-BBB-bp", 95.0, 105.0, price_ref="wide_no_trade")]
    tm.record_submissions(tmp_path, recs)
    refs = tm.fill_refs(tmp_path)
    assert refs["ab-20261202-s6-h-AAA-bp"][1] == tm.FILL_REF_LAST
    assert refs["ab-20261202-s6-h-AAA-bp"][0] == pytest.approx(100.37, abs=0.01)
    assert refs["ab-20261202-s6-h-AAA-bq"] == (None, tm.FILL_REF_WIDE)
    assert refs["ab-20261202-s6-h-BBB-bp"] == (None, tm.FILL_REF_WIDE)
    # an execution.csv row written before the fill_ref columns existed gets the same reference on read
    tm.finalize(tmp_path, {r["client_order_id"]: _fill(100.5) for r in recs}, {"2026-12-02": {}}, "monitor",
                date(2026, 12, 9))
    p = tmp_path / tm.CSV_NAME
    import csv
    with p.open(newline="") as fh:
        old = [{k: v for k, v in r.items() if not k.startswith(("fill_ref", "is_vs_fill_ref"))}
               for r in csv.DictReader(fh)]
    with p.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=[c for c in tm.COLUMNS if not c.startswith(("fill_ref", "is_vs_fill_ref"))])
        w.writeheader()
        w.writerows(old)
    rows = {r["client_order_id"][-6:]: r for r in tm.read_rows(tmp_path)}
    assert rows["AAA-bp"]["fill_ref_kind"] == tm.FILL_REF_LAST
    assert rows["AAA-bp"]["is_vs_fill_ref_bps"] == pytest.approx(12.95, abs=1.5)
    assert rows["AAA-bq"]["fill_ref_kind"] == tm.FILL_REF_WIDE and rows["AAA-bq"]["is_vs_fill_ref_bps"] is None
    assert rows["BBB-bp"]["fill_ref_kind"] == tm.FILL_REF_WIDE
