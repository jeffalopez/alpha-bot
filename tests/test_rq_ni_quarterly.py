"""NI-Q (research/prereg/ni-quarterly.md): synthetic panels and fundamentals only."""
import numpy as np
import pandas as pd
from test_round3 import panels

from alpha_bot.strategies.library import QualityCore, month_end_decisions
from alpha_bot.strategies.rq_ni_quarterly import NiQuarterly, QualityCoreDevPanel, quarterly_decisions
from alpha_bot.strategies.signal import check_no_lookahead, get_signal_strategy

ASSETS = [f"S{i}" for i in range(12)] + ["SPY"]


def data_and_fund(seed=3):
    p = panels(n=900, seed=seed, assets=ASSETS)
    me = month_end_decisions(p)
    rng = np.random.default_rng(seed)
    sig = {k: pd.DataFrame(rng.normal(size=(len(me), len(ASSETS))), index=me, columns=ASSETS)
           for k in ("net_issuance", "gross_profitability", "accruals")}
    sig["net_issuance"].iloc[:2] = np.nan        # the first two month-ends have no signal
    return p, {"signals": sig}


def test_defaults_match_prereg_and_registered():
    s = get_signal_strategy("ni_quarterly")()
    assert isinstance(s, NiQuarterly)
    assert s.params == {"top_n": 50, "hold_months": 3, "max_weight": 0.10, "min_signals": 1}
    assert QualityCoreDevPanel().params == QualityCore().params and QualityCoreDevPanel.name == "quality_core"


def test_quarterly_decisions_calendar_anchor():
    me = pd.DatetimeIndex(pd.date_range("2016-01-31", periods=24, freq="ME"))
    q = quarterly_decisions(me, 3)
    assert set(q.month) == {3, 6, 9, 12} and len(q) == 8
    assert set(quarterly_decisions(me, 4).month) == {4, 8, 12}
    assert set(quarterly_decisions(me, 2).month) == {2, 4, 6, 8, 10, 12}
    assert me[0] in quarterly_decisions(me, 3, first=me[0])


def test_weights_bounds_schedule_and_selection():
    p, f = data_and_fund()
    s = NiQuarterly(top_n=4)
    w = s.weights(p, f)
    a = w.to_numpy()
    assert np.isfinite(a).all() and (a >= -1e-12).all() and (w.sum(axis=1) <= 1 + 1e-9).all()
    dec = pd.DatetimeIndex(s.rebalance)
    me = month_end_decisions(p)
    first = me[2]                                 # first month-end with a signal
    assert dec[0] == first and all(d == first or d.month % 3 == 0 for d in dec)
    assert (w.loc[: first - pd.Timedelta(days=1)] == 0).all().all()
    # weights only change on decision dates
    ch = w.diff().abs().sum(axis=1)
    assert set(w.index[ch > 1e-12]) <= set(dec)
    # at the first decision: the 4 best net-issuance names, equal weight
    top = f["signals"]["net_issuance"].loc[first].nlargest(4).index
    assert set(w.loc[first][w.loc[first] > 0].index) == set(top)
    assert np.allclose(w.loc[first, top], 0.10)            # 1/4 capped at max_weight (as A1)
    assert np.allclose(NiQuarterly(top_n=4, max_weight=1.0).weights(p, f).loc[first, top], 0.25)


def test_no_lookahead_and_future_signal():
    p, f = data_and_fund()

    def cut(fund, d):
        return {"signals": {k: v[v.index <= d] for k, v in fund["signals"].items()}}

    check_no_lookahead(NiQuarterly(top_n=4), p, fundamentals=f, n_dates=4, truncate_fundamentals=cut)
    w0 = NiQuarterly(top_n=4).weights(p, f)
    d = month_end_decisions(p)[15]
    g = {"signals": {k: v.copy() for k, v in f["signals"].items()}}
    g["signals"]["net_issuance"].loc[g["signals"]["net_issuance"].index > d] *= -1
    w1 = NiQuarterly(top_n=4).weights(p, g)
    pd.testing.assert_frame_equal(w0.loc[:d], w1.loc[:d])


def test_a1_comparator_equals_quality_core():
    p, f = data_and_fund()
    pd.testing.assert_frame_equal(QualityCoreDevPanel(top_n=4, exit_rank=8).weights(p, f),
                                  QualityCore(top_n=4, exit_rank=8).weights(p, f))
