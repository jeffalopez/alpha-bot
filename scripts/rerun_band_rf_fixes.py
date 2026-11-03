"""Deterministic reruns after the two research-tool fixes of 2026-11-02 (ISSUES.md → Known Bugs, fixed;
detail in docs/history/done-2026-11.md). Not new trials: every logged row is `kind="rerun"` of an identical spec.

    PYTHONPATH=src .venv/bin/python scripts/rerun_band_rf_fixes.py [--log]

1. **EW-universe band** (`backtest.research.resolve_band`): `ew_universe_v2` now trades with a band of
   0.25 × its smallest held weight (≈ 0.0005 on the top 500) instead of 0.002. Re-runs every registered use of the
   comparator: ni-quarterly (runner, top 500, 2016-03-31, 10/5/20 bps; bars B1/B2 re-checked against the logged
   main run), FR-X4(b) (`explore_geo_leadlag`, v2 + dq1 + haircut, 2016-03-31, 5/10 bps) and the two descriptive,
   unlogged comparators (E-PEAD8K top 500 + haircut from 2016-04-06; EAP-8K v2 + dq1 + haircut from 2016-01-04).
   Each is first re-run with the old 0.002 band and must reproduce the registered numbers.
2. **DEEPHIST T-bills** (`deephist.tbill_monthly`): French RF before 1954-02. Re-runs the DEEPHIST window of
   r31-oos (1928–1960, bar: sharpe_tbill > market's) and halloween-postpub (1928–1969, report only).

Without `--log` nothing is written. Never touches the holdout (every loader is DEV/≤ 2022 clipped).
"""
from __future__ import annotations

import argparse
import json
import sys
from contextlib import contextmanager
from pathlib import Path

from alpha_bot.backtest import research as R
from alpha_bot.backtest.delisting import apply_delisting_haircut
from alpha_bot.research import prereg as P
from alpha_bot.research import runner as RR
from alpha_bot.strategies.explore_geo import EqualWeightUniverse

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
NOTE = "band/rf fix rerun 2026-11-02 (scripts/rerun_band_rf_fixes.py; ISSUES Known Bugs, fixed); not a trial"


@contextmanager
def old_band():
    """`resolve_band` as before the fix (a fixed 0.002), to prove the reruns reproduce the registered rows."""
    orig = R.resolve_band
    R.resolve_band = lambda strategy, w, band=None: R.DEFAULT_BAND if band is None else float(band)
    try:
        yield
    finally:
        R.resolve_band = orig


def _m(run) -> dict:
    return {"sharpe": round(run.metrics.sharpe, 4), "cagr": round(run.metrics.cagr, 5),
            "sharpe_excess": round(float(run.metrics.sharpe_excess), 4), "max_dd": round(run.metrics.max_drawdown, 5),
            "start": str(run.equity.index[0].date())}


# ===================================================================== 1. EW comparator
def ni_quarterly(log: bool) -> dict:
    path = ROOT / "research/prereg/ni-quarterly.md"
    pr = P.parse(path)
    rn = RR.Runner(path, log=lambda m: None)
    rn._specs = lambda pr, w: [(c.label, "comparator", RR.load_class(c.strategy), c.params)
                               for c in pr.comparators if c.label == "ew"]
    with old_band():
        before = {r.bps: dict(r.metrics) for r in rn.execute(pr, rerun=True)}
    runs = rn.execute(pr, rerun=True)
    res = json.loads((ROOT / "research/results/ni-quarterly.json").read_text())
    main = {r["bps"]: r["metrics"] for r in res["runs"] if r["label"] == "main"}
    out = {}
    for run in runs:
        b, m = before[run.bps], run.metrics
        out[run.bps] = {"old": {k: round(b[k], 5) for k in ("sharpe", "sharpe_tbill", "cagr")},
                        "new": {k: round(m[k], 5) for k in ("sharpe", "sharpe_tbill", "cagr", "max_drawdown")},
                        "main": {k: round(main[run.bps][k], 5) for k in ("sharpe_tbill", "cagr")}}
        if run.bps == 10.0:
            out["B1_sharpe_tbill_gt_ew"] = main[10.0]["sharpe_tbill"] > m["sharpe_tbill"]
            out["B2_cagr_gt_ew"] = main[10.0]["cagr"] > m["cagr"]
        if log:
            run.row["notes"] = f"{run.row['notes']} | {NOTE}; band = resolve_band (0.25 x smallest 1/N)"
            run.logged = R.log_trial(dict(run.row), None, returns=run.frame)
            out[run.bps]["returns_hash"] = run.logged["returns_hash"]
    return out


def _ew(panels, uni, starts_bps, kind_of, notes, log) -> dict:
    out = {}
    for start, bps in starts_bps:
        with old_band():
            b = R.run_dev(EqualWeightUniverse(), panels, slippage_bps=bps, max_weight=0.10, start=start, log=False)
        n = R.run_dev(EqualWeightUniverse(), panels, slippage_bps=bps, max_weight=0.10, start=start, log=log,
                      kind="rerun", universe=uni, notes=f"{notes} (original kind={kind_of(bps)}) | {NOTE}")
        out[bps] = {"old": _m(b), "new": _m(n)}
        if log and n.trial:
            out[bps]["returns_hash"] = n.trial["returns_hash"]
    return out


def geo_v2(log: bool, bps: tuple[float, ...] = (5.0, 10.0)) -> dict:
    from alpha_bot.data.universe import load_universe

    ud = load_universe(500, tag="v2", fixes="dq1")
    p, _ = R.clip_to_dev(ud.panels)
    p.meta = {**p.meta, "calendar": p.index}
    p, _ = apply_delisting_haircut(p, ud.raw_close.loc[: p.index[-1]])
    uni = f"alpaca_top500v2_mdv60_px5_{ud.info.get('end', '')}+haircut30+dq1"
    return _ew(p, uni, [("2016-03-31", b) for b in bps],
               lambda b: "exploration" if b == 5.0 else "stress",
               "FR-X4(b) comparator: equal-weight v2 universe, same dates and costs", log)


def pead_eap() -> dict:
    """Descriptive comparators (never logged originally): numbers only."""
    import explore_eap_8k as EAP
    import explore_events as X

    ud, p = X.load_universe_dev()
    p.meta = {**p.meta, "calendar": p.index}
    p, _ = apply_delisting_haircut(p, ud.raw_close.loc[: p.index[-1]])
    pead = _ew(p, "", [("2016-04-06", 5.0), ("2016-04-06", 10.0)], str, "", False)
    panels, uni, _ = EAP.load()
    eap = _ew(panels, uni, [("2016-01-04", 5.0)], str, "", False)
    return {"pead8k_top500": pead, "eap8k_v2": eap}


# ===================================================================== 2. DEEPHIST T-bills
def deep(prereg: str, log: bool) -> dict:
    path = ROOT / "research/prereg" / prereg
    pr = P.parse(path)
    w = pr.window("DEEPHIST")
    rn = RR.Runner(path, log=lambda m: None)
    runs = rn._deep(pr, w, rerun=True)
    old = rn.provider.deep(w.end)
    a, b = str(w.start.date()), str(w.end.date())
    cash_only = old["monthly"]["CASH"]
    out = {}
    for run in runs:
        r = run.res.equity.groupby(run.res.equity.index.to_period("M")).last()
        r.index = r.index.to_timestamp("M")
        r = r.pct_change().loc[a:b].dropna()
        mkt = old["monthly"]["EQUITY"].loc[a:b].dropna()
        out[run.label] = {"months": len(r), "months_old_rf": int((r - cash_only.reindex(r.index)).notna().sum()),
                          "sharpe": round(run.metrics["sharpe"], 4),
                          "sharpe_tbill_old": round(RR._excess_sharpe(r, cash_only, 12), 4),
                          "sharpe_tbill_new": round(run.metrics["sharpe_tbill"], 4),
                          "bench_sharpe_tbill_old": round(RR._excess_sharpe(mkt, cash_only, 12), 4),
                          "bench_sharpe_tbill_new": round(run.bench["sharpe_tbill"], 4),
                          "bar_sharpe_tbill_gt_bench": run.metrics["sharpe_tbill"] > run.bench["sharpe_tbill"]}
        if log:
            run.row["notes"] = f"{run.row['notes']} | {NOTE}; sharpe_tbill now French RF < 1954-02 + DTB3"
            run.logged = R.log_trial(dict(run.row), None)   # monthly DEEPHIST rows save no returns (as the runner)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--log", action="store_true", help="append the rerun rows to research/trials.csv")
    a = ap.parse_args(argv)
    res = {"ni_quarterly": ni_quarterly(a.log), "fr_x4_geo_v2": geo_v2(a.log), "descriptive": pead_eap(),
           "deephist_r31_oos": deep("r31-oos.md", a.log), "deephist_halloween": deep("halloween-postpub.md", a.log)}
    print(json.dumps(res, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
