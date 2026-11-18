"""scripts/gate_power.py (gap G3): a tiny offline configuration on a synthetic market."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "gate_power.py"


@pytest.fixture(scope="module")
def gp():
    spec = importlib.util.spec_from_file_location("gate_power_script", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod      # dataclasses resolve their module by name
    spec.loader.exec_module(mod)
    yield mod
    sys.modules.pop(spec.name, None)


def _market(n: int = 400, seed: int = 1) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return np.column_stack([rng.normal(0.0004, 0.011, n), np.full(n, 0.0001)])


def _run(gp, cells, reps=24, edges=(0.0, 40.0)):
    markets = {c.horizon: _market() for c in cells}
    return gp.run(cells, markets, reps=reps, n_boot=99, edges=edges, workers=1, chunk=10)


def test_huge_edge_passes_and_zero_edge_rarely(gp):
    cell = gp.Cell("toy", 0.04, 1, "one", 0.9, True)
    rows = {r["edge_pp"]: r for r in _run(gp, [cell])}
    assert rows[40.0]["spa"] == 1.0 and rows[40.0]["spa_vm"] == 1.0 and rows[40.0]["standard"] == 1.0
    assert rows[0.0]["spa"] <= 0.35
    assert rows[0.0]["reps"] == 24 and abs(rows[40.0]["ir"] - 10.0) < 1e-12


def test_deterministic_and_family_modes(gp):
    cells = [gp.Cell("toy", 0.04, 3, "one", 0.9), gp.Cell("toy", 0.04, 3, "all", 0.9)]
    a, b = _run(gp, cells, reps=12), _run(gp, cells, reps=12)
    assert a == b
    one = next(r for r in a if r["mode"] == "one" and r["edge_pp"] == 40.0)
    assert one["spa"] == 1.0 and "spa_vm" not in one


def test_simulate_shapes_and_te(gp):
    cell = gp.Cell("toy", 0.05, 4, "one", 0.5)
    m, rf, noise = gp.simulate(_market(5000), cell, np.random.default_rng(3))
    assert m.shape == rf.shape == (5000,) and noise.shape == (5000, 4)
    te = noise.std(axis=0) * np.sqrt(gp.DAYS)
    assert np.all(np.abs(te - 0.05) < 0.01)
    c = np.corrcoef(noise.T)[0, 1]
    assert 0.35 < c < 0.65


def test_analytic_power_and_holdout_guard(gp):
    assert abs(gp.analytic_power(0.0, 0.04, 1764) - 0.10) < 1e-9
    assert 0.2 < gp.analytic_power(1.0, 0.04, 1764) < 0.35
    with pytest.raises(ValueError, match="holdout"):
        gp.load_market("spy", "2016-01-01", "2023-01-03")


def test_tables_render(gp):
    cell = gp.Cell("toy", 0.04, 1, "one", 0.9, True)
    rows = _run(gp, [cell], reps=10)
    meta = {"run_at": "t", "reps": {"toy": 10}, "n_boot": 99, "base_seed": 1, "git_sha": "x"}
    md = gp.tables(rows, meta)
    assert "## A." in md and "## B." in md and "| toy | 4% | +40.0 |" in md
