"""Threshold calibration for research/prereg/forward_exam_2026-11.md (run once, 2026-11-01, before any forward data).

Uses PRE_DEV (1993-01-29 -> 2015-12-31) and DEV (2016-01-04 -> 2022-12-30) only; nothing from 2023+ is loaded
(every panel is clipped at 2015-12-31 or 2022-12-31 before the weights are computed). Re-runs the frozen,
registered specs at 10 bps (identical to research/trials.csv rows with returns_hash c0327483cb668eb6 /
9b66510a6d36d36e (B1), a9cc885ac7a52dd0 / 51025d89a7ed0a0b (R4-1 core), b36cecbd1b767159 / 65e688ff4425e9e7
(R7-1 growth); the Sharpe values are printed as a check). These are identical-spec re-runs used only to read
distributions, so they are not new trials and are not logged.

Run from the repo root:
    PYTHONPATH=src .venv/bin/python research/prereg/forward_exam_2026-11_calibration.py
Writes research/prereg/forward_exam_2026-11_calibration.json.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from round7_growth import Spec, growth_data  # noqa: E402

from alpha_bot.backtest.periods import PRE_DEV  # noqa: E402
from alpha_bot.data.longhist import CASH  # noqa: E402
from alpha_bot.strategies.library import SpyVolTarget  # noqa: E402
from alpha_bot.strategies.round3 import TREND_ASSETS  # noqa: E402
from alpha_bot.strategies.round4 import CorePortfolio  # noqa: E402
from alpha_bot.strategies.round7 import CoreGrowth  # noqa: E402

DEV = (pd.Timestamp("2016-01-01"), pd.Timestamp("2022-12-31"))
BPS = 10.0
LEVERAGE = {"UPRO": 3, "EFO": 2, "TYD": 3, "TMF": 3, "UGL": 2}
REGIMES = [(0.0, 0.12), (0.12, 0.20), (0.20, 0.30), (0.30, 9.0)]
QS = (0.5, 1, 2.5, 5, 50, 95, 97.5, 99, 99.5)


def runs(name: str) -> list[dict]:
    out = []
    for end, start in ((PRE_DEV[1], PRE_DEV[0]), (DEV[1], DEV[0])):
        data, _ = growth_data(end)
        if name == "b1":
            spec = Spec(SpyVolTarget(cash_symbol=CASH), data.select(["SPY", CASH]), end)
        elif name == "core":
            spec = Spec(CorePortfolio(), data.select(list(TREND_ASSETS) + [CASH]), end)
        else:
            spec = Spec(CoreGrowth(), data, end)
        out.append(spec.run(start, BPS))
    return out


def exposure(w: pd.DataFrame, name: str) -> pd.Series:
    """B1: SPY weight. Core: non-cash weight. Growth: gross underlying exposure (fund weight x multiple)."""
    if name == "b1":
        return w["SPY"]
    risky = [c for c in w.columns if c != CASH]
    if name == "core":
        return w[risky].sum(axis=1)
    return sum(w[c] * LEVERAGE.get(c, 1) for c in risky)


def pct(s, qs=QS) -> dict:
    s = pd.Series(s).dropna()
    return {f"p{q:g}": round(float(np.percentile(s, q)), 4) for q in qs}


def maxdd(eq: pd.Series) -> float:
    return float((eq / eq.cummax() - 1).min())


def spy_episodes(beq: pd.Series, thr: float = 0.10) -> list[tuple]:
    """SPY peak -> trough episodes of depth >= thr (trough = lowest close before a new high)."""
    eps, pk_d, pk_v, tr_d, tr_v = [], beq.index[0], beq.iloc[0], None, None
    for d, v in beq.items():
        if v >= pk_v:
            if tr_v is not None and tr_v / pk_v - 1 <= -thr:
                eps.append((pk_d, tr_d, tr_v / pk_v - 1))
            pk_d, pk_v, tr_d, tr_v = d, v, None, None
        elif tr_v is None or v < tr_v:
            tr_d, tr_v = d, v
    if tr_v is not None and tr_v / pk_v - 1 <= -thr:
        eps.append((pk_d, tr_d, tr_v / pk_v - 1))
    return eps


def regime_key(spy_vol: float) -> str:
    return next(f"{lo:.2f}-{hi:.2f}" for lo, hi in REGIMES if lo <= spy_vol < hi)


def distributions(name: str, rr: list[dict]) -> dict:
    r = pd.concat([x["eq"].pct_change().dropna() for x in rr])
    b = pd.concat([x["beq"].pct_change().dropna() for x in rr])
    turn = pd.concat([x["res"].turnover for x in rr])
    expo = pd.concat([exposure(x["res"].weights, name) for x in rr])
    o: dict = {"n": len(r), "sharpe_check_predev_dev": [round(float(x["m"].sharpe), 4) for x in rr],
               "vol_full": round(float(r.std() * np.sqrt(252)), 4),
               "beta_full": round(float(r.cov(b) / b.var()), 4), "corr_full": round(float(r.corr(b)), 4),
               "turnover_full": round(float(turn.sum() / (len(turn) / 252)), 3),
               "active_vs_spy_mean_ann": round(float((r - b).mean() * 252), 4),
               "active_vs_spy_te_ann": round(float((r - b).std() * np.sqrt(252)), 4)}
    v63, s63 = r.rolling(63).std() * np.sqrt(252), b.rolling(63).std() * np.sqrt(252)
    o["vol63_by_spy_regime"] = {}
    for lo, hi in REGIMES:
        m = (s63 >= lo) & (s63 < hi)
        o["vol63_by_spy_regime"][f"{lo:.2f}-{hi:.2f}"] = {"n": int(m.sum()), **pct(v63[m])}
    for w in (63, 252):
        o[f"beta{w}"] = pct(r.rolling(w).cov(b) / b.rolling(w).var())
        o[f"corr{w}"] = pct(r.rolling(w).corr(b))
    for w in (63, 126, 252):
        o[f"turnover_ann_{w}"] = pct(turn.rolling(w).sum() * 252 / w)
        o[f"exposure_mean_{w}"] = pct(expo.rolling(w).mean())
    eps, ratios = [], []
    for x in rr:
        for p, t, depth in spy_episodes(x["beq"]):
            sdd = maxdd(x["eq"].loc[p:t])
            eps.append({"peak": str(p.date()), "trough": str(t.date()), "sessions": len(x["beq"].loc[p:t]) - 1,
                        "spy_dd": round(depth, 4), "strategy_dd": round(sdd, 4), "ratio": round(sdd / depth, 3)})
        idx = x["beq"].index
        for i in range(0, len(idx) - 126, 21):
            sl = slice(idx[i], idx[min(i + 252, len(idx) - 1)])
            bdd = maxdd(x["beq"].loc[sl])
            if bdd <= -0.10:
                ratios.append(maxdd(x["eq"].loc[sl]) / bdd)
    o["spy_10pct_episodes"] = eps
    o["window252_dd_ratio_when_spy_dd_ge_10pct"] = {"n": len(ratios), **pct(ratios, (50, 90, 95, 99, 100))}
    for w in (126, 252, 504):
        ra = (1 + r).rolling(w).apply(np.prod, raw=True) - (1 + b).rolling(w).apply(np.prod, raw=True)
        o[f"active_return_{w}"] = pct(ra, (5, 50, 95))
        o[f"share_of_windows_beating_spy_{w}"] = round(float((ra > 0).mean()), 3)
    return o


def false_fail(name: str, rr: list[dict], c: dict) -> dict:
    """In-sample false-fail rate of the section-6 'behaves as designed' rules over historical windows
    (start every 21 sessions). Vol rule: >= 2 blocks (>= 3 for windows of 5-8 blocks) of 63 sessions outside
    the regime's [p2.5, p97.5]; turnover and exposure: mean over the last min(T, 252) sessions outside
    [p0.5, p99.5]."""
    res = {}
    for T in (126, 252, 504):
        tw, need = min(T, 252), (2 if T // 63 <= 4 else 3)
        n = fv_n = ft_n = fe_n = any_n = 0
        for x in rr:
            r, b = x["eq"].pct_change().dropna(), x["beq"].pct_change().dropna()
            turn = x["res"].turnover.reindex(r.index).fillna(0)
            ex = exposure(x["res"].weights, name).reindex(r.index)
            for s in range(0, len(r) - T, 21):
                out = 0
                for k in range(T // 63):
                    sl = slice(s + 63 * k, s + 63 * (k + 1))
                    q = c["vol63_by_spy_regime"][regime_key(b.iloc[sl].std() * np.sqrt(252))]
                    v = r.iloc[sl].std() * np.sqrt(252)
                    out += not (q["p2.5"] <= v <= q["p97.5"])
                fv = out >= need
                qt, qe = c[f"turnover_ann_{tw}"], c[f"exposure_mean_{tw}"]
                ft = not (qt["p0.5"] <= turn.iloc[s + T - tw:s + T].sum() * 252 / tw <= qt["p99.5"])
                fe = not (qe["p0.5"] - 1e-9 <= ex.iloc[s + T - tw:s + T].mean() <= qe["p99.5"] + 1e-9)
                n, fv_n, ft_n, fe_n, any_n = n + 1, fv_n + fv, ft_n + ft, fe_n + fe, any_n + (fv or ft or fe)
        res[str(T)] = {"windows": n, "any": round(any_n / n, 4), "vol": round(fv_n / n, 4),
                       "turnover": round(ft_n / n, 4), "exposure": round(fe_n / n, 4)}
    return res


def main() -> None:
    out = {}
    for name in ("b1", "core", "growth"):
        rr = runs(name)
        c = distributions(name, rr)
        c["false_fail_in_sample"] = false_fail(name, rr, c)
        out[name] = c
        print(name, c["sharpe_check_predev_dev"], c["false_fail_in_sample"], flush=True)
    path = Path(__file__).with_suffix(".json")
    path.write_text(json.dumps(out, indent=1) + "\n")
    print("wrote", path)


if __name__ == "__main__":
    main()
