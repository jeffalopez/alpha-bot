"""Offline tests for data/alfred.py and strategies/round4_macro.py (C3 b1_growth_trend).

Fixtures are synthetic vintages; no network and no FRED key."""
import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.research import HoldoutViolation
from alpha_bot.backtest.vector import Panels
from alpha_bot.data import alfred
from alpha_bot.data.alfred import (
    AlfredError,
    FredClient,
    as_known_on,
    decision_dates_after_release,
    first_release_dates,
    load_vintages,
    new_data_release_dates,
    parse_observations,
)
from alpha_bot.strategies.round4_macro import (
    B1GrowthTrend,
    growth_trend_gate,
    month_end_closes,
    unemployment_bad,
)
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy


# ------------------------------------------------------------------ fixtures
def first_friday(y: int, m: int) -> pd.Timestamp:
    d = pd.Timestamp(y, m, 1)
    return d + pd.Timedelta(days=(4 - d.weekday()) % 7)


def vintage_rows(vintages: dict[pd.Timestamp, pd.Series], realtime_end: str = "9999-12-31") -> list[dict]:
    """FRED output_type=1-style rows from {vintage date: full series as published}."""
    dates = sorted(vintages)
    rows = []
    for i, v in enumerate(dates):
        end = (dates[i + 1] - pd.Timedelta(days=1)).date().isoformat() if i + 1 < len(dates) else realtime_end
        for obs, val in vintages[v].items():
            rows.append({"date": obs.date().isoformat(), "realtime_start": v.date().isoformat(),
                         "realtime_end": end, "value": "." if np.isnan(val) else f"{val:.1f}"})
    return rows


def make_vintages(start="1988-01", end="1999-12", seed=3, revision=0.0, shift_after=None) -> pd.DataFrame:
    """Monthly UNRATE-like series; month m first published on the first Friday of m+1; each release
    republishes history (optionally revised by `revision`). One extra pure-revision vintage in mid-1994.
    `shift_after=(date, delta)` changes every value in vintages published after `date`."""
    rng = np.random.default_rng(seed)
    months = pd.date_range(start, end, freq="MS")
    t = np.arange(len(months))
    base = 6 + 1.5 * np.sin(t / 14) + rng.normal(0, 0.1, len(months))   # cycles → both UE states
    truth = pd.Series(np.round(base, 1), index=months)
    vint: dict[pd.Timestamp, pd.Series] = {}
    for k, m in enumerate(months):
        nxt = m + pd.offsets.MonthBegin(1)
        rel = first_friday(nxt.year, nxt.month)
        s = truth.iloc[:k + 1].copy()
        if revision:
            s.iloc[:-1] += revision * (k % 2)                           # older values revised
        vint[rel] = s
    rev_day = pd.Timestamp("1994-06-15")
    prev = max(v for v in vint if v < rev_day)
    vint[rev_day] = vint[prev] + 0.2                                   # revision only, no new month
    if shift_after is not None:
        cut, delta = pd.Timestamp(shift_after[0]), shift_after[1]
        vint = {v: (s + delta if v > cut else s) for v, s in vint.items()}
    return parse_observations(vintage_rows(vint, realtime_end="1999-12-31"))


def panels(start="1988-01-04", end="1999-12-30", seed=11) -> Panels:
    idx = pd.bdate_range(start, end)
    n = len(idx)
    rng = np.random.default_rng(seed)
    drift = 0.0006 * np.sin(np.arange(n) / 260)                        # bull/bear regimes
    vol = np.where(np.arange(n) % 500 < 250, 0.007, 0.016)
    c = 100 * np.exp(np.cumsum(rng.normal(drift, vol)))
    o = c * (1 + rng.normal(0, 0.001, n))
    cash = 100 * np.exp(np.cumsum(np.full(n, 0.0001)))
    frames = {"SPY": pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c,
                                   "volume": 1e6}, index=idx),
              "CASH": pd.DataFrame({"open": cash, "high": cash, "low": cash, "close": cash, "volume": 0.0},
                                   index=idx)}
    return Panels(**{f: pd.DataFrame({s: d[f] for s, d in frames.items()})
                     for f in ("open", "high", "low", "close", "volume")},
                  benchmark=frames["SPY"], meta={"calendar": idx})


def with_vintages(p: Panels, v: pd.DataFrame) -> Panels:
    p.meta = {**p.meta, "alfred": {"UNRATE": v}}
    return p


# ------------------------------------------------------------------ alfred
def test_parse_observations_handles_missing_and_open_end():
    df = parse_observations([
        {"date": "2000-01-01", "realtime_start": "2000-02-04", "realtime_end": "9999-12-31", "value": "4.0"},
        {"date": "2000-02-01", "realtime_start": "2000-03-10", "realtime_end": "9999-12-31", "value": "."}])
    assert len(df) == 1 and df["value"].iloc[0] == 4.0
    assert df["realtime_end"].iloc[0] == alfred.OPEN_END


def test_as_known_on_uses_only_published_vintages():
    v = make_vintages(revision=0.3)
    rel = first_release_dates(v)
    m = pd.Timestamp("1993-03-01")
    r = rel[m]
    assert r == first_friday(1993, 4)
    before = as_known_on(v, r - pd.Timedelta(days=1))
    on = as_known_on(v, r)
    assert before.index[-1] == pd.Timestamp("1993-02-01") and on.index[-1] == m
    # no later revision leaks: the next release revises history, but not what was known on r
    later = as_known_on(v, rel[pd.Timestamp("1993-04-01")])
    assert on.loc["1992-06-01"] != later.loc["1992-06-01"]
    assert on.loc["1992-06-01"] == as_known_on(v, r + pd.Timedelta(days=10)).loc["1992-06-01"]
    assert as_known_on(v, "1987-06-01").empty


def test_pure_revision_vintage_is_not_a_new_release():
    v = make_vintages()
    rel = new_data_release_dates(v)
    assert pd.Timestamp("1994-06-15") not in rel
    assert pd.Timestamp("1994-06-15") in alfred.vintage_dates(v)
    # but it is what as_known_on returns between 06-15 and the next release
    a, b = as_known_on(v, "1994-06-14"), as_known_on(v, "1994-06-16")
    assert np.allclose(b.to_numpy(), a.to_numpy() + 0.2)


def test_decision_is_first_session_strictly_after_release():
    cal = pd.bdate_range("1993-01-01", "1993-12-31")
    rel = pd.DatetimeIndex(["1993-02-05", "1993-03-05", "1993-12-31"])     # Fridays; last has no later session
    dec = decision_dates_after_release(rel, cal)
    assert list(dec.index) == [pd.Timestamp("1993-02-08"), pd.Timestamp("1993-03-08")]
    assert (dec.index > dec.to_numpy()).all()


def test_holdout_refused():
    v = make_vintages()
    with pytest.raises(HoldoutViolation):
        as_known_on(v, "2023-01-03")
    with pytest.raises(HoldoutViolation):
        load_vintages("UNRATE", realtime_end="2023-02-01", client=object())


def test_load_vintages_caches_and_never_stores_key(tmp_path):
    calls = []

    class Fake:
        def observations(self, series_id, realtime_start, realtime_end):
            calls.append((series_id, realtime_end))
            return make_vintages()

    a = load_vintages("UNRATE", cache_dir=tmp_path, client=Fake())
    b = load_vintages("UNRATE", cache_dir=tmp_path, client=Fake())
    assert len(calls) == 1 and a.equals(b)
    assert list(tmp_path.iterdir())[0].name == "UNRATE_rt2022-12-31.pkl"


def test_client_errors_hide_key(monkeypatch):
    import requests

    class Boom:
        def get(self, url, params=None, timeout=None):
            raise requests.ConnectionError(f"{url}?api_key={params['api_key']}")

    c = FredClient(api_key="SECRET123", session=Boom(), pause=0)
    with pytest.raises(AlfredError) as e:
        c.observations("UNRATE")
    assert "SECRET123" not in str(e.value) and e.value.__cause__ is None
    assert "SECRET123" not in repr(c)


# ------------------------------------------------------------------ strategy
def test_unemployment_bad_rule():
    s = pd.Series([5.0] * 11 + [5.5], index=pd.date_range("2000-01", periods=12, freq="MS"))
    assert unemployment_bad(s)[0] is True
    assert unemployment_bad(s.iloc[:-1])[0] is None
    assert unemployment_bad(pd.Series([5.0] * 12, index=s.index))[0] is False   # equal is not bad


def test_month_end_closes_ignore_partial_month_with_calendar():
    p = panels()
    cut = p.clip(end="1995-06-14")
    me = month_end_closes(cut.close["SPY"], cut.meta["calendar"])
    assert me.index[-1] == pd.Timestamp("1995-05-31")


def test_gate_flags_and_exposure_values():
    p = panels()
    v = make_vintages()
    g = growth_trend_gate(v, p.close["SPY"], calendar=p.meta["calendar"])
    g = g.dropna(subset=["exposure"])
    assert len(g) > 50
    assert set(g["exposure"].unique()) <= {0.0, 1.0} and (g["exposure"] == 0).any() and (g["exposure"] == 1).any()
    both = g["ue_bad"].astype(bool) & g["t_bad"].astype(bool)
    assert ((g["exposure"] == 0) == both).all()
    assert (g["month_end"] < g.index).all() and (g["release"] < g.index).all()


def test_registered_and_weights_are_gate_times_b1():
    from alpha_bot.strategies.library import SpyVolTarget
    assert get_signal_strategy("b1_growth_trend") is B1GrowthTrend
    p = with_vintages(panels(), make_vintages())
    s = B1GrowthTrend()
    w = s.weights(p)
    b1 = SpyVolTarget(cash_symbol="CASH").weights(p.select(["SPY", "CASH"]))["SPY"]
    e, _ = s.exposure(p)
    assert set(np.unique(e)) <= {0.0, 1.0}
    assert np.allclose(w["SPY"], b1 * e)
    on = w["SPY"] > 0
    assert np.allclose(w.loc[on, "SPY"], b1[on])            # exposure ∈ {0, B1 weight}
    assert (w["SPY"] >= 0).all() and (w.sum(axis=1) <= 1 + 1e-12).all()
    active = w.index >= s.rebalance[0]
    assert np.allclose(w.loc[active].sum(axis=1), 1.0)
    # every E change after B1's first trade is a rebalance date
    _, ch = s.exposure(p)
    assert set(ch[ch >= s.rebalance[0]]) <= set(s.rebalance)


def test_no_lookahead_truncation():
    p = with_vintages(panels(), make_vintages())
    check_no_lookahead(B1GrowthTrend(), p, n_dates=6)


def test_no_lookahead_perturbing_later_vintages():
    p = panels()
    cut = pd.Timestamp("1995-06-30")
    base = with_vintages(panels(), make_vintages())
    pert = with_vintages(p, make_vintages(shift_after=(cut, 3.0)))          # huge later revisions
    s = B1GrowthTrend()
    wa, wb = s.weights(base), s.weights(pert)
    ga, gb = s.gate(base), s.gate(pert)
    assert ga.loc[:cut].equals(gb.loc[:cut])
    assert np.allclose(wa.loc[:cut], wb.loc[:cut])
    assert not ga.loc[cut:, "ue_last"].equals(gb.loc[cut:, "ue_last"])    # the perturbation did bite


def test_missing_vintages_raise():
    with pytest.raises(ValueError, match="alfred"):
        B1GrowthTrend().weights(panels())
