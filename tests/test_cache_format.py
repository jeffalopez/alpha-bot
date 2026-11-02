"""M8: code-sensitive caches carry a format marker; an older release never reads a newer-format cache."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path

import pytest

from alpha_bot.data import cache_format as CF

SRC = Path(__file__).resolve().parents[1] / "src" / "alpha_bot" / "data"
NOW = datetime(2026, 11, 2, 12, 0, tzinfo=UTC)

# Modules whose serialization lines define what a cache directory holds. The fingerprint covers only the lines
# that name, write or read a cache file (not the logic), so ordinary edits don't trip it.
WRITERS = {"live": ["live.py", "live_inputs.py", "live_13d.py", "form4_live.py", "stock_inputs.py"],
           "daylab": ["daylab_data.py"]}
SERIAL = re.compile(r"to_pickle|read_pickle|pickle\.|_dump\(|_load\(|write_text|write_bytes|read_text|read_bytes"
                    r"|_atomic_write|_write_json|\.json\"|\.pkl|\.parquet|\.gz\"|_VERSION\s*=|VERSION\s*=")
# kind -> (FORMATS[kind] it was recorded at, fingerprint). Update the pair when you bump FORMATS.
RECORDED = {"live": (1, "8eff57082940d4fd"), "daylab": (1, "6cd726f0643db626")}


def fingerprint(kind: str) -> str:
    h = hashlib.sha256()
    for name in WRITERS[kind]:
        p = SRC / name
        if not p.exists():
            continue
        h.update(name.encode())
        for line in p.read_text().splitlines():
            if SERIAL.search(line):
                h.update(line.strip().encode() + b"\n")
    return h.hexdigest()[:16]


@pytest.mark.parametrize("kind", sorted(CF.FORMATS))
def test_a_cache_format_change_bumps_the_format(kind):
    fmt, fp = RECORDED[kind]
    got = fingerprint(kind)
    assert CF.FORMATS[kind] >= fmt
    if CF.FORMATS[kind] == fmt:
        assert got == fp, (
            f"the {kind} cache writers changed (fingerprint {got}, recorded {fp}). If what a cache file holds or "
            f"how it is named changed, bump cache_format.FORMATS[{kind!r}] (an older release then rebuilds instead "
            f"of misreading it) and record (new format, {got!r}) here; if not (a comment, a rename of a local), "
            f"just record {got!r}.")


def test_fresh_dir_gets_a_marker(tmp_path):
    d = tmp_path / "live"
    r = CF.ensure(d, "live", log=None)
    assert r["action"] == "fresh"
    m = json.loads((d / CF.MARKER).read_text())
    assert m == CF.wanted("live") and m["format"] == CF.FORMATS["live"] and "pandas" in m and "numpy" in m
    assert CF.ensure(d, "live", log=None)["action"] == "ok"


def test_a_cache_from_before_the_guard_is_format_1_and_adopted(tmp_path):
    d = tmp_path / "live"
    (d / "edgar").mkdir(parents=True)
    (d / "universe_top500_2026-10-30.json").write_text("[]")
    assert CF.ensure(d, "live", log=None)["action"] == "adopted"
    assert (d / "universe_top500_2026-10-30.json").exists()


def test_a_newer_format_is_moved_aside_never_read(tmp_path, monkeypatch):
    d = tmp_path / "live"
    d.mkdir()
    (d / "universe_top500_2026-10-30.json").write_text('{"new": "format"}')
    (d / CF.MARKER).write_text(json.dumps({**CF.wanted("live"), "format": CF.FORMATS["live"] + 1}))
    logs = []
    r = CF.ensure(d, "live", log=logs.append, now=NOW)
    assert r["action"] == "rebuilt" and Path(r["moved_to"]).name == "live.stale-20261102T120000Z"
    assert sorted(p.name for p in d.iterdir()) == [CF.MARKER]                  # empty cache: rebuilt cold
    assert (Path(r["moved_to"]) / "universe_top500_2026-10-30.json").exists()  # moved, never deleted
    assert "moved aside" in logs[0]
    # a second crossing on the same second still never overwrites the first stale copy
    (d / CF.MARKER).write_text(json.dumps({**CF.wanted("live"), "format": 99}))
    r2 = CF.ensure(d, "live", log=None, now=NOW)
    assert Path(r2["moved_to"]).name == "live.stale-20261102T120000Z-1"


@pytest.mark.parametrize("change", [{"format": 0}, {"pandas": "1.5"}, {"numpy": "1"}, {"kind": "daylab"}])
def test_any_mismatch_rebuilds(tmp_path, change):
    d = tmp_path / "c"
    d.mkdir()
    (d / CF.MARKER).write_text(json.dumps({**CF.wanted("live"), **change}))
    assert CF.ensure(d, "live", log=None, now=NOW)["action"] == "rebuilt"


def test_an_unreadable_marker_rebuilds(tmp_path):
    d = tmp_path / "c"
    d.mkdir()
    (d / CF.MARKER).write_text("{trunc")
    assert CF.ensure(d, "live", log=None, now=NOW)["action"] == "rebuilt"


def test_a_legacy_cache_is_rebuilt_once_the_format_moves_past_1(tmp_path, monkeypatch):
    monkeypatch.setitem(CF.FORMATS, "live", 2)
    d = tmp_path / "live"
    d.mkdir()
    (d / "x.json").write_text("[]")
    r = CF.ensure(d, "live", log=None, now=NOW)
    assert r["action"] == "rebuilt" and r["found"]["legacy"] is True


def test_a_repository_is_never_adopted_or_moved(tmp_path):
    (tmp_path / "pyproject.toml").write_text("")
    with pytest.raises(CF.CacheDirRefused):
        CF.ensure(tmp_path, "live", log=None)
    assert not (tmp_path / CF.MARKER).exists()


def test_the_data_layer_checks_the_format_when_it_opens_a_cache(tmp_path):
    from types import SimpleNamespace

    from alpha_bot.data.daylab_data import AlpacaLabData
    from alpha_bot.data.live import AlpacaLiveData

    s = SimpleNamespace(api_key="k", secret_key="s")
    AlpacaLiveData(s, cache_dir=tmp_path / "live", log=None)
    AlpacaLabData(s, cache_dir=tmp_path / "daylab", log=None)
    assert json.loads((tmp_path / "live" / CF.MARKER).read_text())["kind"] == "live"
    assert json.loads((tmp_path / "daylab" / CF.MARKER).read_text())["kind"] == "daylab"
    (tmp_path / "live" / CF.MARKER).write_text(json.dumps({**CF.wanted("live"), "format": 99}))
    AlpacaLiveData(s, cache_dir=tmp_path / "live", log=None)
    assert any(p.name.startswith("live.stale-") for p in tmp_path.iterdir())
