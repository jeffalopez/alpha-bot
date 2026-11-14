"""NS-2 news-shock veto (research/prereg/ns2-news-veto.md): event dating and the veto mask, offline."""
from __future__ import annotations

import pandas as pd
import pytest

from alpha_bot.strategies.rq_comment_letters import event_exit_mask
from alpha_bot.strategies.rq_news_veto import (
    ITEM_SETS,
    A1NewsShockVeto,
    adjusted_returns,
    filing_matrix,
    filter_items,
    shock_events,
)

IDX = pd.bdate_range("2019-01-07", periods=8)   # Mon 7 … Wed 16


def _close() -> tuple[pd.DataFrame, pd.Series]:
    a = [100, 100, 94, 94, 94, 94, 94, 94]       # −6% on the 3rd session (Wed 9)
    b = [100, 100, 100, 100, 96, 96, 96, 96]     # −4% on Fri 11
    spy = pd.Series([100.0] * 8, index=IDX)
    return pd.DataFrame({"A": a, "B": b}, index=IDX, dtype=float), spy


def _filings(ts: list[str], inst: list[str], items: list[str] | None = None) -> pd.DataFrame:
    return pd.DataFrame({"instrument": inst, "accepted_ts": pd.to_datetime(ts),
                         "items": items or ["8.01"] * len(ts)})


def test_known_session_cuts_at_the_close():
    f = _filings(["2019-01-08 16:30", "2019-01-09 08:00", "2019-01-09 15:59", "2019-01-09 16:00",
                  "2019-01-12 10:00"], ["A", "B", "A", "B", "A"])
    m = filing_matrix(f, IDX, pd.Index(["A", "B"]))
    # after Tue's close → Wed; Wed pre-open / intraday → Wed; Wed 16:00 → Thu; Saturday → Monday
    assert bool(m.loc["2019-01-09", "A"]) and bool(m.loc["2019-01-09", "B"])
    assert bool(m.loc["2019-01-10", "B"]) and bool(m.loc["2019-01-14", "A"])
    assert int(m.to_numpy().sum()) == 4


def test_shock_needs_both_the_drop_and_an_8k():
    close, spy = _close()
    f = _filings(["2019-01-08 17:00", "2019-01-11 07:00"], ["A", "B"])
    ev = shock_events(close, spy, None, f)
    assert list(ev["instrument"]) == ["A"]                   # B fell only 4%
    assert ev.index[0] == pd.Timestamp("2019-01-09")         # veto starts at the shock session's decision
    assert ev["adj_ret"].iloc[0] == pytest.approx(-0.06)
    # 8-K accepted after the shock session's close is not known then: no event on that day
    late = shock_events(close, spy, None, _filings(["2019-01-09 16:05"], ["A"]))
    assert late.empty


def test_spy_adjustment_and_universe():
    close, spy = _close()
    spy.loc["2019-01-09":] = 95.0                            # SPY −5% the same day → A is only −1% adjusted
    assert adjusted_returns(close, spy).loc["2019-01-09", "A"] == pytest.approx(-0.01)
    assert shock_events(close, spy, None, _filings(["2019-01-09 09:00"], ["A"])).empty
    close, spy = _close()
    uni = pd.DataFrame(True, index=IDX, columns=close.columns)
    uni.loc["2019-01-09", "A"] = False
    assert shock_events(close, spy, uni, _filings(["2019-01-09 09:00"], ["A"])).empty


def test_item_filter():
    f = _filings(["2019-01-09 09:00"] * 3, ["A", "A", "A"], ["2.02,9.01", "5.02", "1.01,4.02"])
    assert len(filter_items(f, None)) == 3
    assert list(filter_items(f, ITEM_SETS["items"])["items"]) == ["5.02", "1.01,4.02"]


def test_veto_mask_is_60_rows_from_the_event_row():
    idx = pd.bdate_range("2019-01-01", periods=100)
    ev = pd.DataFrame({"instrument": ["A"]}, index=pd.DatetimeIndex([idx[10]]))
    m, re = event_exit_mask(idx, pd.Index(["A", "B"]), ev, 60)
    assert m["A"].sum() == 60 and m["A"].iloc[10] and m["A"].iloc[69] and not m["A"].iloc[70]
    assert list(re) == [idx[70]] and not m["B"].any()


def test_overlay_picks_its_item_set():
    s = A1NewsShockVeto(item_set="items")
    assert s.params["exit_sessions"] == 60
    tbl = pd.DataFrame({"instrument": []}, index=pd.DatetimeIndex([]))
    assert s._events({"shock_events": {"items": tbl}}) is tbl
    with pytest.raises(ValueError):
        s._events({"shock_events": {"any": tbl}})
    with pytest.raises(ValueError):
        A1NewsShockVeto(item_set="bogus")._events({"shock_events": {"bogus": tbl}})
