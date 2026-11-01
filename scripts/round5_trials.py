"""Run the round-5 pre-registered trial ONCE (research/prereg/round5_broad_trend.md) and log it.

  PYTHONPATH=src .venv/bin/python scripts/round5_trials.py [--log] [--out results.json]

R5-1 `broad_trend_sleeve` (33 ETFs, 9 groups) vs the R3-2 `etf_trend_sleeve`, and the secondary
`b1_broad_blend` vs the R3-2 `b1_trend_blend`, with B1 alongside, on PRE_DEV 2008-01-02 → 2015-12-31
and DEV 2016-01-04 → 2022-12-30 at 5/10/20 bps.

Data: the broad sleeve and its blend use longhist `extend=False` (no proxies; prereg §4); the R3-2
comparators and B1 use their registered longhist `extend=True` panel (SPY/EFA/IEF/TLT/GLD/DBC). Cash =
CASH (DTB3) everywhere. Weights are causal on all history ≤ the window end; evaluation starts at the
window's first session with a forced initial decision (`round3_trials.evaluate`). Everything is
computed first; rows are logged only at the end (`--log`), so a crash never leaves a partial
registry. Re-running with --log adds trials: don't.
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd
from round3_trials import corr, evaluate, summary

from alpha_bot.backtest.periods import PREDEV_KIND
from alpha_bot.backtest.research import DEV, _metrics_row, log_trial, trial_stats
from alpha_bot.backtest.stress import EPISODES as STRESS_EPISODES
from alpha_bot.backtest.validation import (
    excess_matrix,
    spa_test,
    spa_vol_matched,
    speed_limit_from_returns,
    summarize,
)
from alpha_bot.data.longhist import CASH, long_panels
from alpha_bot.strategies.library import SpyVolTarget, month_end_decisions
from alpha_bot.strategies.round3 import TREND_ASSETS, B1TrendBlend, EtfTrendSleeve
from alpha_bot.strategies.round5 import BROAD_ASSETS, TREND_GROUPS, B1BroadBlend, BroadTrendSleeve

UNIVERSE_BROAD = "longhist_yahoo_33etf_noextend+CASH(DTB3)"
UNIVERSE_R32 = "longhist_yahoo_extend+CASH(DTB3)"
WINDOWS = {"predev": (pd.Timestamp("2008-01-01"), pd.Timestamp("2015-12-31")), "dev": (DEV[0], DEV[1])}
COSTS = (5.0, 10.0, 20.0)
CRISES = {"y2008": ("2008-01-01", "2008-12-31"), "y2011": ("2011-01-01", "2011-12-31"),
          "y2015": ("2015-01-01", "2015-12-31"), "q4_2018": ("2018-10-01", "2018-12-31"),
          "y2020": ("2020-01-01", "2020-12-31"), "y2022": ("2022-01-01", "2022-12-31")}
for _e in STRESS_EPISODES:
    if _e.start >= pd.Timestamp("2008-01-01"):
        CRISES[f"ep:{_e.name}"] = (str(_e.start.date()), str(_e.end.date()))


def period_return(eq: pd.Series, a: str, b: str) -> float | None:
    """Return over [a, b] from the close before `a` (or the first close if the curve starts ≤ 7 days after `a`)."""
    a_, b_ = pd.Timestamp(a), pd.Timestamp(b)
    if eq.index[0] > a_ + pd.Timedelta(days=7) or eq.index[-1] < b_ - pd.Timedelta(days=5):
        return None
    before = eq.loc[:a_ - pd.Timedelta(days=1)]
    base = before.iloc[-1] if len(before) else eq.iloc[0]
    return float(eq.loc[:b_].iloc[-1] / base - 1)


def rets(run: dict) -> pd.DataFrame:
    return pd.DataFrame({"ret": run["eq"].pct_change(), "bench": run["beq"].pct_change()}).dropna()


def group_contributions(sleeve: BroadTrendSleeve, data, run: dict) -> pd.DataFrame:
    """Per group, inside the run's window: mean capital weight, share of the base weight that was 'on' at
    decisions, annualized return contribution Σ wᵢ,ₜ₋₁ rᵢ,ₜ (engine end-of-day weights × close-to-close
    returns; costs and open-fill timing sit in the residual row), and Euler variance share
    cov(contribution_g, r_p) / var(r_p)."""
    res, eq = run["res"], run["eq"]
    s0, s1 = eq.index[0], eq.index[-1]
    d = data.clip(end=s1)
    c = sleeve.components(d)
    w = res.weights
    r = d.close.reindex(index=w.index, columns=w.columns).pct_change(fill_method=None).fillna(0.0)
    contrib = (w.shift(1).fillna(0.0) * r).loc[s0:s1].iloc[1:]
    rp = eq.pct_change().loc[contrib.index]
    dec = month_end_decisions(d)
    dec = dec[(dec >= s0) & (dec <= s1)]
    rows = {}
    for g, members in c["groups"].items():
        m = list(members)
        cg = contrib[m].sum(axis=1)
        base_g = c["base"].loc[dec, m].sum(axis=1)
        on_g = (c["base"].loc[dec, m] * c["on"].loc[dec, m].fillna(0)).sum(axis=1)
        rows[g] = {"mean_capital": float(w.loc[s0:s1, m].sum(axis=1).mean()),
                   "on_share": float((on_g / base_g.where(base_g > 0)).mean()),
                   "contrib_ann": float(cg.mean() * 252),
                   "var_share": float(cg.cov(rp) / rp.var())}
    cash_c = contrib[[CASH]].sum(axis=1)
    rows["CASH"] = {"mean_capital": float(w.loc[s0:s1, CASH].mean()), "on_share": np.nan,
                    "contrib_ann": float(cash_c.mean() * 252), "var_share": float(cash_c.cov(rp) / rp.var())}
    out = pd.DataFrame(rows).T
    out.loc["residual (costs, open fills)", "contrib_ann"] = float(rp.mean() * 252 - out["contrib_ann"].sum())
    out.loc["total (sleeve)", "contrib_ann"] = float(rp.mean() * 252)
    out.loc["total (sleeve)", "mean_capital"] = float(out["mean_capital"].iloc[:-2].sum())
    return out


def b1_path_check(a, b, start: str = "2007-01-01") -> dict:
    """B1 weights on the extend=True panel vs the extend=False panel (B1's 0.10 band is path dependent)."""
    wa = SpyVolTarget(cash_symbol=CASH).weights(a.select(["SPY", CASH]))["SPY"].loc[start:]
    wb = SpyVolTarget(cash_symbol=CASH).weights(b.select(["SPY", CASH]))["SPY"].reindex(wa.index)
    diff = (wa - wb).abs()
    return {"max_abs_diff_since": start, "max_abs_diff": float(diff.max()),
            "first_identical_from": str(diff[diff > 1e-12].index.max().date()) if (diff > 1e-12).any() else start}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)

    r32 = long_panels(list(TREND_ASSETS) + [CASH], end=DEV[1], extend=True)
    r32.meta = {**r32.meta, "calendar": r32.index}
    spy = r32.select(["SPY", CASH])
    broad = long_panels(list(BROAD_ASSETS) + [CASH], end=DEV[1], extend=False)
    broad.meta = {**broad.meta, "calendar": broad.index}
    print("broad first bars:", broad.meta["first_bar"])
    print("B1 path check (extend=True vs extend=False SPY panels):", b1_path_check(r32, broad))

    strategies = {"broad": (BroadTrendSleeve(), broad), "broad_blend": (B1BroadBlend(), broad),
                  "r32_sleeve": (EtfTrendSleeve(), r32), "r32_blend": (B1TrendBlend(), r32),
                  "b1": (SpyVolTarget(cash_symbol=CASH), spy)}
    runs: dict[tuple, dict] = {}
    for wname, (s, e) in WINDOWS.items():
        for bps in COSTS:
            for k, (st, d) in strategies.items():
                runs[(k, wname, bps)] = evaluate(st, d, s, e, bps)
                print(f"ran {k} {wname} {bps:.0f}bps", flush=True)

    rows = {f"{k[0]}|{k[1]}|{int(k[2])}": summary(v) for k, v in runs.items()}
    for key, run in runs.items():
        r = rows[f"{key[0]}|{key[1]}|{int(key[2])}"]
        for c, (x, y) in CRISES.items():
            r[f"crisis_{c}"] = period_return(run["eq"], x, y)
            r[f"spy_crisis_{c}"] = period_return(run["beq"], x, y)
    tbl = pd.DataFrame(rows).T
    cols = ["window", "cagr", "sharpe", "vol", "max_dd", "turnover", "cost_sr_10", "precost_sharpe", "spy_sharpe",
            "spy_dd"]
    print(tbl[cols].to_string(float_format=lambda x: f"{x:+.3f}"))
    ccols = [c for c in tbl.columns if c.startswith("crisis_")]
    print("crisis returns (5 bps):")
    print(tbl.loc[[k for k in tbl.index if k.endswith("|5")], ccols].to_string(float_format=lambda x: f"{x:+.3f}"))
    spy_crisis = {c: next((tbl.loc[f"b1|{w}|5", "spy_" + c] for w in WINDOWS
                           if pd.notna(tbl.loc[f"b1|{w}|5", "spy_" + c])), None) for c in ccols}
    print("SPY crisis returns:", json.dumps(spy_crisis, indent=1, default=str))

    cors = {}
    for wname in WINDOWS:
        R = lambda k, w=wname: runs[(k, w, 5.0)]["eq"]   # noqa: E731
        cors[wname] = {"broad_vs_b1": corr(R("broad"), R("b1")), "broad_vs_b1_monthly": corr(R("broad"), R("b1"), True),
                       "broad_vs_spy": corr(R("broad"), runs[("broad", wname, 5.0)]["beq"]),
                       "r32_vs_b1": corr(R("r32_sleeve"), R("b1")),
                       "broad_vs_r32_sleeve": corr(R("broad"), R("r32_sleeve")),
                       "broad_blend_vs_b1": corr(R("broad_blend"), R("b1"))}
    print("correlations:", json.dumps(cors, indent=1))

    T = lambda k, w, b: rows[f"{k}|{w}|{b}"]   # noqa: E731
    v = {}
    for b in (5, 10):
        br, cmp = T("broad", "predev", b), T("r32_sleeve", "predev", b)
        v[f"sharpe_ge_r32+0.05@{b}"] = br["sharpe"] >= cmp["sharpe"] + 0.05
        v[f"dd_within_3pp@{b}"] = br["max_dd"] >= cmp["max_dd"] - 0.03
    v["corr_b1_lt_0.5"] = cors["predev"]["broad_vs_b1"] < 0.5
    b5 = runs[("broad", "predev", 5.0)]
    sl = speed_limit_from_returns(rets(b5)["ret"], b5["res"].annual_turnover, cost_bps=10.0,
                                  slippage_bps_in_returns=5.0, basis="absolute")
    v["speed_limit"] = sl.passes
    v["dev_noninferior"] = T("broad", "dev", 5)["sharpe"] >= T("r32_sleeve", "dev", 5)["sharpe"] - 0.10
    v["PASS"] = all(v.values())
    v2 = {}
    for b in (5, 10):
        bl, cmp = T("broad_blend", "predev", b), T("r32_blend", "predev", b)
        v2[f"blend_sharpe_gt_r32_blend@{b}"] = bl["sharpe"] > cmp["sharpe"]
    v2["blend_dev_noninferior"] = T("broad_blend", "dev", 5)["sharpe"] >= T("r32_blend", "dev", 5)["sharpe"] - 0.10
    v2["PASS"] = all(v2.values())
    print("R5-1 primary verdict:", v, "\nR5-1 speed limit:", sl, "\nR5-1 secondary (blend) verdict:", v2)
    sl_dev = speed_limit_from_returns(rets(runs[("broad", "dev", 5.0)])["ret"],
                                      runs[("broad", "dev", 5.0)]["res"].annual_turnover, cost_bps=10.0,
                                      slippage_bps_in_returns=5.0, basis="absolute")
    print("speed limit on DEV (reported):", sl_dev)

    contrib = {w: group_contributions(strategies["broad"][0], broad, runs[("broad", w, 5.0)]) for w in WINDOWS}
    for w, df in contrib.items():
        print(f"group contributions, broad sleeve, {w}, 5 bps:")
        print(df.to_string(float_format=lambda x: f"{x:+.4f}"))

    spa = {}
    for wname in WINDOWS:
        fam = {k: rets(runs[(k, wname, 5.0)]) for k in strategies}
        spa[f"family_{wname}"] = spa_test(excess_matrix(fam), n_boot=2000)
        spa[f"family_{wname}_volmatched_rf"] = spa_vol_matched(fam, n_boot=2000)   # default: financed at T-bills
        spa[f"family_{wname}_volmatched"] = spa_test(excess_matrix(fam, "vol_matched"), n_boot=2000,
                                                     mode="vol_matched")   # legacy rf = 0 (pre-2026-11 tables)
    for k, s in spa.items():
        print(f"SPA {k}:", s)

    summ = {}
    for key in (("broad", "predev", 5.0), ("broad", "dev", 5.0), ("broad_blend", "predev", 5.0)):
        run = runs[key]
        r = rets(run)
        row = {"strategy": run["strategy"].name, "sharpe": run["m"].sharpe, "n_obs": len(r),
               "kind": PREDEV_KIND if key[1] == "predev" else "dev", "slippage_bps": 5.0}
        s = summarize(row, returns=r["ret"], bench=r["bench"], turnover=run["res"].annual_turnover)
        summ["|".join(map(str, key))] = {k: (x if isinstance(x, int | float | str) else str(x)) for k, x in s.items()}
    print("validation summaries:", json.dumps(summ, indent=1, default=str))

    logged = 0
    if a.log:
        notes = {"broad": "R5-1 trial (prereg round5_broad_trend.md)",
                 "broad_blend": "R5-1 secondary trial: B1 + broad sleeve 70/30 risk (prereg round5_broad_trend.md)",
                 "r32_sleeve": "comparator for R5-1 (R3-2 etf_trend_sleeve re-run, registered spec/data)",
                 "r32_blend": "comparator for R5-1 secondary (R3-2 b1_trend_blend re-run)",
                 "b1": "comparator for R5-1 (B1 re-run, same data/window)"}
        for (k, wname, bps), run in runs.items():
            trial = k in ("broad", "broad_blend")
            kind = ("stress" if bps > 5 else (PREDEV_KIND if wname == "predev" else "dev")) if trial else "rerun"
            st = run["strategy"]
            params = dict(st.params)
            if "groups" in params:
                params["groups"] = {g: list(m) for g, m in params["groups"].items()}
            note = f"{notes[k]}; window={wname}; weights causal on full history ≤ window end"
            log_trial(_metrics_row(st.name, params, kind, run["eq"], run["beq"], run["m"], run["bm"], run["res"],
                                   bps, UNIVERSE_BROAD if k.startswith("broad") else UNIVERSE_R32, note),
                      returns=rets(run))
            logged += 1
        print("logged", logged, "rows;", sum(1 for k in runs if k[0] in ("broad", "broad_blend")), "trials")
    print("registry trial_stats():", trial_stats())

    if a.out:
        with open(a.out, "w") as f:
            json.dump({"rows": rows, "cors": cors, "verdict": {k: bool(x) for k, x in v.items()},
                       "verdict_secondary": {k: bool(x) for k, x in v2.items()}, "speed_limit": str(sl),
                       "speed_limit_dev": str(sl_dev),
                       "contrib": {w: df.round(5).to_dict() for w, df in contrib.items()},
                       "spa": {k: {"p_spa_c": s.p_spa_consistent, "p_rc": s.p_rc, "n_obs": s.n_obs, "best": s.best,
                                   "table": s.table.round(4).to_dict()} for k, s in spa.items()},
                       "summaries": summ, "groups": {g: list(m) for g, m in TREND_GROUPS.items()},
                       "first_bar": broad.meta["first_bar"]}, f, indent=1, default=str)


if __name__ == "__main__":
    main()
