"""Portfolio allocator invariants (portfolio/allocator.py) and the deployment registry."""
import json

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.stress import HoldSymbol
from alpha_bot.backtest.vector import Panels, run_vector_backtest
from alpha_bot.portfolio.allocator import (
    AllocatorConfig,
    PortfolioStrategy,
    allocate,
    apply_caps,
    combine,
    inverse_vol_weights,
    ledoit_wolf,
    quarter_end_dates,
    target_allocation,
)
from alpha_bot.portfolio.deployments import (
    DEPLOYMENT_FIELDS,
    Deployment,
    active_budgets,
    load_deployments,
    record_deployment,
)
from alpha_bot.risk.manager import RiskLimits, RiskManager
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.signal import check_no_lookahead


def multi_panels(n=900, seed=11):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2016-01-04", periods=n)
    frames = {}
    for s, mu, vol in (("SPY", 0.0004, 0.012), ("TLT", 0.0001, 0.006), ("GLD", 0.0002, 0.009)):
        c = 100 * np.exp(np.cumsum(rng.normal(mu, vol, n)))
        o = c * np.exp(rng.normal(0, 0.002, n))
        frames[s] = pd.DataFrame({"open": o, "high": np.maximum(o, c) * 1.002, "low": np.minimum(o, c) * 0.998,
                                  "close": c, "volume": 1e6}, index=idx)
    b = 100 * np.exp(np.cumsum(np.full(n, 0.00005)))
    frames["CASH"] = pd.DataFrame({"open": b, "high": b, "low": b, "close": b, "volume": 0.0}, index=idx)
    fields = {f: pd.DataFrame({s: d[f] for s, d in frames.items()}) for f in ("open", "high", "low", "close",
                                                                              "volume")}
    return Panels(**fields, benchmark=frames["SPY"], meta={"calendar": idx})


def sleeve_returns(n=800, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2016-01-04", periods=n)
    return pd.DataFrame({"a": rng.normal(0.0004, 0.01, n), "b": rng.normal(0.0002, 0.005, n),
                         "c": rng.normal(0.0003, 0.02, n)}, index=idx)


# ------------------------------------------------------------------ estimators
def test_ledoit_wolf_matches_bruteforce_formula_and_is_psd():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(60, 4)) @ np.diag([1.0, 2.0, 0.5, 1.5])
    cov, delta = ledoit_wolf(X)
    Xc = X - X.mean(axis=0)
    T, N = Xc.shape
    S = Xc.T @ Xc / T
    mu = np.trace(S) / N
    d2 = np.sum((S - mu * np.eye(N)) ** 2)
    b2 = sum(np.sum((np.outer(x, x) - S) ** 2) for x in Xc) / T ** 2
    expected = min(b2, d2) / d2
    assert delta == pytest.approx(expected, rel=1e-10)
    assert 0 <= delta <= 1
    np.testing.assert_allclose(cov, expected * mu * np.eye(N) + (1 - expected) * S, rtol=1e-12)
    assert np.linalg.eigvalsh(cov).min() > 0


def test_inverse_vol_weights_and_floor():
    w = inverse_vol_weights(np.diag([0.01 ** 2, 0.02 ** 2]))
    np.testing.assert_allclose(w, [2 / 3, 1 / 3])
    w0 = inverse_vol_weights(np.diag([0.0, 0.02 ** 2]))      # all-cash sleeve: floored, not infinite
    assert np.isfinite(w0).all() and w0.sum() == pytest.approx(1.0)


def test_target_allocation_methods_and_blend():
    R = sleeve_returns()
    fixed, _ = target_allocation(R, AllocatorConfig(method="fixed", risk_budgets={"a": 2, "b": 1, "c": 1}))
    np.testing.assert_allclose(fixed, [0.5, 0.25, 0.25])
    iv, d = target_allocation(R, AllocatorConfig(method="inverse_vol"))
    assert iv[1] > iv[0] > iv[2] and 0 <= d <= 1                 # lowest vol gets the most capital
    bl, _ = target_allocation(R, AllocatorConfig(method="blend", risk_budgets={"a": 2, "b": 1, "c": 1}))
    np.testing.assert_allclose(bl, 0.5 * fixed + 0.5 * iv)
    short, _ = target_allocation(R.iloc[:10], AllocatorConfig(method="inverse_vol"))   # < min_obs → fixed
    np.testing.assert_allclose(short, [1 / 3] * 3)


def test_config_validation():
    with pytest.raises(ValueError):
        AllocatorConfig(method="mean_variance")
    with pytest.raises(ValueError):
        AllocatorConfig(limits=RiskLimits(allow_short=True))
    with pytest.raises(ValueError):
        AllocatorConfig(risk_budgets={"a": -1.0, "b": 2.0})


# ------------------------------------------------------------------ schedule
def test_quarter_end_dates_use_calendar_not_truncated_index():
    cal = pd.bdate_range("2016-01-04", "2017-12-29")
    q = quarter_end_dates(cal)
    assert list(q.strftime("%m-%d")) == ["03-31", "06-30", "09-30", "12-30", "03-31", "06-30", "09-29", "12-29"]
    cut = cal[cal <= "2016-05-17"]
    assert quarter_end_dates(cut)[-1] == pd.Timestamp("2016-05-17")          # naive: fake quarter-end
    assert quarter_end_dates(cut, cal)[-1] == pd.Timestamp("2016-03-31")     # calendar: none


def test_allocation_resets_only_on_first_day_or_quarter_ends_and_drifts_between():
    R = sleeve_returns()
    cfg = AllocatorConfig(method="inverse_vol", band=0.0)
    a = allocate(R, cfg)
    allowed = set(quarter_end_dates(R.index)) | {R.index[0]}
    assert set(a.decisions) <= allowed and a.decisions[0] == R.index[0]
    np.testing.assert_allclose(a.fractions.sum(axis=1), 1.0)
    assert (a.fractions >= 0).all().all()
    # between decisions, fractions drift exactly with sleeve returns
    i = R.index.get_loc(R.index[5])
    grown = a.fractions.iloc[i - 1] * (1 + R.iloc[i])
    np.testing.assert_allclose(a.fractions.iloc[i], grown / grown.sum())
    assert a.targets.dropna().index.isin(list(allowed)).all()


def test_band_suppresses_small_resets():
    R = sleeve_returns()
    loose = allocate(R, AllocatorConfig(method="fixed", band=0.5))
    tight = allocate(R, AllocatorConfig(method="fixed", band=0.0))
    assert list(loose.decisions) == [R.index[0]]
    assert len(tight.decisions) > 5


def test_allocate_is_deterministic():
    R = sleeve_returns()
    cfg = AllocatorConfig(vol_target=0.08, overlay_window=21)
    a1, a2 = allocate(R, cfg), allocate(R, cfg)
    pd.testing.assert_frame_equal(a1.fractions, a2.fractions)
    pd.testing.assert_series_equal(a1.exposure, a2.exposure)
    assert list(a1.decisions) == list(a2.decisions)


# ------------------------------------------------------------------ combine + caps
def test_combine_caps_match_risk_manager_and_no_shorts_no_leverage():
    rng = np.random.default_rng(4)
    idx = pd.bdate_range("2018-01-01", periods=60)
    syms = ["SPY", "TLT", "GLD", "X"]
    sw = {k: pd.DataFrame(rng.normal(0.4, 0.5, (60, 4)), index=idx, columns=syms) for k in ("a", "b")}
    sw["a"].iloc[3, 1] = np.nan
    sw["b"].iloc[7, 2] = np.inf
    R = pd.DataFrame(rng.normal(0, 0.01, (60, 2)), index=idx, columns=["a", "b"])
    limits = RiskLimits(max_position_weight=0.30, max_gross_exposure=1.0)
    cfg = AllocatorConfig(method="fixed", limits=limits)
    W = combine(sw, allocate(R, cfg), cfg)
    assert (W >= 0).all().all()
    assert (W <= 0.30 + 1e-12).all().all()
    assert (W.sum(axis=1) <= 1 + 1e-12).all()
    # identical to the RiskManager gate applied to the aggregated (shorts-dropped) rows
    a = allocate(R, cfg).fractions
    raw = sum(sw[k].replace([np.inf, -np.inf], np.nan).fillna(0).clip(lower=0).mul(a[k], axis=0) for k in sw)
    rm = RiskManager(limits)
    for d in idx[::7]:
        ref = rm.apply({s: float(x) for s, x in raw.loc[d].items() if x != 0})
        np.testing.assert_allclose(W.loc[d, syms].to_numpy(), [ref.get(s, 0.0) for s in syms], atol=1e-12)


def test_apply_caps_aggregates_per_symbol_across_sleeves():
    idx = pd.bdate_range("2018-01-01", periods=3)
    sw = {"a": pd.DataFrame({"SPY": 1.0}, index=idx), "b": pd.DataFrame({"SPY": 1.0}, index=idx)}
    R = pd.DataFrame(0.0, index=idx, columns=["a", "b"])
    cfg = AllocatorConfig(method="fixed", limits=RiskLimits(max_position_weight=0.6))
    W = combine(sw, allocate(R, cfg), cfg)
    np.testing.assert_allclose(W["SPY"], 0.6)       # 0.5 + 0.5 = 1.0 aggregated, capped at 0.6
    assert apply_caps(pd.DataFrame({"A": [-0.5, 2.0]}), RiskLimits(1.0)).to_numpy().ravel().tolist() == [0.0, 1.0]


def test_vol_overlay_scales_risky_and_moves_rest_to_cash():
    R = sleeve_returns()
    idx = R.index
    sw = {k: pd.DataFrame({"SPY": 0.9, "CASH": 0.1}, index=idx) for k in R.columns}
    cfg = AllocatorConfig(method="fixed", vol_target=0.05, overlay_window=21, cash_symbol="CASH")
    a = allocate(R, cfg)
    W = combine(sw, a, cfg)
    assert (a.exposure <= 1).all() and (a.exposure < 1).any()
    np.testing.assert_allclose(W["SPY"], 0.9 * a.exposure)
    np.testing.assert_allclose(W.sum(axis=1), 1.0)
    assert set(a.overlay_changes) <= set(idx)


# ------------------------------------------------------------------ as a strategy
def test_portfolio_strategy_no_lookahead_and_invariants():
    p = multi_panels()
    sleeves = {"b1": SpyVolTarget(cash_symbol="CASH"), "tlt": HoldSymbol(symbol="TLT"),
               "gld": HoldSymbol(symbol="GLD")}
    strat = PortfolioStrategy(sleeves, AllocatorConfig(method="blend", cov_window=126, min_obs=42))
    check_no_lookahead(strat, p, n_dates=4)
    W = strat.weights(p)
    assert (W >= 0).all().all() and (W.sum(axis=1) <= 1 + 1e-9).all()
    alloc = strat.last["allocation"]
    assert set(alloc.decisions) <= set(quarter_end_dates(p.index, p.meta["calendar"])) | {p.index[0]}
    assert set(alloc.decisions) <= set(strat.rebalance)
    res = run_vector_backtest(W, p.open, p.close, rebalance=strat.rebalance)
    assert res.equity.notna().all() and (res.weights.sum(axis=1) <= 1 + 1e-6).all()
    W2 = PortfolioStrategy(sleeves, AllocatorConfig(method="blend", cov_window=126, min_obs=42)).weights(p)
    pd.testing.assert_frame_equal(W, W2)                       # deterministic


# ------------------------------------------------------------------ deployments
def test_deployments_header_and_registry(tmp_path):
    from alpha_bot.backtest.research import REPO_ROOT
    header = (REPO_ROOT / "research" / "deployments.csv").read_text().splitlines()[0]
    assert header.split(",") == DEPLOYMENT_FIELDS
    path = tmp_path / "deployments.csv"
    kill = {"review": "quarterly", "max_dd_252d_p99": -0.30}
    d = Deployment("B1-paper-1", "spy_voltarget", "spy_voltarget", {"sigma_target": 0.16}, 0.7, "round1_b1",
                   kill, status="paper", git_sha="abc123")
    record_deployment(d, path)
    df = load_deployments(path)
    assert df.loc[0, "frozen_params"] == {"sigma_target": 0.16} and df.loc[0, "kill_rules"] == kill
    assert active_budgets(path) == {"spy_voltarget": 0.7}
    with pytest.raises(ValueError, match="sum"):
        record_deployment(Deployment("X-1", "x", "x", {}, 0.5, "p", kill, status="paper", git_sha="abc"), path)
    with pytest.raises(ValueError, match="kill_rules"):
        record_deployment(Deployment("Y-1", "y", "y", {}, 0.1, "p", {}, git_sha="abc"), path)
    with pytest.raises(ValueError, match="clean commit"):
        record_deployment(Deployment("Z-1", "z", "z", {}, 0.1, "p", kill, status="paper", git_sha="a-dirty"), path)
    record_deployment(Deployment("B1-paper-1", "spy_voltarget", "spy_voltarget", {}, 0.7, "round1_b1", kill,
                                 status="retired", git_sha="abc123"), path)
    assert active_budgets(path) == {}
    assert len(load_deployments(path, latest=False)) == 2
    raw = pd.read_csv(path)
    assert json.loads(raw.loc[0, "kill_rules"]) == kill
