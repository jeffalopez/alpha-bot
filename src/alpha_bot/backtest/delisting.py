"""Delisting haircut: a conservative exit price for names that stop trading in a bankruptcy.

The vector engine exits a held name at its **last close** once its bars end. That is fair for
acquisitions (holders get the deal price, close to the last trade) but optimistic for
bankruptcies, where the last exchange print is often well above what holders end up with
(OTC "Q" trading, then cancellation).

`apply_delisting_haircut()` is a pure data transformation, so the engine is unchanged. For
every instrument whose bars end **before** the panel's last session and that looks like a
failure, it appends one synthetic bar on the next session with close = last close ×
(1 − haircut), no open (so no new fill can happen at a real price) and no universe
membership. The engine then marks the position at that price and force-exits it there on the
following session. A name "looks like a failure" when:

* its last **raw** (unadjusted) close is below `min_price` ($5), or
* its ticker ends in "Q" (≥ 5 letters, the OTC bankruptcy suffix), or
* it is in `KNOWN_BANKRUPTCIES` and its bars ended in or after the bankruptcy year.

Everything else is treated as an acquisition and exits at its last close. The rule is
conservative: a cheap stock taken over for cash (e.g. AKS by Cleveland-Cliffs at ~$1.6 in
2020) gets the haircut too.

Optional EDGAR evidence (`end_reason=data.delisted.end_reason`, used by SM-1 since 2026-10-31):
an 8-K Item 1.03 bankruptcy always triggers the haircut, and a merger classification overrides the
price rule only (not the Q-ticker or known-bankruptcy rules). Without it the rule is unchanged.

Haircut by end reason (2026-11-18, opt-in so every logged result still reproduces): `haircut_by_reason`
maps an EDGAR end reason to its own haircut. `EDGAR_HAIRCUTS` = 55% for an 8-K Item 1.03 bankruptcy
(Shumway-Warther 1999: a −55% return corrects CRSP's missing performance-related Nasdaq delisting returns;
Shumway 1997: those returns are large and negative on NYSE/AMEX too). Price / Q-ticker / known-bankruptcy
hits without a mapped reason keep `haircut` (30%); a merger never gets one. `edgar_end_reason` is the
fail-soft lookup (`data.delisted.end_reason`, None on any error). Research default for NEW
pre-registrations (Claude, 2026-11-18): `end_reason=edgar_end_reason, haircut_by_reason=EDGAR_HAIRCUTS` on
`load_universe(..., tag="v2")` panels (research/topics/survivorship-universe.md → Research defaults).

Only use this on panels already clipped to the research window: "stops trading" must mean
"stops before the window ends", which is known at the time.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels

# base ticker → year of the bankruptcy filing / equity cancellation (large US names, 2016–2023)
KNOWN_BANKRUPTCIES: dict[str, int] = {
    "SHLD": 2018, "WIN": 2019, "PCG": 2019, "JCP": 2020, "FTR": 2020, "HTZ": 2020, "CHK": 2020, "WLL": 2020,
    "DNR": 2020, "OAS": 2020, "GPOR": 2020, "VAL": 2020, "NBR": 2020, "WFT": 2019, "CBL": 2020, "MNK": 2020,
    "SIVB": 2023, "FRC": 2023, "SBNY": 2023, "BBBY": 2023, "RAD": 2023,
}
DEFAULT_HAIRCUT = 0.30
# per EDGAR end reason (opt-in): an 8-K Item 1.03 bankruptcy is the clearest "performance" delisting
EDGAR_HAIRCUTS: dict[str, float] = {"bankruptcy": 0.55}


def edgar_end_reason(instrument: str, last_date: pd.Timestamp) -> str | None:
    """`data.delisted.end_reason`, fail-soft: a lookup failure (no table, bad row) means "no evidence"."""
    try:
        from alpha_bot.data.delisted import end_reason
        return end_reason(instrument, last_date)
    except Exception:  # noqa: BLE001 - must never stop a backtest; the price rule still applies
        return None


def classify_delistings(panels: Panels | pd.DataFrame, raw_close: pd.DataFrame, min_price: float = 5.0,
                        end_reason: Callable[[str, pd.Timestamp], str | None] | None = None) -> pd.DataFrame:
    """One row per instrument whose bars end before the panel's last session:
    last date, last raw close, EDGAR end reason (if `end_reason` is given), reason ("" = treated as
    acquisition).

    With `end_reason` (e.g. `data.delisted.end_reason`, called as f(instrument, last_date)), EDGAR
    evidence refines the price rule: "bankruptcy" always gets the haircut, and "merger" overrides the
    raw-close < `min_price` trigger (a cheap stock bought out for cash is paid the deal price). The Q
    ticker and `KNOWN_BANKRUPTCIES` triggers are kept either way. `panels` may also be a close panel."""
    close = panels.close if isinstance(panels, Panels) else panels
    end = close.index[-1]
    rows = []
    for s in close.columns:
        lv = close[s].last_valid_index()
        if lv is None or lv >= end:
            continue
        base = s.split("~")[0]
        rc = raw_close[s].loc[:lv].dropna() if s in raw_close.columns else pd.Series(dtype=float)
        last_raw = float(rc.iloc[-1]) if len(rc) else float("nan")
        edgar = end_reason(s, lv) if end_reason is not None else None
        reason = ""
        if edgar == "bankruptcy":
            reason = "EDGAR bankruptcy (8-K 1.03)"
        elif last_raw < min_price and edgar != "merger":
            reason = f"raw close {last_raw:.2f} < {min_price:g}"
        elif len(base) >= 5 and base.endswith("Q"):
            reason = "Q ticker"
        elif base in KNOWN_BANKRUPTCIES and lv.year >= KNOWN_BANKRUPTCIES[base]:
            reason = f"known bankruptcy {KNOWN_BANKRUPTCIES[base]}"
        rows.append({"instrument": s, "last_date": lv, "last_raw_close": last_raw, "end_reason": edgar,
                     "reason": reason})
    cols = ["instrument", "last_date", "last_raw_close", "end_reason", "reason"]
    return pd.DataFrame(rows, columns=cols).set_index("instrument")


def _with_haircuts(info: pd.DataFrame, haircut: float, haircut_by_reason: dict[str, float] | None) -> pd.DataFrame:
    by = haircut_by_reason or {}
    info["haircut"] = [(float(by.get(e, haircut)) if isinstance(e, str) else float(haircut)) if r else 0.0
                       for e, r in zip(info["end_reason"], info["reason"], strict=True)]
    return info


def delisting_haircuts(close: pd.DataFrame, raw_close: pd.DataFrame, haircut: float = DEFAULT_HAIRCUT,
                       min_price: float = 5.0, end_reason: Callable[[str, pd.Timestamp], str | None] | None = None,
                       haircut_by_reason: dict[str, float] | None = None) -> pd.Series:
    """instrument → haircut for every failed delisting in `close` (same rules as `apply_delisting_haircut`;
    names treated as acquisitions are left out). For harnesses that cash out at the last close themselves,
    e.g. the event-study CARs (`backtest/events.abnormal_paths(delist_haircut=...)`)."""
    for k, v in {"default": haircut, **(haircut_by_reason or {})}.items():
        if not 0.0 <= float(v) <= 1.0:
            raise ValueError(f"haircut for {k!r} must be in [0, 1], got {v}")
    info = _with_haircuts(classify_delistings(close, raw_close, min_price, end_reason), haircut, haircut_by_reason)
    return info.loc[info["reason"] != "", "haircut"].astype(float)


def apply_delisting_haircut(panels: Panels, raw_close: pd.DataFrame, haircut: float = DEFAULT_HAIRCUT,
                            min_price: float = 5.0,
                            end_reason: Callable[[str, pd.Timestamp], str | None] | None = None,
                            haircut_by_reason: dict[str, float] | None = None
                            ) -> tuple[Panels, pd.DataFrame]:
    """Return (panels with a haircut bar appended for failed delistings, classification table).
    `end_reason`: optional EDGAR classifier, see `classify_delistings`. `haircut_by_reason`: optional
    {EDGAR end reason: haircut} for names that get a haircut (others keep `haircut`). The table gains a
    `haircut` column (0 for names treated as acquisitions)."""
    for k, v in {"default": haircut, **(haircut_by_reason or {})}.items():
        if not 0.0 <= float(v) <= 1.0:
            raise ValueError(f"haircut for {k!r} must be in [0, 1], got {v}")
    info = _with_haircuts(classify_delistings(panels, raw_close, min_price, end_reason), haircut, haircut_by_reason)
    hit = info[info["reason"] != ""]
    if hit.empty:
        return panels, info
    o, h, lo, c, v = (x.copy() for x in (panels.open, panels.high, panels.low, panels.close, panels.volume))
    uni = panels.universe.copy() if panels.universe is not None else None
    idx = c.index
    for s, r in hit.iterrows():
        i = idx.get_loc(r["last_date"]) + 1
        d = idx[i]
        px = float(c.at[r["last_date"], s]) * (1 - float(r["haircut"]))
        c.at[d, s], h.at[d, s], lo.at[d, s], v.at[d, s] = px, px, px, 0.0
        o.at[d, s] = np.nan
        if uni is not None:
            uni.at[d, s] = False
    return replace(panels, open=o, high=h, low=lo, close=c, volume=v, universe=uni,
                   meta={**panels.meta, "delisting_haircut": haircut}), info
