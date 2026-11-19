"""TMB-I: run the pre-registered investable TM-B test ONCE (`research/prereg/tmb-investable.md`).

    PYTHONPATH=src .venv/bin/python scripts/tmb_investable.py --dry-run   # checks + coverage only, no returns
    PYTHONPATH=src .venv/bin/python scripts/tmb_investable.py --log       # the one real run

Spec: value-weighted top-decile 12-1 momentum of the point-in-time top 1000 (dollar-volume rank ≤ 1000 of the
top-2000 v2 dq1 build, −30% delisting haircut), point-in-time market caps from SEC filings, monthly, exposure
min(1, 20% / σ̂₁₂₆) of the unscaled portfolio's own realized vol, rest in DTB3 T-bills. Step 1 = tracking gate vs
French `Hi PRIOR` (T1 corr ≥ 0.80, T2 market-relative corr ≥ 0.60); only if it passes, step 2 = the 8-config DEV
return test vs SPY at 10 bps (+ main at 20 bps). Applies the research runner's rules itself (prereg + script
committed and clean, prereg sha256 locked in `research/prereg_runs.csv`, `ALPHA_BOT_RESEARCH_ONLY=1`, DEV clip).
Everything is computed first, then logged, then printed. Erratum (2026-11-19): the first `--log` run held VSLR at
38% on 2020-08-31 (an XBRL share count 1,000× too large); the low-turnover bound in `turnover_implausible` fixes it,
and the corrected run is logged as `kind="rerun"` (same prereg). Output: registry rows and
`research/results/tmb-investable.json` (the write-up `.md` is written by hand from it). Never touches the holdout.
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
from alpha_bot.backtest import validation as V
from alpha_bot.backtest.vector import Panels

REPO = Path(__file__).resolve().parents[1]
PREREG = REPO / "research" / "prereg" / "tmb-investable.md"
ID, FAMILY = "tmb-investable", "tmb_investable"
CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache"))
SMALLMID = CACHE / "explore" / "smallmid"
FACTS_DIR = CACHE / "edgar" / "companyfacts"
LAST = pd.Timestamp("2022-12-31")
HOLDOUT = pd.Timestamp("2023-01-01")
CASH = "CASH"
TOP = 1000
BPS, STRESS_BPS, GATE_BPS = 10.0, 20.0, 10.0
MAX_STALE = pd.Timedelta(days=456)
CAP_MIN, CAP_MAX = 50e6, 4e12
T1_MIN, T2_MIN = 0.80, 0.60
TRACK_MONTHS = ("2017-02-01", "2022-12-31")
PERIODIC = {"10-K", "10-K/A", "10-Q", "10-Q/A", "10-KT", "10-KT/A", "20-F", "20-F/A", "40-F", "40-F/A"}
BASE = {"decile": 0.10, "target_vol": 0.20, "vol_window": 126}
FAMILY_CFG = {
    "main": BASE,
    "decile=0.075": {**BASE, "decile": 0.075}, "decile=0.125": {**BASE, "decile": 0.125},
    "target_vol=0.15": {**BASE, "target_vol": 0.15}, "target_vol=0.25": {**BASE, "target_vol": 0.25},
    "vol_window=95": {**BASE, "vol_window": 95}, "vol_window=158": {**BASE, "vol_window": 158},
    "unscaled": {**BASE, "target_vol": None},
}
NEIGHBOURS = [k for k in FAMILY_CFG if k not in ("main", "unscaled")]


# ===================================================================== pure helpers (unit-tested)
def monthly(r: pd.Series) -> pd.Series:
    """Compound daily decimal returns into calendar months (month-end index)."""
    r = r.dropna()
    m = (1.0 + r).groupby(r.index.to_period("M")).prod() - 1.0
    m.index = m.index.to_timestamp("M")
    return m


def tracking_stats(port: pd.Series, hi: pd.Series, mkt: pd.Series) -> dict:
    """Monthly tracking of `port` vs French `hi` (both vs the market `mkt`); common months only."""
    df = pd.concat({"p": port, "h": hi, "m": mkt}, axis=1).dropna()
    d = df["p"] - df["h"]
    beta = float(np.cov(df["p"], df["h"])[0, 1] / df["h"].var())
    t1 = float(df["p"].corr(df["h"]))
    t2 = float((df["p"] - df["m"]).corr(df["h"] - df["m"]))
    return {"n_months": len(df), "start": str(df.index[0].date()), "end": str(df.index[-1].date()),
            "t1_corr": t1, "t2_corr_mkt_relative": t2, "mkt_corr_with_hi": float(df["m"].corr(df["h"])),
            "te_ann": float(d.std() * math.sqrt(12)), "beta_on_hi": beta, "mean_diff_ann": float(d.mean() * 12),
            "port_ann": float(df["p"].mean() * 12), "hi_ann": float(df["h"].mean() * 12),
            "mkt_ann": float(df["m"].mean() * 12),
            "t1_pass": t1 >= T1_MIN, "t2_pass": t2 >= T2_MIN, "pass": bool(t1 >= T1_MIN and t2 >= T2_MIN)}


def latest_fact(facts: pd.DataFrame, d: pd.Timestamp) -> pd.Series | None:
    """Point-in-time pick: filed ≤ d − 1 day, period end within MAX_STALE of d; latest end, then tag
    priority `prio` (if present), then shortest duration, then latest filing. `facts` columns: val, end, filed, days
    (NaN for instants)."""
    if facts is None or facts.empty:
        return None
    f = facts[(facts["filed"] <= d - pd.Timedelta(days=1)) & (facts["end"] >= d - MAX_STALE) & (facts["end"] <= d)]
    if f.empty:
        return None
    pr = f["prio"] if "prio" in f.columns else 0
    f = f.assign(_dur=f["days"].fillna(0), _prio=pr).sort_values(["end", "_prio", "_dur", "filed"],
                                                                 ascending=[False, True, True, False])
    return f.iloc[0]


WAVG_TAGS = ("WeightedAverageNumberOfSharesOutstandingBasic", "WeightedAverageNumberOfShareOutstandingBasicAndDiluted",
             "WeightedAverageNumberOfDilutedSharesOutstanding")
FPI_FORMS = {"20-F", "20-F/A", "40-F", "40-F/A"}


def parse_fallback_facts(raw: dict) -> dict[str, pd.DataFrame]:
    """From a companyfacts JSON: weighted-average share counts (`WAVG_TAGS`, shares; `prio` = tag order), dei
    EntityPublicFloat (USD), and every periodic filing's (filed, form) for the foreign-filer test."""
    facts = raw.get("facts", {})
    out = {}
    for key, specs, unit in (("basic", [("us-gaap", t) for t in WAVG_TAGS], "shares"),
                             ("float", [("dei", "EntityPublicFloat")], "USD")):
        rows = []
        for prio, (tax, tag) in enumerate(specs):
            for e in facts.get(tax, {}).get(tag, {}).get("units", {}).get(unit, []):
                if e.get("form") in PERIODIC and e.get("val") is not None:
                    rows.append({"val": float(e["val"]), "end": e["end"], "start": e.get("start"),
                                 "filed": e["filed"], "prio": prio})
        df = pd.DataFrame(rows, columns=["val", "end", "start", "filed", "prio"])
        for c in ("end", "start", "filed"):
            df[c] = pd.to_datetime(df[c])
        df["days"] = (df["end"] - df["start"]).dt.days
        out[key] = df[df["val"] > 0].reset_index(drop=True)
    forms = [(e["filed"], e["form"]) for tax in facts.values() for tag in tax.values()
             for es in tag.get("units", {}).values() for e in es if e.get("form") in PERIODIC]
    f = pd.DataFrame(sorted(set(forms)), columns=["filed", "form"])
    f["filed"] = pd.to_datetime(f["filed"])
    out["forms"] = f.sort_values(["filed", "form"]).reset_index(drop=True)
    return out


def foreign_filer(forms: pd.DataFrame | None, d: pd.Timestamp) -> bool:
    """True if the latest periodic filing known at d (filed ≤ d − 1) is a 20-F / 40-F (foreign private issuer:
    outside CRSP share codes 10/11, and its 20-F share count is in ordinary shares, not ADSs)."""
    if forms is None or forms.empty:
        return False
    f = forms[forms["filed"] <= d - pd.Timedelta(days=1)]
    if f.empty:
        return False
    last = f[f["filed"] == f["filed"].iloc[-1]]["form"]
    return bool(last.isin(FPI_FORMS).any())


def turnover_implausible(cap: float, median_dollar_volume: float, max_daily: float = 0.5,
                         min_daily: float = 1e-4) -> bool:
    """A median daily dollar volume above `max_daily` × cap (prereg Amendment A), or below `min_daily` × cap
    (erratum 2026-11-19, after the first run: VSLR's 2020-08 10-Q share count was 1,000× too large, $3.9 T cap at
    0.0014%/day turnover), means the share count is in the wrong unit."""
    if not (math.isfinite(median_dollar_volume) and cap > 0):
        return False
    t = median_dollar_volume / cap
    return bool(t > max_daily or t < min_daily)


def plausible(cap: float) -> bool:
    return bool(math.isfinite(cap) and CAP_MIN <= cap <= CAP_MAX)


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
def add_cash(panels: Panels) -> Panels:
    from alpha_bot.data import longhist
    cash = longhist.load_long_history([CASH], end=R.DEV[1])[CASH]
    lvl = cash["close"].reindex(panels.index.union(cash.index)).ffill().reindex(panels.index)
    f = {k: getattr(panels, k).assign(**{CASH: lvl}) for k in ("open", "high", "low", "close")}
    f["volume"] = panels.volume.assign(**{CASH: 0.0})
    uni = panels.universe.assign(**{CASH: False})
    return Panels(**f, universe=uni, benchmark=panels.benchmark, meta=dict(panels.meta))


def load_panels() -> dict:
    import dotenv

    from alpha_bot.backtest.delisting import apply_delisting_haircut
    from alpha_bot.data.universe import load_universe
    from alpha_bot.strategies.smallmid import rank_band_mask
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    ud = load_universe(2000, tag="v2_2000")
    full, _ = R.clip_to_dev(ud.panels)
    ranks = ud.ranks.loc[ud.ranks.index <= R.DEV[1]]
    mask = rank_band_mask(ranks, full.index, 1, TOP).reindex(columns=full.close.columns, fill_value=False)
    mask = mask & full.universe.reindex(full.index).fillna(False).astype(bool)
    keep = [c for c in full.close.columns if bool(mask[c].any())]
    sub = Panels(**{k: getattr(full, k)[keep] for k in ("open", "high", "low", "close", "volume")},
                 universe=mask[keep], benchmark=full.benchmark, meta={**full.meta, "calendar": full.index})
    raw = ud.raw_close.loc[: full.index[-1], keep]
    adj = sub.close.copy()                       # before the haircut bar: for split ratios / float roll-forward
    panels, delist = apply_delisting_haircut(sub, raw)
    panels = add_cash(panels)
    uni = f"alpaca_top2000v2_ranks1-{TOP}_mdv60_px5_{ud.info.get('end', '')}+dq1+haircut30+CASH(DTB3)"
    return {"panels": panels, "raw": raw, "adj": adj, "ranks": ranks[keep], "uni": uni, "delist": delist}


def build_mcap(D: dict) -> tuple[pd.DataFrame, dict]:
    """Point-in-time market caps (decision dates × instruments) per prereg §4, plus coverage stats."""
    from alpha_bot.data.stock_inputs import split_ratio
    from alpha_bot.strategies.library import month_end_decisions
    panels, raw, adj, ranks = D["panels"], D["raw"], D["adj"], D["ranks"]
    dec = month_end_decisions(panels)
    cm = pd.read_pickle(SMALLMID / "inputs.pkl")["meta"]["cik_map"]["cik"]
    fund = pd.read_pickle(SMALLMID / "fundamentals_panel_dev_v2_2000.pkl")[["shares_out", "shares_out_end"]]
    fund = fund[fund.index.get_level_values("date") <= R.DEV[1]]
    fdates = pd.DatetimeIndex(fund.index.get_level_values("date").unique()).sort_values()
    fb_cache: dict[int, dict] = {}

    def fallback(cik: int) -> dict:
        if cik not in fb_cache:
            p = FACTS_DIR / f"CIK{cik:010d}.json"
            fb_cache[cik] = parse_fallback_facts(json.loads(p.read_text())) if p.exists() else {}
        return fb_cache[cik]

    cols = [c for c in panels.close.columns if c != CASH]
    caps = pd.DataFrame(np.nan, index=dec, columns=cols)
    dv = (adj[cols] * panels.volume[cols]).rolling(60, min_periods=20).median()
    src_count = {"shares_out": 0, "basic_wavg": 0, "public_float": 0, "none": 0, "implausible": 0,
                 "turnover_implausible": 0, "foreign_filer": 0, "dup_cik_dropped": 0, "no_cik": 0}
    fpi_names: set[str] = set()
    for d in dec:
        el = panels.universe.loc[d, cols] & panels.close.loc[d, cols].notna()
        names = el[el].index
        fd = fdates[fdates.to_period("M") == d.to_period("M")]
        frow = fund.xs(fd[0], level="date") if len(fd) else pd.DataFrame(columns=fund.columns)
        rk = ranks.loc[:d].iloc[-1] if len(ranks.loc[:d]) else pd.Series(dtype=float)
        by_cik: dict[int, list[str]] = {}
        for s in names:
            c = cm.get(s)
            if c is None or pd.isna(c):
                src_count["no_cik"] += 1
                continue
            by_cik.setdefault(int(c), []).append(s)
        for cik, insts in by_cik.items():
            insts = sorted(insts, key=lambda s: (rk.get(s, np.inf) if pd.notna(rk.get(s, np.nan)) else np.inf, s))
            src_count["dup_cik_dropped"] += len(insts) - 1
            s = insts[0]
            fb = fallback(cik)
            if foreign_filer(fb.get("forms"), d):
                src_count["foreign_filer"] += 1
                fpi_names.add(s)
                continue
            px = float(raw.at[d, s]) if pd.notna(raw.at[d, s]) else float("nan")
            cap, src = float("nan"), "none"
            if cik in frow.index and pd.notna(frow.at[cik, "shares_out"]) and frow.at[cik, "shares_out"] > 0 \
                    and pd.notna(frow.at[cik, "shares_out_end"]):
                e = pd.Timestamp(frow.at[cik, "shares_out_end"])
                r = split_ratio(raw[s], adj[s], e, d)
                cap, src = float(frow.at[cik, "shares_out"]) * (r if math.isfinite(r) and r > 0 else 1.0) * px, \
                    "shares_out"
            if not math.isfinite(cap):
                b = latest_fact(fb.get("basic"), d)
                if b is not None:
                    r = split_ratio(raw[s], adj[s], pd.Timestamp(b["end"]), d)
                    cap, src = float(b["val"]) * (r if math.isfinite(r) and r > 0 else 1.0) * px, "basic_wavg"
                else:
                    fl = latest_fact(fb.get("float"), d)
                    if fl is not None:
                        a0 = adj[s].loc[: pd.Timestamp(fl["end"])].dropna()
                        if len(a0):
                            cap, src = float(fl["val"]) * float(adj.at[d, s]) / float(a0.iloc[-1]), "public_float"
            if not math.isfinite(cap):
                src_count["none"] += 1
                continue
            if not plausible(cap):
                src_count["implausible"] += 1
                continue
            if turnover_implausible(cap, float(dv.at[d, s])):
                src_count["turnover_implausible"] += 1
                continue
            src_count[src] += 1
            caps.at[d, s] = cap
    stats = {"decisions": len(dec), "first": str(dec[0].date()), "last": str(dec[-1].date()), **src_count,
             "eligible_with_cap_per_decision": {str(d.date()): int(caps.loc[d].notna().sum())
                                                for d in dec[:: max(1, len(dec) // 8)]},
             "foreign_filers_excluded_names": len(fpi_names)}
    for d in (pd.Timestamp("2017-01-31"), pd.Timestamp("2020-12-31"), pd.Timestamp("2022-12-30")):
        dd = dec[dec <= d][-1]
        top = caps.loc[dd].dropna().sort_values(ascending=False).head(10)
        stats[f"top10_caps_{dd.date()}"] = {k: round(v / 1e9, 1) for k, v in top.items()}
    return caps, stats


def french_monthly() -> tuple[pd.Series, pd.Series]:
    from alpha_bot.data import deephist as dh
    c = dh._Cache(None, None, print)

    def get(name):
        x = dh.parse_french_daily(c.get(f"french_{name}", lambda d: d.french(name))) / 100.0
        return x[x.index <= LAST]
    mom = get("10_Portfolios_Prior_12_2_Daily")
    assert mom.columns[-1] == "Hi PRIOR", mom.columns
    ff = get("F-F_Research_Data_Factors_daily")
    return monthly(mom["Hi PRIOR"]), monthly(ff["Mkt-RF"] + ff["RF"])


# ===================================================================== runs
def make(cfg: dict):
    from alpha_bot.strategies.tmb_investable import VWMomentumDecileVolBrake
    return VWMomentumDecileVolBrake(**cfg)


def common_start(panels: Panels, fund: dict) -> tuple[pd.Timestamp, dict]:
    firsts = {}
    for k, cfg in FAMILY_CFG.items():
        _, expo = make(cfg).decision_weights(panels, fund)
        firsts[k] = expo.dropna().index[0]
    return max(firsts.values()), {k: str(v.date()) for k, v in firsts.items()}


def frame(run: R.DevRun) -> pd.DataFrame:
    return pd.DataFrame({"ret": run.returns, "bench": run.bench_equity.pct_change()}).dropna()


def psr_excess(f: pd.DataFrame) -> float:
    d = f["ret"] - f["bench"]
    return R.probabilistic_sharpe(R.sharpe_per_period(d), len(d), *R.return_moments(d))


def run_stats(r: R.DevRun) -> dict:
    f = frame(r)
    w = r.result.weights
    return {"sharpe_xtbill": r.metrics.sharpe_excess, "spy_sharpe_xtbill": r.bench_metrics.sharpe_excess,
            "cagr": r.metrics.cagr, "spy_cagr": r.bench_metrics.cagr, "max_dd": r.metrics.max_drawdown,
            "spy_dd": r.bench_metrics.max_drawdown, "vol": r.metrics.volatility, "beta": r.metrics.beta,
            "turnover": r.result.annual_turnover, "psr_excess": psr_excess(f),
            "ann_excess": float((f["ret"] - f["bench"]).mean() * 252),
            "te": float((f["ret"] - f["bench"]).std() * math.sqrt(252)),
            "cash_avg": float(w[CASH].mean()) if CASH in w else 0.0,
            "n_names_avg": float((w.drop(columns=[CASH], errors="ignore") > 1e-6).sum(axis=1).mean()),
            "start": str(r.equity.index[0].date()), "end": str(r.equity.index[-1].date())}


def clean(x: Any) -> Any:
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, list | tuple):
        return [clean(v) for v in x]
    if isinstance(x, np.generic):
        return x.item()
    if isinstance(x, pd.Timestamp):
        return str(x.date())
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
    D = load_panels()
    panels = D["panels"]
    if panels.index.max() >= HOLDOUT:
        raise R.HoldoutViolation("panels reach the holdout")
    caps, cov = build_mcap(D)
    fund = {"mcap": caps}
    hi_m, mkt_m = french_monthly()
    if a.dry_run:   # coverage only: no return statistic is computed or printed
        print(json.dumps(clean({"prereg_commit": commit, "rerun": rerun, "universe": D["uni"],
                                "panels": [str(panels.index[0].date()), str(panels.index[-1].date())],
                                "instruments": len(panels.symbols) - 1,
                                "haircut": int((D["delist"]["reason"] != "").sum()), "mcap_coverage": cov,
                                "french_hi": [str(hi_m.index[0].date()), str(hi_m.index[-1].date())]}), indent=1))
        return 0
    from alpha_bot.research import runner as RN
    now = datetime.now(UTC).isoformat(timespec="seconds")
    note0 = f"[prereg:{ID}@{pr.sha256[:12]}] [family:{FAMILY}]"

    # ---- step 1: tracking gate (unscaled main, gross, realized series)
    dw, real = make({**BASE, "target_vol": None}).unscaled(panels, fund)
    port_m = monthly(real).loc[TRACK_MONTHS[0]:TRACK_MONTHS[1]]
    tr = tracking_stats(port_m, hi_m, mkt_m)
    n_names = float(np.mean([len(w) for w in dw.values()]))
    tr["avg_names"] = n_names
    res: dict[str, Any] = {"id": ID, "family": FAMILY, "prereg": rel, "prereg_sha256": pr.sha256,
                           "prereg_commit": commit, "code_commit": RN.head_sha(RN.repo_root_of(PREREG)),
                           "run_at": now, "rerun": rerun, "universe": D["uni"], "mcap_coverage": cov,
                           "tracking": tr}
    rows = []
    track_row = {"strategy": "tmb_investable_vw_top1000_tracking", "params": {**BASE, "target_vol": None,
                 "check": "monthly corr vs French Hi PRIOR", "t1_min": T1_MIN, "t2_min": T2_MIN},
                 "kind": "rerun" if rerun else "dev", "period_start": tr["start"], "period_end": tr["end"],
                 "n_obs": tr["n_months"], "universe": D["uni"],
                 "notes": (f"{ID} step 1 tracking gate: T1 corr {tr['t1_corr']:.3f} (≥ {T1_MIN}), T2 mkt-relative "
                           f"corr {tr['t2_corr_mkt_relative']:.3f} (≥ {T2_MIN}), TE {tr['te_ann']:.3f}, beta "
                           f"{tr['beta_on_hi']:.2f} → {'PASS' if tr['pass'] else 'FAIL'}; gross, no Sharpe {note0}")}
    if not tr["pass"]:
        rows.append(R.log_trial(track_row))
        res["verdict"] = "FAIL (tracking gate)"
        RN.record_run(pr, rel, commit, R.research_dir(), "FAIL", now)
        res["registry_n_after"] = R.trial_stats()[0]
        (REPO / "research" / "results" / f"{ID}.json").write_text(json.dumps(clean(res), indent=1) + "\n")
        print(json.dumps(clean(res), indent=1))
        return 0

    # ---- step 2: return test
    start, firsts = common_start(panels, fund)
    res["common_start"], res["first_valid_decision"] = str(start.date()), firsts
    runs: dict[str, R.DevRun] = {}
    for k, cfg in FAMILY_CFG.items():
        runs[k] = R.run_dev(make(cfg), panels, fundamentals=fund, start=start, slippage_bps=BPS, log=False,
                            universe=D["uni"])
        print(f"ran {k}", flush=True)
    runs["main@20"] = R.run_dev(make(BASE), panels, fundamentals=fund, start=start, slippage_bps=STRESS_BPS,
                                log=False, universe=D["uni"])
    for r in runs.values():
        if r.equity.index.max() >= HOLDOUT:
            raise R.HoldoutViolation("a run produced rows inside the holdout")
    stats = {k: run_stats(r) for k, r in runs.items()}
    fam = {k: frame(runs[k]) for k in FAMILY_CFG}
    rf = R.resolve_rf("auto", None, runs["main"].returns.index)
    spa = V.spa_test(V.excess_matrix(fam), n_boot=5000, seed=0)
    spa_vm = V.spa_test(V.excess_matrix(fam, "vol_matched_rf", rf=rf), n_boot=5000, seed=0, mode="vol_matched_rf")
    per_year = R.per_year_metrics(runs["main"].equity, runs["main"].bench_equity)
    per_year_unscaled = R.per_year_metrics(runs["unscaled"].equity, runs["unscaled"].bench_equity)

    # ---- log everything, then judge
    rows.append(R.log_trial(track_row))
    _, bench_tag = R._total_return_benchmark(panels, "")
    logged = {}
    for k, r in runs.items():
        kind = "rerun" if rerun else ("stress" if k == "main@20" else "dev")
        bps = STRESS_BPS if k == "main@20" else BPS
        note = f"{ID} [{k}] common window from {start.date()} @{bps:g} bps {bench_tag} {note0}".strip()
        row = R._metrics_row(r.strategy, r.params, kind, r.equity, r.bench_equity, r.metrics, r.bench_metrics,
                             r.result, bps, D["uni"], note)
        logged[k] = R.log_trial(row, returns=frame(r))
    m, f = runs["main"], fam["main"]
    s10 = V.summarize(logged["main"], returns=f["ret"], bench=f["bench"], turnover=m.result.annual_turnover,
                      cost_bps=GATE_BPS)
    b20 = runs["main@20"]
    sm = stats["main"]
    bars = {
        "spa_p<=0.10": (spa.p_spa_consistent, spa.p_spa_consistent <= 0.10),
        "cagr>spy": (f"{sm['cagr']:.4f} vs {sm['spy_cagr']:.4f}", sm["cagr"] > sm["spy_cagr"]),
        "|maxdd|<=|spy|": (f"{sm['max_dd']:.4f} vs {sm['spy_dd']:.4f}", abs(sm["max_dd"]) <= abs(sm["spy_dd"])),
        "speed_limit@10_excess": (str(s10["speed_limit_excess"]), bool(s10["speed_limit_excess"].passes)),
        "sharpe_tbill@20>spy": (f"{b20.metrics.sharpe_excess:.3f} vs {b20.bench_metrics.sharpe_excess:.3f}",
                                b20.metrics.sharpe_excess > b20.bench_metrics.sharpe_excess),
        "psr_excess>=0.80": (round(sm["psr_excess"], 4), sm["psr_excess"] >= 0.80),
        "neighbours_psr>=0.70": ({k: round(stats[k]["psr_excess"], 3) for k in NEIGHBOURS},
                                 all(stats[k]["psr_excess"] >= 0.70 for k in NEIGHBOURS)),
    }
    verdict = "PASS" if all(ok for _, ok in bars.values()) else "FAIL"
    too_good = sm["ann_excess"] > 0.05 or sm["sharpe_xtbill"] > 1.2
    RN.record_run(pr, rel, commit, R.research_dir(), verdict, now)
    res.update({"verdict": verdict, "too_good_flag": too_good,
                "bars": {k: {"value": v, "ok": bool(ok)} for k, (v, ok) in bars.items()},
                "spa": {"p": spa.p_spa_consistent, "best": spa.best, "n_obs": spa.n_obs},
                "spa_vol_matched": {"p": spa_vm.p_spa_consistent, "best": spa_vm.best},
                "dsr_registry": s10.get("dsr_registry"), "stats": stats,
                "per_year_main": per_year.round(5).to_dict(orient="index"),
                "per_year_unscaled": per_year_unscaled.round(5).to_dict(orient="index"),
                "registry_n_after": R.trial_stats()[0]})
    out = REPO / "research" / "results" / f"{ID}.json"
    out.write_text(json.dumps(clean(res), indent=1, default=str) + "\n")
    print(json.dumps(clean({k: res[k] for k in ("tracking", "common_start", "verdict", "too_good_flag", "bars",
                                                "spa", "spa_vol_matched", "dsr_registry")}), indent=1, default=str))
    print(pd.DataFrame(stats).T.to_string(float_format=lambda v: f"{v:+.4f}"))
    print(per_year.to_string(float_format=lambda v: f"{v:+.4f}"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
