"""SB super-bot combinations: run the pre-registered family `research/prereg/superbot_2026-11.md` end to end.

    PYTHONPATH=src:scripts .venv/bin/python scripts/superbot_2026_11.py --log      # the one real run
    PYTHONPATH=src:scripts .venv/bin/python scripts/superbot_2026_11.py --dry-run  # checks + data, no metrics

Members (`strategies/superbot.py`): SB-1 `superbot_growth` (core_growth + 25% SCV tilt), SB-2 `superbot_core`
(core_portfolio + 20% gold sleeve), SB-3 `superbot_growth(gold_share=0.2)`; components core_portfolio, core_growth,
b1_gold, scv_tilt (75% SPY + 25% SCV, monthly). The research runner can't build the daily Ken French small-value
sleeve or splice the leveraged funds, so this script applies its rules itself (prereg + code committed and clean,
prereg sha256 locked in `research/prereg_runs.csv`, `ALPHA_BOT_RESEARCH_ONLY=1`, nothing ≥ 2023-01-01) and reuses
its `evaluate_window` logic and `daily_metrics`. Outputs: registry rows (`research/trials.csv`),
`research/results/superbot_2026-11.json` and `research/results/superbot_2026-11_tables.md` (the write-up
`superbot_2026-11.md` is written by hand from them).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest import research as R
from alpha_bot.backtest.validation import excess_matrix, spa_test
from alpha_bot.backtest.vector import Panels, backtest_panels, benchmark_equity, with_initial_decision
from alpha_bot.data import deephist as dh
from alpha_bot.data.levered import FUNDS, load_fund_bars, with_funds
from alpha_bot.data.longhist import CASH, long_panels
from alpha_bot.research import runner as RN
from alpha_bot.strategies.library import month_end_decisions
from alpha_bot.strategies.round3 import TREND_ASSETS
from alpha_bot.strategies.round4 import B1Gold, CorePortfolio
from alpha_bot.strategies.round7 import CoreGrowth
from alpha_bot.strategies.signal import SignalStrategy
from alpha_bot.strategies.superbot import SCV_SYMBOL, SuperbotCore, SuperbotGrowth

REPO = Path(__file__).resolve().parents[1]
PREREG = REPO / "research" / "prereg" / "superbot_2026-11.md"
ID, FAMILY = "superbot_2026-11", "superbot"
PRE_DEV = (pd.Timestamp("1993-01-29"), pd.Timestamp("2015-12-31"))
DEV = (pd.Timestamp("2016-01-01"), pd.Timestamp("2022-12-31"))
GATE_BPS = 10.0
FRENCH_SIX_DAILY = "6_Portfolios_2x3_daily"
SCV_FEE = 0.0025                                     # AVUV's ER = SCV-1's sleeve fee
INTERNAL_TURNOVER = 0.30                             # SCV-1
INTERNAL_COSTS = [("1970-01-01", 75.0), ("1997-01-01", 50.0), ("2001-01-01", 37.0)]
FUND_SYMS = [f.symbol for f in FUNDS.values()]
UNIVERSE = ("longhist_yahoo_extend+CASH(DTB3)+levered ETFs (R7-1)+SCV(French 2x3 SMALL HiBM daily, net 0.25% fee "
            "+ SCV-1 internal cost)")
SUB = {"gold era 2005-2015": ("2005-01-03", "2015-12-31")}
EPISODES = {"2000-02 dot-com": ("2000-03-24", "2002-10-09"), "2007-09 GFC": ("2007-10-09", "2009-03-09"),
            "2011 euro": ("2011-04-29", "2011-10-03"), "2018-Q4": ("2018-09-20", "2018-12-24"),
            "2020 COVID": ("2020-02-19", "2020-03-23"), "2022 rates": ("2022-01-03", "2022-10-12")}
PARENT = {"SB-1": "core_growth", "SB-2": "core_portfolio", "SB-3": "core_growth"}
BASIS = {"SB-1": "excess", "SB-2": "absolute", "SB-3": "excess"}


class ScvTilt(SignalStrategy):
    """Component reference (not registered, not a candidate): 75% SPY + 25% SCV, reset at month-ends
    (FWD-0 `fwd0_scv_avuv`'s rule on the research SCV sleeve)."""
    name = "scv_tilt_daily"
    rebalance: Any = "monthly"
    default_params = {"tilt": 0.25, "scv_symbol": SCV_SYMBOL}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        t, scv = float(self.params["tilt"]), self.params["scv_symbol"]
        w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        ok = data.close[scv].notna() & data.close["SPY"].notna()
        w.loc[ok, "SPY"], w.loc[ok, scv] = 1.0 - t, t
        w.loc[~ok & data.close["SPY"].notna(), "SPY"] = 1.0
        self.rebalance = month_end_decisions(data)
        return w


# ===================================================================== preflight
def preflight(dry: bool) -> tuple[SimpleNamespace, str, str, bool]:
    os.environ[RN.RESEARCH_ONLY_ENV] = "1"
    repo = RN.repo_root_of(PREREG)
    commit = RN.check_committed(repo, PREREG)
    for f in (Path(__file__), REPO / "src/alpha_bot/strategies/superbot.py"):
        if not dry:
            RN.check_committed(repo, f.resolve(), "code")
    src = REPO / "src" / "alpha_bot"
    dirty = RN._git(repo, "status", "--porcelain", "--untracked-files=no", "--", str(src)).stdout.strip()
    if dirty and not dry:
        raise RN.RunnerRefused(f"uncommitted changes to tracked code under {src}:\n{dirty}")
    pr = SimpleNamespace(id=ID, sha256=RN.P.file_sha256(PREREG))
    rel = os.path.relpath(PREREG, repo)
    prior = RN.check_not_edited(pr, rel, R.research_dir())
    return pr, commit, rel, prior is not None


# ===================================================================== data
def french_scv_returns(end) -> pd.Series:
    """Daily gross SMALL HiBM value-weighted returns (decimal), ≤ end (≤ 2022-12-31 enforced)."""
    end = dh.check_end(end)
    c = dh._Cache(None, None, lambda m: print(m, file=sys.stderr))
    six = dh.parse_french_daily(c.get(f"french_{FRENCH_SIX_DAILY}", lambda d: d.french(FRENCH_SIX_DAILY))) / 100.0
    assert list(six.columns) == ["SMALL LoBM", "ME1 BM2", "SMALL HiBM", "BIG LoBM", "ME2 BM2", "BIG HiBM"]
    r = six["SMALL HiBM"].dropna()
    return r[r.index <= end]


def annual_drag(index: pd.DatetimeIndex) -> pd.Series:
    bps = pd.Series(INTERNAL_COSTS[0][1], index=index, dtype=float)
    for d, b in INTERNAL_COSTS:
        bps[index >= pd.Timestamp(d)] = b
    return SCV_FEE + 2.0 * INTERNAL_TURNOVER * bps / 1e4


def scv_bars(panel: Panels, end) -> pd.DataFrame:
    """SCV OHLCV on the panel calendar: net-of-fee French index; open = prior close × SPY's overnight gap."""
    r = french_scv_returns(end)
    cal = r.index
    days = pd.Series(cal, index=cal).diff().dt.days.fillna(1).to_numpy()
    net = r - annual_drag(cal) * days / 365.0
    lvl = 100.0 * (1.0 + net).cumprod()
    idx = panel.index
    close = lvl.reindex(lvl.index.union(idx)).ffill().reindex(idx)
    close[idx < cal[0]] = np.nan
    spy_o, spy_c = panel.open["SPY"], panel.close["SPY"]
    gap = (spy_o / spy_c.shift(1)).fillna(1.0)
    op = (close.shift(1) * gap).fillna(close)
    return pd.DataFrame({"open": op, "high": np.maximum(op, close), "low": np.minimum(op, close), "close": close,
                         "volume": 0.0}, index=idx)


def add_symbol(p: Panels, sym: str, bars: pd.DataFrame) -> Panels:
    fields = {}
    for f in ("open", "high", "low", "close", "volume"):
        x = getattr(p, f).copy()
        x[sym] = bars[f].reindex(x.index)
        fields[f] = x
    return Panels(**fields, universe=p.universe, benchmark=p.benchmark, meta=dict(p.meta))


def sb_data(end) -> Panels:
    p = long_panels(list(TREND_ASSETS) + [CASH], end=end, extend=True)
    p = add_symbol(p, SCV_SYMBOL, scv_bars(p, end))
    actual = load_fund_bars(FUND_SYMS, end=end)
    d = with_funds(p, dict(FUNDS), CASH, actual=actual)
    d.meta = {**d.meta, "calendar": d.index}
    RN.assert_pre_holdout(d, f"superbot data ≤ {pd.Timestamp(end).date()}")
    return d


def scv_check(d: Panels) -> dict:
    """Data check (not a bar): French SCV sleeve vs IJS and AVUV actual total returns, overlap ≤ 2022."""
    out = {}
    bars = load_fund_bars(["IJS", "AVUV"], end=DEV[1])
    s = d.close[SCV_SYMBOL]
    for sym, start in (("IJS", "2000-08-01"), ("AVUV", "2019-10-01")):
        a = bars[sym]["close"].loc[start:DEV[1]]
        x = s.reindex(a.index)
        ok = a.notna() & x.notna()
        a, x = a[ok], x[ok]
        ra, rx = a.pct_change().dropna(), x.pct_change().dropna()
        ma, mx = a.resample("ME").last().pct_change().dropna(), x.resample("ME").last().pct_change().dropna()
        yrs = (a.index[-1] - a.index[0]).days / 365.25
        out[sym] = {"start": str(a.index[0].date()), "end": str(a.index[-1].date()),
                    "daily_corr": float(ra.corr(rx)), "monthly_corr": float(ma.corr(mx)),
                    "monthly_te": float((mx - ma).std() * math.sqrt(12)),
                    "cagr_actual": float((a.iloc[-1] / a.iloc[0]) ** (1 / yrs) - 1),
                    "cagr_french_net": float((x.iloc[-1] / x.iloc[0]) ** (1 / yrs) - 1)}
        out[sym]["gap_pp"] = 100 * (out[sym]["cagr_french_net"] - out[sym]["cagr_actual"])
    return out


# ===================================================================== specs and runs
def members() -> list[tuple[str, str, SignalStrategy]]:
    return [("SB-1", "main", SuperbotGrowth()), ("SB-2", "main", SuperbotCore()),
            ("SB-3", "main", SuperbotGrowth(gold_share=0.2))]


def neighbours() -> list[tuple[str, str, SignalStrategy]]:
    out: list[tuple[str, str, SignalStrategy]] = []
    for t in (0.1875, 0.3125):
        out.append((f"SB-1@tilt{t:g}", "plateau", SuperbotGrowth(tilt=t)))
    for g in (0.15, 0.25):
        out.append((f"SB-2@gold{g:g}", "plateau", SuperbotCore(gold_share=g)))
    for t in (0.1875, 0.3125):
        out.append((f"SB-3@tilt{t:g}", "plateau", SuperbotGrowth(tilt=t, gold_share=0.2)))
    for g in (0.15, 0.25):
        out.append((f"SB-3@gold{g:g}", "plateau", SuperbotGrowth(gold_share=g)))
    return out


def components() -> list[tuple[str, str, SignalStrategy]]:
    return [("core_portfolio", "component", CorePortfolio()), ("core_growth", "component", CoreGrowth()),
            ("b1_gold", "component", B1Gold()), ("scv_tilt", "component", ScvTilt())]


class Weights:
    """Causal weights on data ≤ end, computed once and backtested at several costs (evaluate_window's logic)."""

    def __init__(self, strat: SignalStrategy, data: Panels, end):
        self.strat = strat
        self.d = data.clip(end=end)
        self.w = strat.weights(self.d)
        self.reb = strat.rebalance
        self.last = dict(getattr(strat, "last", {}))

    def run(self, start, bps):
        d = self.d
        s0 = d.index[d.index >= start][0]
        res = backtest_panels(self.w, d, start=s0, slippage_bps=bps, band=0.002,
                              rebalance=with_initial_decision(d.index, self.reb, s0))
        return res, benchmark_equity(d, start=s0, slippage_bps=bps)


def kind_for(window: str, bps: float, role: str, rerun: bool) -> str:
    if rerun:
        return "rerun"
    if role == "plateau":
        return "plateau"
    if bps != GATE_BPS:
        return "stress"
    return "robustness_predev" if window == "PRE_DEV" else "dev"


def yearly(eq: pd.Series) -> dict[int, float]:
    ye = eq.groupby(eq.index.year).last()
    out = ye.pct_change()
    out.iloc[0] = ye.iloc[0] / eq.iloc[0] - 1
    return {int(k): float(v) for k, v in out.items()}


def one(label, role, wobj: Weights, window, bps, sha, rerun, basis) -> RN.Run:
    start, end = PRE_DEV if window == "PRE_DEV" else DEV
    s = wobj.strat
    params = dict(s.params)
    run = RN.Run(label, role, window, bps, None, s.name, params, kind_for(window, bps, role, rerun), UNIVERSE)
    run.notes = f"{ID} {label} {window} @{bps:g} bps [prereg:{ID}@{sha[:12]}] [family:{FAMILY}]"
    run.res, run.beq = wobj.run(start, bps)
    run.eq = run.res.equity
    if run.eq.index.max() >= RN.P.HOLDOUT_START:
        raise RN.RunnerRefused("a run reached the holdout")
    RN.daily_metrics(run, wobj.d, "auto", GATE_BPS, basis)
    rc = R.resolve_rf("auto", wobj.d, run.frame.index)
    run.used = wobj.d
    run.rc = rc
    yrs = yearly(run.eq)
    byrs = yearly(run.beq)
    r, b = run.frame["ret"], run.frame["bench"]
    k = (b - rc).std() / (r - rc).std()
    scaled = rc + k * (r - rc)
    n = len(r) / 252
    run.metrics.update({"worst_year": min(yrs.values()), "worst_year_at": min(yrs, key=yrs.get),
                        "cagr_at_spy_vol": float((1 + scaled).prod() ** (1 / n) - 1), "years": yrs})
    run.bench.update({"worst_year": min(byrs.values()), "worst_year_at": min(byrs, key=byrs.get), "years": byrs})
    last = wobj.last
    if "leverage" in last:
        L = last["leverage"].loc[run.eq.index[0]:run.eq.index[-1]]
        g = last["diag"]["gross"].loc[run.eq.index[0]:run.eq.index[-1]]
        run.metrics.update({"mean_L": float(L.mean()), "mean_gross": float(g.mean()),
                            "share_days_at_cap": float((g >= 2.5 - 1e-9).mean())})
    wts = run.res.weights
    if SCV_SYMBOL in wts:
        run.metrics["mean_scv_weight"] = float(wts[SCV_SYMBOL].mean())
    if "GLD" in wts:
        run.metrics["mean_gld_weight"] = float(wts["GLD"].mean())
    return run


def all_runs(sha, rerun) -> tuple[list[RN.Run], dict]:
    runs: list[RN.Run] = []
    meta: dict = {}
    for window, (_start, end) in (("PRE_DEV", PRE_DEV), ("DEV", DEV)):
        d = sb_data(end)
        meta[f"fingerprint_{window}"] = RN.fingerprint(d)
        meta["fund_actual_start"] = d.meta.get("fund_actual_start")
        meta["fund_actual_rejected_corr"] = d.meta.get("fund_actual_rejected_corr")
        if window == "DEV":
            meta["scv_check"] = scv_check(d)
        specs = members() + components() + (neighbours() if window == "PRE_DEV" else [])
        costs = {"PRE_DEV": (10.0, 5.0, 20.0), "DEV": (10.0, 20.0)}[window]
        for label, role, s in specs:
            t0 = datetime.now(UTC)
            wobj = Weights(s, d, end)
            basis = BASIS.get(label.split("@")[0], "excess" if s.name in ("core_growth", "scv_tilt_daily")
                              else "absolute")
            for bps in (costs if role == "main" else (GATE_BPS,)):
                runs.append(one(label, role, wobj, window, bps, sha, rerun, basis))
            print(f"[{window}] {label} done in {(datetime.now(UTC) - t0).total_seconds():.0f}s", file=sys.stderr)
    return runs, meta


# ===================================================================== gates and bars
def get(runs, label, window="PRE_DEV", bps=GATE_BPS) -> RN.Run:
    return next(r for r in runs if r.label == label and r.window == window and r.bps == bps)


def spa(runs: list[RN.Run], window: str) -> dict:
    fam = {r.label: r.frame for r in runs if r.window == window and r.bps == GATE_BPS}
    s = spa_test(excess_matrix(fam, "excess"), n_boot=RN.SPA_BOOT, seed=0)
    v = spa_test(excess_matrix(fam, "vol_matched_rf", rf="auto"), n_boot=RN.SPA_BOOT, seed=0, mode="vol_matched_rf")
    return {"members": sorted(fam), "n": len(fam), "p_excess": s.p_spa_consistent, "best_excess": s.best,
            "p_vol_matched_rf": v.p_spa_consistent, "best_vol_matched_rf": v.best, "n_obs": v.n_obs,
            "block_length": v.block_length}


def bars(runs: list[RN.Run], gates: dict) -> dict:
    out = {}
    for lab in PARENT:
        rows = []
        for w in ("PRE_DEV", "DEV"):
            m, b, par = get(runs, lab, w).metrics, get(runs, lab, w).bench, get(runs, PARENT[lab], w).metrics
            rows += [(f"B1 {w} Sharpe(T-bill) > SPY", m["sharpe_tbill"], b["sharpe_tbill"],
                      m["sharpe_tbill"] > b["sharpe_tbill"]),
                     (f"B2 {w} max DD shallower than SPY", m["max_drawdown"], b["max_drawdown"],
                      abs(m["max_drawdown"]) < abs(b["max_drawdown"])),
                     (f"B3 {w} Sharpe(T-bill) > parent {PARENT[lab]}", m["sharpe_tbill"], par["sharpe_tbill"],
                      m["sharpe_tbill"] > par["sharpe_tbill"]),
                     (f"B4 {w} max DD ≤ parent's + 2 pp", m["max_drawdown"], par["max_drawdown"] - 0.02,
                      m["max_drawdown"] >= par["max_drawdown"] - 0.02)]
        m = get(runs, lab).metrics
        rows.append((f"B5 PRE_DEV speed limit @10 bps ({BASIS[lab]})", m["speed_limit_cost"], m["speed_limit_limit"],
                     bool(m["speed_limit_pass"])))
        rows.append(("B6 family SPA vol_matched_rf p ≤ 0.10 (PRE_DEV)", gates["p_vol_matched_rf"], 0.10,
                     gates["p_vol_matched_rf"] <= 0.10))
        b, par = get(runs, lab).bench, get(runs, PARENT[lab]).metrics
        nb = [r for r in runs if r.role == "plateau" and r.label.startswith(lab + "@")]
        ok = all(x.metrics["sharpe_tbill"] > b["sharpe_tbill"] and abs(x.metrics["max_drawdown"]) <
                 abs(b["max_drawdown"]) and x.metrics["sharpe_tbill"] > par["sharpe_tbill"] for x in nb)
        rows.append((f"B7 plateau: {len(nb)} neighbours clear B1-B3 (PRE_DEV; min Sharpe shown)",
                     min(x.metrics["sharpe_tbill"] for x in nb), max(b["sharpe_tbill"], par["sharpe_tbill"]), ok))
        r20 = get(runs, lab, "PRE_DEV", 20.0)
        rows.append(("B8 PRE_DEV Sharpe(T-bill) > SPY @20 bps", r20.metrics["sharpe_tbill"], r20.bench["sharpe_tbill"],
                     r20.metrics["sharpe_tbill"] > r20.bench["sharpe_tbill"]))
        out[lab] = {"bars": [{"bar": a, "lhs": float(x), "rhs": float(y), "ok": bool(o)} for a, x, y, o in rows],
                    "verdict": "PASS" if all(o for *_, o in rows) else "FAIL"}
    return out


def sub_stats(r: RN.Run, a, b) -> dict:
    f = r.frame.loc[a:b]
    rc = r.rc.reindex(f.index)
    yrs = len(f) / 252
    cg = lambda x: float((1 + x).prod() ** (1 / yrs) - 1)  # noqa: E731
    return {"cagr": cg(f["ret"]), "spy_cagr": cg(f["bench"]), "sharpe_tbill": RN._excess_sharpe(f["ret"], rc, 252),
            "spy_sharpe_tbill": RN._excess_sharpe(f["bench"], rc, 252)}


def episodes(runs: list[RN.Run]) -> dict:
    out = {}
    for name, (a, b) in EPISODES.items():
        w = "PRE_DEV" if pd.Timestamp(b) <= PRE_DEV[1] else "DEV"
        row = {}
        for r in runs:
            if r.window == w and r.bps == GATE_BPS and r.role in ("main", "component"):
                row[r.label] = float(r.eq.asof(pd.Timestamp(b)) / r.eq.asof(pd.Timestamp(a)) - 1)
                row["SPY"] = float(r.beq.asof(pd.Timestamp(b)) / r.beq.asof(pd.Timestamp(a)) - 1)
        out[name] = row
    return out


def correlations(runs: list[RN.Run]) -> dict:
    out = {}
    for w in ("PRE_DEV", "DEV"):
        f = pd.DataFrame({r.label: r.frame["ret"] for r in runs if r.window == w and r.bps == GATE_BPS
                          and r.role in ("main", "component")})
        out[w] = {k: {j: float(v) for j, v in row.items()} for k, row in f.corr().round(3).iterrows()}
    return out


def clean(x):
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, list | tuple):
        return [clean(v) for v in x]
    if isinstance(x, float | np.floating):
        return None if not math.isfinite(float(x)) else float(x)
    if isinstance(x, np.integer):
        return int(x)
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, pd.Timestamp):
        return str(x.date())
    return x


def fmt(x, nd=3, pct=False):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "n/a"
    return f"{100 * x:.{max(nd - 2, 1)}f}%" if pct else f"{x:.{nd}f}"


def tables(res: dict) -> str:
    L = [f"# SB super-bot combinations: generated tables (`scripts/superbot_2026_11.py`, code {res['git_sha']})", "",
         "Write-up: `superbot_2026-11.md`. All windows ≤ 2022-12-31; holdout not touched.", "",
         "## Verdicts (bars from the prereg, 10 bps unless stated)", "",
         "| Member | Bar | Value | Threshold | OK |", "|---|---|---|---|---|"]
    for lab, v in res["bars"].items():
        for b in v["bars"]:
            L.append(f"| {lab} | {b['bar']} | {fmt(b['lhs'], 4)} | {fmt(b['rhs'], 4)} | {'✅' if b['ok'] else '❌'} |")
        L.append(f"| **{lab}** | **verdict** | | | **{v['verdict']}** |")
    for w, g in res["spa"].items():
        L += ["", f"Family SPA {w} over {g['n']} series (10 bps): p(vol_matched_rf) = {fmt(g['p_vol_matched_rf'])} "
              f"(best {g['best_vol_matched_rf']}); p(excess) = {fmt(g['p_excess'])} (best {g['best_excess']})."]
    L += ["", f"Registry N after logging (`trial_stats()`): {res['registry_n_after']}.", "",
          "## All daily runs vs SPY (same dates, same costs)", "",
          "| Run | Window | bps | CAGR | SPY | Sharpe(T-bill) | SPY | Vol | Max DD | SPY DD | Worst yr | SPY worst | "
          "CAGR @SPY vol | PSR(ex) | DSR | Turnover | Speed limit | mean L | Kind |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in res["runs"]:
        m, b = r["metrics"], r["bench"]
        L.append(f"| {r['label']} | {r['window']} | {r['bps']:g} | {fmt(m['cagr'], 4, True)} | "
                 f"{fmt(b['cagr'], 4, True)} | {fmt(m['sharpe_tbill'])} | {fmt(b['sharpe_tbill'])} | "
                 f"{fmt(m['vol'], 4, True)} | {fmt(m['max_drawdown'], 3, True)} | {fmt(b['max_drawdown'], 3, True)} | "
                 f"{fmt(m['worst_year'], 3, True)} ({m['worst_year_at']}) | {fmt(b['worst_year'], 3, True)} | "
                 f"{fmt(m['cagr_at_spy_vol'], 4, True)} | {fmt(m['psr_excess'])} | {fmt(m.get('dsr'))} | "
                 f"{fmt(m['turnover'], 2)} | {'pass' if m['speed_limit_pass'] else 'FAIL'} | "
                 f"{fmt(m.get('mean_L'), 2)} | {r['kind']} |")
    L += ["", "## Sub-period (report only, 10 bps)", "", "| Run | Sub-period | CAGR | SPY | Sharpe(T-bill) | SPY |",
          "|---|---|---|---|---|---|"]
    for lab, d in res["subperiods"].items():
        for name, s in d.items():
            L.append(f"| {lab} | {name} | {fmt(s['cagr'], 4, True)} | {fmt(s['spy_cagr'], 4, True)} | "
                     f"{fmt(s['sharpe_tbill'])} | {fmt(s['spy_sharpe_tbill'])} |")
    labs = ["SPY", "SB-1", "SB-2", "SB-3", "core_portfolio", "core_growth", "b1_gold", "scv_tilt"]
    L += ["", "## Crash episodes (cumulative return, S&P peak → trough, 10 bps)", "",
          "| Episode | " + " | ".join(labs) + " |", "|---" * (len(labs) + 1) + "|"]
    for name, row in res["episodes"].items():
        L.append(f"| {name} | " + " | ".join(fmt(row.get(k), 3, True) for k in labs) + " |")
    L += ["", "## Calendar years (10 bps)", ""]
    for w in ("PRE_DEV", "DEV"):
        rr = {r["label"]: r for r in res["runs"] if r["window"] == w and r["bps"] == GATE_BPS
              and r["role"] in ("main", "component")}
        anyr = next(iter(rr.values()))
        yrs = sorted(anyr["bench"]["years"])
        L += [f"**{w}**", "", "| Year | SPY | " + " | ".join(rr) + " |", "|---" * (len(rr) + 2) + "|"]
        for y in yrs:
            L.append(f"| {y} | {fmt(anyr['bench']['years'][y], 3, True)} | " + " | ".join(
                fmt(x["metrics"]["years"].get(y), 3, True) for x in rr.values()) + " |")
        L.append("")
    L += ["## Daily return correlations (10 bps)", "", "```", json.dumps(res["correlations"], indent=1), "```", "",
          "## SCV data check (French SMALL HiBM net vs actual funds, not a bar)", "", "```",
          json.dumps(res["data"].get("scv_check"), indent=1), "```", ""]
    return "\n".join(L)


# ===================================================================== main
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--log", action="store_true", help="log every run to the registry (the real run)")
    ap.add_argument("--dry-run", action="store_true", help="preflight + data build + SCV data check; no metrics")
    ap.add_argument("--tables-only", action="store_true", help="re-render the tables from the saved json")
    a = ap.parse_args(argv)
    np.seterr(all="ignore")
    out = REPO / "research" / "results"
    if a.tables_only:
        res = json.loads((out / f"{ID}.json").read_text())
        (out / f"{ID}_tables.md").write_text(tables(res))
        return 0
    try:
        pr, commit, rel, rerun = preflight(a.dry_run)
    except RN.RunnerRefused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 3
    if a.dry_run:
        d = sb_data(DEV[1])
        print(json.dumps(clean({"prereg_commit": commit, "rerun": rerun, "symbols": d.symbols,
                                "start": str(d.index[0].date()), "end": str(d.index[-1].date()),
                                "first_valid": {s: str(d.close[s].first_valid_index().date()) for s in d.symbols},
                                "rejected": d.meta.get("fund_actual_rejected_corr"),
                                "scv_check": scv_check(d)}), indent=1))
        return 0
    if not a.log:
        print("refusing to compute results without --log (every run must be logged)", file=sys.stderr)
        return 2
    runs, meta = all_runs(pr.sha256, rerun)
    gates = {"PRE_DEV": spa(runs, "PRE_DEV"), "DEV": spa(runs, "DEV")}
    verdicts = bars(runs, gates["PRE_DEV"])        # everything is computed before anything is logged
    subs = {r.label: {n: sub_stats(r, *ab) for n, ab in SUB.items()} for r in runs
            if r.window == "PRE_DEV" and r.bps == GATE_BPS and r.role in ("main", "component")}
    ep, corr = episodes(runs), correlations(runs)
    for r in runs:
        r.logged = R.log_trial(dict(r.row), returns=r.frame)
    n_all, var_all = R.trial_stats()
    for r in runs:
        x = r.frame["ret"]
        sk, ku = R.return_moments(x)
        r.metrics["dsr"] = R.deflated_sharpe(R.sharpe_per_period(x), len(x), n_all, var_all, sk, ku)
    now = datetime.now(UTC).isoformat(timespec="seconds")
    res = clean({
        "id": ID, "prereg": rel, "prereg_sha256": pr.sha256, "prereg_commit": commit, "family": FAMILY,
        "rerun": rerun, "git_sha": RN.head_sha(REPO), "run_at": now, "registry_n_after": n_all, "data": meta,
        "spa": gates, "bars": verdicts,
        "runs": [{"label": r.label, "role": r.role, "window": r.window, "bps": r.bps, "kind": r.kind,
                  "strategy": r.strategy_name, "params": r.params, "metrics": r.metrics, "bench": r.bench,
                  "returns_hash": (r.logged or {}).get("returns_hash")} for r in runs],
        "subperiods": subs, "episodes": ep, "correlations": corr, "rows_logged": len(runs)})
    (out / f"{ID}.json").write_text(json.dumps(res, indent=1) + "\n")
    verdict = " ".join(f"{k}:{v['verdict']}" for k, v in verdicts.items())
    RN.record_run(pr, rel, commit, R.research_dir(), verdict, now)
    (out / f"{ID}_tables.md").write_text(tables(res))
    print(f"VERDICT {verdict}; SPA PRE_DEV p(vol_matched_rf) {gates['PRE_DEV']['p_vol_matched_rf']:.3f}; "
          f"rows {res['rows_logged']}; registry N {n_all}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
