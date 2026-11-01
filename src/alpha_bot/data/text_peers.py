"""X1 hidden text peers: Item 1 (Business) TF-IDF nearest neighbours outside the firm's SIC-2 industry.

Pre-registered in `research/prereg/explore_freakonomics_r1.md` (Freakonomics round 1, X1), in the
spirit of Hoberg & Phillips' text-based network industries. For every focal 10-K with a natively
extracted Item 1 (`data/filing_text.py`, TEXT_VERSION ≥ 6):

* **Candidates:** each *other* CIK chain's latest native Item 1 accepted **strictly before** the focal
  acceptance and at most `max_age_days` (456) old; candidates with the same 2-digit SIC as the focal
  firm, or with no SIC, are excluded (a focal firm with no SIC gets no peers).
* **Weights:** cosine of raw-count TF-IDF vectors with the IDF fitted on all native Item 1 docs
  accepted strictly before the focal one (smoothed ``ln((1+N)/(1+df)) + 1``, as `filing_text`).
  Documents accepted at the same instant enter the IDF corpus only after the whole batch is scored.
* **Peers:** the top `k` (10) by cosine. Output is long: one row per (focal accession, peer chain).

The peer set of a focal 10-K is used from its acceptance + 1 day until the next 10-K (see
`strategies.freakonomics.peer_panel`), so nothing here sees later text.
"""
from __future__ import annotations

import time
from collections.abc import Callable, Mapping
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse

from alpha_bot.data import filing_text as ft

TOP_K = 10
OUT_NAME = "text_peers_x1.pkl"


def sic2(sic) -> int | None:
    try:
        v = int(sic)
    except (TypeError, ValueError):
        return None
    return v // 100 if v > 0 else None


def build_matrix(term_counts: list[dict[str, int]]) -> tuple[sparse.csr_matrix, dict[str, int]]:
    vocab: dict[str, int] = {}
    rows, cols, vals = [], [], []
    for i, tf in enumerate(term_counts):
        for t, c in tf.items():
            j = vocab.setdefault(t, len(vocab))
            rows.append(i)
            cols.append(j)
            vals.append(float(c))
    X = sparse.csr_matrix((vals, (rows, cols)), shape=(len(term_counts), len(vocab)))
    return X, vocab


def compute_peers(docs: pd.DataFrame, X: sparse.csr_matrix, sic_of: Mapping[int, int | None], *,
                  k: int = TOP_K, max_age_days: int = ft.MAX_STALE_DAYS,
                  log: Callable[[str], None] = print) -> pd.DataFrame:
    """Top-`k` cross-industry text peers per focal doc.

    `docs`: one row per native Item 1 doc, aligned with the rows of `X` (raw term counts), with
    columns `accession, cik, chain, acceptance`. `sic_of`: CIK → SIC code. Returns columns
    `accession, chain, peer_chain, peer_accession, rank, weight, n_candidates`.
    """
    docs = docs.reset_index(drop=True)
    acc = docs["acceptance"].to_numpy(dtype="datetime64[ns]")
    chains = docs["chain"].to_numpy()
    s2 = np.array([sic2(sic_of.get(int(c))) if sic2(sic_of.get(int(c))) is not None
                   else sic2(sic_of.get(int(ch))) for c, ch in zip(docs["cik"], chains, strict=True)], dtype=object)
    Xb = X.copy()
    Xb.data[:] = 1.0
    Xsq = X.multiply(X).tocsr()
    df = np.zeros(X.shape[1])
    n_docs = 0
    order = np.argsort(acc, kind="stable")
    latest: dict[int, int] = {}     # chain → row of its latest doc already in the corpus
    out = []
    t0 = time.time()
    i = 0
    max_age = np.timedelta64(int(max_age_days), "D")
    while i < len(order):
        j = i
        while j < len(order) and acc[order[j]] == acc[order[i]]:
            j += 1
        batch = order[i:j]
        idf = np.log((1 + n_docs) / (1 + df)) + 1.0
        idf2 = idf * idf
        for f in batch:
            fs = s2[f]
            if fs is None:
                continue
            cand = np.array([r for ch, r in latest.items() if ch != chains[f] and s2[r] is not None
                             and s2[r] != fs and acc[f] - acc[r] <= max_age], dtype=int)
            if len(cand) == 0:
                continue
            assert (acc[cand] < acc[f]).all()
            v = X[f].multiply(idf2).toarray().ravel()
            dots = X[cand] @ v
            norms = np.sqrt(Xsq[cand] @ idf2)
            nf = float(np.sqrt((Xsq[f] @ idf2)[0]))
            cos = np.where((norms > 0) & (nf > 0), dots / np.maximum(norms * nf, 1e-300), 0.0)
            top = np.argsort(-cos, kind="stable")[:k]
            for rank, t in enumerate(top, 1):
                if cos[t] <= 0:
                    break
                r = cand[t]
                out.append({"accession": docs.at[f, "accession"], "chain": int(chains[f]),
                            "peer_chain": int(chains[r]), "peer_accession": docs.at[r, "accession"],
                            "rank": rank, "weight": float(cos[t]), "n_candidates": len(cand)})
        for f in batch:      # only now does the batch enter the IDF corpus and the candidate pool
            df += np.asarray(Xb[f].toarray()).ravel()
            n_docs += 1
            prev = latest.get(int(chains[f]))
            if prev is None or acc[prev] <= acc[f]:
                latest[int(chains[f])] = int(f)
        i = j
        if i % 1000 < len(batch):
            log(f"[peers] {i}/{len(order)} docs, {time.time() - t0:.0f}s")
    return pd.DataFrame(out)


def load_item1_docs(index: pd.DataFrame, cache_dir: Path = ft.SHARED_EDGAR_CACHE,
                    log: Callable[[str], None] = print) -> tuple[pd.DataFrame, list[dict[str, int]]]:
    """Native Item 1 term counts for the filings in `index` (needs TEXT_VERSION ≥ 6 features)."""
    rows, tfs = [], []
    n_missing = n_fallback = 0
    for i, r in enumerate(index.itertuples()):
        ft.assert_pre_holdout(r.filing_date, r.acceptance)
        p = ft.text_path(cache_dir, r.cik, r.accession, "feat")
        if not p.exists():
            n_missing += 1
            continue
        f = ft._read_gz_json(p)
        if "1" not in f:
            raise RuntimeError(f"{r.accession}: features have no Item 1 (re-extract to TEXT_VERSION 6)")
        if f["1"]["method"] == "fallback_full":
            n_fallback += 1
            continue
        rows.append({"accession": r.accession, "cik": int(r.cik), "chain": int(r.chain), "acceptance": r.acceptance,
                     "filing_date": r.filing_date, "words": f["1"]["words"]})
        tfs.append(f["1"]["tf"])
        if i % 2000 == 0:
            log(f"[peers] loaded {i}/{len(index)}")
    log(f"[peers] {len(rows)} native Item 1 docs, {n_fallback} fallback, {n_missing} missing features")
    return pd.DataFrame(rows), tfs
