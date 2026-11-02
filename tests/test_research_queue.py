"""research/QUEUE.md: the autonomous research engineer's idea queue parses and follows its own rules."""
from __future__ import annotations

import csv
import re
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
QUEUE = REPO / "research" / "QUEUE.md"
STATUSES = {"queued", "running", "awaiting-merge", "done", "not-a-trial", "blocked", "dropped"}
REQUIRED = {"id", "status", "priority", "hypothesis", "data", "cost_min", "source", "family", "result"}
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,40}$")
RUNNER_STEP_MINUTES = 34          # research-run.yml's runner step timeout


def load_queue(path: Path = QUEUE) -> list[dict]:
    text = path.read_text()
    m = re.search(r"<!-- queue:start -->\s*```yaml\n(.*?)```\s*<!-- queue:end -->", text, re.S)
    assert m, "QUEUE.md must hold one ```yaml block between the queue:start / queue:end markers"
    data = yaml.safe_load(m.group(1))
    assert isinstance(data, list)
    return data


def test_queue_entries_are_well_formed():
    q = load_queue()
    ids = [e["id"] for e in q]
    assert len(ids) == len(set(ids)), "duplicate ids"
    for e in q:
        assert REQUIRED <= set(e), (e.get("id"), REQUIRED - set(e))
        assert ID_RE.match(e["id"]), e["id"]
        assert e["status"] in STATUSES, e
        assert isinstance(e["priority"], int) and e["priority"] >= 1
        assert isinstance(e["cost_min"], (int, float)) and e["cost_min"] >= 0
        if e["status"] == "blocked":
            assert e.get("blocked_by"), e["id"]
        if e["status"] == "dropped":
            assert e.get("why"), e["id"]
        if e["result"]:
            assert (REPO / e["result"]).is_file(), e["result"]
        if e["status"] == "done":
            assert e["result"], e["id"]


def test_queued_entries_are_runnable_and_not_already_run():
    runs = {r["id"] for r in csv.DictReader((REPO / "research" / "prereg_runs.csv").open())}
    queued = [e for e in load_queue() if e["status"] == "queued"]
    assert queued, "the seeded queue has work in it"
    for e in queued:
        assert e["cost_min"] <= RUNNER_STEP_MINUTES, e["id"]
        assert not (REPO / "research" / "results" / f"{e['id']}.md").exists() or e["id"].startswith("rerun-"), e["id"]
        if e["id"] in runs:                       # only a deliberate re-run of a frozen prereg may repeat an id
            assert e["id"].startswith("rerun-"), e["id"]
        assert "2023" not in str(e["data"]), e["id"]   # the holdout is never a data window
