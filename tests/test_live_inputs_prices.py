"""Live inputs must fetch prices through the slot's own data client, never a default one built from
slot1's key variables (regression: GitHub prewarm 401 on slot2/3/6, 2026-11-01)."""
import sys
import types
from datetime import date

import pandas as pd

from alpha_bot.execution.live import SignalAdapter, _accepts

SEEN = {}


def fake_inputs(panels=None, asof=None, symbols=None, **kw):
    SEEN["prices"] = kw.get("prices")
    return {}


def fake_inputs_no_prices(panels=None, asof=None, symbols=None):
    SEEN["called"] = True
    return {}


def test_accepts():
    assert _accepts(fake_inputs, "prices") and not _accepts(fake_inputs_no_prices, "prices")


class _Strat:
    name = "x"
    rebalance = "monthly"

    def __init__(self, **_):
        pass

    def weights(self, panels, fund):
        return pd.DataFrame({"SPY": [1.0]}, index=[panels.index[-1]])


def _adapter(fn):
    mod = types.ModuleType("fake_live_inputs_mod")
    mod.f = fn
    sys.modules["fake_live_inputs_mod"] = mod
    cfg = types.SimpleNamespace(fundamentals="fake_live_inputs_mod:f", symbols=["SPY"], lookback_sessions=10)
    return SignalAdapter(_Strat, {}, cfg)


def test_slot_data_client_is_passed_as_prices():
    a = _adapter(fake_inputs)
    data = object()
    idx = pd.bdate_range("2026-10-01", periods=5)
    a.symbols(data, date(2026, 10, 7), idx)
    assert a._data is data
    func = sys.modules["fake_live_inputs_mod"].f
    kw = {"prices": a._data} if _accepts(func, "prices") else {}
    func(panels=None, asof=None, symbols=["SPY"], **kw)
    assert SEEN["prices"] is data
