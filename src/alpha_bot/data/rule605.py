"""Monthly archive of Alpaca's SEC Rule 605 execution-quality summaries: a live-cost reference (no trading use).

Why: the weekly scout of 2026-12-20 (research/topics/leverage-costs-taxes.md, item 4) read Alpaca's own amended
Rule 605 reports: S&P 500 market orders cost ≈ 1–1.6 bp per side live (effective spread 1.8–3.2 bp), our 5 bp floor
is conservative. The GO_LIVE shadow test (docs/GO_LIVE.md Part G) can use it as an external check on live fills, so
each month's summary is kept as published (Alpaca's page lists only the last few months).

Source (read 2026-12-20; link format checked 2026-12-27): the index page `INDEX_URL` links one ZIP per reporter and
month, ``https://files.alpaca.markets/disclosures/library/SEC+Rule+605/<REPORTER><YYYYMM>.zip`` with reporter ``APCA``
(agency flow) and ``ALPO`` (fractional executions). Each ZIP holds the summary ``<REPORTER><YYYYMM>.csv`` (~5 KB,
~40 rows: by S&P 500 flag, order-size bucket and order type), a PDF, and an ~11 MB order-level detail ZIP. Only the
summary CSV is archived (the detail would add ~23 MB a month to paper-reports).

Output (under `--out`, paper-reports ``data/forward/rule605``): ``<REPORTER>/<YYYY-MM>.csv.gz`` in the forward
archive's format (`forward_archive.render`: one ``#`` header line with source, month, fetch time, URL, sha256), never
overwritten, and ``checked.json`` (the last successful index check). Monthly and idempotent: the index is read at
most once per `CHECK_EVERY_DAYS` (``--force`` overrides) and only months not yet archived are downloaded, at most
`MAX_NEW` per run. Fail-soft like data/forward_archive.py: every error is logged, the CLI exits 0.

Reader (`read_summaries`, `effective_half_spread_bps`): per month, the mean effective half-spread in bp per side
for a slice (default: APCA, S&P 500, market orders, the $1k–$50k buckets the research note quotes).
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import re
import sys
import zipfile
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from alpha_bot.data.forward_archive import HttpGetter, render

INDEX_URL = "https://alpaca.markets/disclosures/605-reports"      # research/topics/leverage-costs-taxes.md item 4
ZIP_RE = re.compile(r"https://files\.alpaca\.markets/disclosures/library/SEC\+Rule\+605/([A-Z]{4})(\d{4})(\d{2})\.zip")
REPORTERS = ("APCA", "ALPO")
CHECK_EVERY_DAYS = 7          # the index is read at most once a week (reports are monthly)
MAX_NEW = 4                   # ZIPs downloaded per run (~11.5 MB each)
DEADLINE_S = 50.0             # whole run (monitor.yml / the Mac cap the step at 60 s)
TIMEOUT_S = 40.0              # one ~11.5 MB ZIP
STAMP = "checked.json"
# the summary's order-size buckets the scout quoted ($1k–$50k): OrderSize codes 1000 / 5000 / 10000 / 20000
DEFAULT_SIZES = ("1000", "5000", "10000", "20000")

Getter = Callable[[str], "bytes | None"]


def _log(msg: str) -> None:
    print(f"rule605: {msg}", file=sys.stderr)


def zip_links(html: str) -> list[tuple[str, str, str]]:
    """(reporter, 'YYYY-MM', url) of every summary ZIP the index page links, newest month first, de-duplicated."""
    seen: dict[tuple[str, str], str] = {}
    for m in ZIP_RE.finditer(html):
        rep, ym = m.group(1), f"{m.group(2)}-{m.group(3)}"
        if rep in REPORTERS and 1 <= int(m.group(3)) <= 12:
            seen.setdefault((rep, ym), m.group(0))
    return sorted(((r, ym, u) for (r, ym), u in seen.items()), key=lambda x: (x[1], x[0]), reverse=True)


def summary_csv(data: bytes, reporter: str, ym: str) -> tuple[list[str], list[list[str]]] | None:
    """The summary CSV (header, rows) inside a monthly ZIP; None if it is missing or unreadable."""
    name = f"{reporter}{ym.replace('-', '')}.csv"
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            member = next((n for n in z.namelist() if n.rsplit("/", 1)[-1] == name), None)
            if member is None:
                return None
            text = z.read(member).decode("utf-8-sig")
    except (zipfile.BadZipFile, KeyError, UnicodeDecodeError, OSError):
        return None
    rows = [r for r in csv.reader(io.StringIO(text)) if r]
    if len(rows) < 2 or "AvgEffctvSprdPct" not in rows[0]:
        return None
    return rows[0], rows[1:]


def _stamp_age_days(out_dir: Path, now: datetime) -> float | None:
    try:
        t = datetime.fromisoformat(json.loads((out_dir / STAMP).read_text())["checked_utc"].replace("Z", "+00:00"))
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return (now - t).total_seconds() / 86400


def checked_recently(out_dir: Path | str, now: datetime, days: int = CHECK_EVERY_DAYS) -> bool:
    """True when the index was read successfully within `days` (the Mac fallback's "present" evidence)."""
    age = _stamp_age_days(Path(out_dir), now)
    return age is not None and -1 <= age < days


def archive(out_dir: Path | str, get: Getter | None = None, now: datetime | None = None, force: bool = False,
            max_new: int = MAX_NEW) -> list[Path]:
    """Read the index (unless checked within CHECK_EVERY_DAYS) and archive every month not yet archived (at most
    `max_new` downloads). Returns the files written. Never raises for a network or parse problem (logged)."""
    out_dir, now = Path(out_dir), now or datetime.now(UTC)
    if not force and checked_recently(out_dir, now):
        _log(f"index checked within {CHECK_EVERY_DAYS} days; nothing to do")
        return []
    get = get or HttpGetter(deadline=DEADLINE_S, timeout=TIMEOUT_S)
    page = get(INDEX_URL)
    if not page:
        _log("index unavailable; will retry next run")
        return []
    links = zip_links(page.decode("utf-8", "replace"))
    if not links:
        _log("index has no Rule 605 ZIP links (page changed?); will retry next run")
        return []
    written: list[Path] = []
    missing = [x for x in links if not (out_dir / x[0] / f"{x[1]}.csv.gz").exists()]
    complete = True
    for rep, ym, url in missing[:max_new]:
        data = get(url)
        got = summary_csv(data, rep, ym) if data else None
        if got is None:
            _log(f"{rep} {ym}: no readable summary in {url}")
            complete = False
            continue
        head, rows = got
        p = out_dir / rep / f"{ym}.csv.gz"
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_bytes(render(f"rule605_{rep}", ym, url, now, head, rows))
        tmp.replace(p)
        _log(f"wrote {p} ({len(rows)} rows)")
        written.append(p)
    if complete and len(missing) <= max_new:      # every listed month is archived: the next read can wait a week
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / STAMP).write_text(json.dumps({"checked_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
                                                 "months": sorted({ym for _, ym, _ in links})}, indent=1) + "\n")
    return written


# ---------------------------------------------------------------------------------------------- reader
def read_summaries(root: Path | str, reporter: str = "APCA") -> dict[str, list[dict[str, str]]]:
    """'YYYY-MM' → the archived summary rows (dicts by the CSV's own column names) of `reporter`."""
    out: dict[str, list[dict[str, str]]] = {}
    for p in sorted((Path(root) / reporter).glob("*.csv.gz")):
        try:
            with gzip.open(p, "rt") as fh:
                lines = [ln for ln in fh if not ln.startswith("#")]
            out[p.name[:7]] = list(csv.DictReader(lines))
        except (OSError, EOFError, ValueError):
            continue
    return out


def effective_half_spread_bps(rows: list[dict[str, str]], sp500: str = "Y", order_type: str = "M",
                              sizes: tuple[str, ...] = DEFAULT_SIZES) -> float | None:
    """Mean effective half-spread, bp per side, of the slice (``AvgEffctvSprdPct`` is a fraction of the mid:
    2 × |price − mid| / mid, so half of it × 1e4 = bp per side). None when the slice is empty."""
    v = []
    for r in rows:
        if r.get("Sp500") == sp500 and r.get("OrderType") == order_type and r.get("OrderSize") in sizes:
            try:
                x = float(r["AvgEffctvSprdPct"])
            except (KeyError, TypeError, ValueError):
                continue
            if x == x and x >= 0:
                v.append(x * 1e4 / 2)
    return round(sum(v) / len(v), 3) if v else None


def monthly_cost_bps(root: Path | str, reporter: str = "APCA", **slice_kw) -> dict[str, float]:
    """'YYYY-MM' → `effective_half_spread_bps` of each archived month (months without the slice left out): the
    live-cost reference for the GO_LIVE shadow test (compare with live fills vs their arrival quote)."""
    out = {}
    for ym, rows in read_summaries(root, reporter).items():
        x = effective_half_spread_bps(rows, **slice_kw)
        if x is not None:
            out[ym] = x
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m alpha_bot.data.rule605", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("archive", help="archive new monthly Rule 605 summaries under --out")
    a.add_argument("--out", required=True, help="archive dir (paper-reports: data/forward/rule605)")
    a.add_argument("--force", action="store_true", help=f"read the index even if checked within {CHECK_EVERY_DAYS} d")
    args = ap.parse_args(argv)
    try:
        n = archive(args.out, force=args.force)
        print(f"rule605: {len(n)} file(s)")
    except Exception as e:          # noqa: BLE001  never fail the caller (the monitor)
        _log(f"run failed ({type(e).__name__}: {e})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
