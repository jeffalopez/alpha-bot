"""Offline tests for the three data fixes of 2026-10-31:

1. `BulkBars` cache merges ranges (never shrinks), atomic writes, coverage manifest.
2. Unadjusted-split repair in the Alpaca loaders (`data/corporate_actions.py`).
3. SPY total-return benchmark patch (`data/benchmark.py`).

A fake HTTP session / client stands in for Alpaca; no network."""
from __future__ import annotations

import json
import threading
from datetime import date

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest import research
from alpha_bot.backtest.research import HoldoutViolation
from alpha_bot.backtest.vector import Panels
from alpha_bot.config import Settings, TradingMode
from alpha_bot.core.types import Timeframe
from alpha_bot.data import benchmark as bm
from alpha_bot.data import corporate_actions as ca
from alpha_bot.data import stock_inputs as si
from alpha_bot.data.alpaca import AlpacaDataSource
from alpha_bot.data.bulk import BARS_URL, BulkBars, merge_bars, seam_consistent

SETTINGS = Settings("key", "secret", TradingMode.PAPER)


# ------------------------------------------------------------------ fake Alpaca
class Resp:
    def __init__(self, payload: dict, status: int = 200):
        self.payload, self.status_code, self.text = payload, status, json.dumps(payload)

    def json(self):
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class FakeAlpaca:
    """Serves /v2/stocks/bars from per-symbol price functions and /v1/corporate-actions from a list.
    `scale` multiplies adjusted prices (simulates a new adjustment base)."""

    def __init__(self, prices: dict[str, pd.Series], raw: dict[str, pd.Series] | None = None,
                 splits: list[dict] | None = None):
        self.prices, self.raw, self.splits = prices, raw or {}, splits or []
        self.scale = 1.0
        self.calls: list[dict] = []
        self.lock = threading.Lock()

    def get(self, url, headers=None, params=None, timeout=None):
        with self.lock:
            self.calls.append({"url": url, **(params or {})})
        if url == BARS_URL:
            s, e = pd.Timestamp(params["start"]), pd.Timestamp(params["end"])
            out = {}
            for sym in params["symbols"].split(","):
                src = self.raw if params["adjustment"] == "raw" else self.prices
                if sym not in src:
                    continue
                p = src[sym].loc[s:e] * (1.0 if params["adjustment"] == "raw" else self.scale)
                out[sym] = [{"t": (d + pd.Timedelta(hours=5)).strftime("%Y-%m-%dT%H:%M:%SZ"), "o": v, "h": v,
                             "l": v, "c": v, "v": 1000.0, "n": 10.0, "vw": v} for d, v in p.items()]
            return Resp({"bars": out, "next_page_token": None})
        if url == ca.CA_URL:
            syms = set(params["symbols"].split(","))
            return Resp({"corporate_actions": {"reverse_splits": [x for x in self.splits if x["symbol"] in syms]},
                         "next_page_token": None})
        raise AssertionError(url)

    def bar_calls(self, adjustment="all"):
        return [c for c in self.calls if c["url"] == BARS_URL and c["adjustment"] == adjustment]


def series(start="2016-01-04", end="2022-12-30", base=100.0, drift=0.0003, seed=0) -> pd.Series:
    idx = pd.bdate_range(start, end)
    rng = np.random.default_rng(seed)
    return pd.Series(base * np.exp(np.cumsum(drift + 0.01 * rng.standard_normal(len(idx)))), index=idx).round(4)


def bulk(tmp_path, fake, **kw) -> BulkBars:
    return BulkBars(SETTINGS, cache_dir=tmp_path, per_minute=10**6, session=fake, log=None, **kw)


# ------------------------------------------------------------------ 1. cache merge
def test_shorter_request_never_shrinks_cache(tmp_path):
    fake = FakeAlpaca({"SPY": series()})
    b = bulk(tmp_path, fake)
    full = b.fetch(["SPY"], date(2016, 1, 4), date(2022, 12, 30))["SPY"]
    assert full.index[-1] == pd.Timestamp("2022-12-30")
    n_calls = len(fake.calls)
    short = b.fetch(["SPY"], date(2016, 1, 1), date(2018, 12, 31))["SPY"]     # DEV-style shorter range
    assert len(fake.calls) == n_calls                                          # served from cache
    assert short.index[-1] <= pd.Timestamp("2018-12-31")
    on_disk = pd.read_pickle(tmp_path / "bulk_all" / "SPY.pkl")
    assert on_disk.index[0] == pd.Timestamp("2016-01-04") and on_disk.index[-1] == pd.Timestamp("2022-12-30")
    man = json.loads((tmp_path / "bulk_all" / "manifest.json").read_text())
    assert man["SPY"] == ["2016-01-04", "2022-12-30"]
    cov = b.coverage("all")["SPY"]
    assert cov["first_bar"] == "2016-01-04" and cov["last_bar"] == "2022-12-30" and cov["bars"] == len(on_disk)
    assert not list((tmp_path / "bulk_all").glob("*.tmp"))


def test_extension_downloads_only_the_missing_piece_and_merges(tmp_path):
    fake = FakeAlpaca({"QQQ": series(seed=1)})
    b = bulk(tmp_path, fake)
    b.fetch(["QQQ"], date(2016, 1, 4), date(2018, 12, 31))
    b.fetch(["QQQ"], date(2020, 1, 2), date(2022, 12, 30))       # disjoint later range: fills the gap too
    last = fake.bar_calls()[-1]
    assert pd.Timestamp(last["start"]) >= pd.Timestamp("2018-12-20")    # tail piece with a short overlap only
    on_disk = pd.read_pickle(tmp_path / "bulk_all" / "QQQ.pkl")
    expect = series(seed=1)
    assert on_disk.index.equals(expect.index)                            # contiguous, no duplicates
    assert np.allclose(on_disk["close"], expect)
    man = json.loads((tmp_path / "bulk_all" / "manifest.json").read_text())
    assert man["QQQ"] == ["2016-01-04", "2022-12-30"]
    # an earlier start extends the head the same way
    b.fetch(["QQQ"], date(2016, 1, 4), date(2017, 1, 1))
    assert len(fake.bar_calls()) == 2


def test_new_adjustment_base_triggers_full_redownload(tmp_path):
    fake = FakeAlpaca({"IEF": series(seed=2)})
    b = bulk(tmp_path, fake)
    b.fetch(["IEF"], date(2016, 1, 4), date(2019, 12, 31))
    fake.scale = 0.99            # a dividend since the first download rescaled all adjusted history
    out = b.fetch(["IEF"], date(2016, 1, 4), date(2022, 12, 30))["IEF"]
    starts = [c["start"] for c in fake.bar_calls()]
    assert starts[-1] == "2016-01-04"                                    # whole range fetched again
    r = out["close"].pct_change().dropna()
    assert r.abs().max() < 0.06                                          # no seam jump
    assert np.allclose(out["close"], series(seed=2) * 0.99)              # newer data wins everywhere


def test_merge_and_seam_helpers():
    idx = pd.bdate_range("2020-01-01", periods=6)
    old = pd.DataFrame({"close": [1.0, 2, 3, 4, 5, 6], "volume": 1.0}, index=idx)
    new_idx = idx[3:].append(pd.DatetimeIndex(["2020-01-09"]))
    new = pd.DataFrame({"close": [40.0, 50, 60, 70], "volume": 1.0}, index=new_idx)
    m = merge_bars(old, new)
    assert list(m["close"]) == [1, 2, 3, 40, 50, 60, 70] and m.index.is_unique
    assert merge_bars(None, new).equals(new)
    assert seam_consistent(old, old * 1.0001) and not seam_consistent(old, old.assign(close=old.close * 1.01))


def test_concurrent_writers_keep_the_union(tmp_path):
    fake = FakeAlpaca({"SPY": series(), "IEF": series(seed=3)})
    errors = []

    def worker(lo, hi):
        try:
            bulk(tmp_path, fake).fetch(["SPY", "IEF"], lo, hi)
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    ts = [threading.Thread(target=worker, args=a) for a in
          ((date(2016, 1, 4), date(2017, 12, 31)), (date(2019, 1, 2), date(2022, 12, 30)),
           (date(2016, 1, 4), date(2022, 12, 30)))]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert not errors
    for sym, seed in (("SPY", 0), ("IEF", 3)):
        on_disk = pd.read_pickle(tmp_path / "bulk_all" / f"{sym}.pkl")
        assert on_disk.index.equals(series(seed=seed).index)
    assert not list((tmp_path / "bulk_all").glob("*.tmp"))


# ------------------------------------------------------------------ 2. split repair
def bil_like(split_day="2017-11-30", mult=2.0) -> pd.DataFrame:
    idx = pd.bdate_range("2017-10-02", "2018-01-31")
    c = pd.Series(45.70 * np.linspace(1, 1.002, len(idx)), index=idx)
    c[c.index >= split_day] *= mult
    return pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1e6})


def test_detects_unadjusted_reverse_split_with_corporate_action_evidence():
    adj = bil_like()
    splits = ca.parse_split_actions({"corporate_actions": {"reverse_splits": [
        {"symbol": "BIL", "ex_date": "2017-11-30", "old_rate": 2, "new_rate": 1}]}})
    fixed, reps = ca.repair_unadjusted_splits(adj, adj, symbol="BIL", splits=splits)
    assert len(reps) == 1 and reps[0].evidence == "corporate_action" and reps[0].multiplier == pytest.approx(2.0)
    assert reps[0].date == "2017-11-30"
    assert fixed["close"].pct_change().abs().max() < 0.001
    assert fixed["close"].iloc[-1] == adj["close"].iloc[-1]
    assert fixed["volume"].iloc[0] == pytest.approx(0.5e6)


def test_quiet_instrument_rule_and_guards():
    adj = bil_like()
    reps = ca.detect_unadjusted_splits(adj, symbol="BIL")                 # no CA feed: cash ETF is quiet
    assert [r.evidence for r in reps] == ["quiet_instrument"]
    # a volatile stock doubling for real is left alone without corporate-action evidence
    s = series("2017-10-02", "2018-01-31", seed=4)
    s[s.index >= "2017-11-30"] *= 2.0
    vol = pd.DataFrame({"close": s, "volume": 1e6})
    assert ca.detect_unadjusted_splits(vol, symbol="XYZ") == []
    assert len(ca.detect_unadjusted_splits(vol, symbol="XYZ", require_evidence=False)) == 1
    # raw shows no jump → not an unadjusted split (reconcile_adjusted's job)
    flat_raw = bil_like(mult=1.0)
    assert ca.detect_unadjusted_splits(adj, flat_raw, symbol="BIL") == []
    # forward 4-for-1 split confirmed by the feed, on a tz-aware index
    fwd = bil_like(mult=0.25)
    fwd.index = fwd.index.tz_localize("America/New_York").tz_convert("UTC")
    splits = pd.DataFrame([{"symbol": "AAA", "ex_date": pd.Timestamp("2017-11-30"), "multiplier": 0.25}])
    fixed, reps = ca.repair_unadjusted_splits(fwd, symbol="AAA", splits=splits)
    assert reps and reps[0].multiplier == 0.25 and fixed["close"].pct_change().abs().max() < 0.001


def test_stock_inputs_wrapper_uses_shared_implementation():
    fixed, ev = si.repair_unadjusted_splits(bil_like()[["open", "high", "low", "close", "volume"]])
    assert ev == [(pd.Timestamp("2017-11-30"), pytest.approx(2.0))]
    assert fixed["close"].pct_change().abs().max() < 0.001


def test_bulkbars_repairs_adjusted_bars_on_read_and_keeps_cache_raw(tmp_path):
    c = bil_like()["close"]
    fake = FakeAlpaca({"BIL": c}, raw={"BIL": c * 1.25},
                      splits=[{"symbol": "BIL", "ex_date": "2017-11-30", "old_rate": 2, "new_rate": 1}])
    logs = []
    b = BulkBars(SETTINGS, cache_dir=tmp_path, per_minute=10**6, session=fake, log=logs.append)
    out = b.fetch(["BIL"], date(2017, 10, 2), date(2018, 1, 31))["BIL"]
    assert out["close"].pct_change().abs().max() < 0.001
    assert [r.evidence for r in b.repairs] == ["corporate_action"]
    assert any("split-repair" in m for m in logs)
    assert pd.read_pickle(tmp_path / "bulk_all" / "BIL.pkl")["close"].pct_change().abs().max() > 0.9   # vendor data
    assert "BIL" in json.loads((tmp_path / "bulk_all" / "splits.json").read_text())
    raw_out = b.fetch(["BIL"], date(2017, 10, 2), date(2018, 1, 31), adjustment="raw")["BIL"]
    assert raw_out["close"].pct_change().abs().max() > 0.9                                         # raw untouched
    untouched = BulkBars(SETTINGS, cache_dir=tmp_path, session=fake, log=None, repair_splits=False)
    assert untouched.fetch(["BIL"], date(2017, 10, 2), date(2018, 1, 31))["BIL"]["close"].pct_change().max() > 0.9


def test_alpaca_data_source_repairs_daily_bars():
    adj = bil_like()
    adj.index = (adj.index + pd.Timedelta(hours=5)).tz_localize("UTC")
    df = adj.assign(symbol="BIL").set_index("symbol", append=True).reorder_levels([1, 0])

    class Client:
        def get_stock_bars(self, req):
            return type("R", (), {"df": df})()

    splits = pd.DataFrame([{"symbol": "BIL", "ex_date": pd.Timestamp("2017-11-30"), "multiplier": 2.0}])
    src = AlpacaDataSource(SETTINGS, cache_dir=None, client=Client(), split_lookup=lambda s: splits, log=None)
    out = src.get_bars(["BIL"], Timeframe.DAY, pd.Timestamp("2017-10-01", tz="UTC").to_pydatetime(),
                       pd.Timestamp("2018-02-01", tz="UTC").to_pydatetime())["BIL"]
    assert out["close"].pct_change().abs().max() < 0.001 and len(src.repairs) == 1


# ------------------------------------------------------------------ 3. total-return benchmark
def spy_like():
    """Raw closes; Alpaca-style adjusted closes that apply the 2016-06-17 dividend but miss 2016-03-18."""
    idx = pd.bdate_range("2016-01-04", "2016-12-30")
    raw = pd.Series(200 * np.exp(np.cumsum(np.full(len(idx), 0.0004))), index=idx)
    divs = {pd.Timestamp("2016-03-18"): 1.05, pd.Timestamp("2016-06-17"): 1.08}
    yields = pd.Series({d: a / raw.loc[:d - pd.Timedelta(days=1)].iloc[-1] for d, a in divs.items()})
    f = pd.Series(1.0, index=idx)
    f[f.index < "2016-06-17"] *= 1 - yields[pd.Timestamp("2016-06-17")]     # only one dividend applied
    adj = raw * f
    frame = lambda s: pd.DataFrame({"open": s, "high": s, "low": s, "close": s, "volume": 1e6})  # noqa: E731
    return frame(adj), frame(raw), yields


def test_patch_missing_distributions():
    adj, raw, yields = spy_like()
    out, ev = bm.patch_missing_distributions(adj, raw, yields, symbol="SPY")
    assert [(e["ex_date"], e["status"]) for e in ev] == [("2016-03-18", "missing_patched")]
    r_out, r_adj = out["close"].pct_change(), adj["close"].pct_change()
    y = yields[pd.Timestamp("2016-03-18")]
    assert r_out["2016-03-18"] == pytest.approx((1 + r_adj["2016-03-18"]) / (1 - y) - 1, rel=1e-9)
    assert (r_out.drop(pd.Timestamp("2016-03-18")) - r_adj.drop(pd.Timestamp("2016-03-18"))).abs().max() < 1e-12
    assert out["close"].iloc[-1] == adj["close"].iloc[-1]
    again, ev2 = bm.patch_missing_distributions(out, raw, yields)
    assert ev2 == [] and np.allclose(again["close"], out["close"])        # idempotent


def test_benchmark_total_return_and_holdout_guard(tmp_path):
    adj, raw, yields = spy_like()

    class Bulk:
        def fetch(self, symbols, start, end, adjustment="all"):
            return {"SPY": (adj if adjustment == "all" else raw).loc[pd.Timestamp(start):pd.Timestamp(end)]}

    divs = pd.Series({d: y * raw["close"].loc[:d - pd.Timedelta(days=1)].iloc[-1] for d, y in yields.items()})
    pd.to_pickle({"data": (raw, divs), "fetched": "test"}, tmp_path / "yahoo_SPY.pkl")
    out = bm.benchmark_total_return("SPY", "2016-01-04", "2016-12-30", bulk=Bulk(), longhist_cache=tmp_path, log=None)
    assert out.attrs["method"] == "alpaca_patched" and len(out.attrs["distribution_patches"]) == 1
    with pytest.raises(HoldoutViolation):
        bm.benchmark_total_return("SPY", "2016-01-04", "2023-06-30", bulk=Bulk(), longhist_cache=tmp_path)


def test_with_total_return_benchmark_only_touches_tagged_alpaca_panels(monkeypatch, tmp_path):
    adj, raw, yields = spy_like()
    idx = adj.index
    px = pd.DataFrame({"A": np.linspace(10, 12, len(idx))}, index=idx)
    vol = pd.DataFrame({"A": 1e6}, index=idx)
    p = Panels(open=px, high=px, low=px, close=px, volume=vol, benchmark=adj)
    assert bm.with_total_return_benchmark(p, raw=raw, yields=yields) is p          # untagged: no-op
    tagged = Panels(open=px, high=px, low=px, close=px, volume=vol, benchmark=adj,
                    meta={"benchmark_source": "alpaca_bulk_all:SPY"})
    out = bm.with_total_return_benchmark(tagged, raw=raw, yields=yields, log=None)
    assert out.meta["benchmark_adjustment"] == bm.TR_PATCHED and len(out.meta["benchmark_patches"]) == 1
    assert bm.with_total_return_benchmark(out, raw=raw, yields=yields) is out       # already patched

    # run_dev: default ON, tags the registry row; OFF leaves the benchmark alone
    real = bm.with_total_return_benchmark
    monkeypatch.setattr(bm, "with_total_return_benchmark",
                        lambda panels, **kw: real(panels, raw=raw, yields=yields, **kw))

    class Hold(research.SignalStrategy):
        name = "hold_test"

        def weights(self, data, fundamentals=None):
            return pd.DataFrame(1.0, index=data.index, columns=data.symbols)

    reg = tmp_path / "t.csv"
    on = research.run_dev(Hold(), tagged, registry=reg, start=None)
    off = research.run_dev(Hold(), tagged, registry=reg, start=None, benchmark_total_return=False)
    assert on.bench_metrics.cagr > off.bench_metrics.cagr
    notes = list(research.load_trials(reg)["notes"].fillna(""))
    assert "[bench:spy_tr_patched]" in notes[0] and "[bench" not in notes[1]
