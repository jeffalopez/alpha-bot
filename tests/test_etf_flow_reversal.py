"""EFR-1 (research/prereg/etf-flow-reversal.md): synthetic panels and share counts only, no network."""
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from test_round3 import panels

from alpha_bot.data import ssga_shares as SS
from alpha_bot.strategies.etf_flow_reversal import SECTORS, FlowReversalTilt
from alpha_bot.strategies.library import month_end_decisions
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy


def data():
    return panels(n=700, seed=11, assets=["SPY", *SECTORS])


def fake_shares(p, seed=3):
    rng = np.random.default_rng(seed)
    idx = p.index
    sh = pd.DataFrame({s: 1e8 * np.exp(np.cumsum(rng.normal(0, 0.01, len(idx)))) for s in SECTORS}, index=idx)
    return sh.round(0)


def test_defaults_registered_and_validation():
    s = get_signal_strategy("etf_flow_reversal")()
    assert s.params["lookback"] == 21 and s.params["top_k"] == 3 and s.params["lag"] == 1
    assert s.params["sleeve"] == 0.5 and s.params["mode"] == "low_flow"
    with pytest.raises(ValueError):
        FlowReversalTilt(sleeve=1.5)
    with pytest.raises(ValueError):
        FlowReversalTilt(mode="nope")
    with pytest.raises(ValueError):
        FlowReversalTilt().weights(data())          # no shares injected


@pytest.mark.parametrize("k,lb", [(3, 21), (2, 16), (4, 26)])
def test_rule_matches_hand_computation(k, lb):
    p = data()
    sh = fake_shares(p)
    s = FlowReversalTilt(shares=sh, top_k=k, lookback=lb)
    w = s.weights(p)
    a = w.to_numpy()
    assert np.isfinite(a).all() and (a >= -1e-12).all()
    dec = pd.DatetimeIndex(s.rebalance)
    assert dec.isin(month_end_decisions(p)).all() and len(dec) > 20
    for d in dec[3::4]:
        i = p.index.get_loc(d)
        flow = {t: np.log(sh[t].iloc[i - 1]) - np.log(sh[t].iloc[i - 1 - lb]) for t in SECTORS}
        low = sorted(SECTORS, key=lambda t: flow[t])[:k]
        exp = pd.Series(0.0, index=w.columns)
        exp["SPY"] = 0.5
        for t in low:
            exp[t] += 0.5 / k
        np.testing.assert_allclose(w.loc[d].to_numpy(), exp.to_numpy(), atol=1e-12)
        assert np.isclose(w.loc[d].sum(), 1.0)


def test_share_row_dated_decision_day_is_never_used():
    """Lag 1: the decision at d must not change when the share row dated d (published only on d+1) changes."""
    p = data()
    sh = fake_shares(p)
    s0 = FlowReversalTilt(shares=sh)
    w0 = s0.weights(p)
    for d in pd.DatetimeIndex(s0.rebalance)[5::6]:
        bumped = sh.copy()
        bumped.loc[d:] *= np.linspace(0.2, 5.0, len(SECTORS))      # reorders every flow from d on
        w1 = FlowReversalTilt(shares=bumped).weights(p)
        np.testing.assert_allclose(w1.loc[d].to_numpy(), w0.loc[d].to_numpy())
        prev = p.index[p.index.get_loc(d) - 1]
        bumped2 = sh.copy()
        bumped2.loc[prev:] *= np.linspace(0.2, 5.0, len(SECTORS))
        w2 = FlowReversalTilt(shares=bumped2).weights(p)
        assert not np.allclose(w2.loc[d].to_numpy(), w0.loc[d].to_numpy())  # the d-1 row IS used


def test_lag0_placebo_uses_same_day_row():
    p = data()
    sh = fake_shares(p)
    s = FlowReversalTilt(shares=sh, lag=0)
    w0 = s.weights(p)
    d = pd.DatetimeIndex(s.rebalance)[10]
    bumped = sh.copy()
    bumped.loc[d:] *= np.linspace(0.2, 5.0, len(SECTORS))
    assert not np.allclose(FlowReversalTilt(shares=bumped, lag=0).weights(p).loc[d], w0.loc[d])


def test_no_lookahead_prices_and_shares():
    p = data()
    check_no_lookahead(FlowReversalTilt(shares=fake_shares(p)), p, n_dates=6)


def test_stale_shares_go_to_market_and_ew_control():
    p = data()
    sh = fake_shares(p)
    sh.loc[p.index[300]:p.index[400]] = np.nan                       # a long gap in the issuer file
    s = FlowReversalTilt(shares=sh.dropna())
    w = s.weights(p)
    gap_dec = [d for d in s.rebalance if p.index[330] <= d <= p.index[400]]
    assert gap_dec and all(np.isclose(w.loc[d, "SPY"], 1.0) for d in gap_dec)
    c = FlowReversalTilt(shares=sh, mode="ew_control")
    wc = c.weights(p)
    d = pd.DatetimeIndex(c.rebalance)[3]
    assert np.isclose(wc.loc[d, "SPY"], 0.5) and np.allclose(wc.loc[d, list(SECTORS)], 0.5 / 9)


def test_ssga_rows_clipped_and_holdout_refused(tmp_path):
    rows = [["XLK", "2023-01-03", "1", "10", "10"], ["XLK", "2022-12-30", "2", "5", "10"],
            ["XLK", "2022-12-29", "2", "4", "8"]]
    f = SS.frame_from_rows(rows)
    assert f.index.max() == pd.Timestamp("2022-12-30") and len(f) == 2 and f.index.is_monotonic_increasing
    with pytest.raises(ValueError):
        SS.load_shares(["XLK"], end="2023-01-01", cache_dir=tmp_path)
    with pytest.raises(ValueError):
        SS.parse_workbook(b"", "XLK", end="2023-02-01")


def test_integrity_report_flags_split_like_days():
    idx = pd.bdate_range("2010-01-04", periods=6)
    f = pd.DataFrame({"nav": [10, 10, 5, 5, 5, 5.0], "shares": [100, 100, 200, 200, 230, 230.0]}, index=idx)
    f["tna"] = f["nav"] * f["shares"]
    r = SS.integrity_report({"XLK": f})["XLK"]
    assert r["split_like_days"] == [str(idx[2].date())] and r["bad_shares"] == 0
    assert r["tna_ratio_max_abs_err"] < 1e-12


def test_shares_panel_drops_broken_rows_and_one_day_spikes():
    idx = pd.bdate_range("2014-10-01", periods=8)
    sh = np.array([100, 101, 102, 300, 103, 104, 105, 106.0])            # row 3: one-day spike
    nav = np.full(8, 10.0)
    tna = nav * sh
    tna[5] *= 1.5                                                          # row 5: TNA inconsistent, dropped
    f = pd.DataFrame({"nav": nav, "shares": sh, "tna": tna}, index=idx)
    p = SS.shares_panel({"XLK": f})["XLK"]
    assert idx[5] not in p.dropna().index
    assert p.max() < 200                                                  # the spike never moves the median
    assert p.loc[idx[2]] == 101 and p.loc[idx[4]] == 103
    for k in range(3, 8):                                                 # causal: rows after d never matter
        q = SS.shares_panel({"XLK": f.iloc[: k + 1]})["XLK"]
        assert q.dropna().equals(p.dropna().loc[: idx[k]])


# ------------------------------------------------------------------ the run script, end to end on synthetic data
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "etf_flow_reversal.py"


@pytest.fixture(scope="module")
def efr():
    spec = importlib.util.spec_from_file_location("efr_script", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    yield mod
    sys.modules.pop(spec.name, None)


def test_script_pipeline_on_synthetic_data(efr, monkeypatch):
    n = len(pd.bdate_range("2000-01-03", "2022-12-30"))
    p = panels(n=n, seed=5, assets=["SPY", *SECTORS])
    assert p.index.max() <= pd.Timestamp("2022-12-30")
    sh = fake_shares(p)
    monkeypatch.setattr(efr.R, "resolve_rf", lambda rf, d, idx: pd.Series(0.0, index=idx))
    D = {"data": p, "shares": sh}
    runs = {(c, w, b): efr.run_one(c, w, b, k, D) for c, w, b, k in efr.PLAN}
    assert len(runs) == len(efr.PLAN) == 12
    for r in runs.values():
        m = r["met"]
        assert m["end"] < "2023-01-01" and np.isfinite(m["ann_excess"]) and m["turnover"] > 0
    assert runs[("base", "PRE_DEV", 10.0)]["met"]["end"] <= "2015-12-31"
    assert runs[("base", "DEV", 10.0)]["met"]["start"] >= "2016-01-01"
    g = efr.gates(runs)
    assert len(g["bars"]) == 9 and all(isinstance(v, bool) for v in g["bars"].values())
    assert g["verdict"].split(" ")[0] in ("PASS", "FAIL", "AUDIT")
    co = efr.carve_out(runs)
    assert co["sum_excess_total"] != 0
    ic = efr.rank_ic(D, *efr.WIN["DEV"])
    assert ic["months"] > 70 and -1 <= ic["mean_ic"] <= 1
