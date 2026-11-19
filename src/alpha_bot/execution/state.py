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

**Schema version** (the ``version`` field, = ``STATE_VERSION``). Trading runs the verified release
(``last-green``, ops/release.py), and a rollback can put OLDER code in front of state that NEWER code wrote:

- state with a newer ``version`` than this code knows -> ``StateSchemaNewer``: the engine refuses to trade
  (status error; on execute runs also a ``HALT_SAFE`` flag ``state_schema_newer`` with the reason) and never
  rewrites the file. It is never read with the old meaning.
- state with an older ``version`` is upgraded in memory by ``MIGRATIONS`` (one step per version), so newer
  code always reads what older code wrote; a version with no migration path is refused.
- A change to what a field MEANS, or a new field older code would drop or misuse, must bump ``STATE_VERSION``
  and add its migration in the same commit (tests/test_release.py drills both directions).
"""
from __future__ import annotations

import copy
import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

STATE_VERSION = 1
MAX_ALERTS = 100
SCHEMA_FLAG_ALERT = "state_schema_newer"
UNREADABLE_HINT = "Restore the last good version from paper-reports history (git log -p -- <file>)"

# {from_version: upgrade(state) -> state at from_version + 1}. Empty while the schema has one version.
MIGRATIONS: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] = {}


class StateUnreadable(ValueError):
    """A state / ledger file is truncated, corrupt or not a JSON object. Restore policy (decided 2026-11-18): the
    engine fails CLOSED and restoring stays MANUAL. Writes are atomic, so a bad file came from outside the engine
    (a bad merge or edit on paper-reports), where "the previous version" is ambiguous and may be several runs
    stale; the state holds what the engine already submitted and reconciled, so it is never guessed. The run
    errors before any broker order (the monitor raises ``run_error`` + ``records_unreadable``) and the bad file
    is never overwritten. Fix: ``git log -p -- <file>`` on paper-reports and restore the last good version."""


def read_json_object(path: Path, what: str = "state") -> dict[str, Any]:
    """``path`` parsed as a JSON object, or `StateUnreadable` (never a raw JSONDecodeError)."""
    try:
        v = json.loads(path.read_text())
    except (OSError, ValueError) as e:            # ValueError includes JSONDecodeError and UnicodeDecodeError
        raise StateUnreadable(f"{what} {path} is unreadable ({type(e).__name__}: {e}); not overwritten. "
                              f"{UNREADABLE_HINT}") from e
    if not isinstance(v, dict):
        raise StateUnreadable(f"{what} {path} is not a JSON object ({type(v).__name__}); not overwritten. "
                              f"{UNREADABLE_HINT}")
    return v


class StateSchemaNewer(ValueError):
    """The state was written by newer code (higher schema version) than this engine: never read or rewrite it."""


def upgrade(s: dict[str, Any], path: Path | str = "state", current: int = STATE_VERSION,
            migrations: dict[int, Callable[[dict[str, Any]], dict[str, Any]]] | None = None) -> dict[str, Any]:
    """Bring a state dict to schema ``current``: newer -> StateSchemaNewer, older -> step-wise migration."""
    migrations = MIGRATIONS if migrations is None else migrations
    v = s.get("version") if isinstance(s, dict) else None
    if not isinstance(v, int) or isinstance(v, bool):
        raise ValueError(f"state {path} has version {v!r}, expected {current}")
    if v > current:
        raise StateSchemaNewer(f"state {path} has schema version {v}, newer than this code's {current}: written by "
                               "a newer release (rollback?). Refusing to read or trade on it; roll forward, or add "
                               "a down-migration")
    while v < current:
        if v not in migrations:
            raise ValueError(f"state {path} has version {v}, expected {current} (no migration from {v})")
        s = migrations[v](copy.deepcopy(s))
        v += 1
        s["version"] = v
    return s


def new_state(strategy: str, params: dict) -> dict[str, Any]:
    return {"version": STATE_VERSION, "strategy": strategy, "params": params, "start": None,
            "last_completed": None, "baseline": None, "pending": None, "last_target": None, "decisions": [],
            "equity_log": {}, "shadow_fills": [], "mismatch": None, "alerts": [], "runs": 0}


def state_path(state_dir: Path, strategy: str) -> Path:
    return Path(state_dir) / f"{strategy}.json"


def load_state(path: Path, strategy: str, params: dict) -> dict[str, Any]:
    if not path.exists():
        return new_state(strategy, params)
    s = upgrade(read_json_object(path), path)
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
