"""After-tax measurement (monitor/after_tax.py): lots, wash sales, dividends, the SPY benchmark, the slot reader, the
weekly page's after-tax columns, and the virtual ledgers' after-tax figures. Offline and deterministic."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_bot.execution.fake import FakeData, weekday_sessions
from alpha_bot.execution.slots import VirtualConfig, VirtualSpec, load_slots
from alpha_bot.execution.virtual import FIXED_WEIGHTS, new_ledger, update_ledger
from alpha_bot.monitor import after_tax as AT
from alpha_bot.monitor import paper_adjust as PA
from alpha_bot.monitor.combined import build_health, leaderboard, render_weekly

R = AT.TaxRates()                       # 40.8% short-term / ordinary, 23.8% long-term / qualified


def buy(d, q, p, s="XYZ"):
    return {"date": d, "symbol": s, "side": "buy", "qty": q, "price": p}


def sell(d, q, p, s="XYZ"):
    return {"date": d, "symbol": s, "side": "sell", "qty": q, "price": p}


# ====================================================================== rates
def test_default_rates_and_config_file():
    assert R.short == pytest.approx(0.408) and R.long == pytest.approx(0.238)
    assert R.collectible == pytest.approx(0.28 + 0.038) and R.method == "FIFO" and R.loss_credit
    assert AT.load_rates() == R                                    # config/tax_rates.yml = the documented defaults
    assert AT.load_rates("/nonexistent.yml") == R


def test_rates_reject_bad_values(tmp_path):
    p = tmp_path / "r.yml"
    p.write_text("federal_short: 0.37\nsurtax: 0.1\n")
    with pytest.raises(ValueError, match="unknown keys"):
        AT.load_rates(p)
    with pytest.raises(ValueError, match="in \\[0, 1\\)"):
        AT.TaxRates(state=1.5)
    with pytest.raises(ValueError, match="method"):
        AT.TaxRates(method="AVG")
    assert AT.TaxRates(state=0.093).short == pytest.approx(0.501)


# ====================================================================== lots: a hand-computed example
def test_hand_computed_example():
    """Buy 100 @ $10 (Jan 5 2026), sell 40 @ $12 (Mar 2: short-term +$80), buy 50 @ $11 (Jun 1); a $50 dividend on
    Apr 1 (shares held since January: qualified). Sold at $15 on Feb 1 2027: FIFO leaves 60 @ $10 (held > 1 year:
    long-term +$300) and 50 @ $11 (short-term +$200).
    Tax = 0.408·80 + 0.238·50 + 0.238·300 + 0.408·200 = 32.64 + 11.90 + 71.40 + 81.60 = 197.54."""
    fills = [buy("2026-01-05", 100, 10), sell("2026-03-02", 40, 12), buy("2026-06-01", 50, 11)]
    divs = [{"ex_date": "2026-04-01", "symbol": "XYZ", "amount": 50.0}]
    t = AT.tax_position(fills, "2027-02-01", {"XYZ": 15.0}, rates=R, dividends=divs)
    assert t["realized"] == pytest.approx({"ST": 80.0, "LT": 0.0, "COLL": 0.0})
    assert t["unrealized"] == pytest.approx({"ST": 200.0, "LT": 300.0, "COLL": 0.0})
    assert t["dividends_qualified"] == pytest.approx(50.0) and t["dividends_ordinary"] == 0.0
    assert t["tax_realized"] == pytest.approx(32.64) and t["tax_dividends"] == pytest.approx(11.90)
    assert t["tax_unrealized"] == pytest.approx(153.0)
    assert t["tax_due"] == pytest.approx(197.54)
    assert t["market_value"] == pytest.approx(110 * 15.0) and t["sales"] == 1
    # an earlier as-of date ignores later fills: at Mar 2 2026 only the 60 left at $12 (short-term)
    t0 = AT.tax_position(fills, "2026-03-02", {"XYZ": 12.0}, rates=R)
    assert t0["unrealized"]["ST"] == pytest.approx(120.0) and t0["realized"]["ST"] == pytest.approx(80.0)


def test_hifo_sells_the_dearest_lot_first():
    fills = [buy("2026-01-05", 10, 10), buy("2026-02-02", 10, 20), sell("2026-03-02", 10, 15)]
    fifo = AT.tax_position(fills, "2026-03-03", {"XYZ": 15.0}, rates=R)
    hifo = AT.tax_position(fills, "2026-03-03", {"XYZ": 15.0}, rates=AT.TaxRates(method="HIFO"))
    assert fifo["realized"]["ST"] == pytest.approx(50.0) and hifo["realized"]["ST"] == pytest.approx(-50.0)
    assert fifo["tax_due"] == pytest.approx(hifo["tax_due"])      # same total if everything is sold today


def test_loss_credit_off_values_a_net_loss_at_zero():
    fills = [buy("2026-01-05", 10, 10), sell("2026-02-02", 10, 8)]
    assert AT.tax_position(fills, "2026-03-01", {}, rates=R)["tax_due"] == pytest.approx(-20 * 0.408)
    assert AT.tax_position(fills, "2026-03-01", {}, rates=AT.TaxRates(loss_credit=False))["tax_due"] == 0.0


# ====================================================================== wash sales
def test_wash_sale_defers_the_loss_into_the_replacement():
    fills = [buy("2026-03-02", 100, 10), sell("2026-03-11", 100, 8), buy("2026-03-21", 100, 8.5)]
    t = AT.tax_position(fills, "2026-04-30", {"XYZ": 9.0}, rates=R)
    assert t["wash_disallowed"] == pytest.approx(200.0) and t["realized"]["ST"] == pytest.approx(0.0)
    assert t["unrealized"]["ST"] == pytest.approx(900 - (850 + 200))          # basis carries the $200
    # the same trades with the rebuy 31+ days later: the loss is realized
    late = [buy("2026-03-02", 100, 10), sell("2026-03-11", 100, 8), buy("2026-04-13", 100, 8.5)]
    u = AT.tax_position(late, "2026-04-30", {"XYZ": 9.0}, rates=R)
    assert u["wash_disallowed"] == 0.0 and u["realized"]["ST"] == pytest.approx(-200.0)
    # a buy within 30 days BEFORE the loss sale washes it too
    pre = [buy("2026-03-02", 100, 10), buy("2026-03-20", 10, 8.2), sell("2026-03-25", 100, 8)]
    assert AT.tax_position(pre, "2026-03-31", {"XYZ": 8.0}, rates=R)["wash_disallowed"] == pytest.approx(20.0)
    # a different symbol never washes (substantially identical funds are out of scope)
    other = [buy("2026-03-02", 100, 10), sell("2026-03-11", 100, 8), buy("2026-03-21", 100, 8.5, s="ABC")]
    assert AT.tax_position(other, "2026-04-30", {"ABC": 9.0}, rates=R)["wash_disallowed"] == 0.0


def test_wash_sale_tacks_the_holding_period():
    """Held 368 days, sold at a loss, rebought 15 days later: the replacement's holding period starts 368 days
    before its purchase, so selling it 2 weeks later is long-term."""
    fills = [buy("2025-01-02", 100, 10), sell("2026-01-05", 100, 8), buy("2026-01-20", 100, 8)]
    t = AT.tax_position(fills, "2026-02-02", {"XYZ": 12.0}, rates=R)
    assert t["unrealized"]["LT"] == pytest.approx(1200 - 1000) and t["unrealized"]["ST"] == 0.0


# ====================================================================== dividends: holding test
def test_dividend_qualified_only_if_held_more_than_60_days():
    divs = [{"ex_date": "2026-03-02", "symbol": "XYZ", "amount": 10.0}]
    short = [buy("2026-02-20", 10, 10), sell("2026-03-20", 10, 10)]          # 28 days in the window
    t = AT.tax_position(short, "2026-06-01", {}, rates=R, dividends=divs)
    assert t["dividends_ordinary"] == pytest.approx(10.0) and t["dividends_qualified"] == 0.0
    held = [buy("2026-02-20", 10, 10)]                                       # still held: assumed to stay held
    t = AT.tax_position(held, "2026-03-03", {"XYZ": 10.0}, rates=R, dividends=divs)
    assert t["dividends_qualified"] == pytest.approx(10.0)
    # bond funds pay ordinary income whatever the holding period; SPY's typical 95% qualified share
    t = AT.tax_position([buy("2025-01-02", 10, 90, "BIL")], "2026-03-03", {"BIL": 91.0}, rates=R,
                        dividends=[{"ex_date": "2026-03-02", "symbol": "BIL", "amount": 10.0}])
    assert t["dividends_ordinary"] == pytest.approx(10.0)
    t = AT.tax_position([buy("2025-01-02", 10, 500, "SPY")], "2026-03-03", {"SPY": 500.0}, rates=R,
                        dividends=[{"ex_date": "2026-03-02", "symbol": "SPY", "amount": 10.0}])
    assert t["dividends_qualified"] == pytest.approx(9.5)


def test_section_1256_and_collectibles():
    t = AT.tax_position([buy("2026-01-05", 10, 20, "DBC"), sell("2026-02-02", 10, 30, "DBC")], "2026-02-03", {},
                        rates=R)
    assert t["realized"]["LT"] == pytest.approx(60.0) and t["realized"]["ST"] == pytest.approx(40.0)
    t = AT.tax_position([buy("2024-01-05", 10, 200, "GLD")], "2026-02-03", {"GLD": 300.0}, rates=R)
    assert t["unrealized"]["COLL"] == pytest.approx(1000.0)
    assert t["tax_due"] == pytest.approx(1000 * R.collectible)


def test_same_day_round_trip_and_missing_fills_never_crash():
    lab = [sell("2026-03-02", 10, 101), buy("2026-03-02", 10, 100)]          # listed sell-first (by order id)
    t = AT.tax_position(lab, "2026-03-02", {}, rates=R)
    assert t["realized"]["ST"] == pytest.approx(10.0) and t["unrealized"]["ST"] == 0.0
    t = AT.tax_position([buy("2026-03-02", 5, 100), sell("2026-03-03", 8, 100)], "2026-03-04", {}, rates=R)
    assert any("clipped" in n for n in t["notes"])
    t = AT.tax_position([buy("2026-03-02", 5, 100)], "2026-03-04", {}, rates=R)          # no price: last fill
    assert t["market_value"] == pytest.approx(500.0) and any("last fill" in n for n in t["notes"])


def test_opening_positions_start_at_the_start_price():
    t = AT.tax_position([], "2026-03-04", {"XYZ": 12.0}, rates=R, opening={"XYZ": (10.0, 10.0)}, start="2026-03-02")
    assert t["unrealized"]["ST"] == pytest.approx(20.0)


# ====================================================================== SPY benchmark
def test_spy_benchmark_dividends_taxed_gain_deferred_until_sold_today():
    div_rate = 0.95 * R.long + 0.05 * R.short
    assert AT.spy_after_tax(0.10, 0.12, 200, R) == pytest.approx(0.12 - 0.02 * div_rate - 0.10 * R.short)
    assert AT.spy_after_tax(0.10, 0.12, 400, R) == pytest.approx(0.12 - 0.02 * div_rate - 0.10 * R.long)
    assert AT.spy_after_tax(-0.05, -0.04, 30, R) == pytest.approx(-0.04 - 0.01 * div_rate + 0.05 * R.short)
    assert AT.spy_after_tax(-0.05, -0.04, 30, AT.TaxRates(loss_credit=False)) == pytest.approx(-0.04 - 0.01 * div_rate)
    assert AT.spy_after_tax(None, 0.1, 30, R) is None
    # the same SPY trade through the lot ledger gives the same tax (like-for-like)
    t = AT.tax_position([buy("2026-01-05", 100, 100, "SPY")], "2026-03-02", {"SPY": 110.0}, rates=R,
                        dividends=[{"ex_date": "2026-02-02", "symbol": "SPY", "amount": 200.0}])
    assert (1000 + 200 - t["tax_due"]) / 10_000 == pytest.approx(AT.spy_after_tax(0.10, 0.12, 56, R))


# ====================================================================== slot reader + weekly page
DAYS = ["2026-11-02", "2026-11-03", "2026-11-04", "2026-11-05", "2026-11-06"]
DAY = date(2026, 11, 6)


def _paper(root: Path) -> None:
    eq = {d: 1e6 + 1e4 * i for i, d in enumerate(DAYS)}
    fills = [{"client_order_id": "a", "fill_date": "2026-11-03", "symbol": "SPY", "side": "buy", "qty": 100.0,
              "price": 700.0}, {"client_order_id": "b", "fill_date": "2026-11-05", "symbol": "SPY", "side": "sell",
                                "qty": 40.0, "price": 720.0}]
    for slot, strat in (("slot9", "buy_and_hold"), ("slot1", "spy_voltarget")):
        p = root / "state" / slot / f"{strat}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"equity_log": eq, "shadow_fills": fills,
                                 "baseline": {"as_of": "2026-11-07T08:00:00", "positions": {"SPY": 60.0}}}))
        r = root / "reports" / slot / f"{DAY}.json"
        r.parent.mkdir(parents=True, exist_ok=True)
        r.write_text(json.dumps({"mode": "execute", "strategy": strat, "fill_date": str(DAY),
                                 "decision_date": DAYS[-1], "positions": {"SPY": {"qty": 60.0, "price": 730.0}},
                                 "performance": {"start_session": DAYS[0], "paper_return": 0.04,
                                                 "spy_return": 0.02, "spy_total_return": 0.021}}))
    (root / "health").mkdir(parents=True, exist_ok=True)
    for s in load_slots().slots:
        (root / "health" / f"{s}.json").write_text(json.dumps({"day": str(DAY), "health": "green", "tier": "OK",
                                                              "open_alerts": []}))


def test_slot_reader_and_weekly_columns(tmp_path):
    _paper(tmp_path)
    cfg = load_slots()
    r = AT.slot_after_tax(tmp_path, cfg.slots["slot9"], R, series=True)
    assert "error" not in r, r
    # realized: 40 × (720 − 700) = 800 short-term; unrealized: 60 × (730 − 700) = 1,800 short-term
    assert r["realized"]["ST"] == pytest.approx(800.0) and r["unrealized"]["ST"] == pytest.approx(1800.0)
    assert r["tax_due"] == pytest.approx(2600 * R.short) and r["asof"] == DAYS[-1]
    assert r["liquidation_value"] == pytest.approx(1.04e6 - 2600 * R.short)
    assert set(r["series"]) == set(DAYS) and r["series"][DAYS[0]]["tax_due"] == 0.0
    h = build_health(tmp_path, cfg, DAY)
    tax = h["slots"]["slot9"]["after_tax"]
    assert tax["return"] == pytest.approx(0.04 - 2600 * R.short / 1e6)
    assert tax["spy_return"] == pytest.approx(AT.spy_after_tax(0.02, 0.021, 4, R))
    assert tax["vs_spy"] == pytest.approx(tax["return"] - tax["spy_return"])
    md = render_weekly(tmp_path, cfg, h, DAY)
    assert "| After tax (if sold today) |" in md and "vs S&P 500 after tax" in md and "not tax advice" in md
    row = next(x for x in md.splitlines() if "`buy_and_hold`" in x and "paper slot9" in x)
    assert f"{tax['return']:+.2%}" in row


def test_unmeasurable_slot_shows_a_dash_and_never_breaks_the_page(tmp_path, monkeypatch):
    _paper(tmp_path)
    cfg = load_slots()

    def boom(*a, **k):
        raise RuntimeError("corrupt record")

    monkeypatch.setattr(PA, "slot_fills", boom)
    h = build_health(tmp_path, cfg, DAY)
    assert "error" in h["slots"]["slot9"]["after_tax"]
    md = render_weekly(tmp_path, cfg, h, DAY)
    row = next(x for x in md.splitlines() if "`buy_and_hold`" in x and "paper slot9" in x)
    assert "| — |" in row
    monkeypatch.setattr(AT, "load_rates", boom)                     # a broken rates file: dashes, same page
    h = build_health(tmp_path, cfg, DAY)
    assert "error" in h["slots"]["slot1"]["after_tax"] and render_weekly(tmp_path, cfg, h, DAY)


def test_leaderboard_carries_virtual_after_tax_and_skips_the_tax_test():
    v = {"rows": [{"name": "a", "kind": "strategy", "return": 0.05, "spy_return": 0.01, "excess_vs_spy": 0.04,
                   "after_tax_return": 0.03, "after_tax_vs_spy": 0.02},
                  {"name": "fwd_tlh_spy", "kind": "tax_test", "return": 0.0, "excess_vs_spy": 0.0}]}
    rows = leaderboard([], v)
    assert [r["name"] for r in rows] == ["a"] and rows[0]["after_tax_vs_spy"] == 0.02


# ====================================================================== virtual ledgers
def test_virtual_spy_buy_and_hold_after_tax_matches_the_benchmark():
    days = weekday_sessions(date(2026, 11, 2), date(2027, 1, 29))
    idx = pd.DatetimeIndex(days)
    px = pd.Series(np.linspace(100, 110, len(idx)), index=idx)
    bars = {"SPY": pd.DataFrame({"open": px, "high": px, "low": px, "close": px, "volume": 1e6})}
    spec = VirtualSpec(name="spy", strategy=FIXED_WEIGHTS, params={"weights": {"SPY": 1.0}}, symbols=["SPY"],
                       lookback=30)
    vcfg = VirtualConfig(start=date(2026, 11, 2), strategies={"spy": spec})
    _, res = update_ledger(spec, new_ledger(spec, vcfg, date(2026, 11, 2)), FakeData(bars), idx, date(2026, 12, 31))
    m = res["metrics"]
    assert "after_tax_error" not in m, m
    assert len(res["fills"]) == 1 and res["fills"][0]["side"] == "buy"
    assert 0 < m["after_tax_return"] < m["return"]
    # 99% invested (cash buffer) and bought one open later: within a few bp of SPY after tax
    assert m["after_tax_vs_spy"] == pytest.approx(m["excess_vs_spy"] * (1 - R.short), abs=5e-4)
    assert m["tax"]["due"] > 0 and m["tax"]["sales"] == 0


# ====================================================================== netted figure (reported beside tax_due)
def test_netted_tax_applies_the_law_to_this_account_alone():
    """Harvest at -10% in March 2027 ($10,000 short-term loss), sold at +21% in December 2028. The committed convention
    credits the loss at 40.8% and taxes the $31,000 long-term gain at 23.8%; the law gives $3,000 against other income
    in 2027 and nets the other $7,000 against the 2028 gain."""
    fills = [buy("2027-01-04", 1000, 100, "SPY"), sell("2027-03-01", 1000, 90, "SPY"),
             buy("2027-03-01", 1800, 50, "SCHX")]
    t = AT.tax_position(fills, "2028-12-29", {"SCHX": 50 * 121 / 90}, rates=R)
    assert t["tax_due"] == pytest.approx(31000 * 0.238 - 10000 * 0.408)                       # unchanged convention
    assert t["tax_due_netted"] == pytest.approx(24000 * 0.238 - 3000 * 0.408) and t["loss_carry"] == 0.0
    plain = AT.tax_position(fills[:1], "2028-12-29", {"SPY": 121}, rates=R)
    assert plain["tax_due_netted"] == pytest.approx(plain["tax_due"]) == pytest.approx(21000 * 0.238)
    assert plain["tax_due"] - t["tax_due"] == pytest.approx(1700) and plain["tax_due"] - t["tax_due_netted"] == \
        pytest.approx(510)


def test_netted_tax_reports_an_unused_loss_and_respects_loss_credit():
    fills = [buy("2026-11-02", 1000, 100), sell("2026-11-20", 1000, 50)]
    t = AT.tax_position(fills, "2026-12-24", {}, rates=R)
    assert t["tax_due"] == pytest.approx(-50000 * 0.408)
    assert t["tax_due_netted"] == pytest.approx(-3000 * 0.408) and t["loss_carry"] == pytest.approx(47000)
    off = AT.tax_position(fills, "2026-12-24", {}, rates=AT.TaxRates(loss_credit=False))
    assert off["tax_due_netted"] == 0.0 and off["loss_carry"] == pytest.approx(50000)
    assert AT.netted_tax([], R) == {"tax": 0.0, "carry": 0.0}


def test_leaderboard_ranks_paper_and_virtual_on_the_same_basis():
    """A paper account's raw return minus SPY's PRICE return next to a virtual total-return excess mis-ranked books
    that hold T-bills: with a current ledger the account is ranked on its adjusted return vs SPY's total return."""
    perf = {"return": -0.030, "spy_return": -0.0205, "adjusted_return": -0.024, "spy_total_return": -0.0173,
            "start": "2026-10-30", "through": "2026-12-24", "days": 38}
    s = {"slot": "slot8", "role": "core", "strategy": "core_portfolio", "performance": perf, "paper_adjustments": {}}
    v = {"rows": [{"name": "twin", "return": -0.0257, "spy_return": -0.0173, "excess_vs_spy": -0.0084}]}
    rows = leaderboard([s], v)
    assert [r["name"] for r in rows] == ["core_portfolio", "twin"]
    assert rows[0]["excess_vs_spy"] == pytest.approx(-0.0067) and rows[0]["basis"] == "total return"
    assert rows[0]["raw_return"] == -0.030
    [r] = leaderboard([{**s, "paper_adjustments": {"stale": True}}], None)       # ledger behind: paper's own figures
    assert r["basis"] == "price only" and r["excess_vs_spy"] == pytest.approx(-0.0095) and r["return"] == -0.030
