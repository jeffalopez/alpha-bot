"""X-MA-H hold-to-close simulator (strategies/merger_hold.py) and 8-K break dates (data/merger_breaks.py)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alpha_bot.data import merger_breaks as MB
from alpha_bot.strategies import merger_hold as MH

IDX = pd.bdate_range("2019-01-01", periods=120)
EPOCH = pd.Timestamp("1970-01-01")


def _inputs(specs: list[dict], tb: float = 0.0, rem_drift: float = 0.0) -> MH.HoldInputs:
    """Each spec: name, announce (index position), end (last bar position, None = trades to the end),
    deal, price path (array over the whole index, NaN outside the segment), break_pos (filing date position),
    stop_pos (window end position)."""
    cols = [s["name"] for s in specs]
    close = pd.DataFrame({s["name"]: s["px"] for s in specs}, index=IDX)
    dp = pd.DataFrame(np.nan, index=IDX, columns=cols)
    ann = dp.copy()
    rows = []
    for s in specs:
        a = IDX[s["announce"]]
        stop = IDX[s.get("stop_pos", s.get("end") if s.get("end") is not None else len(IDX) - 1)]
        live = (IDX > a) & (IDX <= stop)
        dp.loc[live, s["name"]] = s["deal"]
        ann.loc[live, s["name"]] = (a - EPOCH).days
        last = close[s["name"]].last_valid_index()
        rows.append({"instrument": s["name"], "announce": a, "stop": stop, "seg_end": last,
                     "break_date": IDX[s["break_pos"]] if s.get("break_pos") is not None else pd.NaT})
    rem = pd.Series(100.0 * (1 + rem_drift) ** np.arange(len(IDX)), index=IDX)
    return MH.HoldInputs(index=IDX, open=close.copy(), close=close, raw_close=close.copy(), deal_price=dp,
                         announce_day=ann, tbill=pd.Series(tb, index=IDX), remainder_open=rem, remainder_close=rem,
                         deals=pd.DataFrame(rows), cost_bps=pd.DataFrame(10.0, index=IDX, columns=cols),
                         delist_haircut={c: s.get("haircut", 0.0) for c, s in zip(cols, specs, strict=True)})


def _path(start_px: float, end_px: float, announce: int, end: int | None) -> np.ndarray:
    px = np.full(len(IDX), np.nan)
    last = len(IDX) - 1 if end is None else end
    px[: announce + 1] = start_px * 0.8
    px[announce + 1: last + 1] = np.linspace(start_px, end_px, last - announce)
    return px


P = {"premium": 0.02, "cap": 0.50, "horizon_days": 120, "max_weight": 0.10}


def test_completed_deal_is_cashed_out_at_deal_price_without_rebalancing():
    px = _path(9.5, 9.9, 5, 80)
    inp = _inputs([{"name": "A", "announce": 5, "end": 80, "deal": 10.0, "px": px}])
    h = MH.simulate(inp, P)
    ev = h.events
    assert list(ev["event"]) == ["entry", "exit"]
    assert ev.iloc[1]["how"] == "cashout_deal_price"
    assert ev.iloc[1]["date"] == IDX[81]
    assert ev.iloc[1]["price"] == pytest.approx(10.0)
    # shares never change while held: the deal weight only drifts with its price, no top-ups
    w = h.result.weights["A"]
    held = w[(w.index > ev.iloc[0]["date"]) & (w.index <= IDX[80])]
    sh = held * h.equity.reindex(held.index) / inp.close["A"].reindex(held.index)
    assert sh.std() / sh.mean() < 1e-9
    # entry is 10% of equity; trades: initial BIL, entry (+ BIL sell), cash-out (+ BIL buy)
    assert ev.iloc[0]["value"] / h.equity.loc[ev.iloc[0]["date"]] == pytest.approx(0.10, rel=0.01)
    assert h.result.trades.sum() == 5


def test_entry_only_on_weekly_decision_and_inside_band():
    px = _path(9.99, 9.995, 5, None)            # spread ≈ 0.1%: below T-bill + 2% → never in band
    inp = _inputs([{"name": "A", "announce": 5, "end": None, "deal": 10.0, "px": px}])
    assert MH.simulate(inp, P).events.empty
    px2 = _path(9.0, 9.9, 5, None)
    inp2 = _inputs([{"name": "B", "announce": 5, "end": None, "deal": 10.0, "px": px2}])
    ev = MH.simulate(inp2, P).events
    decision = IDX[IDX.get_loc(ev.iloc[0]["date"]) - 1]
    assert decision.day_of_week == 4                 # Friday close (last session of the week), fill Monday open


def test_break_filing_exits_after_the_filing_and_blocks_entry():
    px = _path(9.0, 9.5, 5, None)
    px[40:] = 7.0
    inp = _inputs([{"name": "A", "announce": 5, "end": None, "deal": 10.0, "px": px, "break_pos": 39}])
    ev = MH.simulate(inp, P).events
    ex = ev[ev["event"] == "exit"].iloc[0]
    assert ex["how"] == "break_8k_1.02"
    assert ex["date"] == IDX[41]                   # decision at the close of the first session after the filing
    assert ex["price"] == pytest.approx(7.0)
    # a deal whose break is already filed is never entered
    inp2 = _inputs([{"name": "A", "announce": 5, "end": None, "deal": 10.0, "px": px, "break_pos": 6}])
    assert MH.simulate(inp2, P).events.empty


def test_time_stop_and_haircut_exit():
    px = _path(9.0, 9.2, 5, None)
    inp = _inputs([{"name": "A", "announce": 5, "end": None, "deal": 10.0, "px": px, "stop_pos": 60}])
    ev = MH.simulate(inp, P).events
    assert ev[ev["event"] == "exit"].iloc[0]["how"] == "time_stop_365d"
    assert ev[ev["event"] == "exit"].iloc[0]["date"] == IDX[61]
    # bars end far below the deal price (failed company): last close × (1 − haircut)
    px2 = _path(9.0, 3.0, 5, 50)
    inp2 = _inputs([{"name": "B", "announce": 5, "end": 50, "deal": 10.0, "px": px2, "haircut": 0.55}])
    ex = MH.simulate(inp2, {**P, "cap": 5.0}).events.query("event == 'exit'").iloc[0]
    assert ex["how"].startswith("end_haircut_0.55")
    assert ex["price"] == pytest.approx(3.0 * 0.45)


def test_slots_cap_concurrent_deals_and_remainder_never_negative():
    specs = [{"name": f"D{k}", "announce": 3, "end": None, "deal": 10.0, "px": _path(9.0, 9.6, 3, None)}
             for k in range(4)]
    h = MH.simulate(_inputs(specs), {**P, "max_weight": 0.5})
    assert (h.events["event"] == "entry").sum() == 2
    assert (h.result.weights.min().min()) >= -1e-9
    assert (h.result.weights.iloc[1:].sum(axis=1) - 1).abs().max() < 1e-9   # row 0 is the initial cash


def test_costs_scale_with_cost_mult():
    specs = [{"name": "A", "announce": 5, "end": 80, "deal": 10.0, "px": _path(9.5, 9.9, 5, 80)}]
    c1 = MH.simulate(_inputs(specs), P).result.costs.sum()
    c2 = MH.simulate(_inputs(specs), {**P, "cost_mult": 2.0}).result.costs.sum()
    assert c2 == pytest.approx(2 * c1, rel=0.02)


# ------------------------------------------------------------------ break dates
def _f(rows):
    return pd.DataFrame([{"form": f, "date": pd.Timestamp(d), "items": i} for f, d, i in rows])


def test_break_date_rules():
    a, u = pd.Timestamp("2020-01-01"), pd.Timestamp("2020-12-31")
    assert MB.break_date(_f([("8-K", "2020-05-01", "1.02,9.01")]), a, u) == pd.Timestamp("2020-05-01")
    # closing 8-K: 1.02 with 2.01 / 3.01 → not a break
    assert MB.break_date(_f([("8-K", "2020-05-01", "1.02,2.01,3.01,5.01")]), a, u) is None
    # completion evidence in the 10 days before → not a break; after → still a break (no look-ahead)
    assert MB.break_date(_f([("25-NSE", "2020-04-25", ""), ("8-K", "2020-05-01", "1.02")]), a, u) is None
    assert MB.break_date(_f([("8-K", "2020-05-01", "1.02"), ("8-K", "2020-05-02", "2.01")]), a, u) \
        == pd.Timestamp("2020-05-01")
    # outside the window, wrong items, other forms
    assert MB.break_date(_f([("8-K", "2020-01-01", "1.02")]), a, u) is None
    assert MB.break_date(_f([("8-K", "2020-05-01", "1.01,11.02")]), a, u) is None
    assert MB.break_date(_f([("10-Q", "2020-05-01", "1.02")]), a, u) is None


def test_pages_needed_and_filings_frame():
    sub = {"filings": {"recent": {"form": ["8-K"], "filingDate": ["2021-03-01"], "items": ["1.02"]},
                       "files": [{"name": "p1.json", "filingFrom": "2015-01-01", "filingTo": "2017-12-31"},
                                 {"name": "p2.json", "filingFrom": "2010-01-01", "filingTo": "2014-12-31"}]}}
    assert MB.pages_needed(sub, pd.Timestamp("2016-01-01"), pd.Timestamp("2016-06-30")) == ["p1.json"]
    page = {"form": ["8-K", "8-K"], "filingDate": ["2016-02-01", "2021-03-01"], "items": ["2.01", "1.02"]}
    f = MB.filings_frame(sub, [page])
    assert len(f) == 2 and list(f["date"]) == [pd.Timestamp("2016-02-01"), pd.Timestamp("2021-03-01")]
