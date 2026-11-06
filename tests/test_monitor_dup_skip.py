"""monitor.yml's scheduled-duplicate skip (2026-11-06; budget RED from ~12 billed min/weekday of duplicate monitors).

GitHub's 21:30 UTC cron fires hours late, after the cloud dispatcher's on-time run already monitored the day. The
inline step `dup` must skip ONLY on positive evidence that today's monitor completed after the close, and fail open
otherwise. The step's own shell is run here against a throwaway paper-reports remote.
"""
from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[1]
WF = yaml.safe_load((REPO / ".github/workflows/monitor.yml").read_text())
STEPS = WF["jobs"]["selftest"]["steps"]
DUP = next(s for s in STEPS if s.get("id") == "dup")


def _git(cwd: Path, *a: str) -> None:
    subprocess.run(["git", "-C", str(cwd), *a], check=True, capture_output=True)


def _run(tmp_path: Path, now: str, health: dict | None, weekly: str | None = None) -> tuple[str, str]:
    src = tmp_path / "src"
    src.mkdir()
    _git(src, "init", "-q", "-b", "paper-reports")
    (src / "README").write_text("x")
    if health is not None:
        (src / "health.json").write_text(json.dumps(health))
    if weekly:
        (src / "reports/weekly").mkdir(parents=True)
        (src / f"reports/weekly/{weekly}.md").write_text("w")
    _git(src, "add", "-A")
    _git(src, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "s")
    work = tmp_path / "work"
    subprocess.run(["git", "clone", "-q", str(src), str(work)], check=True, capture_output=True)
    out = tmp_path / "out.txt"
    out.write_text("")
    env = {**os.environ, "DUP_NOW": now, "GITHUB_OUTPUT": str(out), "RUNNER_TEMP": str(tmp_path)}
    r = subprocess.run(["bash", "-e", "-c", DUP["run"]], cwd=work, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return out.read_text(), r.stdout


def H(day: str, gen: str) -> dict:
    return {"day": day, "generated_at": gen, "health": "green"}


THU = "2026-11-05"


@pytest.mark.parametrize("now,health,weekly,skip", [
    ("2026-11-05T20:36:00-05:00", H(THU, "2026-11-05T16:58:00-05:00"), None, True),    # dispatcher ran: skip
    ("2026-11-05T20:36:00-05:00", H("2026-11-04", "2026-11-04T16:58:00-05:00"), None, False),  # yesterday's
    ("2026-11-05T20:36:00-05:00", H(THU, "2026-11-05T10:00:00-05:00"), None, False),   # before the close
    ("2026-11-06T20:36:00-05:00", H("2026-11-06", "2026-11-06T16:58:00-05:00"), None, False),  # Fri, no digest
    ("2026-11-06T20:36:00-05:00", H("2026-11-06", "2026-11-06T16:58:00-05:00"), "2026-11-06", True),
    ("2026-11-05T20:36:00-05:00", None, None, False),                                   # no health.json
    ("2026-11-05T20:36:00-05:00", {"day": THU}, None, False),                           # malformed: fail open
])
def test_dup_skips_only_after_a_completed_monitor_today(tmp_path, now, health, weekly, skip):
    out, _ = _run(tmp_path, now, health, weekly)
    assert ("skip=true" in out) is skip


def test_dup_runs_only_on_schedule_and_gates_the_rest_of_the_job():
    assert DUP["if"] == "github.event_name == 'schedule'"            # a dispatch (the dispatcher's run) never skips
    assert DUP["continue-on-error"] is True
    go = WF["jobs"]["selftest"]["outputs"]["go"]
    assert ("github.event_name == 'schedule' && "
            "(steps.pre.outputs.session == 'false' || steps.dup.outputs.skip == 'true')") in go
    by_id = {s.get("id"): s for s in STEPS}
    assert "steps.dup.outputs.skip != 'true'" in by_id["pre"]["if"]
    assert "steps.dup.outputs.skip != 'true'" in by_id["budget"]["if"]
