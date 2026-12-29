"""Weekly digest: a one-pager read by Claude's weekly review (Jeff doesn't read reports; nothing to act on).

Written every Friday after the close to ``reports/weekly/YYYY-MM-DD.md`` on paper-reports.
Language rule: no jargon. Percentages, dollars, and what the bot did by itself.
"""
from __future__ import annotations

import json
import math
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from alpha_bot.execution import costlog
from alpha_bot.monitor import verdict as vd
from alpha_bot.monitor.records import PaperRecords, week_start
from alpha_bot.monitor.tiers import HALT_SAFE

NAMES = {"SPY": "S&P 500 fund (SPY): the 500 biggest US companies",
         "BIL": "Treasury bills fund (BIL): very short US government loans, basically cash that earns interest",
         "IEF": "medium-term US government bonds fund (IEF)", "GLD": "gold fund (GLD)", "QQQ": "Nasdaq-100 fund (QQQ)"}
WHY = {"bootstrap": "first day: the bot bought its starting mix",
       "strategy_switch": "strategy switch: the bot sold the old strategy's holdings and bought the new mix",
       "rebalance_day": "market swings changed the bot's target, so it rebalanced between stocks and Treasury bills "
                        "to keep its risk steady",
       "repair": "it finished an earlier trade that hadn't fully gone through",
       "resume": "it caught up on a trade it had skipped during a safety pause or a missed day",
       "rerun": "it re-ran the same day's planned trade after an interruption",
       "kill_switch_flatten": "it sold everything because the kill switch was set"}
TIER_WORDS = {"HALT_SAFE": "Safety pause: no new trades until this clears (checked daily, resumes by itself)",
              "DEGRADE": "Skipping trades until the next check passes (resumes by itself)",
              "LOG": "Noted for the maintenance check; trading continues normally"}
HEALTH_WORDS = {"green": "🟢 **GREEN**: everything ran normally.",
                "yellow": "🟡 **YELLOW**: the bot is running; a few things are being watched (see Alerts).",
                "red": "🔴 **RED**: the bot paused new trades as a safety measure. It keeps checking every day and "
                       "resumes by itself once the problem clears."}


def _plain_heal(actions: list[str]) -> list[str]:
    out = []
    for a in actions:
        s = ("set it up to catch up on the missed trade at the next run" if "RESYNC" in a else
             "canceled leftover orders" if a.startswith("cancel") else
             "retried automatically" if "retried" in a else
             "it will finish any incomplete trade over the next days" if "repairs" in a else None)
        if s and s not in out:
            out.append(s)
    return out


def _pct(x: float | None, digits: int = 2) -> str:
    return "n/a" if x is None or (isinstance(x, float) and not math.isfinite(x)) else f"{x:+.{digits}%}"


def _usd(x: float | None) -> str:
    return "n/a" if x is None else f"${x:,.0f}"


def _ret(s: pd.Series, base_day: pd.Timestamp, end_day: pd.Timestamp) -> tuple[float | None, str | None]:
    s = s.dropna().sort_index()
    a, b = s.loc[:base_day], s.loc[:end_day]
    if not len(a) or not len(b) or b.index[-1] <= a.index[-1]:
        return (0.0 if len(a) and len(b) else None), (str(b.index[-1].date()) if len(b) else None)
    return float(b.iloc[-1] / a.iloc[-1] - 1), str(b.index[-1].date())


def risk_section(equity: pd.Series, spy: pd.Series | None, rf: pd.Series | None) -> list[str]:
    """Plain-English "return per unit of risk" (Sharpe after T-bills) since the start."""
    from alpha_bot.reports.metrics import MIN_RISK_DAYS, risk_adjusted_summary
    L = ["## Return per unit of risk", ""]
    try:
        ra = risk_adjusted_summary(equity, spy, rf)
    except ValueError:
        ra = {"days": 0, "note": "rates unavailable"}
    if "sharpe" not in ra:
        L += [f"Not enough history yet (this needs at least {MIN_RISK_DAYS} trading days; there are "
              f"{ra.get('days', 0)}).", ""]
        return L
    if ra.get("sharpe_excess") is None:
        L += ["Not available this week (couldn't get Treasury bill interest rates).", ""]
        return L
    rate = float(pd.Series(rf).reindex(equity.index).dropna().mean() * 252) if rf is not None else float("nan")
    rate_txt = f" (about {rate:.1%} a year lately)" if math.isfinite(rate) else ""
    spy_x = ra.get("bench_sharpe_excess")
    L += ["| | Since the start |", "|---|---:|",
          f"| The bot | {ra['sharpe_excess']:.2f} |",
          f"| S&P 500 (SPY) | {'n/a' if spy_x is None else f'{spy_x:.2f}'} |", "",
          "This is the return per unit of risk, after counting the interest cash earns: how much the bot "
          f"earned above simply holding Treasury bills{rate_txt}, divided by how much its value swung up "
          "and down. Higher is better, and above zero means it beat cash. Over a few months it is mostly "
          "noise.", ""]
    return L


def spy_levels(rec: PaperRecords, spy_closes: pd.Series | None = None) -> pd.Series:
    """SPY level by session: real closes if given, else from each report's since-start SPY return."""
    if spy_closes is not None and len(spy_closes):
        return spy_closes.sort_index()
    st = (rec.state or {}).get("start") or {}
    pts = {pd.Timestamp(st["session"]): 1.0} if st.get("session") else {}
    for r in rec.reports.values():
        p = r.get("performance") or {}
        if p.get("spy_return") is not None and r.get("decision_date"):
            pts[pd.Timestamp(r["decision_date"])] = 1.0 + float(p["spy_return"])
    return pd.Series(pts, dtype=float).sort_index()


def trades_in(rec: PaperRecords, start: date, end: date, today_orders: list[dict] | None = None) -> list[dict]:
    fills = (rec.state or {}).get("shadow_fills", [])
    out = []
    for k in sorted(rec.reports):
        if not (str(start) <= k <= str(end)):
            continue
        r = rec.reports[k]
        sent = [o for o in r.get("orders", []) if str(o.get("status", "")).startswith(("submitted", "already"))]
        if not sent:
            continue
        agg: dict[tuple[str, str], dict] = {}
        for o in sent:
            a = agg.setdefault((o["symbol"], o["side"]), {"qty": 0.0, "notional": 0.0})
            a["qty"] += o["qty"]
            a["notional"] += o.get("est_notional") or 0.0
        got = [f for f in fills if f["fill_date"] == k]
        if not got and today_orders and k == str(end):
            got = [{"symbol": o["symbol"], "side": o["side"], "qty": o["filled_qty"],
                    "notional": (o["filled_qty"] or 0) * (o["filled_avg_price"] or 0)} for o in today_orders]
        filled: dict[tuple[str, str], float] = {}
        shares: dict[tuple[str, str], float] = {}
        for f in got:
            key = (f["symbol"], f["side"])
            filled[key] = filled.get(key, 0.0) + float(f.get("notional") or 0)
            shares[key] = shares.get(key, 0.0) + float(f.get("qty") or 0)
        # the fills include the post-open pass (on paper: nearly all of a trade), the report only the morning's legs:
        # show what was really traded, also for a symbol only the pass traded
        out.append({"day": k, "reason": r.get("trade_reason"), "legs": [
            {"symbol": s, "side": sd, "qty": (agg.get((s, sd)) or {}).get("qty", 0.0),
             "planned": (agg.get((s, sd)) or {}).get("notional", 0.0),
             "filled": filled.get((s, sd), 0.0) if got else None,
             "filled_qty": shares.get((s, sd), 0.0) if got else None} for s, sd in sorted(set(agg) | set(shares))]})
    return out


def render_weekly(rec: PaperRecords, today: date, days: list[date], *, health: dict[str, Any],
                  equity: pd.Series, spy: pd.Series, holdings: dict[str, float] | None, cash: float | None,
                  total_equity: float | None, holdings_asof: str, metrics: dict[str, Any],
                  resolved: list[dict], today_orders: list[dict] | None = None,
                  expect_from: date | None = None, rf: pd.Series | None = None) -> str:
    """`rf`: daily T-bill returns on the bot's equity dates (`data.riskfree.recent_tbill_returns`),
    for the "return per unit of risk" section. None → that section says it's not available."""
    st = rec.state or {}
    start = st.get("start") or {}
    ws = week_start(today)
    base = pd.Timestamp(ws - timedelta(days=1))
    end = pd.Timestamp(today)
    L = [f"# Weekly bot report {today}", "", f"**Health:** {HEALTH_WORDS[health['health']]}", ""]
    if not start:
        L += ["The bot hasn't completed its first trading day yet, so there is nothing to compare.", ""]
    else:
        s0 = pd.Timestamp(start["session"])
        eq = equity.copy()
        eq.loc[s0] = eq.get(s0, start.get("equity"))
        # both rows end on the same day: the last one with a figure for the bot AND for SPY (2026-12-11 and 12-25: the
        # bot's row ran one or two sessions past SPY's)
        if len(eq.dropna()) and len(spy.dropna()):
            end = min(end, eq.dropna().index.max(), spy.dropna().index.max())
        # ... and start on the same day: a missing equity row (a day nothing ran) moves BOTH rows' starting point
        w0 = max(base, s0)
        have = eq.dropna().index
        w0 = have[have <= w0].max() if (have <= w0).any() else w0
        bw, bw_d = _ret(eq, w0, end)
        bs, _ = _ret(eq, s0, end)
        sw, sw_d = _ret(spy, w0, end)
        ss, _ = _ret(spy, s0, end)
        L += ["## How did it do?", "", f"| | This week | Since the start ({start['session']}) |", "|---|---:|---:|",
              f"| The bot | {_pct(bw)} | {_pct(bs)} |", f"| S&P 500 (SPY) | {_pct(sw)} | {_pct(ss)} |", ""]
        # SPY is known through the last decision date, the bot through today's close: compare the same days only
        spy_days = spy.dropna().index
        cmp_end = min(end, spy_days.max()) if len(spy_days) else end
        bc, _ = _ret(eq, s0, cmp_end)
        if bc is not None and ss is not None:
            diff = bc - ss
            word = "ahead of" if diff > 0.0005 else "behind" if diff < -0.0005 else "even with"
            L.append(f"Since the start the bot is **{word}** the S&P 500 ({_pct(diff)} difference over the same "
                     f"days, through {cmp_end.date()}). "
                     f"Its goal is smaller drops than the S&P 500 in bad markets, so it can trail a little when "
                     f"markets rise. Short-term differences mean very little.")
        L.append(f"_Bot figures through {bw_d or 'n/a'}, S&P 500 through {sw_d or 'n/a'}._")
        due = [x for x in days if s0.date() <= x <= base.date()]
        if due and w0.date() < max(due):
            L.append(f"_The bot's value at the {max(due)} close was not recorded, so \"this week\" starts at the "
                     f"{w0.date()} close for both._")
        L.append("")
        L += risk_section(eq[eq.index >= s0], spy, rf)
    L += ["## What it owns now", ""]
    if holdings is None:
        L += ["(not available)", ""]
    else:
        L += ["| Holding | Value | Share of account |", "|---|---:|---:|"]
        for s, v in sorted(holdings.items(), key=lambda kv: -kv[1]):
            share = v / total_equity if total_equity else None
            L.append(f"| {NAMES.get(s, s)} | {_usd(v)} | {share:.0%} |" if share is not None else
                     f"| {NAMES.get(s, s)} | {_usd(v)} | n/a |")
        if cash is not None:
            share = f"{cash / total_equity:.0%}" if total_equity else ""
            L.append(f"| Cash | {_usd(cash)} | {share} |")
        L += [f"| **Total** | **{_usd(total_equity)}** | |", "", f"_As of {holdings_asof}._", ""]
    L += ["## Trades this week", ""]
    tr = trades_in(rec, ws, today, today_orders)
    if not tr:
        L += ["No trades. That's normal: the bot only trades when its target mix of stocks and Treasury bills "
              "moves by more than 10 percentage points.", ""]
    for t in tr:
        d = date.fromisoformat(t["day"])
        L.append(f"- **{d:%a %b} {d.day}**: {WHY.get(t['reason'], t['reason'] or 'scheduled trade')}.")
        for g in t["legs"]:
            verb = "Bought" if g["side"] == "buy" else "Sold"
            if g["filled"] is None:
                L.append(f"  - {'Buy' if verb == 'Bought' else 'Sell'} order, {round(g['qty'], 2):,.10g} shares of "
                         f"{g['symbol']} (about {_usd(g['planned'])}); fills confirmed next morning")
            elif not g["filled_qty"]:
                L.append(f"  - {'Buy' if verb == 'Bought' else 'Sell'} order for {round(g['qty'], 2):,.10g} shares of "
                         f"{g['symbol']} did not fill")
            else:
                L.append(f"  - {verb} {round(g['filled_qty'], 2):,.10g} shares of {g['symbol']} for "
                         f"{_usd(g['filled'])}")
    if tr:
        L.append("")
    L += ["## Alerts", ""]
    open_alerts = health.get("open_alerts_detail", [])
    if not open_alerts and not resolved:
        L += ["None this week.", ""]
    for a in sorted(open_alerts, key=lambda a: a["tier"] != HALT_SAFE):
        L.append(f"- **{a['title']}** (since {a['first_seen']}). {TIER_WORDS[a['tier']]}.")
        did = _plain_heal(a.get("self_heal") or [])
        if did:
            L.append(f"  - What the bot already did: {'; '.join(did)}.")
    for a in resolved:
        L.append(f"- ✅ Fixed itself: {a.get('title', a['id'])} (open {a.get('first_seen')} → cleared "
                 f"{a.get('resolved_at')}).")
    if open_alerts or resolved:
        L.append("")
    L += ["## Does real trading match the simulation?", ""]
    trk = metrics.get("tracking") or {}
    fills = metrics.get("fills") or {}
    cost = costlog.digest_line(st.get("cost_log") or [])     # slots with cost_log: true (execution/costlog.py)
    if trk.get("cumulative_gap") is None and not fills and cost is None:
        L += ["Not enough trading days yet to compare.", ""]
    else:
        if cost is not None:
            L.append(cost)
        if trk.get("cumulative_gap") is not None:
            ok = abs(trk["cumulative_gap"]) <= 0.01
            L.append(f"- Real results vs the simulation: {_pct(trk['cumulative_gap'])} difference over "
                     f"{trk.get('days', 0)} trading days ({'healthy' if ok else 'larger than we like'}; we want it "
                     f"within ±1%).")
        if fills.get("weighted_bps") is not None:
            L.append(f"- Trade prices were on average {abs(fills['weighted_bps']) / 1e4:.2%} "
                     f"{'worse' if fills['weighted_bps'] > 0 else 'better'} than the opening price "
                     f"(the simulation assumes 0.05% worse), over {fills['n']} fills.")
        L.append("")
    first = expect_from or rec.first_execute_day()
    ran = [d for d in days if ws <= d <= today and first is not None and d >= first]
    # "ran" is not "could trade": a run held by the bot's own safety pause, or outside the order window, placed
    # nothing (2026-12-11, 12-16..18). One verdict per session (monitor/verdict.py)
    blocked = [b for b in (vd.stock_verdict(rec, d) for d in ran) if not b["could_trade"]]
    st_ = health.get("selftest") or {}
    if not st_:
        selftest = "not run"
    elif {"selftest_tests", "selftest_dryrun"} & {a.get("id") for a in open_alerts}:   # what the DEGRADE hold follows
        selftest = "FAILED (new trades are skipped until it passes again)"
    elif st_.get("incomplete"):
        selftest = "the tests did not finish in time, so there is no result (trading is not affected)"
    elif st_.get("failed_other"):
        selftest = "some tests outside the trading code failed (trading is not affected)"
    elif st_.get("tests_rc") == 0 and st_.get("dryrun_rc") == 0:
        selftest = "passed"
    else:
        part = [w for k, w in (("tests_rc", "tests"), ("dryrun_rc", "practice run")) if st_.get(k) == 0]
        selftest = f"{' and '.join(part)} passed; the rest was not run" if part else "not run"
    L += ["## Self-checks", "",
          (f"- Daily runs: the bot could trade on {len(ran) - len(blocked)} of {len(ran)} trading days this week."
           if ran else "- Daily runs: none expected yet this week (the bot hasn't started)."),
          *[f"  - **{date.fromisoformat(b['session']):%a %b %d}**: it could not trade: {vd.plain(vd.brief(b))}."
            for b in blocked],
          f"- Nightly self-test (tests + practice run): {selftest}.",
          "", "_You don't need to do anything. Machine-readable details for the maintenance check are in "
              "`health.json` and `alerts/` on this branch._", ""]
    return "\n".join(L)


def resolved_between(root: Path, start: date, end: date, alerts_dir: Path | None = None) -> list[dict]:
    d = (Path(alerts_dir) if alerts_dir is not None else Path(root) / "alerts") / "resolved"
    out = []
    if d.exists():
        for p in sorted(d.glob("*.json")):
            try:
                a = json.loads(p.read_text())
            except ValueError:
                continue
            if a.get("resolved_at") and str(start) <= a["resolved_at"] <= str(end):
                out.append(a)
    return out
