"""P7 return stacking: run the pre-registered family `research/prereg/p7_return_stacking.md` end to end.

    PYTHONPATH=src:scripts .venv/bin/python scripts/p7_return_stacking.py --log      # the one real run
    PYTHONPATH=src:scripts .venv/bin/python scripts/p7_return_stacking.py --dry-run  # checks + data, no metrics

Members (`strategies/stacking.py`): STK-T / STK-G / STK-B / STK-MIX = 50% SSO + 50% overlay, LEV-0 1.25× / 1.5×.
The research runner can't build the synthetic-before-inception SSO with the measured-cost model, so this script
applies its rules itself (prereg + code committed and clean, prereg sha256 locked in `research/prereg_runs.csv`,
`ALPHA_BOT_RESEARCH_ONLY=1`, nothing ≥ 2023-01-01) and reuses its `evaluate_window` / `daily_metrics`.
Outputs: registry rows (`research/trials.csv`), `research/results/p7_return_stacking.json` and the tables in
`research/results/p7_return_stacking_tables.md` (the write-up `p7_return_stacking.md` is written by hand from them).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

from alpha_bot.backtest import monthly_proxy as mp
from alpha_bot.backtest import research as R
from alpha_bot.backtest import tax as T
from alpha_bot.backtest.validation import excess_matrix, spa_test
from alpha_bot.data import deephist as dh
from alpha_bot.data.levered import Fund, load_fund_bars, synthetic_fund, tracking_residuals, with_funds
from alpha_bot.data.longhist import CASH, long_panels
from alpha_bot.research import runner as RN
from alpha_bot.strategies.round3 import TREND_ASSETS
from alpha_bot.strategies.stacking import ConstantLeverageSpy, ReturnStack, inverse_vol_shares

REPO = Path(__file__).resolve().parents[1]
PREREG = REPO / "research" / "prereg" / "p7_return_stacking.md"
ID, FAMILY = "p7_return_stacking", "return_stacking"
SSO = Fund("SSO", 2, 0.0089, "2006-06-21", "ProShares Ultra S&P500")
K_CRASH, K_STRESS = 0.07, 0.26            # SSO crash fit 2010-22 / 2006-22 (levered_etf_tracking_2026-11.md §3)
RATE_SLOPE, PREREG_SPREAD = 0.10, 0.005
OVERLAP = ("2010-01-01", "2022-12-31")
TED_PRE_1986 = 0.015
PRE_DEV = (pd.Timestamp("1993-01-29"), pd.Timestamp("2015-12-31"))
DEV = (pd.Timestamp("2016-01-01"), pd.Timestamp("2022-12-31"))
DEEP = ("1970-01-31", "1992-12-31")
GATE_BPS, COSTS = 10.0, (10.0, 5.0, 20.0)
SUBS = {"unseen 1993-2001": ("1993-01-29", "2001-12-31"), "GLD era 2004-12-2015": ("2004-12-01", "2015-12-31")}
MEMBERS = {"STK-T": "trend", "STK-G": "gold", "STK-B": "bonds", "STK-MIX": "mix"}
CONTROLS = {"LEV0-1.25x": 1.25, "LEV0-1.5x": 1.5}
DAILY_CRASHES = {"1998 LTCM": ("1998-07-17", "1998-10-08"), "2000-02 dot-com": ("2000-03-24", "2002-10-09"),
                 "2007-09 GFC": ("2007-10-09", "2009-03-09"), "2011 euro": ("2011-04-29", "2011-10-03"),
                 "2015 China": ("2015-05-21", "2015-08-25"), "2018-Q4": ("2018-09-20", "2018-12-24"),
                 "2020 COVID": ("2020-02-19", "2020-03-23"), "2022 rates": ("2022-01-03", "2022-10-12")}
MONTHLY_CRASHES = {"1973-74": ("1973-01", "1974-09"), "1980-82": ("1980-12", "1982-07"),
                   "1987 crash": ("1987-09", "1987-11"), "1990 Gulf": ("1990-08", "1990-10")}
UNIVERSE = "longhist_yahoo_extend+CASH(DTB3)+SSO(actual 2006-06+, synthetic worst-cost before)"
SECURITIES = {**T.DEFAULT_SECURITIES, "SSO": T.SecurityTax("levered", synthetic_yield=0.0)}


# ===================================================================== preflight
def preflight(dry: bool) -> tuple[SimpleNamespace, str, str, bool]:
    os.environ[RN.RESEARCH_ONLY_ENV] = "1"
    repo = RN.repo_root_of(PREREG)
    commit = RN.check_committed(repo, PREREG)
    code = (Path(__file__), REPO / "src/alpha_bot/strategies/stacking.py", REPO / "scripts/levered_tracking_study.py")
    for f in code:
        RN.check_committed(repo, f.resolve(), "code")
    src = REPO / "src" / "alpha_bot"
    dirty = RN._git(repo, "status", "--porcelain", "--untracked-files=no", "--", str(src)).stdout.strip()
    if dirty and not dry:
        raise RN.RunnerRefused(f"uncommitted changes to tracked code under {src}:\n{dirty}")
    pr = SimpleNamespace(id=ID, sha256=RN.P.file_sha256(PREREG))
    rel = os.path.relpath(PREREG, repo)
    prior = RN.check_not_edited(pr, rel, R.research_dir())
    return pr, commit, rel, prior is not None


# ===================================================================== SSO measured-cost ('worst') model
def _rates():
    from levered_tracking_study import tbill_rate, ted_filled
    ted, tb = ted_filled(), tbill_rate()
    u = ted.index.union(tb.index)
    ted_u = ted.reindex(u).ffill()
    ted_u[ted_u.index < ted.index[0]] = TED_PRE_1986
    return ted_u.fillna(TED_PRE_1986), tb.reindex(u).ffill()


def calibrate(k: float) -> dict:
    """Constant c so the model's 2010-22 SSO drag = max(measured, ER + 0.50%), floored at the ER."""
    from levered_tracking_study import _borrow_cost
    b = load_fund_bars(["SSO", "SPY", CASH], end=DEV[1])
    r = tracking_residuals(b["SSO"]["close"], b["SPY"]["close"], b[CASH]["close"], 2).loc[OVERLAP[0]:OVERLAP[1]]
    yrs = r["days"].sum() / 365
    D = float(-r["resid"].sum() / yrs)
    ted, tb = _rates()
    ted_cost = _borrow_cost(ted, r, 2, yrs)
    rate_cost = RATE_SLOPE * _borrow_cost(tb, r, 2, yrs)
    crash_cost = float(k * (r["r_u"] ** 2).sum() / yrs)
    sim = SSO.fee + PREREG_SPREAD
    c = max(SSO.fee, max(D, sim) - ted_cost - rate_cost - crash_cost)
    return {"k": k, "measured_drag": D, "prereg_style_drag": sim, "ted_cost": ted_cost, "rate_cost": rate_cost,
            "crash_cost": crash_cost, "c": c, "model_avg_drag_2010_22": c + ted_cost + rate_cost + crash_cost}


def sso_kw(close_u: pd.Series, cal: dict) -> dict:
    ted, tb = _rates()
    extra = ted + RATE_SLOPE * tb
    r = close_u.astype(float).dropna().pct_change(fill_method=None).fillna(0.0)
    return {"fee": cal["c"], "spread": 0.0, "extra_rate": extra, "noise": -cal["k"] * r ** 2}


def stack_data(end, cal: dict):
    p = long_panels(list(TREND_ASSETS) + [CASH], end=end, extend=True)
    actual = load_fund_bars(["SSO"], end=end)
    d = with_funds(p, {"SPY": SSO}, CASH, actual=actual, synth_kw={"SSO": sso_kw(p.close["SPY"], cal)})
    d.meta = {**d.meta, "calendar": d.index}
    RN.assert_pre_holdout(d, f"stack data ≤ {pd.Timestamp(end).date()}")
    return d


# ===================================================================== daily runs
def specs() -> list[tuple[str, str, object]]:
    out = [(lab, "main", ReturnStack(overlay=ov)) for lab, ov in MEMBERS.items()]
    out += [(lab, "control", ConstantLeverageSpy(leverage=L)) for lab, L in CONTROLS.items()]
    return out


def neighbours() -> list[tuple[str, str, object]]:
    out = [(f"{lab}@o0.375", "neighbour", ReturnStack(overlay=ov, overlay_weight=0.375)) for lab, ov in MEMBERS.items()]
    out += [(f"STK-MIX@vw{n}", "plateau", ReturnStack(overlay="mix", mix_vol_window=n)) for n in (47, 79)]
    return out


def one_run(label, role, strat, data, window, bps, kind, cost_model, sha) -> RN.Run:
    start, end = (PRE_DEV if window == "PRE_DEV" else DEV)
    run = RN.Run(label, role, window, bps, None, strat.name, {**strat.params, "sso_cost_model": cost_model}, kind,
                 UNIVERSE)
    run.notes = f"{ID} {label} {window} @{bps:g} bps [prereg:{ID}@{sha[:12]}] [family:{FAMILY}]"
    used, run.res, run.beq = RN.evaluate_window(strat, data, start, end, bps)
    run.eq = run.res.equity
    if run.eq.index.max() >= RN.P.HOLDOUT_START:
        raise RN.RunnerRefused("a run reached the holdout")
    RN.daily_metrics(run, used, "auto", GATE_BPS, "excess")
    run.used = used
    return run


def kind_for(window: str, bps: float, role: str, rerun: bool, stress: bool = False) -> str:
    if rerun:
        return "rerun"
    if stress or bps != GATE_BPS:
        return "stress"
    return "robustness_predev" if window == "PRE_DEV" else "dev"


def daily_runs(cal, cal_s, sha, rerun) -> tuple[list[RN.Run], dict]:
    runs: list[RN.Run] = []
    d_pre = stack_data(PRE_DEV[1], cal)
    meta = {"fund_actual_start": d_pre.meta.get("fund_actual_start"),
            "fund_actual_rejected_corr": d_pre.meta.get("fund_actual_rejected_corr"),
            "fingerprint_pre_dev": RN.fingerprint(d_pre)}
    for bps in COSTS:
        for lab, role, s in specs():
            runs.append(one_run(lab, role, s, d_pre, "PRE_DEV", bps, kind_for("PRE_DEV", bps, role, rerun),
                                "worst_k0.07", sha))
    for lab, role, s in neighbours():
        runs.append(one_run(lab, role, s, d_pre, "PRE_DEV", GATE_BPS, kind_for("PRE_DEV", GATE_BPS, role, rerun),
                            "worst_k0.07", sha))
    d_s = stack_data(PRE_DEV[1], cal_s)
    for lab, role, s in specs()[:4]:
        runs.append(one_run(f"{lab}@k0.26", "stress", s, d_s, "PRE_DEV", GATE_BPS,
                            kind_for("PRE_DEV", GATE_BPS, role, rerun, stress=True), "worst_k0.26", sha))
    d_dev = stack_data(DEV[1], cal)
    meta["fingerprint_dev"] = RN.fingerprint(d_dev)
    for lab, role, s in specs():
        runs.append(one_run(lab, role, s, d_dev, "DEV", GATE_BPS, kind_for("DEV", GATE_BPS, role, rerun),
                            "worst_k0.07", sha))
    return runs, meta


# ===================================================================== deep history (monthly, report only)
def deep_runs(cal, sha, rerun) -> tuple[list[dict], dict]:
    d = dh.load_deep_history(DEEP[1])
    eq_d = d["daily_equity"].dropna().loc["1960-01-01":DEEP[1]]
    lvl = 100 * (1 + eq_d).cumprod()
    cash_d = d["cash_daily"]
    cash = cash_d.reindex(cash_d.index.union(lvl.index)).ffill().reindex(lvl.index)
    sso = synthetic_fund(lvl, lvl, cash, 2, **sso_kw(lvl, cal))["close"]
    mon = d["monthly"]
    me = lambda s: dh.month_end_last(s).pct_change()  # noqa: E731
    Rm = pd.DataFrame({"SPY": me(lvl), "SSO": me(sso), "BOND10": mon["BOND10"], "CASH": me(cash)})
    gold = mon["GOLD"].copy()
    gold[gold.index <= pd.Timestamp("1975-01-31")] = np.nan       # private US gold ownership legal from 1975-01-01
    Rm["GOLD"] = gold
    Rm = Rm.loc["1962-02-28":DEEP[1]]
    tw = mp.monthly_trend_weights(Rm[["SPY", "BOND10", "GOLD"]], Rm["CASH"], signal_lag={"GOLD": 1})
    trend, _ = mp.simulate(tw, Rm[["SPY", "BOND10", "GOLD", "CASH"]], cost_bps=GATE_BPS)
    Rm["TREND"] = trend
    idx = Rm.index
    gold_ok = pd.Series(idx >= pd.Timestamp("1975-01-31"), index=idx)

    def comp(col, ok=None):
        t = pd.DataFrame(0.0, index=idx, columns=["SSO", "SPY", "BOND10", "GOLD", "TREND", "CASH"])
        ok = ok if ok is not None else Rm[col].notna()
        t[col] = ok.astype(float)
        t["CASH"] = 1 - t[col]
        return t

    trend_ok = tw.notna().any(axis=1)
    comps = {"trend": comp("TREND", trend_ok), "gold": comp("GOLD", gold_ok), "bonds": comp("BOND10")}
    vols = pd.DataFrame({"trend": Rm["TREND"], "gold": Rm["GOLD"], "bonds": Rm["BOND10"]}).rolling(
        12, min_periods=12).std()                   # gold: NaN until 12 ownable months exist
    vols["trend"] = vols["trend"].where(trend_ok)
    shares = inverse_vol_shares(vols)
    targets = {}
    for lab, ov in MEMBERS.items():
        t = pd.DataFrame(0.0, index=idx, columns=comps["trend"].columns)
        t["SSO"] = 0.5
        if ov == "mix":
            for k, c in comps.items():
                t += c.mul(0.5 * shares[k], axis=0)
            t["CASH"] += 0.5 * (1 - shares.sum(axis=1))
        else:
            t += 0.5 * comps[ov]
        targets[lab] = t
    for lab, L in CONTROLS.items():
        t = pd.DataFrame(0.0, index=idx, columns=comps["trend"].columns)
        t["SSO"], t["SPY"] = L - 1, 2 - L
        targets[lab] = t
    a, b = DEEP
    mkt = Rm["SPY"].loc[a:b].dropna()
    bst = mp.stats(mkt, a, b)
    rc = Rm["CASH"]
    rows, series = [], {"market": mkt}
    for lab, t in targets.items():
        r, turn = mp.simulate(t, Rm[t.columns].fillna(0.0), cost_bps=GATE_BPS)
        r = r.loc[a:b].dropna()
        st = mp.stats(r, a, b)
        series[lab] = r
        params = {**(ReturnStack(overlay=MEMBERS[lab]).params if lab in MEMBERS else
                     ConstantLeverageSpy(leverage=CONTROLS[lab]).params), "sso_cost_model": "worst_k0.07",
                  "deephist": "monthly proxies"}
        notes = (f"{ID} {lab} DEEPHIST @{GATE_BPS:g} bps (monthly proxies; gold from 1975) "
                 f"[prereg:{ID}@{sha[:12]}] [family:{FAMILY}]")
        rows.append({"label": lab, "metrics": {"cagr": st["cagr"], "vol": st["vol"], "sharpe": st["sharpe"],
                                               "sharpe_tbill": RN._excess_sharpe(r, rc, 12), "max_dd": st["max_dd"],
                                               "turnover": float(turn.loc[a:b].sum() / (len(r) / 12))},
                     "row": {"strategy": f"deephist|{'return_stack' if lab in MEMBERS else 'lev0_constant_spy'}",
                             "params": params, "kind": "rerun" if rerun else "robustness_deephist",
                             "period_start": str(r.index[0].date()), "period_end": str(r.index[-1].date()),
                             "n_obs": len(r), "sharpe": round(st["sharpe"], 4), "cagr": round(st["cagr"], 5),
                             "total_return": round(st["total"], 5), "volatility": round(st["vol"], 5),
                             "max_drawdown": round(st["max_dd"], 5), "bench_sharpe": round(bst["sharpe"], 4),
                             "bench_cagr": round(bst["cagr"], 5), "skew": round(float(r.skew()), 4),
                             "kurtosis": round(float(r.kurt() + 3), 4), "slippage_bps": GATE_BPS,
                             "universe": "ken_french_daily_mkt+fred_dgs10+datahub_gold+fred_dtb3", "notes": notes}})
    bench = {"cagr": bst["cagr"], "vol": bst["vol"], "sharpe": bst["sharpe"],
             "sharpe_tbill": RN._excess_sharpe(mkt, rc, 12), "max_dd": bst["max_dd"]}
    g = next(x for x in rows if x["label"] == "STK-G")
    rg = series["STK-G"].loc["1975-02-28":b]
    gm = mp.stats(rg, "1975-02-28", b)["cagr"] - mp.stats(mkt.loc["1975-02-28":b], "1975-02-28", b)["cagr"]
    g["gold_flag_1975_92"] = {"excess_cagr_pp": 100 * gm, "flag": bool(gm < -0.02)}
    return rows, {"bench": bench, "series": series, "rc": rc}


# ===================================================================== gates and bars
def spa(runs: list[RN.Run]) -> dict:
    fam = {r.label: r.frame for r in runs if r.window == "PRE_DEV" and r.bps == GATE_BPS
           and r.role in ("main", "control", "neighbour", "plateau")}
    s = spa_test(excess_matrix(fam, "excess"), n_boot=RN.SPA_BOOT, seed=0)
    v = spa_test(excess_matrix(fam, "vol_matched_rf", rf="auto"), n_boot=RN.SPA_BOOT, seed=0, mode="vol_matched_rf")
    return {"members": sorted(fam), "n": len(fam), "p_excess": s.p_spa_consistent, "best_excess": s.best,
            "p_vol_matched_rf": v.p_spa_consistent, "best_vol_matched_rf": v.best, "n_obs": v.n_obs,
            "block_length": v.block_length}


def bars(runs: list[RN.Run], gates: dict) -> dict:
    def get(lab, bps=GATE_BPS, window="PRE_DEV"):
        return next(r for r in runs if r.label == lab and r.bps == bps and r.window == window)
    lev = max(get(c).metrics["sharpe_tbill"] for c in CONTROLS)
    out = {}
    for lab in MEMBERS:
        r, r20 = get(lab), get(lab, 20.0)
        m, b = r.metrics, r.bench
        rows = [("B1 CAGR ≥ SPY + 1.0 pp", m["cagr"], b["cagr"] + 0.01, m["cagr"] >= b["cagr"] + 0.01),
                ("B2 max DD no deeper than SPY", m["max_drawdown"], b["max_drawdown"],
                 m["max_drawdown"] >= b["max_drawdown"]),
                ("B3 Sharpe(T-bill) > SPY", m["sharpe_tbill"], b["sharpe_tbill"],
                 m["sharpe_tbill"] > b["sharpe_tbill"]),
                ("B4 Sharpe(T-bill) > best LEV-0", m["sharpe_tbill"], lev, m["sharpe_tbill"] > lev),
                ("B5 PSR(excess vs SPY) ≥ 0.80", m["psr_excess"], 0.80, m["psr_excess"] >= 0.80),
                ("B6 speed limit @10 bps (excess)", m["speed_limit_cost"], m["speed_limit_limit"],
                 bool(m["speed_limit_pass"])),
                ("B7 Sharpe(T-bill) > SPY @20 bps", r20.metrics["sharpe_tbill"], r20.bench["sharpe_tbill"],
                 r20.metrics["sharpe_tbill"] > r20.bench["sharpe_tbill"]),
                ("B8 family SPA vol_matched_rf p ≤ 0.10", gates["p_vol_matched_rf"], 0.10,
                 gates["p_vol_matched_rf"] <= 0.10)]
        if lab == "STK-MIX":
            nb = [get(f"STK-MIX@vw{n}") for n in (47, 79)]
            rows.append(("B9 vol-window neighbours clear B3", min(x.metrics["sharpe_tbill"] for x in nb),
                         b["sharpe_tbill"], all(x.metrics["sharpe_tbill"] > b["sharpe_tbill"] for x in nb)))
        out[lab] = {"bars": [{"bar": a, "lhs": float(x), "rhs": float(y), "ok": bool(ok)} for a, x, y, ok in rows],
                    "verdict": "PASS" if all(ok for *_, ok in rows) else "FAIL"}
    return out


# ===================================================================== reports
def sub_stats(r: RN.Run, a, b) -> dict:
    f = r.frame.loc[a:b]
    rc = R.resolve_rf("auto", r.used, f.index)
    yrs = len(f) / 252
    cg = lambda x: float((1 + x).prod() ** (1 / yrs) - 1)  # noqa: E731
    return {"cagr": cg(f["ret"]), "spy_cagr": cg(f["bench"]),
            "sharpe_tbill": RN._excess_sharpe(f["ret"], rc, 252),
            "spy_sharpe_tbill": RN._excess_sharpe(f["bench"], rc, 252),
            "excess_ir": float((f["ret"] - f["bench"]).mean() / (f["ret"] - f["bench"]).std() * math.sqrt(252))}


def vol_matched_vs_lev(runs: list[RN.Run]) -> dict:
    """CAGR of the member minus LEV-0 1.5× levered (at T-bills) to the member's vol, PRE_DEV 10 bps."""
    get = {r.label: r for r in runs if r.window == "PRE_DEV" and r.bps == GATE_BPS}
    lev = get["LEV0-1.5x"]
    rc = R.resolve_rf("auto", lev.used, lev.frame.index)
    out = {}
    for lab in MEMBERS:
        m = get[lab].frame["ret"]
        x = lev.frame["ret"].reindex(m.index)
        k = (m - rc).std() / (x - rc).std()
        scaled = rc + k * (x - rc)
        yrs = len(m) / 252
        out[lab] = {"k": float(k), "member_cagr": float((1 + m).prod() ** (1 / yrs) - 1),
                    "lev0_matched_cagr": float((1 + scaled).prod() ** (1 / yrs) - 1)}
        out[lab]["diff_pp"] = 100 * (out[lab]["member_cagr"] - out[lab]["lev0_matched_cagr"])
    return out


def crashes(runs: list[RN.Run], deep: dict) -> dict:
    out = {}
    pre = {r.label: r for r in runs if r.window == "PRE_DEV" and r.bps == GATE_BPS and r.role in ("main", "control")}
    dev = {r.label: r for r in runs if r.window == "DEV" and r.role in ("main", "control")}
    for name, (a, b) in DAILY_CRASHES.items():
        src = pre if pd.Timestamp(b) <= PRE_DEV[1] else dev
        row = {}
        for lab, r in src.items():
            e = r.eq
            row[lab] = float(e.asof(pd.Timestamp(b)) / e.asof(pd.Timestamp(a)) - 1)
            be = r.beq
            row["SPY"] = float(be.asof(pd.Timestamp(b)) / be.asof(pd.Timestamp(a)) - 1)
        out[name] = row
    for name, (a, b) in MONTHLY_CRASHES.items():
        row = {}
        for lab, s in deep["series"].items():
            x = s.loc[pd.Period(a).start_time:pd.Period(b).end_time]
            row["SPY" if lab == "market" else lab] = float((1 + x).prod() - 1)
        out[name + " (monthly)"] = row
    return out


def taxes(runs: list[RN.Run]) -> dict:
    out = {}
    for r in runs:
        if not (r.window == "PRE_DEV" and r.bps == GATE_BPS and r.role in ("main", "control")):
            continue
        d = r.used
        trades = T.trades_from_result(r.res, d.open, d.close, r.bps)
        led = T.run_ledger(trades, closes=d.close, securities=SECURITIES, method="FIFO")
        st = sum(x["gain"] for x in led.realized if not x["liquidation"] and x["term"] == "ST")
        lt = sum(x["gain"] for x in led.realized if not x["liquidation"] and x["term"] != "ST")
        gst = sum(max(x["gain"], 0) for x in led.realized if not x["liquidation"] and x["term"] == "ST")
        glt = sum(max(x["gain"], 0) for x in led.realized if not x["liquidation"] and x["term"] != "ST")
        yrs = len(r.eq) / 252
        avg_eq = float(r.eq.mean())
        out[r.label] = {"net_st": st, "net_lt": lt, "gross_gain_st_share": gst / (gst + glt) if gst + glt else None,
                        "net_realized_per_year_pct_of_avg_equity": 100 * (st + lt) / yrs / avg_eq,
                        "net_st_per_year_pct_of_avg_equity": 100 * st / yrs / avg_eq}
    return out


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, list | tuple):
        return [clean(v) for v in x]
    if isinstance(x, float | np.floating):
        return None if not math.isfinite(float(x)) else float(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    return x


def fmt(x, nd=3, pct=False):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "n/a"
    return f"{100 * x:.{max(nd - 2, 1)}f}%" if pct else f"{x:.{nd}f}"


def tables(res: dict) -> str:
    L = [f"# P7 return stacking: generated tables (`scripts/p7_return_stacking.py`, code {res['git_sha']})", "",
         "Write-up: `p7_return_stacking.md`. All windows ≤ 2022-12-31; holdout not touched.", "",
         "## Verdicts (PRE_DEV 1993-01-29 → 2015-12-31, 10 bps)", "", "| Member | Bar | Value | Threshold | OK |",
         "|---|---|---|---|---|"]
    for lab, v in res["bars"].items():
        for b in v["bars"]:
            L.append(f"| {lab} | {b['bar']} | {fmt(b['lhs'], 4)} | {fmt(b['rhs'], 4)} | {'✅' if b['ok'] else '❌'} |")
        L.append(f"| **{lab}** | **verdict** | | | **{v['verdict']}** |")
    g = res["spa"]
    L += ["", f"Family SPA over {g['n']} series (PRE_DEV, 10 bps): p(vol_matched_rf) = {fmt(g['p_vol_matched_rf'])} "
          f"(best {g['best_vol_matched_rf']}); p(excess) = {fmt(g['p_excess'])} (best {g['best_excess']}).", "",
          "## All daily runs vs SPY (same dates, same costs)", "",
          "| Run | Window | bps | CAGR | SPY | Sharpe(T-bill) | SPY | Vol | Max DD | SPY DD | PSR(ex) | DSR | "
          "Turnover | Speed limit | Kind |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in res["runs"]:
        m, b = r["metrics"], r["bench"]
        L.append(f"| {r['label']} | {r['window']} | {r['bps']:g} | {fmt(m['cagr'], 4, True)} | "
                 f"{fmt(b['cagr'], 4, True)} | {fmt(m['sharpe_tbill'])} | {fmt(b['sharpe_tbill'])} | "
                 f"{fmt(m['vol'], 4, True)} | "
                 f"{fmt(m['max_drawdown'], 3, True)} | {fmt(b['max_drawdown'], 3, True)} | {fmt(m['psr_excess'])} | "
                 f"{fmt(m.get('dsr'))} | {fmt(m['turnover'], 2)} | {'pass' if m['speed_limit_pass'] else 'FAIL'} | "
                 f"{r['kind']} |")
    L += ["", "## Sub-periods (report only, 10 bps)", "", "| Member | Sub-period | CAGR | SPY | Sharpe(T-bill) | SPY | "
          "Excess IR |", "|---|---|---|---|---|---|---|"]
    for lab, d in res["subperiods"].items():
        for name, s in d.items():
            L.append(f"| {lab} | {name} | {fmt(s['cagr'], 4, True)} | {fmt(s['spy_cagr'], 4, True)} | "
                     f"{fmt(s['sharpe_tbill'])} | {fmt(s['spy_sharpe_tbill'])} | {fmt(s['excess_ir'])} |")
    L += ["", "## Vs LEV-0 1.5× levered to the member's vol (PRE_DEV, 10 bps)", "", "| Member | k | Member CAGR | "
          "LEV-0 matched CAGR | Diff (pp) |", "|---|---|---|---|---|"]
    for lab, v in res["vs_lev0_matched"].items():
        L.append(f"| {lab} | {fmt(v['k'], 2)} | {fmt(v['member_cagr'], 4, True)} | "
                 f"{fmt(v['lev0_matched_cagr'], 4, True)} | {v['diff_pp']:+.2f} |")
    db = res["deep"]["bench"]
    L += ["", "## Deep history 1970-01 → 1992-12 (monthly proxies, 10 bps, report only)", "",
          "| Run | CAGR | Sharpe(T-bill) | Vol | Max DD | Turnover |", "|---|---|---|---|---|---|",
          f"| market (French) | {fmt(db['cagr'], 4, True)} | {fmt(db['sharpe_tbill'])} | {fmt(db['vol'], 4, True)} | "
          f"{fmt(db['max_dd'], 3, True)} | 0 |"]
    for x in res["deep"]["rows"]:
        m = x["metrics"]
        L.append(f"| {x['label']} | {fmt(m['cagr'], 4, True)} | {fmt(m['sharpe_tbill'])} | {fmt(m['vol'], 4, True)} | "
                 f"{fmt(m['max_dd'], 3, True)} | {fmt(m['turnover'], 2)} |")
    gf = next(x for x in res["deep"]["rows"] if x["label"] == "STK-G")["gold_flag_1975_92"]
    L += ["", f"STK-G 1975-02 → 1992 vs market: {gf['excess_cagr_pp']:+.2f} pp/yr (flag if < −2: {gf['flag']}).", "",
          "## Per-crash cumulative return (peak → trough of the S&P)", ""]
    labs = ["SPY", *MEMBERS, *CONTROLS]
    L += ["| Episode | " + " | ".join(labs) + " |", "|---" * (len(labs) + 1) + "|"]
    for name, row in res["crashes"].items():
        L.append(f"| {name} | " + " | ".join(fmt(row.get(k), 3, True) for k in labs) + " |")
    L += ["", "## Tax note (FIFO ledger, PRE_DEV 10 bps fills; SPY buy-and-hold realizes no gains)", "",
          "| Run | ST share of gross realized gains | Net realized gains/yr (% of avg equity) | of which ST |",
          "|---|---|---|---|"]
    for lab, t in res["tax"].items():
        L.append(f"| {lab} | {fmt(t['gross_gain_st_share'], 3, True)} | "
                 f"{t['net_realized_per_year_pct_of_avg_equity']:.2f} | {t['net_st_per_year_pct_of_avg_equity']:.2f} |")
    c = res["sso_calibration"]
    L += ["", "## SSO cost model (measured 'worst' variant)", "", "```", json.dumps(c, indent=1), "```", ""]
    return "\n".join(L)


# ===================================================================== main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--log", action="store_true", help="log every run to the registry (the real run)")
    ap.add_argument("--dry-run", action="store_true", help="preflight + data build + calibration; no metrics shown")
    ap.add_argument("--tables-only", action="store_true", help="re-render the tables from the saved json")
    a = ap.parse_args(argv)
    np.seterr(all="ignore")
    try:
        pr, commit, rel, rerun = preflight(a.dry_run)
    except RN.RunnerRefused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 3
    cal, cal_s = calibrate(K_CRASH), calibrate(K_STRESS)
    if a.dry_run:
        d = stack_data(PRE_DEV[1], cal)
        print(json.dumps(clean({"prereg_commit": commit, "rerun": rerun, "calibration": cal,
                                "calibration_stress": cal_s,
                                "symbols": d.symbols, "start": str(d.index[0].date()), "end": str(d.index[-1].date()),
                                "fund_actual_start": d.meta.get("fund_actual_start"),
                                "rejected": d.meta.get("fund_actual_rejected_corr"),
                                "first_valid": {s: str(d.close[s].first_valid_index().date()) for s in d.symbols}}),
                         indent=1))
        return 0
    if a.tables_only:                                # re-render the tables from the saved json
        res = json.loads((REPO / "research" / "results" / f"{ID}.json").read_text())
        (REPO / "research" / "results" / f"{ID}_tables.md").write_text(tables(res))
        return 0
    if not a.log:
        print("refusing to compute results without --log (every run must be logged)", file=sys.stderr)
        return 2
    runs, meta = daily_runs(cal, cal_s, pr.sha256, rerun)
    deep_rows, deep = deep_runs(cal, pr.sha256, rerun)
    gates = spa(runs)                               # everything is computed before anything is logged
    verdicts = bars(runs, gates)
    subs = {lab: {name: sub_stats(next(r for r in runs if r.label == lab and r.window == "PRE_DEV"
                                       and r.bps == GATE_BPS), *ab) for name, ab in SUBS.items()}
            for lab in [*MEMBERS, *CONTROLS]}
    vs_lev, crash_t, tax_t = vol_matched_vs_lev(runs), crashes(runs, deep), taxes(runs)
    for r in runs:
        r.logged = R.log_trial(dict(r.row), returns=r.frame)
    for x in deep_rows:
        R.log_trial(dict(x["row"]))
    n_all, var_all = R.trial_stats()
    for r in runs:
        x = r.frame["ret"]
        sk, ku = R.return_moments(x)
        r.metrics["dsr"] = R.deflated_sharpe(R.sharpe_per_period(x), len(x), n_all, var_all, sk, ku)
    now = datetime.now(UTC).isoformat(timespec="seconds")
    res = clean({
        "id": ID, "prereg": rel, "prereg_sha256": pr.sha256, "prereg_commit": commit, "family": FAMILY,
        "rerun": rerun, "git_sha": RN.head_sha(REPO), "run_at": now, "registry_n_after": n_all,
        "sso_calibration": {"base": cal, "stress_k0.26": cal_s}, "data": meta, "spa": gates, "bars": verdicts,
        "runs": [{"label": r.label, "role": r.role, "window": r.window, "bps": r.bps, "kind": r.kind,
                  "params": r.params, "metrics": r.metrics, "bench": r.bench,
                  "returns_hash": (r.logged or {}).get("returns_hash")} for r in runs],
        "subperiods": subs, "vs_lev0_matched": vs_lev,
        "deep": {"bench": deep["bench"], "rows": [{k: v for k, v in x.items() if k != "row"} for x in deep_rows]},
        "crashes": crash_t, "tax": tax_t, "rows_logged": len(runs) + len(deep_rows)})
    out = REPO / "research" / "results"
    (out / f"{ID}.json").write_text(json.dumps(res, indent=1) + "\n")
    verdict = " ".join(f"{k}:{v['verdict']}" for k, v in verdicts.items())
    RN.record_run(pr, rel, commit, R.research_dir(), verdict, now)
    (out / f"{ID}_tables.md").write_text(tables(res))
    print(f"VERDICT {verdict}; SPA p(vol_matched_rf) {gates['p_vol_matched_rf']:.3f}; rows {res['rows_logged']}; "
          f"registry N {n_all}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
