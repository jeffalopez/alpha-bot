"""X-MA-H: cash merger arbitrage, **hold to close** (research/prereg/merger_arb_hold.md).

Same deal list and the same entry rule as X-MA (`explore_special.MergerArbCash`, prereg
`explore_cef_merger_macro.md` part B): at a weekly decision (last session of the week) a deal is in band when
T-bill(t−1) + premium ≤ annualized spread ≤ cap and the raw spread deal/close − 1 > 0. The difference is
what happens after entry: X-MA re-weighted every week and left whenever the spread left the band (16×/yr
turnover). Here a deal is bought **once**, at `max_weight` of equity, and its shares are held, with no
re-weighting, until one of:

1. **the target's bars end** (deal closed, delisted): cash-out. If the last raw close is within
   `cashout_tol` below the current deal price, holders receive the deal price (×  the adjusted/raw factor of
   that day, so dividends stay in), with no trading cost: the acquirer pays cash, nothing is sold. A last
   raw close above the deal price exits at that close. Otherwise the name exits at its last close with
   `backtest/delisting.py`'s haircut by EDGAR end reason (55% for an 8-K 1.03 bankruptcy, 30% for the
   price / Q-ticker rules, 0 for a merger) and the per-name cost;
2. **a break**: the target files an 8-K with item 1.02 and no completion evidence (`data/merger_breaks.py`):
   decision at the close of the first session after the filing date, sold at the next open;
3. **the deal window's time stop** (X-MA's frozen window: announcement + 365 days) while the target still
   trades: sold at the next open.

Slots: at most floor(1 / max_weight) deals at once; on a decision date candidates enter in announcement
order. Everything not in deals sits in the remainder asset (BIL, or SPY for the goal-composite variant);
only the **net** remainder trade of each session is made. Costs per side: deals `cost_panel` (bps, row =
fill session, `backtest/costs.range_cost_bps`), remainder `remainder_bps`; × `cost_mult` in the stress runs.
Timing as `backtest/vector.py`: decide at close t with data ≤ t, fill at open t+1, mark at closes.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import VectorResult, rebalance_dates
from alpha_bot.strategies.explore_special import annualized_spread

NAME = "merger_arb_hold"
DEFAULT_PARAMS = {"premium": 0.02, "cap": 0.15, "horizon_days": 120, "max_weight": 0.10, "remainder": "BIL",
                  "cost_k": 0.10, "cost_floor_bps": 10.0, "remainder_bps": 5.0, "cost_mult": 1.0,
                  "cashout_tol": 0.03}


@dataclass
class HoldInputs:
    """Aligned inputs on the trading calendar `index` (dates × deal instrument unless noted)."""
    index: pd.DatetimeIndex
    open: pd.DataFrame                 # adjusted open (NaN outside the deal's bar segment)
    close: pd.DataFrame                # adjusted close
    raw_close: pd.DataFrame            # unadjusted close (spread, cash-out)
    deal_price: pd.DataFrame           # `merger_deals.deal_panels`: known deal price, NaN outside the window
    announce_day: pd.DataFrame
    tbill: pd.Series                   # annual decimal, known at t (previous day's print)
    remainder_open: pd.Series
    remainder_close: pd.Series
    deals: pd.DataFrame                # instrument, announce, stop, seg_end, break_date (NaT = none)
    cost_bps: pd.DataFrame             # per side, row = fill session
    delist_haircut: dict = field(default_factory=dict)   # instrument → haircut for a non-cash-out end


@dataclass
class HoldResult:
    result: VectorResult
    events: pd.DataFrame               # one row per entry / exit
    params: dict

    @property
    def equity(self) -> pd.Series:
        return self.result.equity


def in_band(inp: HoldInputs, p: dict) -> pd.DataFrame:
    """X-MA's band rule (bool, dates × instrument), evaluated at every close."""
    raw, ann = annualized_spread(inp.deal_price, inp.raw_close, inp.announce_day, p["horizon_days"])
    tb = inp.tbill.reindex(inp.index).ffill()
    return (ann.ge(tb + p["premium"], axis=0) & (ann <= p["cap"]) & (raw > 0) & inp.raw_close.notna()
            & inp.deal_price.notna() & inp.close.notna())


def exit_schedule(inp: HoldInputs) -> pd.DataFrame:
    """Per instrument: `break_decision` (first session > break filing date) and `stop_decision` (last session
    ≤ stop, when the window ends before the bars do and before the calendar ends)."""
    idx = inp.index
    rows = {}
    for _, d in inp.deals.iterrows():
        bd = d.get("break_date")
        brk = idx[idx > pd.Timestamp(bd)] if pd.notna(bd) else idx[:0]
        stop, seg_end = pd.Timestamp(d["stop"]), pd.Timestamp(d["seg_end"])
        sd = pd.NaT
        if stop < seg_end and stop < idx[-1]:
            le = idx[idx <= stop]
            sd = le[-1] if len(le) else pd.NaT
        rows[d["instrument"]] = {"break_decision": brk[0] if len(brk) else pd.NaT, "stop_decision": sd,
                                 "break_date": pd.Timestamp(bd) if pd.notna(bd) else pd.NaT}
    return pd.DataFrame.from_dict(rows, orient="index")


def simulate(inp: HoldInputs, params: dict | None = None, *, start=None, initial_cash: float = 100_000.0
             ) -> HoldResult:
    p = {**DEFAULT_PARAMS, **(params or {})}
    idx = inp.index if start is None else inp.index[inp.index >= pd.Timestamp(start)]
    if len(idx) < 2:
        raise ValueError("need at least two sessions")
    cols = list(inp.close.columns)
    n = len(cols)
    OP = inp.open.reindex(index=idx, columns=cols).to_numpy(dtype=float)
    C_raw = inp.close.reindex(index=idx, columns=cols).to_numpy(dtype=float)
    C = pd.DataFrame(C_raw, index=idx).ffill().to_numpy(dtype=float)
    RC = inp.raw_close.reindex(index=idx, columns=cols).ffill().to_numpy(dtype=float)
    DP = inp.deal_price.reindex(index=idx, columns=cols).ffill().to_numpy(dtype=float)  # last known price
    valid = ~np.isnan(C_raw)
    # last bar of each instrument (−1 = never trades); a name still trading on the last session never cashes out
    last_valid = np.where(valid.any(axis=0), len(idx) - 1 - np.argmax(valid[::-1], axis=0), -1)
    band = in_band(inp, p).reindex(index=idx, columns=cols).fillna(False).to_numpy(dtype=bool)
    sched = exit_schedule(inp).reindex(cols)
    pos_of = {d: i for i, d in enumerate(idx)}
    brk_i = np.array([pos_of.get(x, -1) if pd.notna(x) else -1 for x in sched["break_decision"]])
    stop_i = np.array([pos_of.get(x, -1) if pd.notna(x) else -1 for x in sched["stop_decision"]])
    known_break = np.array([pd.Timestamp(x) if pd.notna(x) else pd.Timestamp.max for x in sched["break_date"]])
    ann = inp.deals.set_index("instrument").reindex(cols)["announce"]
    order = np.argsort(np.array([(pd.Timestamp(a) - pd.Timestamp("1970-01-01")).days for a in ann]) * 1.0
                       + np.arange(n) / (n + 1.0), kind="stable")
    SLIP = inp.cost_bps.reindex(columns=cols).reindex(inp.cost_bps.index.union(idx)).ffill().reindex(idx)
    SLIP = np.where(np.isfinite(SLIP.to_numpy(dtype=float)), SLIP.to_numpy(dtype=float), p["cost_floor_bps"])
    SLIP = SLIP * p["cost_mult"] / 1e4
    rslip = p["remainder_bps"] * p["cost_mult"] / 1e4
    RO = inp.remainder_open.reindex(idx).to_numpy(dtype=float)
    RCl = inp.remainder_close.reindex(idx).ffill().to_numpy(dtype=float)
    RO = np.where(np.isnan(RO), RCl, RO)
    haircut = np.array([float(inp.delist_haircut.get(c, 0.0)) for c in cols])
    weekly = np.zeros(len(idx), dtype=bool)
    weekly[idx.get_indexer(rebalance_dates(idx, "weekly"))] = True
    slots = int(math.floor(1.0 / p["max_weight"] + 1e-9))

    shares = np.zeros(n)
    entered = np.zeros(n, dtype=bool)
    rem = 0.0
    cash = float(initial_cash)
    eq = np.empty(len(idx))
    wts = np.zeros((len(idx), n + 1))
    turn = np.zeros(len(idx))
    cost = np.zeros(len(idx))
    ntr = np.zeros(len(idx), dtype=int)
    tn = np.zeros(len(idx))
    events = []
    pend_exit: list[tuple[int, str]] = []
    pend_entry: list[int] = []

    for i in range(len(idx)):
        t = idx[i]
        if i > 0:
            mark_open = np.where(np.isnan(OP[i]), C[i - 1], OP[i])
            equity_open = cash + float(np.nansum(shares * np.where(np.isnan(mark_open), 0.0, mark_open))) + rem * RO[i]
            traded = 0.0
            # 1. bars ended (last bar before today): cash-out or delisting exit, as the engine's forced exit
            dead = np.where((shares > 0) & (last_valid < i))[0]
            for j in dead:
                L = last_valid[j]
                adj_l, raw_l, deal_l = C[L, j], RC[L, j], DP[L, j]
                if np.isfinite(deal_l) and raw_l > 0 and (1 - p["cashout_tol"]) * deal_l <= raw_l <= deal_l:
                    px, c_, how = adj_l * deal_l / raw_l, 0.0, "cashout_deal_price"
                elif np.isfinite(deal_l) and raw_l > deal_l:
                    px, c_, how = adj_l, SLIP[i, j], "end_above_deal"
                else:
                    px, c_, how = adj_l * (1 - haircut[j]), SLIP[i, j], f"end_haircut_{haircut[j]:g}"
                val = shares[j] * px
                cash += val * (1 - c_)
                cost[i] += val * c_
                traded += val
                ntr[i] += 1
                events.append({"date": t, "instrument": cols[j], "event": "exit", "how": how, "price": px,
                               "value": val})
                shares[j] = 0.0
            # 2. break / time-stop exits decided at the previous close (no bar today: retried next session)
            retry = []
            for j, why in pend_exit:
                if shares[j] <= 0:
                    continue
                px = OP[i, j] if np.isfinite(OP[i, j]) else (C_raw[i, j] if np.isfinite(C_raw[i, j]) else np.nan)
                if not np.isfinite(px):
                    retry.append((j, why))
                    continue
                val = shares[j] * px
                cash += val * (1 - SLIP[i, j])
                cost[i] += val * SLIP[i, j]
                traded += val
                ntr[i] += 1
                events.append({"date": t, "instrument": cols[j], "event": "exit", "how": why, "price": px,
                               "value": val})
                shares[j] = 0.0
            pend_exit = retry
            # 3. entries decided at the previous close, each max_weight of the opening equity
            buys = []
            for j in pend_entry:
                if not np.isfinite(OP[i, j]) or entered[j]:
                    continue
                buys.append(j)
            budget = cash + rem * RO[i] * (1 - rslip)
            for j in buys:
                want = p["max_weight"] * equity_open
                spend = min(want, budget)
                if spend <= 1e-9 * max(equity_open, 1.0):
                    continue
                q = spend / (OP[i, j] * (1 + SLIP[i, j]))
                shares[j] = q
                entered[j] = True
                cash -= spend
                budget -= spend
                cost[i] += q * OP[i, j] * SLIP[i, j]
                traded += q * OP[i, j]
                ntr[i] += 1
                events.append({"date": t, "instrument": cols[j], "event": "entry", "how": "in_band", "price": OP[i, j],
                               "value": q * OP[i, j]})
            pend_entry = []
            # 4. one net remainder trade
            if cash > 1e-9 and RO[i] > 0:
                q = cash / (RO[i] * (1 + rslip))
                cost[i] += q * RO[i] * rslip
                traded += q * RO[i]
                rem += q
                cash = 0.0
                ntr[i] += 1
            elif cash < -1e-9 and RO[i] > 0:
                q = -cash / (RO[i] * (1 - rslip))
                cost[i] += q * RO[i] * rslip
                traded += q * RO[i]
                rem -= q
                cash = 0.0
                ntr[i] += 1
            tn[i] = traded
            turn[i] = traded / equity_open if equity_open > 0 else 0.0
        mark = np.where(np.isnan(C[i]), 0.0, C[i])
        e = cash + float(np.dot(shares, mark)) + rem * RCl[i]
        eq[i] = e
        if e:
            wts[i, :n] = shares * mark / e
            wts[i, n] = rem * RCl[i] / e
        # decisions at the close of session i (filled at the open of i + 1)
        if i + 1 >= len(idx):
            continue
        held = shares > 0
        queued = {j for j, _ in pend_exit}
        for j in np.where(held)[0]:
            if j in queued:
                continue
            if brk_i[j] == i:
                pend_exit.append((j, "break_8k_1.02"))
            elif stop_i[j] == i:
                pend_exit.append((j, "time_stop_365d"))
        if weekly[i]:
            # slots freed tomorrow: queued exits and names whose last bar is today (cashed out at the next open)
            free = slots - int(held.sum()) + len(pend_exit) + int((held & (last_valid == i)).sum())
            for j in order:
                if free <= 0:
                    break
                if entered[j] or held[j] or not band[i, j] or known_break[j] <= t or last_valid[j] <= i:
                    continue
                pend_entry.append(j)
                free -= 1

    res = VectorResult(equity=pd.Series(eq, index=idx, name="equity"),
                       weights=pd.DataFrame(wts, index=idx, columns=cols + [str(p["remainder"])]),
                       turnover=pd.Series(turn, index=idx, name="turnover"),
                       costs=pd.Series(cost, index=idx, name="costs"),
                       trades=pd.Series(ntr, index=idx, name="trades"),
                       traded=pd.Series(tn, index=idx, name="traded"))
    ev = pd.DataFrame(events, columns=["date", "instrument", "event", "how", "price", "value"])
    return HoldResult(res, ev, p)
