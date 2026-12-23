"""FWD-TLH: tax-loss harvesting on a one-fund S&P 500 core, as a virtual-runner adapter (forward only).

Pre-registered in research/prereg/fwd_tlh_2026-12.md (rule, pair and bars frozen there). Virtual only: never on a
paper or live account, no orders. Same interface as the paper engine's adapters (`decide` → `Decision`), used by
`execution/virtual.py` for ``strategy: tlh_swap`` entries.

Rule (whole position, so it works at a FIFO-only broker like Alpaca; research/results/tlh_2026-11.md "position
mode" captured the per-lot benefit):
- Bootstrap: 100% (``weight``) in ``primary`` (SPY), bought at the open after the start close.
- At each close, if the held fund's close is ≥ ``threshold`` (5%) below its cost (the open it was bought at), sell
  all of it at the next open and buy the other fund of the pair (``alternate``, SCHX: Dow Jones US Large-Cap Total
  Stock Market index, a different index from the S&P 500, so not "substantially identical" in practice; same-index
  swaps like SPY↔VOO are the gray zone this avoids, research/topics/tax-aware.md §1).
- A fund sold at a loss is not bought back for ``wash_days`` (31) calendar days, so the loss is never washed: a
  harvest whose target fund was loss-sold less than 31 days before the fill is skipped (and re-checked each close).
- Otherwise hold: no swap back at a gain (that would realize a short-term gain), so the alternate is held until
  it is itself harvested.

The adapter is stateless: every `decide(t)` replays the rule from ``start`` on the window's prices (total-return
adjusted bars: a later back-adjustment scales a fund's whole history, so the "x% below cost" tests don't change),
which keeps the decision for each close the same on every run. The window must reach back to ``start``.
"""
from __future__ import annotations

import math

import pandas as pd

from alpha_bot.execution.live import Decision

TLH_SWAP = "tlh_swap"
LOOKBACK = 800
DEFAULTS = {"primary": "SPY", "alternate": "SCHX", "threshold": 0.05, "wash_days": 31, "weight": 1.0}


class TlhSwapAdapter:
    kind = "tlh"
    name = TLH_SWAP
    default_band = 0.01

    def __init__(self, params: dict, symbols: list[str]) -> None:
        extra = set(params) - set(DEFAULTS) - {"start"}
        if extra:
            raise ValueError(f"{TLH_SWAP}: unknown params {sorted(extra)}")
        p = {**DEFAULTS, **params}
        if "start" not in params:
            raise ValueError(f"{TLH_SWAP}: params.start (the entry's first decision close) is required")
        self.start = pd.Timestamp(str(params["start"]))
        self.primary, self.alternate = str(p["primary"]), str(p["alternate"])
        if self.primary == self.alternate:
            raise ValueError(f"{TLH_SWAP}: primary and alternate must differ")
        missing = {self.primary, self.alternate} - set(symbols)
        if missing:
            raise ValueError(f"{TLH_SWAP}: {sorted(missing)} not in the entry's symbols")
        self.threshold = float(p["threshold"])
        self.wash_days = int(p["wash_days"])
        self.weight = float(p["weight"])
        if not 0 < self.threshold < 1:
            raise ValueError(f"{TLH_SWAP}: threshold must be in (0, 1)")
        if self.wash_days < 31:
            raise ValueError(f"{TLH_SWAP}: wash_days must be ≥ 31 (the 30-day wash-sale window)")
        if not (math.isfinite(self.weight) and 0 < self.weight <= 1):
            raise ValueError(f"{TLH_SWAP}: weight must be in (0, 1] (no leverage)")

    def lookback(self) -> int:
        """Sessions of history per decision: the replay needs every session since `start`, and the test runs
        504 sessions (prereg §5), so 800 covers it with room (≈ 3.2 years)."""
        return LOOKBACK

    def other(self, s: str) -> str:
        return self.alternate if s == self.primary else self.primary

    def replay(self, bars: dict[str, pd.DataFrame], t: pd.Timestamp, calendar: pd.DatetimeIndex) -> dict:
        """The rule from `start` through the close of `t`: {held, basis, harvests: [(close, sold, bought, fill)],
        target} where target is the fund to hold after t's decision."""
        cal = pd.DatetimeIndex(calendar)
        sess = cal[(cal >= self.start) & (cal <= t)]
        if not len(sess) or sess[0] != self.start:
            raise ValueError(f"{TLH_SWAP}: start {self.start.date()} is not a session in the calendar")
        for s in (self.primary, self.alternate):
            df = bars.get(s)
            if df is None or not len(df) or df.index.min() > self.start:
                raise ValueError(f"{TLH_SWAP}: the window for {s} does not reach back to {self.start.date()}")
        held, basis, pending = self.primary, None, None        # pending = (fill session, fund to buy)
        loss_sold: dict[str, pd.Timestamp] = {}
        harvests: list[tuple[str, str, str, str]] = []
        for i, s in enumerate(sess):
            if i == 1:                                          # bootstrap fill at the first open after start
                basis = _px(bars, self.primary, s, "open")
            if pending is not None and pending[0] == s:
                loss_sold[held] = s
                held = pending[1]
                basis = _px(bars, held, s, "open")
                pending = None
            if basis is None or pending is not None:
                continue
            c = _px(bars, held, s, "close")
            if c is None or c > basis * (1 - self.threshold):
                continue
            later = cal[cal > s]
            if not len(later):
                continue
            nxt, to = later[0], self.other(held)
            if to in loss_sold and (nxt - loss_sold[to]).days < self.wash_days:
                continue                                        # buying `to` now would wash its own loss sale
            pending = (nxt, to)
            harvests.append((str(s.date()), held, to, str(nxt.date())))
        target = pending[1] if pending is not None else held
        return {"held": held, "basis": basis, "harvests": harvests, "target": target}

    def decide(self, bars, symbols, t, calendar, benchmark) -> Decision:
        r = self.replay(bars, pd.Timestamp(t), calendar)
        harvest_today = bool(r["harvests"]) and r["harvests"][-1][0] == str(pd.Timestamp(t).date())
        return Decision(t, harvest_today, t, {r["target"]: self.weight}, pd.Series(dtype=float), "on harvest")


def _px(bars: dict[str, pd.DataFrame], s: str, t: pd.Timestamp, col: str) -> float | None:
    df = bars.get(s)
    if df is None or t not in df.index:
        return None
    v = float(df.at[t, col])
    return v if math.isfinite(v) and v > 0 else None
