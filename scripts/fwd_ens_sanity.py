"""FWD-ENS DEV sanity run (prereg `research/prereg/fwd_ens_2026-12.md` §8): an implementation check, NOT evidence.

    PYTHONPATH=src:scripts .venv/bin/python scripts/fwd_ens_sanity.py --log

Builds the forward-exam calibration panel (`round7_growth.growth_data`, end 2022-12-31, holdout lock asserted), then on
DEV 2016-01-04 → 2022-12-30 at 10 bps (the backtest call of `superbot_2026_11.Weights` / `one`): (i) B1, core and
growth reproduce their registry DEV @10 bps Sharpe (0.7452, 0.8745, 0.7183) to ±0.001; (ii) the ensemble's weights are
finite, ≥ 0, Σ ≤ 1, gross ≤ 2.5, fractions exactly 1/3 at every month-end reset; (iii) with one share = 1 the ensemble's
rows equal that component's on its decision dates; (iv) the ensemble's daily returns track the month-end-rebalanced 1/3
mix of the three components' daily returns within 2.0 pp/yr; (v) the run completes. Logs one `exploration` row
(ensemble) and three `rerun` rows (components); prints a JSON summary vs SPY. Run once.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import superbot_2026_11 as SB
from round7_growth import growth_data

from alpha_bot.backtest import research as R
from alpha_bot.data.longhist import CASH
from alpha_bot.research import runner as RN
from alpha_bot.strategies.fwd_ens import COMPONENTS, ExamEnsemble, component_symbols, drifting_fractions
from alpha_bot.strategies.library import month_end_decisions

REPO = Path(__file__).resolve().parents[1]
ID = "fwd_ens_2026-12"
BPS = 10.0
EXPECTED_SHARPE = {"b1": 0.7452, "core": 0.8745, "growth": 0.7183}
LABEL = {"b1": "B1", "core": "R4-1 core", "growth": "R7-1 growth"}
TE_MAX = 0.02


def _clean() -> None:
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "src", "scripts", "research/prereg"], cwd=REPO,
                           capture_output=True, text=True, check=True).stdout.strip()
    if dirty:
        raise SystemExit(f"refusing: commit code and prereg first:\n{dirty}")


def mix_returns(comp: dict[str, pd.Series], resets: pd.DatetimeIndex) -> pd.Series:
    """Daily return of a book holding the components at 1/3 each, drifting, reset at `resets` (closes)."""
    r = pd.DataFrame(comp).fillna(0.0)
    shares = pd.Series(1.0 / len(comp), index=r.columns)
    frac = drifting_fractions(r, shares, r.index[0], resets)
    return (frac.shift(1) * r).sum(axis=1).iloc[1:]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="store_true", help="log the four registry rows (the one real run)")
    a = ap.parse_args()
    _clean()
    R.use_prereg(ID)
    psha = hashlib.sha256(R.prereg_path(ID).read_bytes()).hexdigest()
    end = SB.DEV[1]
    d, _ = growth_data(end)
    RN.assert_pre_holdout(d, "fwd_ens sanity data ≤ 2022-12-31")
    out: dict = {"prereg_sha256": psha}
    checks: dict[str, bool] = {}

    wobjs: dict[str, SB.Weights] = {}
    for k in COMPONENTS:
        strat = COMPONENTS[k][0](cash_symbol=CASH)
        sub = d.select(component_symbols(k, strat, CASH))
        wobjs[k] = SB.Weights(strat, sub, end)
    ens = ExamEnsemble(cash_symbol=CASH)
    we = SB.Weights(ens, d, end)
    w, L = we.w, ens.last

    # (ii) weights and fractions
    live = w.index >= L["live_from"]
    checks["weights_finite_nonneg_sum_le_1_gross_le_2_5"] = bool(
        np.isfinite(w.to_numpy()).all() and (w.to_numpy() >= 0).all() and (w.sum(axis=1) <= 1 + 1e-12).all()
        and (L["gross"] <= 2.5 + 1e-9).all())
    fr = L["fractions"]
    checks["fractions_one_third_at_resets"] = bool(
        len(L["resets"]) > 0 and np.allclose(fr.loc[L["resets"]].to_numpy(), 1 / 3, atol=1e-15)
        and np.allclose(fr.loc[live].sum(axis=1), 1.0, atol=1e-12))

    # (iii) single-share identity on each component's own decision dates
    ident = {}
    for k in COMPONENTS:
        one = ExamEnsemble(cash_symbol=CASH, shares={j: float(j == k) for j in COMPONENTS})
        w1 = one.weights(we.d)
        wc = wobjs[k].w.reindex(columns=w1.columns, fill_value=0.0)
        dec = pd.DatetimeIndex(wobjs[k].reb).intersection(w1.index)
        dec = dec[dec >= one.last["live_from"]]
        ident[k] = bool(len(dec) > 0 and np.allclose(w1.loc[dec].to_numpy(), wc.loc[dec].to_numpy(), atol=1e-12))
    checks["single_share_identity"] = all(ident.values())
    out["single_share_identity"] = ident

    # backtests: components (rerun) and ensemble (exploration)
    runs = {}
    for k, wobj in wobjs.items():
        run = SB.one(LABEL[k], "main", wobj, "DEV", BPS, psha, True, "excess")
        run.row = {**run.row, "kind": "rerun",
                   "notes": f"{ID} {LABEL[k]} DEV sanity @{BPS:g} bps, identical registered spec "
                            f"[prereg:{ID}@{psha[:12]}] [family:fwd_ens]"}
        runs[k] = run
    run = SB.one("FWD-ENS", "main", we, "DEV", BPS, psha, False, "excess")
    run.row = {**run.row, "kind": "exploration",
               "notes": f"{ID} FWD-ENS DEV sanity @{BPS:g} bps (implementation check, not evidence) "
                        f"[prereg:{ID}@{psha[:12]}] [family:fwd_ens]"}
    runs["ens"] = run

    # (i) components reproduce the registry
    got = {k: float(runs[k].row["sharpe"]) for k in COMPONENTS}
    out["component_sharpe_vs_registry"] = {k: [got[k], EXPECTED_SHARPE[k]] for k in COMPONENTS}
    checks["components_reproduce_registry"] = all(abs(got[k] - EXPECTED_SHARPE[k]) <= 1e-3 for k in COMPONENTS)

    # (iv) tracking vs the 1/3 mix of the components' own DEV returns
    comp_r = {k: runs[k].eq.pct_change() for k in COMPONENTS}
    idx = runs["ens"].eq.index
    me = month_end_decisions(we.d)
    mix = mix_returns({k: s.reindex(idx) for k, s in comp_r.items()}, me[(me >= idx[0]) & (me <= idx[-1])])
    re = runs["ens"].eq.pct_change().reindex(mix.index)
    te = float((re - mix).std() * math.sqrt(252))
    out["tracking_error_vs_third_mix"] = te
    out["mean_daily_gap_vs_third_mix_ann"] = float((re - mix).mean() * 252)
    checks["tracks_third_mix_within_2pp"] = te <= TE_MAX

    rc = R.resolve_rf("auto", we.d, idx)

    def stats(eq: pd.Series) -> dict:
        r = eq.pct_change().dropna()
        x = r - rc.reindex(r.index).fillna(0.0)
        yrs = len(r) / 252
        return {"cagr": float((eq.iloc[-1] / eq.iloc[0]) ** (1 / yrs) - 1),
                "sharpe_xtbill": float(x.mean() / x.std() * math.sqrt(252)),
                "vol": float(r.std() * math.sqrt(252)), "max_drawdown": float((eq / eq.cummax() - 1).min()),
                "years": {int(y): float(v) for y, v in SB.yearly(eq).items()}}

    for k, rn in runs.items():
        out[LABEL.get(k, "FWD-ENS")] = {"registry_sharpe": float(rn.row["sharpe"]), **stats(rn.eq)}
    out["SPY"] = stats(runs["ens"].beq)
    out["FWD-ENS"]["mean_gross"] = float(L["gross"].loc[idx[0]:idx[-1]].mean())
    fund_cols = [c for c in run.res.weights.columns if c in {"UPRO", "EFO", "TYD", "TMF", "UGL"}]
    out["FWD-ENS"]["mean_fund_weight"] = float(run.res.weights[fund_cols].sum(axis=1).mean())
    out["FWD-ENS"]["annual_turnover"] = float(run.res.annual_turnover)
    out["FWD-ENS"]["fraction_range"] = {k: [float(fr[k].loc[idx[0]:].min()), float(fr[k].loc[idx[0]:].max())]
                                        for k in fr.columns}
    rets = pd.DataFrame({LABEL[k]: comp_r[k] for k in COMPONENTS} | {"FWD-ENS": re}).dropna()
    out["daily_corr"] = rets.corr().round(3).to_dict()
    out["period"] = [str(idx[0].date()), str(idx[-1].date())]
    out["checks"] = checks
    ok = all(checks.values())
    if a.log and ok:
        for rn in runs.values():
            R.log_trial(dict(rn.row), returns=rn.frame, prereg=ID)
        out["registry_n_after"] = R.trial_stats()[0]
    out["logged"] = bool(a.log and ok)
    print(json.dumps(out, indent=1, default=lambda x: float(x) if isinstance(x, np.floating) else str(x)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
