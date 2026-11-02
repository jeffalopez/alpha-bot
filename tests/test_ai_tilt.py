"""FWD-AI-1 strategies (strategies/ai_tilt.py), the universe snapshot (data/top100.py) and their config wiring."""
from __future__ import annotations

import json
from datetime import date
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
