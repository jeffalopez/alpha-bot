"""Levered-portfolio simulation for EXPLORATION research (round 5, `research/prereg/round5_core_levered.md`).

Leverage is a policy change Jeff hasn't approved (CLAUDE.md §4: live paths stay "no leverage"). Nothing
here is used by the paper engine; it only answers "what would leverage have done, after realistic
financing?". Two implementations:

- **Margin** (`simulate_margin`): long-only target weights whose gross may exceed 1; the shortfall is a
  margin loan. Cash accrues daily: a credit balance earns the T-bill index return (`CASH`), a debit pays
  T-bill + `spread` (Alpaca ≈ T-bill + 2.6 pp, research/topics/leverage-costs-taxes.md → Structural edges) on an
  actual/360 basis.
  Fills at the next open with slippage against us and the vector engine's band rule. Maintenance
  margin: if equity / long market value < `maintenance` at an open or a close, the account is in a
  **margin call** and every long is sold pro rata at that open (or the next open, for a close breach)
  back to equity / LMV = `reset_ratio` (Reg T's 50% initial margin = gross 2×). Equity ≤ 0 = wiped out.
- **2× ETF proxy** (`synthetic_2x`): a daily-reset 2× fund on SPY: r = 2·r_SPY − r_cash − fee·days/365
  (the fund's swap financing ≈ T-bill on the borrowed 1×, plus its expense ratio). It's a cash ETF, so
  the portfolio holding it needs no borrowing and can't get a margin call; it's run through the normal
  vector engine.

Leverage rule (`vol_match_leverage`): L = σ_bench / σ_port from trailing daily-return windows, set at
decision dates (month-ends), held in between and changed only when it moves more than `band`, capped
at `cap`. Causal: L at t uses returns ≤ t.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import DUST, rebalance_dates

TRADING_DAYS = 252


# ===================================================================== leverage rule
def vol_match_leverage(r_port: pd.Series, r_bench: pd.Series, decisions: pd.DatetimeIndex, *, window: int = 252,
                       min_obs: int = 126, band: float = 0.10, cap: float = 2.0,
                       floor: float = 0.0) -> tuple[pd.Series, pd.DatetimeIndex]:
    """Held leverage L_t = clip(σ_bench/σ_port, floor, cap), re-evaluated at `decisions` only, changed only
    if |raw − held| > band. 1.0 until the first evaluation with both vols defined. Returns (L, changes)."""
    idx = r_port.index
    sp = r_port.rolling(window, min_periods=min_obs).std()
    sb = r_bench.reindex(idx).rolling(window, min_periods=min_obs).std()
    raw = (sb / sp.where(sp > 0)).clip(lower=floor, upper=cap)
    dec = set(pd.DatetimeIndex(decisions))
    held, out, changes = 1.0, np.empty(len(idx)), []
    for i, d in enumerate(idx):
        x = raw.iloc[i]
        if d in dec and not np.isnan(x) and abs(x - held) > band:
            held = float(x)
            changes.append(d)
        out[i] = held
    return pd.Series(out, index=idx, name="leverage"), pd.DatetimeIndex(changes)


def margin_weights(w: pd.DataFrame, leverage: pd.Series, cash_symbol: str, gross_cap: float = 2.0) -> pd.DataFrame:
    """Risky weights × L (the cash column is dropped: the cash balance is the residual), gross ≤ cap."""
    risky = w.drop(columns=[cash_symbol], errors="ignore").clip(lower=0.0).fillna(0.0)
    x = risky.mul(leverage.reindex(w.index).ffill().fillna(1.0), axis=0)
    g = x.sum(axis=1)
    return x.mul((gross_cap / g.where(g > gross_cap)).fillna(1.0), axis=0)


def sso_weights(w: pd.DataFrame, leverage: pd.Series, equity: str, levered: str, cash_symbol: str,
                cap: float = 2.0) -> pd.DataFrame:
    """Lever only the `equity` leg to exposure L·w_eq (L ≤ cap = the fund's multiple) with the same
    capital: L ≥ 1 → equity (2−L)·w_eq + 2× fund (L−1)·w_eq; L < 1 → equity L·w_eq, rest to cash.
    Other legs unchanged; no borrowing (weights still sum to the core's sum)."""
    L = leverage.reindex(w.index).ffill().fillna(1.0).clip(lower=0.0, upper=cap)
    out = w.copy()
    we = w[equity].fillna(0.0)
    up = L >= 1
    out[levered] = np.where(up, (L - 1) * we, 0.0)
    out[equity] = np.where(up, (2 - L) * we, L * we)
    out[cash_symbol] = w[cash_symbol].fillna(0.0) + np.where(up, 0.0, (1 - L) * we)
    return out


# ===================================================================== 2× ETF proxy
def synthetic_2x(open_: pd.Series, close: pd.Series, cash_close: pd.Series, fee: float = 0.0089,
                 multiple: float = 2.0) -> pd.DataFrame:
    """OHLCV of a daily-reset `multiple`× fund on `close`: close-to-close r = m·r − (m−1)·r_cash − fee·days/365.
    Open = prior close × (1 + m·(open/prior close − 1)) (fee/financing accrue close to close). Starts at 100
    on the first valid close."""
    c = close.astype(float)
    valid = c.notna()
    r = c.pct_change(fill_method=None)
    rc = cash_close.reindex(c.index).ffill().pct_change(fill_method=None).fillna(0.0)
    days = c.index.to_series().diff().dt.days.fillna(0).to_numpy()
    rl = multiple * r - (multiple - 1) * rc - fee * days / 365
    rl = rl.where(valid & valid.shift(1, fill_value=False), 0.0)
    level = 100 * (1 + rl).cumprod()
    level = level.where(valid)
    prev = level.shift(1)
    o = prev * (1 + multiple * (open_.astype(float) / c.shift(1) - 1))
    o = o.where(o.notna(), level)
    return pd.DataFrame({"open": o, "high": np.maximum(o, level), "low": np.minimum(o, level), "close": level,
                         "volume": 0.0})


# ===================================================================== margin simulator
@dataclass
class MarginResult:
    equity: pd.Series         # at each close
    cash: pd.Series           # cash balance at each close (negative = margin loan)
    lmv: pd.Series            # long market value at each close
    gross: pd.Series          # lmv / equity
    ratio: pd.Series          # equity / lmv (NaN when flat)
    interest: pd.Series       # $ interest credited (+) or charged (−) per session
    turnover: pd.Series       # traded notional / equity at the open
    costs: pd.Series          # $ slippage
    calls: pd.DataFrame       # margin calls: date, when ("open"/"close"), ratio
    wiped_out: pd.Timestamp | None

    @property
    def returns(self) -> pd.Series:
        return self.equity.pct_change().dropna()

    @property
    def annual_turnover(self) -> float:
        return float(self.turnover.sum() / max(len(self.equity) / TRADING_DAYS, 1e-9))

    @property
    def total_costs(self) -> float:
        return float(self.costs.sum())

    def financing_drag(self) -> float:
        """Debit interest paid per year as a fraction of average equity (positive number)."""
        paid = -self.interest.clip(upper=0.0).sum()
        yrs = max(len(self.equity) / TRADING_DAYS, 1e-9)
        return float(paid / yrs / self.equity.mean()) if self.equity.mean() > 0 else float("nan")


def gap_to_call(cash: pd.Series, lmv: pd.Series, maintenance: float = 0.30) -> pd.Series:
    """One-day fall in the long book that would put the account below maintenance:
    x* = 1 − D / ((1 − m)·LMV), D = margin loan. 1.0 (never) without a loan."""
    debt = (-cash).clip(lower=0.0)
    x = 1 - debt / ((1 - maintenance) * lmv.where(lmv > 0))
    return x.where(debt > 0, 1.0).clip(lower=0.0)


def simulate_margin(weights: pd.DataFrame, opens: pd.DataFrame, closes: pd.DataFrame, cash_returns: pd.Series, *,
                    rebalance: str | pd.DatetimeIndex, start=None, initial_cash: float = 100_000.0,
                    slippage_bps: float = 5.0, band: float = 0.002, spread: float = 0.026,
                    maintenance: float = 0.30, reset_ratio: float = 0.50, gross_cap: float = 2.0) -> MarginResult:
    """Long-only margin account. `weights` (dates × symbols, risky assets only, decided at close t) fill at
    open t+1; gross is capped at `gross_cap`. `cash_returns` = the T-bill index's daily return (credit rate;
    debit rate = it + spread·days/360). The first session ≥ start is a forced decision."""
    closes = closes.sort_index()
    if start is not None:
        closes = closes.loc[pd.Timestamp(start):]
    idx = closes.index
    if len(idx) < 2:
        raise ValueError("need at least two sessions")
    syms = list(closes.columns)
    C_raw = closes.where((closes > 0) & (closes < np.inf)).to_numpy(dtype=float)
    C = pd.DataFrame(C_raw, index=idx).ffill().to_numpy()
    op_df = opens.reindex(index=idx, columns=syms)
    OP = op_df.where((op_df > 0) & (op_df < np.inf)).to_numpy(dtype=float)
    OP = np.where(np.isnan(OP), C_raw, OP)
    w = weights.reindex(columns=syms).fillna(0.0)
    W = w.reindex(w.index.union(idx)).ffill().reindex(idx).fillna(0.0).to_numpy(dtype=float)
    W = np.clip(np.where(np.isfinite(W), W, 0.0), 0.0, None)
    g = W.sum(axis=1, keepdims=True)
    W = np.where(g > gross_cap, W * gross_cap / np.where(g > 0, g, 1), W)
    rc = cash_returns.reindex(idx).fillna(0.0).to_numpy(dtype=float)
    days = idx.to_series().diff().dt.days.fillna(0).to_numpy()
    is_rebal = np.zeros(len(idx), dtype=bool)
    is_rebal[idx.get_indexer(rebalance_dates(idx, rebalance))] = True
    is_rebal[0] = True
    slip = slippage_bps / 1e4
    n = len(syms)
    shares, cash = np.zeros(n), float(initial_cash)
    eq, cs, lm, intr, turn, cost = (np.zeros(len(idx)) for _ in range(6))
    calls: list[dict] = []
    pending: np.ndarray | None = None
    forced_next = False
    wiped: pd.Timestamp | None = None

    def forced_target(px: np.ndarray, equity: float) -> np.ndarray:
        cur = shares * px / equity
        gr = cur.sum()
        return cur * (1 / reset_ratio) / gr if gr > 1 / reset_ratio else cur

    for i in range(len(idx)):
        if wiped is not None:
            eq[i], cs[i] = 0.0, 0.0
            continue
        if i:
            rate = rc[i] if cash >= 0 else rc[i] + spread * days[i] / 360
            intr[i] = cash * rate
            cash += intr[i]
        px = np.where(np.isnan(OP[i]), C[i - 1] if i else C[i], OP[i])
        px = np.where(np.isnan(px), 0.0, px)
        e_open = cash + float(shares @ px)
        lmv_open = float(shares @ px)
        if lmv_open > 0 and e_open <= 0:
            wiped = idx[i]
            eq[i], cs[i] = 0.0, 0.0
            continue
        call_open = lmv_open > 0 and e_open / lmv_open < maintenance
        if call_open:
            calls.append({"date": idx[i], "when": "open", "ratio": e_open / lmv_open})
        target = pending
        force = forced_next or call_open
        if force:
            ft = forced_target(px, e_open)
            target = ft if target is None or target.sum() > ft.sum() else target
        if target is not None and e_open > 0:
            tradable = ~np.isnan(OP[i]) & ~np.isnan(C_raw[i])
            cur = shares * px / e_open
            diff = np.abs(target - cur)
            trade = tradable & ((diff >= band) | ((target == 0) & (shares != 0)) | force)
            tq = np.where(px > 0, target * e_open / np.where(px > 0, px, 1), 0.0)
            dq = np.where(trade, tq - shares, 0.0)
            dq = np.where(np.abs(dq) * px > DUST * e_open, dq, 0.0)
            notional = np.abs(dq) * px
            cash -= float(dq @ px) + float(notional.sum()) * slip
            shares = shares + dq
            turn[i] = float(notional.sum()) / e_open
            cost[i] = float(notional.sum()) * slip
        pending, forced_next = None, False
        mark = np.where(np.isnan(C[i]), 0.0, C[i])
        lm[i] = float(shares @ mark)
        eq[i] = cash + lm[i]
        cs[i] = cash
        if lm[i] > 0 and eq[i] <= 0:
            wiped = idx[i]
            eq[i] = 0.0
            continue
        if lm[i] > 0 and eq[i] / lm[i] < maintenance:
            calls.append({"date": idx[i], "when": "close", "ratio": eq[i] / lm[i]})
            forced_next = True
        if i + 1 < len(idx) and is_rebal[i]:
            pending = W[i]
    E = pd.Series(eq, index=idx, name="equity")
    LMV = pd.Series(lm, index=idx, name="lmv")
    return MarginResult(
        equity=E, cash=pd.Series(cs, index=idx, name="cash"), lmv=LMV,
        gross=(LMV / E.where(E > 0)).rename("gross"), ratio=(E / LMV.where(LMV > 0)).rename("ratio"),
        interest=pd.Series(intr, index=idx, name="interest"), turnover=pd.Series(turn, index=idx, name="turnover"),
        costs=pd.Series(cost, index=idx, name="costs"),
        calls=pd.DataFrame(calls, columns=["date", "when", "ratio"]), wiped_out=wiped)


def annualized(r: pd.Series) -> dict[str, float]:
    """CAGR, Sharpe (rf = 0, house convention), vol, max DD of a daily return series."""
    r = r.dropna()
    eq = (1 + r).cumprod()
    yrs = len(r) / TRADING_DAYS
    sd = r.std(ddof=1)
    return {"cagr": float(eq.iloc[-1] ** (1 / yrs) - 1) if yrs > 0 and eq.iloc[-1] > 0 else float("nan"),
            "sharpe": float(r.mean() / sd * math.sqrt(TRADING_DAYS)) if sd > 0 else float("nan"),
            "vol": float(sd * math.sqrt(TRADING_DAYS)), "max_dd": float((eq / eq.cummax() - 1).min())}
