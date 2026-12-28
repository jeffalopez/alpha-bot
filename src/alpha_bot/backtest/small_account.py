"""Small-account simulator: a strategy at real-money sizes ($2k–$25k) under real broker constraints.

The research engines (`vector.py`, `engine.py`) trade any fraction of a share, at any size, with no
fees. Real accounts can't. This simulator replays a strategy's target weights through the **same
order planner the paper/live engine uses** (`execution/rebalance.plan_rebalance`) and a broker-like
fill model, so the gap between it and the research backtest is the cost of running the strategy for
real at a given account size.

What it models (defaults = the paper engine's defaults):
- **Timing:** decide at the close of t (weights row t), size with the close of t, fill at the open
  of t+1. Same as every backtest here.
- **Planner:** `RebalanceConfig` from the engine: 1% cash buffer, 0.2% drift band, $25 minimum trade
  (full exits exempt), whole shares for non-fractionable symbols, and the ``opg`` leg split: the
  whole-share part as a market-on-open order and any fractional remainder as a ``day`` order
  (dropped if under Alpaca's $1 notional minimum). ``order_style="opg_whole"`` is the whole-shares-only
  fallback if fractional day orders are refused.
- **Fractionability per symbol:** `fractionable` dict (default: every symbol fractionable, true for
  SPY and the ETFs used here at Alpaca).
- **Buy budget = the live engine's (default, `engine_budget=True`):** each run's legs come from
  `execution/shadow.plan_engine_legs`, the engine's own pipeline: plan at the prior close, collar the legs,
  then cut the BUY legs (fractional first, then whole pro rata; `live.clip_buys_to_buying_power`) so that,
  reserved at their limit price, they fit ``(1 − BP_SAFETY) ×`` the cash held before the auction. Sells in the
  same auction fund nothing, so a rotation buys its sell-funded part one session later, and an all-in
  bootstrap is trimmed ~1.5% (2% collar; ~4.5% at 5%). A clipped run counts as ``bp_clipped`` and is
  re-planned at the next close (the engine's ``repair``, sharing the retry budget). `engine_budget=False`
  restores the older models below (`sells_fund_buys`, `bp_clip`).
- **Post-open buy leg (`postopen=True`, default; execution/postopen.py):** on a clipped day, after the open's
  legs fill, `shadow.plan_postopen_legs` (the engine's own pass) re-plans toward the same target at the same
  prior close from the post-auction positions and cash, buys of the clipped symbols only, as ``day`` limits
  collared around that close within the same never-borrow budget; they are priced on the day's bar (at the open
  when marketable, else at the limit if reached). Only what is still clipped after it waits for the next close.
  Orders rows carry ``phase`` = open | postopen. `postopen=False` = the one-session rotation lag.
- **The live account (`live`, GO_LIVE G5 since 2026-12-28):** each trade day is `shadow.live_trade_day`, the
  LIVE engine's own steps and settings (`shadow.LiveSteps` from `live_mode.live_rebalance_config` /
  `live_postopen_config`, never restated: lesson L9): pre-open whole shares only, sized with the collar-covering
  cash buffer and the minimum trade scaled to the account; then the post-open pass (sells, then buys, fractional
  remainders down to $1) and the leftover-cash top-up to the target buffer, all priced on the day's bar. Overrides
  `rebalance` for planning (`rebalance` should be ``live.morning``), `postopen` and the clipped-day pass above.
- **Fills:** `orders_policy.simulate_fill` (market, or collared limit orders), with `slippage_bps`
  against us. Buys are capped at available cash after sells (no margin): if an open gaps up past the
  cash buffer, the buy is cut to what cash allows (counted as a ``cash_short`` event).
- **Fees on sells** (`FeeSchedule`): SEC Section 31 fee ($20.60 per $1M of sales, FY2026) and FINRA
  TAF ($0.000195/share, capped at $9.79 per trade, 2026), each rounded **up to the cent per order**
  (Alpaca rounds fees up to the currency precision; per-order rounding is the conservative reading).
  Commissions are $0 at Alpaca. CAT fees are optional (`cat_per_share`, default 0).
- **Retries:** under a collar policy an unfilled leg is re-planned at the next close toward the
  then-current target, up to `policy.max_retries` times (the engine's ``repair`` path).
- **Per-symbol costs (optional, scaling study):** `slippage_by_symbol` (bps, e.g. half the quoted spread of a
  thin leveraged ETF) replaces `slippage_bps` for that symbol, and `impact` adds a square-root market-impact
  term `impact_coef · σ_daily · √(order notional / ADV)` per order (`impact = {symbol: (σ_daily, ADV $)}`).
- **Legacy cash account (`engine_budget=False`):** with `sells_fund_buys=False`, buys are submitted pre-open
  next to the sells, so
  they can only use the cash held *before* the session's sells fill, reserved at the limit price (or the
  reference price for a market order). A buy that doesn't fit is rejected (``bp_rejected``) and the shortfall
  is re-planned at the next close (the repair path), whatever the order policy. This is how a no-margin
  account behaves if pending sell proceeds don't count as buying power (paper's 4× margin hides it).
  `bp_clip=True` models the engine fix: shrink the buy to fit the buying power left (at the limit price)
  and let the repair path buy the rest after the sells settle into cash.

Not modeled (see docs/GO_LIVE.md → limitations): dividends as cash (prices are total-return
adjusted, so dividends are reinvested implicitly), share counts on *adjusted* rather than actual
historical prices (adjusted prices are lower in early years, so whole-share granularity is slightly
understated), partial fills, market impact (≈ 0 at these sizes in SPY-class ETFs), interest on idle
cash, and taxes.

`small_account_table` runs several capital levels against the frictionless (0 bps, fractional, no
fees) and research (5 bps) vector backtests and reports tracking error and cost drag in bps/yr.
Not a trial: nothing is selected or tuned on returns, nothing is logged to the registry.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import pandas as pd

from alpha_bot.backtest.vector import Panels, rebalance_dates, run_vector_backtest
from alpha_bot.core.types import Side
from alpha_bot.execution.orders_policy import MARKET, OrderPolicy, simulate_fill, to_order_spec
from alpha_bot.execution.rebalance import RebalanceConfig, plan_rebalance
from alpha_bot.execution.shadow import (
    LiveSteps,
    clipped_symbols,
    live_trade_day,
    plan_engine_legs,
    plan_postopen_legs,
)

TRADING_DAYS = 252
CAPITALS = (2_000.0, 5_000.0, 10_000.0, 25_000.0)


@dataclass(frozen=True)
class FeeSchedule:
    sec_rate: float = 20.60e-6        # $ per $ of sale proceeds (SEC fee rate advisory, FY2026)
    taf_per_share: float = 0.000195   # FINRA TAF on sales, 2026
    taf_cap: float = 9.79             # per trade, 2026
    cat_per_share: float = 0.0        # Consolidated Audit Trail fee (buys and sells); off by default
    round_up_cents: bool = True


ZERO_FEES = FeeSchedule(0.0, 0.0, 0.0, 0.0, False)
DEFAULT_FEES = FeeSchedule()


def _ceil_cent(x: float) -> float:
    return math.ceil(x * 100 - 1e-7) / 100 if x > 0 else 0.0


def order_fees(side: Side, qty: float, price: float, fees: FeeSchedule = DEFAULT_FEES) -> float:
    """Regulatory fees for one filled order. SEC and TAF apply to sells only."""
    rnd = _ceil_cent if fees.round_up_cents else (lambda v: v)
    total = rnd(qty * fees.cat_per_share) if fees.cat_per_share else 0.0
    if side is Side.SELL:
        total += rnd(qty * price * fees.sec_rate) + rnd(min(qty * fees.taf_per_share, fees.taf_cap))
    return total


@dataclass(frozen=True)
class SmallAccountConfig:
    rebalance: RebalanceConfig = field(default_factory=RebalanceConfig)
    slippage_bps: float = 5.0
    fees: FeeSchedule = field(default_factory=FeeSchedule)
    policy: OrderPolicy = MARKET
    fractionable: dict[str, bool] | None = None    # None = every symbol fractionable
    slippage_by_symbol: dict[str, float] | None = None       # bps per symbol; others use slippage_bps
    impact: dict[str, tuple[float, float]] | None = None     # symbol -> (daily vol, ADV in $): √-law impact
    impact_coef: float = 1.0
    sells_fund_buys: bool = True      # False = cash account: buys limited to pre-open cash, reserved at limit
    bp_clip: bool = False             # cash account: shrink a buy to the buying power left instead of rejecting it
    engine_budget: bool = True        # the live engine's never-borrow clip (default); False = the legacy models
    postopen: bool = True             # engine_budget: clipped buys get the same-morning post-open pass (the engine's)
    live: LiveSteps | None = None     # the LIVE engine's trade day (module doc); its settings, never restated


def order_cost_bps(cfg: SmallAccountConfig, symbol: str, notional: float) -> float:
    """Slippage + market impact in bps for one order of `notional` dollars in `symbol`."""
    base = (cfg.slippage_by_symbol or {}).get(symbol, cfg.slippage_bps)
    imp = (cfg.impact or {}).get(symbol)
    if imp is None or not (imp[1] > 0) or notional <= 0:
        return base
    return base + cfg.impact_coef * imp[0] * math.sqrt(notional / imp[1]) * 1e4


@dataclass
class SmallAccountResult:
    equity: pd.Series
    cash: pd.Series
    orders: pd.DataFrame          # one row per planned leg: date, symbol, side, leg, tif, qty, filled, price, fee
    fees: float
    slippage: float               # $ paid vs the open
    events: dict[str, int]

    @property
    def returns(self) -> pd.Series:
        return self.equity.pct_change().dropna()


def simulate_small_account(weights: pd.DataFrame, panels: Panels, *, capital: float,
                           rebalance: str | pd.DatetimeIndex = "daily", start=None, end=None,
                           cfg: SmallAccountConfig | None = None) -> SmallAccountResult:
    """Simulate `weights` (dates × symbols, decided at close t) at `capital` dollars.

    `rebalance`: decision dates (as in the vector engine). The first decision is at the close of the
    first session ≥ `start`.
    """
    cfg = cfg or SmallAccountConfig()
    pol = cfg.policy
    idx = panels.index
    if start is not None:
        idx = idx[idx >= pd.Timestamp(start)]
    if end is not None:
        idx = idx[idx <= pd.Timestamp(end)]
    if len(idx) < 2:
        raise ValueError("need at least two sessions")
    syms = [s for s in weights.columns if s in panels.symbols]
    w = weights.reindex(columns=syms)
    w = w.reindex(w.index.union(idx)).ffill().reindex(idx).fillna(0.0).clip(lower=0.0)
    C = panels.close.reindex(index=idx, columns=syms).ffill()
    OP = panels.open.reindex(index=idx, columns=syms)
    H = panels.high.reindex(index=idx, columns=syms)
    L = panels.low.reindex(index=idx, columns=syms)
    frac = {s: True for s in syms} if cfg.fractionable is None else {s: bool(cfg.fractionable.get(s, False))
                                                                    for s in syms}
    reb = set(rebalance_dates(idx, rebalance))
    reb.add(idx[0])

    shares: dict[str, float] = {}
    cash = float(capital)
    pending = None
    retries = 0
    eq, cash_s, rows = [], [], []
    tot_fee = tot_slip = 0.0
    ev = {"rebalances": 0, "orders": 0, "unfilled": 0, "retries": 0, "cash_short": 0, "skipped_min_notional": 0,
          "dust_dropped": 0, "bp_rejected": 0, "bp_clipped": 0, "postopen_passes": 0, "postopen_clipped": 0}

    engine = cfg.engine_budget

    def fill_leg(d, o, spec, oq: float, row: dict) -> bool:
        """Fill one leg of `oq` shares on session `d` (fees, slippage, cash guard). False = no fill (unfilled)."""
        nonlocal cash, tot_fee, tot_slip
        op, hi, lo = OP.at[d, o.symbol], H.at[d, o.symbol], L.at[d, o.symbol]
        fp = simulate_fill(spec, op, hi, lo, order_cost_bps(cfg, o.symbol, oq * o.est_price))
        if fp is None:
            ev["unfilled"] += 1
            rows.append(row)
            return False
        q = oq
        if o.side is Side.SELL:
            q = min(q, shares.get(o.symbol, 0.0))
            fee = order_fees(Side.SELL, q, fp, cfg.fees)
            cash += q * fp - fee
            shares[o.symbol] = shares.get(o.symbol, 0.0) - q
        else:
            fee = order_fees(Side.BUY, q, fp, cfg.fees)
            if q * fp + fee > cash + 1e-9:
                ev["cash_short"] += 1
                room = max(cash - fee, 0.0) / fp
                q = math.floor(room) if o.leg == "w" else math.trunc(room * 1e6) / 1e6
                fee = order_fees(Side.BUY, q, fp, cfg.fees)
            if q <= 0 or q * fp < cfg.rebalance.min_fractional_notional:
                rows.append(row)
                return True
            cash -= q * fp + fee
            shares[o.symbol] = shares.get(o.symbol, 0.0) + q
        tot_fee += fee
        tot_slip += abs(fp - op) * q
        row.update(filled=q, price=fp, fee=fee)
        rows.append(row)
        return True

    def leg_row(d, o, spec, phase: str = "open") -> dict:
        return {"date": d, "symbol": o.symbol, "side": o.side.value, "leg": o.leg, "tif": o.time_in_force,
                "order_type": spec.order_type, "limit": spec.limit_price, "ref": o.est_price, "qty": o.qty,
                "filled": 0.0, "price": None, "fee": 0.0, "open": OP.at[d, o.symbol], "phase": phase}

    for i, d in enumerate(idx):
        unfilled = False
        bp_rej = False
        if pending is not None and cfg.live is not None:      # the live engine's trade day (module doc)
            target, ref = pending

            def fill(o, spec, phase: str, d=d) -> bool:
                ev["orders"] += 1
                return fill_leg(d, o, spec, o.qty, leg_row(d, o, spec, phase))

            day = live_trade_day(target, shares, ref, lambda: cash, steps=cfg.live, fractionable=frac, fill=fill)
            ev["skipped_min_notional"] += sum("min notional" in k.reason for k in day.morning.plan.skipped)
            ev["dust_dropped"] += sum("below $" in n for n in day.notes)
            ev["bp_clipped"] += int(day.morning.clipped)
            ev["postopen_passes"] += 1
            ev["postopen_clipped"] += int(day.clipped)
            unfilled, bp_rej, pending = day.unfilled, day.clipped, None
            if not unfilled and not bp_rej:
                retries = 0
        elif pending is not None:
            legs, clipped, post = pending
            legs = sorted(legs, key=lambda x: x[0].side is Side.BUY)              # sells first
            bp_left = cash                                   # cash account: pre-open cash only
            for o, spec in legs:
                row = leg_row(d, o, spec)
                ev["orders"] += 1
                oq = o.qty
                if not engine and not cfg.sells_fund_buys and o.side is Side.BUY:
                    px_res = spec.limit_price or o.est_price
                    if oq * px_res > bp_left + 1e-9:
                        bp_rej = True
                        fit = max(bp_left, 0.0) / px_res
                        fit = math.floor(fit) if o.leg == "w" else math.trunc(fit * 1e6) / 1e6
                        if not cfg.bp_clip or fit * o.est_price < max(cfg.rebalance.min_fractional_notional, 1e-9):
                            ev["bp_rejected"] += 1
                            rows.append(row)
                            continue
                        ev["bp_clipped"] += 1
                        oq = fit
                    bp_left -= oq * px_res
                if not fill_leg(d, o, spec, oq, row):
                    unfilled = True
            if clipped and post is not None:                 # the post-open pass (execution/postopen.py)
                target, ref, syms = post
                held = {s: q for s, q in shares.items() if abs(q) > 1e-12}
                eq_ref = cash + sum(q * ref.get(s, 0.0) for s, q in held.items())
                if eq_ref > 0:
                    pl = plan_postopen_legs(target, held, ref, eq_ref, cash, policy=pol, rcfg=cfg.rebalance,
                                            symbols=syms, fractionable=frac)
                    ev["postopen_passes"] += 1
                    ev["postopen_clipped"] += int(pl.clipped)
                    for o, spec in pl.legs:
                        ev["orders"] += 1
                        if not fill_leg(d, o, spec, o.qty, leg_row(d, o, spec, "postopen")):
                            unfilled = True
                    clipped = pl.clipped
            pending = None
            bp_rej = bp_rej or clipped                       # engine clip left after the post-open pass: repair
            if not unfilled and not bp_rej:
                retries = 0

        px = C.loc[d]
        mark = sum(q * px[s] for s, q in shares.items() if q and math.isfinite(px[s]))
        equity = cash + mark
        eq.append(equity)
        cash_s.append(cash)

        if i + 1 >= len(idx):
            continue
        retry = ((unfilled and pol.mode != "market") or bp_rej) and retries < pol.max_retries
        if d in reb or retry:
            if retry and d not in reb:
                retries += 1
                ev["retries"] += 1
            elif d in reb:
                retries = 0
            target = {s: float(x) for s, x in w.loc[d].items() if x > 0}
            prices = {s: float(p) for s, p in px.items() if math.isfinite(p) and p > 0}
            if equity <= 0:
                continue
            held = {s: q for s, q in shares.items() if abs(q) > 1e-12}
            post = None
            if cfg.live is not None:                         # planned and filled at the next session (above)
                ev["rebalances"] += 1
                pending = (target, prices)
                continue
            if engine:
                day = plan_engine_legs(target, held, prices, equity, cash, policy=pol, rcfg=cfg.rebalance,
                                       fractionable=frac)
                plan, legs, clipped = day.plan, day.legs, day.clipped
                ev["bp_clipped"] += int(clipped)
                if clipped and cfg.postopen:                 # same target, same sizing prices, clipped symbols
                    post = (target, prices, clipped_symbols(day.clip))
            else:
                plan = plan_rebalance(target, held, prices, equity, cash, fractionable=frac, cfg=cfg.rebalance)
                legs = [(o, to_order_spec(o.symbol, o.side, o.qty, o.time_in_force, o.est_price, pol, o.leg))
                        for o in plan.orders]
                clipped = False
            ev["rebalances"] += 1
            ev["skipped_min_notional"] += sum("min notional" in s.reason for s in plan.skipped)
            ev["dust_dropped"] += sum("below $" in n for n in plan.notes)
            if legs:
                pending = (legs, clipped, post)
            elif clipped:                                    # every buy cut to zero: post-open pass / next close
                pending = ([], True, post)

    return SmallAccountResult(equity=pd.Series(eq, index=idx, name="equity"), cash=pd.Series(cash_s, index=idx),
                              orders=pd.DataFrame(rows), fees=tot_fee, slippage=tot_slip, events=ev)


# ===================================================================== comparison
def _cagr(eq: pd.Series) -> float:
    years = (len(eq) - 1) / TRADING_DAYS
    return float((eq.iloc[-1] / eq.iloc[0]) ** (1 / years) - 1) if years > 0 and eq.iloc[0] > 0 else float("nan")


def _sharpe(eq: pd.Series) -> float:
    r = eq.pct_change().dropna()
    return float(r.mean() / r.std(ddof=1) * math.sqrt(TRADING_DAYS)) if r.std(ddof=1) > 0 else float("nan")


def tracking_stats(sim: pd.Series, ref: pd.Series) -> dict[str, float]:
    """Annualized tracking error of daily returns, CAGR drag (bps/yr, positive = sim worse), final gap."""
    both = pd.concat([sim.rename("s"), ref.rename("r")], axis=1).dropna()
    diff = (both["s"].pct_change() - both["r"].pct_change()).dropna()
    return {"te_bps": float(diff.std(ddof=1) * math.sqrt(TRADING_DAYS) * 1e4) if len(diff) > 1 else float("nan"),
            "drag_bps_yr": (_cagr(both["r"]) - _cagr(both["s"])) * 1e4,
            "final_gap": float(both["s"].iloc[-1] / both["s"].iloc[0] - both["r"].iloc[-1] / both["r"].iloc[0])}


def references(weights: pd.DataFrame, panels: Panels, rebalance, start=None, end=None,
               research_bps: float = 5.0, band: float = 0.002) -> dict[str, pd.Series]:
    """Frictionless (0 bps, fractional, no minimums, no fees) and research (5 bps) vector backtests."""
    kw = dict(rebalance=rebalance, start=start, end=end, band=band, initial_cash=100_000.0)
    cl = panels.close if end is None else panels.close.loc[:pd.Timestamp(end)]
    return {"frictionless": run_vector_backtest(weights, panels.open, cl, slippage_bps=0.0, **kw).equity,
            "research": run_vector_backtest(weights, panels.open, cl, slippage_bps=research_bps, **kw).equity}


def small_account_table(weights: pd.DataFrame, panels: Panels, *, rebalance, start=None, end=None,
                        capitals: tuple[float, ...] = CAPITALS, cfg: SmallAccountConfig | None = None,
                        label: str = "") -> pd.DataFrame:
    """One row per capital level: CAGR, Sharpe, TE and drag vs frictionless and research runs, fee and
    slippage drag in bps/yr of average equity, average idle cash, and event counts."""
    cfg = cfg or SmallAccountConfig()
    refs = references(weights, panels, rebalance, start, end)
    rows = []
    for cap in capitals:
        r = simulate_small_account(weights, panels, capital=cap, rebalance=rebalance, start=start, end=end, cfg=cfg)
        years = (len(r.equity) - 1) / TRADING_DAYS
        avg_eq = float(r.equity.mean())
        vs_f = tracking_stats(r.equity, refs["frictionless"])
        vs_r = tracking_stats(r.equity, refs["research"])
        rows.append({"strategy": label, "capital": cap, "cagr": _cagr(r.equity), "sharpe": _sharpe(r.equity),
                     "ref_cagr_frictionless": _cagr(refs["frictionless"]), "ref_cagr_research": _cagr(refs["research"]),
                     "te_vs_frictionless_bps": vs_f["te_bps"], "drag_vs_frictionless_bps": vs_f["drag_bps_yr"],
                     "te_vs_research_bps": vs_r["te_bps"], "drag_vs_research_bps": vs_r["drag_bps_yr"],
                     "fee_bps_yr": r.fees / avg_eq / years * 1e4, "slippage_bps_yr": r.slippage / avg_eq / years * 1e4,
                     "fees_usd": r.fees, "avg_cash_pct": float((r.cash / r.equity).mean()),
                     **{f"n_{k}": v for k, v in r.events.items()}})
    return pd.DataFrame(rows)


def with_vehicle(weights: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    """Rename weight columns (e.g. {"CASH": "BIL"}: the T-bill index traded through BIL)."""
    out = weights.rename(columns=mapping)
    return out.T.groupby(level=0).sum().T if out.columns.duplicated().any() else out


def cfg_with(cfg: SmallAccountConfig | None = None, **kw) -> SmallAccountConfig:
    return replace(cfg or SmallAccountConfig(), **kw)


__all__ = ["CAPITALS", "FeeSchedule", "SmallAccountConfig", "SmallAccountResult", "ZERO_FEES", "cfg_with",
           "order_cost_bps", "order_fees", "references", "simulate_small_account", "small_account_table",
           "tracking_stats", "with_vehicle"]
