"""GP and SUE implementation check (2026-11; DEV only, diagnostics: nothing is logged, no new trial).

    PYTHONPATH=src .venv/bin/python scripts/gp_sue_diagnostics.py panel    # GP coverage-fix panel (~5 min)
    PYTHONPATH=src .venv/bin/python scripts/gp_sue_diagnostics.py report   # coverage + correlations → json

Question (round-1 OSAP sanity check, research/topics/results-round1.md → Pre-2016 signal check): our GP and SUE
top-quintile legs correlate only 0.16 / 0.17 (excess over the market) with the academic legs, against >= 0.3
for the other signals. Is that an implementation bug, or the design difference (ours: equal-weight top quintile
of the top-500 universe, monthly, TTM from XBRL; OSAP GP: value-weight quintiles of all CRSP common stocks from
Compustat annual, formed each June; OSAP EarningsSurprise: EPS-based, equal-weight)?

Variants of our leg, each against the OSAP leg (`academic.excess_corr`, same measure as the prereg):
- GP coverage: why each eligible name has no GP (financial, no COGS tag, no revenue, period-end mismatch, foreign
  IFRS filer) and the same with a coverage fix (`COGS_EXTRA` tags; revenue − cost when the two TTM period ends
  are within 10 days instead of identical);
- weighting: EW (as registered) vs VW (cap = cover-page shares × raw close at the decision);
- timing: monthly vs annual June formation (OSAP's portfolio period 12, start month 6);
- SUE: EW / VW quintile vs the OSAP VW and EW quintile files.
Point-in-time as the registered legs: signals as of each month-end, filings ≤ cutoff, DEV 2016-2022.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rebuild_fund_panels as RB  # noqa: E402

OUT = RB.CACHE / "explore" / "gp_sue_check"
GP_FIX_PANEL = OUT / "fundamentals_panel_dev_cogsx.pkl"
COGS_EXTRA = [("us-gaap", "CostOfServices"),
              ("us-gaap", "CostOfGoodsSoldExcludingDepreciationDepletionAndAmortization"),
              ("us-gaap", "CostOfServicesExcludingDepreciationDepletionAndAmortization")]
END_TOL = pd.Timedelta(days=10)


def _extend_tags() -> None:
    from alpha_bot.data import edgar
    c = edgar.DURATION_METRICS["cost_of_revenue"]
    for t in COGS_EXTRA:
        if t not in c:
            c.append(t)
    edgar.METRICS["cost_of_revenue"] = c


def _chunk(args) -> pd.DataFrame:
    _extend_tags()
    return RB._chunk(args)


def phase_panel() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    old = pd.read_pickle(RB.TOP500_FUND)
    dates = pd.DatetimeIndex(sorted(old.index.get_level_values("date").unique()))
    ciks = sorted({int(k) for k in old.index.get_level_values("ticker").unique()})
    chunks = [ciks[i:i + 40] for i in range(0, len(ciks), 40)]
    with ProcessPoolExecutor(max_workers=6) as ex:
        parts = [p for p in ex.map(_chunk, [(c, dates) for c in chunks]) if len(p)]
    new = pd.concat(parts).sort_index()
    new.to_pickle(GP_FIX_PANEL)
    print(f"saved {GP_FIX_PANEL} {new.shape}")


def gp_fixed(fund: pd.DataFrame) -> pd.Series:
    """GP/assets with the period-end tolerance: GrossProfit TTM, else revenue − cost when the TTM ends are
    within 10 days (the registered snapshot requires identical ends)."""
    rev_end, cost_end = pd.to_datetime(fund["revenue_ttm_end"]), pd.to_datetime(fund["cost_of_revenue_ttm_end"])
    ok = (rev_end - cost_end).abs() <= END_TOL
    gp = fund["gross_profit_ttm"].where(fund["gross_profit_ttm"].notna(),
                                        (fund["revenue_ttm"] - fund["cost_of_revenue_ttm"]).where(ok))
    a = fund["assets"]
    return (gp / a).where(a > 0)


def _wide(s: pd.Series, dates: pd.DatetimeIndex, cik_of: dict[str, int]) -> pd.DataFrame:
    w = s.unstack("ticker").reindex(dates)
    return pd.DataFrame({i: (w[k] if k in w.columns else np.nan) for i, k in cik_of.items()}, index=dates)


def phase_report() -> dict:
    import dotenv

    from alpha_bot.backtest import academic as A
    from alpha_bot.backtest import research as R
    from alpha_bot.backtest.delisting import apply_delisting_haircut
    from alpha_bot.data.universe import load_universe
    from alpha_bot.strategies.library import month_end_decisions

    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    ud = load_universe(500)
    panels, _ = R.clip_to_dev(ud.panels)
    panels.meta = {**panels.meta, "calendar": panels.index}
    raw_close = ud.raw_close.loc[: panels.index[-1]]
    panels, _ = apply_delisting_haircut(panels, raw_close)
    base = pd.read_pickle(RB.TOP500_INPUTS)
    sig = base["signals"]
    cmap = base["meta"]["cik_map"].dropna(subset=["cik"])
    cik_of = {i: int(k) for i, k in cmap["cik"].items()}
    financial = set(base["meta"]["financial"])
    dec = month_end_decisions(panels)
    close_m = panels.close.ffill(limit=25).reindex(dec)
    fwd = close_m.shift(-1) / close_m - 1
    uni = panels.universe.reindex(dec).fillna(False).astype(bool) & close_m.notna()

    fund = pd.read_pickle(RB.TOP500_FUND)
    fx = pd.read_pickle(GP_FIX_PANEL)
    gdates = sig["gross_profitability"].index
    gp_reg = sig["gross_profitability"]
    gp_fix = _wide(gp_fixed(fx), gdates, cik_of)
    gp_fix.loc[:, [c for c in gp_fix.columns if c in financial]] = np.nan
    shares = _wide(fund["shares_out"].astype(float), gdates, cik_of)
    rc_m = raw_close.ffill(limit=25).reindex(dec)

    def at_dec(s: pd.DataFrame, limit: int = 31) -> pd.DataFrame:
        s = s.reindex(columns=panels.symbols)
        return s.reindex(s.index.union(dec)).ffill(limit=limit).reindex(dec).where(uni)

    cap = (at_dec(shares) * rc_m.reindex(columns=panels.symbols)).where(uni)

    def leg(s: pd.DataFrame, weight: str = "ew", q: float = 0.8, annual: bool = False) -> pd.Series:
        x = at_dec(s)
        if annual:   # rank at each June month-end, hold the set 12 months (members still in the universe)
            june = [d for d in x.index if d.month == 6]
            top = pd.DataFrame(False, index=x.index, columns=x.columns)
            cur = None
            for d in x.index:
                if d in june:
                    cur = x.loc[d].rank(pct=True) > q
                if cur is not None:
                    top.loc[d] = cur & uni.loc[d]
        else:
            top = x.rank(axis=1, pct=True) > q
        if weight == "ew":
            r = fwd.where(top).mean(axis=1)
        else:
            w = cap.where(top & cap.notna())
            r = (fwd * w).sum(axis=1, min_count=1) / w.where(fwd.notna()).sum(axis=1)
        r = r.shift(1)
        r.index = A.month_end(r.index)
        return r

    spy_m = panels.benchmark["close"].reindex(dec)
    spy = (spy_m / spy_m.shift(1) - 1)
    ew_uni = fwd.where(uni).mean(axis=1).shift(1)
    vw_w = cap.where(uni)
    vw_uni = ((fwd * vw_w).sum(axis=1, min_count=1) / vw_w.where(fwd.notna()).sum(axis=1)).shift(1)
    for x in (spy, ew_uni, vw_uni):
        x.index = A.month_end(x.index)
    q_vw = A.load_osap_long_legs("quintiles_vw", ["GP", "EarningsSurprise"])
    q_ew = A.load_osap_long_legs("quintiles_ew", ["GP", "EarningsSurprise"])
    mkt, _rf = A.market_and_rf()

    def corr(r: pd.Series, osap: pd.Series) -> dict:
        _, exc, n = A.excess_corr(r, spy, osap, mkt)
        _, exc_ew, _ = A.excess_corr(r, ew_uni, osap, mkt)
        _, exc_vw, _ = A.excess_corr(r, vw_uni, osap, mkt)
        return {"vs_spy": round(exc, 3), "vs_ew_universe": round(exc_ew, 3), "vs_vw_universe": round(exc_vw, 3),
                "months": int(n)}

    res: dict = {"coverage": {}, "gp": {}, "sue": {}}
    # coverage of eligible non-financial names at month-ends
    m = uni
    nonfin = [c for c in m.columns if c not in financial]
    for lab, g in (("registered", gp_reg), ("cogs_fix", gp_fix)):
        x = at_dec(g)
        res["coverage"][lab] = {"all_eligible": round(float(x.notna().sum().sum() / m.sum().sum()), 3),
                                "non_financial": round(float(x[nonfin].notna().sum().sum() / m[nonfin].sum().sum()),
                                                       3)}
    fin_share = float(m[[c for c in m.columns if c in financial]].sum().sum() / m.sum().sum())
    res["coverage"]["financial_share_of_eligible"] = round(fin_share, 3)
    for lab, g in (("registered", gp_reg), ("cogs_fix", gp_fix)):
        for wt in ("ew", "vw"):
            for annual in (False, True):
                k = f"{lab}|{wt}|{'june_annual' if annual else 'monthly'}"
                r = leg(g, wt, annual=annual)
                res["gp"][k] = {"vs_osap_vw": corr(r, q_vw["GP"]), "vs_osap_ew": corr(r, q_ew["GP"])}
    for wt in ("ew", "vw"):
        for q in (0.8, 0.9):
            r = leg(sig["sue"], wt, q=q)
            res["sue"][f"{wt}|q{int(round((1 - q) * 100))}"] = {"vs_osap_vw": corr(r, q_vw["EarningsSurprise"]),
                                                                 "vs_osap_ew": corr(r, q_ew["EarningsSurprise"])}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "report.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    return res


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("phase", choices=["panel", "report"])
    a = ap.parse_args()
    {"panel": phase_panel, "report": phase_report}[a.phase]()


if __name__ == "__main__":
    main()
