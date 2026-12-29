"""Verified-release pipeline: the release pointer (src/alpha_bot/ops/release.py), the promote and rollback scripts,
the workflow wiring (release.yml + every trading workflow), the Mac fallback's code checkout, state schema
compatibility across releases, and the health view. Offline: git runs against local bare repos."""
from __future__ import annotations

import json
import os
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from alpha_bot.execution import daylab as lab
from alpha_bot.execution.slots import load_slots
from alpha_bot.execution.state import STATE_VERSION, StateSchemaNewer, load_state, new_state, save_state, upgrade
from alpha_bot.ops import fallback as fb
from alpha_bot.ops import release as R

REPO = Path(__file__).resolve().parents[1]
WORKFLOWS = REPO / ".github" / "workflows"
TRADING_WORKFLOWS = ("paper-trade.yml", "daylab.yml", "monitor.yml", "optional.yml")
PROMOTE = REPO / "scripts" / "promote_release.sh"
ROLLBACK = REPO / "scripts" / "rollback_release.sh"
NOW = datetime(2026, 11, 2, 12, 50, tzinfo=UTC)
GIT_ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@example.com", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def _wf(name: str) -> dict:
    return yaml.safe_load((WORKFLOWS / name).read_text())


def sha(c: str) -> str:
    return (c * 40)[:40]


def refs(tag=None, main=None, recs=()):
    out = {}
    if tag:
        out[R.TAG_REF] = tag
    if main:
        out[R.MAIN_REF] = main
    for at, run, s in recs:
        out[f"refs/tags/{R.record_name(at, run)}"] = s
    return out


# ====================================================================== choose: which commit trades
def test_tag_with_a_green_record_is_used():
    c = R.choose(refs(sha("a"), sha("b"), [(NOW - timedelta(hours=3), 7, sha("a"))]), now=NOW)
    assert (c["sha"], c["ref"], c["source"], c["alerts"]) == (sha("a"), sha("a"), "last-green", [])
    assert c["record"]["run_id"] == 7 and c["age_days"] == 0.12


def test_rollback_to_an_older_recorded_commit_is_respected():
    recs = [(NOW - timedelta(days=2), 1, sha("a")), (NOW - timedelta(days=1), 2, sha("b"))]
    c = R.choose(refs(sha("a"), sha("b"), recs), now=NOW)
    assert c["sha"] == sha("a") and c["source"] == "last-green" and not c["alerts"]


def test_missing_tag_uses_the_newest_green_record_never_head():
    recs = [(NOW - timedelta(days=2), 1, sha("a")), (NOW - timedelta(days=1), 2, sha("b"))]
    c = R.choose(refs(None, sha("f"), recs), now=NOW)
    assert c["sha"] == sha("b") and c["source"] == "newest-record"
    assert [a["id"] for a in c["alerts"]] == ["tag_missing"] and c["alerts"][0]["tier"] == "LOG"


def test_tag_moved_to_an_unrecorded_commit_is_not_trusted():
    c = R.choose(refs(sha("e"), sha("e"), [(NOW - timedelta(days=1), 2, sha("b"))]), now=NOW)
    assert c["sha"] == sha("b") and [a["id"] for a in c["alerts"]] == ["tag_unrecorded"]


def test_no_release_at_all_falls_back_to_main_loudly():
    c = R.choose(refs(None, sha("f")), now=NOW)
    assert c["sha"] == sha("f") and c["source"] == "main-fallback"
    assert [a["id"] for a in c["alerts"]] == ["no_green_release"] and "UNVERIFIED" in c["alerts"][0]["detail"]


def test_unreadable_remote_never_falls_back_to_main():
    c = R.choose(None, now=NOW)
    assert c["ref"] == "last-green" and c["sha"] is None and c["source"] == "unresolved"
    assert [a["id"] for a in c["alerts"]] == ["resolve_failed"]
    assert R.choose({}, now=NOW)["source"] == "unresolved"


def test_manual_ref_is_used_as_is_and_logged():
    for req in ("my-branch", sha("c")):
        c = R.choose(refs(sha("a")), requested=req, now=NOW)
        assert c["ref"] == req and c["source"] == "manual" and c["alerts"][0]["id"] == "manual_ref"
    assert R.choose(refs(sha("a"), recs=[(NOW, 1, sha("a"))]), requested=" ", now=NOW)["source"] == "last-green"


def test_stuck_pipeline_is_a_log_alert_only_while_main_moved_on():
    old = [(NOW - timedelta(days=R.STUCK_DAYS + 1), 1, sha("a"))]
    c = R.choose(refs(sha("a"), sha("b"), old), now=NOW)
    assert c["sha"] == sha("a") and [a["id"] for a in c["alerts"]] == ["release_stuck"]
    assert not R.choose(refs(sha("a"), sha("a"), old), now=NOW)["alerts"]          # nothing newer to release


def test_rollback_hold_is_a_log_alert_from_the_tag_annotation():
    r = refs(sha("a"), sha("b"), [(NOW - timedelta(days=2), 1, sha("a")), (NOW - timedelta(days=1), 2, sha("b"))])
    c = R.choose(r, now=NOW, tag_subject=f"rollback: last-green -> {sha('a')} (record x; was {sha('b')})")
    assert c["sha"] == sha("a") and [a["id"] for a in c["alerts"]] == ["release_hold"]
    assert "gh workflow run release.yml -f force=true" in c["alerts"][0]["detail"]
    assert c["tag_subject"].startswith("rollback:")
    for subj in ("repromote: last-green -> x", "release run 7", None):
        assert R.choose(r, now=NOW, tag_subject=subj)["alerts"] == [], subj
    # the hold is about the tag: a job that had to fall back to the newest record reports that instead
    c = R.choose(refs(sha("c"), sha("b"), [(NOW, 2, sha("b"))]), now=NOW, tag_subject="rollback: x")
    assert [a["id"] for a in c["alerts"]] == ["tag_unrecorded"]


def test_local_tag_subject_only_when_it_is_the_remote_tag():
    out = f"{sha('a')} rollback: last-green -> a"
    assert R.local_tag_subject(lambda _a: out, sha("a")) == "rollback: last-green -> a"
    assert R.local_tag_subject(lambda _a: out, sha("b")) is None             # stale local tag: says nothing
    assert R.local_tag_subject(lambda _a: out, None) is None

    def boom(_a):
        raise RuntimeError("no git")
    assert R.local_tag_subject(boom, sha("a")) is None                      # informational: never fails a job


def test_ls_remote_parsing_peels_annotated_tags():
    text = (f"{sha('1')}\trefs/heads/main\n{sha('2')}\trefs/tags/last-green\n{sha('3')}\trefs/tags/last-green^{{}}\n"
            f"{sha('4')}\trefs/tags/release/history/20261101T231500Z-run42\nbogus line\n")
    got = R.parse_ls_remote(text)
    assert got[R.TAG_REF] == sha("3") and got[R.MAIN_REF] == sha("1")
    assert R.records(got) == [{"name": "release/history/20261101T231500Z-run42", "sha": sha("4"),
                               "at": "2026-11-01T23:15:00+00:00", "run_id": 42}]


def test_resolve_retries_then_reports_unresolved():
    calls = []

    def boom(args):
        calls.append(args)
        raise subprocess.CalledProcessError(128, "git")
    c = R.resolve(boom, sleep=lambda _s: None, log=lambda _m: None, now=NOW)
    assert len(calls) == 3 and c["source"] == "unresolved"
    assert R.resolve(boom, requested="x", now=NOW)["source"] == "manual" and len(calls) == 3   # no remote read


# ====================================================================== git drills (local bare remote)
def git(cwd, *args, check=True) -> str:
    p = subprocess.run(["git", *args], cwd=cwd, env=GIT_ENV, capture_output=True, text=True, timeout=60)
    if check and p.returncode:
        raise AssertionError(f"git {args}: {p.stderr}")
    return p.stdout.strip()


def script(path, cwd, *args, **env) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", str(path), *args], cwd=cwd, env={**GIT_ENV, **env}, capture_output=True,
                          text=True, timeout=120)


@pytest.fixture
def origin(tmp_path):
    bare = tmp_path / "origin.git"
    git(tmp_path, "init", "-q", "--bare", str(bare))
    dev = tmp_path / "dev"
    git(tmp_path, "init", "-q", "-b", "main", str(dev))
    git(dev, "remote", "add", "origin", str(bare))
    return SimpleNamespace(bare=bare, dev=dev, tmp=tmp_path)


def commit(o, text: str) -> str:
    (o.dev / "code.txt").write_text(text)
    git(o.dev, "add", "-A")
    git(o.dev, "commit", "-qm", text)
    git(o.dev, "push", "-q", "origin", "main")
    return git(o.dev, "rev-parse", "HEAD")


def runner_clone(o, name: str) -> Path:
    """What a promote job has: a full clone of main (fetch-depth: 0)."""
    d = o.tmp / name
    git(o.tmp, "clone", "-q", str(o.bare), str(d))
    return d


def promote(o, s: str, run_id: int, **env) -> subprocess.CompletedProcess:
    d = o.tmp / f"promote-{run_id}"
    if not d.exists():
        runner_clone(o, d.name)
    return script(PROMOTE, d, s, str(run_id), **env)


def trading_pick(o) -> dict:
    """What a trading job checks out: resolve against origin (from any clone)."""
    d = o.tmp / "trader"
    if not d.exists():
        runner_clone(o, "trader")
    return R.resolve(R.git_runner(d), sleep=lambda _s: None, log=lambda _m: None)


def remote_tags(o) -> dict[str, str]:
    return R.parse_ls_remote(git(o.dev, "ls-remote", "--tags", "origin"))


def test_promote_moves_tag_and_record_atomically_and_trading_follows(origin):
    a = commit(origin, "v1")
    assert trading_pick(origin)["source"] == "main-fallback"                 # before the seed: main, loudly
    p = promote(origin, a, 101)
    assert p.returncode == 0, p.stderr
    tags = remote_tags(origin)
    assert tags[R.TAG_REF] == a and [r["sha"] for r in R.records(tags)] == [a]
    assert R.records(tags)[0]["run_id"] == 101
    commit(origin, "v2 (pushed, release still running)")                     # main moves: trading doesn't
    pick = trading_pick(origin)
    assert (pick["sha"], pick["source"], pick["alerts"]) == (a, "last-green", [])


def test_promote_refuses_older_commits_rolled_back_commits_and_off_main(origin):
    a = commit(origin, "v1")
    b = commit(origin, "v2")
    assert promote(origin, b, 2).returncode == 0
    r = promote(origin, a, 3)                                                # a re-run of an older run
    assert r.returncode == 1 and "not a descendant" in r.stdout + r.stderr
    assert remote_tags(origin)[R.TAG_REF] == b
    assert promote(origin, b, 4).returncode == 0                             # already last-green: no-op
    assert len(R.records(remote_tags(origin))) == 1
    git(origin.dev, "checkout", "-q", "-b", "side", a)
    (origin.dev / "side.txt").write_text("x")
    git(origin.dev, "add", "-A")
    git(origin.dev, "commit", "-qm", "side")
    git(origin.dev, "push", "-q", "origin", "side")
    side = git(origin.dev, "rev-parse", "HEAD")
    d = runner_clone(origin, "side-clone")
    r = script(PROMOTE, d, side, "5")
    assert r.returncode == 1 and "not on origin/main" in r.stdout + r.stderr
    frozen = promote(origin, b, 6, RELEASE_FREEZE="1")
    assert frozen.returncode == 0 and "frozen" in frozen.stdout.lower()


def test_rollback_drill_bad_code_never_reaches_trading_and_manual_rollback(origin):
    """Bad code is pushed -> its release run fails -> the tag stays -> trading keeps the old sha. Then a later
    release turns out bad in production -> scripts/rollback_release.sh puts trading back on a green record."""
    good = commit(origin, "v1 good")
    assert promote(origin, good, 1).returncode == 0
    bad = commit(origin, "v2 broken")             # release.yml: a dry run fails -> `promote` never runs
    assert remote_tags(origin)[R.TAG_REF] == good
    assert trading_pick(origin)["sha"] == good and bad != good
    fixed = commit(origin, "v3 fixed")
    assert promote(origin, fixed, 3).returncode == 0 and trading_pick(origin)["sha"] == fixed
    # v3 misbehaves live: roll back to v1 (a green record) with the script
    ops = runner_clone(origin, "ops")
    for unknown in (bad, "0" * 40, "nonsense"):
        r = script(ROLLBACK, ops, unknown)
        assert r.returncode == 1 and "refusing" in r.stderr, unknown
        assert remote_tags(origin)[R.TAG_REF] == fixed                       # nothing moved
    r = script(ROLLBACK, ops, good[:10])                                     # short shas are fine
    assert r.returncode == 0, r.stderr
    pick = trading_pick(origin)
    assert (pick["sha"], pick["source"], pick["alerts"]) == (good, "last-green", [])
    assert len(R.records(remote_tags(origin))) == 2                          # records are never touched
    # the rolled-back-from commit can't be re-promoted by a nightly re-run; only a NEW commit moves forward
    r = promote(origin, fixed, 4)
    assert r.returncode == 1 and "rolled back" in r.stdout + r.stderr
    assert script(ROLLBACK, ops).returncode == 2                             # usage


def test_after_a_rollback_only_a_forced_dispatch_moves_the_tag_forward_again(origin):
    """Review 2026-11-02: a rollback must survive the next unrelated green commit (e.g. a docs push by a cloud
    routine), which would otherwise re-promote the very code that was rolled back from."""
    good = commit(origin, "v1 good")
    assert promote(origin, good, 1).returncode == 0
    bad = commit(origin, "v2 misbehaves live")
    assert promote(origin, bad, 2).returncode == 0
    ops = runner_clone(origin, "ops")
    assert script(ROLLBACK, ops, good).returncode == 0
    docs = commit(origin, "v3 docs only (still contains v2)")
    # a plain dispatch (the nightly cloud dispatcher's) is "false" too: it used to end the hold by itself
    for i, resume in enumerate(("false", "", "workflow_dispatch")):
        r = promote(origin, docs, 10 + i, RELEASE_RESUME=resume, RELEASE_EVENT="workflow_dispatch")
        assert r.returncode == 0 and "rollback hold" in r.stdout.lower(), r.stdout + r.stderr
        assert remote_tags(origin)[R.TAG_REF] == good and trading_pick(origin)["sha"] == good
    assert len(R.records(remote_tags(origin))) == 2                          # held: no record either
    r = promote(origin, docs, 20, RELEASE_RESUME="true")         # a deliberate resume
    assert r.returncode == 0, r.stderr
    assert trading_pick(origin)["sha"] == docs
    nxt = commit(origin, "v4")                                               # normal promotion again
    assert promote(origin, nxt, 21, RELEASE_EVENT="schedule").returncode == 0
    assert trading_pick(origin)["sha"] == nxt


def test_already_released_step_drill(origin):
    """Runs release.yml's own `Already released?` shell against a local remote: new / already / rolled back from /
    rollback hold (skipped unless dispatched with force=true)."""
    step = next(s for s in _wf("release.yml")["jobs"]["tests"]["steps"] if s.get("id") == "fresh")

    def fresh(head: str, event: str, resume: str = "false") -> str:
        d = origin.tmp / "fresh"
        if not d.exists():
            runner_clone(origin, "fresh")
        out = origin.tmp / "gh_output"
        out.write_text("")
        p = subprocess.run(["bash", "-e", "-c", step["run"]], cwd=d, capture_output=True, text=True, timeout=60,
                           env={**GIT_ENV, "GITHUB_SHA": head, "GITHUB_OUTPUT": str(out), "EVENT": event,
                                "RESUME": resume})
        assert p.returncode == 0, p.stderr
        return out.read_text().strip()

    a = commit(origin, "v1")
    assert fresh(a, "schedule") == "new=true"                                # nothing released yet (bootstrap)
    assert promote(origin, a, 1).returncode == 0
    assert fresh(a, "schedule") == "new=false"
    b = commit(origin, "v2")
    assert fresh(b, "schedule") == "new=true"
    assert promote(origin, b, 2).returncode == 0
    assert script(ROLLBACK, runner_clone(origin, "ops"), a).returncode == 0
    assert fresh(b, "workflow_dispatch") == "new=false"                      # rolled back from
    c = commit(origin, "v3")
    assert fresh(c, "schedule") == "new=false" and fresh(c, "push") == "new=false"   # rollback hold
    assert fresh(c, "workflow_dispatch") == "new=false"                      # the nightly dispatcher's: still held
    assert fresh(c, "workflow_dispatch", "true") == "new=true"               # force=true: the deliberate resume


def test_docs_only_shortcut_drill_dispatch_and_force(origin):
    """The `Already released?` shell on a real docs-only diff: the pre-market run and a plain dispatch skip (code
    identical to last-green), a forced dispatch and a push verify; a code change always verifies."""
    step = next(s for s in _wf("release.yml")["jobs"]["tests"]["steps"] if s.get("id") == "fresh")
    a = commit(origin, "v1")
    assert promote(origin, a, 1).returncode == 0
    (origin.dev / "NOTES.md").write_text("docs\n")
    git(origin.dev, "add", "-A")
    git(origin.dev, "commit", "-qm", "docs")
    git(origin.dev, "push", "-q", "origin", "main")
    docs = git(origin.dev, "rev-parse", "HEAD")
    n = [0]

    def fresh(head: str, event: str, shortcut: str) -> str:
        n[0] += 1
        d = runner_clone(origin, f"fresh-docs-{n[0]}")
        git(d, "checkout", "-q", head)                             # actions/checkout: the run's sha
        out = origin.tmp / f"gh_output_docs_{n[0]}"
        out.write_text("")
        p = subprocess.run(["bash", "-e", "-c", step["run"]], cwd=d, capture_output=True, text=True, timeout=60,
                           env={**GIT_ENV, "GITHUB_SHA": head, "GITHUB_OUTPUT": str(out), "EVENT": event,
                                "SHORTCUT": shortcut, "DOCS_ONLY": step["env"]["DOCS_ONLY"],
                                "SCORES": step["env"]["SCORES"]})
        assert p.returncode == 0, p.stderr
        return out.read_text().strip()

    assert fresh(docs, "schedule", "true") == "new=false"
    assert fresh(docs, "workflow_dispatch", "true") == "new=false"           # 2026-11-18: dispatch skips too
    assert fresh(docs, "workflow_dispatch", "false") == "new=true"           # force=true
    assert fresh(docs, "push", "false") == "new=true"
    code = commit(origin, "v2 code")
    assert fresh(code, "workflow_dispatch", "true") == "new=true"


def test_resolver_step_drill_main_copy_only_while_no_release_exists(origin):
    """The trading jobs' `Release ref` shell: before the seed it runs this checkout's (main's) resolver; once
    last-green exists it runs last-green's copy, and if that copy can't be read it FAILS (review 2026-11-02: it
    used to fall back to main's untested resolver, in a job holding a write token and slot keys)."""
    step = next(s for _n, _j, job in _checkout_jobs() for s in job["steps"] if s.get("id") == "release")
    rel_src = (REPO / "src/alpha_bot/ops/release.py").read_text()
    pkg = origin.dev / "src" / "alpha_bot" / "ops"
    pkg.mkdir(parents=True)
    (pkg / "release.py").write_text(rel_src)
    a = commit(origin, "v1 with the resolver")

    def run_step(d: Path) -> subprocess.CompletedProcess:
        if not (d / "src").exists():
            git(d, "checkout", "-q", "main")          # the bare repo's HEAD names no branch: check out main
        tmp = d.parent / f"{d.name}-tmp"
        tmp.mkdir(exist_ok=True)
        out = d.parent / f"{d.name}-out"
        out.write_text("")
        shell = "sleep() { :; }\n" + step["run"]          # no real back-off in the drill
        return subprocess.run(["bash", "-e", "-c", shell], cwd=d, capture_output=True, text=True, timeout=120,
                              env={**GIT_ENV, "RUNNER_TEMP": str(tmp), "GITHUB_OUTPUT": str(out), "REF_INPUT": ""})

    p = run_step(runner_clone(origin, "job1"))
    assert p.returncode == 0, p.stderr
    assert "this checkout's copy (no last-green)" in p.stdout and "main-fallback" in p.stdout
    assert promote(origin, a, 1).returncode == 0
    commit(origin, "v2 unverified")
    d = runner_clone(origin, "job2")
    p = run_step(d)
    assert p.returncode == 0, p.stderr
    assert "resolver: last-green's copy" in p.stdout and f"code ref {a}" in p.stdout
    # the remote can't be read (last-green may well exist): never main's copy, the step fails (3 tries; the
    # drill stubs `sleep`).
    # A CI checkout (fetch-depth 1) has no local tags; drop the clone's so the drill matches it.
    git(d, "tag", "-d", "last-green")
    git(d, "remote", "set-url", "origin", str(origin.tmp / "nowhere.git"))
    p = run_step(d)
    assert p.returncode != 0 and "this checkout's copy" not in p.stdout


def test_rollback_hold_reaches_the_job_record_through_the_real_step(origin):
    """M4: the trading jobs' `Release ref` shell (fetches last-green, runs its resolver) records LOG release_hold
    while a rollback hold is on, and nothing once the tag is re-promoted. No API call: the tag it just fetched."""
    step = next(s for _n, _j, job in _checkout_jobs() for s in job["steps"] if s.get("id") == "release")
    pkg = origin.dev / "src" / "alpha_bot" / "ops"
    pkg.mkdir(parents=True)
    (pkg / "release.py").write_text((REPO / "src/alpha_bot/ops/release.py").read_text())
    a = commit(origin, "v1")
    assert promote(origin, a, 1).returncode == 0
    b = commit(origin, "v2")
    assert promote(origin, b, 2).returncode == 0
    ops = runner_clone(origin, "ops")

    def job_record(name: str) -> dict:
        d = runner_clone(origin, name)
        git(d, "tag", "-d", "last-green")                     # a CI checkout (fetch-depth 1) has no tags
        tmp = origin.tmp / f"{name}-tmp"
        tmp.mkdir()
        p = subprocess.run(["bash", "-e", "-c", "sleep() { :; }\n" + step["run"]], cwd=d, capture_output=True,
                           text=True, timeout=120, env={**GIT_ENV, "RUNNER_TEMP": str(tmp), "REF_INPUT": "",
                                                        "GITHUB_OUTPUT": str(origin.tmp / f"{name}-out")})
        assert p.returncode == 0, p.stderr
        return json.loads((tmp / "release_used.json").read_text())

    assert job_record("j0")["alerts"] == []
    assert script(ROLLBACK, ops, a).returncode == 0
    rec = job_record("j1")
    assert rec["sha"] == a and [x["id"] for x in rec["alerts"]] == ["release_hold"]
    assert script(ROLLBACK, ops, b).returncode == 0                          # re-promote the newest: no hold
    assert job_record("j2")["alerts"] == []


def test_rolling_forward_to_the_newest_record_sets_no_hold(origin):
    """The rollback turned out unnecessary: putting the tag back on the NEWEST green record is a re-promote, so
    the next green commit is promoted by the pre-market run as usual (no hold left behind)."""
    good = commit(origin, "v1")
    assert promote(origin, good, 1).returncode == 0
    newer = commit(origin, "v2")
    assert promote(origin, newer, 2).returncode == 0
    ops = runner_clone(origin, "ops")
    r = script(ROLLBACK, ops, good)
    assert r.returncode == 0 and "hold on" in r.stdout
    r = script(ROLLBACK, ops, newer)
    assert r.returncode == 0 and "repromote" in r.stdout and "hold on" not in r.stdout
    nxt = commit(origin, "v3")
    p = promote(origin, nxt, 3, RELEASE_EVENT="schedule")
    assert p.returncode == 0 and "rollback hold" not in p.stdout.lower()
    assert trading_pick(origin)["sha"] == nxt


def test_deleted_tag_trades_the_newest_record(origin):
    a = commit(origin, "v1")
    assert promote(origin, a, 1).returncode == 0
    b = commit(origin, "v2")
    assert promote(origin, b, 2).returncode == 0
    git(origin.dev, "push", "-q", "origin", ":refs/tags/last-green")
    commit(origin, "v3 untested")
    pick = trading_pick(origin)
    assert pick["sha"] == b and pick["alerts"][0]["id"] == "tag_missing"


def test_fallback_code_clone_follows_the_release_not_main(origin, tmp_path):
    a = commit(origin, "v1")
    assert promote(origin, a, 1).returncode == 0
    commit(origin, "v2 not yet verified")
    code = tmp_path / "home" / "code"
    git(tmp_path, "clone", "-q", "--branch", "main", str(origin.bare), str(code))     # a clone of main HEAD (v2)
    me = SimpleNamespace(paths=SimpleNamespace(code=code))
    changed = fb.Fallback._update_code(me)
    assert git(code, "rev-parse", "HEAD") == a and changed is True
    b = commit(origin, "v3")
    assert promote(origin, b, 3).returncode == 0
    assert fb.Fallback._update_code(me) is True and git(code, "rev-parse", "HEAD") == b
    assert fb.Fallback._update_code(me) is False                             # unchanged


def test_fallback_without_any_release_uses_main_and_logs(origin, tmp_path, caplog):
    commit(origin, "v1")
    code = tmp_path / "code"
    git(tmp_path, "clone", "-q", "--branch", "main", str(origin.bare), str(code))
    head = commit(origin, "v2")
    with caplog.at_level("ERROR", logger=fb.log.name):
        assert fb.Fallback._update_code(SimpleNamespace(paths=SimpleNamespace(code=code))) is True
    assert git(code, "rev-parse", "HEAD") == head and "no_green_release" in caplog.text


# ====================================================================== workflow wiring
def _checkout_jobs():
    for name in TRADING_WORKFLOWS:
        for jid, job in _wf(name)["jobs"].items():
            yield name, jid, job


@pytest.mark.parametrize("name, jid, job", list(_checkout_jobs()), ids=lambda x: x if isinstance(x, str) else "")
def test_trading_jobs_run_the_release_ref_not_main_head(name, jid, job):
    steps = job["steps"]
    cos = [i for i, s in enumerate(steps) if s.get("uses", "").startswith("actions/checkout@")]
    assert len(cos) == 2, f"{name}:{jid}: resolver checkout + release checkout"
    first, second = cos
    rel = steps[first + 1]
    assert rel["id"] == "release" and second == first + 2
    assert steps[second]["with"]["ref"] == "${{ steps.release.outputs.ref }}"
    assert "with" not in steps[first] or "ref" not in steps[first]["with"]
    if (name, jid) == ("monitor.yml", "live"):     # writes live-reports: the release only, never the input (audit 2 N2)
        assert rel["env"]["REF_INPUT"] == "last-green"
    else:
        assert rel["env"]["REF_INPUT"] == "${{ inputs.ref }}"             # dispatch input via env only
    assert 'resolve --requested "$REF_INPUT"' in rel["run"] and "git show last-green:" in rel["run"]
    assert rel["run"].count("python3 ") == 1 and "pip" not in rel["run"]
    assert steps[first].get("if") == rel.get("if") == steps[second].get("if")
    for s in steps[:second]:                    # nothing of the code runs before the release checkout
        run = s.get("run", "")
        assert "pip install" not in run and "python -m" not in run and "setup-python" not in s.get("uses", ""), s
    assert "inputs.ref" not in json.dumps(steps[second])                     # the resolved sha, never the input


def test_the_resolver_step_is_identical_everywhere():
    runs = {s["run"] for _n, _j, job in _checkout_jobs() for s in job["steps"] if s.get("id") == "release"}
    assert len(runs) == 1


@pytest.mark.parametrize("name", TRADING_WORKFLOWS)
def test_dispatch_ref_input_defaults_to_last_green(name):
    inp = _wf(name)[True]["workflow_dispatch"]["inputs"]["ref"]
    assert inp["default"] == "last-green"
    assert "refs/heads/main" not in (WORKFLOWS / name).read_text()
    assert "ref: main" not in (WORKFLOWS / name).read_text()


def test_committing_trading_jobs_record_the_release_they_ran():
    want = {("paper-trade.yml", "paper"), ("paper-trade.yml", "virtual"), ("daylab.yml", "lab"),
            ("daylab.yml", "lab7"), ("monitor.yml", "slots"), ("monitor.yml", "combined")}
    for name, jid in want:
        runs = " ".join(s.get("run", "") for s in _wf(name)["jobs"][jid]["steps"])
        assert "release_used.json" in runs and "release/used/" in runs, (name, jid)


def test_release_workflow_triggers_concurrency_and_permissions():
    wf = _wf("release.yml")
    on = wf[True]
    assert on["push"]["branches"] == ["main"] and "workflow_dispatch" in on and on["schedule"]
    # Budget (review 2026-11-02): ~35 pushes/day x >= 3 billed minutes of unguarded jobs would eat the month's
    # spare minutes in days. Code pushes are verified by the weekday pre-market run (or a dispatch); a push runs
    # release.yml only when it edits a workflow file (GitHub runs main's YAML at trigger time: catch it fast).
    assert on["push"]["paths"] == [".github/workflows/**"]
    assert [c["cron"] for c in on["schedule"]] == ["15 7 * * 1-5"]           # weekdays, before 12:50 UTC trading
    # never cancel a running verification (a push storm / dispatch must not starve the pre-market run); GitHub
    # still collapses pending runs to the newest
    assert wf["concurrency"] == {"group": "release", "cancel-in-progress": False}
    assert wf["permissions"] == {"contents": "read"} and wf["env"]["TRADING_MODE"] == "paper"
    jobs = wf["jobs"]
    for jid, job in jobs.items():
        assert job["permissions"].get("contents") == ("write" if jid in ("promote", "promote_scores") else "read"), jid
        assert "--execute" not in json.dumps(job), jid
    t = jobs["tests"]["steps"]
    assert any(s.get("run") == "ruff check ." for s in t) and any("pytest -q $N" in (s.get("run") or "") for s in t)


def test_tag_moves_only_after_every_check_passed():
    jobs = _wf("release.yml")["jobs"]
    p = jobs["promote"]
    checks = set(jobs) - {"promote", "promote_scores"}
    assert set(p["needs"]) == checks == {"workflows", "tests", "dryrun", "rest"}
    for j in checks:
        assert f"needs.{j}.result == 'success'" in p["if"], j
    # not success(): it is false when the push-only `workflows` job is skipped (dispatch/schedule), run 41406964520
    assert p["if"].startswith("${{ !cancelled() && !failure() && ") and "github.ref == 'refs/heads/main'" in p["if"]
    runs = [s.get("run", "") for s in p["steps"]]
    assert any("scripts/promote_release.sh" in r for r in runs)
    assert not any("pip install" in r or "python" in r for r in runs)         # runs no project code
    assert p["steps"][0]["with"]["fetch-depth"] == 0
    assert p["concurrency"]["cancel-in-progress"] is False
    assert "RELEASE_FREEZE" in p["env"]
    assert p["env"]["RELEASE_RESUME"] == (                                   # rollback hold: only force=true ends it
        "${{ github.event_name == 'workflow_dispatch' && inputs.force }}")


def test_rollback_hold_is_checked_before_paying_for_a_verification():
    steps = _wf("release.yml")["jobs"]["tests"]["steps"]
    fresh = next(s for s in steps if s.get("id") == "fresh")
    assert "rollback:" in fresh["run"] and '"${RESUME:-}" != "true"' in fresh["run"]
    assert fresh["env"]["RESUME"] == "${{ github.event_name == 'workflow_dispatch' && inputs.force }}"
    assert fresh["env"]["EVENT"] == "${{ github.event_name }}"


def test_release_slot_dry_run_sees_the_same_overrides_as_trading():
    """slot1's strategy can be overridden by repo variables; the verified dry run must run what trades."""
    rel = _wf("release.yml")
    paper = _wf("paper-trade.yml")
    renv, penv = rel["jobs"]["dryrun"]["env"], paper["jobs"]["paper"]["env"]
    for k in ("PAPER_STRATEGY", "PAPER_PARAMS", "PAPER_SYMBOLS"):
        assert f"vars.{k}" in penv[k] and renv[k] == f"${{{{ vars.{k} || '' }}}}", k
    assert rel["env"]["ALPHA_BOT_KILL_SWITCH"] == paper["env"]["ALPHA_BOT_KILL_SWITCH"]


def test_release_dry_runs_cover_every_slot_lab_virtual_and_monitor():
    """2026-11-18: the 7 slot + 2 lab matrix jobs are steps of ONE `dryrun` job (one billed job, ~8 minutes a
    verification saved). Each step: one slot, its own two keys only (step env), its own detached copy."""
    cfg = load_slots()
    jobs = _wf("release.yml")["jobs"]
    d = jobs["dryrun"]
    steps = [s for s in d["steps"] if "SLOT" in (s.get("env") or {})]
    want = [(s.name, s.key_env, s.secret_env) for s in [*cfg.trading_slots().values(), *cfg.lab_slots().values()]]
    assert [(s["env"]["SLOT"], s["env"]["KEY_ENV"], s["env"]["SECRET_ENV"]) for s in steps] == want
    for s in steps:
        c = cfg.slot(s["env"]["SLOT"])
        assert s["env"]["SLOT_KEY"] == f"${{{{ secrets.{c.key_env} }}}}" and len(s["env"]) == 5
        assert s.get("if") is None and s.get("continue-on-error") is None    # a failure stops the job (fail-fast)
        assert s["timeout-minutes"] < d["timeout-minutes"]
        assert 'worktree add -q --detach "$C" origin/paper-reports' in s["run"] and 'T="$RUNNER_TEMP/$SLOT"' in s["run"]
        assert s["run"].index('-z "$SLOT_KEY"') < s["run"].index("python -m")   # no keys: skipped, as in trading
    trading, labs = steps[:len(cfg.trading_slots())], steps[len(cfg.trading_slots()):]
    assert len({s["run"] for s in trading}) == 1 and len({s["run"] for s in labs}) == 1
    slot_run = trading[0]["run"]
    assert "alpha_bot.execution.live" in slot_run and "alpha_bot.monitor --root" in slot_run
    assert slot_run.count("--dry-run") == 2
    assert slot_run.count('env "$KEY_ENV=$SLOT_KEY" "$SECRET_ENV=$SLOT_SECRET"') == 2
    lab_run = labs[0]["run"]
    assert "alpha_bot.execution.daylab run" in lab_run and "--dry-run" in lab_run
    assert "alpha_bot.execution.daylab monitor" in lab_run and '--root "$C"' in lab_run   # monitor.yml runs it
    rest = " ".join(s.get("run", "") for s in jobs["rest"]["steps"])
    for mod in ("alpha_bot.execution.virtual", "alpha_bot.monitor.combined"):
        assert f"python -m {mod} --" in rest and mod in rest
    assert rest.count("--dry-run") == 2
    assert "worktree add --detach" in json.dumps(jobs["rest"])
    for jid in ("dryrun", "rest"):
        assert "push_paper_reports" not in json.dumps(jobs[jid]) and "git push" not in json.dumps(jobs[jid])
        assert jobs[jid]["needs"] == "tests" and jobs[jid]["permissions"] == {"contents": "read"}


def test_workflow_check_job_runs_the_structure_tests_unguarded():
    jobs = _wf("release.yml")["jobs"]
    j = jobs["workflows"]
    run = " ".join(s.get("run", "") for s in j["steps"])
    assert "budget check" not in run
    for t in ("tests/test_security.py", "tests/test_release.py", "tests/test_slots.py", "tests/test_budget.py"):
        assert t in run
    # budget (2026-11-03): only push runs (workflow edits) need this separate, never-guarded job; the pre-market run
    # and a dispatch run the same YAML parse + these tests inside the tests job's full suite, and promote accepts the
    # workflows job as skipped ONLY on those events (a push still needs it green)
    assert j["if"] == "${{ github.event_name == 'push' }}"
    t = jobs["tests"]["steps"]
    names = [s.get("name") for s in t]
    parse = t[names.index("Workflow files parse")]
    assert "yaml.safe_load" in parse["run"] and parse["if"] == "steps.budget.outputs.run == 'true'"
    assert names.index("Workflow files parse") < names.index("Full test suite")
    cond = jobs["promote"]["if"]
    assert ("(needs.workflows.result == 'success' || (needs.workflows.result == 'skipped' && "
            "github.event_name != 'push'))") in cond
    # a skipped `workflows` job makes success() false, so promote must not gate on success() (run 41406964520)
    assert "success()" not in cond.replace("== 'success'", "") and cond.startswith("${{ !cancelled() && !failure() &&")
    for need in ("tests", "dryrun", "rest"):
        assert f"needs.{need}.result == 'success'" in cond, need


def test_pre_market_run_skips_a_docs_only_change_but_never_code():
    """The pre-market run (and, since 2026-11-18, a dispatch without force=true) skips verification only when every
    changed path is documentation (the trading code is byte-identical to last-green); a push or a forced dispatch
    always verifies. Run the step's own shell logic on sample diffs."""
    wf = _wf("release.yml")
    step = next(s for s in wf["jobs"]["tests"]["steps"] if s.get("id") == "fresh")
    pat = step["env"]["DOCS_ONLY"]
    assert step["run"].count('[ "$SHORTCUT" = "true" ]') == 2
    assert step["env"]["SHORTCUT"] == ("${{ github.event_name == 'schedule' || "
                                       "(github.event_name == 'workflow_dispatch' && !inputs.force) }}")
    assert wf[True]["workflow_dispatch"]["inputs"]["force"] == {
        "description": wf[True]["workflow_dispatch"]["inputs"]["force"]["description"], "type": "boolean",
        "default": False}
    # the rollback hold is decided before any shortcut (a hold is never skipped past as "docs only")
    assert step["run"].index("Rollback hold") < step["run"].index('[ "$SHORTCUT" = "true" ]')
    assert "git diff --name-only refs/tags/last-green HEAD" in step["run"]

    def skips(changed: str) -> bool:
        sh = 'printf "%s\\n" "$CHANGED" | grep -v "^$" | grep -Eqv "$DOCS_ONLY"'
        r = subprocess.run(["bash", "-c", sh], env={"CHANGED": changed, "DOCS_ONLY": pat, "PATH": "/usr/bin:/bin"})
        return r.returncode != 0               # no relevant (non-doc) path -> the step says new=false

    assert skips("ISSUES.md\nREADME.md\nresearch/topics/a.md\nresearch/prereg/b.md\ndocs/history/x.md")
    assert skips("")                                           # identical trees
    for code in ("src/alpha_bot/execution/live.py", "config/paper_slots.yml", "tests/test_x.py", "scripts/a.sh",
                 "requirements.txt", "research/trials.csv", "research/deployments.csv", "reports/golive/status.json",
                 ".github/workflows/paper-trade.yml", "config/notes.md"):
        assert not skips(f"ISSUES.md\n{code}"), code


def test_pre_market_run_promotes_a_score_only_change_after_validation():
    """Owner 2026-11-10: new score files (plus docs, e.g. the inbox line) reach the virtual tests daily. Only score
    files + docs qualify; anything else is a full verification. The tag moves only after the validation step."""
    jobs = _wf("release.yml")["jobs"]
    step = next(s for s in jobs["tests"]["steps"] if s.get("id") == "fresh")
    docs, scores = step["env"]["DOCS_ONLY"], step["env"]["SCORES"]

    def score_only(changed: str) -> bool:
        sh = ('[ -n "$CHANGED" ] && ! printf "%s\\n" "$CHANGED" | grep -v "^$" | grep -Ev "$DOCS_ONLY" '
              '| grep -Eqv "$SCORES"')
        env = {"CHANGED": changed, "DOCS_ONLY": docs, "SCORES": scores, "PATH": "/usr/bin:/bin"}
        return subprocess.run(["bash", "-c", sh], env=env).returncode == 0

    assert score_only("ISSUES.md\nresearch/ai_scores/2026-11-11.jsonl")
    assert score_only("research/ai_scores_next400/2026-11-11.jsonl\nresearch/fed_scores/2026-11-18.jsonl")
    for bad in ("src/alpha_bot/research/ai_scores.py", "research/ai_scores/notes.txt", "config/paper_slots.yml",
                "research/ai_scores/2026-11-11.jsonl.bak", "research/universe/top100_us_2026-11-30.csv"):
        assert not score_only(f"research/ai_scores/2026-11-11.jsonl\n{bad}"), bad
    run = step["run"]
    assert run.index("Docs-only change") < run.index("Score-only change")   # pure docs still skip without a tag move
    assert 'echo "new=false"' in run.split("Score-only change")[0].rsplit("elif", 1)[1]
    val = next(s for s in jobs["tests"]["steps"] if s.get("id") == "scores")
    assert val["if"] == "steps.fresh.outputs.scores == 'true'" and " validate " in val["run"]
    assert jobs["tests"]["outputs"]["scores"] == (
        "${{ steps.scores.outcome == 'success' && steps.fresh.outputs.scores == 'true' }}")
    p = jobs["promote_scores"]
    assert p["needs"] == "tests" and "needs.tests.outputs.scores == 'true'" in p["if"]
    assert "needs.tests.result == 'success'" in p["if"] and "github.ref == 'refs/heads/main'" in p["if"]
    runs = [s.get("run", "") for s in p["steps"]]
    assert any("scripts/promote_release.sh" in r for r in runs)
    assert not any("pip install" in r or "python" in r for r in runs)
    assert p["concurrency"] == {"group": "release-promote", "cancel-in-progress": False}
    assert "RELEASE_FREEZE" in p["env"] and p["env"]["RELEASE_RESUME"] == (
        "${{ github.event_name == 'workflow_dispatch' && inputs.force }}")


def test_release_module_is_stdlib_only():
    src = (REPO / "src/alpha_bot/ops/release.py").read_text()
    assert "import alpha_bot" not in src and "from alpha_bot" not in src
    p = subprocess.run(["python3", "-I", str(REPO / "src/alpha_bot/ops/release.py"), "--help"], capture_output=True,
                       text=True, timeout=60)
    assert p.returncode == 0 and "resolve" in p.stdout


# ====================================================================== state schema across releases
def test_older_engine_refuses_newer_schema_state(tmp_path):
    p = tmp_path / "s.json"
    save_state(p, {**new_state("a", {}), "version": STATE_VERSION + 1, "new_field": 1})
    before = p.read_text()
    with pytest.raises(StateSchemaNewer, match="newer than this code"):
        load_state(p, "a", {})
    assert p.read_text() == before


def test_newer_engine_reads_older_schema_state_via_migrations():
    v1 = {**new_state("a", {}), "version": 1, "old": 5}
    def v1_to_v2(s):
        s["renamed"] = s.pop("old")
        return s
    mig = {1: v1_to_v2}
    s2 = upgrade(v1, current=2, migrations=mig)
    assert s2["version"] == 2 and s2["renamed"] == 5 and "old" not in s2 and v1["old"] == 5   # input untouched
    with pytest.raises(ValueError, match="no migration"):
        upgrade(v1, current=3, migrations=mig)
    with pytest.raises(StateSchemaNewer):
        upgrade({**v1, "version": 3}, current=2, migrations=mig)
    with pytest.raises(ValueError):
        upgrade({**v1, "version": "1"})
    assert upgrade(new_state("a", {})) == new_state("a", {})                   # current: unchanged


def test_lab_state_from_a_newer_release_is_unreadable_not_misread(tmp_path):
    p = tmp_path / "daylab.json"
    s = lab.new_lab_state({})
    p.write_text(json.dumps({**s, "version": lab.STATE_VERSION + 1}))
    with pytest.raises(lab.StateUnreadable, match="newer"):
        lab.load_lab_state(p, {})
    p.write_text(json.dumps(s))
    assert lab.load_lab_state(p, {})["version"] == lab.STATE_VERSION


# ====================================================================== health
def test_health_shows_the_release_in_use_and_its_log_alerts(tmp_path):
    from alpha_bot.monitor.combined import release_block

    d = tmp_path / "release" / "used"
    d.mkdir(parents=True)
    now = datetime.now(UTC)
    ok = R.choose(refs(sha("a"), sha("a"), [(now - timedelta(hours=5), 9, sha("a"))]), now=now)
    stuck = R.choose(refs(sha("a"), sha("b"), [(now - timedelta(days=4), 9, sha("a"))]), now=now)
    old = {**ok, "at": (now - timedelta(days=10)).isoformat()}
    (d / "paper-slot1.json").write_text(json.dumps(ok))
    (d / "daylab-slot4.json").write_text(json.dumps(stuck))
    (d / "gone.json").write_text(json.dumps(old))
    (d / "broken.json").write_text("{")
    b = release_block(tmp_path)
    assert set(b["jobs"]) == {"paper-slot1", "daylab-slot4"} and b["in_use"] == [sha("a")]
    assert [a["id"] for a in b["alerts"]] == ["release_stuck"] and b["alerts"][0]["jobs"] == ["daylab-slot4"]
    assert release_block(tmp_path / "nothing") is None


def test_a_failed_release_run_and_a_rollback_hold_show_the_same_day(tmp_path):
    """M4: release_failed from the newest release.yml run in ops/budget.json (no API call of its own),
    release_hold from the job records; both LOG tier, in health.json's open_alerts."""
    from alpha_bot.monitor.combined import release_block
    from alpha_bot.ops import budget as B

    def budget(*runs):
        c = B.empty_cache("2026-11")
        for rid, wf, created, k, fj in runs:
            c["runs"][str(rid)] = {"a": 1, "wf": wf, "ev": "schedule", "c": created, "jobs": [], "k": k, "fj": fj}
        (tmp_path / "ops").mkdir(exist_ok=True)
        (tmp_path / "ops" / "budget.json").write_text(json.dumps(c))

    budget((5, "release", "2026-11-03T07:15:00Z", "failure", ["tests"]),
           (4, "release", "2026-11-02T07:15:00Z", "success", []),
           (6, "daylab", "2026-11-03T19:20:00Z", "failure", ["lab"]))       # other workflows don't count
    b = release_block(tmp_path)                                             # no job records yet: still shown
    assert b["last_run"]["run_id"] == "5" and [a["id"] for a in b["alerts"]] == ["release_failed"]
    assert "tests" in b["alerts"][0]["detail"] and b["alerts"][0]["tier"] == "LOG"
    budget((5, "release", "2026-11-03T07:15:00Z", "failure", ["tests"]),
           (7, "release", "2026-11-03T15:00:00Z", "success", []))         # fixed and dispatched: alert clears
    assert release_block(tmp_path)["alerts"] == []
    budget((8, "release", "2026-11-03T07:15:00Z", None, []))                # cached before outcomes existed
    assert release_block(tmp_path)["alerts"] == []
    budget((9, "release", "2026-11-03T07:15:00Z", "cancelled", []))         # superseded pending run: no alarm
    assert release_block(tmp_path)["alerts"] == []
    # a rollback hold, reported by a trading job's record
    now = datetime.now(UTC)
    held = R.choose(refs(sha("a"), sha("b"), [(now - timedelta(days=2), 1, sha("a")), (now, 2, sha("b"))]), now=now,
                    tag_subject="rollback: last-green -> a")
    d = tmp_path / "release" / "used"
    d.mkdir(parents=True)
    (d / "paper-slot1.json").write_text(json.dumps(held))
    budget((5, "release", "2026-11-03T07:15:00Z", "failure", ["tests"]))
    b = release_block(tmp_path)
    assert [a["id"] for a in b["alerts"]] == ["release_failed", "release_hold"]
    assert b["in_use"] == [sha("a")]


def test_the_nightly_dispatcher_never_ends_a_rollback_hold():
    """It sends release.yml a plain dispatch (no inputs), and only force=true ends a hold (2026-12-29)."""
    import inspect

    from alpha_bot.ops import cloud_dispatch, fallback
    assert "(RELEASE_WF, {})" in inspect.getsource(cloud_dispatch.CloudDispatch._release)
    assert "force" not in {k for _w, i in fallback.dispatch_requests("morning", []) for k in i}
    assert "RELEASE_EVENT" not in (REPO / ".github/workflows/release.yml").read_text() + PROMOTE.read_text()
