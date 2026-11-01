"""CG-1: do House leaders' stock purchases, known only at public disclosure, predict returns? (DEV only)

  PYTHONPATH=src .venv/bin/python scripts/explore_congress.py --phase build   # parse PTRs + roster (no prices)
  PYTHONPATH=src .venv/bin/python scripts/explore_congress.py --phase map     # tickers → top-1000 (no returns)
  PYTHONPATH=src .venv/bin/python scripts/explore_congress.py --phase study [--no-log]   # run ONCE

Spec (frozen before any return was computed): research/prereg/explore_congress_leaders.md.
Inputs (downloaded once, cached under ~/alpha-bot/data/cache/congress/): the House Clerk's yearly
financial-disclosure index zips 2015–2022 (``house_fd/``), every electronically filed PTR PDF they list
(``ptr_pdfs/<zipyear>_<DocID>.pdf``), and the GPO Congressional Directory pages for the 114th–117th
Congresses (``cdir/``). ``build`` needs ``pypdf`` (``pip install --target ~/alpha-bot/data/cache/congress/
pylib pypdf``; the script adds that folder to ``sys.path``). Never touches 2023+ (HoldoutViolation).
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

CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache/congress"))
sys.path.insert(0, str(CACHE / "pylib"))

from alpha_bot.backtest import events as BE  # noqa: E402
from alpha_bot.backtest import research as R  # noqa: E402
from alpha_bot.backtest import validation as V  # noqa: E402
from alpha_bot.backtest.delisting import apply_delisting_haircut  # noqa: E402
from alpha_bot.backtest.vector import Panels, benchmark_equity, run_vector_backtest  # noqa: E402
from alpha_bot.data import congress as C  # noqa: E402
from alpha_bot.reports.metrics import compute_metrics  # noqa: E402

TX_OUT = CACHE / "house_ptr_transactions.pkl"
COV_OUT = CACHE / "house_ptr_coverage.json"
ROSTER_OUT = CACHE / "house_leaders_roster.csv"
EVENTS_OUT = CACHE / "house_purchase_events.pkl"
RESULTS_OUT = CACHE / "cg1_results.pkl"
EDGAR_TICKER_HISTORY = Path(os.path.expanduser("~/alpha-bot/data/cache/edgar/delisted.pkl"))   # data/delisted.py
CIK_MAP = Path(os.path.expanduser("~/alpha-bot/data/cache/explore/smallmid/inputs.pkl"))        # top-2000 v2 CIKs
YEARS = range(2015, 2023)
DEV_END = pd.Timestamp("2022-12-31")
H = 126                      # frozen primary horizon (sessions)
PLATEAU = (95, 158)          # ±25 %
TOP_N = 1000
COST_RT = 0.0010             # 10 bps round trip on CARs (5 bps each way)
CAR_H = (5, 20, 60, 95, 126, 158, 252)
NW_LAGS = 5
START = pd.Timestamp("2016-03-31")   # first month-end with dollar-volume ranks (Amendment A)
pd.set_option("display.width", 220)


# ------------------------------------------------------------------ build (no prices)
def _parse_one(args: tuple[str, str]) -> tuple[str, list[dict], int, str]:
    doc, path = args
    try:
        text = C.pdf_text(path)
    except Exception as e:  # noqa: BLE001 - a broken PDF is a coverage gap, not a crash
        return doc, [], 0, f"pdf_error:{type(e).__name__}"
    return doc, C.parse_ptr_text(text), C.count_tx_rows(text), ""


def roster() -> pd.DataFrame:
    rows = []
    for cong, pkg in C.CDIR_PACKAGES.items():
        com = (CACHE / "cdir" / f"{pkg}-HOUSECOMMITTEES.htm").read_text(encoding="utf-8", errors="replace")
        off = (CACHE / "cdir" / f"{pkg}-HOUSECOMMITTEES-3.htm").read_text(encoding="utf-8", errors="replace")
        for r in C.parse_cdir_officers(off, cong) + C.parse_cdir_committees(com, cong):
            rows.append({**r.__dict__, "source": C.GOVINFO_CDIR_HTML.format(
                pkg=pkg, granule="HOUSECOMMITTEES-3" if not r.committee else "HOUSECOMMITTEES")})
    df = pd.DataFrame(rows)
    df.to_csv(ROSTER_OUT, index=False)
    return df


def build() -> None:
    idx = C.ptr_index([CACHE / "house_fd" / f"{y}FD.zip" for y in YEARS])
    idx = idx[idx["FilingDate"] <= DEV_END]
    todo, status = [], {}
    for r in idx.itertuples():
        p = CACHE / "ptr_pdfs" / f"{r.zip_year}_{r.DocID}.pdf"
        if not r.efiled:
            status[r.DocID] = "scanned"
        elif p.exists():
            todo.append((r.DocID, str(p)))
        else:
            status[r.DocID] = "pdf_missing"
    rows, n_rows = [], {}
    with ProcessPoolExecutor(max_workers=6) as ex:
        for k, (doc, tx, n, err) in enumerate(ex.map(_parse_one, todo, chunksize=20)):
            status[doc] = err or ("parsed" if tx else "no_ticker_rows")
            n_rows[doc] = n
            for t in tx:
                rows.append({"DocID": doc, **t})
            if k % 500 == 0:
                print(f"[build] {k}/{len(todo)}", flush=True)
    tx = pd.DataFrame(rows).merge(idx[["DocID", "Last", "First", "StateDst", "FilingDate", "zip_year"]], on="DocID")
    tx.to_pickle(TX_OUT)
    idx["status"] = idx["DocID"].map(status)
    idx["rows_total"] = idx["DocID"].map(n_rows)
    idx["rows_ticker"] = idx["DocID"].map(tx.groupby("DocID").size()).fillna(0)
    idx["year"] = idx["FilingDate"].dt.year
    cov = {"by_year": idx.groupby("year").agg(
        ptrs=("DocID", "size"), efiled=("efiled", "sum"),
        parsed_with_tickers=("status", lambda s: int((s == "parsed").sum())),
        efiled_no_ticker_rows=("status", lambda s: int((s == "no_ticker_rows").sum())),
        missing_or_error=("status", lambda s: int(s.isin(["pdf_missing"]).sum() + s.str.startswith("pdf_error").sum())),
        rows_total=("rows_total", "sum"), rows_with_ticker=("rows_ticker", "sum")).reset_index().to_dict("records"),
        "filers_efiled": int(idx.loc[idx["efiled"], ["Last", "First", "StateDst"]].drop_duplicates().shape[0]),
        "filers_all": int(idx[["Last", "First", "StateDst"]].drop_duplicates().shape[0])}
    COV_OUT.write_text(json.dumps(cov, indent=1, default=str))
    ro = roster()
    print(pd.DataFrame(cov["by_year"]).to_string(index=False))
    print(f"[build] {len(tx)} ticker rows; tx types {tx['tx_type'].value_counts().to_dict()}; "
          f"deleted {int(tx['deleted'].sum())}; options {int(tx['is_option'].sum())}; "
          f"roster {len(ro)} rows ({ro['role'].value_counts().to_dict()})")


# ------------------------------------------------------------------ map (no returns)
def load_ud():
    import dotenv

    from alpha_bot.data.universe import load_universe
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    return load_universe(2000, tag="v2_2000")


def tag_leaders(tx: pd.DataFrame, ro: pd.DataFrame) -> pd.DataFrame:
    roster_l = [C.Leader(int(r.congress), r.role, "" if pd.isna(r.committee) else r.committee, r.name,
                         "" if pd.isna(r.state) else r.state) for r in ro.itertuples()]
    keyd = tx["tx_date"].where(tx["tx_date"].notna() & (tx["tx_date"] <= tx["FilingDate"]), tx["FilingDate"])
    tx = tx.assign(congress=[C.congress_of(d) for d in keyd])
    memo: dict = {}
    roles = []
    for f, la, st, cg in zip(tx["First"], tx["Last"], tx["StateDst"], tx["congress"], strict=True):
        k = (f, la, st, cg)
        if k not in memo:
            memo[k] = C.leader_roles(f, la, st, cg, roster_l)
        roles.append(memo[k])
    tx["leader_roles"] = [";".join(sorted({f"{r.role}:{r.committee}" if r.committee else r.role for r in x}))
                          for x in roles]
    tx["leader"] = tx["leader_roles"] != ""
    tx["party_leader"] = [any(not r.committee for r in x) for x in roles]
    return tx


def map_events() -> pd.DataFrame:
    tx = pd.read_pickle(TX_OUT)
    ro = pd.read_csv(ROSTER_OUT)
    tx = tag_leaders(tx, ro)
    buys = tx[[C.is_stock_purchase(r) for r in tx.to_dict("records")]].copy()
    buys["member"] = buys["First"].str.strip() + " " + buys["Last"].str.strip() + " " + buys["StateDst"]
    buys["ticker"] = buys["ticker"].str.replace("/", ".", regex=False).str.rstrip(".")
    ev = (buys.sort_values("amount_lo", ascending=False)
          .drop_duplicates(["member", "ticker", "FilingDate"]).sort_values("FilingDate").reset_index(drop=True))
    ud = load_ud()
    close = ud.panels.close.loc[:DEV_END]
    cal = close.index
    by_base: dict[str, list[str]] = {}
    for c in close.columns:
        by_base.setdefault(c.split("~")[0], []).append(c)
    pos = cal.searchsorted(ev["FilingDate"].to_numpy(), side="right")      # first session > filing date
    ev["entry"] = [cal[p] if p < len(cal) else pd.NaT for p in pos]
    ev["decision"] = [cal[p - 1] if 0 < p <= len(cal) else pd.NaT for p in pos]
    hist = pd.read_pickle(EDGAR_TICKER_HISTORY)[["ticker", "cik", "first_seen", "last_seen", "n_filings"]]
    hist["ticker"] = hist["ticker"].str.replace("-", ".", regex=False)
    cmap = pd.read_pickle(CIK_MAP)["meta"]["cik_map"].dropna(subset=["cik"])
    insts_by_cik: dict[int, list[str]] = {}
    for i, k in zip(cmap.index, cmap["cik"].astype(int), strict=True):
        insts_by_cik.setdefault(k, []).append(i)
    inst, rank, via = [], [], []
    ranks = ud.ranks.loc[:DEV_END]
    for tk, dec, ent in zip(ev["ticker"], ev["decision"], ev["entry"], strict=True):
        hit = None
        if pd.notna(ent) and pd.notna(dec):
            def trades(c, dec=dec, ent=ent):
                return c in close.columns and bool(np.isfinite(close.at[dec, c]) and np.isfinite(close.at[ent, c]))
            hit = C.resolve_instrument(tk, dec, by_base, trades, hist, insts_by_cik)
        inst.append(hit)
        via.append("" if hit is None else "ticker" if hit.split("~")[0] == tk else "edgar_cik")
        rk = np.nan
        if hit is not None and hit in ranks.columns:
            me = ranks.index[ranks.index <= dec]
            if len(me):
                rk = ranks.at[me[-1], hit]
        rank.append(rk)
    ev["instrument"], ev["rank"], ev["mapped_via"] = inst, rank, via
    ev["top1000"] = ev["rank"] <= TOP_N
    ev["year"] = ev["FilingDate"].dt.year
    ev["lag_days"] = (ev["FilingDate"] - ev["tx_date"]).dt.days
    ev.to_pickle(EVENTS_OUT)
    g = ev.groupby(["year", "leader"]).agg(events=("ticker", "size"), mapped=("instrument", "count"),
                                            top1000=("top1000", "sum")).unstack("leader")
    print("purchase events (member, ticker, filing date) by year × leader:\n" + g.to_string())
    role_counts = ev.loc[ev["leader"], "leader_roles"].str.split(";").explode().value_counts().head(25)
    print(f"leader roles among events: {role_counts.to_dict()}")
    print(f"distinct leader filers with events: {ev.loc[ev['leader'], 'member'].nunique()}; "
          f"all filers with events: {ev['member'].nunique()}")
    print(f"disclosure lag (filing − trade, days): median {ev['lag_days'].median():.0f}, "
          f"p90 {ev['lag_days'].quantile(0.9):.0f}, >45 days {(ev['lag_days'] > 45).mean():.1%}")
    unm = ev[ev["instrument"].isna()]["ticker"].value_counts().head(30)
    print(f"unmapped tickers (top 30): {unm.to_dict()}; mapped via {ev['mapped_via'].value_counts().to_dict()}")
    return ev


# ------------------------------------------------------------------ study
def car_stats(d: pd.DataFrame, col: str) -> dict:
    x = d[col].dropna() - COST_RT
    mu, t, g = BE.clustered_t(x, d.loc[x.index, "month"])
    return {"n": int(len(x)), "mean_net": mu, "t": t, "months": g, "median": float(x.median()) if len(x) else np.nan,
            "hit": float((x > 0).mean()) if len(x) else np.nan}


def car_table(d: pd.DataFrame, horizons=CAR_H) -> pd.DataFrame:
    return pd.DataFrame({h: car_stats(d, f"car_{h}") for h in horizons}).T


def weights_for(ev: pd.DataFrame, cal: pd.DatetimeIndex, hold: int, lag: int = 0) -> pd.DataFrame:
    """Decision-close weights: EW over names with an active window, else SPY. Window = decision rows
    [p, p + hold − 1] where p = the session before entry (+ ``lag``); fills at the next open."""
    pos_of = {d: i for i, d in enumerate(cal)}
    names = sorted(ev["instrument"].unique())
    a = np.zeros((len(cal), len(names)), dtype=bool)
    col = {n: j for j, n in enumerate(names)}
    for inst, dec in zip(ev["instrument"], ev["decision"], strict=True):
        p = pos_of[pd.Timestamp(dec)] + lag
        a[p: p + hold, col[inst]] = True
    act = pd.DataFrame(a, index=cal, columns=names)
    n = act.sum(axis=1)
    w = act.div(n.where(n > 0), axis=0).fillna(0.0)
    w["SPY"] = (n == 0).astype(float)
    return w


def portfolio(w: pd.DataFrame, panels: Panels, bps: float, rf: pd.Series | None) -> dict:
    sub = [c for c in w.columns if c != "SPY"]
    b = panels.benchmark
    opens = panels.open[sub].assign(SPY=b["open"])
    closes = panels.close[sub].assign(SPY=b["close"])
    res = run_vector_backtest(w.reindex(columns=opens.columns).fillna(0.0), opens, closes, start=START,
                              slippage_bps=bps, rebalance="daily", band=0.002)
    beq = benchmark_equity(panels, start=START, slippage_bps=bps)
    rfs = None if rf is None else rf.reindex(res.equity.index).ffill().bfill()
    m = compute_metrics(res.equity, beq, rf=rfs)
    bm = compute_metrics(beq, rf=rfs)
    f = pd.DataFrame({"ret": res.returns, "bench": beq.pct_change()}).dropna()
    return {"res": res, "eq": res.equity, "beq": beq, "m": m, "bm": bm, "frame": f,
            "spy_share": float(w.loc[START:, "SPY"].mean()),
            "avg_names": float((w.loc[START:].drop(columns="SPY") > 0).sum(axis=1).mean())}


def factor_alpha(r: pd.Series, spy: pd.Series, iwm: pd.Series, xlk: pd.Series, rf: pd.Series) -> dict:
    """OLS of r − rf on (SPY − rf), (IWM − SPY), (XLK − SPY); NW(5) t on every coefficient; alpha ×252."""
    df = pd.concat({"y": r - rf, "mkt": spy - rf, "smb": iwm - spy, "tech": xlk - spy}, axis=1).dropna()
    X = np.column_stack([np.ones(len(df)), df[["mkt", "smb", "tech"]].to_numpy()])
    y = df["y"].to_numpy()
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    u = y - X @ beta
    n, k = X.shape
    xtx_inv = np.linalg.inv(X.T @ X)
    S = (X * u[:, None]).T @ (X * u[:, None])
    for lag in range(1, NW_LAGS + 1):
        wgt = 1 - lag / (NW_LAGS + 1)
        g = (X[lag:] * u[lag:, None]).T @ (X[:-lag] * u[:-lag, None])
        S += wgt * (g + g.T)
    se = np.sqrt(np.diag(xtx_inv @ S @ xtx_inv))
    names = ["alpha", "mkt", "smb", "tech"]
    out = {f"{nm}": float(b) for nm, b in zip(names, beta, strict=True)}
    out.update({f"t_{nm}": float(b / s) for nm, b, s in zip(names, beta, se, strict=True)})
    out["alpha_ann"] = out["alpha"] * 252
    out["n"] = int(n)
    # CAPM only
    Xc = X[:, :2]
    bc, *_ = np.linalg.lstsq(Xc, y, rcond=None)
    out["capm_alpha_ann"], out["capm_beta"] = float(bc[0] * 252), float(bc[1])
    return out


def _etf_closes(symbols: list[str], cal: pd.DatetimeIndex) -> pd.DataFrame:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import explore_events as X  # noqa: PLC0415  (shared ETF bar cache of the event harness)
    bars = X.etf_bars(symbols, cal)
    return pd.DataFrame({s: bars[s]["close"] for s in symbols})


def run_study(do_log: bool) -> None:
    ev = pd.read_pickle(EVENTS_OUT)
    ud = load_ud()
    panels, _ = R.clip_to_dev(ud.panels)
    panels.meta = {**panels.meta, "calendar": panels.index}
    panels, delist = apply_delisting_haircut(panels, ud.raw_close.loc[: panels.index[-1]])
    panels, bench_note = R._total_return_benchmark(panels, "")
    cal = panels.index
    uni = f"house_ptr_efiled_2016-2022 x alpaca_top2000v2_rank<=1000_{ud.info.get('end', '')}+haircut30"
    d = ev[ev["top1000"] & ev["instrument"].notna() & (ev["decision"] >= START)].copy()
    d["bench"] = "SPY"
    d["month"] = pd.to_datetime(d["entry"]).dt.to_period("M").astype(str)
    bo = pd.DataFrame({"SPY": panels.benchmark["open"]})
    bc = pd.DataFrame({"SPY": panels.benchmark["close"]})
    raw = ud.raw_close.loc[: cal[-1]]
    cars = BE.event_cars(d, panels.open, panels.close, bo, bc, CAR_H, raw_close=raw)
    lagged = d.assign(entry=[cal[min(cal.get_loc(e) + 2, len(cal) - 1)] for e in d["entry"]])
    cars_lag = BE.event_cars(lagged, panels.open, panels.close, bo, bc, (H,), raw_close=raw)
    cars = cars[cars["ok"]]
    L, A = cars[cars["leader"]], cars
    NL = cars[~cars["leader"]]
    print(f"[study] events in top-{TOP_N} from {START.date()}: {len(d)} (leaders {int(d['leader'].sum())}); "
          f"with CAR ok {len(cars)}; dropped {len(d) - len(cars)}; bench {bench_note}")
    tabs = {"leaders": car_table(L), "all_members": car_table(A), "non_leaders": car_table(NL),
            "party_leaders": car_table(cars[cars["party_leader"]]),
            "committee_only": car_table(cars[cars["leader"] & ~cars["party_leader"]])}
    for k, t in tabs.items():
        print(f"\n=== net CAR vs SPY [d+1, d+h] (10 bps rt), {k}, month-clustered t:\n"
              + t.to_string(float_format=lambda x: f"{x:+.4f}"))
    dl = cars.dropna(subset=[f"car_{H}"])
    diff, t_diff, _ = BE.clustered_diff_t(dl[f"car_{H}"], dl["leader"], dl["month"])
    print(f"\nleaders − non-leaders CAR_{H}: {diff:+.4f} (t {t_diff:+.2f})")
    cl = cars_lag[cars_lag["ok"]]
    lag_tab = {k: car_stats(cl[m], f"car_{H}") for k, m in
               (("leaders", cl["leader"]), ("all_members", cl["leader"] | ~cl["leader"]))}
    print(f"lag +2 sessions CAR_{H}: {lag_tab}")
    per_year = (cars.assign(net=cars[f"car_{H}"] - COST_RT).groupby(["year", "leader"])["net"]
                .agg(["size", "mean"]).unstack("leader"))
    print("\nper year (net CAR_126):\n" + per_year.to_string(float_format=lambda x: f"{x:+.4f}"))
    top_names = L["ticker"].value_counts().head(15).to_dict()
    top_members = L["member"].value_counts().head(10).to_dict()
    print(f"leader events by ticker (top 15): {top_names}\nby member (top 10): {top_members}")

    # ---------------------------------------------------------------- portfolios
    rf = R.resolve_rf("auto", panels, cal)
    lev = d[d["leader"]]
    runs = {}
    for hold in (H, *PLATEAU):
        runs[(f"leaders_H{hold}", 5.0)] = portfolio(weights_for(lev, cal, hold), panels, 5.0, rf)
    runs[(f"leaders_H{H}", 10.0)] = portfolio(weights_for(lev, cal, H), panels, 10.0, rf)
    runs[(f"all_H{H}", 5.0)] = portfolio(weights_for(d, cal, H), panels, 5.0, rf)
    runs[(f"leaders_H{H}_lag2", 5.0)] = portfolio(weights_for(lev, cal, H, lag=2), panels, 5.0, rf)
    etf = _etf_closes(["IWM", "XLK"], cal)
    spy_r = panels.benchmark["close"].pct_change()
    rows = {}
    for (k, bps), p in runs.items():
        f = p["frame"]
        x = f["ret"] - f["bench"]
        fa = factor_alpha(f["ret"], spy_r.reindex(f.index), etf["IWM"].pct_change().reindex(f.index),
                          etf["XLK"].pct_change().reindex(f.index), rf.reindex(f.index).ffill().bfill())
        rows[f"{k}@{bps:g}"] = {
            "sharpe_xtbill": p["m"].sharpe_excess, "spy_sharpe_xtbill": p["bm"].sharpe_excess,
            "cagr": p["m"].cagr, "spy_cagr": p["bm"].cagr, "vol": p["m"].volatility, "max_dd": p["m"].max_drawdown,
            "spy_dd": p["bm"].max_drawdown, "beta": p["m"].beta, "turnover": p["res"].annual_turnover,
            "spy_share": p["spy_share"], "avg_names": p["avg_names"],
            "psr_excess_spy": R.probabilistic_sharpe(R.sharpe_per_period(x), len(x), *R.return_moments(x)),
            "xs_ann": float(x.mean() * 252), "te": float(x.std() * np.sqrt(252)),
            "ff_alpha_ann": fa["alpha_ann"], "t_ff_alpha": fa["t_alpha"], "b_mkt": fa["mkt"], "b_smb": fa["smb"],
            "b_tech": fa["tech"], "capm_alpha_ann": fa["capm_alpha_ann"], "capm_beta": fa["capm_beta"]}
    tbl = pd.DataFrame(rows).T
    print(f"\n== Portfolios (start decision close {START.date()}, SPY same dates)\n"
          + tbl.to_string(float_format=lambda v: f"{v:+.4f}"))
    base = runs[(f"leaders_H{H}", 5.0)]
    py = R.per_year_metrics(base["eq"], base["beq"])
    print("\n== Per year, leaders H126 @5 bps/side\n" + py.to_string(float_format=lambda v: f"{v:+.4f}"))
    fam = {k: runs[(k, 5.0)]["frame"] for k in (f"leaders_H{H}", *(f"leaders_H{h}" for h in PLATEAU))}
    spa = V.spa_test(V.excess_matrix(fam), n_boot=5000, seed=0)
    print(f"\n== SPA (excess vs SPY, K={len(fam)}): {spa}")

    out = {"tabs": tabs, "diff": (diff, t_diff), "lag": lag_tab, "per_year": per_year, "table": tbl, "py": py,
           "spa": spa, "cars": cars, "top_names": top_names, "top_members": top_members,
           "returns": {f"{k}@{b:g}": p["frame"] for (k, b), p in runs.items()}}
    if not do_log:
        pd.to_pickle(out, RESULTS_OUT)
        print("--no-log: nothing written to the registry")
        return
    notes = f"CG-1 prereg explore_congress_leaders.md {bench_note}".strip()
    logged = {}
    for (k, bps), p in runs.items():
        kind = "stress" if bps != 5.0 else "exploration"
        hold = int(k.split("_H")[1].split("_")[0])
        params = {"signal": k.split("_H")[0], "hold": hold, "top_n": TOP_N, "lag_extra": 2 if "lag2" in k else 0,
                  "fallback": "SPY", "weighting": "EW daily"}
        row = R._metrics_row("congress_leaders" if k.startswith("leaders") else "congress_all_members", params, kind,
                             p["eq"], p["beq"], p["m"], p["bm"], p["res"], bps, uni, f"{notes} [{k}]")
        logged[(k, bps)] = R.log_trial(row, returns=p["frame"])
    t = tabs["leaders"].loc[H]
    R.log_trial({"strategy": "congress_leaders_car", "kind": "exploration",
                 "params": {"hold": H, "top_n": TOP_N, "cost_rt_bps": 10, "entry": "open of 1st session after filing"},
                 "period_start": str(d["entry"].min().date()), "period_end": str(d["entry"].max().date()),
                 "n_obs": int(t["n"]), "universe": uni,
                 "notes": (f"CG-1 event study: leaders net CAR_{H} {t['mean_net']:+.4f} t {t['t']:+.2f} "
                           f"(n {int(t['n'])}); all members {tabs['all_members'].loc[H, 'mean_net']:+.4f} "
                           f"t {tabs['all_members'].loc[H, 't']:+.2f}; leaders−non {diff:+.4f} t {t_diff:+.2f}; "
                           "descriptive row, no return series")})
    s5 = V.summarize(logged[(f"leaders_H{H}", 5.0)], returns=base["frame"]["ret"], bench=base["frame"]["bench"],
                     turnover=base["res"].annual_turnover, cost_bps=10.0)
    b20 = runs[(f"leaders_H{H}", 10.0)]
    fa = tbl.loc[f"leaders_H{H}@5"]
    bars = {
        "car_mean_gt0_t_ge_2": bool(t["mean_net"] > 0 and t["t"] >= 2.0),
        "leaders_minus_nonleaders_gt0": bool(diff > 0),
        "psr_excess_ge_0.80": bool(s5["psr_excess"] >= 0.80),
        "dsr_gt_0.95": bool(s5["dsr_registry"] > 0.95),
        "spa_c_le_0.10": bool(spa.p_spa_consistent <= 0.10),
        "speed_limit_excess": bool(s5["speed_limit_excess"].passes),
        "sharpe_xtbill_gt_spy_at_20rt": bool(b20["m"].sharpe_excess > b20["bm"].sharpe_excess),
        "ff_alpha_gt0_t_ge_2": bool(fa["ff_alpha_ann"] > 0 and fa["t_ff_alpha"] >= 2.0),
        "plateau_psr_ge_0.70": bool((tbl.loc[[f"leaders_H{h}@5" for h in PLATEAU], "psr_excess_spy"] >= 0.70).all()),
    }
    bars["PROMISING"] = all(bars.values())
    print("\n== Validation\n" + json.dumps({k: str(v) for k, v in s5.items()}, indent=1))
    print("\n== Bars\n" + json.dumps(bars, indent=1))
    out.update({"bars": bars, "summary": s5, "registry_n": R.trial_stats()[0]})
    pd.to_pickle(out, RESULTS_OUT)
    print(f"saved {RESULTS_OUT}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["build", "map", "study"], required=True)
    ap.add_argument("--no-log", action="store_true")
    a = ap.parse_args()
    if a.phase == "build":
        build()
    elif a.phase == "map":
        map_events()
    else:
        run_study(not a.no_log)


if __name__ == "__main__":
    main()
