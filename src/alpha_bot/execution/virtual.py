"""Virtual forward tests: strategies without a broker account, simulated on live data.

    python -m alpha_bot.execution.virtual --all [--root <paper-reports>] [--only NAME] [--dry-run]

For each strategy under ``virtual:`` in ``config/paper_slots.yml``:

1. Decisions: for every session t from the ledger's start that hasn't been processed yet, the
   strategy's target weights at the close of t are computed with **the paper engine's own
   adapters** (`live.load_live_strategy` → `SignalAdapter.decide` / `BarAdapter.decide`) on the last
   `lookback` sessions of bars ending at t, then `RiskManager` caps as in the engine. A trade is
   recorded on the first decision (bootstrap) and on the strategy's decision days; otherwise the
   portfolio holds. A day is only processed once every symbol and input has a bar dated t; if one
   is missing the runner stops there and catches up on the next run (an entry's ``max_missing`` lets up to that many
   of its symbols lack a bar: they are left out of that session's window, held ones marked at the last close, and
   a decision lists them under ``missing``). Decisions are appended and
   never rewritten, so the ledger is a true forward record.
2. Equity: `shadow.simulate_equity` (the paper shadow test's simulator) replays the recorded trades
   from `initial_equity` in cash: fills at the next session's **open** with `slippage_bps` (≥ 5)
   against us, fractional shares, the engine's band / min notional / cash buffer, marked at the
   close. Prices are total-return adjusted (a virtual account would receive dividends), and SPY is
   measured on the same basis.
3. Files: ``state/virtual/<name>.json`` (ledger), ``reports/virtual/<name>/{latest.md,latest.json,
   equity.csv}``, and ``reports/virtual/leaderboard.{md,json}``.

Real-fund forward benchmarks (FWD-0, `research/results/evidence_map_2026-11.md`): entries with
``strategy: fixed_weights`` are not registered strategies but a buy-and-hold of fixed ``params.weights``
(``rebalance: never`` = bought once and left to drift, ``monthly`` = back to the weights at each month-end
close), labelled ``kind: benchmark`` and kept out of the strategy rankings. An entry may set its own ``start``
(a date, or ``next_session`` = the first session after the run that creates its ledger). The section's
``financing_gap`` block adds a daily data check of the slot5 leveraged ETFs: each fund's close-to-close
return minus m·underlying − (m − 1)·T-bill − fee·days/365 (``reports/virtual/financing_gap/``), forward
from its own start only.

These are forward out-of-sample tests: nothing before the configured start is simulated, and
nothing here feeds research selection. Strategy logic is untouched.
"""
from __future__ import annotations

import argparse
import copy
import json
import logging
import math
import os
import sys
import traceback
from collections.abc import Callable
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

from alpha_bot.execution.live import Decision, LiveConfig, load_live_strategy
from alpha_bot.execution.rebalance import RebalanceConfig
from alpha_bot.execution.shadow import simulate_equity
from alpha_bot.execution.slots import NEXT_SESSION, FinancingGapConfig, VirtualConfig, VirtualSpec
from alpha_bot.execution.state import read_json_object
from alpha_bot.execution.tlh_swap import TLH_SWAP, TlhSwapAdapter
from alpha_bot.risk.manager import RiskLimits, RiskManager

NY = ZoneInfo("America/New_York")
log = logging.getLogger(__name__)
LEDGER_VERSION = 1
BENCHMARK = "SPY"
InputsProvider = Callable[[str, date, date], pd.DataFrame]


# ====================================================================== inputs
def fred_vix(name: str, start: date, end: date) -> pd.DataFrame:
    """VIX close from FRED VIXCLS as an OHLCV frame (signal only, never traded)."""
    if name != "VIX":
        raise KeyError(f"no provider for input {name!r}")
    from alpha_bot.data.longhist import VIX_SERIES, Downloader, vix_frame

    dl = Downloader(pause=0.0, retries=1)
    try:
        s = dl.fred(VIX_SERIES)
    except Exception as e:  # noqa: BLE001 - 2026-12-20: FRED answered 403 (Akamai) and failed a release dry run
        # Same number from its publisher: VIXCLS is Cboe's VIX close. A ledger needs the bar of its exact decision
        # date whichever source has it (it waits otherwise), so the source can't change a decision.
        log.warning("FRED %s unavailable (%s): using Cboe's VIX history", VIX_SERIES, type(e).__name__)
        s = cboe_vix_close(dl.session.get(CBOE_VIX_URL, timeout=60))
    return vix_frame(s, pd.Timestamp(end)).loc[pd.Timestamp(start):]


CBOE_VIX_URL = "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"


def cboe_vix_close(resp) -> pd.Series:
    """Cboe's VIX_History.csv (DATE mm/dd/yyyy, OPEN, HIGH, LOW, CLOSE) → close by date."""
    from io import StringIO

    resp.raise_for_status()
    df = pd.read_csv(StringIO(resp.text))
    df.columns = [c.strip().upper() for c in df.columns]
    s = pd.to_numeric(df["CLOSE"], errors="coerce")
    s.index = pd.to_datetime(df["DATE"], format="%m/%d/%Y")
    s = s.dropna().sort_index()
    if len(s) < 5000 or not (5 < float(s.iloc[-1]) < 150):
        raise ValueError(f"Cboe VIX history looks wrong ({len(s)} rows, last {s.iloc[-1] if len(s) else None})")
    return s.rename("VIXCLS")


# ====================================================================== fixed weights (FWD-0)
FIXED_WEIGHTS = "fixed_weights"


class FixedWeightsAdapter:
    """Virtual-only buy-and-hold of fixed weights (a real fund, or a mix of funds), same interface as the
    paper engine's adapters. `rebalance`: never (bootstrap trade only) | monthly (month-end close)."""
    kind = "fixed"
    name = FIXED_WEIGHTS

    def __init__(self, params: dict, symbols: list[str]) -> None:
        extra = set(params) - {"weights", "rebalance", "band"}
        if extra:
            raise ValueError(f"{FIXED_WEIGHTS}: unknown params {sorted(extra)}")
        w = params.get("weights")
        if not isinstance(w, dict) or not w:
            raise ValueError(f"{FIXED_WEIGHTS}: params.weights must be a non-empty {{symbol: weight}} map")
        self.weights = {str(k): float(v) for k, v in w.items()}
        bad = [k for k, v in self.weights.items() if not (math.isfinite(v) and 0 < v <= 1)]
        if bad or sum(self.weights.values()) > 1 + 1e-9:
            raise ValueError(f"{FIXED_WEIGHTS}: weights must be in (0, 1] and sum to ≤ 1 (no leverage, no shorts)")
        missing = set(self.weights) - set(symbols)
        if missing:
            raise ValueError(f"{FIXED_WEIGHTS}: weights for symbols not in the list: {sorted(missing)}")
        self.rebalance = str(params.get("rebalance", "never"))
        if self.rebalance not in {"never", "monthly"}:
            raise ValueError(f"{FIXED_WEIGHTS}: rebalance must be never or monthly")
        self.default_band = float(params.get("band", 0.01))
        if not 0 <= self.default_band < 1:
            raise ValueError(f"{FIXED_WEIGHTS}: band must be in [0, 1)")

    def lookback(self) -> int:
        return 30

    def decide(self, bars, symbols, t, calendar, benchmark) -> Decision:
        later = calendar[calendar > t]
        month_end = bool(len(later)) and later[0].month != t.month
        return Decision(t, self.rebalance == "monthly" and month_end, t, dict(self.weights),
                        pd.Series(dtype=float), self.rebalance)


def make_adapter(spec: VirtualSpec, cfg: LiveConfig):
    if spec.strategy == FIXED_WEIGHTS:
        return FixedWeightsAdapter(spec.params, list(spec.symbols))
    if spec.strategy == TLH_SWAP:
        return TlhSwapAdapter(spec.params, list(spec.symbols))
    return load_live_strategy(spec.strategy, spec.params, cfg)


def entry_kind(spec: VirtualSpec) -> str:
    """benchmark (FWD-0 funds) | tax_test (FWD-TLH: a tax-mechanics test, never ranked) | strategy."""
    if spec.strategy == FIXED_WEIGHTS:
        return "benchmark"
    return "tax_test" if spec.strategy == TLH_SWAP else "strategy"


def resolve_start(start: date | str | None, default: date, calendar: pd.DatetimeIndex, through: date) -> date:
    """An entry's first decision close: its own date, the section default, or (NEXT_SESSION) the first
    session after `through`, so a new entry never simulates a session that had closed before it existed."""
    if start is None:
        return default
    if start == NEXT_SESSION:
        later = pd.DatetimeIndex(calendar)[pd.DatetimeIndex(calendar) > pd.Timestamp(through)]
        if not len(later):
            raise RuntimeError("calendar has no session after the last completed one")
        return later[0].date()
    return start  # type: ignore[return-value]


# ====================================================================== ledger
def new_ledger(spec: VirtualSpec, vcfg: VirtualConfig, start: date) -> dict[str, Any]:
    return {"version": LEDGER_VERSION, "name": spec.name, "strategy": spec.strategy, "params": spec.params,
            "symbols": spec.symbols, "inputs": spec.inputs, "lookback": spec.lookback, "start": str(start),
            "initial_equity": vcfg.initial_equity, "slippage_bps": vcfg.slippage_bps, "decisions": [],
            "last_decision_date": None, "last_target": None, "through": None, "waiting": None}


def load_ledger(path: Path, spec: VirtualSpec, vcfg: VirtualConfig, start: date | None = None) -> dict[str, Any]:
    if not path.exists():
        return new_ledger(spec, vcfg, start or vcfg.start)
    led = read_json_object(path, "ledger")       # corrupt -> StateUnreadable: that entry errors, file kept
    if led.get("version") != LEDGER_VERSION:
        raise ValueError(f"ledger {path}: version {led.get('version')}, expected {LEDGER_VERSION}")
    if led.get("strategy") != spec.strategy:
        raise ValueError(f"ledger {path} belongs to {led.get('strategy')!r}, not {spec.strategy!r}")
    return led


def save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, sort_keys=True, default=str))
    os.replace(tmp, path)


# ====================================================================== core
def _has_bar(bars: dict[str, pd.DataFrame], s: str, t: pd.Timestamp) -> bool:
    df = bars.get(s)
    return df is not None and t in df.index and math.isfinite(float(df.at[t, "close"]))


def update_ledger(spec: VirtualSpec, ledger: dict[str, Any], data, calendar: pd.DatetimeIndex, through: date,
                  inputs: InputsProvider | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    """Process new decision sessions ≤ `through` and recompute the equity curve.

    `calendar` = trading sessions (should extend past `through`, so month-ends are known).
    Returns (new ledger, result with the equity frame and metrics). Pure apart from `data` /
    `inputs` reads; the input ledger is not modified.
    """
    led = copy.deepcopy(ledger)
    cal = pd.DatetimeIndex(sorted(set(pd.DatetimeIndex(calendar))))
    L = pd.Timestamp(through)
    start = pd.Timestamp(led["start"])
    done = pd.Timestamp(led["last_decision_date"]) if led.get("last_decision_date") else None
    todo = cal[(cal >= start) & (cal <= L)]
    if done is not None:
        todo = todo[todo > done]
    cfg = LiveConfig(strategy=spec.strategy, params=spec.params, symbols=list(spec.symbols),
                     lookback_sessions=spec.lookback)
    strat = make_adapter(spec, cfg)
    lookback = strat.lookback()
    need = sorted(set(spec.symbols) | {BENCHMARK})
    hist = cal[cal <= (todo[0] if len(todo) else L)]
    first = min(hist[-lookback:].min() if len(hist) else start, start)
    bars = data.daily_bars(need, first.date(), L.date(), "all")
    for name in spec.inputs:
        if inputs is None:
            raise RuntimeError(f"{spec.name}: input {name} needs a provider")
        bars[name] = inputs(name, first.date(), L.date())
    symbols = list(spec.symbols) + list(spec.inputs)
    led["waiting"] = None
    rm = RiskManager(RiskLimits(max_position_weight=1.0, max_gross_exposure=1.0))
    for t in todo:
        missing = [s for s in symbols + [BENCHMARK] if not _has_bar(bars, s, t)]
        tolerated = [s for s in missing if s in spec.symbols and s != BENCHMARK]
        if missing and (len(tolerated) < len(missing) or len(tolerated) > spec.max_missing):
            led["waiting"] = {"decision_date": str(t.date()), "missing": missing}
            break
        win_start = cal[cal <= t][-lookback:].min()
        window = {s: df.loc[win_start:t] for s, df in bars.items() if s not in tolerated}
        dec = strat.decide(window, symbols, t, cal, BENCHMARK)
        later = cal[cal > t]
        if not len(later):
            led["waiting"] = {"decision_date": str(t.date()), "missing": ["calendar after this session"]}
            break
        weights = rm.apply({s: w for s, w in dec.weights.items() if s not in spec.inputs})
        reason = "bootstrap" if not led["decisions"] else "rebalance_day" if dec.is_decision_day else None
        if reason:
            led["decisions"].append({"decision_date": str(t.date()), "fill_date": str(later[0].date()),
                                     "weights": weights, "trade": True, "reason": reason,
                                     **({"missing": tolerated} if tolerated else {})})
            led["last_target"] = {"decision_date": str(t.date()), "fill_date": str(later[0].date()),
                                  "weights": weights}
        led["last_decision_date"] = str(t.date())
    led["through"] = str(L.date())
    res = equity_and_metrics(led, bars, cal, L, strat.default_band)
    return led, res


def equity_and_metrics(led: dict[str, Any], bars: dict[str, pd.DataFrame], cal: pd.DatetimeIndex, L: pd.Timestamp,
                       band: float) -> dict[str, Any]:
    start = pd.Timestamp(led["start"])
    sess = cal[(cal >= start) & (cal <= L)]
    if BENCHMARK in bars:
        have = bars[BENCHMARK].index
        sess = sess[sess.isin(have) | (sess < have.min())]
    st = {"session": str(start.date()), "cash": float(led["initial_equity"]), "positions_value": {}}
    decs = [d for d in led["decisions"] if pd.Timestamp(d["fill_date"]) <= L]
    rcfg = RebalanceConfig(band=band)
    fills: list[dict] = []
    # FWD-TLH's rule sells one fund and buys the other at the SAME open (prereg §4): without the post-open leg the
    # never-borrow budget leaves a harvest ~99% in cash until the next session, at a cost the rule never sees
    po = True if led["strategy"] == TLH_SWAP else None
    eq = simulate_equity(st, decs, bars, sess, rcfg, float(led["slippage_bps"]), postopen=po, fills=fills) \
        if len(sess) else pd.Series(dtype=float)
    spy = bars[BENCHMARK]["close"].reindex(eq.index).ffill() if BENCHMARK in bars else pd.Series(dtype=float)
    frame = pd.DataFrame({"equity": eq, "spy_close": spy})
    m = metrics(frame)
    m.update(after_tax_metrics(frame, fills, bars, float(led["initial_equity"])))
    return {"equity": frame, "metrics": m, "fills": fills}


def after_tax_metrics(frame: pd.DataFrame, fills: list[dict], bars: dict[str, pd.DataFrame], e0: float
                      ) -> dict[str, Any]:
    """After tax if sold at the last close (monitor/after_tax.py, config/tax_rates.yml). Prices are total-return
    adjusted, so dividends sit inside the gain for the book and for SPY alike. Measurement only: never raises."""
    from alpha_bot.monitor import after_tax as at

    try:
        eq = frame["equity"].dropna()
        if len(eq) < 2 or e0 <= 0:
            return {}
        T = eq.index[-1]
        prices = {}
        for s, df in bars.items():
            c = df["close"][df.index <= T].dropna() if "close" in df else pd.Series(dtype=float)
            if len(c):
                prices[s] = float(c.iloc[-1])
        rates = at.load_rates()
        pos = at.tax_position(fills, T, prices, rates=rates)
        ret = float(eq.iloc[-1]) / e0 - 1
        after = ret - pos["tax_due"] / e0
        spy = frame["spy_close"].dropna()
        spy_r = float(spy.iloc[-1] / spy.iloc[0] - 1) if len(spy) >= 2 else None
        spy_at = at.spy_after_tax(spy_r, spy_r, (T - eq.index[0]).days, rates) if spy_r is not None else None
        # reported only (after_tax.py "Netted figure"): this book alone, ST/LT netted, $3,000 a year of a net loss.
        # `after_tax_return` keeps the convention FWD-TLH froze; the netted one shows how much of a harvest's credit
        # an investor with no other gains could actually use
        return {"after_tax_return": after, "spy_after_tax_return": spy_at,
                "after_tax_vs_spy": after - spy_at if spy_at is not None else None,
                "after_tax_return_netted": ret - pos["tax_due_netted"] / e0,
                "tax": {"due": round(pos["tax_due"], 2), "due_netted": round(pos["tax_due_netted"], 2),
                        "loss_carry": round(pos["loss_carry"], 2), "realized_st": round(pos["realized"]["ST"], 2),
                        "realized_lt": round(pos["realized"]["LT"] + pos["realized"]["COLL"], 2),
                        "unrealized": round(sum(pos["unrealized"].values()), 2),
                        "wash_disallowed": round(pos["wash_disallowed"], 2), "sales": pos["sales"],
                        "method": pos["method"]}}
    except Exception as e:  # noqa: BLE001 - a tax figure must never cost the forward record
        return {"after_tax_error": f"{type(e).__name__}: {e}"[:200]}


def _max_dd(x: pd.Series) -> float | None:
    x = x.dropna()
    return float((x / x.cummax() - 1).min()) if len(x) else None


def metrics(frame: pd.DataFrame) -> dict[str, Any]:
    eq, spy = frame["equity"].dropna(), frame["spy_close"].dropna()
    out: dict[str, Any] = {"days": max(len(eq) - 1, 0), "first": str(eq.index[0].date()) if len(eq) else None,
                           "last": str(eq.index[-1].date()) if len(eq) else None,
                           "equity": float(eq.iloc[-1]) if len(eq) else None}
    if len(eq) >= 2:
        out["return"] = float(eq.iloc[-1] / eq.iloc[0] - 1)
        out["max_drawdown"] = _max_dd(eq)
        r = eq.pct_change().dropna()
        out["vol_annualized"] = float(r.std(ddof=1) * math.sqrt(252)) if len(r) > 1 else None
        out["sharpe"] = (float(r.mean() / r.std(ddof=1) * math.sqrt(252))
                         if len(r) >= 20 and r.std(ddof=1) > 0 else None)
    if len(spy) >= 2:
        out["spy_return"] = float(spy.iloc[-1] / spy.iloc[0] - 1)
        out["spy_max_drawdown"] = _max_dd(spy)
    if out.get("return") is not None and out.get("spy_return") is not None:
        out["excess_vs_spy"] = out["return"] - out["spy_return"]
    return out


# ====================================================================== financing gap (FWD-0)
def financing_gap(fg: FinancingGapConfig, start: date, data, through: date) -> dict[str, Any]:
    """Daily gap of each leveraged fund vs its cost model, sessions after `start` through `through`:

        gap_t = r_fund − (m·r_u − (m − 1)·r_cash − fee·days/365)

    on total-return closes (the underlying ETF's and the cash ETF's own fees are inside their prices).
    A negative mean gap is extra drag: swap/futures financing over T-bills plus tracking error. The R7-1
    simulation assumes (m − 1) × `levered.SWAP_SPREAD`; `implied_spread` is the spread this record implies
    (−annualized gap / (m − 1); ignores m × the underlying ETF's own fee, so it slightly understates it).
    Information only: nothing here changes a strategy."""
    from alpha_bot.data.levered import FUNDS, SWAP_SPREAD, tracking_residuals

    by_fund = {f.symbol: (u, f) for u, f in FUNDS.items()}
    unknown = [x for x in fg.funds if x not in by_fund]
    if unknown:
        raise ValueError(f"financing_gap: no levered.FUNDS entry for {unknown}")
    out: dict[str, Any] = {"start": str(start), "through": str(through), "cash_symbol": fg.cash_symbol,
                           "assumed_spread": SWAP_SPREAD, "funds": {}, "waiting": None}
    if pd.Timestamp(start) >= pd.Timestamp(through):
        for sym in fg.funds:
            u, f = by_fund[sym]
            out["funds"][sym] = {"underlying": u, "multiple": f.multiple, "fee": f.fee, "days": 0}
        return {**out, "daily": pd.DataFrame()}
    need = sorted(set(fg.funds) | {by_fund[x][0] for x in fg.funds} | {fg.cash_symbol})
    bars = data.daily_bars(need, start, through, "all")
    T = pd.Timestamp(through)
    missing = [x for x in need if not _has_bar(bars, x, T)]
    if missing:
        out["waiting"] = {"session": str(through), "missing": missing}
    rows: list[pd.DataFrame] = []
    for sym in fg.funds:
        u, f = by_fund[sym]
        row: dict[str, Any] = {"underlying": u, "multiple": f.multiple, "fee": f.fee, "days": 0}
        out["funds"][sym] = row
        if any(x not in bars for x in (sym, u, fg.cash_symbol)):
            continue
        win = {x: bars[x]["close"].loc[pd.Timestamp(start):T] for x in (sym, u, fg.cash_symbol)}
        res = tracking_residuals(win[sym], win[u], win[fg.cash_symbol], f.multiple)
        if res.empty:
            continue
        accr = f.fee * res["days"] / 365
        res["model"] = res["model"] - accr
        res["gap"] = res["resid"] + accr
        yrs = float(res["days"].sum()) / 365
        ann = float(res["gap"].sum() / yrs)
        row.update(days=len(res), cum_gap=float(res["gap"].sum()), gap_per_year=ann,
                   implied_spread=-ann / (f.multiple - 1) if f.multiple > 1 else None,
                   spread_drift=-ann / (f.multiple - 1) - SWAP_SPREAD if f.multiple > 1 else None,
                   tracking_error=float(res["gap"].std(ddof=1) * math.sqrt(252)) if len(res) >= 2 else None)
        rows.append(pd.DataFrame({"fund": sym, "underlying": u, "multiple": f.multiple, "r_fund": res["r_f"],
                                  "r_model": res["model"], "gap": res["gap"]}, index=res.index))
    daily = pd.concat(rows).rename_axis("session").reset_index() if rows else pd.DataFrame()
    return {**out, "daily": daily}


def render_financing_gap(g: dict[str, Any]) -> str:
    L = ["# Leveraged-ETF financing gap (FWD-0, data check)", "",
         f"Each fund's daily return minus m × its underlying − (m − 1) × T-bill ({g['cash_symbol']}) − its fee, "
         f"on total-return closes, sessions after {g['start']} through {g['through']}. Negative = extra drag "
         f"(financing over T-bills + tracking). The R7-1 simulation assumes {g['assumed_spread']:.2%}/yr of "
         "financing over T-bills on the borrowed part. Information only.", ""]
    if g.get("waiting"):
        L += [f"Waiting for data on {g['waiting']['session']}: {', '.join(g['waiting']['missing'])}.", ""]
    L += ["| Fund | Tracks | Days | Gap so far | Gap per year | Implied spread | vs assumed | Tracking error |",
          "|---|---|---:|---:|---:|---:|---:|---:|"]
    for sym, r in g["funds"].items():
        L.append(f"| {sym} | {r['multiple']}× {r['underlying']} | {r.get('days') or 0} | {_pct(r.get('cum_gap'))} | "
                 f"{_pct(r.get('gap_per_year'))} | {_pct(r.get('implied_spread'))} | {_pct(r.get('spread_drift'))} | "
                 f"{_pct(r.get('tracking_error'))} |")
    L += ["", "_Annualized numbers from a few weeks are mostly price noise (closing premium/discount); read them "
              "after 6-12 months._"]
    return "\n".join(L) + "\n"


def run_financing_gap(vcfg: VirtualConfig, root: Path, data, calendar: pd.DatetimeIndex, through: date,
                      write: bool = True, force: bool = False, log=print) -> dict[str, Any] | None:
    fg = vcfg.financing_gap
    if fg is None:
        return None
    spath = root / "state" / "virtual" / "financing_gap.json"
    rdir = root / "reports" / "virtual" / "financing_gap"
    st = json.loads(spath.read_text()) if spath.exists() else {}
    if st.get("through") == str(through) and not st.get("waiting") and not force and (rdir / "latest.json").exists():
        log(f"[virtual] financing_gap: already through {through}")
        return {**json.loads((rdir / "latest.json").read_text()), "unchanged": True}
    start = (date.fromisoformat(st["start"]) if st.get("start")
             else resolve_start(fg.start, vcfg.start, calendar, through))
    g = financing_gap(fg, start, data, through)
    daily = g.pop("daily")
    log(f"[virtual] financing_gap: since {start}, through {through}: " + ", ".join(
        f"{k} {_pct(v.get('gap_per_year'))}/yr" for k, v in g["funds"].items()))
    if write:
        save_json(spath, {"start": str(start), "through": str(through), "waiting": g.get("waiting")})
        rdir.mkdir(parents=True, exist_ok=True)
        daily.to_csv(rdir / "daily.csv", index=False, float_format="%.8f")
        (rdir / "latest.md").write_text(render_financing_gap(g))
        save_json(rdir / "latest.json", g)
    else:
        log(render_financing_gap(g))
    return g


# ====================================================================== reports
def _pct(x) -> str:
    return "n/a" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:+.2%}"


def render_strategy(led: dict[str, Any], m: dict[str, Any]) -> str:
    L = [f"# Virtual forward test: {led['name']} (`{led['strategy']}`)", "",
         f"- Started at the close of **{led['start']}** with ${led['initial_equity']:,.0f} of virtual cash; "
         f"fills at the next open with {led['slippage_bps']:g} bps slippage; no broker account.",
         f"- Params: `{json.dumps(led['params'], sort_keys=True)}` · symbols {', '.join(led['symbols'])}"
         + (f" · signal inputs {', '.join(led['inputs'])}" if led.get("inputs") else ""),
         f"- Data through {led.get('through')}; last decision close {led.get('last_decision_date')}"]
    if led.get("waiting"):
        w = led["waiting"]
        L.append(f"- Waiting for data on {w['decision_date']}: {', '.join(w['missing'])} (catches up next run)")
    L += ["", "| | Strategy | SPY |", "|---|---:|---:|",
          f"| Return since start | {_pct(m.get('return'))} | {_pct(m.get('spy_return'))} |",
          f"| Worst drop from a high | {_pct(m.get('max_drawdown'))} | {_pct(m.get('spy_max_drawdown'))} |",
          f"| After tax, if sold at the last close | {_pct(m.get('after_tax_return'))} | "
          f"{_pct(m.get('spy_after_tax_return'))} |",
          f"| After tax, this book alone (losses netted, $3,000 a year) | {_pct(m.get('after_tax_return_netted'))} | |",
          f"| Volatility (annualized) | {_pct(m.get('vol_annualized'))} | |", "",
          f"Trading days simulated: {m.get('days', 0)}."]
    lt = led.get("last_target")
    if lt:
        L += ["", f"## Current target (decided {lt['decision_date']}, filled {lt['fill_date']})", "",
              "| Symbol | Weight |", "|---|---:|"]
        L += [f"| {s} | {w:.1%} |" for s, w in sorted(lt["weights"].items(), key=lambda kv: -kv[1])]
    trades = led.get("decisions", [])[-10:]
    if trades:
        L += ["", "## Recent trades", "", "| Decision | Fill | Reason | Weights |", "|---|---|---|---|"]
        for d in reversed(trades):
            ws = ", ".join(f"{s} {w:.0%}" for s, w in sorted(d["weights"].items(), key=lambda kv: -kv[1]))
            L.append(f"| {d['decision_date']} | {d['fill_date']} | {d['reason']} | {ws} |")
    return "\n".join(L) + "\n"


def leaderboard_rows(results: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for name, r in results.items():
        m = r.get("metrics") or {}
        rows.append({"name": name, "strategy": r.get("strategy"), "kind": r.get("kind", "strategy"),
                     "start": r.get("start"), "days": m.get("days"),
                     "return": m.get("return"), "spy_return": m.get("spy_return"),
                     "excess_vs_spy": m.get("excess_vs_spy"), "max_drawdown": m.get("max_drawdown"),
                     "after_tax_return": m.get("after_tax_return"),
                     "spy_after_tax_return": m.get("spy_after_tax_return"),
                     "after_tax_vs_spy": m.get("after_tax_vs_spy"),
                     "sharpe": m.get("sharpe"), "error": r.get("error"), "waiting": r.get("waiting")})
    return sorted(rows, key=lambda x: (x["return"] is None, -(x["return"] or 0.0)))


def render_leaderboard(rows: list[dict[str, Any]], skipped: dict[str, str]) -> str:
    L = ["# Virtual forward tests: leaderboard", "",
         "Strategies simulated on live prices without a broker account (fills at the next open, 5 bps)."]
    groups = [("", [r for r in rows if r.get("kind") != "benchmark"]),
              ("## Real-fund forward benchmarks (FWD-0, buy-and-hold, information only)",
               [r for r in rows if r.get("kind") == "benchmark"])]
    for title, rs in groups:
        if title and not rs:
            continue
        L += ["", *([title, ""] if title else []), "| # | Name | Since | Days | Return | SPY | vs SPY | Worst drop |",
              "|---:|---|---|---:|---:|---:|---:|---:|"]
        for i, r in enumerate(rs, 1):
            if r.get("error"):
                L.append(f"| {i} | {r['name']} | {r.get('start')} | | error | | | |")
                continue
            L.append(f"| {i} | {r['name']} | {r.get('start')} | {r.get('days') or 0} | {_pct(r.get('return'))} | "
                     f"{_pct(r.get('spy_return'))} | {_pct(r.get('excess_vs_spy'))} | {_pct(r.get('max_drawdown'))} |")
    if skipped:
        L += ["", "Not running yet:", ""] + [f"- `{k}`: {v}" for k, v in sorted(skipped.items())]
    return "\n".join(L) + "\n"


# ====================================================================== runner
def run_all(vcfg: VirtualConfig, root: Path, data, calendar: pd.DatetimeIndex, through: date,
            inputs: InputsProvider | None = None, only: list[str] | None = None, write: bool = True,
            force: bool = False, log=print) -> dict[str, dict[str, Any]]:
    root = Path(root)
    results: dict[str, dict[str, Any]] = {}
    for name, spec in vcfg.strategies.items():
        if only and name not in only:
            continue
        lpath = root / "state" / "virtual" / f"{name}.json"
        rdir = root / "reports" / "virtual" / name
        try:
            led = load_ledger(lpath, spec, vcfg, resolve_start(spec.start, vcfg.start, calendar, through))
            if led.get("through") == str(through) and not led.get("waiting") and not force and \
                    (rdir / "latest.json").exists():
                prev = json.loads((rdir / "latest.json").read_text())
                results[name] = {**prev, "unchanged": True}
                log(f"[virtual] {name}: already through {through}")
                continue
            new, res = update_ledger(spec, led, data, calendar, through, inputs)
            m = res["metrics"]
            summary = {"name": name, "strategy": spec.strategy, "kind": entry_kind(spec), "start": new["start"],
                       "through": new["through"],
                       "last_decision_date": new["last_decision_date"], "waiting": new.get("waiting"),
                       "last_target": new.get("last_target"), "trades": len(new["decisions"]), "metrics": m,
                       "generated_at": datetime.now(NY).isoformat(timespec="seconds")}
            results[name] = summary
            log(f"[virtual] {name}: through {new['through']}, {len(new['decisions'])} trades, "
                f"return {_pct(m.get('return'))} vs SPY {_pct(m.get('spy_return'))}"
                + (f", waiting {new['waiting']}" if new.get("waiting") else ""))
            if write:
                save_json(lpath, new)
                rdir.mkdir(parents=True, exist_ok=True)
                res["equity"].rename_axis("session").to_csv(rdir / "equity.csv", float_format="%.6f")
                (rdir / "latest.md").write_text(render_strategy(new, m))
                save_json(rdir / "latest.json", summary)
        except Exception as e:  # noqa: BLE001 - one strategy failing must not stop the others
            results[name] = {"name": name, "strategy": spec.strategy, "kind": entry_kind(spec),
                             "error": f"{type(e).__name__}: {e}",
                             "traceback": traceback.format_exc(limit=6)}
            log(f"[virtual] {name}: ERROR {type(e).__name__}: {e}")
    gap = None
    if vcfg.financing_gap is not None and (not only or "financing_gap" in only):
        try:
            gap = run_financing_gap(vcfg, root, data, calendar, through, write=write, force=force, log=log)
        except Exception as e:  # noqa: BLE001 - a data check must not stop the forward tests
            log(f"[virtual] financing_gap: ERROR {type(e).__name__}: {e}")
            gap = {"error": f"{type(e).__name__}: {e}"}
    if write and not only:
        rows = leaderboard_rows(results)
        save_json(root / "reports" / "virtual" / "leaderboard.json",
                  {"through": str(through), "rows": rows, "skipped": vcfg.skipped,
                   "start": str(vcfg.start), "financing_gap": gap})
        (root / "reports" / "virtual" / "leaderboard.md").write_text(render_leaderboard(rows, vcfg.skipped))
    return results


def last_completed_session(calendar: pd.DatetimeIndex, today: date) -> date:
    prior = calendar[calendar < pd.Timestamp(today)]
    if not len(prior):
        raise RuntimeError("no completed session in the calendar")
    return prior[-1].date()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--all", action="store_true", help="update every virtual strategy in the config")
    p.add_argument("--only", default=None, help="comma-separated subset (no leaderboard is written)")
    p.add_argument("--root", default=".", help="checkout of paper-reports (state/virtual, reports/virtual)")
    p.add_argument("--slots-file", default=None)
    p.add_argument("--through", default=None, help="last session to process (default: last completed)")
    p.add_argument("--force", action="store_true", help="recompute even if already up to date")
    p.add_argument("--dry-run", action="store_true", help="compute and print; write nothing")
    p.add_argument("--cache-dir", default="data/cache/live")
    a = p.parse_args(argv)
    if not a.all and not a.only:
        p.error("pass --all or --only NAME")
    import dotenv

    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    dotenv.load_dotenv()
    from alpha_bot.config import load_settings
    from alpha_bot.data.live import AlpacaLiveData
    from alpha_bot.execution.alpaca_broker import AlpacaBroker
    from alpha_bot.execution.slots import load_slots

    vcfg = load_slots(a.slots_file).virtual
    if vcfg is None or not vcfg.strategies:
        print("[virtual] no virtual strategies configured")
        return 0
    settings = load_settings(key_env=vcfg.data_key_env, secret_env=vcfg.data_secret_env)
    broker = AlpacaBroker(settings)                       # calendar only (read-only)
    data = AlpacaLiveData(settings, cache_dir=a.cache_dir, broker=broker, log=None)
    today = datetime.now(NY).date()
    lb = max([s.lookback for s in vcfg.strategies.values()] + [320])
    cal_start = min(vcfg.start, today) - timedelta(days=int(lb * 1.5) + 30)
    cal = pd.DatetimeIndex(sorted(pd.Timestamp(s.date) for s in broker.get_calendar(cal_start,
                                                                                     today + timedelta(days=45))))
    through = date.fromisoformat(a.through) if a.through else last_completed_session(cal, today)
    only = [s.strip() for s in a.only.split(",")] if a.only else None
    res = run_all(vcfg, Path(a.root), data, cal, through, inputs=fred_vix, only=only, write=not a.dry_run,
                  force=a.force)
    if a.dry_run:
        print(render_leaderboard(leaderboard_rows(res), vcfg.skipped))
        for r in res.values():
            if r.get("last_target"):
                print(f"[virtual] {r['name']} target: {r['last_target']}")
    return 1 if any(r.get("error") for r in res.values()) else 0


if __name__ == "__main__":
    sys.exit(main())

