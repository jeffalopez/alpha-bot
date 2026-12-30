"""FWD-ENS (research/prereg/fwd_ens_2026-12.md): `exam_ensemble` = 1/3 of capital in each forward-exam book (B1, R4-1
core, R7-1 growth), held as those books hold, summed by symbol, reset to 1/3 at month-ends. The proposed `virtual:`
entry is read from the prereg's YAML block (the config is edited when the entry is added), merged into the real config
and parsed with the real schema."""
from __future__ import annotations

import re
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml
from test_round3 import panels

from alpha_bot.data.levered import FUNDS, with_funds
from alpha_bot.execution.fake import FakeData, weekday_sessions
from alpha_bot.execution.slots import VirtualConfig, load_slots, parse_slots
from alpha_bot.execution.virtual import new_ledger, update_ledger
from alpha_bot.strategies.fwd_ens import COMPONENTS, ExamEnsemble, component_symbols, decision_dates, held_book
from alpha_bot.strategies.library import month_end_decisions
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy

REPO = Path(__file__).resolve().parents[1]
PREREG = REPO / "research" / "prereg" / "fwd_ens_2026-12.md"
ENTRY = "fwd_ens_exam"


def _panels(n=1400, seed=5):
    return with_funds(panels(n=n, seed=seed), FUNDS, "CASH")


def _proposed_entry() -> dict:
    block = re.search(r"```yaml\n(.*?)```", PREREG.read_text(), re.S).group(1)
    return yaml.safe_load(block)


def _config_with_entry():
    doc = yaml.safe_load((REPO / "config" / "paper_slots.yml").read_text())
    entry = _proposed_entry()
    assert list(entry) == [ENTRY]
    have = doc["virtual"]["strategies"].get(ENTRY)
    if have is not None:            # once added to the config it must be exactly the pre-registered entry
        assert have == entry[ENTRY], "config entry differs from the prereg"
    doc["virtual"]["strategies"].update(entry)
    return parse_slots(doc)


def _only(key: str) -> dict:
    return {k: (1.0 if k == key else 0.0) for k in COMPONENTS}


def test_registered_name():
    assert get_signal_strategy("exam_ensemble") is ExamEnsemble


def test_components_are_the_exam_slots_exact_specs():
    cfg = _config_with_entry()
    spec = cfg.virtual.strategies[ENTRY]
    assert spec.strategy == "exam_ensemble" and spec.params == {"cash_symbol": "BIL"}
    assert spec.start == date(2026, 12, 31)
    ens = ExamEnsemble(**spec.params)
    slots = cfg.slots
    union: set[str] = set()
    for key, (cls, slot_name) in COMPONENTS.items():
        slot = slots[slot_name]
        assert get_signal_strategy(slot.strategy) is cls
        assert ens.components[key].params == cls(**slot.params).params      # registered spec, nothing re-typed
        union |= set(slot.symbols)
    assert spec.symbols == slots["slot5"].symbols and set(spec.symbols) == union
    assert spec.lookback == max(slots[s].lookback for _, s in COMPONENTS.values())
    assert ens.shares.to_dict() == pytest.approx({k: 1 / 3 for k in COMPONENTS})


def test_long_only_no_borrowing_and_gross_within_the_components():
    p = _panels()
    ens = ExamEnsemble(cash_symbol="CASH")
    w = ens.weights(p)
    live = w.index >= ens.last["live_from"]
    assert live.sum() > 500 and (w.loc[~live] == 0).all().all()
    assert np.isfinite(w.to_numpy()).all() and (w.to_numpy() >= 0).all()
    assert (w.sum(axis=1) <= 1 + 1e-12).all() and (w.iloc[-250:].sum(axis=1) > 0.99).all()
    frac, held = ens.last["fractions"], ens.last["held"]
    invested = sum(frac[k] * held[k].sum(axis=1) for k in held)      # each book's own cash residual comes through
    np.testing.assert_allclose(w.sum(axis=1), invested, atol=1e-12)
    g = ens.last["gross"]
    comp_gross = pd.DataFrame({k: ens.gross(h.reindex(columns=w.columns, fill_value=0.0))
                               for k, h in ens.last["held"].items()})
    assert (g <= comp_gross.max(axis=1) + 1e-9).all() and (g <= 2.5 + 1e-9).all()
    assert (g.loc[live] > 1.0).any()                    # growth's funds come through (gross above 1 somewhere)
    assert (w.loc[live, ["UPRO", "TMF", "UGL"]].sum(axis=1) > 0).any()


def test_one_third_at_month_ends_and_decisions_include_every_component_trade():
    p = _panels()
    ens = ExamEnsemble(cash_symbol="CASH")
    ens.weights(p)
    L = ens.last
    frac, resets, live = L["fractions"], L["resets"], L["live_from"]
    me = month_end_decisions(p)
    assert len(resets) > 40 and set(resets) == set(me[me > live])
    np.testing.assert_allclose(frac.loc[resets.union([live])].to_numpy(), 1 / 3, atol=1e-15)
    np.testing.assert_allclose(frac.loc[live:].sum(axis=1), 1.0, atol=1e-12)
    assert (frac.loc[:live].iloc[:-1] == 0).all().all()
    between = frac.loc[live:].drop(index=resets.union([live]))
    assert (between.sub(1 / 3).abs().max(axis=1) > 1e-6).any()      # fractions do drift between resets
    reb = set(ens.rebalance)
    for dec in L["component_rebalance"].values():
        assert set(dec[dec >= live]) <= reb
    assert set(resets) <= reb and min(reb) == live


@pytest.mark.parametrize("key", list(COMPONENTS))
def test_identical_to_a_component_when_the_others_are_zero(key):
    p = _panels()
    ens = ExamEnsemble(cash_symbol="CASH", shares=_only(key))
    assert list(ens.components) == [key]
    w = ens.weights(p)
    comp = COMPONENTS[key][0](cash_symbol="CASH")
    d_k = p.select(component_symbols(key, comp, "CASH"))
    wc = comp.weights(d_k).reindex(columns=w.columns, fill_value=0.0)
    dec = decision_dates(comp, d_k, p.index)
    dec = dec[dec >= ens.last["live_from"]]
    assert len(dec) > 5
    np.testing.assert_allclose(w.loc[dec].to_numpy(), wc.loc[dec].to_numpy(), rtol=0, atol=1e-12)
    assert set(dec) <= set(ens.rebalance)
    np.testing.assert_allclose(ens.last["fractions"][key].loc[ens.last["live_from"]:], 1.0)


def test_between_decisions_the_ensemble_is_its_own_book_drifting():
    # no hidden re-targeting: on a day that is no decision, the weights are yesterday's book moved by today's returns
    p = _panels()
    ens = ExamEnsemble(cash_symbol="CASH")
    w = ens.weights(p)
    reb = set(ens.rebalance)
    R = p.close[w.columns].ffill().pct_change(fill_method=None).fillna(0.0)
    days = [d for d in w.index[w.index > ens.last["live_from"]] if d not in reb]
    assert len(days) > 200
    for d in days[::7]:
        prev = w.index[w.index.get_loc(d) - 1]
        g = w.loc[prev] * (1 + R.loc[d])
        expect = g / (1 + (w.loc[prev] * R.loc[d]).sum())
        np.testing.assert_allclose(w.loc[d].to_numpy(), expect.to_numpy(), rtol=0, atol=1e-12)


def test_held_book_drifts_and_resets():
    idx = pd.bdate_range("2024-01-01", periods=4)
    close = pd.DataFrame({"A": [100.0, 110.0, 110.0, 99.0], "C": [100.0, 100.0, 100.0, 100.0]}, index=idx)
    w = pd.DataFrame({"A": [0.5, 0.0, 0.2, 0.0], "C": [0.5, 0.0, 0.8, 0.0]}, index=idx)
    h, r = held_book(w, close, pd.DatetimeIndex([idx[0], idx[2]]))
    np.testing.assert_allclose(h.iloc[0], [0.5, 0.5])
    np.testing.assert_allclose(h.iloc[1], [0.55 / 1.05, 0.5 / 1.05])
    np.testing.assert_allclose(h.iloc[2], [0.2, 0.8])                   # the decision resets to the target
    np.testing.assert_allclose(h.iloc[3], [0.18 / 0.98, 0.8 / 0.98])
    np.testing.assert_allclose(r.to_numpy(), [0.0, 0.05, 0.0, -0.02])


def test_no_lookahead():
    check_no_lookahead(ExamEnsemble(cash_symbol="CASH"), _panels(), n_dates=3)


@pytest.mark.parametrize("shares", [{"b1": 0.5, "core": 0.5, "growth": 0.5}, {"b1": -0.2, "core": 0.6, "growth": 0.6},
                                    {"b1": 0.5, "core": 0.5}, "equal"])
def test_bad_shares_rejected(shares):
    with pytest.raises(ValueError):
        ExamEnsemble(shares=shares)


def test_update_ledger_runs_the_proposed_entry_offline_from_day0_only():
    spec = _config_with_entry().virtual.strategies[ENTRY]
    days = weekday_sessions(date(2020, 6, 1), date(2027, 2, 26), holidays={date(2027, 1, 1)})
    rng = np.random.default_rng(11)
    idx = pd.DatetimeIndex([d for d in days if d <= date(2027, 2, 2)])
    bars = {}
    for k, s in enumerate(sorted(set(spec.symbols) | {"SPY"})):
        c = 100 * np.exp(np.cumsum(rng.normal(0.0002 * (k % 3), 0.01 * (1 + k % 4), len(idx))))
        bars[s] = pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1e6}, index=idx)
    vcfg = VirtualConfig(start=date(2026, 10, 30), strategies={spec.name: spec}, slippage_bps=5.0)
    led = new_ledger(spec, vcfg, spec.start)
    led, _ = update_ledger(spec, led, FakeData(bars), pd.DatetimeIndex(days), date(2027, 2, 2))
    assert led["waiting"] is None and led["start"] == "2026-12-31"
    decs = led["decisions"]
    assert decs[0]["decision_date"] == "2026-12-31" and decs[0]["fill_date"] == "2027-01-04"
    assert decs[0]["reason"] == "bootstrap"
    assert all(d["decision_date"] >= "2026-12-31" for d in decs)
    assert "2027-01-29" in {d["decision_date"] for d in decs}           # the month-end reset to 1/3 trades
    for d in decs:
        w = d["weights"]
        assert all(np.isfinite(x) and x >= -1e-12 for x in w.values()) and sum(w.values()) <= 1 + 1e-9
        assert set(w) <= set(spec.symbols)
    assert {"SPY", "BIL"} <= set(decs[0]["weights"]) and len(decs) >= 3


def test_load_slots_still_parses():
    load_slots()
