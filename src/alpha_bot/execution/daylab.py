"""Day-trade labs (paper slots 4 and 7): auction-only overnight trades, measured against the real auctions.

    python -m alpha_bot.execution.daylab run     --slot slot4|slot7 --root <paper-reports> [--execute] [--phase ...]
    python -m alpha_bot.execution.daylab monitor --slot slot4|slot7 --root <paper-reports> [--weekly auto|force|off]

One engine, one workflow job per lab slot (parameterized by ``--slot``). Every lab slot (role ``daylab``) has
its own account, keys, state (state/<slot>/daylab.json) and reports (reports/<slot>/). What differs between
labs is the list of sleeves in config/paper_slots.yml; each sleeve names a **sleeve type** from
`SLEEVE_TYPES` (pluggable: a type says which inputs it needs and maps them to buy-tonight / stay-flat).
Every sleeve type has the same entry, forced by the cron constraints (decide intraday, act only through
the auctions): decide between close − 60 and close − 12 and buy in today's closing auction (CLS, before
Alpaca's 15:50 cutoff). The exit is the type's `exit`: ``next_open`` (sell in the next opening auction,
OPG, before 09:28; every sleeve of the first labs) or ``scheduled_close`` (hold several nights, sell in the
closing auction of a session named at entry; `lot_plan`). Rules that need an entry or exit at any other
time (opening-gap fades, intraday breakouts) can't be expressed as a sleeve type.

**LAB track, not confirmation.** Nothing here passed the research bar (research/topics/results-intraday.md → Intraday
round 2:
nothing graduated; R2I-2 QQQ was the near miss). The lab exists to learn from real paper execution:
how Alpaca paper fills market-on-close (CLS) and market-on-open (OPG) orders compared with the official
auction prices, and what the overnight drift does live. Results are learning data and never promote a
strategy by themselves.

Sleeve types (capital split by fixed fractions of equity, `LabParams.sleeves`):
- **L1 `overnight_after_late_selloff`** (R2I-2, Boyarchenko-Larsen-Whelan 2023) on QQQ and SPY: if the
  return from 15:00 ET to the decision time is at or below the 1/3 quantile of the same-window return
  over the previous 252 sessions (min 60), buy in today's closing auction (CLS), sell in tomorrow's
  opening auction (OPG).
- **L2 `overnight_hold`** (R2I-1) on QQQ: buy every close, sell every open. The baseline: it trades
  every night, so it measures auction fill quality and the overnight drift every day. Slot7 runs it on
  IWM and TLT to compare the overnight drift across asset classes with slot4's QQQ.
- **L3 `overnight_after_down_day`** (slot7, LAB only, never tested in research): if the price at the
  decision time is at least 1.5% below the previous session's official close (`threshold`, per sleeve),
  buy CLS, sell OPG. A daily-horizon cousin of L1 (Boyarchenko-Larsen-Whelan: the overnight return is
  concentrated after sell-offs; Bogousslavsky-Muravyev: closing pressure reverses by the open). The
  previous close is the raw SIP daily close (data/daylab_data.py `auction_bars`); on an ex-dividend day
  the raw return is understated by the dividend (~0.3% for SPY), which the 1.5% threshold tolerates.
- **LAB-TME `tlt_month_end`** (multi-night; research/results/lab_tme_tlt_month_end.md, exploration PASS). Not in
  any slot's config yet: the slot7 swap for `o_tlt` waits for its pre-registration. Buy CLS at T −
  ``hold_sessions`` (3), where T = the month's last session from the Alpaca calendar (`month_info`, the same
  definition as the research's `month_position`; no entry if the calendar doesn't reach the next month). Sell
  CLS at T. The entry order stores ``exit_session`` = T and ``nights``. A T−3 early close is skipped like any
  entry.

Adaptation of R2I-2 to cron lateness (decision text archived in docs/history/done-2026-11.md):
- research: r_late = price before 15:50 ÷ price before 15:00 − 1 (SIP), threshold from the previous
  252 sessions of the same quantity;
- lab: the decision time D = the last completed minute at run time, capped at **close − 16 min (15:44)**
  so the CLS order is in well before Alpaca's 15:50 cutoff. r_late = price before D ÷ price before
  15:00 − 1, and the threshold is recomputed on every run from the previous 252 sessions **at the same
  offset from the close** (D − close), so "bottom third" keeps its meaning whatever time the job starts.
  Half-days are handled the same way relative to their 13:00 close (12:00 → close − k).
- feed: IEX (free real-time) for today *and* the threshold history, so both sides use one feed
  (data/daylab_data.py). The research used SIP; IEX prices of SPY/QQQ track it within cents.
- D is recorded with every decision (``decision.decision_time``, ``window_min``).

Timing (America/New_York; all relative to the Alpaca calendar's open/close of the session):
- **Entries** (afternoon): only when close − 60 ≤ now < close − 12 (15:00–15:48 on a normal day). A
  run before close − 50 (15:10) waits for it (≤ 10 min, execute mode) so the window is ≥ 10 minutes.
  Early-close days are skipped by default (`trade_early_close`): the scheduled run arrives after a 13:00
  close anyway; with it on, the same offsets give 12:00–12:48 and Alpaca's half-day CLS cutoff (12:50).
- **Paper entry venue** (``paper_close_style: day_limit_late``, slots 4/7 since 2026-11-03; default ``cls``): Alpaca
  paper has no real closing auction (its CLS buys expired on 2026-11-02), so a run in the window records the decision
  and sizing as above, and a run in [close − 10, close − 3) (15:50–15:57; the 19:52/20:52 UTC crons, the Mac's
  ``close`` phase) sends each as ONE marketable ``day`` limit (last IEX trade × 1.005) under the CLS leg's client id,
  so a sleeve can never hold a CLS order and a day order at once. A lot bought today is held (plan ``hold``).
- **Exits**: before open − 3 min (09:27) → OPG sells (Alpaca rejects OPG from 09:28). Between 09:27 and
  the open the run waits (≤ 4 min, execute mode) and then sells at market. After the open → market
  ``day`` sells, flagged as late exits (``held_past_open`` alert). A one-night lot is never carried into a
  second night: entries are refused while any one-night lot, or any broker position beyond the multi-night
  lots meant to be held, is still open.
- **Multi-night lots** (per-sleeve lots): a lot with ``exit_session`` E blocks only its own sleeve's entries; it
  is not sold by the OPG/market path nor as a residual while held. On E, any run in [open, close − 12)
  (the 09:45/09:50 post-open run, the 15:20/15:36 afternoon runs) sends one CLS sell (leg ``c<entry mmdd><k>``),
  so a 13:00 early-close E is covered by the post-open run. If E's runs are missed or the CLS sell fails or
  doesn't fill, the lot is "overdue": sold at the next opportunity (market before E's close − 2, else OPG at
  the next open, else market), ``late``, event ``scheduled_exit_missed`` (alert; ``cls_partial_exit`` = info when
  the CLS sell filled in part), and the monitor raises HALT_SAFE ``scheduled_exit_missed``. Concurrent lots
  never borrow: buys are sized against current cash, which excludes the held lot and any proceeds of a CLS
  sell in the same auction. An unreadable state sells every broker position, multi-night lots included.
- **Post-open repair** (``--phase repair``, the 14:45 UTC cron = 09:45 EST): exits only, and only in
  [open, open + 120 min). Alpaca paper fills OPG sells partly at random and cancels the rest ~30 s after the
  open; the rest is sold at market (event ``opg_partial_exit``, info). An OPG sell that EXPIRED with nothing filled
  (paper has no real auction: research/topics/broker-alpaca-live.md, 2026-11-02) is sold at market the same way
  (event ``opg_unfilled_exit``, info); a lot with no OPG sell at all is still ``held_past_open``. A run that
  sells at market and then decides entries re-reads orders and positions first, so a sell that already filled
  doesn't block that day's entries as ``not_flat``. An order intent saved just before a crash mid-submit
  (``planned``) is looked up by client id on the next runs, so it isn't resent.
- Whole shares only (CLS/OPG don't take fractional orders); long-only; Σ fractions ≤ 1 − cash buffer
  and the buys are scaled to the non-marginable buying power, so there is never leverage. The buys are
  budgeted at last price × (1 + ``reserve_buffer`` 4%) against the smallest of cash, non-marginable and the
  broker's order buying power: Alpaca checks a core-session market buy at the ask (older docs: 104% of order
  value), and at ``max_margin_multiplier = 1`` (slot7) an over-reserving CLS leg is rejected.
- **Unreadable state** (truncated/corrupt ``daylab.json``): `run` never crashes. It blocks entries
  (``state_unreadable``), sells whatever the broker holds, works from ``daylab.recovery.json`` and never
  overwrites the bad file; `monitor` writes health with a HALT_SAFE ``state_unreadable`` finding.

Safety (CLAUDE.md §4): reconciliation of broker positions against the lots in the state (mismatch →
no entries this run, alert; exits still sell what the broker actually holds, never more), data checks
(stale or missing bars → that sleeve skips; |r_late| > 10% → skips), deterministic client order ids per
(session, <slot>, sleeve, symbol, side, leg) so re-runs never double-trade, a capital cap, the kill
switch (``ALPHA_BOT_KILL_SWITCH`` / ``state/<slot>/KILL_SWITCH``: no entries; exits continue) and the
monitor's ``HALT_SAFE`` flag (no entries). `--dry-run` is the default and submits nothing.

Measurement (the main output): every filled order is compared with the official auction price of its
session from the daily SIP bar (CLS buy or sell vs the closing-auction price, OPG sell vs the opening print):
``gap_bps`` = (fill − auction) ÷ auction, ``cost_bps`` = the same signed so that positive = worse for
us. Round trips also get the auction-to-auction return. Written to ``reports/<slot>/fill_realism.csv``
and ``trips.csv``; the monitor summarises them in the weekly digest (section "Day-trade lab").
"""
from __future__ import annotations

import argparse
import copy
import csv
import json
import math
import os
import sys
import time as _time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import pandas as pd

from alpha_bot.core.types import OrderRequest, Side
from alpha_bot.execution.base import BrokerError, DuplicateClientOrderId, ExecutionBroker, SessionInfo
from alpha_bot.execution.safeguards import client_order_id
from alpha_bot.execution.state import StateUnreadable, save_state

NY = ZoneInfo("America/New_York")
STATE_VERSION = 1
STATE_NAME = "daylab.json"
PHASES = ("auto", "morning", "afternoon", "repair")
MODEL_COST_BPS = 1.0                 # the research's base auction cost per side (prereg round 2)
MAX_EVENTS = 200
CLOSE_STYLES = ("cls", "day_limit_late")


# ====================================================================== parameters
@dataclass(frozen=True)
class Sleeve:
    name: str
    strategy: str
    symbol: str
    fraction: float
    options: tuple[tuple[str, float], ...] = ()     # per-sleeve parameters of its sleeve type

    def opts(self) -> dict[str, float]:
        """The sleeve type's defaults overridden by this sleeve's options."""
        return dict(SLEEVE_TYPES[self.strategy].defaults) | dict(self.options)


DEFAULT_SLEEVES = (Sleeve("l1_qqq", "overnight_after_late_selloff", "QQQ", 0.30),
                   Sleeve("l1_spy", "overnight_after_late_selloff", "SPY", 0.30),
                   Sleeve("l2_qqq", "overnight_hold", "QQQ", 0.30))


@dataclass(frozen=True)
class LabParams:
    sleeves: tuple[Sleeve, ...] = DEFAULT_SLEEVES
    quantile: float = 1 / 3
    lookback: int = 252                 # sessions for the threshold
    min_periods: int = 60
    from_offset_min: int = 60           # 15:00 = close − 60
    decision_cap_offset_min: int = 16   # latest decision time = close − 16 (15:44)
    submit_cutoff_offset_min: int = 12  # last CLS submission = close − 12 (15:48); Alpaca's cutoff is − 10
    min_window_min: int = 10            # decision ≥ 15:10
    opg_cutoff_offset_min: int = 3      # last OPG submission = open − 3 (09:27); Alpaca rejects from 09:28
    feed: str = "iex"
    capital_cap: float = 100_000.0
    cash_buffer: float = 0.03
    price_buffer: float = 0.005         # size off price × 1.005 (the close can drift up from D)
    # What Alpaca may charge a CLS market buy against buying power: core session = the ask (far side of the
    # NBBO), its older docs 104% of order value. The buys together stay ≤ cash at that price (slot7 runs at
    # max_margin_multiplier 1, where buying power = cash and an over-reserving leg is rejected).
    reserve_buffer: float = 0.04
    repair_window_min: int = 120        # phase "repair" (post-open exit repair) acts in [open, open + 120 min)
    max_abs_late_return: float = 0.10   # implausible → skip
    max_abs_day_return: float = 0.25    # prev close → D beyond ±25% is a data error (or a split) → skip
    max_bar_age_min: int = 5            # the bar used must have ended ≤ 5 min before the time asked
    trade_early_close: bool = False
    # Execution venue of the ENTRY on paper (2026-11-02: Alpaca paper has no real closing auction; it treats a CLS
    # order as a market order at the close, with random partials, and expired 2 of 3 lab CLS buys with nothing filled
    # and the third after 78 of 106: research/topics/broker-alpaca-live.md). "cls" (default; the only style for a
    # live account) = market-on-close as before. "day_limit_late" (paper only) = no CLS order at all: the same
    # decision (capped at close − 16) and the same sizing, sent as ONE marketable `day` limit buy (last trade ×
    # (1 + late_limit_collar)) in [close − late_submit_from, close − late_submit_until) = 15:50–15:57, under the
    # same client order id as the CLS leg would have had. An execution-venue change only: no signal changes.
    paper_close_style: str = "cls"
    late_submit_from_offset_min: int = 10     # day-limit entries from close − 10 (15:50, Alpaca's CLS cutoff)
    late_submit_until_offset_min: int = 3     # ... until close − 3 (15:57): 3 min for paper to fill the rest
    late_limit_collar: float = 0.005          # buy limit = last trade × 1.005 (marketable; never chases further)
    late_wait_max_s: int = 420                # a run that decided at ≥ 15:43 waits for 15:50 (else a later run sends)

    @classmethod
    def from_dict(cls, d: dict | None) -> LabParams:
        d = dict(d or {})
        sl = d.pop("sleeves", None)
        sleeves = DEFAULT_SLEEVES if sl is None else tuple(_sleeve(name, v) for name, v in sl.items())
        known = {f for f in cls.__dataclass_fields__ if f != "sleeves"}
        bad = set(d) - known
        if bad:
            raise ValueError(f"unknown daylab params: {sorted(bad)}")
        p = cls(sleeves=sleeves, **d)
        p.validate()
        return p

    def validate(self) -> None:
        if not self.sleeves:
            raise ValueError("daylab: no sleeves")
        names = [s.name for s in self.sleeves]
        if len(set(names)) != len(names):
            raise ValueError("daylab: duplicate sleeve names")
        for s in self.sleeves:
            if s.strategy not in SLEEVE_TYPES:
                raise ValueError(f"daylab: unknown strategy {s.strategy!r} (known: {STRATEGIES})")
            if not (0 < s.fraction <= 1) or not math.isfinite(s.fraction):
                raise ValueError(f"daylab: sleeve {s.name} fraction must be in (0, 1]")
            bad = {k for k, _ in s.options} - set(SLEEVE_TYPES[s.strategy].defaults)
            if bad:
                raise ValueError(f"daylab: sleeve {s.name}: unknown options {sorted(bad)} for {s.strategy}")
            SLEEVE_TYPES[s.strategy].check(s)
        if sum(s.fraction for s in self.sleeves) > 1 - self.cash_buffer + 1e-12:
            raise ValueError("daylab: sleeve fractions exceed 1 − cash_buffer (no leverage)")
        if not 0 < self.quantile < 1 or self.min_periods < 20 or self.lookback < self.min_periods:
            raise ValueError("daylab: bad threshold parameters")
        if not (self.submit_cutoff_offset_min >= 10 and self.decision_cap_offset_min >= self.submit_cutoff_offset_min
                and self.from_offset_min > self.decision_cap_offset_min + self.min_window_min):
            raise ValueError("daylab: decision/cutoff offsets are inconsistent (CLS cutoff is close − 10)")
        if self.capital_cap <= 0:
            raise ValueError("daylab: capital_cap must be positive")
        if not 0 <= self.reserve_buffer < 0.2 or not 0 < self.repair_window_min <= 300:
            raise ValueError("daylab: reserve_buffer must be in [0, 0.2) and repair_window_min in (0, 300]")
        if self.paper_close_style not in CLOSE_STYLES:
            raise ValueError(f"daylab: paper_close_style must be one of {CLOSE_STYLES}")
        if not (2 <= self.late_submit_until_offset_min < self.late_submit_from_offset_min
                < self.decision_cap_offset_min):
            raise ValueError("daylab: late window must satisfy 2 <= until < from < decision_cap (decide first)")
        if not 0 < self.late_limit_collar <= self.reserve_buffer or not 0 <= self.late_wait_max_s <= 600:
            raise ValueError("daylab: late_limit_collar must be in (0, reserve_buffer], late_wait_max_s in [0, 600]")

    @property
    def late_close(self) -> bool:
        """Entries as late `day` limits instead of CLS (paper only; DayLab also requires a paper broker)."""
        return self.paper_close_style == "day_limit_late"


# ====================================================================== timing (pure)
def _ny(t: datetime) -> datetime:
    return t.astimezone(NY)


def floor_minute(t: datetime) -> datetime:
    return _ny(t).replace(second=0, microsecond=0)


def is_early_close(s: SessionInfo) -> bool:
    return _ny(s.close).time() < time(16, 0)


def entry_window(s: SessionInfo, p: LabParams) -> tuple[datetime, datetime]:
    """[close − 60, close − 12): when a run may decide and submit CLS orders (15:00–15:48). With
    ``paper_close_style: day_limit_late`` the window runs to close − 3 (15:57): a run may still decide (the decision
    time stays capped at close − 16) and send the late day-limit entry (`late_submit_status`)."""
    c = _ny(s.close)
    hi = p.late_submit_until_offset_min if p.late_close else p.submit_cutoff_offset_min
    return c - timedelta(minutes=p.from_offset_min), c - timedelta(minutes=hi)


def late_submit_status(now: datetime, s: SessionInfo, p: LabParams) -> tuple[str, float]:
    """day_limit_late entries: ("ok" | "wait" | "after_cutoff", seconds to wait) for [close − 10, close − 3)."""
    c, now = _ny(s.close), _ny(now)
    lo, hi = c - timedelta(minutes=p.late_submit_from_offset_min), c - timedelta(minutes=p.late_submit_until_offset_min)
    if now >= hi:
        return "after_cutoff", 0.0
    if now < lo:
        return "wait", (lo - now).total_seconds() + 2
    return "ok", 0.0


def late_limit_price(last: float, p: LabParams) -> float:
    """Marketable buy limit inside the collar: last × (1 + collar), rounded DOWN to the tick (cent ≥ $1)."""
    tick = 0.01 if last >= 1 else 0.0001
    return round(math.floor(last * (1 + p.late_limit_collar) / tick + 1e-9) * tick, 4)


def entry_status(now: datetime, s: SessionInfo | None, p: LabParams) -> tuple[str, float]:
    """("ok" | "closed" | "early_close" | "before_window" | "wait" | "after_cutoff", seconds to wait)."""
    if s is None:
        return "closed", 0.0
    if is_early_close(s) and not p.trade_early_close:
        return "early_close", 0.0
    lo, hi = entry_window(s, p)
    now = _ny(now)
    if now < lo:
        return "before_window", 0.0
    if now >= hi:
        return "after_cutoff", 0.0
    earliest = _ny(s.close) - timedelta(minutes=p.from_offset_min - p.min_window_min)
    if now < earliest:
        return "wait", (earliest - now).total_seconds() + 5
    return "ok", 0.0


def decision_time(now: datetime, s: SessionInfo, p: LabParams) -> datetime:
    """The last completed minute at `now`, capped at close − 16 (15:44)."""
    return min(floor_minute(now), _ny(s.close) - timedelta(minutes=p.decision_cap_offset_min))


def exit_mode(now: datetime, s: SessionInfo | None, p: LabParams) -> tuple[str | None, float]:
    """How a sell can be sent now: ("opg" | "wait" | "market" | None, seconds to wait)."""
    if s is None:
        return None, 0.0
    now, o, c = _ny(now), _ny(s.open), _ny(s.close)
    if now < o - timedelta(minutes=p.opg_cutoff_offset_min):
        return "opg", 0.0
    if now < o:
        return "wait", (o - now).total_seconds() + 30
    if now < c - timedelta(minutes=2):
        return "market", 0.0
    return None, 0.0


def repair_status(now: datetime, s: SessionInfo | None, p: LabParams) -> str:
    """Phase "repair" (the ~09:45 ET run): "ok" in [open, open + repair_window_min), else why not."""
    if s is None:
        return "closed"
    now, o = _ny(now), _ny(s.open)
    if now < o:
        return "before_open"
    if now >= o + timedelta(minutes=p.repair_window_min) or now >= _ny(s.close) - timedelta(minutes=2):
        return "outside_window"
    return "ok"


# ====================================================================== signal (pure)
def price_before(bars: pd.DataFrame, t: datetime, not_before: datetime, max_age_min: int
                 ) -> tuple[float, datetime] | None:
    """Close of the last bar that started before `t` (so it ended by `t`), if it started at or after
    `not_before` and ended at most `max_age_min` minutes before `t`."""
    if bars is None or bars.empty:
        return None
    ts = pd.Timestamp(t)
    pos = int(bars.index.searchsorted(ts, side="left")) - 1
    if pos < 0:
        return None
    b = bars.index[pos]
    if b < pd.Timestamp(not_before) or ts - (b + pd.Timedelta(minutes=1)) > pd.Timedelta(minutes=max_age_min):
        return None
    px = float(bars["close"].iloc[pos])
    if not math.isfinite(px) or px <= 0:
        return None
    return px, b.to_pydatetime()


def late_return(bars: pd.DataFrame, s: SessionInfo, to_offset_min: float, p: LabParams) -> dict | None:
    """r = price before (close − to_offset) ÷ price before (close − 60) − 1 for session `s`."""
    c = _ny(s.close)
    t0 = c - timedelta(minutes=p.from_offset_min)
    t1 = c - timedelta(minutes=to_offset_min)
    a = price_before(bars, t0, _ny(s.open), p.max_bar_age_min)
    b = price_before(bars, t1, t0, p.max_bar_age_min)
    if a is None or b is None:
        return None
    return {"p_from": a[0], "p_from_bar": a[1].isoformat(), "p_to": b[0], "p_to_bar": b[1].isoformat(),
            "r": b[0] / a[0] - 1}


def threshold_history(bars: pd.DataFrame, sessions: list[SessionInfo], to_offset_min: float, p: LabParams
                      ) -> pd.Series:
    """r_late of each of `sessions` at the same offset from its close (NaN where data is missing)."""
    out = {}
    for s in sessions:
        lo, hi = pd.Timestamp(_ny(s.open)), pd.Timestamp(_ny(s.close))
        part = bars[(bars.index >= lo) & (bars.index < hi)] if not bars.empty else bars
        r = late_return(part, s, to_offset_min, p)
        out[s.date] = r["r"] if r else float("nan")
    return pd.Series(out, dtype=float)


def selloff_decision(r_today: float | None, history: pd.Series, p: LabParams) -> dict:
    """R2I-2: signal on when r_today ≤ the `quantile` of the previous `lookback` sessions (min `min_periods`)."""
    h = history.dropna().iloc[-p.lookback:]
    out = {"n_history": int(len(h)), "threshold": None, "signal": False}
    if r_today is None or not math.isfinite(r_today):
        return out | {"reason": "no_price"}
    if abs(r_today) > p.max_abs_late_return:
        return out | {"reason": "implausible_move"}
    if len(h) < p.min_periods:
        return out | {"reason": "short_history"}
    thr = float(h.quantile(p.quantile))
    return out | {"threshold": thr, "signal": bool(r_today <= thr),
                  "reason": "sell_off" if r_today <= thr else "no_sell_off"}


def down_day_decision(r_day: float | None, threshold: float, p: LabParams) -> dict:
    """L3: signal on when the move from the previous official close to the decision time ≤ `threshold`."""
    out = {"threshold": threshold, "signal": False, "r_day": r_day}
    if r_day is None or not math.isfinite(r_day):
        return out | {"reason": "no_price"}
    if abs(r_day) > p.max_abs_day_return:
        return out | {"reason": "implausible_move"}
    return out | {"signal": bool(r_day <= threshold), "reason": "down_day" if r_day <= threshold else "no_down_day"}


# ====================================================================== sleeve types (pluggable)
@dataclass(frozen=True)
class SleeveType:
    """One kind of lab sleeve. `needs` names the per-symbol inputs `DayLab.decide` must compute beyond
    today's late window and last price: ``"late_history"`` (the 15:00 → D return of the previous
    `lookback` sessions) and ``"prev_close"`` (the previous session's official close). `signal(info,
    sleeve, params)` maps the symbol's inputs to ``{"signal": bool, "reason": str, ...}``; extra keys go
    into the decision record and the run report. `defaults` are the per-sleeve options the type accepts.
    `blurb` is the plain-English line for the weekly digest. Every type buys in today's closing auction.
    `exit` says how its lot is sold:
    - ``"next_open"`` (default): OPG sell at the next open (one night);
    - ``"scheduled_close"``: held for several nights and sold in the closing auction (CLS) of a session the
      signal names at entry (``exit_session``, ISO date; ``nights`` = sessions held). The entry order stores
      both, so a lot carries its own exit plan (`lot_plan`). Needs ``"calendar"`` (today's position in its
      month, from the Alpaca calendar)."""
    name: str
    needs: frozenset[str]
    signal: Callable[[dict, Sleeve, LabParams], dict]
    blurb: str
    defaults: dict[str, float] = field(default_factory=dict)
    bounds: dict[str, tuple[float, float]] = field(default_factory=dict)   # option → [lo, hi)
    exit: str = "next_open"
    integer_opts: frozenset[str] = frozenset()

    def check(self, s: Sleeve) -> None:
        for k, v in s.opts().items():
            lo, hi = self.bounds.get(k, (-math.inf, math.inf))
            if not (math.isfinite(v) and lo <= v < hi):
                raise ValueError(f"daylab: sleeve {s.name}: {k} must be in [{lo}, {hi})")
            if k in self.integer_opts and v != int(v):
                raise ValueError(f"daylab: sleeve {s.name}: {k} must be a whole number")


def _sig_selloff(info: dict, s: Sleeve, p: LabParams) -> dict:
    sig = {k: info["selloff"][k] for k in ("signal", "reason", "threshold", "n_history")}
    sig["r_late"] = info["late"]["r"] if info["late"] else None
    return sig


def _sig_hold(info: dict, s: Sleeve, p: LabParams) -> dict:
    ok = info["last_price"] is not None
    return {"signal": ok, "reason": "every_night" if ok else "no_price"}


def _sig_down_day(info: dict, s: Sleeve, p: LabParams) -> dict:
    day = info.get("day") or {}
    d = down_day_decision(day.get("r"), s.opts()["threshold"], p)
    return {"signal": d["signal"], "reason": d["reason"], "threshold": d["threshold"], "r_day": d["r_day"],
            "prev_close": day.get("prev_close"), "prev_session": day.get("prev_session")}


def month_info(today: date, calendar: list[date]) -> dict:
    """Today's place in its month from the exchange calendar (published in advance, so no look-ahead):
    ``from_end`` (0 = the month's last session T), ``month_end`` (T, ISO), ``k`` (1-based), ``n`` (sessions
    in the month). All None unless today is a session and the calendar reaches the next month (else T is
    unknown). Same definition as the research's `strategies.intraday.month_position`."""
    out: dict[str, Any] = {"from_end": None, "month_end": None, "k": None, "n": None}
    ds = sorted(set(calendar))
    ym = (today.year, today.month)
    same = [d for d in ds if (d.year, d.month) == ym]
    if today not in same or not any((d.year, d.month) > ym for d in ds):
        return out
    k = same.index(today) + 1
    return {"from_end": len(same) - k, "month_end": str(same[-1]), "k": k, "n": len(same)}


def _sig_month_end(info: dict, s: Sleeve, p: LabParams) -> dict:
    """LAB-TME: buy at the close of T − hold_sessions, sell at the close of T (the month's last session)."""
    k = int(s.opts()["hold_sessions"])
    m = info.get("month") or {}
    fe = m.get("from_end")
    out = {"signal": False, "from_end": fe, "month_end": m.get("month_end")}
    if fe is None:
        return out | {"reason": "calendar_short"}
    if fe != k:
        return out | {"reason": f"not_entry_day (T-{fe})"}
    if info["last_price"] is None:
        return out | {"reason": "no_price"}
    return out | {"signal": True, "reason": "month_end_entry", "exit_session": m["month_end"], "nights": k}


SLEEVE_TYPES: dict[str, SleeveType] = {t.name: t for t in (
    SleeveType("overnight_after_late_selloff", frozenset({"late_history"}), _sig_selloff,
               "buys only after a late-afternoon sell-off (the idea that came closest in our research)"),
    SleeveType("overnight_hold", frozenset(), _sig_hold,
               "buys every night: a baseline that measures fill quality and the overnight move every day"),
    SleeveType("overnight_after_down_day", frozenset({"prev_close"}), _sig_down_day,
               "buys only after a big down day (well below yesterday's close), betting on a bounce by the next "
               "open", defaults={"threshold": -0.015}, bounds={"threshold": (-0.10, 0.0)}),
    SleeveType("tlt_month_end", frozenset({"calendar"}), _sig_month_end,
               "buys a few sessions before the month's last trading day and sells in that day's closing auction "
               "(bond index funds buy long Treasuries at month-end)", defaults={"hold_sessions": 3.0},
               bounds={"hold_sessions": (1.0, 6.0)}, exit="scheduled_close",
               integer_opts=frozenset({"hold_sessions"})),
)}
STRATEGIES = tuple(SLEEVE_TYPES)


def _sleeve(name: str, v: dict) -> Sleeve:
    v = dict(v)
    try:
        strat, sym, frac = str(v.pop("strategy")), str(v.pop("symbol")).upper(), float(v.pop("fraction"))
    except KeyError as e:
        raise ValueError(f"daylab: sleeve {name} is missing {e}") from None
    return Sleeve(name, strat, sym, frac, tuple(sorted((k, float(x)) for k, x in v.items())))


# ====================================================================== state
def new_lab_state(params: dict) -> dict[str, Any]:
    return {"version": STATE_VERSION, "strategy": "daylab", "params": params, "start": None, "orders": [],
            "sessions": {}, "equity_log": {}, "events": [], "runs": 0}


RECOVERY_NAME = "daylab.recovery.json"   # the scratch state used while daylab.json is unreadable


def load_lab_state(path: Path, params: dict) -> dict[str, Any]:
    if not path.exists():
        return new_lab_state(params)
    try:
        s = json.loads(path.read_text())
    except (OSError, UnicodeDecodeError, ValueError) as e:
        raise StateUnreadable(f"{path.name}: {type(e).__name__}: {e}") from e
    v = s.get("version") if isinstance(s, dict) else None
    if isinstance(v, int) and not isinstance(v, bool) and v > STATE_VERSION:   # a newer release wrote it
        raise StateUnreadable(f"{path.name}: schema version {v} is newer than this code's {STATE_VERSION} (written "
                              "by a newer release; rollback?)")
    if not isinstance(s, dict) or s.get("version") != STATE_VERSION or s.get("strategy") != "daylab" \
            or not isinstance(s.get("orders"), list) or not isinstance(s.get("sessions"), dict):
        v = s.get("version") if isinstance(s, dict) else type(s).__name__
        raise StateUnreadable(f"{path.name}: not a day-trade lab state (version {v})")
    return s


def lots(state: dict) -> list[dict]:
    """Filled entries with what's left of them (entry filled qty − filled exits of that lot)."""
    out = []
    for e in state["orders"]:
        if e["kind"] != "entry" or not e.get("filled_qty"):
            continue
        sold = sum(x.get("filled_qty") or 0.0 for x in state["orders"]
                   if x["kind"] == "exit" and x.get("lot") == e["cid"])
        out.append({"entry": e, "remaining": max(float(e["filled_qty"]) - sold, 0.0)})
    return out


def open_lots(state: dict) -> list[dict]:
    return [x for x in lots(state) if x["remaining"] > 1e-9]


def lot_plan(entry: dict, session: SessionInfo, now: datetime, p: LabParams) -> str:
    """How an open lot is sold in `session` at `now`. A lot without ``exit_session`` is a one-night lot:
    ``"next_open"`` (OPG at the next open, else at market; unchanged since the first lab). A multi-night lot
    (``exit_session`` = E) is ``"hold"`` before E and on E before the open, ``"cls"`` on E in [open, close − 12)
    (a CLS sell, before the cutoff; the post-open runs make this work on a 13:00 early close too), and
    ``"overdue"`` after that: its closing auction was missed, so it is sold at the next opportunity (OPG
    before 09:27, else at market) with an alert."""
    e = entry.get("exit_session")
    if not e:
        # bought in THIS session: held tonight. A paper late day-limit entry (paper_close_style day_limit_late)
        # fills at ~15:52, before the session ends, so a later run the same afternoon (a retry, the Mac's 15:53
        # fallback) must neither sell it at market nor count it as "not flat" (a CLS lot only exists after 16:00)
        if entry.get("session") == str(session.date):
            return "hold"
        return "next_open"
    exit_day, now = date.fromisoformat(e), _ny(now)
    if session.date < exit_day:
        return "hold"
    if session.date == exit_day:
        if now < _ny(session.open):
            return "hold"
        if now < _ny(session.close) - timedelta(minutes=p.submit_cutoff_offset_min):
            return "cls"
    return "overdue"


def carried(state: dict, session: SessionInfo, now: datetime, p: LabParams) -> dict[str, float]:
    """symbol → qty of multi-night lots that are meant to be held now (plan "hold" or "cls")."""
    out: dict[str, float] = {}
    for x in open_lots(state):
        if lot_plan(x["entry"], session, now, p) in ("hold", "cls"):
            out[x["entry"]["symbol"]] = out.get(x["entry"]["symbol"], 0.0) + x["remaining"]
    return out


def scheduled_exit_missed(entry: dict, today: SessionInfo, now: datetime) -> bool:
    """A multi-night lot still open after the close of its exit session (the monitor's check)."""
    e = entry.get("exit_session")
    if not e:
        return False
    d = date.fromisoformat(e)
    return today.date > d or (today.date == d and _ny(now) >= _ny(today.close))


def expected_positions(state: dict) -> dict[str, float]:
    exp: dict[str, float] = {}
    for o in state["orders"]:
        q = float(o.get("filled_qty") or 0.0)
        if q:
            exp[o["symbol"]] = exp.get(o["symbol"], 0.0) + (q if o["side"] == "buy" else -q)
    return {s: q for s, q in exp.items() if abs(q) > 1e-9}


def active(o: dict) -> bool:
    """Submitted and not terminal at the broker (still could fill)."""
    from alpha_bot.execution.base import TERMINAL_STATUSES

    return bool(o.get("submitted")) and o.get("status") not in TERMINAL_STATUSES and o.get("status") != "not_found"


def cost_bps(side: str, fill: float, ref: float) -> float:
    """Positive = worse for us than `ref` (paid more on a buy, got less on a sell)."""
    g = (fill / ref - 1) * 1e4
    return g if side == "buy" else -g


# ====================================================================== engine
class DayLab:
    def __init__(self, params: LabParams, broker: ExecutionBroker, data, *, state_dir: Path, report_dir: Path,
                 slot: str = "slot4", execute: bool = False, now: datetime | None = None,
                 ignore_account_positions: bool = False, log=print, sleep=_time.sleep,
                 raw_params: dict | None = None, expected_account: str | None = None) -> None:
        if not getattr(broker, "paper", False):
            raise RuntimeError("the day-trade lab runs on paper accounts only")
        if ignore_account_positions and execute:
            raise ValueError("ignore_account_positions (validation with another slot's keys) is dry-run only")
        self.p, self.broker, self.data = params, broker, data
        self.state_dir, self.report_dir = Path(state_dir), Path(report_dir)
        self.slot, self.execute, self._now = slot, execute, now
        self.ignore_positions = ignore_account_positions
        self.log, self.sleep = log, sleep
        self.raw_params = raw_params or {}
        self.expected_account = expected_account
        self.state_unreadable = False
        self.calendar: list[date] = []

    # ------------------------------------------------------------ plumbing
    @property
    def state_path(self) -> Path:
        return self.state_dir / STATE_NAME

    @property
    def save_path(self) -> Path:
        """Where execute runs write the state: never over an unreadable daylab.json (the evidence)."""
        return self.state_dir / RECOVERY_NAME if self.state_unreadable else self.state_path

    def _load(self, rep: dict) -> dict:
        """The lab state; if daylab.json is unreadable, the recovery scratch state (never overwriting the bad
        file: a maintenance agent restores it from git history). In that mode entries are blocked and exits
        sell what the broker actually holds (every position is a residual)."""
        try:
            self.state_unreadable = False
            return load_lab_state(self.state_path, self.raw_params)
        except StateUnreadable as e:
            self.state_unreadable = True
            rep["state_unreadable"] = str(e)[:300]
        try:
            state = load_lab_state(self.state_dir / RECOVERY_NAME, self.raw_params)
        except StateUnreadable:
            state = new_lab_state(self.raw_params)
        state["recovery"] = True
        self._event(state, rep, "state_unreadable", f"{rep['state_unreadable']}; entries blocked, broker positions "
                    f"are sold; working from {RECOVERY_NAME}", "alert")
        return state

    def now(self) -> datetime:
        if self._now is not None:
            return _ny(self._now)
        return _ny(self.broker.get_clock().timestamp)

    def _event(self, state: dict, rep: dict, kind: str, msg: str, level: str = "info") -> None:
        ev = {"at": self.now().isoformat(timespec="seconds"), "kind": kind, "level": level, "msg": msg}
        rep.setdefault("events", []).append(ev)
        state["events"] = (state.get("events", []) + [ev])[-MAX_EVENTS:]
        self.log(f"[daylab] {level.upper()} {kind}: {msg}")

    def _sessions(self, today: date) -> tuple[SessionInfo | None, list[SessionInfo]]:
        # 14 days ahead: from T−5 at the latest the next month's first session is in view (month_info)
        cal = self.broker.get_calendar(today - timedelta(days=400), today + timedelta(days=14))
        self.calendar = [s.date for s in cal]
        cur = next((s for s in cal if s.date == today), None)
        past = [s for s in cal if s.date < today]
        return cur, past

    def _positions(self) -> dict[str, float]:
        if self.ignore_positions:
            return {}
        return {s: float(p.qty) for s, p in self.broker.get_positions().items() if abs(p.qty) > 1e-9}

    def _flags(self) -> list[str]:
        from alpha_bot.execution.live import kill_switch
        from alpha_bot.monitor.flags import read_hold

        out = []
        k = kill_switch(self.state_dir)
        if k:
            out.append(f"kill_switch:{k}")
        h = read_hold(self.state_dir)
        if h:
            out.append(f"hold:{h['tier']}")
        return out

    # ------------------------------------------------------------ orders
    def refresh_orders(self, state: dict) -> None:
        recent = str(self.now().date() - timedelta(days=7))
        for o in state["orders"]:
            # a failed or unfound submission of the last week is re-checked too: it may have landed after all
            # (as is an intent saved just before a crash mid-submit: status "planned", never marked submitted)
            retry = o.get("status") in ("error", "not_found", "planned") and o.get("session", "") >= recent
            if not (active(o) or retry):
                continue
            info = self.broker.get_order_by_client_id(o["cid"])
            if info is None:
                if not retry:
                    o["status"] = "not_found"
                continue
            if retry:
                o["submitted"] = True
            o.update(order_id=info.id, status=info.status, filled_qty=float(info.filled_qty or 0.0),
                     fill_px=info.filled_avg_price,
                     filled_at=info.filled_at.isoformat() if info.filled_at else o.get("filled_at"))

    def _submit(self, state: dict, rep: dict, rec: dict) -> None:
        """Record the intent first, then submit (idempotent by client id)."""
        state["orders"].append(rec)
        rep.setdefault("orders", []).append(rec)
        if not self.execute:
            rec["status"] = "dry_run"
            return
        save_state(self.save_path, state)           # intent survives a crash mid-submit
        existing = self.broker.get_order_by_client_id(rec["cid"])
        try:
            oid = existing.id if existing is not None else self.broker.submit_order(OrderRequest(
                rec["symbol"], rec["qty"], Side(rec["side"]), rec["tif"], rec["cid"],
                order_type=rec.get("order_type", "market"), limit_price=rec.get("limit_price")))
            rec.update(submitted=True, order_id=oid, status="accepted",
                       submitted_at=self.now().isoformat(timespec="seconds"))
        except DuplicateClientOrderId:
            rec.update(submitted=True, status="accepted")
        except (BrokerError, ValueError) as e:
            # it may have landed despite the error (timeout after the POST): look before calling it failed,
            # or the next run sends a second exit for the same lot under a new leg id (audit 2026-11)
            info = self._lookup(rec["cid"]) if isinstance(e, BrokerError) else None
            if info is not None:
                rec.update(submitted=True, order_id=info.id, status=info.status,
                           submitted_at=self.now().isoformat(timespec="seconds"))
                self._event(state, rep, "submit_confirmed", f"{rec['cid']}: landed despite {e}")
                return
            rec.update(submitted=False, status="error", error=str(e)[:300])
            self._event(state, rep, "submit_failed", f"{rec['cid']}: {e}", "alert")

    def _lookup(self, cid: str):
        try:
            return self.broker.get_order_by_client_id(cid)
        except BrokerError:
            return None

    def _order(self, kind: str, sleeve: str, symbol: str, side: str, tif: str, qty: float, session: date,
               leg: str, **extra) -> dict:
        cid = client_order_id(session, f"daylab_{sleeve}", symbol, side, leg, self.slot)
        return {"cid": cid, "kind": kind, "sleeve": sleeve, "symbol": symbol, "side": side, "tif": tif,
                "qty": float(qty), "session": str(session), "submitted": False, "status": "planned",
                "filled_qty": 0.0, "fill_px": None, "filled_at": None, **extra}

    # ------------------------------------------------------------ reconciliation
    def reconcile(self, state: dict, rep: dict, positions: dict[str, float]) -> bool:
        exp = expected_positions(state)
        bad = {s: (exp.get(s, 0.0), positions.get(s, 0.0)) for s in set(exp) | set(positions)
               if abs(exp.get(s, 0.0) - positions.get(s, 0.0)) > 1e-6}
        rep["reconciliation"] = {"expected": exp, "broker": positions, "mismatch": {s: list(v) for s, v in bad.items()}}
        if bad:
            self._event(state, rep, "reconcile_mismatch",
                        "; ".join(f"{s}: expected {e:g}, broker {a:g}" for s, (e, a) in sorted(bad.items())), "alert")
        return not bad

    def _reconcile(self, state: dict, rep: dict, positions: dict[str, float]) -> bool:
        if self.state_unreadable:            # no lots to compare with: nothing reconciles, entries are blocked
            rep["reconciliation"] = {"skipped": "state_unreadable", "broker": positions}
            return False
        return self.reconcile(state, rep, positions)

    # ------------------------------------------------------------ exits
    def exits(self, state: dict, rep: dict, session: SessionInfo, positions: dict[str, float]) -> None:
        now = self.now()
        ol = open_lots(state)
        held = {s: q for s, q in positions.items() if q > 1e-9}
        if not ol and not held:
            return
        plan = {x["entry"]["cid"]: lot_plan(x["entry"], session, now, self.p) for x in ol}
        # multi-night lots meant to be held (or sold in today's closing auction) are explained positions: not
        # sold as residuals, and they don't trigger the OPG/market path below (no lot of the first labs has a plan)
        keep: dict[str, float] = {}
        kept = {cid for cid, v in plan.items() if v in ("hold", "cls")}
        for x in ol:
            if x["entry"]["cid"] in kept:
                keep[x["entry"]["symbol"]] = keep.get(x["entry"]["symbol"], 0.0) + x["remaining"]
        self._cls_exits(state, rep, session, [x for x in ol if plan[x["entry"]["cid"]] == "cls"], positions)
        if keep:
            held = {s: q - keep.get(s, 0.0) for s, q in held.items() if q - keep.get(s, 0.0) > 1e-9}
            ol = [x for x in ol if plan[x["entry"]["cid"]] in ("next_open", "overdue")]
            if not ol and not held:
                return
        mode, wait = exit_mode(now, session, self.p)
        if mode == "wait" and self.execute and wait <= 240:
            self.log(f"[daylab] {wait:.0f}s to the open: waiting, then selling at market")
            self.sleep(wait)
            now = self.now()
            mode, _ = exit_mode(now, session, self.p)
        if mode not in ("opg", "market"):
            rep["exit_status"] = f"cannot_sell_now ({mode or 'market closed'})"
            return
        tif = "opg" if mode == "opg" else "day"
        overdue = [x for x in ol if plan[x["entry"]["cid"]] == "overdue"]
        stale = [x for x in ol if date.fromisoformat(x["entry"]["session"]) < session.date and mode == "market"
                 and x not in overdue]
        # a lot whose OPG sell of this session filled only in part (Alpaca paper's random partial; the rest is
        # canceled ~30 s after the open) is routine: repaired at market, logged as info, not a missed morning
        partial = [x for x in stale if any(o["kind"] == "exit" and o.get("lot") == x["entry"]["cid"]
                                           and o["tif"] == "opg" and o["session"] == str(session.date)
                                           and (o.get("filled_qty") or 0) > 0 and not active(o)
                                           for o in state["orders"])]
        # ... or whose OPG sell of this session EXPIRED / was canceled with nothing filled: Alpaca paper has no real
        # opening auction (research/topics/broker-alpaca-live.md, 2026-11-02: most OPG limit orders expired
        # unfilled). The sell was sent in time, so it is routine too: sold at market now, logged as info
        unfilled = [x for x in stale if x not in partial and any(
            o["kind"] == "exit" and o.get("lot") == x["entry"]["cid"] and o["tif"] == "opg"
            and o["session"] == str(session.date) and o.get("submitted") and not (o.get("filled_qty") or 0)
            and o.get("status") in ("expired", "canceled") for o in state["orders"])]
        missed = [x for x in stale if x not in partial and x not in unfilled]
        if partial:
            self._event(state, rep, "opg_partial_exit",
                        f"{len(partial)} lot(s) partly filled in the opening auction of {session.date}; "
                        "selling the rest at market")
        if unfilled:
            self._event(state, rep, "opg_unfilled_exit",
                        f"{len(unfilled)} lot(s) whose OPG sell of {session.date} expired unfilled (paper has no "
                        "real auction); selling at market")
        if missed:
            self._event(state, rep, "held_past_open",
                        f"{len(missed)} lot(s) still open after the open of {session.date}; selling at market",
                        "alert")
        self._overdue_events(state, rep, overdue, tif)
        # available = broker qty (minus multi-night lots kept) − qty of sells already working
        working = {}
        for o in state["orders"]:
            if o["side"] == "sell" and active(o) and o.get("lot") not in kept:   # kept lots are out of `held`
                working[o["symbol"]] = working.get(o["symbol"], 0.0) + o["qty"] - (o.get("filled_qty") or 0.0)
        avail = {s: max(q - working.get(s, 0.0), 0.0) for s, q in held.items()}
        n_prev = {}
        for o in state["orders"]:
            if o["kind"] == "exit" and o["session"] == str(session.date):
                n_prev[o.get("lot")] = n_prev.get(o.get("lot"), 0) + 1
        for x in ol:
            e = x["entry"]
            if any(o["kind"] == "exit" and o.get("lot") == e["cid"] and active(o) for o in state["orders"]):
                continue
            q = min(x["remaining"], avail.get(e["symbol"], 0.0))
            if tif == "opg":
                q = math.floor(q + 1e-9)
            if q <= 0:
                if x["remaining"] > 0 and avail.get(e["symbol"], 0.0) <= 0:
                    self._event(state, rep, "lot_not_at_broker",
                                f"{e['cid']}: {x['remaining']:g} {e['symbol']} expected but not held", "alert")
                continue
            avail[e["symbol"]] -= q
            k = n_prev.get(e["cid"], 0) + 1
            leg = f"{'o' if tif == 'opg' else 'm'}{date.fromisoformat(e['session']):%m%d}{k}"
            self._submit(state, rep, self._order("exit", e["sleeve"], e["symbol"], "sell", tif, q, session.date, leg,
                                                 lot=e["cid"], late=mode == "market" or x in overdue))
        # never hold past the open: anything the lots don't explain is sold too (the account is lab-only)
        for s, q in sorted(avail.items()):
            if q <= 1e-9:
                continue
            if any(o["kind"] == "entry" and o["symbol"] == s and active(o) for o in state["orders"]):
                continue
            qq = math.floor(q + 1e-9) if tif == "opg" else q
            if qq <= 0:
                continue
            k = sum(1 for o in state["orders"] if o["kind"] == "exit" and o["sleeve"] == "residual"
                    and o["symbol"] == s and o["session"] == str(session.date)) + 1
            self._event(state, rep, "residual_position", f"{qq:g} {s} not explained by any lot; selling", "alert")
            self._submit(state, rep, self._order("exit", "residual", s, "sell", tif, qq, session.date,
                                                 f"{'o' if tif == 'opg' else 'm'}r{k}", lot=None,
                                                 late=mode == "market"))

    def _cls_exits(self, state: dict, rep: dict, session: SessionInfo, due: list[dict],
                   positions: dict[str, float]) -> None:
        """Multi-night lots whose exit session is today: one CLS sell each, before the CLS cutoff (whole shares,
        never more than the broker holds net of sells already working). A failed submission is retried by the
        next run under a new leg; a missed or unfilled one becomes "overdue" (`lot_plan`)."""
        if not due:
            return
        working: dict[str, float] = {}
        n_prev: dict[str, int] = {}
        for o in state["orders"]:
            if o["side"] == "sell" and active(o):
                working[o["symbol"]] = working.get(o["symbol"], 0.0) + o["qty"] - (o.get("filled_qty") or 0.0)
            if o["kind"] == "exit" and o["session"] == str(session.date) and o["tif"] == "cls":
                n_prev[o.get("lot")] = n_prev.get(o.get("lot"), 0) + 1
        avail = {s: max(q - working.get(s, 0.0), 0.0) for s, q in positions.items() if q > 1e-9}
        sent = []
        for x in due:
            e = x["entry"]
            if any(o["kind"] == "exit" and o.get("lot") == e["cid"] and active(o) for o in state["orders"]):
                continue                                     # its CLS sell is working
            q = math.floor(min(x["remaining"], avail.get(e["symbol"], 0.0)) + 1e-9)
            if q <= 0:
                self._event(state, rep, "lot_not_at_broker",
                            f"{e['cid']}: {x['remaining']:g} {e['symbol']} expected but not held", "alert")
                continue
            avail[e["symbol"]] -= q
            leg = f"c{date.fromisoformat(e['session']):%m%d}{n_prev.get(e['cid'], 0) + 1}"
            self._submit(state, rep, self._order("exit", e["sleeve"], e["symbol"], "sell", "cls", q, session.date,
                                                 leg, lot=e["cid"], late=False, exit_plan="scheduled_close"))
            sent.append(f"{q:g} {e['symbol']} ({e['sleeve']})")
        if sent:
            rep["cls_exits"] = sent

    def _overdue_events(self, state: dict, rep: dict, overdue: list[dict], tif: str) -> None:
        """Multi-night lots past their closing-auction exit: info if that CLS sell filled in part (the rest is
        sold now), else an alert (the exit runs were missed, or the sell failed or got nothing)."""
        if not overdue:
            return
        part, miss = [], []
        for x in overdue:
            e = x["entry"]
            got = any(o["kind"] == "exit" and o.get("lot") == e["cid"] and o["tif"] == "cls"
                      and o["session"] == e["exit_session"] and (o.get("filled_qty") or 0) > 0 and not active(o)
                      for o in state["orders"])
            (part if got else miss).append(f"{e['sleeve']} {e['symbol']} (exit {e['exit_session']})")
        how = "in the opening auction" if tif == "opg" else "at market"
        if part:
            self._event(state, rep, "cls_partial_exit",
                        f"{'; '.join(part)}: partly filled in its closing auction; selling the rest {how}")
        if miss:
            self._event(state, rep, "scheduled_exit_missed",
                        f"{'; '.join(miss)}: still open after its closing-auction exit; selling {how}", "alert")

    # ------------------------------------------------------------ entries
    def decide(self, session: SessionInfo, past: list[SessionInfo], now: datetime) -> dict:
        d = decision_time(now, session, self.p)
        to_off = (_ny(session.close) - d).total_seconds() / 60
        hist_sessions = past[-(self.p.lookback + 10):]
        out = {"session": str(session.date), "decided_at": now.isoformat(timespec="seconds"),
               "decision_time": d.isoformat(timespec="minutes"),
               "window_min": round(self.p.from_offset_min - to_off, 1), "to_offset_min": to_off,
               "feed": self.p.feed, "symbols": {}}
        minutes = self.p.from_offset_min + 15
        needs: dict[str, set[str]] = {}
        for s in self.p.sleeves:
            needs.setdefault(s.symbol, set()).update(SLEEVE_TYPES[s.strategy].needs)
        prev = past[-1] if past else None
        closes: dict[str, pd.DataFrame] = {}
        want_close = sorted(sym for sym, n in needs.items() if "prev_close" in n)
        if want_close and prev is not None:
            closes = self.data.auction_bars(want_close, prev.date, prev.date)
        for sym in sorted(needs):
            bars_today = self.data.window_bars(sym, [session], minutes, d, self.p.feed)
            r = late_return(bars_today, session, to_off, self.p)
            info: dict[str, Any] = {"late": r, "last_price": r["p_to"] if r else None}
            if "late_history" in needs[sym]:
                hb = self.data.window_bars(sym, hist_sessions, minutes, d, self.p.feed)
                h = threshold_history(hb, hist_sessions, to_off, self.p)
                info["selloff"] = selloff_decision(r["r"] if r else None, h, self.p)
            if "prev_close" in needs[sym]:
                info["day"] = _prev_close_move(closes.get(sym), prev, info["last_price"])
            if "calendar" in needs[sym]:
                info["month"] = month_info(session.date, self.calendar or [x.date for x in past] + [session.date])
            out["symbols"][sym] = info
        sleeves = {}
        for s in self.p.sleeves:
            sig = SLEEVE_TYPES[s.strategy].signal(out["symbols"][s.symbol], s, self.p)
            sleeves[s.name] = {"strategy": s.strategy, "symbol": s.symbol, "fraction": s.fraction, **sig}
        out["sleeves"] = sleeves
        return out

    def size(self, decision: dict, equity: float, cash: float, buying_power: float,
             order_buying_power: float | None = None) -> dict[str, int]:
        """Whole shares per signalled sleeve: fraction × min(equity, cap) at price × (1 + price_buffer), then
        scaled down so the buys, valued as the broker may reserve them (price × (1 + reserve_buffer)), fit in
        (1 − cash_buffer) × the smallest of cash, non-marginable buying power and the broker's own order
        buying power (= cash − open buys' reservations at max_margin_multiplier 1). Never margin."""
        base = min(equity, self.p.capital_cap)
        qty = {}
        for name, s in decision["sleeves"].items():
            px = decision["symbols"][s["symbol"]]["last_price"]
            if not s["signal"] or not px:
                continue
            q = math.floor(s["fraction"] * base / (px * (1 + self.p.price_buffer)))
            if q >= 1:
                qty[name] = q
        cost = sum(q * decision["symbols"][decision["sleeves"][n]["symbol"]]["last_price"] * (1 + self.p.reserve_buffer)
                   for n, q in qty.items())
        caps = [cash, buying_power] + ([order_buying_power] if order_buying_power is not None else [])
        room = max(min(caps), 0.0) * (1 - self.p.cash_buffer)
        if cost > room > 0:
            k = room / cost
            qty = {n: math.floor(q * k) for n, q in qty.items()}
        elif room <= 0:
            qty = {}
        return {n: q for n, q in qty.items() if q >= 1}

    def entries(self, state: dict, rep: dict, session: SessionInfo, past: list[SessionInfo],
                positions: dict[str, float], reconciled: bool) -> None:
        now = self.now()
        st, wait = entry_status(now, session, self.p)
        if st == "wait" and self.execute and wait <= 600:
            self.log(f"[daylab] waiting {wait:.0f}s for a ≥ {self.p.min_window_min}-minute window")
            self.sleep(wait)
            now = self.now()
            st, _ = entry_status(now, session, self.p)
        rep["entry_status"] = st
        if st != "ok":
            return
        sess = state["sessions"].setdefault(str(session.date), {})
        blockers = self._flags()
        if self.state_unreadable:
            blockers.append("state_unreadable")
        elif not reconciled:
            blockers.append("reconciliation")
        # flat = no one-night lot left over and nothing at the broker beyond the multi-night lots meant to be held
        # (those block only their own sleeve, below; with no multi-night lot this is "no lot, no position")
        keep = carried(state, session, now, self.p)
        if any(lot_plan(x["entry"], session, now, self.p) not in ("hold", "cls") for x in open_lots(state)) \
                or any(q - keep.get(s, 0.0) > 1e-9 for s, q in positions.items()):
            blockers.append("not_flat")
        if blockers:
            rep["entry_status"] = "blocked: " + ", ".join(blockers)
            sess.setdefault("blocked", sorted(set(blockers)))
            self._event(state, rep, "entries_blocked", ", ".join(blockers), "alert"
                        if {"not_flat", "reconciliation", "state_unreadable"} & set(blockers) else "info")
            return
        if "decision" not in sess:
            sess["decision"] = self.decide(session, past, now)
            a = self.broker.get_account()
            obp = getattr(a, "order_buying_power", None)
            sess["sizing"] = {"equity": a.equity, "cash": a.cash, "buying_power": a.buying_power,
                              "order_buying_power": obp, "reserve_buffer": self.p.reserve_buffer,
                              "qty": self.size(sess["decision"], a.equity, a.cash, a.buying_power, obp)}
        dec = sess["decision"]
        rep["decision"] = dec
        sess.setdefault("close_style", self.p.paper_close_style)    # the gate (ops/precheck.py) reads this
        assets = self.broker.get_assets(sorted({s.symbol for s in self.p.sleeves}))
        # a lot bought earlier (multi-night) blocks its sleeve; one bought today is this session's own entry
        holding = {x["entry"]["sleeve"] for x in open_lots(state) if x["entry"]["session"] != str(session.date)}
        todo: list[dict] = []
        for s in self.p.sleeves:
            q = sess["sizing"]["qty"].get(s.name)
            if not q:
                continue
            if s.name in holding:                     # a multi-night lot of this sleeve is still open
                self._event(state, rep, "sleeve_holding", f"{s.name} still holds a lot; no new entry")
                continue
            a = assets.get(s.symbol)
            if a is None or not a.tradable:
                self._event(state, rep, "not_tradable", f"{s.symbol} not tradable; {s.name} skipped", "alert")
                continue
            plan = {}
            if SLEEVE_TYPES[s.strategy].exit == "scheduled_close":
                sig = dec["sleeves"][s.name]
                if not sig.get("exit_session"):
                    self._event(state, rep, "no_exit_plan", f"{s.name}: signal without an exit session", "alert")
                    continue
                plan = {"exit_session": sig["exit_session"], "nights": sig.get("nights")}
            # ONE entry per (session, sleeve) whatever the venue: the leg is "cls" for the CLS buy and for the paper
            # late day-limit alike, so both would carry the SAME client order id. A second order for a sleeve is
            # therefore impossible: the state skips a sent id, _submit adopts an existing one, Alpaca refuses a
            # duplicate id (tests/test_daylab_close_style.py)
            o = self._order("entry", s.name, s.symbol, "buy", "day" if self.p.late_close else "cls", q,
                            session.date, "cls", ref_price=dec["symbols"][s.symbol]["last_price"],
                            decision_time=dec["decision_time"], close_style=self.p.paper_close_style, **plan)
            if any(x["cid"] == o["cid"] and (x.get("submitted") or not self.execute) for x in state["orders"]):
                continue                              # already sent (idempotent re-run), in either venue
            todo.append(o)
        if not todo:
            return
        if self.p.late_close:
            self._late_entries(state, rep, session, todo)
            return
        for o in todo:
            # the window was checked before the decision; a slow data fetch (cold cache) or a run that started at
            # 15:47 can cross close − 12 by now, and Alpaca rejects CLS from close − 10: don't send it late
            if entry_status(self.now(), session, self.p)[0] != "ok":
                rep["entry_status"] = "after_cutoff_before_submit"
                self._event(state, rep, "entry_cutoff_passed", f"{o['cid']}: the CLS cutoff (close − "
                            f"{self.p.submit_cutoff_offset_min} min) passed before it could be sent; not sent", "alert")
                break
            state["orders"] = [x for x in state["orders"] if x["cid"] != o["cid"]]   # drop a failed attempt
            self._submit(state, rep, o)

    def _late_entries(self, state: dict, rep: dict, session: SessionInfo, todo: list[dict]) -> None:
        """``paper_close_style: day_limit_late`` (paper only): the decided entries go out as marketable `day` limit
        buys in [close − 10, close − 3) instead of CLS orders. No CLS order exists for these sleeves, so nothing can
        fill twice (and an order whose CLS cancel would be refused after 15:50 never arises). Limit = the last
        trade (fresh IEX minute bar) × (1 + collar); qty = the decision's sizing, scaled down only if the buys at
        their limits no longer fit (1 − cash_buffer) × the smallest of cash, non-marginable and order buying power
        (never margin; slot7 runs at multiplier 1). fill_realism compares the fill with the official CLOSE."""
        st, wait = late_submit_status(self.now(), session, self.p)
        if st == "wait" and self.execute and wait <= self.p.late_wait_max_s:
            self.log(f"[daylab] waiting {wait:.0f}s for the late day-limit window (close − "
                     f"{self.p.late_submit_from_offset_min} min)")
            self.sleep(wait)
            st, wait = late_submit_status(self.now(), session, self.p)
        if st == "wait" and not self.execute and wait <= self.p.late_wait_max_s:
            st = "ok"                                 # dry run: show the orders a waiting execute run would send
        if st == "wait":
            rep["entry_status"] = "decided_late_pending"
            self._event(state, rep, "late_entry_pending",
                        f"{len(todo)} day-limit entr{'y' if len(todo) == 1 else 'ies'} decided; sent from close − "
                        f"{self.p.late_submit_from_offset_min} min by a later run (paper_close_style day_limit_late)")
            return
        if st != "ok":
            rep["entry_status"] = "after_cutoff_before_submit"
            self._event(state, rep, "entry_cutoff_passed",
                        f"{', '.join(o['cid'] for o in todo)}: the late day-limit window (until close − "
                        f"{self.p.late_submit_until_offset_min} min) passed before they could be sent; not sent",
                        "alert")
            return
        now = self.now()
        bars_until = floor_minute(now)
        for o in todo:
            got = self._last_trade(o["symbol"], session, bars_until)
            if got is None:
                px, ref = float(o["ref_price"]), "decision"
                self._event(state, rep, "late_price_stale", f"{o['symbol']}: no fresh minute bar; limit built off the "
                            f"decision price {px:g}", "info")
            else:
                px, ref = got[0], got[1].isoformat(timespec="minutes")
            o.update(order_type="limit", limit_price=late_limit_price(px, self.p), limit_ref_px=px, limit_ref=ref)
        a = self.broker.get_account()
        obp = getattr(a, "order_buying_power", None)
        working = sum((x["qty"] - (x.get("filled_qty") or 0.0)) * float(x.get("limit_price") or x.get("ref_price") or 0)
                      for x in state["orders"] if x["kind"] == "entry" and x["side"] == "buy" and active(x))
        caps = [a.cash - working, a.buying_power - working] + ([obp] if obp is not None else [])
        room = max(min(caps), 0.0) * (1 - self.p.cash_buffer)
        cost = sum(o["qty"] * o["limit_price"] for o in todo)
        if cost > room:
            k = room / cost if cost > 0 else 0.0
            for o in todo:
                o["qty"] = float(math.floor(o["qty"] * k))
            self._event(state, rep, "late_entry_resized", f"buys at their limits {cost:,.0f} > room {room:,.0f}: "
                        f"scaled by {k:.3f} (never margin)", "info")
        sent = False
        for o in todo:
            if o["qty"] < 1:
                continue
            if late_submit_status(self.now(), session, self.p)[0] == "after_cutoff":
                rep["entry_status"] = "after_cutoff_before_submit"
                self._event(state, rep, "entry_cutoff_passed", f"{o['cid']}: the late day-limit window passed "
                            "before it could be sent; not sent", "alert")
                break
            state["orders"] = [x for x in state["orders"] if x["cid"] != o["cid"]]   # drop a failed attempt
            self._submit(state, rep, o)
            sent = True
        if sent:
            rep["entry_status"] = "ok"

    def _last_trade(self, symbol: str, session: SessionInfo, until: datetime) -> tuple[float, datetime] | None:
        """Close of the last completed IEX minute bar before `until`, at most `max_bar_age_min` old."""
        try:
            bars = self.data.window_bars(symbol, [session], self.p.from_offset_min + 15, until, self.p.feed)
        except Exception as e:  # noqa: BLE001 - the decision price is the fallback
            self.log(f"[daylab] {symbol}: late price fetch failed ({type(e).__name__}: {e})")
            return None
        return price_before(bars, until, until - timedelta(minutes=15), self.p.max_bar_age_min)

    # ------------------------------------------------------------ measurement
    def measure(self, state: dict, now: datetime, calendar: dict[date, SessionInfo]) -> int:
        """Attach the official auction price to every filled order whose session's daily bar is final."""
        todo = [o for o in state["orders"] if o.get("filled_qty") and o.get("fill_px") and "auction_px" not in o]
        ready = []
        for o in todo:
            d = date.fromisoformat(o["session"])
            s = calendar.get(d)
            close = _ny(s.close) if s else datetime.combine(d, time(16, 0), NY)
            if now >= close + timedelta(minutes=30):
                ready.append(o)
        if not ready:
            return 0
        days = sorted({date.fromisoformat(o["session"]) for o in ready})
        bars = self.data.auction_bars(sorted({o["symbol"] for o in ready}), days[0], days[-1])
        n = 0
        for o in ready:
            df = bars.get(o["symbol"])
            d = pd.Timestamp(o["session"])
            if df is None or d not in df.index:
                continue
            # a paper late day-limit entry stands in for the closing auction: measured against the official close
            kind = "close" if o["tif"] == "cls" or o.get("close_style") == "day_limit_late" else "open"
            ref = float(df.loc[d, kind])
            if not (math.isfinite(ref) and ref > 0):
                continue
            o.update(auction_kind=kind, auction_px=ref, gap_bps=(o["fill_px"] / ref - 1) * 1e4,
                     cost_bps=cost_bps(o["side"], o["fill_px"], ref))
            n += 1
        return n

    # ------------------------------------------------------------ run
    def run(self, phase: str = "auto") -> dict:
        if phase not in PHASES:
            raise ValueError(f"phase must be {'|'.join(PHASES)}, got {phase!r}")
        now = self.now()
        rep: dict[str, Any] = {"slot": self.slot, "mode": "execute" if self.execute else "dry-run", "phase": phase,
                               "now": now.isoformat(timespec="seconds"), "orders": [], "events": []}
        state = self._load(rep)
        before = copy.deepcopy(state)
        try:
            if self.expected_account and not self.ignore_positions:
                acct = self.broker.get_account().account_number
                if not acct:   # pre-flight 2026-11-02 L1: a pinned slot fails closed on a missing account_number
                    raise RuntimeError(f"broker returned no account_number, but {self.slot} is pinned to "
                                       f"{self.expected_account}")
                if acct != self.expected_account:
                    raise RuntimeError(f"keys belong to account {acct}, but {self.slot} is {self.expected_account}")
            session, past = self._sessions(now.date())
            rep["session"] = str(session.date) if session else None
            if self.execute and session is not None and state["start"] is None:
                state["start"] = str(session.date)
            self.refresh_orders(state)
            positions = self._positions()
            reconciled = self._reconcile(state, rep, positions)
            if session is not None:
                if phase == "repair":
                    st = repair_status(now, session, self.p)
                    if st == "ok":
                        self.exits(state, rep, session, positions)
                    else:
                        rep["exit_status"] = f"outside_repair_window ({st})"
                if phase in ("auto", "morning"):
                    self.exits(state, rep, session, positions)
                if phase in ("auto", "afternoon"):
                    if self.execute and any(o["kind"] == "exit" and o.get("submitted") for o in rep["orders"]):
                        # a market sell just sent may have filled already: re-read, or entries see "not_flat"
                        self.refresh_orders(state)
                        positions = self._positions()
                        reconciled = self._reconcile(state, rep, positions)
                    self.entries(state, rep, session, past, positions, reconciled)
                if not self.ignore_positions:
                    a = self.broker.get_account()
                    key = "repair" if phase == "repair" else "am" if now.time() < time(12, 0) else "pm"
                    state["equity_log"].setdefault(str(session.date), {})[key] = a.equity
                    rep["equity"] = a.equity
            cal = {s.date: s for s in past + ([session] if session else [])}
            rep["measured"] = self.measure(state, now, cal)
            rep["status"] = "degraded" if self.state_unreadable else "ok"
        except Exception as e:  # noqa: BLE001 - report and retry next run
            rep["status"] = "error"
            rep["error"] = f"{type(e).__name__}: {e}"
            self._event(state, rep, "error", rep["error"], "alert")
        state["runs"] = int(state.get("runs", 0)) + 1
        changed = _strip(state) != _strip(before)
        if self.execute:
            save_state(self.save_path, state)
        else:
            save_state(self.state_path.with_name("daylab.dry-run.json"), state)
        self.write_outputs(state, rep, changed)
        return rep

    # ------------------------------------------------------------ outputs
    def write_outputs(self, state: dict, rep: dict, changed: bool) -> None:
        rd = self.report_dir
        rd.mkdir(parents=True, exist_ok=True)
        line = (f"{rep['now']} {rep['mode']} phase={rep['phase']} status={rep.get('status')} "
                f"session={rep.get('session')} orders={len(rep.get('orders', []))} "
                f"entry={rep.get('entry_status', '-')} exit={rep.get('exit_status', '-')}")
        with (rd / "runs.log").open("a") as f:
            f.write(line + "\n")
        if not (changed or rep.get("orders") or rep.get("status") == "error"):
            return
        stem = f"{rep.get('session') or rep['now'][:10]}-{'am' if rep['now'][11:13] < '12' else 'pm'}"
        suffix = "" if self.execute else ".dry-run"
        (rd / f"{stem}{suffix}.json").write_text(json.dumps(rep, indent=1, default=str, sort_keys=True))
        (rd / f"{stem}{suffix}.md").write_text(render_run(rep))
        write_csvs(state, rd, suffix)


def _prev_close_move(df: pd.DataFrame | None, prev: SessionInfo | None, last: float | None) -> dict:
    """{"prev_session", "prev_close", "r"}: the move from the previous session's official close to `last`."""
    out: dict[str, Any] = {"prev_session": str(prev.date) if prev else None, "prev_close": None, "r": None}
    if df is None or prev is None or pd.Timestamp(prev.date) not in df.index:
        return out
    c = float(df.loc[pd.Timestamp(prev.date), "close"])
    if not (math.isfinite(c) and c > 0):
        return out
    out["prev_close"] = c
    if last:
        out["r"] = last / c - 1
    return out


def _strip(state: dict) -> dict:
    s = copy.deepcopy(state)
    s.pop("runs", None)
    s.pop("events", None)
    return s


# ====================================================================== reporting
FILL_COLUMNS = ["session", "sleeve", "symbol", "kind", "side", "tif", "late", "qty", "filled_qty", "fill_px",
                "filled_at", "auction_kind", "auction_px", "gap_bps", "cost_bps", "model_cost_bps", "cid", "venue",
                "limit_price"]
# venue: how the order was sent: "cls" / "opg" (auction orders), "day" (market or limit in the continuous session),
# "day_limit_late" (paper's stand-in for the closing auction: a late marketable day limit; auction_kind "close")
# auction_open = the official price of the exit auction: the opening print, or the closing price of the exit
# session for a multi-night lot (exit_auction = "close"); nights = sessions held
TRIP_COLUMNS = ["sleeve", "symbol", "entry_session", "exit_session", "qty", "entry_px", "exit_px", "paper_pnl",
                "paper_ret_bps", "auction_close", "auction_open", "auction_ret_bps", "realism_gap_bps", "late_exit",
                "exit_auction", "nights"]


def fill_rows(state: dict) -> list[dict]:
    out = []
    for o in state["orders"]:
        if not o.get("filled_qty"):
            continue
        venue = "day_limit_late" if o.get("close_style") == "day_limit_late" and o["kind"] == "entry" else o["tif"]
        out.append({k: o.get(k) for k in FILL_COLUMNS if k not in ("model_cost_bps", "venue")}
                   | {"model_cost_bps": MODEL_COST_BPS, "venue": venue})
    return out


def trips(state: dict) -> list[dict]:
    """Closed round trips: one per lot, exits combined (qty-weighted)."""
    out = []
    for x in lots(state):
        if x["remaining"] > 1e-9:
            continue
        e = x["entry"]
        ex = [o for o in state["orders"] if o["kind"] == "exit" and o.get("lot") == e["cid"] and o.get("filled_qty")]
        if not ex:
            continue
        q = sum(o["filled_qty"] for o in ex)
        px = sum(o["filled_qty"] * o["fill_px"] for o in ex) / q
        a_open = next((o["auction_px"] for o in ex if o.get("auction_px")), None)   # the exit session's open print
        a_close = e.get("auction_px")
        paper_ret = (px / e["fill_px"] - 1) * 1e4
        auc = (a_open / a_close - 1) * 1e4 if a_open and a_close else None
        out.append({"sleeve": e["sleeve"], "symbol": e["symbol"], "entry_session": e["session"],
                    "exit_session": ex[-1]["session"], "qty": q, "entry_px": e["fill_px"], "exit_px": px,
                    "paper_pnl": q * (px - e["fill_px"]), "paper_ret_bps": paper_ret, "auction_close": a_close,
                    "auction_open": a_open, "auction_ret_bps": auc,
                    "realism_gap_bps": paper_ret - auc if auc is not None else None,
                    "late_exit": any(o.get("late") for o in ex),
                    "exit_auction": "close" if all(o["tif"] == "cls" for o in ex) else "open",
                    "nights": int(e.get("nights") or 1)})
    return out


def write_csvs(state: dict, report_dir: Path, suffix: str = "") -> None:
    Path(report_dir).mkdir(parents=True, exist_ok=True)
    for name, cols, rows in (("fill_realism", FILL_COLUMNS, fill_rows(state)), ("trips", TRIP_COLUMNS, trips(state))):
        p = Path(report_dir) / f"{name}{suffix}.csv"
        tmp = p.with_suffix(".tmp")
        with tmp.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            for r in rows:
                w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in cols})
        os.replace(tmp, p)


def _f(x: Any, fmt: str = "{:.2f}") -> str:
    return "n/a" if x is None or (isinstance(x, float) and not math.isfinite(x)) else fmt.format(x)


def render_run(rep: dict) -> str:
    L = [f"# Day-trade lab run {rep.get('session') or ''} ({rep['mode']}, {rep['phase']})", "",
         f"- time: {rep['now']} · status: **{rep.get('status')}**" + (f" ({rep['error']})" if rep.get("error") else ""),
         f"- entries: {rep.get('entry_status', '-')} · exits: {rep.get('exit_status', 'done or nothing to sell')}",
         f"- auction prices attached to {rep.get('measured', 0)} fill(s)", ""]
    d = rep.get("decision")
    if d:
        L += [f"## Decision at {d['decision_time']} (window {d['window_min']} min from 15:00, feed {d['feed']})", "",
              "| Sleeve | Strategy | Symbol | r(15:00 → D) | r(prev close → D) | Threshold | Signal | Reason |",
              "|---|---|---|---:|---:|---:|---|---|"]
        for n, s in d["sleeves"].items():
            L.append(f"| {n} | {s['strategy']} | {s['symbol']} | {_f(s.get('r_late'), '{:+.3%}')} | "
                     f"{_f(s.get('r_day'), '{:+.3%}')} | {_f(s.get('threshold'), '{:+.3%}')} | "
                     f"{'buy at close' if s['signal'] else 'flat'} | "
                     f"{s['reason']} |")
        L.append("")
    if rep.get("orders"):
        L += ["## Orders", "", "| Kind | Sleeve | Side | Qty | Symbol | TIF | Status | Client id |",
              "|---|---|---|---:|---|---|---|---|"]
        for o in rep["orders"]:
            L.append(f"| {o['kind']} | {o['sleeve']} | {o['side']} | {o['qty']:g} | {o['symbol']} | {o['tif']} | "
                     f"{o['status']} | `{o['cid']}` |")
        L.append("")
    if rep.get("events"):
        L += ["## Events", ""] + [f"- {e['level']}: **{e['kind']}**: {e['msg']}" for e in rep["events"]] + [""]
    return "\n".join(L)


# ====================================================================== monitor + weekly digest
def lab_summary(state: dict, since: date | None = None, until: date | None = None) -> dict:
    """Plain numbers for the digest: nights tried, P&L, fill realism (optionally within [since, until])."""
    def inside(d: str) -> bool:
        x = date.fromisoformat(d)
        return (since is None or x >= since) and (until is None or x <= until)

    tr = [t for t in trips(state) if inside(t["exit_session"])]
    fills = [r for r in fill_rows(state) if inside(r["session"])]
    per = {}
    for t in tr:
        s = per.setdefault(t["sleeve"], {"symbol": t["symbol"], "nights": 0, "pnl": 0.0, "paper_bps": [],
                                         "auction_bps": []})
        s["nights"] += 1
        s["pnl"] += t["paper_pnl"]
        s["paper_bps"].append(t["paper_ret_bps"])
        if t["auction_ret_bps"] is not None:
            s["auction_bps"].append(t["auction_ret_bps"])
    for s in per.values():
        s["avg_paper_bps"] = sum(s["paper_bps"]) / len(s["paper_bps"]) if s["paper_bps"] else None
        s["avg_auction_bps"] = sum(s["auction_bps"]) / len(s["auction_bps"]) if s["auction_bps"] else None
        del s["paper_bps"], s["auction_bps"]

    def gaps(kind: str, side: str) -> dict:
        g = [r["cost_bps"] for r in fills if r.get("cost_bps") is not None and r["auction_kind"] == kind
             and r["side"] == side and not r.get("late")]
        if not g:
            return {"n": 0}
        return {"n": len(g), "mean_cost_bps": sum(g) / len(g), "mean_abs_bps": sum(abs(x) for x in g) / len(g),
                "worst_bps": max(g, key=abs)}

    decided = [d for d, s in state["sessions"].items() if s.get("decision") and inside(d)]
    signals = {}
    for d in decided:
        for n, s in state["sessions"][d]["decision"]["sleeves"].items():
            signals.setdefault(n, 0)
            signals[n] += int(bool(s["signal"]))
    return {"sessions_decided": len(decided), "signals": signals, "trips": len(tr), "sleeves": per,
            "pnl": sum(t["paper_pnl"] for t in tr), "late_exits": sum(1 for t in tr if t["late_exit"]),
            "close_fills": gaps("close", "buy"), "open_fills": gaps("open", "sell"),
            "close_sells": gaps("close", "sell")}


def monitor_checks(state: dict, today: SessionInfo | None, positions: dict[str, float] | None, now: datetime,
                   since: date | None, report_dir: Path) -> list[dict]:
    """Stateless checks; each finding = {"id", "tier", "detail"}."""
    out = []
    if positions is not None:
        exp = expected_positions(state)
        bad = {s for s in set(exp) | set(positions) if abs(exp.get(s, 0.0) - positions.get(s, 0.0)) > 1e-6}
        if bad:
            out.append({"id": "reconcile_mismatch", "tier": "HALT_SAFE",
                        "detail": "; ".join(f"{s}: expected {exp.get(s, 0):g}, broker {positions.get(s, 0):g}"
                                            for s in sorted(bad))})
    if today is not None:
        ol = open_lots(state)
        stale = [x for x in ol if date.fromisoformat(x["entry"]["session"]) < today.date
                 and not x["entry"].get("exit_session")]
        late = [x for x in ol if scheduled_exit_missed(x["entry"], today, now)]
        if late:
            out.append({"id": "scheduled_exit_missed", "tier": "HALT_SAFE",
                        "detail": "; ".join(f"{x['entry']['sleeve']} {x['entry']['symbol']}: exit session "
                                            f"{x['entry']['exit_session']}, still {x['remaining']:g} held"
                                            for x in late)})
        if stale and now >= _ny(today.open):
            out.append({"id": "held_past_open", "tier": "HALT_SAFE",
                        "detail": f"{len(stale)} lot(s) bought before {today.date} are still held after its open"})
        expect = (since is None or today.date >= since) and (not is_early_close(today))
        if expect and now >= _ny(today.close) and not state["sessions"].get(str(today.date), {}).get("decision") \
                and not state["sessions"].get(str(today.date), {}).get("blocked"):
            out.append({"id": "missed_afternoon_run", "tier": "LOG",
                        "detail": f"no afternoon decision recorded for {today.date} (cron skipped or late?)"})
        # a CLS buy Alpaca accepted, then rejected or canceled (all or part) leaves no alert of its own: the lab
        # simply holds less that night. Visible here (last 7 days, as refreshed by the lab's runs)
        recent = str(today.date - timedelta(days=7))
        short = [o for o in state["orders"] if o["kind"] == "entry" and o.get("submitted") and o["session"] >= recent
                 and o.get("status") in ("rejected", "canceled", "expired")
                 and float(o.get("filled_qty") or 0.0) < float(o["qty"]) - 1e-9]
        if short:
            out.append({"id": "entry_not_filled", "tier": "LOG",
                        "detail": "; ".join(f"{o['session']} {o['sleeve']} {o['symbol']}: {o['status']}, filled "
                                            f"{float(o.get('filled_qty') or 0):g} of {o['qty']:g}" for o in short)})
    log = Path(report_dir) / "runs.log"
    if log.exists() and today is not None:
        lines = [x for x in log.read_text().splitlines() if x.startswith(str(today.date)) and " execute " in x]
        if lines and "status=error" in lines[-1]:
            out.append({"id": "last_run_error", "tier": "LOG", "detail": lines[-1][:300]})
    return out


def account_word(slot: str) -> str:
    """"paper account 7" for slot7 (the digest's name for a slot)."""
    n = "".join(ch for ch in slot if ch.isdigit())
    return f"paper account {n}" if n else slot


def describe_sleeves(params: LabParams) -> list[str]:
    """One plain-English bullet per sleeve (from its sleeve type's blurb)."""
    out = []
    for s in params.sleeves:
        extra = ""
        if s.strategy == "overnight_after_down_day":
            extra = f" (threshold {s.opts()['threshold']:+.1%})"
        elif s.strategy == "tlt_month_end":
            extra = (f" (buys {int(s.opts()['hold_sessions'])} sessions before the month's last trading day; "
                     "the only part held for several nights)")
        out.append(f"- `{s.name}` ({s.symbol}, {s.fraction:.0%} of the account): {SLEEVE_TYPES[s.strategy].blurb}"
                   f"{extra}")
    return out


def render_weekly(summary: dict, total: dict, week_start: date, today: date, alerts: list[dict],
                  status: str = "ok", params: LabParams | None = None, slot: str = "slot4",
                  keys: tuple[str, str] | None = None) -> str:
    L = ["# Day-trade lab", ""]
    acct = account_word(slot)
    if status == "not_configured":
        k = keys or (f"ALPACA_PAPER{acct.split()[-1]}_API_KEY", f"ALPACA_PAPER{acct.split()[-1]}_SECRET_KEY")
        return "\n".join(L + [f"The day-trade lab ({acct}) isn't set up yet: its API keys "
                              f"({k[0]} / {k[1]}) aren't configured, so it did nothing.", ""])
    params = params or LabParams()
    syms = sorted({s.symbol for s in params.sleeves})
    L += ["**What it is:** a learning experiment, not a strategy we expect to beat the market. Each afternoon it "
          f"decides whether to buy {', '.join(syms)} in the closing auction and sells them in the next morning's "
          "opening auction" + ("; one part instead holds for a few nights and sells in a closing auction"
                               if any(SLEEVE_TYPES[s.strategy].exit != "next_open" for s in params.sleeves) else "")
          + ". Its parts:", ""] + describe_sleeves(params) + [
          "", "The real question is how paper fills compare with the official auction prices, and how the "
          "overnight move behaves live.", "",
          f"## This week ({week_start} → {today})", ""]

    def body(s: dict) -> list[str]:
        out = [f"- Afternoons decided: {s['sessions_decided']}; nights held: {s['trips']} "
               f"({', '.join(f'{k}: {v} buy signal(s)' for k, v in sorted(s['signals'].items())) or 'no signals'})",
               f"- Paper profit/loss on closed nights: **${s['pnl']:,.2f}**"]
        for n, v in sorted(s["sleeves"].items()):
            out.append(f"  - {n} ({v['symbol']}): {v['nights']} night(s), ${v['pnl']:,.2f}; average night "
                       f"{_f(v['avg_paper_bps'], '{:+.1f}')} bp on paper vs {_f(v['avg_auction_bps'], '{:+.1f}')} bp "
                       "at the official auction prices")
        for kind, word in (("close_fills", "Buys at the close"), ("open_fills", "Sells at the open"),
                           ("close_sells", "Sells at the close")):
            g = s.get(kind) or {}
            if kind == "close_sells" and not g.get("n"):
                continue                                # only multi-night sleeves sell at the close
            if not g.get("n"):
                out.append(f"- {word}: no measured fills yet")
                continue
            sign = "worse" if g["mean_cost_bps"] > 0 else "better"
            out.append(f"- {word}: {g['n']} fill(s); on average {abs(g['mean_cost_bps']):.1f} bp {sign} than the "
                       f"official auction price (typical size of the difference {g['mean_abs_bps']:.1f} bp, worst "
                       f"{g['worst_bps']:+.1f} bp). Our research assumed {MODEL_COST_BPS:.0f} bp.")
        if s["late_exits"]:
            out.append(f"- ⚠️ {s['late_exits']} night(s) were sold after the open instead of in the opening auction.")
        return out

    L += body(summary)
    L += ["", "## Since the lab started", ""] + body(total)
    L += ["", "**What that means:** Alpaca's paper account doesn't run a real auction; it fills these orders like "
              "ordinary market orders near the open or close. The difference above is therefore mostly a measure of "
              "how unrealistic paper fills are, which is exactly what we need to know before trusting any paper "
              "result for auction-based ideas. Profit or loss over a few weeks says nothing about whether the idea "
              "works.", ""]
    if alerts:
        L += ["## Problems", ""] + [f"- {a['tier']}: {a['id']}: {a['detail']}" for a in alerts] + [""]
    return "\n".join(L)


def run_lab_monitor(params: LabParams, broker: ExecutionBroker | None, data, *, root: Path, slot: str = "slot4",
                    since: date | None = None, now: datetime | None = None, weekly: str = "auto",
                    write: bool = True, status: str = "ok", keys: tuple[str, str] | None = None) -> dict:
    """Refresh fills and auction prices, run the checks, write health/<slot>.json, flags, weekly section."""
    from alpha_bot.monitor.flags import HALT_FILE, remove_flag, write_flag
    from alpha_bot.monitor.tiers import HEALTH, OK, RANK, save_json

    root = Path(root)
    state_dir, report_dir = root / "state" / slot, root / "reports" / slot
    now = _ny(now or (broker.get_clock().timestamp if broker else datetime.now(NY)))
    today = now.date()
    findings: list[dict] = []
    session = None
    try:
        state, unreadable = load_lab_state(state_dir / STATE_NAME, {}), None
    except StateUnreadable as e:          # never blind: HALT_SAFE (no entries); the lab's runs still sell
        state, unreadable = new_lab_state({}), str(e)
        held = "unknown (no broker)"
        if status == "ok" and broker is not None:
            try:
                pos = DayLab(params, broker, data, state_dir=state_dir, report_dir=report_dir, slot=slot,
                             now=now)._positions()
                held = ", ".join(f"{q:g} {s}" for s, q in sorted(pos.items())) or "none"
            except BrokerError as be:
                held = f"unknown ({be})"
        findings.append({"id": "state_unreadable", "tier": "HALT_SAFE",
                         "detail": f"{unreadable[:300]}; broker positions: {held}. Entries are blocked; the lab's "
                                   f"runs sell what the broker holds. Restore state/{slot}/{STATE_NAME} from git "
                                   "history (paper-reports)."})
    if unreadable is None and status == "ok" and broker is not None:
        lab = DayLab(params, broker, data, state_dir=state_dir, report_dir=report_dir, slot=slot, now=now)
        session, past = lab._sessions(today)
        lab.refresh_orders(state)
        lab.measure(state, now, {s.date: s for s in past + ([session] if session else [])})
        positions = lab._positions()
        findings = monitor_checks(state, session, positions, now, since, report_dir)
        if write:
            save_state(state_dir / STATE_NAME, state)
            write_csvs(state, report_dir)
    tier = OK
    for f in findings:
        if RANK[f["tier"]] > RANK[tier]:
            tier = f["tier"]
    if write and (status == "ok" or unreadable):
        if any(f["tier"] == "HALT_SAFE" for f in findings):
            write_flag(state_dir, HALT_FILE, {"since": str(today), "alerts": [f["id"] for f in findings
                                                                              if f["tier"] == "HALT_SAFE"],
                                              "set_by": "daylab monitor"})
        else:
            remove_flag(state_dir, HALT_FILE)
    week_start = today - timedelta(days=today.weekday())
    total = lab_summary(state)
    health = {"day": str(today), "slot": slot, "role": "daylab", "status": status, "health": HEALTH[tier],
              "tier": tier, "open_alerts": [f["id"] for f in findings], "open_alerts_detail": findings,
              "lab": {"start": state.get("start"), "week": lab_summary(state, since=week_start), "total": total}}
    text = None
    if weekly == "force" or (weekly == "auto" and today.weekday() == 4):
        text = render_weekly(health["lab"]["week"], total, week_start, today, findings, status, params=params,
                             slot=slot, keys=keys)
    if write:
        save_json(root / "health" / f"{slot}.json", health)
        if text is not None:
            p = root / "reports" / "weekly" / slot / f"{today}.md"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
    return {"health": health, "weekly": text, "findings": findings, "session": session}


# ====================================================================== CLI
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["run", "monitor"])
    p.add_argument("--slot", default="slot4")
    p.add_argument("--slots-file", default=None)
    p.add_argument("--root", default=".", help="paper-reports checkout (state/<slot>, reports/<slot>)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--dry-run", action="store_true", default=True, help="(default) plan and report, submit nothing")
    g.add_argument("--execute", action="store_true", help="submit orders to the slot's Alpaca PAPER account")
    p.add_argument("--phase", default="auto", choices=list(PHASES),
                   help="repair = the post-open exit repair (~09:45 ET): exits only, in [open, open + 120 min)")
    p.add_argument("--weekly", default="auto", choices=["auto", "force", "off"])
    p.add_argument("--cache-dir", default="data/cache/daylab")
    p.add_argument("--now", default=None, help="ISO time override (dry-run only, for testing)")
    p.add_argument("--validate-with-slot", default=None,
                   help="dry-run only: use ANOTHER slot's keys read-only to validate the API calls (its positions "
                        "and orders are ignored, nothing is submitted); for when the lab's own keys don't exist")
    return p


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    import dotenv

    from alpha_bot.execution.slots import DAYLAB_ROLE, SlotKeyMissing, load_slots, slot_settings

    dotenv.load_dotenv(os.path.expanduser("~/alpha-bot/.env"))
    dotenv.load_dotenv()
    cfg = load_slots(a.slots_file)
    slot = cfg.slot(a.slot)
    if slot.role != DAYLAB_ROLE:
        raise SystemExit(f"{slot.name} has role {slot.role!r}, not {DAYLAB_ROLE!r}")
    params = LabParams.from_dict(slot.params)
    now = None
    if a.now:
        if a.execute:
            raise SystemExit("--now is only allowed with --dry-run")
        now = datetime.fromisoformat(a.now)
        now = now if now.tzinfo else now.replace(tzinfo=NY)
    if a.validate_with_slot and a.execute:
        raise SystemExit("--validate-with-slot is dry-run only")
    key_slot = cfg.slot(a.validate_with_slot) if a.validate_with_slot else slot
    root = Path(a.root)
    try:
        settings = slot_settings(key_slot)
    except SlotKeyMissing as e:
        print(f"[daylab] {e}. The day-trade lab {slot.name} is not configured; nothing to do.")
        if a.command == "monitor":
            out = run_lab_monitor(params, None, None, root=root, slot=slot.name, since=slot.since, now=now,
                                  weekly=a.weekly, write=True, status="not_configured",
                                  keys=(slot.key_env, slot.secret_env))
            print(f"[daylab] monitor: {out['health']['status']}")
        return 0
    from alpha_bot.data.daylab_data import AlpacaLabData
    from alpha_bot.execution.alpaca_broker import AlpacaBroker

    broker = AlpacaBroker(settings)
    data = AlpacaLabData(settings, cache_dir=a.cache_dir, log=print, now=(lambda: now) if now else None)
    if a.command == "monitor":
        if a.validate_with_slot:
            raise SystemExit("monitor writes health files; --validate-with-slot is for `run` only")
        out = run_lab_monitor(params, broker, data, root=root, slot=slot.name, since=slot.since, now=now,
                              weekly=a.weekly, write=True)
        h = out["health"]
        print(f"[daylab] monitor {h['day']}: health={h['health']} tier={h['tier']} open={h['open_alerts']}")
        return 0
    lab = DayLab(params, broker, data, state_dir=slot.state_dir(root), report_dir=slot.report_dir(root),
                 slot=slot.name, execute=bool(a.execute), now=now,
                 ignore_account_positions=bool(a.validate_with_slot), raw_params=slot.params,
                 expected_account=slot.account)
    t0 = _time.monotonic()
    rep = lab.run(a.phase)
    print(f"[daylab] {slot.name} {rep['mode']} phase={rep['phase']} status={rep.get('status')} "
          f"session={rep.get('session')} entry={rep.get('entry_status', '-')} exit={rep.get('exit_status', '-')} "
          f"orders={len(rep.get('orders', []))} data_requests={getattr(data, 'requests_made', 0)} "
          f"in {_time.monotonic() - t0:.0f}s" + (f" error={rep.get('error')}" if rep.get("error") else ""))
    d = rep.get("decision")
    if d:
        print(f"[daylab] decision at {d['decision_time']} (window {d['window_min']} min):")
        for n, s in d["sleeves"].items():
            print(f"[daylab]   {n:7s} {s['symbol']} {s['strategy']} signal={s['signal']} reason={s['reason']} "
                  f"r_late={_f(s.get('r_late'), '{:+.4%}')} r_day={_f(s.get('r_day'), '{:+.4%}')} "
                  f"thr={_f(s.get('threshold'), '{:+.4%}')} n={s.get('n_history', '-')}")
    for o in rep.get("orders", []):
        print(f"[daylab]   order {o['kind']} {o['side']} {o['qty']:g} {o['symbol']} {o['tif']} {o['status']} "
              f"{o['cid']}")
    return 1 if rep.get("status") == "error" else 0


if __name__ == "__main__":
    sys.exit(main())
