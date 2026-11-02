# ruff: noqa: F811 - fixtures are imported from the suite this extends
"""Paper close style ``day_limit_late`` (2026-11-03): Alpaca PAPER has no real closing auction.

Mon 2026-11-02 the labs' first market-on-close buys (sent 15:24 ET) ended: slot4 QQQ 43 EXPIRED 0 filled; slot7 TLT
365 EXPIRED 0 filled, IWM 106 expired after 78 filled @ 279.06 (research/topics/broker-alpaca-live.md). On PAPER the
labs now send the SAME decision and sizing as ONE marketable `day` limit buy per sleeve in [close − 10, close − 3)
instead of a CLS order (execution venue only; no signal or rule change). Covered here:

- FakeBroker paper mode where CLS expires (the Monday failure, reproduced), and the late day-limit path filling;
- no double position, by construction: no CLS order exists in this mode, and the entry's client order id is the
  same in both venues (state skip, `_submit` adoption, Alpaca's duplicate-id refusal);
- timing: EST/EDT crons, the 15:44 decision cap, waits, cutoffs, early closes (13:00: everything shifts);
- sizing within cash at the limit price (slot7 runs at margin multiplier 1);
- fill_realism measures the fill against the official CLOSE (the paper gap, honestly labelled);
- slot7's real state after Monday (78 IWM held): the 08:50 OPG exit and the 09:45 repair sell exactly 78;
- the GitHub gate (ops/precheck.py), the workflow crons and the Mac fallback's close phase + dispatch window.
Offline (FakeBroker + fake lab data)."""
from __future__ import annotations

import json
import plistlib
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import pytest
import yaml
from test_daylab import (  # noqa: F401 - helpers re-used
    EDT_DAY,
    EST_DAY,
    HALF_DAY,
    REPO,
    FakeLabData,
    history,
    ny,
    sess,
    utc,
)

from alpha_bot.core.types import OrderRequest, Side
from alpha_bot.execution import daylab as dl
from alpha_bot.execution.base import DuplicateClientOrderId
from alpha_bot.execution.daylab import DayLab, LabParams, Sleeve
from alpha_bot.execution.fake import FakeBroker, weekday_sessions
from alpha_bot.execution.slots import load_slots
from alpha_bot.ops import fallback as fb
from alpha_bot.ops import precheck as PC

NY = ZoneInfo("America/New_York")
LA = ZoneInfo("America/Los_Angeles")
PL = LabParams(paper_close_style="day_limit_late")
NXT = EST_DAY + timedelta(days=1)


def _lab(tmp_path, b, data, params=PL, execute=True, slot="slot4", sleeps=None) -> DayLab:
    def sleep(s):
        if sleeps is not None:
            sleeps.append(s)
        b.now = b.now + timedelta(seconds=s)            # virtual time: the lab reads the broker clock
    root = Path(tmp_path)
    return DayLab(params, b, data, state_dir=root / "state" / slot, report_dir=root / "reports" / slot, slot=slot,
                  execute=execute, log=lambda _m: None, sleep=sleep)


def _px(data, sym, d, t) -> float:
    """The fake data's last completed minute close before `t` (what the lab prices the limit off)."""
    bars = data.window_bars(sym, [sess(d)], 75, t, "iex")
    return float(bars["close"].iloc[-1])


def _world(tmp_path, now, params=PL, **kw):
    data = FakeLabData(history(EST_DAY, {"QQQ": -0.02, "SPY": 0.01}))
    b = FakeBroker(cash=100_000.0, prices={"QQQ": 100.0, "SPY": 100.0}, now=now, cls_expire=True,
                   fill_day_on_submit=True, **kw)
    return b, data, _lab(tmp_path, b, data, params)


def _buys(b, day=EST_DAY):
    return [o for o in b.submitted if o.side is Side.BUY and o.client_order_id.startswith(f"ab-{day:%Y%m%d}")]


# ====================================================================== params and config
def test_close_style_is_explicit_paper_config_and_off_by_default():
    assert LabParams().paper_close_style == "cls" and not LabParams().late_close     # live behaviour: CLS
    for slot in ("slot4", "slot7"):
        p = LabParams.from_dict(load_slots().slot(slot).params)
        assert p.late_close and p.decision_cap_offset_min == 16      # the decision cap is unchanged (15:44)
    with pytest.raises(ValueError, match="paper_close_style"):
        LabParams(paper_close_style="moc").validate()
    with pytest.raises(ValueError, match="late window"):
        LabParams(paper_close_style="day_limit_late", late_submit_from_offset_min=20).validate()   # after decision
    with pytest.raises(ValueError, match="late_limit_collar"):
        LabParams(late_limit_collar=0.05).validate()                 # beyond the 4% the sizing reserves
    assert dl.late_limit_price(98.27, PL) == 98.76 and dl.late_limit_price(279.06, PL) == 280.45


def test_the_lab_refuses_a_live_broker_whatever_the_style():
    class Live(FakeBroker):
        paper = False
    with pytest.raises(RuntimeError, match="paper accounts only"):
        DayLab(PL, Live(), None, state_dir=Path("/x"), report_dir=Path("/x"))


# ====================================================================== timing: EST / EDT / early close
@pytest.mark.parametrize("d, hh, mm, entry, late", [
    (EST_DAY, 20, 52, "ok", "ok"),               # 20:52 UTC = 15:52 EST (the new cron)
    (EDT_DAY, 19, 52, "ok", "ok"),               # 19:52 UTC = 15:52 EDT
    (EST_DAY, 19, 52, "before_window", "wait"),  # 14:52 EST: the other regime's trigger
    (EDT_DAY, 20, 52, "after_cutoff", "after_cutoff"),   # 16:52 EDT
    (EST_DAY, 20, 20, "ok", "wait"),             # 15:20 EST: decide, send later
    (EST_DAY, 20, 57, "after_cutoff", "after_cutoff"),   # 15:57: the window has closed
])
def test_late_window_from_utc_crons_across_dst(d, hh, mm, entry, late):
    s = sess(d)
    assert dl.entry_status(utc(d, hh, mm), s, PL)[0] == entry
    assert dl.late_submit_status(utc(d, hh, mm), s, PL)[0] == late


def test_late_window_edges_and_decision_cap():
    s = sess(EST_DAY)
    assert dl.entry_window(s, PL) == (ny(EST_DAY, 15, 0), ny(EST_DAY, 15, 57))
    assert dl.entry_window(s, LabParams()) == (ny(EST_DAY, 15, 0), ny(EST_DAY, 15, 48))   # CLS: unchanged
    st, w = dl.late_submit_status(ny(EST_DAY, 15, 49, 30), s, PL)
    assert st == "wait" and 30 <= w <= 35
    assert dl.late_submit_status(ny(EST_DAY, 15, 50), s, PL)[0] == "ok"
    assert dl.late_submit_status(ny(EST_DAY, 15, 56, 59), s, PL)[0] == "ok"
    assert dl.decision_time(ny(EST_DAY, 15, 52, 10), s, PL) == ny(EST_DAY, 15, 44)      # data at 15:44, as now


def test_early_close_skipped_by_default_and_the_late_window_shifts_with_the_close():
    s = sess(HALF_DAY, time(13, 0))
    assert dl.entry_status(ny(HALF_DAY, 12, 52), s, PL)[0] == "early_close"
    p = LabParams(paper_close_style="day_limit_late", trade_early_close=True)
    assert dl.entry_window(s, p) == (ny(HALF_DAY, 12, 0), ny(HALF_DAY, 12, 57))
    assert dl.late_submit_status(ny(HALF_DAY, 12, 49), s, p)[0] == "wait"
    assert dl.late_submit_status(ny(HALF_DAY, 12, 52), s, p)[0] == "ok"
    assert dl.late_submit_status(ny(HALF_DAY, 12, 57), s, p)[0] == "after_cutoff"
    assert dl.decision_time(ny(HALF_DAY, 12, 52), s, p) == ny(HALF_DAY, 12, 44)


def test_early_close_day_end_to_end_with_trade_early_close(tmp_path):
    d = HALF_DAY
    data = FakeLabData(history(d, {"QQQ": -0.02, "SPY": 0.01}))
    b = FakeBroker(cash=100_000.0, prices={"QQQ": 100.0, "SPY": 100.0}, now=ny(d, 12, 52), fill_day_on_submit=True,
                   early_closes={d: time(13, 0)}, holidays={date(2026, 11, 26)})
    p = LabParams(paper_close_style="day_limit_late", trade_early_close=True)
    rep = _lab(tmp_path, b, data, p).run()
    assert rep["entry_status"] == "ok", rep["entry_status"]
    assert rep["decision"]["decision_time"].startswith(f"{d}T12:44")
    assert {o.time_in_force for o in _buys(b, d)} == {"day"} and len(_buys(b, d)) == 2


# ====================================================================== the Monday failure, reproduced
def test_paper_cls_entries_expire_unfilled_in_the_fake_paper_mode(tmp_path):
    b, data, lab = _world(tmp_path, ny(EST_DAY, 15, 24), params=LabParams())       # the old CLS venue
    rep = lab.run()
    assert rep["entry_status"] == "ok" and [o.time_in_force for o in _buys(b)] == ["cls", "cls"]
    b.now = ny(EST_DAY, 16, 0)
    b.fill_auction({"QQQ": 98.0}, "cls")                     # paper: no real auction, the CLS buys expire
    assert not b.qty
    b.now = utc(NXT, 13, 50)
    rep = lab.run()
    st = json.loads(lab.state_path.read_text())
    assert {o["status"] for o in st["orders"] if o["kind"] == "entry"} == {"expired"}
    assert not dl.open_lots(st) and not [o for o in b.submitted if o.side is Side.SELL]
    f = dl.monitor_checks(st, dl.SessionInfo(NXT, ny(NXT, 9, 30), ny(NXT, 16, 0)), {}, ny(NXT, 16, 30), None,
                          lab.report_dir)
    assert [x["tier"] for x in f if x["id"] == "entry_not_filled"] == ["LOG"]


# ====================================================================== the late day-limit path
def test_1520_run_decides_and_sends_nothing_then_the_1552_run_sends_day_limits_that_fill(tmp_path):
    b, data, lab = _world(tmp_path, ny(EST_DAY, 15, 20))
    rep = lab.run()
    assert rep["entry_status"] == "decided_late_pending" and not b.submitted
    assert {e["kind"] for e in rep["events"]} == {"late_entry_pending"}
    st = json.loads(lab.state_path.read_text())
    sess_ = st["sessions"][str(EST_DAY)]
    assert sess_["close_style"] == "day_limit_late" and sess_["decision"]["decision_time"].startswith(
        f"{EST_DAY}T15:20")
    qty = sess_["sizing"]["qty"]
    b.now = ny(EST_DAY, 15, 36)                              # the :36 retry: still nothing to send
    assert lab.run()["entry_status"] == "decided_late_pending" and not b.submitted
    b.now = ny(EST_DAY, 15, 52)
    last = _px(data, "QQQ", EST_DAY, ny(EST_DAY, 15, 52))
    b.prices["QQQ"] = last
    rep = lab.run()
    assert rep["entry_status"] == "ok"
    buys = _buys(b)
    assert [(o.symbol, o.time_in_force, o.order_type) for o in buys] == [("QQQ", "day", "limit")] * 2
    assert all(o.limit_price == dl.late_limit_price(last, PL) for o in buys)
    assert sorted(o.qty for o in buys) == sorted(qty.values())               # the decision's sizing, unchanged
    assert all(o.client_order_id.endswith("-QQQ-bcls") for o in buys)       # the CLS leg's id: one per sleeve
    st = json.loads(lab.state_path.read_text())
    assert st["sessions"][str(EST_DAY)]["decision"]["decision_time"].startswith(f"{EST_DAY}T15:20")   # kept
    assert b.qty["QQQ"] == sum(qty.values()) and not [o for o in b.submitted if o.time_in_force == "cls"]
    b.now = ny(EST_DAY, 15, 55)                               # a retry (or the Mac's 15:53 run): idempotent, and
    rep = lab.run()                                           # the lot bought at 15:52 is held, not sold, not a block
    assert rep["orders"] == [] and len(_buys(b)) == 2 and rep["reconciliation"]["mismatch"] == {}
    assert not {"entries_blocked", "sleeve_holding", "residual_position"} & {e["kind"] for e in rep["events"]}
    # measurement: the fill vs the official CLOSE (the paper gap, measured honestly)
    data.auction["QQQ"] = pd.DataFrame({"open": [100.0], "close": [98.10]}, index=pd.DatetimeIndex([EST_DAY]))
    b.now = ny(EST_DAY, 16, 31)
    lab.run()
    st = json.loads(lab.state_path.read_text())
    e = [o for o in st["orders"] if o["kind"] == "entry"]
    assert all(o["auction_kind"] == "close" and o["auction_px"] == 98.10 for o in e)
    assert all(o["gap_bps"] == pytest.approx((last / 98.10 - 1) * 1e4) for o in e)
    rows = (lab.report_dir / "fill_realism.csv").read_text().splitlines()
    head = rows[0].split(",")
    assert head[-2:] == ["venue", "limit_price"]
    assert all(r.split(",")[head.index("venue")] == "day_limit_late" for r in rows[1:])


def test_a_single_run_at_1552_decides_with_data_capped_at_1544_and_sends(tmp_path):
    b, data, lab = _world(tmp_path, ny(EST_DAY, 15, 52, 20))
    b.prices["QQQ"] = _px(data, "QQQ", EST_DAY, ny(EST_DAY, 15, 52))
    rep = lab.run()
    assert rep["entry_status"] == "ok" and rep["decision"]["decision_time"].startswith(f"{EST_DAY}T15:44")
    assert len(_buys(b)) == 2 and b.qty["QQQ"] > 0


def test_a_run_at_1545_waits_for_1550_but_one_at_1540_does_not(tmp_path):
    sleeps: list[float] = []
    b, data, _ = _world(tmp_path, ny(EST_DAY, 15, 40))
    lab = _lab(tmp_path, b, data, sleeps=sleeps)
    assert lab.run()["entry_status"] == "decided_late_pending" and not sleeps and not b.submitted   # 10 min: no
    b.now = ny(EST_DAY, 15, 45)
    b.prices["QQQ"] = _px(data, "QQQ", EST_DAY, ny(EST_DAY, 15, 50))
    rep = lab.run()
    assert sleeps and 300 <= sleeps[0] <= 305 and rep["entry_status"] == "ok" and len(_buys(b)) == 2
    assert b.now >= ny(EST_DAY, 15, 50)


def test_after_1557_nothing_is_sent(tmp_path):
    b, data, lab = _world(tmp_path, ny(EST_DAY, 15, 20))
    lab.run()
    b.now = ny(EST_DAY, 15, 57, 30)
    rep = lab.run()
    assert rep["entry_status"] == "after_cutoff" and not b.submitted


def test_dry_run_shows_the_day_limits_without_sending(tmp_path):
    b, data, _ = _world(tmp_path, ny(EST_DAY, 15, 46))
    lab = _lab(tmp_path, b, data, execute=False)
    rep = lab.run()
    assert not b.submitted and [(o["tif"], o["order_type"], o["status"]) for o in rep["orders"]] == \
        [("day", "limit", "dry_run")] * 2


def test_a_late_limit_beyond_the_collar_stays_unfilled_and_the_lab_holds_nothing(tmp_path):
    b, data, lab = _world(tmp_path, ny(EST_DAY, 15, 52))
    b.prices["QQQ"] = _px(data, "QQQ", EST_DAY, ny(EST_DAY, 15, 52)) * 1.01     # price ran past the limit
    lab.run()
    assert len(_buys(b)) == 2 and "QQQ" not in b.qty
    b.now = ny(EST_DAY, 16, 0)
    for o in b.orders.values():                               # day orders end at the close
        if o["status"] == "accepted":
            o["status"] = "canceled"
    b.now = utc(NXT, 13, 50)
    lab.run()
    st = json.loads(lab.state_path.read_text())
    assert not dl.open_lots(st) and not [o for o in b.submitted if o.side is Side.SELL]


def test_a_partial_late_fill_is_one_lot_of_the_filled_qty_sold_exactly_next_morning(tmp_path):
    b, data, lab = _world(tmp_path, ny(EST_DAY, 15, 52))
    b.fill_day_on_submit = False
    b.prices["QQQ"] = _px(data, "QQQ", EST_DAY, ny(EST_DAY, 15, 52))
    lab.run()
    b.fill_auction({"QQQ": b.prices["QQQ"]}, "day", partial={"QQQ": 0.5})   # rest canceled at the close
    held = b.qty["QQQ"]
    b.now = utc(NXT, 13, 50)                                   # 08:50 EST
    lab.run()
    sells = [o for o in b.submitted if o.side is Side.SELL]
    assert [o.time_in_force for o in sells] == ["opg", "opg"] and sum(o.qty for o in sells) == pytest.approx(held)


# ====================================================================== no double position, by construction
def test_no_cls_order_is_ever_built_in_late_mode_across_every_run(tmp_path):
    b, data, lab = _world(tmp_path, ny(EST_DAY, 15, 20))
    for hh, mm in ((15, 20), (15, 36), (15, 44), (15, 52), (15, 55), (15, 56)):
        b.now = ny(EST_DAY, hh, mm)
        b.prices["QQQ"] = _px(data, "QQQ", EST_DAY, b.now)
        lab.run()
    assert len(_buys(b)) == 2 and {o.time_in_force for o in _buys(b)} == {"day"}


def test_a_cls_order_already_sent_is_never_topped_up_after_a_config_flip(tmp_path):
    b, data, cls_lab = _world(tmp_path, ny(EST_DAY, 15, 24), params=LabParams())
    cls_lab.run()                                              # 15:24: CLS buys (the old venue)
    assert [o.time_in_force for o in _buys(b)] == ["cls", "cls"]
    late = _lab(tmp_path, b, data, PL)                         # the release with day_limit_late lands mid-day
    b.now = ny(EST_DAY, 15, 52)
    rep = late.run()
    assert rep["orders"] == [] and len(_buys(b)) == 2          # same sleeves, same ids: nothing new


def test_even_with_the_state_lost_the_same_client_id_is_adopted_not_resent(tmp_path):
    b, data, cls_lab = _world(tmp_path, ny(EST_DAY, 15, 24), params=LabParams())
    cls_lab.run()
    cids = sorted(o.client_order_id for o in _buys(b))
    cls_lab.state_path.unlink()                                # the state is gone (paper-reports push lost)
    late = _lab(tmp_path, b, data, PL)
    b.now = ny(EST_DAY, 15, 52)
    b.prices["QQQ"] = _px(data, "QQQ", EST_DAY, b.now)
    late.run()
    assert len(_buys(b)) == 2                                  # adopted the CLS orders by id: no second order
    st = json.loads(late.state_path.read_text())
    assert sorted(o["cid"] for o in st["orders"] if o["kind"] == "entry") == cids
    with pytest.raises(DuplicateClientOrderId):                # and the broker itself refuses a second order
        b.submit_order(OrderRequest("QQQ", 1, Side.BUY, "day", cids[0], order_type="limit", limit_price=99.0))


# ====================================================================== sizing within cash
def _r(today, syms, today_r):
    days = weekday_sessions(today - timedelta(days=420), today)
    return {s: {d: (today_r if d == today else 0.0) for d in days} for s in syms}


def test_slot7_style_sizing_stays_within_cash_at_the_limit_with_margin_multiplier_1(tmp_path):
    p = LabParams(sleeves=(Sleeve("o_iwm", "overnight_hold", "IWM", 0.3),
                           Sleeve("o_tlt", "overnight_hold", "TLT", 0.3)), paper_close_style="day_limit_late")
    data = FakeLabData(_r(EST_DAY, ("IWM", "TLT"), 0.004))
    b = FakeBroker(cash=100_000.0, prices={"IWM": 100.0, "TLT": 100.0}, now=ny(EST_DAY, 15, 24),
                   margin_multiplier=1.0, fill_day_on_submit=True)
    lab = _lab(tmp_path, b, data, p, slot="slot7")
    lab.run()
    b.cash = 50_000.0                                          # cash fell between decision and submission
    b.now = ny(EST_DAY, 15, 52)
    for s in ("IWM", "TLT"):
        b.prices[s] = _px(data, s, EST_DAY, b.now)
    rep = lab.run()
    buys = _buys(b)
    assert len(buys) == 2 and "late_entry_resized" in {e["kind"] for e in rep["events"]}
    assert sum(o.qty * o.limit_price for o in buys) <= 50_000 * 0.97 + 1e-6      # never margin
    assert not [e for e in rep["events"] if e["kind"] == "submit_failed"]


# ====================================================================== slot7's real state after Monday
FIXTURE = REPO / "tests" / "fixtures" / "daylab_slot7_2026-11-02.json"
MON = date(2026, 11, 2)
TUE = date(2026, 11, 3)


def _slot7_monday(tmp_path):
    """slot7 as it stood after Monday's close: the state on paper-reports (entries "accepted", as last refreshed
    at 15:24) and the broker's truth: IWM expired after 78 filled @ 279.06, TLT expired 0 filled; 78 IWM held."""
    st = json.loads(FIXTURE.read_text())
    p = tmp_path / "state" / "slot7" / "daylab.json"
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps(st))
    b = FakeBroker(cash=100_000.0 - 78 * 279.06, positions={"IWM": 78.0}, prices={"IWM": 279.06, "TLT": 81.6,
                   "SPY": 755.0}, now=utc(TUE, 13, 50), opg_expire=True, opg_expire_market=True,
                   fill_day_on_submit=True, margin_multiplier=1.0)
    for o, filled, px in ((st["orders"][0], 78.0, 279.06), (st["orders"][1], 0.0, None)):
        oid = f"m{len(b.orders) + 1}"
        b.orders[oid] = {"id": oid, "client_order_id": o["cid"], "symbol": o["symbol"], "side": "buy",
                         "qty": o["qty"], "filled_qty": filled, "filled_avg_price": px, "status": "expired",
                         "tif": "cls", "submitted_at": datetime(2026, 11, 2, 20, 24, tzinfo=UTC),
                         "order_type": "market", "limit_price": None,
                         "filled_at": datetime(2026, 11, 2, 21, 0, tzinfo=UTC) if filled else None}
    p7 = LabParams.from_dict(load_slots().slot("slot7").params)
    return b, _lab(tmp_path, b, FakeLabData({}), p7, slot="slot7")


def test_slot7_exact_monday_state_sells_exactly_the_78_held_iwm_at_the_open_then_in_the_repair(tmp_path):
    b, lab = _slot7_monday(tmp_path)
    assert [o["status"] for o in json.loads(FIXTURE.read_text())["orders"]] == ["accepted", "accepted"]
    rep = lab.run()                                            # Tue 08:50 EST morning run
    assert rep["status"] == "ok" and rep["reconciliation"]["mismatch"] == {}
    sells = [o for o in b.submitted if o.side is Side.SELL]
    assert [(o.symbol, o.qty, o.time_in_force) for o in sells] == [("IWM", 78.0, "opg")]
    st = json.loads(lab.state_path.read_text())
    iwm, tlt = st["orders"][0], st["orders"][1]
    assert (iwm["status"], iwm["filled_qty"], iwm["fill_px"]) == ("expired", 78.0, 279.06)
    assert (tlt["status"], tlt["filled_qty"]) == ("expired", 0.0)
    assert [x["remaining"] for x in dl.open_lots(st)] == [78.0]
    b.now = ny(TUE, 9, 30)
    b.fill_auction({"IWM": 280.0}, "opg")                     # paper: the market OPG sell expires unfilled
    assert b.qty == {"IWM": 78.0}
    b.now = utc(TUE, 14, 45)                                   # 09:45 EST repair
    rep = lab.run("repair")
    mk = [o for o in b.submitted if o.side is Side.SELL and o.time_in_force == "day"]
    assert [(o.symbol, o.qty) for o in mk] == [("IWM", 78.0)]
    kinds = {e["kind"]: e["level"] for e in rep["events"]}
    assert kinds.get("opg_unfilled_exit") == "info" and "held_past_open" not in kinds
    assert "IWM" not in b.qty and "residual_position" not in kinds
    b.now = utc(TUE, 15, 0)                                    # 10:00: the next run refreshes the filled sell
    lab.run("repair")
    st = json.loads(lab.state_path.read_text())
    assert not dl.open_lots(st) and [t["qty"] for t in dl.trips(st)] == [78.0]


# ====================================================================== the GitHub gate (ops/precheck.py)
def _w(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def _gate_state(root, day, style="day_limit_late", sent=(), decided=True):
    sessions = {day: {"decision": {"sleeves": {}}, "close_style": style,
                      "sizing": {"qty": {"o_iwm": 106, "o_tlt": 365, "r_spy": 0}}}} if decided else {}
    orders = [{"session": day, "kind": "entry", "sleeve": n, "submitted": True} for n in sent]
    _w(root, "state/slot7/daylab.json", json.dumps({"orders": orders, "sessions": sessions}))
    _w(root, "reports/slot7/runs.log", f"{day}T15:20:30-05:00 execute phase=auto status=ok session={day} orders=0 "
                                       "entry=decided_late_pending exit=-\n")


@pytest.mark.parametrize("day, trig, hh, mm", [("2026-11-17", "52 20 * * 1-5", 15, 52),   # EST
                                                ("2026-07-14", "52 19 * * 1-5", 15, 52)])  # EDT
def test_gate_runs_the_late_trigger_only_while_a_late_entry_is_unsent(tmp_path, day, trig, hh, mm):
    src = PC.DirSource(tmp_path)
    y, mo, d = (int(x) for x in day.split("-"))
    at_ = datetime(y, mo, d, hh, mm, tzinfo=NY)
    _gate_state(tmp_path, day)
    assert PC.daylab_gate(src, "slot7", trig, at_)[0]                       # decided, nothing sent: run
    _gate_state(tmp_path, day, sent=("o_iwm",))
    assert PC.daylab_gate(src, "slot7", trig, at_)[0]                       # one sleeve still unsent
    _gate_state(tmp_path, day, sent=("o_iwm", "o_tlt"))
    assert not PC.daylab_gate(src, "slot7", trig, at_)[0]                   # all sent (r_spy sized 0)
    _gate_state(tmp_path, day, style="cls")
    assert not PC.daylab_gate(src, "slot7", trig, at_)[0]                   # a CLS lab: past its cutoff
    _gate_state(tmp_path, day, decided=False)
    assert PC.daylab_gate(src, "slot7", trig, at_)[0]                       # no decision yet: the run decides
    _gate_state(tmp_path, day)
    assert not PC.daylab_gate(src, "slot7", trig, datetime(y, mo, d, 15, 57, tzinfo=NY))[0]   # window closed


def test_gate_skips_the_late_trigger_in_the_other_dst_regime_and_still_skips_old_cls_retries(tmp_path):
    src = PC.DirSource(tmp_path)
    _gate_state(tmp_path, "2026-11-17")
    assert not PC.daylab_gate(src, "slot7", "52 19 * * 1-5", datetime(2026, 11, 17, 14, 52, tzinfo=NY))[0]
    assert not PC.daylab_gate(src, "slot7", "52 20 * * 1-5", datetime(2026, 7, 14, 16, 52, tzinfo=NY))[0]
    # the :36 retry in the entry window: decided (late entries wait for 15:50), nothing unsent yet: skip
    assert not PC.daylab_gate(src, "slot7", "36 20 * * 1-5", datetime(2026, 11, 17, 15, 36, tzinfo=NY))[0]


def test_workflow_has_a_late_entry_cron_in_both_dst_regimes():
    wf = yaml.safe_load((REPO / ".github" / "workflows" / "daylab.yml").read_text())
    crons = [c["cron"] for c in wf[True]["schedule"]]
    assert {"52 19 * * 1-5", "52 20 * * 1-5"} <= set(crons) and set(PC.LAB_LATE_TRIGGERS) <= set(crons)
    for d in (EDT_DAY, EST_DAY):
        ets = [utc(d, int(c.split()[1]), int(c.split()[0])).astimezone(NY).time() for c in crons]
        assert any(time(15, 50) <= t < time(15, 56) for t in ets), d


# ====================================================================== the Mac fallback: close phase + dispatch
ENV7 = {"ALPACA_PAPER4_API_KEY": "k4", "ALPACA_PAPER4_SECRET_KEY": "s4", "ALPACA_PAPER7_API_KEY": "k7",
        "ALPACA_PAPER7_SECRET_KEY": "s7"}


def _fs(d, close=time(16, 0)):
    return fb.Session(d, datetime.combine(d, time(9, 30), NY), datetime.combine(d, close, NY))


@pytest.mark.parametrize("d", [date(2026, 11, 17), date(2026, 7, 14)])
def test_fallback_close_phase_windows_and_dispatch_window(d):
    s = _fs(d)
    lo, hi = fb.windows("close", s)["daylab_close"]
    assert (f"{lo:%H:%M}", f"{hi:%H:%M}") == ("15:53", "15:57")
    dlo, dhi = fb.dispatch_window("close", s)
    assert (f"{dlo:%H:%M}", f"{dhi:%H:%M}") == ("15:46", "15:49")
    # a run dispatched at 15:46-15:49 starts its engine around 15:50 (it waits for the window itself)
    assert dhi <= lo - timedelta(minutes=4) and dlo >= s.close - timedelta(minutes=PL.decision_cap_offset_min - 2)
    early = _fs(d, time(13, 0))
    assert f"{fb.windows('close', early)['daylab_close'][0]:%H:%M}" == "12:53"


def test_fallback_close_plan_runs_only_unsent_late_labs(tmp_path):
    cfg = load_slots()
    d = date(2026, 11, 17)
    day = str(d)
    jobs = {j.name: j for j in fb.plan("close", datetime.combine(d, time(15, 53, 30), NY), _fs(d), None, cfg,
                                       tmp_path, ENV7)}
    assert {j.kind for j in jobs.values()} == {"daylab_close"} and jobs["daylab_close:slot7"].action == "run"
    _gate_state(tmp_path, day, sent=("o_iwm", "o_tlt"))
    jobs = {j.name: j for j in fb.plan("close", datetime.combine(d, time(15, 53, 30), NY), _fs(d), None, cfg,
                                       tmp_path, ENV7)}
    assert jobs["daylab_close:slot7"].action == "present"
    _gate_state(tmp_path, day, sent=("o_iwm",))
    j = {j.name: j for j in fb.plan("close", datetime.combine(d, time(15, 53, 30), NY), _fs(d), None, cfg,
                                    tmp_path, ENV7)}["daylab_close:slot7"]
    assert j.action == "run"
    argv = fb.commands(j, fb.Paths.default(), Path("/out"), dry_run=False, now_arg=None)[0]
    assert argv[2:5] == ["alpha_bot.execution.daylab", "run", "--slot"] and argv[-4:-2] == ["--phase", "auto"]
    late = {j.name: j for j in fb.plan("close", datetime.combine(d, time(15, 58), NY), _fs(d), None, cfg,
                                       tmp_path, ENV7)}["daylab_close:slot7"]
    assert late.action == "skip" and "too late" in late.reason
    half = {j.name: j for j in fb.plan("close", datetime.combine(d, time(12, 54), NY), _fs(d, time(13, 0)), None,
                                       cfg, tmp_path, ENV7)}["daylab_close:slot7"]
    assert half.action == "skip" and "early-close" in half.reason
    assert fb.dispatch_requests("close", [j]) == [("daylab.yml", {"execute": "true", "phase": "auto",
                                                                  "ref": "last-green"})]


def test_fallback_close_skips_a_cls_lab(tmp_path):
    cfg = load_slots()
    for lab in cfg.lab_slots().values():
        object.__setattr__(lab, "params", {k: v for k, v in lab.params.items() if k != "paper_close_style"})
    d = date(2026, 11, 17)
    jobs = fb.plan("close", datetime.combine(d, time(15, 54), NY), _fs(d), None, cfg, tmp_path, ENV7)
    assert jobs and all(j.action == "skip" and "CLS lab" in j.reason for j in jobs)


def test_launchd_close_agent_and_dispatch_starts_cover_the_window_in_both_dst_regimes():
    p = plistlib.loads((REPO / "ops/launchd/com.alphabot.fallback.close.plist").read_bytes())
    assert p["Label"] == "com.alphabot.fallback.close" and p["ProgramArguments"][-2:] == ["--phase", "close"]
    starts = sorted({(c["Hour"], c["Minute"]) for c in p["StartCalendarInterval"]})
    assert starts == [(12, 53), (12, 55)] and {c["Weekday"] for c in p["StartCalendarInterval"]} == {1, 2, 3, 4, 5}
    dp = plistlib.loads((REPO / "ops/launchd/com.alphabot.fallback.dispatch.plist").read_bytes())
    dstarts = {(c["Hour"], c["Minute"]) for c in dp["StartCalendarInterval"]}
    for d in (date(2026, 11, 17), date(2026, 7, 14)):
        s = _fs(d)
        lo, hi = fb.windows("close", s)["daylab_close"]
        assert any(lo <= datetime.combine(d, time(h, m), LA).astimezone(NY) < hi for h, m in starts)
        dlo, dhi = fb.dispatch_window("close", s)
        assert any(dlo <= datetime.combine(d, time(h, m), LA).astimezone(NY) < dhi for h, m in dstarts)
    for name in ("install_fallback.sh", "uninstall_fallback.sh"):
        assert "afternoon close evening dispatch" in (REPO / "scripts" / name).read_text()
