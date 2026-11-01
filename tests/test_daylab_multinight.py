"""Day-trade lab: multi-night lots with a closing-auction exit (sleeve type ``tlt_month_end``, LAB-TME).

Per-sleeve lots (a multi-night lot blocks only its own sleeve), the CLS exit on the month's last session from
the Alpaca calendar (Friday, holiday and 13:00 early-close month-ends), the missed exit (sold at the next
opportunity, alerted, HALT_SAFE in the monitor), a partly filled CLS exit, a crash between intent and submit,
never-borrow sizing with concurrent lots at max_margin_multiplier 1, fill realism of CLS sells, and a replay
showing the one-night sleeves behave exactly as before. slot7's committed config is NOT switched (the swap is
a draft pre-registration). Offline (FakeBroker + fake lab data)."""
from __future__ import annotations

import json
from datetime import date, time, timedelta

import daylab_replay as R
import pandas as pd
import pytest
from test_daylab import FakeLabData, ny

from alpha_bot.execution import daylab as dl
from alpha_bot.execution.base import SessionInfo
from alpha_bot.execution.daylab import DayLab, LabParams
from alpha_bot.execution.fake import FakeBroker, weekday_sessions
from alpha_bot.execution.slots import load_slots
from alpha_bot.strategies.intraday import month_position

TG = date(2026, 11, 26)                                  # Thanksgiving; 11-27 closes at 13:00
HOL, EARLY = {TG, date(2026, 12, 25), date(2027, 1, 1)}, {date(2026, 11, 27): time(13, 0)}
T3, T2, T1, T = date(2026, 11, 24), date(2026, 11, 25), date(2026, 11, 27), date(2026, 11, 30)
NXT = date(2026, 12, 1)


def tme_params(**extra) -> LabParams:
    """slot7's sleeves with `o_tlt` swapped for LAB-TME: the planned (not yet registered) config."""
    sl = dict(load_slots().slot("slot7").params["sleeves"])
    sl.pop("o_tlt")
    sl["tme_tlt"] = {"strategy": "tlt_month_end", "symbol": "TLT", "fraction": 0.30}
    sl.update(extra)
    return LabParams.from_dict({"sleeves": sl, "feed": "iex", "capital_cap": 100000, "cash_buffer": 0.03})


PT = tme_params()


def _data(days) -> FakeLabData:
    r = {s: {d: 0.0 for d in days} for s in ("SPY", "IWM", "TLT")}
    return FakeLabData(r)


def make(tmp_path, params=PT, holidays=HOL, early=EARLY, now=None, **kw):
    b = FakeBroker(cash=100_000.0, prices={"SPY": 100.0, "IWM": 100.0, "TLT": 100.0}, now=now or ny(T3, 15, 20),
                   holidays=holidays, early_closes=early, **kw)
    days = weekday_sessions(date(2025, 9, 1), date(2031, 1, 31), holidays)
    lab = DayLab(params, b, _data(days), state_dir=tmp_path / "state" / "slot7",
                 report_dir=tmp_path / "reports" / "slot7", slot="slot7", execute=True, log=lambda _m: None,
                 sleep=lambda _s: None)
    return b, lab


def at(b, lab, d, hh, mm, phase="auto"):
    b.now = ny(d, hh, mm)
    rep = lab.run(phase)
    assert rep["status"] == "ok", rep.get("error")
    return rep


def close_fill(b, d, prices=None, partial=None):
    b.now = ny(d, 16, 0)
    p = prices or {"SPY": 100.0, "IWM": 100.0, "TLT": 100.0}
    b.fill_auction(p, "cls", partial=partial)
    b.set_close(p)


def sells(b, sym="TLT", tif=None):
    return [o for o in b.submitted if o.side.value == "sell" and o.symbol == sym
            and (tif is None or o.time_in_force == tif)]


def tlt(rep: dict) -> list[dict]:
    return [o for o in rep["orders"] if o["symbol"] == "TLT"]


def state(lab) -> dict:
    return json.loads(lab.state_path.read_text())


# ====================================================================== calendar (pure)
def test_month_info_matches_the_research_month_position():
    days = weekday_sessions(date(2026, 1, 1), date(2030, 12, 31), HOL | {date(2027, 5, 31), date(2028, 2, 29)})
    pos = month_position(pd.DatetimeIndex(days))
    for d in days:
        m = dl.month_info(d, days)
        if d >= date(2030, 12, 1):
            assert m["from_end"] is None                      # the calendar doesn't reach January 2031
            continue
        assert m["from_end"] == pos.loc[pd.Timestamp(d), "from_end"] and m["k"] == pos.loc[pd.Timestamp(d), "k"]
    assert dl.month_info(date(2026, 11, 28), days)["from_end"] is None                  # a Saturday


@pytest.mark.parametrize("cal_end, holidays, entry, exit_", [
    (date(2027, 5, 14), set(), date(2027, 4, 27), "2027-04-30"),                 # month ends on a Friday
    (date(2027, 6, 14), {date(2027, 5, 31)}, date(2027, 5, 25), "2027-05-28"),   # Memorial Day is the 31st
    (date(2026, 12, 14), {TG}, T3, "2026-11-30"),                                # Thanksgiving inside T−3..T
])
def test_entry_day_is_t_minus_3_from_the_exchange_calendar(cal_end, holidays, entry, exit_):
    days = weekday_sessions(entry - timedelta(days=40), cal_end, holidays)
    sl = PT.sleeves[-1]
    info = {"last_price": 100.0}
    for d in days:
        if d.month != entry.month or d.year != entry.year:
            continue
        sig = dl.SLEEVE_TYPES["tlt_month_end"].signal(info | {"month": dl.month_info(d, days)}, sl, PT)
        assert sig["signal"] == (d == entry), d
        if d == entry:
            assert sig["exit_session"] == exit_ and sig["nights"] == 3 and sig["reason"] == "month_end_entry"
    cut = days[:days.index(entry) + 4]                       # the calendar ends at T: the next month isn't in view
    short = dl.SLEEVE_TYPES["tlt_month_end"].signal(info | {"month": dl.month_info(entry, cut)}, sl, PT)
    assert short["reason"] == "calendar_short" and not short["signal"]      # never guesses T


@pytest.mark.parametrize("opt, msg", [(2.5, "whole number"), (0, "hold_sessions"), (6, "hold_sessions")])
def test_hold_sessions_is_validated(opt, msg):
    with pytest.raises(ValueError, match=msg):
        tme_params(tme_tlt={"strategy": "tlt_month_end", "symbol": "TLT", "fraction": 0.3, "hold_sessions": opt})


def test_lot_plan():
    s = SessionInfo(T, ny(T, 9, 30), ny(T, 16, 0))
    e = {"exit_session": str(T)}
    assert dl.lot_plan({}, s, ny(T, 8, 50), PT) == "next_open"                   # every lot of the first labs
    assert dl.lot_plan({"exit_session": str(NXT)}, s, ny(T, 15, 20), PT) == "hold"
    assert dl.lot_plan(e, s, ny(T, 8, 50), PT) == "hold"                         # before the open
    assert dl.lot_plan(e, s, ny(T, 9, 45), PT) == dl.lot_plan(e, s, ny(T, 15, 47), PT) == "cls"
    assert dl.lot_plan(e, s, ny(T, 15, 48), PT) == "overdue"                    # past our CLS cutoff
    assert dl.lot_plan({"exit_session": str(T1)}, s, ny(T, 8, 50), PT) == "overdue"
    half = SessionInfo(T1, ny(T1, 9, 30), ny(T1, 13, 0))
    assert dl.lot_plan({"exit_session": str(T1)}, half, ny(T1, 12, 47), PT) == "cls"
    assert dl.lot_plan({"exit_session": str(T1)}, half, ny(T1, 12, 48), PT) == "overdue"


# ====================================================================== the full cycle, Thanksgiving month
def _enter(tmp_path, **kw):
    b, lab = make(tmp_path, **kw)
    rep = at(b, lab, T3, 15, 20)
    tme = [o for o in rep["orders"] if o["sleeve"] == "tme_tlt"]
    assert len(tme) == 1 and tme[0]["exit_session"] == str(T) and tme[0]["nights"] == 3 and tme[0]["tif"] == "cls"
    close_fill(b, T3)
    return b, lab


def test_multi_night_lot_does_not_block_one_night_entries_and_exits_in_the_month_end_close(tmp_path):
    b, lab = _enter(tmp_path)
    held = b.qty["TLT"]
    assert sorted(o.symbol for o in b.submitted) == ["IWM", "TLT"]          # r_spy: no prev close → flat
    # T−2 morning: only the one-night lot is sold; TLT is an explained position (no residual sale)
    rep = at(b, lab, T2, 8, 50)
    assert [o["symbol"] for o in rep["orders"]] == ["IWM"] and rep["reconciliation"]["mismatch"] == {}
    assert not {"residual_position", "held_past_open"} & {e["kind"] for e in rep["events"]}
    b.now = ny(T2, 9, 30)
    b.fill_auction({"IWM": 100.0}, "opg")
    rep = at(b, lab, T2, 15, 20)                                             # one-night entries go on
    assert rep["entry_status"] == "ok" and [o["symbol"] for o in rep["orders"]] == ["IWM"]
    assert rep["decision"]["sleeves"]["tme_tlt"]["reason"] == "not_entry_day (T-2)"
    close_fill(b, T2)
    at(b, lab, T1, 8, 50)                                                    # 13:00 close: OPG IWM, no entries
    b.now = ny(T1, 9, 30)
    b.fill_auction({"IWM": 100.0}, "opg")
    assert at(b, lab, T1, 12, 20)["entry_status"] == "early_close"
    # T: nothing for TLT before the open; the post-open run sends the CLS sell; the afternoon one-night entry
    # goes on next to it, and no second sell is sent
    assert not at(b, lab, T, 8, 50)["orders"] and b.qty["TLT"] == held
    rep = at(b, lab, T, 9, 45, "repair")
    assert [(o["symbol"], o["tif"], o["qty"]) for o in rep["orders"]] == [("TLT", "cls", held)]
    assert rep["orders"][0]["cid"].endswith("-TLT-sc11241") and rep["orders"][0]["exit_plan"] == "scheduled_close"
    rep = at(b, lab, T, 15, 20)
    assert rep["entry_status"] == "ok" and [o["symbol"] for o in rep["orders"]] == ["IWM"]
    assert len(sells(b)) == 1 and not at(b, lab, T, 15, 36)["orders"]
    close_fill(b, T, {"SPY": 100.0, "IWM": 100.0, "TLT": 101.0})
    assert "TLT" not in b.qty
    # fill realism: the CLS sell against the official close of T, the trip close(T−3) → close(T)
    auction = pd.DataFrame({"open": [99.0, 100.0], "close": [100.2, 100.8]}, index=pd.DatetimeIndex([T3, T]))
    lab.data.auction = {"TLT": auction}
    b.now = ny(T, 17, 30)
    out = dl.run_lab_monitor(PT, b, lab.data, root=tmp_path, slot="slot7", now=b.now, weekly="force")
    st = state(lab)
    sell = next(o for o in st["orders"] if o["symbol"] == "TLT" and o["side"] == "sell")
    assert sell["auction_kind"] == "close" and sell["cost_bps"] == pytest.approx(-(101.0 / 100.8 - 1) * 1e4)
    trip = next(t for t in dl.trips(st) if t["sleeve"] == "tme_tlt")
    assert (trip["exit_auction"], trip["nights"], trip["late_exit"]) == ("close", 3, False)
    assert trip["auction_ret_bps"] == pytest.approx((100.8 / 100.2 - 1) * 1e4)
    rows = (tmp_path / "reports" / "slot7" / "fill_realism.csv").read_text().splitlines()
    assert any(",TLT,exit,sell,cls," in r for r in rows)
    assert "exit_auction,nights" in (tmp_path / "reports" / "slot7" / "trips.csv").read_text().splitlines()[0]
    assert out["health"]["open_alerts"] == [] and out["health"]["lab"]["total"]["close_sells"]["n"] == 1
    assert "Sells at the close: 1 fill(s)" in out["weekly"] and "sells in a closing auction" in out["weekly"]


def test_same_symbol_one_night_and_multi_night_lots_are_sold_separately(tmp_path):
    p = LabParams.from_dict({"sleeves": {"o_tlt": {"strategy": "overnight_hold", "symbol": "TLT", "fraction": 0.3},
                                         "tme_tlt": {"strategy": "tlt_month_end", "symbol": "TLT", "fraction": 0.3}}})
    b, lab = make(tmp_path, params=p)
    at(b, lab, T3, 15, 20)
    close_fill(b, T3)
    rep = at(b, lab, T2, 8, 50)
    q = {o["sleeve"]: o["filled_qty"] for o in state(lab)["orders"] if o["kind"] == "entry"}
    assert q["o_tlt"] >= 1 and q["tme_tlt"] >= 1
    assert [(o["sleeve"], o["qty"], o["tif"]) for o in rep["orders"]] == [("o_tlt", q["o_tlt"], "opg")]
    b.now = ny(T2, 9, 30)
    b.fill_auction({"TLT": 100.0}, "opg")
    assert b.qty["TLT"] == q["tme_tlt"]
    rep = at(b, lab, T2, 9, 45, "repair")
    assert rep["orders"] == [] and "residual_position" not in {e["kind"] for e in rep["events"]}


def test_a_sleeve_holding_a_lot_does_not_enter_again(tmp_path):
    b, lab = _enter(tmp_path)
    st = state(lab)
    for o in st["orders"]:                                 # pretend the lot is planned to run into December
        if o["sleeve"] == "tme_tlt":
            o["exit_session"] = "2026-12-31"
    lab.state_path.write_text(json.dumps(st))
    for d in (T2, T1, T, NXT):
        at(b, lab, d, 8, 50)
        b.now = ny(d, 9, 30)
        b.fill_auction({"IWM": 100.0}, "opg")
    rep = at(b, lab, date(2026, 12, 28), 15, 20)           # December's T−3: the signal is on, the sleeve holds
    assert rep["decision"]["sleeves"]["tme_tlt"]["signal"] and rep["entry_status"] == "ok"
    assert "sleeve_holding" in {e["kind"] for e in rep["events"]}
    assert [o["symbol"] for o in rep["orders"]] == ["IWM"]


# ====================================================================== early close, missed runs, partials
@pytest.fixture
def half_day_month_end(tmp_path):
    """November 2030: Thanksgiving on the 28th, the 29th (Friday) closes at 13:00 and ends the month."""
    hol, early = {date(2030, 11, 28)}, {date(2030, 11, 29): time(13, 0)}
    b, lab = make(tmp_path, holidays=hol, early=early, now=ny(date(2030, 11, 25), 15, 20))
    rep = at(b, lab, date(2030, 11, 25), 15, 20)
    assert next(o for o in rep["orders"] if o["sleeve"] == "tme_tlt")["exit_session"] == "2030-11-29"
    close_fill(b, date(2030, 11, 25))
    return b, lab, date(2030, 11, 29)


def test_early_close_month_end_sells_in_its_1300_closing_auction(half_day_month_end):
    b, lab, e = half_day_month_end
    assert not sells(b) and not tlt(at(b, lab, e, 8, 50))
    rep = at(b, lab, e, 10, 50)                            # the 09:50 EDT-cron slot, late: still before 12:48
    assert [o["tif"] for o in tlt(rep)] == ["cls"]
    assert not at(b, lab, e, 15, 20)["orders"]             # the afternoon cron arrives after the 13:00 close


def test_early_close_month_end_past_the_cls_cutoff_sells_at_market_with_an_alert(half_day_month_end):
    b, lab, e = half_day_month_end
    rep = at(b, lab, e, 12, 50)                            # CLS cutoff passed, market open until 13:00
    assert [(o["tif"], o["late"]) for o in tlt(rep)] == [("day", True)]
    assert "scheduled_exit_missed" in {e_["kind"] for e_ in rep["events"] if e_["level"] == "alert"}


def test_missed_exit_day_is_sold_at_the_next_open_alerted_and_flagged(tmp_path):
    b, lab = _enter(tmp_path)
    for d in (T2, T1):
        at(b, lab, d, 8, 50)
        b.now = ny(d, 9, 30)
        b.fill_auction({"IWM": 100.0}, "opg")
    held = b.qty["TLT"]
    root = tmp_path
    b.now = ny(T, 17, 30)                                   # every run of T was missed
    out = dl.run_lab_monitor(PT, b, lab.data, root=root, slot="slot7", now=b.now, weekly="off")
    assert "scheduled_exit_missed" in out["health"]["open_alerts"] and out["health"]["tier"] == "HALT_SAFE"
    assert "held_past_open" not in out["health"]["open_alerts"]
    rep = at(b, lab, NXT, 8, 50)
    assert [(o["symbol"], o["tif"], o["qty"], o["late"]) for o in rep["orders"]] == [("TLT", "opg", held, True)]
    assert any(e["kind"] == "scheduled_exit_missed" and e["level"] == "alert" for e in rep["events"])
    b.now = ny(NXT, 9, 30)
    b.fill_auction({"TLT": 100.0}, "opg")
    b.now = ny(NXT, 17, 30)
    out = dl.run_lab_monitor(PT, b, lab.data, root=root, slot="slot7", now=b.now, weekly="off")
    assert "scheduled_exit_missed" not in out["health"]["open_alerts"]
    assert next(t for t in dl.trips(state(lab)) if t["sleeve"] == "tme_tlt")["late_exit"]


def test_missed_exit_found_after_the_next_open_is_sold_at_market(tmp_path):
    b, lab = _enter(tmp_path)
    b.qty.pop("IWM")                                        # (the one-night lot is irrelevant here)
    st = state(lab)
    st["orders"] = [o for o in st["orders"] if o["symbol"] == "TLT"]
    lab.state_path.write_text(json.dumps(st))
    rep = at(b, lab, NXT, 9, 45, "repair")
    assert [(o["tif"], o["late"]) for o in rep["orders"]] == [("day", True)]
    assert "scheduled_exit_missed" in {e["kind"] for e in rep["events"]}


def test_partly_filled_cls_exit_sells_the_rest_next_morning_as_info(tmp_path):
    b, lab = _enter(tmp_path)
    for d in (T2, T1):
        at(b, lab, d, 8, 50)
        b.now = ny(d, 9, 30)
        b.fill_auction({"IWM": 100.0}, "opg")
    held = b.qty["TLT"]
    at(b, lab, T, 9, 45, "repair")
    close_fill(b, T, partial={"TLT": 0.5})
    left = b.qty["TLT"]
    assert 0 < left < held
    rep = at(b, lab, NXT, 8, 50)
    assert [(o["symbol"], o["tif"], o["qty"]) for o in rep["orders"]] == [("TLT", "opg", left)]
    ev = {e["kind"]: e["level"] for e in rep["events"]}
    assert ev.get("cls_partial_exit") == "info" and "scheduled_exit_missed" not in ev


def test_cls_exit_that_crashed_mid_submit_is_found_not_sent_twice(tmp_path):
    b, lab = _enter(tmp_path)
    for d in (T2, T1):
        at(b, lab, d, 8, 50)
        b.now = ny(d, 9, 30)
        b.fill_auction({"IWM": 100.0}, "opg")
    real = b.submit_order

    def lands_then_dies(order):
        real(order)
        raise RuntimeError("runner killed")                 # not a BrokerError: the intent stays "planned"

    b.submit_order = lands_then_dies
    b.now = ny(T, 9, 45)
    assert lab.run("repair")["status"] == "error"
    b.submit_order = real
    assert [o["status"] for o in state(lab)["orders"] if o["kind"] == "exit" and o["symbol"] == "TLT"] == ["planned"]
    at(b, lab, T, 15, 20)
    assert len(sells(b)) == 1


def test_failed_cls_exit_is_retried_by_the_next_run(tmp_path):
    from alpha_bot.execution.base import BrokerError

    b, lab = _enter(tmp_path)
    for d in (T2, T1):
        at(b, lab, d, 8, 50)
        b.now = ny(d, 9, 30)
        b.fill_auction({"IWM": 100.0}, "opg")
    b.fail["submit_order"] = [BrokerError("boom", 500)]
    rep = at(b, lab, T, 9, 45, "repair")
    assert "submit_failed" in {e["kind"] for e in rep["events"]} and not sells(b)
    rep = at(b, lab, T, 15, 20)
    assert [o.client_order_id[-7:] for o in sells(b, tif="cls")] == ["sc11242"]


# ====================================================================== sizing: never borrow
def test_concurrent_lots_never_reserve_more_than_cash_at_margin_multiplier_1(tmp_path):
    b, lab = _enter(tmp_path, margin_multiplier=1.0)
    b.now = ny(T2, 8, 50)
    lab.run()
    b.now = ny(T2, 9, 30)
    b.fill_auction({"IWM": 100.0}, "opg")
    b.set_close({"TLT": 140.0})                              # the held lot grew: equity up, cash unchanged
    b.prices["TLT"] = 140.0
    spy = pd.DataFrame({"open": [110.0], "close": [110.0]}, index=pd.DatetimeIndex([T3]))
    lab.data.auction = {"SPY": spy}                          # SPY at 100 vs 110: a down day, r_spy buys too
    rep = at(b, lab, T2, 15, 20)
    sz = state(lab)["sessions"][str(T2)]["sizing"]
    assert set(sz["qty"]) == {"r_spy", "o_iwm"} and not {"submit_failed"} & {e["kind"] for e in rep["events"]}
    reserve = sum(q * 100.0 * (1 + PT.reserve_buffer) for q in sz["qty"].values())
    assert reserve <= sz["cash"] * (1 - PT.cash_buffer) + 1e-6 and sz["equity"] > sz["cash"]


# ====================================================================== the one-night sleeves are unchanged
def test_one_night_sleeves_replay_exactly_as_before_multi_night_lots():
    """slot4's and slot7's committed sleeves through 4 weeks of random runs, partial fills, a holiday and an
    early close: every run, event and order is identical to the engine before this change (golden file)."""
    assert R.all_replays(dl) == json.loads(R.FIXTURE.read_text())


@pytest.mark.parametrize("seed", R.SEEDS)
def test_tme_replay_has_no_errors_and_every_tlt_lot_ends_at_its_month_end(seed):
    out = R.replay(dl, PT, seed)
    assert all(r["status"] == "ok" for r in out["runs"])
    kinds = {e for r in out["runs"] for e in r["events"]}
    assert not {"submit_failed", "reconcile_mismatch", "residual_position", "lot_not_at_broker"} & kinds
    tlt = [o for o in out["orders"] if o["symbol"] == "TLT"]
    assert [o["session"] for o in tlt if o["side"] == "buy"] == [str(T3)]
    ex = [o for o in tlt if o["side"] == "sell" and o["filled_qty"]]
    assert sum(o["filled_qty"] for o in ex) == next(o["filled_qty"] for o in tlt if o["side"] == "buy")
    assert ex[0]["session"] == str(T) and ex[0]["tif"] == "cls" or "scheduled_exit_missed" in kinds


def test_slot7_config_is_not_switched_yet():
    s7 = [(s.name, s.strategy) for s in LabParams.from_dict(load_slots().slot("slot7").params).sleeves]
    assert ("o_tlt", "overnight_hold") in s7 and all(st != "tlt_month_end" for _, st in s7)
