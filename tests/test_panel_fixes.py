"""Offline tests for the `dq1` research-panel data fixes (`data/panel_fixes.py`), one fixture per defect class
found by research/results/data_crosscheck_2026-11.md:

1. ticker handoff after a cash merger (BHVN 2022-10-04);
2. late off-exchange print used as the daily close (EWA 2019-03-06, SPY 2020-03-12);
3. spin-off ignored by the adjusted bars (PFE/VTRS 2020-11-17, BGC/NMRK 2018-12-03; UHAL.B distribution);
4. stock dividend with a wrong factor (SAN 2020-11-12 +58.5%);
plus the decision rules, the end-to-end `fix_universe` and the `load_universe(fixes=...)` switch. No network."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from alpha_bot.backtest.vector import Panels
from alpha_bot.data import panel_fixes as pf
from alpha_bot.data import universe
from alpha_bot.data.universe import UniverseData

CAL = pd.bdate_range("2022-08-01", "2023-01-31")


def _walk(n: int, start: float, seed: int, vol: float = 0.01) -> np.ndarray:
    r = np.random.default_rng(seed).normal(0, vol, n)
    return start * np.exp(np.cumsum(r))


def _ud(close: pd.DataFrame, raw: pd.DataFrame | None = None) -> UniverseData:
    raw = close.copy() if raw is None else raw
    fields = {"open": close.copy(), "high": close * 1.01, "low": close * 0.99, "close": close.copy(),
              "volume": close * 0 + 1e6}
    uni = close.notna()
    bench = pd.DataFrame({k: close.iloc[:, 0] for k in ("open", "high", "low", "close")}).assign(volume=1e6)
    me = universe.month_end_sessions(close.index)
    membership = pd.DataFrame(True, index=me, columns=close.columns)
    ranks = pd.DataFrame(1000.0, index=me, columns=close.columns)
    return UniverseData(panels=Panels(**fields, universe=uni, benchmark=bench, meta={"benchmark_source": "x"}),
                        raw_close=raw, membership=membership, info={"n": 2000, "end": "2023-01-31"}, ranks=ranks)


# ------------------------------------------------------------------ 1. ticker handoff
def _bhvn():
    d = pd.Timestamp("2022-10-04")
    px = pd.Series(_walk(len(CAL), 148.0, 1, 0.002), index=CAL)
    px[CAL >= d] = _walk(int((CAL >= d).sum()), 8.1, 2, 0.03)       # new Biohaven Ltd at ~$8
    return pd.DataFrame({"SPY": _walk(len(CAL), 400, 0), "BHVN": px}, index=CAL), d


def test_handoff_cut_after_cash_merger():
    close, d = _bhvn()
    acts = [{"type": "cash_merger", "acquiree_symbol": "BHVN", "effective_date": "2022-10-03", "rate": 148.5}]
    hand = pf.handoffs_from_actions(acts)
    assert hand == [("BHVN", pd.Timestamp("2022-10-03"), "cash_merger → ?")]
    cuts = pf.handoff_cuts(close, close, hand)
    assert cuts == [("BHVN", d, "cash_merger → ?")]
    ud = _ud(close)
    out, fixes, _ = pf.fix_universe(ud, acts, {}, lambda s, x: None, log=lambda m: None)
    old = "BHVN~20221003"
    c = out.panels.close
    assert c[old].last_valid_index() == pd.Timestamp("2022-10-03") and c[old].first_valid_index() == CAL[0]
    assert c["BHVN"].first_valid_index() == d
    r = c.pct_change(fill_method=None)
    assert r["BHVN"].abs().max() < 0.5 and r[old].abs().max() < 0.5        # no fake −94.5% day left
    # the new security joins the universe only from the first month-end after the cut
    u = out.panels.universe
    assert not u.loc[d:"2022-10-28", "BHVN"].any() and u.loc["2022-10-31":, "BHVN"].all()
    assert u.loc[:"2022-10-03", old].all() and not u.loc[d:, old].any()
    assert out.ranks[old].loc["2022-09-30"] == 1000 and np.isnan(out.ranks["BHVN"].loc["2022-09-30"])
    assert [f.kind for f in fixes] == ["handoff"]
    assert "BHVN" in ud.panels.close.columns and old not in ud.panels.close.columns   # input untouched


def test_rename_of_the_same_security_is_not_cut():
    close, _ = _bhvn()
    close["ABC"] = _walk(len(CAL), 50, 3)
    hand = [("ABC", pd.Timestamp("2022-10-03"), "name_change → ABCD")]
    assert pf.handoff_cuts(close, close, hand) == []
    # nor is a merger whose ticker stops trading (the normal case)
    close.loc["2022-10-04":, "ABC"] = np.nan
    assert pf.handoff_cuts(close, close, [("ABC", pd.Timestamp("2022-10-03"), "cash_merger")]) == []


# ------------------------------------------------------------------ 2. late off-exchange prints
def _refs(raw: pd.DataFrame, noise: float, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    return {d: pd.DataFrame({"ref_close": row.dropna() * np.exp(rng.normal(0, noise, row.notna().sum()))})
            for d, row in raw.iterrows()}


def test_late_print_close_is_replaced_when_yahoo_confirms():
    raw = pd.DataFrame({"EWA": _walk(len(CAL), 21.4, 4), "SPY": _walk(len(CAL), 400, 5)}, index=CAL)
    refs = _refs(raw, 0.0005)
    yahoo = {s: raw[s] * 0.97 for s in raw.columns}          # Yahoo: official closes, split basis differs by 3%
    bad_day = pd.Timestamp("2022-09-07")
    raw_bad = raw.copy()
    raw_bad.loc[bad_day, "EWA"] *= 1.099                    # TRF print 10% off, as EWA 2019-03-06
    cands = pf.close_repairs(raw_bad, refs)
    assert list(zip(cands.instrument, cands.date, strict=True)) == [("EWA", bad_day)]
    rep = pf._confirmed(cands, raw_bad, yahoo)
    assert len(rep) == 1 and rep.ref_close.iloc[0] == pytest.approx(raw.at[bad_day, "EWA"])  # official close
    assert pf._confirmed(cands, raw_bad, None).empty         # no second source, no repair
    adj = raw_bad * 0.9                                    # adjusted = raw × a dividend factor
    fields = {"open": adj, "high": adj * 1.12, "low": adj * 0.98, "close": adj}
    f2, rc2, fixes = pf.apply_close_repairs(fields, raw_bad, rep)
    assert f2["close"].at[bad_day, "EWA"] == pytest.approx(0.9 * raw.at[bad_day, "EWA"])
    assert rc2.at[bad_day, "EWA"] == pytest.approx(raw.at[bad_day, "EWA"])
    assert f2["close"].drop(index=bad_day).equals(adj.drop(index=bad_day))
    assert fixes[0].kind == "close" and fixes[0].before == pytest.approx(0.099, abs=0.002)
    assert fields["close"].at[bad_day, "EWA"] == adj.at[bad_day, "EWA"]       # input untouched


def test_genuine_closing_auction_move_is_kept():
    """BIIB 2016-12-19: the official close (278.77, = Yahoo) is 1.9% above the last minutes; minute bars miss
    the closing print, so the screen flags it, and Yahoo's agreement with the daily close keeps it."""
    raw = pd.DataFrame({"BIIB": _walk(len(CAL), 278, 11)}, index=CAL)
    refs = _refs(raw, 0.0003)
    d = CAL[60]
    refs[d] = pd.DataFrame({"ref_close": [raw.at[d, "BIIB"] / 1.019], "auction_close": [raw.at[d, "BIIB"] / 1.014]},
                           index=["BIIB"])
    cands = pf.close_repairs(raw, refs)
    assert list(cands.date) == [d]
    conf = pf.confirm_close_repairs(cands, raw, {"BIIB": raw["BIIB"]})
    assert not conf.confirmed.any()
    # the auction minute counts as a reference: a daily close equal to it is not even a candidate
    refs[d] = pd.DataFrame({"ref_close": [raw.at[d, "BIIB"] / 1.019], "auction_close": [raw.at[d, "BIIB"]]},
                           index=["BIIB"])
    assert pf.close_repairs(raw, refs).empty
    # a Yahoo series that is a different security (ratio not stable) confirms nothing
    other = pd.Series(_walk(len(CAL), 50, 12, 0.05), index=CAL)
    assert not pf.confirm_close_repairs(cands, raw, {"BIIB": other}).confirmed.any()


def test_thin_name_auction_moves_are_not_repaired():
    """A thin name whose close routinely sits 0.5-1% off the last minutes is not screened; only an outlier
    beyond 6x its own median gap becomes a candidate."""
    raw = pd.DataFrame({"THIN": _walk(len(CAL), 12, 6, 0.03)}, index=CAL)
    refs = _refs(raw, 0.006, seed=1)                      # median |gap| ~ 0.4%
    assert pf.close_repairs(raw, refs).empty
    raw.iloc[50, 0] *= 1.08
    rep = pf.close_repairs(raw, refs)
    assert list(rep.date) == [CAL[50]]


def test_reference_from_bars_uses_the_session_close_time():
    close_time = pd.Timestamp("2020-03-12 16:00").tz_localize(pf.NY)       # EDT: 20:00 UTC
    bars = [{"t": "2020-03-12T19:58:00Z", "c": 249.01, "v": 1}, {"t": "2020-03-12T19:59:00Z", "c": 248.10, "v": 1},
            {"t": "2020-03-12T20:00:00Z", "c": 248.17, "v": 9}, {"t": "2020-03-12T20:07:00Z", "c": 255.24, "v": 1}]
    ref = pf.reference_from_bars(bars, close_time)
    assert ref["ref_close"] == 248.10 and ref["ref_minute"] == "15:59" and ref["auction_close"] == 248.17
    half = pd.Timestamp("2019-11-29 13:00").tz_localize(pf.NY)               # early close
    bars = [{"t": "2019-11-29T17:59:00Z", "c": 10.0}, {"t": "2019-11-29T20:59:00Z", "c": 11.0}]
    assert pf.reference_from_bars(bars, half)["ref_close"] == 10.0
    assert pf.reference_from_bars([{"t": "2019-11-29T17:40:00Z", "c": 9.0}], half) is None   # > 5 min stale
    cal = pf.session_closes([{"date": "2019-11-29", "open": "09:30", "close": "13:00"}])
    assert cal[pd.Timestamp("2019-11-29")] == half


# ------------------------------------------------------------------ 3./4. distributions
def _dist_panel(sym: str, d: pd.Timestamp, raw_move: float, adj_move: float) -> tuple[pd.DataFrame, pd.DataFrame]:
    raw = pd.Series(_walk(len(CAL), 40.0, 7, 0.005), index=CAL)
    i = CAL.get_loc(d)
    raw.iloc[i:] *= (1 + raw_move) / (raw.iloc[i] / raw.iloc[i - 1])
    adj = raw.copy()
    adj.iloc[:i] *= (1 + raw_move) / (1 + adj_move)      # vendor factor: adjusted ex-date return = adj_move
    return pd.DataFrame({sym: adj}), pd.DataFrame({sym: raw})


def test_ignored_spinoff_is_applied_from_the_feed():
    d = pd.Timestamp("2022-11-17")
    adj, raw = _dist_panel("PFE", d, -0.0346, -0.0346)                  # adjusted = raw: spin-off ignored
    acts = [{"type": "spin_off", "source_symbol": "PFE", "new_symbol": "VTRS", "ex_date": "2022-11-17",
             "new_rate": 0.124079, "source_rate": 1}]
    ev = pf.events_from_actions(acts)
    p_prev, p_ex = raw.at[CAL[CAL.get_loc(d) - 1], "PFE"], raw.at[d, "PFE"]
    s = 16.34 * p_prev / 40.0                                          # spin-off worth ~5% of the parent
    items, audit = pf.distribution_fixes(adj, raw, ev, lambda sym, x: s if (sym, x) == ("VTRS", d) else None)
    target = (p_ex + 0.124079 * s) / p_prev - 1
    assert audit[0]["decision"] == "fix" and audit[0]["target"] == pytest.approx(target)
    fixed = pf.apply_multipliers({"close": adj}, items)["close"]["PFE"]
    assert fixed.pct_change()[d] == pytest.approx(target)
    assert fixed.iloc[-1] == adj["PFE"].iloc[-1]                          # last price unchanged
    other = fixed.index[1:].drop(d)
    assert np.allclose(fixed.pct_change()[other], adj["PFE"].pct_change()[other])   # every other day unchanged


def test_known_list_spinoff_and_share_class_distribution():
    """BGC/NMRK −38% and UHAL's 9 UHAL.B per share are not in the feed: the hand list applies them."""
    names = {p for p, *_ in pf.KNOWN_SPINOFFS}
    assert {"BGC", "UHAL", "MRK", "IBM", "XLF"} <= names
    d = pd.Timestamp("2022-11-10")
    adj, raw = _dist_panel("UHAL", d, -0.899, -0.899)
    ev = [e for e in pf.known_events() if e.symbol == "UHAL"]
    p_prev = raw.at[CAL[CAL.get_loc(d) - 1], "UHAL"]
    s = p_prev * 0.9 / 9 * 1.01                                       # UHAL.B ~ 1/9 of the old price
    items, audit = pf.distribution_fixes(adj, raw, ev, lambda sym, x: s if sym == "UHAL.B" else None)
    assert audit[0]["decision"] == "fix"
    fixed = pf.apply_multipliers({"close": adj}, items)["close"]["UHAL"]
    assert abs(fixed.pct_change()[d]) < 0.05


def test_wrong_stock_dividend_factor_is_corrected():
    d = pd.Timestamp("2022-11-14")
    adj, raw = _dist_panel("SAN", d, -0.059, 0.585)                    # SAN 2020-11-12: +58.5% fake day
    acts = [{"type": "stock_dividend", "symbol": "SAN", "ex_date": "2022-11-14", "rate": 1.04348}]
    items, audit = pf.distribution_fixes(adj, raw, pf.events_from_actions(acts), lambda s, x: None)
    fixed = pf.apply_multipliers({"close": adj}, items)["close"]["SAN"]
    assert fixed.pct_change()[d] == pytest.approx((1 - 0.059) * 1.04348 - 1)
    assert items[0][3].kind == "stock_dividend"
    # a correct factor is kept
    adj2, raw2 = _dist_panel("SAN", d, -0.059, (1 - 0.059) * 1.04348 - 1)
    _, audit2 = pf.distribution_fixes(adj2, raw2, pf.events_from_actions(acts), lambda s, x: None)
    assert audit2[0]["decision"] == "keep"


def test_decision_rules():
    sp = pf.Event("spin_off", "X", pd.Timestamp("2022-01-03"), 0.5, "Y")
    # vendor adjusted the spin-off, within 5% of our target → keep (spin-off price is a judgment call)
    assert pf.decide_distribution(sp, 0.011, -0.065, 0.028, 0.093)[0] == "keep"
    # vendor ignored it → 1% tolerance → fix
    assert pf.decide_distribution(sp, -0.035, -0.035, 0.02, 0.055)[0] == "fix"
    # no raw drop although 3.5% was distributed → wrong date/rate → rejected
    assert pf.decide_distribution(sp, -0.005, -0.005, 0.03, 0.035)[0] == "rejected"
    # implausible corrected return → rejected
    assert pf.decide_distribution(sp, -0.2, -0.2, 0.28, 0.6)[0] == "rejected"
    # no rate-based target: Yahoo ratio if checked, else rejected
    assert pf.decide_distribution(sp, -0.18, -0.18, None, None)[0] == "rejected"
    sp.yahoo_ret = 0.006
    dec, used, note = pf.decide_distribution(sp, -0.178, -0.183, None, None)
    assert dec == "fix" and used == 0.006 and note.startswith("Yahoo ratio")


def test_events_are_limited_to_dev_and_parsed():
    acts = pf.parse_actions({"corporate_actions": {
        "spin_offs": [{"source_symbol": "A", "new_symbol": "B", "ex_date": "2023-02-01", "new_rate": 1,
                       "source_rate": 1}],
        "stock_dividends": [{"symbol": "C", "ex_date": "2021-03-04", "rate": 0.03}],
        "cash_mergers": [{"acquiree_symbol": "D", "effective_date": "2024-01-02"}]}})
    assert {a["type"] for a in acts} == {"spin_off", "stock_dividend", "cash_merger"}
    ev = pf.events_from_actions(acts)
    assert [(e.symbol, e.rate) for e in ev] == [("C", 1.03)]               # 2023 spin-off dropped; rate normalized
    assert pf.handoffs_from_actions(acts) == []                               # 2024 merger dropped
    assert all(pd.Timestamp(d) <= pf.FIX_END for _, d, *_ in pf.KNOWN_SPINOFFS)


def test_fix_universe_ignores_post_dev_events_and_keeps_input():
    idx = pd.bdate_range("2022-10-03", "2023-03-31")
    raw = pd.DataFrame({"SPY": _walk(len(idx), 400, 8), "Z": _walk(len(idx), 30, 9)}, index=idx)
    i = idx.get_loc(pd.Timestamp("2023-02-01"))
    raw.iloc[i:, 1] *= 0.7                                           # an unadjusted spin-off in the holdout
    ud = _ud(raw.copy(), raw.copy())
    acts = [{"type": "spin_off", "source_symbol": "Z", "new_symbol": "Q", "ex_date": "2023-02-01",
             "new_rate": 1, "source_rate": 1}]
    refs = {d: pd.DataFrame({"ref_close": raw.loc[d]}) for d in idx}
    out, fixes, audit = pf.fix_universe(ud, acts, refs, lambda s, d: 9.0, bench_raw_close=raw["SPY"],
                                        log=lambda m: None)
    assert fixes == [] and audit.empty
    pd.testing.assert_frame_equal(out.panels.close, ud.panels.close)
    assert out.panels.meta["data_fixes"] == pf.FIX_VERSION and out.info["fix_version"] == pf.FIX_VERSION


# ------------------------------------------------------------------ cache switch
def test_load_universe_prefers_the_fixed_copy(tmp_path, capsys):
    pd.to_pickle("orig", tmp_path / "universe_top5v2_2026-10-30.pkl")
    assert universe.load_universe(5, cache_dir=tmp_path, tag="v2") == "orig"        # no fixed copy yet
    assert "data-fixed" in capsys.readouterr().out
    with pytest.raises(FileNotFoundError):
        universe.load_universe(5, cache_dir=tmp_path, tag="v2", fixes="dq1")
    pd.to_pickle("fixed", tmp_path / f"universe_top5v2{pf.FIX_VERSION}_2026-10-30.pkl")
    assert universe.load_universe(5, cache_dir=tmp_path, tag="v2") == "fixed"
    assert universe.load_universe(5, cache_dir=tmp_path, tag="v2", fixes=None) == "orig"
    assert universe.load_universe(5, cache_dir=tmp_path, tag="v2", end=pd.Timestamp("2026-10-30").date()) == "fixed"
    # the untagged glob never picks a tagged or fixed build
    pd.to_pickle("v1", tmp_path / "universe_top5_2026-10-30.pkl")
    assert universe.load_universe(5, cache_dir=tmp_path, fixes=None) == "v1"


def test_fix_bars_applies_the_yahoo_ratio_to_an_etf_spinoff():
    """XLF 2016-09-19: Alpaca ignores the XLRE in-kind distribution (−17.8%); no rate is listed, so the
    hand-list entry uses Yahoo's ex-date return."""
    idx = pd.bdate_range("2016-08-01", "2016-10-31")
    raw = pd.DataFrame({"close": _walk(len(idx), 23.7, 10, 0.008)}, index=idx)
    d = pd.Timestamp("2016-09-19")
    i = idx.get_loc(d)
    raw.iloc[i:, 0] *= (1 - 0.183) / (raw.iloc[i, 0] / raw.iloc[i - 1, 0])
    raw = raw.assign(open=raw["close"], high=raw["close"], low=raw["close"], volume=1e7)
    adj = raw.copy()
    fixed, fixes = pf.fix_bars("XLF", adj, raw, [], {}, lambda s, x: None, yahoo_ret={"2016-09-19": 0.006})
    assert fixed["close"].pct_change()[d] == pytest.approx(0.006)
    assert [f.kind for f in fixes] == ["spin_off"] and fixes[0].source == "yahoo"
    assert adj["close"].pct_change()[d] == pytest.approx(-0.183)          # input untouched
    # without the Yahoo ratio nothing is guessed
    _, fixes = pf.fix_bars("XLF", adj, raw, [], {}, lambda s, x: None)
    assert [f.kind for f in fixes] == ["rejected"]


def test_rerun_remap_touches_only_new_handoff_pieces():
    """Frozen inputs stay frozen: an older `X~` piece without signals keeps none; only the cut's old piece
    inherits its parent's signal, up to its last date."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import rerun_data_fixes as X

    idx = pd.date_range("2022-01-31", periods=12, freq="ME")
    sig = {"gp": pd.DataFrame({"BHVN": np.arange(12.0), "MON": 1.0}, index=idx)}
    info = {"data_fixes": [{"kind": "handoff", "detail": "cut: BHVN~20221003 ends 2022-10-03; cash_merger → ?"},
                           {"kind": "close", "detail": "raw close 1 → official close 2"}]}
    new = X.handoff_pieces(type("U", (), {"info": info})())
    assert new == ["BHVN~20221003"]
    out = X.remap_signals(sig, new)["gp"]
    assert "MON~20180607" not in out.columns
    assert out["BHVN~20221003"].loc[:"2022-09-30"].tolist() == list(np.arange(9.0))
    assert out["BHVN~20221003"].loc["2022-10-31":].isna().all()
    assert out["BHVN"].equals(sig["gp"]["BHVN"])
