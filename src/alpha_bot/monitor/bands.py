"""Expected-range bands: is a slot's live result "normal" or a sign that something is broken?

``config/expected_bands.json`` (built once by ``scripts/build_expected_bands.py`` from pre-2023 backtests
only; provenance = registry rows + returns hashes + dates inside the file) holds, for each slot's frozen
strategy and each horizon in ``HORIZONS`` sessions, a quantile grid (``GRID`` percentiles) of what that
strategy did over random h-session windows of its backtest: a stationary block bootstrap (Politis-Romano,
mean block ``MEAN_BLOCK``) that resamples the strategy and SPY on the same days, so each simulated window
also has SPY's path. Metrics (``METRICS``):

- ``return``: cumulative return over the window; ``excess``: that minus SPY's cumulative return;
- ``drawdown``: worst peak-to-trough fall inside the window (≤ 0); ``vol``: annualised daily volatility;
- ``turnover``: traded notional / equity summed over the window; ``exposure``: average invested
  (non-cash) share of equity.

Regime conditioning: besides the unconditional grid each metric has one grid per SPY tercile of the
window ("down", "flat", "up" market, edges = SPY's own bootstrap terciles). Live, SPY's return over the
same window picks the bucket, so a defensive strategy lagging in a strong up-market isn't called odd.

Day-trade labs (slot4/slot7) have per-sleeve bands of the sleeve's own overnight returns (the intraday
research's auction backtests): ``return`` (sum of nightly returns), ``drawdown``, ``vol`` and ``exposure``
(share of sessions with a position).

Live side (`assess`): for every horizon the slot has lived through, the trailing-window metric is placed
in its band as a percentile. Outside 5-95 → a **LOG-tier note** (``band_outside``) in health.json and the
weekly digest. Notes never raise DEGRADE / HALT_SAFE and don't change any slot's tier: with ~40 numbers a
week, a few land outside 5-95 by chance (10% each), so a note says "worth a look", not "broken".
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from alpha_bot.monitor.tiers import LOG

BANDS_VERSION = 1
BANDS_PATH = Path(__file__).resolve().parents[3] / "config" / "expected_bands.json"
HORIZONS = (5, 21, 63, 126, 252)
GRID = (1, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 99)
SUMMARY = (5, 25, 50, 75, 95)
METRICS = ("return", "excess", "drawdown", "vol", "turnover", "exposure")
LAB_METRICS = ("return", "drawdown", "vol", "exposure")
REGIMES = ("down", "flat", "up")
MEAN_BLOCK = 21
LOW, HIGH = 5.0, 95.0
CASH_SYMBOLS = frozenset({"BIL"})   # live cash ETF; a slot's `cash_symbol` param is added (not "CASH": a stock)
METRIC_WORDS = {"return": "return", "excess": "return minus the S&P 500", "drawdown": "worst drop",
                "vol": "volatility", "turnover": "trading (turnover)", "exposure": "share invested"}


# ===================================================================== bootstrap (builder side)
def stationary_indices(n: int, horizon: int, n_paths: int, mean_block: float,
                       rng: np.random.Generator) -> np.ndarray:
    """(n_paths, horizon) indices into a length-n series: blocks start uniformly, block lengths are
    Geometric(1/mean_block), wrapping at the end (Politis & Romano 1994)."""
    p = 1.0 / max(mean_block, 1.0)
    idx = np.empty((n_paths, horizon), dtype=np.int64)
    idx[:, 0] = rng.integers(0, n, n_paths)
    if horizon > 1:
        starts = rng.integers(0, n, (n_paths, horizon))
        restart = rng.random((n_paths, horizon)) < p
        for t in range(1, horizon):
            idx[:, t] = np.where(restart[:, t], starts[:, t], (idx[:, t - 1] + 1) % n)
    return idx


def path_metrics(r: np.ndarray, bench: np.ndarray | None = None, turnover: np.ndarray | None = None,
                 exposure: np.ndarray | None = None) -> dict[str, np.ndarray]:
    """Window metrics per row of (paths × horizon) daily arrays (same definitions as `live_metrics`)."""
    eq = np.cumprod(1 + r, axis=1)
    out = {"return": eq[:, -1] - 1,
           "drawdown": np.min(eq / np.maximum.accumulate(np.maximum(eq, 1.0), axis=1) - 1, axis=1),
           "vol": (np.std(r, axis=1, ddof=1) * math.sqrt(252) if r.shape[1] > 1 else np.zeros(len(r)))}
    if bench is not None:
        out["spy"] = np.prod(1 + bench, axis=1) - 1
        out["excess"] = out["return"] - out["spy"]
    if turnover is not None:
        out["turnover"] = turnover.sum(axis=1)
    if exposure is not None:
        out["exposure"] = exposure.mean(axis=1)
    return out


def _grid(x: np.ndarray) -> list[float]:
    x = x[np.isfinite(x)]
    return [float(f"{v:.6g}") for v in np.percentile(x, GRID)] if len(x) else []


def fan_entry(df: pd.DataFrame, horizons: tuple[int, ...] = HORIZONS, n_paths: int = 5000,
              mean_block: float = MEAN_BLOCK, seed: int = 0, regime: bool = True,
              metrics: tuple[str, ...] = METRICS) -> dict[str, Any]:
    """Bands for one series. `df` columns: ret, optional bench / turnover / exposure (daily, no NaN rows
    in `ret`). Returns {horizon: {metric: {"all": grid, "down"|"flat"|"up": grid}, "spy_terciles": [a, b]}}."""
    df = df[df["ret"].notna()]
    n = len(df)
    cols = {c: df[c].to_numpy(dtype=float) for c in ("ret", "bench", "turnover", "exposure")
            if c in df.columns and df[c].notna().all()}
    out: dict[str, Any] = {}
    for h in horizons:
        rng = np.random.default_rng(seed + h)
        idx = stationary_indices(n, h, n_paths, mean_block, rng)
        pm = path_metrics(cols["ret"][idx], *(cols[c][idx] if c in cols else None
                                              for c in ("bench", "turnover", "exposure")))
        cell: dict[str, Any] = {}
        use_regime = regime and "spy" in pm
        if use_regime:
            a, b = np.percentile(pm["spy"], [100 / 3, 200 / 3])
            bucket = np.where(pm["spy"] <= a, 0, np.where(pm["spy"] <= b, 1, 2))
            cell["spy_terciles"] = [float(f"{a:.6g}"), float(f"{b:.6g}")]
        for m in metrics:
            if m not in pm:
                continue
            g = {"all": _grid(pm[m])}
            if use_regime:
                for k, name in enumerate(REGIMES):
                    g[name] = _grid(pm[m][bucket == k])
            cell[m] = g
        out[str(h)] = cell
    return out


def summary_of(grid: list[float]) -> dict[str, float]:
    """The 5/25/50/75/95 points of a stored grid."""
    return {f"p{p}": grid[GRID.index(p)] for p in SUMMARY} if grid else {}


# ===================================================================== live side
def load_bands(path: Path | str | None = None) -> dict | None:
    p = Path(path) if path is not None else BANDS_PATH
    try:
        b = json.loads(p.read_text())
    except (OSError, ValueError):
        return None
    return b if b.get("version") == BANDS_VERSION else None


def percentile_of(value: float, grid: list[float]) -> float | None:
    """Where `value` sits in a stored grid, in percent (linear between grid points; below the 1st /
    above the 99th grid point it returns 0.5 / 99.5)."""
    if value is None or not grid or not math.isfinite(value):
        return None
    q = np.asarray(grid, dtype=float)
    if value < q[0]:
        return 0.5
    if value > q[-1]:
        return 99.5
    q = np.maximum.accumulate(q)                     # guard: monotone for interpolation
    lo = int(np.searchsorted(q, value, side="left"))
    hi = int(np.searchsorted(q, value, side="right")) - 1
    lo, hi = max(min(lo, len(q) - 1), 0), max(min(hi, len(q) - 1), 0)
    if lo > hi:                                       # strictly between two grid points
        i = hi
        f = (value - q[i]) / (q[i + 1] - q[i]) if q[i + 1] > q[i] else 0.0
        return float(GRID[i] + f * (GRID[i + 1] - GRID[i]))
    return float((GRID[lo] + GRID[hi]) / 2)           # ties: middle of the tied run


def live_metrics(equity: pd.Series, spy: pd.Series | None = None, turnover: pd.Series | None = None,
                 exposure: pd.Series | None = None) -> dict[str, float]:
    """Metrics of one window. `equity` has h+1 closes (the first is the window's starting value);
    `spy` the same dates (SPY or the control account), `turnover` / `exposure` per session in the window."""
    eq = equity.astype(float)
    r = eq.pct_change().dropna().to_numpy()
    path = eq.to_numpy() / eq.iloc[0]
    out = {"return": float(path[-1] - 1),
           "drawdown": float(np.min(path / np.maximum.accumulate(path) - 1)),
           "vol": float(np.std(r, ddof=1) * math.sqrt(252)) if len(r) > 1 else 0.0}
    if spy is not None and len(spy.dropna()) == len(eq):
        out["spy"] = float(spy.iloc[-1] / spy.iloc[0] - 1)
        out["excess"] = out["return"] - out["spy"]
    if turnover is not None and len(turnover):
        out["turnover"] = float(turnover.sum())
    if exposure is not None and len(exposure.dropna()):
        out["exposure"] = float(exposure.dropna().mean())
    return out


def regime_of(spy_ret: float | None, cell: dict) -> str | None:
    t = cell.get("spy_terciles")
    if spy_ret is None or not t:
        return None
    return REGIMES[0] if spy_ret <= t[0] else REGIMES[1] if spy_ret <= t[1] else REGIMES[2]


def place(live: dict[str, float], cell: dict, metrics: tuple[str, ...] = METRICS) -> dict[str, Any]:
    """Percentile of each live metric in the band cell (regime grid when SPY's return is known)."""
    reg = regime_of(live.get("spy"), cell)
    out: dict[str, Any] = {"regime": reg, "metrics": {}}
    for m in metrics:
        if m not in live or m not in cell:
            continue
        grid = cell[m].get(reg) if reg else None
        grid = grid or cell[m]["all"]
        pct = percentile_of(live[m], grid)
        if pct is None:
            continue
        s = summary_of(grid)
        out["metrics"][m] = {"value": live[m], "pct": round(pct, 1), "p5": s.get("p5"), "p50": s.get("p50"),
                             "p95": s.get("p95"), "outside": pct < LOW or pct > HIGH}
    return out


def _window(s: pd.Series, h: int) -> pd.Series:
    return s.iloc[-(h + 1):] if len(s) >= h + 1 else s.iloc[:0]


def _inside(s: pd.Series | None, idx: pd.DatetimeIndex) -> pd.Series | None:
    """Sessions after the window's first close, up to its last (the window's own sessions)."""
    return s[(s.index > idx[0]) & (s.index <= idx[-1])] if s is not None else None


def assess_series(entry: dict, equity: pd.Series, spy: pd.Series | None = None,
                  turnover: pd.Series | None = None, exposure: pd.Series | None = None,
                  metrics: tuple[str, ...] = METRICS) -> list[dict]:
    """One placement per stored horizon the equity log covers (trailing window of h sessions)."""
    eq = equity.dropna().sort_index()
    rows = []
    for hs, cell in (entry.get("horizons") or {}).items():
        h = int(hs)
        w = _window(eq, h)
        if w.empty:
            continue
        sp = spy.reindex(w.index) if spy is not None else None
        sp = sp if sp is not None and sp.notna().all() else None
        live = live_metrics(w, sp, _inside(turnover, w.index), _inside(exposure, w.index))
        rows.append({"horizon": h, "start": str(w.index[0].date()), "end": str(w.index[-1].date()),
                     **place(live, cell, metrics)})
    return sorted(rows, key=lambda r: r["horizon"])


# ----------------------------------------------------------------- live inputs from the paper records
def report_series(reports: dict[str, dict], cash: frozenset[str] | set[str] = CASH_SYMBOLS
                  ) -> tuple[pd.Series, pd.Series]:
    """(turnover, exposure) per fill date from the slot's daily execute reports: planned turnover
    (`plan.turnover`, 0 on days without a plan) and the invested share (non-cash position weights)."""
    to, ex = {}, {}
    for d, rep in reports.items():
        t = pd.Timestamp(d)
        plan = rep.get("plan") or {}
        to[t] = float(plan.get("turnover") or 0.0) if rep.get("status") == "ok" else 0.0
        pos = rep.get("positions")
        if isinstance(pos, dict) and pos:
            w = [abs(p.get("weight") or 0.0) for s, p in pos.items() if s not in cash]
            ex[t] = float(sum(w))
    return pd.Series(to, dtype=float).sort_index(), pd.Series(ex, dtype=float).sort_index()


def _equity(rec) -> pd.Series:
    return pd.Series({pd.Timestamp(k).normalize(): v for k, v in ((rec.state or {}).get("equity_log") or {}).items()},
                     dtype=float).sort_index()


def _adjusted(root, slot: str) -> pd.Series | None:
    try:
        from alpha_bot.monitor.paper_adjust import adjusted_series

        a = adjusted_series(root, slot)
    except Exception:  # noqa: BLE001 - bands fall back to raw equity
        return None
    if a is None or not len(a):
        return None
    a.index = a.index.normalize()
    return a


def lab_live(lab_total: dict | None, sessions: int) -> dict[str, dict[str, float]]:
    """Per-sleeve live numbers from a lab's health `lab.total` (execution/daylab.lab_summary): the sum
    of nightly paper returns and the share of decided sessions with a position."""
    out = {}
    for name, s in ((lab_total or {}).get("sleeves") or {}).items():
        n = int(s.get("nights") or 0)
        avg = s.get("avg_paper_bps")
        if avg is None or sessions <= 0:
            continue
        out[name] = {"return": n * float(avg) / 1e4, "exposure": n / sessions, "nights": n}
    return out


def assess(root: Path | str, cfg, health: dict, bands: dict | None = None) -> dict[str, Any]:
    """Band placements for every slot in health["slots"] plus the LOG-tier notes. Read-only."""
    from alpha_bot.monitor.records import load_records

    bands = bands if bands is not None else load_bands()
    if not bands:
        return {"available": False, "slots": {}, "notes": []}
    ctrl = next((s for s in cfg.slots.values() if s.role == "control"), None)
    ctrl_eq = _equity(load_records(root, ctrl.strategy, ctrl.name)) if ctrl is not None else None
    # the bands come from total-return backtests: compare paper-adjusted equity (monitor/paper_adjust.py: the
    # dividends paper never pays, live fees) when the slot AND the control have a ledger; else raw vs raw
    ctrl_adj = _adjusted(root, ctrl.name) if ctrl is not None else None
    out: dict[str, Any] = {"available": True, "version": bands.get("version"), "built": bands.get("built"),
                           "slots": {}, "notes": []}
    for name, s in (health.get("slots") or {}).items():
        entry = (bands.get("slots") or {}).get(name)
        slot = cfg.slots.get(name)
        if entry is None or slot is None:
            continue
        if entry.get("strategy") != slot.strategy:
            out["slots"][name] = {"stale": True, "note": f"bands are for `{entry.get('strategy')}`, slot runs "
                                                        f"`{slot.strategy}`: rebuild config/expected_bands.json"}
            continue
        if s.get("lab"):
            out["slots"][name] = res = _assess_lab(entry, s)
        else:
            rec = load_records(root, slot.strategy, slot.name)
            eq = _equity(rec)
            adj = _adjusted(root, name)
            basis = "raw"
            spy = ctrl_eq if ctrl is not None and slot is not ctrl else None
            if adj is not None and (slot is ctrl or ctrl is None or ctrl_adj is not None):
                eq, basis = adj, "adjusted"
                spy = ctrl_adj if ctrl is not None and slot is not ctrl else None
            cash = CASH_SYMBOLS | {c for c in [(slot.params or {}).get("cash_symbol")] if c}
            to, ex = report_series(rec.reports, cash)
            rows = assess_series(entry, eq, spy, to, ex)
            out["slots"][name] = res = {"strategy": slot.strategy, "rows": rows, "basis": basis}
        for n in _notes(name, res):
            out["notes"].append(n)
    return out


def _assess_lab(entry: dict, s: dict) -> dict[str, Any]:
    total = ((s.get("lab_summary") or {}).get("total")) or {}
    sessions = int(total.get("sessions_decided") or 0)
    live = lab_live(total, sessions)
    hs = [int(h) for h in (entry.get("sleeves") and next(iter(entry["sleeves"].values()))["horizons"]) or []]
    h = max([x for x in hs if x <= sessions], default=None)
    rows = []
    for sleeve, lv in live.items():
        e = (entry.get("sleeves") or {}).get(sleeve)
        if e is None or h is None:
            continue
        rows.append({"sleeve": sleeve, "horizon": h, "sessions": sessions, "nights": lv["nights"],
                     **place(lv, e["horizons"][str(h)], ("return", "exposure"))})
    return {"strategy": entry.get("strategy"), "lab": True, "rows": rows}


def _notes(slot: str, res: dict) -> list[dict]:
    out = []
    for r in res.get("rows", []):
        for m, v in r["metrics"].items():
            if v["outside"]:
                where = f"sleeve {r['sleeve']}, " if r.get("sleeve") else ""
                out.append({"id": "band_outside", "tier": LOG, "slot": slot, "metric": m, "horizon": r["horizon"],
                            "pct": v["pct"], "value": v["value"], "sleeve": r.get("sleeve"),
                            "detail": f"{slot} {where}{METRIC_WORDS[m]} over the last {r['horizon']} sessions = "
                                      f"{_fmt(m, v['value'])}, {at(v['pct'])} of the pre-2023 "
                                      f"backtest band (normal = 5th-95th)"})
    return out


# ===================================================================== plain English
def ordinal(p: float) -> str:
    if p < 1:
        return "below the 1st"
    if p > 99:
        return "above the 99th"
    n = int(round(p))
    suf = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suf}"


def at(p: float) -> str:
    """'at the 30th percentile' / 'above the 99th percentile'."""
    o = ordinal(p)
    return f"{o} percentile" if o.startswith(("below", "above")) else f"at the {o} percentile"


def verdict(p: float) -> str:
    if p < LOW or p > HIGH:
        return "outside the normal range (logged; worth a look, not an alarm)"
    if p < 25 or p > 75:
        return "normal (" + ("low" if p < 25 else "high") + " side)"
    return "normal"


def _fmt(m: str, v: float) -> str:
    if m == "vol":
        return f"{v:.1%}/yr"
    if m in ("turnover", "exposure"):
        return f"{v:.0%}" if m == "exposure" else f"{v:.2f}x equity"
    return f"{v:+.2%}"


REGIME_WORDS = {"down": "a falling market", "flat": "a flat market", "up": "a rising market"}


def render(a: dict | None) -> list[str]:
    """The weekly digest section."""
    L = ["## Is each account behaving normally? (expected ranges)", ""]
    if not a or not a.get("available"):
        return L + ["No expected-range file (config/expected_bands.json) yet, so this check is skipped.", ""]
    L += ["Each number is compared with what the same strategy did over windows of the same length in its "
          "pre-2023 backtests (thousands of resampled windows). The percentile says where this week's number "
          "falls: 50th = typical, 5th-95th = normal. Outside that range is logged as a note for a closer look; "
          "it never pauses trading. Short windows are noisy, so expect a few notes by chance.", ""]
    any_row = False
    for slot, res in a["slots"].items():
        if res.get("stale"):
            L.append(f"- {slot}: {res['note']}.")
            continue
        rows = res.get("rows") or []
        if not rows:
            continue
        any_row = True
        if res.get("lab"):
            for r in rows:
                parts = [f"{METRIC_WORDS[m]} {_fmt(m, v['value'])} ({ordinal(v['pct'])} percentile, "
                         f"{verdict(v['pct'])})" for m, v in r["metrics"].items()]
                L.append(f"- **{slot}** sleeve `{r['sleeve']}` ({r['nights']} nights in {r['sessions']} sessions, "
                         f"band for {r['horizon']} sessions): " + "; ".join(parts) + ".")
            continue
        r = rows[-1]                                  # the longest window lived through
        ret = r["metrics"].get("return")
        if ret is not None:
            reg = f" for {REGIME_WORDS[r['regime']]}" if r.get("regime") else ""
            L.append(f"- **{slot}** (`{res['strategy']}`) is {at(ret['pct'])} of what we "
                     f"expected{reg} over the last {r['horizon']} sessions: {verdict(ret['pct'])} "
                     f"(return {_fmt('return', ret['value'])}; expected middle {_fmt('return', ret['p50'])}, "
                     f"normal range {_fmt('return', ret['p5'])} to {_fmt('return', ret['p95'])}).")
        others = [f"{METRIC_WORDS[m]} {ordinal(v['pct'])}" + (" (outside)" if v["outside"] else "")
                  for m, v in r["metrics"].items() if m != "return"]
        if others:
            L.append(f"  Other percentiles: {', '.join(others)}.")
    if not any_row:
        L.append("No account has lived through a full 5-session window yet, so nothing to compare.")
    notes = a.get("notes") or []
    L += ["", f"**Notes outside the normal range:** {len(notes)}" + ("." if not notes else ":")]
    L += [f"- {n['detail']}" for n in notes]
    return L + [""]
