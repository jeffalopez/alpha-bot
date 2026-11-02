# ruff: noqa: F811 - the `world` fixture is imported from the suite it extends
"""Day-trade lab fixes before the first lab entries (Mon 2026-11-02):

- H2 (reports/preflight/2026-11-02_review.md): a paper partial fill on an OPG exit is repaired by a post-open
  run (~09:45 ET, phase ``repair``, guarded by an ET window), and a lot sold at market in the same run as the
  entries no longer blocks them (orders and positions are refreshed after the exits);
- chaos drill (ISSUES.md Known Bugs "Needs-review (chaos drills)" #1): a truncated/corrupt
  state/<lab>/daylab.json never crashes `run` (entries blocked, broker positions still sold) and makes
  `monitor` write health with a HALT_SAFE ``state_unreadable`` finding;
- CLS buys at slot7's ``max_margin_multiplier = 1`` never reserve more than cash, even when Alpaca values the
  market-on-close buy at the ask (or the 104% of order value of its older docs) instead of our last price.
Offline (FakeBroker + fake lab data)."""
from __future__ import annotations

import json
from datetime import time, timedelta

import pytest
import yaml
from test_daylab import (  # noqa: F401 - fixture re-used
    EDT_DAY,
    EST_DAY,
    REPO,
    FakeLabData,
    P,
    _enter_and_fill,
    _et,
    history,
    make_lab,
    ny,
    utc,
    world,
)

from alpha_bot.execution import daylab as dl
from alpha_bot.execution.daylab import DayLab, LabParams
from alpha_bot.execution.fake import FakeBroker
from alpha_bot.execution.slots import load_slots

NXT = EST_DAY + timedelta(days=1)
# slot7's committed sleeves in the CLS venue (the live path); the paper venue `day_limit_late` that slots 4/7 run
# since 2026-11-03 is tested in tests/test_daylab_close_style.py
P7 = LabParams.from_dict({**load_slots().slot("slot7").params, "paper_close_style": "cls"})


def _sells(b, tif=None):
    return [o for o in b.submitted if o.side.value == "sell" and (tif is None or o.time_in_force == tif)]


# ====================================================================== H2: post-open exit repair
def test_repair_phase_only_acts_in_its_post_open_window(world):
    b, data, lab = world
    s = dl.SessionInfo(NXT, ny(NXT, 9, 30), ny(NXT, 16, 0))
    assert dl.repair_status(ny(NXT, 9, 45), s, P) == "ok"
    assert dl.repair_status(ny(NXT, 9, 29), s, P) == "before_open"
    assert dl.repair_status(ny(NXT, 11, 31), s, P) == "outside_window"
    assert dl.repair_status(ny(NXT, 9, 45), None, P) == "closed"
    _enter_and_fill(b, lab)
    b.now = ny(NXT, 12, 0)                          # a very late repair run: no-op, the afternoon run sells
    rep = lab.run("repair")
    assert rep["status"] == "ok" and rep["exit_status"].startswith("outside_repair_window") and not _sells(b)
    assert "entry_status" not in rep


def test_paper_partial_opg_exit_is_repaired_after_the_open_and_entries_go_ahead(world):
    b, data, lab = world
    _enter_and_fill(b, lab)
    held = b.qty["QQQ"]
    b.now = utc(NXT, 13, 50)                         # 08:50 EST: OPG sells
    lab.run()
    assert sum(o.qty for o in _sells(b, "opg")) == held
    b.now = ny(NXT, 9, 30)
    b.fill_auction({"QQQ": 101.0}, "opg", partial={"QQQ": 0.6})     # paper: random partial, rest canceled
    left = b.qty["QQQ"]
    assert 0 < left < held
    b.now = utc(NXT, 14, 45)                         # the new 09:45 EST repair run
    rep = lab.run("repair")
    assert rep["status"] == "ok"
    mk = _sells(b, "day")
    assert sum(o.qty for o in mk) == pytest.approx(left)
    assert all(o["late"] for o in rep["orders"])
    kinds = {e["kind"]: e["level"] for e in rep["events"]}
    assert kinds.get("opg_partial_exit") == "info" and "held_past_open" not in kinds   # routine on paper
    assert "entry_status" not in rep and not [o for o in b.submitted if o.side.value == "buy"
                                              and o.client_order_id.startswith("ab-20261104")]
    b.fill_auction({"QQQ": 101.2}, "day")
    assert "QQQ" not in b.qty
    data.r = history(NXT, {"QQQ": -0.03, "SPY": 0.01})
    b.now = ny(NXT, 15, 20)                          # afternoon: flat, so entries are not blocked
    rep = lab.run()
    assert rep["entry_status"] == "ok", rep["entry_status"]
    assert [o.time_in_force for o in b.submitted if o.client_order_id.startswith("ab-20261104")
            and o.side.value == "buy"] == ["cls", "cls"]
    st = json.loads(lab.state_path.read_text())
    assert len(dl.trips(st)) == 2 and all(t["late_exit"] for t in dl.trips(st))


class FillingBroker(FakeBroker):
    """Paper fills a market `day` sell during the session at once."""

    def submit_order(self, order):
        oid = super().submit_order(order)
        if order.time_in_force == "day":
            self.fill_auction({order.symbol: self.prices[order.symbol]}, "day")
        return oid


def test_lot_sold_at_market_in_the_afternoon_run_does_not_block_that_runs_entries(tmp_path):
    b = FillingBroker(cash=100_000.0, prices={"QQQ": 100.0, "SPY": 100.0}, now=ny(EST_DAY, 15, 27, 30))
    data = FakeLabData(history(EST_DAY, {"QQQ": -0.02, "SPY": 0.01}))
    lab = make_lab(tmp_path, b, data)
    _enter_and_fill(b, lab)
    data.r = history(NXT, {"QQQ": -0.03, "SPY": 0.01})
    b.now = ny(NXT, 15, 20)                          # every morning run missed: sold late, then entries
    rep = lab.run()
    assert {e["kind"] for e in rep["events"]} >= {"held_past_open"}
    assert "QQQ" not in b.qty and rep["reconciliation"]["mismatch"] == {}
    assert rep["entry_status"] == "ok", rep["entry_status"]
    assert [o.time_in_force for o in b.submitted if o.client_order_id.startswith("ab-20261104")] == \
        ["day", "day", "cls", "cls"]


def test_workflow_has_a_post_open_repair_run_in_both_dst_regimes():
    wf = yaml.safe_load((REPO / ".github" / "workflows" / "daylab.yml").read_text())
    crons = [c["cron"] for c in wf[True]["schedule"]]
    assert "45 14 * * 1-5" in crons
    for d in (EDT_DAY, EST_DAY):                     # a run 10-30 min after the 09:30 open, whatever the offset
        assert any(time(9, 40) <= _et(c, d) <= time(10, 0) for c in crons), d
    for job in ("lab", "lab7"):
        steps = wf["jobs"][job]["steps"]
        run = next(s["run"] for s in steps if s.get("name") == "Run the day-trade lab")
        assert '"$SCHEDULE" = "45 14 * * 1-5"' in run and "PHASE=repair" in run
        assert '--phase "$PHASE"' in run
    assert wf["env"]["SCHEDULE"] == "${{ github.event.schedule }}"
    # the surplus planner is still tied to the 19:20 UTC run only; lab jobs stay essential
    from alpha_bot.ops import budget as B

    assert B.classify("daylab", "day-trade lab (slot7)") == "lab" and "lab" in B.ESSENTIAL
    # 12:50 UTC: both labs; every other trigger: 1 keyless gate job, and both labs on the 3 triggers with work in
    # the current DST regime (repair, :20 decision, :52 late day-limit entry; ops/precheck.py skips the rest)
    assert B.DEFAULT_PROFILE["lab"]["jobs_per_weekday"] == 2 + (len(crons) - 1) + 2 * 3


def test_cli_accepts_the_repair_phase():
    assert dl.build_parser().parse_args(["run", "--phase", "repair"]).phase == "repair"
    with pytest.raises(ValueError, match="phase"):
        DayLab(P, FakeBroker(), None, state_dir=REPO / "nonexistent", report_dir=REPO / "nonexistent").run("x")


# ====================================================================== corrupt state
@pytest.mark.parametrize("text", ['{"version": 1, "strat', "[]", '{"version": 9, "strategy": "daylab"}', ""])
def test_unreadable_state_never_crashes_run_blocks_entries_and_still_sells(tmp_path, text):
    b = FakeBroker(cash=90_000.0, positions={"QQQ": 100}, prices={"QQQ": 100.0, "SPY": 100.0},
                   now=ny(NXT, 8, 50))
    data = FakeLabData(history(NXT, {"QQQ": -0.03, "SPY": -0.03}))
    lab = make_lab(tmp_path, b, data)
    lab.state_path.parent.mkdir(parents=True)
    lab.state_path.write_text(text)
    rep = lab.run()
    assert rep["status"] == "degraded" and rep["state_unreadable"]
    assert [(o.symbol, o.qty, o.time_in_force) for o in b.submitted] == [("QQQ", 100, "opg")]
    assert any(e["kind"] == "state_unreadable" and e["level"] == "alert" for e in rep["events"])
    assert lab.state_path.read_text() == text                        # the evidence is never overwritten
    assert (lab.state_dir / "daylab.recovery.json").exists()
    b.now = ny(NXT, 15, 20)                                           # afternoon: never enters on a lost state
    b.fill_auction({"QQQ": 100.0}, "opg")
    rep = lab.run()
    assert "state_unreadable" in rep["entry_status"] and rep["status"] == "degraded"
    assert not [o for o in b.submitted if o.side.value == "buy"]
    assert lab.state_path.read_text() == text


def test_unreadable_state_recovery_file_keeps_residual_leg_ids_unique(tmp_path):
    """Without a persisted recovery state every run would rebuild the same residual leg id, find that (partly
    filled, canceled) order at the broker and never sell the rest."""
    b = FakeBroker(cash=90_000.0, positions={"QQQ": 100}, prices={"QQQ": 100.0, "SPY": 100.0},
                   now=ny(NXT, 9, 40))
    lab = make_lab(tmp_path, b, FakeLabData(history(NXT, {"QQQ": 0.0, "SPY": 0.0})))
    lab.state_path.parent.mkdir(parents=True)
    lab.state_path.write_text('{"version": 1, "strat')
    lab.run("repair")
    b.fill_auction({"QQQ": 100.0}, "day", partial={"QQQ": 0.5})       # half filled, the rest canceled
    b.now = ny(NXT, 9, 50)
    lab.run("repair")
    cids = [o.client_order_id for o in b.submitted]
    assert len(cids) == 2 and len(set(cids)) == 2
    assert [o.qty for o in b.submitted] == [100, 50]


def test_monitor_on_unreadable_state_writes_halt_safe_health(tmp_path):
    root = tmp_path
    sd = root / "state" / "slot7"
    sd.mkdir(parents=True)
    (sd / "daylab.json").write_text('{"version": 1, "strat')
    b = FakeBroker(cash=100_000.0, positions={"SPY": 3}, prices={"SPY": 100.0}, now=ny(EST_DAY, 17, 30))
    out = dl.run_lab_monitor(P7, b, FakeLabData({}), root=root, slot="slot7", now=b.now, weekly="force")
    h = json.loads((root / "health" / "slot7.json").read_text())
    assert h["tier"] == "HALT_SAFE" and h["open_alerts"][0] == "state_unreadable"
    assert "JSONDecodeError" in h["open_alerts_detail"][0]["detail"] and "SPY" in h["open_alerts_detail"][0]["detail"]
    assert (sd / "HALT_SAFE").exists() and out["weekly"] and "state_unreadable" in out["weekly"]
    assert (sd / "daylab.json").read_text() == '{"version": 1, "strat'          # untouched
    # without broker keys too (health still written, still HALT_SAFE)
    out = dl.run_lab_monitor(P7, None, None, root=root, slot="slot7", now=b.now, weekly="off",
                             status="not_configured")
    assert out["health"]["tier"] == "HALT_SAFE"
    # once the file is restored the next monitor clears the flag
    (sd / "daylab.json").write_text(json.dumps(dl.new_lab_state({})))
    b.qty.clear()
    out = dl.run_lab_monitor(P7, b, FakeLabData({}), root=root, slot="slot7", now=b.now, weekly="off")
    assert "state_unreadable" not in out["health"]["open_alerts"] and not (sd / "HALT_SAFE").exists()


# ====================================================================== CLS sizing at multiplier 1
class AskReserveBroker(FakeBroker):
    """Multiplier-1 reservation model where a market (CLS) buy is valued at ask × (1 + extra) (core session:
    far side of the NBBO; Alpaca's older docs: 104% of order value), not at our last price."""

    def __init__(self, *a, spread: float = 0.0005, extra: float = 0.04, **k):
        super().__init__(*a, margin_multiplier=1.0, **k)
        self.spread, self.extra = spread, extra

    def _reservation(self, side, qty, symbol, limit_price):
        if side != "buy":
            return 0.0
        px = limit_price if limit_price is not None else self.prices.get(symbol, 0.0) * (1 + self.spread)
        return qty * px * (1 + self.extra)


def _all_in(n_sleeves=3, frac=0.3233):           # Σ fractions 0.97 = 1 − cash buffer (the allowed maximum)
    return LabParams(sleeves=tuple(dl.Sleeve(f"s{i}", "overnight_hold", s, frac)
                                   for i, s in enumerate(("SPY", "IWM", "TLT")[:n_sleeves])), cash_buffer=0.03)


@pytest.mark.parametrize("params, cash", [(P7, 100_000.0), (_all_in(), 100_000.0), (_all_in(), 60_000.0)])
def test_cls_buys_never_reserve_more_than_cash_at_multiplier_1(tmp_path, params, cash):
    b = AskReserveBroker(cash=cash, prices={"SPY": 100.0, "IWM": 100.0, "TLT": 100.0}, now=ny(EST_DAY, 15, 27))
    data = FakeLabData({s: {d: 0.0 for d in history(EST_DAY, {"QQQ": 0, "SPY": 0})["SPY"]}
                        for s in ("SPY", "IWM", "TLT")})
    lab = DayLab(params, b, data, state_dir=tmp_path / "state" / "slot7", report_dir=tmp_path / "reports" / "slot7",
                 slot="slot7", execute=True, log=lambda _m: None, sleep=lambda _s: None)
    rep = lab.run()
    assert rep["status"] == "ok" and not [e for e in rep["events"] if e["kind"] == "submit_failed"], rep["events"]
    buys = [o for o in b.submitted if o.side.value == "buy"]
    n_signals = sum(s["signal"] for s in rep["decision"]["sleeves"].values())   # P7's r_spy: no prev close here
    assert len(buys) == n_signals >= 2 and all(o.qty >= 1 for o in buys)
    reserved = sum(b._reservation("buy", o.qty, o.symbol, None) for o in buys)
    assert reserved <= cash and b.order_buying_power() >= 0
    sz = json.loads(lab.state_path.read_text())["sessions"]["2026-11-03"]["sizing"]
    assert sz["order_buying_power"] == pytest.approx(cash)


def test_size_budgets_the_reserve_buffer_against_the_smallest_buying_power():
    lab = DayLab(_all_in(), FakeBroker(), None, state_dir=REPO / "nonexistent", report_dir=REPO / "nonexistent")
    dec = {"sleeves": {f"s{i}": {"signal": True, "symbol": s, "fraction": 0.3233}
                       for i, s in enumerate(("SPY", "IWM", "TLT"))},
           "symbols": {s: {"last_price": 100.0} for s in ("SPY", "IWM", "TLT")}}
    q = lab.size(dec, 100_000, 100_000, 100_000, 100_000)
    assert sum(q.values()) * 100 * (1 + lab.p.reserve_buffer) <= 100_000 * (1 - lab.p.cash_buffer)
    q2 = lab.size(dec, 100_000, 100_000, 100_000, 50_000)              # broker's own order BP binds
    assert sum(q2.values()) * 100 * (1 + lab.p.reserve_buffer) <= 50_000 * (1 - lab.p.cash_buffer)
    assert lab.size(dec, 100_000, 100_000, 100_000, None) == q      # unknown order BP: cash/BP only
    assert lab.size(dec, 100_000, 100_000, 100_000, -5.0) == {}


def test_committed_lab_params_keep_a_reserve_buffer():
    for s in ("slot4", "slot7"):
        assert LabParams.from_dict(load_slots().slot(s).params).reserve_buffer >= 0.04
