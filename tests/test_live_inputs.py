"""Live fundamentals provider (data/live_inputs.py): offline, synthetic EDGAR + prices.

The key test is the equivalence check: for a past date, `live_fundamentals(asof)` must equal the
backtest panels built the way `scripts/build_stock_inputs.py` builds them (same facts, prices
and trades), row for row.
"""
from __future__ import annotations

import json
from datetime import date

import numpy as np
import pandas as pd
import pytest
import requests

from alpha_bot.backtest.vector import Panels
from alpha_bot.data import edgar
from alpha_bot.data import live_inputs as li
from alpha_bot.data import stock_inputs as si
from alpha_bot.strategies.library import QualityCore

CIKS = {"AAA": 1001, "BBB": 1002, "CCC": 1003}       # CCC is a bank (SIC 6022)
SIC = {1001: 3571, 1002: 2834, 1003: 6022}
SPLIT = {"BBB": (pd.Timestamp("2021-06-15"), 2.0)}    # 2-for-1


# ---------------------------------------------------------------------- synthetic data
def _sessions(start="2016-01-04", end="2023-03-31") -> pd.DatetimeIndex:
    return pd.bdate_range(start, end)


def _facts_json(cik: int, seed: int, split: tuple | None = None) -> dict:
    rng = np.random.default_rng(seed)
    rev, cogs, ni, cfo, assets, shares = ([] for _ in range(6))
    accn = iter(range(1, 10_000))
    sh = 1e8
    a0 = 5e9
    for y in range(2015, 2023):
        ytd_cfo = 0.0
        fy_rev = fy_cogs = fy_ni = 0.0
        for q in range(1, 5):
            start = pd.Timestamp(y, 3 * q - 2, 1)
            end = start + pd.offsets.MonthEnd(3)
            r = 1e9 * (1 + 0.02 * (y - 2012)) * (1 + 0.1 * rng.standard_normal())
            c = r * (0.6 + 0.05 * rng.standard_normal())
            n = r * (0.1 + 0.08 * rng.standard_normal())
            cf = n * (1.2 + 0.3 * rng.standard_normal())
            ytd_cfo += cf
            fy_rev, fy_cogs, fy_ni = fy_rev + r, fy_cogs + c, fy_ni + n
            a0 *= 1 + 0.01 * rng.standard_normal() + 0.005
            sh *= 1 + 0.004 * rng.standard_normal()
            if split and end >= split[0] and end - pd.offsets.MonthEnd(3) < split[0]:
                sh *= split[1]
            form = "10-K" if q == 4 else "10-Q"
            filed = end + pd.Timedelta(days=60 if q == 4 else 40)
            a = f"0000{cik}-{next(accn):06d}"
            e = {"accn": a, "fy": y, "fp": "FY" if q == 4 else f"Q{q}", "form": form, "filed": str(filed.date())}
            s_end, s_start = str(end.date()), str(start.date())
            if q < 4:
                rev.append({**e, "start": s_start, "end": s_end, "val": r})
                cogs.append({**e, "start": s_start, "end": s_end, "val": c})
                ni.append({**e, "start": s_start, "end": s_end, "val": n})
            else:
                ys = str(pd.Timestamp(y, 1, 1).date())
                rev.append({**e, "start": ys, "end": s_end, "val": fy_rev})
                cogs.append({**e, "start": ys, "end": s_end, "val": fy_cogs})
                ni.append({**e, "start": ys, "end": s_end, "val": fy_ni})
                nine = fy_ni - n
                ni.append({**e, "start": ys, "end": str((end - pd.offsets.MonthEnd(3)).date()), "val": nine,
                           "fp": "FY"})
            cfo.append({**e, "start": str(pd.Timestamp(y, 1, 1).date()), "end": s_end, "val": ytd_cfo})
            assets.append({**e, "end": s_end, "val": a0})
            shares.append({**e, "end": str((filed - pd.Timedelta(days=5)).date()), "val": round(sh)})
    usd = {"units": {}}

    def tag(rows):
        return {"units": {"USD": rows}}
    return {"cik": cik, "entityName": f"Co {cik}", "facts": {
        "us-gaap": {"Revenues": tag(rev), "CostOfRevenue": tag(cogs), "NetIncomeLoss": tag(ni),
                    "NetCashProvidedByUsedInOperatingActivities": tag(cfo), "Assets": tag(assets)},
        "dei": {"EntityCommonStockSharesOutstanding": {"units": {"shares": shares}}, "Unused": usd}}}


def _prices() -> tuple[pd.DataFrame, pd.DataFrame]:
    idx = _sessions()
    rng = np.random.default_rng(7)
    raw, adj = {}, {}
    for i, s in enumerate(["AAA", "BBB", "CCC", "SPY"]):
        px = 50 * np.exp(np.cumsum(0.01 * rng.standard_normal(len(idx)))) * (1 + i)
        r = pd.Series(px, index=idx)
        a = r * np.linspace(0.8, 1.0, len(idx))         # dividends: adjusted < raw, drifting
        if s in SPLIT:
            d, ratio = SPLIT[s]
            r = r.where(idx >= d, r * ratio)             # raw price halves at the split
        raw[s], adj[s] = r, a
    return pd.DataFrame(raw), pd.DataFrame(adj)


def _trades() -> pd.DataFrame:
    rows = []
    rng = np.random.default_rng(3)
    for tk, cik in CIKS.items():
        for j, d in enumerate(pd.bdate_range("2016-01-04", "2023-03-31", freq="7B")):
            rows.append({"accession": f"{cik}-{j}", "filing_date": d, "issuer_cik": cik, "issuer_ticker": tk,
                         "owner_cik": int(rng.integers(1, 6)), "code": "P" if rng.random() < 0.4 else "S",
                         "plan_10b5_1": bool(rng.random() < 0.2), "trans_date": d - pd.Timedelta(days=2),
                         "shares": float(rng.integers(100, 1000)), "price": 10.0})
    df = pd.DataFrame(rows)
    df["issuer_cik"] = df["issuer_cik"].astype("Int64")
    df["owner_cik"] = df["owner_cik"].astype("Int64")
    return df


class FakeFetcher:
    def __init__(self, pages: dict[str, bytes]) -> None:
        self.pages = dict(pages)
        self.calls: list[str] = []

    def get(self, url):
        self.calls.append(url)
        return self.pages.get(url)

    def map(self, fn, items):
        return [fn(x) for x in items]


class FakePrices:
    def __init__(self, raw: pd.DataFrame, adj: pd.DataFrame) -> None:
        self.raw, self.adj = raw, adj
        self.calls: list[tuple] = []

    def daily_bars(self, symbols, start, end, adjustment="all"):
        self.calls.append((tuple(symbols), start, end, adjustment))
        src = self.raw if adjustment == "raw" else self.adj
        out = {}
        for s in symbols:
            if s in src:
                c = src[s].loc[pd.Timestamp(start):pd.Timestamp(end)].dropna()
                out[s] = pd.DataFrame({"open": c, "high": c, "low": c, "close": c, "volume": 1e6})
        return out


def _pages(facts: dict[int, dict]) -> dict[str, bytes]:
    tickers = {str(i): {"cik_str": c, "ticker": t, "title": f"Co {c}"} for i, (t, c) in enumerate(CIKS.items())}
    p = {edgar.TICKERS_URL: json.dumps(tickers).encode()}
    for c, j in facts.items():
        p[edgar.FACTS_URL.format(cik=c)] = json.dumps(j).encode()
        p[si.SUBMISSIONS_URL.format(cik=c)] = json.dumps({"sic": str(SIC[c])}).encode()
    return p


@pytest.fixture(scope="module")
def world():
    facts_json = {c: _facts_json(c, seed=c, split=SPLIT.get(t)) for t, c in CIKS.items()}
    raw, adj = _prices()
    return facts_json, raw, adj, _trades()


def _backtest(world, asof):
    """The backtest construction (scripts/build_stock_inputs.py) on the same synthetic data."""
    facts_json, raw, adj, trades = world
    raw, adj = raw.loc[:asof], adj.loc[:asof]
    facts = {c: edgar.parse_company_facts(j) for c, j in facts_json.items()}
    me = pd.DatetimeIndex(pd.Series(raw.index, index=raw.index).groupby(raw.index.to_period("M")).max().values)
    me = me[me <= asof][-40:]      # a longer consecutive grid than live uses (18 rows + 12 lags)
    cik_of = dict(CIKS)
    fund = edgar.fundamentals_panel(list(facts), me, facts=facts)
    financial = {t for t, c in CIKS.items() if 6000 <= SIC[c] <= 6999}
    sig = si.fundamental_signal_panels(fund, me, cik_of, raw[list(CIKS)], adj[list(CIKS)], financial)
    ev = {c: si.sue_events(f[f["metric"] == "net_income"]) for c, f in facts.items()}
    sig["sue"] = si.sue_panel({t: ev[c] for t, c in CIKS.items()}, me)
    sig["insider"] = si.insider_panel(trades[trades["filing_date"] <= asof],
                                      {t: edgar.cik_history(c) for t, c in CIKS.items()}, me)
    return sig


def _live(world, asof, tmp_path, fetcher=None, today=None, **kw):
    facts_json, raw, adj, trades = world
    fetcher = fetcher or FakeFetcher(_pages(facts_json))
    prices = FakePrices(raw.loc[:asof], adj.loc[:asof])
    out = li.live_fundamentals(asof=asof, symbols=list(CIKS), cache_dir=tmp_path / "edgar", fetcher=fetcher,
                               prices=prices, insider_source=lambda a, b: trades,
                               today=today or (pd.Timestamp(asof) + pd.Timedelta(days=3)).date(),
                               log=None, workers=1, **kw)
    return out, fetcher, prices


# ---------------------------------------------------------------------- tests
@pytest.mark.parametrize("asof", ["2021-12-31", "2022-07-29"])
def test_live_equals_backtest(world, tmp_path, asof):
    asof = pd.Timestamp(asof)
    bt = _backtest(world, asof)
    out, _, _ = _live(world, asof, tmp_path)
    rows = out["meta"]["rows"]
    assert rows[-1] == asof and len(rows) == li.ROW_MONTHS
    for name in ("gross_profitability", "accruals", "net_issuance", "sue", "insider"):
        live = out["signals"][name]
        ref = bt[name].reindex(index=rows, columns=live.columns)
        assert live.notna().to_numpy().sum() > 0 or name == "gross_profitability"
        pd.testing.assert_frame_equal(live.astype(float), ref.astype(float), check_freq=False, rtol=1e-9,
                                      check_names=False, obj=name)
    # the split month is inside the 12-month window for BBB at 2021-12: issuance stays small
    assert abs(out["signals"]["net_issuance"].at[pd.Timestamp("2021-12-31"), "BBB"]) < 0.1 \
        if asof == pd.Timestamp("2021-12-31") else True
    assert out["meta"]["financial"] == ["CCC"]
    assert out["signals"]["accruals"]["CCC"].isna().all()
    sa = out["signals"]["shares_out_split_adj"]
    assert (sa.notna().sum() > 0).all()


def test_split_adjusted_shares_basis(world, tmp_path):
    out, _, _ = _live(world, pd.Timestamp("2021-06-30"), tmp_path)
    s = out["signals"]
    d = pd.Timestamp("2021-06-30")      # latest BBB share count predates the 2021-06-15 split
    assert s["shares_out_split_adj"].at[d, "BBB"] == pytest.approx(2 * s["shares_out"].at[d, "BBB"])
    assert s["shares_out_split_adj"].at[d, "AAA"] == pytest.approx(s["shares_out"].at[d, "AAA"])


def test_result_cache_and_incremental_refresh(world, tmp_path):
    asof = pd.Timestamp("2022-07-29")
    out1, f1, _ = _live(world, asof, tmp_path)
    facts_urls = [u for u in f1.calls if "companyfacts" in u]
    assert len(facts_urls) == 3 and not out1["meta"]["cache_hit"]
    # same month-end again (a non-rebalance day): cache hit, no SEC call at all
    f2 = FakeFetcher(f1.pages)
    out2, _, _ = _live(world, pd.Timestamp("2022-08-10"), tmp_path, fetcher=f2)
    assert out2["meta"]["cache_hit"] and f2.calls == []
    pd.testing.assert_frame_equal(out2["signals"]["accruals"], out1["signals"]["accruals"])
    # next month-end: the daily index lists a 10-Q for AAA only → only AAA is re-fetched
    today = pd.Timestamp("2022-09-01")
    idx_url = li.INDEX_URL.format(y=2022, q=3)
    pages = dict(f1.pages)
    pages[idx_url + "index.json"] = json.dumps({"directory": {"item": [
        {"name": "master.20220805.idx"}, {"name": "master.20220831.idx"}]}}).encode()
    pages[idx_url + "master.20220805.idx"] = (
        b"CIK|Company Name|Form Type|Date Filed|File Name\n----\n"
        b"1001|CO 1001|10-Q|20220805|edgar/data/1001/x.txt\n1002|CO 1002|8-K|20220805|edgar/data/1002/y.txt\n"
    )
    pages[idx_url + "master.20220831.idx"] = b"CIK|Company Name|Form Type|Date Filed|File Name\n"
    f3 = FakeFetcher(pages)
    out3, _, _ = _live(world, pd.Timestamp("2022-08-31"), tmp_path, fetcher=f3, today=today.date())
    assert [u for u in f3.calls if "companyfacts" in u] == [edgar.FACTS_URL.format(cik=1001)]
    assert out3["meta"]["refresh"]["dirty"] == 1
    st = json.loads((tmp_path / "edgar" / "state.json").read_text())
    assert st["index_through"] == "2022-08-31" and st["dirty"] == {}
    bt = _backtest(world, pd.Timestamp("2022-08-31"))
    rows = out3["meta"]["rows"]
    for name in ("gross_profitability", "accruals", "net_issuance", "sue"):
        pd.testing.assert_frame_equal(out3["signals"][name].astype(float),
                                      bt[name].reindex(index=rows, columns=list(CIKS)).astype(float),
                                      check_freq=False, check_names=False, obj=name)


def test_memo_survives_and_is_invalidated(world, tmp_path):
    asof = pd.Timestamp("2022-07-29")
    out1, f1, _ = _live(world, asof, tmp_path, use_result_cache=False)
    memo = li.load_memo(tmp_path / "edgar", 1001, {"1001": str((asof + pd.Timedelta(days=3)).date())})
    assert len(memo["snap"]) > 5 and memo["_n"][0] == len(memo["snap"])
    # a re-fetch on a later date drops entries filed on/after the previous fetch − 2 days
    later = li.load_memo(tmp_path / "edgar", 1001, {"1001": "2030-01-01"})
    assert later["_n"] == (-1, -1)
    cut = pd.Timestamp(asof + pd.Timedelta(days=3)) - pd.Timedelta(days=2)
    assert all(d < cut for d in later["snap"])
    # a second uncached run with a warm memo reproduces the same numbers
    out2, _, _ = _live(world, asof, tmp_path, use_result_cache=False)
    for k in out1["signals"]:
        pd.testing.assert_frame_equal(out1["signals"][k], out2["signals"][k])


def test_auto_insider_source_uses_form4_live(monkeypatch):
    monkeypatch.delenv("ALPHA_BOT_INSIDER_SOURCE", raising=False)
    fn, desc = li.resolve_live_insider_source("auto")
    assert fn is li.FORM4_LIVE and "load_recent_insider_trades" in desc
    tmap = pd.DataFrame({"ticker": ["XOM", "BRK-B"], "cik": [2115436, 1067983], "title": ["x", "y"]})
    assert li._issuer_ciks(tmap, ["XOM", "BRK.B", "ZZZZ"]) == {2115436, 34088, 1067983}


def test_month_end_grid_rules():
    s = pd.bdate_range("2020-01-01", "2022-12-30")
    g = li.month_end_grid(s, pd.Timestamp("2022-11-15"), n_rows=3, lag=2)
    assert list(g.strftime("%Y-%m-%d")) == ["2022-06-30", "2022-07-29", "2022-08-31", "2022-09-30", "2022-10-31"]
    g = li.month_end_grid(s[s <= "2022-11-30"], pd.Timestamp("2022-11-30"), n_rows=2, lag=0)
    assert g[-1] == pd.Timestamp("2022-11-30")
    # a calendar extending past asof decides whether asof's month is complete
    hol = s[s != pd.Timestamp("2022-09-30")]             # pretend 09-30 is a holiday
    g = li.month_end_grid(hol, pd.Timestamp("2022-09-29"), n_rows=1, lag=0)
    assert g[-1] == pd.Timestamp("2022-09-29")
    with pytest.raises(ValueError):
        li.month_end_grid(s, pd.Timestamp("2020-02-15"), n_rows=6, lag=12)


def test_parse_master_index():
    body = (b"Description: x\n\nCIK|Company Name|Form Type|Date Filed|File Name\n-----\n"
            b"320193|Apple Inc.|10-Q|20261030|edgar/data/320193/a.txt\n"
            b"320193|Apple Inc.|4|20261030|edgar/data/320193/b.txt\n"
            b"19617|JPMORGAN|10-K/A|20261029|edgar/data/19617/c.txt\n"
            b"789019|MSFT|8-K|20261030|edgar/data/789019/d.txt\n")
    assert li.parse_master_index(body) == {320193: "2026-10-30", 19617: "2026-10-29"}


def test_insider_source_resolution(monkeypatch):
    fn, desc = li.resolve_live_insider_source(lambda a, b: None)
    assert callable(fn)
    assert li.resolve_live_insider_source(None)[0] is None
    monkeypatch.setenv("ALPHA_BOT_INSIDER_SOURCE", "alpha_bot.data.live_inputs:dedupe_trades")
    fn, desc = li.resolve_live_insider_source("auto")
    assert fn is li.dedupe_trades and "dedupe_trades" in desc


def test_live_insider_failure_falls_back_with_warning(world, tmp_path):
    facts_json, raw, adj, trades = world

    def boom(a, b):
        raise RuntimeError("feed down")
    out = li.live_fundamentals(asof="2022-07-29", symbols=list(CIKS), cache_dir=tmp_path / "e",
                               fetcher=FakeFetcher(_pages(facts_json)), prices=FakePrices(raw, adj),
                               insider_source=boom, today=pd.Timestamp("2022-08-01").date(), log=None, workers=1)
    w = " ".join(out["meta"]["warnings"])
    assert "feed down" in w and "understated" in w
    assert (out["signals"]["insider"].fillna(0) == 0).all().all()


@pytest.mark.parametrize("how", ["feed down", "filings refused", "a few filings refused"])
def test_a_failed_insider_feed_is_never_cached_for_the_month(world, tmp_path, how):
    """2026-12-29: the night prewarm's feed failed; the morning trade then got the understated counts as a cache hit."""
    facts_json, raw, adj, trades = world
    asof, healthy = pd.Timestamp("2022-07-29"), []

    def feed(a, b):
        if healthy:
            return trades
        if how == "feed down":
            raise requests.ConnectionError("SEC down")
        part = trades.iloc[:0].copy()
        part.attrs["failed"] = li.MAX_FAILED_FORM4 + (how == "filings refused")
        return part

    def run(day):
        return li.live_fundamentals(asof=asof, symbols=list(CIKS), cache_dir=tmp_path / "e", log=None, workers=1,
                                    fetcher=FakeFetcher(_pages(facts_json)), opp_insider=True, insider_source=feed,
                                    prices=FakePrices(raw.loc[:asof], adj.loc[:asof]), today=pd.Timestamp(day).date())
    night = run("2022-07-30")
    final = how == "a few filings refused"      # one filing SEC never serves must not force a rebuild every morning
    assert night["meta"]["incomplete"] is not final and not night["signals"]["insider_opp"].iloc[-1].gt(0).any()
    healthy.append(True)
    morning = run("2022-08-01")
    assert morning["meta"]["cache_hit"] is final
    assert morning["signals"]["insider_opp"].iloc[-1].gt(0).any() == (not final)


def test_form4_live_source_reports_unread_filings(tmp_path, monkeypatch):
    from alpha_bot.data import form4_live
    acc = [f"0000000001-26-{i:06d}" for i in range(8)]

    class Client(edgar.EdgarClient):
        def __init__(self, *_a, **_k):
            self.cache_dir = tmp_path

        def get(self, url, retries=4):
            if url.endswith("index.json"):
                return json.dumps({"directory": {"item": [{"name": "master.20261015.idx"}]}}).encode()
            if url.endswith(".idx"):
                return "".join(f"1001|CO|4|20261015|edgar/data/1001/{a}.txt\n" for a in acc).encode()
            r = requests.Response()
            r.status_code = 403
            raise requests.HTTPError("403", response=r)
    monkeypatch.setattr(edgar, "EdgarClient", Client)
    df = li.form4_live_source(tmp_path, {1001})("2026-10-01", "2026-12-31")
    assert len(df) == 0 and df.attrs["failed"] == 8
    assert form4_live.failed_filings(Client(), "2026-10-16", "2026-12-31") == 0


def test_prefer_successors():
    tmap = pd.DataFrame({"ticker": ["XOM"], "cik": [2115436], "title": ["x"]})
    cmap = pd.DataFrame({"base": ["XOM", "AAA"], "cik": [34088, 5], "source": ["form4", "form4"],
                         "n_filings": [9, 9]}, index=pd.Index(["XOM", "AAA"], name="instrument"))
    out = li.prefer_successors(cmap, tmap)
    assert out.at["XOM", "cik"] == 2115436 and out.at["AAA", "cik"] == 5


def test_quality_core_runs_on_live_inputs(world, tmp_path):
    asof = pd.Timestamp("2022-07-29")
    out, _, _ = _live(world, asof, tmp_path)
    _, raw, adj, _ = world
    idx = adj.loc[:asof].index[-320:]
    bars = {s: pd.DataFrame({f: adj.loc[idx, s] for f in ("open", "high", "low", "close")}).assign(volume=1e6)
            for s in CIKS}
    p = Panels.from_bars(bars)
    p.universe = p.close.notna()
    w = QualityCore(top_n=2, exit_rank=3).weights(p, out)
    assert (w.loc[asof] > 0).sum() == 2 and w.loc[asof].max() == pytest.approx(0.10)   # 10% cap


def test_live_stmom_inputs_equal_backtest_builder(world, tmp_path):
    from alpha_bot.strategies.round2 import build_stmom_inputs, share_events
    facts_json, raw, adj, trades = world
    asof = pd.Timestamp("2022-07-29")
    idx = adj.loc[:asof].index[-320:]
    bars = {}
    for s in CIKS:
        f = pd.Series(1.0, index=idx)
        if s in SPLIT:
            f = f.where(idx >= SPLIT[s][0], SPLIT[s][1])      # adjusted volume = raw × later splits
        bars[s] = pd.DataFrame({c: adj.loc[idx, s] for c in ("open", "high", "low", "close")}).assign(volume=1e6 * f)
    p = Panels.from_bars(bars)
    p.universe = p.close.notna()
    p.meta["calendar"] = idx
    out = li.live_stmom_inputs(p, asof, list(CIKS), cache_dir=tmp_path / "edgar",
                               fetcher=FakeFetcher(_pages(facts_json)),
                               prices=FakePrices(raw.loc[:asof], adj.loc[:asof]),
                               insider_source=lambda a, b: trades, today=pd.Timestamp("2022-08-01").date(),
                               log=None, workers=1)
    dates = out["meta"]["rows"]
    assert len(dates) >= 14 and dates[-1] == asof
    ev = {t: share_events([facts_json[c]]) for t, c in CIKS.items()}
    ref, _ = build_stmom_inputs(p, raw.loc[idx, list(CIKS)], pd.DataFrame(1e6, index=idx, columns=list(CIKS)),
                                {t: e[e["filed"] <= asof] for t, e in ev.items()}, {"CCC"}, dates)
    for k in ("shares", "mcap", "non_financial"):
        pd.testing.assert_frame_equal(out[k], ref[k], obj=k)
    assert out["mcap"].iloc[-1].notna().all() and not out["non_financial"]["CCC"].any()


def test_slot_config_carries_the_fundamentals_provider(tmp_path):
    import yaml

    from alpha_bot.execution.live import build_parser, config_from_args, resolve_slot
    from alpha_bot.execution.slots import SlotConfigError, parse_slots
    doc = yaml.safe_load(open("config/paper_slots.yml"))
    doc["slots"]["slot3"].update(strategy="quality_core", params={}, symbols=None,
                                 fundamentals="alpha_bot.data.live_inputs:live_fundamentals")
    f = tmp_path / "slots.yml"
    f.write_text(yaml.safe_dump(doc))
    a = build_parser().parse_args(["--slot", "slot3", "--slots-file", str(f), "--root", str(tmp_path)])
    cfg = config_from_args(a, resolve_slot(a, env={}))
    assert cfg.fundamentals == "alpha_bot.data.live_inputs:live_fundamentals" and cfg.symbols is None
    doc["slots"]["slot3"]["fundamentals"] = "not-a-provider"
    with pytest.raises(SlotConfigError, match="module:function"):
        parse_slots(doc)


def test_opportunistic_insider_panel_equals_backtest_rule(world, tmp_path):
    """SM-1's insider_opp: CMP non-routine, non-10b5-1 open-market buyers, 90 days, lag 1 (live == backtest)."""
    from alpha_bot.strategies.freakonomics import opportunistic_trades
    _, _, _, trades = world
    asof = pd.Timestamp("2022-07-29")
    out, _, _ = _live(world, asof, tmp_path, opp_insider=True)
    rows = out["meta"]["rows"]
    t = trades[trades["filing_date"] <= asof].copy()
    ref = si.insider_panel(opportunistic_trades(edgar.flag_routine(t)),
                           {k: edgar.cik_history(c) for k, c in CIKS.items()}, rows, window_days=90, lag_days=1)
    got = out["signals"]["insider_opp"]
    pd.testing.assert_frame_equal(got.astype(float), ref.reindex(columns=got.columns).astype(float),
                                  check_freq=False, check_names=False)
    assert (got <= out["signals"]["insider"]).all().all()          # routine buys removed, never added
    plain, _, _ = _live(world, asof, tmp_path)                        # separate result-cache entry
    assert "insider_opp" not in plain["signals"]


def test_live_smallmid_inputs_feed_sm1_and_flag_missing_13d_coverage(world, tmp_path):
    from alpha_bot.strategies.smallmid import SmallMidComposite
    facts_json, raw, adj, trades = world
    asof = pd.Timestamp("2022-07-29")
    out = li.live_smallmid_inputs(asof=asof, symbols=list(CIKS), cache_dir=tmp_path / "edgar",
                                  fetcher=FakeFetcher(_pages(facts_json)),
                                  prices=FakePrices(raw.loc[:asof], adj.loc[:asof]),
                                  insider_source=lambda a, b: trades, today=(asof + pd.Timedelta(days=3)).date(),
                                  log=None, workers=1)
    sig = out["signals"]
    assert set(sig) == {"gross_profitability", "accruals", "net_issuance", "insider_opp", "activist_13d"}
    a = sig["activist_13d"]
    k = li.LIVE_13D_ROWS
    assert a.iloc[:-k].isna().all().all() and (a.iloc[-k:].fillna(0) == 0).all().all()
    # no daily index for asof yet (404 within 3 days of today): coverage incomplete → flagged, not cached
    assert out["meta"]["incomplete"] and any("13D index" in w for w in out["meta"]["warnings"])
    assert not list((tmp_path / "edgar" / "results").glob("*_smallmid_*"))
    idx = adj.loc[:asof].index[-420:]
    bars = {s: pd.DataFrame({f: adj.loc[idx, s] for f in ("open", "high", "low", "close")}).assign(volume=1e6)
            for s in CIKS}
    p = Panels.from_bars(bars)
    p.universe = p.close.notna()
    w = SmallMidComposite(top_n=2, exit_rank=3).weights(p, out)
    assert (w.loc[asof] > 0).sum() == 2 and w.loc[asof].max() == pytest.approx(0.02)     # 2% name cap


# ====================================================================== a new quarter's EDGAR directory (2027-01-04)
# Mon 2027-01-04 scans Dec 30 .. Jan 3 and so asks for 2027/QTR1, which may not exist yet: SEC answers 403 for anything
# missing. That must not stop the stock slots' month-start rebalance.
_Q4 = li.INDEX_URL.format(y=2026, q=4)


class _NewQuarterFetcher:
    def __init__(self, status: int = 403) -> None:
        self.status, self.calls = status, []

    def get(self, url):
        self.calls.append(url)
        if url == _Q4 + "index.json":
            return json.dumps({"directory": {"item": [{"name": "master.20261230.idx"},
                                                      {"name": "master.20261231.idx"}]}}).encode()
        if url.startswith(_Q4):
            return b"1001|CO|10-Q|20261231|edgar/data/1001/x.txt\n" if "1231" in url else b""
        r = requests.Response()
        r.status_code = self.status
        raise requests.HTTPError(f"{self.status}", response=r)

    def map(self, fn, items):
        return [fn(x) for x in items]


def _dec29_store(tmp_path, f):
    st = li.EdgarStore(tmp_path, f, None)
    st.state["index_through"] = "2026-12-29"
    return st


def test_a_quarter_without_a_directory_yet_is_no_error(tmp_path):
    st = _dec29_store(tmp_path, _NewQuarterFetcher())
    assert st.scan_daily_index(date(2027, 1, 4)) == {1001: "2026-12-31"}
    assert st.state["index_through"] == "2026-12-31"        # the 2027 days are still to be read


@pytest.mark.parametrize("today,status", [(date(2027, 1, 20), 403), (date(2027, 1, 4), 500)])
def test_other_refusals_still_stop_the_build(tmp_path, today, status):
    with pytest.raises(requests.HTTPError):
        _dec29_store(tmp_path, _NewQuarterFetcher(status)).scan_daily_index(today)
