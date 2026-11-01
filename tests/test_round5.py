"""Offline tests for round 5 (R5-1 broad_trend_sleeve / b1_broad_blend)."""
import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.vector import Panels
from alpha_bot.strategies.round3 import B1TrendBlend, EtfTrendSleeve
from alpha_bot.strategies.round5 import (
    BROAD_ASSETS,
    TREND_GROUPS,
    B1BroadBlend,
    BroadTrendSleeve,
    asset_group,
    group_risk_weights,
)
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy

GROUPS = {"eq": ("SPY", "EFA", "EEM"), "bonds": ("SHY", "IEF", "TLT"), "gold": ("GLD",), "usd": ("UUP",)}
ASSETS = tuple(a for m in GROUPS.values() for a in m)


def panels(n=1500, seed=11, assets=ASSETS, late=None):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2000-01-03", periods=n)
    frames = {}
    for k, s in enumerate(assets):
        vol = np.where(np.arange(n) % 400 < 200, 0.004, 0.015) * (1 + 0.4 * k)
        drift = 0.0004 * np.sin(np.arange(n) / (80 + 25 * k))           # trending regimes
        c = 100 * np.exp(np.cumsum(rng.normal(drift, vol)))
        o = c * (1 + rng.normal(0, 0.001, n))
        df = pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c,
                           "volume": 1e6}, index=idx)
        if late and s in late:
            df.loc[df.index < late[s]] = np.nan
        frames[s] = df
    cash = 100 * np.exp(np.cumsum(np.full(n, 0.0001)))
    frames["CASH"] = pd.DataFrame({"open": cash, "high": cash, "low": cash, "close": cash, "volume": 0.0},
                                  index=idx)
    return Panels(**{f: pd.DataFrame({s: d[f] for s, d in frames.items()}) for f in
                     ("open", "high", "low", "close", "volume")}, benchmark=frames["SPY"], meta={"calendar": idx})


def group_risk(weights: pd.Series, vol: pd.Series, groups=GROUPS) -> dict[str, float]:
    """Standalone risk Σ_{i∈g} wᵢσᵢ per group."""
    return {g: float((weights.reindex(list(m)).fillna(0) * vol.reindex(list(m)).fillna(0)).sum())
            for g, m in groups.items()}


# ------------------------------------------------------------------ universe
def test_universe_is_the_preregistered_one():
    assert len(BROAD_ASSETS) == 33 and len(set(BROAD_ASSETS)) == 33
    assert len(TREND_GROUPS) == 9
    assert set(("SPY", "EFA", "IEF", "TLT", "GLD", "DBC")) <= set(BROAD_ASSETS)   # superset of R3-2
    assert TREND_GROUPS["real_estate"] == ("VNQ",) and "IYR" not in BROAD_ASSETS
    g = asset_group(TREND_GROUPS)
    assert g["HYG"] == "credit" and g["UUP"] == "usd" and g["TIP"] == "treasuries"
    with pytest.raises(ValueError):
        asset_group({"a": ("SPY",), "b": ("SPY",)})


# ------------------------------------------------------------------ handcrafted weights
def test_group_risk_weights_by_hand():
    idx = pd.DatetimeIndex(["2001-01-31"])
    vol = pd.DataFrame({"a1": [0.10], "a2": [0.20], "b1": [0.05], "x": [0.3]}, index=idx)
    elig = vol.notna()
    w = group_risk_weights(vol, elig, {"A": ("a1", "a2"), "B": ("b1",)})
    # risk weights 1/4, 1/4, 1/2 → capital ∝ 2.5, 1.25, 10
    assert w.loc[idx[0], ["a1", "a2", "b1"]].tolist() == pytest.approx([2.5 / 13.75, 1.25 / 13.75, 10 / 13.75])
    assert w.loc[idx[0], "x"] == 0.0                                  # not in any group
    r = group_risk(w.iloc[0], vol.iloc[0], {"A": ("a1", "a2"), "B": ("b1",)})
    assert r["A"] == pytest.approx(r["B"])
    # within a group: inverse vol
    assert w.loc[idx[0], "a1"] / w.loc[idx[0], "a2"] == pytest.approx(2.0)


def test_group_risk_weights_ineligible_and_empty_groups():
    idx = pd.DatetimeIndex(["2001-01-31", "2001-02-28", "2001-03-30"])
    vol = pd.DataFrame({"a1": [0.1, 0.1, np.nan], "a2": [0.2, 0.2, np.nan], "b1": [0.05, 0.05, np.nan]}, index=idx)
    elig = pd.DataFrame({"a1": [True, True, True], "a2": [True, False, True], "b1": [False, True, True]},
                        index=idx)
    w = group_risk_weights(vol, elig, {"A": ("a1", "a2"), "B": ("b1",)})
    # row 0: group B has no eligible asset → A gets everything, inverse vol inside A
    assert w.iloc[0].tolist() == pytest.approx([2 / 3, 1 / 3, 0.0])
    # row 1: a2 ineligible → a1 alone carries A's half of the risk
    assert w.iloc[1, 0] * 0.1 == pytest.approx(w.iloc[1, 2] * 0.05) and w.iloc[1, 1] == 0
    # row 2: NaN vol → nothing eligible → all zero
    assert (w.iloc[2] == 0).all()
    assert np.allclose(w.iloc[:2].sum(axis=1), 1.0)


def test_reduces_to_r3_2_with_one_asset_per_group():
    p = panels(assets=("SPY", "EFA", "IEF", "TLT", "GLD", "DBC"))
    one_each = {a: (a,) for a in ("SPY", "EFA", "IEF", "TLT", "GLD", "DBC")}
    broad = BroadTrendSleeve(groups=one_each).weights(p)
    r32 = EtfTrendSleeve().weights(p)
    pd.testing.assert_frame_equal(broad, r32[broad.columns])


# ------------------------------------------------------------------ sleeve
def test_sleeve_group_risk_budgets_respected():
    p = panels()
    s = BroadTrendSleeve(groups=GROUPS)
    c = s.components(p)
    dw = s.decision_weights(p)
    checked = 0
    for d in dw.index:
        base, vol, elig = c["base"].loc[d], c["vol"].loc[d], c["eligible"].loc[d]
        live = [g for g, m in GROUPS.items() if elig[list(m)].any()]
        if not live:
            assert dw.loc[d].abs().sum() == 0
            continue
        rb = group_risk(base, vol)
        budget = rb[live[0]]
        assert all(rb[g] == pytest.approx(budget) for g in live)               # equal risk per live group
        assert all(rb[g] == 0 for g in GROUPS if g not in live)
        rw = group_risk(dw.loc[d], vol)
        assert all(rw[g] <= budget + 1e-12 for g in GROUPS)                    # on/off never exceeds budget
        assert dw.loc[d].sum() == pytest.approx(1.0) and dw.loc[d].ge(-1e-12).all()
        on = c["on"].loc[d].fillna(0)
        assert dw.loc[d, "CASH"] == pytest.approx(1 - (base * on).sum())       # off weight → cash
        checked += 1
    assert checked > 40


def test_inception_handling_late_etf():
    late = {"UUP": "2002-03-01", "TLT": "2001-06-01"}
    p = panels(late=late)
    s = BroadTrendSleeve(groups=GROUPS)
    w = s.weights(p)
    c = s.components(p)
    first_uup = p.close["UUP"].first_valid_index()
    ready = p.index[p.index.get_loc(first_uup) + 252]                         # all four horizons exist
    assert (w.loc[:ready - pd.Timedelta(days=1), "UUP"] == 0).all()
    assert not c["eligible"].loc[:ready - pd.Timedelta(days=1), "UUP"].any()
    assert c["eligible"].loc[ready, "UUP"]
    # before UUP is eligible the usd group has no budget: 3 live groups share the risk
    d0 = [d for d in s.rebalance if p.index[300] < d < ready][-1]
    rb = group_risk(c["base"].loc[d0], c["vol"].loc[d0])
    assert rb["usd"] == 0 and rb["eq"] == pytest.approx(rb["gold"])
    # after: 4 live groups, usd carries the same risk as the others
    d1 = [d for d in s.rebalance if d >= ready][0]
    rb1 = group_risk(c["base"].loc[d1], c["vol"].loc[d1])
    assert rb1["usd"] == pytest.approx(rb1["eq"]) and rb1["usd"] > 0
    # TLT counts in the bond group only once it is eligible (SHY and IEF split the group before)
    d_tlt = [d for d in s.rebalance if c["eligible"].loc[d, ["SHY", "IEF"]].all()
             and not c["eligible"].loc[d, "TLT"]][-1]
    b, v = c["base"].loc[d_tlt], c["vol"].loc[d_tlt]
    assert b["TLT"] == 0 and b["SHY"] * v["SHY"] == pytest.approx(b["IEF"] * v["IEF"])


def test_sleeve_bounds_monthly_and_no_lookahead():
    p = panels(late={"UUP": "2002-03-01", "EEM": "2001-02-01"})
    s = BroadTrendSleeve(groups=GROUPS)
    w = s.weights(p)
    assert w.ge(-1e-12).all().all() and w.sum(axis=1).le(1 + 1e-9).all()
    active = w.sum(axis=1) > 0
    assert np.allclose(w[active].sum(axis=1), 1.0)
    assert (w.drop(columns="CASH").gt(0).sum(axis=1) > 3).any()
    chg = w.diff().abs().sum(axis=1) > 1e-12
    assert set(w.index[chg]) <= set(s.rebalance) | {w.index[0]}
    check_no_lookahead(s, p, dates=p.index[[400, 560, 700, 1000, 1300, 1490]])
    assert get_signal_strategy("broad_trend_sleeve") is BroadTrendSleeve


def test_sleeve_ignores_symbols_outside_groups_and_missing_members():
    p = panels(assets=("SPY", "EFA", "IEF", "GLD", "XYZ"))
    w = BroadTrendSleeve(groups=GROUPS).weights(p)      # SHY, TLT, EEM, UUP absent from the data
    assert (w["XYZ"] == 0).all()
    assert w.drop(columns=["XYZ", "CASH"]).gt(0).any().all()


# ------------------------------------------------------------------ blend
def test_broad_blend_uses_broad_sleeve_and_risk_weights():
    p = panels()
    s = B1BroadBlend(groups=GROUPS)
    c = s.components(p)
    pd.testing.assert_frame_equal(c["sleeve_w"], BroadTrendSleeve(groups=GROUPS).weights(p))
    a = c["a"]
    assert a.between(0, 1).all() and (a < 1).any()
    d = c["months"][-1]
    vb, vs = c["r_b1"].loc[:d].tail(252).std(), c["r_sleeve"].loc[:d].tail(252).std()
    assert a.loc[d] == pytest.approx((0.7 / vb) / (0.7 / vb + 0.3 / vs))
    w = s.weights(p)
    assert w.ge(-1e-12).all().all() and w.sum(axis=1).le(1 + 1e-9).all()
    check_no_lookahead(s, p, dates=p.index[[800, 1100, 1490]])
    assert get_signal_strategy("b1_broad_blend") is B1BroadBlend
    # the R3-2 blend's params are inherited unchanged (only the sleeve differs)
    assert {k: v for k, v in s.params.items() if k != "groups"} == B1TrendBlend.default_params
