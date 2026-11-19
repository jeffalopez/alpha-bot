"""Offline tests for the vector engine, signal helpers, universe rule, research harness and holdout lock."""
import math

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest import holdout, research
from alpha_bot.backtest.engine import CostModel, run_backtest
from alpha_bot.backtest.vector import Panels, rebalance_dates, run_vector_backtest
from alpha_bot.data.bulk import split_segments
from alpha_bot.data.universe import (
    build_membership,
    candidate_symbols,
    membership_mask,
    month_end_sessions,
    reconcile_adjusted,
)
from alpha_bot.risk.manager import RiskLimits, RiskManager
from alpha_bot.strategies.builtin import BuyAndHold, TrendSMA
from alpha_bot.strategies.signal import (
    SignalStrategy,
    check_no_lookahead,
    market_trend_filter,
    scores_to_weights,
)
from alpha_bot.strategies.smoke import Momentum12_1


# ------------------------------------------------------------------ fixtures
def random_bars(n_sym=4, n_days=600, seed=0, start="2019-01-01", tz="UTC") -> dict[str, pd.DataFrame]:
    """Random walks with daily moves clipped to ±2.5% (so the old engine's 3% daily-loss pause can't fire)."""
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(start, periods=n_days, tz=tz)
    out = {}
    for k in range(n_sym):
        r = np.clip(rng.normal(0.0004, 0.01, n_days), -0.025, 0.025)
        close = 50 * (1 + k) * np.cumprod(1 + r)
        gap = np.clip(rng.normal(0, 0.003, n_days), -0.004, 0.004)
        opn = np.r_[close[0], close[:-1]] * (1 + gap)
        out[f"S{k}"] = pd.DataFrame({"open": opn, "high": np.maximum(opn, close) * 1.002,
                                     "low": np.minimum(opn, close) * 0.998, "close": close,
                                     "volume": 1e6}, index=idx)
    return out


def panels_from(bars, with_bench=True) -> Panels:
    p = Panels.from_bars(bars, benchmark=bars["S0"] if with_bench else None)
    return p


def make_dev_panels(n_sym=6, seed=1) -> Panels:
    bars = random_bars(n_sym, n_days=pd.bdate_range("2016-01-04", "2024-06-28").size, seed=seed,
                       start="2016-01-04", tz=None)
    return Panels.from_bars(bars, benchmark=bars["S0"])


def reference_risk():
    return RiskManager(RiskLimits(max_position_weight=1.0))


# ------------------------------------------------------------------ vector engine ≡ reference engine
@pytest.mark.parametrize("n_sym", [1, 4])
def test_vector_matches_reference_buy_and_hold(n_sym):
    bars = random_bars(n_sym)
    syms = list(bars)
    ref = run_backtest(BuyAndHold(syms), bars, 100_000, CostModel(slippage_bps=5), risk=reference_risk())
    p = panels_from(bars)
    w = pd.DataFrame(1.0 / n_sym, index=p.index, columns=syms)
    vec = run_vector_backtest(w, p.open, p.close, slippage_bps=5, band=0.01, rebalance="daily")
    rel = (vec.equity / ref.equity - 1).abs()
    assert rel.max() < 0.005
    assert vec.equity.iloc[-1] == pytest.approx(ref.equity.iloc[-1], rel=1e-6)
    assert vec.total_costs == pytest.approx(ref.total_costs, rel=1e-6)


def test_vector_matches_reference_trend_sma():
    bars = random_bars(4, seed=3)
    syms = list(bars)
    window = 50
    ref = run_backtest(TrendSMA(syms, window=window), bars, 100_000, CostModel(slippage_bps=5),
                       risk=reference_risk())
    p = panels_from(bars)
    sma = p.close.rolling(window, min_periods=window).mean()
    w = (p.close > sma).astype(float) / len(syms)
    vec = run_vector_backtest(w, p.open, p.close, slippage_bps=5, band=0.01)
    assert (vec.equity / ref.equity - 1).abs().max() < 0.005
    assert vec.equity.iloc[-1] == pytest.approx(ref.equity.iloc[-1], rel=1e-6)
    assert (vec.trades > 0).sum() == len({t.time for t in ref.trades})


def test_fill_at_next_open_and_costs_on_turnover():
    idx = pd.bdate_range("2020-01-01", periods=4)
    opens = pd.DataFrame({"A": [100, 100, 150, 150]}, index=idx, dtype=float)
    closes = opens.copy()
    w = pd.DataFrame({"A": 1.0}, index=idx)
    res = run_vector_backtest(w, opens, closes, initial_cash=1_000, slippage_bps=0)
    assert res.equity.iloc[-1] == pytest.approx(1_500)   # bought at bar 1 open = 100
    res = run_vector_backtest(w, opens, closes, initial_cash=1_000, slippage_bps=10)
    assert res.turnover.iloc[1] == pytest.approx(1.0, rel=2e-3)
    assert res.costs.iloc[1] == pytest.approx(1_000 * 10 / 10_000, rel=2e-3)


def test_monthly_rebalance_trades_only_after_month_end():
    bars = random_bars(3, n_days=130, seed=5)
    p = panels_from(bars)
    rng = np.random.default_rng(0)
    w = pd.DataFrame(rng.dirichlet(np.ones(3), len(p.index)), index=p.index, columns=p.symbols)
    res = run_vector_backtest(w, p.open, p.close, rebalance="monthly", band=0.0)
    me = rebalance_dates(p.index, "monthly")
    fill_days = p.index[p.index.get_indexer(me[:-1]) + 1]
    assert set(res.trades[res.trades > 0].index) <= set(fill_days)


def test_delisted_position_is_liquidated_at_last_close():
    idx = pd.bdate_range("2020-01-01", periods=10)
    close = pd.DataFrame({"A": np.r_[np.full(5, 10.0), np.full(5, np.nan)], "B": 20.0}, index=idx)
    w = pd.DataFrame({"A": 0.5, "B": 0.5}, index=idx)
    res = run_vector_backtest(w, close, close, initial_cash=1_000, slippage_bps=0, band=0.01)
    assert res.weights["A"].iloc[-1] == 0.0
    assert res.equity.iloc[-1] == pytest.approx(1_000, rel=1e-9)
    assert res.trades.iloc[5] >= 1   # forced sale on the first session after A's last bar


# ------------------------------------------------------------------ score → weights
def test_scores_to_weights_top_n_cap_and_filter():
    idx = pd.bdate_range("2020-01-01", periods=3)
    s = pd.DataFrame([[5, 4, 3, 2, np.nan], [1, 2, 3, 4, 5], [1, 1, 1, 1, 1]], index=idx,
                     columns=list("ABCDE"), dtype=float)
    w = scores_to_weights(s, top_n=2)
    assert w.iloc[0].to_dict() == {"A": 0.5, "B": 0.5, "C": 0, "D": 0, "E": 0}
    assert w.iloc[1][["D", "E"]].tolist() == [0.5, 0.5]
    q = scores_to_weights(s, top_quantile=0.5)
    assert (q.iloc[1] > 0).sum() == 3            # ceil(5 * 0.5)
    sw = scores_to_weights(s, top_n=3, weighting="score", max_weight=0.4)
    assert sw.iloc[0].max() <= 0.4 + 1e-12 and sw.iloc[0].sum() == pytest.approx(1.0)
    capped = scores_to_weights(s, top_n=2, max_weight=0.3)
    assert capped.iloc[0].sum() == pytest.approx(0.6)   # 2 × 30%, the rest stays in cash
    trend = pd.Series([True, False, True], index=idx)
    f = scores_to_weights(s, top_n=2, trend_filter=trend)
    assert f.iloc[1].sum() == 0 and f.iloc[0].sum() == pytest.approx(1)
    vol = pd.DataFrame(1.0, index=idx, columns=s.columns)
    vol["A"] = 2.0
    iv = scores_to_weights(s, top_n=2, weighting="inverse_vol", vol=vol)
    assert iv.iloc[0]["B"] == pytest.approx(2 * iv.iloc[0]["A"])
    elig = pd.DataFrame(True, index=idx, columns=s.columns)
    elig["A"] = False
    assert scores_to_weights(s, top_n=1, eligible=elig).iloc[0]["B"] == 1.0


def test_no_lookahead_momentum_and_detector_catches_leak():
    p = make_dev_panels()
    p.universe = pd.DataFrame(True, index=p.index, columns=p.symbols)
    check_no_lookahead(Momentum12_1(top_n=2), p)
    check_no_lookahead(Momentum12_1(top_n=2, trend_filter=True), p)

    class Leaky(SignalStrategy):
        name = "leaky_test"
        default_params = {}

        def weights(self, data, fundamentals=None):
            fwd = data.close.shift(-5) / data.close - 1        # peeks 5 days ahead
            return scores_to_weights(fwd, top_n=1)

    with pytest.raises(AssertionError, match="future"):
        check_no_lookahead(Leaky(), p)


def test_market_trend_filter_warmup_is_off():
    s = pd.Series(np.arange(1, 301, dtype=float))
    f = market_trend_filter(s, 200)
    assert not f.iloc[:199].any() and f.iloc[250]


# ------------------------------------------------------------------ universe
def test_membership_is_point_in_time_and_filters_price():
    idx = pd.bdate_range("2020-01-01", periods=140)
    rng = np.random.default_rng(2)
    close = pd.DataFrame(rng.uniform(10, 20, (140, 5)), index=idx, columns=list("ABCDE"))
    vol = pd.DataFrame(rng.uniform(1e5, 2e5, (140, 5)), index=idx, columns=close.columns)
    vol["A"] *= 10                      # most liquid
    close["B"] = 3.0                    # fails $5 filter
    vol["B"] *= 100
    m = build_membership(close, vol, n=2, adv_window=20, min_obs=15)
    assert m.index.equals(month_end_sessions(idx))
    assert m["A"].iloc[1:].all() and not m["B"].any()
    assert (m.sum(axis=1).iloc[1:] == 2).all()
    # changing data after a date cannot change membership on that date
    d = m.index[2]
    close2, vol2 = close.copy(), vol.copy()
    vol2.loc[vol2.index > d, "C"] *= 1000
    m2 = build_membership(close2, vol2, n=2, adv_window=20, min_obs=15)
    pd.testing.assert_frame_equal(m.loc[:d], m2.loc[:d])
    mask = membership_mask(m, idx)
    assert mask.loc[d].equals(m.loc[d]) and mask.loc[idx[idx > d][0]].equals(m.loc[d])


def test_membership_dedupes_identical_tickers():
    idx = pd.bdate_range("2020-01-01", periods=60)
    rng = np.random.default_rng(3)
    close = pd.DataFrame(rng.uniform(10, 20, (60, 3)), index=idx, columns=["OLD", "NEW", "X"])
    close["OLD"] = close["NEW"]
    vol = pd.DataFrame(1e6, index=idx, columns=close.columns)
    m = build_membership(close, vol, n=3, adv_window=20, min_obs=15,
                         priority=pd.Series({"NEW": 0, "OLD": 1, "X": 0}))
    assert m["NEW"].iloc[-1] and not m["OLD"].any()


def test_candidates_reject_etfs_adrs_from_any_source():
    assets = {
        "active": [
            {"symbol": "AAPL", "exchange": "NASDAQ", "name": "Apple Inc. Common Stock", "status": "active"},
            {"symbol": "GSK", "exchange": "NYSE", "name": "GSK plc American Depositary Shares", "status": "active"},
            {"symbol": "SPYM", "exchange": "ARCA", "name": "SPDR Portfolio S&P 500 ETF", "status": "active"},
            {"symbol": "QQQ", "exchange": "NASDAQ", "name": "Invesco QQQ Trust, Series 1", "status": "active"},
        ],
        "inactive": [
            {"symbol": "CELG", "exchange": "NASDAQ", "name": "Celgene Corporation", "status": "inactive"},
            {"symbol": "CA_DELISTED", "exchange": "NASDAQ", "name": "", "status": "inactive"},
            {"symbol": "HTZGQ", "exchange": "OTC", "name": "Hertz Global", "status": "inactive"},
        ],
    }
    c = candidate_symbols(assets, {"GSK": "", "SPLG": "SPYM", "TWTR": ""}, ["MON"])
    syms = set(c.symbol)
    assert {"AAPL", "CELG", "CA", "HTZGQ", "TWTR", "MON"} <= syms
    assert not syms & {"GSK", "SPYM", "SPLG", "QQQ"}


@pytest.mark.parametrize("name,common", [
    ("Energy Transfer LP Common Units", True),
    ("Plains GP Holdings, L.P. Class A Units representing Limited Partner Interests", True),
    ("Star Group, L.P. Common Units Representing Limited Partner Interest", True),
    ("Brookfield Infrastructure Partners L.P. Limited Partnership Units", True),
    ("Apple Inc. Common Stock", True),
    ("Gores Holdings X, Inc. Units", False),                         # SPAC unit
    ("Reinvent Technology Partners Z Units, each consisting of one Class A ordinary share", False),
    ("ToughBuilt Industries, Inc. Class A Units", False),            # IPO unit, not an LP/LLC
    ("Duke Energy Corporation Corporate Units", False),              # equity-unit bundle
    ("PermRock Royalty Trust Trust Unit", False),
    ("Energy Transfer LP 9.250% Series I Fixed Rate Perpetual Preferred Units", False),
    ("Grayscale Avalanche Staking ETF Common Units of Fractional Undivided Beneficial Interest", False),
])
def test_is_common_keeps_mlp_common_units(name, common):
    from alpha_bot.data.universe import _is_common
    assert _is_common(name) is common


def test_reconcile_adjusted_repairs_bad_adjustment_and_splits_ticker_transfer():
    idx = pd.bdate_range("2019-01-01", periods=6)
    raw = pd.DataFrame({"close": [94.0, 95, 83.4, 82, 82, 81]}, index=idx)
    adj = pd.DataFrame({"open": [397.0, 401, 71, 69, 69, 68], "close": [397.0, 401, 70.5, 69.3, 69.3, 68.4],
                        "volume": 1e6}, index=idx)
    out, ev = reconcile_adjusted("NVS", adj, raw)
    assert list(out) == ["NVS"] and ev[0][-1] == "rescaled"
    r = out["NVS"]["close"].pct_change()
    assert r.iloc[2] == pytest.approx(83.4 / 95 - 1, rel=1e-9)        # adjusted move now equals raw move
    assert r.iloc[1] == pytest.approx(401 / 397 - 1, rel=1e-9)        # earlier returns untouched
    # both raw and adjusted collapse but disagree → ticker transfer → two instruments
    raw2 = pd.DataFrame({"close": [16.4, 16.06, 6.92, 6.21]}, index=idx[:4])
    adj2 = pd.DataFrame({"close": [65.6, 64.24, 6.92, 6.21], "open": 1.0, "volume": 1e6}, index=idx[:4])
    out2, ev2 = reconcile_adjusted("ARNC", adj2, raw2)
    assert list(out2) == [f"ARNC~{idx[1]:%Y%m%d}", "ARNC"] and ev2[0][-1] == "split"
    # a genuine crash (raw ≈ adjusted) is left alone
    raw3 = pd.DataFrame({"close": [10.0, 10, 4, 4]}, index=idx[:4])
    out3, ev3 = reconcile_adjusted("PCG", raw3.assign(open=1.0, volume=1.0), raw3)
    assert ev3 == [] and out3["PCG"]["close"].iloc[2] == 4


def test_split_segments_on_ticker_reuse():
    idx = pd.bdate_range("2016-01-04", periods=400)
    df = pd.DataFrame({"open": 1.0, "high": 1.0, "low": 1.0, "close": 100.0, "volume": 1e6}, index=idx)
    df.iloc[100:300, df.columns.get_loc("volume")] = 0          # filler bars
    df.iloc[300:, df.columns.get_loc("close")] = 10.0           # new security under the same ticker
    segs = split_segments("MON", df)
    assert list(segs) == [f"MON~{idx[99]:%Y%m%d}", "MON"]
    assert len(segs["MON"]) == 100


# ------------------------------------------------------------------ research harness
def test_clip_to_dev_removes_holdout_rows():
    p = make_dev_panels()
    assert p.index.max() > research.DEV[1]
    cut, fund = research.clip_to_dev(p, {"gp": p.close})
    assert cut.index.max() <= research.DEV[1] and fund["gp"].index.max() <= research.DEV[1]
    assert cut.benchmark.index.max() <= research.DEV[1]
    with pytest.raises(research.HoldoutViolation):
        research.clip_to_dev(p, end="2023-06-30")
    long = pd.DataFrame({"filed": pd.to_datetime(["2022-12-30", "2023-01-03"]), "x": [1, 2]})
    assert len(research.clip_to_dev(p, long)[1]) == 1


def test_run_dev_never_shows_holdout_to_strategy_and_logs(tmp_path):
    p = make_dev_panels()
    seen = {}

    class Probe(SignalStrategy):
        name = "probe_test"
        default_params = {"k": 1}

        def weights(self, data, fundamentals=None):
            seen["max"] = data.index.max()
            return pd.DataFrame(1.0 / len(data.symbols), index=data.index, columns=data.symbols)

    reg = tmp_path / "trials.csv"
    run = research.run_dev(Probe(), p, registry=reg)
    assert seen["max"] <= research.DEV[1] and run.equity.index.max() <= research.DEV[1]
    research.run_dev(Probe(k=2), p, registry=reg)
    t = research.load_trials(reg)
    assert len(t) == 2 and list(t["params"]) == ['{"k": 1}', '{"k": 2}']
    assert {"git_sha", "timestamp", "sharpe", "period_start", "period_end"} <= set(t.columns)
    assert t["period_end"].max() <= "2022-12-31"
    n, var = research.trial_stats(reg)
    assert n == 2 and var >= 0
    with pytest.raises(research.HoldoutViolation):
        research.run_dev(Probe(), p, end="2023-03-01", registry=reg)
    with pytest.raises(ValueError):
        research.run_dev(Probe(), p, slippage_bps=1, registry=reg)


def test_sweep_and_walk_forward_log_every_trial(tmp_path):
    p = make_dev_panels()
    p.universe = pd.DataFrame(True, index=p.index, columns=p.symbols)
    reg = tmp_path / "trials.csv"
    df = research.sweep(Momentum12_1, {"top_n": [1, 2, 3]}, p, registry=reg)
    assert len(df) == 3 and len(research.load_trials(reg)) == 3
    assert df["dsr_sweep"].between(0, 1).all()
    wf = research.walk_forward(Momentum12_1, {"top_n": [1, 3]}, p, registry=reg, first_test_year=2018)
    assert list(wf.chosen.index) == [2018, 2019, 2020, 2021, 2022]
    assert wf.oos_equity.index.max() <= research.DEV[1]
    t = research.load_trials(reg)
    assert len(t) == 3 + 2 + 1 and t["kind"].iloc[-1] == "walk_forward"
    assert research.trial_stats(reg)[0] == 5     # walk-forward summary isn't double counted


# ------------------------------------------------------------------ Sharpe statistics
def test_psr_and_dsr_sanity():
    assert research.probabilistic_sharpe(0.1, 500, 0, 3, sr_benchmark=0.1) == pytest.approx(0.5)
    assert research.probabilistic_sharpe(0.1, 500) > research.probabilistic_sharpe(0.1, 50)
    # E[max of N standard normals] ≈ 2.51 for N = 100; the paper's approximation gives 2.53
    assert research.expected_max_sharpe(100, 1.0) == pytest.approx(2.51, abs=0.05)
    assert research.expected_max_sharpe(1, 1.0) == 0.0
    sr, T = 0.08, 1000
    assert research.deflated_sharpe(sr, T, 1, 0.001) == pytest.approx(research.probabilistic_sharpe(sr, T))
    dsrs = [research.deflated_sharpe(sr, T, n, 0.5 / 252) for n in (1, 10, 100, 1000)]
    assert all(a > b for a, b in zip(dsrs, dsrs[1:], strict=False))
    # Bailey & López de Prado (2014) numerical example: SR 2.5 ann., 5y daily, skew -3, kurt 10,
    # 100 trials, V[SR] 0.5 ann. → SR0 ≈ 0.1132 per period, DSR ≈ 0.9004
    d = 250
    assert research.expected_max_sharpe(100, 0.5 / d) == pytest.approx(0.1132, abs=1e-4)
    assert research.deflated_sharpe(2.5 / math.sqrt(d), 1250, 100, 0.5 / d, -3, 10) == pytest.approx(0.9004,
                                                                                                    abs=1e-3)


# ------------------------------------------------------------------ holdout lock
def test_holdout_requires_flag_and_logs_every_look(tmp_path):
    p = make_dev_panels()
    p.universe = pd.DataFrame(True, index=p.index, columns=p.symbols)
    log = tmp_path / "holdout_log.csv"
    with pytest.raises(holdout.HoldoutNotConfirmed):
        holdout.run_holdout(Momentum12_1(top_n=2), p, confirm=False, log_path=log)
    assert holdout.prior_looks(log) == 0
    out = holdout.run_holdout(Momentum12_1(top_n=2), p, confirm=True, log_path=log,
                              trials_registry=tmp_path / "t.csv")
    assert out["equity"].index.min() >= research.HOLDOUT[0]
    holdout.run_holdout(Momentum12_1(top_n=2), p, confirm=True, log_path=log, trials_registry=tmp_path / "t.csv")
    logged = pd.read_csv(log)
    assert holdout.prior_looks(log) == 2 and list(logged["look_number"]) == [1, 2]


def test_holdout_cli_refuses_without_flag(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("ALPHA_BOT_RESEARCH_DIR", str(tmp_path))
    with pytest.raises(SystemExit) as e:
        holdout.main(["--strategy", "momentum_12_1"])
    assert e.value.code == 2
    assert "Prior holdout looks logged: 0" in capsys.readouterr().out
    assert not (tmp_path / "holdout_log.csv").exists()


def test_clip_to_dev_passes_undated_identifier_lists():
    from alpha_bot.backtest.research import _clip_obj
    f = {"cik_map": {"AAA": [1, 2]}, "s": pd.DataFrame({"filing_date": pd.to_datetime(["2022-12-30", "2023-01-03"])})}
    out = _clip_obj(f, pd.Timestamp("2022-12-31"))
    assert out["cik_map"] == {"AAA": [1, 2]} and len(out["s"]) == 1
    with pytest.raises(TypeError):
        _clip_obj({"x": [pd.Timestamp("2023-01-03")]}, pd.Timestamp("2022-12-31"))
