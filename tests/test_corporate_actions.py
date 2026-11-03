"""Corporate actions on held symbols in the trading engine (execution/corpactions.py, ISSUES.md "Paper vs live"
item 2). Alpaca PAPER applies no split or merger; a live account does. FakeBroker = paper (shares never split)."""
from __future__ import annotations

from datetime import date, datetime, time

import pandas as pd
import pytest
from test_execution import NY, Sim, world  # noqa: F401 - pytest fixture re-used

from alpha_bot.core.types import Account, Position
from alpha_bot.execution import corpactions as ca
from alpha_bot.execution.base import AssetInfo, BrokerError
from alpha_bot.execution.live import LiveEngine
from alpha_bot.execution.rebalance import RebalanceConfig, plan_rebalance
from alpha_bot.execution.safeguards import SafeguardConfig
from alpha_bot.strategies.signal import SignalStrategy, register_signal

D1, D2, EX, D4, D5 = date(2026, 11, 2), date(2026, 11, 3), date(2026, 11, 4), date(2026, 11, 5), date(2026, 11, 6)


@register_signal
class _TestCaHold(SignalStrategy):
    """Test-only: 40% AAA + 40% BBB, re-balanced every session."""
    name = "test_ca_hold"
    rebalance = "daily"
    default_params = {}

    def weights(self, data, fundamentals=None):
        w = pd.DataFrame(0.0, index=data.index, columns=data.symbols)
        w["AAA"], w["BBB"] = 0.4, 0.4
        return w


def _adjusted(bars: dict, sym: str, ratio: float) -> dict:
    """The bar history after a `ratio`-for-1 split of `sym` (adjusted: every bar on the post-split basis)."""
    out = dict(bars)
    df = bars[sym].copy()
    for c in ("open", "high", "low", "close"):
        df[c] = df[c] / ratio
    df["volume"] = df["volume"] * ratio
    out[sym] = df
    return out


def _sim(world, tmp_path) -> Sim:  # noqa: F811
    sim = Sim(world, tmp_path, strategy="test_ca_hold", symbols=["AAA", "BBB"],
              safeguards=SafeguardConfig(max_stock_weight=0.5))     # stand-ins for slot5's leveraged ETFs
    assert sim.run(D1)["status"] == "ok"
    sim.trade_day(D1)
    assert sim.run(D2)["status"] == "ok"
    sim.trade_day(D2)
    return sim


def _split(sim: Sim, ratio: float, lookup_works: bool = True) -> float:
    """AAA splits `ratio`-for-1 with ex-date EX; paper keeps the share count. Returns the shares held."""
    sim.bars = _adjusted(sim.bars, "AAA", ratio)
    sim.data.bars = sim.bars
    sim.data.splits = [{"symbol": "AAA", "ex_date": EX, "ratio": ratio}]
    if not lookup_works:
        sim.data.split_fail = [RuntimeError("corporate-actions API down")] * 50
    return sim.broker.qty["AAA"]


def _qty(rep: dict, sym: str, side: str) -> float:
    return sum(o["qty"] for o in rep["orders"] if o["symbol"] == sym and o["side"] == side)


# ------------------------------------------------------------------ (a) forward split on paper
def test_forward_split_paper_no_spurious_buy(world, tmp_path):  # noqa: F811
    sim = _sim(world, tmp_path)
    held = _split(sim, 2.0)
    rep = sim.run(EX)                                     # ex-date morning: AAA frozen for the day, owed booked
    assert rep["status"] == "ok", rep["checks"]
    assert any(c["name"] == "split_ex_date" and c["symbol"] == "AAA" for c in rep["checks"])
    assert _qty(rep, "AAA", "buy") == 0 and _qty(rep, "AAA", "sell") == 0
    assert sim.state()["corporate"]["paper_splits"]["owed"]["AAA"] == pytest.approx(held)
    assert any("paper split booked" in a for a in rep["alerts"])
    assert rep["corporate_actions"]["equity_adj"] == pytest.approx(0.0, abs=1.0)   # pre-open: paper's mark is full
    sim.trade_day(EX)                                     # paper marks the unsplit shares at the post-split price
    rep = sim.run(D4)
    assert rep["status"] == "ok", rep["checks"]
    assert _qty(rep, "AAA", "buy") < 0.05 * held, rep["orders"]     # live-equivalent: 2 x held, at target
    assert sim.broker.qty["AAA"] == pytest.approx(held)
    assert rep["corporate_actions"]["sell_caps"] == {"AAA": pytest.approx(held)}


def test_ex_date_symbol_keeps_broker_mark_even_on_unadjusted_bars(world, tmp_path):  # noqa: F811
    """Review 2026-11-03 #1: on the ex-date morning the bars may still be on the pre-split basis; the frozen symbol
    must keep the broker's mark (equity_adj 0), else the other names are sized on equity inflated by the position."""
    sim = _sim(world, tmp_path)
    sim.data.splits = [{"symbol": "AAA", "ex_date": EX, "ratio": 2.0}]       # bars NOT adjusted yet
    rep = sim.run(EX)
    assert rep["status"] == "ok", rep["checks"]
    assert rep["corporate_actions"]["equity_adj"] == pytest.approx(0.0, abs=1.0)
    assert _qty(rep, "AAA", "buy") == 0 and _qty(rep, "AAA", "sell") == 0


def test_forward_split_lookup_failure_behaves_as_before(world, tmp_path):  # noqa: F811
    """Fail safe: the lookup fails, nothing is booked, the engine trades the paper position as it always did
    (here: a buy of about the shares paper didn't create, the failure mode the ledger removes)."""
    sim = _sim(world, tmp_path)
    held = _split(sim, 2.0, lookup_works=False)
    r1 = sim.run(EX)
    assert r1["status"] == "ok" and "corporate" not in sim.state()
    assert any("split lookup failed" in n for n in r1["notes"])
    sim.trade_day(EX)
    r2 = sim.run(D4)
    assert _qty(r1, "AAA", "buy") + _qty(r2, "AAA", "buy") > 0.5 * held


# ------------------------------------------------------------------ (b) reverse split on paper
def test_reverse_split_paper_never_sells_phantom_shares(world, tmp_path):  # noqa: F811
    sim = _sim(world, tmp_path)
    held = _split(sim, 0.1)                               # 1-for-10: paper keeps 10x the shares a live account has
    assert sim.run(EX)["status"] == "ok"
    sim.trade_day(EX)                                     # paper equity jumps by ~9x the AAA position (fake)
    rep = sim.run(D4)
    assert rep["status"] == "ok", rep["checks"]
    assert _qty(rep, "AAA", "sell") < 0.05 * held, rep["orders"]
    assert _qty(rep, "BBB", "buy") * sim.close_of(D4)["BBB"] < 2_000, "fake money must not be invested"
    assert sim.state()["corporate"]["paper_splits"]["owed"]["AAA"] == pytest.approx(-0.9 * held)


def test_reverse_split_without_ledger_trades_the_fake_value(world, tmp_path):  # noqa: F811
    sim = _sim(world, tmp_path)
    held = _split(sim, 0.1, lookup_works=False)
    sim.run(EX)
    sim.trade_day(EX)
    rep = sim.run(D4)
    assert rep["status"] == "aborted" or _qty(rep, "AAA", "sell") > 0.5 * held


def test_split_view_never_sells_more_than_the_broker_holds():
    owed = {"AAA": 100.0}                                  # 2:1 forward split paper didn't apply
    v = ca.planning_view({"AAA": 100.0, "BBB": 10.0}, {"AAA": 50.0, "BBB": 100.0}, owed, set(),
                         marks={"AAA": 5_000.0, "BBB": 1_000.0})
    assert v.positions["AAA"] == 200 and v.equity_adj == pytest.approx(5_000.0) and v.sell_caps == {"AAA": 100.0}
    plan = plan_rebalance({}, v.positions, {"AAA": 50.0, "BBB": 100.0}, 20_000.0, 14_000.0,
                          cfg=RebalanceConfig(band=0.0), sell_caps=v.sell_caps)
    sells = {o.symbol: o.qty for o in plan.orders}
    assert sells["AAA"] == pytest.approx(100.0) and sells["BBB"] == pytest.approx(10.0)


def test_split_ledger_books_once_and_settles():
    led: dict = {}
    sp = [{"symbol": "AAA", "ex_date": EX, "ratio": 2.0}]
    assert ca.book_splits(led, {"AAA": 10.0}, sp, D2, EX, set())
    assert ca.book_splits(led, {"AAA": 10.0}, sp, D2, D4, set()) == []          # never twice
    assert led["owed"] == {"AAA": 10.0}
    assert ca.book_splits({}, {"AAA": 10.0}, sp, EX, D4, set()) == []           # ex-date before the window
    applied: dict = {}
    ca.book_splits(applied, {"AAA": 20.0}, sp, D2, EX, {"AAA"})                 # the broker applied it
    assert applied["owed"] == {}
    ca.settle(led, {"AAA": 0.0}, set())
    assert led["owed"] == {}                                                    # position gone: written off


# ------------------------------------------------------------------ (c) dead position (merger / delisting)
def test_dead_position_frozen_alerted_once_rest_of_slot_trades(world, tmp_path):  # noqa: F811
    sim = _sim(world, tmp_path)
    sim.broker.assets = {"AAA": AssetInfo("AAA", False, False, "AAA Inc", "inactive"),
                         "BBB": AssetInfo("BBB", True, True, "BBB Inc"), "SPY": AssetInfo("SPY", True, True, "SPY ETF")}
    sim.broker.cash += 30_000                                # both names now under target: BBB must still be bought
    rep = sim.run(EX)
    assert rep["status"] == "ok", rep["checks"]
    assert _qty(rep, "AAA", "buy") == 0 and _qty(rep, "AAA", "sell") == 0
    assert _qty(rep, "BBB", "buy") > 0
    assert sum("AAA: held but" in a for a in rep["alerts"]) == 1
    assert rep["corporate_actions"]["dead"] == {"AAA": "asset not tradable"}
    sim.trade_day(EX)
    sim.broker.cash += 30_000
    rep = sim.run(D4)
    assert rep["status"] == "ok" and _qty(rep, "AAA", "buy") == 0 and _qty(rep, "BBB", "buy") > 0
    assert not any("AAA: held but" in a for a in rep["alerts"]), "alerted once, not every run"


def test_asset_rejection_skips_only_that_symbol(world, tmp_path):  # noqa: F811
    sim = _sim(world, tmp_path)
    sim.broker.cash += 30_000
    real = sim.broker.submit_order

    def submit(order):
        if order.symbol == "BBB":
            raise BrokerError('{"code":42210000,"message":"asset \\"BBB\\" is not active"}', 422)
        return real(order)

    sim.broker.submit_order = submit
    rep = sim.run(EX)
    assert rep["status"] == "ok", rep.get("error")
    assert "BBB" in rep["asset_rejected"] and _qty(rep, "AAA", "buy") > 0
    assert any(o.symbol == "AAA" for o in sim.broker.submitted if "-20261104-" in o.client_order_id)
    assert sum("BBB: order" in a for a in rep["alerts"]) == 1


# ------------------------------------------------------------------ (d) symbol change / merger on a LIVE account
def _live_run(sim: Sim, d: date) -> dict:
    """The engine against a broker that reports paper=False (a live account applies corporate actions)."""
    sim.broker.now = datetime.combine(d, time(9, 0), NY)
    eng = LiveEngine(sim.cfg(), sim.broker, sim.data, log=None)
    sim.broker.paper = False
    try:
        return eng.run()
    finally:
        del sim.broker.paper


def test_live_symbol_change_accepted_by_reconciliation_not_a_slot_halt(world, tmp_path):  # noqa: F811
    sim = _sim(world, tmp_path)
    q = sim.broker.qty.pop("AAA")                           # the live broker renamed AAA -> AAAX (same shares)
    sim.broker.qty["AAAX"] = q
    sim.broker.prices["AAAX"] = sim.broker.prices["AAA"]
    rep = _live_run(sim, EX)
    assert rep["status"] == "halted"                        # no corporate action in the feed: halts as before
    sim.data.ca = {"AAA", "AAAX"}
    rep = _live_run(sim, EX)
    assert rep["status"] != "halted", rep["checks"]
    assert any(c["name"] == "reconcile_corporate_action" for c in rep["checks"])
    assert any("accepted: corporate action" in a for a in rep["alerts"])


def test_live_forward_split_applied_by_broker_books_nothing(world, tmp_path):  # noqa: F811
    sim = _sim(world, tmp_path)
    held = _split(sim, 2.0)
    sim.broker.qty["AAA"] = 2 * held                        # live: the broker split the shares
    rep = _live_run(sim, EX)
    assert rep["status"] == "ok", rep["checks"]
    assert any(c["name"] == "reconcile_split" for c in rep["checks"])
    assert "paper_splits" not in sim.state().get("corporate", {})
    sim.trade_day(EX)
    rep = _live_run(sim, D4)
    assert rep["status"] == "ok" and _qty(rep, "AAA", "buy") < 0.05 * held and _qty(rep, "AAA", "sell") < 0.05 * held


def test_no_corporate_action_is_identical_to_the_old_engine(world, tmp_path):  # noqa: F811
    """No event: the same orders, report and state as an engine whose data source has no split lookup at all."""
    import json

    class OldData:
        def __init__(self, d):
            self.d = d

        def __getattr__(self, k):
            if k == "split_actions":
                raise AttributeError(k)
            return getattr(self.d, k)

    a, b = _sim(world, tmp_path / "a"), _sim(world, tmp_path / "b")
    b.data = OldData(b.data)
    for sim in (a, b):
        sim.broker.cash += 25_000
    ra, rb = _live_run(a, EX), _live_run(b, EX)
    assert [(o["symbol"], o["side"], o["qty"]) for o in ra["orders"]] == \
        [(o["symbol"], o["side"], o["qty"]) for o in rb["orders"]] != []
    assert "corporate_actions" not in ra and "corporate" not in a.state()
    sa, sb = a.state(), b.state()
    for s in (sa, sb):
        for k in ("alerts", "baseline", "start"):
            s.pop(k, None)
    assert json.dumps(sa["last_target"], sort_keys=True) == json.dumps(sb["last_target"], sort_keys=True)


# ------------------------------------------------------------------ monitor: one paper split is not a slot HALT
class _MonData:
    def __init__(self, split: dict[str, float], raw: dict[str, float]):
        self.r = {"split": split, "raw": raw}

    def daily_bars(self, symbols, start, end, adjustment="all"):
        idx = pd.DatetimeIndex([pd.Timestamp(EX) - pd.Timedelta(days=1), pd.Timestamp(EX)])
        return {s: pd.DataFrame({"close": [100.0, 100.0 * (1 + self.r[adjustment][s])]}, index=idx)
                for s in symbols}


def test_monitor_paper_split_is_log_not_halt():
    from alpha_bot.monitor.run import equity_check

    # AAA 2:1 on paper: 100 unsplit shares now at $50; equity 100k -> 95k; split-adjusted AAA return ~0
    acct = Account(equity=95_000.0, cash=50_000.0, buying_power=50_000.0, last_equity=100_000.0)
    pos = {"AAA": Position("AAA", 100.0, 5_000.0), "BBB": Position("BBB", 400.0, 40_000.0)}
    data = _MonData({"AAA": 0.0, "BBB": 0.0}, {"AAA": -0.5, "BBB": 0.0})
    split = {"AAA": 0.0, "BBB": 0.0}
    live = equity_check(acct, pos, data, EX, split, paper=False)
    assert live and live[0].tier == "HALT_SAFE"                      # live: unchanged
    paper = equity_check(acct, pos, data, EX, split, paper=True)
    assert paper and paper[0].tier == "LOG" and "paper split" in paper[0].detail
    other = equity_check(acct, pos, _MonData(split, split), EX, split, paper=True)
    assert other[0].tier == "HALT_SAFE"                              # raw doesn't explain it either: still a halt
