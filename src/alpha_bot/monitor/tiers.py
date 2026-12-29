"""Alert tiers, alert lifecycle, and the files the maintenance agent reads.

Tiers (research/topics/practitioner-lessons.md → How professional quant funds work; the Knight Capital lesson: every
alert
changes the system's state automatically, nobody has to read it):

- ``HALT_SAFE``: freeze new orders, hold positions (flag file ``HALT_SAFE`` → the engine plans and
  checks but submits nothing). Health **red**.
- ``DEGRADE``: skip the rebalance and retry later (flag file ``DEGRADE``, same engine effect).
  Health **yellow**.
- ``LOG``: recorded in the alert files, health.json and the weekly digest; trading is unaffected.
  Health **yellow**.

Lifecycle: a failing check opens (or updates) the alert ``alerts/open/<id>.json``. Each later
monitor run *on a session day where the check was evaluated* and passed counts one clean check.
An alert resolves after ``CLEAR_AFTER[tier]`` consecutive clean checks (HALT_SAFE 2, DEGRADE 1,
LOG 1); its file moves to ``alerts/resolved/<id>-<resolved date>.json``. When no HALT_SAFE alert is
open the HALT_SAFE flag is removed (auto-resume), and likewise for DEGRADE. Checks that couldn't
be evaluated (no broker, holiday) neither fail nor count as clean.

Self-healing is operational only: nothing here changes a strategy, its params, or a threshold.
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from alpha_bot.monitor.flags import DEGRADE_FILE, HALT_FILE, remove_flag, write_flag

OK, LOG, DEGRADE, HALT_SAFE = "OK", "LOG", "DEGRADE", "HALT_SAFE"
RANK = {OK: 0, LOG: 1, DEGRADE: 2, HALT_SAFE: 3}
CLEAR_AFTER = {HALT_SAFE: 2, DEGRADE: 1, LOG: 1}
HEALTH = {OK: "green", LOG: "yellow", DEGRADE: "yellow", HALT_SAFE: "red"}
MONITOR_STATE_VERSION = 1
MAX_HISTORY = 120

# Reproduce commands use {strategy}, {symbols}, {day}. <paper-reports> = a checkout of that branch:
#   git worktree add ../paper-reports origin/paper-reports
_DRY = ("PYTHONPATH=src .venv/bin/python -m alpha_bot.execution.live --strategy {strategy} {symbols} --dry-run "
        "--state-dir /tmp/ab-state --report-dir /tmp/ab-reports   # after: cp -r <paper-reports>/state/paper "
        "/tmp/ab-state")
_MON = ("PYTHONPATH=src .venv/bin/python -m alpha_bot.monitor --root <paper-reports> --strategy {strategy} "
        "--today {day} --no-broker --dry-run")
CATALOG: dict[str, dict[str, str]] = {
    "missed_run": {"title": "The daily paper run did not happen",
                   "cause": "GitHub Actions did not start paper-trade.yml (outage, schedule disabled after 60 "
                            "days of repo inactivity, workflow edited/disabled) or the job died before writing "
                            "runs.log. Check the Actions run list for that date.",
                   "reproduce": "gh run list --workflow paper-trade.yml --limit 10 ; " + _MON},
    "late_run": {"title": "The paper run started outside the 06:00-09:25 ET order window",
                 "cause": "GitHub cron delay (both entries started too late), so no orders could be placed. "
                          "A RESYNC flag was set so the next run catches up.",
                 "reproduce": "gh run list --workflow paper-trade.yml --limit 10"},
    "session_not_traded": {"title": "The account could not trade on a trading day",
                           "cause": "No run, only runs outside the order window, a run made a no-op by the "
                                    "monitor's own HALT_SAFE / DEGRADE flag, a crash, a safeguard abort, a "
                                    "reconciliation halt or the kill switch; for a day lab, a missed morning, "
                                    "afternoon or close phase. The evidence says which, and what was due. LOG only: "
                                    "it never sets a hold (monitor/verdict.py); the cause has its own alert.",
                           "reproduce": "jq .monitor_hold <paper-reports>/reports/<slot>/{day}.json ; grep ^{day} "
                                        "<paper-reports>/reports/<slot>/runs.log ; " + _MON},
    "equity_log_gap": {"title": "A past trading day has no paper-equity row",
                       "cause": "The engine logs a session's closing equity on the NEXT session's run; that run "
                                "never happened inside the order window, or stopped first (abort, halt, crash). "
                                "The monitor fills the row from the next session's report or monitor file "
                                "(monitor/equity_log.py); this alert means neither recorded the broker's figure. "
                                "LOG only. Fill by hand from Alpaca's portfolio history if the day matters.",
                       "reproduce": "jq '.equity_log | keys' <paper-reports>/state/<slot>/{strategy}.json ; " + _MON},
    "reconciliation_halt": {"title": "Broker positions do not match what the bot expected",
                            "cause": "Unknown orders, stale open orders, or a position mismatch (manual trade, "
                                     "corporate action, partial fill not recorded). The engine retries daily and "
                                     "re-baselines after 3 identical mismatch days.",
                            "reproduce": _DRY},
    "safeguard_abort": {"title": "A safeguard stopped the run (no orders)",
                        "cause": "Data integrity (stale/missing SPY bars), invalid weights, turnover or order "
                                 "sanity. See the failed checks in the daily report.",
                        "reproduce": _DRY},
    "run_error": {"title": "The paper run crashed",
                  "cause": "An exception in the engine (see traceback in the daily report JSON). Broker/API "
                           "outages show up as BrokerError.",
                  "reproduce": _DRY},
    "engine_alerts": {"title": "The engine raised alerts during its run",
                      "cause": "Rejected/canceled orders, failed submissions, or reconciliation notes; the engine "
                               "repairs these itself on the following days.",
                      "reproduce": "cat <paper-reports>/reports/paper/alerts.log | tail -20"},
    "cash_overdraft": {"title": "Cash is slightly negative after the fills (≤ 2% of equity)",
                       "cause": "Buys filled above their budget (a market leg, or fills above the sizing price). "
                                "LOG only: the engine's next run is a sell-only raise_cash run (allowed under any "
                                "hold) that restores cash ≥ 0; the target trade then resumes as a repair. A larger "
                                "overdraft is equity_sanity HALT_SAFE.",
                       "reproduce": _MON},
    "bp_clipped": {"title": "Buys were cut to fit the account's buying power",
                   "cause": "Collared limit buys reserve buying power at their limit (prior close x (1 + collar)); at "
                            "max_margin_multiplier 1 an all-in plan doesn't fit. The engine clipped the buys; the "
                            "repair path buys the rest after the fills.",
                   "reproduce": "jq .bp_clipped <paper-reports>/reports/<slot>/{day}.json"},
    "postopen_missed": {"title": "The post-open part of today's trade never ran",
                        "cause": "The 09:42 ET dispatch (cloud or Mac) did not start, or the pass failed. Paper "
                                 "expires nearly every opening-auction order, so most of the trade was not done "
                                 "today; the next runs repair it (up to 3 times).",
                        "reproduce": "tail <paper-reports>/reports/<slot>/postopen.log ; " + _MON},
    "kill_switch": {"title": "The kill switch is active",
                    "cause": "Repo variable ALPHA_BOT_KILL_SWITCH or state/paper/KILL_SWITCH is set.",
                    "reproduce": "gh variable list ; ls <paper-reports>/state/paper"},
    "unfilled_orders": {"title": "Some of today's orders did not fully fill",
                        "cause": "Opening-auction rejection, fractional day leg not filled, or broker issue. The "
                                 "engine repairs incomplete rebalances on up to 3 following days.",
                        "reproduce": "PYTHONPATH=src .venv/bin/python -c \"from alpha_bot.execution.alpaca_broker "
                                     "import AlpacaBroker; b=AlpacaBroker(); print(b.get_orders(status='all'))\""},
    "stale_orders_canceled": {"title": "The monitor canceled leftover open orders after the close",
                              "cause": "Own orders still open after the close (should have expired). Canceled so "
                                       "tomorrow's reconciliation doesn't halt.",
                              "reproduce": _MON},
    "equity_sanity": {"title": "Account equity or cash looks impossible",
                      "cause": "Non-finite/non-positive equity, negative cash (leverage) or a daily equity move "
                               "the holdings can't explain: broker data error or an engine bug.",
                      "reproduce": _MON},
    "broker_unreachable": {"title": "The monitor could not reach the broker",
                           "cause": "Alpaca API outage, missing/expired paper keys in repo secrets, or network. "
                                    "Fill and equity checks were skipped.",
                           "reproduce": "PYTHONPATH=src .venv/bin/python scripts/check_connection.py"},
    "tracking_break": {"title": "Paper results jumped away from the simulator",
                       "cause": "The paper-vs-simulator cumulative gap moved more than the limit within 5 "
                                "sessions: missed/duplicated trade, bad fill, state/simulator bug.",
                       "reproduce": _DRY},
    "tracking_gap": {"title": "Paper results drift from the simulator",
                     "cause": "Cumulative gap or tracking error above the comfort bound: slippage, fractional "
                              "legs, cash buffer, or timing differences. Investigate before any live proposal.",
                     "reproduce": _DRY},
    "fill_slippage": {"title": "Fill prices are worse than the backtest assumes",
                      "cause": "Opening-auction fills worse than open + 5 bps, or day legs filling away from the "
                               "open.",
                      "reproduce": _MON},
    "turnover_mismatch": {"title": "Traded amount differs from the plan",
                          "cause": "Partial fills, rejections, or whole-share rounding.",
                          "reproduce": _MON},
    "cash_drag": {"title": "More idle cash than the strategy intends",
                  "cause": "Unfilled buys, rounding, or a held rebalance.",
                  "reproduce": _MON},
    "weight_drift": {"title": "Holdings drifted far from the target weights",
                     "cause": "Held/skipped rebalance, partial fills, or a large market move inside the band.",
                     "reproduce": _MON},
    "model_vol": {"title": "Realized volatility is far above the strategy's target",
                  "cause": "Model drift (vol estimate lagging a regime change) or wrong exposure. Model metrics "
                           "never halt trading; review at the quarterly review.",
                  "reproduce": _MON},
    "exposure_drift": {"title": "Exposure distribution differs from the backtest",
                       "cause": "Market regime outside the DEV sample or an exposure bug (KS test).",
                       "reproduce": _MON},
    "score_input_drift": {"title": "Strategy input distribution shifted (PSI)",
                          "cause": "Data-feed change or regime shift in score inputs.",
                          "reproduce": _MON},
    "data_crosscheck": {"title": "A held symbol's close disagrees with a second source (Yahoo)",
                        "cause": "Alpaca's SIP daily close or adjustment differs from Yahoo's by > 0.5% (bad or late "
                                 "print, a dividend/split one source applied and the other didn't), or one source "
                                 "has no bar for the day. LOG only: trading is unaffected. Persistent rows mean a "
                                 "loader defect (see research/results/data_crosscheck_2026-11.md).",
                        "reproduce": "cat <paper-reports>/reports/monitor/<slot>/crosscheck.csv | tail -20"},
    "daily_bar_23x5": {"title": "A daily bar's open disagrees with the trade-tape open (23/5 guard)",
                       "cause": "Since 23/5 trading (2026-12-06) a night (Form T) print may leak into Alpaca's daily "
                                "open. LOG only: no order changes. If SYSTEMATIC, set "
                                "ALPHA_BOT_DAILY_OPEN_SOURCE=regular (data/session_bars.py).",
                       "reproduce": "cat <paper-reports>/reports/monitor/<slot>/bar_guard.csv | tail -20"},
    "selftest_tests": {"title": "The offline test suite failed in the monitor's self-test",
                       "cause": "A code change on main broke tests, or a dependency upgrade (pip install is "
                                "unpinned).",
                       "reproduce": ".venv/bin/pytest -q"},
    "selftest_incomplete": {"title": "The offline test suite did not finish (timeout)",
                            "cause": "The runner hit its time limit (a sleeping Mac, a hung test). No result: LOG "
                                     "only, never a hold. The release pipeline verified this code before it traded.",
                            "reproduce": ".venv/bin/pytest -q"},
    "selftest_tests_other": {"title": "Offline tests outside the trading path failed (research, ops)",
                             "cause": "A change broke a test that does not cover execution/, risk/, data/live* or "
                                      "the monitor's tiers (monitor/selftest.py TRADING_CRITICAL). LOG only: "
                                      "trading is unaffected; fix on main.",
                             "reproduce": ".venv/bin/pytest -q"},
    "selftest_dryrun": {"title": "The self-test dry run of the engine failed",
                        "cause": "Engine cannot plan tomorrow's run: broker/data API error, bad state file, or a "
                                 "code bug. Trading is degraded until a dry run passes again.",
                        "reproduce": _DRY},
    "records_unreadable": {"title": "A file the monitor reads on paper-reports is truncated or corrupt",
                           "cause": "A job died mid-write or a bad merge/edit on paper-reports (engine state, a "
                                    "daily report, runs.log or monitor.json). The monitor skipped the broken part; "
                                    "a broken monitor.json is kept as monitor.json.corrupt-<day> and its HALT_SAFE/"
                                    "DEGRADE alerts are restored from the flag files. A broken engine state makes "
                                    "the engine error (no orders) until it is repaired from git history.",
                           "reproduce": "git log -p -- <file> on paper-reports ; " + _MON},
}


@dataclass
class Finding:
    check: str                      # alert id (one per check)
    tier: str                       # LOG | DEGRADE | HALT_SAFE
    detail: str
    evidence: dict[str, Any] = field(default_factory=dict)   # run ids, log excerpts, numbers
    self_heal: list[str] = field(default_factory=list)       # actions already taken for it

    def as_dict(self) -> dict:
        return asdict(self)


def new_monitor_state() -> dict[str, Any]:
    return {"version": MONITOR_STATE_VERSION, "alerts": {}, "last_check": None, "last_session_checked": None,
            "history": []}


def load_monitor_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return new_monitor_state()
    s = json.loads(path.read_text())
    if not isinstance(s, dict) or not isinstance(s.get("alerts"), dict):
        raise ValueError(f"monitor state {path} is not a monitor state object")
    if s.get("version") != MONITOR_STATE_VERSION:
        raise ValueError(f"monitor state {path} has version {s.get('version')}")
    return s


RESTORED_SUFFIX = "_restored"


def recover_monitor_state(path: Path, state_dir: Path, day: date, write: bool = True) -> tuple[dict[str, Any], str]:
    """A fresh monitor state after ``path`` turned out unreadable, WITHOUT forgetting active holds: every alert
    named in an existing HALT_SAFE / DEGRADE flag file is re-opened at that tier (clean count 0), so the flag
    can't be cleared by the next ``sync_flags`` before its normal number of clean checks. A flag that names no
    alert re-opens ``<flag>_restored``. The broken file is kept as ``monitor.json.corrupt-<day>``."""
    s = new_monitor_state()
    kept = ""
    if write and path.exists():
        dst = path.with_name(f"{path.name}.corrupt-{day}")
        os.replace(path, dst)
        kept = dst.name
    for tier, name in ((HALT_SAFE, HALT_FILE), (DEGRADE, DEGRADE_FILE)):
        p = Path(state_dir) / name
        if not p.exists():
            continue
        try:
            info = json.loads(p.read_text() or "{}")
        except (OSError, ValueError):
            info = {}
        info = info if isinstance(info, dict) else {}
        ids = [str(x) for x in info.get("alerts") or []] or [f"{name.lower()}{RESTORED_SUFFIX}"]
        for aid in ids:
            if aid in s["alerts"]:
                continue
            s["alerts"][aid] = {"id": aid, "check": aid, "status": "open", "tier": tier,
                                "first_seen": info.get("since") or str(day), "last_seen": str(day), "consecutive": 1,
                                "occurrences": 1, "clean_checks": 0, "history": [], "clear_after": CLEAR_AFTER[tier],
                                "title": CATALOG.get(aid, {}).get("title", aid),
                                "detail": f"restored from the {name} flag after monitor.json was unreadable"}
    return s, kept


def save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, sort_keys=True, default=str))
    os.replace(tmp, path)


def overall_tier(alerts: dict[str, dict]) -> str:
    t = OK
    for a in alerts.values():
        if a.get("status") == "open" and RANK[a["tier"]] > RANK[t]:
            t = a["tier"]
    return t


def apply_findings(mstate: dict, findings: list[Finding], evaluated: set[str], day: date, *,
                   context: dict[str, Any], rerun_fresh: set[str] | frozenset[str] = frozenset()) -> list[dict]:
    """Open/update/resolve alerts in `mstate["alerts"]`. Returns the transitions (for selfheal.log).

    `evaluated`: checks evaluated today on fresh evidence (a passing check counts as clean only
    then; the caller leaves out e.g. heartbeat and drift checks on non-session days).
    Repeated monitor runs on the same day don't double-count (``last_eval``), except for the checks in
    `rerun_fresh` (the self-tests): a re-run executes them again on the current code, so a pass after a
    same-day fix is new evidence and clears the alert that day.
    """
    alerts = mstate.setdefault("alerts", {})
    ds = str(day)
    out: list[dict] = []
    seen = set()
    for f in findings:
        seen.add(f.check)
        cat = CATALOG.get(f.check, {})
        a = alerts.get(f.check)
        if a is None or a.get("status") != "open":
            a = {"id": f.check, "check": f.check, "status": "open", "first_seen": ds, "consecutive": 0,
                 "occurrences": 0, "clean_checks": 0, "history": [], "tier": f.tier}
            alerts[f.check] = a
            out.append({"action": "open", "id": f.check, "tier": f.tier, "detail": f.detail})
        elif RANK[f.tier] > RANK[a["tier"]]:
            out.append({"action": "escalate", "id": f.check, "from": a["tier"], "tier": f.tier, "detail": f.detail})
        if a.get("last_eval") != ds:
            a["consecutive"] += 1
            a["occurrences"] += 1
            a["history"] = (a.get("history", []) + [{"day": ds, "tier": f.tier, "detail": f.detail}])[-20:]
        tier = max(a["tier"], f.tier, key=RANK.get)      # an open alert never downgrades; it must clear
        a.update(tier=tier, last_seen=ds, last_eval=ds, clean_checks=0, detail=f.detail, evidence=f.evidence,
                 self_heal=(a.get("self_heal", []) + [s for s in f.self_heal if s not in a.get("self_heal", [])])[-20:],
                 title=cat.get("title", f.check), suggested_cause=cat.get("cause", ""),
                 reproduce=cat.get("reproduce", "").format(day=ds, **context), clear_after=CLEAR_AFTER[tier])
    for aid, a in list(alerts.items()):
        if a.get("status") != "open" or aid in seen:
            continue
        if aid not in evaluated or (a.get("last_eval") == ds and aid not in rerun_fresh):
            continue
        a["clean_checks"] = a.get("clean_checks", 0) + 1
        a["last_eval"] = ds
        a["consecutive"] = 0
        if a["clean_checks"] >= CLEAR_AFTER[a["tier"]]:
            a.update(status="resolved", resolved_at=ds)
            out.append({"action": "resolve", "id": aid, "tier": a["tier"],
                        "detail": f"clean for {a['clean_checks']} consecutive check(s)"})
        else:
            out.append({"action": "clean", "id": aid, "tier": a["tier"],
                        "detail": f"clean {a['clean_checks']}/{CLEAR_AFTER[a['tier']]}"})
    return out


def sync_flags(state_dir: Path, alerts: dict[str, dict], day: date) -> list[dict]:
    """Make the HALT_SAFE / DEGRADE flag files match the open alerts. Returns the actions taken."""
    out = []
    for tier, name in ((HALT_SAFE, HALT_FILE), (DEGRADE, DEGRADE_FILE)):
        ids = sorted(a["id"] for a in alerts.values() if a.get("status") == "open" and a["tier"] == tier)
        p = Path(state_dir) / name
        if ids:
            since = None
            if p.exists():
                try:
                    since = json.loads(p.read_text() or "{}").get("since")
                except ValueError:
                    since = None
            existed = p.exists()
            write_flag(state_dir, name, {"since": since or str(day), "alerts": ids, "set_by": "monitor",
                                         "updated": str(day)})
            if not existed:
                out.append({"action": f"set_{name}", "alerts": ids})
        elif remove_flag(state_dir, name):
            out.append({"action": f"clear_{name}", "detail": "trigger cleared; trading resumes next run"})
    return out


def write_alert_files(root: Path, alerts: dict[str, dict], alerts_dir: Path | None = None) -> None:
    """alerts/open/<id>.json for open alerts; resolved ones move to alerts/resolved/<id>-<date>.json.
    `alerts_dir` (default ``<root>/alerts``) is ``alerts/<slot>`` for a paper slot."""
    base = Path(alerts_dir) if alerts_dir is not None else Path(root) / "alerts"
    od, rd = base / "open", base / "resolved"
    od.mkdir(parents=True, exist_ok=True)
    for aid, a in list(alerts.items()):
        p = od / f"{aid}.json"
        if a.get("status") == "open":
            save_json(p, a)
        else:
            rd.mkdir(parents=True, exist_ok=True)
            save_json(rd / f"{aid}-{a.get('resolved_at')}.json", a)
            if p.exists():
                p.unlink()
            del alerts[aid]           # resolved alerts live only in alerts/resolved/
