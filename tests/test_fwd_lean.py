"""FWD-LEAN (research/prereg/fwd_lean_2026-11.md): virtual `fwd_lean_sb3` = `sb3_superbot` with only `funds` changed.

No new code: the `funds` param of `CoreGrowth` (inherited by `SuperbotGrowth`) already selects the leveraged vehicles.
"""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
from test_round3 import ASSETS, panels

from alpha_bot.data.levered import FUNDS, fund_map, with_funds
from alpha_bot.execution.fake import FakeData, weekday_sessions
from alpha_bot.execution.slots import VirtualConfig, load_slots
from alpha_bot.execution.virtual import new_ledger, update_ledger
from alpha_bot.strategies.signal import check_no_lookahead
from alpha_bot.strategies.superbot import SuperbotGrowth

LEAN_FUNDS = {"SPY": ["UPRO", 3], "TLT": ["TMF", 3], "GLD": ["UGL", 2]}


def _research_panels(n=1400, seed=5):
    return with_funds(panels(n=n, seed=seed, assets=[*ASSETS, "SCV"]), FUNDS, "CASH")


def test_config_is_sb3_superbot_with_only_funds_changed():
    v = load_slots().virtual
    lean, sb3 = v.strategies["fwd_lean_sb3"], v.strategies["sb3_superbot"]
    assert lean.strategy == sb3.strategy == "superbot_growth"
    assert lean.params == {**sb3.params, "funds": LEAN_FUNDS} and "funds" not in sb3.params
    assert {k: val for k, val in fund_map().items() if k not in ("EFA", "IEF")} == LEAN_FUNDS   # default minus 2
    assert lean.symbols == [s for s in sb3.symbols if s not in ("EFO", "TYD")]
    assert (lean.lookback, lean.inputs, lean.max_missing) == (sb3.lookback, sb3.inputs, sb3.max_missing)
    assert lean.start == date(2026, 12, 31)                   # day 0 of the prereg clock (forward only)


def test_lean_equals_sb3_unless_efa_or_ief_is_levered_and_never_holds_efo_tyd():
    p = _research_panels()
    sb3 = SuperbotGrowth(gold_share=0.2, cash_symbol="CASH")
    lean = SuperbotGrowth(gold_share=0.2, cash_symbol="CASH", funds=LEAN_FUNDS)
    ws, wl = sb3.weights(p), lean.weights(p)
    assert (wl[["EFO", "TYD"]] == 0).all().all()
    same = (ws[["EFO", "TYD"]] == 0).all(axis=1)              # SB-3 levers neither EFA nor IEF on these rows
    assert same.any() and (~same).any()
    np.testing.assert_allclose(wl.loc[same].to_numpy(), ws.loc[same].to_numpy(), rtol=0, atol=1e-12)
    assert not np.allclose(wl.loc[~same].to_numpy(), ws.loc[~same].to_numpy())
    # long-only, no borrowing; leverage only inside the funds' multiples, gross cap respected
    assert (wl.to_numpy() >= -1e-12).all() and (wl.sum(axis=1) <= 1 + 1e-9).all()
    assert (lean.last["diag"]["gross"] <= 2.5 + 1e-9).all()
    mult = pd.Series({f: m for f, m in LEAN_FUNDS.values()}).reindex(wl.columns).fillna(1.0)
    np.testing.assert_allclose((wl * mult).drop(columns="CASH").sum(axis=1), lean.last["diag"]["gross"], atol=1e-9)


def test_lean_no_lookahead():
    check_no_lookahead(SuperbotGrowth(gold_share=0.2, cash_symbol="CASH", funds=LEAN_FUNDS), _research_panels(),
                       n_dates=3)


def test_update_ledger_runs_fwd_lean_offline_from_day0_only():
    spec = load_slots().virtual.strategies["fwd_lean_sb3"]
    days = weekday_sessions(date(2020, 6, 1), date(2027, 1, 29), holidays={date(2027, 1, 1)})
    rng = np.random.default_rng(11)
    idx = pd.DatetimeIndex([d for d in days if d <= date(2027, 1, 8)])
    bars = {}
    for k, s in enumerate(sorted(set(spec.symbols) | {"SPY"})):
        c = 100 * np.exp(np.cumsum(rng.normal(0.0002 * (k % 3), 0.01 * (1 + k % 4), len(idx))))
        bars[s] = pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1e6}, index=idx)
    vcfg = VirtualConfig(start=date(2026, 10, 30), strategies={spec.name: spec}, slippage_bps=5.0)
    led = new_ledger(spec, vcfg, spec.start)
    led, res = update_ledger(spec, led, FakeData(bars), pd.DatetimeIndex(days), date(2027, 1, 8))
    assert led["waiting"] is None and led["start"] == "2026-12-31"
    decs = led["decisions"]
    assert decs[0]["decision_date"] == "2026-12-31" and decs[0]["fill_date"] == "2027-01-04"
    assert decs[0]["reason"] == "bootstrap"                   # nothing simulated before day 0
    for d in decs:
        w = d["weights"]
        assert not ({"EFO", "TYD"} & {s for s, x in w.items() if x})
        assert all(np.isfinite(x) and x >= -1e-12 for x in w.values()) and sum(w.values()) <= 1 + 1e-9
        assert set(w) <= set(spec.symbols)
