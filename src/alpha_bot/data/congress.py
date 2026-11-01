"""House of Representatives stock trades (STOCK Act PTRs) and a point-in-time leadership roster.

Research-only (exploration CG-1, ``research/prereg/explore_congress_leaders.md``). Nothing here
trades. Sources (all free, official, no login):

* **House Clerk financial-disclosure bulk index** ``https://disclosures-clerk.house.gov/public_disc/
  financial-pdfs/<year>FD.zip``: one row per filing (name, state/district, ``FilingType`` "P" = PTR,
  ``FilingDate``, ``DocID``). PTR rows exist from 2015 on (the 2012–2014 zips list none).
* **PTR PDFs** ``.../public_disc/ptr-pdfs/<year>/<DocID>.pdf``. DocIDs starting with "2" are
  electronically filed (text PDFs, parsed here); "8"/"9" are scanned paper filings (images: not
  parsed, counted as a coverage gap).
* **Congressional Directory** (GPO, govinfo ``CDIR-<date>`` packages): "Standing Committees of the
  House" (chairs; the minority column's first name = ranking member) and "Officers and Officials of
  the House" (Speaker, floor leaders, whips). One snapshot per Congress, applied to that Congress.

Usage restriction (5 U.S.C. app. § 105(c), Ethics in Government Act, printed on both chambers'
sites): it is unlawful to obtain or use a report "for any commercial purpose, other than by news and
communications media". This module is for non-commercial research on a paper account; any live use
of the signal needs a legal call by the owner first (ISSUES.md).

Parsing is pure (text in, rows out) so it is unit-tested without the network; ``pypdf`` is imported
lazily (``pdf_text``) and only the build phase needs it.
"""
from __future__ import annotations

import csv
import io
import re
import unicodedata
import zipfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

HOUSE_FD_ZIP = "https://disclosures-clerk.house.gov/public_disc/financial-pdfs/{year}FD.zip"
HOUSE_PTR_PDF = "https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/{year}/{doc_id}.pdf"
GOVINFO_CDIR_HTML = "https://www.govinfo.gov/content/pkg/{pkg}/html/{pkg}-{granule}.htm"
DATA_HOSTS = ("disclosures-clerk.house.gov", "www.govinfo.gov", "api.govinfo.gov")

# Congressional Directory snapshot per Congress (govinfo package ids) and each Congress's span.
CDIR_PACKAGES = {114: "CDIR-2016-02-12", 115: "CDIR-2018-07-27", 116: "CDIR-2020-07-22", 117: "CDIR-2022-10-26"}
CONGRESS_START = {114: "2015-01-03", 115: "2017-01-03", 116: "2019-01-03", 117: "2021-01-03", 118: "2023-01-03"}

STATES = {
    "alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA", "colorado": "CO",
    "connecticut": "CT", "delaware": "DE", "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID",
    "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS", "kentucky": "KY", "louisiana": "LA",
    "maine": "ME", "maryland": "MD", "massachusetts": "MA", "michigan": "MI", "minnesota": "MN",
    "mississippi": "MS", "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
    "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY", "north carolina": "NC",
    "north dakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR", "pennsylvania": "PA",
    "rhode island": "RI", "south carolina": "SC", "south dakota": "SD", "tennessee": "TN", "texas": "TX",
    "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA", "west virginia": "WV",
    "wisconsin": "WI", "wyoming": "WY", "american samoa": "AS", "district of columbia": "DC", "guam": "GU",
    "northern mariana islands": "MP", "puerto rico": "PR", "virgin islands": "VI",
}
SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}


# ===================================================================== bulk index
def read_fd_index(zip_bytes_or_path: bytes | str | Path) -> pd.DataFrame:
    """All rows of one ``<year>FD.zip`` (tab-separated .txt inside), FilingDate parsed."""
    src = io.BytesIO(zip_bytes_or_path) if isinstance(zip_bytes_or_path, bytes) else zip_bytes_or_path
    with zipfile.ZipFile(src) as z:
        name = next(n for n in z.namelist() if n.lower().endswith(".txt"))
        rows = list(csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig"), delimiter="\t"))
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["FilingDate"] = pd.to_datetime(df["FilingDate"], format="%m/%d/%Y", errors="coerce")
    df["efiled"] = df["DocID"].astype(str).str.startswith("2")
    return df


def ptr_index(paths: Iterable[str | Path]) -> pd.DataFrame:
    """PTR rows (FilingType P) of several yearly index zips, with the year of the zip (the PDF folder)."""
    out = []
    for p in paths:
        df = read_fd_index(p)
        if df.empty:
            continue
        df = df[df["FilingType"] == "P"].copy()
        df["zip_year"] = int(re.search(r"(\d{4})FD", str(p)).group(1))
        out.append(df)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


# ===================================================================== PTR text parsing
def pdf_text(path: str | Path) -> str:
    """Text of every page (pypdf, imported lazily; research build only)."""
    import pypdf  # noqa: PLC0415  (optional dependency: pip install pypdf)

    r = pypdf.PdfReader(str(path))
    return "\n".join(page.extract_text() or "" for page in r.pages)


_AMOUNT = r"(\$[\d,]+\s*-\s*\$[\d,]+|OVER\s*\$[\d,]+|SPOUSE/DC\s*OVER\s*\$[\d,]+)"
_DATE = r"(\d{1,2}/\d{1,2}/\d{4})"
TX_RE = re.compile(
    r"\(([A-Z][A-Z0-9.\- ]{0,9})\)\s*(?:\[([A-Z]{2})\])?\s*(P|S\s*\(PARTIAL\)|S|E)\s*" + _DATE + r"\s*" + _DATE
    + r"\s*" + _AMOUNT)


def _amount_bounds(s: str) -> tuple[float, float]:
    nums = [float(x.replace(",", "")) for x in re.findall(r"\$([\d,]+)", s)]
    if len(nums) >= 2:
        return nums[0], nums[1]
    return (nums[0], float("nan")) if nums else (float("nan"), float("nan"))


def parse_ptr_text(text: str) -> list[dict]:
    """Transactions with a ticker in an electronically filed House PTR.

    The PDF text has broken small-caps casing and line breaks inside words, so the text is upper-
    cased and whitespace (incl. line breaks) collapsed to one space before matching ``(TICKER) [TYPE] P|S|S (partial)|E
    <tx date> <notification date> <amount range>``. A row whose following text (up to the next row)
    says ``FILING STATUS: DELETED`` is flagged ``deleted``. Rows without a ticker in parentheses
    (bonds, funds without symbols, private assets) are not returned.
    """
    t = re.sub(r"\s+", " ", text.upper())
    ms = list(TX_RE.finditer(t))
    out = []
    for k, m in enumerate(ms):
        tail = t[m.end(): ms[k + 1].start() if k + 1 < len(ms) else len(t)]
        head = t[ms[k - 1].end() if k else 0: m.start()]
        ticker = m.group(1).replace(" ", "")
        lo, hi = _amount_bounds(m.group(6))
        tx = re.sub(r"\s+", " ", m.group(3))
        name = head[-120:]
        # the asset name follows the owner code (if any) and the previous row's trailing text
        owner = None
        om = re.search(r"(?:^|[\s:)])(SP|JT|DC)\s?(?=[A-Z0-9])", head[-140:])
        if om:
            owner = om.group(1)
        out.append({
            "ticker": ticker, "asset_type": m.group(2) or "", "tx_type": {"S (PARTIAL)": "S_partial"}.get(tx, tx),
            "tx_date": pd.to_datetime(m.group(4), format="%m/%d/%Y", errors="coerce"),
            "notif_date": pd.to_datetime(m.group(5), format="%m/%d/%Y", errors="coerce"),
            "amount_lo": lo, "amount_hi": hi, "owner": owner or "",
            "deleted": "STATUS:DELETED" in re.sub(r"\s", "", tail),
            "is_option": m.group(2) == "OP" or bool(re.search(r"\bOPTIONS?\b|\bCALLS?\b|\bPUTS?\b", name[-60:])),
            "asset_name": name.strip()[-80:],
        })
    return out


ROW_RE = re.compile(r"(?:^|[\s\]\)])(P|S\s*\(PARTIAL\)|S|E)\s*" + _DATE + r"\s*" + _DATE + r"\s*" + _AMOUNT)


def count_tx_rows(text: str) -> int:
    """All transaction rows (type, two dates, amount), with or without a ticker: the coverage denominator."""
    return len(ROW_RE.findall(re.sub(r"\s+", " ", text.upper())))


def is_stock_purchase(row: dict | pd.Series) -> bool:
    """Common-stock purchase (asset type ST or untagged in pre-2019 forms; options/other tags excluded)."""
    return (row["tx_type"] == "P" and not row["deleted"] and not row["is_option"]
            and row["asset_type"] in ("", "ST"))


# ===================================================================== Congressional Directory
@dataclass(frozen=True)
class Leader:
    congress: int
    role: str          # speaker | majority_leader | ... | chair | ranking
    committee: str     # "" for party leadership
    name: str          # as printed, e.g. "K. Michael Conaway"
    state: str         # postal code ("" for party leadership: the directory doesn't print it)


def _strip_html(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", s)
    return s.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")


def _name_state(entry: str) -> tuple[str, str]:
    """'Sanford D. Bishop, Jr., of Georgia.' → ('Sanford D. Bishop, Jr.', 'GA')."""
    e = re.sub(r"\s+", " ", entry).strip().rstrip(".")
    m = re.match(r"(.+?),\s*of\s+(.+)$", e)
    if not m:
        return e, ""
    return m.group(1).strip(), STATES.get(m.group(2).strip().lower(), "")


_CHAIR = r",\s*Chair(?:man|woman|person)?$"
_COL_SPLIT = re.compile(r"\S(?:.*?\S)?(?=\s{2,}|$)")


def _columns(line: str, right_from: int = 28) -> tuple[str, str]:
    """(left, right) text of a two-column roster line; the right column starts at ≥ ``right_from``."""
    left, right = [], []
    for m in _COL_SPLIT.finditer(line.rstrip()):
        (right if m.start() >= right_from else left).append(m.group(0))
    return " ".join(left), " ".join(right)


def parse_cdir_committees(html: str, congress: int) -> list[Leader]:
    """Chair and ranking member of every standing committee in a CDIR 'Standing Committees' page.

    Layout: committee title (centered), address/phone/url lines, ``<Name>, of <State>, Chair``, an
    optional Vice Chair line, then the two-column roster (majority left, minority right). The
    ranking member is the first name of the right column. Subcommittee chairs are skipped (each
    committee's block ends at ``SUBCOMMITTEES`` or ``STAFF``)."""
    lines = _strip_html(html).split("\n")
    out: list[Leader] = []
    state = "await_chair"
    title = ""
    last_center = ""
    i = 0
    while i < len(lines):
        raw = lines[i]
        s = raw.strip()
        if s in ("SUBCOMMITTEES", "STAFF") or s.startswith("[[Page"):
            if s == "STAFF":
                state = "await_chair"
            elif s == "SUBCOMMITTEES" and state != "await_chair":
                state = "skip"
            i += 1
            continue
        if state == "await_chair":
            if re.search(_CHAIR, s) and "Vice Chair" not in s:
                name, st = _name_state(re.sub(_CHAIR, "", s))
                title = last_center
                if name.lower() != "vacant":
                    out.append(Leader(congress, "chair", title, name, st))
                state = "await_roster"
            elif s and raw.startswith(" " * 8) and not re.search(r"\d|phone|http|Building|Capitol|Room|fax", s) \
                    and not s.startswith(("[", "(")):
                last_center = s
        elif state == "await_roster":
            if not s or "Vice Chair" in s or s.startswith("("):
                i += 1
                continue
            _, right = _columns(raw)
            if not right:      # roster without a minority column on its first line: give up on this one
                state = "skip"
                i += 1
                continue
            entry = right
            j = i + 1
            while not entry.rstrip().endswith(".") and j < len(lines):
                _, r2 = _columns(lines[j])
                entry = f"{entry} {r2}"
                j += 1
            name, st = _name_state(entry)
            if name.lower() != "vacant":
                out.append(Leader(congress, "ranking", title, name, st))
            state = "skip"
        i += 1
    return out


_PARTY_ROLES = (
    (r"(?:Office of the )?Speaker(?: of the House of Representatives)?", "speaker"),
    (r"Majority Leader", "majority_leader"),
    (r"Majority Whip", "majority_whip"),
    (r"(?:Office of the )?(?:Democratic|Republican|Minority) Leader", "minority_leader"),
    (r"(?:Democratic|Republican|Minority) Whip", "minority_whip"),
    (r"Assistant Democratic Leader", "assistant_democratic_leader"),
)


def parse_cdir_officers(html: str, congress: int) -> list[Leader]:
    """Speaker, floor leaders and whips from a CDIR 'Officers and Officials of the House' page."""
    out = []
    for line in _strip_html(html).split("\n"):
        s = line.strip()
        for pat, role in _PARTY_ROLES:
            m = re.match(pat + r"\.--(?:Hon\. )?(.+?)\.?$", s)
            if m:
                out.append(Leader(congress, role, "", m.group(1).strip(), ""))
                break
    return out


# ===================================================================== matching filers to leaders
def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"``|''|\".*?\"|\(.*?\)", " ", s)
    return re.sub(r"[^a-z\- ]", " ", s.lower()).replace("-", " ")


def _name_tokens(name: str) -> list[str]:
    toks = [t for t in _norm(name).split() if t]
    while toks and toks[-1] in SUFFIXES:
        toks.pop()
    return toks


def name_matches(filer_first: str, filer_last: str, leader_name: str) -> bool:
    """Leader's printed name ends with the filer's last name and shares the first given-name initial."""
    last = [t for t in _norm(filer_last).split() if t and t not in SUFFIXES]
    toks = _name_tokens(leader_name)
    if not last or len(toks) < len(last) or toks[-len(last):] != last:
        return False
    given = toks[: len(toks) - len(last)]
    first = [t for t in _norm(filer_first).split() if t]
    if not given or not first:
        return True
    return any(g[0] == f[0] for g in given for f in first)


def congress_of(d: pd.Timestamp) -> int:
    """Congress in session on date ``d`` (114–117 here)."""
    d = pd.Timestamp(d)
    num = 114
    for c, start in sorted(CONGRESS_START.items()):
        if d >= pd.Timestamp(start):
            num = c
    return num


def leader_roles(first: str, last: str, state_dst: str, congress: int, roster: list[Leader]) -> list[Leader]:
    """Roster entries of ``congress`` that match this filer (state must match for committee roles)."""
    st = str(state_dst)[:2].upper()
    return [r for r in roster if r.congress == congress and (not r.state or r.state == st)
            and name_matches(first, last, r.name)]


# ===================================================================== ticker → instrument (point in time)
def resolve_instrument(ticker: str, day: pd.Timestamp, by_base: dict[str, list[str]], trades,
                       hist: pd.DataFrame | None = None, insts_by_cik: dict[int, list[str]] | None = None,
                       before_days: int = 30, after_days: int = 180) -> str | None:
    """Instrument for a ticker as reported on ``day``.

    1. An instrument whose base symbol is the ticker and that ``trades(inst)`` (has bars on the
       decision and entry sessions).
    2. Else the ticker's issuer CIK on that day from the EDGAR Form 3/4/5 ticker history ``hist``
       (columns ticker, cik, first_seen, last_seen; ``[first − before, last + after]`` must contain
       ``day``), then any instrument of that CIK that trades (renames: FB → META, UTX → RTX~…).
    """
    for c in by_base.get(ticker, []):
        if trades(c):
            return c
    if hist is None or insts_by_cik is None:
        return None
    r = hist[hist["ticker"] == ticker]
    r = r[(r["first_seen"] - pd.Timedelta(days=before_days) <= day) & (day <= r["last_seen"]
                                                                        + pd.Timedelta(days=after_days))]
    for cik in r.sort_values("n_filings", ascending=False)["cik"]:
        for c in insts_by_cik.get(int(cik), []):
            if trades(c):
                return c
    return None
