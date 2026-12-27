"""Small-account fidelity check: how closely can a $500-$1,000 live account hold a book's target weights?

Pure, offline, no network. It runs the ENGINE's own planner (`execution/rebalance.plan_rebalance`, default
`RebalanceConfig`: $25 minimum trade, $1 minimum fractional leg (Alpaca's), 0.2% drift band, 1% cash buffer, OPG
whole-share leg + fractional `day` remainder) on a paper slot's real record: the target weights and sizing prices
its daily engine reports wrote (``reports/<slot>/YYYY-MM-DD.json`` on paper-reports). Fractionability is Alpaca's
per-asset flag, as the engine passes it (``{s: asset.fractionable}``): the "fractional" variant uses the flags the
read-only liquidity probe recorded (``reports/live_readiness/liquidity_probe.json``: every ETF of the unlevered books
is fractionable), the "whole" variant is the engine's ``opg_whole`` style (whole shares only: what the account would
do if Alpaca refused fractional orders).

Two measurements per capital and variant:

- **Entry** (day 0 of the live account, from 100% cash, at the latest targets): per symbol the held weight minus the
  effective target (after the 1% cash buffer), cash left, and the legs the planner drops: whole trades under the
  $25 minimum and fractional remainders under Alpaca's $1 minimum. Fills at the sizing price; the never-borrow clip
  splits the buys between the morning and the post-open pass but not their size (GO_LIVE Part D.4), so it is not
  modeled here.
- **Path** (the slot's whole record, trading only on the days its engine traded: bootstrap / rebalance / repair):
  each session, the distance between the small account's weights and the SAME planner's weights at $1,000,000
  (``REF_CAPITAL``, where every minimum is irrelevant): half the sum of |w_small − w_ref| over symbols + cash
  (0 = holds exactly what a large account holds). Drift between rebalances moves both alike, so this isolates what
  the small size costs. The distance to the target itself (market drift included) is reported too
  (``path_target_mean`` / ``_max``), not judged: a first draft judged it and failed every size on drift alone
  (2026-12-27, replaced before any verdict was used).

Verdict, pre-set 2026-12-27 before any number was computed (a book fails if ANY holds):
entry max per-symbol |error| > 1.0 pp; entry cash > 2.0%; a target of ≥ 1% weight left unheld at entry;
path mean distance from the $1M account > 1.5 pp; its max > 3.0 pp.
docs/GO_LIVE_PLAN.md row T4g uses the verdict at $1,000.
"""
from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from alpha_bot.core.types import Side
from alpha_bot.execution.rebalance import RebalanceConfig, plan_rebalance, scaled_min_notional

ENTRY_MAX_ERR = 0.010
ENTRY_MAX_CASH = 0.020
UNHELD_MIN_WEIGHT = 0.010
PATH_MEAN_MAX = 0.015
PATH_MAX_MAX = 0.030
REF_CAPITAL = 1_000_000.0
TRADE_REASONS = ("bootstrap", "rebalance_day", "repair")
RESULTS_PATH = "reports/live_readiness/small_account_fidelity.json"


@dataclass(frozen=True)
class Snapshot:
    """One engine report: the session, its targets (effective, {} = no trade that day) and sizing prices."""
    day: str
    targets: dict[str, float]
    prices: dict[str, float]
    trades: bool


@dataclass
class Entry:
    capital: float
    variant: str
    rows: list[dict[str, Any]]
    cash: float
    cash_weight: float
    max_abs_err: float
    unheld: list[str]
    below_min_trade: list[str]
    below_min_fractional: list[str]
    orders: int


@dataclass
class Fidelity:
    strategy: str
    capital: float
    variant: str
    entry: Entry
    path_sessions: int
    path_mean: float
    path_max: float
    path_skipped_trades: int
    path_target_mean: float
    path_target_max: float
    verdict: str
    reasons: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def snapshots_from_reports(reports: list[dict[str, Any]]) -> list[Snapshot]:
    """Engine execute reports (sorted by day) → snapshots. Prices: positions' marks, then the orders' est prices."""
    out = []
    for r in reports:
        if r.get("mode") != "execute" or r.get("status") not in ("ok", None):
            continue
        prices = {s: float(p["price"]) for s, p in (r.get("positions") or {}).items()
                  if isinstance(p, dict) and _good(p.get("price"))}
        for o in r.get("orders") or []:
            if _good(o.get("est_price")):
                prices.setdefault(o["symbol"], float(o["est_price"]))
        targets = {s: float(w) for s, w in ((r.get("plan") or {}).get("effective_targets") or {}).items()}
        trades = r.get("trade_reason") in TRADE_REASONS and bool(targets)
        day = str(r.get("fill_date") or r.get("decision_date") or "")
        out.append(Snapshot(day, targets, prices, trades))
    return out


def _good(x: Any) -> bool:
    return isinstance(x, int | float) and not isinstance(x, bool) and math.isfinite(x) and x > 0


def _cfg(variant: str, min_notional: float | None = None, capital: float | None = None) -> RebalanceConfig:
    """The LIVE engine's RebalanceConfig at `capital`: the default, with the minimum trade scaled to the account
    (`rebalance.scaled_min_notional`, as `LiveModeEngine._rebalance_config` does). `min_notional` = a labeled what-if
    (never the verdict file)."""
    cfg = RebalanceConfig(order_style="opg_whole" if variant == "whole" else "opg")
    mn = min_notional if min_notional is not None else scaled_min_notional(capital, cfg.min_notional)
    return RebalanceConfig(order_style=cfg.order_style, min_notional=mn)


def _apply(plan, positions: dict[str, float], cash: float) -> float:
    for o in plan.orders:
        q = o.qty if o.side is Side.BUY else -o.qty
        positions[o.symbol] = positions.get(o.symbol, 0.0) + q
        cash -= q * o.est_price
    return cash


def _weights(positions: dict[str, float], cash: float, prices: dict[str, float]) -> dict[str, float]:
    """Weights incl. ``"$cash"``."""
    eq = cash + sum(q * prices[s] for s, q in positions.items() if s in prices)
    if eq <= 0:
        return {"$cash": 1.0}
    w = {s: q * prices[s] / eq for s, q in positions.items() if s in prices and abs(q) > 1e-12}
    w["$cash"] = cash / eq
    return w


def _dist(a: dict[str, float], b: dict[str, float]) -> float:
    return 0.5 * sum(abs(a.get(s, 0.0) - b.get(s, 0.0)) for s in set(a) | set(b))


class _Book:
    def __init__(self, capital: float) -> None:
        self.positions: dict[str, float] = {}
        self.cash = capital
        self.skipped = 0

    def trade(self, targets, marks, fractionable, cfg) -> None:
        px = {k: marks[k] for k in set(targets) | set(self.positions) if k in marks}
        eq = self.cash + sum(q * px[k] for k, q in self.positions.items() if k in px)
        plan = plan_rebalance(targets, self.positions, px, eq, self.cash, fractionable=fractionable, cfg=cfg)
        self.skipped += sum(1 for k in plan.skipped if "min notional" in k.reason)
        self.cash = _apply(plan, self.positions, self.cash)


def entry_check(targets: dict[str, float], prices: dict[str, float], capital: float,
                fractionable: dict[str, bool], variant: str,
                min_notional: float | None = None) -> tuple[Entry, dict[str, float], float]:
    """Day 0 from cash. Returns (Entry, positions, cash)."""
    cfg = _cfg(variant, min_notional, capital)
    plan = plan_rebalance(targets, {}, prices, capital, capital, fractionable=fractionable, cfg=cfg)
    positions: dict[str, float] = {}
    cash = _apply(plan, positions, capital)
    rows = []
    for s in sorted(set(targets) | set(positions)):
        held = positions.get(s, 0.0) * prices[s] / capital
        rows.append({"symbol": s, "target": round(targets.get(s, 0.0), 6), "held": round(held, 6),
                     "error_pp": round(100 * (held - targets.get(s, 0.0)), 3),
                     "dollars": round(positions.get(s, 0.0) * prices[s], 2)})
    below_trade = [k.symbol for k in plan.skipped if "min notional" in k.reason or "rounds to zero" in k.reason]
    below_frac = [n.split(":")[0] for n in plan.notes if "below $" in n]
    unheld = [s for s, w in targets.items() if w >= UNHELD_MIN_WEIGHT and positions.get(s, 0.0) <= 0]
    max_err = max((abs(r["error_pp"]) / 100 for r in rows), default=0.0)
    e = Entry(capital, variant, rows, round(cash, 2), round(cash / capital, 6), round(max_err, 6), unheld,
              below_trade, below_frac, len(plan.orders))
    return e, positions, cash


def run_fidelity(strategy: str, snaps: list[Snapshot], capital: float, fractionable: dict[str, bool],
                 variant: str = "fractional", min_notional: float | None = None) -> Fidelity:
    """Entry at the latest targets + the path over the whole record (module doc)."""
    trade_days = [s for s in snaps if s.trades]
    if not trade_days:
        raise ValueError("no trading session in the record")
    last = trade_days[-1]
    entry, _, _ = entry_check(last.targets, last.prices, capital, fractionable, variant, min_notional)

    cfg = _cfg(variant, min_notional, capital)
    small, ref = _Book(capital), _Book(REF_CAPITAL)
    targets: dict[str, float] = {}
    marks: dict[str, float] = {}
    dists, tdists = [], []
    for s in snaps:
        marks.update(s.prices)
        if s.trades:
            targets = s.targets
            small.trade(targets, marks, fractionable, cfg)
            ref.trade(targets, marks, fractionable, _cfg("fractional"))
        if targets:
            w = _weights(small.positions, small.cash, marks)
            dists.append(_dist(w, _weights(ref.positions, ref.cash, marks)))
            tdists.append(_dist(w, {**targets, "$cash": max(1.0 - sum(targets.values()), 0.0)}))
    mean, mx = (sum(dists) / len(dists), max(dists)) if dists else (0.0, 0.0)
    skipped = small.skipped
    reasons = []
    if entry.max_abs_err > ENTRY_MAX_ERR:
        reasons.append(f"entry max weight error {100 * entry.max_abs_err:.2f} pp > {100 * ENTRY_MAX_ERR:.1f}")
    if entry.cash_weight > ENTRY_MAX_CASH:
        reasons.append(f"entry cash {100 * entry.cash_weight:.2f}% > {100 * ENTRY_MAX_CASH:.1f}%")
    if entry.unheld:
        reasons.append(f"targets left unheld at entry: {entry.unheld}")
    if mean > PATH_MEAN_MAX:
        reasons.append(f"path mean distance from a $1M account {100 * mean:.2f} pp > {100 * PATH_MEAN_MAX:.1f}")
    if mx > PATH_MAX_MAX:
        reasons.append(f"path max distance from a $1M account {100 * mx:.2f} pp > {100 * PATH_MAX_MAX:.1f}")
    tmean, tmax = (sum(tdists) / len(tdists), max(tdists)) if tdists else (0.0, 0.0)
    return Fidelity(strategy, capital, variant, entry, len(dists), round(mean, 6), round(mx, 6), skipped,
                    round(tmean, 6), round(tmax, 6), "PASS" if not reasons else "FAIL", reasons)


def verdict_at(rows: list[dict[str, Any]], strategy: str, capital: float, variant: str) -> bool | None:
    """True PASS / False FAIL / None not computed, from the results file's rows."""
    r = next((x for x in rows if x.get("strategy") == strategy and x.get("variant") == variant
              and math.isclose(float(x.get("capital") or 0), capital, abs_tol=0.005)), None)
    return None if r is None else r.get("verdict") == "PASS"


def load_rows(repo: Path | str) -> list[dict[str, Any]]:
    try:
        return json.loads((Path(repo) / RESULTS_PATH).read_text()).get("rows") or []
    except (OSError, ValueError, AttributeError):
        return []


def render(results: list[Fidelity]) -> str:
    L = ["| capital | variant | max \\|weight error\\| (pp) | cash left | legs < min trade (0.5% of capital, $1-$25) | "
         "fractional legs < $1 | unheld targets | vs $1M account: mean / max (pp) | trades skipped (< min trade) | "
         "vs target incl. drift: mean / max (pp) | verdict |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for f in results:
        e = f.entry
        L.append(f"| ${f.capital:,.0f} | {f.variant} | {100 * e.max_abs_err:.2f} | ${e.cash:,.2f} "
                 f"({100 * e.cash_weight:.1f}%) | {', '.join(e.below_min_trade) or '-'} | "
                 f"{', '.join(e.below_min_fractional) or '-'} | {', '.join(e.unheld) or '-'} | "
                 f"{100 * f.path_mean:.2f} / {100 * f.path_max:.2f} | {f.path_skipped_trades} | "
                 f"{100 * f.path_target_mean:.2f} / {100 * f.path_target_max:.2f} | {f.verdict} |")
    return "\n".join(L)
