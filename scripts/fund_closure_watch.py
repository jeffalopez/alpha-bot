"""slot5 fund-closure early warning: EDGAR full-text search for 497 / 497K (and 424B3 / 8-K) filings that name a
slot5 leveraged fund next to liquidation wording. Read-only; reports hits, changes nothing.

    PYTHONPATH=src .venv/bin/python scripts/fund_closure_watch.py [--days 14] [--today YYYY-MM-DD] [--json]

One `efts.sec.gov/LATEST/search-index` query per fund (5 requests per run, ≥ 0.25 s apart: SEC fair access allows
10/s), a generic descriptive User-Agent (never a personal email; override with FUND_WATCH_USER_AGENT), filed in the
last ``--days`` days. Forms: 497 / 497K (the 1940-Act funds' prospectus supplements) plus 424B3 and 8-K, because UGL
is a commodity pool (ProShares Trust II) whose supplements and closure notices are 424B3 / 8-K, never 497. The
funds are slot5's leveraged ETFs: the symbols of `config/paper_slots.yml` → slot5 that are a fund in
`data/levered.FUNDS` (UPRO, EFO, TYD, TMF, UGL); the query is the fund's exact name in quotes AND any liquidation
word.

A hit is a filing to READ, not a closure: annual prospectuses and SAIs carry generic "may liquidate" wording (the
2026-11-15 scout found only those). A real closure supplement (board-approved liquidation, last trading day) means
the fallback in `strategies/round7.growth_weights(..., available=)` will move that leg to 1× once the fund stops
trading; write it up under ISSUES.md "Needs Claude review" with the filing link. Exit 0 = no hit, 1 = hits to read,
2 = a query failed (the result is incomplete). FTS facts: `research/topics/alt-data-behavioral.md` (EDGAR FTS).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "src"))

FTS_URL = "https://efts.sec.gov/LATEST/search-index"
USER_AGENT = os.environ.get("FUND_WATCH_USER_AGENT",
                            "alpha-bot-fund-watch/1.0 (non-commercial research; weekly 5-request check)")
FORMS = "497,497K,424B3,8-K"
TERMS = '(liquidate OR liquidation OR liquidating OR "plan of liquidation" OR "cease trading" OR delisting)'
MIN_INTERVAL_S = 0.25
TIMEOUT_S = 20.0
ARCHIVE = "https://www.sec.gov/Archives/edgar/data/{cik}/{adsh}/{filename}"

Getter = Callable[[str], bytes]


def slot5_funds(config: Path = REPO / "config" / "paper_slots.yml") -> dict[str, str]:
    """Ticker → fund name for slot5's leveraged funds (config symbols that are a `data/levered.FUNDS` fund)."""
    import yaml

    from alpha_bot.data.levered import FUNDS

    symbols = set(yaml.safe_load(config.read_text())["slots"]["slot5"]["symbols"])
    return {f.symbol: f.note.split(" (")[0] for f in FUNDS.values() if f.symbol in symbols}


RETRIES = 2                 # server errors (5xx) and timeouts are retried this many times
RETRY_WAIT_S = 5.0


def query_url(name: str, start: date, end: date) -> str:
    params = {"q": f'"{name}" {TERMS}', "forms": FORMS, "dateRange": "custom", "startdt": start.isoformat(),
              "enddt": end.isoformat()}
    return FTS_URL + "?" + urllib.parse.urlencode(params)


def http_getter() -> Getter:
    last = [0.0]

    def get(url: str) -> bytes:
        wait = MIN_INTERVAL_S - (time.monotonic() - last[0])
        if wait > 0:
            time.sleep(wait)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
        for attempt in range(RETRIES + 1):
            last[0] = time.monotonic()
            try:
                with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
                    return r.read(5_000_000)
            except urllib.error.HTTPError as e:
                # 2026-12-25: one 500 from EDGAR's search left the week's check incomplete: retry server errors
                if e.code < 500 or attempt == RETRIES:
                    raise
            except (urllib.error.URLError, TimeoutError):
                if attempt == RETRIES:
                    raise
            time.sleep(RETRY_WAIT_S * (attempt + 1))
        raise RuntimeError("unreachable")
    return get


def parse_hits(payload: dict, ticker: str) -> list[dict[str, Any]]:
    out = []
    for h in payload.get("hits", {}).get("hits", []):
        s = h.get("_source", {})
        adsh, _, filename = h.get("_id", "").partition(":")
        ciks = [str(int(c)) for c in s.get("ciks") or []]
        out.append({"fund": ticker, "form": s.get("form"), "file_date": s.get("file_date"), "adsh": adsh,
                    "filer": (s.get("display_names") or [""])[0],
                    "url": ARCHIVE.format(cik=ciks[0], adsh=adsh.replace("-", ""), filename=filename)
                    if ciks and filename else None})
    return sorted(out, key=lambda r: (r["file_date"] or "", r["adsh"]), reverse=True)


def scan(funds: dict[str, str], start: date, end: date, get: Getter) -> dict[str, Any]:
    hits: list[dict] = []
    errors: list[str] = []
    for ticker, name in sorted(funds.items()):
        try:
            payload = json.loads(get(query_url(name, start, end)))
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as e:
            errors.append(f"{ticker}: {type(e).__name__}: {e}")
            continue
        hits += parse_hits(payload, ticker)
    return {"window": [start.isoformat(), end.isoformat()], "funds": funds, "forms": FORMS, "hits": hits,
            "errors": errors}


def render(res: dict[str, Any]) -> str:
    w = res["window"]
    lines = [f"slot5 fund-closure watch: {', '.join(sorted(res['funds']))}; forms {res['forms']}; "
             f"filed {w[0]} → {w[1]}"]
    if res["errors"]:
        lines += [f"  QUERY FAILED (incomplete): {e}" for e in res["errors"]]
    if not res["hits"]:
        lines.append("  no filing names a slot5 fund next to liquidation wording" +
                     ("" if not res["errors"] else " (in the queries that ran)"))
    else:
        lines.append(f"  {len(res['hits'])} filing(s) to READ (prospectuses carry generic 'may liquidate' text; "
                     "only a board-approved closure supplement matters):")
        lines += [f"  - {h['fund']}: {h['form']} {h['file_date']} {h['filer']} {h['url']}" for h in res["hits"]]
    return "\n".join(lines)


def main(argv: list[str] | None = None, get: Getter | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--days", type=int, default=14, help="look-back window in calendar days (default 14)")
    p.add_argument("--today", default=None)
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    end = date.fromisoformat(a.today) if a.today else date.today()
    res = scan(slot5_funds(), end - timedelta(days=a.days), end, get or http_getter())
    print(json.dumps(res, indent=1) if a.json else render(res))
    return 2 if res["errors"] else (1 if res["hits"] else 0)


if __name__ == "__main__":
    sys.exit(main())
