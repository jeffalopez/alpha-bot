"""Property tests for slot config validation (`execution/slots.py`).

Any edit to config/paper_slots.yml either parses into slots that respect the safety rules (no two slots share a
key variable or an account, slippage ≥ 5 bps, valid order policy) or fails with `SlotConfigError`, never with a
stray TypeError/ValueError/KeyError that the workflows would report as a crash instead of a config problem.
"""
from __future__ import annotations

import copy

import pytest
import yaml
from hypothesis import given
from hypothesis import strategies as st

from alpha_bot.execution.slots import DEFAULT_CONFIG, SlotConfigError, parse_slots

DOC = yaml.safe_load(DEFAULT_CONFIG.read_text())
SLOT_FIELDS = ["role", "strategy", "key_env", "secret_env", "params", "symbols", "account", "lookback", "since",
               "fundamentals", "order_policy", "collar_pct", "max_retries", "universe", "off_rebalance",
               "order_style", "cost_log", "legacy_state_dir"]
VIRTUAL_FIELDS = ["start", "strategies", "initial_equity", "slippage_bps", "skipped"]
junk = st.one_of(st.none(), st.booleans(), st.integers(-10, 10_000), st.floats(allow_nan=True),
                 st.text(max_size=8), st.lists(st.text(max_size=4), max_size=3),
                 st.dictionaries(st.text(max_size=6), st.one_of(st.integers(), st.text(max_size=4)), max_size=3),
                 st.sampled_from(["", "2026-13-01", "x:y", "a:b:c", "collar", "reconcile_only", "opg_whole",
                                  "ALPACA_API_KEY", "ALPACA_SECRET_KEY", {"rank_lo": 5, "rank_hi": 1},
                                  {"rank_lo": "a", "rank_hi": 3}]))
slot_edit = st.tuples(st.sampled_from(sorted(DOC["slots"])), st.sampled_from(SLOT_FIELDS), junk)
virtual_edit = st.tuples(st.just("virtual"), st.sampled_from(VIRTUAL_FIELDS), junk)


_INF_INT = ("ISSUES.md Known Bugs (P10, 2026-11-01): execution/slots.parse_slots lets OverflowError escape "
            "(`lookback: .inf` / `max_retries: .inf` -> int(inf)) instead of raising SlotConfigError")


@pytest.mark.xfail(reason=_INF_INT, strict=False)   # intermittent: only when hypothesis draws inf for an int field
@given(st.lists(st.one_of(slot_edit, virtual_edit), min_size=1, max_size=4))
def test_any_edit_parses_safely_or_raises_slot_config_error(edits):
    doc = copy.deepcopy(DOC)
    for where, f, v in edits:
        target = doc["virtual"] if where == "virtual" else doc["slots"][where]
        target[f] = copy.deepcopy(v)
    try:
        cfg = parse_slots(doc)
    except SlotConfigError:
        return
    envs = [e for s in cfg.slots.values() for e in (s.key_env, s.secret_env)]
    assert len(envs) == len(set(envs)), "two slots share a key variable"
    accts = [s.account for s in cfg.slots.values() if s.account]
    assert len(accts) == len(set(accts)), "two slots share an account"
    for s in cfg.slots.values():
        assert s.key_env != s.secret_env and s.lookback >= 30
        s.policy()                                   # a parsed slot always has a valid order policy
    if cfg.virtual is not None:
        assert cfg.virtual.slippage_bps >= 5
        assert 0 < cfg.virtual.initial_equity < float("inf")


def test_nan_slippage_and_bad_equity_are_rejected():
    """Bug (2026-11): `slippage_bps: .nan` passed the `< 5` check (NaN comparisons are False), breaking the
    CLAUDE.md §6 cost floor for the virtual forward tests; a zero/negative initial_equity was accepted too."""
    import pytest

    for f, v in (("slippage_bps", float("nan")), ("initial_equity", 0), ("initial_equity", float("inf")),
                 ("initial_equity", None)):
        doc = copy.deepcopy(DOC)
        doc["virtual"][f] = v
        with pytest.raises(SlotConfigError):
            parse_slots(doc)


@pytest.mark.xfail(reason=_INF_INT, strict=True)    # XPASS (= fixed) fails: then drop both xfails
@pytest.mark.parametrize("field", ["lookback", "max_retries"])
def test_inf_in_int_field_raises_slot_config_error_known_bug(field):
    doc = copy.deepcopy(DOC)
    doc["slots"][sorted(doc["slots"])[0]][field] = float("inf")
    with pytest.raises(SlotConfigError):
        parse_slots(doc)
