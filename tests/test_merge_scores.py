"""Daily strict merge of score-only PRs (ops/merge_scores.py, `fallback merge-scores`). No network: a fake GitHub API.

Covers: a valid score-only PR merges (draft marked ready, merge commit pinned to the validated sha), oldest first;
rejections (extra file, modified/existing score file, non-inbox ISSUES change, fork, failing validator, wrong date,
empty file); conflict / head moved / merge refused leave it open; dry run; idempotence; DISABLE / lock / no token;
the real validator subprocess on PR bytes; the launchd plist times in UTC; CLI wiring."""
from __future__ import annotations

import json
import plistlib
import sys
from datetime import UTC, date, datetime, time
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from test_fed_reader import row as fed_row

from alpha_bot.ops import fallback as fb
from alpha_bot.ops import merge_scores as M

REPO = Path(__file__).resolve().parents[1]
SLUG = "jeffalopez/alpha-bot"
LA = ZoneInfo("America/Los_Angeles")
BASE_SHA = "b" * 40

ISSUES_OLD = """# Issues

## In Progress

- something

### Research inbox (one line per result)

- ai-analyst: 2026-11-03 scored 3 filings (2 earnings releases), 3 rows on file; research/ai-scores-2026-11-03
- To stop the daily research routine, add a line here that starts with `- PAUSED:`.
- fed-reader: 2026-11-02 scored 1 documents (statement), 1 rows on file; research/fed-scores-2026-11-02

## Backlog

- [ ] item
"""
FED_LINE_OLD = "- fed-reader: 2026-11-02 scored 1 documents (statement), 1 rows on file; research/fed-scores-2026-11-02"
FED_LINE_NEW = "- fed-reader: 2026-11-04 scored 2 documents (statement, press_conference), 3 rows on file; " \
               "research/fed-scores-2026-11-04"


def ok_validator(module, data, day):
    return 0, "[x] OK"


class FakeApi:
    def __init__(self):
        self.pulls: dict[int, dict] = {}
        self.files: dict[tuple[str, str], bytes] = {("ISSUES.md", "main"): ISSUES_OLD.encode(),
                                                    ("ISSUES.md", BASE_SHA): ISSUES_OLD.encode()}
        self.diffs: dict[str, list[dict]] = {}
        self.mergeable: dict[int, bool | None] = {}
        self.merged: list[tuple[int, str]] = []
        self.readied: list[str] = []
        self.merge_reply: tuple[bool, str] = (True, "c" * 40)
        self.head_after: dict[int, str] = {}
        self.branches: dict[str, str] = {}          # pushed research/... branches: name -> head sha
        self.created: list[tuple[str, str]] = []    # (branch, title) of PRs opened by create_pull

    def push_branch(self, branch, files, *, issues=None, number=99):
        """A pushed branch with no PR: same bytes/diff bookkeeping as `add`, then the PR is forgotten."""
        sha = self.add(number, branch, files, issues=issues)
        del self.pulls[number], self.mergeable[number]
        self.branches[branch] = sha
        return sha

    def score_branches(self):
        return list(self.branches.items())

    def pulls_for_branch(self, branch):
        return [p for p in self.pulls.values() if p["head"]["ref"] == branch]

    def create_pull(self, branch, title, body):
        number = 100 + len(self.created)
        self.created.append((branch, title))
        sha = self.branches[branch]
        self.pulls[number] = {"number": number, "state": "open", "draft": False, "node_id": f"PR_{number}",
                              "head": {"ref": branch, "sha": sha, "repo": {"full_name": SLUG, "fork": False}},
                              "base": {"ref": "main", "repo": {"full_name": SLUG}}, "body": body}
        self.mergeable[number] = True
        return json.loads(json.dumps(self.pulls[number]))

    def add(self, number, branch, files, *, fork=False, draft=True, mergeable=True, issues=None):
        sha = f"{number:040x}"
        owner = "evil/alpha-bot" if fork else SLUG
        self.pulls[number] = {"number": number, "state": "open", "draft": draft, "node_id": f"PR_{number}",
                              "head": {"ref": branch, "sha": sha, "repo": {"full_name": owner, "fork": fork}},
                              "base": {"ref": "main", "repo": {"full_name": SLUG}}}
        diff = []
        for path, (status, data) in files.items():
            diff.append({"filename": path, "status": status})
            self.files[(path, sha)] = data
        if issues is not None:
            diff.append({"filename": "ISSUES.md", "status": "modified"})
            self.files[("ISSUES.md", sha)] = issues.encode()
        self.diffs[sha] = diff
        self.mergeable[number] = mergeable
        return sha

    # --- the GithubApi surface
    def open_pulls(self):
        return [p for p in self.pulls.values() if p["state"] == "open"]

    def pull(self, number):
        p = json.loads(json.dumps(self.pulls[number]))
        p["mergeable"] = self.mergeable[number]
        p["mergeable_state"] = "clean" if self.mergeable[number] else "dirty"
        if number in self.head_after:
            p["head"]["sha"] = self.head_after[number]
        return p

    def compare(self, base, head):
        assert base == "main"
        return {"merge_base_commit": {"sha": BASE_SHA}, "files": self.diffs[head]}

    def file(self, path, ref):
        return self.files.get((path, ref))

    def mark_ready(self, node_id):
        self.readied.append(node_id)

    def merge(self, number, sha):
        ok, detail = self.merge_reply
        if ok:
            assert sha == self.pulls[number]["head"]["sha"]
            self.merged.append((number, sha))
            self.pulls[number]["state"] = "closed"
            for (path, ref), data in list(self.files.items()):
                if ref == sha:
                    self.files[(path, "main")] = data
        return ok, detail


def score_pr(api, number=7, day="2026-11-04", kind="fed-scores", directory="research/fed_scores", issues=True,
             **kw):
    issues_text = ISSUES_OLD.replace(FED_LINE_OLD, FED_LINE_NEW) if issues else None
    return api.add(number, f"research/{kind}-{day}", {f"{directory}/{day}.jsonl": ("added", b'{"a": 1}\n')},
                   issues=issues_text, **kw)


def results(api, validate=ok_validator, dry_run=False):
    return {r["number"]: r["result"] for r in M.merge_all(api, SLUG, validate, dry_run=dry_run, sleep=lambda s: None)}


# ====================================================================== accept
def test_valid_score_only_pr_is_marked_ready_and_merged_at_the_validated_sha():
    api = FakeApi()
    sha = score_pr(api)
    seen = []
    res = results(api, validate=lambda m, d, day: (seen.append((m, d, day)), (0, "OK"))[1])
    assert res[7].startswith("merged")
    assert api.merged == [(7, sha)] and api.readied == ["PR_7"]
    assert seen == [("alpha_bot.research.fed_scores", b'{"a": 1}\n', "2026-11-04")]


@pytest.mark.parametrize("kind,directory,module", [
    ("ai-scores", "research/ai_scores", "alpha_bot.research.ai_scores"),
    ("ai-scores-next400", "research/ai_scores_next400", "alpha_bot.research.ai_scores")])
def test_ai_score_prs_without_issues_change_merge(kind, directory, module):
    api = FakeApi()
    score_pr(api, kind=kind, directory=directory, issues=False, draft=False)
    seen = []
    res = results(api, validate=lambda m, d, day: (seen.append(m), (0, "OK"))[1])
    assert res[7].startswith("merged") and seen == [module] and api.readied == []


def test_added_inbox_line_inside_the_inbox_is_accepted():
    api = FakeApi()
    new = ISSUES_OLD.replace(FED_LINE_OLD, FED_LINE_OLD + "\n- ai-analyst-next400: 2026-11-04 scored 1 filings")
    api.add(8, "research/ai-scores-next400-2026-11-04",
            {"research/ai_scores_next400/2026-11-04.jsonl": ("added", b"{}\n")}, issues=new)
    assert results(api)[8].startswith("merged")


def test_oldest_date_first_and_other_branches_ignored():
    api = FakeApi()
    score_pr(api, number=3, day="2026-11-05", issues=False)
    score_pr(api, number=9, day="2026-11-03", issues=False)
    api.add(4, "research/rerun-r3-1", {"research/x.md": ("added", b"x")})
    api.add(5, "research/fed-scores-2026-13-01", {"research/fed_scores/2026-13-01.jsonl": ("added", b"x")})
    res = results(api)
    assert list(res) == [9, 3] and [n for n, _ in api.merged] == [9, 3]


def test_idempotent_second_run_does_nothing():
    api = FakeApi()
    score_pr(api)
    results(api)
    assert results(api) == {} and len(api.merged) == 1


def test_dry_run_checks_but_never_merges():
    api = FakeApi()
    score_pr(api)
    assert results(api, dry_run=True)[7].startswith("checks passed: would merge")
    assert api.merged == [] and api.readied == []


# ====================================================================== reject (left open, logged)
def _rejected(api, needle, validate=ok_validator):
    res = results(api, validate=validate)
    assert api.merged == [] and api.readied == [], res
    assert res[7].startswith("left open:") and needle in res[7], res[7]


def test_extra_file_is_rejected():
    api = FakeApi()
    api.add(7, "research/fed-scores-2026-11-04", {"research/fed_scores/2026-11-04.jsonl": ("added", b"{}\n"),
                                                   "src/alpha_bot/evil.py": ("added", b"import os")})
    _rejected(api, "changes other files: src/alpha_bot/evil.py")


def test_modified_existing_score_file_is_rejected():
    api = FakeApi()
    api.add(7, "research/fed-scores-2026-11-04", {"research/fed_scores/2026-11-04.jsonl": ("modified", b"{}\n")})
    _rejected(api, "is not a new file (modified)")


def test_score_file_already_on_main_is_rejected():
    api = FakeApi()
    score_pr(api)
    api.files[("research/fed_scores/2026-11-04.jsonl", "main")] = b"{}\n"
    _rejected(api, "already exists on main")


def test_other_score_dir_or_date_is_rejected():
    api = FakeApi()
    api.add(7, "research/fed-scores-2026-11-04", {"research/ai_scores/2026-11-04.jsonl": ("added", b"{}\n")})
    _rejected(api, "changes other files: research/ai_scores/2026-11-04.jsonl")
    api = FakeApi()
    api.add(7, "research/fed-scores-2026-11-04", {"research/fed_scores/2026-11-03.jsonl": ("added", b"{}\n")})
    _rejected(api, "changes other files")


def test_renamed_file_is_rejected():
    api = FakeApi()
    score_pr(api, issues=False)
    sha = api.pulls[7]["head"]["sha"]
    api.diffs[sha] = [{"filename": "research/fed_scores/2026-11-04.jsonl", "status": "renamed",
                       "previous_filename": "research/fed_scores/2026-11-02.jsonl"}]
    _rejected(api, "renamed")


@pytest.mark.parametrize("edit,needle", [
    (lambda s: s.replace("- something", "- something else"), "not a `- fed-reader:` inbox line"),
    (lambda s: s.replace("- something", "- fed-reader: in the wrong section"), "replaces a line that is not"),
    (lambda s: s.replace(FED_LINE_OLD, FED_LINE_NEW).replace("- [ ] item", "- [x] item"), "2 changed regions"),
    (lambda s: s.replace(FED_LINE_OLD, "- ai-analyst: forged"), "not a `- fed-reader:` inbox line"),
    (lambda s: s.replace("- ai-analyst: 2026-11-03", "- fed-reader: 2026-11-03"), "replaces a line that is not"),
    (lambda s: s.replace(FED_LINE_OLD, FED_LINE_NEW + "\n- PAUSED: ai-analyst"), "by 2"),
    (lambda s: s.replace(FED_LINE_OLD, FED_LINE_NEW + "\r"), "not a `- fed-reader:` inbox line"),
    (lambda s: s.replace("- [ ] item", "- [ ] item\n- fed-reader: below the inbox"), "outside *Research inbox*"),
    (lambda s: s.replace(FED_LINE_OLD, FED_LINE_NEW) + "x" * 40_000, "chars"),
])
def test_non_inbox_issues_change_is_rejected(edit, needle):
    api = FakeApi()
    api.add(7, "research/fed-scores-2026-11-04", {"research/fed_scores/2026-11-04.jsonl": ("added", b"{}\n")},
            issues=edit(ISSUES_OLD))
    _rejected(api, needle)


def test_fork_is_rejected():
    api = FakeApi()
    score_pr(api, fork=True)
    _rejected(api, "forks are never merged")


def test_failing_validator_is_rejected():
    api = FakeApi()
    score_pr(api)
    _rejected(api, "validator alpha_bot.research.fed_scores exit 1: f:1: bad row",
              validate=lambda m, d, day: (1, "f:1: bad row\n[fed_scores] 1 problem(s)"))


def test_empty_score_file_is_rejected():
    api = FakeApi()
    api.add(7, "research/fed-scores-2026-11-04", {"research/fed_scores/2026-11-04.jsonl": ("added", b"\n \n")})
    _rejected(api, "has no rows")


def test_conflict_leaves_it_open_without_marking_ready():
    api = FakeApi()
    score_pr(api, mergeable=False)
    _rejected(api, "merge conflict")


def test_unknown_mergeability_and_moved_head_leave_it_open():
    api = FakeApi()
    score_pr(api, mergeable=None)
    _rejected(api, "not computed mergeability")
    api = FakeApi()
    score_pr(api)
    api.head_after[7] = "f" * 40
    _rejected(api, "head changed")


def test_merge_refused_leaves_it_open_and_others_still_run():
    api = FakeApi()
    score_pr(api, number=7, day="2026-11-03", issues=False)
    score_pr(api, number=8, day="2026-11-04", kind="ai-scores", directory="research/ai_scores", issues=False)
    api.merge_reply = (False, "HTTP 405")
    res = results(api)
    assert res[7] == "left open: merge refused (HTTP 405)" and res[8] == "left open: merge refused (HTTP 405)"


def test_api_error_on_one_pr_is_logged_and_the_next_still_checked():
    api = FakeApi()
    score_pr(api, number=7, day="2026-11-03", issues=False)
    score_pr(api, number=8, day="2026-11-04", issues=False)
    sha7 = api.pulls[7]["head"]["sha"]
    real = api.compare

    def compare(base, head):
        if head == sha7:
            raise TimeoutError("slow")
        return real(base, head)
    api.compare = compare
    res = results(api)
    assert res[7] == "left open: error TimeoutError" and res[8].startswith("merged")


# ====================================================================== the real validator, on PR bytes
def test_subprocess_validator_runs_mains_code_on_the_bytes(tmp_path):
    v = M.subprocess_validator(Path(sys.executable), REPO / "src")
    good = (json.dumps(fed_row()) + "\n").encode()
    bad = (json.dumps(fed_row(pp=3)) + "\n").encode()
    assert v("alpha_bot.research.fed_scores", good, "2026-10-28")[0] == 0
    rc, out = v("alpha_bot.research.fed_scores", bad, "2026-10-28")
    assert rc == 1 and "problem" in out
    assert v("alpha_bot.research.fed_scores", b"not json\n", "2026-10-28")[0] != 0
    assert v("alpha_bot.research.ai_scores", good, "2026-10-28")[0] != 0      # wrong schema for that validator


# ====================================================================== run(): DISABLE, lock, token
def _paths(tmp_path):
    return fb.Paths.default(str(tmp_path / "fb"), log_file=str(tmp_path / "fallback.log"), python=sys.executable)


def test_run_disabled_busy_and_no_token(tmp_path, monkeypatch):
    p = _paths(tmp_path)
    p.home.mkdir(parents=True)
    (p.home / "DISABLE").write_text("")
    assert M.run(p, api=FakeApi())["status"] == "disabled"
    (p.home / "DISABLE").unlink()
    with fb.instance_lock(p.home / "merge-scores.lock"):
        assert M.run(p, api=FakeApi())["status"] == "busy"
    with fb.instance_lock(p.lock):                      # a trading phase's lock does not block it
        assert M.run(p, api=FakeApi(), validate=ok_validator)["status"] == "ok"
    monkeypatch.setattr(fb, "_gh_token", lambda: None)
    assert M.run(p)["status"] == "no_token"


def test_run_merges_and_logs_to_the_fallback_logger(tmp_path, caplog):
    p = _paths(tmp_path)
    api = FakeApi()
    score_pr(api)
    with caplog.at_level("INFO", logger="alpha_bot.fallback"):
        res = M.run(p, api=api, validate=ok_validator, sleep=lambda s: None)
    assert res["status"] == "ok" and res["prs"][0]["result"].startswith("merged")
    assert any(r.name == "alpha_bot.fallback" and "merge-scores: #7 research/fed-scores-2026-11-04: merged"
               in r.getMessage() for r in caplog.records)


def test_cli_wiring(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(fb, "self_update", lambda argv: None)
    monkeypatch.setattr(M, "run", lambda paths, dry_run: (calls.append(dry_run), {"status": "ok"})[1])
    assert fb.main(["merge-scores", "--dry-run", "--home", str(tmp_path / "fb"),
                    "--log-file", str(tmp_path / "l.log")]) == 0
    assert calls == [True]
    assert "merge-scores" in fb.SELF_UPDATE


# ====================================================================== launchd
def test_plist_runs_after_the_routines_and_before_the_release_in_pst_and_pdt():
    p = plistlib.loads((REPO / "ops/launchd/com.alphabot.fallback.merge-scores.plist").read_bytes())
    assert p["Label"] == "com.alphabot.fallback.merge-scores"
    assert p["ProgramArguments"][-1] == "merge-scores" and "alpha_bot.ops.fallback" in p["ProgramArguments"]
    cal = p["StartCalendarInterval"]
    assert {c["Weekday"] for c in cal} == {1, 2, 3, 4, 5}
    hm = sorted({(c["Hour"], c["Minute"]) for c in cal})
    for d in (date(2026, 11, 4), date(2026, 7, 15)):            # PST, PDT
        utc = [datetime.combine(d, time(h, m), LA).astimezone(UTC).time() for h, m in hm]
        assert any(time(23, 15) <= t or t <= time(2, 0) for t in utc)          # after the 22:30 UTC Fed reader
        assert any(time(6, 5) <= t < time(7, 15) for t in utc)                  # after both AI runs, before release


# ====================================================================== pushed score branch with no PR (2026-11-13)
AI_LINE_OLD = ("- ai-analyst: 2026-11-03 scored 3 filings (2 earnings releases), 3 rows on file; "
               "research/ai-scores-2026-11-03")
AI_LINE_NEW = ("- ai-analyst: 2026-11-13 scored 3 filings (2 earnings releases), 6 rows on file; "
               "research/ai-scores-2026-11-13")
TODAY = date(2026, 11, 18)
ORPHAN = "research/ai-scores-2026-11-13"


def orphan(api, files=None, issues=True):
    files = files or {"research/ai_scores/2026-11-13.jsonl": ("added", b'{"a": 1}\n')}
    return api.push_branch(ORPHAN, files, issues=ISSUES_OLD.replace(AI_LINE_OLD, AI_LINE_NEW) if issues else None)


def run_all(api, validate=ok_validator, dry_run=False, today=TODAY):
    return M.merge_all(api, SLUG, validate, dry_run=dry_run, sleep=lambda s: None, today=today)


def test_pushed_branch_without_pr_gets_one_after_the_same_checks_and_merges():
    api = FakeApi()
    sha = orphan(api)
    seen = []
    res = run_all(api, validate=lambda m, d, day: (seen.append((m, day)), (0, "OK"))[1])
    assert api.created and api.created[0][0] == ORPHAN and "opened by merge-scores" in api.created[0][1]
    assert res[0]["result"] == "no PR: opened #100" and res[1]["result"].startswith("merged")
    assert api.merged == [(100, sha)]
    assert seen == [("alpha_bot.research.ai_scores", "2026-11-13")] * 2          # validated before opening, and again
    assert "validate` (the verified release's code) passed" in api.pulls[100]["body"]
    assert run_all(api) == [] and len(api.created) == 1                          # idempotent: file now on main


@pytest.mark.parametrize("setup,needle", [
    (lambda api: orphan(api, files={"research/ai_scores/2026-11-13.jsonl": ("added", b"{}\n"),
                                    "src/alpha_bot/evil.py": ("added", b"import os")}), "changes other files"),
    (lambda api: orphan(api, files={"research/ai_scores/2026-11-13.jsonl": ("added", b"\n")}), "has no rows"),
    (lambda api: api.push_branch(ORPHAN, {"research/ai_scores/2026-11-13.jsonl": ("added", b"{}\n")},
                                 issues=ISSUES_OLD.replace("- something", "- edited")), "ISSUES.md"),
])
def test_pushed_branch_failing_a_check_gets_no_pr(setup, needle):
    api = FakeApi()
    setup(api)
    [rec] = run_all(api)
    assert rec["result"].startswith("no PR, none opened:") and needle in rec["result"], rec
    assert api.created == [] and api.merged == []


def test_failing_validator_on_a_pushed_branch_opens_nothing():
    api = FakeApi()
    orphan(api)
    [rec] = run_all(api, validate=lambda m, d, day: (1, "row 1: score out of range"))
    assert "validator" in rec["result"] and api.created == [] and api.merged == []


def test_branches_with_a_pr_merged_file_or_old_date_are_left_alone():
    api = FakeApi()
    orphan(api)
    api.pulls[5] = {"number": 5, "state": "closed", "head": {"ref": ORPHAN, "sha": "0" * 40, "repo": {}},
                    "base": {"ref": "main", "repo": {"full_name": SLUG}}}       # closed on purpose: never reopened
    api.branches["research/ai-scores-2026-10-01"] = "e" * 40                 # older than ORPHAN_MAX_AGE_DAYS
    api.branches["research/fed-scores-2026-11-12"] = "f" * 40
    api.files[("research/fed_scores/2026-11-12.jsonl", "main")] = b"{}\n"      # already merged
    api.branches["research/rerun-r3-1"] = "1" * 40                           # not a score branch
    assert run_all(api) == [] and api.created == []


def test_branch_with_an_open_pr_is_not_opened_twice():
    api = FakeApi()
    sha = score_pr(api, number=7, day="2026-11-13", kind="ai-scores", directory="research/ai_scores", issues=False)
    api.branches[ORPHAN] = sha
    res = run_all(api)
    assert api.created == [] and [r["number"] for r in res] == [7] and api.merged == [(7, sha)]


def test_dry_run_reports_a_pushed_branch_but_opens_nothing():
    api = FakeApi()
    orphan(api)
    [rec] = run_all(api, dry_run=True)
    assert rec["result"] == "no PR: checks passed: would open one and merge it" and api.created == []


def test_branch_listing_error_still_merges_open_prs():
    api = FakeApi()
    score_pr(api)
    api.score_branches = lambda: 1 / 0
    res = run_all(api)
    assert [r["number"] for r in res] == [7] and res[0]["result"].startswith("merged")


@pytest.mark.parametrize("routine", ["ai_analyst.md", "fed_reader.md"])
def test_routines_retry_the_pr_step_and_name_the_backstop(routine):
    text = (REPO / "ops" / "routines" / routine).read_text()
    prompt = text.split("\nPROMPT START\n", 1)[1].split("\nPROMPT END", 1)[0]
    assert "always run" in prompt and "at most 3 tries" in prompt and "PR not opened" in prompt
    assert "`merge-scores` opens a PR" in prompt
