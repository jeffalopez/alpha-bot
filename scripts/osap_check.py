"""Round-1 pre-2016 check of our signal definitions on OSAP / Ken French portfolios.

  PYTHONPATH=src .venv/bin/python scripts/osap_check.py [--log] [--no-dev] [--out results.json]

Pre-registration: research/prereg/round1_osap_check.md (written before any return was loaded).
Main test: long-leg minus market, 1990-01 → 2015-12, post-publication months only. DEV sanity:
our pipeline's top-quintile legs 2016-01 → 2022-12 vs the academic ones. All academic series are
clipped at 2022-12 on load (academic.LAST_MONTH). `--log` appends every check to
research/trials.csv with kind="robustness_osap".
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import pandas as pd

from alpha_bot.backtest import academic as A
from alpha_bot.backtest import research as R

# our signal → (OSAP predictor, French file, French column)
SIGNALS = {
    "gross_profitability": ("GP", "Portfolios_Formed_on_OP", "Hi 20"),
    "accruals": ("Accruals", "Portfolios_Formed_on_AC", "Lo 20"),
    "net_issuance": ("ShareIss1Y", "Portfolios_Formed_on_NI", "< 0"),
    "sue": ("EarningsSurprise", None, None),
    "high_52w": ("High52", None, None),
    "momentum_raw": ("Mom12m", "10_Portfolios_Prior_12_2", "Hi PRIOR"),
    "momentum_volscaled": ("ResidualMomentum", None, None),
}
COMPOSITES = {
    "COMP-A1": ["GP", "Accruals", "ShareIss1Y"],
    "COMP-A2": ["GP", "Accruals", "ShareIss1Y", "EarningsSurprise", "High52"],
    "COMP-A3": ["GP", "Accruals", "ShareIss1Y", "EarningsSurprise", "High52", "ResidualMomentum"],
}
WINDOW = ("1990-01-01", "2015-12-31")
DEV_WINDOW = ("2016-01-01", "2022-12-31")
SUBS = {"1990s": ("1990-01-01", "1999-12-31"), "2000s": ("2000-01-01", "2009-12-31"),
        "2010-15": ("2010-01-01", "2015-12-31"), "post2005": ("2006-01-01", "2015-12-31")}


def window_months(kind: str, doc_row: pd.Series) -> pd.DatetimeIndex:
    if kind == "post_pub":
        return A.post_pub_months(int(doc_row["Year"]), *WINDOW)
    if kind == "post_sample":
        return A.post_pub_months(int(doc_row["SampleEndYear"]), *WINDOW)
    return A.months_between(*WINDOW)


def check(r: pd.Series, mkt, rf, months) -> dict:
    s =A.leg_stats(r, mkt, rf, months)
    out = {"main": None if s is None else s.as_dict(), "verdict": A.passes(s), "sub": {}}
    for k, (a, b) in SUBS.items():
        ss = A.leg_stats(r, mkt, rf, months.intersection(A.months_between(a, b)))
        out["sub"][k] = None if ss is None else ss.as_dict()
    return out


def log_row(name: str, params: dict, st: dict | None, notes: str, universe: str) -> None:
    if st is None:
        return
    R.log_trial({"strategy": name, "params": params, "kind": "robustness_osap", "period_start": st["start"],
                 "period_end": st["end"], "n_obs": st["n"], "sharpe": round(st["sharpe"], 4),
                 "cagr": round(st["cagr"], 5), "volatility": round(st["vol"], 5),
                 "max_drawdown": round(st["max_dd"], 5), "alpha": round(st["ann_excess"], 5),
                 "bench_sharpe": round(st["mkt_sharpe"], 4), "bench_cagr": round(st["mkt_cagr"], 5),
                 "skew": round(st["skew"], 4), "kurtosis": round(st["kurt"], 4), "slippage_bps": 0.0,
                 "universe": universe, "notes": notes})


def pre2016(log: bool) -> dict:
    doc = A.load_signal_doc()
    preds = [v[0] for v in SIGNALS.values()]
    q = A.load_osap_long_legs("quintiles_vw", preds)
    d = A.load_osap_long_legs("deciles_vw", preds)
    mkt, rf = A.market_and_rf()
    res: dict = {"signals": {}, "composites": {}}
    for ours, (p, ffile, fcol) in SIGNALS.items():
        row = doc.loc[p]
        e = {"predictor": p, "pub_year": int(row["Year"]), "sample_end": int(row["SampleEndYear"])}
        for w in ("post_pub", "post_sample", "full"):
            e[w] = check(q[p], mkt, rf, window_months(w, row))
        e["deciles_vw_post_pub"] = check(d[p], mkt, rf, window_months("post_pub", row))
        if ffile:
            fr = A.load_french(ffile)[fcol]
            e["french"] = {"file": ffile, "col": fcol, "post_pub": check(fr, mkt, rf, window_months("post_pub", row)),
                           "post_sample": check(fr, mkt, rf, window_months("post_sample", row))}
        res["signals"][ours] = e
        if log:
            pm = {"source": "OSAP 2026.10 PredictorAltPorts_QuintilesVW", "predictor": p, "leg": "top quintile VW",
                  "metric": "long minus Mkt (French)", "window": "post-publication within 1990-2015",
                  "our_signal": ours}
            mn = e["post_pub"]["main"]
            note = (f"pre-2016 robustness check of fixed definition (prereg round1_osap_check.md); gross academic "
                    f"returns, no costs; verdict {e['post_pub']['verdict']}; alpha col = ann. excess vs market"
                    + ("" if mn is None else f", t={mn['t_excess']:.2f}"))
            log_row(f"osap_{p}", pm, mn, note, "CRSP via OSAP (all stocks, VW quintiles)")
    allpred = [p for c in COMPOSITES.values() for p in c]
    active = pd.DataFrame({p: q.index.isin(window_months("post_pub", doc.loc[p])) for p in set(allpred)},
                          index=q.index)
    for name, legs in COMPOSITES.items():
        pp = A.composite(q[legs], active[legs], min_legs=2)
        full = A.composite(q[legs].loc[WINDOW[0]:WINDOW[1]].dropna(), None, min_legs=len(legs))
        months = pd.DatetimeIndex(pp.dropna().index).intersection(A.months_between(*WINDOW))
        res["composites"][name] = {"legs": legs, "post_pub": check(pp, mkt, rf, months),
                                   "full_fixed": check(full, mkt, rf, A.months_between(*WINDOW))}
        if log:
            pm = {"source": "OSAP 2026.10 QuintilesVW", "legs": legs, "weighting": "EW across long legs",
                  "window": "post-publication legs only, >=2 legs, 1990-2015"}
            log_row(f"osap_{name}", pm, res["composites"][name]["post_pub"]["main"],
                    f"pre-2016 composite robustness check (prereg round1_osap_check.md); gross; verdict "
                    f"{res['composites'][name]['post_pub']['verdict']}", "CRSP via OSAP (VW quintile long legs)")
    res["_legs"] = q
    res["_mkt"], res["_rf"] = mkt, rf
    return res


# ------------------------------------------------------------------ DEV sanity
def dev_legs() -> tuple[pd.DataFrame, pd.Series, pd.Series]:
    """Our pipeline's equal-weight top-quintile legs (monthly, gross), SPY, and the equal-weight
    average of the whole universe (to separate the signal from the EW-vs-VW size tilt). DEV only."""
    import dotenv

    from alpha_bot.backtest.delisting import apply_delisting_haircut
    from alpha_bot.data.universe import load_universe
    from alpha_bot.strategies.library import high_52w_proximity, month_end_decisions, vol_scaled_momentum

    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    ud = load_universe(500)
    panels, _ = R.clip_to_dev(ud.panels)
    panels.meta = {**panels.meta, "calendar": panels.index}
    panels, _ = apply_delisting_haircut(panels, ud.raw_close.loc[: panels.index[-1]])
    inputs = pd.read_pickle(os.path.expanduser("~/alpha-bot/data/cache/stock_inputs_dev.pkl"))["signals"]
    dec = month_end_decisions(panels)
    close_m = panels.close.ffill(limit=25).reindex(dec)
    fwd = (close_m.shift(-1) / close_m - 1)                       # return held from decision t to t+1
    uni = panels.universe.reindex(dec).fillna(False).astype(bool) & close_m.notna()
    sig = {k: inputs[k] for k in ("gross_profitability", "accruals", "net_issuance", "sue", "insider")}
    sig["high_52w"] = high_52w_proximity(panels)
    sig["momentum_volscaled"] = vol_scaled_momentum(panels)
    out = {}
    for k, s in sig.items():
        s = s.reindex(columns=panels.symbols)
        s = s.reindex(s.index.union(dec)).ffill(limit=1 if k in ("high_52w", "momentum_volscaled") else 31
                                                 ).reindex(dec).where(uni)
        if k == "insider":
            top = s > 0                                            # any cluster buyer: count is mostly 0
        else:
            top = s.rank(axis=1, pct=True) > 0.8
        r = fwd.where(top).mean(axis=1)
        out[k] = r.shift(1)                                         # label by the month the return is earned
    spy_m = panels.benchmark["close"].reindex(dec)
    spy_r = (spy_m / spy_m.shift(1) - 1)
    ew_uni = fwd.where(uni).mean(axis=1).shift(1)
    legs = pd.DataFrame(out)
    for x in (legs, spy_r, ew_uni):
        x.index = A.month_end(x.index)
    return legs.dropna(how="all"), spy_r, ew_uni


def dev_sanity(pre: dict, log: bool) -> dict:
    legs, spy, ew_uni = dev_legs()
    q, mkt, rf = pre["_legs"], pre["_mkt"], pre["_rf"]
    months = A.months_between(*DEV_WINDOW)
    out = {"ew_universe|vs_spy": {"ours": A.leg_stats(ew_uni, spy, rf, months).as_dict()}}
    pairs = [("gross_profitability", "GP"), ("accruals", "Accruals"), ("net_issuance", "ShareIss1Y"),
             ("sue", "EarningsSurprise"), ("high_52w", "High52"), ("momentum_volscaled", "Mom12m"),
             ("momentum_volscaled", "ResidualMomentum"), ("insider", None)]
    french = {k: (v[1], v[2]) for k, v in SIGNALS.items() if v[1]}
    french["momentum_volscaled"] = french.pop("momentum_raw")
    for ours, p in pairs:
        r = legs[ours]
        own = A.leg_stats(r, spy, rf, months)
        own_ew = A.leg_stats(r, ew_uni, rf, months)
        e = {"ours": None if own is None else own.as_dict(), "ours_vs_ew_universe": own_ew and own_ew.as_dict()}
        if p:
            ac = A.leg_stats(q[p], mkt, rf, months)
            raw, exc, n = A.excess_corr(r, spy, q[p], mkt)
            _, exc_ew, _ = A.excess_corr(r, ew_uni, q[p], mkt)
            e.update({"osap": p, "academic": None if ac is None else ac.as_dict(), "corr_raw": raw,
                      "corr_excess": exc, "corr_excess_vs_ew_universe": exc_ew, "n": n})
        if ours in french and (p in (None, "GP", "Accruals", "ShareIss1Y", "Mom12m")):
            ff, col = french[ours]
            fr = A.load_french(ff)[col]
            raw, exc, n = A.excess_corr(r, spy, fr, mkt)
            _, exc_ew, _ = A.excess_corr(r, ew_uni, fr, mkt)
            st = A.leg_stats(fr, mkt, rf, months)
            e["french"] = {"file": ff, "col": col, "stats": None if st is None else st.as_dict(),
                           "corr_raw": raw, "corr_excess": exc, "corr_excess_vs_ew_universe": exc_ew}
        out[f"{ours}|{p}"] = e
    if log:
        for ours in legs.columns:
            st = A.leg_stats(legs[ours], spy, rf, months)
            log_row(f"devleg_{ours}", {"leg": "top quintile EW of top-500 universe" if ours != "insider"
                                       else "names with >=1 insider buyer, EW", "monthly": True, "gross": True},
                    None if st is None else st.as_dict(),
                    "DEV sanity leg for OSAP comparison (prereg round1_osap_check.md); gross, no costs; "
                    "alpha col = ann. excess vs SPY; bench = SPY", "alpaca_top500_mdv60_px5+haircut30")
    return out


def _jsonable(o):
    if isinstance(o, dict):
        return {k: _jsonable(v) for k, v in o.items() if not str(k).startswith("_")}
    if isinstance(o, list):
        return [_jsonable(v) for v in o]
    return o


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", action="store_true")
    ap.add_argument("--no-dev", action="store_true")
    ap.add_argument("--out", default=str(A.CACHE_DIR / "round1_results.json"))
    a = ap.parse_args()
    pre = pre2016(a.log)
    res = {"pre2016": _jsonable(pre)}
    if not a.no_dev:
        res["dev"] = dev_sanity(pre, a.log)
    Path(a.out).write_text(json.dumps(res, indent=1, default=str))
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
