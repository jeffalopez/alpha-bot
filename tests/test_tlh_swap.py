"""FWD-TLH (research/prereg/fwd_tlh_2026-12.md): the tax-loss-harvesting swap adapter in the virtual runner.
Synthetic bars only (the rule is never run on history). Offline and deterministic."""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest

from alpha_bot.execution.fake import FakeData, weekday_sessions
from alpha_bot.execution.live import LiveConfig
from alpha_bot.execution.slots import VirtualConfig, VirtualSpec
from alpha_bot.execution.tlh_swap import TLH_SWAP, TlhSwapAdapter
from alpha_bot.execution.virtual import entry_kind, make_adapter, new_ledger, update_ledger
from alpha_bot.monitor import after_tax as AT

DAYS = weekday_sessions(date(2026, 12, 1), date(2027, 6, 30), holidays={date(2027, 1, 1)})
CAL = pd.DatetimeIndex(DAYS)
START = date(2026, 12, 31)


def _bars(path: np.ndarray, idx: pd.DatetimeIndex) -> pd.DataFrame:
    s = pd.Series(path, index=idx)
    return pd.DataFrame({"open": s, "high": s, "low": s, "close": s, "volume": 1e6})


def _market(spy: list[tuple[str, float]], schx: list[tuple[str, float]]) -> dict[str, pd.DataFrame]:
    """Piecewise-constant price paths: [(from date, level), ...]."""
    def path(pts):
        out = pd.Series(np.nan, index=CAL)
        for d, v in pts:
            out[out.index >= pd.Timestamp(d)] = v
        return out.to_numpy()
    return {"SPY": _bars(path(spy), CAL), "SCHX": _bars(path(schx), CAL)}


def _spec(**params) -> VirtualSpec:
    return VirtualSpec(name="fwd_tlh_spy", strategy=TLH_SWAP, params={"start": str(START), **params},
                       symbols=["SPY", "SCHX"], lookback=800, start=START)


def _run(bars, through: date, spec=None, led=None):
    spec = spec or _spec()
    vcfg = VirtualConfig(start=START, strategies={spec.name: spec})
    return update_ledger(spec, led or new_ledger(spec, vcfg, START), FakeData(bars), CAL, through)


@pytest.mark.parametrize("params, msg", [
    ({}, "start"),
    ({"start": "2026-12-31", "primary": "SPY", "alternate": "SPY"}, "differ"),
    ({"start": "2026-12-31", "threshold": 0.0}, "threshold"),
    ({"start": "2026-12-31", "wash_days": 30}, "31"),
    ({"start": "2026-12-31", "weight": 1.5}, "leverage"),
    ({"start": "2026-12-31", "alternate": "VTI"}, "not in the entry's symbols"),
    ({"start": "2026-12-31", "lever": 2}, "unknown params"),
])
def test_rejects_bad_params(params, msg):
    with pytest.raises(ValueError, match=msg):
        TlhSwapAdapter(params, ["SPY", "SCHX"])


def test_registered_for_the_virtual_runner_as_a_tax_test():
    spec = _spec()
    assert isinstance(make_adapter(spec, LiveConfig(strategy=TLH_SWAP)), TlhSwapAdapter)
    assert entry_kind(spec) == "tax_test"


def test_harvests_at_5pct_below_cost_and_never_buys_back_within_31_days():
    # SPY bought at 100 (Jan 4 open); -6% on Jan 15 → harvest into SCHX at the Jan 18 open (100).
    # SCHX -6% on Jan 25 → its harvest back into SPY waits until SPY's loss sale is ≥ 31 days old (Feb 18 fill).
    bars = _market([("2026-12-01", 100.0), ("2027-01-15", 94.0)],
                   [("2026-12-01", 100.0), ("2027-01-25", 94.0)])
    led, res = _run(bars, date(2027, 3, 31))
    got = [(d["decision_date"], d["fill_date"], d["reason"], d["weights"]) for d in led["decisions"]]
    assert got == [("2026-12-31", "2027-01-04", "bootstrap", {"SPY": 1.0}),
                   ("2027-01-15", "2027-01-18", "rebalance_day", {"SCHX": 1.0}),
                   ("2027-02-17", "2027-02-18", "rebalance_day", {"SPY": 1.0})]
    assert (pd.Timestamp("2027-02-18") - pd.Timestamp("2027-01-18")).days == 31
    # the harvested losses are real, never washed (different funds, 31-day gaps), and short-term
    fills = res["fills"]
    t = AT.tax_position(fills, "2027-03-31", {"SPY": 94.0, "SCHX": 94.0})
    assert t["wash_disallowed"] == 0.0
    sold = [f for f in fills if f["side"] == "sell"]                  # whole positions, at the harvest fills
    assert [(f["date"], f["symbol"]) for f in sold] == [("2027-01-18", "SPY"), ("2027-02-18", "SCHX")]
    cost = {s: next(f["price"] for f in fills if f["side"] == "buy" and f["symbol"] == s) for s in ("SPY", "SCHX")}
    assert t["realized"]["ST"] == pytest.approx(sum(f["qty"] * (f["price"] - cost[f["symbol"]]) for f in sold))
    assert res["metrics"]["after_tax_return"] > res["metrics"]["return"]       # a loss is a tax saving
    # reported beside it (review 2026-12-29): the same book alone can use $3,000 of a net loss a year, not all of it
    m = res["metrics"]
    assert m["tax"]["due"] == pytest.approx(t["tax_due"], abs=0.01)                # frozen convention unchanged
    assert m["tax"]["due_netted"] == pytest.approx(t["tax_due_netted"], abs=0.01)
    assert m["tax"]["due"] < m["tax"]["due_netted"] < 0                             # smaller credit, still a credit
    assert m["return"] < m["after_tax_return_netted"] < m["after_tax_return"]
    assert m["tax"]["loss_carry"] == pytest.approx(t["loss_carry"], abs=0.01)


def _swap_day_bars():
    """SPY = SCHX: -6% on Jan 15; the swap's fill day (Jan 18) opens at 94 and closes +4%; flat after."""
    c = pd.Series(100.0, index=CAL)
    c[c.index >= "2027-01-15"] = 94.0
    c[c.index >= "2027-01-18"] = 94.0 * 1.04
    o = c.shift(1).fillna(100.0)
    b = pd.DataFrame({"open": o, "high": np.maximum(o, c), "low": np.minimum(o, c), "close": c, "volume": 1e6})
    return {"SPY": b, "SCHX": b.copy()}


def test_a_harvest_is_reinvested_at_the_same_open():
    """Prereg §4 (Amendment 1): sell one fund and buy the other at the SAME open. Identical funds, so any gap to plain
    SPY is the simulator: before the amendment the book sat ~99% in cash over the +4% swap day."""
    bars = _swap_day_bars()
    _, tlh = _run(bars, date(2027, 2, 26))
    plain_spec = VirtualSpec(name="plain", strategy="fixed_weights", params={"weights": {"SPY": 1.0}},
                             symbols=["SPY"], lookback=800, start=START)
    _, plain = _run(bars, date(2027, 2, 26), spec=plain_spec)
    swap = [f for f in tlh["fills"] if f["date"] == "2027-01-18"]
    sold = sum(f["qty"] * f["price"] for f in swap if f["side"] == "sell")
    bought = sum(f["qty"] * f["price"] for f in swap if f["side"] == "buy")
    assert {f["symbol"] for f in swap if f["side"] == "sell"} == {"SPY"}
    assert bought >= 0.975 * sold
    assert bought <= sold + 0.02 * 100_000                                    # never borrows (only the 1% cash buffer)
    assert tlh["metrics"]["return"] == pytest.approx(plain["metrics"]["return"], abs=0.0025)   # two 5 bp legs + dust


def test_only_tlh_ledgers_replay_with_the_post_open_leg(monkeypatch):
    """Amendment 1 touches no other virtual book: they keep `postopen=None` (their decisions' own setting)."""
    from alpha_bot.execution import virtual

    seen = []
    real = virtual.simulate_equity
    monkeypatch.setattr(virtual, "simulate_equity",
                        lambda *a, **k: seen.append(k.get("postopen")) or real(*a, **k))
    bars = _swap_day_bars()
    _run(bars, date(2027, 1, 29))
    assert seen and set(seen) == {True}
    seen.clear()
    _run(bars, date(2027, 1, 29), spec=VirtualSpec(name="plain", strategy="fixed_weights",
                                                   params={"weights": {"SPY": 1.0}}, symbols=["SPY"], lookback=800,
                                                   start=START))
    assert seen and set(seen) == {None}


def test_no_harvest_above_the_threshold_and_after_a_gain():
    bars = _market([("2026-12-01", 100.0), ("2027-01-15", 96.0), ("2027-02-01", 120.0), ("2027-03-01", 115.0)],
                   [("2026-12-01", 100.0)])
    led, _ = _run(bars, date(2027, 4, 30))
    assert [d["reason"] for d in led["decisions"]] == ["bootstrap"]           # -4%, then above cost: hold


def test_replay_is_the_same_on_every_run():
    """The adapter is stateless: a ledger built one run at a time equals one built in a single run."""
    bars = _market([("2026-12-01", 100.0), ("2027-01-15", 94.0), ("2027-03-10", 80.0)],
                   [("2026-12-01", 100.0), ("2027-01-25", 94.0), ("2027-04-01", 70.0)])
    one, _ = _run(bars, date(2027, 5, 28))
    led = None
    for through in (date(2027, 1, 15), date(2027, 1, 18), date(2027, 2, 26), date(2027, 4, 2), date(2027, 5, 28)):
        led, _ = _run(bars, through, led=led)
    assert led["decisions"] == one["decisions"]
    assert len(one["decisions"]) >= 4


def test_window_must_reach_back_to_start():
    a = TlhSwapAdapter({"start": "2026-12-31"}, ["SPY", "SCHX"])
    bars = {k: v.loc["2027-02-01":] for k, v in _market([("2026-12-01", 100.0)], [("2026-12-01", 100.0)]).items()}
    with pytest.raises(ValueError, match="reach back"):
        a.decide(bars, ["SPY", "SCHX"], pd.Timestamp("2027-03-01"), CAL, "SPY")


def test_prereg_config_text_parses_and_runs():
    """The `config/paper_slots.yml` entries proposed in the prereg are valid as written (the owner pastes them)."""
    import re
    from pathlib import Path

    import yaml

    from alpha_bot.execution.slots import DEFAULT_CONFIG, parse_slots

    root = Path(__file__).resolve().parents[1]
    text = (root / "research/prereg/fwd_tlh_2026-12.md").read_text()
    block = re.search(r"```yaml\n(.*?)```", text, re.S).group(1)
    entries = yaml.safe_load("\n".join(line[4:] for line in block.splitlines()))
    doc = yaml.safe_load(Path(DEFAULT_CONFIG).read_text())
    doc["virtual"]["strategies"].update(entries)
    v = parse_slots(doc).virtual
    tlh, plain = v.strategies["fwd_tlh_spy"], v.strategies["fwd_tlh_spy_plain"]
    assert tlh.start == START == plain.start and entry_kind(tlh) == "tax_test"
    a = make_adapter(tlh, LiveConfig(strategy=TLH_SWAP))
    assert (a.primary, a.alternate, a.threshold, a.wash_days) == ("SPY", "SCHX", 0.05, 31)
    bars = _market([("2026-12-01", 100.0), ("2027-01-15", 94.0)], [("2026-12-01", 100.0)])
    led, _ = _run(bars, date(2027, 2, 26), spec=tlh)
    assert [d["reason"] for d in led["decisions"]] == ["bootstrap", "rebalance_day"]
