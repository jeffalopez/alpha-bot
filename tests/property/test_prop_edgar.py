"""Point-in-time properties of `data/edgar.py` on synthetic tidy facts and insider trades (offline)."""
from __future__ import annotations

import numpy as np
import pandas as pd
from _gen import fewer
from hypothesis import given
from hypothesis import strategies as st

from alpha_bot.data import edgar

DUR = list(edgar.DURATION_METRICS)
INST = list(edgar.INSTANT_METRICS)


@st.composite
def company_facts(draw):
    """Tidy facts for one company: 10-Q YTD (3/6/9 months) + 10-K values with filing lags, some
    restatements, optionally a filing stop (to exercise staleness)."""
    rng = np.random.default_rng(draw(st.integers(0, 2**32 - 1)))
    y0 = draw(st.integers(2014, 2017))
    y1 = draw(st.integers(y0, 2021))
    metrics = draw(st.lists(st.sampled_from(DUR + INST), min_size=1, max_size=6, unique=True))
    rows = []
    for m in metrics:
        for y in range(y0, y1 + 1):
            fy_start = pd.Timestamp(f"{y}-01-01")
            for q, months in enumerate((3, 6, 9, 12), start=1):
                end = (fy_start + pd.DateOffset(months=months)) - pd.Timedelta(days=1)
                form = "10-K" if months == 12 else "10-Q"
                filed = end + pd.Timedelta(days=int(rng.integers(20, 95)))
                n_versions = 1 + int(rng.random() < 0.2)          # restated in a later filing
                for v in range(n_versions):
                    f = filed + pd.Timedelta(days=int(365 * v))
                    val = float(rng.normal(100, 30)) * (months / 12 if m in DUR else 1)
                    start = fy_start if m in DUR else pd.NaT
                    rows.append({"metric": m, "taxonomy": "us-gaap", "tag": m, "priority": 0,
                                 "unit": "shares" if m == "shares_out" else "USD", "start": start, "end": end,
                                 "val": val, "accn": f"{y}-{q}-{v}", "fy": y, "fp": f"Q{q}", "form": form,
                                 "filed": f})
    df = pd.DataFrame(rows)
    df["days"] = (df["end"] - df["start"]).dt.days.astype(float)
    df["priority"] = df["priority"].astype(float)
    return df[edgar.FACT_COLUMNS].sort_values(["metric", "filed", "end"]).reset_index(drop=True)


dates = st.dates(min_value=pd.Timestamp("2014-06-01").date(), max_value=pd.Timestamp("2023-06-30").date())


def _snap_frame(df: pd.DataFrame) -> pd.DataFrame:
    return df.drop(columns=[c for c in ("as_of",) if c in df.columns])


@fewer(3)
@given(facts=company_facts(), d=dates, lag=st.integers(0, 5), data=st.data())
def test_fundamentals_as_of_ignores_future_filings(facts, d, lag, data):
    cutoff = pd.Timestamp(d) - pd.Timedelta(days=lag)
    rng = np.random.default_rng(data.draw(st.integers(0, 2**32 - 1)))
    fut = facts["filed"] > cutoff
    f2 = facts.copy()
    f2.loc[fut, "val"] = rng.normal(0, 1000, fut.sum())              # restate everything filed later
    extra = facts.sample(min(len(facts), 5), random_state=1).assign(  # and add brand-new future filings
        filed=cutoff + pd.Timedelta(days=1), val=12345.0, accn="future")
    f2 = pd.concat([f2, extra], ignore_index=True)
    a = edgar.fundamentals_as_of(["X"], d, lag_days=lag, facts={"X": facts})
    b = edgar.fundamentals_as_of(["X"], d, lag_days=lag, facts={"X": f2})
    pd.testing.assert_frame_equal(a, b)
    filed_cols = [c for c in a.columns if c.endswith("_filed")]
    for c in filed_cols:
        v = a[c].iloc[0]
        assert pd.isna(v) or v <= cutoff


@fewer(5)
@given(facts=company_facts(), ds=st.lists(dates, min_size=1, max_size=6), lag=st.integers(0, 3))
def test_fundamentals_panel_equals_as_of_per_date(facts, ds, lag):
    """`fundamentals_panel` must equal `fundamentals_as_of` on every date (it only caches snapshots
    between filings), including the staleness rule for companies that stopped filing."""
    panel = edgar.fundamentals_panel(["X"], ds, lag_days=lag, facts={"X": facts})
    for d in sorted(set(pd.Timestamp(x) for x in ds)):
        one = _snap_frame(edgar.fundamentals_as_of(["X"], d, lag_days=lag, facts={"X": facts}))
        nothing_filed = not (facts["filed"] <= d - pd.Timedelta(days=lag)).any()
        if nothing_filed:
            assert len(panel) == 0 or (d, "X") not in panel.index
            continue
        row = panel.loc[[(d, "X")]].droplevel(0)
        row.index.name = "ticker"
        pd.testing.assert_frame_equal(row[one.columns], one, check_dtype=False)


@st.composite
def purchases(draw):
    n = draw(st.integers(0, 30))
    rng = np.random.default_rng(draw(st.integers(0, 2**32 - 1)))
    fd = pd.Timestamp("2020-01-01") + pd.to_timedelta(rng.integers(0, 400, n), unit="D")
    return pd.DataFrame({
        "ticker": rng.choice(["A", "B", "C"], n), "code": rng.choice(["P", "P", "P", "S"], n),
        "filing_date": fd, "owner_cik": rng.integers(1, 6, n), "value": rng.uniform(0, 1e6, n),
        "is_ceo": rng.random(n) < 0.2, "is_cfo": rng.random(n) < 0.1, "plan_10b5_1": rng.random(n) < 0.2,
        "routine": rng.random(n) < 0.2,
    })


@fewer(3)
@given(p=purchases(), ds=st.lists(st.dates(min_value=pd.Timestamp("2020-01-01").date(),
                                           max_value=pd.Timestamp("2021-03-01").date()), min_size=1, max_size=5),
       window=st.integers(1, 120), cluster=st.integers(1, 60), min_cluster=st.integers(1, 3),
       lag=st.integers(0, 3), excl=st.booleans(), data=st.data())
def test_insider_signal_is_point_in_time(p, ds, window, cluster, min_cluster, lag, excl, data):
    kw = dict(window_days=window, cluster_days=cluster, min_cluster=min_cluster, lag_days=lag,
              exclude_10b5_1=excl, exclude_routine=excl)
    sig = edgar.insider_buy_signal(p, ds, ["A", "B", "C"], **kw)
    assert (sig["n_insiders"] >= 0).all() and (sig["buy_value"] >= 0).all()
    if cluster <= window:
        assert (sig.loc[sig["cluster_buy"], "n_insiders"] >= min_cluster).all()
    assert not (sig["ceo_cfo_buy"] & (sig["n_insiders"] == 0)).any()
    # filings after a date's cutoff never change that date's row
    d = pd.Timestamp(data.draw(st.sampled_from(sorted(ds))))
    cutoff = d - pd.Timedelta(days=lag)
    rng = np.random.default_rng(0)
    p2 = p.copy()
    fut = p2["filing_date"] > cutoff
    p2.loc[fut, "owner_cik"] = rng.integers(100, 200, fut.sum())
    p2.loc[fut, "value"] = 9e9
    extra = pd.DataFrame({"ticker": ["A", "B"], "code": "P", "filing_date": cutoff + pd.Timedelta(days=1),
                          "owner_cik": [900, 901], "value": 1.0, "is_ceo": True, "is_cfo": True,
                          "plan_10b5_1": False, "routine": False})
    sig2 = edgar.insider_buy_signal(pd.concat([p2, extra], ignore_index=True), ds, ["A", "B", "C"], **kw)
    pd.testing.assert_frame_equal(sig.loc[[d]], sig2.loc[[d]])
