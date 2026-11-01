"""Slot audit (ISSUES.md, 2026-11-01 "Slot audit rule"): daily-return correlations of the paper slots'
strategies on DEV and PRE_DEV, from saved frozen-spec returns in research/trials.csv (no new backtests).

    PYTHONPATH=src .venv/bin/python scripts/slot_audit.py

Rule (pre-stated): a pair with corr > 0.90 on BOTH periods is redundant; the member with the higher mean
correlation to the other slots (over both periods) moves to virtual; ties (|diff| < 0.005) keep the older
slot. Applied iteratively on the remaining slots.
"""
from __future__ import annotations

import itertools

import pandas as pd

from alpha_bot.backtest.validation import load_returns

THRESHOLD, TIE = 0.90, 0.005
# slot -> strategy, and the saved 5-bps returns of its frozen spec per period (research/trials.csv rows)
SLOTS = {"slot1": "spy_voltarget", "slot2": "b1_trend_blend", "slot3": "spy_carver", "slot6": "core_portfolio"}
HASHES = {
    "DEV 2016-01-04..2022-12-30": {"slot1": "657c24e99767c9f8", "slot2": "ffc4281fefd2bd62",
                                   "slot3": "8d07ebc9be4973c4", "slot6": "d717f64b5acd2921"},
    "PRE_DEV 2007-02-28..2015-12-31": {"slot1": "0131216d66f32d68", "slot2": "ea50d400ffc67408",
                                       "slot3": "af07aa6c73f3a98f", "slot6": "37de0f2fbb66696d"},
}
ORDER = ["slot1", "slot2", "slot3", "slot6"]   # age / seniority (slot1 = champion)


def corr_tables() -> dict[str, pd.DataFrame]:
    out = {}
    for period, hs in HASHES.items():
        r = pd.DataFrame({s: load_returns(h)["ret"] for s, h in hs.items()}).dropna()
        c = r.corr()
        c.attrs["n"] = len(r)
        out[period] = c
    return out


def decide(tables: dict[str, pd.DataFrame], slots: list[str]) -> list[tuple[str, str]]:
    """Iterative rule; returns [(moved slot, reason)]."""
    moved = []
    live = list(slots)
    while True:
        pairs = [(a, b) for a, b in itertools.combinations(live, 2)
                 if all(t.loc[a, b] > THRESHOLD for t in tables.values())]
        if not pairs:
            return moved

        def mean_corr(s: str) -> float:
            vals = [t.loc[s, o] for t in tables.values() for o in live if o != s]
            return sum(vals) / len(vals)

        means = {s: mean_corr(s) for s in live}
        # the pair with the highest min-period correlation is resolved first
        a, b = max(pairs, key=lambda p: min(t.loc[p[0], p[1]] for t in tables.values()))
        if abs(means[a] - means[b]) < TIE:
            drop = max(a, b, key=ORDER.index)
        else:
            drop = a if means[a] > means[b] else b
        moved.append((drop, f"pair {a}/{b} > {THRESHOLD} on both periods; mean corr {a} {means[a]:.3f}, "
                            f"{b} {means[b]:.3f}"))
        live.remove(drop)


def main() -> None:
    tables = corr_tables()
    for period, c in tables.items():
        lab = {s: f"{s} {SLOTS[s]}" for s in c.columns}
        print(f"\n{period} (n = {c.attrs['n']} days)")
        print(c.rename(index=lab, columns=lab).round(3).to_string())
    print()
    for s, why in decide(tables, ORDER) or [("-", "no redundant pair")]:
        print(f"move to virtual: {s} ({SLOTS.get(s, '')}): {why}")


if __name__ == "__main__":
    main()
