"""Daily forward archive of US stock-borrow fees (Interactive Brokers' public stock-loan file).

Why: the QUEUE idea `borrow-fee-veto` needs point-in-time borrow fees, and no free history exists (IBKR's file is a
current snapshot only). So we archive one snapshot per trading day, starting now; after >= 12 months the archive
supports a pre-registered *forward* veto test. Nothing here trades or feeds a strategy.

Source: IBKR KB article 2024 "Monitoring Stock Loan Availability": anonymous FTP `ftp2.interactivebrokers.com`,
user `shortstock`, empty password; one pipe-delimited text file per country (`usa.txt`), roughly:

    #BOF|2026.11.03|16:45:02
    #SYM|CUR|NAME|CON|ISIN|REBATERATE|FEERATE|AVAILABLE|...
    AAPL|USD|APPLE INC|265598|US0378331005|3.5803|0.2500|>10000000|...
    #EOF|12345

Columns are read by their header names (any order; extra columns ignored), with the historical order as fallback.

Output: `<out>/<asof date>.csv.gz`, one row per US common-stock line (USD, name filter shared with the research
universe, `data.universe._NOT_COMMON`): `symbol,fee,rebate,available`, preceded by one `#` comment line carrying the
file's own timestamp (`asof`, point-in-time) and our fetch time. `available` is kept verbatim (e.g. `>10000000`).
The file is named by the snapshot's own date, and an existing day is never overwritten (first snapshot wins).

Fail-soft by design: stdlib only, socket timeouts plus an overall deadline; every error is logged and the CLI exits
0, so the monitor step that runs it (monitor.yml, combined job) can never fail or be delayed by it.
"""
from __future__ import annotations

import argparse
import gzip
import io
import re
import sys
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

HOST = "ftp2.interactivebrokers.com"
USER = "shortstock"
FILE = "usa.txt"
TIMEOUT_S = 20.0           # per socket operation
DEADLINE_S = 40.0          # whole download (the workflow step has a 1-minute cap on top)
MAX_BYTES = 30_000_000     # a runaway download is cut off, not archived
LEGACY_COLUMNS = ["SYM", "CUR", "NAME", "CON", "ISIN", "REBATERATE", "FEERATE", "AVAILABLE"]
_BOF_TS = re.compile(r"(\d{4})[.\-/](\d{2})[.\-/](\d{2})\D+(\d{2}):(\d{2})(?::(\d{2}))?")


@dataclass
class Snapshot:
    asof_raw: str              # the header's timestamp, verbatim ("" if missing)
    asof: datetime | None      # parsed (naive; IBKR does not state the zone)
    rows: list[dict]           # one dict per data line, keys = header column names
    declared_rows: int | None  # the #EOF count, if any


def parse(text: str) -> Snapshot:
    """Parse the pipe-delimited file. Tolerant: blank/short lines are skipped, unknown columns ignored."""
    asof_raw, cols, rows, declared = "", list(LEGACY_COLUMNS), [], None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        parts = [p.strip() for p in line.split("|")]
        tag = parts[0].upper()
        if tag == "#BOF":
            asof_raw = " ".join(p for p in parts[1:] if p)
        elif tag == "#EOF":
            declared = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None
        elif tag.startswith("#SYM"):
            cols = [parts[0].lstrip("#").upper()] + [p.upper() for p in parts[1:]]
        elif not line.startswith("#") and len(parts) >= 7:
            rows.append(dict(zip(cols, parts, strict=False)))
    return Snapshot(asof_raw, _parse_ts(asof_raw), rows, declared)


def _parse_ts(raw: str) -> datetime | None:
    m = _BOF_TS.search(raw or "")
    if not m:
        return None
    y, mo, d, h, mi, s = (int(g) if g else 0 for g in m.groups())
    try:
        return datetime(y, mo, d, h, mi, s)
    except ValueError:
        return None


def _num(v: str | None) -> str:
    """A rate as a compact string ('0.2500' -> '0.25'); '' if not numeric."""
    try:
        return format(float(v), "g") if v not in (None, "") else ""
    except ValueError:
        return ""


def us_common(rows: list[dict]) -> list[dict]:
    """USD rows of US common stocks: symbol present, name passes the research universe's common-stock filter."""
    from alpha_bot.data.universe import _is_common  # one shared definition of "common stock"
    out = []
    for r in rows:
        sym = (r.get("SYM") or "").strip()
        if not sym or (r.get("CUR") or "").upper() != "USD" or not _is_common(r.get("NAME") or ""):
            continue
        out.append({"symbol": sym, "fee": _num(r.get("FEERATE")), "rebate": _num(r.get("REBATERATE")),
                    "available": (r.get("AVAILABLE") or "").strip()})
    out.sort(key=lambda r: r["symbol"])
    return out


def day_path(out_dir: Path | str, snap: Snapshot, now: datetime) -> Path:
    """`<out>/<YYYY-MM-DD>.csv.gz`, dated by the snapshot's own timestamp (else the fetch's UTC date)."""
    day = (snap.asof or now).date().isoformat()
    return Path(out_dir) / f"{day}.csv.gz"


def render(snap: Snapshot, rows: list[dict], now: datetime) -> bytes:
    head = f"# source=ibkr {FILE} asof={snap.asof.isoformat() if snap.asof else ''} asof_raw={snap.asof_raw!r} " \
           f"fetched_utc={now.strftime('%Y-%m-%dT%H:%M:%SZ')} rows_in_file={len(snap.rows)}\n"
    body = "symbol,fee,rebate,available\n" + "".join(
        f"{r['symbol']},{r['fee']},{r['rebate']},{r['available']}\n" for r in rows)
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0, compresslevel=9) as gz:   # mtime=0: reproducible bytes
        gz.write((head + body).encode())
    return buf.getvalue()


def fetch(host: str = HOST, user: str = USER, name: str = FILE, timeout: float = TIMEOUT_S,
          deadline: float = DEADLINE_S, ftp_factory=None) -> str | None:
    """Download the file; None (logged) on ANY failure. `ftp_factory(host, timeout)` is injectable for tests."""
    import ftplib
    factory = ftp_factory or (lambda h, t: ftplib.FTP(h, timeout=t))
    t0, buf = time.monotonic(), bytearray()

    def _chunk(b: bytes) -> None:
        buf.extend(b)
        if time.monotonic() - t0 > deadline or len(buf) > MAX_BYTES:
            raise TimeoutError(f"download over {deadline:.0f}s or {MAX_BYTES} bytes")

    ftp = None
    try:
        ftp = factory(host, timeout)
        ftp.login(user, "")
        ftp.retrbinary(f"RETR {name}", _chunk)
        return bytes(buf).decode("utf-8", errors="replace")
    except Exception as e:          # noqa: BLE001  fail-soft: any network/protocol error is just "no snapshot today"
        print(f"borrow_fees: fetch failed ({type(e).__name__}: {e})", file=sys.stderr)
        return None
    finally:
        if ftp is not None:
            try:
                ftp.quit()
            except Exception:       # noqa: BLE001
                pass


def archive(out_dir: Path | str, text: str | None = None, now: datetime | None = None, **fetch_kw) -> Path | None:
    """Fetch (unless `text` is given), parse, filter, write today's file. Returns the path written, else None."""
    now = now or datetime.now(UTC)
    text = fetch(**fetch_kw) if text is None else text
    if not text:
        return None
    snap = parse(text)
    rows = us_common(snap.rows)
    if not rows:
        print(f"borrow_fees: no US common-stock rows in {len(snap.rows)} lines; nothing written", file=sys.stderr)
        return None
    path = day_path(out_dir, snap, now)
    if path.exists():
        print(f"borrow_fees: {path.name} already archived; kept")
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    data = render(snap, rows, now)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)
    print(f"borrow_fees: wrote {path} ({len(rows)} rows of {len(snap.rows)}, {len(data) / 1024:.0f} KB, "
          f"asof {snap.asof_raw or 'unknown'})")
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m alpha_bot.data.borrow_fees", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("archive", help="fetch today's IBKR US file and write <out>/<asof date>.csv.gz")
    a.add_argument("--out", required=True, help="archive directory (paper-reports: data/forward/borrow_fees)")
    a.add_argument("--from-file", help="parse this local copy instead of downloading (manual backfill of one day)")
    args = ap.parse_args(argv)
    try:
        text = Path(args.from_file).read_text(errors="replace") if args.from_file else None
        archive(args.out, text=text)
    except Exception as e:          # noqa: BLE001  never fail the caller (the monitor)
        print(f"borrow_fees: archive failed ({type(e).__name__}: {e})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
