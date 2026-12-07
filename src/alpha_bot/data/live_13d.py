"""Live (forward-only) activist 13D events for the paper engine: SM-1's ``activist_13d`` input.

The research table (`data/events.py`) is holdout-locked to ≤ 2022 and reads the quarterly full
index. The live run needs only the last ~60 days, so this module reads EDGAR's **daily** index
(``master.YYYYMMDD.idx``), keeps initial Schedule 13D filings, fetches each submission's text once,
and classifies Item 4 with the research rule (`events.classify_item4`: activist keywords and no
deal keywords).

Form names: SEC moved Schedule 13D to a structured XML form on 2024-12-18. Filings before that are
``SC 13D`` (HTML/text, Item 4 found by `events.extract_item4`); from then on they are
``SCHEDULE 13D`` with Item 4 in ``<item4><transactionPurpose>``. Both are handled; amendments
(``/A``) are never events, as in research.

Timing: an event is keyed by the header's ACCEPTANCE-DATETIME (Eastern). The daily index for day
d is published the evening of d, before the engine's next-morning run decides at d's close
(`strategies.smallmid.activist_flag_panel` counts filings accepted before 16:00 ET on the decision
date).

Cache (under the live EDGAR cache, persisted by actions/cache): ``sc13d/index/YYYYMMDD.json`` (the
day's initial-13D rows; only days before today are cached, a 404 on a past weekday is a holiday),
``sc13d/filings/<accession>.json`` (parsed header + classification). Entries older than
:data:`KEEP_DAYS` are pruned.
"""
from __future__ import annotations

import html
import json
import re
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests

from alpha_bot.data import events as ev
from alpha_bot.data.live_inputs import INDEX_URL, Fetcher, SecFetcher, _atomic_write

INITIAL_FORMS = frozenset({"SC 13D", "SCHEDULE 13D"})
KEEP_DAYS = 400
_PURPOSE = re.compile(r"<transactionPurpose>(.*?)</transactionPurpose>", re.S | re.I)
_CDATA = re.compile(r"^\s*<!\[CDATA\[(.*)\]\]>\s*$", re.S)


def parse_daily_index(body: bytes) -> list[dict]:
    """Initial Schedule 13D rows of one daily master index: [{accession, filename, cik}], one per
    (accession, listed CIK); the index lists every party (subject and filers)."""
    out = []
    for line in body.decode("latin-1").splitlines():
        parts = line.split("|")
        if len(parts) != 5 or parts[2].strip() not in INITIAL_FORMS:
            continue
        fn = parts[4].strip()
        out.append({"accession": fn.rsplit("/", 1)[-1].removesuffix(".txt"), "filename": fn,
                    "cik": int(parts[0])})
    return out


def item4_text(sub: str) -> str:
    """Item 4 ("Purpose of Transaction") of a Schedule 13D submission, XML (2024-12+) or legacy text."""
    m = _PURPOSE.search(sub)
    if m:
        raw = m.group(1)
        c = _CDATA.match(raw)
        return html.unescape(c.group(1) if c else raw).strip()
    docs = ev.split_documents(sub)
    main = next((d for d in docs if d["type"].upper().startswith(("SC 13D", "SCHEDULE 13D"))),
                docs[0] if docs else None)
    return ev.extract_item4(ev.html_to_text(main["text"])) if main else ""


def parse_submission(sub: str) -> dict:
    h = ev.parse_sec_header(sub)
    item4 = item4_text(sub)
    cls = ev.classify_item4(item4)
    return {"accession": h.get("accession"), "form": (h.get("form") or "").strip(),
            "accepted_ts": str(h["accepted_ts"]) if pd.notna(h.get("accepted_ts")) else None,
            "subject_cik": int(h["subject"][0]) if h.get("subject") else None,
            "subject_name": h["subject"][1] if h.get("subject") else None,
            "item4_chars": len(item4), **cls}


class Live13D:
    def __init__(self, root: Path | str, fetcher: Fetcher | None = None,
                 log: Callable[[str], None] | None = print) -> None:
        self.root = Path(root) / "sc13d"
        self.fetcher = fetcher or SecFetcher()
        self.log = log or (lambda _m: None)
        self._listing: dict[tuple[int, int], set[str] | None] = {}

    def _published(self, y: int, q: int) -> set[str] | None:
        """Daily-index file names SEC lists for a quarter (its ``index.json``), or None if unavailable.
        SEC answers 403 (not 404) for a file that doesn't exist, so files are only requested if listed."""
        if (y, q) not in self._listing:
            body = self.fetcher.get(INDEX_URL.format(y=y, q=q) + "index.json")
            self._listing[(y, q)] = None if body is None else {
                it.get("name", "") for it in json.loads(body).get("directory", {}).get("item", [])}
        return self._listing[(y, q)]

    def _day_rows(self, d: date, today: date) -> list[dict] | None:
        p = self.root / "index" / f"{d:%Y%m%d}.json"
        if p.exists():
            return json.loads(p.read_text())
        q = (d.month - 1) // 3 + 1
        name = f"master.{d:%Y%m%d}.idx"
        listed = self._published(d.year, q)
        body = None
        if listed is None or name in listed:
            body = self.fetcher.get(INDEX_URL.format(y=d.year, q=q) + name)
        if body is None:
            if listed is not None and d < today - timedelta(days=3):   # not listed, long past: a holiday
                _atomic_write(p, b"[]")
                return []
            return None                          # maybe not published yet: try again next run
        rows = parse_daily_index(body)
        if d < today:
            _atomic_write(p, json.dumps(rows).encode())
        return rows

    def _filing(self, acc: str, filename: str) -> dict | None:
        p = self.root / "filings" / f"{acc}.json"
        if p.exists():
            return json.loads(p.read_text())
        try:
            body = self.fetcher.get(ev.filing_url(filename))
        except requests.RequestException as e:      # SEC kept failing after the fetcher's retries (2026-12-07: 502)
            self.log(f"[13d] {acc}: fetch failed after retries ({e}); skipped this run, retried next run")
            return None                              # not cached, so the next run fetches it again
        if body is None:
            return None
        rec = parse_submission(body.decode("latin-1"))
        rec["accession"] = rec["accession"] or acc
        _atomic_write(p, json.dumps(rec).encode())
        return rec

    def events(self, start: date, end: date, today: date | None = None) -> tuple[pd.DataFrame, date | None]:
        """Activist initial-13D events accepted on index days [start, end] (weekdays), as
        (DataFrame[cik, accepted_ts, event_type, accession], last index day covered or None).
        Coverage stops at the first day whose index isn't available yet."""
        today = today or date.today()
        days = [d.date() for d in pd.bdate_range(start, min(end, today))]
        rows, covered = [], None
        for d in days:
            r = self._day_rows(d, today)
            if r is None:
                break
            rows.extend(r)
            covered = d
        accs = {}
        for r in rows:
            accs.setdefault(r["accession"], r["filename"])
        recs = [f for a, fn in accs.items() if (f := self._filing(a, fn)) is not None]
        self.log(f"[live-13d] {len(days)} index days {start}→{end}, covered through {covered}; "
                 f"{len(accs)} initial 13Ds, {sum(1 for f in recs if f['activist'])} activist")
        self._prune(today)
        ok = [f for f in recs if f["activist"] and f["subject_cik"] and f["accepted_ts"]
              and f["form"] in INITIAL_FORMS]
        df = pd.DataFrame({"cik": [int(f["subject_cik"]) for f in ok],
                           "accepted_ts": pd.to_datetime([f["accepted_ts"] for f in ok]),
                           "event_type": "activist_13d", "accession": [f["accession"] for f in ok]})
        return df, covered

    def _prune(self, today: date) -> None:
        cut = today - timedelta(days=KEEP_DAYS)
        old = pd.Timestamp(cut).timestamp()
        for p in (self.root / "filings").glob("*.json"):
            if p.stat().st_mtime < old:
                p.unlink(missing_ok=True)
        for p in (self.root / "index").glob("*.json"):
            try:
                if date(int(p.stem[:4]), int(p.stem[4:6]), int(p.stem[6:])) < cut:
                    p.unlink(missing_ok=True)
            except ValueError:
                continue
