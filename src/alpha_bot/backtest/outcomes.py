"""Long-horizon outcome distributions for an investor: "if I put $X into book Y for N years, what happens?"

Report-only (selects and tunes nothing, logs no trials). Input is a **pool** of aligned historical returns
(one column per book plus the benchmark, all ≤ 2022-12-31) and the matching T-bill return; output is the
distribution of ending wealth, drawdowns, time underwater and "regret" (time spent behind SPY) over
bootstrapped future paths.

- **Resampling.** `stationary_indices`: Politis & Romano (1994) stationary bootstrap. Each path starts at a
  uniform random row; each next step continues the current block with probability 1 − 1/`mean_block`, else
  jumps to a new uniform row; the pool wraps around circularly. Whole rows are drawn, so the books and SPY
  stay jointly sampled (a crash hits every book on the same simulated day).
- **Post-publication haircut** (`haircut_returns`). RESEARCH.md → meta-evidence [A]: anomaly returns are 58%
  lower after publication (McLean-Pontiff 2016) and post-sample returns are ≈ 50% of in-sample (Chen-Lopez-Lira-
  Zimmermann) → "plan on half the backtest return". The edge of a timing / allocation book over SPY is its
  **CAPM alpha**: α = mean(r − rf) − β·mean(r_spy − rf) per period (β from OLS of excess returns). Raw
  "return minus SPY" is the wrong target here: a defensive book has lower raw return *by design* (β < 1),
  and halving a negative gap would flatter it. The haircut subtracts `haircut × max(α, 0)` from every period
  of the book's return. It removes drift only: volatility, drawdown shape and correlation with SPY are
  unchanged (the drawdown control is mechanical, grade A in the own-research audit), and a book with α ≤ 0
  is left alone (never given a bonus). SPY itself is never haircut.
- **Cash flows** (`wealth_paths`): W_t = (W_{t−1} + c_t)(1 + r_t), contributions at the start of a period.
  Lump sum = everything at t = 0; monthly contributions = the same total split into equal monthly deposits
  over the horizon (deposits not yet made are outside the account).
- **Path metrics** (`path_metrics`), on the time-weighted unit value (independent of cash flows): max
  drawdown, share of time underwater, longest underwater spell, number of simulated years in which the book
  lagged SPY, and total time with cumulative unit value behind SPY's. Cash-flow-dependent: ending wealth,
  P(beat SPY), P(account ever ≤ 70% of the money put in so far), P(end below the money put in).
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd

LOSS_THRESHOLD = 0.30          # "a ≥ 30% loss at some point"
DEEP_UNDERWATER = 0.05         # "deep underwater" = at least 5% below the previous high
CHUNK = 500                    # paths simulated at once (memory: CHUNK × steps × books × 8 bytes)


# ===================================================================== resampling
def stationary_indices(n_obs: int, n_steps: int, n_paths: int, mean_block: float,
                       rng: np.random.Generator) -> np.ndarray:
    """(n_paths, n_steps) row indices into a pool of `n_obs` rows (stationary bootstrap, circular)."""
    if n_obs < 1 or n_steps < 1 or n_paths < 1:
        raise ValueError("n_obs, n_steps and n_paths must be ≥ 1")
    if mean_block < 1:
        raise ValueError("mean_block must be ≥ 1")
    p_new = 1.0 / mean_block
    idx = np.empty((n_paths, n_steps), dtype=np.int64)
    idx[:, 0] = rng.integers(0, n_obs, n_paths)
    for t in range(1, n_steps):
        new = rng.random(n_paths) < p_new
        idx[:, t] = np.where(new, rng.integers(0, n_obs, n_paths), (idx[:, t - 1] + 1) % n_obs)
    return idx


# ===================================================================== haircut
def capm_alpha(r: pd.Series, bench: pd.Series, rf: pd.Series) -> tuple[float, float]:
    """(alpha per period, beta) from OLS of (r − rf) on (bench − rf). Rows with any NaN are dropped."""
    df = pd.concat({"r": r, "b": bench, "rf": rf}, axis=1).dropna()
    if len(df) < 2:
        raise ValueError("need at least 2 aligned observations")
    y, x = (df.r - df.rf).to_numpy(), (df.b - df.rf).to_numpy()
    vx = float(np.var(x))
    beta = float(np.cov(x, y, bias=True)[0, 1] / vx) if vx > 0 else 0.0
    return float(y.mean() - beta * x.mean()), beta


def haircut_returns(r: pd.Series, bench: pd.Series, rf: pd.Series, haircut: float) -> pd.Series:
    """`r` minus `haircut` × max(CAPM alpha, 0) per period (see the module docstring)."""
    if not 0.0 <= haircut <= 1.0:
        raise ValueError("haircut must be in [0, 1]")
    alpha, _ = capm_alpha(r, bench, rf)
    return r - haircut * max(alpha, 0.0)


def apply_haircut(pool: pd.DataFrame, rf: pd.Series, haircut: float, bench: str = "SPY") -> pd.DataFrame:
    """Haircut every non-benchmark column of `pool`; the benchmark is returned unchanged."""
    out = pool.copy()
    for c in pool.columns:
        if c != bench:
            out[c] = haircut_returns(pool[c], pool[bench], rf.reindex(pool.index), haircut)
    return out


def annual_alpha_table(pool: pd.DataFrame, rf: pd.Series, periods_per_year: int,
                       bench: str = "SPY") -> pd.DataFrame:
    rows = {}
    for c in pool.columns:
        if c == bench:
            continue
        a, b = capm_alpha(pool[c], pool[bench], rf.reindex(pool.index))
        rows[c] = {"alpha_per_year": a * periods_per_year, "beta": b}
    return pd.DataFrame(rows).T


# ===================================================================== cash flows and path metrics
def contribution_schedule(n_steps: int, periods_per_month: int, mode: str) -> np.ndarray:
    """Deposits per step for a total of 1.0: `lump` (all at step 0) or `monthly` (equal, every month)."""
    c = np.zeros(n_steps)
    if mode == "lump":
        c[0] = 1.0
    elif mode == "monthly":
        at = np.arange(0, n_steps, periods_per_month)
        c[at] = 1.0 / len(at)
    else:
        raise ValueError(f"unknown mode {mode!r}")
    return c


def wealth_paths(R: np.ndarray, contrib: np.ndarray) -> np.ndarray:
    """Account value after each step. R: (paths, steps) simple returns; contrib: (steps,) deposits."""
    W = np.empty_like(R, dtype=float)
    w = np.zeros(R.shape[0])
    for t in range(R.shape[1]):
        w = (w + contrib[t]) * (1.0 + R[:, t])
        W[:, t] = w
    return W


def drawdowns(V: np.ndarray) -> np.ndarray:
    """Drawdown of each unit-value path (start value 1.0 counts as the first peak)."""
    peak = np.maximum(np.maximum.accumulate(V, axis=1), 1.0)
    return V / peak - 1.0


def longest_run(mask: np.ndarray) -> np.ndarray:
    """Longest run of consecutive True per row."""
    run = np.zeros(mask.shape[0])
    best = np.zeros(mask.shape[0])
    for t in range(mask.shape[1]):
        run = (run + 1.0) * mask[:, t]
        best = np.maximum(best, run)
    return best


def yearly_returns(R: np.ndarray, periods_per_year: int) -> np.ndarray:
    n_years = R.shape[1] // periods_per_year
    G = (1.0 + R[:, : n_years * periods_per_year]).reshape(R.shape[0], n_years, periods_per_year)
    return G.prod(axis=2) - 1.0


@dataclass(frozen=True)
class PathMetrics:
    max_dd: np.ndarray               # most negative drawdown (≤ 0)
    underwater_share: np.ndarray     # share of steps at least DEEP_UNDERWATER below the previous peak
    longest_underwater_years: np.ndarray
    years_lagging: np.ndarray        # simulated calendar-length years with a lower return than SPY
    years_behind: np.ndarray         # total time (years) with cumulative unit value below SPY's


def path_metrics(R: np.ndarray, R_bench: np.ndarray, periods_per_year: int) -> PathMetrics:
    V, Vb = np.cumprod(1.0 + R, axis=1), np.cumprod(1.0 + R_bench, axis=1)
    dd = drawdowns(V)
    uw = dd < -1e-12
    lag = (yearly_returns(R, periods_per_year) < yearly_returns(R_bench, periods_per_year)).sum(axis=1)
    behind = (V < Vb * (1 - 1e-12)).sum(axis=1) / periods_per_year
    return PathMetrics(max_dd=dd.min(axis=1), underwater_share=(dd <= -DEEP_UNDERWATER).mean(axis=1),
                       longest_underwater_years=longest_run(uw) / periods_per_year,
                       years_lagging=lag.astype(float), years_behind=behind)


# ===================================================================== simulation
@dataclass
class OutcomeSpec:
    years: Sequence[int] = (5, 10, 20)
    modes: Sequence[str] = ("lump", "monthly")
    n_paths: int = 5000
    mean_block: float = 12.0          # in pool periods
    periods_per_year: int = 12
    bench: str = "SPY"
    seed: int = 20261101


def _q(x: np.ndarray, p: float) -> float:
    return float(np.quantile(x, p))


def simulate(pool: pd.DataFrame, spec: OutcomeSpec) -> pd.DataFrame:
    """One row per (years, mode, book): distribution summaries per $1 of total money put in.

    Paths for different horizons are independent draws; within a horizon every book (and every mode)
    sees the same resampled history, so P(beat SPY) is a paired comparison."""
    if spec.bench not in pool.columns:
        raise ValueError(f"pool needs a {spec.bench!r} column")
    if pool.isna().any().any():
        raise ValueError("pool has NaNs: align and drop before simulating")
    books = list(pool.columns)
    X = pool.to_numpy(dtype=float)
    bi = books.index(spec.bench)
    ppy, ppm = spec.periods_per_year, max(1, spec.periods_per_year // 12)
    rng = np.random.default_rng(spec.seed)
    rows: list[dict] = []
    for years in spec.years:
        n_steps = int(years * ppy)
        acc: dict[tuple[str, str], dict[str, list[np.ndarray]]] = {}
        done = 0
        while done < spec.n_paths:
            n = min(CHUNK, spec.n_paths - done)
            idx = stationary_indices(len(X), n_steps, n, spec.mean_block, rng)
            R = X[idx]                                   # (n, steps, books)
            for mode in spec.modes:
                c = contribution_schedule(n_steps, ppm, mode)
                invested = np.cumsum(c)
                W_b = wealth_paths(R[:, :, bi], c)
                for k, book in enumerate(books):
                    W = W_b if k == bi else wealth_paths(R[:, :, k], c)
                    pm = path_metrics(R[:, :, k], R[:, :, bi], ppy)
                    d = acc.setdefault((mode, book), {})
                    for name, v in {"end": W[:, -1], "beat": W[:, -1] > W_b[:, -1],
                                    "ever_loss": (W <= (1 - LOSS_THRESHOLD) * invested).any(axis=1),
                                    "end_below": W[:, -1] < invested[-1],
                                    "max_dd": pm.max_dd, "uw": pm.underwater_share,
                                    "uw_long": pm.longest_underwater_years, "lag": pm.years_lagging,
                                    "behind": pm.years_behind}.items():
                        d.setdefault(name, []).append(np.asarray(v, dtype=float))
            done += n
        for (mode, book), d in acc.items():
            v = {k: np.concatenate(x) for k, x in d.items()}
            rows.append({
                "years": years, "mode": mode, "book": book,
                "p01": _q(v["end"], 0.01), "p10": _q(v["end"], 0.10),
                "p50": _q(v["end"], 0.50), "p90": _q(v["end"], 0.90),
                "mean": float(v["end"].mean()),
                "p_beat_spy": float(v["beat"].mean()) if book != spec.bench else np.nan,
                "p_ever_loss30": float(v["ever_loss"].mean()), "p_end_below_invested": float(v["end_below"].mean()),
                "maxdd_median": _q(v["max_dd"], 0.50), "maxdd_p10": _q(v["max_dd"], 0.10),
                "maxdd_p01": _q(v["max_dd"], 0.01), "p_dd30": float((v["max_dd"] <= -LOSS_THRESHOLD).mean()),
                "underwater_share_median": _q(v["uw"], 0.50),
                "longest_underwater_median_years": _q(v["uw_long"], 0.50),
                "longest_underwater_p90_years": _q(v["uw_long"], 0.90),
                "years_lagging_median": _q(v["lag"], 0.50) if book != spec.bench else np.nan,
                "years_behind_median": _q(v["behind"], 0.50) if book != spec.bench else np.nan,
                "years_behind_p90": _q(v["behind"], 0.90) if book != spec.bench else np.nan,
            })
    return pd.DataFrame(rows)


def run_cases(pool: pd.DataFrame, rf: pd.Series, spec: OutcomeSpec, haircuts: Iterable[float],
              label: str = "") -> pd.DataFrame:
    """`simulate` once per haircut (same seed, so cases differ only by the haircut)."""
    out = []
    for h in haircuts:
        res = simulate(apply_haircut(pool, rf, h, spec.bench), spec)
        res.insert(0, "haircut", h)
        res.insert(0, "pool", label)
        out.append(res)
    return pd.concat(out, ignore_index=True)
