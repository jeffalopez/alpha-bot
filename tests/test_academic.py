"""Offline tests for backtest/academic.py (OSAP / Ken French loaders and long-leg metrics)."""
import io
import math
import zipfile

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest import academic as A

FRENCH_FIXTURE = """This file was created using the 202512 CRSP database.
  Value Weighted Returns -- Monthly
,Lo 20,Hi 20
202211,   1.00,  -2.00
202212,   0.50, -99.99
202301,   9.00,   9.00

  Equal Weighted Returns -- Monthly
,Lo 20,Hi 20
202211,   3.00,   4.00
202212,   5.00,   6.00

  Value Weighted Returns -- Annual
,Lo 20,Hi 20
  2022,  10.00,  20.00
"""


def test_parse_french_tables_and_missing_codes():
    vw = A.parse_french_csv(FRENCH_FIXTURE, 0)
    assert list(vw.columns) == ["Lo 20", "Hi 20"]
    assert vw.index[0] == pd.Timestamp("2022-11-30")
    assert vw.loc["2022-11-30", "Lo 20"] == 1.0
    assert math.isnan(vw.loc["2022-12-31", "Hi 20"])          # -99.99 = missing
    ew = A.parse_french_csv(FRENCH_FIXTURE, 1)
    assert ew.loc["2022-12-31", "Hi 20"] == 6.0
    assert len(ew) == 2                                         # the annual table is not a monthly table
    with pytest.raises(ValueError):
        A.parse_french_csv(FRENCH_FIXTURE, 3)


def test_load_french_clips_holdout(tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("X.csv", FRENCH_FIXTURE)
    (tmp_path / "french__X_CSV.zip").write_bytes(buf.getvalue())   # cached: no network
    t = A.load_french("X", 0, cache_dir=tmp_path)
    assert t.index.max() == pd.Timestamp("2022-12-31")          # 2023-01 row dropped
    assert t.loc["2022-11-30", "Lo 20"] == pytest.approx(0.01)


def test_osap_long_leg_is_highest_port_and_clipped():
    rows = []
    for d in ("2022-11-30", "2022-12-30", "2023-01-31"):
        for port, ret in (("01", -1.0), ("05", 2.0), ("LS", 3.0)):
            rows.append({"signalname": "GP", "port": port, "date": pd.Timestamp(d), "ret": ret})
        rows.append({"signalname": "Other", "port": "10", "date": pd.Timestamp(d), "ret": 9.0})
    legs = A.osap_long_legs(pd.DataFrame(rows), ["GP"])
    assert list(legs.columns) == ["GP"]
    assert list(legs.index) == [pd.Timestamp("2022-11-30"), pd.Timestamp("2022-12-31")]
    assert (legs["GP"] == 0.02).all()


def test_leg_stats_and_pass_bar():
    idx = pd.date_range("2000-01-31", periods=48, freq="ME")
    rng = np.random.default_rng(0)
    mkt = pd.Series(rng.normal(0.008, 0.04, len(idx)), idx)
    rf = pd.Series(0.002, idx)
    r = mkt + 0.002 + pd.Series(rng.normal(0, 0.005, len(idx)), idx)
    s = A.leg_stats(r, mkt, rf)
    d = r - mkt
    assert s.n == 48
    assert s.ann_excess == pytest.approx(12 * d.mean())
    assert s.t_excess == pytest.approx(d.mean() / (d.std() / math.sqrt(48)))
    assert s.mkt_sharpe == pytest.approx(math.sqrt(12) * (mkt - rf).mean() / (mkt - rf).std())
    assert A.passes(s) == ("PASS" if s.t_excess >= 1 and s.sharpe >= s.mkt_sharpe and s.ann_excess >= 0 else "FAIL")
    assert A.passes(A.leg_stats(r, mkt, rf, idx[:24])) == "INCONCLUSIVE"
    assert A.passes(A.leg_stats(mkt - 0.01, mkt, rf)) == "FAIL"
    assert A.max_drawdown_monthly(pd.Series([0.1, -0.5, 0.2])) == pytest.approx(-0.5)


def test_post_pub_months_and_composite():
    m = A.post_pub_months(2013)
    assert m[0] == pd.Timestamp("2014-01-31") and m[-1] == pd.Timestamp("2015-12-31") and len(m) == 24
    assert len(A.post_pub_months(1984)) == 312
    assert len(A.post_pub_months(2016)) == 0
    idx = pd.date_range("2010-01-31", periods=3, freq="ME")
    legs = pd.DataFrame({"a": [0.01, 0.02, 0.03], "b": [0.03, 0.04, 0.05], "c": [0.0, 0.0, 0.0]}, idx)
    active = pd.DataFrame({"a": [True, True, True], "b": [False, True, True], "c": [False, False, True]}, idx)
    comp = A.composite(legs, active, min_legs=2)
    assert math.isnan(comp.iloc[0])
    assert comp.iloc[1] == pytest.approx(0.03) and comp.iloc[2] == pytest.approx(0.08 / 3)


def test_excess_corr():
    idx = pd.date_range("2016-01-31", periods=6, freq="ME")
    b1 = pd.Series([0.01, -0.02, 0.03, 0.0, 0.01, -0.01], idx)
    alpha = pd.Series([0.01, -0.01, 0.02, -0.02, 0.0, 0.01], idx)
    raw, exc, n = A.excess_corr(b1 + alpha, b1, b1 * 0.5 + 2 * alpha, b1 * 0.5)
    assert n == 6 and exc == pytest.approx(1.0)


def test_osap_named_port_and_clip():
    frame = pd.DataFrame({
        "signalname": ["X"] * 4 + ["Y"] * 2,
        "port": ["SH", "SL", "SH", "SH", "SH", "BH"],
        "date": ["1990-01-15", "1990-01-15", "1990-02-15", "2023-01-31", "1990-01-31", "1990-01-31"],
        "ret": [1.0, 2.0, -1.0, 9.0, 3.0, 4.0]})
    out = A.osap_port(frame, ["X", "Y"], "SH")
    assert list(out.index) == list(pd.to_datetime(["1990-01-31", "1990-02-28"]))
    assert out.loc["1990-01-31", "X"] == pytest.approx(0.01)
    assert out.loc["1990-01-31", "Y"] == pytest.approx(0.03)
    assert out.index.max() <= A.LAST_MONTH


def test_bucket_value_weighted():
    idx = pd.to_datetime(["2000-01-31", "2000-02-29"])
    r = pd.DataFrame({"a": [0.10, 0.0], "b": [0.0, np.nan]}, index=idx)
    n = pd.DataFrame({"a": [1, 1], "b": [3, 3]}, index=idx)
    cap = pd.DataFrame({"a": [100.0, 100.0], "b": [100.0, 100.0]}, index=idx)
    out = A.bucket_value_weighted(r, n, cap, ["a", "b"])
    assert out.iloc[0] == pytest.approx(0.025)
    assert math.isnan(out.iloc[1])


def test_cost_drag_schedule():
    idx = pd.date_range("1996-11-30", "2001-02-28", freq="ME")
    d = A.cost_drag(idx, [("1970-01-01", 75), ("1997-01-01", 50), ("2001-01-01", 37)], turnover=1.0)
    assert d["1996-12-31"] == pytest.approx(2 * 0.0075 / 12)
    assert d["1997-01-31"] == pytest.approx(2 * 0.0050 / 12)
    assert d["2001-02-28"] == pytest.approx(2 * 0.0037 / 12)
    d2 = A.cost_drag(idx, [("1970-01-01", 75)], turnover=1.5, factor=2.0)
    assert d2.iloc[0] == pytest.approx(2 * 1.5 * 2 * 0.0075 / 12)


# ------------------------------------------------------------------ French international (SCV-INTL)
INTL_SIX = """This file was created using the 202609 Bloomberg database. It contains
value- and equal-weighted returns for the intersections of 2 ME portfolios
  Average Value Weighted Returns -- Monthly
,SMALL LoBM,ME1 BM2,SMALL HiBM,BIG LoBM,ME2 BM2,BIG HiBM
202211,   1.00,   2.00,   3.00,   4.00,   5.00,   6.00
202212,   0.50,   0.50, -99.99,   0.50,   0.50,   0.50
202301,   9.00,   9.00,   9.00,   9.00,   9.00,   9.00
  Average Equal Weighted Returns -- Monthly
,SMALL LoBM,ME1 BM2,SMALL HiBM,BIG LoBM,ME2 BM2,BIG HiBM
202211,   7.00,   7.00,   7.00,   7.00,   7.00,   7.00
"""
INTL_FF = """This file was created using the 202609 Bloomberg database.
,Mkt-RF,SMB,HML,RF
202211,   2.00,   0.10,   0.20,   0.30
202212,  -1.00,   0.10,   0.20,   0.33
202301,   5.00,   0.10,   0.20,   0.35
"""
US_FF = """x
,Mkt-RF,SMB,HML,RF
202211,   4.00,   0.00,   0.00,   0.30
202212,  -5.00,   0.00,   0.00,   0.33
202301,   6.00,   0.00,   0.00,   0.35
"""


def _zip(path, text):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("x.csv", text)
    path.write_bytes(buf.getvalue())


def _intl_cache(tmp_path, ff=INTL_FF, six=INTL_SIX):
    _zip(tmp_path / "french__Japan_6_Portfolios_ME_BE-ME_CSV.zip", six)
    _zip(tmp_path / "french__Japan_3_Factors_CSV.zip", ff)
    _zip(tmp_path / "french__F-F_Research_Data_Factors_CSV.zip", US_FF)
    return tmp_path


def test_load_french_intl_parses_clips_and_builds_market(tmp_path):
    d = A.load_french_intl("japan", cache_dir=_intl_cache(tmp_path))
    six, mkt, rf = d["six"], d["mkt"], d["rf"]
    assert list(six.columns) == A.FRENCH_6_COLUMNS
    assert six.loc["2022-11-30", "SMALL HiBM"] == pytest.approx(0.03)      # value-weighted table, decimal
    assert math.isnan(six.loc["2022-12-31", "SMALL HiBM"])                  # -99.99 missing
    for s in (six, mkt, rf):
        assert s.index.max() == pd.Timestamp("2022-12-31")                 # 2023-01 (holdout) dropped
    assert mkt.loc["2022-11-30"] == pytest.approx(0.023)                   # regional Mkt-RF + RF, not US
    assert rf.loc["2022-12-31"] == pytest.approx(0.0033)


def test_load_french_intl_rejects_non_usd_rf_and_bad_layout(tmp_path):
    with pytest.raises(ValueError, match="USD"):
        A.load_french_intl("japan", cache_dir=_intl_cache(tmp_path, ff=INTL_FF.replace("0.33", "0.01")))
    bad = tmp_path / "b"
    bad.mkdir()
    with pytest.raises(ValueError, match="columns"):
        A.load_french_intl("japan", cache_dir=_intl_cache(bad, six=INTL_SIX.replace("SMALL HiBM", "S3")))
    with pytest.raises(ValueError, match="unknown"):
        A.load_french_intl("mars", cache_dir=tmp_path)
