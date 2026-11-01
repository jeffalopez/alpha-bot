"""D8 exploration run (research/prereg/explore_d8_diversifier_trend.md). Run ONCE; `--log` appends rows at
the end only (a crash never leaves a partial registry). Re-running with --log adds trials: don't.

  PYTHONPATH=src .venv/bin/python scripts/explore_d8_diversifier_trend.py [--log] [--out results.json]

Step 1 applies the ex-ante asset rule on longhist data ≤ 2015-12-31. Then D8-A (swap), D8-B (add), the
D8 sleeve alone, the frozen core and the R3-2 sleeve on PRE_DEV 1993-01-29 → 2015-12-31 and DEV
2016-01-04 → 2022-12-30. Data never goes past 2022-12-31 (longhist refuses the holdout).
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd
from round3_trials import evaluate

from alpha_bot.backtest.periods import PRE_DEV
from alpha_bot.backtest.research import DEV, _metrics_row, log_trial, trial_stats
from alpha_bot.backtest.validation import (
    excess_matrix,
    spa_test,
    speed_limit_from_returns,
    stationary_bootstrap_indices,
)
from alpha_bot.data.longhist import CASH, long_panels
from alpha_bot.reports.metrics import compute_metrics
from alpha_bot.strategies.explore_diversifier import (
    CANDIDATE_POOL,
    LIVE_ONLY_UNTESTED,
    diversifier_core,
    diversifier_sleeve,
    monthly_returns,
    select_crash_diversifiers,
)
from alpha_bot.strategies.round3 import TREND_ASSETS, EtfTrendSleeve
from alpha_bot.strategies.round4 import R3_1_FDM, core_portfolio

UNIVERSE = "longhist_yahoo_extend+CASH(DTB3)"
EPISODES = {
    "E1_ltcm": ("1998-07-17", "1998-10-08"), "E2_dotcom": ("2000-03-24", "2002-10-09"),
    "E3_gfc": ("2007-10-09", "2009-03-09"), "E4_2010": ("2010-04-23", "2010-07-02"),
    "E5_2011": ("2011-04-29", "2011-10-03"), "E6_2015": ("2015-05-21", "2015-08-25"),
    "E7_2018q4": ("2018-09-20", "2018-12-24"), "E8_covid": ("2020-02-19", "2020-03-23"),
    "E9_2022": ("2022-01-03", "2022-10-12"),
}
PRE_EP = ["E1_ltcm", "E2_dotcom", "E3_gfc", "E4_2010", "E5_2011", "E6_2015"]
DEV_EP = ["E7_2018q4", "E8_covid", "E9_2022"]
WINDOWS = {"predev": (PRE_DEV[0], PRE_DEV[1]), "dev": (DEV[0], DEV[1])}


def episode_stats(eq: pd.Series, a: str, b: str) -> tuple[float, float]:
    """(within-episode max DD with the episode's first close as the initial peak, episode return)."""
    e = eq.loc[a:b]
    dd = float((e / e.cummax() - 1).min())
    return dd, float(e.iloc[-1] / e.iloc[0] - 1)


def xs_sharpe(r: pd.Series, rf: pd.Series) -> float:
    x = (r - rf.reindex(r.index).fillna(0.0)).dropna()
    return float(x.mean() / x.std() * np.sqrt(252))


def boot_diff(r1: pd.Series, r2: pd.Series, rf: pd.Series, n_boot: int = 2000, block: float = 63.0) -> list[float]:
    """Paired stationary-bootstrap 95% CI of xT-bill Sharpe(r1) − Sharpe(r2)."""
    j = pd.concat([r1, r2, rf.reindex(r1.index).fillna(0.0)], axis=1).dropna().to_numpy()
    x1, x2 = j[:, 0] - j[:, 2], j[:, 1] - j[:, 2]
    idx = stationary_bootstrap_indices(len(j), n_boot, block, np.random.default_rng(0))
    s = lambda x: x.mean(axis=1) / x.std(axis=1) * np.sqrt(252)   # noqa: E731
    d = s(x1[idx]) - s(x2[idx])
    return [float(np.quantile(d, 0.025)), float(np.quantile(d, 0.975))]


def worst_month_corr(eq: pd.Series, spy: pd.Series) -> float:
    m = monthly_returns(pd.concat([eq.rename("s"), spy.rename("SPY")], axis=1))
    b = m["SPY"].dropna()
    worst = b.index[b <= np.quantile(b, 0.10)]
    j = m.loc[worst].dropna()
    return float(j["s"].corr(j["SPY"]))


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)

    syms = sorted(set(CANDIDATE_POOL) | set(TREND_ASSETS) | {"SPY", CASH})
    data = long_panels(syms, end=DEV[1], extend=True)
    data.meta = {**data.meta, "calendar": data.index}
    print("first bars:", {k: str(v)[:10] for k, v in data.meta["first_bar"].items()})
    print("spliced:", data.meta["spliced"])

    # ---- step 1: ex-ante asset rule on 1993-01-29 → 2015-12-31
    sel_close = data.close.loc[PRE_DEV[0]:PRE_DEV[1]]
    assets, sel = select_crash_diversifiers(sel_close, CANDIDATE_POOL)
    print("selection rule:", sel.attrs, "\n", sel.to_string())
    print("SELECTED:", assets, "| live-only, untested, excluded:", LIVE_ONLY_UNTESTED)
    if len(assets) < 2:
        raise SystemExit("fewer than 2 assets qualify: FAIL per prereg")

    strats = {"d8a": diversifier_core(assets, "swap"), "d8b": diversifier_core(assets, "add"),
              "d8sleeve": diversifier_sleeve(assets), "core": core_portfolio(fdm=R3_1_FDM),
              "r32sleeve": EtfTrendSleeve()}
    plan = [(k, w, b) for k in ("d8a", "d8b", "core") for w in WINDOWS for b in (5.0, 10.0, 20.0)]
    plan += [(k, w, 5.0) for k in ("d8sleeve", "r32sleeve") for w in WINDOWS]
    runs, diag = {}, {}
    rf_all = data.close[CASH].pct_change()
    for key in plan:
        k, w, b = key
        runs[key] = evaluate(strats[k], data, *WINDOWS[w], b)
        rf = rf_all.reindex(runs[key]["eq"].index).fillna(0.0)
        runs[key]["m"] = compute_metrics(runs[key]["eq"], runs[key]["beq"], rf=rf)
        runs[key]["bm"] = compute_metrics(runs[key]["beq"], rf=rf)
        if k in ("d8a", "d8b", "core") and b == 5.0:
            fr = strats[k].last["allocation"].fractions.loc[runs[key]["eq"].index[0]:runs[key]["eq"].index[-1]]
            diag[f"{k}|{w}|capital"] = fr.mean().round(3).to_dict()
        if k == "d8sleeve":
            st_w = strats[k].weights(data.clip(end=WINDOWS[w][1])).loc[WINDOWS[w][0]:WINDOWS[w][1]]
            diag[f"d8sleeve|{w}|mean_weight"] = st_w.mean().round(3)[lambda s: s > 0].to_dict()

    rows = {}
    for key, run in runs.items():
        eq, beq = run["eq"], run["beq"]
        r = eq.pct_change().dropna()
        out = {"cagr": run["m"].cagr, "sharpe": run["m"].sharpe, "xs_sharpe": xs_sharpe(r, rf_all),
               "vol": run["m"].volatility, "max_dd": run["m"].max_drawdown, "turnover": run["res"].annual_turnover,
               "spy_xs_sharpe": xs_sharpe(beq.pct_change().dropna(), rf_all), "spy_dd": run["bm"].max_drawdown,
               "spy_cagr": run["bm"].cagr, "worst_month_corr_spy": worst_month_corr(eq, beq)}
        eps = PRE_EP if key[1] == "predev" else DEV_EP
        for e in eps:
            out[f"dd_{e}"], out[f"ret_{e}"] = episode_stats(eq, *EPISODES[e])
            out[f"spydd_{e}"], out[f"spyret_{e}"] = episode_stats(beq, *EPISODES[e])
        out["mean_ep_dd"] = float(np.mean([out[f"dd_{e}"] for e in eps]))
        rows["|".join([key[0], key[1], str(int(key[2]))])] = out
    tbl = pd.DataFrame(rows).T
    print(tbl[["cagr", "sharpe", "xs_sharpe", "vol", "max_dd", "mean_ep_dd", "turnover", "spy_xs_sharpe",
               "spy_dd", "worst_month_corr_spy"]].to_string(float_format=lambda x: f"{x:+.4f}"))
    ep_cols = [c for c in tbl.columns if c.startswith(("dd_", "ret_", "spydd_"))]
    print(tbl[ep_cols].T.to_string(float_format=lambda x: f"{x:+.4f}"))
    print("diagnostics:", json.dumps(diag, indent=1, default=str))

    T = lambda k, w, b: rows[f"{k}|{w}|{b}"]   # noqa: E731

    def verdict(k: str) -> dict:
        v = {}
        for b in (5, 10):
            v[f"pre_mean_ep_dd@{b}"] = T(k, "predev", b)["mean_ep_dd"] >= T("core", "predev", b)["mean_ep_dd"]
            v[f"pre_xs_sharpe@{b}"] = T(k, "predev", b)["xs_sharpe"] >= T("core", "predev", b)["xs_sharpe"]
        v["pre_no_ep_worse_2pp"] = all(T(k, "predev", 5)[f"dd_{e}"] >= T("core", "predev", 5)[f"dd_{e}"] - 0.02
                                       for e in PRE_EP)
        v["dev_mean_ep_dd"] = T(k, "dev", 5)["mean_ep_dd"] >= T("core", "dev", 5)["mean_ep_dd"]
        v["dev_xs_sharpe"] = T(k, "dev", 5)["xs_sharpe"] >= T("core", "dev", 5)["xs_sharpe"] - 0.05
        run = runs[(k, "predev", 5.0)]
        sl = speed_limit_from_returns(run["eq"].pct_change().dropna(), run["res"].annual_turnover, cost_bps=10.0,
                                      slippage_bps_in_returns=5.0, basis="absolute")
        v["speed_limit"] = bool(sl.passes)
        v["PASS"] = all(v.values())
        return {kk: bool(x) for kk, x in v.items()}

    verdicts = {"D8-A": verdict("d8a"), "D8-B": verdict("d8b")}
    print("VERDICTS:", json.dumps(verdicts, indent=1))

    cis = {}
    for k in ("d8a", "d8b"):
        for w in WINDOWS:
            r1 = runs[(k, w, 5.0)]["eq"].pct_change().dropna()
            r2 = runs[("core", w, 5.0)]["eq"].pct_change().dropna()
            cis[f"{k}-core|{w}"] = boot_diff(r1, r2, rf_all)
    print("xT-bill Sharpe diff 95% CI:", json.dumps(cis, indent=1))

    def rets(run: dict) -> pd.DataFrame:
        return pd.DataFrame({"ret": run["eq"].pct_change(), "bench": run["beq"].pct_change()}).dropna()

    spa = {}
    for w in WINDOWS:
        fam = {k: rets(runs[(k, w, 5.0)]) for k in ("core", "d8a", "d8b")}
        for mode in ("excess", "vol_matched_rf"):
            mat = excess_matrix(fam, mode, rf=rf_all) if mode != "excess" else excess_matrix(fam)
            res = spa_test(mat, n_boot=2000, mode="excess" if mode == "excess" else "vol_matched")
            spa[f"{w}|{mode}"] = {"p_spa_c": res.p_spa_consistent, "p_rc": res.p_rc}
    print("SPA vs SPY (report only):", json.dumps(spa, indent=1))

    if a.log:
        notes = {"d8a": "D8-A trial (prereg explore_d8_diversifier_trend.md)",
                 "d8b": "D8-B secondary trial (prereg explore_d8_diversifier_trend.md)",
                 "d8sleeve": "D8 sleeve alone (prereg explore_d8_diversifier_trend.md)",
                 "core": "comparator for D8 (frozen core re-run, same data/window)",
                 "r32sleeve": "comparator for D8 (R3-2 sleeve re-run)"}
        n = 0
        for key, run in runs.items():
            k, w, b = key
            kind = "rerun" if k in ("core", "r32sleeve") else "exploration"
            st = strats[k]
            note = f"{notes[k]}; window={w}; assets={','.join(assets)}; weights causal on full history ≤ window end"
            log_trial(_metrics_row(st.name, st.params, kind, run["eq"], run["beq"], run["m"], run["bm"], run["res"],
                                   b, UNIVERSE, note), returns=rets(run))
            n += 1
        print("logged", n, "rows;", sum(1 for k in runs if k[0] not in ("core", "r32sleeve")), "trials")
    print("registry trial_stats():", trial_stats())

    if a.out:
        with open(a.out, "w") as f:
            json.dump({"assets": assets, "selection": sel.astype(object).to_dict(orient="index"),
                       "selection_attrs": sel.attrs, "rows": rows, "verdicts": verdicts, "cis": cis, "spa": spa,
                       "diag": diag}, f, indent=1, default=str)


if __name__ == "__main__":
    main()
