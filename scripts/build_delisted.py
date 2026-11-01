"""Build the EDGAR historical-ticker table and the EDGAR-augmented top-500 universe.

    PYTHONPATH=src .venv/bin/python scripts/build_delisted.py [--end 2026-10-30] [--n 500] [--tag v2]

Steps (all cached, safe to re-run): insider Form 3/4/5 symbols by quarter → (ticker, cik)
history → raw Alpaca bars for every non-active ticker (BulkBars, ≤180 req/min) → end reasons
from SEC submissions JSON (≤5 req/s) for dead tickers with bars → `edgar/delisted.pkl` →
`build_universe(extra_candidates=..., tag=...)` → `universe_top{n}{tag}_{end}.pkl`.
"""
from __future__ import annotations

import argparse
import os
from datetime import date

import dotenv
import pandas as pd

from alpha_bot.data import delisted
from alpha_bot.data.bulk import ALPACA_HISTORY_START, BulkBars
from alpha_bot.data.universe import DEFAULT_CACHE_DIR, build_universe, survivorship_report


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", default="2026-10-30")
    ap.add_argument("--n", type=int, default=500)
    ap.add_argument("--tag", default="v2")
    ap.add_argument("--skip-universe", action="store_true")
    a = ap.parse_args()
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    end = date.fromisoformat(a.end)

    table = delisted.history_table()
    print(f"[delisted] {len(table)} (ticker, cik) rows overlapping 2016-2022: {table.status.value_counts().to_dict()}")
    bulk = BulkBars(cache_dir=DEFAULT_CACHE_DIR)
    tickers = sorted(set(table.loc[table.status != "active", "ticker"]))
    bars = bulk.fetch(tickers, ALPACA_HISTORY_START, end, adjustment="raw")
    q = sorted({qs for t in tickers if bars.get(t, pd.DataFrame()).empty and (qs := delisted.q_symbol(t))})
    bars.update(bulk.fetch(q, ALPACA_HISTORY_START, end, adjustment="raw"))
    table = delisted.attach_bars(table, bars)
    table = delisted.add_end_reasons(table, mask=table["n_bars"] > 0)
    path = delisted.save_table(table)
    dead = table[table.status != "active"]
    print(f"[delisted] saved {path}: {len(dead)} non-active rows, {int((dead.n_bars > 0).sum())} with Alpaca bars")
    print(dead[dead.n_bars > 0].end_reason.value_counts().to_string())
    if a.skip_universe:
        return
    cands = delisted.universe_candidates(table)
    ud = build_universe(n=a.n, end=end, refresh=True, extra_candidates=cands, tag=a.tag)
    print(pd.Series(ud.info["member_sources"]).to_string())
    print(survivorship_report(ud))


if __name__ == "__main__":
    main()
