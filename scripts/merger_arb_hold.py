"""X-MA-H: cash merger arbitrage held to close (research/prereg/merger_arb_hold.md).

  PYTHONPATH=src .venv/bin/python scripts/merger_arb_hold.py data
  PYTHONPATH=src .venv/bin/python scripts/merger_arb_hold.py run [--log] [--out results.json]

`data` reads each target's 8-K filings (SEC submissions JSON, cached, ≤ 5 req/s) and writes the break dates to
`~/alpha-bot/data/cache/explore/merger/breaks.pkl`; it computes no returns. `run --log` runs the 10
pre-registered rows once and logs them (kind exploration / stress). Uses X-MA's cached deal list and panels
(`scripts/explore_cef_merger_macro.py merger_inputs`). DEV only; never touches 2023+.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import explore_cef_merger_macro as XMA  # noqa: E402 - X-MA's frozen data loaders (same deal panels)

from alpha_bot.backtest import research as R  # noqa: E402
from alpha_bot.backtest import validation as V  # noqa: E402
from alpha_bot.backtest.costs import range_cost_bps  # noqa: E402
from alpha_bot.backtest.delisting import DEFAULT_HAIRCUT, EDGAR_HAIRCUTS, classify_delistings, edgar_end_reason  # noqa: E402
from alpha_bot.backtest.vector import Panels, benchmark_equity  # noqa: E402
from alpha_bot.data import merger_breaks as MB  # noqa: E402
from alpha_bot.reports.metrics import compute_metrics  # noqa: E402
from alpha_bot.strategies import merger_hold as MH  # noqa: E402

PREREG = "merger_arb_hold"
MERGER = XMA.EXPLORE / "merger"
BREAKS = MERGER / "breaks.pkl"
DEALS = MERGER / "deals.pkl"
GRID = [("base", {}), ("prem15", {"premium": 0.015}), ("prem25", {"premium": 0.025}), ("cap1125", {"cap": 0.1125}),
        ("cap1875", {"cap": 0.1875}), ("h90", {"horizon_days": 90}), ("h150", {"horizon_days": 150})]


def data_stage() -> None:
    deals = pd.read_pickle(DEALS)
    errs: list[str] = []
    br = MB.deal_breaks(deals, lambda c, a, b: MB.load_filings(c, a, b, log=errs.append))
    br.to_pickle(BREAKS)
    print(f"deals {len(br)}; item-1.02 break filings {int(br.notna().sum())}; page errors {len(errs)}")


def delist_haircuts(panels: Panels, raw: pd.DataFrame, deals: pd.DataFrame) -> tuple[dict, pd.DataFrame]:
    """`delisting.classify_delistings` with the EDGAR end reason, per deal instrument (haircut for an end
    that is not a cash-out). Columns are renamed `<bar symbol>~<last bar>` so the EDGAR lookup and the
    ticker rules see the real symbol (two deals on one bar segment share the same bars: classified once)."""
    ren = {d["instrument"]: f"{d['bar_symbol']}~{pd.Timestamp(d['seg_end']):%Y%m%d}" for _, d in deals.iterrows()}
    first = {}
    for inst, key in ren.items():
        first.setdefault(key, inst)
    cols = list(first.values())
    sub = {inst: ren[inst] for inst in cols}
    p = Panels(**{f: getattr(panels, f)[cols].rename(columns=sub) for f in ("open", "high", "low", "close", "volume")})
    info = classify_delistings(p, raw[cols].rename(columns=sub), end_reason=edgar_end_reason)
    info["haircut"] = [(float(EDGAR_HAIRCUTS.get(e, DEFAULT_HAIRCUT)) if isinstance(e, str) else DEFAULT_HAIRCUT)
                       if r else 0.0 for e, r in zip(info["end_reason"], info["reason"], strict=True)]
    hc = info["haircut"].to_dict()
    per_inst = info.reindex([ren[i] for i in ren]).set_axis(list(ren))
    per_inst = per_inst[per_inst["reason"].notna()]
    return {inst: float(hc.get(key, 0.0)) for inst, key in ren.items()}, per_inst


def build_inputs() -> tuple[MH.HoldInputs, MH.HoldInputs, Panels, pd.DataFrame, pd.DataFrame, str]:
    """(inputs with BIL as the remainder, the same with SPY, clipped panels, deals, delisting table, notes)."""
    panels, f, deals = XMA.merger_inputs()
    data, notes = R._total_return_benchmark(panels, "")
    data, f = R.clip_to_dev(data, f)
    br = pd.read_pickle(BREAKS)
    deals = deals.assign(break_date=deals["instrument"].map(br))
    cols = list(deals["instrument"])
    hc, info = delist_haircuts(data, f["raw_close"], deals)
    cost = range_cost_bps(data.high[cols], data.low[cols], data.close[cols], k=0.10, floor_bps=10.0, window=21)
    inp = MH.HoldInputs(index=data.index, open=data.open[cols], close=data.close[cols], raw_close=f["raw_close"][cols],
                        deal_price=f["deal_price"][cols], announce_day=f["announce_day"][cols], tbill=f["tbill"],
                        remainder_open=data.open["BIL"], remainder_close=data.close["BIL"], deals=deals,
                        cost_bps=cost, delist_haircut=hc)
    spy = replace(inp, remainder_open=data.benchmark["open"], remainder_close=data.benchmark["close"])
    return inp, spy, data, deals, info, notes


def avg_cost_bps(res) -> float:
    tr = float(res.traded.sum())
    return float(res.costs.sum() / tr * 1e4) if tr > 0 else 0.0


def deal_pnl(events: pd.DataFrame) -> pd.DataFrame:
    e = events[events["event"] == "entry"].set_index("instrument")[["date", "value"]]
    x = events[events["event"] == "exit"].set_index("instrument")[["date", "value", "how"]]
    j = e.join(x, lsuffix="_in", rsuffix="_out", how="left")
    j["ret"] = j["value_out"] / j["value_in"] - 1
    j["days"] = (j["date_out"] - j["date_in"]).dt.days
    return j


def run(log: bool, out_path: str | None) -> dict:
    if log:
        R.use_prereg(PREREG)
    inp_b, inp_s, data, deals, info, bnotes = build_inputs()
    start = data.index[data.index >= R.DEV[0]][0]
    beq = benchmark_equity(data, start=start, slippage_bps=5.0)
    bil = data.close["BIL"].loc[start:]
    bil_ret = bil.pct_change()
    sha = hashlib.sha256(Path(DEALS).read_bytes()).hexdigest()[:16]
    uni = f"xma_deals_n{len(deals)}_{sha}+{{rem}}"
    note = f"exploration X-MA-H hold-to-close (research/prereg/{PREREG}.md) {bnotes}".strip()
    rows = [(k, p, "exploration", inp_b, "BIL") for k, p in GRID]
    rows.append(("spy_remainder", {"remainder": "SPY"}, "exploration", inp_s, "SPY"))
    rows += [(f"base@x{m:g}", {"cost_mult": m}, "stress", inp_b, "BIL") for m in (2.0, 4.0)]
    res, series = {}, {}
    for key, p, kind, inp, rem in rows:
        h = MH.simulate(inp, p, start=start)
        eq = h.equity
        rfs = R.resolve_rf("auto", data, eq.index)
        m, bm = compute_metrics(eq, beq, rf=rfs), compute_metrics(beq, rf=rfs)
        cbps = avg_cost_bps(h.result)
        row = R._metrics_row(MH.NAME, h.params, kind, eq, beq, m, bm, h.result, round(cbps, 3),
                             uni.format(rem=rem), note + ("; cost stress" if kind == "stress" else ""))
        rets = pd.DataFrame({"ret": eq.pct_change(), "bench": beq.pct_change()}).dropna()
        if log:
            R.log_trial(row, returns=rets)
        if kind == "exploration":
            series[f"hold:{key}"] = rets
        w = h.result.weights.drop(columns=[rem])
        b_eq = bil.reindex(eq.index) / bil.reindex(eq.index).iloc[0]
        gate_bps = max(10.0, cbps)
        sl_bil = V.speed_limit_from_returns(eq.pct_change(), h.result.annual_turnover, cost_bps=gate_bps,
                                            slippage_bps_in_returns=cbps, bench=bil_ret, basis="excess")
        sl_spy = V.speed_limit_from_returns(eq.pct_change(), h.result.annual_turnover, cost_bps=gate_bps,
                                            slippage_bps_in_returns=cbps, bench=beq.pct_change(), basis="excess")
        pnl = deal_pnl(h.events)
        res[key] = {**XMA.summary(eq, beq), "sharpe_tbill": m.sharpe_excess, "turnover": h.result.annual_turnover,
                    "avg_cost_bps": cbps, "psr_vs_bil": XMA.excess_psr(eq.pct_change(), bil_ret),
                    "psr_vs_spy": XMA.excess_psr(eq.pct_change(), beq.pct_change()),
                    "excess_cagr_vs_bil": (1 + XMA.summary(eq)["cagr"]) / (1 + XMA.summary(b_eq)["cagr"]) - 1,
                    "beta_spy": m.beta, "avg_deal_weight": float(w.sum(axis=1).mean()),
                    "avg_deals_held": float((w > 0).sum(axis=1).mean()),
                    "speed_limit_vs_bil": {"pass": sl_bil.passes, "cost_sr": sl_bil.cost_sharpe, "limit": sl_bil.limit,
                                           "pre_cost_sr": sl_bil.pre_cost_sharpe, "gate_bps": gate_bps},
                    "speed_limit_vs_spy": {"pass": sl_spy.passes, "cost_sr": sl_spy.cost_sharpe, "limit": sl_spy.limit,
                                           "pre_cost_sr": sl_spy.pre_cost_sharpe},
                    "crash": {c: {"strategy": XMA.window_return(eq, a, z), "bil": XMA.window_return(b_eq, a, z),
                                  "spy": XMA.window_return(beq, a, z)} for c, (a, z) in XMA.CRASHES.items()},
                    "per_year": XMA.per_year(eq, b_eq), "per_year_spy": XMA.per_year(eq, beq),
                    "entries": int((h.events["event"] == "entry").sum()),
                    "exits": h.events[h.events["event"] == "exit"]["how"].value_counts().to_dict(),
                    "deal_ret": {"median": float(pnl["ret"].median()), "mean": float(pnl["ret"].mean()),
                                 "min": float(pnl["ret"].min()), "max": float(pnl["ret"].max()),
                                 "median_days": float(pnl["days"].median())},
                    "worst5": pnl.sort_values("ret").head(5)[["ret", "how", "days"]].round(4).reset_index()
                    .astype(str).to_dict("records"),
                    "best5": pnl.sort_values("ret").tail(5)[["ret", "how", "days"]].round(4).reset_index()
                    .astype(str).to_dict("records")}
        print(key, {k: res[key][k] for k in ("cagr", "max_dd", "psr_vs_bil", "turnover", "entries")})
    # SPA vs SPY over the whole merger-arb family: X-MA's 5-bps exploration rows + this prereg's 8
    xma = V.registry_returns(strategies=["merger_arb_cash"], kinds=("exploration",), slippage_bps=5.0)
    fam = {**{f"xma:{k}": v for k, v in xma.items()}, **series}
    spa = V.spa_test(V.excess_matrix(fam, "excess"), n_boot=2000, seed=0)
    spa_h = V.spa_test(V.excess_matrix(series, "excess"), n_boot=2000, seed=0)
    out = {"runs": res, "BIL": XMA.summary(bil / bil.iloc[0]), "SPY": XMA.summary(beq),
           "spa_family": {"n": len(fam), "p_spa_c": spa.p_spa_consistent, "p_rc": spa.p_rc, "best": spa.best,
                          "table": spa.table.round(4).to_dict()},
           "spa_hold_only": {"n": len(series), "p_spa_c": spa_h.p_spa_consistent},
           "deals": {"n": len(deals), "sha256_16": sha, "breaks_flagged": int(deals["break_date"].notna().sum()),
                     "delist_classes": info["reason"].replace("", "acquisition").value_counts().to_dict()}}
    b = res["base"]
    neigh = [res[k] for k, _ in GRID[1:]]
    a_bars = {"psr_base": b["psr_vs_bil"] >= 0.80, "plateau": all(x["psr_vs_bil"] >= 0.70 for x in neigh),
              "speed_limit": bool(b["speed_limit_vs_bil"]["pass"]), "max_dd": b["max_dd"] >= -0.10,
              "crashes": all(v["strategy"] >= -0.05 for v in b["crash"].values()),
              "stress_x2_beats_bil": res["base@x2"]["excess_cagr_vs_bil"] > 0}
    g = res["spy_remainder"]
    b_bars = {"spa_family": spa.p_spa_consistent <= 0.10, "cagr_gt_spy": g["cagr"] > out["SPY"]["cagr"],
              "dd_no_deeper": g["max_dd"] >= out["SPY"]["max_dd"],
              "speed_limit_vs_spy": bool(g["speed_limit_vs_spy"]["pass"])}
    out["verdict_A"] = {"bars": a_bars, "pass": all(a_bars.values())}
    out["verdict_B"] = {"bars": b_bars, "pass": all(b_bars.values())}
    print(json.dumps({"A": out["verdict_A"], "B": out["verdict_B"], "spa": out["spa_family"]["p_spa_c"]}, default=str))
    if out_path:
        Path(out_path).write_text(json.dumps(out, indent=1, default=lambda v: float(v) if isinstance(v, np.floating)
                                             else str(v)))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["data", "run"])
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.stage == "data":
        return data_stage()
    run(a.log, a.out)


if __name__ == "__main__":
    main()
