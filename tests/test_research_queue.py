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
    # An empty queue is allowed (QUEUE.md rule 6): the routine's step 5 marks the last entry `running`, and the
    # 2026-11-02 research engineer was blocked when this test demanded at least one `queued` entry.
    queued = [e for e in load_queue() if e["status"] == "queued"]
    for e in queued:
        assert e["cost_min"] <= RUNNER_STEP_MINUTES, e["id"]
        assert not (REPO / "research" / "results" / f"{e['id']}.md").exists() or e["id"].startswith("rerun-"), e["id"]
        if e["id"] in runs:                       # only a deliberate re-run of a frozen prereg may repeat an id
            assert e["id"].startswith("rerun-"), e["id"]
        assert "2023" not in str(e["data"]), e["id"]   # the holdout is never a data window


def test_rerun_entries_name_their_committed_prereg():
    """routine step 4/6: a `rerun-` entry dispatches an existing prereg whose file name may differ from the id
    (rerun_r3_1_spy_carver.md for rerun-r3-1-spy-carver); `research/prereg/<id>.md` would not exist."""
    from alpha_bot.research import prereg as P

    for e in load_queue():
        if not e["id"].startswith("rerun-") or e["status"] not in ("queued", "running"):
            continue
        path = e.get("prereg")
        assert path and re.fullmatch(r"research/prereg/[A-Za-z0-9._-]+\.md", path), e["id"]
        pr = P.parse(REPO / path)                       # schema-valid (raises otherwise)
        assert pr.id == e["id"] and pr.kind == "rerun", (e["id"], pr.id, pr.kind)


def test_prereg_drafts_exist_validate_and_match_their_entry():
    """`prereg_draft:` files are copied to research/prereg/<id>.md by the engineer: each one must already pass the
    runner's schema with the entry's id and family, so the copy validates as is."""
    from alpha_bot.research import prereg as P

    drafts = [e for e in load_queue() if e.get("prereg_draft")]
    assert drafts, "the 2026-11-01 refill has drafts"
    for e in drafts:
        path = REPO / e["prereg_draft"]
        assert re.fullmatch(r"draft_\d{8}_[a-z0-9-]+\.md", path.name), path.name
        assert P.validate(path) == [], (e["id"], P.validate(path))
        pr = P.parse(path)
        assert pr.id == e["id"] and pr.family == e["family"], (e["id"], pr.id, pr.family, e["family"])
        assert not (REPO / "research" / "prereg" / f"{e['id']}.md").exists() or e["status"] != "queued", e["id"]
        assert "rerun-" not in e["id"]


def test_prereg_runs_has_one_row_per_prereg():
    """research/prereg_runs.csv: one row per prereg id and per path (a merge once duplicated rerun-r6-1-crash-only)."""
    rows = list(csv.DictReader((REPO / "research" / "prereg_runs.csv").open()))
    ids = [r["id"] for r in rows]
    paths = [r["path"] for r in rows]
    assert len(ids) == len(set(ids)), sorted({i for i in ids if ids.count(i) > 1})
    assert len(paths) == len(set(paths))
    assert b"\r\n" not in (REPO / "research" / "prereg_runs.csv").read_bytes()


def test_record_run_collapses_duplicate_rows():
    from alpha_bot.research import runner as RR

    base = {"id": "a", "path": "research/prereg/a.md", "sha256": "s", "prereg_commit": "c",
            "first_run": "2026-11-01T20:00:00+00:00", "runs": "1", "last_verdict": "FAIL"}
    rows = [{**base, "last_run": "2026-11-01T20:00:00+00:00"},
            {**base, "last_run": "2026-11-01T22:00:00+00:00", "runs": "3", "last_verdict": "PASS"},
            {**base, "id": "b", "path": "research/prereg/b.md", "last_run": "x"}]
    out = RR.dedupe_runs(rows)
    assert [r["id"] for r in out] == ["a", "b"]
    assert out[0]["runs"] == "3" and out[0]["last_verdict"] == "PASS"
    assert out[0]["last_run"].startswith("2026-11-01T22")
