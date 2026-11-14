"""NS3-SHOCK-FREEZE post-run analysis, exactly as pre-registered in research/prereg/ns3-shock-freeze.md §7.

    HOME=<the run's sandbox HOME> PYTHONPATH=src python research/prereg/ns3_shock_freeze_analysis.py \
        --store ~/alpha-bot/data/cache/research_returns --store <sandbox HOME>/alpha-bot/data/cache/research_returns

1. Family SPA bar: Hansen SPA_c vs SPY (vol_matched_rf; raw excess reported) over every registry row of the
   spy_vol_timing strategies on 1993-01-29 -> 2015-12-31 at 10 bps with a saved series (one per returns_hash).
   Stores are only read. A member trial row whose series is in no store makes the bar fail closed.
2. Crash episodes (B1, both freeze trials, the market) on the two gate windows, `backtest.stress.window_stats`.
3. Per-event attribution of freeze minus B1 around every shock date.
Writes research/results/ns3-shock-freeze_analysis.{md,json}. Logs nothing to the registry. Never touches 2023+.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
WINDOW = ("1993-01-29", "2015-12-31")
DEEP = ("1927-01-31", "1992-12-31")
FAMILY = ("spy_voltarget", "spy_trend_vol", "spy_vixtarget", "spy_crash_only", "spy_carver",
          "spy_voltarget_shockfreeze")
THRESHOLDS = {"freeze_3": -0.03, "freeze_2p5": -0.025}
EPISODES = {
    "DEEPHIST": [("1929-32 crash", "1929-09-03", "1932-06-01"), ("1937-38", "1937-03-06", "1938-03-31"),
                 ("1940-05 France", "1940-05-09", "1940-06-10"), ("1946", "1946-05-29", "1946-10-09"),
                 ("1962 flash", "1962-03-15", "1962-06-26"), ("1969-70", "1969-11-28", "1970-05-26"),
                 ("1973-74", "1973-01-11", "1974-10-03"), ("1987-10 crash", "1987-08-25", "1987-12-04"),
                 ("1989-10 mini-crash", "1989-10-09", "1989-10-31")],
    "PRE_DEV": [("1997-10 Asia", "1997-10-07", "1997-10-28"), ("1998 LTCM", "1998-07-17", "1998-10-08"),
                ("2000-02 dot-com", "2000-03-24", "2002-10-09"), ("2008 GFC", "2007-10-09", "2009-03-09"),
                ("2010 flash crash", "2010-04-23", "2010-07-02"), ("2011-08 debt ceiling", "2011-07-07", "2011-10-03"),
                ("2015-08 China", "2015-08-10", "2015-09-29")],
}


def family_spa(stores: list[Path], n_boot: int = 2000) -> dict:
    from alpha_bot.backtest import research as R
    from alpha_bot.backtest.validation import excess_matrix, spa_test

    t = pd.read_csv(ROOT / "research" / "trials.csv")
    cash_ok = t["params"].astype(str).str.contains('"cash_symbol": "(?:CASH|BIL)"', regex=True)
    sel = t[t["strategy"].isin(FAMILY) & cash_ok
            & (pd.to_numeric(t["slippage_bps"], errors="coerce") == 10.0)
            & (t["period_start"].astype(str) == WINDOW[0]) & (t["period_end"].astype(str) == WINDOW[1])]
    no_hash = sel[sel["returns_hash"].isna()]
    sel = sel[sel["returns_hash"].notna()].drop_duplicates("returns_hash", keep="last")
    series, missing = {}, []
    for _, r in sel.iterrows():
        h = str(r["returns_hash"])
        f = next((s / f"{h}.parquet" for s in stores if (s / f"{h}.parquet").is_file()), None)
        if f is None:
            missing.append({"strategy": r["strategy"], "kind": r["kind"], "returns_hash": h})
            continue
        series[f"{r['strategy']}|{r['kind']}|{h[:8]}"] = pd.read_parquet(f)
    lost = [m for m in missing if m["kind"] not in R.NOT_TRIALS]
    out = {"members": sorted(series), "missing": missing,
           "rows_without_hash": no_hash[["strategy", "kind", "timestamp"]].astype(str).to_dict("records")}
    s_raw = spa_test(excess_matrix(series, "excess"), n_boot=n_boot, seed=0)
    s_vm = spa_test(excess_matrix(series, "vol_matched_rf", rf="auto"), n_boot=n_boot, seed=0, mode="vol_matched_rf")
    out.update({"p_excess": s_raw.p_spa_consistent, "p_vol_matched_rf": s_vm.p_spa_consistent, "best_vm": s_vm.best,
                "n_obs": s_vm.n_obs, "block_length": s_vm.block_length,
                "table_vm": s_vm.table.round(4).reset_index().astype(str).to_dict("records")})
    out["bar_ok"] = bool(not lost and math.isfinite(s_vm.p_spa_consistent) and s_vm.p_spa_consistent <= 0.10)
    out["fail_closed"] = bool(lost)
    return out


def curves() -> dict[str, dict]:
    """Daily equity of B1, both freeze trials and the market on both gate windows (same calls as the runner)."""
    from alpha_bot.backtest.stress import run_strategy
    from alpha_bot.data import deephist as dh
    from alpha_bot.data.longhist import long_panels
    from alpha_bot.research.runner import evaluate_window
    from alpha_bot.strategies.library import SpyVolTarget
    from alpha_bot.strategies.rq_ns3_shock_freeze import SpyVolTargetShockFreeze

    base = {"sigma_target": 0.16, "vol_window": 20, "band": 0.1, "cash_symbol": "CASH"}
    strats = {"b1": lambda: SpyVolTarget(**base)}
    for k, th in THRESHOLDS.items():
        strats[k] = (lambda th=th: SpyVolTargetShockFreeze(**base, shock_threshold=th, freeze_sessions=5))
    out: dict[str, dict] = {"PRE_DEV": {}, "DEEPHIST": {}}
    data = long_panels(["SPY", "CASH"], end=WINDOW[1], extend=True)
    data.meta = {**data.meta, "calendar": data.index}
    for k, mk in strats.items():
        s = mk()
        _, res, beq = evaluate_window(s, data, pd.Timestamp(WINDOW[0]), pd.Timestamp(WINDOW[1]), 10.0)
        out["PRE_DEV"][k] = {"eq": res.equity, "turnover": res.annual_turnover,
                             "shocks": getattr(s, "shock_dates", None)}
        out["PRE_DEV"]["market"] = {"eq": beq}
    d = dh.load_deep_history(DEEP[1])
    panels = dh.equity_panels(d["daily_equity"], d["cash_daily"], start=f"{int(DEEP[0][:4]) - 10}-01-01", end=DEEP[1])
    for k, mk in strats.items():
        s = mk()
        res = run_strategy(s, panels, slippage_bps=10.0)
        out["DEEPHIST"][k] = {"eq": res.equity, "turnover": res.annual_turnover,
                              "shocks": getattr(s, "shock_dates", None)}
    out["DEEPHIST"]["market"] = {"eq": panels.close["SPY"]}
    return out


def episodes(cv: dict) -> list[dict]:
    from alpha_bot.backtest.stress import window_stats

    rows = []
    for win, eps in EPISODES.items():
        for name, a, b in eps:
            for k, c in cv[win].items():
                eq = c["eq"].dropna()
                if eq.empty or pd.Timestamp(a) < eq.index[0]:
                    continue
                st = window_stats(eq, a, b)
                rows.append({"window": win, "episode": name, "curve": k, "return": st["return"], "max_dd": st["max_dd"],
                             "sessions_to_recover": st["sessions_to_recover"]})
    return rows


def attribution(cv: dict) -> dict:
    out = {}
    for win, (a, b) in (("PRE_DEV", WINDOW), ("DEEPHIST", DEEP)):
        rb = cv[win]["b1"]["eq"].pct_change().loc[a:b]
        for k in THRESHOLDS:
            rf = cv[win][k]["eq"].pct_change().loc[a:b]
            lr = (np.log1p(rf) - np.log1p(rb)).fillna(0.0)
            idx = lr.index
            ev = []
            for s in cv[win][k]["shocks"]:
                if s < pd.Timestamp(a) or s > pd.Timestamp(b) or s not in idx:
                    continue
                i = idx.get_loc(s)
                ev.append({"date": str(s.date()), "d5": float(lr.iloc[i + 1:i + 6].sum()),
                           "d25": float(lr.iloc[i + 1:i + 26].sum()),
                           "bound": bool(abs(lr.iloc[i + 1:i + 6]).sum() > 0)})
            total = float(lr.sum())
            top = sorted(ev, key=lambda e: -abs(e["d25"]))[:3]
            out[f"{win}/{k}"] = {"n_shocks": len(ev), "n_bound": sum(e["bound"] for e in ev), "total_log_diff": total,
                                 "sum_d5": float(sum(e["d5"] for e in ev)), "top3_d25": top,
                                 "top3_share": float(sum(e["d25"] for e in top) / total) if total else float("nan"),
                                 "events": ev}
    return out


def render(spa: dict, eps: list[dict], att: dict) -> str:
    L = ["# NS3-SHOCK-FREEZE: pre-registered post-run analysis", "",
         "Computed by `research/prereg/ns3_shock_freeze_analysis.py` (prereg `ns3-shock-freeze.md` §7). "
         "Nothing logged.",
         "", "## Family SPA bar (spy_vol_timing, 1993-01-29 → 2015-12-31 @10 bps)", "",
         f"- Members ({len(spa['members'])}): " + ", ".join(f"`{m}`" for m in spa["members"]),
         f"- Hansen SPA_c, vol_matched_rf: **p = {spa['p_vol_matched_rf']:.3f}** (bar ≤ 0.10: "
         f"{'PASS' if spa['bar_ok'] else 'FAIL'}); best `{spa['best_vm']}`; {spa['n_obs']} days, block "
         f"{spa['block_length']:.1f}", f"- Raw excess SPA_c (report): p = {spa['p_excess']:.3f}",
         f"- Member rows with no saved series anywhere: {spa['missing'] or 'none'}; rows logged before the return "
         f"store (no hash, identical specs to members): {len(spa['rows_without_hash'])}", "",
         "## Crash episodes (return / max DD / sessions trough → prior peak)", "",
         "| Window | Episode | B1 | Freeze −3% | Freeze −2.5% | Market |", "|---|---|---|---|---|---|"]
    df = pd.DataFrame(eps)

    def cell(g, k):
        r = g[g["curve"] == k]
        if r.empty:
            return "–"
        r = r.iloc[0]
        rec = "n/r" if not np.isfinite(r["sessions_to_recover"]) else f"{r['sessions_to_recover']:.0f}"
        return f"{r['return']:+.1%} / {r['max_dd']:.1%} / {rec}"
    for (win, ep), g in df.groupby(["window", "episode"], sort=False):
        L.append(f"| {win} | {ep} | {cell(g, 'b1')} | {cell(g, 'freeze_3')} | {cell(g, 'freeze_2p5')} | "
                 f"{cell(g, 'market')} |")
    L += ["", "## Per-event attribution (freeze minus B1, log return)", "",
          "| Window / trial | Shocks | Return differs in frozen sessions | Total diff | Sum over frozen 5 sessions "
          "| Top-3 events (25-session diff) | Top-3 share |",
          "|---|---|---|---|---|---|---|"]
    for k, a in att.items():
        top = "; ".join(f"{e['date']} {e['d25']:+.2%}" for e in a["top3_d25"])
        L.append(f"| {k} | {a['n_shocks']} | {a['n_bound']} | {a['total_log_diff']:+.2%} | {a['sum_d5']:+.2%} | "
                 f"{top} | {a['top3_share']:.0%} |")
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", action="append", required=True, help="return store dir (read only); repeatable")
    a = ap.parse_args()
    spa = family_spa([Path(s).expanduser() for s in a.store])
    cv = curves()
    eps, att = episodes(cv), attribution(cv)
    check = {f"{w}/{k}": {"turnover": c.get("turnover")} for w in cv for k, c in cv[w].items() if "turnover" in c}
    res = {"spa": spa, "episodes": eps, "attribution": att, "turnover": check}
    out = ROOT / "research" / "results"
    (out / "ns3-shock-freeze_analysis.json").write_text(json.dumps(res, indent=1, default=str) + "\n")
    (out / "ns3-shock-freeze_analysis.md").write_text(render(spa, eps, att))
    print(render(spa, eps, att))


if __name__ == "__main__":
    main()
