"""Collar width for the SM-1 paper slot (execution parameter, DEV 2016–2022 only; not a strategy trial).

    PYTHONPATH=src .venv/bin/python scripts/smallmid_collar_study.py

Rule, fixed before running (per-leg version of the ETF slots' rule in config/paper_slots.yml, whose
"≤ 5% of order days missing a leg" can't work for a ~100-leg book where some name gaps every day):
pick the tightest collar in {2, 3, 5, 7, 10}% such that **≤ 5% of SM-1's DEV order legs** (entries
and exits at each monthly decision, from the saved SM-1 decision weights) would miss, i.e. a buy
whose next open is > c above the decision close or a sell whose next open is > c below it. Every
candidate ≤ 10% still blocks a −20% flash-crash open. Also reported: the share of traded notional
missed and the gap quantiles of traded names.
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
RESULTS = CACHE / "explore" / "smallmid" / "results.pkl"
COLLARS = (0.02, 0.03, 0.05, 0.07, 0.10)
MAX_MISS = 0.05
DEV_END = pd.Timestamp("2022-12-31")


def main() -> None:
    from alpha_bot.data.universe import load_universe

    dw = pd.read_pickle(RESULTS)["decision_weights"]
    dw = dw[dw.index <= DEV_END].fillna(0.0)
    ud = load_universe(2000, tag="v2_2000")
    o, c = ud.panels.open, ud.panels.close
    idx = c.index[c.index <= DEV_END]
    legs = []
    prev = pd.Series(0.0, index=dw.columns)
    for d, w in dw.iterrows():
        nxt = idx[idx > d]
        if not len(nxt):
            break
        f = nxt[0]
        dlt = w - prev
        for s, x in dlt[dlt.abs() > 1e-9].items():
            if s not in c.columns or pd.isna(c.at[d, s]) or pd.isna(o.at[f, s]):
                continue
            legs.append({"d": d, "symbol": s, "side": "buy" if x > 0 else "sell", "notional": abs(x),
                         "gap": o.at[f, s] / c.at[d, s] - 1})
        prev = w
    L = pd.DataFrame(legs)
    print(f"{len(L)} legs on {L['d'].nunique()} decision days ({L['d'].min().date()} → {L['d'].max().date()}); "
          f"buys {int((L.side == 'buy').sum())}, sells {int((L.side == 'sell').sum())}")
    g = L["gap"]
    print("traded-name overnight gap quantiles: " +
          ", ".join(f"p{int(q * 100)} {g.quantile(q):+.2%}" for q in (0.01, 0.05, 0.5, 0.95, 0.99)) +
          f"; |gap| mean {g.abs().mean():.2%}")
    rows = []
    for col in COLLARS:
        miss = ((L.side == "buy") & (L.gap > col)) | ((L.side == "sell") & (L.gap < -col))
        per_day = miss.groupby(L["d"]).mean()
        rows.append({"collar": f"{col:.0%}", "legs_missed": miss.mean(), "notional_missed":
                     L.notional[miss].sum() / L.notional.sum(), "worst_day_legs_missed": per_day.max(),
                     "days_with_any_miss": (per_day > 0).mean()})
    T = pd.DataFrame(rows).set_index("collar")
    print(T.to_string(float_format=lambda v: f"{v:.2%}"))
    ok = [r for r in rows if r["legs_missed"] <= MAX_MISS]
    print(f"rule → {ok[0]['collar'] if ok else 'none passes'} (tightest with ≤ {MAX_MISS:.0%} of legs missed)")
    print(f"buy-side miss at 2%: {np.mean(L[L.side == 'buy'].gap > 0.02):.2%}; "
          f"sell-side miss at 2%: {np.mean(L[L.side == 'sell'].gap < -0.02):.2%}")


if __name__ == "__main__":
    main()
