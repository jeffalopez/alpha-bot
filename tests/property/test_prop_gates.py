"""Property tests for the overfitting / stress gates (CLAUDE.md §6) (2026-11-30 hunt).

A gate verdict must be a function of (data, seed) alone, so a re-run reproduces it bit for bit and a reviewer
can audit it:
- `validation.spa_test`: same seed → identical p-values, statistics and table; p-values are probabilities with
  Hansen's ordering p_lower ≤ p_consistent ≤ p_upper; permuting the strategy columns changes nothing but the
  table order (the bootstrap indices are common to all columns);
- `validation.pbo`: deterministic, in [0, 1], invariant to permuting configs and to rescaling any config's
  returns by a positive constant (it ranks Sharpe ratios);
- `validation.speed_limit`: passes iff pre-cost Sharpe > 0 and cost ≤ ⅓ × 0.75 × Sharpe; more turnover or cost
  never turns a FAIL into a PASS;
- `stress.block_bootstrap` / `bootstrap_table`: same seed → identical; drawdown percentiles in [-1, 0] and
  monotone in severity.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from hypothesis import assume, given
from hypothesis import strategies as st

from alpha_bot.backtest import validation as V
from alpha_bot.backtest.stress import block_bootstrap, bootstrap_table

seeds = st.integers(0, 2**32 - 1)


def _excess(seed: int, n: int, k: int, drift: float) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    d = rng.standard_t(5, (n, k)) * 0.01 + drift * rng.normal(0, 1, k) * 1e-3
    return pd.DataFrame(d, columns=[f"s{j}" for j in range(k)])


@given(seeds, st.integers(30, 400), st.integers(1, 6), st.sampled_from([0.0, 0.5, 2.0]), seeds,
       st.sampled_from([None, 1.0, 5.0]))
def test_spa_is_deterministic_ordered_and_column_permutation_invariant(dseed, n, k, drift, bseed, block):
    x = _excess(dseed, n, k, drift)
    a = V.spa_test(x, n_boot=120, seed=bseed, block_length=block)
    b = V.spa_test(x.copy(), n_boot=120, seed=bseed, block_length=block)
    for f in ("p_rc", "p_spa_lower", "p_spa_consistent", "p_spa_upper", "stat_rc", "stat_spa", "block_length"):
        assert getattr(a, f) == getattr(b, f), f
    pd.testing.assert_frame_equal(a.table, b.table)
    assert a.best == b.best
    for p in (a.p_rc, a.p_spa_lower, a.p_spa_consistent, a.p_spa_upper):
        assert 0.0 <= p <= 1.0
    assert a.p_spa_lower <= a.p_spa_consistent <= a.p_spa_upper
    perm = list(np.random.default_rng(dseed).permutation(k))
    c = V.spa_test(x.iloc[:, perm], n_boot=120, seed=bseed, block_length=a.block_length)
    for f in ("p_rc", "p_spa_lower", "p_spa_consistent", "p_spa_upper"):
        assert getattr(c, f) == getattr(a, f), f"{f} depends on column order"
    assert c.best == a.best


@given(seeds, st.integers(2, 6), st.sampled_from([4, 6, 8]), st.integers(0, 40),
       st.lists(st.floats(0.1, 10.0), min_size=6, max_size=6))
def test_pbo_deterministic_bounded_and_invariant_to_order_and_scale(seed, n, blocks, extra, scales):
    rng = np.random.default_rng(seed)
    t = 2 * blocks + extra + 20
    x = pd.DataFrame(rng.normal(0.0003, 0.01, (t, n)) + rng.normal(0, 3e-4, n), columns=[f"c{j}" for j in range(n)])
    a = V.pbo(x, n_blocks=blocks)
    b = V.pbo(x.copy(), n_blocks=blocks)
    assert a.pbo == b.pbo and 0.0 <= a.pbo <= 1.0 and 0.0 <= a.prob_oos_loss <= 1.0
    np.testing.assert_array_equal(a.logits, b.logits)
    perm = list(rng.permutation(n))
    c = V.pbo(x.iloc[:, perm], n_blocks=blocks)
    assert math.isclose(c.pbo, a.pbo, abs_tol=1e-12)
    s = V.pbo(x * np.asarray(scales[:n]), n_blocks=blocks)
    assert math.isclose(s.pbo, a.pbo, abs_tol=1e-12)


@given(st.floats(0, 50), st.floats(0, 100), st.floats(1e-4, 1.0), st.floats(-3, 3), st.floats(0, 50),
       st.floats(0, 100))
def test_speed_limit_rule_and_monotonicity(turn, cost, vol, sr, dturn, dcost):
    r = V.speed_limit(turn, cost, vol, sr)
    expect = sr > 0 and turn * cost / 1e4 / vol <= V.SPEED_LIMIT_FRACTION * V.CARVER_HAIRCUT * sr
    assert r.passes == expect
    worse = V.speed_limit(turn + dturn, cost + dcost, vol, sr)
    assert not (worse.passes and not r.passes), "more turnover / cost turned a FAIL into a PASS"


@given(seeds, st.integers(5, 300), st.integers(1, 30), st.integers(1, 50), seeds)
def test_block_bootstrap_and_table_are_reproducible_and_bounded(dseed, n, block, horizon, seed):
    assume(n >= block)
    r = np.random.default_rng(dseed).normal(0.0004, 0.02, n)
    a = block_bootstrap(r, horizon, 50, block, seed)
    np.testing.assert_array_equal(a, block_bootstrap(r.copy(), horizon, 50, block, seed))
    assert a.shape == (50, horizon) and np.isin(a, r).all()
    t1 = bootstrap_table(r, (horizon,), 60, block, seed)
    t2 = bootstrap_table(r, (horizon,), 60, block, seed)
    pd.testing.assert_frame_equal(t1, t2)
    dd = t1.xs("max_dd", level="stat").iloc[0]
    assert ((dd >= -1.0) & (dd <= 0.0)).all()
    assert (np.diff(dd.to_numpy()) <= 1e-12).all(), "p99 drawdown must be at least as deep as p50"
