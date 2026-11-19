"""Crash rehearsals for a `SignalStrategy` or a combined portfolio (`portfolio.allocator.PortfolioStrategy`).

Three views, all on long history (`data/longhist.long_panels(..., extend=True)`: SPY back to 1980
through VFINX, cash = `CASH` T-bills), each reported next to SPY buy-and-hold:

1. **Historical episodes** (`EPISODES`: 1987-10 through 2022): per-episode return, max drawdown
   inside the window, and sessions from the trough until the pre-episode high is regained.
2. **Synthetic shocks** applied to a base path (`apply_shock`): −10% / −20% one-day gap at the
   open, a week of −3% days, a vol spike with no price trend, a flash crash at the open that
   recovers by the close, and an intraday-only flash crash. The strategy is re-run on the
   shocked prices, so it reacts with its own logic; the impact is measured against the
   unshocked run. `shock_symbols` picks the shocked symbols; as a dict symbol → size it gives
   each its own size, for correlated multi-asset shocks (`CORRELATION_ONE_DAY`: stocks, bonds,
   gold and commodities falling the same day; `per_day_sizes` spreads a month's joint decline
   over a `selloff`).
3. **Monte Carlo** circular block bootstrap (63-session blocks by default) of daily returns (`bootstrap_table`):
   percentile tables of max drawdown and longest time underwater per horizon. These are the
   reference distributions for kill/demotion rules (research/topics/practitioner-lessons.md → professional quant funds:
   demote only on 99th-percentile drawdown or time-underwater breaches at a quarterly review).

Not trials: rehearsals select nothing and tune nothing, so nothing here writes to the trial
registry. If a rehearsal is ever logged through the research helpers, use `kind=STRESS_KIND`.

Holdout: every entry point refuses data on or after 2023-01-01 (`HoldoutViolation`).

**Limitation (1980–1993 rows):** before SPY's first bar (1993-01-29) prices are VFINX daily
NAVs with open = close. The engine decides at close t and fills at the open of t+1, which for
those rows is the NAV at close t+1: a one-day delay. In 1987 a strategy can't trade until the
close after its signal, and an open gap is indistinguishable from a close-to-close move.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, ClassVar

import numpy as np
import pandas as pd

from alpha_bot.backtest.research import HoldoutViolation
from alpha_bot.backtest.vector import Panels, VectorResult, backtest_panels, benchmark_equity, rebalance_dates
from alpha_bot.reports.metrics import compute_metrics
from alpha_bot.strategies.signal import SignalStrategy

STRESS_KIND = "stress_rehearsal"
HOLDOUT_START = pd.Timestamp("2023-01-01")
LONG_START = pd.Timestamp("1980-01-01")
CASH_LIKE = frozenset({"CASH", "BIL", "SHY", "SGOV"})
TRADING_DAYS = 252
REPO_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Episode:
    name: str
    start: pd.Timestamp
    end: pd.Timestamp
    note: str = ""


def _ep(name: str, start: str, end: str, note: str = "") -> Episode:
    return Episode(name, pd.Timestamp(start), pd.Timestamp(end), note)


# Windows are fixed from the well-known SPY peak/trough dates (approximate, set before any run).
EPISODES: tuple[Episode, ...] = (
    _ep("1987-10 crash", "1987-08-25", "1987-12-04", "Black Monday 1987-10-19 (−20.5% in a day). VFINX proxy NAVs"),
    _ep("2000–02 dot-com", "2000-03-24", "2002-10-09", "slow 31-month bear market"),
    _ep("2008 GFC", "2007-10-09", "2009-03-09", "includes the Sep–Nov 2008 vol spike"),
    _ep("2011-08 debt ceiling", "2011-07-07", "2011-10-03", "US downgrade, 2011-08-08 −6.5%"),
    _ep("2015-08 China deval", "2015-08-10", "2015-09-29", "2015-08-24 open: SPY −5%, many ETFs far lower"),
    _ep("2018-Q4", "2018-09-20", "2018-12-24", "Fed tightening sell-off"),
    _ep("2020-02/03 COVID", "2020-02-19", "2020-03-23", "fastest −34% on record"),
    _ep("2022 bear", "2022-01-03", "2022-10-12", "rates bear market, stocks and bonds down together"),
)


# ===================================================================== running
class HoldSymbol(SignalStrategy):
    """Buy-and-hold of one symbol (the SPY benchmark as a strategy object). Not registered."""
    name: ClassVar[str] = "spy_buy_hold"
    rebalance: ClassVar[str] = "daily"
    default_params = {"symbol": "SPY"}

    def weights(self, data: Panels, fundamentals: Any | None = None) -> pd.DataFrame:
        w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        w[self.params["symbol"]] = 1.0
        return w


def _check_no_holdout(panels: Panels) -> None:
    if len(panels.index) and panels.index.max() >= HOLDOUT_START:
        raise HoldoutViolation(f"stress rehearsals stop at 2022-12-31; panels end {panels.index.max().date()}")


def first_active(strategy: SignalStrategy, w: pd.DataFrame) -> pd.Timestamp:
    """First rebalance decision with non-zero weights (skips signal warm-up)."""
    decisions = rebalance_dates(w.index, strategy.rebalance)
    held = w.loc[decisions].fillna(0).abs().sum(axis=1) > 0
    active = decisions[held.to_numpy()]
    return active[0] if len(active) else w.index[0]


def run_strategy(strategy: SignalStrategy, panels: Panels, *, start: Any = "auto", slippage_bps: float = 5.0,
                 band: float = 0.002, initial_cash: float = 100_000.0) -> VectorResult:
    """Backtest a strategy on `panels` with the vector engine. Nothing is logged."""
    _check_no_holdout(panels)
    if slippage_bps < 5.0:
        raise ValueError("slippage_bps must be ≥ 5 (CLAUDE.md §6)")
    w = strategy.weights(panels, None)
    st = first_active(strategy, w) if start == "auto" else pd.Timestamp(start)
    return backtest_panels(w, panels, start=st, slippage_bps=slippage_bps, band=band, initial_cash=initial_cash,
                           rebalance=strategy.rebalance)


# ===================================================================== drawdown helpers
def drawdown_series(equity: pd.Series) -> pd.Series:
    return equity / equity.cummax() - 1.0


def window_stats(equity: pd.Series, start: Any, end: Any) -> dict[str, Any]:
    """Return and max drawdown over [start, end], measured from the close before `start` (or the
    first close in the window), plus recovery, searched to the end of `equity`:
    `sessions_to_recover` = trough → first close at or above the window's prior peak;
    `sessions_to_regain_start` = base close → first later close at or above the base level."""
    eq = equity.dropna()
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    before = eq.loc[:start - pd.Timedelta(days=1)]
    win = eq.loc[start:end]
    if win.empty:
        return {"return": np.nan, "max_dd": np.nan, "trough": None, "recovered": None,
                "sessions_to_recover": np.nan, "sessions_to_regain_start": np.nan}
    path = pd.concat([before.iloc[-1:], win]) if len(before) else win
    dd = drawdown_series(path)
    mdd = float(dd.min())
    pos = {d: i for i, d in enumerate(eq.index)}
    if mdd >= 0:
        trough, rec = path.index[0], path.index[0]
    else:
        trough = dd.idxmin()
        peak_level = float(path.loc[:trough].max())
        hits = eq.loc[trough:]
        hits = hits[hits >= peak_level * (1 - 1e-12)]
        rec = hits.index[0] if len(hits) else None
    base_d, base_level = path.index[0], float(path.iloc[0])
    later = eq.loc[base_d:].iloc[1:]
    later = later[later >= base_level * (1 - 1e-12)]
    return {"return": float(path.iloc[-1] / path.iloc[0] - 1), "max_dd": mdd, "trough": trough, "recovered": rec,
            "sessions_to_recover": float(pos[rec] - pos[trough]) if rec is not None else np.nan,
            "sessions_to_regain_start": float(pos[later.index[0]] - pos[base_d]) if len(later) else np.nan}


def longest_underwater(equity: pd.Series) -> int:
    """Longest run of consecutive closes below the running high, in sessions."""
    under = (drawdown_series(equity.dropna()) < -1e-12).to_numpy()
    best = run = 0
    for u in under:
        run = run + 1 if u else 0
        best = max(best, run)
    return best


def episode_table(curves: dict[str, pd.Series], episodes: tuple[Episode, ...] = EPISODES) -> pd.DataFrame:
    """One row per (episode, curve) with `window_stats`. Episodes outside a curve's range are skipped."""
    rows = []
    for ep in episodes:
        for label, eq in curves.items():
            eq = eq.dropna()
            if eq.empty or ep.start < eq.index[0] or ep.start > eq.index[-1]:
                continue
            rows.append({"episode": ep.name, "curve": label, **window_stats(eq, ep.start, ep.end)})
    return pd.DataFrame(rows)


# ===================================================================== synthetic shocks
SHOCK_KINDS = ("gap", "selloff", "vol_spike", "flash_open", "flash_intraday")


@dataclass(frozen=True)
class Shock:
    """`gap`: open of day 0 at (1+size)× and the whole path after it shifted by that factor.
    `selloff`: `days` consecutive close-to-close moves of `size` (opens at the prior close level).
    `vol_spike`: `days` sessions alternating +size / back to the base level: high volatility, no
    net trend (`days` must be even). `flash_open`: day-0 open at (1+size)×, low at the open, close
    unchanged. `flash_intraday`: day-0 low at (1+size)×, open and close unchanged.
    `on_fill_day`: move day 0 to the strategy's first fill on or after the base date (in its
    unshocked run), the worst case for an engine that fills at the open."""
    name: str
    kind: str
    size: float
    days: int = 1
    on_fill_day: bool = False

    def __post_init__(self) -> None:
        if self.kind not in SHOCK_KINDS:
            raise ValueError(f"kind must be one of {SHOCK_KINDS}")
        if self.kind == "vol_spike" and self.days % 2:
            raise ValueError("vol_spike needs an even number of days to end with no trend")
        if self.size <= -1:
            raise ValueError("size must be > −100%")


DEFAULT_SHOCKS: tuple[Shock, ...] = (
    Shock("gap −10% at open", "gap", -0.10),
    Shock("gap −20% at open", "gap", -0.20),
    Shock("week of −3% days", "selloff", -0.03, 5),
    Shock("vol spike ±4%/day, 20 days, no trend", "vol_spike", 0.04, 20),
    Shock("flash crash −20% at open, recovers by close", "flash_open", -0.20),
    Shock("flash crash −20% at open on a fill day", "flash_open", -0.20, on_fill_day=True),
    Shock("flash crash −10% intraday, recovers by close", "flash_intraday", -0.10),
)
# Calm, fully-invested base dates on real SPY bars (not proxies), one per regime.
DEFAULT_SHOCK_DATES = ("1995-06-01", "2005-06-01", "2017-06-01")


def shock_factors(n: int, i0: int, shock: Shock) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(open factor, close factor, low factor) per row for a shock starting at row `i0`."""
    of, cf, lf = np.ones(n), np.ones(n), np.ones(n)
    if i0 >= n:
        return of, cf, lf
    k = shock.kind
    if k == "gap":
        of[i0:] = cf[i0:] = lf[i0:] = 1 + shock.size
    elif k in ("selloff", "vol_spike"):
        level = 1.0
        for j in range(shock.days):
            i = i0 + j
            if i >= n:
                break
            of[i] = level
            if k == "selloff":
                level *= 1 + shock.size
            else:
                level = (1 + shock.size) if j % 2 == 0 else 1.0
            cf[i] = level
            lf[i] = min(of[i], level)
        tail = i0 + shock.days
        if tail < n:
            of[tail:] = cf[tail:] = lf[tail:] = level
    elif k == "flash_open":
        of[i0] = lf[i0] = 1 + shock.size
    elif k == "flash_intraday":
        lf[i0] = 1 + shock.size
    return of, cf, lf


ShockSymbols = list[str] | dict[str, float] | None


def _shock_sizes(panels: Panels, shock: Shock, symbols: ShockSymbols) -> dict[str, float]:
    """symbol → shock size. A list (or None = every non-cash symbol) uses `shock.size` for each; a dict
    gives each symbol its own size (a correlated multi-asset shock: e.g. SPY −8%, TLT −5% the same day).
    For `selloff` / `vol_spike` the size is per day, as in `Shock`."""
    if symbols is None:
        return {s: shock.size for s in panels.symbols if s not in CASH_LIKE}
    if isinstance(symbols, dict):
        bad = {s: v for s, v in symbols.items() if not v > -1}
        if bad:
            raise ValueError(f"shock sizes must be > −100%: {bad}")
        return {s: float(v) for s, v in symbols.items()}
    return {s: shock.size for s in symbols}


def apply_shock(panels: Panels, shock: Shock, date: Any, symbols: ShockSymbols = None) -> Panels:
    """Copy of `panels` with `shock` injected from the first session ≥ `date` into `symbols`
    (default: every non-cash symbol). `symbols` may be a dict symbol → size to give each symbol its own
    size (same kind, days and date; see `_shock_sizes`). The benchmark (SPY) is shocked too when SPY is
    shocked (with SPY's size), so comparisons stay on the same path."""
    idx = panels.index
    i0 = int(idx.searchsorted(pd.Timestamp(date)))
    if i0 >= len(idx):
        raise ValueError(f"shock date {date} is after the data")
    sizes = _shock_sizes(panels, shock, symbols)
    missing = [s for s in sizes if s not in panels.symbols]
    if missing:
        raise KeyError(f"shock symbols not in the panel: {missing}")
    factors: dict[float, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}

    def bars(o, h, lo, c, size):
        if size not in factors:
            factors[size] = shock_factors(len(idx), i0, replace(shock, size=size))
        of, cf, lf = factors[size]
        o2, c2 = o * of, c * cf
        lo2 = np.minimum(np.minimum(lo * np.minimum(lf, np.minimum(of, cf)), o2), c2)
        h2 = np.maximum(np.maximum(h * np.maximum(of, cf), o2), c2)
        return o2, h2, lo2, c2

    new = {f: getattr(panels, f).copy() for f in ("open", "high", "low", "close")}
    for s, size in sizes.items():
        o, h, lo, c = (getattr(panels, f)[s].to_numpy(dtype=float) for f in ("open", "high", "low", "close"))
        for f, v in zip(("open", "high", "low", "close"), bars(o, h, lo, c, size), strict=True):
            new[f][s] = v
    bench = panels.benchmark
    if bench is not None and "SPY" in sizes:
        bench = bench.copy()
        o, h, lo, c = (bench[f].to_numpy(dtype=float) for f in ("open", "high", "low", "close"))
        bench["open"], bench["high"], bench["low"], bench["close"] = bars(o, h, lo, c, sizes["SPY"])
    meta = {**panels.meta, "shock": {"name": shock.name, "date": str(idx[i0].date()), "symbols": list(sizes),
                                     "sizes": sizes}}
    return replace(panels, **new, benchmark=bench, meta=meta)


# Correlated multi-asset shocks (ISSUES.md robustness gates, report-only). Sizes fixed before any run.
CORRELATION_ONE_DAY: dict[str, float] = {"SPY": -0.08, "EFA": -0.08, "TLT": -0.05, "IEF": -0.03, "GLD": -0.05,
                                         "DBC": -0.06}


def per_day_sizes(totals: dict[str, float], days: int) -> dict[str, float]:
    """Per-day `selloff` sizes that compound to each symbol's total move over `days` sessions."""
    if days < 1:
        raise ValueError("days must be ≥ 1")
    return {s: float((1 + t) ** (1 / days) - 1) for s, t in totals.items()}


def shock_table(strategy: SignalStrategy, panels: Panels, shocks: tuple[Shock, ...] = DEFAULT_SHOCKS,
                dates: tuple[str, ...] = DEFAULT_SHOCK_DATES, horizon: int = 63, slippage_bps: float = 5.0,
                base: VectorResult | None = None, shock_symbols: ShockSymbols = None) -> pd.DataFrame:
    """Re-run `strategy` on each shocked path (`shock_symbols`: which symbols get the shock; default
    every non-cash symbol, see `apply_shock`). Per (shock, date): the strategy's return and max DD
    over the shock day's prior close → `horizon` sessions later, the same for SPY buy-and-hold on
    the shocked path, the strategy's impact vs its unshocked run, its exposure (non-cash gross)
    going in, and sessions until it regains the pre-shock equity. `impact_shock_end` (and
    `spy_impact_shock_end`) = shocked vs unshocked equity on the shock's last session (day 0 for a
    one-day shock, day 21 of a 21-day selloff): the loss the shock itself caused."""
    base = base or run_strategy(strategy, panels, slippage_bps=slippage_bps)
    base_beq: pd.Series | None = None
    rows = []
    for d in dates:
        i0 = int(panels.index.searchsorted(pd.Timestamp(d)))
        if i0 < 1 or i0 + 1 >= len(panels.index) or panels.index[i0] < base.equity.index[0]:
            continue
        d0 = panels.index[i0]
        w_end = panels.index[min(i0 + horizon, len(panels.index) - 1)]
        base_ret = window_stats(base.equity, d0, w_end)["return"]
        risky = [c for c in base.weights.columns if c not in CASH_LIKE]
        exposure_in = float(base.weights.loc[panels.index[i0 - 1], risky].sum())
        fills = base.trades.index[(base.trades > 0).to_numpy() & (base.trades.index >= d0)]
        for sh in shocks:
            if sh.on_fill_day:
                if not len(fills):
                    continue
                return_window = (fills[0], panels.index[min(panels.index.get_loc(fills[0]) + horizon,
                                                            len(panels.index) - 1)])
            else:
                return_window = (d0, w_end)
            s0, s1 = return_window
            sp = apply_shock(panels, sh, s0, shock_symbols)
            res = run_strategy(strategy, sp, start=base.equity.index[0], slippage_bps=slippage_bps)
            beq = benchmark_equity(sp, start=base.equity.index[0], slippage_bps=slippage_bps)
            s, b = window_stats(res.equity, s0, s1), window_stats(beq, s0, s1)
            b_ret = base_ret if s0 == d0 else window_stats(base.equity, s0, s1)["return"]
            ex_in = exposure_in if s0 == d0 else float(
                base.weights.loc[panels.index[panels.index.get_loc(s0) - 1], risky].sum())
            # last session of the shock itself (day 0 for one-day shocks): shocked vs unshocked equity there
            s_end = panels.index[min(panels.index.get_loc(s0) + sh.days - 1, len(panels.index) - 1)]
            if base_beq is None:
                base_beq = benchmark_equity(panels, start=base.equity.index[0], slippage_bps=slippage_bps)
            rows.append({"shock": sh.name, "date": str(s0.date()), "exposure_in": ex_in,
                         "return": s["return"], "max_dd": s["max_dd"], "impact_vs_base": s["return"] - b_ret,
                         "impact_shock_end": float(res.equity.loc[s_end] / base.equity.loc[s_end] - 1),
                         "sessions_to_recover": s["sessions_to_regain_start"],
                         "traded_day0": bool(res.trades.loc[s0] > 0),
                         "traded_notional_day0": float(res.turnover.loc[s0]),
                         "spy_return": b["return"], "spy_max_dd": b["max_dd"],
                         "spy_impact_shock_end": float(beq.loc[s_end] / base_beq.loc[s_end] - 1),
                         "spy_sessions_to_recover": b["sessions_to_regain_start"]})
    return pd.DataFrame(rows)


# ===================================================================== Monte Carlo
def block_bootstrap(returns: np.ndarray, horizon: int, n_paths: int, block: int = 63,
                    seed: int | None = 0) -> np.ndarray:
    """n_paths × horizon return paths from a circular moving-block bootstrap (fixed block length).
    Same seed → identical paths."""
    r = np.asarray(returns, dtype=float)
    r = r[np.isfinite(r)]
    if len(r) < block or block < 1:
        raise ValueError("need at least `block` finite returns")
    rng = np.random.default_rng(seed)
    nb = math.ceil(horizon / block)
    starts = rng.integers(0, len(r), size=(n_paths, nb))
    idx = (starts[:, :, None] + np.arange(block)[None, None, :]) % len(r)
    return r[idx.reshape(n_paths, nb * block)[:, :horizon]]


def path_stats(paths: np.ndarray) -> dict[str, np.ndarray]:
    """Per path: max drawdown (≤ 0), longest time underwater (sessions), total return."""
    eq = np.cumprod(1 + paths, axis=1)
    eq = np.concatenate([np.ones((len(eq), 1)), eq], axis=1)
    dd = eq / np.maximum.accumulate(eq, axis=1) - 1
    under = dd < -1e-12
    c = np.cumsum(under, axis=1)
    reset = np.maximum.accumulate(np.where(~under, c, 0), axis=1)
    return {"max_dd": dd.min(axis=1), "underwater": (c - reset).max(axis=1), "total_return": eq[:, -1] - 1}


PERCENTILES = (50, 75, 90, 95, 99)
HORIZONS = (63, 126, 252, 756, 1260)


def bootstrap_table(returns: pd.Series | np.ndarray, horizons: tuple[int, ...] = HORIZONS, n_paths: int = 10_000,
                    block: int = 63, seed: int = 0, percentiles: tuple[int, ...] = PERCENTILES) -> pd.DataFrame:
    """Severity percentiles per horizon. For `max_dd`, column pXX is the drawdown that XX% of paths
    stayed *above* (p99 = 1-in-100 bad); for `underwater` (longest run below the high, sessions),
    pXX is the plain XX-th percentile. One generator per horizon, seeded `seed + horizon`."""
    rows = []
    for h in horizons:
        st = path_stats(block_bootstrap(np.asarray(returns), h, n_paths, block, seed + h))
        row_dd = {"horizon": h, "stat": "max_dd"}
        row_uw = {"horizon": h, "stat": "underwater"}
        for p in percentiles:
            row_dd[f"p{p}"] = float(np.percentile(st["max_dd"], 100 - p))
            row_uw[f"p{p}"] = float(np.percentile(st["underwater"], p))
        rows += [row_dd, row_uw]
    return pd.DataFrame(rows).set_index(["horizon", "stat"])


def kill_thresholds(table: pd.DataFrame, horizon: int, pct: int = 99, episode_dd: float | None = None
                    ) -> dict[str, float]:
    """Demotion (review) thresholds from a `bootstrap_table`: breach = live max DD over `horizon` worse than
    the p`pct` drawdown, or longest underwater run longer than the p`pct` run.

    Rule (ISSUES.md Decisions 2026-11-18, gap G9b): bootstrap blocks ≥ 63 sessions, and `episode_dd` = the
    deepest real drawdown of the strategy within that horizon over its longest clean history (e.g. B1's 2000–02
    −44.9% for 756 sessions): the band is the worse of the two, since block bootstraps understate multi-year
    bears. `max_dd_source` says which one set it."""
    boot = float(table.loc[(horizon, "max_dd"), f"p{pct}"])
    dd, src = boot, f"bootstrap p{pct}"
    if episode_dd is not None and np.isfinite(episode_dd) and float(episode_dd) < boot:
        dd, src = float(episode_dd), "real episode"
    return {"horizon": horizon, "pct": pct, "max_dd": dd, "max_dd_bootstrap": boot, "max_dd_source": src,
            "underwater_sessions": float(table.loc[(horizon, "underwater"), f"p{pct}"])}


# ===================================================================== full rehearsal + report
SUBPERIODS = (("1980–1992 (VFINX proxy)", "1980-01-01", "1992-12-31"),
              ("1993–2015 (PRE_DEV)", "1993-01-01", "2015-12-31"),
              ("2016–2022 (DEV)", "2016-01-01", "2022-12-31"))


@dataclass
class Rehearsal:
    name: str
    params: dict
    result: VectorResult
    bench_equity: pd.Series
    summary: pd.DataFrame
    episodes: pd.DataFrame
    shocks: pd.DataFrame
    bootstrap: pd.DataFrame
    bench_bootstrap: pd.DataFrame
    settings: dict = field(default_factory=dict)


def _summary(eq: pd.Series, beq: pd.Series) -> pd.DataFrame:
    rows = []
    for label, a, b in (("Full sample", None, None), *SUBPERIODS):
        e, be = eq.loc[a:b].dropna(), beq.loc[a:b].dropna()
        if len(e) < 30:
            continue
        m, bm = compute_metrics(e), compute_metrics(be)
        rows.append({"period": label, "start": str(e.index[0].date()), "end": str(e.index[-1].date()),
                     "cagr": m.cagr, "vol": m.volatility, "sharpe": m.sharpe, "max_dd": m.max_drawdown,
                     "longest_underwater": longest_underwater(e), "spy_cagr": bm.cagr, "spy_sharpe": bm.sharpe,
                     "spy_max_dd": bm.max_drawdown, "spy_longest_underwater": longest_underwater(be)})
    return pd.DataFrame(rows)


def rehearse(strategy: SignalStrategy, panels: Panels, *, name: str | None = None,
             episodes: tuple[Episode, ...] = EPISODES, shocks: tuple[Shock, ...] = DEFAULT_SHOCKS,
             shock_dates: tuple[str, ...] = DEFAULT_SHOCK_DATES, horizon: int = 63, slippage_bps: float = 5.0,
             n_paths: int = 10_000, block: int = 63, seed: int = 0,
             horizons: tuple[int, ...] = HORIZONS, shock_symbols: ShockSymbols = None) -> Rehearsal:
    """Run every rehearsal for one strategy on `panels` (needs `panels.benchmark` = SPY).
    `shock_symbols` limits the synthetic shocks to those symbols (default: every non-cash symbol).
    For multi-asset strategies pass the equity symbols, so an equity crash isn't also a bond crash."""
    res = run_strategy(strategy, panels, slippage_bps=slippage_bps)
    start = res.equity.index[0]
    beq = benchmark_equity(panels, start=start, slippage_bps=slippage_bps)
    curves = {"strategy": res.equity, "SPY": beq}
    rets = res.equity.pct_change().dropna()
    brets = beq.pct_change().dropna()
    return Rehearsal(
        name=name or strategy.name, params=dict(strategy.params), result=res, bench_equity=beq,
        summary=_summary(res.equity, beq), episodes=episode_table(curves, episodes),
        shocks=shock_table(strategy, panels, shocks, shock_dates, horizon, slippage_bps, base=res,
                           shock_symbols=shock_symbols),
        bootstrap=bootstrap_table(rets, horizons, n_paths, block, seed),
        bench_bootstrap=bootstrap_table(brets, horizons, n_paths, block, seed),
        settings={"slippage_bps": slippage_bps, "n_paths": n_paths, "block": block, "seed": seed,
                  "horizon": horizon, "start": str(start.date()), "end": str(res.equity.index[-1].date()),
                  "shock_symbols": list(shock_symbols) if shock_symbols is not None
                  else [c for c in panels.symbols if c not in CASH_LIKE],
                  "meta": {k: panels.meta.get(k) for k in ("source", "spliced", "first_bar") if panels.meta}})


def _pct(x: Any, digits: int = 1) -> str:
    return "n/a" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x * 100:+.{digits}f}%"


def _num(x: Any, fmt: str = "{:.0f}") -> str:
    return "not yet" if x is None or (isinstance(x, float) and not math.isfinite(x)) else fmt.format(x)


def _date(x: Any) -> str:
    return "not recovered" if x is None or x is pd.NaT else str(pd.Timestamp(x).date())


def render_report(r: Rehearsal) -> str:
    s = r.settings
    L = [f"# Stress rehearsal: `{r.name}`", "",
         f"Generated by `backtest/stress.py` (`scripts/stress_rehearsal.py`). Window {s['start']} → {s['end']}, "
         f"{s['slippage_bps']:.0f} bps slippage, vector engine (decide at close, fill next open). "
         "Not a trial: nothing was selected or tuned, nothing was logged to `research/trials.csv`.", "",
         f"Params: `{r.params}`", "",
         "**Data limitation:** before 1993-01-29 SPY is the VFINX mutual fund (daily NAV, open = close), so "
         "fills land at the *next close*: in Oct 1987 no order could execute before the close of the day after "
         "the signal, and open gaps can't be distinguished from close-to-close moves. 1980–1992 rows are a "
         "proxy, not a tradable ETF history. Cash is the `CASH` 3-month T-bill index (FRED DTB3).", "",
         "## Summary vs SPY buy-and-hold", "",
         "| Period | CAGR | Vol | Sharpe | Max DD | Longest underwater (sessions) | SPY CAGR | SPY Sharpe | SPY Max DD "
         "| SPY longest underwater |", "|---|---|---|---|---|---|---|---|---|---|"]
    for _, x in r.summary.iterrows():
        L.append(f"| {x['period']} ({x['start']} → {x['end']}) | {_pct(x['cagr'])} | {x['vol']:.1%} | "
                 f"{x['sharpe']:.2f} | {_pct(x['max_dd'])} | {x['longest_underwater']} | {_pct(x['spy_cagr'])} | "
                 f"{x['spy_sharpe']:.2f} | {_pct(x['spy_max_dd'])} | {x['spy_longest_underwater']} |")
    L += ["", "## Historical episodes", "",
          "Return and max drawdown inside the window (from the prior close). *Recover* = sessions from the "
          "trough until the pre-episode high is regained (searched to 2022-12-30).", "",
          "| Episode | Window | Return | Max DD | Trough | Recovered | Recover (sessions) | SPY return | SPY max DD "
          "| SPY recovered | SPY recover (sessions) |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    ep = {e.name: e for e in EPISODES}
    for name, g in (r.episodes.groupby("episode", sort=False) if len(r.episodes) else ()):
        a = g[g["curve"] == "strategy"].iloc[0] if (g["curve"] == "strategy").any() else None
        b = g[g["curve"] == "SPY"].iloc[0] if (g["curve"] == "SPY").any() else None
        if a is None or b is None:
            continue
        e = ep.get(name)
        win = f"{e.start.date()} → {e.end.date()}" if e else ""
        L.append(f"| {name} | {win} | {_pct(a['return'])} | {_pct(a['max_dd'])} | {_date(a['trough'])} | "
                 f"{_date(a['recovered'])} | {_num(a['sessions_to_recover'])} | {_pct(b['return'])} | "
                 f"{_pct(b['max_dd'])} | {_date(b['recovered'])} | {_num(b['sessions_to_recover'])} |")
    L += ["", f"## Synthetic shocks (window: shock day's prior close → {s['horizon']} sessions later)", "",
          f"Each shock is injected into {', '.join(s.get('shock_symbols') or ['SPY'])} (cash and every other "
          "symbol untouched) and the strategy is re-run from scratch on "
          "the shocked path. *Impact* = shocked minus unshocked strategy return over the same window. "
          "*Exposure in* = non-cash weight held going into the shock. *Traded day 0* = whether the strategy "
          "filled at that day's open (and the traded fraction of equity). *Recover* = sessions from the prior "
          "close until equity is back at that level.", "",
          "| Shock | Date | Exposure in | Return | Max DD | Impact vs base | Recover | Traded day 0 | SPY return "
          "| SPY max DD | SPY recover |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, x in r.shocks.iterrows():
        traded = f"yes, {x['traded_notional_day0']:.2f}" if x["traded_day0"] else "no"
        L.append(f"| {x['shock']} | {x['date']} | {x['exposure_in']:.2f} | {_pct(x['return'])} | "
                 f"{_pct(x['max_dd'])} | {_pct(x['impact_vs_base'])} | {_num(x['sessions_to_recover'])} | "
                 f"{traded} | {_pct(x['spy_return'])} | {_pct(x['spy_max_dd'])} | "
                 f"{_num(x['spy_sessions_to_recover'])} |")
    pcols = list(r.bootstrap.columns)
    L += ["", "## Monte Carlo: block bootstrap of daily returns", "",
          f"{s['n_paths']:,} circular moving-block paths per horizon, block = {s['block']} sessions, seed = "
          f"{s['seed']} (reproducible), resampled from the whole window above. For max DD, pXX is the drawdown "
          "XX% of paths stayed above (p99 = a 1-in-100 bad outcome); for underwater (longest run below the "
          "high, sessions) pXX is the XX-th percentile. These are the reference bands for demotion rules.", "",
          "| Horizon (sessions) | Stat | " + " | ".join(pcols) + " | SPY " + " | SPY ".join(pcols) + " |",
          "|---|---|" + "---|" * (2 * len(pcols))]
    for (h, stat), x in r.bootstrap.iterrows():
        bx = r.bench_bootstrap.loc[(h, stat)]
        fmt = _pct if stat == "max_dd" else (lambda v: f"{v:.0f}")
        L.append(f"| {h} | {stat} | " + " | ".join(fmt(x[c]) for c in pcols) + " | "
                 + " | ".join(fmt(bx[c]) for c in pcols) + " |")
    L += ["", f"Bootstrap caveats: blocks of {s['block']} sessions keep volatility clustering within a block but "
          "break longer regimes (a 2000–02-style multi-year bear is under-represented), so long-horizon tails are "
          "likely too mild: a review band is the worse of the p99 and the deepest real episode of that horizon "
          "(`kill_thresholds(..., episode_dd=)`). The sample includes 1987 and 2008, so short-horizon tails are "
          "not.", ""]
    return "\n".join(L)


def write_report(r: Rehearsal, directory: Path | str | None = None) -> Path:
    d = Path(directory) if directory is not None else REPO_ROOT / "reports" / "stress"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{r.name}.md"
    p.write_text(render_report(r))
    return p
