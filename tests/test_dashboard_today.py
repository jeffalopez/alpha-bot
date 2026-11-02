"""The dashboard's "Today" section (monitor/dashboard.py today_lines) on synthetic paper-reports trees:
first day (bootstrap buys, clipped legs), a top-up day with a partial fill, a lab's overnight trade, missing
reports, and the optional execution telemetry (reports/<slot>/execution.csv)."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from test_dashboard import _mobile_ok

from alpha_bot.execution.slots import load_slots
from alpha_bot.monitor.combined import run_combined
from alpha_bot.monitor.dashboard import DASHBOARD, holdings_words, run_dashboard, trade_words

NY = ZoneInfo("America/New_York")
MON, TUE = date(2026, 11, 2), date(2026, 11, 3)


def _w(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj) if not isinstance(obj, str) else obj)


def _order(slot: str, d: date, sym: str, side: str, qty: float, px: float, status: str = "submitted") -> dict:
    return {"symbol": sym, "side": side, "qty": qty, "est_price": px, "est_notional": qty * px, "tif": "opg",
            "client_order_id": f"{slot}-{d}-{sym}-{side}", "status": status, "order_type": "limit"}


def _fill(o: dict, filled: float | None = None, status: str | None = None) -> dict:
    q = o["qty"] if filled is None else filled
    return {"client_order_id": o["client_order_id"], "symbol": o["symbol"], "side": o["side"], "qty": o["qty"],
            "status": status or ("filled" if q >= o["qty"] else "canceled"), "filled_qty": q,
            "filled_avg_price": o["est_price"], "order_type": "limit"}


def _account(root: Path, slot: str, strategy: str, d: date, orders: list[dict], fills: list[dict] | None,
             equity: tuple[float, float] | None, spy: float | None = None, holdings: dict | None = None,
             positions: dict | None = None, **rep) -> None:
    """One trading account's day: reports/<slot>/<d>.{json,md}, health/<slot>.json, state equity log."""
    eqlog = {str(d - timedelta(days=1)): 100000.0, str(d): (equity or (0, 100000.0))[1]}
    _w(root / "state" / slot / f"{strategy}.json", {"equity_log": eqlog})
    _w(root / "reports" / slot / f"{d}.json", {"mode": "execute", "strategy": strategy, "fill_date": str(d),
                                               "status": "ok", "orders": orders, "positions": positions or {},
                                               "account": {"equity": 100000.0, "cash": 100000.0}, **rep})
    _w(root / "reports" / slot / f"{d}.md", "# report\n")
    h = {"day": str(d), "health": "green", "tier": "OK", "open_alerts": []}
    if equity:
        h["today_broker"] = {"equity": equity[1], "last_equity": equity[0], "cash": 500.0, "orders": fills,
                             "day_returns": {"SPY": spy} if spy is not None else {}}
    if holdings:
        h["metrics"] = {"holdings": {"source": "broker", **holdings}}
    _w(root / "health" / f"{slot}.json", h)


def _lab(root: Path, d: date, prev: date) -> None:
    e1 = {"cid": "e1", "kind": "entry", "sleeve": "l2_qqq", "symbol": "QQQ", "side": "buy", "tif": "cls", "qty": 50,
          "filled_qty": 50, "fill_px": 500.0, "session": str(prev), "submitted": True, "status": "filled",
          "auction_px": 500.0}
    x1 = {"cid": "x1", "kind": "exit", "sleeve": "l2_qqq", "symbol": "QQQ", "side": "sell", "tif": "opg", "qty": 50,
          "filled_qty": 50, "fill_px": 501.0, "session": str(d), "submitted": True, "status": "filled", "lot": "e1",
          "auction_px": 501.2, "cost_bps": 4.0}
    e2 = {"cid": "e2", "kind": "entry", "sleeve": "l2_qqq", "symbol": "QQQ", "side": "buy", "tif": "cls", "qty": 60,
          "filled_qty": 60, "fill_px": 502.0, "session": str(d), "submitted": True, "status": "filled",
          "auction_px": 502.0, "cost_bps": 0.0}
    e3 = {"cid": "e3", "kind": "entry", "sleeve": "l1_spy", "symbol": "SPY", "side": "buy", "tif": "cls", "qty": 45,
          "filled_qty": 20, "fill_px": 680.0, "session": str(d), "submitted": True, "status": "canceled"}
    _w(root / "state" / "slot4" / "daylab.json", {"version": 1, "strategy": "daylab", "orders": [e1, x1, e2, e3],
                                                  "sessions": {}, "equity_log": {str(prev): {"pm": 100000.0},
                                                                                 str(d): {"am": 100050.0,
                                                                                          "pm": 100100.0}}})
    _w(root / "reports" / "slot4" / f"{d}-pm.md", "# lab\n")
    _w(root / "health" / "slot4.json", {"day": str(d), "slot": "slot4", "role": "daylab", "health": "green",
                                        "tier": "OK", "open_alerts": [], "status": "ok"})


def _render(root: Path, d: date) -> str:
    cfg = load_slots()
    run_combined(root, cfg, d, weekly="off")
    text = run_dashboard(root, cfg, datetime.combine(d, datetime.min.time(), NY).replace(hour=17), repo_dir=None,
                         repo="o/r")["text"]
    assert (root / DASHBOARD).read_text() == text
    _mobile_ok(text)
    return text


def _line(text: str, name: str) -> str:
    today = text.split("## Today")[1].split("### What we learned today")[0]
    return next(x for x in today.splitlines() if x.startswith("- ") and f"**{name}**" in x)


def _learned(text: str) -> str:
    return text.split("### What we learned today")[1].split("\n## ")[0]


def _first_day(root: Path) -> None:
    spy, bil = _order("slot1", MON, "SPY", "buy", 126, 680.0), _order("slot1", MON, "BIL", "buy", 410, 91.5)
    _account(root, "slot1", "spy_voltarget", MON, [spy, bil], [_fill(spy), _fill(bil)], (100000.0, 100400.0),
             spy=0.003, holdings={"weights": {"SPY": 0.62, "BIL": 0.37}, "cash_weight": 0.01},
             trade_reason="bootstrap", bp_clipped={"reserve_before": 101000, "legs": []})
    c = _order("slot9", MON, "SPY", "buy", 145, 680.0)
    _account(root, "slot9", "buy_and_hold", MON, [c], [_fill(c)], (100000.0, 100200.0), spy=0.003,
             holdings={"weights": {"SPY": 0.99}, "cash_weight": 0.01}, trade_reason="bootstrap")


def test_first_day_bootstrap_buys_and_clipped_legs(tmp_path):
    _first_day(tmp_path)
    text = _render(tmp_path, MON)
    assert text.index("## Today (Mon 2 Nov)") < text.index("need attention") < text.index("## The accounts")
    s1 = _line(text, "Main: S&P 500 + risk dial")
    assert "First day: bought 126 shares of SPY and some T-bills; all orders filled." in s1
    assert "Holds SPY 62%, T-bills 37%, cash 1%." in s1
    assert "Today +0.4% (S&P 500 +0.3%, control +0.2%)." in s1
    assert "Some buys were trimmed to stay within its cash; the rest is bought next trading day." in s1
    assert "Health: all good." in s1 and "[Today's report](reports/slot1/2026-11-02.md)" in s1
    c = _line(text, "Control: plain S&P 500")
    assert "First day: bought 145 shares of SPY; the order filled." in c and "Today +0.2% (S&P 500 +0.3%)." in c
    assert "control" not in c.split("Today")[1].split(")")[0]
    lr = _learned(text)
    assert "- First trading day: the accounts bought their starting positions" in lr
    assert "- Orders: 3 of 3 filled in full across the trading accounts. 1 account had buys trimmed" in lr
    assert "control account (plain S&P 500 through the same machinery) moved +0.2% vs the S&P 500's +0.3%" in lr
    assert "Fill quality" not in lr                              # no execution.csv yet: skipped
    # accounts with no report and no check yet say so plainly
    q = _line(text, "Quality big companies")
    assert "No trading report for today." in q and "today's check didn't report in" in q and "[Today" not in q


def test_top_up_day_with_partial_fill_and_fallback_holdings(tmp_path):
    _first_day(tmp_path)                                     # Monday's report (bp_clipped) stays on the branch
    spy, bil = _order("slot1", TUE, "SPY", "buy", 3, 680.0), _order("slot1", TUE, "BIL", "buy", 12, 91.5)
    _account(tmp_path, "slot1", "spy_voltarget", TUE, [spy, bil, _order("slot1", TUE, "GLD", "buy", 1, 1.0,
                                                                         status="not submitted (aborted)")],
             [_fill(spy), _fill(bil, 5)], (100400.0, 100300.0), spy=-0.001, trade_reason="repair",
             positions={"SPY": {"qty": 88, "price": 680.0}, "BIL": {"qty": 400, "price": 91.5}})
    c = _order("slot9", TUE, "SPY", "buy", 1, 680.0)
    _account(tmp_path, "slot9", "buy_and_hold", TUE, [], [c], (100200.0, 100100.0), spy=-0.001)
    text = _render(tmp_path, TUE)
    s1 = _line(text, "Main: S&P 500 + risk dial")
    assert "Bought 3 shares of SPY and some T-bills; 1 of 2 orders filled in full." in s1
    assert "1 order only partly filled (the paper broker fills part of some opening orders)" in s1
    assert "Topped up the buys trimmed on Mon 2 Nov to stay within cash." in s1
    # no broker holdings in health: positions from the morning report plus today's fills (SPY 91, BIL 405)
    assert "Holds SPY 62%, T-bills 37%, cash 1%." in s1
    assert "Today -0.1% (S&P 500 -0.1%, control -0.1%)." in s1
    assert "No trades needed today." in _line(text, "Control: plain S&P 500")
    assert "- Orders: 1 of 2 filled in full across the trading accounts (1 partly; retried next trading day)." \
        in _learned(text)
    assert "First trading day" not in _learned(text)


def test_lab_overnight_trade_in_plain_words(tmp_path):
    _first_day(tmp_path)
    _lab(tmp_path, TUE, MON)
    c = _order("slot9", TUE, "SPY", "buy", 1, 680.0)
    _account(tmp_path, "slot9", "buy_and_hold", TUE, [], [c], (100200.0, 100300.0), spy=0.001)
    text = _render(tmp_path, TUE)
    lab = _line(text, "Day-trade lab 4")
    assert "Sold 50 shares of QQQ at this morning's open (+$50 on the overnight hold)" in lab
    assert "bought 60 shares of QQQ and some SPY at the close, to sell at the next open" in lab
    assert "Holds overnight: QQQ 30%, SPY 14%, cash 56%." in lab
    assert "Day-trade lab: it buys at the close and sells the next morning" in lab
    assert "1 order only partly filled" in lab and "Today +0.1% (S&P 500 +0.1%, control +0.1%)." in lab
    assert "[Today's report](reports/slot4/2026-11-03-pm.md)" in lab
    lr = _learned(text)
    assert "Day-trade labs: their 2 fills came in on average 1.8 basis points (0.02%) worse than the official " \
           "auction price." in lr
    assert "Overnight round trips closed today: 1. Paper results were 4.0 bp below" in lr
    assert "practically no gap." in lr                      # control +0.1% vs S&P 500 +0.1%
    assert "not trading yet" not in text                    # every slot has a `since` in the past
    assert _line(text, "Day-trade lab 7").count("No lab record for today.") == 1      # missing lab state


def test_execution_telemetry_is_read_when_present(tmp_path):
    _first_day(tmp_path)
    for slot, rows in (("slot1", "fill_date,symbol,side,notional,vs_open_bps\n2026-11-02,SPY,buy,85680,1.5\n"
                                 "2026-11-02,BIL,buy,37515,0.5\n2026-10-30,SPY,buy,1,99\n"),
                       ("slot9", "date,symbol,side,fill_price,open\n2026-11-02,SPY,buy,680.68,680\n")):
        _w(tmp_path / "reports" / slot / "execution.csv", rows)
    _w(tmp_path / "reports" / "slot8" / "execution.csv", "garbage without a date column\n1\n")
    lr = _learned(_render(tmp_path, MON))
    assert "- Fill quality: today's 3 fills came in on average" in lr and "worse than the official opening" in lr
    assert "Least good: Control: plain S&P 500 (+10.0 bp)." in lr


def test_before_any_trading_every_line_says_not_yet(tmp_path):
    cfg = load_slots()
    early = date(2026, 10, 30)
    run_combined(tmp_path, cfg, early, weekly="off")
    text = run_dashboard(tmp_path, cfg, datetime(2026, 10, 30, 17, 0, tzinfo=NY), repo_dir=None)["text"]
    today = text.split("## Today (Fri 30 Oct)")[1].split("### What we learned today")[0]
    assert today.count("not trading yet; starts Mon 2 Nov.") == 9
    assert "- Nothing new yet: no trades or fills were recorded today." in _learned(text)
    _mobile_ok(text)


def test_odd_files_never_break_the_page(tmp_path):
    _first_day(tmp_path)
    _w(tmp_path / "reports" / "slot9" / f"{MON}.json", {"fill_date": str(MON), "orders": "not a list"})
    text = _render(tmp_path, MON)
    assert "Today's summary couldn't be built (" in text and "## The accounts" in text
    assert "First day: bought 126" not in text


def test_wording_helpers():
    assert trade_words({"SPY": (126, 85680), "BIL": (410, 37515)}, "bought") == \
        "bought 126 shares of SPY and some T-bills"
    assert trade_words({"BIL": (1, 91.5)}, "sold") == "sold 1 share of T-bills (BIL)"
    many = {s: (10, n) for s, n in zip("ABCDE", (5, 4, 3, 2, 1), strict=True)}
    assert trade_words(many, "bought") == "bought 5 different holdings (biggest: 10 shares of A)"
    assert trade_words({"X": (2.5, 10)}, "bought") == "bought 2.50 shares of X"
    assert holdings_words({}, 1.0) == "Holds only cash."
    w = {"A": 0.03, "B": 0.02, "C": 0.025, "D": 0.004}
    assert holdings_words(w, 0.0) == "Holds 4 positions; biggest A 3%, C 2%, B 2%."
    assert holdings_words({"A": 0.996}, 0.004) == "Holds A 100%."


def test_post_open_pass_fills_count_and_paper_expiry_wording(tmp_path):
    """Mon 2026-11-02: the opening (OPG) orders expired on Alpaca paper (no real auction) and the post-open pass
    bought the position after the open. The "Today" line must count the post-open fills (not "Sent orders, but
    none filled" while the account holds 98% SPY) and must not blame the price for a paper auction expiry."""
    o = _order("slot9", MON, "SPY", "buy", 1290, 755.0)
    po = {**_order("slot9", MON, "SPY", "buy", 1290.82, 755.0), "tif": "day",
          "client_order_id": "ab-20261102-slot9-x-SPY-bp"}
    _account(tmp_path, "slot9", "buy_and_hold", MON, [o],
             [_fill(o, 0, "expired"), _fill(po)], (1000000.0, 989000.0), spy=-0.011,
             holdings={"weights": {"SPY": 0.98}, "cash_weight": 0.02}, trade_reason="bootstrap")
    _w(tmp_path / "reports" / "slot9" / f"{MON}.postopen.json",
       {"mode": "execute", "status": "ok", "orders": [po], "postopen": {"status": "submitted", "clipped": False}})
    text = _render(tmp_path, MON)
    c = _line(text, "Control: plain S&P 500")
    assert "none filled" not in c and "opened outside the allowed range" not in c
    assert "First day: bought 1,290.82 shares of SPY" in c
    assert "0 of 1 opening orders filled in full; 1 of 1 filled in full after the open" in c
    assert "1 opening order expired unfilled (the paper broker has no real opening auction); " \
           "the post-open pass placed it again after the open." in c
    lr = _learned(text)
    assert "Orders: 0 of 1 filled in full at the open across the trading accounts (1 not at all: paper " \
           "has no real opening auction); the post-open pass then filled 1 of 1 in full." in lr


def test_unfilled_limit_outside_collar_keeps_price_wording(tmp_path):
    o = _order("slot9", MON, "SPY", "buy", 100, 755.0)
    o["tif"] = "day"
    _account(tmp_path, "slot9", "buy_and_hold", MON, [o], [_fill(o, 0, "canceled")], (100000.0, 100000.0))
    c = _line(_render(tmp_path, MON), "Control: plain S&P 500")
    assert "Sent orders, but none filled" in c
    assert "1 order didn't fill because the price was outside the allowed range; retried next trading day." in c


def test_since_start_is_a_dash_before_the_first_completed_day(tmp_path):
    _first_day(tmp_path)
    for slot in ("slot1", "slot9"):
        rp = tmp_path / "reports" / slot / f"{MON}.json"
        r = json.loads(rp.read_text())
        r["performance"] = {"start_session": "2026-10-30", "days": 0, "paper_return": 0.0, "spy_return": 0.0}
        rp.write_text(json.dumps(r))
        sp = next((tmp_path / "state" / slot).glob("*.json"))
        sp.write_text(json.dumps({"equity_log": {"2026-10-30": 100000.0}}))
    text = _render(tmp_path, MON)
    row = next(x for x in text.splitlines() if x.startswith("| ✅ | Main: S&P 500 + risk dial |"))
    assert "+0.0%" not in row and "—" in row
