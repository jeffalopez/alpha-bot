"""Persistent engine state (one JSON file per strategy), written atomically.

The broker is the source of truth for positions and orders. The state holds what the engine
needs to *check* the broker and run the shadow test:

- ``baseline``: share counts believed held after all known fills;
- ``pending``: orders the last run intended to submit (recorded *before* submission, so a crash
  mid-run never loses track of an order);
- ``last_target`` / ``decisions``: targets per fill day (repair and the simulator);
- ``start`` / ``equity_log``: paper equity at each close, for the comparison with SPY and the simulator;
- ``mismatch``: the consecutive-reconciliation-failure counter;
- ``alerts``: the most recent alerts.

Writes go to ``<file>.tmp`` and then ``os.replace``, so a crash never leaves a half-written file.
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
from typing import Any

STATE_VERSION = 1
MAX_ALERTS = 100


def new_state(strategy: str, params: dict) -> dict[str, Any]:
    return {"version": STATE_VERSION, "strategy": strategy, "params": params, "start": None,
            "last_completed": None, "baseline": None, "pending": None, "last_target": None, "decisions": [],
            "equity_log": {}, "shadow_fills": [], "mismatch": None, "alerts": [], "runs": 0}


def state_path(state_dir: Path, strategy: str) -> Path:
    return Path(state_dir) / f"{strategy}.json"


def load_state(path: Path, strategy: str, params: dict) -> dict[str, Any]:
    if not path.exists():
        return new_state(strategy, params)
    s = json.loads(path.read_text())
    if s.get("version") != STATE_VERSION:
        raise ValueError(f"state {path} has version {s.get('version')}, expected {STATE_VERSION}")
    if s.get("strategy") != strategy:
        raise ValueError(f"state {path} belongs to strategy {s.get('strategy')!r}, not {strategy!r}")
    return s


def save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    state = copy.deepcopy(state)
    state["alerts"] = state.get("alerts", [])[-MAX_ALERTS:]
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(state, indent=1, sort_keys=True, default=str))
    os.replace(tmp, path)
