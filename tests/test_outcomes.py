"""Bootstrap, haircut and wealth math of `backtest/outcomes.py` (long-horizon outcome report)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest import outcomes as oc


def _pool(n=600, seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("1970-01-31", periods=n, freq="ME")
    spy = rng.normal(0.008, 0.045, n)
    rf = pd.Series(0.003, index=idx)
    strat = 0.003 + 0.5 * (spy - 0.003) + 0.002 + rng.normal(0, 0.01, n)   # beta 0.5, alpha 0.2%/month
    return pd.DataFrame({"SPY": spy, "S": strat}, index=idx), rf


# ----------------------------------------------------------------- stationary bootstrap
def test_stationary_indices_shape_range_and_block_length():
    rng = np.random.default_rng(1)
    idx = oc.stationary_indices(100, 2000, 50, mean_block=10.0, rng=rng)
    assert idx.shape == (50, 2000) and idx.min() >= 0 and idx.max() < 100
    cont = (idx[:, 1:] == (idx[:, :-1] + 1) % 100)
    # P(continue) = 1 − 1/L, plus the 1/n chance that a fresh draw happens to be the next row
    assert abs(cont.mean() - (0.9 + 0.1 / 100)) < 0.01


def test_stationary_indices_block_one_is_iid_and_wraps():
    rng = np.random.default_rng(2)
    idx = oc.stationary_indices(5, 4000, 20, mean_block=1.0, rng=rng)
    counts = np.bincount(idx.ravel(), minlength=5) / idx.size
    assert np.allclose(counts, 0.2, atol=0.01)
    big = oc.stationary_indices(3, 50, 1, mean_block=1e9, rng=np.random.default_rng(3))
    assert set(np.diff(big[0]) % 3) == {1}                       # one block, wrapping 2 → 0


def test_stationary_indices_seeded_and_validated():
    a = oc.stationary_indices(30, 40, 5, 4.0, np.random.default_rng(7))
    b = oc.stationary_indices(30, 40, 5, 4.0, np.random.default_rng(7))
    assert np.array_equal(a, b)
    with pytest.raises(ValueError):
        oc.stationary_indices(30, 40, 5, 0.5, np.random.default_rng(7))


# ----------------------------------------------------------------- haircut
def test_capm_alpha_recovers_known_alpha_and_beta():
    idx = pd.RangeIndex(500)
    rng = np.random.default_rng(4)
    b = pd.Series(rng.normal(0.01, 0.04, 500), index=idx)
    rf = pd.Series(0.002, index=idx)
    r = rf + 0.003 + 0.6 * (b - rf)                              # exact: alpha 0.003, beta 0.6
    alpha, beta = oc.capm_alpha(r, b, rf)
    assert alpha == pytest.approx(0.003, abs=1e-12) and beta == pytest.approx(0.6, abs=1e-12)


def test_haircut_halves_alpha_and_keeps_risk_shape():
    pool, rf = _pool()
    a0, b0 = oc.capm_alpha(pool.S, pool.SPY, rf)
    h = oc.haircut_returns(pool.S, pool.SPY, rf, 0.5)
    a1, b1 = oc.capm_alpha(h, pool.SPY, rf)
    assert a0 > 0
    assert a1 == pytest.approx(0.5 * a0, rel=1e-9)
    assert b1 == pytest.approx(b0, rel=1e-9)
    assert h.std() == pytest.approx(pool.S.std(), rel=1e-12)     # only drift removed
    assert np.allclose(pool.S - h, 0.5 * a0)


def test_haircut_never_rewards_negative_alpha_and_spares_benchmark():
    pool, rf = _pool()
    pool["N"] = pool.SPY - 0.004                                 # alpha −0.4%/month
    out = oc.apply_haircut(pool, rf, 0.5)
    assert out.N.equals(pool.N)
    assert out.SPY.equals(pool.SPY)
    assert (out.S < pool.S).all()
    assert oc.apply_haircut(pool, rf, 0.0).equals(pool)
    with pytest.raises(ValueError):
        oc.haircut_returns(pool.S, pool.SPY, rf, 1.5)


# ----------------------------------------------------------------- cash flows and metrics
def test_wealth_paths_lump_and_monthly_closed_form():
    R = np.full((1, 24), 0.01)
    lump = oc.wealth_paths(R, oc.contribution_schedule(24, 1, "lump"))
    assert lump[0, -1] == pytest.approx(1.01 ** 24)
    c = oc.contribution_schedule(24, 1, "monthly")
    assert c.sum() == pytest.approx(1.0) and np.allclose(c, 1 / 24)
    mon = oc.wealth_paths(R, c)
    annuity_due = sum(1.01 ** (24 - k) for k in range(24)) / 24
    assert mon[0, -1] == pytest.approx(annuity_due)
    daily = oc.contribution_schedule(252, 21, "monthly")
    assert (daily > 0).sum() == 12 and daily.sum() == pytest.approx(1.0)


def test_drawdown_underwater_and_regret_on_a_hand_path():
    r = np.array([[0.10, -0.50, 0.20, 0.0, 1.0, 0.0]])          # V: 1.1 .55 .66 .66 1.32 1.32
    b = np.zeros_like(r)
    pm = oc.path_metrics(r, b, periods_per_year=2)
    assert pm.max_dd[0] == pytest.approx(-0.5)
    assert pm.underwater_share[0] == pytest.approx(3 / 6)          # −50%, −40%, −40%
    assert pm.longest_underwater_years[0] == pytest.approx(3 / 2)
    # years (2 steps each): (1.1·0.5 − 1) < 0 lags; (1.2·1 − 1) > 0; (2·1 − 1) > 0
    assert pm.years_lagging[0] == 1
    assert pm.years_behind[0] == pytest.approx(3 / 2)           # V < 1 on steps 2, 3, 4
    first_loss = oc.drawdowns(np.array([[0.9, 0.95]]))
    assert np.allclose(first_loss, [[-0.1, -0.05]])              # start value counts as the first peak


def test_small_dips_count_as_underwater_spell_but_not_deep_time():
    r = np.array([[-0.01, 0.0, 0.0, 0.02]])
    pm = oc.path_metrics(r, np.zeros_like(r), periods_per_year=4)
    assert pm.underwater_share[0] == 0.0                         # never ≥ 5% below the high
    assert pm.longest_underwater_years[0] == pytest.approx(3 / 4)


def test_simulate_identical_books_and_no_beat():
    pool, _ = _pool(240)
    pool["COPY"] = pool.SPY
    spec = oc.OutcomeSpec(years=(5,), n_paths=300, mean_block=6, periods_per_year=12)
    res = oc.simulate(pool[["SPY", "COPY"]], spec).set_index(["mode", "book"])
    for mode in ("lump", "monthly"):
        a, c = res.loc[(mode, "SPY")], res.loc[(mode, "COPY")]
        assert a.p50 == c.p50 and a.maxdd_median == c.maxdd_median
        assert c.p_beat_spy == 0.0 and c.years_behind_median == 0.0
    assert np.isnan(res.loc[("lump", "SPY")].p_beat_spy)


def test_simulate_constant_returns_match_closed_form():
    idx = pd.date_range("1990-01-31", periods=60, freq="ME")
    pool = pd.DataFrame({"SPY": 0.01, "S": 0.02}, index=idx)
    res = oc.simulate(pool, oc.OutcomeSpec(years=(10,), n_paths=50, mean_block=5)).set_index(["mode", "book"])
    assert res.loc[("lump", "S")].p10 == pytest.approx(1.02 ** 120)
    assert res.loc[("lump", "S")].p_beat_spy == 1.0
    assert res.loc[("lump", "S")].maxdd_p01 == 0.0 and res.loc[("lump", "S")].p_ever_loss30 == 0.0
    assert res.loc[("monthly", "SPY")].p50 == pytest.approx(sum(1.01 ** (120 - k) for k in range(120)) / 120)


def test_simulate_loss_flag_counts_money_put_in():
    idx = pd.date_range("1990-01-31", periods=12, freq="ME")
    pool = pd.DataFrame({"SPY": -0.05}, index=idx)
    res = oc.simulate(pool, oc.OutcomeSpec(years=(5,), n_paths=10, mean_block=3)).set_index("mode")
    assert res.loc["lump"].p_ever_loss30 == 1.0 and res.loc["lump"].p_dd30 == 1.0
    assert res.loc["monthly"].p_end_below_invested == 1.0


def test_run_cases_tags_and_haircut_lowers_only_the_strategy():
    pool, rf = _pool(240)
    spec = oc.OutcomeSpec(years=(5,), n_paths=200, mean_block=6, modes=("lump",))
    res = oc.run_cases(pool, rf, spec, (0.5, 0.0), "t")
    assert set(res.haircut) == {0.5, 0.0} and (res.pool == "t").all()
    k = res.set_index(["haircut", "book"])
    assert k.loc[(0.5, "S")].p50 < k.loc[(0.0, "S")].p50
    assert k.loc[(0.5, "SPY")].p50 == k.loc[(0.0, "SPY")].p50       # same seed, SPY untouched
