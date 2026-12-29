# ruff: noqa: F811 - the `world` fixture is imported from the suite it extends
"""Order-path branches the 2026-11 coverage audit found untested (reports/quality/coverage_2026-11.md).

Engine (execution/live.py, driven through FakeBroker): stale open orders, submission errors by class
(4xx / 5xx / 429 / duplicate id), broker-side rejection after submit, the pre-submit clock re-check, the
frozen-weight abort, the capital cap, the kill-switch file. Alpaca adapter (execution/alpaca_broker.py,
fake client, no network): account/positions parsing, 404 lookups, calendar/assets parsing, request
validation, the transient-retry submit path. All offline; nothing reaches a real broker.
"""
from __future__ import annotations

import json
from datetime import date, datetime, time
from types import SimpleNamespace

import pandas as pd
import pytest
from test_corporate_actions import D4, EX, _qty, _split
from test_corporate_actions import _sim as _ca_sim
from test_execution import NY, Sim, world  # noqa: F401 - pytest fixture re-used

from alpha_bot.config import load_settings
from alpha_bot.core.types import OrderRequest, Side
from alpha_bot.execution import corpactions as ca
from alpha_bot.execution import postopen as po
from alpha_bot.execution.alpaca_broker import AlpacaBroker, parse_order
from alpha_bot.execution.base import AssetInfo, BrokerError, ClockInfo, DuplicateClientOrderId
from alpha_bot.execution.fake import FakeBroker, FakeData
from alpha_bot.execution.live import (
    LiveConfig,
    LiveEngine,
    SignalAdapter,
    _cash_for_buys,
    kill_switch,
    previous_strategy_holdings,
)
from alpha_bot.execution.orders_policy import OrderPolicy
from alpha_bot.execution.rebalance import (
    PlannedOrder,
    RebalanceConfig,
    RebalancePlan,
    plan_rebalance,
    raise_cash_plan,
)
from alpha_bot.execution.safeguards import SafeguardConfig, check_data, check_orders, validate_weights
from alpha_bot.monitor import drift
from alpha_bot.monitor.records import PaperRecords
from alpha_bot.monitor.tiers import HALT_SAFE
from alpha_bot.strategies.signal import SignalStrategy, register_signal

D1, D2 = date(2026, 11, 2), date(2026, 11, 3)


def _cids_for(sim, d: date) -> list[str]:
    return [o.client_order_id for o in sim.broker.submitted if f"-{d:%Y%m%d}-" in o.client_order_id]


# ====================================================================== engine
def test_stale_open_orders_halt_cancel_then_resume(world, tmp_path):
    sim = Sim(world, tmp_path)
    assert sim.run(D1)["status"] == "ok"
    n = len(sim.broker.submitted)
    # D1's orders never filled or expired (broker glitch): still open the next morning
    rep = sim.run(D2)
    assert rep["status"] == "halted"
    assert any(c["name"] == "stale_open_orders" for c in rep["checks"])
    assert all(o["status"] == "canceled" for o in sim.broker.orders.values()), "cancel was not requested"
    assert len(sim.broker.submitted) == n, "no new orders on a halted run"
    assert sim.state()["last_completed"] != str(D2)
    rep2 = sim.run(D2, at=time(9, 10))           # cancels are terminal now: reconcile passes and it repairs
    assert rep2["status"] == "ok", rep2["checks"]
    assert rep2["trade_reason"] in ("repair", "rebalance_day") and _cids_for(sim, D2)


def test_stale_open_orders_dry_run_never_cancels(world, tmp_path):
    sim = Sim(world, tmp_path)
    sim.run(D1)
    rep = sim.run(D2, execute=False)
    assert rep["status"] == "halted"
    assert all(o["status"] == "accepted" for o in sim.broker.orders.values()), "a dry run canceled orders"


def test_client_error_is_not_retried_and_stops_the_remaining_orders(world, tmp_path):
    sim = Sim(world, tmp_path)
    sim.broker.fail["submit_order"] = [BrokerError("422 insufficient buying power", 422)]
    rep = sim.run(D1)
    assert rep["status"] == "error" and "rejected" in rep["error"]
    assert sim.broker.submitted == [] and sim.broker.fail["submit_order"] == []
    assert rep["orders"][0]["status"].startswith("error: rejected")
    assert all(o["status"] == "not submitted (earlier error)" for o in rep["orders"][1:])
    st = sim.state()
    assert st["last_completed"] is None and st["pending"]["fill_date"] == str(D1)
    assert any("remaining orders skipped" in a["message"] for a in st["alerts"])
    rep2 = sim.run(D1, at=time(9, 10))          # the next cron run the same morning places them once
    assert rep2["status"] == "ok"
    cids = _cids_for(sim, D1)
    assert len(cids) == len(set(cids)) == len(rep["orders"])


@pytest.mark.parametrize("code", [503, 429, None])
def test_transient_errors_are_retried_with_the_same_client_id(world, tmp_path, code):
    sim = Sim(world, tmp_path)
    sim.broker.fail["submit_order"] = [BrokerError(f"transient {code}", code)]
    rep = sim.run(D1)
    assert rep["status"] == "ok", rep.get("error")
    cids = _cids_for(sim, D1)
    assert len(cids) == len(set(cids)) == len(rep["orders"])


def test_transient_errors_exhaust_retries_then_error(world, tmp_path):
    sim = Sim(world, tmp_path, submit_retries=1)
    sim.broker.fail["submit_order"] = [BrokerError("503", 503), BrokerError("503", 503)]
    rep = sim.run(D1)
    assert rep["status"] == "error" and sim.broker.submitted == []


def test_duplicate_client_id_counts_as_already_submitted(world, tmp_path):
    sim = Sim(world, tmp_path)
    sim.broker.fail["submit_order"] = [DuplicateClientOrderId("dup", 422)]
    rep = sim.run(D1)
    assert rep["orders"][0]["status"] == "already submitted (duplicate id)"
    # the broker doesn't actually hold it in this drill: the post-submit verification must flag it
    assert rep["orders"][0]["broker_status"] == "missing"
    assert any("missing at the broker" in a for a in rep["alerts"])


def test_broker_side_rejection_after_submit_is_alerted(world, tmp_path):
    sim = Sim(world, tmp_path)
    real = sim.broker.submit_order

    def accept_then_reject(order):
        oid = real(order)
        sim.broker.orders[oid]["status"] = "rejected"
        return oid

    sim.broker.submit_order = accept_then_reject
    rep = sim.run(D1)
    assert all(o["broker_status"] == "rejected" for o in rep["orders"])
    assert sum("is rejected at the broker" in a for a in rep["alerts"]) == len(rep["orders"])
    rep2 = sim.run(D2)                            # rejected = terminal: reconciles, then repairs
    assert rep2["status"] == "ok" and _cids_for(sim, D2), "the rejected trade is retried next session"


def _clock_sequence(sim, times):
    seq = list(times)
    real = sim.broker.get_clock

    def clock():
        if seq:
            t = seq.pop(0)
            if isinstance(t, Exception):
                raise t
            return ClockInfo(datetime.combine(D1, t, NY), False)
        return real()

    sim.broker.get_clock = clock


def test_order_window_rechecked_right_before_submission(world, tmp_path):
    sim = Sim(world, tmp_path)
    _clock_sequence(sim, [time(9, 20), time(9, 26)])   # inputs took 6 minutes: past the 09:25 cutoff
    rep = sim.run(D1, at=time(9, 20))
    assert rep["status"] == "aborted"
    assert any(c["name"] == "submission_window" and not c["ok"] for c in rep["checks"])
    assert sim.broker.submitted == [] and sim.state()["last_completed"] is None


def test_clock_unreadable_at_recheck_still_submits(world, tmp_path):
    sim = Sim(world, tmp_path)
    _clock_sequence(sim, [time(9, 0), BrokerError("clock 503", 503)])
    rep = sim.run(D1)
    assert rep["status"] == "ok" and sim.broker.submitted


def test_frozen_weight_above_limit_aborts(world, tmp_path):
    sim = Sim(world, tmp_path)                        # buy_and_hold SPY: 100% of target weight on SPY
    sim.broker.assets = {"SPY": AssetInfo("SPY", False, True, "SPDR S&P 500 ETF")}
    rep = sim.run(D1)
    assert rep["status"] == "aborted" and sim.broker.submitted == []
    assert any(c["name"] == "frozen_weight" and not c["ok"] for c in rep["checks"])


@pytest.mark.parametrize("cap", [10_000.0, 250.0])
def test_capital_cap_bounds_every_buy(world, tmp_path, cap):
    sim = Sim(world, tmp_path, capital_cap=cap)
    rep = sim.run(D1)
    assert rep["status"] == "ok", rep["checks"]
    spent = sum(o.qty * sim.close_of(date(2026, 10, 30))[o.symbol] for o in sim.broker.submitted
                if o.side is Side.BUY)
    assert spent <= cap + 1e-6
    assert rep["plan"]["equity_used"] == pytest.approx(cap)


def test_kill_switch_file_and_env_precedence(tmp_path, monkeypatch):
    monkeypatch.delenv("ALPHA_BOT_KILL_SWITCH", raising=False)
    assert kill_switch(tmp_path) is None
    f = tmp_path / "KILL_SWITCH"
    f.write_text("")
    assert kill_switch(tmp_path) == "halt", "an empty kill-switch file must stop trading"
    f.write_text(" FLATTEN\n")
    assert kill_switch(tmp_path) == "flatten"
    f.write_text("maybe")
    assert kill_switch(tmp_path) == "halt", "an unrecognized value fails closed"
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "halt")
    assert kill_switch(tmp_path) == "halt"            # env wins over the file


@pytest.mark.parametrize("env", ["true", "1", "stop", "yes"])
def test_unrecognized_kill_switch_value_fails_closed(tmp_path, monkeypatch, env):
    (tmp_path / "KILL_SWITCH").write_text("halt")
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", env)
    assert kill_switch(tmp_path) == "halt"
    (tmp_path / "KILL_SWITCH").unlink()
    assert kill_switch(tmp_path) == "halt"                 # unrecognized env value alone also halts


# ====================================================================== Alpaca adapter (fake client)
class _E(Exception):
    def __init__(self, code, msg="err"):
        super().__init__(msg)
        self.status_code = code


class _Client:
    def __init__(self, **over):
        self.over = over
        self.submitted = []
        self.canceled = []
        self.asset_calls = 0

    def get_account(self):
        return self.over.get("account", {"equity": "1000.5", "cash": "200", "buying_power": "400",
                                         "non_marginable_buying_power": "200", "last_equity": "990",
                                         "account_number": "PA1"})

    def get_all_positions(self):
        return [{"symbol": "SPY", "qty": "1.5", "market_value": "750"}]

    def get_order_by_client_id(self, cid):
        e = self.over.get("lookup_error")
        if e:
            raise e
        o = self.over.get("existing")
        if o is None:
            raise _E(404, "order not found")
        return o

    def submit_order(self, req):
        q = self.over.setdefault("submit_errors", [])
        if q:
            raise q.pop(0)
        self.submitted.append(req)
        return {"id": f"id{len(self.submitted)}"}

    def cancel_order_by_id(self, oid):
        self.canceled.append(oid)

    def get_calendar(self, req):
        return [{"date": "2026-11-27", "open": "09:30", "close": "13:00"}]

    def get_all_assets(self, req):
        self.asset_calls += 1
        return [{"symbol": "SPY", "tradable": True, "fractionable": True, "name": "SPDR S&P 500 ETF Trust"},
                {"symbol": "XYZ", "tradable": False, "fractionable": False, "name": None}]


def _broker(**over):
    return AlpacaBroker(load_settings({}), client=_Client(**over), sleep=lambda s: None)


def test_account_uses_cash_buying_power_and_refuses_blocked_accounts():
    a = _broker().get_account()
    assert (a.equity, a.cash, a.buying_power, a.last_equity, a.account_number) == (1000.5, 200, 200, 990, "PA1")
    with pytest.raises(BrokerError, match="blocked"):
        _broker(account={"equity": "1", "cash": "1", "buying_power": "1", "trading_blocked": True}).get_account()
    p = _broker().get_positions()
    assert p["SPY"].qty == 1.5 and p["SPY"].market_value == 750


def test_lookup_404_is_none_other_errors_raise():
    assert _broker().get_order_by_client_id("x") is None
    with pytest.raises(BrokerError):
        _broker(lookup_error=_E(500)).get_order_by_client_id("x")


def test_calendar_assets_cancel_parsing():
    b = _broker()
    (s,) = b.get_calendar(date(2026, 11, 27), date(2026, 11, 27))
    assert s.close.hour == 13 and s.close.tzinfo is not None              # early close kept
    assets = b.get_assets(["SPY", "XYZ", "NOPE"])
    assert set(assets) == {"SPY", "XYZ"} and not assets["XYZ"].tradable and assets["XYZ"].name == ""
    b.get_assets(["SPY"])
    assert b.client.asset_calls == 1                                       # cached per instance
    b.cancel_order("o1")
    assert b.client.canceled == ["o1"]
    assert len(b.raw_assets()) == 2


def test_build_request_refuses_bad_orders():
    with pytest.raises(ValueError):
        AlpacaBroker.build_request(OrderRequest("SPY", 0, Side.BUY))
    with pytest.raises(ValueError):
        AlpacaBroker.build_request(OrderRequest("SPY", 1.5, Side.BUY, "opg", "c", "limit", 100.0))
    with pytest.raises(ValueError):
        AlpacaBroker.build_request(OrderRequest("SPY", 1.5, Side.BUY, "cls", "c"))
    r = AlpacaBroker.build_request(OrderRequest("PENNY", 3, Side.SELL, "day", "c", "limit", 0.123456))
    assert float(r.limit_price) == 0.1235 and float(r.qty) == 3


def test_submit_transient_error_looks_up_then_resubmits_once():
    b = _broker(submit_errors=[_E(503)])
    assert b.submit_order(OrderRequest("SPY", 1, Side.BUY, "opg", "cid-1")) == "id1"
    assert len(b.client.submitted) == 1
    existing = {"id": "landed", "client_order_id": "cid-2", "symbol": "SPY", "side": "buy", "qty": "1",
                "filled_qty": "0", "status": "accepted"}
    b = _broker(submit_errors=[_E(504)], existing=existing)
    assert b.submit_order(OrderRequest("SPY", 1, Side.BUY, "opg", "cid-2")) == "landed"
    assert b.client.submitted == [], "the order had landed: it must not be sent twice"


def test_submit_client_error_raises_with_status_and_duplicate_without_order():
    b = _broker(submit_errors=[_E(403, "insufficient qty")])
    with pytest.raises(BrokerError) as ei:
        b.submit_order(OrderRequest("SPY", 1, Side.SELL, "opg", "cid-3"))
    assert ei.value.status_code == 403 and not isinstance(ei.value, DuplicateClientOrderId)
    b = _broker(submit_errors=[_E(422, "client_order_id must be unique")])
    with pytest.raises(DuplicateClientOrderId):
        b.submit_order(OrderRequest("SPY", 1, Side.BUY, "opg", "cid-4"))


def test_parse_order_tolerates_missing_fields():
    o = parse_order({"id": 7, "symbol": "SPY", "side": "BUY", "status": "FILLED", "qty": "", "type": "LIMIT",
                     "submitted_at": "2026-11-02T14:30:00Z"})
    assert o.id == "7" and o.qty == 0.0 and o.side == "buy" and o.status == "filled" and o.order_type == "limit"
    assert o.submitted_at.tzinfo is not None and o.client_order_id == ""


# ====================================================================== live data: corporate actions (data integrity)
class _Resp:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


def test_corporate_actions_explain_only_the_queried_symbols(tmp_path, monkeypatch):
    """`check_data` unfreezes a >40% move only for symbols this lookup returns: it must never return a symbol
    nobody asked about (a merger partner) or fail silently."""
    from alpha_bot.data import live as L

    seen = {}

    def get(url, headers=None, params=None, timeout=None):
        seen.update(url=url, params=params)
        return _Resp({"corporate_actions": {
            "forward_splits": [{"symbol": "AAA"}],
            "cash_mergers": [{"acquirer_symbol": "ZZZ", "acquiree_symbol": "BBB"}],
            "spin_offs": [{"source_symbol": "CCC", "new_symbol": "NEW"}]}})

    monkeypatch.setattr(L.requests, "get", get)
    d = L.AlpacaLiveData(load_settings({}), cache_dir=tmp_path, log=None)
    got = d.corporate_action_symbols(["AAA", "BBB", "CCC", "DDD"], date(2026, 10, 1), date(2026, 10, 30))
    assert got == {"AAA", "BBB", "CCC"}
    assert seen["params"]["symbols"] == "AAA,BBB,CCC,DDD" and "forward_split" in seen["params"]["types"]
    assert d.corporate_action_symbols([], date(2026, 10, 1), date(2026, 10, 30)) == set()


def test_latest_quotes_batches_and_parses(tmp_path, monkeypatch):
    from alpha_bot.data import live as L

    calls = []

    def get(url, headers=None, params=None, timeout=None):
        syms = params["symbols"].split(",")
        calls.append(len(syms))
        return _Resp({"quotes": {s: {"bp": 1.5, "ap": None, "t": "2026-11-02T13:00:00Z"} for s in syms}})

    monkeypatch.setattr(L.requests, "get", get)
    d = L.AlpacaLiveData(load_settings({}), cache_dir=tmp_path, log=None)
    q = d.latest_quotes([f"S{i}" for i in range(450)])
    assert calls == [200, 200, 50] and len(q) == 450
    assert q["S0"] == {"bid": 1.5, "ask": 0.0, "ts": "2026-11-02T13:00:00Z"}


def test_universe_requires_a_broker_and_reads_its_month_cache(tmp_path):
    from alpha_bot.data import live as L

    d = L.AlpacaLiveData(load_settings({}), cache_dir=tmp_path, log=None)
    with pytest.raises(RuntimeError, match="needs a broker"):
        d.universe(10, date(2026, 10, 30), None)
    (tmp_path / "universe_top10_2026-10-30.json").write_text('["AAA", "BBB"]')
    assert d.universe(10, date(2026, 10, 30), None) == ["AAA", "BBB"]


# ====================================================================== review 2026-12-20: four order-path bugs
def _open(sim) -> list:
    return sim.broker.get_orders(status="open")


@pytest.mark.parametrize("ks", ["halt", "flatten"])
def test_kill_switch_set_after_the_morning_submission_cancels_own_resting_orders(world, tmp_path, monkeypatch, ks):
    """Bug A: 06:30 submits the OPG orders and completes the day; the switch is set at 08:00. The next run before
    the open must cancel this fill day's own resting orders (they would fill at the open) and submit nothing; a
    foreign order is never touched; the day stays completed (no re-submission while the switch is on or after)."""
    sim = Sim(world, tmp_path)
    assert sim.run(D1, at=time(6, 30))["status"] == "ok"
    own = [o.client_order_id for o in _open(sim)]
    assert own and sim.state()["last_completed"] == str(D1)
    sim.broker.submit_order(OrderRequest("SPY", 1, Side.BUY, "opg", "someone-else-1"))
    n = len(sim.broker.submitted)
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", ks)
    rep = sim.run(D1, at=time(8, 0))
    assert rep["status"] == "noop" and rep["kill_switch"] == ks and "kill switch" in rep["reason"]
    assert sorted(rep["kill_switch_cancelled"]) == sorted(own)
    assert [o.client_order_id for o in _open(sim)] == ["someone-else-1"], "own orders rest / a foreign one was hit"
    assert len(sim.broker.submitted) == n and sim.state()["last_completed"] == str(D1)
    log = (tmp_path / "reports" / "runs.log").read_text().splitlines()[-1]
    assert "kill switch" in log and f"cancelled {len(own)}" in log
    rep2 = sim.run(D1, at=time(8, 30))                  # still on: nothing left to cancel, nothing re-submitted
    assert rep2["status"] == "noop" and rep2["kill_switch_cancelled"] == [] and len(sim.broker.submitted) == n
    monkeypatch.delenv("ALPHA_BOT_KILL_SWITCH")
    rep3 = sim.run(D1, at=time(9, 0))                   # released the same morning: the day stays completed
    assert rep3["status"] == "noop" and len(sim.broker.submitted) == n
    sim.broker.cancel_order(next(o.id for o in _open(sim)))
    sim.trade_day(D1)
    assert not sim.broker.qty, "a cancelled order filled at the open"


def test_kill_switch_after_the_window_but_before_the_open_still_cancels(world, tmp_path, monkeypatch):
    """09:26 is outside the submission window [06:00, 09:25) but the auction hasn't run: the orders still rest."""
    sim = Sim(world, tmp_path)
    assert sim.run(D1, at=time(6, 30))["status"] == "ok"
    own = [o.client_order_id for o in _open(sim)]
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "halt")
    rep = sim.run(D1, at=time(9, 26))
    assert rep["status"] == "noop" and sorted(rep["kill_switch_cancelled"]) == sorted(own) and not _open(sim)


def _mid_session(sim, d: date) -> tuple[list[str], list[str]]:
    """The audit's H1 day (2026-12-27): the morning's whole-share OPG leg filled at the open, its fractional ``day``
    leg still rests, and the post-open pass (``-bp`` / ``-sp``) and its top-up (``-bq``) have their own ``day`` limits
    resting. Returns (own buy ids, own sell ids) open at the broker; a foreign buy and sell rest beside them."""
    from alpha_bot.execution.safeguards import client_order_id
    assert sim.run(d, at=time(6, 30))["status"] == "ok"
    sim.broker.fill_at_open(sim.open_of(d), tif="opg")          # the auction: OPG legs filled, the day leg rests
    sim.broker.now = datetime.combine(d, time(9, 45), NY)
    px = sim.open_of(d)["SPY"]
    for leg in ("p", "q"):
        sim.broker.submit_order(OrderRequest("SPY", 0.5, Side.BUY, "day", client_order_id(d, sim.strategy, "SPY",
                                                                                           Side.BUY, leg),
                                             "limit", round(px * 1.02, 2)))
    sim.broker.submit_order(OrderRequest("SPY", 1, Side.SELL, "day", client_order_id(d, sim.strategy, "SPY",
                                                                                      Side.SELL, "p"),
                                         "limit", round(px * 1.5, 2)))
    sim.broker.submit_order(OrderRequest("SPY", 1, Side.BUY, "day", "someone-else-1", "limit", round(px * 0.5, 2)))
    sim.broker.submit_order(OrderRequest("SPY", 1, Side.SELL, "day", "someone-else-2", "limit", round(px * 2, 2)))
    own = [o for o in _open(sim) if o.client_order_id.startswith("ab-")]
    buys = sorted(o.client_order_id for o in own if o.side == "buy")
    sells = sorted(o.client_order_id for o in own if o.side == "sell")
    assert any(c.endswith("-bf") for c in buys) and any(c.endswith("-bp") for c in buys)
    assert any(c.endswith("-bq") for c in buys) and any(c.endswith("-sp") for c in sells)
    return buys, sells


@pytest.mark.parametrize("at,phase", [(time(9, 50), "auto"), (time(13, 0), "auto"), (time(10, 0), "postopen"),
                                      (time(13, 0), "postopen"), (time(13, 0), "morning")])
def test_kill_switch_halt_mid_session_cancels_the_days_own_resting_orders(world, tmp_path, monkeypatch, at, phase):
    """Audit H1 (2026-12-27): ``halt`` set after the open cancelled nothing, so the morning's fractional ``day`` leg,
    the post-open pass (``-bp`` / ``-sp``) and its top-up (``-bq``) kept filling all day. While the session is open,
    every path (the post-open pass, a morning-phase run outside the window) cancels THIS fill day's own open orders;
    a foreign order is never touched; nothing is submitted; the state is not changed."""
    sim = Sim(world, tmp_path)
    buys, sells = _mid_session(sim, D1)
    n, before = len(sim.broker.submitted), sim.state()
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "halt")
    rep = sim.run(D1, at=at, phase=phase)
    assert rep["status"] == "noop" and "kill switch = halt" in rep["reason"], rep.get("error") or rep["reason"]
    assert sorted(rep["kill_switch_cancelled"]) == sorted(buys + sells)
    assert sorted(o.client_order_id for o in _open(sim)) == ["someone-else-1", "someone-else-2"]
    assert len(sim.broker.submitted) == n and sim.state() == before
    rep2 = sim.run(D1, at=at, phase=phase)                     # the next run: nothing left to cancel
    assert rep2["status"] == "noop" and rep2["kill_switch_cancelled"] == []


@pytest.mark.parametrize("at,phase", [(time(9, 50), "auto"), (time(13, 0), "auto"), (time(10, 0), "postopen")])
def test_kill_switch_flatten_mid_session_cancels_own_buys_and_keeps_sells(world, tmp_path, monkeypatch, at, phase):
    """``flatten`` mid-session: own resting BUYS are cancelled (they would add exposure), own sells stay (they lower
    it and may be the flatten's own); foreign orders untouched; nothing submitted."""
    sim = Sim(world, tmp_path)
    buys, sells = _mid_session(sim, D1)
    n = len(sim.broker.submitted)
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "flatten")
    rep = sim.run(D1, at=at, phase=phase)
    assert rep["status"] == "noop" and "kill switch = flatten" in rep["reason"], rep.get("error") or rep["reason"]
    assert sorted(rep["kill_switch_cancelled"]) == buys
    assert sorted(o.client_order_id for o in _open(sim)) == sorted(sells + ["someone-else-1", "someone-else-2"])
    assert len(sim.broker.submitted) == n


def test_kill_switch_mid_session_cancel_failure_is_an_error_retried_next_run(world, tmp_path, monkeypatch):
    sim = Sim(world, tmp_path)
    buys, sells = _mid_session(sim, D1)
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "halt")
    sim.broker.fail["cancel_order"] = [BrokerError("cancel rejected", 500)]
    rep = sim.run(D1, at=time(10, 0))
    assert rep["status"] == "error" and "could not cancel" in rep["error"]
    assert len(rep["kill_switch_cancel_failed"]) == 1
    rep2 = sim.run(D1, at=time(10, 5))
    assert rep2["status"] == "noop" and len(rep2["kill_switch_cancelled"]) == 1
    assert sorted(o.client_order_id for o in _open(sim)) == ["someone-else-1", "someone-else-2"]


@pytest.mark.parametrize("phase", ["auto", "morning", "postopen"])
def test_kill_switch_after_the_close_has_nothing_to_cancel(world, tmp_path, monkeypatch, phase):
    """After the close the day's ``day`` orders have expired at the broker: nothing to do, nothing touched."""
    sim = Sim(world, tmp_path)
    _mid_session(sim, D1)
    n_open = len(_open(sim))
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "halt")
    rep = sim.run(D1, at=time(16, 30), phase=phase)
    assert rep["status"] == "noop" and "kill_switch_cancelled" not in rep
    assert "kill switch" in rep["reason"] and "nothing to cancel" in rep["reason"]
    assert len(_open(sim)) == n_open


def test_kill_switch_cancel_failure_is_an_error_not_a_quiet_noop(world, tmp_path, monkeypatch):
    sim = Sim(world, tmp_path)
    assert sim.run(D1, at=time(6, 30))["status"] == "ok"
    n_open = len(_open(sim))
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "halt")
    sim.broker.fail["cancel_order"] = [BrokerError("cancel rejected: order is locked for the auction", 422)]
    rep = sim.run(D1, at=time(8, 0))
    assert rep["status"] == "error" and "could not cancel" in rep["error"]
    assert len(rep["kill_switch_cancel_failed"]) == 1 and len(_open(sim)) == 1 and n_open >= 1
    assert len(rep["kill_switch_cancelled"]) == n_open - 1
    rep2 = sim.run(D1, at=time(8, 5))                   # the next run tries the rest again
    assert rep2["status"] == "noop" and not _open(sim)


def test_kill_switch_dry_run_never_cancels(world, tmp_path, monkeypatch):
    sim = Sim(world, tmp_path)
    assert sim.run(D1, at=time(6, 30))["status"] == "ok"
    n_open = len(_open(sim))
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "halt")
    rep = sim.run(D1, at=time(8, 0), execute=False)
    assert rep["status"] == "noop" and len(_open(sim)) == n_open


def test_position_with_a_null_market_value_parses_as_unmarked():
    """Bug B: alpaca-py types `market_value` Optional (a delisted / halted name has no mark); `float(None)` crashed
    every run of the slot. It parses as None ("no mark"), never as 0."""
    b = _broker()
    b.client.get_all_positions = lambda: [{"symbol": "DEAD", "qty": "10", "market_value": None},
                                          {"symbol": "GONE", "qty": "2"},
                                          {"symbol": "SPY", "qty": "1", "market_value": "500"}]
    p = b.get_positions()
    assert p["DEAD"].qty == 10 and p["DEAD"].market_value is None and p["GONE"].market_value is None
    assert p["SPY"].market_value == 500


def test_monitor_reads_an_unmarked_position_without_crashing():
    from alpha_bot.core.types import Account, Position
    from alpha_bot.monitor.drift import current_weights
    from alpha_bot.monitor.heartbeat import equity_findings

    acct = Account(equity=1000.0, cash=100.0, buying_power=100.0, last_equity=1000.0)
    pos = {"DEAD": Position("DEAD", 10, None), "SPY": Position("SPY", 1, 500.0)}
    assert equity_findings(acct, pos, {"SPY": 0.0, "DEAD": 0.0}) == []     # unmarked = its return is unknown
    big = Account(equity=1000.0, cash=100.0, buying_power=100.0, last_equity=500.0)
    assert [f.check for f in equity_findings(big, pos, {"SPY": 0.0, "DEAD": 0.0})] == ["equity_sanity"]
    w, cash_w, src = current_weights(None, acct, pos)
    assert w == {"SPY": 0.5} and cash_w == 0.1 and src == "broker"


# ====================================================================== mutation run 2026-12-29
# Each test kills a one-line bug the suite let through; the comment in it names the bug.
def test_a_dropped_sub_dollar_sell_remainder_never_funds_a_buy():
    # bug: buys budgeted on the PLANNED sells; the $0.80 fractional rest of the sell is dropped, so the plan buys
    # with money it won't have and check_orders aborts the whole run as leverage
    px = {"OLD": 100.0, "NEW": 9.0}
    p = plan_rebalance({"OLD": 0.49992, "NEW": 0.50008}, {"OLD": 100.0}, px, 10_000, 0.0,
                       fractionable=dict.fromkeys(px, True), cfg=RebalanceConfig(cash_buffer=0.0))
    assert [(o.symbol, o.qty) for o in p.orders if o.side is Side.SELL] == [("OLD", 50.0)]
    assert any("dropped" in n for n in p.notes)
    assert 4_990 < p.buy_notional <= p.sell_notional + 1e-6
    assert all(c.ok for c in check_orders(p, {"OLD": 100.0}, 0.0, set(px), 2.0))


def test_a_short_position_is_left_alone_not_bought_back():
    # bug: the "never manage a short" skip gone; the planner then buys to cover (or adds to the target)
    for targets in ({}, {"S": 0.5}):
        p = plan_rebalance(targets, {"S": -10.0}, {"S": 100.0}, 10_000, 11_000, fractionable={"S": True})
        assert not p.orders and "short position" in p.skipped[0].reason


def test_raise_cash_still_covers_the_overdraft_when_every_sell_fills_5pct_lower():
    # bug: the cure sized at the full prior close, so sells filling at the collar leave the account overdrawn
    p = raise_cash_plan({"A": 100.0}, {"A": 100.0}, cash=-1_900.0, equity=10_000.0)
    got = sum(o.qty for o in p.orders) * 100.0 * 0.95
    assert -1_900.0 + got >= 0.005 * 10_000.0 and not p.notes


def _order(symbol, side, qty, filled=0.0, limit=None, terminal=False):
    return SimpleNamespace(symbol=symbol, side=side, qty=qty, filled_qty=filled, limit_price=limit,
                           is_terminal=terminal)


def test_cash_for_buys_nets_what_open_buys_can_still_spend_and_the_capital_cap():
    # bugs: a crash re-run counts the cash of buys already resting at the broker as free (margin multiplier 4: the
    # broker's buying power doesn't stop it), or reserves a part-filled buy's filled shares a second time
    acct, px = SimpleNamespace(cash=10_000.0), {"M": 20.0}
    existing = {"a": _order("L", "buy", 50, filled=20, limit=102.0), "b": _order("M", "buy", 10),
                "c": _order("X", "sell", 100, limit=50.0), "d": _order("Y", "buy", 100, limit=50.0, terminal=True)}
    assert _cash_for_buys(acct, existing, px, 0.0) == pytest.approx(10_000 - 30 * 102.0 - 10 * 20.0)
    assert _cash_for_buys(acct, {}, px, 4_000.0) == pytest.approx(6_000.0)


def test_universe_is_the_newest_completed_month_end_including_today():
    # bug: on the rebalance day itself (t = the month's last session) the universe of a month earlier is traded
    asked = []
    data = SimpleNamespace(universe=lambda n, asof, sessions: asked.append(asof) or [],
                           universe_band=lambda lo, hi, asof, sessions: asked.append(asof) or [])
    ses = pd.DatetimeIndex(pd.bdate_range("2026-10-01", "2027-01-15")).drop([pd.Timestamp("2026-12-25"),
                                                                             pd.Timestamp("2027-01-01")])
    strat = SimpleNamespace(name="x")
    for band in (None, (501, 2000)):
        a = SignalAdapter.__new__(SignalAdapter)
        a.strategy, a.cfg = strat, LiveConfig(strategy="x", universe_band=band)
        a.symbols(data, date(2026, 12, 31), ses)
        a.symbols(data, date(2026, 12, 30), ses)
    assert asked == [date(2026, 12, 31), date(2026, 11, 30)] * 2


def test_strategy_switch_evidence_is_the_newest_state_plus_its_recorded_fills(tmp_path):
    # bugs: the OLDEST other strategy's state wins; the fills of its last orders are left out. Either way a real
    # switch looks like a plain bootstrap and its turnover limit aborts the slot's first trade
    def state(name, as_of, positions, orders):
        (tmp_path / f"{name}.json").write_text(json.dumps({
            "strategy": name, "baseline": {"as_of": as_of, "positions": positions},
            "pending": {"fill_date": as_of[:10], "orders": orders}}))

    state("older", "2026-11-02T08:00:00-05:00", {"OLD": 5.0}, {})
    state("newer", "2026-11-30T08:00:00-05:00", {"AAA": 100.0}, {"c1": {}, "c2": {}, "never-sent": {}})
    infos = {"c1": SimpleNamespace(symbol="AAA", is_terminal=True, signed_filled_qty=-40.0),
             "c2": SimpleNamespace(symbol="BBB", is_terminal=True, signed_filled_qty=30.0)}
    broker = SimpleNamespace(get_order_by_client_id=infos.get)
    sw = previous_strategy_holdings(tmp_path, "mine", {"AAA": 60.0, "BBB": 30.0}, broker)
    assert sw and sw["from_strategy"] == "newer" and sw["positions"] == 2
    assert previous_strategy_holdings(tmp_path, "mine", {"AAA": 100.0}, broker) is None


@pytest.mark.parametrize("env,file", [("halt", "flatten"), ("flatten", "halt"), ("typo", "flatten")])
def test_flatten_from_either_source_beats_a_halt(tmp_path, monkeypatch, env, file):
    # bug: only the first source is read, so the exit someone asked for in the other one never happens
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", env)
    (tmp_path / "KILL_SWITCH").write_text(file)
    assert kill_switch(tmp_path) == "flatten"


@register_signal
class _TestGapWeights(SignalStrategy):
    """Test-only: fixed weights given as params, every session."""
    name = "test_gap_weights"
    rebalance = "daily"
    default_params = {"w": {}}

    def weights(self, data, fundamentals=None):
        return pd.DataFrame({s: self.params["w"].get(s, 0.0) for s in data.symbols}, index=data.index)


def test_trimming_a_name_paper_did_not_split_sells_what_the_broker_holds_and_trades_on(world, tmp_path):
    # bug: the morning plan forgets the split sell cap, wants more shares than paper holds, and the oversell check
    # then aborts every order of the slot, every day
    sim = _ca_sim(world, tmp_path)
    held = _split(sim, 2.0)
    assert sim.run(EX)["status"] == "ok"
    sim.trade_day(EX)
    p = tmp_path / "state" / "test_ca_hold.json"
    st = json.loads(p.read_text())
    st.update(strategy="test_gap_weights", params={"w": {"BBB": 0.4}})        # the target drops AAA altogether
    (tmp_path / "state" / "test_gap_weights.json").write_text(json.dumps(st))
    sim.strategy, sim.params = "test_gap_weights", {"w": {"BBB": 0.4}}
    rep = sim.run(D4)
    assert rep["status"] == "ok", rep["checks"]
    assert _qty(rep, "AAA", "sell") == pytest.approx(held)


@pytest.mark.parametrize("n_dead,status", [(3, "ok"), (4, "aborted")])
def test_more_than_three_dead_names_at_once_is_a_broken_asset_list(world, tmp_path, n_dead, status):
    # bug: any number of "dead" held names is excused from the frozen-weight abort, so a broken asset list
    # freezes most of the book and trades the rest
    names = [f"N{i}" for i in range(6)]
    bars = {"SPY": world["SPY"], **{s: world["AAA"].copy() for s in names}}
    sim = Sim(bars, tmp_path, strategy="test_gap_weights", params={"w": dict.fromkeys(names, 0.09)}, symbols=names,
              safeguards=SafeguardConfig(max_turnover=2.0))
    sim.broker.qty = {s: 100.0 for s in names}
    sim.broker.assets = {s: AssetInfo(s, i >= n_dead, True, s) for i, s in enumerate(names)}
    rep = sim.run(date(2026, 11, 2))
    assert rep["status"] == status, rep["checks"]
    assert any(c["name"] == "frozen_weight" and not c["ok"] for c in rep["checks"]) is (status == "aborted")


def test_crash_rerun_of_a_clipped_morning_still_leaves_the_trade_for_repair(world, tmp_path):
    # bug: the second run of the morning finds every order at the broker, sees no clip of its own and calls the trade
    # whole; the cash the clip left over is then never invested
    sim = Sim(world, tmp_path, order_policy=OrderPolicy("collar", 0.02), postopen=False)
    assert sim.run(D2)["bp_clipped"]["clipped_reserve"] > 0
    p = tmp_path / "state" / "buy_and_hold.json"
    p.write_text(json.dumps({**json.loads(p.read_text()), "last_completed": None}))      # died before the end
    rep = sim.run(D2, at=time(9, 10))
    assert rep["status"] == "ok" and all(o["status"].startswith("already submitted") for o in rep["orders"])
    assert sim.state()["last_target"]["bp_clipped"] is True


def test_a_persistent_mismatch_is_never_rebaselined_while_orders_are_open(world, tmp_path):
    # bug: on the third day the broker's positions become the truth although an open order can still change them
    sim = Sim(world, tmp_path)
    sim.run(D2)
    sim.trade_day(D2)
    sim.broker.qty["SPY"] -= 3
    sim.broker.submit_order(OrderRequest("AAA", 1, Side.BUY, "day", "manual-1"))
    days = [date(2026, 11, 4), date(2026, 11, 5), date(2026, 11, 6)]
    assert [sim.run(d)["status"] for d in days] == ["halted"] * 3
    assert sim.state()["mismatch"]["count"] == 3
    for o in sim.broker.orders.values():
        o["status"] = "canceled" if o["status"] == "accepted" else o["status"]
    assert sim.run(date(2026, 11, 9))["status"] == "ok"         # nothing open any more: re-baselined, trades again


def test_postopen_snapshot_keeps_the_capital_cap_and_counts_only_what_open_orders_have_left(tmp_path):
    # bugs: the post-open pass budgets its buys on the whole account instead of the capped capital, or counts the
    # filled part of an open morning leg twice (so the pass leaves the book short)
    cfg = LiveConfig(strategy="buy_and_hold", capital_cap=60_000.0, state_dir=tmp_path, report_dir=tmp_path)
    eng = LiveEngine(cfg, FakeBroker(cash=80_000.0), FakeData({}), log=None)
    acct = SimpleNamespace(cash=80_000.0, order_buying_power=80_000.0)
    existing = {"b": _order("B", "buy", 50, filled=20, limit=102.0),
                "s": _order("A", "sell", 40, filled=15, limit=98.0),
                "x": _order("B", "buy", 9, limit=102.0, terminal=True)}
    equity, offset, obp, open_buys, open_qty, open_sell = eng._postopen_snapshot(
        acct, {"A": 200.0}, existing, {"A": 100.0, "B": 100.0})
    assert (equity, offset, obp) == (60_000.0, 40_000.0, 80_000.0)
    assert open_buys == pytest.approx(30 * 102.0) and open_qty == {"B": 30.0} and open_sell == {"A": 25.0}


def test_a_crash_rerun_on_a_split_ex_date_still_leaves_that_name_alone(world, tmp_path):
    # bug: the re-run looks for splits only after its own first run, misses today's and trades the name on an
    # unverified price basis
    sim = _ca_sim(world, tmp_path)
    sim.data.splits = [{"symbol": "AAA", "ex_date": EX, "ratio": 2.0}]
    assert sim.run(EX)["status"] == "ok"
    p = tmp_path / "state" / "test_ca_hold.json"
    p.write_text(json.dumps({**json.loads(p.read_text()), "last_completed": None}))
    rep = sim.run(EX, at=time(9, 10))
    assert [c["symbol"] for c in rep["checks"] if c["name"] == "split_ex_date"] == ["AAA"]


def test_an_old_split_the_broker_applied_does_not_clear_a_new_one_it_did_not(world, tmp_path):
    # bug: a split accepted from the broker weeks ago wipes the shares owed for today's; the next run buys them
    sim = _ca_sim(world, tmp_path)
    p = tmp_path / "state" / "test_ca_hold.json"
    p.write_text(json.dumps({**json.loads(p.read_text()), "corporate": {"broker_split": {"AAA": str(D2)}}}))
    held = _split(sim, 2.0)
    sim.run(EX)
    sim.trade_day(EX)
    rep = sim.run(D4)
    assert rep["status"] == "ok" and sim.state()["corporate"]["paper_splits"]["owed"] == {"AAA": pytest.approx(held)}
    assert _qty(rep, "AAA", "buy") < 0.05 * held


def test_the_postopen_gate_opens_on_every_weekday(tmp_path):
    # bug: no pass on Fridays (the GitHub step would skip it without a trace)
    for day in range(2, 9):                                                              # Mon 2026-11-02 .. Sun 11-08
        fd = f"2026-11-0{day}"
        (tmp_path / "s.json").write_text(json.dumps({
            "last_completed": fd, "pending": {"fill_date": fd, "orders": {}},
            "last_target": {"fill_date": fd, "postopen": {"status": po.DUE, "symbols": ["SPY"]}}}))
        assert po.gate(tmp_path, datetime(2026, 11, day, 9, 45, tzinfo=po.NY)) is (day <= 6), fd


def test_a_clipped_postopen_pass_is_not_reported_as_topped_up(tmp_path):
    # bug: the monitor is told every buy went out although the pass itself was cut to the cash at hand
    f = tmp_path / "2026-11-02.postopen.json"
    for clipped in (False, True):
        f.write_text(json.dumps({"status": "ok", "mode": "execute",
                                 "postopen": {"status": "submitted", "clipped": clipped}}))
        assert po.topped_up(tmp_path, "2026-11-02") is (not clipped)


def test_an_unexplained_jump_in_the_benchmark_stops_the_run_not_just_spy():
    # bug: a bad SPY print only freezes SPY, and every other name is traded on the same broken feed
    idx = pd.DatetimeIndex(pd.bdate_range("2026-10-19", "2026-10-30"))
    bars = {s: pd.DataFrame({"close": c}, index=idx) for s, c in
            {"SPY": [500.0] * 9 + [250.0], "AAA": [50.0] * 9 + [25.0]}.items()}
    acts = {(c.symbol, c.action) for c in check_data(bars, ["AAA"], date(2026, 10, 30)) if not c.ok}
    assert acts == {("SPY", "abort"), ("AAA", "freeze")}


def test_pretrade_checks_catch_small_overshoots_not_only_gross_ones():
    # bugs: 102% gross, one share more than held, a 0.5% overdraft, a 30% buy of one stock (judged at the ETF cap)
    def fails(orders, held, cash):
        p = RebalancePlan([PlannedOrder(s, side, q, "opg", 100.0) for s, side, q in orders], [], {}, 10_000.0)
        p.buy_notional = sum(o.notional for o in p.orders if o.side is Side.BUY)
        p.sell_notional = sum(o.notional for o in p.orders if o.side is Side.SELL)
        return {c.name for c in check_orders(p, held, cash, {"ETF"}, 2.0) if not c.ok}

    assert {c.name for c in validate_weights({"A": 0.52, "B": 0.5}, {"A", "B"}) if not c.ok} == {"gross_exposure"}
    assert fails([("ETF", Side.SELL, 11.0)], {"ETF": 10.5}, 0.0) == {"oversell"}
    assert fails([("ETF", Side.SELL, 10.0), ("ETF", Side.BUY, 60.0)], {"ETF": 10.0}, 4_950.0) == {"leverage"}
    assert fails([("STK", Side.BUY, 30.0)], {}, 10_000.0) == {"order_notional"}
    assert fails([("ETF", Side.BUY, 30.0)], {}, 10_000.0) == set()


def test_a_bad_print_inside_the_last_five_sessions_still_freezes_the_name():
    # bug: only the newest day's move is judged, so a print that broke the indicators days ago trades
    idx = pd.DatetimeIndex(pd.bdate_range("2026-10-19", "2026-10-30"))
    aaa = [50.0] * 7 + [20.0, 20.0, 20.0]
    bars = {s: pd.DataFrame({"close": c}, index=idx) for s, c in {"SPY": [500.0] * 10, "AAA": aaa}.items()}
    assert [c.symbol for c in check_data(bars, ["AAA"], date(2026, 10, 30)) if c.action == "freeze"] == ["AAA"]


def test_split_ledger_compounds_splits_and_replaces_the_brokers_own_mark():
    # bugs: a second split forgets the shares the first one still owes; the equity adjustment assumes the broker marks
    # held x price even when it reports another mark (its value would then count twice)
    led: dict = {}
    for ex, r in ((date(2026, 11, 4), 2.0), (date(2026, 11, 6), 3.0)):
        ca.book_splits(led, {"A": 10.0}, [{"symbol": "A", "ex_date": ex, "ratio": r}], None, ex, set())
    assert led["owed"] == {"A": 50.0}                              # 10 x 2 x 3 = 60 live shares, 10 at the broker
    v = ca.planning_view({"A": 10.0}, {"A": 5.0}, led["owed"], None, marks={"A": 300.0})
    assert v.positions == {"A": 60.0} and v.sell_caps == {"A": 10.0} and v.equity_adj == pytest.approx(0.0)


@pytest.mark.parametrize("sign", [1, -1])
def test_tracking_break_halts_in_both_directions_over_exactly_five_sessions(tmp_path, sign):
    # bugs: only a jump in our FAVOUR halts (a sudden loss vs the simulator doesn't); a four-session window; a break in
    # the very first sessions (the gap starts at 0) goes unseen
    def tier(gaps):
        rec = PaperRecords(tmp_path, "spy_voltarget", {}, reports={
            f"2026-11-{i:02d}": {"performance": {"tracking": {"cumulative_gap": sign * g}}}
            for i, g in enumerate(gaps, 2)})
        return {f.check: f.tier for f in drift.compute(rec)[0]}.get("tracking_break")

    assert tier([0.0, 0.005, 0.009, 0.013, 0.017, 0.021]) == HALT_SAFE                   # +2.1 pts in 5 sessions
    assert tier([0.0, 0.004, 0.007, 0.011, 0.015, 0.019, 0.023]) is None                 # 2.3 pts, but over 6
    assert tier([0.03]) == HALT_SAFE


def test_cash_drag_flags_idle_cash_not_the_cash_the_target_leaves(tmp_path):
    # bug: the intended cash added instead of taken off, so a book that is meant to hold cash always alerts
    def flagged(spy, cash):
        rec = PaperRecords(tmp_path, "spy_voltarget", {"last_target": {"weights": {"SPY": spy}}}, reports={
            "2026-11-02": {"account": {"equity": 100.0, "cash": cash}, "positions": {"SPY": {"weight": spy}}}})
        return "cash_drag" in {f.check for f in drift.compute(rec)[0]}

    assert not flagged(0.60, 41.0) and flagged(0.60, 45.0) and flagged(0.99, 6.0)
