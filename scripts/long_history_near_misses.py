"""LH family: long-history re-tests of three near-miss ideas, pre-registered in
`research/prereg/long-history-near-misses.md`.

    PYTHONPATH=src .venv/bin/python scripts/long_history_near_misses.py --dry-run   # checks + data coverage only
    PYTHONPATH=src .venv/bin/python scripts/long_history_near_misses.py --log       # the one real run

Members: LH-C3 (`round4_macro:B1GrowthTrend` on the Ken French daily market with real-time UNRATE vintages,
1961-1992), LH-TMB (TM-1's vol-scaled top momentum decile on French data, 1927-07..1989-12, plus constituent
turnover cost), LH-GP (OSAP gross-profitability top VW quintile, 1963-07..1989-12, plus constituent turnover cost).
The research runner can't build these, so this script applies its rules itself: prereg + this script committed and
clean, prereg sha256 locked in `research/prereg_runs.csv`, `ALPHA_BOT_RESEARCH_ONLY=1`, every series clipped at
2022-12-31 and any row >= 2023-01-01 refused. Everything is computed first, then logged, then printed. Outputs:
registry rows, `research/results/long-history-near-misses.json` (the write-up `.md` is written by hand from it).
"""
from __future__ import annotations

import argparse
import json
import math
import os
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest import research as R
from alpha_bot.backtest.validation import excess_matrix, spa_test, speed_limit

REPO = Path(__file__).resolve().parents[1]
PREREG = REPO / "research" / "prereg" / "long-history-near-misses.md"
ID, FAMILY = "long-history-near-misses", "lh_near_miss"
LAST = pd.Timestamp("2022-12-31")
HOLDOUT = pd.Timestamp("2023-01-01")
BPS, STRESS_BPS, GATE_BPS = 10.0, 20.0, 10.0
N_MEMBERS = 3
SPA_P = 0.10 / N_MEMBERS
MOM_TURNOVER = 7.3            # x/yr both sides: measured momentum_12_1 DEV turnover (max of 3 rows)
GP_TURNOVER = 2.0             # x/yr both sides: measured A1 quality_core DEV turnover
HIST_COSTS = [("1900-01-01", 100.0), ("1970-01-01", 75.0), ("1997-01-01", 50.0), ("2001-01-01", 37.0)]
WIN = {"C3": ("1961-01-03", "1992-12-31"), "TMB": ("1927-07-01", "1989-12-31"), "GP": ("1963-07-01", "1989-12-31")}
DEV = ("2016-01-01", "2022-12-31")
SQ12 = math.sqrt(12.0)


# ===================================================================== helpers (pure, unit-tested)
def clip_end(x, end=LAST):
    """Rows ≤ `end` (≤ 2022-12-31 enforced)."""
    end = min(pd.Timestamp(end), LAST)
    return x[x.index <= end]


def month_end_index(idx) -> pd.DatetimeIndex:
    return pd.DatetimeIndex(idx).to_period("M").to_timestamp("M")


def monthly_from_daily(r: pd.Series) -> pd.Series:
    """Compound daily decimal returns into calendar-month returns (month-end index)."""
    r = r.dropna()
    m = (1.0 + r).groupby(r.index.to_period("M")).prod() - 1.0
    m.index = m.index.to_timestamp("M")
    return m


def monthly_from_equity(eq: pd.Series) -> pd.Series:
    """Month returns of an equity curve, the first month measured from the curve's first value."""
    eq = eq.dropna()
    me = eq.groupby(eq.index.to_period("M")).last()
    me.index = me.index.to_timestamp("M")
    prev = me.shift(1)
    prev.iloc[0] = eq.iloc[0]
    return me / prev - 1.0


def era_bps(index: pd.DatetimeIndex, schedule=HIST_COSTS) -> pd.Series:
    out = pd.Series(np.nan, index=index, dtype=float)
    for d, b in schedule:
        out[index >= pd.Timestamp(d)] = b
    return out


def tmb_daily(hi: pd.Series, rf: pd.Series, *, target_vol: float = 0.20, vol_window: int = 126,
              bps: float | pd.Series = BPS, internal_turnover: float = MOM_TURNOVER) -> tuple[pd.Series, pd.Series]:
    """TM-1's TM-B analogue (scripts/explore_theme_mom.py::predev), plus constituent turnover cost.
    Returns (daily net returns, held exposure e). `bps` may be a per-day Series (historical costs)."""
    hi = hi.dropna()
    rfd = rf.reindex(hi.index).fillna(0.0)
    vol = hi.rolling(vol_window, min_periods=int(round(0.8 * vol_window))).std() * math.sqrt(252)
    me = hi.groupby(hi.index.to_period("M")).apply(lambda s: s.index[-1])
    e_me = (target_vol / vol.reindex(me.values)).clip(upper=1.0)
    e = e_me.reindex(hi.index.union(e_me.index)).ffill().shift(1).reindex(hi.index)
    b = bps if isinstance(bps, pd.Series) else pd.Series(float(bps), index=hi.index)
    b = b.reindex(hi.index).ffill()
    dly = e * hi + (1 - e) * rfd
    cost = e.diff().abs().fillna(0.0) * b / 1e4 + e * internal_turnover / 252.0 * b / 1e4
    return (dly - cost).dropna(), e


def tmb_turnover(e: pd.Series, start, end, internal_turnover: float = MOM_TURNOVER) -> float:
    """Charged notional per year: |Δe| (rebalance) + e × internal turnover."""
    x = e.loc[start:end].dropna()
    years = len(x) / 252.0
    return float(x.diff().abs().fillna(0.0).sum() / years + internal_turnover * x.mean()) if years > 0 else float("nan")


def mstats(r: pd.Series, b: pd.Series, rf: pd.Series, turnover: float, bps_in: float) -> dict:
    """Monthly metrics vs the benchmark `b` (same months) and T-bills `rf`."""
    r = r.dropna()
    b, rf = b.reindex(r.index), rf.reindex(r.index)
    if b.isna().any() or rf.isna().any():
        raise ValueError("benchmark / T-bill months missing")
    n = len(r)

    def cagr(x):
        return float((1 + x).prod() ** (12.0 / len(x)) - 1)

    def mdd(x):
        eq = pd.concat([pd.Series([1.0]), (1 + x).cumprod().reset_index(drop=True)])
        return float((eq / eq.cummax() - 1).min())

    def sh(x):
        return float(x.mean() / x.std() * SQ12) if x.std() > 0 else float("nan")

    ex = r - b
    sk, ku = R.return_moments(ex)
    te = float(ex.std() * SQ12)
    pre = (float(ex.mean() * 12) + turnover * bps_in / 1e4) / te if te > 0 else 0.0
    sl = speed_limit(turnover, GATE_BPS, te, pre, basis="excess")
    thirds = [float(c.mean() * 12) for c in np.array_split(ex, 3)]
    return {"n_months": n, "start": str(r.index[0].date()), "end": str(r.index[-1].date()),
            "cagr": cagr(r), "bench_cagr": cagr(b), "excess_cagr": cagr(r) - cagr(b),
            "ann_excess": float(ex.mean() * 12), "te": te, "ir": sh(ex), "t_excess": sh(ex) / SQ12 * math.sqrt(n),
            "sharpe": sh(r), "bench_sharpe": sh(b), "sharpe_tbill": sh(r - rf), "bench_sharpe_tbill": sh(b - rf),
            "vol": float(r.std() * SQ12), "max_dd": mdd(r), "bench_max_dd": mdd(b),
            "psr_excess": R.probabilistic_sharpe(R.sharpe_per_period(ex), n, sk, ku),
            "turnover": turnover, "speed_cost": sl.cost_sharpe, "speed_limit": sl.limit, "speed_pass": bool(sl.passes),
            "thirds_excess": thirds, "skew": float(r.skew()), "kurt": float(r.kurt() + 3)}


# ===================================================================== preflight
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
def french_daily(name: str) -> pd.DataFrame:
    from alpha_bot.data import deephist as dh
    c = dh._Cache(None, None, print)
    return clip_end(dh.parse_french_daily(c.get(f"french_{name}", lambda d: d.french(name))) / 100.0)


def load_all() -> dict:
    from alpha_bot.backtest import academic as A
    from alpha_bot.data import deephist as dh
    from alpha_bot.data.alfred import load_vintages

    d = dh.load_deep_history("2022-12-31")
    mon = d["monthly"]
    mkt_m = clip_end(mon["EQUITY"].dropna())
    rf_m = clip_end(dh.tbill_monthly(mon["CASH"], d.get("rf_french")).dropna())
    rf_m.index = month_end_index(rf_m.index)
    mkt_m.index = month_end_index(mkt_m.index)
    panels = dh.equity_panels(d["daily_equity"], d["cash_daily"], start="1954-01-04", end="1992-12-31")
    vint = load_vintages("UNRATE")
    panels.meta = {**panels.meta, "calendar": panels.index, "alfred": {"UNRATE": vint}}
    mom = french_daily("10_Portfolios_Prior_12_2_Daily")
    assert mom.columns[-1] == "Hi PRIOR", mom.columns
    ffd = french_daily("F-F_Research_Data_Factors_daily")
    gp = {}
    for label, kind, port in (("GP-q5-vw", "quintiles_vw", "05"), ("GP-d10-vw", "deciles_vw", "10"),
                              ("GP-q5-liq", "liq_me_gt_nyse20", "05")):
        s = A.load_osap_port(kind, ["GP"], port)["GP"].dropna()
        s.index = month_end_index(s.index)
        gp[label] = clip_end(s)
    return {"mkt_m": mkt_m, "rf_m": rf_m, "panels": panels, "hi": mom["Hi PRIOR"], "rf_d": ffd["RF"], "gp": gp,
            "unrate_first_release": str(pd.DatetimeIndex(vint["realtime_start"]).min().date())
            if "realtime_start" in getattr(vint, "columns", []) else None}


# ===================================================================== members
def run_c3(D: dict, label: str, params: dict, bps: float, kind: str, strategy_cls=None) -> dict:
    from alpha_bot.research import runner as RN
    from alpha_bot.strategies.round4_macro import B1GrowthTrend
    cls = strategy_cls or B1GrowthTrend
    st = cls(**params)
    a, b = WIN["C3"]
    _, res, beq = RN.evaluate_window(st, D["panels"], pd.Timestamp(a), pd.Timestamp(b), bps)
    r, bm = monthly_from_equity(res.equity), monthly_from_equity(beq)
    m = mstats(r, bm, D["rf_m"], float(res.annual_turnover), bps)
    return {"member": "C3", "label": label, "strategy": f"deephist|{st.name}", "params": dict(st.params),
            "kind": kind, "bps": bps, "r": r, "b": bm, "m": m,
            "universe": "ken_french_daily_mkt+fred_dtb3+alfred_UNRATE"}


def run_tmb(D: dict, label: str, target_vol: float, vol_window: int, bps, kind: str, window=None) -> dict:
    a, b = window or WIN["TMB"]
    dly, e = tmb_daily(D["hi"], D["rf_d"], target_vol=target_vol, vol_window=vol_window, bps=bps)
    r = monthly_from_daily(dly).loc[a:b]
    bps_num = float(bps.loc[a:b].mean()) if isinstance(bps, pd.Series) else float(bps)
    m = mstats(r, D["mkt_m"], D["rf_m"], tmb_turnover(e, a, b), bps_num)
    params = {"target_vol": target_vol, "vol_window": vol_window, "internal_turnover": MOM_TURNOVER,
              "source": "French 10_Portfolios_Prior_12_2_Daily Hi PRIOR (VW)",
              "cost": "historical SCV-1 schedule" if isinstance(bps, pd.Series) else f"{bps:g} bps"}
    return {"member": "TMB", "label": label, "strategy": "mom_decile_volscaled_french", "params": params,
            "kind": kind, "bps": bps_num, "r": r, "b": D["mkt_m"].reindex(r.index), "m": m,
            "universe": "Ken French momentum deciles (CRSP), daily→monthly"}


def run_gp(D: dict, label: str, bps, kind: str, window=None) -> dict:
    a, b = window or WIN["GP"]
    g = D["gp"][label].loc[a:b]
    bp = era_bps(g.index) if isinstance(bps, str) else pd.Series(float(bps), index=g.index)
    r = g - GP_TURNOVER * bp / 1e4 / 12.0
    m = mstats(r, D["mkt_m"], D["rf_m"], GP_TURNOVER, float(bp.mean()))
    params = {"osap": label, "internal_turnover": GP_TURNOVER, "release": "2026.10",
              "cost": "historical SCV-1 schedule" if isinstance(bps, str) else f"{float(bps):g} bps"}
    return {"member": "GP", "label": label, "strategy": f"osap_{label}", "params": params, "kind": kind,
            "bps": float(bp.mean()), "r": r, "b": D["mkt_m"].reindex(r.index), "m": m,
            "universe": "OSAP 2026.10 PredictorAltPorts (CRSP/Compustat), monthly"}


def all_runs(D: dict) -> list[dict]:
    from alpha_bot.strategies.library import SpyVolTarget
    from alpha_bot.strategies.round4_macro import B1GrowthTrend
    base = dict(B1GrowthTrend.default_params)
    runs = [run_c3(D, "main", base, BPS, "robustness_deephist")]
    for p, vals in (("ue_window", (9, 15)), ("sma_months", (8, 12))):
        for v in vals:
            runs.append(run_c3(D, f"{p}={v}", {**base, p: v}, BPS, "robustness_deephist"))
    runs.append(run_c3(D, "main@20", base, STRESS_BPS, "stress"))
    runs.append(run_c3(D, "main@hist100", base, 100.0, "stress"))
    for bps in (BPS, STRESS_BPS):
        c = run_c3(D, f"B1 comparator@{bps:g}", {"cash_symbol": "CASH"}, bps, "rerun", strategy_cls=SpyVolTarget)
        c["role"] = "comparator"
        runs.append(c)
    runs.append(run_tmb(D, "main", 0.20, 126, BPS, "robustness_deephist"))
    for lab, tv, vw in (("target_vol=0.15", 0.15, 126), ("target_vol=0.25", 0.25, 126),
                        ("vol_window=95", 0.20, 95), ("vol_window=158", 0.20, 158)):
        runs.append(run_tmb(D, lab, tv, vw, BPS, "robustness_deephist"))
    runs.append(run_tmb(D, "main@20", 0.20, 126, STRESS_BPS, "stress"))
    runs.append(run_tmb(D, "main@hist", 0.20, 126, era_bps(D["hi"].index), "stress"))
    runs.append(run_tmb(D, "main DEV analogue", 0.20, 126, BPS, "robustness_deephist", window=DEV))
    runs.append(run_gp(D, "GP-q5-vw", BPS, "robustness_osap"))
    runs.append(run_gp(D, "GP-d10-vw", BPS, "robustness_osap"))
    runs.append(run_gp(D, "GP-q5-liq", BPS, "robustness_osap"))
    x = run_gp(D, "GP-q5-vw", STRESS_BPS, "stress")
    x["label"] = "main@20"
    runs.append(x)
    x = run_gp(D, "GP-q5-vw", "hist", "stress")
    x["label"] = "main@hist"
    runs.append(x)
    x = run_gp(D, "GP-q5-vw", BPS, "robustness_osap", window=DEV)
    x["label"] = "main DEV analogue"
    runs.append(x)
    for r in runs:
        r.setdefault("role", "main" if r["label"] in ("main", "GP-q5-vw") else
                     ("neighbour" if r["kind"] != "stress" and "DEV" not in r["label"] else "report"))
        if r["r"].index.max() >= HOLDOUT:
            raise RuntimeError("a run produced rows inside the holdout")
    return runs


# ===================================================================== gates
def frame(run: dict) -> pd.DataFrame:
    return pd.DataFrame({"ret": run["r"], "bench": run["b"]}).dropna()


def gates(runs: list[dict]) -> dict:
    out = {}
    for mem in ("C3", "TMB", "GP"):
        fam = {r["label"]: frame(r) for r in runs if r["member"] == mem and r["role"] in ("main", "neighbour")}
        s = spa_test(excess_matrix(fam), n_boot=2000, seed=0)
        sv = spa_test(excess_matrix(fam, "vol_matched"), n_boot=2000, seed=0, mode="vol_matched")
        main = next(r for r in runs if r["member"] == mem and r["role"] == "main")
        s20 = next(r for r in runs if r["member"] == mem and r["label"] == "main@20")
        neigh = [r for r in runs if r["member"] == mem and r["role"] == "neighbour"]
        m = main["m"]
        bars = {
            "spa_p<=0.0333": (s.p_spa_consistent, s.p_spa_consistent <= SPA_P),
            "cagr>mkt": (f"{m['cagr']:.4f} vs {m['bench_cagr']:.4f}", m["cagr"] > m["bench_cagr"]),
            "|maxdd|<=|mkt|": (f"{m['max_dd']:.4f} vs {m['bench_max_dd']:.4f}",
                               abs(m["max_dd"]) <= abs(m["bench_max_dd"])),
            "speed_limit@10": (f"cost {m['speed_cost']:.3f} vs limit {m['speed_limit']:.3f}", m["speed_pass"]),
            "sharpe_tbill@20>mkt": (f"{s20['m']['sharpe_tbill']:.3f} vs {s20['m']['bench_sharpe_tbill']:.3f}",
                                    s20["m"]["sharpe_tbill"] > s20["m"]["bench_sharpe_tbill"]),
            "psr_excess>=0.80": (round(m["psr_excess"], 4), m["psr_excess"] >= 0.80),
            "thirds>=2": (m["thirds_excess"], sum(t > 0 for t in m["thirds_excess"]) >= 2),
        }
        if neigh:
            bars["neighbours_psr>=0.70"] = ({r["label"]: round(r["m"]["psr_excess"], 3) for r in neigh},
                                            all(r["m"]["psr_excess"] >= 0.70 for r in neigh))
        out[mem] = {"spa_p": s.p_spa_consistent, "spa_p_volmatched": sv.p_spa_consistent, "spa_members": sorted(fam),
                    "spa_best": s.best, "spa_n_obs": s.n_obs, "spa_block": s.block_length,
                    "bars": {k: {"value": v, "ok": bool(ok)} for k, (v, ok) in bars.items()},
                    "verdict": "PASS" if all(ok for _, ok in bars.values()) else "FAIL"}
    # joint family SPA on common months (report only)
    fam = {f"{r['member']}:{r['label']}": frame(r) for r in runs if r["role"] in ("main", "neighbour")}
    xm = excess_matrix(fam).dropna()
    xm = xm.loc["1963-07-01":"1989-12-31"]
    j = spa_test(xm, n_boot=2000, seed=0)
    out["joint"] = {"p": j.p_spa_consistent, "best": j.best, "n_obs": j.n_obs, "start": str(xm.index[0].date()),
                    "end": str(xm.index[-1].date()), "members": list(xm.columns)}
    return out


# ===================================================================== logging
def row(run: dict, pr) -> dict:
    m = run["m"]
    note = (f"{ID} {run['member']} {run['label']} {m['start'][:7]}..{m['end'][:7]} @{run['bps']:g} bps (monthly; "
            f"bench = Ken French market) [prereg:{ID}@{pr.sha256[:12]}] [family:{FAMILY}]")
    return {"strategy": run["strategy"], "params": run["params"], "kind": run["kind"], "period_start": m["start"],
            "period_end": m["end"], "n_obs": m["n_months"], "sharpe": round(m["sharpe"], 4),
            "cagr": round(m["cagr"], 5), "total_return": round(float((1 + run["r"]).prod() - 1), 5),
            "volatility": round(m["vol"], 5), "max_drawdown": round(m["max_dd"], 5),
            "bench_sharpe": round(m["bench_sharpe"], 4), "bench_cagr": round(m["bench_cagr"], 5),
            "annual_turnover": round(m["turnover"], 3), "skew": round(m["skew"], 4), "kurtosis": round(m["kurt"], 4),
            "slippage_bps": round(run["bps"], 2), "universe": run["universe"], "notes": note,
            "sharpe_excess": round(m["sharpe_tbill"], 4)}


def dsr_report(runs: list[dict]) -> dict:
    n, var_d = R.trial_stats()
    out = {"n_trials": n, "sr_var_monthly": var_d * 21}
    for r in runs:
        if r["role"] == "main":
            x = r["r"]
            sk, ku = R.return_moments(x)
            out[f"{r['member']}"] = R.deflated_sharpe(R.sharpe_per_period(x - r["b"]), len(x), n, var_d * 21, sk, ku)
    return out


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
    if a.dry_run:   # coverage only, no returns statistics
        print(json.dumps({"prereg_commit": commit, "rerun": rerun, "panels": [str(D["panels"].index[0].date()),
                          str(D["panels"].index[-1].date())], "hi": [str(D["hi"].index[0].date()),
                          str(D["hi"].index[-1].date())], "gp": {k: [str(v.index[0].date()), str(v.index[-1].date())]
                                                                  for k, v in D["gp"].items()},
                          "mkt_m": [str(D["mkt_m"].index[0].date()), str(D["mkt_m"].index[-1].date())]}, indent=1))
        return 0
    runs = all_runs(D)
    gt = gates(runs)
    rows = []
    for r in runs:                         # log everything before printing anything
        kind = "rerun" if rerun else r["kind"]
        rr = row(r, pr)
        rr["kind"] = kind
        rows.append(R.log_trial(rr, returns=frame(r)))
    dsr = dsr_report(runs)
    fam_verdict = {k: v["verdict"] for k, v in gt.items() if k != "joint"}
    now = datetime.now(UTC).isoformat(timespec="seconds")
    from alpha_bot.research import runner as RN
    verdict = "PASS" if any(v == "PASS" for v in fam_verdict.values()) else "FAIL"
    RN.record_run(pr, rel, commit, R.research_dir(), verdict, now)
    res = {"id": ID, "family": FAMILY, "prereg": rel, "prereg_sha256": pr.sha256, "prereg_commit": commit,
           "code_commit": RN.head_sha(RN.repo_root_of(PREREG)), "run_at": now, "rerun": rerun,
           "registry_n_after": R.trial_stats()[0], "verdicts": fam_verdict, "gates": gt, "dsr_report": dsr,
           "runs": [{k: v for k, v in r.items() if k not in ("r", "b")} for r in runs],
           "per_year_excess": {f"{r['member']}:{r['label']}": {str(y): float(v) for y, v in
                               ((1 + r["r"]).groupby(r["r"].index.year).prod()
                                - (1 + r["b"]).groupby(r["b"].index.year).prod()).items()}
                               for r in runs if r["role"] == "main"}}
    out = REPO / "research" / "results" / f"{ID}.json"
    out.write_text(json.dumps(clean(res), indent=1, default=str) + "\n")
    print(json.dumps(clean({"verdicts": fam_verdict, "gates": gt, "dsr": dsr}), indent=1, default=str))
    for r in runs:
        m = r["m"]
        print(f"{r['member']:<4} {r['label']:<22} {r['kind']:<20} {m['start'][:7]}..{m['end'][:7]} "
              f"CAGR {m['cagr']:.4f} mkt {m['bench_cagr']:.4f} exc {m['ann_excess']:+.4f} t {m['t_excess']:.2f} "
              f"ShT {m['sharpe_tbill']:.3f}/{m['bench_sharpe_tbill']:.3f} DD {m['max_dd']:.3f}/{m['bench_max_dd']:.3f} "
              f"TO {m['turnover']:.2f} PSR {m['psr_excess']:.3f} SL {m['speed_pass']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
