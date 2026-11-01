"""Slot audit (ISSUES.md, 2026-11-01 "Slot audit rule" + its amendment): daily-return correlations of the
paper slots' strategies on DEV and PRE_DEV, from saved frozen-spec returns in research/trials.csv (no new
backtests, nothing after 2022).

    PYTHONPATH=src .venv/bin/python scripts/slot_audit.py

Rule (pre-stated): a pair with corr > 0.90 on BOTH periods is redundant. Within the pair, the member with
the higher mean correlation to the other slots (over both periods) is the candidate to move to virtual;
ties (|diff| < 0.005) keep the older slot. Amendment (pre-stated before slot5 was computed): a candidate
keeps its account if it answers a real-account question no other remaining real slot answers: (a) it is on
the go-live path (GO_LIVE G3 needs its own paper shadow test) or (b) it trades instruments no remaining
real slot trades. Then the other member of the pair is the one that moves, unless it is exempt too (the
pair is then kept). Applied iteratively on the remaining slots. slot4 (day-trade lab) is out of scope.
"""
from __future__ import annotations

import itertools

import pandas as pd

from alpha_bot.backtest.validation import load_returns

THRESHOLD, TIE = 0.90, 0.005
ETF7 = {"SPY", "EFA", "IEF", "TLT", "GLD", "DBC", "BIL"}
# slot -> (strategy, instruments traded, on the go-live path)
SLOTS = {
    "slot1": ("spy_voltarget", {"SPY", "BIL"}, True),            # champion (G3)
    "slot2": ("b1_trend_blend", ETF7, False),                     # no holdout look left for the family
    "slot3": ("spy_carver", {"SPY", "BIL"}, False),
    "slot5": ("core_growth", ETF7 | {"UPRO", "EFO", "TYD", "TMF", "UGL"}, True),   # R7-1 passed its bar
    "slot6": ("core_portfolio", ETF7, False),                     # holdout look #2 failed
}
DEV = (pd.Timestamp("2016-01-04"), pd.Timestamp("2022-12-30"))
PRE = (pd.Timestamp("2007-02-28"), pd.Timestamp("2015-12-31"))
# saved returns of each frozen spec (research/trials.csv returns_hash). 5 bps rows, except core_growth DEV,
# whose only DEV row is 10 bps (a cost level changes daily returns by a near-constant, not their correlation)
# and core_growth PRE_DEV, a 1993-2015 row cut to the common window.
HASHES = {
    "DEV 2016-01-04..2022-12-30": (DEV, {"slot1": "657c24e99767c9f8", "slot2": "ffc4281fefd2bd62",
                                         "slot3": "8d07ebc9be4973c4", "slot5": "1ead0112dd211c7d",
                                         "slot6": "d717f64b5acd2921"}),
    "PRE_DEV 2007-02-28..2015-12-31": (PRE, {"slot1": "0131216d66f32d68", "slot2": "ea50d400ffc67408",
                                             "slot3": "af07aa6c73f3a98f", "slot5": "2e995943ab1c1140",
                                             "slot6": "37de0f2fbb66696d"}),
}
ORDER = ["slot1", "slot2", "slot3", "slot5", "slot6"]   # age / seniority (slot1 = champion)


def corr_tables() -> dict[str, pd.DataFrame]:
    out = {}
    for period, ((a, b), hs) in HASHES.items():
        r = pd.DataFrame({s: load_returns(h)["ret"] for s, h in hs.items()})
        r = r.loc[a:b].dropna()
        c = r.corr()
        c.attrs["n"] = len(r)
        out[period] = c
    return out


def real_question(s: str, live: list[str]) -> str | None:
    """The real-account question only `s` answers among the `live` slots (amendment (a)/(b)), or None."""
    if SLOTS[s][2]:
        return "(a) go-live shadow test (GO_LIVE G3)"
    others = set().union(*(SLOTS[o][1] for o in live if o != s))
    own = SLOTS[s][1] - others
    return f"(b) only real fills of {sorted(own)}" if own else None


def decide(tables: dict[str, pd.DataFrame], slots: list[str], exemptions: bool = True) -> list[tuple[str, str]]:
    """Iterative rule; returns [(moved slot or 'kept', reason)]."""
    out: list[tuple[str, str]] = []
    live = list(slots)
    kept_pairs: set[tuple[str, str]] = set()
    while True:
        pairs = [(a, b) for a, b in itertools.combinations(live, 2) if (a, b) not in kept_pairs
                 and all(t.loc[a, b] > THRESHOLD for t in tables.values())]
        if not pairs:
            return out

        def mean_corr(s: str) -> float:
            vals = [t.loc[s, o] for t in tables.values() for o in live if o != s]
            return sum(vals) / len(vals)

        a, b = max(pairs, key=lambda p: min(t.loc[p[0], p[1]] for t in tables.values()))
        ma, mb = mean_corr(a), mean_corr(b)
        if abs(ma - mb) < TIE:
            cand = max(a, b, key=ORDER.index)
        else:
            cand = a if ma > mb else b
        other = b if cand == a else a
        why = f"pair {a}/{b} > {THRESHOLD} on both periods; mean corr {a} {ma:.3f}, {b} {mb:.3f}"
        if exemptions and (q := real_question(cand, live)):
            q2 = real_question(other, live)
            if q2:
                kept_pairs.add((a, b))
                out.append(("kept", f"{why}; both answer a real-only question: {cand} {q}, {other} {q2}"))
                continue
            out.append((other, f"{why}; candidate {cand} is exempt: {q}"))
            live.remove(other)
            continue
        out.append((cand, why))
        live.remove(cand)


def main() -> None:
    tables = corr_tables()
    for period, c in tables.items():
        lab = {s: f"{s} {SLOTS[s][0]}" for s in c.columns}
        print(f"\n{period} (n = {c.attrs['n']} days)")
        print(c.rename(index=lab, columns=lab).round(3).to_string())
    for label, ex in (("literal rule (no exemptions)", False), ("rule + pre-stated amendment", True)):
        print(f"\n{label}:")
        for s, why in decide(tables, ORDER, ex) or [("-", "no redundant pair")]:
            print(f"  {'move to virtual: ' + s if s != 'kept' else 'kept'} ({SLOTS.get(s, ('',))[0]}): {why}")


if __name__ == "__main__":
    main()
