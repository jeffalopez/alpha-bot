"""Intraday backtester for single-instrument day strategies (minute bars, flat every night).

Timing convention (the no-look-ahead contract):
- Minute bar `m` of a session starts at `open + m` minutes and closes at `open + m + 1`.
- A decision at clock time T (e.g. 15:30) may use only bars that have *closed* by T, i.e.
  bars `m < T − open`. The "price at T" is the close of bar `T − open − 1`.
- The order fills at the **open of bar `T − open`** (the first trade at/after T), never at the
  signal price. Market-on-close exits fill at the close of the last regular-session bar
  (15:59 on a normal day, 12:59 on a half-day) and pay an extra `moc_extra_bps`.

Costs: `cost_bps` per side (spread + slippage, ≥ 2 bps) on every fill, plus `moc_extra_bps`
on MOC fills. Fractional shares, |weight| ≤ 1 (no leverage), every position closed by the
session's end, so equity is only exposed intraday. Shorts are allowed *for research only*:
the bot's risk policy is long-only (ARCHITECTURE.md → Risk policy).

Output is a daily equity series (one point per session close) so `reports/metrics.py` and
the PSR/DSR/registry tools in `backtest/research.py` work unchanged.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from alpha_bot.backtest.research import (
    DEV,
    HoldoutViolation,
    _metrics_row,
    log_trial,
    per_year_metrics,
    probabilistic_sharpe,
    return_moments,
    sharpe_per_period,
)
from alpha_bot.reports.metrics import Metrics, compute_metrics

MIN_COST_BPS = 2.0
MOC_EXTRA_BPS = 1.0


# ===================================================================== minute panel
@dataclass
class MinutePanel:
    """Sessions × minute-of-session matrices for one instrument (NaN past an early close).

    Built from `data.minute.session_grid` output. `n_minutes[s]` is the session length (390, or
    210 on a half-day); `opens_at[s]` the tz-aware session open.
    """
    symbol: str
    open: pd.DataFrame
    high: pd.DataFrame
    low: pd.DataFrame
    close: pd.DataFrame
    volume: pd.DataFrame
    vwap: pd.DataFrame
    opens_at: pd.Series
    n_minutes: pd.Series

    @classmethod
    def from_grid(cls, grid: pd.DataFrame, symbol: str = "") -> MinutePanel:
        if len(grid) and pd.Timestamp(grid["session"].max()) > DEV[1]:
            raise HoldoutViolation("minute data past DEV end reached the intraday backtester")
        def piv(col):
            return grid.pivot(index="session", columns="minute", values=col).sort_index()
        vw = grid["vwap"].where(grid["volume"] > 0, grid["close"]) if "vwap" in grid else grid["close"]
        g = grid.assign(vwap=vw.fillna(grid["close"]))
        n = g.groupby("session")["minute"].max() + 1
        opens_at = pd.Series(g.index, index=g["session"].to_numpy()).groupby(level=0).min()
        return cls(symbol, piv("open"), piv("high"), piv("low"), piv("close"), piv("volume"),
                   g.pivot(index="session", columns="minute", values="vwap").sort_index(),
                   opens_at.sort_index(), n.sort_index().astype(int))

    @property
    def sessions(self) -> pd.DatetimeIndex:
        return pd.DatetimeIndex(self.close.index)

    def session_close(self) -> pd.Series:
        """Close of the last regular-session bar of each session (the MOC / daily close proxy)."""
        c = self.close.to_numpy()
        last = self.n_minutes.to_numpy() - 1
        return pd.Series(c[np.arange(len(c)), last], index=self.sessions)

    def session_open(self) -> pd.Series:
        return self.open[0]

    def minute_of(self, clock: str) -> pd.Series:
        """Per session: the minute index of bar starting at wall-clock `clock` ("HH:MM", New York)."""
        out = {}
        for s, o in self.opens_at.items():
            t = pd.Timestamp(f"{s.date()} {clock}").tz_localize(o.tz)
            out[s] = int((t - o) / pd.Timedelta(minutes=1))
        return pd.Series(out).reindex(self.sessions)

    def price_before(self, minute: pd.Series | int) -> pd.Series:
        """Per session: close of bar `minute − 1` (last price known at the start of bar `minute`)."""
        m = pd.Series(minute, index=self.sessions) if np.isscalar(minute) else minute.reindex(self.sessions)
        c = self.close.to_numpy()
        idx = m.to_numpy().astype(int) - 1
        ok = (idx >= 0) & (idx < self.n_minutes.to_numpy())
        vals = np.full(len(c), np.nan)
        vals[ok] = c[np.arange(len(c))[ok], idx[ok]]
        return pd.Series(vals, index=self.sessions)

    def vwap_before(self) -> pd.DataFrame:
        """VWAP using bars 0..m−1, aligned at column m (so column m is known at the start of bar m)."""
        pv = (self.vwap * self.volume).cumsum(axis=1)
        v = self.volume.cumsum(axis=1)
        vw = (pv / v.replace(0, np.nan)).shift(1, axis=1)
        return vw


# ===================================================================== backtest
@dataclass
class IntradayResult:
    equity: pd.Series            # session-close equity, first point = starting capital (the close before
    #                              the window; if the window starts on the panel's first session, that
    #                              session is the base: its P&L is in equity[0] and not in `returns`)
    returns: pd.Series
    trades: pd.DataFrame         # one row per trade with fills, net return and costs
    sessions_in_window: int
    total_costs: float
    params: dict = field(default_factory=dict)

    @property
    def pct_days_traded(self) -> float:
        if self.sessions_in_window == 0:
            return 0.0
        return self.trades["session"].nunique() / self.sessions_in_window if len(self.trades) else 0.0

    @property
    def avg_trade_return(self) -> float:
        return float(self.trades["net_return"].mean()) if len(self.trades) else 0.0


TRADE_COLUMNS = ["session", "entry_minute", "exit_minute", "weight"]


def run_intraday(panel: MinutePanel, trades: pd.DataFrame, *, start: pd.Timestamp | str | None = None,
                 end: pd.Timestamp | str | None = None, cost_bps: float = MIN_COST_BPS,
                 moc_extra_bps: float = MOC_EXTRA_BPS, initial_cash: float = 100_000.0) -> IntradayResult:
    """Simulate `trades` (columns session, entry_minute, exit_minute, weight).

    entry_minute: fill at that bar's open. exit_minute: fill at that bar's open, or NaN/None
    for market-on-close (last bar's close + `moc_extra_bps`). weight in [−1, 1] of current
    equity. Trades in one session must not overlap; several sequential trades compound.
    """
    if cost_bps < MIN_COST_BPS:
        raise ValueError(f"cost_bps must be ≥ {MIN_COST_BPS} per side for intraday research")
    sessions = panel.sessions
    start = sessions[0] if start is None else pd.Timestamp(start)
    end = sessions[-1] if end is None else pd.Timestamp(end)
    if end > DEV[1]:
        raise HoldoutViolation("intraday backtest end is inside the holdout")
    window = sessions[(sessions >= start) & (sessions <= end)]
    if len(window) == 0:
        raise ValueError("no sessions in window")
    t = trades.copy() if len(trades) else pd.DataFrame(columns=TRADE_COLUMNS)
    t["session"] = pd.to_datetime(t["session"])
    t = t[(t["session"] >= window[0]) & (t["session"] <= window[-1])]
    t = t.sort_values(["session", "entry_minute"]).reset_index(drop=True)

    c_side, c_moc = cost_bps / 1e4, (cost_bps + moc_extra_bps) / 1e4
    opens, closes = panel.open, panel.close
    nmin = panel.n_minutes
    rows = []
    day_mult: dict[pd.Timestamp, float] = {}
    day_cost_frac: dict[pd.Timestamp, float] = {}
    for sess, g in t.groupby("session", sort=True):
        n = int(nmin.loc[sess])
        mult, cost_frac, busy_until = 1.0, 0.0, -1
        for r in g.itertuples(index=False):
            w = float(r.weight)
            if not math.isfinite(w) or abs(w) > 1.0 + 1e-12:
                raise ValueError(f"invalid weight {w} on {sess.date()} (|w| ≤ 1, no leverage)")
            if w == 0:
                continue
            e = int(r.entry_minute)
            moc = r.exit_minute is None or bool(pd.isna(r.exit_minute))
            x = n if moc else int(r.exit_minute)
            if not (0 <= e < n) or not (e < x <= n) or e < busy_until:
                raise ValueError(f"bad trade timing on {sess.date()}: entry {e}, exit {x}, session {n} bars")
            busy_until = x
            px_e = float(opens.at[sess, e])
            px_x = float(closes.at[sess, n - 1]) if moc else float(opens.at[sess, x])
            cx = c_moc if moc else c_side
            if w > 0:
                fill_e, fill_x = px_e * (1 + c_side), px_x * (1 - cx)
                gross = abs(w) * (px_x / px_e - 1)
                net = abs(w) * (fill_x / fill_e - 1)
            else:
                fill_e, fill_x = px_e * (1 - c_side), px_x * (1 + cx)
                gross = abs(w) * (1 - px_x / px_e)
                net = abs(w) * (1 - fill_x / fill_e)
            cost_frac += mult * (gross - net)
            mult *= 1 + net
            rows.append({"session": sess, "entry_minute": e, "exit_minute": x, "moc": moc, "weight": w,
                         "entry_price": px_e, "exit_price": px_x, "entry_fill": fill_e, "exit_fill": fill_x,
                         "gross_return": gross, "net_return": net})
        day_mult[sess] = mult
        day_cost_frac[sess] = cost_frac

    base_idx = sessions.get_loc(window[0])
    idx = sessions[max(0, base_idx - 1): sessions.get_loc(window[-1]) + 1]
    mults = pd.Series([day_mult.get(s, 1.0) for s in idx], index=idx)   # trades are already window-only
    equity = initial_cash * mults.cumprod()
    prev_eq = equity.shift(1).fillna(initial_cash)
    total_costs = float(sum(prev_eq.loc[s] * f for s, f in day_cost_frac.items()))
    return IntradayResult(equity, equity.pct_change().dropna(), pd.DataFrame(rows), len(window), total_costs,
                          {"cost_bps": cost_bps, "moc_extra_bps": moc_extra_bps})


def bench_equity(panel: MinutePanel, index: pd.DatetimeIndex, initial_cash: float = 100_000.0) -> pd.Series:
    """Buy-and-hold of the panel's instrument on session closes over `index` (no costs: ~1 bp once)."""
    c = panel.session_close().reindex(index)
    return initial_cash * c / c.iloc[0]


# ===================================================================== reporting / registry
@dataclass
class IntradayReport:
    name: str
    params: dict
    result: IntradayResult
    metrics: Metrics
    bench_metrics: Metrics
    per_year: pd.DataFrame
    corr_spy: float
    psr: float
    sr_per_period: float
    skew: float
    kurt: float
    trial: dict | None


def evaluate(name: str, params: dict, res: IntradayResult, spy_bench: pd.Series, *, kind: str = "dev",
             log: bool = True, registry=None, universe: str = "", notes: str = "") -> IntradayReport:
    """Metrics vs SPY B&H over the same window, PSR, per-year, correlation; logs the trial."""
    beq = spy_bench.reindex(res.equity.index)
    m, bm = compute_metrics(res.equity, beq), compute_metrics(beq)
    sk, ku = return_moments(res.returns)
    sr = sharpe_per_period(res.returns)
    psr = probabilistic_sharpe(sr, len(res.returns), sk, ku)
    corr = float(res.returns.corr(beq.pct_change().dropna()))
    row = None
    if log:
        r = _metrics_row(name, params, kind, res.equity, beq, m, bm, None, params.get("cost_bps", MIN_COST_BPS),
                         universe, notes)
        r["total_costs"] = round(res.total_costs, 2)
        r["annual_turnover"] = round(2 * res.trades["weight"].abs().sum() / (len(res.returns) / 252), 1) \
            if len(res.trades) else 0.0
        row = log_trial(r, registry)
    return IntradayReport(name, params, res, m, bm, per_year_metrics(res.equity, beq), corr, psr, sr, sk, ku, row)
