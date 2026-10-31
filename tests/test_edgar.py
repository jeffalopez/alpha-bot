"""Offline tests for data/edgar.py (fixtures in tests/fixtures/). Network smoke test is opt-in:
run `pytest -m network`."""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pandas as pd
import pytest

from alpha_bot.data import edgar

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def facts() -> pd.DataFrame:
    return edgar.parse_company_facts(json.loads((FIX / "edgar/companyfacts_tiny.json").read_text()))


@pytest.fixture(scope="module")
def trades() -> pd.DataFrame:
    return edgar.parse_form345(FIX / "form345")


def as_of(facts, d, **kw):
    return edgar.fundamentals_as_of(["TINY"], d, facts={"TINY": facts}, **kw).loc["TINY"]


# ---- ticker map ------------------------------------------------------------------------


def test_ticker_map_normalizes_share_classes():
    m = edgar.parse_ticker_map(json.loads((FIX / "edgar/company_tickers.json").read_text()))
    assert m.set_index("ticker").loc["BRK-B", "cik"] == 1067983
    assert edgar.normalize_ticker("brk.b") == "BRK-B"


def test_load_facts_from_cache_merges_predecessor_cik(tmp_path, monkeypatch):
    """Offline via a pre-filled cache. A successor CIK (holding-company reorg) inherits its
    predecessor's history."""
    (tmp_path / "companyfacts").mkdir()
    (tmp_path / "company_tickers.json").write_text((FIX / "edgar/company_tickers.json").read_text())
    (tmp_path / "companyfacts/CIK0000000999.json").write_text((FIX / "edgar/companyfacts_tiny.json").read_text())
    old = {"facts": {"us-gaap": {"Assets": {"units": {"USD": [
        {"end": "2015-12-31", "val": 500, "accn": "old-1", "form": "10-K", "filed": "2016-02-20"}]}}}}}
    (tmp_path / "companyfacts/CIK0000000998.json").write_text(json.dumps(old))
    monkeypatch.setattr(edgar, "PREDECESSOR_CIKS", {999: (998,)})
    client = edgar.EdgarClient(cache_dir=tmp_path, session=None)
    client.get = lambda url, retries=4: pytest.fail(f"unexpected network call {url}")  # type: ignore[method-assign]
    f = edgar.load_facts(["TINY", "NOPE"], client)
    assert list(f) == ["TINY"]
    assert edgar.fundamentals_as_of(["TINY"], "2016-06-30", facts=f).loc["TINY", "assets"] == 500
    assert edgar.fundamentals_as_of(["TINY"], "2023-06-30", facts=f).loc["TINY", "assets"] == 1100


# ---- fundamentals ----------------------------------------------------------------------


def test_parse_drops_non_periodic_forms_and_prefers_tag_priority(facts):
    assert "8-K" not in set(facts["form"])
    debt = facts[(facts["metric"] == "lt_debt")]
    assert list(debt["tag"]) == ["LongTermDebtNoncurrent"]  # LongTermDebt (350) loses in the same filing


def test_ttm_rolls_forward_with_10q(facts):
    r = as_of(facts, "2023-05-02")  # cutoff 2023-05-01 (lag 1): Q1-2023 10-Q is known
    assert r["revenue_ttm"] == 400 + 110 - 90
    assert r["revenue_ttm_end"] == pd.Timestamp("2023-03-31")
    assert r["revenue_q"] == 110
    # Prior TTM (to 2022-03-31) uses the old SalesRevenueNet tag: 360 + 90 - 85.
    assert r["revenue_yoy"] == pytest.approx(420 / 365 - 1)
    assert r["operating_cash_flow_ttm"] == 80 + 25 - 20
    assert r["assets"] == 1100
    assert r["shares_out"] == 50
    assert r["total_debt"] == 350
    assert r["debt_to_assets"] == pytest.approx(350 / 1100)


def test_lag_excludes_same_day_filing(facts):
    lagged = as_of(facts, "2023-05-01")  # default lag 1: the 10-Q filed 05-01 is not yet usable
    assert lagged["revenue_ttm"] == 400 and lagged["assets"] == 1000 and pd.isna(lagged["shares_out"])
    same_day = as_of(facts, "2023-05-01", lag_days=0)
    assert same_day["revenue_ttm"] == 420


def test_restatement_only_visible_after_its_filing_date(facts):
    assert as_of(facts, "2023-05-31")["revenue_fy"] == 400
    r = as_of(facts, "2023-06-02")
    assert r["revenue_fy"] == 410
    assert r["revenue_ttm"] == 410 + 110 - 90


def test_eight_k_value_never_used(facts):
    assert as_of(facts, "2023-03-15")["revenue_ttm"] == 400


def test_old_tag_before_switch(facts):
    r = as_of(facts, "2022-12-01")
    assert r["revenue_ttm"] == 360 + 90 - 85
    assert r["revenue_ttm_end"] == pd.Timestamp("2022-03-31")


def test_nothing_before_first_filing(facts):
    r = as_of(facts, "2022-01-15")
    assert pd.isna(r["revenue_ttm"]) and pd.isna(r["assets"]) and pd.isna(r["last_filed"])


def test_stale_values_expire(facts):
    r = as_of(facts, "2024-06-30")  # last period end 2023-06-30 is 1 year old: still fine
    assert r["assets"] == 1200 and r["revenue_ttm"] == 410 + 230 - 200
    r = as_of(facts, "2025-01-15")  # > 15 months old: treat as gone
    assert pd.isna(r["assets"]) and pd.isna(r["revenue_ttm"]) and pd.isna(r["st_debt"])


def test_fundamentals_as_of_never_uses_later_filings(facts):
    """Core no-look-ahead proof: for every day, (a) no value's filing date is after the cutoff,
    and (b) the result is identical to running on data truncated at the cutoff, i.e.
    filings after the cutoff have zero influence."""
    # Every day around each filing date (where look-ahead would bite), plus a weekly grid.
    around = {f + pd.Timedelta(days=k) for f in facts["filed"].unique() for k in range(-1, 5)}
    weekly = set(pd.date_range("2021-12-01", "2023-12-31", freq="7D"))
    for d in sorted(around | weekly):
        for lag in (0, 1, 3):
            cutoff = d - pd.Timedelta(days=lag)
            full = edgar.fundamentals_as_of(["TINY"], d, lag_days=lag, facts={"TINY": facts}).loc["TINY"]
            filed = [v for k, v in full.items() if k.endswith("_filed") and pd.notna(v)]
            assert all(f <= cutoff for f in filed), (d, lag)
            truncated = facts[facts["filed"] <= cutoff]
            trunc = edgar.fundamentals_as_of(["TINY"], d, lag_days=lag, facts={"TINY": truncated}).loc["TINY"]
            pd.testing.assert_series_equal(full, trunc, check_names=False)


def test_panel_matches_as_of(facts):
    dates = pd.date_range("2022-01-31", "2023-12-31", freq="ME")
    panel = edgar.fundamentals_panel(["TINY"], dates, facts={"TINY": facts})
    for d in dates[dates >= "2022-03-01"]:
        exp = as_of(facts, d)
        got = panel.loc[(d, "TINY")]
        for col in ("revenue_ttm", "revenue_yoy", "assets", "shares_out", "last_filed", "operating_cash_flow_ttm"):
            assert (pd.isna(exp[col]) and pd.isna(got[col])) or exp[col] == got[col], (d, col)
    assert (pd.Timestamp("2022-01-31"), "TINY") not in panel.index  # nothing filed yet


# ---- insider trades --------------------------------------------------------------------


def test_parse_form345_filters_codes_and_forms(trades):
    assert set(trades["code"]) == {"P", "S"}  # M (option exercise) dropped
    assert "A7" not in set(trades["accession"])  # Form 3 dropped
    assert set(trades["form"]) <= {"4", "4/A"}


def test_roles_and_titles(trades):
    a1 = trades[trades["accession"] == "A1"].iloc[0]
    assert a1["is_ceo"] and a1["is_officer"] and a1["is_director"] and not a1["is_cfo"]
    a4 = trades[trades["accession"] == "A4"].iloc[0]
    assert a4["is_cfo"]
    a6 = trades[trades["accession"] == "A6"].iloc[0]  # joint filing: director preferred over the fund
    assert a6["owner_cik"] == 906 and a6["n_owners"] == 2
    assert a1["value"] == 10_000


def test_10b5_1_flag_is_per_transaction(trades):
    flags = trades.set_index(["accession", "code"])["plan_10b5_1"]
    assert flags[("A4", "S")] and not flags[("A4", "P")]  # footnote cites only the sale
    assert flags[("A5", "P")]
    assert not flags[("A6", "P")]  # "not made pursuant to" is not a plan
    assert flags[("B1", "P")]  # AFF10B5ONE checkbox


def test_zip_and_directory_parse_identically(trades, tmp_path):
    z = tmp_path / "2020q1_form345.zip"
    with zipfile.ZipFile(z, "w") as zf:
        for f in (FIX / "form345").iterdir():
            zf.write(f, f.name)
    pd.testing.assert_frame_equal(edgar.parse_form345(z), trades)


def _purchases(trades):
    deduped = trades.sort_values("filing_date").drop_duplicates(
        ["issuer_cik", "owner_cik", "trans_date", "code", "shares", "price"])
    return edgar.insider_purchases(["ACME"], "2019-01-01", "2020-12-31", trades=deduped)


def test_insider_purchases_by_reported_ticker(trades):
    p = _purchases(trades)
    assert set(p["ticker"]) == {"ACME"} and set(p["code"]) == {"P"}
    assert "A3" not in set(p["accession"])  # 4/A duplicate of A2 removed


def test_buy_signal_counts_and_cluster(trades):
    p = _purchases(trades)
    sig = edgar.insider_buy_signal(p, ["2020-01-20", "2020-01-21", "2020-04-03"])
    a = sig.loc[(pd.Timestamp("2020-01-20"), "ACME")]
    assert a["n_insiders"] == 1 and not a["cluster_buy"] and a["ceo_cfo_buy"]
    b = sig.loc[(pd.Timestamp("2020-01-21"), "ACME")]  # Bob's 01-20 filing now visible
    assert b["n_insiders"] == 2 and b["cluster_buy"] and b["buy_value"] == 10_000 + 5_500
    c = sig.loc[(pd.Timestamp("2020-04-03"), "ACME")]
    # 90d: Alice, Bob, Carol (A4 P, no plan), Eve; Dan excluded as 10b5-1.
    assert c["n_insiders"] == 4
    # 30d window (03-03, 04-02]: only Eve once Dan's plan buy is excluded -> no cluster.
    assert not c["cluster_buy"]
    loose = edgar.insider_buy_signal(p, ["2020-04-03"], exclude_10b5_1=False).iloc[0]
    assert loose["n_insiders"] == 5 and loose["cluster_buy"]  # Dan + Eve


def test_buy_signal_never_sees_future_filings(trades):
    p = _purchases(trades)
    dates = pd.date_range("2019-12-01", "2020-06-30", freq="D")
    sig = edgar.insider_buy_signal(p, dates)
    for d in dates[::7]:
        trunc = p[p["filing_date"] <= d - pd.Timedelta(days=1)]
        s2 = edgar.insider_buy_signal(trunc, [d], tickers=["ACME"])
        pd.testing.assert_series_equal(sig.loc[(d, "ACME")], s2.iloc[0], check_names=False)


def test_flag_routine():
    rows = [{"owner_cik": 1, "issuer_cik": 9, "code": "S", "trans_date": pd.Timestamp(f"{y}-05-10")}
            for y in (2016, 2017, 2018, 2019)]
    rows.append({"owner_cik": 2, "issuer_cik": 9, "code": "P", "trans_date": pd.Timestamp("2019-05-10")})
    out = edgar.flag_routine(pd.DataFrame(rows))
    assert list(out["routine"]) == [False, False, False, True, False]


# ---- network smoke test (opt-in) -----------------------------------------------------------


@pytest.mark.network
def test_network_smoke(tmp_path):
    c = edgar.EdgarClient(cache_dir=tmp_path)
    assert edgar.ticker_to_cik(["AAPL"], c) == {"AAPL": 320193}
    r = edgar.fundamentals_as_of(["AAPL"], "2020-01-15", client=c).loc["AAPL"]
    assert r["last_filed"] <= pd.Timestamp("2020-01-14")
    assert 250e9 < r["revenue_ttm"] < 270e9  # FY2019 (Sep) revenue was $260.2B
    qs = edgar.insider_quarters(c)
    assert "2015q1" in qs and len(qs) >= 40
