"""Self-test classification for the monitor (pre-flight 2026-11-02, M3).

The monitor's offline pytest guards the code the paper slots trade with. A failure there is a reason to stop
submitting orders (DEGRADE) only when the failing test covers the trading path; a broken research or
Mac-fallback test says nothing about whether tomorrow's orders are right, so it is LOG (``selftest_tests_other``).

**Trading-critical test set** (`TRADING_CRITICAL`, explicit; a test elsewhere never DEGRADEs):
  - ``execution/``: the live engine, rebalance planner, order policy, broker adapters, slots, day lab;
  - ``risk/``: the risk manager and core order types;
  - ``data/live*``: the live input loaders (prices, universes, Form 4);
  - the monitor's alert tiers, flags and run (what holds or releases trading).
`REVIEWED_NON_CRITICAL` lists the test files that import those modules but test something else (backtests,
research, the fallback, the budget guard, the release pipeline); `tests/test_monitor.py` checks
that every test file importing a trading module is in exactly one of the two lists, so a new test can't drift
out unclassified.

Unknown failures (pytest exited non-zero but no ``FAILED``/``ERROR`` node ids were passed: a crash, a
collection error with no id) stay DEGRADE: they can't be shown to be harmless. One exception (2026-12-20): exit
124, the runner's timeout, is "did not finish", not a failure: LOG ``selftest_incomplete``, no hold (monitor/run.py).
"""
from __future__ import annotations

import re
from collections.abc import Iterable

TRADING_CRITICAL: frozenset[str] = frozenset({
    # execution/
    "tests/test_execution.py", "tests/test_execution_collar.py", "tests/test_bp_clip.py",
    "tests/test_engine_budget_parity.py", "tests/test_postopen.py",
    "tests/test_postopen_paper_opg.py",   # the post-open pass on paper's expiring OPG limits (2026-11-03)
    "tests/test_postopen_sell_only.py",   # the sell-only pass of a kill-switch flatten / raise_cash (2026-11-03)
    "tests/test_postopen_spread_guard.py",   # the post-open spread guard on wide IEX quotes (2026-11-03)
    "tests/test_preopen_price_time.py",   # pre-open sizing at one price time, the decision close (2026-11-18)
    "tests/test_orders_policy.py", "tests/test_order_path_gaps.py", "tests/test_small_account.py",
    "tests/test_slots.py", "tests/test_daylab.py", "tests/test_daylab_gaps.py", "tests/test_daylab_monday.py",
    "tests/test_daylab_multinight.py", "tests/test_daylab_gate_monday.py",   # engine runs.log/state through the gate
    "tests/test_daylab_close_style.py",   # paper late day-limit entries instead of CLS (2026-11-03)
    "tests/test_smallmid_live.py",
    "tests/test_month_start.py",
    "tests/test_strategy_switch.py",    # a slot's strategy switch: turnover case + its evidence (2026-11-29)
    "tests/test_small_account_fidelity.py",   # the live minimum trade scaled to the account (2026-12-28)
    "tests/test_scaling_g5_live.py",   # GO_LIVE G5 runs the live engine's own config (2026-12-28)
    "tests/test_live_shadow_topup.py",   # the shadow simulator models the live cash policy (2026-12-28)
    "tests/test_execution_robustness.py",   # get_orders paging, fail-closed account pin, sector LOG check
    "tests/test_submit_pacing.py",      # rate-limit pacing, 429 backoff, mid-loop OPG cutoff (FakeBroker api mode)
    "tests/test_execution_telemetry.py",   # telemetry: orders byte-identical on/off, never fails a run
    "tests/test_vehicles.py",           # vehicle map + the no-map golden (paper engine must be unchanged)
    "tests/test_corporate_actions.py",  # splits / dead positions / asset rejections on held symbols (2026-11-03)
    "tests/property/test_prop_execution.py", "tests/property/test_prop_slots.py",
    "tests/property/test_prop_postopen.py",   # morning legs → auction → post-open pass money invariants (2026-11-30)
    "tests/test_live_path.py",          # live-path drills + the paper golden (live hooks must be no-ops on paper)
    "tests/test_live_table_lock.py",    # lock L5: the go-live table / the named play-money exception
    "tests/test_live_rehearsal.py",     # the read-only live rehearsal (locks + engine dry run + live monitor)
    "tests/test_review_trading_path_2026_11.py",   # review 2026-11-30 (live caps, account check)
    "tests/property/test_prop_live.py",   # live locks / circuit breaker / hard caps (shared flags + engine class)
    # risk/ (+ core order types)
    "tests/test_foundation.py", "tests/property/test_prop_risk.py",
    # data/live*
    "tests/test_live_inputs.py", "tests/test_live_inputs_prices.py", "tests/test_form4_live.py",
    "tests/test_cache_format.py",       # the cache-format guard the live data layer runs on every open (M8)
    "tests/test_bar_guard.py",          # 23/5 daily-open fix flag in data/live (default off) + monitor guard
    # monitor tiers / flags / run
    "tests/test_monitor.py", "tests/test_chaos_monitor.py", "tests/test_monitor_cli.py",
    "tests/test_live_monitor.py",      # the LIVE account's monitor: HALT_SAFE / DEGRADE flags in state/live (Part G)
    "tests/test_session_verdict.py",   # LOG verdict "could the slot trade?" + the equity-log back-fill (engine state)
    "tests/property/test_prop_monitor.py",
    # merge review pins (execution + monitor interactions)
    "tests/test_review_merge_2026_11_01.py",
    # end-to-end paper-week rehearsal (engine + monitor + fake paper fills)
    "tests/test_rehearsal_fill_model.py", "tests/test_rehearsal_scenarios.py", "tests/test_rehearsal_week.py",
    "tests/test_rehearsal_monday.py",   # Mon 2026-11-02 in schedule order (morning, post-open, lab, monitor, Tue)
})

# import a trading module, but test research / backtests / ops tooling / reporting: failures are LOG
REVIEWED_NON_CRITICAL: frozenset[str] = frozenset({
    "tests/test_vix_fallback.py",   # the virtual (simulated) runner's VIX input source: never a paper order
    "tests/property/test_prop_engine.py", "tests/property/test_prop_fallback.py",
    "tests/replay/test_golden_replay.py", "tests/test_allocator.py", "tests/test_bands.py",
    "tests/test_budget.py", "tests/test_chaos_fallback.py", "tests/test_crosscheck.py",
    "tests/test_fwd0.py", "tests/test_forward_exam.py",
    "tests/test_forward_bench.py",  # FWD-BENCH evaluator on synthetic ledgers; loads the slots config only
    "tests/test_fwd_mf.py",  # FWD-MF virtual twin of SB-3 (no orders); loads slots + the virtual runner only
    "tests/test_fwd_ens.py",  # FWD-ENS virtual 1/3 mix of the exam books (no orders); slots + virtual runner only
    "tests/test_golive_plan.py",  # go-live decision table (read-only planning); imports live constants to compare
    "tests/test_fwd_lean.py",  # FWD-LEAN virtual twin of SB-3 (no orders); loads slots + the virtual runner only
    "tests/test_fwd_turn.py",  # FWD-TURN virtual core twin (no orders); loads slots + the virtual runner only
    "tests/test_tlh_swap.py",  # FWD-TLH virtual tax test (no orders); loads slots + the virtual runner only
    "tests/test_after_tax.py",  # after-tax measurement (read-only); virtual runner + slots on synthetic data
    "tests/replay/test_etf_ledger_golden.py",  # weights golden of the ETF ledgers/slots (like golden_replay)
    "tests/test_ai_tilt.py",   # FWD-AI-1 virtual strategies (no orders); uses the live adapter only to load them
    "tests/test_fallback.py", "tests/test_reliability_regressions.py", "tests/test_research_harness.py",
    "tests/test_fallback_dispatch.py",   # the Mac fallback's dispatch-first trigger (ops tooling, like test_fallback)
    "tests/test_cloud_dispatch.py",      # the same trigger from a cloud routine (ops/cloud_dispatch.py; no orders)
    "tests/test_fund_closure_watch.py",  # slot5 EDGAR early warning + its LOG alert (loads slots only; no orders)
    "tests/test_research_runner.py", "tests/test_riskfree.py", "tests/test_round4.py",
    "tests/test_release.py",   # release-pipeline wiring + git drills; the schema guard is in test_execution.py
    "tests/test_lease.py",     # per-slot paper-reports lease (ops/lease.py, M5; fail open): ops tooling, git drills
    "tests/test_precheck.py",  # keyless workflow gates (ops/precheck.py; fail open): ops tooling like the budget
    "tests/test_local_dryrun.py",   # the Mac practice-run tool (scripts/local_dryrun.py); never on the trading path
    "tests/test_ci_env_parity.py",  # the test harness itself (conftest strips the workflow env); no trading logic
    "tests/test_security.py",  # workflow/repo security invariants (one broker-error redaction check): release gate
    "tests/test_paper_adjust.py",   # paper-vs-live measurement (dividends, fees, splits, auction flags): no order path
    "tests/test_chaos_push.py",     # push-to-paper-reports drills; names trading modules only in a fake `python`
})

# a test file importing one of these is trading-relevant and must be classified in one of the two sets above
TRADING_IMPORT = re.compile(r"alpha_bot\.(execution|risk)\b|alpha_bot\.data\.live|alpha_bot\.monitor\.(tiers|run|flags)"
                            r"|from alpha_bot\.monitor import .*\b(tiers|run|flags)\b")

_NODE = re.compile(r"^(?:FAILED|ERROR)\s+(\S+)", re.M)


def parse_failed(text: str) -> list[str]:
    """Node ids from pytest's short summary (``FAILED tests/x.py::t - …`` / ``ERROR tests/x.py``), or a plain
    whitespace/comma-separated list of node ids (a workflow job output)."""
    ids = _NODE.findall(text)
    if ids:
        return ids
    return [t for t in re.split(r"[\s,]+", text.strip()) if t.startswith("tests/")]


def node_file(node_id: str) -> str:
    """``tests/x.py`` from ``tests/x.py::test_y[param]`` (or an absolute/checkout-prefixed path)."""
    f = node_id.split("::", 1)[0].strip()
    return "tests/" + f.split("tests/", 1)[1] if "tests/" in f else f


def is_trading_critical(node_id: str) -> bool:
    return node_file(node_id) in TRADING_CRITICAL


def split_failures(failed: Iterable[str]) -> tuple[list[str], list[str]]:
    """(trading-critical, other) failures."""
    crit, other = [], []
    for n in failed:
        (crit if is_trading_critical(n) else other).append(n)
    return crit, other
