"""Live-readiness study: small-account simulation and the protective order policy.

  PYTHONPATH=src .venv/bin/python scripts/live_readiness_study.py [--out reports/live_readiness]

1. Small account: B1 (`spy_voltarget`), R3-1 (`spy_carver`) and R3-2 (`b1_trend_blend`) over DEV
   (2016–2022) at $2k/$5k/$10k/$25k through `backtest/small_account.py`, vs the frictionless and
   the research (5 bps) vector backtests. Cash is traded through BIL (the deployed cash vehicle);
   the strategies' signals still use the CASH T-bill index exactly as pre-registered.
2. Order policy: B1's fill-day shock rehearsals (stress.py shocks, moved to B1's first fill on or after
   each `DEFAULT_SHOCK_DATES` base date) re-run under market vs collared limit orders, plus the cost of
   the collar on normal days (missed fills, retries, CAGR difference) over 1993-02 → 2022 (real SPY
   bars only) and over DEV for the R3 strategies.

Collar selection rule, fixed before running: the widest collar is not wanted (it protects less);
choose the **tightest collar in {1%, 2%, 3%, 5%} whose normal-day cost for B1 over 1993–2022 is at most
2 bps/yr of CAGR and whose missed-fill rate is at most 5% of fill days.** Not a trial: execution policy
only, no strategy parameter changes, holdout never loaded (all data ≤ 2022-12-31).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from alpha_bot.backtest.research import DEV
from alpha_bot.backtest.small_account import (
    ZERO_FEES,
    SmallAccountConfig,
    cfg_with,
    simulate_small_account,
    small_account_table,
    tracking_stats,
    with_vehicle,
)
from alpha_bot.backtest.stress import DEFAULT_SHOCK_DATES, Shock, apply_shock, window_stats
from alpha_bot.backtest.vector import Panels
from alpha_bot.data.longhist import CASH, long_panels
from alpha_bot.execution.orders_policy import MARKET, OrderPolicy
from alpha_bot.execution.rebalance import RebalanceConfig
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.round3 import FDM_END, TREND_ASSETS, B1TrendBlend, SpyCarver, estimate_fdm

COLLARS = (0.01, 0.02, 0.03, 0.05)
FILL_SHOCKS = (Shock("flash −20% at open, recovers by close", "flash_open", -0.20, on_fill_day=True),
               Shock("flash −10% at open, recovers by close", "flash_open", -0.10, on_fill_day=True),
               Shock("gap −10% at open, persists", "gap", -0.10, on_fill_day=True),
               Shock("gap −20% at open, persists", "gap", -0.20, on_fill_day=True))
REAL_SPY_START = pd.Timestamp("1993-02-01")
HORIZON = 63


def strategy_weights(name: str, data: Panels, spy: Panels):
    if name == "spy_voltarget":
        s = SpyVolTarget(cash_symbol=CASH)
        w = s.weights(spy)
    elif name == "spy_carver":
        s = SpyCarver(fdm=estimate_fdm(spy.close["SPY"], 0.5, FDM_END))
        w = s.weights(spy)
    else:
        s = B1TrendBlend()
        w = s.weights(data)
    return w, pd.DatetimeIndex(s.rebalance)


def pct(x, d=2):
    return "n/a" if x is None or pd.isna(x) else f"{x * 100:+.{d}f}%"


# ------------------------------------------------------------------ 1. small account
def small_account_study(data: Panels) -> tuple[pd.DataFrame, pd.DataFrame]:
    spy = data.select(["SPY", CASH, "BIL"])
    rows, whole = [], []
    for name in ("spy_voltarget", "spy_carver", "b1_trend_blend"):
        w, reb = strategy_weights(name, data, spy.select(["SPY", CASH]) if name != "b1_trend_blend" else spy)
        w = with_vehicle(w, {CASH: "BIL"})
        s0 = data.index[data.index >= pd.Timestamp(DEV[0])][0]
        reb = reb.union(pd.DatetimeIndex([s0]))
        reb = reb[reb >= s0]
        rows.append(small_account_table(w, data, rebalance=reb, start=s0, end=DEV[1], label=name))
        whole.append(small_account_table(
            w, data, rebalance=reb, start=s0, end=DEV[1], label=name,
            cfg=SmallAccountConfig(rebalance=RebalanceConfig(order_style="opg_whole"))))
    return pd.concat(rows, ignore_index=True), pd.concat(whole, ignore_index=True)


def b1_attribution(data: Panels) -> pd.DataFrame:
    """Where B1's drag vs the research backtest comes from, at $10k: switch frictions off one at a time."""
    spy = data.select(["SPY", CASH])
    w, reb = strategy_weights("spy_voltarget", data, spy)
    w = with_vehicle(w, {CASH: "BIL"})
    s0 = data.index[data.index >= pd.Timestamp(DEV[0])][0]
    reb = reb.union(pd.DatetimeIndex([s0]))
    reb = reb[reb >= s0]
    nobuf = RebalanceConfig(cash_buffer=0.0)
    variants = {"engine defaults": SmallAccountConfig(),
                "no 1% cash buffer": SmallAccountConfig(rebalance=nobuf),
                "no buffer, no fees": SmallAccountConfig(rebalance=nobuf, fees=ZERO_FEES),
                "no buffer, no fees, no minimums": SmallAccountConfig(
                    rebalance=RebalanceConfig(cash_buffer=0.0, min_notional=0.0, min_fractional_notional=0.0),
                    fees=ZERO_FEES)}
    out = []
    for k, c in variants.items():
        t = small_account_table(w, data, rebalance=reb, start=s0, end=DEV[1], capitals=(10_000.0,), cfg=c)
        out.append({"variant": k, **t.iloc[0][["drag_vs_research_bps", "te_vs_research_bps",
                                                 "n_cash_short"]].to_dict()})
    return pd.DataFrame(out)


# ------------------------------------------------------------------ 2. order policy
def b1_run(panels: Panels, policy: OrderPolicy, capital=100_000.0, start=REAL_SPY_START, end=DEV[1]):
    s = SpyVolTarget(cash_symbol=CASH)
    w = s.weights(panels)
    reb = pd.DatetimeIndex(s.rebalance).union(pd.DatetimeIndex([panels.index[panels.index >= start][0]]))
    return simulate_small_account(w, panels, capital=capital, rebalance=reb, start=start, end=end,
                                  cfg=cfg_with(policy=policy))


def first_fill(res, base_date) -> pd.Timestamp | None:
    o = res.orders
    if o.empty:
        return None
    d = o.loc[(o["filled"] > 0) & (o["date"] >= pd.Timestamp(base_date)), "date"]
    return pd.Timestamp(d.iloc[0]) if len(d) else None


def policy_shock_study(spy: Panels, policies: dict[str, OrderPolicy]) -> pd.DataFrame:
    base_market = b1_run(spy, MARKET)
    base = {k: (base_market if p.mode == "market" else b1_run(spy, p)) for k, p in policies.items()}
    rows = []
    for d in DEFAULT_SHOCK_DATES:
        f = first_fill(base_market, d)        # same shock day for every policy: market's first fill day
        if f is None:
            continue
        i = spy.index.get_loc(f)
        w_end = spy.index[min(i + HORIZON, len(spy.index) - 1)]
        traded = base_market.orders[base_market.orders["date"] == f]
        traded_notional = float((traded["filled"] * traded["price"].astype(float)).sum())
        eq_prev = float(base_market.equity.iloc[base_market.equity.index.get_loc(f) - 1])
        for sh in FILL_SHOCKS:
            sp = apply_shock(spy, sh, f)
            for k, p in policies.items():
                res = b1_run(sp, p)
                s = window_stats(res.equity, f, w_end)
                b = window_stats(base[k].equity, f, w_end)
                rows.append({"shock": sh.name, "date": str(f.date()), "policy": k,
                             "traded_frac_day0": traded_notional / eq_prev,
                             "return": s["return"], "max_dd": s["max_dd"], "impact": s["return"] - b["return"],
                             "day0_filled_legs": int((res.orders.loc[res.orders["date"] == f, "filled"] > 0).sum())})
    df = pd.DataFrame(rows)
    mk = df[df["policy"] == "market"].set_index(["shock", "date"])["impact"]
    df["saved_vs_market"] = df.apply(lambda r: r["impact"] - mk.loc[(r["shock"], r["date"])], axis=1)
    return df


def policy_normal_days(data: Panels, spy: Panels, policies: dict[str, OrderPolicy]) -> pd.DataFrame:
    rows = []
    runs = {k: b1_run(spy, p) for k, p in policies.items()}
    m = runs["market"]
    for k, r in runs.items():
        o = r.orders
        fill_days = int(o["date"].nunique()) if len(o) else 0
        missed_days = int(o.loc[o["filled"] <= 0, "date"].nunique()) if len(o) else 0
        ts = tracking_stats(r.equity, m.equity)
        rows.append({"strategy": "spy_voltarget", "window": "1993-02→2022", "policy": k, "order_days": fill_days,
                     "days_with_unfilled_leg": missed_days, "missed_rate": missed_days / fill_days if fill_days else 0,
                     "retries": r.events["retries"], "cost_vs_market_bps_yr": ts["drag_bps_yr"],
                     "te_vs_market_bps": ts["te_bps"]})
    # R3 strategies over DEV (BIL as cash vehicle), market vs collars
    for name in ("spy_carver", "b1_trend_blend"):
        sp = data.select(["SPY", CASH, "BIL"])
        w, reb = strategy_weights(name, data, sp.select(["SPY", CASH]) if name == "spy_carver" else sp)
        w = with_vehicle(w, {CASH: "BIL"})
        s0 = data.index[data.index >= pd.Timestamp(DEV[0])][0]
        reb = reb.union(pd.DatetimeIndex([s0]))
        rr = {k: simulate_small_account(w, data, capital=100_000.0, rebalance=reb[reb >= s0], start=s0, end=DEV[1],
                                        cfg=cfg_with(policy=p)) for k, p in policies.items()}
        for k, r in rr.items():
            o = r.orders
            fd = int(o["date"].nunique()) if len(o) else 0
            md = int(o.loc[o["filled"] <= 0, "date"].nunique()) if len(o) else 0
            ts = tracking_stats(r.equity, rr["market"].equity)
            rows.append({"strategy": name, "window": "DEV 2016→2022", "policy": k, "order_days": fd,
                         "days_with_unfilled_leg": md, "missed_rate": md / fd if fd else 0,
                         "retries": r.events["retries"], "cost_vs_market_bps_yr": ts["drag_bps_yr"],
                         "te_vs_market_bps": ts["te_bps"]})
    return pd.DataFrame(rows)


def gap_frequency(spy: Panels) -> dict[str, float]:
    o, c = spy.open["SPY"], spy.close["SPY"].shift(1)
    g = (o / c - 1).loc[REAL_SPY_START:DEV[1]].dropna().abs()
    return {f">{int(x * 100)}%": float((g > x).mean()) for x in COLLARS} | {"n_sessions": int(len(g))}


# ------------------------------------------------------------------ report
def render(sa: pd.DataFrame, sa_whole: pd.DataFrame, attr: pd.DataFrame, shocks: pd.DataFrame, normal: pd.DataFrame,
           gaps: dict,
           chosen: str) -> str:
    L = ["# Live readiness: small-account simulation and order policy", "",
         "Generated by `scripts/live_readiness_study.py` (`backtest/small_account.py`, `execution/orders_policy.py`). "
         "DEV 2016-01-04 → 2022-12-30 for the small-account table; 1993-02 → 2022 (real SPY bars) for the B1 "
         "order-policy study. Holdout never loaded. Not trials: execution only, nothing logged to the registry.",
         "", "## 1. Small-account simulation (DEV)", "",
         "Real broker constraints: engine planner (1% cash buffer, 0.2% band, $25 min trade, $1 fractional "
         "minimum, OPG whole-share leg + fractional `day` leg), 5 bps slippage, SEC $20.60/M + FINRA TAF "
         "$0.000195/sh (cap $9.79) rounded up to the cent per order. *Frictionless* = vector engine at 0 bps; "
         "*research* = vector engine at 5 bps (the numbers the strategies were selected on). Drag = CAGR "
         "difference in bps/yr (positive = small account worse). TE = annualized std of daily return "
         "differences.", "",
         "| Strategy | Capital | CAGR | Sharpe | Drag vs frictionless (bps/yr) | TE vs frictionless (bps) | "
         "Drag vs research (bps/yr) | TE vs research (bps) | Fees (bps/yr) | Fees $ total | Avg idle cash | "
         "Orders | Skipped < $25 |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, r in sa.iterrows():
        L.append(f"| {r['strategy']} | ${r['capital']:,.0f} | {pct(r['cagr'])} | {r['sharpe']:.2f} | "
                 f"{r['drag_vs_frictionless_bps']:+.1f} | {r['te_vs_frictionless_bps']:.1f} | "
                 f"{r['drag_vs_research_bps']:+.1f} | {r['te_vs_research_bps']:.1f} | {r['fee_bps_yr']:.2f} | "
                 f"${r['fees_usd']:.2f} | {r['avg_cash_pct']:.2%} | {r['n_orders']} | {r['n_skipped_min_notional']} |")
    L += ["", "Reference CAGRs (scale-free): " + "; ".join(
        f"{n}: frictionless {pct(g['ref_cagr_frictionless'].iloc[0])}, research {pct(g['ref_cagr_research'].iloc[0])}"
        for n, g in sa.groupby("strategy", sort=False)), "",
        "### Whole shares only (`--order-style opg_whole`, fallback if fractional day orders are refused)", "",
        "| Strategy | Capital | CAGR | Drag vs research (bps/yr) | TE vs research (bps) | Avg idle cash |",
        "|---|---|---|---|---|---|"]
    for _, r in sa_whole.iterrows():
        L.append(f"| {r['strategy']} | ${r['capital']:,.0f} | {pct(r['cagr'])} | {r['drag_vs_research_bps']:+.1f} | "
                 f"{r['te_vs_research_bps']:.1f} | {r['avg_cash_pct']:.2%} |")
    L += ["", "### B1 at $10k: where the drag vs the research backtest comes from", "",
          "The remainder after removing buffer, fees and minimums is sizing at the prior close and filling at the "
          "open (the research engine sizes at the open itself), including buys cut when the open gaps up "
          "(*cash-short* events).", "",
          "| Variant | Drag vs research (bps/yr) | TE vs research (bps) | Cash-short events |", "|---|---|---|---|"]
    for _, r in attr.iterrows():
        L.append(f"| {r['variant']} | {r['drag_vs_research_bps']:+.1f} | {r['te_vs_research_bps']:.1f} | "
                 f"{int(r['n_cash_short'])} |")
    L += ["", "## 2. Order policy: market-on-open vs collared limit orders", "",
          "SPY open-vs-prior-close gap frequency, 1993-02 → 2022 (share of sessions): " +
          ", ".join(f"{k}: {v:.2%}" for k, v in gaps.items() if k != "n_sessions") + f" (n = {gaps['n_sessions']}).",
          "", "### Fill-day shocks (B1, $100k, impact = shocked − unshocked return over the fill day's prior close → "
          f"{HORIZON} sessions, same policy)", "",
          "| Shock | Fill day | Traded share of equity | Policy | Return | Max DD | Impact | Saved vs market |",
          "|---|---|---|---|---|---|---|---|"]
    for _, r in shocks.iterrows():
        L.append(f"| {r['shock']} | {r['date']} | {r['traded_frac_day0']:.2f} | {r['policy']} | {pct(r['return'])} | "
                 f"{pct(r['max_dd'])} | {pct(r['impact'])} | {pct(r['saved_vs_market'])} |")
    L += ["", "Mean saved vs market per shock type: ", ""]
    g = shocks[shocks["policy"] != "market"].groupby(["shock", "policy"], sort=False)["saved_vs_market"].mean()
    L += ["| Shock | Policy | Mean saved |", "|---|---|---|"]
    L += [f"| {s} | {p} | {pct(v)} |" for (s, p), v in g.items()]
    L += ["", "### Normal days: what the collar costs (no shocks)", "",
          "| Strategy | Window | Policy | Order days | Days with an unfilled leg | Missed rate | Retries | "
          "Cost vs market (bps/yr, + = collar worse) | TE vs market (bps) |", "|---|---|---|---|---|---|---|---|---|"]
    for _, r in normal.iterrows():
        L.append(f"| {r['strategy']} | {r['window']} | {r['policy']} | {r['order_days']} | "
                 f"{r['days_with_unfilled_leg']} | {r['missed_rate']:.1%} | {r['retries']} | "
                 f"{r['cost_vs_market_bps_yr']:+.2f} | {r['te_vs_market_bps']:.1f} |")
    L += ["", f"**Selected collar (rule fixed before the run, see script docstring): {chosen}.**", ""]
    return "\n".join(L)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=Path("reports/live_readiness"))
    a = ap.parse_args(argv)
    data = long_panels(list(TREND_ASSETS) + ["BIL", CASH], end=DEV[1], extend=True)
    data.meta = {**data.meta, "calendar": data.index}
    sa, sa_whole = small_account_study(data)
    attr = b1_attribution(data)
    spy = long_panels(["SPY", CASH], start="1980-01-01", end=DEV[1], extend=True)
    policies = {"market": MARKET} | {f"collar {int(c * 100)}%": OrderPolicy("collar", c) for c in COLLARS}
    shocks = policy_shock_study(spy, policies)
    normal = policy_normal_days(data, spy, policies)
    gaps = gap_frequency(spy)
    b1n = normal[normal["strategy"] == "spy_voltarget"].set_index("policy")
    chosen = "none qualified (keep market orders)"
    for c in COLLARS:
        k = f"collar {int(c * 100)}%"
        if b1n.at[k, "cost_vs_market_bps_yr"] <= 2.0 and b1n.at[k, "missed_rate"] <= 0.05:
            chosen = k
            break
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "small_account_and_order_policy.md").write_text(render(sa, sa_whole, attr, shocks, normal, gaps, chosen))
    (a.out / "results.json").write_text(json.dumps(
        {"small_account": sa.to_dict("records"), "small_account_whole": sa_whole.to_dict("records"),
         "b1_attribution": attr.to_dict("records"),
         "shocks": shocks.to_dict("records"), "normal": normal.to_dict("records"), "gaps": gaps, "chosen": chosen},
        indent=1, default=str))
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    print(sa.round(4).to_string())
    print(sa_whole[["strategy", "capital", "cagr", "drag_vs_research_bps", "te_vs_research_bps",
                    "avg_cash_pct"]].round(4).to_string())
    print(shocks.round(4).to_string())
    print(normal.round(4).to_string())
    print(gaps, "chosen:", chosen)


if __name__ == "__main__":
    main()

