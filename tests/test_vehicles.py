"""Execution vehicles: SIGNAL → TRADED symbol map (execution/vehicles.py).

The strategy computes on SPY/BIL; orders, positions, reconciliation, data checks, collar and reports use IVV/SGOV
at their own prices. Without a map the engine is byte-identical to the pre-vehicle code (golden fixture)."""
from __future__ import annotations

import json
import re
from datetime import date
from types import SimpleNamespace

import pandas as pd
import pytest
from vehicle_scenario import GOLDEN, SESSIONS, Desk, assets, run_scenario, world

from alpha_bot.execution.base import AssetInfo
from alpha_bot.execution.fake import FakeBroker
from alpha_bot.execution.live import build_parser, config_from_args
from alpha_bot.execution.orders_policy import OrderPolicy
from alpha_bot.execution.rebalance import RebalanceConfig
from alpha_bot.execution.shadow import simulate_equity
from alpha_bot.execution.slots import SlotConfigError, load_slots, parse_slots
from alpha_bot.execution.vehicles import (
    VehicleConfigError,
    format_preview,
    map_weights,
    parse_vehicles,
    resolve,
)

MAP = {"SPY": "IVV", "BIL": "SGOV"}
C2 = OrderPolicy("collar", 0.02)
D = [date(2026, 10, 27), date(2026, 10, 28), date(2026, 10, 29), date(2026, 10, 30), date(2026, 11, 2),
     date(2026, 11, 3), date(2026, 11, 4)]


def _prior_close(bars, sym, d):
    return float(bars[sym]["close"].loc[:pd.Timestamp(max(x for x in SESSIONS if x < d))].iloc[-1])


@pytest.fixture(autouse=True)
def _no_ci_run_id(monkeypatch):
    """Reports record GITHUB_RUN_ID; on Actions it is set, the golden was made without it."""
    monkeypatch.delenv("GITHUB_RUN_ID", raising=False)


# ====================================================================== byte-identical without a map
_NUM = re.compile(r"-?\d+\.\d+(?:[eE][-+]?\d+)?")


def _sig(x):
    """Platform-robust form of the golden (made on macOS; CI runs Linux, whose libm differs in the last ULPs, and a
    last-ULP difference can flip a printed digit). Floats → 6 significant digits; decimal numbers embedded in strings
    (Markdown, notes) → 4 significant digits. Every key, order, symbol, side, integer quantity and status must still
    match exactly; a real behaviour change moves numbers far more than this."""
    if isinstance(x, float):
        return float(f"{x:.6g}")
    if isinstance(x, str):
        return _NUM.sub(lambda m: f"{float(m.group()):.4g}", x)
    if isinstance(x, dict):
        return {k: _sig(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_sig(v) for v in x]
    return x


def test_no_map_is_byte_identical_to_the_pre_vehicle_engine(tmp_path):
    golden = _sig(json.loads(GOLDEN.read_text()))
    assert _sig(run_scenario(tmp_path / "a")) == golden
    assert _sig(run_scenario(tmp_path / "b", vehicles={})) == golden


def test_no_map_adds_no_broker_call_report_or_state_key(tmp_path):
    desk = Desk(world(), tmp_path)
    calls = []
    orig = desk.broker.get_assets
    desk.broker.get_assets = lambda syms: calls.append(list(syms)) or orig(syms)
    rep = desk.run(D[0])
    assert len(calls) == 1                                   # only the engine's own step-5 look-up
    assert "vehicles" not in rep and all("signal_symbol" not in o for o in rep["orders"])
    st = desk.state()
    assert "vehicles" not in st and all("signal_weights" not in d for d in st["decisions"])


def test_paper_slots_keep_no_map():
    """Paper continuity: the map applies at go-live only (execution_vehicles_2026-11.md §Summary 1)."""
    assert all(s.vehicles == {} for s in load_slots().slots.values())


# ====================================================================== static validation
def test_parse_vehicles_accepts_a_clean_map_and_normalizes_case():
    assert parse_vehicles(None) == {} and parse_vehicles({}) == {}
    assert parse_vehicles({"spy": "ivv", "BIL": " SGOV"}, symbols=["SPY", "BIL"]) == MAP


@pytest.mark.parametrize("bad, msg", [
    (["SPY"], "mapping"), ({"SPY": "SPY"}, "itself"), ({"SPY": "IVV", "VOO": "IVV"}, "one-to-one"),
    ({"SPY": "IVV", "IVV": "VOO"}, "chains"), ({"SPY": 3}, "ticker"), ({"SPY": "not a ticker"}, "bad ticker"),
    ({"QQQ": "QQQM"}, "not in the slot's symbols"), ({"SPY": "BIL"}, "also signal symbols"),
])
def test_parse_vehicles_rejects_unsafe_maps(bad, msg):
    with pytest.raises(VehicleConfigError, match=msg):
        parse_vehicles(bad, symbols=["SPY", "BIL"])


def test_vehicle_also_a_signal_symbol_is_rejected():
    with pytest.raises(VehicleConfigError, match="also signal symbols"):
        parse_vehicles({"SPY": "IVV"}, symbols=["SPY", "IVV"])


def _doc(**slot):
    return {"version": 1, "slots": {"slot1": {"role": "champion", "strategy": "x", "key_env": "K", "secret_env": "S",
                                              **slot}}}


def test_slot_file_parses_vehicles_and_rejects_bad_ones():
    s = parse_slots(_doc(symbols=["SPY", "BIL"], vehicles={"SPY": "IVV", "BIL": "SGOV"})).slot("slot1")
    assert s.vehicles == MAP
    assert parse_slots(_doc()).slot("slot1").vehicles == {}
    with pytest.raises(SlotConfigError, match="itself"):
        parse_slots(_doc(vehicles={"SPY": "SPY"}))


# ====================================================================== run-time resolution
def test_resolve_active_fallback_kept_and_transitions():
    a = assets()
    r = resolve(MAP, None, {}, a)
    assert r.active == MAP and not r.fallbacks and not r.transitions
    nf = assets(IVV=AssetInfo("IVV", True, False, "IVV ETF"))
    r = resolve(MAP, None, {}, nf)                                         # IVV not fractionable, not held
    assert r.active == {"BIL": "SGOV"} and r.fallbacks[0]["signal"] == "SPY" and "fractionable" in \
        r.fallbacks[0]["reason"]
    r = resolve(MAP, MAP, {"IVV": 10.0}, nf)                               # held → kept, no rotation
    assert r.active == MAP and r.kept and not r.transitions
    missing = {k: v for k, v in assets().items() if k != "SGOV"}
    assert resolve(MAP, None, {}, missing).fallbacks[0]["reason"] == "SGOV unknown on the broker"
    # map added while holding the signal symbols; map removed while holding the vehicles; both held
    r = resolve(MAP, None, {"SPY": 5.0, "BIL": 3.0}, a)
    assert {(t["held"], t["replacement"]) for t in r.transitions} == {("SPY", "IVV"), ("BIL", "SGOV")}
    r = resolve({}, MAP, {"IVV": 5.0, "SGOV": 3.0}, a)
    assert {(t["held"], t["replacement"]) for t in r.transitions} == {("IVV", "SPY"), ("SGOV", "BIL")}
    r = resolve(MAP, MAP, {"SPY": 1.0, "IVV": 5.0}, a)
    assert [(t["held"], t["replacement"]) for t in r.transitions] == [("SPY", "IVV")]
    assert map_weights({"SPY": 0.6, "BIL": 0.38, "AAA": 0.01}, MAP) == {"IVV": 0.6, "SGOV": 0.38, "AAA": 0.01}


# ====================================================================== the engine with a map
def test_mapped_run_orders_the_vehicle_at_its_own_price_and_reconciles(tmp_path):
    bars = world()
    desk = Desk(bars, tmp_path, order_policy=C2, vehicles=MAP)
    rep = desk.run(D[0])
    assert rep["status"] == "ok", rep["checks"]
    assert {o["symbol"] for o in rep["orders"]} == {"IVV", "SGOV"}
    assert {o["signal_symbol"] for o in rep["orders"]} == {"SPY", "BIL"}
    assert set(rep["vehicles"]["signal_weights"]) == {"SPY", "BIL"}             # the strategy saw SPY/BIL
    for o in rep["orders"]:
        pc = _prior_close(bars, o["symbol"], D[0])
        assert o["est_price"] == pytest.approx(pc)                                 # sized at the vehicle's close
        assert o["limit_price"] == pytest.approx(round(pc * 1.02, 2), abs=0.011)   # collar on the vehicle
    assert all(s.symbol in ("IVV", "SGOV") for s in desk.broker.submitted)
    md = (tmp_path / "reports" / f"{D[0]}.md").read_text()
    assert "Execution vehicles" in md and "| SPY | IVV |" in md
    desk.trade(D[0])
    for d in D[1:]:
        rep = desk.run(d)
        assert rep["status"] == "ok", rep["checks"]
        assert any(c["name"] == "reconciliation" and c["ok"] for c in rep["checks"])
        desk.trade(d)
    assert set(desk.broker.qty) == {"IVV", "SGOV"}
    st = desk.state()
    assert st["vehicles"] == MAP
    assert all(set(x["weights"]) <= {"IVV", "SGOV"} and set(x["signal_weights"]) <= {"SPY", "BIL"}
               for x in st["decisions"])
    perf = rep["performance"]
    assert "error" not in perf and perf["tracking"]["days"] >= 4
    assert abs(perf["tracking"]["cumulative_gap"]) < 0.005                     # shadow sim trades IVV/SGOV too
    assert set(rep["positions"]) == {"IVV", "SGOV"}
    assert rep["positions"]["IVV"]["price"] == pytest.approx(_prior_close(bars, "IVV", D[-1]))


def test_vehicle_price_sanity_freezes_the_traded_symbol(tmp_path):
    bars = world()
    i = bars["IVV"].index.get_loc(pd.Timestamp(date(2026, 10, 26)))
    bars["IVV"].iloc[i, bars["IVV"].columns.get_loc("close")] *= 1.6              # implausible IVV move
    rep = Desk(bars, tmp_path, vehicles=MAP).run(D[0], execute=False)
    frozen = {c["symbol"] for c in rep["checks"] if c["action"] == "freeze"}
    assert "IVV" in frozen and "SPY" not in frozen
    assert "IVV" not in {o["symbol"] for o in rep["orders"]}


def test_bad_signal_data_freezes_its_vehicle(tmp_path):
    bars = world()
    bars["BIL"] = bars["BIL"].loc[:pd.Timestamp(date(2026, 10, 22))]               # stale signal bars
    rep = Desk(bars, tmp_path, vehicles=MAP).run(D[0], execute=False)
    assert any(c["name"] == "vehicle_signal_frozen" and c["symbol"] == "SGOV" for c in rep["checks"])
    assert "SGOV" not in {o["symbol"] for o in rep["orders"]}


def test_unusable_vehicle_falls_back_to_the_signal_symbol_with_an_alert(tmp_path):
    broker = FakeBroker(cash=100_000.0, assets=assets(IVV=AssetInfo("IVV", False, True, "IVV ETF")))
    rep = Desk(world(), tmp_path, vehicles=MAP, broker=broker).run(D[0])
    assert rep["status"] == "ok"
    assert {o["symbol"] for o in rep["orders"]} == {"SPY", "SGOV"}
    assert rep["vehicles"]["fallbacks"][0]["reason"] == "IVV not tradable"
    assert any("not usable" in a for a in rep["alerts"])                            # engine alert = LOG tier


def test_held_vehicle_that_fails_its_check_is_kept_not_rotated(tmp_path):
    desk = Desk(world(), tmp_path, vehicles=MAP)
    desk.run(D[0])
    desk.trade(D[0])
    desk.broker.assets["IVV"] = AssetInfo("IVV", True, False, "IVV ETF")
    rep = desk.run(D[1])
    assert rep["status"] == "ok" and rep["vehicles"]["kept"] and not rep["vehicles"]["transitions"]
    assert not any(o["symbol"] == "SPY" for o in rep["orders"])
    assert any("kept" in a for a in rep["alerts"])


@pytest.mark.parametrize("light", [False, True])
def test_map_added_while_holding_the_signal_symbols_rotates_without_borrowing(tmp_path, light):
    """Transition at max_margin_multiplier = 1 on a non-rebalance day: one rotation (sells first), buys clipped to
    cash, the repair run buys the rest; never negative cash, never a turnover abort."""
    broker = FakeBroker(cash=100_000.0, assets=assets(), margin_multiplier=1)
    desk = Desk(world(), tmp_path, order_policy=C2, broker=broker, light_off_rebalance=light)
    for d in D[:2]:                                              # bootstrap + repair without a map
        assert desk.run(d)["status"] == "ok"
        desk.trade(d)
    assert set(desk.broker.qty) == {"SPY", "BIL"}
    rep = desk.run(D[2], vehicles=MAP)                           # Oct 29: not a rebalance day
    assert rep["status"] == "ok", rep["checks"]
    assert rep["trade_reason"] == "vehicle_transition"
    sides = [(o["symbol"], o["side"]) for o in rep["orders"]]
    assert {s for s, side in sides if side == "sell"} == {"SPY", "BIL"}
    assert {s for s, side in sides if side == "buy"} <= {"IVV", "SGOV"}
    assert max(i for i, (_, x) in enumerate(sides) if x == "sell") < min(i for i, (_, x) in enumerate(sides)
                                                                        if x == "buy")
    assert rep["vehicles"]["transition_turnover"] > 1.9 and rep["plan"]["turnover"] <= rep["plan"]["turnover_limit"]
    assert rep.get("bp_clipped")                                 # sell proceeds aren't buying power yet
    desk.trade(D[2])
    assert desk.broker.cash >= 0 and "SPY" not in desk.broker.qty
    rep = desk.run(D[3], vehicles=MAP)
    assert rep["status"] == "ok" and rep["trade_reason"] == "repair", rep["checks"]
    assert not rep["vehicles"]["transitions"]
    desk.trade(D[3])
    assert set(desk.broker.qty) == {"IVV", "SGOV"} and desk.broker.cash >= 0
    w = desk.broker.qty["IVV"] * desk.px(D[3], "close")["IVV"] / desk.broker.equity()
    assert w == pytest.approx(0.50, abs=0.01)             # Sep 30 decision (odd month): SPY leg 0.50


def test_map_removed_rotates_back_and_clears_the_state(tmp_path):
    desk = Desk(world(), tmp_path, vehicles=MAP)
    for d in D[:2]:
        desk.run(d)
        desk.trade(d)
    assert set(desk.broker.qty) == {"IVV", "SGOV"}
    rep = desk.run(D[2], vehicles={})
    assert rep["trade_reason"] == "vehicle_transition" and rep["status"] == "ok", rep["checks"]
    assert {(t["held"], t["replacement"]) for t in rep["vehicles"]["transitions"]} == {("IVV", "SPY"),
                                                                                      ("SGOV", "BIL")}
    assert desk.state()["vehicles"] == MAP                       # remembered until the old vehicles are sold
    desk.trade(D[2])
    assert set(desk.broker.qty) == {"SPY", "BIL"}
    rep = desk.run(D[3], vehicles={})
    assert rep["status"] == "ok" and not rep["vehicles"]["transitions"]
    assert "vehicles" not in desk.state()
    desk.trade(D[3])
    rep = desk.run(D[4], vehicles={})                            # back to the plain engine: no vehicles key
    assert "vehicles" not in rep


def test_both_symbols_held_sells_the_old_one_and_trades_the_vehicle_to_target(tmp_path):
    bars = world()
    desk = Desk(bars, tmp_path, broker=FakeBroker(cash=40_000.0, positions={"SPY": 60.0, "IVV": 40.0},
                                                  prices={"SPY": 500.0, "IVV": 503.0}, assets=assets()),
                vehicles=MAP)
    rep = desk.run(D[2])
    assert rep["status"] == "ok", rep["checks"]
    by = {(o["symbol"], o["side"]) for o in rep["orders"]}
    assert ("SPY", "sell") in by and ("IVV", "sell") not in by
    assert sum(o["qty"] for o in rep["orders"] if o["symbol"] == "SPY") == pytest.approx(60.0)
    desk.trade(D[2])
    assert "SPY" not in desk.broker.qty and desk.broker.cash >= 0


def test_kill_switch_flatten_sells_the_vehicles(tmp_path, monkeypatch):
    desk = Desk(world(), tmp_path, vehicles=MAP)
    desk.run(D[0])
    desk.trade(D[0])
    monkeypatch.setenv("ALPHA_BOT_KILL_SWITCH", "flatten")
    rep = desk.run(D[1])
    assert rep["trade_reason"] == "kill_switch_flatten"
    assert {(o["symbol"], o["side"]) for o in rep["orders"]} == {("IVV", "sell"), ("SGOV", "sell")}


# ====================================================================== shadow simulator
def test_shadow_simulator_maps_signal_decisions_like_the_engine_logs_them():
    bars = world()
    sess = pd.DatetimeIndex([pd.Timestamp(d) for d in D])
    start = {"session": str(D[0]), "cash": 100_000.0, "positions_value": {}}
    sig = [{"fill_date": str(D[1]), "weights": {"SPY": 0.6, "BIL": 0.38}, "trade": True}]
    traded = [{"fill_date": str(D[1]), "weights": {"IVV": 0.6, "SGOV": 0.38}, "trade": True, "vehicles": MAP}]
    rc = RebalanceConfig()
    a = simulate_equity(start, sig, bars, sess, rc, vehicles=MAP)
    b = simulate_equity(start, traded, bars, sess, rc)
    c = simulate_equity(start, traded, bars, sess, rc, vehicles=MAP)          # already traded: not re-mapped
    plain = simulate_equity(start, sig, bars, sess, rc)
    pd.testing.assert_series_equal(a, b)
    pd.testing.assert_series_equal(b, c)
    assert not a.equals(plain)                                                 # IVV/SGOV prices, not SPY/BIL


# ====================================================================== CLI
def _args(*argv):
    return build_parser().parse_args(["--strategy", "test_vehicle_mix", "--symbols", "SPY,BIL", *argv])


def test_cli_vehicles_override_is_dry_run_only_and_validated():
    cfg = config_from_args(_args("--vehicles", json.dumps(MAP), "--vehicles-preview"))
    assert cfg.vehicles == MAP and not cfg.execute
    assert config_from_args(_args()).vehicles == {}
    with pytest.raises(SystemExit, match="dry-run"):
        config_from_args(_args("--vehicles", json.dumps(MAP), "--execute"))
    with pytest.raises(SystemExit, match="dry-run"):
        config_from_args(_args("--vehicles-preview", "--execute"))
    with pytest.raises(SystemExit, match="bad --vehicles"):
        config_from_args(_args("--vehicles", '{"SPY": "SPY"}'))


def test_cli_takes_the_slot_map_only_for_the_slot_strategy():
    slot = SimpleNamespace(name="slotx", strategy="test_vehicle_mix", vehicles=MAP, account=None,
                           off_rebalance="full", cost_log=False, policy=lambda: C2)
    assert config_from_args(_args(), slot).vehicles == MAP
    other = build_parser().parse_args(["--strategy", "buy_and_hold"])
    assert config_from_args(other, slot).vehicles == {}


def test_vehicles_preview_prints_the_mapped_plan(tmp_path):
    rep = Desk(world(), tmp_path, vehicles=MAP).run(D[0], execute=False)
    text = format_preview(rep)
    assert "SPY -> IVV" in text and "BIL -> SGOV" in text and "[signal SPY]" in text
    assert "no vehicle map" in format_preview(Desk(world(), tmp_path / "n").run(D[0], execute=False))


@pytest.mark.parametrize("m", [1, 4])
def test_mapped_buys_are_budgeted_at_the_vehicles_own_limits_within_cash(tmp_path, m):
    """Never borrow (H0/H1 budgeting) holds for the traded funds: Σ qty × limit of the vehicle buys fits the cash at
    any margin multiplier, with each limit collared around that fund's own prior close."""
    from alpha_bot.execution.live import BP_SAFETY

    bars = world()
    desk = Desk(bars, tmp_path, order_policy=C2, vehicles=MAP,
                broker=FakeBroker(cash=100_000.0, assets=assets(), margin_multiplier=m))
    rep = desk.run(D[0])
    assert rep["status"] == "ok", rep["checks"]
    buys = [o for o in desk.broker.submitted if o.side.value == "buy"]
    assert buys and {o.symbol for o in buys} <= {"IVV", "SGOV"}
    assert sum(o.qty * o.limit_price for o in buys) <= 100_000.0 * (1 - BP_SAFETY) + 1e-6
    for o in buys:
        assert o.limit_price == pytest.approx(_prior_close(bars, o.symbol, D[0]) * 1.02, abs=0.011)
    desk.trade(D[0])
    assert desk.broker.cash >= 0
