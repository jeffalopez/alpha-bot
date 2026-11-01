"""Crash-rehearsal tooling (backtest/stress.py): shock application, drawdown stats, bootstrap."""
import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.research import HoldoutViolation
from alpha_bot.backtest.stress import (
    Episode,
    HoldSymbol,
    Shock,
    apply_shock,
    block_bootstrap,
    bootstrap_table,
    kill_thresholds,
    longest_underwater,
    path_stats,
    rehearse,
    render_report,
    run_strategy,
    window_stats,
    write_report,
)
from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import SpyVolTarget


def flat_panels(n=300, start="2016-01-04", drift=0.0, seed=None):
    idx = pd.bdate_range(start, periods=n)
    if seed is None:
        c = 100 * (1 + drift) ** np.arange(n)
    else:
        c = 100 * np.exp(np.cumsum(np.random.default_rng(seed).normal(0.0003, 0.01, n)))
    o = c.copy()
    spy = pd.DataFrame({"open": o, "high": c * 1.01, "low": c * 0.99, "close": c, "volume": 1e6}, index=idx)
    b = 100 * (1.0001 ** np.arange(n))
    cash = pd.DataFrame({"open": b, "high": b, "low": b, "close": b, "volume": 0.0}, index=idx)
    fields = {f: pd.DataFrame({"SPY": spy[f], "CASH": cash[f]}) for f in ("open", "high", "low", "close", "volume")}
    return Panels(**fields, benchmark=spy.copy(), meta={"calendar": idx})


# ------------------------------------------------------------------ shocks
def test_gap_shock_shifts_open_and_rest_of_path_cash_untouched():
    p = flat_panels()
    d = p.index[100]
    s = apply_shock(p, Shock("gap", "gap", -0.10), d)
    np.testing.assert_allclose(s.close["SPY"].iloc[:100], p.close["SPY"].iloc[:100])
    np.testing.assert_allclose(s.open["SPY"].iloc[100], 0.9 * p.open["SPY"].iloc[100])
    np.testing.assert_allclose(s.close["SPY"].iloc[100:], 0.9 * p.close["SPY"].iloc[100:])
    pd.testing.assert_series_equal(s.close["CASH"], p.close["CASH"])
    np.testing.assert_allclose(s.benchmark["close"], s.close["SPY"])
    assert (s.low <= s.open).all().all() and (s.high >= s.close).all().all()
    assert p.close["SPY"].iloc[100] == 100.0      # input not mutated
    assert s.meta["shock"]["date"] == str(d.date())


def test_selloff_week_of_minus_3pct_days():
    p = flat_panels()
    s = apply_shock(p, Shock("wk", "selloff", -0.03, 5), p.index[50])
    r = s.close["SPY"].pct_change()
    np.testing.assert_allclose(r.iloc[50:55], -0.03)
    np.testing.assert_allclose(r.iloc[55:], 0.0, atol=1e-12)
    np.testing.assert_allclose(s.open["SPY"].iloc[51], s.close["SPY"].iloc[50])     # no overnight gap
    np.testing.assert_allclose(s.close["SPY"].iloc[-1], 100 * 0.97 ** 5)


def test_vol_spike_has_no_trend():
    p = flat_panels()
    s = apply_shock(p, Shock("v", "vol_spike", 0.04, 20), p.index[50])
    r = s.close["SPY"].pct_change().iloc[50:70]
    assert r.std() * np.sqrt(252) > 0.5
    np.testing.assert_allclose(s.close["SPY"].iloc[70:], p.close["SPY"].iloc[70:])
    with pytest.raises(ValueError):
        Shock("odd", "vol_spike", 0.04, 3)


def test_flash_crashes_recover_same_day():
    p = flat_panels()
    i = 80
    fo = apply_shock(p, Shock("fo", "flash_open", -0.20), p.index[i])
    np.testing.assert_allclose(fo.open["SPY"].iloc[i], 80.0)
    np.testing.assert_allclose(fo.low["SPY"].iloc[i], 80.0 * 0.99)
    pd.testing.assert_series_equal(fo.close["SPY"], p.close["SPY"])
    np.testing.assert_allclose(fo.open["SPY"].drop(p.index[i]), p.open["SPY"].drop(p.index[i]))
    fi = apply_shock(p, Shock("fi", "flash_intraday", -0.10), p.index[i])
    np.testing.assert_allclose(fi.low["SPY"].iloc[i], 0.9 * 99.0)
    pd.testing.assert_frame_equal(fi.open, p.open)
    pd.testing.assert_frame_equal(fi.close, p.close)


def test_gap_hits_a_fully_invested_holder_by_the_gap_and_fill_day_flash_hits_a_seller():
    p = flat_panels()
    hold = HoldSymbol(symbol="SPY")
    s = apply_shock(p, Shock("gap", "gap", -0.20), p.index[100])
    eq = run_strategy(hold, s).equity
    assert eq.iloc[100] / eq.iloc[99] - 1 == pytest.approx(-0.20, abs=1e-9)
    # a strategy that sells at the open of a flash-crash day locks the crash in
    w = pd.DataFrame({"SPY": 1.0, "CASH": 0.0}, index=p.index)
    w.iloc[99:] = [0.0, 1.0]

    class Seller(HoldSymbol):
        name = "seller"

        def weights(self, data, fundamentals=None):
            return w.reindex(data.index)
    fo = apply_shock(p, Shock("fo", "flash_open", -0.20), p.index[100])
    base, hit = run_strategy(Seller(), p).equity, run_strategy(Seller(), fo).equity
    assert hit.iloc[-1] / base.iloc[-1] - 1 == pytest.approx(-0.20, abs=0.002)


# ------------------------------------------------------------------ drawdown helpers
def test_window_stats_and_underwater_on_known_path():
    idx = pd.bdate_range("2020-01-01", periods=8)
    eq = pd.Series([100, 110, 99, 88, 95, 110, 112, 111], index=idx, dtype=float)
    st = window_stats(eq, idx[1], idx[4])
    assert st["max_dd"] == pytest.approx(88 / 110 - 1)
    assert st["trough"] == idx[3] and st["recovered"] == idx[5] and st["sessions_to_recover"] == 2
    assert st["return"] == pytest.approx(95 / 100 - 1)            # from the close before the window
    assert st["sessions_to_regain_start"] == 1                     # back at 100 → 110 on idx[1]
    assert longest_underwater(eq) == 3
    never = window_stats(pd.Series([100.0, 90, 80], index=idx[:3]), idx[1], idx[2])
    assert never["recovered"] is None and np.isnan(never["sessions_to_recover"])


def test_path_stats_known_values():
    paths = np.array([[0.1, -0.5, 0.0, 1.0], [0.0, 0.0, 0.0, 0.0]])
    st = path_stats(paths)
    np.testing.assert_allclose(st["max_dd"], [-0.5, 0.0])
    np.testing.assert_array_equal(st["underwater"], [2, 0])    # 1.1 → 0.55, 0.55, 1.1 (not below the high)
    np.testing.assert_allclose(st["total_return"], [0.1, 0.0])


# ------------------------------------------------------------------ bootstrap
def test_block_bootstrap_reproducible_with_seed_and_blocks_contiguous():
    r = np.arange(100, dtype=float) / 1000
    a = block_bootstrap(r, 50, 200, block=10, seed=42)
    b = block_bootstrap(r, 50, 200, block=10, seed=42)
    c = block_bootstrap(r, 50, 200, block=10, seed=43)
    np.testing.assert_array_equal(a, b)
    assert not np.array_equal(a, c)
    assert a.shape == (200, 50)
    steps = np.round(np.diff(a[:, :10], axis=1) * 1000)          # within a block: consecutive (circular)
    assert np.isin(steps, [1, -99]).all()
    t1 = bootstrap_table(r - 0.05, horizons=(20, 40), n_paths=300, block=5, seed=7)
    t2 = bootstrap_table(r - 0.05, horizons=(20, 40), n_paths=300, block=5, seed=7)
    pd.testing.assert_frame_equal(t1, t2)
    dd = t1.xs("max_dd", level="stat")
    assert (dd["p99"] <= dd["p50"]).all()                          # p99 is the more severe drawdown
    uw = t1.xs("underwater", level="stat")
    assert (uw["p99"] >= uw["p50"]).all() and (uw["p99"] <= np.array([20, 40])).all()
    k = kill_thresholds(t1, 40)
    assert k["max_dd"] == dd.loc[40, "p99"] and k["pct"] == 99


# ------------------------------------------------------------------ end to end
def test_rehearse_end_to_end_and_report(tmp_path):
    p = flat_panels(n=700, seed=3)
    eps = (Episode("test dip", p.index[300], p.index[340]),)
    r = rehearse(SpyVolTarget(cash_symbol="CASH"), p, episodes=eps, shock_dates=(str(p.index[400].date()),),
                 n_paths=200, horizons=(21, 63))
    assert set(r.episodes["curve"]) == {"strategy", "SPY"}
    assert len(r.shocks) >= 6 and r.shocks["max_dd"].le(0).all()
    gap = r.shocks[r.shocks["shock"] == "gap −20% at open"].iloc[0]
    assert gap["spy_max_dd"] <= -0.19
    md = render_report(r)
    assert "Monte Carlo" in md and "test dip" in md and "VFINX" in md
    path = write_report(r, tmp_path)
    assert path.name == "spy_voltarget.md" and path.read_text() == md


def test_rehearse_shock_symbols_limits_the_shock():
    p = flat_panels(n=700, seed=3)
    fields = {}
    for f in ("open", "high", "low", "close", "volume"):
        df = getattr(p, f).copy()
        df["GLD"] = 1e6 if f == "volume" else 50.0 * (1.0002 ** np.arange(len(df)))
        fields[f] = df
    two = Panels(**fields, benchmark=p.benchmark, meta=p.meta)
    s = apply_shock(two, Shock("gap", "gap", -0.10), two.index[400], ["SPY"])
    pd.testing.assert_series_equal(s.close["GLD"], two.close["GLD"])
    r = rehearse(HoldSymbol(symbol="GLD"), two, shocks=(Shock("gap −10%", "gap", -0.10),),
                 shock_dates=(str(two.index[400].date()),), n_paths=50, horizons=(63,), shock_symbols=["SPY"])
    assert r.settings["shock_symbols"] == ["SPY"]
    assert r.shocks["impact_vs_base"].abs().max() < 1e-12     # a GLD holder is untouched by an SPY-only gap
    assert r.shocks["spy_max_dd"].iloc[0] <= -0.09
    assert "injected into SPY (" in render_report(r)


def test_rehearsal_refuses_holdout_data():
    p = flat_panels(n=300, start="2022-06-01")
    assert p.index[-1] >= pd.Timestamp("2023-01-01")
    with pytest.raises(HoldoutViolation):
        run_strategy(HoldSymbol(symbol="SPY"), p)
