"""Offline tests for Freakonomics exploration round 1 (X1 text peers, X2 hype veto, X3 opportunistic insiders).

Pre-registration: research/prereg/explore_freakonomics_r1.md. Covers: the frozen lexicon, Item 1
extraction, peer exclusion and earlier-docs-only IDF, and no look-ahead for each signal/strategy.
"""
from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from test_strategy_library import clip_fund, synthetic

from alpha_bot.data import filing_text as ft
from alpha_bot.data import hype_text as ht
from alpha_bot.data import text_peers as tp
from alpha_bot.strategies.freakonomics import (
    OppInsiderCluster,
    QualityCoreHypeVeto,
    TextPeerLeadLag,
    group_spread,
    hype_flags,
    opportunistic_trades,
    peer_signal,
    quintile_buffer,
)
from alpha_bot.strategies.library import QualityCore, month_end_decisions
from alpha_bot.strategies.signal import check_no_lookahead

PREREG = Path(__file__).resolve().parents[1] / "research" / "prereg" / "explore_freakonomics_r1.md"


# ====================================================================== lexicon (frozen)
def test_lexicon_frozen_hash_matches_code_and_preregistration():
    assert len(ht.LEXICON) == 44 and len(set(ht.LEXICON)) == 44
    assert ht.lexicon_hash() == ht.LEXICON_SHA256
    text = PREREG.read_text()
    assert ht.LEXICON_SHA256 in text
    # the phrases listed in the pre-registration are exactly the code's lexicon
    block = text.split("Lexicon (frozen")[1].split("Matching:")[0]
    listed = {p.strip(" .\n") for p in block.split("):**")[1].split("·")}
    assert {re.sub(r"\s+", " ", p) for p in listed} == set(ht.LEXICON)


def test_buzz_count_word_boundaries_hyphens_and_longest_match():
    assert ht.buzz_count("We said we maintain our chain of stores.") == 0      # 'ai' inside words
    assert ht.buzz_count("Our AI platform uses machine-learning.") == 2
    assert ht.buzz_count("A state-of-the-art, cutting\nedge plant.") == 2       # hyphens, line breaks
    assert ht.buzz_count("neural networks") == 1                               # longest phrase, once
    assert ht.buzz_count("Innovative innovations drive innovation") == 3
    assert ht.buzz_count("IoT and Web3 and NFTs") == 3


def _b(hits_words: dict[str, tuple[int, int, bool]]) -> dict:
    return {s: {"hits": h, "words": w, "ok": ok} for s, (h, w, ok) in hits_words.items()}


def test_buzz_delta_uses_sections_native_in_both_years():
    cur = _b({"1": (10, 1000, True), "1a": (50, 1000, True), "7": (0, 1000, False)})
    pri = _b({"1": (5, 1000, True), "1a": (0, 1000, False), "7": (0, 1000, True)})
    # only Item 1 is native in both years: 100 − 50 per 10k words
    assert ht.buzz_delta(cur, pri) == pytest.approx(50.0)
    none = _b({"1": (1, 10, False), "1a": (1, 10, True), "7": (1, 10, False)})
    assert np.isnan(ht.buzz_delta(none, none))                                  # needs Item 1 or 7
    assert np.isnan(ht.buzz_delta(cur, None))


def _facts(accn: str, rows: dict[str, list[tuple[str, str, float]]]) -> dict:
    gaap = {tag: {"units": {"USD": [{"start": s, "end": e, "val": v, "accn": accn, "form": "10-K"}
                                    for s, e, v in vals]}} for tag, vals in rows.items()}
    return {"facts": {"us-gaap": gaap}}


def test_investment_growth_from_own_filing():
    raw = _facts("A1", {
        "PaymentsToAcquirePropertyPlantAndEquipment": [("2019-01-01", "2019-12-31", 100.0),
                                                       ("2018-01-01", "2018-12-31", 80.0),
                                                       ("2019-10-01", "2019-12-31", 30.0)],   # quarter: ignored
        "ResearchAndDevelopmentExpense": [("2019-01-01", "2019-12-31", 20.0), ("2018-01-01", "2018-12-31", 40.0)],
    })
    g = ht.investment_growth(raw, "A1")
    assert g["inv_t"] == 120.0 and g["inv_prev"] == 120.0 and g["inv_growth"] == pytest.approx(0.0)
    assert np.isnan(ht.investment_growth(raw, "OTHER")["inv_growth"])           # another filing's facts unused
    no_rnd = _facts("B", {"PaymentsToAcquirePropertyPlantAndEquipment": [("2019-01-01", "2019-12-31", 50.0),
                                                                         ("2018-01-01", "2018-12-31", 25.0)]})
    assert ht.investment_growth(no_rnd, "B")["inv_growth"] == pytest.approx(np.log(2))   # missing R&D → 0


# ====================================================================== Item 1 extraction
def test_extract_item1_body_not_toc_and_not_1a():
    body = ["We make industrial pumps and valves for water utilities."] * 12
    t = "\n".join(["Table of Contents", "Item 1. Business 3", "Item 1A. Risk Factors 9", "Item 2. Properties 15",
                   "PART I", "ITEM 1.", "BUSINESS", *body, "ITEM 1A. RISK FACTORS", *(["Rates may rise."] * 9),
                   "ITEM 1B. UNRESOLVED STAFF COMMENTS", "None.", "ITEM 2. PROPERTIES", "Plants.",
                   "ITEM 10. DIRECTORS", "Board."])
    s = ft.extract_sections(t, {"1": 20, "1a": 5, "7": 5})
    one = ft.section_text(t, s, "1")
    assert s["1"]["method"] == "item" and one.count("industrial pumps") == 12
    assert "Rates may rise" not in one and "Board" not in one
    assert ft.section_text(t, s, "1a").count("Rates may rise") == 9


def test_doc_features_include_item1_but_scores_dont():
    t = "\n".join(["Item 1. Business", *(["Pumps and valves."] * 5), "Item 1A. Risk Factors", "Risk."])
    f = ft.doc_features(t, ft.extract_sections(t, {"1": 5, "1a": 1, "7": 1}))
    assert "1" in f and f["1"]["tf"]["pumps"] == 5
    assert ft.SECTIONS == ("full", "1a", "7")


# ====================================================================== X1 peers
def _docs(spec):
    """spec: list of (accession, chain, days, text). CIK = chain."""
    rows = [{"accession": a, "cik": c, "chain": c, "acceptance": pd.Timestamp("2018-01-01") + pd.Timedelta(days=d)}
            for a, c, d, _ in spec]
    X, vocab = tp.build_matrix([dict(pd.Series(t.split()).value_counts()) for *_, t in spec])
    return pd.DataFrame(rows), X


SIC = {1: 3571, 2: 3572, 3: 2834, 4: None, 5: 7372, 6: 2834, 7: 2834, 8: 2834}


def test_compute_peers_exclusions():
    focal = "pump valve water utility pipe pump"
    spec = [("old7", 7, -600, focal),                            # older than 456 days → excluded
            ("p1", 1, 0, focal),                                 # same chain → excluded
            ("p2", 2, 10, focal),                                # same SIC-2 (35) → excluded
            ("p3", 3, 20, "pump valve water drug"),              # other industry, similar → peer
            ("p4", 4, 30, focal),                                # no SIC → excluded
            ("p5", 5, 40, "pump software cloud code"),           # other industry, less similar → peer
            ("f1", 1, 400, focal),                               # the focal doc
            ("same", 8, 400, focal),                             # same instant: not strictly before → excluded
            ("late", 6, 500, focal)]                             # later → excluded
    docs, X = _docs(spec)
    peers = tp.compute_peers(docs, X, SIC, k=10, log=lambda m: None)
    f = peers[peers["accession"] == "f1"].sort_values("rank")
    assert f["peer_chain"].tolist() == [3, 5]
    assert f["weight"].is_monotonic_decreasing and (f["weight"] > 0).all()
    assert set(f["peer_accession"]) == {"p3", "p5"}
    # every peer doc was accepted strictly before its focal doc
    acc = dict(zip(docs["accession"], docs["acceptance"], strict=True))
    assert all(acc[p] < acc[a] for a, p in zip(peers["accession"], peers["peer_accession"], strict=True))
    assert not peers["peer_chain"].eq(peers["chain"]).any()
    s2 = {c: tp.sic2(s) for c, s in SIC.items()}
    assert all(s2[p] != s2[c] and s2[p] is not None for c, p in zip(peers["chain"], peers["peer_chain"], strict=True))


def test_compute_peers_idf_uses_earlier_docs_only():
    rng = np.random.default_rng(0)
    words = [f"w{i}" for i in range(40)]
    spec = [(f"d{i}", 1 + i % 8, 30 * i, " ".join(rng.choice(words, 30))) for i in range(16)]
    docs, X = _docs(spec)
    base = tp.compute_peers(docs, X, SIC, k=3, log=lambda m: None)
    spec2 = [*spec, ("future", 3, 30 * 16 + 5, " ".join(["w0"] * 50 + ["w1"] * 50))]   # a later, odd doc
    docs2, X2 = _docs(spec2)
    more = tp.compute_peers(docs2, X2, SIC, k=3, log=lambda m: None)
    old = more[more["accession"] != "future"].reset_index(drop=True)
    pd.testing.assert_frame_equal(base.reset_index(drop=True), old)


def x1_inputs(p, seed=0):
    """Yearly 10-Ks per symbol (CIK = position); each focal 10-K gets 4 random other-chain peers."""
    rng = np.random.default_rng(seed)
    n = len(p.symbols)
    filings, peers = [], []
    for k in range(n):
        for y in range(2016, 2020):
            acc = pd.Timestamp(f"{y}-02-10") + pd.Timedelta(days=int(rng.integers(0, 40)), hours=17)
            a = f"{k}-{y}"
            filings.append({"cik": k, "accession": a, "filing_date": acc.normalize(), "acceptance": acc})
            for r, j in enumerate(rng.choice([x for x in range(n) if x != k], 4, replace=False), 1):
                peers.append({"accession": a, "chain": k, "peer_chain": int(j), "rank": r,
                              "weight": float(rng.uniform(0.2, 0.9)), "filing_date": acc.normalize()})
    return {"filings": pd.DataFrame(filings), "peers": pd.DataFrame(peers),
            "cik_map": {s: [k] for k, s in enumerate(p.symbols)}}


def clip_x1(f, d):
    """Perturb everything about filings accepted after d (peer identities and weights)."""
    d = pd.Timestamp(d)
    later = set(f["filings"].loc[f["filings"]["acceptance"] > d, "accession"])
    pe = f["peers"].copy()
    m = pe["accession"].isin(later)
    pe.loc[m, "weight"] = 1.0 - pe.loc[m, "weight"]
    pe.loc[m, "peer_chain"] = (pe.loc[m, "peer_chain"] + 1) % 14
    return {**f, "peers": pe}


def test_peer_signal_formula():
    idx = pd.DatetimeIndex(["2018-01-31", "2018-02-28"])
    close = pd.DataFrame({"A": [10.0, 11.0], "B": [10.0, 12.0], "C": [10.0, 9.0], "D": [10.0, np.nan]}, index=idx)
    act = pd.DataFrame({"A": ["fa", "fa"]}, index=idx).reindex(columns=close.columns)
    peers = pd.DataFrame({"accession": "fa", "chain": 1, "peer_chain": [2, 3, 4], "rank": [1, 2, 3],
                          "weight": [0.75, 0.25, 0.9]})
    cm = {"A": [1], "B": [2], "C": [3], "D": [4]}
    out = peer_signal(close, idx, act, peers, cm, min_peers=2)
    peer = (0.75 * 0.2 + 0.25 * -0.1) / 1.0                      # D has no return → dropped, renormalized
    assert out["peer"].loc["2018-02-28", "A"] == pytest.approx(peer)
    assert out["signal"].loc["2018-02-28", "A"] == pytest.approx(peer - 0.1)
    assert np.isnan(peer_signal(close, idx, act, peers, cm, min_peers=3)["signal"].loc["2018-02-28", "A"])


def test_text_peer_leadlag_no_lookahead():
    p, _ = synthetic()
    f = x1_inputs(p)
    strat = TextPeerLeadLag(min_peers=2)
    w = strat.weights(p, f)
    assert (w.sum(axis=1) > 0).any() and w.max().max() <= 0.10 + 1e-12
    check_no_lookahead(strat, p, fundamentals=f, truncate_fundamentals=clip_x1, n_dates=6)
    me = month_end_decisions(p)
    check_no_lookahead(strat, p, dates=[me[20], me[26], p.index[p.index.get_loc(me[30]) + 1]], fundamentals=f,
                       truncate_fundamentals=clip_x1)
    # the perturbation does change later signals (so the check has teeth)
    g = clip_x1(f, me[20])
    assert not strat.scores(p, f).loc[me[30]:].equals(strat.scores(p, g).loc[me[30]:])


def test_quintile_buffer_enter_and_exit():
    idx = pd.DatetimeIndex(["2018-01-31", "2018-02-28", "2018-03-30"])
    cols = list("ABCDEFGHIJ")
    sc = pd.DataFrame([np.arange(10.0), [8, 1, 2, 6, 4, 5, 9, 0, 3, 7], [0, 1, 2, 3, 4, 5, 6, 7, 8, np.nan]],
                      index=idx, columns=cols)
    h = quintile_buffer(sc, sc.notna() | True)
    assert h.iloc[0][h.iloc[0]].index.tolist() == ["I", "J"]
    assert set(h.iloc[1][h.iloc[1]].index) == {"A", "G", "J"}  # J stays, A/G enter, I exits; D (0.7) not held
    assert "J" not in h.iloc[2][h.iloc[2]].index                    # no score → sold


# ====================================================================== X2 hype veto
def hype_frame(p, seed=1):
    rng = np.random.default_rng(seed)
    rows = []
    for k, _ in enumerate(p.symbols):
        for y in range(2016, 2020):
            acc = pd.Timestamp(f"{y}-02-10") + pd.Timedelta(days=int(rng.integers(0, 40)), hours=17)
            rows.append({"cik": k, "accession": f"{k}-{y}", "filing_date": acc.normalize(), "acceptance": acc,
                         "buzz_delta": rng.normal(1, 3), "inv_growth": rng.normal(0, 0.2)})
    return pd.DataFrame(rows)


def x2_fund(p, f):
    return {**f, "hype": hype_frame(p), "cik_map": {s: [k] for k, s in enumerate(p.symbols)}}


def clip_x2(f, d):
    out = {**clip_fund(f, d), "cik_map": f["cik_map"]}
    h = f["hype"].copy()
    later = h["acceptance"] > pd.Timestamp(d)
    h.loc[later, "buzz_delta"] = -h.loc[later, "buzz_delta"] * 7
    h.loc[later, "inv_growth"] = -h.loc[later, "inv_growth"]
    out["hype"] = h
    return out


def test_hype_flags_top_decile_and_below_median():
    d = pd.DatetimeIndex(["2018-06-29"])
    names = [f"N{i}" for i in range(20)]
    acc = pd.Timestamp("2018-03-01 17:00")
    delta = list(range(20))                              # N18, N19 = top decile (pct > 0.9)
    growth = [0.0] * 18 + [-1.0, 1.0]                    # N18 below median, N19 above
    hype = pd.DataFrame({"cik": range(20), "accession": names, "filing_date": acc.normalize(), "acceptance": acc,
                         "buzz_delta": delta, "inv_growth": growth})
    cm = {n: [i] for i, n in enumerate(names)}
    fl = hype_flags(d, names, hype, cm, pd.DataFrame(True, index=d, columns=names))
    assert fl.iloc[0][fl.iloc[0]].index.tolist() == ["N18"]
    # flag life: gone 365 days after availability
    late = pd.DatetimeIndex(["2019-03-04"])
    assert not hype_flags(late, names, hype, cm, pd.DataFrame(True, index=late, columns=names)).any().any()
    # a non-positive Δ is never "hot" even in the top decile
    neg = hype.assign(buzz_delta=[-100.0 + i for i in range(20)])
    assert not hype_flags(d, names, neg, cm, pd.DataFrame(True, index=d, columns=names)).any().any()


def test_hype_veto_no_lookahead_and_never_holds_flagged():
    p, f = synthetic()
    f = x2_fund(p, f)
    strat = QualityCoreHypeVeto(top_n=3, exit_rank=6, top_q=0.2)
    w = strat.decision_weights(p, f)
    fl = strat.flags(p, f).reindex(w.index)
    assert fl.to_numpy().any() and not ((w > 0) & fl).to_numpy().any()
    base = QualityCore(top_n=3, exit_rank=6).decision_weights(p, f)
    assert ((base > 0) & fl).to_numpy().any()          # A1 would have held some of them
    check_no_lookahead(strat, p, fundamentals=f, truncate_fundamentals=clip_x2, n_dates=6)


def test_group_spread_sign():
    idx = pd.bdate_range("2016-01-04", "2017-12-29")
    cols = [f"S{k}" for k in range(20)]
    drift = np.where(np.arange(20) < 4, -0.002, 0.001)
    opens = pd.DataFrame(50 * np.exp(np.cumsum(np.tile(drift, (len(idx), 1)), axis=0)), index=idx, columns=cols)
    flags = pd.DataFrame(np.tile(np.arange(20) < 4, (len(idx), 1)), index=idx, columns=cols)
    g = group_spread(flags, flags | True, opens)
    assert (g["spread"] < 0).all() and (g["n_flagged"] == 4).all() and (g["n_other"] == 16).all()


# ====================================================================== X3 opportunistic insiders
def with_spy(p):
    def add(df, col):
        out = df.copy()
        out["SPY"] = p.benchmark[col]
        return out
    uni = p.universe.copy()
    uni["SPY"] = False
    return replace(p, open=add(p.open, "open"), high=add(p.high, "high"), low=add(p.low, "low"),
                   close=add(p.close, "close"), volume=add(p.volume, "volume"), universe=uni)


def trades_frame(p, seed=2, n=600):
    rng = np.random.default_rng(seed)
    fd = pd.Timestamp("2016-01-04") + pd.to_timedelta(rng.integers(0, 1400, n), unit="D")
    return pd.DataFrame({"issuer_cik": rng.integers(0, 12, n), "owner_cik": rng.integers(100, 130, n),
                         "filing_date": fd, "code": rng.choice(["P", "P", "S"], n),
                         "plan_10b5_1": rng.random(n) < 0.1, "routine": rng.random(n) < 0.3})


def x3_fund(p):
    return {"opp_trades": opportunistic_trades(trades_frame(p)), "cik_hist": {s: [k] for k, s in enumerate(p.symbols)}}


def clip_x3(f, d):
    t = f["opp_trades"]
    later = t[t["filing_date"] > pd.Timestamp(d)].copy()
    later["owner_cik"] = later["owner_cik"] + 1000          # a different future
    return {**f, "opp_trades": pd.concat([t[t["filing_date"] <= pd.Timestamp(d)], later, later.assign(
        owner_cik=later["owner_cik"] + 5000)])}


def test_opportunistic_trades_filter():
    t = pd.DataFrame({"code": ["P", "P", "P", "S"], "plan_10b5_1": [False, True, False, False],
                      "routine": [False, False, True, False]})
    assert opportunistic_trades(t).index.tolist() == [0]


def test_opp_insider_cluster_weights_hold_three_months_and_rest_spy():
    p, _ = synthetic()
    p = with_spy(p)
    f = x3_fund(p)
    strat = OppInsiderCluster()
    dec = month_end_decisions(p)
    cl = strat._panel(p, f, 30) >= 2
    hold = strat.holdings(p, f)
    assert hold.to_numpy().any() and not hold["SPY"].any()
    k = int(np.argmax(cl.any(axis=1).to_numpy()))
    j = cl.columns[cl.iloc[k].to_numpy()][0]
    elig = p.universe.reindex(dec)
    for h in range(3):                                         # held for 3 decisions while a member
        if k + h < len(dec) and elig.iloc[k + h][j]:
            assert hold.iloc[k + h][j]
    w = strat.weights(p, f).loc[dec]
    assert np.allclose(w.sum(axis=1), 1.0) and (w.drop(columns="SPY") <= 0.10 + 1e-12).all().all()
    assert (w["SPY"] >= -1e-12).all() and (w["SPY"] == 1.0).any()
    check_no_lookahead(strat, p, fundamentals=f, truncate_fundamentals=clip_x3, n_dates=6)


def test_opp_insider_cluster_needs_spy_column():
    p, _ = synthetic()
    with pytest.raises(KeyError):
        OppInsiderCluster().weights(p, x3_fund(p))
