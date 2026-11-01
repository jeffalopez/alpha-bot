"""Offline tests for FR-X4 geographic lead-lag: header parsing, ZIP → CBSA crosswalk, point-in-time HQ
panel, peer construction (same-SIC-2 exclusion, ≥ 5 peers, share-class dedupe) and no look-ahead."""
import numpy as np
import pandas as pd
import pytest
from test_strategy_library import synthetic

from alpha_bot.data import filing_text as ft
from alpha_bot.data import geo
from alpha_bot.strategies.explore_geo import (
    EqualWeightUniverse,
    GeoLeadLag,
    geo_peer_signal,
    month_end_returns,
    quantile_buffer,
)
from alpha_bot.strategies.signal import check_no_lookahead

SGML = """<SEC-HEADER>0000000001-16-000001.hdr.sgml : 20160301
<ACCEPTANCE-DATETIME>20160301171500
<ACCESSION-NUMBER>0000000001-16-000001
<TYPE>10-K
<FILER>
<COMPANY-DATA>
<CONFORMED-NAME>PARENT CO
<CIK>0000000777
<ASSIGNED-SIC>6022
</COMPANY-DATA>
<BUSINESS-ADDRESS>
<CITY>CHICAGO
<STATE>IL
<ZIP>60601
</BUSINESS-ADDRESS>
</FILER>
<FILER>
<COMPANY-DATA>
<CONFORMED-NAME>OPERATING SUB INC
<CIK>0000000042
<ASSIGNED-SIC>3674
<STATE-OF-INCORPORATION>DE
</COMPANY-DATA>
<MAIL-ADDRESS>
<STREET1>PO BOX 1
<CITY>SANTA CLARA
<STATE>CA
<ZIP>95054-1234
</MAIL-ADDRESS>
</FILER>
</SEC-HEADER>"""


# ------------------------------------------------------------------ header parsing
def test_parse_header_picks_filer_by_cik_and_falls_back_to_mail_address():
    h = geo.parse_header(SGML, cik=42)
    assert h["name"] == "OPERATING SUB INC" and h["sic"] == "3674" and h["state_inc"] == "DE"
    assert (h["city"], h["state"], h["zip"], h["addr_source"]) == ("SANTA CLARA", "CA", "95054-1234", "mail")
    assert h["hdr_acceptance"] == pd.Timestamp("2016-03-01 17:15:00") and h["n_filers"] == 2
    p = geo.parse_header(SGML, cik=999)              # unknown CIK → first filer, business address
    assert (p["name"], p["city"], p["addr_source"]) == ("PARENT CO", "CHICAGO", "business")


def test_extract_sgml_header_from_index_headers_page():
    page = f"<HTML><HEAD><TITLE>x</TITLE>\n<!--\n{SGML}\n-->\n</HEAD><BODY><PRE>&lt;SEC-HEADER&gt;junk</PRE>"
    assert geo.extract_sgml_header(page.encode()) == SGML
    with pytest.raises(ValueError):
        geo.extract_sgml_header("<html>no header</html>")


def test_zip5_sic2_and_place_normalization():
    assert geo.zip5("60064-3500") == "60064" and geo.zip5("021101234") == "02110" and geo.zip5("06902") == "06902"
    assert geo.zip5("L4W 5K9") is None and geo.zip5(None) is None and geo.zip5(float("nan")) is None
    assert geo.sic2("2834") == "28" and geo.sic2("100") == "01" and geo.sic2("0000") is None and geo.sic2(None) is None
    assert geo.normalize_place("St. Louis city") == geo.normalize_place("SAINT LOUIS") == "st louis"
    assert geo.normalize_place("Indianapolis city (balance)") == "indianapolis"
    assert geo.normalize_place("FORT WORTH") == geo.normalize_place("Fort Worth city") == "ft worth"


def test_fetch_header_refuses_holdout_before_any_request(tmp_path):
    class Boom:
        def get(self, url):  # pragma: no cover - must never be reached
            raise AssertionError("network touched")

    row = {"cik": 1, "accession": "0000000001-23-000001", "filing_date": pd.Timestamp("2023-02-01"),
           "acceptance": pd.Timestamp("2023-02-01 16:00")}
    with pytest.raises(ft.HoldoutViolation):
        geo.fetch_header(row, Boom(), tmp_path)
    late_accept = {**row, "filing_date": pd.Timestamp("2022-12-30"), "acceptance": pd.Timestamp("2023-01-03 09:00")}
    with pytest.raises(ft.HoldoutViolation):
        geo.fetch_header(late_accept, Boom(), tmp_path)


def test_fetch_header_caches_and_falls_back_to_hdr_sgml(tmp_path):
    import requests

    calls = []

    class Fake:
        def get(self, url):
            calls.append(url)
            if url.endswith("-index-headers.html"):
                raise requests.HTTPError("404")
            return SGML.encode()

    row = {"cik": 42, "accession": "0000000001-16-000001", "filing_date": pd.Timestamp("2016-03-01"),
           "acceptance": pd.Timestamp("2016-03-01 17:15")}
    assert geo.fetch_header(row, Fake(), tmp_path) == SGML
    assert geo.fetch_header(row, Fake(), tmp_path) == SGML        # second call: cache, no request
    assert len(calls) == 2 and calls[1].endswith(".hdr.sgml")


# ------------------------------------------------------------------ crosswalk
def census_tables():
    zc = pd.DataFrame({
        "GEOID_ZCTA5_20": ["60601", "60601", "95054", "95055", "95056", "95057", "99901", None],
        "GEOID_COUNTY_20": ["17031", "17043", "06085", "06085", "06085", "06001", "02130", "17031"],
        "AREALAND_PART": ["900", "100", "10", "10", "10", "10", "5", "1"],
    })
    cb = pd.DataFrame({
        "CBSA": ["16980", "16980", "16980", "41940", "41940", "41860", "41860"],
        "STCOU": [None, "17031", "17043", None, "06085", None, "06001"],
        "NAME": ["Chicago-Naperville-Elgin, IL-IN-WI", "Cook County, IL", "DuPage County, IL",
                 "San Jose-Sunnyvale-Santa Clara, CA", "Santa Clara County, CA",
                 "San Francisco-Oakland-Berkeley, CA", "Alameda County, CA"],
        "LSAD": ["Metropolitan Statistical Area", "County or equivalent", "County or equivalent",
                 "Metropolitan Statistical Area", "County or equivalent", "Metropolitan Statistical Area",
                 "County or equivalent"],
        "POPESTIMATE2021": ["9500000", "5100000", "900000", "1900000", "1900000", "4600000", "1600000"],
    })
    pc = pd.DataFrame({
        "STATE": ["IL", "CA", "CA", "CA"], "STATEFP": ["17", "06", "06", "06"],
        "COUNTYFP": ["031", "085", "085", "001"],
        "PLACENAME": ["Chicago city", "Santa Clara city", "Fremont city", "Fremont city"],
    })
    return zc, cb, pc


def test_crosswalk_zcta_largest_area_then_place_then_zip3():
    cw = geo.build_crosswalk(*census_tables())
    assert cw.lookup("60601-1234", "CHICAGO", "IL") == ("16980", "zcta")          # Cook (largest land part)
    assert cw.kind["16980"] == "metro" and cw.title["41940"].startswith("San Jose")
    assert cw.lookup("60699", "CHICAGO", "IL") == ("16980", "place")             # unique ZIP, not a ZCTA
    assert cw.lookup("95099", "SANTA CLARA", "CA") == ("41940", "place")
    assert cw.lookup("95099", "FREMONT", "CA") == ("41940", "zip3")              # place spans 2 CBSAs → ZIP3
    assert cw.zip3["950"] == "41940"                                              # 3 of 4 ZCTAs (> 50%)
    assert cw.lookup("99901", "KETCHIKAN", "AK") == (None, None)                 # county outside any CBSA
    assert cw.lookup("60601", "CHICAGO", "L2") == (None, None)                   # EDGAR code for Ireland
    assert cw.lookup("30326", "ATLANTA", "2Q") == (None, None)                   # 2Q = the country Georgia
    assert cw.lookup("60601", "CHICAGO", "X1") == ("16980", "zcta")              # X1 = "UNITED STATES"


def test_hq_table_maps_each_filing():
    cw = geo.build_crosswalk(*census_tables())
    idx = pd.DataFrame({"cik": [42, 43], "accession": ["a", "b"], "chain": [42, 43],
                        "filing_date": pd.to_datetime(["2016-03-01", "2016-03-02"]),
                        "acceptance": pd.to_datetime(["2016-03-01 17:15", "2016-03-02 09:00"])})
    heads = pd.DataFrame([{"accession": "a", "zip": "95054", "city": "SANTA CLARA", "state": "CA", "sic": "3674"},
                          {"accession": "b", "error": "HTTPError: 404"}])
    hq = geo.hq_table(idx, heads, cw)
    assert hq.loc[0, ["cbsa", "sic2", "zip5", "cbsa_method"]].tolist() == ["41940", "36", "95054", "zcta"]
    assert pd.isna(hq.loc[1, "cbsa"]) and pd.isna(hq.loc[1, "sic2"])


# ------------------------------------------------------------------ point-in-time panel
def test_hq_panel_point_in_time_move_and_staleness():
    hq = pd.DataFrame({
        "cik": [7, 7], "accession": ["k1", "k2"],
        "filing_date": pd.to_datetime(["2016-03-01", "2017-03-01"]),
        "acceptance": pd.to_datetime(["2016-03-01 17:00", "2017-03-01 17:00"]),
        "cbsa": ["35620", "19100"], "sic2": ["73", "73"],          # HQ moves NYC → Dallas in the 2017 10-K
    })
    d = pd.to_datetime(["2016-03-01", "2016-03-02", "2017-03-01", "2017-03-02", "2018-06-05"])
    p = geo.hq_panel(d, ["X"], hq, {"X": [7]})
    got = p["cbsa"].droplevel("ticker")
    assert pd.Timestamp("2016-03-01") not in got.index                           # accepted that evening
    assert got[pd.Timestamp("2016-03-02")] == "35620"
    assert got[pd.Timestamp("2017-03-01")] == "35620"                            # new 10-K not yet usable
    assert got[pd.Timestamp("2017-03-02")] == "19100"
    assert pd.Timestamp("2018-06-05") not in got.index                           # > 456 days old: dropped


def test_resolve_extra_ciks_unique_overlap_only():
    dl = pd.DataFrame({"ticker": ["AAA", "BBB", "BBB", "CCC"], "cik": [1, 2, 3, 4],
                       "first_seen": pd.to_datetime(["2015-01-01", "2015-01-01", "2016-01-01", "2010-01-01"]),
                       "last_seen": pd.to_datetime(["2017-01-01", "2018-01-01", "2019-01-01", "2012-01-01"])})
    spans = pd.DataFrame({"first": pd.to_datetime(["2016-03-31"] * 3), "last": pd.to_datetime(["2016-09-30"] * 3)},
                         index=["AAA~20161001", "BBB", "CCC"])
    assert geo.resolve_extra_ciks(spans, dl) == {"AAA~20161001": 1}              # BBB ambiguous, CCC no overlap


# ------------------------------------------------------------------ peers
def peer_case():
    """One date. CBSA 'M': focal F (SIC 36) + firms with SICs 36 (same sector), 28, 28, 50, 60, 73, 80;
    G1/G2 are two share classes of one firm (SIC 49). CBSA 'N': 3 firms only."""
    names = ["F", "S36", "A28", "B28", "C50", "D60", "E73", "H80", "G1", "G2", "N1", "N2", "N3"]
    d = pd.DatetimeIndex(["2018-01-31"])
    ret = pd.DataFrame([[0.50, 0.90, 0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.10, 0.20, 0.0, 0.1, 0.2]],
                       index=d, columns=names)
    cbsa = pd.DataFrame([["M"] * 10 + ["N"] * 3], index=d, columns=names)
    sic2 = pd.DataFrame([["36", "36", "28", "28", "50", "60", "73", "80", "49", "49", "36", "28", "50"]],
                        index=d, columns=names)
    firm = pd.Series({n: float(i) for i, n in enumerate(names)})
    firm["G2"] = firm["G1"]
    pool = pd.DataFrame(True, index=d, columns=names)
    return ret, cbsa, sic2, pool, firm


def test_peer_signal_excludes_same_sic2_and_dedupes_share_classes():
    ret, cbsa, sic2, pool, firm = peer_case()
    sig, n = geo_peer_signal(ret, cbsa, sic2, pool, pool, firm, min_peers=5)
    # F's peers: A28 B28 C50 D60 E73 H80 + firm G (mean of 0.10, 0.20) = 7 firms; S36 (same SIC-2) and F excluded
    assert n.loc["2018-01-31", "F"] == 7
    assert sig.loc["2018-01-31", "F"] == pytest.approx((0.01 + 0.02 + 0.03 + 0.04 + 0.05 + 0.06 + 0.15) / 7)
    assert sig.loc["2018-01-31", "S36"] == sig.loc["2018-01-31", "F"]          # same sector, same peer set
    # G1/G2: peers = every firm in M except firm G itself = 8 firms (F and S36 count: different SIC-2)
    assert n.loc["2018-01-31", "G1"] == 8 and sig.loc["2018-01-31", "G1"] == sig.loc["2018-01-31", "G2"]
    assert sig.loc["2018-01-31", "A28"] == pytest.approx((0.50 + 0.90 + 0.03 + 0.04 + 0.05 + 0.06 + 0.15) / 7)


def test_peer_signal_requires_min_peers_and_pool_membership():
    ret, cbsa, sic2, pool, firm = peer_case()
    sig, n = geo_peer_signal(ret, cbsa, sic2, pool, pool, firm, min_peers=5)
    assert sig.loc["2018-01-31", ["N1", "N2", "N3"]].isna().all()               # only 2 peers each
    assert n.loc["2018-01-31", "N1"] == 2
    pool2 = pool.copy()
    pool2.loc[:, ["A28", "B28", "C50"]] = False                                   # out of the peer pool
    ret2 = ret.copy()
    ret2.loc[:, "D60"] = np.nan                                                    # no past-month return
    sig2, n2 = geo_peer_signal(ret2, cbsa, sic2, pool2, pool, firm, min_peers=5)
    assert n2.loc["2018-01-31", "F"] == 3 and np.isnan(sig2.loc["2018-01-31", "F"])
    assert sig2.loc["2018-01-31", "A28"] == pytest.approx((0.50 + 0.90 + 0.05 + 0.06 + 0.15) / 5)  # focal w/o pool


def test_peer_signal_needs_focal_cbsa_and_sic2():
    ret, cbsa, sic2, pool, firm = peer_case()
    sic2.loc[:, "F"] = np.nan
    cbsa.loc[:, "E73"] = np.nan
    sig, n = geo_peer_signal(ret, cbsa, sic2, pool, pool, firm, min_peers=5)
    assert np.isnan(sig.loc["2018-01-31", "F"]) and np.isnan(n.loc["2018-01-31", "F"])
    assert np.isnan(sig.loc["2018-01-31", "E73"])
    assert n.loc["2018-01-31", "S36"] == 6                                        # E73 left the pool; F has no SIC


def test_quantile_buffer_entry_and_exit():
    s = pd.DataFrame([[1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
                      [1, 2, 3, 4, 5, 6, 10, 9, 8, 7],
                      [1, 2, 3, 4, 5, 6, 10, 9, np.nan, 7]], dtype=float, columns=list("ABCDEFGHIJ"))
    h = quantile_buffer(s, 0.20, 0.40)
    assert h.iloc[0][h.iloc[0]].index.tolist() == ["I", "J"]
    assert h.iloc[1][h.iloc[1]].index.tolist() == ["G", "H", "I", "J"]           # I, J stay in the top 40%
    assert h.iloc[2][h.iloc[2]].index.tolist() == ["G", "H", "J"]                # I lost its signal → exit


def test_month_end_returns():
    close = pd.DataFrame({"A": [10.0, 11.0, 12.0, np.nan]}, index=pd.date_range("2018-01-31", periods=4, freq="ME"))
    r = month_end_returns(close, close.index)
    assert np.isnan(r.iloc[0, 0]) and r.iloc[1, 0] == pytest.approx(0.1) and np.isnan(r.iloc[3, 0])


# ------------------------------------------------------------------ strategy, no look-ahead
def geo_fund(symbols, seed=0):
    """Annual 10-Ks per symbol (CIK = position), 3 metros, random SIC-2; one symbol never maps."""
    rng = np.random.default_rng(seed)
    rows = []
    for k, _s in enumerate(symbols):
        for y in range(2015, 2020):
            acc = pd.Timestamp(f"{y}-02-10") + pd.Timedelta(days=int(rng.integers(0, 40)), hours=17)
            rows.append({"cik": k, "accession": f"{k}-{y}", "filing_date": acc.normalize(), "acceptance": acc,
                         "cbsa": None if k == 5 else ["M1", "M2"][int(rng.integers(0, 2))],
                         "sic2": str(int(rng.integers(10, 14)))})
    return {"hq": pd.DataFrame(rows), "cik_map": {s: [k] for k, s in enumerate(symbols)}}


def clip_geo_fund(f, d):
    """Perturb every filing accepted after d (as if the future differed)."""
    hq = f["hq"].copy()
    later = hq["acceptance"] > pd.Timestamp(d)
    hq.loc[later, "cbsa"] = "ELSEWHERE"
    hq.loc[later, "sic2"] = "99"
    return {"hq": hq, "cik_map": f["cik_map"]}


def test_geo_leadlag_no_lookahead_and_weights():
    p, _ = synthetic(n_sym=14)
    f = geo_fund(p.symbols)
    strat = GeoLeadLag(min_peers=2)
    w = strat.weights(p, f)
    assert (w.sum(axis=1) > 0).any() and (w.sum(axis=1) <= 1 + 1e-9).all()
    assert w.max().max() <= 0.10 + 1e-12
    check_no_lookahead(strat, p, fundamentals=f, truncate_fundamentals=clip_geo_fund, n_dates=6)
    me = pd.DatetimeIndex(p.index.to_series().groupby(p.index.to_period("M")).max().to_numpy())
    check_no_lookahead(strat, p, dates=[me[20], me[21], p.index[p.index.get_loc(me[30]) + 1]], fundamentals=f,
                       truncate_fundamentals=clip_geo_fund)
    sc = strat.scores(p, f)
    assert sc.loc[me].notna().any().any() and sc.drop(index=me).isna().all().all()
    assert sc[p.symbols[5]].isna().all()                                          # never mapped to a CBSA
    never = p.universe.columns[~p.universe.any()]
    assert sc[never].isna().all().all() and (w[never] == 0).all().all()          # non-members never scored


def test_geo_leadlag_needs_inputs_and_ew_universe():
    p, _ = synthetic(n_sym=14)
    with pytest.raises(KeyError):
        GeoLeadLag().weights(p, {"signals": {}})
    w = EqualWeightUniverse().weights(p, None)
    me = p.index[p.index.get_loc(pd.Timestamp("2018-06-29"))]
    held = w.loc[me]
    assert (held[p.universe.loc[me]] > 0).all() and held.sum() == pytest.approx(1.0)
    check_no_lookahead(EqualWeightUniverse(), p, n_dates=4)
