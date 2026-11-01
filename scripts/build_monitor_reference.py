"""Build the monitor's DEV reference for B1 (`src/alpha_bot/monitor/reference/spy_voltarget.json`).

    PYTHONPATH=src .venv/bin/python scripts/build_monitor_reference.py

DEV only (2016-01-01 → 2022-12-31; CLAUDE.md §6): the daily SPY exposure B1 held in its DEV
backtest, so the monitor can compare the live exposure distribution against it (KS test). Uses the
cached Alpaca bulk bars; needs the paper keys only if the cache is cold. Nothing is tuned here.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import dotenv
import pandas as pd

from alpha_bot.backtest import research as R
from alpha_bot.backtest.vector import Panels
from alpha_bot.data.bulk import ALPACA_HISTORY_START, BulkBars
from alpha_bot.data.stock_inputs import repair_unadjusted_splits
from alpha_bot.strategies.library import SpyVolTarget

OUT = Path(__file__).resolve().parents[1] / "src" / "alpha_bot" / "monitor" / "reference" / "spy_voltarget.json"


def main() -> None:
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    bulk = BulkBars(cache_dir=os.path.expanduser("~/alpha-bot/data/cache"), log=lambda m: None)
    got = bulk.fetch(["SPY", "BIL"], ALPACA_HISTORY_START, R.DEV[1].date(), adjustment="all")
    spy = got["SPY"][got["SPY"]["volume"] > 0]
    bil, _ = repair_unadjusted_splits(got["BIL"][got["BIL"]["volume"] > 0])
    idx = spy.index[(spy.index >= R.DEV[0]) & (spy.index <= R.DEV[1])]
    fields = ("open", "high", "low", "close", "volume")
    full = spy.index[spy.index <= R.DEV[1]]
    panels = Panels(**{f: pd.DataFrame({"SPY": spy[f], "BIL": bil[f].reindex(full)}).reindex(full) for f in fields},
                    benchmark=spy.reindex(full), meta={"calendar": full})
    s = SpyVolTarget()
    w = s.weights(panels)["SPY"].reindex(idx).dropna()
    r = spy["close"].pct_change().reindex(idx)
    port = (w.shift(1) * r).dropna()
    ref = {"strategy": "spy_voltarget", "period": f"DEV {idx[0].date()}..{idx[-1].date()}",
           "source": "scripts/build_monitor_reference.py (Alpaca adjusted bars, default params)",
           "params": s.params, "n": len(w),
           "spy_exposure_daily": [round(float(x), 3) for x in w],
           "exposure_quantiles": {str(q): round(float(w.quantile(q)), 3) for q in (0.05, 0.25, 0.5, 0.75, 0.95)},
           "realized_vol_spy_sleeve": round(float(port.std() * math.sqrt(252)), 4),
           "rebalances": len([d for d in s.rebalance if idx[0] <= d <= idx[-1]])}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(ref, indent=None, separators=(",", ":")) + "\n")
    print(f"wrote {OUT}: n={ref['n']} quantiles={ref['exposure_quantiles']} vol={ref['realized_vol_spy_sleeve']} "
          f"rebalances={ref['rebalances']}")


if __name__ == "__main__":
    main()
