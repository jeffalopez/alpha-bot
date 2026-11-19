"""EFR-1: ETF flow reversal on the 9 original Select Sector SPDRs (tilt overlay on SPY), pre-registered in
`research/prereg/etf-flow-reversal.md`.

    PYTHONPATH=src .venv/bin/python scripts/etf_flow_reversal.py --dry-run   # checks + coverage + integrity only
    PYTHONPATH=src .venv/bin/python scripts/etf_flow_reversal.py --log       # the one real run

The research runner can't inject share counts, so this script applies its rules itself (as LH): prereg + this
script committed and clean, no uncommitted tracked code under src/, prereg sha256 locked in
`research/prereg_runs.csv` (a second run logs `kind="rerun"`), `ALPHA_BOT_RESEARCH_ONLY=1`, prices and shares
clipped at 2022-12-31 on load, and any row >= 2023-01-01 refused. Everything is computed first, then logged, then
printed. Output: registry rows + `research/results/etf-flow-reversal.json` (the `.md` write-up is written by hand).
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
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from round3_trials import evaluate  # noqa: E402

from alpha_bot.backtest import research as R  # noqa: E402
from alpha_bot.backtest import validation as V  # noqa: E402
from alpha_bot.data.longhist import CASH, long_panels  # noqa: E402
from alpha_bot.data.ssga_shares import integrity_report, load_shares, shares_panel  # noqa: E402
from alpha_bot.reports.metrics import compute_metrics  # noqa: E402
from alpha_bot.strategies.etf_flow_reversal import SECTORS, FlowReversalTilt  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
PREREG = REPO / "research" / "prereg" / "etf-flow-reversal.md"
ID, FAMILY = "etf-flow-reversal", "etf_flow_reversal"
LAST = pd.Timestamp("2022-12-30")
HOLDOUT = pd.Timestamp("2023-01-01")
WIN = {"POOLED": ("2006-08-01", "2022-12-30"), "PRE_DEV": ("2006-08-01", "2015-12-31"),
       "DEV": ("2016-01-01", "2022-12-30")}
GATE_BPS = 10.0
UNIVERSE = "longhist_yahoo_noextend:9 SPDR sectors+SPY+CASH(DTB3); shares: SSGA navhist (revised, clipped 2022-12-31)"
BASE: dict[str, Any] = {}
CONFIGS: dict[str, dict[str, Any]] = {
    "base": BASE, "L16": {"lookback": 16}, "L26": {"lookback": 26}, "K2": {"top_k": 2}, "K4": {"top_k": 4},
    "lag2": {"lag": 2}, "lag0_placebo": {"lag": 0}, "ew_control": {"mode": "ew_control"}}
FAMILY_CFGS = ["base", "L16", "L26", "K2", "K4"]
PLATEAU = ["L16", "L26", "K2", "K4"]
# (config, window, bps, kind)
PLAN = ([(c, "POOLED", 10.0, "exploration") for c in FAMILY_CFGS]
        + [("base", "POOLED", 5.0, "stress"), ("base", "POOLED", 20.0, "stress"),
           ("base", "PRE_DEV", 10.0, "robustness_predev"), ("base", "DEV", 10.0, "exploration"),
           ("lag2", "POOLED", 10.0, "robustness"), ("lag0_placebo", "POOLED", 10.0, "robustness"),
           ("ew_control", "POOLED", 10.0, "robustness")])
CARVE_OUT_MONTHS = ["2016-09", "2016-10", "2018-09", "2018-10"]   # XLRE spin-off from XLF; XLC carve-out
TOO_GOOD = {"ann_excess": 0.03, "spa_p": 0.01}


# ===================================================================== preflight (as LH)
def preflight(dry: bool) -> tuple[SimpleNamespace, str, str, bool]:
    from alpha_bot.research import runner as RN
    os.environ[RN.RESEARCH_ONLY_ENV] = "1"
    repo = RN.repo_root_of(PREREG)
    commit = RN.check_committed(repo, PREREG)
    if not dry:
        RN.check_committed(repo, Path(__file__).resolve(), "code")
        src = REPO / "src" / "alpha_bot"
        dirty = RN._git(repo, "status", "--porcelain", "--untracked-files=no", "--", str(src)).stdout.strip()
        if dirty:
            raise RN.RunnerRefused(f"uncommitted changes to tracked code under {src}:\n{dirty}")
    pr = SimpleNamespace(id=ID, sha256=RN.P.file_sha256(PREREG))
    rel = os.path.relpath(PREREG, repo)
    prior = RN.check_not_edited(pr, rel, R.research_dir())
    return pr, commit, rel, prior is not None


# ===================================================================== data
def load_all() -> dict:
    data = long_panels([*SECTORS, "SPY", CASH], end=LAST, extend=False)
    data.meta = {**data.meta, "calendar": data.index}
    if data.index.max() >= HOLDOUT:
        raise RuntimeError("price panel reaches the holdout")
    frames = load_shares(["SPY", *SECTORS], end=LAST)
    sh = shares_panel({t: frames[t] for t in SECTORS})
    if sh.index.max() >= HOLDOUT:
        raise RuntimeError("share panel reaches the holdout")
    return {"data": data, "frames": frames, "shares": sh, "integrity": integrity_report(frames)}


# ===================================================================== runs
def ann_sharpe(x: pd.Series) -> float:
    return float(x.mean() / x.std() * math.sqrt(R.TRADING_DAYS)) if x.std() > 0 else 0.0


def run_one(cfg: str, win: str, bps: float, kind: str, D: dict) -> dict:
    st = FlowReversalTilt(shares=D["shares"], **CONFIGS[cfg])
    a, b = (pd.Timestamp(x) for x in WIN[win])
    out = evaluate(st, D["data"], a, b, bps)
    if out["eq"].index.max() >= HOLDOUT:
        raise RuntimeError("a run produced rows inside the holdout")
    d = D["data"].clip(end=b)
    rf = R.resolve_rf("auto", d, out["eq"].index)
    m, bm = compute_metrics(out["eq"], out["beq"], rf=rf), compute_metrics(out["beq"], rf=rf)
    f = pd.DataFrame({"ret": out["eq"].pct_change(), "bench": out["beq"].pct_change()}).dropna()
    x = f["ret"] - f["bench"]
    sk, ku = R.return_moments(x)
    to = float(out["res"].annual_turnover)
    sl = V.speed_limit_from_returns(f["ret"], to, cost_bps=GATE_BPS, slippage_bps_in_returns=bps,
                                    bench=f["bench"], basis="excess")
    yrs = len(f) / R.TRADING_DAYS
    met = {"start": str(f.index[0].date()), "end": str(f.index[-1].date()), "n_obs": len(f),
           "cagr": m.cagr, "bench_cagr": bm.cagr, "cagr_gap": m.cagr - bm.cagr,
           "ann_excess": float(x.mean() * R.TRADING_DAYS), "te": float(x.std() * math.sqrt(R.TRADING_DAYS)),
           "t_excess": float(x.mean() / x.std() * math.sqrt(len(x))) if x.std() > 0 else 0.0,
           "ir": ann_sharpe(x), "psr_excess": R.probabilistic_sharpe(R.sharpe_per_period(x), len(x), sk, ku),
           "sharpe_tbill": m.sharpe_excess, "bench_sharpe_tbill": bm.sharpe_excess, "sharpe": m.sharpe,
           "max_dd": m.max_drawdown, "bench_max_dd": bm.max_drawdown, "vol": m.volatility, "beta": m.beta,
           "turnover": to, "speed_cost": sl.cost_sharpe, "speed_limit": sl.limit, "speed_pass": bool(sl.passes),
           "years": yrs}
    return {"cfg": cfg, "win": win, "bps": bps, "kind": kind, "strategy": st, "out": out, "m": m, "bm": bm,
            "frame": f, "met": met, "rf": rf}


def rank_ic(D: dict, start: str, end: str) -> dict:
    """Monthly Spearman IC of the base score (−flow, lag 1) vs the next month's sector return (close→close)."""
    d = D["data"].clip(end=pd.Timestamp(end))
    st = FlowReversalTilt(shares=D["shares"])
    sc = st.scores(d)[list(SECTORS)]
    dec = st.decision_weights(d).index
    dec = dec[(dec >= pd.Timestamp(start)) & (dec <= pd.Timestamp(end))]
    c = d.close[list(SECTORS)]
    ics = []
    for d0, d1 in zip(dec[:-1], dec[1:], strict=True):
        s, r = sc.loc[d0], c.loc[d1] / c.loc[d0] - 1
        ok = s.notna() & r.notna()
        if ok.sum() >= 5:
            ics.append(float(s[ok].rank().corr(r[ok].rank())))
    a = np.array(ics)
    return {"months": len(a), "mean_ic": float(a.mean()) if len(a) else None,
            "t": float(a.mean() / a.std(ddof=1) * math.sqrt(len(a))) if len(a) > 2 else None,
            "share_positive": float((a > 0).mean()) if len(a) else None}


def gates(runs: dict) -> dict:
    g = {}
    base = runs[("base", "POOLED", 10.0)]
    fam = {c: runs[(c, "POOLED", 10.0)]["frame"] for c in FAMILY_CFGS}
    spa = V.spa_test(V.excess_matrix(fam), n_boot=5000, seed=0)
    g["spa"] = {"p_spa_c": spa.p_spa_consistent, "k": len(fam), "detail": str(spa)}
    bm = base["met"]
    b20 = runs[("base", "POOLED", 20.0)]["met"]
    sub = {w: runs[("base", w, 10.0)]["met"] for w in ("PRE_DEV", "DEV")}
    bars = {
        "B1_spa_p_le_0.10": spa.p_spa_consistent <= 0.10,
        "B2_speed_limit_excess_10bps": bm["speed_pass"],
        "B3_psr_excess_ge_0.80": bm["psr_excess"] >= 0.80,
        "B4_sharpe_tbill_gt_spy_at_20bps": b20["sharpe_tbill"] > b20["bench_sharpe_tbill"],
        "B5_ann_excess_gt_0_both_regimes": all(v["ann_excess"] > 0 for v in sub.values()),
        "B6_plateau_excess_gt_0_and_psr_ge_0.70": all(runs[(c, "POOLED", 10.0)]["met"]["ann_excess"] > 0
                                                      and runs[(c, "POOLED", 10.0)]["met"]["psr_excess"] >= 0.70
                                                      for c in PLATEAU),
        "B7_lag2_ann_excess_gt_0": runs[("lag2", "POOLED", 10.0)]["met"]["ann_excess"] > 0,
        "B8_beats_ew_sector_control": bm["ann_excess"] > runs[("ew_control", "POOLED", 10.0)]["met"]["ann_excess"],
        "B9_max_dd_within_2pp_of_spy": bm["max_dd"] >= bm["bench_max_dd"] - 0.02,
    }
    g["bars"] = {k: bool(v) for k, v in bars.items()}
    g["too_good"] = bool(bm["ann_excess"] > TOO_GOOD["ann_excess"] or spa.p_spa_consistent < TOO_GOOD["spa_p"])
    if g["too_good"]:
        g["verdict"] = "AUDIT"          # prereg §7: no verdict before an integrity audit
    elif all(bars.values()):
        g["verdict"] = "PASS"
    elif 0 < bm["ann_excess"] < 0.02:
        g["verdict"] = "FAIL (underpowered: positive edge below the ≈2 pp/yr detectable size)"
    else:
        g["verdict"] = "FAIL"
    return g


def carve_out(runs: dict) -> dict:
    f = runs[("base", "POOLED", 10.0)]["frame"]
    x = f["ret"] - f["bench"]
    by_m = x.groupby(x.index.to_period("M")).sum()
    tot = float(by_m.sum())
    sel = float(by_m[[pd.Period(m) for m in CARVE_OUT_MONTHS if pd.Period(m) in by_m.index]].sum())
    return {"months": CARVE_OUT_MONTHS, "sum_excess_in_months": sel, "sum_excess_total": tot,
            "share": sel / tot if tot else None}


def row(r: dict, pr) -> dict:
    st, out = r["strategy"], r["out"]
    note = (f"{ID} {r['cfg']} {r['win']} {r['met']['start']}..{r['met']['end']} @{r['bps']:g} bps "
            f"[prereg:{ID}@{pr.sha256[:12]}] [family:{FAMILY}]")
    if r["cfg"] == "lag0_placebo":
        note += " LOOK-AHEAD PLACEBO (uses the share row dated d, published d+1): diagnostic, never a candidate"
    params = {k: v for k, v in st.params.items() if k != "sectors"}
    return R._metrics_row(st.name, params, r["kind"], out["eq"], out["beq"], r["m"], r["bm"], out["res"], r["bps"],
                          UNIVERSE, note)


def clean(x: Any) -> Any:
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, list | tuple):
        return [clean(v) for v in x]
    if isinstance(x, np.generic):
        return x.item()
    if isinstance(x, float) and not math.isfinite(x):
        return None
    return x


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--log", action="store_true")
    a = ap.parse_args(argv)
    pr, commit, rel, rerun = preflight(a.dry_run)
    D = load_all()
    cov = {"prices": [str(D["data"].index[0].date()), str(D["data"].index[-1].date())],
           "first_bar": D["data"].meta.get("first_bar"), "shares": [str(D["shares"].index[0].date()),
                                                                    str(D["shares"].index[-1].date())]}
    if a.dry_run:      # coverage and integrity only, no return statistics
        print(json.dumps(clean({"prereg_commit": commit, "rerun": rerun, "coverage": cov,
                                "integrity": D["integrity"]}), indent=1))
        return 0
    runs = {(c, w, b): run_one(c, w, b, k, D) for c, w, b, k in PLAN}
    gt = gates(runs)
    ic = {w: rank_ic(D, *WIN[w]) for w in WIN}
    co = carve_out(runs)
    logged = []
    for r in runs.values():           # log everything before printing anything
        rr = row(r, pr)
        if rerun:
            rr["kind"] = "rerun"
        logged.append(R.log_trial(rr, returns=r["frame"]))
    n, var_d = R.trial_stats()
    b = runs[("base", "POOLED", 10.0)]
    x = b["frame"]["ret"] - b["frame"]["bench"]
    sk, ku = R.return_moments(x)
    dsr = R.deflated_sharpe(R.sharpe_per_period(x), len(x), n, var_d, sk, ku)
    from alpha_bot.research import runner as RN
    now = datetime.now(UTC).isoformat(timespec="seconds")
    RN.record_run(pr, rel, commit, R.research_dir(), gt["verdict"].split(" ")[0], now)
    per_year = {str(y): float(v) for y, v in ((1 + b["frame"]["ret"]).groupby(b["frame"].index.year).prod()
                                              - (1 + b["frame"]["bench"]).groupby(b["frame"].index.year).prod()
                                              ).items()}
    res = {"id": ID, "family": FAMILY, "prereg": rel, "prereg_sha256": pr.sha256, "prereg_commit": commit,
           "code_commit": RN.head_sha(RN.repo_root_of(PREREG)), "run_at": now, "rerun": rerun,
           "registry_n_after": n, "coverage": cov, "integrity": D["integrity"], "gates": gt,
           "dsr_report_only": dsr, "rank_ic": ic, "carve_out": co, "per_year_excess_base_pooled": per_year,
           "runs": [{"cfg": r["cfg"], "win": r["win"], "bps": r["bps"], "kind": r["kind"], "metrics": r["met"]}
                    for r in runs.values()]}
    out = REPO / "research" / "results" / f"{ID}.json"
    out.write_text(json.dumps(clean(res), indent=1, default=str) + "\n")
    print(json.dumps(clean({"gates": gt, "dsr": dsr, "rank_ic": ic, "carve_out": co, "per_year": per_year}),
                     indent=1, default=str))
    for r in runs.values():
        m = r["met"]
        print(f"{r['cfg']:<13} {r['win']:<8} @{r['bps']:>4g} {r['kind']:<18} CAGR {m['cagr']:.4f} SPY "
              f"{m['bench_cagr']:.4f} exc {m['ann_excess']:+.4f} TE {m['te']:.4f} t {m['t_excess']:+.2f} PSR "
              f"{m['psr_excess']:.3f} ShT {m['sharpe_tbill']:.3f}/{m['bench_sharpe_tbill']:.3f} DD "
              f"{m['max_dd']:.3f}/{m['bench_max_dd']:.3f} TO {m['turnover']:.2f} SL {m['speed_pass']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
