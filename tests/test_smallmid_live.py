"""SM-1 / stock-slot live plumbing: reconcile-only days, the submission-window recheck, per-order cost
log, live 13D events, the rank-band universe and the slot options. All offline."""
from __future__ import annotations

import csv
import json
from datetime import date, datetime, time
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from test_execution import NY, Sim, world  # noqa: F401 - pytest fixture re-used

from alpha_bot.data.live_13d import Live13D, item4_text, parse_daily_index, parse_submission
from alpha_bot.execution import costlog
from alpha_bot.execution.live import LiveEngine
from alpha_bot.execution.slots import SlotConfigError, parse_slots


# ====================================================================== reconcile-only days
def _sequence(sim: Sim) -> list[dict]:
    out = []
    sim.run(date(2026, 10, 20))
    sim.trade_day(date(2026, 10, 20))
    for d in [date(2026, 10, 21), date(2026, 10, 30), date(2026, 11, 2)]:
        out.append(sim.run(d))
        sim.trade_day(d)
    return out


def test_reconcile_only_days_skip_the_strategy_but_trade_the_same(world, tmp_path):  # noqa: F811
    full = _sequence(Sim(world, tmp_path / "full", strategy="test_monthly_alternating", symbols=["AAA", "BBB"]))
    lite_sim = Sim(world, tmp_path / "lite", strategy="test_monthly_alternating", symbols=["AAA", "BBB"],
                   light_off_rebalance=True)
    lite = _sequence(lite_sim)
    for a, b in zip(full, lite, strict=True):
        assert a["status"] == b["status"] == "ok"
        assert a["trade_reason"] == b["trade_reason"]
        assert [(o["symbol"], o["side"], o["qty"]) for o in a["orders"]] == \
               [(o["symbol"], o["side"], o["qty"]) for o in b["orders"]]
    # Oct 21 and Oct 30 (decision dates Oct 20 / Oct 29: not month-ends) were light; Nov 2 (Oct 30 close) was not
    assert [r["decision"].get("light", False) for r in lite] == [True, True, False]
    assert lite[2]["trade_reason"] == "rebalance_day"
    # a light run downloads only the held names + SPY, never the strategy's universe (AAA is not held yet)
    light_calls = [c for c in lite_sim.data.calls if c[0] == "bars" and c[4] == "all"]
    assert ("BBB", "SPY") in [c[1] for c in light_calls]
    assert lite[0]["performance"]["equity"] > 0 and "positions" in lite[0]


def test_reconcile_only_never_skips_a_repair(world, tmp_path):  # noqa: F811
    sim = Sim(world, tmp_path, strategy="test_monthly_alternating", symbols=["AAA", "BBB"], light_off_rebalance=True)
    sim.run(date(2026, 10, 20))
    sim.trade_day(date(2026, 10, 20), partial={"BBB": 0.5})
    rep = sim.run(date(2026, 10, 21))
    assert rep["trade_reason"] == "repair" and not rep["decision"].get("light")
    sim.trade_day(date(2026, 10, 21))
    rep = sim.run(date(2026, 10, 22))
    assert rep["decision"].get("light") and rep["orders"] == []


def test_submission_aborts_if_the_opg_window_closed_during_the_run(world, tmp_path):  # noqa: F811
    sim = Sim(world, tmp_path)
    clock = sim.broker.get_clock

    calls = {"n": 0}

    def late_clock():
        calls["n"] += 1
        c = clock()
        if calls["n"] > 1:      # first read starts the run at 09:00; the recheck sees 09:31
            return SimpleNamespace(timestamp=datetime(2026, 11, 2, 9, 31, tzinfo=NY), is_open=True)
        return c
    sim.broker.get_clock = late_clock
    rep = sim.run(date(2026, 11, 2))
    assert rep["status"] == "aborted" and sim.broker.submitted == []
    assert any(c["name"] == "submission_window" for c in rep["checks"])


# ====================================================================== cost log
def test_cost_log_records_intent_then_real_cost_rows(world, tmp_path):  # noqa: F811
    sim = Sim(world, tmp_path, cost_log=True)
    sim.data.latest_quotes = lambda syms: {s: {"bid": 99.0, "ask": 101.0, "ts": "2026-11-02T13:50:00Z"} for s in syms}
    rep = sim.run(date(2026, 11, 2))
    assert rep["status"] == "ok", rep["checks"]
    pend = sim.state()["pending"]["orders"]
    rec = next(iter(pend.values()))
    assert rec["prior_close"] > 0 and rec["modeled_bps"] >= 15.0 and rec["quote_bid"] == 99.0
    op = sim.open_of(date(2026, 11, 2))["SPY"]
    sim.broker.fill_at_open({"SPY": op * 1.002})            # 20 bps worse than the open
    sim.broker.set_close(sim.close_of(date(2026, 11, 2)))
    rep = sim.run(date(2026, 11, 3))
    s = rep["costs_previous_fill"]
    assert s["fills"] >= 1 and s["vs_open_bps"] == pytest.approx(20.0, abs=0.01)
    assert s["real_over_modeled"] == pytest.approx(20.0 / s["modeled_bps"], rel=1e-6)
    rows = list(csv.DictReader((tmp_path / "reports" / "costs.csv").open()))
    assert rows and float(rows[0]["vs_open_bps"]) == pytest.approx(20.0, abs=0.01)
    line = costlog.digest_line(sim.state()["cost_log"])
    assert "Modeled vs real cost" in line and "simulated by Alpaca" in line


def test_cost_rows_sign_convention_and_summary():
    o = lambda side, px, cid: SimpleNamespace(symbol="X", side=side, filled_qty=10, filled_avg_price=px,  # noqa: E731
                                              client_order_id=cid, order_type="limit")
    intents = {"b": {"prior_close": 100.0, "quote_bid": 99.0, "quote_ask": 101.0, "modeled_bps": 30.0},
               "s": {"prior_close": 100.0, "modeled_bps": 30.0}}
    rows = costlog.cost_rows([o("buy", 100.5, "b"), o("sell", 99.5, "s")], intents, {"X": 100.0}, "2026-11-02")
    assert [r["vs_open_bps"] for r in rows] == pytest.approx([50.0, 50.0])          # both worse for us
    assert rows[0]["vs_quote_mid_bps"] == pytest.approx(50.0) and rows[1]["vs_quote_mid_bps"] is None
    s = costlog.cost_summary(rows)
    assert s["real_over_modeled"] == pytest.approx(50.0 / 30.0, rel=1e-3) and s["fills"] == 2


def test_digest_cost_line_names_the_model_not_the_slots_backtest():
    """slot3 (A1, registered at 5 bps) logs costs too: its line said "the backtest assumed" SM-1's 15+ bps."""
    o = SimpleNamespace(symbol="X", side="buy", filled_qty=10, filled_avg_price=100.2, client_order_id="b",
                        order_type="opg")
    rows = costlog.cost_rows([o], {"b": {"prior_close": 100.0, "modeled_bps": 15.0}}, {"X": 100.0}, "2026-11-02")
    line = costlog.digest_line(rows)
    assert "backtest assumed" not in line
    assert "SM-1's cost model" in line and "at least 15 bps" in line and "15.0 bps per trade" in line
    assert "+20.0 bps vs the opening price (1.33x the model)" in line


def test_modeled_cost_matches_the_backtest_panel():
    from alpha_bot.backtest.costs import range_cost_bps
    idx = pd.bdate_range("2026-09-01", periods=40)
    rng = np.random.default_rng(1)
    c = pd.Series(20 * np.cumprod(1 + 0.02 * rng.standard_normal(40)), index=idx)
    hi, lo = c * (1 + rng.uniform(0.005, 0.06, 40)), c * (1 - rng.uniform(0.005, 0.06, 40))
    bars = {"X": pd.DataFrame({"open": c, "high": hi, "low": lo, "close": c, "volume": 1e5})}
    t = idx[-2]
    got = costlog.modeled_cost_bps(bars, ["X"], t)["X"]
    panel = range_cost_bps(hi.to_frame("X"), lo.to_frame("X"), c.to_frame("X"))   # row t+1 = fill after t
    assert got == pytest.approx(float(panel.at[idx[-1], "X"]))


# ====================================================================== live 13D
INDEX = b"""Description: Master Index
CIK|Company Name|Form Type|Date Filed|Filename
--------------------------------------------------------------------------------
58361|LEE ENTERPRISES, Inc|SCHEDULE 13D|20261030|edgar/data/58361/0002011620-26-000006.txt
2011620|Quint Digital Ltd|SCHEDULE 13D|20261030|edgar/data/2011620/0002011620-26-000006.txt
111|Foo|SCHEDULE 13D/A|20261030|edgar/data/111/0000000111-26-000001.txt
222|Bar|SC 13D|20261030|edgar/data/222/0000000222-26-000002.txt
333|Baz|10-K|20261030|edgar/data/333/0000000333-26-000003.txt
"""


def _sub(acc: str, subject: int, purpose: str, xml: bool = True, form: str = "SCHEDULE 13D") -> str:
    body = (f"<item4><transactionPurpose>{purpose}</transactionPurpose></item4>" if xml else
            f"<DOCUMENT>\n<TYPE>SC 13D\n<TEXT>Item 4. Purpose of Transaction\n{purpose}\n"
            f"Item 5. Interest in Securities of the Issuer\nnone</TEXT>\n</DOCUMENT>")
    return (f"<SEC-HEADER>\n<ACCEPTANCE-DATETIME>20261030122803\nACCESSION NUMBER:\t\t{acc}\n"
            f"CONFORMED SUBMISSION TYPE:\t{form}\nFILED AS OF DATE:\t\t20261030\n\nSUBJECT COMPANY:\t\n\n"
            f"\tCOMPANY DATA:\t\n\t\tCOMPANY CONFORMED NAME:\t\t\tTarget Inc\n\t\tCENTRAL INDEX KEY:\t\t\t"
            f"{subject:010d}\n\nFILED BY:\t\t\n\n\tCOMPANY DATA:\t\n\t\tCOMPANY CONFORMED NAME:\t\t\tFund LP\n"
            f"\t\tCENTRAL INDEX KEY:\t\t\t0000999999\n</SEC-HEADER>\n{body}")


ACTIVIST = ("The Reporting Persons believe the shares are undervalued and intend to nominate directors and "
            "seek board representation, and may engage in discussions with management about strategic alternatives.")
PASSIVE = "The Reporting Person acquired the shares for investment purposes in the ordinary course of business."


def test_daily_index_keeps_initial_13ds_of_both_formats_only():
    rows = parse_daily_index(INDEX)
    assert {r["accession"] for r in rows} == {"0002011620-26-000006", "0000000222-26-000002"}
    assert len(rows) == 3          # the same filing is listed under the subject and the filer


def test_item4_from_xml_and_legacy_text():
    assert item4_text(_sub("a", 1, "Buy &amp; hold forever.")) == "Buy & hold forever."
    legacy = item4_text(_sub("b", 1, ACTIVIST * 2, xml=False, form="SC 13D"))
    assert "undervalued" in legacy
    p = parse_submission(_sub("0002011620-26-000006", 58361, ACTIVIST))
    assert p["activist"] and p["subject_cik"] == 58361 and p["accepted_ts"] == "2026-10-30 12:28:03"
    assert not parse_submission(_sub("x", 5, PASSIVE))["activist"]


class _Fetch:
    def __init__(self, pages: dict[str, bytes]):
        self.pages, self.calls = pages, []

    def get(self, url):
        self.calls.append(url)
        return self.pages.get(url)

    def map(self, fn, items):
        return [fn(x) for x in items]


def test_live_13d_events_cache_and_coverage(tmp_path):
    base = "https://www.sec.gov/Archives/"
    listing = {"directory": {"item": [{"name": "master.20261030.idx"}, {"name": "master.20261001.idx"}]}}
    pages = {
        "https://www.sec.gov/Archives/edgar/daily-index/2026/QTR4/index.json": json.dumps(listing).encode(),
        "https://www.sec.gov/Archives/edgar/daily-index/2026/QTR4/master.20261030.idx": INDEX,
        "https://www.sec.gov/Archives/edgar/daily-index/2026/QTR4/master.20261001.idx": b"",
        base + "edgar/data/58361/0002011620-26-000006.txt": _sub("0002011620-26-000006", 58361, ACTIVIST).encode(),
        base + "edgar/data/222/0000000222-26-000002.txt": _sub("0000000222-26-000002", 222, PASSIVE,
                                                                xml=False, form="SC 13D").encode(),
    }
    f = _Fetch(pages)
    L = Live13D(tmp_path, f, log=None)
    ev, covered = L.events(date(2026, 10, 29), date(2026, 10, 30), today=date(2026, 10, 31))
    # Oct 29 has no index (404) and is recent: coverage stops before it, nothing is cached for it
    assert covered is None and ev.empty
    ev, covered = L.events(date(2026, 10, 30), date(2026, 10, 30), today=date(2026, 11, 2))
    assert covered == date(2026, 10, 30)
    assert list(ev["cik"]) == [58361] and (ev["event_type"] == "activist_13d").all()
    n = len(f.calls)
    L.events(date(2026, 10, 30), date(2026, 10, 30), today=date(2026, 11, 2))
    assert len(f.calls) == n                                    # index day + filings served from the cache
    assert json.loads((tmp_path / "sc13d" / "index" / "20261030.json").read_text())
    # an unlisted weekday long past (a holiday; SEC would answer 403) is never requested and is cached as empty
    f.calls.clear()
    _, covered = Live13D(tmp_path, f, log=None).events(date(2026, 10, 1), date(2026, 10, 2), today=date(2026, 11, 2))
    assert covered == date(2026, 10, 2)
    assert not any("master.20261002" in u for u in f.calls)
    assert json.loads((tmp_path / "sc13d" / "index" / "20261002.json").read_text()) == []


def test_activist_flag_from_live_events_matches_research_rule():
    from alpha_bot.strategies.smallmid import activist_flag_panel
    ev = pd.DataFrame({"cik": [58361], "accepted_ts": [pd.Timestamp("2026-10-30 12:28:03")],
                       "event_type": ["activist_13d"], "accession": ["a"]})
    rows = pd.DatetimeIndex(["2026-09-30", "2026-10-30", "2026-11-30", "2027-01-29"])
    f = activist_flag_panel(ev, {"LEE": [58361]}, rows)["LEE"].tolist()
    assert f == [0.0, 1.0, 1.0, 0.0]        # known by the Oct 30 close (12:28 < 16:00), 60-day window


# ====================================================================== slot options + universe band
def _doc(**extra) -> dict:
    return {"version": 1, "slots": {"s1": {"role": "r", "strategy": "smallmid_composite", "key_env": "K",
                                           "secret_env": "S", **extra}}}


def test_stock_slot_options_parse_and_reject_bad_values():
    s = parse_slots(_doc(universe={"rank_lo": 501, "rank_hi": 2000}, off_rebalance="reconcile_only",
                         order_style="opg_whole", cost_log=True)).slots["s1"]
    assert (s.universe_band, s.off_rebalance, s.order_style, s.cost_log) == ((501, 2000), "reconcile_only",
                                                                            "opg_whole", True)
    for bad, msg in [({"universe": {"rank_lo": 10}}, "universe"), ({"universe": {"rank_lo": 9, "rank_hi": 3}}, "ranks"),
                     ({"off_rebalance": "sometimes"}, "off_rebalance"), ({"order_style": "day"}, "order_style")]:
        with pytest.raises(SlotConfigError, match=msg):
            parse_slots(_doc(**bad))


def test_slot6_cli_resolution_wires_the_sm1_options(tmp_path):
    from alpha_bot.execution.live import build_parser, config_from_args, resolve_slot
    a = build_parser().parse_args(["--slot", "slot6", "--root", str(tmp_path)])
    slot = resolve_slot(a, env={})
    cfg = config_from_args(a, slot)
    assert cfg.strategy == "smallmid_composite" and cfg.universe_band == (501, 2000)
    assert cfg.light_off_rebalance and cfg.cost_log and cfg.rebalance.order_style == "opg_whole"
    assert cfg.fundamentals == "alpha_bot.data.live_inputs:live_smallmid_inputs"
    assert cfg.order_policy.mode == "collar" and cfg.order_policy.collar_pct == 0.02
    assert cfg.expected_account == "PA3ZM6X06" and cfg.lookback_sessions >= 300


def test_universe_band_cuts_dollar_volume_ranks(tmp_path):
    from alpha_bot.data.live import AlpacaLiveData
    idx = pd.bdate_range("2026-06-01", "2026-10-30")
    syms = [c * 3 for c in "ABCDEFGHIJKL"]
    raw = {s: pd.DataFrame({"open": 10.0, "high": 10.0, "low": 10.0, "close": 10.0 + i,
                            "volume": 1e6 * (12 - i)}, index=idx) for i, s in enumerate(syms)}
    d = AlpacaLiveData.__new__(AlpacaLiveData)
    d.cache_dir, d.log = tmp_path, None
    d.log = lambda _m: None
    d.broker = SimpleNamespace(raw_assets=lambda: [{"symbol": s, "name": f"{s} Inc Common Stock", "exchange": "NYSE",
                                                   "class": "us_equity", "status": "active", "tradable": True}
                                                  for s in syms])
    d.daily_bars = lambda symbols, start, end, adjustment="all": {s: raw[s].loc[str(start):str(end)] for s in symbols}
    asof = date(2026, 10, 30)
    ranks = d._ranks(12, asof, idx)
    top = sorted(ranks, key=ranks.get)
    assert d.universe_band(3, 5, asof, idx) == sorted(top[2:5])
    assert d.universe(2, asof, idx) == sorted(top[:2])
    assert (tmp_path / "universe_ranks3-5_2026-10-30.json").exists()


def test_live_engine_uses_the_band_for_signal_universes(world, tmp_path):  # noqa: F811
    sim = Sim(world, tmp_path, strategy="test_monthly_alternating", universe_band=(1, 2))
    seen = {}
    sim.data.universe_band = lambda lo, hi, asof, sessions: seen.setdefault("band", (lo, hi)) and ["AAA", "BBB"]
    rep = LiveEngine(sim.cfg(execute=False), sim.broker, sim.data, log=None)
    sim.broker.now = datetime.combine(date(2026, 10, 20), time(9, 0), NY)
    sim.broker.set_close(sim.close_of(date(2026, 10, 19)))
    out = rep.run()
    assert out["status"] == "ok" and seen["band"] == (1, 2) and out["universe_size"] == 2


def test_live_13d_skips_a_filing_the_sec_keeps_failing_and_retries_next_run(tmp_path):
    """2026-12-07: a persistent SEC 502 on one 13D filing crashed slot6's whole run (release dry run)."""
    import requests

    from alpha_bot.data.live_13d import Live13D

    class Failing:
        def get(self, url):
            raise requests.HTTPError("502 Server Error: Bad Gateway")

    logs = []
    live = Live13D(tmp_path, fetcher=Failing(), log=logs.append)
    assert live._filing("0001062993-26-003985", "edgar/data/1510281/0001062993-26-003985.txt") is None
    assert any("skipped this run" in m for m in logs)
    assert not (tmp_path / "sc13d" / "filings" / "0001062993-26-003985.json").exists()   # not cached: retried later
