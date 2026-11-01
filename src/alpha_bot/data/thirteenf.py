"""SEC Form 13F holdings, point-in-time, and the "best ideas" of concentrated small managers.

Exploration study X13F (research/prereg/explore_13f_wiki.md). Everything is keyed by the
13F **filing date**: a filing dated D is first usable on D+1 (``lag_days=1``), the same
convention as ``data/edgar.py``.

Data: SEC's **Form 13F data sets** (one zip per *filing* quarter since 2013q2; from 2024 the
zips cover irregular 3-month windows). Each zip holds SUBMISSION / COVERPAGE / SUMMARYPAGE /
INFOTABLE TSVs. ``VALUE`` is in $ thousands for filings before 2023-01-03 and in dollars
after (SEC readme). Parsed quarters are cached as pickles next to the zips under
``~/alpha-bot/data/cache/edgar/13f/`` (gitignored).

Per filing quarter we keep:

* ``filings``: one row per accession (manager CIK, name, filing date, period of report,
  submission/report type, amendment flags, other-included-managers count, table total).
* ``holdings``: per (accession, CUSIP) summed value ($) and shares, long stock only
  (``SSHPRNAMTTYPE = SH``, no ``PUTCALL``), **only for small filers** (total < ``KEEP_MAX``)
  to keep memory sane.
* ``aggregate``: per (period, CUSIP) the summed value over **all** original holdings
  reports in that zip, the median implied price (value / shares) and the filer count. It is
  the market-weight proxy and the price used to verify CUSIP → ticker mappings.

CUSIP → ticker: OpenFIGI v3 (free, keyless: 25 requests/min, 10 jobs/request), cached as
JSON, then **verified by price** against raw Alpaca closes (:func:`verify_mappings`).
"""
from __future__ import annotations

import io
import json
import os
import re
import time
import zipfile
from collections.abc import Callable, Iterable
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from alpha_bot.data.edgar import EdgarClient

CACHE_DIR = Path(os.path.expanduser("~/alpha-bot/data/cache/edgar/13f"))
DATASET_URL = "https://www.sec.gov/files/structureddata/data/form-13f-data-sets/{q}_form13f.zip"
OPENFIGI_URL = "https://api.openfigi.com/v3/mapping"
DOLLAR_VALUE_SINCE = pd.Timestamp("2023-01-03")   # VALUE switched from $ thousands to $
KEEP_MAX = 2.5e9                                   # keep per-holding rows for filers below this
HOLDINGS_REPORT = "13F HOLDINGS REPORT"


def filing_quarters(start: str = "2013q2", end: str = "2022q4") -> list[str]:
    """Labels of the quarterly data-set zips from ``start`` to ``end`` inclusive (≤ 2023q4)."""
    p0 = pd.Period(start.upper().replace("Q", "Q"), freq="Q")
    p1 = pd.Period(end.upper(), freq="Q")
    return [f"{p.year}q{p.quarter}" for p in pd.period_range(p0, p1, freq="Q")]


# ---------------------------------------------------------------- parsing
def _read_tsv(z: zipfile.ZipFile, name: str, usecols: list[str] | None = None) -> pd.DataFrame:
    member = next(n for n in z.namelist() if n.upper().endswith(name.upper()))
    with z.open(member) as f:
        return pd.read_csv(f, sep="\t", dtype=str, usecols=usecols, quoting=3, on_bad_lines="skip",
                           encoding_errors="replace")


def _date(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, format="%d-%b-%Y", errors="coerce").astype("datetime64[ns]")


def parse_filings(sub: pd.DataFrame, cover: pd.DataFrame, summ: pd.DataFrame) -> pd.DataFrame:
    """Join SUBMISSION, COVERPAGE and SUMMARYPAGE into one row per accession."""
    df = sub.merge(cover, on="ACCESSION_NUMBER", how="left").merge(summ, on="ACCESSION_NUMBER", how="left")
    out = pd.DataFrame({
        "accession": df["ACCESSION_NUMBER"],
        "cik": pd.to_numeric(df["CIK"], errors="coerce").astype("Int64"),
        "manager": df.get("FILINGMANAGER_NAME", pd.Series("", index=df.index)).fillna(""),
        "filing_date": _date(df["FILING_DATE"]),
        "period": _date(df["PERIODOFREPORT"]),
        "submission_type": df["SUBMISSIONTYPE"].str.strip(),
        "report_type": df.get("REPORTTYPE", pd.Series("", index=df.index)).fillna("").str.strip().str.upper(),
        "is_amendment": df.get("ISAMENDMENT", pd.Series("", index=df.index)).fillna("").str.upper().eq("Y"),
        "other_managers": pd.to_numeric(df.get("OTHERINCLUDEDMANAGERSCOUNT"), errors="coerce"),
        "table_total": pd.to_numeric(df.get("TABLEVALUETOTAL"), errors="coerce"),
    })
    return out.dropna(subset=["cik", "filing_date", "period"]).reset_index(drop=True)


def parse_infotable(info: pd.DataFrame, filings: pd.DataFrame) -> pd.DataFrame:
    """Long stock rows (SH, no options) summed per (accession, CUSIP); value converted to $."""
    t = info[(info["SSHPRNAMTTYPE"].str.strip().str.upper() == "SH")
             & (info["PUTCALL"].fillna("").str.strip() == "")]
    val = pd.to_numeric(t["VALUE"], errors="coerce")
    sh = pd.to_numeric(t["SSHPRNAMT"], errors="coerce")
    t = pd.DataFrame({"accession": t["ACCESSION_NUMBER"].values,
                      "cusip": t["CUSIP"].str.strip().str.upper().str[:9].values,
                      "value": val.values, "shares": sh.values})
    t = t.dropna()
    t = t[(t["value"] > 0) & (t["shares"] > 0) & (t["cusip"].str.len() == 9)]
    fd = filings.set_index("accession")["filing_date"]
    mult = np.where(t["accession"].map(fd) >= DOLLAR_VALUE_SINCE, 1.0, 1000.0)
    t = t.assign(value=t["value"].to_numpy() * mult)
    return t.groupby(["accession", "cusip"], as_index=False)[["value", "shares"]].sum()


def originals(filings: pd.DataFrame) -> pd.DataFrame:
    """Original holdings reports (13F-HR, not amendments): earliest filing per (CIK, period)."""
    f = filings[(filings["submission_type"] == "13F-HR") & ~filings["is_amendment"]
                & filings["report_type"].isin([HOLDINGS_REPORT, "13F COMBINATION REPORT"])]
    f = f.sort_values(["filing_date", "accession"])
    return f.drop_duplicates(["cik", "period"], keep="first").reset_index(drop=True)


def aggregate_holdings(hold: pd.DataFrame, orig: pd.DataFrame) -> pd.DataFrame:
    """Per (period, CUSIP): total value over all original filers, median implied price, #filers."""
    h = hold[is_equity_cusip(hold["cusip"])].merge(orig[["accession", "period"]], on="accession")
    h = h.assign(px=h["value"] / h["shares"])
    med = h.groupby(["period", "cusip"])["px"].transform("median")
    h = h[(h["px"] >= 0.5 * med) & (h["px"] <= 2.0 * med)]   # drop rows with unit/typo errors
    g = h.groupby(["period", "cusip"])
    return pd.DataFrame({"shares": g["shares"].sum(), "px_median": g["px"].median(),
                         "n_filers": g["accession"].nunique()}).reset_index()


def is_equity_cusip(c: pd.Series) -> pd.Series:
    """Equity issue numbers (CUSIP characters 7–8) are numeric; debt issues use letters."""
    return c.str[6:8].str.fullmatch(r"\d\d").fillna(False)


def parse_dataset(zbytes: bytes | Path, keep_max: float = KEEP_MAX) -> dict[str, pd.DataFrame]:
    """Parse one data-set zip into filings / holdings (small filers) / aggregate / names."""
    src = io.BytesIO(zbytes) if isinstance(zbytes, bytes | bytearray) else zbytes
    with zipfile.ZipFile(src) as z:
        sub = _read_tsv(z, "SUBMISSION.tsv")
        cover = _read_tsv(z, "COVERPAGE.tsv")
        summ = _read_tsv(z, "SUMMARYPAGE.tsv")
        info = _read_tsv(z, "INFOTABLE.tsv", ["ACCESSION_NUMBER", "NAMEOFISSUER", "CUSIP", "VALUE", "SSHPRNAMT",
                                              "SSHPRNAMTTYPE", "PUTCALL"])
    keep_cover = [c for c in ("ACCESSION_NUMBER", "FILINGMANAGER_NAME", "REPORTTYPE", "ISAMENDMENT")
                  if c in cover.columns]
    keep_summ = [c for c in ("ACCESSION_NUMBER", "OTHERINCLUDEDMANAGERSCOUNT", "TABLEVALUETOTAL")
                 if c in summ.columns]
    filings = parse_filings(sub, cover[keep_cover], summ[keep_summ])
    names = (info.assign(cusip=info["CUSIP"].str.strip().str.upper().str[:9])
             .groupby("cusip")["NAMEOFISSUER"].agg(lambda s: s.mode().iat[0] if len(s.mode()) else "")
             .rename("issuer").reset_index())
    hold = parse_infotable(info, filings)
    orig = originals(filings)
    agg = aggregate_holdings(hold, orig)
    tot = hold.groupby("accession")["value"].sum()
    small = tot[tot < keep_max].index
    hold = hold[hold["accession"].isin(small)].reset_index(drop=True)
    filings = filings.assign(total_value=filings["accession"].map(tot))
    return {"filings": filings, "holdings": hold, "aggregate": agg, "names": names}


def load_quarter(q: str, client: EdgarClient | None = None, cache_dir: Path = CACHE_DIR,
                 log: Callable[[str], None] = print) -> dict[str, pd.DataFrame]:
    """Download (once) and parse (once) the data set for filing quarter ``q`` (e.g. '2016q1')."""
    out = cache_dir / "parsed" / f"{q}.pkl"
    if out.exists():
        return pd.read_pickle(out)
    client = client or EdgarClient(cache_dir=cache_dir)
    t0 = time.monotonic()
    path = client.cached(DATASET_URL.format(q=q), f"zips/{q}_form13f.zip")
    parsed = parse_dataset(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    pd.to_pickle(parsed, out)
    log(f"[13f] {q}: {len(parsed['filings'])} filings, {len(parsed['holdings'])} small-filer holdings, "
        f"{time.monotonic() - t0:.0f}s")
    return parsed


def load_13f(quarters: Iterable[str], client: EdgarClient | None = None, cache_dir: Path = CACHE_DIR,
             max_filing_date: str | pd.Timestamp | None = None, log: Callable[[str], None] = print
             ) -> dict[str, pd.DataFrame]:
    """Concatenate parsed quarters. ``max_filing_date`` hard-drops later filings (e.g. DEV end)."""
    parts = [load_quarter(q, client, cache_dir, log) for q in quarters]
    filings = pd.concat([p["filings"] for p in parts], ignore_index=True).drop_duplicates("accession")
    for c in ("filing_date", "period"):
        filings[c] = filings[c].astype("datetime64[ns]")
    if max_filing_date is not None:
        filings = filings[filings["filing_date"] <= pd.Timestamp(max_filing_date)]
    keep = set(filings["accession"])
    holdings = pd.concat([p["holdings"] for p in parts], ignore_index=True)
    holdings = holdings[holdings["accession"].isin(keep)].drop_duplicates(["accession", "cusip"])
    orig = originals(filings)
    # aggregates: recompute value sums across zips (late filers land in later zips); price = the
    # median from the zip with the most filers for that (period, CUSIP)
    agg = pd.concat([p["aggregate"] for p in parts], ignore_index=True)
    agg["period"] = agg["period"].astype("datetime64[ns]")
    if max_filing_date is not None:   # a zip only holds filings from its own quarter
        agg = agg[agg["period"] <= pd.Timestamp(max_filing_date)]
    agg = agg.sort_values("n_filers", ascending=False)
    px = agg.drop_duplicates(["period", "cusip"]).set_index(["period", "cusip"])["px_median"]
    g = agg.groupby(["period", "cusip"])
    agg = pd.DataFrame({"shares": g["shares"].sum(), "n_filers": g["n_filers"].sum()})
    agg["px_median"] = px.reindex(agg.index)
    # value from shares × median price: robust to filers that report VALUE in $ instead of $000
    agg["value"] = agg["shares"] * agg["px_median"]
    names = pd.concat([p["names"] for p in parts]).drop_duplicates("cusip", keep="last")
    return {"filings": filings.reset_index(drop=True), "originals": orig, "holdings": holdings.reset_index(drop=True),
            "aggregate": agg.reset_index(), "names": names.reset_index(drop=True)}


# ---------------------------------------------------------------- managers and best ideas
def market_weights(aggregate: pd.DataFrame) -> pd.DataFrame:
    """Per (period, CUSIP): share of the aggregate 13F value of all filers for that period."""
    a = aggregate[["period", "cusip", "value"]].copy()
    a["mkt_w"] = a["value"] / a.groupby("period")["value"].transform("sum")
    return a[["period", "cusip", "mkt_w"]]


def _shift_quarter_end(p: pd.Series, k: int) -> pd.Series:
    """Quarter-end date k quarters after each date (vectorized)."""
    q = pd.DatetimeIndex(p).to_period("Q") + k
    return pd.Series(q.end_time.normalize().astype("datetime64[ns]"), index=p.index)


def manager_stats(orig: pd.DataFrame, holdings: pd.DataFrame, aggregate: pd.DataFrame | None = None
                  ) -> pd.DataFrame:
    """One row per original filing with holdings: total value, #positions, top-10 weight,
    consecutive-quarter streak, trailing turnover, and a unit-error flag.

    Everything on a row uses only that filing and the same manager's earlier periods (all
    filed earlier, since originals for a later period can't be filed before an earlier one is
    due; the streak only counts periods whose filing date ≤ this filing's date).
    """
    h = holdings.merge(orig[["accession", "cik", "period", "filing_date"]], on="accession")
    tot = h.groupby("accession")["value"].sum()
    h = h.assign(w=h["value"] / h["accession"].map(tot))
    top10 = h.sort_values("w", ascending=False).groupby("accession")["w"].apply(lambda s: s.iloc[:10].sum())
    npos = h.groupby("accession")["cusip"].nunique()
    st = orig[orig["accession"].isin(tot.index)][["accession", "cik", "manager", "period", "filing_date",
                                                   "other_managers"]].copy()
    st["total_value"] = st["accession"].map(tot)
    st["n_pos"] = st["accession"].map(npos)
    st["top10_w"] = st["accession"].map(top10)
    # unit sanity: manager's median implied price vs the cross-filer median for the same CUSIP
    if aggregate is not None:
        ag = aggregate.set_index(["period", "cusip"])["px_median"]
        ratio = (h["value"] / h["shares"]) / ag.reindex(pd.MultiIndex.from_arrays([h["period"], h["cusip"]])).values
        st["px_ratio"] = st["accession"].map(pd.Series(ratio.values, index=h.index).groupby(h["accession"]).median())
    else:
        st["px_ratio"] = 1.0
    st = st.sort_values(["cik", "period"]).reset_index(drop=True)
    # consecutive run: previous row is the same manager, the previous quarter end, filed no later
    pq = _shift_quarter_end(st["period"], -1)
    same = st["cik"].eq(st["cik"].shift()) & st["period"].shift().eq(pq) & \
        (st["filing_date"].shift() <= st["filing_date"])
    run_id = (~same).cumsum()
    st["streak"] = st.groupby(run_id).cumcount() + 1
    # weight turnover vs the previous period of the same manager: ½ Σ|w_q − w_{q−1}|
    cur = h[["cik", "period", "cusip", "w"]]
    prev = cur.assign(period=_shift_quarter_end(cur["period"], 1))
    both = cur.merge(prev, on=["cik", "period", "cusip"], how="outer", suffixes=("", "_prev")).fillna(
        {"w": 0.0, "w_prev": 0.0})
    tv = (0.5 * (both["w"] - both["w_prev"]).abs()).groupby([both["cik"], both["period"]]).sum()
    st["turn_q"] = pd.Series(tv.reindex(pd.MultiIndex.from_arrays([st["cik"], st["period"]])).to_numpy(),
                             index=st.index).where(same)
    st["turnover4"] = st.groupby(run_id)["turn_q"].transform(lambda s: s.rolling(4, min_periods=1).mean())
    return st


def eligible(stats: pd.DataFrame, *, min_value: float = 20e6, max_value: float = 2e9, min_streak: int = 8,
             min_pos: int = 5, min_top10: float = 0.5, max_turnover: float = 0.25,
             px_ratio_band: tuple[float, float] = (0.5, 2.0)) -> pd.DataFrame:
    """Apply the pre-registered manager filter (plus the unit-error sanity band)."""
    s = stats
    om = s["other_managers"].fillna(0)
    ok = ((s["total_value"] >= min_value) & (s["total_value"] < max_value) & (s["streak"] >= min_streak)
          & (om == 0) & (s["n_pos"] >= min_pos) & (s["top10_w"] >= min_top10)
          & (s["turnover4"] <= max_turnover)
          & s["px_ratio"].between(*px_ratio_band))
    return s[ok.fillna(False)].reset_index(drop=True)


def best_ideas(elig: pd.DataFrame, holdings: pd.DataFrame, mkt_w: pd.DataFrame) -> pd.DataFrame:
    """Per eligible filing: the CUSIP with max (portfolio weight − market weight of period q−1),
    plus every other holding flagged ``best=False``. Columns: accession, cik, period,
    filing_date, cusip, w, mkt_w, active, best."""
    h = holdings[holdings["accession"].isin(elig["accession"])]
    h = h.merge(elig[["accession", "cik", "period", "filing_date"]], on="accession")
    h = h.assign(w=h["value"] / h.groupby("accession")["value"].transform("sum"),
                 prev_period=_shift_quarter_end(h["period"], -1))
    m = mkt_w.rename(columns={"period": "prev_period"})
    h = h.merge(m, on=["prev_period", "cusip"], how="left")
    h["mkt_w"] = h["mkt_w"].fillna(0.0)
    h["active"] = h["w"] - h["mkt_w"]
    h = h.sort_values(["accession", "active", "cusip"], ascending=[True, False, True])
    h["best"] = ~h.duplicated("accession", keep="first")
    return h[["accession", "cik", "period", "filing_date", "cusip", "w", "mkt_w", "active", "best"]
             ].reset_index(drop=True)


def first_session_on_or_after(sessions: pd.DatetimeIndex, d: pd.Series) -> pd.Series:
    pos = sessions.searchsorted(pd.DatetimeIndex(d), side="left")
    out = pd.Series(pd.NaT, index=d.index, dtype="datetime64[ns]")
    ok = pos < len(sessions)
    out[ok] = sessions[pos[ok]]
    return out


def active_counts(events: pd.DataFrame, sessions: pd.DatetimeIndex, *, lag_days: int = 1,
                  stale_days: int = 135) -> pd.DataFrame:
    """Sessions × symbol count of managers whose *active* position (one row per event: cik,
    filing_date, symbol, unit) is in force at that session's close.

    Point-in-time: an event from a filing dated D enters at the close of the first session
    ≥ D + ``lag_days``. It ends when the same manager's next filing enters, or ``stale_days``
    after D if there is none. Several rows of one filing (e.g. non-best holdings) all start and
    end together. ``unit`` (default 1) is summed.
    """
    e = events.copy()
    if "unit" not in e:
        e["unit"] = 1.0
    sessions = pd.DatetimeIndex(sessions)
    e["start"] = first_session_on_or_after(sessions, e["filing_date"] + pd.Timedelta(days=lag_days))
    e = e.dropna(subset=["start"])
    # next filing of the same manager (by filing date)
    f = e[["cik", "filing_date", "start"]].drop_duplicates(["cik", "filing_date"]).sort_values(["cik", "filing_date"])
    f["next_start"] = f.groupby("cik")["start"].shift(-1)
    e = e.merge(f[["cik", "filing_date", "next_start"]], on=["cik", "filing_date"])
    stale = first_session_on_or_after(sessions, e["filing_date"] + pd.Timedelta(days=stale_days))
    nxt = e["next_start"]
    use_stale = stale.notna() & (nxt.isna() | (nxt > stale))
    e["end"] = nxt.where(~use_stale, stale)          # exclusive; NaT = beyond the sample
    syms = sorted(e["symbol"].unique())
    col = {s: i for i, s in enumerate(syms)}
    diff = np.zeros((len(sessions) + 1, len(syms)))
    si = sessions.get_indexer(pd.DatetimeIndex(e["start"]))
    ei = np.where(e["end"].isna(), len(sessions), sessions.get_indexer(pd.DatetimeIndex(e["end"].fillna(sessions[0]))))
    ci = e["symbol"].map(col).to_numpy()
    u = e["unit"].to_numpy(dtype=float)
    np.add.at(diff, (si, ci), u)
    np.add.at(diff, (ei, ci), -u)
    return pd.DataFrame(np.cumsum(diff, axis=0)[:-1], index=sessions, columns=syms).round(9)


# ---------------------------------------------------------------- CUSIP → ticker
def normalize_figi_ticker(t: str) -> str:
    return str(t).strip().upper().replace("/", ".").replace(" ", ".")


def figi_candidates(data: list[dict]) -> list[str]:
    """Candidate US tickers from one OpenFIGI mapping result, best first: the US composite
    ticker; otherwise plain tickers (no currency suffix) quoted on other venues, by frequency."""
    if not data:
        return []
    us = [normalize_figi_ticker(d["ticker"]) for d in data if d.get("exchCode") == "US" and d.get("ticker")]
    if us:
        return list(dict.fromkeys(us))
    plain = [normalize_figi_ticker(d["ticker"]) for d in data if d.get("ticker")
             and re.fullmatch(r"[A-Z]{1,5}(\.[A-Z])?", normalize_figi_ticker(d["ticker"]))
             and d.get("marketSector") == "Equity"]
    if plain:
        return list(pd.Series(plain).value_counts().index)
    # composite quotes like COHRUSD / CBS/AEUR (European venues): strip the currency suffix
    stripped = [re.sub(r"(USD|EUR|GBP|GBX|CHF|RUB)$", "", normalize_figi_ticker(d["ticker"])) for d in data
                if d.get("ticker") and d.get("marketSector") == "Equity"]
    stripped = [t for t in stripped if re.fullmatch(r"[A-Z]{1,5}(\.[A-Z])?", t)]
    return list(pd.Series(stripped).value_counts().index) if stripped else []


def figi_security_type(data: list[dict]) -> str:
    if not data:
        return ""
    us = [d for d in data if d.get("exchCode") == "US"] or data
    return str(us[0].get("securityType") or "")


class OpenFigi:
    """Keyless OpenFIGI client: ≤ 25 requests/min, 10 CUSIPs per request, JSON disk cache."""

    def __init__(self, cache_path: Path = CACHE_DIR / "openfigi.json", per_minute: int = 24,
                 user_agent: str = "alpha-bot research jlopezmentor@gmail.com",
                 session: requests.Session | None = None) -> None:
        self.cache_path = Path(cache_path)
        self.cache: dict[str, list[dict]] = json.loads(self.cache_path.read_text()) if self.cache_path.exists() else {}
        self.min_interval = 60.0 / per_minute
        self._last = 0.0
        self.session = session or requests.Session()
        self.session.headers.update({"Content-Type": "application/json", "User-Agent": user_agent})

    def _save(self) -> None:
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.cache_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.cache))
        tmp.replace(self.cache_path)

    def _single(self, c: str) -> None:
        for attempt in range(6):
            wait = self.min_interval - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()
            r = self.session.post(OPENFIGI_URL, json=[{"idType": "ID_CUSIP", "idValue": c}], timeout=60)
            if r.status_code == 200:
                out = r.json()
                self.cache[c] = out[0].get("data", []) if out and isinstance(out[0], dict) else []
                return
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(15 * (attempt + 1))
                continue
            self.cache[c] = []
            return

    def map(self, cusips: Iterable[str], log: Callable[[str], None] = print) -> dict[str, list[dict]]:
        todo = sorted({c for c in cusips if c not in self.cache})
        for i in range(0, len(todo), 10):
            batch = todo[i:i + 10]
            for attempt in range(6):
                wait = self.min_interval - (time.monotonic() - self._last)
                if wait > 0:
                    time.sleep(wait)
                self._last = time.monotonic()
                r = self.session.post(OPENFIGI_URL, json=[{"idType": "ID_CUSIP", "idValue": c} for c in batch],
                                      timeout=60)
                if r.status_code == 200:
                    out = r.json()
                    if len(out) != len(batch):        # malformed id in the batch: retry one by one
                        if len(batch) > 1:
                            for c in batch:
                                self._single(c)
                            break
                        out = [{}]
                    for c, res in zip(batch, out, strict=True):
                        self.cache[c] = res.get("data", []) if isinstance(res, dict) else []
                    break
                if r.status_code == 429 or r.status_code >= 500:
                    time.sleep(15 * (attempt + 1))
                    continue
                r.raise_for_status()
            if (i // 10) % 25 == 0:
                self._save()
                log(f"[openfigi] {min(i + 10, len(todo))}/{len(todo)}")
        self._save()
        return {c: self.cache.get(c, []) for c in cusips}


def verify_mappings(obs: pd.DataFrame, candidates: dict[str, list[str]],
                    raw_close: Callable[[str], pd.Series | None], tol: float = 0.05) -> pd.DataFrame:
    """Verify CUSIP → ticker candidates by price.

    ``obs``: rows (cusip, period, px_median) — the cross-filer median 13F-implied price at a
    period end. For each CUSIP and candidate ticker (in order), compare with the ticker's raw
    close on the last session ≤ period end (within 7 days). A (CUSIP, period) pair is verified
    if |implied/close − 1| ≤ ``tol``. Returns rows (cusip, period, symbol) for verified pairs:
    the first candidate verifying the most periods wins for that CUSIP, and only the periods it
    verifies are kept (so a reused ticker never maps outside the dates it matched).
    """
    out = []
    for cusip, g in obs.groupby("cusip"):
        best, best_rows = None, []
        for tk in candidates.get(cusip, []):
            s = raw_close(tk)
            if s is None or s.empty:
                continue
            pos = s.index.searchsorted(pd.DatetimeIndex(g["period"]), side="right") - 1
            ok_pos = pos >= 0
            px = np.full(len(g), np.nan)
            dt = pd.Series(pd.NaT, index=range(len(g)), dtype="datetime64[ns]")
            px[ok_pos] = s.to_numpy()[pos[ok_pos]]
            dt[ok_pos] = s.index[pos[ok_pos]]
            fresh = (pd.DatetimeIndex(g["period"]) - pd.DatetimeIndex(dt)).days <= 7
            match = fresh & (np.abs(g["px_median"].to_numpy() / px - 1) <= tol)
            rows = list(g["period"][np.asarray(match)])
            if len(rows) > len(best_rows):
                best, best_rows = tk, rows
        out += [{"cusip": cusip, "period": p, "symbol": best} for p in best_rows]
    return pd.DataFrame(out, columns=["cusip", "period", "symbol"])
