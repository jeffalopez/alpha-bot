"""Execution telemetry: per-order execution-quality records for every paper slot (pure observation).

Why: the go-live gate G3 / forward exam A4–A5 (docs/GO_LIVE.md, research/prereg/forward_exam_2026-11.md §5) judge
implementation shortfall: the notional-weighted mean fill vs the OFFICIAL open must be ≤ 5 bps and every fill
worse than 25 bps must be explained in writing. This module records what is needed to judge that, per order.

Two phases, both append/merge-only and idempotent on reruns (keyed by client order id):

1. **Submission** (engine, execute runs only; ``record_submissions``): decision date/time and decision price (the
   prior close the order was sized at), the latest quote at submission (bid/ask/mid/spread, quote timestamp and
   its staleness), the submit and ack timestamps, limit and collar, planned vs submitted quantity and the reason
   for any resize or skip (``bp_clipped``, ``whole_only``, ``deferred``, ``error``). Stored in
   ``reports/<slot>/execution.json`` (``orders`` by client order id). Nothing goes into the engine's state.
2. **Fill join** (``finalize``; the monitor after the fill session's close, else the engine's next run, whichever
   comes first): broker fill price/qty, broker submit/fill timestamps, partial / zero / clipped flags, the
   official opening auction price (raw SIP daily open, as the day labs and the shadow test use) and the
   implementation shortfall vs the decision price, vs the official open and vs the quote mid. One row per order
   is appended to ``reports/<slot>/execution.csv``; fills worse than 25 bps vs the open are listed in
   ``reports/<slot>/fill_explanations_needed.md`` (explained = its client order id appears in ISSUES.md or
   docs/history, the forward exam's A5 rule).

Sign convention (as costlog.py / shadow.py): positive bps = worse for us (paid more on a buy, got less on a sell).
1 bp = 1 cent per $100 traded.

Safety: every function here is called inside ``try`` by its callers; telemetry never changes an order, a size,
a timing or a decision, and a failure is a note in the run report / monitor log, never a failed run.
Caveat: Alpaca paper fills are simulated from quotes (no real auction, no impact), so live may differ.
"""
from __future__ import annotations

import csv
import json
import math
import os
import tempfile
from collections.abc import Iterable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

CSV_NAME = "execution.csv"
JSON_NAME = "execution.json"
EXPLAIN_NAME = "fill_explanations_needed.md"
A4_BPS = 5.0                 # G3 / forward exam A4: notional-weighted shortfall vs the official open
A5_BPS = 25.0                # G3 / A5: any single fill worse than this needs a written explanation
OPEN_WAIT_DAYS = 5           # a filled order whose official open is still missing after this: row without it
MAX_OPEN_DATES = 3           # monitor: official-open requests per run (one daily-bars call per fill date)
JSON_KEEP_DAYS = 400         # execution.json drops final records older than this (execution.csv keeps all)
MAX_LOOKUPS = 60             # monitor: broker order lookups per run
PAPER_CAVEAT = "paper fills are simulated by Alpaca (no real auction, no market impact)"

COLUMNS = [
    "slot", "strategy", "fill_date", "decision_date", "client_order_id", "symbol", "side", "leg", "order_type",
    "tif", "policy", "collar_pct", "limit_price", "planned_qty", "submitted_qty", "filled_qty", "fill_ratio",
    "fill_price", "notional", "status", "submit_status", "submitted", "partial", "zero_fill", "clipped",
    "resize_reason", "decision_price", "decided_at", "quote_bid", "quote_ask", "quote_mid", "spread_bps",
    "quote_ts", "quote_staleness_s", "submit_ts", "ack_ts", "ack_latency_ms", "broker_submitted_at", "filled_at",
    "fill_after_submit_s", "official_open", "open_vs_decision_bps", "is_vs_decision_bps", "is_vs_open_bps",
    "is_vs_mid_bps", "needs_explanation", "finalized_by", "finalized_at",
    "vs_open_bps", "open",       # aliases of is_vs_open_bps / official_open (costlog names)
    "phase", "benchmark",    # preopen (OPG / pre-market legs) | postopen (`-bp`/`-sp`/`-bq`); official_open | quote_mid
    "paper_artifact",            # paper_auction_expiry: an OPG/CLS order Alpaca PAPER expired (no real auction)
    "price_ref",                 # post-open limit reference: mid | last | prior_close | wide_no_trade | guard_last
    # the second benchmark (2026-12-27): the price when the order could actually trade. Paper has no opening
    # auction (639 of 661 whole-share OPG orders expired) and fills ~14+ min late in the post-open pass, so "vs the
    # official open" mixes paper TIMING with real price shortfall. `fill_ref_kind`: official_open (an opening
    # order: it trades at the open) | postopen_mid (the pass's quote mid at submission, ~09:45 ET) | postopen_last
    # (its last trade, when the quote gave no usable mid or one wider than `MID_REF_MAX_SPREAD_BPS`) |
    # postopen_wide_quote (an IEX quote too wide for its mid to mean anything and no last trade: no reference, the
    # row is not judged on it). Pure execution quality; paper alerts judge this one.
    "fill_ref_price", "fill_ref_kind", "is_vs_fill_ref_bps",
]
PAPER_AUCTION_EXPIRY = "paper_auction_expiry"
AUCTION_TIFS = ("opg", "cls")


def paper_artifact(tif: Any, status: Any, qty: Any, filled_qty: Any) -> str:
    """``paper_auction_expiry`` for an auction-only order (OPG/CLS) that ended expired/canceled with less than its
    quantity filled. Alpaca PAPER has no opening/closing auction (broker-alpaca-live.md: 229 of 238 OPG limit buys
    expired on 2026-11-02, the lab's CLS market buys too), so such a miss is a paper-execution artifact, not a
    market outcome; a live account's auction would have crossed most of them. Empty otherwise."""
    q, f = _num(qty) or 0.0, _num(filled_qty) or 0.0
    st = str(status or "").lower().split(".")[-1]
    if str(tif or "").lower() in AUCTION_TIFS and st in ("expired", "canceled", "done_for_day") and f < q - 1e-9:
        return PAPER_AUCTION_EXPIRY
    return ""
POSTOPEN = "postopen"            # the post-open pass's day limits (~09:45 ET, execution/postopen.py)
FILL_REF_OPEN, FILL_REF_MID, FILL_REF_LAST = "official_open", "postopen_mid", "postopen_last"
FILL_REF_WIDE = "postopen_wide_quote"
# The pass's quotes are IEX-only (free data plan). An IEX quote wider than this is usually one side near the
# consolidated NBBO and the other far away, so its mid is not the market's mid: 2026-11-02..12-24, post-open fills
# under wider IEX quotes sat at -1 / 0 / +1 half IEX spreads from that mid (trimodal), giving ±300-800 bp "costs"
# per fill that drove slot2 +14.5 / slot3 +19.3 / slot6 -11.9 bp; against the last trade the same fills cost +6 to
# +9 bp (research/topics/execution-postopen-cost-2026-12.md). Equal to live.SPREAD_GUARD (the pass itself stops
# pricing off such a mid there; a test pins the two together).
MID_REF_MAX_SPREAD_BPS = 50.0
GUARD_CAP = 0.0025               # = live.SPREAD_GUARD_CAP: the guard limit's distance from its last trade


def fill_ref(rec: dict[str, Any], official_open: Any = None) -> tuple[float | None, str | None]:
    """(price, kind) of an order's fill-time reference (the `fill_ref_*` columns): the official open for an
    opening (pre-open) order; for a post-open order the pass's own quote mid at submission when that (IEX) quote is
    at most `MID_REF_MAX_SPREAD_BPS` wide, else the last trade it read (``quote_last``; also when the pass itself
    priced off it, ``price_ref`` last / guard_last). A wider quote with no last trade: (None, `FILL_REF_WIDE`), no
    reference (its mid is not the market's). No new data: all were read by the run that sent the order. (None,
    None) if unknown."""
    if phase_of(rec) != POSTOPEN:
        op = _num(official_open)
        return (op, FILL_REF_OPEN) if op and op > 0 else (None, None)
    mid, last = _num(rec.get("quote_mid")), _num(rec.get("quote_last"))
    has_last = bool(last and last > 0)
    if has_last and str(rec.get("price_ref") or "") in ("last", "guard_last"):
        return last, FILL_REF_LAST          # the pass priced off the last trade (no mid / a too-wide spread)
    if mid and mid > 0:
        sp = _num(rec.get("spread_bps"))
        if sp is None:
            b, a = _num(rec.get("quote_bid")), _num(rec.get("quote_ask"))
            sp = (a - b) / mid * 1e4 if b is not None and a is not None else None
        if sp is None or sp <= MID_REF_MAX_SPREAD_BPS + 1e-9:
            return mid, FILL_REF_MID
        return (last, FILL_REF_LAST) if has_last else (None, FILL_REF_WIDE)
    return (last, FILL_REF_LAST) if has_last else (None, None)


def phase_of(rec: dict[str, Any]) -> str:
    """``postopen`` for a post-open pass order (client id ``…-bp`` / ``…-sp``, top-up ``…-bq``), else ``preopen``."""
    if rec.get("phase"):
        return str(rec["phase"])
    from alpha_bot.execution.postopen import is_postopen_cid  # stdlib-only module
    return POSTOPEN if is_postopen_cid(str(rec.get("client_order_id") or "")) else "preopen"


# ---------------------------------------------------------------------------------------------- helpers
def _num(x: Any) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _ts(x: Any) -> datetime | None:
    if x is None or x == "":
        return None
    if isinstance(x, datetime):
        return x if x.tzinfo else x.replace(tzinfo=UTC)
    try:
        t = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=UTC)


def iso(x: Any) -> str | None:
    t = _ts(x)
    return t.astimezone(UTC).isoformat(timespec="milliseconds") if t else None


def _secs(a: Any, b: Any) -> float | None:
    """b − a in seconds (None if either is missing)."""
    ta, tb = _ts(a), _ts(b)
    return round((tb - ta).total_seconds(), 3) if ta and tb else None


def bps(px: float | None, ref: float | None, side: str) -> float | None:
    px, ref = _num(px), _num(ref)
    if px is None or ref is None or ref <= 0 or px <= 0:
        return None
    return round((1.0 if side == "buy" else -1.0) * (px / ref - 1.0) * 1e4, 3)


def quote_fields(bid: Any, ask: Any, quote_ts: Any, at: Any) -> dict[str, Any]:
    b, a = _num(bid), _num(ask)
    ok = b is not None and a is not None and a >= b > 0
    mid = (a + b) / 2 if ok else None
    return {"quote_bid": b, "quote_ask": a, "quote_mid": round(mid, 6) if mid else None,
            "spread_bps": round((a - b) / mid * 1e4, 3) if mid else None, "quote_ts": iso(quote_ts),
            "quote_staleness_s": _secs(quote_ts, at)}


def fill_refs(report_dir: Path | str) -> dict[str, tuple[float | None, str | None]]:
    """client order id → `fill_ref` of every post-open submission record in execution.json (read-only)."""
    out, g = {}, None
    for cid, r in load(report_dir)["orders"].items():
        if isinstance(r, dict) and phase_of({"client_order_id": cid, **r}) == POSTOPEN:
            if _needs_guard_ref({"client_order_id": cid, **r}):
                g = guard_refs(report_dir) if g is None else g
                r = with_guard_ref({"client_order_id": cid, **r}, g)
            out[cid] = fill_ref(r)
    return out


def guard_refs(report_dir: Path | str) -> dict[tuple[str, str], float]:
    """(fill date, symbol) → the last trade a post-open FIRST pass priced off under a too-wide IEX quote (``price_ref``
    guard_last), recovered from that pass's report (``<fill date>.postopen.json`` → ``postopen_prices``): guard_buy =
    ref × (1 + `GUARD_CAP`) rounded down to the tick, guard_sell = ref × (1 − cap) rounded up, ref = the trade clamped
    to the quote; the mean of the two inversions is within a tick of it. For records written before ``quote_last``
    was recorded (2026-12-27). Read-only; never raises."""
    out: dict[tuple[str, str], float] = {}
    try:
        files = sorted(Path(report_dir).glob("*.postopen.json"))
    except OSError:
        return out
    for f in files:
        try:
            d = json.loads(f.read_text())
            if not isinstance(d, dict) or int((d.get("postopen") or {}).get("round") or 1) != 1:
                continue
            for sym, v in (d.get("postopen_prices") or {}).items():
                gb, gs = _num((v or {}).get("guard_buy")), _num((v or {}).get("guard_sell"))
                if gb and gs and gb > 0 and gs > 0:
                    out[(f.name[:10], sym)] = round((gb / (1 + GUARD_CAP) + gs / (1 - GUARD_CAP)) / 2, 6)
        except (OSError, ValueError, TypeError, AttributeError):
            continue
    return out


def _needs_guard_ref(rec: dict[str, Any]) -> bool:
    return (str(rec.get("price_ref") or "") == "guard_last" and not _num(rec.get("quote_last"))
            and str(rec.get("client_order_id") or "").endswith(("-bp", "-sp")))


def with_guard_ref(rec: dict[str, Any], refs: dict[tuple[str, str], float]) -> dict[str, Any]:
    """`rec` with ``quote_last`` from `guard_refs` when it priced off a last trade it didn't record, else `rec`."""
    if not _needs_guard_ref(rec):
        return rec
    px = refs.get((str(rec.get("fill_date") or ""), str(rec.get("symbol") or "")))
    return {**rec, "quote_last": px} if px else rec


# ---------------------------------------------------------------------------------------------- files
def load(report_dir: Path | str) -> dict[str, Any]:
    p = Path(report_dir) / JSON_NAME
    try:
        doc = json.loads(p.read_text())
        if isinstance(doc, dict) and isinstance(doc.get("orders"), dict):
            return doc
    except (OSError, ValueError):
        pass
    return {"version": 1, "orders": {}}


def save(report_dir: Path | str, doc: dict[str, Any]) -> None:
    p = Path(report_dir) / JSON_NAME
    p.parent.mkdir(parents=True, exist_ok=True)
    doc["updated_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".execution.", suffix=".json")
    with os.fdopen(fd, "w") as fh:
        json.dump(doc, fh, indent=1, sort_keys=True, default=str)
    os.replace(tmp, p)


def read_rows(report_dir: Path | str) -> list[dict[str, Any]]:
    p = Path(report_dir) / CSV_NAME
    if not p.exists():
        return []
    with p.open(newline="") as fh:
        rows = list(csv.DictReader(fh))
    g: dict[tuple[str, str], float] | None = None
    for r in rows:
        for k in ("notional", "filled_qty", "submitted_qty", "is_vs_open_bps", "is_vs_mid_bps",
                  "is_vs_decision_bps", "spread_bps", "fill_price", "official_open", "fill_ref_price",
                  "is_vs_fill_ref_bps"):
            r[k] = _num(r.get(k))
        for k in ("partial", "zero_fill", "clipped", "submitted", "needs_explanation"):
            r[k] = str(r.get(k)).lower() == "true"
        for k in ("vs_open_bps",):
            r[k] = _num(r.get(k))
        r["phase"] = phase_of(r)                     # rows written before the column existed: from the client id
        if r.get("is_vs_fill_ref_bps") is None and not r.get("fill_ref_kind"):   # rows written before 2026-12-27
            src = r
            if _needs_guard_ref(r):
                g = guard_refs(report_dir) if g is None else g
                src = with_guard_ref(r, g)
            px, kind = fill_ref(src, r.get("official_open"))
            if px is not None:
                r.update(fill_ref_price=px, fill_ref_kind=kind,
                         is_vs_fill_ref_bps=bps(r.get("fill_price"), px, r.get("side") or "buy"))
            elif kind:
                r["fill_ref_kind"] = kind            # a too-wide IEX quote: no reference (not judged on its mid)
    return rows


def _header(p: Path) -> list[str]:
    with p.open(newline="") as fh:
        return next(csv.reader(fh), [])


def append_rows(report_dir: Path | str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Append rows whose client order id isn't in the CSV yet (idempotent). Returns the rows written."""
    p = Path(report_dir) / CSV_NAME
    have = {r.get("client_order_id") for r in read_rows(report_dir)}
    new = [r for r in rows if r.get("client_order_id") not in have]
    if not new:
        return []
    p.parent.mkdir(parents=True, exist_ok=True)
    head = not p.exists()
    if not head and _header(p) != COLUMNS:          # written by an older release (fewer columns): rewrite once
        with p.open(newline="") as fh:
            old = list(csv.DictReader(fh))
        fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".execution.", suffix=".csv")
        with os.fdopen(fd, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=COLUMNS, extrasaction="ignore")
            w.writeheader()
            w.writerows(old)
        os.replace(tmp, p)
    with p.open("a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS, extrasaction="ignore")
        if head:
            w.writeheader()
        w.writerows(new)
    return new


# ---------------------------------------------------------------------------------------------- phase 1
def record_submissions(report_dir: Path | str, records: Iterable[dict[str, Any]]) -> int:
    """Merge this run's per-order submission records into execution.json. A record already there is kept
    (a same-day rerun never overwrites the first submission's timestamps), unless it was never submitted and
    this one was. Returns the number of records added or replaced."""
    doc = load(report_dir)
    orders = doc["orders"]
    n = 0
    for r in records:
        cid = r.get("client_order_id")
        if not cid:
            continue
        old = orders.get(cid)
        if old is None or (not old.get("final") and not old.get("submitted") and r.get("submitted")):
            orders[cid] = r
            n += 1
    if n:
        save(report_dir, doc)
    return n


def submission_record(*, slot: str | None, strategy: str, cid: str, order, spec, fill_date: str,
                      decision_date: str, decided_at: Any, decision_price: float | None, quote: dict | None,
                      submit_ts: Any, ack_ts: Any, submit_status: str, planned_qty: float | None,
                      resize_reason: list[str], policy: Any, phase: str = "preopen") -> dict[str, Any]:
    q = quote or {}
    submitted = submit_status.startswith(("submitted", "already submitted"))
    return {
        "slot": slot, "strategy": strategy, "client_order_id": cid, "fill_date": fill_date,
        "decision_date": decision_date, "decided_at": iso(decided_at), "symbol": order.symbol,
        "side": getattr(order.side, "value", order.side), "leg": order.leg, "tif": order.time_in_force,
        "order_type": spec.order_type if spec is not None else None,
        "limit_price": spec.limit_price if spec is not None else None,
        "policy": getattr(policy, "mode", None), "collar_pct": getattr(policy, "collar_pct", None),
        "planned_qty": planned_qty, "submitted_qty": order.qty if submitted else 0.0,
        "decision_price": _num(decision_price), "submit_status": submit_status[:200], "submitted": submitted,
        "resize_reason": ",".join(dict.fromkeys(resize_reason)), "submit_ts": iso(submit_ts), "ack_ts": iso(ack_ts),
        "ack_latency_ms": round(_secs(submit_ts, ack_ts) * 1000, 1) if _secs(submit_ts, ack_ts) is not None
        else None,
        **quote_fields(q.get("bid", q.get("quote_bid")), q.get("ask", q.get("quote_ask")),
                       q.get("ts", q.get("quote_ts")), submit_ts or decided_at),
        "phase": phase, "final": False, "price_ref": q.get("price_ref"),
        **({"quote_last": _num(q.get("last")), "quote_last_ts": iso(q.get("last_ts"))} if _num(q.get("last"))
           else {}),
    }


# ---------------------------------------------------------------------------------------------- phase 2
def fill_dict(o) -> dict[str, Any]:
    """Broker `OrderInfo` (or an equivalent dict) → the fields the join needs."""
    g = (lambda k: o.get(k)) if isinstance(o, dict) else (lambda k: getattr(o, k, None))
    return {"status": g("status"), "qty": _num(g("qty")), "filled_qty": _num(g("filled_qty")) or 0.0,
            "filled_avg_price": _num(g("filled_avg_price")), "submitted_at": iso(g("submitted_at")),
            "filled_at": iso(g("filled_at"))}


def build_row(rec: dict[str, Any], fill: dict[str, Any] | None, official_open: float | None, by: str
              ) -> dict[str, Any]:
    f = fill or {}
    side = rec.get("side") or "buy"
    qty = _num(f.get("qty")) or _num(rec.get("submitted_qty")) or 0.0
    fq = _num(f.get("filled_qty")) or 0.0
    px = _num(f.get("filled_avg_price")) if fq > 0 else None
    sub = bool(rec.get("submitted"))
    resize = rec.get("resize_reason") or ""
    vs_open = bps(px, official_open, side)
    vs_mid = bps(px, rec.get("quote_mid"), side)
    planned = _num(rec.get("planned_qty"))
    phase = phase_of(rec)
    # benchmark: the opening auction legs vs the official open (G3 / A4-A5); a post-open order (~09:45 ET) vs its
    # fill-time reference (the quote mid at its submission, else the last trade: its arrival price; drift since
    # the 09:30 open is not an execution cost). The official-open aliases stay empty on post-open rows, so "fills
    # vs the open" stays the auction's; is_vs_open_bps keeps every row's open comparison (what live would face).
    post = phase == POSTOPEN
    ref_px, ref_kind = fill_ref(rec, official_open)
    vs_ref = bps(px, ref_px, side)
    judge = (vs_ref if vs_ref is not None else vs_mid) if post else vs_open
    if post and ref_kind == FILL_REF_WIDE:
        # no reference: judged on the one sure bound, the displayed IEX far touch (the NBBO's is at least as good),
        # so a fill more than A5 beyond the ask a buy could see (bid for a sell) still needs an explanation
        judge = bps(px, rec.get("quote_ask") if side == "buy" else rec.get("quote_bid"), side)
    return {
        **{k: rec.get(k) for k in COLUMNS if k in rec},
        "filled_qty": fq, "fill_ratio": round(fq / qty, 6) if qty else None, "fill_price": px,
        "notional": round(fq * px, 4) if px else 0.0,
        "status": f.get("status") or ("not_submitted" if not sub else "unknown"),
        "partial": bool(sub and 0 < fq < qty - 1e-9), "zero_fill": bool(sub and fq <= 1e-9),
        "clipped": "bp_clipped" in resize or bool(planned and sub and qty < planned - 1e-9),
        "broker_submitted_at": f.get("submitted_at"), "filled_at": f.get("filled_at"),
        "fill_after_submit_s": _secs(rec.get("submit_ts"), f.get("filled_at")),
        "official_open": _num(official_open),
        "open_vs_decision_bps": bps(official_open, rec.get("decision_price"), side),
        "is_vs_decision_bps": bps(px, rec.get("decision_price"), side), "is_vs_open_bps": vs_open,
        "is_vs_mid_bps": vs_mid,
        "fill_ref_price": ref_px, "fill_ref_kind": ref_kind, "is_vs_fill_ref_bps": vs_ref,
        "vs_open_bps": None if post else vs_open, "open": None if post else _num(official_open),
        "needs_explanation": judge is not None and judge > A5_BPS,
        "phase": phase, "benchmark": "quote_mid" if post else "official_open",
        "paper_artifact": paper_artifact(rec.get("tif"), f.get("status"), qty, fq) if sub else "",
        "finalized_by": by, "finalized_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }


def finalize(report_dir: Path | str, fills: dict[str, Any], opens: dict[str, dict[str, float]], by: str,
             today: date, fill_dates: set[str] | None = None) -> list[dict[str, Any]]:
    """Join the not-yet-final submission records (of `fill_dates`, default all ≤ today) with their broker fills
    (`fills`: client order id → OrderInfo or dict) and official opens (`opens`: fill date → symbol → open).

    A submitted order is final when its broker state is known and terminal-looking (``filled``, ``canceled``,
    ``expired``, ``rejected``, ``done_for_day`` or a partial whose fill date is over) and, if it filled, the
    official open is known; after `OPEN_WAIT_DAYS` it is written without the open. Returns the CSV rows written."""
    doc = load(report_dir)
    out: list[dict[str, Any]] = []
    for cid, rec in doc["orders"].items():
        fd = rec.get("fill_date")
        if rec.get("final") or not fd or fd > str(today) or (fill_dates is not None and fd not in fill_dates):
            continue
        old = (today - date.fromisoformat(fd)) >= timedelta(days=OPEN_WAIT_DAYS)
        fill = fills.get(cid)
        fill = fill_dict(fill) if fill is not None else None
        if rec.get("submitted") and fill is None and not old:
            continue
        op = (opens.get(fd) or {}).get(rec.get("symbol"))
        if fill and (fill.get("filled_qty") or 0) > 0 and op is None and not old:
            continue
        if fill and str(fill.get("status")) in ("new", "accepted", "pending_new") and fd == str(today) and not old:
            continue
        row = build_row(rec, fill, op, by)
        out.append(row)
        rec.update(final=True, result={k: row.get(k) for k in COLUMNS if k not in rec})
    if out:
        keep = str(today - timedelta(days=JSON_KEEP_DAYS))      # the CSV keeps everything; the JSON stays small
        doc["orders"] = {c: r for c, r in doc["orders"].items()
                         if not (r.get("final") and str(r.get("fill_date") or "") < keep)}
        written = append_rows(report_dir, out)
        save(report_dir, doc)
        if written:
            write_explanations(report_dir)
        return written
    return []


# ---------------------------------------------------------------------------------------------- summaries
def _wavg(rows: list[dict], col: str) -> float | None:
    ok = [r for r in rows if r.get(col) is not None and (r.get("notional") or 0) > 0]
    w = sum(r["notional"] for r in ok)
    return round(sum(r[col] * r["notional"] for r in ok) / w, 3) if w > 0 else None


def summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Execution quality over `rows` (CSV rows): notional-weighted shortfalls, worst fill, partial/zero/clip rates.
    The opening-auction (pre-open) orders only; the post-open pass's orders are summarized apart under
    ``postopen`` (judged vs the quote mid at submission), so A4 vs the official open stays the auction's.
    ``needs_explanation`` counts both (fill_explanations_needed.md lists both)."""
    post = [r for r in rows if phase_of(r) == POSTOPEN]
    p_fill = [r for r in post if r.get("submitted") and (r.get("filled_qty") or 0) > 0]
    p_out = {"orders": len(post), "submitted": sum(bool(r.get("submitted")) for r in post), "filled": len(p_fill),
             "notional": round(sum(r.get("notional") or 0.0 for r in p_fill), 2),
             "shortfall_vs_mid_bps": _wavg(p_fill, "is_vs_mid_bps"),
             "shortfall_vs_fill_ref_bps": _wavg(p_fill, "is_vs_fill_ref_bps"),
             # share of the filled notional the fill-time reference covers (the rest: IEX quote too wide, no trade)
             "fill_ref_coverage": (round(sum(r["notional"] for r in p_fill if r.get("is_vs_fill_ref_bps") is not None)
                                         / sum(r.get("notional") or 0.0 for r in p_fill), 4)
                                   if sum(r.get("notional") or 0.0 for r in p_fill) > 0 else None),
             "unjudged_wide_quote": sum(r.get("fill_ref_kind") == FILL_REF_WIDE for r in p_fill),
             "shortfall_vs_open_bps": _wavg(p_fill, "is_vs_open_bps"),
             "needs_explanation": sum(bool(r.get("needs_explanation")) for r in post)}
    n_explain = sum(bool(r.get("needs_explanation")) for r in rows)
    rows = [r for r in rows if phase_of(r) != POSTOPEN]
    sub = [r for r in rows if r.get("submitted")]
    filled = [r for r in sub if (r.get("filled_qty") or 0) > 0]
    judged = [r for r in filled if r.get("is_vs_open_bps") is not None]
    worst = max(judged, key=lambda r: r["is_vs_open_bps"], default=None)
    wo = _wavg(filled, "is_vs_open_bps")
    n = len(sub)
    return {
        "orders": len(rows), "submitted": n, "filled": len(filled),
        "notional": round(sum(r.get("notional") or 0.0 for r in filled), 2),
        "shortfall_vs_open_bps": wo, "shortfall_vs_mid_bps": _wavg(filled, "is_vs_mid_bps"),
        "shortfall_vs_decision_bps": _wavg(filled, "is_vs_decision_bps"),
        "shortfall_vs_fill_ref_bps": _wavg(filled, "is_vs_fill_ref_bps"),
        "fills_without_open": len(filled) - len(judged),
        "worst_fill": {k: worst.get(k) for k in ("client_order_id", "symbol", "side", "fill_date", "is_vs_open_bps")}
        if worst else None,
        "partial_rate": round(sum(bool(r.get("partial")) for r in sub) / n, 4) if n else None,
        "zero_fill_rate": round(sum(bool(r.get("zero_fill")) for r in sub) / n, 4) if n else None,
        # paper-only auction expiries (no real auction on paper): counted apart so fill rates can be read without them
        "paper_auction_expired": sum(r.get("paper_artifact") == PAPER_AUCTION_EXPIRY for r in sub),
        "zero_fill_rate_ex_paper_auction": (
            round(sum(bool(r.get("zero_fill")) and r.get("paper_artifact") != PAPER_AUCTION_EXPIRY for r in sub)
                  / max(1, sum(r.get("paper_artifact") != PAPER_AUCTION_EXPIRY for r in sub)), 4) if n else None),
        "clip_rate": round(sum(bool(r.get("clipped")) for r in rows) / len(rows), 4) if rows else None,
        "needs_explanation": n_explain,
        "a4_target_bps": A4_BPS, "a4_ok": None if wo is None else wo <= A4_BPS, "caveat": PAPER_CAVEAT,
        "postopen": p_out,
    }


def plain_line(s: dict[str, Any]) -> str | None:
    """'orders filled on average 0.8 cents per $100 worse than the official open price — within our 5-cent
    target' (1 bp = 1 cent per $100). The figure covers the opening-auction orders only (`summary`); when the post-open
    pass filled money too, the line says how much of the filled money it judges, so a small auction share isn't read
    as the whole book's cost."""
    x = s.get("shortfall_vs_open_bps")
    if x is None:
        return None
    word = "worse" if x > 0.05 else "better" if x < -0.05 else "no worse"
    amt = f"{abs(x):.1f} cents per $100 {word} than" if word != "no worse" else "at"
    tgt = f"within our {A4_BPS:g}-cent target" if x <= A4_BPS else f"above our {A4_BPS:g}-cent target"
    tail = (f"; {s['needs_explanation']} fill(s) more than {A5_BPS:g} cents off need a written explanation"
            if s.get("needs_explanation") else "")
    auction, post = float(s.get("notional") or 0.0), float((s.get("postopen") or {}).get("notional") or 0.0)
    scope = (f" (opening-auction orders only: {auction / (auction + post):.0%} of the money filled; the post-open "
             f"pass's ${post:,.0f} is judged apart)" if post > 0 and auction > 0 else "")
    return (f"{s['filled']} orders filled on average {amt} the official open price{scope} — {tgt}{tail}")


def write_explanations(report_dir: Path | str, explained: set[str] | None = None) -> Path | None:
    """reports/<slot>/fill_explanations_needed.md: every fill worse than A5_BPS vs the official open, with whether
    its client order id is already explained (ISSUES.md / docs/history, the forward exam's A5 rule)."""
    rows = [r for r in read_rows(report_dir) if r.get("needs_explanation")]
    p = Path(report_dir) / EXPLAIN_NAME
    if not rows and not p.exists():
        return None
    if explained is None:
        try:
            from alpha_bot.research.forward_exam import default_explanation_files, explained_tokens

            explained = explained_tokens(default_explanation_files())
        except Exception:  # noqa: BLE001 - the list is still useful without the "explained" column
            explained = set()
    L = ["# Fills that need a written explanation (G3 / forward exam A5)", "",
         f"Every fill worse than {A5_BPS:g} bps vs the official open (an opening order) or vs its fill-time "
         "reference (a post-open order: the quote mid at submission, else the last trade; with only an IEX quote too "
         "wide to price, its displayed far touch) must be explained in writing: put its client "
         "order id and the cause (not \"the strategy\") in ISSUES.md or docs/history/*.md. Generated by "
         "execution/telemetry.py; do not edit.", "",
         "| fill date | client order id | symbol | side | fill | official open | vs open (bps) | "
         "vs fill-time ref (bps) | spread (bps) | explained |", "|:--|:--|:--|:--|--:|--:|--:|--:|--:|:--|"]
    for r in rows:
        cid = r.get("client_order_id")
        L.append(f"| {r.get('fill_date')} | {cid} | {r.get('symbol')} | {r.get('side')} | {r.get('fill_price')} | "
                 f"{r.get('official_open')} | {r.get('is_vs_open_bps')} | "
                 f"{'' if r.get('is_vs_fill_ref_bps') is None else r.get('is_vs_fill_ref_bps')} | "
                 f"{r.get('spread_bps') or ''} | "
                 f"{'yes' if cid in explained else '**no**'} |")
    if not rows:
        L.append("| none | | | | | | | | | |")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(L) + "\n")
    return p


def weekly_section(report_dir: Path | str, start: date, end: date) -> list[str]:
    """The weekly digest's 'Execution quality' section (fills with fill date in [start, end])."""
    rows = [r for r in read_rows(report_dir) if str(start) <= str(r.get("fill_date")) <= str(end)]
    L = ["## Execution quality", ""]
    if not rows:
        return L + ["No orders were finalized this week (execution.csv).", ""]
    s = summary(rows)
    line = plain_line(s)
    L.append(f"- {line[0].upper() + line[1:]}." if line else "- No fill could be compared with the official open.")
    f = lambda x: "n/a" if x is None else f"{x:+.1f} bps"  # noqa: E731
    pr = lambda x: "n/a" if x is None else f"{x:.0%}"  # noqa: E731
    L.append(f"- Orders {s['orders']} (submitted {s['submitted']}, filled {s['filled']}, ${s['notional']:,.0f}); "
             f"shortfall vs official open {f(s['shortfall_vs_open_bps'])}, vs quote mid "
             f"{f(s['shortfall_vs_mid_bps'])}, vs decision price {f(s['shortfall_vs_decision_bps'])}.")
    w = s["worst_fill"]
    if w:
        L.append(f"- Worst fill: {w['symbol']} {w['side']} on {w['fill_date']} at {f(w['is_vs_open_bps'])} "
                 f"({w['client_order_id']}).")
    L.append(f"- Partial fills {pr(s['partial_rate'])}, zero fills {pr(s['zero_fill_rate'])}, buying-power clips "
             f"{pr(s['clip_rate'])}; fills needing an explanation: {s['needs_explanation']}"
             f"{' (see fill_explanations_needed.md)' if s['needs_explanation'] else ''}.")
    po = s.get("postopen") or {}
    cov = po.get("fill_ref_coverage")
    if po.get("filled"):
        L.append(f"- Post-open pass (~09:45 ET): {po['filled']} fill(s), ${po.get('notional') or 0:,.0f}; vs the "
                 f"fill-time reference (pure execution) {f(po.get('shortfall_vs_fill_ref_bps'))}"
                 + (f" (covers {po['fill_ref_coverage']:.0%} of it: {po.get('unjudged_wide_quote') or 0} fill(s) had "
                    "only an IEX quote too wide to price)" if cov is not None and cov < 1.0 else "")
                 + f", vs the official open (what a live opening order would face; on paper mostly timing) "
                 f"{f(po.get('shortfall_vs_open_bps'))}.")
    if s.get("paper_auction_expired"):
        L.append(f"- {s['paper_auction_expired']} auction order(s) (OPG/CLS) expired unfilled or part-filled on paper, "
                 "which has no real auction: a paper artifact (the post-open pass completes them), not a market "
                 f"outcome; zero fills without them {pr(s.get('zero_fill_rate_ex_paper_auction'))}.")
    L += [f"- Caveat: {PAPER_CAVEAT}.", ""]
    return L


def health_block(report_dir: Path | str, day: date) -> dict[str, Any]:
    """health/<slot>.json → ``execution``: today's and all-time summaries plus a one-line summary."""
    rows = read_rows(report_dir)
    s_all, s_day = summary(rows), summary([r for r in rows if r.get("fill_date") == str(day)])
    return {"day": s_day, "all": s_all, "line": plain_line(s_all), "line_day": plain_line(s_day),
            "pending": sum(1 for r in load(report_dir)["orders"].values() if not r.get("final"))}


# ---------------------------------------------------------------------------------------------- monitor join
def monitor_join(report_dir: Path | str, broker, data, today: date, known: list[dict] | None = None,
                 log=lambda _m: None) -> list[dict[str, Any]]:
    """After the close: finalize the open submission records with fill date ≤ today. Read-only and budgeted:
    one broker lookup per order not already in `known` (today's order status the monitor fetched anyway,
    at most MAX_LOOKUPS) and one raw daily-bars request per fill date (at most MAX_OPEN_DATES)."""
    doc = load(report_dir)
    todo = {cid: r for cid, r in doc["orders"].items() if not r.get("final") and (r.get("fill_date") or "9")
            <= str(today)}
    if not todo:
        return []
    fills: dict[str, Any] = {o["client_order_id"]: o for o in (known or []) if o.get("client_order_id") in todo}
    lookups = 0
    for cid, r in todo.items():
        if cid in fills or not r.get("submitted") or broker is None or lookups >= MAX_LOOKUPS:
            continue
        lookups += 1
        try:
            info = broker.get_order_by_client_id(cid)
        except Exception as e:  # noqa: BLE001
            log(f"telemetry: order lookup {cid} failed ({type(e).__name__})")
            continue
        if info is not None:
            fills[cid] = info
    opens: dict[str, dict[str, float]] = {}
    dates = sorted({r["fill_date"] for r in todo.values() if r.get("submitted")}, reverse=True)[:MAX_OPEN_DATES]
    for fd in dates:
        syms = sorted({r["symbol"] for r in todo.values() if r.get("fill_date") == fd})
        try:
            d = date.fromisoformat(fd)
            raw = data.daily_bars(syms, d, d, "raw") if data is not None else {}
            opens[fd] = {s: float(df["open"].iloc[0]) for s, df in raw.items()
                         if len(df) and str(df.index[0].date()) == fd}
        except Exception as e:  # noqa: BLE001
            log(f"telemetry: official opens for {fd} unavailable ({type(e).__name__}: {e})"[:300])
    return finalize(report_dir, fills, opens, "monitor", today)
