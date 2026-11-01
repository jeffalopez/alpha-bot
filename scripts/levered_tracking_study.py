"""Slot 5 (`core_growth`, R7-1) risk study: how well do the leveraged ETFs track m × their underlying, and what
does the R7-1 synthetic pre-inception series get wrong? Write-up: research/results/levered_etf_tracking_2026-11.md.

  PYTHONPATH=src:scripts .venv/bin/python scripts/levered_tracking_study.py [--parts track,post2022,robust]
      [--log] [--out reports/robustness/levered_tracking.json] [--seeds 20]

- track (data check, not logged; ≤ 2022): per fund (UPRO, EFO, TYD, TMF, UGL; SSO, QLD, TQQQ, UST, UBT, EZJ as
  references) the daily residual vs the cost-free daily-reset model m·r_u − (m − 1)·r_tbill on Yahoo total-return
  closes (market prices; Yahoo has no NAV): total drag and implied financing spread by year (over T-bills, Fed
  funds, LIBOR = T-bill + TED), tracking noise, a crash-cost regression (weekly residual on Σ|r_u|), extreme
  episodes (2008-Q4, 2020-03, 2022), liquidity (zero-volume days, $ volume, Abdi-Ranaldo spread).
- post2022 (data check only, `allow_holdout=True` for FUND-vs-ITS-OWN-MODEL residuals; no strategy is run and no
  fund or underlying return is reported): the same drag / spread / liquidity numbers for 2023 → today, the only
  high-rate regime since the funds launched.
- robust (`kind="robustness"` with `--log`): R7-1 re-run on PRE_DEV 1993–2015 and DEV 2016–2022 at 10 bps with
  the synthetic assumptions replaced by the measured ones (variants below); the base spec is re-run first and must
  reproduce the logged R7-1 numbers. Tracking-noise bootstrap and an EFO/TYD half-spread charge are reported, not
  logged.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from robustness_gates import clean
from round7_growth import FUND_SYMS, GATE_BPS, Spec, describe, log_run

from alpha_bot.backtest.periods import PRE_DEV
from alpha_bot.backtest.research import DEV
from alpha_bot.data.levered import (
    FUNDS,
    abdi_ranaldo_spread,
    drag_by_period,
    load_fund_bars,
    noise_stats,
    tracking_residuals,
    with_funds,
)
from alpha_bot.data.longhist import CASH, _Cache, load_long_history, long_panels
from alpha_bot.strategies.round3 import TREND_ASSETS
from alpha_bot.strategies.round7 import CoreGrowth

# fund → (underlying ETF, multiple, net expense ratio used for the implied spread, underlying ETF's own fee).
# Net ERs: RESEARCH.md → Leveraged ETFs (UPRO 0.88–0.95% over its life, ~0.91 avg; TYD unverified 1.08).
STUDY: dict[str, tuple[str, int, float, float]] = {
    "UPRO": ("SPY", 3, 0.0091, 0.000945), "EFO": ("EFA", 2, 0.0095, 0.0033), "TYD": ("IEF", 3, 0.0108, 0.0015),
    "TMF": ("TLT", 3, 0.0100, 0.0015), "UGL": ("GLD", 2, 0.0095, 0.0040),
    "SSO": ("SPY", 2, 0.0089, 0.000945), "QLD": ("QQQ", 2, 0.0095, 0.0020), "TQQQ": ("QQQ", 3, 0.0090, 0.0020),
    "UST": ("IEF", 2, 0.0095, 0.0015), "UBT": ("TLT", 2, 0.0095, 0.0015), "EZJ": ("EWJ", 2, 0.0095, 0.0050),
}
UNDER = sorted({v[0] for v in STUDY.values()})
OVERLAP = ("2010-01-01", "2022-12-31")         # the prereg's data-check window
EXTREME = {"2008-Q4 (GFC)": ("2008-09-15", "2008-12-31"), "2020-02/03 (COVID)": ("2020-02-19", "2020-04-30"),
           "2022 (rates)": ("2022-01-03", "2022-10-12")}
# Crash cost: monthly residual sums regress on Σ r_u² for the equity funds, not for the bond or gold funds (track
# part, `crash_fit`; t 3–16 vs < 2.1). Daily charge k·r_u² on the fund: UPRO its own 2009–22 fit (0.17); EFO the
# 2× S&P / Nasdaq funds' 2010–22 average (SSO 0.07, QLD 0.15). SSO / QLD *including 2008* fit 0.26 at m = 2
# (≈ 0.77 at m = 3), but UPRO's own data rejects that slope (it implies 2.4%/yr on 2010–22 vs a measured 1.9%
# total), so 2008 enters through the real SSO instead ('gfc': UPRO 2006-06 → 2009-06 = 1.5 × SSO − 0.5 × T-bill).
K_CRASH = {"UPRO": 0.17, "EFO": 0.11, "TYD": 0.0, "TMF": 0.0, "UGL": 0.0}
# Rate dependence used only by the 'worst' variant: the spread over T-bills rises by 0.10 × the T-bill rate
# (UPRO / SSO: ≈ 0.5% at 0% rates 2010–15, ≈ 0.8% at 2% in 2018–19).
RATE_SLOPE = 0.10
# Calibration exclusions: EFO's 2014–15 Yahoo prints are erroneous and don't revert inside the year (drag −11.6%
# / −5.4%, economically impossible); TYD's measured drag is floored at its fee (a fund can't cost less than its
# expense ratio with a non-negative financing spread; below that is a print or benchmark error).
EXCLUDE = {"EFO": [("2014-01-01", "2015-12-31")]}
FLOOR_AT_FEE = {"TYD"}
SIM_SPREAD = 0.005


def _fred(series: str) -> pd.Series:
    return _Cache(None, None, False, None).fred(series) / 100


def rate_bases() -> dict[str, pd.Series]:
    """Annual-rate bases over the T-bill (bond-equivalent DTB3): Fed funds and 3m LIBOR (= T-bill + TED)."""
    d = _fred("DTB3")
    bey = 365 * d / (360 - 91 * d)
    ff = _fred("DFF").reindex(bey.index).ffill()
    return {"ff": (ff - bey).dropna(), "libor": _fred("TEDRATE")}


def ted_filled() -> pd.Series:
    """TED spread (decimal), forward-filled after FRED's last print (2022-01-21)."""
    return _fred("TEDRATE")


# ===================================================================== track (≤ 2022)
def _crash_fit(r: pd.DataFrame) -> dict:
    """Monthly residual sum on (1, Σ r_u², Σ r_cash): crash cost per unit variance and rate dependence."""
    g = pd.DataFrame({"e": r["resid"], "v": r["r_u"] ** 2, "c": r["r_c"], "n": 1.0}).groupby(
        pd.Grouper(freq="ME")).sum()
    g = g[g["n"] > 10]
    X = np.column_stack([np.ones(len(g)), g["v"], g["c"]])
    y = g["e"].to_numpy()
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    res = y - X @ beta
    se = np.sqrt(np.diag(res.var() * np.linalg.inv(X.T @ X)))
    return {"const_bp_per_month": float(beta[0] * 1e4), "var_slope": float(beta[1]), "t_var": float(beta[1] / se[1]),
            "rate_slope": float(beta[2]), "t_rate": float(beta[2] / se[2]), "r2": float(1 - res.var() / y.var()),
            "months": len(g)}


def _crash_slope(r: pd.DataFrame) -> dict:
    w = pd.DataFrame({"e": r["resid"], "a": r["r_u"].abs(), "x": r["r_u"]}).groupby(pd.Grouper(freq="W")).sum()
    w = w[w["a"] > 0]
    X = np.column_stack([np.ones(len(w)), w["a"], w["x"]])
    beta, *_ = np.linalg.lstsq(X, w["e"].to_numpy(), rcond=None)
    res = w["e"].to_numpy() - X @ beta
    se = np.sqrt(np.diag(res.var() * np.linalg.inv(X.T @ X)))
    return {"const_bp_per_week": float(beta[0] * 1e4), "t_const": float(beta[0] / se[0]),
            "slope_abs": float(beta[1]), "t_abs": float(beta[1] / se[1]), "slope_r": float(beta[2]),
            "t_r": float(beta[2] / se[2]), "weeks": len(w)}


def _liquidity(bars: pd.DataFrame) -> pd.DataFrame:
    b = bars.dropna(subset=["close"])
    g = b.groupby(b.index.year)
    ar = abdi_ranaldo_spread(b)
    return pd.DataFrame({"zero_volume_share": g["volume"].apply(lambda v: float((v <= 0).mean())),
                         "stale_close_share": g["close"].apply(lambda c: float((c.diff() == 0).mean())),
                         "median_dollar_volume": (b["close"] * b["volume"]).groupby(b.index.year).median(),
                         "abdi_ranaldo_spread_median": ar.groupby(ar.index.year).median()})


def _measure(bars: dict, window: tuple, bases: dict, with_extreme: bool) -> dict:
    out = {}
    for s, (u, m, fee, ef) in STUDY.items():
        if s not in bars or bars[s].empty:
            continue
        r = tracking_residuals(bars[s]["close"], bars[u]["close"], bars[CASH]["close"], m)
        r = r.loc[window[0]:window[1]]
        if len(r) < 60:
            continue
        sim = FUNDS.get(u)
        sim_drag = (sim.fee + (sim.multiple - 1) * SIM_SPREAD) if sim and sim.symbol == s else None
        tot = drag_by_period(r, m, fee, ef, basis=bases, freq=None).iloc[0].to_dict()
        row = {"underlying": u, "multiple": m, "fee_net": fee, "etf_fee": ef, "first": str(r.index[0].date()),
               "last": str(r.index[-1].date()), "total": tot, "sim_drag": sim_drag,
               "by_year": drag_by_period(r, m, fee, ef, basis=bases).to_dict(orient="index"),
               "noise": noise_stats(r), "crash_slope": _crash_slope(r), "crash_fit": _crash_fit(r),
               "liquidity": _liquidity(bars[s].loc[window[0]:window[1]]).to_dict(orient="index"),
               "worst_resid_days": {str(k.date()): float(v) for k, v in r["resid"].nsmallest(5).items()},
               "best_resid_days": {str(k.date()): float(v) for k, v in r["resid"].nlargest(5).items()}}
        if with_extreme:
            ex = {}
            for name, (a, b) in EXTREME.items():
                x = r.loc[a:b]
                if len(x) < 10:
                    continue
                big = x.loc[x["r_u"].abs().nlargest(3).index]
                ex[name] = {"cum_resid": float(x["resid"].sum()), "drag_annualized": float(
                    -x["resid"].sum() / (x["days"].sum() / 365)), "worst_day_resid": float(x["resid"].min()),
                    "worst_day": str(x["resid"].idxmin().date()),
                    "te_daily_ann": float(x["resid"].std() * math.sqrt(252)),
                    "biggest_underlying_days": {str(k.date()): {"r_u": float(v["r_u"]), "fund": float(v["r_f"]),
                                                                "model": float(v["model"])}
                                                for k, v in big.iterrows()}}
            row["extreme"] = ex
        out[s] = row
    return out


def part_track() -> dict:
    bars = load_long_history(list(STUDY) + UNDER + [CASH], end=DEV[1])
    bases = rate_bases()
    full = _measure(bars, ("2006-01-01", DEV[1]), bases, True)
    ovl = _measure(bars, OVERLAP, bases, False)
    under_liq = {u: _liquidity(bars[u].loc[OVERLAP[0]:OVERLAP[1]]).median().to_dict() for u in UNDER}
    tb = bases["libor"]
    return {"since_inception": full, "overlap_2010_2022": {k: {kk: v[kk] for kk in ("total", "sim_drag", "noise",
                                                                                     "crash_slope", "crash_fit")}
                                                           for k, v in ovl.items()},
            "underlying_liquidity_median": under_liq,
            "ted_by_year": {int(k): float(v) for k, v in tb.groupby(tb.index.year).mean().items()}}


def part_post2022() -> dict:
    """Fund-vs-own-model residuals 2023 → today (a data-quality check the study brief allows); nothing else."""
    bars = load_long_history(list(STUDY) + UNDER + [CASH], end=None, allow_holdout=True)
    out = _measure(bars, ("2023-01-01", "2100-01-01"), {"ff": rate_bases()["ff"]}, False)
    for v in out.values():          # keep only residual statistics (no return levels)
        v.pop("worst_resid_days", None)
        v.pop("best_resid_days", None)
    return out


# ===================================================================== robust (R7-1 re-runs)
def _borrow_cost(rate: pd.Series, r: pd.DataFrame, multiple: float, yrs: float) -> float:
    """Average annual cost of `rate` (previous close's value) on the borrowed (m − 1)× over `r`'s sessions."""
    x = rate.reindex(rate.index.union(r.index)).ffill().reindex(r.index).shift(1).fillna(0.0)
    return float((multiple - 1) * (x * r["days"] / 365).sum() / yrs)


def calibration(window=OVERLAP) -> dict[str, dict]:
    """Per R7-1 fund: measured total drag D on the overlap (EXCLUDE / FLOOR_AT_FEE applied), the average LIBOR
    basis (m − 1)·TED̄, crash cost κ·m(m − 1)·Σr_u²/yr and rate cost (m − 1)·RATE_SLOPE·T-bill̄ there, and the
    constant c that makes each variant's average drag on the overlap equal to D (worst: max(D, prereg drag))."""
    bars = load_long_history(FUND_SYMS + list(FUNDS) + [CASH], end=DEV[1])
    ted, tb = ted_filled(), tbill_rate()
    out = {}
    for u, f in FUNDS.items():
        r = tracking_residuals(bars[f.symbol]["close"], bars[u]["close"], bars[CASH]["close"], f.multiple)
        r = r.loc[window[0]:window[1]]
        for a, b in EXCLUDE.get(f.symbol, []):
            r = r[(r.index < pd.Timestamp(a)) | (r.index > pd.Timestamp(b))]
        yrs = r["days"].sum() / 365
        D_raw = float(-r["resid"].sum() / yrs)
        D = max(D_raw, f.fee) if f.symbol in FLOOR_AT_FEE else D_raw

        ted_cost = _borrow_cost(ted, r, f.multiple, yrs)
        rate_cost = RATE_SLOPE * _borrow_cost(tb, r, f.multiple, yrs)
        k = K_CRASH[f.symbol]
        crash_cost = float(k * (r["r_u"] ** 2).sum() / yrs)
        sim = f.fee + (f.multiple - 1) * SIM_SPREAD
        out[f.symbol] = {"underlying": u, "D_raw": D_raw, "D": D, "sim_drag": sim, "ted_cost": ted_cost,
                         "rate_cost": rate_cost, "k": k, "crash_cost": crash_cost, "c_level": D - ted_cost,
                         "c_crash": D - ted_cost - crash_cost,
                         # worst: the overlap average ≥ max(measured, prereg), and the fund always pays its fee
                         "c_worst": max(f.fee, max(D, sim) - ted_cost - crash_cost - rate_cost)}
    return out


def tbill_rate() -> pd.Series:
    d = _fred("DTB3")
    return 365 * d / (360 - 91 * d)


def _sq_ret(close: pd.Series) -> pd.Series:
    c = close.astype(float).dropna()
    return (c.pct_change(fill_method=None) ** 2).fillna(0.0)


def variant_kw(name: str, panels, cal: dict, seed: int | None = None, pools: dict | None = None) -> dict:
    """`with_funds(synth_kw=...)` for a variant. base: prereg. level: T-bill + TED + measured constant.
    crash: level with part of the drag moved onto big-move days (k·r_u², equity legs), same average. worst: crash
    + a spread rising with the T-bill rate, constant set so the overlap average is max(measured, prereg).
    noise: crash + block-bootstrapped (21-day) measured residual noise."""
    if name == "base":
        return {}
    ted = ted_filled()
    ted_rate = (ted.reindex(ted.index.union(tbill_rate().index)).ffill().fillna(0.0)
                + RATE_SLOPE * tbill_rate().reindex(ted.index.union(tbill_rate().index)).ffill().fillna(0.0))
    kw = {}
    rng = np.random.default_rng(seed) if seed is not None else None
    for u, f in FUNDS.items():
        c = cal[f.symbol]
        if name == "level":
            kw[f.symbol] = {"fee": c["c_level"], "spread": 0.0, "extra_rate": ted}
            continue
        crash = -c["k"] * _sq_ret(panels.close[u])
        const = c["c_worst"] if name == "worst" else c["c_crash"]
        noise = crash
        if name == "noise" and pools is not None and rng is not None:
            idx = crash.index
            pool = pools[f.symbol]
            nb = len(idx) // 21 + 1
            starts = rng.integers(0, len(pool) - 21, nb)
            draw = np.concatenate([pool[s:s + 21] for s in starts])[:len(idx)]
            noise = crash + pd.Series(draw, index=idx)
        kw[f.symbol] = {"fee": const, "spread": 0.0, "extra_rate": ted_rate if name == "worst" else ted,
                        "noise": noise}
    return kw


def residual_pools() -> dict[str, np.ndarray]:
    bars = load_long_history(FUND_SYMS + list(FUNDS) + [CASH], end=DEV[1])
    out = {}
    for u, f in FUNDS.items():
        r = tracking_residuals(bars[f.symbol]["close"], bars[u]["close"], bars[CASH]["close"], f.multiple)
        e = r["resid"].loc[OVERLAP[0]:OVERLAP[1]].dropna()
        for a, b in EXCLUDE.get(f.symbol, []):
            e = e[(e.index < pd.Timestamp(a)) | (e.index > pd.Timestamp(b))]
        e = e.clip(e.quantile(0.005), e.quantile(0.995))       # isolated erroneous prints (EFO / TYD)
        out[f.symbol] = (e - e.mean()).to_numpy()
    return out


def upro_from_sso(end) -> pd.DataFrame:
    """Actual-based UPRO from SSO's first bar: 1.5 × SSO's daily return − 0.5 × T-bill (3× = 1.5 × 2× minus the
    extra borrowing), chain-linked onto UPRO's first actual close; UPRO's own bars from then on. Carries SSO's
    real 2006–09 tracking (incl. 2008-Q4) into the pre-inception UPRO series (fees: 1.5 × SSO's 0.89% vs UPRO's
    0.91%, financing 1.5 vs 2 units: roughly offsetting)."""
    b = load_long_history(["SSO", "UPRO", CASH], end=end)
    upro, sso, cash = b["UPRO"], b["SSO"], b[CASH]["close"]
    first = upro.index[0]
    s = sso.loc[:first]
    rc = cash.reindex(cash.index.union(s.index)).ffill().reindex(s.index).pct_change().fillna(0.0)
    r = 1.5 * s["close"].pct_change().fillna(0.0) - 0.5 * rc
    lvl = (1 + r).cumprod()
    lvl = lvl / lvl.iloc[-1] * float(upro["close"].iloc[0])
    gap = s["open"] / s["close"].shift(1) - 1
    o = (lvl.shift(1) * (1 + 1.5 * gap)).fillna(lvl)
    head = pd.DataFrame({"open": o, "high": np.maximum(o, lvl), "low": np.minimum(o, lvl), "close": lvl,
                         "volume": s["volume"]}).loc[:first].iloc[:-1]
    return pd.concat([head, upro]).sort_index()


def _data(end, synth_kw, gfc: bool = False):
    p = long_panels(list(TREND_ASSETS) + [CASH], end=end, extend=True)
    actual = load_fund_bars(FUND_SYMS, end=end)
    if gfc:
        actual["UPRO"] = upro_from_sso(end)
    d = with_funds(p, FUNDS, CASH, actual=actual, synth_kw=synth_kw)
    d.meta = {**d.meta, "calendar": d.index}
    return d


def _illiquidity_charge(run: dict, half_spread: dict[str, float]) -> dict:
    """Post-hoc: subtract Σ|Δw| × extra half-spread for the thin funds' trades (beyond the engine's bps)."""
    res = run["res"]
    w = res.weights
    dw = w.diff().abs().fillna(0.0)
    extra = sum(dw[s] * h for s, h in half_spread.items() if s in dw)
    r = run["eq"].pct_change().fillna(0.0) - extra.reindex(run["eq"].index).fillna(0.0)
    eq = (1 + r).cumprod()
    yrs = len(eq) / 252
    return {"cagr": float(eq.iloc[-1] ** (1 / yrs) - 1), "cost_per_year": float(extra.sum() / yrs)}


def part_robust(log: bool, seeds: int, half_spread: dict[str, float]) -> dict:
    cal = calibration()
    out: dict = {"calibration": cal, "windows": {}}
    pools = residual_pools()
    for wname, (start, end) in {"PRE_DEV": PRE_DEV, "DEV": DEV}.items():
        base_p = long_panels(list(TREND_ASSETS) + [CASH], end=end, extend=True)
        rows = {}
        for v in ("base", "level", "crash", "gfc", "worst"):
            d = _data(end, variant_kw("crash" if v == "gfc" else v, base_p, cal), gfc=v in ("gfc", "worst"))
            run = Spec(CoreGrowth(), d, end).run(start, GATE_BPS)
            rows[v] = {k: val for k, val in describe(run).items() if not k.endswith("years")}
            rows[v]["years"] = describe(run)["years"]
            if v in ("crash", "worst"):
                rows[v]["illiquidity_charge"] = _illiquidity_charge(run, half_spread)
            if v == "gfc":
                rows[v]["upro_actual_start"] = d.meta.get("fund_actual_start", {}).get("UPRO")
            if v == "base":            # how much of each fund the book held in the episodes the study looks at
                W = run["res"].weights
                rows[v]["fund_weight_in_episodes"] = {
                    name: {s: float(W[s].loc[a:b].mean()) for s in FUND_SYMS if s in W}
                    for name, (a, b) in EXTREME.items() if len(W.loc[a:b])}
            if log and v != "base":
                log_run(run, "robustness", f"R7-1 core_growth {wname} @10 bps, synthetic funds '{v}' "
                        "(measured tracking, scripts/levered_tracking_study.py)")
        noise = []
        for s in range(seeds):
            d = _data(end, variant_kw("noise", base_p, cal, seed=s, pools=pools), gfc=True)
            dd = describe(Spec(CoreGrowth(), d, end).run(start, GATE_BPS))
            noise.append({k: dd[k] for k in ("cagr", "excess_sharpe", "max_dd", "vol")})
        nz = pd.DataFrame(noise)
        rows["noise_bootstrap"] = {"seeds": seeds, **{f"{k}_{q}": float(nz[k].quantile(qq)) for k in nz.columns
                                                      for q, qq in (("p05", .05), ("p50", .5), ("p95", .95))}}
        out["windows"][wname] = rows
    return out


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parts", default="track,post2022,robust")
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--out", default="reports/robustness/levered_tracking.json")
    ap.add_argument("--seeds", type=int, default=20)
    a = ap.parse_args(argv)
    path = Path(a.out)
    res = json.loads(path.read_text()) if path.exists() else {}
    for part in a.parts.split(","):
        if part == "track":
            res["track"] = clean(part_track())
        elif part == "post2022":
            res["post2022"] = clean(part_post2022())
        elif part == "robust":
            hs = {s: float(np.nanmedian([v["abdi_ranaldo_spread_median"] for v in
                                         res["track"]["since_inception"][s]["liquidity"].values()]) / 2)
                  for s in ("EFO", "TYD")} if "track" in res else {"EFO": 0.0025, "TYD": 0.0015}
            res["robust"] = clean(part_robust(a.log, a.seeds, hs))
            res["robust"]["half_spread_used"] = hs
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(res, indent=1, default=str))
        print(f"== {part} done")


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()
