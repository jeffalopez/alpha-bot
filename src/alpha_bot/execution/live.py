"""Daily paper-trading run: strategy → safeguards → rebalance → market-on-open orders → report.

    python -m alpha_bot.execution.live --strategy NAME [--params JSON] [--execute]
    python -m alpha_bot.execution.live --slot slot2 [--root <paper-reports>] [--execute]
    python -m alpha_bot.execution.live --live --capital-cap N [--execute]   (LIVE account; execution/live_mode.py,
                                                                             inactive until every lock is armed)

`--slot` reads ``config/paper_slots.yml`` (execution/slots.py): the strategy, params, symbols and
lookback of that slot, its own key env vars (no fallback to other keys), ``state/<slot>/`` and
``reports/<slot>/`` under ``--root``, and slot-tagged client order ids.

`--dry-run` is the default. Without `--execute`, nothing is submitted and the real state file is
never modified.

Timing matches the backtests ("decide at the close of t, fill at the open of t+1"). The run
happens before the open of session D (the fill day), uses bars through t = the previous session,
and submits whole-share market-on-open orders (Alpaca TIF ``opg``, accepted until 09:28 ET) plus
``day`` orders for fractional remainders, which also fill at the open.

Order policy (`LiveConfig.order_policy`, CLI ``--order-policy collar --collar-pct 0.02`` or the slot's
``order_policy`` in config/paper_slots.yml; default ``market`` = the behavior above). Under ``collar``
every leg is a limit order collared around the sizing price (= the prior close,
execution/orders_policy.py): limit-on-open (``opg``) for whole shares, a ``day`` limit for the
fractional leg. A leg that expires unfilled is a known zero fill: reconciliation expects it, the trade
is marked incomplete, and the ``repair`` path retries it with a fresh collar on the next run (up to
``policy.max_retries`` times). Only > 2 consecutive runs with unfilled collar legs raise an alert. The
kill switch's ``flatten`` uses a wider collar (``flatten_collar_pct``, 5%) when the policy is ``collar``
and retries every run while the switch stays set. The shadow simulator prices fills with the same policy.
Its post-open pass (and a ``raise_cash`` morning's) completes the expired SELLS only, never a buy
(`LiveEngine._postopen`, execution/postopen.py).

What one run does:
 1. Clock and calendar. In `--execute` mode, if today isn't a trading day, or it's outside
    [06:00, 09:25) ET, or today's run already completed, or the kill switch says ``halt``,
    the run does nothing except append a line to ``runs.log``. A dry run plans for the next
    session anyway and says so. The kill switch is read before those no-ops: ``halt`` (or ``flatten``
    on a run that would submit nothing) until the session closes also cancels this fill day's OWN resting
    orders (`_kill_switch_stand_down`; ``flatten``: own buys only), so a switch set after the morning's
    submission still counts: before the open the opening-auction legs, after it the fractional ``day``
    legs and the post-open pass's ``-bp`` / ``-sp`` / ``-bq`` orders (audit H1, 2026-12-27).
 2. Reconciliation (safeguards.py). Broker positions are checked against the baseline plus the
    fills of the orders the last run recorded. Unknown orders or a mismatch → halt, alert, and
    retry next run.
 3. Data: recent bars only (data/live.py), then integrity checks (stale, missing, implausible).
 4. Strategy targets for t. Any registered `SignalStrategy` or `Strategy`, picked by name. It
    trades only on its rebalance days (monthly → the first session after a month-end). It also
    trades on the first run (bootstrap; ``strategy_switch`` when another strategy's state in the slot
    accounts for the broker's holdings: the turnover limit then also covers selling them) and, up to
    3 times, when the last rebalance didn't fully fill (repair).
 5. Pre-trade validation, RiskManager, plan_rebalance, order sanity and turnover checks.
 6. Idempotent submission: deterministic client_order_id, ids already at the broker are skipped,
    and the intent is saved before any order is sent.
 7. Shadow test (shadow.py) and a report in ``reports/paper/YYYY-MM-DD.{md,json}``.

Monthly stock slots (slot options in config/paper_slots.yml):
- ``universe: {rank_lo, rank_hi}``: the universe is the live dollar-volume rank band (SM-1: 501-2000,
  `AlpacaLiveData.universe_band`) instead of the top ``universe_size``.
- ``off_rebalance: reconcile_only``: on a session that is not the strategy's rebalance day and with
  no trade pending (bootstrap, same-day rerun, repair, resume, flatten), the run only reconciles,
  checks the held names' bars, records fills and performance, and skips the universe, the full
  price panel and the strategy (status ``ok``, ``decision.light = true``). Saves the 1,500-name
  download on ~20 of 21 sessions a month.
- ``cost_log: true``: per-order cost capture (execution/costlog.py): sizing price, decision-time
  quote and modeled cost at submission; real fill vs open / quote / prior close at the next
  reconciliation, appended to ``reports/<slot>/costs.csv``.
- Execution telemetry (execution/telemetry.py, every slot, ``telemetry`` default on; pure observation: never
  changes an order, size or timing): per-order quote, timestamps and resize reasons at submission
  (``reports/<slot>/execution.json``), joined with fills and the official open into ``execution.csv``.
- Every execute run re-reads the clock right before submitting and aborts (retry next run) if the
  OPG window has closed, e.g. because a cold input build ran long.

Execution vehicles (execution/vehicles.py; slot option ``vehicles: {SPY: IVV, ...}``, go-live only): the strategy
computes on its signal symbols; targets are mapped to the traded symbols right after the decision, and everything
from there on (assets, data checks, sizing price and collar, orders, reconciliation, decision log / shadow
simulator, reports) uses the traded symbol with its own prices. A held symbol the map no longer targets is rotated
out in one trade (reason ``vehicle_transition`` when nothing else trades), with its rotation turnover added to the
turnover limit. No map and none recorded in the state → no change at all. ``--vehicles-preview`` (dry run) prints
the mapped plan; ``--vehicles JSON`` previews a map that isn't in the slot file yet (dry run only).

Kill switch: env ``ALPHA_BOT_KILL_SWITCH`` (or a file ``<state-dir>/KILL_SWITCH``) containing
``halt`` (no trading) or ``flatten`` (sell everything at the next open). A flatten needs only the broker
(review 2026-12-20): it never loads the strategy, its universe or its inputs (`FlattenOnly`), sells what the BROKER
holds, and reports a reconciliation mismatch, an unknown order or bad / missing data instead of stopping on it
(`_flatten_not_a_stop`); only the account-identity check and an untradable asset still stop a sell. A held name
without a usable close is sized at the broker's own mark; with no price at all a market policy still sells it and
a collar policy reports it (``report["flatten"]``). Never a buy, never more than held minus other open sells.

Monitor hooks (monitor/flags.py): a ``<state-dir>/HALT_SAFE`` or ``DEGRADE`` flag makes the run do
everything up to the order plan (reconciliation, data checks, validation) and then submit nothing
(status ``held``); the skipped trade is remembered in ``state["held"]``. When the flag is gone, or a
``RESYNC`` flag exists (a session was missed), the next run trades toward the current target even
off a rebalance day (reason ``resume``). The kill switch's ``flatten`` overrides a hold.
"""
from __future__ import annotations

import argparse
import importlib
import json
import math
import os
import re
import sys
import time as _time
import traceback
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

from alpha_bot.backtest.vector import Panels, rebalance_dates
from alpha_bot.core.types import OrderRequest, Side
from alpha_bot.execution import corpactions as ca
from alpha_bot.execution import postopen as po
from alpha_bot.execution.base import BrokerError, DuplicateClientOrderId, ExecutionBroker, OrderInfo
from alpha_bot.execution.orders_policy import MARKET, OrderPolicy, to_order_spec
from alpha_bot.execution.rebalance import (
    PlannedOrder,
    RebalanceConfig,
    config_dict,
    plan_rebalance,
    raise_cash_plan,
)
from alpha_bot.execution.report import write_report
from alpha_bot.execution.safeguards import (
    Check,
    CheckSet,
    SafeguardConfig,
    catch_up_limit,
    check_data,
    check_frozen_weight,
    check_orders,
    check_sector_concentration,
    cid_prefix,
    client_order_id,
    drifted_turnover_history,
    is_etf,
    mismatch_signature,
    reconcile_positions,
    target_turnover_history,
    turnover_limit,
    validate_weights,
)
from alpha_bot.execution.shadow import (
    clipped_symbols,
    fill_ref_summary,
    fill_slippage,
    plan_cure_sells,
    plan_postopen_legs,
    simulate_equity,
    slippage_summary,
    tracking,
    with_fill_refs,
)
from alpha_bot.execution.state import SCHEMA_FLAG_ALERT, StateSchemaNewer, load_state, save_state, state_path
from alpha_bot.execution.vehicles import Resolution, map_weights, resolve
from alpha_bot.monitor.flags import clear_resync, read_hold, resync_requested
from alpha_bot.risk.manager import RiskLimits, RiskManager

NY = ZoneInfo("America/New_York")
COLLAR_MISS_STATUSES = frozenset({"canceled", "expired", "done_for_day"})
PHASES = ("auto", "morning", "postopen")
# a submit rejection naming the ASSET (not the account): only that symbol is skipped, the other legs go on
ASSET_REJECTION = re.compile(r"not (?:active|tradable|tradeable)|inactive|could not find asset|asset not found|"
                             r"unknown (?:asset|symbol)", re.IGNORECASE)
MAX_ASSET_REJECTIONS = 3     # more symbols than this rejected in one run: treated as an account problem (stop)
# A rejection about ONE order (its price increment, quantity, order type), not the account (review 2026-12-20):
# Alpaca answers those with 422. It skips that symbol like an asset rejection, under the same cap. Everything else
# keeps stopping the run: 401/403 (keys, a blocked or restricted account, buying power, which hit every order),
# any other 4xx (unknown scope), 429/5xx/network, and a 422 whose text names the account or buying power.
ORDER_REJECTION_CODES = frozenset({422})
ACCOUNT_REJECTION = re.compile(r"buying power|insufficient|account|authoriz|forbidden|restricted|blocked|"
                               r"suspended|day trad|margin|rate limit", re.I)
# trade reasons whose post-open pass completes SELLS only (never a buy): the kill switch's flatten (everything still
# held) and the F3 overdraft cure (exactly the planned cure); Alpaca PAPER lets their OPG sells expire every morning
SELL_ONLY_POSTOPEN = po.SELL_ONLY


def risk_adjusted_performance(data: Any, paper: pd.Series, spy: pd.Series | None, s0: date, t: pd.Timestamp
                              ) -> dict:
    """Since-start Sharpe (rf = 0) and Sharpe after T-bills for the report. T-bill rates: FRED DTB3
    (`data.riskfree.recent_tbill_returns`), else BIL's dividend-adjusted closes from `data`.
    Never raises: a reporting metric must not fail a run."""
    from alpha_bot.data import riskfree
    from alpha_bot.reports.metrics import MIN_RISK_DAYS, risk_adjusted_summary
    try:
        paper = paper.dropna().sort_index()
        if len(paper) <= MIN_RISK_DAYS:
            return risk_adjusted_summary(paper, spy)
        rf, src = riskfree.recent_tbill_returns(paper.index)
        if rf is None and data is not None:
            try:
                bil = data.daily_bars(["BIL"], s0, t.date(), "all")["BIL"]["close"]
                rf, src = riskfree.rf_from_levels(bil, paper.index), "BIL total return"
            except Exception:  # noqa: BLE001 - fall back to no excess figure
                rf, src = None, "none"
        return risk_adjusted_summary(paper, spy, rf, rf_source=src)
    except Exception as e:  # noqa: BLE001
        return {"error": f"{type(e).__name__}: {e}"}


@dataclass
class LiveConfig:
    strategy: str
    params: dict = field(default_factory=dict)
    execute: bool = False
    symbols: list[str] | None = None          # explicit universe for signal strategies
    universe_size: int = 500                  # liquid top-N universe when `symbols` is None
    lookback_sessions: int = 320
    fundamentals: str | None = None           # "module:function(panels=, asof=, symbols=) -> fundamentals"
    capital_cap: float | None = None          # max $ the strategy may deploy (None = whole account)
    state_dir: Path = Path("state/paper")
    report_dir: Path = Path("reports/paper")
    window_start: time = time(6, 0)
    window_end: time = time(9, 25)            # Alpaca rejects OPG orders after 09:28 ET
    rebalance: RebalanceConfig | None = None  # None → band 0.002 (signal) / 0.01 (bar strategy)
    safeguards: SafeguardConfig = field(default_factory=SafeguardConfig)
    slippage_bps: float = 5.0                 # what the simulator assumes
    max_repair_attempts: int = 3
    submit_retries: int = 2
    retry_wait_s: float = 3.0
    now: datetime | None = None               # override the broker clock (tests / dry-run only)
    slot: str | None = None                   # paper slot name (client ids, logs); None = single account
    expected_account: str | None = None       # broker account number this slot must be connected to
    order_policy: OrderPolicy = MARKET        # "collar" → collared limit orders (execution/orders_policy.py)
    flatten_collar_pct: float = 0.05          # kill-switch flatten collar (only when order_policy is collar)
    collar_miss_alert_after: int = 2          # alert when unfilled collar legs persist for more runs than this
    universe_band: tuple[int, int] | None = None   # dollar-volume ranks (lo, hi) instead of the top universe_size
    light_off_rebalance: bool = False         # reconcile-only runs on non-rebalance days (monthly stock slots)
    cost_log: bool = False                    # per-order cost capture (execution/costlog.py)
    telemetry: bool = True                    # execution telemetry (execution/telemetry.py; observation only)
    assume_cash_buying_power: bool = False    # dry-run only: clip buys as if max_margin_multiplier = 1
    vehicles: dict[str, str] = field(default_factory=dict)   # signal -> traded symbol (execution/vehicles.py)
    phase: str = "auto"                       # auto | morning | postopen (execution/postopen.py)
    postopen: bool = True                     # unfilled / clipped legs get a same-morning post-open pass
    postopen_sell_wait_s: float = 120.0       # post-open pass: how long to wait for its sells to fill before buying
    #   (30 s until 2026-12-20: slot2's 11-30 sells took up to 304 s, p90 59 s; buys were cut to 54% and 43% of the
    #   account sat in cash overnight)
    postopen_funds_wait_s: float = 45.0       # ... then for the account's cash / buying power to stop changing

    def __post_init__(self) -> None:
        if self.phase not in PHASES:
            raise ValueError(f"phase must be one of {PHASES}, got {self.phase!r}")

    @property
    def repair_limit(self) -> int:
        """Max repair runs after an incomplete trade (= policy.max_retries under a collar)."""
        return self.order_policy.max_retries if self.order_policy.mode == "collar" else self.max_repair_attempts

    def policy_for(self, reason: str | None) -> OrderPolicy:
        """Policy for this run's orders: the configured one, or the wider flatten collar."""
        p = self.order_policy
        if reason == "kill_switch_flatten" and p.mode == "collar":
            return OrderPolicy("collar", self.flatten_collar_pct, p.max_retries, p.gap_skip_pct, p.slippage_bps)
        return p


def policy_dict(p: OrderPolicy) -> dict:
    return {"mode": p.mode, "collar_pct": p.collar_pct if p.mode == "collar" else None,
            "max_retries": p.max_retries}


SUBMIT_CLOCK_EVERY = 10   # submission loop: re-check the OPG cutoff on the broker clock every N new orders
SUBMIT_CLOCK_MAX_S = 20.0  # ... or after this many seconds (slow, retried submits), whichever comes first
SUBMIT_CLOCK_NEAR_S = 60.0  # ... and before every order once the cutoff is less than this far away
CUTOFF_LEFT_FOR = "the next session's morning run"   # where a mid-submission OPG cutoff leaves the unsent legs
OVERDRAFT_TOL = 1.0        # F3: cash below -$1 makes the next run a sell-only raise_cash run (even under a hold)
PARTIAL_REPAIR_LIMIT = 6   # MR-3: repairs after partial-only fills (paper auction partials) have their own cap
QUOTE_TIMEOUT_S = 10.0     # decision-time quotes (cost log / telemetry): observation only, keep it short
BP_SAFETY = 0.005          # buying-power clip: keep this fraction of the broker's order buying power unused
DEAD_EXEMPT_MAX = 3  # >3 known-event freezes in one run: counted toward the frozen-weight abort again
QUOTE_MAX_SPREAD = 0.05    # post-open pass: a quote wider than this (of its mid) is no price; the last trade is used
# post-open spread guard (close review 2026-11-02: 37 of the 41 fills > 25 bps vs the IEX mid had an IEX spread
# > 50 bps, mean +235 bps vs that mid; 13 paid the displayed ask). An IEX quote wider than SPREAD_GUARD (50 bps: its
# half-spread is the forward exam's 25 bps A5 bar) caps a normal pass's buy at last trade × (1 + SPREAD_GUARD_CAP),
# a sell at last trade × (1 − cap) (`spread_guard`)
SPREAD_GUARD = 0.005
SPREAD_GUARD_CAP = 0.0025
# post-open pass: a morning leg the re-plan leaves untraded for these reasons is complete (nothing left to trade)
TOPUP_INVEST = "invest the cash the fills left above the target cash buffer"     # live top-up (audit 2 N3)
FRACTIONAL_TO_POSTOPEN = "fractional remainder left to the post-open pass (regular hours; live account)"
IN_BAND_REASONS = ("within drift band", "rounds to zero", "below min notional", "dust exit")


def current_price(q: dict | None, opened_at: datetime | None = None) -> float | None:
    """The post-open pass's current price of a symbol from `LiveEngine._quotes` (``quote_bid`` / ``quote_ask`` /
    ``quote_ts``, ``last`` / ``last_ts``): the quote mid when both sides are live, the spread is ≤ `QUOTE_MAX_SPREAD`
    and it is stamped after `opened_at`; else the last trade stamped after `opened_at`; else None (the pass then
    collars around the prior close only). Pure; never raises."""
    if not q:
        return None

    def fresh(ts) -> bool:
        if opened_at is None:
            return True
        try:
            return pd.Timestamp(ts) >= pd.Timestamp(opened_at)
        except (TypeError, ValueError):
            return False

    try:
        bid, ask = float(q.get("quote_bid") or 0.0), float(q.get("quote_ask") or 0.0)
        if bid > 0 and ask >= bid and math.isfinite(ask) and fresh(q.get("quote_ts")):
            mid = (bid + ask) / 2
            if (ask - bid) / mid <= QUOTE_MAX_SPREAD:
                return mid
        last = float(q.get("last") or 0.0)
        if last > 0 and math.isfinite(last) and fresh(q.get("last_ts")):
            return last
    except (TypeError, ValueError):
        return None
    return None


def _fresh(ts, opened_at: datetime | None) -> bool:
    if opened_at is None:
        return True
    try:
        return pd.Timestamp(ts) >= pd.Timestamp(opened_at)
    except (TypeError, ValueError):
        return False


def quote_spread(q: dict | None, opened_at: datetime | None = None) -> float | None:
    """(ask − bid) / mid of a fresh two-sided quote from `LiveEngine._quotes`, else None. Pure; never raises."""
    try:
        bid, ask = float((q or {}).get("quote_bid") or 0.0), float((q or {}).get("quote_ask") or 0.0)
        if bid > 0 and ask >= bid and math.isfinite(ask) and _fresh((q or {}).get("quote_ts"), opened_at):
            return (ask - bid) / ((bid + ask) / 2)
    except (TypeError, ValueError):
        pass
    return None


def spread_guard(q: dict | None, opened_at: datetime | None = None) -> tuple[dict[Side, float] | None, str]:
    """The post-open spread guard of one symbol: ({side: guard limit} or None, price reference label). Pure.

    A fresh two-sided quote wider than `SPREAD_GUARD` with a fresh last trade: reference = that trade clamped to
    [bid, ask]; a buy may pay at most ref × (1 + `SPREAD_GUARD_CAP`), a sell gets at least ref × (1 − cap), tick-
    rounded on the protective side (``guard_last``). The pass's limit is the tighter of this and its usual limit
    (`shadow.postopen_limit`: never worse than the original collar). Otherwise None and today's reference: ``mid``,
    ``wide_no_trade`` (wide quote, no fresh trade: today's limit), ``last`` (no usable quote) or ``prior_close``."""
    from alpha_bot.execution.orders_policy import limit_price

    sp = quote_spread(q, opened_at)
    try:
        last = float((q or {}).get("last") or 0.0)
        has_last = last > 0 and math.isfinite(last) and _fresh((q or {}).get("last_ts"), opened_at)
        if sp is None:
            return None, "last" if has_last else "prior_close"
        if sp <= SPREAD_GUARD:
            return None, "mid"
        if not has_last:
            return None, "wide_no_trade"
        ref = min(max(last, float(q["quote_bid"])), float(q["quote_ask"]))
        return {Side.BUY: limit_price(Side.BUY, ref, SPREAD_GUARD_CAP),
                Side.SELL: limit_price(Side.SELL, ref, SPREAD_GUARD_CAP)}, "guard_last"
    except (TypeError, ValueError, KeyError):
        return None, "prior_close"


def clip_buys_to_buying_power(legs: list[tuple], available: float, min_fractional_notional: float = 1.0
                              ) -> tuple[list[tuple], dict | None]:
    """Scale the BUY legs of `legs` (``(client_order_id, PlannedOrder, OrderSpec)``) down so that what they
    reserve at the broker, Σ qty × limit price (× the sizing price for market legs), fits `available`.

    Why: with Alpaca's ``max_margin_multiplier=1`` buying power = cash, and a collared limit buy reserves at
    its LIMIT (prior close × (1 + collar)), so an all-in plan sized at the prior close reserves > 100% of cash
    and the last legs are rejected. Order: the fractional legs (``leg == "f"``) are trimmed first (largest
    first; dropped below `min_fractional_notional`), then the whole-share legs pro rata, rounded down. Sells
    are untouched (their proceeds aren't buying power until they fill) and no order is ever increased.
    Returns (legs, None) unchanged when the buys already fit, else (clipped legs without zero-qty legs, info)."""
    def px(o, s) -> float:
        return float(s.limit_price if s.limit_price is not None else o.est_price)

    buys = [i for i, (_, o, _s) in enumerate(legs) if o.side is Side.BUY]
    reserve = sum(legs[i][1].qty * px(legs[i][1], legs[i][2]) for i in buys)
    if reserve <= available + 1e-9:
        return legs, None
    qty = {i: float(legs[i][1].qty) for i in buys}
    excess = reserve - max(available, 0.0)
    for i in sorted((i for i in buys if legs[i][1].leg == "f"), key=lambda i: -qty[i] * px(legs[i][1], legs[i][2])):
        if excess <= 1e-9:
            break
        p, q = px(legs[i][1], legs[i][2]), qty[i]
        nq = max(math.floor((q - excess / p) * 1e6) / 1e6, 0.0)
        if nq * p < min_fractional_notional:
            nq = 0.0
        excess -= (q - nq) * p
        qty[i] = nq
    if excess > 1e-9:
        whole = [i for i in buys if legs[i][1].leg != "f" and qty[i] > 0]
        w = sum(qty[i] * px(legs[i][1], legs[i][2]) for i in whole)
        k = max(w - excess, 0.0) / w if w > 0 else 0.0
        for i in whole:
            q = qty[i] * k
            # MR-6: a whole-share quantity stays whole on any non-fractional leg (also `day` legs of
            # non-fractionable assets); only a leg that is already fractional is cut to 1e-6 shares
            integral = legs[i][1].qty == int(legs[i][1].qty)
            qty[i] = float(math.floor(q)) if integral else math.floor(q * 1e6) / 1e6
    out, rows = [], []
    for i, (cid, o, s) in enumerate(legs):
        if i not in qty:
            out.append((cid, o, s))
            continue
        nq = min(qty[i], float(o.qty))                      # never increase
        if nq != o.qty:
            rows.append({"client_order_id": cid, "symbol": o.symbol, "leg": o.leg, "qty_before": o.qty,
                         "qty_after": nq, "reserve_price": px(o, s)})
        if nq > 0:
            out.append((cid, replace(o, qty=nq), replace(s, qty=nq)))
    after = sum(o.qty * px(o, s) for _, o, s in out if o.side is Side.BUY)
    return out, {"reserve_before": reserve, "reserve_after": after, "clipped_reserve": reserve - after,
                 "legs": rows}


def _cash_for_buys(acct, existing: dict, prices: dict[str, float], offset: float) -> float:
    """Cash new buy legs may still spend without borrowing (H1, pre-flight 2026-11-02): the account's cash (which
    already includes the proceeds of sells that have FILLED; unfilled sells count for nothing, since a collared
    sell can miss while the buys fill) minus the capital-cap `offset`, minus what this fill day's open buy orders
    already at the broker can still spend (qty left × limit, or × the sizing price for market legs)."""
    held = 0.0
    for o in existing.values():
        if o.side != "buy" or o.is_terminal:
            continue
        px = o.limit_price if o.limit_price is not None else prices.get(o.symbol, 0.0)
        held += max(float(o.qty) - float(o.filled_qty or 0.0), 0.0) * float(px)
    return float(acct.cash) - offset - held


def decision_marks(positions: dict[str, float], prices: dict[str, float], broker_marks: dict[str, float],
                   keep: set[str]) -> dict[str, float]:
    """Each held position's value at ONE price time: the decision close `prices`, the price `plan_rebalance` weighs
    and sizes at (ISSUES.md "Pre-open sizing mixes two price times", 2026-11-18). Before the open the broker marks
    `acct.equity` at the extended-hours price; planning on it with holdings at the close made the weight read low
    after an up evening (needless top-ups) and high after a down one. The post-open pass (`_postopen_snapshot`)
    and the shadow simulator (`simulate_equity`'s ``equity_ref``) already value at the prior close.

    The broker's own mark (`broker_marks`, market value) is kept for `keep` (dead / ex-date-today / frozen names:
    never traded, and a bad or unverified close must not resize the healthy names; corpactions keeps their mark
    too) and where no finite positive close exists. No close and no mark: 0 (the planner never sizes on a guess)."""
    out: dict[str, float] = {}
    for s, q in positions.items():
        px, mark = prices.get(s), broker_marks.get(s)
        mark = float(mark) if mark is not None and math.isfinite(float(mark)) else None
        if s not in keep and px is not None and math.isfinite(px) and px > 0:
            out[s] = float(q) * float(px)
        else:
            out[s] = mark if mark is not None else 0.0
    return out


def unvalued_positions(positions: dict[str, float], prices: dict[str, float], broker_marks: dict[str, float],
                       keep: set[str]) -> list[str]:
    """Held symbols `decision_marks` values at 0 for want of any price: no usable close (or kept on the broker's
    mark) and no finite broker mark (Alpaca reports a null market value for a delisted / halted name)."""
    out = []
    for s, q in positions.items():
        px, mark = prices.get(s), broker_marks.get(s)
        has_mark = mark is not None and math.isfinite(float(mark))
        has_close = s not in keep and px is not None and math.isfinite(px) and px > 0
        if abs(q) > 1e-12 and not has_mark and not has_close:
            out.append(s)
    return sorted(out)


# ====================================================================== strategy adapters
@dataclass
class Decision:
    t: pd.Timestamp
    is_decision_day: bool
    last_decision: pd.Timestamp | None
    weights: dict[str, float]
    turnover_history: pd.Series
    rebalance: str
    sectors: dict[str, object] | None = None    # symbol -> SIC code (live inputs' meta), for the LOG check


def _import_strategy_modules() -> None:
    import pkgutil

    import alpha_bot.strategies as pkg
    importlib.import_module("alpha_bot.strategies.builtin")
    for mod in pkgutil.iter_modules(pkg.__path__):
        if mod.name not in {"base", "signal"}:
            importlib.import_module(f"alpha_bot.strategies.{mod.name}")


def _accepts(func, name: str) -> bool:
    """True if `func` takes keyword `name` (explicitly or via **kwargs)."""
    import inspect
    try:
        ps = inspect.signature(func).parameters.values()
    except (TypeError, ValueError):
        return False
    return any(p.name == name or p.kind is inspect.Parameter.VAR_KEYWORD for p in ps)


def missed_rebalance(lt: dict | None, last_decision: pd.Timestamp | None, rebalance: str,
                     last_completed: str | None = None) -> bool:
    """True when the strategy's latest decision (``last_decision``, its last rebalance date <= t) never traded: the
    morning after it aborted, errored, was halted or never ran. The next session then catches it up.

    Calendar schedules (monthly, ...): the decision is newer than the last trade's. Daily: every day decides anyway.
    Custom dates (banded books: slots 1, 2, 5, 8) are recomputed over a moving window, so a date that differs from the
    last trade's is not a missed trade by itself (2026-12-01). There (2026-12-29) the decision must also be one that no
    COMPLETED run has seen: a run that completed on session L decided on the close before L, so only a decision date
    >= L is unseen, and after a completed run yesterday this can never fire. ``last_target`` newer than the decision
    means it was acted on (a run that died after sending its orders, or whose repairs ran out): never trade it twice."""
    if lt is None or last_decision is None or rebalance == "daily":
        return False
    day = str(pd.Timestamp(last_decision).date())
    if rebalance == "custom dates":
        return bool(last_completed) and day >= str(last_completed) and str(lt.get("fill_date") or "") <= day
    return str(lt.get("decision_date") or "") < day


class SignalAdapter:
    kind = "signal"
    default_band = 0.002

    def __init__(self, cls, params: dict, cfg: LiveConfig) -> None:
        self.strategy = cls(**params)
        self.name = cls.name
        self.cfg = cfg

    def lookback(self) -> int:
        return self.cfg.lookback_sessions

    def symbols(self, data, t: date, sessions: pd.DatetimeIndex) -> list[str]:
        self._data = data     # the slot's own data client, reused for live inputs (see decide)
        if self.cfg.symbols:
            return list(self.cfg.symbols)
        month_ends = rebalance_dates(sessions, "monthly")
        asof = month_ends[month_ends <= pd.Timestamp(t)].max()
        if self.cfg.universe_band:
            lo, hi = self.cfg.universe_band
            return data.universe_band(lo, hi, asof.date(), sessions)
        return data.universe(self.cfg.universe_size, asof.date(), sessions)

    def decide(self, bars: dict[str, pd.DataFrame], symbols: list[str], t: pd.Timestamp,
               calendar: pd.DatetimeIndex, benchmark: str) -> Decision:
        own = {s: bars[s].loc[:t] for s in symbols if s in bars}
        bench = bars[benchmark].loc[:t] if benchmark in bars else None
        panels = Panels.from_bars(own, benchmark=bench)
        panels.universe = panels.close.notna()
        cal = calendar.union(panels.index)
        panels.meta["calendar"] = cal
        fund = None
        if self.cfg.fundamentals:
            mod, fn = self.cfg.fundamentals.split(":")
            func = getattr(importlib.import_module(mod), fn)
            kw = {}
            # Live inputs fetch prices through the SLOT's data client (its own keys). Without this they
            # built a default client from slot1's key variables, which slot2+ jobs don't hold (401).
            if getattr(self, "_data", None) is not None and _accepts(func, "prices"):
                kw["prices"] = self._data
            fund = func(panels=panels, asof=t, symbols=symbols, **kw)
        W = self.strategy.weights(panels, fund)
        if t not in W.index:
            raise ValueError(f"{self.name}: no weights row for {t.date()}")
        rb = getattr(self.strategy, "rebalance", "monthly")
        if isinstance(rb, str):
            dec = rebalance_dates(cal, rb).intersection(W.index)
            rb_name = rb
        else:
            dec = pd.DatetimeIndex(rb).intersection(W.index)
            rb_name = "custom dates"
        dec = dec[dec <= t]
        last = dec.max() if len(dec) else None
        row = W.loc[last] if last is not None else pd.Series(dtype=float)
        weights = {s: float(w) for s, w in row.items() if not (isinstance(w, float) and math.isnan(w)) and w != 0}
        # the strategy's own turnover at each past rebalance, measured as the planner measures today's trade: from the
        # book as it DRIFTED with prices since the previous rebalance (2026-12-01: target-to-target history left out
        # drift, so quality_core's normal 29.9% month-start trade met a 25% "likely bug" limit)
        hist = drifted_turnover_history(W.loc[dec[-24:]] if len(dec) else W.iloc[:0], panels.close)
        meta = fund.get("meta") if isinstance(fund, dict) else None
        sectors = meta.get("sic") if isinstance(meta, dict) and isinstance(meta.get("sic"), dict) else None
        return Decision(t, t in dec, last, weights, hist, rb_name, sectors)


class BarAdapter:
    kind = "bar"
    default_band = 0.01

    def __init__(self, cls, params: dict, cfg: LiveConfig) -> None:
        self.strategy = cls(**params)
        self.name = cls.name
        self.cfg = cfg

    def lookback(self) -> int:
        return int(getattr(self.strategy, "lookback_bars", 200)) + 25

    def symbols(self, data, t, sessions) -> list[str]:
        return list(self.strategy.symbols)

    def decide(self, bars, symbols, t, calendar, benchmark) -> Decision:
        n = int(getattr(self.strategy, "lookback_bars", 200))

        def at(d: pd.Timestamp) -> dict[str, float]:
            hist = {s: bars[s].loc[:d].tail(n) for s in symbols if s in bars}
            return dict(self.strategy.target_weights(hist, d.to_pydatetime()))

        weights = at(t)
        idx = bars[symbols[0]].loc[:t].index[-20:] if symbols and symbols[0] in bars else pd.DatetimeIndex([])
        rows = pd.DataFrame([at(d) for d in idx], index=idx).fillna(0.0) if len(idx) else pd.DataFrame()
        return Decision(t, True, t, weights, target_turnover_history(rows), "daily")


class FlattenOnly:
    """Stands in for the strategy on a kill-switch flatten: no strategy module, universe, signal or fundamentals
    is loaded (any of them failing must not stop the emergency exit); the target is empty."""
    kind = "flatten"
    default_band = RebalanceConfig.band
    strategy = None

    def lookback(self) -> int:
        return 30

    def symbols(self, data, t, sessions) -> list[str]:
        return []

    def decide(self, bars, symbols, t, calendar, benchmark) -> Decision:
        return Decision(t, False, None, {}, pd.Series(dtype=float), "kill_switch_flatten")


def load_live_strategy(name: str, params: dict, cfg: LiveConfig):
    from alpha_bot.strategies.base import get_strategy
    from alpha_bot.strategies.signal import get_signal_strategy

    _import_strategy_modules()
    try:
        return SignalAdapter(get_signal_strategy(name), params, cfg)
    except KeyError:
        pass
    try:
        return BarAdapter(get_strategy(name), params, cfg)
    except KeyError:
        raise KeyError(f"No registered SignalStrategy or Strategy named {name!r}") from None


# ====================================================================== engine
def account_identity_problem(expected: str | None, actual: str | None, slot: str | None) -> str | None:
    """Why the connected account can't be this slot's (None = OK). Fails CLOSED (pre-flight 2026-11-02 L1): with
    an `account:` pin, a missing or empty broker `account_number` halts too (Alpaca always returns it; every
    slot in config/paper_slots.yml is pinned). No pin: nothing to check."""
    if not expected:
        return None
    if not actual:
        return f"broker returned no account_number; slot {slot} expects {expected} (pin fails closed)"
    if actual != expected:
        return f"connected to account {actual}, slot {slot} expects {expected}"
    return None


class RunAbort(Exception):
    pass


def previous_strategy_holdings(state_dir: Path, strategy: str, positions: dict[str, float], broker: Any,
                                cfg: SafeguardConfig | None = None) -> dict[str, Any] | None:
    """Evidence that the slot SWITCHED strategy (2026-11-29, slot2 stmom -> SB-3), or None.

    Only asked for a strategy with no trade of its own yet (its first run). The evidence is explicit and
    auditable: another strategy's state file in this slot's state dir (never a ``.dry-run`` copy), the most
    recent one by baseline time, whose own expected positions (its baseline plus the recorded fills of its
    pending orders, all terminal) match the broker's positions as reconciliation requires. Positions that no
    previous state accounts for are NOT a switch: the run stays a plain bootstrap, with its own limit."""
    if not positions:
        return None
    best: tuple[str, Path, dict] | None = None
    for f in sorted(Path(state_dir).glob("*.json")):
        if f.name.endswith(".dry-run.json") or f.name == f"{strategy}.json":
            continue
        try:
            st = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(st, dict) or not isinstance(st.get("strategy"), str) or st["strategy"] == strategy:
            continue
        base = st.get("baseline")
        if not isinstance(base, dict) or not isinstance(base.get("positions"), dict) or not base.get("as_of"):
            continue
        if best is None or str(base["as_of"]) > best[0]:
            best = (str(base["as_of"]), f, st)
    if best is None:
        return None
    _, f, st = best
    expected = {k: float(v) for k, v in st["baseline"]["positions"].items()}
    pend = st.get("pending")
    for cid in (pend or {}).get("orders", []):
        info = broker.get_order_by_client_id(cid)
        if info is None:
            continue
        if not info.is_terminal:
            return None                       # the previous strategy's trade is still working: no switch now
        expected[info.symbol] = expected.get(info.symbol, 0.0) + info.signed_filled_qty
    expected = {k: q for k, q in expected.items() if abs(q) > 1e-12}
    _, bad = reconcile_positions(expected, positions, cfg)
    if bad:
        return None
    return {"from_strategy": st["strategy"], "state_file": f.name, "baseline_as_of": st["baseline"]["as_of"],
            "positions": len(expected)}


def kill_switch(state_dir: Path) -> str | None:
    """'halt' / 'flatten' / None. Fails CLOSED: any other non-empty value (env var or KILL_SWITCH file),
    e.g. 'true', '1', 'stop', means 'halt'. A recognized 'flatten' from either source wins over 'halt'."""
    vals = [os.environ.get("ALPHA_BOT_KILL_SWITCH", "").strip().lower()]
    f = Path(state_dir) / "KILL_SWITCH"
    if f.exists():
        vals.append(f.read_text().strip().lower() or "halt")
    vals = [v for v in vals if v]
    if not vals:
        return None
    if "flatten" in vals:
        return "flatten"
    return "halt"


class LiveEngine:
    def __init__(self, cfg: LiveConfig, broker: ExecutionBroker, data, log=print, live_auth=None) -> None:
        if not getattr(broker, "paper", False):
            # a live broker only behind every lock (execution/live_locks.py) AND a config those locks approved;
            # the live hooks (circuit breaker, live pre-trade gate) are in execution/live_mode.LiveModeEngine
            from alpha_bot.execution.live_locks import LiveAuthorization
            if not isinstance(live_auth, LiveAuthorization) or not getattr(self, "LIVE_CAPABLE", False):
                raise RuntimeError("LiveEngine refuses non-paper brokers")
            bad = live_auth.problems_for(cfg)
            if bad:
                raise RuntimeError("LiveEngine refuses this live config: " + "; ".join(bad))
        self.cfg = cfg
        self.broker = broker
        self.data = data
        self.log = log or (lambda _m: None)
        self.checks = CheckSet()
        self.report: dict[str, Any] = {}
        self._prev_intents: dict[str, dict] = {}     # pending-order records of the run reconciled this time
        self._reject_codes: dict[str, int] = {}      # client order id -> HTTP status of its 4xx rejection this run
        self._veh = Resolution()                      # execution vehicles of this run (empty = identity)

    # -------------------------------------------------------------- helpers
    def _alert(self, state: dict, msg: str) -> None:
        stamp = datetime.now(NY).isoformat(timespec="seconds")
        state.setdefault("alerts", []).append({"time": stamp, "message": msg})
        self.report.setdefault("alerts", []).append(msg)
        p = Path(self.cfg.report_dir) / "alerts.log"
        if self.cfg.execute:
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("a") as fh:
                fh.write(f"{stamp} [{self._tag()}] {msg}\n")
        self.log(f"ALERT: {msg}")

    def _tag(self) -> str:
        return f"{self.cfg.slot}/{self.cfg.strategy}" if self.cfg.slot else self.cfg.strategy

    def _runs_log(self, status: str, detail: str) -> None:
        p = Path(self.cfg.report_dir) / "runs.log"
        p.parent.mkdir(parents=True, exist_ok=True)
        mode = "execute" if self.cfg.execute else "dry-run"
        run_id = os.environ.get("GITHUB_RUN_ID")
        with p.open("a") as fh:
            fh.write(f"{datetime.now(NY).isoformat(timespec='seconds')} {self.cfg.strategy} {mode} {status}: "
                     f"{detail}{f' run={run_id}' if run_id else ''}\n")

    def _kill_switch_stand_down(self, ks: str, today: date, live: bool, why: str | None,
                                postopen: bool = False) -> dict[str, Any]:
        """The kill switch (``halt``, or ``flatten`` on a run that submits nothing: the day already completed, the
        window is closed, or the session is under way) with orders possibly resting for today: while the session
        has not closed (`live`: before the open, for the opening auction; after it, the morning's fractional ``day``
        legs, the post-open pass ``-bp`` / ``-sp`` and its top-up ``-bq``, audit H1 2026-12-27), cancel THIS slot +
        strategy + fill day's own open orders (ids with `cid_prefix`; a foreign order is never touched; under
        ``flatten`` only the buys: a resting sell lowers exposure and may be the flatten's own, and a re-run must
        not undo it) and say what was cancelled in the report and the run log (`postopen`: the post-open log, never
        the morning's runs.log). After the close there is nothing to cancel (``day`` orders expired). Never changes
        the state. A failed cancel is an error (the order may fill); the next run tries again."""
        cfg, rep = self.cfg, self.report
        log = self._postopen_log if postopen else self._runs_log
        reason = f"kill switch = {ks}" + (f" ({why})" if why else "")
        if not live:
            reason += "; the session is closed today, so no orders of today rest: nothing to cancel"
            log("noop", reason)
            rep.update(status="noop", reason=reason)
            return rep
        prefix = cid_prefix(today, cfg.strategy, cfg.slot)
        since = datetime.combine(today - timedelta(days=1), time(12, 0), NY)
        mine = [o for o in self.broker.get_orders(after=since, status="open")
                if (o.client_order_id or "").startswith(prefix) and not o.is_terminal]
        if ks == "flatten":     # a sell reduces exposure and may be the flatten's own: a later run never undoes it
            mine = [o for o in mine if o.side != "sell"]
        done: list[str] = []
        failed: dict[str, str] = {}
        for o in mine:
            try:
                self.broker.cancel_order(o.id)
                done.append(o.client_order_id)
            except BrokerError as e:
                failed[o.client_order_id] = str(e)[:300]
        rep["kill_switch_cancelled"] = done
        reason += (f"; cancelled {len(done)} own open order(s) for {today}: {', '.join(done)}" if done else
                   f"; no own open {'buy ' if ks == 'flatten' else ''}orders for {today} to cancel")
        if failed:
            rep["kill_switch_cancel_failed"] = failed
            msg = f"{reason}; could not cancel {len(failed)} (they may still fill): {failed}"
            log("error", msg)
            self.log(f"ALERT: {msg}")
            rep.update(status="error", error=msg, reason=reason)
            return rep
        log("noop", reason)
        rep.update(status="noop", reason=reason)
        return rep

    # -------------------------------------------------------------- kill-switch flatten (needs only the broker)
    def _flatten_not_a_stop(self, why: str, names: set[str] | None = None) -> None:
        """Kill-switch flatten: failed checks so far (all, or only `names`) stay in the report, listed under
        ``flatten.not_a_stop``, but no longer halt, abort or freeze: the emergency exit sells anyway."""
        out = []
        for c in self.checks.checks:
            if not c.ok and c.action != "none" and (names is None or c.name in names):
                self.report.setdefault("flatten", {}).setdefault("not_a_stop", []).append(
                    f"{c.name}{'[' + c.symbol + ']' if c.symbol else ''} ({c.action}): {c.detail}"[:300])
                c = Check(c.name, False, "none", f"{c.detail} (kill-switch flatten: {why})", c.symbol)
            out.append(c)
        self.checks.checks = out

    def _flatten_reconcile(self, state: dict, positions: dict[str, float], fill_day: pd.Timestamp, now: datetime):
        """`_reconcile` for a flatten: a mismatch, an unknown or a stale order is alerted and reported as always,
        but the BROKER's positions are what gets sold. Returns (previous fills, sellable shares): held minus what
        open sell orders other than this fill day's own (stale / foreign) may still sell, so never a short."""
        prev = None
        try:
            prev = self._reconcile(state, positions, fill_day, now)
        except Exception as e:  # noqa: BLE001 - not being able to reconcile must not stop the exit either
            self.checks.add(Check("reconciliation", False, "halt", f"could not reconcile ({type(e).__name__}: {e})"))
            self._alert(state, f"kill-switch flatten: reconciliation failed ({type(e).__name__}: {e})"[:300])
        self._flatten_not_a_stop("reported; the broker's positions are sold")
        own = cid_prefix(fill_day.date(), self.cfg.strategy, self.cfg.slot)
        sellable = dict(positions)
        for o in self.broker.get_orders(status="open"):
            if o.side == "sell" and o.symbol in sellable and not (o.client_order_id or "").startswith(own):
                sellable[o.symbol] = max(sellable[o.symbol] - max(float(o.qty) - float(o.filled_qty or 0.0), 0.0), 0.0)
        return prev, sellable

    def _flatten_prices(self, positions: dict[str, float], prices: dict[str, float],
                        marks: dict[str, float | None]) -> dict[str, float]:
        """Sizing prices of a flatten: every usable close (a stale one too: the limit is then only a floor), and
        for a held name without one the broker's own mark per share (``flatten.priced_at_broker_mark``)."""
        out = {s: px for s, px in prices.items() if px is not None and math.isfinite(px) and px > 0}
        by_mark = []
        for s, q in positions.items():
            mv = marks.get(s)
            if s not in out and q > 1e-12 and mv is not None and math.isfinite(mv) and mv > 0:
                out[s] = float(mv) / q
                by_mark.append(s)
        if by_mark:
            self.report.setdefault("flatten", {})["priced_at_broker_mark"] = sorted(by_mark)
        return out

    def _flatten_unpriced(self, state: dict, plan, held: dict[str, float], sellable: dict[str, float],
                          prices: dict[str, float], assets: dict, frozen: set[str], rcfg: RebalanceConfig,
                          fill_day: pd.Timestamp) -> None:
        """A held name with no close and no broker mark: a market policy needs no price, so its sell is still sent
        (whole shares at the open + the fractional rest); a collar policy can't build a limit, so it is not sold.
        Every held name the plan does not sell is listed in ``flatten.unsold`` and alerted once."""
        info = self.report.setdefault("flatten", {})
        market = self.cfg.policy_for("kill_switch_flatten").mode == "market"
        for s in sorted(sellable):
            q = sellable[s]
            if s in frozen or s in prices or q <= 1e-9 or not market:
                continue
            whole = float(math.floor(q + 1e-9))
            whole = whole - 1.0 if whole > q + 1e-12 else whole
            a = assets.get(s)
            if whole >= 1:
                plan.orders.append(PlannedOrder(s, Side.SELL, whole, "opg", 0.0, "w"))
            if q - whole > 1e-9 and a is not None and a.fractionable and rcfg.order_style != "opg_whole":
                plan.orders.append(PlannedOrder(s, Side.SELL, q - whole, "day", 0.0, "f"))
            info.setdefault("unpriced_market", []).append(s)
        selling = {o.symbol for o in plan.orders}
        why = {k.symbol: k.reason for k in plan.skipped}
        for s in sorted(s for s, q in held.items() if q > 1e-9 and s not in selling):
            r = why.get(s) or ("another open sell order covers it" if sellable.get(s, 0.0) <= 1e-9 else "no order")
            info.setdefault("unsold", {})[s] = r
            self._alert_once(state, "flatten_unsold", s, fill_day, f"kill-switch flatten: {s} not sold ({r})")

    # -------------------------------------------------------------- main
    def run(self) -> dict[str, Any]:
        cfg = self.cfg
        spath = state_path(cfg.state_dir, cfg.strategy)
        try:
            return self._run(spath)
        except Exception as e:  # noqa: BLE001 - always leave a report and a consistent state
            msg = f"run failed: {type(e).__name__}: {e}"
            self.report.update(status="error", error=msg, traceback=traceback.format_exc(limit=6))
            if isinstance(e, StateSchemaNewer) and cfg.execute:
                try:   # visible to the monitor and health; the engine refuses on every run regardless
                    from alpha_bot.monitor.flags import HALT_FILE, write_flag

                    write_flag(cfg.state_dir, HALT_FILE, {"since": _time.strftime("%Y-%m-%d"),
                                                          "alerts": [SCHEMA_FLAG_ALERT], "reason": str(e),
                                                          "set_by": "engine"})
                except Exception as e3:  # noqa: BLE001
                    self.log(f"could not write the HALT_SAFE flag: {e3}")
            if cfg.execute:
                try:   # reload the last good state from disk; only add the alert
                    st = load_state(spath, cfg.strategy, cfg.params)
                    self._alert(st, msg)
                    save_state(spath, st)
                except Exception as e2:  # noqa: BLE001
                    self.log(f"could not record alert in state: {e2}")
            else:
                self.log(msg)
            self.report["checks"] = [c.as_dict() for c in self.checks.checks]
            if self.report.get("phase") == "postopen":    # never the morning's report / runs.log record
                if cfg.execute:
                    self._postopen_log("error", msg)
                r = {**self.report, "fill_date": f"{self.report['fill_date']}{po.REPORT_SUFFIX}",
                     "session": self.report["fill_date"]}
                write_report(r, cfg.report_dir, dry_run=not cfg.execute)
                return self.report
            self._runs_log("error", msg)
            if self.report.get("fill_date"):
                write_report(self.report, cfg.report_dir, dry_run=not cfg.execute)
            return self.report

    def _run(self, spath: Path) -> dict[str, Any]:
        cfg, broker = self.cfg, self.broker
        rep = self.report
        rep.update(strategy=cfg.strategy, slot=cfg.slot, params=cfg.params,
                   mode="execute" if cfg.execute else "dry-run", order_policy=policy_dict(cfg.order_policy),
                   generated_at=datetime.now(NY).isoformat(timespec="seconds"), orders=[], skipped=[],
                   alerts=[], notes=[], run_id=os.environ.get("GITHUB_RUN_ID"))

        # 1. clock / calendar / window ------------------------------------------------
        clock = broker.get_clock()
        now = (cfg.now or clock.timestamp).astimezone(NY)
        today = now.date()
        cal = broker.get_calendar(today - timedelta(days=int(self._lookback_days())), today + timedelta(days=45))
        sessions = pd.DatetimeIndex(sorted(pd.Timestamp(s.date) for s in cal))
        is_session = pd.Timestamp(today) in sessions
        sess = next((s for s in cal if s.date == today), None)
        phase = cfg.phase
        if phase == "auto":      # after the open and before the post-open window ends: the post-open pass
            phase = "postopen" if (sess is not None and now >= sess.open.astimezone(NY)
                                   and now < po.window(sess.open, sess.close)[1]) else "morning"
        if phase == "postopen":
            done = self._postopen(spath, now, sessions, sess)
            if done is not None:
                return done
        in_window = is_session and cfg.window_start <= now.time() < cfg.window_end and not clock.is_open
        if is_session and now.time() < cfg.window_end and not clock.is_open:
            fill_day = pd.Timestamp(today)
        else:
            fill_day = sessions[sessions > pd.Timestamp(today)].min()
        t = sessions[sessions < fill_day].max()
        rep.update(now=now.isoformat(timespec="seconds"), fill_date=str(fill_day.date()), decision_date=str(t.date()),
                   in_window=bool(in_window))
        why_not = None
        if not is_session:
            why_not = f"{today} is not a trading day"
        elif not in_window:
            why_not = (f"{now:%H:%M} ET is outside the OPG submission window "
                       f"[{cfg.window_start:%H:%M}, {cfg.window_end:%H:%M})")
        # The kill switch is read BEFORE every no-op below (review 2026-12-20): set after the morning's submission,
        # it was never seen ("already ran today") and the resting opening orders filled at the open.
        ks = kill_switch(cfg.state_dir)
        rep["kill_switch"] = ks
        # orders of today may rest until the close: the opening auction's before the open, the morning's fractional
        # `day` legs and the post-open pass's after it (audit H1 2026-12-27: `halt` after the open cancelled nothing)
        live_session = bool(is_session and sess is not None and now < sess.close.astimezone(NY))
        if cfg.execute and why_not:
            if ks:
                return self._kill_switch_stand_down(ks, today, live_session, why_not)
            self._runs_log("noop", why_not)
            rep.update(status="noop", reason=why_not)
            return rep
        if why_not:
            rep["notes"].append(f"dry-run: {why_not}; planning for the next session {fill_day.date()}")

        state = load_state(spath, cfg.strategy, cfg.params)
        completed = cfg.execute and state.get("last_completed") == str(fill_day.date())
        if cfg.execute and (ks == "halt" or (ks and completed)):
            # the day stays completed: no later run re-submits, with the switch still on or released
            return self._kill_switch_stand_down(ks, today, live_session,
                                                f"already completed for {fill_day.date()}" if completed else None)
        if completed:
            self._runs_log("noop", f"already completed for {fill_day.date()}")
            rep.update(status="noop", reason="already ran today")
            return rep
        if ks == "halt":
            self._runs_log("noop", "kill switch: halt")
            rep.update(status="noop", reason="kill switch = halt")
            return rep
        hold = read_hold(cfg.state_dir)          # monitor HALT_SAFE / DEGRADE flag
        resync = resync_requested(cfg.state_dir)
        rep["monitor_hold"] = hold

        state["runs"] = state.get("runs", 0) + 1
        # The flatten is decided HERE (review 2026-12-20), not after reconciliation, the universe, the data checks
        # and `decide`: a mismatch (halted), a stale benchmark bar (aborted) or a failing strategy / feed (error)
        # each left the emergency exit with 0 orders, every day. Only the account-identity check still stops it.
        flat = ks == "flatten"
        strat = FlattenOnly() if flat else load_live_strategy(cfg.strategy, cfg.params, cfg)
        rcfg = self._rebalance_config(strat)
        scfg = cfg.safeguards
        rep.update(strategy_kind=strat.kind, rebalance_config=config_dict(rcfg))

        # 2. account + reconciliation ---------------------------------------------------
        acct = broker.get_account()
        bpos = broker.get_positions()
        positions = {s: p.qty for s, p in bpos.items()}
        self._marks = {s: p.market_value for s, p in bpos.items()}    # the broker's own marks (corporate actions)
        rep["account"] = {"equity": acct.equity, "cash": acct.cash, "buying_power": acct.buying_power,
                          "last_equity": acct.last_equity, "account_number": acct.account_number}
        bad_acct = account_identity_problem(cfg.expected_account, acct.account_number, cfg.slot)
        if bad_acct:
            # wrong keys for this slot: never reconcile or trade against another slot's account
            self.checks.add(Check("account_identity", False, "halt", bad_acct))
            rep["status"] = "halted"
            return self._finish(state, spath, rep, complete=False)
        sellable = positions
        if flat:    # the broker's positions win: a mismatch is reported, not a reason to keep holding them
            prev_fills, sellable = self._flatten_reconcile(state, positions, fill_day, now)
        else:
            prev_fills = self._reconcile(state, positions, fill_day, now)
        if self.checks.aborted:
            rep["status"] = "halted"
            return self._finish(state, spath, rep, complete=False)
        self._alert_if_repairs_exhausted(state, fill_day)
        overdrawn = acct.cash < -OVERDRAFT_TOL and ks != "flatten"
        veh = self._vehicles(state, positions)      # identity (no broker call) without a map
        if not overdrawn and not veh.transitions and self._reconcile_only_day(strat, state, sessions, t, fill_day,
                                                                               ks, hold, resync):
            return self._light_run(state, spath, acct, positions, prev_fills, sessions, t, rcfg,
                                   getattr(strat.strategy, "rebalance", "monthly"))

        # 3. data ---------------------------------------------------------------------
        try:
            symbols = strat.symbols(self.data, t.date(), sessions)
        except Exception as e:  # noqa: BLE001
            self.checks.add(Check("universe", False, "abort", f"universe/symbol load failed: {e}"))
            rep["status"] = "aborted"
            return self._finish(state, spath, rep, complete=False)
        bench = scfg.benchmark
        need = sorted(set(symbols) | set(positions) | {bench} | set(veh.active.values()))
        start = sessions[sessions <= t][-strat.lookback():].min() if len(sessions) else t
        try:
            bars = self.data.daily_bars(need, start.date(), t.date(), "all")
        except Exception as e:  # noqa: BLE001
            self.checks.add(Check("data_fetch", False, "abort", f"bar download failed: {e}"))
            if not flat:
                rep["status"] = "aborted"
                return self._finish(state, spath, rep, complete=False)
            bars = {}
        rep["universe_size"] = len(symbols)
        self.checks.extend(check_data(bars, need, t.date(), scfg, self.data.corporate_action_symbols))
        if flat:    # stale / missing / implausible bars (the benchmark's too) price a sell, they never stop it
            self._flatten_not_a_stop("sold at the last usable close or the broker's mark")
        if self.checks.aborted:
            rep["status"] = "aborted"
            return self._finish(state, spath, rep, complete=False)
        prices = {s: float(df["close"].loc[:t].iloc[-1]) for s, df in bars.items() if len(df.loc[:t])}
        if flat:
            prices = self._flatten_prices(positions, prices, self._marks)
        try:
            hold = self._hold_after_prices(state, acct, positions, prices, t, hold)
        except Exception as e:  # noqa: BLE001 - a hold never stops a flatten, so neither does a failing hold check
            if not flat:
                raise
            rep["notes"].append(f"kill-switch flatten: hold check failed ({type(e).__name__}: {e})"[:300])

        self._record_previous_fills(state, prev_fills)

        # 4. strategy decision ----------------------------------------------------------
        dec = strat.decide(bars, symbols, t, sessions, bench)
        rep["decision"] = {"rebalance": dec.rebalance, "is_decision_day": dec.is_decision_day,
                           "last_decision": str(dec.last_decision.date()) if dec.last_decision is not None else None,
                           "n_targets": len(dec.weights), "gross": sum(abs(w) for w in dec.weights.values())}
        lt = state.get("last_target")
        reason = None
        targets = map_weights(dec.weights, veh.active)    # signal → traded symbols (identity without a map)
        if veh.enabled:
            rep["vehicles"]["signal_weights"] = dict(dec.weights)
            rep["vehicles"]["prices"] = {x: prices.get(x) for x in sorted(set(veh.configured) |
                                                                           set(veh.configured.values()))}
        if ks == "flatten":
            reason, targets = "kill_switch_flatten", {}
        elif lt is not None and lt.get("fill_date") == str(fill_day.date()):
            reason = lt.get("reason") or "rerun"     # same-day re-run after a crash: resume the same trade
        elif overdrawn:
            reason = "raise_cash"                    # F3: cash < 0: sell just enough to restore it, then repair
        elif lt is None:
            # first trade of this strategy: enter the latest target; out of another strategy's book = a switch
            switch = previous_strategy_holdings(cfg.state_dir, cfg.strategy, positions, broker, scfg)
            reason = "strategy_switch" if switch else "bootstrap"
            if switch:
                rep["strategy_switch"] = switch
        elif dec.is_decision_day:
            reason = "rebalance_day"
        elif not lt.get("complete", True) and self._repairs_left(lt):
            reason = "repair"
        elif state.get("held") or resync:
            reason = "resume"                        # catch up a trade skipped by a hold or a missed session
        elif missed_rebalance(lt, dec.last_decision, dec.rebalance, state.get("last_completed")):
            # 2026-12-01: the month-start trade aborted (slot3) / never ran (slot6), so the strategy's latest decision
            # was never traded; without this the slot held the old book for a whole month
            reason = "resume"
            rep["notes"].append(f"catching up the {dec.rebalance} rebalance of {dec.last_decision.date()}: the last "
                                f"trade's decision was {lt.get('decision_date')}")
        elif veh.transitions:
            reason = "vehicle_transition"            # rotate a held symbol the vehicle map no longer targets
        rep["trade_reason"] = reason
        if reason is None:
            rep["notes"].append(f"not a rebalance day ({dec.rebalance}; last decision "
                                f"{rep['decision']['last_decision']}): holding")
            rep["status"] = "ok"
            self._performance(state, acct, positions, prices, t, rcfg)
            return self._finish(state, spath, rep, complete=True)

        # 5. validation, risk, plan -----------------------------------------------------
        assets = broker.get_assets(sorted(set(targets) | set(positions)))
        etfs = {s for s, a in assets.items() if is_etf(a.name)}
        self.checks.extend(validate_weights(targets, etfs, scfg))
        sector = check_sector_concentration(targets, dec.sectors, scfg)      # log only: never blocks an order
        if sector is not None:
            self.checks.add(sector)
        if self.checks.aborted:
            rep["status"] = "aborted"
            return self._finish(state, spath, rep, complete=False)
        approved = RiskManager(RiskLimits(max_position_weight=1.0, max_gross_exposure=scfg.max_gross)).apply(targets)
        for s in sorted(set(approved) | set(positions)):
            a = assets.get(s)
            if a is None or not a.tradable:
                self.checks.add(Check("asset_tradable", False, "freeze", "not tradable / unknown asset", s))
        view, known = self._corporate(state, positions, assets, prices, approved, fill_day,
                                         flatten=reason == "kill_switch_flatten")
        if flat:    # never short: shares another open sell (stale / foreign) may still sell are left to it
            view = ca.View(dict(sellable))
        for sig in sorted(self.checks.frozen & set(veh.active)):   # bad signal data must not drive the vehicle
            self.checks.add(Check("vehicle_signal_frozen", False, "freeze",
                                  f"signal symbol {sig} failed a data/asset check", veh.active[sig]))
        frozen = self.checks.frozen
        events = set(known)     # dead / ex-date-today names: the overdraft cure never sells these (below)
        # a split ex-date (one day) or a dead held position (permanent) is a known event, not broken data: freezing
        # it never aborts the other names (an abort would repeat every day without fixing anything)
        # ...but many "dead" names at once looks like a broken asset list, not corporate actions: keep the abort
        if len(known) > DEAD_EXEMPT_MAX:
            known = set()
        self.checks.add(check_frozen_weight(approved, frozen - known, scfg))
        if self.checks.aborted:
            rep["status"] = "aborted"
            return self._finish(state, spath, rep, complete=False)

        # ONE price time (2026-11-18): equity = cash + holdings at the decision close, the prices the planner weighs
        # at; not the broker's extended-hours `acct.equity` (see `decision_marks`). The capital-cap offset and the
        # buying-power offset use the same basis, so cash + holdings = the capped equity at those prices.
        eq_ref = acct.cash + sum(self._plan_marks.values())
        basis = "decision_close"
        if not (math.isfinite(eq_ref) and eq_ref > 0):      # never: fall back to the broker's figure, as before
            eq_ref, basis = acct.equity, "broker"
        if flat and not (math.isfinite(eq_ref) and eq_ref > 0):     # overdrawn past the holdings: still sell them
            eq_ref, basis = max(sum(v for v in self._plan_marks.values() if math.isfinite(v)), 1.0), "holdings"
        cap = self._sizing_cap()
        equity = eq_ref if cap is None else min(eq_ref, cap)
        offset = eq_ref - equity
        cash = acct.cash - offset
        # corporate actions (execution/corpactions.py): live-equivalent shares + equity; identity without one
        plan_equity = equity + view.equity_adj if equity + view.equity_adj > 0 else equity
        plan = plan_rebalance(approved, view.positions, prices, plan_equity, cash,
                              fractionable={s: a.fractionable for s, a in assets.items()}, cfg=rcfg, frozen=frozen,
                              buying_power=acct.buying_power - offset, sell_caps=view.sell_caps)
        if reason == "raise_cash":      # real cash from real shares; never a dead / ex-date-today one
            # a name frozen only for its data (stale price, big move) is still sold, as before the corporate-action
            # change; the cure sizes on the prior close with a haircut (rebalance.raise_cash_plan)
            plan = raise_cash_plan({s: q for s, q in positions.items() if s not in events}, prices, cash, equity)
            rep["notes"].append(f"raise_cash: cash {acct.cash:,.2f} < 0; selling "
                                f"{[(o.symbol, o.qty) for o in plan.orders]} to restore it (allowed even under a "
                                f"monitor hold); the target trade resumes as a repair")
        if flat:
            self._flatten_unpriced(state, plan, positions, view.positions, prices, assets, frozen, rcfg, fill_day)
        unvalued = getattr(self, "_unvalued", None) or []
        if (cfg.capital_cap is not None and unvalued and reason not in ("kill_switch_flatten", "raise_cash")
                and any(o.side is Side.BUY for o in plan.orders)):
            # a position with no close and no broker mark counts as $0 above, which understates what is deployed
            # by exactly that position: the cap can't be evaluated, so no new buys (fail closed, review 2026-12-20)
            self.checks.add(Check("capital_cap_unmarked", False, "abort",
                                  f"held {unvalued} have no usable price or broker market value: capital_cap "
                                  f"${cfg.capital_cap:,.2f} can't be evaluated, new buys are held"))
            rep["status"] = "aborted"
            return self._finish(state, spath, rep, complete=False)
        gross_now = sum(abs(q) * prices.get(s, 0.0) for s, q in positions.items()) / equity
        boot = sum(approved.values()) if reason in ("bootstrap", "strategy_switch") else (
            gross_now if reason == "kill_switch_flatten" else None)
        held = gross_now if reason == "strategy_switch" else None
        lim = turnover_limit(dec.turnover_history, scfg, bootstrap_gross=boot, held_gross=held)
        if held is not None:
            rep.setdefault("strategy_switch", {}).update(gross_held=held, gross_target=boot)
        if veh.transitions and reason not in ("kill_switch_flatten", "raise_cash"):
            # a vehicle rotation sells the old symbol and buys its replacement: 2 × its value on top of the bug
            # guard sized on the strategy's own trading (the hard cap still bounds everything else)
            rot = 2 * sum(abs(x["qty"]) * prices.get(x["held"], 0.0) for x in veh.transitions) / equity
            rep["vehicles"]["transition_turnover"] = rot
            lim += rot
        if reason in ("rebalance_day", "resume") and not veh.enabled:
            # an earlier decision never traded (its morning failed): this trade covers more than one decision
            try:
                up = catch_up_limit(lt, approved, dec.turnover_history, t, {s: df["close"] for s, df in bars.items()},
                                    state.get("last_completed"), held=bool(state.get("held")), cfg=scfg)
            except (TypeError, ValueError, KeyError, AttributeError) as e:      # damaged state: the normal limit stands
                up = None
                rep["notes"].append(f"catch-up turnover limit not computed ({type(e).__name__}: {e})"[:200])
            if up is not None and up[0] > lim:
                rep["notes"].append(f"turnover limit {lim:.1%} raised to {up[0]:.1%} for this trade: the decisions of "
                                    f"{', '.join(up[1])} never traded (last trade: decision of {lt['decision_date']})")
                lim = up[0]
        if reason != "kill_switch_flatten" and lt and not lt.get("complete", True) and lt.get("turnover_limit"):
            # the last trade is unfinished (e.g. a bootstrap whose collared legs all expired unfilled): this run
            # completes it, so it may use that trade's limit; the limit is carried until the trade completes
            lim = max(lim, float(lt["turnover_limit"]))
        self.checks.extend(check_orders(plan, positions, cash, etfs, lim, scfg))
        if flat:    # sells only, each capped at the shares held (the oversell check stays): a mis-valued equity
            self._flatten_not_a_stop("sells are capped at the shares held", {"turnover"})   # can't stop the exit
        rep["plan"] = {"turnover": plan.turnover, "turnover_limit": lim, "buy_notional": plan.buy_notional,
                       "sell_notional": plan.sell_notional, "buy_scale": plan.buy_scale, "notes": plan.notes,
                       "effective_targets": plan.effective_targets, "equity_used": plan_equity}
        if basis != "decision_close" or abs(eq_ref - acct.equity) > 0.005:     # the two price times disagree
            rep["plan"]["equity_basis"] = {"basis": basis, "decision_close_equity": eq_ref,
                                           "broker_equity": acct.equity, "broker_last_equity": acct.last_equity}
        rep["skipped"] = [s.__dict__ for s in plan.skipped]
        if self.checks.aborted:
            rep["status"] = "aborted"
            rep["orders"] = [self._order_row(o, None, "not submitted (aborted)", self._spec(o, prices, reason))
                             for o in plan.orders]
            return self._finish(state, spath, rep, complete=False)

        if hold and reason not in ("kill_switch_flatten", "raise_cash"):   # monitor hold: submit nothing
            prev = state.get("held") or {}
            state["held"] = {"since": prev.get("since") or str(fill_day.date()), "tier": hold["tier"],
                             "alerts": hold["alerts"], "skipped_reason": reason, "last": str(fill_day.date())}
            rep.update(status="held", reason=f"monitor {hold['tier']}: {', '.join(hold['alerts']) or 'flag set'}")
            rep["orders"] = [self._order_row(o, None, f"not submitted (monitor {hold['tier']})",
                                             self._spec(o, prices, reason)) for o in plan.orders]
            self._performance(state, acct, positions, prices, t, rcfg)
            return self._finish(state, spath, rep, complete=True)

        # 6. idempotent submission ------------------------------------------------------
        # MR-7: the cost-log quotes (network) are fetched BEFORE the last clock check, so a slow quote API can
        # only make the run abort cleanly, never submit after the OPG cutoff
        # telemetry needs the same quotes on every slot; only cost_log slots store them in the pending record
        tel_info = self._cost_info(bars, [o.symbol for o in plan.orders], prices, t) \
            if cfg.cost_log or (cfg.telemetry and cfg.execute) else {}
        cost_info = tel_info if cfg.cost_log else {}
        if cfg.execute and not self._still_in_window():
            self.checks.add(Check("submission_window", False, "abort",
                                  f"OPG window closed before submission ({cfg.window_end:%H:%M} ET); retry next run"))
            rep["status"] = "aborted"
            return self._finish(state, spath, rep, complete=False)
        policy = cfg.policy_for(reason)
        rep["order_policy_used"] = policy_dict(policy)
        prefix = cid_prefix(fill_day.date(), cfg.strategy, cfg.slot)
        since = datetime.combine(fill_day.date() - timedelta(days=1), time(12, 0), NY)
        existing = {o.client_order_id: o for o in broker.get_orders(after=since)
                    if o.client_order_id.startswith(prefix)}
        # limits are collared around the sizing price (= the prior close, which plan_rebalance sized at)
        intents = [(client_order_id(fill_day.date(), cfg.strategy, o.symbol, o.side, o.leg, cfg.slot), o,
                    self._spec(o, prices, reason)) for o in plan.orders]
        planned = list(intents)                 # telemetry: quantities before the buying-power clip
        intents, clip = self._clip_to_buying_power(intents, existing, acct, offset, prices)
        same_day_clip = bool(lt and lt.get("fill_date") == str(fill_day.date()) and lt.get("bp_clipped"))
        intents = self._defer_legs(state, intents, existing, clip, fill_day)
        po_syms = self._postopen_symbols(lt, clip, reason, fill_day, intents)   # any leg sent: a pass is due
        extra = self._final_order_checks(intents, existing, positions, prices, acct)    # live only; paper: []
        if extra:
            self.checks.extend(extra)
            if flat:    # sells only lower the holdings: what is left above the cap is no reason to keep all of it
                self._flatten_not_a_stop("a sell-only list never adds exposure", {"live_capital_cap"})
            if self.checks.aborted:     # refused before any intent is saved or any order sent
                rep["status"] = "aborted"
                rep["orders"] = [self._order_row(o, cid, "not submitted (aborted)", spec) for cid, o, spec in intents]
                return self._finish(state, spath, rep, complete=False)
        error = None
        sent_at: dict[str, tuple] = {}          # telemetry: cid -> (submit time, ack time); observation only
        if cfg.execute:
            pend = state.get("pending") if (state.get("pending") or {}).get("fill_date") == str(fill_day.date()) \
                else {"fill_date": str(fill_day.date()), "orders": {}}
            if rep.get("deferred"):
                pend.setdefault("deferred", {}).update({d["client_order_id"]: d for d in rep["deferred"]})
            for cid, o, spec in intents:
                pend["orders"].setdefault(cid, {"symbol": o.symbol, "side": o.side.value, "qty": o.qty,
                                                "tif": o.time_in_force, "leg": o.leg, "order_type": spec.order_type,
                                                "limit_price": spec.limit_price, **cost_info.get(o.symbol, {})})
            for cid, x in existing.items():     # B3: a racing runner's orders for this fill day (own ids): adopted
                pend["orders"].setdefault(cid, {"symbol": x.symbol, "side": x.side, "qty": float(x.qty),
                                                "tif": x.time_in_force, "leg": cid.rsplit("-", 1)[-1][1:],
                                                "order_type": x.order_type, "limit_price": x.limit_price,
                                                "adopted": True})
            state["pending"] = pend
            state["last_target"] = {"decision_date": str(t.date()), "fill_date": str(fill_day.date()),
                                    "weights": approved, "complete": False, "reason": reason,
                                    "repair_attempts": ((lt or {}).get("repair_attempts", 0)
                                                        + (0 if (lt or {}).get("partial_only") else 1))
                                    if reason == "repair" else 0,
                                    "partial_repairs": ((lt or {}).get("partial_repairs", 0)
                                                        + (1 if (lt or {}).get("partial_only") else 0))
                                    if reason == "repair" else 0, "turnover_limit": lim}
            if clip or same_day_clip:          # buys were cut to fit buying power: incomplete, repair buys the rest
                state["last_target"]["bp_clipped"] = True
            if po_syms[0] or po_syms[1]:        # after the open: the post-open pass completes what didn't fill
                state["last_target"]["postopen"] = {"status": po.DUE, "symbols": po_syms[0], "sells": po_syms[1]}
                if reason in SELL_ONLY_POSTOPEN:    # sells only (flatten / overdraft cure), never a buy
                    state["last_target"]["postopen"]["sell_only"] = reason
                if reason == "raise_cash":          # the pass sells exactly the rest of this cure
                    state["last_target"]["postopen"]["cure"] = self._cure_of(lt, fill_day, intents)
            save_state(spath, state)            # intent recorded before anything is sent
        sent = 0
        cutoff_at: str | None = None
        asset_rejected: dict[str, str] = {}     # symbol -> the broker's rejection (an asset problem, not the account)
        order_rejected: dict[str, str] = {}     # symbol -> a rejection of that one order (not the account)
        for cid, o, spec in intents:
            if o.symbol in asset_rejected and cid not in existing:
                rep["orders"].append(self._order_row(o, cid, "not submitted (the broker rejected this asset "
                                                             "earlier this run)", spec))
                continue
            if o.symbol in order_rejected and cid not in existing:
                rep["orders"].append(self._order_row(o, cid, "not submitted (the broker rejected this symbol's "
                                                             "order earlier this run)", spec))
                continue
            if cid in existing:
                rep["orders"].append(self._order_row(o, cid, f"already submitted ({existing[cid].status})", spec))
                continue
            if not cfg.execute:
                rep["orders"].append({**self._order_row(o, cid, "dry-run (not submitted)", spec),
                                      **cost_info.get(o.symbol, {})})
                continue
            if not error and self._cutoff_passed(sent):
                cutoff_at = self._last_clock
                left = sum(1 for c, _o, _s in intents if c not in existing) - sent
                # where the unsent legs go (review 2026-11-02): no same-morning run is in the window after the
                # cutoff, and the post-open pass needs a completed morning (postopen.blocker), so the next
                # session's morning run re-plans them from the positions (its repair, or that day's rebalance)
                rep["partial_submission"] = {"submitted": sent, "not_submitted": left,
                                             "cutoff": f"{cfg.window_end:%H:%M} ET", "clock": cutoff_at,
                                             "left_for": CUTOFF_LEFT_FOR}
                error = (f"OPG cutoff ({cfg.window_end:%H:%M} ET) reached mid-submission at {cutoff_at}: {sent} of "
                         f"{sent + left} new orders submitted, {left} left for {CUTOFF_LEFT_FOR} (the OPG window "
                         f"is closed and the post-open pass needs a completed morning)")
                self._alert(state, error)
            if error:
                why = f"OPG cutoff passed; left for {CUTOFF_LEFT_FOR}" if cutoff_at else "earlier error"
                rep["orders"].append(self._order_row(o, cid, f"not submitted ({why})", spec))
                continue
            if o.leg == "f" and state.get("whole_only"):
                rep["orders"].append(self._order_row(o, cid, "not submitted (whole shares only today: a fractional "
                                                             "leg was rejected)", spec))
                continue
            sent += 1
            t_submit = datetime.now(UTC)
            status = self._submit(OrderRequest(o.symbol, o.qty, o.side, o.time_in_force, cid,
                                               spec.order_type, spec.limit_price))
            sent_at[cid] = (t_submit, datetime.now(UTC))
            if status.startswith("error: rejected") and o.leg == "f":
                # audit risk #1: Alpaca may refuse a pre-market fractional `day` leg. It's independent of the other
                # legs: keep submitting them, and go whole-shares-only for the rest of the day (no error, no hold)
                state["whole_only"] = {"fill_date": str(fill_day.date()), "order": cid, "detail": status[:300]}
                rep["notes"].append(f"fractional leg {cid} rejected ({status[:200]}); whole-share legs continue, "
                                    f"fractional legs skipped for {fill_day.date()}")
                self.log(f"fractional leg rejected, whole shares only today: {cid}")
                rep["orders"].append(self._order_row(o, cid, status, spec))
                continue
            n_rejected = len(asset_rejected) + len(order_rejected)
            if (status.startswith("error: rejected") and ASSET_REJECTION.search(status)
                    and n_rejected < MAX_ASSET_REJECTIONS):
                # the asset itself is refused (delisted / merged / renamed, the asset list lagging): skip only this
                # symbol, the other legs go on; one LOG alert per symbol (the next run's asset check freezes it)
                asset_rejected[o.symbol] = status[:300]
                self._alert_once(state, "asset_rejected", o.symbol, fill_day,
                                 f"{o.symbol}: order {cid} rejected as an asset problem ({status[:200]}); this symbol "
                                 f"is skipped, the slot's other orders go on")
                rep["orders"].append(self._order_row(o, cid, status, spec))
                continue
            if self._order_only_rejection(cid, status) and n_rejected < MAX_ASSET_REJECTIONS:
                # the broker refused this ONE order for its own parameters: stopping here blocked every later
                # leg, and each same-morning rerun stopped at the same symbol again. Skip the symbol, go on; the
                # next session's repair re-plans it
                order_rejected[o.symbol] = status[:300]
                self._alert_once(state, "order_rejected", o.symbol, fill_day,
                                 f"{o.symbol}: order {cid} rejected for its own parameters ({status[:200]}); this "
                                 f"symbol is skipped today, the slot's other orders go on")
                rep["orders"].append(self._order_row(o, cid, status, spec))
                continue
            if status.startswith("error"):
                error = status
                self._alert(state, f"order {cid} failed: {status}; remaining orders skipped, next run resumes")
            rep["orders"].append(self._order_row(o, cid, status, spec))
        if asset_rejected:
            rep["asset_rejected"] = asset_rejected
        if order_rejected:
            rep["order_rejected"] = order_rejected
        if asset_rejected or order_rejected:
            rec = (state.get("last_target") or {}).get("postopen")
            if cfg.execute and rec:             # the post-open pass never retries a refused asset / order
                for k in ("symbols", "sells"):
                    rec[k] = [x for x in rec.get(k) or [] if x not in asset_rejected and x not in order_rejected]
        if cfg.execute and not error:   # verify what the broker accepted
            try:                            # one paged list call instead of one lookup per order (rate limit)
                seen = {o.client_order_id: o for o in broker.get_orders(after=since)}
            except BrokerError:
                seen = {}
            for row in rep["orders"]:
                if str(row["status"]).startswith(("not submitted", "error: rejected")):
                    continue                    # known: a skipped or rejected fractional leg (noted above)
                info = seen.get(row["client_order_id"]) or self._lookup(row["client_order_id"])
                row["broker_status"] = info.status if info else "missing"
                if info is None or info.status in ("rejected", "canceled", "expired"):
                    self._alert(state, f"order {row['client_order_id']} is {row['broker_status']} at the broker")
        if cfg.execute and cfg.telemetry:
            self._telemetry_submissions(state, planned, intents, sent_at, tel_info, prices, policy, t, fill_day, clip)
        dlog = [d for d in state.get("decisions", []) if d["fill_date"] != str(fill_day.date())]
        dlog.append({"fill_date": str(fill_day.date()), "decision_date": str(t.date()), "weights": approved,
                     "trade": True, "reason": reason, "order_policy": policy_dict(policy)})
        if veh.enabled:     # weights stay in TRADED symbols (the simulator replays them); the signal side for audit
            dlog[-1].update(signal_weights=dict(dec.weights), vehicles=dict(veh.active))
        state["decisions"] = dlog
        if not cfg.execute:
            state["last_target"] = {"decision_date": str(t.date()), "fill_date": str(fill_day.date()),
                                    "weights": approved, "complete": False, "reason": reason, "repair_attempts": 0,
                                    **({"bp_clipped": True} if clip else {})}
        rep["status"] = "error" if error else "ok"
        if error:
            rep["error"] = error
        elif cfg.execute:
            state.pop("held", None)
            if clear_resync(cfg.state_dir):
                rep["notes"].append("monitor RESYNC flag consumed")
        self._performance(state, acct, positions, prices, t, rcfg)
        return self._finish(state, spath, rep, complete=not error)

    # -------------------------------------------------------------- live hooks (no-ops on paper)
    LIVE_CAPABLE = False        # only execution/live_mode.LiveModeEngine sets it
    PREMARKET_FRACTIONAL = True     # fractional `day` legs go pre-market (live: left to the post-open pass, M2)

    def _rebalance_config(self, strat) -> RebalanceConfig:
        """The planner's settings: the configured ones, else the strategy's band. Paper: exactly that (live: a cash
        buffer that covers the collar, audit M3)."""
        return self.cfg.rebalance or RebalanceConfig(band=strat.default_band)

    def _hold_after_prices(self, state: dict, acct, positions: dict[str, float], prices: dict[str, float],
                           t: pd.Timestamp, hold: dict | None) -> dict | None:
        """The hold to apply from here on. Paper: the monitor's, unchanged (live: + the circuit breaker)."""
        return hold

    INVEST_LEFTOVER = False     # live: a post-open top-up invests the leftover cash (LiveModeEngine, audit 2 N3)

    def _postopen_config(self, rcfg: RebalanceConfig, rnd: int) -> RebalanceConfig:
        """The post-open pass's planner settings (`rnd` 2 = the top-up). Live (audit M2): the morning left its
        fractional remainders to this pass; one below the trade minimum (a fraction of a share) is still the
        morning's trade, bought down to the $1 fractional minimum. Paper: the morning's settings."""
        if not self.PREMARKET_FRACTIONAL:
            rcfg = replace(rcfg, min_notional=min(rcfg.min_notional, rcfg.min_fractional_notional))
        return rcfg

    def _first_run_problem(self, positions: dict[str, float]) -> str | None:
        """Why the first run (no baseline yet) must not adopt the broker's positions. Paper: never (a slot adopts
        what its account holds). Live: anything held that config/live.json doesn't list to keep (audit N1)."""
        return None

    def _sizing_cap(self) -> float | None:
        """The most the strategy may size at. Paper: ``capital_cap`` (live: minus the owner's kept holdings)."""
        return self.cfg.capital_cap

    def _final_order_checks(self, intents: list[tuple], existing: dict, positions: dict[str, float],
                            prices: dict[str, float], acct) -> list[Check]:
        """Checks on the final order list before anything is saved or sent. Paper: none (live: hard caps)."""
        return []

    # -------------------------------------------------------------- pieces
    def _alert_once(self, state: dict, kind: str, symbol: str, fill_day: pd.Timestamp, msg: str) -> None:
        """One alert per (kind, symbol) while the condition lasts (`state["corporate"]["alerted"]`; a dead position's
        entry is dropped when it is no longer dead, any other entry after 30 days, so a recurrence alerts again)."""
        seen = state.setdefault("corporate", {}).setdefault("alerted", {}).setdefault(kind, {})
        if symbol in seen and (kind == "dead" or seen[symbol] >= str(fill_day.date() - timedelta(days=30))):
            return
        seen[symbol] = str(fill_day.date())
        self._alert(state, msg)

    @staticmethod
    def _broker_applied(state: dict, since: date | None) -> set[str]:
        """Symbols whose split the reconciliation accepted from the broker on or after `since` (all if None)."""
        rec = (state.get("corporate") or {}).get("broker_split") or {}
        return {s for s, d in rec.items() if since is None or date.fromisoformat(d) >= since}

    def _corporate(self, state: dict, positions: dict[str, float], assets: dict, prices: dict[str, float],
                   targets: dict[str, float], fill_day: pd.Timestamp, flatten: bool = False
                   ) -> tuple[ca.View, set[str]]:
        """Corporate actions on held / targeted symbols (execution/corpactions.py). Adds freeze checks (a split
        ex-date today), alerts once per dead position, books paper's split ledger (paper only) and returns the
        planners' view plus the known-event symbols (ex-date today, dead held positions). A failed lookup books
        nothing: as before."""
        rep, fd = self.report, fill_day.date()
        paper = bool(getattr(self.broker, "paper", False))
        dead = ca.dead_held(positions, assets)
        for s, why in sorted(dead.items()):
            self._alert_once(state, "dead", s, fill_day,
                             f"{s}: held but {why}: frozen (never ordered or bought; kept at the broker's mark); the "
                             f"slot's other names trade normally")
        seen_dead = ((state.get("corporate") or {}).get("alerted") or {}).get("dead") or {}
        for s in [x for x in seen_dead if x not in dead]:
            del seen_dead[s]
        held = sorted(s for s, q in positions.items() if q > ca.EPS)
        look = sorted(set(held) | {s for s, w in targets.items() if w > 0})
        fn = getattr(self.data, "split_actions", None)
        ex_today: set[str] = set()
        info: dict[str, Any] = {}
        if fn is not None and look:
            # window: since this slot's last trade (every current share was held through a later ex-date; any
            # earlier one was booked by that run, and `book_splits` never books one twice). No state of its own.
            trades = [d["fill_date"] for d in state.get("decisions", []) if d.get("trade") and d["fill_date"] < str(fd)]
            after = date.fromisoformat(max(trades)) if trades else None
            start = (after + timedelta(days=1)) if after else fd
            try:
                splits = [x for x in fn(look, start, fd) if x.get("symbol") in set(look)]
            except Exception as e:  # noqa: BLE001 - fail safe: book nothing, behave as before
                splits = None
                rep["notes"].append(f"corporate actions: split lookup failed ({type(e).__name__}: {e}); nothing "
                                    f"new booked this run"[:300])
            if splits:
                for x in splits:
                    if x["ex_date"] == fd and not flatten:
                        ex_today.add(x["symbol"])
                        self.checks.add(Check("split_ex_date", False, "freeze",
                                              f"split ratio {float(x['ratio']):g} with ex-date today: not traded "
                                              f"until the price basis is verified (next session)", x["symbol"]))
                if paper:                                   # a live broker applies splits itself
                    old = (state.get("corporate") or {}).get("paper_splits") or {}
                    ledger = json.loads(json.dumps(old))
                    notes = ca.book_splits(ledger, positions, splits, after, fd, self._broker_applied(state, start))
                    if notes:
                        state.setdefault("corporate", {})["paper_splits"] = ledger
                        rep["notes"] += [f"corporate actions: {n}" for n in notes]
                        self._alert(state, "paper split booked: " + "; ".join(notes)[:600])
                info["splits"] = [{**x, "ex_date": str(x["ex_date"])} for x in splits]
        ledger = (state.get("corporate") or {}).get("paper_splits")
        if ledger and ledger.get("owed"):
            last_ex: dict[str, str] = {}
            for e in ledger.get("events") or []:
                last_ex[e["symbol"]] = max(last_ex.get(e["symbol"], ""), e["ex_date"])
            caught_up = {s for s in self._broker_applied(state, None)
                         if s in last_ex and str((state["corporate"]["broker_split"])[s]) >= last_ex[s]}
            rep["notes"] += [f"corporate actions: {n}" for n in ca.settle(ledger, positions, caught_up)]
        owed = dict((ledger or {}).get("owed") or {}) if paper else {}
        # holdings at the decision close (one price time); the broker's mark only where the close can't be used
        keep = set(dead) | ex_today | set(self.checks.frozen)
        self._plan_marks = decision_marks(positions, prices, getattr(self, "_marks", None) or {}, keep)
        self._unvalued = unvalued_positions(positions, prices, getattr(self, "_marks", None) or {}, keep)
        if flatten:     # an emergency sells what the broker holds (dead positions stay frozen)
            view = ca.View(dict(positions))
        else:
            # an ex-date-today symbol is frozen and keeps the broker's mark (price basis unknown until next session)
            view = ca.planning_view(positions, prices, owed, set(dead) | ex_today, marks=self._plan_marks)
        if dead or owed or ex_today or info.get("splits"):
            rep["corporate_actions"] = {"dead": dead, "owed": owed, "ex_date_today": sorted(ex_today),
                                        "equity_adj": view.equity_adj, "sell_caps": view.sell_caps,
                                        "view": view.notes, **info}
        return view, ex_today | set(dead)

    def _vehicles(self, state: dict, positions: dict[str, float]) -> Resolution:
        """Today's signal → traded map (execution/vehicles.py). Identity, with no broker call and no state or
        report key, when the slot has no map and the state recorded none."""
        cfg = self.cfg
        prev = state.get("vehicles") or {}
        if not cfg.vehicles and not prev:
            return self._veh
        syms = sorted(set(cfg.vehicles) | set(cfg.vehicles.values()))
        assets = self.broker.get_assets(syms) if syms else {}
        veh = resolve(cfg.vehicles, prev, positions, assets)
        for f in veh.fallbacks:
            self._alert(state, f"vehicle {f['signal']}->{f['vehicle']} not usable ({f['reason']}): trading the "
                               f"signal symbol {f['signal']} this run")
        for k in veh.kept:
            self._alert(state, f"vehicle {k['signal']}->{k['vehicle']} failed its check ({k['reason']}) but is "
                               f"held: kept (no forced rotation)")
        for x in veh.transitions:
            self.report["notes"].append(f"vehicle transition: sell {x['held']} ({x['qty']:g} sh), buy "
                                        f"{x['replacement']} ({x['why']})")
        # remember the active map, plus any dropped vehicle still held (so its rotation is still recognized)
        held_old = {s: v for s, v in prev.items() if positions.get(v, 0.0) > 0 and v not in veh.active.values()
                    and s not in veh.active}
        new = {**held_old, **veh.active}
        if new:
            state["vehicles"] = new
        else:
            state.pop("vehicles", None)
        self.report["vehicles"] = veh.as_dict()
        self._veh = veh
        return veh

    def _clip_to_buying_power(self, intents: list[tuple], existing: dict, acct, offset: float,
                              prices: dict[str, float]) -> tuple[list[tuple], dict | None]:
        """Cut the not-yet-submitted buy legs (`clip_buys_to_buying_power`) so that what they reserve at their
        LIMIT prices fits ``effective = min(broker order buying power, cash for buys)``, minus `BP_SAFETY`.

        - Order buying power (Alpaca `buying_power`, net of open orders): binds at margin multiplier 1 (H0).
        - Cash for buys (`_cash_for_buys`): binds at ANY multiplier (H1). A collared buy fills at or below its
          limit, so when the reserve ≤ cash the account can never go negative, whatever the opening gap inside
          the collar; without it a +1..2% gap (+5% slot5) at multiplier 4 overspends cash and the monitor
          HALT_SAFEs the slot (`equity_sanity`). Never borrow is a design rule, not a margin setting.
        Legs already at the broker are left out of the sum (both figures already net them out). Market legs
        reserve at the sizing price (no bound exists for a market fill; every live slot uses the collar)."""
        # `offset`: the capital-cap offset, the plan's own (decision-close basis)
        obp = acct.order_buying_power
        if self.cfg.assume_cash_buying_power:      # dry-run only: emulate max_margin_multiplier=1
            obp = min(obp, acct.cash) if obp is not None else acct.cash
        cash_avail = _cash_for_buys(acct, existing, prices, offset)
        effective = cash_avail if obp is None else min(obp - offset, cash_avail)
        avail = effective * (1 - BP_SAFETY)
        new = [x for x in intents if x[0] not in existing]
        clipped, info = clip_buys_to_buying_power(new, avail)
        if info is None:
            return intents, None
        keep = {x[0]: x for x in clipped}
        out = [x if x[0] in existing else keep[x[0]] for x in intents if x[0] in existing or x[0] in keep]
        binding = "cash" if obp is None or cash_avail <= obp - offset else "order_buying_power"
        info = {"order_buying_power": obp, "cash_available": cash_avail, "binding": binding, "safety": BP_SAFETY,
                "available": avail, **info, "emulated_multiplier_1": bool(self.cfg.assume_cash_buying_power)}
        self.report["bp_clipped"] = info
        self.report["notes"].append(
            f"bp_clipped ({binding}): buys reserve ${info['reserve_before']:,.0f} at their limits > "
            f"${avail:,.0f} available; cut by ${info['clipped_reserve']:,.0f} ({len(info['legs'])} legs). The trade "
            f"stays incomplete and the repair path buys the rest after the fills")
        return out, info

    def _defer_legs(self, state: dict, intents: list[tuple], existing: dict, clip: dict | None,
                    fill_day: pd.Timestamp) -> list[tuple]:
        """F1 (rehearsal 2026-11-01): legs that must not be sent by this run, recorded as ``deferred``.

        - Legs this fill day's state already deferred (an earlier run's buying-power clip cut them): never sent
          later the same day; the next run's repair buys the rest after the fills.
        - A racing runner: the broker has orders for this fill day that this state's pending record doesn't know
          (a second runner on a stale checkout, or a lost push). Only legs already at the broker are kept; the
          rest is deferred, so the race can never add an order the other runner's state doesn't know.
        - Fractional legs on a whole-shares-only day (a fractional leg was rejected earlier today).
        - The live account (`PREMARKET_FRACTIONAL` False, audit M2): every fractional leg, left to the post-open pass
          (`FRACTIONAL_TO_POSTOPEN`), which sends ``day`` limits in regular hours.
        Never touches legs already at the broker."""
        rep, fd = self.report, str(fill_day.date())
        if state.get("whole_only") and state["whole_only"].get("fill_date") != fd:
            state.pop("whole_only")                 # whole-shares-only lasts one fill day
        pend = state.get("pending") or {}
        same = pend.get("fill_date") == fd
        known = set(pend.get("orders", {})) if same else set()
        prior = set(pend.get("deferred", {})) if same else set()
        foreign = sorted(c for c in existing if c not in known)
        racing = bool(foreign) and self.cfg.execute
        clipped = {r["client_order_id"]: r for r in (clip or {}).get("legs", []) if r["qty_after"] < r["qty_before"]}
        out, deferred = [], []
        for cid, o, spec in intents:
            why = None
            if cid not in existing:
                if racing:
                    why = (f"racing runner: {len(foreign)} order(s) for {fd} at the broker are unknown to this "
                           f"state")
                elif o.leg == "f" and not self.PREMARKET_FRACTIONAL and self.cfg.postopen:
                    why = FRACTIONAL_TO_POSTOPEN
                elif cid in prior:
                    why = "deferred by an earlier run today (buying-power clip)"
                elif o.leg == "f" and state.get("whole_only"):
                    why = "whole shares only today (a fractional leg was rejected)"
            if why:
                deferred.append({"client_order_id": cid, "symbol": o.symbol, "side": o.side.value, "qty": o.qty,
                                 "leg": o.leg, "reason": why})
                continue
            out.append((cid, o, spec))
        for cid, r in clipped.items():              # cut or dropped by this run's clip
            if r["qty_after"] == 0 or cid not in {x[0] for x in out}:
                deferred.append({"client_order_id": cid, "symbol": r["symbol"], "leg": r["leg"],
                                 "qty": r["qty_before"], "reason": "buying-power clip (dropped)"})
        if deferred:
            rep["deferred"] = deferred
            if racing:
                rep["notes"].append(f"racing runner: orders {foreign[:5]} for {fd} are at the broker but not in "
                                    f"this state; submitting no new legs ({len(deferred)} deferred to the repair)")
        return out

    # -------------------------------------------------------------- post-open pass (execution/postopen.py)
    def _postopen_symbols(self, lt: dict | None, clip: dict | None, reason: str | None,
                          fill_day: pd.Timestamp, intents: list[tuple] = ()) -> tuple[list[str], list[str]]:
        """Morning run: (buy symbols, sell symbols) the post-open pass may complete: every leg this run sends or
        finds already at the broker, the buys this run's clip cut, plus what an earlier run of the same fill day
        recorded (a crash re-run). Empty when the pass is off or a racing runner was seen. A `SELL_ONLY_POSTOPEN`
        reason (kill-switch flatten, raise_cash) never gets post-open buys: its sells only.
        (Alpaca paper lets most OPG limit legs expire unfilled: research/topics/broker-alpaca-live.md, 2026-11-02.)"""
        if not self.cfg.postopen:
            return [], []
        if any("racing runner" in d.get("reason", "") for d in self.report.get("deferred", [])):
            return [], []
        same_day = bool(lt and lt.get("fill_date") == str(fill_day.date()))
        later = [d for d in self.report.get("deferred", []) if d.get("reason") == FRACTIONAL_TO_POSTOPEN]
        later_buys = {d["symbol"] for d in later if d.get("side") == "buy"}
        later_sells = {d["symbol"] for d in later if d.get("side") == "sell"}
        if reason in SELL_ONLY_POSTOPEN:
            sells = {o.symbol for _c, o, _s in intents if o.side is Side.SELL} | later_sells
            if same_day:
                sells |= set((lt.get("postopen") or {}).get("sells") or [])
            return [], sorted(sells)
        buys = set(clipped_symbols(clip)) | {o.symbol for _c, o, _s in intents if o.side is Side.BUY} | later_buys
        sells = {o.symbol for _c, o, _s in intents if o.side is Side.SELL} | later_sells
        if lt and lt.get("fill_date") == str(fill_day.date()):
            buys |= set((lt.get("postopen") or {}).get("symbols") or [])
            sells |= set((lt.get("postopen") or {}).get("sells") or [])
        return sorted(buys), sorted(sells - buys)

    @staticmethod
    def _cure_of(lt: dict | None, fill_day: pd.Timestamp, intents: list[tuple]) -> dict[str, float]:
        """A raise_cash morning: the shares its cure sells per symbol (the earlier record on a same-day re-run)."""
        if lt and lt.get("fill_date") == str(fill_day.date()) and (lt.get("postopen") or {}).get("cure"):
            return dict(lt["postopen"]["cure"])
        cure: dict[str, float] = {}
        for _c, o, _s in intents:
            if o.side is Side.SELL:
                cure[o.symbol] = cure.get(o.symbol, 0.0) + float(o.qty)
        return cure

    def _postopen_log(self, status: str, detail: str) -> None:
        p = Path(self.cfg.report_dir) / po.LOG_NAME
        p.parent.mkdir(parents=True, exist_ok=True)
        mode = "execute" if self.cfg.execute else "dry-run"
        run_id = os.environ.get("GITHUB_RUN_ID")
        with p.open("a") as fh:
            fh.write(f"{datetime.now(NY).isoformat(timespec='seconds')} {self.cfg.strategy} {mode} {status}: "
                     f"{detail}{f' run={run_id}' if run_id else ''}\n")

    def _postopen_noop(self, why: str) -> dict:
        """Nothing to do now: no state change, no report (runs.log and the morning report stay the day's record)."""
        self.report.update(status="noop", reason=why)
        if self.cfg.execute:
            self._postopen_log("noop", why)
        else:
            self.log(f"post-open (dry-run): {why}")
        return self.report

    def _postopen_finish(self, state: dict, spath: Path, rep: dict, status: str | None = None) -> dict:
        """Post-open counterpart of `_finish`: its own report (``<fill day>.postopen``) and log line. The state's
        ``last_completed`` is the morning's and is never touched here."""
        cfg = self.cfg
        if status:
            rep["status"] = status
        rep["checks"] = [c.as_dict() for c in self.checks.checks]
        if rep.get("status") in ("aborted", "halted"):
            fails = "; ".join(f"{c.name}{'[' + c.symbol + ']' if c.symbol else ''}: {c.detail}"
                              for c in self.checks.checks if c.action in ("abort", "halt"))
            self._alert(state, f"post-open pass {rep['status']}: {fails}")
        if cfg.execute:
            save_state(spath, state)
        r = {**rep, "fill_date": f"{rep['fill_date']}{po.REPORT_SUFFIX}", "session": rep["fill_date"]}
        paths = write_report(r, cfg.report_dir, dry_run=not cfg.execute)
        rep["report_paths"] = [str(p) for p in paths]
        detail = f"fill {rep['fill_date']}, {len(rep.get('orders', []))} orders, " \
                 f"postopen={(rep.get('postopen') or {}).get('status')}"
        if cfg.execute:
            self._postopen_log(rep["status"], detail)
        return rep

    def _postopen(self, spath: Path, now: datetime, sessions: pd.DatetimeIndex, sess) -> dict[str, Any] | None:
        """The post-open pass (execution/postopen.py): after the auction settled, complete every leg of this
        morning's trade that didn't fill (expired / canceled / partly filled OPG legs on Alpaca paper, unfilled
        ``day`` legs, buys the never-borrow clip deferred): sells first, then buys from the cash the filled sells
        added, as ``day`` limits collared around the current price and never worse than the morning's collar.
        Never borrows, never shorts, never repeats (idempotent client ids ``…-bp`` / ``…-sp`` + the state's
        ``last_target.postopen`` record)."""
        cfg, broker, rep = self.cfg, self.broker, self.report
        today = now.date()
        auto = cfg.phase == "auto"      # not due → None: the pre-open path decides exactly as before (noop / plan)
        if sess is None:
            return None if auto else self._postopen_noop(f"{today} is not a trading day")
        fd = pd.Timestamp(today)
        t = sessions[sessions < fd].max()
        lo, hi = po.window(sess.open, sess.close)
        state = load_state(spath, cfg.strategy, cfg.params) if spath.exists() else None
        why = po.blocker(state, str(today), now) if cfg.postopen else "disabled (LiveConfig.postopen = False)"
        if why is None and not lo <= now < hi:
            why = f"{now:%H:%M} ET is outside the post-open window [{lo:%H:%M}, {hi:%H:%M})"
            if not cfg.execute:
                rep["notes"].append(f"dry-run: {why}; planning anyway")
                why = None
        ks = kill_switch(cfg.state_dir)
        if ks and cfg.execute:
            # audit H1 (2026-12-27): the switch cancels this fill day's own resting orders whatever the pass's own
            # state (due or not, inside its window or not); only a due flatten pass under "flatten" runs (its sells
            # lower the exposure; it never buys)
            lt0 = (state or {}).get("last_target") or {}
            flatten_pass = (ks == "flatten" and why is None and lt0.get("reason") == "kill_switch_flatten"
                            and (lt0.get("postopen") or {}).get("sell_only") == "kill_switch_flatten")
            if not flatten_pass:
                rep.update(phase="postopen", now=now.isoformat(timespec="seconds"), fill_date=str(today),
                           decision_date=str(t.date()), in_window=False, kill_switch=ks)
                return self._kill_switch_stand_down(ks, today, now < sess.close.astimezone(NY),
                                                    "post-open pass: never buys", postopen=True)
        if why is not None and auto and state is not None and po.blocker(state, str(today)) is None:
            auto = False                # due, only too early (09:30-09:35): wait, never fall through
        if why is not None and auto:
            return None
        rep.update(phase="postopen", now=now.isoformat(timespec="seconds"), fill_date=str(today),
                   decision_date=str(t.date()), in_window=False,
                   postopen_window=[lo.isoformat(timespec="minutes"), hi.isoformat(timespec="minutes")])
        if why is not None:
            return self._postopen_noop(f"post-open pass: {why}")
        assert state is not None
        lt, pend = state["last_target"], state["pending"]
        rec = lt["postopen"]
        rnd, leg = po.pass_round(rec), po.leg_of(rec)     # 2 = the top-up pass: buys only, leg "q"
        # sell-only pass (kill-switch flatten / raise_cash): the record and the trade reason must both say so
        sell_only = rec.get("sell_only") if rec.get("sell_only") in SELL_ONLY_POSTOPEN \
            and rec.get("sell_only") == lt.get("reason") else None
        rep["kill_switch"] = ks
        # The kill switch blocks every buy and every strategy order: "halt" stops the pass outright; "flatten" lets
        # only a sell-only pass run (its sells reduce risk). A flatten pass needs the switch still on "flatten".
        if ks == "halt" or (ks and not sell_only):
            return self._postopen_noop(f"post-open pass: kill switch = {ks} (never buys)")
        if sell_only == "kill_switch_flatten" and ks != "flatten":
            rep["trade_reason"] = lt.get("reason")
            rec.update(status="skipped", at=now.isoformat(timespec="seconds"),
                       why="kill switch no longer 'flatten': the flatten pass stands down (the next run re-plans)")
            rep["postopen"] = rec
            return self._postopen_finish(state, spath, rep, "ok")
        hold = read_hold(cfg.state_dir)
        if hold and not sell_only:              # a hold never stops a flatten / overdraft cure (as in the morning)
            return self._postopen_noop(f"post-open pass: monitor {hold['tier']} hold (the next run resumes)")
        buy_syms = [] if sell_only else list(rec.get("symbols") or [])     # sell-only: never a buy
        sell_syms = list(rec.get("sells") or []) if rnd == 1 else []     # the top-up never sells
        if sell_only:
            rep["postopen_sell_only"] = sell_only
        flat = sell_only == "kill_switch_flatten"       # needs only the broker, as in the morning (`FlattenOnly`)
        strat = FlattenOnly() if flat else load_live_strategy(cfg.strategy, cfg.params, cfg)
        rcfg = self._postopen_config(self._rebalance_config(strat), rnd)
        scfg = cfg.safeguards
        rep.update(strategy_kind=strat.kind, rebalance_config=config_dict(rcfg), trade_reason=lt.get("reason"))

        acct = broker.get_account()
        rep["account"] = {"equity": acct.equity, "cash": acct.cash, "buying_power": acct.buying_power,
                          "last_equity": acct.last_equity, "account_number": acct.account_number}
        bad_acct = account_identity_problem(cfg.expected_account, acct.account_number, cfg.slot)
        if bad_acct:
            self.checks.add(Check("account_identity", False, "halt", bad_acct))
            return self._postopen_finish(state, spath, rep, "halted")
        # Order (review 2026-11-02 #3 + rehearsal B1): orders first; unknown orders and the auction's settlement are
        # decided BEFORE the reconciliation, so neither a racing runner nor auction fills still landing between a
        # positions read and the order lookups can look like a mismatch (halt + alert). Not settled: wait (no halt,
        # no alert, no reconciliation); a later run acts. Cash and positions are read once the auction settled.
        prefix = cid_prefix(fd.date(), cfg.strategy, cfg.slot)
        since = datetime.combine(fd.date() - timedelta(days=1), time(12, 0), NY)

        def own_orders() -> dict[str, OrderInfo]:
            return {o.client_order_id: o for o in broker.get_orders(after=since)
                    if o.client_order_id.startswith(prefix)}

        existing = own_orders()
        unsettled = sorted(c for c, it in pend["orders"].items()
                           if it.get("tif") == "opg" and c in existing and not existing[c].is_terminal)
        foreign = sorted(c for c in existing if c not in pend["orders"])
        if foreign and cfg.execute:
            # Racing runner (rehearsal 2026-11-02, B1): another runner's pass is at the broker but not in this
            # (stale) state. Checked BEFORE the reconciliation, which would halt on them as unknown orders and save
            # that halt; if this runner's push then landed first, the next morning would halt on unknown_order.
            # This day's own post-open ids are adopted into the pending record (the state then matches the broker
            # whichever push wins) and nothing is submitted; any other unknown order: submit nothing, change nothing.
            own = [c for c in foreign if po.is_postopen_cid(c)
                   and existing[c].symbol in (buy_syms if existing[c].side == "buy" else sell_syms)]
            if own != foreign:
                rep["notes"].append(f"racing runner: orders {foreign[:5]} for {today} are at the broker but not in "
                                    f"this state; the post-open pass submits nothing")
                return self._postopen_noop(f"post-open pass: racing runner ({len(foreign)} unknown order(s))")
            for c in own:
                o = existing[c]
                pend["orders"][c] = {"symbol": o.symbol, "side": o.side, "qty": float(o.qty), "tif": o.time_in_force,
                                     "leg": c.rsplit("-", 1)[-1][1:], "order_type": o.order_type,
                                     "limit_price": o.limit_price, "pass": "postopen", "adopted": True}
            rec.update(status="submitted", at=now.isoformat(timespec="seconds"),
                       orders=sorted(set(rec.get("orders") or []) | set(own)),
                       why=f"racing runner: another runner's pass ({len(own)} order(s)) adopted, nothing submitted")
            rep["postopen"] = rec
            rep["notes"].append(f"racing runner: post-open orders {own[:5]} adopted from the broker; nothing submitted")
            for d in state.get("decisions", []):
                if d.get("fill_date") == str(today):
                    d["postopen"] = True
            if unsettled:                       # (the other pass ran after the auction: not expected) no reconcile
                return self._postopen_finish(state, spath, rep, "ok")
        elif unsettled:
            if rnd == 1:                        # a top-up keeps its own (open) status
                rec.update(status=po.WAITING, why=f"auction not settled: {unsettled[:5]}")
            rep["postopen"] = rec
            rep["notes"].append(f"post-open pass waits: {len(unsettled)} opening-auction order(s) still open")
            return self._postopen_finish(state, spath, rep, "ok")

        acct = broker.get_account()                         # settled: cash and positions after the auction
        bpos = broker.get_positions()
        positions = {s: p.qty for s, p in bpos.items()}
        rep["account"] = {"equity": acct.equity, "cash": acct.cash, "buying_power": acct.buying_power,
                          "last_equity": acct.last_equity, "account_number": acct.account_number}
        if flat:    # as in the morning: a mismatch is reported, the broker's (sellable) shares are sold
            positions = self._flatten_reconcile(state, positions, fd, now)[1]
        else:
            self._reconcile(state, positions, fd, now)      # same fill day: checks only, the pending record stays
        if self.checks.aborted:
            return self._postopen_finish(state, spath, rep, "halted")
        if foreign and cfg.execute:                          # adopted above: the other runner's pass stands
            return self._postopen_finish(state, spath, rep, "ok")
        if po.blocker(state, str(today)) is not None:        # e.g. a persistent mismatch re-baselined the state
            return self._postopen_finish(state, spath, rep, "noop")
        if acct.cash < -OVERDRAFT_TOL and not sell_only:     # a sell-only pass is what cures an overdraft
            rec.update(status="skipped", why=f"cash {acct.cash:,.2f} < 0")
            rep["postopen"] = rec
            return self._postopen_finish(state, spath, rep, "ok")

        targets = dict(lt["weights"])
        bench = scfg.benchmark
        need = sorted(set(targets) | set(positions) | {bench})
        start = sessions[sessions <= t][-30:].min()
        try:
            bars = self.data.daily_bars(need, start.date(), t.date(), "all")
        except Exception as e:  # noqa: BLE001
            self.checks.add(Check("data_fetch", False, "abort", f"bar download failed: {e}"))
            if not flat:
                return self._postopen_finish(state, spath, rep, "aborted")      # not final: a later run retries
            bars = {}
        self.checks.extend(check_data(bars, need, t.date(), scfg, self.data.corporate_action_symbols))
        if flat:
            self._flatten_not_a_stop("sold at the last usable close or the broker's mark")
        if self.checks.aborted:
            return self._postopen_finish(state, spath, rep, "aborted")
        prices = {s: float(df["close"].loc[:t].iloc[-1]) for s, df in bars.items() if len(df.loc[:t])}
        if flat:
            prices = self._flatten_prices({s: p.qty for s, p in bpos.items()}, prices,
                                          {s: p.market_value for s, p in bpos.items()})
        assets = broker.get_assets(sorted(set(targets) | set(positions)))
        etfs = {s for s, a in assets.items() if is_etf(a.name)}
        for s in sorted(set(targets) | set(positions)):
            a = assets.get(s)
            if a is None or not a.tradable:
                self.checks.add(Check("asset_tradable", False, "freeze", "not tradable / unknown asset", s))
        frozen = self.checks.frozen
        # corporate actions (execution/corpactions.py): the morning's view (paper split shares owed); a sell-only
        # pass (flatten / overdraft cure) works on the broker's shares as before
        owed = (((state.get("corporate") or {}).get("paper_splits") or {}).get("owed") or {}) \
            if getattr(broker, "paper", False) and not sell_only else {}
        dead = set() if sell_only else set(ca.dead_held(positions, assets))

        def view_of(pos: dict[str, float]) -> ca.View:
            return ca.View(dict(pos)) if sell_only else ca.planning_view(pos, prices, owed, dead)
        whole_only = (state.get("whole_only") or {}).get("fill_date") == str(today)   # a fractional leg was refused
        frac = {} if whole_only else {s: a.fractionable for s, a in assets.items()}

        def cid_of(s: str, side: Side) -> str:
            return client_order_id(fd.date(), cfg.strategy, s, side, leg, cfg.slot)

        policy = cfg.policy_for(lt.get("reason"))           # the flatten's wider collar, else the slot's
        # flatten (an emergency): a sell beyond its collar still gets a protective limit down to
        # FLATTEN_GAP_MULT x the collar below the prior close (never a market order); beyond that it is skipped
        gap_collar = po.FLATTEN_GAP_MULT * policy.collar_pct \
            if sell_only == "kill_switch_flatten" and policy.mode == "collar" else None

        # current prices for the limits (quote mid / last trade, stamped after the open), fetched once before the
        # last clock check (MR-7); also the telemetry's quotes at submission
        syms_all = sorted(set(buy_syms) | set(sell_syms))
        quotes = self._quotes(syms_all, prices, last=True, opened_at=sess.open) if syms_all else {}
        current = {s: px for s in syms_all if (px := current_price(quotes.get(s), sess.open)) is not None}
        # spread guard (normal passes only: a flatten / overdraft cure sells at its usual limits): a wide IEX quote
        # caps the limit near the last trade instead of paying its ask (close review 2026-11-02)
        guard: dict[Side, dict[str, float]] = {Side.BUY: {}, Side.SELL: {}}
        for s in syms_all:
            g, ref = spread_guard(quotes.get(s), sess.open)
            ref = f"{ref}_unguarded_{sell_only}" if sell_only and g else ref
            if g and not sell_only:
                for sd in (Side.BUY, Side.SELL):
                    guard[sd][s] = g[sd]
            quotes.setdefault(s, {})["price_ref"] = ref
        rep["postopen_prices"] = {s: {"prior_close": prices.get(s), "current": current.get(s),
                                      "price_ref": quotes[s]["price_ref"],
                                      "guard_buy": guard[Side.BUY].get(s), "guard_sell": guard[Side.SELL].get(s)}
                                  for s in syms_all}
        resumed = rec.get("status") == po.SUBMITTING          # a run died mid-submission: finish its pass
        clipped = resumed and bool(rec.get("clipped"))
        orders = set(rec.get("orders") or [])
        gapped = {x["symbol"] for x in rec.get("skipped") or []}     # a top-up: what the first pass skipped
        prev = set((rec.get("pass1") or {}).get("orders") or []) if rnd == 2 else set()   # the first pass's
        existing0 = dict(existing)                            # the morning legs' final status (auction settled)
        skipped: list[dict] = []
        in_band: set[tuple[str, str]] = set()
        done: list[tuple] = []                                # (cid, order, spec) submitted (or tried) this run
        sent_at: dict[str, tuple] = {}          # telemetry: cid -> (submit time, ack time); observation only
        error = None
        sold: list[str] = []
        po_rejected: dict[str, str] = {}        # symbol -> a rejection of that one order (not the account)
        for side in (Side.SELL, Side.BUY):                    # sells first: their filled cash funds the buys
            if side is Side.BUY and sell_only:
                break                                         # flatten / overdraft cure: never a buy
            syms = [s for s in (sell_syms if side is Side.SELL else buy_syms) if cid_of(s, side) not in existing]
            if not syms:
                continue
            if side is Side.BUY and sold:                     # wait for this run's sells, then re-read the account
                self._wait_terminal(sold)
                acct = self._funded_account(acct, sold, rep)
                positions = {s: p.qty for s, p in broker.get_positions().items()}
                existing = own_orders()
            view = view_of(positions)
            snap = self._postopen_snapshot(acct, view.positions, existing, prices)
            if snap is None:
                self.checks.add(Check("equity", False, "abort", "equity at the prior close ≤ 0"))
                return self._postopen_finish(state, spath, rep, "aborted")
            equity, offset, obp, open_buys, open_qty, open_sell = snap
            if sell_only == "raise_cash":                     # exactly the rest of the morning's planned cure
                post = plan_cure_sells({s: q for s, q in (rec.get("cure") or {}).items() if s in syms},
                                       self._morning_filled(pend, existing0, Side.SELL), positions, prices, equity,
                                       policy=policy, open_sell_qty=open_sell, ref_prices=current)
            else:
                post = plan_postopen_legs(targets, view.positions, prices, equity, acct.cash - offset, policy=policy,
                                          rcfg=rcfg, symbols=syms if side is Side.BUY else [],
                                          sell_symbols=syms if side is Side.SELL else [], fractionable=frac,
                                          buying_power=acct.buying_power - offset,
                                          order_buying_power=None if obp is None else obp - offset,
                                          open_buy_reserve=open_buys, frozen=frozen, open_buy_qty=open_qty,
                                          open_sell_qty=open_sell, ref_prices=current, gap_collar=gap_collar,
                                          guard_prices=guard[side], sell_caps=view.sell_caps)
            if sell_only and any(o.side is Side.BUY for o, _ in post.legs):     # never: belt and braces
                self.checks.add(Check("sell_only_pass", False, "abort", f"a {sell_only} pass planned a buy"))
            lim = max(float(lt.get("turnover_limit") or 0.0), post.plan.turnover)
            self.checks.extend(check_orders(post.plan, positions, acct.cash - offset, etfs, lim, scfg))
            intents = [(cid_of(o.symbol, o.side), replace(o, leg=leg), replace(spec, leg=leg))
                       for o, spec in post.legs]
            skipped += post.skipped
            gap = {x["symbol"] for x in post.skipped}
            opened = {o.symbol for o in existing.values() if o.side == side.value and not o.is_terminal}
            in_band |= {(k.symbol, side.value) for k in post.plan.skipped if k.symbol in syms and k.symbol not in gap
                        and k.symbol not in opened and k.reason.startswith(IN_BAND_REASONS)}
            pl = rep.get("plan") or {"turnover": 0.0, "turnover_limit": 0.0, "buy_notional": 0.0, "sell_notional": 0.0,
                                     "budget": None, "open_buy_reserve": open_buys, "symbols": [], "sells": [],
                                     "equity_used": equity, "clip": None, "skipped": [], "notes": []}
            pl["turnover"] += post.plan.turnover
            pl["turnover_limit"] = max(pl["turnover_limit"], lim)
            if side is Side.BUY:
                pl.update(buy_notional=post.plan.buy_notional, budget=post.budget, open_buy_reserve=open_buys,
                          symbols=syms, clip=post.clip, equity_used=equity)
            else:
                pl.update(sell_notional=post.plan.sell_notional, sells=syms)
            pl["skipped"] += post.skipped
            pl["notes"] += post.plan.notes
            rep["plan"] = pl
            if self.checks.aborted:
                rec.update(status="aborted", why="pre-trade checks failed")
                rep["postopen"] = rec
                rep["orders"] += [self._order_row(o, c, "not submitted (aborted)", spec) for c, o, spec in intents]
                return self._postopen_finish(state, spath, rep, "aborted")
            if cfg.execute and not self._still_in_postopen_window(sess):
                if not done:
                    return self._postopen_noop("post-open window closed before submission")
                rep["notes"].append(f"post-open window closed before the {side.value}s: left for the next run's "
                                    f"repair")
                clipped = True
                break
            if side is Side.BUY:
                # buys the planner scaled to the cash at hand are short too, even when their (lower) limit
                # reserve then fits and the limit clip reports nothing (review 2026-11-02): the next run repairs
                clipped = clipped or bool(post.clipped) or post.plan.buy_scale < 1 - 1e-9
                rec["budget"] = post.budget
            orders |= {c for c, _, _ in intents}
            rec.update(status=po.SUBMITTING, at=now.isoformat(timespec="seconds"), orders=sorted(orders),
                       clipped=clipped, skipped=skipped, round=rnd)
            lt["bp_clipped"] = True                 # until every order of the pass is at the broker
            rep["postopen"] = rec
            if cfg.execute:
                for c, o, spec in intents:
                    pend["orders"].setdefault(c, {"symbol": o.symbol, "side": o.side.value, "qty": o.qty,
                                                  "tif": "day", "leg": o.leg, "order_type": spec.order_type,
                                                  "limit_price": spec.limit_price, "pass": "postopen",
                                                  "prior_close": prices.get(o.symbol),
                                                  "current_price": current.get(o.symbol),
                                                  "price_ref": quotes.get(o.symbol, {}).get("price_ref")})
                save_state(spath, state)            # intent recorded before anything is sent (status "submitting")
            for c, o, spec in intents:
                done.append((c, o, spec))
                if not cfg.execute:
                    rep["orders"].append(self._order_row(o, c, "dry-run (not submitted)", spec))
                    continue
                if error:
                    rep["orders"].append(self._order_row(o, c, "not submitted (earlier error)", spec))
                    continue
                if o.symbol in po_rejected:
                    rep["orders"].append(self._order_row(o, c, "not submitted (the broker rejected this symbol's "
                                                               "order earlier this run)", spec))
                    continue
                t_submit = datetime.now(UTC)
                status = self._submit(OrderRequest(o.symbol, o.qty, o.side, "day", c, spec.order_type,
                                                   spec.limit_price))
                sent_at[c] = (t_submit, datetime.now(UTC))
                if self._order_only_rejection(c, status) and len(po_rejected) < MAX_ASSET_REJECTIONS:
                    # one order refused for its own parameters (review 2026-12-20): the pass's other legs still
                    # go out (as in the morning run). The pass still ends as an error below, so it stays
                    # "submitting" and a later run retries this leg, skipping the ids already at the broker
                    po_rejected[o.symbol] = status[:300]
                    self._alert_once(state, "order_rejected", o.symbol, fd,
                                     f"{o.symbol}: post-open order {c} rejected for its own parameters "
                                     f"({status[:200]}); skipped, the pass's other orders go on")
                elif status.startswith("error"):
                    error = status
                    self._alert(state, f"post-open order {c} failed: {status}; the rest waits for the next run's "
                                       f"repair")
                elif side is Side.SELL:
                    sold.append(c)
                rep["orders"].append(self._order_row(o, c, status, spec))
            if error:
                break
        if po_rejected:
            rep["order_rejected"] = po_rejected
            error = error or (f"post-open order(s) for {sorted(po_rejected)} rejected for their own parameters; "
                              f"the pass's other orders were placed, a later run retries these")
        rec.setdefault("skipped", skipped)
        new = orders - prev                     # this pass's own orders (the top-up: beyond the first pass's)
        why = None if new else ("nothing fits the budget (the sells' cash isn't there): repair next run"
                                if clipped else "nothing left to complete (every leg filled)")
        if skipped and not new:
            why = f"{len(skipped)} leg(s) skipped (price beyond the original collar): repair next run"
            if sell_only:
                why = f"{len(skipped)} sell(s) skipped (price beyond the collar): the next morning's {sell_only} " \
                      f"re-plans them"
        rec.update(why=why, clipped=clipped)
        rep["postopen"] = rec
        if clipped:
            rep["notes"].append(f"post-open pass clipped (budget ${rec.get('budget') or 0:,.0f}): the rest waits for "
                                f"the next run's repair")
        for x in skipped:
            rep["notes"].append(f"post-open {x['side']} {x['symbol']} skipped: {x['reason']}")
        tel = cfg.execute and cfg.telemetry and bool(done)
        if tel:
            self._telemetry_submissions(state, done, done, sent_at, quotes, prices, cfg.order_policy, t, fd,
                                        None, phase="postopen")
        if cfg.execute and not error:
            for row in rep["orders"]:
                info = self._lookup(row["client_order_id"])
                row["broker_status"] = info.status if info else "missing"
                if info is None or info.status in ("rejected", "canceled", "expired"):
                    self._alert(state, f"post-open order {row['client_order_id']} is {row['broker_status']}")
        if error:                               # stays "submitting": a later run re-plans, skipping ids at the broker
            rep["error"] = error
        else:
            final = "submitted" if orders else "none"
            open_sells = self._open_pass_sells(orders) if cfg.execute and rnd == 1 and not sell_only else []
            topup = cfg.execute and rnd == 1 and not sell_only and bool(buy_syms)
            after = po.topup_after(now, hi) if topup and (clipped or open_sells) else None
            # live: the top-up also invests what the fills left above the target cash buffer, due at once (the
            # same run does it once this pass's buys filled, `LiveModeEngine._postopen`; audit 2 N3)
            invest = topup and after is None and self.INVEST_LEFTOVER and now < hi
            if invest:
                after = now
            if after is not None:               # one top-up pass later this morning buys what the cash then covers
                rec["pass1"] = {"status": final, "orders": sorted(orders), "clipped": clipped,
                                "budget": rec.get("budget"), "why": why, "sells_open": open_sells, "at": rec.get("at")}
                rec.update(status=po.TOPUP, topup_after=after.isoformat(timespec="seconds"),
                           topup_why=TOPUP_INVEST if invest else
                           "buys clipped" if clipped else f"{len(open_sells)} sell(s) still open")
                rep["notes"].append(f"post-open top-up pass due from {after:%H:%M} ET ({rec['topup_why']}): it buys "
                                    f"what the cash then covers")
            else:
                rec["status"] = final
            # A buy this pass skipped (price beyond the collar) is still short even when the pending record looks done:
            # the morning's clip cut it to nothing, its clipped leg filled, or the first pass's order superseded it.
            # (The live leftover-cash top-up only adds to buys placed in full: there, only what pass 1 skipped too.)
            short = {x["symbol"] for x in skipped if x["side"] == "buy"}
            if rnd == 2 and rec.get("topup_why") == TOPUP_INVEST:
                short &= gapped
            rec.pop("short", None)
            if short:
                rec["short"] = sorted(short)
            lt["bp_clipped"] = clipped or bool(short)      # every buy placed in full: no longer a clipped trade
        if cfg.execute:
            rep["superseded"] = self._mark_superseded(pend, existing0, orders, in_band, cid_of)
        # the pass ran: the shadow simulator replays it for this day (not before). Not a sell-only pass: the
        # simulator's real auction fills those sells at the open already (paper-vs-sim tracking measures the gap)
        if cfg.execute and not error and not sell_only:
            for d in state.get("decisions", []):
                if d.get("fill_date") == str(today):
                    d["postopen"] = True
        return self._postopen_finish(state, spath, rep, "error" if error else "ok")

    def _open_pass_sells(self, orders: set[str]) -> list[str]:
        """This fill day's first-pass sells (``…-sp``) still open at the broker (their cash isn't there yet)."""
        return [c for c in sorted(orders) if c.endswith(f"-s{po.LEG}")
                and (i := self._lookup(c)) is not None and not i.is_terminal]

    @staticmethod
    def _morning_filled(pend: dict, existing: dict, side: Side) -> dict[str, float]:
        """Shares the morning's (non-post-open) legs of `side` filled, by symbol, from the settled broker orders."""
        out: dict[str, float] = {}
        for c, it in pend["orders"].items():
            info = existing.get(c)
            if it.get("pass") == "postopen" or po.is_postopen_cid(c) or info is None or it.get("side") != side.value:
                continue
            out[it["symbol"]] = out.get(it["symbol"], 0.0) + float(info.filled_qty or 0.0)
        return out

    def _postopen_snapshot(self, acct, positions: dict[str, float], existing: dict, prices: dict[str, float]):
        """(equity, offset, order buying power, open buy reserve, open buy qty, open sell qty) for the pass's
        planner, from the account / positions / this fill day's orders now; None when equity ≤ 0."""
        cfg = self.cfg
        eq_ref = acct.cash + sum(q * prices.get(s, 0.0) for s, q in positions.items())
        if eq_ref <= 0:
            return None
        cap = self._sizing_cap()
        equity = eq_ref if cap is None else min(eq_ref, cap)
        offset = eq_ref - equity
        obp = acct.order_buying_power
        if cfg.assume_cash_buying_power:
            obp = min(obp, acct.cash) if obp is not None else acct.cash
        open_buys, open_qty, open_sell = 0.0, {}, {}     # this fill day's orders still open (e.g. a morning `f` leg)
        for o in existing.values():
            if o.is_terminal:
                continue
            left = max(float(o.qty) - float(o.filled_qty or 0.0), 0.0)
            if o.side == "buy":
                open_buys += left * float(o.limit_price if o.limit_price is not None else prices.get(o.symbol, 0.0))
                open_qty[o.symbol] = open_qty.get(o.symbol, 0.0) + left
            else:
                open_sell[o.symbol] = open_sell.get(o.symbol, 0.0) + left
        return equity, offset, obp, open_buys, open_qty, open_sell

    def _wait_terminal(self, cids: list[str]) -> None:
        """Wait (≤ `postopen_sell_wait_s`) until the post-open sells `cids` are terminal (a marketable limit fills in
        seconds). Never raises; with a fixed clock (tests, dry runs) it looks once. A broker with its own virtual
        clock (`FakeBroker.sleep` / `.monotonic`) is waited on in that clock."""
        virtual = callable(getattr(self.broker, "sleep", None)) and callable(getattr(self.broker, "monotonic", None))
        mono = self.broker.monotonic if virtual else _time.monotonic
        sleep = self.broker.sleep if virtual else _time.sleep
        deadline = mono() + max(self.cfg.postopen_sell_wait_s, 0.0)
        while True:
            infos = [self._lookup(c) for c in cids]
            if all(i is None or i.is_terminal for i in infos) or self.cfg.now is not None or mono() >= deadline:
                return
            sleep(2.0)

    def _funded_account(self, before, sold: list[str], rep: dict) -> Any:
        """The account the post-open buys are sized from: read until cash and buying power are the same on two
        reads 3 s apart (≤ `postopen_funds_wait_s`), so a figure still catching up with the sells' fills doesn't cut
        the buys (slot5 11-06: sells filled in 7 s, buys still cut to 80%, the rest waited for the next open). What
        was seen goes in the report (`postopen_funding`), so a cut that remains is known to be a real limit. Never
        raises beyond the broker's own errors; with a fixed clock (tests, dry runs) it reads once."""
        virtual = callable(getattr(self.broker, "sleep", None)) and callable(getattr(self.broker, "monotonic", None))
        mono = self.broker.monotonic if virtual else _time.monotonic
        sleep = self.broker.sleep if virtual else _time.sleep
        start = mono()
        deadline = start + max(self.cfg.postopen_funds_wait_s, 0.0)
        acct, reads = self.broker.get_account(), 1
        while self.cfg.now is None and mono() < deadline:
            sleep(3.0)
            nxt = self.broker.get_account()
            reads += 1
            same = (nxt.cash, nxt.buying_power) == (acct.cash, acct.buying_power)
            acct = nxt
            if same:
                break
        open_sells = sum(1 for c in sold if (i := self._lookup(c)) is not None and not i.is_terminal)
        rep["postopen_funding"] = {"cash_before_sells": before.cash, "buying_power_before_sells": before.buying_power,
                                   "cash": acct.cash, "buying_power": acct.buying_power, "reads": reads,
                                   "waited_s": round(mono() - start, 1), "sells_still_open": open_sells}
        return acct

    @staticmethod
    def _mark_superseded(pend: dict, existing: dict, orders: set[str], in_band: set[tuple[str, str]],
                         cid_of) -> list[dict]:
        """Mark each morning leg that ended unfilled (expired / canceled / partly filled, or never accepted) and
        that this pass completed: ``superseded_by`` = the pass order's client id (counted done at the next
        reconciliation once that order FILLED) or ``in_band`` (nothing was left to trade)."""
        out = []
        for c, it in pend["orders"].items():
            if it.get("pass") == "postopen" or it.get("superseded_by"):
                continue
            info = existing.get(c)
            if info is not None and (not info.is_terminal or info.status == "filled"):
                continue
            side = Side.BUY if it.get("side") == "buy" else Side.SELL
            pc = cid_of(it["symbol"], side)
            by = pc if pc in orders else ("in_band" if (it["symbol"], side.value) in in_band else None)
            if by is None:
                continue
            it["superseded_by"] = by
            out.append({"client_order_id": c, "symbol": it["symbol"], "side": side.value,
                        "status": info.status if info else "never submitted", "superseded_by": by})
        return out

    def _still_in_postopen_window(self, sess) -> bool:
        if self.cfg.now is not None:
            return True
        try:
            now = self.broker.get_clock().timestamp.astimezone(NY)
        except BrokerError:
            return True
        lo, hi = po.window(sess.open, sess.close)
        return lo <= now < hi

    def _still_in_window(self) -> bool:
        """Re-read the clock right before submitting (a long input build can run past the OPG cutoff)."""
        if self.cfg.now is not None:
            return True
        try:
            clock = self.broker.get_clock()
        except BrokerError:
            self._clock_read_at = _time.monotonic()     # don't re-ask before the next batch
            return True        # can't tell: the broker rejects late OPG orders itself
        local = clock.timestamp.astimezone(NY)
        self._last_clock = local.isoformat(timespec="seconds")
        self._clock_read_at = _time.monotonic()
        self._clock_left_s = (datetime.combine(local.date(), self.cfg.window_end, NY) - local).total_seconds()
        return local.time() < self.cfg.window_end and not clock.is_open

    def _cutoff_passed(self, sent: int) -> bool:
        """Between submission batches: re-read the broker clock every `SUBMIT_CLOCK_EVERY` new orders (when
        `SUBMIT_CLOCK_MAX_S` passed since the last read, or before every order once the last read was within
        `SUBMIT_CLOCK_NEAR_S` of the cutoff) and stop sending new orders once it is at/after `window_end`. The
        legs not sent stay in `pending` (never submitted); the next session's morning run re-plans them (the
        post-open pass is blocked: the morning didn't complete)."""
        if sent == 0 or self.cfg.now is not None:
            return False
        stale = _time.monotonic() - getattr(self, "_clock_read_at", 0.0) >= SUBMIT_CLOCK_MAX_S
        near = getattr(self, "_clock_left_s", math.inf) < SUBMIT_CLOCK_NEAR_S
        batch = sent % SUBMIT_CLOCK_EVERY == 0 and sent != getattr(self, "_cutoff_checked", -1)
        if not (batch or stale or near):
            return False
        self._cutoff_checked = sent
        return not self._still_in_window()

    def _reconcile_only_day(self, strat, state: dict, sessions: pd.DatetimeIndex, t: pd.Timestamp,
                            fill_day: pd.Timestamp, ks: str | None, hold, resync: bool) -> bool:
        """`light_off_rebalance` slots: True when the full run would end in "not a rebalance day: holding"."""
        cfg = self.cfg
        if not cfg.light_off_rebalance or strat.kind != "signal" or ks == "flatten":
            return False
        rb = getattr(strat.strategy, "rebalance", "monthly")
        if not isinstance(rb, str) or rb == "daily":
            return False
        rdates = rebalance_dates(sessions, rb)
        if t in rdates:
            return False
        lt = state.get("last_target")
        if lt is None or lt.get("fill_date") == str(fill_day.date()):
            return False
        past = rdates[rdates <= t]
        if len(past) and missed_rebalance(lt, past.max(), rb):     # the full run catches it up (reason resume)
            return False
        if not lt.get("complete", True) and self._repairs_left(lt):
            return False
        return not (state.get("held") or resync)

    def _repairs_left(self, lt: dict) -> bool:
        """MR-3: a repair after a run whose only shortfall was paper partial fills doesn't use the retry budget
        (`repair_attempts` < `repair_limit`); those repairs have their own cap, `PARTIAL_REPAIR_LIMIT`."""
        return (lt.get("repair_attempts", 0) < self.cfg.repair_limit
                and lt.get("partial_repairs", 0) < PARTIAL_REPAIR_LIMIT)

    def _alert_if_repairs_exhausted(self, state: dict, fill_day: pd.Timestamp) -> None:
        """MR-3: the last trade is still incomplete and no repair is left: say so once (LOG via engine_alerts)."""
        lt = state.get("last_target")
        if (not lt or lt.get("complete", True) or lt.get("fill_date") == str(fill_day.date())
                or self._repairs_left(lt) or lt.get("exhausted_alerted")):
            return
        lt["exhausted_alerted"] = True
        self._alert(state, f"trade of {lt.get('fill_date')} ({lt.get('reason')}) still incomplete after "
                           f"{lt.get('repair_attempts', 0)} repair(s) + {lt.get('partial_repairs', 0)} partial-fill "
                           f"repair(s): repairs exhausted, under target until the next rebalance or resume")

    def _light_run(self, state: dict, spath: Path, acct, positions: dict[str, float], prev_fills,
                   sessions: pd.DatetimeIndex, t: pd.Timestamp, rcfg: RebalanceConfig, rb: str) -> dict:
        """Reconcile-only run: held names' bars + data checks, fills, performance; no universe or strategy."""
        rep, scfg = self.report, self.cfg.safeguards
        need = sorted(set(positions) | {scfg.benchmark})
        start = sessions[sessions <= t][-30:].min()
        try:
            bars = self.data.daily_bars(need, start.date(), t.date(), "all")
        except Exception as e:  # noqa: BLE001
            self.checks.add(Check("data_fetch", False, "abort", f"bar download failed: {e}"))
            rep["status"] = "aborted"
            return self._finish(state, spath, rep, complete=False)
        self.checks.extend(check_data(bars, need, t.date(), scfg, self.data.corporate_action_symbols))
        if self.checks.aborted:
            rep["status"] = "aborted"
            return self._finish(state, spath, rep, complete=False)
        prices = {s: float(df["close"].loc[:t].iloc[-1]) for s, df in bars.items() if len(df.loc[:t])}
        self._record_previous_fills(state, prev_fills)
        lt = state.get("last_target") or {}
        rep["decision"] = {"rebalance": rb, "is_decision_day": False, "last_decision": lt.get("decision_date"),
                           "n_targets": len(lt.get("weights") or {}), "light": True}
        rep["trade_reason"] = None
        rep["notes"].append(f"reconcile-only day ({rb} strategy, not a rebalance day, nothing pending): "
                            f"universe and strategy not computed; holding")
        rep["status"] = "ok"
        self._performance(state, acct, positions, prices, t, rcfg)
        return self._finish(state, spath, rep, complete=True)

    def _record_previous_fills(self, state: dict, prev_fills) -> None:
        """Shadow fills (and, with cost_log, cost rows) of the previous run, from its fill day's raw opens."""
        if not prev_fills:
            return
        rep = self.report
        fd, infos = prev_fills
        try:
            raw = self.data.daily_bars(sorted({o.symbol for o in infos}), date.fromisoformat(fd),
                                       date.fromisoformat(fd), "raw")
            opens = {s: float(df["open"].iloc[0]) for s, df in raw.items() if len(df)}
        except Exception as e:  # noqa: BLE001
            opens = {}
            rep["notes"].append(f"shadow: raw opens unavailable ({e})")
        state.setdefault("shadow_fills", []).extend(fill_slippage(infos, opens, fd))
        if self.cfg.cost_log:
            from alpha_bot.execution import costlog

            rows = costlog.cost_rows(infos, self._prev_intents, opens, fd)
            state["cost_log"] = (state.get("cost_log", []) + rows)[-costlog.MAX_STATE_ROWS:]
            rep["costs_previous_fill"] = costlog.cost_summary(rows)
            rep["costs_all"] = costlog.cost_summary(state["cost_log"])
            if self.cfg.execute:
                costlog.append_csv(Path(self.cfg.report_dir) / "costs.csv", rows)
        if self.cfg.execute and self.cfg.telemetry:
            try:            # the monitor usually joined these after the fill day's close; this is the fallback
                from alpha_bot.execution import telemetry

                telemetry.finalize(self.cfg.report_dir, {o.client_order_id: o for o in infos}, {fd: opens},
                                   "engine", date.fromisoformat(self.report["now"][:10]), {fd})
            except Exception as e:  # noqa: BLE001 - observation only: never fail the run
                rep["notes"].append(f"execution telemetry: fill join failed ({type(e).__name__}: {e})"[:300])

    def _telemetry_submissions(self, state: dict, planned: list[tuple], intents: list[tuple], sent: dict,
                               info: dict, prices: dict[str, float], policy, t: pd.Timestamp,
                               fill_day: pd.Timestamp, clip: dict | None, phase: str = "preopen") -> None:
        """Execution telemetry, phase 1 (execution/telemetry.py): one submission record per planned leg. Reads
        what the run already decided and did; writes only reports/<slot>/execution.json. Never raises.
        `phase` ``postopen``: the post-open pass's orders (judged vs the quote mid at submission)."""
        try:
            from alpha_bot.execution import telemetry

            rep = self.report
            status = {r.get("client_order_id"): str(r.get("status")) for r in rep.get("orders", [])}
            deferred = {d["client_order_id"]: d.get("reason", "deferred") for d in rep.get("deferred") or []}
            clipped = {r["client_order_id"] for r in (clip or {}).get("legs", [])}
            final = {cid: (o, spec) for cid, o, spec in intents}
            whole_only = state.get("whole_only") or {}
            recs = []
            for cid, o0, spec0 in planned:
                o, spec = final.get(cid, (o0, spec0))
                st = status.get(cid) or (f"not submitted (deferred: {deferred[cid]})" if cid in deferred
                                         else "not submitted")
                why = []
                if cid in clipped:
                    why.append("bp_clipped")
                if cid in deferred:
                    why.append("deferred")
                if "whole shares only" in st or (cid in deferred and "whole shares" in deferred[cid]) \
                        or whole_only.get("order") == cid:
                    why.append("whole_only")
                if st.startswith("error"):
                    why.append("error")
                if spec is not None and spec.order_type == "limit":
                    why.append("collar")
                ts = sent.get(cid, (None, None))
                recs.append(telemetry.submission_record(
                    slot=self.cfg.slot, strategy=self.cfg.strategy, cid=cid, order=o, spec=spec,
                    fill_date=str(fill_day.date()), decision_date=str(t.date()), decided_at=rep.get("generated_at"),
                    decision_price=(info.get(o.symbol) or {}).get("prior_close", prices.get(o.symbol)),
                    quote=info.get(o.symbol), submit_ts=ts[0], ack_ts=ts[1], submit_status=st,
                    planned_qty=o0.qty, resize_reason=why, policy=policy, phase=phase))
            telemetry.record_submissions(self.cfg.report_dir, recs)
        except Exception as e:  # noqa: BLE001 - observation only: never fail the run
            self.report["notes"].append(f"execution telemetry: submission record failed ({type(e).__name__}: {e})"
                                        [:300])

    def _cost_info(self, bars: dict[str, pd.DataFrame], symbols: list[str], prices: dict[str, float],
                   t: pd.Timestamp) -> dict[str, dict]:
        """symbol → {prior_close, modeled_bps, quote_bid, quote_ask, quote_ts} at submission. Never raises."""
        from alpha_bot.execution import costlog

        syms = sorted(set(symbols))
        out = {s: {"prior_close": prices.get(s)} for s in syms}
        try:
            for s, c in costlog.modeled_cost_bps(bars, syms, t).items():
                out[s]["modeled_bps"] = round(c, 2)
        except Exception as e:  # noqa: BLE001 - a logging aid must not stop the trade
            self.report["notes"].append(f"cost log: modeled cost unavailable ({type(e).__name__}: {e})")
        quotes_fn = getattr(self.data, "latest_quotes", None)
        if quotes_fn is not None and syms:
            try:
                kw = {"timeout": QUOTE_TIMEOUT_S} if _accepts(quotes_fn, "timeout") else {}
                for s, q in quotes_fn(syms, **kw).items():
                    if s in out:
                        out[s].update(quote_bid=q.get("bid"), quote_ask=q.get("ask"), quote_ts=q.get("ts"))
            except Exception as e:  # noqa: BLE001
                self.report["notes"].append(f"cost log: quotes unavailable ({type(e).__name__}: {e})")
        return out

    def _quotes(self, symbols: list[str], prices: dict[str, float], last: bool = False,
                opened_at: datetime | None = None) -> dict[str, dict]:
        """symbol → {prior_close, quote_bid, quote_ask, quote_ts[, last, last_ts]}: the post-open pass's quotes at
        submission, for its limits (`current_price`) and the telemetry (no modeled cost: the cost model is the
        auction's). `last`: also the latest trade of the symbols whose quote gives no usable price. Never raises;
        a failure is a note (the pass then collars around the prior close only)."""
        syms = sorted(set(symbols))
        out = {s: {"prior_close": prices.get(s)} for s in syms}
        quotes_fn = getattr(self.data, "latest_quotes", None)
        if quotes_fn is not None and syms:
            try:
                kw = {"timeout": QUOTE_TIMEOUT_S} if _accepts(quotes_fn, "timeout") else {}
                for s, q in quotes_fn(syms, **kw).items():
                    if s in out:
                        out[s].update(quote_bid=q.get("bid"), quote_ask=q.get("ask"), quote_ts=q.get("ts"))
            except Exception as e:  # noqa: BLE001 - observation only
                self.report["notes"].append(f"execution telemetry: quotes unavailable ({type(e).__name__}: {e})"
                                            [:300])
        trades_fn = getattr(self.data, "latest_trades", None)
        need = [s for s in syms if current_price({k: v for k, v in out[s].items() if k.startswith("quote")},
                                                 opened_at) is None
                or (quote_spread(out[s], opened_at) or 0.0) > SPREAD_GUARD]     # the spread guard's reference
        if last and trades_fn is not None and need:
            try:
                kw = {"timeout": QUOTE_TIMEOUT_S} if _accepts(trades_fn, "timeout") else {}
                for s, x in trades_fn(need, **kw).items():
                    if s in out:
                        out[s].update(last=x.get("price"), last_ts=x.get("ts"))
            except Exception as e:  # noqa: BLE001 - a missing price only means the prior-close collar
                self.report["notes"].append(f"post-open: last trades unavailable ({type(e).__name__}: {e})"[:300])
        return out

    def _lookback_days(self) -> float:
        return max(self.cfg.lookback_sessions, 260) * 1.5 + 30

    def _lookup(self, cid: str) -> OrderInfo | None:
        try:
            return self.broker.get_order_by_client_id(cid)
        except BrokerError:
            return None

    def _submit(self, req: OrderRequest) -> str:
        for attempt in range(self.cfg.submit_retries + 1):
            try:
                self.broker.submit_order(req)
                return "submitted"
            except DuplicateClientOrderId:
                return "already submitted (duplicate id)"
            except BrokerError as e:
                # it may have landed despite the error: look before retrying
                info = self._lookup(req.client_order_id)
                if info is not None:
                    return f"submitted (confirmed after error: {e})"
                if e.status_code is not None and 400 <= e.status_code < 500 and e.status_code != 429:
                    self._reject_codes[req.client_order_id] = e.status_code
                    return f"error: rejected ({e})"
                if attempt < self.cfg.submit_retries:
                    _time.sleep(self.cfg.retry_wait_s * (attempt + 1))
                    continue
                return f"error: {e}"
        return "error: unreachable"

    def _order_only_rejection(self, cid: str, status: str) -> bool:
        """True when the broker refused THIS order for its own parameters (see `ORDER_REJECTION_CODES`); False for
        anything that could hit every order (account, keys, buying power) or that we can't classify."""
        detail = status.split("rejected:", 1)[-1]      # the broker's text, without our "submit SYM side qty" prefix
        return (status.startswith("error: rejected") and self._reject_codes.get(cid) in ORDER_REJECTION_CODES
                and not ACCOUNT_REJECTION.search(detail))

    def _spec(self, o, prices: dict[str, float], reason: str | None):
        return to_order_spec(o.symbol, o.side, o.qty, o.time_in_force, prices.get(o.symbol, o.est_price),
                             self.cfg.policy_for(reason), o.leg)

    @staticmethod
    def _order_row(o, cid, status, spec=None) -> dict:
        return {"symbol": o.symbol, "side": o.side.value, "qty": o.qty, "tif": o.time_in_force, "leg": o.leg,
                "est_price": o.est_price, "est_notional": o.notional, "client_order_id": cid, "status": status,
                "order_type": spec.order_type if spec else "market",
                "limit_price": spec.limit_price if spec else None}

    def _reconcile(self, state: dict, positions: dict[str, float], fill_day: pd.Timestamp, now: datetime):
        """Check broker positions vs. expected. Returns (fill_date, orders) of the finished previous run."""
        cfg, scfg = self.cfg, self.cfg.safeguards
        base = state.get("baseline")
        if base is None:
            why = self._first_run_problem(positions)
            if why:     # live: never adopt (and later sell) what the account already held (audit N1, 2026-12-28)
                self.checks.add(Check("first_run_holdings", False, "halt", why))
                self._alert(state, why)
                return None
            state["baseline"] = {"as_of": now.isoformat(), "positions": positions}
            self.checks.add(Check("reconciliation", True, detail="first run: baseline = broker positions"))
            return None
        expected = dict(base["positions"])
        pend = state.get("pending")
        infos: list[OrderInfo] = []
        never: list[str] = []
        if pend:
            for cid in pend["orders"]:
                info = self.broker.get_order_by_client_id(cid)
                if info is None:
                    never.append(cid)
                    continue
                infos.append(info)
                expected[info.symbol] = expected.get(info.symbol, 0.0) + info.signed_filled_qty
        expected = {s: q for s, q in expected.items() if abs(q) > 1e-12}
        known = set(pend["orders"]) if pend else set()
        after = datetime.fromisoformat(base["as_of"]) - timedelta(minutes=1)
        # B3 (rehearsal 2026-11-02, M5): this fill day's OWN deterministic ids (this slot + strategy) that the state
        # doesn't know were placed by a racing runner (another checkout of this engine). They aren't foreign: the
        # submission step adopts them into the pending record and submits nothing new (`_defer_legs`), so whichever
        # runner's push wins, the state matches the broker. Any other unknown order still halts.
        own = cid_prefix(fill_day.date(), cfg.strategy, cfg.slot)
        unknown = [o for o in self.broker.get_orders(after=after) if o.client_order_id not in known
                   and not (o.client_order_id or "").startswith(own)]
        same_day = bool(pend) and pend["fill_date"] == str(fill_day.date())
        stale_open = [o for o in infos if not o.is_terminal] if pend and not same_day else []
        self.report["reconciliation"] = {"expected": expected, "broker": positions,
                                         "pending_fill_date": pend["fill_date"] if pend else None,
                                         "pending_orders": len(known), "never_submitted": never,
                                         "unknown_orders": [o.client_order_id or o.id for o in unknown]}
        if stale_open:
            for o in stale_open:
                if cfg.execute:
                    try:
                        self.broker.cancel_order(o.id)
                    except BrokerError as e:
                        self.log(f"cancel {o.id} failed: {e}")
            self.checks.add(Check("stale_open_orders", False, "halt",
                                  f"{len(stale_open)} orders from {pend['fill_date']} still open; cancel requested"))
            self._alert(state, "reconciliation halted: stale open orders")
            return None
        for o in unknown:
            self.checks.add(Check("unknown_order", False, "halt",
                                  f"order {o.client_order_id or o.id} ({o.symbol} {o.side} {o.qty}) not placed by "
                                  f"this engine", o.symbol))
        checks, bad = reconcile_positions(expected, positions, scfg)
        split_ok = sorted({c.symbol for c in checks if c.name == "reconcile_split" and c.symbol})
        if split_ok:        # the broker applied a split (live always; paper if it ever does): no paper shares owed
            rec = state.setdefault("corporate", {}).setdefault("broker_split", {})
            rec.update({s: str(fill_day.date()) for s in split_ok})
            keep = str(fill_day.date() - timedelta(days=90))
            for s in [s for s, d in rec.items() if d < keep]:
                del rec[s]
        if bad:
            checks = self._explain_by_corporate_action(state, checks, bad, expected, base["as_of"], fill_day)
        self.checks.extend(checks)
        if bad or unknown:
            sig = mismatch_signature(bad) + "|" + ",".join(sorted(o.id for o in unknown))
            m = state.get("mismatch")
            if not (m and m.get("signature") == sig):
                m = {"signature": sig, "days": [], "first_seen": now.isoformat()}
            fd = str(fill_day.date())
            if fd not in m["days"]:          # count distinct days, not cron retries within one morning
                m["days"].append(fd)
            m["count"] = len(m["days"])
            state["mismatch"] = m
            open_now = [o for o in self.broker.get_orders(status="open")]
            if scfg.rebaseline_after is not None and m["count"] >= scfg.rebaseline_after and not open_now:
                self._alert(state, f"mismatch persisted {m['count']} runs: re-baselining to broker positions "
                                   f"({sorted(bad)}; unknown orders {len(unknown)})")
                self.checks.checks = [c if c.action != "halt" else Check(c.name, False, "none",
                                                                          c.detail + " (re-baselined)", c.symbol)
                                      for c in self.checks.checks]
                state["baseline"] = {"as_of": now.isoformat(), "positions": positions}
                state["pending"] = None
                state["mismatch"] = None
                if state.get("last_target"):
                    state["last_target"]["complete"] = False
                return None
            if scfg.rebaseline_after is None:
                # the live account (audit M1, 2026-12-27): a manual trade by the owner must never become the
                # baseline, or the next trade sells it to its target. Halt every session until it is resolved
                self._alert(state, f"reconciliation mismatch (session {m['count']}; never re-baselined "
                                   f"automatically on this account): {bad} (symbol: (expected, broker) shares), "
                                   f"unknown orders={len(unknown)}; trading halted. To resume: return the account "
                                   f"to the expected positions (undo the manual trade / cancel the unknown order), "
                                   f"or, if the broker's positions are intended, reset this slot's baseline to them "
                                   f"by hand after review; the next run re-checks")
                return None
            self._alert(state, f"reconciliation mismatch ({m['count']}/{scfg.rebaseline_after}): "
                               f"{ {s: v for s, v in bad.items()} } unknown={len(unknown)}; halted, will retry")
            return None
        state["mismatch"] = None
        if pend and not same_day:
            # a morning leg that ended unfilled but that the post-open pass completed (execution/postopen.py:
            # Alpaca paper lets most OPG limit legs expire) is done once the pass's order filled; it is a paper
            # artifact, not a collar miss, so it doesn't count toward the collar alerts either
            by_cid = {o.client_order_id: o for o in infos}

            def superseded(cid: str) -> bool:
                by = pend["orders"].get(cid, {}).get("superseded_by")
                return by == "in_band" or (by is not None and by in by_cid and by_cid[by].status == "filled")

            sup = sorted([o.client_order_id for o in infos if o.status != "filled" and superseded(o.client_order_id)]
                         + [c for c in never if superseded(c)])
            if sup:
                self.report["reconciliation"]["superseded_by_postopen"] = sup
                self.report["notes"].append(f"{len(sup)} leg(s) of {pend['fill_date']} unfilled in the opening "
                                            f"auction were completed by the post-open pass (paper OPG artifact)")
            never = [c for c in never if c not in sup]
            all_infos = infos
            infos = [o for o in infos if o.client_order_id not in sup]     # judged for completeness / collar
            full = not never and all(o.status == "filled" for o in infos)
            lt = state.get("last_target")
            matched = bool(lt and lt.get("fill_date") == pend["fill_date"])
            if matched:
                lt["complete"] = full and not lt.get("bp_clipped")   # clipped buys: repair buys the rest
            # collared limit legs that ended (partly) unfilled: a known zero/short fill, retried by repair.
            # Two causes, kept apart (audit 2026-11 #3): a ZERO fill is a collar miss (the open was outside the
            # limit); a PARTIAL fill is Alpaca paper's random partial auction fill (remainder canceled ~30 s after
            # the open), not a gap. Only zero fills count towards the "persistent gap or bad limit?" alert.
            intent = pend["orders"]
            collar = [o for o in infos if (intent.get(o.client_order_id, {}).get("order_type") or o.order_type)
                      == "limit" and o.status in COLLAR_MISS_STATUSES and o.filled_qty < o.qty - 1e-9]
            zero = [o for o in collar if o.filled_qty <= 1e-9]
            part = [o for o in collar if o.filled_qty > 1e-9]
            self.report["reconciliation"]["collar_unfilled"] = [
                {"client_order_id": o.client_order_id, "symbol": o.symbol, "side": o.side, "qty": o.qty,
                 "filled_qty": o.filled_qty, "status": o.status, "filled_avg_price": o.filled_avg_price,
                 "kind": "zero_fill" if o.filled_qty <= 1e-9 else "partial_fill",
                 "limit_price": intent.get(o.client_order_id, {}).get("limit_price", o.limit_price)} for o in collar]
            if part:
                state["collar_partials"] = state.get("collar_partials", 0) + 1
                self.report["notes"].append(
                    f"partial fill on {pend['fill_date']} (paper auction partial; the rest was canceled): "
                    f"{[(o.symbol, o.side, o.filled_qty, o.qty) for o in part]}; repair retries next run")
            else:
                state["collar_partials"] = 0
            if zero:
                state["collar_misses"] = state.get("collar_misses", 0) + 1
                self.report["notes"].append(
                    f"not filled (collar) on {pend['fill_date']}: "
                    f"{[(o.symbol, o.side, o.filled_qty, o.qty) for o in zero]}; repair retries next run "
                    f"(consecutive runs with collar misses: {state['collar_misses']})")
                if state["collar_misses"] > cfg.collar_miss_alert_after:
                    self._alert(state, f"collared orders unfilled on {state['collar_misses']} consecutive runs "
                                       f"({sorted({o.symbol for o in zero})}): persistent gap or bad limit?")
            else:
                state["collar_misses"] = 0
            other = [o for o in infos if o.status != "filled" and o not in collar]
            # MR-3: zero and partial fills count together for the "still not filled" streak (a partial day no
            # longer resets it); the repair after a partial-only shortfall doesn't use the retry budget
            state["collar_unfilled_runs"] = state.get("collar_unfilled_runs", 0) + 1 if collar else 0
            if (collar and state["collar_unfilled_runs"] > cfg.collar_miss_alert_after
                    and not (zero and state["collar_misses"] > cfg.collar_miss_alert_after)):
                self._alert(state, f"collared orders not fully filled on {state['collar_unfilled_runs']} consecutive "
                                   f"runs (zero fills {len(zero)}, partial fills {len(part)} this run: "
                                   f"{sorted({o.symbol for o in collar})}); repair keeps retrying")
            if matched:
                lt["partial_only"] = bool(part) and not zero and not other and not never \
                    and not lt.get("bp_clipped")
            if other or never:
                self.report["notes"].append(f"orders of {pend['fill_date']} not fully filled: "
                                            f"{[(o.symbol, o.status, o.filled_qty, o.qty) for o in infos]}"
                                            f"{' never submitted: ' + str(never) if never else ''}")
            infos = all_infos                   # every order's fills feed the shadow / cost records
            state["baseline"] = {"as_of": now.isoformat(), "positions": positions}
            self._prev_intents = dict(pend["orders"])
            state["pending"] = None
            self.report["previous_orders"] = [{"client_order_id": o.client_order_id, "symbol": o.symbol,
                                               "side": o.side, "qty": o.qty, "filled_qty": o.filled_qty,
                                               "filled_avg_price": o.filled_avg_price, "status": o.status,
                                               "order_type": o.order_type, "limit_price": o.limit_price}
                                              for o in infos]
            return pend["fill_date"], infos
        if not pend:
            state["baseline"] = {"as_of": now.isoformat(), "positions": positions}
        return None

    def _explain_by_corporate_action(self, state: dict, checks: list[Check], bad: dict[str, tuple[float, float]],
                                     expected: dict[str, float], as_of: str, fill_day: pd.Timestamp) -> list[Check]:
        """A position mismatch that a merger / symbol change / spin-off / split in Alpaca's corporate-actions feed
        since the last baseline accounts for, share for share (`corpactions.explain_mismatches`: a split never on
        paper, else broker ≈ expected x ratio; an exchange only if the old symbol vanished and the new one grew by
        ≈ its shares x ratio), is the broker applying it (a LIVE account does): accepted (removed from `bad`, the
        run re-baselines to the broker) instead of halting the whole slot for 3 runs. Any other mismatch, a data
        source without the lookup, or a failed lookup keeps the halt (as before)."""
        fn = getattr(self.data, "position_actions", None)
        if fn is None:
            return checks
        start = datetime.fromisoformat(as_of).date() - timedelta(days=5)
        look = sorted(set(bad) | {s for s, q in expected.items() if q > ca.EPS})    # a spin-off's source too
        try:
            why = ca.explain_mismatches(bad, expected, list(fn(look, start, fill_day.date())),
                                        paper=bool(getattr(self.broker, "paper", False)))
        except Exception as e:  # noqa: BLE001 - unexplained when the lookup fails: halt as before
            self.report["notes"].append(f"corporate-action lookup for the mismatch failed: {e}"[:300])
            return checks
        explained = set(why) & set(bad)
        out = []
        for c in checks:
            if c.name == "reconcile_position" and c.symbol in explained:
                out.append(Check("reconcile_corporate_action", True, "none",
                                 f"{c.detail}: explained by a corporate action since {start} "
                                 f"({why[c.symbol]}); accepted", c.symbol))
            else:
                out.append(c)
        for s in explained:
            bad.pop(s, None)
        if explained:
            self._alert(state, f"position change of {sorted(explained)} accepted: corporate action in the feed")
            if not bad and not any(x.name == "reconciliation" for x in out):
                out.append(Check("reconciliation", True, detail="broker positions match expected after corporate "
                                                                "actions"))
        return out

    def _performance(self, state: dict, acct, positions: dict[str, float], prices: dict[str, float],
                     t: pd.Timestamp, rcfg: RebalanceConfig) -> None:
        rep = self.report
        bench = self.cfg.safeguards.benchmark
        ts = str(t.date())
        if acct.last_equity:        # 0 = no close yet (funded after it): never a 0 in the equity series
            state.setdefault("equity_log", {})[ts] = acct.last_equity
        if state.get("start") is None:
            state["start"] = {"session": ts, "equity": acct.last_equity or acct.equity, "cash": acct.cash,
                              "positions_value": {s: q * prices.get(s, 0.0) for s, q in positions.items()}}
        st = state["start"]
        # paper_return is compared with spy_return (close-to-close through t), so it uses the same price time:
        # last_equity (t's close), not acct.equity, which Alpaca marks at the extended-hours price before the open
        # (an account funded after the last close reports last_equity 0: the broker's equity, as for the start)
        marked = acct.last_equity or acct.equity
        perf: dict[str, Any] = {"start_session": st["session"], "start_equity": st["equity"],
                                "equity": acct.equity, "paper_return": marked / st["equity"] - 1}
        try:
            syms = sorted({bench} | set(st["positions_value"]) |
                          {s for d in state.get("decisions", []) for s in d["weights"]})
            s0 = date.fromisoformat(st["session"])
            if s0 < t.date():
                sb = self.data.daily_bars(syms, s0, t.date(), "split")
                spy = sb[bench]["close"]
                perf["spy_return"] = float(spy.loc[:t].iloc[-1] / spy.loc[pd.Timestamp(s0)] - 1)
                perf["spy_total_return"] = self._total_return(bench, s0, t)
                sessions = spy.loc[pd.Timestamp(s0):t].index
                decs = [d for d in state.get("decisions", []) if pd.Timestamp(d["fill_date"]) <= t]
                sim = simulate_equity(st, decs, sb, sessions, rcfg, self.cfg.slippage_bps,
                                      policy=self.cfg.order_policy, live=self.LIVE_CAPABLE)
                paper = pd.Series({pd.Timestamp(k): v for k, v in state.get("equity_log", {}).items()}).sort_index()
                perf["tracking"] = tracking(paper, sim)
                perf["sim_equity_last"] = float(sim.iloc[-1]) if len(sim) else None
                perf["risk_adjusted"] = risk_adjusted_performance(self.data, paper, spy, s0, t)
            else:
                perf["spy_return"] = 0.0
                perf["tracking"] = {"days": 0}
        except Exception as e:  # noqa: BLE001 - the report must not fail the run
            perf["error"] = f"{type(e).__name__}: {e}"
        fills = state.get("shadow_fills", [])
        perf["shadow_fills_last"] = [f for f in fills if f["fill_date"] == (fills[-1]["fill_date"] if fills else "")]
        perf["shadow_slippage_last"] = slippage_summary(perf["shadow_fills_last"])
        perf["shadow_slippage_all"] = slippage_summary(fills)
        if any(f.get("pass") == "postopen" for f in fills):
            perf["shadow_slippage_postopen"] = slippage_summary(fills, postopen=True)
        if self.cfg.telemetry and any(f.get("pass") == "postopen" for f in fills):
            try:        # post-open fills vs their fill-time reference (execution.json; report only, never state)
                from alpha_bot.execution import telemetry

                fr = fill_ref_summary(with_fill_refs(fills, telemetry.fill_refs(self.cfg.report_dir)))
                if fr["n"]:
                    perf["shadow_slippage_fill_ref"] = fr
            except Exception as e:  # noqa: BLE001 - observation only
                rep["notes"].append(f"shadow: fill-time references unavailable ({type(e).__name__}: {e})"[:300])
        perf["assumed_slippage_bps"] = self.cfg.slippage_bps
        rep["performance"] = perf
        rep["positions"] = {s: {"qty": q, "price": prices.get(s), "value": q * prices.get(s, float("nan")),
                                "weight": q * prices.get(s, float("nan")) / acct.equity if acct.equity else None}
                            for s, q in positions.items()}

    def _total_return(self, symbol: str, s0: date, t: pd.Timestamp) -> float | None:
        """The benchmark's official total return (dividends reinvested: `adjustment=all`) over the same
        sessions as `spy_return` (split-adjusted price only). Paper accounts get no dividends, so the gap
        between the two is the dividend the paper books can't earn; the control slot (slot9) reports
        both (monitor/combined.py)."""
        try:
            df = self.data.daily_bars([symbol], s0, t.date(), "all").get(symbol)
            c = df["close"].loc[pd.Timestamp(s0):t] if df is not None else None
            if c is None or len(c) < 1 or pd.Timestamp(s0) not in c.index:
                return None
            return float(c.iloc[-1] / c.loc[pd.Timestamp(s0)] - 1)
        except Exception:  # noqa: BLE001 - informational only; never fails the run
            return None

    def _finish(self, state: dict, spath: Path, rep: dict, complete: bool) -> dict:
        cfg = self.cfg
        rep["checks"] = [c.as_dict() for c in self.checks.checks]
        if self._veh.enabled:
            for o in rep.get("orders", []):
                o["signal_symbol"] = self._veh.signal_of(o["symbol"])
        if rep.get("status") in ("aborted", "halted"):
            fails = "; ".join(f"{c.name}{'[' + c.symbol + ']' if c.symbol else ''}: {c.detail}"
                              for c in self.checks.checks if c.action in ("abort", "halt"))
            self._alert(state, f"run {rep['status']}: {fails}")
        if "performance" not in rep and rep.get("account"):
            rep["performance"] = {"note": "not computed (run stopped before data checks)"}
        if cfg.execute:
            if complete:
                state["last_completed"] = rep["fill_date"]
            save_state(spath, state)
        else:
            save_state(spath.with_name(spath.stem + ".dry-run.json"), state)
        paths = write_report(rep, cfg.report_dir, dry_run=not cfg.execute)
        rep["report_paths"] = [str(p) for p in paths]
        self._runs_log(rep["status"], f"fill {rep['fill_date']}, {len(rep.get('orders', []))} orders, "
                                      f"reason={rep.get('trade_reason')}")
        return rep


# ====================================================================== CLI
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--slot", default=None, help="paper slot from config/paper_slots.yml (e.g. slot1)")
    p.add_argument("--root", default=".", help="with --slot: paper-reports checkout (state/<slot>, reports/<slot>)")
    p.add_argument("--slots-file", default=None, help="slot config (default config/paper_slots.yml)")
    p.add_argument("--strategy", default=None, help="registered strategy (required without --slot)")
    p.add_argument("--params", default=None, help="JSON dict of strategy params")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--dry-run", action="store_true", default=True, help="(default) plan and report, submit nothing")
    g.add_argument("--execute", action="store_true", help="submit orders to the Alpaca PAPER account")
    p.add_argument("--symbols", default=None, help="comma-separated universe for signal strategies")
    p.add_argument("--universe-size", type=int, default=500)
    p.add_argument("--universe-band", default=None, help="dollar-volume rank band LO-HI (e.g. 501-2000)")
    p.add_argument("--lookback", type=int, default=None, help="sessions of history for signal strategies (320)")
    p.add_argument("--fundamentals", default=None, help="module:function providing fundamentals")
    p.add_argument("--capital-cap", type=float, default=None)
    p.add_argument("--state-dir", default=None, help="default state/paper, or <root>/state/<slot> with --slot")
    p.add_argument("--report-dir", default=None, help="default reports/paper, or <root>/reports/<slot>")
    p.add_argument("--cache-dir", default="data/cache/live")
    p.add_argument("--band", type=float, default=None)
    p.add_argument("--min-notional", type=float, default=25.0)
    p.add_argument("--cash-buffer", type=float, default=0.01)
    p.add_argument("--order-style", default="opg", choices=["opg", "opg_whole", "day"])
    p.add_argument("--max-turnover", type=float, default=None)
    p.add_argument("--max-stock-weight", type=float, default=0.10)
    p.add_argument("--order-policy", default=None, choices=["market", "collar"],
                   help="market or collared limit orders (default: the slot's order_policy, else market)")
    p.add_argument("--collar-pct", type=float, default=None, help="collar width (default: the slot's, else 0.02)")
    p.add_argument("--now", default=None, help="ISO time override (dry-run only, for testing)")
    p.add_argument("--assume-cash-buying-power", action="store_true",
                   help="dry-run only: clip buys to cash as if the account's max_margin_multiplier were 1")
    p.add_argument("--vehicles", default=None,
                   help='dry-run only: JSON signal->traded map overriding the slot map, e.g. {"SPY":"IVV"}')
    p.add_argument("--vehicles-preview", action="store_true",
                   help="dry run that prints the vehicle-mapped plan (signal vs traded symbol, prices, orders)")
    p.add_argument("--phase", default="auto", choices=list(PHASES),
                   help="auto (default: the post-open pass after the open, else the pre-open run) | morning | "
                        "postopen (execution/postopen.py: buy what this morning's budget deferred)")
    p.add_argument("--no-postopen", action="store_true",
                   help="never plan a post-open pass (clipped buys wait for the next run's repair, the old rule)")
    p.add_argument("--live", action="store_true",
                   help="the LIVE account (execution/live_mode.py, GO_LIVE Part F hook 8): refuses before any broker "
                        "call unless every lock in execution/live_locks.py passes")
    return p


def resolve_slot(a: argparse.Namespace, env: dict[str, str] | None = None):
    """Fill strategy/params/symbols/lookback/dirs from the slot config (explicit CLI flags win)."""
    if not a.slot:
        if not a.strategy:
            raise SystemExit("--strategy is required without --slot")
        return None
    from alpha_bot.execution.slots import apply_overrides, load_slots

    slot = apply_overrides(load_slots(a.slots_file).slot(a.slot), env)
    from alpha_bot.execution.slots import DAYLAB_ROLE
    if slot.role == DAYLAB_ROLE:
        raise SystemExit(f"{slot.name} is the day-trade lab; run it with python -m alpha_bot.execution.daylab")
    a.strategy = a.strategy or slot.strategy
    same = a.strategy == slot.strategy
    if a.params is None:
        a.params = json.dumps(slot.params if same else {})
    if a.symbols is None and slot.symbols and same:
        a.symbols = ",".join(slot.symbols)
    if a.lookback is None:
        a.lookback = slot.lookback
    if a.fundamentals is None and slot.fundamentals and same:
        a.fundamentals = slot.fundamentals
    if getattr(a, "universe_band", None) is None and slot.universe_band and same:
        a.universe_band = f"{slot.universe_band[0]}-{slot.universe_band[1]}"
    if a.order_style == "opg" and slot.order_style and same:
        a.order_style = slot.order_style
    a.state_dir = a.state_dir or str(slot.state_dir(a.root))
    a.report_dir = a.report_dir or str(slot.report_dir(a.root))
    return slot


def config_from_args(a: argparse.Namespace, slot=None) -> LiveConfig:
    rcfg = None
    if a.band is not None or a.min_notional != 25.0 or a.cash_buffer != 0.01 or a.order_style != "opg":
        rcfg = RebalanceConfig(min_notional=a.min_notional, cash_buffer=a.cash_buffer, order_style=a.order_style,
                               **({"band": a.band} if a.band is not None else {}))
    now = None
    if a.now:
        if a.execute:
            raise SystemExit("--now is only allowed with --dry-run")
        now = datetime.fromisoformat(a.now)
        now = now if now.tzinfo else now.replace(tzinfo=NY)
    if getattr(a, "assume_cash_buying_power", False) and a.execute:
        raise SystemExit("--assume-cash-buying-power is only allowed with --dry-run")
    vehicles = dict(slot.vehicles) if slot is not None and a.strategy == slot.strategy else {}
    if getattr(a, "vehicles", None) is not None or getattr(a, "vehicles_preview", False):
        if a.execute:
            raise SystemExit("--vehicles / --vehicles-preview are only allowed with --dry-run (the slot file is the "
                             "source of truth for executed runs)")
    if getattr(a, "vehicles", None) is not None:
        from alpha_bot.execution.vehicles import VehicleConfigError, parse_vehicles
        try:
            syms = [x.strip().upper() for x in a.symbols.split(",")] if a.symbols else None
            vehicles = parse_vehicles(json.loads(a.vehicles), "--vehicles", syms)
        except (VehicleConfigError, json.JSONDecodeError) as e:
            raise SystemExit(f"bad --vehicles: {e}") from None
    band = None
    if getattr(a, "universe_band", None):
        lo, hi = (int(x) for x in str(a.universe_band).split("-"))
        if not 1 <= lo <= hi:
            raise SystemExit(f"bad --universe-band {a.universe_band!r}")
        band = (lo, hi)
    same = slot is not None and a.strategy == slot.strategy
    base = slot.policy() if slot is not None else MARKET
    pct = getattr(a, "collar_pct", None)
    policy = OrderPolicy(getattr(a, "order_policy", None) or base.mode,
                         pct if pct is not None else base.collar_pct, base.max_retries)
    return LiveConfig(strategy=a.strategy, params=json.loads(a.params or "{}"), execute=bool(a.execute),
                      order_policy=policy,
                      symbols=[s.strip().upper() for s in a.symbols.split(",")] if a.symbols else None,
                      universe_size=a.universe_size, lookback_sessions=a.lookback or 320,
                      fundamentals=a.fundamentals, capital_cap=a.capital_cap,
                      state_dir=Path(a.state_dir or "state/paper"), report_dir=Path(a.report_dir or "reports/paper"),
                      rebalance=rcfg, now=now, slot=slot.name if slot else None,
                      expected_account=slot.account if slot else None, universe_band=band,
                      light_off_rebalance=bool(same and slot.off_rebalance == "reconcile_only"),
                      cost_log=bool(same and slot.cost_log),
                      assume_cash_buying_power=bool(getattr(a, "assume_cash_buying_power", False)),
                      vehicles=vehicles,
                      phase=getattr(a, "phase", "auto") or "auto",
                      postopen=not getattr(a, "no_postopen", False),
                      safeguards=replace(SafeguardConfig(), max_turnover=a.max_turnover,
                                         max_stock_weight=a.max_stock_weight))


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    if a.live:      # before .env is read: the live path takes only the process environment
        from alpha_bot.execution.live_mode import main_live
        return main_live(a)
    import dotenv

    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    dotenv.load_dotenv()
    slot = resolve_slot(a)
    cfg = config_from_args(a, slot)
    from alpha_bot.config import load_settings
    from alpha_bot.data.live import AlpacaLiveData
    from alpha_bot.execution.alpaca_broker import AlpacaBroker

    if slot is not None:
        from alpha_bot.execution.slots import migrate_legacy, slot_settings

        if cfg.execute:
            for m in migrate_legacy(slot, a.root):
                print(f"[live] {slot.name}: migrated {m}")
        settings = slot_settings(slot)        # only this slot's key env vars; no fallback
    else:
        settings = load_settings()
    broker = AlpacaBroker(settings)
    data = AlpacaLiveData(settings, cache_dir=a.cache_dir, broker=broker)
    t0 = _time.monotonic()
    rep = LiveEngine(cfg, broker, data).run()
    tag = f"{cfg.slot} " if cfg.slot else ""
    print(f"[live] {tag}{cfg.strategy} {rep.get('mode')} status={rep.get('status')} fill={rep.get('fill_date')} "
          f"orders={len(rep.get('orders', []))} in {_time.monotonic() - t0:.0f}s"
          + (f" reason={rep.get('reason')}" if rep.get("reason") else ""))
    for p in rep.get("report_paths", []):
        print(f"[live] report: {p}")
    if a.vehicles_preview:
        from alpha_bot.execution.vehicles import format_preview
        print(format_preview(rep))
    return 1 if rep.get("status") == "error" else 0


if __name__ == "__main__":
    sys.exit(main())
