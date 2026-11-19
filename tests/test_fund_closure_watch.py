"""scripts/fund_closure_watch.py on recorded EDGAR full-text-search responses (offline)."""
from __future__ import annotations

import importlib.util
import json
import sys
import urllib.error
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "fund_watch"
_spec = importlib.util.spec_from_file_location("fund_watch", ROOT / "scripts" / "fund_closure_watch.py")
W = importlib.util.module_from_spec(_spec)
sys.modules["fund_watch"] = W
_spec.loader.exec_module(W)


def test_funds_are_slot5s_leveraged_etfs():
    funds = W.slot5_funds()
    assert sorted(funds) == ["EFO", "TMF", "TYD", "UGL", "UPRO"]
    assert funds["UPRO"] == "ProShares UltraPro S&P500" and funds["UGL"] == "ProShares Ultra Gold"
    assert "(" not in funds["EFO"]


def test_user_agent_is_generic_and_queries_are_polite():
    assert "@" not in W.USER_AGENT and W.MIN_INTERVAL_S >= 0.1          # SEC fair access: ≤ 10 requests/s
    url = W.query_url("Direxion Daily 20+ Year Treasury Bull 3X", W.date(2026, 11, 4), W.date(2026, 11, 18))
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
    assert q["q"][0].startswith('"Direxion Daily 20+ Year Treasury Bull 3X" (liquidate OR')
    assert q["forms"] == ["497,497K,424B3,8-K"] and q["startdt"] == ["2026-11-04"] and q["enddt"] == ["2026-11-18"]


def test_hits_reported_with_filing_links(capsys):
    seen: list[str] = []

    def get(url: str) -> bytes:
        seen.append(url)
        name = "efts_ugl_2026-03.json" if "Ultra+Gold" in url or "Ultra%20Gold" in url else "efts_empty.json"
        return (FIX / name).read_bytes()

    assert W.main(["--today", "2026-03-31", "--days", "30"], get=get) == 1
    out = capsys.readouterr().out
    assert len(seen) == 5
    assert "2 filing(s) to READ" in out and "UGL: 424B3 2026-03-26" in out
    assert "https://www.sec.gov/Archives/edgar/data/1415311/000119312526126553/d86378d424b3.htm" in out


def test_no_hits_and_failed_query():
    empty = (FIX / "efts_empty.json").read_bytes()
    assert W.main(["--today", "2026-11-18"], get=lambda url: empty) == 0

    def flaky(url: str) -> bytes:
        if "UltraPro" in url:
            raise urllib.error.URLError("timeout")
        return empty

    res = W.scan(W.slot5_funds(), W.date(2026, 11, 4), W.date(2026, 11, 18), flaky)
    assert res["hits"] == [] and len(res["errors"]) == 1 and res["errors"][0].startswith("UPRO")
    assert W.main(["--today", "2026-11-18", "--json"], get=flaky) == 2


def test_parse_hits_fixture_fields():
    hits = W.parse_hits(json.loads((FIX / "efts_ugl_2026-03.json").read_text()), "UGL")
    assert [h["file_date"] for h in hits] == sorted([h["file_date"] for h in hits], reverse=True)
    assert all(h["form"] == "424B3" and h["filer"].startswith("ProShares Trust II") for h in hits)
