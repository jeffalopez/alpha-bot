"""FWD-AI-1 strategies (strategies/ai_tilt.py), the universe snapshot (data/top100.py) and their config wiring."""
from __future__ import annotations

import json
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from alpha_bot.backtest.vector import Panels
from alpha_bot.data import top100 as T
from alpha_bot.research import ai_scores as A
from alpha_bot.strategies.ai_tilt import AiTiltTop100, Top100CapWeight
from alpha_bot.strategies.signal import check_no_lookahead

ROOT = Path(__file__).resolve().parents[1]
NAMES = [("AAA", 1, 400.0), ("BBB", 2, 300.0), ("CCC", 3, 200.0), ("DDD", 4, 100.0)]


def snap_dir(tmp_path: Path, day: str = "2026-10-30") -> Path:
    df = pd.DataFrame([{"rank": i + 1, "ticker": t, "cik": c, "company": t, "shares_outstanding": m,
                        "shares_source": "dei", "shares_asof": "2026-10-01", "close": 1.0, "market_cap": m}
                       for i, (t, c, m) in enumerate(NAMES)])
    d = tmp_path / "universe"
    T.write_snapshot(df, d / f"top100_us_{day}.csv", date.fromisoformat(day), 10, pd.Timestamp("2026-11-02"))
    return d


def panels(start="2026-10-01", end="2027-01-29", seed=0) -> Panels:
    idx = pd.bdate_range(start, end)
    rng = np.random.default_rng(seed)
    close = pd.DataFrame(np.exp(np.cumsum(rng.normal(0, 0.01, (len(idx), len(NAMES))), axis=0)) * 100,
                         index=idx, columns=[n[0] for n in NAMES])
    p = Panels(open=close, high=close, low=close, close=close, volume=close * 0 + 1e6)
    p.meta["calendar"] = idx
    return p


def score(cik, accession, accepted, scored_at, g=2, conf=1.0):
    return {"schema": A.SCHEMA, "rubric_version": "1.0", "model_id": "m", "scored_at": scored_at, "ticker": "X",
            "cik": cik, "accession": accession, "form": "8-K", "kind": "earnings_release", "filed": accepted[:10],
            "accepted": accepted, "text_sha256": "b" * 64, "sections_used": ["results"],
            "scores": {"guidance_change": g, "risks_materializing": -g, "promises_kept": g,
                       "balance_sheet_stress": -g, "surprise_vs_prior_tone": g},
            "confidence": conf, "rationale": "Results section says so.", "citations": ["results"]}


def test_capweight_monthly_rows_and_cap(tmp_path):
    p = panels()
    s = Top100CapWeight(universe_dir=str(snap_dir(tmp_path)), max_weight=0.35)
    W = s.weights(p)
    assert np.allclose(W.sum(axis=1).loc["2026-10-30":], 1.0)
    assert (W.loc["2026-10-01":"2026-10-29"] == 0).all().all()      # before the snapshot: no universe yet
    assert W.max().max() <= 0.35 + 1e-12
    d = pd.Timestamp("2026-11-30")
    drift = p.close.loc[d] / p.close.loc["2026-10-30"]
    raw = pd.Series([m for _, _, m in NAMES], index=W.columns) * drift
    raw = raw / raw.sum()
    assert W.loc[d, "DDD"] > raw["DDD"]                             # capped excess goes to the small names
    assert (W.loc["2026-12-01":"2026-12-30"] == W.loc[d]).all().all()   # held between month-ends
    check_no_lookahead(s, p, dates=pd.DatetimeIndex(["2026-11-30", "2026-12-31"]))


def test_a_dead_top100_name_drops_out_of_both_books_without_stalling(tmp_path):
    """The virtual runner leaves a name with no bars (max_missing) out of the window entirely: benchmark and tilt
    must then weight the rest, fully invested, with the dead name absent from both (2026-11-18 plumbing fix)."""
    u = str(snap_dir(tmp_path))
    full = panels()
    cols = [c for c in full.close.columns if c != "CCC"]
    p = Panels(**{k: getattr(full, k)[cols] for k in ("open", "high", "low", "close", "volume")})
    p.meta["calendar"] = full.meta["calendar"]
    d = pd.Timestamp("2026-11-30")
    for strat in (Top100CapWeight(universe_dir=u, max_weight=1.0),           # 3 toy names: the 10% cap would bind
                  AiTiltTop100(universe_dir=u, scores_dir=str(tmp_path / "none"), max_weight=1.0)):
        W = strat.weights(p)
        assert "CCC" not in W.columns or (W["CCC"].fillna(0) == 0).all()
        assert np.isclose(W.loc[d].sum(), 1.0)


def test_tilt_equals_benchmark_without_scores(tmp_path):
    u = str(snap_dir(tmp_path))
    p = panels()
    b = Top100CapWeight(universe_dir=u).weights(p)
    t = AiTiltTop100(universe_dir=u, scores_dir=str(tmp_path / "none")).weights(p)
    pd.testing.assert_frame_equal(b, t)


def test_tilt_uses_only_scores_known_before_the_decision(tmp_path):
    u = str(snap_dir(tmp_path))
    sd = tmp_path / "scores"
    sd.mkdir()
    rows = [score(4, "0000000004-26-000001", "2026-11-10T20:00:00Z", "2026-11-11T23:00:00Z", g=2),
            score(1, "0000000001-26-000001", "2026-11-10T20:00:00Z", "2026-11-11T23:00:00Z", g=-2),
            score(2, "0000000002-26-000001", "2026-11-29T20:00:00Z", "2026-11-30T23:00:00Z", g=2)]   # too late
    (sd / "2026-11-11.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\nnot json\n")
    p = panels()
    b = Top100CapWeight(universe_dir=u, max_weight=1.0).weights(p)
    s = AiTiltTop100(universe_dir=u, scores_dir=str(sd), max_weight=1.0)
    t = s.weights(p)
    d = pd.Timestamp("2026-11-30")
    sig = s.signal(d.date())
    assert set(sig) == {1, 4} and sig[4] == pytest.approx(1.0) and sig[1] == pytest.approx(-1.0)
    ratio = (t.loc[d] / b.loc[d])
    assert ratio["DDD"] > 1 > ratio["AAA"] and ratio["DDD"] / ratio["AAA"] == pytest.approx(1.5 / 0.5)
    assert ratio["BBB"] == pytest.approx(ratio["CCC"])               # unscored / not-yet-known = neutral
    assert np.allclose(t.loc["2026-10-30"], b.loc["2026-10-30"])    # before any score
    assert np.isclose(t.loc[d].sum(), 1.0)
    check_no_lookahead(s, p, dates=pd.DatetimeIndex(["2026-11-30", "2026-12-31"]))


def test_newer_snapshot_is_used_from_its_date(tmp_path):
    d = snap_dir(tmp_path)
    df = T.read_snapshot(next(d.glob("*.csv")))
    df = df[df["ticker"] != "DDD"]
    T.write_snapshot(df, d / "top100_us_2026-12-31.csv", date(2026, 12, 31), 10, pd.Timestamp("2027-01-02"))
    W = Top100CapWeight(universe_dir=str(d), max_weight=1.0).weights(panels())
    assert W.loc["2026-11-30", "DDD"] > 0 and W.loc["2026-12-31", "DDD"] == 0


def test_virtual_adapter_runs_and_trades_monthly(tmp_path):
    from alpha_bot.execution.live import LiveConfig, load_live_strategy

    u = str(snap_dir(tmp_path))
    p = panels()
    bars = {s: pd.DataFrame({c: p.close[s] for c in ("open", "high", "low", "close", "volume")})
            for s in p.symbols}
    bars["SPY"] = bars["AAA"]
    cfg = LiveConfig(strategy="ai_tilt_top100", params={"universe_dir": u, "max_weight": 1.0},
                     symbols=[n[0] for n in NAMES], lookback_sessions=130)
    ad = load_live_strategy("ai_tilt_top100", cfg.params, cfg)
    cal = p.index
    d1 = ad.decide(bars, cfg.symbols, pd.Timestamp("2026-11-30"), cal, "SPY")
    d2 = ad.decide(bars, cfg.symbols, pd.Timestamp("2026-12-01"), cal, "SPY")
    assert d1.is_decision_day and not d2.is_decision_day
    assert d1.weights == d2.weights and sum(d1.weights.values()) == pytest.approx(1.0)


# ------------------------------------------------------------------ top100 builder
def facts(dei=None, dil=None, form="10-Q", filed="2026-10-20"):
    f = {"facts": {"dei": {}, "us-gaap": {"Revenues": {"units": {"USD": [{"form": form, "filed": filed}]}}}}}
    if dei:
        f["facts"]["dei"]["EntityCommonStockSharesOutstanding"] = {"units": {"shares": dei}}
    if dil:
        f["facts"]["us-gaap"]["WeightedAverageNumberOfDilutedSharesOutstanding"] = {"units": {"shares": dil}}
    return f


def test_top100_build_ranks_domestic_filers(tmp_path):
    fx = {
        1: facts(dei=[{"end": "2026-10-15", "val": 10, "accn": "a2", "filed": "2026-10-20"},
                      {"end": "2026-07-15", "val": 99, "accn": "a1", "filed": "2026-07-20"}]),
        2: facts(dil=[{"start": "2026-07-01", "end": "2026-09-30", "val": 50, "form": "10-Q", "filed": "2026-10-25"},
                      {"start": "2025-10-01", "end": "2026-09-30", "val": 77, "form": "10-K", "filed": "2026-10-25"}]),
        3: facts(dei=[{"end": "2026-10-15", "val": 1000, "accn": "x", "filed": "2026-10-20"}], form="20-F"),
        4: facts(dei=[{"end": "2026-11-15", "val": 5, "accn": "late", "filed": "2026-11-20"}]),   # filed after asof
        1067983: facts(dei=[{"end": "2026-10-15", "val": 2, "accn": "b", "filed": "2026-10-20"}]),
    }
    cands = T.candidates({"0": {"ticker": "AAA", "cik_str": 1, "title": "A"},
                          "1": {"ticker": "AAA-W", "cik_str": 1, "title": "A"},
                          "2": {"ticker": "BRK-B", "cik_str": 1067983, "title": "B"},
                          "3": {"ticker": "CCC", "cik_str": 2, "title": "C"},
                          "4": {"ticker": "FOR", "cik_str": 3, "title": "F"},
                          "5": {"ticker": "LATE", "cik_str": 4, "title": "L"}}, 10)
    assert [c[0] for c in cands] == ["AAA", "BRK.B", "CCC", "FOR", "LATE"]
    log: list[str] = []
    df = T.build(cands, fx.__getitem__, lambda syms, d: {s: 10.0 for s in syms}, date(2026, 10, 30), n=3,
                 log=log.append)
    assert list(df["ticker"]) == ["BRK.B", "CCC", "AAA"]         # 2×1500, 50 (quarterly diluted), 10 (latest dei)
    assert list(df["rank"]) == [1, 2, 3]
    assert df.loc[df.ticker == "CCC", "shares_source"].item() == "diluted_wavg_q"
    assert any("FOR" in m for m in log) and any("LATE" in m for m in log)
    out = tmp_path / "top100_us_2026-10-30.csv"
    T.write_snapshot(df, out, date(2026, 10, 30), 10, pd.Timestamp("2026-11-02"))
    assert out.read_text().startswith("# Top-3")
    pd.testing.assert_frame_equal(T.read_snapshot(out), df, check_dtype=False)
    assert T.snapshot_date(out) == date(2026, 10, 30)


# ------------------------------------------------------------------ committed files and config
def test_committed_snapshot_and_config_agree():
    snaps = T.snapshots()
    assert snaps, "research/universe/top100_us_*.csv missing"
    first = T.read_snapshot(snaps[0])
    assert len(first) == 100 and first["cik"].is_unique and first["ticker"].is_unique
    assert (first["market_cap"].diff().dropna() <= 0).all()
    cfg = yaml.safe_load((ROOT / "config" / "paper_slots.yml").read_text())["virtual"]["strategies"]
    union = set().union(*(set(T.read_snapshot(p)["ticker"]) for p in snaps))
    for name in ("top100_capweight", "ai_tilt_top100"):
        e = cfg[name]
        assert e["strategy"] == name
        assert set(e["symbols"]) >= union, f"{name}: symbols missing {sorted(union - set(e['symbols']))}"
    assert cfg["top100_capweight"]["symbols"] == cfg["ai_tilt_top100"]["symbols"]
    assert cfg["ai_tilt_top100"]["params"].get("tilt", 0.5) == 0.5      # prereg §4.4
    assert AiTiltTop100.default_params["tilt"] == 0.5
    assert AiTiltTop100.default_params["half_life_days"] == 91.0
    assert AiTiltTop100.default_params["score_scale"] == 1.0
    assert AiTiltTop100.default_params["max_weight"] == 0.10


# ------------------------------------------------------------------ FWD-AI-2 (forward_ai_analyst_2026-11-02_v2.md)
def _scores(tmp_path: Path, rows: list[dict]) -> str:
    sd = tmp_path / "scores"
    sd.mkdir(exist_ok=True)
    (sd / "2026-11-11.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return str(sd)


def test_next400_uses_its_own_snapshots_and_only_earnings_rows(tmp_path):
    from alpha_bot.strategies.ai_tilt import SCORES_DIR_NEXT400, AiTiltNext400, Next400CapWeight

    u = snap_dir(tmp_path)                                         # a top100_us file: must be ignored
    df = T.read_snapshot(next(u.glob("*.csv")))
    df = df[df.ticker != "AAA"].copy()
    df["rank"] = range(101, 101 + len(df))
    T.write_snapshot(df, u / "next400_us_2026-10-30.csv", date(2026, 10, 30), 10, pd.Timestamp("2026-11-02"),
                     excluded="/abs/path/top100_us_2026-10-30.csv")
    head = (u / "next400_us_2026-10-30.csv").read_text()
    assert "Next-3 (ranks 101-103" in head and "research/universe/top100_us_2026-10-30.csv" in head
    assert "/abs/" not in head
    p = panels()
    W = Next400CapWeight(universe_dir=str(u), max_weight=1.0).weights(p)
    assert (W["AAA"] == 0).all() and np.allclose(W.sum(axis=1).loc["2026-10-30":], 1.0)
    q = score(4, "0000000004-26-000002", "2026-11-10T20:00:00Z", "2026-11-11T23:00:00Z", g=2)
    q.update(form="10-Q", kind="10-Q")                             # next-400 scope: earnings releases only
    er = score(2, "0000000002-26-000001", "2026-11-10T20:00:00Z", "2026-11-11T23:00:00Z", g=2)
    s = AiTiltNext400(universe_dir=str(u), scores_dir=_scores(tmp_path, [q, er]), max_weight=1.0)
    assert set(s.signal(date(2026, 11, 30))) == {2}
    t = s.weights(p)
    d = pd.Timestamp("2026-11-30")
    ratio = t.loc[d] / W.loc[d]
    assert ratio["BBB"] / ratio["DDD"] == pytest.approx(1.5) and ratio["CCC"] == pytest.approx(ratio["DDD"])
    assert s._default_scores_dir() == SCORES_DIR_NEXT400 and SCORES_DIR_NEXT400.name == "ai_scores_next400"
    assert AiTiltTop100()._default_scores_dir() is None            # v1 still reads research/ai_scores/
    check_no_lookahead(s, p, dates=pd.DatetimeIndex(["2026-11-30", "2026-12-31"]))


def test_h3_averages_the_last_three_month_end_signals(tmp_path):
    from alpha_bot.strategies.ai_tilt import AiTiltTop100H3

    u = str(snap_dir(tmp_path))
    rows = [score(4, "0000000004-26-000001", "2026-11-10T20:00:00Z", "2026-11-11T23:00:00Z", g=2),
            score(1, "0000000001-26-000001", "2026-11-10T20:00:00Z", "2026-11-11T23:00:00Z", g=-2)]
    sd = _scores(tmp_path, rows)
    p = panels(start="2026-08-03", end="2027-03-31")
    b = Top100CapWeight(universe_dir=u, max_weight=1.0).weights(p)
    v1 = AiTiltTop100(universe_dir=u, scores_dir=sd, max_weight=1.0)
    h3 = AiTiltTop100H3(universe_dir=u, scores_dir=sd, max_weight=1.0)
    t = h3.weights(p)
    for d, n_known in (("2026-11-30", 1), ("2026-12-31", 2), ("2027-01-29", 3)):
        dd = pd.Timestamp(d)
        decs = h3.decisions_up_to(dd.date(), 3)
        assert len(decs) == 3 and decs[-1] == dd.date()
        assert sum(x > date(2026, 11, 11) for x in decs) == n_known
        s4 = np.mean([v1.signal(x).get(4, 0.0) for x in decs])
        assert s4 == pytest.approx(n_known / 3)
        r = t.loc[dd] / b.loc[dd]
        assert r["DDD"] / r["AAA"] == pytest.approx((1 + 0.5 * s4) / (1 - 0.5 * s4))
        assert r["BBB"] == pytest.approx(r["CCC"])
    check_no_lookahead(h3, p, dates=pd.DatetimeIndex(["2026-11-30", "2026-12-31", "2027-01-29"]))


def test_quintile_legs_and_floor(tmp_path):
    from alpha_bot.strategies.ai_tilt import AiQuintileTop100

    u = str(snap_dir(tmp_path))
    rows = [score(c, f"000000000{c}-26-000001", "2026-11-10T20:00:00Z", "2026-11-11T23:00:00Z", g=g)
            for c, g in ((1, -1), (2, 2), (3, 1), (4, -2))]
    sd = _scores(tmp_path, rows)
    p = panels()
    d = pd.Timestamp("2026-11-30")
    top = AiQuintileTop100(universe_dir=u, scores_dir=sd, leg="top", min_scored=4, quantile=0.5).weights(p)
    bot = AiQuintileTop100(universe_dir=u, scores_dir=sd, leg="bottom", min_scored=4, quantile=0.5).weights(p)
    assert top.loc[d].to_dict() == {"AAA": 0.0, "BBB": 0.5, "CCC": 0.5, "DDD": 0.0}
    assert bot.loc[d].to_dict() == {"AAA": 0.5, "BBB": 0.0, "CCC": 0.0, "DDD": 0.5}
    floor = AiQuintileTop100(universe_dir=u, scores_dir=sd, leg="top").weights(p)     # 4 scored < 50: EW all
    assert np.allclose(floor.loc[d], 0.25) and np.allclose(floor.loc["2026-10-30"], 0.25)
    with pytest.raises(ValueError):
        AiQuintileTop100(leg="long")
    check_no_lookahead(AiQuintileTop100(universe_dir=u, scores_dir=sd, min_scored=4, quantile=0.5), p,
                       dates=pd.DatetimeIndex(["2026-11-30", "2026-12-31"]))


def test_fwd_ai2_committed_snapshot_and_config_agree():
    nxt = T.snapshots(prefix="next400_us")
    assert nxt, "research/universe/next400_us_*.csv missing"
    first = T.read_snapshot(nxt[0])
    assert len(first) == 400 and first["cik"].is_unique and first["ticker"].is_unique
    assert list(first["rank"]) == list(range(101, 501)) and (first["market_cap"].diff().dropna() <= 0).all()
    for p in nxt:                                                  # disjoint from the same-date top-100 file
        same = [q for q in T.snapshots() if T.snapshot_date(q) == T.snapshot_date(p)]
        assert same and not set(T.read_snapshot(p)["cik"]) & set(T.read_snapshot(same[0])["cik"])
    cfg = yaml.safe_load((ROOT / "config" / "paper_slots.yml").read_text())["virtual"]["strategies"]
    union = set().union(*(set(T.read_snapshot(p)["ticker"]) for p in nxt))
    for name in ("next400_capweight", "ai_tilt_next400"):
        e = cfg[name]
        assert e["strategy"] == name and e["params"] == {} and e["start"] == "2026-11-30"
        assert set(e["symbols"]) >= union, f"{name}: symbols missing {sorted(union - set(e['symbols']))}"
    assert cfg["next400_capweight"]["symbols"] == cfg["ai_tilt_next400"]["symbols"]
    assert cfg["next400_capweight"]["max_missing"] == cfg["ai_tilt_next400"]["max_missing"] == 8
    for name, strat, params in (("ai_tilt_top100_h3", "ai_tilt_top100_h3", {}),
                                ("ai_q5_top100", "ai_quintile_top100", {"leg": "top"}),
                                ("ai_q1_top100", "ai_quintile_top100", {"leg": "bottom"})):
        e = cfg[name]
        assert (e["strategy"], e["params"], e["start"]) == (strat, params, "2026-11-30")
        assert e["symbols"] == cfg["top100_capweight"]["symbols"] and e["max_missing"] == 5
    assert cfg["top100_capweight"]["params"] == cfg["ai_tilt_top100"]["params"] == {}     # v1 rules untouched
    # plumbing only (2026-11-18): benchmark and tilt tolerate the same ≤ 5 dead names, so a delisting can't stall v1
    assert cfg["top100_capweight"]["max_missing"] == cfg["ai_tilt_top100"]["max_missing"] == 5
    assert cfg["ai_tilt_top100"]["start"] == "2026-10-30"


# ------------------------------------------------------------------ top100 / next400 pairing (v2 prereg §4.1)
def _pair_inputs(k: int = 8):
    tickers = {str(i): {"ticker": f"T{i}", "cik_str": i + 1, "title": f"C{i}"} for i in range(k)}
    fx = {i + 1: facts(dei=[{"end": "2026-10-15", "val": 100 - i, "accn": "a", "filed": "2026-10-20"}])
          for i in range(k)}
    return tickers, fx.__getitem__, (lambda syms, d: {s: 10.0 for s in syms})


def test_build_pair_writes_both_files_paired(tmp_path):
    tickers, fo, px = _pair_inputs(150)
    tp, np_ = T.build_pair(tickers, fo, px, date(2026, 10, 30), tmp_path, candidates_top=150, candidates_next=150,
                           n_next=40, built=datetime(2026, 11, 2, tzinfo=UTC), log=lambda m: None)
    assert (tp.name, np_.name) == ("top100_us_2026-10-30.csv", "next40_us_2026-10-30.csv")
    top, nxt = T.read_snapshot(tp), T.read_snapshot(np_)
    assert len(top) == 100 and list(nxt["rank"]) == list(range(101, 141))
    assert not set(top["cik"]) & set(nxt["cik"])
    assert "--exclude research/universe/top100_us_2026-10-30.csv" in np_.read_text()
    assert T.pairing_problems(tmp_path, nxt="next40_us") == []


def test_pairing_problems_fail_loudly_on_divergence(tmp_path):
    tickers, fo, px = _pair_inputs(150)
    T.build_pair(tickers, fo, px, date(2026, 10, 30), tmp_path, candidates_top=150, candidates_next=150, n_next=40,
                 log=lambda m: None)
    # a later top-100 refresh without its next-N: unpaired
    top = T.read_snapshot(tmp_path / "top100_us_2026-10-30.csv")
    T.write_snapshot(top, tmp_path / "top100_us_2027-01-29.csv", date(2027, 1, 29), 150, datetime(2027, 2, 1))
    probs = T.pairing_problems(tmp_path, nxt="next40_us")
    assert len(probs) == 1 and "top100_us_2027-01-29.csv: no next40_us_2027-01-29.csv" in probs[0]
    # a next-N built against the wrong (older) top-100, overlapping and misnumbered
    bad = top.iloc[90:].copy()
    T.write_snapshot(bad, tmp_path / "next40_us_2027-01-29.csv", date(2027, 1, 29), 150, datetime(2027, 2, 1),
                     excluded="top100_us_2026-10-30.csv")
    probs = T.pairing_problems(tmp_path, nxt="next40_us")
    assert any("header does not record --exclude research/universe/top100_us_2027-01-29.csv" in m for m in probs)
    assert any("CIK(s) also in top100_us_2027-01-29.csv" in m for m in probs)
    assert any("ranks are not 101.." in m for m in probs)
    # an orphan next-N
    (tmp_path / "top100_us_2027-01-29.csv").unlink()
    assert any("no top100_us_2027-01-29.csv it could exclude" in m for m in T.pairing_problems(tmp_path,
                                                                                                nxt="next40_us"))


def test_cap_order_warning_flags_names_above_the_top100_floor():
    top = pd.DataFrame({"market_cap": [5e11, 1.2e11]})
    nxt = pd.DataFrame({"ticker": ["ONC", "ADP"], "rank": [101, 102], "market_cap": [5.47e11, 1.1e11]})
    w = T.cap_order_warnings(top, nxt)
    assert len(w) == 1 and w[0].startswith("ONC (rank 101)")


def test_committed_top100_and_next400_snapshots_are_paired():
    """v2 prereg §4.1: every top100_us refresh lands with its next400_us (same close, --exclude, disjoint)."""
    assert T.pairing_problems() == [], "run python -m alpha_bot.data.top100 --asof <date> (writes both files)"
    assert T.main(["--check"]) == 0


def test_ads_issuers_are_valued_per_ads_not_per_ordinary_share():
    """2026-12-28: BeOne Medicines (ONC, CIK 1651308) reports ordinary shares, its US line is an ADS of 13: valued
    13x too high and ranked 101 in next400_us_2026-10-30.csv. The ratio now applies to every future build."""
    from alpha_bot.data import top100
    assert top100.CLASS_RATIO[1651308] == pytest.approx(1 / 13)
    assert top100.CLASS_RATIO[1067983] == 1500.0
