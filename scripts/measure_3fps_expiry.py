"""Zero-trade DEV measurement for the 3rd-Friday price spike (`research/prereg/draft_20261227_3fps_spy.md` §8, §6).

Descriptive only: no strategy, no trial row (draft §10). DEV 2016-01-04 → 2022-12-30, SPY and QQQ daily SIP bars
(`adjustment=all`: `open` = opening print, `close` = official closing auction). Event day E = each month's standard
a.m.-settled index expiry: the 3rd Friday, or the preceding session when that Friday is an exchange holiday (draft
§4). For each symbol and each leg (prior close → open, open → close) it reports n, mean, sd, t and hit rate on E,
on other Fridays and on all other sessions, plus E minus other Fridays (Welch t) and a quarterly / off-quarter split.

  PYTHONPATH=src python scripts/measure_3fps_expiry.py [--out <summary.json>]
"""
from __future__ import annotations

import argparse
import json
import math

import pandas as pd

DEV_START, DEV_END = pd.Timestamp("2016-01-04"), pd.Timestamp("2022-12-30")


def expiry_sessions(sessions: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Each month's a.m. expiry session: the 3rd Friday, or the last session before it if it isn't one."""
    s = pd.DatetimeIndex(sessions).sort_values()
    out = []
    for p in pd.period_range(s.min(), s.max(), freq="M"):
        first = p.start_time
        fri = first + pd.Timedelta(days=(4 - first.weekday()) % 7 + 14)
        prior = s[s <= fri]
        if len(prior) and prior[-1].to_period("M") == p and fri <= s.max():
            out.append(prior[-1])
    return pd.DatetimeIndex(out)


def _stats(x: pd.Series) -> dict:
    x = x.dropna()
    n = len(x)
    sd = float(x.std()) if n > 1 else float("nan")
    return {"n": n, "mean_bps": float(x.mean() * 1e4), "sd_bps": sd * 1e4,
            "t": float(x.mean() / (sd / math.sqrt(n))) if n > 1 and sd > 0 else float("nan"),
            "hit_pos": float((x > 0).mean())}


def _diff(a: pd.Series, b: pd.Series) -> dict:
    a, b = a.dropna(), b.dropna()
    se = math.sqrt(a.var() / len(a) + b.var() / len(b))
    d = float(a.mean() - b.mean())
    return {"diff_bps": d * 1e4, "welch_t": d / se if se > 0 else float("nan")}


def measure(bars: pd.DataFrame) -> dict:
    """bars: daily `open`/`close` indexed by DEV session. Legs: overnight = prior close → open; day = open → close."""
    b = bars.sort_index()
    if b.index.max() > DEV_END:
        raise ValueError("bars past DEV end: the holdout is locked")
    legs = {"overnight": b["open"] / b["close"].shift(1) - 1, "open_to_close": b["close"] / b["open"] - 1}
    ev = expiry_sessions(b.index)
    is_ev = b.index.isin(ev)
    is_fri = (b.index.day_of_week == 4) & ~is_ev
    rest = ~is_ev & ~is_fri
    quarterly = is_ev & b.index.month.isin([3, 6, 9, 12])
    off_q = is_ev & ~b.index.month.isin([3, 6, 9, 12])
    out: dict = {"events": [str(d.date()) for d in ev if d.day_of_week != 4], "n_events": int(is_ev.sum())}
    for name, r in legs.items():
        out[name] = {"expiry": _stats(r[is_ev]), "other_fridays": _stats(r[is_fri]), "other_days": _stats(r[rest]),
                     "expiry_minus_other_fridays": _diff(r[is_ev], r[is_fri]),
                     "expiry_minus_all_other": _diff(r[is_ev], r[~is_ev]),
                     "quarterly": _stats(r[quarterly]), "off_quarter": _stats(r[off_q]),
                     "expiry_per_year_mean_bps": (r[is_ev].groupby(b.index[is_ev].year).mean() * 1e4).round(1)
                     .to_dict()}
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", default=None)
    a = p.parse_args(argv)
    from alpha_bot.data.minute import load_daily_auction_bars

    res = {}
    for sym in ("SPY", "QQQ"):
        bars = load_daily_auction_bars(sym, DEV_START.date(), DEV_END.date())
        res[sym] = measure(bars.loc[DEV_START:DEV_END])
    text = json.dumps(res, indent=1, default=str)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text)
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
