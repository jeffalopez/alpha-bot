"""Exploration X-CEF / X-MA / X-MM: parsing and point-in-time tests (no network)."""
from __future__ import annotations

import io
import zipfile

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.research import _clip_obj
from alpha_bot.backtest.vector import FIELDS, Panels
from alpha_bot.data import cef as C
from alpha_bot.data import edgar_search as es
from alpha_bot.data import macro_predictors as M
from alpha_bot.data import merger_deals as MD
from alpha_bot.data.xlsx import read_xlsx
from alpha_bot.strategies.explore_special import (
    CefDiscountZ,
    CefEqualWeight,
    MergerArbCash,
    SpyVolTargetMacro,
    annualized_spread,
    discount_z,
)
from alpha_bot.strategies.library import SpyVolTarget
from alpha_bot.strategies.signal import check_no_lookahead


# ------------------------------------------------------------------ xlsx
def _xlsx(rows: list[list]) -> bytes:
    strings: list[str] = []

    def cell(ref, v):
        if isinstance(v, str):
            strings.append(v)
            return f'<c r="{ref}" t="s"><v>{len(strings) - 1}</v></c>'
        return f'<c r="{ref}"><v>{v}</v></c>'
    body = "".join(f'<row r="{i + 1}">' + "".join(cell(f"{chr(65 + j)}{i + 1}", v) for j, v in enumerate(r)
                                                   if v is not None) + "</row>" for i, r in enumerate(rows))
    ns = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    rns = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("xl/workbook.xml", f'<workbook {ns} {rns}><sheets><sheet name="Monthly" sheetId="1" r:id="rId1"/>'
                                      "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", f"<worksheet {ns}><sheetData>{body}</sheetData></worksheet>")
        sst = "".join(f"<si><t>{s}</t></si>" for s in strings)
        z.writestr("xl/sharedStrings.xml", f"<sst {ns}>{sst}</sst>")
    return buf.getvalue()


def test_read_xlsx_values_and_gaps():
    df = read_xlsx(_xlsx([["yyyymm", "price", "x"], [202211, 3.5, None], [202212, 4.0, 7]]))["Monthly"]
    assert list(df.columns) == ["yyyymm", "price", "x"]
    assert df["price"].tolist() == [3.5, 4.0]
    assert np.isnan(df["x"].iloc[0]) and df["x"].iloc[1] == 7


# ------------------------------------------------------------------ macro predictors
def test_release_lags():
    assert M.quarter_release(20194) == pd.Period("2020-03", "M")
    assert M.quarter_release(20201) == pd.Period("2020-06", "M")
    assert M.annual_release(2019, 6) == pd.Period("2020-06", "M")


def test_bearish_vs_median_uses_only_released_values():
    rel = pd.Series([1.0, 2.0, 3.0, 10.0], index=pd.PeriodIndex(["2000-01", "2000-02", "2000-03", "2000-06"], freq="M"))
    months = pd.period_range("2000-01", "2000-07", freq="M")
    b = M.bearish_vs_median(rel, months, "above", min_history=2)
    assert np.isnan(b["2000-01"])                       # only one value released
    assert b["2000-02"] == 1.0                          # 2 > median(1, 2)
    assert b["2000-05"] == 1.0                          # still the March value, 10 not known yet
    # the June value must not leak into May: changing it leaves May untouched
    rel2 = rel.copy()
    rel2.iloc[-1] = -100.0
    assert M.bearish_vs_median(rel2, months, "above", 2)["2000-05"] == b["2000-05"]
    assert M.bearish_vs_median(rel2, months, "above", 2)["2000-06"] == 0.0


def test_tchi_bearish_rules():
    up = pd.Series(np.arange(1.0, 30.0), index=pd.period_range("2000-01", periods=29, freq="M"))
    assert M.tchi_bearish(up).dropna().eq(0.0).all()
    assert M.tchi_bearish(up[::-1].reset_index(drop=True).set_axis(up.index)).dropna().eq(1.0).all()
    assert M.tchi_bearish(up).iloc[:11].isna().all()     # needs 12 months for MA(12)/MOM(12)


def test_vrp_monthly_is_causal():
    idx = pd.bdate_range("2010-01-01", "2010-06-30")
    rng = np.random.default_rng(0)
    spy = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.01, len(idx)))), index=idx)
    vix = pd.Series(20.0, index=idx)
    v = M.vrp_monthly(vix, spy)
    spy2 = spy.copy()
    spy2.loc["2010-05-03":] *= 1.5
    v2 = M.vrp_monthly(vix, spy2)
    assert v.loc[:"2010-04"].equals(v2.loc[:"2010-04"])
    assert abs(v.loc["2010-03"] - (400 - (np.log(spy).diff() * 100).pow(2).loc[:"2010-03-31"].iloc[-22:].sum()
                                   * 252 / 22)) < 1e-9


def test_daily_count_applies_from_month_end_close():
    idx = pd.bdate_range("2020-01-01", "2020-03-31")
    table = pd.DataFrame({"count": [1.0, 4.0, 2.0]}, index=pd.period_range("2020-01", "2020-03", freq="M"))
    c = M.daily_count(table, idx)
    assert np.isnan(c.loc["2020-01-30"])
    assert c.loc["2020-01-31"] == 1.0 and c.loc["2020-02-27"] == 1.0
    assert c.loc["2020-02-28"] == 4.0 and c.loc["2020-03-30"] == 4.0
    m = M.multiplier(c, threshold=3, scale=0.5)
    assert m.loc["2020-02-28"] == 0.5 and m.loc["2020-01-31"] == 1.0


def _spy_panels(n=600, seed=1, extra=None):
    idx = pd.bdate_range("2016-01-04", periods=n)
    rng = np.random.default_rng(seed)
    close = pd.Series(100 * np.exp(np.cumsum(rng.normal(0.0003, 0.012, n))), index=idx)
    cols = {"SPY": close, "BIL": pd.Series(np.linspace(100, 101, n), index=idx), **(extra or {})}
    df = pd.DataFrame(cols)
    vol = pd.DataFrame(1e6, index=idx, columns=df.columns)
    return Panels(open=df, high=df, low=df, close=df, volume=vol, benchmark=None, meta={"calendar": idx})


def test_b1_macro_modifier_scales_and_matches_b1_when_off():
    p = _spy_panels()
    off = _spy_panels(extra={"MACRO": pd.Series(0.0, index=p.index)})
    w_b1 = SpyVolTarget().weights(p)
    w_off = SpyVolTargetMacro().weights(off)
    assert np.allclose(w_b1["SPY"], w_off["SPY"])
    on = _spy_panels(extra={"MACRO": pd.Series(5.0, index=p.index)})
    w_on = SpyVolTargetMacro().weights(on)
    assert (w_on["SPY"] <= w_b1["SPY"] * 0.5 + 0.10 + 1e-12).all()
    assert w_on["SPY"].max() <= 0.5 + 1e-12
    check_no_lookahead(SpyVolTargetMacro(), on)


# ------------------------------------------------------------------ merger parsing
CASH_8K = ("Pursuant to the Merger Agreement, at the effective time of the Merger, each share of common stock, "
           "par value $0.001 per share, of the Company (other than certain excluded shares) will be converted "
           "into the right to receive $53.25 in cash, without interest (the \"Merger Consideration\"). Each "
           "Company option will be cancelled and converted into the right to receive an amount in cash equal "
           "to the excess of $53.25 over the exercise price.")
MIXED_8K = ("each share of Company common stock will be converted into the right to receive (i) $12.00 in cash, "
            "without interest, and (ii) 0.5000 shares of Parent common stock (the \"Exchange Ratio\").")
TENDER = ("Purchaser is offering to purchase all of the outstanding shares of common stock of Target for $9.10 per "
          "Share, net to the seller in cash, without interest and less any required withholding taxes.")
FWD = ("each Share shall be converted into the right to receive an amount in cash equal to $1,250.50 per Share "
       "(the \"Per Share Merger Consideration\").")


@pytest.mark.parametrize("text,price,reason", [
    (CASH_8K, 53.25, "ok"), (MIXED_8K, None, "mixed"), (TENDER, 9.10, "ok"), (FWD, 1250.50, "ok"),
    ("The Company entered into a credit agreement for $500 million in cash, without interest.", None, "no_price"),
    ("No merger language here.", None, "no_anchor"),
])
def test_parse_cash_price(text, price, reason):
    r = MD.parse_cash_price(text)
    assert r.reason == reason
    assert (r.price is None and price is None) or abs(r.price - price) < 1e-9


def test_proxy_background_proposal_is_not_the_deal_price():
    txt = ("On March 27, 2019, HGGC delivered a written non-binding preliminary proposal to acquire the Company "
           "for $22.00 to $23.00 per share in cash. ... each share of common stock will be converted into the "
           "right to receive $19.85 in cash, without interest.")
    assert MD.parse_cash_price(txt).price == 19.85


def test_target_name_check():
    txt = ('Pfizer Inc. ("Parent") entered into an Agreement and Plan of Merger with Array BioPharma Inc. '
           '(the "Company"), ...')
    assert MD.company_defined_name(txt) == "Array BioPharma Inc."
    assert MD.same_company("Array BioPharma Inc.", "ARRAY BIOPHARMA INC") is True
    assert MD.same_company("Array BioPharma Inc.", "PFIZER INC") is False
    assert MD.same_company(None, "PFIZER INC") is None
    assert MD.name_key("The Medicines Co") == "MEDICINES"


def test_parse_master_idx_and_fts():
    raw = ("Description: Master Index\n\nCIK|Company Name|Form Type|Date Filed|Filename\n"
           "--------------------------------------------------------------------------------\n"
           "1000045|NICHOLAS FINANCIAL INC|8-K|2016-01-05|edgar/data/1000045/0001193125-16-000001.txt\n"
           "1000097|SOME FUND|N-CSR|2016-02-29|edgar/data/1000097/0000919574-16-000002.txt\n")
    df = es.parse_master_idx(raw)
    assert df["form"].tolist() == ["8-K", "N-CSR"] and df["cik"].tolist() == [1000045, 1000097]
    assert df["filed"].iloc[1] == pd.Timestamp("2016-02-29")
    payload = {"hits": {"total": {"value": 1}, "hits": [{"_id": "0001-17-1:d8k.htm", "_source": {
        "adsh": "0001-17-1", "ciks": ["0000000042"], "file_date": "2017-03-01", "form": "8-K",
        "root_forms": ["8-K"], "file_type": "8-K", "items": ["1.01", "9.01"], "display_names": ["X (CIK 42)"]}}]}}
    h, total = es.parse_fts(payload)
    assert total == 1 and h["ciks"].iloc[0] == [42] and h["filename"].iloc[0] == "d8k.htm"
    assert "1.01" in h["items"].iloc[0]


def _table():
    return pd.DataFrame({"ticker": ["AAA", "AAA", "BBB"], "cik": [1, 2, 3],
                         "first_seen": pd.to_datetime(["2015-01-01", "2019-06-01", "2015-01-01"]),
                         "last_seen": pd.to_datetime(["2018-12-31", "2022-12-31", "2022-12-31"]),
                         "n_filings": [10, 10, 10], "bar_symbol": ["AAA", "AAA", "BBB"], "name": ["A", "A2", "B"]})


def test_active_rows_get_bar_symbols_so_broken_deal_targets_stay():
    t = pd.DataFrame({"ticker": ["LIVE", "DEAD", "BRK-B"], "status": ["active", "gone", "active"],
                      "bar_symbol": [None, "DEAD", None]})
    out = MD.with_active_bar_symbols(t)
    assert out["bar_symbol"].tolist() == ["LIVE", "DEAD", "BRK.B"]
    assert t["bar_symbol"].isna().sum() == 2          # input not mutated


def test_ticker_on_uses_filing_date():
    t = _table()
    assert MD.ticker_on(t, 1, pd.Timestamp("2017-05-01"))["ticker"] == "AAA"
    assert MD.ticker_on(t, 1, pd.Timestamp("2020-06-01")) is None        # CIK 1 no longer has the ticker
    assert MD.ticker_on(t, 2, pd.Timestamp("2017-05-01")) is None        # CIK 2 didn't have it yet


def test_shares_outstanding_point_in_time():
    facts = {"facts": {"dei": {"EntityCommonStockSharesOutstanding": {"units": {"shares": [
        {"end": "2016-04-30", "val": 100, "filed": "2016-05-05"},
        {"end": "2016-07-31", "val": 60, "filed": "2016-08-05"},      # two classes, same filing
        {"end": "2016-07-31", "val": 50, "filed": "2016-08-05"},
        {"end": "2016-10-31", "val": 999, "filed": "2016-11-05"}]}}}}}
    assert MD.shares_outstanding(facts, pd.Timestamp("2016-08-01")) == 100
    assert MD.shares_outstanding(facts, pd.Timestamp("2016-09-01")) == 110
    assert MD.shares_outstanding({"facts": {}}, pd.Timestamp("2016-09-01")) is None


def _bars(idx, px, vol=1e5):
    return pd.DataFrame({"open": px, "high": px, "low": px, "close": px, "volume": vol}, index=idx)


def test_build_deals_target_selection_bump_and_size():
    idx = pd.bdate_range("2017-01-02", "2017-12-29")
    aaa = pd.Series(np.where(idx[:150] < pd.Timestamp("2017-02-20"), 38.0, 48.0), index=idx[:150])
    bars = {"AAA": _bars(idx[:150], aaa), "BBB": _bars(idx, 20.0)}
    filings = pd.DataFrame([
        {"adsh": "a1", "file_date": pd.Timestamp("2017-03-01"), "form": "8-K", "source": "8-K", "ciks": [1, 3],
         "price": 50.0},
        {"adsh": "a2", "file_date": pd.Timestamp("2017-04-03"), "form": "SC TO-T/A", "source": "fallback",
         "ciks": [1], "price": 52.0},
        {"adsh": "a3", "file_date": pd.Timestamp("2017-05-01"), "form": "8-K", "source": "8-K", "ciks": [3],
         "price": 21.0}])
    shares = {1: 20e6, 3: 1e6}
    deals, ev = MD.build_deals(filings, _table(), lambda s: bars[s], lambda c, d: shares[c])
    assert len(deals) == 1                         # BBB: acquirer in a1 (spread +150%), too small in a3
    d = deals.iloc[0]
    assert d["ticker"] == "AAA" and d["entry"] == pd.Timestamp("2017-03-02")
    assert d["schedule"] == [(pd.Timestamp("2017-03-02"), 50.0), (pd.Timestamp("2017-04-04"), 52.0)]
    assert d["stop"] == idx[149]                   # bars end = deal closed
    assert set(ev.loc[ev["cik"] == 3, "verdict"]) == {"implausible_spread", "small"}
    p = MD.deal_panels(deals, idx)
    assert np.isnan(p["deal_price"].loc["2017-03-01", d["instrument"]])
    assert p["deal_price"].loc["2017-04-03", d["instrument"]] == 50.0
    assert p["deal_price"].loc["2017-04-04", d["instrument"]] == 52.0


def test_runup_rejects_acquirer_like_price_paths():
    idx = pd.bdate_range("2019-01-01", periods=120)
    flat = _bars(idx, 43.0)                                   # acquirer: no move toward $48
    day = idx[100]
    assert MD.runup_ok(flat, day, 48.0, 48.0 / 43.0 - 1) is False
    jump = _bars(idx, pd.Series(np.where(idx <= idx[95], 30.0, 47.5), index=idx))
    assert MD.runup_ok(jump, day, 48.0, 48.0 / 47.5 - 1) is True
    assert MD.runup_ok(flat.iloc[:20], idx[19], 48.0, 0.1) is True   # too little history: no veto


def test_mixed_consideration_with_named_acquirer_stock():
    txt = ("each share of Celgene common stock will be converted into the right to receive $50.00 in cash, "
           "without interest, one share of Bristol-Myers Squibb common stock and one contingent value right")
    assert MD.parse_cash_price(txt).reason == "mixed"


def test_annualized_spread_and_merger_weights():
    idx = pd.bdate_range("2017-01-02", periods=200)
    ann_day = float((pd.Timestamp("2017-01-02") - pd.Timestamp("1970-01-01")).days)
    dp = pd.DataFrame({"D1": 51.0, "D2": 40.0}, index=idx)
    rc = pd.DataFrame({"D1": 50.0, "D2": 30.0}, index=idx)          # 2% raw vs 33% raw (break-ish)
    ad = pd.DataFrame(ann_day, index=idx, columns=["D1", "D2"])
    raw, ann = annualized_spread(dp, rc, ad, 120)
    assert abs(raw.iloc[0, 0] - 0.02) < 1e-12
    assert abs(ann.iloc[0, 0] - 0.02 * 365 / 120) < 1e-12
    assert abs(ann.iloc[-1, 0] - 0.02 * 365 / 30) < 1e-12              # past the expected close: 30-day floor
    df = pd.DataFrame({"D1": rc["D1"], "D2": rc["D2"], "BIL": 100.0})
    p = Panels(open=df, high=df, low=df, close=df, volume=df * 0 + 1e6, meta={"calendar": idx})
    f = {"deal_price": dp, "raw_close": rc, "announce_day": ad, "tbill": pd.Series(0.01, index=idx)}
    w = MergerArbCash().weights(p, f)
    assert w.loc[idx[0], "D1"] == pytest.approx(0.10) and w.loc[idx[0], "D2"] == 0.0
    assert w.loc[idx[0], "BIL"] == pytest.approx(0.90)
    assert w.loc[idx[-1], "D1"] == 0.0                                 # 24% annualized > 15% cap
    check_no_lookahead(MergerArbCash(), p, fundamentals=f, truncate_fundamentals=_clip_obj)


# ------------------------------------------------------------------ CEF
def test_discount_panel_ffill_limit_and_bounds():
    idx = pd.bdate_range("2018-01-01", periods=10)
    close = pd.DataFrame({"F": 9.0}, index=idx)
    nav = pd.DataFrame({"F": [10.0]}, index=idx[:1])
    d = C.discount_panel(close, nav)
    assert d["F"].iloc[:6].round(12).eq(-0.1).all() and d["F"].iloc[6:].isna().all()
    d2 = C.discount_panel(close * 3, nav)
    assert d2["F"].isna().all()                          # +170%: a bad match, dropped
    assert C.nav_symbol("GAB") == "XGABX"


def test_discount_z_uses_previous_session_only():
    idx = pd.bdate_range("2018-01-01", periods=300)
    rng = np.random.default_rng(3)
    d = pd.DataFrame({"F": rng.normal(-0.08, 0.02, 300)}, index=idx)
    z = discount_z(d, 252)
    d2 = d.copy()
    d2.iloc[-1] = 0.5                                     # a shock on the last day can't move that day's z
    assert z.iloc[-1, 0] == discount_z(d2, 252).iloc[-1, 0]
    assert z.iloc[:200].isna().all().all() and z.iloc[201:].notna().all().all()


def _cef_setup(n_funds=14, n=420):
    idx = pd.bdate_range("2016-01-04", periods=n)
    rng = np.random.default_rng(7)
    cols = [f"F{i}" for i in range(n_funds)]
    px = pd.DataFrame(10 * np.exp(np.cumsum(rng.normal(0, 0.01, (n, n_funds)), axis=0)), index=idx, columns=cols)
    disc = pd.DataFrame(rng.normal(-0.07, 0.03, (n, n_funds)), index=idx, columns=cols)
    dv = pd.DataFrame(2e6, index=idx, columns=cols)
    dv["F0"] = 1e5                                        # illiquid: never eligible
    cand = pd.DataFrame(1.0, index=idx, columns=cols)
    cand["F1"] = 0.0                                      # muni / not a candidate
    p = Panels(**{f: px for f in FIELDS[:4]}, volume=px * 0 + 1e5, meta={"calendar": idx})
    return p, {"discount": disc, "dollar_volume": dv, "candidate": cand}


def test_cef_strategies_selection_and_lookahead():
    p, f = _cef_setup()
    w = CefDiscountZ().weights(p, f)
    held = w[w.sum(axis=1) > 0]
    assert len(held) and (held > 0).sum(axis=1).eq(10).all()
    assert held.sum(axis=1).round(12).eq(1.0).all()
    assert (w[["F0", "F1"]] == 0).all().all()
    ew = CefEqualWeight().weights(p, f)
    assert (ew[ew.sum(axis=1) > 0] > 0).sum(axis=1).eq(12).all()
    check_no_lookahead(CefDiscountZ(), p, fundamentals=f, truncate_fundamentals=_clip_obj)
    check_no_lookahead(CefEqualWeight(), p, fundamentals=f, truncate_fundamentals=_clip_obj)


def test_cef_candidates_flags_munis():
    t = pd.DataFrame({"ticker": ["GAB", "NUV", "XXX"], "cik": [1, 2, 9], "name": ["Gabelli Equity Trust",
                      "Nuveen Municipal Value Fund", "Other"], "first_seen": pd.to_datetime(["2015-01-01"] * 3),
                      "last_seen": pd.to_datetime(["2020-01-01"] * 3), "bar_symbol": ["GAB", "NUV", "XXX"],
                      "n_bars": [100, 100, 100], "status": ["gone"] * 3})
    c = C.cef_candidates(t, ciks={1, 2})
    assert c["ticker"].tolist() == ["GAB", "NUV"] and c["muni"].tolist() == [False, True]
    assert c["cand_end"].iloc[0] == pd.Timestamp("2020-03-31")
