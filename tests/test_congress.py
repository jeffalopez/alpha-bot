"""House PTR / Congressional Directory parsers (data/congress.py) on text copied from real filings."""
from __future__ import annotations

import io
import zipfile

import pandas as pd

from alpha_bot.data import congress as C

PTR_2020 = """P
erioDic  t ranSaction  r ePort Clerk of the House of Re
presentatives • legislative Resource Center • 135 Cannon Building • Washington, DC 20515f
iler  i nformation name:
Hon. Richard W. Allen Status:
Member State/District:
gA12 t
ranSactionS iD
owner asset transaction type
Date
notification Date
amount
cap. gains >
$200?
Alphabet Inc. - Cl
ass A (gOOgl)[ST]
P
02/28/2020 03/20/2020 $1,001 - $15,000 g
fedcF
IlINg  S TATuS : New Royal Dutch Shell PlC Royal
Dutch Shell PlC American
Depositary Shares (RDS.B)
 [ST] S
02/21/2020 03/20/2020 $15,001 - $50,000
g
fedcF
IlINg  S TATuS : New SP Microsoft Corporation (MSFT) [OP] P 03/02/2020 03/05/2020 $50,001 - $100,000
FIlINg  S TATuS : New South State Corporation (SSB)
[ST]
S (partial)
02/21/2020 03/20/2020 $50,001 - $100,000
g
fedcF
IlINg  S TATuS : New * For the complete list"""

PTR_2015_DELETED = """JT Caterpillar, Inc. (CAT) E 08/11/2014 08/31/2014 $1,001 - $15,000 F
ILINg  S TATUS : Deleted S
UBHoLDINg  o F : Brokerage #2 USAA 8425 D
ESCRIPTIoN : moved to new account 2000004253
JT Corning Incorporated (gLW) P 08/1/2014 08/31/2014 $1,001 - $15,000 F
ILINg  S TATUS : New
Ft Unit 5221 Sabrient b akers Dozen Port2015
P
01/14/2015 01/20/2015 $100,001 - $250,000 F"""

CDIR = """<html><body><pre>
                    STANDING COMMITTEES OF THE HOUSE

                               Agriculture

          1301 Longworth House Office Building, phone 225-2171

                      <a href="http://agriculture.house.gov">http://agriculture.house.gov</a>

                   K. Michael Conaway, of Texas, Chair

Bob Goodlatte, of Virginia.          Collin C. Peterson, of Minnesota.
Frank D. Lucas, of Oklahoma.         David Scott, of Georgia.


                              SUBCOMMITTEES

                Biotechnology, Horticulture, and Research

                    Rodney Davis, of Illinois, Chair

Bob Gibbs, of Ohio.                  Michelle Lujan Grisham, of New

                                  STAFF

Staff Director.--Somebody.

                            Financial Services

            2129 Rayburn House Office Building, phone 225-4247

                   Maxine Waters, of California, Chairwoman

                 Somebody Else, of Ohio, Vice Chair

 Carolyn B. Maloney, of New York.     Patrick T. McHenry, of North
 Nydia M. Velazquez, of New York.        Carolina.

                                  STAFF
</pre></body></html>"""

OFFICERS = """
Speaker of the House of Representatives.--Paul D. Ryan.
    Special Assistant to the Speaker.--Will Miller.
Majority Leader.--Kevin McCarthy.
Majority Whip.--Steve Scalise.
    Chief Deputy Whip.--Patrick T. McHenry.
Office of the Democratic Leader.--Hon. Nancy Pelosi.
    Counsel to the Democratic Leader.--Bernie Raimo, 225-0100.
Democratic Whip.--Steny H. Hoyer.
Assistant Speaker of the House of Representatives.--Ben Ray Lujan.
"""


def test_parse_ptr_2020_format() -> None:
    rows = C.parse_ptr_text(PTR_2020)
    assert [r["ticker"] for r in rows] == ["GOOGL", "RDS.B", "MSFT", "SSB"]
    g, r, m, s = rows
    assert (g["tx_type"], g["asset_type"], g["amount_lo"], g["amount_hi"]) == ("P", "ST", 1001.0, 15000.0)
    assert g["tx_date"] == pd.Timestamp("2020-02-28") and g["notif_date"] == pd.Timestamp("2020-03-20")
    assert r["tx_type"] == "S" and s["tx_type"] == "S_partial"
    assert m["is_option"] and not C.is_stock_purchase(m)
    assert C.is_stock_purchase(g) and not C.is_stock_purchase(r)
    assert C.count_tx_rows(PTR_2020) == 4


def test_parse_ptr_deleted_and_untickered() -> None:
    rows = C.parse_ptr_text(PTR_2015_DELETED)
    assert [r["ticker"] for r in rows] == ["CAT", "GLW"]
    assert rows[0]["deleted"] and rows[0]["tx_type"] == "E"
    assert not rows[1]["deleted"] and rows[1]["tx_date"] == pd.Timestamp("2014-08-01")
    assert rows[1]["owner"] == "JT" and C.is_stock_purchase(rows[1])
    assert C.count_tx_rows(PTR_2015_DELETED) == 3     # the unit trust has no ticker but is a row


def test_cdir_committees_chair_and_ranking() -> None:
    got = [(r.role, r.committee, r.name, r.state) for r in C.parse_cdir_committees(CDIR, 115)]
    assert got == [("chair", "Agriculture", "K. Michael Conaway", "TX"),
                   ("ranking", "Agriculture", "Collin C. Peterson", "MN"),
                   ("chair", "Financial Services", "Maxine Waters", "CA"),
                   ("ranking", "Financial Services", "Patrick T. McHenry", "NC")]


def test_cdir_officers() -> None:
    got = [(r.role, r.name) for r in C.parse_cdir_officers(OFFICERS, 115)]
    assert got == [("speaker", "Paul D. Ryan"), ("majority_leader", "Kevin McCarthy"),
                   ("majority_whip", "Steve Scalise"), ("minority_leader", "Nancy Pelosi"),
                   ("minority_whip", "Steny H. Hoyer")]


def test_name_matching_and_roles() -> None:
    assert C.name_matches("K. Michael", "Conaway", "K. Michael Conaway")
    assert C.name_matches("Frank", "Pallone", "Frank Pallone, Jr.")
    assert C.name_matches("Debbie", "Wasserman Schultz", "Debbie Wasserman Schultz")
    assert C.name_matches("Robert C.", "Scott", "Robert C. ``Bobby'' Scott")
    assert not C.name_matches("Austin", "Scott", "David Scott")
    assert not C.name_matches("Tim", "Ryan", "Paul D. Ryan")
    roster = [C.Leader(117, "chair", "Agriculture", "David Scott", "GA"),
              C.Leader(117, "speaker", "", "Nancy Pelosi", "")]
    assert [r.role for r in C.leader_roles("David", "Scott", "GA13", 117, roster)] == ["chair"]
    assert C.leader_roles("Austin", "Scott", "GA08", 117, roster) == []
    assert C.leader_roles("David", "Scott", "GA13", 116, roster) == []
    assert [r.role for r in C.leader_roles("Nancy", "Pelosi", "CA12", 117, roster)] == ["speaker"]


def test_congress_of() -> None:
    assert C.congress_of(pd.Timestamp("2016-06-01")) == 114
    assert C.congress_of(pd.Timestamp("2017-01-02")) == 114
    assert C.congress_of(pd.Timestamp("2017-01-03")) == 115
    assert C.congress_of(pd.Timestamp("2022-12-30")) == 117


def test_read_fd_index_from_zip() -> None:
    txt = ("Prefix\tLast\tFirst\tSuffix\tFilingType\tStateDst\tYear\tFilingDate\tDocID\n"
           "Hon.\tAllen\tRichard W.\t\tP\tGA12\t2020\t7/20/2020\t20016985\n"
           "Hon.\tAllen\tRichard W.\t\tO\tGA12\t2020\t5/15/2020\t10036022\n"
           "\tDoe\tJane\t\tP\tTX01\t2020\t1/2/2020\t8213\n")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("2020FD.txt", "﻿" + txt)
    df = C.read_fd_index(buf.getvalue())
    assert len(df) == 3 and df["efiled"].tolist() == [True, False, False]
    assert df["FilingDate"].iloc[0] == pd.Timestamp("2020-07-20")


def test_resolve_instrument_ticker_then_edgar_cik() -> None:
    by_base = {"META": ["META"], "RTX": ["RTX~20200402", "RTX"], "HCP": ["HCP"]}
    bars = {"META": ("2016-01-04", "2022-12-30"), "RTX~20200402": ("2016-01-04", "2020-04-02"),
            "RTX": ("2020-04-03", "2022-12-30"), "HCP": ("2021-12-09", "2022-12-30")}
    day = pd.Timestamp("2017-06-01")

    def trades(c: str) -> bool:
        lo, hi = bars[c]
        return pd.Timestamp(lo) <= day <= pd.Timestamp(hi)

    hist = pd.DataFrame({"ticker": ["FB", "UTX", "HCP", "HCP"], "cik": [1326801, 101829, 765880, 1720671],
                         "first_seen": pd.to_datetime(["2015-01-07", "2015-01-06", "2015-01-05", "2021-12-08"]),
                         "last_seen": pd.to_datetime(["2022-06-02", "2020-04-01", "2019-09-05", "2025-03-03"]),
                         "n_filings": [1619, 335, 227, 350]})
    by_cik = {1326801: ["META"], 101829: ["RTX~20200402", "RTX"], 1720671: ["HCP"]}
    assert C.resolve_instrument("META", day, by_base, trades) == "META"
    assert C.resolve_instrument("FB", day, by_base, trades) is None            # no history given
    assert C.resolve_instrument("FB", day, by_base, trades, hist, by_cik) == "META"
    assert C.resolve_instrument("UTX", day, by_base, trades, hist, by_cik) == "RTX~20200402"
    assert C.resolve_instrument("HCP", day, by_base, trades, hist, by_cik) is None   # HashiCorp not trading
