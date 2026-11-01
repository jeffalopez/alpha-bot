"""Intraday (day-trading) research strategies for `backtest/intraday.py`.

Each strategy maps a `MinutePanel` to a trade list (session, entry_minute, exit_minute,
weight); exit_minute NaN means market-on-close. Every decision for a clock time T uses only
bars that closed by T (`MinutePanel.price_before`, `vwap_before`) and fills at the open of the
bar starting at T. Shorts appear only in the research long/short variants: the bot's risk
policy is long-only, so a deployable version would be the `long_only=True` variant.

Pre-registered specs (research/topics/results-intraday.md → Intraday):
- `intraday_momentum_gao` (Gao, Han, Li & Zhou 2018, JFE): r1 = prior session close → 10:00.
  Enter sign(r1) at the start of the last half-hour (15:30; 12:30 on half-days), exit MOC.
  `filtered=True`: trade only if |r1| > median |r1| of the prior 20 sessions.
- `noise_area_momentum` (Zarattini, Aziz & Barbon 2024): σ(m) = mean |close/open − 1| at
  minute m over the prior 14 sessions; UB = max(open, prev close)·(1+σ), LB = min(open, prev
  close)·(1−σ). Check at 10:00, 10:30, … (last check 30 min before the close): long if
  price > max(UB, VWAP), short if price < min(LB, VWAP); exit when price crosses back over
  VWAP at a check, else MOC. Exposure fixed at 1.0 (the paper levers up to 4×; we don't).

Round 2 (research/prereg/round2_intraday.md): **auction-only** strategies for
`backtest.intraday.run_auction`. Each returns an exposure frame indexed by session with columns
`day` (held open → close) and `night` (held close → next open), long-only weights in [0, 1].
Decisions use only prices known before the auction they trade in.
- `overnight_hold` (R2I-1): night = 1 every session (buy CLS, sell next OPG).
- `overnight_after_selloff` (R2I-2, Boyarchenko-Larsen-Whelan 2023): night = 1 when the
  15:00 → 15:50 return (known before the 15:50 CLS cutoff) is ≤ the 1/3 quantile of the
  previous 252 sessions' values.
- `month_end_rebalance` (R2I-3, Harvey-Mazzoleni-Melone 2025): if SPY's month-to-date return
  lags IEF's at the close of T−4, hold SPY from the open of T−3 to the close of T.
- `turn_of_month` (R2I-4): hold from the close of T−1 to the close of the 3rd session of
  the next month.
- `tlt_month_end` (LAB-TME, Hartley-Schwarz 2019): hold from the close of T−3 to the close of T
  (month-end Treasury index-extension demand), every month.
"""
from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pandas as pd

from alpha_bot.backtest.intraday import TRADE_COLUMNS, MinutePanel

INTRADAY_STRATEGIES: dict[str, Callable[..., pd.DataFrame]] = {}


def register_intraday(name: str):
    def deco(fn):
        INTRADAY_STRATEGIES[name] = fn
        return fn
    return deco


def _empty() -> pd.DataFrame:
    return pd.DataFrame(columns=TRADE_COLUMNS)


# ===================================================================== Gao et al. 2018
def gao_signal(panel: MinutePanel, signal_clock: str = "10:00", median_window: int = 20) -> pd.DataFrame:
    """Per session: r1 (prior close → `signal_clock`), its trailing median |r1| (prior sessions
    only), and the entry minute (start of the last half-hour)."""
    prev_close = panel.session_close().shift(1)
    p_sig = panel.price_before(panel.minute_of(signal_clock))
    r1 = p_sig / prev_close - 1
    med = r1.abs().shift(1).rolling(median_window, min_periods=median_window).median()
    return pd.DataFrame({"r1": r1, "median_abs_r1": med, "entry_minute": panel.n_minutes - 30})


@register_intraday("intraday_momentum_gao")
def gao_trades(panel: MinutePanel, *, filtered: bool = False, long_only: bool = False,
               signal_clock: str = "10:00", median_window: int = 20) -> pd.DataFrame:
    sig = gao_signal(panel, signal_clock, median_window)
    side = np.sign(sig["r1"])
    keep = sig["r1"].notna() & (side != 0)
    if filtered:
        keep &= sig["median_abs_r1"].notna() & (sig["r1"].abs() > sig["median_abs_r1"])
    if long_only:
        keep &= side > 0
    s = sig[keep]
    if s.empty:
        return _empty()
    return pd.DataFrame({"session": s.index, "entry_minute": s["entry_minute"].astype(int).to_numpy(),
                         "exit_minute": np.nan, "weight": side[keep].to_numpy().astype(float)})


@register_intraday("intraday_momentum_gao_filtered")
def gao_filtered_trades(panel: MinutePanel, **kw) -> pd.DataFrame:
    return gao_trades(panel, filtered=True, **kw)


# ===================================================================== Zarattini et al. 2024
def noise_sigma(panel: MinutePanel, lookback: int = 14, min_periods: int = 10) -> pd.DataFrame:
    """σ[d, m] = mean over the `lookback` sessions *before* d of |close[m]/open − 1|."""
    move = (panel.close.div(panel.session_open(), axis=0) - 1).abs()
    return move.rolling(lookback, min_periods=min_periods).mean().shift(1)


def noise_bands(panel: MinutePanel, lookback: int = 14) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(upper, lower) band at column m = the band known at the start of bar m (uses σ[m−1])."""
    sig = noise_sigma(panel, lookback).shift(1, axis=1)
    o = panel.session_open()
    pc = panel.session_close().shift(1)
    hi_ref = np.maximum(o, pc.fillna(o))
    lo_ref = np.minimum(o, pc.fillna(o))
    return (1 + sig).mul(hi_ref, axis=0), (1 - sig).mul(lo_ref, axis=0)


def check_minutes(panel: MinutePanel, first: str = "10:00", every: int = 30) -> list[int]:
    m0 = int(panel.minute_of(first).iloc[0]) if len(panel.sessions) else 30
    return list(range(m0, int(panel.n_minutes.max()), every))


@register_intraday("noise_area_momentum")
def noise_area_trades(panel: MinutePanel, *, long_only: bool = False, lookback: int = 14,
                      first_check: str = "10:00", every: int = 30) -> pd.DataFrame:
    ub, lb = noise_bands(panel, lookback)
    vw = panel.vwap_before()
    c = panel.close.to_numpy()
    ubv, lbv, vwv = ub.to_numpy(), lb.to_numpy(), vw.to_numpy()
    nmin = panel.n_minutes.to_numpy()
    mins = check_minutes(panel, first_check, every)
    rows = []
    for i, sess in enumerate(panel.sessions):
        pos, entry = 0, -1
        for m in mins:
            if m >= nmin[i] - 0:      # no check at/after the close
                break
            p, u, lo, v = c[i, m - 1], ubv[i, m], lbv[i, m], vwv[i, m]
            if not (np.isfinite(p) and np.isfinite(u) and np.isfinite(lo) and np.isfinite(v)):
                continue
            if pos == 1 and p < v or pos == -1 and p > v:
                rows.append((sess, entry, m, float(pos)))
                pos = 0
            if pos == 0:
                if p > max(u, v):
                    pos, entry = 1, m
                elif p < min(lo, v) and not long_only:
                    pos, entry = -1, m
        if pos != 0:
            rows.append((sess, entry, np.nan, float(pos)))
    if not rows:
        return _empty()
    return pd.DataFrame(rows, columns=TRADE_COLUMNS)


# ===================================================================== round 2: auction-only exposures
AUCTION_STRATEGIES: dict[str, Callable[..., pd.DataFrame]] = {}


def register_auction(name: str):
    def deco(fn):
        AUCTION_STRATEGIES[name] = fn
        return fn
    return deco


def _exposure(sessions: pd.DatetimeIndex) -> pd.DataFrame:
    return pd.DataFrame(0.0, index=pd.DatetimeIndex(sessions), columns=["day", "night"])


@register_auction("overnight_hold")
def overnight_hold(sessions: pd.DatetimeIndex) -> pd.DataFrame:
    x = _exposure(sessions)
    x["night"] = 1.0
    return x


def late_return(panel: MinutePanel, from_offset: int = 60, to_offset: int = 10) -> pd.Series:
    """Per session: price `to_offset` minutes before the close ÷ price `from_offset` minutes before − 1
    (15:50 ÷ 15:00 on a normal day, 12:50 ÷ 12:00 on a half-day). Uses only bars closed by then."""
    n = panel.n_minutes
    return panel.price_before(n - to_offset) / panel.price_before(n - from_offset) - 1


def selloff_signal(panel: MinutePanel, quantile: float = 1 / 3, lookback: int = 252, min_periods: int = 60,
                   from_offset: int = 60, to_offset: int = 10) -> pd.DataFrame:
    """r_late and its threshold (quantile over the previous `lookback` sessions, today excluded)."""
    r = late_return(panel, from_offset, to_offset)
    thr = r.shift(1).rolling(lookback, min_periods=min_periods).quantile(quantile)
    return pd.DataFrame({"r_late": r, "threshold": thr})


@register_auction("overnight_after_selloff")
def overnight_after_selloff(panel: MinutePanel, **kw) -> pd.DataFrame:
    sig = selloff_signal(panel, **kw)
    x = _exposure(panel.sessions)
    x["night"] = (sig["threshold"].notna() & sig["r_late"].notna()
                  & (sig["r_late"] <= sig["threshold"])).astype(float)
    return x


def month_position(sessions: pd.DatetimeIndex) -> pd.DataFrame:
    """Per session: `month` (period), `k` (1-based index in its month), `from_end` (0 = last
    session of the month), `n` (sessions in the month). The exchange calendar is published in
    advance, so knowing which session ends the month is not look-ahead."""
    s = pd.DatetimeIndex(sessions)
    df = pd.DataFrame({"month": s.to_period("M")}, index=s)
    df["k"] = df.groupby("month").cumcount() + 1
    df["n"] = df.groupby("month")["k"].transform("max")
    df["from_end"] = df["n"] - df["k"]
    return df


@register_auction("month_end_rebalance")
def month_end_rebalance(sessions: pd.DatetimeIndex, stock_close: pd.Series, bond_close: pd.Series, *,
                        signal_from_end: int = 4, entry_from_end: int = 3) -> pd.DataFrame:
    """Long stock from the open of T−`entry_from_end` to the close of T when, at the close of
    T−`signal_from_end`, the stock's month-to-date return is below the bond's."""
    pos = month_position(sessions)
    sc, bc = stock_close.reindex(pos.index), bond_close.reindex(pos.index)
    prev_end = pd.Series(pos.index, index=pos.index).where(pos["from_end"] == 0).shift(1).ffill()
    x = _exposure(pos.index)
    for _month, g in pos.groupby("month", sort=True):
        if g["n"].iloc[0] < signal_from_end + 1:
            continue
        pe = prev_end.loc[g.index[0]]
        if pd.isna(pe):
            continue
        d_sig = g.index[g["from_end"] == signal_from_end][0]
        mtd_s = sc.loc[d_sig] / sc.loc[pe] - 1
        mtd_b = bc.loc[d_sig] / bc.loc[pe] - 1
        if not (np.isfinite(mtd_s) and np.isfinite(mtd_b)) or mtd_s - mtd_b >= 0:
            continue
        hold = g.index[g["from_end"] <= entry_from_end]
        x.loc[hold, "day"] = 1.0
        x.loc[hold[:-1], "night"] = 1.0
    return x


@register_auction("turn_of_month")
def turn_of_month(sessions: pd.DatetimeIndex, *, entry_from_end: int = 1, exit_day: int = 3) -> pd.DataFrame:
    """Buy at the close of T−`entry_from_end`, sell at the close of session `exit_day` of the next month."""
    pos = month_position(sessions)
    x = _exposure(pos.index)
    x.loc[(pos["from_end"] < entry_from_end) | (pos["k"] <= exit_day), "day"] = 1.0
    x.loc[(pos["from_end"] <= entry_from_end) | (pos["k"] < exit_day), "night"] = 1.0
    return x


@register_auction("tlt_month_end")
def tlt_month_end(sessions: pd.DatetimeIndex, *, hold_sessions: int = 3) -> pd.DataFrame:
    """LAB-TME (research/prereg/lab_tme_tlt_month_end.md; Hartley-Schwarz 2019): buy in the closing auction
    of T−`hold_sessions` and sell in the closing auction of T, the month's last session. Earns
    close(T−k) → close(T), one auction cost per side. Months with ≤ k sessions in `sessions` (a partial
    first month) are skipped. Needs only the exchange calendar, so no price can leak into the decision."""
    if hold_sessions < 1:
        raise ValueError("hold_sessions must be ≥ 1")
    pos = month_position(sessions)
    x = _exposure(pos.index)
    ok = pos["n"] > hold_sessions
    x.loc[ok & (pos["from_end"] <= hold_sessions) & (pos["from_end"] >= 1), "night"] = 1.0
    x.loc[ok & (pos["from_end"] < hold_sessions), "day"] = 1.0
    return x
