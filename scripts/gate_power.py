"""Gate power study (gap analysis G3, 2026-11): if a strategy truly beats SPY by a known amount, how often do
our frozen candidate gates pass it?

Methodology only, on SYNTHETIC returns: not a strategy trial and nothing is logged in research/trials.csv
(a `stress` row would count toward the registry's N, `research.trial_stats`). Holdout untouched: every
market history ends 2022-12-31 and is read from the local cache only (no network).

Model, per Monte Carlo rep:
- market path m_t, rf_t: a stationary bootstrap (mean block 63 sessions, `validation.stationary_bootstrap_indices`)
  of a real daily history of the same length: SPY 2016–2022 (the DEV window), SPY 1993–2022, or the Ken French
  market 1926-07–2022 (Mkt-RF + RF);
- strategy variant k: r_kt = m_t + a_k + TE/√252 · h_t · (√ρ c_t + √(1−ρ) e_kt), with a_k the true excess
  (after costs, arithmetic, per year / 252), h_t the market's trailing 21-session vol over its average (tracking
  error is larger in turbulent markets), c and e unit-variance Student-t(5) draws (fat tails), ρ the correlation of
  the family's tracking noise. Variant 0 is the pre-registered candidate. Family mode "one": only variant 0 has
  the edge; "all": every variant shares it. The same noise is reused across edge sizes (common random numbers).

Gates (the frozen functions in `alpha_bot.backtest.validation` / `reports.metrics`, used as the research runner
does, `research/runner.py`):
- SPA: `spa_test(excess_matrix(family))` Hansen SPA_c p ≤ 0.10 (runner: `spa_p`; seed 0 as the runner);
  optionally the vol-matched variant (`spa_p_volmatched`, rf = 0 as the runner);
- Sharpe: excess-of-T-bill Sharpe of variant 0 > SPY's (`sharpe_tbill > bench.sharpe_tbill`, 27 preregs);
- speed limit at 10 bps (`speed_limit_from_returns`, 5 bps already in the returns), excess basis (the prereg
  default for return claims) and absolute basis, at annual turnover 1, 4 (≈ the registry median 3.5) and 12;
- also reported: CAGR > SPY's, max drawdown ≤ SPY's (Jeff's 2026-11-17 goal).
"standard" = SPA ∧ Sharpe ∧ speed (excess basis, turnover 4).

Run:  PYTHONPATH=src .venv/bin/python scripts/gate_power.py --workers 8
      (≈ 1 h on an 8-core Mac; `--quick` for a smoke run). Writes research/results/gate_power_2026-11.json and
      research/results/gate_power_2026-11_tables.md.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

from alpha_bot.backtest.validation import (
    excess_matrix,
    spa_test,
    speed_limit_from_returns,
    stationary_bootstrap_indices,
)
from alpha_bot.reports.metrics import sharpe_ratio

DAYS = 252
DEV_END = pd.Timestamp("2022-12-31")
SPA_ALPHA = 0.10
GATE_BPS = 10.0
SLIP_BPS = 5.0
TURNOVERS = (1.0, 4.0, 12.0)
STANDARD_TURNOVER = 4.0
MARKET_BLOCK = 63.0
T_DF = 5
VOL_WINDOW = 21
ROOT = Path(__file__).resolve().parents[1]
OUT_JSON = ROOT / "research/results/gate_power_2026-11.json"
OUT_TABLES = ROOT / "research/results/gate_power_2026-11_tables.md"
FRENCH_PKL = Path("~/alpha-bot/data/cache/deephist/french_F-F_Research_Data_Factors_daily.pkl").expanduser()

# name → (source, start, end); the sample length is the length of that real history
HORIZONS = {
    "DEV 2016-22 (7y)": ("spy", "2016-01-01", "2022-12-31"),
    "SPY 1993-2022 (30y)": ("spy", "1993-01-01", "2022-12-31"),
    "French 1926-2022 (96y)": ("french", "1926-07-01", "2022-12-31"),
}
EDGES_PP = (0.0, 0.5, 1.0, 2.0, 3.0)


# ===================================================================== data
def load_market(source: str, start: str, end: str) -> pd.DataFrame:
    """Daily market and T-bill returns (columns mkt, rf) from the local cache, ≤ 2022-12-31."""
    end_ts = pd.Timestamp(end)
    if end_ts > DEV_END:
        raise ValueError("gate_power never reads holdout data (end must be ≤ 2022-12-31)")
    if source == "spy":
        from alpha_bot.data.longhist import load_long_history

        h = load_long_history(["SPY", "CASH"], start, end)
        df = pd.DataFrame({"mkt": h["SPY"]["close"].pct_change(), "rf": h["CASH"]["close"].pct_change()})
        df["rf"] = df["rf"].ffill()
        df = df.dropna()
    elif source == "french":
        from alpha_bot.data.deephist import parse_french_daily

        fd = parse_french_daily(pd.read_pickle(FRENCH_PKL)["data"]) / 100.0
        df = pd.DataFrame({"mkt": fd["Mkt-RF"] + fd["RF"], "rf": fd["RF"]}).loc[start:end].dropna()
    else:
        raise ValueError(f"unknown source {source!r}")
    if not len(df) or df.index.max() > DEV_END:
        raise ValueError("empty market history or holdout dates")
    return df


# ===================================================================== simulation
@dataclass(frozen=True)
class Cell:
    horizon: str
    te: float            # annual tracking error of each variant vs SPY
    k: int               # family size (variant 0 = the candidate)
    mode: str            # "one" (only variant 0 has the edge) | "all"
    rho: float           # correlation of the variants' tracking noise
    spa_volmatched: bool = False


def _seed(cell: Cell, rep: int, base: int) -> np.random.SeedSequence:
    key = f"{cell.horizon}|{cell.te}|{cell.k}|{cell.mode}|{cell.rho}"
    h = int(hashlib.sha256(key.encode()).hexdigest()[:12], 16)
    return np.random.SeedSequence([base, h, rep])


def simulate(market: np.ndarray, cell: Cell, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """One rep: (market m (n,), rf (n,), tracking noise (n, k)) — the edge is added later per edge size."""
    n = market.shape[0]
    idx = stationary_bootstrap_indices(n, 1, MARKET_BLOCK, rng)[0]
    m, rf = market[idx, 0], market[idx, 1]
    sq = pd.Series(m * m).rolling(VOL_WINDOW, min_periods=1).mean().to_numpy()
    h = np.sqrt(sq)
    h = h / math.sqrt(float(np.mean(h * h)))
    scale = math.sqrt(T_DF / (T_DF - 2))
    c = rng.standard_t(T_DF, n) / scale
    e = rng.standard_t(T_DF, (n, cell.k)) / scale
    z = math.sqrt(cell.rho) * c[:, None] + math.sqrt(1 - cell.rho) * e
    noise = (cell.te / math.sqrt(DAYS)) * h[:, None] * z
    return m, rf, noise


def _cagr(r: np.ndarray) -> float:
    return float(np.exp(np.sum(np.log1p(r)) * DAYS / len(r)) - 1)


def _max_dd(r: np.ndarray) -> float:
    eq = np.cumprod(1 + r)
    return float(np.min(eq / np.maximum.accumulate(eq) - 1))


def evaluate(ret: np.ndarray, m: np.ndarray, rf: np.ndarray, *, n_boot: int, spa_volmatched: bool) -> dict:
    """The gate outcomes for one simulated family (ret: n × k, column 0 = the candidate)."""
    idx = pd.RangeIndex(len(m))
    bench = pd.Series(m, index=idx)
    rfs = pd.Series(rf, index=idx)
    series = {f"v{j}": pd.DataFrame({"ret": ret[:, j], "bench": m}, index=idx) for j in range(ret.shape[1])}
    out: dict = {"p_spa": spa_test(excess_matrix(series), n_boot=n_boot, seed=0).p_spa_consistent}
    if spa_volmatched:
        out["p_spa_vm"] = spa_test(excess_matrix(series, "vol_matched"), n_boot=n_boot, seed=0,
                                   mode="vol_matched").p_spa_consistent
    r0 = pd.Series(ret[:, 0], index=idx)
    out["sharpe"] = sharpe_ratio(r0, rfs) > sharpe_ratio(bench, rfs)
    out["cagr"] = _cagr(ret[:, 0]) > _cagr(m)
    out["dd"] = _max_dd(ret[:, 0]) >= _max_dd(m)
    for t in TURNOVERS:
        for basis in ("excess", "absolute"):
            sl = speed_limit_from_returns(r0, t, cost_bps=GATE_BPS, slippage_bps_in_returns=SLIP_BPS, bench=bench,
                                          basis=basis)
            out[f"speed_{basis}_{t:g}"] = sl.passes
    out["spa"] = out["p_spa"] <= SPA_ALPHA
    if spa_volmatched:
        out["spa_vm"] = out["p_spa_vm"] <= SPA_ALPHA
    out["standard"] = bool(out["spa"] and out["sharpe"] and out[f"speed_excess_{STANDARD_TURNOVER:g}"])
    out["standard_t1"] = bool(out["spa"] and out["sharpe"] and out["speed_excess_1"])
    out["goal"] = bool(out["spa"] and out["cagr"] and out["dd"] and out[f"speed_excess_{STANDARD_TURNOVER:g}"])
    return out


def run_chunk(args: tuple) -> list[dict]:
    """Worker: reps [r0, r1) of one cell, every edge size; returns one outcome dict per (rep, edge)."""
    market, cell, r0, r1, edges, n_boot, base_seed = args
    rows = []
    for rep in range(r0, r1):
        rng = np.random.default_rng(_seed(cell, rep, base_seed))
        m, rf, noise = simulate(market, cell, rng)
        for edge in edges:
            a = np.zeros(cell.k)
            if cell.mode == "all":
                a[:] = edge / 100 / DAYS
            else:
                a[0] = edge / 100 / DAYS
            ret = m[:, None] + a[None, :] + noise
            o = evaluate(ret, m, rf, n_boot=n_boot, spa_volmatched=cell.spa_volmatched)
            o.update(rep=rep, edge=edge)
            rows.append(o)
    return rows


# ===================================================================== grid and summary
GATES = ["spa", "spa_vm", "sharpe", "cagr", "dd", "speed_excess_1", "speed_excess_4", "speed_excess_12",
         "speed_absolute_4", "standard", "standard_t1", "goal"]


def analytic_power(edge_pp: float, te: float, n_obs: int, alpha: float = SPA_ALPHA) -> float:
    """One-sided z-test power for a single strategy: Φ(IR·√years − z_{1−α}), IR = edge / TE."""
    if te <= 0:
        return float("nan")
    ir = edge_pp / 100 / te
    nd = NormalDist()
    return nd.cdf(ir * math.sqrt(n_obs / DAYS) - nd.inv_cdf(1 - alpha))


def summarize(cell: Cell, rows: list[dict], n_obs: int) -> list[dict]:
    out = []
    df = pd.DataFrame(rows)
    for edge, g in df.groupby("edge", sort=True):
        rec = asdict(cell) | {"n_obs": n_obs, "years": round(n_obs / DAYS, 1), "edge_pp": float(edge),
                              "ir": float(edge) / 100 / cell.te, "reps": int(len(g)),
                              "analytic_spa_k1": analytic_power(float(edge), cell.te, n_obs),
                              "median_p_spa": float(g["p_spa"].median())}
        for gate in GATES:
            if gate in g:
                rec[gate] = float(g[gate].astype(float).mean())
        out.append(rec)
    return out


def grid(quick: bool = False) -> list[Cell]:
    """The study's cells: (A) tracking error at family size 1; (B) family size and mode at TE 4%; (C) ρ 0.5."""
    hs = list(HORIZONS)
    cells = [Cell(h, te, 1, "one", 0.9, True) for h in hs for te in (0.02, 0.04, 0.06)]
    cells += [Cell(h, 0.04, k, mode, 0.9) for h in hs for k in (3, 10, 40) for mode in ("one", "all")]
    cells += [Cell(hs[0], 0.04, k, "one", 0.5) for k in (10, 40)]
    if quick:
        cells = [c for c in cells if c.horizon == hs[0] and (c.k == 1 and c.te == 0.04 or c.k == 10)]
    return cells


def run(cells: list[Cell], markets: dict[str, np.ndarray], *, reps: dict[str, int] | int, n_boot: int,
        edges: tuple[float, ...] = EDGES_PP, workers: int = 1, base_seed: int = 20261118, chunk: int = 50,
        log=print) -> list[dict]:
    jobs, keys = [], []
    for cell in cells:
        nr = reps if isinstance(reps, int) else reps[cell.horizon]
        for r0 in range(0, nr, chunk):
            jobs.append((markets[cell.horizon], cell, r0, min(nr, r0 + chunk), edges, n_boot, base_seed))
            keys.append(cell)
    results: dict[Cell, list[dict]] = {c: [] for c in cells}
    t0 = time.time()
    if workers > 1:
        with ProcessPoolExecutor(workers) as ex:
            for i, (cell, rows) in enumerate(zip(keys, ex.map(run_chunk, jobs), strict=True)):
                results[cell].extend(rows)
                if (i + 1) % 20 == 0:
                    log(f"  {i + 1}/{len(jobs)} chunks, {time.time() - t0:.0f}s")
    else:
        for cell, job in zip(keys, jobs, strict=True):
            results[cell].extend(run_chunk(job))
    out = []
    for cell in cells:
        out.extend(summarize(cell, results[cell], len(markets[cell.horizon])))
    return out


# ===================================================================== tables
def _pct(x) -> str:
    return "–" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.0f}%"


def tables(rows: list[dict], meta: dict) -> str:
    df = pd.DataFrame(rows)
    lines = [f"# Gate power tables (generated by `scripts/gate_power.py`, {meta['run_at']})", "",
             f"Synthetic data; reps per cell {meta['reps']}, SPA bootstrap B = {meta['n_boot']}, seed "
             f"{meta['base_seed']}, code `{meta['git_sha']}`. Pass rates in % of reps (MC s.e. ≤ "
             f"{100 * 0.5 / math.sqrt(min(meta['reps'].values())):.1f} pp). Edge = true after-cost excess over SPY, "
             "pp/yr; IR = edge / TE. 'analytic' = Φ(IR·√years − 1.28).", ""]
    a = df[df.k == 1]
    lines += ["## A. One strategy (family size 1): pass rate by gate", "",
              "| Horizon | TE | Edge pp | IR | analytic | SPA p≤.10 | SPA vol-m. | Sharpe>SPY | CAGR>SPY | DD≤SPY "
              "| speed T=1 | speed T=4 | speed T=12 | **standard** | standard T=1 | goal |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, r in a.sort_values(["n_obs", "te", "edge_pp"]).iterrows():
        lines.append(f"| {r.horizon} | {r.te:.0%} | {r.edge_pp:+.1f} | {r.ir:.2f} | {_pct(r.analytic_spa_k1)} | "
                     f"{_pct(r.spa)} | {_pct(r.get('spa_vm'))} | {_pct(r.sharpe)} | {_pct(r.cagr)} | {_pct(r.dd)} | "
                     f"{_pct(r.speed_excess_1)} | {_pct(r.speed_excess_4)} | {_pct(r.speed_excess_12)} | "
                     f"**{_pct(r.standard)}** | {_pct(r.standard_t1)} | {_pct(r['goal'])} |")
    b = df[(df.te == 0.04)]
    lines += ["", "## B. Family penalty at TE 4% (SPA over the family; candidate = variant 0)", "",
              "| Horizon | ρ | Family | Mode | Edge pp | SPA p≤.10 | standard | median p |",
              "|---|---|---|---|---|---|---|---|"]
    for _, r in b.sort_values(["n_obs", "rho", "k", "mode", "edge_pp"], ascending=[True, False, True, False, True]
                              ).iterrows():
        lines.append(f"| {r.horizon} | {r.rho:.1f} | {int(r.k)} | {r['mode']} | {r.edge_pp:+.1f} | {_pct(r.spa)} | "
                     f"{_pct(r.standard)} | {r.median_p_spa:.3f} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--reps", type=int, default=1000, help="reps per cell for the DEV and 30y horizons")
    ap.add_argument("--reps-long", type=int, default=500, help="reps per cell for the 96y horizon")
    ap.add_argument("--n-boot", type=int, default=500)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--seed", type=int, default=20261118)
    ap.add_argument("--quick", action="store_true", help="DEV horizon, a few cells, 100 reps (smoke run)")
    ap.add_argument("--out-json", type=Path, default=OUT_JSON)
    ap.add_argument("--out-tables", type=Path, default=OUT_TABLES)
    a = ap.parse_args(argv)
    cells = grid(a.quick)
    markets = {h: load_market(*HORIZONS[h]).to_numpy() for h in {c.horizon for c in cells}}
    reps = {h: (100 if a.quick else (a.reps_long if h.startswith("French") else a.reps)) for h in markets}
    print(f"{len(cells)} cells, reps {reps}, B={a.n_boot}, workers {a.workers}")
    t0 = time.time()
    rows = run(cells, markets, reps=reps, n_boot=a.n_boot, workers=a.workers, base_seed=a.seed)
    import subprocess

    sha = subprocess.run(["git", "rev-parse", "--short=12", "HEAD"], capture_output=True, text=True, cwd=ROOT
                         ).stdout.strip()
    meta = {"run_at": pd.Timestamp.now(tz="UTC").isoformat(timespec="seconds"), "git_sha": sha, "reps": reps,
            "n_boot": a.n_boot, "base_seed": a.seed, "seconds": round(time.time() - t0),
            "horizon_obs": {h: len(v) for h, v in markets.items()}, "edges_pp": list(EDGES_PP),
            "spa_alpha": SPA_ALPHA, "gate_bps": GATE_BPS, "slippage_bps": SLIP_BPS, "turnovers": list(TURNOVERS),
            "market_block": MARKET_BLOCK, "t_df": T_DF, "kind": "methodology (synthetic; not a trial)"}
    a.out_json.parent.mkdir(parents=True, exist_ok=True)
    a.out_json.write_text(json.dumps({"meta": meta, "rows": rows}, indent=1, default=float) + "\n")
    a.out_tables.write_text(tables(rows, meta))
    print(f"done in {meta['seconds']}s → {a.out_json}, {a.out_tables}")


if __name__ == "__main__":
    main()
