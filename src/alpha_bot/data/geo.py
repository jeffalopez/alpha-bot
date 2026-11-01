"""Point-in-time headquarters location from SEC 10-K headers, and a ZIP → CBSA (metro) crosswalk.

Data for the FR-X4 geographic lead-lag exploration (`research/prereg/explore_geo_leadlag.md`;
Parsons, Sabbatucci & Titman, RFS 2020). Nothing here computes returns.

1. **Headers.** Every 10-K's SEC header records the filer's *business address* and *assigned SIC*
   as EDGAR held them on the filing date, so a chain of 10-K headers is a point-in-time HQ and
   industry history (a firm that moves HQ shows the new address from its next 10-K on). The header
   is fetched from ``<acc>-index-headers.html`` (the SGML header sits in an HTML comment), with
   ``<acc>.hdr.sgml`` as the fallback. Only the SGML header text is cached, under
   ``edgar/headers/<cik>/<accession>.hdr`` (a few KB each). :func:`filing_text.assert_pre_holdout`
   runs before every request: nothing filed or accepted on/after 2023-01-01 is ever fetched.
2. **Crosswalk** (:func:`build_crosswalk`, :func:`load_crosswalk`). US Census Bureau files, public
   domain, no registration (HUD's USPS crosswalk needs an account/API token, so it isn't used):

   * ``tab20_zcta520_county20_natl.txt``: 2020 ZCTA ↔ county relationship (land-area parts);
   * ``cbsa-est2021-alldata.csv``: Vintage 2021 CBSA population estimates, whose county rows carry
     the March 2020 OMB delineation (Bulletin 20-01), metropolitan and micropolitan;
   * ``national_place_by_county2020.txt``: 2020 places (cities, towns, CDPs) by county.

   :meth:`Crosswalk.lookup` maps (ZIP, city, state) in this frozen order: (1) ZIP5 as a ZCTA → the
   county with the largest land-area overlap → its CBSA; (2) city + state → the CBSA if every
   county of the matching place(s) lies in one CBSA; (3) the CBSA holding > 50% of the ZCTAs that
   share the ZIP's first 3 digits; else none (non-US addresses included).
3. **Panel** (:func:`hq_panel`). A 10-K's HQ and SIC are usable from its acceptance date (New York)
   + ``lag_days`` until the chain's next 10-K becomes available, and dropped after
   ``max_stale_days`` (456, as ``edgar.MAX_STALE_DAYS``); same rule as the Lazy Prices panel.

CLI (network, resumable): ``python -m alpha_bot.data.geo [--workers 4] [--max-rps 4]``.
"""
from __future__ import annotations

import argparse
import os
import re
import time
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import requests

from alpha_bot.data import edgar
from alpha_bot.data import filing_text as ft

__all__ = [
    "extract_sgml_header", "parse_header", "fetch_header", "fetch_headers", "zip5", "normalize_place",
    "Crosswalk", "build_crosswalk", "load_crosswalk", "sic2", "hq_table", "hq_panel", "resolve_extra_ciks",
    "load_hq", "load_geo_cik_map",
]

HEADER_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc_nd}/{acc}-index-headers.html"
HDR_SGML_URL = "https://www.sec.gov/Archives/edgar/data/{cik}/{acc_nd}/{acc}.hdr.sgml"
ZCTA_COUNTY_URL = "https://www2.census.gov/geo/docs/maps-data/data/rel2020/zcta520/tab20_zcta520_county20_natl.txt"
CBSA_URL = "https://www2.census.gov/programs-surveys/popest/datasets/2020-2021/metro/totals/cbsa-est2021-alldata.csv"
PLACE_COUNTY_URL = "https://www2.census.gov/geo/docs/reference/codes2020/national_place_by_county2020.txt"
GEO_CACHE = Path(os.path.expanduser("~/alpha-bot/data/cache/geo"))
EDGAR_CACHE = ft.SHARED_EDGAR_CACHE
HEADERS_DIR = "headers"
OUT_DIR = "geo"
MAX_STALE_DAYS = edgar.MAX_STALE_DAYS
US_STATES = frozenset("""AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ
NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY""".split())
# EDGAR address "state" codes treated as US: the 50 states + DC, and X1 ("UNITED STATES"). Every other code is
# an EDGAR country/province code (L2 Ireland, D0 Bermuda, A6 Ontario, 2Q the *country* Georgia, ...) → non-US.
US_CODES = US_STATES | {"X1"}


# ======================================================================== header parsing
_HDR = re.compile(r"<SEC-HEADER>.*?</SEC-HEADER>", re.DOTALL)
_BLOCK = {name: re.compile(rf"<{name}>(.*?)</{name}>", re.DOTALL)
          for name in ("FILER", "COMPANY-DATA", "BUSINESS-ADDRESS", "MAIL-ADDRESS")}


def _tag(text: str, tag: str) -> str | None:
    m = re.search(rf"^<{tag}>([^\n<]*)$", text, re.MULTILINE)
    v = m.group(1).strip() if m else ""
    return v or None


def extract_sgml_header(raw: bytes | str) -> str:
    """The ``<SEC-HEADER> … </SEC-HEADER>`` block of an ``-index-headers.html`` page or a
    ``.hdr.sgml`` file (raw tags; the HTML-escaped copy in the page body is ignored)."""
    s = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else raw
    m = _HDR.search(s)
    if not m:
        raise ValueError("no <SEC-HEADER> block")
    return m.group(0)


def _address(block: str | None) -> dict:
    if not block:
        return {}
    out = {k: _tag(block, t) for k, t in (("street", "STREET1"), ("city", "CITY"), ("state", "STATE"), ("zip", "ZIP"))}
    return out if any(out.values()) else {}


def parse_header(sgml: str, cik: int | None = None) -> dict:
    """Parse one SGML header: acceptance, form, and the filer whose CIK equals ``cik`` (else the
    first filer): name, SIC, state of incorporation, and the business address (the mail address
    only when the business address is missing; ``addr_source`` says which)."""
    filers = _BLOCK["FILER"].findall(sgml) or [sgml]
    chosen = None
    for f in filers:
        k = _tag(f, "CIK")
        if cik is not None and k is not None and int(k) == int(cik):
            chosen = f
            break
    chosen = chosen if chosen is not None else filers[0]
    cd = _BLOCK["COMPANY-DATA"].search(chosen)
    cd = cd.group(1) if cd else chosen
    ba = _BLOCK["BUSINESS-ADDRESS"].search(chosen)
    ma = _BLOCK["MAIL-ADDRESS"].search(chosen)
    addr, src = _address(ba.group(1) if ba else None), "business"
    if not addr.get("city") and not addr.get("zip"):
        addr, src = _address(ma.group(1) if ma else None), "mail"
    if not addr:
        src = None
    acc = _tag(sgml, "ACCEPTANCE-DATETIME")
    k = _tag(cd, "CIK")
    return {
        "hdr_cik": int(k) if k else None,
        "name": _tag(cd, "CONFORMED-NAME"),
        "sic": _tag(cd, "ASSIGNED-SIC"),
        "state_inc": _tag(cd, "STATE-OF-INCORPORATION"),
        "hdr_acceptance": pd.to_datetime(acc, format="%Y%m%d%H%M%S", errors="coerce") if acc else pd.NaT,
        "hdr_form": _tag(sgml, "TYPE"),
        "street": addr.get("street"), "city": addr.get("city"), "state": addr.get("state"), "zip": addr.get("zip"),
        "addr_source": src, "n_filers": len(_BLOCK["FILER"].findall(sgml)),
    }


# ======================================================================== header fetch (network)
def header_path(cache_dir: Path, cik: int, accession: str) -> Path:
    return Path(cache_dir) / HEADERS_DIR / str(int(cik)) / f"{accession}.hdr"


def fetch_header(row: dict, client: edgar.EdgarClient, cache_dir: Path = EDGAR_CACHE) -> str:
    """Cached SGML header of one filing (``row``: cik, accession, filing_date, acceptance)."""
    cik, acc = int(row["cik"]), str(row["accession"])
    ft.assert_pre_holdout(row["filing_date"], row.get("acceptance"))   # before any cache read or request
    p = header_path(cache_dir, cik, acc)
    if p.exists():
        return p.read_text()
    fmt = {"cik": cik, "acc_nd": acc.replace("-", ""), "acc": acc}
    try:
        sgml = extract_sgml_header(client.get(HEADER_URL.format(**fmt)))
    except (requests.HTTPError, ValueError):
        sgml = extract_sgml_header(client.get(HDR_SGML_URL.format(**fmt)))
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".part")
    tmp.write_text(sgml)
    tmp.replace(p)
    return sgml


def fetch_headers(index: pd.DataFrame, client: edgar.EdgarClient, cache_dir: Path = EDGAR_CACHE, workers: int = 4,
                  log: Callable[[str], None] = print) -> pd.DataFrame:
    """Fetch (or read cached) and parse the header of every filing in ``index`` (cik, accession,
    filing_date, acceptance). Returns one row per filing; failures carry an ``error``."""
    rows = index.to_dict("records")
    out, t0, n_err = [], time.time(), 0

    def one(r: dict) -> dict:
        try:
            return {"accession": r["accession"], **parse_header(fetch_header(r, client, cache_dir), r["cik"])}
        except ft.HoldoutViolation:
            raise
        except Exception as e:  # noqa: BLE001 - one bad filing must not stop the build
            return {"accession": r["accession"], "error": f"{type(e).__name__}: {e}"[:200]}

    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(one, r) for r in rows]
        for i, fu in enumerate(as_completed(futs), 1):
            m = fu.result()
            n_err += "error" in m
            out.append(m)
            if i % 500 == 0 or i == len(futs):
                rate = i / max(time.time() - t0, 1e-9)
                log(f"[headers] {i}/{len(futs)} done, {n_err} errors, {rate:.1f}/s")
    return pd.DataFrame(out)


# ======================================================================== crosswalk
def zip5(z: object) -> str | None:
    """First five digits of a US ZIP (``"60064-3500"`` → ``"60064"``); None if not a US ZIP."""
    if z is None or (isinstance(z, float) and np.isnan(z)):
        return None
    m = re.match(r"^\s*(\d{5})(?:\b|-|\d{4})", str(z))
    return m.group(1) if m else None


_PLACE_SUFFIX = re.compile(
    r"\s+(?:city and borough|consolidated government|metropolitan government|metro government|unified government|"
    r"urban county|city|town|village|borough|cdp|municipality|township|plantation|comunidad|zona urbana)"
    r"(?:\s+\(balance\))?$")
_ABBREV = (("saint ", "st "), ("sainte ", "ste "), ("mount ", "mt "), ("fort ", "ft "))


def normalize_place(name: object) -> str:
    """Comparable place name: lowercase, punctuation dropped, Census suffixes ("city", "town", "CDP",
    "(balance)", ...) removed, and Saint/Mount/Fort abbreviated (``"St. Louis city"`` → ``"st louis"``)."""
    s = str(name or "").lower().replace("(balance)", " ")
    s = re.sub(r"[\.,']", "", s)
    s = re.sub(r"[-/]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = _PLACE_SUFFIX.sub("", s).strip()
    for long, short in _ABBREV:
        s = re.sub(rf"^{long}|(?<= ){long}", short, s + " ").strip()
    return s


@dataclass
class Crosswalk:
    zcta: dict[str, str]                      # ZIP5 (ZCTA) → CBSA code
    place: dict[tuple[str, str], str]         # (state, normalized place) → CBSA code (unambiguous only)
    zip3: dict[str, str]                      # ZIP3 → CBSA code (> 50% of its ZCTAs)
    title: dict[str, str] = field(default_factory=dict)       # CBSA → name
    kind: dict[str, str] = field(default_factory=dict)        # CBSA → "metro" | "micro"
    population: dict[str, float] = field(default_factory=dict)

    def lookup(self, zip_code: object, city: object = None, state: object = None) -> tuple[str | None, str | None]:
        """(CBSA code, method) for an address; method ∈ {"zcta", "place", "zip3"}, (None, None) if unmapped
        (addresses whose EDGAR state code isn't in `US_CODES` are always unmapped)."""
        st = str(state or "").strip().upper()
        if st not in US_CODES:
            return None, None
        z = zip5(zip_code)
        if z and z in self.zcta:
            return self.zcta[z], "zcta"
        key = (st, normalize_place(city))
        if key[1] and key in self.place:
            return self.place[key], "place"
        if z and z[:3] in self.zip3:
            return self.zip3[z[:3]], "zip3"
        return None, None


def build_crosswalk(zcta_county: pd.DataFrame, cbsa: pd.DataFrame, place_county: pd.DataFrame) -> Crosswalk:
    """Pure builder from the three Census tables (columns as published, read as strings)."""
    c = cbsa[cbsa["LSAD"] == "County or equivalent"]
    county_cbsa = dict(zip(c["STCOU"].str.zfill(5), c["CBSA"].astype(str), strict=True))
    heads = cbsa[cbsa["LSAD"].isin(["Metropolitan Statistical Area", "Micropolitan Statistical Area"])]
    title = dict(zip(heads["CBSA"].astype(str), heads["NAME"], strict=True))
    kind = {k: ("metro" if v.startswith("Metro") else "micro")
            for k, v in zip(heads["CBSA"].astype(str), heads["LSAD"], strict=True)}
    popcol = next((col for col in ("POPESTIMATE2021", "POPESTIMATE2020", "ESTIMATESBASE2020") if col in heads), None)
    pop = (dict(zip(heads["CBSA"].astype(str), pd.to_numeric(heads[popcol], errors="coerce"), strict=True))
           if popcol else {})

    z = zcta_county.dropna(subset=["GEOID_ZCTA5_20", "GEOID_COUNTY_20"]).copy()
    z["area"] = pd.to_numeric(z["AREALAND_PART"], errors="coerce").fillna(0.0)
    z = z.sort_values(["GEOID_ZCTA5_20", "area", "GEOID_COUNTY_20"], ascending=[True, False, True])
    top = z.drop_duplicates("GEOID_ZCTA5_20")                       # county with the largest land part
    zc = {zz: county_cbsa.get(cc) for zz, cc in zip(top["GEOID_ZCTA5_20"], top["GEOID_COUNTY_20"].str.zfill(5),
                                                       strict=True)}
    zcta = {k: v for k, v in zc.items() if v}

    # ZIP3 → CBSA holding > 50% of the ZCTAs of that prefix (ZCTAs outside any CBSA count against it)
    zip3: dict[str, str] = {}
    s = pd.Series(zc)
    for p3, g in s.groupby(s.index.str[:3]):
        vc = g.fillna("").value_counts()
        best = vc.index[0]
        if best and vc.iloc[0] > 0.5 * len(g):
            zip3[p3] = best

    pc = place_county.copy()
    pc["key_state"] = pc["STATE"].str.upper()
    pc["key_place"] = pc["PLACENAME"].map(normalize_place)
    pc["cbsa"] = (pc["STATEFP"].str.zfill(2) + pc["COUNTYFP"].str.zfill(3)).map(county_cbsa)
    place: dict[tuple[str, str], str] = {}
    for key, g in pc.groupby(["key_state", "key_place"]):
        vals = set(g["cbsa"])
        if len(vals) == 1 and isinstance(next(iter(vals)), str):
            place[key] = next(iter(vals))
    return Crosswalk(zcta, place, zip3, title, kind, pop)


def _download(url: str, path: Path) -> Path:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        r = requests.get(url, headers={"User-Agent": edgar.USER_AGENT}, timeout=120)
        r.raise_for_status()
        tmp = path.with_suffix(path.suffix + ".part")
        tmp.write_bytes(r.content)
        tmp.replace(path)
    return path


def load_crosswalk(cache_dir: Path | str = GEO_CACHE) -> Crosswalk:
    """Download (once) the three Census files into ``cache_dir`` and build the crosswalk."""
    d = Path(os.path.expanduser(str(cache_dir)))
    zp = _download(ZCTA_COUNTY_URL, d / "tab20_zcta520_county20_natl.txt")
    cp = _download(CBSA_URL, d / "cbsa-est2021-alldata.csv")
    pp = _download(PLACE_COUNTY_URL, d / "national_place_by_county2020.txt")
    zc = pd.read_csv(zp, sep="|", dtype=str, encoding="utf-8-sig")
    cb = pd.read_csv(cp, dtype=str, encoding="latin-1")
    pc = pd.read_csv(pp, sep="|", dtype=str, encoding="latin-1")
    return build_crosswalk(zc, cb, pc)


# ======================================================================== HQ table and point-in-time panel
def sic2(sic: object) -> str | None:
    """2-digit SIC major group of a 3–4 digit SIC code; None for missing or 0000."""
    s = "" if sic is None or (isinstance(sic, float) and np.isnan(sic)) else str(sic).strip()
    return s.zfill(4)[:2] if re.fullmatch(r"\d{3,4}", s) and int(s) != 0 else None


def hq_table(index: pd.DataFrame, headers: pd.DataFrame, crosswalk: Crosswalk) -> pd.DataFrame:
    """One row per 10-K with its HQ: cik, chain, accession, filing_date, acceptance, name, city, state,
    zip5, sic, sic2 (None if missing/0000), cbsa, cbsa_method, cbsa_title."""
    h = headers.drop(columns=[c for c in ("error",) if c in headers.columns])
    df = index.merge(h, on="accession", how="left")
    for c in ("zip", "city", "state", "sic"):
        if c not in df:
            df[c] = None
    df["zip5"] = df["zip"].map(zip5)
    df["sic2"] = df["sic"].map(sic2)
    looked = [crosswalk.lookup(z, c, s) for z, c, s in zip(df["zip"], df["city"], df["state"], strict=True)]
    df["cbsa"] = [x[0] for x in looked]
    df["cbsa_method"] = [x[1] for x in looked]
    df["cbsa_title"] = df["cbsa"].map(crosswalk.title)
    return df


def hq_panel(dates: Iterable, tickers: Sequence[str], hq: pd.DataFrame, cik_map: dict[str, Sequence[int]],
             *, lag_days: int = 1, max_stale_days: int = MAX_STALE_DAYS) -> pd.DataFrame:
    """Point-in-time HQ panel indexed (date, ticker): the latest 10-K of the ticker's CIK chain with
    acceptance date + ``lag_days`` ≤ date, at most ``max_stale_days`` old. A newer 10-K always wins,
    even when its address doesn't map to a CBSA (an older HQ never shows through)."""
    keep = [c for c in ("cik", "accession", "filing_date", "acceptance", "cbsa", "sic2", "zip5", "city", "state",
                        "cbsa_method") if c in hq.columns]
    return ft.lazy_prices_panel(dates, tickers, scores=hq[keep], cik_map=cik_map, lag_days=lag_days,
                                max_stale_days=max_stale_days)


# ======================================================================== instrument → CIK
def resolve_extra_ciks(spans: pd.DataFrame, delisted: pd.DataFrame, slack_days: int = 180) -> dict[str, int]:
    """Instruments missing from the Lazy Prices CIK map → CIK via the `data.delisted` table.

    ``spans``: index = instrument, columns ``first``, ``last`` (first/last month-end as a member).
    A delisted-table row matches when its ticker equals the instrument's base ticker (before "~")
    and its Form-4 [first_seen, last_seen] range overlaps the span (± ``slack_days``). Only a
    unique CIK is accepted."""
    out: dict[str, int] = {}
    slack = pd.Timedelta(days=slack_days)
    by_ticker = {t: g for t, g in delisted.groupby("ticker")}
    for inst, r in spans.iterrows():
        g = by_ticker.get(str(inst).split("~")[0])
        if g is None:
            continue
        ok = g[(g["first_seen"] <= r["last"] + slack) & (g["last_seen"] >= r["first"] - slack)]
        ciks = sorted({int(k) for k in ok["cik"].dropna()})
        if len(ciks) == 1:
            out[str(inst)] = ciks[0]
    return out


def _out(cache_dir: Path | str = EDGAR_CACHE) -> Path:
    return Path(os.path.expanduser(str(cache_dir))) / OUT_DIR


def load_hq(cache_dir: Path | str = EDGAR_CACHE) -> pd.DataFrame:
    return pd.read_pickle(_out(cache_dir) / "hq_filings.pkl")


def load_geo_cik_map(cache_dir: Path | str = EDGAR_CACHE) -> dict[str, list[int]]:
    return pd.read_pickle(_out(cache_dir) / "cik_map.pkl")


# ======================================================================== build (network)
def main(argv: Sequence[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description="Build the point-in-time HQ (10-K header) table, DEV only (≤ 2022).")
    ap.add_argument("--cache-dir", default=str(EDGAR_CACHE))
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--max-rps", type=float, default=4.0, help="SEC requests/second (≤ 5 by project rule)")
    ap.add_argument("--universe-tag", default="v2")
    a = ap.parse_args(argv)
    if a.max_rps > 5.0:
        raise SystemExit("max-rps must be ≤ 5 (project rule)")
    cache = Path(os.path.expanduser(a.cache_dir))
    client = ft._ThreadSafeClient(cache_dir=cache, max_rps=a.max_rps)

    def log(msg: str) -> None:
        print(f"{time.strftime('%H:%M:%S')} {msg}", flush=True)

    from alpha_bot.data import delisted as dl
    from alpha_bot.data.universe import load_universe

    ud = load_universe(500, tag=a.universe_tag)
    m = ud.membership.loc[: ft.DEV_END]
    members = [c for c in m.columns if m[c].any()]
    base = ft.load_cik_map(cache)
    miss = [i for i in members if i not in base]
    spans = pd.DataFrame({"first": [m.index[m[i]].min() for i in miss], "last": [m.index[m[i]].max() for i in miss]},
                         index=miss)
    extra = resolve_extra_ciks(spans, dl.load_table())
    cik_map = {i: list(base[i]) for i in members if i in base}
    cik_map.update({i: edgar.cik_history(k) for i, k in extra.items()})
    log(f"[ciks] {len(members)} DEV members: {len(members) - len(miss)} from the text CIK map, {len(extra)} added "
        f"from delisted, {len(miss) - len(extra)} unresolved")

    idx = pd.read_pickle(cache / ft.TEXT_DIR / "filing_index.pkl")
    have = set(idx["cik"].astype(int))
    chain_of = {k: cik_map[i][-1] for i in extra for k in cik_map[i]}
    new_ciks = sorted(set(chain_of) - have)
    frames = [idx]
    for k in new_ciks:
        try:
            f = ft.list_filings(k, client)
            f["chain"] = chain_of[k]
            frames.append(f)
        except Exception as e:  # noqa: BLE001
            log(f"[list] CIK {k}: {e}")
    idx = pd.concat(frames, ignore_index=True).drop_duplicates("accession")
    for r in idx.itertuples():   # belt and braces: nothing in the index may be holdout
        ft.assert_pre_holdout(r.filing_date, r.acceptance)
    log(f"[list] {len(idx)} 10-Ks for {idx['cik'].nunique()} CIKs ({len(new_ciks)} CIKs listed now)")

    heads = fetch_headers(idx.sort_values("acceptance"), client, cache, workers=a.workers, log=log)
    cw = load_crosswalk()
    hq = hq_table(idx, heads, cw)
    out = _out(cache)
    out.mkdir(parents=True, exist_ok=True)
    pd.to_pickle(hq, out / "hq_filings.pkl")
    pd.to_pickle(cik_map, out / "cik_map.pkl")
    n_err = int(heads["error"].notna().sum()) if "error" in heads else 0
    log(f"[hq] {len(hq)} filings, {n_err} header errors, CBSA methods "
        f"{hq['cbsa_method'].value_counts(dropna=False).to_dict()}")


if __name__ == "__main__":
    main()
