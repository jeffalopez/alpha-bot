"""Live == backtest check on real data: `live_fundamentals(asof)` for a past DEV month-end vs
the cached backtest panels (`~/alpha-bot/data/cache/stock_inputs_dev.pkl`, built by
scripts/build_stock_inputs.py).

  PYTHONPATH=src .venv/bin/python scripts/check_live_inputs.py [--asof 2021-06-30] [--n 80]

Uses SEC (companyfacts, daily index, submissions) and Alpaca bars (raw + adjusted closes), with
the live cache in data/cache/live/edgar. Samples instruments that were in the DEV top-500 on
`asof`, have no "~" suffix (current tickers) and a CIK in the backtest map. Values are compared
where both sides resolved the same CIK; CIK disagreements are reported separately.
"""
from __future__ import annotations

import argparse
import os
import time

import dotenv
import numpy as np
import pandas as pd

from alpha_bot.data import live_inputs as li

SIGNALS = ("gross_profitability", "accruals", "net_issuance", "sue", "insider")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--asof", default="2021-06-30")
    ap.add_argument("--n", type=int, default=80)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--cache-dir", default=str(li.DEFAULT_CACHE))
    ap.add_argument("--rtol", type=float, default=1e-6)
    a = ap.parse_args()
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    bt = pd.read_pickle(os.path.expanduser("~/alpha-bot/data/cache/stock_inputs_dev.pkl"))
    sig, meta = bt["signals"], bt["meta"]
    asof = pd.Timestamp(a.asof)
    if asof not in sig["accruals"].index:
        raise SystemExit(f"{asof.date()} is not a backtest month-end row")
    cmap = meta["cik_map"]
    row_ok = sig["accruals"].loc[asof].notna() | sig["gross_profitability"].loc[asof].notna()
    cands = [i for i in cmap.index if "~" not in i and pd.notna(cmap.at[i, "cik"]) and row_ok.get(i, False)]
    rng = np.random.default_rng(a.seed)
    sample = sorted(rng.choice(cands, size=min(a.n, len(cands)), replace=False).tolist())
    t0 = time.monotonic()
    live = li.live_fundamentals(asof=asof, symbols=sample, cache_dir=a.cache_dir, use_result_cache=False)
    print(f"live_fundamentals: {time.monotonic() - t0:.0f}s, timings {live['meta']['timings']}")
    lmap = live["meta"]["cik_map"]
    same = [s for s in sample if s in lmap.index and pd.notna(lmap.at[s, "cik"])
            and int(lmap.at[s, "cik"]) == int(cmap.at[s, "cik"])]
    diff = [(s, int(cmap.at[s, "cik"]), lmap.at[s, "cik"] if s in lmap.index else None) for s in sample
            if s not in same]
    print(f"{len(sample)} sampled; CIK agrees for {len(same)}; differs: {diff}")
    rows = [d for d in live["meta"]["rows"] if d in sig["accruals"].index]
    print(f"comparing {len(rows)} month-end rows {rows[0].date()}..{rows[-1].date()}")
    for name in SIGNALS:
        L = live["signals"][name].reindex(index=rows, columns=same).astype(float)
        B = sig[name].reindex(index=rows, columns=same).astype(float)
        both = L.notna() & B.notna()
        close = both & np.isclose(L, B, rtol=a.rtol, atol=1e-12)
        only_l, only_b = (L.notna() & B.isna()).to_numpy().sum(), (B.notna() & L.isna()).to_numpy().sum()
        n_both = int(both.to_numpy().sum())
        bad = both & ~close
        la, ba = L.loc[asof], B.loc[asof]
        last = np.isclose(la, ba, rtol=a.rtol, atol=1e-12) | (la.isna() & ba.isna())
        print(f"{name:20s} cells both={n_both:5d} equal={int(close.to_numpy().sum()):5d} "
              f"live-only={only_l:3d} backtest-only={only_b:3d} | asof row equal {int(last.sum())}/{len(same)}")
        if bad.to_numpy().any():
            st = bad.stack()
            for (d, s) in list(st[st].index)[:5]:
                print(f"    {d.date()} {s}: live {L.at[d, s]:.6g} backtest {B.at[d, s]:.6g}")
        for s in [s for s in same if pd.isna(L.at[asof, s]) != pd.isna(B.at[asof, s])][:5]:
            print(f"    asof {s}: live {L.at[asof, s]} backtest {B.at[asof, s]}")


if __name__ == "__main__":
    main()
