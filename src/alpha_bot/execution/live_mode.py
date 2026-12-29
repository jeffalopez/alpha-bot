"""`--live` mode: the daily engine on the LIVE Alpaca account (GO_LIVE Part F hook 8). Built and INACTIVE.

    python -m alpha_bot.execution.live --live --capital-cap "$LIVE_CAPITAL_CAP" [--execute]
        [--state-dir state/live] [--report-dir reports/live]

Nothing here can run until Jeff arms it (docs/GO_LIVE.md Parts A, C): no `config/live.json`, no approval line, no
`LIVE_ENABLED`, no live keys and no `live-trade.yml` workflow exist in the repository, and each is required.

One run, in order (a failure at any step stops the run before the next):

1. **Locks** (`live_locks.check_locks`): every lock and the cap agreement, BEFORE any broker object exists.
2. **Live config** from `config/live.json` + its paper shadow slot (`paper_slot` in config/paper_slots.yml): the same
   strategy, params, symbols, lookback and collared order policy as paper, plus the live-only settings: client ids
   ``L-``, the pinned account number, sizing cap = ``active_cap``, every session checked (no reconcile-only days),
   the cost log on, the vehicle map from `config/live.json`, never an automatic re-baseline (audit M1). The engine
   also sizes with a cash buffer that covers the collar (`collar_cash_buffer`, audit M3) and leaves fractional
   remainders to the post-open pass instead of sending them pre-market (`PREMARKET_FRACTIONAL`, audit M2).
3. **Account configuration** (`alpaca_live.config_problems`): margin multiplier 1, account active, trading not
   blocked; else refuse (no engine run, nothing sent; the next scheduled run re-checks automatically).
4. **The engine** (`LiveModeEngine` = `LiveEngine` + live hooks): reconciliation (halts on mismatch, retries next
   run; never re-baselines to unknown positions automatically, audit M1), data integrity, pre-trade validation
   (finite weights, caps, long-only, no leverage, turnover), idempotent submission by client id, the kill switch,
   and:
   - the **catastrophic circuit breaker** (execution/circuit_breaker.py) after the prices are known, with
     deposits / withdrawals (`Broker.get_cash_flows`) netted out of both of its comparisons and listed in
     ``report["circuit_breaker"]["flows"]``; unreadable flows = nothing netted (fail closed);
   - the **fees actually charged** (`Broker.get_fees`, Alpaca activity ``FEE``) over the last `FEE_LOOKBACK_DAYS`
     through the close, in ``report["fees"]`` (``by_day``; read-only; unreadable = ``unknown``, never a measured
     0), for the live shadow's "fees > 2x model" rule (monitor/live_shadow.py, GO_LIVE Part G);
   - **hard caps on the final order list** (`_final_order_checks`): collared limit orders only, ``L-`` ids, sells ≤
     held (no shorts), buys reserve ≤ cash (never borrow), post-trade holdings ≤ ``capital_cap`` × 1.10 (Part D.3);
   - a **per-order gate** in `_submit` on every order path (morning, post-open pass, flatten), re-reading the
     broker: limit order, ``L-`` id, sells ≤ held − open sells, buys ≤ min(cash − open buys, buying power), and in
     the post-open pass post-trade holdings ≤ ``capital_cap`` × 1.10.
"""
from __future__ import annotations

import json
import math
import os
from collections.abc import Callable
from dataclasses import replace
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from alpha_bot.core.types import OrderRequest, Position
from alpha_bot.execution import circuit_breaker as cb
from alpha_bot.execution import postopen as po
from alpha_bot.execution.live import BP_SAFETY, NY, TOPUP_INVEST, LiveConfig, LiveEngine, kill_switch
from alpha_bot.execution.live_locks import LIVE_SLOT, LiveAuthorization, LockReport, check_locks
from alpha_bot.execution.orders_policy import OrderPolicy
from alpha_bot.execution.rebalance import RebalanceConfig, scaled_min_notional
from alpha_bot.execution.safeguards import Check, CheckSet, SafeguardConfig
from alpha_bot.execution.state import load_state
from alpha_bot.monitor.flags import BREAKER_FILE, HOLD_FILES, remove_flag, write_flag

FEE_LOOKBACK_DAYS = 10                  # fee activities re-read per run (a late-posted fee is caught by later runs)
FEES_NONE_PAPER = "none charged (paper)"
EXPOSURE_TOL = 1.10                     # Part D.3: holdings above capital_cap × 1.10 = something bought too much
BREAKER_TIER = "CIRCUIT_BREAKER"
SecondSource = Callable[[list[str], date], "dict[str, pd.Series] | None"]


def collar_cash_buffer(collar_pct: float) -> float:
    """The smallest cash buffer b with (1 - b) x (1 + collar) <= 1 - BP_SAFETY, plus 1 bp: an all-cash plan's buys,
    reserved at their collared limits, then fit the buying-power clip's budget (audit M3)."""
    return 1.0 - (1.0 - BP_SAFETY) / (1.0 + max(float(collar_pct), 0.0)) + 1e-4


def live_rebalance_config(base: RebalanceConfig, active_cap: float | None, policy: OrderPolicy) -> RebalanceConfig:
    """THE live engine's planner settings (`LiveModeEngine._rebalance_config`; the small-account fidelity check
    imports this same function, so the two can't drift apart again: audit 2 N3, 2026-12-28), from the paper
    settings `base`:

    - the smallest trade scaled to the account (`scaled_min_notional`, 2026-12-28);
    - under a collar, the cash buffer that covers it (`collar_cash_buffer`, audit M3: a pre-open buy reserves cash
      at its LIMIT), with the configured buffer kept as ``target_cash_buffer``: sells stop at it, and the post-open
      top-up (`live_postopen_config`) invests the fills' leftover cash down to it."""
    rcfg = replace(base, min_notional=min(base.min_notional, scaled_min_notional(active_cap, base.min_notional)))
    if policy.mode != "collar":
        return rcfg
    buf = collar_cash_buffer(policy.collar_pct)
    if buf <= rcfg.cash_buffer:
        return rcfg
    return replace(rcfg, cash_buffer=buf, target_cash_buffer=rcfg.cash_buffer)


def live_postopen_config(rcfg: RebalanceConfig, topup: bool) -> RebalanceConfig:
    """The live post-open pass's settings from `live_rebalance_config`'s: fractional remainders bought down to the
    $1 fractional minimum (audit M2); the top-up (`topup`) sizes with the target buffer (its buys are sized after
    the fills are known, so the collar's reserve no longer needs the larger buffer; the budget clip still caps every
    buy at the cash, reserved at its limit)."""
    rcfg = replace(rcfg, min_notional=min(rcfg.min_notional, rcfg.min_fractional_notional))
    if topup and rcfg.target_cash_buffer is not None:
        rcfg = replace(rcfg, cash_buffer=rcfg.target_cash_buffer, target_cash_buffer=None)
    return rcfg


def fee_record(broker, day: date, lookback: int = FEE_LOOKBACK_DAYS) -> dict[str, Any]:
    """The fees the broker charged, by activity date, over [day − lookback, day] (``report["fees"]``). Read-only and
    never raises. ``status``: ``ok`` (``by_day`` holds every charged day of the window; a day not in it was charged
    nothing), ``none_charged_paper`` (a paper account: Alpaca paper charges no fees), ``unknown`` (no fee reader or
    the read failed: nothing about the window is known, never a false 0)."""
    lo = day - timedelta(days=lookback)
    if getattr(broker, "paper", False):
        return {"status": "none_charged_paper", "note": FEES_NONE_PAPER}
    fn = getattr(broker, "get_fees", None)
    if fn is None:
        return {"status": "unknown", "error": "this broker adapter has no fee reader"}
    try:
        rows = [f for f in fn(lo) if lo <= f.day <= day]
        by_day: dict[str, float] = {}
        for f in rows:
            if not math.isfinite(float(f.amount)):
                raise ValueError(f"fee {f.id}: non-finite amount")
            by_day[str(f.day)] = round(by_day.get(str(f.day), 0.0) + float(f.amount), 2)
    except Exception as e:  # noqa: BLE001 - can't read = unknown (the shadow then uses the model, rule not evaluated)
        return {"status": "unknown", "error": f"{type(e).__name__}: {e}"[:300]}
    return {"status": "ok", "window": [str(lo), str(day)], "by_day": dict(sorted(by_day.items())),
            "total": round(sum(by_day.values()), 2),
            "rows": [{"id": f.id, "day": str(f.day), "amount": f.amount, "description": f.description}
                     for f in sorted(rows, key=lambda f: (f.day, f.id))][-20:]}


class DataUnavailable:
    """Stands in for a data source that could not be built (audit LOW): every bar request fails with the reason, so
    a kill-switch flatten sizes at the broker's marks and reports it under ``flatten.not_a_stop``."""
    corporate_action_symbols = None

    def __init__(self, why: str) -> None:
        self.why = why

    def daily_bars(self, *_a, **_k):
        raise RuntimeError(self.why)


FIRST_RUN_REFUSAL = ("the live account must start empty, or list the holdings to keep in config/live.json "
                     "(keep_positions: {SYMBOL: shares})")


class KeptHoldings:
    """The live broker as the engine sees it when config/live.json lists ``keep_positions`` (audit N1, 2026-12-28):
    every call goes to the broker, except that `get_positions` leaves out the owner's kept shares (a symbol held
    beyond them shows only the excess, at its share of the market value). So the engine never plans, sells,
    flattens or reconciles them; the live hooks add their value back where the capital cap is checked."""

    def __init__(self, broker, keep: dict[str, float]) -> None:
        self._broker = broker
        self.keep = dict(keep)

    def __getattr__(self, name: str):
        return getattr(self._broker, name)

    def get_positions(self) -> dict[str, Position]:
        out = {}
        for s, p in self._broker.get_positions().items():
            k = self.keep.get(s, 0.0)
            if k <= 0:
                out[s] = p
                continue
            q = p.qty - k
            if q <= 1e-9:
                continue
            mv = None if p.market_value is None or not p.qty else p.market_value * q / p.qty
            out[s] = Position(s, q, mv)
        return out


class LiveRefused(RuntimeError):
    """A live run stopped before the engine (config or account check)."""


def yahoo_second_source(symbols: list[str], day: date) -> dict[str, pd.Series] | None:
    """Recent closes from Yahoo (data/crosscheck.YahooRecent), the independent second price source."""
    from alpha_bot.data.crosscheck import YahooRecent

    try:
        got, _errors = YahooRecent().fetch(symbols, "1mo", budget_s=15.0)
    except Exception:  # noqa: BLE001 - unavailable = not explained (the breaker stays; next session re-checks)
        return None
    return {s: df["close"] for s, df in got.items()}


def _other_hold(state_dir: Path) -> dict | None:
    """The monitor's hold (HALT_SAFE / DEGRADE), ignoring the circuit breaker's own flag."""
    for tier, name in HOLD_FILES:
        if name == BREAKER_FILE:
            continue
        p = Path(state_dir) / name
        if p.exists():
            try:
                info = json.loads(p.read_text() or "{}")
                info = info if isinstance(info, dict) else {}
            except (OSError, ValueError):
                info = {}
            return {"tier": tier, "alerts": list(info.get("alerts", [])), "since": info.get("since")}
    return None


def _px(x: Any) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) and v > 0 else None


class LiveModeEngine(LiveEngine):
    LIVE_CAPABLE = True
    # audit M2 (2026-12-27): a pre-market fractional `day` order is unverified on Alpaca LIVE; a rejection made the
    # day whole-shares-only and a $500 account (almost all fractional) sat in cash. Live sends whole shares
    # pre-market and leaves every fractional remainder to the post-open pass (`day` limits in regular hours)
    PREMARKET_FRACTIONAL = False
    # audit 2 N3 (2026-12-28): the post-open top-up invests what the fills left above the target cash buffer (~1%),
    # in the same run once the pass's buys filled (`_postopen`)
    INVEST_LEFTOVER = True

    def __init__(self, cfg: LiveConfig, broker, data, log=print, live_auth: LiveAuthorization | None = None,
                 second_source: SecondSource | None = None) -> None:
        if getattr(broker, "paper", True):
            raise RuntimeError("LiveModeEngine runs the live broker only (paper slots use LiveEngine)")
        self.raw_broker = broker                    # the account as it is (kept holdings included)
        keep = dict(getattr(getattr(live_auth, "file", None), "keep_positions", None) or {})
        super().__init__(cfg, KeptHoldings(broker, keep) if keep else broker, data, log, live_auth=live_auth)
        assert live_auth is not None
        self.auth = live_auth
        self.second_source = second_source or yahoo_second_source

    # -------------------------------------------------------------- the owner's holdings (audit N1, 2026-12-28)
    def _first_run_problem(self, positions: dict[str, float]) -> str | None:
        """The first live run never adopts what the account already holds (it would later sell anything the
        strategy doesn't target): every holding must be listed in ``keep_positions`` with exactly its quantity."""
        keep = self.auth.file.keep_positions or {}
        raw = {s: p.qty for s, p in self.raw_broker.get_positions().items() if abs(p.qty) > 1e-9}
        bad = {s: q for s, q in raw.items() if not math.isclose(q, keep.get(s, 0.0), rel_tol=0.0, abs_tol=1e-6)}
        # final audit L2 (2026-12-28): a listed entry the account doesn't hold would be bought by the strategy, then
        # hidden by `KeptHoldings` (never reconciled, never sold) and halt reconciliation for good
        missing = {s: k for s, k in keep.items() if s not in raw}
        if not bad and not missing:
            if raw:
                self.report.setdefault("notes", []).append(
                    f"first live run: kept holdings {raw} (config/live.json keep_positions) are never traded")
            return None
        why = []
        if bad:
            why.append("the account already holds " + ", ".join(
                f"{s} {q:g}" + (f" (keep_positions lists {keep[s]:g})" if s in keep else "")
                for s, q in sorted(bad.items())))
        if missing:
            why.append("keep_positions lists " + ", ".join(f"{s} {k:g}" for s, k in sorted(missing.items()))
                       + ", not held by the account (remove the entry)")
        return f"first live run: {'; '.join(why)}; {FIRST_RUN_REFUSAL}. Nothing is traded until then"

    def _flatten_reconcile(self, state: dict, positions: dict[str, float], fill_day: pd.Timestamp, now: datetime):
        """A flatten on the FIRST live run sells nothing: no position is the engine's yet (audit N1)."""
        first = state.get("baseline") is None
        prev, sellable = super()._flatten_reconcile(state, positions, fill_day, now)
        if first and positions:
            self.report.setdefault("notes", []).append(
                f"kill-switch flatten on the first live run: {sorted(positions)} were never bought by the engine; "
                f"nothing is sold")
            sellable = {}
        return prev, sellable

    def _kept(self) -> dict[str, tuple[float, float | None]]:
        """{symbol: (kept shares held now, the broker's mark per share or None)}: what of ``keep_positions`` the
        account still holds."""
        keep = self.auth.file.keep_positions
        if not keep:
            return {}
        out = {}
        for s, p in self.raw_broker.get_positions().items():
            q = min(keep.get(s, 0.0), max(p.qty, 0.0))
            if q > 1e-12:
                mark = p.market_value / p.qty if p.market_value is not None and p.qty else None
                out[s] = (q, _px(mark))
        return out

    def _kept_value(self, prices: dict[str, float] | None = None) -> float:
        """The kept holdings at `prices` (else the broker's mark). Unpriced = can't check the cap: raises."""
        v = 0.0
        for s, (q, mark) in self._kept().items():
            px = _px((prices or {}).get(s)) or mark
            if px is None:
                raise RuntimeError(f"kept holding {s} has no price and no broker mark: capital_cap can't be checked")
            v += q * px
        return v

    def _standing_down(self) -> bool:
        """A kill switch is set (``halt`` / ``flatten``) or this run is a flatten: it sells only what the engine
        bought, so nothing about the kept holdings (never sold) may stop it (final audit M1, 2026-12-28)."""
        return bool(kill_switch(self.cfg.state_dir)) or self.report.get("trade_reason") == "kill_switch_flatten"

    def _kept_value_or_why(self, prices: dict[str, float] | None = None) -> tuple[float | None, str | None]:
        """(`_kept_value`, None), or (None, why) when the kept holdings can't be priced."""
        try:
            return self._kept_value(prices), None
        except Exception as e:  # noqa: BLE001 - the caller decides: fail closed, or ignore under a stand-down
            return None, str(e)

    def _sizing_cap(self) -> float | None:
        """``capital_cap`` minus the kept holdings: they count toward the cap (audit N1). When they fill the cap or
        can't be priced (final audit M1, 2026-12-28): a stand-down (kill switch, flatten) sizes against the cap and
        goes on, as it never buys and never sells a kept share; a normal run fails CLOSED with a clear alert and an
        abort check (no orders at all, the next run re-checks), never an exception."""
        cap = self.cfg.capital_cap
        kept, why = self._kept_value_or_why()
        if why is None and not kept:
            return cap
        left = None if kept is None else cap - kept
        self.report["kept_holdings"] = {"value": kept, "sizing_cap": left, "capital_cap": cap,
                                        "positions": {s: q for s, (q, _m) in self._kept().items()},
                                        **({"unpriced": why} if why else {})}
        if left is not None and left > 0:
            return left
        problem = why or f"kept holdings ${kept:,.2f} fill the capital cap ${cap:,.2f}: nothing left to trade"
        if self._standing_down():
            self.report.setdefault("notes", []).append(
                f"kill switch: {problem}; ignored (kept holdings are never sold): sized against the capital cap")
            return cap
        msg = (f"{problem}; no new orders (fail closed) until config/live.json keep_positions or capital_cap is "
               f"fixed, or the kept shares have a price again")
        self.checks.add(Check("kept_holdings_cap", False, "abort", msg))
        self._alert({}, f"kept holdings: {msg}")
        return cap

    # -------------------------------------------------------------- sizing (audit M3, 2026-12-27)
    def _rebalance_config(self, strat) -> RebalanceConfig:
        """A cash buffer that covers the collar: a collared buy reserves cash at its LIMIT (prior close x (1 +
        collar)), so with the 1% default buffer under a 2% collar every all-in plan reserved more than the cash
        ($499.78 vs $497.50 at $500) and the buying-power clip cut a leg every time (trade incomplete, repair churn).
        With ``collar_cash_buffer`` the reserve of a cash-funded plan fits the clip's budget; the exposure is the
        same (~97.5%: what the clip used to leave), only without the clip."""
        return live_rebalance_config(super()._rebalance_config(strat), self.auth.file.active_cap,
                                     self.cfg.order_policy)

    def _postopen_config(self, rcfg: RebalanceConfig, rnd: int) -> RebalanceConfig:
        return live_postopen_config(rcfg, topup=rnd == 2)

    def _postopen(self, spath: Path, now: datetime, sessions: pd.DatetimeIndex, sess) -> dict[str, Any] | None:
        """The post-open pass, then (execute) the leftover-cash top-up in the same run: the first pass set the
        record to a top-up due at once (`TOPUP_INVEST`); once its buys are terminal (filled in seconds: marketable
        ``day`` limits; ≤ ``postopen_sell_wait_s``) the top-up re-reads the account and buys toward the same target
        with the target cash buffer (`live_postopen_config`), ids ``…-bq``. A later run does it if this one can't."""
        out = super()._postopen(spath, now, sessions, sess)
        if out is None or not self.cfg.execute or out.get("status") != "ok":
            return out
        st = load_state(spath, self.cfg.strategy, self.cfg.params) if spath.exists() else {}
        rec = ((st.get("last_target") or {}).get("postopen") or {})
        if rec.get("status") != po.TOPUP or rec.get("topup_why") != TOPUP_INVEST:
            return out
        buys = [c for c in (rec.get("pass1") or {}).get("orders") or [] if c.endswith(f"-b{po.LEG}")]
        if buys:
            self._wait_terminal(buys)
            still = [c for c in buys if (i := self._lookup(c)) is not None and not i.is_terminal]
            if still:       # sized on known fills only: a later post-open run of this window does the top-up
                out.setdefault("notes", []).append(f"leftover-cash top-up left to a later run: {len(still)} post-open "
                                                   f"buy(s) still open")
                return out
        first = {"status": out.get("status"), "orders": list(out.get("orders") or []),
                 "plan": out.get("plan"), "report_paths": out.get("report_paths")}
        base = {k: out[k] for k in ("strategy", "slot", "params", "mode", "order_policy", "generated_at", "run_id")
                if k in out}
        self.report = {**base, "orders": [], "skipped": [], "alerts": list(out.get("alerts") or []), "notes": [],
                       "pass1": first}
        self.checks = CheckSet()
        later = self.cfg.now or self.broker.get_clock().timestamp
        return super()._postopen(spath, later.astimezone(NY), sessions, sess) or out

    # -------------------------------------------------------------- circuit breaker
    def _hold_after_prices(self, state: dict, acct, positions: dict[str, float], prices: dict[str, float],
                           t: pd.Timestamp, hold: dict | None) -> dict | None:
        cfg, rep, day = self.cfg, self.report, t.date()
        positions, prices = self._with_kept(positions, prices, t)     # the breaker checks the whole account
        hist = cb.read_history(cfg.state_dir)
        trip = cb.read_trip(cfg.state_dir)
        info: dict[str, Any] = {"decision_date": str(day)}
        out = hold
        # deposits / withdrawals since the previous record (review 2026-12-20). `fl` None = they could not be read:
        # nothing is netted and every comparison below is exactly the earlier one (fail closed)
        fl, info["flows"] = self._cash_flows(hist, day)
        after = fl.after if fl is not None else 0.0     # net external cash that arrived after this close
        if trip is None and cb.first_funded_session(hist, acct.last_equity):
            info["status"] = "not_evaluable_first_session"
            rep.setdefault("notes", []).append("circuit breaker: first funded session, no prior equity to compare; "
                                               "check starts after today's close")
            if fl is not None:      # no equity at that close: all of it (the funding itself) came after
                after = fl.before + fl.after + sum(fl.ambiguous)
                info["flows"]["after_close"] = after
        elif trip is None:
            if fl is None:
                v = cb.evaluate(positions, prices, acct.cash, acct.last_equity, cb.prev_equity(hist, day),
                                self.auth.file.loss_limit)
            else:
                v, after = cb.evaluate_flows(positions, prices, acct.cash, acct.last_equity,
                                             cb.prev_equity(hist, day), self.auth.file.loss_limit, fl)
                info["flows"] = v.detail["flows"]
            info["verdict"] = v.as_dict()
            if v.trip:
                payload = {"since": str(day), "set_by": "circuit_breaker", "reasons": v.reasons,
                           "alerts": [f"circuit_breaker: {r}" for r in v.reasons],
                           "snapshot": {"positions": {s: q for s, q in positions.items() if abs(q) > 1e-12},
                                        # the cash AT that close (the re-check compares it with that equity)
                                        "cash": acct.cash - after, "broker_equity": acct.last_equity,
                                        "flows": info["flows"],
                                        "closes": {s: prices.get(s) for s in positions}}, "rechecks": []}
                if cfg.execute:
                    write_flag(cfg.state_dir, BREAKER_FILE, payload)
                self._alert(state, "circuit breaker TRIPPED (new orders halted, nothing liquidated; automatic "
                                   "re-check next session): " + "; ".join(v.reasons))
                out = {"tier": BREAKER_TIER, "alerts": payload["alerts"], "since": str(day)}
            info["status"] = "tripped" if v.trip else "ok"
        else:
            symbols = sorted({s for s, q in positions.items() if abs(q) > 1e-12}
                             | set((trip.get("snapshot") or {}).get("positions") or {}))
            try:
                since = date.fromisoformat(str(trip.get("since")))
            except ValueError:
                since = None
            if since is None:
                ok, notes = False, ["unreadable breaker record: stays halted (delete the flag only after review)"]
            elif day <= since:
                ok, notes = False, [f"tripped {since}; the automatic re-check runs from the next session"]
            else:
                second = self.second_source(symbols, day) if symbols else {}
                # reconciled=True: the engine reached this point, so this run's reconciliation passed.
                # Cash at that close: only flows DATED after it are taken out (a same-day one is not placed by
                # the books here: under a trip the books are what is in doubt, so it stays held one more day)
                ok, notes = cb.recheck(trip, today=day, reconciled=True, positions=positions, closes=prices,
                                       cash=acct.cash - after, broker_equity=acct.last_equity, second=second)
            info.update(status="cleared" if ok else "held", since=trip.get("since"), recheck=notes)
            if ok:
                if cfg.execute:
                    remove_flag(cfg.state_dir, BREAKER_FILE)
                self._alert(state, f"circuit breaker cleared after the re-check (tripped {since}): "
                                   + "; ".join(notes))
                out = _other_hold(cfg.state_dir)
            else:
                if cfg.execute and since is not None and day > since:
                    trip.setdefault("rechecks", []).append({"day": str(day), "notes": notes})
                    trip["rechecks"] = trip["rechecks"][-20:]
                    write_flag(cfg.state_dir, BREAKER_FILE, trip)
                    self._alert(state, "circuit breaker still holding: " + "; ".join(notes))
                out = {"tier": BREAKER_TIER, "alerts": list(trip.get("alerts") or ["circuit_breaker"]),
                       "since": trip.get("since")}
        if cfg.execute and acct.last_equity is not None and math.isfinite(acct.last_equity):
            cb.write_history(cfg.state_dir, hist, day, acct.last_equity, None if fl is None else {
                "seen": dict(fl.seen), "after": after, "rows": list(info["flows"].get("rows") or [])[-20:]})
        rep["circuit_breaker"] = info
        rep["monitor_hold"] = out
        rep["fees"] = fee_record(self.broker, day)
        return out

    def _with_kept(self, positions: dict[str, float], prices: dict[str, float], t: pd.Timestamp
                   ) -> tuple[dict[str, float], dict[str, float]]:
        """Positions and closes with the kept holdings added back (the broker's equity includes them): their close
        at `t` from the data source, else the broker's mark per share."""
        kept = self._kept()
        if not kept:
            return positions, prices
        positions, prices = dict(positions), dict(prices)
        need = sorted(s for s in kept if _px(prices.get(s)) is None)
        closes: dict[str, float] = {}
        if need:
            try:
                bars = self.data.daily_bars(need, (t - pd.Timedelta(days=10)).date(), t.date(), "all")
                closes = {s: float(df["close"].loc[:t].iloc[-1]) for s, df in bars.items() if len(df.loc[:t])}
            except Exception:  # noqa: BLE001 - the broker's mark is the fallback
                closes = {}
        for s, (q, mark) in kept.items():
            positions[s] = positions.get(s, 0.0) + q
            if _px(prices.get(s)) is None:
                px = _px(closes.get(s)) or mark
                if px is not None:
                    prices[s] = px
        return positions, prices

    def _cash_flows(self, hist: dict[str, float], day: date) -> tuple[cb.Flows | None, dict[str, Any]]:
        """(external cash since the previous record sorted around this close, its evidence), or (None, why) when
        it can't be read: a broker error, an adapter without the method, an unreadable row or stored record. Never
        raises: ANY failure fails CLOSED (nothing netted, the breaker compares as it did before; a deposit then
        trips it and the usual next-session re-check applies)."""
        try:
            prev = cb.prev_record_day(hist, day)
            base = cb.read_flow_base(self.cfg.state_dir, prev)
            rows = self.broker.get_cash_flows((prev or day) - timedelta(days=cb.FLOW_LOOKBACK_DAYS))
            fl = cb.split_flows(rows, day, prev, base)
            return fl, {"before_close": fl.before, "after_close": fl.after, "carried_in": fl.carried,
                        "rows": list(fl.rows), **({} if base is not None else {"baseline": "none"})}
        except Exception as e:  # noqa: BLE001 - can't read = net nothing
            return None, {"status": "unreadable", "error": f"{type(e).__name__}: {e}"[:300],
                          "note": "nothing netted: the comparisons are the unadjusted ones (fail closed)"}

    # -------------------------------------------------------------- hard caps on the plan
    def _final_order_checks(self, intents: list[tuple], existing: dict, positions: dict[str, float],
                            prices: dict[str, float], acct) -> list[Check]:
        cap = self.auth.file.capital_cap
        bad: list[Check] = []
        buys: dict[str, float] = {}
        sells: dict[str, float] = {}
        reserve = 0.0
        for cid, o, spec in intents:
            lp = _px(spec.limit_price)
            if spec.order_type != "limit" or lp is None:
                bad.append(Check("live_order_type", False, "abort", f"{cid}: live orders are collared limits",
                                 o.symbol))
                continue
            if not str(cid).startswith("L-"):
                bad.append(Check("live_client_id", False, "abort", f"{cid}: not a live 'L-' id", o.symbol))
            if not (math.isfinite(o.qty) and o.qty > 0):
                bad.append(Check("live_qty", False, "abort", f"{cid}: qty {o.qty}", o.symbol))
                continue
            if o.side.value == "buy":
                buys[o.symbol] = buys.get(o.symbol, 0.0) + o.qty
                if cid not in existing:
                    reserve += o.qty * lp
            else:
                sells[o.symbol] = sells.get(o.symbol, 0.0) + o.qty
        for s, q in sells.items():
            if q > positions.get(s, 0.0) + 1e-9:
                bad.append(Check("live_long_only", False, "abort", f"sell {q} > held {positions.get(s, 0.0)}", s))
        # buy orders already OPEN at the broker still spend cash (qty left x limit), as `_cash_for_buys` counts them
        held = sum(max(float(o.qty) - float(o.filled_qty or 0.0), 0.0) * (_px(o.limit_price) or prices.get(o.symbol)
                   or 0.0) for o in existing.values() if o.side == "buy" and not o.is_terminal)
        if reserve + held > acct.cash + 0.01:
            bad.append(Check("live_never_borrow", False, "abort",
                             f"buys reserve ${reserve:,.2f} at their limits + ${held:,.2f} in open buys > cash "
                             f"${acct.cash:,.2f}"))
        # the owner's kept holdings count toward the cap (audit N1). Unpriceable: a normal run already aborted in
        # `_sizing_cap`; a flatten's sell-only list never adds exposure, so they count as 0 here (final audit M1)
        post, why = self._kept_value_or_why(prices)
        if why is not None:
            if not self._standing_down():
                bad.append(Check("live_capital_cap", False, "abort", why))
            post = 0.0
        for s in set(positions) | set(buys) | set(sells):
            q = positions.get(s, 0.0) + buys.get(s, 0.0) - sells.get(s, 0.0)
            lims = [_px(spec.limit_price) or 0.0 for _c, o, spec in intents if o.symbol == s]
            post += max(q, 0.0) * max([prices.get(s) or 0.0, *lims])
        if post > cap * EXPOSURE_TOL:
            bad.append(Check("live_capital_cap", False, "abort",
                             f"post-trade holdings ${post:,.2f} > capital_cap ${cap:,.2f} × {EXPOSURE_TOL}"))
        self.report["live_caps"] = {"capital_cap": cap, "active_cap": self.auth.file.active_cap,
                                    "post_trade_holdings": post, "buy_reserve": reserve, "open_buy_reserve": held,
                                    "cash": acct.cash,
                                    "ok": not bad}
        return bad or [Check("live_hard_caps", True, "none", f"post-trade ${post:,.2f} ≤ ${cap * EXPOSURE_TOL:,.2f}")]

    # -------------------------------------------------------------- per-order gate (every order path)
    def _order_gate(self, req: OrderRequest) -> str | None:
        if not str(req.client_order_id or "").startswith("L-"):
            return f"client id {req.client_order_id!r} is not a live 'L-' id"
        lp = _px(req.limit_price)
        if req.order_type != "limit" or lp is None:
            return "live orders are collared limit orders"
        if not (math.isfinite(req.qty) and req.qty > 0):
            return f"qty {req.qty}"
        b = self.broker
        pos = b.get_positions()
        open_orders = [o for o in b.get_orders(status="open") if o.client_order_id != req.client_order_id]
        held = pos[req.symbol].qty if req.symbol in pos else 0.0
        if req.side.value == "sell":
            pending = sum(o.qty - o.filled_qty for o in open_orders if o.symbol == req.symbol and o.side == "sell")
            if req.qty + pending > held + 1e-9:
                return f"sell {req.qty} + open sells {pending} > held {held} (long-only)"
            return None
        acct = b.get_account()
        open_buys = sum((o.qty - o.filled_qty) * (o.limit_price or 0.0) for o in open_orders if o.side == "buy")
        need = req.qty * lp
        avail = acct.cash - open_buys
        if acct.order_buying_power is not None:
            avail = min(avail, acct.order_buying_power)
        if need > avail + 0.01:
            return f"buy reserves ${need:,.2f} > available ${avail:,.2f} (never borrow)"
        if self.report.get("phase") == "postopen":
            unmarked = sorted(s for s, p in pos.items() if abs(p.qty) > 1e-12 and not (
                p.market_value is not None and math.isfinite(p.market_value)))
            if unmarked:    # a missing mark is not $0: the cap can't be evaluated, so no buy (fail closed)
                return f"held {unmarked} have no market value at the broker: capital_cap can't be checked"
            mv = sum(p.market_value for p in pos.values() if p.market_value is not None) + self._kept_value()
            open_sells = sum((o.qty - o.filled_qty) * (o.limit_price or 0.0) for o in open_orders if o.side == "sell")
            post = mv + open_buys + need - open_sells
            cap = self.auth.file.capital_cap
            if post > cap * EXPOSURE_TOL:
                return f"post-trade holdings ${post:,.2f} > capital_cap ${cap:,.2f} × {EXPOSURE_TOL}"
        return None

    def _submit(self, req: OrderRequest) -> str:
        try:
            why = self._order_gate(req)
        except Exception as e:  # noqa: BLE001 - can't verify = don't send
            why = f"gate could not read the broker ({type(e).__name__}: {e})"
        if why:
            self.report.setdefault("live_gate_refused", []).append({"client_order_id": req.client_order_id,
                                                                     "why": why})
            return f"error: live pre-trade gate refused: {why}"
        return super()._submit(req)


# ====================================================================== wiring
def live_config(auth: LiveAuthorization, repo: Path, *, execute: bool, state_dir: Path, report_dir: Path,
                phase: str = "auto", slots_file: Path | None = None) -> LiveConfig:
    """The live LiveConfig: the paper shadow slot's strategy spec + the live-only settings (module doc, step 2)."""
    from alpha_bot.execution.slots import load_slots
    from alpha_bot.execution.vehicles import VehicleConfigError, parse_vehicles

    f = auth.file
    slot = load_slots(slots_file or repo / "config" / "paper_slots.yml").slot(f.paper_slot)
    if slot.strategy != f.strategy:
        raise LiveRefused(f"paper slot {slot.name} runs {slot.strategy!r}, config/live.json says {f.strategy!r}")
    policy = slot.policy()
    if policy.mode != "collar":
        raise LiveRefused(f"paper slot {slot.name} is not collared; live trades collared limit orders only")
    try:
        vehicles = parse_vehicles(f.vehicles, "config/live.json vehicles", slot.symbols)
    except VehicleConfigError as e:
        raise LiveRefused(str(e)) from None
    rcfg = RebalanceConfig(order_style=slot.order_style) if slot.order_style not in (None, "opg") else None
    return LiveConfig(strategy=f.strategy, params=dict(slot.params), execute=execute, order_policy=policy,
                      symbols=list(slot.symbols) if slot.symbols else None, lookback_sessions=slot.lookback,
                      fundamentals=slot.fundamentals, capital_cap=f.active_cap, state_dir=Path(state_dir),
                      report_dir=Path(report_dir), rebalance=rcfg, slot=LIVE_SLOT, expected_account=f.account_number,
                      universe_band=slot.universe_band, light_off_rebalance=False, cost_log=True,
                      vehicles=vehicles, phase=phase,
                      # never re-baseline to unknown positions (audit M1): an owner's manual trade halts until
                      # resolved instead of being adopted after 3 sessions and then sold to target 0; nor take a
                      # share count that merely looks like a split (1 -> 2 shares) as one: a split needs the
                      # corporate-actions feed (`LiveEngine._explain_by_corporate_action`); nor widen the turnover
                      # limit by itself after a missed decision (`catch_up_limit`): that abort waits for a person
                      safeguards=replace(SafeguardConfig(), max_turnover=None, max_stock_weight=0.10,
                                         rebaseline_after=None, split_needs_feed=True, catch_up_margin=None))


def _log(report_dir: Path, status: str, detail: str) -> None:
    try:
        p = Path(report_dir) / "runs.log"
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a") as fh:
            fh.write(f"{datetime.now(NY).isoformat(timespec='seconds')} live {status}: {detail}\n")
    except OSError:
        pass


def run_live(*, env: dict[str, str], repo: Path | str, today: date, cli_cap: float | None, execute: bool,
             state_dir: Path | str = "state/live", report_dir: Path | str = "reports/live",
             cli_strategy: str | None = None, phase: str = "auto", cache_dir: str = "data/cache/live",
             broker_factory: Callable[[LiveAuthorization], Any] | None = None,
             data_factory: Callable[[LiveAuthorization, Any], Any] | None = None,
             second_source: SecondSource | None = None, log=print) -> dict[str, Any]:
    """One live run (module doc). Returns {"status", "locks", ...}; "refused" before any broker call on a lock.
    A data source that can't be built: with the kill switch set the engine still runs on the broker alone
    (`DataUnavailable`); otherwise status "error" (fail closed, nothing sent)."""
    repo, state_dir, report_dir = Path(repo), Path(state_dir), Path(report_dir)
    locks: LockReport = check_locks(env, repo, today, cli_cap, cli_strategy)
    out: dict[str, Any] = {"locks": locks.as_dict()}
    if not locks.ok:
        why = "; ".join(f"{c.name}: {c.detail}" for c in locks.failed)
        log(f"[live] REFUSED (no broker call): {why}")
        _log(report_dir, "refused", why)
        return {**out, "status": "refused", "reason": why}
    auth = locks.authorization
    assert auth is not None
    try:
        cfg = live_config(auth, repo, execute=execute, state_dir=state_dir, report_dir=report_dir, phase=phase)
    except (LiveRefused, Exception) as e:  # noqa: BLE001 - any config problem refuses
        log(f"[live] REFUSED (config): {e}")
        _log(report_dir, "refused", f"config: {e}")
        return {**out, "status": "refused", "reason": f"config: {e}"}
    if broker_factory is None:
        from alpha_bot.execution.alpaca_live import AlpacaLiveBroker
        broker_factory = AlpacaLiveBroker
    broker = broker_factory(auth)
    from alpha_bot.execution.alpaca_live import config_problems

    try:
        acfg, araw = broker.account_configuration()
        halts, notes = config_problems(acfg, araw)
    except Exception as e:  # noqa: BLE001
        halts, notes = [f"account configuration unreadable: {type(e).__name__}: {e}"], []
    out["account_config"] = {"halts": halts, "notes": notes}
    for n in notes:
        log(f"[live] note: {n}")
    if halts:
        why = "; ".join(halts)
        log(f"[live] HALTED (account configuration; nothing sent; the next run re-checks): {why}")
        _log(report_dir, "halted", f"account configuration: {why}")
        return {**out, "status": "halted", "reason": why}
    if data_factory is None:
        from alpha_bot.data.live import AlpacaLiveData

        def data_factory(a, b):
            return AlpacaLiveData(a.settings.settings(), cache_dir=cache_dir, broker=b)
    try:
        data = data_factory(auth, broker)
    except Exception as e:  # noqa: BLE001 - audit LOW: never a crash that skips the kill switch
        why = f"data source unavailable: {type(e).__name__}: {e}"[:300]
        say = log or (lambda _m: None)
        if not kill_switch(state_dir):
            # nothing to do without prices: fail closed, clearly (the next scheduled run retries)
            say(f"[live] ERROR (nothing sent; the next run retries): {why}")
            _log(report_dir, "error", why)
            return {**out, "status": "error", "error": why}
        # the kill switch needs only the broker: `halt` cancels the day's own resting orders, `flatten` sells what
        # is held at the broker's marks (`LiveEngine._flatten_prices`); every price lookup fails with this reason
        say(f"[live] {why}; the kill switch runs on the broker alone")
        data = DataUnavailable(why)
    rep = LiveModeEngine(cfg, broker, data, log=log, live_auth=auth, second_source=second_source).run()
    return {**out, **rep}


def main_live(a) -> int:
    """`python -m alpha_bot.execution.live --live ...` (argparse namespace from live.build_parser)."""
    env = dict(os.environ)      # never .env: live keys are never on the Mac (GO_LIVE Part C)
    if a.slot or a.params or a.symbols or a.now or getattr(a, "vehicles", None) or a.assume_cash_buying_power:
        print("[live] REFUSED: --slot/--params/--symbols/--now/--vehicles/--assume-cash-buying-power are paper "
              "options; the live spec comes from config/live.json")
        return 2
    rep = run_live(env=env, repo=Path.cwd(), today=datetime.now(NY).date(), cli_cap=a.capital_cap,
                   execute=bool(a.execute), state_dir=a.state_dir or "state/live",
                   report_dir=a.report_dir or "reports/live", cli_strategy=a.strategy, phase=a.phase,
                   cache_dir=a.cache_dir)
    print(f"[live] status={rep.get('status')} fill={rep.get('fill_date')} orders={len(rep.get('orders', []))}"
          + (f" reason={rep.get('reason')}" if rep.get("reason") else ""))
    if rep.get("status") == "refused":
        return 2
    if (rep.get("account_config") or {}).get("halts"):
        return 3
    return 1 if rep.get("status") == "error" else 0
