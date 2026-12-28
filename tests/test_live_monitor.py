"""The LIVE account's monitor (monitor/live.py) and the Part G shadow test (monitor/live_shadow.py), offline.

`FakeLiveMonth` writes, session by session, exactly the files the live engine (execution/live_mode.py) leaves on the
live-reports branch (the morning report, runs.log, the engine state's equity log / decisions / fills, the circuit
breaker's flag), for a fake live account trading IVV through May 2027, with a simulator twin that fills at the open
+ 5 bps. The monitor runs every evening after the close, as monitor.yml would. No broker, no keys, no network.
"""
from __future__ import annotations

import json
from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pytest

from alpha_bot.monitor import live as lm
from alpha_bot.monitor import live_shadow as ls
from alpha_bot.monitor.flags import BREAKER_FILE, HALT_FILE, write_flag
from alpha_bot.monitor.records import Layout, sessions
from alpha_bot.monitor.tiers import HALT_SAFE, LOG

NY = ZoneInfo("America/New_York")
STRAT = "b1"
CAP = 5000.0
LIVE_CFG = {"live_enabled": True, "approved_by": "Jeff", "capital_cap": CAP, "active_cap": CAP,
            "account_type": "roth_ira", "account_number": "LIVE0001", "approval_date": "2027-04-26",
            "strategy": STRAT, "paper_slot": "slot1", "book": "unlevered", "vehicles": {"SPY": "IVV"}}


class FakeLiveMonth:
    """A fake live account + its simulator over 2027-04-30 .. 2027-05-28 (module doc)."""

    def __init__(self, tmp: Path, *, slip_bps: float = 5.0, miss: date | None = None, deposit: date | None = None,
                 trip: date | None = None, clear: date | None = None, short: date | None = None,
                 configured: bool = True) -> None:
        self.repo, self.root = tmp / "repo", tmp / "live-reports"
        if configured:
            (self.repo / "config").mkdir(parents=True)
            (self.repo / "config" / "live.json").write_text(json.dumps(LIVE_CFG))
        else:
            self.repo.mkdir(parents=True)
        self.lay = Layout(self.root, "live")
        self.days, _ = sessions(date(2027, 4, 30), date(2027, 5, 28))
        rng = np.random.default_rng(11)
        n = len(self.days)
        self.close = {d: float(c) for d, c in zip(self.days, 500 * np.cumprod(1 + rng.normal(0.0004, 0.01, n)),
                                                   strict=True)}
        self.open = {d: self.close[p] * (1 + float(rng.normal(0, 0.002)))
                     for p, d in zip(self.days, self.days[1:], strict=False)}
        self.slip, self.miss, self.deposit = slip_bps, miss, deposit
        self.trip, self.clear, self.short = trip, clear, short
        self.trades = {self.days[1]: (0.98, "bootstrap"), date(2027, 5, 17): (0.96, "rebalance_day")}
        self.dq = self.sdq = 0.0
        self.cash = self.scash = CAP
        self.q = self.sq = 0.0
        self.eq = {self.days[0]: CAP}
        self.seq = {self.days[0]: CAP}
        self.after = 0.0                 # deposit that arrived after the last close (in cash, not in equity)
        self.carry = 0.0                 # ... carried into the next record's before_close
        self.pending_fills: list[dict] = []
        self.state = {"strategy": STRAT, "start": {"session": str(self.days[0]), "equity": CAP, "cash": CAP,
                                                   "positions_value": {}},
                      "equity_log": {}, "decisions": [], "shadow_fills": [], "last_target": {"weights": {"IVV": 0.98}}}
        self.out: dict[date, dict] = {}

    # ---------------------------------------------------------------- files
    def _write_state(self) -> None:
        p = self.lay.state_dir / f"{STRAT}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.state))

    def _morning(self, d: date, p: date) -> None:
        """The live engine's morning run of fill day `d` (decision = the close of `p`)."""
        self.state["equity_log"][str(p)] = self.eq[p]
        self.state["shadow_fills"] += self.pending_fills
        self.pending_fills = []
        flows = {"before_close": self.carry, "after_close": 0.0, "carried_in": self.carry, "rows": []}
        self.carry = 0.0
        if self.deposit == d:
            self.cash += 1000.0
            self.after = 1000.0
            flows.update(after_close=1000.0, rows=[{"id": "cf-1", "day": str(d), "amount": 1000.0, "kind": "CSD",
                                                    "where": "after_close"}])
        cbi = {"decision_date": str(p), "status": "ok", "flows": flows}
        hold = None
        if self.trip == d:
            write_flag(self.lay.state_dir, BREAKER_FILE, {"since": str(p), "set_by": "circuit_breaker",
                                                          "reasons": ["phantom loss: broker equity 2.6% below books"],
                                                          "alerts": ["circuit_breaker: phantom loss"], "rechecks": []})
        if (self.lay.state_dir / BREAKER_FILE).exists():
            if self.clear == d:
                (self.lay.state_dir / BREAKER_FILE).unlink()
                cbi["status"] = "cleared"
            else:
                cbi["status"] = "tripped" if self.trip == d else "held"
                hold = {"tier": "CIRCUIT_BREAKER", "alerts": ["circuit_breaker: phantom loss"], "since": str(p)}
        orders = []
        side_reason = self.trades.get(d)
        if side_reason and hold is None:
            w = side_reason[0]           # trade to weight w of equity at the prior close (deposits included)
            # the live engine sizes to min(equity, active_cap); the simulator has no cap
            self.dq = w * min(self.cash + self.q * self.close[p], CAP) / self.close[p] - self.q
            self.sdq = w * (self.scash + self.sq * self.close[p]) / self.close[p] - self.sq
            side = "buy" if self.dq > 0 else "sell"
            cid = f"L-{d:%Y%m%d}-b1-IVV-{side}"
            orders = [{"symbol": "IVV", "side": side, "qty": 1.0, "client_order_id": cid, "status": "submitted (new)",
                       "order_type": "limit", "limit_price": self.close[p] * 1.02, "est_notional": 1.0}]
            self.state["decisions"].append({"fill_date": str(d), "weights": {"IVV": w}, "trade": True})
        qty = -1.0 if self.short == d else self.q
        rep = {"mode": "execute", "strategy": STRAT, "fill_date": str(d), "status": "ok", "decision_date": str(p),
               "trade_reason": side_reason[1] if side_reason else None,
               "decision": {"rebalance": "monthly", "is_decision_day": bool(side_reason)},
               "account": {"equity": self.eq[p] + self.after, "cash": self.cash, "buying_power": self.cash,
                           "last_equity": self.eq[p], "account_number": "LIVE0001"},
               "positions": ({"IVV": {"qty": qty, "price": self.close[p], "value": qty * self.close[p],
                                      "weight": qty * self.close[p] / self.eq[p]}} if self.q else {}),
               "performance": {"sim_equity_last": self.seq[p], "assumed_slippage_bps": 5.0,
                               "spy_return": self.close[p] / self.close[self.days[0]] - 1},
               "circuit_breaker": cbi, "monitor_hold": hold, "orders": orders,
               "rebalance_config": {"cash_buffer": 0.01}, "checks": [{"name": "reconciliation", "ok": True}]}
        if orders:
            rep["live_caps"] = {"capital_cap": CAP, "active_cap": CAP, "ok": True,
                                "post_trade_holdings": (self.q + self.dq) * self.close[p]}
        self.lay.report_dir.mkdir(parents=True, exist_ok=True)
        (self.lay.report_dir / f"{d}.json").write_text(json.dumps(rep))
        with (self.lay.report_dir / "runs.log").open("a") as fh:
            fh.write(f"{d}T08:51:00-04:00 {STRAT} execute ok: fill {d}, {len(orders)} orders, reason=x run=1\n")
        self._write_state()

    def _trade(self, d: date, p: date, rep_orders: bool) -> None:
        side_reason = self.trades.get(d)
        if not side_reason or not rep_orders:
            return
        o = self.open[d]
        sgn, ssgn = np.sign(self.dq), np.sign(self.sdq)
        lp, sp = o * (1 + sgn * self.slip / 1e4), o * (1 + ssgn * 5 / 1e4)
        self.cash -= self.dq * lp
        self.scash -= self.sdq * sp
        self.q += self.dq
        self.sq += self.sdq
        side, qty = ("buy" if sgn > 0 else "sell"), abs(self.dq)
        self.pending_fills.append({"fill_date": str(d), "symbol": "IVV", "side": side, "qty": qty, "fill_price": lp,
                                   "open": o, "slippage_bps": (1 if side == "buy" else -1) * (lp / o - 1) * 1e4,
                                   "notional": qty * lp, "client_order_id": f"L-{d:%Y%m%d}-b1-IVV-{side}"})

    def run(self, until: date | None = None) -> FakeLiveMonth:
        for p, d in zip(self.days, self.days[1:], strict=False):
            if until and d > until:
                break
            sent = False
            if d != self.miss:
                self._morning(d, p)
                sent = not (self.lay.state_dir / BREAKER_FILE).exists()
            elif self.trades.get(d):             # a missed rebalance morning: the trade waits
                self.trades[date(2027, 5, 18)] = self.trades.pop(d)
            self._trade(d, p, sent)
            self.eq[d] = self.cash + self.q * self.close[d]
            if self.after:
                self.carry, self.after = self.after, 0.0
            self.seq[d] = self.scash + self.sq * self.close[d]
            self.out[d] = lm.run_live_monitor(self.repo, self.root, today=d,
                                              now=datetime.combine(d, time(17, 30), NY))
        return self

    def checks(self, d: date) -> dict[str, str]:
        return {f.check: f.tier for f in self.out[d]["findings"]}


DAYS = sessions(date(2027, 5, 3), date(2027, 5, 28))[0]
LAST = DAYS[-1]


# ====================================================================== the month
def test_clean_month_passes_with_no_alert(tmp_path):
    m = FakeLiveMonth(tmp_path).run()
    for d in DAYS:
        assert m.checks(d) == {}, (d, m.out[d]["findings"])
    h = m.out[LAST]["health"]
    assert h["health"] == "green" and h["tier"] == "OK" and h["slot"] == "live"
    sh = h["live"]["shadow"]
    assert sh["verdict"] == "pass" and sh["sessions"] == len(DAYS) - 1 and abs(sh["cumulative_gap"]) < 1e-4
    assert sh["in_part_g"] and sh["part_g_day"] == len(DAYS) - 1
    # the daily Part G files and the summary
    sd = m.lay.monitor_dir / "shadow"
    assert (sd / "summary.json").exists() and (sd / f"{DAYS[-2]}.json").exists()
    row = json.loads((sd / f"{DAYS[0]}.json").read_text())
    assert row["fills"][0]["predicted_price"] == pytest.approx(m.open[DAYS[0]] * 1.0005)
    assert set(row["attribution"]) == {"slippage", "timing", "cash_drag", "fees"}
    # the May 17 sell pays SEC fees the simulator doesn't charge: attributed to fees
    fee_row = json.loads((sd / "2027-05-17.json").read_text())
    assert fee_row["fees_model"] > 0 and fee_row["attribution"]["fees"] < 0
    # Friday weekly page: plain English, labelled LIVE
    wk = (m.lay.weekly_dir / f"{LAST}.md").read_text()
    for s in ("LIVE account (real money)", "What it held", "What it did this week", "S&P 500", "its own model",
              "Verdict: on track", "None this week."):
        assert s in wk, s
    assert (m.lay.root / "health" / "live.json").exists()


def test_slippage_leak_is_found(tmp_path):
    m = FakeLiveMonth(tmp_path, slip_bps=60.0).run()
    first = DAYS[1]                       # the bootstrap fill of May 3 is recorded on May 4's morning
    c = m.checks(first)
    assert c["live_fill_worse"] == LOG and c["live_shadow_gap"] == LOG
    sh = m.out[first]["health"]["live"]["shadow"]
    assert sh["verdict"] == "investigate" and sh["attribution"]["slippage"] < -0.005
    assert abs(sh["attribution"]["slippage"] - sh["cumulative_gap"]) < 0.001      # explained by fill prices
    assert "live_shadow_break" not in c                                           # inside D1's ±1.0%
    assert m.out[LAST]["health"]["tier"] == LOG and "live_shadow_gap" in m.out[LAST]["health"]["open_alerts"]


def test_slippage_beyond_d1_halts(tmp_path):
    m = FakeLiveMonth(tmp_path, slip_bps=130.0).run(until=DAYS[1])
    assert m.checks(DAYS[1])["live_shadow_break"] == HALT_SAFE
    assert (m.lay.state_dir / HALT_FILE).exists()
    assert m.out[DAYS[1]]["health"]["live"]["shadow"]["verdict"] == "fail"


def test_missed_day(tmp_path):
    miss = date(2027, 5, 12)
    m = FakeLiveMonth(tmp_path, miss=miss).run()
    c = m.checks(miss)
    assert c["missed_run"] == LOG and c["session_not_traded"] == LOG
    assert (m.lay.state_dir / "RESYNC").exists() or m.out[miss]["self_heal"]
    assert m.out[miss]["health"]["not_traded_recent"][-1]["session"] == str(miss)
    nxt = date(2027, 5, 13)
    assert "missed_run" not in m.checks(nxt)
    assert m.out[LAST]["health"]["live"]["shadow"]["verdict"] == "pass"


def test_breaker_trip_is_red_and_clears(tmp_path):
    trip, clear = date(2027, 5, 17), date(2027, 5, 19)
    m = FakeLiveMonth(tmp_path, trip=trip, clear=clear).run()
    c = m.checks(trip)
    assert c["live_circuit_breaker"] == LOG and c["session_not_traded"] == LOG
    h = m.out[trip]["health"]
    assert h["health"] == "red" and h["live"]["breaker"]["holding"] and h["flags"]["engine_hold"]["tier"] == \
        "CIRCUIT_BREAKER"
    assert not (m.lay.state_dir / HALT_FILE).exists()    # the monitor adds no hold of its own
    assert "live_circuit_breaker" in m.checks(date(2027, 5, 18))
    assert "live_circuit_breaker" not in m.checks(clear)
    assert m.out[clear]["health"]["health"] != "red"
    wk = (m.lay.weekly_dir / "2027-05-21.md").read_text()
    assert "LIVE account" in wk


def test_deposit_is_seen_and_not_a_tracking_gap(tmp_path):
    dep = date(2027, 5, 10)
    m = FakeLiveMonth(tmp_path, deposit=dep).run()
    c = m.checks(dep)
    # the deposit takes equity above active_cap: the cash above the cap is outside the book (no cash-drag alert)
    assert c == {"live_cash_flow": LOG}
    assert "deposit $1,000.00 (CSD)" in next(f.detail for f in m.out[dep]["findings"] if f.check == "live_cash_flow")
    for d in DAYS:
        assert not {"live_shadow_gap", "live_shadow_break", "tracking_gap", "tracking_break"} & set(m.checks(d)), d
    sh = m.out[LAST]["health"]["live"]["shadow"]
    assert sh["verdict"] == "pass" and abs(sh["cumulative_gap"]) < 1e-3
    assert m.out[LAST]["health"]["live"]["performance"]["net_deposits"] == pytest.approx(1000.0)
    assert m.checks(date(2027, 5, 11)) == {}                   # resolves after one clean check
    assert m.out[LAST]["health"]["live"]["holdings"]["above_cap_cash"] > 1000


def test_impossible_short_halts_then_clears(tmp_path):
    short = date(2027, 5, 12)
    m = FakeLiveMonth(tmp_path, short=short).run()
    assert m.checks(short)["live_impossible_state"] == HALT_SAFE
    assert "short position IVV" in next(f.detail for f in m.out[short]["findings"]
                                        if f.check == "live_impossible_state")
    h = m.out[short]["health"]
    assert h["health"] == "red" and h["flags"]["halt_safe"]
    assert (m.lay.state_dir / HALT_FILE).exists() is False      # cleared after two clean checks (May 13, 14)
    assert m.out[date(2027, 5, 13)]["health"]["flags"]["halt_safe"]
    assert not m.out[date(2027, 5, 14)]["health"]["flags"]["halt_safe"]


def test_no_live_account_is_a_noop(tmp_path):
    m = FakeLiveMonth(tmp_path, configured=False)
    m.root.mkdir(parents=True)
    out = lm.run_live_monitor(m.repo, m.root, today=DAYS[0])
    assert out["status"] == "not_configured"
    assert list(m.root.iterdir()) == []                          # wrote nothing
    blk = lm.combined_block(m.repo, m.root, DAYS[0])
    assert blk["configured"] is False and blk["tier"] == "OK"
    assert "No real-money account" in lm.weekly_block(m.root, DAYS[0], blk)[0]
    assert lm.main(["--root", str(m.root), "--repo", str(m.repo), "--today", str(DAYS[0])]) == 0


# ====================================================================== pieces
def test_combined_block_reports_live(tmp_path):
    m = FakeLiveMonth(tmp_path, short=date(2027, 5, 12)).run(until=date(2027, 5, 12))
    blk = lm.combined_block(m.repo, m.root, date(2027, 5, 12))
    assert blk["configured"] and blk["tier"] == HALT_SAFE and "live_impossible_state" in blk["open_alerts"]
    stale = lm.combined_block(m.repo, m.root, date(2027, 5, 13))
    assert stale["tier"] == HALT_SAFE and "monitor_missing" in stale["open_alerts"]


def test_order_outside_plan_and_hard_cap(tmp_path):
    m = FakeLiveMonth(tmp_path).run(until=DAYS[1])
    st = json.loads((m.lay.state_dir / f"{STRAT}.json").read_text())
    st["shadow_fills"].append({"fill_date": str(DAYS[1]), "symbol": "TSLA", "side": "buy", "qty": 1, "fill_price": 1,
                               "open": 1, "slippage_bps": 0, "notional": 1, "client_order_id": "manual-1"})
    (m.lay.state_dir / f"{STRAT}.json").write_text(json.dumps(st))
    rp = m.lay.report_dir / f"{DAYS[1]}.json"
    rep = json.loads(rp.read_text())
    rep["live_gate_refused"] = [{"client_order_id": "L-x", "why": "buy reserves $9 > available $1 (never borrow)"}]
    rp.write_text(json.dumps(rep))
    out = lm.run_live_monitor(m.repo, m.root, today=DAYS[1], now=datetime.combine(DAYS[1], time(18), NY))
    c = {f.check: f.tier for f in out["findings"]}
    assert c["live_order_outside_plan"] == HALT_SAFE and c["live_hard_cap"] == "DEGRADE"


def test_bar_constants_match_go_live():
    text = (Path(__file__).resolve().parents[1] / "docs" / "GO_LIVE.md").read_text()
    assert "beyond ±0.50%" in text and "worse than 25 bps" in text and "fees > 2× model" in text
    assert "TE > 150 bps over 63 sessions or cumulative gap" in text and "beyond ±1.0%" in text
    assert (ls.GAP_INVESTIGATE, ls.FILL_WORSE_BPS, ls.FEES_RATIO) == (0.005, 25.0, 2.0)
    assert (ls.GAP_HALT, ls.TE_HALT, ls.TE_MIN_SESSIONS) == (0.010, 0.015, 63)


def test_measured_fees_above_twice_model():
    rows = [{"session": "2027-05-17", "previous": "2027-05-14", "day": 1, "live_return": 0.0, "sim_return": 0.0,
             "gap": 0.0, "attribution": {"slippage": 0, "timing": 0, "cash_drag": 0, "fees": 0}, "residual": 0.0,
             "fills": [], "fees_model": 1.0, "fees_measured": 2.5, "model_bps": 5.0, "flows_known": True}]
    s = ls.summarize(rows, date(2027, 5, 17))
    assert [b["check"] for b in s["breaches"]] == ["live_fees_high"] and s["verdict"] == "investigate"


def test_combined_page_shows_live_section(tmp_path):
    from alpha_bot.execution.slots import load_slots
    from alpha_bot.monitor.combined import run_combined

    trip = date(2027, 5, 20)
    m = FakeLiveMonth(tmp_path, trip=trip).run(until=date(2027, 5, 21))
    paper = tmp_path / "paper-reports"
    paper.mkdir()
    res = run_combined(paper, load_slots(), date(2027, 5, 21), weekly="force", write=False, live_root=m.root,
                       repo=m.repo)
    h = res["health"]
    assert h["live"]["configured"] and h["live"]["health"] == "red" and h["health"] == "red"
    assert "LIVE:live_circuit_breaker" in h["open_alerts"]
    assert any(b["slot"] == "live" and b["session"] == "2027-05-21" for b in h["sessions_not_traded"])
    wk = res["weekly"]
    assert "## LIVE account (real money)" in wk and "🔴 **LIVE account (real money)**" in wk
    assert "the LIVE (real-money) account" in wk and "### What it held" in wk
    # not configured (this repository): one line, nothing else
    res2 = run_combined(paper, load_slots(), date(2027, 5, 21), weekly="force", write=False)
    assert res2["health"]["live"]["configured"] is False
    assert "No real-money account is configured yet" in res2["weekly"]


def test_capped_drift_intends_the_target_cash_buffer_when_live_reports_one():
    """Audit 2 N3: live sizes pre-open with ~2.46% but the post-open top-up invests down to the 1% target buffer;
    the monitor's intended cash is the target one."""
    from types import SimpleNamespace

    from alpha_bot.monitor.live import capped_drift

    rec = SimpleNamespace(state={"last_target": {"weights": {"SPY": 1.0}}, "params": {}}, strategy="core_portfolio")
    rep = {"account": {"equity": 1000.0, "cash": 10.0}, "positions": {"SPY": {"value": 990.0}},
           "rebalance_config": {"cash_buffer": 0.0246, "target_cash_buffer": 0.01}}
    _f, _s, m = capped_drift(rec, rep, 1000.0)
    assert abs(m["intended_cash"] - 0.01) < 1e-12
    rep["rebalance_config"] = {"cash_buffer": 0.0246}                      # a report without it: as before
    assert abs(capped_drift(rec, rep, 1000.0)[2]["intended_cash"] - 0.0246) < 1e-12


def _fees_block(m: FakeLiveMonth, d: date, block: dict) -> None:
    rp = m.lay.report_dir / f"{d}.json"
    rep = json.loads(rp.read_text())
    rep["fees"] = block
    rp.write_text(json.dumps(rep))


def test_fees_charged_from_the_engine_reports_feed_the_two_times_model_rule(tmp_path):
    """The live engine's ``fees`` blocks (`live_mode.fee_record`) are the measured fees: 10× the modeled SEC/TAF on
    the 05-17 sell fires ``live_fees_high``; a window that charged nothing is a measured 0; an unreadable read
    (``unknown``) or a paper account (``none_charged_paper``) is not measured, so the rule can't pass on it."""
    sell, nxt = date(2027, 5, 17), date(2027, 5, 18)
    m = FakeLiveMonth(tmp_path).run(until=nxt)
    from alpha_bot.monitor.records import load_records

    rec = load_records(m.root, STRAT, "live")
    rows = ls.sessions_table(rec)
    model = next(r["fees_model"] for r in rows if r["session"] == str(sell))
    assert model > 0 and all(r["fees_measured"] is None for r in rows)        # no fee block yet: unknown
    assert ls.summarize(rows, nxt)["fees_sessions_measured"] == 0
    for status in ("unknown", "none_charged_paper"):
        _fees_block(m, nxt, {"status": status})
        assert ls.measured_fees(load_records(m.root, STRAT, "live")) == {}
    _fees_block(m, nxt, {"status": "ok", "window": [str(date(2027, 5, 7)), str(sell)],
                         "by_day": {str(sell): round(10 * model, 2)}, "total": round(10 * model, 2)})
    rec = load_records(m.root, STRAT, "live")
    meas = ls.measured_fees(rec)
    assert meas[str(sell)] == pytest.approx(10 * model, abs=0.01) and meas[str(date(2027, 5, 14))] == 0.0
    s = ls.summarize(ls.sessions_table(rec), nxt)
    assert "live_fees_high" in [b["check"] for b in s["breaches"]]
    assert s["fees_model_measured_sessions"] == pytest.approx(model) and s["fees_sessions_measured"] >= 5
    out = lm.run_live_monitor(m.repo, m.root, today=nxt, now=datetime.combine(nxt, time(18), NY))
    assert {f.check for f in out["findings"]} >= {"live_fees_high"}
    # charged as modeled: no finding
    _fees_block(m, nxt, {"status": "ok", "window": [str(date(2027, 5, 7)), str(sell)],
                         "by_day": {str(sell): round(model, 2)}, "total": round(model, 2)})
    s = ls.summarize(ls.sessions_table(load_records(m.root, STRAT, "live")), nxt)
    assert "live_fees_high" not in [b["check"] for b in s["breaches"]]
