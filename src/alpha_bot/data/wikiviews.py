"""English-Wikipedia daily pageviews per stock, and the attention-shock signal (study XWIKI).

Pre-registration: research/prereg/explore_13f_wiki.md.

* **Mapping (instrument → enwiki article):** Wikidata items with **P5531 (SEC Central
  Index Key)** and an English sitelink, joined on the instrument's CIK. Fallback when the CIK
  has no item: P414 (stock exchange) statements on NYSE / Nasdaq / NYSE American whose
  P249 (ticker symbol) qualifier equals the ticker. Mapping is today's Wikidata, so it isn't
  point-in-time (coverage is reported by the study).
* **Pageviews:** Wikimedia REST per-article API (en.wikipedia, all-access, agent=user,
  daily), summed over the article and all its current redirects, so page moves don't break
  a series. Data exists from 2015-07-01.
* **Signal:** :func:`abnormal_attention`. At the close of session t only views for UTC days
  ≤ t−1 are used (day t isn't complete at the US close).

Wikimedia asks for a descriptive User-Agent with contact info. The documented ceiling is
100 req/s, but on 2026-10-31 the pageviews API answered HTTP 429 (Retry-After 11 s) at about
10 req/s from one client, so we default to 4 req/s and honour Retry-After. Raw series are
cached as one pickle per article under
``~/alpha-bot/data/cache/wiki/`` (gitignored).
"""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import urllib.parse
from collections.abc import Callable, Iterable
from pathlib import Path

import numpy as np
import pandas as pd
import requests

CACHE_DIR = Path(os.path.expanduser("~/alpha-bot/data/cache/wiki"))
USER_AGENT = "alpha-bot research (jlopezmentor@gmail.com)"
SPARQL_URL = "https://query.wikidata.org/sparql"
MW_API = "https://en.wikipedia.org/w/api.php"
PV_URL = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
          "{title}/daily/{start}00/{end}00")
PV_START = pd.Timestamp("2015-07-01")
PV_END = pd.Timestamp("2022-12-31")         # DEV end: never request later views by default
US_EXCHANGES = {"Q13677": "NYSE", "Q82059": "NASDAQ", "Q846626": "NYSE American"}

CIK_QUERY = """SELECT ?item ?cik ?article WHERE {
  ?item wdt:P5531 ?cik .
  ?article schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> .
}"""
TICKER_QUERY = """SELECT ?item ?ticker ?ex ?article WHERE {
  VALUES ?ex { wd:Q13677 wd:Q82059 wd:Q846626 }
  ?item p:P414 ?st . ?st ps:P414 ?ex ; pq:P249 ?ticker .
  ?article schema:about ?item ; schema:isPartOf <https://en.wikipedia.org/> .
}"""


class WikiClient:
    """Throttled (≤ ``max_rps``) HTTP client with retries and a descriptive User-Agent."""

    def __init__(self, cache_dir: Path = CACHE_DIR, max_rps: float = 4.0, user_agent: str = USER_AGENT,
                 session: requests.Session | None = None) -> None:
        self.cache_dir = Path(cache_dir)
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": user_agent})
        self._min = 1.0 / max_rps
        self._last = 0.0
        self._lock = threading.Lock()          # the throttle is shared across worker threads
        self.requests_made = 0

    def get(self, url: str, params: dict | None = None, headers: dict | None = None, retries: int = 8
            ) -> requests.Response:
        for attempt in range(retries + 1):
            with self._lock:
                wait = self._min - (time.monotonic() - self._last)
                if wait > 0:
                    time.sleep(wait)
                self._last = time.monotonic()
                self.requests_made += 1
            r = self.session.get(url, params=params, headers=headers, timeout=120)
            if r.status_code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(float(r.headers.get("Retry-After", 2 * (attempt + 1))))
                continue
            return r
        return r

    def sparql(self, query: str, rel: str, max_age_days: float = 30) -> list[dict]:
        path = self.cache_dir / rel
        if path.exists() and time.time() - path.stat().st_mtime < max_age_days * 86400:
            return json.loads(path.read_text())
        r = self.get(SPARQL_URL, params={"query": query}, headers={"Accept": "application/sparql-results+json"})
        r.raise_for_status()
        rows = [{k: v["value"] for k, v in b.items()} for b in r.json()["results"]["bindings"]]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rows))
        return rows


# ---------------------------------------------------------------- mapping
def article_title(url: str) -> str:
    """https://en.wikipedia.org/wiki/Apple_Inc. → 'Apple Inc.'"""
    return urllib.parse.unquote(url.rsplit("/wiki/", 1)[-1]).replace("_", " ")


def parse_cik_rows(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows, columns=["item", "cik", "article"])
    df["cik"] = pd.to_numeric(df["cik"].str.strip(), errors="coerce")
    df = df.dropna(subset=["cik"])
    df["cik"] = df["cik"].astype(int)
    df["title"] = df["article"].map(article_title)
    return df[["cik", "item", "title"]].drop_duplicates()


def parse_ticker_rows(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows, columns=["item", "ticker", "ex", "article"])
    df["ticker"] = df["ticker"].str.strip().str.upper().str.replace("-", ".", regex=False)
    df["exchange"] = df["ex"].str.rsplit("/", n=1).str[-1].map(US_EXCHANGES)
    df["title"] = df["article"].map(article_title)
    return df[["ticker", "exchange", "item", "title"]].drop_duplicates()


def map_instruments(instruments: pd.DataFrame, by_cik: pd.DataFrame, by_ticker: pd.DataFrame) -> pd.DataFrame:
    """``instruments``: index = instrument, columns base (ticker), cik (nullable). Returns the
    input with ``title`` and ``source`` ('cik' | 'ticker' | 'unmapped').

    CIK first. A CIK with several items/articles is ambiguous: we take the article whose item
    also lists the instrument's ticker on a US exchange, else the alphabetically first title
    (deterministic). Ticker fallback only for the latest segment of a ticker (no '~'), since
    an older segment's ticker may now belong to another company.
    """
    tick_items = by_ticker.groupby("ticker")["item"].apply(set).to_dict()
    tick_title = (by_ticker.sort_values("title").drop_duplicates("ticker").set_index("ticker")["title"].to_dict())
    cik_groups = {k: g for k, g in by_cik.groupby("cik")}
    out = []
    for inst, r in instruments.iterrows():
        title, src = None, "unmapped"
        cik = r.get("cik")
        if pd.notna(cik) and int(cik) in cik_groups:
            g = cik_groups[int(cik)]
            pref = g[g["item"].isin(tick_items.get(r["base"], set()))]
            title = (pref if len(pref) else g).sort_values("title")["title"].iloc[0]
            src = "cik"
        elif "~" not in str(inst) and r["base"] in tick_title:
            title, src = tick_title[r["base"]], "ticker"
        out.append({"instrument": inst, "title": title, "source": src})
    res = pd.DataFrame(out).set_index("instrument")
    return instruments.join(res)


def redirects(titles: Iterable[str], client: WikiClient, cache: Path | None = None) -> dict[str, list[str]]:
    """Current namespace-0 redirects to each title (MediaWiki API, 50 titles per call). Also
    follows the title itself if it is now a redirect (returns the target as the first entry
    under key '__target__' + title)."""
    cache = cache or client.cache_dir / "redirects.json"
    known: dict[str, list[str]] = json.loads(cache.read_text()) if cache.exists() else {}
    todo = [t for t in dict.fromkeys(titles) if t not in known]
    for i in range(0, len(todo), 50):
        batch = todo[i:i + 50]
        found: dict[str, list[str]] = {t: [] for t in batch}
        params = {"action": "query", "format": "json", "formatversion": "2", "titles": "|".join(batch),
                  "prop": "redirects", "rdnamespace": "0", "rdlimit": "max", "redirects": "1"}
        cont: dict = {}
        while True:
            r = client.get(MW_API, params={**params, **cont})
            r.raise_for_status()
            j = r.json()
            q = j.get("query", {})
            alias = {x["to"]: x["from"] for x in q.get("normalized", [])}
            redir = {x["to"]: x["from"] for x in q.get("redirects", [])}
            for p in q.get("pages", []):
                t = p.get("title")
                orig = redir.get(t, t)
                orig = alias.get(orig, orig)
                key = orig if orig in found else t
                if key not in found:
                    continue
                if t != key and t not in found[key]:
                    found[key].insert(0, t)             # the page the title resolves to now
                found[key] += [x["title"] for x in p.get("redirects", []) if x["title"] not in found[key]]
            if "continue" not in j:
                break
            cont = j["continue"]
        known.update(found)
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(known))
    return {t: known.get(t, []) for t in titles}


def _pv_path(cache_dir: Path, title: str) -> Path:
    h = hashlib.sha1(title.encode()).hexdigest()[:16]
    return cache_dir / "pageviews" / f"{h}.pkl"


def pageviews(title: str, client: WikiClient, start: pd.Timestamp = PV_START,
              end: pd.Timestamp = PV_END) -> pd.Series:
    """Daily user pageviews of one exact title (no redirect following), cached. Days absent
    from the API response are 0. Never requests past ``end``."""
    path = _pv_path(client.cache_dir, title)
    if path.exists():
        s = pd.read_pickle(path)
        if s.attrs.get("end", "") >= end.strftime("%Y%m%d") and s.attrs.get("start", "9") <= start.strftime("%Y%m%d"):
            return s.loc[start:end]
    url = PV_URL.format(title=urllib.parse.quote(title.replace(" ", "_"), safe=""),
                        start=start.strftime("%Y%m%d"), end=end.strftime("%Y%m%d"))
    r = client.get(url)
    if r.status_code == 404:
        items = []
    else:
        r.raise_for_status()
        items = r.json().get("items", [])
    idx = pd.date_range(start, end, freq="D")
    s = pd.Series(0.0, index=idx, name=title)
    if items:
        v = pd.Series({pd.Timestamp(x["timestamp"][:8]): float(x["views"]) for x in items})
        s = s.add(v.reindex(idx), fill_value=0.0)
    s.attrs.update({"start": start.strftime("%Y%m%d"), "end": end.strftime("%Y%m%d")})
    path.parent.mkdir(parents=True, exist_ok=True)
    s.to_pickle(path)
    return s


def article_views(title: str, client: WikiClient, redirect_map: dict[str, list[str]], max_redirects: int = 60,
                  end: pd.Timestamp = PV_END) -> pd.Series:
    """Views of the article plus all its current redirects (page moves leave the old title as
    a redirect, so the sum is continuous across renames)."""
    titles = [title] + redirect_map.get(title, [])[:max_redirects]
    tot = None
    for t in dict.fromkeys(titles):
        s = pageviews(t, client, end=end)
        tot = s if tot is None else tot.add(s, fill_value=0.0)
    return tot.rename(title)


# ---------------------------------------------------------------- signal
def abnormal_attention(views: pd.DataFrame, sessions: pd.DatetimeIndex, *, recent: int = 5,
                       base_lo: int = 260, base_hi: int = 20, min_base_days: int = 200,
                       min_base_mean: float = 10.0) -> pd.DataFrame:
    """Sessions × articles: log(1 + mean views over calendar days t−recent … t−1) −
    log(1 + mean views over days t−base_lo … t−base_hi). Point-in-time: day t itself is
    never used. A day counts as "data" from the first non-zero day of the series on; NaN
    where the baseline has < ``min_base_days`` such days or a mean < ``min_base_mean``.
    """
    v = views.sort_index().astype(float)
    started = (v.fillna(0) > 0).cummax()
    v = v.where(started)                                 # before the first view: no data
    lag = v.shift(1)                                      # value at day d = views of day d−1
    rec = lag.rolling(recent, min_periods=recent).mean()                    # days d−recent … d−1
    width = base_lo - base_hi + 1
    base_src = v.shift(base_hi)                                            # day d−base_hi
    base = base_src.rolling(width, min_periods=1).mean()                   # days d−base_lo … d−base_hi
    nbase = base_src.notna().astype(float).rolling(width, min_periods=1).sum()
    abn = np.log1p(rec) - np.log1p(base)
    abn = abn.where((nbase >= min_base_days) & (base >= min_base_mean))
    s = pd.DatetimeIndex(sessions)
    return abn.reindex(s)


def build_views(titles: Iterable[str], client: WikiClient | None = None, end: pd.Timestamp = PV_END,
                log: Callable[[str], None] = print, workers: int = 2) -> pd.DataFrame:
    """Days × articles frame of article + redirect views for every title."""
    client = client or WikiClient()
    titles = [t for t in dict.fromkeys(titles) if t]
    rmap = redirects(titles, client)
    # prefetch every exact title with a few threads (the shared throttle keeps us ≤ max_rps)
    from concurrent.futures import ThreadPoolExecutor
    every = list(dict.fromkeys(x for t in titles for x in [t] + rmap.get(t, [])[:60]))
    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(lambda x: pageviews(x, client, end=end), every))
    cols = {}
    t0 = time.monotonic()
    for i, t in enumerate(titles):
        cols[t] = article_views(t, client, rmap, end=end)
        if (i + 1) % 100 == 0:
            log(f"[wiki] {i + 1}/{len(titles)} articles, {client.requests_made} requests, "
                f"{time.monotonic() - t0:.0f}s")
    return pd.DataFrame(cols)
