"""Offline tests for R4-1 (Lazy Prices exclusion overlay on A1) and the IC horizon / Newey-West t."""
import math

import numpy as np
import pandas as pd
import pytest
from test_strategy_library import clip_fund, synthetic

from alpha_bot.backtest import validation as V
from alpha_bot.strategies.library import QualityCore
from alpha_bot.strategies.round4_text import (
    QualityCoreLazyExcl,
    bottom_quantile_mask,
    quintile_spread,
    text_signal,
)
from alpha_bot.strategies.signal import check_no_lookahead


def text_scores(symbols, seed=0, years=range(2015, 2020)):
    """One 10-K per symbol per year (CIK = position), random similarity; some without 1A."""
    rng = np.random.default_rng(seed)
    rows = []
    for k, _s in enumerate(symbols):
        for y in years:
            acc = pd.Timestamp(f"{y}-02-15") + pd.Timedelta(days=int(rng.integers(0, 40)), hours=17)
            first = y == min(years)
            ok = bool(rng.random() > 0.15)
            rows.append({"cik": k, "accession": f"{k}-{y}", "filing_date": acc.normalize(), "acceptance": acc,
                         "cos_tfidf_1a": np.nan if first else rng.uniform(0.6, 1.0),
                         "cos_tfidf_full": np.nan if first else rng.uniform(0.8, 1.0),
                         "ok_1a": np.nan if first else ok})
    return pd.DataFrame(rows)


def fund_with_text(p, f, seed=0):
    return {**f, "text_scores": text_scores(p.symbols, seed), "cik_map": {s: [k] for k, s in enumerate(p.symbols)}}


def clip_text_fund(f, d):
    """Truncate A1 panels at d, and *perturb* every filing accepted after d (as if the future differed)."""
    out = {**clip_fund(f, d), "cik_map": f["cik_map"]}
    s = f["text_scores"].copy()
    later = s["acceptance"] > pd.Timestamp(d)
    s.loc[later, ["cos_tfidf_1a", "cos_tfidf_full"]] = 1.0 - s.loc[later, ["cos_tfidf_1a", "cos_tfidf_full"]]
    s.loc[later, "ok_1a"] = ~s.loc[later, "ok_1a"].astype(bool)
    out["text_scores"] = s
    return out


# ------------------------------------------------------------------ signal
def test_text_signal_primary_fallback_and_lag():
    s = pd.DataFrame([
        {"cik": 1, "accession": "a", "filing_date": pd.Timestamp("2016-03-01"),
         "acceptance": pd.Timestamp("2016-03-01 17:00"), "cos_tfidf_1a": 0.9, "cos_tfidf_full": 0.95, "ok_1a": True},
        {"cik": 2, "accession": "b", "filing_date": pd.Timestamp("2016-03-01"),
         "acceptance": pd.Timestamp("2016-03-01 17:00"), "cos_tfidf_1a": 0.2, "cos_tfidf_full": 0.85, "ok_1a": False},
    ])
    d = pd.DatetimeIndex(["2016-03-01", "2016-03-02"])
    w = text_signal(d, ["A", "B", "C"], s, {"A": [1], "B": [2]})
    assert w.loc["2016-03-01"].isna().all()                 # usable from acceptance + 1 day
    assert w.loc["2016-03-02", "A"] == 0.9                  # Item 1A
    assert w.loc["2016-03-02", "B"] == 0.85                 # 1A not extracted → full document
    assert math.isnan(w.loc["2016-03-02", "C"])


def test_text_signal_unchanged_when_later_filings_are_perturbed():
    p, f = synthetic()
    f = fund_with_text(p, f)
    full = text_signal(p.index, p.symbols, f["text_scores"], f["cik_map"])
    for d in ("2017-06-30", "2018-02-20", "2019-03-01"):
        g = clip_text_fund(f, d)
        part = text_signal(p.index, p.symbols, g["text_scores"], g["cik_map"])
        pd.testing.assert_frame_equal(full.loc[:d], part.loc[:d])
        assert not full.loc[d:].equals(part.loc[d:])         # the perturbation did change later rows


def test_overlay_no_lookahead_with_perturbed_future_filings():
    p, f = synthetic()
    f = fund_with_text(p, f)
    strat = QualityCoreLazyExcl(top_n=3, exit_rank=6)
    w = strat.weights(p, f)
    assert (w.sum(axis=1) > 0).any()
    check_no_lookahead(strat, p, fundamentals=f, truncate_fundamentals=clip_text_fund, n_dates=6)


# ------------------------------------------------------------------ exclusion
def test_bottom_quantile_mask():
    sig = pd.DataFrame([[0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, np.nan, 0.05]],
                       columns=list("ABCDEFGHIJKL"), index=[pd.Timestamp("2018-01-31")])
    elig = sig.notna() | True
    elig["L"] = False                                       # ineligible: not ranked, not flagged
    m = bottom_quantile_mask(sig, elig, 0.20)
    assert m.iloc[0].index[m.iloc[0]].tolist() == ["A", "B"]  # 2 of the 10 ranked names
    assert not m.loc[:, "K"].any()                          # no signal → never excluded


def test_overlay_excludes_bottom_quintile_and_keeps_unscored():
    p, f = synthetic()
    f = fund_with_text(p, f)
    strat = QualityCoreLazyExcl(top_n=3, exit_rank=6)
    base = QualityCore(top_n=3, exit_rank=6).scores(p, f)
    sc = strat.scores(p, f)
    excl = bottom_quantile_mask(strat.text_panel(p, f), strat.eligible(p), 0.20)
    assert excl.to_numpy().any()
    assert sc.where(excl).isna().all().all()                # flagged → NaN score
    keep = ~excl
    pd.testing.assert_frame_equal(sc.where(keep), base.where(keep))  # everything else unchanged
    dw = strat.decision_weights(p, f)
    ex = excl.reindex(dw.index)
    assert not ((dw > 0) & ex).to_numpy().any()             # never held while flagged


def test_flagged_held_name_is_sold():
    p, f = synthetic()
    f = fund_with_text(p, f)
    base_w = QualityCore(top_n=3, exit_rank=6).decision_weights(p, f)
    strat = QualityCoreLazyExcl(top_n=3, exit_rank=6)
    excl = bottom_quantile_mask(strat.text_panel(p, f), strat.eligible(p), 0.20).reindex(base_w.index)
    hit = (base_w > 0) & excl
    assert hit.to_numpy().any()                             # A1 would hold some flagged names...
    w = strat.decision_weights(p, f)
    assert (w[hit] .fillna(0) == 0).all().all()             # ...the overlay doesn't


# ------------------------------------------------------------------ IC horizon, NW t, spread
def test_newey_west_t():
    rng = np.random.default_rng(1)
    x = pd.Series(rng.normal(0.1, 1.0, 2000))
    t0 = V.newey_west_t(x, 0)
    assert t0 == pytest.approx(x.mean() / (x.std(ddof=0) / math.sqrt(len(x))))
    y = pd.Series(np.convolve(rng.normal(0.1, 1, 2002), np.ones(3), "valid"))   # MA(2): overlapping sums
    assert abs(V.newey_west_t(y, 2)) < abs(V.newey_west_t(y, 0))


def test_ic_horizon_uses_cumulative_return():
    idx = pd.bdate_range("2016-01-04", "2018-12-31")
    rng = np.random.default_rng(2)
    cols = [f"S{k}" for k in range(30)]
    opens = pd.DataFrame(50 * np.exp(np.cumsum(rng.normal(0, 0.01, (len(idx), 30)), axis=0)), index=idx,
                         columns=cols)
    dec = V.month_end_dates(idx)
    pos = idx.get_indexer(dec) + 1
    px = pd.DataFrame(np.nan, index=dec, columns=cols)
    px.loc[dec[pos < len(idx)]] = opens.iloc[pos[pos < len(idx)]].to_numpy()
    fwd3 = px.shift(-3) / px - 1
    res = V.cross_sectional_ic(fwd3, opens, lags=(1,), horizon=3)     # perfect foresight of the 3-month return
    assert res.ic[1].dropna().min() > 0.999
    assert "t_nw" in res.summary.columns


def test_quintile_spread_sign():
    idx = pd.bdate_range("2016-01-04", "2017-12-29")
    cols = [f"S{k}" for k in range(50)]
    drift = np.linspace(-0.002, 0.002, 50)
    opens = pd.DataFrame(50 * np.exp(np.cumsum(np.tile(drift, (len(idx), 1)), axis=0)), index=idx, columns=cols)
    sig = pd.DataFrame(np.tile(np.arange(50.0), (len(idx), 1)), index=idx, columns=cols)
    q = quintile_spread(sig, opens)
    assert (q["spread"] > 0).all() and len(q) > 20
