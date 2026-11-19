"""Research validation toolkit: multiple-testing and overfitting checks on top of the trial registry.

Everything here *evaluates* trials that `research.py` / `periods.py` already ran and logged. It never
touches the holdout and never selects anything by itself.

- **Return store.** `log_trial(..., returns=...)` saves each run's daily returns (strategy `ret` and
  benchmark `bench`) as `<hash>.parquet` and writes the hash to the row's `returns_hash`. Default
  location `~/alpha-bot/data/cache/research_returns/` (gitignored like every other cache;
  `ALPHA_BOT_RETURNS_DIR` overrides; a non-default registry path keeps its own
  `research_returns/` next to it, so tests stay isolated). Series are small and fully reproducible
  by re-running the logged spec.
- **White's Reality Check + Hansen SPA** (`spa_test`, `spa_registry`): is *any* strategy in a set
  better than the benchmark (SPY) after accounting for the search over the set? Stationary
  bootstrap (Politis & Romano 1994) with the Politis-White (2004, Patton et al. 2009 correction)
  automatic block length. Run on daily excess-over-SPY returns, optionally vol-matched.
- **Haircut Sharpe** (`carver_haircut`, `harvey_liu_haircut`): Carver's 0.75× rule of thumb, and
  Harvey & Liu (2015) "Backtesting" multiple-testing haircuts (Bonferroni / Holm / BHY) using the
  registry's trial count and the other trials' own p-values.
- **Carver speed limit** (`speed_limit`, `speed_limit_from_returns`): annual cost in Sharpe units
  ≤ ⅓ × haircut pre-cost Sharpe.
- **Cross-sectional IC** (`cross_sectional_ic`, `strategy_ic`): monthly Spearman IC of a score panel
  against the following months' returns over the whole universe, decay by lag 1..6, hit rate, by year.
- **CSCV / PBO** (`pbo`, `pbo_registry`): Bailey, Borwein, López de Prado & Zhu (2017) probability
  of backtest overfitting over a matrix of trial return series (16 blocks by default).

CLI:
  python -m alpha_bot.backtest.validation spa --strategies spy_voltarget,spy_trend_vol [--mode vol_matched_rf]
  python -m alpha_bot.backtest.validation spa --strategies round1 --window DEV   # one window's rows only
  python -m alpha_bot.backtest.validation pbo --family round1
  python -m alpha_bot.backtest.validation haircut --strategy spy_voltarget
  python -m alpha_bot.backtest.validation speed-limit --strategy spy_voltarget --cost-bps 10
  python -m alpha_bot.backtest.validation backfill-excess    # registry sharpe_excess from saved returns
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import os
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from statistics import NormalDist
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest import research as R

_N = NormalDist()
TRADING_DAYS = 252
CARVER_HAIRCUT = 0.75
SPEED_LIMIT_FRACTION = 1.0 / 3.0
DEFAULT_RETURNS_DIR = Path(os.path.expanduser("~/alpha-bot/data/cache/research_returns"))

# Strategy families in the current registry (research/topics/backtest-results.md).
FAMILIES: dict[str, list[str]] = {
    "round1": ["quality_core", "quality_plus", "quality_plus_mom", "spy_voltarget", "spy_trend_vol",
               "best_A_voltarget"],
    "A": ["quality_core", "quality_plus", "quality_plus_mom", "best_A_voltarget"],
    "B": ["spy_voltarget", "spy_trend_vol"],
}
# Rows whose `sharpe` comes from monthly data (for p-values in the Harvey-Liu haircut).
MONTHLY_KINDS = {"robustness_osap", "robustness_deephist"}


# ===================================================================== return store
def returns_dir(registry: Path | None = None) -> Path:
    env = os.environ.get("ALPHA_BOT_RETURNS_DIR")
    if env:
        return Path(env)
    if registry is not None and Path(registry).resolve() != R.trials_path().resolve():
        return Path(registry).parent / "research_returns"
    return DEFAULT_RETURNS_DIR


def _as_frame(returns: pd.Series | pd.DataFrame) -> pd.DataFrame:
    if isinstance(returns, pd.Series):
        return returns.rename("ret").to_frame()
    df = returns.copy()
    if "ret" not in df.columns:
        raise ValueError("returns frame needs a 'ret' column (and optionally 'bench')")
    return df[[c for c in ("ret", "bench") if c in df.columns]]


def save_returns(returns: pd.Series | pd.DataFrame, row: dict | None = None, registry: Path | None = None) -> str:
    """Save a daily return series (and its benchmark) under a content hash; return the hash."""
    df = _as_frame(returns).astype(float)
    df.index = pd.DatetimeIndex(df.index)
    row = row or {}
    spec = json.dumps({k: str(row.get(k, "")) for k in ("strategy", "params", "kind", "slippage_bps")},
                      sort_keys=True)
    h = hashlib.sha256(spec.encode())
    h.update(df.index.asi8.tobytes())
    h.update(np.ascontiguousarray(df.to_numpy()).tobytes())
    digest = h.hexdigest()[:16]
    d = returns_dir(registry)
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{digest}.parquet"
    if not path.exists():
        df.to_parquet(path)
    return digest


def load_returns(digest: str, registry: Path | None = None) -> pd.DataFrame:
    return pd.read_parquet(returns_dir(registry) / f"{digest}.parquet")


def resolve_window(window: str | tuple[Any, Any]) -> tuple[pd.Timestamp, pd.Timestamp]:
    """(start, end) of a registry window filter: a prereg window name (DEV, PRE_DEV, INTL, DEEPHIST: the
    widest bounds that window may take, `research.prereg.WINDOW_LIMITS`), "YYYY-MM-DD:YYYY-MM-DD", or a pair."""
    if isinstance(window, str):
        from alpha_bot.research.prereg import WINDOW_LIMITS
        if window.upper() in WINDOW_LIMITS:
            a, b = WINDOW_LIMITS[window.upper()]
        elif ":" in window:
            a, b = window.split(":", 1)
        else:
            raise ValueError(f"window must be one of {sorted(WINDOW_LIMITS)} or 'start:end', not {window!r}")
    else:
        a, b = window
    start, end = pd.Timestamp(a), pd.Timestamp(b)
    if start > end:
        raise ValueError(f"window start {start.date()} is after its end {end.date()}")
    return start, end


def registry_returns(registry: Path | None = None, strategies: Iterable[str] | None = None,
                     kinds: Iterable[str] = ("dev", "rerun"), slippage_bps: float | None = 5.0,
                     window: str | tuple[Any, Any] | None = None) -> dict[str, pd.DataFrame]:
    """Saved return series for registry rows, one per spec (strategy, params, slippage, period; the
    latest row with saved returns wins). Keys are strategy names (suffixed if a strategy has several
    specs). `window` (`resolve_window`) keeps only rows whose period lies inside it, so a family logged on
    several windows (e.g. round 1: DEV and 1993–2015 re-runs) yields one comparable set."""
    t = R.load_trials(registry)
    if t.empty or "returns_hash" not in t.columns:
        return {}
    t = t[t["returns_hash"].notna() & (t["returns_hash"].astype(str) != "")]
    t = t[t["kind"].isin(list(kinds))]
    if strategies is not None:
        t = t[t["strategy"].isin(list(strategies))]
    if window is not None:
        ws, we = resolve_window(window)
        ps = pd.to_datetime(t["period_start"], errors="coerce")
        pe = pd.to_datetime(t["period_end"], errors="coerce")
        t = t[(ps >= ws) & (pe <= we)]
    if slippage_bps is not None:
        t = t[pd.to_numeric(t["slippage_bps"], errors="coerce") == slippage_bps]
    t = t.drop_duplicates(["strategy", "params", "slippage_bps", "period_start", "period_end"], keep="last")
    out: dict[str, pd.DataFrame] = {}
    for _, r in t.iterrows():
        key = r["strategy"] if r["strategy"] not in out else f"{r['strategy']}#{len(out)}"
        out[key] = load_returns(str(r["returns_hash"]), registry)
    return out


VOL_MATCHED_DEFAULT = "vol_matched_rf"   # audit 2026-11 (B-3): vol-matched comparisons finance leverage at T-bills


def family_rf(series: dict[str, pd.DataFrame]) -> pd.Series:
    """Daily T-bill returns (FRED DTB3 via longhist CASH, local cache only) on the union of the series'
    dates. Research windows only (≤ 2022-12-31; later dates raise `HoldoutViolation` in longhist).
    Raises ValueError if the DTB3 cache is missing (e.g. CI), so a vol-matched SPA never silently
    falls back to rf = 0."""
    from alpha_bot.data import riskfree  # lazy: riskfree → longhist → research

    idx = pd.DatetimeIndex(sorted(set().union(*[pd.DatetimeIndex(df.index) for df in series.values()])))
    rf = riskfree.tbill_returns(idx, download=False) if len(idx) else None
    if rf is None:
        raise ValueError("vol_matched_rf: no T-bill series (DTB3 cache missing); pass rf explicitly")
    return rf


def excess_matrix(series: dict[str, pd.DataFrame], mode: str = "excess", rf: pd.Series | str | None = None
                  ) -> pd.DataFrame:
    """Dates × strategies matrix of daily excess-over-benchmark returns on the common dates.

    mode="excess": r − b. mode="vol_matched": r·σ_b/σ_r − b, i.e. each strategy levered (ex post) to the
    benchmark's volatility, so a positive mean ⇔ higher Sharpe than the benchmark (rf = 0).
    mode="vol_matched_rf" (needs `rf`, daily T-bill returns): rf + k·(r − rf) − b with
    k = σ(b − rf)/σ(r − rf), i.e. the leverage is financed at T-bills, so a positive mean ⇔ a higher
    Sharpe *in excess of T-bills* than the benchmark. Prefer it: at rf = 0 matching scales the T-bill
    yield of a low-vol book up as if it were alpha (audit 2026-11: 1993–2015 family p 0.001 → 0.027).
    rf="auto" loads the T-bill series from the local DTB3 cache (`family_rf`).
    mode="raw": r (no benchmark)."""
    if mode == "vol_matched_rf" and rf is None:
        raise ValueError("mode='vol_matched_rf' needs rf (daily T-bill returns, or 'auto')")
    if mode == "vol_matched_rf" and isinstance(rf, str):
        if rf != "auto":
            raise ValueError(f"rf must be 'auto' or a Series, not {rf!r}")
        rf = family_rf(series)
    cols = {}
    for k, df in series.items():
        r = df["ret"]
        if mode == "raw":
            cols[k] = r
            continue
        if "bench" not in df.columns:
            raise ValueError(f"{k}: no benchmark returns saved")
        b = df["bench"]
        if mode == "excess":
            cols[k] = r - b
        elif mode == "vol_matched":
            cols[k] = r * (b.std() / r.std()) - b
        elif mode == "vol_matched_rf":
            f = pd.Series(rf, dtype=float).reindex(r.index)
            kk = (b - f).std() / (r - f).std()
            cols[k] = f + kk * (r - f) - b
        else:
            raise ValueError(f"unknown mode {mode!r}")
    return pd.DataFrame(cols).dropna()


# ===================================================================== stationary bootstrap
def optimal_block_length(x: np.ndarray | pd.Series) -> float:
    """Politis & White (2004) automatic mean block length for the stationary bootstrap, with the
    Patton, Politis & White (2009) correction. Returns ≥ 1."""
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    n = len(x)
    if n < 10:
        return 1.0
    x = x - x.mean()
    kn = max(5, int(math.ceil(math.sqrt(math.log10(n)))))
    m_max = int(math.ceil(math.sqrt(n))) + kn
    b_max = math.ceil(min(3 * math.sqrt(n), n / 3))
    c = 2.0
    var0 = float(x @ x) / n
    if var0 <= 0:
        return 1.0
    acov = np.array([float(x[: n - k] @ x[k:]) / n for k in range(m_max + 1)])
    rho = acov[1:] / var0
    thresh = c * math.sqrt(math.log10(n) / n)
    m_hat = None
    for m in range(1, m_max - kn + 1):
        if np.all(np.abs(rho[m: m + kn]) < thresh):   # rho index j ↔ lag j+1
            m_hat = m
            break
    if m_hat is None:
        m_hat = m_max
    big_m = min(2 * m_hat, m_max)
    k = np.arange(-big_m, big_m + 1)
    t = np.abs(k) / big_m
    lam = np.where(t <= 0.5, 1.0, np.where(t <= 1.0, 2 * (1 - t), 0.0))
    r_k = acov[np.abs(k)]
    g_hat = float(np.sum(lam * np.abs(k) * r_k))
    sd0 = float(np.sum(lam * r_k))
    d_sb = 2 * sd0 ** 2
    if d_sb <= 0 or g_hat == 0:
        return 1.0
    b = (2 * g_hat ** 2 / d_sb) ** (1 / 3) * n ** (1 / 3)
    return float(min(max(b, 1.0), b_max))


def stationary_bootstrap_indices(n: int, n_boot: int, mean_block: float, rng: np.random.Generator) -> np.ndarray:
    """(n_boot, n) resampling indices: blocks start uniformly, lengths ~ Geometric(1/mean_block),
    wrapping around the end (Politis & Romano 1994)."""
    p = 1.0 / max(mean_block, 1.0)
    idx = np.empty((n_boot, n), dtype=np.int64)
    idx[:, 0] = rng.integers(0, n, n_boot)
    starts = rng.integers(0, n, (n_boot, n))
    restart = rng.random((n_boot, n)) < p
    for t in range(1, n):
        idx[:, t] = np.where(restart[:, t], starts[:, t], (idx[:, t - 1] + 1) % n)
    return idx


def _bootstrap_means(d: np.ndarray, n_boot: int, mean_block: float, seed: int) -> np.ndarray:
    """(n_boot, K) bootstrap sample means of the columns of d (T × K), common indices across columns."""
    n = d.shape[0]
    rng = np.random.default_rng(seed)
    out = np.empty((n_boot, d.shape[1]))
    chunk = 250
    for s in range(0, n_boot, chunk):
        b = min(chunk, n_boot - s)
        idx = stationary_bootstrap_indices(n, b, mean_block, rng)
        w = np.stack([np.bincount(row, minlength=n) for row in idx]).astype(float)
        out[s: s + b] = w @ d / n
    return out


# ===================================================================== Reality Check / SPA
@dataclass
class SPAResult:
    p_rc: float                  # White's Reality Check (non-studentized, least favourable null)
    p_spa_lower: float           # Hansen SPA, liberal bound
    p_spa_consistent: float      # Hansen SPA_c (the headline number)
    p_spa_upper: float           # Hansen SPA, conservative bound (studentized RC)
    stat_rc: float
    stat_spa: float
    n_obs: int
    n_boot: int
    block_length: float
    table: pd.DataFrame          # per strategy: ann. mean excess, t (bootstrap s.e.), ann. Sharpe of excess
    best: str
    mode: str = "excess"

    def __str__(self) -> str:
        return (f"SPA over {len(self.table)} strategies, {self.n_obs} days, mode={self.mode}, "
                f"block {self.block_length:.1f}, B={self.n_boot}: best={self.best}  "
                f"p(SPA_c)={self.p_spa_consistent:.3f} [lower {self.p_spa_lower:.3f}, upper "
                f"{self.p_spa_upper:.3f}]  p(RC)={self.p_rc:.3f}\n"
                + self.table.to_string(float_format=lambda v: f"{v:+.4f}"))


def spa_test(excess: pd.DataFrame | np.ndarray, *, n_boot: int = 2000, block_length: float | None = None,
             seed: int = 0, mode: str = "excess") -> SPAResult:
    """White (2000) Reality Check and Hansen (2005) SPA test.

    `excess`: T × K performance differentials vs the benchmark (positive = strategy better), e.g.
    daily excess-over-SPY returns. H0: no strategy has positive expected excess. Small p ⇒ at least one
    strategy beats the benchmark even after the search over all K. Bootstrap s.e. for studentizing;
    `block_length=None` uses the Politis-White estimate averaged over columns."""
    df = pd.DataFrame(excess).dropna()
    names = [str(c) for c in df.columns]
    d = df.to_numpy(dtype=float)
    n, k = d.shape
    if n < 30 or k < 1:
        raise ValueError("SPA needs ≥ 30 aligned observations and ≥ 1 strategy")
    if block_length is None:
        block_length = float(np.mean([optimal_block_length(d[:, j]) for j in range(k)]))
    dbar = d.mean(axis=0)
    bm = _bootstrap_means(d, n_boot, block_length, seed)
    omega = np.sqrt(n) * bm.std(axis=0, ddof=1)
    omega = np.where(omega > 0, omega, np.inf)
    z = bm - dbar                                          # centred bootstrap means
    sn = math.sqrt(n)
    stat_rc = float(np.max(sn * dbar))
    stat_spa = float(max(np.max(sn * dbar / omega), 0.0))
    p_rc = float(np.mean(np.max(sn * z, axis=1) >= stat_rc))
    thresh = np.sqrt(omega ** 2 / n * 2 * math.log(math.log(n)))
    mus = {"lower": np.minimum(dbar, 0.0), "consistent": np.where(dbar <= -thresh, dbar, 0.0),
           "upper": np.zeros(k)}
    p = {}
    for key, mu in mus.items():
        sim = np.maximum(np.max(sn * (z + mu) / omega, axis=1), 0.0)
        p[key] = float(np.mean(sim >= stat_spa)) if stat_spa > 0 else 1.0
    se = omega / sn
    sd = d.std(axis=0, ddof=1)
    table = pd.DataFrame({"mean_excess_ann": dbar * TRADING_DAYS, "t_boot": dbar / se,
                          "sharpe_excess_ann": np.where(sd > 0, dbar / sd, 0.0) * math.sqrt(TRADING_DAYS)},
                         index=names)
    return SPAResult(p_rc, p["lower"], p["consistent"], p["upper"], stat_rc, stat_spa, n, n_boot, block_length,
                     table, names[int(np.argmax(dbar / se))], mode)


def spa_registry(strategies: Iterable[str] | None = None, *, registry: Path | None = None,
                 kinds: Iterable[str] = ("dev", "rerun"), mode: str = "excess", slippage_bps: float | None = 5.0,
                 window: str | tuple[Any, Any] | None = None, **kw) -> SPAResult:
    """SPA vs the saved benchmark (SPY) over every registry row with saved returns (one per spec)
    for `strategies` (a list, a family name in FAMILIES, or None = all), optionally only rows inside
    `window` (`registry_returns`). Raises ValueError if the selected series share no dates."""
    if isinstance(strategies, str):
        strategies = FAMILIES.get(strategies, [strategies])
    series = registry_returns(registry, strategies, kinds, slippage_bps, window=window)
    if not series:
        raise ValueError("no registry rows with saved returns match" + (f" inside window {window!r}" if window else ""))
    rf = kw.pop("rf", "auto" if mode == "vol_matched_rf" else None)
    ex = excess_matrix(series, mode, rf=rf)
    if len(ex) < 30 and window is None:
        raise ValueError(f"only {len(ex)} common dates across {len(series)} series: the rows span different "
                         "windows; pass window= (CLI --window DEV / PRE_DEV / start:end)")
    return spa_test(ex, mode=mode, **kw)


def spa_vol_matched(series: dict[str, pd.DataFrame], *, rf: pd.Series | str = "auto", **kw) -> SPAResult:
    """The default vol-matched SPA (audit 2026-11 follow-up): each book levered to the benchmark's
    volatility with the leverage financed at T-bills (`excess_matrix(mode="vol_matched_rf")`), so a
    positive mean means a higher excess-of-T-bill Sharpe than SPY. The rf = 0 `vol_matched` variant is
    kept only to compare with results published before 2026-11."""
    return spa_test(excess_matrix(series, VOL_MATCHED_DEFAULT, rf=rf), mode=VOL_MATCHED_DEFAULT, **kw)


# ===================================================================== haircut Sharpe
def carver_haircut(sharpe: float, factor: float = CARVER_HAIRCUT) -> float:
    """Carver's rule of thumb: expect live Sharpe ≈ 0.75 × backtest Sharpe."""
    return factor * sharpe


def adjust_pvalues(p: Sequence[float], method: str) -> np.ndarray:
    """Multiple-testing adjusted p-values: "bonferroni", "holm" (step-down FWER), or "bhy"
    (Benjamini-Hochberg-Yekutieli step-up FDR under arbitrary dependence)."""
    p = np.clip(np.nan_to_num(np.asarray(p, dtype=float), nan=1.0), 0.0, 1.0)
    m = len(p)
    if m == 0:
        return p
    if method == "bonferroni":
        return np.minimum(p * m, 1.0)
    order = np.argsort(p)
    ps = p[order]
    if method == "holm":
        adj = np.maximum.accumulate((m - np.arange(m)) * ps)
    elif method == "bhy":
        c_m = float(np.sum(1.0 / np.arange(1, m + 1)))
        raw = ps * m * c_m / np.arange(1, m + 1)
        adj = np.minimum.accumulate(raw[::-1])[::-1]
    else:
        raise ValueError(f"unknown method {method!r}")
    out = np.empty(m)
    out[order] = np.minimum(adj, 1.0)
    return out


def sharpe_pvalue(sharpe_ann: float, n_obs: float, periods_per_year: int = TRADING_DAYS) -> float:
    """Two-sided p-value of an annualized Sharpe ratio, t = SR·√years (Harvey & Liu 2015, iid)."""
    if not (np.isfinite(sharpe_ann) and np.isfinite(n_obs)) or n_obs <= 1:
        return 1.0
    t = abs(sharpe_ann) * math.sqrt(n_obs / periods_per_year)
    return 2 * (1 - _N.cdf(t))


def harvey_liu_haircut(sharpe_ann: float, n_obs: int, n_trials: int, other_pvalues: Sequence[float] = (),
                       periods_per_year: int = TRADING_DAYS) -> pd.DataFrame:
    """Harvey & Liu (2015) haircut Sharpe: adjust this trial's p-value for `n_trials` tests (Bonferroni,
    Holm, BHY), convert back to a Sharpe. `other_pvalues` are the other trials' p-values (missing ones
    are padded with 1, i.e. treated as insignificant). Returns one row per method with the adjusted
    p-value, haircut Sharpe and haircut (fraction of Sharpe lost)."""
    years = n_obs / periods_per_year
    p0 = sharpe_pvalue(sharpe_ann, n_obs, periods_per_year)
    n_trials = max(int(n_trials), len(other_pvalues) + 1, 1)
    others = list(other_pvalues)[: n_trials - 1]
    allp = np.array([p0, *others, *([1.0] * (n_trials - 1 - len(others)))])
    rows = {}
    for method in ("bonferroni", "holm", "bhy"):
        padj = float(adjust_pvalues(allp, method)[0])
        if sharpe_ann <= 0 or padj >= 1:
            sr_adj = 0.0 if sharpe_ann > 0 else sharpe_ann
        else:
            sr_adj = _N.inv_cdf(1 - padj / 2) / math.sqrt(years)
            sr_adj = min(sr_adj, sharpe_ann)
        hc = 1 - sr_adj / sharpe_ann if sharpe_ann > 0 else float("nan")
        rows[method] = {"p_single": p0, "p_adj": padj, "sharpe_adj": sr_adj, "haircut": hc}
    return pd.DataFrame(rows).T


def registry_pvalues(t: pd.DataFrame) -> np.ndarray:
    """Per-row Sharpe p-values for registry rows (NaN Sharpe → 1; monthly kinds use 12/yr)."""
    out = []
    for _, r in t.iterrows():
        ppy = 12 if r["kind"] in MONTHLY_KINDS else TRADING_DAYS
        out.append(sharpe_pvalue(float(pd.to_numeric(r["sharpe"], errors="coerce")),
                                 float(pd.to_numeric(r["n_obs"], errors="coerce")), ppy))
    return np.array(out)


# ===================================================================== speed limit
@dataclass
class SpeedLimit:
    cost_sharpe: float           # annual cost in Sharpe units
    limit: float                 # ⅓ × haircut pre-cost Sharpe
    pre_cost_sharpe: float
    passes: bool
    basis: str = "absolute"

    def __str__(self) -> str:
        return (f"speed limit ({self.basis}): cost {self.cost_sharpe:.3f} SR/yr vs limit {self.limit:.3f} "
                f"(⅓ × 0.75 × pre-cost SR {self.pre_cost_sharpe:.3f}) → {'PASS' if self.passes else 'FAIL'}")


def speed_limit(annual_turnover: float, cost_bps: float, vol: float, pre_cost_sharpe: float, *,
                haircut: float = CARVER_HAIRCUT, fraction: float = SPEED_LIMIT_FRACTION,
                basis: str = "absolute") -> SpeedLimit:
    """Carver's speed limit. `annual_turnover` = Σ|traded notional|/equity per year (both sides, as
    the vector engine reports it), `cost_bps` per unit traded, `vol` annualized (of the strategy, or the
    tracking error for an excess-return basis). Pass iff cost ≤ fraction × haircut × pre-cost Sharpe."""
    cost_sr = annual_turnover * cost_bps / 1e4 / vol if vol > 0 else float("inf")
    limit = fraction * haircut * pre_cost_sharpe
    return SpeedLimit(cost_sr, limit, pre_cost_sharpe, bool(pre_cost_sharpe > 0 and cost_sr <= limit), basis)


def speed_limit_from_returns(ret: pd.Series, annual_turnover: float, *, cost_bps: float = 10.0,
                             slippage_bps_in_returns: float = 5.0, bench: pd.Series | None = None,
                             basis: str = "absolute") -> SpeedLimit:
    """Speed limit from a net daily return series: the pre-cost mean adds back the costs already in
    the returns (turnover × slippage_bps_in_returns). basis="excess" works on returns minus `bench`
    (pre-cost excess Sharpe, cost scaled by tracking error), as in the R2-1 pre-registration."""
    r = pd.Series(ret).dropna()
    if basis == "excess":
        if bench is None:
            raise ValueError("basis='excess' needs bench")
        r = (r - pd.Series(bench).reindex(r.index)).dropna()
    vol = float(r.std() * math.sqrt(TRADING_DAYS))
    pre_mean = float(r.mean() * TRADING_DAYS) + annual_turnover * slippage_bps_in_returns / 1e4
    pre_sr = pre_mean / vol if vol > 0 else 0.0
    return speed_limit(annual_turnover, cost_bps, vol, pre_sr, basis=basis)


def speed_limit_from_row(row: dict | pd.Series, cost_bps: float = 10.0) -> SpeedLimit:
    """Absolute-basis speed limit from registry metrics alone (Sharpe, volatility, turnover, slippage)."""
    vol = float(row["volatility"])
    turn = float(row["annual_turnover"])
    pre_sr = (float(row["sharpe"]) * vol + turn * float(row["slippage_bps"]) / 1e4) / vol
    return speed_limit(turn, cost_bps, vol, pre_sr)


# ===================================================================== cross-sectional IC
def month_end_dates(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Last trading day of each calendar month in `index`."""
    s = pd.Series(index, index=index)
    return pd.DatetimeIndex(s.groupby(index.to_period("M")).max().to_numpy())


def _row_spearman(a: pd.DataFrame, b: pd.DataFrame, min_names: int) -> pd.Series:
    ok = a.notna() & b.notna()
    ra = a.where(ok).rank(axis=1)
    rb = b.where(ok).rank(axis=1)
    ra = ra.sub(ra.mean(axis=1), axis=0)
    rb = rb.sub(rb.mean(axis=1), axis=0)
    num = (ra * rb).sum(axis=1)
    den = np.sqrt((ra ** 2).sum(axis=1) * (rb ** 2).sum(axis=1))
    ic = num / den.where(den > 0)
    return ic.where(ok.sum(axis=1) >= min_names)


@dataclass
class ICResult:
    ic: pd.DataFrame             # decision month-end × lag (months): Spearman IC
    summary: pd.DataFrame        # per lag: mean, std, t, ICIR (annualized), hit rate, months
    by_year: pd.DataFrame        # lag-1 IC per calendar year: mean, t, months
    n_names: pd.Series           # names with both score and return, per decision (lag 1)

    def __str__(self) -> str:
        return ("IC decay by lag (months):\n" + self.summary.to_string(float_format=lambda v: f"{v:+.4f}")
                + "\nLag-1 IC by year:\n" + self.by_year.to_string(float_format=lambda v: f"{v:+.4f}"))


def newey_west_t(x: pd.Series | np.ndarray, lags: int) -> float:
    """t-statistic of the mean of `x` with a Newey-West (Bartlett) HAC standard error, `lags` lags.
    lags = 0 gives mean / (σ_ddof0 / √n). Use lags = h − 1 for overlapping h-period returns."""
    v = np.asarray(pd.Series(x).dropna(), dtype=float)
    n = len(v)
    if n < 3:
        return float("nan")
    d = v - v.mean()
    lr = float(d @ d) / n
    for k in range(1, min(int(lags), n - 1) + 1):
        lr += 2 * (1 - k / (lags + 1)) * float(d[k:] @ d[:-k]) / n
    return float(v.mean() / math.sqrt(lr / n)) if lr > 0 else float("nan")


def cross_sectional_ic(scores: pd.DataFrame, prices: pd.DataFrame, *, universe: pd.DataFrame | None = None,
                       lags: Iterable[int] = range(1, 7), min_names: int = 20, entry: str = "next",
                       horizon: int = 1) -> ICResult:
    """Monthly cross-sectional Spearman IC of `scores` (dates × symbols, higher = better, point-in-time)
    vs the one-month return `lag` months ahead.

    Decisions are month-ends of `prices.index`. With entry="next" (default), `prices` should be the
    *open* panel and each month's return runs from the open after one decision to the open after the
    next one — the backtests' "decide at close t, fill at open t+1". entry="same" uses prices on the
    decision dates themselves (close-to-close). Lag L at decision k is the return over month k+L−1 → k+L.
    Names that stop trading before the next price point drop out (mild survivorship optimism).
    `horizon` = h > 1 uses the cumulative h-month return (decision k → k+h) instead of one month; the
    monthly IC series then overlaps, so the summary's `t_nw` (Newey-West, h − 1 lags) is the honest t."""
    prices = prices.sort_index()
    idx = prices.index
    dec = month_end_dates(idx)
    if entry == "next":
        pos = idx.get_indexer(dec) + 1
        px = pd.DataFrame(np.nan, index=dec, columns=prices.columns)
        valid = pos < len(idx)
        px.loc[dec[valid]] = prices.iloc[pos[valid]].to_numpy()
    elif entry == "same":
        px = prices.loc[dec]
    else:
        raise ValueError(entry)
    monthly = px.shift(-int(horizon)) / px - 1                # return attributed to the decision it starts at
    sc = scores.reindex(index=dec, columns=prices.columns)
    if universe is not None:
        sc = sc.where(universe.reindex(index=dec, columns=prices.columns).fillna(False).astype(bool))
    ics, names = {}, None
    for lag in lags:
        fwd = monthly.shift(-(lag - 1))
        ics[lag] = _row_spearman(sc, fwd, min_names)
        if lag == 1:
            names = (sc.notna() & fwd.notna()).sum(axis=1)
    ic = pd.DataFrame(ics)
    rows = {}
    for lag in ic.columns:
        x = ic[lag].dropna()
        sd = x.std(ddof=1) if len(x) > 1 else float("nan")
        rows[lag] = {"mean_ic": x.mean(), "std_ic": sd, "t_stat": x.mean() / sd * math.sqrt(len(x)) if sd else np.nan,
                     "t_nw": newey_west_t(x, int(horizon) - 1),
                     "icir_ann": x.mean() / sd * math.sqrt(12) if sd else np.nan, "hit_rate": (x > 0).mean(),
                     "months": float(len(x))}
    summary = pd.DataFrame(rows).T
    summary.index.name = "lag"
    first = ic[ic.columns[0]].dropna()
    by = first.groupby(first.index.year)
    by_year = pd.DataFrame({"mean_ic": by.mean(), "t_stat": by.mean() / by.std(ddof=1) * np.sqrt(by.count()),
                            "months": by.count().astype(float)})
    by_year.index.name = "year"
    return ICResult(ic, summary, by_year, names if names is not None else pd.Series(dtype=float))


def strategy_ic(strategy, data, fundamentals: Any | None = None, **kw) -> ICResult:
    """IC of a SignalStrategy's `scores()` over `data`'s universe (entry at the next open)."""
    sc = strategy.scores(data, fundamentals)
    return cross_sectional_ic(sc, data.open, universe=data.universe, **kw)


# ===================================================================== CSCV / PBO
@dataclass
class PBOResult:
    pbo: float                   # P(IS-best config ranks below the OOS median)
    logits: np.ndarray
    n_combinations: int
    n_blocks: int
    is_best_oos: np.ndarray      # OOS Sharpe of the IS-best config, per combination
    is_best_is: np.ndarray
    prob_oos_loss: float         # P(OOS Sharpe of IS-best < 0)
    degradation_slope: float     # OLS slope of OOS on IS Sharpe of the IS-best config
    names: list[str] = field(default_factory=list)
    best_counts: pd.Series | None = None

    def __str__(self) -> str:
        return (f"CSCV over {len(self.names)} configs, {self.n_blocks} blocks, {self.n_combinations} splits: "
                f"PBO {self.pbo:.3f}, P(OOS SR<0) {self.prob_oos_loss:.3f}, degradation slope "
                f"{self.degradation_slope:+.2f}\nIS-best frequency:\n"
                + (self.best_counts.to_string() if self.best_counts is not None else ""))


def pbo(returns: pd.DataFrame | np.ndarray, n_blocks: int = 16, periods_per_year: int = TRADING_DAYS) -> PBOResult:
    """Combinatorially symmetric cross-validation (Bailey, Borwein, López de Prado & Zhu 2017).

    `returns`: T × N matrix (dates × trial configs, same dates). Rows are cut into `n_blocks`
    contiguous blocks; for every split into n_blocks/2 IS blocks and the complement OOS, take the
    config with the best IS Sharpe and its OOS relative rank ω ∈ (0, 1); logit λ = ln(ω/(1−ω)).
    PBO = share of splits with λ ≤ 0 (the IS winner is at or below the OOS median)."""
    df = pd.DataFrame(returns).dropna()
    names = [str(c) for c in df.columns]
    x = df.to_numpy(dtype=float)
    t, n = x.shape
    if n < 2 or n_blocks % 2 or t < 2 * n_blocks:
        raise ValueError("PBO needs ≥ 2 configs, an even n_blocks and ≥ 2 rows per block")
    blocks = np.array_split(np.arange(t), n_blocks)
    s1 = np.stack([x[b].sum(axis=0) for b in blocks])        # (S, N)
    s2 = np.stack([(x[b] ** 2).sum(axis=0) for b in blocks])
    cnt = np.array([len(b) for b in blocks], dtype=float)
    combos = np.array([[i in c for i in range(n_blocks)] for c in itertools.combinations(range(n_blocks),
                                                                                           n_blocks // 2)], float)

    def sharpe(mask):
        c = mask @ cnt
        m1 = (mask @ s1) / c[:, None]
        var = ((mask @ s2) - c[:, None] * m1 ** 2) / (c[:, None] - 1)
        return m1 / np.sqrt(np.where(var > 0, var, np.nan)) * math.sqrt(periods_per_year)

    sr_is, sr_oos = sharpe(combos), sharpe(1 - combos)
    best = np.nanargmax(sr_is, axis=1)
    rows = np.arange(len(combos))
    oos_best = sr_oos[rows, best]
    rank = (sr_oos < oos_best[:, None]).sum(axis=1) + 1        # 1 = worst OOS
    omega = rank / (n + 1)
    logits = np.log(omega / (1 - omega))
    is_best = sr_is[rows, best]
    slope = float(np.polyfit(is_best, oos_best, 1)[0]) if np.std(is_best) > 0 else float("nan")
    counts = pd.Series(np.bincount(best, minlength=n), index=names, name="splits_as_IS_best")
    return PBOResult(float(np.mean(logits <= 0)), logits, len(combos), n_blocks, oos_best, is_best,
                     float(np.mean(oos_best < 0)), slope, names, counts)


def pbo_registry(strategies: Iterable[str] | str | None = "round1", *, registry: Path | None = None,
                 kinds: Iterable[str] = ("dev", "rerun"), mode: str = "raw", n_blocks: int = 16) -> PBOResult:
    if isinstance(strategies, str):
        strategies = FAMILIES.get(strategies, [strategies])
    series = registry_returns(registry, strategies, kinds)
    if len(series) < 2:
        raise ValueError("PBO needs ≥ 2 registry rows with saved returns")
    return pbo(excess_matrix(series, mode, rf="auto" if mode == "vol_matched_rf" else None), n_blocks)


# ===================================================================== summaries
def summarize(row: dict | pd.Series, *, registry: Path | None = None, returns: pd.Series | None = None,
              bench: pd.Series | None = None, turnover: float | None = None, cost_bps: float = 10.0,
              rf: Any = "auto") -> dict:
    """Validation numbers for one logged trial: Carver + Harvey-Liu haircut Sharpe with N = the
    registry's trial count, DSR, and (given returns) excess PSR and speed limits.

    Naming: `sharpe_excess` here is the Sharpe of returns in excess of **SPY** (unchanged key);
    `sharpe_excess_tbill` is the Sharpe in excess of **T-bills** (the registry's `sharpe_excess`
    column if filled, else computed from `returns` with `rf`, see `research.resolve_rf`), with
    `bench_sharpe_excess_tbill` for SPY when `bench` is given."""
    row = dict(row)
    sharpe = float(row.get("sharpe", np.nan))
    n_obs = int(float(row.get("n_obs", 0) or 0))
    t = R.load_trials(registry)
    n_all, var_all = R.trial_stats(registry)
    others = t[~t["kind"].isin(R.NOT_TRIALS)] if not t.empty else t
    if not others.empty and row.get("timestamp"):
        same = ((others["timestamp"].astype(str) == str(row.get("timestamp")))
                & (others["strategy"] == row.get("strategy")) & (others["kind"] == row.get("kind")))
        if same.any():
            others = others.drop(others.index[same.to_numpy().nonzero()[0][:1]])
    n = max(n_all, len(others) + 1)
    hl = harvey_liu_haircut(sharpe, n_obs, n, registry_pvalues(others) if len(others) else ())
    out: dict[str, Any] = {"strategy": row.get("strategy"), "sharpe": sharpe, "n_trials": n,
                           "sharpe_haircut": carver_haircut(sharpe)}
    for m in hl.index:
        out[f"sharpe_hl_{m}"] = float(hl.loc[m, "sharpe_adj"])
        out[f"haircut_hl_{m}"] = float(hl.loc[m, "haircut"])
    logged_x = pd.to_numeric(pd.Series([row.get("sharpe_excess")]), errors="coerce").iloc[0]
    if pd.notna(logged_x):
        out["sharpe_excess_tbill"] = float(logged_x)
    if returns is not None and len(returns) > 3:
        from alpha_bot.reports.metrics import sharpe_ratio
        rfs = R.resolve_rf(rf, None, pd.DatetimeIndex(returns.index))
        if rfs is not None:
            out.setdefault("sharpe_excess_tbill", sharpe_ratio(returns, rfs))
            if bench is not None:
                out["bench_sharpe_excess_tbill"] = sharpe_ratio(bench.reindex(returns.index), rfs)
        sr = R.sharpe_per_period(returns)
        sk, ku = R.return_moments(returns)
        out["dsr_registry"] = R.deflated_sharpe(sr, len(returns), n_all, var_all, sk, ku)
        if bench is not None:
            ex = (returns - bench.reindex(returns.index)).dropna()
            esk, eku = R.return_moments(ex)
            out["psr_excess"] = R.probabilistic_sharpe(R.sharpe_per_period(ex), len(ex), esk, eku)
            # Harvey-Liu on the excess-over-SPY Sharpe (the claim that matters). The other trials'
            # excess p-values aren't in the registry, so they are padded with 1 (Holm = Bonferroni).
            out["sharpe_excess"] = R.sharpe_per_period(ex) * math.sqrt(TRADING_DAYS)
            hle = harvey_liu_haircut(out["sharpe_excess"], len(ex), n)
            for m in hle.index:
                out[f"sharpe_excess_hl_{m}"] = float(hle.loc[m, "sharpe_adj"])
        if turnover is not None:
            slip = float(row.get("slippage_bps", 5.0) or 5.0)
            out["speed_limit"] = speed_limit_from_returns(returns, turnover, cost_bps=cost_bps,
                                                          slippage_bps_in_returns=slip)
            if bench is not None:
                out["speed_limit_excess"] = speed_limit_from_returns(returns, turnover, cost_bps=cost_bps,
                                                                     slippage_bps_in_returns=slip, bench=bench,
                                                                     basis="excess")
    elif row.get("annual_turnover") not in (None, "") and pd.notna(row.get("annual_turnover")):
        out["speed_limit"] = speed_limit_from_row(row, cost_bps)
    return out


def format_summary(row: dict | pd.Series, **kw) -> str:
    s = summarize(row, **kw)
    lines = [f"\nValidation (N = {s['n_trials']} registry trials): Sharpe {s['sharpe']:.3f} → Carver ×0.75 "
             f"{s['sharpe_haircut']:.3f}; Harvey-Liu haircut Bonferroni {s['sharpe_hl_bonferroni']:.3f} / "
             f"Holm {s['sharpe_hl_holm']:.3f} / BHY {s['sharpe_hl_bhy']:.3f}"]
    if "sharpe_excess_tbill" in s:
        lines.append(f"Sharpe after T-bills (return per unit of risk, after counting the interest cash earns) "
                     f"{s['sharpe_excess_tbill']:.3f}"
                     + (f" vs SPY {s['bench_sharpe_excess_tbill']:.3f}" if "bench_sharpe_excess_tbill" in s else ""))
    if "dsr_registry" in s:
        lines.append(f"DSR (registry rule) {s['dsr_registry']:.3f}"
                     + (f" | PSR(excess vs SPY) {s['psr_excess']:.3f}" if "psr_excess" in s else ""))
    if "sharpe_excess" in s:
        lines.append(f"Excess-vs-SPY Sharpe {s['sharpe_excess']:.3f} → Harvey-Liu Bonferroni "
                     f"{s['sharpe_excess_hl_bonferroni']:.3f} / BHY {s['sharpe_excess_hl_bhy']:.3f}")
    for k in ("speed_limit", "speed_limit_excess"):
        if k in s:
            lines.append(str(s[k]))
    return "\n".join(lines)


# ===================================================================== backfill
def backfill_sharpe_excess(registry: Path | None = None, *, rf_for: Any = None, overwrite: bool = False
                           ) -> dict[str, int]:
    """Fill the registry's `sharpe_excess` (Sharpe in excess of T-bills) for rows that saved their
    daily returns (`returns_hash`). No new rows, no new trials: only that column's blank cells
    change, every other byte of the file stays the same (`research.set_column`).

    `rf_for(index) -> Series | None` gives the T-bill returns (default: longhist CASH from the
    local DTB3 cache, `riskfree.tbill_returns(download=True)`). Rows whose window reaches the
    holdout are skipped (none exist; registry rows are DEV / pre-DEV only)."""
    from alpha_bot.data import riskfree
    from alpha_bot.reports.metrics import sharpe_ratio

    path = Path(registry) if registry is not None else R.trials_path()
    R.migrate_columns(path, R.TRIAL_FIELDS)
    t = pd.read_csv(path, dtype=str, keep_default_na=False)
    rf_for = rf_for or (lambda idx: riskfree.tbill_returns(idx, download=True))
    stats = {"rows": len(t), "with_returns": 0, "filled": 0, "skipped_holdout": 0, "missing_file": 0,
             "no_rf": 0, "already": 0}
    values: dict[int, str] = {}
    for i, r in t.iterrows():
        h = r.get("returns_hash", "")
        if not h:
            continue
        stats["with_returns"] += 1
        if r.get("sharpe_excess", "") and not overwrite:
            stats["already"] += 1
            continue
        try:
            df = load_returns(h, path if registry is not None else None)
        except (FileNotFoundError, OSError):
            stats["missing_file"] += 1
            continue
        ret = df["ret"].dropna()
        if not len(ret) or ret.index.max() > R.DEV[1]:
            stats["skipped_holdout"] += 1
            continue
        rfs = rf_for(pd.DatetimeIndex(ret.index))
        if rfs is None:
            stats["no_rf"] += 1
            continue
        values[int(i)] = str(round(sharpe_ratio(ret, rfs), 4))
    stats["filled"] = R.set_column(path, "sharpe_excess", values)
    return stats


# ===================================================================== CLI
def _rows(strategy: str, kind: str, registry: Path | None) -> pd.DataFrame:
    t = R.load_trials(registry)
    return t[(t["strategy"] == strategy) & (t["kind"] == kind)]


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("spa")
    s.add_argument("--strategies", default="round1", help="family name or comma list ('all' = every row)")
    s.add_argument("--mode", default="excess", choices=["excess", "vol_matched_rf", "vol_matched"],
                   help="vol_matched_rf: leverage financed at T-bills (default vol matching); "
                        "vol_matched: rf 0 (legacy)")
    s.add_argument("--n-boot", type=int, default=2000)
    s.add_argument("--window", default=None,
                   help="only rows inside this window: DEV, PRE_DEV, INTL, DEEPHIST or YYYY-MM-DD:YYYY-MM-DD")
    s = sub.add_parser("pbo")
    s.add_argument("--family", default="round1")
    s.add_argument("--mode", default="raw", choices=["raw", "excess", "vol_matched_rf", "vol_matched"])
    s.add_argument("--blocks", type=int, default=16)
    for name in ("haircut", "speed-limit"):
        s = sub.add_parser(name)
        s.add_argument("--strategy", required=True)
        s.add_argument("--kind", default="dev")
        s.add_argument("--cost-bps", type=float, default=10.0)
    sub.add_parser("backfill-excess", help="fill sharpe_excess (vs T-bills) from saved returns; no new rows")
    a = p.parse_args(argv)

    if a.cmd == "spa":
        strats = None if a.strategies == "all" else (a.strategies if a.strategies in FAMILIES
                                                     else a.strategies.split(","))
        print(spa_registry(strats, mode=a.mode, n_boot=a.n_boot, window=a.window))
    elif a.cmd == "backfill-excess":
        print(backfill_sharpe_excess())
    elif a.cmd == "pbo":
        fam = a.family if a.family in FAMILIES else a.family.split(",")
        print(pbo_registry(fam, mode=a.mode, n_blocks=a.blocks))
    else:
        rows = _rows(a.strategy, a.kind, None)
        if rows.empty:
            raise SystemExit(f"no {a.kind} rows for {a.strategy}")
        row = rows.iloc[-1]
        series = registry_returns(None, [a.strategy], (a.kind, "rerun"))
        df = series.get(a.strategy)
        kw = {}
        if df is not None and "bench" in df.columns:
            kw = {"returns": df["ret"], "bench": df["bench"], "turnover": float(row["annual_turnover"])}
        print(format_summary(row, cost_bps=a.cost_bps, **kw))


if __name__ == "__main__":
    main()
