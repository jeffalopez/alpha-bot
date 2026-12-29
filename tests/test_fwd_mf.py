"""FWD-MF (research/prereg/fwd_mf_2026-12.md): `superbot_growth_mf` = SB-3 + a drifting 20% managed-futures sleeve in
its unlevered base. The proposed `virtual:` entry is read from the prereg's YAML block (the config is edited when the
entry is added), merged into the real config and parsed with the real schema."""
from __future__ import annotations

import re
from dataclasses import replace
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml
from test_round3 import ASSETS, panels

from alpha_bot.data.levered import FUNDS, with_funds
from alpha_bot.execution.fake import FakeData, weekday_sessions
from alpha_bot.execution.slots import VirtualConfig, load_slots, parse_slots
from alpha_bot.execution.virtual import new_ledger, update_ledger
from alpha_bot.strategies.fwd_mf import SuperbotCoreMF, SuperbotGrowthMF
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy
from alpha_bot.strategies.superbot import SuperbotCore, SuperbotGrowth

REPO = Path(__file__).resolve().parents[1]
PREREG = REPO / "research" / "prereg" / "fwd_mf_2026-12.md"
MF_START = "2003-06-02"                                     # the fund's first bar in the synthetic panel


def _panels(n=1400, seed=5):
    return with_funds(panels(n=n, seed=seed, assets=[*ASSETS, "SCV", "DBMF"], late={"DBMF": MF_START}),
                      FUNDS, "CASH")


def _proposed_entry() -> dict:
    block = re.search(r"```yaml\n(.*?)```", PREREG.read_text(), re.S).group(1)
    return yaml.safe_load(block)


def _config_with_entry():
    doc = yaml.safe_load((REPO / "config" / "paper_slots.yml").read_text())
    entry = _proposed_entry()
    assert list(entry) == ["fwd_mf_sb3"]
    have = doc["virtual"]["strategies"].get("fwd_mf_sb3")
    if have is not None:            # added to the config 2026-12-22: it must be exactly the pre-registered entry
        assert have == entry["fwd_mf_sb3"], "config entry differs from the prereg"
    doc["virtual"]["strategies"].update(entry)
    return parse_slots(doc)


def test_registered_names():
    assert get_signal_strategy("superbot_growth_mf") is SuperbotGrowthMF
    assert get_signal_strategy("superbot_core_mf") is SuperbotCoreMF


def test_proposed_entry_is_sb3_plus_only_the_mf_sleeve():
    v = _config_with_entry().virtual
    mf, sb3 = v.strategies["fwd_mf_sb3"], load_slots().virtual.strategies["sb3_superbot"]
    assert mf.strategy == "superbot_growth_mf"
    assert mf.params == {**sb3.params, "mf_symbol": "DBMF", "mf_share": 0.2}
    assert [s for s in mf.symbols if s != "DBMF"] == sb3.symbols and "DBMF" in mf.symbols
    assert (mf.lookback, mf.inputs, mf.max_missing) == (sb3.lookback, sb3.inputs, sb3.max_missing)
    assert mf.start == date(2026, 12, 31)


def test_equals_sb3_before_the_fund_exists_and_with_zero_share():
    p = _panels()
    sb3 = SuperbotGrowth(gold_share=0.2, cash_symbol="CASH")
    tw = SuperbotGrowthMF(cash_symbol="CASH")
    ws = sb3.weights(p.select([s for s in p.symbols if s != "DBMF"])).reindex(columns=p.symbols, fill_value=0.0)
    wt = tw.weights(p)
    before = wt.index < pd.Timestamp(MF_START)
    assert before.any() and (~before).any()
    np.testing.assert_allclose(wt.loc[before].to_numpy(), ws.loc[before].to_numpy(), rtol=0, atol=1e-12)
    assert (wt.loc[before, "DBMF"] == 0).all() and (wt.loc[~before, "DBMF"] > 0).any()
    zero = SuperbotGrowthMF(cash_symbol="CASH", mf_share=0.0).weights(p)
    np.testing.assert_allclose(zero.to_numpy(), ws.to_numpy(), rtol=0, atol=1e-12)


def test_base_sleeve_is_twenty_percent_at_resets_and_drifts_within_band():
    p = _panels()
    core = SuperbotCoreMF(cash_symbol="CASH")
    w = core.weights(p)
    base = SuperbotCore(cash_symbol="CASH", tilt=0.25, gold_share=0.2).weights(
        p.select([s for s in p.symbols if s != "DBMF"]))
    frac = core.last["frac_base"]
    live = w.index >= pd.Timestamp(MF_START)
    resets = core.last["mf_resets"]
    assert len(resets) > 10 and np.allclose(frac.loc[resets], 0.8)
    assert (abs(frac[live] - 0.8) <= 0.05 + 1e-12).all()
    np.testing.assert_allclose(w["DBMF"][live], 1 - frac[live], atol=1e-12)
    np.testing.assert_allclose(w[base.columns].loc[live].to_numpy(),
                               base.loc[live].mul(frac[live], axis=0).to_numpy(), atol=1e-12)
    assert set(resets) <= set(core.rebalance)


def test_twin_long_only_no_borrowing_and_fund_is_a_1x_leg():
    p = _panels()
    tw = SuperbotGrowthMF(cash_symbol="CASH")
    w = tw.weights(p)
    assert np.isfinite(w.to_numpy()).all()
    assert (w.to_numpy() >= -1e-12).all() and (w.sum(axis=1) <= 1 + 1e-9).all()
    diag = tw.last["diag"]
    assert (diag["gross"] <= 2.5 + 1e-9).all()
    mult = pd.Series({f: m for f, m in tw.params["funds"].values()}).reindex(w.columns).fillna(1.0)
    np.testing.assert_allclose((w * mult).drop(columns="CASH").sum(axis=1), diag["gross"], atol=1e-9)
    # the fund has no leveraged version: it is held 1x, never mapped to a fund symbol
    assert "DBMF" not in tw.params["funds"] and "DBMF" not in mult[mult > 1].index


def test_no_lookahead():
    check_no_lookahead(SuperbotGrowthMF(cash_symbol="CASH"), _panels(), n_dates=3)


def test_bad_share_rejected():
    with pytest.raises(ValueError):
        SuperbotGrowthMF(mf_share=1.0)


def test_update_ledger_runs_the_proposed_entry_offline_from_day0_only():
    spec = _config_with_entry().virtual.strategies["fwd_mf_sb3"]
    days = weekday_sessions(date(2020, 6, 1), date(2027, 1, 29), holidays={date(2027, 1, 1)})
    rng = np.random.default_rng(11)
    idx = pd.DatetimeIndex([d for d in days if d <= date(2027, 1, 8)])
    bars = {}
    for k, s in enumerate(sorted(set(spec.symbols) | {"SPY"})):
        c = 100 * np.exp(np.cumsum(rng.normal(0.0002 * (k % 3), 0.01 * (1 + k % 4), len(idx))))
        bars[s] = pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1e6}, index=idx)
    vcfg = VirtualConfig(start=date(2026, 10, 30), strategies={spec.name: spec}, slippage_bps=5.0)
    led = new_ledger(spec, vcfg, spec.start)
    led, _ = update_ledger(spec, led, FakeData(bars), pd.DatetimeIndex(days), date(2027, 1, 8))
    assert led["waiting"] is None and led["start"] == "2026-12-31"
    decs = led["decisions"]
    assert decs[0]["decision_date"] == "2026-12-31" and decs[0]["fill_date"] == "2027-01-04"
    assert decs[0]["reason"] == "bootstrap"
    assert any(d["weights"].get("DBMF", 0) > 0 for d in decs)
    for d in decs:
        w = d["weights"]
        assert all(np.isfinite(x) and x >= -1e-12 for x in w.values()) and sum(w.values()) <= 1 + 1e-9
        assert set(w) <= set(spec.symbols)


def test_managed_futures_sleeve_waits_for_the_base_and_drifts_the_same_day():
    # bugs: 20% in the fund while the base is still in its warm-up; the fund's return enters the drift a day late
    p = panels(n=700, assets=[*ASSETS, "SCV", "DBMF"])
    core = SuperbotCoreMF(cash_symbol="CASH")
    w = core.weights(p)
    base = w.drop(columns="DBMF").sum(axis=1)
    assert (base == 0).sum() >= 10 and (w.loc[base == 0, "DBMF"] == 0).all() and (w.loc[base > 0, "DBMF"] > 0).all()
    d = next(x for x, y in zip(w.index[500:], w.index[501:], strict=False)
             if x not in core.rebalance and y not in core.rebalance)
    close = p.close.copy()
    close.loc[d:, "DBMF"] *= 1.04
    up = SuperbotCoreMF(cash_symbol="CASH").weights(replace(p, close=close))
    a, b = w.loc[d, "DBMF"], up.loc[d, "DBMF"]
    assert b == pytest.approx(a * 1.04 / (1 + 0.04 * a), rel=2e-3)
