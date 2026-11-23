"""Flag files shared by the monitor (writer) and the live engine (reader), in the state dir.

- ``HALT_SAFE``: freeze new orders and hold positions. The engine still runs reconciliation, data
  checks and validation (so the monitor can see the trigger clear), but submits nothing.
- ``DEGRADE``: same effect on the engine (skip the rebalance, retry later). It differs only in how
  the monitor clears it (after 1 clean check instead of 2) and in the health colour (yellow, not red).
- ``CIRCUIT_BREAKER``: the LIVE account's catastrophic circuit breaker tripped (execution/circuit_breaker.py). Same
  effect on the engine as HALT_SAFE; written and cleared only by the live engine's automatic re-check, never by
  the monitor. Paper state dirs never have it.
- ``RESYNC``: a session had no completed run (missed or late). The next run trades toward the
  current target even if it isn't a rebalance day (reason ``resume``), then the engine deletes it.

Each flag is a small JSON file (``{"since", "alerts", "set_by"}``). An unreadable flag still holds:
when in doubt, don't trade.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

HALT_FILE = "HALT_SAFE"
DEGRADE_FILE = "DEGRADE"
RESYNC_FILE = "RESYNC"
BREAKER_FILE = "CIRCUIT_BREAKER"
HOLD_FILES = (("CIRCUIT_BREAKER", BREAKER_FILE), ("HALT_SAFE", HALT_FILE), ("DEGRADE", DEGRADE_FILE))


def _read(p: Path) -> dict[str, Any]:
    try:
        v = json.loads(p.read_text() or "{}")
        return v if isinstance(v, dict) else {}
    except (OSError, ValueError):
        return {}


def read_hold(state_dir: Path | str) -> dict[str, Any] | None:
    """The strongest active hold flag, or None. CIRCUIT_BREAKER (live only) wins over HALT_SAFE over DEGRADE."""
    for tier, name in HOLD_FILES:
        p = Path(state_dir) / name
        if p.exists():
            info = _read(p)
            return {"tier": tier, "alerts": list(info.get("alerts", [])), "since": info.get("since")}
    return None


def write_flag(state_dir: Path | str, name: str, payload: dict[str, Any]) -> Path:
    p = Path(state_dir) / name
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=1, sort_keys=True, default=str))
    os.replace(tmp, p)
    return p


def remove_flag(state_dir: Path | str, name: str) -> bool:
    p = Path(state_dir) / name
    if p.exists():
        p.unlink()
        return True
    return False


def resync_requested(state_dir: Path | str) -> bool:
    return (Path(state_dir) / RESYNC_FILE).exists()


def request_resync(state_dir: Path | str, reason: str, session: str) -> Path:
    return write_flag(state_dir, RESYNC_FILE, {"reason": reason, "session": session,
                                               "set_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                                               "set_by": "monitor"})


def clear_resync(state_dir: Path | str) -> bool:
    return remove_flag(state_dir, RESYNC_FILE)
