"""Daily paper report: ``reports/<slot or paper>/YYYY-MM-DD.json`` (everything) + ``.md`` (human summary).

Dry runs write ``YYYY-MM-DD.dry-run.{json,md}`` so they never overwrite a real run's report.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any


def _pct(x: Any) -> str:
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:+.2%}"


def _usd(x: Any) -> str:
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"${x:,.2f}"


def _bps(x: Any) -> str:
    return "n/a" if x is None else f"{x:+.1f} bps"


def _num(x: Any) -> str:
    return "n/a" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:.2f}"


def risk_adjusted_line(ra: dict | None) -> str:
    """One report bullet: Sharpe at rf = 0 and after T-bills, paper vs SPY."""
    if not ra:
        return "- Sharpe since start: n/a"
    if ra.get("error"):
        return f"- Sharpe since start: n/a ({ra['error']})"
    if "sharpe" not in ra:
        return f"- Sharpe since start: n/a ({ra.get('days', 0)} daily returns; {ra.get('note', '')})"
    return (f"- Sharpe since start ({ra['days']} days), paper / SPY: rf = 0 **{_num(ra.get('sharpe'))}** / "
            f"{_num(ra.get('bench_sharpe'))}; after T-bills (return per unit of risk, after counting the interest "
            f"cash earns; {ra.get('rf_source', 'none')}) **{_num(ra.get('sharpe_excess'))}** / "
            f"{_num(ra.get('bench_sharpe_excess'))}. SPY is price return (dividends not counted).")


def render_markdown(r: dict) -> str:
    L: list[str] = []
    slot = f"[{r['slot']}] " if r.get("slot") else ""
    title = f"# Paper run {r.get('fill_date')}: {slot}{r.get('strategy')} ({r.get('mode')})"
    if r.get("phase") == "postopen":
        title = f"# Post-open pass {r.get('session')}: {slot}{r.get('strategy')} ({r.get('mode')})"
    L += [title, "", f"- **Status:** {r.get('status')}" + (f" ({r['reason']})" if r.get("reason") else ""),
          f"- Generated {r.get('generated_at')} (clock {r.get('now')}); decision close **{r.get('decision_date')}** "
          f"→ fill at the open of **{r.get('fill_date')}**; in OPG window: {r.get('in_window')}",
          f"- Params: `{json.dumps(r.get('params', {}), sort_keys=True)}`"]
    op = r.get("order_policy")
    if op:
        used = r.get("order_policy_used") or op
        desc = (f"collar ±{used['collar_pct']:.1%} around the prior close (limit-on-open whole shares, `day` limit "
                f"fractional; unfilled legs retried up to {used['max_retries']}×)" if used["mode"] == "collar"
                else "market (OPG whole shares + `day` fractional)")
        L.append(f"- Order policy: {desc}")
    if r.get("trade_reason") is not None or r.get("decision"):
        d = r.get("decision", {})
        L.append(f"- Rebalance: {d.get('rebalance')} · decision day: {d.get('is_decision_day')} · "
                 f"last decision {d.get('last_decision')} · trade reason: **{r.get('trade_reason')}**")
    if r.get("kill_switch"):
        L.append(f"- ⚠️ Kill switch: **{r['kill_switch']}**")
    if r.get("error"):
        L.append(f"- ❌ Error: `{r['error']}`")
    for n in r.get("notes", []):
        L.append(f"- Note: {n}")
    a = r.get("account")
    if a:
        L += ["", "## Account", "", "| Equity | Cash | Buying power (non-margin) | Equity at last close |",
              "|---:|---:|---:|---:|",
              f"| {_usd(a['equity'])} | {_usd(a['cash'])} | {_usd(a['buying_power'])} | {_usd(a.get('last_equity'))} |"]
    pos = r.get("positions")
    if pos:
        L += ["", "## Positions (before this run's orders)", "", "| Symbol | Qty | Close | Value | Weight |",
              "|---|---:|---:|---:|---:|"]
        for s, p in sorted(pos.items()):
            w = p.get("weight")
            ws = "n/a" if w is None or (isinstance(w, float) and math.isnan(w)) else f"{w:.2%}"
            L.append(f"| {s} | {p['qty']:g} | {_usd(p.get('price'))} | {_usd(p.get('value'))} | {ws} |")
    elif a:
        L += ["", "## Positions", "", "(none)"]
    plan = r.get("plan")
    if plan:
        L += ["", "## Plan", "", f"- Turnover {plan['turnover']:.2%} (limit {plan['turnover_limit']:.2%}); "
              f"buys {_usd(plan['buy_notional'])}, sells {_usd(plan['sell_notional'])}; equity used "
              f"{_usd(plan['equity_used'])}"]
        for n in plan.get("notes", []):
            L.append(f"- {n}")
    veh = r.get("vehicles")
    if veh:      # execution vehicles (execution/vehicles.py): only when a map is configured or was recorded
        act = veh.get("active") or {}
        L += ["", "## Execution vehicles (signal → traded)", ""]
        if act:
            px = veh.get("prices") or {}
            L += ["| Signal | Traded | Signal close | Traded close |", "|---|---|---:|---:|"]
            L += [f"| {s} | {t} | {_usd(px.get(s))} | {_usd(px.get(t))} |" for s, t in sorted(act.items())]
        else:
            L.append("- No active pair: orders use the signal symbols.")
        for f in veh.get("fallbacks") or []:
            L.append(f"- ⚠️ Fallback: {f['signal']} traded instead of {f['vehicle']} ({f['reason']})")
        for k in veh.get("kept") or []:
            L.append(f"- ⚠️ Kept {k['signal']} → {k['vehicle']} although {k['reason']} (held)")
        for x in veh.get("transitions") or []:
            L.append(f"- Transition: sell {x['held']} ({x['qty']:g} sh) → buy {x['replacement']} ({x['why']})")
        if veh.get("transition_turnover"):
            L.append(f"- Rotation turnover added to the limit: {veh['transition_turnover']:.2%}")
    orders = r.get("orders", [])
    L += ["", f"## Orders ({len(orders)})", ""]
    if orders:
        L += ["| Symbol | Side | Qty | TIF | Type | Limit | Est. price | Est. notional | Status | Client order id |",
              "|---|---|---:|---|---|---:|---:|---:|---|---|"]
        for o in orders:
            st = o["status"] + (f" / broker: {o['broker_status']}" if o.get("broker_status") else "")
            lim = _usd(o["limit_price"]) if o.get("limit_price") is not None else "-"
            L.append(f"| {o['symbol']} | {o['side']} | {o['qty']:g} | {o['tif']} | {o.get('order_type', 'market')} | "
                     f"{lim} | {_usd(o['est_price'])} | {_usd(o['est_notional'])} | {st} | "
                     f"`{o.get('client_order_id')}` |")
    else:
        L.append("(none)")
    sk = r.get("skipped", [])
    if sk:
        L += ["", f"## Skipped ({len(sk)})", "", "| Symbol | Target w | Current w | Why |", "|---|---:|---:|---|"]
        for s in sk[:200]:
            cw = s.get("current_weight")
            cws = "n/a" if cw is None or (isinstance(cw, float) and math.isnan(cw)) else f"{cw:.4f}"
            L.append(f"| {s['symbol']} | {s['target_weight']:.4f} | {cws} | {s['reason']} |")
    checks = r.get("checks", [])
    if checks:
        L += ["", "## Safeguards", "", "| Check | Symbol | OK | Action | Detail |", "|---|---|---|---|---|"]
        for c in checks:
            L.append(f"| {c['name']} | {c.get('symbol') or ''} | {'✅' if c['ok'] else '❌'} | {c['action']} | "
                     f"{c['detail']} |")
    perf = r.get("performance")
    if perf and "start_session" in perf:
        L += ["", "## Performance since start", "",
              f"- Start: close of {perf['start_session']}, equity {_usd(perf['start_equity'])}",
              f"- Paper: **{_pct(perf.get('paper_return'))}** · SPY (price return, split-adjusted): "
              f"**{_pct(perf.get('spy_return'))}**"]
        L.append(risk_adjusted_line(perf.get("risk_adjusted")))
        tr = perf.get("tracking") or {}
        L += ["", "## Shadow test (paper vs simulator)", "",
              f"- Simulator: fills each logged target at the open with {perf['assumed_slippage_bps']:g} bps slippage "
              f"(backtest convention), marks at the close.",
              f"- Days compared: {tr.get('days', 0)}; paper {_pct(tr.get('paper_return'))} vs simulated "
              f"{_pct(tr.get('sim_return'))}; cumulative gap **{_pct(tr.get('cumulative_gap'))}**; "
              f"annualized tracking error {_pct(tr.get('te_annualized'))}"]
        last = perf.get("shadow_fills_last") or []
        sl = perf.get("shadow_slippage_last", {})
        sa = perf.get("shadow_slippage_all", {})
        L.append(f"- Latest fills vs official open: n={sl.get('n', 0)}, notional-weighted "
                 f"{_bps(sl.get('weighted_bps'))}; all-time n={sa.get('n', 0)}, {_bps(sa.get('weighted_bps'))} "
                 f"(positive = worse than the open)")
        fr = perf.get("shadow_slippage_fill_ref")
        if fr and fr.get("n"):
            L.append(f"- Post-open fills vs their fill-time reference (the pass's quote mid at submission, ~09:45 ET; "
                     f"pure execution quality, without paper's timing): n={fr['n']}, notional-weighted "
                     f"{_bps(fr.get('weighted_bps'))}")
        if last:
            L += ["", "| Fill date | Symbol | Side | Qty | Fill | Open | Slippage |",
                  "|---|---|---|---:|---:|---:|---:|"]
            for f in last:
                L.append(f"| {f['fill_date']} | {f['symbol']} | {f['side']} | {f['qty']:g} | {_usd(f['fill_price'])} |"
                         f" {_usd(f.get('open'))} | {_bps(f.get('slippage_bps'))} |")
        if perf.get("error"):
            L.append(f"- (performance error: {perf['error']})")
    rec = r.get("reconciliation")
    if rec:
        L += ["", "## Reconciliation", "", f"- Previous run fill date: {rec.get('pending_fill_date')}, "
              f"orders tracked: {rec.get('pending_orders')}, never submitted: {len(rec.get('never_submitted', []))}, "
              f"unknown orders: {len(rec.get('unknown_orders', []))}"]
        for c in rec.get("collar_unfilled") or []:
            L.append(f"- Not filled (collar, expected): {c['symbol']} {c['side']} {c['filled_qty']:g}/{c['qty']:g} "
                     f"at limit {_usd(c.get('limit_price'))} ({c['status']}); retried by repair")
    if r.get("alerts"):
        L += ["", "## Alerts", ""] + [f"- ⚠️ {m}" for m in r["alerts"]]
    return "\n".join(L) + "\n"


def write_report(r: dict, report_dir: Path | str, dry_run: bool = False) -> list[Path]:
    d = Path(report_dir)
    d.mkdir(parents=True, exist_ok=True)
    stem = f"{r['fill_date']}{'.dry-run' if dry_run else ''}"
    jp, mp = d / f"{stem}.json", d / f"{stem}.md"
    for p, text in ((jp, json.dumps(r, indent=1, sort_keys=True, default=str)), (mp, render_markdown(r))):
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(text)
        tmp.replace(p)
    return [mp, jp]
