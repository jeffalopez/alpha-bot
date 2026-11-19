"""Share-count sanity checks for market caps built from SEC filings (shared by research scripts).

Moved here 2026-11-18 from `scripts/tmb_investable.py` (TMB-I, where they were written and unit-tested) so every
value-weighted or turnover signal uses one definition. Rules, all point-in-time:

- `foreign_filer`: the latest periodic filing known at d is a 20-F / 40-F. Such filers report ordinary shares,
  not the ADSs that trade in the US (the ADS ratio is not in companyfacts), so a cap from their share count is
  wrong by the ratio; they are also outside CRSP share codes 10/11. Exclude them from cap-based work.
- `plausible`: a cap outside [$50M, $4T] is a unit error (thousands vs units, a wrong tag).
- `turnover_implausible`: median daily dollar volume above 50% of cap, or below 0.01% of cap (VSLR's 2020-08
  10-Q share count was 1,000× too large: a $3.9T cap trading 0.0014%/day), means the share count is in the
  wrong unit.

Known limit (research/topics/survivorship-universe.md → Share counts): companyfacts drops dimensional facts, so
multi-class filers that report `dei:EntityCommonStockSharesOutstanding` per class (GOOGL/GOOG, BRK, V before
2020, ...) have no total; the per-class counts are only in each filing's XBRL instance.
"""
from __future__ import annotations

import math

import pandas as pd

CAP_MIN, CAP_MAX = 50e6, 4e12
FPI_FORMS = frozenset({"20-F", "20-F/A", "40-F", "40-F/A"})


def foreign_filer(forms: pd.DataFrame | None, d: pd.Timestamp) -> bool:
    """True if the latest periodic filing known at d (filed ≤ d − 1 day) is a 20-F / 40-F.
    `forms`: one row per periodic filing with columns `filed` (sorted ascending) and `form`."""
    if forms is None or forms.empty:
        return False
    f = forms[forms["filed"] <= d - pd.Timedelta(days=1)]
    if f.empty:
        return False
    last = f[f["filed"] == f["filed"].iloc[-1]]["form"]
    return bool(last.isin(FPI_FORMS).any())


def plausible(cap: float) -> bool:
    return bool(math.isfinite(cap) and CAP_MIN <= cap <= CAP_MAX)


def turnover_implausible(cap: float, median_dollar_volume: float, max_daily: float = 0.5,
                         min_daily: float = 1e-4) -> bool:
    """Median daily dollar volume above `max_daily` × cap or below `min_daily` × cap: wrong share-count unit."""
    if not (math.isfinite(median_dollar_volume) and cap > 0):
        return False
    t = median_dollar_volume / cap
    return bool(t > max_daily or t < min_daily)


def cap_problem(cap: float, median_dollar_volume: float = float("nan")) -> str | None:
    """None if the cap passes both checks, else "implausible" or "turnover_implausible"."""
    if not plausible(cap):
        return "implausible"
    if turnover_implausible(cap, median_dollar_volume):
        return "turnover_implausible"
    return None
