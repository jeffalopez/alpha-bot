"""Real-money scaling playbook: the three live candidates at $2k → $1M under real broker constraints.

  PYTHONPATH=src:scripts .venv/bin/python scripts/scaling_playbook.py \
      [--liquidity reports/live_readiness/liquidity_probe.json] [--out reports/live_readiness]

Candidates (deployed specs, cash traded through BIL, signals on the CASH T-bill index as pre-registered):
B1 `spy_voltarget` (slot1, collar 2%), R4-1 `core_portfolio` (slot8, collar 2%), R7-1 `core_growth` (slot5,
collar 5%; leveraged ETFs, actual bars where clean, synthetic before / for EFO and TYD, as in research).

1. Small account at CAPITALS over DEV 2016-01-04 → 2022-12-30 (`backtest/small_account.py`), fractional and
   whole-shares-only, collared orders, regulatory fees at the **2027** FINRA TAF rate (the higher one;
   TAF is paused 2026-10-01 → 12-31), and a **liquidity-aware cost model**: per order, max(5 bps, half the
   p90 quoted spread) plus √-law impact σ_daily·√(order $ / ADV $), with ADV and spreads from the read-only
   liquidity probe (scripts/liquidity_probe.py, Aug–Oct 2026 volume/quotes; no post-2022 returns are used).
   Compared with the research backtest (vector engine, 5 bps flat): drag (bps/yr) and tracking error.
2. Variants at $10k and $1M: market-on-open instead of the collar, no 1% cash buffer, `margin_legacy` (the
   pre-2026-11-01 budget: same-auction sells fund buys), legacy cash account
   (pre-open buys can't use same-session sell proceeds and are reserved at the limit price: as the engine
   stood before 2026-11, rejected if they don't fit; `_clip` = shrink to fit per order and buy the rest on the
   repair run), and the plain 5 bps cost model (no liquidity).
3. Capacity: per leg, the largest position and the p95/max single trade as a share of capital (DEV), and the
   capital at which they reach 1% / 5% of ADV and 100% of the median opening-auction print.

Not a trial: execution only; no strategy parameter is chosen; holdout never loaded (every loader ≤ 2022).
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_bot.backtest.research import DEV
from alpha_bot.backtest.small_account import (
    FeeSchedule,
    SmallAccountConfig,
    references,
    simulate_small_account,
    tracking_stats,
    with_vehicle,
)
from alpha_bot.backtest.small_account_fidelity import live_steps
from alpha_bot.backtest.vector import Panels, rebalance_dates, run_vector_backtest
from alpha_bot.data.levered import FUNDS, load_fund_bars, with_funds
from alpha_bot.data.longhist import CASH, long_panels
from alpha_bot.execution.orders_policy import MARKET, OrderPolicy
from alpha_bot.execution.rebalance import RebalanceConfig
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.round3 import TREND_ASSETS
from alpha_bot.strategies.round4 import CorePortfolio
from alpha_bot.strategies.round7 import CoreGrowth

CAPITALS = (2_000.0, 5_000.0, 10_000.0, 25_000.0, 50_000.0, 100_000.0, 250_000.0, 1_000_000.0)
FEES_2027 = FeeSchedule(taf_per_share=0.000232, taf_cap=11.61)
COLLAR = {"spy_voltarget": 0.02, "core_portfolio": 0.02, "core_growth": 0.05}
VARIANT_CAPITALS = (10_000.0, 100_000.0, 1_000_000.0)
G5_CAPITALS = (500.0, 750.0, 1_000.0)                 # the small live account's amounts (GO_LIVE_PLAN row T4g)
G5_SLOT = {"spy_voltarget": "slot1", "core_portfolio": "slot8", "core_growth": "slot5"}   # the live config copies it
TRADING_DAYS = 252


# ------------------------------------------------------------------ data and weights
def build_data() -> Panels:
    p = long_panels(list(TREND_ASSETS) + [CASH, "BIL"], end=DEV[1], extend=True)
    syms = [f.symbol for f in FUNDS.values()]
    d = with_funds(p, FUNDS, CASH, actual=load_fund_bars(syms, end=DEV[1]))
    d.meta = {**d.meta, "calendar": d.index}
    return d


def candidate_weights(name: str, data: Panels) -> tuple[pd.DataFrame, pd.DatetimeIndex]:
    if name == "spy_voltarget":
        s = SpyVolTarget(cash_symbol=CASH)
        w = s.weights(data.select(["SPY", CASH]))
    elif name == "core_portfolio":
        s = CorePortfolio(cash_symbol=CASH)
        w = s.weights(data.select(list(TREND_ASSETS) + [CASH]))
    else:
        s = CoreGrowth(cash_symbol=CASH)
        w = s.weights(data.select(list(TREND_ASSETS) + [CASH] + [f.symbol for f in FUNDS.values()]))
    reb = pd.DatetimeIndex(rebalance_dates(data.index, s.rebalance))
    w = with_vehicle(w, {CASH: "BIL"})
    s0 = data.index[data.index >= DEV[0]][0]
    reb = reb.union(pd.DatetimeIndex([s0]))
    return w, reb[reb >= s0]


# ------------------------------------------------------------------ cost model
def liquidity_inputs(liq: dict, data: Panels) -> tuple[dict[str, float], dict[str, tuple[float, float]]]:
    """Per-symbol slippage (bps) = max(5, half the p90 quoted spread); impact = (σ_daily over DEV, ADV $)."""
    slip, imp = {}, {}
    rets = data.close.loc[DEV[0]:DEV[1]].pct_change(fill_method=None)
    for s, v in liq["volume"].items():
        sp = liq["spread"].get(s, {})
        slip[s] = max(5.0, sp.get("p90_bps", 10.0) / 2)
        if s in rets:
            sig = float(rets[s].std())
            if math.isfinite(sig) and v["median_dollar"] > 0:
                imp[s] = (sig, float(v["median_dollar"]))
    return slip, imp


def configs(name: str, slip, imp) -> dict[str, SmallAccountConfig]:
    pol = OrderPolicy("collar", COLLAR[name])
    liq = dict(slippage_by_symbol=slip, impact=imp, fees=FEES_2027, policy=pol)
    return {"fractional": SmallAccountConfig(**liq),
            "whole": SmallAccountConfig(rebalance=RebalanceConfig(order_style="opg_whole"), **liq),
            "market": SmallAccountConfig(**{**liq, "policy": MARKET}),
            "no_buffer": SmallAccountConfig(rebalance=RebalanceConfig(cash_buffer=0.0), **liq),
            # legacy budget models (engine_budget=False): pre-2026-11-01 margin-like, and the older cash-account
            # studies; every other variant uses the live engine's never-borrow budget (the default)
            "margin_legacy": SmallAccountConfig(engine_budget=False, **liq),
            # the never-borrow engine WITHOUT the post-open buy leg (2026-11-01 → its merge): clipped buys wait a
            # session (the one-session rotation lag)
            "next_day_lag": SmallAccountConfig(postopen=False, **liq),
            "cash_account": SmallAccountConfig(sells_fund_buys=False, engine_budget=False, **liq),
            "cash_account_clip": SmallAccountConfig(sells_fund_buys=False, bp_clip=True, engine_budget=False, **liq),
            "flat_5bps": SmallAccountConfig(fees=FEES_2027, policy=pol)}


def slot_policy(name: str, repo: Path = Path(".")) -> OrderPolicy:
    """The paper slot's order policy, which the live config copies (execution/live_mode.live_config)."""
    from alpha_bot.execution.slots import load_slots

    return load_slots(repo / "config" / "paper_slots.yml").slot(G5_SLOT[name]).policy()


def live_g5_configs(capital: float, policy: OrderPolicy, slip, imp) -> dict[str, SmallAccountConfig]:
    """GO_LIVE G5 at a live amount: the LIVE engine's own trade day and settings at `capital` (its ``active_cap``):
    `small_account_fidelity.live_steps` = `live_mode.live_rebalance_config` / `live_postopen_config` (scaled minimum
    trade, collar-covering cash buffer, whole shares pre-open, the post-open fractional pass, the leftover-cash
    top-up). Nothing restated here (lesson L9); tests/test_scaling_g5_live.py pins it to `LiveModeEngine`."""
    out = {}
    for v in ("fractional", "whole"):
        st = live_steps(v, capital, policy)
        out[v] = SmallAccountConfig(rebalance=st.morning, policy=st.policy, live=st, slippage_by_symbol=slip,
                                    impact=imp, fees=FEES_2027)
    return out


def g5_live(strategies: list[str], liq: dict, results: Path, capitals=G5_CAPITALS,
            repo: Path = Path(".")) -> list[dict]:
    """Re-run G5 at `capitals` with the live engine's configuration and replace those rows (fractional / whole) of
    `results` (scaling_results.json, read by ops/golive.g5 and GO_LIVE_PLAN row T4g). Other rows are kept."""
    data = build_data()
    slip, imp = liquidity_inputs(liq, data)
    rows = []
    for name in strategies:
        w, reb = candidate_weights(name, data)
        ref = references(w, data, reb, start=reb[0], end=DEV[1])["research"]
        pol = slot_policy(name, repo)
        for cap in capitals:
            for v, cfg in live_g5_configs(cap, pol, slip, imp).items():
                r = run_row(name, v, cap, w, data, reb, cfg, ref)
                rc = cfg.rebalance
                r.update(source=f"scaling_playbook.g5_live {pd.Timestamp.today().date()}: the LIVE engine's config "
                                f"(live_mode.live_rebalance_config / live_postopen_config), DEV",
                         live_config={"cash_buffer": rc.cash_buffer, "target_cash_buffer": rc.target_cash_buffer,
                                      "min_notional": rc.min_notional, "band": rc.band, "order_style": rc.order_style,
                                      "policy": [pol.mode, pol.collar_pct, pol.max_retries]})
                rows.append(r)
                print(f"{name} {v} ${cap:,.0f}: drag {r['drag_vs_research_bps']:+.1f} bps/yr, TE "
                      f"{r['te_vs_research_bps']:.1f} bps, idle cash {r['avg_idle_cash']:.2%}", flush=True)
    doc = json.loads(results.read_text())
    new = {(r["strategy"], r["variant"], float(r["capital"])) for r in rows}
    doc["small_account"] = [r for r in doc.get("small_account") or []
                            if (r.get("strategy"), r.get("variant"), float(r.get("capital") or 0)) not in new] + rows
    results.write_text(json.dumps(doc, indent=1, default=str))
    return rows


def _cagr(eq: pd.Series) -> float:
    y = (len(eq) - 1) / TRADING_DAYS
    return float((eq.iloc[-1] / eq.iloc[0]) ** (1 / y) - 1)


def _sharpe(eq: pd.Series) -> float:
    r = eq.pct_change().dropna()
    return float(r.mean() / r.std() * math.sqrt(TRADING_DAYS))


def run_row(name, variant, cap, w, data, reb, cfg, ref) -> dict:
    r = simulate_small_account(w, data, capital=cap, rebalance=reb, start=reb[0], end=DEV[1], cfg=cfg)
    years = (len(r.equity) - 1) / TRADING_DAYS
    avg = float(r.equity.mean())
    ts = tracking_stats(r.equity, ref)
    o = r.orders
    filled = o[o["filled"] > 0] if len(o) else o
    notional = (filled["filled"] * filled["price"].astype(float)) if len(filled) else pd.Series(dtype=float)
    cost_bps = ((filled["price"].astype(float) - filled["open"]).abs() / filled["open"] * 1e4) if len(filled) else 0
    w_cost = float((cost_bps * notional).sum() / notional.sum()) if len(filled) else float("nan")
    return {"strategy": name, "variant": variant, "capital": cap, "cagr": _cagr(r.equity), "sharpe": _sharpe(r.equity),
            "drag_vs_research_bps": ts["drag_bps_yr"], "te_vs_research_bps": ts["te_bps"],
            "fee_bps_yr": r.fees / avg / years * 1e4, "fees_usd": r.fees,
            "cost_bps_yr": r.slippage / avg / years * 1e4, "fill_cost_bps_wavg": w_cost,
            "avg_idle_cash": float((r.cash / r.equity).mean()), "orders": r.events["orders"],
            "skipped_min": r.events["skipped_min_notional"], "unfilled": r.events["unfilled"],
            "bp_rejected": r.events["bp_rejected"], "bp_clipped": r.events["bp_clipped"],
            "postopen_passes": r.events.get("postopen_passes", 0),
            "postopen_clipped": r.events.get("postopen_clipped", 0),
            "cash_short": r.events["cash_short"],
            "max_order_usd": float(notional.max()) if len(notional) else 0.0}


# ------------------------------------------------------------------ capacity
def capacity(name: str, w: pd.DataFrame, data: Panels, reb, liq: dict) -> list[dict]:
    """Per leg, scale-free shares of capital (DEV, research engine at 5 bps), then the capital at which they hit
    1% / 5% of ADV and the median opening-auction print."""
    s0 = reb[0]
    res = run_vector_backtest(w, data.open, data.close.loc[:DEV[1]], start=s0, rebalance=reb, band=0.002,
                              slippage_bps=5.0)
    held = res.weights
    eq = res.equity
    tw = w.reindex(held.index).ffill().fillna(0.0).reindex(columns=held.columns, fill_value=0.0)
    d_reb = held.index[held.index.isin(reb)]
    trade = (tw.loc[d_reb] - held.loc[d_reb]).abs()       # target at close d vs holdings at close d: filled d+1
    rows = []
    for s in held.columns:
        pos = held[s]
        tr = trade[s][trade[s] > 1e-4] if s in trade else pd.Series(dtype=float)
        if pos.max() <= 1e-6:
            continue
        adv = liq["volume"].get(s, {}).get("median_dollar", float("nan"))
        op = liq["open_print"].get(s, {}).get("median_dollar", float("nan"))
        wmax, tmax = float(pos.max()), float(tr.max()) if len(tr) else 0.0
        t95 = float(tr.quantile(0.95)) if len(tr) else 0.0
        rows.append({"strategy": name, "symbol": s, "mean_weight": float(pos.mean()), "max_weight": wmax,
                     "trades_per_yr": len(tr) / ((len(eq) - 1) / TRADING_DAYS), "p95_trade": t95, "max_trade": tmax,
                     "adv_usd": adv, "open_print_usd": op,
                     "cap_pos_1pct_adv": 0.01 * adv / wmax, "cap_pos_5pct_adv": 0.05 * adv / wmax,
                     "cap_trade_1pct_adv": 0.01 * adv / t95 if t95 else float("inf"),
                     "cap_trade_5pct_adv": 0.05 * adv / t95 if t95 else float("inf"),
                     "cap_trade_eq_open_print": op / t95 if t95 else float("inf")})
    return rows


# ------------------------------------------------------------------ report
def usd(x: float) -> str:
    if not math.isfinite(x):
        return "∞"
    return f"${x / 1e9:,.1f}B" if x >= 1e9 else f"${x / 1e6:,.1f}M" if x >= 1e6 else f"${x / 1e3:,.0f}k" \
        if x >= 1e3 else f"${x:,.0f}"


def render(sa: pd.DataFrame, cap: pd.DataFrame, liq: dict, refs: dict) -> str:
    L = ["# Real-money scaling playbook: simulation and capacity", "",
         "Generated by `scripts/scaling_playbook.py` (DEV 2016-01-04 → 2022-12-30; holdout never loaded; not a "
         "trial). Liquidity inputs: `reports/live_readiness/liquidity_probe.json` (Alpaca SIP, sessions to "
         f"{liq['end']}; volume and quotes only). Cost model per order: max(5 bps, ½ p90 quoted spread) + "
         "σ_daily·√(order $ / ADV $); fees: SEC $20.60/$1M + FINRA TAF at the 2027 rate ($0.000232/sh, cap "
         "$11.61), rounded up per order. *Research* = vector engine at 5 bps flat, the numbers each strategy was "
         "selected on. Drag > 0 = the real account does worse. *Liquidity cost* = drag minus the same run at "
         "5 bps flat (spreads + impact only). Buy budget: the live engine's never-borrow clip (buys reserved at "
         "their limit within 99.5% of pre-auction cash, `engine_budget`, the default since 2026-11-01) plus the "
         "**post-open buy leg** (execution/postopen.py: the clipped buys are re-planned after the auction from the "
         "filled sells' cash as collared `day` limits, the same morning); `next_day_lag` = the same engine without "
         "that pass (clipped buys wait a session); `margin_legacy` = the earlier model where same-auction sells "
         "funded buys. "
         "Collared runs carry gap-day noise of ±20–60 bps/yr vs market orders "
         "(a handful of gap days; read its sign as noise, see small_account_and_order_policy.md).", "",
         "Research CAGR (DEV, 5 bps): " + "; ".join(f"`{k}` {v:+.2%}" for k, v in refs.items()), "",
         "## 1. Fractional vs whole shares, every size (collared orders, liquidity-aware costs)", "",
         "| Strategy | Capital | CAGR | Sharpe | Drag frac (bps/yr) | TE frac (bps) | Drag whole | TE whole | "
         "Idle cash frac / whole | Skipped < $25 (frac) | Fees (bps/yr) | Exec cost (bps/yr) | Fill cost (bps, $-wtd) "
         "| Liquidity cost (bps/yr) | Largest order |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    f = sa[sa.variant == "fractional"].set_index(["strategy", "capital"])
    wh = sa[sa.variant == "whole"].set_index(["strategy", "capital"])
    fl = sa[sa.variant == "flat_5bps"].set_index(["strategy", "capital"])
    for (s, c), r in f.iterrows():
        q = wh.loc[(s, c)]
        lc = r.drag_vs_research_bps - fl.loc[(s, c)].drag_vs_research_bps
        L.append(f"| {s} | {usd(c)} | {r.cagr:+.2%} | {r.sharpe:.2f} | {r.drag_vs_research_bps:+.1f} | "
                 f"{r.te_vs_research_bps:.0f} | {q.drag_vs_research_bps:+.1f} | {q.te_vs_research_bps:.0f} | "
                 f"{r.avg_idle_cash:.2%} / {q.avg_idle_cash:.2%} | {r.skipped_min} | {r.fee_bps_yr:.2f} | "
                 f"{r.cost_bps_yr:.1f} | {r.fill_cost_bps_wavg:.1f} | {lc:+.1f} | {usd(r.max_order_usd)} |")
    L += ["", "## 2. Variants at $10k, $100k and $1M (fractional unless named)", "",
          "| Strategy | Capital | Variant | CAGR | Drag vs research (bps/yr) | TE (bps) | Idle cash | Unfilled legs | "
          "Buys rejected (no buying power) | Clipped runs / post-open passes | Fill cost (bps) |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, r in sa[sa.capital.isin(VARIANT_CAPITALS)].iterrows():
        if r.variant == "whole":
            continue
        L.append(f"| {r.strategy} | {usd(r.capital)} | {r.variant} | {r.cagr:+.2%} | {r.drag_vs_research_bps:+.1f} | "
                 f"{r.te_vs_research_bps:.0f} | {r.avg_idle_cash:.2%} | {r.unfilled} | {r.bp_rejected} | "
                 f"{r.bp_clipped} / {r.postopen_passes} | {r.fill_cost_bps_wavg:.1f} |")
    L += ["", "## 3. Capacity per leg", "",
          "Shares of capital from the research run (DEV); trades = |target − drifted holding| on fill days. "
          "Capital columns = the account size at which the leg reaches that share of its median daily dollar "
          "volume (Aug–Oct 2026): *position* = the largest position held; *trade* = the p95 single trade. "
          "*Open print* = account size at which a p95 trade equals the median opening-auction print "
          "(an OPG order that large would be most of the auction).", "",
          "| Strategy | Leg | Mean wt | Max wt | Trades/yr | p95 trade | ADV | Open print | Position 1% ADV | "
          "Position 5% ADV | Trade 1% ADV | Trade 5% ADV | Trade = open print |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, r in cap.iterrows():
        L.append(f"| {r.strategy} | {r.symbol} | {r.mean_weight:.1%} | {r.max_weight:.1%} | {r.trades_per_yr:.1f} | "
                 f"{r.p95_trade:.1%} | {usd(r.adv_usd)} | {usd(r.open_print_usd)} | {usd(r.cap_pos_1pct_adv)} | "
                 f"{usd(r.cap_pos_5pct_adv)} | {usd(r.cap_trade_1pct_adv)} | {usd(r.cap_trade_5pct_adv)} | "
                 f"{usd(r.cap_trade_eq_open_print)} |")
    L += ["", "Liquidity snapshot (probe):", "", "| Symbol | Fractionable | Median $ volume | p10 $ volume | "
          "Quoted spread median / p90 (bps) | Median opening print |", "|---|---|---|---|---|---|"]
    for s, a in liq["assets"].items():
        v, sp, o = liq["volume"].get(s, {}), liq["spread"].get(s, {}), liq["open_print"].get(s, {})
        L.append(f"| {s} | {a['fractionable']} | {usd(v.get('median_dollar', float('nan')))} | "
                 f"{usd(v.get('p10_dollar', float('nan')))} | {sp.get('median_bps', float('nan')):.1f} / "
                 f"{sp.get('p90_bps', float('nan')):.1f} | {usd(o.get('median_dollar', float('nan')))} |")
    return "\n".join(L) + "\n"


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--liquidity", type=Path, default=Path("reports/live_readiness/liquidity_probe.json"))
    ap.add_argument("--out", type=Path, default=Path("reports/live_readiness"))
    ap.add_argument("--strategies", default="spy_voltarget,core_portfolio,core_growth")
    ap.add_argument("--g5-live", action="store_true",
                    help="only re-run GO_LIVE G5 at $500/$750/$1,000 with the live engine's config (--strategies) and "
                         "replace those rows of <out>/scaling_results.json")
    ap.add_argument("--repo", type=Path, default=Path("."), help="where config/paper_slots.yml is (--g5-live)")
    a = ap.parse_args(argv)
    liq = json.loads(a.liquidity.read_text())
    if a.g5_live:
        g5_live(a.strategies.split(","), liq, a.out / "scaling_results.json", repo=a.repo)
        return
    data = build_data()
    slip, imp = liquidity_inputs(liq, data)
    rows, caps, refs = [], [], {}
    for name in a.strategies.split(","):
        w, reb = candidate_weights(name, data)
        ref = references(w, data, reb, start=reb[0], end=DEV[1])["research"]
        refs[name] = _cagr(ref)
        cf = configs(name, slip, imp)
        for cap in CAPITALS:
            for v in ("fractional", "whole", "flat_5bps"):
                rows.append(run_row(name, v, cap, w, data, reb, cf[v], ref))
        for cap in VARIANT_CAPITALS:
            for v in ("next_day_lag", "market", "no_buffer", "margin_legacy", "cash_account", "cash_account_clip"):
                rows.append(run_row(name, v, cap, w, data, reb, cf[v], ref))
        caps += capacity(name, w, data, reb, liq)
        print(name, "done", flush=True)
    sa, cap = pd.DataFrame(rows), pd.DataFrame(caps)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "scaling_playbook.md").write_text(render(sa, cap, liq, refs))
    (a.out / "scaling_results.json").write_text(json.dumps(
        {"research_cagr": refs, "small_account": sa.replace({np.inf: None}).to_dict("records"),
         "capacity": cap.replace({np.inf: None}).to_dict("records"),
         "cost_inputs": {"slippage_bps": slip, "impact": {k: list(v) for k, v in imp.items()}}}, indent=1, default=str))
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 30)
    print(sa.round(4).to_string())
    print(cap.round(4).to_string())


if __name__ == "__main__":
    main()
