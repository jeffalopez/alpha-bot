"""Paper-broker adjustments (monitor/paper_adjust.py): dividends paper never pays, live fees it never charges, splits
it never applies, auction expiries; every slot through the same path; raw broker state never altered. Offline."""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_bot.core.types import Position
from alpha_bot.execution import telemetry
from alpha_bot.execution.slots import load_slots
from alpha_bot.monitor import paper_adjust as PA
from alpha_bot.monitor.combined import build_health, render_weekly, run_combined
from alpha_bot.research import forward_exam as FX

DAYS = ["2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05", "2026-11-06"]
DAY = date(2026, 11, 6)


def _state(root: Path, slot: str, strategy: str, equity: dict, **extra) -> Path:
    p = root / "state" / slot / f"{strategy}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"equity_log": equity, **extra}))
    return p


def _report(root: Path, slot: str, strategy: str, day: str, positions: dict, perf: dict | None = None) -> None:
    p = root / "reports" / slot / f"{day}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"mode": "execute", "strategy": strategy, "fill_date": day,
                             "positions": {s: {"qty": q} for s, q in positions.items()}, "performance": perf or {}}))


def _slot(cfg, name):
    return cfg.slots[name]


# ------------------------------------------------------------------------------------------------------ fees
def test_fee_schedule_dates():
    assert PA.fee_schedule(date(2026, 3, 1)).sec_rate == 0.0                 # $0 before 2026-04-04
    s = PA.fee_schedule(date(2026, 11, 3))
    assert s.sec_rate == pytest.approx(20.60e-6) and s.taf_per_share == 0.0  # TAF paused Oct-Dec 2026
    s = PA.fee_schedule(date(2026, 9, 30))
    assert s.taf_per_share == 0.000195 and s.taf_cap == 9.79
    # SR-FINRA-2026-020: 2026 rates stay through 2028; the steps moved to 2029 / 2030 / 2031
    for d in (date(2027, 1, 4), date(2028, 12, 29)):
        s = PA.fee_schedule(d)
        assert (s.taf_per_share, s.taf_cap) == (0.000195, 9.79), d
    assert [(PA.fee_schedule(date(y, 6, 1)).taf_per_share, PA.fee_schedule(date(y, 6, 1)).taf_cap)
            for y in (2029, 2030, 2031, 2035)] == [(0.000232, 11.61), (0.000240, 12.05), (0.000249, 12.50),
                                                   (0.000249, 12.50)]


def test_live_fees_sells_only_rounded_up_per_order():
    rows = PA.live_fees([
        {"date": "2027-01-04", "symbol": "SPY", "side": "sell", "qty": 100, "price": 500.0, "id": "a"},
        {"date": "2027-01-04", "symbol": "SPY", "side": "buy", "qty": 100, "price": 500.0, "id": "b"},
        {"date": "2027-01-04", "symbol": "X", "side": "sell", "qty": 100000, "price": 1.0, "id": "c"}])
    assert [r["id"] for r in rows] == ["a", "c"]
    assert rows[0]["sec"] == 1.03 and rows[0]["taf"] == 0.02 and rows[0]["total"] == 1.05   # 50k × 20.6e-6; 0.0195↑
    assert rows[1]["taf"] == 9.79                                # capped per trade (2026 rates through 2028)


# --------------------------------------------------------------------------------- engine slot: dividends
def test_engine_slot_dividend_from_morning_report_and_raw_untouched(tmp_path):
    cfg = load_slots()
    st = _state(tmp_path, "slot1", "spy_voltarget", {d: 100000.0 + i for i, d in enumerate(DAYS)})
    before = hashlib.sha256(st.read_bytes()).hexdigest()
    _report(tmp_path, "slot1", "spy_voltarget", "2026-11-04", {"BIL": 40.0, "SPY": 120.0})
    acts = PA.StaticActions({"BIL": {"dividends": {"2026-11-04": 0.30}}, "SPY": {"dividends": {"2026-12-18": 1.9}}})
    led = PA.run_all(tmp_path, cfg, DAY, acts, only="slot1")["slot1"]
    assert hashlib.sha256(st.read_bytes()).hexdigest() == before          # broker/engine records never altered
    [d] = led["dividends"]
    assert d == {"symbol": "BIL", "ex_date": "2026-11-04", "per_share": 0.30, "qty": 40.0, "amount": 12.0,
                 "holdings_source": "engine report before the next open"}
    s = led["series"]
    assert s["2026-11-03"]["adjusted"] == s["2026-11-03"]["raw"] == 100001.0
    assert s["2026-11-04"]["adjusted"] == 100002.0 + 12.0 and s["2026-11-06"]["dividends"] == 12.0
    assert led["totals"]["adjusted_return"] == pytest.approx((100004.0 + 12.0) / 100000.0 - 1)
    assert "includes $12.00 of dividends the paper broker didn't pay" in PA.plain_line(led)
    assert PA.ledger_path(tmp_path, "slot1").exists()


def test_close_snapshot_wins_and_dividends_frozen(tmp_path):
    cfg = load_slots()
    _state(tmp_path, "slot9", "buy_and_hold", {d: 1e6 for d in DAYS})
    _report(tmp_path, "slot9", "buy_and_hold", "2026-11-05", {"SPY": 999.0})       # stale/incomplete morning view
    PA.record_close_positions(tmp_path, "slot9", date(2026, 11, 4), {"SPY": Position("SPY", 1300.0, 1e6)})
    acts = PA.StaticActions({"SPY": {"dividends": {"2026-11-05": 2.0}}})
    led = PA.run_all(tmp_path, cfg, DAY, acts, only="slot9")["slot9"]
    assert led["dividends"][0]["qty"] == 1300.0 and led["dividends"][0]["amount"] == 2600.0
    # the source later revises the amount (e.g. a retroactive split adjustment): the accrued entry stays frozen
    led2 = PA.run_all(tmp_path, cfg, DAY, PA.StaticActions({"SPY": {"dividends": {"2026-11-05": 1.0}}}),
                      only="slot9")["slot9"]
    assert led2["dividends"][0]["amount"] == 2600.0
    # offline (no source): frozen entries still count
    led3 = PA.run_all(tmp_path, cfg, DAY, None, only="slot9")["slot9"]
    assert led3["totals"]["dividends"] == 2600.0


def test_unknown_holdings_not_accrued_but_noted(tmp_path):
    cfg = load_slots()
    _state(tmp_path, "slot2", cfg.slots["slot2"].strategy, {d: 1e6 for d in DAYS})
    _report(tmp_path, "slot2", cfg.slots["slot2"].strategy, "2026-11-02", {"AWK": 10.0})
    led = PA.run_all(tmp_path, cfg, DAY, PA.StaticActions({"AWK": {"dividends": {"2026-11-05": 0.9}}}),
                     only="slot2")["slot2"]
    assert led["totals"]["dividends"] == 0.0 and led["totals"]["dividends_unknown"] == 1
    assert any("holdings at the 2026-11-04 close unknown" in n for n in led["notes"])


def test_dividend_before_or_on_first_day_is_not_owed(tmp_path):
    cfg = load_slots()
    _state(tmp_path, "slot1", "spy_voltarget", {d: 1e5 for d in DAYS})
    _report(tmp_path, "slot1", "spy_voltarget", "2026-11-02", {"BIL": 40.0})
    led = PA.run_all(tmp_path, cfg, DAY, PA.StaticActions({"BIL": {"dividends": {"2026-11-02": 0.31}}}),
                     only="slot1")["slot1"]
    assert led["dividends"] == []          # bought on/after the first session: not a holder of record


# ------------------------------------------------------------------------------------------------- fees in
def test_engine_fees_from_execution_csv(tmp_path):
    cfg = load_slots()
    _state(tmp_path, "slot1", "spy_voltarget", {d: 1e5 for d in DAYS})
    rd = tmp_path / "reports" / "slot1"
    rd.mkdir(parents=True)
    with (rd / "execution.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=telemetry.COLUMNS, extrasaction="ignore")
        w.writeheader()
        w.writerow({"fill_date": "2026-11-04", "client_order_id": "c1", "symbol": "SPY", "side": "sell",
                    "tif": "opg", "submitted": True, "submitted_qty": 10, "filled_qty": 10, "fill_price": 700.0,
                    "status": "filled", "filled_at": "2026-11-04T14:30:01Z"})
        w.writerow({"fill_date": "2026-11-04", "client_order_id": "c2", "symbol": "BIL", "side": "buy",
                    "tif": "opg", "submitted": True, "submitted_qty": 5, "filled_qty": 0, "status": "expired"})
    led = PA.run_all(tmp_path, cfg, DAY, PA.StaticActions({}), only="slot1")["slot1"]
    assert led["fees"][0]["sec"] == 0.15 and led["fees"][0]["taf"] == 0.0   # 7000 × 20.6e-6 = 0.1442 ↑; TAF paused
    assert led["series"]["2026-11-04"]["adjusted"] == 1e5 - 0.15
    assert led["auction"]["expired"] == 1 and led["auction"]["expired_zero_fill"] == 1


# ------------------------------------------------------------------------------------------------- day labs
def _lab(root: Path, slot: str = "slot7") -> None:
    p = root / "state" / slot / "daylab.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"equity_log": {d: {"am": 1e5, "pm": 1e5} for d in DAYS}, "orders": [
        {"cid": "e1", "session": "2026-11-03", "side": "buy", "symbol": "TLT", "qty": 365, "filled_qty": 365,
         "fill_px": 81.6, "status": "filled", "tif": "cls", "filled_at": "2026-11-03T21:00:01Z"},
        {"cid": "x1", "session": "2026-11-04", "side": "sell", "symbol": "TLT", "qty": 365, "filled_qty": 365,
         "fill_px": 81.4, "status": "filled", "tif": "opg", "filled_at": "2026-11-04T14:30:02Z"},
        {"cid": "e2", "session": "2026-11-04", "side": "buy", "symbol": "QQQ", "qty": 43, "filled_qty": 0,
         "fill_px": None, "status": "expired", "tif": "cls", "filled_at": None},
        {"cid": "e3", "session": "2026-11-04", "side": "buy", "symbol": "IWM", "qty": 106, "filled_qty": 78,
         "fill_px": 279.06, "status": "expired", "tif": "cls", "filled_at": "2026-11-04T20:59:55Z"}]}))


def test_lab_overnight_dividend_and_auction_expiry(tmp_path):
    cfg = load_slots()
    _lab(tmp_path)
    led = PA.run_all(tmp_path, cfg, DAY, PA.StaticActions({"TLT": {"dividends": {"2026-11-04": 0.27}}}),
                     only="slot7")["slot7"]
    [d] = led["dividends"]                 # held over the 11-03 → 11-04 night: a live holder of record is paid
    assert d["qty"] == 365.0 and d["amount"] == round(365 * 0.27, 2) and d["holdings_source"] == "implied by the fills"
    assert [f["symbol"] for f in led["fees"]] == ["TLT"]
    a = led["auction"]
    assert (a["auction_orders"], a["expired"], a["expired_zero_fill"], a["expired_partial"]) == (4, 2, 1, 1)
    assert "2 of 4 auction orders expired on paper" in PA.plain_line(led)


# --------------------------------------------------------------------------------------------------- splits
def test_split_not_applied_by_paper_is_booked_and_valued(tmp_path):
    cfg = load_slots()
    _state(tmp_path, "slot5", "core_growth", {d: 1e6 for d in DAYS})
    _report(tmp_path, "slot5", "core_growth", "2026-11-04", {"UPRO": 100.0})
    _report(tmp_path, "slot5", "core_growth", "2026-11-05", {"UPRO": 100.0})    # paper kept 100 shares
    acts = PA.StaticActions({"UPRO": {"splits": {"2026-11-04": 2.0},
                                      "close": {"2026-11-04": 50.0, "2026-11-05": 51.0, "2026-11-06": 52.0}}})
    led = PA.run_all(tmp_path, cfg, DAY, acts, only="slot5")["slot5"]
    [sp] = led["splits"]
    assert sp["owed_new"] == 100.0 and sp["owed_after"] == 100.0
    assert led["series"]["2026-11-03"]["split_value"] == 0.0
    last = led["series"]["2026-11-06"]
    assert last["split_value"] == 5200.0 and last["adjusted"] == 1e6 + 5200
    assert any("does not apply" in n for n in led["notes"])


def test_split_applied_by_paper_is_not_double_counted(tmp_path):
    cfg = load_slots()
    _state(tmp_path, "slot5", "core_growth", {d: 1e6 for d in DAYS})
    _report(tmp_path, "slot5", "core_growth", "2026-11-04", {"UPRO": 100.0})
    _report(tmp_path, "slot5", "core_growth", "2026-11-05", {"UPRO": 200.0})    # paper doubled the share count
    acts = PA.StaticActions({"UPRO": {"splits": {"2026-11-04": 2.0}, "close": {"2026-11-04": 50.0}}})
    led = PA.run_all(tmp_path, cfg, DAY, acts, only="slot5")["slot5"]
    assert led["splits"] == [] and any("applied it" in n for n in led["notes"])


def test_parse_yahoo_actions():
    ny = 1762266600   # 2025-11-04 14:30 UTC
    res = {"meta": {"exchangeTimezoneName": "America/New_York"}, "timestamp": [ny, ny + 86400],
           "indicators": {"quote": [{"close": [10.0, None]}]},
           "events": {"dividends": {"x": {"date": ny, "amount": 0.25}},
                      "splits": {"y": {"date": ny + 86400, "numerator": 1, "denominator": 4}}}}
    out = PA.parse_yahoo_actions(res)
    assert out["dividends"].to_dict() == {pd.Timestamp("2025-11-04"): 0.25}
    assert out["splits"].to_dict() == {pd.Timestamp("2025-11-05"): 0.25}
    assert out["close"].to_dict() == {pd.Timestamp("2025-11-04"): 10.0}


# ------------------------------------------------------------------------- every slot, same path; combined
def _engine(root: Path) -> None:
    _state(root, "slot9", "buy_and_hold", {d: 1e6 for d in DAYS})
    _report(root, "slot9", "buy_and_hold", DAYS[-1], {"SPY": 1300.0},
            {"start_session": DAYS[0], "paper_return": 0.0, "spy_return": 0.0, "spy_total_return": 0.0026})
    _state(root, "slot1", "spy_voltarget", {d: 1e5 for d in DAYS})
    _report(root, "slot1", "spy_voltarget", "2026-11-04", {"BIL": 1000.0})
    _report(root, "slot1", "spy_voltarget", DAYS[-1], {"BIL": 1000.0},
            {"start_session": DAYS[0], "paper_return": 0.0, "spy_return": 0.0, "spy_total_return": 0.0026})
    PA.record_close_positions(root, "slot9", date(2026, 11, 3), {"SPY": {"qty": 1300.0}})
    (root / "health").mkdir(parents=True, exist_ok=True)
    for s in load_slots().slots:
        (root / "health" / f"{s}.json").write_text(json.dumps({"day": str(DAY), "health": "green", "tier": "OK",
                                                              "open_alerts": []}))


ACTS = {"SPY": {"dividends": {"2026-11-04": 2.0}}, "BIL": {"dividends": {"2026-11-04": 0.3}}}


def test_combined_uses_adjusted_on_both_sides(tmp_path):
    cfg = load_slots()
    _engine(tmp_path)
    run_combined(tmp_path, cfg, DAY, weekly="off", adjust=True, actions=PA.StaticActions(ACTS))
    h = json.loads((tmp_path / "health.json").read_text())
    s1, s9 = h["slots"]["slot1"], h["slots"]["slot9"]
    assert s1["paper_adjustments"]["dividends"] == 300.0 and s9["paper_adjustments"]["dividends"] == 2600.0
    assert s1["performance"]["vs_control_basis"] == "adjusted"
    assert s1["performance"]["vs_control"] == pytest.approx(300 / 1e5 - 2600 / 1e6)
    assert s1["performance"]["return"] == 0.0                                   # raw broker figure kept
    assert s1["performance"]["adjusted_return"] == pytest.approx(0.003)
    c = h["control"]
    assert c["adjusted_return"] == pytest.approx(0.0026) and c["adjusted_gap_vs_total_return"] == pytest.approx(0.0)
    week = render_weekly(tmp_path, cfg, h, DAY)
    assert "What the paper broker leaves out" in week and "$2,600 of dividends" in week
    # without both ledgers the comparison falls back to raw vs raw
    PA.ledger_path(tmp_path, "slot9").write_text("{}")
    h2 = build_health(tmp_path, cfg, DAY)
    assert h2["slots"]["slot1"]["performance"]["vs_control_basis"] == "raw"


def test_stale_ledger_is_named_and_never_mixed_into_fresh_figures(tmp_path):
    """Weekly 2026-12-18: the ledgers had stopped on 12-14 (the Mac's combined job never refreshed them) while the
    table ran through 12-17, and nothing said so. Each section now prints its own end date; "vs control" uses the
    adjusted equity only while both ledgers reach the end of their accounts' own figures."""
    cfg = load_slots()
    _engine(tmp_path)
    run_combined(tmp_path, cfg, DAY, weekly="off", adjust=True, actions=PA.StaticActions(ACTS))
    h = json.loads((tmp_path / "health.json").read_text())
    assert h["through"]["paper_adjust"]["slot1"] == h["through"]["paper"]["slot1"] == "2026-11-06"
    assert h["through"]["paper_adjust_stale"] == [] and "paper_adjust:ledger_stale" not in h["open_alerts"]
    assert h["slots"]["slot1"]["performance"]["vs_control_through"] == "2026-11-06"
    # two more sessions without the ledger refresh (run_combined without adjust, as the fallback did)
    later, day = ["2026-11-09", "2026-11-10"], date(2026, 11, 10)
    _state(tmp_path, "slot9", "buy_and_hold", {**{d: 1e6 for d in DAYS}, later[0]: 1.01e6, later[1]: 1.02e6})
    _state(tmp_path, "slot1", "spy_voltarget", {**{d: 1e5 for d in DAYS}, later[0]: 1e5, later[1]: 1e5})
    for s in cfg.slots:
        (tmp_path / "health" / f"{s}.json").write_text(json.dumps({"day": str(day), "health": "green", "tier": "OK",
                                                                    "open_alerts": []}))
    out = run_combined(tmp_path, cfg, day, weekly="force", write=False)
    h, s1 = out["health"], out["health"]["slots"]["slot1"]
    assert h["through"]["paper"]["slot1"] == "2026-11-10" and h["through"]["paper_adjust"]["slot1"] == "2026-11-06"
    assert h["through"]["paper_adjust_stale"] == ["slot1", "slot9"] and s1["paper_adjustments"]["stale"] is True
    assert "paper_adjust:ledger_stale" in h["open_alerts"] and h["tier"] == "OK"      # a note, never a tier
    # the comparison is current (raw on both sides through 11-10), not the stale adjusted one ending 11-06
    assert s1["performance"]["vs_control_basis"] == "raw" and s1["performance"]["vs_control_through"] == "2026-11-10"
    assert s1["performance"]["vs_control"] == pytest.approx(0.0 - 0.02)
    assert s1["performance"]["adjusted_through"] == "2026-11-06"
    md = out["weekly"]
    assert '_Figures end on: paper accounts 2026-11-10; "vs control" 2026-11-10; virtual strategies n/a._' in md
    assert "_These adjustments are counted through 2026-11-06._" in md
    assert "⚠️ The adjustment record is behind: it ends 2026-11-06, while the accounts' own figures above run " \
           "through 2026-11-10" in md


def test_adjust_never_raises_on_garbage(tmp_path):
    cfg = load_slots()
    (tmp_path / "state" / "slot1").mkdir(parents=True)
    (tmp_path / "state" / "slot1" / "spy_voltarget.json").write_text("{not json")

    class Boom:
        def fetch(self, *a, **k):
            raise RuntimeError("network down")

    out = PA.run_all(tmp_path, cfg, DAY, Boom(), log=lambda m: None)
    assert set(out) == set(cfg.slots)


# ------------------------------------------------------------------------------------------- telemetry flag
@pytest.mark.parametrize("tif,status,qty,filled,want", [
    ("opg", "expired", 10, 0, telemetry.PAPER_AUCTION_EXPIRY), ("cls", "OrderStatus.EXPIRED", 106, 78,
                                                                telemetry.PAPER_AUCTION_EXPIRY),
    ("opg", "filled", 10, 10, ""), ("day", "expired", 10, 0, ""), ("opg", "expired", 10, 10, "")])
def test_telemetry_paper_artifact(tif, status, qty, filled, want):
    assert telemetry.paper_artifact(tif, status, qty, filled) == want
    assert PA.is_auction_expiry(tif, str(status).lower().split(".")[-1], qty, filled) == bool(want)


def test_telemetry_summary_counts_auction_expiries_apart():
    rec = {"submitted": True, "tif": "opg", "side": "buy", "submitted_qty": 10, "client_order_id": "a-bw"}
    rows = [telemetry.build_row(rec, {"status": "expired", "qty": 10, "filled_qty": 0}, None, "test"),
            telemetry.build_row({**rec, "client_order_id": "b-bw", "tif": "day"},
                                {"status": "expired", "qty": 10, "filled_qty": 0}, None, "test"),
            telemetry.build_row({**rec, "client_order_id": "c-bw"},
                                {"status": "filled", "qty": 10, "filled_qty": 10, "filled_avg_price": 1.0}, 1.0, "t")]
    assert [r["paper_artifact"] for r in rows] == [telemetry.PAPER_AUCTION_EXPIRY, "", ""]
    s = telemetry.summary(rows)
    assert s["paper_auction_expired"] == 1 and s["zero_fill_rate"] == pytest.approx(2 / 3, abs=1e-4)
    assert s["zero_fill_rate_ex_paper_auction"] == pytest.approx(1 / 2)


# ------------------------------------------------------------------------------- forward exam: secondary only
def test_forward_exam_fees_secondary_and_control_dividend_adjusted():
    idx = pd.bdate_range("2026-11-02", periods=6)
    eq = pd.Series(1e6 * np.ones(6), index=idx)
    div = pd.Series(0.0, index=idx)
    div.iloc[3] = 1000.0
    fills = [{"fill_date": str(idx[2].date()), "symbol": "SPY", "side": "sell", "qty": 100.0, "notional": 70000.0}]
    d = FX.ForwardData(slot="slot1", sessions=idx, paper_equity=eq, spy_tr=eq, dividends=div, fills=fills)
    c = FX.ForwardData(slot="slot9", sessions=idx, paper_equity=eq, spy_tr=eq, dividends=pd.Series(0.0, index=idx))
    out = FX.reported_vs_spy(d, 1, 5, c)
    assert out["strategy_return"] == pytest.approx(0.001)                 # §4: dividends added back (unchanged)
    assert out["live_fees_usd"] == 1.45                                    # 70k × 20.6e-6 = 1.442 → 1.45
    assert out["strategy_return_after_live_fees"] == pytest.approx(0.001 - 1.45 / 1e6)
    assert out["paper_minus_control"] == 0.0 and out["paper_minus_control_dividend_adjusted"] == pytest.approx(0.001)
    assert any("Paper vs live" in a for a in FX.AMBIGUITIES)


# ------------------------------------------------------------------------ the monitor writes the close snapshot
def test_monitor_run_records_close_positions_read_only(tmp_path):
    from datetime import datetime, time
    from zoneinfo import ZoneInfo

    from alpha_bot.execution.fake import FakeBroker
    from alpha_bot.monitor.run import MonitorConfig, run_monitor

    d = date(2026, 11, 4)
    b = FakeBroker(cash=1000.0, positions={"SPY": 1300.0}, prices={"SPY": 700.0},
                   now=datetime.combine(d, time(17, 0), ZoneInfo("America/New_York")))
    _state(tmp_path, "slot9", "buy_and_hold", {"2026-11-03": 911000.0})
    n0 = len(b.submitted)
    run_monitor(MonitorConfig(root=tmp_path, strategy="buy_and_hold", slot="slot9", today=d, wait_s=0.0,
                              weekly="off"), b, None)
    snap = json.loads(PA.snapshot_path(tmp_path, "slot9").read_text())
    assert snap["snapshots"] == {"2026-11-04": {"SPY": 1300.0}}
    assert len(b.submitted) == n0                                  # observation only: no order
    # a dry run (write=False) writes nothing
    b.now = datetime.combine(date(2026, 11, 5), time(17, 0), ZoneInfo("America/New_York"))
    run_monitor(MonitorConfig(root=tmp_path, strategy="buy_and_hold", slot="slot9", today=date(2026, 11, 5),
                              wait_s=0.0, weekly="off", write=False), b, None)
    assert "2026-11-05" not in json.loads(PA.snapshot_path(tmp_path, "slot9").read_text())["snapshots"]


def test_start_from_baseline_does_not_double_count_fills():
    """The engine's baseline is the broker count at the last pre-open reconciliation (after every earlier fill):
    the fills-implied holdings must start from baseline − those fills (slot1's real shape, 2026-11-18)."""
    fills = [{"date": "2026-11-02", "symbol": "SPY", "side": "buy", "qty": 126.077703},
             {"date": "2026-11-02", "symbol": "BIL", "side": "buy", "qty": 35.646711},
             {"date": "2026-11-06", "symbol": "SPY", "side": "sell", "qty": 22.05045},
             {"date": "2026-11-06", "symbol": "BIL", "side": "buy", "qty": 177.278954},
             {"date": "2026-11-18", "symbol": "SPY", "side": "sell", "qty": 10.0}]     # after the baseline
    base = {"as_of": "2026-11-18T08:06:53-05:00", "positions": {"BIL": 212.925665, "SPY": 104.027253}}
    start = PA.start_from_baseline(base, fills)
    assert start == {}                                                   # the slot started in cash
    h = PA.holdings_from_fills(fills, start)
    assert h("2026-11-17") == pytest.approx({"BIL": 212.925665, "SPY": 104.027253})
    assert h("2026-11-18")["SPY"] == pytest.approx(94.027253)


# ----------------------------------------------------------------------- cross-check: missing and double-counted
def _check_root(tmp_path: Path, *, credit: float = 0.0, xcheck: bool = True) -> tuple:
    """slot8 holds 1,000 DBC (close $30.00) and $1,000 cash. DBC goes ex $0.86 on 11-05 and Yahoo never lists it;
    `credit` = cash the paper broker books in the night 11-03 -> 11-04 for a $0.30 dividend on 100 BIL (ex 11-03)."""
    cfg = load_slots()
    strat, eq = cfg.slots["slot8"].strategy, 1000 * 30.0 + 100 * 90.0 + 1000.0
    log = {d: eq + (credit if d >= "2026-11-03" else 0.0) for d in DAYS}
    log["2026-11-05"] -= 860.0                                       # the price falls by the distribution
    log["2026-11-06"] -= 860.0
    _state(tmp_path, "slot8", strat, log)
    px = {"2026-11-03": 30.0, "2026-11-04": 30.0, "2026-11-05": 29.14, "2026-11-06": 29.14}    # prior close, adjusted
    for k, d in enumerate(DAYS[1:], 1):
        held = {"DBC": {"qty": 1000.0, "price": px[d]}, "BIL": {"qty": 100.0, "price": 89.7 if k == 1 else 90.0}}
        cash = 1000.0 + (credit if d >= "2026-11-04" else 0.0)
        p = tmp_path / "reports" / "slot8" / f"{d}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"mode": "execute", "strategy": strat, "fill_date": d, "decision_date": DAYS[k - 1],
                                 "positions": held, "account": {"cash": cash}}))
        prev = date.fromisoformat(DAYS[k - 1])
        PA.record_close_positions(tmp_path, "slot8", prev, {"DBC": {"qty": 1000.0}, "BIL": {"qty": 100.0}})
        m = tmp_path / "reports" / "monitor" / "slot8" / f"{prev}.json"
        m.write_text(json.dumps({"today_broker": {"cash": 1000.0 + (credit if str(prev) >= "2026-11-04" else 0.0)}}))
    if xcheck:                                      # Alpaca (adjusted) 0.0%, Yahoo 29.14 / 30 - 1
        (tmp_path / "reports" / "monitor" / "slot8" / "crosscheck.csv").write_text(
            "day,symbol,status,close_alpaca,close_yahoo,close_diff,ret_alpaca,ret_yahoo,ret_diff,note\n"
            f"2026-11-05,DBC,diverged,29.14,29.14,0,0.0,{29.14 / 30 - 1},{1 - 29.14 / 30},ret +2.87%\n")
    acts = PA.StaticActions({"BIL": {"dividends": {"2026-11-03": 0.30}}})
    return cfg, PA.run_all(tmp_path, cfg, DAY, acts, only="slot8")["slot8"]


def test_cross_check_finds_a_dividend_the_source_never_listed(tmp_path):
    _, led = _check_root(tmp_path)
    c = led["cross_check"]
    [m] = c["missing"]
    assert (m["symbol"], m["ex_date"], m["per_share_est"], m["amount_est"]) == ("DBC", "2026-11-05", 0.86, 860.0)
    assert c["credited"] == [] and c["double_counted_usd"] == 0
    # reported only: the ledger the pre-registered slot checkpoints read is untouched
    assert [d["symbol"] for d in led["dividends"]] == ["BIL"] and led["totals"]["dividends"] == 30.0
    assert led["series"]["2026-11-06"]["dividends"] == 30.0
    assert c["adjusted_return_checked"] == pytest.approx(led["totals"]["adjusted_return"] + 860.0 / 40000.0)
    line = PA.check_line(led)
    assert "NOT counted: about $860" in line and "DBC 2026-11-05" in line
    assert PA.summary(led)["check_line"] == line


def test_cross_check_flags_a_dividend_paper_did_pay(tmp_path):
    _, led = _check_root(tmp_path, credit=30.0)
    c = led["cross_check"]
    [x] = c["credited"]
    assert x["session"] == "2026-11-04" and x["amount"] == 30.0 and x["dividends"][0]["symbol"] == "BIL"
    assert c["double_counted_usd"] == 30.0 and "counted twice: $30.00" in PA.check_line(led)
    assert led["totals"]["dividends"] == 30.0                         # still accrued once in the frozen ledger


def test_cross_check_without_a_second_source_reports_the_amount_unattributed(tmp_path):
    _, led = _check_root(tmp_path, xcheck=False)
    c = led["cross_check"]
    assert c["missing"] == [{"symbol": None, "ex_date": "2026-11-05", "amount_est": 860.0}]
    assert c["missing_usd"] == 0 and c["missing_unattributed_usd"] == 860.0
    assert c["adjusted_return_checked"] == pytest.approx(led["totals"]["adjusted_return"])


def test_cross_check_is_quiet_when_the_ledger_has_the_dividend_and_never_raises(tmp_path, monkeypatch):
    cfg, _ = _check_root(tmp_path)
    acts = PA.StaticActions({"BIL": {"dividends": {"2026-11-03": 0.30}}, "DBC": {"dividends": {"2026-11-05": 0.8643}}})
    led = PA.run_all(tmp_path, cfg, DAY, acts, only="slot8")["slot8"]
    assert led["cross_check"]["missing"] == [] and PA.check_line(led) is None
    monkeypatch.setattr(PA, "_implied_dividends", lambda *a: 1 / 0)
    led = PA.run_all(tmp_path, cfg, DAY, acts, only="slot8")["slot8"]
    assert "ZeroDivisionError" in led["cross_check"]["error"] and led["totals"]["dividends"] == 894.3


def test_cross_check_skips_a_close_record_taken_before_the_last_fill(tmp_path):
    """The monitor's after-close cash is compared only when it saw the same shares as the next morning."""
    cfg, _ = _check_root(tmp_path, credit=30.0)
    PA.record_close_positions(tmp_path, "slot8", date(2026, 11, 3), {"DBC": {"qty": 900.0}, "BIL": {"qty": 100.0}})
    led = PA.run_all(tmp_path, cfg, DAY, PA.StaticActions({}), only="slot8")["slot8"]
    assert led["cross_check"]["credited"] == []


def test_cross_check_does_not_call_a_split_a_missing_dividend(tmp_path):
    """On a split's ex-date the prior close is already halved and paper keeps the old count: not a dividend."""
    import types

    ds = ["2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05"]
    slot = types.SimpleNamespace(name="slot3", strategy="quality_core", role="learning")
    p = tmp_path / "state/slot3/quality_core.json"
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps({"equity_log": dict(zip(ds, [25000, 25000, 15000, 15000], strict=True))}))
    for d, prev, px in ((ds[1], ds[0], 200.0), (ds[2], ds[1], 100.0), (ds[3], ds[2], 100.0)):
        r = tmp_path / f"reports/slot3/{d}.json"
        r.parent.mkdir(parents=True, exist_ok=True)
        r.write_text(json.dumps({"mode": "execute", "strategy": "quality_core", "fill_date": d, "decision_date": prev,
                                 "account": {"cash": 5000.0}, "positions": {"NVDA": {"qty": 100, "price": px}}}))
    closes = dict(zip(ds, [200, 200, 100, 100], strict=True))
    act = PA.StaticActions({"NVDA": {"splits": {ds[2]: 2.0}, "close": closes}})
    led = PA.build_slot(tmp_path, slot, date(2026, 11, 5), act)
    assert [s["ex_date"] for s in led["splits"]] == [ds[2]]
    assert led["cross_check"]["missing"] == [] and PA.check_line(led) is None


# ----------------------------------------------------------------------- mutation run 2026-12-29
def _ledger(tmp_path, slot, equity, held, acts, today=DAY):
    cfg = load_slots()
    strat = cfg.slots[slot].strategy
    _state(tmp_path, slot, strat, equity)
    for d, q in held.items():
        _report(tmp_path, slot, strat, d, q)
    return PA.run_all(tmp_path, cfg, today, PA.StaticActions(acts), only=slot)[slot]


def test_ledger_dividends_wait_for_the_equity_row_and_pay_on_the_split_shares(tmp_path):
    # bugs: a dividend booked before the session's equity exists (it raises the total but not the series); a dividend
    # after a split paid on the shares paper still shows
    held = {d: {"UPRO": 100.0} for d in DAYS[1:]}
    acts = {"UPRO": {"splits": {DAYS[2]: 2.0}, "dividends": {DAYS[3]: 0.10, DAYS[4]: 5.0},
                     "close": dict.fromkeys(DAYS, 50.0)}}
    led = _ledger(tmp_path, "slot5", dict.fromkeys(DAYS[:4], 1e6), held, acts)
    assert [(d["ex_date"], d["qty"], d["amount"]) for d in led["dividends"]] == [(DAYS[3], 200.0, 20.0)]
    assert led["totals"]["dividends"] == led["series"][DAYS[3]]["dividends"] == 20.0


def test_ledger_books_a_dividend_once_its_holdings_become_known(tmp_path):
    # bug: the "holdings unknown" zero is frozen like a real entry and never corrected
    acts = {"UPRO": {"dividends": {DAYS[3]: 0.5}}}
    log = dict.fromkeys(DAYS, 1e6)
    led = _ledger(tmp_path, "slot5", log, {DAYS[0]: {"UPRO": 100.0}}, acts)
    assert led["totals"]["dividends_unknown"] == 1 and led["totals"]["dividends"] == 0.0
    led = _ledger(tmp_path, "slot5", log, {DAYS[3]: {"UPRO": 100.0}}, acts)
    assert led["totals"]["dividends_unknown"] == 0 and led["totals"]["dividends"] == 50.0


def test_ledger_fees_count_from_their_own_day_and_the_taf_pause_includes_its_last_day():
    # bugs: a later sell's fee lowers earlier days; the FINRA fee already charged on 2026-12-31
    assert PA.fee_schedule(date(2026, 12, 31)).taf_per_share == 0.0 < PA.fee_schedule(date(2027, 1, 4)).taf_per_share
    raw = pd.Series([1000.0, 1000.0], index=pd.DatetimeIndex(DAYS[:2]))
    s = PA.series(raw, {"dividends": [], "splits": [], "fees": [{"date": DAYS[1], "total": 2.0}]}, {})
    assert (s[DAYS[0]]["adjusted"], s[DAYS[1]]["adjusted"]) == (1000.0, 998.0)


def test_cross_check_takes_double_counted_money_out_and_matches_a_dividend_once(tmp_path):
    # bugs: the checked return ADDS what paper already paid; one accrued dividend explains two different credits
    cfg, led = _check_root(tmp_path, credit=30.0)
    want = led["totals"]["adjusted_return"] + (860.0 - 30.0) / 40_000.0
    assert led["cross_check"]["adjusted_return_checked"] == pytest.approx(want)
    p = tmp_path / "reports" / "slot8" / f"{DAYS[4]}.json"
    r = json.loads(p.read_text())
    r["account"]["cash"] += 30.0                                       # another $30 arrives on the last night
    p.write_text(json.dumps(r))
    acts = PA.StaticActions({"BIL": {"dividends": {DAYS[1]: 0.30}}})
    c = PA.run_all(tmp_path, cfg, DAY, acts, only="slot8")["slot8"]["cross_check"]
    assert [len(x["dividends"]) for x in c["credited"]] == [1, 0] and c["double_counted_usd"] == 30.0
