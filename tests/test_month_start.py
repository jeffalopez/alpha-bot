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

from alpha_bot.execution.live import missed_rebalance
from alpha_bot.execution.safeguards import (
    SafeguardConfig,
    drifted_turnover_history,
    target_turnover_history,
    turnover_limit,
)
from alpha_bot.execution.slots import load_slots
from alpha_bot.ops import fallback as fb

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
    for rb in ("daily", "custom dates"):        # banded / daily schedules re-derive their dates: never a catch-up
        assert not missed_rebalance(lt, pd.Timestamp("2026-11-30"), rb)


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
