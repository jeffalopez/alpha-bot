"""FWD-EVENTS readout (research/prereg/fwd_events_2026-11.md §4).

    python scripts/fwd_events_readout.py --root <paper-reports>/data/forward/events

Uses today's real date (no override): before 2027-12-01 it prints event counts only (no returns), from 2027-12-01
look 1 (KILL only, cut-off 2027-11-30), from 2028-11-30 the final verdict (cut-off 2028-11-30). A PASS still needs
the independent audit (bar A) and is only a candidate for a separate strategy prereg.
"""
from __future__ import annotations

import argparse
import sys
from datetime import date

from alpha_bot.research.event_log import readout


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", required=True, help="the event log folder (paper-reports data/forward/events)")
    args = ap.parse_args(argv)
    print(readout(args.root, date.today()), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
