"""Research harness: development-period runs, walk-forward, sweeps, trial registry, deflated Sharpe.

Rules (CLAUDE.md §6):
- Everything here runs on the DEVELOPMENT period only, 2016-01-01 → 2022-12-31. Data is
  hard-clipped, with rows after DEV end physically removed, *before* the strategy sees it.
  Asking for an end date past DEV raises `HoldoutViolation`.
- The holdout (2023-01-01 → today) is evaluated only by `backtest/holdout.py`.
- Every run is appended to `research/trials.csv`: strategy, params, period, metrics,
  timestamp, git sha. Report the trial count alongside the best result. The deflated
  Sharpe ratio uses it.
- Slippage below 5 bps is refused.

CLI (dev run, logged, compared with SPY):
  python -m alpha_bot.backtest.research --strategy momentum_12_1 --params '{"top_n": 50}'
"""
from __future__ import annotations

import argparse
import csv
import itertools
import json
import math
import os
import re
import subprocess
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from statistics import NormalDist
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.backtest.vector import (
    Panels,
    VectorResult,
    backtest_panels,
    benchmark_equity,
    rebalance_dates,
    with_initial_decision,
)
from alpha_bot.reports.metrics import Metrics, compute_metrics, format_report, max_drawdown
from alpha_bot.strategies.signal import SignalStrategy, get_signal_strategy

DEV = (pd.Timestamp("2016-01-01"), pd.Timestamp("2022-12-31"))
HOLDOUT = (pd.Timestamp("2023-01-01"), pd.Timestamp.today().normalize())
MIN_SLIPPAGE_BPS = 5.0
DEFAULT_BAND = 0.002      # the harness's default rebalance band (fraction of equity)
BAND_WEIGHT_FRACTION = 0.25   # opt-in strategies: band ≤ this × the smallest held target weight
TRADING_DAYS = 252
EULER_GAMMA = 0.5772156649015329
_N = NormalDist()

REPO_ROOT = Path(__file__).resolve().parents[3]


def research_dir() -> Path:
    return Path(os.environ.get("ALPHA_BOT_RESEARCH_DIR", REPO_ROOT / "research"))


def trials_path() -> Path:
    return research_dir() / "trials.csv"


class HoldoutViolation(RuntimeError):
    """Raised when development code asks for data inside the locked holdout period."""


# ===================================================================== clipping
_AVAILABLE_COLS = ("accepted", "acceptance_datetime", "filed", "filing_date", "available_date")


def _available(col: pd.Series) -> pd.Series:
    """Availability timestamps as tz-naive New York wall time (NaT = unknown → never kept)."""
    ts = pd.to_datetime(col)
    if ts.dt.tz is not None:
        ts = ts.dt.tz_convert("America/New_York").dt.tz_localize(None)
    return ts


def _clip_obj(obj: Any, end: pd.Timestamp) -> Any:
    """Hard-clip a fundamentals-like object to rows dated ≤ end."""
    if obj is None:
        return None
    if isinstance(obj, dict):
        return {k: _clip_obj(v, end) for k, v in obj.items()}
    if isinstance(obj, list | tuple) and all(isinstance(x, int | str) for x in obj):
        return obj   # undated identifiers (e.g. a ticker → CIK chain map): nothing to clip
    if isinstance(obj, pd.DataFrame | pd.Series):
        if isinstance(obj.index, pd.DatetimeIndex):
            # boolean mask, not .loc[:end]: on an unsorted index that slices by position and can
            # keep holdout rows that sit before the `end` label
            keep = obj.index <= end
            if isinstance(obj, pd.DataFrame):
                # A frame indexed by fiscal period that also says when each row became public (a Q4-2022
                # 10-K filed in Feb 2023): the filing is holdout information, so it goes too (audit 2026-11).
                for col in _AVAILABLE_COLS:
                    if col in obj.columns:
                        keep &= (_available(obj[col]) < end + pd.Timedelta(days=1)).to_numpy()
            return obj[keep]
        if isinstance(obj, pd.DataFrame):
            for col in (*_AVAILABLE_COLS, "date"):
                if col in obj.columns:
                    return obj[_available(obj[col]) < end + pd.Timedelta(days=1)]   # anything during the end date
    raise TypeError("Can't hard-clip fundamentals of this type to DEV: pass a DatetimeIndex-ed frame, a dict of "
                    "them, or a long frame with a 'filed'/'accepted'/'available_date' column")


def clip_to_dev(panels: Panels, fundamentals: Any | None = None, end: pd.Timestamp | None = None):
    """Remove every row after the DEV end (or an earlier `end`). Returns (panels, fundamentals)."""
    end = DEV[1] if end is None else pd.Timestamp(end)
    if end > DEV[1]:
        raise HoldoutViolation(f"end {end.date()} is inside the holdout (DEV ends {DEV[1].date()}). "
                               "Use backtest/holdout.py for the final test.")
    cut = panels.clip(end=end)
    if len(cut.index) and cut.index.max() > DEV[1]:
        raise HoldoutViolation("clipping failed")  # defensive; should be impossible
    return cut, _clip_obj(fundamentals, end)


# ===================================================================== Sharpe statistics
def sharpe_per_period(returns: pd.Series) -> float:
    r = pd.Series(returns).dropna()
    sd = r.std()
    return float(r.mean() / sd) if sd > 0 else 0.0


def probabilistic_sharpe(sr: float, n_obs: int, skew: float = 0.0, kurt: float = 3.0, sr_benchmark: float = 0.0
                         ) -> float:
    """PSR (Bailey & López de Prado 2012): P(true Sharpe > sr_benchmark). `sr`, `sr_benchmark` are
    PER-PERIOD (not annualized) Sharpe ratios; `kurt` is raw kurtosis (normal = 3)."""
    if n_obs < 2:
        return float("nan")
    denom = 1 - skew * sr + (kurt - 1) / 4 * sr * sr
    if denom <= 0:
        return float("nan")
    return _N.cdf((sr - sr_benchmark) * math.sqrt(n_obs - 1) / math.sqrt(denom))


def expected_max_sharpe(n_trials: int, sr_variance: float) -> float:
    """E[max Sharpe] across `n_trials` independent unskilled trials whose Sharpe estimates have
    variance `sr_variance` (Bailey & López de Prado 2014, eq. for SR0). Same units as variance."""
    if n_trials <= 1 or sr_variance <= 0:
        return 0.0
    n = n_trials
    return math.sqrt(sr_variance) * ((1 - EULER_GAMMA) * _N.inv_cdf(1 - 1 / n)
                                     + EULER_GAMMA * _N.inv_cdf(1 - 1 / (n * math.e)))


def deflated_sharpe(sr: float, n_obs: int, n_trials: int, sr_variance: float, skew: float = 0.0,
                    kurt: float = 3.0) -> float:
    """DSR (Bailey & López de Prado 2014) = PSR against the expected max Sharpe of `n_trials`
    unskilled trials. All Sharpe inputs PER-PERIOD; `sr_variance` = variance of the per-period
    Sharpe estimates across the trials. With one trial DSR = PSR(0)."""
    return probabilistic_sharpe(sr, n_obs, skew, kurt, expected_max_sharpe(n_trials, sr_variance))


def return_moments(returns: pd.Series) -> tuple[float, float]:
    """(skewness, raw kurtosis) of a return series."""
    r = pd.Series(returns).dropna()
    if len(r) < 4:
        return 0.0, 3.0
    return float(r.skew()), float(r.kurt() + 3.0)


# ===================================================================== registry
TRIAL_FIELDS = [
    "timestamp", "git_sha", "strategy", "params", "kind", "period_start", "period_end", "n_obs",
    "sharpe", "cagr", "total_return", "volatility", "max_drawdown", "alpha", "beta",
    "bench_sharpe", "bench_cagr", "annual_turnover", "total_costs", "skew", "kurtosis",
    "slippage_bps", "universe", "notes", "returns_hash", "sharpe_excess",
]
# `sharpe_excess` (added 2026-11-01): annualized Sharpe of daily returns in excess of T-bills
# (longhist CASH / FRED DTB3). Blank when no T-bill series was available (e.g. offline tests).
# `sharpe` stays the rf = 0 figure. Older rows were backfilled from their saved returns
# (`backfill_sharpe_excess`).
# DSR trial-counting rule (ISSUES.md Decisions 2026-10-31, variance rule 2026-11-18): N = every row except
# walk-forward summaries, identical-spec re-runs and methodology rows (global, never per family); the Sharpe
# variance V uses only rows of the candidate's *variance class* (`sharpe_class`): daily-bar strategies
# ("daily", the default) or intraday / auction-fill strategies ("intraday"), each a daily-return series of a
# strategy kind in SR_VARIANCE_KINDS. Rationale: research/topics/validation-methods.md → DSR variance rule.
NOT_TRIALS = {"walk_forward", "rerun", "methodology"}
SR_VARIANCE_KINDS = {"dev", "exploration", "robustness_predev", "sweep", "wf_candidate"}
VARIANCE_CLASSES = ("daily", "intraday", "all")
# A row's `sharpe` is a daily-return Sharpe only if it has ≥ this many observations per calendar year of its
# window (daily ≈ 252; weekly 52, monthly 12, IC/event rows count months or events): the registry's √252
# per-period conversion is wrong for the others.
DAILY_MIN_OBS_PER_YEAR = 150
# Universe tags of the intraday / auction-fill harnesses (backtest/intraday.py, the LAB-TME script): a strategy
# with any such row is intraday-class on every row (its PRE_DEV proxies on daily bars included).
INTRADAY_UNIVERSE_TAGS = ("_1min", "_auction")
# Columns that identify one trial result. Rows equal on all of them are copies of one trial (counted once);
# timestamp, git sha, notes and the later-backfilled `sharpe_excess` / `returns_hash` don't make a new trial.
DUPLICATE_KEY = ["strategy", "params", "kind", "period_start", "period_end", "n_obs", "slippage_bps", "universe",
                 "sharpe", "cagr", "max_drawdown"]


def git_sha() -> str:
    try:
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT, capture_output=True,
                             text=True, timeout=10).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=REPO_ROOT,
                               capture_output=True, text=True, timeout=10).stdout.strip()
        return (sha or "unknown") + ("-dirty" if dirty else "")
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def _read_records(path: Path) -> list[list[str]]:
    with path.open(newline="") as f:
        return list(csv.reader(f))


def _write_records(path: Path, records: list[list[str]]) -> None:
    """Rewrite a CSV with the csv module's own dialect (QUOTE_MINIMAL, CRLF), the same one
    `append_row` uses, so untouched cells keep their exact bytes. Atomic replace."""
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", newline="") as f:
        csv.writer(f).writerows(records)
    tmp.replace(path)


def migrate_columns(path: Path, fields: list[str]) -> None:
    """Append the missing trailing columns of `fields` (blank) to an existing CSV whose header is a
    prefix of `fields`. Every existing cell keeps its bytes (no pandas round-trip, which would
    reformat numbers and change line endings)."""
    recs = _read_records(path)
    if not recs:
        return
    header = recs[0]
    if header == fields:
        return
    if fields[:len(header)] != header:
        raise ValueError(f"{path}: header is not a prefix of the new fields; refusing to migrate")
    extra = len(fields) - len(header)
    _write_records(path, [fields] + [r + [""] * extra for r in recs[1:]])


def set_column(path: Path, column: str, values: dict[int, str]) -> int:
    """Fill `column` for the data rows given by 0-based position → value. Only that column's cells
    change; returns how many cells changed."""
    recs = _read_records(path)
    j = recs[0].index(column)
    n = 0
    for i, v in values.items():
        row = recs[i + 1]
        if row[j] != v:
            row[j] = v
            n += 1
    if n:
        _write_records(path, recs)
    return n


def append_row(path: Path, fields: list[str], row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists() or path.stat().st_size == 0
    if not new:   # migrate an older header that is a prefix of `fields` (new columns appended)
        with path.open(newline="") as f:
            header = next(csv.reader(f), [])
        if header != fields and fields[:len(header)] == header:
            migrate_columns(path, fields)
    with path.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in fields})


# ===================================================================== pre-registration check
# Every row written to the canonical registry (`trials_path()`) must point at its committed pre-registration
# `research/prereg/<id>.md` (research/README.md → Rules; ISSUES.md Decisions 2026-11-18). The research runner
# tags its rows `[prereg:<id>@<sha12>]` after its own stricter checks; hand-run scripts name the prereg with
# `log_trial(..., prereg=<id>)` / `run_dev(..., prereg=<id>)`, once per process with `use_prereg(<id>)`, or with
# the environment variable ALPHA_BOT_PREREG=<id>. The only rows that need none: PREREG_EXEMPT_KINDS.
PREREG_EXEMPT_KINDS = {"rerun", "walk_forward", "stress", "methodology"}
PREREG_ENV = "ALPHA_BOT_PREREG"
RUNNER_TAG_RE = re.compile(r"\[prereg:[a-z0-9][a-z0-9_-]*@[0-9a-f]{12}\]")
_declared_prereg: str | None = None


class PreregMissing(RuntimeError):
    """A trial row for the canonical registry without a committed `research/prereg/<id>.md`."""


def prereg_path(ref: str | Path) -> Path:
    """The committed prereg file for `ref` ("<id>", "<id>.md" or a path). Looked up in research_dir()/prereg,
    then in the repository's research/prereg. Raises PreregMissing if it doesn't exist or, inside a git
    checkout, is untracked or has uncommitted edits (a prereg is committed before the first run)."""
    ref = str(ref)
    name = Path(ref).name if ref.endswith(".md") else f"{ref}.md"
    cands = [Path(ref)] if ref.endswith(".md") else []
    cands += [research_dir() / "prereg" / name, REPO_ROOT / "research" / "prereg" / name]
    p = next((c for c in cands if c.is_file()), None)
    if p is None or p.name == "TEMPLATE.md":
        raise PreregMissing(f"no pre-registration research/prereg/{name}: copy research/prereg/TEMPLATE.md, fill it "
                            "in and commit it before logging any trial (CLAUDE.md §6)")
    try:
        tracked = subprocess.run(["git", "ls-files", "--error-unmatch", p.name], cwd=p.parent,
                                 capture_output=True, text=True, timeout=10)
        if tracked.returncode == 1:
            raise PreregMissing(f"{p} is not committed: commit the prereg before logging any trial")
        if tracked.returncode == 0:
            dirty = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", p.name], cwd=p.parent,
                                   capture_output=True, timeout=10)
            if dirty.returncode == 1:
                raise PreregMissing(f"{p} has uncommitted edits: commit it (amendments: TEMPLATE rules) first")
    except (OSError, subprocess.SubprocessError):
        pass   # no git here (e.g. a copied research dir): existence is the check
    return p


def use_prereg(ref: str | None) -> str | None:
    """Declare the pre-registration every later trial row of this process belongs to (hand-run scripts:
    call once at the top of main()). Checked now; None clears it. Returns the prereg id."""
    global _declared_prereg
    _declared_prereg = None if ref is None else prereg_path(ref).stem
    return _declared_prereg


def _is_canonical(path: Path | None) -> bool:
    if path is None:
        return True
    try:
        return Path(path).resolve() == trials_path().resolve()
    except OSError:
        return False


def check_prereg(row: dict, path: Path | None = None, prereg: str | None = None) -> dict:
    """Enforce the prereg rule for one row about to be logged (see above). Returns the row, with
    ` [prereg-file:<id>]` appended to its notes when a hand-run prereg was named. Rows for other registries
    (tests, scratch) and PREREG_EXEMPT_KINDS rows pass unchanged."""
    if not _is_canonical(path) or str(row.get("kind", "")) in PREREG_EXEMPT_KINDS:
        return row
    notes = str(row.get("notes") or "")
    if RUNNER_TAG_RE.search(notes) and prereg is None:
        return row
    ref = prereg or _declared_prereg or os.environ.get(PREREG_ENV) or None
    if not ref:
        raise PreregMissing(
            f"refusing to log a kind={row.get('kind')!r} trial of {row.get('strategy')!r} to {trials_path()} without "
            "a pre-registration: pass prereg='<id>' (log_trial / run_dev), call research.use_prereg('<id>') at "
            f"the top of the script, or set {PREREG_ENV}=<id>; the file research/prereg/<id>.md must be committed. "
            f"Rows that need none: kind in {sorted(PREREG_EXEMPT_KINDS)} (research/README.md → Rules).")
    pid = prereg_path(ref).stem
    tag = f"[prereg-file:{pid}]"
    if tag not in notes:
        row = {**row, "notes": f"{notes} {tag}".strip()}
    return row


def log_trial(row: dict, path: Path | None = None, returns: pd.Series | pd.DataFrame | None = None, *,
              prereg: str | None = None) -> dict:
    """Append one trial to the registry (default `research/trials.csv`). Fills timestamp and git sha.
    `returns` (daily returns, or a frame with `ret` and `bench` columns) is saved by content hash via
    `validation.save_returns`; the hash goes in the row's `returns_hash` (used by SPA / PBO).
    Rows for the canonical registry need a committed prereg (`check_prereg`; raises PreregMissing)."""
    row = check_prereg(row, path, prereg)
    row = {"timestamp": datetime.now(UTC).isoformat(timespec="seconds"), "git_sha": git_sha(), **row}
    if isinstance(row.get("params"), dict):
        row["params"] = json.dumps(row["params"], sort_keys=True, default=str)
    if returns is not None:
        from alpha_bot.backtest.validation import save_returns
        row["returns_hash"] = save_returns(returns, row, registry=path)
    append_row(path or trials_path(), TRIAL_FIELDS, row)
    return row


def load_trials(path: Path | None = None) -> pd.DataFrame:
    p = path or trials_path()
    if not p.exists():
        return pd.DataFrame(columns=TRIAL_FIELDS)
    return pd.read_csv(p)


def sharpe_class(t: pd.DataFrame) -> pd.Series:
    """Per registry row: "daily" / "intraday" (rows that may enter the DSR Sharpe variance, by class) or
    "other" (not a strategy kind in SR_VARIANCE_KINDS, no finite Sharpe, or not a daily-return series:
    fewer than DAILY_MIN_OBS_PER_YEAR observations per year of its window). Rows without a window or n_obs
    (hand-made test rows) are taken as daily series."""
    out = pd.Series("other", index=t.index, dtype=object)
    if t.empty:
        return out
    sharpe = pd.to_numeric(t.get("sharpe"), errors="coerce")
    ok = t["kind"].isin(SR_VARIANCE_KINDS) & np.isfinite(sharpe)
    if {"period_start", "period_end", "n_obs"} <= set(t.columns):
        years = (pd.to_datetime(t["period_end"], errors="coerce")
                 - pd.to_datetime(t["period_start"], errors="coerce")).dt.days / 365.25
        density = pd.to_numeric(t["n_obs"], errors="coerce") / years.where(years > 0)
        ok &= ~(density < DAILY_MIN_OBS_PER_YEAR)          # NaN density (no window / n_obs) stays in
    uni = t["universe"].astype(str) if "universe" in t.columns else pd.Series("", index=t.index)
    tagged = uni.str.contains("|".join(INTRADAY_UNIVERSE_TAGS), regex=True)
    intraday = t["strategy"].isin(set(t.loc[tagged, "strategy"]))
    out[ok & ~intraday] = "daily"
    out[ok & intraday] = "intraday"
    return out


def trial_stats(path: Path | None = None, strategy: str | Iterable[str] | None = None,
                variance_class: str = "daily") -> tuple[int, float]:
    """(number of trials N, variance V of their PER-PERIOD Sharpe) in the registry, optionally for one
    strategy (or a list of strategies: a family's own N and V, context only).

    Rule (ISSUES.md Decisions): N counts every row (stress, robustness_*, exploration* included) except
    `walk_forward` summaries (they reuse candidate runs), `rerun` rows (identical-spec re-runs) and
    `methodology` rows; a row logged twice (`DUPLICATE_KEY`) counts once. N is the whole registry, whatever
    the candidate. V (2026-11-18) uses only rows of the candidate's `variance_class` (`sharpe_class`):
    "daily" (default: every daily-bar strategy) or "intraday" (1-minute / auction-fill strategies); "all" is
    the pre-2026-11-18 rule (every SR_VARIANCE_KINDS row, any frequency), kept for comparisons only.
    `robustness_osap`, `*_informal`, `stress`, monthly / IC / event rows never enter V."""
    if variance_class not in VARIANCE_CLASSES:
        raise ValueError(f"variance_class must be one of {VARIANCE_CLASSES}, not {variance_class!r}")
    t = load_trials(path)
    if t.empty:
        return 0, 0.0
    t = t[~t["kind"].isin(NOT_TRIALS)]
    # A row logged twice (same spec, window, costs and metrics) is one trial (audit 2026-11: 49 such copies).
    t = t.drop_duplicates([c for c in DUPLICATE_KEY if c in t.columns])
    cls = sharpe_class(t)          # classified on the whole registry (a strategy's intraday tag is global)
    if strategy is not None:
        keep = t["strategy"].isin([strategy] if isinstance(strategy, str) else list(strategy))
        t, cls = t[keep], cls[keep]
    if variance_class == "all":
        v = t[t["kind"].isin(SR_VARIANCE_KINDS)]
    else:
        v = t[cls == variance_class]
    sr = pd.to_numeric(v["sharpe"], errors="coerce").dropna() / math.sqrt(TRADING_DAYS)
    return len(t), float(sr.var()) if len(sr) > 1 else 0.0


# ===================================================================== runs
@dataclass
class DevRun:
    strategy: str
    params: dict
    result: VectorResult
    equity: pd.Series
    bench_equity: pd.Series
    metrics: Metrics
    bench_metrics: Metrics
    psr: float
    trial: dict | None

    @property
    def returns(self) -> pd.Series:
        return self.equity.pct_change().dropna()


def _metrics_row(name: str, params: dict, kind: str, eq: pd.Series, beq: pd.Series, m: Metrics, bm: Metrics,
                 res: VectorResult | None, slippage_bps: float, universe: str, notes: str) -> dict:
    sk, ku = return_moments(eq.pct_change())
    return {
        "strategy": name, "params": params, "kind": kind,
        "period_start": str(eq.index[0].date()), "period_end": str(eq.index[-1].date()),
        "n_obs": len(eq) - 1, "sharpe": round(m.sharpe, 4), "cagr": round(m.cagr, 5),
        "sharpe_excess": None if m.sharpe_excess is None else round(m.sharpe_excess, 4),
        "total_return": round(m.total_return, 5), "volatility": round(m.volatility, 5),
        "max_drawdown": round(m.max_drawdown, 5),
        "alpha": None if m.alpha is None else round(m.alpha, 5),
        "beta": None if m.beta is None else round(m.beta, 4),
        "bench_sharpe": round(bm.sharpe, 4), "bench_cagr": round(bm.cagr, 5),
        "annual_turnover": None if res is None else round(res.annual_turnover, 3),
        "total_costs": None if res is None else round(res.total_costs, 2),
        "skew": round(sk, 4), "kurtosis": round(ku, 4), "slippage_bps": slippage_bps,
        "universe": universe, "notes": notes,
    }


def _total_return_benchmark(data: Panels, notes: str) -> tuple[Panels, str]:
    """Patch Alpaca's missed SPY distributions into `data.benchmark` (no-op for non-Alpaca panels)."""
    from alpha_bot.data.benchmark import TR_PATCHED, with_total_return_benchmark  # lazy: avoids an import cycle

    out = with_total_return_benchmark(data, log=None)
    if out.meta.get("benchmark_adjustment") == TR_PATCHED and "[bench:spy_tr_patched]" not in notes:
        notes = f"{notes} [bench:spy_tr_patched]".strip()
    return out, notes


def _is_tbill_index(data: Panels, symbol: str) -> bool:
    """True if `symbol` looks like longhist's synthetic T-bill index (`longhist.cash_index`: volume 0 and
    open = close on every bar), not a traded security that happens to use the ticker (the stock CASH,
    Pathward, is in the top-2000 universe; audit 2026-11)."""
    c, o = data.close[symbol], data.open[symbol]
    v = data.volume[symbol] if symbol in data.volume.columns else pd.Series(0.0, index=c.index)
    ok = c.notna()
    if not ok.any():
        return False
    return bool((v[ok].fillna(0.0) == 0).all() and np.allclose(o[ok].to_numpy(dtype=float),
                                                                c[ok].to_numpy(dtype=float), equal_nan=True))


def resolve_rf(rf: Any, data: Panels | None, index: pd.DatetimeIndex) -> pd.Series | None:
    """Daily T-bill returns on `index` for excess-of-T-bill Sharpe.

    rf="auto": the panel's own `CASH` column if it is the longhist T-bill index (`_is_tbill_index`; a stock
    with the ticker CASH is ignored) and covers the window, else
    longhist's cached FRED DTB3 for windows ending ≤ 2022 (cache only, no download; None if the
    cache is missing, e.g. in CI), else for later windows the recent-rates path
    (`riskfree.recent_tbill_returns`, with the panel's `BIL` closes as the fallback).
    rf=None: no excess Sharpe. A Series or float is used as given."""
    if rf is None or not isinstance(rf, str):
        return rf
    if rf != "auto":
        raise ValueError(f"rf must be 'auto', None, a float or a Series, not {rf!r}")
    from alpha_bot.data import riskfree  # lazy: riskfree → longhist → research
    idx = pd.DatetimeIndex(index)
    if not len(idx):
        return None
    if data is not None and "CASH" in data.symbols and _is_tbill_index(data, "CASH"):
        cash = data.close["CASH"].dropna()
        if len(cash) and cash.index.min() < idx[0] and cash.index.max() >= idx.max():
            return riskfree.rf_from_levels(cash, idx)
    if idx.max() <= DEV[1]:
        try:
            return riskfree.tbill_returns(idx, download=False)
        except Exception:  # noqa: BLE001 - the metric is optional; never fail a run over it
            return None
    bil = data.close["BIL"] if data is not None and "BIL" in data.symbols else None
    return riskfree.recent_tbill_returns(idx, bil_close=bil)[0]


def resolve_band(strategy: Any, weights: pd.DataFrame, band: float | None = None) -> float:
    """The rebalance band for a harness run. An explicit `band` is used as given. Otherwise `DEFAULT_BAND`,
    except for strategies with `band_scales_with_weight` (whole-universe ~1/N portfolios such as the EW-universe
    comparator): there it is capped at `BAND_WEIGHT_FRACTION` × the smallest positive target weight on any row, so
    the band stays small relative to 1/N (top 500: 0.25/500 = 0.0005). With the old fixed 0.002 band, 1/500 entries
    and re-balances sitting just under the band were skipped (ISSUES 2026-11-02, ni-quarterly: EW CAGR 8.3% vs
    ~10.4%). Other strategies are unchanged."""
    if band is not None:
        return float(band)
    if not getattr(strategy, "band_scales_with_weight", False):
        return DEFAULT_BAND
    v = weights.to_numpy(dtype=float)
    pos = v[np.isfinite(v) & (v > 0)]
    return min(DEFAULT_BAND, BAND_WEIGHT_FRACTION * float(pos.min())) if pos.size else DEFAULT_BAND


def run_dev(strategy: SignalStrategy, panels: Panels, *, fundamentals: Any | None = None,
            start: str | pd.Timestamp | None = "auto", end: str | pd.Timestamp | None = None,
            slippage_bps: float = 5.0, band: float | None = None, initial_cash: float = 100_000.0,
            max_weight: float | None = None, log: bool = True, registry: Path | None = None,
            kind: str = "dev", notes: str = "", universe: str = "", save_returns: bool = True,
            benchmark_total_return: bool = True, rf: Any = "auto",
            slippage_panel: pd.DataFrame | None = None, prereg: str | None = None) -> DevRun:
    """Backtest `strategy` on the DEV period (hard-clipped) and log the trial.

    band: rebalance band; None (default) = `resolve_band` (0.002, or scaled to 1/N for whole-universe EW).

    rf: T-bill returns for `Metrics.sharpe_excess` and the registry's `sharpe_excess` column
    (`resolve_rf`; "auto" by default, None to skip). It doesn't change any other number.

    start="auto" starts the evaluation at the first rebalance decision (close) with non-zero
    target weights, so signal warm-up isn't scored as cash. It never starts before DEV start.
    SPY buy-and-hold is evaluated over exactly the same window.

    benchmark_total_return (default True since 2026-10-31): patch the two SPY dividends that
    Alpaca's adjusted bars miss (`data.benchmark.with_total_return_benchmark`). It only acts on
    benchmarks tagged as Alpaca data (`meta["benchmark_source"]`); registry rows from patched
    runs get "[bench:spy_tr_patched]" in `notes`. Rows logged before this flag existed used the
    unpatched benchmark (~15 bp/yr low over DEV).

    slippage_panel (optional, dates × symbols, bps per side on the fill row; `backtest/costs.py`)
    charges the strategy per-name costs instead of the flat `slippage_bps`, which then applies only
    to the SPY benchmark (and to cells the panel lacks). Every cell must be ≥ 5 bps. The registry
    row's `slippage_bps` is then the realized average cost per unit traded.

    prereg: the committed `research/prereg/<id>.md` this run belongs to (`check_prereg`); needed to log to the
    canonical registry unless `use_prereg` / ALPHA_BOT_PREREG names one or `kind` is exempt.
    """
    if slippage_bps < MIN_SLIPPAGE_BPS:
        raise ValueError(f"slippage_bps must be ≥ {MIN_SLIPPAGE_BPS} (CLAUDE.md §6)")
    if slippage_panel is not None and float(np.nanmin(slippage_panel.to_numpy(dtype=float))) < MIN_SLIPPAGE_BPS:
        raise ValueError(f"every slippage_panel cell must be ≥ {MIN_SLIPPAGE_BPS} bps (CLAUDE.md §6)")
    data, fund = clip_to_dev(panels, fundamentals, end)
    if benchmark_total_return:
        data, notes = _total_return_benchmark(data, notes)
    w = strategy.weights(data, fund)
    if w.index.max() > DEV[1]:
        raise HoldoutViolation("strategy produced rows past DEV end")
    if start == "auto":   # first rebalance decision that holds anything (skip warm-up)
        decisions = rebalance_dates(w.index, strategy.rebalance)
        held = w.loc[decisions].fillna(0).abs().sum(axis=1) > 0
        active = decisions[held.to_numpy()]
        start = max(DEV[0], active[0]) if len(active) else DEV[0]
    start = max(DEV[0], pd.Timestamp(start)) if start is not None else DEV[0]
    band = resolve_band(strategy, w, band)
    res = backtest_panels(w, data, start=start, slippage_bps=slippage_bps, band=band, initial_cash=initial_cash,
                          rebalance=with_initial_decision(data.index, strategy.rebalance, start),
                          max_weight=max_weight, slippage_panel=slippage_panel)
    beq = benchmark_equity(data, start=start, initial_cash=initial_cash, slippage_bps=slippage_bps)
    logged_bps = slippage_bps if slippage_panel is None else round(average_cost_bps(res), 3)
    rfs = resolve_rf(rf, data, res.equity.index)
    m = compute_metrics(res.equity, beq, rf=rfs)
    bm = compute_metrics(beq, rf=rfs)
    sk, ku = return_moments(res.returns)
    psr = probabilistic_sharpe(sharpe_per_period(res.returns), len(res.returns), sk, ku)
    row = None
    if log:
        rets = pd.DataFrame({"ret": res.returns, "bench": beq.pct_change()}).dropna() if save_returns else None
        row = log_trial(_metrics_row(strategy.name, strategy.params, kind, res.equity, beq, m, bm, res,
                                     logged_bps, universe, notes), registry, returns=rets, prereg=prereg)
    return DevRun(strategy.name, dict(strategy.params), res, res.equity, beq, m, bm, psr, row)


def average_cost_bps(res: VectorResult) -> float:
    """Realized cost per unit traded (bps): total costs / total traded notional (commissions included)."""
    if res.traded is not None:
        traded = float(res.traded.sum())
    else:   # results built without the notional: turnover × the previous close's equity
        traded = float((res.turnover * res.equity.shift(1).fillna(res.equity.iloc[0])).sum())
    return float(res.costs.sum() / traded * 1e4) if traded > 0 else float("nan")


def per_year_metrics(equity: pd.Series, bench_equity: pd.Series | None = None) -> pd.DataFrame:
    """Calendar-year return, Sharpe and max drawdown, plus the benchmark's return and the excess."""
    rets = equity.pct_change().dropna()
    rows = []
    for y, r in rets.groupby(rets.index.year):
        eq = (1 + r).cumprod()
        row = {"year": int(y), "return": float(eq.iloc[-1] - 1),
               "sharpe": float(r.mean() / r.std() * math.sqrt(TRADING_DAYS)) if r.std() > 0 else 0.0,
               "max_drawdown": max_drawdown(pd.concat([pd.Series([1.0]), eq]))}
        if bench_equity is not None:
            b = bench_equity.pct_change().dropna()
            b = b[b.index.year == y]
            row["bench_return"] = float((1 + b).prod() - 1)
            row["excess"] = row["return"] - row["bench_return"]
        rows.append(row)
    return pd.DataFrame(rows).set_index("year")


def expand_grid(grid: dict[str, Iterable] | list[dict]) -> list[dict]:
    if isinstance(grid, list):
        return grid
    keys = list(grid)
    return [dict(zip(keys, vals, strict=True)) for vals in itertools.product(*(grid[k] for k in keys))]


def sweep(strategy_cls: type[SignalStrategy], grid: dict[str, Iterable] | list[dict], panels: Panels, *,
          registry: Path | None = None, **run_kw) -> pd.DataFrame:
    """Run every parameter set on DEV, logging each as a trial. Returns one row per set with metrics,
    PSR, and DSR deflated by (a) this sweep's size and (b) all trials in the registry."""
    rows, runs = [], []
    for params in expand_grid(grid):
        run = run_dev(strategy_cls(**params), panels, registry=registry, kind="sweep", **run_kw)
        runs.append(run)
        rows.append({**params, "sharpe": run.metrics.sharpe, "cagr": run.metrics.cagr,
                     "max_drawdown": run.metrics.max_drawdown, "alpha": run.metrics.alpha,
                     "bench_sharpe": run.bench_metrics.sharpe, "turnover": run.result.annual_turnover,
                     "psr": run.psr})
    df = pd.DataFrame(rows)
    srs = [sharpe_per_period(r.returns) for r in runs]
    var_local = float(np.var(srs, ddof=1)) if len(srs) > 1 else 0.0
    n_all, var_all = trial_stats(registry)
    dsr_local, dsr_all = [], []
    for r, sr in zip(runs, srs, strict=True):
        sk, ku = return_moments(r.returns)
        dsr_local.append(deflated_sharpe(sr, len(r.returns), len(runs), var_local, sk, ku))
        dsr_all.append(deflated_sharpe(sr, len(r.returns), n_all, var_all, sk, ku))
    df["dsr_sweep"] = dsr_local
    df["dsr_registry"] = dsr_all
    df.attrs["n_trials_registry"] = n_all
    return df.sort_values("sharpe", ascending=False).reset_index(drop=True)


@dataclass
class WalkForwardResult:
    oos_equity: pd.Series
    bench_equity: pd.Series
    chosen: pd.DataFrame          # per test year: chosen params and their in-sample score
    metrics: Metrics
    bench_metrics: Metrics
    per_year: pd.DataFrame


def walk_forward(strategy_cls: type[SignalStrategy], grid: dict[str, Iterable] | list[dict], panels: Panels, *,
                 first_test_year: int = 2018, last_test_year: int = 2022, select_metric: str = "sharpe",
                 registry: Path | None = None, **run_kw) -> WalkForwardResult:
    """Expanding-window walk-forward inside DEV with yearly steps.

    Each parameter set is backtested once over DEV and logged as a trial. Signals are
    point-in-time, so the run's equity on [start, Y-1] is what you'd have seen at the start of
    year Y. For each test year Y, pick the set with the best in-sample `select_metric`
    ("sharpe" or "cagr") on [start, Y-1], then take *that* set's returns in Y. The stitched
    out-of-sample curve is logged as a `walk_forward` trial.
    """
    if last_test_year > DEV[1].year:
        raise HoldoutViolation("walk-forward test years must lie inside DEV")
    params_list = expand_grid(grid)
    runs = [run_dev(strategy_cls(**p), panels, registry=registry, kind="wf_candidate", **run_kw)
            for p in params_list]
    rets = [r.returns for r in runs]
    oos, chosen = [], []
    for y in range(first_test_year, last_test_year + 1):
        scores = []
        for r in rets:
            ins = r[r.index.year < y]
            if len(ins) < 60:
                scores.append(-np.inf)
                continue
            if select_metric == "sharpe":
                scores.append(sharpe_per_period(ins))
            elif select_metric == "cagr":
                scores.append(float((1 + ins).prod() ** (TRADING_DAYS / len(ins)) - 1))
            else:
                raise ValueError(select_metric)
        best = int(np.argmax(scores))
        chosen.append({"test_year": y, "params": json.dumps(params_list[best], sort_keys=True),
                       "in_sample_score": scores[best]})
        oos.append(rets[best][rets[best].index.year == y])
    oos_r = pd.concat(oos)
    oos_eq = (1 + oos_r).cumprod() * 100_000.0
    first = oos_r.index[0]
    bench = runs[0].bench_equity
    bench = bench[bench.index >= bench.index[bench.index.get_indexer([first])[0] - 1]]
    oos_eq = pd.concat([pd.Series([100_000.0], index=[bench.index[0]]), oos_eq])
    rfs = resolve_rf("auto", None, oos_eq.index)
    m, bm = compute_metrics(oos_eq, bench, rf=rfs), compute_metrics(bench, rf=rfs)
    log_trial(_metrics_row(strategy_cls.name, {"grid": params_list, "select": select_metric}, "walk_forward",
                           oos_eq, bench, m, bm, None, run_kw.get("slippage_bps", 5.0),
                           run_kw.get("universe", ""), f"{len(params_list)} candidates"), registry)
    return WalkForwardResult(oos_eq, bench, pd.DataFrame(chosen).set_index("test_year"), m, bm,
                             per_year_metrics(oos_eq, bench))


# ===================================================================== CLI
def load_strategy_modules() -> None:
    """Import every module that registers signal strategies."""
    import importlib
    import pkgutil

    import alpha_bot.strategies as pkg
    for mod in pkgutil.iter_modules(pkg.__path__):
        if mod.name not in {"base", "builtin", "signal"}:
            importlib.import_module(f"alpha_bot.strategies.{mod.name}")


def load_research_panels(universe_size: int = 500, loader: Callable | None = None, *, tag: str = "",
                         delisting: str | None = None) -> tuple[Panels, str]:
    """Alpaca universe panels for research. Defaults reproduce every logged row (v1 build, no haircut).
    `tag="v2"` (or "v2_2000" for the top 2000) loads the EDGAR-augmented survivorship build; `delisting="edgar"`
    clips to DEV and applies the delisting haircut with EDGAR end reasons and `EDGAR_HAIRCUTS`. New
    pre-registrations use both (research/topics/survivorship-universe.md → Research defaults, 2026-11-18)."""
    if loader is not None:
        return loader(), "custom"
    if delisting not in (None, "edgar"):
        raise ValueError(f"delisting must be None or 'edgar', got {delisting!r}")
    import dotenv
    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    from alpha_bot.data.universe import load_universe
    ud = load_universe(universe_size, tag=tag)
    uni = f"alpaca_top{universe_size}{tag}_mdv60_px5_{ud.info.get('end', '')}"
    panels = ud.panels
    if delisting == "edgar":
        from alpha_bot.backtest.delisting import EDGAR_HAIRCUTS, apply_delisting_haircut, edgar_end_reason
        panels, _ = clip_to_dev(panels)
        panels, _ = apply_delisting_haircut(panels, ud.raw_close.loc[: panels.index[-1]],
                                            end_reason=edgar_end_reason, haircut_by_reason=EDGAR_HAIRCUTS)
        uni += "+haircut30/55edgar"
    return panels, uni


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--strategy", required=True)
    p.add_argument("--params", default="{}", help="JSON dict of strategy params")
    p.add_argument("--universe-size", type=int, default=500)
    p.add_argument("--slippage-bps", type=float, default=5.0)
    p.add_argument("--band", type=float, default=None, help="rebalance band (default: resolve_band)")
    p.add_argument("--start", default="auto", help="'auto' (after warm-up) or YYYY-MM-DD, within DEV")
    p.add_argument("--walk-forward-grid", default=None,
                   help="JSON dict of param lists; runs an expanding yearly walk-forward instead")
    p.add_argument("--notes", default="")
    p.add_argument("--prereg", default=None, help="id of the committed research/prereg/<id>.md (needed to log)")
    a = p.parse_args(argv)
    if a.prereg:
        use_prereg(a.prereg)

    load_strategy_modules()
    cls = get_signal_strategy(a.strategy)
    panels, uni = load_research_panels(a.universe_size)
    panels, _ = clip_to_dev(panels)
    kw = dict(slippage_bps=a.slippage_bps, universe=uni, notes=a.notes, **({} if a.band is None else {"band": a.band}))

    if a.walk_forward_grid:
        grid = {**{k: [v] for k, v in json.loads(a.params).items()}, **json.loads(a.walk_forward_grid)}
        wf = walk_forward(cls, grid, panels, start=a.start, **kw)
        print(wf.chosen.to_string())
        print(format_report(f"{a.strategy}[wf]", wf.metrics, "SPY B&H", wf.bench_metrics))
        print(wf.per_year.to_string(float_format=lambda x: f"{x:+.3f}"))
        return

    run = run_dev(cls(**json.loads(a.params)), panels, start=a.start, **kw)
    first, last = run.equity.index[0].date(), run.equity.index[-1].date()
    n_all, var_all = trial_stats()
    n_strat, var_strat = trial_stats(strategy=a.strategy)
    sr = sharpe_per_period(run.returns)
    sk, ku = return_moments(run.returns)
    print(f"\n{run.strategy} {run.params}\nDEV window {first} → {last} | universe {uni} | "
          f"turnover {run.result.annual_turnover:.1f}x/yr | costs ${run.result.total_costs:,.0f}\n")
    print(format_report(run.strategy, run.metrics, "SPY B&H", run.bench_metrics))
    print("\nPer year:\n" + per_year_metrics(run.equity, run.bench_equity).to_string(
        float_format=lambda x: f"{x:+.3f}"))
    print(f"\nPSR(SR>0) = {run.psr:.3f}")
    print(f"DSR vs {n_strat} trials of {a.strategy}: "
          f"{deflated_sharpe(sr, len(run.returns), n_strat, var_strat, sk, ku):.3f}")
    print(f"DSR vs all {n_all} trials in the registry: "
          f"{deflated_sharpe(sr, len(run.returns), n_all, var_all, sk, ku):.3f}")
    from alpha_bot.backtest.validation import format_summary
    print(format_summary(run.trial or {}, returns=run.returns, bench=run.bench_equity.pct_change(),
                         turnover=run.result.annual_turnover))
    print(f"Logged to {trials_path()}")


if __name__ == "__main__":
    main()
