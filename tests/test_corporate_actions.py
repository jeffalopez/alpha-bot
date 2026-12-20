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
    """Fail safe: the lookup fails, nothing is booked, the engine sees the unsplit paper position at half its
    value (the failure mode the ledger removes): it either buys about the shares paper didn't create, or the
    turnover bug guard aborts that rebalance. Since the one-price-time fix (2026-11-18) the ex-date morning is
    valued at the adjusted close, exactly as the old engine valued it the day after, so here the guard aborts."""
    sim = _sim(world, tmp_path)
    held = _split(sim, 2.0, lookup_works=False)
    r1 = sim.run(EX)
    assert "corporate" not in sim.state()
    assert any("split lookup failed" in n for n in r1["notes"])
    sim.trade_day(EX)
    r2 = sim.run(D4)
    assert "corporate" not in sim.state()
    for r in (r1, r2):
        assert r["status"] == "ok" or (r["status"] == "aborted" and any(
            c["name"] == "turnover" and not c["ok"] for c in r["checks"])), r["checks"]
    bought = _qty(r1, "AAA", "buy") + _qty(r2, "AAA", "buy")
    assert bought > 0.5 * held or {r1["status"], r2["status"]} == {"aborted"}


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


def _dead_unmarked(world, tmp_path, **cfg):  # noqa: F811
    """AAA is held, dead (inactive asset) and the broker reports no market value for it (alpaca: null)."""
    sim = _sim(world, tmp_path)
    sim.cfg_kw.update(cfg)
    sim.broker.assets = {"AAA": AssetInfo("AAA", False, False, "AAA Inc", "inactive"),
                         "BBB": AssetInfo("BBB", True, True, "BBB Inc"), "SPY": AssetInfo("SPY", True, True, "SPY ETF")}
    sim.broker.cash += 80_000                                # BBB is under target even with AAA counted as $0
    real = sim.broker.get_positions
    sim.broker.get_positions = lambda: {s: Position(s, p.qty, None if s == "AAA" else p.market_value)
                                        for s, p in real().items()}
    return sim


def test_unmarked_dead_position_does_not_crash_the_run(world, tmp_path):  # noqa: F811
    sim = _dead_unmarked(world, tmp_path)
    rep = sim.run(EX)
    assert rep["status"] == "ok", rep.get("error") or rep["checks"]
    assert _qty(rep, "AAA", "buy") == 0 and _qty(rep, "AAA", "sell") == 0 and _qty(rep, "BBB", "buy") > 0


def test_unmarked_position_under_a_capital_cap_holds_new_buys(world, tmp_path):  # noqa: F811
    """A capital cap can't be evaluated when a held position has no value (no usable close, no broker mark): it
    counted as $0, so the capped equity was understated by exactly that position. Fail closed: no buys."""
    sim = _dead_unmarked(world, tmp_path, capital_cap=150_000.0)
    n = len(sim.broker.submitted)
    rep = sim.run(EX)
    assert rep["status"] == "aborted", rep.get("error") or rep["checks"]
    bad = [c for c in rep["checks"] if c["name"] == "capital_cap_unmarked"]
    assert bad and "AAA" in bad[0]["detail"] and len(sim.broker.submitted) == n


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
    sim.data.actions = [{"kind": "exchange", "old": "AAA", "new": "AAAX", "ratio": 2.0}]
    assert _live_run(sim, EX)["status"] == "halted"         # the feed says 2 per share, the broker has 1: halt
    sim.data.actions = [{"kind": "exchange", "old": "AAA", "new": "AAAX", "ratio": 1.0}]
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


def test_any_size_mismatch_on_a_split_symbol_still_halts(world, tmp_path):  # noqa: F811
    """Review 2026-11-02 #5: a split in the feed used to excuse a mismatch of any size (paper too)."""
    def run(name: str, ratio_held: float, live: bool) -> dict:
        sim = _sim(world, tmp_path / name)
        sim.data.actions = [{"kind": "split", "old": "AAA", "new": "AAA", "ratio": 1.25}]
        sim.broker.qty["AAA"] = sim.broker.qty["AAA"] * ratio_held - 0.5
        return _live_run(sim, EX) if live else sim.run(EX)

    assert run("paper", 1.25, False)["status"] == "halted"      # a 5-for-4 (not a "clean" ratio): paper never
    rep = run("live", 1.25, True)                                # applies a split; live does (fraction in cash)
    assert rep["status"] != "halted" and any(c["name"] == "reconcile_corporate_action" for c in rep["checks"])
    assert run("wrong", 1.3, True)["status"] == "halted"         # live, but not the feed's ratio


def test_explain_mismatches_rules():
    ex = ca.explain_mismatches
    cash = ex({"AAA": (100.0, 0.0)}, {"AAA": 100.0}, [{"kind": "exchange", "old": "AAA", "new": None,
                                                       "ratio": None}], paper=False)
    assert set(cash) == {"AAA"}
    assert ex({"AAA": (100.0, 40.0)}, {"AAA": 100.0}, [{"kind": "exchange", "old": "AAA", "new": None,
                                                        "ratio": None}], paper=False) == {}   # not vanished
    merger = [{"kind": "exchange", "old": "AAA", "new": "ZZZ", "ratio": 0.5}]
    assert set(ex({"AAA": (100.0, 0.0), "ZZZ": (10.0, 60.0)}, {"AAA": 100.0, "ZZZ": 10.0}, merger, False)) \
        == {"AAA", "ZZZ"}                                   # the acquirer grew by 100 x 0.5
    assert ex({"AAA": (100.0, 0.0), "ZZZ": (10.0, 90.0)}, {"AAA": 100.0, "ZZZ": 10.0}, merger, False) == {}
    assert ex({"AAA": (100.0, 0.0)}, {"AAA": 100.0}, merger, False) == {}     # nothing received: halt
    no_ratio = [{"kind": "exchange", "old": "AAA", "new": "ZZZ", "ratio": None}]
    assert ex({"AAA": (100.0, 0.0), "ZZZ": (0.0, 50.0)}, {"AAA": 100.0}, no_ratio, False) == {}
    spin = [{"kind": "spin_off", "old": "AAA", "new": "NEW", "ratio": 0.25}]
    assert set(ex({"NEW": (0.0, 25.0)}, {"AAA": 100.0}, spin, False)) == {"NEW"}
    assert ex({"NEW": (0.0, 70.0)}, {"AAA": 100.0}, spin, False) == {}
    split = [{"kind": "split", "old": "AAA", "new": "AAA", "ratio": 2.0}]
    assert ex({"AAA": (101.0, 202.0)}, {"AAA": 101.0}, split, paper=True) == {}
    assert set(ex({"AAA": (101.0, 202.0)}, {"AAA": 101.0}, split, paper=False)) == {"AAA"}


def test_parse_position_actions():
    from alpha_bot.data.corporate_actions import parse_position_actions

    got = parse_position_actions({"corporate_actions": {
        "forward_splits": [{"symbol": "AAA", "old_rate": 2, "new_rate": 3}],
        "reverse_splits": [{"symbol": "RRR", "old_rate": 10, "new_rate": 1}],
        "name_changes": [{"old_symbol": "OLD", "new_symbol": "NEWN"}],
        "stock_mergers": [{"acquirer_symbol": "ACQ", "acquirer_rate": 0.5, "acquiree_symbol": "TGT",
                           "acquiree_rate": 1}],
        "cash_mergers": [{"acquirer_symbol": "ZZZ", "acquiree_symbol": "BBB", "rate": 40}],
        "spin_offs": [{"source_symbol": "CCC", "source_rate": 4, "new_symbol": "SPN", "new_rate": 1}]}})
    assert {(a["kind"], a["old"], a["new"], a["ratio"]) for a in got} == {
        ("split", "AAA", "AAA", 1.5), ("split", "RRR", "RRR", 0.1), ("exchange", "OLD", "NEWN", 1.0),
        ("exchange", "TGT", "ACQ", 0.5), ("exchange", "BBB", None, None), ("spin_off", "CCC", "SPN", 0.25)}


# ------------------------------------------------------------------ overdraft cure vs frozen names (review #4)
def test_raise_cash_sells_a_data_frozen_name_but_never_a_dead_one(world, tmp_path):  # noqa: F811
    """A held name frozen only for its data (here: stale bars) is still sold to cure an overdraft, as before the
    corporate-action change; a dead (not tradable) one never is."""
    for dead in (False, True):
        stale = world["AAA"].loc[:pd.Timestamp(D1) - pd.Timedelta(days=10)].copy()        # CCC's bars stopped
        sim = Sim(dict(world), tmp_path / str(dead), strategy="test_ca_hold", symbols=["AAA", "BBB"],
                  safeguards=SafeguardConfig(max_stock_weight=0.5))
        sim.data.bars = {**world, "CCC": stale}
        sim.broker.qty["CCC"] = 2000.0                       # a big leftover holding: frozen (stale), never traded
        sim.broker.prices["CCC"] = float(stale["close"].iloc[-1])
        for d in (D1, D2):
            assert sim.run(d)["status"] == "ok"
            sim.trade_day(d)
        assert sim.broker.qty["CCC"] == 2000.0
        sim.broker.cash = -0.02 * sim.broker.equity()
        if dead:
            sim.broker.assets = {s: AssetInfo(s, s != "CCC", True, f"{s} Inc", "active" if s != "CCC" else
                                              "inactive") for s in ("AAA", "BBB", "CCC", "SPY")}
        rep = sim.run(EX)
        assert rep.get("trade_reason") == "raise_cash" and rep["status"] == "ok", rep["checks"]
        assert any(c["symbol"] == "CCC" and not c["ok"] for c in rep["checks"])      # frozen either way
        sold = {o["symbol"] for o in rep["orders"] if o["side"] == "sell"}
        assert ("CCC" in sold) is (not dead), rep["orders"]
        assert sold, "the overdraft is still cured from the tradable names"


# ------------------------------------------------------------------ one order's own rejection (review 2026-12-20)
def _reject(sim: Sim, sym: str, text: str, code: int) -> None:
    real = sim.broker.submit_order

    def submit(order):
        if order.symbol == sym:
            raise BrokerError(text, code)
        return real(order)

    sim.broker.submit_order = submit


def _first_buy(world, tmp_path) -> tuple[Sim, str, str]:  # noqa: F811
    """A slot about to buy both names; returns (sim, the symbol whose order goes out first, the other)."""
    sim = _sim(world, tmp_path)
    sim.broker.cash += 30_000
    plan = sim.run(EX, execute=False)
    syms = list(dict.fromkeys(o["symbol"] for o in plan["orders"] if o["side"] == "buy"))
    assert sorted(syms) == ["AAA", "BBB"]
    return sim, syms[0], syms[1]


def test_one_orders_own_422_rejection_does_not_stop_the_other_orders(world, tmp_path):  # noqa: F811
    """Bug C: a 422 about ONE order (here its price increment) stopped every later order, and every same-morning
    rerun rebuilt the same list and stopped at the same symbol, so the other legs never went out."""
    sim, bad, good = _first_buy(world, tmp_path)
    _reject(sim, bad, '{"code":42210000,"message":"invalid limit_price 80.123. sub-penny increment does not '
                      'fulfill minimum pricing criteria"}', 422)
    rep = sim.run(EX)
    assert rep["status"] == "ok", rep.get("error")
    assert list(rep["order_rejected"]) == [bad] and "asset_rejected" not in rep
    assert any(o.symbol == good for o in sim.broker.submitted if "-20261104-" in o.client_order_id)
    assert not any(o.symbol == bad for o in sim.broker.submitted if "-20261104-" in o.client_order_id)
    st = sim.state()
    assert st["last_completed"] == str(EX)
    assert sum(f"{bad}: order" in a["message"] and "skipped" in a["message"] for a in st["alerts"]) == 1
    po_rec = (st["last_target"].get("postopen") or {})
    assert bad not in (po_rec.get("symbols") or []) + (po_rec.get("sells") or [])


@pytest.mark.parametrize("text,code", [
    ('{"code":40310000,"message":"insufficient buying power"}', 403),         # the account: every buy
    ('{"code":40110000,"message":"request is not authorized"}', 401),         # the keys
    ('{"code":40310100,"message":"account is restricted from trading"}', 403),
    ('{"code":42210000,"message":"insufficient buying power"}', 422),         # account wording under a 422
    ('{"code":42210000,"message":"account is not authorized to trade"}', 422),
    ('{"code":40010001,"message":"request body format is invalid"}', 400),    # our request: unknown scope
    ("internal server error", 500),                                            # transient
    ("connection reset", None),                                                # network
])
def test_account_level_and_transient_errors_still_stop_the_remaining_orders(world, tmp_path, text, code):  # noqa: F811
    sim, bad, good = _first_buy(world, tmp_path)
    sim.cfg_kw.update(submit_retries=0)
    _reject(sim, bad, text, code)
    rep = sim.run(EX)
    assert rep["status"] == "error" and "order_rejected" not in rep
    assert not [o for o in sim.broker.submitted if "-20261104-" in o.client_order_id]
    assert sim.state()["last_completed"] != str(EX)


def test_order_rejections_share_the_asset_rejection_cap(world, tmp_path):  # noqa: F811
    """More than MAX_ASSET_REJECTIONS symbols refused in one run is an account problem: stop, as before."""
    from alpha_bot.execution import live

    sim, bad, good = _first_buy(world, tmp_path)
    real = sim.broker.submit_order

    def submit(order):
        raise BrokerError('{"code":42210000,"message":"invalid limit_price: sub-penny increment"}', 422)

    sim.broker.submit_order = submit
    old, live.MAX_ASSET_REJECTIONS = live.MAX_ASSET_REJECTIONS, 1
    try:
        rep = sim.run(EX)
    finally:
        live.MAX_ASSET_REJECTIONS = old
        sim.broker.submit_order = real
    assert rep["status"] == "error" and list(rep["order_rejected"]) == [bad]
