"""FWD-MF DEV sanity run (prereg `research/prereg/fwd_mf_2026-12.md` §8): an implementation check, NOT evidence.

    PYTHONPATH=src:scripts .venv/bin/python scripts/fwd_mf_sanity.py --log

Builds the SB-3 research panel exactly as `scripts/superbot_2026_11.py` (`sb_data`, end 2022-12-31, holdout lock)
plus DBMF's Yahoo total-return bars, then on DEV 2016-01-04 → 2022-12-30 at 10 bps: (i) SB-3 must reproduce its
registry row (Sharpe 0.7512, CAGR 11.91%, max DD −27.88%) to ±0.001; (ii) the twin's weights must be finite, ≥ 0,
Σ ≤ 1, with no DBMF and SB-3's weights before DBMF's first bar; (iii) the run completes. Logs one `exploration` row
(twin) and one `rerun` row (SB-3); prints a JSON summary vs SPY. Run once.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import superbot_2026_11 as SB

from alpha_bot.backtest import research as R
from alpha_bot.data.levered import load_fund_bars
from alpha_bot.research import runner as RN
from alpha_bot.strategies.fwd_mf import SuperbotGrowthMF
from alpha_bot.strategies.superbot import SuperbotGrowth

REPO = Path(__file__).resolve().parents[1]
ID = "fwd_mf_2026-12"
MF = "DBMF"
BPS = 10.0
EXPECTED = {"sharpe": 0.7512, "cagr": 0.11912, "max_drawdown": -0.27884}


def _clean() -> None:
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "src", "scripts", "research/prereg"], cwd=REPO,
                           capture_output=True, text=True, check=True).stdout.strip()
    if dirty:
        raise SystemExit(f"refusing: commit code and prereg first:\n{dirty}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="store_true", help="log the two registry rows (the one real run)")
    a = ap.parse_args()
    _clean()
    R.use_prereg(ID)
    sha = R.prereg_path(ID)
    import hashlib
    psha = hashlib.sha256(sha.read_bytes()).hexdigest()
    end = SB.DEV[1]
    d = SB.sb_data(end)
    mf_bars = load_fund_bars([MF], end=end)[MF]
    d = SB.add_symbol(d, MF, mf_bars)
    d.meta = {**d.meta, "calendar": d.index}
    RN.assert_pre_holdout(d, "fwd_mf sanity data ≤ 2022-12-31")
    first_mf = d.close[MF].first_valid_index()
    d_sb3 = d.select([s for s in d.symbols if s != MF])
    d_sb3.meta = d.meta

    out: dict = {"prereg_sha256": psha, "dbmf_first_bar": str(first_mf.date())}
    sb3 = SB.Weights(SuperbotGrowth(gold_share=0.2), d_sb3, end)
    tw = SB.Weights(SuperbotGrowthMF(), d, end)
    w, ws = tw.w, sb3.w.reindex(columns=tw.w.columns, fill_value=0.0)
    before = w.index < first_mf
    checks = {
        "weights_finite_nonneg_sum_le_1": bool(np.isfinite(w.to_numpy()).all() and (w.to_numpy() >= -1e-12).all()
                                               and (w.sum(axis=1) <= 1 + 1e-9).all()),
        "equals_sb3_before_dbmf": bool(np.allclose(w.loc[before].to_numpy(), ws.loc[before].to_numpy(),
                                                   atol=1e-12) and (w.loc[before, MF] == 0).all()),
    }
    runs = {}
    for label, wobj, kind in (("SB-3", sb3, "rerun"), ("FWD-MF", tw, "exploration")):
        run = SB.one(label, "main", wobj, "DEV", BPS, psha, False, "excess")
        run.row = {**run.row, "kind": kind,
                   "notes": f"{ID} {label} DEV sanity @{BPS:g} bps (implementation check, not evidence) "
                            f"[prereg:{ID}@{psha[:12]}] [family:fwd_mf]"}
        runs[label] = run
    m3 = runs["SB-3"].row
    checks["sb3_reproduces_registry"] = bool(all(abs(float(m3[k]) - v) <= 1e-3 for k, v in EXPECTED.items()))
    for label, run in runs.items():
        m, b = run.metrics, run.bench
        out[label] = {"sharpe": m["sharpe"], "sharpe_tbill": m["sharpe_tbill"], "cagr": m["cagr"],
                      "max_drawdown": m["max_drawdown"], "mean_L": m.get("mean_L"),
                      "share_days_at_cap": m.get("share_days_at_cap"),
                      "years": m["years"], "period": [str(run.eq.index[0].date()), str(run.eq.index[-1].date())]}
        out["SPY"] = {"sharpe": b["sharpe"], "sharpe_tbill": b["sharpe_tbill"], "cagr": b["cagr"],
                      "max_drawdown": b["max_drawdown"], "years": b["years"]}
    sub = slice(first_mf, end)
    for label, run in runs.items():
        eq = run.eq.loc[sub]
        yrs = len(eq) / 252
        out[label]["dbmf_era"] = {"cagr": float((eq.iloc[-1] / eq.iloc[0]) ** (1 / yrs) - 1),
                                  "max_drawdown": float((eq / eq.cummax() - 1).min())}
    beq = runs["SB-3"].beq.loc[sub]
    out["SPY"]["dbmf_era"] = {"cagr": float((beq.iloc[-1] / beq.iloc[0]) ** (1 / (len(beq) / 252)) - 1),
                              "max_drawdown": float((beq / beq.cummax() - 1).min())}
    out["mean_dbmf_weight_dbmf_era"] = float(runs["FWD-MF"].res.weights[MF].loc[sub].mean())
    out["checks"] = checks
    ok = all(checks.values())
    if a.log and ok:
        for run in runs.values():
            run.logged = R.log_trial(dict(run.row), returns=run.frame, prereg=ID)
        out["registry_n_after"] = R.trial_stats()[0]
    out["logged"] = bool(a.log and ok)
    print(json.dumps(out, indent=1, default=lambda x: float(x) if isinstance(x, (np.floating, pd.Timestamp))
                     else str(x)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
