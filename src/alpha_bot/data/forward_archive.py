"""Daily forward archive of free data that has free daily snapshots but no reliable point-in-time history (gap G5).

Why: ideas blocked only on missing history (short-volume veto, ETF flow reversal, Form 144 retained-shares) become
testable on never-seen data in 2-3 years if we save what is published each day, stamped with when we saw it.
Design note: `research/topics/forward-data-archive.md`. Nothing here trades, feeds a strategy or is a trial.
Sibling of `data/borrow_fees.py` (IBKR borrow fees), same contract.

Sources (no credentials except `options`; generic User-Agent, override with FORWARD_ARCHIVE_USER_AGENT;
<= 4 requests/s overall):

* `finra`  FINRA Reg SHO daily short-sale volume, Consolidated NMS file
  `https://cdn.finra.org/equity/regsho/daily/CNMSshvol<YYYYMMDD>.txt` (posted by 18:00 ET on the trade date;
  FINRA sometimes re-posts an "Updated" file later). The last few weekdays are re-checked every run: the first copy
  is `<date>.csv.gz`; a later copy with different content is kept beside it as `<date>.rev-<fetch stamp>.csv.gz`, so a
  test can use exactly what was known on each day. Rows with total volume < 100,000 shares are dropped to keep the
  tree small (FINRA's own CDN keeps the full files back to 2018-08).
* `form144`  SEC EDGAR daily form index `https://www.sec.gov/Archives/edgar/daily-index/<Y>/QTR<q>/form.<YYYYMMDD>.idx`
  (built nightly from ~22:00 ET, so the newest one is the previous business day), filtered to Form 144 / 144/A.
  The filings themselves stay on EDGAR permanently; the archive records the as-of index.
* `etf`  ETF shares outstanding from State Street's public NAV-history workbooks
  `https://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-<ticker>.xlsx` (SPY, BIL and the
  11 Select Sector SPDRs). The last 10 rows per fund are archived each fetch day, so later restatements show up.
* `options`  (G10; Jeff approved the key 2026-11-18) Alpaca's free **indicative** options snapshots
  `https://data.alpaca.markets/v1beta1/options/snapshots/<underlying>?feed=indicative` for SPY + a fixed list of
  large names (`OPTIONS_UNDERLYINGS`): bid/ask/sizes, last trade, day volume, Black-Scholes implied vol and greeks
  (computed by Alpaca), the next two standard monthly expiries (3rd Friday; DTE >= 14), strikes within +-20% of the
  IEX spot. Indicative = Alpaca's free derived feed (trades delayed, quotes modified; not OPRA). Needs a data key
  in ALPACA_DATA_API_KEY / ALPACA_DATA_SECRET_KEY (monitor.yml maps slot4's paper pair to them in its own step
  only); without one it logs and skips. Not in the default (keyless) source list: run with `--sources options`.

Output (under `--out`, paper-reports `data/forward/`): `<source dir>/<date>.csv.gz`, one `#` header line (source,
source_date, fetched_utc, url, sha256 of the body, rows) and a CSV body. An existing file is never overwritten.

Two options for the Mac fallback (ops/fallback.py; monitor.yml passes neither):
* `--day YYYY-MM-DD` names the `etf` and `options` snapshots by that (ET session) date instead of the fetch's UTC
  date: the Mac's after-close run often ends after 00:00 UTC, and a file named by the next UTC date would make the
  next session's run skip its own snapshot (2026-12-05 shows it: a Friday-evening options file named Saturday).
* `--dates D1,D2,...` (catch-up of missed days; at most MAX_DATES) fetches exactly those days for `finra` and
  `form144` instead of their usual lookback, skipping a day already archived. Both have permanent history.

Fail-soft by design: per-request timeouts, a byte cap and an overall deadline; every error is logged and the CLI exits
0, so the monitor step that runs it (monitor.yml, combined job) can never fail or be held up by it.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

USER_AGENT = os.environ.get("FORWARD_ARCHIVE_USER_AGENT",
                            "alpha-bot-forward-archive/1.0 (non-commercial research; one small fetch per day)")
TIMEOUT_S = 20.0
DEADLINE_S = 90.0             # whole run (the workflow step caps it at 100 s on top)
MAX_BYTES = 20_000_000
MIN_INTERVAL_S = 0.25         # <= 4 requests/s to any host (SEC fair access allows 10/s)

FINRA_URL = "https://cdn.finra.org/equity/regsho/daily/CNMSshvol{ymd}.txt"
FINRA_HEADER = "Date|Symbol|ShortVolume|ShortExemptVolume|TotalVolume|Market"
FINRA_LOOKBACK = 4            # weekdays re-checked per run (catches missed days and FINRA's "Updated" files)
FINRA_MIN_VOLUME = 100_000

SEC_URL = "https://www.sec.gov/Archives/edgar/daily-index/{y}/QTR{q}/form.{ymd}.idx"
SEC_LOOKBACK = 5
_IDX_144 = re.compile(r"^(144(?:/A)?)\s+(.+?)\s+(\d+)\s+(\d{8})\s+(\S+)\s*$")

SSGA_URL = "https://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-{t}.xlsx"
SSGA_TICKERS = ("SPY", "BIL", "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE", "XLU", "XLV", "XLY")
SSGA_KEEP_ROWS = 10

ALPACA_DATA = "https://data.alpaca.markets"
OPTIONS_URL = ALPACA_DATA + "/v1beta1/options/snapshots/{u}"
STOCK_SNAP_URL = ALPACA_DATA + "/v2/stocks/snapshots"
# SPY + liquid index/rates ETFs + the largest optionable US names (fixed list: a forward test needs the same names)
OPTIONS_UNDERLYINGS = ("SPY", "QQQ", "IWM", "TLT", "AAPL", "MSFT", "NVDA", "AMZN", "GOOGL", "META", "TSLA", "AVGO",
                       "JPM", "LLY", "XOM", "UNH", "V", "WMT")
OPTIONS_EXPIRIES = 2          # next N standard monthly expiries
OPTIONS_MIN_DTE = 14
OPTIONS_MONEYNESS = 0.20      # strikes within spot * (1 +- this)
OPTIONS_MAX_PAGES = 4         # per (underlying, expiry) request, 1000 contracts a page
KEY_ENV, SECRET_ENV = "ALPACA_DATA_API_KEY", "ALPACA_DATA_SECRET_KEY"

Getter = Callable[..., bytes | None]   # get(url) or get(url, headers={...}) -> body or None


def _log(msg: str) -> None:
    print(f"forward_archive: {msg}", file=sys.stderr)


class HttpGetter:
    """GET with a generic UA, timeouts, byte cap, polite spacing and a run deadline; None (logged) on any failure.
    404/403 (a file not posted yet, a holiday) are expected and logged quietly."""

    def __init__(self, deadline: float = DEADLINE_S, timeout: float = TIMEOUT_S, opener=None) -> None:
        self.t0, self.deadline, self.timeout = time.monotonic(), deadline, timeout
        self.opener = opener or urllib.request.urlopen
        self._last = 0.0

    def expired(self) -> bool:
        return time.monotonic() - self.t0 > self.deadline

    def __call__(self, url: str, headers: dict[str, str] | None = None) -> bytes | None:
        """`headers` (the Alpaca key pair) are sent but never logged: logs name only the URL, which holds no key."""
        if self.expired():
            _log(f"deadline reached; skipped {url}")
            return None
        wait = MIN_INTERVAL_S - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
        try:
            with self.opener(req, timeout=self.timeout) as r:
                data = r.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise ValueError(f"over {MAX_BYTES} bytes")
            return data
        except urllib.error.HTTPError as e:
            _log(f"{url}: HTTP {e.code}" + (" (not posted)" if e.code in (403, 404) else ""))
        except Exception as e:      # noqa: BLE001  fail-soft: any network/protocol error is "no snapshot"
            _log(f"{url}: {type(e).__name__}: {e}")
        return None


def recent_weekdays(now: datetime, n: int, include_today: bool = True) -> list[date]:
    """The last `n` Monday-Friday dates up to now's UTC date, newest first."""
    d, out = now.date() if include_today else now.date() - timedelta(days=1), []
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d -= timedelta(days=1)
    return out


def _stamp(now: datetime) -> str:
    return now.strftime("%Y-%m-%dT%H:%M:%SZ")


def render(source: str, source_date: str, url: str, now: datetime, columns: list[str], rows: list[list]) -> bytes:
    body = ",".join(columns) + "\n" + "".join(",".join(str(v) for v in r) + "\n" for r in rows)
    sha = hashlib.sha256(body.encode()).hexdigest()
    head = (f"# source={source} source_date={source_date} fetched_utc={_stamp(now)} url={url} sha256={sha} "
            f"rows={len(rows)}\n")
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0, compresslevel=9) as gz:   # mtime=0: reproducible bytes
        gz.write((head + body).encode())
    return buf.getvalue()


def header_sha(path: Path) -> str | None:
    try:
        with gzip.open(path, "rt") as f:
            m = re.search(r"sha256=([0-9a-f]{64})", f.readline())
        return m.group(1) if m else None
    except Exception:               # noqa: BLE001
        return None


def _write_new(path: Path, data: bytes) -> Path | None:
    if path.exists():
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)
    _log(f"wrote {path} ({len(data) / 1024:.0f} KB)")
    return path


# --- FINRA daily short-sale volume ------------------------------------------------------------------------------

def parse_finra(text: str, day: date | None = None, min_volume: float = FINRA_MIN_VOLUME) -> list[list] | None:
    """Rows [symbol, short, short_exempt, total, market] (volumes rounded to whole shares), or None if the file
    isn't a CNMS file (or is for another date). The trailer (a bare record count) and short lines are skipped."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines or lines[0] != FINRA_HEADER:
        return None
    out = []
    for ln in lines[1:]:
        p = ln.split("|")
        if len(p) < 6:
            continue
        if day is not None and p[0] != day.strftime("%Y%m%d"):
            return None
        try:
            short, exempt, total = (round(float(v)) for v in p[2:5])
        except ValueError:
            continue
        if total >= min_volume and p[1]:
            out.append([p[1], short, exempt, total, p[5].replace(",", " ")])
    out.sort(key=lambda r: r[0])
    return out


def archive_finra(out_dir: Path, get: Getter, now: datetime, lookback: int = FINRA_LOOKBACK,
                  days: list[date] | None = None) -> list[Path]:
    """The last `lookback` weekdays (a newer revision is kept beside the first copy), or exactly `days` (catch-up:
    a day already archived is skipped, never re-fetched)."""
    written, d_out = [], out_dir / "finra_shvol"
    todo = recent_weekdays(now, lookback) if days is None else \
        [d for d in days if not (d_out / f"{d.isoformat()}.csv.gz").exists()]
    for day in todo:
        url = FINRA_URL.format(ymd=day.strftime("%Y%m%d"))
        raw = get(url)
        if not raw:
            continue
        rows = parse_finra(raw.decode("utf-8", errors="replace"), day)
        if not rows:
            _log(f"{url}: not a CNMS file for {day} (or empty); skipped")
            continue
        data = render("finra_cnms_shvol", day.isoformat(), url, now,
                      ["symbol", "short_volume", "short_exempt_volume", "total_volume", "market"], rows)
        base = d_out / f"{day.isoformat()}.csv.gz"
        new_sha = header_sha_bytes(data)
        known = {header_sha(p) for p in d_out.glob(f"{day.isoformat()}*.csv.gz")}
        if new_sha in known:
            continue
        path = base if not base.exists() else d_out / f"{day.isoformat()}.rev-{now.strftime('%Y%m%dT%H%MZ')}.csv.gz"
        if _write_new(path, data):
            written.append(path)
    return written


def header_sha_bytes(data: bytes) -> str | None:
    m = re.search(rb"sha256=([0-9a-f]{64})", gzip.decompress(data).split(b"\n", 1)[0])
    return m.group(1).decode() if m else None


# --- SEC EDGAR Form 144 daily index -----------------------------------------------------------------------------

def parse_form144(text: str) -> list[list] | None:
    """Rows [form, company, cik, date_filed, file] for Form 144 / 144/A lines; None if this isn't a form index."""
    if "Daily Index" not in text[:400] or "Form Type" not in text[:2000]:
        return None
    out = []
    for ln in text.splitlines():
        m = _IDX_144.match(ln)
        if m:
            form, company, cik, filed, file = m.groups()
            out.append([form, '"' + company.strip().replace('"', "'") + '"', cik, filed, file])
    return out


def archive_form144(out_dir: Path, get: Getter, now: datetime, lookback: int = SEC_LOOKBACK,
                    days: list[date] | None = None) -> list[Path]:
    written, d_out = [], out_dir / "form144"
    for day in recent_weekdays(now, lookback, include_today=False) if days is None else days:
        path = d_out / f"{day.isoformat()}.csv.gz"
        if path.exists():
            continue
        url = SEC_URL.format(y=day.year, q=(day.month - 1) // 3 + 1, ymd=day.strftime("%Y%m%d"))
        raw = get(url)
        if not raw:
            continue
        rows = parse_form144(raw.decode("latin-1"))
        if rows is None:
            _log(f"{url}: not an EDGAR form index; skipped")
            continue
        if _write_new(path, render("sec_edgar_form_idx_144", day.isoformat(), url, now,
                                   ["form", "company", "cik", "date_filed", "file"], rows)):
            written.append(path)
    return written


# --- ETF shares outstanding (State Street NAV history) ----------------------------------------------------------

def _as_date(v) -> date | None:
    if isinstance(v, float) and v == v and 20000 < v < 80000:          # an Excel serial date
        return (datetime(1899, 12, 30) + timedelta(days=int(v))).date()
    for fmt in ("%d-%b-%Y", "%m/%d/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(v).strip(), fmt).date()
        except ValueError:
            pass
    return None


def _fmt_num(v) -> str:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return ""
    return "" if f != f else (str(int(f)) if f.is_integer() else format(f, ".15g"))


def parse_ssga(grid: list[list], ticker: str, keep: int = SSGA_KEEP_ROWS) -> list[list] | None:
    """Rows [ticker, date, nav, shares_outstanding, total_net_assets] (newest first) from a NAV-history sheet given
    as a list of rows (the header block included); None if the sheet isn't this fund's NAV history."""
    tick_ok, cols, out = False, None, []
    for row in grid:
        cells = ["" if c is None or (isinstance(c, float) and c != c) else c for c in row]
        first = str(cells[0]).strip() if cells else ""
        if first.lower().startswith("ticker"):
            tick_ok = any(str(c).strip().upper() == ticker.upper() for c in cells[1:])
        elif first.lower() == "date":
            names = [str(c).strip().lower() for c in cells]
            try:
                cols = (names.index("nav"), names.index("shares outstanding"), names.index("total net assets"))
            except ValueError:
                return None
        elif cols and len(out) < keep:
            d = _as_date(cells[0])
            if d is None:
                continue
            vals = [_fmt_num(cells[i]) if i < len(cells) else "" for i in cols]
            if vals[1]:
                out.append([ticker.upper(), d.isoformat(), *vals])
    return out if tick_ok and cols and out else None


def _xlsx_grid(data: bytes) -> list[list]:
    from alpha_bot.data.xlsx import read_xlsx  # pandas-based reader shared with research downloads
    sheets = read_xlsx(data)
    df = next(iter(sheets.values()))
    return [list(df.columns)] + df.values.tolist()


def archive_etf(out_dir: Path, get: Getter, now: datetime, tickers=SSGA_TICKERS, day: date | None = None
                ) -> list[Path]:
    path = out_dir / "etf_shares" / f"{(day or now.date()).isoformat()}.csv.gz"
    if path.exists():
        return []
    rows: list[list] = []
    for t in tickers:
        url = SSGA_URL.format(t=t.lower())
        raw = get(url)
        if not raw:
            continue
        try:
            got = parse_ssga(_xlsx_grid(raw), t)
        except Exception as e:      # noqa: BLE001  a changed/HTML page is "no row today", never an error
            _log(f"{url}: unreadable ({type(e).__name__}: {e})")
            got = None
        if got:
            rows.extend(got)
        else:
            _log(f"{url}: no NAV-history rows for {t}")
    if not rows:
        return []
    src_date = max(r[1] for r in rows)
    data = render("ssga_navhist", src_date, SSGA_URL.format(t="<ticker>"), now,
                  ["ticker", "date", "nav", "shares_outstanding", "total_net_assets"], rows)
    return [path] if _write_new(path, data) else []


# --- Alpaca indicative options snapshots (G10) ------------------------------------------------------------------

_OCC = re.compile(r"^([A-Z.]{1,6})(\d{6})([CP])(\d{8})$")
OPTIONS_COLUMNS = ["underlying", "spot", "contract", "expiration", "type", "strike", "bid", "ask", "bid_size",
                   "ask_size",
                   "quote_t", "last", "last_t", "day_volume", "iv", "delta", "gamma", "theta", "vega", "rho"]


def monthly_expiries(today: date, n: int = OPTIONS_EXPIRIES, min_dte: int = OPTIONS_MIN_DTE) -> list[date]:
    """The next `n` standard monthly expiries (3rd Friday) at least `min_dte` days out. A holiday Friday moves the
    listed expiry to Thursday; the fetch asks for Thursday-Friday and keeps the latest date it gets back."""
    out, y, m = [], today.year, today.month
    while len(out) < n:
        first = date(y, m, 1)
        third_fri = first + timedelta(days=(4 - first.weekday()) % 7 + 14)
        if (third_fri - today).days >= min_dte:
            out.append(third_fri)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def alpaca_keys(env=None) -> dict[str, str] | None:
    env = os.environ if env is None else env
    k, s = (env.get(KEY_ENV) or "").strip(), (env.get(SECRET_ENV) or "").strip()
    return {"APCA-API-KEY-ID": k, "APCA-API-SECRET-KEY": s} if k and s else None


def _num(v) -> str:
    return "" if v is None else _fmt_num(v)


def _ts(v) -> str:
    """An RFC-3339 stamp cut to whole seconds UTC (Alpaca sends nanoseconds; seconds keep the file small)."""
    m = re.match(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", str(v or ""))
    return m.group(1) + "Z" if m else ""


def parse_spots(raw: bytes | None) -> dict[str, float]:
    """{symbol: price} from /v2/stocks/snapshots: the day's IEX close, else the last IEX trade; bad rows dropped."""
    try:
        js = json.loads(raw or b"{}")
    except ValueError:
        return {}
    out = {}
    for sym, snap in (js.items() if isinstance(js, dict) else []):
        if not isinstance(snap, dict):
            continue
        for key, field in (("dailyBar", "c"), ("latestTrade", "p")):
            try:
                p = float((snap.get(key) or {}).get(field))
            except (TypeError, ValueError):
                continue
            if p > 0 and p == p:
                out[sym] = p
                break
    return out


def parse_option_snapshots(raw: bytes, underlying: str, spot: float | None) -> tuple[list[list], str | None] | None:
    """(rows in OPTIONS_COLUMNS order, next_page_token) from one snapshots page; None if it isn't one."""
    try:
        js = json.loads(raw)
        snaps = js["snapshots"]
        assert isinstance(snaps, dict)
    except (ValueError, KeyError, TypeError, AssertionError):
        return None
    rows = []
    for sym, s in snaps.items():
        m = _OCC.match(sym)
        if not m or not isinstance(s, dict):
            continue
        _root, ymd, cp, strike = m.groups()
        q, t, g, bar = (s.get(k) or {} for k in ("latestQuote", "latestTrade", "greeks", "dailyBar"))
        rows.append([underlying, _num(spot), sym, f"20{ymd[:2]}-{ymd[2:4]}-{ymd[4:]}", "call" if cp == "C" else "put",
                     _fmt_num(int(strike) / 1000), _num(q.get("bp")), _num(q.get("ap")), _num(q.get("bs")),
                     _num(q.get("as")), _ts(q.get("t")), _num(t.get("p")), _ts(t.get("t")), _num(bar.get("v")),
                     _num(s.get("impliedVolatility")),
                     *(_num(g.get(k)) for k in ("delta", "gamma", "theta", "vega", "rho"))])
    nxt = js.get("next_page_token") if isinstance(js, dict) else None
    return rows, (nxt or None)


def archive_options(out_dir: Path, get: Getter, now: datetime, underlyings=OPTIONS_UNDERLYINGS,
                    env=None, day: date | None = None) -> list[Path]:
    day = day or now.date()
    path = out_dir / "options" / f"{day.isoformat()}.csv.gz"
    if path.exists():
        return []
    keys = alpaca_keys(env)
    if keys is None:
        _log(f"options: {KEY_ENV} / {SECRET_ENV} not set; skipped")
        return []
    spots = parse_spots(get(STOCK_SNAP_URL + "?" + urllib.parse.urlencode(
        {"symbols": ",".join(underlyings), "feed": "iex"}), headers=keys))
    rows: list[list] = []
    for u in underlyings:
        spot = spots.get(u)
        for exp in monthly_expiries(day):
            q = {"feed": "indicative", "limit": 1000, "expiration_date_gte": (exp - timedelta(days=1)).isoformat(),
                 "expiration_date_lte": exp.isoformat()}
            if spot:
                q |= {"strike_price_gte": _fmt_num(round(spot * (1 - OPTIONS_MONEYNESS), 2)),
                      "strike_price_lte": _fmt_num(round(spot * (1 + OPTIONS_MONEYNESS), 2))}
            got: list[list] = []
            for _page in range(OPTIONS_MAX_PAGES):
                raw = get(OPTIONS_URL.format(u=u) + "?" + urllib.parse.urlencode(q), headers=keys)
                parsed = parse_option_snapshots(raw, u, spot) if raw else None
                if parsed is None:
                    break
                page_rows, token = parsed
                got.extend(page_rows)
                if not token:
                    break
                q["page_token"] = token
            if got:                  # Thursday dailies (SPY/QQQ) dropped: keep the listed monthly date only
                last = max(r[3] for r in got)
                rows.extend(r for r in got if r[3] == last)
            else:
                _log(f"options: no {u} contracts for {exp}")
    if not rows:
        return []
    rows.sort(key=lambda r: (r[0], r[3], r[4], float(r[5])))
    data = render("alpaca_options_indicative", day.isoformat(), OPTIONS_URL.format(u="<underlying>"), now,
                  OPTIONS_COLUMNS, rows)
    return [path] if _write_new(path, data) else []


SOURCES = {"finra": archive_finra, "form144": archive_form144, "etf": archive_etf, "options": archive_options}
DEFAULT_SOURCES = ("finra", "form144", "etf")   # keyless; `options` needs the data key (its own monitor step)
DAY_SOURCES = ("etf", "options")      # named by `day` when given (`--day`)
DATED_SOURCES = ("finra", "form144")  # fetch exactly `dates` when given (`--dates`)
MAX_DATES = 20                        # `--dates` beyond this are dropped (a catch-up is bounded per run)


def run(out_dir: Path | str, sources=DEFAULT_SOURCES, get: Getter | None = None,
        now: datetime | None = None, day: date | None = None, dates: list[date] | None = None
        ) -> dict[str, list[Path]]:
    """Run each source in turn; one source's failure never stops the next. `day`: the date the `etf` / `options`
    snapshots are named by (default: now's UTC date); `dates`: the exact days `finra` / `form144` fetch."""
    out_dir, now = Path(out_dir), now or datetime.now(UTC)
    get = get or HttpGetter()
    done: dict[str, list[Path]] = {}
    for name in sources:
        kw: dict = {}
        if day is not None and name in DAY_SOURCES:
            kw["day"] = day
        if dates is not None and name in DATED_SOURCES:
            kw["days"] = sorted(dates)[:MAX_DATES]
        try:
            done[name] = SOURCES[name](out_dir, get, now, **kw)
        except Exception as e:      # noqa: BLE001
            _log(f"{name} failed ({type(e).__name__}: {e})")
            done[name] = []
    print("forward_archive: " + ", ".join(f"{k} {len(v)} file(s)" for k, v in done.items()))
    return done


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m alpha_bot.data.forward_archive", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("run", help="fetch the sources and write new snapshots under --out")
    a.add_argument("--out", required=True, help="archive root (paper-reports: data/forward)")
    a.add_argument("--sources", default=",".join(DEFAULT_SOURCES), help=f"comma list from {sorted(SOURCES)}")
    a.add_argument("--day", default=None, help="YYYY-MM-DD the etf/options snapshots are named by (default: UTC today)")
    a.add_argument("--dates", default=None, help=f"comma list of YYYY-MM-DD for finra/form144 (catch-up; "
                                                 f"at most {MAX_DATES}), instead of their lookback")
    args = ap.parse_args(argv)
    try:
        names = [s for s in (x.strip() for x in args.sources.split(",")) if s in SOURCES]
        day = date.fromisoformat(args.day) if args.day else None
        dates = None
        if args.dates is not None:
            dates = []
            for x in (v.strip() for v in args.dates.split(",")):
                try:
                    dates.append(date.fromisoformat(x))
                except ValueError:
                    _log(f"--dates: {x!r} is not a date; ignored")
        run(args.out, names, day=day, dates=dates)
    except Exception as e:          # noqa: BLE001  never fail the caller (the monitor)
        _log(f"run failed ({type(e).__name__}: {e})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
