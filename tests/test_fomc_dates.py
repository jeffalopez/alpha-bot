"""FOMC meeting table and the FOMC-cycle week (Cieslak-Morse-Vissing-Jorgensen 2019 definition)."""
from __future__ import annotations

import pandas as pd
import pytest

from alpha_bot.backtest.research import HoldoutViolation
from alpha_bot.data import fomc_dates as F


def test_table_has_eight_scheduled_meetings_a_year_and_no_holdout():
    m = F.meetings()
    assert m.is_monotonic_increasing and m.is_unique
    assert m.year.value_counts().eq(8).all()
    assert m.max() <= pd.Timestamp("2022-12-31")
    assert pd.Timestamp("2016-12-14") in m and pd.Timestamp("2003-09-15") not in m


def test_cycle_week_definition():
    sess = pd.bdate_range("2020-01-01", "2020-03-31")
    dates = pd.DatetimeIndex(["2020-01-15", "2020-03-02"])
    w = F.cycle_week(sess, dates)
    p = sess.get_loc(pd.Timestamp("2020-01-15"))
    assert w.iloc[p - 1] == 0 and w.iloc[p] == 0 and w.iloc[p + 3] == 0      # days -1 .. +3
    assert w.iloc[p + 4] == 1 and w.iloc[p + 8] == 1 and w.iloc[p + 9] == 2
    q = sess.get_loc(pd.Timestamp("2020-03-02"))
    assert w.iloc[q - 1] == 0 and w.iloc[q - 2] > 0                        # next meeting's day -1 is week 0
    assert w.iloc[: p - 1].isna().all()
    e = F.even_week(sess, dates)
    assert e.iloc[p] and not e.iloc[p + 4] and e.iloc[p + 9]


def test_cycle_week_refuses_holdout():
    with pytest.raises(HoldoutViolation):
        F.cycle_week(pd.bdate_range("2022-12-20", "2023-01-10"))
