"""X2 "talk without walk" inputs: buzzword density in 10-K text and real-investment growth from XBRL.

Pre-registered in `research/prereg/explore_freakonomics_r1.md` (Freakonomics round 1, X2). Exploration
data only; the test lives in `strategies/freakonomics.py` and `scripts/explore_freakonomics_r1.py`.

* **Lexicon** (:data:`LEXICON`): 44 hype phrases frozen before any return was computed. Its SHA-256
  (:data:`LEXICON_SHA256`) is written in the pre-registration and checked by a test, so an edit fails CI.
* **Density** (:func:`buzz_count`, :func:`filing_buzz`): matches per section of Item 1, 1A and 7
  (sections from `data/filing_text.py`, TEXT_VERSION ≥ 6). Text lowercased, hyphens and slashes →
  spaces, whitespace collapsed; one alternation, longest phrase first, word boundaries,
  non-overlapping. :func:`buzz_delta` = density(t) − density(prior-year 10-K) over the sections
  natively extracted in *both* years (Item 1 or 7 required), per 10,000 words.
* **Investment growth** (:func:`investment_growth`): I = R&D + capex for the latest annual period in
  the 10-K's *own* accession and for the period ending a year earlier (comparatives in the same
  filing), g = ln(I_t / I_{t−1}). Known at the filing date by construction. Capex is required;
  missing R&D counts as 0.
* :func:`build_hype_frame` joins both per 10-K (columns `cik, accession, filing_date, acceptance,
  buzz_delta, inv_growth, ...`), ready for `filing_text.lazy_prices_panel` (point-in-time, +1 day lag).
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from pathlib import Path

import numpy as np
import pandas as pd

from alpha_bot.data import edgar
from alpha_bot.data import filing_text as ft

LEXICON: tuple[str, ...] = (
    "artificial intelligence", "machine learning", "deep learning", "neural network", "neural networks",
    "generative ai", "ai", "predictive analytics", "big data", "data analytics", "cloud based",
    "cloud computing", "software as a service", "internet of things", "iot", "digital transformation",
    "digitalization", "digitization", "omnichannel", "blockchain", "distributed ledger", "cryptocurrency",
    "cryptocurrencies", "bitcoin", "metaverse", "web3", "nft", "nfts", "disruptive", "game changing",
    "game changer", "cutting edge", "next generation", "revolutionary", "transformative", "transformational",
    "paradigm shift", "breakthrough", "state of the art", "world class", "best in class", "innovation",
    "innovations", "innovative",
)
LEXICON_SHA256 = "0f6e20da87a53606c26aac1dce6b440a1e3b40db710bda590d26c9afb5b4d619"
HYPE_SECTIONS = ("1", "1a", "7")
CAPEX_TAGS = ("PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets")
RND_TAGS = tuple(tag for _, tag in edgar.DURATION_METRICS["rnd"])
ANNUAL_DAYS = (340, 390)
FACTS_DIR = ft.SHARED_EDGAR_CACHE / "companyfacts"
OUT_NAME = "hype_x2_features.pkl"


def lexicon_hash(lexicon: tuple[str, ...] = LEXICON) -> str:
    return hashlib.sha256("\n".join(sorted(lexicon)).encode()).hexdigest()


_NORM_PUNCT = re.compile(r"[-/‐-―]")
_WS = re.compile(r"\s+")
_LEX_RE = re.compile(r"\b(?:" + "|".join(re.escape(p) for p in sorted(LEXICON, key=len, reverse=True)) + r")\b")


def normalize(text: str) -> str:
    return _WS.sub(" ", _NORM_PUNCT.sub(" ", text.lower()))


def buzz_count(text: str) -> int:
    """Non-overlapping lexicon matches in `text` (after :func:`normalize`)."""
    return len(_LEX_RE.findall(normalize(text)))


def filing_buzz(text: str, sections: dict) -> dict:
    """Per hype section: matches, words, and whether it was natively extracted."""
    out = {}
    for sec in HYPE_SECTIONS:
        s = sections.get(sec)
        if s is None:
            out[sec] = {"hits": 0, "words": 0, "ok": False}
            continue
        body = text[s["start"]:s["end"]]
        out[sec] = {"hits": buzz_count(body), "words": ft._n_words(body), "ok": s["method"] != "fallback_full"}
    return out


def buzz_density(b: dict, secs) -> float:
    words = sum(b[s]["words"] for s in secs)
    return 1e4 * sum(b[s]["hits"] for s in secs) / words if words > 0 else float("nan")


def buzz_delta(cur: dict | None, prior: dict | None) -> float:
    """density(cur) − density(prior) over sections native in both years (needs Item 1 or 7)."""
    if not cur or not prior:
        return float("nan")
    secs = [s for s in HYPE_SECTIONS if cur[s]["ok"] and prior[s]["ok"]]
    if not ({"1", "7"} & set(secs)):
        return float("nan")
    return buzz_density(cur, secs) - buzz_density(prior, secs)


# ======================================================================== XBRL investment
def _annual_entries(raw: dict, tags: tuple[str, ...], accession: str) -> pd.DataFrame:
    """Annual-duration USD facts of the first tag (in `tags` order) the filing reports."""
    gaap = raw.get("facts", {}).get("us-gaap", {})
    for tag in tags:
        rows = [e for e in gaap.get(tag, {}).get("units", {}).get("USD", []) if e.get("accn") == accession
                and e.get("start") and e.get("end")]
        if not rows:
            continue
        df = pd.DataFrame(rows)
        df["start"], df["end"] = pd.to_datetime(df["start"]), pd.to_datetime(df["end"])
        df["days"] = (df["end"] - df["start"]).dt.days
        df = df[df["days"].between(*ANNUAL_DAYS)]
        if len(df):
            return df.drop_duplicates("end", keep="last").set_index("end")["val"].astype(float)
    return pd.Series(dtype=float)


def investment_growth(raw: dict, accession: str) -> dict:
    """ln((R&D + capex)_t / (R&D + capex)_{t−1}) from one 10-K's own facts (NaN if not computable)."""
    capex = _annual_entries(raw, CAPEX_TAGS, accession)
    nan = {"inv_t": np.nan, "inv_prev": np.nan, "inv_growth": np.nan, "fy_end": pd.NaT}
    if capex.empty:
        return nan
    end = capex.index.max()
    prev = [d for d in capex.index if abs((end - d).days - 365) <= 10]
    if not prev:
        return nan
    p_end = prev[0]
    rnd = _annual_entries(raw, RND_TAGS, accession)

    def rnd_at(d):
        m = [v for k, v in rnd.items() if abs((k - d).days) <= 10]
        return float(m[0]) if m else 0.0

    inv_t, inv_p = float(capex[end]) + rnd_at(end), float(capex[p_end]) + rnd_at(p_end)
    g = float(np.log(inv_t / inv_p)) if inv_t > 0 and inv_p > 0 else np.nan
    return {"inv_t": inv_t, "inv_prev": inv_p, "inv_growth": g, "fy_end": end}


def load_facts_raw(cik: int, facts_dir: Path = FACTS_DIR) -> dict | None:
    p = Path(facts_dir) / f"CIK{int(cik):010d}.json"
    return json.loads(p.read_text()) if p.exists() else None


# ======================================================================== build
def build_hype_frame(index: pd.DataFrame, scores: pd.DataFrame, *, cache_dir: Path = ft.SHARED_EDGAR_CACHE,
                     facts_dir: Path = FACTS_DIR, log: Callable[[str], None] = print) -> pd.DataFrame:
    """One row per 10-K in `index` (filing_text filing index) with buzz counts, `buzz_delta` (prior
    from `scores["prior_accession"]`, the Lazy Prices 270–450-day match) and `inv_growth`."""
    for r in index.itertuples():
        ft.assert_pre_holdout(r.filing_date, r.acceptance)
    buzz: dict[str, dict | None] = {}
    for i, r in enumerate(index.itertuples()):
        p = ft.text_path(cache_dir, r.cik, r.accession)
        if not p.exists():
            buzz[r.accession] = None
            continue
        d = ft._read_gz_json(p)
        if d.get("version", 0) < 6:
            raise RuntimeError(f"{r.accession}: text cache is v{d.get('version')}, needs Item 1 (v6)")
        buzz[r.accession] = filing_buzz(d["text"], d["sections"])
        if i % 1000 == 0:
            log(f"[hype] buzz {i}/{len(index)}")
    prior = dict(zip(scores["accession"], scores["prior_accession"], strict=True))
    rows = []
    facts_cache: dict[int, dict | None] = {}
    for i, r in enumerate(index.sort_values("cik").itertuples()):
        if r.cik not in facts_cache:
            facts_cache.clear()
            facts_cache[r.cik] = load_facts_raw(r.cik, facts_dir)
        raw = facts_cache[r.cik]
        inv = investment_growth(raw, r.accession) if raw else {"inv_growth": np.nan}
        b, pa = buzz.get(r.accession), prior.get(r.accession)
        pb = buzz.get(pa) if isinstance(pa, str) else None
        row = {"cik": r.cik, "accession": r.accession, "chain": r.chain, "filing_date": r.filing_date,
               "acceptance": r.acceptance, "prior_accession": pa if isinstance(pa, str) else None,
               "buzz_delta": buzz_delta(b, pb), **inv}
        if b:
            row["buzz_density"] = buzz_density(b, [s for s in HYPE_SECTIONS if b[s]["ok"]])
            for s in HYPE_SECTIONS:
                row[f"hits_{s}"], row[f"words_{s}"], row[f"ok_{s}"] = b[s]["hits"], b[s]["words"], b[s]["ok"]
        rows.append(row)
        if i % 1000 == 0:
            log(f"[hype] xbrl {i}/{len(index)}")
    return pd.DataFrame(rows).sort_values(["cik", "acceptance"]).reset_index(drop=True)
