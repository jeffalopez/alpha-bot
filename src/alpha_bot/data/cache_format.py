"""Cache-format guard for the code-sensitive data caches (review M8).

``data/cache/live`` (monthly universe JSON, the EDGAR inputs store: gzip pickles, pandas pickles) and
``data/cache/daylab`` (pandas pickles of minute bars) travel between Actions runs through ``actions/cache``,
keyed by month and run, NOT by code version. After a rollback (``scripts/rollback_release.sh``) an older
release would restore a cache written by newer code; a format change there could crash or, worse, mislead the
older engine. Pandas pickles are also only readable by a pandas that is not older than the writer's.

So each cache directory carries a marker, ``.cache_format.json``:
``{"kind": "live", "format": 1, "pandas": "3.1", "numpy": "2"}``. ``ensure()`` runs when the data layer opens
the directory (``AlpacaLiveData`` / ``AlpacaLabData``):

- no marker, directory missing or empty: write the marker (a fresh cache);
- no marker but content: a cache from before this guard. Format 1 IS that format, so it is adopted as is;
- marker matches (kind, ``FORMATS[kind]``, the pandas major.minor and numpy major in use): use it;
- anything else (newer or older format, another pandas/numpy, a different kind, an unreadable marker): the
  directory is moved aside to ``<dir>.stale-<UTC time>`` (a sibling, outside the path ``actions/cache`` saves,
  so it is never uploaded again) and an empty cache starts. A rebuild costs one cold run (the EDGAR store:
  ~5-15 min), never a crash or a misread.

**Bump ``FORMATS[kind]``** in the same commit as any change to what a cache file under that directory holds
or how it is named (tests/test_cache_format.py's fingerprint of the writers fails until you do). Pinned
dependencies (requirements.txt, M3) make a pandas/numpy change a deliberate, verified release as well.

Never deletes anything: a directory that looks like a repository or a home folder (``.git``, ``pyproject.toml``)
is refused rather than moved.
"""
from __future__ import annotations

import json
import os
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

MARKER = ".cache_format.json"
FORMATS = {"live": 1, "daylab": 1}


class CacheDirRefused(RuntimeError):
    """The cache directory is not a cache (e.g. a repository root): refuse to adopt or move it."""


def _deps() -> dict[str, str]:
    import numpy
    import pandas

    return {"pandas": ".".join(pandas.__version__.split(".")[:2]), "numpy": numpy.__version__.split(".")[0]}


def wanted(kind: str) -> dict[str, Any]:
    return {"kind": kind, "format": FORMATS[kind], **_deps()}


def _read(path: Path) -> dict[str, Any] | None:
    try:
        d = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def _write(d: Path, marker: dict[str, Any]) -> None:
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / f"{MARKER}.{os.getpid()}.tmp"
    tmp.write_text(json.dumps(marker, sort_keys=True) + "\n")
    tmp.replace(d / MARKER)


def matches(found: dict[str, Any] | None, want: dict[str, Any]) -> bool:
    return isinstance(found, dict) and all(found.get(k) == v for k, v in want.items())


def ensure(cache_dir: Path | str, kind: str, log: Callable[[str], None] | None = print,
           now: datetime | None = None) -> dict[str, Any]:
    """Make ``cache_dir`` a usable cache of ``kind`` for this code. Returns what was done
    (``action``: fresh / adopted / ok / rebuilt, plus ``found`` and ``moved_to``)."""
    log = log or (lambda _m: None)
    d = Path(os.path.expanduser(str(cache_dir)))
    want = wanted(kind)
    if (d / ".git").exists() or (d / "pyproject.toml").exists():
        raise CacheDirRefused(f"{d} looks like a repository, not a {kind} cache directory")
    mpath = d / MARKER
    if not mpath.exists():
        has_content = d.is_dir() and any(p.name != MARKER for p in d.iterdir())
        if has_content and want["format"] != 1:
            found: dict[str, Any] | None = {"kind": kind, "format": 1, "legacy": True}
        else:
            _write(d, want)
            return {"action": "adopted" if has_content else "fresh", "found": None, "moved_to": None}
    else:
        found = _read(mpath)
        if matches(found, want):
            return {"action": "ok", "found": found, "moved_to": None}
    at = (now or datetime.now(UTC)).astimezone(UTC)
    dest = d.with_name(f"{d.name}.stale-{at:%Y%m%dT%H%M%SZ}")
    i = 1
    while dest.exists():
        dest = d.with_name(f"{d.name}.stale-{at:%Y%m%dT%H%M%SZ}-{i}")
        i += 1
    d.rename(dest)
    _write(d, want)
    log(f"[cache-format] {d}: written as {found} but this code reads {want}: moved aside to {dest.name}, "
        "starting an empty cache (one cold rebuild)")
    return {"action": "rebuilt", "found": found, "moved_to": str(dest)}
