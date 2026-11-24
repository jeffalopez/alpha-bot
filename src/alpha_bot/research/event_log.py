"""FWD-EVENTS forward event log: top-100 one-day dips and large US IPOs, simulated only (no orders, no money).

Pre-registration: `research/prereg/fwd_events_2026-11.md` (frozen 2026-11-24, before any event was recorded).

    python -m alpha_bot.research.event_log run --out <paper-reports>/data/forward/events
    python scripts/fwd_events_readout.py --root <paper-reports>/data/forward/events

`run` (once a day after the close, monitor.yml combined job, slot4's data-only key pair in its own step):

1. EDGAR daily form index (`form.<YYYYMMDD>.idx`, keyless, the last 5 weekdays not yet saved): 8-K rows of the
   universe CIKs and every 424B4 row -> `edgar_idx/<index date>.csv.gz` (point in time, fetch-stamped).
2. Alpaca SIP daily bars (`adjustment=all`, last 7 sessions, one multi-symbol request) for SPY, every top-100 universe
   ticker and the open event tickers -> `bars/<fetch stamp>.csv.gz` (symbol, date, open, close, prev_close, volume;
   prev_close from the same fetch, so a session's return never mixes adjustment bases).
3. D (dips): a universe ticker (newest `research/universe/top100_us_<asof>.csv` with asof <= the session) whose close
   is >= 8% below its prior close -> one row in `dip_events.csv`. Only that session's bar is read.
4. IPOs: each new 424B4 (first 3 MB of the submission text) is parsed for the IPO filter, ticker, exchange, shares
   outstanding after the offering, lockup days and prospectus date; Alpaca bars give the first trade date and the
   first-day close -> one row in `ipo_events.csv` (qualified or the reason not). Waiting for bars -> `ipo_pending.json`.
5. Simulated fills (`fills.csv`, append-only): D buys at the next open and sells at session 60's close; Q buys at the
   close 2 sessions before the quiet-period end and sells 5 sessions later. L and X are measurement windows (readout).

Fail-soft like `data/forward_archive.py` (whose HTTP getter, renderer and key reader it reuses): timeouts, a run
deadline, every error logged, exit 0 always. Nothing here trades, feeds a strategy or counts as a trial.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import html
import io
import json
import math
import re
import sys
import urllib.parse
import urllib.request
from collections import Counter
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from alpha_bot.data.forward_archive import (
    ALPACA_DATA,
    SEC_URL,
    USER_AGENT,
    HttpGetter,
    _stamp,
    _write_new,
    alpaca_keys,
    recent_weekdays,
    render,
)

# --- frozen by the prereg (§2) ----------------------------------------------------------------------------------
COUNT_START = date(2026, 12, 1)       # first decision / first-trade date counted
IPO_FILED_START = date(2026, 11, 25)  # 424B4s filed from here are parsed
DIP_THRESHOLD = -0.08
DIP_HOLD = 60
MCAP_MIN = 1.0e9
QUIET_DAYS, QUIET_BEFORE, QUIET_HOLD = 25, 2, 5
LOCKUP_DEFAULT, LOCKUP_MIN, LOCKUP_MAX, LOCKUP_HALF = 180, 60, 400, 5
NASDAQ_FAST_MCAP = 1.0e11
NEW_LISTING_BEFORE_DAYS, NEW_LISTING_AFTER_DAYS = 5, 10
DOC_BYTES = 3 * 1024 * 1024
ROUND_TRIP = 0.0010

# --- run limits ---------------------------------------------------------------------------------------------------
DEADLINE_S = 45.0              # the workflow step caps the command at 55 s
BAR_LOOKBACK_DAYS = 12         # calendar days fetched (>= 7 sessions)
SETTLED_ET = (16, 20)          # today's bar is kept only once the session's close is final (ET)
SEC_LOOKBACK = 5
IDX_RESCAN_DAYS = 20           # stored index files re-read for unprocessed 424B4s
MAX_DOCS = 10                  # 424B4 documents fetched per run (the rest wait for the next run)
BARS_URL = ALPACA_DATA + "/v2/stocks/bars"
SEC_ARCHIVES = "https://www.sec.gov/Archives/"

_IDX_ROW = re.compile(r"^(8-K|424B4)\s+(.+?)\s+(\d+)\s+(\d{8})\s+(\S+)\s*$")
_UNIV = re.compile(r"^top100_us_(\d{4}-\d{2}-\d{2})\.csv$")

DIP_COLUMNS = ["event_id", "decision_date", "ticker", "cik", "universe_asof", "prev_close", "close", "ret", "overlap",
               "late", "detected_utc"]
IPO_COLUMNS = ["event_id", "file", "cik", "company", "date_filed", "ticker", "exchange", "first_trade", "first_close",
               "shares_after", "mcap", "lockup_days", "lockup_src", "prospectus_date", "qualified", "reason",
               "detected_utc"]
FILL_COLUMNS = ["event_id", "leg", "side", "session", "basis", "price", "recorded_utc"]
BAR_COLUMNS = ["symbol", "date", "open", "close", "prev_close", "volume"]
IDX_COLUMNS = ["form", "company", "cik", "date_filed", "file"]

Getter = Callable[..., bytes | None]


def _log(msg: str) -> None:
    print(f"event_log: {msg}", file=sys.stderr)


# --- small file helpers -------------------------------------------------------------------------------------------

def read_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return list(csv.DictReader(f))


def append_csv(path: Path, columns: list[str], rows: list[dict]) -> None:
    if not rows:
        return
    new = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerows(rows)


def _strip_header(path: Path) -> list[dict]:
    text = gzip.decompress(path.read_bytes()).decode()
    body = "\n".join(ln for ln in text.splitlines() if not ln.startswith("#"))
    return list(csv.DictReader(io.StringIO(body)))


def _f(v) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if x == x else None


# --- universe -----------------------------------------------------------------------------------------------------

def universe_files(udir: Path) -> list[tuple[date, Path]]:
    out = []
    for p in Path(udir).glob("top100_us_*.csv"):
        m = _UNIV.match(p.name)
        if m:
            out.append((date.fromisoformat(m.group(1)), p))
    return sorted(out)


def load_universe(path: Path) -> list[dict]:
    with path.open(newline="") as f:
        return list(csv.DictReader(ln for ln in f if not ln.startswith("#")))


def universe_for(files: list[tuple[date, Path]], d: date) -> tuple[date, list[dict]] | None:
    """The newest universe snapshot with asof <= d (point in time); None before the first one."""
    usable = [(a, p) for a, p in files if a <= d]
    if not usable:
        return None
    asof, p = usable[-1]
    return asof, load_universe(p)


# --- Alpaca bars --------------------------------------------------------------------------------------------------

def parse_bars(raw: bytes | None) -> tuple[dict[str, list[dict]], str | None] | None:
    """({symbol: [{date, open, close, volume}]}, next_page_token) from one /v2/stocks/bars page; None if not one."""
    try:
        js = json.loads(raw or b"")
        bars = js["bars"]
        assert isinstance(bars, dict)
    except (ValueError, KeyError, TypeError, AssertionError):
        return None
    out: dict[str, list[dict]] = {}
    for sym, rows in bars.items():
        for b in rows or []:
            o, c = _f(b.get("o")), _f(b.get("c"))
            d = str(b.get("t", ""))[:10]
            if o and c and o > 0 and c > 0 and re.match(r"^\d{4}-\d\d-\d\d$", d):
                out.setdefault(sym, []).append({"date": d, "open": o, "close": c, "volume": _f(b.get("v")) or 0})
    return out, (js.get("next_page_token") or None)


def fetch_bars(get: Getter, keys: dict, symbols: list[str], start: date, now: datetime,
               max_pages: int = 5) -> dict[str, list[dict]]:
    """Daily SIP bars (total-return adjusted) from `start` to now - 20 min (the free plan's SIP delay)."""
    end = (now - timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
    q = {"symbols": ",".join(sorted(set(symbols))), "timeframe": "1Day", "start": start.isoformat(), "end": end,
         "adjustment": "all", "feed": "sip", "limit": 10000}
    got: dict[str, list[dict]] = {}
    for _ in range(max_pages):
        parsed = parse_bars(get(BARS_URL + "?" + urllib.parse.urlencode(q), headers=keys))
        if parsed is None:
            break
        page, token = parsed
        for s, rows in page.items():
            got.setdefault(s, []).extend(rows)
        if not token:
            break
        q["page_token"] = token
    return got


def settled(bars: dict[str, list[dict]], now: datetime) -> dict[str, list[dict]]:
    """Drop today's still-forming bar when the run is before 16:20 ET (a late/manual run never archives a partial
    session as its first, kept copy)."""
    et = now.astimezone(ZoneInfo("America/New_York"))
    if (et.hour, et.minute) >= SETTLED_ET:
        return bars
    today = et.date().isoformat()
    return {s: [b for b in rows if b["date"] < today] for s, rows in bars.items()}


def bar_rows(bars: dict[str, list[dict]]) -> list[list]:
    """BAR_COLUMNS rows; prev_close is the previous bar of the same fetch (blank for the first)."""
    rows = []
    for sym in sorted(bars):
        seq = sorted({b["date"]: b for b in bars[sym]}.values(), key=lambda b: b["date"])
        for i, b in enumerate(seq):
            prev = seq[i - 1]["close"] if i else ""
            rows.append([sym, b["date"], repr(b["open"]), repr(b["close"]), repr(prev) if prev != "" else "",
                         str(int(b["volume"]))])
    return rows


class BarStore:
    """All archived bars: (symbol, date) -> {open, close, prev_close} from the FIRST fetch that holds it (a later fetch
    is used only when the first lacked prev_close). Sessions = dates with an SPY bar."""

    def __init__(self) -> None:
        self.px: dict[tuple[str, str], dict] = {}

    @classmethod
    def load(cls, out: Path, extra: list[list] | None = None) -> BarStore:
        st = cls()
        for p in sorted((out / "bars").glob("*.csv.gz")):
            for r in _strip_header(p):
                st.add(r["symbol"], r["date"], r["open"], r["close"], r["prev_close"])
        for r in extra or []:
            st.add(*r[:5])
        return st

    def add(self, sym, d, o, c, prev) -> None:
        key, rec = (sym, d), {"open": _f(o), "close": _f(c), "prev_close": _f(prev)}
        old = self.px.get(key)
        if old is None or (old["prev_close"] is None and rec["prev_close"] is not None):
            self.px[key] = rec

    def sessions(self) -> list[str]:
        return sorted(d for (s, d) in self.px if s == "SPY")

    def get(self, sym: str, d: str) -> dict | None:
        return self.px.get((sym, d))


# --- EDGAR daily form index ---------------------------------------------------------------------------------------

def parse_form_index(text: str, ciks: set[str] | None = None) -> list[list] | None:
    """IDX_COLUMNS rows: every 424B4, and 8-Ks of `ciks` (all 8-Ks if None); None if this isn't a form index."""
    if "Form Type" not in text[:3000]:
        return None
    out = []
    for ln in text.splitlines():
        m = _IDX_ROW.match(ln)
        if not m:
            continue
        form, company, cik, filed, file = m.groups()
        if form == "8-K" and ciks is not None and cik.lstrip("0") not in ciks:
            continue
        out.append([form, '"' + company.strip().replace('"', "'") + '"', cik.lstrip("0"),
                    f"{filed[:4]}-{filed[4:6]}-{filed[6:]}", file])
    return out


def archive_index(out: Path, get: Getter, now: datetime, ciks: set[str]) -> list[Path]:
    written = []
    for day in recent_weekdays(now, SEC_LOOKBACK, include_today=False):
        path = out / "edgar_idx" / f"{day.isoformat()}.csv.gz"
        if path.exists():
            continue
        url = SEC_URL.format(y=day.year, q=(day.month - 1) // 3 + 1, ymd=day.strftime("%Y%m%d"))
        raw = get(url)
        rows = parse_form_index(raw.decode("latin-1"), ciks) if raw else None
        if rows is None:
            continue
        if _write_new(path, render("sec_edgar_form_idx_8k_424b4", day.isoformat(), url, now, IDX_COLUMNS, rows)):
            written.append(path)
    return written


def load_index(out: Path, since: date | None = None) -> list[dict]:
    rows = []
    for p in sorted((out / "edgar_idx").glob("*.csv.gz")):
        try:
            d = date.fromisoformat(p.name[:10])
        except ValueError:
            continue
        if since is None or d >= since:
            rows.extend(_strip_header(p))
    return rows


# --- 424B4 parsing ------------------------------------------------------------------------------------------------

_TAG = re.compile(r"<[^>]{0,2000}>", re.S)
_WS = re.compile(r"\s+")
_SYMBOL = re.compile(r"(?i:under\s+the\s+(?:ticker\s+|trading\s+)?symbols?)\s*[\"“'‘]\s*([A-Z][A-Z.]{0,5})\s*[\"”'’]")
_SHARES = re.compile(
    r"(?i:(?:(class\s+([a-z](?:-\d)?)\s+)?(?:common\s+stock|ordinary\s+shares|common\s+shares))\s+"
    r"(?:to\s+be\s+|will\s+be\s+)?outstanding\s+(?:immediately\s+)?"
    r"(?:after|following|upon\s+(?:the\s+)?(?:completion|closing)\s+of)\s+(?:this|the)\s+offering)[^0-9]{0,120}?"
    r"(\d[\d,]*)\s*(?i:shares?)\b")
_LOCKUP = re.compile(r"(?i)(\d{2,3})\s*(?:calendar\s+)?days\s+(?:after|following)\s+the\s+date\s+of\s+"
                     r"(?:this|the\s+final)\s+prospectus")
_PDATE = re.compile(r"(?i:the\s+date\s+of\s+this\s+prospectus\s+is)\s+([A-Z][a-z]+\s+\d{1,2},\s*\d{4})")
_PDATE2 = re.compile(r"(?<![Pp]reliminary )(?i:prospectus\s+dated)\s+([A-Z][a-z]+\s+\d{1,2},\s*\d{4})")


def html_text(raw: bytes) -> str:
    t = raw.decode("utf-8", errors="replace")
    return _WS.sub(" ", html.unescape(_TAG.sub(" ", t)))


def _exchange(text: str, near: int | None) -> str | None:
    win = text[max(0, near - 400): near + 400] if near is not None else text
    for pat, name in ((r"NYSE American", "NYSE American"), (r"(?i)nasdaq", "NASDAQ"),
                      (r"New York Stock Exchange|NYSE", "NYSE"), (r"(?i)cboe", "CBOE")):
        if re.search(pat, win):
            return name
    return None if near is None else _exchange(text, None)


def parse_prospectus(text: str, company: str = "") -> dict:
    """The frozen 424B4 filter and fields (prereg §2.3). `reason` is '' for an IPO that passes the text filter."""
    low = text.lower()
    out = {"ticker": "", "exchange": "", "shares_after": "", "lockup_days": LOCKUP_DEFAULT, "lockup_src": "default",
           "prospectus_date": "", "reason": ""}
    if "initial public offering" not in low:
        out["reason"] = "not_ipo"
        return out
    if "blank check" in low or "acquisition" in company.lower():
        out["reason"] = "spac"
        return out
    if "american depositary" in low:
        out["reason"] = "ads"
        return out
    if "units, each consisting" in low:
        out["reason"] = "units"
        return out
    m = _SYMBOL.search(text)
    ex = _exchange(text, m.start() if m else None) if m else None
    if not m or not ex:
        out["reason"] = "no_symbol"
        return out
    out["ticker"], out["exchange"] = m.group(1).rstrip("."), ex
    by_class: dict[str, int] = {}                 # the first figure per share class (unlabelled = "")
    for sm in _SHARES.finditer(text):
        by_class.setdefault((sm.group(2) or "").upper(), int(sm.group(3).replace(",", "") or 0))
    if any(by_class):                              # labelled classes present: an unlabelled figure would double count
        by_class.pop("", None)
    total = sum(by_class.values())
    if total >= 100_000:
        out["shares_after"] = str(total)
    lock = [int(x) for x in _LOCKUP.findall(text) if LOCKUP_MIN <= int(x) <= LOCKUP_MAX]
    if lock:
        cnt = Counter(lock)
        top = max(cnt.values())
        out["lockup_days"], out["lockup_src"] = max(k for k, v in cnt.items() if v == top), "prospectus"
    pd_ = _PDATE.search(text) or _PDATE2.search(text)
    if pd_:
        try:
            txt = re.sub(r",\s*", ", ", pd_.group(1))
            out["prospectus_date"] = datetime.strptime(txt, "%B %d, %Y").date().isoformat()
        except ValueError:
            pass
    return out


def fetch_head(getter: HttpGetter, url: str, nbytes: int = DOC_BYTES) -> bytes | None:
    """The first `nbytes` of a document (Range request + capped read; the rest is never downloaded)."""
    if getter.expired():
        return None
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Range": f"bytes=0-{nbytes - 1}"})
    try:
        with getter.opener(req, timeout=getter.timeout) as r:
            return r.read(nbytes)
    except Exception as e:      # noqa: BLE001
        _log(f"{url}: {type(e).__name__}: {e}")
        return None


# --- D: dips ------------------------------------------------------------------------------------------------------

def detect_dips(store: BarStore, new_rows: list[list], ufiles: list[tuple[date, Path]], known: list[dict],
                now: datetime, start: date = COUNT_START) -> list[dict]:
    """Dip events in this fetch's sessions. A decision on session D reads only bars dated D (close and the same
    fetch's prior close): no later price is used. Overlap / late flags per the prereg (§2.2)."""
    sessions = store.sessions()
    seen = {(r["ticker"], r["decision_date"]) for r in known}
    counted = sorted(((r["ticker"], r["decision_date"]) for r in known if r.get("overlap") == "0"),
                     key=lambda x: x[1])
    found = []
    for sym, d, _o, c, prev, *_ in sorted(new_rows, key=lambda r: (r[1], r[0])):
        if not prev or sym == "SPY" or (sym, d) in seen:
            continue
        dd = date.fromisoformat(d)
        if dd < start:
            continue
        uni = universe_for(ufiles, dd)
        if uni is None:
            continue
        asof, members = uni
        row = next((m for m in members if m["ticker"] == sym), None)
        if row is None:
            continue
        ret = float(c) / float(prev) - 1
        if not ret <= DIP_THRESHOLD:
            continue
        overlap = 0
        for t, d0 in counted:
            if t == sym and d0 < d:
                k = sum(1 for s in sessions if d0 < s <= d)
                if k < DIP_HOLD:
                    overlap = 1
        late = int(any(s > d for s in sessions))
        ev = {"event_id": f"D-{d}-{sym}", "decision_date": d, "ticker": sym, "cik": row.get("cik", ""),
              "universe_asof": asof.isoformat(), "prev_close": prev, "close": c, "ret": f"{ret:.6f}",
              "overlap": str(overlap), "late": str(late), "detected_utc": _stamp(now)}
        found.append(ev)
        seen.add((sym, d))
        if not overlap:
            counted.append((sym, d))
    return found


# --- legs (shared by the recorder's fills and the readout) --------------------------------------------------------

def _first_on_or_after(sessions: list[str], d: str) -> int | None:
    return next((i for i, s in enumerate(sessions) if s >= d), None)


def dip_leg(sessions: list[str], decision: str) -> tuple[int, int] | None:
    """(entry index, exit index) in `sessions`: next session's open -> session 60's close (exit may be beyond)."""
    i = next((k for k, s in enumerate(sessions) if s > decision), None)
    return None if i is None else (i, i + DIP_HOLD - 1)


def quiet_leg(sessions: list[str], first_trade: str) -> tuple[int, int] | None:
    t25 = (date.fromisoformat(first_trade) + timedelta(days=QUIET_DAYS)).isoformat()
    s = _first_on_or_after(sessions, t25)
    return None if s is None else (s - QUIET_BEFORE, s - QUIET_BEFORE + QUIET_HOLD)


def lockup_day0(ipo: dict) -> str:
    anchor = ipo.get("prospectus_date") or (date.fromisoformat(ipo["first_trade"]) - timedelta(days=1)).isoformat()
    return (date.fromisoformat(anchor) + timedelta(days=int(ipo.get("lockup_days") or LOCKUP_DEFAULT))).isoformat()


def resolve_fills(store: BarStore, dips: list[dict], ipos: list[dict], known: list[dict], now: datetime) -> list[dict]:
    """New simulated fills whose session is archived: D buy (next open) / sell (session 60 close, or the last close
    if the bars ended), Q buy (close of S-2) / sell (close 5 sessions later)."""
    sessions = store.sessions()
    have = {(r["event_id"], r["leg"], r["side"]) for r in known}
    out = []

    def add(eid, leg, side, idx, basis, sym):
        if (eid, leg, side) in have or idx is None or idx < 0 or idx >= len(sessions):
            return
        s = sessions[idx]
        bar = store.get(sym, s)
        if bar is None and basis == "close":            # bars ended (merger / delisting): the last archived close
            prior = [sessions[k] for k in range(idx, -1, -1) if store.get(sym, sessions[k])]
            bar, s = (store.get(sym, prior[0]), prior[0] + "(last)") if prior else (None, s)
        if bar is None or bar.get(basis) is None:
            return
        out.append({"event_id": eid, "leg": leg, "side": side, "session": s, "basis": basis,
                    "price": repr(bar[basis]), "recorded_utc": _stamp(now)})
        have.add((eid, leg, side))

    for ev in dips:
        leg = dip_leg(sessions, ev["decision_date"])
        if leg:
            add(ev["event_id"], "D", "buy", leg[0], "open", ev["ticker"])
            add(ev["event_id"], "D", "sell", leg[1], "close", ev["ticker"])
    for ipo in ipos:
        if ipo.get("qualified") != "1":
            continue
        leg = quiet_leg(sessions, ipo["first_trade"])
        if leg:
            add(ipo["event_id"], "Q", "buy", leg[0], "close", ipo["ticker"])
            add(ipo["event_id"], "Q", "sell", leg[1], "close", ipo["ticker"])
    return out


# --- IPOs ---------------------------------------------------------------------------------------------------------

def _accession(file: str) -> str:
    return Path(file).name.removesuffix(".txt")


def ipo_from_bars(info: dict, bars: list[dict], today: date) -> dict | None:
    """Finish an IPO row from the ticker's bars; None = wait (no bars yet, filed <= 10 days ago)."""
    filed = date.fromisoformat(info["date_filed"])
    seq = sorted(bars, key=lambda b: b["date"])
    row = dict(info)
    if not seq:
        if (today - filed).days <= NEW_LISTING_AFTER_DAYS:
            return None
        row["reason"] = "no_bars"
        return row
    first = date.fromisoformat(seq[0]["date"])
    if first < filed - timedelta(days=NEW_LISTING_BEFORE_DAYS):
        row["reason"] = "not_new_listing"
        return row
    if first > filed + timedelta(days=NEW_LISTING_AFTER_DAYS):
        row["reason"] = "late_listing"
        return row
    row["first_trade"], row["first_close"] = first.isoformat(), repr(seq[0]["close"])
    if first < COUNT_START:
        row["reason"] = "before_window"
        return row
    if not row.get("shares_after"):
        row["reason"] = "shares_unparsed"
        return row
    mcap = int(row["shares_after"]) * seq[0]["close"]
    row["mcap"] = f"{mcap:.0f}"
    row["qualified"] = "1" if mcap >= MCAP_MIN else "0"
    row["reason"] = "" if mcap >= MCAP_MIN else "below_size"
    return row


def process_ipos(out: Path, get: Getter, doc_get: Callable[[str], bytes | None], keys: dict | None,
                 now: datetime, known: list[dict]) -> tuple[list[dict], list[list]]:
    """New ipo_events rows and the bars fetched for them (archived with the day's bars)."""
    pend_path = out / "ipo_pending.json"
    try:
        pending = json.loads(pend_path.read_text()) if pend_path.exists() else {}
    except ValueError:
        pending = {}
    done = {r["file"] for r in known}
    today = now.date()
    rows, bar_out, docs = [], [], 0
    cands = [r for r in load_index(out, today - timedelta(days=IDX_RESCAN_DAYS)) if r["form"] == "424B4"]
    for r in sorted(cands, key=lambda r: (r["date_filed"], r["file"])):
        f = r["file"]
        if f in done or f in pending or date.fromisoformat(r["date_filed"]) < IPO_FILED_START:
            continue
        if docs >= MAX_DOCS:
            break
        docs += 1
        raw = doc_get(SEC_ARCHIVES + f)
        if raw is None:
            continue                                     # retried next run (the index file stays)
        company = r["company"].strip('"')
        p = parse_prospectus(html_text(raw), company)
        info = {"event_id": "I-" + _accession(f), "file": f, "cik": r["cik"], "company": company,
                "date_filed": r["date_filed"], "ticker": p["ticker"], "exchange": p["exchange"],
                "first_trade": "", "first_close": "", "shares_after": p["shares_after"], "mcap": "",
                "lockup_days": str(p["lockup_days"]), "lockup_src": p["lockup_src"],
                "prospectus_date": p["prospectus_date"], "qualified": "0", "reason": p["reason"],
                "detected_utc": _stamp(now)}
        if p["reason"]:
            rows.append(info)
            done.add(f)
        else:
            pending[f] = info
    for f, info in list(pending.items()):
        if keys is None:
            break
        filed = date.fromisoformat(info["date_filed"])
        got = settled(fetch_bars(get, keys, [info["ticker"]], filed - timedelta(days=30), now), now).get(
            info["ticker"], [])
        fin = ipo_from_bars(info, got, today)
        if fin is None:
            continue
        fin["detected_utc"] = _stamp(now)
        rows.append(fin)
        bar_out.extend(bar_rows({info["ticker"]: got}) if got else [])
        del pending[f]
    pend_path.parent.mkdir(parents=True, exist_ok=True)
    pend_path.write_text(json.dumps(pending, indent=1, sort_keys=True))
    return rows, bar_out


# --- the daily run ------------------------------------------------------------------------------------------------

def watch_symbols(ufiles: list[tuple[date, Path]], dips: list[dict], ipos: list[dict], today: date) -> list[str]:
    syms = {"SPY"}
    for _a, p in ufiles:
        syms |= {m["ticker"] for m in load_universe(p) if m.get("ticker")}
    horizon = (today - timedelta(days=130)).isoformat()            # > 60 sessions
    syms |= {d["ticker"] for d in dips if d["decision_date"] >= horizon}
    lk = (today - timedelta(days=LOCKUP_MAX + 30)).isoformat()     # until past the longest lockup window
    syms |= {i["ticker"] for i in ipos if i.get("qualified") == "1" and i.get("first_trade", "") >= lk}
    return sorted(s for s in syms if s)


def run(out: Path | str, universe_dir: Path | str = "research/universe", get: Getter | None = None,
        doc_get: Callable[[str], bytes | None] | None = None, now: datetime | None = None, env=None) -> dict:
    out, now = Path(out), now or datetime.now(UTC)
    getter = get or HttpGetter(deadline=DEADLINE_S)
    if doc_get is None:
        doc_get = (lambda url: fetch_head(getter, url)) if isinstance(getter, HttpGetter) else getter
    ufiles = universe_files(Path(universe_dir))
    keys = alpaca_keys(env)
    summary = {"index": 0, "bars": 0, "dips": 0, "ipos": 0, "fills": 0}
    ciks: set[str] = set()
    for _a, p in ufiles:
        ciks |= {str(m.get("cik", "")).lstrip("0") for m in load_universe(p)}

    def step(name, fn):
        try:
            return fn()
        except Exception as e:      # noqa: BLE001  fail-soft per step
            _log(f"{name} failed ({type(e).__name__}: {e})")
            return None

    summary["index"] = len(step("index", lambda: archive_index(out, getter, now, ciks)) or [])
    dips, ipos = read_csv(out / "dip_events.csv"), read_csv(out / "ipo_events.csv")
    new_rows: list[list] = []
    if keys is None:
        _log("ALPACA_DATA_API_KEY / ALPACA_DATA_SECRET_KEY not set: bars, dips and IPO sizing skipped")
    else:
        syms = watch_symbols(ufiles, dips, ipos, now.date())
        bars = step("bars", lambda: fetch_bars(getter, keys, syms,
                                               now.date() - timedelta(days=BAR_LOOKBACK_DAYS), now)) or {}
        new_rows = bar_rows(settled(bars, now))
    got = step("ipos", lambda: process_ipos(out, getter, doc_get, keys, now, ipos)) or ([], [])
    new_ipos, ipo_bars = got
    all_rows = new_rows + ipo_bars
    if all_rows:
        path = out / "bars" / f"{now.strftime('%Y-%m-%dT%H%MZ')}.csv.gz"
        step("bars write", lambda: _write_new(path, render("alpaca_sip_daily_adj_all", now.date().isoformat(),
                                                           BARS_URL, now, BAR_COLUMNS, all_rows)))
        summary["bars"] = len(all_rows)
    store = BarStore.load(out)
    new_dips = step("dips", lambda: detect_dips(store, new_rows, ufiles, dips, now)) or []
    append_csv(out / "dip_events.csv", DIP_COLUMNS, new_dips)
    append_csv(out / "ipo_events.csv", IPO_COLUMNS, new_ipos)
    summary["dips"], summary["ipos"] = len(new_dips), len(new_ipos)
    fills = step("fills", lambda: resolve_fills(store, dips + new_dips, ipos + new_ipos,
                                                read_csv(out / "fills.csv"), now)) or []
    append_csv(out / "fills.csv", FILL_COLUMNS, fills)
    summary["fills"] = len(fills)
    print("event_log: " + ", ".join(f"{k} {v}" for k, v in summary.items()))
    return summary


# --- readout (prereg §4; CLI: scripts/fwd_events_readout.py) ------------------------------------------------------

FIRST_LOOK, FINAL_LOOK = date(2027, 12, 1), date(2028, 11, 30)
CUTOFF = {"look1": "2027-11-30", "final": "2028-11-30"}
MIN_N = {"D": 40, "Q": 30, "L": 25}
DIP_MIN_MONTHS = 6
SIGN = {"D": 1, "Q": 1, "L": -1}            # the claimed sign of each sub-test's mean


def _day_ret(store: BarStore, sym: str, s: str, entry: bool) -> float | None:
    bar = store.get(sym, s)
    if bar is None or bar["close"] is None:
        return None
    base = bar["open"] if entry else bar["prev_close"]
    return None if not base else bar["close"] / base - 1


def window_car(store: BarStore, sym: str, sessions: list[str], idxs: range, entry_idx: int | None = None) -> dict:
    """CAR (sum of stock - SPY daily returns), BHAR and missing-bar count over sessions[idxs]. A missing stock bar
    earns 0 (cash); a missing SPY return is a data gap (the window is not usable until it is filled)."""
    car, gs, gm, miss = 0.0, 1.0, 1.0, 0
    for k in idxs:
        s, entry = sessions[k], k == entry_idx
        rm = _day_ret(store, "SPY", s, entry)
        if rm is None:
            return {"car": None, "bhar": None, "missing": miss, "gap": s}
        rs = _day_ret(store, sym, s, entry)
        if rs is None:
            rs, miss = 0.0, miss + 1
        car += rs - rm
        gs, gm = gs * (1 + rs), gm * (1 + rm)
    return {"car": car, "bhar": gs - gm, "missing": miss, "gap": ""}


def _in(sessions: list[str], lo: int, hi: int, cutoff: str) -> bool:
    return lo >= 0 and hi < len(sessions) and sessions[hi] <= cutoff


def leg_results(store: BarStore, dips: list[dict], ipos: list[dict], index_rows: list[dict], cutoff: str) -> dict:
    """Per-event rows for D (counted), D_overlap, Q, L, X_crsp, X_ndx whose whole window ends <= cutoff."""
    ses = store.sessions()
    out: dict[str, list[dict]] = {k: [] for k in ("D", "D_overlap", "Q", "L", "X_crsp", "X_ndx")}
    filed_8k = {(r["cik"], r["date_filed"]) for r in index_rows if r["form"] == "8-K"}
    idx_days = {r["date_filed"] for r in index_rows}
    for ev in dips:
        if ev["decision_date"] < COUNT_START.isoformat():
            continue
        leg = dip_leg(ses, ev["decision_date"])
        if not leg or not _in(ses, *leg, cutoff) or store.get(ev["ticker"], ses[leg[0]]) is None:
            continue
        w = window_car(store, ev["ticker"], ses, range(leg[0], leg[1] + 1), leg[0])
        if w["car"] is None:
            continue
        d, cik = ev["decision_date"], ev.get("cik", "").lstrip("0")
        news = "1" if (cik, d) in filed_8k else ("0" if d in idx_days else "")
        short = {h: window_car(store, ev["ticker"], ses, range(leg[0], leg[0] + h), leg[0])["car"] for h in (5, 20)}
        row = {"event_id": ev["event_id"], "cluster": ses[leg[0]][:7], "car": w["car"], "net": w["car"] - ROUND_TRIP,
               "bhar": w["bhar"], "missing": w["missing"], "news8k": news, "late": ev.get("late", ""),
               "car5": short[5], "car20": short[20]}
        out["D_overlap" if ev.get("overlap") == "1" else "D"].append(row)
    for ipo in ipos:
        if ipo.get("qualified") != "1" or ipo.get("first_trade", "") < COUNT_START.isoformat():
            continue
        sym = ipo["ticker"]
        q = quiet_leg(ses, ipo["first_trade"])
        if q and _in(ses, q[0] + 1, q[1], cutoff):
            w = window_car(store, sym, ses, range(q[0] + 1, q[1] + 1))
            if w["car"] is not None:
                out["Q"].append({"event_id": ipo["event_id"], "cluster": ses[q[0]][:7], "car": w["car"],
                                 "net": w["car"] - ROUND_TRIP, "bhar": w["bhar"], "missing": w["missing"]})
        d0 = _first_on_or_after(ses, lockup_day0(ipo))
        if d0 is not None and _in(ses, d0 - LOCKUP_HALF, d0 + LOCKUP_HALF, cutoff):
            w = window_car(store, sym, ses, range(d0 - LOCKUP_HALF, d0 + LOCKUP_HALF + 1))
            if w["car"] is not None:
                out["L"].append({"event_id": ipo["event_id"], "cluster": ses[d0][:7], "car": w["car"],
                                 "net": w["car"], "bhar": w["bhar"], "missing": w["missing"],
                                 "lockup_src": ipo.get("lockup_src", "")})
        f = ses.index(ipo["first_trade"]) if ipo["first_trade"] in ses else None
        if f is None:
            continue
        ndx = ipo.get("exchange") == "NASDAQ" and (_f(ipo.get("mcap")) or 0) >= NASDAQ_FAST_MCAP
        for key, h, ok in (("X_crsp", 5, True), ("X_ndx", 15, ndx)):
            if ok and _in(ses, f + 1, f + h, cutoff):
                w = window_car(store, sym, ses, range(f + 1, f + h + 1))
                if w["car"] is not None:
                    out[key].append({"event_id": ipo["event_id"], "cluster": ses[f][:7], "car": w["car"],
                                     "net": w["car"], "bhar": w["bhar"], "missing": w["missing"]})
    return out


def _p_one_sided(t: float, sign: int) -> float:
    return 0.5 * math.erfc(sign * t / math.sqrt(2)) if t == t else float("nan")


def stats(rows: list[dict]) -> dict:
    from alpha_bot.backtest.events import clustered_t
    x = [r["net"] for r in rows]
    if not x:
        return {"n": 0, "mean": float("nan"), "t": float("nan"), "clusters": 0, "median": float("nan"),
                "hit": float("nan")}
    mu, t, g = clustered_t(x, [r["cluster"] for r in rows])
    srt = sorted(x)
    return {"n": len(x), "mean": mu, "t": t, "clusters": g, "median": srt[len(srt) // 2],
            "hit": sum(v > 0 for v in x) / len(x)}


def _enough(key: str, st: dict) -> bool:
    return st["n"] >= MIN_N[key] and (key != "D" or st["clusters"] >= DIP_MIN_MONTHS)


def look1_kill(key: str, st: dict) -> bool:
    return _enough(key, st) and SIGN[key] * st["mean"] <= 0 and SIGN[key] * st["t"] <= -1.0


def verdicts(res_final: dict, res_look1: dict) -> dict[str, str]:
    out, ps = {}, {}
    for key in ("D", "Q", "L"):
        st, s1 = stats(res_final[key]), stats(res_look1[key])
        if look1_kill(key, s1):
            out[key] = "KILLED at look 1"
        elif not _enough(key, st):
            out[key] = "INCONCLUSIVE (too few events)"
        else:
            ok = SIGN[key] * st["mean"] > 0 and SIGN[key] * st["t"] >= 2.0
            out[key] = "PASS (subject to the audit, bar A)" if ok else "FAIL"
            ps[key] = _p_one_sided(st["t"], SIGN[key])
    holm, run_max = {}, 0.0                                   # Holm-adjusted p across D, Q, L (diagnostic only)
    for i, (k, p) in enumerate(sorted(ps.items(), key=lambda kv: kv[1])):
        run_max = max(run_max, min(1.0, (len(ps) - i) * p))
        holm[k] = round(run_max, 4)
    out["holm_p"] = json.dumps(holm)
    return out


def counts(out: Path) -> dict:
    dips, ipos = read_csv(out / "dip_events.csv"), read_csv(out / "ipo_events.csv")
    return {"dip_events": len(dips), "dip_counted": sum(d.get("overlap") == "0" for d in dips),
            "dip_late": sum(d.get("late") == "1" for d in dips), "ipo_rows": len(ipos),
            "ipo_qualified": sum(i.get("qualified") == "1" for i in ipos),
            "ipo_reasons": dict(Counter(i.get("reason") or "qualified" for i in ipos)),
            "sessions_archived": len(BarStore.load(out).sessions()), "fills": len(read_csv(out / "fills.csv"))}


def readout(out: Path | str, today: date) -> str:
    """Counts only before 2027-12-01 (no returns); look 1 (KILL only) until 2028-11-30; then the final verdict."""
    out = Path(out)
    lines = [f"# FWD-EVENTS readout {today.isoformat()} (research/prereg/fwd_events_2026-11.md)", "",
             "Counts: " + json.dumps(counts(out), sort_keys=True)]
    if today < FIRST_LOOK:
        lines.append(f"No returns and no verdict before the first look ({FIRST_LOOK}): counts only (prereg §3).")
        return "\n".join(lines) + "\n"
    store = BarStore.load(out)
    dips, ipos, idx = read_csv(out / "dip_events.csv"), read_csv(out / "ipo_events.csv"), load_index(out)
    res1 = leg_results(store, dips, ipos, idx, CUTOFF["look1"])
    final = today >= FINAL_LOOK
    res = leg_results(store, dips, ipos, idx, CUTOFF["final"]) if final else res1
    label = f"FINAL, cut-off {CUTOFF['final']}" if final else f"look 1 (KILL only), cut-off {CUTOFF['look1']}"
    lines += ["", f"Look: {label}", "", "| leg | n | clusters | mean (net) | median | hit | clustered t |",
              "|---|---|---|---|---|---|---|"]
    for key, rows in res.items():
        st = stats(rows)
        lines.append(f"| {key} | {st['n']} | {st['clusters']} | {st['mean']:.4f} | {st['median']:.4f} | "
                     f"{st['hit']:.2f} | {st['t']:.2f} |")
    for flag in ("1", "0"):
        st = stats([r for r in res["D"] if r["news8k"] == flag])
        lines.append(f"D news8k={flag}: n {st['n']}, mean net {st['mean']:.4f}, t {st['t']:.2f}")
    lines.append("")
    if final:
        lines += [f"Verdict {k}: {v}" for k, v in verdicts(res, res1).items()]
    else:
        lines += [f"Look 1 {k}: {'KILL' if look1_kill(k, stats(res1[k])) else 'continue'}" for k in ("D", "Q", "L")]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m alpha_bot.research.event_log", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("run", help="record today's events, bars and simulated fills under --out")
    a.add_argument("--out", required=True, help="paper-reports data/forward/events")
    a.add_argument("--universe-dir", default="research/universe")
    args = ap.parse_args(argv)
    try:
        run(args.out, args.universe_dir)
    except Exception as e:          # noqa: BLE001  never fail the caller (the monitor)
        _log(f"run failed ({type(e).__name__}: {e})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
