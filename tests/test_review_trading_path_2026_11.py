"""Independent trading-path review 2026-11-30 (ISSUES.md Done): one regression test per demonstrated finding.

R1  live `_final_order_checks` (never borrow) ignored buy orders already OPEN at the broker: new legs were compared
    with the full cash although the open ones reserve part of it (the buying-power clip, `_cash_for_buys`, already
    nets them out; the hard cap must be at least as strict).
R2  `alpaca_live.config_problems` read a MISSING account ``status`` / ``multiplier`` as ACTIVE / 1 (fail open).
R3  `_performance`: ``last_equity == 0`` (an account funded after the last close) reported paper_return -100 %
    while the start equity used the broker's equity (``last_equity or equity``): one basis for both now.
"""
from __future__ import annotations

from datetime import datetime

import pandas as pd
from test_live_path import _engine, _intent, _table_lock_not_under_test  # noqa: F401 (autouse fixture)

from alpha_bot.core.types import Side
from alpha_bot.execution.alpaca_live import config_problems
from alpha_bot.execution.base import Account, OrderInfo
from alpha_bot.execution.live import NY


def _open_buy(cid: str, sym: str, qty: float, lp: float, filled: float = 0.0, status: str = "new") -> OrderInfo:
    return OrderInfo(id=cid, client_order_id=cid, symbol=sym, side="buy", qty=qty, filled_qty=filled,
                     filled_avg_price=None, status=status, time_in_force="opg",
                     submitted_at=datetime(2026, 10, 27, 8, 0, tzinfo=NY), order_type="limit", limit_price=lp)


# ---------------------------------------------------------------------- R1
def test_final_order_checks_count_buys_already_open_at_the_broker(tmp_path):
    eng, fb = _engine(tmp_path, cash=1000.0, positions={})
    acct = fb.get_account()
    prices = {"SPY": 500.0, "BIL": 90.0}
    # a racing / earlier runner already has a $910 BIL buy open; the new $505 SPY leg alone fits the $1,000 cash,
    # both together don't
    existing = {"L-1-BIL-bw": _open_buy("L-1-BIL-bw", "BIL", 10, 91.0)}
    intents = [_intent("L-1-BIL-bw", "BIL", Side.BUY, 10, 91.0), _intent("L-1-SPY-bw", "SPY", Side.BUY, 1, 505.0)]
    out = eng._final_order_checks(intents, existing, {}, prices, acct)
    assert any(c.name == "live_never_borrow" and c.action == "abort" for c in out)
    # a FILLED earlier buy already left the cash: it reserves nothing more
    done = {"L-1-BIL-bw": _open_buy("L-1-BIL-bw", "BIL", 10, 91.0, filled=10, status="filled")}
    out = eng._final_order_checks(intents, done, {}, prices, acct)
    assert not any(c.name == "live_never_borrow" for c in out)
    # a partly filled open buy reserves only what it can still spend
    part = {"L-1-BIL-bw": _open_buy("L-1-BIL-bw", "BIL", 10, 91.0, filled=6, status="partially_filled")}
    out = eng._final_order_checks(intents, part, {}, prices, acct)      # 4 × 91 + 505 = 869 ≤ 1000
    assert not any(c.name == "live_never_borrow" for c in out)


# ---------------------------------------------------------------------- R2
def test_account_check_fails_closed_on_a_missing_status_or_multiplier():
    ok_cfg = {"max_margin_multiplier": "1"}
    assert config_problems(ok_cfg, {"multiplier": "1", "status": "ACTIVE"})[0] == []
    assert config_problems(ok_cfg, {"multiplier": "1"})[0]          # no status: can't tell it is ACTIVE
    assert config_problems(ok_cfg, {"status": "ACTIVE"})[0]         # no multiplier: can't tell it is 1
    assert config_problems(ok_cfg, {})[0]


# ---------------------------------------------------------------------- R3
def test_paper_return_on_an_account_funded_after_the_last_close(tmp_path):
    eng, _fb = _engine(tmp_path, cash=1000.0, positions={})
    eng.report = {}
    state: dict = {"decisions": []}
    acct = Account(equity=1000.0, cash=1000.0, buying_power=1000.0, last_equity=0.0)
    eng._performance(state, acct, {}, {"SPY": 500.0}, pd.Timestamp("2026-10-26"), None)
    assert state["start"]["equity"] == 1000.0
    assert eng.report["performance"]["paper_return"] == 0.0
    assert "equity_log" not in state            # no 0 in the series the forward exam and the shadow read


def test_r4_breaker_skips_only_the_first_funded_session():
    from alpha_bot.execution import circuit_breaker as cb

    assert cb.first_funded_session({}, 0.0) and cb.first_funded_session({}, None)
    assert not cb.first_funded_session({"2026-12-01": 1000.0}, 0.0)      # history exists: a 0 is real, must trip
    assert not cb.first_funded_session({}, 1000.0)                          # prior equity known: evaluate normally
    from datetime import date as _d

    prev = cb.prev_equity({"2026-12-01": 1000.0}, _d(2026, 12, 2))
    v = cb.evaluate({}, {}, 1000.0, 0.0, prev, 0.25)
    assert v.trip                                                            # with history, a 0 equity trips


def test_day_style_never_emits_a_sub_dollar_fractional_leg():
    from alpha_bot.execution.rebalance import RebalanceConfig, plan_rebalance

    cfg = RebalanceConfig(order_style="day", min_notional=0.0)
    plan = plan_rebalance({"AAA": 0.005}, {}, {"AAA": 100.0},
                          100.0, 100.0, cfg=cfg, fractionable={"AAA": True})  # $0.50 buy
    assert not [o for o in plan.orders if o.symbol == "AAA"]
    assert any("below $1" in n for n in plan.notes)
