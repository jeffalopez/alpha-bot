"""Live-vs-simulator shadow comparison for the LIVE account (docs/GO_LIVE.md Part G days 1-30, Part D D1/D2).

For every session t the live account has a complete record of (its after-close equity in the engine state's
``equity_log``, written by the next morning's run, and that run's report), it compares:

- **live**: the after-close equity, with deposits / withdrawals netted out (the circuit breaker's
  ``flows.before_close`` in the report of the run that recorded t: external cash that is in E_t and not in E_t-1),
  so a deposit is never a gain: r_live = (E_t − flow_t − U) / (E_t-1 − U) − 1, where U is external cash that
  arrived earlier and is still idle (no trading decision has invested it yet: the simulator gets no deposits, so
  until the next trade the deposit counts as neither a gain nor a drag; from the next trade it is part of the
  book both are compared on). Likewise cash held because equity is above the sizing cap (``active_cap``: the
  engine sizes to min(equity, cap), the simulator has no cap) is outside the compared book;
- **simulator**: ``performance.sim_equity_last`` of the same report: `execution/shadow.simulate_equity` replaying
  the live account's own decision log (its traded symbols, collar, never-borrow clip, post-open pass, 5 bps) from
  the live start, i.e. the simulator's prediction for the same decisions;
- **fills**: each live fill of session t (the engine's ``shadow_fills``) vs the simulator's predicted fill for it
  (the official open, worse by the model's ``assumed_slippage_bps``).

Attribution of each session's gap (live − sim, as a fraction of the previous close's equity):

- ``slippage``: auction fills' cost beyond the model, −Σ (slippage_bps − model_bps) × notional;
- ``fees``: SEC + FINRA TAF a live account pays on its sells (`monitor/paper_adjust.fee_schedule`; the simulator
  charges none). Measured when known: the live engine records the broker's ``FEE`` activities by date in each
  report's ``fees`` (`live_mode.fee_record`, a window of the last 10 days, so a fee posted a day late is caught by
  the next report); `measured_fees` merges them (the newest readable report wins for each day). A session no
  readable report covers (``unknown``, a paper ``none_charged_paper``) is NOT measured: it uses the model and is
  left out of the "fees > 2× model" rule, which compares measured fees with the model over the measured sessions
  only (never a false pass from a missing read);
- ``cash_drag``: idle cash beyond what the strategy intends, −(live cash weight − intended cash weight) × the
  holdings' return that session (intended = 1 − Σ target weights + the cash buffer, `monitor/drift.py`'s rule);
- ``timing``: post-open fills (~09:45 ET) vs the open the simulator fills at, PLUS the residual (trades done on a
  different session than the simulator, whole-share rounding, intraday moves of traded shares). The residual is
  also reported on its own (``residual``) so an unexplained gap is visible.

**The bar** (GO_LIVE.md's own numbers; constants below):

| Rule (source) | Bound | Tier |
|---|---|---|
| cumulative live − sim gap (Part G) | beyond ±0.50% | LOG ``live_shadow_gap``: investigate before the next rebalance |
| an auction fill vs its open (Part G) | worse than 25 bps | LOG ``live_fill_worse`` |
| measured fees vs model (Part G) | > 2× | LOG ``live_fees_high`` |
| a clipped buy not completed (Part G) | within 2 runs | LOG ``live_clip_unfinished`` (a bug) |
| cumulative gap (D1) | beyond ±1.0% | HALT_SAFE ``live_shadow_break`` (halt until explained) |
| tracking error (D1), from 63 sessions | > 150 bps/yr | HALT_SAFE ``live_shadow_break`` |
| mean auction slippage (D2) | > 2× model two calendar months running | LOG ``live_slippage_demotion`` (drop a rung) |

Verdict per run: ``pass`` (inside every bound), ``investigate`` (a LOG bound), ``fail`` (a D1 bound). Losses are
never a trigger (Part D). Pure functions over the files; `monitor/live.py` wires them into the monitor run.
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from datetime import date
from typing import Any

import numpy as np

from alpha_bot.monitor.records import PaperRecords
from alpha_bot.monitor.tiers import HALT_SAFE, LOG, Finding

GAP_INVESTIGATE = 0.005         # Part G: live-vs-sim cumulative gap beyond ±0.50% -> investigate
FILL_WORSE_BPS = 25.0           # Part G: a fill worse than 25 bps (vs the official open) -> investigate
FEES_RATIO = 2.0                # Part G: fees > 2x model -> investigate
CLIP_RUNS = 2                   # Part G: a clipped buy not completed within 2 runs -> bug
GAP_HALT = 0.010                # D1: cumulative gap beyond ±1.0% -> halt until explained
TE_HALT = 0.015                 # D1: tracking error > 150 bps/yr ...
TE_MIN_SESSIONS = 63            # ... over 63 sessions
SLIP_DEMOTE_RATIO = 2.0         # D2: mean slippage > 2x model two months running
PART_G_DAYS = 30
DEFAULT_MODEL_BPS = 5.0

CHECKS = {"live_shadow_gap", "live_fill_worse", "live_fees_high", "live_clip_unfinished", "live_shadow_break",
          "live_slippage_demotion"}


def _f(x: Any) -> float | None:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _decision_day(rep: dict, eq_days: list[str], fill_day: str) -> str | None:
    """The close session a report's figures end on (the engine writes it the next morning)."""
    d = (rep.get("circuit_breaker") or {}).get("decision_date") or rep.get("decision_date")
    if d:
        return str(d)
    before = [k for k in eq_days if k < fill_day]
    return before[-1] if before else None


def _fees_model(fills: list[dict]) -> float:
    from alpha_bot.monitor.paper_adjust import live_fees

    rows = [{"date": f["fill_date"], "side": f.get("side"), "qty": f.get("qty"), "price": f.get("fill_price"),
             "symbol": f.get("symbol")} for f in fills]
    return float(sum(r["total"] for r in live_fees(rows)))


def measured_fees(rec: PaperRecords) -> dict[str, float]:
    """Session → fees the broker actually charged that day, from the engine reports' ``fees`` blocks (status ``ok``
    only; every day of a block's window is known: a day absent from ``by_day`` was charged 0). Reports are read
    oldest first, so a later report (which saw any late-posted fee) wins for the days it covers."""
    out: dict[str, float] = {}
    days = sorted(str(k) for k in ((rec.state or {}).get("equity_log") or {}))
    for k in sorted(rec.reports):
        fb = rec.reports[k].get("fees")
        if not isinstance(fb, dict) or fb.get("status") != "ok" or not isinstance(fb.get("window"), list):
            continue
        try:
            lo, hi = (str(x) for x in fb["window"])
            by = {str(d): float(v) for d, v in (fb.get("by_day") or {}).items()}
        except (TypeError, ValueError):
            continue
        if not all(math.isfinite(v) for v in by.values()):
            continue
        for d in {*days, *by}:
            if lo <= d <= hi:
                out[d] = by.get(d, 0.0)
    return out


def sessions_table(rec: PaperRecords, fees_by_day: Mapping[str, float] | None = None,
                   cap: float | None = None) -> list[dict[str, Any]]:
    """One row per session with a complete live + simulator record (oldest first). Pure over the records.
    `cap`: the sizing cap (``active_cap``; a report's ``live_caps.active_cap`` wins): cash the engine holds because
    equity is above it is outside the compared book, like an idle deposit (module doc). `fees_by_day`: measured
    fees by session (default: the engine reports' ``fees`` blocks, `measured_fees`)."""
    st = rec.state or {}
    if fees_by_day is None:
        fees_by_day = measured_fees(rec)
    eq = {str(k): _f(v) for k, v in (st.get("equity_log") or {}).items()}
    eq = {k: v for k, v in eq.items() if v is not None and v > 0}
    eq_days = sorted(eq)
    sim: dict[str, float] = {}
    flow: dict[str, float | None] = {}
    snap: dict[str, dict] = {}            # morning-of-t report (pre-trade snapshot at close t-1), keyed by t
    model_bps = DEFAULT_MODEL_BPS
    for fd in sorted(rec.reports):
        rep = rec.reports[fd]
        perf = rep.get("performance") or {}
        model_bps = _f(perf.get("assumed_slippage_bps")) or model_bps
        snap[fd] = rep
        t = _decision_day(rep, eq_days, fd)
        if t is None:
            continue
        s = _f(perf.get("sim_equity_last"))
        if s is not None and s > 0:
            sim[t] = s
        cbf = (rep.get("circuit_breaker") or {}).get("flows")
        if isinstance(cbf, dict) and cbf.get("status") == "unreadable":
            flow[t] = None
        elif isinstance(cbf, dict):
            flow[t] = _f(cbf.get("before_close")) or 0.0
    fills_by_day: dict[str, list[dict]] = {}
    for f in st.get("shadow_fills", []) or []:
        fills_by_day.setdefault(str(f.get("fill_date")), []).append(f)
    decisions = sorted(st.get("decisions", []) or [], key=lambda d: str(d.get("fill_date")))
    start = str(((st.get("start") or {}).get("session")) or (eq_days[0] if eq_days else ""))
    rows: list[dict[str, Any]] = []
    days = [d for d in eq_days if d >= start and d in sim]
    trade_days = {str(d.get("fill_date")) for d in decisions if d.get("trade")}
    idle = 0.0                            # external cash not yet invested by a trading decision (module doc)
    for i, t in enumerate(days):
        if i == 0:
            continue
        p = days[i - 1]
        e0, e1, s0, s1 = eq[p], eq[t], sim[p], sim[t]
        fl = flow.get(t, 0.0)
        rep_t = snap.get(t) or {}
        cap_t = _f((rep_t.get("live_caps") or {}).get("active_cap")) or cap
        cash_p = _f((rep_t.get("account") or {}).get("cash"))
        aft = _f(((rep_t.get("circuit_breaker") or {}).get("flows") or {}).get("after_close")) or 0.0
        over = max(0.0, min(e0 - cap_t, cash_p - aft)) if cap_t and cash_p is not None else 0.0
        u = max(idle, over)
        if e0 - u <= 0:
            u = 0.0
        r_live = (e1 - (fl or 0.0) - u) / (e0 - u) - 1
        idle = 0.0 if t in trade_days else idle + (fl or 0.0)
        r_sim = s1 / s0 - 1
        gap = r_live - r_sim
        fills = fills_by_day.get(t, [])
        auction = [f for f in fills if f.get("pass") != "postopen" and _f(f.get("slippage_bps")) is not None]
        post = [f for f in fills if f.get("pass") == "postopen" and _f(f.get("slippage_bps")) is not None]
        slip_usd = sum((float(f["slippage_bps"]) - model_bps) * float(f.get("notional") or 0) / 1e4 for f in auction)
        post_usd = sum(float(f["slippage_bps"]) * float(f.get("notional") or 0) / 1e4 for f in post)
        fees_m = _fees_model(fills)
        fees_x = _f((fees_by_day or {}).get(t))
        fees_used = fees_x if fees_x is not None else fees_m
        # cash drag: the morning-of-t report holds the books at close p (cash, positions at p's closes)
        cash_drag, cash_w, intended = 0.0, None, None
        acct = rep_t.get("account") or {}
        pos = rep_t.get("positions") or {}
        nxt = next((snap[k] for k in sorted(snap) if k > t), None)
        c, le = _f(acct.get("cash")), _f(acct.get("last_equity")) or e0
        if c is not None and le and nxt is not None:
            pnext = {s: _f(v.get("price")) for s, v in (nxt.get("positions") or {}).items()}
            b0 = b1 = 0.0
            for s, v in pos.items():
                q, px0, px1 = _f(v.get("qty")), _f(v.get("price")), pnext.get(s)
                if q and px0 and px1:
                    b0 += q * px0
                    b1 += q * px1
            dec = [d for d in decisions if str(d.get("fill_date")) <= t and d.get("weights")]
            if b0 > 0 and dec:
                rc = rep_t.get("rebalance_config") or {}     # live: the top-up invests down to the target buffer
                buf = _f(rc.get("target_cash_buffer") or rc.get("cash_buffer"))
                intended = max(0.0, 1.0 - sum(float(w) for w in dec[-1]["weights"].values())) + (
                    buf if buf is not None else 0.01)
                # cash that arrived after close p (a deposit) is netted out of r_live, so out of the weight too
                # and so is idle external cash (`u`): it is outside the compared book
                if le - u > 0:
                    cash_w = (c - aft - u) / (le - u)
                    cash_drag = -(cash_w - intended) * (b1 / b0 - 1)
        comp = {"slippage": -slip_usd / e0, "fees": -fees_used / e0, "cash_drag": cash_drag}
        residual = gap - sum(comp.values()) + post_usd / e0
        comp["timing"] = -post_usd / e0 + residual
        rows.append({
            "session": t, "previous": p, "day": i, "live_equity": e1, "live_equity_prev": e0, "external_flow": fl,
            "idle_external_cash": u,
            "flows_known": fl is not None, "live_return": r_live, "sim_equity": s1, "sim_equity_prev": s0,
            "sim_return": r_sim, "gap": gap, "attribution": comp, "residual": residual,
            "cash_weight": cash_w, "intended_cash_weight": intended, "model_bps": model_bps,
            "fees_model": fees_m, "fees_measured": fees_x,
            "fills": [{"symbol": f.get("symbol"), "side": f.get("side"), "qty": f.get("qty"),
                       "fill_price": f.get("fill_price"), "open": f.get("open"),
                       "predicted_price": (float(f["open"]) * (1 + (1 if f.get("side") == "buy" else -1)
                                                               * model_bps / 1e4) if _f(f.get("open")) else None),
                       "slippage_bps": f.get("slippage_bps"), "notional": f.get("notional"),
                       "pass": f.get("pass", "auction"), "client_order_id": f.get("client_order_id")}
                      for f in fills]})
    return rows


def _month_slippage(rows: list[dict]) -> dict[str, dict[str, float]]:
    out: dict[str, list[float]] = {}
    model: dict[str, float] = {}
    for r in rows:
        for f in r["fills"]:
            b = _f(f.get("slippage_bps"))
            if f.get("pass") != "postopen" and b is not None:
                out.setdefault(r["session"][:7], []).append(b)
                model[r["session"][:7]] = r["model_bps"]
    return {m: {"mean_bps": float(np.mean(v)), "n": len(v), "model_bps": model[m]} for m, v in sorted(out.items())}


def summarize(rows: list[dict], today: date, clip_streak: int = 0) -> dict[str, Any]:
    """Cumulative figures, the bar, the verdict. `clip_streak`: consecutive recent runs with clipped buys."""
    out: dict[str, Any] = {"sessions": len(rows), "through": rows[-1]["session"] if rows else None,
                           "start": rows[0]["previous"] if rows else None,
                           "bar": {"gap_investigate": GAP_INVESTIGATE, "fill_worse_bps": FILL_WORSE_BPS,
                                   "fees_ratio": FEES_RATIO, "clip_runs": CLIP_RUNS, "gap_halt": GAP_HALT,
                                   "te_halt": TE_HALT, "te_min_sessions": TE_MIN_SESSIONS,
                                   "slip_demote_ratio": SLIP_DEMOTE_RATIO, "source": "docs/GO_LIVE.md Part G, D1, D2"}}
    if not rows:
        out.update(verdict="pending", words="no complete live session yet", breaches=[])
        return out
    lr = float(np.prod([1 + r["live_return"] for r in rows]) - 1)
    sr = float(np.prod([1 + r["sim_return"] for r in rows]) - 1)
    gaps = np.array([r["gap"] for r in rows])
    te = float(gaps.std(ddof=1) * math.sqrt(252)) if len(gaps) > 1 else None
    attr = {k: float(sum(r["attribution"][k] for r in rows)) for k in ("slippage", "timing", "cash_drag", "fees")}
    fills = [f for r in rows for f in r["fills"]
             if f.get("pass") != "postopen" and _f(f.get("slippage_bps")) is not None]
    worst = max(fills, key=lambda f: float(f["slippage_bps"]), default=None)
    months = _month_slippage(rows)
    fees_m = sum(r["fees_model"] for r in rows)
    mrows = [r for r in rows if r["fees_measured"] is not None]
    meas = [r["fees_measured"] for r in mrows]
    fees_m_meas = float(sum(r["fees_model"] for r in mrows))     # the model over the measured sessions only
    out.update(live_return=lr, sim_return=sr, cumulative_gap=lr - sr, te_annualized=te, attribution=attr,
               residual=float(sum(r["residual"] for r in rows)), months=months,
               fees_model=fees_m, fees_measured=float(sum(meas)) if meas else None,
               fees_model_measured_sessions=fees_m_meas if meas else None,
               fees_sessions_measured=len(mrows),
               worst_fill={k: worst.get(k) for k in ("symbol", "side", "slippage_bps", "client_order_id")}
               | {"session": next(r["session"] for r in rows if worst in r["fills"])} if worst else None,
               flows_unknown=[r["session"] for r in rows if not r["flows_known"]],
               part_g_day=rows[-1]["day"], in_part_g=rows[-1]["day"] <= PART_G_DAYS, clip_streak=clip_streak)
    breaches: list[dict] = []
    gap = lr - sr
    if abs(gap) > GAP_HALT:
        breaches.append({"check": "live_shadow_break", "tier": HALT_SAFE,
                         "detail": f"live − simulator cumulative gap {gap:+.2%} beyond ±{GAP_HALT:.1%} (D1: halt "
                                   f"until explained)"})
    elif abs(gap) > GAP_INVESTIGATE:
        breaches.append({"check": "live_shadow_gap", "tier": LOG,
                         "detail": f"live − simulator cumulative gap {gap:+.2%} beyond ±{GAP_INVESTIGATE:.2%} "
                                   f"(Part G: investigate before the next rebalance)"})
    if te is not None and len(rows) >= TE_MIN_SESSIONS and te > TE_HALT:
        breaches.append({"check": "live_shadow_break", "tier": HALT_SAFE,
                         "detail": f"tracking error {te:.2%}/yr > {TE_HALT:.2%} over {len(rows)} sessions (D1)"})
    last = rows[-1]
    bad = [f for f in last["fills"]
           if f.get("pass") != "postopen" and (_f(f.get("slippage_bps")) or 0) > FILL_WORSE_BPS]
    if bad:
        breaches.append({"check": "live_fill_worse", "tier": LOG,
                         "detail": f"session {last['session']}: " + ", ".join(
                             f"{f['symbol']} {f['side']} {float(f['slippage_bps']):+.1f} bps vs the open"
                             for f in bad) + f" (> {FILL_WORSE_BPS:g} bps: investigate before the next rebalance)"})
    if meas and fees_m_meas > 0 and sum(meas) > FEES_RATIO * fees_m_meas:
        breaches.append({"check": "live_fees_high", "tier": LOG,
                         "detail": f"fees charged ${sum(meas):,.2f} > {FEES_RATIO:g}× model ${fees_m_meas:,.2f} "
                                   f"over the {len(mrows)} session(s) whose fees are known"})
    if clip_streak > CLIP_RUNS:
        breaches.append({"check": "live_clip_unfinished", "tier": LOG,
                         "detail": f"buys clipped on {clip_streak} runs in a row (Part G: a clipped buy not completed "
                                   f"within {CLIP_RUNS} runs is a bug)"})
    full = [m for m in months if m < f"{today:%Y-%m}"]
    if len(full) >= 2 and all(months[m]["mean_bps"] > SLIP_DEMOTE_RATIO * months[m]["model_bps"] for m in full[-2:]):
        breaches.append({"check": "live_slippage_demotion", "tier": LOG,
                         "detail": "mean auction slippage " + ", ".join(
                             f"{m} {months[m]['mean_bps']:+.1f} bps" for m in full[-2:])
                                   + f" > {SLIP_DEMOTE_RATIO:g}× model two months running (D2: drop one rung of "
                                     f"active_cap)"})
    verdict = ("fail" if any(b["tier"] == HALT_SAFE for b in breaches) else
               "investigate" if breaches else "pass")
    out.update(breaches=breaches, verdict=verdict)
    return out


def findings(summary: dict[str, Any]) -> tuple[list[Finding], set[str]]:
    """Monitor findings from a summary; every bar is evaluated once a session is complete."""
    if not summary.get("sessions"):
        return [], set()
    merged: dict[str, Finding] = {}
    for b in summary.get("breaches", []):
        f = merged.get(b["check"])
        if f is None:
            merged[b["check"]] = Finding(b["check"], b["tier"], b["detail"],
                                         {"shadow": {k: summary.get(k) for k in (
                                             "through", "cumulative_gap", "te_annualized", "attribution",
                                             "worst_fill", "verdict")}})
        else:
            f.detail += "; " + b["detail"]
    return list(merged.values()), set(CHECKS)


def plain_attribution(attr: Mapping[str, float]) -> str:
    names = {"slippage": "fill prices", "timing": "trade timing", "cash_drag": "idle cash", "fees": "fees"}
    return ", ".join(f"{names[k]} {attr[k]:+.2%}" for k in ("slippage", "timing", "cash_drag", "fees") if k in attr)
