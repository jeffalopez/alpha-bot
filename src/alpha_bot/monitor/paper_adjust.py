"""Paper-broker adjustments: what a LIVE Alpaca account would show that the PAPER account doesn't (measurement only).

    python -m alpha_bot.monitor.paper_adjust --root <paper-reports> [--slot slotN] [--today YYYY-MM-DD] [--dry-run]

Alpaca paper differs from live in ways that bias every paper-vs-research and paper-vs-paper comparison
(research/topics/broker-alpaca-live.md "Paper vs live: every difference"). This module puts a number on the ones
that can be measured and writes, per slot, ``reports/paper_adjust/<slot>.json``:

- **Cash dividends paper never pays** (Alpaca docs: "Paper trading account does NOT simulate dividends"). For each
  held symbol's ex-date ``t``: shares held at the close of the previous session × the cash dividend per share
  (Yahoo's chart API events, the free source the repo's total-return research uses; ex-date keyed, so point in
  time). Accrued on the ex-date, as total-return series and the forward exam (prereg §4) do; a live account
  credits it on the pay date. The per-share amount and the share count are **frozen** in the ledger the first
  time they are accrued (a later retroactive split adjustment by the source doesn't rewrite history).
- **Regulatory fees paper never charges** (docs: "Regulatory fees" not accounted for): SEC Section 31 and FINRA
  TAF on every sell fill at the rate in force on the fill date (`fee_schedule`; TAF paused 2026-10-01 → 12-31),
  rounded up to the cent per order (Alpaca rounds the day's total: per-order rounding is conservative). CAT fees
  are not modeled (Alpaca's schedule gives no per-share rate; C).
- **Splits paper never applies** (Alpaca staff, forum 2026-03-14 / 2026-07-15: "paper accounts do not implement
  any corporate actions such as stock splits or dividends"): after a split ex-date the paper position keeps its
  pre-split share count at the post-split price, so paper equity falls by (1 − 1/ratio) of that position. The
  ledger books the shares a live account would hold that paper doesn't (``owed`` shares, negative for a reverse
  split) and values them at each later close. Every split is also a note: the engine then sees a smaller position
  than live would, which is a trading-path artifact this module only reports.
- **Auction-expiry artifacts** (A, read-only probes 2026-11-02): paper has no opening/closing auction; 229 of 238
  OPG limit buys and the lab's CLS market buys (QQQ 0/43, TLT 0/365, IWM 78/106) expired. Counted per slot from
  the lab state / execution telemetry (``paper_artifact`` column) so fill statistics can be read without them.

Series per session (``series``): ``raw`` = the paper broker's own equity (never altered: broker state and the
engine's records are untouched), ``ca_adjusted`` = raw + dividends + split value (what the forward exam's
"dividend-adjusted paper equity" means), ``adjusted`` = ca_adjusted − live fees (the live-account equivalent,
used by the control comparisons and the expected-range bands). Every slot, including the control
slot9 and the day labs, goes through the same code path (`build_slot`), so comparisons stay like-for-like.

Holdings at each close come from, in order: the monitor's after-close broker snapshot
(``reports/monitor/<slot>/close_positions.json``, `record_close_positions`), the engine's next-morning report
(pre-trade positions), or holdings implied by the fills (day labs: from flat). A dividend whose holdings are
unknown is not accrued and is listed in ``notes``.

Safety: no broker call, no order, no flag, no engine state; a failure is a note, never a failed job.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import time
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol
from zoneinfo import ZoneInfo

import pandas as pd

from alpha_bot.backtest.small_account import FeeSchedule, _ceil_cent

NY = ZoneInfo("America/New_York")
VERSION = 1
LEDGER_DIR = ("reports", "paper_adjust")
SNAPSHOT_NAME = "close_positions.json"
SNAPSHOT_KEEP = 400                       # close snapshots kept per slot (sessions)
DAYLAB_ROLE = "daylab"
AUCTION_TIFS = ("opg", "cls")
EXPIRED = ("expired", "canceled", "done_for_day")
SOURCE = "Yahoo chart API events (div, split), ex-date keyed; frozen in this ledger at first accrual"

# ------------------------------------------------------------------------------------------- live fee schedule
SEC_FROM = date(2026, 4, 4)               # SEC fee rate advisory 2026-2: $20.60 per $1M of sales ($0 before)
SEC_RATE = 20.60e-6
TAF_2026 = (0.000195, 9.79)               # FINRA TAF per share sold, cap per trade: 2026, and held for 2027-2028
# SR-FINRA-2026-020 (read 2026-12-20): "from January 1, 2027 through December 31, 2028, fees would remain at 2026
# rates"; the later steps of SR-FINRA-2024-019 each move two years out
TAF_STEPS = ((2031, (0.000249, 12.50)), (2030, (0.000240, 12.05)), (2029, (0.000232, 11.61)))
TAF_PAUSE = (date(2026, 10, 1), date(2026, 12, 31))   # SR-FINRA-2026-021


def fee_schedule(d: date) -> FeeSchedule:
    """The regulatory fees a live Alpaca account pays on a sell filled on `d` (research/topics/
    leverage-costs-taxes.md, broker-alpaca-live.md; re-verify by 2027-01-31)."""
    taf, cap = next((r for y, r in TAF_STEPS if d.year >= y), TAF_2026)
    if TAF_PAUSE[0] <= d <= TAF_PAUSE[1]:
        taf = 0.0
    return FeeSchedule(sec_rate=SEC_RATE if d >= SEC_FROM else 0.0, taf_per_share=taf, taf_cap=cap)


def live_fees(fills: Iterable[dict]) -> list[dict]:
    """One row per sell fill: SEC + TAF a live account would be charged (rounded up to the cent each)."""
    out = []
    for f in fills:
        if f.get("side") != "sell":
            continue
        q, px = _num(f.get("qty")), _num(f.get("price"))
        if not q or not px or q <= 0 or px <= 0:
            continue
        d = date.fromisoformat(str(f["date"])[:10])
        fs = fee_schedule(d)
        sec = _ceil_cent(q * px * fs.sec_rate)
        taf = _ceil_cent(min(q * fs.taf_per_share, fs.taf_cap))
        out.append({"date": str(d), "symbol": f.get("symbol"), "qty": q, "price": px, "sec": sec, "taf": taf,
                    "total": round(sec + taf, 2), "id": f.get("id")})
    return out


# ------------------------------------------------------------------------------------------------- helpers
def _num(x: Any) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _read(p: Path) -> Any:
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def _save(p: Path, obj: Any) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, sort_keys=True, default=str) + "\n")
    tmp.replace(p)


def ledger_path(root: Path | str, slot: str) -> Path:
    return Path(root).joinpath(*LEDGER_DIR, f"{slot}.json")


def snapshot_path(root: Path | str, slot: str) -> Path:
    return Path(root) / "reports" / "monitor" / slot / SNAPSHOT_NAME


def _et_date(ts: Any) -> str | None:
    if not ts:
        return None
    try:
        t = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return str(ts)[:10]
    if t.tzinfo is None:
        t = t.replace(tzinfo=UTC)
    return str(t.astimezone(NY).date())


# --------------------------------------------------------------------------------------- monitor-side snapshot
def record_close_positions(root: Path | str, slot: str, day: date, positions: dict[str, Any]) -> Path:
    """The per-slot monitor, after the close: the broker's share counts (read-only, already fetched)."""
    p = snapshot_path(root, slot)
    doc = _read(p) or {}
    snaps = doc.get("snapshots") if isinstance(doc.get("snapshots"), dict) else {}
    def qty(v: Any) -> float:
        if isinstance(v, dict):
            return float(v.get("qty") or 0.0)
        return float(getattr(v, "qty", v) or 0.0)

    snaps[str(day)] = {s: qty(v) for s, v in sorted((positions or {}).items())}
    keep = sorted(snaps)[-SNAPSHOT_KEEP:]
    _save(p, {"version": VERSION, "note": "broker positions after the close (monitor/paper_adjust.py)",
              "snapshots": {k: snaps[k] for k in keep}})
    return p


# -------------------------------------------------------------------------------------- corporate-action data
class ActionSource(Protocol):
    def fetch(self, symbols: list[str], start: date, end: date) -> tuple[dict[str, dict], dict[str, str]]:
        """symbol → {"dividends": Series ex_date→$/share, "splits": Series ex_date→new shares per old share,
        "close": Series session→close}; and symbol → error for the ones that failed."""
        ...


class YahooActions:
    """Yahoo's free chart API (no key): dividends and splits by ex-date, plus daily closes. Parallel, budgeted."""

    URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"

    def __init__(self, session=None, workers: int = 8, timeout: float = 10.0, budget_s: float = 60.0) -> None:
        import requests

        self.session = session or requests.Session()
        self.workers, self.timeout, self.budget_s = workers, timeout, budget_s

    def one(self, symbol: str, start: date, end: date) -> dict:
        from alpha_bot.data.longhist import USER_AGENT

        p1 = int(datetime.combine(start, datetime.min.time(), UTC).timestamp())
        p2 = int(datetime.combine(end + timedelta(days=1), datetime.min.time(), UTC).timestamp())
        r = self.session.get(self.URL.format(symbol=symbol.replace(".", "-")),
                             params={"period1": p1, "period2": p2, "interval": "1d", "events": "div,split"},
                             headers={"User-Agent": USER_AGENT}, timeout=self.timeout)
        r.raise_for_status()
        j = r.json()["chart"]
        if j.get("error") or not j.get("result"):
            raise ValueError(f"Yahoo has no data for {symbol!r}")
        return parse_yahoo_actions(j["result"][0])

    def fetch(self, symbols, start, end):
        got: dict[str, dict] = {}
        errors: dict[str, str] = {}
        syms = sorted(set(symbols))
        deadline = time.monotonic() + self.budget_s
        ex = ThreadPoolExecutor(max_workers=max(1, self.workers))
        futs = {ex.submit(self.one, s, start, end): s for s in syms}
        try:
            for f in as_completed(futs, timeout=max(0.0, deadline - time.monotonic())):
                try:
                    got[futs[f]] = f.result()
                except Exception as e:  # noqa: BLE001 - per symbol, recorded
                    errors[futs[f]] = f"{type(e).__name__}: {e}"[:200]
        except TimeoutError:
            pass
        finally:
            ex.shutdown(wait=False, cancel_futures=True)
        for s in syms:
            if s not in got and s not in errors:
                errors[s] = "skipped: time budget"
        return got, errors


def parse_yahoo_actions(result: dict) -> dict:
    """Yahoo chart JSON ("result"[0]) → {"dividends", "splits", "close"} keyed by exchange-local session date."""
    tz = (result.get("meta") or {}).get("exchangeTimezoneName", "America/New_York")

    def day(ts: Any) -> pd.Timestamp:
        return pd.Timestamp(int(ts), unit="s", tz="UTC").tz_convert(tz).normalize().tz_localize(None)

    ev = result.get("events") or {}
    divs = pd.Series({day(v["date"]): float(v["amount"]) for v in (ev.get("dividends") or {}).values()
                      if _num(v.get("amount"))}, dtype=float)
    spl = {}
    for v in (ev.get("splits") or {}).values():
        n, d = _num(v.get("numerator")), _num(v.get("denominator"))
        if n and d and n > 0 and d > 0 and abs(n / d - 1) > 1e-9:
            spl[day(v["date"])] = n / d
    ts = result.get("timestamp") or []
    q = ((result.get("indicators") or {}).get("quote") or [{}])[0]
    closes = pd.Series([_num(x) for x in (q.get("close") or [None] * len(ts))],
                       index=pd.DatetimeIndex([day(t) for t in ts]), dtype=float).dropna()
    closes = closes[~closes.index.duplicated(keep="last")]
    return {"dividends": divs.groupby(level=0).sum().sort_index(), "splits": pd.Series(spl, dtype=float).sort_index(),
            "close": closes.sort_index()}


class StaticActions:
    """Offline source (tests, replays): {symbol: {"dividends": {date: $}, "splits": {date: ratio},
    "close": {date: px}}}."""

    def __init__(self, table: dict[str, dict]) -> None:
        self.table = table

    def fetch(self, symbols, start, end):
        out = {}
        for s in symbols:
            t = self.table.get(s)
            if t is None:
                continue
            out[s] = {k: pd.Series({pd.Timestamp(d): float(v) for d, v in (t.get(k) or {}).items()}, dtype=float)
                      .sort_index() for k in ("dividends", "splits", "close")}
        return out, {}


# ------------------------------------------------------------------------------------------ slot record readers
def _lab_state(root: Path, slot: str) -> dict:
    st = _read(Path(root) / "state" / slot / "daylab.json")
    return st if isinstance(st, dict) else {}


def raw_equity(root: Path | str, slot) -> pd.Series:
    """The paper broker's own end-of-day equity per session (engine `equity_log`; a lab's pm value)."""
    if slot.role == DAYLAB_ROLE:
        log = _lab_state(Path(root), slot.name).get("equity_log") or {}
    else:
        from alpha_bot.monitor.records import load_records

        log = (load_records(root, slot.strategy, slot.name).state or {}).get("equity_log") or {}
    pts = {}
    for k, v in log.items():
        x = v.get("pm", v.get("am")) if isinstance(v, dict) else v
        x = _num(x)
        if x is not None:
            pts[pd.Timestamp(k)] = x
    return pd.Series(pts, dtype=float).sort_index()


def slot_fills(root: Path | str, slot) -> list[dict]:
    """Every fill of the slot: {date (ET fill date), symbol, side, qty, price, id}, deduplicated by order id."""
    root = Path(root)
    out: dict[str, dict] = {}
    if slot.role == DAYLAB_ROLE:
        for o in _lab_state(root, slot.name).get("orders") or []:
            q, px = _num(o.get("filled_qty")), _num(o.get("fill_px"))
            if q and q > 0 and px:
                d = _et_date(o.get("filled_at")) or o.get("session")
                out[str(o.get("cid") or o.get("order_id") or len(out))] = {
                    "date": d, "symbol": o.get("symbol"), "side": o.get("side"), "qty": q, "price": px,
                    "id": o.get("cid")}
        return sorted(out.values(), key=lambda f: (str(f["date"]), str(f["id"])))
    from alpha_bot.monitor.records import load_records

    st = load_records(root, slot.strategy, slot.name).state or {}
    for f in st.get("shadow_fills") or []:
        q = _num(f.get("qty"))
        px = _num(f.get("price")) or ((_num(f.get("notional")) or 0) / q if q else None)
        if q and q > 0 and px:
            out[str(f.get("client_order_id") or len(out))] = {
                "date": f.get("fill_date"), "symbol": f.get("symbol"), "side": f.get("side"), "qty": q, "price": px,
                "id": f.get("client_order_id")}
    csvp = root / "reports" / slot.name / "execution.csv"
    if csvp.exists():
        with csvp.open(newline="") as fh:
            for r in csv.DictReader(fh):
                q, px = _num(r.get("filled_qty")), _num(r.get("fill_price"))
                cid = r.get("client_order_id")
                if q and q > 0 and px and cid not in out:
                    out[cid] = {"date": _et_date(r.get("filled_at")) or r.get("fill_date"), "symbol": r.get("symbol"),
                                "side": r.get("side"), "qty": q, "price": px, "id": cid}
    return sorted(out.values(), key=lambda f: (str(f["date"]), str(f["id"])))


def auction_expiries(root: Path | str, slot) -> dict[str, Any]:
    """Auction-only (OPG/CLS) orders the paper broker expired with nothing or only part filled."""
    rows = []
    if slot.role == DAYLAB_ROLE:
        for o in _lab_state(Path(root), slot.name).get("orders") or []:
            rows.append({"date": o.get("session"), "symbol": o.get("symbol"), "tif": str(o.get("tif") or "").lower(),
                         "status": str(o.get("status") or ""), "qty": _num(o.get("qty")) or 0.0,
                         "filled": _num(o.get("filled_qty")) or 0.0, "id": o.get("cid")})
    else:
        csvp = Path(root) / "reports" / slot.name / "execution.csv"
        if csvp.exists():
            with csvp.open(newline="") as fh:
                for r in csv.DictReader(fh):
                    if r.get("submitted") in ("False", "false", "0", ""):
                        continue
                    rows.append({"date": r.get("fill_date"), "symbol": r.get("symbol"),
                                 "tif": str(r.get("tif") or "").lower(), "status": str(r.get("status") or ""),
                                 "qty": _num(r.get("submitted_qty")) or 0.0, "filled": _num(r.get("filled_qty")) or 0.0,
                                 "id": r.get("client_order_id")})
    auc = [r for r in rows if r["tif"] in AUCTION_TIFS]
    exp = [r for r in auc if is_auction_expiry(r["tif"], r["status"], r["qty"], r["filled"])]
    return {"auction_orders": len(auc), "expired": len(exp), "expired_zero_fill": sum(r["filled"] <= 1e-9 for r in exp),
            "expired_partial": sum(r["filled"] > 1e-9 for r in exp),
            "orders": [{k: r[k] for k in ("date", "symbol", "tif", "qty", "filled", "id")} for r in exp[-50:]]}


def is_auction_expiry(tif: Any, status: Any, qty: Any, filled: Any) -> bool:
    """An OPG/CLS order that expired (or was canceled at the auction) with less than its quantity filled."""
    q, f = _num(qty) or 0.0, _num(filled) or 0.0
    return str(tif or "").lower() in AUCTION_TIFS and str(status or "").lower() in EXPIRED and f < q - 1e-9


# -------------------------------------------------------------------------------------------- holdings at closes
def start_from_baseline(baseline: dict | None, fills: list[dict]) -> dict[str, float]:
    """Holdings before the first fill, from the engine's `baseline` (the broker's share count at a run's pre-open
    reconciliation, so it already includes every fill dated before its `as_of` day): baseline − Σ those signed
    fills. Feeding the baseline itself to `holdings_from_fills` would count every fill twice."""
    b = (baseline or {}).get("positions") or {}
    cut = str((baseline or {}).get("as_of") or "9999-12-31")[:10]
    h = {s: float(q) for s, q in b.items()}
    for f in fills:
        if str(f["date"]) < cut:
            h[f["symbol"]] = h.get(f["symbol"], 0.0) - (1.0 if f["side"] == "buy" else -1.0) * float(f["qty"])
    return {s: q for s, q in h.items() if abs(q) > 1e-9}


def holdings_from_fills(fills: list[dict], start: dict[str, float] | None = None) -> Callable[[str], dict]:
    """Close-of-day holdings implied by `start` + every fill dated ≤ that day."""
    def at(day: str) -> dict[str, float]:
        h = dict(start or {})
        for f in fills:
            if str(f["date"]) <= day:
                h[f["symbol"]] = h.get(f["symbol"], 0.0) + (1.0 if f["side"] == "buy" else -1.0) * float(f["qty"])
        return {s: q for s, q in h.items() if abs(q) > 1e-9}
    return at


class Holdings:
    """Shares held at the close of a session, from the best available source (see module docstring)."""

    def __init__(self, root: Path | str, slot, fills: list[dict]) -> None:
        self.slot = slot
        self.snaps: dict[str, dict[str, float]] = {}
        self.morning: dict[str, dict[str, float]] = {}
        snap = _read(snapshot_path(root, slot.name)) or {}
        if isinstance(snap.get("snapshots"), dict):
            self.snaps = {k: {s: float(q) for s, q in v.items()} for k, v in snap["snapshots"].items()}
        base: dict[str, float] | None = None
        if slot.role == DAYLAB_ROLE:
            base = {}                                  # labs start flat and record every order
        else:
            from alpha_bot.monitor.records import load_records

            rec = load_records(root, slot.strategy, slot.name)
            for k, r in rec.reports.items():
                pos = r.get("positions")
                if isinstance(pos, dict):
                    self.morning[k] = {s: float(p.get("qty") or 0.0) for s, p in pos.items() if isinstance(p, dict)}
            bl = (rec.state or {}).get("baseline") or {}
            if isinstance(bl.get("positions"), dict) and (rec.state or {}).get("shadow_fills"):
                base = start_from_baseline(bl, fills)
        self.implied = holdings_from_fills(fills, base) if base is not None else None

    def broker_qty_after(self, symbol: str, day: str) -> float | None:
        """The broker's own share count on/after `day` (snapshot of `day`'s close, else the next morning report),
        to see whether the paper broker applied a split itself. None when neither exists yet."""
        if day in self.snaps:
            return self.snaps[day].get(symbol, 0.0)
        later = sorted(k for k in self.morning if k > day)
        return self.morning[later[0]].get(symbol, 0.0) if later else None

    def at_close(self, prev_session: str, next_session: str) -> tuple[dict[str, float] | None, str]:
        if prev_session in self.snaps:
            return self.snaps[prev_session], "broker snapshot after the close"
        if next_session in self.morning:
            return self.morning[next_session], "engine report before the next open"
        if self.implied is not None:
            return self.implied(prev_session), "implied by the fills"
        return None, "unknown"


# --------------------------------------------------------------------------------------------- the computation
def _sessions_between(a: date, b: date) -> list[date]:
    from alpha_bot.monitor.records import sessions

    return sessions(a, b)[0]


def build_slot(root: Path | str, slot, today: date, actions: ActionSource | None,
               prior: dict | None = None) -> dict[str, Any]:
    """The adjustment ledger of one slot (pure apart from reading the slot's files and calling `actions`)."""
    root = Path(root)
    raw = raw_equity(root, slot)
    fills = [f for f in slot_fills(root, slot)
             if f.get("date") and f.get("symbol") and f.get("side") in ("buy", "sell")]
    hold = Holdings(root, slot, fills)
    notes: list[str] = []
    out: dict[str, Any] = {"version": VERSION, "slot": slot.name, "role": slot.role, "strategy": slot.strategy,
                           "as_of": str(today), "source": SOURCE, "dividends": [], "splits": [], "fees": [],
                           "series": {}, "notes": notes}
    out["auction"] = auction_expiries(root, slot)
    if raw.empty:
        out["totals"] = totals(out, raw)
        notes.append("no paper equity yet")
        return out
    first, last = raw.index[0].date(), min(raw.index[-1].date(), today)
    cal = [d for d in _sessions_between(first - timedelta(days=10), today) if d <= today]
    prev_of = {str(cal[i]): str(cal[i - 1]) for i in range(1, len(cal))}
    symbols: set[str] = set()
    for f in fills:
        symbols.add(f["symbol"])
    for v in list(hold.snaps.values()) + list(hold.morning.values()):
        symbols |= set(v)
    frozen = {(d["symbol"], d["ex_date"]): d for d in (prior or {}).get("dividends") or []
              if d.get("holdings_source") != "unknown"}
    frozen_splits = {(s["symbol"], s["ex_date"]): s for s in (prior or {}).get("splits") or []}
    data: dict[str, dict] = {}
    if symbols and actions is not None:
        try:
            data, errs = actions.fetch(sorted(symbols), first - timedelta(days=5), today)
            for s, e in sorted(errs.items()):
                notes.append(f"{s}: corporate-action data unavailable ({e}); nothing accrued for it this run")
        except Exception as e:  # noqa: BLE001 - measurement only
            notes.append(f"corporate-action source failed ({type(e).__name__}: {e})"[:300])
    elif symbols:
        notes.append("no corporate-action source (offline run): only previously frozen entries are used")
    # events: (ex_date, symbol, kind, value), in date order; splits before dividends on the same day
    events: list[tuple[str, int, str, float]] = []
    for s, t in data.items():
        for d, v in (t.get("splits") if t.get("splits") is not None else pd.Series(dtype=float)).items():
            events.append((str(pd.Timestamp(d).date()), 0, s, float(v)))
        for d, v in (t.get("dividends") if t.get("dividends") is not None else pd.Series(dtype=float)).items():
            events.append((str(pd.Timestamp(d).date()), 1, s, float(v)))
    for (s, d), e in frozen_splits.items():
        events.append((d, 0, s, float(e["ratio"])))
    for (s, d), e in frozen.items():
        events.append((d, 1, s, float(e["per_share"])))
    seen: set[tuple[str, int, str]] = set()
    owed: dict[str, float] = {}
    for d, kind, s, v in sorted(events):
        key = (d, kind, s)
        if key in seen or d <= str(first) or d > str(last) or d not in prev_of:
            continue
        seen.add(key)
        h, src = hold.at_close(prev_of[d], d)
        if kind == 0:
            if (s, d) in frozen_splits:
                e = dict(frozen_splits[(s, d)])
            else:
                q = None if h is None else h.get(s, 0.0)
                if q is None:
                    notes.append(f"{s} split {v:g}:1 on {d}: holdings unknown, not booked")
                    continue
                if abs(q + owed.get(s, 0.0)) <= 1e-9:
                    continue
                after = hold.broker_qty_after(s, d)
                if after is not None and abs(after - (q + owed.get(s, 0.0)) * v) <= 0.01 * abs(q * v):
                    notes.append(f"{s} split {v:g}:1 on {d}: the paper broker applied it (share count changed), "
                                 "nothing booked")
                    continue
                e = {"symbol": s, "ex_date": d, "ratio": v, "paper_qty": q,
                     "owed_new": (q + owed.get(s, 0.0)) * v - q - owed.get(s, 0.0), "holdings_source": src}
            owed[s] = owed.get(s, 0.0) + float(e["owed_new"])
            e["owed_after"] = owed[s]
            out["splits"].append(e)
            notes.append(f"{s}: {e['ratio']:g}-for-1 split on {d} that the paper broker does not apply; "
                         f"{e['owed_new']:+.4f} shares booked (reset or re-check the account; the engine sees the "
                         "un-split position)")
            continue
        if (s, d) in frozen:
            out["dividends"].append(dict(frozen[(s, d)]))
            continue
        if h is None:
            out["dividends"].append({"symbol": s, "ex_date": d, "per_share": v, "qty": None, "amount": 0.0,
                                     "holdings_source": "unknown"})
            notes.append(f"{s} dividend ${v:g} on {d}: holdings at the {prev_of[d]} close unknown, not accrued")
            continue
        q = h.get(s, 0.0) + owed.get(s, 0.0)
        if q <= 1e-9:
            continue
        out["dividends"].append({"symbol": s, "ex_date": d, "per_share": v, "qty": round(q, 6),
                                 "amount": round(q * v, 2), "holdings_source": src})
    out["fees"] = live_fees(f for f in fills if str(first) <= str(f["date"])[:10] <= str(last))
    out["series"] = series(raw, out, data)
    out["totals"] = totals(out, raw)
    return out


def series(raw: pd.Series, led: dict, data: dict[str, dict]) -> dict[str, dict]:
    """Per session: raw, cumulative dividends, fees and the value of split shares owed; adjusted equity."""
    out = {}
    for t, r in raw.items():
        d = str(t.date())
        div = sum(x["amount"] for x in led["dividends"] if x["ex_date"] <= d)
        fee = sum(x["total"] for x in led["fees"] if x["date"] <= d)
        owed: dict[str, float] = {}
        for x in led["splits"]:
            if x["ex_date"] <= d:
                owed[x["symbol"]] = float(x["owed_after"])
        sv = 0.0
        for s, q in owed.items():
            c = (data.get(s) or {}).get("close")
            px = None
            if c is not None and len(c):
                c = c[c.index <= t]
                px = float(c.iloc[-1]) if len(c) else None
            sv += q * (px or 0.0)
        ca = r + div + sv
        out[d] = {"raw": round(r, 2), "dividends": round(div, 2), "fees": round(fee, 2), "split_value": round(sv, 2),
                  "ca_adjusted": round(ca, 2), "adjusted": round(ca - fee, 2)}
    return out


def totals(led: dict, raw: pd.Series) -> dict[str, Any]:
    s = led.get("series") or {}
    ks = sorted(s)
    out: dict[str, Any] = {"dividends": round(sum(x["amount"] for x in led["dividends"]), 2),
                           "fees": round(sum(x["total"] for x in led["fees"]), 2),
                           "split_value": s[ks[-1]]["split_value"] if ks else 0.0,
                           "dividends_unknown": sum(x.get("holdings_source") == "unknown" for x in led["dividends"]),
                           "splits": len(led["splits"]), "days": max(len(ks) - 1, 0),
                           "start": ks[0] if ks else None, "end": ks[-1] if ks else None}
    if len(ks) >= 2 and s[ks[0]]["raw"] > 0:
        b = s[ks[0]]
        for k in ("raw", "ca_adjusted", "adjusted"):
            out[f"{k}_return"] = round(s[ks[-1]][k] / b[k] - 1, 8)
    return out


def adjusted_series(root: Path | str, slot_name: str, field: str = "adjusted") -> pd.Series | None:
    """A slot's adjusted equity from its ledger (None if no ledger yet). `field`: raw | ca_adjusted | adjusted."""
    led = _read(ledger_path(root, slot_name))
    if not isinstance(led, dict) or not led.get("series"):
        return None
    return pd.Series({pd.Timestamp(k): float(v[field]) for k, v in led["series"].items() if v.get(field) is not None},
                     dtype=float).sort_index()


def summary(led: dict | None) -> dict[str, Any] | None:
    """health.json block + a one-line summary."""
    if not isinstance(led, dict):
        return None
    t = led.get("totals") or {}
    return {"as_of": led.get("as_of"), "through": t.get("end"),     # `through`: the ledger's last equity date
            "dividends": t.get("dividends", 0.0), "fees": t.get("fees", 0.0),
            "split_value": t.get("split_value", 0.0), "splits": t.get("splits", 0),
            "raw_return": t.get("raw_return"), "adjusted_return": t.get("adjusted_return"),
            "ca_adjusted_return": t.get("ca_adjusted_return"), "auction": {
                k: (led.get("auction") or {}).get(k) for k in ("auction_orders", "expired", "expired_zero_fill",
                                                               "expired_partial")},
            "line": plain_line(led), "notes": (led.get("notes") or [])[:10]}


def _usd(x: float) -> str:
    return f"${x:,.2f}" if abs(x) < 100 else f"${x:,.0f}"


def plain_line(led: dict) -> str:
    """'includes $12.40 of dividends the paper broker didn't pay, minus $0.31 of fees a real account would pay'."""
    t = led.get("totals") or {}
    div, fee, sv = float(t.get("dividends") or 0.0), float(t.get("fees") or 0.0), float(t.get("split_value") or 0.0)
    parts = [f"includes {_usd(div)} of dividends the paper broker didn't pay"]
    if fee >= 0.005:
        parts.append(f"minus {_usd(fee)} of fees a real account would pay")
    if abs(sv) >= 0.005 or t.get("splits"):
        parts.append(f"{'plus' if sv >= 0 else 'minus'} {_usd(abs(sv))} for a stock split paper didn't apply")
    a = led.get("auction") or {}
    if a.get("expired"):
        parts.append(f"{a['expired']} of {a['auction_orders']} auction orders expired on paper (no real auction)")
    return "; ".join(parts)


# ------------------------------------------------------------------------------------------------------ runner
def run_all(root: Path | str, cfg, today: date, actions: ActionSource | None, write: bool = True,
            only: str | None = None, log: Callable[[str], None] = print) -> dict[str, dict]:
    """Every slot through the same code path (control and labs included). Never raises."""
    root = Path(root)
    out = {}
    for name, slot in cfg.slots.items():
        if only and name != only:
            continue
        try:
            prior = _read(ledger_path(root, name))
            led = build_slot(root, slot, today, actions, prior if isinstance(prior, dict) else None)
            if write and (led.get("series") or ledger_path(root, name).exists()):
                _save(ledger_path(root, name), led)
            out[name] = led
        except Exception as e:  # noqa: BLE001 - measurement only, never fails the job
            log(f"[paper_adjust] {name}: failed ({type(e).__name__}: {e})"[:300])
            out[name] = {"slot": name, "error": f"{type(e).__name__}: {e}"[:300]}
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", required=True)
    p.add_argument("--slots-file", default=None)
    p.add_argument("--slot", default=None)
    p.add_argument("--today", default=None)
    p.add_argument("--offline", action="store_true", help="no network: only frozen ledger entries")
    p.add_argument("--dry-run", action="store_true")
    a = p.parse_args(argv)
    from alpha_bot.execution.slots import load_slots

    today = date.fromisoformat(a.today) if a.today else datetime.now(NY).date()
    res = run_all(Path(a.root), load_slots(a.slots_file), today, None if a.offline else YahooActions(),
                  write=not a.dry_run, only=a.slot)
    for name, led in res.items():
        print(f"[paper_adjust] {name}: " + (led.get("error") or plain_line(led)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
