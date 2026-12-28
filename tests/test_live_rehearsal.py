"""The live rehearsal (execution/live_rehearsal.py): locks + live engine (dry run) + live monitor + shadow, end to end
on fakes: a PAPER FakeBroker wrapped as a fresh cash-only live-shaped account. Nothing is ever sent."""
from __future__ import annotations

import json
from datetime import date, datetime, time
from pathlib import Path

import pytest
import yaml
from test_live_path import ACCT, DAYS, NY, STRAT, _table_lock_not_under_test  # noqa: F401 (autouse fixture)
from vehicle_scenario import assets, world

from alpha_bot.core.types import OrderRequest, Side
from alpha_bot.execution import live_rehearsal as LR
from alpha_bot.execution.base import BrokerError
from alpha_bot.execution.fake import FakeBroker, FakeData, FakeLiveBroker

REPO = Path(__file__).resolve().parents[1]


def slots_file(tmp: Path, strategy=STRAT, symbols=("SPY", "BIL")) -> Path:
    slot = {"role": "champion", "account": ACCT, "strategy": strategy, "params": {}, "symbols": list(symbols),
            "key_env": "ALPACA_API_KEY", "secret_env": "ALPACA_SECRET_KEY", "lookback": 320,
            "order_policy": "collar", "collar_pct": 0.02}
    p = tmp / "paper_slots.yml"
    p.write_text(yaml.safe_dump({"version": 1, "slots": {"slot1": slot}}))
    return p


def test_rehearsal_runs_the_whole_live_pipeline_on_a_paper_fake_and_sends_nothing(tmp_path):
    bars, d = world(), DAYS[0]
    inner = FakeBroker(cash=1_000_000.0, assets=assets(), account_number=ACCT)   # a big paper account
    inner.now = datetime.combine(d, time(9, 0), NY)

    def second(symbols, day):
        return {s: bars[s]["close"] for s in symbols if s in bars}

    out = tmp_path / "scratch"
    s = LR.rehearse(paper_slot="slot1", cap=1000.0, out=out, today=d, slots_file=slots_file(tmp_path),
                    inner_broker_factory=lambda: inner, data_factory=lambda b: FakeData(bars),
                    second_source=second, log=None)
    assert s["ok"], s
    assert s["locks_ok"] and s["engine_status"] == "ok" and s["mode"] == "dry-run"
    assert s["orders"] and all(o["client_order_id"].startswith("L-") for o in s["orders"])
    # sized on the fresh $1,000 account, not on the paper account's $1M
    assert sum(o["qty"] * o["limit_price"] for o in s["orders"] if o["side"] == "buy") <= 1000.0
    assert s["live_caps"]["ok"] and s["circuit_breaker"] == "ok"
    assert inner.submitted == []                                           # nothing reached the paper broker
    assert s["monitor_status"] == "ran"
    assert (out / "live-reports" / "reports" / "live").is_dir()
    assert (out / "live-reports" / "health" / "live.json").exists()     # the live monitor wrote its health
    assert json.loads((out / "rehearsal.json").read_text())["ok"]
    assert not (REPO / "config" / "live.json").exists()                  # the real repository is never armed


def test_rehearsal_broker_is_read_only_and_wraps_paper_only(tmp_path):
    inner = FakeBroker(cash=10.0, assets=assets(), account_number=ACCT)
    rb = LR.RehearsalBroker(inner, 750.0, ACCT)
    acct = rb.get_account()
    assert (acct.cash, acct.equity, acct.last_equity) == (750.0, 750.0, 750.0) and rb.get_positions() == {}
    with pytest.raises(BrokerError):
        rb.submit_order(OrderRequest("SPY", 1.0, Side.BUY, client_order_id="L-x"))
    with pytest.raises(BrokerError):
        rb.cancel_order("x")
    with pytest.raises(LR.RehearsalRefused):
        LR.RehearsalBroker(FakeLiveBroker(cash=1.0, assets=assets()), 1.0, ACCT)


def test_scratch_repo_never_inside_the_repository_and_the_lock_env_holds_no_real_key(tmp_path):
    with pytest.raises(LR.RehearsalRefused):
        LR.scratch_repo(REPO / "tmp_rehearsal", "slot1", 1000.0, date(2027, 1, 5), slots_file(tmp_path))
    assert not (REPO / "tmp_rehearsal").exists()
    env = LR.lock_env(1000.0)
    assert env["ALPACA_LIVE_API_KEY"] == env["ALPACA_LIVE_SECRET_KEY"] == LR.PLACEHOLDER
    # a table book gets the named play-money exception in the scratch copy, so lock L5 passes there
    repo, doc = LR.scratch_repo(tmp_path / "s", "slot1", 1000.0, date(2027, 1, 5),
                                slots_file(tmp_path, strategy="core_portfolio"))
    assert doc["play_money"] == {"book": "core", "max_amount": 1000.0, "approval_date": "2027-01-05"}
    assert ("PLAY MONEY ACCOUNT APPROVED (Jeff)**: book core; max amount $1,000; account holder consent: yes; go."
            in (repo / "ISSUES.md").read_text())
