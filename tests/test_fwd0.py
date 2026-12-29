"""FWD-0 (research/results/evidence_map_2026-11.md): real-fund buy-and-hold forward benchmarks and the
leveraged-ETF financing-gap tracker in the virtual runner, plus their weekly-digest section. All offline."""
from __future__ import annotations

import json
from dataclasses import replace
from datetime import date
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import yaml

from alpha_bot.execution import virtual
from alpha_bot.execution.fake import FakeData, weekday_sessions
from alpha_bot.execution.live import Decision, LiveConfig
from alpha_bot.execution.slots import (
    DEFAULT_CONFIG,
    NEXT_SESSION,
    FinancingGapConfig,
    SlotConfigError,
    VirtualConfig,
    VirtualSpec,
    load_slots,
    parse_slots,
)
from alpha_bot.execution.virtual import (
    FIXED_WEIGHTS,
    FixedWeightsAdapter,
    financing_gap,
    leaderboard_rows,
    make_adapter,
    new_ledger,
    render_leaderboard,
    resolve_start,
    run_all,
    update_ledger,
)
from alpha_bot.monitor.combined import run_combined

DAYS = weekday_sessions(date(2026, 7, 1), date(2027, 1, 29))
CAL = pd.DatetimeIndex(DAYS)


def _bars(closes: pd.Series, opens: pd.Series | None = None) -> pd.DataFrame:
    o = closes if opens is None else opens
    return pd.DataFrame({"open": o, "high": np.maximum(o, closes), "low": np.minimum(o, closes), "close": closes,
                         "volume": 1e6})


def _flat(symbols, end: date, level: float = 100.0) -> dict[str, pd.DataFrame]:
    idx = pd.DatetimeIndex([d for d in DAYS if d <= end])
    return {s: _bars(pd.Series(level, index=idx)) for s in symbols}


def _spec(weights, rebalance="never", start=None, name="f") -> VirtualSpec:
    return VirtualSpec(name=name, strategy=FIXED_WEIGHTS, params={"weights": weights, "rebalance": rebalance},
                       symbols=sorted(weights), lookback=30, start=start)


def _vcfg(*specs, start=date(2026, 10, 30), gap=None) -> VirtualConfig:
    return VirtualConfig(start=start, strategies={s.name: s for s in specs}, slippage_bps=5.0, financing_gap=gap)


# ====================================================================== fixed weights
@pytest.mark.parametrize("params, msg", [
    ({"weights": {}}, "non-empty"),
    ({"weights": {"A": 0.7, "B": 0.7}}, "sum to"),
    ({"weights": {"A": -0.1}}, "no shorts"),
    ({"weights": {"A": float("nan")}}, "in \\(0, 1\\]"),
    ({"weights": {"Z": 1.0}}, "not in the list"),
    ({"weights": {"A": 1.0}, "rebalance": "daily"}, "never or monthly"),
    ({"weights": {"A": 1.0}, "lever": 2}, "unknown params"),
])
def test_fixed_weights_rejects_bad_params(params, msg):
    with pytest.raises(ValueError, match=msg):
        FixedWeightsAdapter(params, ["A", "B"])


def test_buy_and_hold_trades_once_and_drifts():
    start, end = date(2026, 11, 2), date(2026, 12, 4)
    bars = _flat(["SPY", "NTSX"], end)
    idx = bars["NTSX"].index
    bars["NTSX"] = _bars(pd.Series(np.linspace(100, 120, len(idx)), index=idx))
    spec = _spec({"NTSX": 1.0})
    led, res = update_ledger(spec, new_ledger(spec, _vcfg(spec), start), FakeData(bars), CAL, end)
    assert [(d["decision_date"], d["fill_date"], d["reason"]) for d in led["decisions"]] == [
        ("2026-11-02", "2026-11-03", "bootstrap")]                       # never rebalanced, even at month-end
    eq = res["equity"]["equity"]
    assert eq.index[0] == pd.Timestamp(start) and eq.iloc[0] == pytest.approx(100_000)
    assert res["metrics"]["return"] > 0 and res["metrics"]["spy_return"] == pytest.approx(0.0)


def test_fifty_fifty_mix_resets_at_each_month_end():
    start, end = date(2026, 11, 2), date(2027, 1, 6)
    spec = _spec({"SSO": 0.5, "IEF": 0.5}, rebalance="monthly")
    led, _ = update_ledger(spec, new_ledger(spec, _vcfg(spec), start), FakeData(_flat(["SPY", "SSO", "IEF"], end)),
                           CAL, end)
    assert [(d["decision_date"], d["reason"]) for d in led["decisions"]] == [
        ("2026-11-02", "bootstrap"), ("2026-11-30", "rebalance_day"), ("2026-12-31", "rebalance_day")]
    assert all(d["weights"] == {"SSO": 0.5, "IEF": 0.5} for d in led["decisions"])


def test_make_adapter_falls_back_to_registered_strategies():
    spec = VirtualSpec(name="b", strategy="buy_and_hold", params={}, symbols=["SPY"])
    assert make_adapter(spec, LiveConfig(strategy="buy_and_hold")).kind == "bar"


# ====================================================================== start: next_session
def test_next_session_start_is_forward_only():
    assert resolve_start(None, date(2026, 10, 30), CAL, date(2026, 11, 6)) == date(2026, 10, 30)
    assert resolve_start(date(2026, 11, 3), date(2026, 10, 30), CAL, date(2026, 11, 6)) == date(2026, 11, 3)
    # created on a run whose last completed session is Fri 10-30 → first decision close Mon 11-02
    assert resolve_start(NEXT_SESSION, date(2026, 10, 30), CAL, date(2026, 10, 30)) == date(2026, 11, 2)
    with pytest.raises(RuntimeError):
        resolve_start(NEXT_SESSION, date(2026, 10, 30), CAL[CAL <= pd.Timestamp("2026-11-06")], date(2026, 11, 6))


def test_corrupt_ledger_errors_only_that_entry_and_is_never_overwritten(tmp_path):
    """Chaos-drill follow-up (2): a corrupt virtual ledger is a typed StateUnreadable for that entry only; the
    other entries still run and the bad file stays byte-identical (restore stays manual)."""
    a, b = _spec({"GDE": 1.0}, name="fwd0_a"), _spec({"GDE": 1.0}, name="fwd0_b")
    vcfg = _vcfg(a, b)
    first, second = date(2026, 11, 4), date(2026, 11, 9)
    data = FakeData(_flat(["SPY", "GDE"], second))
    run_all(vcfg, tmp_path, data, CAL, first, log=lambda _m: None)
    bad_p = tmp_path / "state/virtual/fwd0_a.json"
    bad_p.write_text('{"version": 1, "trunc')
    res = run_all(vcfg, tmp_path, data, CAL, second, log=lambda _m: None)
    assert "StateUnreadable" in res["fwd0_a"]["error"] and bad_p.read_text() == '{"version": 1, "trunc'
    assert "error" not in res["fwd0_b"] and res["fwd0_b"]["through"] == str(second)


def test_run_all_new_entry_simulates_nothing_before_it_existed(tmp_path):
    spec = _spec({"GDE": 1.0}, start=NEXT_SESSION, name="fwd0_gde")
    vcfg = _vcfg(spec)
    first, second = date(2026, 11, 4), date(2026, 11, 9)
    data = FakeData(_flat(["SPY", "GDE"], second))
    r1 = run_all(vcfg, tmp_path, data, CAL, first, log=lambda _m: None)["fwd0_gde"]
    assert "error" not in r1, r1.get("traceback")
    assert r1["start"] == "2026-11-05" and r1["trades"] == 0 and r1["kind"] == "benchmark"
    led = json.loads((tmp_path / "state/virtual/fwd0_gde.json").read_text())
    assert led["start"] == "2026-11-05"
    r2 = run_all(vcfg, tmp_path, data, CAL, second, log=lambda _m: None)["fwd0_gde"]
    assert r2["start"] == "2026-11-05"                                     # fixed once the ledger exists
    led = json.loads((tmp_path / "state/virtual/fwd0_gde.json").read_text())
    assert [d["decision_date"] for d in led["decisions"]] == ["2026-11-05"]
    lb = json.loads((tmp_path / "reports/virtual/leaderboard.json").read_text())
    assert lb["rows"][0]["kind"] == "benchmark"
    assert "Real-fund forward benchmarks" in (tmp_path / "reports/virtual/leaderboard.md").read_text()


def test_leaderboard_md_separates_benchmarks():
    res = {"s": {"strategy": "x", "kind": "strategy", "metrics": {"return": 0.01}},
           "b": {"strategy": FIXED_WEIGHTS, "kind": "benchmark", "metrics": {"return": 0.05}}}
    md = render_leaderboard(leaderboard_rows(res), {})
    head, tail = md.split("Real-fund forward benchmarks")
    assert "| s |" in head and "| b |" in tail and "| b |" not in head


# ====================================================================== financing gap
def _levered_world(end: date, extra_drag: float = 0.0):
    """SPY random walk, BIL +4%/yr, UPRO = exact 3x daily reset − fee − `extra_drag`/yr (calendar days)."""
    idx = pd.DatetimeIndex([d for d in DAYS if d <= end])
    rng = np.random.default_rng(1)
    r = pd.Series(rng.normal(0, 0.01, len(idx)), index=idx)
    r.iloc[0] = 0.0
    days = idx.to_series().diff().dt.days.fillna(0).to_numpy()
    rc = 0.04 * days / 365
    spy = 100 * (1 + r).cumprod()
    bil = 90 * pd.Series(1 + rc, index=idx).cumprod()
    ru = 3 * r - 2 * rc - (0.0091 + extra_drag) * days / 365
    upro = 50 * (1 + ru).cumprod()
    return {"SPY": _bars(spy), "BIL": _bars(bil), "UPRO": _bars(upro)}


def test_financing_gap_is_zero_for_a_fund_exactly_on_the_model_and_measures_extra_drag():
    start, end = date(2026, 11, 2), date(2027, 1, 29)
    fg = FinancingGapConfig(funds=["UPRO"], cash_symbol="BIL", start=NEXT_SESSION)
    exact = financing_gap(fg, start, FakeData(_levered_world(end)), end)
    u = exact["funds"]["UPRO"]
    assert u["multiple"] == 3 and u["underlying"] == "SPY" and u["days"] > 50
    assert u["gap_per_year"] == pytest.approx(0.0, abs=1e-10)
    d = exact["daily"]
    assert d["session"].min() > pd.Timestamp(start) and d["session"].max() == pd.Timestamp(end)  # forward only
    drag = financing_gap(fg, start, FakeData(_levered_world(end, extra_drag=0.02)), end)["funds"]["UPRO"]
    assert drag["gap_per_year"] == pytest.approx(-0.02, rel=1e-3)
    assert drag["implied_spread"] == pytest.approx(0.01, rel=1e-3)         # 2%/yr drag on 2x borrowed
    assert drag["spread_drift"] == pytest.approx(0.01 - 0.005, rel=1e-2)


def test_financing_gap_waits_and_rejects_unknown_funds():
    end = date(2026, 11, 13)
    w = _levered_world(end)
    w["UPRO"] = w["UPRO"].drop(pd.Timestamp(end))
    fg = FinancingGapConfig(funds=["UPRO"], cash_symbol="BIL")
    g = financing_gap(fg, date(2026, 11, 2), FakeData(w), end)
    assert g["waiting"] == {"session": str(end), "missing": ["UPRO"]}
    assert financing_gap(fg, end, FakeData(w), end)["funds"]["UPRO"]["days"] == 0     # starts later: nothing
    with pytest.raises(ValueError, match="FUNDS"):
        financing_gap(FinancingGapConfig(funds=["SSO"]), date(2026, 11, 2), FakeData(w), end)


def test_run_all_writes_financing_gap_and_is_idempotent(tmp_path):
    first, second = date(2026, 11, 4), date(2026, 11, 20)
    fg = FinancingGapConfig(funds=["UPRO"], cash_symbol="BIL", start=NEXT_SESSION)
    spec = _spec({"SPY": 1.0}, name="t")
    data = FakeData(_levered_world(second))
    run_all(_vcfg(spec, gap=fg), tmp_path, data, CAL, first, log=lambda _m: None)
    st = json.loads((tmp_path / "state/virtual/financing_gap.json").read_text())
    assert st["start"] == "2026-11-05"
    run_all(_vcfg(spec, gap=fg), tmp_path, data, CAL, second, log=lambda _m: None)
    gdir = tmp_path / "reports/virtual/financing_gap"
    daily = pd.read_csv(gdir / "daily.csv", parse_dates=["session"])
    assert daily["session"].min() > pd.Timestamp("2026-11-05") and set(daily["fund"]) == {"UPRO"}
    assert "UPRO" in (gdir / "latest.md").read_text()
    lb = json.loads((tmp_path / "reports/virtual/leaderboard.json").read_text())
    assert lb["financing_gap"]["funds"]["UPRO"]["days"] == len(daily)
    n = len(data.calls)
    run_all(_vcfg(spec, gap=fg), tmp_path, data, CAL, second, log=lambda _m: None)
    assert len(data.calls) == n                                           # nothing refetched


def test_config_parses_per_entry_start_and_financing_gap():
    base = yaml.safe_load(DEFAULT_CONFIG.read_text())
    base["virtual"] = {
        "start": "2026-10-30",
        "strategies": {"a": {"strategy": FIXED_WEIGHTS, "symbols": ["X"], "start": "next_session",
                             "params": {"weights": {"X": 1.0}}},
                       "b": {"strategy": FIXED_WEIGHTS, "symbols": ["X"], "start": "2026-11-03",
                             "params": {"weights": {"X": 1.0}}}},
        "financing_gap": {"funds": ["UPRO"]}}
    v = parse_slots(base).virtual
    assert v.strategies["a"].start == NEXT_SESSION and v.strategies["b"].start == date(2026, 11, 3)
    assert v.financing_gap == FinancingGapConfig(funds=["UPRO"], cash_symbol="BIL", start=NEXT_SESSION)
    base["virtual"]["strategies"]["a"]["start"] = "soon"
    with pytest.raises(SlotConfigError, match="bad date"):
        parse_slots(base)


# ====================================================================== weekly digest
def test_weekly_digest_shows_fwd0_apart_from_the_rankings(tmp_path):
    cfg = load_slots()
    vdir = tmp_path / "reports" / "virtual"
    vdir.mkdir(parents=True)
    rows = [{"name": "core_portfolio", "kind": "strategy", "start": "2026-10-30", "days": 5, "return": 0.01,
             "spy_return": 0.02, "excess_vs_spy": -0.01, "max_drawdown": -0.01},
            {"name": "fwd0_gde", "kind": "benchmark", "start": "2026-11-02", "days": 4, "return": 0.09,
             "spy_return": 0.02, "excess_vs_spy": 0.07, "max_drawdown": -0.02}]
    gap = {"start": "2026-11-02", "assumed_spread": 0.005,
           "funds": {"UPRO": {"underlying": "SPY", "multiple": 3, "days": 4, "cum_gap": -0.001,
                              "gap_per_year": -0.06, "implied_spread": 0.03}}}
    (vdir / "leaderboard.json").write_text(json.dumps({"through": "2026-11-05", "start": "2026-10-30", "rows": rows,
                                                       "skipped": {}, "financing_gap": gap}))
    out = run_combined(tmp_path, cfg, date(2026, 11, 6), weekly="force", write=False)
    assert [r["name"] for r in out["health"]["leaderboard"]] == ["core_portfolio"]   # funds aren't ranked
    text = out["weekly"]
    assert "Real funds we're watching (FWD-0" in text and "| `fwd0_gde` | 2026-11-02 |" in text
    assert "| UPRO (3× SPY) | 4 |" in text and "+3.00%" in text
    head = text.split("Real funds we're watching")[0]
    assert "fwd0_gde" not in head


# ================================================================ the daily ledger update (mutation run 2026-12-29)
def test_a_virtual_book_that_catches_up_decides_exactly_as_day_by_day(monkeypatch):
    # bugs: on a multi-day catch-up the strategy is handed bars after its decision day (look-ahead), or a longer
    # history than the daily run gives it (a moving start changes path-dependent weights)
    seen = []

    class Spy:
        default_band = 0.01

        def lookback(self):
            return 30

        def decide(self, bars, symbols, t, calendar, benchmark):
            seen.append((t, bars["A"].index[0], bars["A"].index[-1], len(bars["A"])))
            return Decision(t, True, t, {"A": 0.5}, pd.Series(dtype=float), "daily")

    monkeypatch.setattr(virtual, "make_adapter", lambda spec, cfg: Spy())
    spec, days = _spec({"A": 0.5}), [date(2026, 11, d) for d in (2, 3, 4, 5, 6)]
    data = FakeData(_flat(["SPY", "A"], days[-1]))
    led = new_ledger(spec, _vcfg(spec), days[0])
    for d in days:
        led, _ = update_ledger(spec, led, data, CAL, d)
    daily, seen[:] = list(seen), []
    update_ledger(spec, new_ledger(spec, _vcfg(spec), days[0]), data, CAL, days[-1])
    assert seen == daily and [(t, n) for t, _, last, n in seen if last == t] == [(pd.Timestamp(d), 30) for d in days]


def test_a_virtual_books_curve_includes_the_trade_filled_on_its_last_day():
    # bug: today's fill shows up a day late, so every published last row is stale and is restated the next day
    spec, d0, d1 = _spec({"A": 1.0}), date(2026, 11, 2), date(2026, 11, 3)
    bars = _flat(["SPY", "A"], d1)
    bars["A"].loc[pd.Timestamp(d1), ["high", "close"]] = 110.0
    _, res = update_ledger(spec, new_ledger(spec, _vcfg(spec), d0), FakeData(bars), CAL, d1)
    assert res["equity"]["equity"].iloc[-1] > 109_000 and len(res["fills"]) == 1


def test_a_signal_only_input_is_never_traded_by_a_virtual_book(monkeypatch):
    # bug: a strategy that returns a weight for its VIX input "buys" the index
    strat = SimpleNamespace(default_band=0.01, lookback=lambda: 30, decide=lambda bars, symbols, t, *a: Decision(
        t, True, t, {"A": 0.5, "VIX": 0.3}, pd.Series(dtype=float), "daily"))
    monkeypatch.setattr(virtual, "make_adapter", lambda spec, cfg: strat)
    spec, d = replace(_spec({"A": 0.5}), inputs=["VIX"]), date(2026, 11, 2)
    bars = _flat(["SPY", "A", "VIX"], d)
    vix = bars.pop("VIX")
    led, _ = update_ledger(spec, new_ledger(spec, _vcfg(spec), d), FakeData(bars), CAL, d, lambda *a: vix)
    assert led["last_target"]["weights"] == {"A": 0.5}
