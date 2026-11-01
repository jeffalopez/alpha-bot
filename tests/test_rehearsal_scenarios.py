"""Rehearsal side scenarios (harness: tests/test_rehearsal_week.py `Desk`):

- gap-up Monday bootstrap: the market opens +1.5% (inside the 2% collar) on the all-in first trade → H1 of the
  pre-flight review (negative cash on margin-multiplier-4 accounts, then a monitor HALT_SAFE); the
  multiplier-1 control slot (slot9) is safe by construction;
- Alpaca rejects the pre-market fractional `day` limit leg (audit 2026-11 risk #1, unverified until Monday);
- month-end: the 00:30 ET prewarm dry run on an empty state the night before the monthly rebalance, then the
  real rebalance of the stock slots (2, 3, 6) on Tue 2026-12-01 after a month of reconcile-only days.
Known bugs are `xfail(strict=True)` with the repro in the reason.
"""
from __future__ import annotations

import math
import shutil
from datetime import date, datetime, time

import pandas as pd
import pytest
from test_rehearsal_week import (
    CFG,
    FRI,
    INPUT_CALLS,
    MON,
    THU,
    TUE,
    WED,
    Clock,
    Desk,
    RehearsalData,
    _assets,
    _snapshot,
    build_world,
    patch_world,
)

from alpha_bot.execution.fake import NY, FakeBroker, PaperFillModel
from alpha_bot.execution.live import LiveConfig, LiveEngine
from alpha_bot.execution.orders_policy import OrderPolicy
from alpha_bot.monitor.run import MonitorConfig, run_monitor


@pytest.fixture()
def desk_factory(tmp_path):
    made = []

    def make(slots, start: date = MON, **kw) -> Desk:
        clock = Clock(datetime.combine(start, time(7, 0), NY))
        mp = pytest.MonkeyPatch()
        patch_world(mp, clock)
        made.append(mp)
        root = tmp_path / f"pr{len(made)}"
        root.mkdir()
        return Desk.create(root, clock, slots=slots, **kw)

    yield make
    for mp in made:
        mp.undo()


def _gap_open(desk: Desk, d: date, gap: float) -> None:
    """The open is the previous close × (1 + gap) for every symbol (overrides the world's open)."""
    w = desk.world
    prev = max(x.date() for x in w.sessions if x.date() < d)
    pc = w.close_of(prev)
    op = {s: p * (1 + gap) for s, p in pc.items()}
    desk.at(d, 9, 30)
    for b in desk.brokers.values():
        b.fill_at_open(op, highs={s: p * 1.002 for s, p in op.items()}, lows={s: p * 0.998 for s, p in op.items()})
    desk.at(d, 9, 31)
    for s, b in desk.brokers.items():
        desk.cash_log.append((str(d), s, b.cash))


# ====================================================================== H1: gap-up into the bootstrap
GAP_SLOTS = ["slot1", "slot8", "slot9"]


@pytest.fixture()
def gap_week(desk_factory):
    desk = desk_factory(GAP_SLOTS)
    mon = desk.morning(MON)
    _gap_open(desk, MON, 0.015)
    desk.close(MON)
    ev = desk.monitor(MON, combined=False)
    return desk, mon, ev


def test_gap_up_bootstrap_multiplier_1_slot_stays_cash_positive_and_unflagged(gap_week):
    desk, mon, ev = gap_week
    assert mon["slot9"]["status"] == "ok" and mon["slot9"].get("bp_clipped")
    assert desk.brokers["slot9"].cash >= 0
    assert "HALT_SAFE" not in desk.flags("slot9")


@pytest.mark.xfail(strict=True, reason=(
    "H1 (reports/preflight/2026-11-02_review.md): plan_rebalance budgets buys at the prior close while the collar "
    "lets them fill up to +2%; on a margin-multiplier-4 paper account a +1.5% gap on the all-in bootstrap fills "
    "for more than the cash, cash < 0, and the 16:30 monitor sets equity_sanity HALT_SAFE for >= 2 sessions. "
    "Repro: this test (slot1/slot8, 99% target, open = Fri close x 1.015)."))
def test_gap_up_bootstrap_never_overdraws_cash_or_halts(gap_week):
    desk, mon, ev = gap_week
    for s in ("slot1", "slot8"):
        assert desk.brokers[s].cash >= -1.0, (s, desk.brokers[s].cash)
        assert "HALT_SAFE" not in desk.flags(s), (s, [f.detail for f in ev[s]["findings"]])


def test_gap_up_bootstrap_repro_numbers(gap_week):
    """The size of the H1 effect, kept as a plain record (passes either way; printed with -rA)."""
    desk, _, ev = gap_week
    for s in GAP_SLOTS:
        b = desk.brokers[s]
        print(s, f"cash={b.cash:,.0f} equity={b.equity():,.0f} cash/eq={b.cash / b.equity():+.3%}",
              [f.check for f in ev[s]["findings"]], desk.flags(s))


@pytest.fixture()
def gap_then_week(gap_week):
    """The H1 gap-up Monday, then Tue → Fri as usual (07:50 run, open, 16:30 monitor)."""
    desk, mon, ev = gap_week
    desk.overnight()
    days = {}
    for d in (TUE, WED, THU, FRI):
        days[d] = {"run": desk.morning(d)}
        desk.open(d)
        desk.close(d)
        days[d]["monitor"] = desk.monitor(d, combined=False)
        days[d]["flags"] = {s: desk.flags(s) for s in GAP_SLOTS}
        days[d]["cash"] = {s: desk.brokers[s].cash for s in GAP_SLOTS}
        desk.overnight()
    return desk, days


@pytest.mark.xfail(strict=True, reason=(
    "F3 (rehearsal 2026-11-01): the H1 HALT_SAFE never clears. equity_sanity re-fires every evening while cash < 0, "
    "but the held engine submits nothing (live.py 'monitor hold: plan and checks ran, submit nothing'), so nothing "
    "can bring cash back above 0 → the slot is held indefinitely (the 2 clean checks never come). Repro: this test "
    "(gap-up Monday, then Tue-Fri: slot1/slot8 held every day, cash unchanged)."))
def test_h1_hold_clears_once_the_engine_can_repair(gap_then_week):
    desk, days = gap_then_week
    for s in ("slot1", "slot8"):
        assert "HALT_SAFE" not in days[FRI]["flags"][s], (s, [days[d]["run"][s]["status"] for d in days])


def test_h1_hold_record(gap_then_week):
    """Plain record: statuses, flags and cash Tue-Fri after the gap-up Monday (printed with -s)."""
    desk, days = gap_then_week
    for s in GAP_SLOTS:
        print(s, [(str(d), days[d]["run"][s]["status"], days[d]["flags"][s], round(days[d]["cash"][s]))
                  for d in days])
    assert "HALT_SAFE" not in days[FRI]["flags"]["slot9"]


# ====================================================================== F2: a sell partial leaves buys on margin
@pytest.fixture()
def rotation(tmp_path):
    """Hold SPY (99%), target SPY+EFA (buy_and_hold, 49.5% each): one auction sells half the SPY and buys EFA. Paper
    partially fills the SPY sell (50%; the remainder is canceled 30 s after the open) while the EFA buy, budgeted
    on the full SPY proceeds, fills completely. Multiplier-4 paper accounts accept that buy (ample margin
    buying power)."""
    clock = Clock(datetime.combine(TUE, time(7, 50), NY))
    with pytest.MonkeyPatch.context() as mp:
        patch_world(mp, clock)
        w = build_world()
        pc = w.close_of(MON)
        q = float(math.floor(990_000 / pc["SPY"]))
        b = FakeBroker(cash=1_000_000 - q * pc["SPY"], positions={"SPY": q}, prices=pc, now=clock.now,
                       assets=_assets(w), holidays=w.holidays, fill_model=PaperFillModel(partial_prob=0.0))
        b.last_equity = b.equity()
        data = RehearsalData(w, clock)
        cfg = LiveConfig(strategy="buy_and_hold", params={"symbols": ["SPY", "EFA"]}, execute=True,
                         state_dir=tmp_path / "state" / "paper", report_dir=tmp_path / "reports" / "paper",
                         order_policy=OrderPolicy("collar", 0.02), retry_wait_s=0.0)
        rep = LiveEngine(cfg, b, data, log=None).run()
        clock.now = datetime.combine(TUE, time(9, 30), NY)
        b.advance(clock.now)
        op = {s: pc[s] for s in ("SPY", "EFA")}
        b.fill_at_open(op, partial={"SPY": 0.5}, highs=op, lows=op)
        clock.now = datetime.combine(TUE, time(16, 30), NY)
        b.advance(clock.now)
        res = run_monitor(MonitorConfig(root=tmp_path, strategy="buy_and_hold", expect_from=TUE, tests_rc=0,
                                        wait_s=0.0, crosscheck=False), b, data)
    return rep, b, res, tmp_path


def test_rotation_sells_and_buys_in_the_same_auction(rotation):
    rep, b, res, _ = rotation
    assert rep["status"] == "ok"
    assert {(o["symbol"], o["side"]) for o in rep["orders"]} == {("SPY", "sell"), ("EFA", "buy")}
    print(f"F2 repro: cash after a 50% SPY sell partial {b.cash:,.0f} on equity {b.equity():,.0f}")


@pytest.mark.xfail(strict=True, reason=(
    "F2 (rehearsal 2026-11-01): sells and the buys they fund go into the SAME opening auction; buys are budgeted on "
    "the sells' full proceeds. A paper random partial (~10% of auction orders) or a collar zero-fill on a SELL "
    "leaves the buys filled on margin: cash < 0 → equity_sanity HALT_SAFE (and F3: it never clears). Month-end "
    "rebalances of slots 2/3/6 have dozens of sells (P(at least one partial) > 90%); slots 5/8 rebalance daily. "
    "Repro: this test (SPY → SPY+EFA, the SPY sell 50% filled: cash ≈ -25% of equity)."))
def test_rotation_with_a_partial_sell_never_borrows(rotation):
    rep, b, res, root = rotation
    assert b.cash >= -1.0, b.cash
    assert not (root / "state" / "paper" / "HALT_SAFE").exists()


# ====================================================================== H1 on an ordinary day (no gap)
ROT = ["SPY", "EFA", "IEF", "TLT", "GLD"]


@pytest.fixture()
def cash_bound(tmp_path):
    """Equal-weight 5 ETFs (buy_and_hold, band 1%): four holdings 0.95 pt overweight (inside the band, not sold),
    GLD 3.8 pt underweight, cash 1%. The plan scales the GLD buy to the cash at Monday's close (zero slack);
    Tuesday opens +0.3% and paper fills at the ask (2 bp spread). Nothing exotic: a multi-asset slot whose
    overweights sit inside the drift band is in exactly this state on a normal day."""
    clock = Clock(datetime.combine(TUE, time(7, 50), NY))
    with pytest.MonkeyPatch.context() as mp:
        patch_world(mp, clock)
        w = build_world()
        pc = w.close_of(MON)
        wts = {"SPY": 0.2075, "EFA": 0.2075, "IEF": 0.2075, "TLT": 0.2075, "GLD": 0.16}
        pos = {s: float(math.floor(1_000_000 * x / pc[s])) for s, x in wts.items()}
        cash = 1_000_000 - sum(q * pc[s] for s, q in pos.items())
        b = FakeBroker(cash=cash, positions=pos, prices=pc, now=clock.now, assets=_assets(w), holidays=w.holidays,
                       fill_model=PaperFillModel(partial_prob=0.0, spread_bps=2.0))
        b.last_equity = b.equity()
        data = RehearsalData(w, clock)
        cfg = LiveConfig(strategy="buy_and_hold", params={"symbols": ROT}, execute=True,
                         state_dir=tmp_path / "state" / "paper", report_dir=tmp_path / "reports" / "paper",
                         order_policy=OrderPolicy("collar", 0.02), retry_wait_s=0.0)
        rep = LiveEngine(cfg, b, data, log=None).run()
        clock.now = datetime.combine(TUE, time(9, 30), NY)
        b.advance(clock.now)
        op = {s: pc[s] * 1.003 for s in ROT}
        b.fill_at_open(op, highs=op, lows=op)
        clock.now = datetime.combine(TUE, time(16, 30), NY)
        b.advance(clock.now)
        b.prices.update(op)
        res = run_monitor(MonitorConfig(root=tmp_path, strategy="buy_and_hold", expect_from=TUE, tests_rc=0,
                                        wait_s=0.0, crosscheck=False), b, data)
    return rep, b, res, tmp_path


def test_cash_bound_rebalance_is_scaled_to_the_cash_with_zero_slack(cash_bound):
    rep, b, res, _ = cash_bound
    assert rep["status"] == "ok" and rep["plan"]["buy_scale"] < 1, rep["plan"]
    assert {o["symbol"] for o in rep["orders"]} == {"GLD"}
    print(f"cash-bound repro: cash after the fills {b.cash:,.2f}; findings",
          [(f.check, f.tier) for f in res["findings"]])


@pytest.mark.xfail(strict=True, reason=(
    "H1, wider than the pre-flight's gap-up case (rehearsal 2026-11-01): whenever buys bind the cash "
    "(plan_rebalance buy_scale < 1: overweights inside the drift band aren't sold), the buys are budgeted to "
    "the last cent at the PRIOR CLOSE; paper fills buys at the opening ASK, so an ordinary +0.3% open (or the "
    "spread alone) leaves cash < -$1 and the monitor's equity_sanity sets HALT_SAFE (>= 2 sessions held). "
    "The real-bar week hit it on slot5 on Thursday (cash -$306 on $976k). Repro: this test."))
def test_cash_bound_rebalance_never_overdraws_or_halts(cash_bound):
    rep, b, res, root = cash_bound
    assert b.cash >= -1.0, b.cash
    assert not (root / "state" / "paper" / "HALT_SAFE").exists(), [(f.check, f.detail) for f in res["findings"]]


# ====================================================================== race + buying-power clip (slot9)
@pytest.fixture()
def clip_race(desk_factory, tmp_path):
    desk = desk_factory(["slot9"])
    stale = tmp_path / "stale"
    shutil.copytree(desk.root, stale)              # a second runner checked out before the first pushed
    first = desk.morning(MON)["slot9"]
    n = len(desk.brokers["slot9"].submitted)
    desk.at(MON, 7, 52)
    second = desk.engine("slot9", root=stale)
    extra = desk.brokers["slot9"].submitted[n:]
    desk.open(MON)
    desk.close(MON)
    ev = {MON: desk.monitor(MON, combined=False)}
    desk.overnight()
    tue = desk.morning(TUE)["slot9"]
    desk.open(TUE)
    desk.close(TUE)
    ev[TUE] = desk.monitor(TUE, combined=False)
    return desk, first, second, extra, tue, ev


@pytest.mark.xfail(strict=True, reason=(
    "F1 (rehearsal 2026-11-01): a racing second runner on a stale state (fallback vs late GitHub run, or a lost "
    "push) re-plans the bootstrap; legs the first run's buying-power clip DROPPED (the fractional leg) are not at "
    "the broker, the remaining buying power now fits them, so the second runner submits them. The first run's "
    "state doesn't know that order → next morning unknown_order halt, the 2nd halt sets HALT_SAFE "
    "(slot9 held 2 sessions, re-baselined on day 3). Repro: this test."))
def test_racing_runner_with_a_bp_clip_submits_no_extra_leg(clip_race):
    desk, first, second, extra, tue, ev = clip_race
    assert first["status"] == "ok" and first.get("bp_clipped")
    assert not extra, [(o.symbol, o.qty, o.time_in_force, o.client_order_id) for o in extra]
    assert tue["status"] == "ok", [c for c in tue["checks"] if not c["ok"]]


def test_racing_runner_with_a_bp_clip_consequence_is_a_halt_not_a_double_buy(clip_race):
    """What F1 costs today: at most the dropped fractional leg (≤ 1 share's worth), never a doubled order."""
    desk, first, second, extra, tue, ev = clip_race
    assert sum(o.qty for o in extra) < 1.0
    ids = [o["client_order_id"] for o in desk.brokers["slot9"].orders.values()]
    assert len(ids) == len(set(ids))
    if extra:
        assert tue["status"] == "halted" and any(c["name"] == "unknown_order" for c in tue["checks"])


# ====================================================================== audit risk #1: pre-market fractional
FRAC_SLOTS = ["slot1", "slot8"]
FRAC_DAYS = (MON, TUE, WED, THU, FRI)


@pytest.fixture()
def frac_week(desk_factory):
    desk = desk_factory(FRAC_SLOTS, fill_model={s: PaperFillModel(seed=5, partial_prob=0.0,
                                                                  reject_premarket_fractional_day=True)
                                                for s in FRAC_SLOTS})
    out = {}
    for d in FRAC_DAYS:
        out[d] = desk.morning(d)
        desk.open(d)
        desk.close(d)
        out[(d, "monitor")] = desk.monitor(d, combined=False)
        desk.overnight()
    return desk, out


RISK1 = ("audit 2026-11 risk #1 (unverified until Mon 2026-11-02): IF Alpaca rejects the pre-market fractional "
         "`day` limit leg, live.py's submit loop stops at the first order error ('remaining orders skipped'), so every "
         "leg after the first fractional one is never sent (slot8: 3 of 4 whole-share legs), the run ends "
         "status=error, "
         "and every following run repeats it (the repair re-plans the same fractional legs): monitor run_error "
         "LOG -> DEGRADE -> held -> error ... the slot never completes its entry. Repro: this test "
         "(PaperFillModel(reject_premarket_fractional_day=True)). Mitigation already in config: order_style opg_whole.")


@pytest.mark.xfail(strict=True, reason=RISK1)
def test_premarket_fractional_rejection_keeps_the_whole_share_legs(frac_week):
    """A rejected fractional leg must not stop the other, independent legs from being submitted."""
    desk, out = frac_week
    for s in FRAC_SLOTS:
        rep = out[MON][s]
        blocked = [o["symbol"] for o in rep["orders"]
                   if o["leg"] == "w" and str(o["status"]).startswith("not submitted")]
        assert not blocked, (s, blocked)


@pytest.mark.xfail(strict=True, reason=RISK1)
def test_premarket_fractional_rejection_does_not_escalate_to_a_hold(frac_week):
    desk, out = frac_week
    for s in FRAC_SLOTS:
        tiers = [out[(d, "monitor")][s]["health"]["tier"] for d in FRAC_DAYS]
        assert "DEGRADE" not in tiers and "HALT_SAFE" not in tiers, (s, tiers)


def test_premarket_fractional_rejection_record(frac_week):
    """Plain record of what risk #1 does over a week (printed with -s); also: no negative cash, no doubles."""
    desk, out = frac_week
    for s in FRAC_SLOTS:
        print(s, "statuses", [out[d][s]["status"] for d in FRAC_DAYS],
              "tiers", [out[(d, "monitor")][s]["health"]["tier"] for d in FRAC_DAYS],
              "held", {x: round(q, 4) for x, q in desk.brokers[s].qty.items()})
        assert desk.brokers[s].cash >= -1.0
        ids = [o["client_order_id"] for o in desk.brokers[s].orders.values()]
        assert len(ids) == len(set(ids))


# ====================================================================== monitor dispatched before the open
@pytest.fixture()
def preopen(desk_factory):
    desk = desk_factory(["slot1"])
    desk.morning(MON)
    desk.open(MON)
    desk.close(MON)
    desk.monitor(MON, combined=False)
    desk.overnight()
    desk.morning(TUE)                                  # 07:50: Tuesday's orders are at the broker, open
    open_before = [o for o in desk.brokers["slot1"].orders.values() if o["status"] == "accepted"]
    after_run = desk.monitor(TUE, combined=False, hhmm=(8, 0))["slot1"]   # someone dispatches monitor.yml at 08:00
    open_after = [o for o in desk.brokers["slot1"].orders.values() if o["status"] == "accepted"]
    return desk, open_before, open_after, after_run


def test_preopen_monitor_never_cancels_the_mornings_auction_orders(preopen):
    """Audit 2026-11 #5 / follow-up 1 (fixed in heartbeat.cancel_stale_own_orders): verified end to end."""
    desk, before, after, res = preopen
    assert len(after) == len(before)
    assert not [f for f in res["findings"] if f.check == "stale_orders_canceled"]


@pytest.mark.xfail(strict=True, reason=(
    "M4 (pre-flight 2026-11-02): a monitor run on a session day BEFORE that day's engine run classifies the day "
    "as missing → missed_run HALT_SAFE + RESYNC; the next morning is held. Repro: dispatch the monitor at 07:00 ET "
    "on Wednesday before the 07:50 run (this test). Rule until fixed: never dispatch monitor.yml before the close."))
def test_monitor_before_the_mornings_run_does_not_halt(desk_factory):
    desk = desk_factory(["slot1"])
    for d in (MON, TUE):
        desk.morning(d)
        desk.open(d)
        desk.close(d)
        desk.monitor(d, combined=False)
        desk.overnight()
    res = desk.monitor(WED, combined=False, hhmm=(7, 0))["slot1"]
    assert "HALT_SAFE" not in desk.flags("slot1"), [(f.check, f.tier) for f in res["findings"]]


# ====================================================================== month end: prewarm + rebalance
STOCK_SLOTS = ["slot2", "slot3", "slot6"]
NOV30, DEC1 = date(2026, 11, 30), date(2026, 12, 1)


@pytest.fixture(scope="module")
def month(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("month")
    clock = Clock(datetime.combine(MON, time(7, 0), NY))
    with pytest.MonkeyPatch.context() as mp:
        patch_world(mp, clock)
        root = tmp / "pr"
        root.mkdir()
        desk = Desk.create(root, clock, slots=STOCK_SLOTS)
        days = [x.date() for x in desk.world.sessions if MON <= x.date() <= NOV30]
        reports = {}
        for d in days:
            reports[d] = desk.morning(d)
            desk.open(d)
            desk.close(d)
            desk.overnight()
        # 00:30 ET Tue 12-01 (05:30 UTC cron): prewarm = dry run on an EMPTY state, own root, never commits
        pw_root = tmp / "prewarm"
        before = _snapshot(root)
        sub_before = {s: len(b.submitted) for s, b in desk.brokers.items()}
        n_inputs = len(INPUT_CALLS)
        desk.at(DEC1, 0, 30)
        prewarm = {s: desk.engine(s, root=pw_root, execute=False) for s in STOCK_SLOTS}
        prewarm_inputs = INPUT_CALLS[n_inputs:]
        after = _snapshot(root)
        sub_after = {s: len(b.submitted) for s, b in desk.brokers.items()}
        dec1 = desk.morning(DEC1)
        desk.open(DEC1)
        desk.close(DEC1)
        ev = desk.monitor(DEC1, combined=True)
        yield {"desk": desk, "reports": reports, "prewarm": prewarm, "before": before, "after": after,
               "sub_before": sub_before, "sub_after": sub_after, "dec1": dec1, "ev": ev,
               "prewarm_inputs": prewarm_inputs, "pw_root": pw_root}


def test_prewarm_is_read_only_and_builds_the_month_end_inputs(month):
    assert month["sub_after"] == month["sub_before"], "the prewarm submitted orders"
    assert month["after"] == month["before"], "the prewarm touched the real paper-reports checkout"
    for s, rep in month["prewarm"].items():
        assert rep["mode"] == "dry-run" and rep["status"] == "ok", (s, rep.get("error"), rep["checks"][-3:])
        assert rep["fill_date"] == str(DEC1) and rep["decision_date"] == str(NOV30), s
        assert rep["trade_reason"] == "bootstrap", s                 # empty state: always the full path
        assert all("dry-run" in o["status"] for o in rep["orders"]), s
    asofs = {a for _, a, _ in month["prewarm_inputs"]}
    assert asofs == {pd.Timestamp(NOV30)}, asofs
    assert (month["pw_root"] / "reports").exists()


def test_month_of_reconcile_only_days_is_quiet(month):
    for d, reps in month["reports"].items():
        for s, rep in reps.items():
            assert rep["status"] in ("ok",), (str(d), s, rep.get("error"), [c for c in rep["checks"] if not c["ok"]])
            if d > TUE and rep["trade_reason"] is None:
                assert rep["decision"].get("light"), (str(d), s)


def test_december_first_is_the_monthly_rebalance(month):
    desk = month["desk"]
    for s, rep in month["dec1"].items():
        assert rep["status"] == "ok", (s, rep.get("error"), [c for c in rep["checks"] if not c["ok"]])
        assert rep["trade_reason"] == "rebalance_day", (s, rep["trade_reason"])
        assert rep["decision"]["last_decision"] == str(NOV30), s
        assert not [o for o in rep["orders"] if str(o["status"]).startswith(("error", "not submitted"))], s
        ids = [o["client_order_id"] for o in desk.brokers[s].orders.values()]
        assert len(ids) == len(set(ids))
    # STMOM re-sorts on last month's returns × turnover: its book always changes at a month end (quality_core's
    # slow fake fundamentals may legitimately leave its top 50 unchanged inside the exit buffer)
    assert {o["side"] for o in month["dec1"]["slot2"]["orders"]} == {"buy", "sell"}


def _short_sells(desk, s: str, d: date) -> list[dict]:
    return [o for o in desk.orders_for(s, d) if o["side"] == "sell" and o["filled_qty"] < o["qty"] - 1e-9]


def test_december_first_cash_and_holds_only_break_through_f2_or_h1(month):
    """Negative cash / HALT_SAFE after the rebalance only via the known mechanisms: a sell that didn't fully fill
    (F2: random paper partial or collar zero-fill) or buys filled above the prior close (H1)."""
    desk = month["desk"]
    for s in STOCK_SLOTS:
        b, res = desk.brokers[s], month["ev"][s]
        short = _short_sells(desk, s, DEC1)
        dear = [o for o in desk.orders_for(s, DEC1) if o["side"] == "buy" and o["filled_qty"] > 0
                and o["filled_avg_price"] > desk.world.close_of(NOV30)[o["symbol"]]]
        print(s, f"cash {b.cash:,.0f}", "sells not fully filled", [(o["symbol"], o["filled_qty"], o["qty"])
                                                                    for o in short][:6], "tier", res["health"]["tier"])
        if b.cash < -1.0:
            assert short or dear, (s, b.cash)
        holds = [a["id"] for a in res["health"]["open_alerts_detail"] if a["tier"] in ("HALT_SAFE", "DEGRADE")]
        assert set(holds) <= {"equity_sanity"}, (s, holds)
        assert bool(holds) == (b.cash < -1.0), (s, holds, b.cash)


def test_month_end_slots_config_matches_rehearsal():
    for s in STOCK_SLOTS:
        slot = CFG.slot(s)
        assert slot.off_rebalance == "reconcile_only" and slot.order_style == "opg_whole", s
