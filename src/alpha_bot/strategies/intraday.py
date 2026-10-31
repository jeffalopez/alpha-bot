"""Intraday (day-trading) research strategies for `backtest/intraday.py`.

Each strategy maps a `MinutePanel` to a trade list (session, entry_minute, exit_minute,
weight); exit_minute NaN means market-on-close. Every decision for a clock time T uses only
bars that closed by T (`MinutePanel.price_before`, `vwap_before`) and fills at the open of the
bar starting at T. Shorts appear only in the research long/short variants: the bot's risk
policy is long-only, so a deployable version would be the `long_only=True` variant.

Pre-registered specs (RESEARCH.md → Our backtest results → Intraday):
- `intraday_momentum_gao` (Gao, Han, Li & Zhou 2018, JFE): r1 = prior session close → 10:00.
  Enter sign(r1) at the start of the last half-hour (15:30; 12:30 on half-days), exit MOC.
  `filtered=True`: trade only if |r1| > median |r1| of the prior 20 sessions.
- `noise_area_momentum` (Zarattini, Aziz & Barbon 2024): σ(m) = mean |close/open − 1| at
  minute m over the prior 14 sessions; UB = max(open, prev close)·(1+σ), LB = min(open, prev
  close)·(1−σ). Check at 10:00, 10:30, … (last check 30 min before the close): long if
  price > max(UB, VWAP), short if price < min(LB, VWAP); exit when price crosses back over
  VWAP at a check, else MOC. Exposure fixed at 1.0 (the paper levers up to 4×; we don't).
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
