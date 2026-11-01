"""Virtual forward tests: strategies without a broker account, simulated on live data.

    python -m alpha_bot.execution.virtual --all [--root <paper-reports>] [--only NAME] [--dry-run]

For each strategy under ``virtual:`` in ``config/paper_slots.yml``:

1. Decisions: for every session t from the ledger's start that hasn't been processed yet, the
   strategy's target weights at the close of t are computed with **the paper engine's own
   adapters** (`live.load_live_strategy` → `SignalAdapter.decide` / `BarAdapter.decide`) on the last
   `lookback` sessions of bars ending at t, then `RiskManager` caps as in the engine. A trade is
   recorded on the first decision (bootstrap) and on the strategy's decision days; otherwise the
   portfolio holds. A day is only processed once every symbol and input has a bar dated t; if one
   is missing the runner stops there and catches up on the next run. Decisions are appended and
   never rewritten, so the ledger is a true forward record.
2. Equity: `shadow.simulate_equity` (the paper shadow test's simulator) replays the recorded trades
   from `initial_equity` in cash: fills at the next session's **open** with `slippage_bps` (≥ 5)
   against us, fractional shares, the engine's band / min notional / cash buffer, marked at the
   close. Prices are total-return adjusted (a virtual account would receive dividends), and SPY is
   measured on the same basis.
3. Files: ``state/virtual/<name>.json`` (ledger), ``reports/virtual/<name>/{latest.md,latest.json,
   equity.csv}``, and ``reports/virtual/leaderboard.{md,json}``.

These are forward out-of-sample tests: nothing before the configured start is simulated, and
nothing here feeds research selection. Strategy logic is untouched.
"""
from __future__ import annotations

import argparse
import copy
import json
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

from alpha_bot.execution.live import LiveConfig, load_live_strategy
from alpha_bot.execution.rebalance import RebalanceConfig
from alpha_bot.execution.shadow import simulate_equity
from alpha_bot.execution.slots import VirtualConfig, VirtualSpec
from alpha_bot.risk.manager import RiskLimits, RiskManager

NY = ZoneInfo("America/New_York")
LEDGER_VERSION = 1
BENCHMARK = "SPY"
InputsProvider = Callable[[str, date, date], pd.DataFrame]


# ====================================================================== inputs
def fred_vix(name: str, start: date, end: date) -> pd.DataFrame:
    """VIX close from FRED VIXCLS as an OHLCV frame (signal only, never traded)."""
    if name != "VIX":
        raise KeyError(f"no provider for input {name!r}")
    from alpha_bot.data.longhist import VIX_SERIES, Downloader, vix_frame

    s = Downloader(pause=0.0).fred(VIX_SERIES)
    return vix_frame(s, pd.Timestamp(end)).loc[pd.Timestamp(start):]


# ====================================================================== ledger
def new_ledger(spec: VirtualSpec, vcfg: VirtualConfig, start: date) -> dict[str, Any]:
    return {"version": LEDGER_VERSION, "name": spec.name, "strategy": spec.strategy, "params": spec.params,
            "symbols": spec.symbols, "inputs": spec.inputs, "lookback": spec.lookback, "start": str(start),
            "initial_equity": vcfg.initial_equity, "slippage_bps": vcfg.slippage_bps, "decisions": [],
            "last_decision_date": None, "last_target": None, "through": None, "waiting": None}


def load_ledger(path: Path, spec: VirtualSpec, vcfg: VirtualConfig) -> dict[str, Any]:
    if not path.exists():
        return new_ledger(spec, vcfg, vcfg.start)
    led = json.loads(path.read_text())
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
    strat = load_live_strategy(spec.strategy, spec.params, cfg)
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
        if missing:
            led["waiting"] = {"decision_date": str(t.date()), "missing": missing}
            break
        win_start = cal[cal <= t][-lookback:].min()
        window = {s: df.loc[win_start:t] for s, df in bars.items()}
        dec = strat.decide(window, symbols, t, cal, BENCHMARK)
        later = cal[cal > t]
        if not len(later):
            led["waiting"] = {"decision_date": str(t.date()), "missing": ["calendar after this session"]}
            break
        weights = rm.apply({s: w for s, w in dec.weights.items() if s not in spec.inputs})
        reason = "bootstrap" if not led["decisions"] else "rebalance_day" if dec.is_decision_day else None
        if reason:
            led["decisions"].append({"decision_date": str(t.date()), "fill_date": str(later[0].date()),
                                     "weights": weights, "trade": True, "reason": reason})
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
    eq = simulate_equity(st, decs, bars, sess, rcfg, float(led["slippage_bps"])) if len(sess) else pd.Series(
        dtype=float)
    spy = bars[BENCHMARK]["close"].reindex(eq.index).ffill() if BENCHMARK in bars else pd.Series(dtype=float)
    frame = pd.DataFrame({"equity": eq, "spy_close": spy})
    return {"equity": frame, "metrics": metrics(frame)}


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
        rows.append({"name": name, "strategy": r.get("strategy"), "start": r.get("start"), "days": m.get("days"),
                     "return": m.get("return"), "spy_return": m.get("spy_return"),
                     "excess_vs_spy": m.get("excess_vs_spy"), "max_drawdown": m.get("max_drawdown"),
                     "sharpe": m.get("sharpe"), "error": r.get("error"), "waiting": r.get("waiting")})
    return sorted(rows, key=lambda x: (x["return"] is None, -(x["return"] or 0.0)))


def render_leaderboard(rows: list[dict[str, Any]], skipped: dict[str, str]) -> str:
    L = ["# Virtual forward tests: leaderboard", "",
         "Strategies simulated on live prices without a broker account (fills at the next open, 5 bps).",
         "", "| # | Strategy | Since | Days | Return | SPY | vs SPY | Worst drop |",
         "|---:|---|---|---:|---:|---:|---:|---:|"]
    for i, r in enumerate(rows, 1):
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
            led = load_ledger(lpath, spec, vcfg)
            if led.get("through") == str(through) and not led.get("waiting") and not force and \
                    (rdir / "latest.json").exists():
                prev = json.loads((rdir / "latest.json").read_text())
                results[name] = {**prev, "unchanged": True}
                log(f"[virtual] {name}: already through {through}")
                continue
            new, res = update_ledger(spec, led, data, calendar, through, inputs)
            m = res["metrics"]
            summary = {"name": name, "strategy": spec.strategy, "start": new["start"], "through": new["through"],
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
            results[name] = {"name": name, "strategy": spec.strategy, "error": f"{type(e).__name__}: {e}",
                             "traceback": traceback.format_exc(limit=6)}
            log(f"[virtual] {name}: ERROR {type(e).__name__}: {e}")
    if write and not only:
        rows = leaderboard_rows(results)
        save_json(root / "reports" / "virtual" / "leaderboard.json",
                  {"through": str(through), "rows": rows, "skipped": vcfg.skipped,
                   "start": str(vcfg.start)})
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

