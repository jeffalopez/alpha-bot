"""Property tests for the live code path (execution/live_locks.py, circuit_breaker.py, live_mode.py hard caps).

- Locks: removing ANY non-empty subset of the required environment locks refuses; only the full set authorizes.
- Approval line: a well-formed line parses back to exactly its fields; dropping or changing any required token
  makes it no approval at all.
- Circuit breaker: with no previous record it trips iff the broker's after-close equity is more than 2% below
  positions × closes + cash; consistent books within the one-day limit never trip.
- Hard caps on the final order list: no abort ⇔ sells ≤ held, buy reserve ≤ cash and post-trade holdings ≤ cap × 1.10.
"""
from __future__ import annotations

import atexit
import json
import shutil
import tempfile
from datetime import date, timedelta
from pathlib import Path

import yaml
from hypothesis import assume, given
from hypothesis import strategies as st

from alpha_bot.core.types import Side
from alpha_bot.execution import circuit_breaker as cb
from alpha_bot.execution.fake import FakeData, FakeLiveBroker
from alpha_bot.execution.live_locks import approval_lines, check_locks
from alpha_bot.execution.live_mode import EXPOSURE_TOL, LiveModeEngine, live_config
from alpha_bot.execution.orders_policy import OrderSpec
from alpha_bot.execution.rebalance import PlannedOrder

ENV = {"LIVE_ENABLED": "yes", "TRADING_MODE": "live", "LIVE_TRADING_APPROVED": "yes", "LIVE_CAPITAL_CAP": "1000",
       "ALPACA_LIVE_API_KEY": "k", "ALPACA_LIVE_SECRET_KEY": "s", "GITHUB_ACTIONS": "true",
       "GITHUB_WORKFLOW": "live-trade", "GITHUB_REF": "refs/heads/main"}
TODAY = date(2026, 10, 27)
LINE = ("- 2026-10-20: **LIVE TRADING APPROVED (Jeff)**: amount $1,000; account roth_ira; strategy buy_and_hold; "
        "cash-only: yes; co-owner consent: not applicable; go.")


def _repo() -> Path:
    root = Path(tempfile.mkdtemp(prefix="alpha_live_prop_"))
    (root / "config").mkdir()
    (root / "config" / "live.json").write_text(json.dumps({
        "live_enabled": True, "approved_by": "Jeff", "approval_date": "2026-10-20", "capital_cap": 1000,
        "active_cap": 1000, "account_type": "roth_ira", "account_number": "LIVE1", "strategy": "buy_and_hold",
        "paper_slot": "slot1", "book": "unlevered"}))
    (root / "ISSUES.md").write_text(f"## 📌 Decisions made\n\n{LINE}\n")
    (root / "config" / "paper_slots.yml").write_text(yaml.safe_dump({"version": 1, "slots": {"slot1": {
        "role": "champion", "strategy": "buy_and_hold", "params": {"symbols": ["SPY"]}, "key_env": "K",
        "secret_env": "S", "order_policy": "collar", "collar_pct": 0.02}}}))
    return root


REPO = _repo()
atexit.register(shutil.rmtree, REPO, True)
AUTH = check_locks(ENV, REPO, TODAY, 1000.0).authorization
assert AUTH is not None


@given(st.sets(st.sampled_from(sorted(ENV)), min_size=1))
def test_any_missing_env_lock_refuses(drop):
    env = {k: v for k, v in ENV.items() if k not in drop}
    rep = check_locks(env, REPO, TODAY, 1000.0)
    assert not rep.ok and rep.authorization is None


@given(st.dictionaries(st.sampled_from(sorted(ENV)), st.text(max_size=6), min_size=1))
def test_any_changed_env_value_refuses_unless_equivalent(changes):
    env = {**ENV, **changes}
    same = all(v.strip().lower() == ENV[k].lower() if k in ("LIVE_ENABLED", "TRADING_MODE", "LIVE_TRADING_APPROVED")
               else (v == ENV[k] if k.startswith("GITHUB_") else v.strip() != "") for k, v in changes.items())
    if "LIVE_CAPITAL_CAP" in changes:
        try:
            same = same and abs(float(changes["LIVE_CAPITAL_CAP"]) - 1000) < 0.005
        except ValueError:
            same = False
    assert check_locks(env, REPO, TODAY, 1000.0).ok is same


@given(st.dates(date(2026, 1, 1), date(2030, 12, 31)), st.integers(1, 10_000_000),
       st.sampled_from(["roth_ira", "traditional_ira", "taxable"]),
       st.from_regex(r"[a-z][a-z0-9_]{0,20}", fullmatch=True),
       st.sampled_from(["yes", "not applicable"]))
def test_approval_line_round_trip(d, amount, account, strategy, consent):
    line = (f"- {d}: **LIVE TRADING APPROVED (Jeff)**: amount ${amount:,}; account {account}; strategy {strategy}; "
            f"cash-only: yes; co-owner consent: {consent}; go.")
    got = approval_lines(f"## 📌 Decisions made\n{line}\n")
    assert got == [{"date": d, "amount": float(amount), "account": account, "strategy": strategy,
                    "consent": consent}]


@given(st.sampled_from(["(Jeff)", "go.", "cash-only: yes", "amount $", "account ", "strategy ", "co-owner consent: ",
                        "**LIVE TRADING APPROVED", "2026-10-20"]), st.sampled_from(["", "X", "(Claude)"]))
def test_any_damaged_approval_token_is_no_approval(token, repl):
    assume(token != repl)
    assert approval_lines(f"## 📌 Decisions made\n{LINE.replace(token, repl, 1)}\n") == []


money = st.floats(0.01, 1e5, allow_nan=False)


@given(st.dictionaries(st.sampled_from(["A", "B", "C", "D"]), st.floats(0.001, 1000), max_size=4),
       st.floats(1.0, 1000.0), money, st.floats(-0.5, 0.5))
def test_breaker_trips_iff_broker_is_more_than_2pct_below_our_books(qty, px, cash, g):
    closes = {s: px for s in qty}
    implied = cash + sum(q * px for q in qty.values())
    assume(abs(g - cb.GAP_TOL) > 1e-6)
    v = cb.evaluate(qty, closes, cash, implied * (1 - g), None, 0.25)
    assert v.trip is (g > cb.GAP_TOL)


@given(st.dictionaries(st.sampled_from(["A", "B", "C"]), st.floats(0.001, 1000), max_size=3),
       st.floats(1.0, 1000.0), money, st.floats(-0.24, 0.5), st.sampled_from([0.25, 0.55]))
def test_consistent_books_within_the_limit_never_trip(qty, px, cash, move, limit):
    implied = cash + sum(q * px for q in qty.values())
    prev = implied / (1 - move) if move < 1 else None
    v = cb.evaluate(qty, {s: px for s in qty}, cash, implied, prev, limit)
    assert v.trip is (v.one_day_loss is not None and v.one_day_loss > limit)
    assert not v.trip or move > limit - 1e-9


def _engine(cash: float, positions: dict[str, float]):
    cfg = live_config(AUTH, REPO, execute=True, state_dir=REPO / "s", report_dir=REPO / "r")
    fb = FakeLiveBroker(cash=cash, positions=positions, account_number="LIVE1")
    return LiveModeEngine(cfg, fb, FakeData({}), log=None, live_auth=AUTH), fb


leg = st.tuples(st.sampled_from(["SPY", "BIL"]), st.sampled_from([Side.BUY, Side.SELL]), st.floats(0.01, 5.0),
                st.floats(50.0, 600.0))


@given(st.lists(leg, max_size=5), st.floats(0.0, 3.0), st.floats(0.0, 3.0), st.floats(0.0, 2000.0))
def test_final_order_checks_abort_exactly_on_a_cap_breach(legs, spy, bil, cash):
    positions = {"SPY": spy, "BIL": bil}
    prices = {"SPY": 500.0, "BIL": 90.0}
    eng, fb = _engine(cash, positions)
    intents = [(f"L-1-{s}-{side.value[0]}{i}", PlannedOrder(s, side, q, "opg", lp),
                OrderSpec(s, side, q, "opg", "limit", lp, lp, "w")) for i, (s, side, q, lp) in enumerate(legs)]
    out = eng._final_order_checks(intents, {}, positions, prices, fb.get_account())
    aborted = any(c.action == "abort" for c in out)
    buys = {s: sum(q for x, sd, q, _ in legs if x == s and sd is Side.BUY) for s in prices}
    sells = {s: sum(q for x, sd, q, _ in legs if x == s and sd is Side.SELL) for s in prices}
    reserve = sum(q * lp for _, sd, q, lp in legs if sd is Side.BUY)
    post = sum(max(positions[s] + buys[s] - sells[s], 0.0) * max([prices[s], *[lp for x, _, _, lp in legs if x == s]])
               for s in prices)
    ok = (all(sells[s] <= positions[s] + 1e-9 for s in prices) and reserve <= cash + 0.01
          and post <= 1000 * EXPOSURE_TOL)
    assert aborted is not ok


@given(st.integers(0, 40))
def test_breaker_history_keeps_the_latest_and_prev_is_strictly_before(n):
    d0 = date(2026, 1, 1)
    hist: dict[str, float] = {}
    with tempfile.TemporaryDirectory(prefix="alpha_cb_") as tmp:
        for i in range(n):
            cb.write_history(tmp, hist, d0 + timedelta(days=i), 100.0 + i)
            hist = cb.read_history(tmp)
    assert len(hist) == min(n, cb.HISTORY_KEEP)
    last = d0 + timedelta(days=n - 1)
    assert cb.prev_equity(hist, last) == (None if n <= 1 else 100.0 + n - 2)
