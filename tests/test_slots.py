"""Paper slots (config, key isolation, per-slot state, client ids), virtual forward tests, combined
monitor, and the workflow files. All offline."""
from __future__ import annotations

import argparse
import copy
import json
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml
from test_execution import Sim, world  # noqa: F401 - pytest fixture re-used

from alpha_bot.execution.fake import FakeData, weekday_sessions
from alpha_bot.execution.live import (
    LiveConfig,
    _import_strategy_modules,
    build_parser,
    config_from_args,
    resolve_slot,
)
from alpha_bot.execution.safeguards import cid_prefix, client_order_id
from alpha_bot.execution.slots import (
    DEFAULT_CONFIG,
    SlotConfigError,
    SlotKeyMissing,
    VirtualConfig,
    VirtualSpec,
    apply_overrides,
    load_slots,
    migrate_legacy,
    parse_slots,
    slot_keys,
    slot_settings,
)
from alpha_bot.execution.tlh_swap import TLH_SWAP
from alpha_bot.execution.virtual import (
    FIXED_WEIGHTS,
    load_ledger,
    make_adapter,
    metrics,
    new_ledger,
    run_all,
    update_ledger,
)
from alpha_bot.monitor.combined import build_health, run_combined
from alpha_bot.monitor.run import MonitorConfig, run_monitor
from alpha_bot.strategies.signal import SignalStrategy, get_signal_strategy, register_signal

REPO = Path(__file__).resolve().parents[1]
WORKFLOWS = REPO / ".github" / "workflows"
ALL_KEYS = {"ALPACA_API_KEY": "k1", "ALPACA_SECRET_KEY": "s1", "ALPACA_PAPER2_API_KEY": "k2",
            "ALPACA_PAPER2_SECRET_KEY": "s2", "ALPACA_PAPER3_API_KEY": "k3", "ALPACA_PAPER3_SECRET_KEY": "s3",
            "ALPACA_PAPER5_API_KEY": "k5", "ALPACA_PAPER5_SECRET_KEY": "s5",
            "ALPACA_PAPER6_API_KEY": "k6", "ALPACA_PAPER6_SECRET_KEY": "s6",
            "ALPACA_PAPER8_API_KEY": "k8", "ALPACA_PAPER8_SECRET_KEY": "s8",
            "ALPACA_PAPER9_API_KEY": "k9", "ALPACA_PAPER9_SECRET_KEY": "s9", "TRADING_MODE": "paper"}
# Slots added to config/paper_slots.yml whose workflow matrix entries are wired in a separate change (the
# workflows are owned by another branch). Empty this set once paper-trade.yml / monitor.yml list them.
WORKFLOW_PENDING: set[str] = set()
# FWD-BENCH (research/prereg/forward_bench_2026-11.md): frozen specs of three backtested near misses, forward only.
BENCH_FWD = {
    "bench_qqq_voltarget": ("qqq_voltarget", ["QQQ", "BIL"], 320),
    "bench_spy_crash_only": ("spy_crash_only", ["SPY", "BIL"], 320),
    "bench_gem_dual_mom": ("gem_dual_mom", ["SPY", "EFA", "AGG", "BIL"], 400),
}


def _doc() -> dict:
    return yaml.safe_load(DEFAULT_CONFIG.read_text())


# ====================================================================== config parsing
def test_committed_config_parses_and_matches_the_plan():
    cfg = load_slots()
    assert list(cfg.slots) == [f"slot{i}" for i in range(1, 10)]
    assert list(cfg.trading_slots()) == ["slot1", "slot2", "slot3", "slot5", "slot6", "slot8", "slot9"]
    assert list(cfg.lab_slots()) == ["slot4", "slot7"]
    s1, s2, s3, s5, s6, s8, s9 = cfg.trading_slots().values()
    s4, s7 = cfg.slots["slot4"], cfg.slots["slot7"]
    assert (s4.role, s4.key_env, s4.secret_env) == ("daylab", "ALPACA_PAPER4_API_KEY", "ALPACA_PAPER4_SECRET_KEY")
    assert (s7.role, s7.key_env, s7.secret_env) == ("daylab", "ALPACA_PAPER7_API_KEY", "ALPACA_PAPER7_SECRET_KEY")
    # third login (2026-11-01): pinned account numbers, one per slot
    assert {n: s.account for n, s in cfg.slots.items()} == {
        "slot1": "PA33TQDMN", "slot2": "PA3KM8HIF", "slot3": "PA3N9OKES", "slot4": "PA3JTDXQT", "slot5": "PA3TDVDQG",
        "slot6": "PA3ZM6X06", "slot7": "PA320QDK4", "slot8": "PA3SWK4K4", "slot9": "PA3KSYXFK"}
    core_syms = ["SPY", "EFA", "IEF", "TLT", "GLD", "DBC", "BIL"]
    assert (s8.role, s8.strategy, s8.params, s8.symbols, s8.lookback) == (
        "challenger_core", "core_portfolio", {"cash_symbol": "BIL"}, core_syms, 1260)
    assert (s8.order_policy, s8.collar_pct, s8.since, s8.key_env) == ("collar", 0.02, date(2026, 11, 2),
                                                                     "ALPACA_PAPER8_API_KEY")
    assert (s9.role, s9.strategy, s9.symbols, s9.params) == ("control", "buy_and_hold", ["SPY"], {"symbols": ["SPY"]})
    assert (s9.order_policy, s9.collar_pct, s9.since, s9.secret_env) == ("collar", 0.02, date(2026, 11, 2),
                                                                        "ALPACA_PAPER9_SECRET_KEY")
    # slot audit 2026-11-01 (ISSUES.md): spy_carver and core_portfolio moved to virtual; stock learning slots
    assert (s6.role, s6.strategy, s6.key_env) == ("learning_smallmid", "smallmid_composite", "ALPACA_PAPER6_API_KEY")
    assert s6.universe_band == (501, 2000) and s6.fundamentals.endswith(":live_smallmid_inputs")
    assert (s6.off_rebalance, s6.order_style, s6.cost_log, s6.collar_pct) == ("reconcile_only", "opg_whole", True, 0.02)
    assert (s1.role, s1.strategy, s1.symbols, s1.key_env) == ("champion", "spy_voltarget", ["SPY", "BIL"],
                                                             "ALPACA_API_KEY")
    # slot2 = flagship SB-3 from the 12-01 rebalance (Decision 2026-11-29): the exact spec of virtual sb3_superbot
    sb3_syms = ["SPY", "EFA", "IEF", "TLT", "GLD", "DBC", "BIL", "AVUV", "UPRO", "EFO", "TYD", "TMF", "UGL"]
    assert (s2.role, s2.strategy, s2.key_env, s2.secret_env) == ("flagship", "superbot_growth", "ALPACA_PAPER2_API_KEY",
                                                                 "ALPACA_PAPER2_SECRET_KEY")
    assert s2.params == {"cash_symbol": "BIL", "gold_share": 0.2, "scv_symbol": "AVUV"} and s2.symbols == sb3_syms
    assert (s2.lookback, s2.order_policy, s2.collar_pct, s2.since) == (1400, "collar", 0.05, date(2026, 11, 2))
    assert s2.fundamentals is None and s2.off_rebalance == "full" and s2.order_style is None and not s2.cost_log
    sb3 = cfg.virtual.strategies["sb3_superbot"]
    assert (sb3.strategy, sb3.params, sb3.symbols, sb3.lookback) == (s2.strategy, s2.params, s2.symbols, s2.lookback)
    assert (s3.role, s3.strategy, s3.symbols) == ("learning_largecap", "quality_core", None)
    assert s3.fundamentals.endswith(":live_fundamentals") and s3.cost_log and s3.off_rebalance == "reconcile_only"
    growth_syms = ["SPY", "EFA", "IEF", "TLT", "GLD", "DBC", "BIL", "UPRO", "EFO", "TYD", "TMF", "UGL"]
    assert (s5.role, s5.strategy, s5.key_env, s5.secret_env) == ("growth", "core_growth", "ALPACA_PAPER5_API_KEY",
                                                                 "ALPACA_PAPER5_SECRET_KEY")
    assert s5.symbols == growth_syms and s5.params == {"cash_symbol": "BIL"} and s5.lookback >= 1323
    v = cfg.virtual
    assert v.start == date(2026, 10, 30) and v.slippage_bps >= 5
    fwd0 = {"fwd0_ntsx", "fwd0_gde", "fwd0_rssb", "fwd0_rsst", "fwd0_dbmf", "fwd0_kmlm", "fwd0_sso_ief",
            "fwd0_scv_avuv", "fwd0_scv_ijs"}
    assert set(v.strategies) == {"spy_vixtarget", "etf_trend_sleeve", "b1_trend_blend", "spy_carver", "core_portfolio",
                                 "core_growth", "b1_gold", "sb2_core_gold", "sb3_superbot", "b1_shy",
                                 "core_tranche", "top100_capweight", "ai_tilt_top100", "next400_capweight",
                                 "ai_tilt_next400", "ai_tilt_top100_h3", "ai_q5_top100", "ai_q1_top100",
                                 "fed_b1_control", "fed_dial_b1", "fwd_lean_sb3", "fwd_turn_core", "fwd_mf_sb3",
                                 "fwd_tlh_spy", "fwd_tlh_spy_plain", "fwd_ens_exam"} \
        | fwd0 | set(BENCH_FWD)
    for n in fwd0:                                    # FWD-0: buy-and-hold real funds, forward from the merge only
        assert v.strategies[n].strategy == "fixed_weights" and v.strategies[n].start == date(2026, 10, 30)
    assert v.strategies["fwd0_sso_ief"].params == {"weights": {"SSO": 0.5, "IEF": 0.5}, "rebalance": "monthly"}
    assert v.strategies["fwd0_scv_avuv"].params == {"weights": {"SPY": 0.75, "AVUV": 0.25}, "rebalance": "monthly"}
    b1g = v.strategies["b1_gold"]                     # C2, added 2026-11-02: forward from the merge only
    assert (b1g.strategy, b1g.symbols, b1g.start) == ("b1_gold", ["SPY", "GLD", "BIL"], date(2026, 10, 30))
    assert b1g.params == {"cash_symbol": "BIL"} and b1g.lookback >= 320
    sb2, sb3 = v.strategies["sb2_core_gold"], v.strategies["sb3_superbot"]   # SB-2/SB-3, PASS 2026-11-02
    assert (sb2.strategy, sb2.params, sb2.start) == ("superbot_core", {"cash_symbol": "BIL"}, date(2026, 10, 30))
    assert sb2.symbols == ["SPY", "EFA", "IEF", "TLT", "GLD", "DBC", "BIL"] and sb2.lookback >= 1323
    assert (sb3.strategy, sb3.start) == ("superbot_growth", date(2026, 10, 30))
    assert sb3.params == {"cash_symbol": "BIL", "gold_share": 0.2, "scv_symbol": "AVUV"} and sb3.lookback >= 1323
    assert sb3.symbols == growth_syms[:7] + ["AVUV"] + growth_syms[7:]
    b1s = v.strategies["b1_shy"]                      # research queue b1-shy-riskoff PASS, added 2026-11-02
    assert (b1s.strategy, b1s.symbols, b1s.start) == ("spy_voltarget", ["SPY", "SHY"], date(2026, 10, 30))
    assert b1s.params == {"cash_symbol": "SHY"} and b1s.lookback >= 320
    ct = v.strategies["core_tranche"]                 # research queue core-tranche PASS, added 2026-11-02
    assert (ct.strategy, ct.start, ct.params) == ("core_tranche", date(2026, 10, 30), {"cash_symbol": "BIL"})
    assert ct.symbols == ["SPY", "EFA", "IEF", "TLT", "GLD", "DBC", "BIL"] and ct.lookback >= 1260
    new_fwd = {"b1_gold", "sb2_core_gold", "sb3_superbot", "b1_shy", "core_tranche"}
    fwd_ai = {"top100_capweight", "ai_tilt_top100"}   # FWD-AI-1, added 2026-11-02 (tests/test_ai_tilt.py)
    for n in fwd_ai:
        assert (v.strategies[n].strategy, v.strategies[n].start, v.strategies[n].params) == (n, date(2026, 10, 30), {})
    fwd_ai2 = {"next400_capweight", "ai_tilt_next400", "ai_tilt_top100_h3", "ai_q5_top100", "ai_q1_top100"}
    for n in fwd_ai2:                                 # FWD-AI-2, added 2026-11-02: from v1's clock start only
        assert v.strategies[n].start == date(2026, 11, 30)
    fwd_fed = {"fed_b1_control", "fed_dial_b1"}      # FWD-FED-1, added 2026-11-02: forward from their first run
    for n in fwd_fed:
        assert v.strategies[n].start == "next_session" and v.strategies[n].symbols == ["SPY", "BIL"]
    assert v.strategies["fwd_lean_sb3"].start == date(2026, 12, 31)   # FWD-LEAN (tests/test_fwd_lean.py)
    assert v.strategies["fwd_turn_core"].start == date(2026, 12, 31)  # FWD-TURN (tests/test_fwd_turn.py)
    assert v.strategies["fwd_mf_sb3"].start == date(2026, 12, 31)     # FWD-MF (tests/test_fwd_mf.py)
    new_dec = ("fwd_tlh_spy", "fwd_tlh_spy_plain", "fwd_ens_exam")       # FWD-TLH, FWD-ENS
    assert {v.strategies[n].start for n in new_dec} == {date(2026, 12, 31)}
    assert all(v.strategies[n].start is None
               for n in set(v.strategies) - fwd0 - new_fwd - fwd_ai - fwd_ai2 - fwd_fed - set(BENCH_FWD)
               - {"fwd_lean_sb3", "fwd_turn_core", "fwd_mf_sb3", *new_dec})  # old
    assert v.financing_gap.funds == ["UPRO", "EFO", "TYD", "TMF", "UGL"] and v.financing_gap.cash_symbol == "BIL"
    assert v.financing_gap.start == date(2026, 10, 30) and "fwd0_aqmix" in v.skipped
    assert v.strategies["spy_carver"].params["fdm"] == pytest.approx(1.131574531594665)   # the frozen R3-1 FDM
    assert v.strategies["core_growth"].symbols == growth_syms
    core = v.strategies["core_portfolio"]
    assert core.params == {"cash_symbol": "BIL"} and core.lookback >= 1000
    assert core.symbols == ["SPY", "EFA", "IEF", "TLT", "GLD", "DBC", "BIL"]
    assert {"stmom_top500_long", "quality_core"} <= set(v.skipped) and "b1_gold" not in v.skipped


def test_every_configured_strategy_is_registered_and_params_are_accepted():
    from alpha_bot.execution.live import load_live_strategy

    _import_strategy_modules()
    cfg = load_slots()
    for v in cfg.virtual.strategies.values():                 # virtual-only buy-and-hold: validated by its adapter
        if v.strategy == FIXED_WEIGHTS:
            assert make_adapter(v, LiveConfig(strategy=v.strategy)).weights == v.params["weights"]
        if v.strategy == TLH_SWAP:                            # FWD-TLH: a virtual-only adapter (tests/test_tlh_swap.py)
            assert make_adapter(v, LiveConfig(strategy=v.strategy)).kind == "tlh"
    for name, params in [(s.strategy, s.params) for s in cfg.trading_slots().values()] + \
                        [(v.strategy, v.params) for v in cfg.virtual.strategies.values()
                         if v.strategy not in (FIXED_WEIGHTS, TLH_SWAP)]:
        ad = load_live_strategy(name, params, LiveConfig(strategy=name))     # what the live engine loads
        if ad.kind == "bar":                     # bar strategies (buy_and_hold): params are constructor args
            for k, val in params.items():
                assert getattr(ad.strategy, k) == val
            continue
        cls = get_signal_strategy(name)
        st = cls(**params)
        for k, val in params.items():
            assert st.params[k] == val
    # the control trades exactly SPY
    s9 = cfg.slots["slot9"]
    assert load_live_strategy(s9.strategy, s9.params, LiveConfig(strategy=s9.strategy)).symbols(None, None, None) \
        == ["SPY"]


def test_slot_names_double_as_short_identifiers():
    doc = _doc()
    doc["slots"]["slot with space"] = doc["slots"].pop("slot3")
    with pytest.raises(SlotConfigError):
        parse_slots(doc)


@pytest.mark.parametrize("mutate, msg", [
    (lambda d: d["slots"]["slot2"].update(key_env="ALPACA_API_KEY"), "never share keys"),
    (lambda d: d["slots"]["slot3"].update(secret_env="ALPACA_PAPER2_SECRET_KEY"), "never share keys"),
    (lambda d: d["slots"]["slot3"].update(account="PA33TQDMN"), "already used"),
    (lambda d: d["slots"]["slot2"].update(secret_env=d["slots"]["slot2"]["key_env"]), "must differ"),
    (lambda d: d["slots"]["slot2"].pop("strategy"), "missing strategy"),
    (lambda d: d["virtual"].update(slippage_bps=2), "≥ 5"),
    (lambda d: d.update(version=2), "version"),
])
def test_unsafe_or_malformed_config_is_rejected(mutate, msg):
    doc = _doc()
    mutate(doc)
    with pytest.raises(SlotConfigError, match=msg):
        parse_slots(doc)


# ====================================================================== key selection
def test_each_slot_reads_only_its_own_keys():
    cfg = load_slots()
    got = {n: slot_keys(s, ALL_KEYS) for n, s in cfg.trading_slots().items()}
    assert got == {"slot1": ("k1", "s1"), "slot2": ("k2", "s2"), "slot3": ("k3", "s3"), "slot5": ("k5", "s5"),
                   "slot6": ("k6", "s6"), "slot8": ("k8", "s8"), "slot9": ("k9", "s9")}
    st = slot_settings(cfg.slots["slot3"], ALL_KEYS)
    assert (st.api_key, st.secret_key, st.paper) == ("k3", "s3", True)


def test_missing_slot_keys_never_fall_back_to_another_slot():
    cfg = load_slots()
    env = {k: v for k, v in ALL_KEYS.items() if not k.startswith("ALPACA_PAPER2")}
    with pytest.raises(SlotKeyMissing, match="ALPACA_PAPER2_API_KEY"):
        slot_settings(cfg.slots["slot2"], env)
    env = {**ALL_KEYS, "ALPACA_PAPER3_SECRET_KEY": "  "}
    with pytest.raises(SlotKeyMissing, match="ALPACA_PAPER3_SECRET_KEY"):
        slot_keys(cfg.slots["slot3"], env)
    # slot1 is unaffected by the others being absent
    assert slot_keys(cfg.slots["slot1"], {"ALPACA_API_KEY": "k1", "ALPACA_SECRET_KEY": "s1"}) == ("k1", "s1")


def test_live_mode_still_double_gated_per_slot():
    from alpha_bot.config import LiveTradingNotApproved

    with pytest.raises(LiveTradingNotApproved):
        slot_settings(load_slots().slots["slot2"], {**ALL_KEYS, "TRADING_MODE": "live"})


def test_repo_variable_overrides_apply_to_slot1_only():
    cfg = load_slots()
    env = {"PAPER_STRATEGY": "buy_and_hold", "PAPER_SYMBOLS": "QQQ", "PAPER_PARAMS": '{"x": 1}'}
    s1 = apply_overrides(cfg.slots["slot1"], env)
    assert (s1.strategy, s1.symbols, s1.params) == ("buy_and_hold", ["QQQ"], {"x": 1})
    assert s1.key_env == "ALPACA_API_KEY"                    # keys never change with an override
    for n in ("slot2", "slot3"):
        assert apply_overrides(cfg.slots[n], env) == cfg.slots[n]
    # the workflow passes the current value: same strategy → config params/symbols kept
    same = apply_overrides(cfg.slots["slot1"], {"PAPER_STRATEGY": "spy_voltarget", "PAPER_PARAMS": "{}"})
    assert same == cfg.slots["slot1"]


def test_cli_slot_resolution_sets_strategy_dirs_and_account(tmp_path):
    # slot3 = the stock slot here (2026-11-18: slot2 switches to SB-3, an ETF book, at the 12-01 rebalance)
    a = build_parser().parse_args(["--slot", "slot3", "--root", str(tmp_path)])
    slot = resolve_slot(a, env={})
    cfg = config_from_args(a, slot)
    assert cfg.strategy == "quality_core" and cfg.params == {}
    assert cfg.symbols is None and cfg.lookback_sessions == 320 and cfg.universe_band is None
    assert cfg.fundamentals == "alpha_bot.data.live_inputs:live_fundamentals" and cfg.light_off_rebalance
    assert cfg.state_dir == tmp_path / "state" / "slot3" and cfg.report_dir == tmp_path / "reports" / "slot3"
    assert (cfg.slot, cfg.expected_account, cfg.execute) == ("slot3", "PA3N9OKES", False)
    # explicit flags still win (the monitor's self-test runs on a copy of the state)
    a = build_parser().parse_args(["--slot", "slot3", "--state-dir", str(tmp_path / "copy")])
    cfg = config_from_args(a, resolve_slot(a, env={}))
    assert cfg.state_dir == tmp_path / "copy" and cfg.strategy == "quality_core"


def test_single_account_cli_unchanged():
    a = build_parser().parse_args(["--strategy", "buy_and_hold"])
    cfg = config_from_args(a, resolve_slot(a))
    assert (cfg.slot, cfg.state_dir, cfg.report_dir, cfg.lookback_sessions) == (
        None, Path("state/paper"), Path("reports/paper"), 320)
    with pytest.raises(SystemExit):
        resolve_slot(argparse.Namespace(slot=None, strategy=None))


# ====================================================================== client ids
def test_client_ids_are_unique_per_slot_and_legacy_format_is_kept():
    d = date(2026, 11, 2)
    ids = {s: client_order_id(d, "spy_voltarget", "SPY", "buy", "w", s) for s in ("slot1", "slot2", "slot3")}
    assert len(set(ids.values())) == 3
    for s, cid in ids.items():
        assert cid.startswith(cid_prefix(d, "spy_voltarget", s)) and f"-{s}-" in cid and len(cid) <= 128
        for other in set(ids) - {s}:
            assert not cid.startswith(cid_prefix(d, "spy_voltarget", other))
    legacy = client_order_id(d, "spy_voltarget", "SPY", "buy", "w")
    assert legacy.startswith("ab-20261102-") and "slot" not in legacy
    assert all(c.startswith("ab-") for c in ids.values())        # monitor's own-order prefix still matches


# ====================================================================== per-slot engine runs
class _SlotSim(Sim):
    def __init__(self, bars, root: Path, slot: str, account: str | None = None, **kw):
        super().__init__(bars, root, **kw)
        self.slot = slot
        self.account = account
        if account:
            acct_fn = self.broker.get_account

            def get_account():
                a = acct_fn()
                return replace(a, account_number=account)
            self.broker.get_account = get_account

    def cfg(self, execute=True, **kw):
        return LiveConfig(strategy=self.strategy, params=self.params, execute=execute,
                          state_dir=self.tmp / "state" / self.slot, report_dir=self.tmp / "reports" / self.slot,
                          retry_wait_s=0.0, slot=self.slot, **{**self.cfg_kw, **kw})


def test_slot_runs_are_isolated_and_tag_their_orders(world, tmp_path):  # noqa: F811
    d = date(2026, 11, 2)
    sims = {s: _SlotSim(world, tmp_path, s) for s in ("slot2", "slot3")}
    for s, sim in sims.items():
        rep = sim.run(d)
        assert rep["status"] == "ok" and rep["slot"] == s, rep.get("error") or rep["checks"]
        assert sim.broker.submitted and all(f"-{s}-" in o.client_order_id for o in sim.broker.submitted)
    assert (tmp_path / "state" / "slot2" / "buy_and_hold.json").exists()
    assert (tmp_path / "state" / "slot3" / "buy_and_hold.json").exists()
    assert not (tmp_path / "state" / "buy_and_hold.json").exists()
    s2 = json.loads((tmp_path / "state" / "slot2" / "buy_and_hold.json").read_text())
    s3 = json.loads((tmp_path / "state" / "slot3" / "buy_and_hold.json").read_text())
    assert set(s2["pending"]["orders"]).isdisjoint(s3["pending"]["orders"])
    assert "[slot2]" in (tmp_path / "reports" / "slot2" / f"{d}.md").read_text()
    assert "slot2" not in (tmp_path / "reports" / "slot3" / "runs.log").read_text().replace("slot3", "")
    # a flag in one slot holds only that slot
    (tmp_path / "state" / "slot3" / "HALT_SAFE").write_text('{"alerts": ["x"]}')
    for sim in sims.values():
        sim.trade_day(d)
    r2 = sims["slot2"].run(date(2026, 11, 3))
    r3 = sims["slot3"].run(date(2026, 11, 3))
    assert r2["monitor_hold"] is None and r3["monitor_hold"]["tier"] == "HALT_SAFE"


def test_wrong_account_for_slot_halts_before_any_order(world, tmp_path):  # noqa: F811
    sim = _SlotSim(world, tmp_path, "slot2", account="PA33TQDMN")
    rep = sim.run(date(2026, 11, 2), expected_account="PA3KM8HIF")
    assert rep["status"] == "halted" and sim.broker.submitted == []
    assert any(c["name"] == "account_identity" and not c["ok"] for c in rep["checks"])
    ok = _SlotSim(world, tmp_path / "b", "slot2", account="PA3KM8HIF")
    assert ok.run(date(2026, 11, 2), expected_account="PA3KM8HIF")["status"] == "ok"


def test_pinned_slot_halts_when_the_broker_omits_account_number(world, tmp_path):  # noqa: F811
    sim = _SlotSim(world, tmp_path, "slot2")                 # FakeBroker returns account_number=None
    rep = sim.run(date(2026, 11, 2), expected_account="PA3KM8HIF")
    assert rep["status"] == "halted" and sim.broker.submitted == []
    bad = [c for c in rep["checks"] if c["name"] == "account_identity" and not c["ok"]]
    assert bad and "fails closed" in bad[0]["detail"]


def test_legacy_layout_is_copied_once_and_never_overwritten(tmp_path):
    slot = load_slots().slots["slot1"]
    (tmp_path / "state" / "paper").mkdir(parents=True)
    (tmp_path / "state" / "paper" / "spy_voltarget.json").write_text('{"v": "old"}')
    (tmp_path / "reports" / "paper").mkdir(parents=True)
    (tmp_path / "reports" / "paper" / "runs.log").write_text("line\n")
    done = migrate_legacy(slot, tmp_path)
    assert len(done) == 2
    assert (tmp_path / "state" / "slot1" / "spy_voltarget.json").read_text() == '{"v": "old"}'
    (tmp_path / "state" / "slot1" / "spy_voltarget.json").write_text('{"v": "new"}')
    assert migrate_legacy(slot, tmp_path) == []
    assert (tmp_path / "state" / "slot1" / "spy_voltarget.json").read_text() == '{"v": "new"}'
    assert (tmp_path / "state" / "paper" / "spy_voltarget.json").exists()     # nothing deleted
    assert migrate_legacy(load_slots().slots["slot2"], tmp_path) == []        # only slot1 has a legacy layout


def test_monitor_writes_per_slot_files(world, tmp_path):  # noqa: F811
    sim = _SlotSim(world, tmp_path, "slot2")
    d = date(2026, 11, 2)
    assert sim.run(d)["status"] == "ok"
    sim.trade_day(d)
    out = run_monitor(MonitorConfig(root=tmp_path, strategy="buy_and_hold", slot="slot2", role="challenger_a",
                                    today=d, expect_from=d, weekly="force", wait_s=0.0), broker=None)
    assert out["health"]["slot"] == "slot2"
    assert (tmp_path / "health" / "slot2.json").exists() and not (tmp_path / "health.json").exists()
    assert (tmp_path / "state" / "slot2" / "monitor.json").exists()
    assert (tmp_path / "reports" / "monitor" / "slot2" / f"{d}.json").exists()
    assert (tmp_path / "reports" / "weekly" / "slot2" / f"{d}.md").exists()
    assert not (tmp_path / "state" / "paper").exists()


# ====================================================================== virtual forward tests
@register_signal
class _TestAllSpy(SignalStrategy):
    """Test-only: 100% SPY, monthly."""
    name = "test_all_spy"
    rebalance = "monthly"
    default_params = {}

    def weights(self, data, fundamentals=None):
        w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        w["SPY"] = 1.0
        return w


def _flat_bars(days, spy_path: dict[date, tuple[float, float]] | None = None):
    idx = pd.DatetimeIndex(days)
    op = pd.Series(100.0, index=idx)
    cl = pd.Series(100.0, index=idx)
    for d, (o, c) in (spy_path or {}).items():
        op[pd.Timestamp(d)], cl[pd.Timestamp(d)] = o, c
    spy = pd.DataFrame({"open": op, "high": np.maximum(op, cl), "low": np.minimum(op, cl), "close": cl,
                        "volume": 1e6})
    bil = pd.DataFrame({"open": 90.0, "high": 90.0, "low": 90.0, "close": 90.0, "volume": 1e6}, index=idx)
    return {"SPY": spy, "BIL": bil}


def _vcfg(start: date, **kw) -> tuple[VirtualSpec, VirtualConfig]:
    spec = VirtualSpec(name="t", strategy="test_all_spy", symbols=["SPY", "BIL"], lookback=60, **kw)
    return spec, VirtualConfig(start=start, strategies={"t": spec}, slippage_bps=5.0)


def test_virtual_ledger_math_fills_next_open_with_costs():
    days = weekday_sessions(date(2026, 7, 1), date(2026, 12, 31))
    cal = pd.DatetimeIndex(days)
    start, d1, d2 = date(2026, 10, 30), date(2026, 11, 2), date(2026, 11, 3)
    bars = _flat_bars([d for d in days if d <= d2], {d2: (100.0, 110.0)})
    spec, vcfg = _vcfg(start)
    led, res = update_ledger(spec, new_ledger(spec, vcfg, start), FakeData(bars), cal, d2)
    assert [(x["decision_date"], x["fill_date"], x["reason"]) for x in led["decisions"]] == [
        (str(start), str(d1), "bootstrap")]
    eq = res["equity"]["equity"]
    assert list(eq.index.date) == [start, d1, d2]
    shares = 99_000 / 100.0                                    # 1% cash buffer, bought at the open
    cash = 100_000 - shares * 100.0 * (1 + 5e-4)               # 5 bps against us
    assert eq.iloc[0] == pytest.approx(100_000)
    assert eq.iloc[1] == pytest.approx(cash + shares * 100.0)
    assert eq.iloc[2] == pytest.approx(cash + shares * 110.0)
    m = res["metrics"]
    assert m["return"] == pytest.approx(eq.iloc[2] / 100_000 - 1)
    assert m["spy_return"] == pytest.approx(0.10) and m["excess_vs_spy"] == pytest.approx(m["return"] - 0.10)


def test_virtual_is_append_only_waits_for_data_and_ignores_the_past():
    days = weekday_sessions(date(2026, 7, 1), date(2026, 12, 31))
    cal = pd.DatetimeIndex(days)
    start = date(2026, 10, 30)
    full = _flat_bars([d for d in days if d <= date(2026, 11, 6)])
    spec, vcfg = _vcfg(start)
    led, _ = update_ledger(spec, new_ledger(spec, vcfg, start), FakeData(full), cal, date(2026, 11, 4))
    assert led["last_decision_date"] == "2026-11-04" and led["decisions"][0]["decision_date"] == str(start)
    frozen = copy.deepcopy(led["decisions"])
    # later data revisions never rewrite recorded decisions
    revised = {s: df * 1.5 for s, df in full.items()}
    led2, _ = update_ledger(spec, led, FakeData(revised), cal, date(2026, 11, 6))
    assert led2["decisions"][: len(frozen)] == frozen and led2["last_decision_date"] == "2026-11-06"
    # missing input on t → stop there and wait (no fabricated decision)
    gap = {s: df.drop(pd.Timestamp("2026-11-05")) for s, df in full.items()}
    led3, _ = update_ledger(spec, led, FakeData(gap), cal, date(2026, 11, 6))
    assert led3["waiting"]["decision_date"] == "2026-11-05" and led3["last_decision_date"] == "2026-11-04"
    # nothing before the configured start is simulated
    assert all(d["decision_date"] >= str(start) for d in led2["decisions"])


def test_virtual_max_missing_tolerates_a_dead_symbol_but_never_spy():
    """FWD-AI-2 wide universes: up to `max_missing` symbols without a bar are left out (and logged); SPY never."""
    days = weekday_sessions(date(2026, 7, 1), date(2026, 12, 31))
    cal = pd.DatetimeIndex(days)
    start, end = date(2026, 10, 30), date(2026, 11, 4)
    bars = _flat_bars([d for d in days if d <= end])            # SPY + BIL only: "DEAD" has no bars at all
    strict = VirtualSpec(name="t", strategy="test_all_spy", symbols=["SPY", "BIL", "DEAD"], lookback=60)
    vcfg = VirtualConfig(start=start, strategies={"t": strict}, slippage_bps=5.0)
    led, _ = update_ledger(strict, new_ledger(strict, vcfg, start), FakeData(bars), cal, end)
    assert led["waiting"]["missing"] == ["DEAD"] and not led["decisions"]
    loose = VirtualSpec(name="t", strategy="test_all_spy", symbols=["SPY", "BIL", "DEAD"], lookback=60,
                        max_missing=1)
    led, res = update_ledger(loose, new_ledger(loose, vcfg, start), FakeData(bars), cal, end)
    assert led["waiting"] is None and led["last_decision_date"] == str(end)
    assert led["decisions"][0]["missing"] == ["DEAD"] and res["metrics"]["days"] == 3
    no_spy = {s: df for s, df in bars.items() if s != "SPY"}
    led, _ = update_ledger(loose, new_ledger(loose, vcfg, start), FakeData(no_spy), cal, end)
    assert "SPY" in led["waiting"]["missing"]


def test_virtual_monthly_strategy_trades_only_on_decision_days():
    days = weekday_sessions(date(2026, 7, 1), date(2027, 1, 29))
    cal = pd.DatetimeIndex(days)
    start = date(2026, 11, 2)
    bars = _flat_bars([d for d in days if d <= date(2026, 12, 4)])
    spec, vcfg = _vcfg(start)
    led, _ = update_ledger(spec, new_ledger(spec, vcfg, start), FakeData(bars), cal, date(2026, 12, 4))
    reasons = [(x["decision_date"], x["reason"]) for x in led["decisions"]]
    assert reasons == [("2026-11-02", "bootstrap"), ("2026-11-30", "rebalance_day")]


def test_virtual_tolerates_skipped_days_ledger_catches_up_identically():
    """Budget AMBER runs the virtual job every 2nd weekday: a ledger updated with gaps must end up identical
    (decisions, equity) to one updated every day, including across a month-end decision day."""
    days = weekday_sessions(date(2026, 7, 1), date(2027, 1, 29))
    cal = pd.DatetimeIndex(days)
    start, end = date(2026, 11, 2), date(2026, 12, 4)
    path = {d: (100.0 + i * 0.3, 100.5 + i * 0.3) for i, d in enumerate(d for d in days if start <= d <= end)}
    data = FakeData(_flat_bars([d for d in days if d <= end], path))
    spec, vcfg = _vcfg(start)
    run_days = [d for d in days if start <= d <= end]
    daily = new_ledger(spec, vcfg, start)
    for d in run_days:
        daily, res_daily = update_ledger(spec, daily, data, cal, d)
    gappy = new_ledger(spec, vcfg, start)
    for d in run_days[::2] + [end]:                       # every 2nd weekday, then the last day
        gappy, res_gappy = update_ledger(spec, gappy, data, cal, d)
    jump = new_ledger(spec, vcfg, start)
    jump, res_jump = update_ledger(spec, jump, data, cal, end)  # one run after a long gap
    for led, res in ((gappy, res_gappy), (jump, res_jump)):
        assert led["decisions"] == daily["decisions"] and led["last_decision_date"] == str(end)
        pd.testing.assert_series_equal(res["equity"]["equity"], res_daily["equity"]["equity"])
    assert [x["reason"] for x in daily["decisions"]] == ["bootstrap", "rebalance_day"]   # Nov 30 month-end


def test_virtual_inputs_are_signals_not_holdings():
    days = weekday_sessions(date(2026, 7, 1), date(2026, 12, 31))
    cal = pd.DatetimeIndex(days)
    start = date(2026, 10, 30)
    bars = _flat_bars([d for d in days if d <= date(2026, 11, 3)])
    spec, vcfg = _vcfg(start, inputs=["VIX"])
    seen = []

    def vix(name, s, e):
        seen.append(name)
        idx = pd.DatetimeIndex([d for d in days if d <= e])
        return pd.DataFrame({"open": 20.0, "high": 20.0, "low": 20.0, "close": 20.0, "volume": 0.0}, index=idx)

    led, _ = update_ledger(spec, new_ledger(spec, vcfg, start), FakeData(bars), cal, date(2026, 11, 3), inputs=vix)
    assert seen == ["VIX"] and all("VIX" not in d["weights"] for d in led["decisions"])
    with pytest.raises(RuntimeError, match="provider"):
        update_ledger(spec, new_ledger(spec, vcfg, start), FakeData(bars), cal, date(2026, 11, 3))


def test_virtual_run_all_writes_files_and_is_idempotent(tmp_path):
    days = weekday_sessions(date(2026, 7, 1), date(2026, 12, 31))
    cal = pd.DatetimeIndex(days)
    start, through = date(2026, 10, 30), date(2026, 11, 4)
    data = FakeData(_flat_bars([d for d in days if d <= through]))
    spec, vcfg = _vcfg(start)
    vcfg = replace(vcfg, skipped={"b1_gold": "not implemented"})
    res = run_all(vcfg, tmp_path, data, cal, through, log=lambda _m: None)
    assert "error" not in res["t"], res["t"].get("traceback")
    for p in ("state/virtual/t.json", "reports/virtual/t/latest.md", "reports/virtual/t/equity.csv",
              "reports/virtual/leaderboard.md", "reports/virtual/leaderboard.json"):
        assert (tmp_path / p).exists(), p
    assert "b1_gold" in (tmp_path / "reports/virtual/leaderboard.md").read_text()
    n_calls = len(data.calls)
    again = run_all(vcfg, tmp_path, data, cal, through, log=lambda _m: None)
    assert again["t"]["unchanged"] and len(data.calls) == n_calls          # no data fetched, nothing rewritten
    led = load_ledger(tmp_path / "state/virtual/t.json", spec, vcfg)
    assert led["through"] == str(through)


def test_forward_bench_entries_are_frozen_and_start_at_the_november_close():
    v = load_slots().virtual
    for name, (strategy, symbols, lookback) in BENCH_FWD.items():
        e = v.strategies[name]
        assert (e.strategy, e.symbols, e.lookback, e.params) == (strategy, symbols, lookback, {"cash_symbol": "BIL"})
        assert e.start == date(2026, 11, 30) and list(e.inputs) == [] and e.max_missing == 0
    _import_strategy_modules()
    frozen = {   # the prereg's frozen defaults: a change to any of them is a new version, not this test
        "qqq_voltarget": {"sigma_target": 0.16, "vol_window": 20, "band": 0.10, "symbol": "QQQ"},
        "spy_crash_only": {"v_hi": 0.25, "v_target": 0.20, "vol_window": 20, "band": 0.10},
        "gem_dual_mom": {"us_symbol": "SPY", "intl_symbol": "EFA", "bond_symbol": "AGG", "lookback": 252},
    }
    for strategy, want in frozen.items():
        p = get_signal_strategy(strategy)(cash_symbol="BIL").params
        assert {k: p[k] for k in p if k != "cash_symbol"} == pytest.approx(want)


def _random_bars(symbols, days, seed: int, vol: float = 0.02, shock_after: date | None = None):
    """Random-walk OHLCV (daily sd `vol`); after `shock_after` every path continues differently."""
    idx = pd.DatetimeIndex(days)
    out = {}
    for i, s in enumerate(symbols):
        rng = np.random.default_rng(seed + i)
        r = rng.normal(0.0004 * (i - 1), vol if s != "BIL" else 0.0001, len(idx))
        if shock_after is not None:
            late = idx > pd.Timestamp(shock_after)
            r[late] = np.random.default_rng(seed + 100 + i).normal(-0.003, 3 * vol, int(late.sum()))
        close = pd.Series(100.0 * np.cumprod(1 + r), index=idx)
        opn = close.shift(1).fillna(100.0)
        out[s] = pd.DataFrame({"open": opn, "high": np.maximum(opn, close), "low": np.minimum(opn, close),
                               "close": close, "volume": 1e6})
    return out


@pytest.mark.parametrize("name", sorted(BENCH_FWD))
def test_forward_bench_runs_in_the_virtual_runner_offline_and_decides_causally(name):
    vcfg = load_slots().virtual
    spec = vcfg.strategies[name]
    days = weekday_sessions(date(2025, 1, 1), date(2027, 2, 26))
    cal = pd.DatetimeIndex(days)
    start, mid, end = date(2026, 11, 30), date(2026, 12, 15), date(2027, 1, 29)
    syms = sorted(set(spec.symbols) | {"SPY"})
    led0 = new_ledger(spec, vcfg, spec.start)
    full = FakeData(_random_bars(syms, [d for d in days if d <= end], seed=7))
    led, res = update_ledger(spec, led0, full, cal, end)
    assert led["waiting"] is None and led["last_decision_date"] == str(end)
    decs = led["decisions"]
    assert (decs[0]["decision_date"], decs[0]["fill_date"], decs[0]["reason"]) == (str(start), "2026-12-01",
                                                                                    "bootstrap")
    for d in decs:                                          # long-only, no leverage, only its own symbols
        w = d["weights"]
        assert d["decision_date"] >= str(start) and set(w) <= set(spec.symbols)
        assert all(np.isfinite(x) and x >= -1e-12 for x in w.values()) and sum(w.values()) <= 1 + 1e-9
    if name == "bench_gem_dual_mom":                        # monthly: trades only at month-end closes, one asset
        assert [d["decision_date"] for d in decs] == ["2026-11-30", "2026-12-31", "2027-01-29"]
        assert all(sum(1 for x in d["weights"].values() if x > 0) == 1 for d in decs)
    assert res["metrics"]["days"] > 0 and np.isfinite(res["equity"]["equity"]).all()
    # causality: other prices after `mid` change no decision made at or before `mid`
    upto = [d for d in decs if d["decision_date"] <= str(mid)]
    shocked = FakeData(_random_bars(syms, [d for d in days if d <= end], seed=7, shock_after=mid))
    led_s, _ = update_ledger(spec, led0, shocked, cal, end)
    assert [d for d in led_s["decisions"] if d["decision_date"] <= str(mid)] == upto
    led_t, _ = update_ledger(spec, led0, FakeData(_random_bars(syms, [d for d in days if d <= mid], seed=7)), cal, mid)
    assert led_t["decisions"] == upto


def test_metrics_drawdown_and_sharpe_need_enough_days():
    idx = pd.bdate_range("2026-11-02", periods=5)
    f = pd.DataFrame({"equity": [100, 110, 99, 105, 120.0], "spy_close": [1, 1, 1, 1, 1.1]}, index=idx)
    m = metrics(f)
    assert m["max_drawdown"] == pytest.approx(99 / 110 - 1) and m["sharpe"] is None
    assert m["return"] == pytest.approx(0.2) and m["excess_vs_spy"] == pytest.approx(0.1)


# ====================================================================== combined monitor
def test_combined_health_takes_the_worst_slot_and_flags_missing_monitors(tmp_path):
    cfg = load_slots()
    d = date(2026, 11, 6)
    (tmp_path / "health").mkdir()
    (tmp_path / "health" / "slot1.json").write_text(json.dumps(
        {"day": str(d), "health": "green", "tier": "OK", "open_alerts": []}))
    (tmp_path / "health" / "slot2.json").write_text(json.dumps(
        {"day": str(d), "health": "red", "tier": "HALT_SAFE", "open_alerts": ["missed_run"],
         "open_alerts_detail": [{"id": "missed_run", "tier": "HALT_SAFE"}]}))
    h = build_health(tmp_path, cfg, d)
    assert h["tier"] == "HALT_SAFE" and h["health"] == "red"
    assert h["slots"]["slot3"]["monitor_missing"] and h["slots"]["slot3"]["tier"] == "LOG"
    assert "slot2:missed_run" in h["open_alerts"] and "slot3:monitor_missing" in h["open_alerts"]
    assert h["open_alerts_detail"][0]["slot"] == "slot2"


def test_combined_weekly_ranks_and_explains_in_plain_english(tmp_path):
    cfg = load_slots()
    d = date(2026, 11, 6)
    for s in cfg.slots:
        (tmp_path / "health").mkdir(exist_ok=True)
        (tmp_path / "health" / f"{s}.json").write_text(json.dumps(
            {"day": str(d), "health": "green", "tier": "OK", "open_alerts": []}))
    (tmp_path / "reports" / "weekly" / "slot1").mkdir(parents=True)
    (tmp_path / "reports" / "weekly" / "slot1" / f"{d}.md").write_text("# Weekly bot report\n\n## How did it do?\nok\n")
    vdir = tmp_path / "reports" / "virtual"
    vdir.mkdir(parents=True)
    (vdir / "leaderboard.json").write_text(json.dumps({"through": "2026-11-05", "start": "2026-10-30", "rows": [
        {"name": "etf_trend_sleeve", "start": "2026-10-30", "days": 4, "return": 0.02, "spy_return": 0.01,
         "excess_vs_spy": 0.01, "max_drawdown": -0.01},
        {"name": "spy_vixtarget", "start": "2026-10-30", "days": 4, "return": 0.0, "spy_return": 0.01,
         "excess_vs_spy": -0.01, "max_drawdown": -0.02}], "skipped": {"b1_gold": "not implemented"}}))
    out = run_combined(tmp_path, cfg, d, weekly="auto")                   # 2026-11-06 is a Friday
    text = out["weekly"]
    assert (tmp_path / "health.json").exists() and (tmp_path / "reports" / "weekly" / f"{d}.md").exists()
    assert "Doing best so far: `etf_trend_sleeve`" in text and "far too short" in text
    assert "### How did it do?" in text and "b1_gold" in text
    assert [r["name"] for r in out["health"]["leaderboard"]] == ["etf_trend_sleeve", "spy_vixtarget"]


# ====================================================================== workflows
def _wf(name: str) -> dict:
    return yaml.safe_load((WORKFLOWS / name).read_text())


@pytest.mark.parametrize("name", sorted(p.name for p in WORKFLOWS.glob("*.yml")))
def test_commit_steps_add_one_path_at_a_time(name):
    """`git add -A a b c` stages NOTHING if any one path doesn't exist ("pathspec did not match"), and the
    workflows hide that with `2>/dev/null || true`: the job then reports "nothing to commit" and the run's
    state is silently lost. Seen on paper-reports 2026-11-01: monitor.yml's slot7 add listed
    reports/weekly/slot7 (Fridays only), so health/slot7.json was never committed; paper-trade.yml's add
    lists `alerts`, which exists only while some alert file does. Every add must name exactly one path."""
    import re
    import shlex
    bad = []
    for i, line in enumerate((WORKFLOWS / name).read_text().splitlines(), 1):
        if line.lstrip().startswith("#"):
            continue
        m = re.search(r"\bgit add -A (.*?)(?:2>|\|\||;|#|$)", line)
        if m and len(shlex.split(m.group(1))) != 1:
            bad.append(f"{name}:{i}: {line.strip()}")
    assert not bad, "\n".join(bad)


def slot_steps(job: dict) -> list[dict]:
    """The per-slot steps of a merged job (monitor.yml `slots`, release.yml `dryrun`): every step with a SLOT env."""
    return [s for s in job["steps"] if "SLOT" in (s.get("env") or {})]


def test_monitor_slots_job_has_one_step_per_slot_with_only_its_own_keys():
    """monitor.yml (2026-11-18): the 9 per-slot jobs are steps of ONE job. Key isolation per step: each slot step's
    env holds exactly its own slot's two secrets (config/paper_slots.yml), nothing job-wide; every slot step runs
    the same script and has `!cancelled()`, so one slot's failure never skips another."""
    wf = _wf("monitor.yml")
    job = wf["jobs"]["slots"]
    cfg = load_slots()
    assert "strategy" not in job and "secrets" not in yaml.safe_dump(job.get("env") or {})
    steps = slot_steps(job)
    trading = [s for s in steps if "SLOT_KEY" in s["env"]]
    labs = [s for s in steps if "SLOT_KEY" not in s["env"]]
    assert [(s["env"]["SLOT"], s["env"]["KEY_ENV"], s["env"]["SECRET_ENV"]) for s in trading] == [
        (c.name, c.key_env, c.secret_env) for c in cfg.trading_slots().values()]
    assert [s["env"]["SLOT"] for s in labs] == list(cfg.lab_slots())
    for s in trading:
        c = cfg.slot(s["env"]["SLOT"])
        assert s["env"]["SLOT_KEY"] == f"${{{{ secrets.{c.key_env} }}}}"
        assert s["env"]["SLOT_SECRET"] == f"${{{{ secrets.{c.secret_env} }}}}"
        assert set(s["env"]) == {"SLOT", "KEY_ENV", "SECRET_ENV", "SLOT_KEY", "SLOT_SECRET"}
    for s in labs:
        c = cfg.slot(s["env"]["SLOT"])
        assert s["env"] == {"SLOT": c.name, c.key_env: f"${{{{ secrets.{c.key_env} }}}}",
                            c.secret_env: f"${{{{ secrets.{c.secret_env} }}}}"}
    for group in (trading, labs):                          # one script per kind, only the env differs
        assert len({s["run"] for s in group}) == 1
    keyless = [s for s in job["steps"] if s not in steps]
    assert "secrets" not in yaml.safe_dump(keyless)        # setup steps never see a key
    for s in steps:
        assert s["if"] == "${{ !cancelled() }}" and s.get("continue-on-error") is None, s["name"]
        assert s["timeout-minutes"] < job["timeout-minutes"]
        assert s["id"] == s["env"]["SLOT"]
        # its own fresh paper-reports worktree and temp dir: nothing of one slot's run reaches the next slot
        assert 'T="$RUNNER_TEMP/$SLOT"; W="$T/out"' in s["run"]
        assert 'worktree add -q -B "paper-reports-$SLOT" "$W" origin/paper-reports' in s["run"]
        assert '"$GITHUB_WORKSPACE/scripts/push_paper_reports.sh"' in s["run"]
        assert "set +e" in s["run"] and 'exit "$mrc"' in s["run"]   # the push runs even after a monitor failure
    run = trading[0]["run"]
    assert run.index('-z "$SLOT_KEY"') < run.index("worktree add") < run.index("python -m")   # no keys: nothing runs
    assert 'env "$KEY_ENV=$SLOT_KEY" "$SECRET_ENV=$SLOT_SECRET"' in run and '--slot "$SLOT"' in run
    assert "timeout 900 " in run and '[ "$rc" = 124 ]' in run          # a dry-run timeout = not run (no DEGRADE)
    assert run.index("python -m alpha_bot.monitor") < run.index("push_paper_reports")
    # a stock slot's own cache entry first (as its matrix job had); the rest share the newest
    stock = [c.name for c in cfg.slots.values() if c.fundamentals]
    restores = [s for s in job["steps"] if str(s.get("uses", "")).startswith("actions/cache/restore")]
    assert [r["with"]["restore-keys"].splitlines()[0] for r in restores] == \
        [f"live-${{{{ steps.month.outputs.ym }}}}-{n}-" for n in stock] + ["live-${{ steps.month.outputs.ym }}-"]
    assert all(r["with"]["key"] == "live-none" for r in restores)     # read-only: never saved by the monitor
    assert not any(str(s.get("uses", "")).startswith("actions/cache/save") for s in job["steps"])
    assert wf["env"]["TRADING_MODE"] == "paper"


@pytest.mark.parametrize("name", ["paper-trade.yml"])
def test_workflow_yaml_parses_and_matrix_matches_config(name):
    wf = _wf(name)
    assert wf["name"] and True in wf or "on" in wf                      # PyYAML reads `on:` as True
    job = wf["jobs"]["paper"]
    mx = job["strategy"]["matrix"]["include"]
    assert job["strategy"]["fail-fast"] is False
    cfg = load_slots()
    assert [(m["slot"], m["key_env"], m["secret_env"]) for m in mx] == [
        (s.name, s.key_env, s.secret_env) for s in cfg.trading_slots().values()
        if s.name not in WORKFLOW_PENDING or s.name in {m["slot"] for m in mx}]   # the lab slots are workflow-only
    assert all(m["slot"] not in cfg.lab_slots() for m in mx)
    env = job["env"]
    assert env["SLOT_KEY"] == "${{ secrets[matrix.key_env] }}"
    assert env["SLOT_SECRET"] == "${{ secrets[matrix.secret_env] }}"
    text = (WORKFLOWS / name).read_text()
    assert "secrets.ALPACA_PAPER2" not in text and "secrets.ALPACA_PAPER3" not in text   # no static cross-slot keys
    assert wf["env"]["TRADING_MODE"] == "paper"
    run_steps = " ".join(s.get("run", "") for s in job["steps"])
    assert '--slot "$SLOT"' in run_steps and 'env "$KEY_ENV=$SLOT_KEY" "$SECRET_ENV=$SLOT_SECRET"' in run_steps
    assert 'scripts/push_paper_reports.sh"' in run_steps      # the drilled push loop (tests/test_chaos_push.py)


def test_paper_workflow_has_per_slot_concurrency_and_a_virtual_job():
    wf = _wf("paper-trade.yml")
    assert wf["jobs"]["paper"]["concurrency"]["group"] == "paper-trade-${{ matrix.slot }}"
    v = wf["jobs"]["virtual"]
    assert v["needs"] == ["gate", "paper"] and "always()" in v["if"] and "needs.gate.outputs.run != 'false'" in v["if"]
    assert any("alpha_bot.execution.virtual --all" in s.get("run", "") for s in v["steps"])
    assert "--execute" in " ".join(s.get("run", "") for s in wf["jobs"]["paper"]["steps"])
    assert "--execute" not in " ".join(s.get("run", "") for s in v["steps"])


def test_prewarm_job_is_dry_run_only_for_stock_slots_and_always_saves_the_cache():
    wf = _wf("paper-trade.yml")
    pw = wf["jobs"]["prewarm"]
    cfg = load_slots()
    stock = [(s.name, s.key_env, s.secret_env) for s in cfg.slots.values() if s.fundamentals]
    assert [(m["slot"], m["key_env"], m["secret_env"]) for m in pw["strategy"]["matrix"]["include"]] == stock
    runs = " ".join(s.get("run", "") for s in pw["steps"])
    assert "--dry-run" in runs and "--execute" not in runs and "git push" not in runs
    assert pw["env"]["SLOT_KEY"] == "${{ secrets[matrix.key_env] }}"
    # 2026-11-18: no cron (it fired ~13:00 UTC on top of the morning run); dispatched at night (ops/cloud_dispatch.py)
    assert not any("30 5" in c["cron"] for c in wf[True]["schedule"]) and "inputs.prewarm" in pw["if"]
    for jid in ("paper", "virtual", "gate"):                 # a prewarm dispatch never trades or runs the others
        assert "!inputs.prewarm" in wf["jobs"][jid]["if"]
    night = pw["steps"][0]
    assert night["id"] == "night" and "TZ=America/New_York" in night["run"] and '"$FORCE" != "true"' in night["run"]
    assert '-ge 6 ] && [ "$h" -lt 12 ]' in night["run"]     # never in the pre-/post-open windows (same group)
    for s in pw["steps"][1:]:
        assert "steps.night.outputs.run == 'true'" in s.get("if", "") or "steps.budget.outputs.run" in s.get("if", "")
    for job in (wf["jobs"]["paper"], pw):
        save = [s for s in job["steps"] if s.get("uses", "").startswith("actions/cache/save")]
        assert save and "always()" in save[0]["if"]
        eng = [s for s in job["steps"] if "alpha_bot.execution.live" in s.get("run", "")]
        assert eng and eng[0]["timeout-minutes"] < job["timeout-minutes"]


def test_monitor_workflow_combines_after_slots():
    wf = _wf("monitor.yml")
    # `live` (2026-12-27): the real-money account's monitor, keyless, a no-op without config/live.json
    assert set(wf["jobs"]) == {"selftest", "slots", "live", "combined"}
    comb = wf["jobs"]["combined"]
    assert comb["needs"] == ["selftest", "slots", "live"] and "always()" in comb["if"]
    # since 2026-11-18 (slot4's lab monitor moved to `slots`) the budget / combined / external-data archive steps
    # share no job with a monitor's keys; the only key is slot4's own pair renamed for the data reader, in the G10
    # options archive step and the FWD-EVENTS event-log step (2026-11-24) only (tests/test_security.py)
    assert "env" not in comb
    keyed = [s for s in comb["steps"]               # broker / data keys (the guard's read-only GitHub token aside)
             if "secrets." in str({k: v for k, v in s.get("env", {}).items() if k != "ACCOUNT_ACTIONS_TOKEN"})]
    assert len(keyed) == 2 and all(k["env"] == {"ALPACA_DATA_API_KEY": "${{ secrets.ALPACA_PAPER4_API_KEY }}",
                                                "ALPACA_DATA_SECRET_KEY": "${{ secrets.ALPACA_PAPER4_SECRET_KEY }}"}
                                   for k in keyed)
    assert "alpha_bot.data.forward_archive run" in keyed[0]["run"] and "--sources options" in keyed[0]["run"]
    assert "alpha_bot.research.event_log run" in keyed[1]["run"]
    runs = [s.get("run", "") for s in comb["steps"]]
    i_bud = next(i for i, r in enumerate(runs) if "alpha_bot.ops.budget refresh" in r)
    i_comb = next(i for i, r in enumerate(runs) if "alpha_bot.monitor.combined" in r)
    assert i_bud < i_comb                              # combined reads the fresh budget summary
    assert comb["steps"][i_bud].get("continue-on-error") is True and "always()" in comb["steps"][i_comb]["if"]
    labs = [s for s in wf["jobs"]["slots"]["steps"] if "alpha_bot.execution.daylab monitor" in s.get("run", "")]
    assert [s["env"]["SLOT"] for s in labs] == ["slot4", "slot7"]
    assert '--slot "$SLOT" --root "$W"' in labs[0]["run"]
    assert wf["jobs"]["slots"]["needs"] == "selftest"
    assert "--execute" not in (WORKFLOWS / "monitor.yml").read_text()


def test_slot_without_keys_or_start_is_not_started_and_green(tmp_path):
    from alpha_bot.monitor.combined import slot_summary
    cfg = load_slots()
    s5 = cfg.slots["slot5"]
    out = slot_summary(tmp_path, replace(s5, since=None), date(2026, 11, 3))
    assert out["not_started"] and out["tier"] == "OK" and out["open_alerts"] == []
    # once it has a start date in the past and no monitor result, it is "monitor_missing" like the others
    out = slot_summary(tmp_path, replace(s5, since=date(2026, 11, 2)), date(2026, 11, 3))
    assert out.get("monitor_missing") and "monitor_missing" in out["open_alerts"]


@pytest.mark.parametrize("name, job", [("paper-trade.yml", "paper")])   # monitor.yml: the per-step check above
def test_workflows_skip_a_slot_whose_keys_are_missing(name, job):
    steps = _wf(name)["jobs"][job]["steps"]
    gate = steps[0]
    assert '-z "$SLOT_KEY"' in gate["run"] and '-z "$SLOT_SECRET"' in gate["run"] and "run=false" in gate["run"]
    gid = gate["id"]
    for s in steps[1:]:
        assert f"steps.{gid}.outputs.run == 'true'" in str(s.get("if", "")), s.get("name", s.get("uses"))


# ====================================================================== control slot (slot9)
def _paper_slot(root: Path, slot: str, strategy: str, equity: dict[str, float], perf: dict) -> None:
    (root / "state" / slot).mkdir(parents=True, exist_ok=True)
    (root / "state" / slot / f"{strategy}.json").write_text(json.dumps({"equity_log": equity}))
    (root / "reports" / slot).mkdir(parents=True, exist_ok=True)
    last = sorted(equity)[-1]
    (root / "reports" / slot / f"{last}.json").write_text(json.dumps(
        {"mode": "execute", "strategy": strategy, "fill_date": last, "performance": perf}))


def test_vs_control_column_and_control_tracking(tmp_path):
    cfg = load_slots()
    d = date(2026, 11, 6)
    (tmp_path / "health").mkdir()
    for s in cfg.slots:
        (tmp_path / "health" / f"{s}.json").write_text(json.dumps(
            {"day": str(d), "health": "green", "tier": "OK", "open_alerts": []}))
    days = ["2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05"]
    # control: 100 → 102 (+2%); SPY price +2.1%, total return +2.2% over the same sessions
    _paper_slot(tmp_path, "slot9", "buy_and_hold", dict(zip(days, [100.0, 101.0, 101.5, 102.0], strict=True)),
                {"start_session": days[0], "paper_return": 0.02, "spy_return": 0.021, "spy_total_return": 0.022})
    # slot8 started a day later: compared with the control only on the shared days
    _paper_slot(tmp_path, "slot8", "core_portfolio", dict(zip(days[1:], [200.0, 201.0, 206.0], strict=True)),
                {"start_session": days[1], "paper_return": 0.03, "spy_return": 0.01})
    out = run_combined(tmp_path, cfg, d, weekly="force", write=False)
    h = out["health"]
    p8 = h["slots"]["slot8"]["performance"]
    assert p8["vs_control"] == pytest.approx(206 / 200 - 102 / 101) and p8["vs_control_days"] == 2
    assert p8["vs_control_since"] == "2026-11-03"
    assert h["slots"]["slot9"]["performance"]["vs_control"] == 0.0
    assert h["slots"]["slot1"]["performance"].get("vs_control") is None          # no equity log yet
    assert "vs_control" not in h["slots"]["slot4"]["performance"]                 # labs aren't compared
    c = h["control"]
    assert c["slot"] == "slot9" and c["noise_vs_price"] == pytest.approx(-0.001)
    assert c["gap_vs_total_return"] == pytest.approx(-0.002) and c["dividends_missed"] == pytest.approx(0.001)
    row = next(r for r in h["leaderboard"] if r["where"].startswith("paper slot8"))
    assert row["vs_control"] == pytest.approx(p8["vs_control"])
    assert all(r["vs_control"] is None for r in h["leaderboard"] if r["kind"] == "virtual")
    text = out["weekly"]
    assert "| vs control |" in text and "How noisy are paper fills? (control account)" in text
    assert "Paper-execution noise (control minus SPY's price move): **-0.10%**" in text
    assert "control: buy-and-hold SPY (paper account 9" in text


def test_live_report_has_spy_total_return(world, tmp_path):  # noqa: F811
    sim = _SlotSim(world, tmp_path, "slot9")
    sim.run(date(2026, 11, 2))
    sim.trade_day(date(2026, 11, 2))
    rep = sim.run(date(2026, 11, 3))
    perf = rep["performance"]
    assert "spy_total_return" in perf and perf["spy_return"] is not None
    assert any(c[0] == "bars" and c[1] == ("SPY",) and c[4] == "all" for c in sim.data.calls)
