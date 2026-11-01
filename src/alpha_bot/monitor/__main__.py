"""CLI: ``python -m alpha_bot.monitor --root <paper-reports checkout> --strategy NAME``. See run.py."""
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
    p.add_argument("--strategy", required=True)
    p.add_argument("--symbols", default=None)
    p.add_argument("--today", default=None, help="YYYY-MM-DD (default: broker clock / now, New York)")
    p.add_argument("--expect-from", default=None, help="first session a paper run is expected")
    p.add_argument("--weekly", default="auto", choices=["auto", "force", "off"])
    p.add_argument("--tests-rc", type=int, default=None)
    p.add_argument("--dryrun-rc", type=int, default=None)
    p.add_argument("--dryrun-log", default=None)
    p.add_argument("--no-broker", action="store_true", help="skip broker checks (offline)")
    p.add_argument("--dry-run", action="store_true", help="compute and print; write nothing, cancel nothing")
    p.add_argument("--cache-dir", default="data/cache/live")
    return p


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    cfg = MonitorConfig(root=Path(a.root), strategy=a.strategy, symbols=a.symbols,
                        today=date.fromisoformat(a.today) if a.today else None,
                        expect_from=date.fromisoformat(a.expect_from) if a.expect_from else None, weekly=a.weekly,
                        tests_rc=a.tests_rc, dryrun_rc=a.dryrun_rc,
                        dryrun_log=Path(a.dryrun_log) if a.dryrun_log else None, write=not a.dry_run)
    broker = data = None
    if not a.no_broker:
        try:
            import dotenv

            dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
            dotenv.load_dotenv()
            from alpha_bot.config import load_settings
            from alpha_bot.data.live import AlpacaLiveData
            from alpha_bot.execution.alpaca_broker import AlpacaBroker

            settings = load_settings()
            broker = AlpacaBroker(settings)
            data = AlpacaLiveData(settings, cache_dir=a.cache_dir, broker=broker, log=None)
        except Exception as e:  # noqa: BLE001 - monitoring still runs on the files alone
            print(f"[monitor] broker unavailable ({type(e).__name__}: {e}); file checks only")
    out = run_monitor(cfg, broker, data)
    h = out["health"]
    print(f"[monitor] {h['day']} {cfg.strategy}: health={h['health']} tier={h['tier']} open={h['open_alerts']}")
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
