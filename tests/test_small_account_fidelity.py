"""Small-account fidelity check (backtest/small_account_fidelity.py) and its use in GO_LIVE_PLAN row T4g."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from alpha_bot.backtest import small_account_fidelity as F
from alpha_bot.ops import golive_plan as GP

REPO = Path(__file__).resolve().parents[1]
PX = {"SPY": 700.0, "BIL": 91.0, "DBC": 30.0, "EFA": 100.0}
ALL_FRAC = dict.fromkeys(PX, True)


def rep(day, targets, prices=PX, reason="rebalance_day"):
    return {"mode": "execute", "status": "ok", "fill_date": day, "trade_reason": reason if targets else None,
            "plan": {"effective_targets": targets} if targets else {},
            "positions": {s: {"price": p} for s, p in prices.items()}}


def test_entry_with_fractional_shares_hits_the_target_and_whole_shares_cannot_buy_spy():
    t = {"SPY": 0.33, "BIL": 0.60, "DBC": 0.06}
    e, pos, cash = F.entry_check(t, PX, 1000.0, ALL_FRAC, "fractional")
    assert e.max_abs_err < 1e-4 and e.unheld == [] and abs(e.cash_weight - 0.01) < 1e-3
    w, _, _ = F.entry_check(t, PX, 1000.0, ALL_FRAC, "whole")
    assert "SPY" in w.unheld and w.cash_weight > 0.30                    # a $700 share at a $330 target
    small, _, _ = F.entry_check(t, PX, 300.0, ALL_FRAC, "fractional", 25.0)    # what-if: the old fixed $25
    assert "DBC" in small.below_min_trade and "DBC" in small.unheld      # 6% of $300 = $18 < $25 minimum
    scaled, _, _ = F.entry_check(t, PX, 300.0, ALL_FRAC, "fractional")        # live: $1.50 minimum at $300
    assert scaled.unheld == [] and scaled.max_abs_err < 1e-4


def test_path_measures_the_size_cost_against_a_large_account():
    reps = [rep("2026-11-02", {"SPY": 0.50, "BIL": 0.49}, reason="bootstrap"),
            rep("2026-11-03", {}),
            rep("2026-11-04", {"SPY": 0.47, "BIL": 0.52}),         # a 3 pp move: $15 at $500, skipped
            rep("2026-11-05", {"SPY": 0.44, "BIL": 0.55})]         # 6 pp from the held: traded
    snaps = F.snapshots_from_reports(reps)
    assert [s.trades for s in snaps] == [True, False, True, True]
    f500 = F.run_fidelity("x", snaps, 500.0, ALL_FRAC, min_notional=25.0)      # what-if: the old fixed $25
    f10k = F.run_fidelity("x", snaps, 10_000.0, ALL_FRAC)
    assert f500.path_skipped_trades >= 2 and f10k.path_skipped_trades == 0
    assert F.run_fidelity("x", snaps, 500.0, ALL_FRAC).path_skipped_trades == 0   # live: $2.50 minimum
    assert f500.path_max == pytest.approx(0.03, abs=2e-3) and f10k.path_max < 1e-3
    assert f10k.verdict == "PASS"
    assert (F.PATH_MAX_MAX, F.PATH_MEAN_MAX, F.ENTRY_MAX_ERR, F.ENTRY_MAX_CASH) == (0.03, 0.015, 0.01, 0.02)


def test_verdict_rows_and_unknowns():
    rows = [{"strategy": "core_portfolio", "variant": "fractional", "capital": 1000.0, "verdict": "FAIL"}]
    assert F.verdict_at(rows, "core_portfolio", 1000.0, "fractional") is False
    assert F.verdict_at(rows, "core_portfolio", 500.0, "fractional") is None
    assert F.load_rows("/nonexistent") == []


def test_committed_results_cover_500_750_1000_for_core():
    rows = F.load_rows(REPO)
    for cap in (500.0, 750.0, 1000.0):
        for v in ("fractional", "whole"):
            assert F.verdict_at(rows, "core_portfolio", cap, v) is not None, (cap, v)
    sr = json.loads((REPO / "reports/live_readiness/scaling_results.json").read_text())["small_account"]
    g5 = {(r["variant"], float(r["capital"])) for r in sr if r["strategy"] == "core_portfolio"}
    assert {("fractional", 500.0), ("fractional", 750.0), ("fractional", 1000.0)} <= g5


@pytest.mark.parametrize("g5, fid, want", [(True, True, True), (True, False, False), (False, True, False),
                                           (None, False, False), (True, None, None), (None, None, None)])
def test_start_check_combines_g5_and_fidelity(g5, fid, want):
    assert GP.start_check(g5, fid) is want


def test_t4g_when_the_fidelity_check_fails():
    ev = {"b1": GP.Evidence("b1", GP.FAIL), "core": GP.Evidence("core", GP.PASS, 0.02, -0.05, -0.08)}
    p = GP.decide(ev, GP.EARLIEST_VERDICT, {"core": GP.start_check(True, False)})
    assert (p.row, p.book) == ("T4g", "spy") and "fidelity" in p.reason


def test_live_minimum_trade_scales_with_the_account():
    """2026-12-28: a fixed $25 minimum left core_portfolio 1-4 pp off target at $500-$1,000; live scales it to 0.5% of
    the capital, never under Alpaca's $1 fractional minimum, never over the $25 default."""
    from alpha_bot.execution.rebalance import scaled_min_notional
    assert [scaled_min_notional(c) for c in (100, 500, 1_000, 5_000, 1_000_000)] == [1.0, 2.5, 5.0, 25.0, 25.0]
    assert scaled_min_notional(None) == 25.0 and scaled_min_notional(float("nan")) == 25.0
    assert scaled_min_notional(0) == 25.0 and scaled_min_notional(500, base=2.0) == 2.0


def test_the_live_engine_uses_the_scaled_minimum(tmp_path):
    from types import SimpleNamespace

    from alpha_bot.execution.live_mode import LiveModeEngine
    from alpha_bot.execution.rebalance import RebalanceConfig

    eng = LiveModeEngine.__new__(LiveModeEngine)            # only the two attributes the hook reads
    eng.auth = SimpleNamespace(file=SimpleNamespace(active_cap=500.0))
    eng.cfg = SimpleNamespace(rebalance=RebalanceConfig(), order_policy=SimpleNamespace(mode="market"))
    rc = LiveModeEngine._rebalance_config(eng, SimpleNamespace(default_band=0.0))
    assert rc.min_notional == 2.5
