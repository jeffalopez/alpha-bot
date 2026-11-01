# ruff: noqa: F811 - the `world` fixture is imported from the suite it extends
"""Day-trade lab branches the 2026-11 coverage audit found untested (reports/quality/coverage_2026-11.md):
an exit whose submission timed out but landed (must not be sold twice), a lot the broker no longer holds,
a residual position next to a working entry, and parameter validation. Offline (FakeBroker)."""
from __future__ import annotations

from datetime import timedelta

import pytest
from test_daylab import EST_DAY, P, _enter_and_fill, ny, utc, world  # noqa: F401 - fixture re-used

from alpha_bot.execution.base import BrokerError
from alpha_bot.execution.daylab import LabParams, Sleeve

NXT = EST_DAY + timedelta(days=1)


def _sold(b) -> float:
    return sum(o["qty"] for o in b.orders.values() if o["side"] == "sell" and o["status"] not in ("canceled",
                                                                                                   "rejected"))


def test_exit_that_timed_out_but_landed_is_never_sold_twice(world):
    """Bug (2026-11): a sell whose submission raised BrokerError after the broker accepted it was stored as
    status "error" and never looked up again, so the 09:15 retry placed a second sell for the same lot
    (a new leg id) and the account could end short."""
    b, data, lab = world
    _enter_and_fill(b, lab)
    held = b.qty["QQQ"]
    real = b.submit_order

    def lands_then_times_out(order):
        real(order)
        raise BrokerError("read timeout", None)

    b.submit_order = lands_then_times_out
    b.now = utc(NXT, 13, 50)                         # 08:50 EST
    lab.run()
    b.submit_order = real
    assert _sold(b) == held
    b.now = utc(NXT, 14, 15)                         # 09:15 EST retry, before the open
    rep = lab.run()
    assert _sold(b) == held, f"sold {_sold(b)} of {held}: a landed exit was placed again"
    assert not [o for o in rep.get("orders", []) if o["side"] == "sell"]


def test_exit_marked_failed_is_rechecked_by_the_next_run(world):
    """Same race, but the confirming lookup also fails: the next run's refresh must adopt the landed order."""
    b, data, lab = world
    _enter_and_fill(b, lab)
    held = b.qty["QQQ"]
    real_submit, real_lookup = b.submit_order, b.get_order_by_client_id
    just_sent: set[str] = set()

    def lands_then_times_out(order):
        real_submit(order)
        just_sent.add(order.client_order_id)
        raise BrokerError("read timeout", None)

    def lookup(cid):
        if cid in just_sent:                           # the confirming lookup right after the timeout fails too
            just_sent.discard(cid)
            raise BrokerError("lookup 503", 503)
        return real_lookup(cid)

    b.submit_order, b.get_order_by_client_id = lands_then_times_out, lookup
    b.now = utc(NXT, 13, 50)
    rep = lab.run()
    assert any(e["kind"] == "submit_failed" for e in rep["events"])
    b.submit_order, b.get_order_by_client_id = real_submit, real_lookup
    b.now = utc(NXT, 14, 15)
    lab.run()
    assert _sold(b) == held, "a failed-looking exit that had landed was sold again"


def test_lot_missing_at_the_broker_is_alerted_not_sold(world):
    b, data, lab = world
    _enter_and_fill(b, lab)
    b.qty.pop("QQQ")                                 # the position vanished (manual close, broker issue)
    b.now = ny(NXT, 8, 50)
    rep = lab.run()
    assert {e["kind"] for e in rep["events"]} >= {"lot_not_at_broker", "reconcile_mismatch"}
    assert not [o for o in b.submitted if o.side.value == "sell"]


def test_residual_not_sold_while_an_entry_for_it_is_working(world):
    b, data, lab = world
    lab.run()                                        # CLS entries working (not filled yet)
    b.qty["QQQ"] = 5.0                               # a stray position in the same symbol
    b.now = ny(EST_DAY, 15, 45)
    n = len(b.submitted)
    lab.run()
    assert not [o for o in b.submitted[n:] if o.side.value == "sell"], "sold a symbol with a working entry"


@pytest.mark.parametrize("kw, msg", [
    (dict(sleeves=()), "no sleeves"),
    (dict(sleeves=(Sleeve("a", "overnight_hold", "QQQ", 0.3), Sleeve("a", "overnight_hold", "SPY", 0.3))),
     "duplicate"),
    (dict(sleeves=(Sleeve("a", "overnight_hold", "QQQ", 0.0),)), "fraction"),
    (dict(sleeves=(Sleeve("a", "overnight_hold", "QQQ", float("nan")),)), "fraction"),
    (dict(quantile=1.0), "threshold"),
    (dict(min_periods=10), "threshold"),
    (dict(submit_cutoff_offset_min=5), "offsets"),
    (dict(capital_cap=0), "capital_cap"),
])
def test_lab_params_validation(kw, msg):
    p = LabParams(**{**{"sleeves": P.sleeves}, **kw})
    with pytest.raises(ValueError, match=msg):
        p.validate()
