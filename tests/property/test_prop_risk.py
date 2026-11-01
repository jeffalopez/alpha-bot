"""Property tests for `risk/manager.py` (the final gate before orders) and `config.py`."""
from __future__ import annotations

import math
from fractions import Fraction

import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from alpha_bot.config import LiveTradingNotApproved, TradingMode, load_settings
from alpha_bot.risk.manager import RiskLimits, RiskManager

valid_numbers = st.one_of(
    st.floats(allow_nan=False, allow_infinity=False),
    st.floats(-2, 2),
    st.integers(-10**6, 10**6),
    st.floats(-2, 2).map(np.float32),
    st.floats(-2, 2).map(np.float64),
    st.integers(-5, 5).map(np.int64),
    st.fractions(min_value=-2, max_value=2),
)
invalid_values = st.one_of(
    st.sampled_from([math.nan, math.inf, -math.inf, np.float64("nan"), np.float32("inf"), None, True, False,
                     np.bool_(True), "0.1", b"1", [0.1], {"w": 0.1}, complex(0.1, 0), 10**400, -10**400]),
)
targets = st.dictionaries(st.text(min_size=1, max_size=4), st.one_of(valid_numbers, invalid_values), max_size=12)
# caps of exactly 0 or ≥ 1e-6 (subnormal caps like 5e-324 only test float underflow, not the manager)
caps = st.one_of(st.just(0.0), st.floats(1e-6, 1.0))
limits = st.builds(RiskLimits, max_position_weight=caps,
                   max_gross_exposure=st.one_of(st.just(0.0), st.floats(1e-6, 2.0)), allow_short=st.booleans())


def _is_valid(v) -> bool:
    if isinstance(v, int) and abs(v) > 10**300:
        return False      # finite but not representable as a float: rejected, never crashes
    try:
        return not isinstance(v, bool | np.bool_) and isinstance(v, int | float | np.number | Fraction) \
            and math.isfinite(float(v)) and not isinstance(v, complex)
    except (TypeError, ValueError):
        return False


@given(targets, limits)
def test_output_always_satisfies_caps(t, lim):
    rm = RiskManager(lim)
    out = rm.apply(t)
    assert set(out) <= set(t)
    for w in out.values():
        assert type(w) is float and math.isfinite(w) and w != 0.0
        assert abs(w) <= lim.max_position_weight * (1 + 1e-12)
        if not lim.allow_short:
            assert w > 0
    assert sum(abs(w) for w in out.values()) <= lim.max_gross_exposure * (1 + 1e-12) + 1e-300


@given(targets, limits)
def test_invalid_values_always_rejected_and_valid_ones_never(t, lim):
    rm = RiskManager(lim)
    out = rm.apply(t)
    bad = {s for s, v in t.items() if not _is_valid(v)}
    assert not (bad & set(out)), "an invalid weight reached the output"
    assert {s for s, _ in rm.rejected} == bad, "a finite numeric weight was dropped as invalid (or vice versa)"


@given(targets, limits)
def test_idempotent(t, lim):
    rm = RiskManager(lim)
    once = rm.apply(t)
    twice = rm.apply(once)
    assert set(twice) == set(once)
    for s in once:
        assert twice[s] == pytest.approx(once[s], rel=1e-12, abs=0)


@given(targets, limits)
def test_kill_is_flat_forever(t, lim):
    rm = RiskManager(lim)
    rm.kill()
    assert rm.apply(t) == {} and rm.apply(t) == {}


@given(st.sampled_from(["max_position_weight", "max_gross_exposure"]),
       st.sampled_from([math.nan, math.inf, -math.inf, -0.1, -1.0, "0.1", None]))
def test_invalid_limits_are_rejected(field, bad):
    with pytest.raises((ValueError, TypeError)):
        RiskLimits(**{field: bad})


# ------------------------------------------------------------------ config: live is double-gated
@given(st.dictionaries(st.sampled_from(["TRADING_MODE", "LIVE_TRADING_APPROVED", "ALPACA_API_KEY", "X"]),
                       st.one_of(st.text(max_size=8), st.sampled_from(["live", " LIVE ", "paper", "yes", "YES ",
                                                                         "y", "true", "1"]))))
def test_live_mode_only_with_explicit_approval(env):
    mode = env.get("TRADING_MODE", "paper").strip().lower()
    approved = env.get("LIVE_TRADING_APPROVED", "").strip().lower() == "yes"
    if mode not in ("paper", "live"):
        with pytest.raises(ValueError):
            load_settings(env)
    elif mode == "live" and not approved:
        with pytest.raises(LiveTradingNotApproved):
            load_settings(env)
    else:
        s = load_settings(env)
        assert s.mode is TradingMode(mode)
        assert s.paper == (mode == "paper")
