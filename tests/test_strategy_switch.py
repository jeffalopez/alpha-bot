"""Strategy switch on a paper slot (2026-11-29; slot2 stmom_top500_long → SB-3 superbot_growth).

A new strategy's first run on an account that holds the OLD strategy's book must sell that book and buy the new
one: turnover ≈ old gross + new gross. The bootstrap limit (new gross + 5%) assumes a start from cash and aborts it.
`strategy_switch` (execution/live.py `previous_strategy_holdings`) raises the first run's limit to
held gross + new gross + 5% (never above the 205% hard cap) ONLY on explicit evidence: another strategy's state in
the slot's own state dir whose expected positions match the broker's exactly. Everything else is unchanged:
positions no previous state accounts for are a plain bootstrap (its own limit), a running strategy's spike still
aborts, reconciliation still halts on unknown positions."""
from __future__ import annotations

import json
from datetime import date

import pandas as pd
import pytest
from test_execution import Sim, world  # noqa: F401 - pytest fixture re-used

from alpha_bot.execution.base import AssetInfo
from alpha_bot.execution.safeguards import SafeguardConfig, turnover_limit
from alpha_bot.execution.state import state_path
from alpha_bot.strategies.signal import SignalStrategy, register_signal

W = 0.98


@register_signal
class _TestAllInAAA(SignalStrategy):
    """Test-only: AAA at 98%, every month (the 'old' strategy)."""
    name = "test_all_in_aaa"
    rebalance = "monthly"

    def weights(self, data, fundamentals=None):
        w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        w["AAA"] = W
        return w


@register_signal
class _TestAllInBBB(SignalStrategy):
    """Test-only: BBB at 98%, every month (the 'new' strategy)."""
    name = "test_all_in_bbb"
    rebalance = "monthly"

    def weights(self, data, fundamentals=None):
        w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        w["BBB"] = W
        return w


D0, D1, D2 = date(2026, 10, 20), date(2026, 10, 21), date(2026, 10, 22)


def _old_book(world, tmp_path):  # noqa: F811
    old = Sim(world, tmp_path, strategy="test_all_in_aaa", symbols=["AAA", "BBB"])
    old.broker.assets = {s: AssetInfo(s, True, True, f"{s} ETF") for s in ("SPY", "AAA", "BBB")}   # 100% caps
    rep = old.run(D0)
    assert rep["status"] == "ok" and rep["trade_reason"] == "bootstrap", rep["checks"]
    old.trade_day(D0)
    rep = old.run(D1)                     # reconciles the fills: the old state's baseline = the broker's book
    assert rep["status"] == "ok" and rep["trade_reason"] is None
    old.trade_day(D1)
    new = Sim(world, tmp_path, strategy="test_all_in_bbb", symbols=["AAA", "BBB"])
    new.broker = old.broker               # same account
    return old, new


def test_turnover_limit_switch_adds_the_held_gross_and_keeps_the_hard_cap():
    empty = pd.Series(dtype=float)
    assert turnover_limit(empty, bootstrap_gross=1.0) == pytest.approx(1.05)                 # unchanged
    assert turnover_limit(empty, bootstrap_gross=1.0, held_gross=0.9) == pytest.approx(1.95)
    assert turnover_limit(empty, bootstrap_gross=1.5, held_gross=1.5) == pytest.approx(2.05)  # 205% hard cap
    cfg = SafeguardConfig()
    assert turnover_limit(empty, cfg, bootstrap_gross=1.5, held_gross=1.5) == cfg.turnover_hard_cap
    hist = pd.Series([0.1, 0.2])
    assert turnover_limit(hist, held_gross=0.9) == turnover_limit(hist)     # held alone (no bootstrap) is ignored


def test_switch_sells_the_old_book_and_buys_the_new_within_the_switch_limit(world, tmp_path):  # noqa: F811
    _, new = _old_book(world, tmp_path)
    rep = new.run(D2)
    assert rep["status"] == "ok", rep["checks"]
    assert rep["trade_reason"] == "strategy_switch"
    sw = rep["strategy_switch"]
    assert sw["from_strategy"] == "test_all_in_aaa" and sw["state_file"] == "test_all_in_aaa.json"
    assert sw["positions"] == 1 and 0.9 < sw["gross_held"] < 1.05 and sw["gross_target"] == pytest.approx(W)
    pl = rep["plan"]
    assert pl["turnover_limit"] == pytest.approx(sw["gross_held"] + sw["gross_target"] + 0.05)
    assert pl["turnover"] > W + 0.05 and pl["turnover"] <= pl["turnover_limit"] <= 2.05
    sides = {(o["symbol"], o["side"]) for o in rep["orders"]}
    assert sides == {("AAA", "sell"), ("BBB", "buy")}
    # the next session is an ordinary day of the new strategy (at most a repair of the buy leg), never a switch
    new.trade_day(D2)
    rep = new.run(date(2026, 10, 23))
    assert rep["status"] == "ok" and rep["trade_reason"] in (None, "repair") and "strategy_switch" not in rep


def test_without_the_switch_limit_the_same_trade_aborts_as_before(world, tmp_path):  # noqa: F811
    """The old state's book no longer matches the broker (tampered baseline): no evidence → plain bootstrap,
    whose limit (new gross + 5%) aborts the ~196% trade exactly as the engine did before the change."""
    _, new = _old_book(world, tmp_path)
    p = state_path(tmp_path / "state", "test_all_in_aaa")
    st = json.loads(p.read_text())
    st["baseline"]["positions"] = {k: v + 7 for k, v in st["baseline"]["positions"].items()}
    p.write_text(json.dumps(st))
    rep = new.run(D2)
    assert rep["trade_reason"] == "bootstrap" and "strategy_switch" not in rep
    assert rep["status"] == "aborted" and any(c["name"] == "turnover" and not c["ok"] for c in rep["checks"])
    assert rep["plan"]["turnover_limit"] == pytest.approx(W + 0.05)


def test_unaccounted_positions_or_only_a_dry_run_copy_are_not_a_switch(world, tmp_path):  # noqa: F811
    _, new = _old_book(world, tmp_path)
    sd = tmp_path / "state"
    real = state_path(sd, "test_all_in_aaa")
    real.rename(sd / "test_all_in_aaa.dry-run.json")            # only a dry-run copy: never evidence
    rep = new.run(D2)
    assert rep["trade_reason"] == "bootstrap" and rep["status"] == "aborted"
    (sd / "test_all_in_aaa.dry-run.json").rename(real)
    new.broker.qty["SPY"] = 3.0                                  # a position the old state doesn't account for
    state_path(sd, "test_all_in_bbb").unlink()                   # the aborted run's baseline: start over
    rep = new.run(D2)
    assert rep["trade_reason"] == "bootstrap" and rep["status"] == "aborted"


def test_dry_run_reports_the_switch_and_places_nothing(world, tmp_path):  # noqa: F811
    _, new = _old_book(world, tmp_path)
    n = len(new.broker.submitted)
    rep = new.run(D2, execute=False)
    assert rep["status"] == "ok" and rep["trade_reason"] == "strategy_switch"
    assert len(new.broker.submitted) == n and not state_path(tmp_path / "state", "test_all_in_bbb").exists()


def test_after_the_switch_unknown_positions_still_halt(world, tmp_path):  # noqa: F811
    _, new = _old_book(world, tmp_path)
    assert new.run(D2)["status"] == "ok"
    new.trade_day(D2)
    new.broker.qty["SPY"] = 5.0                                  # appears from nowhere
    rep = new.run(date(2026, 10, 23))
    assert rep["status"] == "halted"
    assert any(c["name"] == "reconcile_position" and c["symbol"] == "SPY" for c in rep["checks"])


def test_a_running_strategy_never_takes_the_switch_path(world, tmp_path):  # noqa: F811
    """The old strategy keeps running on its own state: an ordinary day, even with another strategy's state file
    (and a dry-run copy) in the same dir."""
    old, new = _old_book(world, tmp_path)
    assert new.run(D2, execute=False)["trade_reason"] == "strategy_switch"     # leaves only a .dry-run file
    rep = old.run(D2)
    assert rep["status"] == "ok" and rep["trade_reason"] is None and "strategy_switch" not in rep
