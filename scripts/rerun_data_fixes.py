"""P9 (2026-11): re-run SM-1, A1 and R2-1 exactly as frozen on the `dq1` data-fixed panels
(research/results/data_fixes_2026-11.md; fixes in `data/panel_fixes.py`, built by `scripts/build_data_fixes.py`).

    PYTHONPATH=src .venv/bin/python scripts/rerun_data_fixes.py [--log] [--only sm1,a1,r21]

For each candidate the identical frozen spec (strategy class, params, costs, inputs, delisting haircut, max
weight) is run twice on DEV (2016-2022):
- **before**: the panels as downloaded (`load_universe(fixes=None)`), not logged; must reproduce the registered
  returns (`returns_hash` below) to ~1e-12, which shows the only thing that changes afterwards is the data;
- **after**: the `dq1` panels, logged with `--log` as `kind="rerun"` (not a trial; N unchanged), universe label
  `...+dq1`.
The pre-registered bars are recomputed both ways. Fundamental / text signal inputs are reused unchanged (they come
from SEC filings; the only price input to them, the split check in net issuance, keys on clean split ratios that the
fixes don't touch). Instruments created by a ticker-handoff cut get the parent's signal columns over their own dates.
Never touches 2023+ (`run_dev` clips to DEV) and places no orders.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from functools import partial
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from alpha_bot.backtest import research as R  # noqa: E402
from alpha_bot.backtest import validation as V  # noqa: E402
from alpha_bot.backtest.delisting import apply_delisting_haircut  # noqa: E402
from alpha_bot.backtest.validation import load_returns  # noqa: E402
from alpha_bot.data import panel_fixes as PF  # noqa: E402
from alpha_bot.data import universe as U  # noqa: E402
from alpha_bot.data.riskfree import tbill_returns  # noqa: E402
from alpha_bot.reports.metrics import sharpe_ratio  # noqa: E402

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
OUT = CACHE / "explore" / "data_fixes_dq1"
REF = {"a1_v1": "dc358f32d2772651", "a1_v2": "3a5e85652d53d8f5", "r21_v1": "b4bb6ae03bf47f46",
       "r21_v2": "b53cc37f0ca91782", "sm1_1x": "cf356d43c2cf3ec0", "sm1_2x": "71b78db4016d784b"}
LOG = False


def _note(key: str) -> str:
    return (f"P9 data-fix rerun ({PF.FIX_VERSION}): identical frozen spec of returns_hash {REF[key]} on the "
            f"{PF.FIX_VERSION} data-fixed panel (research/results/data_fixes_2026-11.md); not a trial")


def _loader(fixes):
    return partial(U.load_universe, fixes=fixes)


def handoff_pieces(ud) -> list[str]:
    """Old-security instruments created by the dq1 handoff cuts (`X~YYYYMMDD`), from the build's fix log."""
    return [f["detail"].split()[1] for f in (ud.info or {}).get("data_fixes", []) if f["kind"] == "handoff"]


def remap_signals(signals: dict[str, pd.DataFrame], new: list[str]) -> dict[str, pd.DataFrame]:
    """Only the instruments a handoff cut created (`new`) take the parent `X`'s signal over their own dates.
    Every other instrument keeps exactly its frozen inputs (older `X~` pieces from split_segments /
    reconcile_adjusted had no signals in the frozen runs and still have none)."""
    out = {}
    for k, v in signals.items():
        v = v.copy()
        for s in new:
            if s not in v.columns and PF.base_symbol(s) in v.columns:
                last = pd.Timestamp(s.split("~")[1])
                v[s] = v[PF.base_symbol(s)].where(v.index <= last)
        out[k] = v
    return out


def stats(run: R.DevRun, bench: pd.Series | None = None) -> dict:
    ret = run.returns
    b = run.bench_equity.pct_change().reindex(ret.index) if bench is None else bench.reindex(ret.index)
    ex = (ret - b).dropna()
    sk, ku = R.return_moments(ex)
    rf = tbill_returns(ret.index, download=False)
    n_all, var_all = R.trial_stats()
    s_k, s_ku = R.return_moments(ret)
    m, bm = run.metrics, run.bench_metrics
    return {"sharpe": m.sharpe, "sharpe_excess_tbill": sharpe_ratio(ret, rf) if rf is not None else None,
            "cagr": m.cagr, "max_dd": m.max_drawdown, "vol": m.volatility, "turnover": run.result.annual_turnover,
            "spy_sharpe": bm.sharpe,
            "psr_excess_vs_spy": R.probabilistic_sharpe(R.sharpe_per_period(ex), len(ex), sk, ku),
            "dsr_registry": R.deflated_sharpe(R.sharpe_per_period(ret), len(ret), n_all, var_all, s_k, s_ku),
            "registry_n": n_all, "returns_hash": (run.trial or {}).get("returns_hash")}


def compare(key: str, ret: pd.Series) -> dict:
    ref = load_returns(REF[key])["ret"]
    j = pd.concat([ret.rename("a"), ref.rename("b")], axis=1)
    return {"max_abs_diff_vs_registered": float((j["a"] - j["b"]).abs().max()),
            "corr_vs_registered": float(j.dropna().corr().iloc[0, 1]), "n": int(j["a"].notna().sum()),
            "n_ref": int(j["b"].notna().sum())}


def held_on_fixes(run: R.DevRun, ud) -> list[dict]:
    """Fix events (not close repairs) on days the book held the instrument (weight at the previous close)."""
    w = run.result.weights
    out = []
    for f in ud.info.get("data_fixes", []):
        if f["kind"] in ("close", "rejected") or f["instrument"] not in w.columns:
            continue
        d = pd.Timestamp(f["date"])
        prev = w.index[w.index < d]
        if len(prev) and w.at[prev[-1], f["instrument"]] > 0:
            out.append({"instrument": f["instrument"], "date": f["date"], "kind": f["kind"],
                        "weight": float(w.at[prev[-1], f["instrument"]]), "before": f["before"], "after": f["after"]})
    # close repairs on held names: count and summed |weight × change in that day's return|
    close = [f for f in ud.info.get("data_fixes", []) if f["kind"] == "close" and f["instrument"] in w.columns]
    n = 0
    for f in close:
        d = pd.Timestamp(f["date"])
        prev = w.index[w.index < d]
        if len(prev) and w.at[prev[-1], f["instrument"]] > 0 and d <= R.DEV[1]:
            n += 1
    out.append({"close_repairs_on_held_names": n})
    return out


# ------------------------------------------------------------------ A1
def run_a1(fixes, log: bool) -> dict:
    import run_strategy_library as L

    from alpha_bot.strategies.library import QualityCore

    inputs = pd.read_pickle(L.INPUTS)
    res = {}
    for key, tag, uni_base in (("a1_v1", "", "alpaca_top500"), ("a1_v2", "v2", "alpaca_top500v2")):
        ud = U.load_universe(500, tag=tag, fixes=fixes)
        p, _ = R.clip_to_dev(ud.panels)
        p.meta = {**p.meta, "calendar": p.index}
        p, _ = apply_delisting_haircut(p, ud.raw_close.loc[: p.index[-1]])
        uni = f"{uni_base}_mdv60_px5_{ud.info.get('end', '')}+haircut30" + (f"+{PF.FIX_VERSION}" if fixes else "")
        fund = {"signals": remap_signals(inputs["signals"], handoff_pieces(ud)) if fixes else inputs["signals"]}
        run = R.run_dev(QualityCore(), p, fundamentals=fund, slippage_bps=5.0, max_weight=0.10, kind="rerun",
                        universe=uni, notes=_note(key), log=log)
        s = stats(run)
        s["bar_sharpe_gt_spy"] = bool(s["sharpe"] > s["spy_sharpe"])
        s["bar_psr_excess_ge_0.80"] = bool(s["psr_excess_vs_spy"] >= 0.80)
        res[key] = {**s, **compare(key, run.returns), "held_on_fixes": held_on_fixes(run, ud) if fixes else None}
        _save(key, fixes, run)
        print(key, "fixed" if fixes else "orig", json.dumps(res[key], default=str), flush=True)
    return res


# ------------------------------------------------------------------ R2-1
def run_r21(fixes, log: bool) -> dict:
    import rerun_stmom_v2 as V2
    import run_round2 as RR

    from alpha_bot.strategies.round2 import StmomTop500Long

    RR.load_universe = _loader(fixes)
    V2.load_universe = _loader(fixes)
    res = {}
    for key, getter in (("r21_v1", lambda: (lambda x: (x[0], x[1], x[3]))(RR.stock_data())),
                        ("r21_v2", lambda: V2.stock_data_v2()[:3])):
        stocks, finp, uni = getter()
        uni = uni + (f"+{PF.FIX_VERSION}" if fixes else "")
        out = {}
        for bps in (5.0, 20.0):
            run = R.run_dev(StmomTop500Long(), stocks, fundamentals=finp, slippage_bps=bps, max_weight=0.05,
                            kind="rerun", universe=uni, notes=_note(key) + (" (20 bps bar)" if bps == 20 else ""),
                            log=log)
            out[bps] = run
        r5, r20 = out[5.0], out[20.0]
        s = stats(r5)
        bench = r5.bench_equity.pct_change().reindex(r5.returns.index)
        sl = V.speed_limit_from_returns(r5.returns, r5.result.annual_turnover, cost_bps=10.0, bench=bench,
                                        basis="excess")
        s.update({"sharpe_20bps": r20.metrics.sharpe, "spy_sharpe_20bps_window": r20.bench_metrics.sharpe,
                  "speed_limit_10bps_excess": str(sl),
                  "bar_psr_excess_ge_0.80": bool(s["psr_excess_vs_spy"] >= 0.80),
                  "bar_dsr_gt_0.95": bool(s["dsr_registry"] > 0.95),
                  "bar_sharpe_20bps_gt_spy": bool(r20.metrics.sharpe > r20.bench_metrics.sharpe),
                  "bar_speed_limit": bool(sl.passes)})
        ud = U.load_universe(500, tag="" if key == "r21_v1" else "v2", fixes=fixes)
        res[key] = {**s, **compare(key, r5.returns), "held_on_fixes": held_on_fixes(r5, ud) if fixes else None}
        _save(key, fixes, r5)
        print(key, "fixed" if fixes else "orig", json.dumps(res[key], default=str), flush=True)
    return res


# ------------------------------------------------------------------ SM-1
def run_sm1(fixes, log: bool) -> dict:
    import explore_smallmid as E

    from alpha_bot.backtest import costs as K
    from alpha_bot.data import delisted
    from alpha_bot.data.longhist import CASH, load_long_history
    from alpha_bot.strategies.smallmid import SmallMidComposite

    ud = U.load_universe(2000, tag=E.TAG, fixes=fixes)
    panels, _ = R.clip_to_dev(ud.panels)
    panels.meta = {**panels.meta, "calendar": panels.index}
    panels.universe = E.rank_band(ud, panels.index)
    raw_close = ud.raw_close.loc[: panels.index[-1]]
    cost = K.range_cost_bps(panels.high, panels.low, panels.close, k=E.COST_K, floor_bps=E.COST_FLOOR,
                            window=E.COST_WINDOW)

    def reason(inst: str, last: pd.Timestamp) -> str | None:
        try:
            return delisted.end_reason(inst, last)
        except Exception:  # noqa: BLE001 - as explore_smallmid: a lookup failure means no evidence
            return None

    panels, _delist = apply_delisting_haircut(panels, raw_close, end_reason=reason)
    inputs = pd.read_pickle(E.INPUTS)
    fund = {"signals": remap_signals(inputs["signals"], handoff_pieces(ud)) if fixes else inputs["signals"]}
    uni = (f"alpaca_top2000v2_ranks{E.RANK_LO}-{E.RANK_HI}_mdv60_px5_{ud.info.get('end', '')}+haircut30edgar"
           + (f"+{PF.FIX_VERSION}" if fixes else ""))
    strat = SmallMidComposite()
    runs = {}
    for label, factor in (("1x", 1.0), ("2x", 2.0)):
        runs[label] = R.run_dev(strat, panels, fundamentals=fund, slippage_bps=5.0, max_weight=0.02, kind="rerun",
                                universe=uni, slippage_panel=K.scaled(cost, factor),
                                notes=_note(f"sm1_{label}")
                                + f" k={E.COST_K * factor:g} floor={E.COST_FLOOR * factor:g}bps",
                                log=log)
    r1 = runs["1x"]
    idx = r1.equity.index
    lh = load_long_history([CASH, "IWM"])
    cash = lh[CASH]["close"]
    rc = cash.reindex(cash.index.union(idx)).ffill().reindex(idx).pct_change()
    iwm = lh["IWM"].reindex(panels.index)
    iwm_eq = E.buy_hold_equity(iwm["open"], iwm["close"].ffill(), idx[0]).reindex(idx)
    iwm_r = iwm_eq.pct_change().dropna()
    xs = {k: E.excess_sharpe(v.returns, rc) for k, v in runs.items()}
    xs_iwm = E.excess_sharpe(iwm_r, rc)
    data, _ = R.clip_to_dev(panels)
    ic = E.ic_stats(V.cross_sectional_ic(strat.scores(data, fund), data.open, universe=data.universe, lags=(1,)))
    avg = R.average_cost_bps(r1.result)
    sl = V.speed_limit_from_returns(r1.returns, r1.result.annual_turnover, cost_bps=avg,
                                    slippage_bps_in_returns=avg, bench=iwm_r, basis="excess")
    bars = {"1_excess_sharpe_gt_iwm": bool(xs["1x"] > xs_iwm), "2_excess_sharpe_2x_gt_iwm": bool(xs["2x"] > xs_iwm),
            "3_ic_tnw3_ge_2": bool(ic["mean_ic"] > 0 and ic["t_nw3"] >= 2.0), "4_speed_limit_modeled": bool(sl.passes)}
    res = {}
    for label, run in runs.items():
        key = f"sm1_{label}"
        res[key] = {**stats(run), "excess_sharpe_cash": xs[label], **compare(key, run.returns)}
        _save(key, fixes, run)
    res["sm1_1x"].update({"iwm_excess_sharpe": xs_iwm, "ic": ic, "avg_cost_bps": avg, "speed_limit_modeled": str(sl),
                          "bars": bars, "verdict": "PROMISING" if all(bars.values()) else "FAIL",
                          "held_on_fixes": held_on_fixes(r1, ud) if fixes else None})
    print("sm1", "fixed" if fixes else "orig", json.dumps(res, default=str), flush=True)
    return res


def _save(key: str, fixes, run: R.DevRun) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"ret": run.returns, "bench": run.bench_equity.pct_change().reindex(run.returns.index)}).to_parquet(
        OUT / f"{key}_{fixes or 'orig'}.parquet")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="store_true", help="log the dq1 runs as kind='rerun' registry rows")
    ap.add_argument("--only", default="sm1,a1,r21")
    a = ap.parse_args(argv)
    import dotenv
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    want = a.only.split(",")
    t0 = time.monotonic()
    out_path = OUT / "results.json"
    allres = json.loads(out_path.read_text()) if out_path.exists() else {}
    fns = {"a1": run_a1, "r21": run_r21, "sm1": run_sm1}
    for name in want:
        before = fns[name](None, False)
        after = fns[name](PF.FIX_VERSION, a.log)
        allres[name] = {"before": before, "after": after}
        OUT.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(allres, indent=1, default=str))
        print(f"[{name}] done {time.monotonic() - t0:.0f}s", flush=True)
    print(json.dumps({k: {s: {kk: (v.get("sharpe"), v.get("verdict")) for kk, v in d[s].items()}
                          for s in ("before", "after")} for k, d in allres.items()}, default=str, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
