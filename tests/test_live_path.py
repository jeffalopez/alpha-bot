"""Live-path drills (GO_LIVE Part F hook 8, gate G2): FakeBroker with paper=False (`FakeLiveBroker`).

Covers: every lock refused separately (LIVE_ENABLED unset, config/live.json, Jeff's approval line, the live
workflow, the live keys, the cap agreement) BEFORE any broker call; the hard caps; the circuit breaker (crash
explained → no halt, phantom loss → halt, resume after an explained re-check, unexplained → stays halted);
idempotency; paper orders byte-identical (golden); and that the repository itself is inactive (nothing armed).
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, time
from pathlib import Path

import pandas as pd
import pytest
import yaml
from test_vehicles import _sig
from vehicle_scenario import SESSIONS, assets, run_scenario, world

from alpha_bot.config import (
    LiveSettingsError,
    LiveTradingNotApproved,
    TradingMode,
    load_live_settings,
    load_settings,
)
from alpha_bot.core.types import OrderRequest, Side
from alpha_bot.execution import circuit_breaker as cb
from alpha_bot.execution.alpaca_broker import AlpacaBroker, LiveBrokerRefused
from alpha_bot.execution.alpaca_live import AlpacaLiveBroker, config_problems
from alpha_bot.execution.base import BrokerError, CashFlow
from alpha_bot.execution.fake import FakeBroker, FakeData, FakeLiveBroker
from alpha_bot.execution.live import LiveConfig, LiveEngine, build_parser
from alpha_bot.execution.live_locks import (
    APPROVAL_RE,
    PLAY_RE,
    LiveAuthorization,
    approval_lines,
    check_locks,
    play_lines,
)
from alpha_bot.execution.live_mode import LiveModeEngine, live_config, main_live, run_live
from alpha_bot.execution.orders_policy import OrderPolicy, OrderSpec
from alpha_bot.execution.safeguards import cid_prefix
from alpha_bot.execution.slots import SlotConfigError, parse_slots
from alpha_bot.execution.state import state_path
from alpha_bot.monitor.flags import BREAKER_FILE, read_hold

NY = __import__("zoneinfo").ZoneInfo("America/New_York")
REPO = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / "fixtures"
TODAY = date(2026, 10, 27)
APPROVED = date(2026, 10, 20)
ACCT = "LIVE123"
STRAT = "test_vehicle_mix"
DAYS = [date(2026, 10, 27), date(2026, 10, 28), date(2026, 10, 29), date(2026, 10, 30), date(2026, 11, 2),
        date(2026, 11, 3), date(2026, 11, 4)]
ENV = {"LIVE_ENABLED": "yes", "TRADING_MODE": "live", "LIVE_TRADING_APPROVED": "yes", "LIVE_CAPITAL_CAP": "1000",
       "ALPACA_LIVE_API_KEY": "test-key", "ALPACA_LIVE_SECRET_KEY": "test-secret", "GITHUB_ACTIONS": "true",
       "GITHUB_WORKFLOW": "live-trade", "GITHUB_REF": "refs/heads/main"}


def approval(d=APPROVED, amount="1,000", account="roth_ira", strategy=STRAT, consent="not applicable") -> str:
    return (f"- {d}: **LIVE TRADING APPROVED (Jeff)**: amount ${amount}; account {account}; strategy {strategy}; "
            f"cash-only: yes; co-owner consent: {consent}; go.")


def live_doc(**over) -> dict:
    doc = {"live_enabled": True, "approved_by": "Jeff", "approval_date": str(APPROVED), "capital_cap": 1000,
           "active_cap": 1000, "account_type": "roth_ira", "account_number": ACCT, "strategy": STRAT,
           "paper_slot": "slot1", "book": "unlevered"}
    doc.update(over)
    return {k: v for k, v in doc.items() if v is not None}


def arm(root: Path, doc: dict | None = None, line: str | None = None, extra_issues: str = "",
        collar: bool = True) -> Path:
    (root / "config").mkdir(parents=True, exist_ok=True)
    if doc is not False:
        (root / "config" / "live.json").write_text(json.dumps(doc or live_doc()))
    line = approval() if line is None else line
    (root / "ISSUES.md").write_text(f"# Issues\n\n## 📌 Decisions made\n\n{line}\n{extra_issues}\n## 📋 Backlog\n")
    slot = {"role": "champion", "account": "PAX", "strategy": STRAT, "params": {}, "symbols": ["SPY", "BIL"],
            "key_env": "ALPACA_API_KEY", "secret_env": "ALPACA_SECRET_KEY", "lookback": 320}
    if collar:
        slot.update(order_policy="collar", collar_pct=0.02)
    (root / "config" / "paper_slots.yml").write_text(yaml.safe_dump({"version": 1, "slots": {"slot1": slot}}))
    return root


@pytest.fixture(autouse=True)
def _table_lock_not_under_test(monkeypatch):
    """The scenario strategy (test_vehicle_mix) is no book of the go-live table: lock L5 has its own tests
    (tests/test_live_table_lock.py); here it answers "allowed" so the other locks and the engine are what is tested."""
    from alpha_bot.execution import live_locks

    monkeypatch.setattr(live_locks, "table_problem", lambda *a, **k: (None, "L5 not under test here"))


def never_called(_auth):
    raise AssertionError("a broker was built although a lock failed")


# ====================================================================== locks
def test_all_locks_pass_gives_an_authorization(tmp_path):
    rep = check_locks(ENV, arm(tmp_path), TODAY, 1000.0)
    assert rep.ok, rep.as_dict()
    assert rep.authorization.file.active_cap == 1000 and rep.authorization.file.account_number == ACCT


@pytest.mark.parametrize("drop,lock", [
    ("LIVE_ENABLED", "L1 LIVE_ENABLED"),                 # Jeff's repo variable unset
    ("ALPACA_LIVE_API_KEY", "L4 live keys"),
    ("ALPACA_LIVE_SECRET_KEY", "L4 live keys"),
    ("TRADING_MODE", "L3 live workflow"),
    ("LIVE_TRADING_APPROVED", "L3 live workflow"),
    ("GITHUB_ACTIONS", "L3 live workflow"),              # the Mac (or any non-Actions process)
    ("GITHUB_WORKFLOW", "L3 live workflow"),
    ("GITHUB_REF", "L3 live workflow"),
    ("LIVE_CAPITAL_CAP", "cap agreement"),
])
def test_each_env_lock_refuses_alone_before_any_broker_call(tmp_path, drop, lock):
    env = {k: v for k, v in ENV.items() if k != drop}
    rep = check_locks(env, arm(tmp_path), TODAY, 1000.0)
    assert not rep.ok and rep.authorization is None
    assert lock in {c.name for c in rep.failed}
    out = run_live(env=env, repo=tmp_path, today=TODAY, cli_cap=1000.0, execute=True,
                   state_dir=tmp_path / "s", report_dir=tmp_path / "r", broker_factory=never_called)
    assert out["status"] == "refused"
    assert "refused" in (tmp_path / "r" / "runs.log").read_text()


@pytest.mark.parametrize("env_over", [{"LIVE_ENABLED": "no"}, {"LIVE_ENABLED": "true"}, {"TRADING_MODE": "paper"},
                                      {"LIVE_TRADING_APPROVED": "no"}, {"GITHUB_REF": "refs/heads/research"},
                                      {"GITHUB_WORKFLOW": "paper-trade"}, {"ALPACA_LIVE_API_KEY": " "},
                                      {"ALPHA_BOT_RESEARCH_ONLY": "1"}])
def test_wrong_lock_values_refuse(tmp_path, env_over):
    rep = check_locks({**ENV, **env_over}, arm(tmp_path), TODAY, 1000.0)
    assert not rep.ok and rep.authorization is None


def test_missing_config_file_refuses(tmp_path):
    rep = check_locks(ENV, arm(tmp_path, doc=False), TODAY, 1000.0)
    assert {c.name for c in rep.failed} >= {"L2 config/live.json", "L2b approval line"}
    out = run_live(env=ENV, repo=tmp_path, today=TODAY, cli_cap=1000.0, execute=True, state_dir=tmp_path / "s",
                   report_dir=tmp_path / "r", broker_factory=never_called)
    assert out["status"] == "refused"


@pytest.mark.parametrize("over,why", [
    ({"live_enabled": False}, "live_enabled"),
    ({"approved_by": "Claude"}, "approved_by"),
    ({"active_cap": 2000}, "active_cap"),
    ({"capital_cap": 0}, "capital_cap"),
    ({"capital_cap": float("nan")}, "capital_cap"),
    ({"account_type": "margin"}, "account_type"),
    ({"account_number": None}, "account_number"),
    ({"approval_date": "2027-01-01"}, "future"),
    ({"book": "levered"}, "book"),
    ({"book": "growth", "capital_cap": 30000, "active_cap": 30000}, "growth"),
    ({"paper_slot": None}, "paper_slot"),
])
def test_invalid_config_file_refuses(tmp_path, over, why):
    rep = check_locks(ENV, arm(tmp_path, doc=live_doc(**over)), TODAY, 1000.0)
    bad = {c.name: c.detail for c in rep.failed}
    assert "L2 config/live.json" in bad and why in bad["L2 config/live.json"]


@pytest.mark.parametrize("line,why", [
    ("", "no approval line"),                                           # Jeff never wrote it
    (approval(amount="5,000"), "says"),                                 # amount differs from the file
    (approval(account="taxable"), "says"),
    (approval(strategy="spy_voltarget"), "says"),
    (approval(d=date(2026, 10, 21)), "no approval line"),               # another date
    (approval().replace("; go.", "."), "no approval line"),             # no explicit "go"
    (approval().replace("(Jeff)", "(Claude)"), "no approval line"),
    (approval() + "\n" + approval(amount="2,000"), "conflicting"),
    (approval() + "\n- 2026-10-22: **LIVE TRADING REVOKED (Jeff)**: stop", "revoked"),
])
def test_approval_line_lock(tmp_path, line, why):
    rep = check_locks(ENV, arm(tmp_path, line=line), TODAY, 1000.0)
    bad = {c.name: c.detail for c in rep.failed}
    assert "L2b approval line" in bad and why in bad["L2b approval line"], bad


def test_approval_line_outside_decisions_does_not_count(tmp_path):
    root = arm(tmp_path, line="")
    (root / "ISSUES.md").write_text(f"# Issues\n\n## 📋 Backlog\n\n{approval()}\n\n## 📌 Decisions made\n\n- x\n")
    assert not check_locks(ENV, root, TODAY, 1000.0).ok


def test_approval_line_archived_by_the_pruner_still_counts(tmp_path):
    root = arm(tmp_path, line="")
    (root / "docs" / "history").mkdir(parents=True)
    # exactly what scripts/prune_issues.py writes (history_block): "## Auto-rolled ..." then "### Decisions"
    (root / "docs" / "history" / "done-2026-11.md").write_text(
        f"# Done\n\n## Auto-rolled from ISSUES.md on 2026-11-20 (scripts/prune_issues.py, verbatim)\n\n"
        f"### Decisions\n\n{approval()}\n")
    assert check_locks(ENV, root, TODAY, 1000.0).ok
    (root / "docs" / "history" / "done-2026-11.md").write_text(f"# Done\n\n## Decisions (full text)\n\n### Condensed"
                                                               f"\n\n{approval()}\n")
    assert check_locks(ENV, root, TODAY, 1000.0).ok


@pytest.mark.parametrize("heading", ["## Done", "### Done items", "## Auto-rolled from ISSUES.md\n\n### Done items",
                                     "## Decisions (full text)\n\n## Backlog", "### Moved"])
def test_history_approval_outside_a_decisions_section_does_not_count(tmp_path, heading):
    """Audit N6: in docs/history only a line under a Decisions heading counts (never a Done / Backlog section, a
    quoted example or a fixture pasted into the history)."""
    root = arm(tmp_path, line="")
    (root / "docs" / "history").mkdir(parents=True)
    (root / "docs" / "history" / "done-2026-11.md").write_text(f"# Done\n\n{heading}\n\n{approval()}\n")
    rep = check_locks(ENV, root, TODAY, 1000.0)
    assert not rep.ok and "L2b approval line" in {c.name for c in rep.failed}


@pytest.mark.parametrize("cli_cap,env_cap", [(None, "1000"), (2000.0, "1000"), (1000.0, "2000"), (1000.0, "x")])
def test_cap_agreement(tmp_path, cli_cap, env_cap):
    rep = check_locks({**ENV, "LIVE_CAPITAL_CAP": env_cap}, arm(tmp_path), TODAY, cli_cap)
    assert not rep.ok


def test_cli_strategy_must_match(tmp_path):
    assert not check_locks(ENV, arm(tmp_path), TODAY, 1000.0, cli_strategy="spy_voltarget").ok


def test_authorization_cannot_be_forged(tmp_path):
    rep = check_locks(ENV, arm(tmp_path), TODAY, 1000.0)
    with pytest.raises(RuntimeError):
        LiveAuthorization(rep.authorization.file, rep.authorization.settings, ())


# ====================================================================== settings / brokers / engine refusal
def test_live_settings_strict():
    s = load_live_settings(ENV)
    assert s.capital_cap == 1000 and "test-key" not in repr(s) and s.settings().mode is TradingMode.LIVE
    with pytest.raises(LiveTradingNotApproved):
        load_live_settings({**ENV, "LIVE_TRADING_APPROVED": ""})
    for bad in ({"TRADING_MODE": "paper"}, {"LIVE_CAPITAL_CAP": "-5"}, {"LIVE_CAPITAL_CAP": "inf"},
                {"ALPACA_LIVE_SECRET_KEY": ""}):
        with pytest.raises(LiveSettingsError):
            load_live_settings({**ENV, **bad})


def test_paper_loader_never_reads_live_keys():
    s = load_settings({"ALPACA_LIVE_API_KEY": "live", "ALPACA_LIVE_SECRET_KEY": "live"})
    assert s.paper and s.api_key == "" and s.secret_key == ""


def test_paper_broker_refuses_live_settings(tmp_path):
    auth = check_locks(ENV, arm(tmp_path), TODAY, 1000.0).authorization
    with pytest.raises(LiveBrokerRefused):
        AlpacaBroker(auth.settings.settings(), client=object())


def test_live_broker_needs_authorization_and_live_ids(tmp_path):
    with pytest.raises(LiveBrokerRefused):
        AlpacaLiveBroker(None, client=object())
    auth = check_locks(ENV, arm(tmp_path), TODAY, 1000.0).authorization
    b = AlpacaLiveBroker(auth, client=object(), pace_per_min=None)
    assert b.paper is False
    with pytest.raises(Exception, match="L-"):
        b.submit_order(OrderRequest("SPY", 1, Side.BUY, "day", "ab-20261102-slot1-x", "limit", 500.0))


def test_engine_refuses_a_live_broker_without_the_locks(tmp_path):
    cfg = LiveConfig(strategy=STRAT, state_dir=tmp_path / "s", report_dir=tmp_path / "r")
    fb = FakeLiveBroker(cash=1000.0)
    with pytest.raises(RuntimeError, match="non-paper"):
        LiveEngine(cfg, fb, FakeData(world()))
    auth = check_locks(ENV, arm(tmp_path), TODAY, 1000.0).authorization
    with pytest.raises(RuntimeError, match="non-paper"):          # the paper engine class, even with locks
        LiveEngine(cfg, fb, FakeData(world()), live_auth=auth)
    with pytest.raises(RuntimeError, match="refuses this live config"):   # a config the locks did not approve
        LiveModeEngine(cfg, fb, FakeData(world()), live_auth=auth)
    good = live_config(auth, tmp_path, execute=True, state_dir=tmp_path / "s", report_dir=tmp_path / "r")
    for bad in ({"capital_cap": 5000.0}, {"slot": "slot1"}, {"order_policy": OrderPolicy("market")},
                {"expected_account": "OTHER"}, {"strategy": "buy_and_hold"}, {"light_off_rebalance": True}):
        with pytest.raises(RuntimeError, match="refuses this live config"):
            LiveModeEngine(LiveConfig(**{**good.__dict__, **bad}), fb, FakeData(world()), live_auth=auth)
    with pytest.raises(RuntimeError, match="live broker only"):
        LiveModeEngine(good, FakeBroker(cash=1000.0), FakeData(world()), live_auth=auth)


def test_live_config_copies_the_paper_slot_and_refuses_a_market_slot(tmp_path):
    auth = check_locks(ENV, arm(tmp_path), TODAY, 1000.0).authorization
    cfg = live_config(auth, tmp_path, execute=False, state_dir=tmp_path / "s", report_dir=tmp_path / "r")
    assert (cfg.slot, cfg.capital_cap, cfg.expected_account, cfg.symbols) == ("live", 1000, ACCT, ["SPY", "BIL"])
    assert cfg.order_policy.mode == "collar" and not cfg.light_off_rebalance
    auth2 = check_locks(ENV, arm(tmp_path / "m", collar=False), TODAY, 1000.0).authorization
    out = run_live(env=ENV, repo=tmp_path / "m", today=TODAY, cli_cap=1000.0, execute=True,
                   state_dir=tmp_path / "s", report_dir=tmp_path / "r", broker_factory=never_called)
    assert auth2 is not None and out["status"] == "refused" and "collared" in out["reason"]


def test_live_cid_prefix_and_reserved_slot_names():
    assert cid_prefix(date(2027, 5, 10), "spy_voltarget", "live").startswith("L-20270510-")
    assert cid_prefix(date(2027, 5, 10), "spy_voltarget", "slot1").startswith("ab-20270510-slot1-")
    base = {"role": "x", "strategy": "buy_and_hold", "key_env": "K1", "secret_env": "S1"}
    with pytest.raises(SlotConfigError, match="reserved"):
        parse_slots({"version": 1, "slots": {"live": base}})
    with pytest.raises(SlotConfigError, match="ALPACA_LIVE"):
        parse_slots({"version": 1, "slots": {"slot1": {**base, "key_env": "ALPACA_LIVE_API_KEY"}}})


@pytest.mark.parametrize("cfg,acct,halt", [
    ({"max_margin_multiplier": "1"}, {"multiplier": "1", "status": "ACTIVE"}, False),
    ({"max_margin_multiplier": "4"}, {"multiplier": "1", "status": "ACTIVE"}, True),
    ({"max_margin_multiplier": "1"}, {"multiplier": "2", "status": "ACTIVE"}, True),
    ({}, {"multiplier": "1"}, True),
    ({"max_margin_multiplier": "1"}, {"multiplier": "1", "status": "ACCOUNT_CLOSED"}, True),
    ({"max_margin_multiplier": "1", "suspend_trade": True}, {"multiplier": "1"}, True),
    ({"max_margin_multiplier": "1"}, {"multiplier": "1", "trading_blocked": True}, True),
])
def test_account_configuration_check(cfg, acct, halt):
    assert bool(config_problems(cfg, acct)[0]) is halt


def test_margin_account_halts_before_the_engine(tmp_path):
    arm(tmp_path)
    fb = FakeLiveBroker(cash=1000.0, account_number=ACCT, account_config={"max_margin_multiplier": "4"})
    out = run_live(env=ENV, repo=tmp_path, today=TODAY, cli_cap=1000.0, execute=True, state_dir=tmp_path / "s",
                   report_dir=tmp_path / "r", broker_factory=lambda a: fb, data_factory=lambda a, b: FakeData(world()))
    assert out["status"] == "halted" and fb.submitted == []


def test_cli_live_flag_refuses_without_locks(monkeypatch, tmp_path, capsys):
    monkeypatch.chdir(tmp_path)
    for k in ENV:
        monkeypatch.delenv(k, raising=False)
    a = build_parser().parse_args(["--live", "--capital-cap", "1000", "--execute"])
    assert a.live and main_live(a) == 2
    assert "REFUSED" in capsys.readouterr().out
    a = build_parser().parse_args(["--live", "--slot", "slot1"])
    assert main_live(a) == 2


# ====================================================================== the engine on the fake live account
class LiveDesk:
    def __init__(self, tmp: Path, bars=None, cash=1000.0, book="unlevered", second="bars", doc=None, line=None,
                 **bkw):
        self.tmp = Path(tmp)
        self.bars = bars or world()
        cap = (doc or {}).get("capital_cap", 1000)
        self.env = {**ENV, "LIVE_CAPITAL_CAP": str(cap)}
        arm(self.tmp, doc=live_doc(book=book, **(doc or {})), line=line)
        self.broker = FakeLiveBroker(cash=cash, assets=assets(), account_number=ACCT, **bkw)
        self.second = second
        self.cap = float(cap)

    def px(self, d: date, col: str, bars=None) -> dict[str, float]:
        return {s: float(df[col].loc[:pd.Timestamp(d)].iloc[-1]) for s, df in (bars or self.bars).items()}

    def second_source(self, symbols, day):
        if self.second is None:
            return None
        src = self.bars if self.second == "bars" else self.second
        return {s: src[s]["close"] for s in symbols if s in src}

    def run(self, d: date, execute=True) -> dict:
        self.broker.now = datetime.combine(d, time(9, 0), NY)
        if self.broker.last_equity is None:
            self.broker.set_close(self.px(max(x for x in SESSIONS if x < d), "close"))
        return run_live(env=self.env, repo=self.tmp, today=d, cli_cap=self.cap, execute=execute,
                        state_dir=self.tmp / "state", report_dir=self.tmp / "reports",
                        broker_factory=lambda a: self.broker, data_factory=lambda a, b: FakeData(self.bars),
                        second_source=self.second_source, log=None)

    def trade(self, d: date) -> None:
        self.broker.fill_at_open(self.px(d, "open"), highs=self.px(d, "high"), lows=self.px(d, "low"))
        self.broker.set_close(self.px(d, "close"))

    def state(self) -> dict:
        return json.loads(state_path(self.tmp / "state", STRAT).read_text())


def crash(bars, day: date, pct: float, symbols=("SPY", "IVV", "VOO")):
    out = {s: df.copy() for s, df in bars.items()}
    for s in symbols:
        m = out[s].index >= pd.Timestamp(day)
        out[s].loc[m, ["open", "high", "low", "close"]] *= (1 - pct)
    return out


def test_live_run_trades_with_live_ids_inside_the_caps(tmp_path):
    desk = LiveDesk(tmp_path)
    rep = desk.run(DAYS[0])
    assert rep["status"] == "ok", rep.get("error") or rep.get("checks")
    assert rep["locks"]["ok"] and rep["slot"] == "live"
    assert desk.broker.submitted and all(o.client_order_id.startswith("L-20261027-") for o in desk.broker.submitted)
    assert all(o.order_type == "limit" and o.limit_price > 0 for o in desk.broker.submitted)
    assert rep["live_caps"]["ok"] and rep["live_caps"]["post_trade_holdings"] <= 1000 * 1.10
    reserve = sum(o.qty * o.limit_price for o in desk.broker.submitted if o.side is Side.BUY)
    assert reserve <= 1000.0
    assert rep["circuit_breaker"]["status"] == "ok"


def test_sizing_uses_active_cap_when_the_account_holds_more(tmp_path):
    desk = LiveDesk(tmp_path, cash=5000.0, doc={"capital_cap": 2000, "active_cap": 1500},
                    line=approval(amount="2,000"))
    rep = desk.run(DAYS[0])
    assert rep["status"] == "ok", rep.get("checks")
    bought = sum(o.qty * o.limit_price for o in desk.broker.submitted if o.side is Side.BUY)
    assert 1000 < bought <= 1500 * 1.02


def test_rerun_is_idempotent(tmp_path):
    desk = LiveDesk(tmp_path)
    desk.run(DAYS[0])
    n = len(desk.broker.submitted)
    assert desk.run(DAYS[0])["status"] == "noop"                  # already completed today
    st = desk.state()
    st.pop("last_completed")                                       # a crash after submission: re-plan the same day
    state_path(tmp_path / "state", STRAT).write_text(json.dumps(st))
    rep = desk.run(DAYS[0])
    assert len(desk.broker.submitted) == n
    assert all("already submitted" in r["status"] for r in rep["orders"])
    cids = [o.client_order_id for o in desk.broker.submitted]
    assert len(cids) == len(set(cids))


def test_dry_run_submits_nothing_and_writes_no_breaker_files(tmp_path):
    desk = LiveDesk(tmp_path)
    desk.broker.last_equity = 500.0              # would trip
    rep = desk.run(DAYS[0], execute=False)
    assert desk.broker.submitted == [] and rep["circuit_breaker"]["status"] == "tripped"
    assert not (tmp_path / "state" / BREAKER_FILE).exists()


def test_kill_switch_halt_applies_live(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "halt")
    desk = LiveDesk(tmp_path)
    rep = desk.run(DAYS[0])
    assert rep["status"] == "noop" and desk.broker.submitted == []


def test_reconciliation_mismatch_halts_live(tmp_path):
    desk = LiveDesk(tmp_path)
    desk.run(DAYS[0])
    desk.trade(DAYS[0])
    desk.broker.qty["SPY"] = desk.broker.qty.get("SPY", 0.0) + 1      # a position nobody ordered
    n = len(desk.broker.submitted)
    rep = desk.run(DAYS[1])
    assert rep["status"] == "halted" and len(desk.broker.submitted) == n


# ---------------------------------------------------------------------- hard caps
def _spec(sym, side, qty, lp, tif="opg"):
    return OrderSpec(sym, side, qty, tif, "limit", lp, lp, "w")


def _engine(tmp_path, cash=1000.0, positions=None):
    auth = check_locks(ENV, arm(tmp_path), TODAY, 1000.0).authorization
    cfg = live_config(auth, tmp_path, execute=True, state_dir=tmp_path / "s", report_dir=tmp_path / "r")
    fb = FakeLiveBroker(cash=cash, positions=positions or {}, prices={"SPY": 500.0, "BIL": 90.0},
                        account_number=ACCT, assets=assets())
    return LiveModeEngine(cfg, fb, FakeData(world()), log=None, live_auth=auth), fb


def _intent(cid, sym, side, qty, lp):
    from alpha_bot.execution.rebalance import PlannedOrder
    return (cid, PlannedOrder(sym, side, qty, "opg", lp), _spec(sym, side, qty, lp))


def test_final_order_checks(tmp_path):
    eng, fb = _engine(tmp_path, cash=1000.0, positions={"SPY": 1.0})
    acct = fb.get_account()
    ok = eng._final_order_checks([_intent("L-1-SPY-bw", "SPY", Side.BUY, 1, 505.0)], {}, {"SPY": 1.0},
                                 {"SPY": 500.0}, acct)
    assert all(c.ok for c in ok)
    cases = [
        [_intent("L-1-SPY-sw", "SPY", Side.SELL, 2, 495.0)],                   # sells more than held: a short
        [_intent("L-1-BIL-bw", "BIL", Side.BUY, 12, 91.0)],                     # reserve 1092 > cash 1000
        [_intent("ab-1-SPY-bw", "SPY", Side.BUY, 1, 505.0)],                    # paper id
        [("L-1-SPY-bw", _intent("x", "SPY", Side.BUY, 1, 505.0)[1],
          OrderSpec("SPY", Side.BUY, 1, "opg", "market", None, 500.0))],        # a market order
    ]
    for intents in cases:
        assert any(c.action == "abort" for c in eng._final_order_checks(intents, {}, {"SPY": 1.0},
                                                                         {"SPY": 500.0, "BIL": 90.0}, acct))
    eng2, fb2 = _engine(tmp_path / "b", cash=1000.0, positions={"SPY": 2.0})   # holdings already 1000
    out = eng2._final_order_checks([_intent("L-1-BIL-bw", "BIL", Side.BUY, 2, 91.0)], {}, {"SPY": 2.0},
                                   {"SPY": 500.0, "BIL": 90.0}, fb2.get_account())
    assert any(c.name == "live_capital_cap" for c in out)          # 1000 + 182 > 1100


def test_per_order_gate(tmp_path):
    eng, fb = _engine(tmp_path, cash=1000.0, positions={"SPY": 1.0})
    sub = eng._submit
    assert sub(OrderRequest("SPY", 2, Side.SELL, "opg", "L-1-SPY-sw", "limit", 495.0)).startswith("error: live")
    assert sub(OrderRequest("BIL", 20, Side.BUY, "opg", "L-1-BIL-bw", "limit", 91.0)).startswith("error: live")
    assert sub(OrderRequest("BIL", 1, Side.BUY, "opg", "ab-1-BIL-bw", "limit", 91.0)).startswith("error: live")
    assert sub(OrderRequest("BIL", 1, Side.BUY, "opg", "L-1-BIL-bm", "market", None)).startswith("error: live")
    assert fb.submitted == []
    assert sub(OrderRequest("SPY", 1, Side.SELL, "opg", "L-1-SPY-sw", "limit", 495.0)) == "submitted"
    assert sub(OrderRequest("SPY", 1, Side.SELL, "opg", "L-1-SPY-s2", "limit", 495.0)).startswith("error: live")
    assert sub(OrderRequest("BIL", 10, Side.BUY, "opg", "L-1-BIL-bw", "limit", 91.0)) == "submitted"
    assert sub(OrderRequest("BIL", 1, Side.BUY, "opg", "L-1-BIL-b2", "limit", 91.0)).startswith("error: live")
    assert len(eng.report["live_gate_refused"]) == 6 and len(fb.submitted) == 2


def test_per_order_gate_fails_closed_when_a_held_position_has_no_mark(tmp_path):
    """Review 2026-12-20 (bug B): a held position without a broker mark can't be counted as $0 in the post-open
    capital-cap check; the buy is refused with the reason (sells still go)."""
    from alpha_bot.core.types import Position

    eng, fb = _engine(tmp_path, cash=1000.0, positions={"SPY": 1.0})
    eng.report["phase"] = "postopen"
    fb.get_positions = lambda: {"SPY": Position("SPY", 1.0, None)}
    out = eng._submit(OrderRequest("BIL", 1, Side.BUY, "day", "L-1-BIL-bw", "limit", 91.0))
    assert out.startswith("error: live pre-trade gate refused") and "no market value" in out and "SPY" in out
    assert fb.submitted == []
    assert eng._submit(OrderRequest("SPY", 1, Side.SELL, "day", "L-1-SPY-sw", "limit", 495.0)) == "submitted"


# ---------------------------------------------------------------------- circuit breaker
def test_breaker_evaluate_units():
    pos, px = {"SPY": 2.0}, {"SPY": 100.0}
    assert not cb.evaluate(pos, px, 50.0, 250.0, 250.0, 0.25).trip
    assert not cb.evaluate(pos, px, 50.0, 245.5, None, 0.25).trip          # 1.8% below: inside the tolerance
    v = cb.evaluate(pos, px, 50.0, 240.0, None, 0.25)
    assert v.trip and "phantom" in v.reasons[0]
    assert not cb.evaluate(pos, px, 50.0, 260.0, None, 0.25).trip          # above our books: not a loss
    assert cb.evaluate(pos, px, 50.0, 250.0, 340.0, 0.25).trip              # −26.5% one day
    assert not cb.evaluate(pos, px, 50.0, 250.0, 340.0, 0.55).trip          # growth book limit
    assert cb.evaluate(pos, {}, 50.0, 250.0, None, 0.25).trip               # unverifiable: fail closed
    assert cb.evaluate(pos, px, 50.0, None, None, 0.25).trip
    assert not cb.evaluate({}, {}, 1000.0, 1000.0, None, 0.25).trip         # all cash


def _to_rebalance(desk: LiveDesk, upto: date) -> None:
    for d in DAYS:
        if d >= upto:
            return
        rep = desk.run(d)
        assert rep["status"] == "ok", (d, rep.get("checks"), rep.get("error"))
        desk.trade(d)


def test_market_crash_explained_does_not_halt(tmp_path):
    desk = LiveDesk(tmp_path, bars=crash(world(), date(2026, 10, 30), 0.12))     # −12% SPY on 10-30
    _to_rebalance(desk, date(2026, 11, 3))
    rep = desk.state()
    assert not (tmp_path / "state" / BREAKER_FILE).exists() and not rep.get("held")
    assert desk.state()["last_target"]["fill_date"] == "2026-11-02"            # the rebalance traded


def test_phantom_loss_halts_new_orders_then_resumes_after_explained_recheck(tmp_path):
    desk = LiveDesk(tmp_path)
    _to_rebalance(desk, date(2026, 11, 2))
    n = len(desk.broker.submitted)
    true_eq = desk.broker.last_equity
    desk.broker.last_equity = true_eq * 0.95                    # the broker says 5% less than holdings × closes
    rep = desk.run(date(2026, 11, 2))                           # a rebalance day
    assert rep["status"] == "held" and rep["circuit_breaker"]["status"] == "tripped"
    assert len(desk.broker.submitted) == n                      # no new orders
    assert desk.broker.qty and all(q > 0 for q in desk.broker.qty.values())     # nothing liquidated
    assert read_hold(tmp_path / "state")["tier"] == "CIRCUIT_BREAKER"
    assert any("TRIPPED" in a["message"] for a in desk.state()["alerts"])
    desk.trade(date(2026, 11, 2))                               # nothing to fill; the close is consistent again
    rep = desk.run(date(2026, 11, 3))
    assert rep["circuit_breaker"]["status"] == "cleared", rep["circuit_breaker"]
    assert not (tmp_path / "state" / BREAKER_FILE).exists()
    assert rep["status"] == "ok" and rep["trade_reason"] == "resume" and len(desk.broker.submitted) > n


def test_breaker_stays_when_the_second_source_is_missing_or_disagrees(tmp_path):
    desk = LiveDesk(tmp_path, second=None)
    _to_rebalance(desk, date(2026, 11, 2))
    desk.broker.last_equity *= 0.9
    assert desk.run(date(2026, 11, 2))["status"] == "held"
    desk.trade(date(2026, 11, 2))
    n = len(desk.broker.submitted)
    rep = desk.run(date(2026, 11, 3))
    assert rep["status"] == "held" and rep["circuit_breaker"]["status"] == "held"
    assert "unavailable" in " ".join(rep["circuit_breaker"]["recheck"])
    desk.second = crash(world(), date(2026, 10, 1), -0.10)      # second source 10% higher on SPY: disagrees
    desk.trade(date(2026, 11, 3))
    rep = desk.run(date(2026, 11, 4))
    assert rep["status"] == "held" and len(desk.broker.submitted) == n
    trip = json.loads((tmp_path / "state" / BREAKER_FILE).read_text())
    assert len(trip["rechecks"]) == 2


def test_postopen_pass_holds_under_the_breaker(tmp_path):
    desk = LiveDesk(tmp_path)
    desk.run(DAYS[0])
    (tmp_path / "state" / BREAKER_FILE).write_text(json.dumps({"since": "2026-10-26", "reasons": ["x"]}))
    n = len(desk.broker.submitted)
    desk.broker.fill_at_open({s: p * 1.05 for s, p in desk.px(DAYS[0], "open").items()})     # collars miss
    desk.broker.now = datetime.combine(DAYS[0], time(9, 50), NY)
    out = run_live(env=desk.env, repo=tmp_path, today=DAYS[0], cli_cap=1000.0, execute=True,
                   state_dir=tmp_path / "state", report_dir=tmp_path / "reports", phase="postopen",
                   broker_factory=lambda a: desk.broker, data_factory=lambda a, b: FakeData(desk.bars),
                   second_source=desk.second_source, log=None)
    assert len(desk.broker.submitted) == n and out["status"] == "noop"


@pytest.mark.parametrize("book,trips", [("unlevered", True), ("growth", False)])
def test_one_day_loss_limit_by_book_and_resume_when_confirmed(tmp_path, book, trips):
    # every fund −38% on 10-30 (inside the ±40% data-integrity bound): the book loses ≈ 37% in one day
    bars = crash(world(), date(2026, 10, 30), 0.38, symbols=("SPY", "IVV", "VOO", "BIL", "SGOV"))
    desk = LiveDesk(tmp_path, bars=bars, book=book, doc={"capital_cap": 1000})
    for d in DAYS[:4]:
        assert desk.run(d)["status"] == "ok"
        desk.trade(d)
    rep = desk.run(date(2026, 11, 2))
    assert (rep["circuit_breaker"]["status"] == "tripped") is trips
    assert (rep["status"] == "held") is trips
    if trips:
        assert "one-day loss" in " ".join(rep["circuit_breaker"]["verdict"]["reasons"])
        desk.trade(date(2026, 11, 2))
        rep = desk.run(date(2026, 11, 3))                      # second source confirms the crash: real prices
        assert rep["circuit_breaker"]["status"] == "cleared", rep["circuit_breaker"]
        assert rep["trade_reason"] == "resume"


# ---------------------------------------------------------------------- circuit breaker: deposits / withdrawals
def _flow(i, d, amount, kind=None):
    return CashFlow(f"id{i}", d, amount, kind or ("CSD" if amount > 0 else "CSW"))


def test_breaker_evaluate_nets_external_cash_flows():
    """Review 2026-12-20: implied equity uses the cash NOW, the broker's equity is the last close, so $500 into a
    $10,000 account after the close read as a 4.76% phantom loss and $3,000 out as a 30% one-day loss."""
    px = {"SPY": 100.0}
    assert cb.evaluate({"SPY": 100.0}, px, 500.0, 10_000.0, 10_000.0, 0.25).trip             # the old reading
    v = cb.evaluate({"SPY": 100.0}, px, 500.0, 10_000.0, 10_000.0, 0.25, flows_after=500.0)
    assert not v.trip and v.gap == pytest.approx(0.0) and v.implied == pytest.approx(10_000.0)
    assert cb.evaluate({"SPY": 50.0}, px, 2_000.0, 7_000.0, 10_000.0, 0.25).trip             # $3,000 out, pre-close
    v = cb.evaluate({"SPY": 50.0}, px, 2_000.0, 7_000.0, 10_000.0, 0.25, flows_before=-3_000.0)
    assert not v.trip and v.one_day_loss == pytest.approx(0.0)
    # a real 26% loss still trips with a $5,000 deposit on the same day (unnetted it would read as a 24% GAIN)
    v = cb.evaluate({"SPY": 100.0}, {"SPY": 74.0}, 5_000.0, 12_400.0, 10_000.0, 0.25, flows_before=5_000.0)
    assert v.trip and v.one_day_loss == pytest.approx(0.26)
    assert not cb.evaluate({"SPY": 100.0}, {"SPY": 76.0}, 5_000.0, 12_600.0, 10_000.0, 0.25,
                           flows_before=5_000.0).trip
    # a real 3% phantom gap still trips with a deposit after the close netted out
    assert cb.evaluate({"SPY": 100.0}, px, 500.0, 9_700.0, None, 0.25, flows_after=500.0).trip


def test_split_flows_by_date_baseline_and_carry():
    t, p = date(2026, 10, 28), date(2026, 10, 27)
    flows = [_flow(1, p, 100.0), _flow(2, t, 200.0), _flow(3, date(2026, 10, 29), -50.0)]
    # no baseline (first run, or the last read failed): what is dated up to the previous record is assumed in it
    fl = cb.split_flows(flows, t, p, None)
    assert (fl.before, fl.after, fl.ambiguous) == (0.0, -50.0, (200.0,)) and set(fl.seen) == {"id1", "id2", "id3"}
    # with a baseline: seen ids are never netted twice; what the last record netted after ITS close is now inside
    fl = cb.split_flows(flows, t, p, {"seen": {"id1": str(p)}, "after": 100.0})
    assert (fl.before, fl.after, fl.ambiguous) == (100.0, -50.0, (200.0,))
    # a new, back-dated row was not in the previous record's equity: before this close
    assert cb.split_flows([_flow(9, date(2026, 10, 26), 70.0)], t, p, {"seen": {}, "after": 0.0}).before == 70.0
    # the first evaluated session (no previous record at all): only this close's own day and later count
    fl = cb.split_flows(flows, t, None, None)
    assert (fl.before, fl.after, fl.ambiguous) == (0.0, -50.0, (200.0,))


@pytest.mark.parametrize("pre_close", [True, False])
def test_evaluate_flows_places_a_same_day_flow_by_the_books(pre_close):
    """The broker gives a date, not a time: a flow dated on the close's own day is put on the side of the close
    where positions × closes + cash agrees with the broker's equity (both checks then use that side)."""
    fl = cb.split_flows([_flow(1, date(2026, 10, 28), 500.0)], date(2026, 10, 28), date(2026, 10, 27), None)
    eq = 10_500.0 if pre_close else 10_000.0                               # the close's equity with / without it
    v, after = cb.evaluate_flows({"SPY": 100.0}, {"SPY": 100.0}, 500.0, eq, 10_000.0, 0.25, fl)
    assert not v.trip and after == (0.0 if pre_close else 500.0)
    assert v.detail["flows"]["rows"][0]["where"] == ("before_close" if pre_close else "after_close")
    assert v.as_dict()["flows"]["after_close"] == after


def _session(desk: LiveDesk, d: date, flow: float | None = None) -> dict:
    """One session: the morning run, the open, the post-open pass (live buys its fractional remainders there,
    audit M2) and its fills, an optional cash movement DURING the session, the close."""
    rep = desk.run(d)
    desk.broker.fill_at_open(desk.px(d, "open"), highs=desk.px(d, "high"), lows=desk.px(d, "low"))
    _run_at(desk, d, time(9, 50))
    desk.broker.fill_at_open(desk.px(d, "open"), tif="day")
    if flow:
        desk.broker.transfer(flow, d)
    desk.broker.set_close(desk.px(d, "close"))
    return rep


@pytest.mark.parametrize("dated", [date(2026, 10, 28), date(2026, 10, 29)])     # the close's own day / the next
def test_deposit_after_the_close_does_not_trip_the_breaker(tmp_path, dated):
    desk = LiveDesk(tmp_path)
    _to_rebalance(desk, date(2026, 10, 29))
    desk.broker.transfer(500.0, dated)                          # +50% of the account after the 10-28 close
    rep = desk.run(date(2026, 10, 29))
    assert rep["status"] == "ok" and rep["circuit_breaker"]["status"] == "ok", rep["circuit_breaker"]
    fl = rep["circuit_breaker"]["flows"]
    assert fl["after_close"] == 500.0 and fl["before_close"] == 0.0
    assert [(r["kind"], r["amount"], r["where"]) for r in fl["rows"]] == [("CSD", 500.0, "after_close")]
    assert rep["circuit_breaker"]["verdict"]["gap"] == pytest.approx(0.0, abs=1e-9)
    assert not (tmp_path / "state" / BREAKER_FILE).exists()
    desk.trade(date(2026, 10, 29))
    rep = desk.run(date(2026, 10, 30))                          # now inside the after-close equity: no "gain"
    assert rep["circuit_breaker"]["status"] == "ok"
    assert rep["circuit_breaker"]["flows"]["before_close"] == 500.0 and not rep["circuit_breaker"]["flows"]["rows"]
    assert abs(rep["circuit_breaker"]["verdict"]["one_day_loss"]) < 0.05


def test_withdrawal_during_the_session_is_not_a_one_day_loss(tmp_path):
    desk = LiveDesk(tmp_path, cash=2000.0)                      # cap $1,000: about $1,000 stays in cash
    _session(desk, date(2026, 10, 27))
    _session(desk, date(2026, 10, 28), flow=-800.0)             # 40% of the account out before the close
    rep = desk.run(date(2026, 10, 29))
    assert rep["status"] == "ok" and rep["circuit_breaker"]["status"] == "ok", rep["circuit_breaker"]
    assert rep["circuit_breaker"]["flows"]["before_close"] == -800.0
    assert abs(rep["circuit_breaker"]["verdict"]["one_day_loss"]) < 0.05


def test_real_crash_with_a_deposit_the_same_day_still_trips(tmp_path):
    """Unnetted, a $250 deposit on the crash day would hide a 37% loss as 12%: the threshold is on the loss."""
    bars = crash(world(), date(2026, 10, 30), 0.38, symbols=("SPY", "IVV", "VOO", "BIL", "SGOV"))
    desk = LiveDesk(tmp_path, bars=bars)
    for d in DAYS[:3]:
        assert _session(desk, d)["status"] == "ok"
    _session(desk, date(2026, 10, 30), flow=250.0)
    rep = desk.run(date(2026, 11, 2))
    assert rep["status"] == "held" and rep["circuit_breaker"]["status"] == "tripped", rep["circuit_breaker"]
    assert "one-day loss" in " ".join(rep["circuit_breaker"]["verdict"]["reasons"])
    assert rep["circuit_breaker"]["verdict"]["one_day_loss"] > 0.30
    trip = json.loads((tmp_path / "state" / BREAKER_FILE).read_text())
    assert trip["snapshot"]["flows"]["before_close"] == 250.0   # the monitor's evidence carries the flows


@pytest.mark.parametrize("how", ["error", "no_method", "garbage"])
def test_unreadable_cash_flows_fail_closed(tmp_path, how):
    """Activities can't be read: the breaker behaves exactly as before (a deposit trips it), never looser."""
    desk = LiveDesk(tmp_path)
    _to_rebalance(desk, date(2026, 10, 29))
    desk.broker.transfer(500.0, date(2026, 10, 29))
    if how == "error":
        desk.broker.fail["get_cash_flows"] = [BrokerError("activities down", 503)]
    elif how == "no_method":
        desk.broker.get_cash_flows = None
    else:
        desk.broker.get_cash_flows = lambda after: [{"id": "x"}]
    n = len(desk.broker.submitted)
    rep = desk.run(date(2026, 10, 29))
    assert rep["circuit_breaker"]["status"] == "tripped" and read_hold(tmp_path / "state")["tier"] == "CIRCUIT_BREAKER"
    assert "phantom" in rep["circuit_breaker"]["verdict"]["reasons"][0] and len(desk.broker.submitted) == n
    assert rep["circuit_breaker"]["flows"]["status"] == "unreadable"
    assert rep["circuit_breaker"]["verdict"]["gap"] == pytest.approx(500 / 1500, rel=0.02)
    if how == "error":                                          # readable again: the usual explained re-check clears
        desk.trade(date(2026, 10, 29))
        rep = desk.run(date(2026, 10, 30))
        assert rep["circuit_breaker"]["status"] == "cleared", rep["circuit_breaker"]


def test_dry_run_reads_flows_but_records_nothing(tmp_path):
    desk = LiveDesk(tmp_path)
    desk.broker.transfer(500.0, date(2026, 10, 26))
    rep = desk.run(DAYS[0], execute=False)
    assert rep["circuit_breaker"]["status"] == "ok" and not (tmp_path / "state" / cb.HISTORY_FILE).exists()


def test_alpaca_adapter_reads_cash_flows_defensively():
    """`AlpacaBroker.get_cash_flows` over a fake client (no network; the real endpoint is unverified from here):
    CSD / CSW / JNLC only, signed, paged, client-side date filter; anything unexpected raises (= fail closed)."""
    rows = [{"id": "20261029000000000::a", "activity_type": "CSD", "date": "2026-10-29", "net_amount": "500",
             "status": "executed"},
            {"id": "20261028000000000::b", "activity_type": "CSW", "date": "2026-10-28", "net_amount": "-300"},
            {"id": "20261028000000000::c", "activity_type": "JNLC", "date": "2026-10-28", "net_amount": "-25.5"},
            {"id": "20261028000000000::d", "activity_type": "CSD", "date": "2026-10-28", "net_amount": "9",
             "status": "canceled"},
            {"id": "20261028000000000::e", "activity_type": "FILL", "transaction_time": "2026-10-28T14:00:00Z"},
            {"id": "20261020000000000::f", "activity_type": "CSD", "date": "2026-10-20", "net_amount": "1000"}]

    class Client:
        def __init__(self, rows, page=100):
            self.rows, self.calls, self.page = rows, [], page

        def get(self, path, params):
            self.calls.append((path, dict(params)))
            tok = params.get("page_token")
            i = next((k + 1 for k, r in enumerate(self.rows) if r.get("id") == tok), 0) if tok else 0
            return self.rows[i:i + self.page]

    def broker(client):
        return AlpacaBroker(load_settings({}), client=client, pace_per_min=None, sleep=lambda s: None)

    c = Client(rows)
    got = broker(c).get_cash_flows(date(2026, 10, 27))
    assert [(f.id[-1], f.day, f.amount, f.kind) for f in got] == [
        ("a", date(2026, 10, 29), 500.0, "CSD"), ("b", date(2026, 10, 28), -300.0, "CSW"),
        ("c", date(2026, 10, 28), -25.5, "JNLC")]
    path, params = c.calls[0]
    assert path == "/account/activities" and params["activity_types"] == "CSD,CSW,JNLC"
    assert params["after"] < "2026-10-27"                                  # asked one day wider, filtered here
    paged = Client(rows, page=2)
    b = broker(paged)
    b.ACTIVITIES_PAGE = 2
    assert b.get_cash_flows(date(2026, 10, 27)) == got and len(paged.calls) == 4
    for bad in ([{"id": "x", "activity_type": "CSD", "date": "2026-10-29", "net_amount": "abc"}],
                [{"id": "x", "activity_type": "CSD", "net_amount": "5"}],
                [{"activity_type": "CSW", "date": "2026-10-29", "net_amount": "-5"}],
                [{"id": "x", "activity_type": "CSW", "date": "2026-10-29", "net_amount": "5"}],    # sign vs type
                [{"id": "x", "activity_type": "CSD", "date": "2026-10-29", "net_amount": "nan"}],
                {"message": "forbidden"}, ["text"]):
        with pytest.raises(BrokerError):
            broker(Client(bad)).get_cash_flows(date(2026, 10, 27))

    class Down:
        def get(self, path, params):
            raise RuntimeError("boom")
    with pytest.raises(BrokerError):
        broker(Down()).get_cash_flows(date(2026, 10, 27))


def test_alpaca_adapter_reads_fees_defensively():
    """`AlpacaBroker.get_fees` over a fake client: activity type FEE only (charged = −net_amount), paged and filtered
    like the cash flows; anything unexpected raises, so the live engine records the fees as unknown."""
    rows = [{"id": "20261029000000000::a", "activity_type": "FEE", "date": "2026-10-29", "net_amount": "-0.07",
             "description": "REG fee", "status": "executed"},
            {"id": "20261029000000000::b", "activity_type": "FEE", "date": "2026-10-29", "net_amount": "-0.01",
             "description": "TAF fee"},
            {"id": "20261028000000000::c", "activity_type": "CSD", "date": "2026-10-28", "net_amount": "500"},
            {"id": "20261020000000000::d", "activity_type": "FEE", "date": "2026-10-20", "net_amount": "-0.02"}]

    class Client:
        def __init__(self, rows):
            self.rows, self.calls = rows, []

        def get(self, path, params):
            self.calls.append((path, dict(params)))
            return self.rows

    c = Client(rows)
    b = AlpacaBroker(load_settings({}), client=c, pace_per_min=None, sleep=lambda s: None)
    got = b.get_fees(date(2026, 10, 27))
    assert [(f.id[-1], f.day, f.amount, f.description) for f in got] == [
        ("a", date(2026, 10, 29), 0.07, "REG fee"), ("b", date(2026, 10, 29), 0.01, "TAF fee")]
    assert c.calls[0][1]["activity_types"] == "FEE"
    for bad in ([{"id": "x", "activity_type": "FEE", "date": "2026-10-29", "net_amount": "abc"}],
                [{"activity_type": "FEE", "date": "2026-10-29", "net_amount": "-1"}],
                [{"id": "x", "activity_type": "FEE", "date": "2026-10-29", "net_amount": "inf"}], {"error": 1}):
        with pytest.raises(BrokerError):
            AlpacaBroker(load_settings({}), client=Client(bad), pace_per_min=None, sleep=lambda s: None
                         ).get_fees(date(2026, 10, 27))


@pytest.mark.parametrize("how", ["ok", "error", "no_method", "garbage"])
def test_live_report_records_the_fees_actually_charged(tmp_path, how):
    """Each live run records the broker's FEE activities of the last days in ``report["fees"]`` (read-only); an
    unreadable read is ``unknown`` (never a measured 0) and never changes the run or its orders."""
    desk = LiveDesk(tmp_path)
    _session(desk, DAYS[0])
    desk.broker.charge_fee(0.07, DAYS[0])
    desk.broker.charge_fee(0.01, DAYS[0], "TAF fee")
    desk.broker.charge_fee(0.03, DAYS[1])                        # dated after the close the run reads: next run's
    if how == "error":
        desk.broker.fail["get_fees"] = [BrokerError("activities down", 503)]
    elif how == "no_method":
        desk.broker.get_fees = None
    elif how == "garbage":
        desk.broker.get_fees = lambda after: [{"id": "x"}]
    rep = desk.run(DAYS[1])
    assert rep["status"] == "ok"
    fees = rep["fees"]
    if how == "ok":
        assert fees["status"] == "ok" and fees["by_day"] == {str(DAYS[0]): 0.08} and fees["total"] == 0.08
        assert fees["window"][1] == str(DAYS[0]) and len(fees["rows"]) == 2
    else:
        assert fees["status"] == "unknown" and "by_day" not in fees and fees["error"]


def test_paper_accounts_record_none_charged():
    from alpha_bot.execution.live_mode import FEES_NONE_PAPER, fee_record

    paper = FakeBroker(cash=1000.0)
    assert paper.paper and fee_record(paper, DAYS[0]) == {"status": "none_charged_paper", "note": FEES_NONE_PAPER}
    assert FEES_NONE_PAPER == "none charged (paper)"




# ====================================================================== the owner's holdings (audit N1, 2026-12-28)
def test_first_live_run_refuses_an_account_that_already_holds_something(tmp_path):
    """The first live run used to adopt whatever the account held as its baseline, then sell it toward the
    strategy's target. Now: nothing is traded, a clear alert, no baseline; every later run re-checks."""
    desk = LiveDesk(tmp_path, cash=1000.0, positions={"VOO": 0.5})
    for _ in range(2):
        rep = desk.run(DAYS[0])
        assert rep["status"] == "halted", rep.get("status")
        assert not desk.broker.submitted
        bad = [c for c in rep["checks"] if c["name"] == "first_run_holdings"]
        assert bad and "must start empty, or list the holdings to keep in config/live.json" in bad[0]["detail"]
        assert "VOO 0.5" in bad[0]["detail"]
        assert any("must start empty" in a for a in rep["alerts"])
        assert desk.state().get("baseline") is None


def test_listed_quantity_must_match_what_is_held(tmp_path):
    desk = LiveDesk(tmp_path, cash=1000.0, positions={"VOO": 0.5}, doc={"keep_positions": {"VOO": 0.3}})
    rep = desk.run(DAYS[0])
    assert rep["status"] == "halted" and not desk.broker.submitted
    assert "keep_positions lists 0.3" in next(c["detail"] for c in rep["checks"] if c["name"] == "first_run_holdings")


def test_kept_holdings_are_never_sold_and_count_toward_the_cap(tmp_path):
    desk = LiveDesk(tmp_path, cash=1000.0, positions={"VOO": 0.5}, doc={"keep_positions": {"VOO": 0.5}})
    desk.broker.set_close(desk.px(max(x for x in SESSIONS if x < DAYS[0]), "close"))
    voo = 0.5 * desk.px(max(x for x in SESSIONS if x < DAYS[0]), "close")["VOO"]
    rep = desk.run(DAYS[0])
    assert rep["status"] == "ok", rep.get("error") or [c for c in rep["checks"] if not c["ok"]]
    assert desk.broker.submitted and not any(o.symbol == "VOO" for o in desk.broker.submitted)
    kept = rep["kept_holdings"]
    assert kept["value"] == pytest.approx(voo) and kept["sizing_cap"] == pytest.approx(1000 - voo)
    bought = sum(o.qty * o.limit_price for o in desk.broker.submitted if o.side is Side.BUY)
    assert bought <= (1000 - voo) * 1.0001                     # sized on the cap minus the kept value
    assert rep["live_caps"]["post_trade_holdings"] >= voo     # the hard cap counts them
    assert "VOO" not in desk.state()["baseline"]["positions"]
    desk.trade(DAYS[0])
    rep = desk.run(DAYS[1])                                    # later runs: reconciled without them, never sold
    assert rep["status"] in ("ok", "noop"), rep.get("error") or [c for c in rep["checks"] if not c["ok"]]
    assert not any(o.symbol == "VOO" for o in desk.broker.submitted)
    assert desk.broker.get_positions()["VOO"].qty == pytest.approx(0.5)


def test_kill_switch_flatten_never_sells_kept_holdings(tmp_path, monkeypatch):
    desk = LiveDesk(tmp_path, cash=1000.0, positions={"VOO": 0.5}, doc={"keep_positions": {"VOO": 0.5}})
    desk.run(DAYS[0])
    desk.trade(DAYS[0])
    n = len(desk.broker.submitted)
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "flatten")
    desk.run(DAYS[1])
    sells = [o for o in desk.broker.submitted[n:] if o.side is Side.SELL]
    assert sells and not any(o.symbol == "VOO" for o in sells)


def test_first_run_flatten_sells_nothing_it_did_not_buy(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "flatten")
    desk = LiveDesk(tmp_path, cash=1000.0, positions={"VOO": 0.5})
    desk.run(DAYS[0])
    assert not any(o.side is Side.SELL for o in desk.broker.submitted)


@pytest.mark.parametrize("keep", [[["VOO", 1]], {"VOO": 0}, {"VOO": -1}, {"VOO": True}, {"voo": 1}, {"VOO": "1"},
                                  {"VOO": float("inf")}])
def test_keep_positions_is_validated(tmp_path, keep):
    rep = check_locks(ENV, arm(tmp_path, doc=live_doc(keep_positions=keep)), TODAY, 1000.0)
    bad = {c.name: c.detail for c in rep.failed}
    assert "keep_positions" in bad.get("L2 config/live.json", ""), bad


def test_paper_first_run_still_adopts_the_account(tmp_path):
    """Paper is unchanged: a slot's first run adopts what its account holds."""
    eng = LiveEngine(LiveConfig(strategy=STRAT), FakeBroker(cash=1000.0, positions={"VOO": 0.5}), FakeData(world()))
    assert eng._first_run_problem({"VOO": 0.5}) is None and eng._sizing_cap() is None
# ====================================================================== paper unchanged + repository inactive
def test_paper_slot_orders_byte_identical_to_the_pre_live_engine(tmp_path, monkeypatch):
    """tests/fixtures/live_mode_paper_golden.json = `run_scenario(slot="slot1")` on the engine BEFORE the live
    code path (main 2ea0d745). The paper engine with the live hooks (no-ops) must reproduce it."""
    monkeypatch.delenv("GITHUB_RUN_ID", raising=False)
    golden = _sig(json.loads((FIXTURES / "live_mode_paper_golden.json").read_text()))
    assert _sig(run_scenario(tmp_path, slot="slot1")) == golden


def test_repository_is_not_armed():
    """Nothing in the repository can trade real money: no live config, no approval line. The live workflow exists
    (2026-12-27, ready for switch-on) but is inert without config/live.json (test_live_workflow_is_inert_and_locked)."""
    assert not (REPO / "config" / "live.json").exists()
    issues = (REPO / "ISSUES.md").read_text()
    hist = [p.read_text(errors="ignore") for p in (REPO / "docs" / "history").glob("done-*.md")]
    assert approval_lines(issues, hist) == [] and play_lines(issues, hist) == []
    # no approval line and no play-money line anywhere (audit N6: the play-money line is the L5 exception's own lock)
    md = [x for p in REPO.glob("**/*.md") if ".claude" not in p.parts and ".git" not in p.parts
          for x in p.read_text(errors="ignore").splitlines()]
    assert not any(APPROVAL_RE.match(x) or PLAY_RE.match(x) for x in md)
    dated = re.compile(r"^\s*- \d{4}-\d{2}-\d{2}: \*\*(LIVE TRADING|PLAY MONEY ACCOUNT) APPROVED")   # even malformed
    assert not [x for x in md if dated.match(x)]
    rep = check_locks(ENV, REPO, date(2030, 1, 1), 1000.0)    # even with every env lock set
    assert not rep.ok and "L2 config/live.json" in {c.name for c in rep.failed}


def test_live_workflow_is_inert_and_locked():
    """.github/workflows/live-trade.yml (was docs/templates/live-trade.yml): both jobs only on main with
    LIVE_ENABLED=yes; each job's FIRST step refuses unless config/live.json exists (notice, exit 0); `live` needs the
    keyless gate's yes; the live keys only in the env of the one engine step; collared `--live` run with the cap."""
    wf_path = REPO / ".github" / "workflows" / "live-trade.yml"
    wf = yaml.safe_load(wf_path.read_text())
    assert wf["name"] == "live-trade"                          # = live_locks.LIVE_WORKFLOW (lock L3)
    # one writer of live-reports at a time: the engine and monitor.yml's live monitor share the group
    assert wf["concurrency"]["group"] == "live-reports" and wf["permissions"] == {"contents": "read"}
    mon = yaml.safe_load((REPO / ".github" / "workflows" / "monitor.yml").read_text())["jobs"]["live"]
    assert mon["concurrency"]["group"] == "live-reports" and mon["concurrency"]["cancel-in-progress"] is False
    assert "ref" not in wf[True]["workflow_dispatch"]["inputs"]                 # never an unverified commit
    jobs = wf["jobs"]
    assert set(jobs) == {"gate", "live"}
    for jid, job in jobs.items():
        assert "github.ref == 'refs/heads/main'" in job["if"] and "vars.LIVE_ENABLED == 'yes'" in job["if"], jid
        assert job["env"]["TRADING_MODE"] == "live" and job["env"]["LIVE_TRADING_APPROVED"] == "yes", jid
        first = job["steps"][0]
        assert first.get("id") == "armed" and "contents/config/live.json" in first["run"], jid
        assert "exit 1" not in first["run"] and "::notice::" in first["run"], jid           # inactive = no failure
        for s in job["steps"][1:]:
            assert "steps.armed.outputs.armed == 'true'" in str(s.get("if", "")), (jid, s.get("name", s.get("uses")))
        for s in job["steps"]:
            if "uses" in s:
                assert len(s["uses"].split("@")[1].split()[0]) == 40, s["uses"]
                assert "cache" not in (s.get("with") or {}), s["uses"]                    # no pip cache
            assert "${{" not in s.get("run", ""), s
            if "pip" in s.get("run", ""):      # the hash-locked install (tests/test_deps_lock.py canonical line)
                assert s["run"].split("   #")[0].strip() == (
                    "if [ -f scripts/pip_install.sh ]; then bash scripts/pip_install.sh; else pip install -e .; fi")
    gate, live = jobs["gate"], jobs["live"]
    assert gate["permissions"] == {"contents": "read"}
    assert "alpha_bot.execution.live_gate --github-output" in gate["steps"][-1]["run"]
    assert gate["outputs"]["armed"] == "${{ steps.locks.outputs.ok }}"
    assert live["needs"] == "gate" and "needs.gate.outputs.armed == 'true'" in live["if"]
    holders = [s for j in jobs.values() for s in j["steps"] if "ALPACA_LIVE_" in str(s)]
    assert len(holders) == 1 and set(holders[0]["env"]) == {"ALPACA_LIVE_API_KEY", "ALPACA_LIVE_SECRET_KEY"}
    assert "ALPACA_LIVE_" not in str({k: v for k, v in wf.items() if k != "jobs"}) + str(gate) + str(live["env"])
    run = holders[0]["run"]
    assert "python -m alpha_bot.execution.live --live --capital-cap \"$LIVE_CAPITAL_CAP\"" in run
    assert "$OUT/state/live" in run and "$OUT/reports/live" in run
    push = live["steps"][-1]
    assert "scripts/push_paper_reports.sh" in push["run"] and push["env"]["PUSH_BRANCH"] == "live-reports"
    assert "git push" not in push["run"]                                       # only the rebase-and-retry script
    # the verified release: the gate resolves last-green, the live job checks out the gate's sha
    rel = next(s for s in gate["steps"] if s.get("id") == "release")
    assert 'release_ref.py" resolve --requested last-green' in rel["run"]
    cos = [s for s in live["steps"] if str(s.get("uses", "")).startswith("actions/checkout")]
    assert len(cos) == 1 and cos[0]["with"]["ref"] == "${{ needs.gate.outputs.ref }}"
    assert gate["outputs"]["ref"] == "${{ steps.release.outputs.ref }}"
    assert not (REPO / "docs" / "templates" / "live-trade.yml").exists()        # one copy only


def test_live_workflow_runs_only_a_verified_release():
    """Audit N6 (2026-12-28): an empty ref would make the live job's checkout default to main HEAD, and the resolver's
    `main-fallback` / `unresolved` sources are unverified code: the gate fails on them, and the live job's `if:`
    requires a non-empty ref from a verified source."""
    import subprocess

    jobs = yaml.safe_load((REPO / ".github" / "workflows" / "live-trade.yml").read_text())["jobs"]
    gate, live = jobs["gate"], jobs["live"]
    assert gate["outputs"]["source"] == "${{ steps.release.outputs.source }}"
    i = next(k for k, s in enumerate(gate["steps"]) if s.get("id") == "release")
    chk = gate["steps"][i + 1]
    assert chk["env"] == {"REF": "${{ steps.release.outputs.ref }}", "SOURCE": "${{ steps.release.outputs.source }}"}
    cond = " ".join(live["if"].split())
    assert "needs.gate.outputs.ref != ''" in cond
    assert "(needs.gate.outputs.source == 'last-green' || needs.gate.outputs.source == 'newest-record')" in cond
    for ref, source, refused in (("abc", "last-green", False), ("abc", "newest-record", False),
                                 ("abc", "main-fallback", True), ("last-green", "unresolved", True),
                                 ("abc", "manual", True), ("abc", "", True), ("", "last-green", True)):
        r = subprocess.run(["bash", "-c", chk["run"]], env={"REF": ref, "SOURCE": source, "PATH": "/usr/bin:/bin"},
                           capture_output=True, text=True)
        assert (r.returncode != 0) == refused, (ref, source, r.stdout)


def test_live_practice_dispatch_is_named_a_practice_run():
    """Audit N5: a manual dry run (execute=false) carries the PRACTICE_MARK run-name, so `github_runs_gate` doesn't
    take it for the phase's real (dispatcher / cron) run; execute=true and scheduled runs are named plainly."""
    from alpha_bot.ops.budget import PRACTICE_MARK, is_practice

    rn = yaml.safe_load((REPO / ".github" / "workflows" / "live-trade.yml").read_text())["run-name"]
    assert rn == ("${{ github.event_name == 'workflow_dispatch' && !inputs.execute && 'live-trade (practice run)' "
                  "|| 'live-trade' }}")
    assert PRACTICE_MARK in rn
    assert is_practice({"event": "workflow_dispatch", "display_title": "live-trade (practice run)"})
    assert not is_practice({"event": "workflow_dispatch", "display_title": "live-trade"})


def test_monitor_live_job_runs_only_the_release_on_real_runs():
    """Audit N2: monitor.yml's `live` job writes live-reports (holds, KILL_SWITCH, pending orders, the breaker
    record). It always resolves `last-green` (never the dispatch's `ref` input) and runs only on the cron or the
    dispatchers' fallback=true run, never on a practice dispatch."""
    live = yaml.safe_load((REPO / ".github" / "workflows" / "monitor.yml").read_text())["jobs"]["live"]
    cond = " ".join(live["if"].split())
    assert "(github.event_name == 'schedule' || inputs.fallback)" in cond
    rel = next(s for s in live["steps"] if s.get("id") == "release")
    assert rel["env"]["REF_INPUT"] == "last-green"          # a literal; the shared resolver step reads it
    assert 'resolve --requested "$REF_INPUT" --github-output' in rel["run"]
    assert "inputs.ref" not in str(live)
    cos = [s for s in live["steps"] if str(s.get("uses", "")).startswith("actions/checkout")]
    assert cos[-1]["with"]["ref"] == "${{ steps.release.outputs.ref }}"


def test_monitor_live_job_refuses_an_unverified_release():
    """Final audit L3 (2026-12-28): the `live` job (it writes live-reports) refuses an empty ref or an unverified
    resolver source right after the release checkout, before any project code runs, exactly as live-trade.yml's gate
    does (audit N6)."""
    import subprocess

    live = yaml.safe_load((REPO / ".github" / "workflows" / "monitor.yml").read_text())["jobs"]["live"]
    steps = live["steps"]
    i = next(k for k, s in enumerate(steps) if s.get("id") == "release")
    assert str(steps[i + 1].get("uses", "")).startswith("actions/checkout")      # the release checkout
    chk = steps[i + 2]
    assert "if" not in chk                                  # always runs (a skipped check would pass)
    assert chk["env"] == {"REF": "${{ steps.release.outputs.ref }}", "SOURCE": "${{ steps.release.outputs.source }}"}
    assert "python" not in chk["run"] and "pip" not in chk["run"]
    assert not any("python -m" in s.get("run", "") or "setup-python" in s.get("uses", "") for s in steps[:i + 2])
    for ref, source, refused in (("abc", "last-green", False), ("abc", "newest-record", False),
                                 ("abc", "main-fallback", True), ("last-green", "unresolved", True),
                                 ("abc", "manual", True), ("abc", "", True), ("", "last-green", True)):
        r = subprocess.run(["bash", "-c", chk["run"]], env={"REF": ref, "SOURCE": source, "PATH": "/usr/bin:/bin"},
                           capture_output=True, text=True)
        assert (r.returncode != 0) == refused, (ref, source, r.stdout)


def test_live_gate_fails_closed_without_the_file_and_passes_every_keyless_lock(tmp_path, monkeypatch, capsys):
    from alpha_bot.execution import live_gate

    keyless = {k: v for k, v in ENV.items() if not k.startswith("ALPACA_LIVE_")}
    ok, lines = live_gate.gate(keyless, REPO, date(2030, 1, 1))        # this repository: config/live.json absent
    assert not ok and "config/live.json does not exist" in lines[0]
    ok, lines = live_gate.gate(keyless, arm(tmp_path), TODAY)           # armed scratch repo, no keys in the gate
    assert ok, lines
    assert any("L4 live keys: checked by the engine step" in x for x in lines)
    for drop in ("LIVE_ENABLED", "TRADING_MODE", "GITHUB_WORKFLOW", "LIVE_CAPITAL_CAP"):
        bad = {k: v for k, v in keyless.items() if k != drop}
        assert not live_gate.gate(bad, tmp_path, TODAY)[0], drop
    assert not live_gate.gate({**keyless, "LIVE_CAPITAL_CAP": "2000"}, tmp_path, TODAY)[0]   # cap disagreement
    # the CLI: exit 0 + ok=false + a notice in an inactive repository, never an exception
    out = tmp_path / "gh_out"
    monkeypatch.setenv("GITHUB_OUTPUT", str(out))
    for k in ENV:
        monkeypatch.delenv(k, raising=False)
    assert live_gate.main(["--repo", str(REPO), "--github-output"]) == 0
    assert out.read_text() == "ok=false\n" and "::notice::live-trade not armed" in capsys.readouterr().out


# ====================================================================== audit 2026-12-27 (H1, M1, M2, M3, LOW)
def _run_at(desk: LiveDesk, d: date, at: time, phase: str = "auto", data_factory=None) -> dict:
    desk.broker.now = datetime.combine(d, at, NY)
    return run_live(env=desk.env, repo=desk.tmp, today=d, cli_cap=desk.cap, execute=True,
                    state_dir=desk.tmp / "state", report_dir=desk.tmp / "reports", phase=phase,
                    broker_factory=lambda a: desk.broker,
                    data_factory=data_factory or (lambda a, b: FakeData(desk.bars)),
                    second_source=desk.second_source, log=None)


def test_live_never_rebaselines_an_unknown_position(tmp_path):
    """Audit M1: the paper rule "accept the broker after 3 halted sessions" applied to the live account, so a manual
    trade by the owner became the baseline and the next trade sold it to its target 0. Live: halt every session
    until resolved, the alert says what to do, nothing is sold; once the position is back, trading resumes."""
    desk = LiveDesk(tmp_path)
    assert desk.run(DAYS[0])["status"] == "ok"
    desk.trade(DAYS[0])
    desk.broker.qty["SPY"] = desk.broker.qty.get("SPY", 0.0) + 1.0        # the owner bought one share by hand
    n = len(desk.broker.submitted)
    base = desk.state()["baseline"]
    for i, d in enumerate(DAYS[1:6]):
        rep = desk.run(d)
        assert rep["status"] == "halted", (d, rep.get("status"), rep.get("error"))
        assert len(desk.broker.submitted) == n, "a live mismatch traded"
        st = desk.state()
        assert st["baseline"] == base and st["mismatch"]["count"] == i + 1
        msg = " ".join(rep["alerts"])
        assert "never re-baselined automatically" in msg and "SPY" in msg
        assert not any("re-baselin" in a and "persisted" in a for a in rep["alerts"])
        desk.broker.set_close(desk.px(d, "close"))
    desk.broker.qty["SPY"] -= 1.0                                           # resolved: the share is gone again
    rep = desk.run(DAYS[6])
    assert rep["status"] == "ok", rep.get("checks")
    assert desk.state()["mismatch"] is None


@pytest.mark.parametrize("at", [time(9, 50), time(13, 0)])
def test_live_kill_switch_halt_mid_session_cancels_own_resting_orders(tmp_path, monkeypatch, at):
    """Audit H1 on the live path (the auditor's ks_repro): the day's own ``L-`` orders resting after the open are
    cancelled by ``halt``; a foreign order is not."""
    desk = LiveDesk(tmp_path, cash=500.0, doc={"capital_cap": 500, "active_cap": 500}, line=approval(amount="500"))
    assert desk.run(DAYS[0])["status"] == "ok"
    desk.broker.fill_at_open(desk.px(DAYS[0], "open"), tif="opg")
    assert _run_at(desk, DAYS[0], time(9, 50))["status"] == "ok"           # the pass's fractional day legs rest
    FakeBroker.submit_order(desk.broker, OrderRequest("BIL", 1, Side.BUY, "day", "owner-manual-1", "limit", 1.0))
    own = sorted(o.client_order_id for o in desk.broker.get_orders(status="open") if o.client_order_id.startswith("L-"))
    assert own
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "halt")
    rep = _run_at(desk, DAYS[0], at)
    assert rep["status"] == "noop" and sorted(rep["kill_switch_cancelled"]) == own
    assert [o.client_order_id for o in desk.broker.get_orders(status="open")] == ["owner-manual-1"]


def test_live_manual_trade_that_looks_like_a_split_still_halts(tmp_path):
    """Audit M1, same class: a manual buy that doubles a whole-share position (1 -> 2 SPY) has a "clean split" ratio,
    which the reconciliation accepted from the share counts alone, so it became the baseline at once. Live accepts a
    split only with the corporate-actions feed's evidence (`_explain_by_corporate_action`); paper is unchanged."""
    desk = LiveDesk(tmp_path)
    assert desk.run(DAYS[0])["status"] == "ok"
    desk.trade(DAYS[0])
    held = desk.broker.qty["SPY"]
    assert held == int(held) and held >= 1
    desk.broker.qty["SPY"] = 2 * held                                       # the owner bought as many again
    n = len(desk.broker.submitted)
    rep = desk.run(DAYS[1])
    assert rep["status"] == "halted" and len(desk.broker.submitted) == n
    assert any(c["name"] == "reconcile_position" and c["symbol"] == "SPY" for c in rep["checks"])
    data = FakeData(desk.bars)                                               # a real 2:1 split in the feed
    data.actions = [{"kind": "split", "old": "SPY", "new": "SPY", "ratio": 2.0}]
    rep = _run_at(desk, DAYS[1], time(9, 5), data_factory=lambda a, b: data)
    assert rep["status"] != "halted", rep["checks"]
    assert any(c["name"] == "reconcile_corporate_action" for c in rep["checks"])


def _no_data(_auth, _broker):
    raise RuntimeError("data client could not be built (feed down)")


def test_live_data_source_failure_still_flattens_on_broker_marks(tmp_path, monkeypatch):
    """Audit LOW: `data_factory` raising crashed `run_live` before the engine, so a kill-switch flatten never
    happened. The flatten needs only the broker: it sells what is held, sized at the broker's marks."""
    desk = LiveDesk(tmp_path, cash=500.0, doc={"capital_cap": 500, "active_cap": 500}, line=approval(amount="500"))
    _session(desk, DAYS[0])
    held = {s: q for s, q in desk.broker.qty.items() if q > 0}
    assert held
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "flatten")
    n = len(desk.broker.submitted)
    rep = _run_at(desk, DAYS[1], time(9, 0), data_factory=_no_data)
    assert rep["status"] == "ok", rep.get("error") or rep.get("checks")
    assert "data source unavailable" in " ".join(rep["flatten"]["not_a_stop"])
    assert set(rep["flatten"]["priced_at_broker_mark"]) == set(held)
    sells = desk.broker.submitted[n:]
    assert sells and all(o.side is Side.SELL for o in sells) and {o.symbol for o in sells} <= set(held)


def test_live_data_source_failure_halt_still_cancels(tmp_path, monkeypatch):
    desk = LiveDesk(tmp_path, cash=500.0, doc={"capital_cap": 500, "active_cap": 500}, line=approval(amount="500"))
    assert desk.run(DAYS[0])["status"] == "ok"
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "halt")
    rep = _run_at(desk, DAYS[0], time(9, 10), data_factory=_no_data)
    assert rep["status"] == "noop" and rep["kill_switch_cancelled"] and not desk.broker.get_orders(status="open")


def test_live_data_source_failure_otherwise_fails_closed(tmp_path):
    desk = LiveDesk(tmp_path)
    rep = _run_at(desk, DAYS[0], time(9, 0), data_factory=_no_data)
    assert rep["status"] == "error" and "data source unavailable" in rep["error"] and "feed down" in rep["error"]
    assert not desk.broker.submitted
    assert "data source unavailable" in (tmp_path / "reports" / "runs.log").read_text()


@pytest.mark.parametrize("cash", [500.0, 1000.0, 60.0])
def test_live_cash_buffer_covers_the_collar_so_a_normal_rebalance_is_not_clipped(tmp_path, cash):
    """Audit M3: the 1% cash buffer < the 2% collar, so every all-in live plan reserved more than the cash at its
    limits ($499.78 vs $497.50 at $500) and the buying-power clip cut a leg (trade incomplete, repair churn). Live
    sizes with a buffer that covers the collar: nothing clipped, the reserve fits, ~97.5% still invested."""
    desk = LiveDesk(tmp_path, cash=cash, doc={"capital_cap": cash, "active_cap": cash},
                    line=approval(amount=f"{cash:,.0f}"))
    rep = desk.run(DAYS[0])
    assert rep["status"] == "ok", rep.get("error") or rep.get("checks")
    assert "bp_clipped" not in rep and not desk.state()["last_target"].get("bp_clipped")
    planned = rep["plan"]["buy_notional"]                        # at the prior close
    assert planned >= 0.97 * cash
    assert rep["rebalance_config"]["cash_buffer"] >= 1 - (1 - 0.005) / 1.02
    # what the plan buys (now or in the post-open pass), reserved at the collar's limits, fits the cash
    assert planned * 1.02 <= cash * (1 - 0.005) + 1e-6


def _refuse_premarket_fractional(broker) -> list[str]:
    """Alpaca LIVE as the audit feared (M2): a fractional ``day`` order before the open is rejected."""
    refused: list[str] = []
    submit = broker.submit_order

    def guarded(order: OrderRequest) -> str:
        if order.qty != int(order.qty) and not broker._is_open():
            refused.append(order.client_order_id)
            raise BrokerError("fractional orders are not accepted outside regular market hours", 422)
        return submit(order)

    broker.submit_order = guarded
    return refused


@pytest.mark.parametrize("cash", [500.0, 60.0])
def test_live_fractional_remainders_go_to_the_postopen_pass_not_premarket(tmp_path, cash):
    """Audit M2: pre-market fractional ``day`` legs are unverified on Alpaca LIVE; a rejection set ``whole_only`` and a
    $500 account (almost all fractional) sat in cash day after day. Live sends only whole shares pre-market; the
    fractional rest is bought by the post-open pass (regular hours, ``day`` limits), even when the account holds no
    whole share at all ($60). The account ends ~fully invested; nothing pre-market was fractional."""
    desk = LiveDesk(tmp_path, cash=cash, doc={"capital_cap": cash, "active_cap": cash},
                    line=approval(amount=f"{cash:,.0f}"))
    refused = _refuse_premarket_fractional(desk.broker)
    rep = desk.run(DAYS[0])
    assert rep["status"] == "ok", rep.get("error") or rep.get("checks")
    assert not refused and all(o.qty == int(o.qty) and o.time_in_force == "opg" for o in desk.broker.submitted)
    deferred = [d for d in rep["deferred"] if d["leg"] == "f"]
    assert deferred and all("post-open pass" in d["reason"] for d in deferred)
    st = desk.state()
    assert "whole_only" not in st
    assert set(st["last_target"]["postopen"]["symbols"]) >= {d["symbol"] for d in deferred}
    n = len(desk.broker.submitted)
    desk.broker.fill_at_open(desk.px(DAYS[0], "open"))                      # the auction: the whole shares
    out = _run_at(desk, DAYS[0], time(9, 50))
    assert out["status"] == "ok" and out.get("phase") == "postopen", out.get("error") or out.get("reason")
    new = desk.broker.submitted[n:]
    assert new and all(o.time_in_force == "day" and o.client_order_id.endswith("-bp") for o in new)
    assert {o.symbol for o in new} >= {d["symbol"] for d in deferred} and not refused
    desk.broker.fill_at_open(desk.px(DAYS[0], "open"), tif="day")           # regular hours: the day limits fill
    desk.broker.set_close(desk.px(DAYS[0], "close"))
    assert desk.broker.cash < 0.04 * cash and desk.broker.cash >= 0, desk.broker.cash
    rep2 = desk.run(DAYS[1])                                                # the next morning reconciles cleanly
    assert rep2["status"] == "ok", rep2.get("checks")




@pytest.mark.parametrize("cash", [500.0, 1000.0])
def test_live_postopen_top_up_invests_the_leftover_cash_down_to_the_target_buffer(tmp_path, cash):
    """Audit 2 N3: the morning sizes with a buffer that covers the collar (~2.5%: a pre-open buy reserves at its
    LIMIT). After the open the fills are known, so the same post-open run tops up (ids ``-bq``) toward the same
    target with the configured 1% buffer: cash ends ~1%, never below 0, never above a target; the next morning sells
    none of it back (the cash-buffer band)."""
    desk = LiveDesk(tmp_path, cash=cash, doc={"capital_cap": cash, "active_cap": cash},
                    line=approval(amount=f"{cash:,.0f}"), fill_day_on_submit=True)
    rep = desk.run(DAYS[0])
    assert rep["status"] == "ok", rep.get("error") or rep.get("checks")
    rc = rep["rebalance_config"]
    assert rc["cash_buffer"] > 0.024 and rc["target_cash_buffer"] == 0.01
    desk.broker.fill_at_open(desk.px(DAYS[0], "open"))
    desk.broker.prices = desk.px(DAYS[0], "open")             # regular hours: marketable day limits fill at once
    n = len(desk.broker.submitted)
    out = _run_at(desk, DAYS[0], time(9, 50))
    assert out["status"] == "ok" and out.get("phase") == "postopen", out.get("error") or out.get("reason")
    new = desk.broker.submitted[n:]
    bp = [o for o in new if o.client_order_id.endswith("-bp")]
    bq = [o for o in new if o.client_order_id.endswith("-bq")]
    assert bp and bq and all(o.side is Side.BUY and o.time_in_force == "day" for o in bq)
    assert out["pass1"]["orders"] and out["rebalance_config"]["cash_buffer"] == 0.01
    assert "target_cash_buffer" not in out["rebalance_config"]
    st = desk.state()["last_target"]["postopen"]
    assert st["status"] in ("submitted", "none") and st["round"] == 2 and st["pass1"]["orders"]
    eq = desk.broker.get_account().equity
    tgt = desk.state()["last_target"]["weights"]
    intended = max(1 - sum(tgt.values()), 0.01)          # the strategy's own cash (2% here), at least the 1% buffer
    morning_only = 1 - min(sum(tgt.values()), 1 - rc["cash_buffer"])
    assert 0 <= desk.broker.cash <= (intended + 0.002) * eq < morning_only * eq, (desk.broker.cash / eq, intended)
    held = {s: p.market_value / eq for s, p in desk.broker.get_positions().items()}
    assert all(held[s] <= tgt[s] + 0.002 for s in held), (held, tgt)     # never above a target (+ the open's move)
    assert _run_at(desk, DAYS[0], time(10, 30))["status"] == "noop"              # done for the day
    desk.broker.set_close(desk.px(DAYS[0], "close"))
    n = len(desk.broker.submitted)
    rep2 = desk.run(DAYS[1])
    assert rep2["status"] == "ok", rep2.get("checks")
    assert not [o for o in desk.broker.submitted[n:] if o.side is Side.SELL]   # nothing sold back to 2.5%


@pytest.mark.parametrize("gap_in_pass_1", [False, True])
def test_a_gap_during_the_leftover_top_up_is_no_shortfall(tmp_path, gap_in_pass_1):
    """2026-12-29: a buy the post-open pass skipped is repaired the next morning. The leftover-cash top-up only adds to
    buys already placed in full, so a name that gaps between the two passes is not short: no whole-book repair for a
    few dollars of idle cash. One the first pass skipped too still is."""
    desk = LiveDesk(tmp_path, cash=500.0, doc={"capital_cap": 500, "active_cap": 500}, line=approval(amount="500"),
                    fill_day_on_submit=True)
    assert desk.run(DAYS[0])["status"] == "ok"
    desk.broker.fill_at_open(desk.px(DAYS[0], "open"))
    desk.broker.prices = desk.px(DAYS[0], "open")
    prior, calls = desk.px(max(x for x in SESSIONS if x < DAYS[0]), "close"), []

    class Quotes(FakeData):
        def latest_quotes(self, syms, **_kw):
            calls.append(syms)
            gap = gap_in_pass_1 or len(calls) > 1
            px = {s: prior[s] * 1.03 if gap else desk.broker.prices[s] for s in syms}
            return {s: {"bid": p * 0.9999, "ask": p * 1.0001, "ts": desk.broker.now.isoformat()} for s, p in px.items()}
    out = _run_at(desk, DAYS[0], time(9, 50), data_factory=lambda a, b: Quotes(desk.bars))
    assert out["status"] == "ok" and len(calls) == 2, out.get("error") or out.get("reason")
    lt = desk.state()["last_target"]
    assert lt["postopen"]["round"] == 2 and any(x["side"] == "buy" for x in lt["postopen"]["skipped"])
    assert lt["bp_clipped"] is gap_in_pass_1 and bool(lt["postopen"].get("short")) is gap_in_pass_1


def test_live_top_up_waits_for_known_fills(tmp_path):
    """The leftover-cash top-up sizes on known fills only: with the pass's buys still open it is left to a later
    post-open run (status stays due), which then buys with ids ``-bq``."""
    desk = LiveDesk(tmp_path, cash=500.0, doc={"capital_cap": 500, "active_cap": 500}, line=approval(amount="500"))
    desk.run(DAYS[0])
    desk.broker.fill_at_open(desk.px(DAYS[0], "open"))
    out = _run_at(desk, DAYS[0], time(9, 50))
    assert out["status"] == "ok" and "pass1" not in out
    assert any("top-up left to a later run" in x for x in out["notes"])
    assert desk.state()["last_target"]["postopen"]["status"] == "topup_due"
    desk.broker.fill_at_open(desk.px(DAYS[0], "open"), tif="day")
    n = len(desk.broker.submitted)
    out2 = _run_at(desk, DAYS[0], time(10, 5))
    assert out2["status"] == "ok", out2.get("error") or out2.get("reason")
    assert desk.broker.submitted[n:] and all(o.client_order_id.endswith("-bq") for o in desk.broker.submitted[n:])


def test_the_fidelity_check_models_the_live_engine_config():
    """Audit 2 N3: the small-account fidelity check sized with a 1% buffer while the live engine used ~2.46%. Both
    now come from `live_mode.live_rebalance_config` / `live_postopen_config`; this pins them equal."""
    from types import SimpleNamespace

    from alpha_bot.backtest import small_account_fidelity as F
    from alpha_bot.execution.live import SignalAdapter
    from alpha_bot.execution.live_mode import collar_cash_buffer

    pol = OrderPolicy("collar", 0.02, 3)
    for cap in (500.0, 750.0, 1000.0):
        eng = LiveModeEngine.__new__(LiveModeEngine)
        eng.auth = SimpleNamespace(file=SimpleNamespace(active_cap=cap))
        eng.cfg = SimpleNamespace(rebalance=None, order_policy=pol)
        morning = LiveModeEngine._rebalance_config(eng, SimpleNamespace(default_band=SignalAdapter.default_band))
        steps = F.live_steps("fractional", cap, pol)
        assert steps.morning == morning
        assert steps.postopen == LiveModeEngine._postopen_config(eng, morning, 1)
        assert steps.topup == LiveModeEngine._postopen_config(eng, morning, 2)
        assert morning.cash_buffer == pytest.approx(collar_cash_buffer(0.02)) and morning.target_cash_buffer == 0.01
        assert steps.topup.cash_buffer == 0.01 and morning.min_notional == cap * 0.005
def test_paper_still_sends_fractional_legs_premarket(tmp_path):
    """Paper is unchanged (Alpaca paper accepts them; its record and the shadow comparisons depend on the timing)."""
    from test_execution import Sim
    from test_execution import world as _w
    sim = Sim(_w.__wrapped__(), tmp_path)
    assert sim.run(date(2026, 11, 2), at=time(6, 30))["status"] == "ok"
    assert any(o.client_order_id.endswith("-bf") and o.time_in_force == "day" for o in sim.broker.submitted)


def test_paper_cash_buffer_is_unchanged(tmp_path):
    """Paper slots keep their 1% buffer (their record, the research sims and the shadow comparisons depend on it)."""
    from test_execution import Sim
    from test_execution import world as _w
    sim = Sim(_w.__wrapped__(), tmp_path, order_policy=OrderPolicy("collar", 0.02, 3))
    rep = sim.run(date(2026, 11, 2), at=time(6, 30))
    assert rep["status"] == "ok" and rep["rebalance_config"]["cash_buffer"] == 0.01


# ---------------------------------------------------------------- final audit (2026-12-28): kept holdings vs cap
def _kept_desk(tmp_path):
    desk = LiveDesk(tmp_path, cash=1000.0, positions={"VOO": 0.5}, doc={"keep_positions": {"VOO": 0.5}})
    desk.run(DAYS[0])
    desk.trade(DAYS[0])
    return desk


def _raise_unpriced(self, prices=None):
    raise RuntimeError("kept holding VOO has no price and no broker mark: capital_cap can't be checked")


@pytest.mark.parametrize("kept_value", [lambda self, prices=None: 1200.0, _raise_unpriced],
                         ids=["kept_above_cap", "kept_unpriced"])
def test_kill_switch_flatten_runs_whatever_the_kept_holdings(tmp_path, monkeypatch, kept_value):
    """Final audit M1: kept holdings at/above the cap (or a kept holding with no price) raised inside the flatten's
    sizing, so the emergency exit sent nothing, every day. Kept shares are never sold, so neither matters to it."""
    desk = _kept_desk(tmp_path)
    held = {s for s, p in desk.broker.get_positions().items() if s != "VOO" and p.qty > 0}
    assert held
    n = len(desk.broker.submitted)
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "flatten")
    monkeypatch.setattr(LiveModeEngine, "_kept_value", kept_value)
    rep = desk.run(DAYS[1])
    assert rep["status"] != "error", rep.get("error")
    sells = [o for o in desk.broker.submitted[n:] if o.side is Side.SELL]
    assert {o.symbol for o in sells} == held and not any(o.side is Side.BUY for o in desk.broker.submitted[n:])
    assert not any(o.symbol == "VOO" for o in sells)


def test_halt_stands_down_whatever_the_kept_holdings(tmp_path, monkeypatch):
    desk = _kept_desk(tmp_path)
    n = len(desk.broker.submitted)
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "halt")
    monkeypatch.setattr(LiveModeEngine, "_kept_value", _raise_unpriced)
    rep = desk.run(DAYS[1])
    assert rep["status"] != "error", rep.get("error")
    assert len(desk.broker.submitted) == n


@pytest.mark.parametrize("kept_value, words", [(lambda self, prices=None: 1000.0, "fill the capital cap"),
                                               (_raise_unpriced, "no price")], ids=["kept_fills_cap", "unpriced"])
def test_normal_run_fails_closed_when_kept_holdings_fill_the_cap(tmp_path, monkeypatch, kept_value, words):
    """Normal runs: kept value >= the cap (or unpriceable) = no orders, a clear alert, never an exception."""
    desk = LiveDesk(tmp_path, cash=1000.0, positions={"VOO": 0.5}, doc={"keep_positions": {"VOO": 0.5}})
    monkeypatch.setattr(LiveModeEngine, "_kept_value", kept_value)
    for _ in range(2):          # the same every day: aborted, not an error
        rep = desk.run(DAYS[0])
        assert rep["status"] == "aborted", (rep.get("status"), rep.get("error"))
        assert not desk.broker.submitted
        bad = [c for c in rep["checks"] if c["name"] == "kept_holdings_cap" and not c["ok"]]
        assert bad and words in bad[0]["detail"] and "no new orders" in bad[0]["detail"]
        assert any("kept holdings" in a for a in rep["alerts"])


def test_first_run_refuses_a_keep_entry_the_account_does_not_hold(tmp_path):
    """Final audit L2: a keep_positions entry not held was bought by the strategy, hidden by KeptHoldings and then
    a permanent reconcile halt. The first run now refuses it."""
    desk = LiveDesk(tmp_path, cash=1000.0, doc={"keep_positions": {"SPY": 5}})
    for _ in range(2):
        rep = desk.run(DAYS[0])
        assert rep["status"] == "halted" and not desk.broker.submitted
        detail = next(c["detail"] for c in rep["checks"] if c["name"] == "first_run_holdings")
        assert "SPY" in detail and "not held" in detail
        assert desk.state().get("baseline") is None


def test_first_run_refuses_a_keep_entry_held_in_another_quantity_alongside_a_good_one(tmp_path):
    desk = LiveDesk(tmp_path, cash=1000.0, positions={"VOO": 0.5},
                    doc={"keep_positions": {"VOO": 0.5, "IVV": 2}})
    rep = desk.run(DAYS[0])
    assert rep["status"] == "halted" and not desk.broker.submitted
    detail = next(c["detail"] for c in rep["checks"] if c["name"] == "first_run_holdings")
    assert "IVV" in detail and "VOO" not in detail
