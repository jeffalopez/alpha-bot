"""CLI: ``python -m alpha_bot.monitor --root <paper-reports checkout> (--slot NAME | --strategy NAME)``.

With ``--slot`` the strategy, symbols, first expected session and broker keys come from
``config/paper_slots.yml`` (only that slot's key env vars are read). See run.py and combined.py.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

from alpha_bot.monitor.run import MonitorConfig, run_monitor


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", required=True, help="checkout of the paper-reports branch")
    p.add_argument("--slot", default=None, help="paper slot from config/paper_slots.yml")
    p.add_argument("--slots-file", default=None)
    p.add_argument("--strategy", default=None, help="required without --slot")
    p.add_argument("--symbols", default=None)
    p.add_argument("--today", default=None, help="YYYY-MM-DD (default: broker clock / now, New York)")
    p.add_argument("--expect-from", default=None, help="first session a paper run is expected")
    p.add_argument("--weekly", default="auto", choices=["auto", "force", "off"])
    p.add_argument("--tests-rc", type=int, default=None)
    p.add_argument("--tests-failed", default=None,
                   help="failed pytest node ids (space/comma separated), or @FILE with pytest's output; only "
                        "trading-critical failures DEGRADE (monitor/selftest.py)")
    p.add_argument("--dryrun-rc", type=int, default=None)
    p.add_argument("--dryrun-log", default=None)
    p.add_argument("--no-broker", action="store_true", help="skip broker checks (offline)")
    p.add_argument("--dry-run", action="store_true", help="compute and print; write nothing, cancel nothing")
    p.add_argument("--cache-dir", default="data/cache/live")
    p.add_argument("--no-crosscheck", action="store_true",
                   help="skip the Alpaca-vs-Yahoo close check of held symbols (LOG tier, <= 20 s)")
    p.add_argument("--no-bar-guard", action="store_true",
                   help="skip the 23/5 daily-bar guard (LOG tier; active from 2026-12-07)")
    return p


def _tests_failed(arg: str | None) -> list[str] | None:
    if not arg:
        return None
    from alpha_bot.monitor.selftest import parse_failed

    text = Path(arg[1:]).read_text(errors="replace") if arg.startswith("@") and Path(arg[1:]).exists() else arg
    return parse_failed(text) or None


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    import dotenv

    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    dotenv.load_dotenv()
    slot = None
    if a.slot:
        from alpha_bot.execution.slots import apply_overrides, load_slots

        slot = apply_overrides(load_slots(a.slots_file).slot(a.slot))
        if slot.role == "daylab":
            raise SystemExit(f"{slot.name} is the day-trade lab; monitor it with "
                             "python -m alpha_bot.execution.daylab monitor")
        a.strategy = a.strategy or slot.strategy
        if a.symbols is None and slot.symbols and a.strategy == slot.strategy:
            a.symbols = ",".join(slot.symbols)
        if a.expect_from is None and slot.since:
            a.expect_from = str(slot.since)
        if not a.dry_run:
            from alpha_bot.execution.slots import migrate_legacy

            for m in migrate_legacy(slot, a.root):
                print(f"[monitor] {slot.name}: migrated {m}")
    elif not a.strategy:
        raise SystemExit("--strategy is required without --slot")
    cfg = MonitorConfig(root=Path(a.root), strategy=a.strategy, symbols=a.symbols,
                        slot=slot.name if slot else None, role=slot.role if slot else None,
                        today=date.fromisoformat(a.today) if a.today else None,
                        expect_from=date.fromisoformat(a.expect_from) if a.expect_from else None, weekly=a.weekly,
                        tests_rc=a.tests_rc, tests_failed=_tests_failed(a.tests_failed), dryrun_rc=a.dryrun_rc,
                        dryrun_log=Path(a.dryrun_log) if a.dryrun_log else None, write=not a.dry_run,
                        crosscheck=not a.no_crosscheck, bar_guard=not a.no_bar_guard)
    broker = data = None
    if not a.no_broker:
        try:
            from alpha_bot.config import load_settings
            from alpha_bot.data.live import AlpacaLiveData
            from alpha_bot.execution.alpaca_broker import AlpacaBroker

            if slot is not None:
                from alpha_bot.execution.slots import slot_settings

                settings = slot_settings(slot)
            else:
                settings = load_settings()
            broker = AlpacaBroker(settings)
            data = AlpacaLiveData(settings, cache_dir=a.cache_dir, broker=broker, log=None)
        except Exception as e:  # noqa: BLE001 - monitoring still runs on the files alone
            print(f"[monitor] broker unavailable ({type(e).__name__}: {e}); file checks only")
    out = run_monitor(cfg, broker, data)
    h = out["health"]
    tag = f"{cfg.slot} " if cfg.slot else ""
    print(f"[monitor] {h['day']} {tag}{cfg.strategy}: health={h['health']} tier={h['tier']} open={h['open_alerts']}")
    for f in out["findings"]:
        print(f"[monitor]   {f.tier:9s} {f.check}: {f.detail}")
    for x in out["self_heal"]:
        print(f"[monitor]   self-heal {x['action']}: {x['detail']}")
    if a.dry_run:
        print(json.dumps({k: h[k] for k in ("flags", "tracking", "last_successful_run", "today")}, indent=1,
                         default=str))
        if out["weekly"]:
            print("\n" + out["weekly"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
