"""Execution-path robustness (2026-11-18 batch): `get_orders` paging at a shared boundary timestamp (coverage
audit 2026-11 F2) and the fail-closed account pin (pre-flight 2026-11-02 L1)."""
from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import pytest
from test_execution import Sim, world  # noqa: F401 - pytest fixture re-used

import alpha_bot.execution.alpaca_broker as ab_mod
from alpha_bot.config import load_settings
from alpha_bot.execution import live as live_mod
from alpha_bot.execution.alpaca_broker import AlpacaBroker
from alpha_bot.execution.live import account_identity_problem

T0 = datetime(2026, 11, 2, 14, 30, tzinfo=UTC)


class _OrdersClient:
    """GET /v2/orders model: newest first (ties by id), `limit`, and an `until` bound that is exclusive or
    inclusive (Alpaca doesn't document which)."""

    def __init__(self, stamps: list[datetime], inclusive: bool) -> None:
        self.rows = [{"id": f"o{i:04d}", "client_order_id": f"c{i}", "symbol": "SPY", "side": "buy", "qty": "1",
                      "filled_qty": "0", "status": "new", "time_in_force": "opg",
                      "submitted_at": t.isoformat().replace("+00:00", "Z")} for i, t in enumerate(stamps)]
        self.inclusive, self.calls = inclusive, 0

    def get_orders(self, req) -> list[dict]:
        self.calls += 1
        if self.calls > 50:
            raise AssertionError("get_orders paging never advanced")
        rows = self.rows
        if req.until is not None:
            u = req.until

            def ok(r):
                t = datetime.fromisoformat(r["submitted_at"].replace("Z", "+00:00"))
                return t <= u if self.inclusive else t < u
            rows = [r for r in rows if ok(r)]
        rows = sorted(rows, key=lambda r: (r["submitted_at"], r["id"]), reverse=True)
        return rows[: req.limit]


def _broker(client) -> AlpacaBroker:
    return AlpacaBroker(load_settings({}), client=client, pace_per_min=None, sleep=lambda s: None)


@pytest.mark.parametrize("inclusive", [False, True])
def test_get_orders_keeps_orders_sharing_the_page_boundary_timestamp(monkeypatch, inclusive):
    monkeypatch.setattr(ab_mod, "ORDERS_PAGE", 5)
    # 3 newest, then 4 on one timestamp straddling the first page's end, then 3 older: 10 orders
    stamps = [T0 + timedelta(seconds=10 + i) for i in range(3)] + [T0] * 4 + \
             [T0 - timedelta(seconds=1 + i) for i in range(3)]
    c = _OrdersClient(stamps, inclusive)
    got = _broker(c).get_orders()
    assert sorted(o.id for o in got) == sorted(r["id"] for r in c.rows)
    assert len({o.id for o in got}) == len(got)                       # de-duplicated by id


@pytest.mark.parametrize("inclusive", [False, True])
def test_get_orders_terminates_when_a_full_page_shares_one_timestamp(monkeypatch, inclusive):
    monkeypatch.setattr(ab_mod, "ORDERS_PAGE", 5)
    c = _OrdersClient([T0] * 5 + [T0 - timedelta(seconds=1)] * 2, inclusive)
    got = {o.id for o in _broker(c).get_orders()}
    assert c.calls <= 5 and {f"o{i:04d}" for i in range(5)} <= got
    if not inclusive:                                                   # exclusive `until`: steps past T0
        assert {"o0005", "o0006"} <= got


def test_get_orders_single_short_page_is_one_call():
    c = _OrdersClient([T0 + timedelta(seconds=i) for i in range(3)], inclusive=False)
    assert len(_broker(c).get_orders()) == 3 and c.calls == 1


def test_account_pin_fails_closed():
    assert account_identity_problem("PA1", "PA1", "slot1") is None
    assert account_identity_problem(None, None, "slot1") is None       # unpinned (tests, ad-hoc runs)
    assert "no account_number" in account_identity_problem("PA1", None, "slot1")
    assert "no account_number" in account_identity_problem("PA1", "", "slot1")
    assert "PA2" in account_identity_problem("PA1", "PA2", "slot1")


def test_every_configured_slot_is_pinned_so_failing_closed_cannot_stop_one():
    from alpha_bot.execution.slots import load_slots

    slots = load_slots().slots
    assert len(slots) >= 9 and all(s.account for s in slots.values())


def test_sic2_major_group():
    from alpha_bot.execution.safeguards import sic2

    got = (sic2(7372), sic2("2834"), sic2(100), sic2(None), sic2("x"), sic2(0))
    assert got == ("73", "28", "01", None, None, None)


def test_sector_concentration_is_log_only_and_none_without_codes():
    from alpha_bot.execution.safeguards import check_sector_concentration

    assert check_sector_concentration({"SPY": 1.0}, None) is None
    assert check_sector_concentration({"SPY": 1.0}, {"SPY": None}) is None
    t = {f"S{i}": 0.02 for i in range(50)}
    ok = check_sector_concentration(t, {f"S{i}": (7372 if i < 18 else 2000 + 100 * (i % 20)) for i in range(50)})
    assert ok.ok and ok.action == "none" and "SIC 73: 36.0%" in ok.detail          # slot3 today: 36%
    hi = check_sector_concentration(t, {f"S{i}": (7372 if i < 25 else 2834) for i in range(50)})
    assert not hi.ok and hi.action == "none" and "50.0%" in hi.detail


def test_sector_concentration_never_changes_orders(world, tmp_path, monkeypatch):  # noqa: F811
    """A fully concentrated book trades exactly as without SIC codes; the report carries the failed LOG check."""
    base = Sim(world, tmp_path / "a")
    r0 = base.run(date(2026, 11, 2))
    orig = live_mod.BarAdapter.decide
    monkeypatch.setattr(live_mod.BarAdapter, "decide",
                        lambda self, *a, **k: replace(orig(self, *a, **k), sectors={s: 7372 for s in world}))
    sim = Sim(world, tmp_path / "b")
    r1 = sim.run(date(2026, 11, 2))
    assert r0["status"] == r1["status"] == "ok"
    key = [(o.symbol, o.side, o.qty) for o in base.broker.submitted]
    assert key and key == [(o.symbol, o.side, o.qty) for o in sim.broker.submitted]
    sc = [c for c in r1["checks"] if c["name"] == "sector_concentration"]
    assert sc and not sc[0]["ok"] and sc[0]["action"] == "none"
    assert not [c for c in r0["checks"] if c["name"] == "sector_concentration"]


# ====================================================================== raise_cash_plan on a bad close (2026-12-20)
def test_raise_cash_plan_skips_a_nan_or_non_positive_close_and_sells_the_rest():
    """Bug D: `nan <= 0` is False, so a NaN close reached `math.ceil(nan)` and the overdraft cure crashed. A holding
    without a finite positive close is skipped; the others raise the cash, largest value first."""
    from alpha_bot.core.types import Side
    from alpha_bot.execution.rebalance import raise_cash_plan

    nan, inf = float("nan"), float("inf")
    plan = raise_cash_plan({"A": 10.0, "B": 5.0}, {"A": nan, "B": 100.0}, -200.0, 1000.0)
    assert [(o.symbol, o.side, o.qty) for o in plan.orders] == [("B", Side.SELL, 3.0)] and not plan.notes
    plan = raise_cash_plan({"A": 10.0, "B": 5.0, "C": 50.0, "D": 9.0, "E": 4.0},
                           {"A": nan, "B": 100.0, "C": inf, "D": -5.0, "E": 300.0}, -200.0, 1000.0)
    assert [(o.symbol, o.qty) for o in plan.orders] == [("E", 1.0)]         # E ($1,200) before B ($500)


def test_raise_cash_plan_reports_the_shortfall_when_only_unpriced_holdings_are_left():
    from alpha_bot.execution.rebalance import raise_cash_plan

    plan = raise_cash_plan({"A": 10.0, "B": 1.0}, {"A": float("nan"), "B": 100.0}, -200.0, 1000.0)
    assert [(o.symbol, o.qty) for o in plan.orders] == [("B", 1.0)]
    assert any("can't cover the overdraft (short by $110)" in n for n in plan.notes)
    plan = raise_cash_plan({"A": 10.0}, {"A": float("nan")}, -200.0, 1000.0)
    assert plan.orders == [] and any("short by $205" in n for n in plan.notes)
