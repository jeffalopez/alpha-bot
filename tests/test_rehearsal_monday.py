"""Offline REHEARSAL of the whole of Mon 2026-11-02 (EST: UTC-5) against the code going live, in schedule order,
on the `Desk` harness of tests/test_rehearsal_week.py (real `LiveEngine`, `DayLab`, monitor, combined health,
dashboard and `ops/fallback`; `FakeBroker` + `PaperFillModel` paper fills; no network).

Slots: slot1 (B1, SPY/BIL, $100k, fractional legs rejected pre-market), slot2 (stmom, opg_whole, cost_log),
slot5 (leveraged ETFs, 5% collar), slot6 (small/mid, ~100 names, cost_log), slot9 (control, max margin
multiplier 1) and the lab slot4.

Timeline (UTC → ET):
  12:50 → 07:50  paper-trade.yml: every slot bootstraps from all cash; buys clipped to cash at their limits
                 (never borrow); slot1's pre-market fractional legs are rejected (whole shares only today)
  12:50 → 07:50  the Mac fallback (morning phase) fires early: too early, does nothing
  13:50 → 08:50  the retry cron: a no-op (already ran today)
  14:12 → 09:12  the Mac fallback at its deadline on a STALE checkout (taken before GitHub pushed): racing
                 runner, submits nothing; on the fresh checkout: "present", runs nothing
  14:30 → 09:30  the open: paper fills incl. random + forced partials; one stock per stock slot opens 3% up
                 (outside its 2% collar: the OPG buy is canceled unfilled)
  14:45 → 09:45  post-open gate + `live.py --phase postopen` for the slots it says are due: buys the clipped
                 remainder from cash only (whole shares only on slot1); the day limits fill
  15:15 → 10:15  the Mac fallback (postopen phase) racing it on a stale checkout: submits nothing
  20:20 → 15:20  lab entry (CLS buys), filled at the close
  21:30 → 16:30  monitor per slot (self-test dry run, telemetry fill join, health), lab monitor, combined, dashboard
  Tue 12:50 → 07:50  every slot reconciles Monday: repairs only what Monday left (unfilled / partial legs),
                 no unknown orders, no DEGRADE / HALT; the lab exits its lots at the open (OPG)

Invariants asserted at every step: unique client ids, cash never negative (no margin), no shorts, nothing sent
outside its window (OPG/pre-market legs before 09:25 ET, post-open legs in [09:35, 11:00), lab CLS before
15:50), run statuses as expected, no HALT_SAFE / DEGRADE.
"""
from __future__ import annotations

import dataclasses
import json
import shutil
from collections import defaultdict
from datetime import UTC, date, datetime, time
from pathlib import Path

import pandas as pd
import pytest
from test_daylab import FakeLabData, history
from test_rehearsal_week import (
    CFG,
    FAKE_KEYS,
    MON,
    TUE,
    Clock,
    Desk,
    InProcessRunner,
    StubRepo,
    _spreads,
    build_world,
    patch_world,
)

from alpha_bot.execution import postopen as po
from alpha_bot.execution import telemetry
from alpha_bot.execution.daylab import DayLab, LabParams, run_lab_monitor
from alpha_bot.execution.fake import NY, FakeBroker, PaperFillModel

SLOTS = ["slot1", "slot2", "slot5", "slot6", "slot9"]
LAB = "slot4"
GAP_SLOTS = ("slot2", "slot6")              # one name each opens outside the 2% collar
GAP = 0.03
OPG_END, PO_LO, PO_HI, CLS_END = time(9, 25), time(9, 35), time(11, 0), time(15, 50)


def _keys(slots) -> dict[str, str]:
    out = {}
    for s in slots:
        sl = CFG.slot(s)
        out[sl.key_env], out[sl.secret_env] = FAKE_KEYS[sl.key_env], FAKE_KEYS[sl.secret_env]
    return out


def mac(desk: Desk, phase: str, checkout: Path, tmp: Path, hh: int, mm: int, slots=SLOTS, d: date = MON):
    """ops/fallback (real run, not dry) at `hh:mm` ET on the paper-reports checkout `checkout` (in-process runner).
    Only `slots` have keys (the other trading slots are planned "skip"); GitHub reports no run in progress."""
    from alpha_bot.ops import fallback as fb

    desk.at(d, hh, mm)
    w = desk.world

    def cal(start, end):
        return [fb.Session(x.date(), datetime.combine(x.date(), time(9, 30), NY),
                           datetime.combine(x.date(), time(16, 0), NY))
                for x in w.sessions if start <= x.date() <= end]

    paths = fb.Paths(home=tmp / f"fallback-home-{d}-{phase}-{hh}{mm}", python=Path("/nonexistent/python"),
                     log_file=tmp / "fallback-logs" / "fallback.log", env_file=tmp / "no.env")
    runner = InProcessRunner(desk)
    repo = StubRepo(checkout)
    f = fb.Fallback(paths, phase, dry_run=False, now=desk.clock.now, env=_keys(slots), cfg=CFG, calendar=cal,
                    runner=runner, repo=repo, update_code=False, parallel=1, sleep=lambda _s: None,
                    github_active=lambda _wf: False)
    return f.run(), runner, repo


# ====================================================================== the day
@dataclasses.dataclass
class Day:
    desk: Desk
    lab_broker: FakeBroker
    steps: list[tuple[str, dict]] = dataclasses.field(default_factory=list)   # (label, per-slot cash/qty)
    am: dict = dataclasses.field(default_factory=dict)
    retry: dict = dataclasses.field(default_factory=dict)
    mac_early: tuple | None = None
    mac_stale: tuple | None = None
    mac_fresh: tuple | None = None
    gapped: dict = dataclasses.field(default_factory=dict)
    gate: dict = dataclasses.field(default_factory=dict)
    po: dict = dataclasses.field(default_factory=dict)
    po_rerun: dict = dataclasses.field(default_factory=dict)
    mac_po_stale: tuple | None = None
    mac_po_fresh: tuple | None = None
    n_before: dict = dataclasses.field(default_factory=dict)
    lab_pm: dict = dataclasses.field(default_factory=dict)
    lab_late: dict = dataclasses.field(default_factory=dict)
    lab_mon: dict = dataclasses.field(default_factory=dict)
    evening: dict = dataclasses.field(default_factory=dict)
    combined: dict = dataclasses.field(default_factory=dict)
    dashboard: dict = dataclasses.field(default_factory=dict)
    flags: dict = dataclasses.field(default_factory=dict)
    tue: dict = dataclasses.field(default_factory=dict)
    tue_lab: dict = dataclasses.field(default_factory=dict)
    tue_flags: dict = dataclasses.field(default_factory=dict)
    state_am: dict = dataclasses.field(default_factory=dict)       # engine state after each step
    state_po: dict = dataclasses.field(default_factory=dict)
    stale_po_state: dict = dataclasses.field(default_factory=dict)
    after_po: dict = dataclasses.field(default_factory=dict)       # per slot: cash, equity, qty after the pass's fills


def _snap(day: Day, label: str) -> None:
    d = day.desk
    row = {s: {"cash": b.cash, "min_qty": min(b.qty.values(), default=0.0),
               "obp": b.order_buying_power()} for s, b in d.brokers.items()}
    lb = day.lab_broker
    row[LAB] = {"cash": lb.cash, "min_qty": min(lb.qty.values(), default=0.0), "obp": lb.order_buying_power()}
    day.steps.append((label, row))


def _gap_world(desk: Desk, syms: list[str]) -> None:
    """A private copy of the world where `syms` open GAP above Friday's close on Monday (outside the collar)."""
    w = desk.world
    bars = dict(w.bars)
    fri = pd.Timestamp(max(x.date() for x in w.sessions if x.date() < MON))
    for s in syms:
        df = bars[s].copy()
        op = float(df.at[fri, "close"]) * (1 + GAP)
        df.at[pd.Timestamp(MON), "open"] = op
        df.at[pd.Timestamp(MON), "high"] = max(float(df.at[pd.Timestamp(MON), "high"]), op)
        df.at[pd.Timestamp(MON), "low"] = max(float(df.at[pd.Timestamp(MON), "low"]), op * 0.999)
        bars[s] = df
    w2 = dataclasses.replace(w, bars=bars)
    desk.world = w2
    desk.data.w = w2


def _fill_open(desk: Desk, d: date, partial: dict[str, dict[str, float]]) -> None:
    desk.at(d, 9, 30)
    w = desk.world
    op, hi, lo = w.open_of(d), w.col(d, "high"), w.col(d, "low")
    for s, b in desk.brokers.items():
        b.fill_at_open(op, partial=partial.get(s), highs=hi, lows=lo)
    desk.at(d, 9, 31)


def _fill_postopen(desk: Desk, d: date) -> None:
    """The post-open `day` limits trade on the day's bar (marketable at the open quote, else at the limit if the
    range reaches it), as tests/test_postopen.py models it."""
    w = desk.world
    op, hi, lo = w.open_of(d), w.col(d, "high"), w.col(d, "low")
    for b in desk.brokers.values():
        b.fill_at_open(op, tif="day", highs=hi, lows=lo)


def _paper_quotes(desk: Desk):
    """`latest_quotes` of the rehearsal data: a 2 bp quote around today's open, stamped now (the post-open pass's
    current price; before the open only the telemetry reads it)."""
    def quotes(symbols, **_kw):
        d = desk.clock.now.date()
        ts = desk.clock.now.astimezone(UTC).isoformat()
        out = {}
        for s in symbols:
            df = desk.world.bars.get(s)
            if df is not None and pd.Timestamp(d) in df.index:
                op = float(df.at[pd.Timestamp(d), "open"])
                out[s] = {"bid": op * 0.9999, "ask": op * 1.0001, "ts": ts}
        return out
    return quotes


def run_monday(tmp: Path, opg_expire: bool = False) -> Day:
    """`opg_expire`: Alpaca PAPER as measured on the real Mon 2026-11-02 (research/topics/broker-alpaca-live.md):
    every OPG limit expires unfilled, and the data has live quotes after the open."""
    root = tmp / "paper-reports"
    root.mkdir()
    clock = Clock(datetime.combine(MON, time(7, 0), NY))
    w = build_world()
    fm = {s: PaperFillModel(spread_by_symbol=_spreads(w), seed=11 + SLOTS.index(s),
                            reject_premarket_fractional_day=True) for s in ("slot1", "slot5")}
    with pytest.MonkeyPatch.context() as mp:
        patch_world(mp, clock)
        desk = Desk.create(root, clock, slots=SLOTS, fill_model=fm)
        if opg_expire:
            for b in desk.brokers.values():
                b.opg_expire = True
            desk.data.latest_quotes = _paper_quotes(desk)
        lab_b = FakeBroker(cash=100_000.0, prices={"QQQ": 100.0, "SPY": 100.0}, now=clock.now)
        day = Day(desk, lab_b)
        _snap(day, "start")
        # ---------------- 12:50 UTC: paper-trade.yml; the Mac morning fallback fires early
        day.am = desk.morning(MON, 7, 50)
        _snap(day, "12:50 execute")
        day.state_am = {s: desk.state(s) for s in SLOTS}
        day.mac_early = mac(desk, "morning", root, tmp, 7, 51)
        # ---------------- 13:50 UTC: the retry cron
        day.retry = desk.morning(MON, 8, 50)
        _snap(day, "13:50 retry")
        # ---------------- 14:12 UTC: the Mac fallback at its deadline, stale and fresh checkouts
        stale = tmp / "stale-morning"
        stale.mkdir()                                  # checked out before GitHub's 12:50 run pushed: empty
        day.n_before["mac_morning"] = {s: len(b.submitted) for s, b in desk.brokers.items()}
        day.mac_stale = mac(desk, "morning", stale, tmp, 9, 12)
        day.mac_fresh = mac(desk, "morning", root, tmp, 9, 13)
        day.n_before["mac_morning_after"] = {s: len(b.submitted) for s, b in desk.brokers.items()}
        _snap(day, "14:12 mac morning")
        # ---------------- 14:30 UTC: the open
        for s in GAP_SLOTS:
            buys = [o["symbol"] for o in day.am[s]["orders"] if o["side"] == "buy" and o["tif"] == "opg"]
            day.gapped[s] = sorted(buys)[len(buys) // 2]
        _gap_world(desk, list(day.gapped.values()))
        _fill_open(desk, MON, partial={"slot1": {"BIL": 0.6}, "slot9": {"SPY": 0.7}})
        _snap(day, "14:30 open")
        # ---------------- 14:45 UTC: gate + post-open pass; then the Mac racing it (10:15 ET)
        desk.at(MON, 9, 45)
        stale_po = tmp / "stale-postopen"
        shutil.copytree(root, stale_po)                # a checkout taken before GitHub's 14:45 run pushed
        for s in SLOTS:
            day.gate[s] = po.gate(root / "state" / s, desk.clock.now)
            if day.gate[s]:
                day.po[s] = desk.engine(s, argv=["--slot", s, "--root", str(root), "--execute",
                                                 "--cache-dir", str(tmp / "cache" / s), "--phase", "postopen"])
        _snap(day, "14:45 postopen")
        day.state_po = {s: desk.state(s) for s in SLOTS}
        desk.at(MON, 9, 50)
        day.po_rerun = {s: desk.engine(s) for s in SLOTS}          # e.g. a late 13:50 run: phase auto
        day.n_before["mac_po"] = {s: len(b.submitted) for s, b in desk.brokers.items()}
        day.mac_po_stale = mac(desk, "postopen", stale_po, tmp, 10, 15)
        day.stale_po_state = {s: json.loads((stale_po / "state" / s / f"{CFG.slot(s).strategy}.json").read_text())
                              for s in SLOTS}
        day.mac_po_fresh = mac(desk, "postopen", root, tmp, 10, 16)
        day.n_before["mac_po_after"] = {s: len(b.submitted) for s, b in desk.brokers.items()}
        desk.at(MON, 10, 20)
        _fill_postopen(desk, MON)
        _snap(day, "postopen fills")
        day.after_po = {s: {"cash": b.cash, "equity": b.equity(), "qty": dict(b.qty), "prices": dict(b.prices)}
                        for s, b in desk.brokers.items()}
        # ---------------- 20:20 UTC: the lab decides; 20:52 UTC: its paper late day-limit entries (2026-11-03:
        # paper_close_style day_limit_late; Alpaca paper has no real closing auction), filled before the close
        lp = LabParams.from_dict(CFG.slot(LAB).params)
        ldata = FakeLabData(history(MON, {"QQQ": -0.02, "SPY": 0.01}))
        lab_b.now = datetime.combine(MON, time(15, 20), NY)
        lab = DayLab(lp, lab_b, ldata, state_dir=root / "state" / LAB, report_dir=root / "reports" / LAB,
                     slot=LAB, execute=True, log=lambda _m: None, sleep=lambda _s: None)
        day.lab_pm = lab.run()
        _snap(day, "20:20 lab decision")
        lab_b.now = datetime.combine(MON, time(15, 52), NY)
        day.lab_late = lab.run()
        lab_b.fill_auction({"QQQ": 98.0, "SPY": 101.0}, "day")
        _snap(day, "20:52 lab late entry")
        desk.close(MON)
        lab_b.now = datetime.combine(MON, time(16, 0), NY)
        lab_b.fill_auction({"QQQ": 98.0, "SPY": 101.0}, "cls")      # nothing left at CLS in this venue
        lab_b.set_close({"QQQ": 98.0, "SPY": 101.0})
        _snap(day, "close")
        # ---------------- 21:30 UTC: monitor, lab monitor, combined, dashboard
        day.evening = desk.monitor(MON, combined=False)
        lab_b.now = datetime.combine(MON, time(16, 31), NY)
        day.lab_mon = run_lab_monitor(lp, lab_b, ldata, root=root, slot=LAB, since=MON, now=lab_b.now)
        from alpha_bot.monitor.combined import run_combined
        from alpha_bot.monitor.dashboard import run_dashboard
        day.combined = run_combined(root, CFG, MON, weekly="auto", write=True)
        day.dashboard = run_dashboard(root, CFG, now=desk.clock.now, repo_dir=None, write=True)
        day.flags = {s: desk.flags(s) for s in SLOTS}
        _snap(day, "21:30 monitor")
        # ---------------- Tue 12:50 UTC
        desk.overnight()
        day.n_before["tue"] = {s: len(b.submitted) for s, b in desk.brokers.items()}
        day.tue = desk.morning(TUE, 7, 50)
        lab_b.now = datetime.combine(TUE, time(7, 50), NY)
        day.tue_lab = lab.run()
        day.tue_flags = {s: desk.flags(s) for s in SLOTS}
        _snap(day, "Tue 12:50 execute")
    return day


@pytest.fixture(scope="module")
def monday(tmp_path_factory) -> Day:
    return run_monday(tmp_path_factory.mktemp("rehearsal-monday"))


# ====================================================================== helpers
def _et(t) -> datetime:
    return t.astimezone(NY)


def _bad(rep: dict) -> list:
    return [c for c in rep.get("checks", []) if not c["ok"]]


# ====================================================================== invariants (every step)
def test_cash_never_negative_and_no_shorts_at_any_step(monday):
    for label, row in monday.steps:
        for s, v in row.items():
            assert v["cash"] >= -1e-6, (label, s, v)
            assert v["min_qty"] >= 0, (label, s, v)
            if v["obp"] is not None:
                assert v["obp"] >= -1e-6, (label, s, v)


def test_client_ids_unique_and_no_duplicate_rejections(monday):
    for s, b in monday.desk.brokers.items():
        ids = [o["client_order_id"] for o in b.orders.values()]
        assert len(ids) == len(set(ids)), s
        per = defaultdict(int)
        for o in b.orders.values():
            per[(o["client_order_id"].split("-")[1], o["symbol"], o["side"], o["tif"])] += 1
        assert max(per.values()) == 1, (s, [k for k, v in per.items() if v > 1])
    for rep in [*monday.am.values(), *monday.po.values(), *monday.tue.values()]:
        assert not [o for o in rep["orders"] if "must be unique" in str(o["status"])], rep["slot"]
    lab_ids = [o.client_order_id for o in monday.lab_broker.submitted]
    assert len(lab_ids) == len(set(lab_ids))


def test_nothing_sent_outside_its_window(monday):
    for s, b in monday.desk.brokers.items():
        for o in b.orders.values():
            t = _et(o["submitted_at"])
            if po.is_postopen_cid(o["client_order_id"]):
                assert o["tif"] == "day" and PO_LO <= t.time() < PO_HI, (s, o["client_order_id"], t)
            else:
                assert t.time() < OPG_END, (s, o["client_order_id"], o["tif"], t)
    for o in monday.lab_broker.orders.values():
        t = _et(o["submitted_at"])
        if o["tif"] == "cls":
            assert time(15, 0) <= t.time() < CLS_END, (o["client_order_id"], t)
        elif o["side"] == "buy":                 # paper late day-limit entry: [close - 10, close - 3)
            assert o["tif"] == "day" and time(15, 50) <= t.time() < time(15, 57), (o["client_order_id"], t)
        else:
            assert t.time() < OPG_END or t.date() > MON, (o["client_order_id"], t)


# ====================================================================== 12:50 UTC
def test_morning_bootstraps_every_slot_clipped_to_cash(monday):
    for s, rep in monday.am.items():
        assert rep["status"] == "ok", (s, rep.get("error"), _bad(rep))
        assert rep["trade_reason"] == "bootstrap", s
        assert rep["orders"] and all(o["order_type"] == "limit" for o in rep["orders"]), s
        assert not rep["alerts"], (s, rep["alerts"])
        assert not [o for o in rep["orders"] if o["side"] == "sell"], s
        clip = rep.get("bp_clipped")
        if s in ("slot1", "slot9"):        # all-in targets: reserving at the limits exceeds the cash
            assert clip, (s, "an all-cash bootstrap reserving at its limits must clip")
        if not clip:
            continue
        assert clip["reserve_after"] <= clip["available"] + 1e-6, (s, clip)
        assert clip["available"] <= rep["account"]["cash"], s
        if CFG.slot(s).order_style == "opg_whole":
            assert {o["tif"] for o in rep["orders"]} == {"opg"}, s


def test_order_counts_are_representative(monday):
    n = {s: len(monday.am[s]["orders"]) for s in SLOTS}
    assert n["slot6"] >= 50 and n["slot2"] >= 20, n         # the rehearsal universes are subsets of the real ones
    assert n["slot9"] <= 2 and n["slot1"] <= 4, n
    for s in ("slot2", "slot6"):                            # cost_log slots: Monday's fills logged by Tuesday
        assert (monday.desk.root / "reports" / s / "costs.csv").exists(), s


def test_fractional_rejection_goes_whole_only_without_stopping_the_slot(monday):
    """slot1 and slot5 run with Alpaca refusing pre-market fractional `day` legs (audit risk #1). Finding: on an
    all-cash bootstrap the buying-power clip trims the fractional legs FIRST and the excess (~2.5% of equity at a
    2% collar) is larger than all of them, so no fractional leg is ever sent pre-market on Monday: the risk can't
    fire today; the fractional remainder is bought by the post-open pass during market hours instead.
    (whole_only + post-open: tests/test_postopen.py::test_whole_only_day_keeps_the_postopen_pass_whole.)"""
    for s in ("slot1", "slot5"):
        rep = monday.am[s]
        rejected = [o for o in rep["orders"] if o["leg"] == "f" and str(o["status"]).startswith("error: rejected")]
        if rejected:
            assert monday.state_am[s].get("whole_only", {}).get("fill_date") == str(MON), s
            assert not [o for o in rep["orders"] if o["leg"] == "w" and str(o["status"]).startswith("not submitted")]
        assert rep["status"] == "ok" and not rep["alerts"], (s, rep["alerts"])
    for s in SLOTS:
        pre = [o for o in monday.desk.orders_for(s, MON) if not po.is_postopen_cid(o["client_order_id"])]
        assert all(o["qty"] == int(o["qty"]) for o in pre), (s, [(o["symbol"], o["qty"]) for o in pre])
    frac_po = [o for s in ("slot1", "slot5", "slot9") for o in monday.po[s]["orders"] if o["qty"] != int(o["qty"])]
    assert frac_po, "the post-open pass buys the fractional remainder in market hours"


def test_mac_morning_fallback_fired_early_does_nothing(monday):
    res, runner, repo = monday.mac_early
    assert res["status"] == "too_early", res
    assert not runner.calls and not repo.commits


def test_retry_cron_is_a_noop(monday):
    for s, rep in monday.retry.items():
        assert rep["status"] == "noop" and rep["reason"] == "already ran today", (s, rep.get("reason"))


def test_mac_on_a_stale_checkout_at_the_deadline_submits_nothing(monday):
    assert monday.n_before["mac_morning"] == monday.n_before["mac_morning_after"]
    res, runner, _ = monday.mac_stale
    paper = [a for a, _ in runner.calls if "alpha_bot.execution.live" in a]
    assert len(paper) == len(SLOTS), res
    res, runner, repo = monday.mac_fresh
    jobs = {j["name"]: j for j in res["jobs"]}
    for s in SLOTS:
        assert jobs[f"paper:{s}"]["action"] == "present", (s, jobs[f"paper:{s}"])
    assert not [a for a, _ in runner.calls if "alpha_bot.execution.live" in a]


# ====================================================================== 14:30 UTC: the open
def test_open_has_partials_and_collar_misses(monday):
    d = monday.desk
    for s, sym in monday.gapped.items():
        os_ = [o for o in d.orders_for(s, MON) if o["symbol"] == sym and o["tif"] == "opg"]
        assert os_ and all(o["status"] == "canceled" and o["filled_qty"] == 0 for o in os_), (s, sym, os_)
    part = [(s, o["symbol"]) for s in SLOTS for o in d.orders_for(s, MON) if 0 < o["filled_qty"] < o["qty"]]
    assert ("slot9", "SPY") in part and len(part) >= 3, part


# ====================================================================== 14:45 UTC: post-open pass
def test_postopen_gate_matches_the_mornings_legs(monday):
    """2026-11-03: a pass is due on every slot whose morning sent legs (Alpaca paper lets OPG limits expire), not
    only the clipped ones; the pass decides after settlement."""
    for s in SLOTS:
        lt = monday.state_am[s]["last_target"]
        sent = bool([o for o in monday.am[s]["orders"] if str(o["status"]).startswith("submitted")])
        assert monday.gate[s] == bool(lt.get("postopen")) == (sent or bool(monday.am[s].get("bp_clipped"))), s
    assert monday.gate["slot9"] and monday.gate["slot1"], monday.gate


def test_postopen_buys_only_within_cash_and_never_sells(monday):
    for s, rep in monday.po.items():
        assert rep["status"] == "ok", (s, rep.get("error"), rep.get("reason"), _bad(rep))
        assert rep["phase"] == "postopen", s
        assert not [o for o in rep["orders"] if o["side"] != "buy"], s
        plan = rep["plan"]
        cash = rep["account"]["cash"]
        reserve = sum(o["qty"] * o["limit_price"] for o in rep["orders"])
        assert reserve <= max(cash, 0.0) + 1e-6, (s, reserve, cash, plan)
        assert all(str(o["status"]).startswith("submitted") for o in rep["orders"]), (s, rep["orders"])
        assert all(po.is_postopen_cid(o["client_order_id"]) for o in rep["orders"]), s
        syms = set(monday.state_am[s]["last_target"]["postopen"]["symbols"])
        assert {o["symbol"] for o in rep["orders"]} <= syms and set(plan["symbols"]) <= syms, s
        assert monday.state_po[s]["last_target"]["postopen"]["status"] in ("submitted", "none"), s


def test_postopen_respects_whole_only(monday):
    """opg_whole slots (slot2, slot6) and any whole-only day: the post-open pass stays whole."""
    for s, rep in monday.po.items():
        whole = CFG.slot(s).order_style == "opg_whole" or \
            (monday.state_am[s].get("whole_only") or {}).get("fill_date") == str(MON)
        if whole:
            assert all(o["qty"] == int(o["qty"]) for o in rep["orders"]), (s, rep["orders"])
    assert "slot2" in monday.po and monday.po["slot2"]["orders"], "an opg_whole slot ran the pass"


def test_postopen_reruns_and_the_mac_race_add_nothing(monday):
    for s, rep in monday.po_rerun.items():
        assert rep["status"] in ("noop",), (s, rep["status"], rep.get("reason"))
    assert monday.n_before["mac_po"] == monday.n_before["mac_po_after"]
    res, runner, _ = monday.mac_po_stale
    jobs = {j["name"]: j for j in res["jobs"]}
    due = [s for s in SLOTS if monday.gate[s]]
    for s in due:
        assert jobs[f"postopen:{s}"]["action"] == "run", (s, jobs[f"postopen:{s}"])
    for s in due:                        # the racer on the stale checkout: no halt, no alert (B1)
        st = monday.stale_po_state[s]
        assert not [a for a in st.get("alerts", []) if "post-open" in str(a) or "mismatch" in str(a)], (s, st["alerts"])
        assert not st.get("mismatch"), s
    res, runner, _ = monday.mac_po_fresh
    jobs = {j["name"]: j for j in res["jobs"]}
    for s in SLOTS:
        assert jobs[f"postopen:{s}"]["action"] == "present", (s, jobs[f"postopen:{s}"])
    assert not runner.calls


# ====================================================================== B1: the racer's push lands first
@pytest.fixture()
def po_race(tmp_path):
    """slot9 alone: GitHub's post-open pass places its `-bp` order; the Mac, on a checkout taken before GitHub's
    push, runs the pass too and ITS push lands first (GitHub's commit then conflicts and is dropped by
    scripts/push_paper_reports.sh). Tuesday must still reconcile."""
    root = tmp_path / "paper-reports"
    root.mkdir()
    clock = Clock(datetime.combine(MON, time(7, 0), NY))
    with pytest.MonkeyPatch.context() as mp:
        patch_world(mp, clock)
        desk = Desk.create(root, clock, slots=["slot9"])
        am = desk.morning(MON)["slot9"]
        _fill_open(desk, MON, partial={"slot9": {"SPY": 0.7}})
        desk.at(MON, 9, 45)
        stale = tmp_path / "stale"
        shutil.copytree(root, stale)
        gh = desk.engine("slot9", argv=["--slot", "slot9", "--root", str(root), "--execute",
                                        "--cache-dir", str(tmp_path / "cache"), "--phase", "postopen"])
        n = len(desk.brokers["slot9"].submitted)
        res = mac(desk, "postopen", stale, tmp_path, 10, 15, slots=["slot9"])
        extra = desk.brokers["slot9"].submitted[n:]
        for p in (stale / "state" / "slot9").iterdir():          # the Mac's commit wins the push
            shutil.copy2(p, root / "state" / "slot9" / p.name)
        desk.at(MON, 10, 20)
        _fill_postopen(desk, MON)
        desk.close(MON)
        ev = desk.monitor(MON, combined=False)["slot9"]
        desk.overnight()
        tue = desk.morning(TUE)["slot9"]
    return am, gh, res, extra, ev, tue, desk


def test_postopen_racer_whose_push_wins_never_halts_tuesday(po_race):
    am, gh, res, extra, ev, tue, desk = po_race
    assert am.get("bp_clipped") and gh["status"] == "ok" and gh["orders"], gh.get("reason")
    assert not extra, [(o.symbol, o.qty, o.client_order_id) for o in extra]
    assert tue["status"] == "ok", (tue["status"], _bad(tue))
    assert not tue["reconciliation"]["unknown_orders"], tue["reconciliation"]
    holds = [a for a in ev["health"]["open_alerts_detail"] if a["tier"] in ("HALT_SAFE", "DEGRADE")]
    assert not holds, holds


# ====================================================================== B3: morning racers from Tuesday (M5)
WED, THU = date(2026, 11, 4), date(2026, 11, 5)
RACE_SLOTS = ["slot1", "slot9"]


def _session_day(desk: Desk, d: date, root: Path, tmp: Path, partial: dict | None = None,
                 postopen: bool = True) -> None:
    """The open, the 14:45 UTC gated post-open pass and its fills, the close."""
    _fill_open(desk, d, partial=partial or {})
    desk.at(d, 9, 45)
    for s in desk.brokers:
        if postopen and po.gate(root / "state" / s, desk.clock.now):
            desk.engine(s, argv=["--slot", s, "--root", str(root), "--execute", "--cache-dir",
                                 str(tmp / "cache" / s), "--phase", "postopen"])
    desk.at(d, 10, 20)
    _fill_postopen(desk, d)
    desk.close(d)


def run_racers(tmp: Path, push_wins: bool) -> dict:
    """Mon as scheduled; Tue and Wed: GitHub's 12:50 UTC run, then the Mac at 09:12 ET on a checkout of the
    previous evening (GitHub's push not visible: status unknown / a late cron). `push_wins`: the Mac's commit
    lands first and GitHub's is dropped (scripts/push_paper_reports.sh: a conflicting rebase is not pushed)."""
    root = tmp / "paper-reports"
    root.mkdir()
    clock = Clock(datetime.combine(MON, time(7, 0), NY))
    out: dict = {"racer": {}, "am": {}, "monitor": {}, "extra": {}}
    with pytest.MonkeyPatch.context() as mp:
        patch_world(mp, clock)
        desk = Desk.create(root, clock, slots=RACE_SLOTS)
        out["am"][MON] = desk.morning(MON)
        # half fills and no post-open pass: every morning has repair orders for the racer to meet
        half = {s: {"SPY": 0.5} for s in RACE_SLOTS}
        _session_day(desk, MON, root, tmp, partial=half, postopen=False)
        out["monitor"][MON] = desk.monitor(MON, combined=False)
        desk.overnight()
        for d in (TUE, WED):
            stale = tmp / f"stale-{d}"
            shutil.copytree(root, stale)                 # the previous evening's paper-reports
            out["am"][d] = desk.morning(d)
            n = {s: len(b.submitted) for s, b in desk.brokers.items()}
            mac(desk, "morning", stale, tmp, 9, 12, slots=RACE_SLOTS, d=d)
            out["extra"][d] = {s: desk.brokers[s].submitted[n[s]:] for s in RACE_SLOTS}
            out.setdefault("github_orders", {})[d] = {s: len(desk.orders_for(s, d)) for s in RACE_SLOTS}
            out["racer"][d] = {s: json.loads((stale / "reports" / s / f"{d}.json").read_text()) for s in RACE_SLOTS}
            if push_wins:
                for s in RACE_SLOTS:
                    for p in (stale / "state" / s).glob("*.json"):
                        shutil.copy2(p, root / "state" / s / p.name)
            _session_day(desk, d, root, tmp, partial=half, postopen=False)
            out["monitor"][d] = desk.monitor(d, combined=False)
            desk.overnight()
        out["am"][THU] = desk.morning(THU)
        out["desk"] = desk
    return out


@pytest.fixture(scope="module", params=[False, True], ids=["github-push-wins", "mac-push-wins"])
def racers(request, tmp_path_factory):
    return run_racers(tmp_path_factory.mktemp(f"racers-{request.param}"), request.param)


def test_morning_racer_on_a_stale_state_never_halts_and_submits_nothing(racers):
    assert all(n > 0 for n in racers["github_orders"][TUE].values()), racers["github_orders"]
    for d in (TUE, WED):
        for s in RACE_SLOTS:
            rep = racers["racer"][d][s]
            assert rep["status"] == "ok", (str(d), s, rep["status"], _bad(rep))
            assert not rep["reconciliation"]["unknown_orders"], (str(d), s, rep["reconciliation"])
            assert not racers["extra"][d][s], (str(d), s, racers["extra"][d][s])
            assert all(str(o["status"]).startswith(("already submitted", "not submitted")) for o in rep["orders"])


def test_every_morning_after_a_race_reconciles_cleanly(racers):
    for d in (TUE, WED, THU):
        for s in RACE_SLOTS:
            rep = racers["am"][d][s]
            assert rep["status"] in ("ok", "noop"), (str(d), s, rep["status"], _bad(rep))
            if rep["status"] == "ok":
                assert not rep["reconciliation"]["unknown_orders"], (str(d), s)
    for d, ev in racers["monitor"].items():
        for s, res in ev.items():
            holds = [a for a in res["health"]["open_alerts_detail"] if a["tier"] in ("HALT_SAFE", "DEGRADE")]
            assert not holds, (str(d), s, holds)
    desk = racers["desk"]
    for s, b in desk.brokers.items():
        ids = [o["client_order_id"] for o in b.orders.values()]
        assert len(ids) == len(set(ids)) and b.cash >= -1e-6 and min(b.qty.values()) >= 0, s


def test_a_truly_foreign_order_still_halts(tmp_path):
    """Only this slot's own deterministic ids for the fill day are adopted; any other unknown order halts."""
    from alpha_bot.core.types import OrderRequest, Side

    root = tmp_path / "paper-reports"
    root.mkdir()
    clock = Clock(datetime.combine(MON, time(7, 0), NY))
    with pytest.MonkeyPatch.context() as mp:
        patch_world(mp, clock)
        desk = Desk.create(root, clock, slots=["slot9"])
        desk.morning(MON)
        _session_day(desk, MON, root, tmp_path)
        desk.overnight()
        desk.at(TUE, 7, 40)
        b = desk.brokers["slot9"]
        b.submit_order(OrderRequest("SPY", 1.0, Side.BUY, "opg", "manual-20261103-SPY", "limit", 1.0))
        rep = desk.morning(TUE)["slot9"]
    assert rep["status"] == "halted" and any(c["name"] == "unknown_order" for c in rep["checks"])


def test_postopen_fills_bring_the_slots_closer_to_target(monday):
    for s, rep in monday.po.items():
        b = monday.desk.brokers[s]
        filled = [o for o in b.orders.values() if po.is_postopen_cid(o["client_order_id"]) and o["filled_qty"] > 0]
        if rep["orders"]:
            assert filled, (s, [(o["symbol"], o["status"]) for o in b.orders.values()
                                if po.is_postopen_cid(o["client_order_id"])])


# ====================================================================== lab + 21:30 UTC monitor
def test_lab_entry_is_a_late_day_limit_on_paper_and_within_cash(monday):
    rep = monday.lab_pm
    assert rep["status"] == "ok" and rep["entry_status"] == "decided_late_pending", rep
    late = monday.lab_late
    assert late["status"] == "ok" and late["entry_status"] == "ok", late
    buys = [o for o in monday.lab_broker.submitted if o.side.value == "buy"]
    assert buys and {(o.time_in_force, o.order_type) for o in buys} == {("day", "limit")}
    assert sum(o.qty * o.limit_price for o in buys) <= 100_000 * 0.97


def test_evening_monitor_is_clean(monday):
    for s, res in monday.evening.items():
        assert res["dryrun_rc"] == 0, s
        holds = [a for a in res["health"]["open_alerts_detail"] if a["tier"] in ("HALT_SAFE", "DEGRADE")]
        assert not holds, (s, holds)
        assert not [f for f in res["findings"] if f.tier in ("HALT_SAFE", "DEGRADE")], \
            (s, [(f.check, f.tier, f.detail) for f in res["findings"]])
        hb = res["health"]["today"].get("heartbeat") or {}
        assert hb.get("classification") == "ok", (s, hb)
        assert not {"HALT_SAFE", "DEGRADE"} & set(monday.flags[s]), (s, monday.flags[s])
    assert monday.lab_mon.get("tier") in (None, "OK", "LOG"), monday.lab_mon.get("tier")


def test_evening_telemetry_joins_the_fills(monday):
    root = monday.desk.root
    for s in SLOTS:
        rows = telemetry.read_rows(root / "reports" / s)
        assert rows, s
        cids = {r["client_order_id"] for r in rows}
        submitted = {o["client_order_id"] for o in monday.desk.orders_for(s, MON)}
        for r in rows:                      # T1: post-open rows too, apart (judged vs the quote mid)
            assert r["phase"] == ("postopen" if po.is_postopen_cid(r["client_order_id"]) else "preopen"), r
        assert bool([r for r in rows if r["phase"] == "postopen"]) == bool(monday.po.get(s, {}).get("orders")), s
        assert submitted <= cids, (s, sorted(submitted - cids)[:5])
        h = json.loads((root / "health" / f"{s}.json").read_text())
        ex = h.get("execution") or {}
        assert "error" not in ex and ex.get("pending") == 0, (s, ex)
        n_po = sum(po.is_postopen_cid(c) for c in submitted)
        assert ex["day"]["submitted"] == len(submitted) - n_po, (s, ex["day"])
        assert ex["day"]["postopen"]["submitted"] == n_po, (s, ex["day"])


def test_dashboard_today_renders(monday):
    text = (monday.desk.root / "DASHBOARD.md").read_text()
    assert "Today" in text.split("\n## ", 2)[1] or text.index("Today") < 400, text[:600]
    for s in SLOTS:
        assert f"Account {s[-1]}" in text or s in text, s
    assert "Traceback" not in text and "nan%" not in text.lower()


def test_a_clip_the_postopen_pass_topped_up_is_not_reported_as_pending(monday):
    """B2: the monitor's `bp_clipped` LOG finding ("repair buys the rest") and the dashboard's "the rest is bought
    next trading day" were post-open-unaware: every all-in bootstrap showed ⚠️ though the pass had bought it."""
    root = monday.desk.root
    today = (root / "DASHBOARD.md").read_text().split("## Today", 1)[1].split("\n## ", 1)[0]
    for s in monday.po:
        topped = po.topped_up(root / "reports" / s, str(MON))
        assert topped == (not monday.state_po[s]["last_target"].get("bp_clipped")), s
        clip_findings = [f for f in monday.evening[s]["findings"] if f.check == "bp_clipped"]
        assert bool(clip_findings) == (not topped), (s, clip_findings)
    assert any(po.topped_up(root / "reports" / s, str(MON)) for s in monday.po)
    assert "the rest was bought after the open" in today


# ====================================================================== Tue 12:50 UTC
def test_tuesday_reconciles_and_sends_no_surprises(monday):
    d = monday.desk
    for s, rep in monday.tue.items():
        assert rep["status"] == "ok", (s, rep.get("error"), rep.get("reason"), _bad(rep))
        rec = next(c for c in rep["checks"] if c["name"] == "reconciliation")
        assert rec["ok"], (s, rec)
        assert not rep["reconciliation"]["unknown_orders"], s
        assert not [a for a in rep["alerts"] if "persistent" in a or "unknown" in a], (s, rep["alerts"])
        new = d.brokers[s].submitted[monday.n_before["tue"][s]:]
        targets = set(d.state(s)["last_target"]["weights"])
        for o in new:
            assert o.symbol in targets or o.side.value == "sell", (s, o)
            if o.side.value == "sell":
                assert o.qty <= d.brokers[s].qty.get(o.symbol, 0.0) + 1e-9, (s, o)
        if s in GAP_SLOTS:
            assert rep["trade_reason"] in ("repair", "rebalance_day"), (s, rep["trade_reason"])
            assert monday.gapped[s] in {o.symbol for o in new}, (s, monday.gapped[s])
        assert not {"HALT_SAFE", "DEGRADE"} & set(monday.tue_flags[s]), (s, monday.tue_flags[s])
        buys = sum(o["qty"] * o["limit_price"] for o in rep["orders"] if o["side"] == "buy"
                   and str(o["status"]).startswith("submitted"))
        assert buys <= max(rep["account"]["cash"], 0.0) + 1e-6, (s, buys, rep["account"]["cash"])


def test_tuesday_lab_exits_its_lots(monday):
    rep = monday.tue_lab
    assert rep["status"] == "ok", rep
    sells = [o for o in monday.lab_broker.submitted if o.side.value == "sell"]
    held = monday.lab_broker.qty
    assert sells and all(o.time_in_force == "opg" for o in sells)
    assert {o.symbol for o in sells} == set(held)


def test_timeline_printout(monday):
    print("\n".join(monday.desk.events))
    for label, row in monday.steps:
        print(label, {s: round(v["cash"], 2) for s, v in row.items()})
    assert UTC


# ====================================================================== the REAL Monday: paper OPG limits expire
@pytest.fixture(scope="module")
def paper_monday(tmp_path_factory) -> Day:
    """The same day with Alpaca PAPER's measured OPG behaviour (2026-11-02: 229 of 238 OPG limits expired
    unfilled): every OPG leg expires; the post-open pass must invest every slot the same morning."""
    return run_monday(tmp_path_factory.mktemp("rehearsal-monday-paper"), opg_expire=True)


def test_paper_every_opg_leg_expires_and_every_slot_is_due(paper_monday):
    d = paper_monday.desk
    for s in SLOTS:
        opg = [o for o in d.orders_for(s, MON) if o["tif"] == "opg"]
        assert opg and all(o["status"] == "expired" and o["filled_qty"] == 0 for o in opg), s
        assert paper_monday.gate[s], (s, "a slot whose OPG legs all expired must get a post-open pass")


def test_paper_postopen_buys_everything_within_cash(paper_monday):
    pm = paper_monday
    for s, rep in pm.po.items():
        assert rep["status"] == "ok", (s, rep.get("error"), rep.get("reason"), _bad(rep))
        sent = [o for o in rep["orders"] if str(o["status"]).startswith("submitted")]
        assert sent and all(o["side"] == "buy" and o["tif"] == "day" for o in sent), s   # bootstrap: buys only
        reserve = sum(o["qty"] * o["limit_price"] for o in sent)
        assert reserve <= max(rep["account"]["cash"], 0.0) * (1 - 0.005) + 1e-6, (s, reserve)
        prior = {x: v["prior_close"] for x, v in rep["postopen_prices"].items()}
        col = CFG.slot(s).collar_pct or 0.02
        for o in sent:                  # never worse than the morning's collar around the prior close
            assert o["limit_price"] <= prior[o["symbol"]] * (1 + col) + 1e-6, (s, o)
        # every morning symbol is either bought, still within band, or skipped with a reason (the gapped name)
        skipped = {x["symbol"]: x["reason"] for x in rep["postopen"].get("skipped", [])}
        if s in GAP_SLOTS:
            assert "not chasing the gap" in skipped.get(pm.gapped[s], ""), (s, skipped)
        else:
            assert not skipped, (s, skipped)
        a = pm.after_po[s]
        tw = sum(pm.state_po[s]["last_target"]["weights"].values())
        inv = sum(q * a["prices"][x] for x, q in a["qty"].items()) / a["equity"]
        gap_w = pm.state_po[s]["last_target"]["weights"].get(pm.gapped.get(s), 0.0)
        # invested the same morning (not 96% cash); reserving at the limit keeps up to ~one collar in cash
        assert inv >= tw * (1 - col) - gap_w - 0.02, (s, inv, tw)
        assert a["cash"] >= -1e-6 and min(a["qty"].values()) >= 0, s


def test_paper_reruns_and_the_mac_race_add_no_duplicates(paper_monday):
    pm = paper_monday
    assert pm.n_before["mac_po"] == pm.n_before["mac_po_after"]
    for s, b in pm.desk.brokers.items():
        ids = [o["client_order_id"] for o in b.orders.values()]
        assert len(ids) == len(set(ids)), s
        assert pm.po_rerun[s]["status"] in ("noop", "ok") and not [
            o for o in pm.po_rerun[s].get("orders", []) if str(o["status"]).startswith("submitted")], s


def test_paper_cash_never_negative_at_any_step(paper_monday):
    for label, row in paper_monday.steps:
        for s, v in row.items():
            assert v["cash"] >= -1e-6 and v["min_qty"] >= 0, (label, s, v)


def test_paper_tuesday_reconciles_cleanly(paper_monday):
    pm = paper_monday
    for s, rep in pm.tue.items():
        assert rep["status"] == "ok", (s, rep.get("error"), _bad(rep))
        rec = next(c for c in rep["checks"] if c["name"] == "reconciliation")
        assert rec["ok"] and not rep["reconciliation"]["unknown_orders"], (s, rec)
        sup = rep["reconciliation"].get("superseded_by_postopen") or []
        assert sup, (s, "expired OPG legs completed by the pass are counted done")
        assert not [x for x in rep["reconciliation"].get("collar_unfilled", [])
                    if x["client_order_id"] in sup], s
        assert not [a for a in rep["alerts"] if "persistent" in a or "unknown" in a], (s, rep["alerts"])
        assert not {"HALT_SAFE", "DEGRADE"} & set(pm.tue_flags[s]), (s, pm.tue_flags[s])
        assert not {"HALT_SAFE", "DEGRADE"} & set(pm.flags[s]), (s, pm.flags[s])
        new = pm.desk.brokers[s].submitted[pm.n_before["tue"][s]:]
        assert not [o for o in new if o.side.value == "sell"], s        # nothing to undo
        if s in GAP_SLOTS:                                                # only what Monday left is repaired
            assert pm.gapped[s] in {o.symbol for o in new}, s
