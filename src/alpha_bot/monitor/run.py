"""The daily monitor run (monitor.yml, weekdays 21:30 UTC, after the close).

    python -m alpha_bot.monitor --root <paper-reports checkout> --strategy spy_voltarget \
        [--tests-rc N --dryrun-rc N --dryrun-log FILE] [--weekly auto|force|off] [--no-broker] [--dry-run]

1. Load the paper bot's records (records.py) and the trading calendar (broker, else built-in).
2. Heartbeat (heartbeat.py) on session days: did today's run happen, what did its safeguards say, and the one
   verdict "could the slot trade today?" (verdict.py: LOG ``session_not_traded``, never a hold; health.json keeps
   ``today.trade_verdict`` and ``not_traded_recent``). Self-heal: a RESYNC flag after a missed/late session.
   Then the equity log (equity_log.py): a past session without a row is filled from the next session's report or
   monitor file, or reported as LOG ``equity_log_gap``.
3. Broker after the close (if paper keys are present): cancel own leftover open orders, check
   today's fills, equity sanity. All broker calls retry with exponential backoff (2 s, 4 s).
4. Drift (drift.py): implementation and model metrics.
5. Self-test results passed in by the workflow (offline pytest + engine dry run) → DEGRADE on failure.
6. Alerts lifecycle (tiers.py) → flags HALT_SAFE / DEGRADE in the state dir (the engine obeys
   them), ``alerts/open|resolved/*.json``, ``health.json``, ``reports/monitor/YYYY-MM-DD.json``,
   ``reports/monitor/selfheal.log`` (every automatic action), and on Fridays the weekly digest.

Self-healing is operational only: it never changes a strategy, its params, or a threshold.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

from alpha_bot.monitor import digest as dg
from alpha_bot.monitor import drift, heartbeat
from alpha_bot.monitor import equity_log as eqlog
from alpha_bot.monitor import selftest as st
from alpha_bot.monitor import verdict as vd
from alpha_bot.monitor.flags import RESYNC_FILE, read_hold, request_resync, resync_requested
from alpha_bot.monitor.records import Layout, classify, load_records, retry, sessions, week_start
from alpha_bot.monitor.tiers import (
    DEGRADE,
    HEALTH,
    LOG,
    MAX_HISTORY,
    RESTORED_SUFFIX,
    Finding,
    apply_findings,
    load_monitor_state,
    overall_tier,
    recover_monitor_state,
    save_json,
    sync_flags,
    write_alert_files,
)

NY = ZoneInfo("America/New_York")
SELFTEST_CHECKS = {"selftest_tests", "selftest_tests_other", "selftest_dryrun", "selftest_incomplete"}
# M3: an open self-test DEGRADE whose last failing result is this many sessions old clears when today's self-test
# was skipped (budget guard): the engine's own pre-trade checks still run every day, and a stale result must not
# hold trading for a week (budget AMBER: self-test on Mondays only) or until the 1st of the month (RED).
SELFTEST_STALE_SESSIONS = 2
TESTS_TIMEOUT_RC = 124          # the test runner's timeout (coreutils `timeout`, ops/fallback.py's runner)
# A monitor run before the close does not evaluate today. From 10:00 ET the morning order window (06:00-09:25) is
# long over, so "could the slot trade today?" is already known: shown in health.json (no alert until the close).
MORNING_VERDICT_FROM = time(10, 0)


@dataclass
class MonitorConfig:
    root: Path
    strategy: str
    symbols: str | None = None              # e.g. "SPY,BIL" (for reproduce commands)
    today: date | None = None
    now: datetime | None = None             # override the clock (tests); default: broker clock, else wall clock
    expect_from: date | None = None         # first session a run is expected (default: first execute run)
    weekly: str = "auto"                    # auto (Fridays) | force | off
    tests_rc: int | None = None
    tests_failed: list[str] | None = None   # failed pytest node ids (selftest.parse_failed); None = unknown
    dryrun_rc: int | None = None
    dryrun_log: Path | None = None
    write: bool = True                      # False: compute and print, change nothing (local dry run)
    slot: str | None = None                 # paper slot (execution/slots.py); None = legacy single account
    role: str | None = None                 # slot role (champion / challenger_a / ...), for the digest
    wait_s: float = 2.0
    crosscheck: bool = False                # second-source close check of held symbols (CLI turns it on)
    crosscheck_budget_s: float = 20.0
    bar_guard: bool = False                 # 23/5 daily-bar guard from 2026-12-07 (monitor/bar_guard.py; CLI on)
    run_id: str | None = field(default_factory=lambda: os.environ.get("GITHUB_RUN_ID"))


class _Log:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def __call__(self, msg: str) -> None:
        self.lines.append(msg)


def _tail(path: Path | None, n: int = 40) -> list[str]:
    if not path or not Path(path).exists():
        return []
    return Path(path).read_text(errors="replace").splitlines()[-n:]


def _day_returns(data, symbols: list[str], today: date, adjustment: str = "split") -> dict[str, float] | None:
    """Today's close-to-close return per held symbol. ``split`` (a live account's shares follow splits);
    ``raw`` (Alpaca PAPER keeps the unsplit share count, so its position value moves with the raw price)."""
    if data is None or not symbols:
        return None
    try:
        bars = data.daily_bars(symbols, today - timedelta(days=10), today, adjustment)
    except Exception:  # noqa: BLE001 - equity check falls back to the absolute bound
        return None
    out = {}
    for s in symbols:
        df = bars.get(s)
        if df is None or len(df) < 2 or pd.Timestamp(df.index.max()).date() != today:
            return None
        c = df["close"]
        out[s] = float(c.iloc[-1] / c.iloc[-2] - 1)
    return out


def _entry_timing(data, orders: list[dict] | None, today: date) -> float | None:
    """M6: `heartbeat.fill_timing` of today's recorded orders, with each filled symbol's prior close (split
    adjusted, the basis of `_day_returns`). 0.0 with no fills; None when a prior close is unavailable."""
    filled = sorted({o["symbol"] for o in orders or [] if float(o.get("filled_qty") or 0.0) > 0})
    if not filled:
        return 0.0
    if data is None:
        return None
    try:
        bars = data.daily_bars(filled, today - timedelta(days=10), today, "split")
    except Exception:  # noqa: BLE001 - no correction: the check runs as before
        return None
    prev = {}
    for s in filled:
        df = bars.get(s)
        if df is None or len(df) < 2 or pd.Timestamp(df.index.max()).date() != today:
            return None
        prev[s] = float(df["close"].iloc[-2])
    return heartbeat.fill_timing(orders or [], prev)


def equity_check(acct, positions: dict, data, today: date, day_rets: dict[str, float] | None,
                 paper: bool, timing: float | None = None) -> list[Finding]:
    """`heartbeat.equity_findings`, plus: on a PAPER account an unexplained move that the RAW (unsplit) prices
    explain is a split of a held symbol paper didn't apply (execution/corpactions.py): LOG, never a HALT_SAFE
    of the whole slot for one split. A live account (shares follow splits) is checked exactly as before."""
    eq = heartbeat.equity_findings(acct, positions, day_rets, timing)
    if not (paper and eq and eq[0].check == "equity_sanity" and "holdings explain" in eq[0].detail):
        return eq
    raw = _day_returns(data, sorted(positions), today, "raw")
    if raw is None or heartbeat.equity_findings(acct, positions, raw, timing):
        return eq
    return [Finding("equity_sanity", LOG, f"{eq[0].detail}; explained by raw (unsplit) prices: a paper split of a "
                                          f"held symbol", eq[0].evidence)]


def _before_close(day: date, now: datetime | None, broker, log, wait_s: float) -> bool:
    """True when `now` is on `day` and before that session's close (broker calendar; else 16:00 ET)."""
    if now is None or now.astimezone(NY).date() != day:
        return False
    close = datetime.combine(day, time(16, 0), NY)
    if broker is not None:
        try:
            cal = retry(lambda: broker.get_calendar(day, day), what="get_calendar", log=log, wait_s=wait_s)
            close = next((c.close for c in cal if c.date == day), close)
        except Exception:  # noqa: BLE001 - keep the regular close
            pass
    return now < close


def run_monitor(cfg: MonitorConfig, broker=None, data=None, yahoo=None, extra=None) -> dict[str, Any]:
    """One monitor run. `extra` (the LIVE account's checks, monitor/live.LiveChecks): an object with
    ``checks(ctx) -> {"findings", "evaluated", "drop", "health"}`` (called after the self-test, before the alert
    lifecycle; ``drop`` = checks it replaces) and ``weekly(health, text) -> text``. None = paper, unchanged."""
    log = _Log()
    root = Path(cfg.root)
    lay = Layout(root, cfg.slot)
    state_dir = lay.state_dir
    heal: list[dict] = []                         # every automatic action, for selfheal.log

    def healed(action: str, detail: str) -> str:
        heal.append({"action": action, "detail": detail})
        return f"{action}: {detail}"

    today = cfg.today
    now = cfg.now
    if now is None and broker is not None:
        try:
            now = retry(broker.get_clock, what="get_clock", log=log, wait_s=cfg.wait_s).timestamp
        except Exception:  # noqa: BLE001
            now = None
    if now is None and today is None:
        now = datetime.now(NY)
    if today is None:
        today = now.astimezone(NY).date()
    days, cal_src = sessions(today - timedelta(days=45), today, broker, log, cfg.wait_s)
    is_session = today in days
    pre_close = is_session and _before_close(today, now, broker, log, cfg.wait_s)
    if pre_close:
        # M4 (pre-flight 2026-11-02): before today's close the session isn't over (the morning run may not have
        # happened yet, its orders are open). Today is not evaluable: run like a non-session day, so nothing is
        # declared missed and no clean check is counted; the after-close run evaluates it.
        log(f"{now.astimezone(NY):%H:%M} ET is before {today}'s close: today is not evaluated yet")
        is_session = False
    rec = load_records(root, cfg.strategy, cfg.slot)
    findings: list[Finding] = []
    evaluated: set[str] = set()
    info: dict[str, Any] = {"session": is_session, "calendar": cal_src}
    if pre_close:
        info["pre_close"] = True

    # 2. heartbeat --------------------------------------------------------------------
    morning_miss: list[dict] = []
    if is_session:
        f, ev, hb = heartbeat.heartbeat_findings(rec, days, today, cfg.expect_from)
        info["heartbeat"] = hb
        evaluated |= ev
        for x in f:
            if x.check in ("missed_run", "late_run"):
                if resync_requested(state_dir):
                    x.self_heal.append("RESYNC flag already set; the next run catches up")
                elif cfg.write:
                    request_resync(state_dir, x.check, str(today))
                    x.self_heal.append(healed("set_RESYNC", f"{x.check} on {today}: next run trades toward the "
                                                            f"current target"))
                else:
                    x.self_heal.append("(dry-run) would set RESYNC")
        findings += f

    elif pre_close and now.astimezone(NY).time() >= MORNING_VERDICT_FROM:
        # same-day truth, display only: the order window closed at 09:25, so a slot that could not trade is known
        # now, hours before the after-close run. No alert from here (M4: today is evaluated after the close, and a
        # checkout that lags the morning's push must not open one); health.json shows it in `today.trade_verdict`
        # and `not_traded_recent`.
        start = cfg.expect_from or rec.first_execute_day()
        if start and today >= start:
            v = vd.stock_verdict(rec, today)
            info["trade_verdict"] = {k: x for k, x in v.items() if k != "runs_log"}
            if not v["could_trade"]:
                morning_miss = [vd.brief(v)]

    # 3. broker after the close ---------------------------------------------------------
    acct = positions = None
    today_orders: list[dict] | None = None
    day_rets: dict[str, float] | None = None
    if broker is not None:
        evaluated.add("broker_unreachable")
        try:
            if cfg.write:
                canceled = heartbeat.cancel_stale_own_orders(broker, log, cfg.wait_s)
                evaluated.add("stale_orders_canceled")
                if canceled:
                    ids = ", ".join(o["client_order_id"] for o in canceled)
                    findings.append(Finding("stale_orders_canceled", LOG,
                                            f"canceled {len(canceled)} own order(s) still open after the close",
                                            {"orders": canceled}, [healed("cancel_orders", ids)]))
            acct = retry(broker.get_account, what="get_account", log=log, wait_s=cfg.wait_s)
            positions = retry(broker.get_positions, what="get_positions", log=log, wait_s=cfg.wait_s)
            if is_session:
                evaluated |= {"unfilled_orders", "equity_sanity", "cash_overdraft"}
                today_orders = heartbeat.todays_order_status(rec, broker, today, log, cfg.wait_s)
                bad = [o for o in today_orders if o["status"] != "filled" and not heartbeat.is_collar_miss(o)]
                if bad:
                    findings.append(Finding("unfilled_orders", LOG,
                                            f"{len(bad)}/{len(today_orders)} of today's orders not filled: "
                                            + ", ".join(f"{o['symbol']} {o['side']} {o['status']}" for o in bad),
                                            {"orders": today_orders},
                                            ["engine repairs an incomplete rebalance on up to 3 following runs"]))
                evaluated.add("postopen_missed")
                missed_pass = heartbeat.postopen_finding(rec, today, today_orders)
                if missed_pass is not None:
                    findings.append(missed_pass)
                day_rets = _day_returns(data, sorted(positions), today)
                timing = _entry_timing(data, today_orders, today) if day_rets is not None else None
                findings += equity_check(acct, positions, data, today, day_rets, getattr(broker, "paper", False),
                                         timing)
        except Exception as e:  # noqa: BLE001
            findings.append(Finding("broker_unreachable", LOG, f"{type(e).__name__}: {e}"[:500],
                                    {"log": log.lines[-10:]}, ["retried with backoff; fill/equity checks skipped"]))

    # 3+. equity log (monitor/equity_log.py): the engine writes a session's row on the NEXT session's run, so a
    # missed / aborted run leaves a hole. Fill it from what recorded the broker's figure; report what is left.
    equity_rows: dict[str, Any] = {}
    if is_session:
        try:
            f, equity_rows = eqlog.backfill(rec, days, today, acct, write=cfg.write)
            findings += f
            evaluated.add(eqlog.CHECK)
            for row in equity_rows.get("filled", []):
                healed("equity_log_backfill", f"{row['session']} = {row['equity']:.2f} from {row['source']}")
            if equity_rows.get("filled") or equity_rows.get("missing") or equity_rows.get("would_fill"):
                info["equity_log"] = equity_rows
        except Exception as e:  # noqa: BLE001 - a record repair must never cost the monitor run
            log(f"equity_log: check failed ({type(e).__name__}: {e})"[:300])

    # 3-. paper adjustments (monitor/paper_adjust.py): the broker's share counts after the close, so the combined
    # job can accrue the dividends paper never pays on the right shares. Observation only, never a finding.
    if cfg.write and cfg.slot and is_session and positions is not None:
        try:
            from alpha_bot.monitor import paper_adjust

            paper_adjust.record_close_positions(root, cfg.slot, today, positions)
        except Exception as e:  # noqa: BLE001 - observation only
            log(f"paper_adjust: close snapshot failed ({type(e).__name__}: {e})"[:300])

    # 3a. execution telemetry: join today's (and any older open) orders with fills + official opens (observation
    # only, read-only calls, budgeted; a failure is a log note, never a finding: execution/telemetry.py)
    execution: dict[str, Any] | None = None
    try:
        from alpha_bot.execution import telemetry

        if cfg.write and broker is not None and (lay.report_dir / telemetry.JSON_NAME).exists() and not pre_close:
            n = len(telemetry.monitor_join(lay.report_dir, broker, data, today, today_orders, log))
            if n:
                log(f"telemetry: {n} order(s) joined with fills and official opens")
        if (lay.report_dir / telemetry.CSV_NAME).exists() or (lay.report_dir / telemetry.JSON_NAME).exists():
            if cfg.write and (lay.report_dir / telemetry.CSV_NAME).exists():
                telemetry.write_explanations(lay.report_dir)      # refresh the "explained" column
            execution = telemetry.health_block(lay.report_dir, today)
    except Exception as e:  # noqa: BLE001 - observation only
        log(f"telemetry: failed ({type(e).__name__}: {e})"[:300])
        execution = {"error": f"{type(e).__name__}: {e}"[:300]}

    # 3b. second-source price cross-check of held symbols (LOG only; monitor/crosscheck.py) ------------
    xcheck_path = lay.monitor_dir / "crosscheck.csv"
    if cfg.crosscheck and is_session and positions and data is not None:
        from alpha_bot.monitor import crosscheck as xc

        res = xc.run_crosscheck(sorted(positions), data, today, yahoo=yahoo, budget_s=cfg.crosscheck_budget_s)
        f, ev = xc.findings_from(res)
        findings += f
        if ev:
            evaluated.add(xc.CHECK)
        info["crosscheck"] = {"summary": res["summary"], "errors": res["errors"], "elapsed_s": res["elapsed_s"]}
        if cfg.write and res["rows"]:
            xc.append_csv(xcheck_path, res["rows"])

    # 3c. 23/5 daily-bar guard (LOG only; monitor/bar_guard.py): daily open/range vs regular-hours minutes ------
    if cfg.bar_guard and is_session and data is not None:
        try:
            from alpha_bot.monitor import bar_guard as bg

            res = bg.run_bar_guard(sorted(positions or []), data, today, days)
            if res["skipped"] is None:
                path = lay.monitor_dir / bg.CSV_NAME
                keys = {(r["day"], r["symbol"]) for r in res["rows"]}
                hist = [r for r in bg.read_csv(path) if (r.get("day"), r.get("symbol")) not in keys]
                f, ev = bg.findings_from(res, hist)
                findings += f
                if ev:
                    evaluated.add(bg.CHECK)
                info["bar_guard"] = {"rows": len(res["rows"]), "errors": res["errors"], "elapsed_s": res["elapsed_s"]}
                if cfg.write and res["rows"]:
                    bg.append_csv(path, res["rows"])
        except Exception as e:  # noqa: BLE001 - observation only
            log(f"bar_guard: failed ({type(e).__name__}: {e})"[:300])

    # 4. drift ----------------------------------------------------------------------------
    f, ev, metrics = drift.compute(rec, acct=acct, positions=positions, today=str(today))
    findings += f
    if is_session:                        # no fresh evidence on holidays: don't count clean checks
        evaluated |= ev

    # 5. self-test -------------------------------------------------------------------------
    selftest: dict[str, Any] = {}
    # A self-test that did not FINISH (exit 124 = the runner's timeout: 2026-12-16..18 the Mac slept through its 15
    # minutes) is no result: it neither opens the DEGRADE hold nor clears an open one. That hold stopped every slot's
    # orders for three sessions on code release.yml had already verified. LOG only; the stale rule below still
    # clears an old failure after SELFTEST_STALE_SESSIONS sessions without a result.
    tests_done = cfg.tests_rc is not None and cfg.tests_rc != TESTS_TIMEOUT_RC
    if cfg.tests_rc == TESTS_TIMEOUT_RC:
        evaluated.add("selftest_incomplete")
        selftest.update(tests_rc=cfg.tests_rc, incomplete=True)
        findings.append(Finding("selftest_incomplete", LOG,
                                "the offline test suite did not finish (timeout, exit 124): no result, no hold",
                                {"run_ids": [cfg.run_id] if cfg.run_id else []}))
    if tests_done:
        evaluated |= {"selftest_tests", "selftest_tests_other", "selftest_incomplete"}
        selftest["tests_rc"] = cfg.tests_rc
        if cfg.tests_rc != 0:
            ev_ids = {"run_ids": [cfg.run_id] if cfg.run_id else []}
            failed = list(cfg.tests_failed or [])
            crit, other = st.split_failures(failed)
            selftest.update(failed_critical=crit[:50], failed_other=other[:50])
            if crit or not failed:          # trading-critical, or unknown which tests failed: DEGRADE
                what = (f"{len(crit)} trading-critical test(s) failed: " + ", ".join(crit[:10]) if crit else
                        "failed tests unknown (no FAILED/ERROR ids passed), so treated as trading-critical")
                findings.append(Finding("selftest_tests", DEGRADE,
                                        f"offline pytest exited {cfg.tests_rc}; {what}"[:900],
                                        {**ev_ids, "failed_critical": crit[:50], "failed_other": other[:50]}))
            if other:
                findings.append(Finding("selftest_tests_other", LOG,
                                        f"{len(other)} test(s) outside the trading path failed (no trading effect): "
                                        + ", ".join(other[:10]), {**ev_ids, "failed": other[:50]}))
    if cfg.dryrun_rc is not None:
        evaluated.add("selftest_dryrun")
        selftest["dryrun_rc"] = cfg.dryrun_rc
        if cfg.dryrun_rc != 0:
            findings.append(Finding("selftest_dryrun", DEGRADE, f"engine dry run exited {cfg.dryrun_rc}",
                                    {"log_excerpt": _tail(cfg.dryrun_log),
                                     "run_ids": [cfg.run_id] if cfg.run_id else []}))
    # 5+. account-specific checks (the LIVE account: monitor/live.py); a crash there is a LOG finding, never lost
    extra_out: dict[str, Any] = {}
    if extra is not None:
        try:
            extra_out = extra.checks({"rec": rec, "days": days, "today": today, "is_session": is_session,
                                      "acct": acct, "positions": positions, "today_orders": today_orders,
                                      "state_dir": state_dir, "layout": lay, "write": cfg.write, "log": log}) or {}
        except Exception as e:  # noqa: BLE001 - the extra checks must never cost the monitor run
            extra_out = {"findings": [Finding("live_monitor_error", LOG, f"{type(e).__name__}: {e}"[:500])],
                         "evaluated": set()}
        drop = set(extra_out.get("drop") or ())
        findings = [x for x in findings if x.check not in drop] + list(extra_out.get("findings") or [])
        evaluated = (evaluated - drop) | set(extra_out.get("evaluated") or ()) | {"live_monitor_error"}
    for x in findings:
        if x.tier in ("HALT_SAFE", "DEGRADE") and cfg.write:
            x.self_heal.append(f"{x.tier} flag set: engine runs checks but submits no orders until this clears")

    # 6. alert lifecycle, flags, files -----------------------------------------------------------
    problems, unreadable_heal, unreadable_ev = list(rec.problems), [], {}
    mpath = state_dir / "monitor.json"
    try:
        mstate = load_monitor_state(mpath)
    except (OSError, ValueError) as e:      # truncated / garbage / wrong shape: never crash, never drop a hold
        mstate, kept = recover_monitor_state(mpath, state_dir, today, write=cfg.write)
        problems.append(f"{lay.state_rel}/monitor.json: {type(e).__name__}: {e}"[:300])
        unreadable_ev = {"kept_as": kept, "restored_alerts": sorted(mstate["alerts"])}
        unreadable_heal.append(healed("restore_monitor_state", f"fresh monitor state; holds restored from the "
                                                               f"flag files: {sorted(mstate['alerts'])}"))
    if problems:
        findings.append(Finding("records_unreadable", LOG, "; ".join(problems)[:500],
                                {"problems": problems[:20], **unreadable_ev},
                                ["skipped the unreadable part", *unreadable_heal]))
    evaluated.add("records_unreadable")
    if is_session:                          # restored placeholder alerts clear like any session check
        evaluated |= {aid for aid in mstate["alerts"] if aid.endswith(RESTORED_SUFFIX)}
    stale_rc = {"selftest_tests": cfg.tests_rc if tests_done else None, "selftest_dryrun": cfg.dryrun_rc}
    for aid, rc in stale_rc.items():         # M3: a skipped self-test never keeps an old DEGRADE forever
        a = mstate["alerts"].get(aid)
        if rc is not None or not a or a.get("status") != "open" or aid in {x.check for x in findings}:
            continue
        since = a.get("last_seen") or a.get("first_seen") or str(today)
        age = sum(1 for d in days if str(d) > since and d <= today)
        if age >= SELFTEST_STALE_SESSIONS:
            evaluated.add(aid)
            selftest.setdefault("stale_cleared", []).append(aid)
            heal.append({"action": "clear_stale_selftest",
                         "detail": f"{aid}: last failing result {since} is {age} session(s) old and the self-test "
                                   f"was skipped (budget guard); cleared so a stale result never blocks trading"})
    sym = f"--symbols {cfg.symbols}" if cfg.symbols else ""
    transitions = apply_findings(mstate, findings, evaluated, today,
                                 context={"strategy": cfg.strategy, "symbols": sym}, rerun_fresh=SELFTEST_CHECKS)
    for t in transitions:
        heal.append({"action": f"alert_{t['action']}", "detail": f"{t['id']} [{t['tier']}] {t['detail']}"[:300]})
    alerts = mstate["alerts"]
    tier = overall_tier(alerts)
    if cfg.write:
        for a in sync_flags(state_dir, alerts, today):
            heal.append({"action": a["action"], "detail": a.get("detail") or ", ".join(a.get("alerts", []))})
    open_detail = [{k: a.get(k) for k in ("id", "tier", "title", "first_seen", "last_seen", "consecutive",
                                           "detail", "self_heal")}
                   for a in alerts.values() if a.get("status") == "open"]
    last_ok = None
    for d in reversed(days):
        c, ev = classify(rec, d)
        if c == "ok" and str(d) in rec.reports:
            last_ok = {"session": str(d), "run_ids": ev.get("run_ids", []), "report": f"{lay.report_rel}/{d}.json"}
            break
    health = {"generated_at": datetime.now(NY).isoformat(timespec="seconds"), "monitor_run_id": cfg.run_id,
              "day": str(today), "strategy": cfg.strategy, "slot": cfg.slot, "role": cfg.role,
              "health": HEALTH[tier], "tier": tier,
              "flags": {"halt_safe": (state_dir / "HALT_SAFE").exists(), "degrade": (state_dir / "DEGRADE").exists(),
                        "resync": (state_dir / RESYNC_FILE).exists(), "engine_hold": read_hold(state_dir)},
              "open_alerts": sorted(a["id"] for a in open_detail), "open_alerts_detail": open_detail,
              "last_successful_run": last_ok, "today": info,
              "not_traded_recent": vd.recent(rec, days, today if is_session else
                                             max([d for d in days if d < today], default=today),
                                             cfg.expect_from or rec.first_execute_day()) + morning_miss,
              "tracking": metrics.get("tracking"),
              "fills": metrics.get("fills"), "metrics": {k: v for k, v in metrics.items() if k != "thresholds"},
              "thresholds": metrics.get("thresholds"), "selftest": selftest, "transitions": transitions}
    if acct is not None:     # after-close broker view, display only: values fetched above, no tier/alert use
        health["today_broker"] = {"equity": acct.equity, "last_equity": acct.last_equity, "cash": acct.cash,
                                  "orders": today_orders, "day_returns": day_rets}
    if execution is not None:
        health["execution"] = execution
    health.update(extra_out.get("health") or {})
    if not cfg.write:
        health["flags"]["note"] = "dry-run: flags not written"
    mstate["last_check"] = health["generated_at"]
    if equity_rows.get("filled"):
        at = health["generated_at"]
        mstate["equity_backfill"] = (mstate.get("equity_backfill", []) +
                                     [{**r, "at": at} for r in equity_rows["filled"]])[-60:]
    if is_session:
        mstate["last_session_checked"] = str(today)
    mstate["history"] = ([h for h in mstate.get("history", []) if h["day"] != str(today)] +
                         [{"day": str(today), "tier": tier, "health": HEALTH[tier], "open": health["open_alerts"],
                           "classification": (info.get("heartbeat") or {}).get("classification")}])[-MAX_HISTORY:]

    weekly_path = None
    weekly_text = None
    # not before Friday's close: Thursday's late monitor (Fri 2026-12-11 06:01 ET) wrote "this week" without Friday
    if cfg.weekly == "force" or (cfg.weekly == "auto" and today.weekday() == 4 and not pre_close):
        if acct is not None and positions is not None:
            hold = {s: p.market_value or 0.0 for s, p in positions.items()}    # display only (weekly digest)
            cash, eq_total, asof = acct.cash, acct.equity, f"{today}, after the close (from the broker)"
        else:
            r = rec.latest_report() or {}
            hold = {s: p.get("value") or 0.0 for s, p in (r.get("positions") or {}).items()} if r else None
            a = r.get("account") or {}
            cash, eq_total = a.get("cash"), a.get("equity")
            asof = f"the morning of {r.get('fill_date')} (before that day's trades)" if r else "n/a"
        spy = None
        if data is not None and (rec.state or {}).get("start"):
            try:
                s0 = date.fromisoformat(rec.state["start"]["session"])
                spy = data.daily_bars(["SPY"], s0, today, "split")["SPY"]["close"]
            except Exception:  # noqa: BLE001 - fall back to the reports' SPY figures
                spy = None
        resolved_dir_items = dg.resolved_between(root, week_start(today), today, lay.alerts_dir)
        resolved_now = [a for a in alerts.values() if a.get("status") == "resolved"]
        # the broker's equity belongs to the last finished session (a holiday Friday: Thursday's close, not Friday's)
        eq_day = today if is_session else max((d for d in days if d < today), default=today)
        weekly_eq = drift.equity_series(rec, str(eq_day), acct.equity if acct is not None else None)
        weekly_rf = None
        if len(weekly_eq) > 1:
            from alpha_bot.data.riskfree import recent_tbill_returns  # never raises
            weekly_rf = recent_tbill_returns(weekly_eq.index)[0]
        weekly_text = dg.render_weekly(
            rec, today, days, health=health, rf=weekly_rf,
            equity=weekly_eq,
            spy=dg.spy_levels(rec, spy), holdings=hold, cash=cash, total_equity=eq_total, holdings_asof=asof,
            metrics=metrics, resolved=resolved_dir_items + resolved_now, today_orders=today_orders,
            expect_from=cfg.expect_from)
        if cfg.crosscheck or xcheck_path.exists():
            from alpha_bot.monitor.crosscheck import weekly_section

            weekly_text = weekly_text.rstrip("\n") + "\n\n" + "\n".join(
                weekly_section(xcheck_path, week_start(today), today))
        try:
            from alpha_bot.execution import telemetry

            if (lay.report_dir / telemetry.CSV_NAME).exists() or (lay.report_dir / telemetry.JSON_NAME).exists():
                weekly_text = weekly_text.rstrip("\n") + "\n\n" + "\n".join(
                    telemetry.weekly_section(lay.report_dir, week_start(today), today))
        except Exception as e:  # noqa: BLE001 - observation only
            log(f"telemetry: weekly section failed ({type(e).__name__}: {e})"[:300])
        if extra is not None:
            weekly_text = extra.weekly(health, weekly_text)
        weekly_path = lay.weekly_dir / f"{today}.md"
        health["last_weekly"] = str(weekly_path.relative_to(root))

    if cfg.write:
        write_alert_files(root, alerts, lay.alerts_dir)
        save_json(mpath, mstate)
        save_json(lay.health_path, health)
        save_json(lay.monitor_dir / f"{today}.json",
                  {**health, "findings": [x.as_dict() for x in findings], "evaluated": sorted(evaluated),
                   "log": log.lines})
        sl = lay.monitor_dir / "selfheal.log"
        with sl.open("a") as fh:
            stamp = datetime.now(NY).isoformat(timespec="seconds")
            tag = f"{cfg.slot}/{cfg.strategy}" if cfg.slot else cfg.strategy
            for h in heal:
                fh.write(f"{stamp} {tag} {h['action']}: {h['detail']}"
                         f"{f' run={cfg.run_id}' if cfg.run_id else ''}\n")
            for line in log.lines:
                if line.startswith("retry "):
                    fh.write(f"{stamp} {tag} retry: {line}\n")
        if weekly_path is not None:
            weekly_path.parent.mkdir(parents=True, exist_ok=True)
            weekly_path.write_text(weekly_text)
    return {"health": health, "findings": findings, "self_heal": heal, "weekly": weekly_text,
            "weekly_path": str(weekly_path) if weekly_path else None, "log": log.lines}
