"""Expected-range bands (monitor/bands.py) and the committed config/expected_bands.json."""
from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from alpha_bot.monitor import bands as B

ROOT = Path(__file__).resolve().parents[1]


# ===================================================================== bootstrap pieces
def test_stationary_indices_shape_range_and_block_length():
    rng = np.random.default_rng(1)
    idx = B.stationary_indices(1000, 252, 400, 21, rng)
    assert idx.shape == (400, 252) and idx.min() >= 0 and idx.max() < 1000
    cont = ((idx[:, 1:] - idx[:, :-1]) % 1000 == 1).mean()
    assert 1 - 1 / 21 - 0.02 < cont < 1 - 1 / 21 + 0.02      # P(continue) = 1 - 1/mean_block
    assert B.stationary_indices(10, 1, 3, 21, rng).shape == (3, 1)


def test_path_metrics_definitions():
    r = np.array([[0.10, -0.20, 0.05], [0.0, 0.0, 0.0]])
    b = np.array([[0.01, 0.01, 0.01], [0.0, 0.0, 0.0]])
    m = B.path_metrics(r, b, np.ones_like(r) * 0.1, np.ones_like(r) * 0.5)
    assert m["return"][0] == pytest.approx(1.1 * 0.8 * 1.05 - 1)
    assert m["drawdown"][0] == pytest.approx(0.8 - 1)          # peak 1.1 → 0.88
    assert m["drawdown"][1] == 0.0 and m["return"][1] == 0.0
    assert m["excess"][0] == pytest.approx(m["return"][0] - (1.01 ** 3 - 1))
    assert m["vol"][0] == pytest.approx(np.std(r[0], ddof=1) * math.sqrt(252))
    assert m["turnover"][0] == pytest.approx(0.3) and m["exposure"][0] == pytest.approx(0.5)


def test_path_metrics_drawdown_counts_a_fall_from_the_start():
    m = B.path_metrics(np.array([[-0.1, 0.05]]))
    assert m["drawdown"][0] == pytest.approx(-0.1)


def _synthetic(n=3000, seed=0):
    rng = np.random.default_rng(seed)
    spy = rng.normal(0.0004, 0.01, n)
    ret = 0.6 * spy + rng.normal(0.0002, 0.004, n)
    idx = pd.bdate_range("2000-01-03", periods=n)
    return pd.DataFrame({"ret": ret, "bench": spy, "turnover": rng.uniform(0, 0.02, n),
                         "exposure": rng.uniform(0.5, 1.0, n)}, index=idx)


def test_fan_entry_grids_are_monotone_and_regime_conditioned():
    e = B.fan_entry(_synthetic(), horizons=(5, 63), n_paths=1500, seed=3)
    assert set(e) == {"5", "63"}
    c = e["63"]
    assert set(c) >= {"spy_terciles", *B.METRICS}
    for m in B.METRICS:
        for k in ("all", *B.REGIMES):
            g = c[m][k]
            assert len(g) == len(B.GRID) and all(x <= y for x, y in zip(g, g[1:], strict=False))
    # a strategy with beta 0.6 returns more in up markets than in down markets
    assert c["return"]["up"][B.GRID.index(50)] > c["return"]["down"][B.GRID.index(50)]
    assert e == B.fan_entry(_synthetic(), horizons=(5, 63), n_paths=1500, seed=3)     # deterministic


def test_fan_entry_without_bench_has_no_regime_or_excess():
    e = B.fan_entry(_synthetic()[["ret"]], horizons=(21,), n_paths=200, regime=True)
    assert "spy_terciles" not in e["21"] and "excess" not in e["21"] and "return" in e["21"]
    assert set(e["21"]["return"]) == {"all"}


# ===================================================================== placement
GRID = [float(p) / 100 for p in B.GRID]       # value = percentile / 100, so placements are easy to read


def test_percentile_of_interpolates_and_clips():
    assert B.percentile_of(0.30, GRID) == pytest.approx(30)
    assert B.percentile_of(0.325, GRID) == pytest.approx(32.5)
    assert B.percentile_of(0.001, GRID) == 0.5 and B.percentile_of(2.0, GRID) == 99.5
    assert B.percentile_of(float("nan"), GRID) is None and B.percentile_of(0.3, []) is None
    tied = [0.0] * 10 + GRID[10:]
    assert B.percentile_of(0.0, tied) == pytest.approx((1 + 45) / 2)    # middle of the tied run


def test_live_metrics_match_path_metrics():
    r = np.array([0.01, -0.03, 0.02, 0.005, -0.01])
    eq = pd.Series(100 * np.r_[1, np.cumprod(1 + r)], index=pd.bdate_range("2026-11-02", periods=6))
    spy = pd.Series(np.r_[1, np.cumprod(1 + r / 2)], index=eq.index)
    live = B.live_metrics(eq, spy, pd.Series([0.1, 0.2]), pd.Series([0.9, 1.0]))
    pm = B.path_metrics(r[None, :], (r / 2)[None, :])
    for k in ("return", "drawdown", "vol", "excess", "spy"):
        assert live[k] == pytest.approx(pm[k][0])
    assert live["turnover"] == pytest.approx(0.3) and live["exposure"] == pytest.approx(0.95)


def _cell():
    up = [g + 0.5 for g in GRID]
    return {"spy_terciles": [-0.01, 0.01], **{m: {"all": GRID, "down": GRID, "flat": GRID, "up": up}
                                              for m in B.METRICS}}


def test_place_uses_the_regime_grid_and_flags_outside_5_95():
    p = B.place({"return": 0.30, "spy": 0.0, "excess": 0.97, "vol": 0.02}, _cell())
    assert p["regime"] == "flat"
    assert p["metrics"]["return"]["pct"] == pytest.approx(30) and not p["metrics"]["return"]["outside"]
    assert p["metrics"]["excess"]["outside"] and p["metrics"]["vol"]["outside"]
    up = B.place({"return": 0.80, "spy": 0.05}, _cell())
    assert up["regime"] == "up" and up["metrics"]["return"]["pct"] == pytest.approx(30)
    assert B.place({"return": 0.8}, _cell())["regime"] is None             # no SPY → unconditional


def test_words():
    assert B.ordinal(30) == "30th" and B.ordinal(21.2) == "21st" and B.ordinal(12) == "12th"
    assert B.ordinal(0.5) == "below the 1st" and B.ordinal(99.5) == "above the 99th"
    assert B.verdict(30) == "normal" and B.verdict(10).startswith("normal (low")
    assert B.verdict(97).startswith("outside")


# ===================================================================== end to end through monitor/combined
def _bands_file(tmp_path: Path, cfg) -> Path:
    cell = _cell()
    slots = {}
    for name, s in cfg.slots.items():
        if s.role == "daylab":
            sleeves = {k: {"horizons": {str(h): {"return": {"all": GRID}, "exposure": {"all": GRID}}
                                        for h in B.HORIZONS}} for k in s.params["sleeves"]}
            slots[name] = {"strategy": "daylab", "kind": "lab", "sleeves": sleeves}
        else:
            slots[name] = {"strategy": s.strategy, "horizons": {str(h): cell for h in B.HORIZONS}}
    p = tmp_path / "bands.json"
    p.write_text(json.dumps({"version": B.BANDS_VERSION, "built": "test", "slots": slots}))
    return p


def _write_slot(root: Path, slot, eq: list[float], start="2026-11-02"):
    days = pd.bdate_range(start, periods=len(eq))
    d = root / "state" / slot.name
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{slot.strategy}.json").write_text(json.dumps(
        {"equity_log": {str(t.date()): v for t, v in zip(days, eq, strict=True)}}))
    rd = root / "reports" / slot.name
    rd.mkdir(parents=True, exist_ok=True)
    for t in days:
        (rd / f"{t.date()}.json").write_text(json.dumps(
            {"mode": "execute", "strategy": slot.strategy, "status": "ok", "fill_date": str(t.date()),
             "plan": {"turnover": 0.05}, "positions": {"SPY": {"weight": 0.6}, "BIL": {"weight": 0.38}}}))
    return days


def test_assess_and_weekly_digest(tmp_path, monkeypatch):
    from alpha_bot.execution.slots import load_slots
    from alpha_bot.monitor import combined

    cfg = load_slots()
    bp = _bands_file(tmp_path, cfg)
    monkeypatch.setattr(B, "BANDS_PATH", bp)
    # slot9 (control) flat; slot1 up 0.3% a day for 6 closes (5 sessions): 1.5% vs a 0..1 grid → ~1.5th pct
    _write_slot(tmp_path, cfg.slots["slot9"], [100.0] * 6)
    _write_slot(tmp_path, cfg.slots["slot1"], list(100 * 1.003 ** np.arange(6)))
    _write_slot(tmp_path, cfg.slots["slot5"], [100, 120, 140, 160, 180, 205.0])
    out = combined.run_combined(tmp_path, cfg, date(2026, 11, 9), weekly="force", write=False)
    h = out["health"]
    a = h["bands"]
    assert a["available"]
    r1 = a["slots"]["slot1"]["rows"]
    assert [r["horizon"] for r in r1] == [5]
    m = r1[0]["metrics"]
    assert r1[0]["regime"] == "flat"                       # control flat → SPY's window return 0
    assert m["return"]["value"] == pytest.approx(1.003 ** 5 - 1)
    assert m["turnover"]["value"] == pytest.approx(0.25)   # 5 sessions × 5% planned, first close excluded
    assert m["exposure"]["value"] == pytest.approx(0.6)    # BIL is cash
    assert m["excess"]["value"] == pytest.approx(m["return"]["value"])
    notes = a["notes"]
    assert notes and all(n["tier"] == "LOG" and n["id"] == "band_outside" for n in notes)
    assert any(n["slot"] == "slot5" and n["metric"] == "return" for n in notes)
    # notes never change the health tier or open an alert
    assert not any("band" in x for x in h["open_alerts"])
    w = out["weekly"]
    assert "## Is each account behaving normally? (expected ranges)" in w
    assert "**slot1** (`spy_voltarget`) is at the" in w and "percentile of what we expected for a flat market" in w
    assert "Notes outside the normal range:" in w
    json.dumps(h)                                          # health.json stays serialisable


def test_lab_band_placement(tmp_path):
    from alpha_bot.execution.slots import load_slots

    cfg = load_slots()
    bands = json.loads(_bands_file(tmp_path, cfg).read_text())
    lab = {"total": {"sessions_decided": 30, "sleeves": {"l1_qqq": {"nights": 9, "avg_paper_bps": 20.0},
                                                         "l2_qqq": {"nights": 30, "avg_paper_bps": None}}}}
    health = {"slots": {"slot4": {"lab": True, "lab_summary": lab}}}
    a = B.assess(tmp_path, cfg, health, bands)
    rows = a["slots"]["slot4"]["rows"]
    assert len(rows) == 1 and rows[0]["sleeve"] == "l1_qqq" and rows[0]["horizon"] == 21
    assert rows[0]["metrics"]["return"]["value"] == pytest.approx(0.018)
    assert rows[0]["metrics"]["exposure"]["value"] == pytest.approx(0.3)
    assert "sleeve `l1_qqq`" in "\n".join(B.render(a))


def test_stale_bands_and_missing_file(tmp_path):
    from alpha_bot.execution.slots import load_slots

    cfg = load_slots()
    bands = {"version": B.BANDS_VERSION, "slots": {"slot1": {"strategy": "something_else", "horizons": {}}}}
    a = B.assess(tmp_path, cfg, {"slots": {"slot1": {}}}, bands)
    assert a["slots"]["slot1"]["stale"]
    assert B.load_bands(tmp_path / "nope.json") is None
    assert "skipped" in "\n".join(B.render(None))


# ===================================================================== the committed band file
def test_committed_bands_cover_every_slot_with_provenance():
    from alpha_bot.backtest import research as R
    from alpha_bot.execution.slots import load_slots

    b = B.load_bands()
    assert b is not None, "config/expected_bands.json missing or wrong version"
    assert b["horizons"] == list(B.HORIZONS) and b["grid"] == list(B.GRID)
    cfg = load_slots()
    t = R.load_trials()
    assert set(b["slots"]) == set(cfg.slots)
    for name, slot in cfg.slots.items():
        e = b["slots"][name]
        assert e["strategy"] == ("daylab" if slot.role == "daylab" else slot.strategy)
        if slot.role == "daylab":
            assert set(e["sleeves"]) == set(slot.params["sleeves"])
            for k, sl in e["sleeves"].items():
                assert sl["sleeve_strategy"] == slot.params["sleeves"][k]["strategy"]
                assert sl["symbol"] == slot.params["sleeves"][k]["symbol"]
                assert sl["period"][1] <= "2022-12-31"
                if isinstance(sl["source"], dict):
                    assert t.loc[sl["source"]["row"], "strategy"] in ("overnight_hold", "overnight_after_selloff")
            continue
        assert e["period"][1] <= "2022-12-31"                       # never 2023+
        for src in e["sources"]:
            # match by returns_hash: row numbers shift when merges renormalize research/trials.csv
            rows = t[t["returns_hash"] == src["returns_hash"]]
            assert len(rows), f"{name}: source {src['returns_hash']} not in the registry"
            assert (rows["period_end"] <= "2022-12-31").all()
        for cell in e["horizons"].values():
            for m, g in cell.items():
                if m == "spy_terciles":
                    continue
                for grid in g.values():
                    assert all(x <= y for x, y in zip(grid, grid[1:], strict=False))
