"""FWD-TURN one-shot estimation of the frozen GHM mixing weights (prereg research/prereg/fwd_turn_2026-11.md §4).

Loads the PRE_DEV long-history panel ending 2022-12-31 (no holdout data: `long_panels` refuses later dates), builds
the (state at month-end, next-month excess return) pairs with the sleeve's own state code and writes
`research/prereg/fwd_turn_alpha.json`: per asset a_Co, a_Re, C, the pair counts per state, and the SHA-256 of the
pair table. Computes no strategy return. A prereg artifact, not a trial (no registry row).

    PYTHONPATH=src .venv/bin/python scripts/fwd_turn_alpha.py            # writes the JSON (once)
    PYTHONPATH=src .venv/bin/python scripts/fwd_turn_alpha.py --check    # re-computes and compares (audit A1)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from alpha_bot.data.longhist import long_panels
from alpha_bot.strategies.library import month_end_decisions
from alpha_bot.strategies.round3 import TREND_ASSETS
from alpha_bot.strategies.rq_core_turn import FAST, MIN_MONTHS, SLOW, ghm_alphas, turn_pairs

END = "2022-12-31"
OUT = Path(__file__).resolve().parents[1] / "research" / "prereg" / "fwd_turn_alpha.json"


def estimate() -> dict:
    p = long_panels([*TREND_ASSETS, "CASH"], end=END, extend=True, benchmark=None)
    pairs = turn_pairs(p.close[list(TREND_ASSETS)], p.close["CASH"], month_end_decisions(p), END, SLOW, FAST)
    table = pairs.to_csv(index=False, float_format="%.12g", date_format="%Y-%m-%d")
    est = ghm_alphas(pairs, MIN_MONTHS)
    return {
        "prereg": "research/prereg/fwd_turn_2026-11.md",
        "formula": "GHM WP Prop.5 eqs.22-23 (= FAJ 2023 App.C eqs.8-10, eq.9 sign misprint corrected)",
        "data": {"loader": f"long_panels({list(TREND_ASSETS) + ['CASH']}, end={END}, extend=True)",
                 "spliced": p.meta.get("spliced"), "first_bar": p.meta.get("first_bar"), "end": p.meta.get("end"),
                 "slow_sessions": SLOW, "fast_sessions": FAST, "min_months_per_state": MIN_MONTHS,
                 "pairs": int(len(pairs)), "pairs_sha256": hashlib.sha256(table.encode()).hexdigest()},
        "assets": est,
        "alphas": {a: [round(est[a]["a_co"], 6), round(est[a]["a_re"], 6)] for a in TREND_ASSETS},
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="re-compute and compare with the frozen file")
    args = ap.parse_args()
    res = estimate()
    if args.check:
        frozen = json.loads(OUT.read_text())
        same = (frozen["alphas"] == res["alphas"]
                and frozen["data"]["pairs_sha256"] == res["data"]["pairs_sha256"])
        print("IDENTICAL" if same else f"DIFFERENT: frozen {frozen['alphas']} vs now {res['alphas']}")
        return 0 if same else 1
    if OUT.exists():
        print(f"{OUT} exists: the weights are frozen (prereg §4); use --check", file=sys.stderr)
        return 2
    sha = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    res["estimated"] = {"utc": datetime.now(UTC).isoformat(timespec="seconds"), "git_head": sha}
    OUT.write_text(json.dumps(res, indent=1, sort_keys=True) + "\n")
    print(json.dumps(res["alphas"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
