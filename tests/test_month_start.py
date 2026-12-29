"""2026-12-01 incident: a missed month-start rebalance is caught up the next session, and the turnover guard measures
the strategy's own past rebalances the way the plan measures today's (from the price-drifted book). All offline."""
from __future__ import annotations

from datetime import date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pytest
import yaml
from test_execution import Sim, world  # noqa: F401 - pytest fixture re-used

from alpha_bot.execution.base import AssetInfo, BrokerError
from alpha_bot.execution.live import LiveEngine, missed_rebalance
from alpha_bot.execution.safeguards import (
    SafeguardConfig,
    catch_up_limit,
    drifted_turnover_history,
    target_turnover_history,
    turnover_limit,
)
from alpha_bot.execution.slots import load_slots
from alpha_bot.monitor.flags import request_resync
from alpha_bot.ops import fallback as fb
from alpha_bot.strategies.signal import SignalStrategy, register_signal

REPO = Path(__file__).resolve().parents[1]
STRAT = {"strategy": "test_monthly_alternating", "symbols": ["AAA", "BBB"]}


def _to_oct_30(sim: Sim) -> None:
    sim.run(date(2026, 10, 20))                  # bootstrap: Sep 30's target (BBB)
    sim.trade_day(date(2026, 10, 20))
    for d in (date(2026, 10, 21), date(2026, 10, 30)):
        sim.run(d)
        sim.trade_day(d)


# ====================================================================== catch-up of a missed rebalance
@pytest.mark.parametrize("light", [False, True])
@pytest.mark.parametrize("missed", ["aborted", "never_ran"])
def test_missed_month_start_rebalance_is_caught_up_next_session(world, tmp_path, light, missed):  # noqa: F811
    """Nov 2 (the Oct 30 month-end's trade) aborts (slot3: turnover guard) or never runs (slot6: timed out): Nov 3
    trades toward the Oct 30 target (reason resume, full run even on a reconcile-only slot); Nov 4 holds again."""
    sim = Sim(world, tmp_path, light_off_rebalance=light, **STRAT)
    _to_oct_30(sim)
    if missed == "aborted":
        rep = sim.run(date(2026, 11, 2), safeguards=SafeguardConfig(max_turnover=0.01))
        assert rep["status"] == "aborted" and rep["trade_reason"] == "rebalance_day" and rep["orders"]
        assert all("aborted" in o["status"] for o in rep["orders"])
    sim.trade_day(date(2026, 11, 2))
    rep = sim.run(date(2026, 11, 3))
    assert rep["status"] == "ok" and rep["trade_reason"] == "resume" and not rep["decision"].get("light")
    assert any("catching up the monthly rebalance of 2026-10-30" in n for n in rep["notes"])
    assert {(o["symbol"], o["side"]) for o in rep["orders"]} >= {("AAA", "buy"), ("BBB", "sell")}
    sim.trade_day(date(2026, 11, 3))
    rep = sim.run(date(2026, 11, 4))
    assert rep["status"] == "ok" and rep["trade_reason"] is None and rep["orders"] == []
    assert bool(rep["decision"].get("light")) is light


def test_a_completed_rebalance_is_not_caught_up_again(world, tmp_path):  # noqa: F811
    sim = Sim(world, tmp_path, light_off_rebalance=True, **STRAT)
    _to_oct_30(sim)
    assert sim.run(date(2026, 11, 2))["trade_reason"] == "rebalance_day"
    sim.trade_day(date(2026, 11, 2))
    rep = sim.run(date(2026, 11, 3))
    assert rep["trade_reason"] is None and rep["decision"].get("light") and rep["orders"] == []


def test_missed_rebalance_rule():
    lt = {"decision_date": "2026-11-02"}
    assert missed_rebalance(lt, pd.Timestamp("2026-11-30"), "monthly")          # slot3 on 2026-12-02
    assert not missed_rebalance({"decision_date": "2026-11-30"}, pd.Timestamp("2026-11-30"), "monthly")
    assert not missed_rebalance({"decision_date": "2026-12-01"}, pd.Timestamp("2026-11-30"), "monthly")  # bootstrap
    assert not missed_rebalance(None, pd.Timestamp("2026-11-30"), "monthly")      # first run: bootstrap path
    assert not missed_rebalance(lt, None, "monthly")
    assert not missed_rebalance(lt, pd.Timestamp("2026-11-30"), "daily", "2026-11-27")   # every day decides anyway


def test_missed_rebalance_rule_for_change_dates():
    """Banded books re-derive their dates over a moving window: a date mismatch alone is never a missed trade. Only a
    decision no completed run has seen (>= the last completed session) and no trade has acted on is caught up."""
    lt, dec = {"decision_date": "2026-12-22", "fill_date": "2026-12-23"}, pd.Timestamp("2026-12-31")

    def missed(last=dec, done="2026-12-31", lt=lt):
        return missed_rebalance(lt, last, "custom dates", done)
    assert missed()                                                # Jan 4's run failed: Jan 5 catches Dec 31 up
    assert missed(done="2026-12-30")                               # ... or the slot was down since Dec 30
    assert not missed(done="2027-01-04")                           # Jan 4's run completed: it saw that decision
    assert not missed(last=pd.Timestamp("2026-12-28"))             # a recomputed OLDER date: never a missed trade
    assert not missed(lt={"decision_date": "2026-12-31", "fill_date": "2027-01-04"})    # died after sending its orders
    assert not missed(done=None) and not missed(lt=None) and not missed(last=None)


@register_signal
class _Banded(SignalStrategy):
    """Test-only change-date book: decisions on Oct 1 (20% each) and Nov 3 (AAA 30%), i.e. a trade on Nov 4."""
    name = "test_change_dates"
    default_params: dict = {}
    rebalance = [pd.Timestamp("2026-10-01"), pd.Timestamp("2026-11-03")]

    def weights(self, data, fundamentals=None):
        W = pd.DataFrame(0.2, index=data.index, columns=data.symbols)
        W.loc["2026-11-03":, "AAA"] = 0.3
        return W


NOV4 = date(2026, 11, 4)


def _banded_days(world, tmp_path, hook):  # noqa: F811
    """[(day, status, trade_reason, orders sent)] from Nov 3; `hook(sim, d)` may return a report instead of that run."""
    sim = Sim(world, tmp_path, strategy="test_change_dates", symbols=["AAA", "BBB", "SPY"])
    sim.broker.assets = {s: AssetInfo(s, True, True, f"{s} ETF") for s in ("AAA", "BBB", "SPY")}
    out = []
    for d in pd.bdate_range("2026-10-28", "2026-11-13").date:
        n = len(sim.broker.submitted)
        rep = hook(sim, d) or sim.run(d)
        sim.trade_day(d)
        if d >= date(2026, 11, 3):
            out.append((d.day, rep["status"], rep.get("trade_reason"), len(sim.broker.submitted) - n))
    return sim, out


def _aaa(sim) -> float:
    return sim.broker.qty["AAA"] * sim.broker.prices["AAA"] / sim.broker.equity()


def _data_down(sim, d):
    real = sim.data.daily_bars

    def boom(*_a, **_k):
        raise ConnectionError("data API 503")
    sim.data.daily_bars = boom
    try:
        return sim.run(d)
    finally:
        sim.data.daily_bars = real


@pytest.mark.parametrize("how", ["aborted", "error", "halted by the switch", "never ran", "never ran + RESYNC"])
def test_a_failed_change_date_morning_is_caught_up_once(world, tmp_path, how):  # noqa: F811
    """Slots 1, 2, 5, 8 (2026-12-29): a decision morning that failed left the old book until the next change date."""
    switch = tmp_path / "state" / "KILL_SWITCH"

    def hook(sim, d):
        if switch.exists():
            switch.unlink()
        if d != NOV4:
            return None
        if how == "aborted":
            return _data_down(sim, d)
        if how == "error":
            sim.broker.fail["get_assets"] = [BrokerError("503", 503)]
            return sim.run(d)
        if how == "halted by the switch":
            switch.write_text("halt")
            return sim.run(d)
        if how.endswith("RESYNC"):
            request_resync(tmp_path / "state", "missed_run", str(d))
        return {"status": "never ran"}
    sim, days = _banded_days(world, tmp_path, hook)
    assert days[1][2] is None or days[1][1] in ("aborted", "error")
    assert days[1][3] == 0 and days[2][1:3] == ("ok", "resume") and days[2][3] > 0        # Nov 5 catches it up
    assert all(x[1:] == ("ok", None, 0) for x in days[3:]), days                          # once
    assert _aaa(sim) == pytest.approx(0.3, abs=0.02)


def test_a_failed_morning_without_a_decision_trades_nothing_later(world, tmp_path):  # noqa: F811
    _, days = _banded_days(world, tmp_path, lambda sim, d: _data_down(sim, d) if d == date(2026, 11, 9) else None)
    assert days[4][:2] == (9, "aborted") and [x[0] for x in days if x[3]] == [4]


def test_a_change_date_trade_whose_run_died_after_sending_is_not_traded_twice(world, tmp_path, monkeypatch):  # noqa: F811
    """The orders went out and filled, only the run's end is missing (`last_completed` is a day old)."""
    real = LiveEngine._performance

    def hook(sim, d):
        def die(*_a, **_k):
            raise RuntimeError("killed after the orders went out")
        monkeypatch.setattr(LiveEngine, "_performance", die if d == NOV4 else real)
    sim, days = _banded_days(world, tmp_path, hook)
    assert days[1][1:3] == ("error", "rebalance_day") and days[1][3] > 0
    assert all(x[1:] == ("ok", None, 0) for x in days[2:]), days
    assert sim.state()["last_target"]["complete"] is True


def test_a_catch_up_never_reopens_exhausted_repairs(world, tmp_path):  # noqa: F811
    """An order refused every day ends each run as an error (never completed). After the 3 repairs the slot stops and
    says so; a catch-up here would reset the repair count and trade every day from then on."""
    def hook(sim, d):
        if d < NOV4:
            return None
        real = sim.broker.submit_order

        def refuse(o):
            if o.symbol == "AAA":
                raise BrokerError("forbidden", 403)
            return real(o)
        sim.broker.submit_order = refuse
        try:
            return sim.run(d)
        finally:
            sim.broker.submit_order = real
    sim, days = _banded_days(world, tmp_path, hook)
    assert [x[2] for x in days[1:]] == ["rebalance_day", "repair", "repair", "repair", None, None, None, None], days
    assert "repairs exhausted" in str(sim.state()["alerts"])


# ====================================================================== drift-aware turnover guard
def _book(n_names: int, swaps: int, seed: int = 0):
    """Monthly equal-weight top-n book, `swaps` names replaced per month, and daily prices with real dispersion."""
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2025-01-01", "2026-11-30")
    syms = [f"S{i:03d}" for i in range(n_names * 4)]
    close = pd.DataFrame(np.exp(np.cumsum(0.03 * rng.standard_normal((len(days), len(syms))), axis=0)),
                         index=days, columns=syms)
    month_ends = pd.DatetimeIndex(pd.Series(days, index=days).groupby(days.to_period("M")).max().values)
    held = list(syms[:n_names])
    spare = list(syms[n_names:])
    rows = []
    for _ in month_ends:
        rows.append({s: 1.0 / n_names for s in held})
        out = held[:swaps]
        held = held[swaps:] + spare[:swaps]
        spare = spare[swaps:] + out
    W = pd.DataFrame(rows, index=month_ends).fillna(0.0)
    return W, close


def test_drifted_history_counts_the_drift_the_plan_trades():
    W, close = _book(50, 3)
    tgt, dft = target_turnover_history(W), drifted_turnover_history(W, close)
    assert tgt.round(6).eq(0.12).all()                 # 3 of 50 names swapped: 6% out + 6% in, every month
    assert (dft > tgt).all() and dft.mean() > 0.2      # + the reweighting of the drifted book back to equal weight
    assert drifted_turnover_history(W, None).equals(tgt) and drifted_turnover_history(W.iloc[:1], close).empty
    # cash (weight not invested) keeps its value: a 50% stock book whose stock doubles is 2/3 stock before the trade
    w = pd.DataFrame({"A": [0.5, 0.5]}, index=pd.to_datetime(["2026-10-30", "2026-11-30"]))
    px = pd.DataFrame({"A": [10.0, 20.0]}, index=w.index)
    assert drifted_turnover_history(w, px).iloc[0] == pytest.approx(2 / 3 - 0.5)


def test_turnover_guard_passes_the_normal_month_start_trade_and_still_aborts_a_spike():
    """quality_core 2026-12-01: 29.9% planned vs a 25% limit from target-only history. With the drifted history a
    normal month (swaps + drift) passes; a bug-like trade (the whole book replaced) still aborts, as before."""
    W, close = _book(50, 4, seed=1)
    cfg = SafeguardConfig()
    old = turnover_limit(target_turnover_history(W.iloc[-15:]), cfg)
    new = turnover_limit(drifted_turnover_history(W.iloc[-15:], close), cfg)
    assert old == pytest.approx(0.25)                          # 1.5 x 16% < the 25% floor
    normal = drifted_turnover_history(W.iloc[-2:], close).iloc[0]      # today's trade, measured like the plan
    assert old < normal <= new
    assert new < 1.0 < 2.0                                     # replacing the whole book (~200%) still aborts
    assert turnover_limit(drifted_turnover_history(W.iloc[-15:], close), SafeguardConfig(max_turnover=0.2)) == 0.2


# ====================================================================== the turnover guard after a missed decision
def _catch_up(targets=None, *, lt=None, last_completed="2026-12-31", held=False, cfg=None, t="2027-01-05", hist=None):
    """Last trade: the Dec 28 decision, 50% A (which doubles on Jan 4). Decisions on Dec 28, Dec 31 and Jan 5."""
    days = pd.bdate_range("2026-12-24", "2027-01-08")
    closes = {"A": pd.Series(100.0, index=days), "B": pd.Series(50.0, index=days)}
    closes["A"].loc["2027-01-04":] = 200.0
    lt = {"decision_date": "2026-12-28", "weights": {"A": 0.5}, "complete": True} if lt is None else lt
    hist = {"2026-12-28": 0.4, "2026-12-31": 0.9, "2027-01-05": 0.8} if hist is None else hist
    h = pd.Series(list(hist.values()), index=pd.to_datetime(list(hist)), dtype=float)
    return catch_up_limit(lt, {"B": 0.9} if targets is None else targets, h, pd.Timestamp(t), closes, last_completed,
                          held=held, cfg=cfg)


def test_catch_up_limit_covers_the_missed_decisions_and_nothing_more():
    """2026-12-29: a failed Jan 4 morning, then 'turnover 88% > limit 78% (likely bug)' on every later day."""
    lim, missed = _catch_up()
    assert missed == ["2026-12-31"]
    assert lim == pytest.approx(2 / 3 + 0.9 + 0.05)            # A drifted to 2/3 of the book: sell it, buy 0.9 B
    assert _catch_up(hist={"2026-12-31": 0.3, "2027-01-05": 0.4})[0] == pytest.approx(0.75)      # never above their sum
    assert _catch_up(hist={"2026-12-31": 2.0, "2027-01-05": 2.0}, targets={"B": 9.0})[0] == 2.05      # nor the hard cap


@pytest.mark.parametrize("why,kw", {
    "yesterday's run completed: a re-dated decision in between is not a miss": {"last_completed": "2027-01-05"},
    "today's decision only": {"t": "2026-12-31"},
    "one missed decision traded alone fits its own history": {"hist": {"2026-12-28": 0.4, "2026-12-31": 0.9}},
    "unfinished last trade (its own limit is carried)": {"lt": {"decision_date": "2026-12-28", "weights": {"A": 0.5},
                                                                "complete": False}},
    "no trade yet": {"lt": {}},
    "never completed a run": {"last_completed": None},
    "no history": {"hist": {}},
    "an explicit limit is the owner's": {"cfg": SafeguardConfig(max_turnover=0.2)},
    "the live account": {"cfg": SafeguardConfig(catch_up_margin=None)},
    "a target that is not a number": {"targets": {"B": float("nan")}, "hist": {"2026-12-31": float("nan"),
                                                                              "2027-01-05": 0.8}},
}.items())
def test_catch_up_limit_is_none_when_nothing_was_missed(why, kw):
    assert _catch_up(**kw) is None, why


def test_catch_up_limit_after_a_monitor_hold():
    """Held mornings complete without trading, so `last_completed` moves on although the decision never traded."""
    assert _catch_up(last_completed="2027-01-05", held=True)[1] == ["2026-12-31"]


def test_the_live_account_never_raises_its_turnover_limit():
    src = (REPO / "src" / "alpha_bot" / "execution" / "live_mode.py").read_text()
    assert "catch_up_margin=None" in src


@register_signal
class _TwoChanges(SignalStrategy):
    """Test-only change-date book: 20% each, then AAA 40% (Nov 3's close), then BBB 40% too (Nov 4's close)."""
    name = "test_two_changes"
    default_params: dict = {}
    rebalance = [pd.Timestamp("2026-10-01"), pd.Timestamp("2026-11-03"), pd.Timestamp("2026-11-04")]

    def weights(self, data, fundamentals=None):
        W = pd.DataFrame(0.2, index=data.index, columns=data.symbols)
        W.loc["2026-11-03":, "AAA"] = 0.4
        W.loc["2026-11-04":, "BBB"] = 0.4
        return W


def _two_changes(world, tmp_path, *, miss=True, before_nov5=None, **over):  # noqa: F811
    """Nov 4's run (the first change) finds no data; reports from Nov 4 on."""
    sim = Sim(world, tmp_path, strategy="test_two_changes", symbols=["AAA", "BBB", "SPY"], **over)
    sim.broker.assets = {s: AssetInfo(s, True, True, f"{s} ETF") for s in ("AAA", "BBB", "SPY")}
    out = {}
    for d in pd.bdate_range("2026-10-28", "2026-11-11").date:
        if d == date(2026, 11, 5) and before_nov5:
            before_nov5(sim)
        out[d.day] = _data_down(sim, d) if miss and d == NOV4 else sim.run(d)
        sim.trade_day(d)
    return sim, {k: v for k, v in out.items() if 4 <= k <= 11}


def _raised(rep) -> bool:
    return any("raised to" in n for n in rep["notes"])


def test_two_decisions_traded_at_once_pass_the_guard_once(world, tmp_path):  # noqa: F811
    sim, r = _two_changes(world, tmp_path)
    assert r[4]["status"] == "aborted"
    assert r[5]["status"] == "ok" and r[5]["trade_reason"] == "rebalance_day" and _raised(r[5]), r[5]["checks"]
    p = r[5]["plan"]
    assert 0.35 < p["turnover"] <= p["turnover_limit"] < 0.5
    assert _aaa(sim) == pytest.approx(0.4, abs=0.03) and not any(_raised(r[k]) for k in r if k != 5)


def test_without_the_catch_up_limit_the_book_stays_wrong(world, tmp_path):  # noqa: F811
    """What the fix cures (and what the live account does on purpose: it waits for a person)."""
    sim, r = _two_changes(world, tmp_path, safeguards=SafeguardConfig(catch_up_margin=None))
    assert all(x["status"] == "aborted" and "turnover" in str([c for c in x["checks"] if not c["ok"]])
               for k, x in r.items() if k > 4)
    assert _aaa(sim) == pytest.approx(0.2, abs=0.03)


def test_no_missed_morning_never_raises_the_limit(world, tmp_path):  # noqa: F811
    _, r = _two_changes(world, tmp_path, miss=False)
    assert all(x["status"] == "ok" and not _raised(x) for x in r.values())


@pytest.mark.parametrize("wrong", ["cash", "last trade lost", "last trade garbled"])
def test_the_raised_limit_still_stops_a_bug(world, tmp_path, wrong):  # noqa: F811
    """A glitch on the very morning the limit is raised: an account that looks 50x bigger is refused as before, and a
    damaged state file can't widen the limit past the missed decisions' own turnovers."""
    import json

    def glitch(sim):
        if wrong == "cash":
            sim.broker.cash += 5_000_000
            return
        f = next(x for x in (tmp_path / "state").glob("*.json") if "dry-run" not in x.name)
        st = json.loads(f.read_text())
        st["last_target"]["weights"] = {} if wrong == "last trade lost" else {"AAA": "x"}
        f.write_text(json.dumps(st))
    _, r = _two_changes(world, tmp_path, before_nov5=glitch)
    if wrong == "last trade garbled":
        assert r[5]["status"] == "aborted" and not _raised(r[5]) and "not computed" in str(r[5]["notes"])
    elif wrong == "cash":
        assert r[5]["status"] == "aborted" and "turnover" in str([c for c in r[5]["checks"] if not c["ok"]])
    else:
        assert r[5]["plan"]["turnover_limit"] < 0.5            # the path figure says 100%, the decisions' sum 40%


# ====================================================================== one engine bound everywhere + cache keys
def _wf(name: str) -> dict:
    return yaml.safe_load((REPO / ".github" / "workflows" / name).read_text())


def _engine_steps(job: dict) -> list[dict]:
    return [s for s in job["steps"] if "alpha_bot.execution.live" in (s.get("run") or "")]


def test_stock_slot_engine_bound_is_one_constant_on_every_runner():
    """2026-12-01: 24 min (prewarm), 22 (paper, Mac) and 18 (release) all cut the same cold build. One bound now."""
    t = fb.STOCK_ENGINE_TIMEOUT_MIN
    assert fb.TIMEOUTS["paper"] == fb.TIMEOUTS["prewarm"] == t * 60
    pt = _wf("paper-trade.yml")["jobs"]
    for job in (pt["paper"], pt["prewarm"]):
        assert [s["timeout-minutes"] for s in _engine_steps(job)] == [t]
        assert job["timeout-minutes"] > t
    paper = pt["paper"]
    claim = next(s for s in paper["steps"] if s.get("id") == "lease")
    ttl = float(claim["run"].split("--ttl-min ")[1].split()[0])
    assert ttl > paper["timeout-minutes"]               # the lease outlives the job that holds it
    dry = _wf("release.yml")["jobs"]["dryrun"]
    stock = {n for n, s in load_slots().trading_slots().items() if s.fundamentals}
    steps = [s for s in dry["steps"] if (s.get("env") or {}).get("SLOT") in stock]
    assert {s["env"]["SLOT"] for s in steps} == stock and all(s["timeout-minutes"] == t for s in steps)
    assert dry["timeout-minutes"] > t + 2 * 8
    # inside the OPG window: a run dispatched at 08:05 ET still ends before the 09:25 cutoff
    assert 5 + paper["timeout-minutes"] < 80


def test_cache_restore_prefers_the_slots_own_last_month_entry():
    """2026-12-01: `live-<ym>-` found nothing in a new month, so `live-` restored the newest entry of ANY slot (slot2's
    22 MB) instead of slot6's own 57 MB November cache. The slot's own previous-month entry now comes first."""
    pt = _wf("paper-trade.yml")["jobs"]
    for job in (pt["paper"], pt["prewarm"]):
        month = next(s for s in job["steps"] if s.get("id") == "month")
        assert 'prev=$(date -u -d "$(date -u +%Y-%m-01) -1 day" +%Y-%m)' in month["run"]
        rest = next(s for s in job["steps"] if s.get("uses", "").startswith("actions/cache/restore"))
        keys = rest["with"]["restore-keys"].splitlines()
        assert keys[:2] == ["live-${{ steps.month.outputs.ym }}-${{ matrix.slot }}-",
                            "live-${{ steps.month.outputs.prev }}-${{ matrix.slot }}-"], keys
    for wf, slots in (("release.yml", ("slot2", "slot3", "slot6")), ("monitor.yml", ("slot3", "slot6"))):
        steps = [s for j in _wf(wf)["jobs"].values() for s in j.get("steps", [])]
        for slot in slots:
            rest = next(s for s in steps if s.get("name", "").endswith(f"(read-only), {slot}"))
            keys = rest["with"]["restore-keys"].splitlines()
            assert keys[:2] == [f"live-${{{{ steps.month.outputs.ym }}}}-{slot}-",
                                f"live-${{{{ steps.month.outputs.prev }}}}-{slot}-"], (wf, keys)


# ====================================================================== the Mac's own night prewarm
def _fb_paths(tmp_path: Path) -> fb.Paths:
    return fb.Paths(home=tmp_path / "home", python=Path("/py"), log_file=tmp_path / "logs/fallback.log",
                    env_file=tmp_path / ".env", code_dir=REPO)


def test_mac_prewarm_runs_each_stock_slot_dry_on_an_empty_state_in_its_own_cache(tmp_path):
    cfg = load_slots()
    stock = [s for s in cfg.trading_slots().values() if s.fundamentals]
    env = {k: "x" for s in cfg.trading_slots().values() for k in (s.key_env, s.secret_env)}
    calls = []

    def runner(argv, cenv, cwd, timeout, out):
        calls.append((argv, cenv, cwd, timeout))
        return 0

    paths = _fb_paths(tmp_path)
    res = fb.prewarm(paths, datetime(2026, 12, 1, 3, 20, tzinfo=fb.NY), runner=runner, env=env, cfg=cfg)
    assert [r["slot"] for r in res] == [s.name for s in stock] and all(r["rc"] == 0 for r in res)
    for (argv, cenv, cwd, timeout), s in zip(calls, stock, strict=True):
        assert argv[argv.index("--slot") + 1] == s.name and "--dry-run" in argv and "--execute" not in argv
        assert argv[argv.index("--cache-dir") + 1] == "data/cache/live" and cwd == paths.run_dir(s.name)
        assert not Path(argv[argv.index("--root") + 1]).exists()          # an empty scratch state, gone after
        assert timeout == fb.STOCK_ENGINE_TIMEOUT_MIN * 60
        keys = {k for k in cenv if k.startswith("ALPACA")}
        assert keys == {s.key_env, s.secret_env}                            # that slot's two keys only
    # nothing outside the month-edge session nights' window
    for when in (datetime(2026, 12, 1, 6, 0, tzinfo=fb.NY), datetime(2026, 11, 17, 3, 20, tzinfo=fb.NY),
                 datetime(2026, 11, 28, 3, 20, tzinfo=fb.NY)):
        calls.clear()
        assert fb.prewarm(paths, when, runner=runner, env=env, cfg=cfg)[0].get("rc") is None and calls == []
    # a slot without its keys is skipped, the others still run
    calls.clear()
    res = fb.prewarm(paths, datetime(2026, 11, 30, 3, 20, tzinfo=fb.NY), runner=runner, cfg=cfg,
                     env={k: v for k, v in env.items() if k != stock[0].key_env})
    assert "not set" in res[0]["result"] and len(calls) == len(stock) - 1


def test_prewarm_launchd_agent_is_installed_and_inside_the_window():
    import plistlib

    p = plistlib.loads((REPO / "ops/launchd/com.alphabot.fallback.prewarm.plist").read_bytes())
    assert p["ProgramArguments"][-1] == "prewarm" and "--execute" not in p["ProgramArguments"]
    cal = p["StartCalendarInterval"]
    # 00:20 PT Mon-Fri, and 22:05 PT Sun-Thu (= 01:05 ET of the next weekday: the Mac is often asleep after midnight)
    assert {c["Weekday"] for c in cal if c["Hour"] == 0} == {1, 2, 3, 4, 5}
    assert {c["Weekday"] for c in cal if c["Hour"] == 22} == {0, 1, 2, 3, 4}
    from alpha_bot.ops.cloud_dispatch import PREWARM_WINDOW
    la = ZoneInfo("America/Los_Angeles")
    for d in (date(2026, 7, 1), date(2026, 12, 1)):                       # EDT and EST
        for c in cal:
            et = datetime.combine(d, time(c["Hour"], c["Minute"]), la).astimezone(fb.NY).time()
            assert PREWARM_WINDOW[0] <= et < PREWARM_WINDOW[1]
    assert "prewarm" in fb.COMMANDS and "prewarm" in fb.SELF_UPDATE
