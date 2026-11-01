"""Validation toolkit: SPA / Reality Check, haircuts, speed limit, IC, PBO, trial-counting rule."""
import math
from statistics import NormalDist

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest import research
from alpha_bot.backtest import validation as V
from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.signal import SignalStrategy
from alpha_bot.strategies.smoke import Momentum12_1

_N = NormalDist()


def make_dev_panels(n_sym=6, seed=1) -> Panels:
    """Random-walk panels over DEV and beyond (same recipe as test_research_harness)."""
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2016-01-04", "2024-06-28")
    bars = {}
    for k in range(n_sym):
        r = np.clip(rng.normal(0.0004, 0.01, len(idx)), -0.025, 0.025)
        close = 50 * (1 + k) * np.cumprod(1 + r)
        opn = np.r_[close[0], close[:-1]] * (1 + np.clip(rng.normal(0, 0.003, len(idx)), -0.004, 0.004))
        bars[f"S{k}"] = pd.DataFrame({"open": opn, "high": np.maximum(opn, close) * 1.002,
                                      "low": np.minimum(opn, close) * 0.998, "close": close, "volume": 1e6},
                                     index=idx)
    return Panels.from_bars(bars, benchmark=bars["S0"])


# ------------------------------------------------------------------ bootstrap
def test_stationary_bootstrap_block_lengths():
    rng = np.random.default_rng(0)
    idx = V.stationary_bootstrap_indices(2000, 50, 10.0, rng)
    assert idx.shape == (50, 2000) and idx.min() >= 0 and idx.max() < 2000
    cont = (idx[:, 1:] == (idx[:, :-1] + 1) % 2000).mean()
    assert cont == pytest.approx(0.9, abs=0.02)        # restart prob 1/10 ⇒ mean block 10


def test_optimal_block_length_grows_with_dependence():
    rng = np.random.default_rng(1)
    iid = rng.standard_normal(2000)
    ar = np.zeros(2000)
    e = rng.standard_normal(2000)
    for t in range(1, 2000):
        ar[t] = 0.8 * ar[t - 1] + e[t]
    assert V.optimal_block_length(iid) < 5
    assert V.optimal_block_length(ar) > 3 * V.optimal_block_length(iid)


# ------------------------------------------------------------------ SPA
def test_spa_on_pure_noise_rarely_rejects():
    rng = np.random.default_rng(2)
    rejections_spa = rejections_rc = 0
    sims = 60
    for s in range(sims):
        d = pd.DataFrame(rng.standard_normal((400, 5)) * 0.01)
        r = V.spa_test(d, n_boot=300, block_length=1.0, seed=s)
        assert r.p_spa_lower <= r.p_spa_consistent + 1e-12 <= r.p_spa_upper + 2e-12
        rejections_spa += r.p_spa_consistent < 0.05
        rejections_rc += r.p_rc < 0.05
    assert rejections_spa / sims <= 0.12 and rejections_rc / sims <= 0.12


def test_spa_detects_a_real_edge_among_noise():
    rng = np.random.default_rng(3)
    d = rng.standard_normal((1000, 6)) * 0.01
    d[:, 2] += 0.002                                    # t ≈ 6
    r = V.spa_test(pd.DataFrame(d, columns=list("abcdef")), n_boot=500, seed=0)
    assert r.best == "c" and r.p_spa_consistent < 0.01 and r.p_rc < 0.01


def test_spa_negative_edges_do_not_reject():
    rng = np.random.default_rng(4)
    d = rng.standard_normal((800, 3)) * 0.01 - 0.0005
    r = V.spa_test(pd.DataFrame(d), n_boot=300, seed=0)
    assert r.p_spa_consistent > 0.5


# ------------------------------------------------------------------ haircuts
def test_adjust_pvalues_known_values():
    p = [0.01, 0.04, 0.03, 0.02]
    assert V.adjust_pvalues(p, "bonferroni") == pytest.approx([0.04, 0.16, 0.12, 0.08])
    assert V.adjust_pvalues(p, "holm") == pytest.approx([0.04, 0.06, 0.06, 0.06])
    c4 = 1 + 1 / 2 + 1 / 3 + 1 / 4
    assert V.adjust_pvalues(p, "bhy") == pytest.approx([0.01 * 4 * c4] * 4)
    assert V.adjust_pvalues([0.01, float("nan")], "bhy")[1] == 1.0
    assert V.sharpe_pvalue(1.0, float("nan")) == 1.0 and V.sharpe_pvalue(float("nan"), 500) == 1.0


def test_harvey_liu_haircut():
    one = V.harvey_liu_haircut(1.0, 252 * 10, 1)
    assert one["sharpe_adj"].to_numpy() == pytest.approx([1.0] * 3)
    hl = V.harvey_liu_haircut(1.0, 252 * 10, 50, other_pvalues=[0.5] * 49)
    t = 1.0 * math.sqrt(10)
    p = 2 * (1 - _N.cdf(t))
    assert hl.loc["bonferroni", "p_adj"] == pytest.approx(50 * p)
    assert hl.loc["bonferroni", "sharpe_adj"] == pytest.approx(_N.inv_cdf(1 - 25 * p) / math.sqrt(10))
    assert hl.loc["holm", "sharpe_adj"] == pytest.approx(hl.loc["bonferroni", "sharpe_adj"])   # top-ranked
    assert 0 < hl.loc["bonferroni", "haircut"] < 1
    weak = V.harvey_liu_haircut(0.3, 252 * 5, 60)
    assert (weak["sharpe_adj"] == 0).all() and (weak["haircut"] == 1).all()
    assert V.carver_haircut(0.8) == pytest.approx(0.6)


# ------------------------------------------------------------------ speed limit
def test_speed_limit_numbers():
    s = V.speed_limit(2.7, 10, 0.133, 0.82)
    assert s.cost_sharpe == pytest.approx(2.7 * 0.001 / 0.133)
    assert s.limit == pytest.approx(0.82 * 0.75 / 3) and s.passes
    assert not V.speed_limit(50, 10, 0.15, 0.8).passes          # 0.33 SR/yr of cost > 0.2
    assert not V.speed_limit(1, 10, 0.15, -0.1).passes


def test_speed_limit_from_returns_adds_back_costs():
    rng = np.random.default_rng(5)
    idx = pd.bdate_range("2016-01-01", periods=2520)
    gross = pd.Series(rng.standard_normal(2520) * 0.01 + 0.0004, index=idx)
    turn, slip = 12.0, 5.0
    net = gross - turn * slip / 1e4 / 252
    s = V.speed_limit_from_returns(net, turn, cost_bps=10, slippage_bps_in_returns=slip)
    pre = gross.mean() * 252 / (net.std() * math.sqrt(252))
    assert s.pre_cost_sharpe == pytest.approx(pre, rel=1e-6)
    ex = V.speed_limit_from_returns(net, turn, bench=net * 0, basis="excess")
    assert ex.pre_cost_sharpe == pytest.approx(s.pre_cost_sharpe, rel=1e-6)


# ------------------------------------------------------------------ IC
def _ic_world(seed=6, n_sym=60, months=48, beta=0.05):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2016-01-01", periods=months * 21 + 5)
    me = V.month_end_dates(days)
    syms = [f"S{i}" for i in range(n_sym)]
    z = pd.DataFrame(rng.standard_normal((len(me), n_sym)), index=me, columns=syms)
    r = beta * z + 0.05 * rng.standard_normal(z.shape)          # return over month k → k+1
    px_me = (1 + r).cumprod().shift(1).fillna(1.0)               # price at decision k
    k = np.searchsorted(me.values, days.values, side="left")     # days ≤ me[k] belong to month k
    close = pd.DataFrame(px_me.to_numpy()[np.minimum(k, len(me) - 1)], index=days, columns=syms)
    opens = pd.DataFrame(px_me.to_numpy()[np.clip(k - 1, 0, len(me) - 1)], index=days, columns=syms)
    return z, close, opens


def test_ic_recovers_signal_and_decay():
    z, close, opens = _ic_world()
    same = V.cross_sectional_ic(z, close, entry="same")
    nxt = V.cross_sectional_ic(z, opens, entry="next")
    for res in (same, nxt):
        s = res.summary
        assert s.loc[1, "mean_ic"] > 0.5 and s.loc[1, "hit_rate"] > 0.95 and s.loc[1, "t_stat"] > 10
        assert abs(s.loc[2, "mean_ic"]) < 0.1 and list(s.index) == [1, 2, 3, 4, 5, 6]
        assert set(res.by_year.index) <= {2016, 2017, 2018, 2019, 2020}
    noise = V.cross_sectional_ic(z.sample(frac=1.0, axis=1, random_state=0).set_axis(z.columns, axis=1),
                                 close, entry="same")
    assert abs(noise.summary.loc[1, "mean_ic"]) < 0.1


def test_ic_respects_universe_and_strategy_scores():
    z, close, opens = _ic_world()
    uni = pd.DataFrame(True, index=close.index, columns=close.columns)
    uni.iloc[:, 30:] = False
    res = V.cross_sectional_ic(z, opens, universe=uni)
    assert res.n_names.max() <= 30

    class Fake:
        open = opens
        universe = None

    class S(SignalStrategy):
        name = "fake_scores"

        def weights(self, data, fundamentals=None):
            return pd.DataFrame()

        def scores(self, data, fundamentals=None):
            return z

    assert V.strategy_ic(S(), Fake()).summary.loc[1, "mean_ic"] > 0.5
    with pytest.raises(NotImplementedError):
        Momentum12_1().scores(None)


# ------------------------------------------------------------------ PBO
def test_pbo_noise_is_about_half_and_skill_is_low():
    rng = np.random.default_rng(7)
    noise = pd.DataFrame(rng.standard_normal((1600, 10)) * 0.01)
    r = V.pbo(noise)
    assert r.n_combinations == 12870 and 0.3 < r.pbo < 0.7
    skill = noise.copy()
    skill[3] += 0.0015
    r2 = V.pbo(skill)
    assert r2.pbo < 0.05 and r2.best_counts.idxmax() == "3"


# ------------------------------------------------------------------ registry: trial rule, store, SPA
def _row(kind, sharpe, strategy="s", n_obs=1500):
    return {"strategy": strategy, "params": {"k": kind}, "kind": kind, "sharpe": sharpe, "n_obs": n_obs,
            "slippage_bps": 5.0}


def test_trial_stats_counting_rule(tmp_path):
    reg = tmp_path / "trials.csv"
    for kind, sr in [("dev", 0.5), ("dev", 1.0), ("exploration", 0.7), ("robustness_predev", 0.6),
                     ("stress", 9.0), ("robustness_osap", 5.0), ("exploration_informal", float("nan")),
                     ("rerun", 9.0), ("walk_forward", 9.0)]:
        research.log_trial(_row(kind, sr), reg)
    n, var = research.trial_stats(reg)
    assert n == 7                                              # rerun + walk_forward excluded
    exp = np.var(np.array([0.5, 1.0, 0.7, 0.6]) / math.sqrt(252), ddof=1)
    assert var == pytest.approx(exp)


def test_trial_stats_counts_a_duplicated_row_once(tmp_path):
    """Audit 2026-11: 49 registry rows were byte-identical copies of an earlier trial row (same spec,
    window, costs and metrics; logged twice, once before and once after the `sharpe_excess` column
    existed). A copy is the same trial, so it must not raise N or weigh twice in the Sharpe variance."""
    reg = tmp_path / "trials.csv"
    for kind, sr in [("dev", 0.5), ("dev", 1.0), ("exploration", 0.7)]:
        research.log_trial(_row(kind, sr, strategy=f"s{sr}"), reg)
    research.log_trial({**_row("dev", 0.5, strategy="s0.5"), "sharpe_excess": 0.45}, reg)   # copy + backfill
    n, var = research.trial_stats(reg)
    assert n == 3
    assert var == pytest.approx(np.var(np.array([0.5, 1.0, 0.7]) / math.sqrt(252), ddof=1))
    research.log_trial({**_row("dev", 0.5, strategy="s0.5"), "period_start": "2007-01-01"}, reg)  # other window
    assert research.trial_stats(reg)[0] == 4


def test_excess_matrix_vol_matched_rf_finances_leverage_at_tbills():
    """The rf = 0 vol-matched comparison flatters low-vol books when T-bills pay: levering a strategy to
    SPY's vol means borrowing at rf. `vol_matched_rf` = rf + k·(r − rf) − b with k = σ(b − rf)/σ(r − rf),
    so a positive mean ⇔ a higher Sharpe in excess of T-bills than the benchmark."""
    rng = np.random.default_rng(3)
    idx = pd.bdate_range("2000-01-03", periods=3000)
    rf = pd.Series(0.04 / 252, index=idx)
    b = rf + rng.normal(0.06 / 252, 0.18 / math.sqrt(252), len(idx))
    r = rf + 0.25 * (b - rf)          # a de-levered SPY: same excess Sharpe, 1/4 the risk
    m0 = V.excess_matrix({"x": pd.DataFrame({"ret": r, "bench": b})}, "vol_matched")["x"]
    m1 = V.excess_matrix({"x": pd.DataFrame({"ret": r, "bench": b})}, "vol_matched_rf", rf=rf)["x"]
    assert m0.mean() * 252 > 0.02          # rf = 0 matching shows a fake edge (it scales the T-bill yield up)
    assert abs(m1.mean() * 252) < 1e-9     # financed at rf: no edge, as it should be
    with pytest.raises(ValueError):
        V.excess_matrix({"x": pd.DataFrame({"ret": r, "bench": b})}, "vol_matched_rf")


def test_vol_matched_spa_defaults_to_tbill_financing(monkeypatch):
    """Audit 2026-11 follow-up: the vol-matched SPA the round scripts report is rf-financed by default
    (`spa_vol_matched`, `spa_registry(mode="vol_matched_rf")`), with rf="auto" loading DTB3 from the cache.
    With no T-bill cache it raises instead of silently using rf = 0."""
    from alpha_bot.data import riskfree

    rng = np.random.default_rng(5)
    idx = pd.bdate_range("2005-01-03", periods=800)
    rf = pd.Series(0.03 / 252, index=idx)
    b = rf + rng.normal(0.05 / 252, 0.18 / math.sqrt(252), len(idx))
    fam = {"x": pd.DataFrame({"ret": rf + 0.3 * (b - rf), "bench": b}),
           "y": pd.DataFrame({"ret": rf + 0.5 * (b - rf) + rng.normal(0, 0.002, len(idx)), "bench": b})}
    seen = {}

    def fake_tbill(index, download=False):
        seen["download"] = download
        return rf.reindex(pd.DatetimeIndex(index))

    monkeypatch.setattr(riskfree, "tbill_returns", fake_tbill)
    explicit = V.spa_test(V.excess_matrix(fam, "vol_matched_rf", rf=rf), n_boot=200, mode="vol_matched_rf")
    auto = V.spa_vol_matched(fam, n_boot=200)
    assert auto.mode == V.VOL_MATCHED_DEFAULT == "vol_matched_rf" and seen["download"] is False
    assert auto.p_spa_consistent == explicit.p_spa_consistent
    pd.testing.assert_frame_equal(auto.table, explicit.table)
    legacy = V.spa_test(V.excess_matrix(fam, "vol_matched"), n_boot=200, mode="vol_matched")
    assert legacy.table["mean_excess_ann"].max() > auto.table["mean_excess_ann"].max()   # rf = 0 flatters
    monkeypatch.setattr(riskfree, "tbill_returns", lambda index, download=False: None)
    with pytest.raises(ValueError, match="T-bill"):
        V.spa_vol_matched(fam, n_boot=200)


def test_returns_store_and_header_migration(tmp_path):
    reg = tmp_path / "trials.csv"
    old_fields = research.TRIAL_FIELDS[:research.TRIAL_FIELDS.index("returns_hash")]   # pre-returns_hash header
    research.append_row(reg, old_fields, {"strategy": "old", "kind": "dev", "sharpe": 0.4})
    idx = pd.bdate_range("2016-01-04", periods=50)
    rets = pd.DataFrame({"ret": np.linspace(-0.01, 0.01, 50), "bench": 0.0}, index=idx)
    row = research.log_trial(_row("dev", 0.5, "new"), reg, returns=rets)
    t = research.load_trials(reg)
    assert list(t.columns) == research.TRIAL_FIELDS and len(t) == 2
    assert t["strategy"].tolist() == ["old", "new"] and t["returns_hash"].iloc[1] == row["returns_hash"]
    back = V.load_returns(row["returns_hash"], reg)
    pd.testing.assert_frame_equal(back, rets, check_freq=False)
    assert (tmp_path / "research_returns").is_dir()


def test_run_dev_saves_returns_and_registry_spa_pbo(tmp_path):
    p = make_dev_panels()
    p.universe = pd.DataFrame(True, index=p.index, columns=p.symbols)
    reg = tmp_path / "trials.csv"
    for n in (1, 2, 3):
        research.run_dev(Momentum12_1(top_n=n), p, registry=reg)
    research.run_dev(Momentum12_1(top_n=3), p, registry=reg, kind="rerun")   # same spec: deduped, not a trial
    assert research.trial_stats(reg)[0] == 3
    series = V.registry_returns(reg, ["momentum_12_1"])
    assert len(series) == 3 and all({"ret", "bench"} <= set(df.columns) for df in series.values())
    r = V.spa_registry(["momentum_12_1"], registry=reg, n_boot=200)
    assert 0 <= r.p_spa_consistent <= 1 and len(r.table) == 3
    pb = V.pbo_registry(["momentum_12_1"], registry=reg, n_blocks=8)
    assert 0 <= pb.pbo <= 1
    row = research.load_trials(reg).iloc[0]
    s = V.summarize(row, registry=reg, returns=series["momentum_12_1"]["ret"],
                    bench=series["momentum_12_1"]["bench"], turnover=5.0)
    assert s["n_trials"] == 3 and s["sharpe_haircut"] == pytest.approx(0.75 * row["sharpe"])
    assert isinstance(s["speed_limit"], V.SpeedLimit) and "psr_excess" in s
    assert "Harvey-Liu" in V.format_summary(row, registry=reg)


def test_run_dev_logs_sharpe_excess(tmp_path):
    p = make_dev_panels()
    reg = tmp_path / "trials.csv"
    run = research.run_dev(Momentum12_1(top_n=3), p, registry=reg, rf=1e-4)
    none = research.run_dev(Momentum12_1(top_n=3), p, registry=reg, rf=None, kind="rerun")
    t = research.load_trials(reg)
    assert t["sharpe_excess"].iloc[0] == pytest.approx(run.metrics.sharpe_excess, abs=1e-4)
    assert run.metrics.sharpe_excess < run.metrics.sharpe and run.bench_metrics.sharpe_excess is not None
    assert pd.isna(t["sharpe_excess"].iloc[1]) and none.metrics.sharpe == run.metrics.sharpe
