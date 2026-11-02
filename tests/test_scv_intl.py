"""Offline tests for scripts/scv_intl.py (SCV-INTL), synthetic data only."""
import importlib.util
import math
from pathlib import Path

import numpy as np
import pandas as pd


def _mod():
    path = Path(__file__).resolve().parents[1] / "scripts" / "scv_intl.py"
    spec = importlib.util.spec_from_file_location("scv_intl", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _st(x):
    return {"cagr_excess": x}


def test_bars_need_every_condition():
    m = _mod()
    good = {"europe": _st(0.01), "japan": _st(0.005), "asia_pacific_ex_japan": _st(-0.002),
            "north_america": _st(0.004), "developed_ex_us": _st(0.006)}
    assert m.bars(good, {"t": 2.1})["VERDICT"] == "PASS"
    assert m.bars(good, {"t": 1.9})["VERDICT"] == "FAIL"                                  # B2
    assert m.bars({**good, "japan": _st(-0.001)}, {"t": 3})["VERDICT"] == "FAIL"          # B1: 2 of 4
    assert m.bars({**good, "asia_pacific_ex_japan": _st(-0.011)}, {"t": 3})["VERDICT"] == "FAIL"  # B3
    assert m.bars({**good, "developed_ex_us": _st(0.0)}, {"t": 3})["VERDICT"] == "FAIL"   # B4


def test_pooled_t_is_on_the_average_difference():
    m = _mod()
    idx = pd.date_range("1990-07-31", periods=120, freq="ME")
    rng = np.random.default_rng(0)
    paths = {}
    for r in m.DISJOINT:
        ret = pd.Series(rng.normal(0.01, 0.04, len(idx)), index=idx)
        noise = pd.Series(rng.normal(0.0, 0.0001, len(idx)), index=idx)
        paths[r] = pd.DataFrame({"ret": ret + 0.001 + noise, "bench": ret})    # ~0.1%/month edge
    p = m.pooled(paths, m.DISJOINT)
    assert p["n"] == 120 and math.isclose(p["ann_diff"], 0.012, rel_tol=0.02)
    assert p["t"] > 100


def test_simulate_clips_to_window():
    m = _mod()
    idx = pd.date_range("1989-01-31", "2024-12-31", freq="ME")
    s = pd.Series(0.01, index=idx)
    p = m.simulate(s, s, m.START, m.END)
    assert p.index.min() == m.START and p.index.max() == m.END
