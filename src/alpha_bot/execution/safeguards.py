"""Automated bug protection for unattended trading (CLAUDE.md §4). No loss-based pauses.

Every check returns `Check` records; the engine decides what to do from their `action`:

- ``freeze``: that one symbol is not traded this run. Its position (if any) is left as it is and the
  rest of the portfolio trades normally. Weights are *not* renormalized.
- ``abort``: no orders this run. The run isn't marked complete, so the next scheduled run (the
  second cron entry, or tomorrow) retries automatically.
- ``halt``: reconciliation failed. No orders, an alert is written, and the next run retries.

Thresholds (defaults in `SafeguardConfig`):

Data integrity (`check_data`)
- benchmark (SPY) bars missing, stale, or with an implausible move → **abort** (feed-level problem);
- a target/held symbol with no bars, a latest bar older than the last completed session (stale),
  or a non-positive/NaN close → **freeze**;
- |1-day move| > 40% (adjusted closes, last 5 sessions) with no split/spin-off/merger in Alpaca's
  corporate-actions feed → **freeze**. Real crashes happen. Freezing just stops us trading on a
  price we can't verify;
- frozen symbols carrying > 20% of target weight → **abort** (too much is broken to trade). Known corporate-action
  freezes (a split ex-date today, a dead held position: execution/corpactions.py) don't count toward it.

Pre-trade validation (`validate_weights`, `check_orders`)
- any non-finite or negative weight, a stock above 10% (ETFs 100%), or gross > 1 → **abort**.
  A strategy emitting such weights has a bug. Clamping would trade something the backtest never
  saw;
- turnover above the limit → **abort**. The limit is `max_turnover` if set, else
  max(25%, 1.5 × the strategy's own largest per-rebalance turnover in the lookback window, measured from the
  price-drifted previous book as the plan is: `drifted_turnover_history`, 2026-12-01),
  never above 205%. A first entry from cash (bootstrap) or a kill-switch flatten is allowed up to
  its gross + 5%; a strategy switch (a first entry out of the book another strategy's state in the slot
  accounts for: execution/live.py `previous_strategy_holdings`) up to the held gross + the new gross + 5%;
- one exception (`catch_up_limit`, 2026-12-29): when an earlier decision never traded because its morning failed, one
  trade has to cover two or more decisions. It is allowed the smaller of what the strategy's own recorded path needs
  and the sum of those decisions' own turnovers, + 5%, still never above 205%. Paper only: the live account waits
  for a person;
- more than 300 orders, a single buy above the symbol cap + 5% of equity, a sell above the shares
  held, or buys above cash + sells → **abort**.
- sector concentration (`check_sector_concentration`, stock books with SIC codes from the live inputs): more than
  40% of target weight in one SIC 2-digit group → a failed check with action ``none`` (**log only**, never blocks
  or changes an order). Decided 2026-11-18 (ISSUES.md Done): the stock slots are forward tests of pre-registered
  strategies backtested without a sector cap, so a blocking cap would stop or change what is measured; SIC 73
  already carries 21-36% of today's stock books. A real-money cap belongs in the go-live risk policy.

Reconciliation (`reconcile_positions`)
- broker positions vs. the engine's expected positions (last baseline + recorded fills), with a
  tolerance of 1e-6 shares + 0.01% → **halt** on mismatch. A ratio that is a clean split ratio
  (2:1, 1:10, …) is accepted as a split. If the *same* mismatch persists for 3 consecutive runs,
  the broker is taken as the source of truth (re-baseline) with an alert. Transient issues clear
  on their own, and a stable difference is an external event (corporate action, manual trade).

Idempotency (`client_order_id`)
- one deterministic id per (fill date, slot, strategy, symbol, side, leg). The broker refuses
  duplicates, and the engine skips ids already present at the broker, so a re-run never
  double-trades.
"""
from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from datetime import date

import numpy as np
import pandas as pd

from alpha_bot.core.types import Side
from alpha_bot.execution.rebalance import RebalancePlan

ETF_NAME = re.compile(r"\bETF\b|\bETN\b|\bETP\b|\bFund\b|iShares|SPDR|ProShares|Direxion|Invesco|Vanguard|"
                      r"WisdomTree|Schwab .*Index|\bTrust\b.*\bSeries\b|Select Sector", re.IGNORECASE)
CLEAN_SPLITS = sorted({*(float(x) for x in (1.5, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50)),
                       *(1 / x for x in (1.5, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 25, 30, 40, 50))})


@dataclass(frozen=True)
class SafeguardConfig:
    benchmark: str = "SPY"
    implausible_move: float = 0.40
    move_check_sessions: int = 5
    max_frozen_weight: float = 0.20
    max_stock_weight: float = 0.10
    max_etf_weight: float = 1.0
    max_gross: float = 1.0
    weight_tol: float = 1e-6
    turnover_floor: float = 0.25
    turnover_multiplier: float = 1.5
    turnover_hard_cap: float = 2.05
    max_turnover: float | None = None
    catch_up_margin: float | None = 0.05    # turnover room above the strategy's own path when a decision never traded
    #                                         (`catch_up_limit`); None: never raise the limit (the live account)
    max_orders: int = 300
    max_sector_weight: float = 0.40     # one SIC 2-digit group, log only (check_sector_concentration)
    qty_abs_tol: float = 1e-6
    qty_rel_tol: float = 1e-4
    rebaseline_after: int | None = 3    # None: never re-baseline automatically (the live account, audit M1)
    split_needs_feed: bool = False      # True: a clean split ratio alone is no proof (live, audit M1): feed only


@dataclass(frozen=True)
class Check:
    name: str
    ok: bool
    action: str = "none"        # none | freeze | abort | halt
    detail: str = ""
    symbol: str | None = None

    def as_dict(self) -> dict:
        return {"name": self.name, "ok": self.ok, "action": self.action, "detail": self.detail,
                "symbol": self.symbol}


@dataclass
class CheckSet:
    checks: list[Check] = field(default_factory=list)

    def add(self, c: Check) -> Check:
        self.checks.append(c)
        return c

    def extend(self, cs: Iterable[Check]) -> None:
        self.checks.extend(cs)

    @property
    def frozen(self) -> set[str]:
        return {c.symbol for c in self.checks if c.action == "freeze" and c.symbol}

    @property
    def aborted(self) -> bool:
        return any(c.action in ("abort", "halt") for c in self.checks)

    @property
    def failures(self) -> list[Check]:
        return [c for c in self.checks if not c.ok]


def is_etf(name: str) -> bool:
    return bool(name and ETF_NAME.search(name))


# ------------------------------------------------------------------ data integrity
def check_data(bars: dict[str, pd.DataFrame], symbols: Iterable[str], last_session: date,
               cfg: SafeguardConfig | None = None,
               corporate_actions: Callable[[list[str], date, date], set[str]] | None = None) -> list[Check]:
    """Integrity checks for adjusted daily `bars` (session-date index) through `last_session`."""
    cfg = cfg or SafeguardConfig()
    t = pd.Timestamp(last_session)
    out: list[Check] = []
    suspects: dict[str, tuple[pd.Timestamp, float]] = {}
    syms = sorted(set(symbols) | {cfg.benchmark})
    for s in syms:
        bench = s == cfg.benchmark
        fail = "abort" if bench else "freeze"
        df = bars.get(s)
        if df is None or df.empty:
            out.append(Check("missing_bars", False, fail, "no bars returned", s))
            continue
        last = pd.Timestamp(df.index.max())
        if last < t:
            out.append(Check("stale_data", False, fail, f"latest bar {last.date()} < last session {t.date()}", s))
            continue
        c = df["close"].loc[:t]
        px = c.iloc[-1] if len(c) else float("nan")
        if not (isinstance(px, int | float) and math.isfinite(px) and px > 0):
            out.append(Check("bad_price", False, fail, f"close on {t.date()} = {px}", s))
            continue
        rets = c.pct_change(fill_method=None).iloc[-cfg.move_check_sessions:]
        big = rets[rets.abs() > cfg.implausible_move]
        if len(big):
            suspects[s] = (pd.Timestamp(big.index[-1]), float(big.iloc[-1]))
    if suspects:
        explained: set[str] = set()
        start = min(d for d, _ in suspects.values()) - pd.Timedelta(days=7)
        if corporate_actions is not None:
            try:
                explained = corporate_actions(sorted(suspects), start.date(), t.date())
            except Exception as e:  # noqa: BLE001 - unexplained when the lookup fails
                out.append(Check("corporate_action_lookup", False, "none", f"lookup failed: {e}"))
        for s, (d, r) in suspects.items():
            if s in explained:
                out.append(Check("implausible_move", True, "none",
                                 f"{r:+.1%} on {d.date()} explained by a corporate action", s))
            else:
                act = "abort" if s == cfg.benchmark else "freeze"
                out.append(Check("implausible_move", False, act,
                                 f"{r:+.1%} on {d.date()} > ±{cfg.implausible_move:.0%} with no corporate action", s))
    if not any(c.symbol == cfg.benchmark and not c.ok for c in out):
        out.append(Check("benchmark_data", True, detail=f"{cfg.benchmark} current through {t.date()}"))
    return out


def check_frozen_weight(targets: dict[str, float], frozen: set[str], cfg: SafeguardConfig | None = None) -> Check:
    cfg = cfg or SafeguardConfig()
    w = sum(abs(targets.get(s, 0.0)) for s in frozen)
    if w > cfg.max_frozen_weight:
        return Check("frozen_weight", False, "abort",
                     f"frozen symbols carry {w:.1%} of target weight > {cfg.max_frozen_weight:.0%}: {sorted(frozen)}")
    return Check("frozen_weight", True, detail=f"{len(frozen)} frozen, {w:.1%} of target weight")


# ------------------------------------------------------------------ pre-trade validation
def validate_weights(targets: dict[str, object], etfs: set[str], cfg: SafeguardConfig | None = None) -> list[Check]:
    cfg = cfg or SafeguardConfig()
    out: list[Check] = []
    finite: dict[str, float] = {}
    for s, w in targets.items():
        if not isinstance(w, int | float) or isinstance(w, bool) or not math.isfinite(w):
            out.append(Check("weight_finite", False, "abort", f"weight {w!r}", s))
            continue
        finite[s] = float(w)
        if w < -cfg.weight_tol:
            out.append(Check("no_shorts", False, "abort", f"negative weight {w:.4f}", s))
        cap = cfg.max_etf_weight if s in etfs else cfg.max_stock_weight
        if w > cap + cfg.weight_tol:
            out.append(Check("position_cap", False, "abort",
                             f"weight {w:.4f} > cap {cap:.2f} ({'ETF' if s in etfs else 'stock'})", s))
    gross = sum(abs(w) for w in finite.values())
    if gross > cfg.max_gross + cfg.weight_tol:
        out.append(Check("gross_exposure", False, "abort", f"gross {gross:.4f} > {cfg.max_gross:.2f}"))
    if not out:
        out.append(Check("weights_valid", True, detail=f"{len(finite)} names, gross {gross:.4f}"))
    return out


def sic2(code: object) -> str | None:
    """SIC 2-digit major group ("73" for 7372), or None for a missing / non-numeric code."""
    try:
        c = int(code)  # type: ignore[call-overload]
    except (TypeError, ValueError, OverflowError):
        return None
    return f"{c:04d}"[:2] if 0 < c < 10000 else None


def check_sector_concentration(targets: dict[str, float], sic_of: dict[str, object] | None,
                               cfg: SafeguardConfig | None = None) -> Check | None:
    """LOG-only concentration check: the largest SIC 2-digit group's share of target weight. None when there are
    no SIC codes (ETF books). Never aborts: see the module docstring."""
    cfg = cfg or SafeguardConfig()
    if not sic_of or not targets:
        return None
    groups: dict[str, float] = {}
    names: dict[str, int] = {}
    unknown = 0.0
    for s, w in targets.items():
        g = sic2(sic_of.get(s))
        if g is None:
            unknown += abs(w)
            continue
        groups[g] = groups.get(g, 0.0) + abs(w)
        names[g] = names.get(g, 0) + 1
    if not groups:
        return None
    top = max(sorted(groups), key=lambda g: groups[g])
    w = groups[top]
    detail = (f"SIC {top}: {w:.1%} of target weight ({names[top]} names), threshold {cfg.max_sector_weight:.0%}, "
              f"log only; {unknown:.1%} without a SIC code")
    return Check("sector_concentration", w <= cfg.max_sector_weight + cfg.weight_tol, "none", detail)


def target_turnover_history(decision_rows: pd.DataFrame) -> pd.Series:
    """Two-sided target turnover Σ|w_t − w_{t−1}| between consecutive decision rows."""
    if decision_rows is None or len(decision_rows) < 2:
        return pd.Series(dtype=float)
    w = decision_rows.fillna(0.0)
    return w.diff().abs().sum(axis=1).iloc[1:]


def drifted_turnover_history(decision_rows: pd.DataFrame, close: pd.DataFrame | None) -> pd.Series:
    """Two-sided turnover Σ|w_t − drift(w_{t−1})| between consecutive decision rows, where drift(w) is the previous
    target after the prices moved until t (the weight not invested, cash, keeps its value). This is what a live
    rebalance plan trades (targets vs the drifted holdings), so the turnover guard compares like with like. Without
    prices (``close`` None / empty) it is :func:`target_turnover_history`. A symbol with no price at either date is
    held flat."""
    if decision_rows is None or len(decision_rows) < 2:
        return pd.Series(dtype=float)
    w = decision_rows.fillna(0.0).astype(float)
    if close is None or close.empty:
        return target_turnover_history(w)
    px = close.reindex(columns=w.columns).sort_index().ffill()
    px = px.reindex(px.index.union(w.index)).ffill().reindex(w.index)
    out = []
    for i in range(1, len(w)):
        prev, cur = w.iloc[i - 1], w.iloc[i]
        g = (px.iloc[i] / px.iloc[i - 1]).replace([np.inf, -np.inf], np.nan).fillna(1.0)
        grown = prev * g
        total = float(grown.sum()) + (1.0 - float(prev.sum()))
        drifted = grown / total if total > 0 and math.isfinite(total) else prev
        out.append(float((cur - drifted).abs().sum()))
    return pd.Series(out, index=w.index[1:])


def turnover_limit(history: pd.Series, cfg: SafeguardConfig | None = None, *, bootstrap_gross: float | None = None,
                   held_gross: float | None = None) -> float:
    """`held_gross` (strategy switch only, with `bootstrap_gross`): the old book's gross, sold on the way in."""
    cfg = cfg or SafeguardConfig()
    if cfg.max_turnover is not None:
        lim = cfg.max_turnover
    else:
        h = float(history.max()) if len(history) else 0.0
        lim = max(cfg.turnover_floor, cfg.turnover_multiplier * h)
    if bootstrap_gross is not None:
        lim = max(lim, bootstrap_gross + (held_gross or 0.0) + 0.05)
    return min(lim, cfg.turnover_hard_cap)


def catch_up_limit(lt: dict | None, targets: dict[str, float], history: pd.Series, t: pd.Timestamp,
                   closes: dict[str, pd.Series], last_completed: str | None, *, held: bool = False,
                   cfg: SafeguardConfig | None = None) -> tuple[float, list[str]] | None:
    """(turnover limit, the decision dates that never traded) for a trade that covers more than one decision, or None
    when nothing was missed (the normal limit then stands alone).

    Why: the 'likely bug' limit is sized on ONE decision's trade. After a morning that failed, the next trade covers
    the missed decision too, can be larger without a bug, and was then refused every day for weeks (review 2026-12-29).

    Missed = a decision date in ``history`` (the strategy's decisions ≤ t and their own turnovers) after the last trade
    (``lt``, complete) and before the newest decision, that no COMPLETED run has seen: a run completed on session L
    decided on the close before L, so only dates ≥ L are unseen. A monitor hold completes its runs without trading:
    with ``held`` every date since the last trade counts. After an ordinary completed run yesterday the result is
    always None, also when the moving window re-dates a banded decision.

    The limit is the smaller of two independent figures, + ``cfg.catch_up_margin``, never above the hard cap:
    the turnover from the recorded last target, drifted with prices, to ``targets``; and the sum of the turnovers of
    the decisions since the last trade. A wrong share count at the broker, a damaged ``lt`` or a changed strategy
    raises at most one of them, so the guard still sees it."""
    cfg = cfg or SafeguardConfig()
    if cfg.catch_up_margin is None or cfg.max_turnover is not None or history is None or not len(history):
        return None
    if not lt or not lt.get("decision_date") or not lt.get("complete", True) or not (last_completed or held):
        return None
    t0 = pd.Timestamp(lt["decision_date"])
    since = history[(history.index > t0) & (history.index <= t)]
    missed = [d for d in since.index[:-1] if held or d >= pd.Timestamp(last_completed)]
    if not missed:
        return None
    old = {s: float(w) for s, w in (lt.get("weights") or {}).items()}
    grown = {}
    for s, w in old.items():
        c = closes[s].dropna() if s in closes else pd.Series(dtype=float)
        a, b = c.loc[:t0], c.loc[:t]
        g = float(b.iloc[-1] / a.iloc[-1]) if len(a) and float(a.iloc[-1]) > 0 else 1.0
        grown[s] = w * (g if math.isfinite(g) else 1.0)
    total = sum(grown.values()) + 1.0 - sum(old.values())       # what isn't invested (cash) keeps its value
    if not (math.isfinite(total) and total > 0):
        return None
    path = sum(abs(targets.get(s, 0.0) - grown.get(s, 0.0) / total) for s in set(targets) | set(grown))
    need = min(path, float(since.sum()))
    if not math.isfinite(need):
        return None
    return min(need + cfg.catch_up_margin, cfg.turnover_hard_cap), [str(d.date()) for d in missed]


def check_orders(plan: RebalancePlan, positions: dict[str, float], cash: float, etfs: set[str],
                 turnover_cap: float, cfg: SafeguardConfig | None = None) -> list[Check]:
    cfg = cfg or SafeguardConfig()
    out: list[Check] = []
    eq = plan.equity
    if len(plan.orders) > cfg.max_orders:
        out.append(Check("order_count", False, "abort", f"{len(plan.orders)} orders > {cfg.max_orders}"))
    per_sym_buy: dict[str, float] = {}
    per_sym_sell: dict[str, float] = {}
    for o in plan.orders:
        if not (o.qty > 0 and math.isfinite(o.qty)):
            out.append(Check("order_qty", False, "abort", f"qty {o.qty}", o.symbol))
        if o.side is Side.BUY:
            per_sym_buy[o.symbol] = per_sym_buy.get(o.symbol, 0.0) + o.notional
        else:
            per_sym_sell[o.symbol] = per_sym_sell.get(o.symbol, 0.0) + o.qty
    for s, n in per_sym_buy.items():
        cap = (cfg.max_etf_weight if s in etfs else cfg.max_stock_weight) + 0.05
        if n > cap * eq:
            out.append(Check("order_notional", False, "abort", f"buy ${n:,.0f} > {cap:.0%} of equity", s))
    for s, q in per_sym_sell.items():
        if q > positions.get(s, 0.0) + cfg.qty_abs_tol:
            out.append(Check("oversell", False, "abort", f"sell {q} > held {positions.get(s, 0.0)}", s))
    if plan.buy_notional > cash + plan.sell_notional + 1e-6:
        out.append(Check("leverage", False, "abort",
                         f"buys ${plan.buy_notional:,.0f} > cash ${cash:,.0f} + sells ${plan.sell_notional:,.0f}"))
    if plan.turnover > turnover_cap + 1e-9:
        out.append(Check("turnover", False, "abort",
                         f"turnover {plan.turnover:.1%} > limit {turnover_cap:.1%} (likely bug)"))
    else:
        out.append(Check("turnover", True, detail=f"turnover {plan.turnover:.1%} ≤ limit {turnover_cap:.1%}"))
    if not any(not c.ok for c in out):
        out.append(Check("order_sanity", True, detail=f"{len(plan.orders)} orders, buys ${plan.buy_notional:,.0f}, "
                                                       f"sells ${plan.sell_notional:,.0f}"))
    return out


# ------------------------------------------------------------------ reconciliation
def _is_clean_split(expected: float, actual: float) -> bool:
    if expected <= 0 or actual <= 0:
        return False
    r = actual / expected
    if not (r > 0 and math.isfinite(r)):
        return False
    # symmetric (2026-11-01, found by hypothesis): a log-distance tolerance on a reciprocal-closed ratio set (12:1
    # added next to 1:12), so reconcile(e, a) and reconcile(a, e) always agree
    lr = math.log(r)
    return any(abs(lr - math.log(c)) < math.log1p(1e-3) for c in CLEAN_SPLITS)


def reconcile_positions(expected: dict[str, float], actual: dict[str, float], cfg: SafeguardConfig | None = None
                        ) -> tuple[list[Check], dict[str, tuple[float, float]]]:
    """Compare expected vs broker share counts. Returns (checks, unexplained mismatches)."""
    cfg = cfg or SafeguardConfig()
    out: list[Check] = []
    bad: dict[str, tuple[float, float]] = {}
    for s in sorted(set(expected) | set(actual)):
        e, a = float(expected.get(s, 0.0)), float(actual.get(s, 0.0))
        if abs(a - e) <= cfg.qty_abs_tol + cfg.qty_rel_tol * max(abs(e), abs(a)):
            continue
        if _is_clean_split(e, a) and not cfg.split_needs_feed:
            out.append(Check("reconcile_split", True, "none", f"expected {e:g}, broker {a:g}: split ratio "
                                                              f"{a / e:g} accepted", s))
            continue
        bad[s] = (e, a)
        out.append(Check("reconcile_position", False, "halt", f"expected {e:g} shares, broker has {a:g}", s))
    if not bad:
        out.append(Check("reconciliation", True, detail=f"{len(actual)} broker positions match expected"))
    return out, bad


def mismatch_signature(bad: dict[str, tuple[float, float]]) -> str:
    return hashlib.sha1(repr(sorted((s, round(e, 6), round(a, 6)) for s, (e, a) in bad.items())).encode()
                        ).hexdigest()[:12]


# ------------------------------------------------------------------ idempotency
def strategy_tag(strategy: str) -> str:
    return hashlib.sha1(strategy.encode()).hexdigest()[:6]


LIVE_CID_SLOT = "live"     # = live_locks.LIVE_SLOT; a paper slot can't take this name (slots.py)


def cid_prefix(fill_date: date, strategy: str, slot: str | None = None) -> str:
    """``ab-YYYYMMDD-<tag>-`` (single account) or ``ab-YYYYMMDD-<slot>-<tag>-`` (paper slots), so ids from
    different slots can never collide even if two slots run the same strategy. The live account (slot ``live``,
    GO_LIVE Part C.4) uses ``L-YYYYMMDD-<tag>-``."""
    if slot == LIVE_CID_SLOT:
        return f"L-{fill_date:%Y%m%d}-{strategy_tag(strategy)}-"
    mid = f"{slot}-" if slot else ""
    return f"ab-{fill_date:%Y%m%d}-{mid}{strategy_tag(strategy)}-"


def client_order_id(fill_date: date, strategy: str, symbol: str, side: Side | str, leg: str,
                    slot: str | None = None) -> str:
    """Deterministic id per (fill date, slot, strategy, symbol, side, leg); ≤ 60 chars (Alpaca allows 128)."""
    side_s = side.value if isinstance(side, Side) else str(side)
    return f"{cid_prefix(fill_date, strategy, slot)}{symbol}-{side_s[0]}{leg}"
