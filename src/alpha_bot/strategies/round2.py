"""Round-2 confirmation-track trials (pre-registered 2026-10-31, before any result).

Specs: `research/prereg/round2_stmom.md` (R2-1) and `research/prereg/round2_vixtarget.md`
(R2-2). Both are implemented exactly as registered; nothing here was tuned on results.

**R2-1 `stmom_top500_long`** (Medhat & Schmeling 2022, short-term momentum, long leg only).
At each month-end decision d (the last session of formation month M, with n sessions):
* window = sessions 1 … n−3 of month M (the last 3 sessions are skipped as the
  implementation lag); ≥ 15 valid closes required;
* `r` = adjusted close on session n−3 ÷ adjusted close on the last session of month M−1 − 1;
* `TO` = Σ volume over the window ÷ shares outstanding. Volume and shares are both on the
  panel's split basis: `inputs["shares"]` holds EDGAR shares (latest filing ≤ d − 1 day)
  multiplied by the split factor between their share-count date and the panel's end basis,
  so TO equals Σ raw volume ÷ split-adjusted shares (see `build_stmom_inputs`);
* eligible = in the point-in-time top-500 on d, not SIC 6000–6999, with r, TO and a market cap;
* long the names above the eligible median of r **and** above the eligible median of TO
  (independent splits); value-weighted by market cap at d (shares × raw close on d), 5% cap
  with the excess redistributed pro rata; held until the next month-end (fill at next open).

**R2-2 `spy_vixtarget`** (Božović 2024, VIX-managed exposure). σ̂_t = κ · mean(VIX close over
the 21 sessions ending at t) / 100; w = min(1, 0.16 / σ̂); traded only when |Δw| > 0.10
(the B1 machinery, `library._SpyTiming`); the rest in BIL (DEV) or the `CASH` T-bill index
(pre-DEV). κ is frozen in `KAPPA` below, estimated once on 1990–2015 (`estimate_kappa`).
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.library import (
    SIGMA_TARGET,
    TRADING_DAYS,
    _SpyTiming,
    hold_between,
    month_end_decisions,
)
from alpha_bot.strategies.signal import SignalStrategy, _cap_weights, register_signal

# ---------------------------------------------------------------- R2-2 constant (frozen)
# κ = median over 1990-01-02 … 2015-12-01 (every date t whose 21-session forward window ends
# ≤ 2015-12-31) of  realized_vol(t+1 … t+21) / (VIX_t / 100), where realized_vol is the sample
# std of S&P 500 daily total returns × √252 (SPY from 1993-01-29, VFINX spliced before) and
# VIX_t is FRED VIXCLS. Computed once on 2026-10-31 with
#   estimate_kappa(load_long_history(["SPY"], end="2015-12-31", extend=True)["SPY"]["close"],
#                  load_long_history(["VIX"], end="2015-12-31")["VIX"]["close"])
# → 0.746400… (n = 6,529 dates; mean 0.793; quartiles 0.616 / 0.902). Rounded to 4 d.p.
# Never re-estimated (pre-registration).
KAPPA = 0.7464
KAPPA_ESTIMATION = (pd.Timestamp("1990-01-01"), pd.Timestamp("2015-12-31"))
VIX_WINDOW = 21


def estimate_kappa(spx_close: pd.Series, vix_close: pd.Series, start: Any = KAPPA_ESTIMATION[0],
                   end: Any = KAPPA_ESTIMATION[1], horizon: int = VIX_WINDOW) -> tuple[float, int]:
    """(median of forward realized vol / implied vol, number of dates). Uses only data on
    [start, end]: both series are clipped first, so a forward window can't reach past `end`."""
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    px = spx_close.loc[start:end].dropna()
    r = px.pct_change(fill_method=None)
    fwd = r[::-1].rolling(horizon, min_periods=horizon).std()[::-1].shift(-1) * math.sqrt(TRADING_DAYS)
    iv = vix_close.loc[start:end].reindex(px.index) / 100.0
    ratio = (fwd / iv.where(iv > 0)).dropna()
    return float(ratio.median()), int(len(ratio))


@register_signal
class SpyVixTarget(_SpyTiming):
    """R2-2: SPY at w = min(1, σ_target / (κ · mean₂₁(VIX)/100)), evaluated daily, traded only
    when |Δw| > band. The panel must carry a `VIX` column (never traded: weight 0)."""
    name = "spy_vixtarget"
    default_params = {"sigma_target": SIGMA_TARGET, "vix_window": VIX_WINDOW, "kappa": KAPPA, "band": 0.10,
                      "cash_symbol": "BIL", "vix_symbol": "VIX"}

    def raw_exposure(self, data: Panels) -> tuple[pd.Series, None]:
        p = self.params
        vix = data.close[p["vix_symbol"]]
        sigma = p["kappa"] * vix.rolling(p["vix_window"], min_periods=p["vix_window"]).mean() / 100.0
        return (p["sigma_target"] / sigma.where(sigma > 0)).clip(upper=1.0), None


# ---------------------------------------------------------------- R2-1
def formation_windows(calendar: pd.DatetimeIndex, decisions: pd.DatetimeIndex, skip_last: int = 3
                      ) -> dict[pd.Timestamp, tuple[pd.Timestamp, pd.DatetimeIndex]]:
    """decision d → (last session of the previous month, sessions 1 … n−skip_last of d's month).
    Decisions without a previous month-end in `calendar` are dropped."""
    out = {}
    per = calendar.to_period("M")
    for d in decisions:
        m = calendar[per == d.to_period("M")]
        m = m[m <= d]
        prev = calendar[calendar < m[0]] if len(m) else calendar[:0]
        if len(prev) == 0 or len(m) <= skip_last:
            continue
        out[d] = (prev[-1], m[: len(m) - skip_last])
    return out


def stmom_signals(data: Panels, shares: pd.DataFrame, decisions: pd.DatetimeIndex, skip_last: int = 3,
                  min_sessions: int = 15) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(r, TO) panels on `decisions` × symbols. Uses only rows ≤ each decision."""
    cal = data.index
    wins = formation_windows(cal, decisions, skip_last)
    close, vol = data.close, data.volume
    sh = shares.reindex(columns=data.symbols)
    sh = sh.reindex(sh.index.union(pd.DatetimeIndex(list(wins)))).ffill()
    r = pd.DataFrame(np.nan, index=decisions, columns=data.symbols)
    to = r.copy()
    for d, (prev, win) in wins.items():
        c = close.loc[win]
        n_valid = c.notna().sum()
        ok = (n_valid >= min_sessions) & close.loc[prev].notna() & c.iloc[-1].notna()
        r.loc[d] = (c.iloc[-1] / close.loc[prev] - 1).where(ok)
        s = sh.loc[d] if d in sh.index else pd.Series(np.nan, index=data.symbols)
        to.loc[d] = (vol.loc[win].sum(min_count=1) / s.where(s > 0)).where(ok)
    return r, to


@register_signal
class StmomTop500Long(SignalStrategy):
    """R2-1: long high-turnover winners of the formation month (see module docstring).

    `fundamentals` = {"shares": month-end panel of split-basis shares, "mcap": month-end
    market cap, "non_financial": month-end bool panel (False = SIC 6000–6999)}, all
    point-in-time (built by `build_stmom_inputs`)."""
    name = "stmom_top500_long"
    rebalance = "monthly"
    default_params = {"skip_last": 3, "min_sessions": 15, "max_weight": 0.05}

    def decision_weights(self, data: Panels, fundamentals: dict) -> pd.DataFrame:
        p = self.params
        decisions = month_end_decisions(data)
        r, to = stmom_signals(data, fundamentals["shares"], decisions, p["skip_last"], p["min_sessions"])
        mcap = fundamentals["mcap"].reindex(index=decisions, columns=data.symbols)
        nonfin = fundamentals["non_financial"].reindex(index=decisions, columns=data.symbols)
        nonfin = nonfin.astype("boolean").fillna(False).astype(bool)
        uni = data.universe if data.universe is not None else data.close.notna()
        uni = uni.reindex(index=decisions, columns=data.symbols).astype("boolean").fillna(False).astype(bool)
        elig = uni & nonfin & r.notna() & to.notna() & (mcap > 0)
        rr, tt = r.where(elig), to.where(elig)
        sel = rr.gt(rr.median(axis=1), axis=0) & tt.gt(tt.median(axis=1), axis=0) & elig
        raw = mcap.where(sel, 0.0).fillna(0.0)
        tot = raw.sum(axis=1)
        w = raw.div(tot.where(tot > 0), axis=0).fillna(0.0)
        return pd.DataFrame(_cap_weights(w.to_numpy(), p["max_weight"]), index=w.index, columns=w.columns)

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        if fundamentals is None:
            raise ValueError(f"{self.name} needs fundamentals (shares, mcap, non_financial)")
        return hold_between(self.decision_weights(data, fundamentals), data.index)


# EDGAR share-count tags. Multi-class filers (META, MA, CMCSA, UPS, F, LEN...) tag their cover-page
# counts by class, which companyfacts omits, and some report a single class under
# CommonStockSharesOutstanding (C3.ai: 3.5M of ~100M), so the company-wide weighted-average
# basic count is a candidate too.
SHARE_TAGS = (("dei", "EntityCommonStockSharesOutstanding"), ("us-gaap", "CommonStockSharesOutstanding"),
              ("us-gaap", "WeightedAverageNumberOfSharesOutstandingBasic"))
PERIODIC = {"10-K", "10-K/A", "10-Q", "10-Q/A", "10-KT", "10-KT/A"}
FRESH_DAYS = 120                         # a count dated > 120 days before its filing is stale (pre-IPO etc.)
MAX_COUNT_AGE_DAYS = 400                 # no count at all if the latest one is older than this on d
MAX_SHARE_JUMP = math.log(10)            # > 10× vs the last accepted count = XBRL unit error
MCAP_BOUNDS = (1e8, 5e12)                # a top-500 US stock in 2016–2022 is inside this


def share_events(facts_json: list[dict]) -> pd.DataFrame:
    """One share count per periodic filing: DataFrame[filed, end, val, tag], sorted by filing.

    Per filing (accession): for each tag in `SHARE_TAGS`, its latest period end dated within
    `FRESH_DAYS` before the filing; the **largest** of those values wins (the company-wide
    count when a tag only covers one share class). `facts_json` = companyfacts JSONs of a CIK
    and its predecessors."""
    rows = []
    for raw in facts_json:
        facts = raw.get("facts", {})
        for tax, tag in SHARE_TAGS:
            for e in facts.get(tax, {}).get(tag, {}).get("units", {}).get("shares", []):
                if e.get("form") in PERIODIC and e.get("val", 0) and e["val"] > 0:
                    rows.append((e["accn"], tag, pd.Timestamp(e["end"]), pd.Timestamp(e["filed"]), float(e["val"])))
    if not rows:
        return pd.DataFrame(columns=["filed", "end", "val", "tag"])
    df = pd.DataFrame(rows, columns=["accn", "tag", "end", "filed", "val"])
    df = df[(df["filed"] - df["end"]).dt.days.between(0, FRESH_DAYS)]
    df = df.sort_values(["accn", "tag", "end"]).drop_duplicates(["accn", "tag"], keep="last")
    df = df.sort_values(["accn", "val"]).drop_duplicates("accn", keep="last")
    return df.sort_values(["filed", "end"])[["filed", "end", "val", "tag"]].reset_index(drop=True)


def build_stmom_inputs(panels: Panels, raw_close: pd.DataFrame, raw_volume: pd.DataFrame,
                       events: dict[str, pd.DataFrame], financial: set[str], dates: pd.DatetimeIndex,
                       lag_days: int = 1) -> tuple[dict[str, pd.DataFrame], dict]:
    """Point-in-time month-end inputs for `StmomTop500Long`, plus cleaning stats.

    * `events`: instrument → `share_events` frame. On decision d the latest filing with
      filed ≤ d − `lag_days` is used (none if its count is > `MAX_COUNT_AGE_DAYS` old).
    * split factor F_t = panel (split-adjusted) volume ÷ raw volume on session t: the product of
      splits after t up to the panel's basis date. Shares in the panel basis = count × F_b,
      with b the count's period end (F at the last session ≤ b). Then
      Σ panel volume / (count × F_b) = Σ raw volume_t / (count × splits between b and t), i.e.
      raw volume over split-adjusted shares; market cap on d = count × F_b / F_d × raw close_d.
      Only splits between b and d (both ≤ d) enter.
    * Split-timing ambiguity: filings made just after a split often restate the count on the
      new basis while dating it before the ex-date (e.g. GOOGL 20:1, July 2022). So both
      b = period end and b = filing date are tried, and the one closest (in log) to the last
      accepted panel-basis count is kept (period end when there is no history).
    * Unit errors: a count > 10× away from the last accepted one, or a market cap outside
      `MCAP_BOUNDS`, is dropped for that month (EIX, FOXA, YUM... have 10³–10⁶× XBRL errors).
      A new level is accepted once a second, different filing confirms it within ±50%, so one
      bad early value can't lock out the correct ones.
    """
    cols = list(panels.symbols)
    adj_vol = panels.volume
    cal = adj_vol.index
    rv = raw_volume.reindex(index=cal, columns=cols)
    F = (adj_vol / rv.where(rv > 0)).where(adj_vol > 0).ffill().bfill()
    rc = raw_close.reindex(index=cal, columns=cols)
    shares = pd.DataFrame(np.nan, index=dates, columns=cols)
    mcap = shares.copy()
    stats = {"jump_dropped": [], "mcap_dropped": [], "filing_basis": 0, "used": 0, "tags": {}}

    def f_at(f: pd.Series, t: pd.Timestamp) -> float:
        return float(f.iloc[max(cal.searchsorted(t, side="right") - 1, 0)])

    for inst in cols:
        ev = events.get(inst)
        if ev is None or ev.empty:
            continue
        f = F[inst]
        filed = ev["filed"].to_numpy(dtype="datetime64[ns]")
        prev, pending = np.nan, None          # pending = (filing index, value) of a rejected level
        for d in dates:
            if d not in cal:
                continue
            i = np.searchsorted(filed, np.datetime64(d - pd.Timedelta(days=lag_days)), side="right") - 1
            if i < 0:
                continue
            e = ev.iloc[i]
            px = rc.at[d, inst]
            if (d - e["end"]).days > MAX_COUNT_AGE_DAYS or not px > 0:
                continue
            fd = float(f.loc[d])
            cands = [(e["val"] * f_at(f, e["end"]), False), (e["val"] * f_at(f, e["filed"]), True)]
            cands = [(v, fb) for v, fb in cands if v > 0]
            if not cands or not fd > 0:
                continue
            if np.isnan(prev):
                v, fb = cands[0]
            else:
                v, fb = min(cands, key=lambda c: abs(math.log(c[0] / prev)))
                if abs(math.log(v / prev)) > MAX_SHARE_JUMP:
                    # a new level is accepted once a *different* filing confirms it (±50%)
                    if pending is not None and pending[0] != i and abs(math.log(v / pending[1])) < math.log(1.5):
                        pending = None
                    else:
                        if pending is None or pending[0] != i:
                            pending = (i, v)
                        stats["jump_dropped"].append((inst, str(d.date())))
                        continue
                else:
                    pending = None
            m = v / fd * px
            if not (MCAP_BOUNDS[0] <= m <= MCAP_BOUNDS[1]):
                stats["mcap_dropped"].append((inst, str(d.date())))
                continue
            prev = v
            shares.at[d, inst] = v
            mcap.at[d, inst] = m
            stats["used"] += 1
            stats["filing_basis"] += int(fb and cands[0][0] != v)
            stats["tags"][e["tag"]] = stats["tags"].get(e["tag"], 0) + 1
    non_fin = pd.DataFrame(True, index=dates, columns=cols)
    non_fin.loc[:, [c for c in cols if c in financial]] = False
    return {"shares": shares, "mcap": mcap, "non_financial": non_fin}, stats
